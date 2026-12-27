"""Tests für „Was ist neu“ (#769, engine/neuerungen.py): Form der Liste, Bau in Seite und Worker, Pflicht zum Eintrag und der
Ablauf im Browser (neuerungen_browser.mjs) in Chromium und WebKit. Nur mit erfundenen Reisen."""
import ast
import datetime
import functools
import http.server
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bauen  # noqa: E402
import texte  # noqa: E402
from playwright_pfad import PLAYWRIGHT  # noqa: E402
from test_pwa import mini_reise  # noqa: E402

WURZEL = Path(__file__).resolve().parents[2]


def neuerungen():
    return importlib.import_module("neuerungen")


# ---------- Form der Liste und Texte ----------

def test_liste_hat_fortlaufende_nummern_und_ein_datum():
    liste = neuerungen().LISTE
    assert [nr for nr, _ in liste] == list(range(1, len(liste) + 1)), "Nummern fortlaufend ab 1, nie neu vergeben"
    tage = [datetime.date.fromisoformat(d) for _, d in liste]
    assert tage == sorted(tage), "eine spätere Nummer hat kein früheres Datum"


@pytest.mark.parametrize("kuerzel", texte.sprachen())
def test_jede_neuerung_hat_titel_und_satz_in_jeder_sprache(kuerzel):
    katalog = texte.sprache(kuerzel).TEXTE
    soll = {f"neuerung.{nr}.{teil}" for nr, _ in neuerungen().LISTE for teil in ("titel", "text")}
    ist = {s for s in katalog if s.startswith("neuerung.")}
    assert ist == soll, "Liste und Katalog nennen dieselben Neuerungen"
    assert all(katalog[s].strip() for s in soll)


def test_wortlaut_der_ersten_eintraege():
    """Wortlaut aus der Entscheidung des Product Owners vom 27.12.2026 (#769)."""
    eintraege = {n["nr"]: (n["datum"], n["texte"]["de"]["titel"], n["texte"]["de"]["text"]) for n in neuerungen().fuer_seite()}
    assert eintraege[3] == ("2026-11-24", "Fotos groß ansehen", "Tippe auf ein Foto. Dann kannst du wischen und zoomen.")
    assert eintraege[2] == ("2026-11-23", "Mehr Überblick", "Einzelheiten starten zugeklappt. Tippe auf eine Überschrift, um sie zu öffnen.")
    assert eintraege[1] == ("2026-11-21", "Eigene Fotos hinzufügen",
                            "Tippe bei einer Unterkunft, einer Strecke oder einem Ort auf „+ Foto hinzufügen“.")


def test_seite_und_worker_tragen_dieselbe_liste(tmp_path):
    bauen.bauen(mini_reise(tmp_path), tmp_path / "s")
    in_seite = json.loads((tmp_path / "s/daten.json").read_text(encoding="utf-8"))["neuerungen"]
    sw = (tmp_path / "s/sw.js").read_text(encoding="utf-8")
    in_worker = json.loads(re.search(r"^const NEUERUNGEN = (\[.*?\]);", sw, re.M).group(1))
    assert in_seite == in_worker == neuerungen().fuer_seite()
    assert [n["nr"] for n in in_seite] == sorted((n["nr"] for n in in_seite), reverse=True), "neueste zuerst"
    assert all(set(n["texte"]) == set(texte.sprachen()) for n in in_seite)


# ---------- AC-9: Pflicht zum Eintrag ----------

HINWEIS_PFLICHT = ("Sichtbare Texte sind neu oder geändert ({texte}), aber engine/neuerungen.py hat keine neue Neuerung. Entweder dort die "
                   "nächste Nummer mit Datum eintragen und neuerung.<nr>.titel und neuerung.<nr>.text in jede engine/texte_<sprache>.py schreiben, "
                   "oder, wenn Nutzer:innen davon nichts haben, in eine Commit-Nachricht des Zweigs die Zeile „Neuerung: keine, <Grund>“.")
AUSNAHME = re.compile(r"^Neuerung: keine, *\S.*$", re.M)


def _git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=60)
    return r.stdout if r.returncode == 0 else None


def _wert(quelltext, name):
    """Wert der Zuweisung name = … auf oberster Ebene (Katalog, Liste); leer, wenn es sie nicht gibt."""
    for k in ast.parse(quelltext or "").body:
        if isinstance(k, ast.Assign) and any(getattr(z, "id", None) == name for z in k.targets):
            return ast.literal_eval(k.value)
    return ()


def fehlender_eintrag(repo, basis="origin/main"):
    """None, wenn der Stand in repo gegenüber der Abzweigung von basis seine Neuerung hat (oder keine braucht), sonst, was zu tun
    ist. Verglichen werden die Texte selbst, nicht die Zeilen: Umordnen ist keine Änderung."""
    ab = _git(repo, "merge-base", "HEAD", basis)
    if ab is None:
        raise LookupError(f"kein gemeinsamer Stand mit {basis} (flacher Klon?)")
    ab = ab.strip()

    def vorher_nachher(datei, name):
        return _wert(_git(repo, "show", f"{ab}:{datei}"), name), _wert((Path(repo) / datei).read_text(encoding="utf-8"), name)
    alt, neu = (dict(x) for x in vorher_nachher("engine/texte_de.py", "TEXTE"))
    geaendert = sorted(s for s, t in neu.items() if s.startswith(("seite.", "info.bereich.")) and alt.get(s) != t)
    liste_alt, liste_neu = vorher_nachher("engine/neuerungen.py", "LISTE")
    if not geaendert or {nr for nr, _ in liste_neu} - {nr for nr, _ in liste_alt} or AUSNAHME.search(_git(repo, "log", "--format=%B", f"{ab}..HEAD")):
        return None
    return HINWEIS_PFLICHT.format(texte=", ".join(geaendert[:5]) + (" …" if len(geaendert) > 5 else ""))


@pytest.fixture
def zweig(tmp_path):
    """Wegwerf-Repo mit origin/main und einem Zweig -> (repo, schreiben(datei, quelltext), sichern(nachricht))"""
    repo = tmp_path / "repo"
    (repo / "engine").mkdir(parents=True)

    def sichern(nachricht):
        _git(repo, "add", "-A")
        assert _git(repo, "-c", "user.name=Ida", "-c", "user.email=ida@example.org", "-c", "commit.gpgsign=false", "commit", "--allow-empty",
                    "--no-verify", "-m", nachricht) is not None

    def schreiben(datei, quelltext):
        (repo / "engine" / datei).write_text(quelltext, encoding="utf-8")
    _git(tmp_path, "init", "-q", "-b", "main", str(repo))
    schreiben("texte_de.py", 'TEXTE = {\n    "seite.a": "Alt",\n    "seite.b": "Bleibt",\n    "mail.a": "Alt",\n}\n')
    schreiben("neuerungen.py", 'LISTE = [\n    (1, "2026-11-21"),\n]\n')
    sichern("Anfang")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "checkout", "-q", "-b", "zweig")
    return repo, schreiben, sichern


TEXTE_GEAENDERT = 'TEXTE = {\n    "seite.a": "Neu",\n    "seite.b": "Bleibt",\n    "mail.a": "Alt",\n}\n'


@pytest.mark.parametrize("inhalt, betroffen", [
    (TEXTE_GEAENDERT, "seite.a"),
    ('TEXTE = {"seite.a": "Alt", "seite.b": "Bleibt", "mail.a": "Alt", "info.bereich.x.titel": "Dazu"}\n', "info.bereich.x.titel"),
    ('TEXTE = {\n    "seite.a": "Alt",\n    "seite.b":\n        "Bleibt "\n        "nicht",\n    "mail.a": "Alt",\n}\n', "seite.b"),
])
def test_pflicht_rot_ohne_neuerung(zweig, inhalt, betroffen):
    repo, schreiben, sichern = zweig
    schreiben("texte_de.py", inhalt)
    assert betroffen in fehlender_eintrag(repo), "auch vor dem Commit"
    sichern("feat: Text geändert\n\nNeuerung: keine,")   # ohne Grund zählt die Ausnahme nicht
    meldung = fehlender_eintrag(repo)
    assert betroffen in meldung and "engine/neuerungen.py" in meldung and "Neuerung: keine, <Grund>" in meldung


def test_pflicht_gruen_mit_neuerung(zweig):
    repo, schreiben, sichern = zweig
    schreiben("texte_de.py", TEXTE_GEAENDERT)
    schreiben("neuerungen.py", 'LISTE = [\n    (1, "2026-11-21"),\n    (2, "2026-11-23"),\n]\n')
    sichern("feat: Text geändert")
    assert fehlender_eintrag(repo) is None


def test_pflicht_gruen_mit_begruendeter_ausnahme(zweig):
    repo, schreiben, sichern = zweig
    schreiben("texte_de.py", TEXTE_GEAENDERT)
    sichern("fix: Tippfehler\n\nNeuerung: keine, nur ein Tippfehler\n")
    sichern("weiterer Commit")
    assert fehlender_eintrag(repo) is None


def test_pflicht_gruen_ohne_sichtbare_aenderung(zweig):
    repo, schreiben, sichern = zweig
    assert fehlender_eintrag(repo) is None
    schreiben("texte_de.py", 'TEXTE = {\n    "mail.a": "Neu",\n    "seite.b": "Bleibt",\n    "seite.a": "Alt",\n}\n')   # Mail und Reihenfolge
    sichern("refactor: Reihenfolge")
    assert fehlender_eintrag(repo) is None


def test_pflicht_eine_ausnahme_auf_main_gilt_nicht_fuer_den_zweig(zweig):
    repo, schreiben, sichern = zweig
    sichern("fix: früher\n\nNeuerung: keine, war schon")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    schreiben("texte_de.py", TEXTE_GEAENDERT)
    sichern("feat: Text geändert")
    assert fehlender_eintrag(repo)


def test_dieser_zweig_hat_seine_neuerung():
    """Der echte Vergleich. In der CI wird er nie übersprungen (tests.yml holt die ganze Geschichte); außerhalb nur, wenn die
    Software kein eigener Klon mit origin/main ist (Kopie oder Submodul einer Instanz)."""
    eigen = (_git(WURZEL, "rev-parse", "--show-toplevel") or "").strip()
    try:
        if not eigen or Path(eigen).resolve() != WURZEL:
            raise LookupError("kein eigener Klon der Software")
        meldung = fehlender_eintrag(WURZEL)
    except LookupError as x:
        if os.environ.get("CI"):
            pytest.fail(f"In der CI muss der Vergleich laufen: {x}")
        pytest.skip(str(x))
    assert meldung is None, meldung


def test_ci_holt_die_geschichte_und_die_pr_vorlage_nennt_die_pflicht():
    schritte = yaml.safe_load((WURZEL / ".github/workflows/tests.yml").read_text(encoding="utf-8"))["jobs"]["tests"]["steps"]
    holen = next(s for s in schritte if str(s.get("uses", "")).startswith("actions/checkout@"))
    assert (holen.get("with") or {}).get("fetch-depth") == 0, "ohne Geschichte kann der Test den Zweig nicht vergleichen"
    vorlage = (WURZEL / ".github/pull_request_template.md").read_text(encoding="utf-8")
    assert "engine/neuerungen.py" in vorlage and "Neuerung: keine, <Grund>" in vorlage


# ---------- Ablauf im Browser ----------

DREI = [(1, "2026-11-21"), (2, "2026-11-23"), (3, "2026-11-24")]
# erfundene weitere Neuerungen der Tests; 4 trägt ein anderes Jahr
WEITERE = [(nr, f"2025-01-{nr:02d}" if nr == 4 else f"2026-12-{nr:02d}") for nr in range(4, 16)]


def _fassungen_bauen(ordner, mp):
    """Alle Fassungen beider Reisen -> {reise: {fassung: ordner}}"""
    import reisespeicher as rs
    mod = neuerungen()
    for k in texte.sprachen():
        for nr, _ in WEITERE:
            mp.setitem(texte.sprache(k).TEXTE, f"neuerung.{nr}.titel", f"{k} Titel {nr}")
            mp.setitem(texte.sprache(k).TEXTE, f"neuerung.{nr}.text", f"{k} Satz {nr} mit einigen Wörtern, damit er am Handy umbricht.")
    aus = {}
    for reise in ("reise-a", "reise-b"):
        roh = mini_reise(ordner / reise)
        quelle = roh.rename(roh.with_name("neuerungen-" + reise))
        y = yaml.safe_load((quelle / "reise.yaml").read_text(encoding="utf-8"))
        (quelle / "reise.yaml").write_text(yaml.safe_dump({**y, "pfad": reise}, allow_unicode=True, sort_keys=False), encoding="utf-8")
        rs.vorgang_schreiben(quelle.name, {p.relative_to(quelle).as_posix(): p.read_bytes() for p in quelle.rglob("*") if p.is_file()},
                             wer="Ida", werkzeug="trip_create", titel="Testreise angelegt")
        ziele = aus[reise] = {}

        def bau(name, liste):
            mp.setattr(mod, "LISTE", liste)
            ziele[name] = ordner / "web" / reise / name
            bauen.bauen(quelle, ziele[name])
            return ziele[name] / "sw.js"

        def ersetzen(datei, alt, neu):
            t = datei.read_text(encoding="utf-8")
            assert alt in t, alt
            datei.write_text(t.replace(alt, neu), encoding="utf-8")
        bau("eins", DREI[:1])
        bau("drei", DREI)
        bau("vier", DREI + WEITERE[:1])
        if reise == "reise-b":
            continue
        bau("viele", DREI + WEITERE)
        ersetzen(bau("eins_neu", DREI[:1]), 'const VERSION = "', 'const VERSION = "neu')   # neue Software ohne Neuerung
        ersetzen(bau("ohne", []), "neuerungen: NEUERUNGEN", "")   # wie vor #769: Seite und Worker kennen keine Neuerungen
        ersetzen(bau("drei_ohne_liste", DREI), "neuerungen: NEUERUNGEN", "")
        (quelle / "plan.md").write_text((quelle / "plan.md").read_text(encoding="utf-8") + "\nNoch ein Satz.\n", encoding="utf-8")
        rs.vorgang_schreiben(quelle.name, {"plan.md": (quelle / "plan.md").read_bytes()}, wer="Karl", werkzeug="item_update", titel="Plan ergänzt")
        bau("eins_stand2", DREI[:1])
        bau("drei_stand2", DREI)
    return aus


def _server(fassungen):
    """HTTP-Server mit Schaltern: /__setze/<reise>/<fassung>, /__stand/<nummer>/<verzug in ms>, /__netz/an|aus"""
    z = {"netz": True, "stand": 1, "verzug": 0, "reise-a": "eins", "reise-b": "eins"}

    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def end_headers(self):
            self.send_header("Cache-Control", "no-cache")
            super().end_headers()

        def antwort(self, daten=b"", typ="application/json", status=200):
            self.send_response(status)
            self.send_header("Content-Type", typ)
            self.send_header("Content-Length", str(len(daten)))
            self.end_headers()
            self.wfile.write(daten)

        def do_GET(self):
            teile = self.path.split("?")[0].strip("/").split("/")
            if teile[0] == "__setze":
                z[teile[1]] = teile[2]
                return self.antwort()
            if teile[0] == "__stand":
                z["stand"], z["verzug"] = int(teile[1]), int(teile[2]) / 1000
                return self.antwort()
            if teile[0] == "__netz":
                z["netz"] = teile[1] == "an"
                return self.antwort()
            if not z["netz"]:
                self.close_connection = True   # keine Antwort: Abbruch wie ohne Netz
                return None
            if teile == [""]:
                return self.antwort(b"<!doctype html><title>Wurzel</title>", "text/html")
            if teile == ["sw.js"]:
                return self.antwort(b'self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));', "text/javascript")
            if teile[1:] == ["api", "stand"]:
                time.sleep(z["verzug"])
                stand = {"nummer": z["stand"], "zeit": "2026-11-02T08:47:00Z"}
                return self.antwort(json.dumps({"veroeffentlicht": stand, "gesichert": stand, "zustand": "veroeffentlicht"}).encode())
            if teile[0] not in fassungen or teile[1:2] == ["api"]:
                return self.antwort(status=404)
            self.directory, self.path = str(fassungen[teile[0]][z[teile[0]]]), "/" + "/".join(teile[1:])
            del self.headers["If-Modified-Since"]
            return super().do_GET()
    return http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)


@pytest.fixture(scope="module")
def ursprung(tmp_path_factory):
    """Adresse des Testservers mit allen Fassungen"""
    with pytest.MonkeyPatch.context() as mp:
        s = _server(_fassungen_bauen(tmp_path_factory.mktemp("neuerungen"), mp))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://localhost:{s.server_address[1]}"
    s.shutdown()


@pytest.fixture(scope="module", params=["chromium", "webkit"])
def lauf(request, ursprung):
    """ergebnis(ablauf) aus neuerungen_browser.mjs; jeder Ablauf läuft je Browser einmal und erst, wenn ein Test ihn braucht (so
    verteilt pytest-xdist sie auf die Prozesse, statt alle in jedem zu wiederholen)."""
    if not PLAYWRIGHT.exists() or not shutil.which("node"):
        pytest.skip("Playwright fehlt")

    @functools.cache
    def ergebnis(ablauf):
        aus = subprocess.run(["node", str(Path(__file__).parent / "neuerungen_browser.mjs"), str(PLAYWRIGHT), ursprung, ablauf],
                             capture_output=True, text=True, timeout=240, env={**os.environ, "RH_BROWSER": request.param})
        assert aus.returncode == 0, f"{ablauf}: {aus.stderr[-2000:]}"
        e = json.loads(aus.stdout.strip().splitlines()[-1])
        assert e["seitenfehler"] == [], e["seitenfehler"]
        return e
    return ergebnis


WARTEND = {"text": "Neue Version.", "knoepfe": ["Was ist neu?", "Aktualisieren"]}
STILL = {"text": "Neue Version.", "knoepfe": ["Was ist neu?", "Schließen"]}


def _datum(tag, monat, jahr):
    return f"{tag}. {monat}" + ("" if jahr == datetime.date.today().year else f" {jahr}")


def _eintraege(*nummern):
    alle = {1: [_datum(21, "November", 2026), "Eigene Fotos hinzufügen", "Tippe bei einer Unterkunft, einer Strecke oder einem Ort auf „+ Foto hinzufügen“."],
            2: [_datum(23, "November", 2026), "Mehr Überblick", "Einzelheiten starten zugeklappt. Tippe auf eine Überschrift, um sie zu öffnen."],
            3: [_datum(24, "November", 2026), "Fotos groß ansehen", "Tippe auf ein Foto. Dann kannst du wischen und zoomen."],
            4: ["4. Januar 2025", "de Titel 4", "de Satz 4 mit einigen Wörtern, damit er am Handy umbricht."]}
    return [alle[n] for n in nummern]


def test_ac1_hinweis_und_blatt_nennen_die_wartenden_neuerungen(lauf):
    e = lauf("hinweis_und_blatt")
    assert e["hinweis"] == WARTEND
    assert e["offenOhneTippen"] is None, "kein Blatt öffnet sich von selbst"
    assert e["blatt"] == {"titel": "Was ist neu", "eintraege": _eintraege(3, 2), "knoepfe": ["Später", "Aktualisieren"]}


def test_ac2_spaeter_laesst_alles_stehen_und_aktualisieren_zeigt_nichts_zweimal(lauf):
    e = lauf("hinweis_und_blatt")
    assert e["nachSpaeter"] == {"blatt": None, "hinweis": WARTEND, "laufend": 1, "fokus": "hinweis"}
    assert e["neuGeladen"] == {"hinweis": WARTEND, "laufend": 1} and e["blattWieder"] == e["blatt"]
    assert e["nachAktualisieren"] is None and e["nochmalGeladen"] is None
    ohne_lesen = lauf("aktualisieren_ohne_lesen")
    assert ohne_lesen["hinweis"] == ohne_lesen["fuss"] == {"danach": None, "wieder": None}


def test_ac2_ein_weiterer_stand_bei_offenem_blatt_gilt_nicht_als_gelesen(lauf):
    e = lauf("noch_ein_stand_bei_offenem_blatt")
    assert e["blatt"] == e["blattUnveraendert"] == ["Fotos groß ansehen", "Mehr Überblick"]
    assert e["hinweis"] == STILL
    assert e["danach"] == {"titel": "Was ist neu", "eintraege": _eintraege(4), "knoepfe": ["Schließen"]}


def test_ac2_aktualisieren_im_blatt_aus_dem_fuss_merkt_nur_die_laufende_version(lauf):
    e = lauf("aus_dem_fuss_bei_wartendem_stand")
    assert e["blatt"] == {"titel": "Was ist neu", "eintraege": _eintraege(1), "knoepfe": ["Später", "Aktualisieren"]}
    assert e["hinweis"] == STILL, "die wartenden Neuerungen hat das Blatt nicht gezeigt"
    assert e["danach"] == {"titel": "Was ist neu", "eintraege": _eintraege(3, 2), "knoepfe": ["Schließen"]}
    assert e["gelesen"] is None and e["neuGeladen"] is None


def test_mit_der_tastatur_bedienbar_und_fokus_kehrt_zurueck(lauf):
    e = lauf("tastatur")
    assert e["blatt"] and e["fokusImBlatt"]
    assert e["nachEscape"] == {"fokus": "hinweis", "hinweis": WARTEND} and e["nachEscapeFuss"] == "fuss"


def test_ac3_ohne_neuerung_bleibt_der_bisherige_hinweis(lauf):
    e = lauf("ohne_neuerung")
    bisher = {"text": "Neue Version des Handbuchs bereit.", "knoepfe": ["Aktualisieren"]}
    assert e["software"] == bisher
    assert e["reise"] == {"text": "Neu: Reise-Stand 2.", "knoepfe": ["Aktualisieren"]}
    assert e["alter_worker"] == bisher, "ein Worker ohne Liste antwortet wie bisher"
    assert e["nach_altem_worker"] == STILL, "was vorher nicht angeboten war, gilt nicht als gesehen"


def test_ac4_neuerungen_gehen_vor_reise_stand_in_jeder_reihenfolge(lauf):
    e = lauf("reihenfolge")
    for fall in ("stand_zuerst", "stand_zuerst_wieder", "worker_zuerst", "worker_zuerst_wieder"):
        assert e[fall] == WARTEND, fall


def test_ac5_fuss_oeffnet_alle_neuerungen_auch_ohne_netz(lauf):
    e = lauf("fuss")
    alle = {"titel": "Was ist neu", "eintraege": _eintraege(3, 2, 1), "knoepfe": ["Schließen"]}
    assert e["blatt"] == alle and e["ohneNetz"] == alle
    assert e["nachSchliessen"] == {"blatt": None, "fokus": "fuss"}
    assert "Was ist neu?" in e["ohneRelease"]
    assert e["wartend"] == {**alle, "knoepfe": ["Später", "Aktualisieren"]}


def test_ac6_wechsel_ohne_nachfrage_meldet_sich_einmal_je_geraet(lauf):
    e = lauf("ohne_nachfrage")
    assert e["hinweis"] == STILL and e["offenOhneTippen"] is None
    assert e["geschlossen"]["hinweis"] is None and e["neuGeladen"] is None and e["andereReise"] is None
    assert e["hinweis4"] == STILL
    assert e["blatt4"] == {"titel": "Was ist neu", "eintraege": _eintraege(4), "knoepfe": ["Schließen"]}
    assert e["gelesen"]["hinweis"] is None and e["gelesenNeuGeladen"] is None and e["gelesenAndereReise"] is None
    assert e["geschlossen"]["fokus"] == e["gelesen"]["fokus"] == "main", "der Hinweis ist weg, der Fokus steht am Inhalt"
    assert lauf("von_selbst_uebernommen")["hinweis"] == STILL


def test_ac6_erstes_ausrollen_auf_ein_bekanntes_geraet(lauf):
    e = lauf("erstes_ausrollen")
    assert e["hinweis"] == e["ungelesenNeuGeladen"] == e["nachAndererReise"] == STILL
    assert e["blatt"]["eintraege"] == _eintraege(3, 2, 1)


def test_ac7_erster_besuch_ohne_hinweis(lauf):
    e = lauf("erster_besuch")
    for fall in ("ohne_wurzel", "mit_wurzel"):
        assert e[fall] == {"sofort": None, "da": None, "wieder": None, "laufend": 3}, fall


def test_ac8_englisch(lauf):
    e = lauf("englisch")
    en = texte.sprache("en").TEXTE
    assert e["umgeschaltet"] == e["hinweis"] == {"text": "New version.", "knoepfe": ["What’s new?", "Update"]}
    jahr = "" if datetime.date.today().year == 2026 else " 2026"
    soll = [[f"{tag} November{jahr}", en[f"neuerung.{nr}.titel"], en[f"neuerung.{nr}.text"]] for nr, tag in ((3, 24), (2, 23), (1, 21))]
    assert e["blatt"] == {"titel": "What’s new", "eintraege": soll[:2], "knoepfe": ["Later", "Update"]}
    assert "What’s new?" in e["fuss"] and "Was ist neu?" not in e["fuss"]
    assert e["blattFuss"] == {"titel": "What’s new", "eintraege": soll, "knoepfe": ["Close"]}
    assert e["still"] == {"text": "New version.", "knoepfe": ["What’s new?", "Close"]}


def test_gesperrter_speicher_bricht_nichts(lauf):
    e = lauf("speicher_gesperrt")
    assert e["blatt"] == ["Fotos groß ansehen", "Mehr Überblick"] and e["laufend"] is None


def test_ac10_lesbar_und_im_rahmen(lauf):
    e = lauf("masse")
    for fall in ("390_light", "390_dark", "320_light", "320_dark"):
        for teil in ("hinweis", "blatt", "still", "lang"):
            m = e[fall][teil]
            wo = f"{fall} {teil}: {m}"
            assert m["imFenster"] and m["seiteBreit"] and m["ragtHeraus"] == [] and m["abgeschnitten"] == [], wo
            assert m["kontrast"] >= 4.5 and all(k["sichtbar"] for k in m["knoepfe"]), wo
            assert teil in ("hinweis", "still") or all(k["hoch"] >= 44 for k in m["knoepfe"]), wo
        assert e[fall]["lang"]["gescrollt"] == {"oben": True, "rollt": True, "letzterUeberKnoepfen": True, "letzterSichtbar": True}, fall


def test_774_ungespeicherte_eingabe_haelt_hinweis_und_neuladen_zurueck(lauf):
    """PWA-04: bei offener Eingabe weder Hinweis noch Neuladen; nach Verwerfen oder Leeren kommt beides wieder."""
    e = lauf("ungespeichert")
    assert e["hinweisBeiEingabe"] is None
    assert e["marke"] == "alt", "die Seite hat bei offener Eingabe neu geladen"
    assert e["text"] == "Ein angefangener Satz"
    assert e["nachVerwerfen"] is None, "nach dem Verwerfen lädt die Seite den neuen Stand"
    assert e["ohne"] == WARTEND
    assert e["mit"] is None
    assert e["geleert"] == WARTEND
