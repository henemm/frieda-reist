#!/usr/bin/env python3
"""Wächter und Erinnerer (Paket E, Issue #11; Baustein waechter, docs/produkt.md und docs/waechter.md).

Die KI wacht über das, was sich ändern kann, und meldet, was ansteht. Niemand muss selbst daran denken.

Wächter   Findet veränderliche Angaben (Merkmale mit veraenderlich: true) der Optionen im Plan und der Unterkünfte mit
          Nächten, die noch nie geprüft wurden oder deren Prüfdatum älter ist als regeln.waechter_frist_tage, und
          meldet jede den Organisator:innen (Art pruefung). Nachschlagen tut der AI-Client im Gespräch; Frieda hat
          keine eigene KI (ADR-0001, Paket O-4). Weicht ein Wert ab, wird er NICHT still übernommen.
Erinnerer Meldet Fristen und „ab“-Termine der Aufgaben und Buchungen an die Zuständigen, mit regeln.waechter_zahlung
          offene Zahlungen gebuchter Buchungen (#166).
Status    Erinnert die Organisator:innen an den fälligen Wechsel des Reisestatus: regeln.status_vorlauf_tage vor dem ersten
          Tag an „fest“, ab dem ersten Tag an „unterwegs“, nach dem letzten an „danach“ (#513). Gilt für jede Reise mit
          Tagen, auch ohne Baustein waechter. Die KI wechselt nie selbst; umgestellt wird auf der Reiseseite oder in der App.

Wächter und Erinnerer gelten nur, wenn der Baustein waechter eingeschaltet ist und der Status es zulässt (fest, unterwegs;
Aufgabenfristen zählen erst ab fest). Meldungen gehen an meldungen.jsonl der Ablage; der Konnektor zeigt sie im Überblick und unter
rueckmeldungen (Kanal app). Eine Sammelnachricht für den Betreiber (Kanal nachricht) schreibt `lauf --bericht`.
Gleiche Meldungen werden nicht doppelt angelegt (schluessel).

Aufrufe:
  python3 engine/waechter.py zeige <reise> [--heute JJJJ-MM-TT]           zeigt, was anstünde, ändert nichts
  python3 engine/waechter.py lauf [<reise>…] [--heute JJJJ-MM-TT] [--bericht DATEI]
        legt Meldungen an (ohne Reise: alle Reisen der Ablage); --bericht schreibt die
        Sammelnachricht für den Betreiber in DATEI, falls es etwas zu melden gibt und eine Reise den Kanal
        nachricht hat
  python3 engine/waechter.py rot-melden --reisen <a,b> --seit JJJJ-MM-TTTHH:MM:SSZ
        Meldung an die Organisator:innen jeder Reise, die seit diesem Zeitpunkt nicht veröffentlicht werden kann
        (betrieb/veroeffentlichen.sh, Issue #142); je Reise und Zeitpunkt nur einmal
  python3 engine/waechter.py loeschen
        entfernt Reisen nach der Schonfrist endgültig und Reisen des Löschprotokolls, die mit einer alten Sicherung
        zurückkamen (#381; Speicher, Ablage, Webordner, Bauordner, Stempel)
Umgebung: RM_ABLAGE, RM_SEITEN oder KN_SEITEN (Standard aus engine/instanz.py)
"""
import datetime
import json
import os
import secrets
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instanz  # noqa: E402
import geraetelog  # noqa: E402
import konten  # noqa: E402
import reise as rg  # noqa: E402
import rueckmeldungen as rm  # noqa: E402
import texte  # noqa: E402
import textform  # noqa: E402
from routen import ZAHLUNG_OFFEN, buchung_termine, erinnernde_zeitpunkte  # noqa: E402

UNGUELTIG = ("verworfen", "ersetzt")      # Optionen, die niemand mehr nachschlagen muss
MAX_PRUEFUNGEN = 15                       # Prüfmeldungen je Lauf, damit der Überblick lesbar bleibt
WIEDERHOLEN_TAGE = 7                      # überfällige Aufgaben und ein verpasster Statuswechsel melden sich so oft neu


def sprache_von(d):
    """Sprache der Reise (reise.yaml sprache): Meldungen landen in der Ablage der Reise und sprechen ihre Sprache (ADR-0006)."""
    return ((d or {}).get("reise") or {}).get("sprache") or texte.VORGABE_REISE


def tw(d, schluessel, /, **werte):
    """Text des Wächters aus dem Katalog in der Sprache der Reise."""
    return texte.t(sprache_von(d), "waechter." + schluessel, **werte)


def datum_de(iso, sprache=None):
    return texte.datum(str(iso)[:10], sprache or texte.VORGABE_REISE)


def tage_zwischen(von, bis):
    return (bis - von).days


def veroeffentlicht(reise):
    """Die veröffentlichte Seite (daten.json) oder None."""
    try:
        return json.loads((rm.seiten() / reise / "daten.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def aktiv(d):
    """Arbeitet der Wächter bei dieser Reise? -> (True, "") oder (False, Grund)."""
    rs = (d or {}).get("reise") or {}
    bausteine = rs.get("bausteine")
    if bausteine is not None and "waechter" not in bausteine:
        return False, tw(d, "aus")
    status = (rs.get("status") or {}).get("wert")
    if not rg.verhalten(status)["waechter"]:
        return False, tw(d, "wacht_nicht", w1=status or "planung")
    return True, ""


def regel(d, name):
    return (((d or {}).get("reise") or {}).get("regeln") or {}).get(name, rg.VORGABEN[name])


# ---------- Wächter: veränderliche Angaben ----------

def grund_text(d, g, alter):
    return tw(d, "nie_geprueft") if g is None else tw(d, "zuletzt_geprueft", w1=datum_de(g, sprache_von(d)), n=alter)


def zu_pruefen(d, heute, frist_tage):
    """Veränderliche Angaben, die noch nie oder zu lange nicht geprüft wurden -> Liste, zuerst die nie geprüften, dann die
    ältesten: {bezug, titel, merkmal, name, wert, geprueft, quelle, alter_tage, grund}."""
    r = (d or {}).get("route") or {}
    treffer = []

    def stufe(d, typ):   # wie routen.stufe_von: Stufe je Reise, ggf. je Unterkunftstyp („*“ für alle übrigen)
        s = d.get("stufe", "empfohlen")
        return s.get(str(typ or "").strip().lower(), s.get("*", "empfohlen")) if isinstance(s, dict) else s

    def pruefe(bezug, titel, merkmale, kriterien, typ=None):
        defs = {k["id"]: k for k in kriterien or []}
        for k, m in (merkmale or {}).items():
            if not defs.get(k, {}).get("veraenderlich") or m.get("auto") or stufe(defs[k], typ) == "aus":
                continue
            # Werte je Datum (docs/alternativen.md): der Hauptwert und jeder Eintrag mit „gilt“ hat sein eigenes Prüfdatum
            for e in [m] + list(m.get("je_datum") or []):
                g = e.get("geprueft")
                alter = tage_zwischen(datetime.date.fromisoformat(g), heute) if g else None
                if alter is not None and alter <= frist_tage:
                    continue
                gilt = ", ".join(datum_de(x, sprache_von(d)) for x in e.get("gilt") or [])
                treffer.append({"bezug": bezug, "titel": titel, "merkmal": k,
                                "name": defs[k]["name"] + (tw(d, "am", w1=gilt) if gilt else ""), "wert": e.get("wert"),
                                "geprueft": g, "quelle": e.get("quelle"), "alter_tage": alter,
                                "grund": grund_text(d, g, alter)})

    for w in r.get("wahlstellen") or []:
        for o in w["optionen"]:
            if o["aktiv"] and o["status"] not in UNGUELTIG:
                pruefe(o["id"], f"{w['titel']} › {o['titel']}", o.get("merkmale"), w.get("kriterien"))
    def lage(bezug, titel, ding):   # Lage (ADR-0004): Adresse und Punkt sind Aussagen mit Prüfdatum
        for feld, name in (("adresse", "Adresse"), ("punkt", "Koordinaten")):
            v = ding.get(feld)
            if not isinstance(v, dict) or not v.get("wert"):
                continue
            g = v.get("geprueft")
            alter = tage_zwischen(datetime.date.fromisoformat(g), heute) if g else None
            if alter is not None and alter <= frist_tage:
                continue
            treffer.append({"bezug": bezug, "titel": titel, "merkmal": feld, "name": name, "wert": str(v["wert"]), "geprueft": g,
                            "quelle": v.get("quelle"), "alter_tage": alter,
                            "grund": grund_text(d, g, alter)})

    for uid, u in (r.get("unterkuenfte") or {}).items():
        if u.get("naechte"):   # Merkmale der Art der Unterkunft (plan/arten.yaml)
            pruefe(uid, u.get("name") or uid, u.get("merkmale"), (r.get("merkmale") or {}).get(u.get("art")), u.get("art"))
            lage(uid, u.get("name") or uid, u)
    # Aufenthalte ohne Nacht und Strecken im Plan: dieselben Regeln (Abgleich 29.10.2026)
    for aid, a in (r.get("aufenthalte") or {}).items():
        if a.get("tage"):
            pruefe(aid, a.get("name") or aid, a.get("merkmale"), (r.get("merkmale") or {}).get(a.get("art")), a.get("art"))
            lage(aid, a.get("name") or aid, a)
    for sid in r.get("aktiv_strecken") or []:
        s_ = (r.get("strecken") or {}).get(sid) or {}
        if s_.get("merkmale"):
            pruefe(sid, s_.get("titel") or sid, s_.get("merkmale"), (r.get("merkmale") or {}).get(s_.get("art_schluessel")), s_.get("art_schluessel"))
    treffer.sort(key=lambda t: (t["alter_tage"] is not None, -(t["alter_tage"] or 0), t["bezug"], t["merkmal"]))
    return treffer


def pruefmeldungen(d, items, frist_tage):
    """Je zu prüfender Angabe eine Meldung an die Organisator:innen (ADR-0001, Paket O-4: der Wächter meldet, der
    AI-Client schlägt nach; kein KI-Lauf in Frieda). Höchstens MAX_PRUEFUNGEN je Lauf, die ältesten zuerst; dieselbe
    Angabe wird frühestens nach frist_tage wieder gemeldet."""
    an = organisator_von(d)
    aus = []
    for t in items[:MAX_PRUEFUNGEN]:
        text = (tw(d, "pruefung", w1=t["bezug"], w2=t["titel"], w3=t["name"], w4=t["wert"], w5=t["grund"])
                + (tw(d, "pruefung_quelle", w1=t["quelle"]) if t.get("quelle") else "") + tw(d, "pruefung_bitte"))
        aus.append({"an": an, "art": "pruefung", "ziel": t["bezug"], "bezug": t["bezug"], "text": text,
                    "schluessel": f"pruefung:{t['bezug']}:{t['merkmal']}:{t['name']}", "wiederholen": frist_tage})
    return aus


# ---------- Erinnerer: Fristen, „ab“-Termine, Statuswechsel ----------

def organisator_von(d):
    return [p["name"] for p in ((d or {}).get("reise") or {}).get("personen") or [] if rg.rolle_neu(p.get("rolle")) == "organisator"]


def empfaenger(d, zustaendig):
    """Zuständige Person (Vorname wie in reise.yaml) oder alle Organisator:innen, wenn niemand oder jemand Unbekanntes zuständig ist."""
    for p in ((d or {}).get("reise") or {}).get("personen") or []:
        if zustaendig and p["name"].casefold() == zustaendig.strip().casefold():
            return [p["name"]]
    return organisator_von(d)


def erinnerungen(d, aufgaben, heute, vorlauf):
    """Meldungen zu Fristen und „ab“-Terminen offener Aufgaben -> [{schluessel, an, art, ziel, text, bezug, wiederholen}].
    Nur wenn der Status Fristen zählen lässt (fest, unterwegs)."""
    if not rg.verhalten(((d or {}).get("reise") or {}).get("status", {}).get("wert"))["fristen"]:
        return []
    aus = []
    for a in aufgaben or []:
        if a["status"] not in ("offen", "in_arbeit"):
            continue
        an = empfaenger(d, a.get("zustaendig"))
        sp = sprache_von(d)
        if a.get("frist"):
            rest = tage_zwischen(heute, datetime.date.fromisoformat(a["frist"]))
            if rest < 0:
                aus.append({"schluessel": f"ueberfaellig:{a['id']}:{a['frist']}", "wiederholen": WIEDERHOLEN_TAGE,
                            "text": tw(d, "ueberfaellig_aufgabe", n=-rest, w1=a["id"], w2=a["titel"], w3=datum_de(a["frist"], sp))})
            elif rest <= vorlauf:
                aus.append({"schluessel": f"frist:{a['id']}:{a['frist']}", "wiederholen": None,
                            "text": tw(d, "frist_aufgabe", w1=tw(d, "heute") if rest == 0 else tw(d, "in_tagen", n=rest),
                                       w2=a["id"], w3=a["titel"], w4=datum_de(a["frist"], sp))})
        if a.get("ab") and datetime.date.fromisoformat(a["ab"]) <= heute:
            aus.append({"schluessel": f"ab:{a['id']}:{a['ab']}", "wiederholen": None,
                        "text": tw(d, "ab_aufgabe", w1=datum_de(a["ab"], sp), w2=a["id"], w3=a["titel"])})
        for m in aus:
            m.setdefault("an", an)
            m.setdefault("art", "erinnerung")
            m.setdefault("ziel", a["id"])
            m.setdefault("bezug", a["id"])
    return aus


def buchungsfristen(d, heute, vorlauf):
    """Fristen und Stornofristen der Buchungen (B-…, #76) wie Aufgabenfristen: an die Person, die gebucht hat, sonst an die
    Organisator:innen. Nur ab Status fest."""
    if not rg.verhalten(((d or {}).get("reise") or {}).get("status", {}).get("wert"))["fristen"]:
        return []
    aus = []
    for b in (((d or {}).get("route") or {}).get("buchungen") or {}).values():
        if b.get("status") == "storniert":
            continue
        an = empfaenger(d, b.get("wer"))
        titel = f"{b['id']} {b.get('titel') or ''}".strip()
        sp = sprache_von(d)
        neu = []
        r = (d or {}).get("route") or {}
        for x, t in buchung_termine(b):   # die Termine der Buchung und je Ding (#473)
            ttl = titel if x is None else f"{b['id']} {((r.get('strecken') or {}).get(x) or {}).get('titel') or ((r.get('unterkuenfte') or {}).get(x) or (r.get('aufenthalte') or {}).get(x) or {}).get('name') or x}"
            sx = "" if x is None else f"{x}:"
            if t.get("frist"):
                rest = tage_zwischen(heute, datetime.date.fromisoformat(t["frist"][:10]))   # mit Uhrzeit (#472): der Tag zählt
                was = t.get("frist_was") or tw(d, "frist_wort")
                if rest < 0:
                    neu.append({"schluessel": f"ueberfaellig:{b['id']}:{sx}{t['frist']}", "wiederholen": WIEDERHOLEN_TAGE,
                                "text": tw(d, "ueberfaellig_buchung", n=-rest, w1=was, w2=ttl, w3=texte.datum_uhr(t["frist"], sp or texte.VORGABE_REISE))})
                elif rest <= vorlauf:
                    neu.append({"schluessel": f"frist:{b['id']}:{sx}{t['frist']}", "wiederholen": None,
                                "text": tw(d, "frist_buchung", w1=tw(d, "heute") if rest == 0 else tw(d, "in_tagen", n=rest),
                                           w2=was, w3=ttl, w4=texte.datum_uhr(t["frist"], sp or texte.VORGABE_REISE))})
            if t.get("ab") and datetime.date.fromisoformat(t["ab"][:10]) <= heute:   # Issue #135: ab wann etwas geht (Check-in, Sitzplatzwahl)
                neu.append({"schluessel": f"ab:{b['id']}:{sx}{t['ab']}", "wiederholen": None,
                            "text": tw(d, "ab_buchung", w1=texte.datum_uhr(t["ab"], sp or texte.VORGABE_REISE), w2=t.get("ab_was") or tw(d, "etwas"), w3=ttl)})
        if b.get("storno_bis"):
            rest = tage_zwischen(heute, datetime.date.fromisoformat(b["storno_bis"]))
            if 0 <= rest <= vorlauf:
                neu.append({"schluessel": f"storno:{b['id']}:{b['storno_bis']}", "wiederholen": None,
                            "text": tw(d, "storno_buchung", w1=tw(d, "heute") if rest == 0 else tw(d, "bis", w1=datum_de(b["storno_bis"], sp)),
                                       w2=titel, w3=f" ({textform.klartext(b['storno'], eine_zeile=True)})" if b.get("storno") else "")})
        for m in neu:
            m.update({"an": an, "art": "erinnerung", "ziel": b["id"], "bezug": b["id"]})
        aus += neu
    return aus


def zeitpunkte_erinnern(d, heute):
    """Zeitpunkt-Merkmale mit erinnern (#665) wie das Feld ab einer Buchung: einmal je Termin, sobald sein Tag da ist, an die
    Organisator:innen. Nur ab Status fest; ohne Datum keine Erinnerung; denselben Zeitpunkt wie eine Buchungs-ab desselben Dings
    meldet nur die Buchung."""
    if not rg.verhalten(((d or {}).get("reise") or {}).get("status", {}).get("wert"))["fristen"]:
        return []
    sp = sprache_von(d)
    aus = []
    for z in erinnernde_zeitpunkte((d or {}).get("route")):
        if datetime.date.fromisoformat(z["tag"]) > heute:
            continue
        aus.append({"schluessel": f"zeit:{z['ding']}:{z['merkmal']}:{z['wert']}", "wiederholen": None,
                    "text": tw(d, "zeit_merkmal", w1=texte.datum_uhr(z["wert"], sp or texte.VORGABE_REISE), w2=z["name"], w3=f"{z['ding']} {z['titel']}"),
                    "an": empfaenger(d, None), "art": "erinnerung", "ziel": z["ding"], "bezug": z["ding"]})
    return aus


def erster_tag_je_ding(d):
    """Erster Tag des aktuellen Plans, an dem eine Unterkunft (Nacht), ein Aufenthalt oder eine Strecke vorkommt -> {ID: JJJJ-MM-TT}."""
    aus = {}
    for t in ((d or {}).get("route") or {}).get("tage") or []:
        ids = [s.get("id") for s in t.get("strecken") or []] + list(t.get("aufenthalte") or []) \
            + [(t.get("nacht") or {}).get("unterkunft")]
        for x in ids:
            if x and x not in aus:
                aus[x] = t["datum"]
    return aus


def zahlungen_offen(d, heute, vorlauf):
    """Offene Zahlungen (#166, nur mit regeln.waechter_zahlung): eine gebuchte Buchung mit Zahlstand offen oder angezahlt, deren
    Frist oder erster Reisetag ihrer Dinge in höchstens vorlauf Tagen liegt; danach alle 7 Tage neu, bis sich der Zahlstand
    ändert. vor_ort, inklusive und bezahlt melden nie. An die Person, die gebucht hat, sonst an die Organisator:innen."""
    if not regel(d, "waechter_zahlung") or not rg.verhalten(((d or {}).get("reise") or {}).get("status", {}).get("wert"))["fristen"]:
        return []
    erster = erster_tag_je_ding(d)
    aus = []
    for b in (((d or {}).get("route") or {}).get("buchungen") or {}).values():
        z = b.get("zahlung")
        if b.get("status") != "gebucht" or z not in ZAHLUNG_OFFEN:
            continue
        termine = [(b["frist"], 0, "frist_wort")] if b.get("frist") else []   # bei gleichem Tag zählt die Frist
        tage = [erster[x] for x in b.get("fuer") or [] if x in erster]
        if tage:
            termine.append((min(tage), 1, "erster_tag"))
        if not termine:
            continue
        stichtag, _, wort = min(termine)
        if tage_zwischen(heute, datetime.date.fromisoformat(stichtag[:10])) > vorlauf:
            continue
        titel = f"{b['id']} {b.get('titel') or ''}".strip()
        aus.append({"schluessel": f"zahlung:{b['id']}:{z}", "wiederholen": WIEDERHOLEN_TAGE,
                    "text": tw(d, "zahlung_offen", w1=texte.t(sprache_von(d), "seite.buchung.zahlung." + z), w2=titel,
                               w3=f" ({b['bezahlt']})" if b.get("bezahlt") else "", w4=tw(d, wort),
                               w5=datum_de(stichtag, sprache_von(d))),
                    "an": empfaenger(d, b.get("wer")), "art": "erinnerung", "ziel": b["id"], "bezug": b["id"]})
    return aus


def statuswechsel(d, heute):
    """Erinnert die Organisator:innen an einen fälligen Statuswechsel (#513), bei jeder Reise mit Tagen, auch ohne Baustein
    waechter: <status_vorlauf_tage> Tage vor dem ersten Tag an „fest“ (aus idee oder planung), ab dem ersten Tag an
    „unterwegs“, nach dem letzten an „danach“. Die KI wechselt den Status nie selbst; umstellen tut eine Organisator:in
    auf der Reiseseite (Tipp auf den Status) oder in der Claude-App."""
    tage = ((d or {}).get("route") or {}).get("tage") or []
    st = (((d or {}).get("reise") or {}).get("status") or {}).get("wert") or "planung"
    if not tage or st not in ("idee", "planung", "fest", "unterwegs"):
        return []
    sp = sprache_von(d)
    start, ende = datetime.date.fromisoformat(tage[0]["datum"]), datetime.date.fromisoformat(tage[-1]["datum"])
    jetzt = tw(d, "status." + st)
    if heute > ende:
        ziel, text = "danach", tw(d, "ende_erreicht", w1=datum_de(ende.isoformat(), sp), w2=jetzt)
    elif heute == start and st != "unterwegs":
        ziel, text = "unterwegs", tw(d, "start_heute", w1=jetzt)
    elif heute > start and st != "unterwegs":
        ziel, text = "unterwegs", tw(d, "start_erreicht", w1=datum_de(start.isoformat(), sp), w2=jetzt)
    elif st in ("idee", "planung") and 0 < tage_zwischen(heute, start) <= regel(d, "status_vorlauf_tage"):
        ziel, text = "fest", tw(d, "beginnt_in", n=tage_zwischen(heute, start), w1=datum_de(start.isoformat(), sp), w2=jetzt)
    else:
        return []
    return [{"schluessel": f"status:{st}:{ziel}", "wiederholen": WIEDERHOLEN_TAGE, "an": organisator_von(d), "art": "status",
             "ziel": "reise", "bezug": "reise", "extra": {"status_bei": st, "status_ziel": ziel},
             "text": tw(d, "statuswechsel", w1=text, w2=tw(d, "status." + ziel)) + tw(d, "status_folge." + ziel)}]


def neue_meldungen(o, meldungen, jetzt, trocken=False):
    """Meldungen anlegen, die es (innerhalb ihrer Wiederholfrist) noch nicht gibt -> angelegte."""
    vorhanden = rm.meldungen(o)
    neu = []
    for m in meldungen:
        if not m["an"]:
            continue
        gleiche = [v for v in vorhanden if v.get("schluessel") == m["schluessel"]]
        if gleiche:
            if m["wiederholen"] is None:
                continue
            letzte = datetime.date.fromisoformat(gleiche[0]["erstellt"][:10])   # neueste zuerst
            if tage_zwischen(letzte, jetzt.date()) < m["wiederholen"]:
                continue
        if not trocken:
            rm.meldung_anlegen(o, m["an"], m["art"], m["ziel"], m["text"], schluessel=m["schluessel"], bezug=m["bezug"],
                               zeit=jetzt, extra=m.get("extra"))
        neu.append(m)
    return neu


# ---------- Lauf ----------

def bericht_text(reise, d, neu, items):
    titel = ((d or {}).get("reise") or {}).get("titel") or reise
    z = [f"{titel}:"]
    for m in neu:
        z.append(f"- {', '.join(m['an'])}: {m['text']}")
    offen = len(items) - sum(1 for m in neu if m["art"] == "pruefung")
    if offen > 0 and any(m["art"] == "pruefung" for m in neu):
        z.append("- " + tw(d, "weitere", w1=offen))
    return "\n".join(z)


def lauf_reise(reise, heute=None, trocken=False):
    """Einen Durchgang für eine Reise -> {"aktiv", "grund", "meldungen", "zu_pruefen", "bericht", "nachricht"}."""
    jetzt = datetime.datetime.combine(heute, datetime.datetime.now().time(), datetime.timezone.utc) if heute \
        else datetime.datetime.now(datetime.timezone.utc)
    heute = heute or jetzt.date()
    d, o = veroeffentlicht(reise), rm.ordner(reise)
    ergebnis = {"aktiv": False, "grund": "", "meldungen": [], "zu_pruefen": [], "bericht": "", "nachricht": False}
    if d is None or o is None:
        ergebnis["grund"] = "Trip is not published or accepts no input."
        return ergebnis
    # Statuswechsel gilt für jede Reise mit Tagen, auch ohne Baustein waechter und vor „fest“ (#513)
    status = neue_meldungen(o, statuswechsel(d, heute), jetzt, trocken)
    ergebnis["meldungen"] = status
    ok, grund = aktiv(d)
    ergebnis["grund"] = grund
    if not ok:
        return ergebnis
    ergebnis["aktiv"] = True
    frist = regel(d, "waechter_frist_tage")
    items = zu_pruefen(d, heute, frist)
    ergebnis["zu_pruefen"] = items
    wunsch = (erinnerungen(d, rm.aufgaben(o), heute, regel(d, "erinnerung_vorlauf_tage"))
              + buchungsfristen(d, heute, regel(d, "erinnerung_vorlauf_tage")) + zeitpunkte_erinnern(d, heute)
              + zahlungen_offen(d, heute, regel(d, "erinnerung_vorlauf_tage")) + pruefmeldungen(d, items, frist))
    ergebnis["meldungen"] = status + neue_meldungen(o, wunsch, jetzt, trocken)
    ergebnis["nachricht"] = "nachricht" in regel(d, "meldekanal")
    if ergebnis["meldungen"]:
        ergebnis["bericht"] = bericht_text(reise, d, ergebnis["meldungen"], items)
    return ergebnis


def rot_melden(reisen, seit):
    """Issue #142: Kann eine Reise seit `seit` (UTC, JJJJ-MM-TTTHH:MM:SSZ, Beginn der Rot-Phase) nicht veröffentlicht werden
    (Baufehler), bekommen ihre Organisator:innen eine Meldung (Art betrieb: unabhängig vom Baustein waechter). Der Schlüssel enthält seit: je Reise und Rot-Phase genau eine
    Meldung, jeder weitere Aufruf ist gefahrlos. Aufgerufen von betrieb/veroeffentlichen.sh -> angelegte Meldungen."""
    zeit = datetime.datetime.strptime(seit, "%Y-%m-%dT%H:%M:%SZ")
    jetzt = datetime.datetime.now(datetime.timezone.utc)
    neu = []
    for reise in reisen:
        d, o = veroeffentlicht(reise), rm.ordner(reise)
        if d is None or o is None:
            continue
        titel = ((d.get("reise") or {}).get("titel")) or reise
        text = tw(d, "veroeffentlichen_rot", w1=titel, w2=datum_de(seit, sprache_von(d)), w3=f"{zeit:%H:%M}")
        neu += neue_meldungen(o, [{"schluessel": f"veroeffentlichen-rot:{reise}:{seit}", "wiederholen": None,
                                   "an": organisator_von(d), "art": "betrieb", "ziel": "reise", "bezug": "reise",
                                   "text": text}], jetzt)
    return neu


def _orte_der_reise(reise):
    """Was außerhalb des Reisespeichers zu einer Reise gehört: Ablage der Instanz (Belege, Rückmeldungen, Aufgaben),
    Webordner, Bauordner mit Stand-Datei und die Stempel des Veröffentlichens."""
    bau = instanz.dienst() / "bau" / "reisen"
    return [rm.ablage() / reise, instanz.seiten() / reise, bau / reise, bau / f"{reise}.stand",
            *(instanz.dienst() / "reise-stand").glob(f"{reise}.*")]


def _seitenlink_entfernen(reise):
    """Den geheimen Link der Reise aus seiten.json des Konnektors nehmen (betrieb/freischalten.sh schreibt ihn). Der
    nginx-Baustein des Links entfernt der nächste Lauf von Veröffentlichen (#527); bis dahin liefert er 404."""
    p = Path(os.environ.get("KN_SEITENLINKS") or instanz.konnektor() / "seiten.json")
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if isinstance(d, dict) and reise in d:
        del d[reise]
        tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        os.chmod(tmp, 0o600)
        tmp.replace(p)


def _noch_da(reise, im_speicher):
    return reise in im_speicher or any(p.exists() or p.is_symlink() for p in _orte_der_reise(reise))


def loeschungen_ausfuehren():
    """Täglicher Lauf (#381): entfernt jede Reise mit abgelaufener Schonfrist und jede Reise des Löschprotokolls, die nach
    dem Rückspielen einer alten Sicherung wieder auftaucht. Vorher ein Schnappschuss, nach jeder Reise pruefen über alle
    verbleibenden Reisen (nicht grün: Abbruch mit Fehler, keine weitere Reise), am Ende verdichten und ein frischer
    Schnappschuss, dann Vormerkung weg und Eintrag ins Löschprotokoll. Den nginx-Baustein der Reise entfernt danach der
    nächste Lauf von Veröffentlichen mit Root-Rechten (betrieb/veroeffentlichen.sh, #527); der Wächter hat keine.
    -> entfernte Reisen."""
    import reisespeicher as rs
    im_speicher = set(rs.reisen(mit_vorgemerkten=True))
    reisen = konten.faellige_loeschungen()
    reisen += [r for r in konten.loeschprotokoll() if r not in reisen and _noch_da(r, im_speicher)]
    reisen = [r for r in reisen if rm.REISE_MUSTER.match(r)]
    if not reisen:
        return []
    try:
        rs.sichern()
    except rs.AblageFehlt:
        # nach dem Rückspielen einer alten Sicherung fehlen Ablagedateien der schon gelöschten Reisen; das hält nur auf,
        # wenn auch eine verbleibende Reise betroffen ist
        if [f for f in rs.pruefen() if f.split(" ", 1)[0].rstrip(":") not in reisen]:
            raise
    erledigt = []
    for reise in reisen:
        rs.reise_entfernen(reise)
        for p in _orte_der_reise(reise):
            if p.is_dir() and not p.is_symlink():
                shutil.rmtree(p)
            else:
                p.unlink(missing_ok=True)
        _seitenlink_entfernen(reise)
        funde = rs.pruefen()
        if funde:
            raise RuntimeError(f"trip store check failed after removing {reise}: {funde[0]}")
        erledigt.append(reise)
        print(f"{reise}: removed for good.")
    rs.verdichten()
    rs.sichern()
    for reise in erledigt:
        konten.loeschung_abschliessen(reise)
    return erledigt


BILD_FELDER_WEG = ("dateien", "bildunterschrift", "alt", "titelbild", "breite", "hoehe")   # wie schreiben.bild_entfernen


def _bild_eintrag(reise, bid):
    """Eintrag bid aus plan/bilder.yaml des neuesten Stands -> (roh, liste, eintrag); ohne Liste (None, None, None)."""
    import yaml
    import bilder
    import reisespeicher as rs
    try:
        roh = rs.datei(reise, bilder.LISTE).decode("utf-8")
    except KeyError:
        return None, None, None
    daten = yaml.safe_load(roh) or {}
    liste = daten.get("bilder") if isinstance(daten, dict) else None
    return roh, liste, next((x for x in liste or [] if isinstance(x, dict) and x.get("id") == bid), None)


def _dasselbe_foto(reise, bid, b, summen):
    """Ist der Eintrag b (nicht entfernt) das Foto des Löschprotokolls? Nur ein eigenes Foto (quelle eigen); trägt die Zeile
    Prüfsummen (#582), muss eine Fassung im neuesten Stand eine davon haben oder es keine Fassung mehr geben. Ein Bild aus
    Commons oder ein anderes Foto, das nach dem Rückspielen einer Sicherung von vor dem Hochladen dieselbe ID bekam, ist es
    nicht. Zeilen von vorher (ohne Prüfsummen) binden nur über die Quelle."""
    import reisespeicher as rs
    if b.get("quelle") != "eigen":
        return False
    if not summen:
        return True
    jetzt = rs.bild_pruefsummen(reise, bid, nur_neuester=True)
    return not jetzt or bool(jetzt & summen)


def _bild_eintrag_entfernen(reise, bid, datum, roh, liste, b):
    """Steht ein Foto des Löschprotokolls in plan/bilder.yaml des neuesten Stands wieder als nicht entfernt (zurückgespielte
    Sicherung), schreibt der Lauf einen gewöhnlichen Vorgang (nur anhängen, ADR-0009): Status entfernt, entfernt {datum aus
    dem Protokoll, wer: der tägliche Lauf}, ohne Dateien, Texte und Titelbild, wie das Werkzeug bild_entfernen. Die
    hochladende Person kennt das Protokoll mit Absicht nicht. Der Aufrufer hat geprüft, dass b dasselbe Foto ist
    (_dasselbe_foto). -> True, wenn ein Vorgang geschrieben ist."""
    import yaml
    import bilder
    import reisespeicher as rs
    try:
        sprache = (yaml.safe_load(rs.datei(reise, "reise.yaml").decode("utf-8")) or {}).get("sprache")
    except (KeyError, yaml.YAMLError, AttributeError):
        sprache = None
    sprache = sprache if sprache in texte.SPRACHEN else texte.VORGABE_REISE
    wer = texte.t(sprache, "waechter.bild_entfernt_wer")
    for feld in BILD_FELDER_WEG:
        b.pop(feld, None)
    b.update(status="entfernt", entfernt={"datum": datetime.date.fromisoformat(str(datum)[:10]), "wer": wer})
    kopf = "".join(z + "\n" for z in roh.splitlines() if z.startswith("#"))   # Kopfkommentar der Liste bleibt
    neu = kopf + yaml.safe_dump({"bilder": liste}, allow_unicode=True, sort_keys=False, width=10**6)
    rs.vorgang_schreiben(reise, {bilder.LISTE: neu.encode("utf-8")}, wer=wer, werkzeug="bild_entfernen",
                         titel=texte.t(sprache, "schreiben.titel.bild_entfernt", bid=bid), erwartet=rs.stand_nummer(reise))
    return True


def _bildloeschung_nachholen(z):
    """Eine Zeile des Löschprotokolls (konten.bild_loeschungen) -> (Eintrag zurückgesetzt, Fassungen geleert).

    Eine Vormerkung (bestaetigt 0: vor dem Vorgang von bild_entfernen geschrieben, danach nicht bestätigt) gilt nur, wenn der
    Eintrag im neuesten Stand entfernt ist; dann wird sie bestätigt, auch wenn sie jung ist. Sonst ist der Vorgang (noch) nicht
    festgeschrieben, und die Vormerkung fällt weg, ohne dass etwas geändert wird, aber erst, wenn sie älter als
    konten.BILD_VORMERKUNG_FRIST ist (#649); eine junge bleibt stehen und wird im nächsten Lauf neu bewertet. Gehandelt wird nur am selben Foto (_dasselbe_foto); geleert werden
    die Fassungen nur, wenn jede ihrer Prüfsummen zum Foto gehört (Zeilen mit Prüfsummen) oder, bei Zeilen von vorher, kein
    anderes Bild die ID trägt."""
    import bilder
    import reisespeicher as rs
    from contextlib import closing
    reise, bid, summen = z["reise"], z["bild"], z["pruefsummen"]
    roh, liste, b = _bild_eintrag(reise, bid)
    if not z["bestaetigt"]:
        if not bilder.entfernt(b):
            konten.bild_loeschung_verwerfen(reise, bid, nur_aelter_als=konten.BILD_VORMERKUNG_FRIST)
            return False, False
        konten.bild_loeschung_bestaetigen(reise, bid)
    fremd = b is not None and not bilder.entfernt(b) and not _dasselbe_foto(reise, bid, b, summen)
    if fremd:
        print(f"{reise}: image {bid} in the removal log, but the current {bid} is another image; left alone.")
        return False, False
    eintrag = b is not None and not bilder.entfernt(b) and _bild_eintrag_entfernen(reise, bid, z["datum"], roh, liste, b)
    pfade = tuple(f"medien/bilder/{bid}-{breite}.webp" for breite in rs.BILD_FASSUNGEN)
    with closing(rs.db()) as v:
        noch = v.execute("SELECT 1 FROM versionen WHERE reise = ? AND pfad IN (?, ?) AND "
                         "(inhalt IS NOT NULL OR pruefsumme IS NOT NULL) LIMIT 1", (reise, *pfade)).fetchone()
    if noch and summen and not rs.bild_pruefsummen(reise, bid) <= summen:
        print(f"{reise}: image {bid}: other content under its paths; versions left alone.")
        noch = None
    if noch:
        rs.bild_entfernen(reise, bid)
    return bool(eintrag), bool(noch)


def bildloeschungen_nachholen():
    """Täglicher Lauf (#582): Für jedes eigene Foto im Löschprotokoll (konten.bild_loeschungen), das nach dem Rückspielen
    einer alten Sicherung (oder wenn das Leeren nach dem Entfernen scheiterte) zurück ist, holt der Lauf das Entfernen nach:
    steht sein Eintrag wieder als nicht entfernt in der Liste, ein Vorgang wie das Werkzeug bild_entfernen
    (_bild_eintrag_entfernen); haben seine Fassungen in einer Version noch Inhalt, reisespeicher.bild_entfernen. Nur am selben
    Foto (_bildloeschung_nachholen). Ein Fehler bei einem Bild (etwa ein Schreibvorgang dazwischen) bleibt im Protokoll, der
    nächste Lauf versucht es erneut. -> [(reise, bid)] der nachgeholten Bilder."""
    import reisespeicher as rs
    if not rs.pfad().exists():
        return []
    erledigt = []
    for z in konten.bild_loeschungen():
        reise, bid = z["reise"], z["bild"]
        if not rm.REISE_MUSTER.match(reise) or not rs.BILD_KENNUNG.fullmatch(bid):
            continue
        try:
            eintrag, noch = _bildloeschung_nachholen(z)
        except Exception as e:   # ein Bild hält die übrigen nicht auf
            print(f"WARNING {reise}: image {bid} not removed again ({type(e).__name__}: {e}), next run retries.")
            continue
        if eintrag or noch:
            erledigt.append((reise, bid))
            print(f"{reise}: image {bid} removed again.")
    return erledigt


def alle_reisen():
    """Reisen der Ablage ohne die zur Löschung vorgemerkten (#381): keine Erinnerungen, keine Meldungen aus ihnen."""
    if not rm.ablage().is_dir():
        return []
    weg = konten.vorgemerkte_reisen()
    return sorted(p.name for p in rm.ablage().iterdir() if p.is_dir() and rm.REISE_MUSTER.match(p.name) and p.name not in weg)


def zeige(reise, heute):
    d = veroeffentlicht(reise)
    if d is None:
        print(f"{reise}: not published.")
        return
    for m in statuswechsel(d, heute):
        print(f"  Message to {', '.join(m['an']) or '–'}: {m['text']}")
    ok, grund = aktiv(d)
    print(f"{reise}: " + ("watcher active" if ok else grund))
    if not ok:
        return
    items = zu_pruefen(d, heute, regel(d, "waechter_frist_tage"))
    print(f"To check ({len(items)}, deadline {regel(d, 'waechter_frist_tage')} days):")
    for t in items:
        print(f"  {t['bezug']} {t['name']}: {t['wert']} – {t['grund']}")
    o = rm.ordner(reise)
    vorlauf = regel(d, "erinnerung_vorlauf_tage")
    for m in (erinnerungen(d, rm.aufgaben(o) if o else [], heute, vorlauf) + buchungsfristen(d, heute, vorlauf)
              + zeitpunkte_erinnern(d, heute) + zahlungen_offen(d, heute, vorlauf)):
        print(f"  Message to {', '.join(m['an']) or '–'}: {m['text']}")


def lauf(reisen, heute, bericht):
    berichte = []
    for reise in reisen or alle_reisen():
        r = lauf_reise(reise, heute)
        if not r["aktiv"]:
            print(f"{reise}: {r['grund']}" + (f" ({len(r['meldungen'])} status message(s))" if r["meldungen"] else ""))
            continue
        print(f"{reise}: {len(r['meldungen'])} new message(s), {len(r['zu_pruefen'])} value(s) to check")
        if r["bericht"] and r["nachricht"]:
            berichte.append(r["bericht"])
    if bericht and berichte:
        Path(bericht).write_text("\n\n".join(berichte) + "\n", encoding="utf-8")


def main(a):
    heute = None
    if "--heute" in a:
        i = a.index("--heute")
        try:
            heute = datetime.date.fromisoformat(a[i + 1])
        except (IndexError, ValueError):
            sys.exit("--heute needs a date YYYY-MM-DD.")
        a = a[:i] + a[i + 2:]
    bericht = None
    if "--bericht" in a:
        i = a.index("--bericht")
        if i + 1 >= len(a):
            sys.exit("--bericht needs a file.")
        bericht = a[i + 1]
        a = a[:i] + a[i + 2:]
    if a[:1] == ["rot-melden"]:
        try:
            reisen = [r for r in a[a.index("--reisen") + 1].split(",") if r]
            seit = a[a.index("--seit") + 1]
            datetime.datetime.strptime(seit, "%Y-%m-%dT%H:%M:%SZ")
        except (ValueError, IndexError):
            sys.exit("rot-melden needs --reisen <a,b> and --seit YYYY-MM-DDTHH:MM:SSZ.")
        for m in rot_melden(reisen, seit):
            print(f"Message to {', '.join(m['an'])}: {m['schluessel']}")
        return 0
    if a == ["loeschen"]:
        try:
            loeschungen_ausfuehren()
            bildloeschungen_nachholen()
            geraetelog.alte_loeschen()
        except Exception as f:   # noqa: BLE001  der Lauf meldet über betrieb/waechter.sh, keine weitere Reise
            print(f"ERROR: {type(f).__name__}: {f}", file=sys.stderr)
            return 1
        return 0
    if a[:1] == ["zeige"] and len(a) == 2:
        zeige(a[1], heute or datetime.date.today())
    elif a[:1] == ["lauf"]:
        lauf(a[1:], heute, bericht)
    else:
        print(AUFRUF)
        return 1
    return 0


AUFRUF = """Usage:
  python3 engine/waechter.py zeige <trip> [--heute YYYY-MM-DD]          show what would be due, change nothing
  python3 engine/waechter.py lauf [<trip>...] [--heute YYYY-MM-DD] [--bericht FILE]
        create messages (without a trip: all trips in the store); --bericht writes the collective message for
        the operator to FILE if there is something to report and a trip has the channel nachricht
  python3 engine/waechter.py rot-melden --reisen <a,b> --seit YYYY-MM-DDTHH:MM:SSZ
        message to the organisers of every trip that cannot be published since that time
        (betrieb/veroeffentlichen.sh, issue #142); once per trip and time
  python3 engine/waechter.py loeschen
        remove trips whose grace period has ended, and deleted trips that came back with an old backup (issue #381);
        remove own photos of the deletion log again that came back with an old backup (issue #582)
Environment: RM_ABLAGE, RM_SEITEN or KN_SEITEN (default from engine/instanz.py)"""


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
