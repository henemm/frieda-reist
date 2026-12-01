# Adversary Dialog — fix-737-sw-uebernahme
Spec: docs/specs/betrieb/sw-test-uebernahme-737.md
Datum: 2026-12-01 21:43

## Checkliste
- [x] **AC-1:** Given der neue Stand ohne `bilderVergessen`, mit `skipWaiting`, und ein Abruf der Seite, den der Server bis nach dem Update zurückhält / When der Ablauf mit `uebernahme=True` läuft / Then ist `nachher == 0`, der alte Worker nicht mehr aktiv und kein Worker wartend, in Chromium und WebKit. Derselbe Ablauf ohne `uebernahme` zählt zu früh (`nachher > 0`, mindestens in Chromium); das belegt den Schalter. Test: `engine/tests/test_wackel_654.py::test_sw_uebernahme_bei_laufendem_abruf`
- [x] **AC-2:** Given AC-6 aus #654 (`test_sw_sofortige_uebernahme_rot`) / When er mit `uebernahme=True` läuft / Then bleibt er rot mit dem bisherigen Grund („kein wartender neuer Worker; alter Worker nicht mehr aktiv |“) und wartet jetzt auf die Übernahme, bevor er zählt. Test: `engine/tests/test_wackel_654.py::test_sw_sofortige_uebernahme_rot`
- [x] **AC-3:** Given alle übrigen Aufrufe von `_sw_ablauf` (AC-15 in `test_bilder_eigen.py`, AC-4 und AC-5 und die Fehlerproben in `test_wackel_654.py`) / When sie laufen / Then sind sie unverändert und grün. Ein dauerhaft wartender Worker führt ohne `uebernahme` nicht zum Warten bis zur Frist (AC-4 aus #654 bleibt unter 10 s). Test: `engine/tests/test_bilder_eigen.py`, `engine/tests/test_wackel_654.py` (bestehende Tests)

## Dialog

### Runde 1
**Adversary:** Behauptung: AC-1 bis AC-3 grün. Ich führe selbst aus: `test_wackel_654.py -k "not webkit"` dreimal hintereinander, je 9 passed in rund 18 s (stabil); `test_bilder_eigen.py -k "service_worker and not webkit"` 2 passed; `test_protokolle_ohne_pfade.py` 4 passed. WebKit lokal nicht installiert, die WebKit-Fälle (AC-1 WebKit) sind nur CI und nicht bewiesen. RED-Beleg `test-red-output.txt`: neuer Test mit Chromium `nachher == 2` rot (Commit 0d5b43b), danach grün; die Gegenprobe `test_sw_ohne_uebernahme_zaehlt_zu_frueh` ist grün, belegt also den Schalter (`waiting` gesetzt und `nachher > 0`). AC-4 (dauerhaft abgebrochen) 3,66 s, unter 10 s. Der Durchlauf ohne `uebernahme` bleibt im Skript unverändert (Zeile `z.waiting || z.active !== alt.active`).
**Implementierer:** (nicht gesehen; Kontext isoliert)

### Runde 2
**Adversary:** Randfälle. (a) Übernahme kommt nie: Ad-hoc-Probe (Skript im Scratchpad, nicht ins Repo) mit neuem Stand ohne `skipWaiting`, `uebernahme=True`, Frist 4000 ms: `dauerMs` 4018, `nachher` 2, Zustand `waiting` gesetzt; `_sw_pruefen` ist rot mit klarem Text „Bild noch im Speicher | vorher=2 nachher=2 ...“. Also wartet es bis zur Frist, endet dann klar rot, kein Hängen. (b) Zurückgehaltener Abruf: Handler wartet höchstens `halten`=3 s auf `/__freigabe`, Server ist `ThreadingHTTPServer` (Daemon-Threads), `shutdown()` im `__exit__`; Tests liefen ohne Hänger. (c) Ist der Abruf unterwegs, solange das Update läuft? Das Protokoll „zurückgehalten“ wird beim Eingang der Anfrage vermerkt und belegt nur, dass der Abruf begann, nicht, dass er beim Update noch läuft; indirekt belegt das die Gegenprobe (`waiting` gesetzt). Bei sehr langsamer CI (Anstoß später als 3 s nach dem Abruf) könnte die Gegenprobe wackeln (F001, LOW; die `uebernahme`-Probe bleibt dann grün). (d) Abweichung von der Spec: dort Timer ca. 2 s per Freigabe, umgesetzt ist `halten=3` ohne Timer; die Spec ließ die Wahl offen, kein Verstoß. (e) Argumente: `abruf` leer und `uebernahme` "0" bei allen bisherigen Aufrufen, `_sw_ablauf` reicht beides durch (test_bilder_eigen.py:1626-1634). (f) Pfade: Ausgaben mit `$TMPDIR` und `pytest-of-<benutzer>`, Pfadtest grün; `git status` zeigt keine Änderung durch meine Proben.
**Implementierer:** (nicht gesehen)

### Runde 3
**Adversary:** Nachprüfung der Behebung von F001 (`git diff 0d5b43b -- engine/tests/test_wackel_654.py`): `_uebernahme_bei_laufendem_abruf(..., halten=3)` bekommt den Parameter `halten`; `s.freigabe.set()` kommt erst nach `_sw_ablauf`, also nach dem Zählen; die Gegenprobe ohne `uebernahme` nutzt `halten=30`. Damit läuft der Abruf während des ganzen Ablaufs, F001 ist behoben. Randfälle: Die Freigabe nach dem Ablauf lässt den Handler-Thread sofort enden, `_rot` und der Server-`__exit__` danach unverändert, kein Hänger (Gegenprobe 0,9 s). Die `uebernahme`-Probe nutzt weiter `halten=3` und dauert rund 5 s, weil sie auf das Ende des Abrufs und damit auf die Übernahme wartet; das ist erwartet und liegt weit unter der Frist von 20 s. Erneut `-k "not webkit"` dreimal: je 9 passed (rund 18 s); Pfadtest 4 passed. WebKit weiter nur CI. F002 bleibt LOW und unverändert.
**Implementierer:** F001 behoben (laut Koordinator).

### Findings

Finding:
  ID: F001
  Severity: LOW
  Category: edge_case
  Code reference: engine/tests/test_wackel_654.py:166
  Description: Die Gegenprobe `test_sw_ohne_uebernahme_zaehlt_zu_frueh` setzt voraus, dass der zurückgehaltene Abruf (`halten=3`, Zeile 148) beim Update noch läuft. Unter extremer Last (Anstoß später als 3 s nach dem Abruf) endet der Abruf vorher, `waiting` bleibt leer, die Gegenprobe wird rot.
  Spec requirement: AC-1 — derselbe Ablauf ohne `uebernahme` zählt zu früh
  Conflict: Mögliche neue Wackelstelle in der Gegenprobe (nicht im Hauptnachweis); lokal 3 Läufe grün.
  Remediation: Optional `halten` auf 10 anheben und per `/__freigabe` nach dem Zählen lösen; dann hält der Abruf deterministisch.
  Status: BEHOBEN in Runde 3 (halten=30 für die Gegenprobe, Freigabe erst nach `_sw_ablauf`, test_wackel_654.py:148 und 149).

Finding:
  ID: F002
  Severity: LOW
  Category: edge_case
  Code reference: engine/tests/test_wackel_654.py:149
  Description: Der Protokolleintrag „zurückgehalten“ (test_bilder_eigen.py:1419) belegt nur den Beginn des Abrufs, nicht dass er beim Update läuft.
  Spec requirement: AC-1 — ein Abruf der Seite, den der Server bis nach dem Update zurückhält
  Conflict: Beleg ist schwächer als die Aussage; kein Fehlverhalten.
  Remediation: Optional Zeitstempel von Eingang und Freigabe protokollieren.

### Bestätigungen

Confirmation:
  AC: AC-1
  Code reference: engine/tests/seiten_bilder_eigen.mjs:357
  Evidence: Mit `uebernahme` ist nur `z.active !== alt.active` (zweimal gleich) entschieden; Chromium-Test grün, `nachher == 0`; Gegenprobe ohne Schalter `nachher > 0`. WebKit nur CI.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: engine/tests/test_wackel_654.py:131
  Evidence: `uebernahme=True` gesetzt, Test grün in 3 Läufen, Grund beginnt mit „kein wartender neuer Worker; alter Worker nicht mehr aktiv |“.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: engine/tests/test_bilder_eigen.py:1626
  Evidence: Standardwerte `uebernahme=False, abruf=""` ändern bestehende Aufrufe nicht; AC-15 (2 passed) und die Fehlerproben grün, AC-4 3,66 s. Fall „Übernahme kommt nie“ endet nach der Frist klar rot.
  Status: CONFIRMED

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict

VERDICT: VERIFIED

Tests: 9 passed (Chromium, 3 Läufe), 2 passed (AC-15), 4 passed (Pfadtest), 0 failed. WebKit-Fälle lokal nicht ausgeführt (CI).
Edge cases: geprüft, nur LOW-Hinweise.
Regressions: keine.
Checklist: 3/3 (WebKit-Anteil von AC-1 in der CI).

## Geprüfte Dateien

- sha256:aa57976deeba06eceec05f14fd572971e8e377a01ea2d9ec9f0f727b10b4ffe4  engine/tests/seiten_bilder_eigen.mjs
- sha256:9db5af439d1c4943608248224b767411cb2ef5a48935ebccb81db556d2822c13  engine/tests/test_bilder_eigen.py
- sha256:4086651f03619a9e72891251a840cccbe392936b957a987f698b72dd0da18bdb  engine/tests/test_wackel_654.py

## Prüfbasis

- base: f9da29b61e10a319ddc71c0244c41841f8c53e8d
- blob:f3e74de0b68e4bbdbc1f9ec1d6009b4e56118492  engine/tests/seiten_bilder_eigen.mjs
- blob:2efa8204e5945e0c0eaa9c9ea648b26237203272  engine/tests/test_bilder_eigen.py
- blob:b8c6ad3dc8c6747d4496700e39309d257afb1a35  engine/tests/test_wackel_654.py

## Geprüfte Dateien

- sha256:aa57976deeba06eceec05f14fd572971e8e377a01ea2d9ec9f0f727b10b4ffe4  engine/tests/seiten_bilder_eigen.mjs
- sha256:9db5af439d1c4943608248224b767411cb2ef5a48935ebccb81db556d2822c13  engine/tests/test_bilder_eigen.py
- sha256:e5b82405644870b391e9f7a2bed0a764efaace55a01bfacc9ecbeea6408abed5  engine/tests/test_wackel_654.py

## Prüfbasis

- base: f9da29b61e10a319ddc71c0244c41841f8c53e8d
- blob:f3e74de0b68e4bbdbc1f9ec1d6009b4e56118492  engine/tests/seiten_bilder_eigen.mjs
- blob:2efa8204e5945e0c0eaa9c9ea648b26237203272  engine/tests/test_bilder_eigen.py
- blob:9e2bee0954ad32dc74b65900149cd42b00692880  engine/tests/test_wackel_654.py
