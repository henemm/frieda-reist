"""Tagesseite in Ebenen (B2 „Freundlich“, frieda-reist#52/#53) und Kennung als Sprechblase (#56) im Browser."""
import functools
import http.server
import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bauen  # noqa: E402

WURZEL = Path(__file__).resolve().parent.parent.parent
from playwright_pfad import PLAYWRIGHT  # noqa: E402


def plan_fest(quelle):
    """Plan A fest wählen (V-01.a gewählt, erfunden): dann hat jeder Tag seine Tagesseite mit der ganzen Etappe."""
    r = quelle / "plan" / "routen.yaml"
    alt = '          - {datum: 2026-10-20, status: vorgeschlagen, wer: Claude, grund: "kürzeste Verbindung zum Bahnhof"}\n'
    text = r.read_text(encoding="utf-8")
    assert alt in text
    r.write_text(text.replace(alt, alt + '          - {datum: 2026-10-24, status: gewaehlt, wer: Ida, grund: "Test"}\n'), encoding="utf-8")


def rundgang(tmp_path, browser, aendern=None):
    """Beispielreise mit Plan A bauen (aendern: Text von routen.yaml anpassen) und Tag 2 bei 390 und 1300 px prüfen."""
    quelle = tmp_path / "quelle"
    shutil.copytree(WURZEL / "beispiel/reisen/beispielreise", quelle)
    plan_fest(quelle)
    if aendern:
        r = quelle / "plan" / "routen.yaml"
        r.write_text(aendern(r.read_text(encoding="utf-8")), encoding="utf-8")
    bauen.bauen(quelle, tmp_path / "web" / "beispiel")

    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(tmp_path / "web")))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        aus = subprocess.run(["node", str(Path(__file__).parent / "seiten_tagesseite.mjs"), str(PLAYWRIGHT), f"http://127.0.0.1:{s.server_address[1]}/beispiel/"],
                             capture_output=True, text=True, timeout=300, env={**os.environ, "RH_BROWSER": browser})
    finally:
        s.shutdown()
    assert aus.returncode == 0, aus.stderr[-2000:]
    return json.loads(aus.stdout.strip().splitlines()[-1])


@pytest.mark.skipif(not PLAYWRIGHT.exists() or not shutil.which("node"), reason="Playwright fehlt")
@pytest.mark.parametrize("browser", ["chromium", "webkit"])
def test_tagesseite_in_ebenen(tmp_path, browser):
    e = rundgang(tmp_path, browser)
    assert e["fehler"] == []
    for breite, a in e["aus"].items():
        # Die Nacht kommt zuletzt: nach dem Hintergrund, vor den Quellen (Product Owner 31.10.2026), auf beiden Geräten
        n = a["nacht"]
        assert not n["voll"] and n["hintergrund"] < n["oben"] < n["quellen"], n
        # Beim Laden zu, offen nur der Kern (#632, Product Owner 23.11.2026): auch nicht gebucht (Pension Burgblick) sind die
        # Einzelheiten zu
        assert n["einzelheiten"] == [False], n
        # gebucht (Hotel am Elbufer, B-01): Einzelheiten von Unterkunft und Buchung zu; oben die Check-in-Ansicht (#463, Product
        # Owner 9.11.2026): Nummer, Check-in, Check-out, vor Ort zu zahlen; Preis, Zahlung und Storno in den Einzelheiten; der Stand
        # steht einmal (die Buchung trägt ihn, kein Chip an der Karte); im Tageskasten „gebucht“
        g = a["gebucht"]
        assert g["karte"] == [False] and g["buchung"] == [False], g
        assert g["oben"] == ["Nummer", "Check-in", "Check-out", "Vor Ort zu zahlen"] and g["storno"] is None, g
        assert g["chipsKarte"] == 0 and g["tageskasten"] == ["gebucht"], g
        # Variante A (Product Owner 31.10.2026): Charakter (nach_buchung, Beispielwert) bleibt sichtbar, dann die Buchung, dann
        # zugeklappt „Aus der Planung“ mit den übrigen Merkmalen
        assert g["sichtbar"] == ["Charakter"] and g["planung"] == ["Aus der Planung"], g
        assert g["inPlanung"] == ["Preis pro Nacht", "Frühstück"] and g["reihenfolge"] == ["sichtbar", "buchung", "planung"], g
        # Übernachtungen: gebucht zählt die Buchung (100 € statt 120 € Angebot) plus Pension Burgblick 85 € (Beispielwerte)
        assert a["kosten"] == ["185 €", "205 €"], a["kosten"]
        # Belege: in den Einzelheiten zur Buchung (#463), Art der Datei, Name ohne Endung; ohne Konto keine Knöpfe
        assert a["beleg"] == {"zugeklappt": True, "art": "PDF", "name": "Bestätigung Hotel ↗", "knoepfe": 0}, a["beleg"]
        assert a["breit"] == [] and not a["breitNachTabelle"], (breite, a["breit"])
        assert a["kaesten"] == 1 and a["flaeche"], breite                       # ein Kasten: der Tageskasten
        assert a["planChips"] == [], a["planChips"]                             # Plan gewählt: der Tag nennt keine Pläne
        assert a["aufenthalte"] == [["Burg Hohnstein", "nicht gebucht"]], a["aufenthalte"]   # Aufenthalt ohne Nacht am Ziel (O-5)
        assert a["reiter"] == ["Eckdaten", "Wegpunkte", "Unterkünfte"], a["reiter"]
        assert a["offen"] == ["E-01.eckdaten"] and a["kennungImKopf"] == ["E-01.eckdaten"]
        assert a["nachKlick"] == ["E-01.unterkuenfte-liste"] and a["kennungNachKlick"] == ["E-01.unterkuenfte-liste"]
        assert a["nachPfeil"] == ["E-01.eckdaten"] and a["gemerkt"] == ["E-01.unterkuenfte-liste"]
        # Ein Wert steht einmal: Gehzeit, Auf-, Abstieg und Länge zeigt die Kennzahlenleiste, nicht die Merkmalliste
        assert a["merkmale"] == ["Höchster Punkt", "Markierung", "Herkunft"], a["merkmale"]
        assert a["textInEtappe"] == 0                                           # Kennung der Etappe steht bei „Der Weg“
        # Kennung: nur Sprechblase mit Tooltip, kein „i“; das Fenster nennt die Kennung und kann sie kopieren
        assert a["info"] == 0 and a["knoepfe"] and all(t in ("Anmerken",) and l.startswith("Anmerken zu ") for t, l in a["knoepfe"])
        assert a["fenster"] == {"offen": True, "kennung": "E-01", "kopieren": True}
        # Zahl nur für offene Rückmeldungen; alle erledigt: Blase gefüllt ohne Zahl, im Fenster „Erledigt (2)“ zugeklappt
        assert a["blaseOffen"] == {"zahl": "1", "gefuellt": True, "title": "3 Rückmeldungen, 1 offen"}, a["blaseOffen"]
        assert a["blaseErledigt"] == {"zahl": None, "gefuellt": True, "title": "2 Rückmeldungen, alle erledigt"}, a["blaseErledigt"]
        # Fuß: Release mit Link zum Quellcode; „Auf Neueres prüfen“ sagt „aktuell“ oder wie viele Stände neuer sind
        assert a["fussVorher"] == {"text": "Frieda Release 255 · 54f460c Auf Neueres prüfen Was ist neu?", "link": "https://github.com/ida/frieda/commit/54f460c" + "0" * 33,
                                   "stand": "", "sichtbar": True}, a["fussVorher"]
        # Liegt der neuere Stand nur auf main, sagt der Fuß, dass er noch nicht auf dem Server ist; Organisator:innen stoßen an
        assert a["fussGleich"] == "Aktuell: Das ist der neueste Stand." and a["fussNeuer"] == (
            "Es gibt 34 neuere Stände, der neueste ist Release 289. Auf dem Server ist er noch nicht; er kommt mit dem nächsten Veröffentlichen."), a
        assert a["fussAnstoss"] == "Es gibt 34 neuere Stände, der neueste ist Release 289. Auf dem Server ist er noch nicht. Veröffentlichen anstoßen", a
        assert a["fussAngestossen"].startswith("Veröffentlichen angestoßen um ") and "15 Minuten" in a["fussAngestossen"], a
        assert a["fensterErledigt"] == {"zu": True, "titel": "Erledigt2", "offenOben": 0}, a["fensterErledigt"]
        assert all(a["tiefe"].values()) and len(a["tiefe"]) == 3, a["tiefe"]
        # Hintergrund als Kapitel: zu, immer nur eines offen; der umschaltende Bereich ist getönt; Der Weg mit „Weiterlesen“
        assert a["kapitel"][0] >= 2 and a["kapitel"][1] == 0 and len(a["kapitelOffen"]) == 1, (a["kapitel"], a["kapitelOffen"])
        assert a["getoent"] and a["weiterlesen"] == 1 and a["nachWeiterlesen"] == 0, a
        # „… weiterlesen“ rechts in der letzten Zeile; offen „Weniger anzeigen“, das wieder zuklappt (#483)
        assert a["weiterlesenInText"], a
        assert a["wegKnopf"] == ["Weniger anzeigen", "true"] and a["wiederZu"] == [1, "… weiterlesen", "false"], a
        # Anmerken erst nach dem Lesen: unterwegs ohne Sprechblase in Vorschauen, am Rechner mit
        assert a["vorschauen"] > 0 and a["sichtbarVorschau"] == (0 if breite == "390" else a["vorschauen"] + a["zugeklappt"]), a
        lage = {n: (o, l) for n, o, l in a["ebenen"]}
        if breite == "390":   # unterwegs: Weg, Nachschlagen, Orte, Hintergrund, Quellen untereinander
            assert [n for n, o, _ in sorted(a["ebenen"], key=lambda x: x[1])] == ["weg", "unterwegs", "orte", "hintergrund", "quellen"]
            # WebKit gibt content: attr() ": " als '"Typ" ": "' aus, Chromium als '"Typ: "'
            assert a["tabelle"]["display"] == "block" and a["tabelle"]["vor"].replace('" "', "") == '"Typ: "'
        else:                 # Rechner: links lesen, rechts nachschlagen
            assert lage["unterwegs"][1] > lage["weg"][1] and lage["orte"][1] == lage["unterwegs"][1]
            # der Tag der Beispielreise hat keine Karte: die rechte Spalte beginnt oben neben dem Tageskasten, nicht erst neben dem Weg (#546)
            assert lage["hintergrund"][1] == lage["weg"][1] and lage["unterwegs"][0] < lage["weg"][0]
            assert a["tabelle"]["display"] == "block"   # rechte Spalte ist schmal: auch am Rechner gestapelt


@pytest.mark.skipif(not PLAYWRIGHT.exists() or not shutil.which("node"), reason="Playwright fehlt")
def test_gebuchte_nacht_zeigt_ab_oben(tmp_path):
    """Variante A (Product Owner 31.10.2026): Was ab wann geht (ab, ab_was) steht oben in der Buchung, mit Wochentag; seit #463
    nach Check-in und Check-out. Erfunden: B-01 bekommt einen Online-Check-in am Vortag."""
    alt = '    storno: "kostenlos bis 3 Tage vorher, danach eine Nacht"\n'
    e = rundgang(tmp_path, "chromium", lambda t: t.replace(alt, '    ab: 2027-05-12\n    ab_was: "Online-Check-in"\n' + alt, 1))
    assert e["fehler"] == []
    g = e["aus"]["390"]["gebucht"]
    assert g["oben"] == ["Nummer", "Check-in", "Check-out", "Online-Check-in ab Mi 12.5.", "Vor Ort zu zahlen"], g


# Erfunden: Gasthof Polenztal (V-03.b) ist nicht verworfen, sondern nur vorgeschlagen; so hat die Nacht von Tag 2 zwei gültige
# Möglichkeiten. Mit der gewählten Pension Burgblick ist sie entschieden, ohne die Wahl offen; damit Plan A trotzdem fest
# ist (sonst keine Tagesseiten), hängt er dann nur an V-01.a.
VERWORFEN = '          - {datum: 2026-10-20, status: verworfen, wer: Ida, grund: "Anstieg am Morgen"}\n'
GEWAEHLT = '          - {datum: 2026-10-20, status: gewaehlt, wer: Ida, grund: "liegt am Weg, kein Anstieg am Morgen"}\n'


def zwei_moeglichkeiten(text, offen=False):
    assert VERWORFEN in text and GEWAEHLT in text
    text = text.replace(VERWORFEN, "")
    if offen:
        text = text.replace(GEWAEHLT, "").replace("auswahl: [V-01.a, V-03.a]", "auswahl: [V-01.a]")
    return text


@pytest.mark.skipif(not PLAYWRIGHT.exists() or not shutil.which("node"), reason="Playwright fehlt")
@pytest.mark.parametrize("offen", [False, True])
def test_nacht_volle_breite_nur_bei_offener_wahl(tmp_path, offen):
    """Am Rechner steht die Nacht nur bei offener Wahl über die volle Breite unter dem Tageskasten (Product Owner 29.10.2026).
    Eine entschiedene Nacht mit weiteren Möglichkeiten (zugeklappt, mit Vergleich) bleibt in der Lesespalte (31.10.2026)."""
    e = rundgang(tmp_path, "chromium", lambda t: zwei_moeglichkeiten(t, offen))
    assert e["fehler"] == []
    n = e["aus"]["1300"]["nacht"]
    assert (n["voll"], n["inLesen"]) == (offen, not offen), n


@pytest.mark.skipif(not PLAYWRIGHT.exists() or not shutil.which("node"), reason="Playwright fehlt")
def test_tagesnummer_ohne_plaene_aus_tage(tmp_path):
    """#214, Nachtrag zu #144 (K10): Ohne Pläne kommt die Tagesnummer aus R.tage. Übersicht (Zeitachse) und Tagesseite zeigen
    dieselbe Nummer, jeder Tag hat seine Tagesseite."""
    from test_eine_seitenordnung import rundgang
    e, d = rundgang(tmp_path, "ohne_plaene")
    tage = d["route"]["tage"]
    assert e["start"]["zeilenNr"] == [str(t["nr"]) for t in tage], e["start"]
    for t in tage:
        k = e["tagesseiten"][t["id"]]["kopf"]
        assert k and k.startswith(f"Tag {t['nr']} · "), (t["id"], k)
