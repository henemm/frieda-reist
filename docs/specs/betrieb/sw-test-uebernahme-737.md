---
entity_id: sw-test-uebernahme-737
type: bugfix
created: 2026-12-01
updated: 2026-12-01
status: draft
workflow: fix-737-sw-uebernahme
---

# Wackeltest `test_sw_sofortige_uebernahme_rot` wartet auf die Übernahme (#737)

Grundlage: `docs/context/fix-737-sw-uebernahme.md` (Ursache, Ansatz, betroffene Dateien). Vorgänger: `docs/specs/betrieb/wackelige-browsertests-654.md`, AC-6.

## Approval

- [ ] Approved

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Es ändert sich nur das Testwerkzeug (Messskript und Testdateien). Produktcode, Grundformen, Bausteine, Reisedaten, Schnittstellen und sichtbare Texte bleiben unberührt. Der Kern (ADR-0001) ist nicht berührt.

## Purpose

Die Gegenprobe AC-6 (`test_sw_sofortige_uebernahme_rot`) schlug in der CI einmal fehl und war beim Wiederholen grün: Das Messskript zählte die Bilder im alten Speicher, bevor der neue Worker übernommen und den Speicher gelöscht hatte. Künftig wartet die Gegenprobe ausdrücklich auf die Übernahme, bevor sie zählt. Ein neuer Nachweis hält dafür die Aktivierung deterministisch zurück, sodass der Fehler jederzeit reproduzierbar ist und der Schalter belegt wird. Alle übrigen Proben verhalten sich unverändert.

## Ursache (im Test belegt)

Ruft der neue Worker `skipWaiting()` auf, aktiviert Chromium ihn trotzdem erst, wenn der alte Worker keine laufenden Ereignisse mehr hat, etwa einen Abruf der eben neu geladenen Seite. Unter Last in der CI dauert das länger als das Fenster, in dem `neuerWorker` zweimal hintereinander denselben Zustand sieht. Dann hält `neuerWorker` „neuer wartet, alter aktiv“ für entschieden. `aufgeraeumt` wartet nur auf den Zustand `activating`; der alte aktive Worker steht auf `activated`, also wird nicht gewartet. Das Skript zählt vor dem Aufräumen durch `activate`: `nachher == vorher == 2` (Lauf 46029053153, Job `tests (instanz)`). Das Produkt ist in Ordnung; `_sw_pruefen` würde diesen Zustand für #582 AC-15 sogar als gültig ansehen. Nur AC-6 erwartet die Übernahme, und das Skript wartet nicht darauf. Ein Fehler von `update()` scheidet aus (`updateFehler` ist leer).

## Source

- **File:** `engine/tests/seiten_bilder_eigen.mjs`, `engine/tests/test_bilder_eigen.py`, `engine/tests/test_wackel_654.py`
- **Identifier:** Art `sw` mit `neuerWorker` und `aufgeraeumt` (Skript); `_sw_ablauf`, `_Server` mit `zurueckhalten` (Python); `test_sw_sofortige_uebernahme_rot`, neuer `test_sw_uebernahme_bei_laufendem_abruf` (Tests)

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `_sw_ablauf`, `_sw_pruefen` | Testhilfe | gemeinsamer Ablauf und Prüfung; ohne die neuen Argumente unverändert |
| `_Server` (`zurueckhalten`, `/__scharf`, `/__freigabe`) | Testhilfe | hält die Antwort eines Pfads zurück (seit #702) |
| Art `sw-laufend` | Skript | Vorbild für das Scharfschalten vor dem Abruf |
| `test_bilder_eigen.py` (AC-15) | Tests | nutzt `_sw_ablauf`; muss unverändert grün bleiben |
| `test_wackel_654.py` (AC-4, AC-5, Fehlerproben) | Tests | nutzen `_sw_ablauf`; müssen unverändert grün bleiben |
| Playwright (Chromium, WebKit) | extern | Browsertests lokal und in der CI |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `engine/tests/seiten_bilder_eigen.mjs` | MODIFY | Art `sw`: optionale Argumente `uebernahme` und `abruf` |
| `engine/tests/test_bilder_eigen.py` | MODIFY | `_sw_ablauf(..., uebernahme=False, abruf=None)` reicht beides durch |
| `engine/tests/test_wackel_654.py` | MODIFY | AC-6 setzt `uebernahme=True`; neuer Nachweis `test_sw_uebernahme_bei_laufendem_abruf` |
| `docs/specs/betrieb/wackelige-browsertests-654.md` | MODIFY | Changelog-Eintrag zu AC-6 mit Verweis hierher |

Dazu Unterlagen unter `docs/` (Kontext, diese Spec). Unverändert bleiben `engine/sw.vorlage.js`, die übrige Engine, Texte, `docs/funktionen/`, `betrieb/` und das Datenformat (kein `nachziehen` nötig).

### Estimated Changes

- Files: 4 (dazu Unterlagen)
- LoC: etwa +60/-3. Grenze ±250.

### Out of Scope

- Produktcode, insbesondere `engine/sw.vorlage.js`.
- Die anderen Wackeltests (#705, #708, #710).
- Eine Aussage über die Dauer der verzögerten Aktivierung in WebKit; geprüft wird nur die Reihenfolge „erst Übernahme, dann zählen“.

## Implementation Details

Die Art `sw` des Messskripts bekommt zwei optionale Argumente. Beide fehlen bei allen bisherigen Aufrufen und lassen das Verhalten unverändert.

- **`uebernahme` („1“):** `neuerWorker` gilt erst als entschieden, wenn ein anderer Worker aktiv ist (`z.active !== alt.active`, zweimal hintereinander gleich, ohne „keine Antwort“). Bis dahin, höchstens bis zur Frist, wird weitergewartet. Ohne den Schalter gilt weiter, dass auch ein dauerhaft wartender Worker nach zweimal gleichem Zustand als entschieden zählt; er führt nicht zum Warten bis zur Frist.
- **`abruf`:** ein Pfad, den die Seite direkt vor dem ersten Anstoß des Updates abruft, ohne auf die Antwort zu warten. Der alte Worker hat damit ein laufendes Ereignis, und die Aktivierung des neuen verzögert sich.

`_sw_ablauf(server, web, neu_web, browser, frist_ms=20000, uebernahme=False, abruf=None)` reicht beides an das Skript durch.

Neuer Nachweis `test_sw_uebernahme_bei_laufendem_abruf[chromium|webkit]`: Aufbau wie AC-6 (neuer Stand ohne `bilderVergessen`, mit `skipWaiting` im `install`), mit `uebernahme=True`. Der Testserver hält die Antwort für einen Pfad zurück, der nicht vorab gespeichert und von der Seite nicht selbst geladen wird. Er wird nach dem ersten Laden scharf geschaltet und nach rund 2 s per Timer freigegeben. Das Scharfschalten fügt sich in den Ablauf ein: Entweder ruft das Skript vor dem Abruf `/__scharf` auf (wie Art `sw-laufend`), oder der Test setzt das Ereignis des Servers direkt. Die Wahl trifft die Implementierung. RED-Beleg: Dieselbe Probe ohne `uebernahme` zählt zu früh (`nachher > 0`), mindestens in Chromium.

## Acceptance Criteria

- **AC-1:** Given der neue Stand ohne `bilderVergessen`, mit `skipWaiting`, und ein Abruf der Seite, den der Server bis nach dem Update zurückhält / When der Ablauf mit `uebernahme=True` läuft / Then ist `nachher == 0`, der alte Worker nicht mehr aktiv und kein Worker wartend, in Chromium und WebKit. Derselbe Ablauf ohne `uebernahme` zählt zu früh (`nachher > 0`, mindestens in Chromium); das belegt den Schalter.
  Test: `engine/tests/test_wackel_654.py::test_sw_uebernahme_bei_laufendem_abruf`
- **AC-2:** Given AC-6 aus #654 (`test_sw_sofortige_uebernahme_rot`) / When er mit `uebernahme=True` läuft / Then bleibt er rot mit dem bisherigen Grund („kein wartender neuer Worker; alter Worker nicht mehr aktiv |“) und wartet jetzt auf die Übernahme, bevor er zählt.
  Test: `engine/tests/test_wackel_654.py::test_sw_sofortige_uebernahme_rot`
- **AC-3:** Given alle übrigen Aufrufe von `_sw_ablauf` (AC-15 in `test_bilder_eigen.py`, AC-4 und AC-5 und die Fehlerproben in `test_wackel_654.py`) / When sie laufen / Then sind sie unverändert und grün. Ein dauerhaft wartender Worker führt ohne `uebernahme` nicht zum Warten bis zur Frist (AC-4 aus #654 bleibt unter 10 s).
  Test: `engine/tests/test_bilder_eigen.py`, `engine/tests/test_wackel_654.py` (bestehende Tests)

## Test Plan

### Automated Tests (TDD RED)

- [ ] Test 1 (AC-1): GIVEN der Testserver hält den Abruf zurück und der neue Stand hat `skipWaiting` ohne `bilderVergessen` WHEN der Ablauf ohne `uebernahme` läuft THEN zählt das Skript zu früh (`nachher > 0`). Dies ist der RED-Beleg, vor der Änderung des Skripts.
- [ ] Test 2 (AC-1): GIVEN derselbe Aufbau WHEN der Ablauf mit `uebernahme=True` läuft THEN ist `nachher == 0`, der alte Worker nicht mehr aktiv und kein wartender vorhanden (chromium, webkit).
- [ ] Test 3 (AC-2): GIVEN `test_sw_sofortige_uebernahme_rot` mit `uebernahme=True` WHEN er läuft THEN bleibt er rot mit dem bisherigen Grund und `nachher == 0`.
- [ ] Test 4 (AC-3): GIVEN die bestehenden Nachweise ohne neue Argumente WHEN sie laufen THEN sind sie unverändert grün und die Fristprobe bleibt unter 10 s.

## Definition of Done

- [ ] Neuer Nachweis vor der Änderung des Skripts rot (ohne `uebernahme` zählt er zu früh), danach grün in Chromium und WebKit
- [ ] AC-6 mit `uebernahme=True` grün, mehrfach hintereinander stabil
- [ ] `engine/.venv/bin/python -m pytest -q -n auto engine/tests` grün ohne echte Reisen
- [ ] CI-Pflichtprüfungen grün, auf `main` ausgeliefert
- [ ] Changelog der #654-Spec ergänzt, Issue #737 mit Ergebnis kommentiert und geschlossen

## Changelog

- 2026-12-01: Erstfassung (#737).
