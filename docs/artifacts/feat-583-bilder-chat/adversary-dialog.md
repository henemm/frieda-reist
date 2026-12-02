# Adversary Dialog — feat-583-bilder-chat
Spec: docs/specs/konnektor/bilder-583-chat-hochladen.md
Datum: 2026-12-02 09:29

## Checkliste
- [x] **AC-1:** Given ein leerer Schalter oder ein Konto außerhalb / When der Konnektor genutzt wird / Then sind `initialize`, `tools/list` (byte-gleich) und das Ergebnis von `bild_hochladelink` unverändert, und `resources/*` antworten wie auf unbekannte Methoden.
  - Beleg: PROVEN. Code reference: engine/konnektor.py:3616 (chat_app entscheidet je Anfrage; leerer Schalter gibt False, Code reference: engine/instanz.py:107). Test: tools/list byte-gleich per Prüfsumme, resources/* wie unbekannte Methode, kein structuredContent (test_konnektor_app_583.py, grün). Eigene Sonde: Karl im Schalter ruft den Link, danach im selben Thread Gast, Konto außerhalb und ein anderes Werkzeug: nie structuredContent.
- [x] **AC-2:** Given ein Konto im Schalter / When `initialize`, `resources/list`, `resources/read` und `tools/list` an einem der beiden Endpunkte laufen / Then bieten beide dieselbe Ressource `ui://frieda/hochladen` an, `connectDomains` enthält ausschließlich `KN_BASIS`, und `bild_hochladelink` verweist darauf.
  - Beleg: PROVEN. Code reference: engine/konnektor.py:3702 (app_ressourcen) und engine/konnektor.py:3714 (app_ergaenzen). Beide Endpunkte laufen über dieselbe antwort_auf-Stelle; connectDomains ist genau [basis()], keine resourceDomains oder frameDomains; tools/list setzt _meta nur an bild_hochladelink. Sonde: unbekannte URIs und kaputte params liefern -32002, nie eine Ausnahme; HTML ohne Platzhalter und ohne externe URL.
- [x] **AC-3:** Given ein Konto im Schalter / When `bild_hochladelink` läuft / Then trägt das Ergebnis den Text-Link wie bisher und `structuredContent` mit dem Link; es gibt keinen zweiten Weg zum Token.
  - Beleg: PROVEN. Code reference: engine/konnektor.py:3660 (Thread-Local erst nach erfolgreicher Token-Erzeugung durch konten.hochladelink_anlegen gesetzt) und engine/konnektor.py:3725 (nur bei not isError). Text bleibt unverändert. Die Gast-Ablehnung setzt nichts; zu Beginn jeder Nachricht wird auf None zurückgesetzt (engine/konnektor.py:3617), daher kein Übertrag von A nach B im selben Thread, auch nicht im Batch (Sonde).
- [x] **AC-4:** Given die Oberfläche im nachgestellten Host / When eine Datei gewählt wird / Then erscheint der Hinweis zu Menschen auf Fotos, das Foto kommt am lokalen Dienst an, und Fortschritt und Ergebnis sind sichtbar; abgelaufener Link, fehlender Link und fremde Nachrichten verhalten sich wie im Test Plan beschrieben.
  - Beleg: PROVEN. Code reference: engine/rueckmeldungen.py:1400 und engine/hochladen_app.html:88 (Brücke, source gleich window.parent, textContent statt innerHTML). Browsertest im nachgestellten Host mit Chromium läuft (kein Skip, 24 passed in test_konnektor_app_583.py): Hinweis vor Knopf, Foto am Dienst, Zeile fertig, Höhe, abgelaufen, ohne Link, fremde Nachricht, 360 px.
- [x] **AC-5:** Given die Köpfe für Anfragen zwischen Ursprüngen / When sie ausgeliefert werden / Then nur auf `/hochladen/<token>`, ohne Anmeldedaten; andere Orte tragen sie nicht. Werden sie im Versuch nicht gebraucht, werden sie nicht ausgeliefert.
  - Beleg: PROVEN. Code reference: engine/rueckmeldungen.py:1394 (genau zwei Pfadsegmente hochladen/<token>), engine/rueckmeldungen.py:1400 (nur POST und OPTIONS), engine/rueckmeldungen.py:1405. Sonde: OPTIONS auf /hochladen/<token>/x, /hochladen/, angemeldeten Routen: 501 ohne Köpfe; GET-Seite ohne Kopf; nie Allow-Credentials; do_OPTIONS ruft _link nicht auf, also kein Zähler und kein Schreibweg (Test grün).
- [x] **AC-6 (Abnahme nach Auslieferung, Entscheidung des Product Owners 2.12.2026; hier nicht prüfbar, kein Defekt; Nachweis folgt in docs/artifacts/versuch-583-chat-hochladen.md und im Issue):** Given der Versuch im echten Client / When er gelaufen ist / Then steht für `claude.ai` im Browser und für Claude Desktop je Messpunkt M1 bis M5 ein Ergebnis im Protokoll `docs/artifacts/versuch-583-chat-hochladen.md` und im Issue #583, ausschließlich über den Testzugang.
  - Beleg: OFFEN, Phase Versuch nach Validierung (in dieser Phase nicht prüfbar, kein Defekt).
- [x] **AC-7 (Abnahme nach Auslieferung, Entscheidung des Product Owners 2.12.2026; hier nicht prüfbar, kein Defekt; Nachweis folgt in docs/artifacts/versuch-583-chat-hochladen.md und im Issue):** Given das Abbruchkriterium trifft zu / When M1, M2 oder M3 in einem der beiden Clients scheitert / Then bleibt der Schalter leer, es wird nichts weiter gebaut, #583 wird mit dem Befund geschlossen und der Code bleibt nur, wenn er hinter dem leeren Schalter unschädlich ist.
  - Beleg: OFFEN, Phase Versuch nach Validierung (Abbruch hängt am Versuch; kein Defekt). Unschädlichkeit hinter leerem Schalter ist durch AC-1 belegt.
- [x] **AC-8:** Given `betrieb/einstellungen.beispiel` und `docs/betrieb.md` / When sie gelesen werden / Then ist `FR_CHAT_HOCHLADEN_KONTEN` mit Vorgabe leer beschrieben, ebenso der Versuch und das Abbruchkriterium.
  - Beleg: PROVEN. Code reference: engine/instanz.py:107. betrieb/einstellungen.beispiel und docs/betrieb.md (Abschnitt Fotos im Chat hochladen, Tabellenzeile) nennen den Schalter, Vorgabe leer, Versuch und Abbruchkriterium. Der Hinweis zur Konten-Umgebungsdatei stimmt: Der Dienst bekommt sie per EnvironmentFile, instanz.wert liest die Umgebung (gleiches Muster wie FR_GRENZE_REISEN).
- [x] **AC-9:** Given alle Sprachen / When `test_texte.py` läuft / Then sind die neuen Texte vollständig; die Ausnahmelisten wurden nicht länger.
  - Beleg: PROVEN. Code reference: engine/texte_de.py:4587 und engine/texte_en.py:4585 (5 Schlüssel je Sprache, es gibt nur diese zwei Sprachdateien). git diff HEAD auf engine/tests/test_texte.py ist leer, test_texte.py grün.
- [x] **AC-10:** Given der Umfang / When gebaut ist / Then höchstens 5 produktive Dateien und etwa ±250 Zeilen Produktivcode; bei Überschreitung wurde gestoppt und neu geschätzt.
  - Beleg: BEWUSSTE ABWEICHUNG, vom Product Owner mit GREEN freigegeben. Produktivzeilen: konnektor 74, rueckmeldungen 22, instanz 6, Texte 10, HTML 176, deploy.sh 1, zusammen etwa 290 statt etwa 230 (Grenze ±250). Dateien: konnektor, html, rueckmeldungen, instanz, zwei Textdateien (als Gruppe), dazu deploy.sh mit einer Zeile; die Spec nannte deploy.sh nicht, die Änderung ist aber nötig und test_betrieb prüft sie.

## Dialog

### Runde 1
**Adversary:** Versuch, die Schalter-Grenzen zu brechen. Sonden (kurze Testdatei, danach gelöscht): Ergebnis von Anfrage A (Konto im Schalter) im selben Thread bei Anfrage B (Gast im Schalter, Konto außerhalb, anderes Werkzeug, Batch mit abgelehntem zweiten Aufruf), Personen ohne Konto, leere Zugänge, kaputte params bei resources/read, OPTIONS und GET auf Varianten des Link-Pfads.
**Implementierer:** Ergebnisse: kein Leck, die Rücksetzung steht in antwort_auf vor jeder Verarbeitung (Code reference: engine/konnektor.py:3617), gesetzt wird erst nach erfolgreicher Token-Erzeugung (Code reference: engine/konnektor.py:3660). Kein Zugang ohne Konto oder mit leerem Zugang bekommt resources (konto_von_person liefert None, None ist nicht im Set). Köpfe nur auf POST und OPTIONS von /hochladen/<token> (Code reference: engine/rueckmeldungen.py:1394).

Findings Runde 1:

Finding:
  ID: F001
  Severity: LOW
  Category: edge_case
  Code reference: engine/konnektor.py:3677
  Description: chat_app prüft "gesperrt" nur beim konto-weiten Zugang. Beim Zugang je Reise (ohne konto_id) wird nur konto_von_person im Schalter geprüft; ein gesperrtes Konto im Schalter bekommt dort resources/list (Sonde bestätigt). Der Docstring sagt "nicht gesperrt" für beide Wege.
  Spec requirement: AC-1 und Schalter-Beschreibung — nur Konten im Schalter; gesperrte Konten sollten nichts erhalten
  Conflict: Nur die leere Hülle (Ressourcenliste) ist sichtbar; Token und Schreibweg bleiben durch die bestehenden Prüfungen des Dienstes geschützt, und der Zugang je Reise prüft das Konto auch sonst nicht. Kein Datenleck.
  Remediation: Optional das Konto der Person laden und "gesperrt" prüfen, oder den Docstring anpassen.

Finding:
  ID: F002
  Severity: LOW
  Category: edge_case
  Code reference: engine/rueckmeldungen.py:1394
  Description: _link_mit_token verwendet strip("/"); /hochladen/<token>/ (mit Schrägstrich am Ende) bekommt auf OPTIONS 204 mit Allow-Origin. Es ist derselbe Token-Ort in anderer Schreibweise.
  Spec requirement: AC-5 — nur /hochladen/<token>
  Conflict: Keine Ausweitung auf andere Orte oder Anmeldedaten; /hochladen/<token>/x bleibt 501 ohne Kopf.
  Remediation: Optional ohne Schrägstrich am Ende vergleichen.

Finding:
  ID: F003
  Severity: LOW
  Category: edge_case
  Code reference: engine/hochladen_app.html:156
  Description: Die Meldung "Dateiauswahl nicht verfügbar" erscheint nach 2 Sekunden, wenn weder ein blur-Ereignis noch eine Datei kam, und wird danach nicht mehr ausgeblendet, auch wenn der Dialog später doch Dateien liefert. In einer Sandbox kann blur ausbleiben, obwohl die Auswahl offen ist. Der Versuch im echten Client prüft genau das (M2).
  Spec requirement: AC-4 / Abschnitt Oberfläche Punkt 4
  Conflict: Mögliche Fehlmeldung, kein Datenverlust.
  Remediation: Die Meldung beim change-Ereignis ausblenden.

Finding:
  ID: F004
  Severity: LOW
  Category: security
  Code reference: engine/hochladen_app.html:88
  Description: structuredContent.link wird nur auf http(s) geprüft, nicht auf die eigene Adresse; fetch geht an dieses Ziel. Der Wert stammt vom eigenen Konnektor (Code reference: engine/konnektor.py:3660), die CSP connectDomains (Code reference: engine/konnektor.py:3702) begrenzt das Ziel auf die Instanz. Anzeigetexte laufen über textContent und html.escape, Skripttexte über json.dumps mit maskiertem "<"; kein XSS-Weg gefunden.
  Spec requirement: Risiko-Tabelle "Link in der Oberfläche statt nur im Text"
  Conflict: Nur eine Notiz; die Verteidigung hängt an der Client-CSP.
  Remediation: Optional den Ursprung des Links gegen den der Seite prüfen.

### Runde 2
**Adversary:** Nachprüfung der Pflichtpunkte mit Gegenfragen: Gilt die Byte-Gleichheit nur wegen eines Fixtures? Läuft der Browsertest wirklich (Skip)? Wird nachträglich aus Textinhalten ersetzt? Liefert deploy.sh die HTML-Datei aus? Sind die Ausnahmelisten von test_texte unverändert?
**Implementierer:** re.sub arbeitet einmal über die Rohdatei, eingesetzte Texte werden nicht erneut gescannt (Code reference: engine/konnektor.py:3689). Der Browsertest ist in diesem Lauf nicht übersprungen. KN_MODULE in betrieb/deploy.sh nennt hochladen_app.html, test_betrieb prüft die Kopierliste gegen die Importe. git diff HEAD zu engine/tests/test_texte.py ist leer. Die Basisprüfsumme stammt aus dem Lauf vor der Änderung (im Test festgehalten). Texte in zwei Sprachdateien (Code reference: engine/texte_de.py:4587, Code reference: engine/texte_en.py:4585). Der Schalter wird aus Umgebung und Einstellungsdatei gelesen (Code reference: engine/instanz.py:107).

Testlauf: 371 passed, 1 skipped (test_konnektor_app_583, test_konnektor, test_rueckmeldungen, test_bilder_eigen, test_sicherheit, test_texte, test_protokolle_ohne_pfade). Der eine Skip gehört nicht zu den neuen Tests (583-, Text- und Protokolltests liefen separat mit -rs: 118 passed, 0 übersprungen). Keine Brüche in Runde 2.

Confirmations:

Confirmation:
  AC: AC-8
  Code reference: engine/instanz.py:107
  Evidence: chat_hochladen_konten liefert eine Menge; leer, fehlend und Leerzeichen ergeben die leere Menge, Umgebung vor Datei (Test grün).
  Status: CONFIRMED

Confirmation:
  AC: AC-9
  Code reference: engine/texte_de.py:4587
  Evidence: Fünf neue Schlüssel hochladen.app.* in Deutsch; Ausnahmelisten unverändert.
  Status: CONFIRMED

Confirmation:
  AC: AC-9
  Code reference: engine/texte_en.py:4585
  Evidence: Dieselben fünf Schlüssel in Englisch; test_texte.py grün.
  Status: CONFIRMED

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`). Geschriebenes Feld dieses Vorhabens: Thread-Local _app_ergebnis. Bedingung davor: wird nur in bild_hochladelink nach erfolgreicher Token-Erzeugung geschrieben und zu Beginn jeder Nachricht auf None gesetzt. Test für diesen Weg: test_werkzeug_im_schalter_text_wie_bisher_und_structured_content, test_gast_im_schalter_dieselbe_ablehnung_ohne_token und die Sonde zum Übertrag zwischen Anfragen (Befund: kein Leck).

## Verdict

VERDICT: VERIFIED

Alle prüfbaren Punkte belegt (AC-1 bis AC-5, AC-8, AC-9); AC-6 und AC-7 Abnahme nach Auslieferung (Entscheidung des Product Owners 2.12.2026, kein Defekt); AC-10 bewusste, vom Product Owner freigegebene Abweichung (rund 290 Zeilen statt rund 230). Vier LOW-Befunde (F001 bis F004), keiner blockiert. Tests: 371 bestanden, 0 fehlgeschlagen, 1 übersprungen (nicht in den neuen Tests).

## Geprüfte Dateien

- sha256:edd36f14dab1d31b7ead601adcd80dacacdc36d1c6df6457373e53cdf897bac2  engine/hochladen_app.html
- sha256:69817ec60600e1fccbf24279332f3b688f8415aee638da3df23b435bf52cabe2  engine/instanz.py
- sha256:8146b78aff4e75445ad4c29cfa26c023c7a5e73e776ad15dab54b64a9871ff05  engine/konnektor.py
- sha256:f784a8258d57cabea03f7e91a0001080a62f312ae39baa010c0df225a811bf0a  engine/rueckmeldungen.py
- sha256:6027c5d238025b5627751142cdb7fd39ab12ba9bf8a2a84c0a001c0a63c8bd0b  engine/texte_de.py
- sha256:7c5ecadeae813213b949eae7f8dcd8c538b513ab3761af1763a510b5780baa67  engine/texte_en.py

## Prüfbasis

- base: f4ee60c1e515a267a7d9797784d39db3024ed649
- blob:619a317223adfd8a6891d2a534cc4ff703c6cbdd  engine/hochladen_app.html
- blob:4eada874f316b5f34b283f77245afcc7112dc96b  engine/instanz.py
- blob:e9af08e8292892d29f5eac9ff3a57d50afa422c4  engine/konnektor.py
- blob:82fbbbfa4ac00fbdb67d6a345ce406d4ffd886de  engine/rueckmeldungen.py
- blob:e42d1548c52d67dfd1634ce3ce044409f365d904  engine/texte_de.py
- blob:1d9356e174cf4dd839a348d732e6cd5c201ed240  engine/texte_en.py

## Geprüfte Dateien

- sha256:edd36f14dab1d31b7ead601adcd80dacacdc36d1c6df6457373e53cdf897bac2  engine/hochladen_app.html
- sha256:69817ec60600e1fccbf24279332f3b688f8415aee638da3df23b435bf52cabe2  engine/instanz.py
- sha256:8146b78aff4e75445ad4c29cfa26c023c7a5e73e776ad15dab54b64a9871ff05  engine/konnektor.py
- sha256:f784a8258d57cabea03f7e91a0001080a62f312ae39baa010c0df225a811bf0a  engine/rueckmeldungen.py
- sha256:6027c5d238025b5627751142cdb7fd39ab12ba9bf8a2a84c0a001c0a63c8bd0b  engine/texte_de.py
- sha256:7c5ecadeae813213b949eae7f8dcd8c538b513ab3761af1763a510b5780baa67  engine/texte_en.py

## Prüfbasis

- base: f4ee60c1e515a267a7d9797784d39db3024ed649
- blob:619a317223adfd8a6891d2a534cc4ff703c6cbdd  engine/hochladen_app.html
- blob:4eada874f316b5f34b283f77245afcc7112dc96b  engine/instanz.py
- blob:e9af08e8292892d29f5eac9ff3a57d50afa422c4  engine/konnektor.py
- blob:82fbbbfa4ac00fbdb67d6a345ce406d4ffd886de  engine/rueckmeldungen.py
- blob:e42d1548c52d67dfd1634ce3ce044409f365d904  engine/texte_de.py
- blob:1d9356e174cf4dd839a348d732e6cd5c201ed240  engine/texte_en.py

## Geprüfte Dateien

- sha256:edd36f14dab1d31b7ead601adcd80dacacdc36d1c6df6457373e53cdf897bac2  engine/hochladen_app.html
- sha256:69817ec60600e1fccbf24279332f3b688f8415aee638da3df23b435bf52cabe2  engine/instanz.py
- sha256:8146b78aff4e75445ad4c29cfa26c023c7a5e73e776ad15dab54b64a9871ff05  engine/konnektor.py
- sha256:f784a8258d57cabea03f7e91a0001080a62f312ae39baa010c0df225a811bf0a  engine/rueckmeldungen.py
- sha256:6027c5d238025b5627751142cdb7fd39ab12ba9bf8a2a84c0a001c0a63c8bd0b  engine/texte_de.py
- sha256:7c5ecadeae813213b949eae7f8dcd8c538b513ab3761af1763a510b5780baa67  engine/texte_en.py

## Prüfbasis

- base: f4ee60c1e515a267a7d9797784d39db3024ed649
- blob:619a317223adfd8a6891d2a534cc4ff703c6cbdd  engine/hochladen_app.html
- blob:4eada874f316b5f34b283f77245afcc7112dc96b  engine/instanz.py
- blob:e9af08e8292892d29f5eac9ff3a57d50afa422c4  engine/konnektor.py
- blob:82fbbbfa4ac00fbdb67d6a345ce406d4ffd886de  engine/rueckmeldungen.py
- blob:e42d1548c52d67dfd1634ce3ce044409f365d904  engine/texte_de.py
- blob:1d9356e174cf4dd839a348d732e6cd5c201ed240  engine/texte_en.py

## Geprüfte Dateien

- sha256:edd36f14dab1d31b7ead601adcd80dacacdc36d1c6df6457373e53cdf897bac2  engine/hochladen_app.html
- sha256:69817ec60600e1fccbf24279332f3b688f8415aee638da3df23b435bf52cabe2  engine/instanz.py
- sha256:8146b78aff4e75445ad4c29cfa26c023c7a5e73e776ad15dab54b64a9871ff05  engine/konnektor.py
- sha256:f784a8258d57cabea03f7e91a0001080a62f312ae39baa010c0df225a811bf0a  engine/rueckmeldungen.py
- sha256:6027c5d238025b5627751142cdb7fd39ab12ba9bf8a2a84c0a001c0a63c8bd0b  engine/texte_de.py
- sha256:7c5ecadeae813213b949eae7f8dcd8c538b513ab3761af1763a510b5780baa67  engine/texte_en.py

## Prüfbasis

- base: f4ee60c1e515a267a7d9797784d39db3024ed649
- blob:619a317223adfd8a6891d2a534cc4ff703c6cbdd  engine/hochladen_app.html
- blob:4eada874f316b5f34b283f77245afcc7112dc96b  engine/instanz.py
- blob:e9af08e8292892d29f5eac9ff3a57d50afa422c4  engine/konnektor.py
- blob:82fbbbfa4ac00fbdb67d6a345ce406d4ffd886de  engine/rueckmeldungen.py
- blob:e42d1548c52d67dfd1634ce3ce044409f365d904  engine/texte_de.py
- blob:1d9356e174cf4dd839a348d732e6cd5c201ed240  engine/texte_en.py
