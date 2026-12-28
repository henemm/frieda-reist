# #781 Vorgemerkte Eingaben mit eigener Kennung (PWA-17)

Teil von #772. Baut auf #776 (Kennung, Zeitgrenze), #777 (Störungsanzeige) und #775 (frische Daten) auf; kein zweiter Sendeweg.

## Befund

#776 gab schon jeder neuen Eingabe eine Kennung (`X-Frieda-Kennung`), der Dienst legt zu einer Kennung nur einen Eintrag an und erkennt sie auch nach Tagen. Zwei Lücken gegen PWA-17 blieben:

1. **Seite:** Die Kennung einer Rückmeldung wurde aus dem Inhalt abgeleitet. Zweimal derselbe Text im Ausgang hatte dieselbe Kennung und wurde im Dienst zu einem Eintrag. Eintragen aus einer älteren Fassung hatte gar keine Kennung, ein erneutes Senden nach verlorener Antwort legte doppelt an.
2. **Dienst:** Der Schutz nach Inhalt (`DOPPELT_SEKUNDEN`) galt auch für Eingaben mit Kennung. Zwei verschiedene Eingaben mit gleichem Text kurz hintereinander wurden zusammengelegt.

## Festlegung

- Eine Rückmeldung (auch Wunsch) bekommt ihre Kennung **beim Vormerken** (zufällig, nie aus dem Text) und behält sie in jedem erneuten Senden, über Neuladen und Update.
- Einträge im Ausgang ohne Kennung (ältere Fassung) gehen nicht verloren; sie bekommen beim Laden eine Kennung und behalten sie.
- Der Dienst legt zu einer Kennung (je Person) nur einen Eintrag an, auch bei gleichzeitigen Sendungen; ohne Kennung (alte Seiten) gilt weiter der Schutz nach Inhalt; mit Kennung nicht.

## Wege (je Weg: betroffen?)

| Weg | Vormerken | Ergebnis |
|---|---|---|
| Rückmeldung, Wunsch | Ausgang | betroffen, geändert (Kennung je Vormerken) |
| Aufgabe anlegen | kein Ausgang, Wiederholung durch erneutes Absenden | Kennung nach Inhalt bleibt (Wiederholung desselben Formulars ist gewollt dieselbe Eingabe); Dienst unverändert |
| Beleg, Foto | Kennung nach Prüfsumme (#776) | unverändert |
| Packliste (`PS_AUSGANG`), Brett abhaken (`BR_AUSGANG`) | Ausgang | nicht betroffen: senden den Soll-Zustand (gepackt ja/nein, erlebt), doppeltes Senden ändert nichts |

## Nachweis

`engine/tests/test_kennung_781.py` (Dienst und Browser Chromium/WebKit, erst rot, dann grün): gleicher Text mit neuer Kennung sind zwei Einträge; gleiche Kennung auch gleichzeitig ein Eintrag; alte Seite ohne Kennung bleibt geschützt; verlorene Antwort wiederholt mit derselben Kennung; zweimal derselbe Text im Ausgang hat zwei Kennungen; Altbestand ohne Kennung geht nicht verloren.

Sichtbare Texte ändern sich nicht (keine Neuerung).
