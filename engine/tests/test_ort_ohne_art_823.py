"""#823: Ein Ort ohne Art nimmt coordinates wie koordinaten an, und was er nicht kennt, wird abgelehnt und genannt statt übergangen.
Die Aufrufe gehen wie vom AI-Client durch den Eingabeschritt des Konnektors."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import konnektor as kn  # noqa: E402
import schreiben as sb  # noqa: E402
from test_schreiben import KARL, repo, routen_auf_main, schreiber  # noqa: E402,F401


def anlegen(s, **args):
    name, intern = kn.aufruf_intern([kn.DING_ANLEGEN], "item_create", {"what": "place", "title": "Rathen", "source": "V (Test)", **args})
    s.vorbereiten()
    return s.schreiben("beispielreise", name, {**KARL, "args": intern})


def orte():
    return routen_auf_main()[0]["orte"]


@pytest.mark.parametrize("name", ["coordinates", "koordinaten", "Coordinates"])
@pytest.mark.parametrize("wert", [[50.95, 14.08], {"value": [50.95, 14.08], "source": "Karte (Test)", "checked": "2026-11-01"}])
def test_koordinaten_kommen_an(repo, name, wert):
    a = anlegen(schreiber(repo), attributes={name: wert})
    assert a["ok"] and "50.95" in a["text"]
    k = orte()["O-09"]["merkmale"]["koordinaten"]
    assert list(k["wert"]) == [50.95, 14.08] and k["quelle"] == ("Karte (Test)" if isinstance(wert, dict) else "V (Test)")


@pytest.mark.parametrize("attribute, genannt", [
    ({"quatsch": "1"}, ["quatsch"]),
    ({"coordinates": [50.95, 14.08], "quatsch": "1", "preis": "9 €"}, ["quatsch", "preis"]),   # auch neben Gültigem, alle auf einmal
    ({"address": "Markt 1"}, ["address"]),
])
def test_unbekanntes_wird_abgelehnt_und_genannt(repo, attribute, genannt):
    s = schreiber(repo)
    vorher = orte()
    with pytest.raises(sb.Ablehnung) as e:
        anlegen(s, attributes=attribute)
    assert all(f"„{k}“" in str(e.value) for k in genannt) and "ort_am_weg" in str(e.value), e.value   # der Weg: eine Art der Reise
    assert orte() == vorher


def test_merkmale_als_text_werden_abgelehnt(repo):
    with pytest.raises(sb.Ablehnung):
        anlegen(schreiber(repo), attributes="coordinates 50.95, 14.08")


@pytest.mark.parametrize("args", [{}, {"attributes": {}}, {"attributes": {"outside": True}}])
def test_ort_ohne_merkmale_bleibt_moeglich(repo, args):
    assert anlegen(schreiber(repo), **args)["ok"]
    assert orte()["O-09"]["name"] == "Rathen" and "merkmale" not in orte()["O-09"]
