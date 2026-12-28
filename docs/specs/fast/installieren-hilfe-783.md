# Mini-Spec: installieren-hilfe-783

Issue #783 (PWA-24, BED-01, BED-02, BED-09). Vorgabe des Leitstands steht als Kommentar am Issue.

## Was ändert sich

- Mein Konto: neuer Punkt „Als App installieren“ in der Liste der Einstellungen (nach „Angemeldete Geräte“) mit den Schritten für iPhone/iPad und Android. In der installierten App blendet `engine/app/konto.js` ihn aus.
- Die Schritte bei den Benachrichtigungen kommen aus denselben Textschlüsseln (`app.installieren.iphone.schritt1-3`); die doppelten `konto.push.geraet.schritt1-3` entfallen.
- Reiseseite: einmalige Karte „Frieda als App“ am unteren Rand über der Leiste. iPhone/iPad (Safari): Hinweis mit „Verstanden“. Android: nur wenn der Browser die Installation anbietet, mit „Später“ und „Installieren“. Jedes Wegtippen merkt sich das Gerät, die Karte kommt nie wieder.
- Die Karte erscheint nie in der installierten App, nie bei offener Eingabe oder offenem Fenster, nie zugleich mit „Neue Version“, „Neu für dich“ oder den Neuerungen.
- Texte in Deutsch und Englisch, Eintrag „Was ist neu“ (Nr. 7).

## Was darf sich nicht ändern

- Schalter für Benachrichtigungen funktioniert wie bisher; Offline-Verhalten und Service Worker bleiben.

## Acceptance Criteria

- **AC-1:** Alle neuen Texte stehen in jeder Sprache; die Schritte bei den Benachrichtigungen verwenden dieselben Schlüssel wie der Punkt im Konto.
- **AC-2:** Mein Konto zeigt den Punkt „Als App installieren“ mit beiden Wegen im Browser und blendet ihn in der installierten App aus.
- **AC-3:** Auf der Reiseseite erscheint die Karte auf iPhone (Safari) und Android (mit Angebot des Browsers) über der Leiste, im Bild, mit passenden Knöpfen; ohne Angebot auf Android erscheint sie nicht.
- **AC-4:** Nach jedem Wegtippen (Verstanden, Später, Installieren) erscheint die Karte auch nach Neuladen nicht mehr; „Installieren“ ruft das Angebot des Browsers.
- **AC-5:** Die Karte erscheint nicht in der installierten App, nicht bei offener Eingabe oder offenem Fenster und nicht gleichzeitig mit einem Hinweis auf eine neue Version; schmale Bildschirme zeigen sie ebenfalls über der Leiste.
- **AC-6:** Ein Eintrag in „Was ist neu“ (Nr. 7) beschreibt die Hilfe in Alltagssprache in beiden Sprachen.

## Scope

Konto-Seite (`engine/anmeldung.py`, `engine/app/konto.js`), Reiseseite (`engine/vorlage.html`), Texte (`engine/texte_de.py`, `engine/texte_en.py`), `engine/neuerungen.py`, Doku (`docs/design.md`, Funktionsseite).

## Definition of Done

Alle AC belegt, Tests grün (neu: `engine/tests/test_installieren.py`, bestehende Text-, Neuerungs-, Offline-Tests), Durchlauf im Browser belegt, Bild im Issue, Doku nachgezogen.

## Test Plan

`engine/tests/test_installieren.py` (Texte, Konto-Punkt, Karte im Browser für Chromium und WebKit mit iPhone/Android/installierter App/Eingabe/Fenster/neuer Version/schmal), dazu `test_texte.py`, `test_neuerungen.py`, `test_pwa.py`.
