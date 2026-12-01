# Kontext: #737 Wackeltest `test_sw_sofortige_uebernahme_rot`, Bild nach dem Update noch im Speicher

## Request Summary

In der CI (Lauf 46029053153, Job `tests (instanz)`, Versuch 1) schlug `test_wackel_654.py::test_sw_sofortige_uebernahme_rot[chromium]` einmal fehl. Beim Wiederholen war er grün. Der PR änderte nichts am Service Worker. Meldung:

```
assert e["fehler"] == [] and e["vorher"] > 0 and e["nachher"] == 0, e
{'fehler': [], 'vorher': 2, 'nachher': 2, 'updateFehler': [], ...}
```

`nachher == vorher == 2` heißt: Als das Skript zählte, war der alte Speicher noch unverändert da. Die Zustände der Worker sind in der Meldung abgeschnitten.

## Related Files

| Datei | Bedeutung |
|---|---|
| `engine/tests/test_wackel_654.py:124-135` | Gegenprobe AC-6: neuer Stand ohne `bilderVergessen`, mit `skipWaiting()` im `install` |
| `engine/tests/test_bilder_eigen.py:1625-1631` | `_sw_ablauf` ruft das Browserskript in der Art `sw` auf |
| `engine/tests/seiten_bilder_eigen.mjs:306-378` | Art `sw`: `neuerWorker` (Zeile ~350), `aufgeraeumt` (Zeile ~359), Zählen |
| `engine/sw.vorlage.js:104-112` | `activate`: löscht die alten Speicher, dann `clients.claim()` |
| `docs/specs/betrieb/wackelige-browsertests-654.md:135` | AC-6 |

## Existing Patterns

- `neuerWorker(alt, ende)` gilt als „entschieden“, sobald zweimal hintereinander (Abstand rund 100 ms plus Rundreise der Nachrichten) derselbe Zustand gemeldet wird und dabei ein Worker wartet oder ein anderer aktiv ist. Laut Kommentar „wartet auch ein Worker, der sofort übernimmt, für einen Augenblick“.
- `aufgeraeumt` wartet nur, solange `reg.active.state === "activating"` ist.
- Für zurückgehaltene Antworten gibt es seit #702 `_Server(zurueckhalten=…)` mit `/__scharf` und `/__freigabe`.

## Analysis

**Type:** Bug im Test (Messskript), nicht im Produkt.

**Root Cause:** Ruft der neue Worker `skipWaiting()` auf, aktiviert Chromium ihn trotzdem erst, wenn der alte Worker keine laufenden Ereignisse mehr hat, etwa ein Abruf der eben neu geladenen Seite. Unter Last in der CI kann das länger dauern als das Fenster von zweimal gleichem Zustand. Dann liefert `neuerWorker` den Zustand „neuer wartet, alter aktiv“. `aufgeraeumt` sieht beim alten aktiven Worker den Zustand `activated` und wartet nicht. Das Skript zählt also, bevor `activate` den alten Speicher gelöscht hat: `nachher == vorher`. Die Software ist in Ordnung: Die Prüfung `_sw_pruefen` würde diesen Zustand für AC-15 sogar als gültig ansehen. Nur die Gegenprobe AC-6 erwartet die Übernahme, und das Skript wartet nicht darauf.

Andere Wege geprüft:
- Ein neu angelegter alter Speicher kommt nicht in Frage. Das Bild fehlt auf dem Server (404), und ein neu angelegter Speicher hätte nicht genau die beiden alten Einträge.
- Ein Fehler von `update()` scheidet aus, denn `updateFehler` ist leer.

**Technical Approach:** Das Messskript bekommt einen optionalen Schalter „Übernahme erwarten“. Ist er gesetzt, gilt `neuerWorker` erst als entschieden, wenn ein anderer Worker aktiv ist (bis zur Frist). `_sw_ablauf` reicht den Schalter durch, und nur die Gegenprobe AC-6 setzt ihn. Die übrigen Aufrufe (AC-15, #654-Proben) bleiben unverändert. Ihr Fall, ein dauerhaft wartender Worker, darf nicht bis zur Frist warten.

**Nachweis (RED):** Eine Variante der Gegenprobe hält während des Updates eine Anfrage der Seite beim alten Worker fest. Dazu dient der Testserver mit zurückgehaltener Antwort, freigegeben nach rund 2 s. Die Aktivierung verzögert sich dann deterministisch, und ohne den Schalter zählt das Skript zu früh (`nachher == 2`). Mit dem Schalter ist das Ergebnis 0. Dafür bekommt die Art `sw` ein optionales Argument: einen Pfad, den die Seite vor dem Anstoß abruft, ohne auf die Antwort zu warten.

**Affected Files**
| Datei | Change |
|---|---|
| `engine/tests/seiten_bilder_eigen.mjs` | MODIFY: Art `sw`, optionale Argumente „Übernahme erwarten“ und „Abruf während des Updates“ (~15 LoC) |
| `engine/tests/test_bilder_eigen.py` | MODIFY: `_sw_ablauf(..., uebernahme=False, abruf=None)` (~5 LoC) |
| `engine/tests/test_wackel_654.py` | MODIFY: AC-6 setzt den Schalter, neue Probe mit festgehaltenem Abruf (~25 LoC) |
| `docs/specs/betrieb/wackelige-browsertests-654.md` | MODIFY: Changelog/AC-6-Ergänzung |

**Scope/Risk:** 3 Testdateien plus Spec-Ergänzung, ~50 LoC. Niedrig: Es ändert sich nur das Testwerkzeug, das Produkt bleibt unberührt.

**Dependencies:** `test_bilder_eigen.py` (AC-15) und `test_wackel_654.py` nutzen `_sw_ablauf`. Ohne Schalter bleibt das Verhalten gleich.

**Risks:** Ob WebKit die Aktivierung bei laufendem Abruf ebenso verzögert, ist offen. Die neue Probe prüft daher nur die Reihenfolge „erst Übernahme, dann zählen“, nicht die Dauer der Verzögerung.

**Open Questions:** keine (rein technisch).
