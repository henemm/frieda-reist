---
spec_file: docs/specs/fast/claude-einzeln-trennen.md
spec_sha256: 2075f865f84793ddf4d3b21c2f8c3343541e3d8a876787b8e308a77ced5cd599
spec_frozen_sha256: 09531b460e15defea77f068da4ab8ed6dd3963a6365c338c81f09db0c5b7e5cb
---

# PO-Briefing: claude-einzeln-trennen

- **Spec:** docs/specs/fast/claude-einzeln-trennen.md
- **Issue:** #782
- **Erstellt:** 2026-12-28

## Was gebaut wird

In Mein Konto sieht man jede Claude-Verbindung einzeln und kann sie trennen, ohne sich überall abzumelden.

## Sichtbare Änderung

- **Heute:** Claude trennt man nur mit „Überall abmelden“, das auch alle Geräte abmeldet. Welche Verbindungen bestehen, steht nirgends.
- **Danach:** Unter Einstellungen steht „Claude-Verbindungen (2)“ mit Name, „verbunden seit“, „zuletzt benutzt“ und „Trennen“. Nach dem Trennen hat genau diese Verbindung sofort keinen Zugang.
- **Was wegfällt oder schlechter wird:** Nichts. „Trennen“ fragt nicht nach; neu verbinden geht jederzeit.

## Definition of Done

Man trennt in der App eine einzelne Claude-Verbindung, sie wird sofort abgewiesen, und die Instanz belegt das mit dem Testzugang.

## Wie geprüft wird

Automatische Tests und Browser-Tests (Chromium, WebKit) belegen Trennen, Fremdschutz und Werkzeug-Angabe; der Beleg auf der echten Instanz folgt erst nach Auslieferung.

## Kritische Anmerkungen

- „Zuletzt benutzt“ kann bis zu eine Stunde nachgehen, weil höchstens stündlich gespeichert wird.
- Die Anleitung zum Verbinden besteht schon; die Spec ändert sie nicht, ergänzt nur die Info-Seite.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
