---
spec_file: docs/specs/oberflaeche/release-pruefen-zusammengelegt-705.md
spec_sha256: f3be2af366a027803be8ce9db658943de65fe14f1d85b9450986c3c0c997633b
spec_frozen_sha256: 01a59970bd13de29e4f0089ae72a0c908de7af60e439bc15c28dcd4c4db624d1
---

# PO-Briefing: fix-705-pruefen-webkit

- **Spec:** docs/specs/oberflaeche/release-pruefen-zusammengelegt-705.md
- **Issue:** #705
- **Erstellt:** 2026-12-01

## Was gebaut wird

Wer sofort nach dem Öffnen „Auf Neueres prüfen“ tippt, bekommt nicht mehr fälschlich „Server aktuell“, obwohl Neueres bereitliegt.

## Definition of Done

Der Knopf „Jetzt aktualisieren“ erscheint auch bei sofortigem Tippen zuverlässig, in beiden Test-Browsern, ohne neue Texte und ohne längeres Zeitlimit.

## Wie geprüft wird

Ein gezielt nachgestellter Ablauf beweist den Fehler und die Behebung; Sonderfälle (nichts Neues, offline) haben eigene Tests. WebKit läuft nur in der CI.

## Kritische Anmerkungen

- Das Offline-Verhalten wird nur in Chromium geprüft, weil WebKit es technisch nicht zulässt. Keine Entscheidung nötig.
- „Auf Neueres prüfen“ stellt ohne Neuerung künftig eine Server-Anfrage mehr. Die Spec nennt das vertretbar.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
