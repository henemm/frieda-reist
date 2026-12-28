"""Vorgemerkte Eingaben mit eigener Kennung (#781, PWA-17). Seite: seiten_kennung_781.mjs (Dienst nachgestellt, beobachtet nur);
Dienst: echter Rückmeldedienst über die Fixtures aus test_kennung_776.py. Nur erfundene Daten (Beispielreise, Karl)."""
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
from test_bilder_eigen import _quelle  # noqa: E402
from test_kennung_776 import K1, K2, Art, parallel  # noqa: E402,F401
from test_rueckmeldungen import PDF, anfrage, belege_welt, dienst  # noqa: E402,F401  (Fixtures)
from test_anmeldung import welt  # noqa: E402,F401  (Fixture)
from test_trennung import zwei  # noqa: E402,F401  (Fixture)

KENNUNG = re.compile(r"^[A-Za-z0-9-]{16,64}\Z")


# ---------- Dienst: die Kennung entscheidet, nicht der Text ----------

@pytest.fixture(params=["rueckmeldung", "aufgabe"])
def art(request, belege_welt):
    return Art(request.param, *belege_welt)


def test_gleicher_text_mit_neuer_kennung_ist_ein_neuer_eintrag(art):
    """Zwei verschiedene Eingaben mit gleichem Text, sofort hintereinander: keine Doppelung."""
    c1, e1 = art.anlegen(K1)
    c2, e2 = art.anlegen(K2)
    assert (c1, c2) == (201, 201) and e1["id"] != e2["id"], (c1, c2, e1, e2)
    assert len(art.eintraege()) == 2


def test_gleiche_kennung_sofort_wiederholt_ist_ein_eintrag(art):
    c1, e1 = art.anlegen(K1)
    c2, e2 = art.anlegen(K1)
    assert c1 == 201 and c2 in (200, 201) and e1["id"] == e2["id"], (c1, c2)
    assert len(art.eintraege()) == 1


def test_alte_fassung_ohne_kennung_bleibt_gegen_doppeltes_senden_geschuetzt(belege_welt):
    """Eine Seite von vor #776 sendet ohne Kennung: der Schutz nach Inhalt gilt für sie weiter."""
    a = Art("rueckmeldung", *belege_welt)
    c1, e1 = a.anlegen(None)
    c2, e2 = a.anlegen(None)
    assert c1 == 201 and c2 in (200, 201) and e1["id"] == e2["id"], (c1, c2)
    assert len(a.eintraege()) == 1


def test_gleichzeitig_gleicher_text_zwei_kennungen_zwei_eintraege_dieselbe_ein_eintrag(belege_welt):
    a = Art("rueckmeldung", *belege_welt)
    aus = parallel([lambda: a.anlegen(K1)] * 3 + [lambda: a.anlegen(K2)] * 3)
    assert all(c in (200, 201) for c, _ in aus), aus
    assert len({e["id"] for _, e in aus}) == 2, aus
    assert len(a.eintraege()) == 2


# ---------- Seite: Kennung beim Vormerken, gleich bei jedem erneuten Senden ----------

@pytest.fixture(scope="module", params=["chromium", "webkit"])
def seiten(request, tmp_path_factory):
    if not PLAYWRIGHT.exists() or not shutil.which("node"):
        pytest.skip("Playwright fehlt")
    t = tmp_path_factory.mktemp("kennung781")
    bauen.bauen(_quelle(t), t / "web" / "beispiel")

    class Seiten(dict):
        def __missing__(self, name):
            aus = subprocess.run(["node", str(Path(__file__).parent / "seiten_kennung_781.mjs"), str(PLAYWRIGHT), str(t / "web"), name],
                                 capture_output=True, text=True, timeout=180, env={**os.environ, "RH_BROWSER": request.param})
            assert aus.returncode == 0, aus.stderr[-3000:]
            self[name] = json.loads(aus.stdout.strip().splitlines()[-1])
            return self[name]
    return Seiten()


def ablauf(seiten, name):
    e = seiten[name]
    assert "abbruch" not in e and e["fehler"] == [], (name, e)
    return e


def test_gleicher_text_zweimal_vorgemerkt_hat_zwei_kennungen(seiten):
    e = ablauf(seiten, "gleicher_text")
    k = [x["kennung"] for x in e["imAusgang"]]
    assert len(k) == 2 and all(KENNUNG.match(x) for x in k) and k[0] != k[1], e["imAusgang"]
    assert sorted(g["kennung"] for g in e["gesendet"]) == sorted(k), e["gesendet"]
    assert e["danach"] == [], "beide sind angekommen"


def test_verlorene_antwort_wiederholt_mit_derselben_kennung(seiten):
    e = ablauf(seiten, "antwort_verloren")
    assert len(e["imAusgang"]) == 1 and KENNUNG.match(e["imAusgang"][0]["kennung"]), e["imAusgang"]
    k = [g["kennung"] for g in e["gesendet"]]
    assert len(k) == 2 and k[0] == k[1] == e["imAusgang"][0]["kennung"], e["gesendet"]
    assert e["danach"] == []


def test_alter_eintrag_ohne_kennung_geht_nicht_verloren_und_behaelt_eine(seiten):
    e = ablauf(seiten, "alt_ohne_kennung")
    assert [x["text"] for x in e["nachLaden"]] == ["Von früher (Beispiel)"], "der Eintrag geht nicht verloren"
    k0 = e["nachLaden"][0]["kennung"]
    assert KENNUNG.match(k0) and e["gespeichert"] == [k0], "er hat jetzt eine Kennung, auch auf dem Gerät gespeichert"
    k = [g["kennung"] for g in e["gesendet"]]
    assert len(k) == 2 and k[0] == k[1] == k0, e["gesendet"]
    assert e["danach"] == []
