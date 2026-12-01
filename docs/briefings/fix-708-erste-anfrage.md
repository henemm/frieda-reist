---
spec_file: docs/specs/tests/erste-anfrage-708.md
spec_sha256: 9c16ae141fe9a08318ca4360ac82868704a8b20336ecd9d8a368f2b5059d0356
spec_frozen_sha256: 0a1b792f122ec0a18dcfc484f1cf8f7863631b1f53af50d3dd175434ce4a6e96
---

# PO-Briefing: fix-708-erste-anfrage

- **Spec:** docs/specs/tests/erste-anfrage-708.md
- **Issue:** #708
- **Erstellt:** 2026-12-02

## Was gebaut wird

Die Kontendatenbank wird schneller angelegt, damit Tests nicht mehr zufällig an der 10-Sekunden-Grenze scheitern.

## Definition of Done

Alle Tests und Pflichtprüfungen sind grün, die Änderung ist ausgeliefert, und die nächsten Testläufe zeigen diese Zeitüberschreitung nicht mehr.

## Wie geprüft wird

Tests zählen die Schreibvorgänge und prüfen den Zustand vor der ersten Anfrage; ob die Zeitüberschreitung ganz verschwindet, zeigt erst der Betrieb.

## Kritische Anmerkungen

- Die Änderung betrifft auch den produktiven Code der Kontendatenbank, nicht nur Tests; bestehende Datenbanken bleiben laut Spec unberührt und sind getestet.
- Ursache wurde gemessen; die Zeitgrenze bleibt wie verlangt bei 10 Sekunden.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
