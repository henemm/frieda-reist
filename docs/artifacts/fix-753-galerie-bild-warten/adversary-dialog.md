# Adversary Dialog — fix-753-galerie-bild-warten
Spec: docs/specs/fast/fix-753-galerie-bild-warten.md
Datum: 2026-12-02 04:08

## Checkliste
- [x] AC-1: Mit Abspielrate 1/3 ist der neue Fall vor der Änderung des Wartens rot (`bildUnten` None oder Bild noch nicht eingepasst) und danach grün.
- [x] AC-2: `test_galerie_im_browser` bleibt in allen Sprachen und auf beiden Seiten grün; das Testmodul fünfmal hintereinander ohne Fehler.
- [x] AC-3: Gesamte Tests grün (`engine/.venv/bin/python -m pytest -q -n auto engine/tests`).

## Dialog

### Runde 1
**Adversary:** Ich glaube den Belegen nicht und stelle AC-1 selbst nach. Die .mjs aus 97d31b8 (RED-Stand, nur Abspielrate-Argument, ohne Warten)
temporär eingesetzt, nur `-k langsame_animation`: `1 failed, 6 deselected in 17 s`, Fehlschlag in `FAILED
engine/tests/test_infoseite_galerie_711.py::test_galerie_im_browser_langsame_animation`. Danach `git checkout HEAD -- engine/tests/info_galerie_711.mjs`:
`1 passed`. `git status` danach ohne Änderung an versionierten Dateien (nur untracked .claude/ und docs/). Mit dem alten Skript rot, mit dem neuen grün: die
Ursache (feste Wartezeit) ist behoben, und der neue Fall ist kein Scheinfall, weil er ohne das Warten wirklich scheitert.
AC-2: `pytest -q engine/tests/test_infoseite_galerie_711.py` zweimal selbst gelaufen: je `7 passed in 90 s` (sechs Sprach-/Seitenfälle plus der neue Fall).
Die Spec-Forderung „fünfmal“ stützt sich auf green-output.txt (5 Läufe); eigene 2 Läufe bestätigen sie, die restlichen 3 nicht neu gelaufen.
AC-3: CI-Lauf 46797134570: `gh pr checks 754` zeigt `tests (leer)` pass, `tests (instanz)` pass, `gitleaks` pass. Der lokale macOS-Gesamtlauf
(`101 failed, 3542 passed, 156 skipped, 41 errors`) hat keinen Fehlschlag in einem Galerie-Test; `grep galerie` im macOS-Protokoll: 0 Treffer. Die
Fehlschläge sind test_units*, test_nginx*, test_kartendienst* (Linux-Betrieb, systemd/nginx/sudo), test_seite_ansehen (Playwright-Browserpfad) und
test_zeitleiste_bewegung (Vorlagenbild aus Linux). Keiner berührt Galerie oder die geänderten Dateien; der Fix ändert nur diese zwei Testdateien.
Angriff auf „keine Zusicherung gelockert“: Diff der .py-Datei gelesen. Die Zusicherungen des bestehenden Tests sind wörtlich in `pruefe_schmal` verschoben
(`zahl`-Gleichheit, `bildUnten is not None`, `bildUnten <= oben + 1`, `verkleinert`), nichts entfernt, keine Toleranz vergrößert. Im Test selbst bleiben die
Zusicherungen für handy/rechner/schnell/taste unverändert; `galerie_messen` behält `returncode == 0` und `fehler == []`.
**Implementierer:** (aus dem Diff/Protokoll) `engine/app/galerie.js`, `engine/anmeldung.py`, Texte: `git diff e3612a0..HEAD --stat` über diese Pfade leer; der
Fix umfasst nur die .mjs, die .py und Artefakte.

### Runde 2
**Adversary:** Schwachstellensuche im Warten. (a) Kann `stehend()` bei Zeitüberschreitung eine Zusicherung verdecken? Nein: die Funktion kehrt nach 10 s
ohne Fehler zurück und `streifen(p)` misst trotzdem; ein nicht stehendes Bild liefert `bildUnten: null` oder einen zu tiefen Wert, und `pruefe_schmal`
verlangt `bildUnten is not None` und `<= oben + 1`. Für `offen`/`weiter` prüft die .py-Datei die Messwerte unverändert. Das Warten kann also nur
Wettläufe verhindern, nie ein echtes Fehlverhalten (Bild bleibt zu tief oder fehlt) in Grün verwandeln. Das Restrisiko: Die Zeitgrenze (10 s) ist
Obergrenze für Wartezeit, bei dauerhaft kaputter Seite wird der Test 10 s je Messstelle langsamer, aber rot (Subprozess-Timeout 180 s bleibt).
(b) Greift das Warten an allen genannten Messstellen? `stehend(p)` steht vor `offen` (Zeile 69), `weiter` (73), `schnell` (84), `taste` (93), jedem Bild bei
320 px (105), vor dem Verkleinern (116) und vor `verkleinert` (119); `geschlossen(p)` nach jedem Escape bei den Zeilen nach 76, 87, 96, 108 (alle vier
Fälle mit Escape plus festem 700-ms-Warten). Das letzte Escape nach `verkleinert` hat kein `geschlossen`, danach folgt aber nur `c.close()`/Schleifenende
(neuer Kontext je Breite), kein Messschritt. Auf der Breite 1280 laufen nur die Reihenmessungen, die Großansicht-Schritte liegen im Handy-Zweig.
(c) Falsch-grün-Kandidat: `stehend` verlangt zwei gleiche, nicht-null Unterkanten im Abstand von 100 ms. Eine kurze Ruhe mitten in der Animation (Easing-Ende)
könnte das erfüllen; der Fall bei 1/3 Geschwindigkeit hat das nicht ausgelöst (RED/GREEN-Lauf sauber, 3 eigene Läufe des Moduls plus 5 im Beleg). Außerdem
bleibt der feste Wartezeit-Untergrund. Bewertung: kein Fehler, nur theoretisches Restrisiko, kein Befund.
(d) Spec-Detail „im gezeigten Bild“: Der Filter nimmt irgendein `img.pswp__img` ohne Platzhalter, dessen `left` im Sichtbereich liegt, identisch zum Filter in
`streifen()`, damit wird dasselbe Bild gewartet und gemessen. Bei `weiter` könnte kurz noch das alte Bild linksbündig liegen (left >= -2); das feste
600-ms-Warten davor und die Folgeprüfung `zahl`/`bildAlt` in der .py-Datei fangen eine falsche Messung ab (rot, nicht grün).
**Implementierer:** Keine Gegenmaßnahme nötig; die Wartezeiten sind eine Untergrenze, die Zusicherungen unverändert.

Strukturierte Bestätigungen:

Confirmation:
  AC: AC-1
  Code reference: engine/tests/info_galerie_711.mjs:27
  Evidence: `stehend()` wartet auf geladenes `img.pswp__img` im Sichtbereich mit stabiler Unterkante; ohne es (Stand 97d31b8) scheitert der neue Fall, mit ihm läuft er grün (eigener Lauf: 1 failed vs. 1 passed).
  Status: CONFIRMED

Confirmation:
  AC: AC-1
  Code reference: engine/tests/test_infoseite_galerie_711.py:111
  Evidence: `test_galerie_im_browser_langsame_animation` ruft `galerie_messen(..., abspielrate=1 / 3)` und `pruefe_schmal` für 390 px mit denselben Zusicherungen wie der bestehende Test.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: engine/tests/test_infoseite_galerie_711.py:101
  Evidence: `pruefe_schmal` enthält die unveränderten Zusicherungen (`bildUnten is not None`, `<= oben + 1`, `zahl`); `test_galerie_im_browser` ruft sie auf. Zwei eigene Läufe des Moduls je 7 passed.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: engine/tests/info_galerie_711.mjs:69
  Evidence: Warten an allen Messstellen (Zeilen 69, 73, 84, 93, 105, 116, 119); `geschlossen()` nach jedem Escape; Abspielrate nur bei Argument kleiner 1 (Vorgabe 1 unverändert für die bestehenden Fälle).
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: engine/tests/test_infoseite_galerie_711.py:91
  Evidence: CI-Lauf 46797134570 (PR 754) in beiden Pflichtjobs grün; der lokale macOS-Lauf hat keinen Galerie-Fehlschlag, die Fehlschläge sind Linux-Betriebs- und Umgebungsfälle ohne Bezug zu den geänderten Dateien.
  Status: CONFIRMED

Befunde: keine (kein Finding mit Schweregrad CRITICAL bis MEDIUM). Hinweis (LOW, kein Befund): Stabilitätsprüfung mit zwei gleichen Messungen ist heuristisch;
siehe Runde 2 (c).

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`). Der Fix ändert nur Testcode und schreibt kein Feld in Produktionscode; keine Verdachtszeilen.

## Verdict

Tests: AC-1 selbst nachgestellt (RED 1 failed, GREEN 1 passed); Testmodul 2x 7 passed lokal (5x laut green-output.txt); CI-Lauf grün (tests (leer), tests (instanz), gitleaks). Keine Regression: engine/app/galerie.js, engine/anmeldung.py und Texte unverändert; keine Zusicherung gelockert.
Checklist: 3/3 points proven.

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:9fcc463db77b94c0e77a65f17f10ee7cbb1b1f3a67ea828b5be2f33033e7170d  engine/tests/info_galerie_711.mjs
- sha256:f3755c54f261210c68cab4cd4d399a53602f281ecc1838631c7d937ed63bdcb1  engine/tests/test_infoseite_galerie_711.py

## Prüfbasis

- base: e3612a067838a805de590d7b508ca79ea769de20
- blob:c9d2f79543a103274a5824869582bdd0c9e4b85b  engine/tests/info_galerie_711.mjs
- blob:4019f8b7e5c8fedd1b1ff18cf74a4baee7f28939  engine/tests/test_infoseite_galerie_711.py

## Geprüfte Dateien

- sha256:9fcc463db77b94c0e77a65f17f10ee7cbb1b1f3a67ea828b5be2f33033e7170d  engine/tests/info_galerie_711.mjs
- sha256:f3755c54f261210c68cab4cd4d399a53602f281ecc1838631c7d937ed63bdcb1  engine/tests/test_infoseite_galerie_711.py

## Prüfbasis

- base: e3612a067838a805de590d7b508ca79ea769de20
- blob:c9d2f79543a103274a5824869582bdd0c9e4b85b  engine/tests/info_galerie_711.mjs
- blob:4019f8b7e5c8fedd1b1ff18cf74a4baee7f28939  engine/tests/test_infoseite_galerie_711.py
