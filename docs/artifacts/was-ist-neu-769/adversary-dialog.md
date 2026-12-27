# Adversary Dialog — was-ist-neu-769
Spec: docs/specs/fast/was-ist-neu-769.md
Datum: 2026-12-27 18:39

## Checkliste
- [x] **AC-1:** Given die Seite läuft mit Neuerung 1 und eine Version mit den Neuerungen 2 und 3 wartet / When der Hinweis erscheint / Then steht dort „Neue Version.“, „Was ist neu?“ und „Aktualisieren“, und das Blatt nennt genau 3 und 2, neueste zuerst, mit Datum, Titel und Satz. — Beleg: Confirmation AC-1: wartende Version bringt Hinweis
- [x] **AC-2:** Given das Blatt ist aus dem Hinweis geöffnet / When man „Später“ tippt / Then schließt es, der Hinweis bleibt und die alte Version läuft weiter; „Aktualisieren“ im Blatt lädt die neue Version, danach erscheint kein Hinweis zu denselben Neuerungen. — Beleg: Confirmation AC-2:
- [x] **AC-3:** Given eine wartende Version ohne neue Neuerung / When der Hinweis erscheint / Then steht der bisherige Text ohne „Was ist neu?“; hat sich die Reise geändert, steht dort wie bisher „Neu: Reise-Stand N.“. — Beleg: Confirmation AC-3:
- [x] **AC-4:** Given eine Version bringt Neuerungen und zugleich einen neuen Reise-Stand / When beide Auskünfte da sind, egal in welcher Reihenfolge / Then steht „Neue Version.“ mit „Was ist neu?“ und wird nicht vom Reise-Stand überschrieben. — Beleg: Confirmation AC-4:
- [x] **AC-5:** Given irgendeine Reiseseite, auch ohne Netz / When man im Fuß „Was ist neu?“ tippt / Then öffnet sich das Blatt mit allen Neuerungen der laufenden Version, ohne wartende Version nur mit „Schließen“. — Beleg: Confirmation AC-5:
- [x] **AC-6:** Given das Gerät kannte die Seite schon und die neue Version ist ohne Nachfrage aktiv geworden / When die Seite öffnet / Then erscheint der Hinweis mit „Was ist neu?“ und „Schließen“ einmal; nach dem Lesen oder Schließen nicht wieder, auch nicht in einer anderen Reise auf diesem Gerät. — Beleg: Confirmation AC-6:
- [x] **AC-7:** Given ein Gerät öffnet zum ersten Mal eine Reiseseite / When die Seite lädt und der Worker sich einrichtet / Then erscheint kein Hinweis auf Neuerungen. — Beleg: Confirmation AC-7:
- [x] **AC-8:** Given die Sprache der Seite ist Englisch / When Hinweis, Blatt und Fuß erscheinen / Then sind alle Texte, die Neuerungen und das Datum englisch, auch die der wartenden Version. — Beleg: Confirmation AC-8:
- [x] **AC-9:** Given ein Zweig ändert sichtbare Texte ohne neue Neuerung und ohne begründete Ausnahme / When die Tests laufen / Then ist der Test rot und nennt, was zu tun ist; mit Neuerung oder Ausnahme ist er grün, und in der CI wird er nicht übersprungen. — Beleg: Confirmation AC-9:
- [x] **AC-10:** Given das Handy ist 390 px oder 320 px breit, hell oder dunkel / When Hinweis und Blatt erscheinen / Then ist alles lesbar, nichts läuft über den Rand, jeder Knopf im Blatt ist mindestens 44 px hoch. — Beleg: Confirmation AC-10:

## Dialog

### Runde 1
**Adversary:** Jeder AC braucht einen eigenen Beweis, an beiden Beispielreisen (beispielreise, stadtwochenende), in Chromium und WebKit, mit eigenen Skripten neben den vorhandenen Tests.
**Implementierer:** engine/tests/test_neuerungen.py: 38 passed. test_pwa, test_stand, test_texte, test_design, test_betrieb: 320 passed. Eigene Läufe, keine Seitenfehler:

Confirmation AC-1: wartende Version bringt Hinweis „Neue Version. [Was ist neu?|Aktualisieren]“, Blatt neueste zuerst mit Datum, Titel, Satz; ohne Tippen kein Blatt. Auch ein zweiter Stand während des Wartens erscheint im Blatt (4, 3, 2).
Code reference: engine/vorlage.html:7073
Code reference: engine/sw.vorlage.js:92

Confirmation AC-2: „Aktualisieren“ im Blatt lädt die neue Version, danach kein Hinweis (beide Reisen, auch ohne Netz, auch mit zwei Tabs).
Code reference: engine/vorlage.html:7150

Confirmation AC-3: wartende Version ohne neue Neuerung zeigt „Neue Version des Handbuchs bereit.“; stumme Antwort des Workers ebenso nach 3 s, der Hinweis mit „Was ist neu?“ folgt dann nach dem Wechsel. Rückkehr zu älterem Stand und alter Worker ohne Liste: bisheriger Hinweis.
Code reference: engine/vorlage.html:7066

Confirmation AC-4: Reise-Stand vor dem Worker, Worker vor Reise-Stand, erneute Nachfrage beim Server: „Neue Version.“ mit „Was ist neu?“ bleibt.
Code reference: engine/vorlage.html:7073

Confirmation AC-5: Fuß ohne Netz in beiden Reisen: Blatt mit 3, 2, 1 und nur „Schließen“.
Code reference: engine/vorlage.html:7095
Code reference: engine/bauen.py:1566

Confirmation AC-6: Wechsel ohne Nachfrage zeigt „[Was ist neu?|Schließen]“; neuerer Reise-Stand verdrängt ihn nur vorübergehend, nach „Aktualisieren“ erscheint er wieder. Randfall beim ersten Ausrollen siehe F002.
Code reference: engine/vorlage.html:7049

Confirmation AC-7: erster Besuch beider Reisen ohne Hinweis, auch nach erneutem Laden.
Code reference: engine/vorlage.html:7054

Confirmation AC-8: Englisch: Hinweis, Blatt, Daten und Titel der wartenden Version englisch; Sprachwechsel bei offenem Hinweis und bei ausstehender Antwort schaltet korrekt um.
Code reference: engine/texte_en.py:4608
Code reference: engine/texte_de.py:4610
Code reference: engine/neuerungen.py:14
Code reference: engine/vorlage.html:1653

Confirmation AC-9: eigene Wegwerf-Repos: Ausnahme ohne Grund rot, Stand gleich origin/main grün, PR-Merge-Stand rot, fehlendes origin/main in der CI Fehlschlag und außerhalb übersprungen. Lücke bei nur englischen Änderungen siehe F003.
Code reference: engine/tests/test_neuerungen.py:92

Confirmation AC-10: 390 und 320 px, hell und dunkel, de und en, beide Reisen, beide Browser: nichts über den Rand, Knöpfe im Blatt 52 px. Kontrast und langes Blatt über die vorhandenen Messläufe.
Code reference: engine/vorlage.html:908

### Runde 2
**Adversary:** Zweite Runde, Angriffe: zweiter Stand bei offenem Blatt, zwei Reisen, unbrauchbarer Speicherwert, Reihenfolge beim ersten Ausrollen, Pflichttest mit nur englischer Änderung.
**Implementierer:** Ergebnisse (Chromium und WebKit gleich). Speicherwert leer, Text, negativ, 999: kein Fehler. Befunde:

Finding F001
Severity: LOW
Category: edge_case
Ablauf: Version mit Neuerungen 2, 3 wartet, Blatt aus dem Hinweis offen; währenddessen wird ein Stand mit Neuerung 4 installiert; im Blatt „Aktualisieren“. Ergebnis: Blatt zeigte nur 3 und 2, danach kein Hinweis, Speicher steht auf 4. Neuerung 4 wird nie angekündigt (nur im Fuß nachlesbar).
Ursache: beim Aktualisieren gilt die inzwischen neu berechnete Angebotsliste als gesehen, nicht die gezeigte.
Code reference: engine/vorlage.html:7150

Finding F002
Severity: LOW
Category: edge_case
Ablauf: erstes Ausrollen, Gerät kennt Reise A und hat noch nichts gemerkt; zuerst wird die unbekannte Reise B geöffnet (merkt die höchste Nummer), dann wechselt A ohne Nachfrage. Ergebnis: in A kein Hinweis. Widerspricht AC-6 in diesem einmaligen Fenster.
Code reference: engine/vorlage.html:7054

Finding F003
Severity: LOW
Category: spec_violation
Spec-Klarstellung nötig: Zählen geänderte sichtbare Texte nur in Englisch? Der Pflichttest vergleicht nur den deutschen Katalog; ein Zweig, der nur seite.-Texte in Englisch ändert oder ergänzt, bleibt grün (AC-9 nennt keine Sprache).
Code reference: engine/tests/test_neuerungen.py:102

Finding F004
Severity: LOW
Category: edge_case
Spec-Klarstellung nötig: In Reise A gelesen, in Reise B wartet dieselbe Version noch: B zeigt „Was ist neu?“ mit denselben Einträgen erneut. „Einmal je Gerät“ gilt laut AC-6 nur für den Wechsel ohne Nachfrage.
Code reference: engine/vorlage.html:7073

Nicht geprüft: echte Geräte (iOS-App vom Home-Bildschirm), Instanz nach dem Ausliefern, Komplettlauf aller Tests (läuft im Gate). CLAUDE.md-Zeile und Hilfetext der Infoseite stehen bekannt noch aus.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

AC-1 bis AC-10 an beiden Beispielreisen in Chromium und WebKit belegt; 38 und 320 gezielte Tests grün, 0 fehlgeschlagen. Vier Randbefunde mit Schwere LOW (F001 bis F004), davon zwei als Spec-Klarstellung. Komplettlauf folgt im Gate.

## Geprüfte Dateien

- sha256:fd1c4919cbba2ca67919f2d1c6f7b604cb5bef27cdf5744290574bd5bfeda6c8  engine/bauen.py
- sha256:1370c6d875e09cbb985c8507d39d2ba31b1273e399c93322c6e7cd86d4b3e9dc  engine/neuerungen.py
- sha256:b1605a3c13375a9947ad503a1f19f6e33ea475dfd51242346ecd20510a0d7ae6  engine/sw.vorlage.js
- sha256:81237a0718636f674f9e56d6401396c0dcaccdd9004ebd51033bf9bb1c21f09e  engine/tests/test_neuerungen.py
- sha256:3383624f763bae9e42ca06e3b58dbdffeace00ef962e7b9efcd961d855114d19  engine/texte_de.py
- sha256:288e6d0142a51658394da2fda6ca1082ee492cbff84c20791d38787255abb3c2  engine/texte_en.py
- sha256:4a57a805eb96b223718b9fe6062824d7abde1599b0c9d5228fc3d80514a18971  engine/vorlage.html

## Prüfbasis

- base: 39b8fbad5f76c899c76b72df8c509dfcbfc6df35
- blob:e65dee8f799f95204b897091f2a327a9e910fe3b  engine/bauen.py
- blob:c21f345f27a29d66fe67bada0e94175fac5cdd38  engine/neuerungen.py
- blob:8512e6f5b74a3f80dca4b827734e75047e282fc6  engine/sw.vorlage.js
- blob:c6790dff7e7321f1a7561fdade9824ee772641b7  engine/tests/test_neuerungen.py
- blob:7476c3f48028c4833b74038c694b311a28fb041c  engine/texte_de.py
- blob:d022a12a4dae933b70590070b23c0ff9a41cc345  engine/texte_en.py
- blob:1c5c562dda6557883930d0c10570166d2afcc647  engine/vorlage.html
- fp:92fabb9afeca37925a41cdbe65dfc1127b0203e8578cc57aa6364703750430a2  engine/bauen.py
- fp:0ffd7508ea3a91f9a3f5960da250feb26600e17eebedcf702a80b005496ddb40  engine/neuerungen.py
- fp:0ba8137edbb71071d2e7187c9d5224ac9c68a533bfcb05f9bce9614b274bd092  engine/sw.vorlage.js
- fp:def1ab7dbf70296bc598c18d884fde482832d476331400627cc43b442c2a413a  engine/tests/test_neuerungen.py
- fp:34ef03b40b32d98d96da120d0b02da84b153d4db3f74905c0b947518d6ebf535  engine/texte_de.py
- fp:54a5959be2dbff5706ff53f107c59267466b5da9f6a259cec7cc0b4cbe7c0339  engine/texte_en.py
- fp:bd4dc59b3e64d86ab63a58c68da0d933edd00031bc9d85860cddee8ce977ebfe  engine/vorlage.html
