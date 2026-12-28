"""Geräteprotokoll (#784, PWA-25): technische Ereignisse vom Gerät (Fehler, Hänger, Netz an/aus) an den eigenen Dienst, ohne Inhalte.

Zugesagt (Datenschutzseite): nie Namen, Einträge, Notizen, Suchtexte, E-Mail-Adressen oder Zugangs-Links. Darum gilt hier eine
Zulassungsliste: nur bekannte Arten und Felder mit strengem Muster werden gespeichert, Fehlertexte schrumpfen durch `kuerzen` auf Fehlerklasse und bekannte Standardwendung.
Gerät hält 7 Tage (engine/app/geraetelog.js), der Dienst 60 Tage (`KEEP_TAGE`), je Gerät höchstens `MAX_JE_GERAET` Zeilen,
je Konto `MAX_GERAETE` Geräte. Mit dem Konto verschwindet das Protokoll (konten.loeschen).

Aufruf auf dem Server (Leseweg):
  python3 engine/geraetelog.py lesen <E-Mail|Kontokennung> [Tage|JJJJ-MM-TT]
"""
import datetime
import json
import re
import sys
import time
from contextlib import closing
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import konten  # noqa: E402

KEEP_TAGE = 60
MAX_JE_GERAET = 1000
MAX_GERAETE = 10
MAX_ZEILEN = 50
MAX_BYTES = 32768
TAGE_GERAET = 7           # so alt darf ein Ereignis beim Senden höchstens sein
TEXT_MAX = 120
ARTEN = {"start", "online", "offline", "shown", "hidden", "error", "rejection", "haengt", "req", "traege"}
FEHLERARTEN = {"error", "rejection", "haengt", "req", "traege"}
ANSICHTEN = {"reise", "konto", "anmelden", "info", "einladung", "recht", "sonst"}
GERAET = re.compile(r"[A-Za-z0-9-]{8,64}")
_VERSION = re.compile(r"[A-Za-z0-9._-]{1,16}")
_PFAD = re.compile(r"api/[a-z][a-z0-9_]{0,30}")
_STELLE = re.compile(r"[A-Za-z0-9_.-]{1,40}\.(?:js|mjs|html):[0-9]{1,6}")
_GRUND = re.compile(r"zeit|netz|abbruch|fehler|h[0-9]{3}")
_ZITAT = re.compile(r"\"[^\"]*\"|'[^']*'|`[^`]*`|“[^”]*”|‘[^’]*’|„[^“”]*[“”]")
_URL = re.compile(r"\b[a-zA-Z][a-zA-Z0-9+.-]*://\S*|\bwww\.\S+")
_MAIL = re.compile(r"\S*@\S*")
_TOKEN = re.compile(r"[A-Za-z0-9_-]{16,}")


class Abgelehnt(Exception):
    """Die Anfrage wird nicht angenommen; `status` ist die HTTP-Antwort (400 oder 429)."""

    def __init__(self, status):
        super().__init__(status)
        self.status = status


def jetzt_ms():
    return int(time.time() * 1000)


_KLASSE = re.compile(r"\b([A-Z][A-Za-z]{0,30}Error)\b")
_BEKANNT = re.compile(
    r"is not (?:a function|defined|an object|iterable|a constructor)"
    r"|Cannot (?:read|set) properties of (?:undefined|null)|Failed to fetch|Load failed|Script error"
    r"|NetworkError when attempting to fetch resource|ResizeObserver loop[a-z ]{0,40}|Out of memory|Maximum call stack size exceeded")


def kuerzen(text):
    """Fehlertext nur als Fehlerklasse und bekannte Standardwendung des Browsers (\"x is not defined\"); alles andere, vor allem
    freier Text, Zitiertes, Adressen und Kennungen, fällt weg: Dort stünden Werte der Nutzer. Höchstens TEXT_MAX."""
    if not isinstance(text, str):
        return ""
    t = _ZITAT.sub("", text)
    t = _URL.sub("", t)
    t = _MAIL.sub("", t)
    t = _TOKEN.sub("", t)
    t = re.sub(r"\s+", " ", "".join(c if c.isprintable() else " " for c in t)).strip()
    klasse, bekannt = _KLASSE.search(t), _BEKANNT.search(t)
    return ": ".join(x.group(0) for x in (klasse, bekannt) if x)[:TEXT_MAX].strip()


def _ganz(w, lo, hi):
    return isinstance(w, int) and not isinstance(w, bool) and lo <= w <= hi


def _muster(m):
    return lambda w: isinstance(w, str) and m.fullmatch(w) is not None


# Feld -> Prüfung, die den Wert unverändert zurückgibt oder ablehnt; alles andere wird nicht gespeichert
FELDER = {
    "v": _muster(_VERSION),
    "online": lambda w: isinstance(w, bool),
    "standalone": lambda w: isinstance(w, bool),
    "sw": lambda w: isinstance(w, bool),
    "p": _muster(_PFAD),
    "ms": lambda w: _ganz(w, 0, 3600000),
    "r": _muster(_GRUND),
    "at": _muster(_STELLE),
    "a": lambda w: w in ANSICHTEN,
}


def _daten(d):
    if not isinstance(d, dict):
        return {}
    aus = {k: w for k, w in d.items() if k in FELDER and FELDER[k](w)}
    m = kuerzen(d.get("m"))
    if m:
        aus["m"] = m
    return aus


def annehmen(konto, roh, jetzt=None):
    """Zeilen eines Geräts speichern. roh: Body als Bytes. -> Anzahl gespeicherter Zeilen; Abgelehnt(400|429) bei Unzulässigem."""
    jetzt = jetzt or jetzt_ms()
    try:
        b = json.loads(roh.decode("utf-8") if isinstance(roh, (bytes, bytearray)) else roh)
    except (UnicodeDecodeError, ValueError):
        raise Abgelehnt(400) from None
    if not isinstance(b, dict) or not isinstance(b.get("geraet"), str) or not GERAET.fullmatch(b["geraet"]):
        raise Abgelehnt(400)
    zeilen = b.get("zeilen")
    if not isinstance(zeilen, list) or not 0 < len(zeilen) <= MAX_ZEILEN:
        raise Abgelehnt(400)
    geraet = b["geraet"]
    ok = []
    for z in zeilen:
        if not isinstance(z, dict) or z.get("k") not in ARTEN:
            continue
        if not _ganz(z.get("s"), 1, 2 ** 40) or not _ganz(z.get("t"), jetzt - TAGE_GERAET * 86400000, jetzt + 600000):
            continue
        ok.append((konto, geraet, z["s"], z["t"], z["k"], json.dumps(_daten(z.get("d")), ensure_ascii=False, sort_keys=True), jetzt))
    with closing(konten.db()) as v, v:
        bekannt = {r[0] for r in v.execute("SELECT DISTINCT geraet FROM geraetelog WHERE konto = ?", (konto,))}
        if geraet not in bekannt and len(bekannt) >= MAX_GERAETE:
            raise Abgelehnt(429)
        v.executemany("INSERT OR IGNORE INTO geraetelog (konto, geraet, folge, zeit, art, daten, empfangen) VALUES (?,?,?,?,?,?,?)", ok)
        v.execute("DELETE FROM geraetelog WHERE konto = ? AND geraet = ? AND folge <= "
                  "(SELECT folge FROM geraetelog WHERE konto = ? AND geraet = ? ORDER BY folge DESC LIMIT 1 OFFSET ?)",
                  (konto, geraet, konto, geraet, MAX_JE_GERAET))
    return len(ok)


def alte_loeschen(jetzt=None):
    """Zeilen älter als KEEP_TAGE löschen (täglich im Wächter und beim Annehmen). -> Anzahl."""
    grenze = (jetzt or jetzt_ms()) - KEEP_TAGE * 86400000
    with closing(konten.db()) as v, v:
        return v.execute("DELETE FROM geraetelog WHERE empfangen < ?", (grenze,)).rowcount


def lesen(kid, seit_ms):
    with closing(konten.db()) as v:
        return [dict(r) for r in v.execute("SELECT geraet, folge, zeit, art, daten FROM geraetelog WHERE konto = ? AND zeit >= ? "
                                           "ORDER BY zeit, folge", (kid, seit_ms))]


def _seit(angabe):
    zone = ZoneInfo("Europe/Berlin")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", angabe or ""):
        try:
            return int(datetime.datetime.fromisoformat(angabe).replace(tzinfo=zone).timestamp() * 1000)
        except ValueError:
            sys.exit("Datum unmöglich: " + angabe)
    tage = int(angabe) if (angabe or "").isdigit() else 2
    return jetzt_ms() - tage * 86400000


def main(a):
    if a[:1] != ["lesen"] or len(a) not in (2, 3):
        print(__doc__)
        return 1
    k = konten.konto_per_email(a[1]) if "@" in a[1] else konten.konto(a[1])
    if not k:
        print("No such account.", file=sys.stderr)
        return 1
    zone = ZoneInfo("Europe/Berlin")
    zeilen = lesen(k["id"], _seit(a[2] if len(a) == 3 else "2"))
    print(f"{len(zeilen)} events, {len({z['geraet'] for z in zeilen})} devices (times {zone.key})")
    for z in zeilen:
        w = json.loads(z["daten"])
        zeit = datetime.datetime.fromtimestamp(z["zeit"] / 1000, zone).strftime("%Y-%m-%d %H:%M:%S")
        rest = " ".join(f"{n}={w[n]}" for n in sorted(w))
        print(f"{'!! ' if z['art'] in FEHLERARTEN else '   '}{zeit} {z['geraet'][:8]} {z['art']:<9} {rest}".rstrip())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
