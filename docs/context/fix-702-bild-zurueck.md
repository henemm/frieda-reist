# Kontext: #702 Entferntes Bild gelangt durch einen laufenden Abruf zurück in den alten Speicher

## Request Summary

Beim Lesen für #654 ist aufgefallen: `ausSpeicher` im Service Worker legt jede gelungene Antwort ohne weitere Prüfung in den Speicher seines Stands. Läuft beim alten (aktiven) Worker gerade der Abruf eines Bildes, und entfernt die Installation des neuen Stands dieses Bild (`bilderVergessen`, #582 AC-15), bevor die Antwort ankommt, dann liegt das Bild danach wieder im alten Speicher. Dort bleibt es, bis der neue Stand übernimmt („Aktualisieren“; `activate` löscht den alten Speicher). Laut Issue: nachstellen, beheben, wenn es sich bestätigt, sonst mit Begründung schließen.

## Related Files

| Datei | Bedeutung |
|---|---|
| `engine/sw.vorlage.js:35-67` | `install`: öffnet die bisherigen Speicher (`alt`) und ruft `bilderVergessen(alt)` auf (Z. 46) |
| `engine/sw.vorlage.js:69-80` | `bilderVergessen`: entfernt aus den alten Speichern jedes `medien/bilder/…`, das `BILDER_JETZT` des neuen Stands nicht kennt |
| `engine/sw.vorlage.js:140-155` | `ausSpeicher`: Speicher-Fehltreffer → `fetch` → `cache.put(req, r.clone())` ohne Prüfung (Z. 146, nicht abgewartet) |
| `engine/sw.vorlage.js:96-104` | `activate`: löscht alle anderen Speicher der Reise |
| `engine/tests/test_bilder_eigen.py:1374-1434` | `_Server`: Testserver mit Protokoll und einspielbaren Fehlern (#654) |
| `engine/tests/test_bilder_eigen.py:1601-1643` | `_sw_ablauf`, `_sw_pruefen`, `test_browser_service_worker_vergisst_geloeschtes_bild` (AC-15, chromium + webkit) |
| `engine/tests/seiten_bilder_eigen.mjs:303-385` | Art `sw` des Browserskripts (Laden, neuer Stand, update(), Zählen) |
| `engine/tests/test_wackel_654.py` | nutzt `_Server` und `_sw_ablauf` mit Fehlern; darf nicht brechen |
| `docs/specs/oberflaeche/bilder-582-eigene-fotos.md:280` | AC-15 |

## Existing Patterns

- Browser-Nachweise zum Service Worker laufen über `seiten_bilder_eigen.mjs` mit Playwright, beide Engines (chromium, webkit).
- Einspielbare Fehler hängen als Schalter an `_Server` (`abbrechen`, `zeit_behalten`).
- Der alte Worker kennt den neuen Stand nicht; er sieht nur `self.registration.installing` / `.waiting`.

## Analyse (Root Cause, aus dem Code)

Ablauf, der zum Fehler führt:
1. Ein großes Bild ist nicht vorab gespeichert (wird erst beim Ansehen geladen) → `ausSpeicher` geht ins Netz.
2. Der Server antwortet langsam (großes Foto, schwaches Netz).
3. Inzwischen ist der neue Stand veröffentlicht; `update()` installiert den neuen Worker, `bilderVergessen` räumt die alten Speicher.
4. Die Antwort kommt an, Z. 146 legt sie in `SPEICHER` des alten Stands. Niemand räumt sie mehr weg, bis `activate`.

Andere mögliche Wege geprüft:
- Die Installation kopiert aus alten Speichern nur Einträge aus `DATEIEN` des neuen Stands; ein entferntes Bild steht dort nicht → kein Weg.
- Spätere neue Abrufe des alten Workers nach dem Entfernen: Der Server hat die Datei nicht mehr → 404, `r.ok` falsch, nichts gespeichert.
- `bereich()` speichert nichts.

Also bleibt genau der Weg über einen laufenden Abruf.

## Lösungsansatz (Empfehlung)

In `ausSpeicher` nach dem `cache.put` eines Bildes (`medien/bilder/…`) prüfen, ob schon ein neuerer Worker installiert wird oder wartet (`self.registration.installing || self.registration.waiting`); wenn ja, den Eintrag aus dem eigenen (alten) Speicher wieder entfernen.

Warum ohne Lücke: Der Browser setzt `registration.installing`, bevor das `install`-Ereignis läuft. Entweder ist er also bei der Prüfung nach dem abgeschlossenen `put` schon gesetzt (dann entfernt der alte Worker den Eintrag selbst), oder die Installation beginnt erst danach (dann ist der Eintrag schon da, und `bilderVergessen` sieht ihn). Die Prüfung vor dem `put` allein reicht nicht.

Kosten: Solange ein neuer Stand auf „Aktualisieren“ wartet, behält der alte Stand neu angesehene große Bilder nicht für offline. Sie kommen weiter aus dem Netz. Nach „Aktualisieren“ ist ohnehin der neue Speicher zuständig. Dafür braucht es keinen Austausch zwischen den Workern.

## Nachweis (geplant)

Neue Art `sw-laufend` im Browserskript plus Schalter am Testserver: Der Server liest das Bild beim Eingang der Anfrage, hält die Antwort aber zurück, bis das Skript eine Freigabe-Adresse aufruft. Ablauf: Bild aus den Speichern nehmen (simuliert ein noch nicht angesehenes großes Bild), Abruf aus der Seite starten, neuen Stand hinlegen, `update()` bis ein Worker wartet, freigeben, Abruf abwarten, kurz warten, zählen. Rot vor dem Fix (Bild liegt wieder im Speicher), grün danach; chromium und webkit.

## Dependencies / Dependents

- Keine neuen Bibliotheken. `sw.vorlage.js` wird von `bauen.py` in jede Reise geschrieben; ein neuer Stand der Software erzeugt eine neue sw.js (normaler Update-Weg).
- Kein Datenformat betroffen → kein `nachziehen`. Keine sichtbaren Texte → keine Textkataloge, keine Info-Unterseite.

## Risks

- Testzeit: ein weiterer Browserlauf je Engine (~10–20 s).
- webkit-Eigenheiten bei `registration.waiting` im Worker; der bestehende AC-15-Test zeigt, dass Warten und Zustände dort funktionieren.
- Aufräumen nach `put` ist nicht abgewartet (wie bisher); der Test wartet daher eine feste kurze Zeit vor dem Zählen.

## Analysis

**Type:** Bugfix (bestätigt durch Code-Lektüre und Gegenprüfung; Nachweis folgt als roter Browsertest).

**Gegenprüfung (analysis-challenger):** Die Ursache stimmt, und es gibt keinen weiteren Weg. Der erste Lösungsansatz (`registration.installing/waiting` nach dem `put` prüfen) hat aber zwei Lücken:
1. Das `registration`-Objekt im alten Worker zieht der Browser asynchron nach. Die Spezifikation garantiert also nicht, dass der alte Worker sofort sieht, dass schon ein neuer Worker installiert wird. Dadurch bleibt ein kleines Restfenster.
2. Der Ansatz löscht auch noch gültige Bilder. Wartet ein neuer Stand lange (ein offenes Fenster, nie „Aktualisieren“), speichert der alte Stand gar keine großen Bilder mehr offline.
Außerdem wird `cache.put` heute nicht abgewartet. Die Prüfung danach muss am Fetch-Ereignis hängen (`event.waitUntil`), sonst kann der Browser den Worker vorher beenden.

**Technical Approach (gewählt): Bilderliste als gemeinsame Markierung im Cache Storage**
- `install` schreibt vor `bilderVergessen` die Liste der Bilder des neuen Stands (`BILDER_JETZT` als volle Pfade) in einen eigenen Speicher `"rh-bilder:" + scope`, Eintrag `scope + "bilder.json"`. Bewusst nicht unter `PREFIX`: Dann zählt der Eintrag nicht zu den Speichern der Stände, `activate` räumt ihn nicht ab, und er erscheint nicht in `alt`.
- `ausSpeicher` legt Antworten über eine neue Funktion `merken` ab, abgesichert mit `event.waitUntil`. `merken` wartet das `put` ab. Bei einem Bild liest sie danach die Liste und entfernt den Eintrag wieder aus dem eigenen Speicher, wenn eine Liste da ist und den Pfad nicht enthält.
- `umziehen` löscht auch den Speicher der Liste.
- Warum ohne Lücke: Cache Storage ist ein gemeinsamer Speicher des Ursprungs, die Vorgänge sind geordnet. Liest der alte Worker die Liste vor dem Schreiben, ist sein `put` schon abgeschlossen, und `bilderVergessen`, das nach dem Schreiben läuft, sieht den Eintrag. Liest er danach, findet er den Pfad nicht und löscht selbst.
- Nebenwirkung: Gelöscht werden nur Bilder, die der neueste installierte Stand nicht mehr kennt. Gültige Bilder bleiben offline verfügbar, auch wenn ein neuer Stand lange wartet. Scheitert eine Installation, bleibt deren Liste stehen. Bilder, die nur sie entfernt, sind dann auch auf dem Server weg, sodass dabei nichts verloren geht.
- Übergang: Wirksam ist der Schutz erst, wenn schon der *alte* Worker diesen Stand der Software hat, also ab dem übernächsten Stand eines Geräts. Ohne Austausch zwischen den Workern geht das nicht anders. Bis dahin räumt `activate` wie bisher spätestens bei „Aktualisieren“ ab.

**Affected Files**
| Datei | Change |
|---|---|
| `engine/sw.vorlage.js` | MODIFY: Liste schreiben (install), `merken` (ausSpeicher, fetch), umziehen, Kopfkommentar (~20 LoC) |
| `engine/tests/test_bilder_eigen.py` | MODIFY: `_Server` mit zurückgehaltener Bildantwort und Freigabe, neuer Browsertest (chromium, webkit) (~50 LoC) |
| `engine/tests/seiten_bilder_eigen.mjs` | MODIFY: neue Art `sw-laufend` (~45 LoC) |
| `docs/specs/oberflaeche/bilder-582-eigene-fotos.md` | MODIFY: Ergänzung zu AC-15 (laufender Abruf, #702) |

**Scope/Risk:** 4 Dateien, ~130 LoC. Mittel: Der Offline-Speicher jeder Reise-Seite ist betroffen, sonst nichts. Keine Texte, kein Datenformat, kein Deploy-Modul.

**Grenze des Nachweises:** Der Browsertest stellt den Wettlauf mit zurückgehaltener Antwort nach (rot vor dem Fix). Ein Restfenster durch Prozess-Timing lässt sich nicht testen; dafür gibt es die Begründung zur Ordnung oben.

**Open Questions:** keine (rein technisch, kein sichtbarer Unterschied).
