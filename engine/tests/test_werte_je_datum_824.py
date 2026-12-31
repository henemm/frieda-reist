"""#824: show, attributes und variants nennen auch die Werte, die nur für einzelne Tage gelten, mit Datum und Herkunft."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bauen  # noqa: E402
import konnektor as kn  # noqa: E402
import texte  # noqa: E402

BEISPIEL = Path(__file__).resolve().parents[2] / "beispiel" / "reisen" / "beispielreise"
KRITERIEN = [{"id": "preis", "name": "Preis pro Nacht"}]


def eintrag(wert, **mehr):
    return {"wert": wert, "quelle": None, "notiz": None, "geprueft": None, "ungeprueft": False, **mehr}


@pytest.fixture(scope="module", autouse=True)
def deutsch():
    """Sprache der Person wie im Dienst je Aufruf; danach zurück."""
    texte.aufruf_sprache("de")
    yield
    texte.aufruf_sprache(texte.VORGABE_REISE)


@pytest.fixture(scope="module")
def buch(deutsch, tmp_path_factory):
    return kn.Handbuch(bauen.bauen(BEISPIEL, tmp_path_factory.mktemp("web")))


def test_show_und_merkmale_nennen_den_abweichenden_wert(buch):
    """Beispielreise: U-01 kostet 120 €, am Samstag 15.5.2027 aber 140 €."""
    erwartet = "  - am 15.5.2027: 140 € (Beispielwert, erfunden: Samstag teurer; "
    for text in (buch.eintraege["U-01"][1], buch.merkmale("U-01", None)[0]):
        zeilen = text.splitlines()
        i = next(i for i, z in enumerate(zeilen) if z.startswith("- Preis pro Nacht: 120 €"))
        assert zeilen[i + 1].startswith(erwartet) and "Quelle: erfunden (Beispiel)" in zeilen[i + 1], text


def test_suche_findet_den_abweichenden_wert(buch):
    assert "U-01" in buch.suche("140 €")


def test_mehrere_tage_und_herkunft_je_eintrag(buch):
    werte = {"preis": eintrag("102 €", quelle="Webseite", geprueft="2026-12-01", je_datum=[
        eintrag("120 €", gilt=["2027-02-26", "2027-02-27"], quelle="Telefon", geprueft="2026-12-30"),
        eintrag("90 €", gilt=["2027-03-01"], ungeprueft=True)])}
    assert buch.merkmal_zeilen(KRITERIEN, werte) == [
        "- Preis pro Nacht: 102 € (geprüft 1.12.2026; Quelle: Webseite)",
        "  - am 26.2.2027, 27.2.2027: 120 € (geprüft 30.12.2026; Quelle: Telefon)",
        "  - am 1.3.2027: 90 € (ungeprüft, vor Gebrauch nachschlagen)"]


def test_ohne_grundwert_gilt_keiner_als_allgemein(buch):
    """Gibt es nur Werte je Datum, darf der erste nicht wie der Preis aller Nächte aussehen."""
    e = eintrag("100 €", gilt=["2027-03-01"], quelle="Telefon")
    assert buch.merkmal_zeilen(KRITERIEN, {"preis": {**e, "je_datum": [e]}}) == [
        "- Preis pro Nacht: nur für einzelne Tage eingetragen", "  - am 1.3.2027: 100 € (Quelle: Telefon)"]


def test_ohne_werte_je_datum_bleibt_die_zeile(buch):
    assert buch.merkmal_zeilen(KRITERIEN, {"preis": eintrag("85 €", quelle="Telefon")}) == ["- Preis pro Nacht: 85 € (Quelle: Telefon)"]


def test_ort_nennt_werte_je_datum(tmp_path):
    """Merkmale eines Orts stehen in show in einer Zeile; auch dort fehlt kein Wert je Datum."""
    d = bauen.bauen(BEISPIEL, tmp_path)
    nur = eintrag("geschlossen", gilt=["2027-05-16"])
    d["route"]["orte"]["O-03"]["merkmale"] = {
        "eintritt": eintrag("8 €", je_datum=[eintrag("12 €", gilt=["2027-05-15"], quelle="Telefon (Test)")]),
        "oeffnung": {**nur, "je_datum": [nur]}}
    assert ("eintritt: 8 € [am 15.5.2027: 12 € (Quelle: Telefon (Test))]; oeffnung: nur für einzelne Tage eingetragen "
            "[am 16.5.2027: geschlossen]") in kn.Handbuch(d).eintraege["O-03"][1]


def test_varianten_nennen_werte_je_datum_auf_englisch(buch):
    """variants geht denselben Weg; die Sprache ist die der Person."""
    w = next(w for w in buch.r["wahlstellen"] if any(o.get("merkmale") for o in w["optionen"]) and w.get("kriterien"))
    o = next(o for o in w["optionen"] if o.get("merkmale"))
    k = next(k["id"] for k in w["kriterien"] if k["id"] in o["merkmale"])
    alt = o["merkmale"][k]
    texte.aufruf_sprache("en")
    try:
        o["merkmale"][k] = {**alt, "je_datum": [eintrag("99 €", gilt=["2027-05-15"], quelle="Test")]}
        assert "\n    - on 15/5/2027: 99 € (Source: Test)" in buch.varianten()
    finally:
        o["merkmale"][k] = alt
        texte.aufruf_sprache("de")
