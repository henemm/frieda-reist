"""Fehler und Hänger vom Gerät an den eigenen Dienst (#784, PWA-25). Nur erfundene Daten (Konto Ida, Beispielreise).

Zugesagt ist: technische Ereignisse („Plan 12 Sekunden nicht geladen, Netz schwach“) kommen an; nie Namen, Einträge,
Notizen, Suchtexte, E-Mail-Adressen oder Zugangs-Links. Schnittstelle, die diese Tests festlegen:
  POST /geraetelog (Konnektor, Cookie + Origin wie jede Änderung), Body {"geraet": <8–64 Zeichen>, "zeilen": [{s, t, k, d}]}
  -> 204; ohne Sitzung 401; falsche Herkunft 403; zu groß 413; kein oder falsches JSON 400.
  engine/geraetelog.py: annehmen, alte_loeschen (Frist 60 Tage), lesen (Leseweg auf dem Server), kuerzen.
"""
import json
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path

import pytest

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_anmeldung import abruf, welt  # noqa: E402,F401
from test_bilder_konto import bw  # noqa: E402,F401

import geraetelog  # noqa: E402
import konten  # noqa: E402

# Erfundene Inhalte, die nie im Protokoll landen dürfen
GEHEIM = ["Karl Beispiel", "Notiz-Geheim-17", "Suche-nach-Sonnenblume", "karl@beispiel.invalid", "ida@beispiel.invalid",
          "Zugang-Link-Token-abc123xyz", "Tante Mathilde", "Hotel Sonnenschein"]
GERAET = "geraet-12345678"


def zeile(s, k="error", d=None, t=None):
    return {"s": s, "t": int((t or time.time()) * 1000), "k": k, **({"d": d} if d is not None else {})}


def senden(u, zeilen, cookie=None, geraet=GERAET, **kw):
    return abruf(f"{u.kurl}/geraetelog", "POST", json_body={"geraet": geraet, "zeilen": zeilen},
                 cookie=cookie if cookie is not None else u.ida, **kw)


def alles_in_db():
    with closing(konten.db()) as v:
        return json.dumps([list(z) for z in v.execute("SELECT * FROM geraetelog")], ensure_ascii=False)


def anzahl():
    with closing(konten.db()) as v:
        return v.execute("SELECT count(*) FROM geraetelog").fetchone()[0]


# ---------- Annahme ----------

def test_angemeldetes_geraet_sendet_und_der_dienst_speichert(bw):
    u = bw()
    s, _, _ = senden(u, [zeile(1, "haengt", {"p": "api/rueckmeldungen", "a": "reise"}),
                         zeile(2, "req", {"p": "api/rueckmeldungen", "ms": 12000, "r": "zeit"})])
    assert s == 204
    assert anzahl() == 2
    # derselbe Satz noch einmal (Wiederholung nach Netzabbruch): keine Doppelten
    assert senden(u, [zeile(1, "haengt", {"p": "api/rueckmeldungen"})])[0] == 204
    assert anzahl() == 2


def test_ohne_sitzung_falsche_herkunft_zu_gross_kein_json(bw):
    u = bw()
    assert senden(u, [zeile(1)], cookie="")[0] == 401
    assert senden(u, [zeile(1)], origin="https://fremd.invalid")[0] == 403
    s, _, _ = abruf(f"{u.kurl}/geraetelog", "POST", cookie=u.ida, kopf={"Content-Type": "application/json"},
                    json_body={"geraet": GERAET, "zeilen": [zeile(i, "error", {"m": "x" * 100}) for i in range(1, 400)]})
    assert s == 413
    assert abruf(f"{u.kurl}/geraetelog", "POST", felder={"a": "b"}, cookie=u.ida)[0] == 400
    assert senden(u, [])[0] == 400
    assert senden(u, [zeile(i) for i in range(1, 80)])[0] == 400          # mehr als 50 Zeilen
    assert senden(u, [zeile(1)], geraet="kurz")[0] == 400
    assert senden(u, [zeile(1)], geraet="../../etc/passwd-xx")[0] == 400
    assert anzahl() == 0


def test_get_und_andere_verben_gibt_es_nicht(bw):
    u = bw()
    assert abruf(f"{u.kurl}/geraetelog", "GET", cookie=u.ida)[0] in (404, 405)


# ---------- Schutz der Inhalte ----------

def test_keine_inhalte_im_protokoll(bw):
    """Jedes Feld wird mit erfundenen Inhalten gefüllt, auch solche, die ein Gerät nie schicken sollte: nichts davon steht danach
    in der Datenbank."""
    u = bw()
    d_voll = {
        "m": "Cannot read 'Karl Beispiel' of \"Notiz-Geheim-17\" bei karl@beispiel.invalid unter "
             "https://frieda.beispiel.invalid/beispielreise-Zugang-Link-Token-abc123xyz/ Suche-nach-Sonnenblume",
        "p": "/konto?email=ida@beispiel.invalid&q=Suche-nach-Sonnenblume",
        "at": "Tante Mathilde.js:12", "r": "Hotel Sonnenschein", "v": "Karl Beispiel", "a": "Notiz-Geheim-17",
        # nie vorgesehene Felder
        "name": "Karl Beispiel", "notiz": "Notiz-Geheim-17", "suche": "Suche-nach-Sonnenblume", "email": "karl@beispiel.invalid",
        "url": "https://frieda.beispiel.invalid/beispielreise-Zugang-Link-Token-abc123xyz/",
        "eintrag": {"titel": "Tante Mathilde", "ort": "Hotel Sonnenschein"}, "ms": "Karl Beispiel", "online": "Karl Beispiel",
    }
    zeilen = [zeile(1, "error", d_voll), zeile(2, "rejection", d_voll), zeile(3, "req", d_voll), zeile(4, "haengt", d_voll),
              zeile(5, "Karl Beispiel", {"m": "x"}), zeile(6, "start", d_voll)]
    zeilen[0]["extra"] = "Notiz-Geheim-17"
    s, _, _ = senden(u, zeilen)
    assert s in (204, 400)
    gespeichert = alles_in_db()
    for g in GEHEIM:
        assert g not in gespeichert, (g, gespeichert)
    assert "beispielreise-" not in gespeichert and "https:" not in gespeichert and "@" not in gespeichert


def test_kuerzen_entfernt_zitiertes_adressen_und_zugaenge():
    k = geraetelog.kuerzen
    assert "Karl" not in k("Cannot read properties of undefined (reading 'Karl Beispiel')")
    assert "Karl" not in k('Unexpected token "Karl Beispiel" in JSON')
    assert "@" not in k("Fehler bei ida@beispiel.invalid im Konto")
    assert "frieda" not in k("Laden von https://frieda.beispiel.invalid/beispielreise-abc/api/x?q=Sonnenblume gescheitert")
    assert "abc123xyz" not in k("Zugang Token-abc123xyz-abc123xyz-abc123xyz")
    assert len(k("a " * 500)) <= geraetelog.TEXT_MAX
    assert k("Hotel Adler is not defined") == "is not defined"      # Bezeichner fallen weg (könnten Werte sein)
    assert k(None) == "" and k(5) == ""
    assert k("Tante Mathilde fehlt im Plan von Karl Beispiel") == ""            # freier Text enthält Werte: fällt ganz weg
    assert k("TypeError: Cannot read properties of undefined (reading 'name')") == "TypeError: Cannot read properties of undefined"


def test_unbekannte_felder_und_arten_werden_nicht_gespeichert(bw):
    u = bw()
    senden(u, [zeile(1, "error", {"m": "x is not defined", "geheim": "Notiz-Geheim-17"}), zeile(2, "erfunden", {"m": "y"})])
    with closing(konten.db()) as v:
        rows = [(z["art"], json.loads(z["daten"])) for z in v.execute("SELECT art, daten FROM geraetelog")]
    assert rows == [("error", {"m": "is not defined"})]


# ---------- Begrenzung ----------

def test_anzahl_je_geraet_und_geraete_je_konto_sind_begrenzt(bw, monkeypatch):
    u = bw()
    monkeypatch.setattr(geraetelog, "MAX_JE_GERAET", 30)
    monkeypatch.setattr(geraetelog, "MAX_GERAETE", 3)
    for block in range(3):
        assert senden(u, [zeile(block * 20 + i + 1, "offline") for i in range(20)])[0] == 204
    with closing(konten.db()) as v:
        folgen = [z[0] for z in v.execute("SELECT folge FROM geraetelog WHERE geraet = ? ORDER BY folge", (GERAET,))]
    assert len(folgen) == 30 and folgen[-1] == 60            # die neuesten bleiben
    for n in range(2, 4):
        assert senden(u, [zeile(1)], geraet=f"geraet-0000000{n}")[0] == 204
    assert senden(u, [zeile(1)], geraet="geraet-00000009")[0] == 429
    assert senden(u, [zeile(70)])[0] == 204                    # ein bekanntes Gerät geht weiter


def test_zeiten_ausserhalb_der_woche_werden_verworfen(bw):
    u = bw()
    jetzt = time.time()
    senden(u, [zeile(1, "offline", t=jetzt - 9 * 86400), zeile(2, "offline", t=jetzt + 3 * 86400), zeile(3, "offline", t=jetzt - 3600)])
    assert anzahl() == 1


# ---------- Löschen nach Frist ----------

def test_alte_zeilen_werden_nach_60_tagen_geloescht(bw):
    u = bw()
    senden(u, [zeile(1, "offline"), zeile(2, "online")])
    jetzt = time.time()
    with closing(konten.db()) as v, v:
        v.execute("UPDATE geraetelog SET empfangen = ? WHERE folge = 1", (int((jetzt - 61 * 86400) * 1000),))
        v.execute("UPDATE geraetelog SET empfangen = ? WHERE folge = 2", (int((jetzt - 59 * 86400) * 1000),))
    assert geraetelog.alte_loeschen() == 1
    with closing(konten.db()) as v:
        assert [z[0] for z in v.execute("SELECT folge FROM geraetelog")] == [2]
    assert geraetelog.KEEP_TAGE == 60


def test_der_taegliche_lauf_des_waechters_loescht_alte_zeilen(bw, monkeypatch):
    import waechter
    u = bw()
    senden(u, [zeile(1, "offline")])
    with closing(konten.db()) as v, v:
        v.execute("UPDATE geraetelog SET empfangen = ?", (int((time.time() - 90 * 86400) * 1000),))
    monkeypatch.setattr(waechter, "loeschungen_ausfuehren", lambda *a, **k: None)
    monkeypatch.setattr(waechter, "bildloeschungen_nachholen", lambda *a, **k: None)
    assert waechter.main(["loeschen"]) == 0
    assert anzahl() == 0


def test_konto_loeschen_nimmt_das_protokoll_mit(bw):
    u = bw()
    senden(u, [zeile(1, "offline")])
    senden(u, [zeile(1, "offline")], cookie=u.tom, geraet="geraet-tomtomtom")
    ida = konten.konto_per_email("ida@beispiel.invalid")["id"]
    with closing(konten.db()) as v, v:
        for t in ("geraetelog",):
            assert v.execute(f"SELECT count(*) FROM {t} WHERE konto = ?", (ida,)).fetchone()[0] == 1
    # Konto löschen geht nur ohne „einzige Organisatorin“; Tom ist es für das Stadtwochenende, Ida für die Beispielreise,
    # darum löst der Test die Sperre über die Mitgliedschaften
    with closing(konten.db()) as v, v:
        v.execute("DELETE FROM mitgliedschaften")
    konten.loeschen(ida)
    with closing(konten.db()) as v:
        assert v.execute("SELECT count(*) FROM geraetelog WHERE konto = ?", (ida,)).fetchone()[0] == 0
        assert v.execute("SELECT count(*) FROM geraetelog").fetchone()[0] == 1


# ---------- Leseweg ----------

def test_leseweg_zeigt_zeitleiste_und_markiert_fehler(bw, capsys):
    u = bw()
    senden(u, [zeile(1, "start", {"v": "abc", "online": True}), zeile(2, "haengt", {"p": "api/aufgaben", "a": "reise"}),
               zeile(3, "error", {"m": "x is not defined", "at": "app.js:12"})])
    assert geraetelog.main(["lesen", "ida@beispiel.invalid", "2"]) == 0
    aus = capsys.readouterr().out
    assert "haengt" in aus and "is not defined" in aus and "api/aufgaben" in aus
    assert [z for z in aus.splitlines() if z.startswith("!!")], aus
    assert geraetelog.main(["lesen", "niemand@beispiel.invalid"]) == 1
