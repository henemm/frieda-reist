# Mini-Spec: claude-einzeln-trennen

Issue #782 (PWA-19), Teil von Epic #772. Heute lässt sich eine Claude-Verbindung nur mit „Überall abmelden“ beenden;
das meldet zugleich alle Geräte ab. Welche Verbindungen bestehen, zeigt Mein Konto nicht.

## Bestand

- Eine Claude-Verbindung ist eine **Familie** von Tokens in `oauth_tokens` (`engine/konten.py`): Sie entsteht mit dem
  Einlösen eines Codes (`oauth_codes.familie`, `oauth_codes.benutzt` = Zeitpunkt der Zustimmung) und bleibt über jede
  Erneuerung dieselbe. Widerruf einer Familie gibt es schon (zweites Einlösen, Wiederverwendung eines Refresh-Tokens).
- `alle_abmelden` / `_widerrufen` löschen Sitzungen, Tokens und Codes des Kontos; Sperren und Löschen ebenso.
- Mein Konto (`engine/anmeldung.py`, `konto_seite`) zeigt unter „Einstellungen“ die Zeile „Angemeldete Geräte“ und
  „Mit Claude verbinden“ mit der Anleitung in vier Schritten.
- Werkzeuge, die nur lesen, tragen `readOnlyHint: true`; schreibende tragen bisher **keine** Angabe.

## Was ändert sich

- `engine/konten.py`
  - `claude_verbindungen(kid)`: je Familie des Kontos mit gültigem Refresh-Token eine Zeile: Kennung (Familie),
    Name des Programms (Host des Client-Dokuments, sonst der selbst angegebene Name), `seit` (Zeitpunkt der Zustimmung;
    fehlt er, die früheste bekannte Ausstellung), `zuletzt` (letzte Benutzung oder Erneuerung). Nur Zeilen dieses Kontos.
  - `claude_trennen(kid, familie)`: löscht Tokens und Codes **dieser Familie dieses Kontos**; `True`, wenn es sie gab.
  - `oauth_konto`: merkt die Benutzung eines Access-Tokens (höchstens einmal je Stunde je Token geschrieben), damit
    „zuletzt benutzt“ stimmt.
- `engine/anmeldung.py`
  - Neue Zeile „Claude-Verbindungen“ in „Einstellungen“, **vor** „Angemeldete Geräte“ (BED-09), Wert = Anzahl. Aufgeklappt
    je Verbindung: Name, „verbunden seit …“, „zuletzt benutzt …“ und ein Knopf „Trennen“ (Formular `aktion=claude_trennen`,
    `verbindung=<Kennung>`). Ohne Verbindung ein Satz mit Verweis auf „Mit Claude verbinden“.
  - Trennen wirkt sofort und ohne Rückfrage (BED-06: nichts geht verloren, neu verbinden geht jederzeit); danach
    Mein Konto mit Hinweis „… ist getrennt. Neu verbinden geht jederzeit unter „Mit Claude verbinden“.“ und offener Zeile.
    Eine fremde oder unbekannte Kennung ändert nichts; die Seite sagt dann „Diese Verbindung gibt es nicht mehr.“
- `engine/konnektor.py`: Jedes Werkzeug in `tools/list` sagt, ob es nur liest: fehlt `readOnlyHint`, wird
  `readOnlyHint: false` gesetzt (PWA-19). Bestehende `true` bleiben.
- Texte in `engine/texte_de.py` und `engine/texte_en.py`; Info-Unterseite „Konto und Datenschutz“ um das Trennen ergänzt;
  Eintrag in `engine/neuerungen.py`.

## Was darf sich nicht ändern

- „Überall abmelden“, Sperren und Konto löschen wirken wie bisher (alle Verbindungen, alle Geräte).
- Bestehende Verbindungen laufen nach dem Update ohne neue Anmeldung weiter und stehen in der Liste (kein neues Feld
  im Schema, keine Umstellung nötig).
- Angemeldete Geräte, Mitteilungen und andere Claude-Verbindungen bleiben beim Trennen unberührt.
- Ablauf der Anmeldung (Zustimmung, Code, Erneuerung) bleibt gleich.

## Acceptance Criteria

- **AC-1:** Hat ein Konto zwei Claude-Verbindungen und trennt eine davon, wird deren Access-Token sofort abgewiesen
  und ihr Refresh-Token beim Erneuern mit `invalid_grant` abgelehnt; die andere Verbindung arbeitet weiter.
- **AC-2:** Mein Konto zeigt unter „Einstellungen“ vor „Angemeldete Geräte“ die Zeile „Claude-Verbindungen“ mit der
  Anzahl und je Verbindung Name, „verbunden seit“, „zuletzt benutzt“ und „Trennen“; auch eine Verbindung, die schon
  vor dem Update bestand, steht darin.
- **AC-3:** Niemand kann die Verbindung einer anderen Person sehen oder trennen: Mein Konto von Person B zeigt die
  Verbindungen von A nicht, und „Trennen“ mit der Kennung einer Verbindung von A ändert nichts an ihr.
- **AC-4:** Trennen lässt angemeldete Geräte (Sitzungen) und Mitteilungen (Push-Abos) unberührt; „Überall abmelden“
  trennt weiterhin alle Verbindungen und Geräte.
- **AC-5:** Nach dem Trennen lässt sich Claude über den gewohnten Weg neu verbinden; die neue Verbindung steht wieder
  in der Liste.
- **AC-6:** Jedes Werkzeug beider Konnektoren trägt in `tools/list` eine Angabe `readOnlyHint` (true oder false).
- **AC-7:** Der Ablauf Anzeigen und Trennen läuft im Browser-Test in Chromium und WebKit.
- **AC-8 (nachgelagert):** Auf der Instanz mit dem Testzugang belegt: verbinden, lesender Aufruf, trennen, danach
  abgewiesen; keine Verbindung einer echten Person wird angefasst.

## Scope

App-Code in `engine/konten.py`, `engine/anmeldung.py`, `engine/konnektor.py` (rund 80 Zeilen), dazu Texte in beiden
Sprachdateien und ein Eintrag in `engine/neuerungen.py`. Kein neues Feld im Schema, keine neue Abhängigkeit, kein
neues Modul für den Konnektor. Nicht dabei: Abmelden einzelner Geräte, Änderungen an Anmeldung, Sperren oder Löschen.

## Test Plan

- `engine/tests/test_claude_trennen.py` (neu, erst rot): zwei Verbindungen über den echten OAuth-Ablauf (Code mit PKCE,
  Token, Erneuerung) für ein erfundenes Konto; eine trennen → Access-Token abgewiesen, Erneuerung `invalid_grant`,
  die andere erneuert und arbeitet weiter (AC-1); Liste und Seite (AC-2); fremdes Konto sieht nichts und trennt nichts
  (AC-3); Sitzungen und Push-Abos bleiben, „Überall abmelden“ trennt alles (AC-4); neu verbinden (AC-5); jedes Werkzeug
  beider Konnektoren mit `readOnlyHint` (AC-6).
- Browser-Test (Playwright, Chromium und WebKit) in der vorhandenen Suite zu Mein Konto: Zeile aufklappen, „Trennen“,
  Hinweis erscheint, Verbindung weg (AC-7).
- Kurzer Lauf der betroffenen Tests (Konten, OAuth, Konnektor, Texte, Neuerungen), danach voller Lauf in CI.

## Definition of Done

- Alle AC belegt, neue Tests erst rot, dann grün; betroffene Tests und CI grün.
- Info-Unterseite und „Was ist neu“ nachgezogen, Texte in allen Sprachen.
- Ausgeliefert, auf der Instanz veröffentlicht, AC-8 mit dem Testzugang belegt und als Kommentar am Issue.
