"""#820: Eine Angabe, die ein Werkzeug nicht kennt, wird abgelehnt statt übergangen, und item_update nimmt die Gestalt von value_set
(attribute, value) auch englisch. Vorher blieb bei item_update nur source übrig und änderte die Herkunft der ganzen Unterkunft."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import konnektor as kn  # noqa: E402
import schreiben as sb  # noqa: E402
from test_konnektor import seiten  # noqa: E402,F401
from test_schreiben import KARL, repo, routen_auf_main, schreiber  # noqa: E402,F401

WERKZEUGE = [kn.DING_AENDERN, kn.DING_ANLEGEN, kn.WAHLSTELLE_ANLEGEN, kn.OPTION_AENDERN]


def aufruf(s, werkzeug, **args):
    name, intern = kn.aufruf_intern(WERKZEUGE, werkzeug, args)
    s.vorbereiten()
    return s.schreiben("beispielreise", "ding_aendern" if name in kn.ALIAS_ZU_DING_AENDERN else name, {**KARL, "args": intern})


def unterkunft(repo):
    return routen_auf_main()[0]["unterkuenfte"]["U-02"]


# ---------- Schreibweg: item_update in der Gestalt von value_set ----------

@pytest.mark.parametrize("werkzeug", ["item_update", "value_set"])
@pytest.mark.parametrize("namen", [("target", "attribute", "value", "source", "checked", "note"),
                                   ("ziel", "merkmal", "wert", "quelle", "geprueft", "notiz")])
def test_wert_kommt_an_und_die_herkunft_der_unterkunft_bleibt(repo, werkzeug, namen):
    s = schreiber(repo)
    vorher = unterkunft(repo)["quelle"]
    a = aufruf(s, werkzeug, **dict(zip(namen, ("U-02", "preis", "11 €", "V (Test)", "2026-11-01", "Notiz (Test)"))))
    assert a["ok"], a
    u = unterkunft(repo)
    assert u["quelle"] == vorher
    preis = u["merkmale"]["preis"]
    assert (preis["wert"], preis["quelle"], str(preis["geprueft"]), preis["notiz"]) == ("11 €", "V (Test)", "2026-11-01", "Notiz (Test)")


@pytest.mark.parametrize("args", [
    {"attribute": "preis"},                                   # Wert vergessen
    {"value": "11 €"},                                        # Merkmal vergessen
    {"attribute": "preis", "value": None},
    {"note": "nur eine Notiz"},
    {"departure": "10:00"},                                   # Abfahrt gibt es nur an einer Strecke
    {"attribute": "preis", "value": "11 €", "title": "Neu"},  # zwei Gestalten in einem Aufruf
    {"attribute": "preis", "value": "11 €", "attributes": {"preis": "12 €"}},
    {"gpx_text": "<gpx/>"},                                   # Track gibt es nur an einer Strecke
])
def test_was_nicht_zusammenpasst_wird_abgelehnt_und_aendert_nichts(repo, args):
    s = schreiber(repo)
    vorher = routen_auf_main()
    with pytest.raises(sb.Ablehnung) as e:
        aufruf(s, "item_update", target="U-02", source="V (Test)", checked="2026-11-01", **args)
    assert "U-02" in str(e.value)
    assert all(f"„{k}“" in str(e.value) for k in args if k in ("note", "departure", "title", "gpx_text", "attributes"))
    assert routen_auf_main() == vorher


@pytest.mark.parametrize("leer", [{}, ""])
def test_leere_merkmale_aendern_nicht_die_herkunft_des_dings(repo, leer):
    s = schreiber(repo)
    vorher = routen_auf_main()
    with pytest.raises(sb.Ablehnung, match="U-02"):
        aufruf(s, "item_update", target="U-02", source="V (Test)", checked="2026-11-01", attributes=leer)
    assert routen_auf_main() == vorher
    assert aufruf(s, "item_update", target="U-02", title="Neu (Test)", attributes=leer)["ok"]   # neben einer Änderung stören sie nicht


@pytest.mark.parametrize("leer", [{}, ""])
def test_leere_merkmale_stoeren_neben_wert_und_track_nicht(repo, leer):
    s = schreiber(repo)
    vorher = unterkunft(repo)["quelle"]
    a = aufruf(s, "item_update", target="U-02", attribute="preis", value="11 €", source="V (Test)", checked="2026-11-01", attributes=leer)
    assert a["ok"], a
    assert unterkunft(repo)["merkmale"]["preis"]["wert"] == "11 €" and unterkunft(repo)["quelle"] == vorher
    gpx = '<gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg><trkpt lat="50" lon="14"/><trkpt lat="50.1" lon="14.1"/></trkseg></trk></gpx>'
    a = aufruf(s, "item_update", target="E-01", gpx_text=gpx, source="V (Test)", attributes=leer)
    assert a["ok"], a


@pytest.mark.parametrize("werkzeug", ["item_update", "value_set"])
@pytest.mark.parametrize("eintrag", [{"value": "11 €", "valid_for": "2027-02-26", "source": "V (Test)", "checked": "2026-11-01"},
                                     {"wert": "11 €", "gilt": "2027-02-26", "quelle": "V (Test)", "geprueft": "2026-11-01"}])
def test_werte_je_datum_kommen_auch_englisch_an(repo, werkzeug, eintrag):
    """values steht bei item_update nicht im Schema; die Schlüssel der Einträge gelten trotzdem englisch wie bei value_set."""
    s = schreiber(repo)
    a = aufruf(s, werkzeug, target="U-02", attribute="preis", values=[eintrag])
    assert a["ok"], a
    neu = [w for w in unterkunft(repo)["merkmale"]["preis"] if str(w.get("gilt")) == "2027-02-26"]
    assert [(w["wert"], w["quelle"], str(w["geprueft"])) for w in neu] == [("11 €", "V (Test)", "2026-11-01")]


@pytest.mark.parametrize("angabe", [{"value": None, "wert": "11 €", "source": None, "quelle": "V (Test)"},
                                    {"wert": "11 €", "value": None, "quelle": "V (Test)", "source": None}])
def test_englischer_schluessel_ohne_wert_verdraengt_den_deutschen_in_der_angabe_nicht(repo, angabe):
    """Eine Ebene tiefer als die Parameter: vorher entfernte value: null den Preis, obwohl wert daneben stand."""
    s = schreiber(repo)
    a = aufruf(s, "item_update", target="U-02", attributes={"preis": {**angabe, "geprueft": "2026-11-01"}})
    assert a["ok"], a
    preis = unterkunft(repo)["merkmale"]["preis"]
    assert (preis["wert"], preis["quelle"]) == ("11 €", "V (Test)")


def test_herkunft_allein_bleibt_moeglich(repo):
    s = schreiber(repo)
    assert aufruf(s, "item_update", target="U-02", source="Anruf (Test)", reason="genauer")["ok"]
    assert unterkunft(repo)["quelle"] == "Anruf (Test)"


# ---------- Rand des Konnektors: unbekannte Angaben ----------

@pytest.fixture
def zugang(seiten, monkeypatch):
    monkeypatch.setenv("KN_SEITEN", str(seiten))
    monkeypatch.setenv("KN_SCHREIBDIENST", "http://127.0.0.1:9")
    gesendet = []
    monkeypatch.setattr(kn, "schreib_anfrage", lambda reise, werkzeug, anfrage: gesendet.append((werkzeug, anfrage["args"])) or ({"text": "ok"}, None))
    return {"reise": "beispielreise", "person": "karl", "sprache": "en"}, gesendet


def rufe(zugang, werkzeug, /, **args):
    r = kn.antwort_fuer(zugang, {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": werkzeug, "arguments": args}})["result"]
    return r["content"][0]["text"], r["isError"]


@pytest.mark.parametrize("werkzeug,args,fremd,moeglich", [
    ("item_update", {"target": "U-02", "source": "V", "atribute": "preis", "value": "11 €"}, "atribute", "attributes"),
    ("item_update", {"target": "U-02", "source": "V", "name": "Neu"}, "name", "title"),
    ("item_create", {"what": "ort", "title": "X", "source": "V", "attribute": "preis"}, "attribute", "attributes"),
    ("value_set", {"target": "U-02", "attribute": "preis", "value": "1 €", "source": "V", "title": "Neu"}, "title", "attribute"),
    ("search", {"query": "Burg", "limit": 3}, "limit", "query"),
])
def test_unbekannte_angabe_wird_genannt_und_nichts_gesendet(zugang, werkzeug, args, fremd, moeglich):
    z, gesendet = zugang
    text, fehler = rufe(z, werkzeug, **args)
    assert fehler and not gesendet
    assert werkzeug in text and f"“{fremd}”" in text and moeglich in text.split("“" + fremd + "”")[1]


def test_unbekannte_angabe_ohne_wert_stoert_nicht(zugang):
    z, gesendet = zugang
    assert not rufe(z, "item_update", target="U-02", source="V", limit=None)[1]
    assert len(gesendet) == 1


@pytest.mark.parametrize("werkzeug,args", [
    ("item_create", {"what": "ort", "title": "X", "source": "V", "name": "Karl"}),
    ("value_set", {"target": "U-02", "attribute": "preis", "value": "1 €", "source": "V", "first_name": "Karl"}),
])
def test_name_der_sprechenden_person_stoert_nicht(zugang, werkzeug, args):
    """Alte Clients schicken ihn noch mit (#426); er wird weggelassen, wo er nicht den Titel des Dings meinen kann."""
    z, gesendet = zugang
    text, fehler = rufe(z, werkzeug, **args)
    assert not fehler, text
    assert not {"name", "vorname"} & set(gesendet[0][1])


@pytest.mark.parametrize("werkzeug,args", [("item_update", {"target": "U-02", "source": "V"}), ("task_update", {"id": "AG-01", "status": "erledigt"}),
                                           ("kind_define", {"kind": "huette"})])
def test_name_statt_titel_geht_nicht_still_verloren(zugang, werkzeug, args):
    z, gesendet = zugang
    text, fehler = rufe(z, werkzeug, **args, name="Neuer Name")
    assert fehler and "“name”" in text and not gesendet


@pytest.mark.parametrize("args", [{"parent": "O-01", "arrival": "10:00"}, {"arrival": "10:00", "parent": "O-01"}])
@pytest.mark.parametrize("werkzeug,rest", [("item_update", {"target": "E-01"}), ("item_create", {"what": "strecke", "title": "X"})])
def test_elternbezug_und_ankunft_zusammen_verlieren_nichts_still(zugang, werkzeug, rest, args):
    """Beide heißen intern an; die Ankunft gehört neben parent in attributes."""
    z, gesendet = zugang
    text, fehler = rufe(z, werkzeug, **rest, source="V", **args)
    assert fehler and "“arrival”" in text and "attributes" in text and not gesendet


@pytest.mark.parametrize("args,an", [({"arrival": "10:00"}, "10:00"), ({"arrival": "10:00", "parent": None}, "10:00"), ({"parent": "O-01", "arrival": None}, "O-01")])
def test_elternbezug_oder_ankunft_allein_kommt_an(zugang, args, an):
    z, gesendet = zugang
    text, fehler = rufe(z, "item_update", target="E-01", source="V", **args)
    assert not fehler, text
    assert gesendet[0][1]["an"] == an


@pytest.mark.parametrize("args", [{"an": "O-01", "arrival": "10:00"}, {"arrival": "10:00", "an": "O-01"}, {"an": "10:00", "parent": "O-01"}])
@pytest.mark.parametrize("werkzeug,rest", [("item_update", {"target": "E-01"}), ("item_create", {"what": "strecke", "title": "X"})])
def test_deutsches_an_neben_englischem_namen_verliert_nichts_still(zugang, werkzeug, rest, args):
    z, gesendet = zugang
    text, fehler = rufe(z, werkzeug, **rest, source="V", **args)
    assert fehler and not gesendet, gesendet


@pytest.mark.parametrize("args,intern", [
    ({"attributes": None, "merkmale": {"preis": "1"}}, {"merkmale": {"preis": "1"}}),
    ({"title": None, "titel": "Neu"}, {"titel": "Neu"}),
    ({"titel": "Neu", "title": None}, {"titel": "Neu"}),
    ({"attribute": None, "merkmal": "preis", "value": "1"}, {"merkmal": "preis", "wert": "1"}),
    ({"title": "Neu", "titel": None}, {"titel": "Neu"}),
])
def test_englischer_name_ohne_wert_verdraengt_den_deutschen_nicht(zugang, args, intern):
    z, gesendet = zugang
    text, fehler = rufe(z, "item_update", target="U-02", source="V", **args)
    assert not fehler, text
    assert {k: gesendet[0][1].get(k) for k in intern} == intern


def test_reise_bleibt_neben_trip_ohne_wert():
    name, intern = kn.aufruf_intern(WERKZEUGE, "value_set", {"trip": None, "reise": "beispielreise", "target": "U-02"})
    assert intern["reise"] == "beispielreise"


def test_aufgabe_anlegen_nimmt_den_status_weiter(zugang, monkeypatch):
    gesendet = []
    monkeypatch.setattr(kn, "dienst_anfrage", lambda m, pfad, roh: gesendet.append(roh) or (None, "Ende (Test)"))
    rufe(zugang[0], "task_create", title="Nachgetragen (Test)", status="erledigt")
    assert gesendet[0]["status"] == "erledigt"


@pytest.mark.parametrize("name", ["trip", "reise"])
def test_die_reise_im_aufruf_erreicht_den_schreibweg_nicht(zugang, name):
    """Der interne Zugang kennt seine Reise; als Angabe weitergereicht lehnte der Schreibweg sie ab."""
    z, gesendet = zugang
    text, fehler = rufe(z, "item_update", **{name: "beispielreise"}, target="U-02", source="V", attribute="preis", value="1 €")
    assert not fehler, text
    assert "reise" not in gesendet[0][1]


def test_beleg_an_der_buchung_nennt_weiter_den_richtigen_weg(zugang):
    z, gesendet = zugang
    text, fehler = rufe(z, "booking_update", target="B-01", receipt_text="Beleg (Test)")
    assert fehler and "receipt_add" in text and not gesendet


def test_lange_namen_und_viele_werden_gekuerzt(zugang):
    text, fehler = rufe(zugang[0], "search", query="Burg", **{f"x{i}" + "y" * 500: 1 for i in range(50)})
    assert fehler and len(text) < 1000


@pytest.mark.parametrize("werkzeug,args,intern", [
    ("item_update", {"attribute": "preis", "value": "1 €", "valid_for": "2027-02-26", "note": "n"}, {"merkmal", "wert", "gilt", "notiz"}),
    ("item_update", {"attribute": "preis", "values": [{"value": "1 €"}]}, {"merkmal", "werte"}),
    ("item_update", {"figures": {"ascent": 1}, "sections": [], "new_name": "N"}, {"kennzahlen", "abschnitte", "neuer_name"}),
    ("item_update", {"address": "A", "coordinates": "50, 14", "departure": "10:00"}, {"adresse", "koordinaten", "ab"}),
    ("track_attach", {"gpx_text": "<gpx/>", "checked": "2026-11-01", "note": "n"}, {"gpx", "geprueft", "notiz"}),
    ("choice_create", {"title": "T", "until": "Mai", "options": [{"title": "A"}]}, {"titel", "bis", "optionen"}),
    ("option_update", {"target": "V-01.a", "legs": ["E-01"]}, {"ziel", "strecken"}),
])
def test_fruehere_angaben_gelten_weiter_englisch_und_deutsch(zugang, werkzeug, args, intern):
    z, gesendet = zugang
    assert not rufe(z, werkzeug, **args)[1]
    assert intern <= set(gesendet[0][1])
    text, fehler = rufe(z, werkzeug, **gesendet[0][1])   # dieselben Angaben mit internen Namen
    assert not fehler, text
    assert gesendet[1] == gesendet[0]


def test_konto_zugang_lehnt_ab_und_kennt_trip_bei_aliasen(zugang, monkeypatch):
    konto = {"id": "K-1", "name": "Karl", "email": "karl@example.invalid", "sprache": "en", "gesperrt": 0}
    zwei = [("beispielreise", "karl", kn.daten("beispielreise")), ("andere", "karl", kn.daten("beispielreise"))]
    monkeypatch.setattr(kn, "reisen_des_kontos", lambda k: zwei)
    monkeypatch.setattr(kn.konten, "konto", lambda i: konto)
    monkeypatch.setattr(kn.konten, "recht", lambda k, r: True)
    monkeypatch.setattr(kn.konten, "schreibgrenze", lambda k: None)
    monkeypatch.setattr(kn.konten, "schreiben_vormerken", lambda k: None)
    monkeypatch.setattr(kn.konten, "reise_vorgemerkt", lambda r: False)
    z = {"konto_id": "K-1", "sprache": "en"}
    _, gesendet = zugang
    text, fehler = rufe(z, "value_set", trip="beispielreise", target="U-02", attribute="preis", value="1 €", source="V")
    assert not fehler, text
    assert gesendet[0][1]["merkmal"] == "preis" and "trip" not in gesendet[0][1]
    text, fehler = rufe(z, "item_update", trip="beispielreise", target="U-02", source="V", atribute="preis")
    assert fehler and "“atribute”" in text and len(gesendet) == 1
