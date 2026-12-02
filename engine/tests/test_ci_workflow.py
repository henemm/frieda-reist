"""Struktur-Prüfung von .github/workflows/tests.yml (#356).

Der CI-Schritt für Playwright und die Paketinstallation hingen am Ubuntu-Spiegel und liefen bis zur Job-Grenze.
Die Zusagen der Spec (docs/specs/betrieb/ci-playwright-zeitgrenze-356.md) werden hier an der Datei geprüft.
"""
import os
import re
import subprocess
from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "tests.yml"


def _job():
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["tests"]


def _schritte():
    return _job()["steps"]


def _index(praedikat):
    for i, s in enumerate(_schritte()):
        if praedikat(s):
            return i
    raise AssertionError("Schritt nicht gefunden")


def _playwright_schritt():
    i = _index(lambda s: str(s.get("name", "")).startswith("Playwright und Browser"))
    return i, _schritte()[i]


def test_playwright_schritt_hat_eigene_zeitgrenze():
    _, schritt = _playwright_schritt()
    assert "timeout-minutes" in schritt, "Der Schritt hat keine eigene Zeitgrenze"
    assert schritt["timeout-minutes"] < _job()["timeout-minutes"]


def test_playwright_install_wird_wiederholt():
    i_pw, schritt = _playwright_schritt()
    run = schritt["run"]
    # Schleife mit zwei Versuchen, je Versuch mit timeout
    assert re.search(r"for\s+\w+\s+in\s+1\s+2\b", run), "keine Schleife mit zwei Versuchen"
    assert re.search(r"\btimeout\s+\d+\s+npx playwright install", run), "Versuch ohne timeout"
    # playwright install steht nur im Schritt mit der Schleife
    for i, s in enumerate(_schritte()):
        if i == i_pw:
            continue
        assert "playwright install" not in str(s.get("run", ""))


def test_apt_hat_zeitgrenzen():
    schritte = _schritte()
    i_pakete = _index(lambda s: s.get("name") == "Python-Pakete")
    vorher = [s for s in schritte[:i_pakete] if "Acquire::Retries" in str(s.get("run", ""))
              and "Acquire::http::Timeout" in str(s.get("run", ""))]
    assert vorher, "Kein Schritt vor „Python-Pakete“ setzt die apt-Zeitgrenzen"
    i_conf = schritte.index(vorher[0])
    for i, s in enumerate(schritte):
        if "apt-get" in str(s.get("run", "")):
            assert i > i_conf, "apt-get läuft vor der Vorbereitung"


def test_apt_wartet_auf_die_sperre():
    """#390: `timeout` erreicht den per sudo gestarteten apt-get nicht; er läuft nach der Zeitgrenze weiter und hält
    den dpkg-Lock. Ohne Wartezeit auf die Sperre scheitert Versuch 2 sofort (Exit 100) und kann nie gelingen."""
    conf = [s for s in _schritte() if s.get("name") == "apt-Zeitgrenzen"]
    assert conf, "Schritt „apt-Zeitgrenzen“ fehlt"
    m = re.search(r'DPkg::Lock::Timeout\s+"(\d+)"', conf[0]["run"])
    assert m, "apt wartet nicht auf die dpkg-Sperre (DPkg::Lock::Timeout)"
    # länger als die Zeitgrenze eines Versuchs, damit Versuch 2 das Ende des ersten apt abwartet
    _, schritt = _playwright_schritt()
    versuch = int(re.search(r"\btimeout\s+(\d+)\s+npx", schritt["run"]).group(1))
    assert int(m.group(1)) > versuch


def test_browser_cache_schluessel_aus_package_lock():
    schritte = _schritte()
    i_pw, _ = _playwright_schritt()
    caches = [(i, s) for i, s in enumerate(schritte)
              if str(s.get("uses", "")).startswith("actions/cache@")]
    assert caches, "kein actions/cache-Schritt"
    treffer = [
        i for i, s in caches
        if "ms-playwright" in str(s.get("with", {}).get("path", ""))
        and "hashFiles('engine/tests/playwright/package-lock.json')" in str(s.get("with", {}).get("key", ""))
    ]
    assert treffer, "kein Cache für ~/.cache/ms-playwright mit dem Schlüssel aus package-lock.json"
    assert treffer[0] < i_pw, "Cache steht nicht vor dem Install-Schritt"


def test_systempakete_kommen_aus_dem_cache():
    """#496: Der Ubuntu-Spiegel lieferte die 114 MB Systempakete für Chromium und WebKit zu langsam für die Zeitgrenze.
    apt behält die Pakete, der Cache wird vor jedem apt-get geladen und nach gelungener Installation gespeichert."""
    schritte = _schritte()
    i_pw, _ = _playwright_schritt()
    conf = next(s for s in schritte if s.get("name") == "apt-Zeitgrenzen")["run"]
    assert 'APT::Keep-Downloaded-Packages "true"' in conf
    laden = _index(lambda s: str(s.get("uses", "")).startswith("actions/cache/restore@"))
    assert "apt-pakete" in schritte[laden]["with"]["path"]
    assert "hashFiles('engine/tests/playwright/package-lock.json')" in schritte[laden]["with"]["key"]
    bereit = _index(lambda s: "/var/cache/apt/archives" in str(s.get("run", "")) and "sudo cp" in str(s.get("run", "")))
    for i, s in enumerate(schritte):
        if "apt-get" in str(s.get("run", "")) or "playwright install" in str(s.get("run", "")):
            assert laden < bereit < i, "apt läuft, bevor die Pakete aus dem Cache bereitliegen"
    speichern = _index(lambda s: str(s.get("uses", "")).startswith("actions/cache/save@"))
    assert speichern > i_pw and "apt-pakete" in schritte[speichern]["with"]["path"]
    assert schritte[speichern]["with"]["key"] == "${{ steps.apt-cache.outputs.cache-primary-key }}"


def test_unveraendert_wichtiges():
    assert _job()["timeout-minutes"] == 40   # 25 bis #523
    assert any(s.get("name") == "Browser-Prüfung darf nicht übersprungen worden sein" for s in _schritte())
    assert any(s.get("name") == "apt-Zeitgrenzen" for s in _schritte())
    for s in _schritte():
        if "uses" in s:
            assert s["uses"].startswith("actions/"), s["uses"]


SKRIPT = WORKFLOW.parents[1] / "ci" / "pakete-aus-cache.sh"


def _python_pakete():
    return next(s for s in _schritte() if s.get("name") == "Python-Pakete")["run"]


def test_python_pakete_wiederholt_apt():
    """#755: Ein kurz abgewiesener Ubuntu-Spiegel macht die Pflichtprüfung nicht rot; apt wird mit Pause wiederholt."""
    run = _python_pakete()
    assert "for versuch in 1 2" in run
    schleife = run.index("for versuch in 1 2")
    assert schleife < run.index("apt-get update") < run.index("apt-get install -y -q libcairo2 nginx-core")
    assert "sleep" in run[schleife:run.index("done")]
    # Der Schritt läuft als `bash -e`: ein nacktes gescheitertes `apt-get update` beendete ihn ohne zweiten Versuch
    update = next(z for z in run.splitlines() if "apt-get update" in z)
    assert "&&" in update or "|| true" in update, "gescheitertes apt-get update bricht den Schritt ab (bash -e)"
    assert run.index("done") < run.index("pip install -r engine/requirements.txt")


def test_python_pakete_weicht_auf_cache_aus():
    """#755: Scheitern beide Versuche, kommen die Pakete bei Cache-Treffer aus dem Paket-Cache, sonst klarer Abbruch."""
    run = _python_pakete()
    assert "steps.apt-cache.outputs.cache-hit" in run and ".github/ci/pakete-aus-cache.sh" in run
    assert "::warning::" in run
    assert "::error::" in run and "exit 1" in run
    assert run.index("pakete-aus-cache.sh") < run.index("pip install")


def test_playwright_nutzt_skript():
    """#523 über dasselbe Skript wie „Python-Pakete“ (#755): eine Quelle für das Ausweichen."""
    _, schritt = _playwright_schritt()
    run = schritt["run"]
    assert ".github/ci/pakete-aus-cache.sh" in run and "--no-download" not in run
    assert run.index("for versuch in 1 2") < run.index("pakete-aus-cache.sh") < run.index("::error::Playwright-Installation")


def test_skript_vorhanden_und_ausfuehrbar():
    assert SKRIPT.is_file(), "Skript fehlt"
    assert os.access(SKRIPT, os.X_OK), "Skript nicht ausführbar"
    text = SKRIPT.read_text(encoding="utf-8")
    assert "apt-get install -y -q --no-download --no-install-recommends" in text
    assert "--allow-downgrades" not in text


ATTRAPPEN = {
    "sudo": '#!/bin/sh\nexec "$@"\n',
    "apt-get": '#!/bin/sh\necho "$*" >> "$PROTOKOLL"\nexit "${APT_RC:-0}"\n',
    "dpkg": '#!/bin/sh\nfor p in $INSTALLIERT; do [ "$p" = "$2" ] && exit 0; done\nexit 1\n',
    "dpkg-deb": '#!/bin/sh\nbasename "$2" .deb\n',
    "pkill": "#!/bin/sh\nexit 1\n",
}


def _skript_laufen(tmp_path, debs, installiert="", apt_rc=0):
    bin_ = tmp_path / "bin"
    bin_.mkdir(parents=True)
    for name, inhalt in ATTRAPPEN.items():
        (bin_ / name).write_text(inhalt)
        (bin_ / name).chmod(0o755)
    ordner = tmp_path / "home" / "apt-pakete"
    ordner.mkdir(parents=True)
    for d in debs:
        (ordner / f"{d}.deb").write_text("")
    protokoll = tmp_path / "protokoll"
    umgebung = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "HOME": str(tmp_path / "home"),
                "PROTOKOLL": str(protokoll), "INSTALLIERT": installiert, "APT_RC": str(apt_rc)}
    erg = subprocess.run(["bash", str(SKRIPT)], env=umgebung, capture_output=True, text=True, timeout=30)
    return erg.returncode, protokoll.read_text() if protokoll.exists() else ""


def test_skript_verhalten_mit_attrappen(tmp_path):
    """Nur fehlende Pakete aus dem Cache, nie ein installiertes; leerer Cache oder scheiterndes apt ist ein Fehler."""
    assert SKRIPT.is_file(), "Skript fehlt"
    rc, log = _skript_laufen(tmp_path / "a", ["nginx-core", "libcairo2"], installiert="libcairo2")
    assert rc == 0
    assert "--no-download --no-install-recommends" in log and "nginx-core.deb" in log and "libcairo2" not in log
    rc, log = _skript_laufen(tmp_path / "b", ["nginx-core"], installiert="nginx-core")
    assert rc == 0 and "install" not in log
    rc, _ = _skript_laufen(tmp_path / "c", [])
    assert rc != 0
    rc, _ = _skript_laufen(tmp_path / "d", ["nginx-core"], apt_rc=100)
    assert rc != 0
