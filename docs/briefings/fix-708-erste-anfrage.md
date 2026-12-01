---
spec_file: docs/specs/tests/erste-anfrage-708.md
spec_sha256: dfed3d08cf7a20225a6d9bbb5881749ea4b23c501ce36f4a6d116d2962b287f2
spec_frozen_sha256: 3121552ce0df232e44627f1d62692061861e3007b556aa17fc1e85402930b8d1
---

# PO-Briefing: fix-708-erste-anfrage

- **Spec:** docs/specs/tests/erste-anfrage-708.md
- **Issue:** #708
- **Erstellt:** 2026-12-02

## Was gebaut wird

Das Anlegen der Kontendatenbank wird schneller und im Test vorgezogen, damit die erste Anfrage nicht mehr in die Zeitgrenze läuft.

## Definition of Done

Die Datenbank entsteht in einem Schreibvorgang statt vielen, bestehende Datenbanken werden wie bisher behandelt, und die nächsten Testläufe zeigen die Zeitüberschreitung nicht mehr.

## Wie geprüft wird

Tests zählen die Schreibvorgänge und prüfen den Zustand vor der ersten Anfrage; sie messen keine Zeit, ob der Fehler weg ist, zeigen erst spätere Läufe.

## Kritische Anmerkungen

- Die Änderung greift in den echten Dienst ein, nicht nur in Tests, und gilt für jede Instanz.
- Die Wirkung ist nur durch Beobachtung kommender Testläufe bestätigbar, nicht vorab beweisbar.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
