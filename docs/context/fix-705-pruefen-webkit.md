# Kontext: #705 „Jetzt aktualisieren“ erscheint nach „Auf Neueres prüfen“ nicht (wackelig, WebKit)

## Anfrage

`test_pwa.py::test_offline_im_browser[webkit]` scheiterte einmal in der CI (Lauf 45640303326): Nach
`neueVersion("neu2")` und einem Klick auf `[data-release-pruefen]` erschien der Knopf
`[data-release-knopf="aktualisieren"]` nicht in 30 s. Zu klären war, ob das am Test liegt oder an der Seite.
Ein längeres Zeitlimit ist ausdrücklich keine Lösung.

## Betroffene Stellen

- `engine/vorlage.html`, `swPruefen()` (um Z. 6940): `await SW_REG.update()`, danach `SW_REG.installing`, sonst
  `swWartet()`. Genutzt von `releasePruefen()` („Auf Neueres prüfen“ im Fuß) und `standLaden()` („Aktualisieren“ im
  Hinweis oben).
- `engine/tests/pwa_browser.mjs`, Z. 106–110: Neuladen über `#neuLaden` (Übernahme von „neu“), dann `neueVersion("neu2")`,
  Klick auf „Auf Neueres prüfen“, Warten auf den Knopf.
- `engine/tests/test_pwa.py::test_offline_im_browser`: Testserver mit `/__netz/` und `/__log/`.

## Ursache (belegt)

Nach jedem Laden einer Seite unter einem Service Worker prüft der Browser von sich aus auf ein Update
(Spezifikation „Handle Fetch“ → Soft Update bei Navigationen). Läuft diese Prüfung noch, wenn die Seite
`registration.update()` aufruft, legt der Browser beide Aufträge zusammen (Spezifikation „Schedule Job“: ein gleichwertiger,
noch offener Auftrag am Ende der Warteschlange nimmt den neuen auf). Das Ergebnis des Klicks ist dann das der älteren
Prüfung. Hat diese `sw.js` vor dem neuen Stand gelesen, gibt es keinen `installing`- und keinen `waiting`-Worker, und die
Seite meldet „Server aktuell“. Der Knopf „Jetzt aktualisieren“ erscheint nie.

Im Test liegt genau diese Lage vor: Neuladen, dann sofort neuer Stand und Klick. Unter Last in der CI (WebKit) fällt der
Klick in die laufende Prüfung des Browsers.

Nachweis (Versuch in Chromium, Testserver verzögert `sw.js` um 1,5 s und liest den Inhalt beim Eintreffen der Anfrage):
laufende Prüfung starten, neuen Stand schreiben, dann `update()`: dreimal von drei `installing=false, waiting=false`;
ein zweites `update()` danach findet den neuen Stand (`installing=true`).

Das ist ein Fehler der Seite, nicht nur des Tests: Wer die Seite öffnet und sofort „Auf Neueres prüfen“ tippt, kann
ein falsches „aktuell“ bekommen. Dasselbe gilt für „Aktualisieren“ (`standLaden`), das dann ohne den neuen Stand neu lädt.

## Muster und Verwandtes

- #654: Bei einem anderen wackeligen Test wird nur der Anstoß wiederholt. #154 und #64 betreffen den Ablauf der Updates
  in `pwa_browser.mjs`. #565 ist eine andere Stelle.
- Der Test wartet auf Zustände statt auf feste Zeiten (#154).

## Risiken

- Ein zweites `update()` bedeutet, dass „Auf Neueres prüfen“ ohne neuen Stand eine Anfrage nach `sw.js` mehr stellt. Das
  ist vertretbar.
- Der zweite Auftrag darf nur kommen, wenn der erste weder installiert noch einen wartenden Worker ergeben hat. Sonst
  bliebe das bisherige Verhalten.

## Analysis

**Type:** Bugfix (Fehler der Seite, sichtbar als wackeliger Test)

**Affected Files:**
- `engine/vorlage.html` (MODIFY): `swPruefen()` prüft ein zweites Mal, wenn die erste Prüfung weder einen
  installierenden noch einen wartenden Worker ergab. Der zweite Auftrag beginnt erst nach dem Klick und liest den
  aktuellen Stand von `sw.js`. Etwa 3 Zeilen.
- `engine/tests/test_pwa.py` (MODIFY): Der Testserver bekommt `/__verz/<ms>`. Damit antwortet er auf `sw.js` verzögert
  und liefert den Inhalt, der beim Eintreffen der Anfrage galt, wie eine schon laufende Prüfung des Browsers. Etwa 10 Zeilen.
- `engine/tests/pwa_browser.mjs` (MODIFY): Der Schritt „neu2“ stellt die Lage gezielt her: verzögerte Antwort einschalten,
  eine Prüfung anstoßen, neuen Stand schreiben, Verzögerung aus, dann „Auf Neueres prüfen“. So wird der Zufall aus der CI
  zu einem festen Ablauf. Der Test ist ohne die Behebung in beiden Browsern rot, mit ihr grün. Etwa 8 Zeilen.

**Scope/Risk:** 3 Dateien, etwa 25 Zeilen. Das Risiko ist niedrig. Es betrifft nur den Fall „keine Neuerung gefunden“, und
dort kommt eine Anfrage mehr hinzu. Findet die erste Prüfung etwas, läuft alles wie bisher.

**Technical Approach:** Nach `await SW_REG.update()`: Gibt es kein `SW_REG.installing` und kein `SW_REG.waiting` und ist das
Gerät online, folgt ein zweites `await SW_REG.update()`. Die Spezifikation legt nur einen Auftrag mit einem noch offenen
zusammen. Der erste ist zu diesem Zeitpunkt erledigt, der zweite ist also ein eigener Auftrag. Varianten:

| Variante | Behebt Fehler der Seite | Zusätzliche Anfragen | Bewertung |
|---|---|---|---|
| Zweite Prüfung, wenn die erste nichts fand | ja | 1 je „nichts Neues“ | gewählt |
| Immer zweimal prüfen | ja | 1 je Klick | unnötig |
| Nur den Test warten lassen, bis die Browser-Prüfung vorbei ist | nein | 0 | verdeckt den Fehler |
| Längeres Zeitlimit | nein | 0 | im Issue ausgeschlossen |

**Dependencies:** `releasePruefen()` und `standLaden()` nutzen `swPruefen()`. Beide profitieren, ihre Schnittstelle bleibt
gleich. Keine Texte, keine Datenformate, keine Instanz-Schnittstellen.

**Open Questions:** keine. Die Änderung ist nicht sichtbar, sie lässt nur eine falsche Meldung verschwinden. Ein Entwurf für
den PO entfällt.

## Hinweise für die Umsetzung (Stand 1.12.2026)

- Im Worktree ist Playwright 1.59.1 unter `engine/tests/playwright/node_modules` installiert (`npm ci`). Chromium läuft
  lokal, der Download von WebKit hing auf diesem Rechner. Den RED-Nachweis also in Chromium führen, WebKit prüft die CI.
- `RELEASE` hat im Test ein `github` (Remote des Checkouts). Für AC-2 und AC-4 darum Anfragen an `api.github.com` per
  `p.route(...)` abbrechen, sonst geht der Test ins Netz.
- `RELEASE_STAND` und `SW_REG` sind `let` auf oberster Ebene der Seite. `p.evaluate(() => RELEASE_STAND)` kommt daran.
- Die neuen Schritte (AC-2 bis AC-4) gehören ans Ende von `pwa_browser.mjs`, nach dem Push-Teil, weil der Push-Teil den
  zuletzt gestarteten Worker nimmt.
