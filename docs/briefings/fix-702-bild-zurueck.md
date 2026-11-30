---
spec_file: docs/specs/oberflaeche/bild-laufender-abruf-702.md
spec_sha256: 4cef6e2a7472d932c0a34297dd25c6b42d0a7d85b5802cabd241e64711f74138
spec_frozen_sha256: 47df37934ec247cf984d749cf54a580a09c8d00a53a8c35f87d7483885da9dd2
---

# PO-Briefing: fix-702-bild-zurueck

- **Spec:** docs/specs/oberflaeche/bild-laufender-abruf-702.md
- **Issue:** #702
- **Erstellt:** 2026-11-28

## Was gebaut wird

Ein aus der Reise entferntes Foto bleibt nicht auf dem Gerät, auch wenn es gerade noch heruntergeladen wird.

## Definition of Done

Ein verzögert ladendes, inzwischen entferntes Foto liegt nach dem Neuveröffentlichen in keinem Speicher; noch gültige Fotos bleiben offline verfügbar; alle Tests grün.

## Wie geprüft wird

Ein Browsertest in Chromium und WebKit stellt den verzögerten Download nach; echte Geräte mit altem Stand werden nicht geprüft.

## Kritische Anmerkungen

- Auf Geräten mit älterem Stand wirkt der Schutz erst nach dem übernächsten Update; bis dahin räumt „Aktualisieren“ wie bisher auf.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
