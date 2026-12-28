# Mini-Spec: fix-777-netz-oder-dienst

Issue #777 (Epic #772, PWA-07, BED-03), mit den Auflagen des Leitstands am Issue. Man erkennt auf der Reiseseite sofort, ob
das eigene Netz fehlt oder Frieda gestört ist.

## Ursache

`netzAnzeigen()` in `engine/vorlage.html` richtet sich allein nach `navigator.onLine`. Antwortet der Dienst mit 502, bleibt
der Hinweis aus; meldet das Gerät wieder Netz, verschwindet er, ohne dass Frieda geantwortet hat. Der Service Worker reicht
eine Fehlerseite des Webservers durch und hat ohne gespeicherte Seite keinen Ersatz.

## Was ändert sich

- `engine/vorlage.html`: Ein Netzzustand (`da`, `netz`, `dienst`) an einer Stelle, gespeist aus `anfrage()` (#776), nur für
  Anfragen an die eigene Adresse. Vorbild `unified-inbox-app` `netzWeg`, `netzDa`, `pruefen`:
  - Gerät meldet kein Netz, oder eine Anfrage bekommt keine Antwort (auch Zeitgrenze 10 s): „Ohne Netz“. Übertragungen mit
    längerer Grenze lösen nur die Nachfrage aus.
  - Antwort ab 500: nachfragen (`api/gesund`), denn der Fehler kann nur diese eine Handlung betreffen. Antwortet auch die
    Nachfrage ab 500: „gestört“.
  - 4xx (abgelehnt, nicht angemeldet, zu viele Anfragen) ist keine Störung.
- Solange die Zeile steht, fragt die sichtbare Seite alle 15 s `api/gesund`, dazu bei Rückkehr und beim Ereignis `online`.
  Nur eine gelungene Antwort nimmt sie weg, und nicht, solange das Gerät selbst kein Netz meldet. Danach laden
  Rückmeldungen, Aufgaben, Wünsche, Packstand und Belege neu, und der Ausgang geht hinaus (heute hängt das an `online`).
- Ort nach BED-03: schmale Zeile unter der Kopfzeile statt der schwebenden Karte über dem Titel; sie bleibt beim Scrollen
  oben sichtbar, ist nicht schließbar, und die Karten „Neu“ und „Für dich“ verdecken sie nicht.
- `engine/sw.vorlage.js`: Seitenaufruf mit Antwort ab 500 zeigt den gespeicherten Stand. Ist keiner da und kommt keine oder
  eine Antwort ab 500, erscheint eine eigene Ersatzseite, ohne Abhängigkeiten, hell und dunkel, in der Sprache der Reise;
  `engine/bauen.py` setzt deren Texte ein.
- Texte in jeder Sprachdatei, Hilfetext `info.bereich.reiseseite.wie.6.text`, `docs/design.md` und Kopfkommentar der
  Vorlage (Baustein der Zeile), ein Eintrag in `engine/neuerungen.py`.

## Sichtbare Texte

Ausdrucksweise wie event-planer#74 („Ohne Netz …“, „Paula ist gerade gestört …“):

- Zeile: „Ohne Netz: gespeicherter Stand.“ und „Frieda ist gerade gestört: gespeicherter Stand.“ Was nachgereicht wird,
  steht wie bisher in den Bereichen.
- Ersatzseite ohne Netz: „Kein Netz“ / „Diese Reise ist auf deinem Gerät noch nicht gespeichert. Sobald du wieder Netz hast,
  versuch es noch einmal.“ / „Nochmal versuchen“
- Ersatzseite bei Störung: „Frieda ist gerade gestört“ / „Diese Reise ist auf deinem Gerät noch nicht gespeichert. Versuch
  es in ein paar Minuten noch einmal.“ / „Nochmal versuchen“
- Die Meldungen in den Bereichen und an Knöpfen, die heute „Gerade keine Verbindung …“ sagen, gelten in beiden Fällen und
  heißen neutral „Frieda ist gerade nicht erreichbar …“; „nur mit Netz“ darin wird zu „erst wieder, wenn Frieda erreichbar
  ist“. Keine Fallunterscheidung im Code.

Alternative, verworfen: „gestört“ auch, wenn gar keine Antwort kommt und das Gerät Netz meldet. Unterwegs ist das meist ein
schwaches Netz oder ein WLAN ohne Internet; der Satz wäre dann falsch. Preis der Regel: Ist der ganze Server aus, steht dort
„Ohne Netz“. Sicher trennen ließe sich das nur mit einer Anfrage an fremde Server, die PWA-13 ausschließt.

## Was darf sich nicht ändern

- Ausgang, Kennungen und Zeitgrenzen (#776); kein Neuladen und kein Neuzeichnen unter einer angefangenen Eingabe (#774).
- Ohne gespeicherte Seite wartet ein hängender Seitenaufruf weiter ohne Grenze auf das Netz (#776).
- Seiten ohne Dienst (lokal geöffnet, reine Ablage mit 404) zeigen keinen Störungshinweis.

## Acceptance Criteria

- **AC-1:** Meldet das Gerät kein Netz oder bleibt jede Antwort aus, steht unter der Kopfzeile „Ohne Netz“, auch gleich beim
  Öffnen aus dem Speicher; bei hängender Verbindung nach der Zeitgrenze von 10 s.
- **AC-2:** Antwortet der Dienst mit 502 und einer HTML-Seite, steht dort „Frieda ist gerade gestört“, auch gleich beim
  Öffnen aus dem Speicher.
- **AC-3:** Meldet das Gerät wieder Netz, der Dienst antwortet aber mit 502, wechselt die Zeile zu „gestört“; sie
  verschwindet erst nach einer gelungenen Antwort des Dienstes.
- **AC-4:** Antwortet der Dienst wieder, verschwindet die Zeile ohne Zutun binnen 15 s plus Antwortzeit, und zurückgehaltene
  Rückmeldungen gehen hinaus, auch ohne Ereignis `online`.
- **AC-5:** Eine abgelehnte Eingabe (4xx), ein Fehler nur einer Handlung bei gesundem Dienst oder ein Fehler von GitHub
  bringt keine Zeile.
- **AC-6:** Liefert der Webserver beim Seitenaufruf 502 mit HTML, erscheint der gespeicherte Stand. Ist keiner gespeichert,
  erscheint ohne Netz wie bei 502 die Ersatzseite mit dem Text zum Fall und einem Knopf, der es erneut versucht.
- **AC-7:** Bei einer Störung sagt keine Meldung der Reiseseite „keine Verbindung“; alle neuen Texte gibt es in jeder Sprache.
- **AC-8:** Die Zeile verdeckt am Handy (390 px) weder Titel noch Karten, und eine angefangene Eingabe bleibt beim Wechsel
  der Zeile stehen.
- **AC-9 (nachgelagert):** Nach dem Freischalten zeigt eine echte Reiseseite bei künstlicher 502-Antwort im Prüfbrowser die
  Zeile „gestört“ und nimmt sie nach echter Antwort weg.

## Scope

`engine/vorlage.html`, `engine/sw.vorlage.js`, `engine/bauen.py`, Textdateien, `engine/neuerungen.py`, `docs/design.md`,
Tests. Geschätzt 130 Zeilen Code. Nicht dabei: Eingaben ohne Netz vormerken (#781), Laden bei Rückkehr ohne Störung (#775)
sowie „Mein Konto“ und der allererste Aufruf einer Reise: Dort steht kein Worker bereit, der eine Ersatzseite zeigen könnte
(„Mein Konto“ bewusst ohne Speicher auf dem Gerät, #41).

## Test Plan

Browser-Test (Playwright, Beispielreise, Chromium und WebKit, soweit `setOffline` es zulässt), zuerst rot, dann grün: kein
Netz und 502 mit HTML, je mit und ohne gespeicherten Stand; Rückkehr mit Ausgang; `online` bei 502; hängende Antwort mit
vorgestellter Uhr; 4xx; Lage der Zeile. Danach die betroffenen Tests (PWA, Zeitgrenze, Texte, Neuerungen) und die CI.

## Definition of Done

Alle AC belegt, Tests grün, ausgeliefert, auf der Instanz freigeschaltet und dort geprüft (AC-9), Issue mit Beleg-Kommentar
geschlossen.
