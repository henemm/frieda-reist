"""Versuch Weg C (#583): Fotos direkt im Claude-Chat hochladen über eine MCP-Apps-Oberfläche.

Spec: docs/specs/konnektor/bilder-583-chat-hochladen.md. Erfundene Konten und die beiden Beispielreisen.

Vertrag, den die Tests festhalten (Konstanten aus der Spezifikation der Erweiterung, Stand 2026-01-26,
https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx):
  Schalter          FR_CHAT_HOCHLADEN_KONTEN (Konto-Kennungen, durch Komma getrennt, Vorgabe leer = aus);
                    instanz.chat_hochladen_konten() -> set
  initialize        Konten im Schalter: capabilities.extensions["io.modelcontextprotocol/ui"] und capabilities.resources;
                    alle anderen: capabilities == {"tools": {}}
  resources/list    eine Ressource ui://frieda/hochladen, mimeType text/html;profile=mcp-app
  resources/read    contents[0]: uri, mimeType, text (HTML), _meta.ui.csp == {"connectDomains": [KN_BASIS]}
  tools/list        nur bild_hochladelink (außen image_upload_link): _meta.ui.resourceUri und _meta["ui/resourceUri"]
  tools/call        bild_hochladelink: content wie bisher, dazu structuredContent {link, minuten, max, ding}
  Rückmeldedienst   /hochladen/<token>: Access-Control-Allow-Origin, OPTIONS ohne Schreibwirkung, nie Allow-Credentials
  Texte             hochladen.app.* (unten NEUE_TEXTE) in allen Sprachen
  Browser           seiten_hochladen_app.mjs: nachgestellter Host (postMessage, ui/initialize, ui/notifications/…)
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ENGINE = Path(__file__).resolve().parents[1]
WURZEL = ENGINE.parent
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import instanz  # noqa: E402
import konten  # noqa: E402
import konnektor as kn  # noqa: E402
import texte  # noqa: E402
from conftest import meldet  # noqa: E402
from playwright_pfad import PLAYWRIGHT  # noqa: E402
from test_anmeldung import BASIS, abruf, kopf, welt  # noqa: E402,F401  (welt: Fixture)
from test_trennung import zwei  # noqa: E402,F401  (zwei: Fixture)
from test_bilder_eigen import KIM_MAIL, db_text, foto, klein_foto, mit_fotos, weitergeleitet  # noqa: E402,F401

SCHALTER = "FR_CHAT_HOCHLADEN_KONTEN"
ERWEITERUNG = "io.modelcontextprotocol/ui"
URI = "ui://frieda/hochladen"
MIME = "text/html;profile=mcp-app"
TOKEN = re.compile(r"/hochladen/([A-Za-z0-9_-]{20,})")
NEUE_TEXTE = ("hochladen.app.ressource_name", "hochladen.app.ressource_beschreibung", "hochladen.app.kein_link",
              "hochladen.app.keine_verbindung", "hochladen.app.keine_auswahl")


# ---------- Hilfen ----------

@pytest.fixture
def u(mit_fotos, monkeypatch):
    """Beide Reisen; Ida (Organisatorin), Karl (mitwirkend), Kim (Gast) der Beispielreise; Schalter zunächst leer."""
    monkeypatch.delenv(SCHALTER, raising=False)
    welt_ = mit_fotos()
    welt_.kim = konten.konto_per_email(KIM_MAIL)
    return welt_


def schalter(monkeypatch, *konten_):
    monkeypatch.setenv(SCHALTER, ",".join(k["id"] for k in konten_))


def konto_zugang(k):
    return {"konto_id": k["id"]}


def reise_zugang(person):
    return {"reise": "beispielreise", "person": person}


def rpc(zugang, methode, params=None, nid=1):
    return kn.antwort_fuer(zugang, {"jsonrpc": "2.0", "id": nid, "method": methode, "params": params or {}})


def ergebnis(zugang, methode, params=None):
    a = rpc(zugang, methode, params)
    assert "result" in a, a
    return a["result"]


def beide(u, person="karl"):
    """Beide Endpunkte für dieselbe Person: konto-weit (Konnektor „Frieda“) und je Reise."""
    k = {"karl": u.karl, "ida": u.a, "kim": u.kim}[person]
    return [konto_zugang(k), reise_zugang(person)]


def werkzeug_aussen(tools, intern="bild_hochladelink"):
    import schnittstelle
    aussen = {v: k for k, v in schnittstelle.NAMEN.items()}.get(intern, intern)
    return next((w for w in tools if w["name"] in (aussen, intern)), None)


def link_aufrufen(zugang, zu="O-01"):
    args = {"zu": zu, **({"reise": "beispielreise"} if "konto_id" in zugang else {})}
    return ergebnis(zugang, "tools/call", {"name": "bild_hochladelink", "arguments": args})


def text_aus(res):
    return "\n".join(c.get("text", "") for c in res.get("content") or [])


# ---------- Schalter ----------

def test_schalter_leer_fehlend_leerzeichen_und_umgebung_vor_datei(tmp_path, monkeypatch):
    datei = tmp_path / "einstellungen.env"
    monkeypatch.setenv("FR_EINSTELLUNGEN", str(datei))
    monkeypatch.delenv(SCHALTER, raising=False)
    assert instanz.chat_hochladen_konten() == set()            # Datei fehlt
    datei.write_text(f"{SCHALTER}=\n", encoding="utf-8")
    assert instanz.chat_hochladen_konten() == set()            # leer = aus
    datei.write_text(f"{SCHALTER}= k-1 , ,k-2,, \n", encoding="utf-8")
    assert instanz.chat_hochladen_konten() == {"k-1", "k-2"}
    monkeypatch.setenv(SCHALTER, "k-9")
    assert instanz.chat_hochladen_konten() == {"k-9"}          # Umgebung vor Datei


# ---------- AC-1: ohne Schalter bleibt alles, wie es ist ----------

def test_initialize_ohne_schalter_und_fuer_konten_ausserhalb(u, monkeypatch):
    for zugang in beide(u, "karl"):
        assert ergebnis(zugang, "initialize")["capabilities"] == {"tools": {}}, zugang
    schalter(monkeypatch, u.karl)
    for zugang in beide(u, "ida"):
        assert ergebnis(zugang, "initialize")["capabilities"] == {"tools": {}}, zugang


def test_resources_ohne_schalter_wie_unbekannte_methode(u, monkeypatch):
    for zugang in beide(u, "karl"):
        for methode, params in (("resources/list", {}), ("resources/read", {"uri": URI})):
            a = rpc(zugang, methode, params)
            assert a.get("error", {}).get("code") == -32601, (zugang, methode, a)
    schalter(monkeypatch, u.karl)
    for zugang in beide(u, "ida"):
        a = rpc(zugang, "resources/list")
        assert a.get("error", {}).get("code") == -32601, (zugang, a)


def test_tools_list_ausserhalb_byte_gleich(u, monkeypatch):
    """Byte-gleich: dieselbe JSON-Ausgabe wie mit leerem Schalter (dem Stand vor der Änderung), auch wenn ein anderes
    Konto im Schalter steht; nirgends _meta."""
    for person in ("karl", "ida"):
        for zugang in beide(u, person):
            monkeypatch.delenv(SCHALTER, raising=False)
            vorher = json.dumps(ergebnis(zugang, "tools/list"), ensure_ascii=False, sort_keys=False)
            assert "_meta" not in vorher and URI not in vorher, zugang
            anderes = u.a if person == "karl" else u.karl
            schalter(monkeypatch, anderes)
            nachher = json.dumps(ergebnis(zugang, "tools/list"), ensure_ascii=False, sort_keys=False)
            assert hashlib.sha256(nachher.encode()).hexdigest() == hashlib.sha256(vorher.encode()).hexdigest(), zugang


def test_werkzeug_ausserhalb_ohne_structured_content(u, monkeypatch):
    schalter(monkeypatch, u.karl)
    for zugang in beide(u, "ida"):
        res = link_aufrufen(zugang)
        assert not res.get("isError"), res
        assert TOKEN.search(text_aus(res)), res
        assert "structuredContent" not in res, res


# ---------- AC-2: Konten im Schalter, beide Endpunkte ----------

def test_initialize_im_schalter_meldet_erweiterung_und_ressourcen(u, monkeypatch):
    schalter(monkeypatch, u.karl)
    for zugang in beide(u, "karl"):
        caps = ergebnis(zugang, "initialize", {"protocolVersion": "2025-06-18"})["capabilities"]
        assert "tools" in caps and isinstance(caps.get("resources"), dict), (zugang, caps)
        assert not caps["resources"].get("subscribe"), caps
        assert ERWEITERUNG in (caps.get("extensions") or {}), (zugang, caps)


def test_resources_list_genau_eine_ressource(u, monkeypatch):
    schalter(monkeypatch, u.karl)
    for zugang in beide(u, "karl"):
        rs = ergebnis(zugang, "resources/list")["resources"]
        assert [r["uri"] for r in rs] == [URI], rs
        assert rs[0]["mimeType"] == MIME and rs[0].get("name"), rs
        assert meldet(rs[0]["name"], "hochladen.app.ressource_name"), rs


def test_resources_read_html_mit_texten_und_nur_eigener_domain(u, monkeypatch):
    schalter(monkeypatch, u.karl)
    for zugang in beide(u, "karl"):
        inhalt = ergebnis(zugang, "resources/read", {"uri": URI})["contents"]
        assert len(inhalt) == 1, inhalt
        c = inhalt[0]
        assert c["uri"] == URI and c["mimeType"] == MIME, c
        html = c["text"]
        assert html.lstrip().lower().startswith("<!doctype html"), html[:200]
        assert "{{" not in html and "}}" not in html and "@hochladen." not in html, "Platzhalter nicht ersetzt"
        for schluessel in ("seite.bild.hinweis_personen", "hochladen.auswaehlen", "hochladen.app.kein_link",
                           "hochladen.app.keine_verbindung", "hochladen.app.keine_auswahl"):
            assert meldet(html, schluessel), schluessel
        # keine fremden Ressourcen: kein src/href nach außen, keine externen Skripte
        for ziel in re.findall(r'\b(?:src|href|action)="([^"]*)"', html):
            assert not re.match(r"(?:[a-z]+:)?//", ziel, re.I), ziel
        ui = c["_meta"]["ui"]
        assert ui["csp"] == {"connectDomains": [BASIS]}, ui
        assert set(ui) <= {"csp", "prefersBorder"}, ui


def test_resources_read_unbekannte_adresse(u, monkeypatch):
    schalter(monkeypatch, u.karl)
    for zugang in beide(u, "karl"):
        for uri in ("ui://frieda/anderes", "ui://fremd/hochladen", "file:///etc/passwd", ""):
            a = rpc(zugang, "resources/read", {"uri": uri})
            assert "error" in a and "result" not in a, (uri, a)


def test_resources_read_in_der_sprache_der_anfrage(u, monkeypatch):
    schalter(monkeypatch, u.karl)
    a = kn.antwort_fuer({**reise_zugang("karl"), "sprache": "en"},
                        {"jsonrpc": "2.0", "id": 1, "method": "resources/read", "params": {"uri": URI}})
    html = a["result"]["contents"][0]["text"]
    assert meldet(html, "hochladen.auswaehlen", sprache="en") and meldet(html, "seite.bild.hinweis_personen", sprache="en")


def test_tools_list_im_schalter_nur_hochladelink_mit_meta(u, monkeypatch):
    schalter(monkeypatch, u.karl)
    for zugang in beide(u, "karl"):
        tools = ergebnis(zugang, "tools/list")["tools"]
        w = werkzeug_aussen(tools)
        assert w, [t["name"] for t in tools]
        assert w["_meta"]["ui"]["resourceUri"] == URI and w["_meta"]["ui/resourceUri"] == URI, w.get("_meta")
        andere = [t["name"] for t in tools if t is not w and "_meta" in t]
        assert andere == [], andere


# ---------- AC-3: structuredContent im Ergebnis ----------

def test_werkzeug_im_schalter_text_wie_bisher_und_structured_content(u, monkeypatch):
    schalter(monkeypatch, u.karl)
    for zugang in beide(u, "karl"):
        res = link_aufrufen(zugang)
        assert not res.get("isError"), res
        text = text_aus(res)
        assert meldet(text, "konnektor.bild_hochladelink.antwort"), text
        sc = res["structuredContent"]
        m = TOKEN.search(text)
        assert m and sc["link"] == f"{BASIS}/hochladen/{m.group(1)}", (text, sc)
        assert sc["minuten"] == konten.HOCHLADELINK_MINUTEN and sc["max"] == konten.HOCHLADELINK_FOTOS, sc
        assert isinstance(sc["ding"], str) and sc["ding"], sc
        alles = db_text()
        assert m.group(1) not in alles and hashlib.sha256(m.group(1).encode()).hexdigest() in alles
        z = konten.hochladelink_pruefen(m.group(1), "beispielreise")
        assert z and z["person"] == "karl" and z["zu"] == "O-01", z


def test_gast_im_schalter_dieselbe_ablehnung_ohne_token(u, monkeypatch):
    zugang = konto_zugang(u.kim)
    monkeypatch.delenv(SCHALTER, raising=False)
    vorher_res = ergebnis(zugang, "tools/call", {"name": "bild_hochladelink",
                                                  "arguments": {"reise": "beispielreise", "zu": "O-01"}})
    schalter(monkeypatch, u.kim)
    vorher = _links()
    res = ergebnis(zugang, "tools/call", {"name": "bild_hochladelink", "arguments": {"reise": "beispielreise", "zu": "O-01"}})
    assert res.get("isError") and "structuredContent" not in res, res
    assert text_aus(res) == text_aus(vorher_res), (res, vorher_res)
    assert _links() == vorher


def _links():
    from contextlib import closing
    with closing(konten.db()) as v:
        return v.execute("SELECT COUNT(*) FROM hochladelinks").fetchone()[0]


# ---------- AC-5: Köpfe für Anfragen zwischen Ursprüngen nur auf /hochladen/<token> ----------

SANDBOX = "null"    # iframe mit sandbox="allow-scripts": undurchsichtiger Ursprung


def _token(u):
    res = link_aufrufen(konto_zugang(u.karl))
    return TOKEN.search(text_aus(res)).group(1)


def _vorab(u, pfad):
    return abruf(f"{u.rurl}{pfad}", "OPTIONS", origin=None,
                 kopf={"Origin": SANDBOX, "Access-Control-Request-Method": "POST",
                       "Access-Control-Request-Headers": "content-type"})


def test_vorabfrage_auf_dem_link_ohne_schreibwirkung(u):
    token = _token(u)
    rest = konten.hochladelink_pruefen(token)["rest"]
    u.schreibweg.clear()
    s, h, _ = _vorab(u, f"/hochladen/{token}")
    assert s in (200, 204), s
    assert kopf(h, "Access-Control-Allow-Origin") in (["*"], [SANDBOX]), h
    assert "POST" in " ".join(kopf(h, "Access-Control-Allow-Methods")), h
    assert "content-type" in " ".join(kopf(h, "Access-Control-Allow-Headers")).lower(), h
    assert kopf(h, "Access-Control-Allow-Credentials") == [], h
    assert u.schreibweg == [] and konten.hochladelink_pruefen(token)["rest"] == rest


def test_post_auf_dem_link_traegt_die_koepfe_ohne_anmeldedaten(u):
    import http.client
    import urllib.parse
    token = _token(u)
    t = urllib.parse.urlsplit(u.rurl)
    for tok in (token, "x" * 43):     # auch die Ablehnung muss der Browser lesen können („Link abgelaufen“)
        c = http.client.HTTPConnection(t.hostname, t.port, timeout=60)
        c.request("POST", f"/hochladen/{tok}", body=klein_foto(),
                  headers={"Content-Type": "application/octet-stream", "Origin": SANDBOX, "Accept-Language": "de"})
        r = c.getresponse()
        r.read()
        h = r.getheaders()
        assert kopf(h, "Access-Control-Allow-Origin") in (["*"], [SANDBOX]), (tok, r.status, h)
        assert kopf(h, "Access-Control-Allow-Credentials") == [], h
        c.close()


@pytest.mark.parametrize("methode, pfad", [("OPTIONS", "/beispielreise/bilder?zu=O-01"), ("GET", "/beispielreise/rueckmeldungen"),
                                           ("OPTIONS", "/hochladen/"), ("OPTIONS", "/hochladen"),
                                           ("OPTIONS", "/beispielreise/belege")])
def test_andere_orte_ohne_koepfe(u, methode, pfad):
    s, h, _ = abruf(f"{u.rurl}{pfad}", methode, origin=None,
                    kopf={"Origin": SANDBOX, "Access-Control-Request-Method": "POST"})
    assert kopf(h, "Access-Control-Allow-Origin") == [] and kopf(h, "Access-Control-Allow-Credentials") == [], (pfad, h)


# ---------- AC-8, AC-9: Betrieb, Doku, Texte ----------

def test_einstellungen_und_betrieb_nennen_den_schalter():
    beispiel = (WURZEL / "betrieb" / "einstellungen.beispiel").read_text(encoding="utf-8")
    zeile = next((z for z in beispiel.splitlines() if SCHALTER in z), "")
    assert zeile, "Schalter fehlt in einstellungen.beispiel"
    assert re.search(rf"^#\s*{SCHALTER}=\s*$", beispiel, re.M), "Vorgabe leer (auskommentiert, ohne Wert)"
    betrieb = (WURZEL / "docs" / "betrieb.md").read_text(encoding="utf-8")
    assert SCHALTER in betrieb and "#583" in betrieb, "betrieb.md"
    absatz = betrieb[betrieb.index(SCHALTER) - 1500: betrieb.index(SCHALTER) + 1500]
    assert "Abbruch" in absatz and "frieda-test" in absatz, "Versuch und Abbruchkriterium in betrieb.md"
    konnektor = (WURZEL / "docs" / "konnektor.md").read_text(encoding="utf-8")
    assert URI in konnektor and SCHALTER in konnektor


def test_neue_texte_in_allen_sprachen_ohne_feste_zahlen():
    for kuerzel in texte.SPRACHEN:
        katalog = texte.sprache(kuerzel).TEXTE
        fehlt = [k for k in NEUE_TEXTE if k not in katalog]
        assert fehlt == [], (kuerzel, fehlt)
        for k in NEUE_TEXTE:   # Minuten und Fotos kommen aus konten.HOCHLADELINK_*, nie als feste Zahl
            assert not re.search(r"\b(30|10)\b", katalog[k]), (kuerzel, k)


def test_app_datei_ohne_fremde_ressourcen_und_ohne_feste_texte():
    html = (ENGINE / "hochladen_app.html").read_text(encoding="utf-8")
    assert not re.search(r"<script[^>]+src=", html, re.I) and not re.search(r"<link[^>]+href=", html, re.I)
    assert "@import" not in html and "url(http" not in html
    de = texte.sprache("de").TEXTE
    for k in ("hochladen.auswaehlen", "hochladen.app.kein_link", "seite.bild.hinweis_personen"):
        assert de[k] not in html, f"fester Text {k} in der Vorlage statt aus dem Katalog"
    # Brücke nach der Spezifikation: nur Nachrichten des Elternfensters
    for name in ("ui/initialize", "ui/notifications/initialized", "ui/notifications/tool-result", "ui/notifications/size-changed"):
        assert name in html, name
    assert "window.parent" in html and ".source" in html


# ---------- AC-4: Browsertest mit nachgestelltem Host ----------

def _browser_bereit():
    if not PLAYWRIGHT.exists() or not shutil.which("node"):
        pytest.skip("Playwright fehlt")


def _node(argumente, timeout=300):
    aus = subprocess.run(["node", str(Path(__file__).parent / "seiten_hochladen_app.mjs"), str(PLAYWRIGHT), *argumente],
                         capture_output=True, text=True, timeout=timeout, env={**os.environ, "RH_BROWSER": "chromium"})
    assert aus.returncode == 0, aus.stderr[-3000:]
    return json.loads(aus.stdout.strip().splitlines()[-1])


def _texte_fuer_browser():
    de = lambda k, **w: texte.t("de", k, **w)
    return {"hinweis": de("seite.bild.hinweis_personen"), "fertig": de("hochladen.fertig"),
            "abgelaufen": de("hochladen.abgelaufen_titel"), "keinLink": de("hochladen.app.kein_link")}


def test_browser_oberflaeche_im_nachgestellten_host(u, monkeypatch, tmp_path):
    _browser_bereit()
    schalter(monkeypatch, u.karl)
    html = ergebnis(konto_zugang(u.karl), "resources/read", {"uri": URI})["contents"][0]["text"]
    app = tmp_path / "app.html"
    app.write_text(html, encoding="utf-8")
    res = link_aufrufen(konto_zugang(u.karl))
    sc = res["structuredContent"]
    lokal = sc["link"].replace(BASIS, u.rurl)          # derselbe Token, am lokalen Dienst
    datei = tmp_path / "urlaubsfoto.jpg"
    datei.write_bytes(foto(1200, 800))
    u.schreibweg.clear()
    e = _node([str(app), json.dumps({**sc, "link": lokal}), f"{u.rurl}/hochladen/{'x' * 43}", str(datei),
               json.dumps(_texte_fuer_browser())])
    assert e["fehler"] == [], e["fehler"]
    a = e["aus"]
    # Normalfall: Handschlag, Hinweis vor dem Knopf, Foto kommt am Dienst an, Zeile zeigt „✓ hochgeladen“, Höhe gemeldet
    ok = a["ok"]
    assert ok["initialisiert"] and ok["hinweisVorKnopf"], ok
    assert ok["zeile"] and _texte_fuer_browser()["fertig"] in ok["zeile"], ok
    assert ok["hoehe"] and ok["hoehe"] > 0, ok
    w = weitergeleitet(u)
    assert w and w[-1][0] == "/beispielreise/bild_hochladen" and w[-1][1] == datei.read_bytes(), [x[0] for x in w]
    # abgelaufener Link
    assert _texte_fuer_browser()["abgelaufen"] in a["abgelaufen"]["text"], a["abgelaufen"]
    # kein Link im Ergebnis: keine Dateiauswahl, sondern die Bitte um einen neuen Link
    assert a["ohneLink"]["auswahl"] is False and _texte_fuer_browser()["keinLink"] in a["ohneLink"]["text"], a["ohneLink"]
    # fremde Nachricht (nicht vom Elternfenster): wird ignoriert
    assert a["fremd"]["auswahl"] is False and a["fremd"]["gesendet"] == 0, a["fremd"]
    # 360 px: keine Überbreite
    assert a["schmal"]["ueberbreite"] is False, a["schmal"]
