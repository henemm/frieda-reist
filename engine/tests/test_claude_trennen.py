"""Claude-Verbindungen einzeln sehen und trennen (#782, PWA-19). Alle Beispiele sind erfunden.

Eine Verbindung ist eine Familie von Tokens; Trennen beendet genau diese Familie dieses Kontos. Geprüft über den echten
Ablauf der Anmeldung (Code mit PKCE, Token, Erneuerung) und die echte Kontoseite."""
import json
import os
import shutil
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import konten  # noqa: E402
from playwright_pfad import PLAYWRIGHT  # noqa: E402
from test_anmeldung import BASIS, abruf, anmelden, welt  # noqa: E402,F401  (welt: Fixture)
from test_konnektor import (ALT_ORGANISATOR, GAST, KARL as KARL_KURZ, dienst, rpc, schreibweg,  # noqa: E402,F401
                            seiten)
from test_oauth import IDA, KARL, mcp, token, verbinden  # noqa: E402

BEN = "ben@beispiel.invalid"


def abo(n):
    return {"endpoint": f"https://push.beispiel.invalid/geraet-{n}", "keys": {"p256dh": "B" * 87, "auth": "A" * 22}}


def zwei_verbindungen(u, email=KARL, name="Karl"):
    """Zwei Claude-Verbindungen derselben Person. -> (konto, [(tokens, client_id), …])"""
    a = verbinden(u, email, name)
    b = verbinden(u, email)
    return konten.konto_per_email(email), [a, b]


def trennen_per_seite(u, sitzung, verbindung):
    return abruf(f"{u.kurl}/konto", "POST", {"aktion": "claude_trennen", "verbindung": verbindung}, cookie=sitzung)


# ---------- AC-1: eine von zwei Verbindungen trennen ----------

def test_eine_verbindung_trennen_die_andere_arbeitet_weiter(welt):
    u = welt()
    k, [(t1, c1), (t2, c2)] = zwei_verbindungen(u)
    liste = konten.claude_verbindungen(k["id"])
    assert len(liste) == 2 and len({v["id"] for v in liste}) == 2, liste
    # Welche Zeile zu welcher Verbindung gehört, zeigt erst das Trennen: genau eine wird abgewiesen.
    getrennt = liste[0]
    assert konten.claude_trennen(k["id"], getrennt["id"]) is True
    abgewiesen = [mcp(u, t["access_token"], "ping")[0] for t in (t1, t2)]
    assert sorted(abgewiesen) == [200, 401], abgewiesen
    weg, bleibt = ((t1, c1), (t2, c2)) if abgewiesen[0] == 401 else ((t2, c2), (t1, c1))
    # Der Refresh-Token der getrennten Verbindung wird beim Erneuern abgelehnt
    s, f = token(u, grant_type="refresh_token", refresh_token=weg[0]["refresh_token"], client_id=weg[1])
    assert s == 400 and f == {"error": "invalid_grant"}
    # Die andere erneuert sich und arbeitet weiter
    s, neu = token(u, grant_type="refresh_token", refresh_token=bleibt[0]["refresh_token"], client_id=bleibt[1])
    assert s == 200, neu
    assert mcp(u, neu["access_token"], "ping")[0] == 200
    assert [v["id"] for v in konten.claude_verbindungen(k["id"])] == [v["id"] for v in liste if v is not getrennt]
    # Zweites Trennen derselben Kennung: gibt es nicht mehr
    assert konten.claude_trennen(k["id"], getrennt["id"]) is False


# ---------- AC-2: Liste und Seite ----------

def test_liste_nennt_name_seit_und_zuletzt(welt):
    u = welt()
    k, [(t1, _), _] = zwei_verbindungen(u)
    assert mcp(u, t1["access_token"], "ping")[0] == 200
    liste = konten.claude_verbindungen(k["id"])
    for v in liste:
        assert v["name"] == "Claude" and v["seit"] and v["zuletzt"], v


def test_verbindung_von_vor_dem_update_steht_in_der_liste(welt):
    """Ältere Verbindungen: kein Code mehr da, keine Benutzung gemerkt. Sie steht trotzdem in der Liste, mit Datum."""
    u = welt()
    t, cid = verbinden(u, KARL, "Karl")
    k = konten.konto_per_email(KARL)
    with closing(konten.db()) as v, v:
        v.execute("DELETE FROM oauth_codes WHERE konto = ?", (k["id"],))
        v.execute("UPDATE oauth_tokens SET benutzt = NULL WHERE konto = ?", (k["id"],))
    liste = konten.claude_verbindungen(k["id"])
    assert len(liste) == 1 and liste[0]["seit"] and liste[0]["name"] == "Claude", liste
    assert mcp(u, t["access_token"], "ping")[0] == 200          # läuft ohne neue Anmeldung weiter
    s, _ = token(u, grant_type="refresh_token", refresh_token=t["refresh_token"], client_id=cid)
    assert s == 200


def test_kontoseite_zeigt_verbindungen_vor_den_geraeten(welt):
    u = welt()
    zwei_verbindungen(u)
    sitzung, _ = anmelden(u, KARL)
    s, _, t = abruf(f"{u.kurl}/konto", cookie=sitzung)
    assert s == 200
    assert "Claude-Verbindungen" in t and t.index("Claude-Verbindungen") < t.index("Angemeldete Geräte")
    assert t.count('value="claude_trennen"') == 2
    assert t.count("verbunden seit") == 2 and t.count("zuletzt benutzt") == 2 and ">Trennen<" in t


def test_kontoseite_ohne_verbindung_verweist_auf_verbinden(welt):
    u = welt()
    sitzung, _ = anmelden(u, KARL, "Karl")
    t = abruf(f"{u.kurl}/konto", cookie=sitzung)[2]
    assert "Claude-Verbindungen" in t and 'value="claude_trennen"' not in t
    zeile = t[t.index("Claude-Verbindungen"):t.index("Angemeldete Geräte")]
    assert "Mit Claude verbinden" in zeile, zeile


def test_trennen_ueber_die_seite(welt):
    u = welt()
    k, [(t1, _), (t2, _)] = zwei_verbindungen(u)
    sitzung, _ = anmelden(u, KARL)
    kennung = konten.claude_verbindungen(k["id"])[0]["id"]
    s, _, t = trennen_per_seite(u, sitzung, kennung)
    assert s == 200 and "ist getrennt" in t and "Neu verbinden geht jederzeit" in t
    assert t.count('value="claude_trennen"') == 1
    assert sorted(mcp(u, x["access_token"], "ping")[0] for x in (t1, t2)) == [200, 401]
    # noch einmal dieselbe Kennung: nichts geändert, ein Satz dazu
    s, _, t = trennen_per_seite(u, sitzung, kennung)
    assert s == 200 and "Diese Verbindung gibt es nicht mehr." in t
    assert len(konten.claude_verbindungen(k["id"])) == 1


# ---------- AC-3: niemand sieht oder trennt fremde Verbindungen ----------

def test_fremde_verbindung_weder_sehen_noch_trennen(welt):
    u = welt()
    ka, [(ta, ca), _] = zwei_verbindungen(u, KARL, "Karl")
    verbinden(u, BEN, "Ben")
    kb = konten.konto_per_email(BEN)
    fremd = [v["id"] for v in konten.claude_verbindungen(ka["id"])]
    eigen = [v["id"] for v in konten.claude_verbindungen(kb["id"])]
    assert len(eigen) == 1 and not set(fremd) & set(eigen)
    sitzung_b, _ = anmelden(u, BEN)
    t = abruf(f"{u.kurl}/konto", cookie=sitzung_b)[2]
    assert t.count('value="claude_trennen"') == 1 and not any(f in t for f in fremd)
    # Ben schickt die Kennung einer Verbindung von Karl: nichts ändert sich
    for f in fremd:
        assert konten.claude_trennen(kb["id"], f) is False
        s, _, t = trennen_per_seite(u, sitzung_b, f)
        assert s == 200 and "Diese Verbindung gibt es nicht mehr." in t
    assert sorted(v["id"] for v in konten.claude_verbindungen(ka["id"])) == sorted(fremd)
    assert mcp(u, ta["access_token"], "ping")[0] == 200
    assert token(u, grant_type="refresh_token", refresh_token=ta["refresh_token"], client_id=ca)[0] == 200
    # Ohne Anmeldung gibt es kein Trennen
    s, h, _ = abruf(f"{u.kurl}/konto", "POST", {"aktion": "claude_trennen", "verbindung": fremd[0]})
    assert s in (302, 303, 401, 403)
    assert len(konten.claude_verbindungen(ka["id"])) == 2


# ---------- AC-4: Geräte und Mitteilungen bleiben; „Überall abmelden“ wie bisher ----------

def test_trennen_laesst_geraete_und_mitteilungen(welt):
    u = welt()
    k, _ = zwei_verbindungen(u)
    sitzung, _ = anmelden(u, KARL)
    konten.push_abo_speichern(k["id"], abo(1), "beispielreise", "", "geraet-karl-1", "Europe/Berlin")
    geraete, abos = len(konten.geraete(k["id"])), len(konten.push_abos(k["id"]))
    assert geraete >= 1 and abos == 1
    trennen_per_seite(u, sitzung, konten.claude_verbindungen(k["id"])[0]["id"])
    assert len(konten.geraete(k["id"])) == geraete and len(konten.push_abos(k["id"])) == abos
    assert abruf(f"{u.kurl}/konto", cookie=sitzung)[0] == 200    # die Sitzung gilt weiter


def test_ueberall_abmelden_trennt_alle_verbindungen(welt):
    u = welt()
    k, verb = zwei_verbindungen(u)
    konten.alle_abmelden(k["id"])
    assert konten.claude_verbindungen(k["id"]) == [] and konten.geraete(k["id"]) == []
    for t, cid in verb:
        assert mcp(u, t["access_token"], "ping")[0] == 401
        assert token(u, grant_type="refresh_token", refresh_token=t["refresh_token"], client_id=cid)[0] == 400


# ---------- AC-5: neu verbinden ----------

def test_nach_dem_trennen_neu_verbinden(welt):
    u = welt()
    t, _ = verbinden(u, KARL, "Karl")
    k = konten.konto_per_email(KARL)
    alt = konten.claude_verbindungen(k["id"])[0]["id"]
    assert konten.claude_trennen(k["id"], alt) is True
    assert konten.claude_verbindungen(k["id"]) == [] and mcp(u, t["access_token"], "ping")[0] == 401
    t2, _ = verbinden(u, KARL)
    liste = konten.claude_verbindungen(k["id"])
    assert len(liste) == 1 and liste[0]["id"] != alt and mcp(u, t2["access_token"], "ping")[0] == 200


# ---------- AC-6: jedes Werkzeug beider Konnektoren sagt, ob es nur liest ----------

def ohne_angabe(werkzeuge):
    return [w["name"] for w in werkzeuge if not isinstance((w.get("annotations") or {}).get("readOnlyHint"), bool)]


def test_konnektor_frieda_jedes_werkzeug_mit_readonlyhint(welt):
    u = welt()
    for email, name in ((IDA, "Ida"), (KARL, "Karl")):
        t, _ = verbinden(u, email, name)
        s, _, a = mcp(u, t["access_token"], "tools/list")
        assert s == 200 and a["result"]["tools"]
        assert not ohne_angabe(a["result"]["tools"]), ohne_angabe(a["result"]["tools"])


def test_konnektor_der_reise_jedes_werkzeug_mit_readonlyhint(schreibweg):
    basis, _ = schreibweg
    for wer in (ALT_ORGANISATOR, KARL_KURZ, GAST):
        liste = rpc(basis, wer, "tools/list")["tools"]
        assert liste and not ohne_angabe(liste), (wer, ohne_angabe(liste))
        # Was vorher als nur lesend galt, bleibt so; schreibende sagen false
        hinweise = {w["name"]: w["annotations"]["readOnlyHint"] for w in liste}
        assert True in hinweise.values() and (wer == GAST or False in hinweise.values()), hinweise


# ---------- AC-7: im Browser anzeigen und trennen ----------

@pytest.mark.skipif(not PLAYWRIGHT.exists() or not shutil.which("node"), reason="Playwright fehlt")
@pytest.mark.parametrize("browser", ["chromium", "webkit"])
def test_anzeigen_und_trennen_im_browser(welt, browser):
    u = welt()
    k, [(t1, _), (t2, _)] = zwei_verbindungen(u)
    sitzung, _ = anmelden(u, KARL)
    aus = subprocess.run(["node", str(Path(__file__).parent / "seiten_claude_trennen.mjs"), str(PLAYWRIGHT), BASIS,
                          u.kurl, sitzung], capture_output=True, text=True, timeout=120,
                         env={**os.environ, "RH_BROWSER": browser})
    assert aus.returncode == 0, aus.stderr[-2000:]
    e = json.loads(aus.stdout.strip().splitlines()[-1])
    assert not e["fehler"], e
    assert e["vorher"] == {"zeilen": 2, "sichtbar": True}, e
    assert "ist getrennt" in e["hinweis"] and e["nachher"] == {"zeilen": 1, "sichtbar": True}, e
    assert sorted(mcp(u, x["access_token"], "ping")[0] for x in (t1, t2)) == [200, 401]
    assert len(konten.claude_verbindungen(k["id"])) == 1
