# Adversary Dialog — claude-einzeln-trennen
Spec: docs/specs/fast/claude-einzeln-trennen.md
Datum: 2026-12-28 09:58

## Checkliste
- [x] **AC-1:** Hat ein Konto zwei Claude-Verbindungen und trennt eine davon, wird deren Access-Token sofort abgewiesen und ihr Refresh-Token beim Erneuern mit `invalid_grant` abgelehnt; die andere Verbindung arbeitet weiter. — Beleg: Code reference
- [x] **AC-2:** Mein Konto zeigt unter „Einstellungen“ vor „Angemeldete Geräte“ die Zeile „Claude-Verbindungen“ mit der Anzahl und je Verbindung Name, „verbunden seit“, „zuletzt benutzt“ und „Trennen“; auch eine Verbindung, die schon vor dem Update bestand, steht darin. — Beleg: Code reference
- [x] **AC-3:** Niemand kann die Verbindung einer anderen Person sehen oder trennen: Mein Konto von Person B zeigt die Verbindungen von A nicht, und „Trennen“ mit der Kennung einer Verbindung von A ändert nichts an ihr. — Beleg: Code reference
- [x] **AC-4:** Trennen lässt angemeldete Geräte (Sitzungen) und Mitteilungen (Push-Abos) unberührt; „Überall abmelden“ trennt weiterhin alle Verbindungen und Geräte. — Beleg: Code reference
- [x] **AC-5:** Nach dem Trennen lässt sich Claude über den gewohnten Weg neu verbinden; die neue Verbindung steht wieder in der Liste. — Beleg: Code reference
- [x] **AC-6:** Jedes Werkzeug beider Konnektoren trägt in `tools/list` eine Angabe `readOnlyHint` (true oder false). — Beleg: Code reference
- [x] **AC-7:** Der Ablauf Anzeigen und Trennen läuft im Browser-Test in Chromium und WebKit. — Beleg: Code reference
- [ ] **AC-8 (nachgelagert):** Auf der Instanz mit dem Testzugang belegt: verbinden, lesender Aufruf, trennen, danach abgewiesen; keine Verbindung einer echten Person wird angefasst. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** AC-1/AC-3/AC-4/AC-5: Angriff mit eigenem Skript (erfundene Daten): Kennung leer, SQL-artig, 10000 Zeichen, Kennung von Ben, falscher Origin, ohne Sitzung; Drosselung; Altverbindung ohne Code-Zeile; Name mit Script-Markup.
**Implementierer:** Alle Angriffe liefen ins Leere: Verbindungen von Karl (2) und Ben (1) blieben, Origin fremd gibt 403, Name wird escaped, benutzt wird bei zweitem Aufruf nicht neu geschrieben, Altverbindung ohne Code steht in der Liste, zweites Trennen meldet "gibt es nicht mehr". Gezielte Tests: 160 passed; test_claude_trennen 14 inkl. Chromium und WebKit.
Code reference: engine/konten.py:1962
Code reference: engine/konten.py:1971

### Runde 2
**Adversary:** AC-2/AC-6/Regeln: Reihenfolge, Texte, Funktionslaenge, Konnektor-Hinweis, Neuerung, Info-Seite, Regression.
**Implementierer:** claude_zeile vor "geraete" eingefuegt (engine/anmeldung.py:1210), Trennen-Zweig nutzt nur Kennungen aus claude_verbindungen(k) (engine/anmeldung.py:1925), POST laeuft ueber Origin-Pruefung wie alle Aktionen. mit_lesehinweis setzt readOnlyHint=false nur wenn fehlt (engine/konnektor.py:195) an beiden tools/list. Texte nur in texte_de/en (engine/texte_de.py:1042), Neuerung 6 (engine/neuerungen.py:13), Info-Text ergaenzt. Funktionen unter 25 Zeilen. Teilsuite Texte/Info/Schnittstelle: 367 passed. Volllauf bricht mit -x bei zwei Fehlern in test_betrieb (rsync --chmod auf macOS, nicht aus dieser Aenderung) ab. qa_gate --run: kein test_command konfiguriert.
Code reference: engine/anmeldung.py:1129
Code reference: engine/konnektor.py:195
Code reference: engine/neuerungen.py:13
Code reference: engine/texte_de.py:1042
Code reference: engine/texte_en.py:1042

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle Punkte AC-1 bis AC-7 belegt, AC-8 nachgelagert. Keine Befunde. Hinweis: Voller Lauf nicht komplett (zwei Umgebungsfehler test_betrieb, rsync macOS).

## Geprüfte Dateien

- sha256:a4b915f0fbf6714ad3939542b12336c1b514cd8745c91cb0cdaf8f80dffdccc7  engine/anmeldung.py
- sha256:65a61d5bd6aa2ff4684555bf7d972cc521769d5f71884c546fe5e13d5216ac14  engine/konnektor.py
- sha256:7b87e37f83cf6b6d849fe3f7e2aac9283778597b2cd7b70a48427c5b9ff5e558  engine/konten.py
- sha256:801119a25ac35aaea4de87e85be037307248dd8f4c4a6f43e743089aa90e3ae9  engine/neuerungen.py
- sha256:7b606d3b737e8984e06b86a04a2b48ccfb66c559990d71f6cb522df09d55db28  engine/texte_de.py
- sha256:342c3eb0f5849624f10f32c0d40b2ba6faac4efa8879957fead5e98a76de50ba  engine/texte_en.py

## Prüfbasis

- base: a11bcc2016304fbcb719a5fbccd3012cd2052d67
- blob:4516b52432bf9caa9211e48f012bebe11774c3d6  engine/anmeldung.py
- blob:719102d3ca4f853825af9902529c0f2254c3d1e7  engine/konnektor.py
- blob:0aa12a67f766da9d771601e285f16f74bc691e7b  engine/konten.py
- blob:c46e357eb3ccd9d3e0e822329d00d3d85e9e1944  engine/neuerungen.py
- blob:afe9d579d6a7a9112705883c19a8174f638a7afb  engine/texte_de.py
- blob:3955703b2e213e2f0b502c1ae5e90fd448fb3059  engine/texte_en.py
- fp:f097d1ff53dee356a326e0b2b181ba527de80a1f8b6322b0fc1fa1b3d04dc96e  engine/anmeldung.py
- fp:8f44c43f6be4f45cbb25607563c8d9308ada7121393cabad05ec4738af3f329e  engine/konnektor.py
- fp:c4464aa09067c7066f2727f3549a34c953a1bd8be639c111fc323466fc7bd3e6  engine/konten.py
- fp:89f0ff20ed842ad10994e16e86c3c52433335a2f4e0e7351e540e01f1a2dfde3  engine/neuerungen.py
- fp:85ef7280df295d53841acf2741bd0bf32e1701672700d68ab6d95a678ccc5ed1  engine/texte_de.py
- fp:47317e67eddce748bf34a87ffee38e063882d241526005eb2437029df2129535  engine/texte_en.py
