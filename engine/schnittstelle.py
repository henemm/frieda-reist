"""Namen der Schnittstelle des Konnektors (ADR-0006, Punkt 4): Werkzeug- und Parameternamen heißen für den AI-Client englisch
(tools/list), die deutschen Namen gelten als Aliase weiter. Die Übersetzung geschieht nur am Rand des Konnektors: Schreibweg,
Rückmeldedienst, Dateien und Tests darunter kennen nur die internen (deutschen) Namen.

  NAMEN                    englischer Werkzeugname -> interner Name
  PARAMETER                interner Parametername -> englischer Name (für alle Werkzeuge)
  PARAMETER_JE_WERKZEUG    Ausnahmen, wo dasselbe Wort etwas anderes meint
  ENUM_ALIAS               englischer Wert -> Datenwert (nur Eingabe; Datenwerte bleiben deutsch)
"""
import copy
import re

import texte

NAMEN = {
    "overview": "ueberblick",
    "show": "zeige",
    "page_view": "seite_ansehen",
    "search": "suche",
    "open_questions": "offene_fragen",
    "variants": "varianten",
    "feedback_list": "rueckmeldungen",
    "publish_status": "veroeffentlichung_pruefen",
    "feedback_give": "rueckmeldung_geben",
    "feedback_resolve": "rueckmeldung_erledigen",
    "tasks": "aufgaben",
    "task_create": "aufgabe_anlegen",
    "task_update": "aufgabe_aendern",
    "wishes": "wuensche",
    "wish_update": "wunsch_aendern",
    "wish_propose": "wunsch_vorschlagen",
    "categories": "kategorien",
    "category_define": "kategorie_definieren",
    "attributes": "merkmale",
    "attribute_define": "merkmal_definieren",
    "attribute_merge": "merkmal_zusammenfuehren",
    "kind_define": "art_definieren",
    "kinds_adopt": "arten_uebernehmen",
    "value_set": "wert_eintragen",
    "location_set": "lage_eintragen",
    "item_create": "ding_anlegen",
    "item_update": "ding_aendern",
    "option_create": "option_anlegen",
    "option_update": "option_aendern",
    "choice_create": "wahlstelle_anlegen",
    "choice_update": "wahlstelle_aendern",
    "decide": "entscheiden",
    "plan_create": "plan_anlegen",
    "plan_update": "plan_aendern",
    "day_create": "tag_anlegen",
    "day_update": "tag_aendern",
    "fixed_date_set": "termin_setzen",
    "question_create": "frage_anlegen",
    "question_answer": "frage_beantworten",
    "question_close": "frage_schliessen",
    "knowledge_write": "wissen_schreiben",
    "knowledge_update": "wissen_aendern",
    "narrative_write": "lesetext_schreiben",
    "booking_create": "buchung_anlegen",
    "booking_update": "buchung_aendern",
    "receipt_add": "beleg_anlegen",
    "person_invite": "person_einladen",
    "person_write": "person_schreiben",
    "person_remove": "person_entfernen",
    "people": "personen",
    "trip_update": "reise_aendern",
    "start_end_set": "start_ende_setzen",
    "trip_status_set": "reise_status_setzen",
    "setting_set": "einstellung_setzen",
    "icon_set": "symbol_setzen",
    "my_trips": "meine_reisen",
    "trip_create": "reise_anlegen",
    "trip_create_request": "reisen_anlegen_anfragen",
    "request_decide": "anfrage_entscheiden",
    "calendar": "kalender",
    "map_view_set": "kartenansicht_setzen",
    "track_attach": "track_anhaengen",
    "map_points_fetch": "kartenpunkte_holen",
    "language_set": "sprache_setzen",
    "report_to_frieda": "an_frieda_melden",
    "packing_list": "packliste",
    "gear_create": "gegenstand_anlegen",
    "gear_update": "gegenstand_aendern",
    "gear_pack": "gegenstand_packen",
    "packing_list_adopt": "packliste_uebernehmen",
    "image_add": "bild_hinzufuegen",
    "image_update": "bild_aendern",
    "image_upload_link": "bild_hochladelink",
    "my_profile": "mein_profil",
    "profile_entry_set": "profil_eintrag_setzen",
    "profile_entry_remove": "profil_eintrag_entfernen",
}
INTERN_ZU_ENGLISCH = {i: e for e, i in NAMEN.items()}

PARAMETER = {
    "ab": "available_from", "ab_was": "available_from_what", "abschnitt": "section", "adresse": "address", "alle": "all", "an": "at",
    "antwort": "answer", "art": "kind", "art_bezeichnung": "kind_label", "art_hinweis": "kind_hint", "art_symbol": "kind_symbol",
    "art_umriss": "kind_outline", "arten": "kinds", "auch": "aliases", "aufenthalte": "stays", "ausloeser": "trigger",
    "ausserhalb": "outside", "auswahl": "selection", "bausteine": "blocks", "beginn": "start_time", "begriff": "query",
    "bei": "booked_with", "beleg_base64": "receipt_base64", "beleg_dateiname": "receipt_filename", "beleg_text": "receipt_text",
    "beschreibung": "description", "bezahlt": "paid", "bezeichnung": "label", "bezug": "refs", "bis": "until", "buchbar": "bookable",
    "ausgeblendet": "hidden", "buchung": "booking", "buchungslink": "booking_link", "datei": "file", "dateiname": "filename", "daten_base64": "data_base64",
    "datum": "date", "dinge": "things", "eingeplant": "scheduled", "einheit": "unit", "einzahl": "singular", "ende": "end_time", "ende_datum": "end_date", "ende_ort": "end_place", "entfernen": "remove",
    "erfordert": "requires", "ergebnis": "result", "erlauben": "allow", "erlebt": "experienced", "ersetzt_durch": "replaced_by",
    "farbe": "colour", "favorisiert": "favoured", "folge": "sequence", "frage": "question", "frist": "deadline",
    "frist_was": "deadline_what", "fuer": "for", "gebucht_am": "booked_on", "geprueft": "checked", "gilt": "valid_for",
    "grund": "reason", "grundform": "basic_form", "gruppe": "group", "hilfe": "help", "hinweis": "hint", "kategorie": "category", "kennzahlen": "figures", "abschnitte": "sections",
    "kommentar": "comment", "koordinaten": "coordinates", "kurz": "short", "lesetext": "reading_text", "merkmal": "attribute",
    "merkmale": "attributes", "minus": "cons", "nach": "after", "nach_buchung": "visible_after_booking", "erinnern": "remind", "lang": "long_text", "vorlage": "template", "nacht": "night", "neu": "new", "neuer_name": "new_name",
    "neuer_titel": "new_title", "notiz": "note", "nummer": "number", "nummeriert": "numbered", "oeffentlicher_text": "public_text", "ohne_route": "without_route", "optional": "optional_stays",
    "optionen": "options", "ort": "place", "orte": "places", "personen": "people", "pfad": "path", "plus": "pros", "preis": "price", "preise": "prices", "zahlung": "payment",
    "prioritaet": "priority", "punkte": "points", "quelle": "source", "regeln": "rules", "reist": "travels", "rolle": "role",
    "rubrik": "heading", "schliesst_aus": "excludes", "schluessel": "key", "siehe": "see", "sprache": "language",
    "storno": "cancellation", "storno_bis": "cancellation_until", "strecken": "legs", "strecke": "leg", "tage": "days", "gpx": "gpx_text", "osm": "openstreetmap_tags", "abstand_m": "distance_m", "stufe": "level", "stufen": "levels",
    "start_datum": "start_date", "start_ort": "start_place", "summiert": "summed", "titel": "title", "trotzdem": "anyway", "typ": "type", "unterkuenfte": "accommodations",
    "untertitel": "subtitle", "uebersicht": "overview_kinds", "veraenderlich": "changeable", "von": "from", "von_reise": "from_trip", "vor": "before",
    "vorname": "first_name", "wahl": "choices", "wahlstelle": "choice", "wann": "when", "was": "what", "wert": "value",
    "werte": "values", "wunsch": "wish", "zeit": "time_text", "ziel": "target", "zustaendig": "assignee", "reise": "trip",
    "wer": "packer", "gepackt": "packed",
    "zusammenhang": "context",
    "ganze_ansicht": "whole_view", "ab_teil": "from_part",
    "je_ding": "per_thing", "anreise_ab": "checkin_from", "abreise_bis": "checkout_until", "vor_ort_zahlen": "pay_on_site",
}
# Gleiches Wort, andere Bedeutung: bei Strecken (ding_anlegen, ding_aendern) sind von/nach Start und Ziel, ab/an Abfahrt und Ankunft
# item_create und item_update (ADR-0007, Schritt c) nehmen den Elternbezug an (englisch parent); die früheren Parameter ort, von, nach, ab, an
# (Zeit), beginn, ende, zeit, adresse, koordinaten, buchungslink, frage, ausserhalb stehen nicht mehr im Schema, gelten aber weiter
# (deutsch und englisch, siehe PARAMETER_VERSTECKT) und stehen jetzt in merkmale
PARAMETER_JE_WERKZEUG = {
    "ding_anlegen": {"an": "parent"}, "ding_aendern": {"an": "parent"}, "gegenstand_anlegen": {"an": "parent"}, "gegenstand_aendern": {"an": "parent"},
    "aufgabe_anlegen": {"ab": "earliest"}, "aufgabe_aendern": {"ab": "earliest"},
    "tag_aendern": {"nacht": "night", "wahl": "choices"},
    # Zeitraum einer Buchung (#463): arrival/departure nur hier; bei Strecken (ding_*) heißen sie Abfahrt und Ankunft (PARAMETER_VERSTECKT)
    "buchung_anlegen": {"ab": "available_from", "anreise": "arrival", "abreise": "departure"},
    "buchung_aendern": {"ab": "available_from", "anreise": "arrival", "abreise": "departure"},
    # Profil je Person (#12): nur hier; „bereich“ und „herkunft“ meinen bei anderen Werkzeugen anderes oder fehlen dort
    "profil_eintrag_setzen": {"bereich": "area", "herkunft": "origin", "bestaetigt": "confirmed"},
    # Merkmal bei einem Zeitpunkt (#665): bei heißt hier at, sonst booked_with (Buchungsfeld „Gebucht bei“); an (sonst at) hat hier
    # keine Bedeutung und behält seinen Namen, damit at eindeutig bleibt
    "merkmal_definieren": {"bei": "at", "an": "an"},
    # Bild der Seite (#618): Gerät, auf dem die Seite gezeigt wird
    "seite_ansehen": {"geraet": "device"},
    # Bilder (#455): nur hier; „zu“ und „alt“ meinen bei anderen Werkzeugen nichts
    **{w: {"zu": "belongs_to", "bildunterschrift": "caption", "alt": "alt_text", "titelbild": "title_image", "zurueckziehen": "withdraw",
           "wiederherstellen": "restore"} for w in ("bild_hinzufuegen", "bild_aendern", "bild_hochladelink")},
}
def _werte_aus_dem_katalog():
    """Englischer Wert -> Datenwert aus den Einträgen wert.* und symbol.* des englischen Katalogs (dieselben Wörter, die Antworten zeigen)."""
    aus = {}
    for k, v in texte.sprache(texte.VORGABE).TEXTE.items():
        for bereich in ("wert", "symbol"):
            if k.startswith(bereich + "."):
                aus.setdefault(v, k[len(bereich) + 1:])
    return aus


# Weitere Schreibweisen, die als Eingabe gelten (nur Eingabe; Datenwerte bleiben deutsch). Der Katalog liefert die Hauptform.
# Kennungen der Kennzahlen einer Strecke (routen.KENNZAHLEN, #269): englischer Name als Eingabe, gespeichert wird die Kennung
KENNZAHL_ALIAS = {"walking_time": "gehzeit", "ascent": "aufstieg", "descent": "abstieg", "length": "laenge", "driving_time": "fahrzeit",
                  "travel_time": "fahrzeit"}
ENUM_ALIAS = {**_werte_aus_dem_katalog(), "item": "ding", "organizer": "organisator", "gray": "grau", "canceled": "storniert", "favored": "favorisiert"}
# Datenwert -> englisches Wort, wie tools/list es als Wert anbietet (die Hauptform: die, die der Katalog nennt)
WERT_ENGLISCH = {d: e for e, d in _werte_aus_dem_katalog().items()}
texte.rand_woerter({i: e for i, e in PARAMETER.items() if i != e})

# Bausteine einer Reise (einstellung_setzen, bausteine): die englischen Wörter der Werkzeugbeschreibung gelten als Eingabe, auch die der
# Werkzeugnamen (feedback_list, tasks, wishes); gespeichert werden die deutschen Schlüssel (#287)
BAUSTEIN_ALIAS = {"variants": "varianten", "map": "karte", "feedback": "rueckmeldungen", "feedback_list": "rueckmeldungen", "questions": "fragen",
                  "open_questions": "fragen", "tasks": "aufgaben", "wishes": "wuensche", "watcher": "waechter", "profiles": "profile",
                  "packing_list": "packliste"}


def parameter_zu_englisch(werkzeug):
    """interner Parametername -> englischer Name für dieses Werkzeug"""
    return {**PARAMETER, **PARAMETER_JE_WERKZEUG.get(werkzeug, {})}


# Englische Namen früherer Parameter, die nicht mehr im Schema stehen: als Eingabe weiter angenommen (laufende Gespräche brechen nicht), ebenso
# die internen Namen dahinter. Was weder hier noch im Schema steht, lehnt der Konnektor ab (unbekannte_parameter, #820)
PARAMETER_VERSTECKT = {w: {"from_place": "von", "to_place": "nach", "departure": "ab", "arrival": "an", "place": "ort", "start_time": "beginn",
                           "end_time": "ende", "time_text": "zeit", "address": "adresse", "coordinates": "koordinaten", "booking_link": "buchungslink",
                           "question": "frage", "outside": "ausserhalb", "figures": "kennzahlen", "sections": "abschnitte",
                           "booking": "buchung"} for w in ("ding_anlegen", "ding_aendern")}
# item_update auch in der Gestalt seiner Aliase value_set und track_attach (#820)
PARAMETER_VERSTECKT["ding_aendern"].update({"attribute": "merkmal", "value": "wert", "values": "werte", "valid_for": "gilt", "note": "notiz",
                                            "gpx_text": "gpx", "new_name": "neuer_name"})
PARAMETER_VERSTECKT["track_anhaengen"] = {"checked": "geprueft", "note": "notiz"}
PARAMETER_VERSTECKT["wahlstelle_anlegen"] = {"until": "bis", "area": "bereich"}
PARAMETER_VERSTECKT["merkmale"] = {"area": "bereich"}
PARAMETER_VERSTECKT["aufgabe_anlegen"] = {"status": "status"}   # nicht angeboten, aber gespeichert: eine schon erledigte Aufgabe nachtragen
# Den Beleg nimmt nur buchung_anlegen; hier kommt er durch, weil das Werkzeug selbst ablehnt und den Weg nennt (beleg_anlegen)
PARAMETER_VERSTECKT["buchung_aendern"] = {PARAMETER[k]: k for k in ("beleg_text", "beleg_base64", "beleg_dateiname")}
# Frühere Felder einer Option (#453): accommodations, stays, places, legs (deutsch unterkuenfte, aufenthalte, orte, strecken) stehen nicht
# mehr im Schema, werden aber weiter angenommen; der Eingabeschritt des Konnektors (konnektor.dinge_uebersetzen) macht daraus dinge.
for _w in ("option_anlegen", "option_aendern"):
    PARAMETER_VERSTECKT[_w] = {"accommodations": "unterkuenfte", "stays": "aufenthalte", "places": "orte", "legs": "strecken"}


def parameter_zu_intern(werkzeug):
    return {**PARAMETER_VERSTECKT.get(werkzeug, {}), **{e: i for i, e in parameter_zu_englisch(werkzeug).items()}}


def parameter_name(werkzeug, intern):
    """Englischer Name einer Angabe für Antworten; die früheren zuerst, weil dasselbe Wort dort etwas anderes meint (ab ist bei Strecken departure)."""
    frueher = {i: e for e, i in PARAMETER_VERSTECKT.get(werkzeug, {}).items() if i != "an"}
    return {**parameter_zu_englisch(werkzeug), **frueher}.get(intern, intern)


# ---------- Werkzeugliste nach außen ----------

def _schema_aussen(x, tab):
    if isinstance(x, dict):
        neu = {}
        for k, v in x.items():
            if k == "properties" and isinstance(v, dict):
                neu[k] = {tab.get(p, p): _schema_aussen(s, tab) for p, s in v.items()}
            elif k == "required" and isinstance(v, list):
                neu[k] = [tab.get(p, p) for p in v]
            elif k == "enum" and isinstance(v, list):
                neu[k] = list(dict.fromkeys(WERT_ENGLISCH.get(w, w) if isinstance(w, str) else w for w in v))
            else:
                neu[k] = _schema_aussen(v, tab)
        return neu
    if isinstance(x, list):
        return [_schema_aussen(e, tab) for e in x]
    return x


# Namen, die im Fließtext als Werkzeugnamen stehen: mit Unterstrich unverwechselbar, die übrigen nur als eigenständiges Wort
_TEXT_NAMEN = [i for i in INTERN_ZU_ENGLISCH if "_" in i or i in ("ueberblick", "zeige", "suche", "varianten", "merkmale", "kategorien",
                                                                  "aufgaben", "wuensche", "rueckmeldungen", "packliste")]
_TEXT_MUSTER = re.compile(r"(?<![\w.-])(" + "|".join(sorted(map(re.escape, _TEXT_NAMEN), key=len, reverse=True)) + r")(?![\w-])")


# „entscheiden“ ist auch ein deutsches Verb: als Werkzeugname nur in den Wendungen „mit/nur/with/Only entscheiden“ und „(entscheiden)“
_ENTSCHEIDEN = re.compile(r"(?:(?<=mit )|(?<=nur )|(?<=with )|(?<=Only )|(?<=\())entscheiden(?![\w-])")


_STRENG_NAMEN = [i for i in INTERN_ZU_ENGLISCH if "_" in i or i == "ueberblick"]
_STRENG_MUSTER = re.compile(r"(?<![\w.-])(" + "|".join(sorted(map(re.escape, _STRENG_NAMEN), key=len, reverse=True)) + r")(?![\w-])")


# „grundform gegenstand“ im Text: der Client sieht im Schema nur den englischen Wert (basic_form gear)
_GRUNDFORM_WERT = re.compile(r"\b(?:grundform|basic_form) (aufenthalt|bewegung|folge|ort|gegenstand)\b")


def namen_im_text(text, streng=False):
    """Werkzeugnamen im Text durch die Namen ersetzen, die tools/list zeigt. Eigene Texte (Anleitung, Beschreibungen) ersetzen auch
    die Namen, die zugleich deutsche Wörter sind (suche, zeige …); streng=True (Antworten, die Inhalt der Reise enthalten) nur die
    unverwechselbaren Namen mit Unterstrich und ueberblick."""
    if not isinstance(text, str):
        return text
    text = _GRUNDFORM_WERT.sub(lambda m: "basic_form " + WERT_ENGLISCH.get(m.group(1), m.group(1)), text)
    if streng:
        return _STRENG_MUSTER.sub(lambda m: INTERN_ZU_ENGLISCH[m.group(1)], text)
    return _ENTSCHEIDEN.sub(INTERN_ZU_ENGLISCH["entscheiden"], _TEXT_MUSTER.sub(lambda m: INTERN_ZU_ENGLISCH[m.group(1)], text))


# In Sätzen stehen Parameternamen in Anführungszeichen („quelle“ fehlt, “quelle” is missing); tools/list zeigt sie englisch, also auch die Antworten
_ANGEFUEHRT = re.compile(r"([„“])([a-z][a-z_]*)([“”])")


def parameter_im_text(text):
    """Interne Parameternamen in Anführungszeichen durch die Namen ersetzen, die tools/list zeigt (für Antworten und Ablehnungen)."""
    if not isinstance(text, str):
        return text
    return _ANGEFUEHRT.sub(lambda m: m.group(1) + PARAMETER.get(m.group(2), m.group(2)) + m.group(3), text)


def _text_parameter(text, tab):
    """Eigene Parameter in der Beschreibung eines Werkzeugs: nur eindeutige Wörter (kein von, nach, an, ab, bei, vor, was, art)."""
    eindeutig = [i for i, e in tab.items() if len(i) > 5 and i != e and "_" in i or i in (
        "bezug", "ziel", "quelle", "grund", "erlebt", "punkte", "eingeplant", "kommentar", "hinweis", "geprueft", "zustaendig",
        "buchungslink", "unterkuenfte", "strecken", "folge", "ausloeser", "erfordert", "siehe", "preise", "entfernen", "ergebnis",
        "kurz", "auswahl", "farbe", "frist", "stufe", "stufen", "notiz", "lesetext", "wahlstelle", "aufenthalte", "nacht", "titel")]
    if not eindeutig:
        return text
    muster = re.compile(r"(?<![\w.-])(" + "|".join(sorted(map(re.escape, eindeutig), key=len, reverse=True)) + r")(?![\w-])")
    return muster.sub(lambda m: tab[m.group(1)], text)


def _beschreibungen(x, werkzeug, tab, tiefe=0):
    if isinstance(x, dict):
        return {k: (_text_parameter(namen_im_text(v), tab) if k == "description" and isinstance(v, str) else _beschreibungen(v, werkzeug, tab, tiefe + 1))
                for k, v in x.items()}
    if isinstance(x, list):
        return [_beschreibungen(e, werkzeug, tab, tiefe + 1) for e in x]
    return x


def aussen(werkzeuge):
    """Werkzeugliste für tools/list: englische Namen, englische Property-Namen (mit required), Beschreibungen nennen die
    Namen, die der Client sieht. Die Eingabe bleibt unverändert."""
    aus = []
    for w in werkzeuge:
        intern = w["name"]
        tab = parameter_zu_englisch(intern)
        neu = copy.deepcopy(w)
        neu["inputSchema"] = _schema_aussen(neu["inputSchema"], tab)
        neu["description"] = _text_parameter(namen_im_text(neu.get("description", "")), tab)
        neu["inputSchema"] = _beschreibungen(neu["inputSchema"], intern, tab)
        neu["name"] = INTERN_ZU_ENGLISCH.get(intern, intern)
        aus.append(neu)
    return aus


# ---------- Aufruf von außen ----------

def intern_name(name):
    """Werkzeugname aus dem Aufruf -> interner Name (englisch oder deutsch gleich gültig)."""
    return NAMEN.get(name, name)


# Schlüssel einer Angabe in merkmale ({value, source, checked, valid_for, note} oder values je Datum) -> interner Name (#817). merkmale ist
# im Schema ein freies Objekt; ohne diesen Schritt blieben die englischen Schlüssel stehen und der Schreibweg kannte sie nicht.
ANGABE_INTERN = {PARAMETER[i]: i for i in ("wert", "werte", "quelle", "geprueft", "gilt", "notiz")}


def _angabe_intern(x):
    if isinstance(x, list):
        return [_angabe_intern(e) for e in x]
    if not isinstance(x, dict):
        return x
    neu = {ANGABE_INTERN[k]: v for k, v in x.items() if k in ANGABE_INTERN}   # der englische Name gewinnt bei Doppelung, außer er ist ohne Wert (#820)
    for k, v in x.items():
        if k not in ANGABE_INTERN and neu.get(k) is None:
            neu[k] = v
    if isinstance(neu.get("werte"), list):
        neu["werte"] = _angabe_intern(neu["werte"])
    return neu


def merkmale_intern(merkmale):
    """Angaben je Merkmal auf interne Schlüssel bringen; Kennzahlen (figures) tragen ihre Angaben eine Ebene tiefer, auch in den
    Abschnitten (sections) einer Strecke. Die Namen der Merkmale selbst bleiben, wie sie sind."""
    def kennzahlen(v):
        return {n: _angabe_intern(w) for n, w in v.items()} if isinstance(v, dict) else v
    neu = {}
    for k, v in merkmale.items():
        if str(k).lower() in ("figures", "kennzahlen"):
            neu[k] = kennzahlen(v)
        elif str(k).lower() in ("sections", "abschnitte") and isinstance(v, list):
            neu[k] = [{f: kennzahlen(w) if f in ("figures", "kennzahlen") else w for f, w in a.items()} if isinstance(a, dict) else a for a in v]
        else:
            neu[k] = _angabe_intern(v)
    return neu


def _enum_schema(schema):
    return schema.get("enum") if isinstance(schema, dict) else None


def intern_argumente(werkzeug, args, schema=None):
    """Argumente eines Aufrufs auf interne Namen und Datenwerte bringen: Parameternamen englisch oder deutsch (gemischt erlaubt,
    der englische gewinnt bei Doppelung); Werte von Eigenschaften mit enum über ENUM_ALIAS. Nur Eigenschaften, die das Schema
    kennt, werden angefasst (freie Objekte wie regeln bleiben, wie sie sind); in merkmale nur die Schlüssel der Angaben (#817)."""
    if not isinstance(args, dict):
        return args
    zu_intern = parameter_zu_intern(werkzeug)
    props = ((schema or {}).get("properties")) or {}
    neu, name_von = {}, {}
    versteckt = {"first_name": "vorname", **PARAMETER_VERSTECKT.get(werkzeug, {})}   # Name der sprechenden Person, siehe unbekannte_parameter
    angeboten = parameter_zu_englisch(werkzeug)
    for k, v in sorted(args.items(), key=lambda kv: angeboten.get(zu_intern.get(kv[0])) != kv[0]):   # der angebotene Name vor einem früheren
        if k in zu_intern and k not in props and (zu_intern[k] in props or k in versteckt):   # englischer Name
            if neu.get(zu_intern[k]) is None:
                neu[zu_intern[k]] = v
                name_von[zu_intern[k]] = k
            elif v is not None and v != neu[zu_intern[k]]:   # zwei Namen für dasselbe Feld (parent und arrival): der zweite bleibt stehen und wird abgelehnt, nicht verschluckt (#820)
                neu[k] = v
    for k, v in args.items():
        if k in zu_intern and k not in props and (zu_intern[k] in props or k in versteckt):
            continue
        if neu.get(k) is None:   # ein englischer Name ohne Wert verdrängt den deutschen nicht
            neu[k] = v
        elif list(zu_intern.values()).count(k) > 1 and v is not None and v != neu[k]:   # an neben arrival oder parent: ebenso
            neu[name_von[k]], neu[k] = neu[k], v
    for k, v in list(neu.items()):
        s = props.get(k)
        erlaubt = _enum_schema(s)
        if erlaubt and isinstance(v, str) and v not in erlaubt and v.lower() in ENUM_ALIAS and ENUM_ALIAS[v.lower()] in erlaubt:
            neu[k] = ENUM_ALIAS[v.lower()]
        elif erlaubt and isinstance(v, str) and v not in erlaubt and ENUM_ALIAS.get(v) in erlaubt:
            neu[k] = ENUM_ALIAS[v]
        elif isinstance(s, dict) and isinstance(s.get("items"), dict) and isinstance(v, list):
            neu[k] = [intern_argumente(werkzeug, e, s["items"]) if isinstance(e, dict) else e for e in v]
        elif k == "merkmale" and isinstance(v, dict):
            neu[k] = merkmale_intern(v)
        elif k == "werte" and s is None and isinstance(v, list):   # values bei item_update: nicht im Schema, die Einträge gelten wie bei value_set (#820)
            neu[k] = _angabe_intern(v)
    if werkzeug == "einstellung_setzen" and isinstance(neu.get("bausteine"), list):
        neu["bausteine"] = [BAUSTEIN_ALIAS.get(b.lower(), b) if isinstance(b, str) else b for b in neu["bausteine"]]
    return neu


def unbekannte_parameter(werkzeug, args, schema):
    """Angaben eines Aufrufs (nach intern_argumente), die das Werkzeug nicht kennt (#820): weder im Schema noch in PARAMETER_VERSTECKT. reise gilt überall
    (die Aliase tragen sie nicht im Schema), eine Angabe ohne Wert (None) sagt nichts und stört nicht. name und vorname der sprechenden Person
    schicken alte Clients noch mit (#426); nur wo ein Titel freiwillig ist, meint name eher den des Dings und ginge verloren. -> Namen."""
    if not isinstance(args, dict) or not isinstance(schema, dict):
        return []
    felder = schema.get("properties") or {}
    bekannt = {"reise", "vorname", *felder, *PARAMETER_VERSTECKT.get(werkzeug, {}).values()}
    if not any(k in felder and k not in (schema.get("required") or ()) for k in ("titel", "bezeichnung")):
        bekannt.add("name")
    return [k for k, v in args.items() if k not in bekannt and v is not None]
