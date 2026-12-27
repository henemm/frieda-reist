"""#779: Keine Seite von Frieda lässt sich in einen fremden Rahmen einbetten (frame-ancestors 'none' in der Kopfzeile,
nicht nur im Meta-Tag, den Browser dafür ignorieren). Geprüft für jede Seitenart: Reiseseiten (nginx-Baustein), die Dienste
(Konto, Anmeldung, Infoseiten, Dateien, Fehlerseiten). Eingebettet wird nirgends: kein <iframe> in Vorlage und Seiten."""
import http.client
import re
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import konnektor  # noqa: E402
import rueckmeldungen  # noqa: E402

WURZEL = Path(__file__).resolve().parents[2]
VORLAGEN = WURZEL / "betrieb" / "vorlagen"


def _kopf(klasse, methode, pfad):
    server = ThreadingHTTPServer(("127.0.0.1", 0), klasse)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        c = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=10)
        c.request(methode, pfad)
        r = c.getresponse()
        r.read()
        return r.status, {k.lower(): v for k, v in r.getheaders()}
    finally:
        server.shutdown()
        server.server_close()


def _schutz(kopf):
    csp = [v for k, v in kopf.items() if k == "content-security-policy"]
    return any("frame-ancestors 'none'" in v for v in csp) and kopf.get("x-frame-options") == "DENY"


@pytest.mark.parametrize("modul", [konnektor, rueckmeldungen])
@pytest.mark.parametrize("methode,pfad", [("OPTIONS", "/x"), ("GET", "/konto"), ("GET", "/anmelden"), ("GET", "/info/"),
                                           ("GET", "/gibt-es-nicht"), ("GET", "/hochladen/zzz")])
def test_dienste_senden_den_schutz_auf_jeder_antwort(modul, methode, pfad):
    status, kopf = _kopf(modul.Dienst, methode, pfad)
    assert status >= 200
    assert _schutz(kopf), (modul.__name__, methode, pfad, status, kopf)


def test_reiseseite_bekommt_den_schutz_in_der_kopfzeile_von_nginx():
    text = (VORLAGEN / "nginx-reise.conf").read_text(encoding="utf-8")
    seite = text.split("# Belege zu Buchungen")[0]
    assert re.search(r'add_header Content-Security-Policy "frame-ancestors \'none\'" always;', seite)
    assert 'add_header X-Frame-Options "DENY" always;' in seite
    assert "SAMEORIGIN" not in text


def test_nirgends_wird_frieda_selbst_eingebettet():
    """Grundlage der Ausnahmefreiheit: kein <iframe> in Vorlage, Seiten und Diensten."""
    for p in [WURZEL / "engine" / "vorlage.html", *(WURZEL / "engine").glob("*.py")]:
        assert not re.search(r"<iframe", p.read_text(encoding="utf-8")), p.name
