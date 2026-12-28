"""Frische Daten bei Rückkehr in die App (#775, PWA-05): bei Rückkehr kommen Rückmeldungen, Aufgaben und Packstand von selbst,
ohne Neuladen und ohne beim Tippen zu stören. Die Abläufe stehen in seiten_frische_daten.mjs und beobachten nur.
Nur erfundene Daten (Beispielreise, Karl)."""
import json
import os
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
from test_bilder_eigen import _quelle  # noqa: E402


@pytest.fixture(scope="module", params=["chromium", "webkit"])
def seiten(request, tmp_path_factory):
    if not PLAYWRIGHT.exists() or not shutil.which("node"):
        pytest.skip("Playwright fehlt")
    t = tmp_path_factory.mktemp("frisch")
    bauen.bauen(_quelle(t), t / "web" / "beispiel")

    class Seiten(dict):
        def __missing__(self, name):
            aus = subprocess.run(["node", str(Path(__file__).parent / "seiten_frische_daten.mjs"), str(PLAYWRIGHT), str(t / "web"), name],
                                 capture_output=True, text=True, timeout=180, env={**os.environ, "RH_BROWSER": request.param})
            assert aus.returncode == 0, aus.stderr[-3000:]
            self[name] = json.loads(aus.stdout.strip().splitlines()[-1])
            return self[name]
    return Seiten()


def ablauf(seiten, name):
    e = seiten[name]
    assert "abbruch" not in e and e["fehler"] == [], (name, e)
    return e


@pytest.mark.parametrize("ereignis", ["visibilitychange", "focus", "pageshow"])
def test_rueckkehr_holt_neue_daten_ohne_neuladen(seiten, ereignis):
    e = ablauf(seiten, "holt_neues")
    s = e["je"][ereignis]
    assert (s["rm"], s["ag"], s["ps"]) == (s["erwartet"],) * 3, s
    assert s["marke"] == 1, "die Seite wurde neu geladen"
    assert s["zahl"] == str(s["erwartet"]), "die Zahl der offenen Aufgaben am Reiter zeigt das Neue"


def test_viele_ereignisse_fragen_nur_einmal(seiten):
    assert ablauf(seiten, "nicht_dauernd")["abrufe"] <= 1


def test_rueckkehr_stoert_keine_eingabe(seiten):
    e = ablauf(seiten, "eingabe")
    w = e["waehrend"]
    assert w["wert"] == "Angefangen (Beispiel)" and w["offen"] is True and w["fokus"] == "TEXTAREA", w
    assert w["y"] == 400, w
    assert (w["rm"], w["ag"]) == (1, 1), "die Daten sind trotzdem schon da"
    assert (e["danach"]["rm"], e["danach"]["ag"]) == (1, 1)


def test_aufgeklapptes_und_rollstand_bleiben(seiten):
    e = ablauf(seiten, "aufgeklappt")
    assert e["details"] >= 1, "die Beispielreise zeigt auf der Startseite ein Aufklappen"
    assert e["nachher"]["rm"] == 1
    assert e["nachher"]["offen"][0] is True and e["nachher"]["y"] == 300, e["nachher"]


def test_gleiche_daten_zeichnen_nichts_neu(seiten):
    assert ablauf(seiten, "unveraendert")["bleibt"] is True


def test_ohne_netz_bleibt_der_gespeicherte_stand(seiten):
    e = ablauf(seiten, "ohne_netz")
    assert e["vorher"]["rm"] == e["nachher"]["rm"] == 1 and e["vorher"]["ag"] == e["nachher"]["ag"] == 1, e
    assert e["zeile"] != "", "die Zeile sagt, dass das Netz fehlt"


def test_aeltere_antwort_ueberschreibt_eigene_aenderung_nicht(seiten):
    e = ablauf(seiten, "eigene_aenderung")
    assert e["speichern"] == "ok"
    assert "Zug prüfen (Beispiel)" in e["nachher"], e
