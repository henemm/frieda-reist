"""#817: Unterabschnitte am Wissen und an Orten über knowledge_update ändern; source, checked und note je Merkmal kommen an,
unbekannte Schlüssel lehnt der Schreibweg ab. Die Aufrufe gehen wie vom AI-Client durch den Eingabeschritt des Konnektors."""
import datetime
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import konnektor as kn  # noqa: E402
import schreiben as sb  # noqa: E402
from test_schreiben import KARL, auf_main, repo, routen_auf_main, schreiber  # noqa: E402,F401

WERKZEUGE = [kn.DING_AENDERN, kn.DING_ANLEGEN, kn.WISSEN_AENDERN, kn.LESETEXT_SCHREIBEN]
WISSEN, ORTE = "inhalt/wissen.md", "inhalt/orte.md"


def aufruf(s, werkzeug, **args):
    name, intern = kn.aufruf_intern(WERKZEUGE, werkzeug, args)
    s.vorbereiten()
    return s.schreiben("beispielreise", name, {**KARL, "args": intern})


def bloecke(text):
    """Überschrift -> Text, je ## und ###."""
    teile = re.split(r"(?m)^(#{2,3} .*)$", text)
    return dict(zip(teile[1::2], teile[2::2]))


# ---------- Unterabschnitte ----------

def test_unterabschnitt_des_wissens_aendern(repo):
    s = schreiber(repo)
    vorher = bloecke(auf_main("beispielreise", WISSEN))
    a = aufruf(s, "knowledge_update", target="W-05.nationalpark-saechsische-schweiz", text="Gegründet 1990 (Test).[^1]", source="Buch (Test)", reason="knapper")
    assert a["ok"], a
    nachher = bloecke(auf_main("beispielreise", WISSEN))
    kopf = "### Nationalpark Sächsische Schweiz"
    assert nachher[kopf].startswith("\nGegründet 1990 (Test).[^1]\n\n*Herkunft: Buch (Test); Unterabschnitt berichtigt am ")
    assert "93,5 km²" not in nachher[kopf] and "(knapper).*" in nachher[kopf]
    assert {k: v for k, v in nachher.items() if k != kopf} == {k: v for k, v in vorher.items() if k != kopf}
    # noch einmal: die eigene Herkunftszeile wird ersetzt, nicht gestapelt
    aufruf(s, "knowledge_update", target="W-05.nationalpark-saechsische-schweiz", text="Zweite Fassung.[^1]", source="Anruf (Test)", reason="genauer")
    assert bloecke(auf_main("beispielreise", WISSEN))[kopf].count("*Herkunft:") == 1


def test_unterabschnitt_am_ort_text_und_ueberschrift(repo):
    s = schreiber(repo)
    vorher = bloecke(auf_main("beispielreise", ORTE))
    a = aufruf(s, "knowledge_update", target="O-03.ankommen", new_title="Ankunft Do 25.2. 20:15", text="Ankunft jetzt um 20:15 Uhr (Test).",
               source="Fahrplan (Test)", reason="neue Zeit")
    assert "O-03.ankunft-do-25-2-20-15" in a["text"]
    nachher = bloecke(auf_main("beispielreise", ORTE))
    neu = nachher.pop("### Ankunft Do 25.2. 20:15")
    assert "### Ankommen" not in nachher and "Ankunft jetzt um 20:15 Uhr (Test)." in neu
    assert "[^1]: Frauenkirche" in neu   # die Fußnote gilt für die ganze Datei (O-01) und bleibt
    vorher.pop("### Ankommen")
    assert nachher == vorher


def test_nur_die_ueberschrift_verweise_ziehen_mit(repo):
    s = schreiber(repo)
    vorher = bloecke(auf_main("beispielreise", WISSEN))["### Der Hockstein"]
    aufruf(s, "knowledge_update", target="W-05.der-hockstein", new_title="Hockstein und Wolfsschlucht", reason="klarer")
    assert bloecke(auf_main("beispielreise", WISSEN))["### Hockstein und Wolfsschlucht"] == vorher
    for rel in ("plan/routen.yaml", "inhalt/orte-wissen.yaml"):
        t = auf_main("beispielreise", rel)
        assert "W-05.hockstein-und-wolfsschlucht" in t and "W-05.der-hockstein" not in t


def test_herkunft_die_auch_fuer_andere_gilt_bleibt(repo):
    s = schreiber(repo)
    aufruf(s, "knowledge_update", target="W-06", text="### Eins\nA\n\n### Kirnitzschtalbahn\nB\n\n### Drei\nC", source="Sammelquelle (Test)", reason="neu")
    for fassung in ("C neu", "C noch neuer"):
        aufruf(s, "knowledge_update", target="W-06.drei", text=fassung, source="Einzelquelle (Test)", reason="Zeit")
    drei = bloecke(auf_main("beispielreise", WISSEN))["### Drei"]
    assert drei.count("Sammelquelle (Test)") == 1 and drei.count("Einzelquelle (Test)") == 1


def test_sammelherkunft_bleibt_beim_berichtigen_stueck_fuer_stueck(repo):
    s = schreiber(repo)
    aufruf(s, "knowledge_update", target="W-06", text="### Eins\nA\n\n### Kirnitzschtalbahn\nB\n\n### Drei\nC", source="Sammel", reason="neu")
    aufruf(s, "knowledge_update", target="W-06.kirnitzschtalbahn", text="B neu", source="EinzelB", reason="n")
    a = aufruf(s, "knowledge_update", target="W-06.drei", text="C neu", source="EinzelC", reason="n")
    assert "Sammel" in bloecke(auf_main("beispielreise", WISSEN))["### Drei"] and "auch für den Text davor" in a["text"]
    # erst wenn jeder Text davor seine eigene Herkunft trägt, geht die gemeinsame mit
    aufruf(s, "knowledge_update", target="W-06.eins", text="A neu", source="EinzelA", reason="n")
    aufruf(s, "knowledge_update", target="W-06.drei", text="C zwei", source="EinzelC", reason="n")
    assert "Sammel" not in auf_main("beispielreise", WISSEN)


def test_antwort_nennt_den_ersetzten_text_samt_nachtrag(repo):
    s = schreiber(repo)
    aufruf_schreiben = {**KARL, "args": {"abschnitt": "W-05", "text": "Zusatz zu Parkplätzen", "quelle": "Z (Test)"}}
    s.vorbereiten()
    s.schreiben("beispielreise", "wissen_schreiben", aufruf_schreiben)
    a = aufruf(s, "knowledge_update", target="W-05.der-hockstein", text="Hockstein neu.[^4]", source="H", reason="n")
    assert "Zusatz zu Parkplätzen" in a["text"] and "291 m" in a["text"]


@pytest.mark.parametrize("ziel, datei", [("O-03.ankommen", ORTE), ("W-05.der-hockstein", WISSEN)])
def test_fussnote_mit_vergebener_nummer_bekommt_eine_freie(repo, ziel, datei):
    s = schreiber(repo)
    vorher = [z for z in auf_main("beispielreise", datei).split("\n") if z.startswith("[^")]
    aufruf(s, "knowledge_update", target=ziel, text="Neu.[^1]\n\n[^1]: Ganz andere Quelle | https://example.org | 1.1.2026", source="Q", reason="n")
    t = auf_main("beispielreise", datei)
    n = len(vorher) + 1
    assert all(t.count(z) == 1 for z in vorher) and f"Neu.[^{n}]" in t and f"[^{n}]: Ganz andere Quelle" in t
    aufruf(s, "knowledge_update", target=ziel, text=f"Zwei.[^1]\n\n{vorher[0]}", source="Q", reason="n")   # gleicher Nachweis: nicht doppelt
    assert auf_main("beispielreise", datei).count(vorher[0]) == 1 and "Zwei.[^1]" in auf_main("beispielreise", datei)


@pytest.mark.parametrize("args, grund", [
    (dict(target="W-05.gibt-es-nicht", text="x", source="y"), "gibt es nicht.*W-05.der-hockstein"),
    (dict(target="O-99.x", text="x", source="y"), "gibt es nicht"),
    (dict(target="W-05.der-hockstein", text="x"), "„(quelle|source)“ fehlt"),
    (dict(target="W-05.der-hockstein", text="### Der Hockstein\nx", source="y"), "ohne Überschrift"),
    (dict(target="W-05.der-hockstein", new_title="Der Malerweg"), "gibt es in"),
    (dict(target="W-05.der-hockstein", overview_kinds=["pension"]), "ganzen Abschnitt"),
    (dict(target="W-05.der-hockstein"), "Nichts zu ändern"),
])
def test_unterabschnitt_abgelehnt_mit_grund(repo, args, grund):
    s = schreiber(repo)
    vorher = auf_main("beispielreise", WISSEN)
    with pytest.raises(sb.Ablehnung, match=grund):
        aufruf(s, "knowledge_update", reason="Test", **args)
    assert auf_main("beispielreise", WISSEN) == vorher


def test_lesetext_nennt_den_weg_zum_unterabschnitt(repo):
    with pytest.raises(sb.Ablehnung, match="ist ein Unterabschnitt") as e:
        aufruf(schreiber(repo), "narrative_write", target="O-01.abend-an-der-elbe", text="x", source="y")
    assert "zu lang" not in str(e.value)


# ---------- Herkunft je Merkmal ----------

def test_source_checked_und_note_je_merkmal(repo):
    s = schreiber(repo)
    aufruf(s, "item_update", target="U-02", source="A", checked="2026-11-01", attributes={
        "preis": {"wert": "95 €", "source": "B", "checked": "2026-11-03", "note": "mit Kurtaxe"}, "fruehstueck": "inklusive",
        "abendessen": [{"value": "im Haus", "source": "C", "valid_for": "2027-05-07"}]})
    m = routen_auf_main()[0]["unterkuenfte"]["U-02"]["merkmale"]
    assert m["preis"] == {"wert": "95 €", "quelle": "B", "geprueft": datetime.date(2026, 11, 3), "notiz": "mit Kurtaxe"}
    assert m["fruehstueck"]["quelle"] == "A"
    neu = next(e for e in m["abendessen"] if e.get("gilt"))
    assert (neu["wert"], neu["quelle"], neu["gilt"]) == ("im Haus", "C", datetime.date(2027, 5, 7))


def test_eigene_herkunft_an_festen_merkmalen(repo):
    s = schreiber(repo)
    aufruf(s, "item_update", target="E-20", source="A", attributes={
        "departure": {"value": "09:12", "source": "B", "checked": "2026-11-03", "note": "neuer Fahrplan"}, "arrival": "09:40",
        "figures": {"driving_time": {"value": "0:28", "source": "D"}}})
    e = routen_auf_main()[0]["strecken"]["E-20"]
    ab, an = e["merkmale"]["abfahrt"], e["merkmale"]["ankunft"]
    assert (ab["wert"], ab["quelle"], ab["geprueft"], ab["notiz"]) == ("09:12", "B", datetime.date(2026, 11, 3), "neuer Fahrplan")
    assert (an["wert"], an["quelle"]) == ("09:40", "A") and e["kennzahlen"]["fahrzeit"] == {"wert": "0:28", "quelle": "D"}
    # gleiche Uhrzeit, andere Herkunft: wird übernommen statt übergangen
    a = aufruf(s, "item_update", target="E-20", attributes={"departure": {"value": "09:12", "source": "E"}})
    assert "E" in a["text"] and routen_auf_main()[0]["strecken"]["E-20"]["merkmale"]["abfahrt"]["quelle"] == "E"
    a = aufruf(s, "item_update", target="U-02", source="A", attributes={"address": {"value": "Am Markt 3", "source": "B"}, "coordinates": [50.97, 14.1]})
    m = routen_auf_main()[0]["unterkuenfte"]["U-02"]["merkmale"]
    assert (m["adresse"]["quelle"], m["koordinaten"]["quelle"]) == ("B", "A") and "fehlen noch Koordinaten" not in a["text"]


def test_gleicher_wert_behaelt_was_nicht_genannt_ist(repo):
    s = schreiber(repo)
    ab = lambda: routen_auf_main()[0]["strecken"]["E-20"]["merkmale"]["abfahrt"]
    aufruf(s, "item_update", target="E-20", source="B", checked="2026-11-03", attributes={"departure": "09:12"})
    assert (ab()["quelle"], ab()["geprueft"]) == ("B", datetime.date(2026, 11, 3))   # oben gilt auch für feste Merkmale
    aufruf(s, "item_update", target="E-20", attributes={"departure": {"value": "09:12", "note": "N"}})
    assert (ab()["quelle"], ab()["geprueft"], ab()["notiz"]) == ("B", datetime.date(2026, 11, 3), "N")
    aufruf(s, "item_update", target="E-20", attributes={"departure": {"value": "09:12", "checked": "2026-11-05"}})
    assert (ab()["quelle"], ab()["geprueft"], ab()["notiz"]) == ("B", datetime.date(2026, 11, 5), "N")
    aufruf(s, "item_update", target="E-20", source="C", attributes={"departure": "09:12", "arrival": "09:50"})   # nur neu belegt
    assert ab()["quelle"] == "C" and "geprueft" not in ab()


def test_zeitraum_mit_eigener_herkunft_und_beim_anlegen(repo):
    s = schreiber(repo)
    aufruf(s, "item_create", what="aufenthalt", title="Führung (Test)", kind="besichtigung", source="A", attributes={
        "place": "O-03", "time_span": {"value": {"start_time": "10:00", "end_time": "11:00"}, "source": "B", "checked": "2026-11-03", "note": "Treff am Tor"}})
    aid, d = next((k, x) for k, x in routen_auf_main()[0]["aufenthalte"].items() if x["name"] == "Führung (Test)")
    z = d["merkmale"]["zeitraum"]
    assert (z["quelle"], z["geprueft"], z["notiz"]) == ("B", datetime.date(2026, 11, 3), "Treff am Tor")
    aufruf(s, "item_update", target=aid, source="A", attributes={"time_span": {"value": "10:30-11:30", "source": "C"}})
    z = routen_auf_main()[0]["aufenthalte"][aid]["merkmale"]["zeitraum"]
    assert z["wert"] == {"beginn": "10:30", "ende": "11:30"} and z["quelle"] == "C"


@pytest.mark.parametrize("ziel, merkmale", [
    ("U-02", {"preis": {"value": "95 €", "herkunft": "B"}}),
    ("U-02", {"preis": [{"value": "95 €", "origin": "B"}]}),
    ("U-02", {"preis": {"value": "95 €", "target": "U-03"}}),
    ("U-02", {"address": {"value": "Am Markt 3", "origin": "B"}}),
    ("U-02", {"address": {"text": "Am Markt 3"}}),
    ("E-20", {"departure": {"value": "09:12", "valid_for": "2027-05-07"}}),
])
def test_unbekannter_schluessel_wird_abgelehnt(repo, ziel, merkmale):
    s = schreiber(repo)
    vorher = routen_auf_main()[1]
    with pytest.raises(sb.Ablehnung, match="unbekannter Schlüssel"):
        aufruf(s, "item_update", target=ziel, source="A", checked="2026-11-03", attributes=merkmale)
    assert routen_auf_main()[1] == vorher


def test_beschreibung_nennt_die_englischen_schluessel():
    for sprache in ("de", "en"):
        liste = kn.schnittstelle.aussen(kn.lokalisiert([kn.DING_AENDERN], sprache))
        assert "{value, source, checked, valid_for, note}" in json.dumps(liste, ensure_ascii=False)
