"""Abmelden leert das Gerät (#778, PWA-11): Merker, Vorrat und Worker dieses Geräts sind danach weg, das wird nachgemessen;
liegt noch Ungesendetes da, fragt ein Fenster in der Mitte vorher nach. Nur erfundene Daten (Beispielreise, Konto Ida).

Schnittstelle, die diese Tests festlegen (Mein Konto, engine/app/konto.js):
  Formulare „Abmelden“ und „Auf allen Geräten abmelden“ tragen data-geraet-leeren; das Skript leert vor dem Absenden
  localStorage (Schlüssel rh-…), Cache Storage und Worker, misst nach und sendet dann; nur bei Ungesendetem
  (Schlüssel …-ausgang) kommt vorher ein Fenster (dialog.blatt) mit „Zurück“ und „Abmelden und verwerfen“.
"""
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
from playwright_pfad import PLAYWRIGHT  # noqa: E402
from test_anmeldung import abruf  # noqa: E402,F401
from test_bilder_konto import bw  # noqa: E402,F401  (Fixture)
from test_anmeldung import welt  # noqa: E402,F401  (Fixture)

import texte  # noqa: E402


def test_texte_in_allen_sprachen():
    for kuerzel in ("de", "en"):
        for k in ("konto.abmelden.titel", "konto.abmelden.text", "konto.abmelden.zurueck", "konto.abmelden.verwerfen"):
            assert texte.sprache(kuerzel).TEXTE.get(k), (kuerzel, k)


@pytest.mark.skipif(not PLAYWRIGHT.exists() or not shutil.which("node"), reason="Playwright fehlt")
@pytest.mark.parametrize("browser", ["chromium", "webkit"])
def test_abmelden_leert_geraet_und_fragt_bei_ungesendetem(bw, tmp_path, browser):
    u = bw()
    seite = tmp_path / "konto.html"
    seite.write_text(abruf(f"{u.kurl}/konto", cookie=u.ida)[2], encoding="utf-8")
    aus = subprocess.run(["node", str(Path(__file__).parent / "seiten_abmelden.mjs"), str(PLAYWRIGHT), str(seite),
                          str(ENGINE / "app" / "konto.js")], capture_output=True, text=True, timeout=180,
                         env={**os.environ, "RH_BROWSER": browser})
    assert aus.returncode == 0, aus.stderr[-2000:]
    e = json.loads(aus.stdout.strip().splitlines()[-1])
    assert not e["fehler"], e
    leer = {"rh": [], "fremd": "bleibt", "speicher": 0, "worker": 0}
    # ohne Ungesendetes: kein Fenster, Gerät leer (gemessen), abgemeldet
    assert e["leer"]["zustand"] == leer and e["leer"]["abmeldungen"] == 1, e["leer"]
    # mit Ungesendetem: Fenster in der Mitte, modal, mit zwei Knöpfen und dem Hinweis
    f = e["fenster"]
    assert f["mitte"] and f["modal"] and f["knoepfe"] == 2 and f["breite"] <= 390, f
    assert "noch nicht gesendet" in f["text"].lower() or "nicht gesendet" in f["text"].lower(), f
    # „Zurück“: nichts geleert, nicht abgemeldet, noch auf der Kontoseite
    z = e["zurueck"]
    assert z["abmeldungen"] == 0 and z["url"] == "/konto", z
    assert z["zustand"]["rh"] and z["zustand"]["speicher"] == 2, z
    # „Abmelden und verwerfen“: leer und abgemeldet
    assert e["verworfen"]["zustand"] == leer and e["verworfen"]["abmeldungen"] == 1, e["verworfen"]
    assert e["alleFenster"] is True
