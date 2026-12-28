# Mini-Spec: fix-776-zeitgrenze

Issue #776 (Epic #772). Wartet der Server, ohne je zu antworten, bleiben Knöpfe und Meldungen heute endlos auf
„läuft …“.

## Ursache

Keine Anfrage der Seite, der Konto-App, der Hochladeseiten und des Service Workers hat eine Zeitgrenze
(`fetch` ohne `AbortController`). Die vorhandenen Fehlerzweige greifen erst, wenn der Browser selbst aufgibt.

## Was ändert sich

- `engine/vorlage.html`: Ein Helfer `anfrage(url, opts, grenze)` bricht nach der Grenze ab und liest den
  Antwortinhalt innerhalb derselben Frist. Alle Anfragen laufen darüber. Die Prüfung auf neue Version
  (`SW_REG.update()`) bekommt dieselbe Grenze.
- `engine/app/konto.js`, `engine/hochladen_app.html`, `HOCHLADEN_SKRIPT` in `engine/rueckmeldungen.py`: dieselbe
  Grenze; der Hochlade-Link zeigt statt des technischen Fehlertexts „keine Verbindung“.
- `engine/sw.vorlage.js`: Grenzen für die Netzzugriffe; ein hängender Seitenaufruf zeigt den gespeicherten Stand.
- Grenzen: **10 s** im Normalfall. **120 s** für Dateiübertragungen (Belege, große statische Dateien). **200 s**, wo
  der Dienst selbst bis 180 s auf den Schreibweg wartet (Reise-Status, Foto hochladen und entfernen, Hochlade-Link):
  Die Seite darf nicht vor dem Dienst aufgeben. Vorab-Speichern im Service Worker (Karten, rund 100 MB, im
  Hintergrund): **10 min** je Datei.
- Doppelschutz (PWA-17, Vorbild `kotoba_line` outbox/events), weil nach einem Abbruch die Anfrage trotzdem ankommen
  kann: **Jede neue Eingabe bekommt auf dem Gerät eine eigene Kennung** (Aufgabe, Rückmeldung, Beleg, eigenes Foto,
  auch über Hochladeseite und -Link). Beim Nochmal-Senden desselben Inhalts geht dieselbe Kennung mit; nach Erfolg
  oder geändertem Inhalt gibt es eine neue. Der Dienst (`rueckmeldungen.py`, `belege.py`, `schreiben.py`) speichert
  die Kennung dauerhaft am Eintrag, prüft sie unter derselben Sperre wie das Anlegen und gibt bei Wiederholung den
  vorhandenen Eintrag dieser Person zurück, auch nach Tagen und wenn beide Anfragen gleichzeitig laufen.
  Anfragen **ohne Kennung** (ältere, noch offene Seiten) verhalten sich wie heute. #781 (Vormerkliste) setzt auf
  dieser Kennung auf; die Liste selbst ist nicht Teil.
- Senden-Knöpfe sind während der laufenden Anfrage gesperrt; bei mehreren Fotos werden bereits angekommene nicht
  erneut gesendet.

## Was darf sich nicht ändern

- Eingaben bleiben bei Abbruch stehen (bzw. wandern wie bisher in den Ausgang).
- Keine neuen Texte, keine neue Gestaltung; die vorhandenen Meldungen am Knopf erscheinen. Die Trennung „Kein Netz“
  und „Dienst gestört“ ist #777 und nicht Teil.
- Offline-Verhalten, Antworten ohne Inhalt (204, 304) und Bereichsanfragen der Karten.

Neuerung: keine, nur Verhalten bei hängender Verbindung, keine neuen sichtbaren Texte.

## Acceptance Criteria

- **AC-1:** Antwortet der Server nie oder nur mit dem Kopf ohne Inhalt, bricht eine Anfrage der Reiseseite nach 10 s
  ab, die vorhandene Fehlermeldung erscheint, der Knopf ist wieder bedienbar und die Eingabe steht noch da.
- **AC-2:** Belege werden erst nach 120 s abgebrochen; Reise-Status und Foto-Anfragen erst nach 200 s, sodass eine
  Antwort des Dienstes nach 150 s noch ankommt.
- **AC-3:** Konto-App, Hochladeseite der App und Hochlade-Link brechen hängende Anfragen ebenso ab und zeigen eine
  verständliche Meldung statt eines technischen Fehlertexts.
- **AC-4:** Hängt der Seitenaufruf im Service Worker, erscheint nach 10 s der gespeicherte Stand; hängt die Prüfung
  auf eine neue Version, bleibt der Knopf im Fuß nicht auf „wird geprüft“ stehen.
- **AC-5:** Wird dieselbe Aufgabe, Rückmeldung, derselbe Beleg oder dasselbe Foto mit derselben Kennung erneut
  gesendet, auch nach mehr als 10 min, gibt der Dienst den vorhandenen Eintrag zurück und legt keinen zweiten an.
- **AC-6:** Treffen zwei Anfragen mit derselben Kennung gleichzeitig ein (die erste kommt nach dem Abbruch doch noch
  an), entsteht genau ein Eintrag; ein zweiter Klick während des Sendens löst keine zweite Anfrage aus.
- **AC-9:** Nach einem Abbruch sendet die Seite beim Nochmal mit unverändertem Inhalt dieselbe Kennung; nach Erfolg
  oder geändertem Inhalt eine neue.
- **AC-10:** Anfragen ohne Kennung oder mit unbrauchbarer Kennung werden wie bisher angenommen.
- **AC-7:** Bestehende Tests bleiben grün; die neuen Tests mit hängender Antwort sind vorher rot.
- **AC-8 (nachgelagert):** Nach dem Freischalten bricht auf der echten Instanz eine künstlich hängende Anfrage mit
  dem Testzugang nach rund 10 s mit Meldung ab.

## Scope

Dateien: `engine/vorlage.html`, `engine/sw.vorlage.js`, `engine/app/konto.js`, `engine/hochladen_app.html`,
`engine/rueckmeldungen.py`, `engine/belege.py`, `engine/schreiben.py`, dazu Tests. Geschätzt 180 Zeilen Code (über 250: anhalten, dann Doppelschutz zuerst); die
Grenze von 4–5 Dateien je Änderung ist überschritten, weil „jede Anfrage“ alle Stellen mit Netzzugriff meint.
Nicht dabei: #777, neue Texte, neue Gestaltung, Werkzeuge und Betriebsskripte.

## Test Plan

- Browser-Test (Playwright, erfundene Beispielreise) mit hängender Antwort und vorgestellter Uhr: nie beantwortet und
  nur Kopf ohne Inhalt; Grenzen 10 s, 120 s, 200 s; Eingabe und Knopf danach (AC-1 bis AC-4, AC-6).
- Pytest für den Dienst je Eingabeart: dieselbe Kennung nacheinander und gleichzeitig (parallele Anfragen) ergibt
  einen Eintrag; ohne Kennung wie bisher (AC-5, AC-6, AC-10). Browser-Test: Kennung beim Nochmal gleich (AC-9).
- Unabhängige Gegenprüfung wegen des Datenrisikos.
- Alle neuen Tests zuerst rot, dann grün; danach die ganze Testreihe und die Pflichtprüfungen (AC-7).

## Definition of Done

Alle AC belegt, Tests grün, ausgeliefert, auf der Instanz freigeschaltet und dort geprüft (AC-8), Issue mit
Beleg-Kommentar geschlossen.

## Klarstellungen

- Zurückgezogene Belege und entfernte Fotos zählen bei der Kennungssuche nicht: dieselbe Datei lässt sich neu anhängen. Erledigte Aufgaben zählen weiter.
- Eine auf dem Gerät gemerkte Kennung verfällt nach 7 Tagen (Einträge im Ausgang behalten ihre).
- Seitenaufruf: Ist nach 10 s der Inhalt nicht vollständig da und gibt es einen gespeicherten Stand, erscheint dieser; ohne gespeicherten Stand wird weiter auf das Netz gewartet.
