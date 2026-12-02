---
spec_file: docs/specs/tests/wal-umschaltung-750.md
spec_sha256: aef9beae540d16124f6874993efe00fa452dc030e2991f4c4c00b936dd049ca9
spec_frozen_sha256: f81d21fa476b8336cb190796cc150994ce6776ba06c520342b922553cd3dcc4c
---

# PO-Briefing: fix-750-wal-umschaltung

- **Spec:** docs/specs/tests/wal-umschaltung-750.md
- **Issue:** #750
- **Erstellt:** 2026-12-02

## Was gebaut wird

Beim allerersten Start einer Instanz scheitern zwei gleichzeitige Anfragen nicht mehr an einer gesperrten Datenbank.

## Definition of Done

Zwei gleichzeitige erste Zugriffe auf die neue Konten- und Reisedatenbank gelingen in allen Testläufen, und die Datenbanken sind korrekt umgeschaltet.

## Wie geprüft wird

Automatische Tests starten je 20 Mal zwei gleichzeitige Zugriffe und prüfen Warten, Aufgeben nach der Frist und sofortiges Weiterreichen fremder Fehler.

## Kritische Anmerkungen

- Zusatz: Auch der Reisespeicher wird repariert, obwohl das Ticket nur die Kontendatenbank nennt; gleiche Ursache, nachgestellt.
- Der Originaltext von Issue #750 lag nur als Kontext-Zusammenfassung vor, nicht im Wortlaut.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
