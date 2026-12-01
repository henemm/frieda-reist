---
spec_file: docs/specs/betrieb/sw-test-uebernahme-737.md
spec_sha256: 59a9057c0f57ca31eb647a9e61a855bdde91027a828761d23f8e019ed45e91fe
spec_frozen_sha256: 8ca1c52a9e9663595db0143fb08514542dbec43bc999f32be5bff462a38bf6f7
---

# PO-Briefing: fix-737-sw-uebernahme

- **Spec:** docs/specs/betrieb/sw-test-uebernahme-737.md
- **Issue:** #737
- **Erstellt:** 2026-12-01

## Was gebaut wird

Ein gelegentlich zufällig rot werdender Automatik-Test wartet künftig auf die Übernahme der neuen App-Version, bevor er prüft.

## Definition of Done

Der Test ist mehrfach hintereinander stabil grün, ein neuer Nachweis erzeugt den bisherigen Zufallsfehler gezielt, und alle Pflichtprüfungen sind grün.

## Wie geprüft wird

Ein künstlich verzögerter Ablauf belegt Fehler und Behebung in zwei Browsern; die übrigen Tests bleiben unverändert grün. Die App selbst wird nicht verändert.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
