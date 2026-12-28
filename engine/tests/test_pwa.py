"""Tests für die PWA-Hülle (Issue #6): Manifest, Icons, sw.js mit Inhalts-Hash, Browser-Prüfung."""
import datetime
import functools
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bauen  # noqa: E402

WURZEL = Path(__file__).resolve().parent.parent.parent
# Playwright für die Browser-Prüfung: PLAYWRIGHT_MODUL oder ~/playwright-tool (fehlt beides, wird übersprungen)
from playwright_pfad import PLAYWRIGHT  # noqa: E402


def mini_reise(tmp_path):
    r = tmp_path / "reise"
    (r / "medien").mkdir(parents=True)
    from PIL import Image
    Image.new("RGB", (40, 30), "red").save(r / "medien/karte.png")
    (r / "plan.md").write_text("# Plan\n\n## Tagesplan\n\nTag 1\n\n![Karte](medien/karte.png)\n", encoding="utf-8")
    (r / "reise.json").write_text(json.dumps({
        "plan": "plan.md", "abschnitte": {"plan.md": {"Tagesplan": ["W-01", "plan"]}}}), encoding="utf-8")
    # reise.yaml ist Pflicht (#267): Eckdaten, eine Organisatorin, alle gebauten Bausteine außer Wünschen
    (r / "reise.yaml").write_text(yaml.safe_dump({
        "titel": "Testreise – Untertitel", "pfad": "test", "sprache": "de",
        "status": {"wert": "planung", "verlauf": [{"datum": datetime.date(2026, 10, 26), "wert": "planung", "wer": "Hanna"}]},
        "personen": {"hanna": {"name": "Hanna", "rolle": "organisator"}},
        "bausteine": ["varianten", "karte", "rueckmeldungen", "fragen", "aufgaben", "waechter"]},
        allow_unicode=True, sort_keys=False), encoding="utf-8")
    return r


def sw_daten(ziel):
    sw = (ziel / "sw.js").read_text(encoding="utf-8")
    version = re.search(r'const VERSION = "([0-9a-f]{12})"', sw).group(1)
    dateien = json.loads(re.search(r"const DATEIEN = (\[.*\]);", sw).group(1))
    return version, dateien


def test_huelle_vollstaendig(tmp_path):
    ziel = tmp_path / "dist"
    bauen.bauen(mini_reise(tmp_path), ziel)
    m = json.loads((ziel / "manifest.json").read_text(encoding="utf-8"))
    assert m["short_name"] == "Testreise" and m["start_url"] == "./" and m["scope"] == "./"
    for f in ("icon-180.png", "icon-192.png", "icon-512.png"):
        assert (ziel / f).stat().st_size > 0
    version, dateien = sw_daten(ziel)
    assert "medien/karte.png" in dateien and "index.html" in dateien and "sw.js" not in dateien
    # Pico CSS liegt lokal und wird vorab gespeichert, sonst öffnet die App offline ungestaltet
    assert "pico-2.1.1.min.css" in dateien and 'href="pico-2.1.1.min.css"' in (ziel / "index.html").read_text(encoding="utf-8")
    assert "Licensed under MIT" in (ziel / "pico-2.1.1.min.css").read_text(encoding="utf-8")[:300]
    assert {"leaflet-1.9.4.js", "leaflet-1.9.4.css"} <= set(dateien)
    assert "Leaflet 1.9.4" in (ziel / "leaflet-1.9.4.js").read_text(encoding="utf-8")[:200]
    assert all((ziel / f).exists() for f in dateien)
    html = (ziel / "index.html").read_text(encoding="utf-8")
    assert 'rel="manifest" href="manifest.json"' in html and 'register("sw.js")' in html
    assert 'rel="icon" type="image/png" sizes="32x32" href="icon-32.png"' in html and "icon-32.png" in dateien


def test_eigenes_app_symbol(tmp_path):
    from PIL import Image
    reise, ziel = mini_reise(tmp_path), tmp_path / "dist"
    bauen.bauen(reise, ziel)
    text_icon = (ziel / "icon-192.png").read_bytes()
    (reise / "medien/icon.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
                                           '<rect width="10" height="10" fill="#d23a2c"/></svg>', encoding="utf-8")
    bauen.bauen(reise, ziel)
    for g in (32, 180, 192, 512):
        im = Image.open(ziel / f"icon-{g}.png")
        assert im.size == (g, g) and im.mode == "RGB" and im.getpixel((g // 2, g // 2)) == (0xd2, 0x3a, 0x2c)
    assert (ziel / "icon-192.png").read_bytes() != text_icon
    m = json.loads((ziel / "manifest.json").read_text(encoding="utf-8"))
    assert {i["purpose"] for i in m["icons"]} == {"any", "maskable"}


def test_version_folgt_dem_inhalt(tmp_path):
    reise, ziel = mini_reise(tmp_path), tmp_path / "dist"
    bauen.bauen(reise, ziel)
    v1, _ = sw_daten(ziel)
    bauen.bauen(reise, ziel)
    assert sw_daten(ziel)[0] == v1            # nichts geändert -> kein Update-Hinweis
    (reise / "plan.md").write_text("# Plan\n\n## Tagesplan\n\nTag 1 geändert\n", encoding="utf-8")
    bauen.bauen(reise, ziel)
    v2, dateien = sw_daten(ziel)
    assert v2 != v1
    # das Bild wird nicht mehr verwendet: weder ausgeliefert noch vorab geladen
    assert "medien/karte.png" not in dateien and not (ziel / "medien/karte.png").exists()


@pytest.mark.skipif(not PLAYWRIGHT.exists() or not shutil.which("node"), reason="Playwright fehlt")
@pytest.mark.parametrize("browser", ["chromium", "webkit"])
def test_offline_im_browser(tmp_path, browser):
    web = tmp_path / "web"
    ziel = web / "test-abc"
    bauen.bauen(mini_reise(tmp_path), ziel)
    netz = {"an": True, "verz": 0}
    geladen = []

    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            if self.path.startswith("/__netz/"):
                netz["an"] = self.path.endswith("/an")
                self.send_response(204)
                self.end_headers()
            elif self.path.startswith("/__verz/"):
                netz["verz"] = int(self.path.rsplit("/", 1)[1]) / 1000
                self.send_response(204)
                self.end_headers()
            elif self.path.startswith("/__log/"):
                daten = json.dumps(geladen).encode()
                if self.path.endswith("/leeren"):
                    geladen.clear()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(daten)
            elif not netz["an"]:
                self.close_connection = True   # keine Antwort: Abbruch wie ohne Netz
            elif netz["verz"] and self.path.split("?")[0].endswith("/sw.js"):
                # Verzögert, mit dem Inhalt vom Eintreffen der Anfrage: wie eine Prüfung des Browsers, die den alten
                # Stand schon gelesen hat und noch läuft, wenn die Seite selbst prüft (#705)
                geladen.append(self.path.split("?")[0])
                inhalt = (web / self.path.split("?")[0].lstrip("/")).read_bytes()
                time.sleep(netz["verz"])
                self.send_response(200)
                self.send_header("Content-Type", "text/javascript")
                self.send_header("Content-Length", str(len(inhalt)))
                self.end_headers()
                self.wfile.write(inhalt)
            else:
                geladen.append(self.path.split("?")[0])
                # Immer den aktuellen Inhalt liefern: Der Test ändert sw.js mehrmals in derselben Sekunde, und die
                # sekundengenaue Änderungszeit ergäbe sonst „304 unverändert“ mit dem alten Inhalt (#154).
                del self.headers["If-Modified-Since"]
                super().do_GET()

    handler = functools.partial(Handler, directory=str(web))
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        aus = subprocess.run(["node", str(Path(__file__).parent / "pwa_browser.mjs"), str(PLAYWRIGHT),
                              f"http://localhost:{s.server_address[1]}/test-abc/", str(ziel)],
                             capture_output=True, text=True, timeout=120, env={**os.environ, "RH_BROWSER": browser})
    finally:
        s.shutdown()
    assert aus.returncode == 0, aus.stderr[-2000:]
    e = json.loads(aus.stdout.strip().splitlines()[-1])
    assert e["gespeichert"] == e["erwartet"]
    assert e["offlineTitel"] == "Testreise – Untertitel" and e["offlineBild"]
    assert e["offlineHinweis"] in (True, None)
    # Auf Zustände gewartet statt auf eine feste Zeit (#154): Der kaputte Versuch fand statt und ist entschieden,
    # beim Tippen übernimmt „neu“
    assert e["kaputtVersucht"] and e["kaputtEntschieden"]
    assert not e["kaputtHinweis"] and e["kaputtVersion"] == e["version1"]
    assert e["wartet"] == "neu"
    assert e["updateHinweis"] and e["version2"] == "neu" and e["speicherNachUpdate"] == 1
    # Update: unveränderte Dateien kommen aus dem alten Speicher, geladen wird nur sw.js (Issue #64).
    # Nach dem Neuladen fragt die Seite den Rückmeldedienst; die Seite selbst darf je nach Zeitpunkt vom Netz kommen.
    # sw.js darf mehrfach kommen: Der Browser prüft es bei jeder Registrierung und jedem Update-Aufruf neu (das
    # machte den Test gelegentlich rot, 25.10.2026). Entscheidend ist, dass sonst nichts nachgeladen wird.
    assert set(e["geladenBeimInstallieren"]) == {"/test-abc/sw.js"}, e["geladenBeimInstallieren"]
    assert {x for x in e["geladenBeimUpdate"] if "/api/" not in x} <= {"/test-abc/sw.js", "/test-abc/"}, e["geladenBeimUpdate"]
    # Manuelles Update im Fuß: Server gefragt, „Jetzt aktualisieren“ übernimmt den neuen Stand
    assert e["version3"] == "neu2" and "bereit" in e["fussBereit"]
    # #705: Die Prüfung des Browsers lief schon und hatte den alten Stand gelesen; „Auf Neueres prüfen“ findet trotzdem den
    # neuen Stand (oben), ohne neuen Stand fragt sie den Server genau zweimal und meldet „Server aktuell“ (den Vergleich auf
    # GitHub schaltet der Test ab), mit neuem Stand einmal
    assert e["zusammengelegtVersucht"], e
    assert e["keinNeuerStand"] == {"schluessel": "seite.rahmen.release.server_aktuell", "swAnfragen": 2,
                                   "installiert": False, "knopf": False}, e["keinNeuerStand"]
    if browser == "chromium":
        assert e["offlinePruefen"] == {"schluessel": "seite.rahmen.release.offline", "swAnfragen": 0}, e["offlinePruefen"]
    assert e["neuerStandEinmal"] == {"knopf": True, "swAnfragen": 1}, e["neuerStandEinmal"]
    if browser == "chromium":
        assert e["push"] == [{"titel": "Testreise", "text": "Neue Aufgabe für dich", "url": e["basis"] + h, "tag": "frieda-test"}
                             for h in ("#zu-tun", "#offen")]   # neue Adresse und alte (#215)
    assert e["fehler"] == []


def test_gleicher_inhalt_gleiche_version(tmp_path):
    """Mit anderer Hash-Saat (andere Reihenfolge in Python-Mengen) muss dieselbe Version herauskommen,
    sonst erscheint nach jeder Veröffentlichung „Neue Version bereit“ ohne neuen Inhalt. Geprüft an der
    Beispielreise, weil sie Route, Pläne, Karte und Punkte hat."""
    reise = WURZEL / "beispiel" / "reisen" / "beispielreise"
    versionen = []
    for saat in ("1", "2"):
        ziel = tmp_path / saat
        code = (f"import sys; sys.path.insert(0, {str(WURZEL / 'engine')!r}); import bauen, pathlib; "
                f"bauen.bauen(pathlib.Path({str(reise)!r}), pathlib.Path({str(ziel)!r}))")
        subprocess.run([sys.executable, "-c", code], check=True, capture_output=True,
                       env={**os.environ, "PYTHONHASHSEED": saat})
        versionen.append(sw_daten(ziel)[0])
    assert versionen[0] == versionen[1]


def test_umzug_service_worker(tmp_path, monkeypatch):
    """Ohne Umzug bleibt der Worker wie gehabt; mit Adresse räumt er auf und schickt Fenster zur neuen Domain."""
    monkeypatch.delenv("FR_UMZUG_NACH", raising=False)
    r = mini_reise(tmp_path)
    bauen.bauen(r, tmp_path / "alt")
    assert "const UMZUG_NACH = null;" in (tmp_path / "alt/sw.js").read_text(encoding="utf-8")
    bauen.bauen(r, tmp_path / "neu", "https://neu.example/")
    sw = (tmp_path / "neu/sw.js").read_text(encoding="utf-8")
    assert 'const UMZUG_NACH = "https://neu.example";' in sw and "__UMZUG__" not in sw
    assert "self.skipWaiting()" in sw and "registration.unregister()" in sw and "navigate" not in sw.split("function umziehen")[1].split("self.addEventListener")[0].replace("Client.navigate", "")
    html = (tmp_path / "neu/index.html").read_text(encoding="utf-8")
    assert html.count('if (location.origin !== "https://neu.example") location.replace("https://neu.example" + location.pathname') == 1
    assert "location.replace(" not in (tmp_path / "alt/index.html").read_text(encoding="utf-8").split("</head>")[0]
    monkeypatch.setenv("FR_UMZUG_NACH", "https://aus-umgebung.example")
    bauen.bauen(r, tmp_path / "env")
    assert 'const UMZUG_NACH = "https://aus-umgebung.example";' in (tmp_path / "env/sw.js").read_text(encoding="utf-8")


@pytest.mark.skipif(not PLAYWRIGHT.exists() or not shutil.which("node"), reason="Playwright fehlt")
@pytest.mark.parametrize("browser", ["chromium", "webkit"])
def test_reise_stand_im_browser(tmp_path, browser):
    """Epic #223 (#228, #229): Der Fuß nennt Reise-Stand, Zeit der Veröffentlichung in Ortszeit und das Release; ein Tipp auf die
    Nummer zeigt die Änderungen mit Person. Hält der Service Worker noch Stand 1, liefert api/stand trotzdem Stand 2 vom Server,
    der Hinweis „Neu: Reise-Stand 2“ erscheint, und „Aktualisieren“ lädt ihn."""
    import reisespeicher as rs
    reise = mini_reise(tmp_path)
    # Der Reise-Stand kommt aus dem Reisespeicher (#557); die Reise heißt wie ihr Ordner
    rs.vorgang_schreiben(reise.name, {p.relative_to(reise).as_posix(): p.read_bytes() for p in reise.rglob("*") if p.is_file()},
                         wer="Ida", werkzeug="trip_create", titel="Testreise angelegt")
    web = tmp_path / "web"
    ziel = web / "test-abc"
    bauen.bauen(reise, ziel)
    (reise / "plan.md").write_text((reise / "plan.md").read_text(encoding="utf-8") + "\nNoch ein Satz.\n", encoding="utf-8")
    rs.vorgang_schreiben(reise.name, {"plan.md": (reise / "plan.md").read_bytes()}, wer="Karl", werkzeug="item_update",
                         titel="Plan ergänzt")
    stand2 = tmp_path / "stand2"
    bauen.bauen(reise, stand2)
    server = {"nummer": 1}

    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            if self.path.startswith("/__stand/"):
                server["nummer"] = int(self.path.rsplit("/", 1)[1])
                self.send_response(204)
                self.end_headers()
            elif self.path.split("?")[0] == "/test-abc/api/stand":
                if server["nummer"] >= 2:
                    time.sleep(1)   # ab Stand 2 antwortet der Server spät: die Fußzeile steht vorher im Zwischenzustand „geändert“ (#321)
                daten =json.dumps({"veroeffentlicht": {"nummer": server["nummer"], "zeit": "2026-11-02T08:47:00Z"},
                                    "gesichert": {"nummer": server["nummer"], "zeit": "2026-11-02T08:46:00Z"},
                                    "zustand": "veroeffentlicht"}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(daten)
            elif "/api/" in self.path:
                self.send_response(404)
                self.end_headers()
            else:
                del self.headers["If-Modified-Since"]
                super().do_GET()

    handler = functools.partial(Handler, directory=str(web))
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        aus = subprocess.run(["node", str(Path(__file__).parent / "stand_browser.mjs"), str(PLAYWRIGHT),
                              f"http://localhost:{s.server_address[1]}/test-abc/", str(ziel), str(stand2)],
                             capture_output=True, text=True, timeout=120, env={**os.environ, "RH_BROWSER": browser})
    finally:
        s.shutdown()
    assert aus.returncode == 0, aus.stderr[-2000:]
    e = json.loads(aus.stdout.strip().splitlines()[-1])
    assert e["fuss"].startswith("Reise-Stand 1 · veröffentlicht 02.11., 09:47 Uhr"), e["fuss"]   # 08:47 UTC in Berlin
    assert [x.startswith("3.11.") for x in e["mitternacht"]] == [True, True, False], e["mitternacht"]   # 23:30 UTC: in Berlin der 3.11.
    if bauen.software_release()["kennung"]:
        assert " · Frieda Release" in e["fuss"], e["fuss"]
    assert e["listeSichtbar"] and e["ausgeklappt"] == "true" and len(e["liste"]) == 1
    assert e["liste"][0].startswith("1 · ") and "Ida: Testreise angelegt" in e["liste"][0], e["liste"]
    assert e["hinweis"].startswith("Neu: Reise-Stand 2."), e["hinweis"]
    assert e["apiStand"] == 2 and e["seiteNochAlt"] == 1
    assert e["fussNeu"].startswith("Reise-Stand 2 · veröffentlicht"), e["fussNeu"]
    assert e["fehler"] == []


# ---------- Manifest vollständig (#773, PWA-01) ----------

def _auf_adresse(basis, ref):
    from urllib.parse import urljoin
    return urljoin(basis, ref)


def test_manifest_der_reise_vollstaendig_und_id_gleich_bisheriger_startadresse(tmp_path):
    """id = die Startadresse, unter der die App bisher installiert wurde (ohne id gilt die Startadresse als Kennung): Eine
    schon installierte App wird durch das neue Feld nicht zu einer zweiten App. Der Pfad ist erfunden."""
    from urllib.parse import urlsplit
    ziel = tmp_path / "dist"
    bauen.bauen(mini_reise(tmp_path), ziel, pfad="/testreise-0123456789abcdef/")
    m = json.loads((ziel / "manifest.json").read_text(encoding="utf-8"))
    manifest_url = "https://beispiel.example/testreise-0123456789abcdef/manifest.json"
    start = _auf_adresse(manifest_url, m["start_url"])
    kennung = _auf_adresse(start, m["id"])           # id wird gegen den Ursprung der Startadresse aufgelöst
    assert urlsplit(kennung).path == urlsplit(start).path and urlsplit(kennung).netloc == urlsplit(start).netloc
    assert m["lang"] and m["name"] and m["short_name"] and m["display"] == "standalone" and m["scope"] and m["background_color"] and m["theme_color"]
    zweck = {(i["sizes"], i["purpose"]) for i in m["icons"]}
    assert {("192x192", "any"), ("512x512", "any"), ("192x192", "maskable"), ("512x512", "maskable")} <= zweck
    for i in m["icons"]:
        assert (ziel / i["src"]).stat().st_size > 0
    _, dateien = sw_daten(ziel)
    assert {"icon-maskable-192.png", "icon-maskable-512.png"} <= set(dateien)


def test_maskierbares_symbol_traegt_dasselbe_motiv_mit_sicherheitsrand(tmp_path):
    from PIL import Image
    reise, ziel = mini_reise(tmp_path), tmp_path / "dist"
    (reise / "medien/icon.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
                                           '<rect width="10" height="10" fill="#d23a2c"/></svg>', encoding="utf-8")
    bauen.bauen(reise, ziel, pfad="/testreise-0123456789abcdef/")
    for g in (192, 512):
        im = Image.open(ziel / f"icon-maskable-{g}.png")
        assert im.size == (g, g) and im.getpixel((g // 2, g // 2)) == (0xd2, 0x3a, 0x2c)
        assert im.getpixel((2, 2)) == (0xd2, 0x3a, 0x2c)      # Rand gefüllt, nie durchsichtig


def test_ohne_bekannten_pfad_kein_erfundenes_id_feld(tmp_path):
    ziel = tmp_path / "dist"
    bauen.bauen(mini_reise(tmp_path), ziel)
    assert "id" not in json.loads((ziel / "manifest.json").read_text(encoding="utf-8"))


def test_deploy_reicht_den_pfad_der_seite_an_den_bau(tmp_path):
    deploy = (Path(__file__).resolve().parent.parent.parent / "betrieb/deploy.sh").read_text(encoding="utf-8")
    assert "FR_SEITEN_PFAD" in deploy and "bauen.py" in deploy


def test_manifest_des_kontos_vollstaendig():
    from PIL import Image
    app = Path(__file__).resolve().parent.parent / "app"
    marke = Path(__file__).resolve().parent.parent / "marke"
    m = json.loads((app / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert m["id"] == m["start_url"] == "/konto" and m["lang"]
    assert {("192x192", "maskable"), ("512x512", "maskable"), ("192x192", "any"), ("512x512", "any")} <= \
        {(i["sizes"], i.get("purpose", "any")) for i in m["icons"]}
    import konnektor
    for i in m["icons"]:
        assert i["src"] in konnektor.FESTE_DATEIEN
    for g in (192, 512):
        assert Image.open(marke / f"icon-maskable-{g}.png").size == (g, g)


def test_jedes_symbol_des_konto_manifests_hat_seine_nginx_weiche():
    """Auf dem Server gelangt nur an den Dienst, was in nginx-konnektor-orte.inc steht (#773: sonst 404 für das neue Symbol)."""
    app = Path(__file__).resolve().parent.parent / "app"
    orte = (Path(__file__).resolve().parent.parent.parent / "betrieb/vorlagen/nginx-konnektor-orte.inc").read_text(encoding="utf-8")
    m = json.loads((app / "manifest.webmanifest").read_text(encoding="utf-8"))
    for i in m["icons"]:
        assert f"location = {i['src']} " in orte, i["src"]
