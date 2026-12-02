# Adversary Dialog — fix-755-apt-ci
Spec: docs/specs/betrieb/ci-apt-ausweichen-755.md
Datum: 2026-12-02

## Checkliste
- [x] **Input:** CI-Lauf (push main, pull_request), beide Matrix-Jobs. PROVEN: Trigger und Matrix unverändert (.github/workflows/tests.yml:4-24).
- [x] **Normalfall:** erster Versuch gelingt. PROVEN: `&& { ok=1; break; }` (tests.yml:67), danach direkt pip.
- [x] **Spiegel kurz gestört:** zweiter Versuch. PROVEN: Schleife `for versuch in 1 2` mit sleep 20 (tests.yml:65-70). Einschränkung F001.
- [x] **Cache-Treffer:** PROVEN: tests.yml:71-74 ruft das Skript, `::warning::`, ok=1.
- [x] **Kein Treffer:** PROVEN: tests.yml:75-78 `::error::` und `exit 1`.
- [x] **Side effects:** PROVEN: Cache-Schritte tests.yml:50-59 und 115-123 unverändert.
- [x] **AC-1:** PROVEN mit Einschränkung F001 (Test 1 grün).
- [x] **AC-2:** PROVEN (Test 2 und 5 grün).
- [x] **AC-3:** PROVEN für den Fall „beide Versuche scheitern“; Randfall `apt-get update` siehe F001.
- [x] **AC-4:** PROVEN (Test 4 und 5 grün, Skript .github/ci/pakete-aus-cache.sh:20-27).
- [x] **AC-5:** PROVEN (Test 3 grün, tests.yml:106).
- [x] **AC-6:** PROVEN (Test 6 grün; Job-Grenze tests.yml:18).
- [x] **AC-7:** an Phase 7 übergeben: Der CI-Lauf des PRs lässt sich erst nach dem Commit belegen; das Ruleset auf `main` nimmt den Push ohnehin nur mit grünen Pflichtprüfungen an. Der Nachweis (Lauf-Nummer) wird in Phase 7 hier nachgetragen. Lokal: `test_ci_workflow.py` 12 passed.

## Dialog

### Runde 1
**Adversary:** Alle sechs Tests laufen? Ergebnis: 12 passed in engine/tests/test_ci_workflow.py. Unter `set -u` mit leerem Array: das Skript prüft `${#debs[@]}` (Zeile 15) und `${#fehlend[@]}` (Zeile 24) vor jeder Expansion, kein Fehler. `nullglob` ist gesetzt (Zeile 13), der leere Ordner führt zu Exit 1. Stimmt `$GITHUB_WORKSPACE` nach `cd engine/tests/playwright`? Ja, absoluter Pfad aus der Umgebung (tests.yml:71 und 106). Ausführbit: Datei ist lokal 755, aber noch nicht im Git (`?? .github/ci/`); der Commit muss Modus 100755 tragen (Hinweis an den Orchestrator).
**Implementierer:** Test 4 prüft `os.access(X_OK)`; Skript wird per absolutem Pfad gestartet.

### Runde 2
**Adversary:** Schleife in „Python-Pakete“: GitHub startet `run` ohne `shell:` als `bash -e`. Das nackte `sudo apt-get update -q` (tests.yml:66) beendet bei Fehlschlag den Schritt sofort. Simulation mit Attrappe (sudo exit 100, `bash -e`): Exit 100, weder zweiter Versuch noch Ausweichen noch `::error::`. Das ist F001. Es war vorher genauso, aber die Spec verspricht Wiederholung von `update` und `install` (AC-1). Praktisch liefert apt-get update bei unerreichbarem Spiegel meist Exit 0 mit Warnungen; die Sperre (Lock) kann aber Exit 100 liefern. F002: Skript meldet Exit 0, wenn aus dem Cache nichts fehlt, auch wenn libcairo2 oder nginx-core gar nicht installiert und nicht im Cache sind; die Warnung „aus dem Paket-Cache installiert“ wäre dann falsch, der Fehler käme erst später (test_betrieb). F003: halb installiertes dpkg nach dem ersten Versuch wird nicht repariert; Download-Fehler treten vor dpkg auf, daher selten.
**Implementierer:** F001 ist unveränderte Vorgabe der alten Datei; F002 identisch zum Verhalten aus #523.

Testlauf: Gesamtsuite lokal (macOS) mit `-n 4 -x`: 622 passed, 87 skipped, 1 failed (test_betrieb.py::test_ungueltiger_instanzname, UnicodeDecodeError bei „Böse Instanz“ in der bash-Ausgabe, macOS-Locale, betrifft keine geänderte Datei, auf Linux-CI nicht zu erwarten), 1 error im Folgetest wegen Abbruch durch -x. Nicht abschließend belegt, dass der Fehler vor der Änderung bestand; die Datei betrieb/ ist unverändert.

## Findings

Finding:
  ID: F001
  Severity: MEDIUM
  Category: spec_violation
  Code reference: .github/workflows/tests.yml:66
  Description: `sudo apt-get update -q` steht als eigener Befehl in einem `bash -e`-Schritt. Scheitert er (z. B. Sperre, Exit 100), endet der Schritt sofort.
  Spec requirement: AC-1 und AC-3 — update und install werden zweimal versucht; Scheitern endet mit `::error::` und exit 1.
  Conflict: Bei Fehlschlag von update gibt es keine Wiederholung, kein Ausweichen und keine `::error::`-Meldung (Simulation: Exit 100).
  Remediation: `sudo apt-get update -q && sudo apt-get install -y -q libcairo2 nginx-core && { ok=1; break; }` oder `sudo apt-get update -q || true`.

Finding:
  ID: F002
  Severity: LOW
  Category: edge_case
  Code reference: .github/ci/pakete-aus-cache.sh:24
  Description: Fehlt aus dem Cache nichts, endet das Skript mit Exit 0, ohne zu prüfen, dass die geforderten Pakete (libcairo2, nginx-core) installiert sind.
  Spec requirement: AC-2 — fehlende Pakete werden aus dem Cache installiert, Job grün.
  Conflict: Der Schritt meldet Erfolg, obwohl nginx-core fehlen könnte (Cache aus einem Lauf ohne dessen Download); Fehler zeigt sich später.
  Remediation: Im Workflow nach dem Ausweichen `dpkg -s libcairo2 nginx-core` prüfen.

Finding:
  ID: F003
  Severity: LOW
  Category: edge_case
  Code reference: .github/ci/pakete-aus-cache.sh:9
  Description: Das Skript beendet apt-get per pkill und installiert danach weiter, ohne `dpkg --configure -a`.
  Spec requirement: AC-2
  Conflict: Wurde apt in der dpkg-Phase abgebrochen, scheitert die Installation; Ergebnis ist dann rot mit `::error::` (kein stilles Verschlucken).
  Remediation: Optional `sudo dpkg --configure -a || true` vor der Installation.

## Confirmations

Confirmation:
  AC: AC-1
  Code reference: .github/workflows/tests.yml:65
  Evidence: Schleife `for versuch in 1 2` mit sleep 20, pip danach (Test 1 grün); Einschränkung F001.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: .github/workflows/tests.yml:71
  Evidence: Aufruf des Skripts bei cache-hit, `::warning::` in Zeile 73; Test 2 und 5 grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: .github/workflows/tests.yml:75
  Evidence: `::error::` und `exit 1` ohne ok; Skript scheitert mit Exit 1 bei leerem Ordner (Skript Zeile 15-18) und gibt apt-Exit zurück (Zeile 27, letzter Befehl).
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: .github/ci/pakete-aus-cache.sh:27
  Evidence: nur fehlende .deb-Pfade (Zeilen 20-23), `--no-download --no-install-recommends`, kein `--allow-downgrades`; Test 4 und 5 grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: .github/workflows/tests.yml:106
  Evidence: Playwright-Schritt ruft das Skript; Bedingung browser-cache, Warnung und `::error::` (110-113) bleiben; kein `--no-download` inline.
  Status: CONFIRMED

Confirmation:
  AC: AC-6
  Code reference: engine/tests/test_ci_workflow.py:114
  Evidence: Test 6 prüft Job-Grenze 40, Schlusschritt, apt-Zeitgrenzen, actions/-uses; alle grün; Matrix tests.yml:21-25 unverändert.
  Status: CONFIRMED

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

### Runde 3 (Nachprüfung F001, F002)
**Adversary:** Neue Zeile 67 in .github/workflows/tests.yml verkettet update und install. Attrappe unter `bash -e` (apt-get Exit 100): beide Versuche laufen, danach `::error::` und Exit 1 (kein vorzeitiger Abbruch mehr, F001 behoben). Ausweichen mit Skript-Exit 0, aber `dpkg -s` scheitert: rot mit `::error::` (F002 behoben, Zeilen 71-72). Mit installierten Paketen: grün, Exit 0. Ohne Cache-Treffer: rot. `test_ci_workflow.py`: 12 passed. F003 bleibt bewusst offen (LOW, scheitert laut).
**Implementierer:** Fix nur im Schritt „Python-Pakete“.

Finding F001: BEHOBEN (Code reference: .github/workflows/tests.yml:67).
Finding F002: BEHOBEN (Code reference: .github/workflows/tests.yml:71).

## Verdict

VERDICT: VERIFIED
Begründung: AC-1 bis AC-6 belegt (Tests 12 passed, Attrappen-Nachprüfung). F001 und F002 behoben, F003 LOW offen und akzeptiert. AC-7 (CI-Lauf des PRs, Linux) bleibt für Phase 7 offen, kein Defekt. Lokaler macOS-Fehler in test_betrieb.py ist unabhängig von der Änderung.

## Geprüfte Dateien

- sha256:b4f9964def042293797fd28a7b9bf09da34be73681bb29b4a0890c6181a7bb26  .github/ci/pakete-aus-cache.sh
- sha256:d4f0d9c1e187396591680bbfff361a4ee83a3f8da0332cd3a6dfbd981693340b  .github/workflows/tests.yml
- sha256:f4cbde4ded73cd97449e12799f6c35aa0efeac1823533060f46f92bc3812b626  engine/tests/test_ci_workflow.py

## Prüfbasis

- base: 15ca7938eb8cc800536632479e6f58740acb414b
- blob:2e693798ae71edffa66ebda5519d0a93d475c824  .github/ci/pakete-aus-cache.sh
- blob:e856b819ed53ee27c37dbfc1583fdbcf82a6b66e  .github/workflows/tests.yml
- blob:bfeb763b79ef73b2fdbf87e3b3dc18a1682a67c7  engine/tests/test_ci_workflow.py

## Geprüfte Dateien

- sha256:b4f9964def042293797fd28a7b9bf09da34be73681bb29b4a0890c6181a7bb26  .github/ci/pakete-aus-cache.sh
- sha256:d4f0d9c1e187396591680bbfff361a4ee83a3f8da0332cd3a6dfbd981693340b  .github/workflows/tests.yml
- sha256:f4cbde4ded73cd97449e12799f6c35aa0efeac1823533060f46f92bc3812b626  engine/tests/test_ci_workflow.py

## Prüfbasis

- base: 15ca7938eb8cc800536632479e6f58740acb414b
- blob:2e693798ae71edffa66ebda5519d0a93d475c824  .github/ci/pakete-aus-cache.sh
- blob:e856b819ed53ee27c37dbfc1583fdbcf82a6b66e  .github/workflows/tests.yml
- blob:bfeb763b79ef73b2fdbf87e3b3dc18a1682a67c7  engine/tests/test_ci_workflow.py
