---
entity_id: release-pruefen-zusammengelegt-705
type: bugfix
created: 2026-12-01
updated: 2026-12-01
status: draft
workflow: fix-705-pruefen-webkit
---

# „Auf Neueres prüfen“ meldet fälschlich „Server aktuell“, wenn der Browser die Prüfung zusammenlegt (#705)

Grundlage: `docs/context/fix-705-pruefen-webkit.md` (Ursache, Nachweis, Analyse). Verwandt: #154 und #64 (Ablauf der Updates in `pwa_browser.mjs`), #654 (anderer wackeliger Test, nur der Anstoß wird wiederholt).

## Approval

- [ ] Approved

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Es ändert sich nur der Ablauf einer Prüfung auf einen neuen Stand in der Seitenvorlage, dazu der Testserver und ein Browser-Skript. Keine Grundform, kein Baustein, keine Reisedaten, keine Schnittstelle und kein sichtbarer Text. Der Kern (ADR-0001) bleibt unberührt.

## Purpose

Wer eine Reise-Seite öffnet und sofort „Auf Neueres prüfen“ tippt, kann ein falsches „Server aktuell“ bekommen, obwohl ein neuer Stand bereitliegt. Dasselbe gilt für „Aktualisieren“ im Hinweis oben, das dann ohne den neuen Stand neu lädt. Künftig gilt: Findet die Prüfung nichts, fragt die Seite einmal erneut nach, damit ein vom Browser zusammengelegter Auftrag den Klick nicht um seine Antwort bringt. Sichtbar ändert sich dabei nur, dass die falsche Meldung ausbleibt.

## Ursache (im Code belegt)

Nach dem Laden einer Seite unter einem Service Worker prüft der Browser von sich aus auf ein Update. Ruft die Seite `registration.update()` auf, solange diese Prüfung noch läuft, legt der Browser beide Aufträge zusammen (Spezifikation „Schedule Job“). Das Ergebnis des Klicks ist dann das der älteren Prüfung. Hat diese `sw.js` vor dem neuen Stand gelesen, gibt es weder einen `installing`- noch einen `waiting`-Worker. `swPruefen()` (`engine/vorlage.html`, Z. 6940) ruft `update()` nur einmal auf und meldet dann „Server aktuell“. Der Nachweis in Chromium (Testserver verzögert `sw.js` um 1,5 s): dreimal von drei Versuchen `installing=false, waiting=false`; ein zweites `update()` danach findet den neuen Stand. Im CI-Lauf mit WebKit (Last) fiel der Klick auf die Prüfung des Browsers.

## Source

- **File:** `engine/vorlage.html`, `engine/tests/test_pwa.py`, `engine/tests/pwa_browser.mjs`
- **Identifier:** `async function swPruefen` (Seite); Testserver-Handler in `test_offline_im_browser` mit neuem Pfad `/__verz/<ms>` (Python); Schritt „neu2“ (Skript)

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `releasePruefen()` | Seite | „Auf Neueres prüfen“ im Fuß; ruft `swPruefen()`, Schnittstelle unverändert |
| `standLaden()` | Seite | „Aktualisieren“ im Hinweis oben; ruft `swPruefen()`, Schnittstelle unverändert |
| `swWartet()`, `SW_REG` | Seite | liefern den wartenden Worker bzw. die Registrierung; unverändert |
| `ServiceWorkerRegistration.update()` | Plattform | löst die Prüfung aus; der Browser legt gleichwertige offene Aufträge zusammen |
| `navigator.onLine` | Plattform | bestimmt, ob überhaupt geprüft wird; unverändert |
| `/__netz/`, `/__log/` | Testserver | vorhandene Hilfspfade im Test; müssen unverändert funktionieren |
| Playwright (Chromium, WebKit) | extern | Browsertest lokal und in der CI |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `engine/vorlage.html` | MODIFY | `swPruefen()`: zweites `update()`, wenn das erste weder `installing` noch `waiting` ergab und das Gerät online ist |
| `engine/tests/test_pwa.py` | MODIFY | Testserver bekommt `/__verz/<ms>`: `sw.js` wird verzögert geliefert, Inhalt wie beim Eintreffen der Anfrage |
| `engine/tests/pwa_browser.mjs` | MODIFY | Schritt „neu2“ stellt die Lage gezielt her (statt Zufall der CI) |

Dazu Unterlagen unter `docs/` (Kontext, diese Spec). Unverändert bleiben die übrige Engine, `sw.vorlage.js`, die Texte, `docs/funktionen/`, die Info-Seiten, `betrieb/` und das Datenformat (kein `nachziehen` nötig).

### Estimated Changes

- Files: 3 (dazu Unterlagen)
- LoC: etwa +25/-1 (Seite rund +3, Testserver rund +10, Skript rund +8). Grenze ±250.

### Out of Scope

- Immer zweimal prüfen (unnötige Anfrage bei jedem Klick).
- Nur den Test warten lassen, bis die Prüfung des Browsers vorbei ist (verdeckt den Fehler der Seite).
- Längeres Zeitlimit im Test (im Issue ausgeschlossen).
- Änderungen an der Meldung, den Texten oder der Anzeige des Hinweises.

## Implementation Details

Nach `await SW_REG.update()` in `swPruefen()`: Gibt es weder `SW_REG.installing` noch `SW_REG.waiting` und ist `navigator.onLine` gesetzt, folgt ein zweites `await SW_REG.update()` (Fehler wie beim ersten Aufruf abgefangen). Der erste Auftrag ist zu diesem Zeitpunkt erledigt, der zweite ist also ein eigener Auftrag und liest `sw.js` nach dem Klick. Danach läuft wie bisher: `installing` abwarten (mit Zeitlimit), dann `swWartet()`. Es gibt genau eine Wiederholung, keine Schleife.

Testserver: `/__verz/<ms>` setzt eine Verzögerung für Antworten auf `sw.js` (`/__verz/0` schaltet sie aus). Der Handler liest den Inhalt, sobald die Anfrage eintrifft, und antwortet erst nach der Verzögerung; das entspricht einer schon laufenden Prüfung des Browsers, die den alten Stand gelesen hat. Die Anfrage steht dabei sofort im Protokoll (`/__log/zeigen`), das Skript wartet auf diesen Zustand statt auf feste Zeiten (#154).

Skript, Schritt „neu2“: Verzögerung an, Prüfung per `update()` anstoßen, warten bis die `sw.js`-Anfrage im Protokoll steht, neuen Stand schreiben (`neueVersion("neu2")`), Verzögerung aus, Klick auf „Auf Neueres prüfen“, Warten auf den Knopf „Jetzt aktualisieren“, Übernahme, `version3 == "neu2"`. Ohne die Behebung bleibt der Knopf aus (rot in Chromium und WebKit), mit ihr erscheint er.

## Acceptance Criteria

- **AC-1:** Given eine Prüfung des Browsers läuft und hat `sw.js` vor dem neuen Stand gelesen / When der neue Stand geschrieben ist und der Nutzer „Auf Neueres prüfen“ tippt / Then erscheint der Knopf „Jetzt aktualisieren“, und nach der Übernahme meldet der Worker den neuen Stand („neu2“). In Chromium und WebKit.
- **AC-2:** Given es gibt keinen neuen Stand / When der Nutzer „Auf Neueres prüfen“ tippt / Then meldet die Seite weiterhin „Server aktuell“, es gehen genau zwei Anfragen nach `sw.js` an den Server, und es folgt keine weitere (keine Endlosschleife).
- **AC-3:** Given die erste Prüfung findet einen installierenden oder wartenden Worker / When `swPruefen()` läuft / Then folgt keine zweite Prüfung, und der Ablauf ist wie bisher.
- **AC-4:** Given das Gerät ist offline (`navigator.onLine` ist falsch) / When `swPruefen()` läuft / Then wird weder erst noch zweimal geprüft, und das Ergebnis ist wie bisher.
- **AC-5:** Given der Hinweis oben mit „Aktualisieren“ (`standLaden`) / When er getippt wird / Then nutzt er denselben Weg über `swPruefen()` und findet den neuen Stand ebenso.
- **AC-6:** Given die Änderung / When die Seite gebaut wird / Then ändern sich keine sichtbaren Texte, keine Datenformate und keine Schnittstellen zu Instanzen.

## Test Plan

### Automated Tests (TDD RED)

- [ ] Test 1 (AC-1): GIVEN der Testserver verzögert `sw.js` und eine Prüfung ist unterwegs, die den alten Stand gelesen hat, WHEN der neue Stand geschrieben und „Auf Neueres prüfen“ getippt wird, THEN erscheint `[data-release-knopf="aktualisieren"]`, und `version3 == "neu2"`. Erweiterter Schritt „neu2“ in `test_offline_im_browser[chromium|webkit]`. Vor der Behebung rot, danach grün.
- [ ] Test 2 (AC-2): Neuer Schritt am Ende des Skripts (nach der Übernahme von „neu2“ und nach dem Push-Teil, damit dort kein wartender Worker stört). GIVEN kein neuer Stand und der Vergleich auf GitHub im Test abgeschaltet (`RELEASE.github` leer; Playwright fängt die Anfrage in WebKit nicht ab, kein Netz nach außen), WHEN das Protokoll geleert und „Auf Neueres prüfen“ getippt wird und die Prüfung zu Ende ist (`RELEASE_STAND.schluessel` weder „pruefe“ noch „laedt“), THEN stehen genau zwei `sw.js`-Anfragen im Protokoll, es gibt keinen installierenden oder wartenden Worker, und der Knopf „Jetzt aktualisieren“ fehlt.
- [ ] Test 3 (AC-3): Folgeschritt. GIVEN `neueVersion("neu3")`, WHEN das Protokoll geleert und „Auf Neueres prüfen“ getippt wird, THEN erscheint der Knopf „Jetzt aktualisieren“, und das Protokoll zeigt genau eine `sw.js`-Anfrage, also keine zweite Prüfung.
- [ ] Test 4 (AC-4, nur Chromium, WebKit kann `setOffline` nicht mit Service Worker): GIVEN `ctx.setOffline(true)` (`navigator.onLine` falsch), WHEN das Protokoll geleert und „Auf Neueres prüfen“ getippt wird, THEN endet die Prüfung mit `seite.rahmen.release.offline`, und es steht keine `sw.js`-Anfrage im Protokoll.
- [ ] Test 5 (AC-5, AC-6): Die vorhandenen Abläufe (Hinweis „Aktualisieren“ im ordentlichen Update, Offline-Schritte, `test_wackel_654.py`, `test_texte.py`) bleiben grün; `standLaden()` ruft unverändert `swPruefen()` auf.

Kein längeres Zeitlimit: Der Test wartet auf Zustände (Protokolleintrag, Knopf), nicht auf feste Zeiten.

## Definition of Done

- [ ] Test 1 vor der Behebung rot (Chromium lokal nachgewiesen; WebKit läuft in der CI), danach in beiden Browsern grün
- [ ] `engine/.venv/bin/python -m pytest -q -n auto engine/tests` grün ohne echte Reisen
- [ ] Keine Texte, Datenformate oder Instanz-Schnittstellen geändert
- [ ] CI-Pflichtprüfungen grün, auf `main` ausgeliefert
- [ ] Issue #705 mit Ergebnis kommentiert und geschlossen

## Changelog

- 2026-12-01: Erstfassung (#705).
- 2026-12-01: Testplan konkret für AC-2 bis AC-4 (eigene Schritte statt Verweis auf Altläufe).
- 2026-12-01: AC-2 und Test 2: Der Generator setzt `github` aus dem Git-Remote, die Seite vergleicht dann auf GitHub; der Test schaltet den Vergleich ab (`RELEASE.github` leer), weil Playwright die Anfrage in WebKit nicht abfängt.
