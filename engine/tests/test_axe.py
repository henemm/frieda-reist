"""Barrierefreiheit im Browser-Test (PWA-26, frieda-reist#785): Die Hauptansichten der Beispielreise werden hell und dunkel mit dem
vollen axe-Regelsatz geprüft (alle Regeln, keine abgeschaltet). axe-core liegt als feste Fassung neben Playwright
(engine/tests/playwright/package.json, npm ci) und wird aus der Datei eingespielt, nichts kommt zur Laufzeit von einem fremden Server."""
import functools
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bauen  # noqa: E402
from playwright_pfad import PLAYWRIGHT  # noqa: E402
from test_b2_ansichten import nacht_offen  # noqa: E402
from test_tagesseite import WURZEL, plan_fest  # noqa: E402

AXE = PLAYWRIGHT.parent.parent / "axe-core" / "axe.min.js"
# Bewusste Ausnahme (frieda-reist#785, Leitstand): In der Überschriftenzeile jedes aufklappbaren Abschnitts (summary) sitzt die
# Sprechblase zum Anmerken (Knopf, Baustein zid). Sie aus der Zeile herauszulösen verändert den Aufbau aller Abschnitte sichtbar.
# Erlaubt ist genau dieser Knopf, nicht die ganze Regel „nested-interactive“: jeder andere verschachtelte Knopf bleibt ein Verstoß.
ANMERKEN_KNOPF = re.compile(r'^<button\b(?=[^>]*\btype="button")(?=[^>]*\bclass="zid\b)(?=[^>]*\bdata-rm=")')


def ist_anmerken_ausnahme(v):
    """Verstoß nested-interactive, dessen verschachtelte Bedienelemente alle der Anmerken-Knopf sind (mindestens einer)."""
    inner = v.get("verschachtelt") or []
    return v["regel"] == "nested-interactive" and bool(inner) and all(ANMERKEN_KNOPF.match(r["html"]) for r in inner)


@pytest.fixture(scope="module")
def basis(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("axe")
    for name, aendern in (("fest", None), ("offen", nacht_offen)):
        q = tmp / ("quelle-" + name)
        shutil.copytree(WURZEL / "beispiel/reisen/beispielreise", q)
        plan_fest(q)
        if aendern:
            aendern(q)
        bauen.bauen(q, tmp / "web" / name)

    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(tmp / "web")))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_address[1]}/"
    s.shutdown()


@pytest.mark.skipif(not PLAYWRIGHT.exists() or not shutil.which("node"), reason="Playwright fehlt")
@pytest.mark.skipif(not AXE.exists(), reason="axe-core fehlt (npm ci in engine/tests/playwright)")
def test_hauptansichten_ohne_axe_verstoesse(basis):
    aus = subprocess.run(["node", str(Path(__file__).parent / "seiten_axe.mjs"), str(PLAYWRIGHT), basis, str(AXE)],
                         capture_output=True, text=True, timeout=600, env={**os.environ, "RH_BROWSER": "chromium"})
    assert aus.returncode == 0, aus.stderr[-2000:]
    e = json.loads(aus.stdout.strip().splitlines()[-1])
    assert e["fehler"] == []
    assert {g[0] for g in e["gesehen"]} == {"light", "dark"}
    offen = [v for v in e["verstoesse"] if not ist_anmerken_ausnahme(v)]
    # Gleiche Befunde (Regel, Knoten) aus mehreren Ansichten und Farbschemas werden zusammengefasst, damit die Meldung lesbar bleibt
    kurz = {}
    for v in offen:
        for k in v["knoten"]:
            kurz.setdefault((v["regel"], v["wirkung"], k[:230]), set()).add(f'{v["schema"]}/{v["breite"]}/{v["ansicht"]}')
    zeilen = [f"{r} ({w}) {k}  ← {len(a)}x z. B. {sorted(a)[0]}" for (r, w, k), a in sorted(kurz.items())]
    assert not zeilen, "\n" + "\n".join(zeilen)
