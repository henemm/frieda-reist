# Adversary Dialog — was-ist-neu-769
Spec: docs/specs/fast/was-ist-neu-769.md
Datum: 2026-12-27 18:54

## Checkliste
- [x] **AC-1:** Given die Seite läuft mit Neuerung 1 und eine Version mit den Neuerungen 2 und 3 wartet / When der Hinweis erscheint / Then steht dort „Neue Version.“, „Was ist neu?“ und „Aktualisieren“, und das Blatt nennt genau 3 und 2, neueste zuerst, mit Datum, Titel und Satz. — Beleg: Confirmation AC-1: Erstprüfung Stand f2f0705
- [x] **AC-2:** Given das Blatt ist aus dem Hinweis geöffnet / When man „Später“ tippt / Then schließt es, der Hinweis bleibt und die alte Version läuft weiter; „Aktualisieren“ im Blatt lädt die neue Version, danach erscheint kein Hinweis zu denselben Neuerungen. — Beleg: Confirmation AC-2 (heute)
- [x] **AC-3:** Given eine wartende Version ohne neue Neuerung / When der Hinweis erscheint / Then steht der bisherige Text ohne „Was ist neu?“; hat sich die Reise geändert, steht dort wie bisher „Neu: Reise-Stand N.“. — Beleg: Confirmation AC-3: Erstprüfung Stand f2f0705
- [x] **AC-4:** Given eine Version bringt Neuerungen und zugleich einen neuen Reise-Stand / When beide Auskünfte da sind, egal in welcher Reihenfolge / Then steht „Neue Version.“ mit „Was ist neu?“ und wird nicht vom Reise-Stand überschrieben. — Beleg: Confirmation AC-4: Erstprüfung Stand f2f0705
- [x] **AC-5:** Given irgendeine Reiseseite, auch ohne Netz / When man im Fuß „Was ist neu?“ tippt / Then öffnet sich das Blatt mit allen Neuerungen der laufenden Version, ohne wartende Version nur mit „Schließen“. — Beleg: Confirmation AC-5 (heute)
- [x] **AC-6:** Given das Gerät kannte die Seite schon und die neue Version ist ohne Nachfrage aktiv geworden / When die Seite öffnet / Then erscheint der Hinweis mit „Was ist neu?“ und „Schließen“ einmal; nach dem Lesen oder Schließen nicht wieder, auch nicht in einer anderen Reise auf diesem Gerät. — Beleg: Confirmation AC-6 (heute)
- [x] **AC-7:** Given ein Gerät öffnet zum ersten Mal eine Reiseseite / When die Seite lädt und der Worker sich einrichtet / Then erscheint kein Hinweis auf Neuerungen. — Beleg: Confirmation AC-7: Erstprüfung Stand f2f0705
- [x] **AC-8:** Given die Sprache der Seite ist Englisch / When Hinweis, Blatt und Fuß erscheinen / Then sind alle Texte, die Neuerungen und das Datum englisch, auch die der wartenden Version. — Beleg: Confirmation AC-8: Erstprüfung Stand f2f0705
- [x] **AC-9:** Given ein Zweig ändert sichtbare Texte ohne neue Neuerung und ohne begründete Ausnahme / When die Tests laufen / Then ist der Test rot und nennt, was zu tun ist; mit Neuerung oder Ausnahme ist er grün, und in der CI wird er nicht übersprungen. — Beleg: Confirmation AC-9: Erstprüfung Stand f2f0705
- [x] **AC-10:** Given das Handy ist 390 px oder 320 px breit, hell oder dunkel / When Hinweis und Blatt erscheinen / Then ist alles lesbar, nichts läuft über den Rand, jeder Knopf im Blatt ist mindestens 44 px hoch. — Beleg: Confirmation AC-10: Erstprüfung Stand f2f0705

## Dialog

### Runde 1
**Adversary:** Nachprüfung nur zu Commit d9c6308 (nach dem vollständig geprüften Stand f2f0705). Gefordert: heutiger grüner Lauf, Angriff auf alle Wege zu „Aktualisieren“, Hilfetext gegen echtes Verhalten, Arbeitsregel gegen Liste und Test.
**Implementierer:** Heute selbst ausgeführt: engine/tests/test_neuerungen.py und engine/tests/test_texte.py zusammen 130 passed, 0 failed, 0 übersprungen (Browser-Abläufe in Chromium und WebKit). Aufrufer von standLaden sind genau zwei: das Blatt (merkt die beim Öffnen festgehaltene Liste) und der Knopf im Hinweis (merkt das Angebot). Der Knopf im Fuß nach „Auf Neueres prüfen“ übernimmt ohne standLaden und ist unverändert.

Confirmation AC-2 (heute): „Später“ lässt Hinweis und alte Version stehen, „Aktualisieren“ im Blatt zeigt danach nichts zu denselben Neuerungen; ein während des offenen Blatts nachgekommener Stand wird nach dem Aktualisieren angekündigt (F001 der ersten Prüfung behoben).
Code reference: engine/vorlage.html:7097
Code reference: engine/vorlage.html:7151
Code reference: engine/vorlage.html:7160
Code reference: engine/tests/test_neuerungen.py:365

Confirmation AC-5 (heute): Blatt aus dem Fuß ohne Netz und online mit der ganzen Liste der laufenden Version, ohne wartende Version nur „Schließen“; Liste kommt unverändert aus dem Bau.
Code reference: engine/bauen.py:1566
Code reference: engine/neuerungen.py:14

Confirmation AC-6 (heute): Wechsel ohne Nachfrage zeigt den Hinweis einmal, nach Lesen oder Schließen auch in der anderen Reise nicht wieder (Ablauf ohne_nachfrage grün).
Code reference: engine/vorlage.html:7095

Confirmation AC-1: Erstprüfung Stand f2f0705 (Protokoll adversary-dialog.md, Runde 1) plus heutiger grüner Lauf; der Worker nennt seine Liste unverändert.
Code reference: engine/sw.vorlage.js:92

Confirmation AC-3: Erstprüfung Stand f2f0705 plus heutiger grüner Lauf (Ablauf ohne_neuerung); d9c6308 ändert diesen Zweig nicht.
Code reference: engine/vorlage.html:7066

Confirmation AC-4: Erstprüfung Stand f2f0705 plus heutiger grüner Lauf (Ablauf reihenfolge); d9c6308 ändert diesen Zweig nicht.
Code reference: engine/vorlage.html:7073

Confirmation AC-7: Erstprüfung Stand f2f0705 plus heutiger grüner Lauf; die Regel für den ersten Besuch ist unverändert.
Code reference: engine/vorlage.html:7054

Confirmation AC-8: Erstprüfung Stand f2f0705 plus heutiger grüner Lauf (test_texte); geändert wurde in beiden Sprachen nur ein Hilfesatz mit gleicher Aussage.
Code reference: engine/texte_de.py:3882
Code reference: engine/texte_en.py:3880

Confirmation AC-9: Erstprüfung Stand f2f0705 plus heutiger grüner Lauf, darunter der echte Vergleich des Zweigs mit origin/main. Die neue Zeile „Neuerungen“ in CLAUDE.md stimmt mit Liste und Test überein: nächste Nummer und Datum, Titel und Satz in jeder Sprachdatei, Ausnahmezeile mit Grund, Vergleich gegen origin/main. Dass der deutsche Katalog maßgeblich ist, steht in den Klarstellungen der Spec.
Code reference: CLAUDE.md:51
Code reference: engine/tests/test_neuerungen.py:92

Confirmation AC-10: Erstprüfung Stand f2f0705 plus heutiger grüner Lauf; d9c6308 ändert weder Stile noch Aufbau von Hinweis und Blatt.
Code reference: engine/vorlage.html:908

### Runde 2
**Adversary:** Zweite Runde, eigene Abläufe in Chromium und WebKit auf erfundenen Reisen: Blatt aus dem Fuß bei wartender Version, weiterer Stand bei offenem Blatt (Hinweis und Fuß), erst Hinweis-Blatt dann Fuß-Blatt, zweiter Tab liest Neueres, „Später“ und dann der Knopf im Hinweis, Hilfetext bei neuem Reise-Stand.
**Implementierer:** Beide Browser gleich, keine Seitenfehler.
- Fuß-Blatt bei wartender Version, „Aktualisieren“: gemerkt bleibt die laufende Nummer, danach Hinweis mit „Was ist neu?“ und „Schließen“, darin die bisher nicht gezeigten Einträge, nach dem Schließen nicht wieder.
- Dasselbe mit weiterem Stand bei offenem Blatt: alle drei nicht gezeigten Einträge werden genannt.
- Hinweis-Blatt mit weiterem Stand: genau der nachgekommene Eintrag wird genannt.
- Erst Hinweis-Blatt, dann Fuß-Blatt: kein zweiter Hinweis. Zweiter Tab hat Neueres gelesen: kein zweiter Hinweis, die gemerkte Nummer sinkt nicht.
- „Später“, weiterer Stand, Knopf im Hinweis: kein Hinweis danach. Das Blatt wurde dabei nicht gezeigt, der Knopf im Hinweis merkt wie bisher das ganze Angebot (so auch der Ablauf aktualisieren_ohne_lesen).

Hilfetext: deutsch und englisch gleiche Aussage, Sprache korrekt. „Was ist neu?“ steht im Hinweis bei neuer Software und im Fuß; die ganze Liste öffnet sich über den Fuß. Bei nur neuem Reise-Stand steht oben „Neu: Reise-Stand 2.“ und „Aktualisieren“ ohne „Was ist neu?“; der Satz behauptet nichts anderes (er spricht von dem, was in Frieda dazugekommen ist).

Finding F005
Severity: LOW
Category: edge_case
Ablauf: Der Commit ändert auch den Weg „Blatt aus dem Fuß bei wartender Version, Aktualisieren“ (vorher galten die wartenden Einträge als gesehen, jetzt nur die gezeigten der laufenden Version). Das Verhalten ist richtig und entspricht der Klarstellung zu F001, aber kein Test deckt diesen Weg ab; der Ablauf „fuss“ in aktualisieren_ohne_lesen tippt den Knopf nach „Auf Neueres prüfen“, nicht das Blatt.
Abhilfe: Ablauf um das Fuß-Blatt ergänzen.
Code reference: engine/vorlage.html:7097

Stand der früheren Befunde: F001 behoben (Test und eigener Lauf); F002, F003, F004 in den Klarstellungen der Spec entschieden.

Nicht geprüft: echte Geräte, Instanz nach dem Ausliefern, Komplettlauf aller Tests (läuft im Gate).

### Runde 3
**Adversary:** Nachrunde nach dem Komplettlauf in der CI. Der war rot (Stand d9c6308, Angabe der Hauptsitzung: 3906 bestanden, 2 fehlgeschlagen): test_tagesseite.py erwartete den Fußtext noch ohne „Was ist neu?“. Gefordert: neue Erwartung richtig und nicht aufgeweicht, F005 wirklich abgedeckt, App-Code unverändert. Die VERIFIED-Urteile zuvor stützten sich auf gezielte Läufe ohne test_tagesseite.py und hatten den roten Test nicht erfasst.
**Implementierer:** Gegenüber d9c6308 sind nur Testcode und Protokolle geändert, kein App-Code (git diff d9c6308). Heute selbst ausgeführt: engine/tests/test_neuerungen.py und engine/tests/test_tagesseite.py mit 2 Prozessen, 48 passed, 0 failed, 0 übersprungen.

Confirmation AC-5: Die Erwartung für den Fußtext ergänzt genau „Was ist neu?“, der Vergleich bleibt auf den ganzen Wortlaut samt Link, Stand und Sichtbarkeit. Der Knopf im Fuß ist nach AC-5 auf jeder Reiseseite verlangt, nichts ist aufgeweicht.
Code reference: engine/tests/test_tagesseite.py:100

Confirmation AC-2: F005 ist behoben. Der neue Test öffnet bei wartender Version das Blatt aus dem Fuß, tippt „Aktualisieren“ und verlangt danach den Hinweis mit den nicht gezeigten Einträgen, nach dem Schließen keinen mehr. Gegenprobe in einer Wegwerf-Kopie mit dem früheren Verhalten (alle wartenden gelten als gesehen): der Test ist in Chromium und WebKit rot.
Code reference: engine/tests/test_neuerungen.py:372
Code reference: engine/tests/neuerungen_browser.mjs:135

Der Komplettlauf mit dem geänderten Testcode ist von dieser Prüfung nicht ausgeführt.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Commit d9c6308 hält: „Aktualisieren“ merkt aus Hinweis-Blatt und Fuß-Blatt nur das Gezeigte, Hilfetext und Arbeitsregel stimmen. Heute 130 gezielte Tests grün, 0 fehlgeschlagen, 0 übersprungen, dazu eigene Abläufe in Chromium und WebKit. AC-1, AC-3, AC-4, AC-7 bis AC-10 stützen sich auf die Erstprüfung des Stands f2f0705 plus den heutigen grünen Lauf. Ein Befund LOW (F005, fehlender Test für das Fuß-Blatt). Komplettlauf folgt im Gate.

## Geprüfte Dateien

- sha256:61b20c8027b043274c999402450ee7616c22236938930d8b2952ea5fc37fea7f  CLAUDE.md
- sha256:fd1c4919cbba2ca67919f2d1c6f7b604cb5bef27cdf5744290574bd5bfeda6c8  engine/bauen.py
- sha256:1370c6d875e09cbb985c8507d39d2ba31b1273e399c93322c6e7cd86d4b3e9dc  engine/neuerungen.py
- sha256:b1605a3c13375a9947ad503a1f19f6e33ea475dfd51242346ecd20510a0d7ae6  engine/sw.vorlage.js
- sha256:d65fa93d47ac758379513082b5e0a817d939f137171f08d0868d244621916c1d  engine/tests/test_neuerungen.py
- sha256:ad28e7eed55067c914716f79e9b61ab216130a2ff2b7bf014781e4ce128f65d5  engine/texte_de.py
- sha256:bd664d9da5624d09617bec8098b78ae1579f4d3f8bafb5c8dadf89ac28fc12e1  engine/texte_en.py
- sha256:dfcb2f4d4840cf8ca0596c249029a3a42a83eeecdb0b527cbb383df3b8173f2d  engine/vorlage.html

## Prüfbasis

- base: 39b8fbad5f76c899c76b72df8c509dfcbfc6df35
- blob:2c6144a781ca8cebd32bdb283c37f3689c1a0fd2  CLAUDE.md
- blob:e65dee8f799f95204b897091f2a327a9e910fe3b  engine/bauen.py
- blob:c21f345f27a29d66fe67bada0e94175fac5cdd38  engine/neuerungen.py
- blob:8512e6f5b74a3f80dca4b827734e75047e282fc6  engine/sw.vorlage.js
- blob:d7906070e48ace29d0bef8ec4a214e8b010de1a7  engine/tests/test_neuerungen.py
- blob:d805bc00fe55a3193cb9bdad556369899676df8f  engine/texte_de.py
- blob:8fef24f07ad563d1574f1e7c253a8a840ffc3e44  engine/texte_en.py
- blob:796b9137178fddbc1940e6ef4644aacc0bc5c9a4  engine/vorlage.html
- fp:d6832fb95276610c2dd2066751dcd609b47b091faaeaceef5a937cc36bd3557e  CLAUDE.md
- fp:92fabb9afeca37925a41cdbe65dfc1127b0203e8578cc57aa6364703750430a2  engine/bauen.py
- fp:0ffd7508ea3a91f9a3f5960da250feb26600e17eebedcf702a80b005496ddb40  engine/neuerungen.py
- fp:0ba8137edbb71071d2e7187c9d5224ac9c68a533bfcb05f9bce9614b274bd092  engine/sw.vorlage.js
- fp:755f55a188eca50b924e77f3dff8a127a2868c5980f341f15aac37385c5a95b5  engine/tests/test_neuerungen.py
- fp:8708fd700389ffe8577169132d90b83d68a2a7e851c4bb3fb47cbd510879eb04  engine/texte_de.py
- fp:ae3b8b5e468b5f8194daeece179524abf30eb5616910e5d27cf36f71058e0b62  engine/texte_en.py
- fp:b1ee4c79c26da7806bfcdc404b43e0fde68a3cc5dccfc429b2f52e9edb672376  engine/vorlage.html

## Verdict
**VERIFIED**

App-Code gegenüber d9c6308 unverändert. Der in der CI rote Fußtext-Test ist richtig nachgezogen (AC-5), F005 ist durch einen Test behoben, der mit dem früheren Verhalten rot wird. test_neuerungen.py und test_tagesseite.py: 48 bestanden, 0 fehlgeschlagen, 0 übersprungen. Keine offenen Befunde. Der Komplettlauf in der CI muss mit dem neuen Stand noch grün werden.

## Geprüfte Dateien

- sha256:61b20c8027b043274c999402450ee7616c22236938930d8b2952ea5fc37fea7f  CLAUDE.md
- sha256:fd1c4919cbba2ca67919f2d1c6f7b604cb5bef27cdf5744290574bd5bfeda6c8  engine/bauen.py
- sha256:1370c6d875e09cbb985c8507d39d2ba31b1273e399c93322c6e7cd86d4b3e9dc  engine/neuerungen.py
- sha256:b1605a3c13375a9947ad503a1f19f6e33ea475dfd51242346ecd20510a0d7ae6  engine/sw.vorlage.js
- sha256:56ae5e93fbc30fad7c750d0b7ecc27b65b6c9032d41b7caf4e1d55e764376338  engine/tests/neuerungen_browser.mjs
- sha256:e5235b75ce1c62041ea9070d25ab545ca7a7646a7a04717bd94c6bada41f7177  engine/tests/test_neuerungen.py
- sha256:557e5f3bc10727e4d5b014354574cc6d058d2176e7614837f37ddf54e4139532  engine/tests/test_tagesseite.py
- sha256:ad28e7eed55067c914716f79e9b61ab216130a2ff2b7bf014781e4ce128f65d5  engine/texte_de.py
- sha256:bd664d9da5624d09617bec8098b78ae1579f4d3f8bafb5c8dadf89ac28fc12e1  engine/texte_en.py
- sha256:dfcb2f4d4840cf8ca0596c249029a3a42a83eeecdb0b527cbb383df3b8173f2d  engine/vorlage.html

## Prüfbasis

- base: 39b8fbad5f76c899c76b72df8c509dfcbfc6df35
- blob:2c6144a781ca8cebd32bdb283c37f3689c1a0fd2  CLAUDE.md
- blob:e65dee8f799f95204b897091f2a327a9e910fe3b  engine/bauen.py
- blob:c21f345f27a29d66fe67bada0e94175fac5cdd38  engine/neuerungen.py
- blob:8512e6f5b74a3f80dca4b827734e75047e282fc6  engine/sw.vorlage.js
- blob:2886436d19760578dbf426b46b9c7e44531bf854  engine/tests/neuerungen_browser.mjs
- blob:40c0f1230e14ea3f7a7a22ac4a19d04120bcfbf6  engine/tests/test_neuerungen.py
- blob:7c392f7d39612c50453c376ee7af031b9e6b9254  engine/tests/test_tagesseite.py
- blob:d805bc00fe55a3193cb9bdad556369899676df8f  engine/texte_de.py
- blob:8fef24f07ad563d1574f1e7c253a8a840ffc3e44  engine/texte_en.py
- blob:796b9137178fddbc1940e6ef4644aacc0bc5c9a4  engine/vorlage.html
- fp:d6832fb95276610c2dd2066751dcd609b47b091faaeaceef5a937cc36bd3557e  CLAUDE.md
- fp:92fabb9afeca37925a41cdbe65dfc1127b0203e8578cc57aa6364703750430a2  engine/bauen.py
- fp:0ffd7508ea3a91f9a3f5960da250feb26600e17eebedcf702a80b005496ddb40  engine/neuerungen.py
- fp:0ba8137edbb71071d2e7187c9d5224ac9c68a533bfcb05f9bce9614b274bd092  engine/sw.vorlage.js
- fp:d1129b4eb1b242507ac1b7b9d6874e3cdaa5c58fcd6baaa1e4245d012adb8be6  engine/tests/neuerungen_browser.mjs
- fp:2a8680d151c3e130b278369b04e4287204fca4b0e6f39a72fa3fe42bcfeff744  engine/tests/test_neuerungen.py
- fp:621028b3ab21efd7697c9fa1c17767bf31ec40a47d34aa73538530d7885d2780  engine/tests/test_tagesseite.py
- fp:8708fd700389ffe8577169132d90b83d68a2a7e851c4bb3fb47cbd510879eb04  engine/texte_de.py
- fp:ae3b8b5e468b5f8194daeece179524abf30eb5616910e5d27cf36f71058e0b62  engine/texte_en.py
- fp:b1ee4c79c26da7806bfcdc404b43e0fde68a3cc5dccfc429b2f52e9edb672376  engine/vorlage.html
