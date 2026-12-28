# Adversary Dialog — 777-netz-oder-dienst
Spec: docs/specs/fast/fix-777-netz-oder-dienst.md
Datum: 2026-12-28 05:09

## Checkliste
- [x] **AC-1:** Meldet das Gerät kein Netz oder bleibt jede Antwort aus, steht unter der Kopfzeile „Ohne Netz“, auch gleich beim Öffnen aus dem Speicher; bei hängender Verbindung nach der Zeitgrenze von 10 s. — Beleg: 28 passed
- [x] **AC-2:** Antwortet der Dienst mit 502 und einer HTML-Seite, steht dort „Frieda ist gerade gestört“, auch gleich beim Öffnen aus dem Speicher. — Beleg: 28 passed
- [x] **AC-3:** Meldet das Gerät wieder Netz, der Dienst antwortet aber mit 502, wechselt die Zeile zu „gestört“; sie verschwindet erst nach einer gelungenen Antwort des Dienstes. — Beleg: 28 passed
- [x] **AC-4:** Antwortet der Dienst wieder, verschwindet die Zeile ohne Zutun binnen 15 s plus Antwortzeit, und zurückgehaltene Rückmeldungen gehen hinaus, auch ohne Ereignis `online`. — Beleg: 28 passed
- [x] **AC-5:** Eine abgelehnte Eingabe (4xx), ein Fehler nur einer Handlung bei gesundem Dienst oder ein Fehler von GitHub bringt keine Zeile. — Beleg: 28 passed
- [x] **AC-6:** Liefert der Webserver beim Seitenaufruf 502 mit HTML, erscheint der gespeicherte Stand. Ist keiner gespeichert, erscheint ohne Netz wie bei 502 die Ersatzseite mit dem Text zum Fall und einem Knopf, der es erneut versucht. — Beleg: 28 passed
- [x] **AC-7:** Bei einer Störung sagt keine Meldung der Reiseseite „keine Verbindung“; alle neuen Texte gibt es in jeder Sprache. — Beleg: 28 passed
- [x] **AC-8:** Die Zeile verdeckt am Handy (390 px) weder Titel noch Karten, und eine angefangene Eingabe bleibt beim Wechsel der Zeile stehen. — Beleg: 28 passed
- [ ] **AC-9 (nachgelagert):** Nach dem Freischalten zeigt eine echte Reiseseite bei künstlicher 502-Antwort im Prüfbrowser die Zeile „gestört“ und nimmt sie nach echter Antwort weg. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** AC-1 bis AC-8 belegen, dazu Ersatzseite (beide Fälle, hell/dunkel, 390 px, Knopf) und Netzzeile dunkel prüfen.
**Implementierer (Belege, selbst erzeugt):** pytest engine/tests/test_netz_oder_dienst_777.py: 28 passed (Chromium und WebKit). Zusatzlauf test_zeitgrenze_776, test_neuerungen, test_design: 160 passed.
Ersatzseite (eigenes Skript, 390 px): 4 Kombinationen zeigen Titel, Text und Knopf der Spec; Status 503, Cache-Control no-store, kein Querlauf, Knopf 44 px hoch; hell bg rgb(248,248,245), dunkel rgb(21,24,22), Knopf dunkel gruen mit dunkler Schrift. Klick bei weiter kaputtem Dienst: Ersatzseite bleibt, genau 1 Seitenabruf; danach mit ok: die Reiseseite laedt (Titel "Beispielreise ..."). Netzzeile dunkel: Text rgb(240,196,106) auf rgb(58,48,23), lesbar (Bild geprueft).
Code reference: engine/sw.vorlage.js:180
Code reference: engine/bauen.py:1961

### Runde 2
**Adversary:** Wo bricht es? Gleichzeitige Anfragen, schneller Wechsel, Hintergrund, offenes Formular, mehrfaches Senden.
**Implementierer (Belege):** 10 gleichzeitige Anfragen bei 502: 1 Nachfrage api/gesund (NETZ_FRAGT dedupliziert), Zeile "gestört". Nach ok-Antworten: Zeile weg, 1 Nachfrage. Vier online-Ereignisse hintereinander bei zurueckgekehrtem Dienst: genau 1 POST aus dem Ausgang (Kennung, ein gemeinsamer Weg), Ausgang leer. Wechsel gestört, da, gestört, da mit angefangener Rueckmeldung im offenen Fenster: Text bleibt, Fenster bleibt offen, Zeile folgt dem Zustand. Seite im Hintergrund (visibilityState hidden, 46 s vorgestellt): 0 Nachfragen, Zeile bleibt; bei Rueckkehr (visibilitychange) verschwindet sie. Hängende Anfrage im Zustand "gestört": nach 10 s "Ohne Netz" (laut Spec). Lange Übertragung ohne Antwort: nur Nachfrage, Zustand folgt dem Ergebnis. Alle Anfragen der Seite laufen durch anfrage() (einziges fetch in vorlage.html:1332), GitHub (fremde Herkunft) umgeht den Zustand (vorlage.html:1338). Beobachtung (kein Befund): Wird in meiner Fake-Uhr vor(16 s) waehrend einer laufenden Nachfrage vorgestellt, bricht deren 10-s-Zeitgeber ab; das ist ein Artefakt der vorgestellten Uhr, nicht der Umsetzung.
Code reference: engine/vorlage.html:1336
Code reference: engine/neuerungen.py:12
Code reference: engine/texte_de.py:1
Code reference: engine/texte_en.py:1

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Keine Befunde ab MITTEL. AC-1 bis AC-8 belegt (28 + 160 Tests, eigene Browserproben). AC-9 nachgelagert, nicht belegt. Bild: docs/artifacts/777-netz-oder-dienst/adversary-screenshot.png

## Geprüfte Dateien

- sha256:ca0c9e7d1b26643bae8d7e229348d916c23881d92f66c325788ed03219a6a36e  engine/bauen.py
- sha256:ff6a72c7eb7416a0ad6727e5edd1b4f07d2c26d07bd97279d84cf51a55979f4a  engine/neuerungen.py
- sha256:a65cc9b5171d7777192916004c2c2c1d33f100bb177e62b705590d119500e941  engine/sw.vorlage.js
- sha256:dfade905dfe229f6c6012ed302a49b214f6f608ad4a31b283f8dd353ae19b34d  engine/texte_de.py
- sha256:f819c7347ccca5e7879d53550baea4072c3ab6296bc7c8189129a091e49e0c13  engine/texte_en.py
- sha256:bd2fca92d48f5dede1ac90d5a69cb78dc4c434623c7ac5bcba320118339d517a  engine/vorlage.html

## Prüfbasis

- base: 0cf5c753b003f07dfdc2ed8cb9ddff5f9f36401a
- blob:1f0ead78176a84d6daf76bdfeab9c4277ef48551  engine/bauen.py
- blob:e5af0df445cf9ef3154b498900b88a8daaebcf65  engine/neuerungen.py
- blob:af482f7c7ba49b6e35609821377b6e90ab62ceb7  engine/sw.vorlage.js
- blob:ff35f03d33f083d097db010ea8047f18daae86bb  engine/texte_de.py
- blob:f5834b72052d48b1a74e8c5213783df0f5d6dc5f  engine/texte_en.py
- blob:bc70be7d40ff01a845e1f5267b3cbbaeb2f1de61  engine/vorlage.html
- fp:610dad270ffc7b1e2e0f77b1b7c9156352cfd006a7e478999c95c05da744cf8a  engine/bauen.py
- fp:61d625365b6e05eb843478b77704e7a0e92e8660ec7c1f7507c48323613ab6e9  engine/neuerungen.py
- fp:4b23abc1432ec1fc181e70ebdbe8cb9373cac63b239c64bd558b3bfac2e0a91e  engine/sw.vorlage.js
- fp:a9a991fe099ab4c9dc8b7c4f79602099a260589fd5c5aee1aba531d098d0163b  engine/texte_de.py
- fp:a2718e50838380caa57c1018811fa027b2ce12e5cf2bbcfebfa1ceeec5167c0a  engine/texte_en.py
- fp:bfba53bb718510c831a13ed82b2307b45ca2ca9e4c278e9981a6c67667fc2ff4  engine/vorlage.html
