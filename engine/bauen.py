#!/usr/bin/env python3
"""Erzeugt aus den Markdown-Dateien einer Reise eine eigenständige Webseite.

Aufruf:  python engine/bauen.py [--reisen ORDNER] [--ziel ORDNER] <reise>
         (Vorgabe: reisen/ und dist/ im aktuellen Ordner, also im Repo der Reisen)
Ergebnis: <ziel>/<reise>/index.html, daten.json, verkleinerte Bilder und die PWA-Hülle
(manifest.json, Icons, sw.js mit Inhalts-Hash als Version; Issue #6).

Eckdaten, Status, Personen und Einstellungen stehen in reisen/<reise>/reise.yaml (siehe reise.py),
die Zuordnung der Inhalte (Abschnitt -> ID, Kennzahlen) in reisen/<reise>/reise.json,
der Plan mit allen Alternativen in reisen/<reise>/plan/routen.yaml (siehe routen.py).
"""
import base64
import datetime
import hashlib
import html as htmlmod
from html.parser import HTMLParser
import json
import os
import shutil
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    import markdown
    import nh3
    import yaml
    from PIL import Image, ImageOps
except ImportError:
    # Außerhalb der Projektumgebung gestartet: automatisch in engine/.venv neu starten.
    venv_python = WURZEL / "engine" / ".venv" / "bin" / "python"
    if venv_python.exists() and Path(sys.prefix).resolve() != (WURZEL / "engine" / ".venv").resolve():
        os.execv(str(venv_python), [str(venv_python), *sys.argv])
    sys.exit("Parts of the software are missing. Set up once:\n"
             "  python3 -m venv engine/.venv && engine/.venv/bin/pip install -r engine/requirements.txt\n"
             "Then run:  python3 engine/bauen.py <reise>")
from reise import Reise, bilder_grenzen, eckdaten_text  # noqa: E402
from routen import FARBEN, Routen, kartenpunkte_aus_dingen, uhr_einheit, verhalten_anwenden, zeit_ohne_uhr  # noqa: E402
import bilder as bildliste  # noqa: E402
import gpx  # noqa: E402
import stand as reisestand  # noqa: E402
import karte as karte_auto  # noqa: E402
import neuerungen  # noqa: E402
import texte  # noqa: E402

ZIEL_ID = re.compile(r"^[A-Za-z0-9][\w.\-]{0,79}$", re.ASCII)
BILD_ENDUNGEN = (".jpg", ".jpeg", ".png", ".webp", ".gif")
# Lesetext einer Strecke im Dossier (#269): die Überschrift beginnt mit der Kennung der Strecke („## E-03 Name“); Titel, Art und
# Kennzahlen stehen an der Strecke in routen.yaml, der Abschnitt liefert nur Einleitung, Blöcke und Ebenen
STRECKE_UEBERSCHRIFT = re.compile(r"^(E-\d+[A-Za-z]?)(?:\s+(.*))?$")
ETAPPE_ALT = re.compile(r"^Etappe\s+(\d+)\b")   # Überschrift vor der Umstellung auf Kennungen („Etappe 10: …“)
# Ebenen der Tagesseite (B2, docs/design.md „Tagesseite“): Jeder Abschnitt einer Etappe gehört zu einer Ebene, erkannt am
# Anfang seines Titels (Groß- und Kleinschreibung egal). Die Software kennt nur die Form (ADR-0001, kein Katalog): die
# Zusammenfassung ist „Der Weg“, Eckdaten (die Kennzahlentabelle) und die Unterkünfte-Liste des Dossiers sind „Unterwegs
# nachschlagen“, Quellen, Prüfung und Karten sind „Quellen und Prüfung“. Welche Rubriken eine Reise sonst unterwegs
# nachschlagen will (Höhenprofil, Wegpunkte, Wasser, Fahrplan, Tempel …), sagt sie in reise.json „etappen_ebenen“
# ({"unterwegs": ["Höhenprofil", "Fahrplan"], …}); die Titelanfänge der Reise gelten vor der Vorgabe. Was nirgends passt,
# ist Hintergrund. Bis 29.10.2026 enthielt die Vorgabe Wandervokabular (Wegpunkte, Wasser, Einkehr, Verpflegung).
EBENEN = ("weg", "unterwegs", "hintergrund", "quellen")
def ebenen_vorgabe():
    """Titelanfänge je Ebene aus dem Katalog, in allen Sprachen (inhalt.ebene.*)."""
    def woerter(*schluessel):
        return tuple(sorted(set().union(*(texte.inhaltswoerter(s) for s in schluessel))))
    return {"weg": woerter("inhalt.ebene.zusammenfassung"),
            "unterwegs": woerter("inhalt.ebene.eckdaten", "inhalt.ebene.unterkuenfte"),
            "quellen": woerter("inhalt.ebene.quellen", "inhalt.ebene.pruefung", "inhalt.ebene.karten")}
# Stichwort am Anfang eines Absatzes im Lesetext („**Charakter.** …“), Rubrik der Gliederung einer Art (docs/ontologie.md)
STICHWORT = re.compile(r"<p>\s*<strong>([^<]{1,60})</strong>")
BILD_LINK = re.compile(r"(!?)\[([^\]]*)\]\(([^)\s]+)\)")
# Bildquelle von einer fremden Adresse (#581): mit Schema oder ab „/“ bzw. „\“ (Browser lesen „/\host“ wie „//host“)
# Bild der Bilderliste im Text (#455): ![alt](BI-NN), auch mit Titel oder kleingeschrieben (nie ein totes <img src="bi-01">)
BILD_KENNUNG_IM_TEXT = re.compile(r"!\[([^\]]*)\]\(\s*(BI-\d+)(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*\)", re.I)
# Bildlink im Satz (#455, V12): [Text](BI-NN) zeigt das Bild nach dem Absatz, der Text bleibt im Satz
BILDLINK_IM_TEXT = re.compile(r"(?<!!)\[([^\]]*)\]\(\s*(BI-\d+)(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*\)", re.I)
FREMDE_BILDQUELLE = re.compile(r"[a-z][a-z0-9+.-]*:|[/\\]", re.I)


class BauFehler(Exception):
    """Sammelt verständliche Fehlermeldungen."""

    def __init__(self, meldungen):
        self.meldungen = list(meldungen)
        super().__init__("\n".join(self.meldungen))


def ablage_meldung(fehler, w1):
    """Satz für eine Datei, die in der Ablage des Reisespeichers fehlt (AblageFehlt) oder beschädigt ist (AblageFehler),
    Stufe 4 (#349); ein Bau aus dem Speicher endet damit mit Exit 2."""
    import reisespeicher
    return reisespeicher.ablage_satz(fehler, w1)


def slug(text):
    t = texte.umschrift(text)
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return t[:60] or "abschnitt"


def zerlege(text, ebene):
    """Teilt Text an Überschriften der Ebene (2 = '##'). -> (vorspann, [(titel, zeile, body)])"""
    marke = "#" * ebene + " "
    vor, teile, aktuell = [], [], None
    for nr, zeile in enumerate(text.splitlines(), 1):
        if zeile.startswith(marke):
            aktuell = [zeile[len(marke):].strip(), nr, []]
            teile.append(aktuell)
        elif aktuell is None:
            vor.append(zeile)
        else:
            aktuell[2].append(zeile)
    return "\n".join(vor), [(t, n, "\n".join(b)) for t, n, b in teile]


FUSSNOTE_DEF = re.compile(r"^\[\^(\d+)\]:\s*(.*)$")
FUSSNOTE_REF = re.compile(r"\[\^(\d+)\]")


def fussnote_html(definition):
    """„Titel | URL | Datum“ -> Titel, Link, Datum. Pfade ohne http (Arbeitsdateien der Recherche) sind nicht
    erreichbar und erscheinen als „projektintern“."""
    teile = [t.strip() for t in definition.split(" | ")]
    titel, url, datum = (teile + ["", ""])[:3] if len(teile) <= 3 else (" | ".join(teile[:-2]), teile[-2], teile[-1])
    aus = [htmlmod.escape(titel)]
    if url.startswith(("http://", "https://")):
        aus.append(f'<a target="_blank" rel="noopener" href="{htmlmod.escape(url)}">{htmlmod.escape(url.split("//", 1)[1].split("/", 1)[0])}</a>')
    elif url:
        aus.append("projektintern")
    if datum:
        aus.append(htmlmod.escape(datum))
    return " · ".join(aus)


def js_einbetten(js):
    """JSON für ein <script> der Seite: „<“ als \\u003c. Sonst beendet „</script>“ in einem Reisetext das Skript, und
    „<!--<script>“ lässt den Browser das echte Ende übersehen (die Seite bliebe leer)."""
    return js.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def skripte_festlegen(seite):
    """Content-Security-Policy in den Kopf der Seite: Es laufen nur die Skripte, die der Generator selbst hineinschreibt
    (Prüfsumme je Skript) und Dateien der eigenen Adresse. Zweite Sicherung: Gelangt doch einmal fremdes HTML in einen
    Text, bleiben eingeschleuste Skripte, on…-Attribute und javascript:-Links wirkungslos."""
    seite = re.sub(r'\n<meta http-equiv="Content-Security-Policy" content="[^"]*">', "", seite)   # erneut festlegen (Tests)
    summen = [base64.b64encode(hashlib.sha256(m.encode("utf-8")).digest()).decode()
              for m in re.findall(r"<script>(.*?)</script>", seite, flags=re.S)]
    # connect-src (PWA-13, #780): Abfragen gehen nur an die eigene Adresse (kein GitHub, keine Zählung)
    # img-src (#581): Bilder nur von der eigenen Adresse und als data: (Ebenen-Symbol der Karte im CSS); kein fremdes Bild lädt
    regel = "script-src 'self' " + " ".join(f"'sha256-{x}'" for x in summen) + "; object-src 'none'; base-uri 'none'; img-src 'self' data:; connect-src 'self'"
    if seite.count("<head>") != 1:
        raise BauFehler(["vorlage.html must contain <head> exactly once."])
    return seite.replace("<head>", f'<head>\n<meta http-equiv="Content-Security-Policy" content="{regel}">', 1)


def text_saeubern(h):
    """HTML eines Reisetexts säubern: nur die Tags, Attribute und Adressen, die TextPruefung erlaubt. Die Prüfung sagt
    der schreibenden Person, was nicht geht; gesäubert wird trotzdem immer, mit einem Parser, der wie ein Browser liest
    (nh3). Sonst genügte ein Unterschied zwischen Pythons Parser und dem Browser (CDATA, Kommentare), um Skript auf die
    Seite zu bringen."""
    return nh3.clean(h, tags=TextPruefung.TAGS, attributes={k: set(v) for k, v in TextPruefung.ATTRIBUTE.items()},
                     url_schemes=TextPruefung.SCHEMATA, link_rel=None, strip_comments=True,
                     filter_style_properties={"text-align"})


class TextPruefung(HTMLParser):
    """Reisetexte sind Fließtext (docs/design.md, Reisetexte): nur, was Markdown selbst erzeugt. Eigenes HTML mit
    Stilen, Klassen oder Bausteinen umgeht das Designsystem. Sammelt, was nicht vorgesehen ist."""
    TAGS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "a", "img", "em", "strong", "code", "pre",
            "blockquote", "hr", "br", "table", "thead", "tbody", "tr", "th", "td"}
    # ol start: eine nummerierte Liste, die nicht bei 1 beginnt („3. …“), erzeugt Markdown mit sane_lists (#593) so (#597)
    ATTRIBUTE = {"a": {"href", "title"}, "img": {"src", "alt", "title"}, "th": {"style"}, "td": {"style"}, "ol": {"start"}}

    # Adressen in Links und Bildern: nur diese Schemata, sonst relativ (medien/…, #…). javascript:, data: und
    # Ähnliches würden beim Antippen Code im Namen der Leser:in ausführen.
    SCHEMATA = {"http", "https", "mailto", "tel"}

    def __init__(self):
        super().__init__()
        self.fremd = []
        self.fremde_bilder = []   # Bildquellen von fremden Adressen (#581): nur medien/… und BI-… sind erlaubt

    @staticmethod
    def bildquelle_fremd(v):
        return bool(FREMDE_BILDQUELLE.match(re.sub(r"[\x00-\x20\x7f]", "", v or "")))

    @classmethod
    def adresse_erlaubt(cls, v):
        # Browser überlesen Leer- und Steuerzeichen im Schema („java\tscript:“), also vor dem Vergleich entfernen
        m = re.match(r"([a-z][a-z0-9+.-]*):", re.sub(r"[\x00-\x20\x7f]", "", v or "").lower())
        return not m or m.group(1) in cls.SCHEMATA

    def handle_starttag(self, tag, attrs):
        if tag not in self.TAGS:
            self.fremd.append(f"<{tag}>")
        for k, v in attrs:
            if tag == "img" and k == "src" and self.bildquelle_fremd(v):
                self.fremde_bilder.append((v or "")[:80])
            if k in ("href", "src") and not self.adresse_erlaubt(v):
                self.fremd.append(f"<{tag} {k}={(v or '').split(':', 1)[0].strip()[:20]}:>")
            # Spaltenausrichtung der Tabellen-Erweiterung ist das einzige erlaubte style
            if k == "style" and re.fullmatch(r"text-align: (left|right|center);", v or ""):
                continue
            if tag == "ol" and k == "start" and not re.fullmatch(r"\d{1,6}", v or ""):
                self.fremd.append(f"<{tag} {k}>")
                continue
            if k not in self.ATTRIBUTE.get(tag, ()):
                self.fremd.append(f"<{tag} {k}>")


TABELLE = re.compile(r"<table>(.*?)</table>", re.S)
ZEILE = re.compile(r"<tr>(.*?)</tr>", re.S)
ZELLE = re.compile(r"<t([hd])([^>]*)>(.*?)</t\1>", re.S)
LEER = re.compile(r"\s*[–—-]?\s*")


def ohne_tags(h):
    return re.sub(r"<[^>]+>", "", h).strip()


def tabellen_ordnen(h):
    """Tabellen aus Reisetexten lesbar machen (B2, docs/design.md, Reisetexte). Der Text bleibt reines Markdown,
    die Seite ordnet: zweispaltig (Merkmal | Wert) wird eine Merkmalliste <dl class="textmerkmale"> ohne Kopfzeile,
    ein „/“ im Merkmal darf umbrechen. Breitere Tabellen bleiben Tabellen (.tabelle.stapel); jede Zelle trägt ihren
    Spaltenkopf (data-spalte), leere Zellen („–“) heißen „leer“, damit die Seite sie bei wenig Platz je Zeile stapeln kann."""
    def ordne(m):
        zeilen = [ZELLE.findall(z) for z in ZEILE.findall(m.group(1))]
        kopf = [ohne_tags(c[2]) for c in zeilen[0]] if zeilen and all(c[0] == "h" for c in zeilen[0]) else []
        rumpf = zeilen[1:] if kopf else zeilen
        if len(kopf) == 2 and all(len(z) == 2 for z in rumpf):
            def merkmal(c):   # „/“ nur im Text, nicht in Links oder Attributen
                return "".join(t if t.startswith("<") else t.replace("/", "/<wbr>") for t in re.split(r"(<[^>]+>)", c.strip()))
            return '<div class="tabelle merkmale"><dl class="textmerkmale">' + "".join(
                f"<div><dt>{merkmal(z[0][2])}</dt><dd>{z[1][2].strip()}</dd></div>" for z in rumpf) + "</dl></div>"
        def zelle(c, i):
            spalte = f' data-spalte="{htmlmod.escape(htmlmod.unescape(kopf[i]))}"' if c[0] == "d" and i < len(kopf) and kopf[i] else ""
            leer = ' class="leer"' if LEER.fullmatch(ohne_tags(c[2])) else ""
            return f"<t{c[0]}{c[1]}{spalte}{leer}>{c[2]}</t{c[0]}>"
        def tr(z):
            return "<tr>" + "".join(zelle(c, i) for i, c in enumerate(z)) + "</tr>"
        thead = "<thead>" + tr(zeilen[0]) + "</thead>" if kopf else ""
        return f'<div class="tabelle stapel"><table>{thead}<tbody>{"".join(tr(z) for z in rumpf)}</tbody></table></div>'
    return TABELLE.sub(ordne, h)


def trenner_entfernen(text):
    zeilen = text.rstrip().splitlines()
    while zeilen and zeilen[-1].strip() in ("---", ""):
        zeilen.pop()
    return "\n".join(zeilen).strip("\n")


def ist_tabellenzeile(z):
    return z.lstrip().startswith("|")


def ist_listenzeile(z):
    return bool(re.match(r"\s*([-*+]|\d+[.)])\s", z))


def normalisieren(text):
    """Python-Markdown braucht eine Leerzeile vor Listen und Tabellen. Nur Leerzeilen, kein Text."""
    aus, vorher = [], ""
    for z in text.splitlines():
        beginnt = ist_tabellenzeile(z) or ist_listenzeile(z)
        vorher_block = ist_tabellenzeile(vorher) or ist_listenzeile(vorher) or vorher.startswith((" ", "\t"))
        if beginnt and vorher.strip() and not vorher_block:
            aus.append("")
        aus.append(z)
        vorher = z
    return "\n".join(aus)


def zellen(zeile):
    z = zeile.strip()
    if z.startswith("|"):
        z = z[1:]
    if z.endswith("|") and not z.endswith("\\|"):
        z = z[:-1]
    teile = re.split(r"(?<!\\)\|", z)
    return [t.replace("\\|", "|").strip() for t in teile]


def tabelle_lesen(text, quelle, fehler):
    """Erste Markdown-Tabelle im Text. -> (davor, kopf, zeilen, danach) oder None."""
    zeilen = text.splitlines()
    start = next((i for i, z in enumerate(zeilen) if ist_tabellenzeile(z)), None)
    if start is None:
        return None
    ende = start
    while ende < len(zeilen) and ist_tabellenzeile(zeilen[ende]):
        ende += 1
    kopf = zellen(zeilen[start])
    zeilen_aus = []
    for i in range(start + 2, ende):
        werte = zellen(zeilen[i])
        if len(werte) != len(kopf):
            fehler.append(f"{quelle}: Tabellenzeile hat {len(werte)} statt {len(kopf)} Spalten: {zeilen[i][:60]}")
            continue
        zeilen_aus.append(werte)
    return "\n".join(zeilen[:start]), kopf, zeilen_aus, "\n".join(zeilen[ende:])


def als_datum(x):
    """Datum aus YAML (Datum oder Text JJJJ-MM-TT) -> datetime.date oder None, wenn es keins ist."""
    if isinstance(x, datetime.date):
        return x
    try:
        return datetime.date.fromisoformat(x) if isinstance(x, str) else None
    except ValueError:
        return None


def punkt_geprueft(p, stand, wo, fehler):
    """Prüfdatum eines Kartenpunkts: eigenes „geprueft“ oder der „stand“ der Datei (JJJJ-MM-TT) -> ISO-Text oder None."""
    g = p.get("geprueft", stand)
    if g is None:
        return None
    if als_datum(g) is None:
        fehler.append(f"{wo}: geprueft muss ein Datum sein (JJJJ-MM-TT).")
        return None
    return als_datum(g).isoformat()



def warnungen_in_reisesprache(daten):
    """Warnungen des Baus (Sätze des Katalogs) für die Datei: der Text in der Sprache der Reise (die Seite zeigt ihn so), dazu die Teile
    des Satzes, aus denen der Konnektor ihn in der Sprache der Person setzt (ADR-0006). Die Daten im Speicher bleiben unberührt."""
    route = daten.get("route") or {}
    if not route.get("warnungen"):
        return daten
    sprache = daten["reise"]["sprache"]
    neu = [{**w, "text": w["text"].text(sprache), "teile": w["text"].teile_json()} if isinstance(w.get("text"), texte.Satz) and w["text"].mit_schluesseln()
           else w for w in route["warnungen"]]
    return {**daten, "route": {**route, "warnungen": neu}}

class Bauer:
    def __init__(self, reise_dir, ziel_dir, umzug=None, pfad=None):
        self.reise_dir = Path(reise_dir)
        # Pfad der Seite auf dem Server (z. B. /<reise>-<token>/): daraus entsteht die id des Manifests (#773); ohne Pfad keine id
        self.pfad = (pfad or os.environ.get("FR_SEITEN_PFAD") or "").strip() or None
        self.umzug = (umzug or os.environ.get("FR_UMZUG_NACH") or "").rstrip("/") or None  # neue Adresse (Ursprung), siehe sw.vorlage.js
        self.ziel_dir = Path(ziel_dir)
        self.fehler = []
        self._kategorien = None  # plan/kategorien.yaml, beim ersten Gebrauch geladen (alte Form, ADR-0007 Schritt d)
        self._art_kategorien = {}  # Kategorien aus den Arten der Reise mit gruppe (neue Form)
        self.ids = {}
        self.bilder = {}  # Quelldatei -> relativer Zielpfad
        self.fassungen = set()  # Quelldateien, die schon fertige WebP-Fassungen der Bilderliste sind: nur kopieren (#455)
        self.nennungen = {}  # relativer Pfad einer großen Fassung im Text -> Eintrag der Bilderliste (wird zum figure, V15)
        self.im_text = set()  # große Fassungen, die im Text stehen: immer vorab geladen (V10a)
        self.spaeter = set()  # große Fassungen ohne Titel- oder Kopfbild: lädt der Service Worker erst beim Ansehen (V20)
        self._bilder = None  # plan/bilder.yaml, beim ersten Gebrauch geladen
        self.grundkarte = None  # PMTiles-Datei der Offline-Karte, falls vorhanden
        self.grundkarten = {}  # regionale Grundkarten der Recherche-Karten: Zielname -> Quelldatei
        self.hinweise = []  # Meldungen, die das Bauen nicht verhindern
        self.fussnoten = {}  # Quelldatei -> {Nummer: Definition}
        self.md = markdown.Markdown(extensions=["tables", "sane_lists"])
        pfad = self.reise_dir / "reise.json"
        if not pfad.exists():
            raise BauFehler([texte.satz("pruefung.bauen.datei_fehlt", pfad=pfad)])
        self.cfg = json.loads(pfad.read_text(encoding="utf-8"))
        # Eckdaten, Status, Personen, Bausteine, Regeln, Darstellung (docs/produkt.md); ohne die Datei kein Bau (#267)
        pfad = self.reise_dir / "reise.yaml"
        if not pfad.exists():
            raise BauFehler([texte.satz("pruefung.bauen.reise_yaml_fehlt", pfad=pfad)])
        try:
            self.reise_roh = yaml.safe_load(pfad.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as e:
            raise BauFehler([texte.satz("pruefung.bauen.yaml_reise", e=e)])
        self.eck = Reise(self.reise_roh, self.cfg, self.fehler, self.hinweise).daten()

    # ---------- Hilfen ----------
    def id_anlegen(self, id_, wo):
        if not ZIEL_ID.match(id_):
            self.fehler.append(texte.satz("pruefung.bauen.1", wo=wo, id_=id_))
        if id_ in self.ids:
            self.fehler.append(texte.satz("pruefung.bauen.2", id_=id_, w1=self.ids[id_], wo=wo))
        self.ids[id_] = wo

    def ignoriert(self, rel, titel):
        """Überschriften, die bewusst nicht auf die Seite kommen (reise.json -> ignorieren)."""
        return any(titel.startswith(t) for t in self.cfg.get("ignorieren", {}).get(rel, []))

    def lesen(self, rel):
        if rel is None:  # Datei ist für diese Reise nicht vorgesehen
            return ""
        p = self.reise_dir / rel
        if not p.exists():
            self.fehler.append(texte.satz("pruefung.bauen.3", rel=rel))
            return ""
        return self.fussnoten_lesen(p, p.read_text(encoding="utf-8"))

    def fussnoten_lesen(self, p, text):
        """Fußnoten-Definitionen „[^12]: Titel | URL | Datum“ stehen meist gesammelt am Dateiende, die Datei
        wird aber abschnittsweise umgewandelt. Deshalb hier je Datei einsammeln und aus dem Text nehmen
        (Leerzeile statt Zeile, damit Zeilennummern in Meldungen stimmen); html() setzt sie je Block ein."""
        noten, zeilen = {}, []
        for z in text.splitlines():
            m = FUSSNOTE_DEF.match(z)
            if m:
                noten[m.group(1)] = m.group(2).strip()
                z = ""
            zeilen.append(z)
        if noten:
            self.fussnoten[p] = noten
        return "\n".join(zeilen)

    def finde_abschnitt(self, rel, titel, nr, benutzt):
        """Exakter Treffer, sonst eindeutiger Präfix. -> Eintrag oder None"""
        karte = self.cfg.get("abschnitte", {}).get(rel, {})
        if titel in karte:
            benutzt.add(titel)
            return karte[titel]
        treffer = [k for k in karte if titel.startswith(k)]
        if len(treffer) == 1:
            benutzt.add(treffer[0])
            return karte[treffer[0]]
        if len(treffer) > 1:
            self.fehler.append(texte.satz("pruefung.bauen.4", rel=rel, nr=nr, titel=titel, treffer=treffer))
        return None

    def html(self, md_text, quelldatei):
        md_text = trenner_entfernen(md_text)
        md_text = self.bilder_umschreiben(md_text, quelldatei)
        self.md.reset()
        h = self.md.convert(normalisieren(md_text))
        pruefung = TextPruefung()
        pruefung.feed(h)
        if pruefung.fremd:
            self.fehler.append(texte.satz("pruefung.bauen.5", w1=Path(quelldatei).name, w2=', '.join(dict.fromkeys(pruefung.fremd))))
        for ziel in dict.fromkeys(pruefung.fremde_bilder):
            self.fehler.append(texte.satz("pruefung.bauen.bild_fremd", w1=Path(quelldatei).name, ziel=ziel))
        h = text_saeubern(h)
        h = tabellen_ordnen(h)
        h = re.sub(r'<a href="(https?://)', r'<a target="_blank" rel="noopener" href="\1', h)
        h = re.sub(r'<img ', '<img loading="lazy" ', h)
        h = re.sub(r'<li><a href="(medien/[^"]+\.(?:jpe?g|png|webp|gif))">([^<]*)</a>',
                   r'<li><a class="bild" target="_blank" href="\1"><img loading="lazy" src="\1" alt=""><span>\2</span></a>', h)
        h = self.figuren_setzen(h)
        return self.fussnoten_setzen(h, quelldatei)

    def fussnoten_setzen(self, h, quelldatei):
        """„[^12]“ -> hochgestellte Taste (kein Link: ein #-Ziel würde die Seite neu aufbauen) und am Ende
        des Blocks die Liste der hier zitierten Nachweise. Die Seite zeigt den Nachweis beim Antippen direkt
        an der Stelle (25.10.2026)."""
        noten = self.fussnoten.get(Path(quelldatei), {})
        benutzt = []
        def ersetze(m):
            n = m.group(1)
            if n not in noten:
                self.fehler.append(texte.satz("pruefung.bauen.6", w1=Path(quelldatei).name, w2=n))
                return m.group(0)
            if n not in benutzt:
                benutzt.append(n)
            return f'<sup class="fn"><button type="button" data-fn="{n}" aria-label="Nachweis {n}">{n}</button></sup>'
        h = FUSSNOTE_REF.sub(ersetze, h)
        if not benutzt:
            return h
        return h + '<ol class="fussnoten">' + "".join(
            f'<li value="{n}" data-fn="{n}">{fussnote_html(noten[n])}</li>' for n in benutzt) + "</ol>"

    # ---------- Bilder der Liste plan/bilder.yaml (#455, V10a) ----------
    def bild_eintraege(self):
        """Einträge der Bilderliste je Kennung (einmal gelesen); eine kaputte Liste ist ein Baufehler."""
        if self._bilder is None:
            try:
                self._bilder = {b["id"]: b for b in bildliste.laden(self.reise_dir)}
            except Exception as e:   # yaml wirft verschiedene Fehlerklassen
                self.fehler.append(texte.satz("pruefung.bauen.bild_liste", e=type(e).__name__))
                self._bilder = {}
        return self._bilder

    def bild_kennung(self, alt, bid, quelldatei, link=False):
        """![alt](BI-NN) -> Markdown-Bild der großen Fassung, das figuren_setzen nach dem Säubern zum figure macht (V15); ein
        Bildlink [Text](BI-NN) (link) behält den Text im Satz, das Bild folgt nach dem Absatz (V12). Zurückgezogen: das Bild
        entfällt ohne Fehler (vom Link bleibt der Text), unbekannt: Baufehler. Die große Fassung wird kopiert und vorab geladen."""
        b = self.bild_eintraege().get(bid)
        rest = alt if link else ""
        if b is None:
            self.fehler.append(texte.satz("pruefung.bauen.bild_unbekannt", w1=Path(quelldatei).name, bid=bid))
            return rest
        if not bildliste.aktiv(b):
            return rest
        rel = str((b.get("dateien") or {}).get("gross") or "")
        quelle = (self.reise_dir / rel).resolve()
        if not rel.startswith(bildliste.ORDNER + "/") or not quelle.is_file():
            self.fehler.append(texte.satz("pruefung.bauen.7", w1=Path(quelldatei).name, ziel=rel or bid))
            return rest
        self.bilder[quelle] = rel
        self.fassungen.add(quelle)
        self.nennungen[rel] = b
        self.im_text.add(rel)
        return f"{rest}![{alt}]({rel})"

    def nennung_daten(self, b):
        """Namensnennung als Daten (V16): {urheber, lizenz, lizenz_url, seite}; gemeinfrei nur der Urheber; bei quelle: reise
        oder ohne Angaben None. Links nur mit https."""
        if b.get("quelle") == "reise":
            return None
        if b.get("quelle") == "eigen":   # eigenes Foto (#582): nur der Name der hochladenden Person, keine Lizenz
            return {"urheber": str(b.get("urheber") or "")} if b.get("urheber") else None
        def https(url):
            return str(url) if str(url or "").startswith("https://") else None
        n = {"urheber": str(b.get("urheber") or "")}
        if not bildliste.gemeinfrei(b.get("lizenz")):
            n.update(lizenz=str(b.get("lizenz") or ""), lizenz_url=https(b.get("lizenz_url")), seite=https(b.get("seite")))
        return n if any(n.values()) else None

    def nennung_html(self, b):
        """Namensnennung im Text (V16): Urheber · Lizenz als Link · Commons-Seite; alle Werte maskiert."""
        n = self.nennung_daten(b) or {}
        if b.get("quelle") == "eigen":   # „Foto: <Name>“ (#582)
            return htmlmod.escape(texte.t(self.eck["sprache"], "seite.bild.foto_von", name=n["urheber"])) if n else ""
        def verweis(url, text):
            text = htmlmod.escape(str(text or ""))
            return f'<a target="_blank" rel="noopener" href="{htmlmod.escape(url)}">{text}</a>' if url and text else text
        teile = [htmlmod.escape(n.get("urheber") or ""), verweis(n.get("lizenz_url"), n.get("lizenz"))]
        if n.get("seite"):
            teile.append(verweis(n["seite"], texte.t(self.eck["sprache"], "inhalt.bild.commons")))
        return " · ".join(t for t in teile if t)

    def figur(self, m):
        """<img> einer großen Fassung im Text -> <figure> mit Knopf für die Großansicht, Bildunterschrift und Nennung (V15);
        None, wenn das Bild nicht aus der Bilderliste kommt."""
        b = self.nennungen.get(htmlmod.unescape(m.group(1)))
        if b is None:
            return None
        e = htmlmod.escape
        alt_text = re.search(r'\balt="([^"]*)"', m.group(0))
        alt = str(b.get("alt") or "") or htmlmod.unescape(alt_text.group(1) if alt_text else "")
        label = texte.t(self.eck["sprache"], "seite.bild.grossansicht", name=alt or b["id"])
        masse = "".join(f' {k}="{b[w]}"' for k, w in (("width", "breite"), ("height", "hoehe"))
                        if isinstance(b.get(w), int) and not isinstance(b.get(w), bool))
        knopf = (f'<button type="button" class="bild text" data-bild="{e(b["id"])}" aria-label="{e(label)}">'
                 f'<img loading="lazy" src="{m.group(1)}" alt="{e(alt)}"{masse}></button>')
        unter = [f'<span class="bildtext">{e(str(b["bildunterschrift"]))}</span>'] if b.get("bildunterschrift") else []
        nennung = self.nennung_html(b)
        unter += [f'<span class="nennung">{nennung}</span>'] if nennung else []
        return "<figure>" + knopf + (f"<figcaption>{''.join(unter)}</figcaption>" if unter else "") + "</figure>"

    def figuren_setzen(self, h):
        """Bilder der Liste im gesäuberten Text -> figure (erst nach dem Säubern: figure und button sind im Reisetext nicht
        erlaubt). Ein figure darf nicht in einem Absatz stehen: Es folgt dem Absatz, der Text bleibt; ein leerer Absatz entfällt."""
        bild = re.compile(r'<img [^>]*src="(' + re.escape(bildliste.ORDNER) + r'/[^"]+)"[^>]*>')
        def absatz(m):
            figuren = []
            def heraus(i):
                f = self.figur(i)
                figuren.append(f) if f else None
                return "" if f else i.group(0)
            innen = bild.sub(heraus, m.group(1))
            if not figuren:
                return m.group(0)
            return (f"<p>{innen}</p>" if innen.strip() else "") + "".join(figuren)
        h = re.sub(r"<p>(.*?)</p>", absatz, h, flags=re.S)
        # Bilder außerhalb eines Absatzes (Liste, Tabelle) an ihrer Stelle; ein schon gesetztes figure bleibt unberührt (F001)
        teile = re.split(r"(<figure>.*?</figure>)", h, flags=re.S)
        return "".join(t if t.startswith("<figure>") else bild.sub(lambda i: self.figur(i) or i.group(0), t) for t in teile)

    def bilder_umschreiben(self, text, quelldatei):
        def ersetze(m):
            ausruf, alt, ziel = m.groups()
            if ziel in self.nennungen:   # eben aufgelöstes Bild der Bilderliste (Pfad relativ zur Reise)
                return m.group(0)
            if not ziel.lower().endswith(BILD_ENDUNGEN) or re.match(r"[a-z]+://", ziel):
                return m.group(0)
            quelle = (Path(quelldatei).parent / ziel).resolve()
            if not quelle.exists():
                self.fehler.append(texte.satz("pruefung.bauen.7", w1=Path(quelldatei).name, ziel=ziel))
                return m.group(0)
            try:
                rel = quelle.relative_to(self.reise_dir.resolve())
            except ValueError:
                self.fehler.append(texte.satz("pruefung.bauen.8", w1=Path(quelldatei).name, ziel=ziel))
                return m.group(0)
            self.bilder[quelle] = rel.as_posix()
            return f"{ausruf}[{alt}]({rel.as_posix()})"
        text = BILD_KENNUNG_IM_TEXT.sub(lambda m: self.bild_kennung(m.group(1), m.group(2).upper(), quelldatei), text)
        text = BILDLINK_IM_TEXT.sub(lambda m: self.bild_kennung(m.group(1), m.group(2).upper(), quelldatei, link=True), text)
        return BILD_LINK.sub(ersetze, text)

    def bloecke(self, sid, body, quelldatei, wo):
        """### -Abschnitte -> (einleitung_html, [Block])"""
        intro, teile = zerlege(body, 3)
        bl = []
        for titel, nr, b in teile:
            bid = f"{sid}.{slug(titel)}"
            self.id_anlegen(bid, f"{wo}:{nr}")
            bl.append({"id": bid, "titel": titel, "html": self.html(b, quelldatei)})
        return self.html(intro, quelldatei) if intro.strip() else "", bl

    # ---------- Bauen ----------
    def etappe_ohne_strecke(self, titel):
        """E-ID eines Dossier-Abschnitts im alten Format („Etappe 10: …“), zu dem der Plan keine Strecke hat, sonst None. Er hat nie eine
        Kennung bekommen und kann keine bekommen (die Umstellung kennt Start und Ziel nicht): Archiv-Text, nicht gezeigt, kein Fehler (#357).
        Der Text bleibt in der Datei. Eine Überschrift mit Kennung („E-99 …“) ohne Strecke bleibt ein Fehler (Tippfehler-Schutz, #269)."""
        a = ETAPPE_ALT.match(titel)
        if not a:
            return None
        eid = f"E-{int(a.group(1)):02d}"
        if not hasattr(self, "_plan_strecken"):
            r_cfg = self.cfg.get("routen")
            try:
                roh = (yaml.safe_load((self.reise_dir / r_cfg["datei"]).read_text(encoding="utf-8")) or {}) if r_cfg else {}
            except (OSError, yaml.YAMLError):
                roh = {}
            self._plan_strecken = set((roh.get("strecken") or {}).keys())
            self.archiv_etappen = []
        if not self._plan_strecken or eid in self._plan_strecken:
            return None
        self.archiv_etappen.append(eid)
        return eid

    def dossier_lesen(self, abschnitte, benutzt):
        """Etappen-Dossier und Unterkünfte-Dossier (#269): Abschnitte „## E-… Name“ sind Lesetext einer Strecke (Einleitung,
        Blöcke mit Ebene), alle anderen Wissen wie in reise.json abschnitte. -> {E-ID: Abschnitt}; die Strecke selbst (Titel,
        Art, Kennzahlen) steht in routen.yaml, geprüft wird nach dem Routenmodell (strecken_lesetext)."""
        c = self.cfg
        lesetexte, wo_von = {}, {}
        d_rel, u_rel = c.get("etappen_dossier"), c.get("unterkuenfte_dossier")
        text = self.lesen(d_rel)
        _, teile = zerlege(text, 2)
        benutzt[d_rel] = set()
        for titel, nr, body in teile:
            wo = f"{d_rel}:{nr}"
            if self.etappe_ohne_strecke(titel):
                continue
            m = STRECKE_UEBERSCHRIFT.match(titel)
            if m:
                eid = m.group(1)
                if eid in lesetexte:
                    self.fehler.append(texte.satz("pruefung.bauen.2", id_=eid, w1=wo_von[eid], wo=wo))
                    continue
                wo_von[eid] = wo
                intro, bl = self.bloecke(eid, body, self.reise_dir / d_rel, wo)
                for b in bl:
                    b["ebene"] = self.ebene(b["titel"])
                lesetexte[eid] = {"id": eid, "typ": "strecke", "titel": m.group(2) or eid, "intro": intro, "bloecke": bl}
                abschnitte.append(lesetexte[eid])
                continue
            if self.ignoriert(d_rel, titel):
                continue
            eintrag = self.finde_abschnitt(d_rel, titel, nr, benutzt[d_rel])
            if not eintrag:
                self.fehler.append(texte.satz("pruefung.bauen.9", wo=wo, titel=titel))
                continue
            abschnitte.append(self.wissen(eintrag, titel, body, d_rel, wo))

        # Unterkünfte-Dossier
        text = self.lesen(u_rel)
        _, teile = zerlege(text, 2)
        benutzt[u_rel] = set()
        for titel, nr, body in teile:
            wo = f"{u_rel}:{nr}"
            if self.etappe_ohne_strecke(titel):
                continue
            m = STRECKE_UEBERSCHRIFT.match(titel)
            if m:
                eid = m.group(1)
                if eid not in lesetexte:
                    self.fehler.append(texte.satz("pruefung.bauen.10", wo=wo, titel=titel))
                    continue
                bid = f"{eid}.unterkuenfte-liste"
                self.id_anlegen(bid, wo)
                titel_u = texte.wort(self.eck["sprache"], "inhalt.ebene.unterkuenfte")
                lesetexte[eid]["bloecke"].append(
                    {"id": bid, "titel": titel_u, "ebene": self.ebene(titel_u),
                     "html": self.html(body, self.reise_dir / u_rel)})
                continue
            if self.ignoriert(u_rel, titel):
                continue
            eintrag = self.finde_abschnitt(u_rel, titel, nr, benutzt[u_rel])
            if not eintrag:
                self.fehler.append(texte.satz("pruefung.bauen.11", wo=wo, titel=titel))
                continue
            abschnitte.append(self.wissen(eintrag, titel, body, u_rel, wo))
        self.lesetext_wo = wo_von
        return lesetexte

    def strecken_lesetext(self, lesetexte, route):
        """Lesetext der Dossiers gegen das Routenmodell (#269): jeder Abschnitt gehört zu einer Strecke (sonst eine Meldung, nicht
        still ignoriert); Titel aus der Strecke; im Plan, Optionen, Nebenroute für Reiter und Chips; Gliederung der Art."""
        strecken = (route or {}).get("strecken") or {}
        for eid, e in list(lesetexte.items()):
            if eid not in strecken:
                self.fehler.append(texte.satz("pruefung.bauen.dossier_ohne_strecke", wo=self.lesetext_wo[eid], eid=eid))
                continue
            e["titel"] = strecken[eid].get("titel") or e["titel"]
        if not route:
            return
        aktiv = set(route["aktiv_strecken"])
        for e in lesetexte.values():
            e["im_plan"] = e["id"] in aktiv
            e["optionen"] = [o["id"] for w in route["wahlstellen"] for o in w["optionen"]
                             if e["id"] in o["alle_strecken"] and not o["aktiv"]]
            e["nebenroute"] = not e["im_plan"] and not e["optionen"]
        self.lesetext_pruefen(lesetexte, route)

    def orte_lesen(self, abschnitte):
        """Orte mit Übersicht und Highlights: je Datei Abschnitte „## O-xx Name“ (reise.json -> orte_dossiers). Die O-ID legt
        routen.yaml an; hier nur Inhalt und Blöcke, geprüft wird nach dem Routenmodell. -> {O-ID: Fundstelle}"""
        orte_inhalt = {}
        for rel in self.cfg.get("orte_dossiers", []):
            _, teile = zerlege(self.lesen(rel), 2)
            for titel, nr, body in teile:
                wo = f"{rel}:{nr}"
                m = re.match(r"^(O-\d+)\s+(.+)$", titel)
                if not m:
                    self.fehler.append(texte.satz("pruefung.bauen.16", wo=wo, titel=titel))
                    continue
                oid, name = m.groups()
                if oid in orte_inhalt:
                    self.fehler.append(texte.satz("pruefung.bauen.17", wo=wo, oid=oid, w1=orte_inhalt[oid]))
                    continue
                orte_inhalt[oid] = wo
                intro, bl = self.bloecke(oid, body, self.reise_dir / rel, wo)
                abschnitte.append({"id": oid, "typ": "ort", "titel": name, "intro": intro, "bloecke": bl})
        return orte_inhalt

    def daten(self):
        c = self.cfg
        self.ebenen_pruefen()
        abschnitte = []
        benutzt = {}
        d_rel, u_rel, p_rel = c.get("etappen_dossier"), c.get("unterkuenfte_dossier"), c.get("plan")

        # Etappen-Dossier (Lesetext der Strecken) und Wissensabschnitte, Unterkünfte-Dossier
        lesetexte = self.dossier_lesen(abschnitte, benutzt)

        # Plan
        text = self.lesen(p_rel)
        vor, teile = zerlege(text, 2)
        vor = "\n".join(z for z in vor.splitlines() if not z.startswith("# "))
        plan_kopf = self.html(vor, self.reise_dir / p_rel) if vor.strip() else ""
        benutzt[p_rel] = set()
        tab_cfg = c.get("tabellen", {})
        tab_benutzt = set()
        for titel, nr, body in teile:
            wo = f"{p_rel}:{nr}"
            if titel in tab_cfg:
                tab_benutzt.add(titel)
                sid, typ, art = tab_cfg[titel]
                abschnitte.append(self.tabellen_abschnitt(sid, typ, art, titel, body, p_rel, wo))
                continue
            if self.ignoriert(p_rel, titel):
                continue
            eintrag = self.finde_abschnitt(p_rel, titel, nr, benutzt[p_rel])
            if not eintrag:
                self.fehler.append(texte.satz("pruefung.bauen.12", wo=wo, titel=titel))
                continue
            abschnitte.append(self.wissen(eintrag, titel, body, p_rel, wo))
        for titel in tab_cfg:
            if titel not in tab_benutzt:
                self.fehler.append(texte.satz("pruefung.bauen.13", titel=titel, p_rel=p_rel))

        # Weitere Dateien, die nur Abschnitte mit IDs enthalten (z. B. Recherche, Planungsstand)
        for rel in c.get("abschnitte", {}):
            if rel in (d_rel, u_rel, p_rel):
                continue
            vor, teile = zerlege(self.lesen(rel), 2)
            benutzt[rel] = set()
            # Text vor dem ersten ## (z. B. Zusammenfassung unter der Hauptüberschrift) geht nicht
            # stillschweigend verloren: in reise.json unter "#" eine ID geben oder in "ignorieren" "#".
            h1 = next((z[2:].strip() for z in vor.splitlines() if z.startswith("# ")), "")
            vor = trenner_entfernen("\n".join(z for z in vor.splitlines() if not z.startswith("# ")))
            if vor.strip() and not self.ignoriert(rel, "#"):
                eintrag = self.cfg["abschnitte"][rel].get("#")
                if eintrag:
                    benutzt[rel].add("#")
                    abschnitte.append(self.wissen(eintrag, h1 or rel, vor, rel, f"{rel}:1"))
                else:
                    self.fehler.append(texte.satz("pruefung.bauen.14", rel=rel))
            for titel, nr, body in teile:
                wo = f"{rel}:{nr}"
                if self.ignoriert(rel, titel):
                    continue
                eintrag = self.finde_abschnitt(rel, titel, nr, benutzt[rel])
                if not eintrag:
                    self.fehler.append(texte.satz("pruefung.bauen.15", wo=wo, titel=titel))
                    continue
                abschnitte.append(self.wissen(eintrag, titel, body, rel, wo))

        orte_inhalt = self.orte_lesen(abschnitte)

        fragen = self.fragen(c["fragen"]) if c.get("fragen") else {"spalten": [], "zeilen": []}

        # Rückwärts-Prüfung: Einträge in reise.json ohne Überschrift
        for rel, karte in c.get("abschnitte", {}).items():
            if rel not in benutzt:
                self.fehler.append(texte.satz("pruefung.bauen.18", rel=rel))
                continue
            for titel in karte:
                if titel not in benutzt[rel]:
                    self.fehler.append(texte.satz("pruefung.bauen.19", titel=titel, rel=rel))

        # Routenmodell (Tage, Strecken, Unterkünfte, Wahlstellen)
        route = None
        r_cfg = c.get("routen")
        if r_cfg:
            r_rel = r_cfg["datei"]
            try:
                roh = yaml.safe_load(self.lesen(r_rel)) or {}
            except yaml.YAMLError as e:
                self.fehler.append(texte.satz("pruefung.bauen.20", r_rel=r_rel, e=e))
                roh = {}
            status = {z["id"]: z["status"] for z in fragen["zeilen"]}
            if "entscheider" in roh:
                self.fehler.append(texte.satz("pruefung.bauen.21", r_rel=r_rel))
            organisator = [p["name"] for p in self.eck["personen"] if p["rolle"] == "organisator"]
            # Arten und Merkmale der Reise (docs/ontologie.md): plan/arten.yaml neben routen.yaml
            a_rel = str(Path(r_rel).with_name("arten.yaml"))
            try:
                arten = yaml.safe_load(self.lesen(a_rel)) if (self.reise_dir / a_rel).exists() else None
            except yaml.YAMLError as e:
                self.fehler.append(texte.satz("pruefung.bauen.22", a_rel=a_rel, e=e))
                arten = None
            routen = Routen(roh, set(lesetexte), status, self.fehler, self.id_anlegen, r_rel, arten=arten,
                            entscheider=organisator,
                            wissen={i for i in self.ids if i.startswith("W-")}, sprache=self.eck["sprache"])
            route = routen.bauen()
            verhalten_anwenden(route, self.eck["verhalten"], self.eck["sprache"])
            self._art_kategorien = kategorien_aus_arten(route) if route else {}
            for oid, wo in orte_inhalt.items():
                if route and oid not in route["orte"]:
                    self.fehler.append(texte.satz("pruefung.bauen.23", wo=wo, oid=oid))
            if route:
                self.karte_bauen(r_cfg, route, lesetexte)
                self.lage_ergaenzen(route)
                self.dinge_lesetext(route, r_rel)
                self.zeit_anzeigen(route)
            if route:
                for art in ("tagesplan", "unterkuenfte"):
                    if art not in r_cfg:
                        continue
                    sid, titel = r_cfg[art]
                    a = next((x for x in abschnitte if x["id"] == sid), None)
                    if a is None:
                        self.id_anlegen(sid, f"reise.json routen.{art}")
                        a = {"id": sid, "typ": "plan", "titel": titel, "intro": "", "bloecke": []}
                        abschnitte.insert(0, a)
                    a["route_ansicht"] = art
        # Lesetext ohne Strecke wird gemeldet; scheitert schon das Routenmodell, steht dessen Meldung (keine Folgemeldungen)
        if route or not r_cfg:
            self.strecken_lesetext(lesetexte, route)
        if route:
            self.orte_lesetext_pruefen(abschnitte, route)

        # Packliste (ADR-0010): plan/packliste.yaml neben routen.yaml; ihre Gegenstände hängen über an: an Dingen der Route
        packliste = None
        if route:
            packliste = self.packliste_bauen(routen, str(Path(r_cfg["datei"]).parent / "packliste.yaml"))

        # Claudes Vorschläge zu Wünschen (Wunsch-Brett, Paket G): plan/wuensche.yaml neben routen.yaml
        wunsch_vorschlaege = {}
        if route and (self.reise_dir / Path(r_cfg["datei"]).parent / "wuensche.yaml").exists():
            wunsch_vorschlaege = self.wunsch_vorschlaege(str(Path(r_cfg["datei"]).parent / "wuensche.yaml"), route)

        # Orte und Wissen in beide Richtungen verknüpfen (reise.json orte_wissen -> YAML; 25.10.2026)
        if c.get("orte_wissen"):
            self.orte_wissen(c["orte_wissen"], abschnitte)

        # Karten in der Recherche: Orte je Block auf regionalen Offline-Karten (reise.json wissen_punkte; Issue #64)
        wissen_karte = self.wissen_karte(c.get("wissen_punkte"), abschnitte, route) if c.get("wissen_punkte") or (route and kartenpunkte_aus_dingen(route)[1]) else None

        self.uebersichten_anhaengen(c.get("uebersichten"), abschnitte, route)
        kategorien = self.kategorien_laden()   # auch ohne Punkte prüfen, damit ein Fehler in der Datei nicht schlummert
        if c.get("eckdaten") and not any(a["id"] == c["eckdaten"] for a in abschnitte):
            self.fehler.append(texte.satz("pruefung.bauen.eckdaten_fehlt", sid=c["eckdaten"]))
        bilder = self.bilder_daten()
        bilder_entfernt = self.bilder_entfernt_daten()
        if self.fehler:
            raise BauFehler(list(dict.fromkeys(self.fehler)))
        # Bilder der Reise (#455, V12): nur mit aktiven Bildern, sonst fehlt der Schlüssel ganz (keine Bilddaten, AC-12)
        return {
            # Eckdaten, Darstellung, Status, Personen, Bausteine, Regeln aus reise.yaml (engine/reise.py)
            "reise": self.eck,
            "inhaltswoerter": texte.seite_inhaltswoerter(),   # Wörter, an denen die Seite Inhalt erkennt (Fragestatus, Tag n, …), alle Sprachen
            "plan_kopf": plan_kopf,
            "abschnitte": abschnitte,
            "fragen": fragen,
            "route": route,
            "packliste": packliste,
            "wissen_karte": wissen_karte,
            "kategorien": kategorien,
            "wunsch_vorschlaege": wunsch_vorschlaege,
            **({"bilder": bilder} if bilder else {}),
            **({"bilder_entfernt": bilder_entfernt} if bilder_entfernt else {}),
        }

    def bilder_daten(self):
        """Aktive Bilder der Liste für die Seite (V12), in der Reihenfolge der Liste; das erste Bild eines Dings ist sein Kopfbild.
        Beide Fassungen werden kopiert; die große eines Bildes, das weder Titel- noch Kopfbild ist, lädt der Service Worker
        erst beim Ansehen (V20). Nennung als Daten, nicht als HTML."""
        aus, mit_kopf = [], set()
        for b in self.bild_eintraege().values():
            if not bildliste.aktiv(b):
                continue
            d = b.get("dateien") or {}
            klein, gross = str(d.get("klein") or ""), str(d.get("gross") or "")
            fehlt = [r or b["id"] for r in (klein, gross) if not r.startswith(bildliste.ORDNER + "/") or not (self.reise_dir / r).is_file()]
            if fehlt:   # ohne Datei kein Bild auf der Seite; ein Fehler ist es erst, wenn der Text es zeigen will (bild_kennung)
                self.hinweise += [texte.satz("pruefung.bauen.7", w1=bildliste.LISTE, ziel=r) for r in dict.fromkeys(fehlt)]
                continue
            for r in (klein, gross):
                quelle = (self.reise_dir / r).resolve()
                self.bilder[quelle] = r
                self.fassungen.add(quelle)
            zu, titel = str(b.get("zu") or ""), bool(b.get("titelbild"))
            if zu in mit_kopf and not titel:
                self.spaeter.add(gross)
            mit_kopf.add(zu)
            aus.append({"id": b["id"], "zu": zu, "klein": klein, "gross": gross, "alt": str(b.get("alt") or ""),
                        "bildunterschrift": str(b.get("bildunterschrift") or ""), "titel": titel,
                        "breite": b.get("breite"), "hoehe": b.get("hoehe"), "nennung": self.nennung_daten(b),
                        # eigenes Foto (#582): die Seite zeigt „Foto entfernen“ der hochladenden Person und Organisator:innen
                        **({"eigen": True, "besitzer": str(b.get("besitzer") or "")} if b.get("quelle") == "eigen" else {})})
        return aus

    def bilder_entfernt_daten(self):
        """Entfernte eigene Fotos (#582) für den Verlauf der Seite: nur Kennung, Ding, Datum und wer, ohne Dateien und Texte."""
        aus = []
        for b in self.bild_eintraege().values():
            if bildliste.entfernt(b):
                e = b.get("entfernt") if isinstance(b.get("entfernt"), dict) else {}
                aus.append({"id": b["id"], "zu": str(b.get("zu") or ""), "datum": str(e.get("datum") or ""), "wer": str(e.get("wer") or "")})
        return aus

    def bilder_offline_pruefen(self, dateien):
        """Summe der vorab geladenen Bilddateien gegen bilder.offline_mb aus reise.yaml (V3): darüber eine Warnung, der Bau gelingt."""
        summe = sum((self.ziel_dir / f).stat().st_size for f in dateien
                    if f.lower().endswith(BILD_ENDUNGEN) and (self.ziel_dir / f).is_file())
        grenze = bilder_grenzen(self.reise_roh)["offline_mb"]
        if summe > grenze * 1024 * 1024:
            self.hinweise.append(texte.satz("pruefung.bauen.bilder_offline", mb=round(summe / 1024 / 1024, 1), grenze=grenze))

    def packliste_bauen(self, routen, rel):
        """plan/packliste.yaml der Reise prüfen und aufbereiten (engine/packliste.py, ADR-0010) -> dict oder None (keine Datei und keine
        Art mit Grundform gegenstand)."""
        import packliste as pl
        roh = None
        if (self.reise_dir / rel).exists():
            try:
                roh = yaml.safe_load(self.lesen(rel))
            except yaml.YAMLError as e:
                self.fehler.append(texte.satz("pruefung.bauen.packliste_yaml", rel=rel, e=e))
                return None
            roh = roh if roh is not None else {}
        return pl.pruefen_und_bauen(routen, roh, [p["name"] for p in self.eck["personen"]],
                                    lambda satz: self.fehler.append(satz), self.id_anlegen, rel)

    def wunsch_vorschlaege(self, rel, route):
        """Claudes Vorschläge zu Wünschen (Paket G): je Wunsch (R-…) die Stellen, an die er passt (bezug), eine kurze
        Notiz mit Herkunft und, wenn daraus eine Option wurde, deren ID. Der Wunschtext steht nicht hier, sondern in der
        Rückmelde-Ablage. Eingeplant ist ein Wunsch erst, wenn ein:e Organisator:in diese Option wählt (gewaehlt) oder ihn auf dem
        Brett bestätigt; Claude kann ihn nicht einplanen."""
        try:
            roh = yaml.safe_load(self.lesen(rel)) or {}
        except yaml.YAMLError as e:
            self.fehler.append(texte.satz("pruefung.bauen.24", rel=rel, e=e))
            return {}
        if not isinstance(roh, dict):
            self.fehler.append(texte.satz("pruefung.bauen.25", rel=rel))
            return {}
        optionen = {o["id"]: o for w in route.get("wahlstellen") or [] for o in w["optionen"]}
        bekannt = set(self.ids) | set(route.get("unterkuenfte") or {}) | set(route.get("orte") or {}) | set(optionen)
        aus = {}
        for rid, v in roh.items():
            wo = f"{rel}: {rid}"
            if not re.match(r"^R-\d{8}-\d{6}-[0-9a-f]{4}$", str(rid)):
                self.fehler.append(texte.satz("pruefung.bauen.26", wo=wo))
                continue
            if not isinstance(v, dict) or set(v) - {"bezug", "notiz", "option"}:
                self.fehler.append(texte.satz("pruefung.bauen.27", wo=wo))
                continue
            bezug = v.get("bezug") or []
            if isinstance(bezug, str):
                bezug = [bezug]
            if not isinstance(bezug, list) or not all(isinstance(x, str) for x in bezug):
                self.fehler.append(texte.satz("pruefung.bauen.28", wo=wo))
                continue
            for x in bezug:
                if x not in bekannt:
                    self.fehler.append(texte.satz("pruefung.bauen.29", wo=wo, x=x))
            notiz = v.get("notiz") or ""
            if not isinstance(notiz, str):
                self.fehler.append(texte.satz("pruefung.bauen.30", wo=wo))
                notiz = ""
            option = v.get("option")
            if option is not None and option not in optionen:
                self.fehler.append(texte.satz("pruefung.bauen.31", wo=wo, option=option))
                option = None
            aus[rid] = {"bezug": bezug, "notiz": notiz.strip(), "option": option,
                        "gewaehlt": bool(option) and optionen[option]["status"] == "gewaehlt"}
        return aus

    def uebersichten_anhaengen(self, roh, abschnitte, route):
        """Übersichten je Art an Abschnitten des Wissens (ADR-0007, Schritt e; reise.json „uebersichten“: {W-…: [Art, …]}): Jeder genannte
        Abschnitt bekommt die Liste der Arten, deren Übersicht bei ihm steht (abschnitt["uebersicht"]); die Seite zeichnet sie aus den Daten."""
        if roh is None:
            return
        if not isinstance(roh, dict):
            self.fehler.append(texte.satz("pruefung.bauen.uebersichten_form"))
            return
        arten = (route or {}).get("arten") or {}
        je_id = {a["id"]: a for a in abschnitte}
        for wid, liste in roh.items():
            if wid not in je_id:
                self.fehler.append(texte.satz("pruefung.bauen.uebersicht_abschnitt", wid=wid))
                continue
            if not isinstance(liste, list) or not liste or not all(isinstance(x, str) for x in liste):
                self.fehler.append(texte.satz("pruefung.bauen.uebersicht_liste", wid=wid))
                continue
            for x in liste:
                if x not in arten:
                    self.fehler.append(texte.satz("pruefung.bauen.uebersicht_art", wid=wid, x=x, w1=", ".join(arten) or "–"))
            je_id[wid]["uebersicht"] = [x for x in liste if x in arten]

    def kategorien_laden(self):
        """Kartenkategorien der Reise -> {Schlüssel: Definition}: die Arten mit gruppe (ADR-0007, Schritt d; eine Art ist die einzige
        Taxonomie) und, in der alten Form, plan/kategorien.yaml (eine Art gleichen Schlüssels gilt zuerst)."""
        return {**self.kategorien_datei(), **self._art_kategorien}

    def kategorien_datei(self):
        """plan/kategorien.yaml der Reise (alte Form) -> {Schlüssel: Definition}; fehlt die Datei, ist es leer. Wer Punkte hat,
        braucht Kategorien (kategorie_pruefen meldet es je Punkt)."""
        if self._kategorien is not None:
            return self._kategorien
        rel = "plan/kategorien.yaml"
        self._kategorien = {}
        if not (self.reise_dir / rel).exists():
            return self._kategorien
        try:
            roh = yaml.safe_load(self.lesen(rel)) or {}
        except yaml.YAMLError as e:
            self.fehler.append(texte.satz("pruefung.bauen.32", rel=rel, e=e))
            return self._kategorien
        roh = roh.get("kategorien") if isinstance(roh, dict) else None
        if not isinstance(roh, dict):
            self.fehler.append(texte.satz("pruefung.bauen.33", rel=rel))
            return self._kategorien
        for k, d in roh.items():
            wo = f"{rel} {k}"
            if not re.fullmatch(KATEGORIE_MUSTER, str(k)):
                self.fehler.append(texte.satz("pruefung.bauen.34", wo=wo))
                continue
            if not isinstance(d, dict) or d.get("gruppe") not in KATEGORIE_GRUPPEN:
                self.fehler.append(texte.satz("pruefung.bauen.35", wo=wo, w1=' oder '.join(KATEGORIE_GRUPPEN)))
                continue
            if set(d) - KATEGORIE_FELDER:
                self.fehler.append(texte.satz("pruefung.bauen.36", wo=wo, w1=', '.join(sorted(set(d) - KATEGORIE_FELDER))))
            if not d.get("name"):
                self.fehler.append(texte.satz("pruefung.bauen.37", wo=wo))
            f = d.get("farbe")
            if f not in KATEGORIE_FARBEN and not (isinstance(f, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", f)):
                self.fehler.append(texte.satz("pruefung.bauen.38", wo=wo, w1=', '.join(KATEGORIE_FARBEN)))
            if d.get("symbol") and d["symbol"] not in SYMBOLE:
                self.fehler.append(texte.satz("pruefung.bauen.39", wo=wo, w1=', '.join(SYMBOLE)))
            arten = d.get("arten") or {}
            if not isinstance(arten, dict):
                self.fehler.append(texte.satz("pruefung.bauen.40", wo=wo))
                arten = {}
            for a, ad in arten.items():
                ad = ad if isinstance(ad, dict) else {"name": ad}
                if set(ad) - KATEGORIE_ART_FELDER:
                    self.fehler.append(texte.satz("pruefung.bauen.41", wo=wo, a=a, w1=', '.join(sorted(set(ad) - KATEGORIE_ART_FELDER))))
                if ad.get("symbol") and ad["symbol"] not in SYMBOLE:
                    self.fehler.append(texte.satz("pruefung.bauen.42", wo=wo, a=a, w1=', '.join(SYMBOLE)))
                arten[a] = ad
            self._kategorien[k] = {"gruppe": d["gruppe"], "name": str(d.get("name") or k), "einzahl": d.get("einzahl"), "farbe": f,
                                   "symbol": d.get("symbol"), "nummeriert": bool(d.get("nummeriert")), "arten": arten}
        return self._kategorien

    def kategorie_pruefen(self, wo, p, gruppe):
        """Die kat eines Kartenpunkts muss in plan/kategorien.yaml stehen, in der Gruppe der Karte."""
        k = self.kategorien_laden()
        gueltig = [n for n, d in k.items() if d["gruppe"] == gruppe]
        if p.get("kat") in gueltig:
            return
        if not gueltig:
            self.fehler.append(texte.satz("pruefung.bauen.43", wo=wo, w1=p.get('kat'), gruppe=gruppe))
        else:
            self.fehler.append(texte.satz("pruefung.bauen.44", wo=wo, w1=', '.join(gueltig)))

    def wissen_karte(self, rel, abschnitte, route=None):
        """Punkte je Wissens-Block (W-….<slug>) mit regionalen Grundkarten. Erzeugt vom Betrieb (Punkte aus OpenStreetMap),
        von Hand geprüft. Punkte ohne Lage (nicht gefunden) oder außerhalb jeder Grundkarte kommen nicht auf die
        Karte und werden gemeldet; Namen der gezeigten Punkte werden im Blocktext zu Kartenlinks."""
        try:
            roh = (yaml.safe_load(self.lesen(rel)) or {}) if rel and (self.reise_dir / rel).exists() else {}
        except yaml.YAMLError as e:
            self.fehler.append(texte.satz("pruefung.bauen.45", rel=rel, e=e))
            return None
        # Punkte als Dinge (ADR-0007, Schritt d): Aufenthalte mit an: <Block des Wissens>, deren Art die gruppe wissen hat
        if route_blocke := kartenpunkte_aus_dingen(route)[1] if route else {}:
            roh = {**roh, "bloecke": {**(roh.get("bloecke") or {}),
                                      **{b: [*((roh.get("bloecke") or {}).get(b) or []), *l] for b, l in route_blocke.items()}}}
        stand = roh.get("stand")
        if stand is not None and als_datum(stand) is None:
            self.fehler.append(texte.satz("pruefung.bauen.46", rel=rel))
            stand = None
        karten, fehlen = {}, []
        for name, g in (roh.get("grundkarten") or {}).items():
            r = (g or {}).get("rahmen") or {}
            if not all(isinstance(r.get(x), (int, float)) for x in ("nord", "sued", "west", "ost")):
                self.fehler.append(texte.satz("pruefung.bauen.47", rel=rel, name=name))
                continue
            datei = self.reise_dir / "medien" / "karte" / f"{name}.pmtiles"
            if not datei.exists():
                fehlen.append(name)
                continue
            self.grundkarten[f"karte-{name}.pmtiles"] = datei
            karten[name] = {"url": f"karte-{name}.pmtiles", "titel": g.get("titel", name), "rahmen": r,
                            "maxzoom": pmtiles_maxzoom(datei)}
        if fehlen:
            self.hinweise.append(texte.satz("pruefung.bauen.48", w1=', '.join(fehlen)))
        bloecke = {b["id"]: b for a in abschnitte if a["typ"] != "ort" for b in a["bloecke"]}
        aus, ohne = {}, []
        for bid, liste in (roh.get("bloecke") or {}).items():
            if bid not in bloecke:
                self.fehler.append(texte.satz("pruefung.bauen.49", rel=rel, bid=bid))
                continue
            zeigen = []
            for i, p in enumerate(liste or []):
                wo = f"{rel}: {bid} Punkt {i + 1}"
                self.kategorie_pruefen(wo, p, "wissen")
                if not p.get("name"):
                    self.fehler.append(texte.satz("pruefung.bauen.50", wo=wo))
                lage = p.get("lage")
                if p.get("ohne_karte"):  # bewusst ohne Punkt, Grund steht in der Datei
                    continue
                if lage is None:
                    ohne.append(texte.satz("pruefung.bauen.ort_ohne_karte", name=p.get("name"), bid=bid.split(".")[0]))
                    continue
                if not (isinstance(lage, list) and len(lage) == 2 and all(isinstance(x, (int, float)) for x in lage)):
                    self.fehler.append(texte.satz("pruefung.bauen.51", wo=wo))
                    continue
                if not p.get("quelle"):
                    self.fehler.append(texte.satz("pruefung.bauen.52", wo=wo))
                k = next((n for n, g in karten.items() if g["rahmen"]["sued"] <= lage[0] <= g["rahmen"]["nord"]
                          and g["rahmen"]["west"] <= lage[1] <= g["rahmen"]["ost"]), None)
                if k is None:
                    if karten:
                        ohne.append(texte.satz("pruefung.bauen.ort_ausserhalb", name=p.get("name"), bid=bid.split(".")[0]))
                    continue
                g = punkt_geprueft(p, stand, wo, self.fehler)
                zeigen.append({x: p[x] for x in ("name", "auch", "kat", "lage", "quelle", "hinweis") if p.get(x)} | {"karte": k}
                              | ({"geprueft": g} if g else {}))
            if zeigen:
                aus[bid] = zeigen
                bloecke[bid]["html"] = punkte_verlinken(bloecke[bid]["html"], bid, zeigen)
        if ohne:
            self.hinweise.append(texte.satz("pruefung.bauen.53", rel=rel, n=len(ohne), w2=texte.Satz.verbinden(ohne)))
        if not aus:
            return None
        return {"grundkarten": karten, "punkte": aus,
                "namensnennung": roh.get("namensnennung", "© OpenStreetMap-Mitwirkende · Protomaps")}

    def lage_ergaenzen(self, route):
        """Lage der Unterkünfte (ADR-0004): fehlt der Punkt, kommt er aus plan/punkte.yaml (Eintrag mit id: U-…, mit dessen
        Quelle). Ab Status fest mahnt der Bau Unterkünfte im Plan ohne Lage (weder Adresse noch Punkt)."""
        for liste in (route.get("punkte") or {}).values():
            for p in liste:
                u = route["unterkuenfte"].get(p.get("id"))
                if u is not None and not u.get("punkt") and isinstance(p.get("lage"), list):
                    u["punkt"] = {"wert": p["lage"], "quelle": p.get("quelle"), "notiz": None, "geprueft": p.get("geprueft")}
        if not self.eck["verhalten"].get("mahnung_planung"):
            return
        im_plan = []
        for t in route.get("tage") or []:
            n = t.get("nacht") or {}
            if n.get("unterkunft"):
                im_plan.append(n["unterkunft"])
            elif n.get("wahl"):
                w = next((x for x in route["wahlstellen"] if x["id"] == n["wahl"]), None)
                akt = w and next((o for o in w["optionen"] if o["aktiv"]), None)
                im_plan += (akt or {}).get("unterkuenfte") or []
        for uid in dict.fromkeys(im_plan):
            u = route["unterkuenfte"].get(uid)
            if u and not u.get("adresse") and not u.get("punkt"):
                route.setdefault("mahnungen", []).append({"bezug": uid, "text": texte.t(self.eck["sprache"], "pruefung.bauen.lage_fehlt", uid=uid, name=u.get("name"))})

    def karte_bauen(self, r_cfg, route, etappen):
        """Karte der Reise (Epic #225): handgepflegt aus plan/karte.yaml (reise.json routen.karte), sonst automatisch aus allem
        mit Lage, wenn der Baustein Karte an ist (engine/karte.py). Ein Kartenfehler lässt den Bau nicht scheitern (K12): Die
        Seite erscheint ohne Karte, der Kartenstatus (route["karte_status"], overview, setting_set) nennt den Grund."""
        sprache = self.eck["sprache"]
        # Aufenthalte ohne Tag (K7, #235): an keinem Tag und in keiner Option; ihre Heimat ist der Reiter mit der Karte
        stand, _ = karte_auto.dinge_bezug(route)
        for aid, a in (route.get("aufenthalte") or {}).items():
            # ein Kartenpunkt (Art mit gruppe, ADR-0007 Schritt d) steht auf der Karte, nicht in der Liste „ohne Tag“
            a["ohne_tag"] = aid not in stand and not ((route.get("arten") or {}).get(a.get("art")) or {}).get("gruppe")
        alt = self.fehler
        self.fehler = []
        status = {"gebaut": False, "art": None, "punkte": 0, "ohne_lage": []}
        route["karte"] = None
        try:
            # Punkte der Etappen-Karten (werkzeuge/punkte_holen.py, docs/werkzeuge.md); Namen im Etappentext werden zu Kartenlinks
            p_rel = str(Path(r_cfg.get("karte") or r_cfg["datei"]).parent / "punkte.yaml")
            gpx_wege, wegpunkte = self.strecken_gpx(route)
            if r_cfg.get("karte"):
                status["art"] = "hand"
                route["karte"] = self.karte(r_cfg["karte"], route)
                if route["karte"]:
                    status["punkte"] = len(route["karte"].get("orte") or {}) + len(route["karte"].get("punkte") or [])
            elif "karte" in self.eck["bausteine"]:
                k, st = karte_auto.auto(route, self.kategorien_laden(), gpx_wege)
                status.update(st)
                if k:
                    self.auto_grundkarte(k)
                    k["quelle"] = texte.t(sprache, "seite.karte.aus_dem_plan")
                    route["karte"] = k
            else:
                status["grund"] = "baustein_aus"
            if route.get("karte") and ((self.reise_dir / p_rel).exists() or kartenpunkte_aus_dingen(route)[0]):
                route["punkte"] = self.punkte(p_rel, route, etappen)
            # Benannte Wegpunkte aus GPX-Tracks (K15): nummerierte Punkte, ihre Nennung im Etappentext wird zum Kartenlink
            for sid, liste in wegpunkte.items():
                if route.get("karte") and liste and sid not in (route.get("punkte") or {}):
                    route.setdefault("punkte", {})[sid] = liste
                    if sid in etappen:
                        e = etappen[sid]
                        e["intro"] = punkte_verlinken(e["intro"], sid, liste)
                        for b in e["bloecke"]:
                            b["html"] = punkte_verlinken(b["html"], sid, liste)
        except Exception as e:   # noqa: BLE001 – K12: nie den Bau an der Karte scheitern lassen
            self.fehler.append(texte.satz("pruefung.bauen.karte_unerwartet", e=e))
        meldungen, self.fehler = self.fehler, alt
        if meldungen:
            route["karte"] = None
            route.pop("punkte", None)
            status.update(gebaut=False, grund="fehler", meldungen=[str(m) for m in dict.fromkeys(meldungen)])
            self.hinweise += [texte.satz("pruefung.bauen.karte_fehler", w1=str(m)) for m in dict.fromkeys(meldungen)]
        elif route.get("karte"):
            status["gebaut"] = True
        route["karte_status"] = status

    def strecken_gpx(self, route):
        """GPX-Tracks an Strecken (routen.yaml gpx:, K13): Strecken-ID -> vereinfachte Linie, dazu benannte Wegpunkte (K15)."""
        wege, punkte = {}, {}
        for sid, s in (route.get("strecken") or {}).items():
            rel = s.get("gpx")
            if not rel:
                continue
            datei = self.reise_dir / rel
            try:
                pts = gpx.lesen(datei)
                wp = gpx.wegpunkte(datei)
            except (OSError, gpx.ET.ParseError, ValueError) as e:
                self.fehler.append(texte.satz("pruefung.bauen.gpx_unlesbar", sid=sid, rel=rel, e=e))
                continue
            if len(pts) < 2:
                self.fehler.append(texte.satz("pruefung.bauen.gpx_leer", sid=sid, rel=rel))
                continue
            wege[sid] = [gpx.runden(p) for p in gpx.vereinfachen(pts)]
            punkte[sid] = [{"name": n, "nr": i, "lage": gpx.runden(p), "quelle": f"GPX {Path(rel).name}", "gpx": True}
                           for i, (n, p) in enumerate(wp, 1)]
        return wege, punkte

    def auto_grundkarte(self, k):
        """Offline-Grundkarte der automatischen Karte (#239): medien/karte/grundkarte.pmtiles und Detailkarten detail-<n>.pmtiles,
        geholt beim Veröffentlichen (werkzeuge/grundkarte_auto.py). Fehlt sie, bleibt die Karte schematisch."""
        datei = self.reise_dir / "medien" / "karte" / "grundkarte.pmtiles"
        if not datei.exists():
            return
        self.grundkarte = datei
        k["grundkarte"] = {"url": "grundkarte.pmtiles", "maxzoom": pmtiles_maxzoom(datei)}
        k["namensnennung"] = texte.t(self.eck["sprache"], "seite.karte.osm_namensnennung")
        details = []
        for d in (k.get("grundkarten") or {}).get("details") or []:
            f = self.reise_dir / "medien" / "karte" / f"{d['name']}.pmtiles"
            if f.exists():
                self.grundkarten[f"karte-{d['name']}.pmtiles"] = f
                details.append({"url": f"karte-{d['name']}.pmtiles", "rahmen": d["rahmen"], "maxzoom": pmtiles_maxzoom(f)})
        if details:
            k["details"] = details

    def punkte(self, rel, route, etappen):
        """plan/punkte.yaml prüfen und die Namen im Etappentext mit der Karte verknüpfen."""
        try:
            roh = (yaml.safe_load(self.lesen(rel)) or {}) if (self.reise_dir / rel).exists() else {}
        except yaml.YAMLError as e:
            self.fehler.append(texte.satz("pruefung.bauen.54", rel=rel, e=e))
            return {}
        aus = {}
        stand = roh.get("stand")
        if stand is not None and als_datum(stand) is None:
            self.fehler.append(texte.satz("pruefung.bauen.55", rel=rel))
            stand = None
        for sid, liste in (roh.get("strecken") or {}).items():
            if sid not in route["strecken"] and sid not in etappen:
                self.fehler.append(texte.satz("pruefung.bauen.56", rel=rel, sid=sid))
                continue
            for i, p in enumerate(liste or []):
                wo = f"{rel}: {sid} Punkt {i + 1}"
                lage = p.get("lage")
                self.kategorie_pruefen(wo, p, "punkt")
                if not (isinstance(lage, list) and len(lage) == 2 and all(isinstance(x, (int, float)) for x in lage)):
                    self.fehler.append(texte.satz("pruefung.bauen.57", wo=wo))
                if not p.get("quelle"):
                    self.fehler.append(texte.satz("pruefung.bauen.58", wo=wo))
                if p.get("id") and p["id"] not in self.ids and p["id"] not in route.get("unterkuenfte", {}):
                    self.fehler.append(texte.satz("pruefung.bauen.59", wo=wo, w1=p['id']))
                p["geprueft"] = punkt_geprueft(p, stand, wo, self.fehler)
                if p["geprueft"] is None:
                    del p["geprueft"]
            aus[sid] = liste or []
        # Kartenpunkte als Dinge (ADR-0007, Schritt d): Aufenthalte mit an: <Strecke>, deren Art eine gruppe hat
        for sid, liste in kartenpunkte_aus_dingen(route)[0].items():
            if sid not in route["strecken"] and sid not in etappen:
                continue
            aus[sid] = [*(aus.get(sid) or []), *liste]
        for sid in aus:
            if sid in etappen:
                e = etappen[sid]
                e["intro"] = punkte_verlinken(e["intro"], sid, aus[sid])
                for b in e["bloecke"]:
                    b["html"] = punkte_verlinken(b["html"], sid, aus[sid])
        return aus

    def karte(self, rel, route):
        """Schematische Karte (Küste, Orte, Wege) aus plan/karte.yaml; prüft Verweise auf Orte und Strecken."""
        try:
            k = yaml.safe_load(self.lesen(rel)) or {}
        except yaml.YAMLError as e:
            self.fehler.append(texte.satz("pruefung.bauen.60", rel=rel, e=e))
            return None
        def punkt(p, wo):
            ok = isinstance(p, list) and len(p) == 2 and all(isinstance(x, (int, float)) for x in p)
            if not ok:
                self.fehler.append(texte.satz("pruefung.bauen.61", rel=rel, wo=wo))
        for oid, o in (k.get("orte") or {}).items():
            if oid not in route["orte"]:
                self.fehler.append(texte.satz("pruefung.bauen.62", rel=rel, oid=oid))
            punkt(o.get("lage"), oid)
        for art in ("wege", "unmarkiert"):
            for sid, weg in (k.get(art) or {}).items():
                if sid not in route["strecken"] and sid not in self.ids:
                    self.fehler.append(texte.satz("pruefung.bauen.63", rel=rel, art=art, sid=sid))
                for p in weg:
                    punkt(p, sid)
        for sid in k.get("ausgelassen") or []:
            if sid not in self.ids:
                self.fehler.append(texte.satz("pruefung.bauen.64", rel=rel, sid=sid))
        if k.get("linien") not in (None, "alle"):
            self.fehler.append(texte.satz("pruefung.bauen.65", rel=rel))
        r = k.get("rahmen") or {}
        if not all(isinstance(r.get(x), (int, float)) for x in ("nord", "sued", "west", "ost")):
            self.fehler.append(texte.satz("pruefung.bauen.66", rel=rel))
        # GPX-Tracks ersetzen die schematischen Wege (25.10.2026); ein Track an der Strecke (routen.yaml gpx:, K13) zählt mit
        for sid, st in route["strecken"].items():
            if st.get("gpx") and sid not in (k.get("gpx") or {}):
                k.setdefault("gpx", {})[sid] = st["gpx"]
        for sid in k.get("gpx") or {}:
            if sid not in route["strecken"] and sid not in self.ids:
                self.fehler.append(texte.satz("pruefung.bauen.67", rel=rel, sid=sid))
        if k.get("gpx"):
            self.fehler += [f"{rel}: {m}" for m in gpx.einbauen(k, route["strecken"], lambda d: gpx.lesen(self.reise_dir / d))]
        # Offline-Grundkarte (OpenStreetMap als PMTiles, werkzeuge/karte-holen.sh); fehlt sie, bleibt die Karte schematisch
        g = k.pop("grundkarte", None)
        if g:
            datei = self.reise_dir / g["datei"]
            if datei.exists():
                self.grundkarte = datei
                k["grundkarte"] = {"url": "grundkarte.pmtiles"}
                k["namensnennung"] = " · ".join(x for x in (k.get("namensnennung"), g.get("namensnennung")) if x)
            else:
                k["namensnennung"] = " · ".join(x for x in (k.get("namensnennung"), texte.t(self.eck["sprache"], "seite.karte.kueste")) if x)
                self.hinweise.append(texte.satz("pruefung.bauen.68", w1=g['datei']))
        return k

    def orte_wissen(self, rel, abschnitte):
        """Je Ort die passenden Abschnitte der Recherche: Ort bekommt „wissen“ (Links mit Notiz),
        der Abschnitt oder Block bekommt „orte“. Ziel ist eine Abschnitts- oder Block-ID."""
        try:
            roh = yaml.safe_load(self.lesen(rel)) or {}
        except yaml.YAMLError as e:
            self.fehler.append(texte.satz("pruefung.bauen.69", rel=rel, e=e))
            return
        orte = {a["id"]: a for a in abschnitte if a["typ"] == "ort"}
        ziele = {}
        for a in abschnitte:
            if a["typ"] != "ort":
                ziele[a["id"]] = (a, a)
                ziele.update({b["id"]: (b, a) for b in a["bloecke"]})
        for oid, liste in roh.items():
            if oid not in orte:
                self.fehler.append(texte.satz("pruefung.bauen.70", rel=rel, oid=oid))
                continue
            for e in liste or []:
                e = {"ziel": e} if isinstance(e, str) else e
                if e.get("ziel") not in ziele and re.match(r"E-\d+[A-Za-z]?", str(e.get("ziel"))) \
                        and re.match(r"E-\d+[A-Za-z]?", str(e.get("ziel"))).group(0) in set(getattr(self, "archiv_etappen", [])):
                    continue   # der Abschnitt ist Archiv-Text (Strecke nicht im Plan, #357)
                if e.get("ziel") not in ziele:
                    self.fehler.append(texte.satz("pruefung.bauen.71", rel=rel, oid=oid, w1=e.get('ziel')))
                    continue
                x, a = ziele[e["ziel"]]
                orte[oid].setdefault("wissen", []).append(
                    {"id": e["ziel"], "titel": x["titel"], "in": a["titel"] if x is not a else "", "notiz": e.get("notiz", "")})
                if oid not in x.setdefault("orte", []):
                    x["orte"].append(oid)

    def wissen(self, eintrag, titel, body, rel, wo):
        sid, typ = eintrag
        self.id_anlegen(sid, wo)
        if sid == self.cfg.get("eckdaten"):
            # Eckdaten aus reise.yaml vor dem Text, den eine Person dazuschreibt (#217): Heimat der Daten bleibt reise.yaml
            body = eckdaten_text(self.eck) + "\n\n" + body.lstrip("\n")
        intro, bl = self.bloecke(sid, body, self.reise_dir / rel, wo)
        return {"id": sid, "typ": typ, "titel": titel, "intro": intro, "bloecke": bl}

    def lesetext_pruefen(self, etappen, route):
        """Stichworte im Lesetext (Ebene „Der Weg“) gegen die Gliederung der Art der Strecke (arten.yaml lesetext,
        docs/ontologie.md). Ein Absatz, der mit einem fetten Stichwort beginnt, gehört zu einer Rubrik; ein unbekanntes
        Stichwort ist ein Hinweis, kein Fehler. Ohne Gliederung der Art wird nichts geprüft."""
        for eid, e in etappen.items():
            s = (route.get("strecken") or {}).get(eid) or {}
            art = s.get("art_schluessel")
            rubriken = ((route.get("arten") or {}).get(art) or {}).get("lesetext")
            if not rubriken:
                continue
            namen = {r["name"].casefold() for r in rubriken}
            for b in e["bloecke"]:
                if b.get("ebene") != "weg":
                    continue
                for wort in STICHWORT.findall(b["html"]):
                    if wort.strip().rstrip(".:").strip().casefold() not in namen:
                        self.hinweise.append(texte.satz("pruefung.bauen.72", eid=eid, w1=wort.strip().rstrip('.:'), art=art, w2=', '.join(r['name'] for r in rubriken)))

    def zeit_anzeigen(self, route):
        """Anzeigefeld zeit_rest an Unterkunft und Aufenthalt (#619): der freie Zeittext ohne die Uhrzeit, die das
        Zeitfenster (beginn/ende) schon zeigt; zeit selbst bleibt wie gespeichert. Die Vorlage liest zeit_rest ?? zeit."""
        einheit = uhr_einheit(self.eck["sprache"])
        for gruppe in ("unterkuenfte", "aufenthalte"):
            for d in (route.get(gruppe) or {}).values():
                if d.get("zeit"):
                    d["zeit_rest"] = zeit_ohne_uhr(d["zeit"], d.get("beginn"), d.get("ende"), einheit)

    def dinge_lesetext(self, route, r_rel):
        """Lesetext an Unterkunft und Aufenthalt (Feld lesetext in routen.yaml, #334) als HTML; ein fettes Stichwort, das keine
        Rubrik der Art ist, ist ein Hinweis (wie bei Strecke und Ort). Ohne Gliederung der Art frei. Die Herkunft steht nicht im
        Text, sondern daneben in lesetext_herkunft {quelle, geschrieben, wer}: Die Seite nennt sie klein in den Einzelheiten,
        der Konnektor bei zeige (#607, Product Owner 17.11.2026)."""
        arten = route.get("arten") or {}
        for gruppe in ("unterkuenfte", "aufenthalte"):
            for did, d in (route.get(gruppe) or {}).items():
                lt = d.get("lesetext")
                if not isinstance(lt, dict):
                    continue
                d["lesetext_herkunft"] = {"quelle": lt["quelle"], "geschrieben": str(lt.get("geschrieben") or "") or None,
                                          "wer": lt.get("wer")}
                d["lesetext"] = self.html(lt["text"], self.reise_dir / r_rel)
                rubriken = (arten.get(d.get("art")) or {}).get("lesetext")
                if not rubriken:
                    continue
                namen = {r["name"].casefold() for r in rubriken}
                for wort in STICHWORT.findall(d["lesetext"]):
                    if wort.strip().rstrip(".:").strip().casefold() not in namen:
                        self.hinweise.append(texte.satz("pruefung.bauen.72", eid=did, w1=wort.strip().rstrip('.:'), art=d.get("art"), w2=', '.join(r['name'] for r in rubriken)))

    def orte_lesetext_pruefen(self, abschnitte, route):
        """Wie lesetext_pruefen, für den Text oben auf der Ortsseite (Einleitung unter „## O-…“) gegen die Gliederung der Art
        des Orts (ADR-0008, #334). Ein unbekanntes Stichwort ist ein Hinweis; ohne Art oder Gliederung wird nichts geprüft."""
        orte, arten = route.get("orte") or {}, route.get("arten") or {}
        for a in abschnitte:
            if a.get("typ") != "ort":
                continue
            art = (orte.get(a["id"]) or {}).get("art")
            rubriken = (arten.get(art) or {}).get("lesetext")
            if not rubriken:
                continue
            namen = {r["name"].casefold() for r in rubriken}
            for wort in STICHWORT.findall(a.get("intro") or ""):
                if wort.strip().rstrip(".:").strip().casefold() not in namen:
                    self.hinweise.append(texte.satz("pruefung.bauen.72", eid=a["id"], w1=wort.strip().rstrip('.:'), art=art, w2=', '.join(r['name'] for r in rubriken)))

    def ebene(self, titel):
        """Ebene eines Etappen-Abschnitts auf der Tagesseite: zuerst die Titelanfänge der Reise, dann die Vorgabe."""
        t = titel.strip().lower()
        for quelle in (self.cfg.get("etappen_ebenen") or {}, ebenen_vorgabe()):
            for ebene, anfaenge in quelle.items():
                if any(t.startswith(a.lower()) for a in anfaenge):
                    return ebene
        return "hintergrund"

    def ebenen_pruefen(self):
        e = self.cfg.get("etappen_ebenen")
        if e is None:
            return
        if not isinstance(e, dict) or any(not isinstance(v, list) or not all(isinstance(x, str) and x.strip() for x in v)
                                          for v in e.values()):
            self.fehler.append(texte.satz("pruefung.bauen.73"))
            return
        for k in e:
            if k not in EBENEN:
                self.fehler.append(texte.satz("pruefung.bauen.74", k=k, w1=', '.join(EBENEN)))

    def tabellen_abschnitt(self, sid, typ, art, titel, body, rel, wo):
        self.id_anlegen(sid, wo)
        t = tabelle_lesen(body, wo, self.fehler)
        if not t:
            self.fehler.append(texte.satz("pruefung.bauen.75", wo=wo, titel=titel))
            return {"id": sid, "typ": typ, "titel": titel, "intro": "", "bloecke": []}
        davor, kopf, rows, danach = t
        quelle = self.reise_dir / rel
        zeilen = []
        for i, werte in enumerate(rows, 1):
            if art == "tage":
                ziffern = re.sub(r"\D", "", werte[0])
                if not ziffern:
                    self.fehler.append(texte.satz("pruefung.bauen.76", wo=wo, w1=werte[0]))
                    continue
                zid = "T-" + ziffern.zfill(2)
            else:
                zid = "U-" + str(i).zfill(2)
            self.id_anlegen(zid, wo)
            zeilen.append({"id": zid, "zellen": werte})
        return {"id": sid, "typ": typ, "titel": titel,
                "intro": self.html(davor, quelle) if davor.strip() else "",
                "nach": self.html(danach, quelle) if danach.strip() else "",
                "tabelle": {"art": art, "spalten": kopf, "zeilen": zeilen}, "bloecke": []}

    def fragen(self, rel):
        t = tabelle_lesen(self.lesen(rel), rel, self.fehler)
        if not t:
            self.fehler.append(texte.satz("pruefung.bauen.77", rel=rel))
            return {"spalten": [], "zeilen": []}
        _, kopf, rows, _ = t
        zeilen = []
        for werte in rows:
            if not re.match(r"^F-\d+$", werte[0]):
                self.fehler.append(texte.satz("pruefung.bauen.78", rel=rel, w1=werte[0]))
                continue
            self.id_anlegen(werte[0], rel)
            sp = next((i for i, k in enumerate(kopf) if k.lower() == "status"), None)
            zeilen.append({"id": werte[0], "zellen": werte, "status": werte[sp] if sp is not None else ""})
        return {"spalten": kopf, "zeilen": zeilen}

    # ---------- Ausgabe ----------
    def bilder_schreiben(self):
        maxbreite = int(self.cfg.get("bilder_max_breite", 1600))
        for quelle, rel in self.bilder.items():
            ziel = self.ziel_dir / rel
            ziel.parent.mkdir(parents=True, exist_ok=True)
            if ziel.exists() and ziel.stat().st_mtime >= quelle.stat().st_mtime:
                continue
            if quelle in self.fassungen:   # beim Anlegen schon verkleinert (WebP): nur kopieren
                shutil.copyfile(quelle, ziel)
                continue
            with Image.open(quelle) as im:
                im = ImageOps.exif_transpose(im)
                if im.width > maxbreite:
                    im = im.resize((maxbreite, round(im.height * maxbreite / im.width)), Image.LANCZOS)
                if ziel.suffix.lower() in (".jpg", ".jpeg"):
                    im.convert("RGB").save(ziel, "JPEG", quality=80, optimize=True)
                else:
                    im.save(ziel)

    def schreiben(self, daten):
        daten = warnungen_in_reisesprache(daten)
        # Reise-Stand (#223): Nummer und letzte Änderungen aus der Geschichte der Reise; nur beim Schreiben, nicht im Probebau
        daten = {**daten, "reise_stand": reisestand.fuer_seite(self.reise_dir, daten), "neuerungen": neuerungen.fuer_seite()}
        vorlage = (Path(__file__).parent / "vorlage.html").read_text(encoding="utf-8")
        vorlage = vorlage.replace("<!--__SYMBOLE__-->", symbole(), 1)
        vorlage = vorlage.replace('data-release="__RELEASE__"', f'data-release="{release_attribut()}"', 1)
        if self.umzug:   # Seite ist umgezogen: gleicher Pfad auf der neuen Adresse (alte Browser-Speicher räumt sw.js auf)
            vorlage = vorlage.replace("<head>", "<head>\n<script>if (location.origin !== " + js_einbetten(json.dumps(self.umzug)) + ") location.replace(" +
                                      js_einbetten(json.dumps(self.umzug)) + " + location.pathname + location.search + location.hash)</script>", 1)
        vorlage = vorlage.replace("<!--__GRUNDKARTE__-->", "".join(
            f'<script src="{n}"></script>' for n in VENDOR_GRUNDKARTE.values()) if self.grundkarte or self.grundkarten else "", 1)
        if any(vorlage.count(p) != 1 for p in ("/*__DATEN__*/null", "/*__TEXTE__*/null", "/*__STARTFEHLER__*/null", "/*__GERAETELOG__*/")):
            raise BauFehler(["vorlage.html must contain the placeholders /*__DATEN__*/null, /*__TEXTE__*/null, "
                             "/*__STARTFEHLER__*/null and /*__GERAETELOG__*/ exactly once."])
        # Geräteprotokoll (#784, engine/app/geraetelog.js): technische Ereignisse ohne Inhalte; steht in der Seite, damit es auch
        # ohne weiteren Abruf mitläuft und die Prüfsumme der Skripte (skripte_festlegen) es mit umfasst
        vorlage = vorlage.replace("/*__GERAETELOG__*/", 'window.FRIEDA_ANSICHT = "reise";\n' + (Path(__file__).resolve().parent / "app" / "geraetelog.js").read_text(encoding="utf-8"), 1)   # kein „<!--“, „</script“ darin (Test)
        vorlage = re.sub(r'<html lang="[^"]*">', lambda _: f'<html lang="{daten["reise"]["sprache"]}" dir="{texte.sprache(daten["reise"]["sprache"]).RICHTUNG}">', vorlage, count=1)
        katalog = js_einbetten(json.dumps(texte_fuer_seite(), ensure_ascii=False, separators=(",", ":")))
        vorlage = vorlage.replace("/*__TEXTE__*/null", katalog, 1)
        startfehler = js_einbetten(json.dumps(startfehler_fuer_seite(), ensure_ascii=False, separators=(",", ":")))
        vorlage = vorlage.replace("/*__STARTFEHLER__*/null", startfehler, 1)
        js = json.dumps(daten, ensure_ascii=False, separators=(",", ":"))
        js = js_einbetten(js)
        self.ziel_dir.mkdir(parents=True, exist_ok=True)
        (self.ziel_dir / "index.html").write_text(skripte_festlegen(vorlage.replace("/*__DATEN__*/null", js)), encoding="utf-8")
        (self.ziel_dir / "daten.json").write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
        self.bilder_schreiben()
        self.pwa_schreiben()

    def pwa_schreiben(self):
        """Manifest, Icons und Service Worker. Die Version ist der Hash aller vorab gespeicherten
        Dateien: gleicher Inhalt -> gleiche sw.js -> kein Update-Hinweis auf dem Telefon."""
        c, ziel = self.eck, self.ziel_dir
        kurz = c.get("kurz") or c["titel"].split(" – ")[0]
        motiv = symbol_motiv(self.reise_dir)  # eigenes App-Symbol der Reise (SVG oder PNG), sonst Kurzname
        manifest = {
            "name": c["titel"], "short_name": kurz, "lang": c["sprache"], "dir": texte.sprache(c["sprache"]).RICHTUNG,
            "start_url": "./", "scope": "./", "display": "standalone",
            "background_color": PWA_HINTERGRUND, "theme_color": PWA_FARBE,
            "icons": [{"src": f"icon-{g}.png", "sizes": f"{g}x{g}", "type": "image/png", "purpose": "any"} for g in (192, 512)]
                     + [{"src": f"icon-maskable-{g}.png", "sizes": f"{g}x{g}", "type": "image/png", "purpose": "maskable"}
                        for g in (192, 512)],
        }
        if self.pfad:
            # id = bisherige Startadresse: Ohne id gilt sie als Kennung, eine schon installierte App bleibt dieselbe App
            manifest = {"id": "/" + self.pfad.strip("/") + "/", **manifest}
        (ziel / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        # Fremdbibliotheken aus engine/vendor (lokal statt CDN: offline und keine Anfragen vom geheimen Pfad)
        mit_karte = bool(self.grundkarte or self.grundkarten)
        mit_bildern = any(r.startswith(bildliste.ORDNER + "/") for r in self.bilder.values())
        vendor = {**VENDOR, **(VENDOR_GRUNDKARTE if mit_karte else {}), **(VENDOR_GALERIE if mit_bildern else {})}
        for quelle, name in vendor.items():
            shutil.copyfile(Path(__file__).parent / "vendor" / quelle, ziel / name)
        for name in [*VENDOR_GRUNDKARTE.values(), *VENDOR_GALERIE.values()]:
            if name not in vendor.values() and (ziel / name).exists():
                (ziel / name).unlink()
        for g in ICON_GROESSEN:
            (icon_aus_motiv(motiv, g) if motiv else icon_zeichnen(kurz, g)).save(ziel / f"icon-{g}.png", optimize=True)
        for g in (192, 512):
            icon_maskierbar(Image.open(ziel / f"icon-{g}.png")).save(ziel / f"icon-maskable-{g}.png", optimize=True)
        symbol_quelle_schreiben(motiv, ziel)
        # Bilder, die keine Quelle mehr haben, nicht ausliefern und nicht vorab laden
        # Offline-Grundkarte: wird wie die Bilder bei der Installation vorab gespeichert
        karte = ziel / "grundkarte.pmtiles"
        if self.grundkarte:
            if not karte.exists() or karte.stat().st_size != self.grundkarte.stat().st_size \
                    or karte.stat().st_mtime < self.grundkarte.stat().st_mtime:
                shutil.copyfile(self.grundkarte, karte)
        elif karte.exists():
            karte.unlink()
        # Regionale Grundkarten der Recherche-Karten (karte-<name>.pmtiles), ebenso vorab gespeichert
        for name, quelle in self.grundkarten.items():
            k = ziel / name
            if not k.exists() or k.stat().st_size != quelle.stat().st_size or k.stat().st_mtime < quelle.stat().st_mtime:
                shutil.copyfile(quelle, k)
        for k in ziel.glob("karte-*.pmtiles"):
            if k.name not in self.grundkarten:
                k.unlink()
        gewollt = {ziel / rel for rel in self.bilder.values()}
        if (ziel / "medien").exists():
            for f in (ziel / "medien").rglob("*"):
                if f.is_file() and f not in gewollt:
                    f.unlink()
        # Vorab: alle Bilder außer den großen Fassungen ohne Titel- oder Kopfbild (V20, die lädt der Worker beim Ansehen)
        vorab = sorted(set(self.bilder.values()) - (self.spaeter - self.im_text))
        self.bilder_offline_pruefen(vorab)
        dateien = ["", "index.html", "manifest.json", *vendor.values(), *(f"icon-{g}.png" for g in ICON_GROESSEN),
                   *(f"icon-maskable-{g}.png" for g in (192, 512)),
                   *vorab, *(["grundkarte.pmtiles"] if self.grundkarte else []), *sorted(self.grundkarten)]
        # Je Datei ein Inhalts-Hash: Eine neue Version übernimmt unveränderte Dateien (vor allem die großen
        # Grundkarten) aus dem bisherigen Speicher, statt sie neu zu laden (Issue #64).
        stand = {f: datei_hash(ziel / f) for f in dateien[1:]}
        stand[""] = stand["index.html"]
        h = hashlib.sha256()
        for f in dateien[1:]:
            h.update(f.encode() + b"\0" + stand[f].encode())
        sw = (Path(__file__).parent / "sw.vorlage.js").read_text(encoding="utf-8")
        sw = sw.replace("__VERSION__", h.hexdigest()[:12]).replace("__DATEIEN__", json.dumps(dateien, ensure_ascii=False)) \
               .replace("__STAND__", json.dumps(stand, ensure_ascii=False)) \
               .replace("__BILDER__", json.dumps(sorted(f for f in self.bilder.values() if f.startswith("medien/bilder/")), ensure_ascii=False)) \
               .replace("__UMZUG__", json.dumps(self.umzug)) \
               .replace("__ERSATZ__", json.dumps(ersatz_fuer_worker(self.eck["sprache"]), ensure_ascii=False)) \
               .replace("__NEUERUNGEN__", json.dumps(neuerungen.fuer_seite(), ensure_ascii=False)) \
               .replace("__RELEASE__", json.dumps({k: r[k] for k in ("nummer", "kennung")} if (r := software_release())["kennung"] else {}))
        (ziel / "sw.js").write_text(sw, encoding="utf-8")


VENDOR = {"pico-2.1.1.conditional.jade.min.css": "pico-2.1.1.min.css",   # Pico CSS (MIT), Issue #25
          "leaflet-1.9.4.js": "leaflet-1.9.4.js", "leaflet-1.9.4.css": "leaflet-1.9.4.css",   # Leaflet (BSD-2), Issue #27
          "markdown-it-14.1.0.min.js": "markdown-it-14.1.0.min.js",   # markdown-it (MIT): Baustein Langtext, #594
          # Schrift Source Sans 3 (OFL, @fontsource-variable 5.3.1) für Titel und Text, Gesicht „Freundlich“ (#52)
          **{f"fonts/source-sans-3-{z}-wght-normal.woff2": f"source-sans-3-{z}-wght-normal.woff2" for z in ("latin", "latin-ext")}}
# Offline-Grundkarte: protomaps-leaflet zeichnet die PMTiles-Vektorkarte in Leaflet (BSD-3), nur wenn eine Grundkarte da ist
VENDOR_GRUNDKARTE = {"protomaps-leaflet-5.1.0.js": "protomaps-leaflet-5.1.0.js"}
# Großansicht der Bilder: PhotoSwipe 5 (MIT), ES-Modul und Stile; nur in Reisen mit Bildern, die Seite lädt beides erst beim
# ersten Öffnen eines Bildes (#676). Die Namen stehen auch in vorlage.html (GALERIE_JS, GALERIE_CSS).
VENDOR_GALERIE = {"photoswipe-5.4.4.esm.min.js": "photoswipe-5.4.4.esm.min.js", "photoswipe-5.4.4.css": "photoswipe-5.4.4.css"}
# Symbole: Lucide (ISC, lucide.dev), lokal in engine/vendor; beim Bauen als <symbol> in die Seite (Issue #25)
LUCIDE = "lucide-1.55.0"
# Kategorien der Kartenpunkte (docs/ontologie.md „Kartenpunkte“, ADR-0001, Issue O-7): Welche es gibt, sagt allein die Reise in
def software_release(ordner=Path(__file__).resolve().parent):
    """Release der Software, aus der die Seite gebaut wird: {nummer, kennung, commit, github}.
    nummer ist die Zahl der Commits bis zu diesem Stand. main wächst nur (vorspulen, CLAUDE.md), deshalb steigt sie mit
    jedem Stand, ist eindeutig und für main dieselbe Zahl, die GitHub auf der Startseite des Repos bei „Commits“ zeigt.
    kennung ist der kurze Commit-Hash (eindeutig auch außerhalb von main), commit der volle. github ist „besitzer/repo“
    aus der Adresse von origin, wenn die Software auf GitHub liegt (für Link und Vergleich im Fuß der Seite).
    In einem flachen Klon ist die Zahl falsch und fehlt deshalb; ohne Git fehlt alles."""
    def git(*args):
        try:
            r = subprocess.run(["git", "-C", str(ordner), *args], capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            return None
        return r.stdout.strip() if r.returncode == 0 else None
    commit = git("rev-parse", "HEAD")
    if not commit:
        return {"nummer": None, "kennung": None, "commit": None, "github": None}
    nummer = git("rev-list", "--count", "HEAD") if git("rev-parse", "--is-shallow-repository") == "false" else None
    m = re.search(r"github\.com[:/]([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$", git("config", "--get", "remote.origin.url") or "")
    return {"nummer": int(nummer) if nummer and nummer.isdigit() else None, "kennung": commit[:7], "commit": commit,
            "github": f"{m.group(1)}/{m.group(2)}" if m else None}


def release_attribut():
    """Wert für data-release im Fuß jeder Seite: das Release als JSON (Nummer, Kennung, Commit, GitHub). Die Seite schreibt
    daraus „Frieda Release 412 · 9b4a397“ in ihrer Sprache und vergleicht auf Tippen mit main; leer, wenn unbekannt."""
    r = software_release()
    return htmlmod.escape(json.dumps(r if r["kennung"] else {}, separators=(",", ":")), quote=True)


# plan/kategorien.yaml. Die Software prüft nur die Form: Gruppe, Name, Farbe (Palette der Seite oder #rrggbb), Symbol (aus SYMBOLE).
def kategorien_aus_arten(route):
    """Kartenkategorien aus den Arten mit gruppe (ADR-0007, Schritt d) in der Form der alten plan/kategorien.yaml:
    {Art: {gruppe, name, einzahl, farbe, symbol, nummeriert, arten (die sorten der Art)}}."""
    return {a: {"gruppe": d["gruppe"], "name": d.get("name") or a, "einzahl": d.get("einzahl"), "farbe": d.get("farbe"),
                "symbol": d.get("symbol"), "nummeriert": bool(d.get("nummeriert")),
                "arten": {w: (x if isinstance(x, dict) else {"name": x}) for w, x in (d.get("sorten") or {}).items()}}
            for a, d in (route.get("arten") or {}).items() if d.get("gruppe")}


KATEGORIE_GRUPPEN = ("punkt", "wissen")       # punkt: Etappen-Karte (plan/punkte.yaml), wissen: Karte im Wissensabschnitt
KATEGORIE_FELDER = {"gruppe", "name", "einzahl", "farbe", "symbol", "nummeriert", "arten"}
KATEGORIE_ART_FELDER = {"name", "symbol", "hinweis", "umriss"}
KATEGORIE_FARBEN = FARBEN + ("kontrast",)   # kontrast: Schrift- auf Hintergrundfarbe der Seite (hell wie dunkel lesbar)
KATEGORIE_MUSTER = r"[a-z][a-z0-9_]*"


def datei_hash(pfad):
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for stueck in iter(lambda: f.read(1 << 20), b""):
            h.update(stueck)
    return h.hexdigest()[:16]


def pmtiles_maxzoom(datei):
    """Höchste Zoomstufe aus dem Kopf einer PMTiles-Datei (Version 3, Byte 101); darüber vergrößert die Karte."""
    with open(datei, "rb") as f:
        kopf = f.read(127)
    return kopf[101] if kopf[:7] == b"PMTiles" and len(kopf) == 127 else 14


def punkte_verlinken(html, sid, punkte):
    """Erste Nennung je Block eines Punktnamens wird zum Kartenlink <a class="kp" data-p="E-04:5">.
    Längere Namen zuerst, nur ganze Wörter, nie innerhalb eines Links oder Tags."""
    namen = sorted({(n, i) for i, p in enumerate(punkte) for n in [p.get("name"), *(p.get("auch") or [])]
                    if n and len(n) >= 4}, key=lambda x: (-len(x[0]), x[0], x[1]))  # fest: gleiche Version bei gleichem Inhalt
    if not namen or not html:
        return html
    muster = [(re.compile(rf"(?<!\w){re.escape(n)}(?!\w)", re.I), i) for n, i in namen]
    teile, in_a, erledigt = re.split(r"(<[^>]+>)", html), 0, set()
    for k, t in enumerate(teile):
        if t.startswith("<"):
            in_a += 1 if re.match(r"<a[\s>]", t) else -1 if t.startswith("</a") else 0
            continue
        if in_a or not t.strip():
            continue
        belegt, treffer = [], []
        for m_re, i in muster:
            if i in erledigt:
                continue
            m = m_re.search(t)
            while m and any(m.start() < e and s < m.end() for s, e in belegt):
                m = m_re.search(t, m.end())
            if m:
                belegt.append((m.start(), m.end()))
                treffer.append((m.start(), m.end(), i))
                erledigt.add(i)
        for s, e, i in sorted(treffer, reverse=True):
            t = f'{t[:s]}<a class="kp" href="#{sid}" data-p="{sid}:{i}">{t[s:e]}</a>{t[e:]}'
        teile[k] = t
    return "".join(teile)


SYMBOLE = {"plan": "calendar-days", "varianten": "split", "etappen": "footprints", "wissen": "book-open",
           "praxis": "backpack", "quellen": "library", "suche": "search", "rueckmeldungen": "message-circle", "zu": "x",
           "aufgaben": "list-checks", "karte": "map", "zu-tun": "list-checks", "wuensche": "sparkles",
           "packliste": "backpack", "heute": "calendar-days",   # „Heute“ in der Leiste, nur unterwegs (#433)
           # Kategorien der Etappen-Karten
           "einkehr": "utensils", "wasser": "droplet", "bus": "bus", "unterkunft": "bed-double", "apotheke": "pill",
           "taxi": "car-taxi-front",
           # Symbole, die eine Art der Reise tragen darf (routen.SYMBOLE_ARTEN, docs/ontologie.md „Darstellung“; Paket O-5)
           "zelt": "tent", "ticket": "ticket", "museum": "landmark", "wandern": "footprints", "bahn": "train-front", "schiff": "ship",
           "flug": "plane", "auto": "car", "rad": "bike",
           # Kennzahlen und Orte (Gesicht „Freundlich“, #52)
           "gehzeit": "clock", "aufstieg": "trending-up", "abstieg": "trending-down", "strecke": "route", "ort": "map-pin",
           # Nummer zum Kopieren (#475)
           "kopieren": "copy", "kopiert": "check"}


def symbole():
    """Unsichtbares SVG mit einem <symbol id="i-…"> je Eintrag in SYMBOLE; Lizenzhinweis bleibt erhalten."""
    teile = [f"<!-- Symbole: Lucide 1.55.0, ISC-Lizenz, https://lucide.dev (engine/vendor/{LUCIDE}/LICENSE) -->",
             '<svg xmlns="http://www.w3.org/2000/svg" style="display:none">']
    for name, datei in SYMBOLE.items():
        svg = (Path(__file__).parent / "vendor" / LUCIDE / f"{datei}.svg").read_text(encoding="utf-8")
        inhalt = re.search(r"<svg[^>]*>(.*)</svg>", svg, re.S).group(1)
        teile.append(f'<symbol id="i-{name}" viewBox="0 0 24 24">{" ".join(inhalt.split())}</symbol>')
    return "".join(teile) + "</svg>"


PWA_FARBE = "#1f7a57"       # = --acc der Vorlage
PWA_HINTERGRUND = "#f8f8f5"  # = --bg der Vorlage


ICON_GROESSEN = (32, 180, 192, 512)  # Browser-Tab, iPhone-Homebildschirm, Android/Manifest


SYMBOL_DATEIEN = ("icon.svg", "icon.png")   # eigenes App-Symbol in reisen/<reise>/medien/; es gibt höchstens eines (Schreibweg)
SYMBOL_QUELLEN = ("symbol.svg", "symbol.png")   # die Quelle in der Seite, für den Konnektor (icon_set ohne Bild liest sie)
SYMBOL_MAX = 40 * 1024        # Bytes; mit Base64 bleibt die Anfrage unter den 64 KB von Konnektor, Schreibweg und nginx
SYMBOL_PNG_MIN = 512          # Kantenlänge eines PNG in Pixeln (größtes App-Symbol)
# Was ein SVG-Symbol nicht enthalten darf: es liegt als Datei unter der Adresse der Seite (symbol.svg)
SVG_VERBOTEN = {"script", "foreignobject", "iframe", "object", "embed", "audio", "video", "handler", "listener", "a"}


def symbol_motiv(reise_dir):
    """Eigenes App-Symbol der Reise (medien/icon.svg vor medien/icon.png) -> Pfad oder None."""
    return next((p for n in SYMBOL_DATEIEN if (p := Path(reise_dir) / "medien" / n).is_file()), None)


def fremde_url(text):
    """Verweist ein Wert mit url(…) auf etwas anderes als ein Element im selben SVG (url(#verlauf))?"""
    return any(not u.strip().strip("'\"").startswith("#") for u in re.findall(r"url\(([^)]*)\)", text, re.I))


def svg_pruefen(text):
    """Ein SVG-Symbol prüfen, bevor es in die Reise kommt oder als Datei unter der Adresse der Seite liegt.
    -> None, wenn es taugt, sonst Schlüssel der Meldung (schreiben.symbol.svg_*): kein Skript, keine Ereignisattribute, nichts
    Eingebettetes, keine Verweise nach außen, keine DTD; quadratisch (viewBox oder width/height)."""
    import defusedxml.ElementTree as DET
    from defusedxml import DefusedXmlException
    from xml.etree.ElementTree import ParseError
    if re.search(r"<!DOCTYPE|<!ENTITY", text, re.I):
        return "schreiben.symbol.svg_dtd"
    try:
        wurzel = DET.fromstring(text)
    except (ParseError, DefusedXmlException, ValueError):
        return "schreiben.symbol.svg_kaputt"

    def lokal(name):
        return name.rsplit("}", 1)[-1].lower()
    if lokal(wurzel.tag) != "svg":
        return "schreiben.symbol.svg_kaputt"
    for el in wurzel.iter():
        if not isinstance(el.tag, str):
            continue
        if lokal(el.tag) in SVG_VERBOTEN:
            return "schreiben.symbol.svg_aktiv"
        for k, v in el.attrib.items():
            k = lokal(k)
            if k.startswith("on"):
                return "schreiben.symbol.svg_aktiv"
            v = v.strip().lower()
            if "javascript:" in v.replace(" ", ""):
                return "schreiben.symbol.svg_aktiv"
            if k == "href" and not v.startswith(("#", "data:image/png", "data:image/jpeg")):
                return "schreiben.symbol.svg_fremd"
            if fremde_url(v):
                return "schreiben.symbol.svg_fremd"
        if lokal(el.tag) == "style" and ("@import" in (el.text or "").lower() or fremde_url(el.text or "")):
            return "schreiben.symbol.svg_fremd"

    def zahl(x):
        m = re.fullmatch(r"\s*([0-9.]+)\s*(px)?\s*", x or "")
        return float(m.group(1)) if m else None
    box = re.split(r"[\s,]+", (wurzel.get("viewBox") or "").strip())
    if len(box) == 4:
        try:
            b, h = float(box[2]), float(box[3])
        except ValueError:
            return "schreiben.symbol.svg_kaputt"
    else:
        b, h = zahl(wurzel.get("width")), zahl(wurzel.get("height"))
        if b is None or h is None:
            return "schreiben.symbol.svg_groesse"
    if b <= 0 or h <= 0 or abs(b - h) > 0.01 * max(b, h):
        return "schreiben.symbol.svg_quadrat"
    return None


def icon_aus_svg(svg, groesse):
    """App-Symbol aus reisen/<reise>/medien/icon.svg (Pfad) oder SVG-Bytes; CairoSVG (LGPL) rechnet es in die Größe um.
    CairoSVG löst ohne unsafe=True keine Verweise auf Dateien und keine Entitäten auf. Die Datei wird hier gelesen, nicht über
    CairoSVG (das liest Pfade über urllib.request.urlopen)."""
    import io
    import cairosvg
    inhalt = svg if isinstance(svg, bytes) else Path(svg).read_bytes()
    png = cairosvg.svg2png(bytestring=inhalt, output_width=groesse, output_height=groesse)
    return flach(Image.open(io.BytesIO(png)))


def icon_aus_png(png, groesse):
    """App-Symbol aus reisen/<reise>/medien/icon.png (Pfad oder Bytes), auf die Größe verkleinert."""
    import io
    im = Image.open(io.BytesIO(png) if isinstance(png, bytes) else png)
    return flach(im).resize((groesse, groesse), Image.LANCZOS)


def flach(im):
    """Durchsichtiges auf Weiß legen: iOS mag keine Transparenz (convert("RGB") allein macht durchsichtige Stellen schwarz)."""
    im = im.convert("RGBA")
    grund = Image.new("RGBA", im.size, "white")
    grund.alpha_composite(im)
    return grund.convert("RGB")


def icon_aus_motiv(motiv, groesse):
    return icon_aus_svg(motiv, groesse) if motiv.suffix == ".svg" else icon_aus_png(motiv, groesse)


def symbol_quelle_schreiben(motiv, ziel):
    """Quelle des eigenen Symbols neben die Seite legen (symbol.svg oder symbol.png, nicht vorab gespeichert): der Konnektor
    gibt sie mit icon_set ohne Bild zurück, damit die Claude-App ein Symbol weiterentwickeln kann. Ein SVG nur, wenn es die
    Prüfung besteht (es liegt als Datei unter der Adresse der Seite); alte Quellen fallen weg."""
    gewollt = None
    if motiv:
        gewollt = "symbol" + motiv.suffix
        if motiv.suffix == ".svg":
            try:
                if svg_pruefen(motiv.read_text(encoding="utf-8")):
                    gewollt = None
            except (OSError, UnicodeDecodeError):
                gewollt = None
        if gewollt:
            shutil.copyfile(motiv, ziel / gewollt)
    for n in SYMBOL_QUELLEN:
        if n != gewollt and (ziel / n).exists():
            (ziel / n).unlink()


def icon_maskierbar(im, anteil=0.7):
    """Maskierbare Fassung eines Symbols (#773): dasselbe Motiv, verkleinert auf `anteil` mit gefülltem Rand in der Farbe der
    Ecke, damit keine Maske (Kreis, Rundung) das Motiv anschneidet. Gleiche Größe wie die Vorlage."""
    g = im.size[0]
    im = im.convert("RGB")
    klein = int(g * anteil)
    ziel = Image.new("RGB", (g, g), im.getpixel((1, 1)))
    ziel.paste(im.resize((klein, klein), Image.LANCZOS), ((g - klein) // 2, (g - klein) // 2))
    return ziel


def icon_zeichnen(text, groesse):
    """Schlichtes Icon: Kurzname weiß auf Akzentfarbe, Wörter untereinander. iOS rundet selbst ab."""
    from PIL import ImageDraw, ImageFont
    im = Image.new("RGB", (groesse, groesse), PWA_FARBE)
    d = ImageDraw.Draw(im)
    zeilen = text.split()[:2] or ["?"]
    schrift = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    pt = groesse // 2
    while pt > 8:
        try:
            f = ImageFont.truetype(schrift, pt)
        except OSError:
            f = ImageFont.load_default()
            break
        if max(d.textlength(z, font=f) for z in zeilen) <= groesse * 0.8 and pt * 1.15 * len(zeilen) <= groesse * 0.75:
            break
        pt -= 2
    hoehe = pt * 1.15
    y0 = (groesse - hoehe * len(zeilen)) / 2
    for i, z in enumerate(zeilen):
        d.text((groesse / 2, y0 + hoehe * (i + 0.5)), z, font=f, fill="white", anchor="mm")
    return im


def texte_fuer_seite():
    """Katalog aller Sprachen für die Seite (ADR-0006); ab M1 legt der Bau ihn in die Seite, damit der Umschalter offline geht."""
    return texte.seite()


def startfehler_fuer_seite():
    """Titel und Knopf der Startfehler-Meldung je Sprache (#387): Der Fänger vor dem Hauptskript braucht sie, auch wenn der Katalog
    der Seite nie geladen wird. Nur diese zwei Schlüssel, alle Sprachen des Katalogs (ADR-0006)."""
    return {k: {"titel": texte.sprache(k).TEXTE["seite.fehler.start_titel"],
                "neu_laden": texte.sprache(k).TEXTE["seite.fehler.start_neu_laden"]} for k in texte.SPRACHEN}


def ersatz_fuer_worker(sprache):
    """Texte der Ersatzseite des Service Workers (#777) in der Sprache der Reise, für HTML maskiert: Sie erscheint, wenn beim
    Seitenaufruf keine Seite gespeichert ist und das Netz fehlt oder der Webserver einen Fehler ab 500 liefert."""
    def tx(k):
        return htmlmod.escape(texte.t(sprache, "seite.ersatz." + k))
    return {"lang": sprache, "dir": texte.sprache(sprache).RICHTUNG, "nochmal": tx("nochmal"),
            **{art: {teil: tx(f"{art}_{teil}") for teil in ("titel", "text")} for art in ("netz", "dienst")}}


def bauen(reise_dir, ziel_dir, umzug=None, pfad=None):
    b = Bauer(reise_dir, ziel_dir, umzug, pfad)
    daten = b.daten()
    b.schreiben(daten)
    for h in b.hinweise:
        print("Note:", h)
    return daten


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="engine/bauen.py", description="Builds the page of a trip.")
    ap.add_argument("reise", help="folder name of the trip, e.g. beispielreise")
    ap.add_argument("--reisen", type=Path, default=Path.cwd() / "reisen", help="folder with the trips (default ./reisen)")
    ap.add_argument("--ziel", type=Path, default=Path.cwd() / "dist", help="output folder (default ./dist)")
    ap.add_argument("--umzug-nach", default=None, help="new address of the pages (e.g. https://frieda.example): the service worker "
                    "cleans up and sends open pages there (default: environment FR_UMZUG_NACH)")
    ap.add_argument("--pfad", default=None, help="path of the page on the server (e.g. /trip-token/): becomes the id of the manifest "
                    "(default: environment FR_SEITEN_PFAD)")
    a = ap.parse_args(argv[1:])
    reise = a.reise
    try:
        daten = bauen(a.reisen / reise, a.ziel / reise, a.umzug_nach, a.pfad)
    except BauFehler as e:
        print("The page was NOT built. This has to be fixed first:")
        for m in e.meldungen:
            print(" -", m)
        return 1
    n_e = sum(1 for s in ((daten.get("route") or {}).get("strecken") or {}).values() if s.get("summiert"))
    print(f"Done: {a.ziel / reise / 'index.html'} ({len(daten['abschnitte'])} sections, {n_e} stages)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
