#!/usr/bin/env python3
"""Rückmeldungen von der Reise-Seite – der Eingang der Reise.


Die Seite schickt Kommentare, Fragen, Korrekturen und Ergänzungen zu einer ID (T-01, V-03.a, E-07 …)
an diesen Dienst. Er hängt sie an <ablage>/<reise>/eingang.jsonl an. Eine Organisator:in arbeitet sie im AI-Client
über den Konnektor ein (prüfen, mit den Schreibwerkzeugen eintragen, rueckmeldung_erledigen; ADR-0001) und setzt so
den Status mit Kommentar in <ablage>/<reise>/status.json; die Seite zeigt Status und Kommentar an.
Wünsche (Art „Wunsch“, Ziel „wuensche“) sind Ideen der Mitreisenden ohne feste Stelle; die Seite zeigt sie im
Reiter „Wünsche“, wenn die Reise ihn einschaltet (reise.yaml bausteine).
Änderungsaufträge (A-…, auftraege.jsonl) gab es bis zum 29.10.2026; alte bleiben lesbar, liste und setze behandeln
sie wie Rückmeldungen.

Aufgaben (AG-01 …, 24.10.2026): hängen an einer oder mehreren IDs, haben Zuständig, Priorität,
„ab“ und Frist, Status und Verlauf. Alle dürfen sie sofort anlegen und ändern (Seite und Claude-App).
Sie liegen live in <ablage>/<reise>/aufgaben.json, nicht im Repo; dieser Dienst ist ihr einziger Schreiber.
Nichts wird gelöscht: nicht mehr Nötiges bekommt den Status „entfaellt“.

Wunsch-Brett (Paket G, 27.10.2026): Punkte, „eingeplant“ und „erlebt“ zu jedem Wunsch liegen live in
<ablage>/<reise>/brett.json (siehe wunsch_aendern); die Spalte des Bretts wird berechnet.

Ein Dienst für alle Reisen. Eine Reise nimmt nur Rückmeldungen an, wenn ihr Ordner in der Ablage
existiert (legt das Veröffentlichen an). Die Ablage liegt außerhalb des Repos und außerhalb der Web-Ordner.

Aufrufe:
  python3 engine/rueckmeldungen.py liste <reise> [--alle]          neue und Konflikte (bzw. alle) zeigen, mit Aufträgen
  python3 engine/rueckmeldungen.py setze <reise> R-…|A-… STATUS [KOMMENTAR]
        STATUS: uebernommen | verworfen | rueckfrage | konflikt | neu
  python3 engine/rueckmeldungen.py aufgaben <reise> [--alle]       offene (bzw. alle) Aufgaben zeigen
  python3 engine/rueckmeldungen.py dienst                          Dienst starten
        Umgebung: RM_ABLAGE (Standard aus engine/instanz.py: <Seiten>/_rueckmeldungen),
                  RM_HOST (127.0.0.1), RM_PORT (8771), RM_SCHREIBDIENST (Schreibweg für den Status von der Seite;
                  sonst KN_SCHREIBDIENST, sonst http://127.0.0.1:<FR_SB_PORT, 8773>)

HTTP (hinter nginx, Präfix /<reise>-<token>/api/ -> /<reise>/):
  GET    /<reise>/rueckmeldungen          alle, neueste zuerst, mit Status und Kommentar
  POST   /<reise>/rueckmeldungen          neue Rückmeldung (JSON)
  DELETE /<reise>/rueckmeldungen/<R-id>   zurückziehen, nur solange der Status „neu“ ist
  POST   /<reise>/status                  Status der Reise umstellen (angemeldete Organisator:in, JSON {status}; #513)
  GET    /<reise>/aufgaben                alle Aufgaben
  POST   /<reise>/aufgaben                neue Aufgabe (JSON, name = wer sie anlegt) -> AG-…
  PATCH  /<reise>/aufgaben/<AG-id>        Felder ändern, Status setzen, Kommentar in den Verlauf (name = wer)
  GET    /<reise>/brett                   Wunsch-Brett: Wünsche mit Spalte, Punkten, Vorschlag; Bilanz je Person
  PATCH  /<reise>/rueckmeldungen/<R-id>   Wunsch auf dem Brett: punkte, erlebt, eingeplant (+ bezug), kommentar (name = wer);
                                          eingeplant nur vom Konnektor oder angemeldeten Organisator:innen
  PATCH  /<reise>/rueckmeldungen/<R-id|A-id>  nur vom Konnektor (Organisator:in erledigt im Gespräch): {status, kommentar} setzt
                                          uebernommen, verworfen oder rueckfrage mit Kommentar für die Seite (O-3)
  GET    /<reise>/ich                     angemeldet als (Konto, Person der Reise), Regel anmeldung, Basis-Adresse,
                                          Meldungen an die Person in dieser Reise mit Lesestand (gelesen, #407); öffnet die Seite
                                          einer neuen Reise, gilt deren Meldung „neue Reise“ als gelesen
  POST   /<reise>/gelesen                 {ids: [M-…]} Meldungen des Hinweises „Für dich“ als gelesen merken; nur angemeldet (#407)
  GET    /<reise>/belege[?buchung=B-01]   Belege zu Buchungen, die die Person sehen darf (engine/belege.py, #76)
  GET    /<reise>/belege/<D-id>           die Datei selbst (PDF, Bild), wenn die Person sie sehen darf
  POST   /<reise>/belege/<B-id>           Datei hochladen (Body = Datei, X-Frieda-Datei = Name, ?name= bei eingetipptem Namen)
                                         (X-Frieda-Buchung: im-repo vom Konnektor, wenn die Buchung noch nicht veröffentlicht ist)
  PATCH  /<reise>/belege/<D-id>           {sichtbar: beteiligte | alle} (Organisator:in), {zurueckziehen: true} (wer hochlud, Organisator:in)
  POST   /<reise>/bilder?zu=<ID>          eigenes Foto hochladen (#582; Body = Foto, bis 12 MB; nur angemeldet, ab mitwirkend,
                                          Rolle über rolle_aktuell); geht roh an den Schreibweg (POST /<reise>/bild_hochladen)
  DELETE /<reise>/bilder/<BI-id>          eigenes Foto endgültig entfernen (#582; nur angemeldet; der Schreibweg prüft Besitz
                                          oder Organisator:in, Werkzeug bild_entfernen)
  GET    /hochladen/<token>               Seite hinter dem Hochlade-Link aus dem Chat (#582; eigene CSP, no-referrer, ohne Seitenlink)
  POST   /hochladen/<token>               ein Foto über den Link (ohne Anmeldung, nur Hochladen; Rolle bei jedem Foto neu geprüft)
  GET    /<reise>/gesund                  200, wenn die Ablage beschreibbar ist (für die Überwachung)
  GET    /<reise>/push                    öffentlicher Schlüssel für Push-Nachrichten (null: Push-Dienst nicht eingerichtet)
  POST   /<reise>/push                    {abo, geraet, zeitzone, seite} Gerät anmelden | {abmelden: endpoint}; nur angemeldet
                                          (engine/push.py, Issue #21)
  GET    /<reise>/stand                   Reise-Stand auf dem Server (engine/stand.py, #228): gesichert, veröffentlicht, Zustand
                                          (wartet, baut, veroeffentlicht, fehlgeschlagen), Grund, Dauer; ohne Anmeldung (nur Zahlen
                                          und Zeiten). Geht nie über den Speicher des Service Workers (sw.vorlage.js: api/)
  GET    /<reise>/aktualisieren           Stand des Anstoßes „neue Software veröffentlichen“ und ob die Person ihn geben darf
  POST   /<reise>/aktualisieren           Anstoß geben (Organisator:in, angemeldet): legt <ablage>/_anstoss.json an,
                                          betrieb/veroeffentlichen.sh veröffentlicht damit den neuesten Stand der Software

Wer schreibt (Paket J, docs/konten.md): Der Konnektor schickt das Dienst-Geheimnis (X-Frieda-Dienst) und den Namen der
Person, die er erkannt hat. Alles andere gilt als Seite: Name und Rolle kommen aus der Sitzung (Cookie __Host-frieda,
Origin muss Friedas Adresse sein) und der Mitgliedschaft; ohne Sitzung 401, ohne Mitgliedschaft 403. Ein eingetippter Name
zählt nicht (die Regel anmeldung: uebergang ist seit #421 entfallen).
"""
import contextlib
import datetime
import fcntl
import functools
import hashlib
import json
import os
import re
import secrets
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import belege as bl  # noqa: E402
import instanz  # noqa: E402
import stand as reisestand  # noqa: E402
import konten  # noqa: E402
import reise as rg  # noqa: E402
import texte  # noqa: E402
import textform  # noqa: E402

WURZEL = Path(__file__).resolve().parent.parent
# Wunsch: Idee für die Reise (Ort, Erlebnis, Essen) ohne feste Stelle, ziel = WUNSCH_ZIEL (25.10.2026)
ARTEN = {"Kommentar", "Frage", "Korrektur", "Ergänzung", "Antwort", "Wunsch"}
WUNSCH_ZIEL = "wuensche"
# konflikt: Entscheidung widerspricht einer anderen (reise.konflikte); wartet auf eine offene Frage, wird nicht eingearbeitet
STATUSWERTE = {"neu", "uebernommen", "verworfen", "rueckfrage", "konflikt"}
LAENGE = {"ziel": 80, "text": textform.laenge("rueckmeldung.text"), "quelle": 300, "name": 80}   # text: Langtext (#594)
ZIEL_MUSTER = re.compile(r"^[A-Za-z0-9][\w.\-]{0,79}$", re.ASCII)
REISE_MUSTER = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}\Z")
RID_MUSTER = re.compile(r"^R-\d{8}-\d{6}-[0-9a-f]{4}\Z")
AID_MUSTER = re.compile(r"^A-\d{8}-\d{6}-[0-9a-f]{4}\Z")   # Änderungsaufträge (Übergang, bis O-3 sie abschafft)
MAX_BODY = 16 * 1024
MAX_JE_MINUTE = 30
KENNUNG_MUSTER = re.compile(r"^[A-Za-z0-9-]{16,64}\Z")   # X-Frieda-Kennung einer neuen Eingabe (#776), wie in schreiben.py
DOPPELT_SEKUNDEN = 600   # identische Rückmeldung innerhalb dieser Zeit = Doppelklick / erneut gesendet
INHALT = ("name", "art", "ziel", "text", "quelle")
KONTEXT_STAND_MAX = 999999   # Kontext der Rückmeldung (#449): ansicht, abschnitt (höchstens 40 Zeichen), stand

AG_MUSTER = re.compile(r"^AG-\d{2,}\Z")
AG_STATUS = ("offen", "in_arbeit", "erledigt", "entfaellt")
AG_PRIO = ("hoch", "normal", "niedrig")
AG_LAENGE = {"titel": 200, "zustaendig": 80, "notiz": textform.laenge("aufgabe.notiz"), "kommentar": textform.laenge("aufgabe.kommentar"),
             "name": 80}   # notiz, kommentar: Langtext (#594)
AG_FELDER = ("titel", "bezug", "zustaendig", "prioritaet", "ab", "frist", "notiz", "status")
MAX_BEZUG = 10
MAX_AUFGABEN = 2000

_sperre = threading.Lock()
_zeiten = {}


def ablage():
    return instanz.ablage()


NEU = "_neu"   # Name auf der Kommandozeile für die Ablage ohne Reise (Anfragen nach neuen Reisen, Meldungen an Konten)


def ordner_neu(anlegen=False):
    """Ablage ohne Reise: <Konten>/neu (Rechte 700, #72), übergangsweise noch <Ablage>/_neu (instanz.neu)."""
    p = instanz.neu()
    if anlegen:
        for q in (p.parent, p):
            if not q.is_dir():
                q.mkdir(parents=True, exist_ok=True)
                os.chmod(q, 0o700)
    return p if p.is_dir() else None


def ordner(reise):
    """Ordner einer Reise oder None, wenn die Reise keine Rückmeldungen annimmt (auch zur Löschung vorgemerkt, #381)."""
    if not REISE_MUSTER.match(reise or "") or konten.reise_vorgemerkt(reise):
        return None
    p = ablage() / reise
    return p if p.is_dir() else None


# ---------- Regeln der Reise (Rolle, Status, Bausteine) ----------

def seiten():
    return instanz.seiten()


def buchung_bekannt(reise, bid):
    """Gibt es die Buchung B-… in der veröffentlichten Seite der Reise (route.buchungen)?"""
    try:
        alles = json.loads((seiten() / reise / "daten.json").read_text(encoding="utf-8"))
        return bid in ((alles.get("route") or {}).get("buchungen") or {})
    except (OSError, ValueError, AttributeError):
        return False


def seher(ident, z, getippt=None):
    """Wer sieht Belege: -> (Name, Rolle). Angemeldet: Person der Reise; der Konnektor nennt den Namen; die Seite ohne
    Anmeldung ist Gast (sieht nur für alle freigegebene Belege; ein eingetippter Name öffnet keine fremden Belege)."""
    if ident["art"] == "dienst":
        return getippt, rolle_von(z, getippt) if getippt else None
    if ident["art"] == "konto":
        p = ident.get("person")
        return (p["name"], rg.rolle_neu(p.get("rolle"))) if p else (None, "gast")   # angemeldet, aber nicht in der Reise: wie ein Gast
    return None, "gast"


def zustand(reise):
    """Status, Bausteine, Personen und Regeln aus der veröffentlichten Seite (<seiten>/<reise>/daten.json) oder None,
    wenn sie nicht lesbar ist (dann gelten nur die technischen Prüfungen, wie bisher). Eingeladene Personen, die noch
    nicht in reise.yaml stehen, zählen schon (einladungen.json)."""
    try:
        alles = json.loads((seiten() / reise / "daten.json").read_text(encoding="utf-8"))
        d = alles["reise"]
        return {"status": d["status"]["wert"], "bausteine": d["bausteine"], "regeln": d.get("regeln") or {},
                "sprache": d.get("sprache") or texte.VORGABE_REISE,
                "personen": personen_mit_einladungen(d["personen"], ordner(reise)),
                "wunsch_vorschlaege": alles.get("wunsch_vorschlaege") or {}}
    except (OSError, ValueError, KeyError, TypeError):
        return None


# ---------- Einladungen (Paket C): Personen, die in der Claude-App eingeladen wurden ----------
# Sie liegen live in <ablage>/<reise>/einladungen.json, weil der Dienst das Repo nicht ändert. Zugang und Rolle gelten
# sofort; der Konnektor schreibt die Person zugleich über den Schreibweg nach reise.yaml (person_schreiben). Steht sie
# dort, gilt die Angabe aus reise.yaml.
MAX_EINLADUNGEN = 50


def einladungen_lesen(o):
    """-> {schluessel: {name, rolle, reist, notiz, eingeladen_von, datum}}; fehlt die Datei oder ist sie kaputt: leer."""
    if o is None:
        return {}
    try:
        roh = json.loads((o / "einladungen.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return roh if isinstance(roh, dict) else {}


def personen_mit_einladungen(personen, o):
    """Personen aus reise.yaml plus Eingeladene, die dort (nach Schlüssel oder Namen) noch fehlen."""
    aus = [p | {"rolle": rg.rolle_neu(p.get("rolle"))} if isinstance(p, dict) else p for p in personen or []]
    schluessel = {p.get("schluessel") for p in aus}
    namen = {str(p.get("name", "")).casefold() for p in aus}
    for k, e in einladungen_lesen(o).items():
        if isinstance(e, dict) and k not in schluessel and str(e.get("name", "")).casefold() not in namen \
                and rg.rolle_neu(e.get("rolle")) in rg.ROLLEN:
            aus.append({"schluessel": k, "name": e["name"], "rolle": rg.rolle_neu(e["rolle"]), "reist": bool(e.get("reist", True)),
                        "notiz": e.get("notiz", ""), "eingeladen": True})
    return aus


def personen_zeilen(personen, stand, sprache):
    """Eine Zeile je Person für Konnektor (personen) und Mein Konto (#406): Name, Rolle, reist mit, von/bis; der Zugang nur,
    wenn `stand` (konten.zugangsstand) übergeben wird, also für Organisator:innen. Adressen und Notizen kommen nie vor."""
    zeilen = []
    for p in personen:
        angaben = [texte.t(sprache, "konnektor.personen.reist" if p.get("reist", True) else "konnektor.personen.reist_nicht")]
        if p.get("von"):
            angaben.append(texte.t(sprache, "konnektor.personen.ab", datum=texte.datum_kurz(p["von"], sprache)))
        if p.get("bis"):
            angaben.append(texte.t(sprache, "konnektor.personen.bis", datum=texte.datum_kurz(p["bis"], sprache)))
        if stand is not None:
            z = "eingeladen" if p.get("eingeladen") else stand.get(p.get("schluessel"))
            angaben.append(texte.t(sprache, "konnektor.personen.zugang_" + (z if z in ("angemeldet", "eingeladen") else "keiner")))
        zeilen.append(texte.t(sprache, "konnektor.personen.zeile", name=p["name"], rolle=rg.rolle_neu(p.get("rolle")),
                              angaben=", ".join(angaben)))
    return zeilen


def rolle_von(z, name):
    """Rolle einer Person aus reise.yaml nach Namen. Wer auf der Seite einen unbekannten Namen eintippt, kommt über den
    geheimen Link der Reise und gilt als Mitwirkende:r; eine bekannte Person hat die Rolle aus reise.yaml (gast: nur lesen)."""
    for p in (z or {}).get("personen") or []:
        if p["name"].casefold() == (name or "").strip().casefold():
            return p["rolle"]
    return "mitwirkend"


class RolleNichtPruefbar(Exception):
    """Der Schreibweg ist eingerichtet, beantwortet die Rollenabfrage aber nicht (nicht erreichbar, Person unbekannt)."""


def rolle_aktuell(reise, person, name):
    """Rolle einer Person in reise.yaml des aktuellen Stands (#552), über die Rollenabfrage des Schreibwegs
    (GET /<reise>/rolle, RM_SCHREIBDIENST oder KN_SCHREIBDIENST). Für Einladen, Erledigen und Einplanen: Der veröffentlichte
    Stand kann hinterherhinken, wenn jemand gerade herabgestuft wurde. -> Rolle; None, wenn bei der Instanz kein Schreibweg
    eingerichtet ist (dann gilt wie bisher der veröffentlichte Stand). Ist er eingerichtet, aber nicht erreichbar, oder kennt er
    die Person nicht: RolleNichtPruefbar, nie ein stiller Rückfall auf den veröffentlichten Stand."""
    import http.client
    import urllib.error
    import urllib.parse
    import urllib.request
    adresse = os.environ.get("RM_SCHREIBDIENST") or os.environ.get("KN_SCHREIBDIENST")
    if not adresse:
        return None
    abfrage = urllib.parse.urlencode({"person": person or "", "name": name or ""})
    req = urllib.request.Request(f"{adresse.rstrip('/')}/{urllib.parse.quote(reise)}/rolle?{abfrage}",
                                 headers={"X-Frieda-Dienst": konten.dienst_geheimnis()})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            a = json.loads(r.read())
    except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException) as e:   # auch abgebrochene Antworten
        raise RolleNichtPruefbar(str(e)) from e
    rolle = a.get("rolle") if isinstance(a, dict) else None
    if rolle not in rg.ROLLEN:
        raise RolleNichtPruefbar("unknown person")
    return rolle


def schreibrecht(reise, aktion, name):
    """Darf diese Person jetzt schreiben? -> Fehlertext oder None. Aufrufer: der HTTP-Dienst bei jedem Schreiben."""
    z = zustand(reise)
    if z is None:
        return None
    ok, grund = rg.erlaubt(aktion, rolle_von(z, name), z["status"], z["bausteine"], regeln=z.get("regeln"))
    return None if ok else grund


def status_lesen(o):
    try:
        return json.loads((o / "status.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


# ---------- Meldungen an Personen (Konflikte; Zustellung folgt mit Paket E) ----------

ADRESSE = re.compile(r"https?://", re.I)


@contextlib.contextmanager
def ablage_sperre(ordner):
    """Dateisperre für einen Ordner der Ablage (#694): Anhängen (Meldungen, Aufträge, ausstehende Reisen) und Umschreiben
    beim Löschen eines Kontos nehmen sie, damit beim Umschreiben keine gleichzeitig angehängte Zeile verloren geht.
    Gehalten über fcntl.flock auf <ordner>/.sperre, freigegeben beim Verlassen."""
    with open(Path(ordner) / ".sperre", "a") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)


def meldung_anlegen(o, an, art, ziel, text, auftraege=(), schluessel=None, bezug=None, zeit=None, extra=None, teile=None):
    """Meldung an Personen (Namen) in meldungen.jsonl. Der Konnektor zeigt sie der Person (Überblick, rueckmeldungen).
    schluessel: Kennung gegen doppelte Meldungen (Wächter und Erinnerer, Paket E); bezug: AG-… oder „reise“, damit eine
    erledigte Meldung verschwindet (meldungen_aktuell); zeit: nur für Tests; extra: weitere Felder (status_bei).
    teile: [(Schlüssel, Werte), …] aus dem Textkatalog (#407 Stufe C): Mein Konto formuliert die Meldung damit erst beim
    Zeigen, in der Sprache des Kontos; text bleibt der Wortlaut für den Konnektor und der Rückfall. Adressen gehören nie
    in die Werte (die Seite führt über ziel und bezug an die Stelle)."""
    t = [[str(k), dict(w or {})] for k, w in teile or []]
    if any(isinstance(v, str) and ADRESSE.search(v) for _, w in t for v in w.values()):
        raise ValueError("teile: url")
    jetzt = zeit or datetime.datetime.now(datetime.timezone.utc)
    m = {"id": f"M-{jetzt:%Y%m%d-%H%M%S}-{secrets.token_hex(2)}", "erstellt": jetzt.isoformat(timespec="seconds"),
         "an": sorted(set(an)), "art": art, "ziel": ziel, "text": text, "auftraege": list(auftraege)}
    if t:
        m["t"] = t
    if schluessel:
        m["schluessel"] = schluessel
    if bezug:
        m["bezug"] = bezug
    m.update(extra or {})
    with ablage_sperre(o), (o / "meldungen.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(m, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return m


def meldung_text_in(m, sprache):
    """Text einer Meldung in einer Sprache aus ihren Teilen (#407 Stufe C); None ohne Teile oder wenn ein Schlüssel im
    Katalog fehlt (dann gilt der gespeicherte Text)."""
    teile = m.get("t")
    if not isinstance(teile, list) or not teile:
        return None
    aus = []
    for teil in teile:
        if not (isinstance(teil, list) and len(teil) == 2 and isinstance(teil[0], str) and isinstance(teil[1], dict)):
            return None
        satz = texte.t(sprache, teil[0], **teil[1])
        if satz == teil[0]:
            return None
        aus.append(satz)
    return "".join(aus)


def meldungen(o, an=None):
    """Meldungen, neueste zuerst; an: nur die an diese Person."""
    p = o / "meldungen.jsonl"
    liste = []
    if p.exists():
        for zeile in p.read_text(encoding="utf-8").splitlines():
            try:
                m = json.loads(zeile)
            except json.JSONDecodeError:
                continue
            if an is None or an.casefold() in (x.casefold() for x in m.get("an", [])):
                liste.append(m)
    return sorted(liste, key=lambda m: m.get("erstellt", ""), reverse=True)


# Arten von Meldungen, die der Wächter und Erinnerer anlegt (Baustein waechter; ausgeschaltet verschwinden sie). Statushinweise
# (Art status) gelten für jede Reise, auch ohne den Baustein (#513).
WAECHTER_ARTEN = ("erinnerung", "pruefung")
MELDUNG_TAGE = 14   # so lange zeigt der Konnektor Meldungen; Konflikte bleiben stehen


def meldungen_aktuell(o, an, aufgaben=None, status=None, bausteine=None, heute=None, tage=MELDUNG_TAGE):
    """Meldungen an eine Person, die noch gelten: Erinnerungen zu erledigten Aufgaben, Statusmeldungen nach dem Wechsel
    und Meldungen älter als <tage> Tage fallen weg (Konflikte nie); ohne Baustein waechter auch die des Wächters.
    aufgaben: Liste aus aufgaben(o); status: Status der Reise jetzt."""
    heute = heute or datetime.date.today()
    offen = {a["id"] for a in aufgaben or [] if a["status"] in ("offen", "in_arbeit")}
    aus = []
    for m in meldungen(o, an):
        if m.get("art") in WAECHTER_ARTEN and bausteine is not None and "waechter" not in bausteine:
            continue
        if m.get("art") != "konflikt":
            try:
                if (heute - datetime.date.fromisoformat(m["erstellt"][:10])).days > tage:
                    continue
            except (KeyError, ValueError):
                pass
        if str(m.get("bezug", "")).startswith("AG-") and aufgaben is not None and m["bezug"] not in offen:
            continue
        if m.get("art") == "status" and status and m.get("status_bei") and m["status_bei"] != status:
            continue
        aus.append(m)
    return aus


def meldungen_der_person(reise, name, z=None):
    """Meldungen an eine Person in einer Reise, die noch gelten (Status und Bausteine aus der veröffentlichten Seite)."""
    o = ordner(reise)
    if o is None or not name:
        return []
    z = z or {}
    return meldungen_aktuell(o, name, aufgaben(o), z.get("status"), z.get("bausteine"))


# Kennung eines Dings als Sprungmarke der Seite (T-01, AG-03, B-02, V-01.a); Ordnernamen und „reise“ sind keine
KENNUNG = re.compile(r"^[A-Z]{1,2}-[\w.-]+$")


def meldung_anker(m):
    """Stelle der Reiseseite, an die eine Meldung führt (#407): bezug, sonst ziel, wenn es eine Kennung ist; sonst "".
    Eine Regel für Mein Konto und Push, damit beide an dieselbe Stelle führen."""
    for feld in ("bezug", "ziel"):
        v = str(m.get(feld) or "")
        if KENNUNG.match(v):
            return v
    return ""


def meldung_adresse(m):
    """Adresse einer Anfrage ohne Reise aus ihren Teilen (t), ohne Groß- und Kleinschreibung; "" wenn keine lesbar ist."""
    t = m.get("t")
    for teil in t if isinstance(t, list) else ():
        if (isinstance(teil, list) and len(teil) == 2 and teil[0] == f"konto.meldungen.text.{m.get('art')}"
                and isinstance(teil[1], dict)):
            email = teil[1].get("email")
            return email.casefold() if isinstance(email, str) else ""
    return ""


def ohne_reise_gilt(m, lade):
    """Gilt eine Meldung ohne Reise noch (#687)? Eine neue Reise, solange sie nicht vorgemerkt oder entfernt ist, eine
    Anfrage, solange sie auf Mein Konto offen steht. Was sich nicht zuordnen lässt, bleibt (bis zum Ablauf).
    lade: Name einer Funktion aus konten -> ihr Ergebnis, je Aufruf von meldungen_des_kontos höchstens einmal geholt."""
    art = m.get("art")
    if art == "neue_reise":
        return str(m.get("ziel") or "") not in lade("vorgemerkte_reisen")
    if art not in ("anfrage_reisen", "anfrage_warteliste"):
        return True
    kid = m.get("konto")
    if art == "anfrage_reisen" and kid and isinstance(kid, str):
        return any(a["konto"] == kid for a in lade("anfragen"))
    email = meldung_adresse(m)     # Meldung von vor #687 oder Warteliste (die Adresse ist ihr Schlüssel)
    return not email or any(a["email"].casefold() == email
                            for a in lade("anfragen" if art == "anfrage_reisen" else "warteliste"))


def meldungen_des_kontos(k):
    """Alle Meldungen an ein Konto, die noch gelten (#21, #41): die ohne Reise (Kennung des Kontos, nie sein Name: den
    wählt jede:r frei, auch den eines anderen Kontos) und die jeder Reise, in der
    das Konto Mitglied ist (Name der Person dort). Eine Quelle für meine_reisen, Mein Konto und die Reiseseiten.
    Eine Meldung „neue Reise“ gehört zu der Reise in ziel, sobald das Konto dort Mitglied ist (#407: Link statt Adresse).
    gelesen: das Konto hat sie gelesen (#407, Lesestand in konten.db).
    t: Teile des Textes aus dem Katalog (meldung_text_in), falls die Meldung welche trägt.
    -> [{reise (None ohne Reise), id, erstellt, text, art, ziel, bezug, t, gelesen}], neueste zuerst."""
    aus = []
    o = ordner_neu()
    meine = {mg["reise"] for mg in konten.mitgliedschaften(k["id"])}
    if o:
        # an genau dieses Konto (Kennung statt Name, #381); gilt auch ohne Seite der Reise
        lade = functools.cache(lambda name: getattr(konten, name)())     # Mengen nur bei Bedarf, nur für diesen Aufruf (#687)
        aus += [m | {"reise": m.get("ziel") if m.get("art") == "neue_reise" and m.get("ziel") in meine else None}
                for m in meldungen_aktuell(o, k["id"]) if ohne_reise_gilt(m, lade)]
    for mg in konten.mitgliedschaften(k["id"]):
        z = zustand(mg["reise"]) or {}
        p = next((x for x in z.get("personen") or [] if x.get("schluessel") == mg["schluessel"]), None)
        if p:
            aus += [m | {"reise": mg["reise"]} for m in meldungen_der_person(mg["reise"], p.get("name"), z)]
    aus.sort(key=lambda m: m.get("erstellt", ""), reverse=True)
    gelesen = konten.gelesen(k["id"])
    return [{f: m.get(f) for f in ("reise", "id", "erstellt", "text", "art", "ziel", "bezug", "t")} | {"gelesen": m.get("id") in gelesen}
            for m in aus]


def neue_reise_gesehen(k, reise):
    """Die Person hat die Seite der Reise angemeldet geöffnet: ihre Meldung „neue Reise“ gilt als gelesen (#407,
    Entscheidung des Product Owners 8.11.2026). Andere Meldungen dieser Reise bleiben, wie sie sind."""
    o = ordner_neu()
    if not o:
        return
    ids = [m["id"] for m in meldungen(o, k["id"]) if m.get("art") == "neue_reise" and m.get("ziel") == reise and m.get("id")]
    if ids and not set(ids) <= konten.gelesen(k["id"]):
        konten.gelesen_merken(k["id"], ids)


def schreiben(pfad, text):
    tmp = pfad.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(pfad)


def eintraege(o, datei="eingang.jsonl"):
    """Alle Rückmeldungen einer Reise, neueste zuerst, mit Status und Kommentar von Claude."""
    status = status_lesen(o)
    liste = []
    eingang = o / datei
    if eingang.exists():
        for zeile in eingang.read_text(encoding="utf-8").splitlines():
            if not zeile.strip():
                continue
            try:
                e = json.loads(zeile)
            except json.JSONDecodeError:
                continue
            s = status.get(e.get("id"), {})
            e["status"] = s.get("status", "neu")
            e["kommentar"] = s.get("kommentar", "")
            liste.append(e)
    return sorted(liste, key=lambda e: e.get("erstellt", ""), reverse=True)


def auftraege(o):
    """Änderungsaufträge von Organisator:innen aus der Claude-App (schreibt engine/konnektor.py). Nicht auf der Seite."""
    return eintraege(o, "auftraege.jsonl")


def kontext_pruefen(roh):
    """Kontext der Seite (Ansicht, Abschnitt, Reise-Stand) prüfen: nur feste Schlüssel, Muster und Längen; Ungültiges wird verworfen,
    nie abgewiesen. -> Objekt mit den gültigen Teilen oder None"""
    if not isinstance(roh, dict):
        return None
    k = {}
    for feld, n in (("ansicht", 80), ("abschnitt", 40)):
        w = roh.get(feld)
        if isinstance(w, str) and len(w) <= n and ZIEL_MUSTER.fullmatch(w):
            k[feld] = w
    s = roh.get("stand")
    if isinstance(s, int) and not isinstance(s, bool) and 1 <= s <= KONTEXT_STAND_MAX:
        k["stand"] = s
    return k or None


def pruefen(roh):
    """Eingabe prüfen und auf erlaubte Felder kürzen. -> (eintrag, fehler)"""
    if not isinstance(roh, dict):
        return None, texte.satz("dienst.pruefen.1")
    e = {}
    for feld in INHALT:
        wert = roh.get(feld, "")
        if not isinstance(wert, str):
            return None, texte.satz("dienst.pruefen.2", feld=feld)
        e[feld] = wert.strip()
    if e["art"] not in ARTEN:
        return None, texte.satz("dienst.pruefen.3")
    if e["art"] == "Wunsch" and not e["ziel"]:
        e["ziel"] = WUNSCH_ZIEL
    if not ZIEL_MUSTER.match(e["ziel"]):
        return None, texte.satz("dienst.pruefen.4")
    if not e["text"]:
        return None, texte.satz("dienst.pruefen.5")
    if not e["name"]:
        return None, texte.satz("dienst.pruefen.6")
    if "\n" in e["name"] or "\r" in e["name"]:
        return None, texte.satz("dienst.pruefen.7")
    for feld, n in LAENGE.items():
        if len(e[feld]) > n:
            return None, texte.satz("dienst.pruefen.8", feld=feld, n=n)
    jetzt = datetime.datetime.now(datetime.timezone.utc)
    kontext = kontext_pruefen(roh.get("kontext"))
    if kontext:
        e["kontext"] = kontext
    e["id"] = f"R-{jetzt:%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"
    e["erstellt"] = jetzt.isoformat(timespec="seconds")
    return e, None


# ---------- Aufgaben ----------

def aufgaben_lesen(o):
    try:
        return json.loads((o / "aufgaben.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"naechste": 1, "aufgaben": []}


def aufgaben(o):
    return aufgaben_lesen(o)["aufgaben"]


def ist_datum(t):
    try:
        datetime.date.fromisoformat(t)
        return bool(re.match(r"^\d{4}-\d{2}-\d{2}$", t))
    except ValueError:
        return False


def ag_felder(roh, neu):
    """Erlaubte Felder einer Aufgabe prüfen. neu=True: Titel Pflicht. -> (felder, fehler)"""
    f = {}
    for k in AG_FELDER:
        if k not in roh:
            continue
        v = roh[k]
        if k == "bezug":
            if isinstance(v, str):
                v = [x for x in re.split(r"[,\s]+", v) if x]
            if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                return None, texte.satz("dienst.ag_felder.1")
            v = list(dict.fromkeys(x.strip() for x in v if x.strip()))
            if len(v) > MAX_BEZUG:
                return None, texte.satz("dienst.ag_felder.2", w1=MAX_BEZUG)
            if not all(ZIEL_MUSTER.match(x) for x in v):
                return None, texte.satz("dienst.ag_felder.3")
        else:
            if v is None:
                v = ""
            if not isinstance(v, str):
                return None, texte.satz("dienst.ag_felder.4", k=k)
            v = v.strip()
            if k in AG_LAENGE and len(v) > AG_LAENGE[k]:
                return None, texte.satz("dienst.ag_felder.5", k=k, w2=AG_LAENGE[k])
            if k in ("titel", "zustaendig") and ("\n" in v or "\r" in v):
                return None, texte.satz("dienst.ag_felder.6", k=k)
            if k in ("ab", "frist") and v and not ist_datum(v):
                return None, texte.satz("dienst.ag_felder.7", k=k)
            if k == "prioritaet" and v not in AG_PRIO:
                return None, texte.satz("dienst.ag_felder.8", w1=', '.join(AG_PRIO))
            if k == "status" and v not in AG_STATUS:
                return None, texte.satz("dienst.ag_felder.9", w1=', '.join(AG_STATUS))
            if k == "titel" and not v:
                return None, texte.satz("dienst.ag_felder.10")
        f[k] = v
    if neu and not f.get("titel"):
        return None, texte.satz("dienst.ag_felder.10")
    return f, None


def wer(roh):
    n = roh.get("name", "") if isinstance(roh, dict) else ""
    if not isinstance(n, str) or not n.strip():
        return None, texte.satz("dienst.pruefen.6")
    n = n.strip()
    if "\n" in n or len(n) > AG_LAENGE["name"]:
        return None, texte.satz("dienst.wer.1")
    return n, None


def kennung_aus(kopf):
    """Kennung, die das Gerät einer neuen Eingabe gibt (#776); fehlt sie oder ist sie unbrauchbar: None, es gilt das Verhalten ohne."""
    k = kopf.get("X-Frieda-Kennung") or ""
    return k if KENNUNG_MUSTER.match(k) else None


def zur_kennung(liste, feld, name, kennung):
    """Der vorhandene Eintrag dieser Person (Name in feld) mit dieser Kennung oder None. Aufrufer hält _sperre. Zurückgezogene
    Belege und entfallene Aufgaben zählen nicht (dieselbe Eingabe lässt sich neu anlegen), erledigte schon."""
    return next((e for e in liste if kennung and e.get("kennung") == kennung
                 and not e.get("zurueckgezogen") and e.get("status") != "entfaellt"
                 and str(e.get(feld, "")).casefold() == str(name).strip().casefold()), None)


def jetzt_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def aufgabe_anlegen(o, roh, kennung=None):
    """-> (aufgabe, fehler). Aufrufer hält _sperre und hat nach der Kennung schon gesucht (zur_kennung)."""
    if not isinstance(roh, dict):
        return None, texte.satz("dienst.pruefen.1")
    name, fehler = wer(roh)
    if fehler:
        return None, fehler
    f, fehler = ag_felder(roh, True)
    if fehler:
        return None, fehler
    alle = aufgaben_lesen(o)
    if len(alle["aufgaben"]) >= MAX_AUFGABEN:
        return None, texte.satz("dienst.aufgabe_anlegen.1")
    zeit = jetzt_iso()
    a = {"id": f"AG-{alle['naechste']:02d}", "titel": f["titel"], "bezug": f.get("bezug", []),
         "zustaendig": f.get("zustaendig", ""), "prioritaet": f.get("prioritaet") or "normal",
         "ab": f.get("ab", ""), "frist": f.get("frist", ""), "notiz": f.get("notiz", ""),
         "status": f.get("status") or "offen", "erstellt": zeit, "erstellt_von": name, "geaendert": zeit,
         "erledigt": zeit[:10] if f.get("status") == "erledigt" else "",
         "verlauf": [{"zeit": zeit, "wer": name, "was": "angelegt"}], **({"kennung": kennung} if kennung else {})}
    alle["naechste"] += 1
    alle["aufgaben"].append(a)
    schreiben(o / "aufgaben.json", json.dumps(alle, ensure_ascii=False, indent=1) + "\n")
    return a, None


def aufgabe_aendern(o, agid, roh):
    """-> (aufgabe, fehler, code). Aufrufer hält _sperre."""
    if not isinstance(roh, dict):
        return None, texte.satz("dienst.pruefen.1"), 400
    name, fehler = wer(roh)
    if fehler:
        return None, fehler, 400
    f, fehler = ag_felder(roh, False)
    if fehler:
        return None, fehler, 400
    kommentar = roh.get("kommentar", "")
    if not isinstance(kommentar, str) or len(kommentar.strip()) > AG_LAENGE["kommentar"]:
        return None, texte.satz("dienst.aufgabe_aendern.1"), 400
    kommentar = kommentar.strip()
    alle = aufgaben_lesen(o)
    a = next((x for x in alle["aufgaben"] if x["id"] == agid), None)
    if a is None:
        return None, texte.satz("dienst.aufgabe_aendern.2"), 404
    diff = {k: [a.get(k), v] for k, v in f.items() if a.get(k) != v}
    if not diff and not kommentar:
        return a, None, 200
    zeit = jetzt_iso()
    for k, (_, v) in diff.items():
        a[k] = v
    if "status" in diff:
        a["erledigt"] = zeit[:10] if a["status"] == "erledigt" else ""
    eintrag = {"zeit": zeit, "wer": name, "was": "geaendert" if diff else "kommentar"}
    if diff:
        eintrag["felder"] = diff
    if kommentar:
        eintrag["kommentar"] = kommentar
    a["verlauf"].append(eintrag)
    a["geaendert"] = zeit
    schreiben(o / "aufgaben.json", json.dumps(alle, ensure_ascii=False, indent=1) + "\n")
    return a, None, 200


# ---------- Packstand der Packliste (ADR-0010, Issue #370) ----------
# Was eine Person schon eingepackt hat, liegt live in <ablage>/<reise>/packstand.json, nicht als Version im Reisespeicher: So geht Abhaken
# ohne Netz auf der Seite, ohne dass jeder Haken ein Verlaufseintrag wird. Form: {G-ID: {Name der Person: Zeitpunkt (UTC)}}. Ein Gegenstand
# mit wer wird von dieser Person abgehakt, einer ohne wer von jeder Person für sich. Dieser Dienst ist der einzige Schreiber.
GID_MUSTER = re.compile(r"^G-\d+\Z")
MAX_PACKSTAND = 4000      # Haken je Reise


def packstand_lesen(o):
    """-> {G-ID: {Person: Zeitpunkt}}; fehlt die Datei oder ist sie kaputt: leer."""
    if o is None:
        return {}
    try:
        roh = json.loads((o / "packstand.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return roh if isinstance(roh, dict) else {}


def packliste_veroeffentlicht(reise):
    """Die Packliste der veröffentlichten Seite (daten.json, Schlüssel packliste) oder None, wenn sie nicht lesbar ist."""
    try:
        alles = json.loads((seiten() / reise / "daten.json").read_text(encoding="utf-8"))
        p = alles.get("packliste")
        return p if isinstance(p, dict) else None
    except (OSError, ValueError, AttributeError):
        return None


def packstand_aendern(o, roh, z):
    """Haken setzen oder zurücknehmen: roh = {name, gepackt: {G-ID: true|false}}. Die Person ist name (der Dienst hat sie geprüft). Nur
    echte Änderungen werden geschrieben (Nachreichen ohne Netz ist wiederholbar). z: zustand(reise) oder None (dann nur technische
    Prüfungen). -> (Packstand der betroffenen Gegenstände, fehler, code). Aufrufer hält _sperre."""
    if not isinstance(roh, dict):
        return None, texte.satz("dienst.pruefen.1"), 400
    name, fehler = wer(roh)
    if fehler:
        return None, fehler, 400
    haken = roh.get("gepackt")
    if not isinstance(haken, dict) or not haken or not all(isinstance(k, str) and GID_MUSTER.match(k) and isinstance(v, bool) for k, v in haken.items()):
        return None, texte.satz("dienst.packstand.1"), 400
    if len(haken) > 500:
        return None, texte.satz("dienst.packstand.2", n=500), 400
    if z is not None:
        ok, grund = rg.erlaubt("packen", rolle_von(z, name), z["status"], z["bausteine"], regeln=z.get("regeln"))
        if not ok:
            return None, grund, 403
    liste = {g["id"]: g for g in (packliste_veroeffentlicht(o.name) or {}).get("gegenstaende") or [] if isinstance(g, dict) and g.get("id")}
    for gid, v in haken.items():     # nur prüfen, was die veröffentlichte Seite kennt; Neues (noch nicht veröffentlicht) wird angenommen
        g = liste.get(gid)
        if g is None or v is False:
            continue
        if g.get("status") == "entfaellt":
            return None, texte.satz("dienst.packstand.3", gid=gid), 409
        if g.get("wer") and _schluessel(g["wer"]) != _schluessel(name):
            return None, texte.satz("dienst.packstand.4", gid=gid, w1=g["wer"]), 403
    alle = packstand_lesen(o)
    jetzt, geaendert = jetzt_iso(), False
    for gid, v in haken.items():
        je = alle.get(gid) if isinstance(alle.get(gid), dict) else {}
        if v and name not in je:
            je[name] = jetzt
            geaendert = True
        elif not v and name in je:
            del je[name]
            geaendert = True
        if je:
            alle[gid] = je
        else:
            alle.pop(gid, None)
    if sum(len(v) for v in alle.values() if isinstance(v, dict)) > MAX_PACKSTAND:
        return None, texte.satz("dienst.packstand.5"), 409
    if geaendert:
        schreiben(o / "packstand.json", json.dumps(alle, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    return {gid: alle.get(gid, {}) for gid in haken}, None, 200


# ---------- Wunsch-Brett (Paket G) ----------
# Zu jedem Wunsch (Rückmeldung der Art Wunsch) hält brett.json fest, was nicht von Claude kommt: die Punkte der Person,
# die ihn eingebracht hat (wie wichtig er ihr ist), „eingeplant“ (nur Organisator:innen) und „erlebt“ (alle Mitwirkenden, unterwegs
# und danach), je mit Verlauf. Claudes Vorschlag (passt zu Tag …, daraus wurde Option …) steht im Repo
# (plan/wuensche.yaml) und kommt über daten.json. Die Spalte des Bretts wird daraus berechnet, nie gespeichert.
# Nichts wird gelöscht; ein Wunsch, der nicht passt, gibt seine Punkte frei.
SPALTEN = ("eingebracht", "geprueft", "eingeplant", "erlebt", "passt_nicht")
MAX_PUNKTE = 100
ERLEBT_AB = ("unterwegs", "danach")


def brett_lesen(o):
    try:
        roh = json.loads((o / "brett.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return roh if isinstance(roh, dict) else {}


def kontingent(z):
    """regeln.kontingent der Reise mit Vorgaben: {art: punkte|anzahl, je_person}."""
    k = dict(rg.VORGABEN["kontingent"])
    k.update(((z or {}).get("regeln") or {}).get("kontingent") or {})
    return k


def wuensche(o):
    """Alle Wünsche einer Reise (Rückmeldungen der Art Wunsch), neueste zuerst."""
    return [e for e in eintraege(o) if e.get("art") == "Wunsch"]


def spalte(e, b, vorschlag=None):
    """Spalte eines Wunsches. passt nicht: Claude hat ihn verworfen; erlebt: abgehakt; eingeplant: ein:e Organisator:in hat ihn
    bestätigt oder die Option, die aus ihm wurde, gewählt; geprüft: Claude hat ihn aufgenommen oder einen Vorschlag
    eingetragen (ein leerer Eintrag ist kein Vorschlag); sonst eingebracht."""
    if e.get("status") == "verworfen":
        return "passt_nicht"
    if (b or {}).get("erlebt"):
        return "erlebt"
    if (b or {}).get("eingeplant") or (vorschlag or {}).get("gewaehlt"):
        return "eingeplant"
    return "geprueft" if e.get("status") == "uebernommen" or vorschlag else "eingebracht"


def _schluessel(name):
    return (name or "").strip().casefold()


def vergeben(liste, brett_, name, ohne=None):
    """Punkte, die eine Person auf ihre Wünsche verteilt hat (Wünsche, die nicht passen, zählen nicht)."""
    return sum(int((brett_.get(e["id"]) or {}).get("punkte") or 0) for e in liste
               if _schluessel(e.get("name")) == _schluessel(name) and e["id"] != ohne and e.get("status") != "verworfen")


def aktive_wuensche(liste, name):
    return sum(1 for e in liste if _schluessel(e.get("name")) == _schluessel(name) and e.get("status") != "verworfen")


def brett(o, z=None):
    """Das Brett zum Anzeigen (Seite und Claude-App): Wünsche mit Spalte, Punkten, Vorschlag, eingeplant und erlebt;
    Bilanz je Person (alle sehen sie); Kontingent der Reise."""
    k = kontingent(z)
    b = brett_lesen(o)
    vorschlaege = (z or {}).get("wunsch_vorschlaege") or {}
    liste = wuensche(o)
    aus = []
    for e in liste:
        be = b.get(e["id"]) or {}
        v = vorschlaege.get(e["id"])
        aus.append({**{x: e.get(x, "") for x in ("id", "name", "text", "quelle", "erstellt", "status", "kommentar")},
                    "spalte": spalte(e, be, v), "punkte": int(be.get("punkte") or 0) if k["art"] == "punkte" else 0,
                    "eingeplant": be.get("eingeplant"), "erlebt": be.get("erlebt"), "vorschlag": v,
                    "verlauf": be.get("verlauf", [])})
    # Bilanz: alle, die Wünsche einbringen dürfen, und alle, die schon welche haben
    namen = {}
    for p in (z or {}).get("personen") or []:
        if rg.darf(p.get("rolle"), "mitwirkend"):
            namen.setdefault(_schluessel(p["name"]), p["name"])
    for e in liste:
        namen.setdefault(_schluessel(e.get("name")), e.get("name", ""))
    bilanz = []
    for s, name in namen.items():
        eigene = [w for w in aus if _schluessel(w["name"]) == s]
        zeile = {"name": name, "wuensche": len(eigene), **{sp: sum(1 for w in eigene if w["spalte"] == sp) for sp in SPALTEN}}
        if k["art"] == "punkte":
            zeile["punkte"] = vergeben(liste, b, name)
            zeile["frei"] = max(0, k["je_person"] - zeile["punkte"])
        else:
            zeile["frei"] = max(0, k["je_person"] - aktive_wuensche(liste, name))
        bilanz.append(zeile)
    return {"kontingent": k, "spalten": [{"id": s} for s in SPALTEN], "wuensche": aus,
            "bilanz": sorted(bilanz, key=lambda x: x["name"].casefold())}


def wunsch_annehmen(o, z, name):
    """Darf diese Person noch einen Wunsch einbringen (regeln.kontingent art anzahl)? -> Fehlertext oder None."""
    k = kontingent(z)
    if k["art"] == "anzahl" and aktive_wuensche(wuensche(o), name) >= k["je_person"]:
        return texte.satz("dienst.wunsch_annehmen.1", n=k["je_person"])
    return None


_SELBST_ABFRAGEN = object()


def rolle_vorab(reise, name):
    """Rolle im aktuellen Stand für das Einplanen, abgefragt bevor der Dienst _sperre nimmt (HTTP bis 60 s; #552). -> Rolle,
    None (kein Schreibweg eingerichtet) oder die Ausnahme RolleNichtPruefbar als Wert (wunsch_aendern antwortet dann 503)."""
    try:
        return rolle_aktuell(reise, None, name)
    except RolleNichtPruefbar as e:
        return e


def wunsch_aendern(o, rid, roh, z, vorab=_SELBST_ABFRAGEN):
    """Wunsch auf dem Brett ändern: punkte (nur wer ihn eingebracht hat, im Kontingent), erlebt (alle Mitwirkenden,
    unterwegs und danach), eingeplant mit bezug (nur Organisator:innen); kommentar geht in den Verlauf.
    z: zustand(reise) oder None (dann nur die technischen Prüfungen). vorab: Ergebnis von rolle_vorab, vom Aufrufer vor
    _sperre geholt; ohne Angabe fragt die Funktion selbst. -> (wunsch, fehler, code). Aufrufer hält _sperre."""
    if not isinstance(roh, dict):
        return None, texte.satz("dienst.pruefen.1"), 400
    name, fehler = wer(roh)
    if fehler:
        return None, fehler, 400
    e = next((x for x in wuensche(o) if x["id"] == rid), None)
    if e is None:
        return None, texte.satz("dienst.wunsch_aendern.1"), 404
    felder = {}
    aktionen = []
    if "punkte" in roh:
        p = roh["punkte"]
        if not isinstance(p, int) or isinstance(p, bool) or not 0 <= p <= MAX_PUNKTE:
            return None, texte.satz("dienst.wunsch_aendern.2", w1=MAX_PUNKTE), 400
        felder["punkte"] = p
        aktionen.append("wunsch")
    for f in ("erlebt", "eingeplant"):
        if f in roh:
            if not isinstance(roh[f], bool):
                return None, texte.satz("dienst.wunsch_aendern.3", f=f), 400
            aktionen.append("wunsch_erlebt" if f == "erlebt" else "wunsch_einplanen")
    bezug = []
    if "bezug" in roh:
        bezug, fehler = ag_felder({"bezug": roh["bezug"]}, False)
        if fehler:
            return None, fehler, 400
        bezug = bezug["bezug"]
        if roh.get("eingeplant") is not True:
            return None, texte.satz("dienst.wunsch_aendern.4"), 400
    kommentar = roh.get("kommentar", "")
    if not isinstance(kommentar, str) or len(kommentar.strip()) > AG_LAENGE["kommentar"]:
        return None, texte.satz("dienst.aufgabe_aendern.1"), 400
    kommentar = kommentar.strip()
    if not aktionen and not kommentar:
        return None, texte.satz("dienst.wunsch_aendern.5"), 400
    if z is not None:
        for a in aktionen or ["wunsch_erlebt"]:   # nur ein Kommentar: darf, wer auch abhaken darf
            rolle = rolle_von(z, name)
            if a == "wunsch_einplanen":
                # Einplanen ist eine Entscheidung: Rolle aus dem aktuellen Stand (#552); Punkte und erlebt bleiben beim veröffentlichten
                jetzt = rolle_vorab(o.name, name) if vorab is _SELBST_ABFRAGEN else vorab
                if isinstance(jetzt, RolleNichtPruefbar):
                    return None, texte.satz("dienst.rolle_nicht_pruefbar"), 503
                rolle = jetzt or rolle
            ok, grund = rg.erlaubt(a, rolle, z["status"], z["bausteine"], regeln=z.get("regeln"))
            if not ok:
                return None, grund, 403
    if aktionen and e.get("status") == "verworfen":
        return None, texte.satz("dienst.wunsch_aendern.6"), 409
    alle = brett_lesen(o)
    b = alle.setdefault(rid, {"punkte": 0, "eingeplant": None, "erlebt": None, "verlauf": []})
    if "punkte" in felder:
        k = kontingent(z)
        if k["art"] != "punkte":
            return None, texte.satz("dienst.wunsch_aendern.7"), 400
        if _schluessel(e.get("name")) != _schluessel(name):
            return None, texte.satz("dienst.wunsch_aendern.8", w1=e.get('name')), 403
        frei = k["je_person"] - vergeben(wuensche(o), alle, name, ohne=rid)
        if felder["punkte"] > frei:
            return None, texte.satz("dienst.wunsch_aendern.9", w1=max(0, frei), w2=k['je_person']), 409
    heute = datetime.date.today().isoformat()
    if "erlebt" in roh:
        if z is not None and z["status"] not in ERLEBT_AB:
            return None, texte.satz("dienst.wunsch_aendern.10"), 409
        felder["erlebt"] = {"wer": name, "datum": heute} if roh["erlebt"] else None
    if "eingeplant" in roh:
        felder["eingeplant"] = {"wer": name, "datum": heute, "bezug": bezug} if roh["eingeplant"] else None
    # Nur echte Änderungen zählen; wer etwas schon Abgehaktes noch einmal abhakt, ändert nichts (Nachreichen ohne Netz)
    diff = {}
    for f, v in felder.items():
        alt = b.get(f)
        gleich = (alt == v) if f == "punkte" else (bool(alt) == bool(v) and (f != "eingeplant" or not v
                                                                              or (alt or {}).get("bezug") == v["bezug"]))
        if not gleich:
            diff[f] = [alt, v]
    if not diff and not kommentar:
        if not b["verlauf"]:
            del alle[rid]
        return {"id": rid, **b}, None, 200
    zeit = jetzt_iso()
    for f, (_, v) in diff.items():
        b[f] = v
    eintrag = {"zeit": zeit, "wer": name, "was": "geaendert" if diff else "kommentar"}
    if diff:
        eintrag["felder"] = {f: [a, v] if f == "punkte" else [bool(a), bool(v)] for f, (a, v) in diff.items()}
    if kommentar:
        eintrag["kommentar"] = kommentar
    b["verlauf"].append(eintrag)
    schreiben(o / "brett.json", json.dumps(alle, ensure_ascii=False, indent=1) + "\n")
    return {"id": rid, **b}, None, 200


# ---------- Wer schreibt? (Paket J, Konten) ----------
# Nur der Konnektor kennt das Dienst-Geheimnis (Header X-Frieda-Dienst); er hat die Person schon selbst erkannt und
# schickt ihren Namen mit. Alles andere ist die Seite (fail-closed, auch ohne X-Forwarded-For). Auf der Seite kommt der
# Name aus der Sitzung (Cookie) und der Mitgliedschaft in der Reise; ein eingetippter Name zählt nicht (#421).
COOKIE = "__Host-frieda"


def sitzungs_token(cookie_kopf):
    import http.cookies
    c = http.cookies.SimpleCookie()
    try:
        c.load(cookie_kopf or "")
    except http.cookies.CookieError:
        return None
    return c[COOKIE].value if COOKIE in c else None


def wer_ist(headers, reise, z=None, lesen=False):
    """-> {"art": "dienst"} | {"art": "konto", "konto", "person"|None} | {"art": "seite"} | {"art": "fremd"}.
    „fremd“: Sitzung, aber die Anfrage kommt nicht von Friedas eigener Adresse (Origin) – kein Schreiben (CSRF).
    lesen: nur lesende Anfrage (GET, der Browser schickt kein Origin; fremde Seiten können die Antwort nicht lesen)."""
    if hmac_gleich(headers.get("X-Frieda-Dienst", ""), konten.dienst_geheimnis()):
        return {"art": "dienst"}
    token = sitzungs_token(headers.get("Cookie"))
    k = konten.sitzung(token) if token else None
    if not k:
        return {"art": "seite"}
    if not lesen and (not konten.basis() or headers.get("Origin") != konten.basis()):
        return {"art": "fremd"}
    schl = konten.mitglied(k["id"], reise)
    z = z if z is not None else zustand(reise)
    person = next((p for p in (z or {}).get("personen") or [] if p.get("schluessel") == schl), None) if schl else None
    return {"art": "konto", "konto": k, "person": person}


def hmac_gleich(a, b):
    return bool(a) and bool(b) and secrets.compare_digest(a.encode(), b.encode())


def name_fuer(ident, z, getippt):
    """Name, unter dem geschrieben wird: der des Konnektors (Dienst) oder der Person des Kontos in dieser Reise; ein
    eingetippter Name zählt auf der Seite nicht (#421). -> (name, None) oder (None, (code, fehler))."""
    if ident["art"] == "dienst":
        return getippt, None
    if ident["art"] == "fremd":
        return None, (403, texte.satz("dienst.anfrage.1"))
    if ident["art"] == "konto" and ident["person"]:
        return ident["person"]["name"], None
    if ident["art"] == "konto":
        return None, (403, texte.satz("dienst.anfrage.2"))
    return None, (401, texte.satz("dienst.anfrage.3"))


def gedrosselt(o):
    """True, wenn diese Reise in der letzten Minute schon MAX_JE_MINUTE Schreibzugriffe hatte. Aufrufer hält _sperre."""
    jetzt = time.monotonic()
    zeiten_aufraeumen(jetzt)
    zeiten = _zeiten.setdefault(o.name, [])
    zeiten[:] = [z for z in zeiten if jetzt - z < 60]
    if len(zeiten) >= MAX_JE_MINUTE:
        return True
    zeiten.append(jetzt)
    return False


# ---------- Anstoß „neue Software veröffentlichen“ (Fuß der Seite, Organisator:innen) ----------
# Die Seite kann nur holen, was auf dem Server liegt. Der Anstoß legt eine Datei in die Ablage; das nächste Veröffentlichen
# (Timer, alle 5 Minuten) holt damit den neuesten Stand der Software, prüft und veröffentlicht ihn und schreibt das Ergebnis
# daneben (#454: nur ein Lauf, kein Workflow; vor dem Umzug startete es den Workflow des Reisen-Repos; docs/betrieb.md).
ANSTOSS, ANSTOSS_ERGEBNIS = "_anstoss.json", "_anstoss-ergebnis.json"


def _lies_json(p):
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def darf_anstossen(ident):
    if ident["art"] != "konto":
        return False
    p = ident.get("person") or {}
    return rg.rolle_neu(p.get("rolle")) == "organisator" or konten.recht(ident["konto"], "betreiber")


def anstoss_stand():
    """Stand für die Seite: nur Zeit und Ausgang. Der Anstoß gilt für die ganze Instanz; welche Reise und wer ihn gab,
    geht andere Reisen nichts an (die Antwort ist mit jedem Seitenlink lesbar)."""
    a, e = _lies_json(ablage() / ANSTOSS), _lies_json(ablage() / ANSTOSS_ERGEBNIS)
    return {"angestossen": {"zeit": a.get("zeit")} if isinstance(a, dict) else None,
            "ergebnis": {"zeit": e.get("zeit"), "ok": bool(e.get("ok"))} if isinstance(e, dict) else None}


def anstossen(reise, name):
    """Anstoß ablegen (einer gilt; ein zweiter vor dem Veröffentlichen ändert nichts). -> Stand"""
    p = ablage() / ANSTOSS
    if not p.exists():
        schreiben(p, json.dumps({"zeit": jetzt_iso(), "reise": reise, "von": name}, ensure_ascii=False) + "\n")
    return anstoss_stand()


# ---------- Vergleich des Stands mit main (PWA-13, #780) ----------
# Die Seite spricht nur mit ihrem eigenen Server. Wie weit main dem Stand der Seite voraus ist, fragt darum der Dienst bei GitHub
# (nur der Stand, kein Zugangsschlüssel, nichts Persönliches) und gibt es weiter; ein Ergebnis gilt eine Minute, damit
# wiederholtes Tippen GitHub nicht belastet.
VERGLEICH_REPO = re.compile(r"^(?!\.)[A-Za-z0-9_.-]+/(?!\.)[A-Za-z0-9_.-]+$")   # kein „..“ als Teil des Pfads
VERGLEICH_COMMIT = re.compile(r"^[0-9a-f]{40}$")
VERGLEICH_GUELTIG = 60
_vergleiche = {}


def _vergleich_holen(url):
    """GET bei GitHub -> dict. Tests ersetzen diese Funktion; es geht nie ein echter Aufruf hinaus."""
    import urllib.request
    anfrage = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "frieda-dienst"})
    with urllib.request.urlopen(anfrage, timeout=8) as a:
        return json.loads(a.read().decode("utf-8"))


def release_vergleich(repo, commit):
    """Stand der Seite gegen main -> {"status", "ahead_by"} oder None (ungültige Angabe, GitHub nicht erreichbar)."""
    if not (VERGLEICH_REPO.match(repo or "") and VERGLEICH_COMMIT.match(commit or "")):
        return None
    schluessel, jetzt = (repo, commit), time.monotonic()
    alt = _vergleiche.get(schluessel)
    if alt and jetzt - alt[0] < VERGLEICH_GUELTIG:
        return alt[1]
    try:
        # Seite 2 mit einem Commit je Seite: Stand und Abstand ohne die Liste der Dateien
        d = _vergleich_holen(f"https://api.github.com/repos/{repo}/compare/{commit}...main?per_page=1&page=2")
        antwort = {"status": str(d["status"]), "ahead_by": int(d.get("ahead_by") or 0)}
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if len(_vergleiche) > 50:
        _vergleiche.clear()
    _vergleiche[schluessel] = (jetzt, antwort)
    return antwort


# ---------- Status der Reise von der Seite (#513) ----------
# Organisator:innen stellen den Status auf der Reiseseite um (Molekül statusWahl). Der Dienst prüft Anmeldung und Rolle und
# reicht die Wahl an den Schreibweg weiter wie der Konnektor (reise_status_setzen, Header X-Frieda-Dienst); der prüft noch
# einmal mit reise.yaml, schreibt den Verlauf und veröffentlicht. Archivieren bleibt der Claude-App vorbehalten.
SEITEN_STATUS = ("idee", "planung", "fest", "unterwegs", "danach")


def schreibdienst():
    """Adresse des Schreibwegs: RM_SCHREIBDIENST oder KN_SCHREIBDIENST, sonst 127.0.0.1 mit FR_SB_PORT (Vorgabe 8773 wie
    betrieb/gemeinsam.sh und engine/schreiben.py)."""
    a = os.environ.get("RM_SCHREIBDIENST") or os.environ.get("KN_SCHREIBDIENST")
    return (a or f"http://127.0.0.1:{instanz.wert('FR_SB_PORT', '8773')}").rstrip("/")


def reise_status_setzen(reise, person, status, sprache):
    """Status über den Schreibweg setzen. -> (HTTP-Code, Antwort für die Seite)"""
    import urllib.error
    import urllib.request
    anfrage = {"person": person.get("schluessel"), "name": person.get("name"), "rolle": "organisator",
               "args": {"status": status, "grund": texte.t(sprache, "dienst.status.grund")}}
    req = urllib.request.Request(f"{schreibdienst()}/{reise}/reise_status_setzen", method="POST",
                                 data=json.dumps(anfrage, ensure_ascii=False).encode("utf-8"),
                                 headers={"Content-Type": "application/json", "X-Frieda-Dienst": konten.dienst_geheimnis()})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            a = json.loads(r.read())
        if isinstance(a, dict) and a.get("ok"):
            return 200, {"ok": True, "status": status, "stand": a.get("stand")}
        return 502, {"fehler": texte.satz("dienst.status.fehlgeschlagen")}
    except urllib.error.HTTPError as e:
        try:
            a = json.loads(e.read())
        except ValueError:
            a = None
        if isinstance(a, dict) and a.get("fehler_code") and e.code < 500:
            werte = a.get("werte") if isinstance(a.get("werte"), dict) else {}
            einfach = all(isinstance(v, (str, int, float)) for v in werte.values())
            return e.code, {"fehler": str(a.get("fehler") or ""), "fehler_code": a["fehler_code"] if einfach else None,
                            "werte": werte if einfach else {}}
        return 502, {"fehler": texte.satz("dienst.status.fehlgeschlagen")}
    except (urllib.error.URLError, OSError, ValueError):
        return 503, {"fehler": texte.satz("dienst.status.nicht_erreichbar")}


# ---------- Eigene Fotos (#582, Spec docs/specs/oberflaeche/bilder-582-eigene-fotos.md) ----------
# Der Dienst prüft Anmeldung (oder Hochlade-Link), Rolle, Drosselung, Größe und Format an den Magic Bytes und reicht das Foto
# roh an den Schreibweg weiter; dort wird es vor der Sperre umgewandelt und eingetragen. Gespeichert wird hier nichts.
BILD_ZIEL = re.compile(r"^(?:reise|[A-Z]{1,2}-[\w.-]{1,40})\Z")
BILD_ID = re.compile(r"^BI-\d{1,6}\Z")


_link_fertig = {}      # (Link, Kennung) -> (Reise, Antwort): angekommene Fotos der Hochlade-Links seit dem Start (höchstens 10 je Link)
_aufgeraeumt = [0.0]   # Zeitpunkt (monotonic) des letzten Aufräumens von _zeiten


def zeiten_aufraeumen(jetzt):
    """Schlüssel ohne Zugriff in der letzten Minute aus dem Drosselspeicher _zeiten entfernen (höchstens einmal je Minute;
    Schlüssel je Adresse und je Link würden sonst ohne Ende mehr). Aufrufer hält _sperre."""
    if jetzt - _aufgeraeumt[0] < 60:
        return
    _aufgeraeumt[0] = jetzt
    for k in [k for k, z in _zeiten.items() if not z or jetzt - z[-1] >= 60]:
        del _zeiten[k]


def gedrosselt_je(schluessel):
    """Wie gedrosselt, aber je beliebigem Schlüssel (Person, Adresse, Link). Aufrufer hält _sperre."""
    jetzt = time.monotonic()
    zeiten_aufraeumen(jetzt)
    zeiten = _zeiten.setdefault(schluessel, [])
    zeiten[:] = [z for z in zeiten if jetzt - z < 60]
    if len(zeiten) >= MAX_JE_MINUTE:
        return True
    zeiten.append(jetzt)
    return False


def bild_rolle(reise, person, z):
    """Darf die Person jetzt Fotos hinzufügen (Aktion bild)? Rolle aus dem aktuellen Stand (rolle_aktuell, #552), ohne
    Schreibweg aus der veröffentlichten Seite -> None oder (Code, Fehler)."""
    try:
        rolle = rolle_aktuell(reise, person.get("schluessel"), person.get("name"))
    except RolleNichtPruefbar:
        return 503, texte.satz("dienst.rolle_nicht_pruefbar")
    rolle = rolle or person.get("rolle")
    ok, grund = rg.erlaubt("bild", rg.rolle_neu(rolle), (z or {}).get("status") or "planung", (z or {}).get("bausteine"),
                           regeln=(z or {}).get("regeln"))
    return None if ok else (403, grund or texte.satz("bild.abgelehnt.rolle_hochladen"))


def _schreibweg_antwort(e):
    """Fehlerantwort des Schreibwegs (HTTPError) -> (Code, Antwort für die Seite)."""
    try:
        a = json.loads(e.read())
    except ValueError:
        a = None
    if isinstance(a, dict) and a.get("fehler_code") and e.code < 500:
        werte = a.get("werte") if isinstance(a.get("werte"), dict) else {}
        einfach = all(isinstance(v, (str, int, float)) for v in werte.values())
        return e.code, {"fehler": str(a.get("fehler") or ""), "fehler_code": a["fehler_code"] if einfach else None,
                        "werte": werte if einfach else {}}
    return 502, {"fehler": texte.satz("dienst.status.fehlgeschlagen")}


def an_schreibweg(pfad, daten, kopf):
    """POST an den Schreibweg mit dem Dienst-Geheimnis -> (Code, Antwort)."""
    import urllib.error
    import urllib.request
    req = urllib.request.Request(f"{schreibdienst()}/{pfad}", method="POST", data=daten,
                                 headers={**kopf, "X-Frieda-Dienst": konten.dienst_geheimnis()})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            a = json.loads(r.read())
        if isinstance(a, dict) and a.get("ok"):
            return 200, a
        return 502, {"fehler": texte.satz("dienst.status.fehlgeschlagen")}
    except urllib.error.HTTPError as e:
        return _schreibweg_antwort(e)
    except (urllib.error.URLError, OSError, ValueError):
        return 503, {"fehler": texte.satz("dienst.status.nicht_erreichbar")}


def bild_weiterleiten(reise, person, zu, inhalt, kennung=None):
    """Foto roh an den Schreibweg (POST /<reise>/bild_hochladen) -> (Code, Antwort für die Seite). vorhanden: Das Foto mit
    dieser Kennung war schon da (#776)."""
    meta = json.dumps({"zu": zu, "person": person.get("schluessel"), "name": person.get("name"),
                       **({"kennung": kennung} if kennung else {})}, ensure_ascii=True)
    code, a = an_schreibweg(f"{reise}/bild_hochladen", inhalt, {"Content-Type": "application/octet-stream", "X-Frieda-Bild": meta})
    return (201, {"ok": True, "id": a.get("id"), **({"vorhanden": True} if a.get("vorhanden") else {})}) if code == 200 else (code, a)


def veroeffentlichte_daten(reise):
    try:
        return json.loads((seiten() / reise / "daten.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def ding_name(daten, zu):
    """Name eines Dings der veröffentlichten Seite (Orte, Strecken, Unterkünfte, Aufenthalte, Tage) oder die Kennung."""
    for menge in ((daten.get("route") or {}).values() if isinstance(daten.get("route"), dict) else ()):
        x = menge.get(zu) if isinstance(menge, dict) else None
        if isinstance(x, dict) and (x.get("name") or x.get("titel")):
            return str(x.get("name") or x.get("titel"))
    return zu


# Skript der Link-Seite. fotos (#776): Prüfsumme -> {kennung, da}. Angekommene gehen nicht noch einmal hinaus, abgebrochene mit derselben
# Kennung. Nach 200 s bricht die Anfrage ab: Der Dienst wartet selbst bis 180 s auf den Schreibweg.
HOCHLADEN_SKRIPT = """const T = JSON.parse(document.getElementById("texte").textContent);
const liste = document.getElementById("liste"), rest = document.getElementById("rest"), wahl = document.getElementById("wahl");
let k = T.rest_fotos;
const restZeigen = () => { const m = Math.max(0, Math.ceil((T.ablauf * 1000 - Date.now()) / 60000));
  rest.textContent = T.rest.replace("{m}", m).replace("{k}", k).replace("{max}", T.max); };
restZeigen(); setInterval(restZeigen, 30000);
const fotos = new Map(), hex = bytes => Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
async function hochladen(f) {
  const bytes = await f.arrayBuffer();
  const id = crypto.subtle ? hex(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))) : [f.name, f.size, f.lastModified].join("|");
  if (!fotos.has(id)) fotos.set(id, {kennung: hex(crypto.getRandomValues(new Uint8Array(16))), da: false});
  const foto = fotos.get(id);
  if (foto.da) return {ok: true, a: {rest: k}};
  const c = new AbortController(), uhr = setTimeout(() => c.abort(), 200000);
  try {
    const r = await fetch(location.pathname, {method: "POST", body: bytes, signal: c.signal,
      headers: {"Content-Type": "application/octet-stream", "X-Frieda-Kennung": foto.kennung}});
    const text = await r.text();
    foto.da = r.ok;
    let a = {};
    try { a = JSON.parse(text); } catch (e) {}
    return {ok: r.ok, status: r.status, a};
  } finally { clearTimeout(uhr); }
}
wahl.addEventListener("change", async () => {
  wahl.disabled = true;
  for (const f of [...wahl.files]) {
    const z = document.createElement("li"); z.textContent = f.name + " · " + T.laeuft; liste.append(z);
    try {
      const {ok, status, a} = await hochladen(f);
      if (ok) { k = typeof a.rest === "number" ? a.rest : Math.max(0, k - 1); z.textContent = f.name + " · " + T.fertig; }
      else { z.textContent = f.name + " · " + (a.fehler || status); }
    } catch (e) { z.textContent = f.name + " · " + T.keine_verbindung; }
    restZeigen();
  }
  wahl.value = "";
  wahl.disabled = false;
});
"""
HOCHLADEN_STIL = ("body{font-family:system-ui,sans-serif;max-width:36rem;margin:2rem auto;padding:0 1rem;line-height:1.45}"
                  "label.knopf{display:inline-block;padding:.6rem 1rem;border-radius:.5rem;background:#2f5d50;color:#fff;cursor:pointer}"
                  "input[type=file]{position:absolute;left:-9999px}.klein{font-size:.9rem;color:#555}ul{padding-left:1.2rem}")


def hochladen_seite(sprache, z=None, abgelaufen=False):
    """HTML der Seite hinter dem Hochlade-Link -> (bytes, nonce). Ohne Adresse der Reiseseite, ohne fremde Ressourcen."""
    import html as h
    nonce = secrets.token_urlsafe(16)

    def tx(k, **w):
        return h.escape(texte.t(sprache, k, **w))
    if abgelaufen:
        rumpf = f"<h1>{tx('hochladen.abgelaufen_titel')}</h1><p>{tx('hochladen.abgelaufen')}</p>"
        titel = texte.t(sprache, "hochladen.abgelaufen_titel")
        skript = ""
    else:
        d = veroeffentlichte_daten(z["reise"])
        reise_titel = str((d.get("reise") or {}).get("titel") or z["reise"])
        zu = z.get("zu") or "reise"
        ding = texte.t(sprache, "inhalt.bild.ganze_reise") if zu == "reise" else ding_name(d, zu)
        name = next((p.get("name") for p in ((d.get("reise") or {}).get("personen") or [])
                     if isinstance(p, dict) and p.get("schluessel") == z["person"]), None) or (konten.konto(z["konto"]) or {}).get("name") or ""
        werte = {"laeuft": texte.t(sprache, "hochladen.laeuft"), "fertig": texte.t(sprache, "hochladen.fertig"),
                 "keine_verbindung": texte.t(sprache, "seite.fehler.keine_verbindung"),
                 "rest": texte.t(sprache, "hochladen.rest"), "max": konten.HOCHLADELINK_FOTOS, "rest_fotos": z["rest"],
                 "ablauf": z["ablauf"]}
        daten_json = json.dumps(werte, ensure_ascii=False).replace("<", "\\u003c")
        rumpf = (f"<h1>{tx('hochladen.titel', reise=reise_titel)}</h1><p>{tx('hochladen.zu', ding=ding, name=name)}</p>"
                 f"<p>{tx('hochladen.erklaerung', minuten=konten.HOCHLADELINK_MINUTEN, max=konten.HOCHLADELINK_FOTOS)}</p>"
                 f"<p>{tx('seite.bild.hinweis_personen')}</p><p class=\"klein\">{tx('seite.bild.hinweis_metadaten')}</p>"
                 f"<p><label class=\"knopf\" for=\"wahl\">{tx('hochladen.auswaehlen')}</label>"
                 f"<input id=\"wahl\" type=\"file\" accept=\"image/jpeg,image/png,image/webp,image/heic,image/heif,.heic,.heif\" multiple></p>"
                 f"<ul id=\"liste\"></ul><p class=\"klein\" id=\"rest\"></p>"
                 f"<script type=\"application/json\" id=\"texte\">{daten_json}</script>")
        titel = texte.t(sprache, "hochladen.seitentitel")
        skript = f"<script nonce=\"{nonce}\">{HOCHLADEN_SKRIPT}</script>"
    seite = (f"<!doctype html><html lang=\"{h.escape(sprache)}\"><head><meta charset=\"utf-8\">"
             f"<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"><meta name=\"robots\" content=\"noindex\">"
             f"<title>{h.escape(titel)}</title><style nonce=\"{nonce}\">{HOCHLADEN_STIL}</style></head>"
             f"<body>{rumpf}{skript}</body></html>")
    return seite.encode("utf-8"), nonce


class Dienst(BaseHTTPRequestHandler):
    server_version = "Rueckmeldungen"
    sys_version = ""

    def _antwort(self, code, obj):
        if isinstance(obj, dict) and isinstance(obj.get("fehler"), texte.Satz) and obj["fehler"].schluessel:
            # Schlüssel und Werte neben dem deutschen Satz: Seite und Konnektor sagen ihn in der Sprache der Person (ADR-0006, Punkt 6)
            obj = {**obj, "fehler_code": obj["fehler"].schluessel, "werte": obj["fehler"].werte}
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _teile(self):
        """/<reise>/<was>[/<id>] -> (ordner, was, id) oder None"""
        teile = self.path.split("?", 1)[0].strip("/").split("/")
        if len(teile) not in (2, 3):
            return None
        o = ordner(teile[0])
        if o is None:
            return None
        return o, teile[1], teile[2] if len(teile) == 3 else None

    def _datei(self, b, pfad):
        """Einen Beleg ausliefern (zum Ansehen im Browser; der Name steht im Content-Disposition)."""
        try:
            daten = pfad.read_bytes()
        except OSError:
            return self._antwort(404, {"fehler": texte.satz("dienst._datei.1")})
        self.send_response(200)
        self.send_header("Content-Type", b["typ"])
        self.send_header("Content-Length", str(len(daten)))
        self.send_header("Content-Disposition", "inline; filename*=UTF-8''" + urllib.parse.quote(b["name"]))
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(daten)

    def _kalender(self, o):
        """Kalender der Reise als Datei (#77, engine/kalender.py), ganz oder für ein Ding (?id=T-…/U-…/A-…/E-…/B-…/AG-…).
        Das Abo über alle Reisen einer Person liefert der Konnektor (Mein Konto)."""
        import kalender
        try:
            daten = json.loads((seiten() / o.name / "daten.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return self._antwort(503, {"fehler": texte.satz("dienst._kalender.1")})
        nur = (self._query().get("id") or [None])[0]
        if nur is not None and not ZIEL_MUSTER.match(nur):
            return self._antwort(400, {"fehler": texte.satz("dienst.pruefen.4")})
        text = kalender.ics(daten, o.name, aufgaben(o), nur=nur)
        if text is None:
            return self._antwort(404, {"fehler": texte.satz("dienst._kalender.2")})
        body = text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/calendar; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Disposition", f'attachment; filename="{o.name}{"-" + nur if nur else ""}.ics"')
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _query(self):
        return urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}

    def _ist_link(self):
        return self.path.split("?", 1)[0].startswith("/hochladen/")

    def _link_mit_token(self):
        """Genau /hochladen/<token>: der einzige Ort mit Köpfen für Anfragen zwischen Ursprüngen (Versuch #583, Oberfläche im
        Chat in der Sandbox des Clients). Ohne Anmeldedaten: Das Geheimnis ist der Token im Pfad, nie ein Cookie."""
        teile = self.path.split("?", 1)[0].strip("/").split("/")
        return len(teile) == 2 and teile[0] == "hochladen" and bool(teile[1])

    def end_headers(self):
        if self.command in ("POST", "OPTIONS") and self._link_mit_token():
            self.send_header("Access-Control-Allow-Origin", "*")
        # Schutz vor Einbettung auf jeder Antwort (#779); weitere Richtlinien der Seite gelten zusätzlich
        # (nur wo die Seite keine eigene Richtlinie schickt; sie enthält dann selbst frame-ancestors)
        if not any(z.lower().startswith(b"content-security-policy:") for z in getattr(self, "_headers_buffer", [])):
            self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        self.send_header("X-Frame-Options", "DENY")
        super().end_headers()

    def do_OPTIONS(self):
        """Vorabfrage des Browsers für POST /hochladen/<token>, ohne Schreibwirkung; alle anderen Orte wie bisher (501)."""
        if not self._link_mit_token():
            return self.send_error(501, "Unsupported method ('OPTIONS')")
        self.send_response(204)
        self.send_header("Access-Control-Allow-Methods", "POST")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Frieda-Kennung")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        if self._ist_link():   # Hochlade-Link aus dem Chat (#582)
            return self._link("GET")
        t = self._teile()
        if t and t[1] == "belege":
            # Belege (#76): Liste oder Datei, nur was die Person sehen darf
            o, _, did = t
            z = zustand(o.name)
            q = self._query()
            name, rolle = seher(wer_ist(self.headers, o.name, z, lesen=True), z, (q.get("name") or [None])[0])
            if did is None:
                return self._antwort(200, bl.liste(o, name, rolle, (q.get("buchung") or [None])[0]))
            b = bl.finden(o, did)
            if b is None or not bl.darf_abrufen(b, name, rolle):
                return self._antwort(404, {"fehler": texte.satz("dienst.do_get.1")})
            return self._datei(b, bl.datei_pfad(o, b))
        if not t or t[2] is not None:
            return self._antwort(404, {"fehler": texte.satz("dienst.do_get.2")})
        o, was, _ = t
        if was == "kalender.ics":
            return self._kalender(o)
        if was == "gesund":
            ok = os.access(o, os.W_OK)
            return self._antwort(200 if ok else 503, {"gesund": ok})
        if was == "aufgaben":
            return self._antwort(200, aufgaben(o))
        if was == "push":
            return self._antwort(200, {"schluessel": konten.push_schluessel("vapid_oeffentlich")})
        if was == "aktualisieren":
            return self._antwort(200, {"darf": darf_anstossen(wer_ist(self.headers, o.name, lesen=True)), **anstoss_stand()})
        if was == "release-vergleich":
            q = self._query()
            v = release_vergleich((q.get("repo") or [""])[0], (q.get("commit") or [""])[0])
            return self._antwort(200, v) if v else self._antwort(502, {"fehler": texte.satz("dienst.release.vergleich")})
        if was == "stand":
            st = reisestand.lesen(o.name)
            ident = wer_ist(self.headers, o.name, lesen=True)
            if not (ident["art"] == "dienst" or (ident["art"] == "konto" and ident["person"])):
                st["grund"] = None   # der Wortlaut eines Baufehlers (kann Pfade enthalten) nur für Angemeldete der Reise
            return self._antwort(200, st)
        if was == "brett":
            return self._antwort(200, brett(o, zustand(o.name)))
        if was == "packstand":
            return self._antwort(200, packstand_lesen(o))
        if was == "ich":
            z = zustand(o.name)
            i = wer_ist(self.headers, o.name, z, lesen=True)
            k = i.get("konto") if i["art"] == "konto" else None
            p = i.get("person") if k else None
            if p:
                neue_reise_gesehen(k, o.name)
            gelesen = konten.gelesen(k["id"]) if p else set()
            return self._antwort(200, {
                "basis": konten.basis(),
                # sprache: angemeldet folgt die Seite der Sprache des Kontos (#188)
                "konto": {"name": k["name"], "email": k["email"], "sprache": k["sprache"]} if k else None,
                "person": {f: p.get(f) for f in ("schluessel", "name", "rolle")} if p else None,
                # Meldungen an die Person in dieser Reise (#21 Stufe 1): die Seite zeigt die ungelesenen als Hinweis, auch
                # offline; gelesen ist der Stand des Kontos (#407)
                # art, status_bei, status_ziel: ein Statushinweis bekommt auf der Seite einen Knopf zum Umstellen (#513)
                "meldungen": [{f: m.get(f) for f in ("id", "erstellt", "text", "art", "status_bei", "status_ziel")}
                              | {"gelesen": m.get("id") in gelesen}
                              for m in meldungen_der_person(o.name, p.get("name"), z)] if p else []})
        if was != "rueckmeldungen":
            return self._antwort(404, {"fehler": texte.satz("dienst.do_get.2")})
        self._antwort(200, eintraege(o))

    def _json(self):
        """Body als JSON -> (objekt, None) oder (None, True) nach gesendeter Fehlerantwort."""
        try:
            laenge = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            laenge = 0
        if laenge <= 0 or laenge > MAX_BODY:
            self._antwort(413, {"fehler": texte.satz("dienst._json.1")})
            return None, True
        try:
            return json.loads(self.rfile.read(laenge).decode("utf-8")), None
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._antwort(400, {"fehler": texte.satz("dienst._json.2")})
            return None, True

    do_HEAD = do_GET    # Kopf wie bei GET ohne Inhalt (Kalenderdatei, Belege); sonst antwortet der Server 501

    def do_PATCH(self):
        t = self._teile()
        if t and t[1] == "belege":
            # Beleg (#76): Sichtbarkeit (Organisator:in) oder zurückziehen (wer hochlud, Organisator:in)
            o, _, did = t
            if bl.finden(o, did or "") is None:
                return self._antwort(404, {"fehler": texte.satz("dienst.do_patch.1")})
            roh, fehlt = self._json()
            if fehlt:
                return
            if not isinstance(roh, dict):
                return self._antwort(400, {"fehler": texte.satz("dienst.pruefen.1")})
            z = zustand(o.name)
            ident = wer_ist(self.headers, o.name, z)
            name, nein = name_fuer(ident, z, roh.get("name"))
            if nein:
                return self._antwort(nein[0], {"fehler": nein[1]})
            if ident["art"] == "seite":   # eingetippter Name genügt für Belege nicht (sie sind sensibel)
                return self._antwort(401, {"fehler": texte.satz("dienst.do_patch.2")})
            _, rolle = seher(ident, z, name)
            with _sperre:
                b, nein = bl.aendern(o, did, roh, name, rolle)
            return self._antwort(nein[0], {"fehler": nein[1]}) if nein else self._antwort(200, b)
        if t and t[1] == "packstand" and (t[2] is None or GID_MUSTER.match(t[2])):
            # Packstand (ADR-0010): {name, gepackt: {G-ID: bool}} für mehrere Gegenstände, oder .../packstand/<G-ID> mit {name, gepackt: bool}
            roh, fehlt = self._json()
            if fehlt:
                return
            if not isinstance(roh, dict):
                return self._antwort(400, {"fehler": texte.satz("dienst.pruefen.1")})
            if t[2] is not None and isinstance(roh.get("gepackt"), bool):
                roh = {**roh, "gepackt": {t[2]: roh["gepackt"]}}
            z = zustand(t[0].name)
            name, nein = name_fuer(wer_ist(self.headers, t[0].name, z), z, roh.get("name"))
            if nein:
                return self._antwort(nein[0], {"fehler": nein[1]})
            with _sperre:
                if gedrosselt(t[0]):
                    return self._antwort(429, {"fehler": texte.satz("dienst.do_patch.5")})
                stand, fehler, code = packstand_aendern(t[0], {**roh, "name": name}, z)
            return self._antwort(code, {"fehler": fehler} if fehler else stand)
        wunsch = bool(t) and t[1] == "rueckmeldungen" and bool(RID_MUSTER.match(t[2] or ""))
        erledigen = bool(t) and t[1] == "rueckmeldungen" and bool(AID_MUSTER.match(t[2] or ""))
        if not t or not (wunsch or erledigen) and (t[1] != "aufgaben" or not AG_MUSTER.match(t[2] or "")):
            return self._antwort(404, {"fehler": texte.satz("dienst.do_get.2")})
        roh, fehlt = self._json()
        if fehlt:
            return
        if not isinstance(roh, dict):
            return self._antwort(400, {"fehler": texte.satz("dienst.pruefen.1")})
        z = zustand(t[0].name)
        ident = wer_ist(self.headers, t[0].name, z)
        if erledigen or (wunsch and "status" in roh):
            # Status setzen (O-3, rueckmeldung_erledigen): nur der Konnektor, der die Organisator:in erkannt hat
            if ident["art"] != "dienst":
                return self._antwort(403, {"fehler": texte.satz("dienst.do_patch.3")})
            kommentar = str(roh.get("kommentar") or "").strip()[:textform.laenge("rueckmeldung.kommentar")]
            with _sperre:
                e, fehler = status_setzen(t[0], t[2], str(roh.get("status") or ""), kommentar, roh.get("name"))
            return self._antwort(400 if fehler else 200, {"fehler": fehler} if fehler else {"id": t[2], **e})
        name, nein = name_fuer(ident, z, roh.get("name"))
        if nein:
            return self._antwort(nein[0], {"fehler": nein[1]})
        roh = {**roh, "name": name}
        if wunsch:
            # Wunsch-Brett: Rechte, Kontingent und Status prüft wunsch_aendern (auch für den Konnektor). Einplanen ist eine
            # Entscheidung: nur der Konnektor (Person erkannt) oder eine angemeldete Person, die die Reise bestimmt; ein
            # eingetippter Name genügt nicht.
            bestimmt = ident["art"] == "konto" and (ident["person"] or {}).get("rolle") == "organisator"
            if "eingeplant" in roh and ident["art"] != "dienst" and not bestimmt:
                return self._antwort(403, {"fehler": texte.satz("dienst.do_patch.4")})
            # Rolle für das Einplanen vor der Sperre abfragen (HTTP bis 60 s, #552): ein langsamer Schreibweg hält sonst jedes
            # andere Schreiben auf
            vorab = rolle_vorab(t[0].name, wer(roh)[0]) if z is not None and "eingeplant" in roh and wer(roh)[0] else None
            with _sperre:
                if gedrosselt(t[0]):
                    return self._antwort(429, {"fehler": texte.satz("dienst.do_patch.5")})
                w, fehler, code = wunsch_aendern(t[0], t[2], roh, z, vorab)
            return self._antwort(code, {"fehler": fehler} if fehler else w)
        if (nein := schreibrecht(t[0].name, "aufgabe", roh.get("name"))):
            return self._antwort(403, {"fehler": nein})
        with _sperre:
            if gedrosselt(t[0]):
                return self._antwort(429, {"fehler": texte.satz("dienst.do_patch.5")})
            a, fehler, code = aufgabe_aendern(t[0], t[2], roh)
        self._antwort(code, {"fehler": fehler} if fehler else a)

    def _beleg_hochladen(self, o, bid):
        """POST /<reise>/belege/<B-id>: Body ist die Datei (#76). Rolle wie beim Eintragen einer Buchung (Aktion buchung)."""
        # Die Buchung muss es geben: auf der veröffentlichten Seite, oder der Konnektor hat sie gerade im Repo geprüft
        # (Schreibweg GET /<reise>/buchung/<B-id>; Issue #135: Beleg sofort nach dem Anlegen, vor dem Veröffentlichen)
        im_repo = self.headers.get("X-Frieda-Buchung") == "im-repo" and hmac_gleich(self.headers.get("X-Frieda-Dienst", ""), konten.dienst_geheimnis())
        if not bl.BID_MUSTER.match(bid or "") or not (buchung_bekannt(o.name, bid) or im_repo):
            return self._antwort(404, {"fehler": texte.satz("dienst._beleg_hochladen.1", bid=bid)})
        try:
            laenge = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            laenge = 0
        if laenge <= 0:
            return self._antwort(400, {"fehler": texte.satz("dienst._beleg_hochladen.2")})
        if laenge > bl.MAX_DATEI:
            # Etwas zu große Dateien lesen und verwerfen, damit der Browser die Antwort noch bekommt; nginx begrenzt den
            # Body vorher (client_max_body_size), ganz große Anfragen werden ungelesen beendet
            if laenge <= 2 * bl.MAX_DATEI:
                self.rfile.read(laenge)
            else:
                self.close_connection = True
            return self._antwort(413, {"fehler": texte.satz("dienst._beleg_hochladen.3", w1=bl.MAX_DATEI // 1024 // 1024)})
        z = zustand(o.name)
        ident = wer_ist(self.headers, o.name, z)
        name, nein = name_fuer(ident, z, (self._query().get("name") or [None])[0])
        if nein:
            self.close_connection = True
            return self._antwort(nein[0], {"fehler": nein[1]})
        if ident["art"] == "seite":   # Belege nur angemeldet (Product Owner 29.10.2026): ein eingetippter Name trägt „nur für dich
            self.close_connection = True   # und Organisator:innen sichtbar“ nicht, auch nicht bei der Übergangsregel
            return self._antwort(401, {"fehler": texte.satz("dienst._beleg_hochladen.4")})
        if not name:
            self.close_connection = True
            return self._antwort(400, {"fehler": texte.satz("dienst._beleg_hochladen.5")})
        if (nein := schreibrecht(o.name, "buchung", name)):
            self.close_connection = True
            return self._antwort(403, {"fehler": nein})
        daten = self.rfile.read(laenge)
        dateiname = urllib.parse.unquote(self.headers.get("X-Frieda-Datei", ""))
        kennung = kennung_aus(self.headers)
        with _sperre:
            if (b := zur_kennung(bl.lesen(o)["belege"], "wer", name, kennung)):
                return self._antwort(200, b)
            if gedrosselt(o):
                return self._antwort(429, {"fehler": texte.satz("dienst.do_patch.5")})
            b, nein = bl.ablegen(o, bid, name, dateiname, daten, kennung)
        return self._antwort(nein[0], {"fehler": nein[1]}) if nein else self._antwort(201, b)

    def _foto_lesen(self):
        """Body eines Fotos (#582) -> Bytes, oder None nach gesendeter Ablehnung (leer 400, zu groß 413: etwas zu große Bodies
        werden gelesen und verworfen, damit die Antwort ankommt; ganz große ungelesen beendet; falsches Format 415)."""
        import bilder
        try:
            laenge = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            laenge = 0
        if laenge <= 0:
            self._antwort(400, {"fehler": texte.satz("bild.abgelehnt.format")})
            return None
        if laenge > bilder.MAX_EIGEN:
            if laenge <= 2 * bilder.MAX_EIGEN:
                self.rfile.read(laenge)
            else:
                self.close_connection = True
            self._antwort(413, {"fehler": texte.satz("bild.abgelehnt.foto_zu_gross", mb=bilder.MAX_EIGEN // 1024 // 1024)})
            return None
        daten = self.rfile.read(laenge)
        if bl.typ_erkennen(daten) not in bilder.EIGEN_TYPEN:
            self._antwort(415, {"fehler": texte.satz("bild.abgelehnt.format")})
            return None
        return daten

    def _angemeldete_person(self, o, z):
        """Angemeldetes Mitglied der Reise (Cookie und Origin) -> Person, oder None nach gesendeter Ablehnung (ohne
        Anmeldung 401, fremde Herkunft oder kein Mitglied 403). Ein Hochlade-Link oder das Dienst-Geheimnis zählen hier nicht."""
        ident = wer_ist(self.headers, o.name, z)
        if ident["art"] == "dienst":
            ident = {"art": "seite"}
        if ident["art"] in ("seite", "fremd") or not (ident["art"] == "konto" and ident.get("person")):
            self.close_connection = True
            code = 401 if ident["art"] == "seite" else 403
            self._antwort(code, {"fehler": texte.satz("bild.abgelehnt.anmelden" if code == 401 else "dienst.anfrage.1"
                                                      if ident["art"] == "fremd" else "dienst.anfrage.2")})
            return None
        return ident["person"]

    def _bild_hochladen(self, o):
        """POST /<reise>/bilder?zu=<ID>: eigenes Foto von der Reiseseite (#582)."""
        zu = (self._query().get("zu") or ["reise"])[0]
        if not BILD_ZIEL.match(zu or ""):
            return self._antwort(400, {"fehler": texte.satz("dienst.pruefen.4")})
        z = zustand(o.name)
        p = self._angemeldete_person(o, z)
        if p is None:
            return None
        if (nein := bild_rolle(o.name, p, z)):
            self.close_connection = True
            return self._antwort(nein[0], {"fehler": nein[1]})
        daten = self._foto_lesen()
        if daten is None:
            return None
        with _sperre:
            if gedrosselt_je(f"{o.name}/bilder/{p.get('schluessel')}"):
                return self._antwort(429, {"fehler": texte.satz("bild.abgelehnt.zu_viele")})
        code, a = bild_weiterleiten(o.name, p, zu, daten, kennung_aus(self.headers))
        return self._antwort(code, a)

    def _bild_entfernen(self, o, bid):
        """DELETE /<reise>/bilder/<BI-id>: eigenes Foto endgültig entfernen (#582), nur angemeldet; Besitz oder Organisator:in
        prüft der Schreibweg (Werkzeug bild_entfernen) mit reise.yaml des aktuellen Stands."""
        if not BILD_ID.match(bid or ""):
            return self._antwort(404, {"fehler": texte.satz("dienst.do_get.2")})
        z = zustand(o.name)
        p = self._angemeldete_person(o, z)
        if p is None:
            return None
        if (nein := bild_rolle(o.name, p, z)):
            return self._antwort(nein[0], {"fehler": nein[1]})
        with _sperre:
            if gedrosselt_je(f"{o.name}/bilder/{p.get('schluessel')}"):
                return self._antwort(429, {"fehler": texte.satz("bild.abgelehnt.zu_viele")})
        anfrage = {"person": p.get("schluessel"), "name": p.get("name"), "args": {"ziel": bid}}
        code, a = an_schreibweg(f"{o.name}/bild_entfernen", json.dumps(anfrage, ensure_ascii=False).encode("utf-8"),
                                {"Content-Type": "application/json"})
        for k in [k for k, (reise, f) in list(_link_fertig.items()) if code == 200 and (reise, f["id"]) == (o.name, bid)]:
            _link_fertig.pop(k, None)   # ein entferntes Foto meldet auch der Hochlade-Link nicht mehr als angekommen (#776)
        return self._antwort(code, {"ok": True, "entfernt": bid} if code == 200 else a)

    def _seite_senden(self, code, body, nonce):
        """HTML der Link-Seite mit eigener CSP (nur eigene Adresse, Skript und Stil mit Nonce) und ohne Referrer."""
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; "
                         "connect-src 'self'; img-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Robots-Tag", "noindex, nofollow")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _link(self, methode):
        """/hochladen/<token> (#582): GET die Seite, POST ein Foto. Abgelaufen, aufgebraucht, unbekannt, Person nicht mehr
        Mitglied: immer dieselbe Antwort (410, hochladen.abgelaufen). Der Token ist keine Sitzung: nichts sonst geht damit."""
        teile = self.path.split("?", 1)[0].strip("/").split("/")
        if len(teile) != 2 or methode not in ("GET", "POST"):
            return self._antwort(404, {"fehler": texte.satz("dienst.do_get.2")})
        token = teile[1]
        sprache = texte.aus_header(self.headers.get("Accept-Language"))
        if methode == "GET":
            z = konten.hochladelink_pruefen(token)
            z = z if z and konten.mitglied(z["konto"], z["reise"]) == z["person"] else None
            return self._seite_senden(200 if z else 410, *hochladen_seite(sprache, z, abgelaufen=not z))
        # Erst Drosselung (je Adresse und je Link) und Link prüfen, dann den Body lesen: ein ungültiger Link kostet kein Einlesen.
        # Wer ungelesen abgelehnt wird, bekommt die Antwort und eine geschlossene Verbindung.
        abgelaufen = 410, {"fehler": texte.satz("hochladen.abgelaufen")}
        with _sperre:
            ip = self.headers.get("X-Real-IP") or self.client_address[0]
            link = hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()[:32]
            if gedrosselt_je(f"hochladen/{ip}") or gedrosselt_je(f"hochladen/link/{link}"):
                self.close_connection = True
                return self._antwort(429, {"fehler": texte.satz("bild.abgelehnt.zu_viele")})
        z = konten.hochladelink_pruefen(token)
        if not z and (a := _link_fertig.get((link, kennung_aus(self.headers)))):   # Wiederholung, der Link ist aufgebraucht (#776)
            return None if self._foto_lesen() is None else self._antwort(201, a[1])
        if not z or konten.mitglied(z["konto"], z["reise"]) != z["person"]:
            self.close_connection = True
            return self._antwort(*abgelaufen)
        daten = self._foto_lesen()
        if daten is None:
            return None
        kennung = kennung_aus(self.headers)
        z = konten.hochladelink_nehmen(token)
        if not z or konten.mitglied(z["konto"], z["reise"]) != z["person"] or ordner(z["reise"]) is None:
            return self._antwort(*abgelaufen)
        zr = zustand(z["reise"])
        p = next((x for x in (zr or {}).get("personen") or [] if x.get("schluessel") == z["person"]), None)
        nein = (403, texte.satz("bild.abgelehnt.rolle_hochladen")) if p is None else bild_rolle(z["reise"], p, zr)
        if nein:
            konten.hochladelink_zurueckgeben(token)
            return self._antwort(nein[0], {"fehler": nein[1]})
        code, a = bild_weiterleiten(z["reise"], p, z.get("zu") or "reise", daten, kennung)
        if code != 201 or a.get("vorhanden"):   # ein schon vorhandenes Foto zählt nicht noch einmal
            konten.hochladelink_zurueckgeben(token)
        if code == 201:
            a["rest"] = z["rest"] - (0 if a.pop("vorhanden", None) else 1)
            if kennung:
                _link_fertig[(link, kennung)] = z["reise"], a
        return self._antwort(code, a)

    def _konto_anfrage(self, o, was):
        """POST push (Gerät für Push-Nachrichten an- oder abmelden), aktualisieren (Anstoß) und gelesen (Meldungen des
        Hinweises „Für dich“, #407): nur angemeldet."""
        roh, fehlt = self._json()
        if fehlt:
            return
        if not isinstance(roh, dict):
            return self._antwort(400, {"fehler": texte.satz("dienst.pruefen.1")})
        ident = wer_ist(self.headers, o.name)
        if ident["art"] == "fremd":
            return self._antwort(403, {"fehler": texte.satz("dienst.anfrage.1")})
        if ident["art"] != "konto":
            return self._antwort(401, {"fehler": texte.satz("dienst.push.anmelden")})
        kid = ident["konto"]["id"]
        if was == "gelesen":     # Hinweis „Für dich“: nur Meldungen an diese Person in dieser Reise (#407)
            p = ident.get("person")
            eigene = {m["id"] for m in meldungen_der_person(o.name, p.get("name"), zustand(o.name))} if p else set()
            ids = [i for i in roh.get("ids") or [] if i in eigene] if isinstance(roh.get("ids"), list) else []
            return self._antwort(200, {"gelesen": konten.gelesen_merken(kid, ids)})
        if was == "aktualisieren":
            if not darf_anstossen(ident):
                return self._antwort(403, {"fehler": texte.satz("dienst.anstoss.recht")})
            with _sperre:
                return self._antwort(200, anstossen(o.name, (ident.get("person") or {}).get("name") or ident["konto"]["name"]))
        if "abmelden" in roh:
            return self._antwort(200, {"entfernt": konten.push_abo_entfernen(kid, str(roh.get("abmelden") or ""))})
        try:
            konten.push_abo_speichern(kid, roh.get("abo"), o.name, roh.get("seite"), roh.get("geraet"), roh.get("zeitzone"))
        except konten.KontoFehler as x:
            return self._antwort(400, {"fehler": texte.satz(x.schluessel)})
        return self._antwort(200, {"an": True})

    def _status(self, o):
        """POST status: eine angemeldete Organisator:in stellt den Status der Reise um (#513)."""
        roh, fehlt = self._json()
        if fehlt:
            return
        if not isinstance(roh, dict) or roh.get("status") not in SEITEN_STATUS:
            return self._antwort(400, {"fehler": texte.satz("dienst.status.unbekannt")})
        z = zustand(o.name)
        ident = wer_ist(self.headers, o.name, z)
        if ident["art"] == "fremd":
            return self._antwort(403, {"fehler": texte.satz("dienst.anfrage.1")})
        if ident["art"] != "konto":
            return self._antwort(401, {"fehler": texte.satz("dienst.anfrage.3")})
        p = ident.get("person")
        if not p or rg.rolle_neu(p.get("rolle")) != "organisator":
            return self._antwort(403, {"fehler": texte.satz("dienst.status.recht")})
        with _sperre:
            if gedrosselt(o):
                return self._antwort(429, {"fehler": texte.satz("dienst.do_patch.5")})
        code, antwort = reise_status_setzen(o.name, p, roh["status"], (z or {}).get("sprache") or texte.VORGABE_REISE)
        return self._antwort(code, antwort)

    def do_POST(self):
        if self._ist_link():   # Hochlade-Link aus dem Chat (#582)
            return self._link("POST")
        t = self._teile()
        if t and t[1] == "bilder" and t[2] is None:   # eigenes Foto von der Reiseseite (#582)
            return self._bild_hochladen(t[0])
        if t and t[1] == "status" and t[2] is None:
            return self._status(t[0])
        if t and t[1] == "belege" and t[2]:
            return self._beleg_hochladen(t[0], t[2])
        if t and t[1] in ("push", "aktualisieren", "gelesen") and t[2] is None:
            return self._konto_anfrage(t[0], t[1])
        if not t or t[1] not in ("rueckmeldungen", "aufgaben") or t[2] is not None:
            return self._antwort(404, {"fehler": texte.satz("dienst.do_get.2")})
        o = t[0]
        roh, fehlt = self._json()
        if fehlt:
            return
        if not isinstance(roh, dict):
            return self._antwort(400, {"fehler": texte.satz("dienst.pruefen.1")})
        name, nein = name_fuer(wer_ist(self.headers, o.name), zustand(o.name), roh.get("name"))
        if nein:
            return self._antwort(nein[0], {"fehler": nein[1]})
        roh = {**roh, "name": name}
        if t[1] == "aufgaben":
            if (nein := schreibrecht(o.name, "aufgabe", roh.get("name"))):
                return self._antwort(403, {"fehler": nein})
            kennung = kennung_aus(self.headers)
            with _sperre:
                if (a := zur_kennung(aufgaben(o), "erstellt_von", name, kennung)):
                    return self._antwort(200, a)
                if gedrosselt(o):
                    return self._antwort(429, {"fehler": texte.satz("dienst.do_patch.5")})
                a, fehler = aufgabe_anlegen(o, roh, kennung)
            return self._antwort(400, {"fehler": fehler}) if fehler else self._antwort(201, a)
        return self._rueckmeldung(o, roh)

    def _rueckmeldung(self, o, roh):
        """POST rueckmeldungen: Rückmeldung oder Wunsch einer erkannten Person (roh["name"]) anlegen."""
        e, fehler = pruefen(roh)
        if fehler:
            return self._antwort(400, {"fehler": fehler})
        if (nein := schreibrecht(o.name, "wunsch" if e["art"] == "Wunsch" else "rueckmeldung", e["name"])):
            return self._antwort(403, {"fehler": nein})
        if (kennung := kennung_aus(self.headers)):
            e["kennung"] = kennung
        with _sperre:
            if (alt := zur_kennung(eintraege(o), "name", e["name"], kennung)):
                return self._antwort(200, alt)
            grenze = (datetime.datetime.now(datetime.timezone.utc)
                      - datetime.timedelta(seconds=DOPPELT_SEKUNDEN)).isoformat(timespec="seconds")
            # Schutz nach Inhalt nur für Seiten ohne Kennung (von vor #776): Wer eine Kennung trägt, ist eine eigene Eingabe, auch mit
            # gleichem Text wie die davor (#781)
            for alt in eintraege(o) if not kennung else ():
                if alt.get("erstellt", "") < grenze:
                    break
                if all(alt.get(k, "") == e.get(k, "") for k in INHALT):
                    return self._antwort(200, alt)
            if e["art"] == "Wunsch" and (nein := wunsch_annehmen(o, zustand(o.name), e["name"])):
                return self._antwort(409, {"fehler": nein})
            if gedrosselt(o):
                return self._antwort(429, {"fehler": texte.satz("dienst.do_post.1")})
            with (o / "eingang.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
        self._antwort(201, {**e, "status": "neu", "kommentar": ""})

    def do_DELETE(self):
        if self._ist_link():   # der Hochlade-Link erlaubt nur GET und POST (#582)
            return self._link("DELETE")
        t = self._teile()
        if t and t[1] == "bilder" and t[2]:   # eigenes Foto entfernen (#582)
            return self._bild_entfernen(t[0], t[2])
        if not t or t[1] != "rueckmeldungen" or not RID_MUSTER.match(t[2] or ""):
            return self._antwort(404, {"fehler": texte.satz("dienst.do_get.2")})
        o, _, rid = t
        z = zustand(o.name)
        ident = wer_ist(self.headers, o.name, z)
        ich, nein = name_fuer(ident, z, None)
        if nein:
            return self._antwort(nein[0], {"fehler": nein[1]})
        if z and rg.verhalten(z["status"])["schreiben"] == "nichts":
            return self._antwort(403, {"fehler": texte.satz("dienst.do_delete.1")})
        with _sperre:
            eingang = o / "eingang.jsonl"
            if not eingang.exists():
                return self._antwort(404, {"fehler": texte.satz("dienst.aufgabe_aendern.2")})
            if status_lesen(o).get(rid, {}).get("status", "neu") != "neu":
                return self._antwort(409, {"fehler": texte.satz("dienst.do_delete.2")})
            if any((brett_lesen(o).get(rid) or {}).get(f) for f in ("erlebt", "eingeplant")):
                return self._antwort(409, {"fehler": texte.satz("dienst.do_delete.3")})
            zeilen = eingang.read_text(encoding="utf-8").splitlines(keepends=True)
            rest, weg = [], None
            for z in zeilen:
                try:
                    e = json.loads(z)
                    if e.get("id") == rid:
                        weg = e
                        continue
                except json.JSONDecodeError:
                    pass
                rest.append(z)
            if weg is None:
                return self._antwort(404, {"fehler": texte.satz("dienst.aufgabe_aendern.2")})
            if ident["art"] == "konto" and str(weg.get("name", "")).casefold() != (ich or "").casefold():
                return self._antwort(403, {"fehler": texte.satz("dienst.do_delete.4")})
            # Zurückziehen ist Schreiben: dieselbe Prüfung wie beim Absenden (Rolle des Absenders, Baustein, Status)
            if (nein := schreibrecht(o.name, "wunsch" if weg.get("art") == "Wunsch" else "rueckmeldung", weg.get("name"))):
                return self._antwort(403, {"fehler": nein})
            schreiben(eingang, "".join(rest))
        self._antwort(200, {"geloescht": rid})

    def log_message(self, fmt, *args):
        # Nur Methode und Ergebnis protokollieren, keine Inhalte
        sys.stderr.write(f"{self.command} {args[1] if len(args) > 1 else ''}\n")


def dienst():
    host = os.environ.get("RM_HOST", "127.0.0.1")
    port = int(os.environ.get("RM_PORT", "8771"))
    print(f"Feedback service on {host}:{port}, store {ablage()}", flush=True)
    ThreadingHTTPServer((host, port), Dienst).serve_forever()


def titel_zu(reise):
    """ID -> Titel aus der zuletzt gebauten Seite, damit die Liste lesbar ist."""
    p = WURZEL / "dist" / reise / "daten.json"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    t = {WUNSCH_ZIEL: "Wunschliste"}
    for a in d.get("abschnitte", []):
        t[a["id"]] = a["titel"]
        for b in a.get("bloecke", []):
            t[b["id"]] = f"{a['titel']} › {b['titel']}"
    for z in d.get("fragen", {}).get("zeilen", []):
        t[z["id"]] = z["zellen"][1] if len(z["zellen"]) > 1 else z["id"]
    r = d.get("route") or {}
    for x in r.get("tage", []):
        t[x["id"]] = f"Tag {x['nr']} ({x['datum']}): {x['titel']}"
    for k, x in (r.get("weitere_tage") or {}).items():
        t[k] = f"Variante: {x['titel']}"
    for k, u in (r.get("unterkuenfte") or {}).items():
        t[k] = u.get("name", k)
    for x in r.get("plaene", []):
        t[x["id"]] = f"{x['kurz']}: {x['titel']}"
    for w in r.get("wahlstellen", []):
        t[w["id"]] = w["titel"]
        for o in w["optionen"]:
            t[o["id"]] = f"{w['titel']} › {o['titel']}"
    return t


def muss_ordner(reise):
    o = ordner_neu() if reise == NEU else ordner(reise)
    if o is None:
        sys.exit(f"Trip “{reise}” accepts no feedback (folder {ablage() / reise} is missing).")
    return o


def liste(reise, alle):
    o = muss_ordner(reise)
    es = [e for e in eintraege(o) + auftraege(o) if alle or e["status"] in ("neu", "konflikt")]
    es.sort(key=lambda e: e.get("erstellt", ""), reverse=True)
    if not es:
        print("No new feedback." if not alle else "No feedback.")
        return
    titel = titel_zu(reise)
    br = brett_lesen(o)
    for e in reversed(es):
        print(f"{e['id']}  {e['erstellt'][:16].replace('T', ' ')} UTC  {e.get('name')}  [{e['status']}]")
        if e.get("art") == "Wunsch":
            b = br.get(e["id"]) or {}
            print(f"  WISH ({b.get('punkte') or 0} points from {e.get('name')}): proposal in plan/wuensche.yaml (bezug, notiz "
                  "with source, option); only organisers schedule it. Points = priority, not a decision."
                  + (" Already scheduled by an organiser." if b.get("eingeplant") else "")
                  + (" Already experienced." if b.get("erlebt") else ""))
        daten = e.get("daten") or {}
        if daten.get("pruefung"):
            print("  CHECK ORDER of the watcher (until 28.10.2026; messages since): changeable details that had to be looked up.")
        elif daten.get("weg") == "direkt":
            print(f"  DECISION by {e.get('name')} in conversation (Claude app, an order until 29.10.2026): already checked.")
        elif daten.get("neue_reise"):
            print(f"  NEW TRIP by {e.get('name')} (Claude app): reisen/{daten['neue_reise']['pfad']}, the write path creates it.")
        elif daten.get("einladung"):
            print(f"  INVITATION by {e.get('name')} (Claude app, an order until 29.10.2026): access and role apply.")
        elif e["art"] == "Auftrag":
            print(f"  CHANGE ORDER by {e.get('name')} (organiser, Claude app, until 29.10.2026) – counts as a decision; "
                  "is entered in the AI client and closed with rueckmeldung_erledigen:")
        if e["status"] == "konflikt":
            print("  CONFLICT: contradicts another decision; none of it applies until the organisers settle it.")
        print(f"  {e['ziel']} ({titel.get(e['ziel'], 'ID not on the page')}) [{e['art']}]:")
        print("    " + e["text"].replace("\n", "\n    "))
        k = e.get("kontext") or {}
        ort = [f"{n} {k[f]}" for f, n in (("ansicht", "view"), ("abschnitt", "section"), ("stand", "trip version")) if k.get(f) is not None]
        if ort:
            print("  Place: " + ", ".join(ort))
        if e.get("quelle"):
            print(f"  Source: {e['quelle']}")
        if e.get("kommentar"):
            print(f"  → {e['kommentar']}")
    print(f"\n{len(es)} feedback item(s).")


def status_setzen(o, rid, status, kommentar, wer=None):
    """Status einer Rückmeldung oder eines Auftrags setzen -> (Eintrag, None) oder (None, Fehler). Aufrufer hält _sperre."""
    if status not in STATUSWERTE:
        return None, texte.satz("dienst.status_setzen.1", w1=', '.join(sorted(STATUSWERTE)))
    if rid not in {e["id"] for e in eintraege(o) + auftraege(o)}:
        return None, texte.satz("dienst.status_setzen.2", rid=rid)
    alle = status_lesen(o)
    alle[rid] = {"status": status, "kommentar": kommentar, "datum": datetime.date.today().isoformat(), **({"wer": wer} if wer else {})}
    schreiben(o / "status.json", json.dumps(alle, ensure_ascii=False, indent=1) + "\n")
    return alle[rid], None


def setze(reise, rid, status, kommentar):
    o = muss_ordner(reise)
    with _sperre:
        _, fehler = status_setzen(o, rid, status, kommentar)
    if fehler:
        sys.exit(fehler)
    print(f"{rid}: {status}" + (f" – {kommentar}" if kommentar else ""))


def dienstordner():
    """Ordner der Dienste neben der Ablage (<Seiten>/_dienst): Stände, Stempel, vorgemerkte Links neuer Reisen."""
    return instanz.dienst()


def aufgaben_text(liste, titel=None, fristen=True, sprache=None):
    """Lesbare Aufgabenliste (Kommandozeile und Konnektor). titel: ID -> Titel. fristen: False vor dem Status „fest“,
    dann steht die Frist da, aber nichts ist überfällig (Verhalten je Status). sprache: Sprache der Person, sonst die des Aufrufs."""
    sprache = sprache or texte.aufruf_sprache()

    def tx(schluessel, **werte):
        return texte.t(sprache, "dienst.aufgaben." + schluessel, **werte)

    heute = datetime.date.today().isoformat()
    z = []
    for a in liste:
        status = tx("status." + a["status"]) if a["status"] in AG_STATUS else a["status"]
        teile = [tx("kopf", w1=a["id"], w2=status)]
        if a.get("prioritaet") and a["prioritaet"] != "normal":
            teile.append(tx("prioritaet", w1=a["prioritaet"]))
        if a.get("frist"):
            teile.append(tx("frist", w1=a["frist"]) + (tx("ueberfaellig") if fristen and a["frist"] < heute and a["status"] in ("offen", "in_arbeit") else ""))
        if a.get("ab"):
            teile.append(tx("ab", w1=a["ab"]))
        if a.get("zustaendig"):
            teile.append(tx("zustaendig", w1=a["zustaendig"]))
        z.append(" · ".join(teile) + f": {a['titel']}")
        if a.get("bezug"):
            z.append(tx("an") + ", ".join(f"{b} ({titel[b]})" if titel and b in titel else b for b in a["bezug"]))
        if a.get("notiz"):
            z.append(tx("notiz") + a["notiz"].replace("\n", " "))
        letzte = a["verlauf"][-1] if a.get("verlauf") else None
        if letzte:
            z.append(tx("zuletzt", w1=letzte["zeit"][:10], w2=letzte["wer"], w3=letzte["was"])
                     + (f": {letzte['kommentar']}" if letzte.get("kommentar") else ""))
    return "\n".join(z)


def ag_sortierung(a):
    """Offene zuerst, darin hoch vor normal vor niedrig, dann nach Frist (ohne Frist zuletzt)."""
    return (AG_STATUS.index(a["status"]) if a["status"] in AG_STATUS else 9,
            AG_PRIO.index(a.get("prioritaet", "normal")) if a.get("prioritaet") in AG_PRIO else 1,
            a.get("frist") or "9999", a["id"])


def aufgaben_liste(reise, alle):
    o = muss_ordner(reise)
    es = sorted((a for a in aufgaben(o) if alle or a["status"] in ("offen", "in_arbeit")), key=ag_sortierung)
    if not es:
        print("No open tasks." if not alle else "No tasks.")
        return
    z = zustand(reise)
    print(aufgaben_text(es, titel_zu(reise), rg.verhalten(z["status"])["fristen"] if z else True))
    print(f"\n{len(es)} task(s).")


def main(a):
    if a[:1] == ["dienst"]:
        dienst()
    elif a[:1] == ["liste"] and len(a) >= 2:
        liste(a[1], "--alle" in a)
    elif a[:1] == ["aufgaben"] and len(a) >= 2:
        aufgaben_liste(a[1], "--alle" in a)
    elif a[:1] == ["setze"] and len(a) >= 4:
        setze(a[1], a[2], a[3], " ".join(a[4:]))
    else:
        print(AUFRUF)
        return 1
    return 0


AUFRUF = """Usage:
  python3 engine/rueckmeldungen.py liste <trip> [--alle]          show new feedback and conflicts (or all), with orders
  python3 engine/rueckmeldungen.py setze <trip> R-...|A-... STATUS [COMMENT]
        STATUS: uebernommen | verworfen | rueckfrage | konflikt | neu
  python3 engine/rueckmeldungen.py aufgaben <trip> [--alle]       show open (or all) tasks
  python3 engine/rueckmeldungen.py dienst                          start the service"""


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
