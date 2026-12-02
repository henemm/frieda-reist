---
spec_file: docs/specs/betrieb/ci-apt-ausweichen-755.md
spec_sha256: ccbc364115379d3581f9e7f16edd5ef730617ae09d8d6df8a969a44a3cc444c6
spec_frozen_sha256: 1c1a92fe061ed56262d1f6b11992bcd07788e6d64c765268c8a5fd75b95b2e9a
---

# PO-Briefing: fix-755-apt-ci

- **Spec:** docs/specs/betrieb/ci-apt-ausweichen-755.md
- **Issue:** #755
- **Erstellt:** 2026-12-02

## Was gebaut wird

Die automatische Prüfung wird nicht mehr rot, wenn der Ubuntu-Paketserver kurz nicht antwortet.

## Definition of Done

Beide Prüfläufe im Pull Request und die drei Pflichtprüfungen sind grün, die Änderung ist auf main, und Issue #755 ist erst danach geschlossen.

## Wie geprüft wird

Tests belegen Wiederholung, Ausweichen auf zwischengespeicherte Pakete und Fehlermeldung; ein echter Serverausfall lässt sich nicht nachstellen, dafür gibt es Attrappen.

## Kritische Anmerkungen

- Bei dauerhaftem Ausfall oder fehlendem Zwischenspeicher (etwa nach Playwright-Update) bleibt die Prüfung rot, mit klarer Meldung.
- Der bestehende Ausweich-Code im Browser-Schritt wird mit ins neue Skript verschoben; Verhalten soll gleich bleiben.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
