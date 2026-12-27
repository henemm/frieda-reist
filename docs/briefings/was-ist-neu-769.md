---
spec_file: docs/specs/fast/was-ist-neu-769.md
spec_sha256: 084a624ad8b4eee6f0752bef017c1b32424f58323c647a32d477d6da03a722a3
spec_frozen_sha256: 14c7aaea881a4900ebe3c1d0e6da21898674ab9580104f597f1aa07d99c987e3
---

# PO-Briefing: was-ist-neu-769

- **Spec:** docs/specs/fast/was-ist-neu-769.md
- **Issue:** #769
- **Erstellt:** 2026-12-27

## Was gebaut wird

Du kannst per Tippen nachlesen, welche Neuerungen eine neue Version bringt, mit Datum, Titel und Satz.

## Sichtbare Änderung

- **Heute:** Der Hinweis auf eine neue Version sagt nicht, was neu ist. Manchmal wechselt die Version ganz ohne Hinweis.
- **Danach:** Der Hinweis bietet „Was ist neu?“, der Seitenfuß auch. Beispiel: Zwei Neuerungen warten, das Blatt nennt beide, neueste zuerst, und du wählst „Später“ oder „Aktualisieren“. Nach einem Wechsel ohne Nachfrage erscheint der Hinweis einmal.
- **Was wegfällt oder schlechter wird:** Bringt eine Version Neuerungen und einen neuen Reise-Stand, steht im Hinweis „Neue Version.“ statt der Meldung zum Reise-Stand.

## Definition of Done

Auf der ausgelieferten Reiseseite zeigt „Was ist neu?“ im Fuß die Neuerungen, und der Hinweis auf neue Versionen führt dorthin.

## Wie geprüft wird

Tests spielen Hinweis, Blatt und Fuß in zwei Browsern durch; dass wirklich jede neue Funktion eingetragen wird, sichern sie nicht.

## Kritische Anmerkungen

- Neue Funktionen ohne geänderten Text erzwingen keinen Eintrag; sie können in „Was ist neu“ fehlen.
- Die Spec sagt nicht, welche Neuerungen die Liste beim ersten Ausliefern schon enthält.
- Die laut Spec im Issue wörtlich festgelegten Texte lagen nicht vor und sind ungeprüft.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
