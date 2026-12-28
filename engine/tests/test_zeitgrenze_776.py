"""Zeitgrenze jeder Anfrage und Kennung je Eingabe (#776, Spec docs/specs/fast/fix-776-zeitgrenze.md), Seite der Browser:
AC-1 bis AC-4, AC-6 (zweiter Klick) und AC-9. Den Dienst prüft test_kennung_776.py.

Schnittstelle, die diese Tests festlegen:
  Grenzen     10 s; 120 s für Belege und große statische Dateien; 200 s für Reise-Status, Foto hochladen und entfernen und
              den Hochlade-Link; 10 min je Datei beim Vorab-Speichern. Sie hängen an setTimeout (vorgestellte Uhr) und gelten
              bis zum Ende des Antwortinhalts.
  Kennung     Kopfzeile X-Frieda-Kennung, 16 bis 64 Zeichen aus A–Z, a–z, 0–9 und „-“. Sie bleibt über das Neuladen erhalten,
              solange derselbe Inhalt nicht angekommen ist.
  Abläufe     seiten_zeitgrenze.mjs (Seiten, Dienst nachgestellt) und sw_zeitgrenze.mjs (Service Worker) beobachten nur.
Nur erfundene Daten (Beispielreise, Ida).
"""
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

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bauen  # noqa: E402
import konnektor as kn  # noqa: E402
import rueckmeldungen as rm  # noqa: E402
import texte  # noqa: E402
from playwright_pfad import PLAYWRIGHT  # noqa: E402
from test_bilder_eigen import _quelle, foto  # noqa: E402
from test_pwa import mini_reise  # noqa: E402

KENNUNG = re.compile(r"^[A-Za-z0-9-]{16,64}\Z")
K_ALT = "11112222-3333-4444-8555-666677778888"
KEINE_VERBINDUNG = re.compile("keine Verbindung", re.I)   # Hochladeseite der App
NICHT_ERREICHBAR = "Frieda ist gerade nicht erreichbar"    # Reiseseite und Hochlade-Link, neutral seit #777
TECHNISCH = re.compile(r"Error|abort|signal|fetch|undefined|\[object", re.I)
ohne_browser = pytest.mark.skipif(not PLAYWRIGHT.exists() or not shutil.which("node"), reason="Playwright fehlt")


def de(schluessel, **werte):
    return texte.t("de", schluessel, **werte)


def _node(skript, *argumente, browser="chromium", timeout=600):
    aus = subprocess.run(["node", str(Path(__file__).parent / skript), *map(str, argumente)], capture_output=True, text=True,
                         timeout=timeout, env={**os.environ, "RH_BROWSER": browser})
    assert aus.returncode == 0, aus.stderr[-3000:]
    return json.loads(aus.stdout.strip().splitlines()[-1])


def _link_seite():
    """Die Seite hinter dem Hochlade-Link, wie der Dienst sie ausliefert (ohne die Köpfe der Antwort)."""
    z = {"reise": "beispielreise", "person": "karl", "konto": 0, "zu": "O-01", "rest": 10, "ablauf": 4102444800}
    return rm.hochladen_seite("de", z)[0]


def _konto_seite():
    t = {k: de("konto.push.geraet." + k) for k in ("fehler", "ausschalten", "an", "einschalten")}
    return ("<!doctype html><meta charset=utf-8><title>Konto</title>"
            f"<div id=\"push-geraet\" hidden data-schluessel=\"AAAA\" data-texte='{json.dumps(t, ensure_ascii=False)}'></div>"
            f"<div id=\"push-geraet-aus\" hidden></div><script>{(ENGINE / 'app' / 'konto.js').read_text(encoding='utf-8')}</script>")


@pytest.fixture(scope="module", params=["chromium", "webkit"])
def seiten(request, tmp_path_factory):
    """Gebaute Seiten für den nachgestellten Dienst -> {ablauf: Beobachtungen}, je Browser."""
    if not PLAYWRIGHT.exists() or not shutil.which("node"):
        pytest.skip("Playwright fehlt")
    t = tmp_path_factory.mktemp("zeitgrenze")
    bauen.bauen(_quelle(t), t / "web" / "beispiel")
    with pytest.MonkeyPatch.context() as m:
        m.setenv("RM_SEITEN", str(t / "leer"))
        m.setattr(rm.konten, "konto", lambda i: {"name": "Karl"})
        m.setattr(texte._aufruf, "sprache", "de", raising=False)
        (t / "link.html").write_bytes(_link_seite())
        (t / "app.html").write_text(kn.app_html(), encoding="utf-8")
    (t / "konto.html").write_text(_konto_seite(), encoding="utf-8")
    (t / "beleg.pdf").write_bytes(b"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\ntrailer\n%%EOF\n")
    for name, breite in (("a.jpg", 400), ("b.jpg", 500)):
        (t / name).write_bytes(foto(breite, 300))
    angaben = {"web": str(t / "web"), "app": str(t / "app.html"), "link": str(t / "link.html"), "konto": str(t / "konto.html"),
               "pdf": str(t / "beleg.pdf"), "fotos": [str(t / "a.jpg"), str(t / "b.jpg")],
               "sc": {"ding": "Beispielort", "max": 10, "minuten": 30}}

    class Seiten(dict):   # jeder Ablauf läuft erst, wenn ein Test ihn liest: So verteilt pytest-xdist sie, ohne alles je Prozess zu wiederholen
        def __missing__(self, name):
            self[name] = _node("seiten_zeitgrenze.mjs", PLAYWRIGHT, json.dumps(angaben), name, browser=request.param, timeout=180)
            return self[name]
    return Seiten()


def ablauf(seiten, name):
    e = seiten[name]
    assert "abbruch" not in e and "fehler" not in e, (name, e)
    return e


# ---------- AC-1: Normalfall 10 s, ganz ohne Antwort oder nur mit dem Kopf ----------

@pytest.mark.parametrize("art", ["nie", "kopf"])
def test_aufgabe_bricht_nach_10_s_ab_und_eingabe_bleibt(seiten, art):
    e = seiten["aufgabe_" + art]
    assert e.get("nach8") == {"abgebrochen": False, "meldungNeu": False}, e
    assert e["abgebrochen"], ("nach 10,5 s noch offen", e)
    assert NICHT_ERREICHBAR in e["meldung"], e
    assert e["gesperrtDanach"] is False and e["eingabe"] == "Fahrplan prüfen (Beispiel)", e
    ablauf(seiten, "aufgabe_" + art)


@pytest.mark.parametrize("art", ["nie", "kopf"])
def test_rueckmeldung_geht_nach_10_s_in_den_ausgang(seiten, art):
    e = seiten["rueckmeldung_" + art]
    assert e.get("nach8") == {"abgebrochen": False, "ausgang": []}, e
    assert e["abgebrochen"], ("nach 10,5 s noch offen", e)
    assert e["meldung"] == de("seite.rueckmeldung.gespeichert_senden") and e["gesperrtDanach"] is False, e
    assert e["ausgang"] == ["Wir landen erst 21 Uhr (Beispiel)"], e


def test_wunsch_geht_nach_10_s_in_den_ausgang(seiten):
    e = ablauf(seiten, "wunsch")
    assert e["abgebrochen"] and e["ausgang"] == ["Bootsfahrt auf der Kirnitzsch (Beispiel)"], e


def test_eingabe_waehrend_des_nachreichens_geht_nicht_verloren(seiten):
    """Zwei Einträge des Ausgangs laufen nacheinander in die Grenze; was währenddessen dazukommt, bleibt im Ausgang."""
    e = ablauf(seiten, "ausgang_waehrend_des_nachreichens")
    assert e["offen"] == 0, e
    assert e["ausgang"] == ["drei", "eins", "zwei"], e


@pytest.mark.parametrize("liste", ["packliste", "brett"])
def test_haken_waehrend_des_sendens_geht_nicht_verloren(seiten, liste):
    """Der erste Haken ist unterwegs, ein zweiter kommt dazu: Nach einem Abbruch bleiben beide im Ausgang, nach Erfolg der zweite."""
    e = ablauf(seiten, f"ausgang_{liste}_nie")
    assert e["abgebrochen"] and e["ausgang"] == ["eins", "zwei"], e
    e = ablauf(seiten, f"ausgang_{liste}_warten")
    assert e["abgebrochen"] is False and e["ausgang"] == ["zwei"], e


@pytest.mark.parametrize("art", ["nie", "kopf"])
def test_alle_abfragen_beim_start_enden_nach_10_s(seiten, art):
    e = ablauf(seiten, "start_" + art)
    assert e["anzahl"] >= 5 and e["frueh"] == 0, e
    assert e["haengen"] == [] and e["geladen"], e


def test_seiten_senden_nur_ueber_den_helfer():
    """Jede Anfrage läuft über den Helfer mit der Zeitgrenze: Der nackte Aufruf steht je Datei genau einmal."""
    for datei in ("vorlage.html", "app/konto.js", "hochladen_app.html"):
        t = (ENGINE / datei).read_text(encoding="utf-8")
        assert len(re.findall(r"(?<![\w.])fetch\(", t)) == 1 and "AbortController" in t, datei
    assert "AbortController" in rm.HOCHLADEN_SKRIPT and len(re.findall(r"(?<![\w.])fetch\(", rm.HOCHLADEN_SKRIPT)) == 1


# ---------- AC-2: 120 s für Belege, 200 s für Status und Fotos ----------

def test_beleg_erst_nach_120_s(seiten):
    e = seiten["beleg"]
    assert e.get("nach110") == {"abgebrochen": False, "meldung": e["laeuft"]}, e
    assert e["abgebrochen"], ("nach 121 s noch offen", e)
    assert e["meldung"] == de("seite.beleg.keine_verbindung") and e["gesperrtDanach"] is False, e
    ablauf(seiten, "beleg")


def test_foto_erst_nach_200_s_angekommene_nicht_erneut(seiten):
    e = seiten["fotos"]
    assert e.get("nach190") is False, e
    assert e["abgebrochen"], ("nach 201 s noch offen", e)
    assert NICHT_ERREICHBAR in e["meldung"] and e["gesperrtDanach"] is False, e
    e = ablauf(seiten, "fotos")
    assert [x[0] for x in e["gesendet"]] == ["a", "b", "b"], ("das angekommene Foto ging noch einmal hinaus", e)


def test_foto_entfernen_erst_nach_200_s(seiten):
    e = ablauf(seiten, "foto_entfernen")
    assert e["nach190"] is False and e["abgebrochen"], e
    assert NICHT_ERREICHBAR in e["meldung"] and e["gesperrtDanach"] is False, e


def test_status_erst_nach_200_s(seiten):
    e = ablauf(seiten, "status_nie")
    assert e["nach150"] is False and e["nach190"] is False and e["abgebrochen"], e
    assert e["meldung"] == de("seite.reise_status.nur_mit_netz") and e["gesperrtDanach"] is False and e["gewaehlt"], e


def test_antwort_nach_150_s_kommt_noch_an(seiten):
    """Wächter: Die Grenze für Status und Foto liegt über der Wartezeit des Dienstes (180 s)."""
    s, f = ablauf(seiten, "status_warten"), ablauf(seiten, "foto_antwort_nach_150")
    assert s["nach150"] is False and s["umgestellt"], s
    assert f["abgebrochen"] is False and f["zu"], f


# ---------- AC-3: Hochlade-Link, Hochladeseite der App, Konto-App ----------

@pytest.mark.parametrize("seite", ["link", "app"])
@pytest.mark.parametrize("art", ["nie", "kopf"])
def test_hochladeseiten_brechen_ab_mit_verstaendlicher_meldung(seiten, seite, art):
    """Die Eingabe bleibt: Der Name der Datei steht mit der Meldung da, und dieselbe Wahl lässt sich wiederholen; sie sendet nur
    das fehlende Foto, mit derselben Kennung (AC-9)."""
    e = seiten[f"{seite}_{art}"]
    assert e.get("nach190") == 0, e
    assert e["abgebrochen"], ("nach 201 s noch offen", e)
    a, b = (next(z for z in e["zeilen"] if name in z) for name in ("a.jpg", "b.jpg"))
    assert de("hochladen.fertig") in a and (NICHT_ERREICHBAR in b if seite == "link" else KEINE_VERBINDUNG.search(b)), e
    assert not TECHNISCH.search(b) and e["gesperrtDanach"] is False, e
    e = ablauf(seiten, f"{seite}_{art}")
    assert sorted(x[0] for x in e["gesendet"]) == ["a", "b", "b"], e
    kennungen = {n: {k for x, k in e["gesendet"] if x == n} for n in "ab"}
    assert all(KENNUNG.match(k or "") for v in kennungen.values() for k in v), e
    assert len(kennungen["b"]) == 1 and not kennungen["a"] & kennungen["b"], e
    assert any("b.jpg" in z and de("hochladen.fertig") in z for z in e["zeilenDanach"]), e


def test_konto_app_bricht_nach_10_s_ab(seiten):
    e = ablauf(seiten, "konto")
    assert e["nach8"] is False and e["abgebrochen"], e
    assert de("konto.push.geraet.fehler") in e["meldung"] and e["knopfDa"], e


@pytest.mark.parametrize("was", ["register", "ready", "subscribe", "unsubscribe"])
def test_konto_app_gibt_den_knopf_frei_wenn_der_browser_haengt(seiten, was):
    """Klarstellung: Auch das An- und Abmelden beim Browser hat die Grenze; nur seine Rückfrage an die Person nicht."""
    e = ablauf(seiten, "konto_haengt_" + was)
    if was != "unsubscribe":
        assert e["beimFragen"] == {"gesperrt": True, "meldung": ""}, e
    assert e["nach8"] is True and e["knopfDa"] and e["meldung"] == de("konto.push.geraet.fehler"), e
    assert e["danachGesendet"] == 0 and e["ort"] == "", e


# ---------- AC-4: Service Worker und Prüfung auf eine neue Version ----------

@pytest.mark.parametrize("was", ["worker", "github"])
def test_pruefung_auf_neue_version_endet(seiten, was):
    e = ablauf(seiten, "version_" + was)
    assert e["laeuft"] == de("seite.rahmen.release.pruefe"), e
    assert e["danach"] == de("seite.rahmen.release.fehler"), e   # nie „kein neuerer Stand“, wenn die Prüfung hing


@pytest.fixture(scope="module")
def worker(tmp_path_factory):
    if not shutil.which("node"):
        pytest.skip("node fehlt")
    t = tmp_path_factory.mktemp("worker")
    bauen.bauen(mini_reise(t), t / "dist")
    return _node("sw_zeitgrenze.mjs", "uhr", t / "dist" / "sw.js", timeout=120)


def test_worker_haengender_seitenaufruf_zeigt_nach_10_s_den_gespeicherten_stand(worker):
    assert worker["seite"] == {"nach9": "offen", "nach10": "fertig", "inhalt": "aus dem Netz"}, worker["seite"]


def test_worker_seitenaufruf_mit_unvollstaendigem_inhalt_zeigt_den_gespeicherten_stand(worker):
    assert worker["seite_kopf"] == {"nach9": "offen", "nach10": "fertig", "inhalt": "aus dem Netz"}, worker["seite_kopf"]


@pytest.mark.parametrize("spaet, stand", [("kopf", "offen"), ("inhalt", "fertig")])
def test_worker_seitenaufruf_ohne_gespeicherten_stand_wartet_weiter(worker, spaet, stand):
    e = worker["seite_ohne_stand_" + spaet]
    assert e == {"abgebrochen": None, "stand": stand, "inhalt": "Anfang, Ende"}, e


def test_worker_seitenaufruf_mit_netz_bleibt_die_antwort_des_netzes(worker):
    assert worker["seite_netz"] == {"status": 404, "marke": "da", "inhalt": "die andere Seite"}, worker["seite_netz"]


@pytest.mark.parametrize("was", ["datei", "bereich"])
def test_worker_grosse_dateien_120_s(worker, was):
    assert worker[was] == {"nach110": "offen", "nach121": "gescheitert"}, worker[was]


@pytest.mark.parametrize("art", ["nie", "kopf"])
def test_worker_vorab_speichern_10_min_je_datei(worker, art):
    e = worker["vorab_" + art]
    assert e == {"nach9_5": "offen", "nach10": "fertig", "grenze": 600000}, e


def test_worker_neue_version_mit_haengender_datei_wird_verworfen(worker):
    assert worker["vorab_update"] == "gescheitert"


def test_worker_antworten_ohne_inhalt_und_bereiche_unveraendert(worker):
    """Wächter: 204, 304 und Teilantworten gehen durch, wie sie kommen."""
    assert worker["durch"] == {
        "204": {"stand": "fertig", "status": 204, "marke": "da", "inhalt": ""},
        "304": {"stand": "fertig", "status": 304, "marke": "da", "inhalt": ""},
        "206": {"stand": "fertig", "status": 206, "marke": "da", "inhalt": "stück"}}, worker["durch"]


@ohne_browser
@pytest.mark.parametrize("browser", ["chromium", "webkit"])
def test_haengender_seitenaufruf_im_browser(tmp_path, browser):
    """AC-4 mit echtem Worker und echter Zeit."""
    bauen.bauen(mini_reise(tmp_path), tmp_path / "web" / "test-abc")
    ende = threading.Event()

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(tmp_path / "web"), **k)

        def log_message(self, *a):
            pass

        def do_GET(self):
            if "haengt" in self.path:
                ende.wait(60)
                self.close_connection = True
                return
            super().do_GET()
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        e = _node("sw_zeitgrenze.mjs", "browser", f"http://localhost:{s.server_address[1]}/test-abc/", PLAYWRIGHT, browser=browser,
                  timeout=120)
    finally:
        ende.set()
        s.shutdown()
    assert e.get("titel") == "Testreise – Untertitel" and 9 <= e["sekunden"] <= 15, e


# ---------- AC-6: Knopf gesperrt, ein zweiter Klick sendet nichts ----------

@pytest.mark.parametrize("name", ["aufgabe_nie", "rueckmeldung_nie", "wunsch"])
def test_zweiter_klick_sendet_nicht_noch_einmal(seiten, name):
    e = seiten[name]
    assert e.get("anfragenBeimSenden") == 1 and e["gesperrt"] is True, e


def test_zweiter_klick_beleg_foto_konto_und_ausgang(seiten):
    assert seiten["beleg"].get("anfragenBeimSenden") == 1, seiten["beleg"]
    assert seiten["fotos"].get("anfragenBeimSenden") == "ab" and seiten["fotos"]["gesperrt"] is True, seiten["fotos"]
    assert seiten["konto"].get("anfragenBeimSenden") == 1, seiten["konto"]
    e = ablauf(seiten, "jetzt_senden_doppelt")
    assert e["imAusgang"] == ["eins"] and e["anfragen"] == 1, e


@pytest.mark.parametrize("name", ["link_nie", "app_nie"])
def test_zweite_wahl_auf_den_hochladeseiten_sendet_nicht_noch_einmal(seiten, name):
    assert seiten[name].get("anfragenBeimSenden") == "ab", seiten[name]


# ---------- AC-9: Kennung beim Nochmal gleich, sonst neu ----------

@pytest.mark.parametrize("name", ["aufgabe_nie", "aufgabe_kopf"])
def test_kennung_der_aufgabe(seiten, name):
    k = ablauf(seiten, name)["kennungen"]
    assert all(KENNUNG.match(v or "") for v in k.values()), k
    assert k["nochmal"] == k["erst"], k
    assert k["geaendert"] != k["erst"] and k["angekommen"] == k["geaendert"], k
    assert k["nachErfolg"] not in (k["erst"], k["geaendert"]), k


def test_kennung_des_belegs(seiten):
    k = ablauf(seiten, "beleg")["kennungen"]
    assert all(KENNUNG.match(v or "") for v in k.values()), k
    assert k["erst"] == k["nochmal"] == k["angekommen"] != k["nachErfolg"], k


def test_kennung_der_fotos(seiten):
    g = ablauf(seiten, "fotos")["gesendet"]
    assert all(KENNUNG.match(k or "") for _, k in g), g
    a, b = ({k for n, k in g if n == x} for x in "ab")
    assert len(b) == 1 and not a & b, g


@pytest.mark.parametrize("name", ["rueckmeldung_nie", "rueckmeldung_kopf"])
def test_kennung_uebersteht_ausgang_und_neuladen(seiten, name):
    e = ablauf(seiten, name)
    assert KENNUNG.match(e["erst"] or "") and e["ausDemAusgang"] == e["erst"] and e["ausgangLeer"], e
    assert KENNUNG.match(e["andere"] or "") and e["andere"] != e["erst"], e


@pytest.mark.parametrize("name", ["aufgabe_neu_geladen", "foto_neu_geladen"])
def test_kennung_uebersteht_neuladen(seiten, name):
    e = ablauf(seiten, name)
    assert KENNUNG.match(e["erst"] or "") and e["nachNeuladen"] == e["erst"], e


def test_gemerkte_kennung_verfaellt_nach_7_tagen(seiten):
    e = ablauf(seiten, "kennung_verfaellt")
    assert e["nach6_9"] == e["erst"] and e["nach7_1"] != e["erst"] and e["wiederholt"] == e["nach7_1"], e
    assert e["ausgang"] == [e["eintrag"]] and KENNUNG.match(e["eintrag"]), e
    assert KENNUNG.match(e["ohneZeit"]) and e["ohneZeit"] != K_ALT, e
