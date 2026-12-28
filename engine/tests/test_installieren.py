"""Hilfe zum Installieren (#783, PWA-24, BED-01, BED-02, BED-09): einmalige Karte auf der Reiseseite, Punkt „Als App installieren“
im Konto mit denselben Schritten wie bei den Benachrichtigungen, alle Sprachen."""
import functools
import html
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import anmeldung  # noqa: E402
import bauen  # noqa: E402
import texte  # noqa: E402
from playwright_pfad import PLAYWRIGHT  # noqa: E402
from test_pwa import mini_reise  # noqa: E402

KONTO = ("app.installieren.titel", "app.installieren.iphone.titel", "app.installieren.iphone.schritt1",
         "app.installieren.iphone.schritt2", "app.installieren.iphone.schritt3", "app.installieren.android.titel",
         "app.installieren.android.schritt1", "app.installieren.android.schritt2")
KARTE = ("seite.installhinweis.titel", "seite.installhinweis.iphone", "seite.installhinweis.android", "seite.installhinweis.verstanden",
         "seite.installhinweis.spaeter", "seite.installhinweis.installieren")
BRAUCHT_NODE = pytest.mark.skipif(not PLAYWRIGHT.exists() or not shutil.which("node"), reason="Playwright fehlt")


@pytest.mark.parametrize("sprache", texte.sprachen())
def test_texte_in_jeder_sprache(sprache):
    for k in KONTO + KARTE:
        assert texte.t(sprache, k) and texte.t(sprache, k) != k, (sprache, k)


def test_schritte_stehen_nur_einmal_und_gelten_auch_bei_den_mitteilungen(monkeypatch):
    """Keine zweite Fassung: Die Schritte bei den Benachrichtigungen kommen aus denselben Schlüsseln wie im Punkt des Kontos."""
    monkeypatch.setattr(anmeldung._anfrage, "sprache", "de", raising=False)
    quelle = (Path(__file__).resolve().parent.parent / "texte_de.py").read_text(encoding="utf-8")
    assert "konto.push.geraet.schritt" not in quelle
    d = json.loads(html.unescape(re.search(r'data-texte="([^"]*)"', anmeldung.push_geraet()).group(1)))
    for n in (1, 2, 3):
        assert d[f"schritt{n}"] == texte.t("de", f"app.installieren.iphone.schritt{n}")


def test_konto_hat_den_punkt_mit_beiden_wegen(monkeypatch):
    monkeypatch.setattr(anmeldung._anfrage, "sprache", "de", raising=False)
    seite = html.unescape(anmeldung.als_app_zeile())
    assert 'id="als-app"' in seite
    for k in KONTO:
        assert texte.t("de", k) in seite, k


@BRAUCHT_NODE
@pytest.mark.parametrize("browser", ["chromium", "webkit"])
def test_karte_im_browser(tmp_path, browser):
    web = tmp_path / "web"
    ziel = web / "test-abc"
    bauen.bauen(mini_reise(tmp_path), ziel)

    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            if "/api/" in self.path:
                self.send_response(404)
                self.end_headers()
                return
            del self.headers["If-Modified-Since"]
            super().do_GET()

    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(web)))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        aus = subprocess.run(["node", str(Path(__file__).parent / "installieren_browser.mjs"), str(PLAYWRIGHT),
                              f"http://localhost:{s.server_address[1]}/test-abc/", str(ziel)],
                             capture_output=True, text=True, timeout=180, env={**os.environ, "RH_BROWSER": browser})
    finally:
        s.shutdown()
    assert aus.returncode == 0, aus.stderr[-2000:]
    e = json.loads(aus.stdout.strip().splitlines()[-1])
    de = lambda k: texte.t("de", k)   # noqa: E731
    # iPhone (Safari): Weg über „Teilen“, ein Knopf
    assert e["iphone"]["titel"] == de("seite.installhinweis.titel") and e["iphone"]["text"] == de("seite.installhinweis.iphone")
    assert e["iphone"]["knoepfe"] == [de("seite.installhinweis.verstanden")] and e["iphone"]["rolle"] == "status"
    assert e["iphone"]["ueberLeiste"] and e["iphone"]["imBild"]
    assert e["iphoneNachTipp"] is None and e["merker"] == "1" and e["iphoneNeuGeladen"] is None
    # Android: nur mit Angebot des Browsers, zwei Knöpfe, „Installieren“ ruft das Angebot, „Später“ blendet für immer aus
    assert e["androidOhneAngebot"] is None
    assert e["android"]["text"] == de("seite.installhinweis.android")
    assert e["android"]["knoepfe"] == [de("seite.installhinweis.spaeter"), de("seite.installhinweis.installieren")]
    assert e["prompt"] == 1 and e["androidNachInstall"] is None
    assert e["androidSpaeter"] is None and e["androidNeuGeladen"] is None
    # installierte App, Eingabe, Fenster, neue Version
    assert e["alsApp"] is None
    assert e["mitEingabe"] is None and e["eingabeWeg"] is not None
    assert e["mitFenster"] is None and e["fensterZu"] is not None
    assert e["zugleich"] is False and e["mitVersion"] is None
    assert e["schmal"] and e["schmal"]["ueberLeiste"] and e["schmal"]["imBild"]
    assert e["fehler"] == []


@BRAUCHT_NODE
def test_konto_punkt_fehlt_in_der_installierten_app(tmp_path):
    """konto.js blendet den Punkt in der installierten App aus; im Browser bleibt er."""
    app = Path(__file__).resolve().parent.parent / "app"
    (tmp_path / "konto").mkdir()
    (tmp_path / "konto/index.html").write_text(
        f'<!doctype html><meta charset="utf-8"><body>{anmeldung.als_app_zeile()}<script src="/konto.js"></script></body>', encoding="utf-8")
    (tmp_path / "konto.js").write_bytes((app / "konto.js").read_bytes())
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(tmp_path)))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    skript = """
const [, , modul, url] = process.argv; const pw = await import(modul); const b = await pw.chromium.launch(); const aus = {};
for (const [name, init] of [["browser", () => {}], ["app", () => Object.defineProperty(navigator, "standalone", {get: () => true})]]) {
  const c = await b.newContext(); await c.addInitScript(init); const p = await c.newPage(); await p.goto(url);
  await p.waitForTimeout(300);
  aus[name] = await p.evaluate(() => { const d = document.getElementById("als-app"); return !!d && !d.hidden && d.getClientRects().length > 0; });
  await c.close();
}
await b.close(); console.log(JSON.stringify(aus));"""
    (tmp_path / "t.mjs").write_text(skript, encoding="utf-8")
    try:
        aus = subprocess.run(["node", str(tmp_path / "t.mjs"), str(PLAYWRIGHT), f"http://localhost:{s.server_address[1]}/konto/"],
                             capture_output=True, text=True, timeout=60)
    finally:
        s.shutdown()
    assert aus.returncode == 0, aus.stderr[-1500:]
    assert json.loads(aus.stdout.strip().splitlines()[-1]) == {"browser": True, "app": False}


def test_iphone_wortlaut_folgt_apples_handbuch_in_beiden_sprachen():
    """#783: „Teilen“ liegt in Safari standardmäßig hinter „…“; Menüzeile und Schalter heißen wie bei Apple."""
    for sprache, menue, schalter in (("de", "Zu Home-Bildschirm hinzufügen", "Als Web-App öffnen"),
                                     ("en", "Add to Home Screen", "Open as Web App")):
        s1, s2, karte = (texte.t(sprache, k) for k in ("app.installieren.iphone.schritt1", "app.installieren.iphone.schritt2",
                                                       "seite.installhinweis.iphone"))
        assert "„…“" in s1 or "“…”" in s1
        assert menue in s2 and schalter in s2 and menue in karte
        assert "…" in karte and ("unten" not in karte.lower() and "bottom" not in karte.lower())
