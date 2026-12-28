---
spec_file: docs/specs/fast/fix-777-netz-oder-dienst.md
spec_sha256: e9d4122e1d6ef88099ecf8e8042420355f0cbd62ba4c8450a4a39f8b36fad99b
spec_frozen_sha256: 6a23e36fb703c40d086defa6942a5e2cb41ac8247598eae767e2587a4094e11e
---

# PO-Briefing: 777-netz-oder-dienst

- **Spec:** docs/specs/fast/fix-777-netz-oder-dienst.md
- **Issue:** #777
- **Erstellt:** 2026-12-28

## Was gebaut wird

Die Reiseseite zeigt oben getrennt, ob dein Netz fehlt oder Frieda gestört ist, auch beim Öffnen.

## Sichtbare Änderung

- **Heute:** Nur wenn das Gerät kein Netz meldet, erscheint eine schwebende Karte über dem Titel. Ist Frieda gestört, bleibt die Seite stumm.
- **Danach:** Eine schmale Zeile unter der Kopfzeile, die beim Scrollen sichtbar bleibt: „Ohne Netz: gespeicherter Stand.“ oder „Frieda ist gerade gestört: gespeicherter Stand.“ Sie verschwindet erst, wenn Frieda wirklich antwortet. Ohne gespeicherte Seite erscheint eine verständliche Ersatzseite mit „Nochmal versuchen“.
- **Was wegfällt oder schlechter wird:** Die schwebende Karte über dem Titel entfällt. Meldungen „Gerade keine Verbindung …“ heißen jetzt „Frieda ist gerade nicht erreichbar …“. Ist der ganze Server aus, steht dort „Ohne Netz“.

## Definition of Done

Beide Fälle zeigen eigene Texte, auch beim Öffnen; die Zeile geht erst nach echter Antwort weg; auf der Instanz mit künstlicher Störung geprüft.

## Wie geprüft wird

Browser-Tests spielen Netzausfall und Störung durch; die Prüfung auf der echten Instanz folgt erst nach Freischalten.

## Kritische Anmerkungen

- Ist der ganze Server aus, steht „Ohne Netz“ statt „gestört“; Spec nennt das als bewussten Preis.
- Neutrale Meldungstexte in den Bereichen sind eine kleine Zusatzänderung, die niemand verlangt hat.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
