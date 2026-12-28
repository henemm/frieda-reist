---
spec_file: docs/specs/fast/installieren-hilfe-783.md
spec_sha256: 5f80d3833f546c9c0efec24d8797e9b9083be7e9a148b54cf859d19273f9a623
spec_frozen_sha256: 2b292027b9fa7abb788f012d5ca86a3913f082bb58e4a5409b5dc3298183caa5
---

# PO-Briefing: installieren-hilfe

- **Spec:** docs/specs/fast/installieren-hilfe-783.md
- **Issue:** #783
- **Erstellt:** 2026-12-28

## Was gebaut wird

Frieda erklärt einmalig auf der Reiseseite und dauerhaft unter Mein Konto, wie man sie als App auf iPhone oder Android installiert.

## Sichtbare Änderung

- **Heute:** Es gibt keine Installationshilfe; nur bei den Benachrichtigungen stehen drei Schritte für das iPhone.
- **Danach:** Auf der Reiseseite erscheint unten über der Leiste einmal die Karte „Frieda als App“, etwa auf dem iPhone mit „Verstanden“. Mein Konto bekommt den Punkt „Als App installieren“.
- **Was wegfällt oder schlechter wird:** Die doppelten Schritte-Texte bei den Benachrichtigungen entfallen; dort stehen dieselben Schritte nun aus dem neuen Punkt. Sonst nichts.

## Definition of Done

Karte und Konto-Punkt erscheinen wie beschrieben auf iPhone- und Android-Ansicht, verschwinden nach dem Wegtippen dauerhaft und fehlen in der installierten App.

## Wie geprüft wird

Automatische Tests und Browserläufe (Chromium, WebKit) prüfen Texte, Karte und Konto-Punkt; echte Geräte und der Installationsdialog des Browsers bleiben ungeprüft.

## Kritische Anmerkungen

- Der Leitstand-Kommentar am Issue lag mir nicht vor; Deckung nur gegen die Kurzfassung des Auftrags geprüft.
- Jedes Wegtippen, auch „Später“, blendet die Karte für immer aus; Konto-Punkt bleibt der einzige zweite Weg.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
