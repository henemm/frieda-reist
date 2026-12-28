"""„Ohne Netz“ oder „Frieda ist gerade gestört“ (#777, Spec docs/specs/fast/fix-777-netz-oder-dienst.md): AC-1 bis AC-8.

Schnittstelle, die diese Tests festlegen:
  Zeile        #offline unter der Kopfzeile, Texte seite.rahmen.offline und seite.rahmen.gestoert; Nachfrage api/gesund alle 15 s
  Ersatzseite  Service Worker, Texte seite.ersatz.… in der Sprache der Reise, ohne weitere Dateien
Die Abläufe stehen in seiten_netz_oder_dienst.mjs und beobachten nur. Nur erfundene Daten (Beispielreise, Ida)."""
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
import texte  # noqa: E402
from playwright_pfad import PLAYWRIGHT  # noqa: E402
from test_bilder_eigen import _quelle  # noqa: E402

OHNE_NETZ = "Ohne Netz: gespeicherter Stand."
GESTOERT = "Frieda ist gerade gestört: gespeicherter Stand."
KEINE_VERBINDUNG = re.compile(r"keine Verbindung|no connection", re.I)


@pytest.fixture(scope="module", params=["chromium", "webkit"])
def seiten(request, tmp_path_factory):
    """{ablauf: Beobachtungen} je Browser; ein Ablauf läuft erst, wenn ein Test ihn liest."""
    if not PLAYWRIGHT.exists() or not shutil.which("node"):
        pytest.skip("Playwright fehlt")
    t = tmp_path_factory.mktemp("netz")
    bauen.bauen(_quelle(t), t / "web" / "beispiel")

    class Seiten(dict):
        def __missing__(self, name):
            aus = subprocess.run(["node", str(Path(__file__).parent / "seiten_netz_oder_dienst.mjs"), str(PLAYWRIGHT), str(t / "web"), name],
                                 capture_output=True, text=True, timeout=180, env={**os.environ, "RH_BROWSER": request.param})
            assert aus.returncode == 0, aus.stderr[-3000:]
            self[name] = json.loads(aus.stdout.strip().splitlines()[-1])
            return self[name]
    return Seiten()


def ablauf(seiten, name):
    e = seiten[name]
    assert "abbruch" not in e and e["fehler"] == [], (name, e)
    return e


# ---------- AC-1 bis AC-4: welche Zeile steht, und wann sie geht ----------

@pytest.mark.parametrize("fall, satz", [("weg", OHNE_NETZ), ("502", GESTOERT)])
def test_zeile_beim_oeffnen_aus_dem_speicher(seiten, fall, satz):
    e = ablauf(seiten, "start_" + fall)
    assert e["vorher"] == "" and e["titel"], e
    assert e["zeile"] == satz and e["bleibt"] == satz and e["danach"] == "", e


def test_haengende_antwort_erst_nach_10_s(seiten):
    e = ablauf(seiten, "haengt")
    assert e["nach9"] == "" and e["nach10"] == OHNE_NETZ, e


def test_wieder_netz_heisst_nicht_wieder_da(seiten):
    e = ablauf(seiten, "geraet_ohne_netz")
    assert e["zeile"] == e["bleibt"] == OHNE_NETZ, e
    assert e["gestoert"] == GESTOERT and e["danach"] == "", e


def test_ausgang_geht_ohne_ereignis_online_hinaus(seiten):
    e = ablauf(seiten, "ausgang")
    assert e["zeile"] == GESTOERT and e["wartet"] == 1, e
    assert e["danach"] == "" and e["rest"] == 0 and e["gesendet"] == 1, e


# ---------- AC-5: keine Störung ----------

def test_keine_zeile_ohne_stoerung(seiten):
    z = ablauf(seiten, "keine_stoerung")["zeilen"]
    assert {k: v for k, v in z.items() if k.endswith("_antwort")} == dict.fromkeys(
        ["abgelehnt_antwort", "zu_viele_antwort", "nur_eine_handlung_antwort"], "nein"), z
    assert not any(v for k, v in z.items() if not k.endswith("_antwort")), z


# ---------- AC-6: Seitenaufruf ----------

@pytest.mark.parametrize("fall", ["weg", "502"])
def test_seitenaufruf_zeigt_gespeicherten_stand(seiten, fall):
    assert ablauf(seiten, "seite_mit_stand_" + fall)["titel"]


@pytest.mark.parametrize("fall, titel, satz", [
    ("weg", "Kein Netz", "Sobald du wieder Netz hast, versuch es noch einmal."),
    ("502", "Frieda ist gerade gestört", "Versuch es in ein paar Minuten noch einmal.")])
def test_ersatzseite_ohne_gespeicherten_stand(seiten, fall, titel, satz):
    e = ablauf(seiten, "seite_ohne_stand_" + fall)
    s = e["seite"]
    assert s["titel"] == titel and satz in s["text"] and "auf deinem Gerät noch nicht gespeichert" in s["text"], e
    assert s["knopf"] == "Nochmal versuchen" and s["lang"] == "de" and not s["breit"] and s["fremd"] == 0, e
    assert e["titel"], e


# ---------- AC-7: Wortwahl ----------

def test_bereiche_sagen_bei_stoerung_nicht_keine_verbindung(seiten):
    t = ablauf(seiten, "meldungen")["texte"]
    for ort, text in t.items():
        assert not KEINE_VERBINDUNG.search(text) and "mit Netz" not in text, (ort, KEINE_VERBINDUNG.findall(text))
    assert "Frieda ist gerade nicht erreichbar" in t["rueckmeldungen"] and "Frieda ist gerade nicht erreichbar" in t["ag"], t


@pytest.mark.parametrize("sprache", sorted(texte.sprachen()))
def test_texte_in_jeder_sprache(sprache):
    t = texte.sprache(sprache).TEXTE
    for k in ("seite.rahmen.offline", "seite.rahmen.gestoert", "seite.ersatz.netz_titel", "seite.ersatz.netz_text",
              "seite.ersatz.dienst_titel", "seite.ersatz.dienst_text", "seite.ersatz.nochmal"):
        assert t.get(k), k
    assert [k for k, v in t.items() if k.startswith("seite.") and isinstance(v, str) and KEINE_VERBINDUNG.search(v)] == []


# ---------- AC-8: Lage und angefangene Eingabe ----------

def test_zeile_verdeckt_nichts(seiten):
    e = ablauf(seiten, "lage")
    assert e["zeile"] == GESTOERT, e
    o, g = e["oben"], e["gescrollt"]
    assert o["zeile"]["oben"] >= max(o["titel"]["unten"], o["unter"]["unten"]) - 1 and o["main"]["oben"] >= o["zeile"]["unten"] - 1, o
    assert -1 <= g["zeile"]["oben"] <= 60, ("beim Scrollen nicht oben", g)
    for lage in (o, g):
        assert lage["neu"]["oben"] >= lage["zeile"]["unten"] and lage["fd"]["oben"] >= lage["zeile"]["unten"], lage
        assert lage["zeile"]["links"] >= 0 and lage["zeile"]["rechts"] <= 390 and not lage["breit"], lage
    assert e["knoepfe"] == 0, e


def test_angefangene_eingabe_bleibt(seiten):
    for name, w in ablauf(seiten, "eingabe")["werte"].items():
        assert w == {"zeilen": [OHNE_NETZ, GESTOERT, ""], "wert": "Angefangen (Beispiel)"}, name
