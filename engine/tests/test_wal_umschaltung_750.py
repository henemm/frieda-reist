"""Zwei gleichzeitige erste Zugriffe scheitern an der WAL-Umschaltung (frieda-reist#750).

Halten zwei Verbindungen eine noch nicht vorhandene Datenbank beide für neu, schalten beide mit PRAGMA journal_mode = WAL
um. Die Umschaltung braucht eine exklusive Sperre, der Busy-Handler greift dabei nicht: Eine Verbindung brach sofort mit
„database is locked“ ab (nachgestellt in 4–9 von 20 Runden). Die Tests prüfen den Zustand (beide gelingen), keine Zeit;
nur AC-4 hat eine Obergrenze gegen Endlosschleifen. Alle Daten erfunden."""
import sqlite3
import sys
import threading
import time
from contextlib import closing
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import instanz  # noqa: E402
import konten  # noqa: E402
import reisespeicher  # noqa: E402

RUNDEN = 20


def _gleichzeitig(oeffnen):
    """Zwei Threads rufen nach einer Barriere gleichzeitig oeffnen() auf und schließen die Verbindung; gibt die Fehler."""
    schranke, fehler = threading.Barrier(2), []

    def lauf():
        schranke.wait()
        try:
            oeffnen().close()
        except Exception as e:   # noqa: BLE001 – jeder Fehler ist hier ein Befund
            fehler.append(repr(e))
    threads = [threading.Thread(target=lauf) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return fehler


def _modus(p):
    with closing(sqlite3.connect(p)) as v:
        return v.execute("PRAGMA journal_mode").fetchone()[0]


def test_kontendatenbank_zwei_gleichzeitige_erste_zugriffe(tmp_path, monkeypatch):
    """AC-1: Zwei gleichzeitige erste Zugriffe auf die Kontendatenbank gelingen in jeder Runde; sie steht auf WAL."""
    for runde in range(RUNDEN):
        monkeypatch.setenv("FR_KONTEN", str(tmp_path / f"runde{runde}" / "konten"))
        fehler = _gleichzeitig(konten.db)
        assert not fehler, f"Runde {runde}: {fehler}"
        assert _modus(konten.pfad()) == "wal"


def test_reisespeicher_zwei_gleichzeitige_erste_zugriffe(tmp_path, monkeypatch):
    """AC-2: Zwei gleichzeitige erste Zugriffe auf den Reisespeicher gelingen in jeder Runde; er steht auf WAL."""
    for runde in range(RUNDEN):
        monkeypatch.setenv("FR_SPEICHER", str(tmp_path / f"runde{runde}" / "_speicher"))
        fehler = _gleichzeitig(reisespeicher.db)
        assert not fehler, f"Runde {runde}: {fehler}"
        assert _modus(reisespeicher.pfad()) == "wal"


@pytest.fixture
def gesperrt(tmp_path):
    """Datenbank im Modus delete; eine zweite Verbindung hält eine exklusive Sperre. Gibt (Pfad, Sperrverbindung)."""
    p = tmp_path / "gesperrt.db"
    with closing(sqlite3.connect(p)) as v:
        v.execute("CREATE TABLE t (x)")
        v.commit()
    sperre = sqlite3.connect(p, isolation_level=None, check_same_thread=False)
    sperre.execute("BEGIN EXCLUSIVE")
    yield p, sperre
    if sperre.in_transaction:
        sperre.execute("ROLLBACK")
    sperre.close()


def test_wartet_bis_die_sperre_frei_ist(gesperrt):
    """AC-3: Wird die Sperre nach 0,2 s frei, gelingt die Umschaltung innerhalb der Frist."""
    p, sperre = gesperrt
    freigabe = threading.Timer(0.2, lambda: sperre.execute("ROLLBACK"))
    freigabe.start()
    try:
        with closing(sqlite3.connect(p, timeout=0)) as v:
            instanz.wal_einschalten(v, 5)
            assert v.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    finally:
        freigabe.join()


def test_gibt_nach_der_frist_auf(gesperrt):
    """AC-4: Bleibt die Sperre, kommt nach der Frist der Fehler „locked“; keine Endlosschleife."""
    p, _ = gesperrt
    with closing(sqlite3.connect(p, timeout=0)) as v:
        beginn = time.monotonic()
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            instanz.wal_einschalten(v, 0.1)
        assert time.monotonic() - beginn < 1


def test_andere_fehler_gehen_sofort_weiter():
    """AC-5: Ein Fehler ohne Sperre geht beim ersten Versuch weiter, ohne Wiederholung."""
    class Huelle:
        aufrufe = 0

        def execute(self, sql, *a):
            Huelle.aufrufe += 1
            raise sqlite3.OperationalError("disk I/O error")
    with pytest.raises(sqlite3.OperationalError, match="disk I/O"):
        instanz.wal_einschalten(Huelle(), 5)
    assert Huelle.aufrufe == 1
