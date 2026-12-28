---
spec_file: docs/specs/fast/fix-776-zeitgrenze.md
spec_sha256: 1d925636fbf427c0ced3d0f0fe35156e201f7c98bad3ba4288fd724c53454e4b
spec_frozen_sha256: 1e730d78d1065deeab071a2fa5f07bd9e28bf99ca77765e51b1b713af6a4155f
---

# PO-Briefing: 776-zeitgrenze

- **Spec:** docs/specs/fast/fix-776-zeitgrenze.md
- **Issue:** #776
- **Erstellt:** 2026-12-27

## Was gebaut wird

Bei hängender Verbindung bricht die App ab, meldet es und legt beim Nochmal-Senden nichts doppelt an.

## Sichtbare Änderung

- **Heute:** Antwortet der Dienst nicht, steht „läuft …“ endlos da.
- **Danach:** Beispiel: Eine Aufgabe hängt, nach 10 Sekunden erscheint die Fehlermeldung, der Text bleibt stehen. Während des Sendens ist der Knopf gesperrt. Ein hängender Seitenaufruf zeigt den gespeicherten Stand. Belege warten 120, Fotos und Reise-Status 200 Sekunden.
- **Was wegfällt oder schlechter wird:** Der technische Fehlertext beim Hochlade-Link weicht „keine Verbindung“. Sehr langsame Anfragen, die heute noch durchkommen, werden künftig abgebrochen.

## Definition of Done

Auf der echten Instanz bricht eine künstlich hängende Anfrage nach rund 10 Sekunden mit Meldung ab.

## Wie geprüft wird

Automatische Tests belegen Abbruch, Zeitgrenzen und Einmal-Speichern; echtes schwaches Netz auf einem Handy prüfen sie nicht.

## Kritische Anmerkungen

- Doppelschutz nach Neuladen oder erneutem Senden aus dem Ausgang ist weder zugesagt noch ausdrücklich getestet.
- Dass Eingaben stehen bleiben, sichert nur bei der Reiseseite ein Kriterium, nicht bei Konto-App und Hochladeseiten.
- Vorab-Speichern der Karten darf zehn Minuten je Datei dauern; kein Abnahmekriterium prüft diese Grenze.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
