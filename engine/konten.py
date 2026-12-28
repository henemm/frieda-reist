#!/usr/bin/env python3
"""Konten: Menschen an ihrer E-Mail-Adresse erkennen (Paket J, Issues #43 und #45).

Jedes Konto hat eine feste, unsichtbare Kennung (K-…), die sich nie ändert; darauf verweisen Mitgliedschaften und
Verlauf. Die E-Mail-Adresse ist der Anmeldename: eindeutig (höchstens ein Konto je Adresse, ohne Unterschied von Groß-
und Kleinschreibung) und änderbar, aber nur mit einem Code an die neue Adresse und nur, wenn sie frei ist.

Angemeldet wird ohne Passwort: Wer seine Adresse eingibt, bekommt einen sechsstelligen Code per Mail (10 Minuten
gültig, einmalig, höchstens 5 Versuche). Das erste Anmelden legt das Konto an (freie Anmeldung). Ohne Einladung hat ein
Konto keine Reisen; Reisen anlegen darf es erst, wenn der Betreiber es freischaltet (es kann darum bitten).

Einladungen gelten für eine Reise und einen Personen-Schlüssel. Hat die eingeladene Adresse schon ein Konto, gilt die
Einladung sofort; sonst beim ersten Anmelden mit dieser Adresse. Der Link aus der Einladungsmail ist selbst ein
Nachweis: Wer ihn öffnet, darf sich dort auch mit einer anderen Adresse anmelden und bekommt die Rolle.
Die Rollen selbst stehen weiter in reise.yaml und einladungen.json; dieses Modul verknüpft nur Konto und Person.

Geheimnisse (Codes, Sitzungen, Einladungen) liegen nur als SHA-256 in der Datenbank. Antworten verraten nie, ob eine
Adresse ein Konto hat. Begrenzung: je Adresse 3 Codes in 15 Minuten, je IP 10 in der Stunde.

Ablage: <FR_KONTEN, sonst Seiten>/_konten/konten.db (SQLite, WAL), nur für den Betreiber lesbar.
Mail: FR_SMTP_HOST, FR_SMTP_PORT (587), FR_SMTP_USER, FR_SMTP_PASS, FR_ABSENDER; Links mit FR_BASIS.
      FR_MAIL_DATEI schreibt Mails stattdessen als JSON-Zeilen in eine Datei (Tests, Probebetrieb).

Aufrufe:
  python3 engine/konten.py liste                               alle Konten mit Reisen und Rechten
  python3 engine/konten.py anfragen                            offene Bitten „Reisen anlegen“
  python3 engine/konten.py freischalten <email> [--nein]       Reisen anlegen erlauben (oder Bitte ablehnen)
  python3 engine/konten.py warteliste                          bestätigte Einträge der Warteliste, Zahl der unbestätigten
  python3 engine/konten.py freigeben <email>                   Eintrag freigeben: Mail „Du bist dabei“, Recht Reisen anlegen
  python3 engine/konten.py betreiber <email>                   Betreiber-Recht geben (sieht Anfragen, schaltet frei)
  python3 engine/konten.py sperren|entsperren <email>          sperren meldet alle Geräte ab
  python3 engine/konten.py loeschen <email>                    Konto und Adresse löschen
  python3 engine/konten.py zusammenfuehren <von> <nach>        zwei Konten eines Menschen vereinen
  python3 engine/konten.py einladen <reise> <schluessel> <email> <rolle> <Name> <von>
  python3 engine/konten.py sichern                             sauberer Schnappschuss nach <Konten>/sicherung/ (#72)
  python3 engine/konten.py meldungen [--alle]                  offene Meldungen an den Betreiber (#530), mit --alle auch erledigte
  python3 engine/konten.py meldung-erledigt <nr> <issue>       Meldung abhaken: Verweis auf das Issue im privaten Repo der Instanz
  python3 engine/konten.py vormerken <reise>                   Reise zum Löschen vormerken (#648): normale Schonfrist, Vormerkender
                                                               ist der Betreiber; nur Reisen im Reisespeicher, nicht schon vorgemerkte
  python3 engine/konten.py vorgemerkt                          Reisen in der Schonfrist und entfernte Reisen (#381), je Zeile eine
  python3 engine/konten.py entfernt                            nur endgültig entfernte Reisen (Löschprotokoll, #527), je Zeile eine
"""
import datetime
import email.message
import email.utils
import hashlib
import json
import os
import re
import secrets
import smtplib
import sqlite3
import sys
import threading
import time
import urllib.parse
from contextlib import closing
from pathlib import Path

import instanz
import mailrahmen
import texte
from reise import rolle_neu

EMAIL_MUSTER = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}\Z")
REISE_MUSTER = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}\Z")          # wie rueckmeldungen.REISE_MUSTER
PERSON_MUSTER = re.compile(r"^[a-z0-9][a-z0-9_-]{0,40}\Z")        # wie konnektor.PERSON_MUSTER
ROLLEN = ("gast", "mitwirkend", "organisator")
RECHTE = ("reise_anlegen", "betreiber")
MAX_NAME = 80

CODE_MINUTEN = 10
CODE_VERSUCHE = 5
CODE_NACHFRIST = 60     # Sekunden, in denen ein eingelöster Anmeldecode nochmal gilt (doppeltes Absenden am Handy)
JE_ADRESSE = (3, 15 * 60)        # höchstens 3 Codes je Adresse in 15 Minuten
JE_IP = (10, 60 * 60)            # höchstens 10 Codes je IP in der Stunde
SITZUNG_TAGE = 365               # rollierend: jede Nutzung verlängert
EINLADUNG_TAGE = 30
WARTELISTE_TAGE = 7              # so lange gilt der Bestätigungslink; unbestätigte Einträge verfallen danach
WARTELISTE_MAX_UNBESTAETIGT = 1000   # mehr unbestätigte Einträge zugleich nimmt die Warteliste nicht an
CODES_TAG = "codes-fremd-tag"         # Versand-Zeile je Anmeldecode an eine Adresse ohne Konto und Einladung (Tagesgrenze)
WARTELISTE_TAG = "warteliste-tag"    # Versand-Zeile je Bestätigungsmail der Warteliste, ohne Adresse (Tagesgrenze, #534)
WARTELISTE_TAG_GEMELDET = "warteliste-tag-gemeldet"   # Merker: Tagesgrenze heute schon dem Betreiber gemeldet
BETREIBER_MELDUNG_ARTEN = ("Fehler", "Wunsch", "Frage")   # Datenwerte, angezeigt über wert.<Art> (#530)
BETREIBER_MELDUNG_MAX = 2000     # Zeichen je Feld (Text, Zusammenhang)
JE_KONTO_MELDUNGEN = (10, 24 * 3600)   # höchstens 10 Meldungen an den Betreiber je Konto und Tag (gemeinsames Mailkontingent)


class KontoFehler(Exception):
    """Fehler mit einem Satz, der so dem Menschen gezeigt werden kann. Der Satz steht im Katalog (konto.fehler.*, ADR-0006);
    str(fehler) ist der Satz im Rückfall (texte.VORGABE_REISE), text(sprache) der in der Sprache der Person."""

    def __init__(self, schluessel, **werte):
        self.schluessel, self.werte = schluessel, werte
        super().__init__(texte.t(texte.VORGABE_REISE, schluessel, **werte))

    def text(self, sprache):
        return texte.t(sprache, self.schluessel, **self.werte)


class NameNoetig(KontoFehler):
    """Neues Konto ohne Namen: Die Seite fragt „Wie heißt du?“ und schickt denselben Code noch einmal."""


def _jetzt():
    return time.time()


def _tagesbeginn():
    """Letzte Mitternacht UTC vor _jetzt() (Sekunden); die Tage der UTC-Zeitrechnung haben genau 86400 Sekunden."""
    jetzt = _jetzt()
    return jetzt - jetzt % 86400


def _datum(t=None):
    return datetime.datetime.fromtimestamp(t if t is not None else _jetzt(), datetime.timezone.utc).isoformat(
        timespec="seconds")


def _hash(*teile):
    return hashlib.sha256("\x1f".join(teile).encode("utf-8")).hexdigest()


def pfad():
    return instanz.konten() / "konten.db"


SCHEMA = """
CREATE TABLE IF NOT EXISTS konten (
  id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, name TEXT NOT NULL DEFAULT '', rechte TEXT NOT NULL DEFAULT '',
  gesperrt INTEGER NOT NULL DEFAULT 0, angelegt TEXT NOT NULL, sprache TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS codes (
  email TEXT NOT NULL, zweck TEXT NOT NULL, hash TEXT NOT NULL, konto TEXT, ablauf REAL NOT NULL,
  versuche INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (email, zweck));
CREATE TABLE IF NOT EXISTS sitzungen (
  hash TEXT PRIMARY KEY, konto TEXT NOT NULL, geraet TEXT NOT NULL DEFAULT '', erstellt REAL NOT NULL,
  zuletzt REAL NOT NULL, ablauf REAL NOT NULL);
CREATE TABLE IF NOT EXISTS mitgliedschaften (
  konto TEXT NOT NULL, reise TEXT NOT NULL, schluessel TEXT NOT NULL, seit TEXT NOT NULL,
  PRIMARY KEY (konto, reise), UNIQUE (reise, schluessel));
CREATE TABLE IF NOT EXISTS einladungen (
  hash TEXT PRIMARY KEY, reise TEXT NOT NULL, schluessel TEXT NOT NULL, email TEXT NOT NULL, rolle TEXT NOT NULL,
  name TEXT NOT NULL, von TEXT NOT NULL, erstellt REAL NOT NULL, ablauf REAL NOT NULL, eingeloest REAL,
  konto TEXT);
CREATE TABLE IF NOT EXISTS anfragen (
  konto TEXT PRIMARY KEY, erstellt TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'offen', entschieden TEXT);
CREATE TABLE IF NOT EXISTS warteliste (
  email TEXT PRIMARY KEY, sprache TEXT NOT NULL DEFAULT '', erstellt REAL NOT NULL, hash TEXT, ablauf REAL,
  bestaetigt REAL, freigegeben REAL);
CREATE TABLE IF NOT EXISTS versand (schluessel TEXT NOT NULL, zeit REAL NOT NULL);
CREATE TABLE IF NOT EXISTS angelegte_reisen (konto TEXT NOT NULL, pfad TEXT NOT NULL, zeit REAL NOT NULL);
CREATE TABLE IF NOT EXISTS schreibvorgaenge (konto TEXT NOT NULL, zeit REAL NOT NULL);
CREATE TABLE IF NOT EXISTS kalender_abo (
  konto TEXT PRIMARY KEY, stand INTEGER NOT NULL DEFAULT 0, einstellungen TEXT NOT NULL DEFAULT '{}');
DROP TABLE IF EXISTS kalender;
CREATE TABLE IF NOT EXISTS oauth_clients (
  client_id TEXT PRIMARY KEY, name TEXT NOT NULL DEFAULT '', redirect_uris TEXT NOT NULL, art TEXT NOT NULL,
  erstellt REAL NOT NULL);
CREATE TABLE IF NOT EXISTS oauth_codes (
  hash TEXT PRIMARY KEY, client_id TEXT NOT NULL, redirect_uri TEXT NOT NULL, challenge TEXT NOT NULL,
  scope TEXT NOT NULL, konto TEXT NOT NULL, ablauf REAL NOT NULL, benutzt REAL, familie TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS oauth_tokens (
  hash TEXT PRIMARY KEY, art TEXT NOT NULL, konto TEXT NOT NULL, client_id TEXT NOT NULL, scope TEXT NOT NULL,
  familie TEXT NOT NULL, ablauf REAL NOT NULL, benutzt REAL);
CREATE TABLE IF NOT EXISTS push_abos (
  endpoint TEXT PRIMARY KEY, konto TEXT NOT NULL, p256dh TEXT NOT NULL, auth TEXT NOT NULL, reise TEXT NOT NULL DEFAULT '',
  seite TEXT NOT NULL DEFAULT '', geraet TEXT NOT NULL DEFAULT '', zeitzone TEXT NOT NULL DEFAULT '', erstellt REAL NOT NULL,
  zuletzt REAL NOT NULL, zuletzt_ok REAL);
CREATE TABLE IF NOT EXISTS push_einstellungen (konto TEXT PRIMARY KEY, einstellungen TEXT NOT NULL DEFAULT '{}');
CREATE TABLE IF NOT EXISTS meldung_gelesen (konto TEXT NOT NULL, meldung TEXT NOT NULL, wann REAL NOT NULL,
  PRIMARY KEY (konto, meldung));
CREATE TABLE IF NOT EXISTS push_schluessel (name TEXT PRIMARY KEY, wert TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS push_stand (schluessel TEXT PRIMARY KEY, wert TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS push_warteschlange (
  id INTEGER PRIMARY KEY AUTOINCREMENT, konto TEXT NOT NULL, reise TEXT NOT NULL, art TEXT NOT NULL, text TEXT NOT NULL,
  ziel TEXT NOT NULL DEFAULT '', erstellt REAL NOT NULL, versuche INTEGER NOT NULL DEFAULT 0, gesendet REAL);
CREATE TABLE IF NOT EXISTS reise_loeschung (
  reise TEXT PRIMARY KEY, konto TEXT, wann REAL NOT NULL, frist REAL NOT NULL);
CREATE TABLE IF NOT EXISTS loeschprotokoll (reise TEXT PRIMARY KEY, datum TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS bild_loeschungen (
  reise TEXT NOT NULL, bild TEXT NOT NULL, datum TEXT NOT NULL, pruefsummen TEXT NOT NULL DEFAULT '',
  bestaetigt INTEGER NOT NULL DEFAULT 1, vorgemerkt REAL NOT NULL DEFAULT 0, PRIMARY KEY (reise, bild));
CREATE TABLE IF NOT EXISTS hochladelinks (
  hash TEXT PRIMARY KEY, reise TEXT NOT NULL, person TEXT NOT NULL, konto TEXT NOT NULL, ziel TEXT NOT NULL DEFAULT '',
  rest INTEGER NOT NULL, ablauf REAL NOT NULL, erstellt REAL NOT NULL);
CREATE TABLE IF NOT EXISTS betreiber_meldungen (
  id INTEGER PRIMARY KEY AUTOINCREMENT, konto TEXT NOT NULL, reise TEXT NOT NULL DEFAULT '', art TEXT NOT NULL,
  text TEXT NOT NULL, zusammenhang TEXT NOT NULL DEFAULT '', zeit REAL NOT NULL, issue TEXT);
CREATE TABLE IF NOT EXISTS profil (
  id INTEGER PRIMARY KEY AUTOINCREMENT, konto TEXT NOT NULL, bereich TEXT NOT NULL, text TEXT NOT NULL,
  herkunft TEXT NOT NULL, datum TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS geraetelog (
  konto TEXT NOT NULL, geraet TEXT NOT NULL, folge INTEGER NOT NULL, zeit INTEGER NOT NULL, art TEXT NOT NULL,
  daten TEXT NOT NULL DEFAULT '{}', empfangen INTEGER NOT NULL, PRIMARY KEY (konto, geraet, folge));
CREATE INDEX IF NOT EXISTS geraetelog_empfangen ON geraetelog (empfangen);
CREATE INDEX IF NOT EXISTS profil_konto ON profil (konto);
CREATE INDEX IF NOT EXISTS hochladelinks_konto ON hochladelinks (konto);
CREATE INDEX IF NOT EXISTS push_abos_konto ON push_abos (konto);
CREATE INDEX IF NOT EXISTS push_warteschlange_offen ON push_warteschlange (gesendet, konto);
CREATE INDEX IF NOT EXISTS oauth_tokens_konto ON oauth_tokens (konto);
CREATE INDEX IF NOT EXISTS versand_schluessel ON versand (schluessel, zeit);
CREATE INDEX IF NOT EXISTS angelegte_reisen_konto ON angelegte_reisen (konto);
CREATE INDEX IF NOT EXISTS schreibvorgaenge_konto ON schreibvorgaenge (konto, zeit);
CREATE INDEX IF NOT EXISTS sitzungen_konto ON sitzungen (konto);
"""


def db():
    """Verbindung zur Kontendatenbank; legt sie beim ersten Mal an (Ordner 700, Datei 600)."""
    p = pfad()
    neu = not p.exists()
    if neu:
        p.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(p.parent, 0o700)
    v = sqlite3.connect(p, timeout=10)
    v.row_factory = sqlite3.Row
    v.execute("PRAGMA foreign_keys = ON")
    if neu:
        os.chmod(p, 0o600)
        instanz.wal_einschalten(v, 10)   # zweite Erstanlage wartet statt „locked“ (#750)
    if neu:   # Schema in einer Transaktion: ein fsync statt einer je Anweisung (#708); IMMEDIATE: eine zweite Verbindung
        try:   # wartet, statt mit „database is locked“ abzubrechen
            v.executescript("BEGIN IMMEDIATE;" + SCHEMA + "COMMIT;")
        except BaseException:   # gescheitert: Verbindung schließen, sonst hält die offene Transaktion die Schreibsperre
            v.close()
            raise
    else:
        v.executescript(SCHEMA)
    try:   # Datenbanken von vor ADR-0006 haben die Spalte noch nicht; leer heißt: die Vorgabe der Personen
        v.execute("ALTER TABLE konten ADD COLUMN sprache TEXT NOT NULL DEFAULT ''")
        v.commit()
    except sqlite3.OperationalError:
        pass   # Spalte ist schon da
    for spalte in BILD_LOESCHUNG_SPALTEN:   # Löschprotokoll der Fotos von vor der Bindung an das Foto (#582): Zeilen ohne
        try:                                 # Prüfsummen gelten weiter, bestätigt wie bisher
            v.execute(f"ALTER TABLE bild_loeschungen ADD COLUMN {spalte}")
            v.commit()
        except sqlite3.OperationalError:
            pass   # Spalte ist schon da
    if v.execute("PRAGMA user_version").fetchone()[0] < 1:
        # Einmal je Datenbank: Konten von vor ADR-0006 sprachen Deutsch und behalten es (Product Owner, 1.11.2026);
        # Englisch ist nur die Vorgabe neuer Konten ohne erkennbare Sprache. Eine neue Datenbank hat hier keine Konten.
        with v:
            v.execute("UPDATE konten SET sprache = ? WHERE sprache = ''", (texte.VORGABE_REISE,))
            v.execute("PRAGMA user_version = 1")
    return v


def dienst_geheimnis():
    """Gemeinsames Geheimnis von Konnektor und Rückmeldedienst (Header X-Frieda-Dienst). Nur wer es mitschickt, gilt
    beim Rückmeldedienst als Konnektor; alles andere als Seite (fail-closed). Liegt neben der Datenbank (600) und
    entsteht beim ersten Aufruf; beide Dienste laufen unter demselben Benutzer und lesen dieselbe Datei."""
    p = pfad().parent / "dienst-geheimnis"
    try:
        return p.read_text(encoding="ascii").strip()
    except FileNotFoundError:
        p.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(p.parent, 0o700)
        tmp = p.with_name(f"dienst-geheimnis.{os.getpid()}.{threading.get_ident()}.tmp")  # je Thread eigen: der Dienst arbeitet mit Threads
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as f:
            f.write(secrets.token_urlsafe(32))
        try:
            os.link(tmp, p)          # atomar und nur, wenn noch keiner zuvorgekommen ist
        except FileExistsError:
            pass
        finally:
            tmp.unlink(missing_ok=True)
        return p.read_text(encoding="ascii").strip()


# ---------------------------------------------------------------- Adressen und Mail

def adresse(roh):
    """E-Mail-Adresse normalisieren (Leerzeichen weg, klein) oder KontoFehler."""
    e = (roh or "").strip().lower() if isinstance(roh, str) else ""
    if len(e) > 254 or not EMAIL_MUSTER.match(e):
        raise KontoFehler("konto.fehler.keine_adresse")
    return e


def name_pruefen(roh):
    n = " ".join((roh or "").split()) if isinstance(roh, str) else ""
    if not n or len(n) > MAX_NAME:
        raise KontoFehler("konto.fehler.name_zu_lang", max=MAX_NAME)
    return n


def basis():
    return os.environ.get("FR_BASIS", "").rstrip("/")


def mail_senden(an, betreff, text, antwort_an=None, html=None):
    """Eine Mail verschicken (SMTP mit STARTTLS) oder, mit FR_MAIL_DATEI, in eine Datei schreiben.
    antwort_an: Adresse für „Antworten“ (Reply-To); der Absender bleibt die Adresse der Instanz.
    html: optionaler HTML-Teil; dann geht die Mail als Mehrteiler (text/plain zuerst, text/html als Alternative).
    Der Absender trägt immer den Anzeigenamen „Frieda“ vor der Adresse aus FR_ABSENDER (#532)."""
    datei = os.environ.get("FR_MAIL_DATEI")
    if datei:
        zeile = {"an": an, "betreff": betreff, "text": text}
        if html:
            zeile["html"] = html
        if antwort_an:
            zeile["antwort_an"] = antwort_an
        with open(datei, "a", encoding="utf-8") as f:
            f.write(json.dumps(zeile, ensure_ascii=False) + "\n")
        return
    host = os.environ.get("FR_SMTP_HOST")
    absender = os.environ.get("FR_ABSENDER")
    if not host or not absender:
        raise KontoFehler("konto.fehler.mail_nicht_eingerichtet")
    # Nur die Adresse aus FR_ABSENDER zählt, der Name ist immer „Frieda“; mehrzeilig oder ohne Adresse: nicht eingerichtet
    adresse_von = email.utils.parseaddr(absender)[1]
    if "\n" in absender or "\r" in absender or "@" not in adresse_von:
        raise KontoFehler("konto.fehler.mail_nicht_eingerichtet")
    m = email.message.EmailMessage()
    m["From"], m["To"], m["Subject"] = email.utils.formataddr(("Frieda", adresse_von)), an, betreff
    if antwort_an:
        m["Reply-To"] = antwort_an
    m.set_content(text)
    if html:
        m.add_alternative(html, subtype="html")
    try:
        with smtplib.SMTP(host, int(os.environ.get("FR_SMTP_PORT", "587")), timeout=20) as s:
            s.starttls()
            if os.environ.get("FR_SMTP_USER"):
                s.login(os.environ["FR_SMTP_USER"], os.environ.get("FR_SMTP_PASS", ""))
            s.send_message(m)
    except (OSError, smtplib.SMTPException) as f:
        raise KontoFehler("konto.fehler.mail_fehlgeschlagen") from f


def _begrenzt(v, schluessel, grenze):
    anzahl, sekunden = grenze
    t = _jetzt()
    v.execute("DELETE FROM versand WHERE zeit < ?", (t - 24 * 3600,))
    n = v.execute("SELECT COUNT(*) FROM versand WHERE schluessel = ? AND zeit > ?",
                  (schluessel, t - sekunden)).fetchone()[0]
    return n >= anzahl


# ---------------------------------------------------------------- Codes

def code_anfordern(roh, ip="", zweck="anmelden", konto=None, sprache=None):
    """Schickt einen Anmeldecode an die Adresse. Die Antwort ist für bekannte und unbekannte Adressen gleich.
    zweck „adresse“: Code an eine neue Adresse für das Konto `konto` (nur, wenn die Adresse frei ist)."""
    sprache = sprache or texte.VORGABE_REISE
    e = adresse(roh)
    with closing(db()) as v, v:
        still = False
        if zweck == "adresse":
            if not konto:
                raise KontoFehler("konto.fehler.adresse_erst_anmelden")
            # Jede Frage zählt, bevor sie beantwortet wird: Sonst ließe sich hier unbegrenzt erfragen, welche Adressen
            # ein Konto haben („Adresse belegt“ kommt ohne Mail zurück).
            if _begrenzt(v, "adresse-frage:" + konto, JE_IP):
                raise KontoFehler("konto.fehler.zu_viele_codes")
            v.execute("INSERT INTO versand VALUES (?, ?)", ("adresse-frage:" + konto, _jetzt()))
            v.commit()
            belegt = v.execute("SELECT id FROM konten WHERE email = ?", (e,)).fetchone()
            if belegt:
                raise KontoFehler("konto.fehler.adresse_belegt" if belegt["id"] != konto
                                  else "konto.fehler.adresse_schon_deine")
        elif zweck != "anmelden":
            raise ValueError(zweck)
        if _begrenzt(v, "adresse:" + e, JE_ADRESSE) or (ip and _begrenzt(v, "ip:" + ip, JE_IP)):
            raise KontoFehler("konto.fehler.zu_viele_codes")
        if zweck == "anmelden" and not v.execute(
                "SELECT 1 FROM konten WHERE email = ? UNION ALL SELECT 1 FROM einladungen WHERE email = ? AND eingeloest IS NULL "
                "AND ablauf > ? LIMIT 1", (e, e, _jetzt())).fetchone():
            # Adresse ohne Konto und ohne Einladung: Tagesgrenze über alle (Mail-Kontingent). Ist sie erreicht, geht
            # keine Mail hinaus; die Antwort bleibt dieselbe wie sonst (keine Auskunft, ob es ein Konto gibt).
            if v.execute("SELECT COUNT(*) FROM versand WHERE schluessel = ? AND zeit >= ?",
                         (CODES_TAG, _tagesbeginn())).fetchone()[0] >= instanz.grenze_codes_tag():
                still = True
            else:
                v.execute("INSERT INTO versand VALUES (?, ?)", (CODES_TAG, _jetzt()))
        code = f"{secrets.randbelow(10 ** 6):06d}"
        v.execute("INSERT OR REPLACE INTO codes (email, zweck, hash, konto, ablauf, versuche) VALUES (?,?,?,?,?,0)",
                  (e, zweck, _hash(e, zweck, code), konto, _jetzt() + CODE_MINUTEN * 60))
        v.execute("INSERT INTO versand VALUES (?, ?)", ("adresse:" + e, _jetzt()))
        if ip:
            v.execute("INSERT INTO versand VALUES (?, ?)", ("ip:" + ip, _jetzt()))
    if still:
        sys.stderr.write("Daily limit for sign-in codes to addresses without an account reached (FR_GRENZE_CODES_TAG); no mail sent.\n")
        return
    # Link ohne Code: der Code gehört nicht in Protokolle und Verläufe
    link = mailrahmen.code_link(basis(), e) if zweck == "anmelden" else None
    betreff, text, html = mailrahmen.code_mail(sprache, zweck, code, CODE_MINUTEN, link, basis())
    mail_senden(e, betreff, text, html=html)


def _code_einloesen(v, e, zweck, code):
    """Prüft einen Code und verbraucht ihn bei Erfolg. -> Zeile oder KontoFehler (für alle Fehler derselbe Satz)."""
    falsch = KontoFehler("konto.fehler.code_falsch")
    z = v.execute("SELECT * FROM codes WHERE email = ? AND zweck = ?", (e, zweck)).fetchone()
    if not z:
        raise falsch
    code = re.sub(r"\s", "", code or "") if isinstance(code, str) else ""
    eingeloest = z["versuche"] < 0      # Anmeldecode schon verbraucht, steht nur noch kurz für ein doppeltes Absenden bereit
    if eingeloest:
        if z["ablauf"] < _jetzt() or not secrets.compare_digest(z["hash"], _hash(e, zweck, code)):
            # Ein falscher Code beendet die Nachfrist: Sonst ließe sich in dieser Minute unbegrenzt raten
            v.execute("DELETE FROM codes WHERE email = ? AND zweck = ?", (e, zweck))
            v.commit()
            raise falsch
        return z
    if z["ablauf"] < _jetzt() or z["versuche"] >= CODE_VERSUCHE:
        v.execute("DELETE FROM codes WHERE email = ? AND zweck = ?", (e, zweck))
        v.commit()      # sonst nähme der Fehler das Löschen mit zurück
        raise falsch
    if not secrets.compare_digest(z["hash"], _hash(e, zweck, code)):
        v.execute("UPDATE codes SET versuche = versuche + 1 WHERE email = ? AND zweck = ?", (e, zweck))
        v.commit()      # Fehlversuch zählt, auch wenn der Fehler die Verbindung zurückrollt
        raise falsch
    if zweck == "anmelden":
        v.execute("UPDATE codes SET versuche = -1, ablauf = ? WHERE email = ? AND zweck = ?",
                  (_jetzt() + CODE_NACHFRIST, e, zweck))
    else:
        v.execute("DELETE FROM codes WHERE email = ? AND zweck = ?", (e, zweck))
    return z


# ---------------------------------------------------------------- Konten und Sitzungen

def _konto_dict(z):
    if not z:
        return None
    sprache = z["sprache"] if "sprache" in z.keys() else ""
    return {"id": z["id"], "email": z["email"], "name": z["name"], "gesperrt": bool(z["gesperrt"]),
            "rechte": [r for r in z["rechte"].split(",") if r], "angelegt": z["angelegt"],
            # Sprache der Person (ADR-0006): ein Wert, den der Katalog nicht (mehr) kennt, zählt wie keiner
            "sprache": sprache if texte.gueltig(sprache) else texte.VORGABE}


def konto(kid):
    with closing(db()) as v:
        return _konto_dict(v.execute("SELECT * FROM konten WHERE id = ?", (kid,)).fetchone())


def konto_per_email(roh):
    with closing(db()) as v:
        return _konto_dict(v.execute("SELECT * FROM konten WHERE email = ?", (adresse(roh),)).fetchone())


def _sitzung_anlegen(v, kid, geraet):
    token = secrets.token_urlsafe(32)
    t = _jetzt()
    v.execute("INSERT INTO sitzungen VALUES (?,?,?,?,?,?)",
              (_hash("sitzung", token), kid, (geraet or "")[:120], t, t, t + SITZUNG_TAGE * 86400))
    return token


def anmelden(roh, code, name=None, geraet="", einladung=None, sprache=None):
    """Code prüfen, Konto finden oder anlegen, Einladungen einlösen, Sitzung anlegen.
    -> (sitzungs_token, konto). Ein neues Konto braucht einen Namen (oder eine Einladung, die ihn mitbringt);
    fehlt er, kommt NameNoetig und der Code bleibt gültig."""
    e = adresse(roh)
    with closing(db()) as v, v:
        _code_einloesen(v, e, "anmelden", code)
        z = v.execute("SELECT * FROM konten WHERE email = ?", (e,)).fetchone()
        if not z:
            vorschlag = None
            if einladung:
                ez = _einladung_zeile(v, einladung)
                vorschlag = ez["name"] if ez else None
            if not vorschlag:
                ez = v.execute("SELECT name FROM einladungen WHERE email = ? AND eingeloest IS NULL AND ablauf > ? "
                               "ORDER BY erstellt", (e, _jetzt())).fetchone()
                vorschlag = ez["name"] if ez else None
            if not (name or vorschlag):
                raise NameNoetig("konto.fehler.name_noetig")   # Code bleibt gültig
            n = name_pruefen(name or vorschlag)
            kid = "K-" + secrets.token_hex(8)
            # Freigabe von der Warteliste (#382): das Recht „Reisen anlegen“ gilt ab dem ersten Anmelden
            frei = v.execute("SELECT 1 FROM warteliste WHERE email = ? AND freigegeben IS NOT NULL", (e,)).fetchone()
            v.execute("INSERT INTO konten (id, email, name, angelegt, sprache, rechte) VALUES (?,?,?,?,?,?)",
                      (kid, e, n, _datum(), sprache if texte.gueltig(sprache or "") else "",
                       "reise_anlegen" if frei else ""))
            z = v.execute("SELECT * FROM konten WHERE id = ?", (kid,)).fetchone()
        if z["gesperrt"]:
            raise KontoFehler("konto.fehler.gesperrt")
        # Einladungen an diese Adresse gelten beim Anmelden (Entscheidung 27.10.2026), dazu der Link aus der Mail
        for ez in v.execute("SELECT hash FROM einladungen WHERE email = ? AND eingeloest IS NULL AND ablauf > ?",
                            (e, _jetzt())).fetchall():
            _einloesen(v, ez["hash"], z["id"])
        if einladung:
            ez = _einladung_zeile(v, einladung)
            if ez and ez["eingeloest"] is None:
                _einloesen(v, ez["hash"], z["id"])
        return _sitzung_anlegen(v, z["id"], geraet), _konto_dict(z)


def sitzung(token):
    """Konto zu einem Sitzungs-Token oder None (abgelaufen, abgemeldet, gesperrt). Verlängert rollierend."""
    if not isinstance(token, str) or not 20 <= len(token) <= 100:
        return None
    h = _hash("sitzung", token)
    with closing(db()) as v, v:
        z = v.execute("SELECT s.ablauf, s.zuletzt, k.* FROM sitzungen s JOIN konten k ON k.id = s.konto "
                      "WHERE s.hash = ?", (h,)).fetchone()
        if not z or z["ablauf"] < _jetzt():
            if z:
                v.execute("DELETE FROM sitzungen WHERE hash = ?", (h,))
            return None
        if z["gesperrt"]:
            return None
        if _jetzt() - z["zuletzt"] > 86400:
            v.execute("UPDATE sitzungen SET zuletzt = ?, ablauf = ? WHERE hash = ?",
                      (_jetzt(), _jetzt() + SITZUNG_TAGE * 86400, h))
        return _konto_dict(z)


def abmelden(token):
    with closing(db()) as v, v:
        v.execute("DELETE FROM sitzungen WHERE hash = ?", (_hash("sitzung", token or ""),))


def alle_abmelden(kid):
    """Meldet das Konto auf allen Geräten ab (Sitzungen; ab J3 auch die Tokens der Claude-App)."""
    with closing(db()) as v, v:
        _widerrufen(v, kid)


def _widerrufen(v, kid):
    v.execute("DELETE FROM sitzungen WHERE konto = ?", (kid,))
    v.execute("DELETE FROM oauth_tokens WHERE konto = ?", (kid,))
    v.execute("DELETE FROM oauth_codes WHERE konto = ?", (kid,))


def geraete(kid):
    with closing(db()) as v:
        return [{"geraet": z["geraet"], "seit": _datum(z["erstellt"]), "zuletzt": _datum(z["zuletzt"])}
                for z in v.execute("SELECT * FROM sitzungen WHERE konto = ? ORDER BY zuletzt DESC", (kid,))]


def sprache_setzen(kid, sprache):
    """Sprache der Person ändern (Kontoseite, Werkzeug sprache_setzen); nur Sprachen des Katalogs."""
    sprache = str(sprache or "").strip().lower()
    if not texte.gueltig(sprache):
        raise KontoFehler("konto.fehler.sprache_unbekannt")
    with closing(db()) as v, v:
        if v.execute("UPDATE konten SET sprache = ? WHERE id = ?", (sprache, kid)).rowcount == 0:
            raise KontoFehler("konto.fehler.konto_nicht_gefunden")
    return sprache


def name_setzen(kid, roh):
    n = name_pruefen(roh)
    with closing(db()) as v, v:
        v.execute("UPDATE konten SET name = ? WHERE id = ?", (n, kid))
    return n


def adresse_aendern(kid, roh, code):
    """Neue Adresse übernehmen, wenn der Code an sie stimmt und sie noch frei ist."""
    e = adresse(roh)
    with closing(db()) as v, v:
        z = _code_einloesen(v, e, "adresse", code)
        if z["konto"] != kid:
            raise KontoFehler("konto.fehler.code_falsch")
        try:
            v.execute("UPDATE konten SET email = ? WHERE id = ?", (e, kid))
        except sqlite3.IntegrityError:
            raise KontoFehler("konto.fehler.adresse_belegt") from None
    return e


def loeschen_pruefen(kid):
    """Was beim Löschen des Kontos mit seinen Reisen geschieht (#381) -> (gesperrt, allein, bleiben):
    gesperrt: Reisen mit weiteren Mitgliedern, in denen das Konto die einzige Organisator:in ist (erst klären);
    allein: Reisen, in denen nur dieses Konto Mitglied ist (gehen mit Schonfrist mit);
    bleiben: [(reise, schluessel, zustand)] der übrigen Reisen (der Name wird dort ersetzt).
    Schon vorgemerkte Reisen zählen nirgends. Die Rollen kommen aus der veröffentlichten Seite (rueckmeldungen.zustand)."""
    import rueckmeldungen as rm
    gesperrt, allein, bleiben = [], [], []
    for m in mitgliedschaften(kid):
        r = m["reise"]
        if reise_vorgemerkt(r):
            continue
        weitere = [x for x in mitglieder(r) if x["konto"] != kid]
        if not weitere:
            allein.append(r)
            continue
        z = rm.zustand(r) or {}
        rollen = {p.get("schluessel"): rolle_neu(p.get("rolle")) for p in z.get("personen") or [] if isinstance(p, dict)}
        if rollen.get(m["schluessel"]) == "organisator" and not any(rollen.get(x["schluessel"]) == "organisator" for x in weitere):
            gesperrt.append(r)
        else:
            bleiben.append((r, m["schluessel"], z))
    return gesperrt, allein, bleiben


ABLAGE_NAMENSFELDER = ("name", "wer", "von", "zustaendig", "eingeladen_von", "an")


def _ablage_pseudonymisieren(reise, namen, ersatz):
    """Den Namen in den bekannten Feldern der JSON-Dateien in der Ablage der Instanz ersetzen (Rückmeldungen, Aufgaben,
    Meldungen, Metadaten der Belege); Belegdateien selbst bleiben. In einladungen.json bleibt der Name der Person (er
    beschreibt sie in der Reise), nur „eingeladen von“ wird ersetzt."""
    o = instanz.ablage() / reise
    if not REISE_MUSTER.match(reise) or not o.is_dir():
        return

    def ersetzen(w, felder, schluessel=None):
        if isinstance(w, dict):
            return {k: ersetzen(x, felder, k) for k, x in w.items()}
        if isinstance(w, list):
            return [ersetzen(x, felder, schluessel) for x in w]
        return ersatz if isinstance(w, str) and schluessel in felder and w in namen else w

    for p in sorted(o.rglob("*")):
        if p.is_symlink() or not p.is_file() or p.suffix not in (".json", ".jsonl"):
            continue
        felder = ("eingeladen_von", "von") if p.name == "einladungen.json" else ABLAGE_NAMENSFELDER
        try:
            alt = p.read_text(encoding="utf-8")
            if p.suffix == ".json":
                daten = json.loads(alt)
                geaendert = ersetzen(daten, felder) != daten
                neu = json.dumps(ersetzen(daten, felder), ensure_ascii=False, indent=1) + "\n"
            else:
                zeilen = [json.loads(z) if z.strip() else None for z in alt.splitlines()]
                geaendert = any(z is not None and ersetzen(z, felder) != z for z in zeilen)
                neu = "".join((json.dumps(ersetzen(z, felder), ensure_ascii=False) if z is not None else "") + "\n" for z in zeilen)
        except (UnicodeDecodeError, ValueError):
            continue   # keine lesbare JSON-Datei: unverändert
        if geaendert:
            tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
            tmp.write_text(neu, encoding="utf-8")
            os.chmod(tmp, p.stat().st_mode & 0o777)
            tmp.replace(p)


def _pseudonymisieren(kid, bleiben):
    """Name der Person in jeder Reise, die bleibt, durch „gelöschte Person“ (Katalog, Sprache der Reise) ersetzen: im
    Reisespeicher (namen_ersetzen, nach einem Schnappschuss) und in der Ablage der Instanz. Zugeordnet wird über den
    Personen-Schlüssel der Mitgliedschaft, nicht über eine Namenssuche in allen Reisen."""
    import reisespeicher as rs
    k = konto(kid) or {}
    im_speicher = set(rs.reisen(mit_vorgemerkten=True))
    gesichert = False
    for reise, schluessel, z in bleiben:
        personen = [x for x in z.get("personen") or [] if isinstance(x, dict)]
        p = next((x for x in personen if x.get("schluessel") == schluessel), {})
        # Der Verlauf kennt nur Namen: Trägt ein anderes Mitglied derselben Reise denselben Namen, wäre die Zuordnung nicht
        # eindeutig. Dann bleibt der Name dort stehen (lieber nicht ersetzen als den Falschen treffen).
        andere = {str(x.get("name") or "").strip().casefold() for x in personen if x.get("schluessel") != schluessel}
        andere |= {str((konto(m["konto"]) or {}).get("name") or "").strip().casefold()
                   for m in mitglieder(reise) if m["konto"] != kid}
        namen = sorted({n for n in (p.get("name"), k.get("name"))
                        if isinstance(n, str) and n.strip() and n.strip().casefold() not in andere})
        ersatz = texte.t(z.get("sprache") or texte.VORGABE_REISE, "konto.geloeschte_person")
        if reise in im_speicher:
            if not gesichert:
                rs.sichern()
                gesichert = True
            for n in namen:
                rs.namen_ersetzen(reise, n, ersatz)
        _ablage_pseudonymisieren(reise, set(namen), ersatz)


def _jsonl_umschreiben(p, aendern):
    """JSONL-Datei unter der Sperre ihres Ordners (rueckmeldungen.ablage_sperre) umschreiben: aendern(Zeile) -> neue Zeile
    oder None (entfällt). Unlesbare Zeilen bleiben, wie sie sind; ändert sich nichts, bleibt die Datei unberührt (#694).
    Atomar über eine Temp-Datei im selben Ordner wie _ablage_pseudonymisieren; fehlt die Datei, gibt es nichts zu tun."""
    import rueckmeldungen as rm
    if not p.parent.is_dir():
        return
    with rm.ablage_sperre(p.parent):
        try:
            alt = p.read_bytes()
        except FileNotFoundError:
            return
        aus, geaendert = [], False
        for z in alt.splitlines(keepends=True):
            try:
                d = json.loads(z.decode("utf-8")) if z.strip() else None
            except ValueError:   # auch UnicodeDecodeError
                d = None
            if not isinstance(d, dict):
                aus.append(z)
                continue
            n = aendern(json.loads(z.decode("utf-8")))   # frische Kopie, damit der Vergleich mit d trägt
            if n == d:
                aus.append(z)
                continue
            geaendert = True
            if n is not None:
                aus.append((json.dumps(n, ensure_ascii=False) + "\n").encode("utf-8"))
        if not geaendert:
            return
        tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
        try:
            tmp.write_bytes(b"".join(aus))
            os.chmod(tmp, p.stat().st_mode & 0o777)
            tmp.replace(p)
        finally:
            tmp.unlink(missing_ok=True)


def _gleicher_name(a, b):
    return isinstance(a, str) and isinstance(b, str) and a.strip().casefold() == b.strip().casefold()


def _meldung_ohne(m, kid, adresse, name):
    """Meldung ohne Reise ohne die gelöschte Person: Bitten und Wartelisten-Meldungen der Person entfallen, in „an“ fehlen
    ihre Kennung und (nur wenn kein anderes Konto ihn trägt, name sonst None) ihr Name; ist „an“ dann leer, entfällt sie."""
    import rueckmeldungen as rm
    art = m.get("art")
    if art == "anfrage_reisen" and (m.get("konto") == kid or (adresse and rm.meldung_adresse(m) == adresse)):
        return None
    if art == "anfrage_warteliste" and adresse and rm.meldung_adresse(m) == adresse:
        return None
    an = m.get("an")
    if isinstance(an, list):
        m["an"] = [x for x in an if x != kid and not (name and _gleicher_name(x, name))]
        if not m["an"]:
            return None
    return m


def _auftrag_ohne(a, kid, adresse, name):
    """Auftrag in neu/auftraege.jsonl ohne die gelöschte Person (#694): Hat sie ihn angelegt, werden Name und Kürzel zu
    „gelöschte Person“ (Sprache der neuen Reise) und die Kennung fällt weg; Einladungen an ihre Adresse fallen weg. Ihr
    Name (der eigene oder der aus der Einladung) wird bei den Personen als ganzer Wert und im Text als ganzes Wort ersetzt.
    Der Pfad bleibt (vergebene_pfade)."""
    nr = (a.get("daten") or {}).get("neue_reise") if isinstance(a.get("daten"), dict) else None
    nr = nr if isinstance(nr, dict) else {}
    personen = nr.get("personen") if isinstance(nr.get("personen"), dict) else {}
    ersatz = texte.t(nr.get("sprache") or texte.VORGABE_REISE, "konto.geloeschte_person")
    weg = []   # (Personen-Schlüssel oder None für jede Person mit dem Namen, Name)
    if a.get("konto_id") == kid:
        a["name"] = a["konto"] = ersatz
        a.pop("konto_id")
        weg.append((None, name))
    einladen = a.get("einladen")
    if isinstance(einladen, list) and adresse:
        treffer = [e for e in einladen if isinstance(e, dict) and str(e.get("email") or "").casefold() == adresse]
        a["einladen"] = [e for e in einladen if not any(e is x for x in treffer)]
        weg += [(e.get("schluessel"), e.get("name")) for e in treffer]
    for schluessel, n in weg:
        if not isinstance(n, str) or not n.strip():
            continue
        for k, p in personen.items():
            if isinstance(p, dict) and p.get("name") == n and schluessel in (None, k):
                p["name"] = ersatz
        if isinstance(a.get("text"), str):
            a["text"] = re.sub(rf"(?<!\w){re.escape(n)}(?!\w)", ersatz, a["text"])
    return a


def _ablage_neu_bereinigen(kid, email, name):
    """Ablage ohne Reise (rueckmeldungen.ordner_neu: meldungen.jsonl, auftraege.jsonl) von der gelöschten Person befreien
    (#694). Die Datei der ausstehenden neuen Reisen des Konnektors bleibt unberührt: Der Rückmeldedienst darf den Ordner
    des Konnektors nicht beschreiben; ihre Zeilen räumt betrieb/zustellen.py ab. Jeder Fehler beim Lesen oder Schreiben wirft."""
    import rueckmeldungen as rm
    adresse = (email or "").strip().casefold()
    with closing(db()) as v:
        andere = [z[0] for z in v.execute("SELECT name FROM konten WHERE id != ?", (kid,))]
    frei = name if name and not any(_gleicher_name(n, name) for n in andere) else None
    o = rm.ordner_neu()
    if o is not None:
        _jsonl_umschreiben(o / "meldungen.jsonl", lambda m: _meldung_ohne(m, kid, adresse, frei))
        _jsonl_umschreiben(o / "auftraege.jsonl", lambda a: _auftrag_ohne(a, kid, adresse, name))


def loeschen(kid):
    """Konto löschen (auf Wunsch der Person, #381). Ist es die einzige Organisator:in einer Reise mit weiteren Mitgliedern,
    KontoFehler „erst klären“ mit den Reisen. Sonst: Name in den übrigen Reisen durch „gelöschte Person“ ersetzen, die Ablage
    ohne Reise bereinigen (#694), Reisen nur mit dieser Person zur Löschung vormerken (ohne auslösendes Konto, Zurückholen
    geht nicht mehr) und in einer Transaktion jede Spur aus allen Tabellen der Kontendatenbank entfernen."""
    gesperrt, allein, bleiben = loeschen_pruefen(kid)
    if gesperrt:
        raise KontoFehler("konto.fehler.letzte_organisatorin", reisen=", ".join(gesperrt))
    k = konto(kid)
    try:
        _pseudonymisieren(kid, bleiben)
        _ablage_neu_bereinigen(kid, (k or {}).get("email"), (k or {}).get("name"))
    except Exception as f:   # noqa: BLE001  Speicher nicht grün oder nicht erreichbar: Konto bleibt, nichts halb gelöscht
        sys.stderr.write(f"account deletion {kid}: renaming failed: {type(f).__name__}: {f}\n")
        raise KontoFehler("konto.fehler.loeschen_spaeter") from f
    for r in allein:
        if not reise_vorgemerkt(r):
            loeschung_vormerken(r, None)
    with closing(db()) as v, v:
        e = k["email"] if k else ""
        meine = [m["reise"] for m in v.execute("SELECT reise FROM mitgliedschaften WHERE konto = ?", (kid,))]
        if k:   # Einladungen, die sie in ihren Reisen verschickt hat: der Name des Absenders wird ersetzt
            v.executemany("UPDATE einladungen SET von = ? WHERE von = ? AND reise = ?",
                          [(texte.t(texte.VORGABE_REISE, "konto.geloeschte_person"), k["name"], r) for r in meine])
        v.execute("DELETE FROM einladungen WHERE email = ? OR konto = ?", (e, kid))
        v.execute("DELETE FROM codes WHERE email = ? OR konto = ?", (e, kid))
        v.execute("DELETE FROM warteliste WHERE email = ?", (e,))
        v.execute("DELETE FROM versand WHERE schluessel IN (?, ?, ?)",
                  ("adresse:" + e, "warteliste:" + e, "betreiber_meldung:" + kid))
        v.execute("UPDATE reise_loeschung SET konto = NULL WHERE konto = ?", (kid,))
        # push_stand: Sammelliste und Merker versandter Mails des Kontos (engine/push.py, „sammel:<kid>“,
        # „mail:<meldung>:<kid>“); genau diese Kennung am Ende, kein Präfix einer anderen. Die übrigen Zeilen sind Server-Stand.
        v.execute("DELETE FROM push_stand WHERE schluessel = ? OR (schluessel LIKE 'mail:%' AND substr(schluessel, ?) = ?)",
                  ("sammel:" + kid, -(len(kid) + 1), ":" + kid))
        # oauth_clients: Registrierungen der Claude-App ohne Konto, Name oder Adresse; sie bleiben
        for t in ("sitzungen", "oauth_tokens", "oauth_codes", "mitgliedschaften", "anfragen", "kalender_abo", "push_abos",
                  "push_einstellungen", "push_warteschlange", "meldung_gelesen", "angelegte_reisen", "schreibvorgaenge",
                  "betreiber_meldungen", "profil", "hochladelinks", "geraetelog"):
            v.execute(f"DELETE FROM {t} WHERE konto = ?", (kid,))
        v.execute("DELETE FROM konten WHERE id = ?", (kid,))


def sperren(kid, gesperrt=True):
    with closing(db()) as v, v:
        v.execute("UPDATE konten SET gesperrt = ? WHERE id = ?", (1 if gesperrt else 0, kid))
        if gesperrt:
            _widerrufen(v, kid)
            v.execute("DELETE FROM push_abos WHERE konto = ?", (kid,))


def zusammenfuehren(von, nach):
    """Zwei Konten eines Menschen vereinen: Mitgliedschaften und Rechte gehen an `nach`, `von` wird gelöscht.
    Ist `nach` in einer Reise schon Mitglied, bleibt dessen Personen-Schlüssel."""
    if von == nach:
        raise KontoFehler("konto.fehler.dasselbe_konto")
    with closing(db()) as v, v:
        a = v.execute("SELECT * FROM konten WHERE id = ?", (von,)).fetchone()
        b = v.execute("SELECT * FROM konten WHERE id = ?", (nach,)).fetchone()
        if not a or not b:
            raise KontoFehler("konto.fehler.konto_nicht_gefunden")
        for m in v.execute("SELECT * FROM mitgliedschaften WHERE konto = ?", (von,)).fetchall():
            v.execute("DELETE FROM mitgliedschaften WHERE konto = ? AND reise = ?", (von, m["reise"]))
            v.execute("INSERT OR IGNORE INTO mitgliedschaften VALUES (?,?,?,?)",
                      (nach, m["reise"], m["schluessel"], m["seit"]))
        rechte = sorted(set(filter(None, (a["rechte"] + "," + b["rechte"]).split(","))))
        v.execute("UPDATE konten SET rechte = ? WHERE id = ?", (",".join(rechte), nach))
        v.execute("DELETE FROM anfragen WHERE konto = ?", (von,))
        v.execute("UPDATE push_abos SET konto = ? WHERE konto = ?", (nach, von))
        v.execute("DELETE FROM push_einstellungen WHERE konto = ?", (von,))
        v.execute("DELETE FROM push_warteschlange WHERE konto = ?", (von,))
        v.execute("INSERT OR IGNORE INTO meldung_gelesen (konto, meldung, wann) SELECT ?, meldung, wann FROM meldung_gelesen "
                  "WHERE konto = ?", (nach, von))
        v.execute("DELETE FROM meldung_gelesen WHERE konto = ?", (von,))
        v.execute("DELETE FROM geraetelog WHERE konto = ?", (von,))        # #784: technisches Geräteprotokoll, nichts zum Mitnehmen
        # Profil (#12): Einträge hängen um, Kennungen bleiben; die Obergrenze gilt hier nicht, nichts geht verloren
        v.execute("UPDATE profil SET konto = ? WHERE konto = ?", (nach, von))
        _widerrufen(v, von)
        v.execute("DELETE FROM konten WHERE id = ?", (von,))


# ---------------------------------------------------------------- Profil je Person (#12)
# Ein Kontodatum wie Sitzungen, kein Teil einer Reise. Jede Abfrage filtert mit der Kennung des Kontos (WHERE konto = ?);
# es gibt keine Funktion, die Einträge ohne Konto liest. Die Software prüft nur Pflichtfelder, Längen und Anzahl, nie den
# Inhalt und nie einen Bereichsnamen. Profiltexte erscheinen nie in Protokollen oder Meldungen.

PROFIL_MUSTER = re.compile(r"^PR-(\d{1,12})\Z")


def _profil_eintrag(z):
    return {"id": f"PR-{z['id']}", "bereich": z["bereich"], "text": z["text"], "herkunft": z["herkunft"],
            "datum": z["datum"]}


def _profil_nummer(eid):
    """PR-<n> als Zahl; alles andere gilt als unbekannter Eintrag."""
    m = PROFIL_MUSTER.match(str(eid or "").strip())
    if not m:
        raise KontoFehler("konto.fehler.profil_unbekannt", id=str(eid or "")[:40])
    return int(m.group(1))


def _profil_feld(roh, grenze):
    wert_ = str(roh if roh is not None else "").strip()
    if not wert_:
        raise KontoFehler("konto.fehler.profil_leer")
    if grenze and len(wert_) > grenze:
        raise KontoFehler("konto.fehler.profil_zu_lang", max=grenze)
    return wert_


def _profil_zeile(v, kid, n, eid):
    z = v.execute("SELECT * FROM profil WHERE id = ? AND konto = ?", (n, kid)).fetchone()
    if not z:   # fremd oder unbekannt: derselbe Satz, nichts verrät ein anderes Konto
        raise KontoFehler("konto.fehler.profil_unbekannt", id=str(eid).strip())
    return z


def profil_liste(kid):
    """Einträge im Profil eines Kontos, nach Nummer aufsteigend."""
    with closing(db()) as v:
        return [_profil_eintrag(z) for z in v.execute("SELECT * FROM profil WHERE konto = ? ORDER BY id", (kid,))]


def profil_setzen(kid, bereich, text, herkunft, id=None):  # noqa: A002  (Name wie der Parameter des Werkzeugs)
    """Neuen Eintrag anlegen oder (mit id) einen eigenen Eintrag ändern; das Datum setzt Frieda. -> Eintrag"""
    bereich = _profil_feld(bereich, instanz.grenze_profil_bereich())
    text = _profil_feld(text, instanz.grenze_profil_text())
    herkunft = _profil_feld(herkunft, None)
    n = _profil_nummer(id) if id not in (None, "") else None
    with closing(db()) as v, v:
        v.execute("BEGIN IMMEDIATE")   # Zählen und Einfügen unter derselben Schreibsperre (#578)
        if n is not None:
            _profil_zeile(v, kid, n, id)
            v.execute("UPDATE profil SET bereich = ?, text = ?, herkunft = ?, datum = ? WHERE id = ? AND konto = ?",
                      (bereich, text, herkunft, _datum(), n, kid))
        else:
            anzahl = v.execute("SELECT COUNT(*) FROM profil WHERE konto = ?", (kid,)).fetchone()[0]
            if anzahl >= instanz.grenze_profil_eintraege():
                raise KontoFehler("konto.fehler.profil_voll", max=instanz.grenze_profil_eintraege())
            n = v.execute("INSERT INTO profil (konto, bereich, text, herkunft, datum) VALUES (?, ?, ?, ?, ?)",
                          (kid, bereich, text, herkunft, _datum())).lastrowid
        return _profil_eintrag(_profil_zeile(v, kid, n, id))


def profil_aendern(kid, id, text):  # noqa: A002
    """Nur den Text eines eigenen Eintrags ändern (Mein Konto); Herkunft bleibt, das Datum wird erneuert. -> Eintrag"""
    text = _profil_feld(text, instanz.grenze_profil_text())
    n = _profil_nummer(id)
    with closing(db()) as v, v:
        _profil_zeile(v, kid, n, id)
        v.execute("UPDATE profil SET text = ?, datum = ? WHERE id = ? AND konto = ?", (text, _datum(), n, kid))
        return _profil_eintrag(_profil_zeile(v, kid, n, id))


def profil_entfernen(kid, id):  # noqa: A002
    """Einen eigenen Eintrag wirklich löschen (Art. 17 DSGVO, Product Owner 1.11.2026)."""
    n = _profil_nummer(id)
    with closing(db()) as v, v:
        _profil_zeile(v, kid, n, id)
        v.execute("DELETE FROM profil WHERE id = ? AND konto = ?", (n, kid))


# ---------------------------------------------------------------- Rechte und Anfragen

def recht(k, r):
    return bool(k) and not k.get("gesperrt") and r in k.get("rechte", [])


# ---------------------------------------------------------------- Grenzen je Konto (#380)

SCHREIB_FENSTER = 3600   # Sekunden: gleitendes Fenster der Schreibgrenze


def reisegrenze_erreicht(k):
    """Hat das Konto so viele Reisen angelegt, wie die Instanz erlaubt (instanz.grenze_reisen)? Betreiber nie.
    Gezählt werden angenommene Anfragen, dauerhaft, ohne Fenster."""
    if recht(k, "betreiber"):
        return False
    with closing(db()) as v:
        n = v.execute("SELECT COUNT(*) FROM angelegte_reisen WHERE konto = ?", (k["id"],)).fetchone()[0]
    return n >= instanz.grenze_reisen()


def reise_vormerken(k, pfad_):
    """Eine angenommene Reiseanfrage des Kontos zählen."""
    with closing(db()) as v, v:
        v.execute("INSERT INTO angelegte_reisen VALUES (?, ?, ?)", (k["id"], pfad_, _jetzt()))


def schreibgrenze(k):
    """None, wenn das Konto schreiben darf; sonst die Wartezeit in Sekunden, bis der älteste Eintrag im Fenster frei wird.
    Betreiber immer frei. Einträge älter als das Fenster werden dabei gelöscht."""
    if recht(k, "betreiber"):
        return None
    t = _jetzt()
    with closing(db()) as v, v:
        v.execute("DELETE FROM schreibvorgaenge WHERE zeit <= ?", (t - SCHREIB_FENSTER,))
        n, aeltester = v.execute("SELECT COUNT(*), MIN(zeit) FROM schreibvorgaenge WHERE konto = ?", (k["id"],)).fetchone()
    if n < instanz.grenze_schreiben():
        return None
    return max(1, aeltester + SCHREIB_FENSTER - t)


def schreiben_vormerken(k):
    """Einen angenommenen schreibenden Werkzeugaufruf des Kontos zählen."""
    with closing(db()) as v, v:
        v.execute("INSERT INTO schreibvorgaenge VALUES (?, ?)", (k["id"], _jetzt()))


def recht_setzen(kid, r, an=True):
    if r not in RECHTE:
        raise ValueError(r)
    with closing(db()) as v, v:
        z = v.execute("SELECT rechte FROM konten WHERE id = ?", (kid,)).fetchone()
        if not z:
            raise KontoFehler("konto.fehler.konto_nicht_gefunden")
        rechte = set(filter(None, z["rechte"].split(",")))
        rechte = rechte | {r} if an else rechte - {r}
        v.execute("UPDATE konten SET rechte = ? WHERE id = ?", (",".join(sorted(rechte)), kid))


def reisen_anlegen_anfragen(kid):
    """Bitte „Ich möchte Reisen anlegen“. -> 'offen' | 'schon_erlaubt' | 'abgelehnt' (eine Ablehnung bleibt).

    Wurde das Recht nach einer Freischaltung entzogen, öffnet die Bitte neu: ein Entzug ist keine Ablehnung (#695)."""
    with closing(db()) as v, v:
        k = v.execute("SELECT rechte FROM konten WHERE id = ?", (kid,)).fetchone()
        if not k:
            raise KontoFehler("konto.fehler.konto_nicht_gefunden")
        if "reise_anlegen" in k["rechte"].split(","):
            return "schon_erlaubt"
        z = v.execute("SELECT status FROM anfragen WHERE konto = ?", (kid,)).fetchone()
        if z and z["status"] == "freigeschaltet":
            v.execute("UPDATE anfragen SET status = 'offen', erstellt = ?, entschieden = NULL WHERE konto = ?",
                      (_datum(), kid))
            return "offen"
        if z:
            return z["status"]
        v.execute("INSERT INTO anfragen (konto, erstellt) VALUES (?, ?)", (kid, _datum()))
        return "offen"


def anfragen(nur_offen=True):
    with closing(db()) as v:
        sql = "SELECT a.*, k.email, k.name FROM anfragen a JOIN konten k ON k.id = a.konto"
        sql += " WHERE a.status = 'offen'" if nur_offen else ""
        return [dict(z) for z in v.execute(sql + " ORDER BY a.erstellt")]


def freischalten(kid, ja=True):
    """Bitte entscheiden (Betreiber): ja = Recht reise_anlegen, nein = Bitte abgelehnt."""
    recht_setzen(kid, "reise_anlegen", ja)
    with closing(db()) as v, v:
        v.execute("INSERT INTO anfragen (konto, erstellt, status, entschieden) VALUES (?,?,?,?) "
                  "ON CONFLICT (konto) DO UPDATE SET status = excluded.status, entschieden = excluded.entschieden",
                  (kid, _datum(), "freigeschaltet" if ja else "abgelehnt", _datum()))


# ---------------------------------------------------------------- Meldungen an den Betreiber (#530)
# Fehler, Wünsche und Fragen zu Frieda selbst aus der Claude-App (Konto-Werkzeug an_frieda_melden): eine Zeile je Meldung,
# eine Mail an jedes Betreiber-Konto mit der Adresse der Person als Antwortadresse. Abgehakt wird mit dem Verweis auf das
# Issue im privaten Repo der Instanz (konten.py meldung-erledigt).

def an_betreiber_melden(k, art, text, reise=None, zusammenhang=None, issue_anlegen=None):
    """Meldung des Kontos an den Betreiber ablegen und mailen. -> Nummer der Meldung oder KontoFehler.
    Die Zeile ist gespeichert, bevor Mails gehen; ein Mailfehler verliert die Meldung nicht (Zeile auf stderr).
    issue_anlegen (#587): Aufruf ohne Argumente, der aus der öffentlichen Fassung ein Issue für die Entwicklung anlegt und
    dessen Adresse liefert. Gelingt er, ist die Meldung damit abgehakt und es geht keine Mail; scheitert er (Ausnahme oder
    keine Adresse), geht die Mail wie ohne ihn."""
    text = (text if isinstance(text, str) else "").strip()
    zusammenhang = (zusammenhang if isinstance(zusammenhang, str) else "").strip()
    if not text:
        raise KontoFehler("konto.betreiber_meldung.leer")
    if len(text) > BETREIBER_MELDUNG_MAX or len(zusammenhang) > BETREIBER_MELDUNG_MAX:
        raise KontoFehler("konto.betreiber_meldung.zu_lang", max=BETREIBER_MELDUNG_MAX)
    if art not in BETREIBER_MELDUNG_ARTEN:
        raise KontoFehler("konto.betreiber_meldung.art")
    reise = reise if isinstance(reise, str) else ""
    schluessel = "betreiber_meldung:" + k["id"]
    with closing(db()) as v, v:
        if _begrenzt(v, schluessel, JE_KONTO_MELDUNGEN):
            raise KontoFehler("konto.betreiber_meldung.grenze", n=JE_KONTO_MELDUNGEN[0])
        nr = v.execute("INSERT INTO betreiber_meldungen (konto, reise, art, text, zusammenhang, zeit) VALUES (?,?,?,?,?,?)",
                       (k["id"], reise, art, text, zusammenhang, _jetzt())).lastrowid
        v.execute("INSERT INTO versand VALUES (?, ?)", (schluessel, _jetzt()))
        betreiber = [_konto_dict(z) for z in v.execute(
            "SELECT * FROM konten WHERE gesperrt = 0 AND ',' || rechte || ',' LIKE '%,betreiber,%' ORDER BY angelegt, id")]
    if issue_anlegen is not None:
        try:
            adresse = issue_anlegen()
        except Exception as f:   # jeder Fehler beim Anlegen: die Meldung geht wie ohne Anbindung per Mail
            sys.stderr.write(f"operator report {nr}: issue failed: {type(f).__name__}: {f}\n")
            adresse = None
        if adresse:
            betreiber_meldung_erledigt(nr, adresse)
            return nr
    for b in betreiber:
        if not recht(b, "betreiber"):
            continue
        sprache = b.get("sprache") or texte.VORGABE_REISE
        art_text = texte.datenwert(sprache, art)
        try:
            mail_senden(b["email"], texte.t(sprache, "konto.betreiber_meldung.mail_betreff", nr=nr, art=art_text),
                        texte.t(sprache, "konto.betreiber_meldung.mail_text", nr=nr, name=k["name"], email=k["email"],
                                art=art_text, reise=reise or "-", text=text, zusammenhang=zusammenhang or "-"),
                        antwort_an=k["email"])
        except KontoFehler as f:
            sys.stderr.write(f"operator report {nr}: mail failed: {f.schluessel}\n")
    return nr


def betreiber_sprache():
    """Sprache des ältesten nicht gesperrten Betreiber-Kontos (Etiketten und Fußtext der Issues, #587), sonst der Rückfall."""
    with closing(db()) as v:
        for z in v.execute("SELECT * FROM konten WHERE gesperrt = 0 AND ',' || rechte || ',' LIKE '%,betreiber,%' "
                           "ORDER BY angelegt, id"):
            b = _konto_dict(z)
            if recht(b, "betreiber") and b.get("sprache") in texte.SPRACHEN:
                return b["sprache"]
    return texte.VORGABE_REISE


def betreiber_meldungen(alle=False):
    """Meldungen an den Betreiber, älteste zuerst, mit Name und Adresse des Kontos; ohne alle nur offene."""
    sql = ("SELECT m.*, k.name, k.email FROM betreiber_meldungen m LEFT JOIN konten k ON k.id = m.konto"
           + ("" if alle else " WHERE m.issue IS NULL") + " ORDER BY m.id")
    with closing(db()) as v:
        return [dict(z) for z in v.execute(sql)]


def betreiber_meldung_erledigt(nr, issue):
    """Meldung abhaken mit dem Verweis auf das Issue. -> False, wenn es die Meldung nicht gibt."""
    issue = (issue if isinstance(issue, str) else "").strip()
    if not issue:
        raise KontoFehler("konto.betreiber_meldung.issue_fehlt")
    with closing(db()) as v, v:
        return v.execute("UPDATE betreiber_meldungen SET issue = ? WHERE id = ?", (issue, nr)).rowcount > 0


def eigene_betreiber_meldungen(kid):
    """Meldungen des Kontos für den Export: ohne Nummer und ohne Verweis auf das Issue (er gehört dem Betreiber)."""
    with closing(db()) as v:
        return [{"art": z["art"], "text": z["text"], "zusammenhang": z["zusammenhang"], "reise": z["reise"],
                 "zeit": z["zeit"], "erledigt": z["issue"] is not None}
                for z in v.execute("SELECT * FROM betreiber_meldungen WHERE konto = ? ORDER BY id", (kid,))]


# ---------------------------------------------------------------- Warteliste (#382)
# Wer sich einträgt, bekommt einen Bestätigungslink (Double-Opt-In, 7 Tage, einmal); erst bestätigte Einträge sieht der
# Betreiber. Die Freigabe schickt die Mail „Du bist dabei“ und gibt das Recht reise_anlegen, sofort oder beim ersten
# Anmelden. Die freie Anmeldung bleibt offen; die Warteliste steuert nur, wer Reisen anlegen darf.

def _mail_eingerichtet():
    return bool(os.environ.get("FR_MAIL_DATEI") or (os.environ.get("FR_SMTP_HOST") and os.environ.get("FR_ABSENDER")))


def warteliste_eintragen(roh, ip="", sprache=None):
    """Adresse auf die Warteliste setzen und den Bestätigungslink schicken. Gibt nie etwas zurück, das den Stand verrät:
    Eine bestätigte (oder freigegebene) Adresse bekommt keine Mail mehr, eine unbestätigte ihren Link erneut."""
    sprache = sprache if texte.gueltig(sprache or "") else texte.VORGABE_REISE
    wort = secrets.token_urlsafe(24)
    jetzt = _jetzt()
    with closing(db()) as v, v:
        e = adresse(roh)            # Prüfungen vor jedem Schreiben: eine Ablehnung speichert nichts
        if not _mail_eingerichtet():
            raise KontoFehler("konto.fehler.mail_nicht_eingerichtet")
        v.execute("DELETE FROM warteliste WHERE bestaetigt IS NULL AND ablauf < ?", (jetzt,))
        # Die Begrenzung zählt jeden Versuch, vor jeder Unterscheidung nach dem Stand: sonst verriete sie ihn
        if _begrenzt(v, "warteliste:" + e, JE_ADRESSE) or (ip and _begrenzt(v, "warteliste-ip:" + ip, JE_IP)):
            raise KontoFehler("konto.fehler.zu_viele_codes")
        # Tagesgrenze (#534): vor jedem Schreiben und jeder Unterscheidung nach dem Stand, gleich für jede Adresse
        if v.execute("SELECT COUNT(*) FROM versand WHERE schluessel = ? AND zeit >= ?",
                     (WARTELISTE_TAG, _tagesbeginn())).fetchone()[0] >= instanz.grenze_warteliste_tag():
            raise KontoFehler("konto.fehler.warteliste_tag_voll")
        v.execute("INSERT INTO versand VALUES (?, ?)", ("warteliste:" + e, jetzt))
        if ip:
            v.execute("INSERT INTO versand VALUES (?, ?)", ("warteliste-ip:" + ip, jetzt))
        z = v.execute("SELECT bestaetigt FROM warteliste WHERE email = ?", (e,)).fetchone()
        if z and z["bestaetigt"] is not None:
            return None                                  # bestätigt oder freigegeben: keine Mail mehr
        ablauf = jetzt + WARTELISTE_TAGE * 86400
        if z:
            v.execute("UPDATE warteliste SET hash = ?, ablauf = ?, sprache = ? WHERE email = ?",
                      (_hash("warteliste", wort), ablauf, sprache, e))
        else:
            if v.execute("SELECT COUNT(*) FROM warteliste WHERE bestaetigt IS NULL").fetchone()[0] \
                    >= WARTELISTE_MAX_UNBESTAETIGT:
                raise KontoFehler("konto.fehler.warteliste_voll")
            v.execute("INSERT INTO warteliste (email, sprache, erstellt, hash, ablauf) VALUES (?,?,?,?,?)",
                      (e, sprache, jetzt, _hash("warteliste", wort), ablauf))
        v.execute("INSERT INTO versand VALUES (?, ?)", (WARTELISTE_TAG, jetzt))   # jede ausgelöste Mail zählt
    zeilen = [texte.t(sprache, "mail.warteliste.zeile_link", tage=WARTELISTE_TAGE),
              f"{basis()}/warteliste/bestaetigen/{wort}", "", texte.t(sprache, "mail.warteliste.zeile_loeschen")]
    mail_senden(e, texte.t(sprache, "mail.warteliste.betreff"), "\n".join(zeilen))
    return None


def warteliste_tagesgrenze_merken():
    """True genau einmal je UTC-Kalendertag: dann meldet der Aufrufer die erreichte Tagesgrenze dem Betreiber (#534).
    Prüfen und Einfügen in einer einzigen Anweisung; die Schreibsperre der Datenbank macht beides atomar."""
    with closing(db()) as v, v:
        c = v.execute("INSERT INTO versand SELECT ?, ? WHERE NOT EXISTS "
                      "(SELECT 1 FROM versand WHERE schluessel = ? AND zeit >= ?)",
                      (WARTELISTE_TAG_GEMELDET, _jetzt(), WARTELISTE_TAG_GEMELDET, _tagesbeginn()))
        return c.rowcount == 1


def _warteliste_wort(v, wort):
    """Unbestätigter, noch gültiger Eintrag zum Wort aus dem Link oder None."""
    if not isinstance(wort, str) or not 20 <= len(wort) <= 100:
        return None
    return v.execute("SELECT * FROM warteliste WHERE hash = ? AND bestaetigt IS NULL AND ablauf >= ?",
                     (_hash("warteliste", wort), _jetzt())).fetchone()


def warteliste_wort_gilt(wort):
    """Gilt der Link noch? Ändert nichts (Mailprogramme rufen Links vorab auf)."""
    with closing(db()) as v:
        return _warteliste_wort(v, wort) is not None


def warteliste_bestaetigen(wort):
    """Bestätigt den Eintrag zum Wort aus dem Link (einmal, 7 Tage). -> {email, sprache} oder KontoFehler."""
    with closing(db()) as v, v:
        z = _warteliste_wort(v, wort)
        if not z:
            raise KontoFehler("konto.fehler.warteliste_link")
        v.execute("UPDATE warteliste SET bestaetigt = ?, hash = NULL WHERE email = ?", (_jetzt(), z["email"]))
        return {"email": z["email"], "sprache": z["sprache"]}


def warteliste():
    """Bestätigte, noch nicht freigegebene Einträge, älteste zuerst."""
    with closing(db()) as v:
        return [{"email": z["email"], "sprache": z["sprache"], "bestaetigt": _datum(z["bestaetigt"])}
                for z in v.execute("SELECT * FROM warteliste WHERE bestaetigt IS NOT NULL AND freigegeben IS NULL "
                                   "ORDER BY bestaetigt, erstellt")]


def warteliste_unbestaetigt():
    """Zahl der unbestätigten, noch gültigen Einträge."""
    with closing(db()) as v:
        return v.execute("SELECT COUNT(*) FROM warteliste WHERE bestaetigt IS NULL AND ablauf >= ?",
                         (_jetzt(),)).fetchone()[0]


def freigeben(roh):
    """Bestätigten Eintrag freigeben (Betreiber): Recht reise_anlegen (sofort bei vorhandenem Konto, sonst beim ersten
    Anmelden) und Mail „Du bist dabei“ in der Sprache des Eintrags. -> True; False, wenn schon freigegeben.
    Erst die Mail, dann die Freigabe: Scheitert der Versand, bleibt der Eintrag wartend und der Fehler geht an den Aufrufer
    (die Mail nicht in der offenen Schreibsperre: ein langsamer SMTP-Server hielte sonst jede Anmeldung auf)."""
    e = adresse(roh)
    with closing(db()) as v:
        z = v.execute("SELECT * FROM warteliste WHERE email = ?", (e,)).fetchone()
    if not z or z["bestaetigt"] is None:
        raise KontoFehler("konto.fehler.warteliste_nicht_bestaetigt")
    if z["freigegeben"] is not None:
        return False
    sprache = z["sprache"] if texte.gueltig(z["sprache"]) else texte.VORGABE_REISE
    zeilen = [texte.t(sprache, "mail.freigabe.zeile_anmelden"), f"{basis()}/anmelden", "",
              texte.t(sprache, "mail.freigabe.zeile_claude")]
    mail_senden(e, texte.t(sprache, "mail.freigabe.betreff"), "\n".join(zeilen))
    with closing(db()) as v, v:
        if v.execute("UPDATE warteliste SET freigegeben = ? WHERE email = ? AND freigegeben IS NULL",
                     (_jetzt(), e)).rowcount == 0:
            return False     # gleichzeitig schon freigegeben (oder gelöscht)
        k = v.execute("SELECT id, rechte FROM konten WHERE email = ?", (e,)).fetchone()
        if k:   # in derselben Verbindung: eine zweite schreibende wartete hier auf diese
            rechte = set(filter(None, k["rechte"].split(","))) | {"reise_anlegen"}
            v.execute("UPDATE konten SET rechte = ? WHERE id = ?", (",".join(sorted(rechte)), k["id"]))
    return True


# ---------------------------------------------------------------- Mitgliedschaften und Einladungen

def mitgliedschaften(kid):
    with closing(db()) as v:
        return [dict(z) for z in v.execute("SELECT reise, schluessel, seit FROM mitgliedschaften WHERE konto = ? "
                                           "ORDER BY seit", (kid,))]


def mitglied(kid, reise):
    """Personen-Schlüssel des Kontos in der Reise oder None."""
    with closing(db()) as v:
        z = v.execute("SELECT schluessel FROM mitgliedschaften WHERE konto = ? AND reise = ?",
                      (kid, reise)).fetchone()
        return z["schluessel"] if z else None


def konto_von_person(reise, schluessel):
    with closing(db()) as v:
        z = v.execute("SELECT konto FROM mitgliedschaften WHERE reise = ? AND schluessel = ?",
                      (reise, schluessel)).fetchone()
        return z["konto"] if z else None


def zugangsstand(reise):
    """Zugang der Personen einer Reise -> {schluessel: "angemeldet" | "eingeladen"}; wer fehlt, hat keinen eigenen Zugang.
    Nur Organisator:innen bekommen das zu sehen (#406); Adressen gibt diese Funktion nicht heraus."""
    stand = {}
    with closing(db()) as v:
        for z in v.execute("SELECT schluessel FROM einladungen WHERE reise = ? AND eingeloest IS NULL AND ablauf >= ?",
                           (reise, _jetzt())):
            stand[z["schluessel"]] = "eingeladen"
        for z in v.execute("SELECT schluessel FROM mitgliedschaften WHERE reise = ?", (reise,)):
            stand[z["schluessel"]] = "angemeldet"
    return stand


def verknuepfen(kid, reise, schluessel):
    """Konto direkt mit einer Person der Reise verknüpfen (z. B. wer eine Reise anlegt, ist dort Organisator:in)."""
    if not REISE_MUSTER.match(reise or "") or not PERSON_MUSTER.match(schluessel or ""):
        raise KontoFehler("konto.fehler.reise_person_ungueltig")
    with closing(db()) as v, v:
        if not v.execute("SELECT id FROM konten WHERE id = ?", (kid,)).fetchone():
            raise KontoFehler("konto.fehler.konto_nicht_gefunden")
        belegt = v.execute("SELECT konto FROM mitgliedschaften WHERE reise = ? AND schluessel = ?",
                           (reise, schluessel)).fetchone()
        if belegt and belegt["konto"] != kid:
            raise KontoFehler("konto.fehler.person_verknuepft")
        v.execute("INSERT OR IGNORE INTO mitgliedschaften VALUES (?,?,?,?)", (kid, reise, schluessel, _datum()))


def entfernen(reise, schluessel):
    """Nimmt die Person aus der Reise (Verknüpfung weg, offene Einladungen ungültig). -> ob es etwas gab."""
    with closing(db()) as v, v:
        n = v.execute("DELETE FROM mitgliedschaften WHERE reise = ? AND schluessel = ?", (reise, schluessel)).rowcount
        n += v.execute("DELETE FROM einladungen WHERE reise = ? AND schluessel = ? AND eingeloest IS NULL",
                       (reise, schluessel)).rowcount
        v.execute("DELETE FROM hochladelinks WHERE reise = ? AND person = ?", (reise, schluessel))   # #582
        return n > 0



def mitglieder(reise):
    """Konten der Reise mit ihrem Personen-Schlüssel -> [{konto, schluessel}], in der Reihenfolge des Beitritts."""
    with closing(db()) as v:
        return [dict(z) for z in v.execute("SELECT konto, schluessel FROM mitgliedschaften WHERE reise = ? ORDER BY seit, konto",
                                           (reise,))]


# ---------------------------------------------------------------- Reise löschen (#381)
# Eine Organisator:in merkt eine Reise zur Löschung vor; ab dann ist sie überall wie nicht vorhanden (Speicherliste,
# Konnektor, Schreibweg, Veröffentlichen, Wächter). Bis zum Fristende (instanz.loeschfrist_tage, Vorgabe 14 Tage) kann
# eine Organisator:in sie zurückholen; danach entfernt der tägliche Lauf des Wächters sie endgültig und trägt sie ins
# Löschprotokoll ein (nur Kennung und Datum), das sie nach dem Rückspielen einer alten Sicherung erneut entfernen lässt.
# Ob eine Reise vorgemerkt oder entfernt ist, sagt allein reise_vorgemerkt (auch für den Export, #498).

def loeschung_vormerken(reise, kid):
    """Reise zur Löschung vormerken -> {reise, konto, wann, frist} (Sekunden, UTC). Schon vorgemerkt oder entfernt:
    KontoFehler, die erste Frist bleibt. Rollen prüft der Aufrufer (nur Organisator:innen)."""
    if not REISE_MUSTER.match(reise or ""):
        raise KontoFehler("konto.fehler.reise_person_ungueltig")
    t = _jetzt()
    z = {"reise": reise, "konto": kid or None, "wann": t, "frist": t + instanz.loeschfrist_tage() * 86400}
    with closing(db()) as v, v:
        if v.execute("SELECT 1 FROM loeschprotokoll WHERE reise = ?", (reise,)).fetchone():
            raise KontoFehler("konto.fehler.reise_schon_vorgemerkt")
        try:
            v.execute("INSERT INTO reise_loeschung (reise, konto, wann, frist) VALUES (?,?,?,?)",
                      (reise, z["konto"], z["wann"], z["frist"]))
        except sqlite3.IntegrityError:
            raise KontoFehler("konto.fehler.reise_schon_vorgemerkt") from None
    return z


def loeschung_zurueckholen(reise, kid):
    """Vormerkung aufheben, nur vor dem Fristende -> die aufgehobene Zeile. Nicht vorgemerkt oder Frist vorbei: KontoFehler.
    Rollen prüft der Aufrufer (nur Organisator:innen); kid ist das Konto, das zurückholt."""
    with closing(db()) as v, v:
        z = v.execute("SELECT * FROM reise_loeschung WHERE reise = ?", (reise or "",)).fetchone()
        if not z:
            raise KontoFehler("konto.fehler.reise_nicht_vorgemerkt")
        if z["frist"] <= _jetzt():
            raise KontoFehler("konto.fehler.frist_vorbei")
        v.execute("DELETE FROM reise_loeschung WHERE reise = ?", (reise,))
        return dict(z) | {"zurueck": kid}


def loeschungen():
    """Alle vorgemerkten Reisen -> [{reise, konto, wann, frist}], die zuerst vorgemerkte zuerst."""
    if not pfad().exists():
        return []
    with closing(db()) as v:
        return [dict(z) for z in v.execute("SELECT reise, konto, wann, frist FROM reise_loeschung ORDER BY wann, reise")]


def vorgemerkte_reisen():
    """Menge der vorgemerkten und der schon entfernten Reisen; liest nur (ohne Datenbank: leer, legt keine an)."""
    if not pfad().exists():
        return set()
    with closing(db()) as v:
        return {z[0] for z in v.execute("SELECT reise FROM reise_loeschung UNION SELECT reise FROM loeschprotokoll")}


def reise_vorgemerkt(reise):
    """Ist die Reise zur Löschung vorgemerkt oder schon entfernt? Die eine Abfrage für alle Aufrufer (#381, Export #498):
    wahr heißt, die Reise verhält sich wie nicht vorhanden."""
    if not pfad().exists():
        return False
    with closing(db()) as v:
        return v.execute("SELECT 1 FROM reise_loeschung WHERE reise = ? UNION SELECT 1 FROM loeschprotokoll WHERE reise = ?",
                         (reise, reise)).fetchone() is not None


def faellige_loeschungen():
    """Reisen, deren Schonfrist abgelaufen ist (für den täglichen Lauf des Wächters), die älteste zuerst."""
    if not pfad().exists():
        return []
    with closing(db()) as v:
        return [z[0] for z in v.execute("SELECT reise FROM reise_loeschung WHERE frist <= ? ORDER BY frist, reise",
                                        (_jetzt(),))]


def loeschung_abschliessen(reise):
    """Nach dem endgültigen Entfernen: Zeile der Vormerkung weg, Eintrag ins Löschprotokoll (nur Kennung und Datum), und
    alles mit Bezug zur Reise in der Kontendatenbank: Mitgliedschaften, Einladungen, Push-Abos ihrer Seite, wartende
    Push-Nachrichten und Zählzeilen der Einladungen. angelegte_reisen bleibt (Grenze je Konto, #380)."""
    with closing(db()) as v, v:
        v.execute("DELETE FROM reise_loeschung WHERE reise = ?", (reise,))
        for t in ("mitgliedschaften", "einladungen", "push_abos", "push_warteschlange", "hochladelinks", "bild_loeschungen"):
            v.execute(f"DELETE FROM {t} WHERE reise = ?", (reise,))
        v.execute("DELETE FROM versand WHERE schluessel = ?", ("einladung:" + reise,))
        v.execute("INSERT OR IGNORE INTO loeschprotokoll (reise, datum) VALUES (?, ?)", (reise, _datum()[:10]))


def loeschprotokoll():
    """Kennungen aller endgültig entfernten Reisen, sortiert."""
    if not pfad().exists():
        return []
    with closing(db()) as v:
        return [z[0] for z in v.execute("SELECT reise FROM loeschprotokoll ORDER BY reise")]


# ---------------------------------------------------------------- Eigene Fotos (#582)
# Löschprotokoll der endgültig entfernten eigenen Fotos (nur Reise, Bild-ID und Datum): Nach dem Rückspielen einer alten
# Sicherung des Reisespeichers entfernt der tägliche Lauf des Wächters sie erneut (waechter.bildloeschungen_nachholen).
# Hochlade-Links aus dem Chat: der Token steht nur als sha256 in der Datenbank (wie Anmeldecode und Einladung), gilt
# HOCHLADELINK_MINUTEN Minuten und für HOCHLADELINK_FOTOS Fotos, ist an Reise und Person gebunden und erlaubt nur das Hochladen;
# die Rolle prüft der Rückmeldedienst bei jedem Foto neu.
HOCHLADELINK_MINUTEN = 30
HOCHLADELINK_FOTOS = 10
TOKEN_MUSTER = re.compile(r"^[A-Za-z0-9_-]{20,100}\Z")


# Spalten, die ältere Datenbanken nachträglich bekommen (db()): pruefsummen bindet einen Eintrag an das Foto (sha256 der
# Fassungen in allen Versionen beim Entfernen, durch Komma getrennt; leer bei Zeilen von vorher), bestaetigt ist 0, solange
# der Vorgang von bild_entfernen noch nicht festgeschrieben ist (Vormerkung vor dem Vorgang, #582), vorgemerkt ist der
# Zeitpunkt der Vormerkung (Sekunden wie _jetzt; 0 bei Zeilen von vor #649, sie gelten damit als älter als jede Frist).
BILD_LOESCHUNG_SPALTEN = ("pruefsummen TEXT NOT NULL DEFAULT ''", "bestaetigt INTEGER NOT NULL DEFAULT 1",
                          "vorgemerkt REAL NOT NULL DEFAULT 0")
# Erst nach dieser Frist (Sekunden) verwirft der Wächter eine Vormerkung ohne festgeschriebenen Vorgang (#649); weit über der
# Dauer eines Schreibvorgangs, damit ein Lauf mitten im Vorgang die junge Vormerkung nicht wegnimmt.
BILD_VORMERKUNG_FRIST = 3600


def _bild_kennung_pruefen(reise, bid):
    if not REISE_MUSTER.match(reise or "") or not re.fullmatch(r"BI-\d+", bid or ""):
        raise ValueError(f"invalid image: {reise!r} {bid!r}")


def bild_loeschung_vormerken(reise, bid, pruefsummen=()):
    """Vor dem Vorgang von bild_entfernen (#582): Eintrag ins Löschprotokoll, noch unbestätigt, mit den Prüfsummen der
    Fassungen (Bindung an genau dieses Foto). Steht das Bild schon bestätigt im Protokoll, bleibt es bestätigt; die
    Prüfsummen kommen dazu. Der Zeitpunkt der Vormerkung (vorgemerkt) wird gesetzt und bei einer schon bestehenden
    unbestätigten Zeile aufgefrischt, damit sie nicht das Alter einer liegengebliebenen erbt (#649). -> True, wenn die Zeile
    neu ist (nur dann nimmt bild_loeschung_verwerfen sie wieder weg)."""
    _bild_kennung_pruefen(reise, bid)
    with closing(db()) as v, v:
        v.execute("BEGIN IMMEDIATE")
        alt = v.execute("SELECT pruefsummen FROM bild_loeschungen WHERE reise = ? AND bild = ?", (reise, bid)).fetchone()
        summen = ",".join(sorted(set(filter(None, (alt[0] if alt else "").split(","))) | set(pruefsummen)))
        if alt:
            v.execute("UPDATE bild_loeschungen SET pruefsummen = ?, "
                      "vorgemerkt = CASE WHEN bestaetigt = 0 THEN ? ELSE vorgemerkt END WHERE reise = ? AND bild = ?",
                      (summen, _jetzt(), reise, bid))
            return False
        v.execute("INSERT INTO bild_loeschungen (reise, bild, datum, pruefsummen, bestaetigt, vorgemerkt) "
                  "VALUES (?, ?, ?, ?, 0, ?)", (reise, bid, _datum()[:10], summen, _jetzt()))
        return True


def bild_loeschung_bestaetigen(reise, bid, pruefsummen=()):
    """Nach dem festgeschriebenen Vorgang (oder wenn der Wächter ihn im neuesten Stand findet): Eintrag bestätigt. Fehlt die
    Zeile (der Wächter hat eine Vormerkung dazwischen verworfen), wird sie neu angelegt."""
    _bild_kennung_pruefen(reise, bid)
    with closing(db()) as v, v:
        v.execute("BEGIN IMMEDIATE")
        alt = v.execute("SELECT pruefsummen FROM bild_loeschungen WHERE reise = ? AND bild = ?", (reise, bid)).fetchone()
        summen = ",".join(sorted(set(filter(None, (alt[0] if alt else "").split(","))) | set(pruefsummen)))
        v.execute("INSERT INTO bild_loeschungen (reise, bild, datum, pruefsummen, bestaetigt) VALUES (?, ?, ?, ?, 1) "
                  "ON CONFLICT (reise, bild) DO UPDATE SET bestaetigt = 1, pruefsummen = excluded.pruefsummen",
                  (reise, bid, _datum()[:10], summen))


def bild_loeschung_verwerfen(reise, bid, nur_aelter_als=None):
    """Der Vorgang von bild_entfernen ist gescheitert: die eigene Vormerkung wieder weg (nur unbestätigte Zeilen). Mit
    nur_aelter_als (Sekunden, Wächter #649) nur, wenn die Vormerkung mindestens so alt ist; die Prüfung steckt in der
    Bedingung des DELETE, damit eine inzwischen aufgefrischte Vormerkung nicht verloren geht."""
    _bild_kennung_pruefen(reise, bid)
    with closing(db()) as v, v:
        if nur_aelter_als is None:
            v.execute("DELETE FROM bild_loeschungen WHERE reise = ? AND bild = ? AND bestaetigt = 0", (reise, bid))
        else:
            v.execute("DELETE FROM bild_loeschungen WHERE reise = ? AND bild = ? AND bestaetigt = 0 AND vorgemerkt <= ?",
                      (reise, bid, _jetzt() - nur_aelter_als))


def bild_loeschung_protokollieren(reise, bid, wer=None, pruefsummen=()):
    """Ein endgültig entferntes eigenes Foto ins Löschprotokoll, gleich bestätigt (wer bleibt draußen: nur Kennung, Datum
    und Prüfsummen der Fassungen)."""
    bild_loeschung_bestaetigen(reise, bid, pruefsummen)


def bild_loeschungen():
    """Alle Zeilen des Löschprotokolls -> [{"reise", "bild", "datum", "pruefsummen" (Menge, leer bei alten Zeilen),
    "bestaetigt" (bool), "vorgemerkt" (Sekunden, 0 bei Zeilen von vor #649)}], sortiert (ohne Datenbank: leer, legt keine an)."""
    if not pfad().exists():
        return []
    with closing(db()) as v:
        return [{"reise": z[0], "bild": z[1], "datum": z[2], "pruefsummen": set(filter(None, (z[3] or "").split(","))),
                 "bestaetigt": bool(z[4]), "vorgemerkt": z[5]}
                for z in v.execute("SELECT reise, bild, datum, pruefsummen, bestaetigt, vorgemerkt FROM bild_loeschungen "
                                   "ORDER BY reise, bild")]


def bild_loeschprotokoll(mit_datum=False):
    """Alle endgültig entfernten eigenen Fotos (bestätigte Zeilen) -> [(reise, bid)], mit mit_datum [(reise, bid, datum)], sortiert (ohne
    Datenbank: leer, legt keine an)."""
    if not pfad().exists():
        return []
    with closing(db()) as v:
        return [tuple(z) if mit_datum else (z[0], z[1])
                for z in v.execute("SELECT reise, bild, datum FROM bild_loeschungen WHERE bestaetigt = 1 ORDER BY reise, bild")]


def hochladelink_anlegen(reise, person, konto_id, zu=None):
    """Neuer Hochlade-Link für eine Person einer Reise -> Token (nur hier im Klartext; gespeichert wird sein sha256).
    Abgelaufene oder aufgebrauchte Links aller Reisen werden dabei aufgeräumt."""
    if not REISE_MUSTER.match(reise or "") or not PERSON_MUSTER.match(person or ""):
        raise KontoFehler("konto.fehler.reise_person_ungueltig")
    token = secrets.token_urlsafe(32)
    jetzt = _jetzt()
    with closing(db()) as v, v:
        v.execute("DELETE FROM hochladelinks WHERE ablauf <= ? OR rest <= 0", (jetzt,))
        v.execute("INSERT INTO hochladelinks (hash, reise, person, konto, ziel, rest, ablauf, erstellt) VALUES (?,?,?,?,?,?,?,?)",
                  (_hash(token), reise, person, konto_id, str(zu or ""), HOCHLADELINK_FOTOS, jetzt + HOCHLADELINK_MINUTEN * 60, jetzt))
    return token


def _hochladelink(v, token):
    if not isinstance(token, str) or not TOKEN_MUSTER.match(token):
        return None
    z = v.execute("SELECT * FROM hochladelinks WHERE hash = ?", (_hash(token),)).fetchone()
    if not z or z["ablauf"] <= _jetzt() or z["rest"] <= 0:
        return None
    return {"reise": z["reise"], "person": z["person"], "konto": z["konto"], "zu": z["ziel"] or None, "rest": z["rest"],
            "ablauf": z["ablauf"]}


def hochladelink_pruefen(token, reise=None):
    """Gültiger Hochlade-Link -> {"reise", "person", "konto", "zu", "rest", "ablauf"}; abgelaufen, aufgebraucht, unbekannt oder
    (mit reise) für eine andere Reise: None. Ändert nichts."""
    if not pfad().exists():
        return None
    with closing(db()) as v:
        z = _hochladelink(v, token)
    return z if z and (reise is None or z["reise"] == reise) else None


def hochladelink_nehmen(token):
    """Ein Foto vom Link abziehen (vor dem Hochladen, in einer Transaktion) -> wie hochladelink_pruefen vor dem Abzug, oder None."""
    with closing(db()) as v, v:
        v.execute("BEGIN IMMEDIATE")
        z = _hochladelink(v, token)
        if z:
            v.execute("UPDATE hochladelinks SET rest = rest - 1 WHERE hash = ?", (_hash(token),))
        return z


def hochladelink_zurueckgeben(token):
    """Ist das Hochladen gescheitert, zählt das Foto nicht: den Abzug von hochladelink_nehmen zurücknehmen."""
    if isinstance(token, str) and TOKEN_MUSTER.match(token):
        with closing(db()) as v, v:
            v.execute("UPDATE hochladelinks SET rest = MIN(rest + 1, ?) WHERE hash = ?", (HOCHLADELINK_FOTOS, _hash(token)))


# ---------- Push-Nachrichten (Issue #21): Abos je Gerät, Einstellungen je Konto (engine/push.py) ----------
# Ein Abo ist die Adresse eines Geräts beim Push-Dienst seines Browsers (Apple, Google, Mozilla) mit zwei Schlüsseln. Es
# gehört zu dem Konto, das auf der Reiseseite angemeldet war, und zu der Reise, deren Seite es abgeschlossen hat (der
# Service Worker der Reise zeigt die Nachricht). Die Adresse ist kein Geheimnis, die Sitzung schon: abmelden darf nur das
# eigene Konto. Versand, Ruhezeiten und Bündeln: engine/push.py.
PUSH_ENDPUNKT = re.compile(r"^https://[^\s]{8,1024}$")
PUSH_SCHLUESSEL = re.compile(r"^[A-Za-z0-9_=-]{8,256}$")
PUSH_GERAET = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
PUSH_ZONE = re.compile(r"^[A-Za-z0-9_+/-]{1,64}$")
# Push-Dienste der Browser (Chrome und Verwandte, Firefox, Safari, Edge). Der Server schickt Nachrichten nur dorthin:
# Die Adresse eines Abos kommt vom Gerät, also von außen, und dürfte sonst auf beliebige (auch interne) Rechner zeigen.
# FR_PUSH_DIENSTE (Hosts oder Endungen mit Punkt, durch Komma getrennt) ersetzt die Liste.
PUSH_DIENSTE = ("fcm.googleapis.com", "android.googleapis.com", ".push.services.mozilla.com", ".push.apple.com",
                ".notify.windows.com")


def push_endpunkt_erlaubt(endpoint):
    if not (isinstance(endpoint, str) and PUSH_ENDPUNKT.match(endpoint)):
        return False
    try:
        u = urllib.parse.urlsplit(endpoint)
        host, port = (u.hostname or "").lower().rstrip("."), u.port
    except ValueError:
        return False
    if u.scheme != "https" or u.username is not None or u.password is not None or port not in (None, 443):
        return False
    eigene = [x.strip().lower() for x in (instanz.wert("FR_PUSH_DIENSTE") or "").split(",") if x.strip()]
    return any(host == d or (d.startswith(".") and host.endswith(d)) for d in (eigene or PUSH_DIENSTE))


MAX_PUSH_ABOS = 10      # je Konto; das älteste fällt weg (alte Telefone, neu installierte Apps)


def push_abo_speichern(kid, abo, reise="", seite="", geraet="", zeitzone=""):
    """Abo eines Geräts speichern oder auffrischen (neue Zeitzone, neue Schlüssel). abo: {endpoint, keys: {p256dh, auth}}
    wie PushSubscription.toJSON(). seite: Adresse der Reiseseite (Scope des Service Workers), für den Link in Nachrichten."""
    keys = abo.get("keys") if isinstance(abo, dict) else None
    endpoint = abo.get("endpoint") if isinstance(abo, dict) else None
    if not (push_endpunkt_erlaubt(endpoint) and isinstance(keys, dict)
            and all(isinstance(keys.get(k), str) and PUSH_SCHLUESSEL.match(keys[k]) for k in ("p256dh", "auth"))):
        raise KontoFehler("konto.fehler.push_abo_ungueltig")
    reise = reise if REISE_MUSTER.match(reise or "") else ""
    seite = seite if isinstance(seite, str) and seite.startswith("https://") and len(seite) <= 300 else ""
    geraet = geraet if isinstance(geraet, str) and PUSH_GERAET.match(geraet) else ""
    zeitzone = zeitzone if isinstance(zeitzone, str) and PUSH_ZONE.match(zeitzone) else ""
    jetzt = _jetzt()
    with closing(db()) as v, v:
        if geraet:   # ein Gerät hat je Reise ein Abo; ein neues (andere Adresse) ersetzt das alte
            v.execute("DELETE FROM push_abos WHERE konto = ? AND geraet = ? AND reise = ? AND endpoint != ?",
                      (kid, geraet, reise, endpoint))
        v.execute("INSERT INTO push_abos (endpoint, konto, p256dh, auth, reise, seite, geraet, zeitzone, erstellt, zuletzt) "
                  "VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT (endpoint) DO UPDATE SET konto = excluded.konto, "
                  "p256dh = excluded.p256dh, auth = excluded.auth, reise = excluded.reise, seite = excluded.seite, "
                  "geraet = excluded.geraet, zeitzone = excluded.zeitzone, zuletzt = excluded.zuletzt",
                  (endpoint, kid, keys["p256dh"], keys["auth"], reise, seite, geraet, zeitzone, jetzt, jetzt))
        alte = [z["endpoint"] for z in v.execute("SELECT endpoint FROM push_abos WHERE konto = ? ORDER BY zuletzt DESC",
                                                 (kid,)).fetchall()[MAX_PUSH_ABOS:]]
        for e in alte:
            v.execute("DELETE FROM push_abos WHERE endpoint = ?", (e,))


MAX_GELESEN = 200     # so viele Kennungen nimmt ein Aufruf an (die Seite schickt höchstens ihre Meldungen)


def gelesen_merken(kid, ids):
    """Meldungen als gelesen merken (#407): Der Lesestand gehört dem Konto und gilt auf jedem Gerät, auf Mein Konto und im
    Hinweis „Für dich“ der Reiseseiten. Nichts wird gelöscht; Gelesenes steht zugeklappt unter „Gelesen (n)“."""
    ids = [str(i) for i in list(ids or [])[:MAX_GELESEN] if isinstance(i, str) and 0 < len(i) <= 80]
    if not ids:
        return 0
    with closing(db()) as v, v:
        jetzt = time.time()
        v.executemany("INSERT OR IGNORE INTO meldung_gelesen (konto, meldung, wann) VALUES (?, ?, ?)",
                      [(kid, i, jetzt) for i in ids])
    return len(ids)


def gelesen(kid):
    """Kennungen der Meldungen, die das Konto gelesen hat (#407)."""
    try:
        with closing(db()) as v:
            return {z["meldung"] for z in v.execute("SELECT meldung FROM meldung_gelesen WHERE konto = ?", (kid,))}
    except sqlite3.Error:
        return set()


def push_abo_entfernen(kid, endpoint):
    """Abo des eigenen Kontos löschen. -> ob es eines gab."""
    with closing(db()) as v, v:
        return v.execute("DELETE FROM push_abos WHERE endpoint = ? AND konto = ?", (endpoint, kid)).rowcount > 0


def push_abo_weg(endpoint):
    """Der Push-Dienst kennt das Abo nicht mehr (404/410): löschen, egal zu welchem Konto."""
    with closing(db()) as v, v:
        v.execute("DELETE FROM push_abos WHERE endpoint = ?", (endpoint,))


def push_abo_ok(endpoint):
    with closing(db()) as v, v:
        v.execute("UPDATE push_abos SET zuletzt_ok = ? WHERE endpoint = ?", (_jetzt(), endpoint))


def push_abos(kid=None):
    """Abos eines Kontos (ohne kid: aller Konten, die nicht gesperrt sind), neueste zuerst."""
    with closing(db()) as v:
        if kid is None:
            return [dict(z) for z in v.execute("SELECT a.* FROM push_abos a JOIN konten k ON k.id = a.konto "
                                               "WHERE k.gesperrt = 0 ORDER BY a.zuletzt DESC")]
        return [dict(z) for z in v.execute("SELECT * FROM push_abos WHERE konto = ? ORDER BY zuletzt DESC", (kid,))]


def zeitzone_des_kontos(kid):
    """Zeitzone der Person (#227): die des Geräts, das sich zuletzt für Benachrichtigungen gemeldet hat, oder None."""
    try:
        with closing(db()) as v:
            z = v.execute("SELECT zeitzone FROM push_abos WHERE konto = ? AND zeitzone != '' ORDER BY zuletzt DESC LIMIT 1",
                          (kid,)).fetchone()
    except sqlite3.Error:
        return None
    return z["zeitzone"] if z else None


def push_einstellungen(kid, neu=None):
    """Gespeicherte Einstellungen der Push-Nachrichten (roh, {} ohne Eintrag); mit neu: speichern. Bereinigt und mit
    Vorgaben ergänzt werden sie in engine/push.py (einstellungen), damit dieses Modul den Push-Dienst nicht laden muss."""
    with closing(db()) as v, v:
        if neu is not None:
            v.execute("INSERT INTO push_einstellungen (konto, einstellungen) VALUES (?, ?) ON CONFLICT (konto) "
                      "DO UPDATE SET einstellungen = excluded.einstellungen", (kid, json.dumps(neu, ensure_ascii=False)))
            return neu
        z = v.execute("SELECT einstellungen FROM push_einstellungen WHERE konto = ?", (kid,)).fetchone()
        try:
            d = json.loads(z["einstellungen"]) if z else {}
            return d if isinstance(d, dict) else {}
        except ValueError:
            return {}


def push_schluessel(name, wert=None):
    """VAPID-Schlüssel des Servers (öffentlich, privat). Mit wert: einmal anlegen; zwei gleichzeitige Erstanlagen behalten
    die erste. -> gespeicherter Wert oder None."""
    with closing(db()) as v, v:
        if wert is not None:
            v.execute("INSERT OR IGNORE INTO push_schluessel (name, wert) VALUES (?, ?)", (name, wert))
        z = v.execute("SELECT wert FROM push_schluessel WHERE name = ?", (name,)).fetchone()
        return z["wert"] if z else None


# ---------- Kalender (#77): ein Abo je Konto über alle Reisen, mit Einstellungen (engine/kalender.py) ----------

def _kalender_zeile(v, kid):
    v.execute("INSERT OR IGNORE INTO kalender_abo (konto) VALUES (?)", (kid,))
    return v.execute("SELECT stand, einstellungen FROM kalender_abo WHERE konto = ?", (kid,)).fetchone()


def kalender_token(kid, erneuern=False):
    """Geheimes Wort für das Kalender-Abo des Kontos; erneuern: neues Wort, das alte gilt nicht mehr."""
    import kalender
    with closing(db()) as v, v:
        if not v.execute("SELECT 1 FROM konten WHERE id = ?", (kid,)).fetchone():
            raise KontoFehler("konto.fehler.konto_nicht_gefunden")
        if erneuern:
            _kalender_zeile(v, kid)
            v.execute("UPDATE kalender_abo SET stand = stand + 1 WHERE konto = ?", (kid,))
        return kalender.token(dienst_geheimnis(), kid, _kalender_zeile(v, kid)["stand"])


def kalender_einstellungen(kid, neu=None):
    """Einstellungen des Kalenders lesen; mit neu: bereinigt speichern. -> Einstellungen (kalender.einstellungen)."""
    import kalender
    with closing(db()) as v, v:
        z = _kalender_zeile(v, kid)
        if neu is not None:
            e = kalender.einstellungen(neu)
            v.execute("UPDATE kalender_abo SET einstellungen = ? WHERE konto = ?", (json.dumps(e, ensure_ascii=False), kid))
            return e
        try:
            return kalender.einstellungen(json.loads(z["einstellungen"]))
        except ValueError:
            return kalender.einstellungen({})


def kalender_konto(token):
    """Konto (nicht gesperrt), dem das geheime Wort gehört, oder None."""
    import kalender
    if not token:
        return None
    with closing(db()) as v:
        zeilen = v.execute("SELECT konto, stand FROM kalender_abo").fetchall()
    geheim = dienst_geheimnis()
    for z in zeilen:
        if secrets.compare_digest(kalender.token(geheim, z["konto"], z["stand"]), token):
            k = konto(z["konto"])
            return k if k and not k["gesperrt"] else None
    return None


def _einladung_zeile(v, token):
    if not isinstance(token, str) or not 20 <= len(token) <= 100:
        return None
    z = v.execute("SELECT * FROM einladungen WHERE hash = ?", (_hash("einladung", token),)).fetchone()
    return z if z and z["ablauf"] >= _jetzt() else None


def _einloesen(v, h, kid):
    z = v.execute("SELECT * FROM einladungen WHERE hash = ?", (h,)).fetchone()
    if reise_vorgemerkt(z["reise"]):   # #381: zu einer gelöschten Reise entsteht keine Mitgliedschaft mehr
        return
    belegt =v.execute("SELECT konto FROM mitgliedschaften WHERE reise = ? AND schluessel = ?",
                       (z["reise"], z["schluessel"])).fetchone()
    schon = v.execute("SELECT schluessel FROM mitgliedschaften WHERE konto = ? AND reise = ?",
                      (kid, z["reise"])).fetchone()
    if not belegt and not schon:
        v.execute("INSERT INTO mitgliedschaften VALUES (?,?,?,?)", (kid, z["reise"], z["schluessel"], _datum()))
    v.execute("UPDATE einladungen SET eingeloest = ?, konto = ? WHERE hash = ?", (_jetzt(), kid, h))


def einladung(token):
    """Einladung zum Link aus der Mail (noch gültig) oder None: reise, schluessel, name, rolle, email, eingeloest."""
    with closing(db()) as v:
        z = _einladung_zeile(v, token)
        if not z or reise_vorgemerkt(z["reise"]):   # #381: Reise gelöscht, die Einladung gilt nicht mehr
            return None
        return {k: z[k] for k in ("reise", "schluessel", "name", "rolle", "email", "von")} | {
            "rolle": rolle_neu(z["rolle"]), "eingeloest": z["eingeloest"] is not None}


def einladung_einloesen(token, kid):
    """Link aus der Einladungsmail mit einem angemeldeten Konto einlösen (auch mit anderer Adresse)."""
    with closing(db()) as v, v:
        z = _einladung_zeile(v, token)
        if not z or z["eingeloest"] is not None or reise_vorgemerkt(z["reise"]):
            raise KontoFehler("konto.fehler.einladung_abgelaufen")
        _einloesen(v, z["hash"], kid)
        return z["reise"]


def einladen(reise, schluessel, roh, rolle, name, von, titel=None, seite=None, sprache=None):
    """Lädt eine Adresse in eine Reise ein und schickt die Mail. Hat die Adresse schon ein Konto, gilt die
    Einladung sofort. -> {"sofort": bool}. Der Link in der Mail ist ein Nachweis und bleibt geheim."""
    if not REISE_MUSTER.match(reise or "") or not PERSON_MUSTER.match(schluessel or ""):
        raise KontoFehler("konto.fehler.reise_person_ungueltig")
    rolle = rolle_neu(rolle)
    if rolle not in ROLLEN:
        raise KontoFehler("konto.fehler.unbekannte_rolle")
    if reise_vorgemerkt(reise):   # #381: wie eine unbekannte Reise
        raise KontoFehler("konto.fehler.reise_vorgemerkt")
    e, n, von = adresse(roh), name_pruefen(name), name_pruefen(von)
    token = secrets.token_urlsafe(32)
    with closing(db()) as v, v:
        if _begrenzt(v, "einladung:" + reise, (50, 24 * 3600)):
            raise KontoFehler("konto.fehler.zu_viele_einladungen")
        belegt = v.execute("SELECT k.email FROM mitgliedschaften m JOIN konten k ON k.id = m.konto "
                           "WHERE m.reise = ? AND m.schluessel = ?", (reise, schluessel)).fetchone()
        if belegt and belegt["email"] != e:
            raise KontoFehler("konto.fehler.person_verknuepft")
        v.execute("INSERT INTO einladungen (hash, reise, schluessel, email, rolle, name, von, erstellt, ablauf) "
                  "VALUES (?,?,?,?,?,?,?,?,?)", (_hash("einladung", token), reise, schluessel, e, rolle, n, von,
                                                 _jetzt(), _jetzt() + EINLADUNG_TAGE * 86400))
        v.execute("INSERT INTO versand VALUES (?, ?)", ("einladung:" + reise, _jetzt()))
        k = v.execute("SELECT id, gesperrt, sprache FROM konten WHERE email = ?", (e,)).fetchone()
        sofort = bool(k and not k["gesperrt"])
        if sofort:
            _einloesen(v, _hash("einladung", token), k["id"])
    titel = titel or reise
    # Sprache der Mail: die der eingeladenen Person, wenn sie ein Konto hat, sonst die Sprache der Reise (Parameter)
    sprache = sprache or texte.VORGABE_REISE
    if k and texte.gueltig(k["sprache"]):
        sprache = k["sprache"]
    zeilen = [texte.t(sprache, "mail.einladung.anrede", name=n), "",
              texte.t(sprache, "mail.einladung.eingeladen", von=von, titel=titel, rolle=texte.t(sprache, f"mail.einladung.rolle.{rolle}")), ""]
    if sofort:
        zeilen += [texte.t(sprache, "mail.einladung.sofort")]
    else:
        zeilen += [texte.t(sprache, "mail.einladung.link", tage=EINLADUNG_TAGE)]
        if basis():
            zeilen += [f"{basis()}/einladung/{token}"]
    if seite:
        zeilen += ["", texte.t(sprache, "mail.einladung.lesen"), seite]
    if basis():
        zeilen += ["", texte.t(sprache, "mail.einladung.verbinden"), f"{basis()}/konto#verbinden"]
    zeilen += ["", texte.t(sprache, "mail.einladung.schluss")]
    mail_senden(e, texte.t(sprache, "mail.einladung.betreff", titel=titel), "\n".join(zeilen))
    return {"sofort": sofort}


# ---------------------------------------------------------------- OAuth für die Claude-App (Paket J3)
# Die Endpunkte stehen in engine/oauth.py; hier nur die Ablage. Codes 5 Minuten, Access-Tokens 1 Stunde, Refresh-Tokens
# 90 Tage mit Rotation: Wird ein schon benutzter Refresh-Token noch einmal vorgelegt (gestohlen?), endet die ganze
# Familie. Ein zweimal eingelöster Code widerruft ebenso alles, was aus ihm entstand.
OAUTH_CODE_SEKUNDEN = 300
ACCESS_SEKUNDEN = 3600
REFRESH_TAGE = 90
BENUTZT_MERKEN_SEKUNDEN = 3600   # die Benutzung eines Access-Tokens wird höchstens einmal je Stunde geschrieben


def oauth_client(client_id):
    with closing(db()) as v:
        z = v.execute("SELECT * FROM oauth_clients WHERE client_id = ?", (client_id or "",)).fetchone()
        return {"client_id": z["client_id"], "name": z["name"], "redirect_uris": json.loads(z["redirect_uris"]),
                "art": z["art"], "erstellt": z["erstellt"]} if z else None


def oauth_client_speichern(client_id, name, redirect_uris, art):
    with closing(db()) as v, v:
        v.execute("INSERT OR REPLACE INTO oauth_clients VALUES (?,?,?,?,?)",
                  (client_id, (name or "")[:200], json.dumps(redirect_uris), art, _jetzt()))


def oauth_registrierung_erlaubt(ip):
    """Begrenzung der Client-Registrierung je IP (20 in der Stunde)."""
    with closing(db()) as v, v:
        if _begrenzt(v, "register:" + (ip or "?"), (20, 3600)) or _begrenzt(v, "register-alle", (500, 24 * 3600)):
            return False
        v.execute("INSERT INTO versand VALUES (?, ?)", ("register:" + (ip or "?"), _jetzt()))
        v.execute("INSERT INTO versand VALUES (?, ?)", ("register-alle", _jetzt()))
        # Aufräumen: registrierte Clients, die nach einer Woche weder einen Code noch ein Token haben, verbindet niemand mehr
        v.execute("DELETE FROM oauth_clients WHERE art = 'dcr' AND erstellt < ? AND client_id NOT IN "
                  "(SELECT client_id FROM oauth_tokens) AND client_id NOT IN (SELECT client_id FROM oauth_codes)",
                  (_jetzt() - 7 * 86400,))
        return True


def oauth_code_anlegen(client_id, redirect_uri, challenge, scope, kid):
    code = secrets.token_urlsafe(32)
    with closing(db()) as v, v:
        v.execute("INSERT INTO oauth_codes VALUES (?,?,?,?,?,?,?,NULL,?)",
                  (_hash("code", code), client_id, redirect_uri, challenge, scope, kid,
                   _jetzt() + OAUTH_CODE_SEKUNDEN, secrets.token_hex(8)))
    return code


def _tokens_ausstellen(v, kid, client_id, scope, familie):
    access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    t = _jetzt()
    v.execute("INSERT INTO oauth_tokens VALUES (?,?,?,?,?,?,?,NULL)",
              (_hash("access", access), "access", kid, client_id, scope, familie, t + ACCESS_SEKUNDEN))
    v.execute("INSERT INTO oauth_tokens VALUES (?,?,?,?,?,?,?,NULL)",
              (_hash("refresh", refresh), "refresh", kid, client_id, scope, familie, t + REFRESH_TAGE * 86400))
    return {"access_token": access, "token_type": "Bearer", "expires_in": ACCESS_SEKUNDEN, "refresh_token": refresh,
            "scope": scope}


def oauth_code_einloesen(code, client_id, redirect_uri, pruefen):
    """Code gegen Tokens tauschen. pruefen(challenge) -> bool prüft den PKCE-Verifier. -> Antwort oder None (invalid_grant)."""
    with closing(db()) as v, v:
        z = v.execute("SELECT * FROM oauth_codes WHERE hash = ?", (_hash("code", code or ""),)).fetchone()
        if not z:
            return None
        if z["benutzt"] is not None:                     # zweites Einlösen: alles aus diesem Code widerrufen
            v.execute("DELETE FROM oauth_tokens WHERE familie = ?", (z["familie"],))
            return None
        v.execute("UPDATE oauth_codes SET benutzt = ? WHERE hash = ?", (_jetzt(), z["hash"]))
        k = v.execute("SELECT gesperrt FROM konten WHERE id = ?", (z["konto"],)).fetchone()
        if (z["ablauf"] < _jetzt() or z["client_id"] != client_id or z["redirect_uri"] != redirect_uri
                or not pruefen(z["challenge"]) or not k or k["gesperrt"]):
            return None
        return _tokens_ausstellen(v, z["konto"], client_id, z["scope"], z["familie"])


def oauth_erneuern(refresh, client_id):
    """Refresh-Token einlösen (Rotation). -> neue Tokens oder None (invalid_grant)."""
    with closing(db()) as v, v:
        z = v.execute("SELECT * FROM oauth_tokens WHERE hash = ? AND art = 'refresh'",
                      (_hash("refresh", refresh or ""),)).fetchone()
        if not z:
            return None
        if z["benutzt"] is not None:                     # schon rotiert: Diebstahl angenommen, Familie widerrufen
            v.execute("DELETE FROM oauth_tokens WHERE familie = ?", (z["familie"],))
            return None
        k = v.execute("SELECT gesperrt FROM konten WHERE id = ?", (z["konto"],)).fetchone()
        if z["ablauf"] < _jetzt() or z["client_id"] != client_id or not k or k["gesperrt"]:
            return None
        v.execute("UPDATE oauth_tokens SET benutzt = ? WHERE hash = ?", (_jetzt(), z["hash"]))
        v.execute("DELETE FROM oauth_tokens WHERE familie = ? AND art = 'access'", (z["familie"],))
        return _tokens_ausstellen(v, z["konto"], client_id, z["scope"], z["familie"])


def oauth_konto(access):
    """Konto zu einem Access-Token oder None (unbekannt, abgelaufen, gesperrt)."""
    if not isinstance(access, str) or not 20 <= len(access) <= 200:
        return None
    with closing(db()) as v:
        h = _hash("access", access)
        z = v.execute("SELECT t.ablauf AS t_ablauf, t.benutzt AS t_benutzt, k.* FROM oauth_tokens t JOIN konten k "
                      "ON k.id = t.konto WHERE t.hash = ? AND t.art = 'access'", (h,)).fetchone()
        if not z or z["t_ablauf"] < _jetzt() or z["gesperrt"]:
            return None
        if z["t_benutzt"] is None or z["t_benutzt"] < _jetzt() - BENUTZT_MERKEN_SEKUNDEN:   # für „zuletzt benutzt“
            with v:
                v.execute("UPDATE oauth_tokens SET benutzt = ? WHERE hash = ?", (_jetzt(), h))
        return _konto_dict(z)


def claude_verbindungen(kid):
    """Claude-Verbindungen des Kontos (#782): je Familie mit gültigem Refresh-Token Kennung, Name des Programms (Host
    des Client-Dokuments, sonst der selbst angegebene Name), seit (Zustimmung, sonst früheste Ausstellung) und zuletzt
    (letzte Benutzung, Erneuerung oder Ausstellung). Bei Access-Tokens hält „benutzt“ die letzte Benutzung, bei
    Refresh-Tokens die Erneuerung; ausgestellt ist ein Token, Laufzeit vor seinem Ablauf."""
    laufzeit = {"access": ACCESS_SEKUNDEN, "refresh": REFRESH_TAGE * 86400}
    with closing(db()) as v:
        familien = [z["familie"] for z in v.execute(
            "SELECT DISTINCT familie FROM oauth_tokens WHERE konto = ? AND art = 'refresh' AND benutzt IS NULL "
            "AND ablauf > ?", (kid, _jetzt()))]
        aus = []
        for f in familien:
            tokens = v.execute("SELECT * FROM oauth_tokens WHERE konto = ? AND familie = ?", (kid, f)).fetchall()
            ausgestellt = [t["ablauf"] - laufzeit.get(t["art"], 0) for t in tokens]
            zustimmung = v.execute("SELECT MIN(benutzt) FROM oauth_codes WHERE konto = ? AND familie = ?",
                                   (kid, f)).fetchone()[0]
            c = oauth_client(next(t["client_id"] for t in tokens if t["art"] == "refresh"))
            name = (urllib.parse.urlsplit(c["client_id"]).hostname if c["art"] == "cimd" else c["name"]) if c else ""
            aus.append({"id": f, "name": name or "", "seit": _datum(zustimmung or min(ausgestellt)),
                        "zuletzt": _datum(max(ausgestellt + [t["benutzt"] for t in tokens if t["benutzt"]]))})
        return sorted(aus, key=lambda x: (x["seit"], x["id"]))


def claude_trennen(kid, familie):
    """Trennt eine Claude-Verbindung: löscht Tokens und Codes dieser Familie dieses Kontos. -> True, wenn es sie gab."""
    with closing(db()) as v, v:
        n = v.execute("DELETE FROM oauth_tokens WHERE konto = ? AND familie = ?", (kid, familie or "")).rowcount
        v.execute("DELETE FROM oauth_codes WHERE konto = ? AND familie = ?", (kid, familie or ""))
        return n > 0


def mit_claude_verbunden(kid):
    """Hat das Konto eine gültige Verbindung zu einem AI-Client (ein noch nicht abgelaufenes Refresh-Token)? Mein Konto
    zeigt bis dahin den Einstieg „Neu bei Frieda?“ (#440)."""
    with closing(db()) as v:
        return v.execute("SELECT 1 FROM oauth_tokens WHERE konto = ? AND art = 'refresh' AND ablauf > ? LIMIT 1",
                         (kid, _jetzt())).fetchone() is not None


# ---------------------------------------------------------------- Befehle für den Betreiber

def liste():
    with closing(db()) as v:
        for k in v.execute("SELECT * FROM konten ORDER BY angelegt"):
            reisen = ", ".join(f"{m['reise']}:{m['schluessel']}" for m in
                               v.execute("SELECT * FROM mitgliedschaften WHERE konto = ?", (k["id"],)))
            n = v.execute("SELECT COUNT(*) FROM sitzungen WHERE konto = ?", (k["id"],)).fetchone()[0]
            print(f"{k['id']}  {k['email']}  {k['name']}  rights: {k['rechte'] or '-'}"
                  f"{'  BLOCKED' if k['gesperrt'] else ''}  devices: {n}  trips: {reisen or '-'}")


def sichern():
    """Schnappschuss der Datenbank über die Backup-API von SQLite (#72). Eine Kopie der Datei im laufenden Betrieb kann
    wegen WAL unbrauchbar sein; dieser Schnappschuss ist in sich stimmig. Er ersetzt den vorigen erst, wenn er fertig
    und geprüft ist, und liegt nur für den Betreiber lesbar unter <Konten>/sicherung/konten.db. Das Server-Backup
    sichert ihn mit dem Ordner der Konten. -> Pfad des Schnappschusses oder None, wenn es noch keine Datenbank gibt."""
    p = pfad()
    if not p.exists():
        return None
    ordner = p.parent / "sicherung"
    ordner.mkdir(exist_ok=True)
    os.chmod(ordner, 0o700)
    ziel, tmp = ordner / "konten.db", ordner / f".konten.db.{os.getpid()}"
    tmp.unlink(missing_ok=True)
    try:
        with closing(sqlite3.connect(p, timeout=10)) as quelle, \
                closing(sqlite3.connect(tmp)) as kopie:
            os.chmod(tmp, 0o600)
            quelle.backup(kopie)
            kopie.execute("PRAGMA journal_mode = DELETE")   # eine Datei ohne -wal, so wie sie im Backup liegt
            if kopie.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise sqlite3.DatabaseError("integrity_check")
        os.replace(tmp, ziel)
    finally:
        tmp.unlink(missing_ok=True)
    return ziel


def _per_email(e):
    k = konto_per_email(e)
    if not k:
        raise KontoFehler("konto.fehler.kein_konto_mit", adresse=e)
    return k


def vormerken(reise):
    """Betreiberbefehl (#648): Reise ohne Sitzung zum Löschen vormerken, Vormerkender ist der Betreiber (Konto leer).
    Die Schonfrist der Instanz gilt unverändert. Nur Reisen im Reisespeicher; schon vorgemerkte verweigert
    loeschung_vormerken (KontoFehler). -> Exit-Code"""
    if not REISE_MUSTER.match(reise or ""):
        raise KontoFehler("konto.fehler.reise_person_ungueltig")
    import reisespeicher
    if reise not in reisespeicher.reisen(mit_vorgemerkten=True):
        print(f"ERROR: trip not in the trip store: {reise}")
        return 2
    z = loeschung_vormerken(reise, None)
    print(f"marked for deletion: {reise}, removed after {_datum(z['frist'])}")
    return 0


def main(a):
    try:
        if a[:1] == ["vormerken"] and len(a) == 2:
            return vormerken(a[1])
        elif a[:1] == ["liste"]:
            liste()
        elif a[:1] == ["anfragen"]:
            for z in anfragen():
                print(f"{z['erstellt']}  {z['email']}  {z['name']}")
        elif a[:1] == ["freischalten"] and len(a) in (2, 3):
            freischalten(_per_email(a[1])["id"], ja=a[2:] != ["--nein"])
        elif a[:1] == ["betreiber"] and len(a) == 2:
            recht_setzen(_per_email(a[1])["id"], "betreiber")
        elif a[:1] in (["sperren"], ["entsperren"]) and len(a) == 2:
            sperren(_per_email(a[1])["id"], a[0] == "sperren")
        elif a[:1] == ["loeschen"] and len(a) == 2:
            loeschen(_per_email(a[1])["id"])
        elif a[:1] == ["zusammenfuehren"] and len(a) == 3:
            zusammenfuehren(_per_email(a[1])["id"], _per_email(a[2])["id"])
        elif a[:1] == ["vorgemerkt"] and len(a) == 1:
            for r in sorted(vorgemerkte_reisen()):
                print(r)
        elif a[:1] == ["entfernt"] and len(a) == 1:   # #527: liest nur, ohne Datenbank keine Ausgabe
            for r in loeschprotokoll():
                print(r)
        elif a[:1] == ["sichern"] and len(a) == 1:
            z = sichern()   # ohne Datenbank: nichts zu sichern, keine Ausgabe
            if z:
                print(z)
        elif a[:1] == ["warteliste"] and len(a) == 1:
            for z in warteliste():
                print(f"{z['bestaetigt']}  {z['email']}  {z['sprache']}")
            print(f"unconfirmed: {warteliste_unbestaetigt()}")
        elif a[:1] == ["freigeben"] and len(a) == 2:
            print("released" if freigeben(a[1]) else "already released")
        elif a[:1] == ["meldungen"] and a[1:] in ([], ["--alle"]):
            for m in betreiber_meldungen(alle=a[1:] == ["--alle"]):
                print(f"#{m['id']}  {_datum(m['zeit'])[:10]}  {m['art']}  {m['email'] or '-'}  {m['name'] or '-'}"
                      f"  trip: {m['reise'] or '-'}  issue: {m['issue'] or 'open'}")
                print("    " + m["text"].replace("\n", "\n    "))
                if m["zusammenhang"]:
                    print("    context: " + m["zusammenhang"].replace("\n", "\n    "))
        elif a[:1] == ["meldung-erledigt"] and len(a) == 3 and a[1].isdigit():
            print("done" if betreiber_meldung_erledigt(int(a[1]), a[2]) else "no such report")
        elif a[:1] == ["einladen"] and len(a) == 7:
            print("valid immediately" if einladen(*a[1:])["sofort"] else "invitation sent")
        else:
            print(__doc__)
            return 1
    except KontoFehler as f:
        print(f"ERROR: {f}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
