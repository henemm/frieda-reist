---
entity_id: ci-apt-ausweichen-755
type: bugfix
created: 2026-12-02
updated: 2026-12-02
status: draft
workflow: fix-755-apt-ci
---

# CI: Systempakete im Schritt „Python-Pakete“ mit Wiederholung und Ausweichen auf den Paket-Cache (#755)

Grundlage: `docs/context/fix-755-apt-ci.md` (Kontext und Analyse).

## Approval

- [ ] Approved

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Nur CI-Konfiguration und ein Hilfsskript; berührt den Kern aus ADR-0001 nicht, kein Produkt-, Nutzer- oder Instanzbezug.

## Purpose

Am 1.12.2026 wurde die Pflichtprüfung `tests (leer)` auf `main` rot, obwohl kein Test fehlschlug: Im Schritt „Python-Pakete“ konnte `apt-get install libcairo2 nginx-core` den Ubuntu-Spiegel nicht erreichen (`Connection failed`, Exit 100). Der Schritt versucht es nur einmal und kennt kein Ausweichen. Ein kurzer Spiegelausfall soll die Pflichtprüfung nicht mehr rot machen; ein dauerhafter Ausfall bleibt rot, mit klarer Meldung.

## Source

- **File:** `.github/workflows/tests.yml`
- **Schritte:** „Python-Pakete“, „Playwright und Browser (feste Version …)“
- **Neu:** `.github/ci/pakete-aus-cache.sh`

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| Ubuntu-Spiegel (apt) | extern | Quelle der Systempakete; Ausfall ist der Anlass |
| Schritt „Paket-Cache laden“ (`id: apt-cache`) | CI-Schritt | liefert `~/apt-pakete` und `cache-hit` |
| Schritt „Browser-Cache“ (`id: browser-cache`) | CI-Schritt | Treffer-Bedingung für das Ausweichen im Playwright-Schritt (bleibt) |
| Schritt „apt-Zeitgrenzen“ | CI-Schritt | apt-Optionen (#356, #390, #496), bleibt unverändert |
| Ausweichen aus #523 | bestehender Inline-Code | wird in das Skript verschoben |
| `engine/tests/test_ci_workflow.py` | Test | liest `tests.yml` und prüft das Skript |
| `engine/tests/test_betrieb.py` | Test | braucht `nginx`; `libcairo2` für die Bildverarbeitung |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `.github/ci/pakete-aus-cache.sh` | CREATE | Ausweichen aus #523 als Skript (ausführbar) |
| `.github/workflows/tests.yml` | MODIFY | „Python-Pakete“: zwei Versuche mit Pause, dann Ausweichen oder Fehler; Playwright-Schritt ruft das Skript |
| `engine/tests/test_ci_workflow.py` | MODIFY | Tests für Wiederholung, Ausweichen, Skript (Struktur und Verhalten) |

### Estimated Changes

- Files: 3
- LoC: +50/-15 bis +80/-15 (Skript ca. 20, Workflow ca. 20, Tests ca. 40)

### Nicht im Scope

- Ruleset von `main`, Pflichtprüfungen, Gate-Konfiguration, Job-Grenze `timeout-minutes: 40`.
- Ausweichen ohne Cache-Treffer (dann bleibt nur die Wiederholung).
- Instanzen, `betrieb/`, Engine, Texte für Nutzer.
- Neue Fremd-Actions, eigener Paketspiegel.

## Implementation Details

1. **Skript `.github/ci/pakete-aus-cache.sh`** (Bash, `set -u`, ausführbar): beendet ein laufendes `apt-get` (`sudo pkill -x apt-get || true`, kurze Pause), sammelt aus `~/apt-pakete/*.deb` nur die Pakete, die `dpkg -s "$(dpkg-deb -f <datei> Package)"` noch nicht als installiert meldet, und übergibt deren Dateipfade an `sudo apt-get install -y -q --no-download --no-install-recommends`. Ein installiertes Paket wird nie auf die Cache-Fassung herabgestuft. Exit 0, wenn nichts fehlt oder die Installation gelingt; Exit ungleich 0, wenn der Ordner keine `.deb` enthält oder die Installation scheitert. Pfade, nicht Paketnamen, weil nach `apt-get update` eine neuere Fassung Kandidat ist und apt sonst trotz `--no-download` laden will (Analyse).
2. **Schritt „Python-Pakete“:** zwei Versuche aus `apt-get update -q` und `apt-get install -y -q libcairo2 nginx-core` (Kommentar zu nginx bleibt), dazwischen eine Pause. Scheitern beide und ist `steps.apt-cache.outputs.cache-hit == 'true'`, ruft der Schritt das Skript auf und gibt bei Erfolg `::warning::` aus (Spiegel antwortet nicht, Pakete aus dem Paket-Cache). Sonst `::error::` mit Hinweis (Spiegel antwortet nicht, kein Paket-Cache vorhanden) und `exit 1`. `pip install -r engine/requirements.txt` läuft unverändert danach.
3. **Playwright-Schritt:** der Inline-Block des Ausweichens (Zeilen für `pkill`, `fehlend`, `dpkg`, `apt-get install --no-download`) wird durch den Aufruf des Skripts ersetzt; Bedingung (Treffer im Browser-Cache), Warnung und Fehlermeldung bleiben, Verhalten unverändert.
4. **Quelle nur einmal:** die Kernzeile `--no-download --no-install-recommends` steht nur noch im Skript, nicht in `tests.yml`.

## Expected Behavior

- **Input:** CI-Lauf (`push` auf `main`, `pull_request`), beide Matrix-Jobs.
- **Normalfall:** erster Versuch gelingt, Ablauf wie bisher.
- **Spiegel kurz gestört:** zweiter Versuch gelingt, Warnung nicht nötig.
- **Spiegel gestört, Cache-Treffer:** Pakete kommen aus `~/apt-pakete`, Warnung im Lauf, Job grün.
- **Spiegel gestört, kein Cache-Treffer:** Job rot mit `::error::` und klarer Meldung.
- **Side effects:** keine; Cache-Einträge unverändert.

## Test Plan

### Automated Tests (TDD RED)

In `engine/tests/test_ci_workflow.py`:

- [ ] Test 1 (`test_python_pakete_wiederholt_apt`): GIVEN `tests.yml` / WHEN der Schritt „Python-Pakete“ gelesen wird / THEN enthält sein `run` zwei Versuche (Schleife) mit `apt-get update` und `apt-get install` samt Pause, und `pip install` steht nach der Schleife.
- [ ] Test 2 (`test_python_pakete_weicht_auf_cache_aus`): GIVEN derselbe Schritt / THEN ruft er bei `steps.apt-cache.outputs.cache-hit` `pakete-aus-cache.sh` auf, gibt `::warning::` aus, und ohne Treffer `::error::` mit `exit 1`.
- [ ] Test 3 (`test_playwright_nutzt_skript`): GIVEN der Playwright-Schritt / THEN ruft er `pakete-aus-cache.sh` auf und enthält die Kernzeile `--no-download` nicht mehr inline (ersetzt die Prüfung aus #523).
- [ ] Test 4 (`test_skript_vorhanden_und_ausfuehrbar`): GIVEN das Repo / THEN existiert `.github/ci/pakete-aus-cache.sh`, hat das Ausführbit und enthält `--no-download --no-install-recommends`.
- [ ] Test 5 (`test_skript_verhalten_mit_attrappen`): GIVEN Attrappen für `sudo`, `apt-get`, `dpkg`, `dpkg-deb`, `pkill` im `PATH` und ein `HOME` mit `~/apt-pakete` / WHEN das Skript läuft / THEN werden nur die nicht installierten `.deb` als Pfade an `apt-get install` übergeben, installierte nicht (Exit 0); bei nichts Fehlendem kein Installationsaufruf (Exit 0); bei leerem Ordner Exit ungleich 0; bei fehlschlagendem `apt-get` Exit ungleich 0.
- [ ] Test 6 (`test_unveraendert_wichtiges`): GIVEN `tests.yml` / THEN bleiben Job-Grenze `timeout-minutes: 40`, Schlusschritt „Browser-Prüfung darf nicht übersprungen worden sein“, der Schritt „apt-Zeitgrenzen“ und alle `uses:` von `actions/` (Regressionsschutz).

Tests 1 bis 5 sind vor der Umsetzung rot, Test 6 grün. Bestehende Tests aus #356, #390, #496 bleiben grün.

## Acceptance Criteria

- **AC-1:** Given `tests.yml` / When „Python-Pakete“ gelesen wird / Then versucht der Schritt `apt-get update` und `install` höchstens zweimal mit Pause (Test 1).
- **AC-2:** Given beide Versuche scheitern und der Paket-Cache hatte einen Treffer / When der Schritt weiterläuft / Then installiert `.github/ci/pakete-aus-cache.sh` die fehlenden Pakete aus `~/apt-pakete`, der Lauf zeigt `::warning::` und bleibt grün (Test 2, 5).
- **AC-3:** Given beide Versuche scheitern ohne Cache-Treffer oder das Skript scheitert / When der Schritt endet / Then ist er rot mit `::error::` und `exit 1`; der Fehler wird nicht verdeckt (Test 2, 5).
- **AC-4:** Given das Skript / When es mit Attrappen läuft / Then übergibt es nur noch nicht installierte `.deb` als Pfade mit `--no-download --no-install-recommends`, stuft nie herab und endet bei leerem Ordner mit Exit ungleich 0 (Test 4, 5).
- **AC-5:** Given der Playwright-Schritt / When er gelesen wird / Then nutzt er dasselbe Skript statt Inline-Code, sein Verhalten bleibt unverändert (Test 3).
- **AC-6:** Given die geänderte Workflow-Datei / When sie mit der alten verglichen wird / Then bleiben Job-Grenze (40 Min.), Pflichtprüfungen, Matrix, Schlusschritt und Gate-Konfiguration unverändert (Test 6).
- **AC-7:** Given der PR-Branch / When die CI läuft / Then sind `tests (leer)`, `tests (instanz)` und `gitleaks` grün, und `engine/.venv/bin/python -m pytest -q engine/tests` ist grün ohne echte Reisen.

## Risks

- **Pflichtprüfung für `main`:** ein Fehler im Ablauf blockiert jede Auslieferung. Gegenmaßnahme: Fehler zeigt sich im eigenen PR-Lauf; Verhaltenstest des Skripts mit Attrappen.
- **Ausweichen nur mit Cache-Treffer:** nach einem Playwright-Update (neuer Schlüssel) gibt es keinen Treffer; dann nur Wiederholung, bei Ausfall rot mit klarer Meldung. Bekannte Grenze.
- **Ausweichen installiert alle fehlenden Cache-Pakete** (auch die für Browser), was der Playwright-Schritt sonst ohnehin täte.
- **Ausweichen nur in der CI prüfbar:** ein echter Spiegelausfall lässt sich nicht erzwingen; Absicherung durch Attrappen-Test.
- **Ausführbit im Git:** Test 4 prüft es, damit das Skript im Runner startet.

## Definition of Done

- [ ] AC-1 bis AC-6 durch Test 1 bis 6 belegt
- [ ] PR-Lauf beider Matrix-Jobs grün, Pflichtprüfungen grün
- [ ] Vorspulen auf `main` über den normalen Weg (`git push origin HEAD:main`), Ruleset unberührt
- [ ] Issue #755 erst nach grünem Lauf auf `main` schließen

## Changelog

- 2026-12-02: Initiale Spec (#755)
