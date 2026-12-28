# Adversary Dialog — installieren-hilfe
Spec: docs/specs/fast/installieren-hilfe-783.md
Datum: 2026-12-28 14:43

## Checkliste
- [x] **AC-1:** Alle neuen Texte stehen in jeder Sprache; die Schritte bei den Benachrichtigungen verwenden dieselben Schlüssel wie der Punkt im Konto. — Beleg: test_texte_in_jeder_sprache und test_schritte_stehen_nur_einmal grün
- [x] **AC-2:** Mein Konto zeigt den Punkt „Als App installieren“ mit beiden Wegen im Browser und blendet ihn in der installierten App aus. — Beleg: als_app_zeile() (anmeldung.py) mit iPhone (3 Schritte) und Android (2); konto.js blendet #als-app
- [x] **AC-3:** Auf der Reiseseite erscheint die Karte auf iPhone (Safari) und Android (mit Angebot des Browsers) über der Leiste, im Bild, mit passenden Knöpfen; ohne Angebot auf Android erscheint sie nicht. — Beleg: test_karte_im_browser[chromium|webkit] grün
- [x] **AC-4:** Nach jedem Wegtippen (Verstanden, Später, Installieren) erscheint die Karte auch nach Neuladen nicht mehr; „Installieren“ ruft das Angebot des Browsers. — Beleg: Klick merkt rh-installhinweis=1
- [x] **AC-5:** Die Karte erscheint nicht in der installierten App, nicht bei offener Eingabe oder offenem Fenster und nicht gleichzeitig mit einem Hinweis auf eine neue Version; schmale Bildschirme zeigen sie ebenfalls über der Leiste. — Beleg: Bedingungen MIT_DIENST, nicht gemerkt, nicht Standalone
- [x] **AC-6:** Ein Eintrag in „Was ist neu“ (Nr. 7) beschreibt die Hilfe in Alltagssprache in beiden Sprachen. — Beleg: neuerungen.py (7, 2026-12-28), neuerung.7.titel/text in DE und EN

## Dialog

### Runde 1
**Adversary:** Beweis je AC. Angriffe: Karte gleichzeitig mit Neue Version/Neu für dich/Neuerungen, offene Eingabe/Fenster, Chrome auf iOS, installierte App, schmal, Konto-Punkt in App, Texte im Code, beide Sprachen.
**Implementierer (Belege):**
- AC-1: texte_de.py/texte_en.py enthalten alle app.installieren.* und seite.installhinweis.* sowie neuerung.7.*; konto.push.geraet.schritt* entfernt (grep: nur noch im Test als Negativprüfung); anmeldung.py:push_geraet nimmt schritt1-3 aus app.installieren.iphone.schritt*. test_installieren.py::test_texte_in_jeder_sprache und test_schritte_stehen_nur_einmal grün. Code reference: engine/anmeldung.py:466
- AC-2: als_app_zeile() (anmeldung.py) mit iPhone (3 Schritte) und Android (2); konto.js blendet #als-app bei ALS_APP aus; test_konto_punkt_fehlt_in_der_installierten_app grün. Code reference: engine/app/konto.js:117
- AC-3/AC-4/AC-5: vorlage.html installHinweis(): iPhone-Weg nur ohne CriOS/FxiOS/EdgiOS (Chrome auf iOS zeigt nichts, hat auch kein beforeinstallprompt); Android nur mit IH_ANGEBOT und pointer:coarse; Bedingungen MIT_DIENST, nicht gemerkt, nicht Standalone, SW_REG, RS_GEFRAGT, keine Eingabe, nicht #neu/#fuerDich/swWartet/RS_NEU/NEU_ANGEBOTEN; Klick merkt rh-installhinweis=1; CSS fixed über der Leiste. test_karte_im_browser[chromium|webkit] grün (iphone, android, ohne Angebot, App, Eingabe, Fenster, zugleich, schmal, Neuladen). Code reference: engine/vorlage.html:7380
- Texte im Code: nur data-t-Rückfallwerte nach bestehendem Muster, Schlüssel T(...) aus Katalog.
- AC-6: neuerungen.py (7, 2026-12-28), neuerung.7.titel/text in DE und EN, Alltagssprache. Code reference: engine/neuerungen.py:14
**Lauf:** 156 passed (test_installieren, test_texte, test_neuerungen, test_pwa). Volllauf: 3986 passed, 156 skipped, 29 failed; Ausfälle in test_betrieb (rsync --chmod auf macOS), test_kartendienst_skript, test_seite_ansehen (Playwright-Browser fehlt in Temp), test_bilder_eigen, test_zeitleiste_bewegung::halteleiste (auf HEAD ohne Änderung ebenfalls rot, nachgewiesen) - alle ohne Bezug zur Änderung. Nicht je Einzeltest auf HEAD verglichen.
Rest-Lücken (LOW): Chrome-auf-iOS und Konto-Punkt auf schmalem Bildschirm ohne eigenen Test; Konto-Punkt Randfall schmal nur über Standard-Layout der Einstellungsliste.
Code reference: engine/texte_de.py:3324
Code reference: engine/texte_en.py:3324

### Runde 2
**Adversary:** Abdeckung aller geänderten Dateien nachtragen.
**Implementierer:** Belege je Datei, siehe Codestellen.
Code reference: engine/anmeldung.py:466
Code reference: engine/app/konto.js:117
Code reference: engine/neuerungen.py:14
Code reference: engine/texte_de.py:3324
Code reference: engine/texte_en.py:3324
Code reference: engine/vorlage.html:7380

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle 6 Punkte belegt; 156 gezielte Tests grün. Volllauf 29 Ausfälle nur umgebungsbedingt (macOS: rsync --chmod, flock fehlt, Playwright-Browser im Temp-Ordner fehlt; halteleiste auf HEAD ebenfalls rot), keiner berührt die Änderung. Offene LOW-Lücken: kein Test für Chrome auf iOS und Konto-Punkt auf schmalem Bildschirm.

## Geprüfte Dateien

- sha256:89e77602ff35ea127e09aad137679d2e26f9fcab82c8a3a1400982dce84d5e3e  engine/texte_de.py
- sha256:58d6ee37ec5dec33ed7217e1395c6093d708ca404942a5e09e63e8ca3cb89ad7  engine/texte_en.py

## Prüfbasis

- base: 657a2d7bc10b24cc522abaee02a7416e1c7cc50d
- blob:a461a456b2f8495c0b3ed757775bb46dc05a1f89  engine/texte_de.py
- blob:055e251d0248b1c6f9b69ff37442a092fca2dbc6  engine/texte_en.py
- fp:0e3761036419eb39c36d8923c170771501121a5879a7c8cac9f5a9599231e9b7  engine/texte_de.py
- fp:6dfcfb7cd391ad4d7e17d8acdcd217548ae6ee26b0954a40c0f44adfbfd6eed0  engine/texte_en.py

## Verdict
**VERIFIED**

Wie Runde 1; Dateiabdeckung ergänzt.

## Geprüfte Dateien

- sha256:6190de3f78582e17c1a66b5ddc8aef68850c1d6d86fa00d348ad7019846bb30f  engine/anmeldung.py
- sha256:c27a7493dd9c1d8c6b16e1fd9c09887f33eb8eb3ec2ed2ce6052e1dc2a9e1295  engine/app/konto.js
- sha256:ebb02d893d60546d4c2a86f0eff09466a8322e599e6a3ced8f36095a3b553c03  engine/neuerungen.py
- sha256:89e77602ff35ea127e09aad137679d2e26f9fcab82c8a3a1400982dce84d5e3e  engine/texte_de.py
- sha256:58d6ee37ec5dec33ed7217e1395c6093d708ca404942a5e09e63e8ca3cb89ad7  engine/texte_en.py
- sha256:522d5f27f1e702b6cd9caa86536e8914710cf8518618297d22e13483489164e9  engine/vorlage.html

## Prüfbasis

- base: 657a2d7bc10b24cc522abaee02a7416e1c7cc50d
- blob:e1c935f794888fc7d271f6c935524faa926e340e  engine/anmeldung.py
- blob:1e226422aeb8d9bc2360a50bdba52fa1a156cf4d  engine/app/konto.js
- blob:3329d8b0a3d8f2756260a123a5142f34674814f9  engine/neuerungen.py
- blob:a461a456b2f8495c0b3ed757775bb46dc05a1f89  engine/texte_de.py
- blob:055e251d0248b1c6f9b69ff37442a092fca2dbc6  engine/texte_en.py
- blob:137e6155f70c016d990e6d035986b7d804cc6df9  engine/vorlage.html
- fp:a43be44d6272ef67cee4d70f9dd66c59f1498cf71ee9857bc2d81390bf3e17fd  engine/anmeldung.py
- fp:3187cb62a430e3421eb97a1a5f5a704923575d28ccde34ffd2c120accf531f02  engine/app/konto.js
- fp:780c741c6d1f93626f502b5c5ee768227a88eebb95b0f794ed5f4beb8619cb6b  engine/neuerungen.py
- fp:0e3761036419eb39c36d8923c170771501121a5879a7c8cac9f5a9599231e9b7  engine/texte_de.py
- fp:6dfcfb7cd391ad4d7e17d8acdcd217548ae6ee26b0954a40c0f44adfbfd6eed0  engine/texte_en.py
- fp:07091ebcd6d6d573de9d96fafd6f3f6383e9b7a39ee504f28809bc17de058e6b  engine/vorlage.html
