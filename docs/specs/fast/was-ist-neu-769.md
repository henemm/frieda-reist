# Mini-Spec: Was ist neu (#769)

Issue: #769. Grundlage ist die Entscheidung des Product Owners vom 27.12.2026 im Issue: Entwurf A, Nachlesen auf Tippen;
die sichtbaren Texte stehen dort wörtlich. Verworfen ist Entwurf B (Blatt öffnet sich von selbst).

## Problem
Der Hinweis auf eine neue Version sagt nicht, was neu ist, und klingt bei einer geänderten Reise genauso wie bei neuer
Software. Wer die App schließt und neu öffnet, bekommt den neuen Stand oft ganz ohne Hinweis.

## Was sich ändert
- **Liste der Neuerungen:** `engine/neuerungen.py` führt je Neuerung eine eigene, fortlaufende Nummer und das Datum. Die
  Release-Zahl taugt dafür nicht, sie steht beim Schreiben noch nicht fest. Titel und Satz stehen als
  `neuerung.<nr>.titel` und `neuerung.<nr>.text` in jeder Sprachdatei (ADR-0006).
- **Bau:** Die Liste liegt in der Seite (Fuß, offline) und in `sw.js`. Der wartende Worker gibt seine Liste mit der
  Antwort auf `stand` mit; über das Netz lieferte der alte Worker sonst die alte Liste.
- **Hinweis oben:** „Neue Version.“ · „Was ist neu?“ · „Aktualisieren“, nur wenn die wartende Version Neuerungen mitbringt.
- **Blatt „Was ist neu“** (Organismus `neuesBlatt` auf dem Baustein `blatt`): je Neuerung Datum, Titel, ein Satz, neueste
  zuerst; „Später“ und „Aktualisieren“. Wartet nichts, steht dort nur „Schließen“ (vorhandenes Wort).
- **Fuß:** „Was ist neu?“ öffnet die ganze Liste.
- **Wechsel ohne Nachfrage:** Ist die neue Version beim Öffnen schon aktiv, zeigt derselbe Hinweis „Neue Version.“ ·
  „Was ist neu?“ · „Schließen“, einmal je Gerät. Dafür merkt sich das Gerät die zuletzt gesehene Nummer, gemeinsam für alle
  Reisen.
- **Pflicht zum Eintrag:** Ein Test vergleicht den Zweig mit `origin/main`. Kommen sichtbare Texte dazu oder ändern sie
  sich (`seite.` oder `info.bereich.`), verlangt er eine neue Neuerung oder in einer Commit-Nachricht die Zeile
  `Neuerung: keine, <Grund>`. Die Regel steht in `CLAUDE.md` und in der PR-Vorlage.

## Acceptance Criteria
- **AC-1:** Given die Seite läuft mit Neuerung 1 und eine Version mit den Neuerungen 2 und 3 wartet / When der Hinweis erscheint / Then steht dort „Neue Version.“, „Was ist neu?“ und „Aktualisieren“, und das Blatt nennt genau 3 und 2, neueste zuerst, mit Datum, Titel und Satz.
- **AC-2:** Given das Blatt ist aus dem Hinweis geöffnet / When man „Später“ tippt / Then schließt es, der Hinweis bleibt und die alte Version läuft weiter; „Aktualisieren“ im Blatt lädt die neue Version, danach erscheint kein Hinweis zu denselben Neuerungen.
- **AC-3:** Given eine wartende Version ohne neue Neuerung / When der Hinweis erscheint / Then steht der bisherige Text ohne „Was ist neu?“; hat sich die Reise geändert, steht dort wie bisher „Neu: Reise-Stand N.“.
- **AC-4:** Given eine Version bringt Neuerungen und zugleich einen neuen Reise-Stand / When beide Auskünfte da sind, egal in welcher Reihenfolge / Then steht „Neue Version.“ mit „Was ist neu?“ und wird nicht vom Reise-Stand überschrieben.
- **AC-5:** Given irgendeine Reiseseite, auch ohne Netz / When man im Fuß „Was ist neu?“ tippt / Then öffnet sich das Blatt mit allen Neuerungen der laufenden Version, ohne wartende Version nur mit „Schließen“.
- **AC-6:** Given das Gerät kannte die Seite schon und die neue Version ist ohne Nachfrage aktiv geworden / When die Seite öffnet / Then erscheint der Hinweis mit „Was ist neu?“ und „Schließen“ einmal; nach dem Lesen oder Schließen nicht wieder, auch nicht in einer anderen Reise auf diesem Gerät.
- **AC-7:** Given ein Gerät öffnet zum ersten Mal eine Reiseseite / When die Seite lädt und der Worker sich einrichtet / Then erscheint kein Hinweis auf Neuerungen.
- **AC-8:** Given die Sprache der Seite ist Englisch / When Hinweis, Blatt und Fuß erscheinen / Then sind alle Texte, die Neuerungen und das Datum englisch, auch die der wartenden Version.
- **AC-9:** Given ein Zweig ändert sichtbare Texte ohne neue Neuerung und ohne begründete Ausnahme / When die Tests laufen / Then ist der Test rot und nennt, was zu tun ist; mit Neuerung oder Ausnahme ist er grün, und in der CI wird er nicht übersprungen.
- **AC-10:** Given das Handy ist 390 px oder 320 px breit, hell oder dunkel / When Hinweis und Blatt erscheinen / Then ist alles lesbar, nichts läuft über den Rand, jeder Knopf im Blatt ist mindestens 44 px hoch.

## Was darf sich nicht ändern
- Ein neuer Stand wartet weiter, bis man „Aktualisieren“ tippt; kein Blatt öffnet sich von selbst.
- Offline-Fähigkeit, Reise-Stand mit Änderungsliste, „Auf Neueres prüfen“ und Veröffentlichen anstoßen.
- Alte Worker ohne Liste antworten wie bisher; die Seite zeigt dann den bisherigen Hinweis.
- Keine Reise und keine Instanz in der Software: Die Liste gilt für alle. Der Zwei-Wörter-Name (#761) gehört nicht dazu.

## Scope
- App-Code: `engine/neuerungen.py` (neu), `engine/bauen.py`, `engine/vorlage.html`, `engine/sw.vorlage.js`, `engine/texte_de.py`,
  `engine/texte_en.py`; rund 130 Zeilen.
- Tests und Regeln: `engine/tests/test_neuerungen.py`, `engine/tests/neuerungen_browser.mjs`, `.github/workflows/tests.yml`
  (Geschichte des Repos für AC-9), `CLAUDE.md`, `.github/pull_request_template.md`, `docs/design.md`.

## Nebenwirkungen
Neuer Eintrag im Browser-Speicher des Geräts (zuletzt gesehene Nummer, eine Zahl). Keine neue Abhängigkeit, keine Umstellung
von Reisedaten.

## Alternative
Neuerungen aus den Commit-Nachrichten erzeugen: ohne Pflege, aber nicht in Alltagssprache und nur auf Deutsch; widerspricht
dem Wunsch und ADR-0006. Kein ADR kippt mit dem gewählten Weg.

## Manuelle Test-Schritte
1. Beispielreise und Stadtwochenende bauen, im Browser öffnen, neue Version mit zwei Neuerungen daneben legen, Hinweis, Blatt und Fuß durchspielen (Chromium und WebKit).
2. Nach dem Ausliefern auf der Instanz den Fuß und das Blatt mit dem Testzugang prüfen.

## Test Plan
- [ ] `engine/tests/test_neuerungen.py`: Form der Liste, Texte in allen Sprachen, Bau in Seite und Worker, Pflicht zum Eintrag
- [ ] `engine/tests/neuerungen_browser.mjs`: AC-1 bis AC-8 und AC-10 in Chromium und WebKit
- [ ] Vorhandene Tests zu Hinweis, Worker, Texten und Bausteinen bleiben grün (`test_pwa.py`, `test_stand.py`, `test_texte.py`, `test_design.py`)

## Definition of Done
- Alle AC belegt, alle Tests grün, Ablauf an beiden Beispielreisen durchgespielt.
- Baustein an den vier Stellen aus ADR-0002 eingetragen, Pflicht zum Eintrag in `CLAUDE.md` und PR-Vorlage.
- Ausgeliefert, auf der Instanz geprüft, Issue geschlossen.

## Klarstellungen
Nach der unabhängigen Prüfung am 27.12.2026, Runde 2 (F001 bis F004):
- **Gesehen ist nur, was gezeigt wurde (F001):** „Aktualisieren“ im Blatt merkt die Liste, die das Blatt zeigt, nicht eine
  inzwischen nachgekommene. Behoben, mit Test.
- **Erstes Ausrollen (F002):** Öffnet ein Gerät ohne gespeicherte Nummer zuerst eine Reise, die es noch nicht kennt, gilt das als
  erster Besuch (AC-7), auch wenn es eine andere Reise schon kannte. Der Hinweis entfällt dann dieses eine Mal; die Liste steht im Fuß.
- **Pflicht zum Eintrag (F003):** Maßgeblich ist der deutsche Katalog. Jeder neue Schlüssel steht in allen Sprachen
  (`test_texte.py`), eine reine Korrektur der Übersetzung ist keine Neuerung.
- **Zweite Reise mit wartender Version (F004):** Der Hinweis nennt, was das Aktualisieren dieser Seite bringt, auch wenn man es in
  einer anderen Reise schon gelesen hat (AC-1). „Einmal je Gerät“ gilt für den Wechsel ohne Nachfrage (AC-6).
- **Hilfeseite:** Der Product Owner hat am 27.12.2026 den Satz zu „Was ist neu?“ unter „Neuer Stand“ und die Regel in `CLAUDE.md` freigegeben.
