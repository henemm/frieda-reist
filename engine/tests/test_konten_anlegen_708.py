"""Erste Anfrage an den frisch gestarteten Dienst läuft in die 10-Sekunden-Grenze (frieda-reist#708).

Gemessen: Das Anlegen der Kontendatenbank schrieb jede der 35 CREATE-Anweisungen als eigene Transaktion (44 fsyncs) und
brauchte unter Schreiblast des Runners Sekunden; in einer Transaktion sind es 14 fsyncs. Die Tests prüfen den Zustand
(Transaktionen, angelegte Datenbank), nicht die Zeit. Alle Daten erfunden."""
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import konten  # noqa: E402
import texte  # noqa: E402

HIER = Path(__file__).resolve().parent


def _mitschnitt(monkeypatch):
    """Ersetzt sqlite3.connect in konten durch eine Hülle, die jede ausgeführte Anweisung festhält."""
    anweisungen = []
    echt = sqlite3.connect

    def verbinden(*a, **kw):
        v = echt(*a, **kw)
        v.set_trace_callback(anweisungen.append)
        return v
    monkeypatch.setattr(konten.sqlite3, "connect", verbinden)
    return anweisungen


def _schema_tabellen():
    return set(re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", konten.SCHEMA))


def test_anlegen_schreibt_das_schema_in_einer_transaktion(tmp_path, monkeypatch):
    """AC-1: Keine CREATE-Anweisung läuft außerhalb einer Transaktion; höchstens 3 Transaktionen beim Anlegen."""
    monkeypatch.setenv("FR_KONTEN", str(tmp_path / "konten"))
    anweisungen = _mitschnitt(monkeypatch)
    konten.db().close()
    in_transaktion, einzeln, transaktionen = False, [], 0
    for a in anweisungen:
        kopf = a.strip().split(None, 1)[0].upper() if a.strip() else ""
        if kopf == "BEGIN":
            in_transaktion, transaktionen = True, transaktionen + 1
        elif kopf in ("COMMIT", "END", "ROLLBACK"):
            in_transaktion = False
        elif kopf == "CREATE" and not in_transaktion:
            einzeln.append(a.strip().splitlines()[0])
    assert not einzeln, f"{len(einzeln)} CREATE-Anweisungen je als eigene Transaktion, z. B. {einzeln[:2]}"
    assert transaktionen <= 3, transaktionen


def test_angelegte_datenbank_ist_vollstaendig(tmp_path, monkeypatch):
    """AC-2: Alle Tabellen, user_version 1, WAL; ein zweiter Aufruf gelingt."""
    monkeypatch.setenv("FR_KONTEN", str(tmp_path / "konten"))
    konten.db().close()
    with closing(konten.db()) as v:
        tabellen = {z[0] for z in v.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        assert _schema_tabellen() <= tabellen
        assert v.execute("PRAGMA user_version").fetchone()[0] == 1
        assert v.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_bestehende_datenbank_alten_stands_wird_wie_bisher_ergaenzt(tmp_path, monkeypatch):
    """AC-3: Datenbank von vor ADR-0006 (ohne Spalte sprache, user_version 0) bekommt Spalte und Vorgabesprache."""
    monkeypatch.setenv("FR_KONTEN", str(tmp_path / "konten"))
    p = konten.pfad()
    p.parent.mkdir(parents=True)
    with closing(sqlite3.connect(p)) as alt:
        alt.execute("CREATE TABLE konten (id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, name TEXT NOT NULL DEFAULT '', "
                    "rechte TEXT NOT NULL DEFAULT '', gesperrt INTEGER NOT NULL DEFAULT 0, angelegt TEXT NOT NULL)")
        alt.execute("INSERT INTO konten (id, email, name, angelegt) VALUES ('k1', 'ida@beispiel.invalid', 'Ida', '2026-01-01')")
        alt.commit()
    with closing(konten.db()) as v:
        assert v.execute("SELECT sprache FROM konten WHERE id = 'k1'").fetchone()[0] == texte.VORGABE_REISE
        assert v.execute("PRAGMA user_version").fetchone()[0] == 1
        assert _schema_tabellen() <= {z[0] for z in v.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


def test_umgebung_legt_die_kontendatenbank_vor_der_ersten_anfrage_an(tmp_path, monkeypatch):
    """AC-4: Die Testumgebung legt die Datenbank an, bevor der Konnektor startet; die erste Anfrage zahlt das nicht."""
    from test_regeln import Umgebung
    u = Umgebung(tmp_path / "u", monkeypatch)
    try:
        assert konten.pfad().exists()
    finally:
        u.schliessen()


def test_zeitgrenze_der_anfragen_bleibt_zehn_sekunden():
    """AC-5: Die Zeitgrenze in abruf bleibt 10 s (keine längere Wartezeit ohne Befund)."""
    quelle = (HIER / "test_anmeldung.py").read_text(encoding="utf-8")
    abruf = quelle.split("def abruf(", 1)[1].split("\ndef ", 1)[0]
    assert "timeout=10)" in abruf


def test_gescheitertes_anlegen_haelt_keine_sperre(tmp_path, monkeypatch):
    """Scheitert das Schema beim Anlegen mittendrin, bleibt keine offene Transaktion zurück; der nächste Aufruf gelingt."""
    monkeypatch.setenv("FR_KONTEN", str(tmp_path / "konten"))
    echt = konten.SCHEMA
    monkeypatch.setattr(konten, "SCHEMA", echt + "CREATE TABLE kaputt (;")
    with pytest.raises(sqlite3.OperationalError):
        konten.db()
    monkeypatch.setattr(konten, "SCHEMA", echt)
    konten.db().close()
    with closing(konten.db()) as v:
        assert _schema_tabellen() <= {z[0] for z in v.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        assert v.execute("PRAGMA user_version").fetchone()[0] == 1
