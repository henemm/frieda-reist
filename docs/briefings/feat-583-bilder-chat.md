---
spec_file: docs/specs/konnektor/bilder-583-chat-hochladen.md
spec_sha256: c58cf36818023d66f13e851d2386b360eb0ae17d6116fa538cadc4f0df27a652
spec_frozen_sha256: c14f717bfb97314f4e5984120dec7fcda6c192af2b09df5d4fe1b256cbed8e8f
---

# PO-Briefing: feat-583-bilder-chat

- **Spec:** docs/specs/konnektor/bilder-583-chat-hochladen.md
- **Issue:** #583
- **Erstellt:** 2026-12-02

## Was gebaut wird

Ein Versuch, ob man Fotos direkt im Claude-Chat über eine Auswahlfläche hochladen kann, zunächst nur für das Testkonto.

## Definition of Done

Der Versuch ist in Claude im Browser und in Claude Desktop durchgespielt und protokolliert; bei Misserfolg wird das Thema mit Befund geschlossen.

## Wie geprüft wird

Automatische Tests prüfen Konnektor und Oberfläche mit nachgestelltem Chat; ob Claude selbst die Fläche zeigt, klärt nur der Versuch von Hand.

## Kritische Anmerkungen

- Ob der Versuch gelingt, ist offen; es gibt Berichte, dass Claude solche Flächen bei eigenen Konnektoren nicht zeigt.
- Zwei Kriterien (Versuch im echten Client, Umfangsgrenze) haben keinen automatischen Test, nur Protokoll beziehungsweise Prüfung.
- Freischalten für alle ist ausdrücklich ein späterer Schritt und braucht eine neue Entscheidung des PO.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
