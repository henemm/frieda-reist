"""Doppelschutz für neue Eingaben (#776, PWA-17), Seite des Dienstes: Spec docs/specs/fast/fix-776-zeitgrenze.md, AC-5, AC-6,
AC-10. Nach einem Abbruch der Seite kann die Anfrage trotzdem ankommen; darum trägt jede neue Eingabe eine Kennung des Geräts.

Schnittstelle, die diese Tests festlegen:
  Kopfzeile X-Frieda-Kennung an jedem Anlegen (Aufgabe, Rückmeldung, Beleg, Foto, Hochlade-Link), 16 bis 64 Zeichen aus
  A–Z, a–z, 0–9 und „-“. Der Rückmeldedienst reicht sie beim Foto im Kopf X-Frieda-Bild als Feld „kennung“ weiter.
  Wiederholung derselben Person: 200 oder 201 mit dem vorhandenen Eintrag. Gespeichert wird die Kennung am Eintrag.
Nur erfundene Daten (Beispielreisen, Ida und Karl).
"""
import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import konten  # noqa: E402
import rueckmeldungen as rm  # noqa: E402
import test_schreiben_speicher as tss  # noqa: E402
from test_anmeldung import welt  # noqa: E402,F401  (Fixture)
from test_bilder_eigen import (Schreibweg, abruf, klein_foto, link_holen, liste_im_speicher, mit_fotos, weitergeleitet)  # noqa: E402,F401
from test_rueckmeldungen import PDF, anfrage, belege_welt, dienst  # noqa: E402,F401  (Fixtures)
from test_schreiben_speicher import speicher  # noqa: E402,F401  (Fixture)
from test_trennung import zwei  # noqa: E402,F401  (Fixture)

K1, K2 = "11112222-3333-4444-8555-666677778888", "99992222-3333-4444-8555-666677778888"
UNBRAUCHBAR = ["", "mit leerzeichen und / zeichen", "x" * 500, '"><script>']
ALT = "2026-01-02T03:04:05+00:00"   # lange vorbei: der Schutz nach Inhalt (DOPPELT_SEKUNDEN) greift nicht mehr


# ---------- je Eingabeart: anlegen, zählen, altern lassen ----------

def _anfrage(url, body, typ, kennung):
    kopf = {"Content-Type": typ, "X-Frieda-Dienst": konten.dienst_geheimnis()}
    if kennung is not None:
        kopf["X-Frieda-Kennung"] = kennung
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body, method="POST", headers=kopf), timeout=60) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


class Art:
    """Eine Eingabeart: anlegen(kennung, wer) -> (Code, Eintrag), eintraege() -> Liste, altern() setzt alle Einträge zurück."""

    def __init__(self, name, basis, ablage):
        self.name, self.basis, self.o = name, f"{basis}/beispielreise", ablage / "beispielreise"

    def anlegen(self, kennung=None, wer="Karl", text="Fahrplan prüfen"):
        if self.name == "beleg":
            return _anfrage(f"{self.basis}/belege/B-01?name={wer}", PDF, "application/pdf", kennung)
        daten = {"name": wer, "titel": text} if self.name == "aufgabe" else \
            {"name": wer, "art": "Wunsch" if self.name == "wunsch" else "Kommentar",
             "ziel": "wuensche" if self.name == "wunsch" else "T-01", "text": text}
        wo = "aufgaben" if self.name == "aufgabe" else "rueckmeldungen"
        return _anfrage(f"{self.basis}/{wo}", json.dumps(daten).encode(), "application/json", kennung)

    @property
    def datei(self):
        return self.o / {"beleg": "belege.json", "aufgabe": "aufgaben.json"}.get(self.name, "eingang.jsonl")

    def eintraege(self):
        t = self.datei.read_text(encoding="utf-8") if self.datei.exists() else ""
        if self.name == "beleg":
            return json.loads(t)["belege"] if t else []
        if self.name == "aufgabe":
            return json.loads(t)["aufgaben"] if t else []
        return [json.loads(z) for z in t.splitlines()]

    def altern(self):
        feld = "hochgeladen" if self.name == "beleg" else "erstellt"
        if self.name in ("beleg", "aufgabe"):
            d = json.loads(self.datei.read_text(encoding="utf-8"))
            for e in d["belege" if self.name == "beleg" else "aufgaben"]:
                e[feld] = ALT
            self.datei.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        else:
            self.datei.write_text("".join(json.dumps({**e, feld: ALT}, ensure_ascii=False) + "\n" for e in self.eintraege()),
                                  encoding="utf-8")


@pytest.fixture(params=["aufgabe", "rueckmeldung", "wunsch", "beleg"])
def art(request, belege_welt):
    return Art(request.param, *belege_welt)


def parallel(aufrufe):
    """Alle Aufrufe gleichzeitig starten -> Ergebnisse in ihrer Reihenfolge."""
    start, aus = threading.Barrier(len(aufrufe)), [None] * len(aufrufe)

    def lauf(i):
        start.wait()
        aus[i] = aufrufe[i]()
    faeden = [threading.Thread(target=lauf, args=(i,)) for i in range(len(aufrufe))]
    for f in faeden:
        f.start()
    for f in faeden:
        f.join(120)
    return aus


# ---------- AC-5: dieselbe Kennung ergibt denselben Eintrag, auch nach Tagen ----------

def test_wiederholung_auch_nach_tagen_gibt_vorhandenen_eintrag(art):
    code, e1 = art.anlegen(K1)
    assert code == 201, (code, e1)
    assert K1 in art.datei.read_text(encoding="utf-8"), "die Kennung steht nicht dauerhaft am Eintrag"
    art.altern()
    code, e2 = art.anlegen(K1)
    assert code in (200, 201) and e2["id"] == e1["id"], (code, e1, e2)
    assert len(art.eintraege()) == 1, art.eintraege()


def test_wiederholung_nach_weiteren_eintraegen(art):
    """Der Eintrag wird auch gefunden, wenn seitdem andere dazugekommen sind."""
    e1 = art.anlegen(K1)[1]
    art.altern()
    assert art.anlegen(K2, text="Etwas anderes")[0] == 201
    code, e = art.anlegen(K1)
    assert code in (200, 201) and e["id"] == e1["id"], (code, e)
    assert len(art.eintraege()) == 2


def test_gleiche_kennung_einer_anderen_person_ist_ein_neuer_eintrag(art):
    """Zurück kommt nur der vorhandene Eintrag dieser Person, nie der einer anderen."""
    e1 = art.anlegen(K1, wer="Karl")[1]
    code, e2 = art.anlegen(K1, wer="Ida")
    assert code == 201 and e2["id"] != e1["id"], (code, e1, e2)
    assert len(art.eintraege()) == 2


def test_wiederholung_an_der_mengengrenze(art, monkeypatch):
    """Die Drosselung lehnt eine Wiederholung nicht ab: Der Eintrag ist ja schon da."""
    e1 = art.anlegen(K1)[1]
    art.altern()
    monkeypatch.setattr(rm, "gedrosselt", lambda o: True)
    code, e = art.anlegen(K1)
    assert code in (200, 201) and e["id"] == e1["id"], (code, e)


# ---------- Klarstellung: Zurückgezogenes, Entfallenes und Entferntes zählt nicht, Erledigtes schon ----------

@pytest.mark.parametrize("art, pfad, daten, erwartet", [
    ("beleg", "belege", {"name": "Karl", "zurueckziehen": True}, 2),
    ("aufgabe", "aufgaben", {"name": "Karl", "status": "entfaellt"}, 2),
    ("aufgabe", "aufgaben", {"name": "Karl", "status": "erledigt"}, 1)], ids=["beleg-zurueckgezogen", "aufgabe-entfaellt", "aufgabe-erledigt"])
def test_zurueckgezogenes_laesst_sich_neu_anlegen(belege_welt, art, pfad, daten, erwartet):
    a = Art(art, *belege_welt)
    e1 = a.anlegen(K1)[1]
    a.altern()
    code, e = anfrage(f"{a.basis}/{pfad}/{e1['id']}", "PATCH", daten)
    assert code == 200, (code, e)
    code, e2 = a.anlegen(K1)
    assert code in (200, 201) and (e2["id"] == e1["id"]) is (erwartet == 1), (code, e1, e2)
    assert len(a.eintraege()) == erwartet, a.eintraege()
    if erwartet == 2:   # der neue Eintrag zählt wieder
        assert a.anlegen(K1)[1]["id"] == e2["id"] and len(a.eintraege()) == 2


def test_zurueckgezogene_rueckmeldung_laesst_sich_neu_senden(belege_welt):
    """Wächter: Beim Zurückziehen verschwindet die Zeile, also auch ihre Kennung."""
    a = Art("rueckmeldung", *belege_welt)
    e1 = a.anlegen(K1)[1]
    assert anfrage(f"{a.basis}/rueckmeldungen/{e1['id']}", "DELETE")[0] == 200
    code, e2 = a.anlegen(K1)
    assert code == 201 and e2["id"] != e1["id"] and len(a.eintraege()) == 1, (code, e2)


# ---------- AC-6: gleichzeitig ----------

def test_gleichzeitig_mit_derselben_kennung_genau_ein_eintrag(art, monkeypatch):
    monkeypatch.setattr(rm, "DOPPELT_SEKUNDEN", -1)   # ohne den Schutz nach Inhalt: allein die Kennung zählt
    aus = parallel([lambda: art.anlegen(K1)] * 6)
    assert all(c in (200, 201) for c, _ in aus), aus
    assert len({e["id"] for _, e in aus}) == 1, aus
    assert len(art.eintraege()) == 1, art.eintraege()


# ---------- AC-10: ohne oder mit unbrauchbarer Kennung wie bisher ----------

@pytest.mark.parametrize("kennung", [None, *UNBRAUCHBAR])
def test_ohne_oder_mit_unbrauchbarer_kennung_wie_bisher(art, kennung):
    c1, e1 = art.anlegen(kennung)
    art.altern()
    c2, e2 = art.anlegen(kennung)
    assert (c1, c2) == (201, 201) and e1["id"] != e2["id"], (c1, e1, c2, e2)
    assert len(art.eintraege()) == 2
    if kennung:
        assert kennung not in "".join(str(w) for e in art.eintraege() for w in e.values()), "unbrauchbare Kennung gespeichert"


# ---------- Eigene Fotos: Schreibweg (speichert) und Rückmeldedienst (reicht weiter) ----------

def _foto_senden(d, inhalt, kennung=None, person="karl", name="Karl"):
    meta = {"zu": "O-01", "person": person, "name": name, **({} if kennung is None else {"kennung": kennung})}
    req = urllib.request.Request(f"{d.basis}/beispielreise/bild_hochladen", data=inhalt, method="POST",
                                 headers={"Content-Type": "application/octet-stream", "X-Frieda-Bild": json.dumps(meta),
                                          "X-Frieda-Dienst": d.geheim})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


def _eigene(sp):
    return [b for b in liste_im_speicher(sp) if b.get("quelle") == "eigen"]


def test_foto_wiederholt_und_andere_person(speicher):
    """AC-5: Der Schreibweg gibt beim zweiten Mal das vorhandene Foto zurück; die Kennung einer anderen Person zählt nicht."""
    vorher = len(_eigene(speicher))
    inhalt = klein_foto()
    with Schreibweg(speicher.schreiber()) as d:
        c1, a1 = _foto_senden(d, inhalt, K1)
        c2, a2 = _foto_senden(d, inhalt, K1)
        assert (c1, c2) == (200, 200) and a1["ok"] and a2["ok"], (c1, a1, c2, a2)
        assert a1["id"] == a2["id"], (a1, a2)
        assert len(_eigene(speicher)) == vorher + 1
        assert K1 in speicher.rs.datei("beispielreise", "plan/bilder.yaml").decode("utf-8")
        c3, a3 = _foto_senden(d, inhalt, K1, person="ida", name="Ida")
        assert c3 == 200 and a3["id"] != a1["id"], (c3, a3)
        assert len(_eigene(speicher)) == vorher + 2


@pytest.mark.parametrize("weg", ["bild_entfernen", "zurueckgezogen"])
def test_entferntes_foto_laesst_sich_neu_anhaengen(speicher, weg):
    """Klarstellung: Ein entferntes (oder zurückgezogenes) Foto zählt bei der Suche nicht; das neue danach schon."""
    inhalt = klein_foto()
    with Schreibweg(speicher.schreiber()) as d:
        a1 = _foto_senden(d, inhalt, K1)[1]
        if weg == "bild_entfernen":
            code, a = tss.schreib(speicher, "beispielreise", "bild_entfernen", {**tss.KARL, "args": {"ziel": a1["id"]}})
        else:
            code, a = tss.schreib(speicher, "beispielreise", "bild_aendern", {**tss.IDA, "args": {"ziel": a1["id"], "zurueckziehen": True}})
        assert code == 200, (code, a)
        c2, a2 = _foto_senden(d, inhalt, K1)
        c3, a3 = _foto_senden(d, inhalt, K1)
    assert (c2, c3) == (200, 200) and a2["id"] != a1["id"] and a3["id"] == a2["id"], (a1, a2, a3)


def test_foto_gleichzeitig_genau_eins(speicher):
    """AC-6: Die abgebrochene Anfrage kommt gleichzeitig mit der Wiederholung an."""
    vorher = len(_eigene(speicher))
    inhalt = klein_foto()
    with Schreibweg(speicher.schreiber()) as d:
        aus = parallel([lambda: _foto_senden(d, inhalt, K1)] * 2)
    assert [c for c, _ in aus] == [200, 200], aus
    assert aus[0][1]["id"] == aus[1][1]["id"], aus
    assert len(_eigene(speicher)) == vorher + 1


@pytest.mark.parametrize("kennung", [None, "", "x" * 500, 17, ["liste"]])
def test_foto_ohne_oder_mit_unbrauchbarer_kennung_wie_bisher(speicher, kennung):
    """AC-10"""
    vorher = len(_eigene(speicher))
    inhalt = klein_foto()
    with Schreibweg(speicher.schreiber()) as d:
        c1, a1 = _foto_senden(d, inhalt, kennung)
        c2, a2 = _foto_senden(d, inhalt, kennung)
    assert (c1, c2) == (200, 200) and a1["id"] != a2["id"], (c1, a1, c2, a2)
    assert len(_eigene(speicher)) == vorher + 2


def _hoch_mit(u, kennung, cookie=None, pfad=None):
    """Foto an den Rückmeldedienst mit Kennung (hoch() in test_bilder_eigen.py kennt keine weiteren Köpfe)."""
    import http.client
    import urllib.parse
    from test_anmeldung import BASIS
    t = urllib.parse.urlsplit(u.rurl)
    c = http.client.HTTPConnection(t.hostname, t.port, timeout=60)
    h = {"Content-Type": "application/octet-stream", "Origin": BASIS}
    if kennung is not None:
        h["X-Frieda-Kennung"] = kennung
    if cookie:
        h["Cookie"] = f"__Host-frieda={cookie}"
    c.request("POST", pfad or "/beispielreise/bilder?zu=O-01", body=klein_foto(), headers=h)
    r = c.getresponse()
    return r.status, json.loads(r.read())


def _meta(u):
    return json.loads(weitergeleitet(u)[-1][2]["x-frieda-bild"])


def test_rueckmeldedienst_reicht_die_kennung_beim_foto_weiter(mit_fotos):
    """AC-5: Reiseseite und Hochlade-Link; ohne und mit unbrauchbarer Kennung geht das Foto ohne Kennung weiter (AC-10)."""
    u = mit_fotos()
    link = f"/hochladen/{link_holen(u, u.karl)}"
    for pfad, keks in ((None, u.karl_keks), (link, None)):
        for kennung, erwartet in ((K1, K1), (None, None), ("x" * 500, None)):
            code, a = _hoch_mit(u, kennung, keks, pfad)
            assert code == 201, (pfad, kennung, code, a)
            assert _meta(u).get("kennung") == erwartet, (pfad, kennung, _meta(u))


def _schreibweg_mit_gedaechtnis(monkeypatch):
    """Der nachgestellte Schreibweg der Fixture merkt sich nichts; hier antwortet er wie der echte: vorhanden beim zweiten Mal."""
    fotos = {}

    def an_schreibweg(pfad, daten, kopf):
        if pfad.endswith("/bild_entfernen"):
            weg = json.loads(daten)["args"]["ziel"]
            for k in [k for k, bid in fotos.items() if bid == weg]:
                del fotos[k]
            return 200, {"ok": True, "id": weg}
        kennung, neu = json.loads(kopf["X-Frieda-Bild"]).get("kennung"), f"BI-{90 + len(fotos)}"
        if kennung in fotos:
            return 200, {"ok": True, "id": fotos[kennung], "vorhanden": True}
        fotos[kennung] = neu
        return 200, {"ok": True, "id": neu}
    monkeypatch.setattr(rm, "an_schreibweg", an_schreibweg)
    return fotos


@pytest.mark.parametrize("neu_gestartet", [False, True])
def test_wiederholung_zaehlt_nicht_vom_kontingent_ab(mit_fotos, monkeypatch, neu_gestartet):
    """Hochlade-Link: Ein wiederholtes Foto kostet nichts, auch wenn der Dienst dazwischen neu gestartet ist."""
    u = mit_fotos()
    token = link_holen(u, u.karl)
    _schreibweg_mit_gedaechtnis(monkeypatch)
    c1, a1 = _hoch_mit(u, K1, pfad=f"/hochladen/{token}")
    if neu_gestartet:
        rm._link_fertig.clear()
    c2, a2 = _hoch_mit(u, K1, pfad=f"/hochladen/{token}")
    assert (c1, c2) == (201, 201) and a1 == a2 == {"ok": True, "id": "BI-90", "rest": 9}, (a1, a2)
    assert konten.hochladelink_pruefen(token)["rest"] == 9
    assert _hoch_mit(u, K2, pfad=f"/hochladen/{token}")[1]["rest"] == 8


def test_letztes_foto_des_links_laesst_sich_wiederholen(mit_fotos, monkeypatch):
    """Kam das letzte Foto an und ging nur die Antwort verloren, sagt die Wiederholung nicht „abgelaufen“; ein neues Foto schon."""
    u = mit_fotos()
    token = link_holen(u, u.karl)
    _schreibweg_mit_gedaechtnis(monkeypatch)
    for i in range(konten.HOCHLADELINK_FOTOS):
        code, a = _hoch_mit(u, f"{i:04d}-1111-2222-3333", pfad=f"/hochladen/{token}")
        assert code == 201, (i, code, a)
    assert konten.hochladelink_pruefen(token) is None
    assert _hoch_mit(u, f"{konten.HOCHLADELINK_FOTOS - 1:04d}-1111-2222-3333", pfad=f"/hochladen/{token}") == (201, a)
    assert _hoch_mit(u, K2, pfad=f"/hochladen/{token}")[0] == 410


@pytest.mark.parametrize("aufgebraucht", [False, True])
def test_hochladelink_meldet_ein_entferntes_foto_nicht_als_angekommen(mit_fotos, monkeypatch, aufgebraucht):
    """Klarstellung: Nach dem Entfernen entsteht das Foto neu; ist der Link aufgebraucht, sagt er das, statt Erfolg zu melden."""
    u = mit_fotos()
    token = link_holen(u, u.karl)
    fotos = _schreibweg_mit_gedaechtnis(monkeypatch)
    assert _hoch_mit(u, K1, pfad=f"/hochladen/{token}")[0] == 201
    for i in range(konten.HOCHLADELINK_FOTOS - 1 if aufgebraucht else 0):
        assert _hoch_mit(u, f"{i:04d}-1111-2222-3333", pfad=f"/hochladen/{token}")[0] == 201
    assert abruf(f"{u.rurl}/beispielreise/bilder/BI-90", "DELETE", cookie=u.karl_keks)[0] == 200
    assert K1 not in fotos
    code, a = _hoch_mit(u, K1, pfad=f"/hochladen/{token}")
    if aufgebraucht:
        assert code == 410, (code, a)
    else:
        assert code == 201 and K1 in fotos and a["rest"] == konten.HOCHLADELINK_FOTOS - 2, (code, a)


def test_vorabfrage_erlaubt_die_kennung(mit_fotos):
    """AC-3/AC-5: Die Hochladeseite der App sendet aus einem fremden Ursprung; ohne die Freigabe scheitert die Vorabfrage."""
    u = mit_fotos()
    req = urllib.request.Request(f"{u.rurl}/hochladen/{link_holen(u, u.karl)}", method="OPTIONS",
                                 headers={"Origin": "null", "Access-Control-Request-Method": "POST",
                                          "Access-Control-Request-Headers": "content-type,x-frieda-kennung"})
    with urllib.request.urlopen(req, timeout=20) as r:
        erlaubt = {x.strip().lower() for x in r.headers["Access-Control-Allow-Headers"].split(",")}
    assert {"content-type", "x-frieda-kennung"} <= erlaubt, erlaubt


def test_schreibweg_kennt_dieselbe_form_der_kennung(speicher):
    """AC-10: Auch der Schreibweg selbst speichert keine unbrauchbare Kennung (er prüft alles noch einmal)."""
    lang = "x" * 500
    with Schreibweg(speicher.schreiber()) as d:
        assert _foto_senden(d, klein_foto(), lang)[0] == 200
    assert lang not in speicher.rs.datei("beispielreise", "plan/bilder.yaml").decode("utf-8")
