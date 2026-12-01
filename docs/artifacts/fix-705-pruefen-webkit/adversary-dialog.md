# Adversary Dialog — fix-705-pruefen-webkit
Spec: docs/specs/oberflaeche/release-pruefen-zusammengelegt-705.md
Datum: 2026-12-01 23:15

## Checkliste
- [x] **AC-1:** Given eine Prüfung des Browsers läuft und hat `sw.js` vor dem neuen Stand gelesen / When der neue Stand geschrieben ist und der Nutzer „Auf Neueres prüfen“ tippt / Then erscheint der Knopf „Jetzt aktualisieren“, und nach der Übernahme meldet der Worker den neuen Stand („neu2“). In Chromium und WebKit.
- [x] **AC-2:** Given es gibt keinen neuen Stand / When der Nutzer „Auf Neueres prüfen“ tippt / Then meldet die Seite weiterhin „Server aktuell“, es gehen genau zwei Anfragen nach `sw.js` an den Server, und es folgt keine weitere (keine Endlosschleife).
- [x] **AC-3:** Given die erste Prüfung findet einen installierenden oder wartenden Worker / When `swPruefen()` läuft / Then folgt keine zweite Prüfung, und der Ablauf ist wie bisher.
- [x] **AC-4:** Given das Gerät ist offline (`navigator.onLine` ist falsch) / When `swPruefen()` läuft / Then wird weder erst noch zweimal geprüft, und das Ergebnis ist wie bisher.
- [x] **AC-5:** Given der Hinweis oben mit „Aktualisieren“ (`standLaden`) / When er getippt wird / Then nutzt er denselben Weg über `swPruefen()` und findet den neuen Stand ebenso.
- [x] **AC-6:** Given die Änderung / When die Seite gebaut wird / Then ändern sich keine sichtbaren Texte, keine Datenformate und keine Schnittstellen zu Instanzen.

## Dialog

### Runde 1
**Adversary:** Beweise je AC. Testlauf `pytest -q -n 2 engine/tests/test_pwa.py -k test_offline_im_browser`: 3 Läufe, je 2 passed (chromium, webkit), 7-8 s, kein Wackeln. `test_reise_stand_im_browser`: 2 passed. RED-Nachweis (test-red-output.txt): ohne Fix läuft derselbe Test in beiden Browsern in Timeout auf `[data-release-knopf="aktualisieren"]` (pwa_browser.mjs:119) - der Test trennt also Fix von Nichtfix. Der Test stellt die Lage her (verzögerte erste sw.js-Antwort mit altem Inhalt, dann neu2, dann Klick).
Confirmation:
  AC: AC-1
  Code reference: engine/vorlage.html:6943
  Evidence: zweites update() nach dem Klick liest sw.js nach neu2; Test pwa_browser.mjs Schritt neu2 + Assertion `version3 == "neu2"` in beiden Browsern, RED ohne Fix.
  Status: CONFIRMED
Confirmation:
  AC: AC-2
  Code reference: engine/tests/pwa_browser.mjs:166
  Evidence: keinNeuerStand == {server_aktuell, swAnfragen: 2, installiert False, knopf False}. Kritik zum Abschalten von RELEASE.github: Der GitHub-Vergleich liegt in releasePruefen (vorlage.html:6996ff) NACH swPruefen und fragt nie sw.js; die Zählung am Testserver ist davon unabhängig. Einzig der Endschlüssel wäre sonst „aktuell/fehler“ statt „server_aktuell“. Der Test ist dadurch nicht entwertet; die Schleifenfreiheit folgt aus dem Code (genau zwei update()-Aufrufe, keine Rekursion).
  Status: CONFIRMED
Confirmation:
  AC: AC-3
  Code reference: engine/vorlage.html:6945
  Evidence: Guard `!SW_REG.installing && !SW_REG.waiting`; Test neuerStandEinmal == {knopf True, swAnfragen 1}.
  Status: CONFIRMED
Confirmation:
  AC: AC-4
  Code reference: engine/vorlage.html:6942
  Evidence: beide update()-Aufrufe hängen an navigator.onLine; Test offlinePruefen == {offline, swAnfragen 0} (nur Chromium, setOffline in WebKit nicht verfügbar - wie im bestehenden Test).
  Status: CONFIRMED
Confirmation:
  AC: AC-5
  Code reference: engine/vorlage.html:7059
  Evidence: standLaden ruft swPruefen(); selbe Funktion wie releasePruefen (6994). Kein eigener Test mit der zusammengelegten Lage für standLaden, aber identischer Codepfad; test_reise_stand_im_browser grün.
  Status: CONFIRMED
Confirmation:
  AC: AC-6
  Code reference: engine/tests/test_pwa.py:179
  Evidence: git diff eff23ff zeigt in vorlage.html nur +3 Zeilen (Kommentar + eine Codezeile) in swPruefen; keine T()-Schlüssel, Datenformate oder api-Aufrufe geändert; Tests nur im Testserver (/__verz).
  Status: CONFIRMED
**Implementierer:** (nicht beteiligt)

### Runde 2
**Adversary:** Grenzfälle.
- update() wirft in der ersten Prüfung: try/catch, die zweite läuft trotzdem (richtig, sogar nützlich).
- installing erscheint erst nach dem zweiten update: wird über `const w = SW_REG.installing` und den 90-s-Wait behandelt (vorlage.html:6948ff).
- Erste Prüfung findet neuen Worker, der schon bis „waiting“ kam: Guard überspringt (AC-3). Ist er schon activated (skipWaiting) und weder installing noch waiting, läuft eine harmlose dritte sw.js-Anfrage; im Projekt wird skipWaiting nicht ungefragt genutzt (uebernehmen per Nachricht), daher nur theoretisch.
- Wackeln: 3 Läufe grün. Der Test wartet bis die verzögerte Anfrage den Server erreicht hat (zusammengelegtVersucht), 150x100 ms - deterministisch statt Zeitraten.
Finding:
  ID: F001
  Severity: LOW
  Category: edge_case
  Code reference: engine/vorlage.html:6943
  Description: Bei sehr langsamem Server kann auch die zweite Prüfung wieder mit einer laufenden Prüfung zusammengelegt werden (Spec nennt „genau eine“ Wiederholung bewusst). Dann bleibt der Fall theoretisch bestehen, tritt aber nur bei zwei überlappenden Browser-Prüfungen auf.
  Spec requirement: AC-1 - genau eine zweite Prüfung
  Conflict: Keine Verletzung der Spec; Restrisiko, kein Fehler.
  Remediation: Keine; beim nächsten Tippen greift derselbe Weg.
Finding:
  ID: F002
  Severity: LOW
  Category: anti_pattern
  Code reference: engine/tests/pwa_browser.mjs:154
  Description: standLaden (AC-5) hat keinen Test mit der zusammengelegten Lage; nur der gemeinsame Weg swPruefen ist belegt. Hinweis: `required-files` listete keine Dateien (nur Basiszeile), daher sind die geänderten Dateien aus `git diff eff23ff --stat` zitiert.
  Spec requirement: AC-5
  Conflict: Nur Testlücke, Codepfad identisch.
  Remediation: Optional später ergänzen.
Code reference: engine/tests/test_pwa.py:176
Code reference: docs/specs/oberflaeche/release-pruefen-zusammengelegt-705.md:1
**Implementierer:** (nicht beteiligt)

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict

VERDICT: VERIFIED
Tests: 2 passed je Lauf (3 Läufe) plus test_reise_stand_im_browser 2 passed, 0 failed, 0 übersprungen. Zwei LOW-Befunde (F001, F002), kein Blocker.

## Geprüfte Dateien

- sha256:6b537b877099d279bc006c330973c97403cc966cb7d94352a7160d7c7c24b17c  docs/specs/oberflaeche/release-pruefen-zusammengelegt-705.md
- sha256:1c275263f169459d8ea6a934df154afadd6ab242d109c692787ef8a88e0a2c64  engine/tests/pwa_browser.mjs
- sha256:e101947399a45a03dee5fd6ca9078f79828232443d2a6dcafffc73bbb412402a  engine/tests/test_pwa.py
- sha256:6ead1d843f9b172a77c7926874eed421f7895f950129618d3e72f46c621f2ef4  engine/vorlage.html

## Prüfbasis

- base: eff23ffa3b9729aefa5819afe77f875050022ada
- blob:c00b3ac1324b6324a7e972cd780d05d002e8c8ff  docs/specs/oberflaeche/release-pruefen-zusammengelegt-705.md
- blob:6af938a6dcbd27fcb6a0b36f2240d9f2315860da  engine/tests/pwa_browser.mjs
- blob:b6561d4ead32ffba99e45985252bbfc029d9039f  engine/tests/test_pwa.py
- blob:5c59086732d831252a9aabbab52f0c2555e9953f  engine/vorlage.html

## Geprüfte Dateien

- sha256:6b537b877099d279bc006c330973c97403cc966cb7d94352a7160d7c7c24b17c  docs/specs/oberflaeche/release-pruefen-zusammengelegt-705.md
- sha256:1c275263f169459d8ea6a934df154afadd6ab242d109c692787ef8a88e0a2c64  engine/tests/pwa_browser.mjs
- sha256:e101947399a45a03dee5fd6ca9078f79828232443d2a6dcafffc73bbb412402a  engine/tests/test_pwa.py
- sha256:6ead1d843f9b172a77c7926874eed421f7895f950129618d3e72f46c621f2ef4  engine/vorlage.html

## Prüfbasis

- base: eff23ffa3b9729aefa5819afe77f875050022ada
- blob:c00b3ac1324b6324a7e972cd780d05d002e8c8ff  docs/specs/oberflaeche/release-pruefen-zusammengelegt-705.md
- blob:6af938a6dcbd27fcb6a0b36f2240d9f2315860da  engine/tests/pwa_browser.mjs
- blob:b6561d4ead32ffba99e45985252bbfc029d9039f  engine/tests/test_pwa.py
- blob:5c59086732d831252a9aabbab52f0c2555e9953f  engine/vorlage.html
