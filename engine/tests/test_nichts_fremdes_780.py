"""PWA-13 (#780): Die Seiten laden nichts von fremden Servern (keine Schriften, Skripte, Zählung, keine Abfrage bei Dritten).

Vorbild: event-planer:tests/test_auslieferung.py#test_seiten_laden_nichts_fremdes_und_kennen_ihre_texte.
Geprüft werden alle Dateien, die der Browser vom Server bekommt (Vorlage der Seite, Service Worker, Skripte der App, Seite zum
Hochladen). Eine Adresse darf nur vorkommen, wenn sie nichts lädt: ein Namensraum (w3.org), ein Link, den die Person selbst antippt
(Karten-App, Quellcode), oder ein Beispiel im Text. Alles andere macht den Test rot. Alle Adressen sind erfunden oder öffentlich bekannt."""
import re
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import bauen  # noqa: E402
import rueckmeldungen  # noqa: E402

ADRESSE = re.compile(r"""(?:https?:)?//[A-Za-z0-9][A-Za-z0-9.-]*\.[A-Za-z]{2,}[^\s"'`)<>]*""")
# Nur Adressen, hinter denen nichts geladen wird (Namensraum, Link zum Antippen, Beispieltext)
ERLAUBT = (
    "http://www.w3.org/", "https://www.w3.org/",
    "https://www.google.com/maps/search/", "https://maps.apple.com/",   # Karten-App öffnen (Link)
    "https://github.com/",                                              # Quellcode und Commit der Software (Link)
    "https://www.example.org/",                                         # Beispiel im Hilfetext
)
DATEIEN = ["vorlage.html", "sw.vorlage.js", "hochladen_app.html", *sorted(p.name for p in (ENGINE / "app").glob("*.js"))]


def fremde_adressen(text):
    return sorted({a for a in ADRESSE.findall(text) if not a.startswith(ERLAUBT)})


def lesen(name):
    return (ENGINE / ("app" if name in {p.name for p in (ENGINE / "app").glob("*.js")} else "") / name).read_text(encoding="utf-8")


def test_das_muster_erkennt_fremdes():
    """Absichtlich fremde Adressen (Schrift, Skript, Zählung, Abfrage bei Dritten) schlagen an, Erlaubtes nicht."""
    for fremd in ('<link href="https://fonts.beispiel-schrift.example/css?family=X" rel="stylesheet">',
                  '<script src="https://zaehlung.beispiel-zaehler.example/z.js"></script>',
                  "fetch(`https://api.beispiel-dritter.example/v1/x`)", "import('//cdn.beispiel-cdn.example/m.js')",
                  "@import url(https://fonts.beispiel-schrift.example/x.css)"):
        assert fremde_adressen(fremd), fremd
    for ok in ('<svg xmlns="http://www.w3.org/2000/svg">', "https://maps.apple.com/?q=Café", "https://www.google.com/maps/search/?api=1&query=x",
               "https://github.com/ida/frieda/commit/abc", "<a href=\"/info/\">", "fetch('api/rueckmeldungen')"):
        assert not fremde_adressen(ok), ok


def test_seiten_laden_nichts_von_fremden_servern():
    funde = {d: fremde_adressen(lesen(d)) for d in DATEIEN}
    assert {d: a for d, a in funde.items() if a} == {}, "Diese Dateien nennen fremde Server (laden sie etwas, ist das ein Verstoß gegen PWA-13)"


def test_die_seite_darf_nur_beim_eigenen_server_nachfragen():
    """Zweite Sicherung: Die Content-Security-Policy der Seite erlaubt Abfragen nur an die eigene Adresse, nirgends steht ein Fremdserver."""
    kopf = bauen.skripte_festlegen("<head></head>")
    regel = re.search(r'content="([^"]*)"', kopf).group(1)
    assert "connect-src 'self'" in regel, regel
    assert not re.search(r"https?:|\*", regel), regel


def test_der_dienst_vergleicht_mit_github_und_merkt_es_sich_eine_minute(monkeypatch):
    """Statt der Seite fragt der Dienst bei GitHub (nie echt: die Abfrage ist ersetzt); falsche Angaben und Ausfälle -> None."""
    rueckmeldungen._vergleiche.clear()
    urls = []

    def holen(url):
        urls.append(url)
        return {"status": "ahead", "ahead_by": 34, "files": ["x"]}
    monkeypatch.setattr(rueckmeldungen, "_vergleich_holen", holen)
    commit = "a" * 40
    assert rueckmeldungen.release_vergleich("ida/frieda", commit) == {"status": "ahead", "ahead_by": 34}
    assert rueckmeldungen.release_vergleich("ida/frieda", commit) == {"status": "ahead", "ahead_by": 34} and len(urls) == 1
    assert urls[0].startswith("https://api.github.com/repos/ida/frieda/compare/" + commit)
    for repo, c in (("../x", commit), ("ida/frieda?x=1", commit), ("ida/frieda", "main"), ("", ""), (None, None)):
        assert rueckmeldungen.release_vergleich(repo, c) is None, (repo, c)
    rueckmeldungen._vergleiche.clear()
    monkeypatch.setattr(rueckmeldungen, "_vergleich_holen", lambda url: (_ for _ in ()).throw(OSError("kein Netz")))
    assert rueckmeldungen.release_vergleich("ida/frieda", "b" * 40) is None
