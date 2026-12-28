"""Geräteprotokoll im Browser (#784, PWA-25): Kontoseite und gebaute Reiseseite, Dienst nachgestellt (seiten_geraetelog.mjs).
Zugesagt ist: Fehler, Hänger und Netzwechsel kommen an den Dienst; nie Namen, Einträge, Notizen, Suchtexte, E-Mail-Adressen
oder Zugangs-Links; nichts davon ist in der App zu sehen. Nur erfundene Daten (Beispielreise, Ida, Karl).
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bauen  # noqa: E402
from playwright_pfad import PLAYWRIGHT  # noqa: E402
from test_anmeldung import abruf, welt  # noqa: E402,F401
from test_bilder_eigen import _quelle  # noqa: E402
from test_bilder_konto import bw  # noqa: E402,F401
from test_geraetelog import GEHEIM  # noqa: E402

SKRIPT = ENGINE / "app" / "geraetelog.js"
ohne_browser = pytest.mark.skipif(not PLAYWRIGHT.exists() or not shutil.which("node"), reason="Playwright fehlt")


def _node(angaben, seite, browser):
    aus = subprocess.run(["node", str(Path(__file__).parent / "seiten_geraetelog.mjs"), str(PLAYWRIGHT), json.dumps(angaben), seite],
                         capture_output=True, text=True, timeout=300, env={**os.environ, "RH_BROWSER": browser})
    assert aus.returncode == 0, aus.stderr[-3000:]
    return json.loads(aus.stdout.strip().splitlines()[-1])


_CACHE = {}


@pytest.fixture(params=["chromium", "webkit"])
def ablaeufe(request, tmp_path_factory, bw):
    """Beide Seiten je Browser -> {seite: {ablauf: Beobachtung}}; die Abläufe laufen einmal je Browser und Prozess."""
    if not PLAYWRIGHT.exists() or not shutil.which("node"):
        pytest.skip("Playwright fehlt")
    if request.param in _CACHE:
        return _CACHE[request.param]
    t = tmp_path_factory.mktemp("geraetelog")
    bauen.bauen(_quelle(t), t / "web" / "beispiel")
    u = bw()
    (t / "konto.html").write_text(abruf(f"{u.kurl}/konto", cookie=u.ida)[2], encoding="utf-8")
    angaben = {"konto": str(t / "konto.html"), "skript": str(SKRIPT), "web": str(t / "web")}

    class Seiten(dict):
        def __missing__(self, seite):
            self[seite] = _node(angaben, seite, request.param)
            return self[seite]
    _CACHE[request.param] = Seiten()
    return _CACHE[request.param]


def _alles(e):
    return json.dumps([e["gesendet"], e["speicher"]], ensure_ascii=False)


def _arten(e):
    return [z["k"] for body in e["gesendet"] for z in body["zeilen"]]


@ohne_browser
@pytest.mark.parametrize("seite", ["konto", "reise"])
def test_fehler_kommen_an_ohne_inhalte_und_ohne_sichtbare_aenderung(ablaeufe, seite):
    e = ablaeufe[seite]["fehler"]
    assert not e["fehler"] or all("Cannot read" in x or "Tante" in x for x in e["fehler"]), e["fehler"]
    arten = _arten(e)
    assert "error" in arten and "rejection" in arten, e
    for g in GEHEIM:
        assert g not in _alles(e), (g, e)
    assert e["vorher"] == e["nachher"], "der Text der Seite hat sich geändert"


@ohne_browser
@pytest.mark.parametrize("seite", ["konto", "reise"])
def test_haenger_wird_gemeldet_nur_mit_pfad(ablaeufe, seite):
    e = ablaeufe[seite]["haengt"]
    r = e["ergebnis"]
    assert r["okStatus"] == 200 and r["fehlerStatus"] == 500, r
    zeilen = [z for b in e["gesendet"] for z in b["zeilen"]]
    assert [z for z in zeilen if z["k"] == "haengt" and z["d"]["p"] == "api/haengt"], zeilen
    req = {z["d"]["r"] for z in zeilen if z["k"] == "req"}
    assert {"abbruch", "h500"} <= req and not [z for z in zeilen if z["k"] == "req" and z["d"]["p"] == "api/ich"], zeilen
    for g in GEHEIM:
        assert g not in _alles(e), (g, e)
    assert "?" not in json.dumps(zeilen)
    assert e["vorher"] == e["nachher"]


@ohne_browser
@pytest.mark.parametrize("seite", ["konto", "reise"])
def test_offline_und_rueckkehr_stehen_im_protokoll(ablaeufe, seite):
    e = ablaeufe[seite]["offline"]
    arten = _arten(e)
    assert "offline" in arten and "online" in arten, e


@ohne_browser
@pytest.mark.parametrize("seite", ["konto", "reise"])
def test_dienstfehler_stoeren_die_seite_nicht(ablaeufe, seite):
    e = ablaeufe[seite]["dienstfehler"]
    assert not e["fehler"], e
    assert e["nach500"] >= 1 and e["stand500"], e
    assert e["spaeter"] == e["nach401"], ("nach 401 weitere Versuche", e)


def test_skript_laesst_sich_in_die_reiseseite_einbetten():
    js = SKRIPT.read_text(encoding="utf-8")
    assert "</script" not in js.lower() and "<!--" not in js


@ohne_browser
def test_gebaute_reiseseite_traegt_das_skript_einmal(tmp_path):
    bauen.bauen(_quelle(tmp_path), tmp_path / "web" / "beispiel")
    seiten = list((tmp_path / "web" / "beispiel").rglob("index.html"))
    assert seiten
    treffer = [s for s in seiten if "FriedaGeraetelog" in s.read_text(encoding="utf-8")]
    assert treffer, "kein Seitenskript mit Geräteprotokoll"
    for s in treffer:
        h = s.read_text(encoding="utf-8")
        assert len(re.findall(r'window\.FRIEDA_ANSICHT = "reise"', h)) == 1
        assert "__GERAETELOG__" not in h


@ohne_browser
@pytest.mark.parametrize("seite", ["konto", "reise"])
def test_auf_dem_geraet_halten_ereignisse_sieben_tage(ablaeufe, seite):
    e = ablaeufe[seite]["frist"]
    assert not e["fehler"] and "error" not in e["arten"] and "hidden" in e["arten"] and "shown" in e["arten"], e
