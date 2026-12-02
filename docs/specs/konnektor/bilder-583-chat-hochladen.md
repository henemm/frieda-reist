---
entity_id: bilder-583-chat-hochladen
type: feature
created: 2026-12-02
updated: 2026-12-02
status: draft
workflow: feat-583-bilder-chat
version: "1.0"
tags: [bilder, hochladen, konnektor, mcp-apps, versuch, schalter, testzugang]
---

# Versuch zu Weg C: Fotos direkt im Claude-Chat hochladen über eine MCP-Apps-Oberfläche (#583)

Grundlage: `docs/context/feat-583-bilder-chat.md` (Anfrage, Stand im Code, Recherche vom 2.12.2026, Entscheidungen des Product Owners), `docs/specs/oberflaeche/bilder-582-eigene-fotos.md` (Hochlade-Link, Schreibweg, Hinweis zu Menschen auf Fotos), `docs/specs/betrieb/testkonto-648.md` (Testzugang `frieda-test`), ADR-0001.

## Approval

- [ ] Approved

## Purpose

Heute gibt Frieda im Chat einen Text-Link aus (`bild_hochladelink`, #582), den man in einem Browser öffnen muss. Dieser Versuch prüft, ob sich dieselbe Hochlade-Fläche direkt im Chat zeigen lässt (MCP-Apps-Oberfläche): Dateiauswahl aus der Galerie, Foto geht vom Gerät an Frieda, nicht über das Modell. Ob die Claude-Clients eine solche Oberfläche für einen eigenen Konnektor zeigen, darin eine Dateiauswahl erlauben und Anfragen an die eigene Adresse durchlassen, ist nicht belegt und nur im echten Client prüfbar. Deshalb ist es ein Versuch: kleinster Bau, nur für Konten in einer Instanz-Einstellung, mit festem Abbruchkriterium. Gelingt er, ist die Oberfläche für diese Konten schon brauchbar; das Freischalten für alle ist ein eigener Schritt.

Entscheidungen des Product Owners (2.12.2026), verbindlich:

- **Weg D (Fotos unterwegs an den Tag hängen, Warteschlange ohne Netz) entfällt.** Nicht Teil dieser Spec, kein eigenes Issue.
- **Weg C nur, wenn technisch möglich.** Der Versuch entscheidet. Das Base64-Muster von `icon_set` trägt für Fotos nicht (siehe Kontext), bleibt also nur als Befund im Protokoll.

## Source

- **Kontext und Analyse (verbindlich):** `docs/context/feat-583-bilder-chat.md`.
- **Files:** `engine/konnektor.py` (`initialize` mit `capabilities` in `frieda_antwort` und `antwort_auf`; `BILD_HOCHLADELINK`; `bild_hochladelink`; `werkzeuge_fuer`), `engine/rueckmeldungen.py` (`_ist_link`, `_link`, Route `/hochladen/<token>`), `engine/konten.py` (`hochladelink_anlegen`), `engine/instanz.py` (`wert`, `konten_wert`), `betrieb/einstellungen.beispiel`, `docs/betrieb.md`, `engine/texte_<sprache>.py`, `THIRD_PARTY.md`.
- **Quellen der Recherche:** https://claude.com/docs/connectors/building/mcp-apps/quickstart.md, https://claude.com/docs/connectors/building/mcp-apps/design-guidelines, https://claude.com/docs/connectors/building/mcp-apps/embedded-sites.md, https://modelcontextprotocol.io/extensions/apps/overview.md; Gegenstimmen: https://github.com/anthropics/claude-ai-mcp/issues/471, /165, /729, /40 und https://github.com/panyam/mcpkit/issues/370.

## Dependencies

| Abhängigkeit | Art | Bedeutung |
|---|---|---|
| #582 (Hochlade-Link, Schreibweg `bild_hochladen`, Link-Seite) | Voraussetzung, auf `main` | Die Oberfläche nutzt `/hochladen/<token>` unverändert; kein neuer Schreibweg |
| Testzugang `frieda-test` (#648, `docs/betrieb.md`, „Abnahmen über den Testzugang“) | Voraussetzung für die Abnahme | Einziges Konto, das im Schalter steht und für die Abnahme Schreibwerkzeuge nutzen darf |
| MCP-Apps-Erweiterung (Ressource `ui://`, `text/html;profile=mcp-app`, `_meta.ui.*`) | Fremdspezifikation | Aufbau von Ressource, Capability und Brücke (postMessage); Stand beim Bau gegen die Spezifikationsseite prüfen |
| Claude-Clients (claude.ai, Desktop) | Fremdsystem, Ergebnis offen | Zeigen der Oberfläche, Dateiauswahl, Netzfreigabe über `connectDomains` |
| `engine/instanz.py` (`wert`) | intern | Schalter `FR_CHAT_HOCHLADEN_KONTEN` |
| Textkatalog (ADR-0006), `engine/tests/test_texte.py` | intern | Texte der Oberfläche in allen Sprachen |
| Playwright (Chromium) | Testwerkzeug | Browsertest der Oberfläche mit nachgestelltem Host |
| Tests der einbindenden Instanz | Betrieb | `tools/list` und `initialize` ändern sich nur für Konten im Schalter; trotzdem vor dem Vorspulen mit dem Branch |

## Scope

### Nicht Teil

- Weg D (Reisetagebuch, Warteschlange ohne Netz): vom Product Owner gestrichen.
- Ausweichweg (b): Foto als Base64 über ein nur für die App sichtbares Werkzeug (`_meta.ui.visibility: ["app"]`, `callServerTool`). Wird **nicht gebaut**; scheitert (a) an CSP oder CORS, steht das als Befund im Protokoll.
- Freischalten für alle Konten und die Nutzer-Doku unter `/info/funktionen/`: eigener Folgeschritt nach erfolgreichem Versuch (Entscheidung des PO). Begründung: Eine Seite für Nutzer:innen über eine Funktion, die nur das Testkonto sieht, wäre falsch; Texte unter `info.bereich.bilder.…` kommen mit dem Freischalten.
- Kein neuer Schreibweg, keine neue Route für Fotos, keine Änderung der Verarbeitung (Metadaten, HEIC, Grenzen) im Schreibweg.
- Keine Oberfläche für andere Werkzeuge.

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `engine/konnektor.py` | MODIFY | Capability, `resources/list` und `resources/read` (beide Endpunkte), `_meta.ui` am Werkzeug, `structuredContent` im Ergebnis; alles nur für Konten im Schalter |
| `engine/hochladen_app.html` | CREATE | Oberfläche: Brücke, Dateiauswahl, Hinweis, Fortschritt, Ergebnis; Texte als Platzhalter, vom Konnektor aus dem Textkatalog eingesetzt |
| `engine/rueckmeldungen.py` | MODIFY | nur `/hochladen/<token>`: Antwortköpfe für Anfragen aus dem Sandbox-Ursprung (nur nach Befund im Versuch) und `OPTIONS` |
| `engine/instanz.py` | MODIFY | Hilfsfunktion `chat_hochladen_konten()` (Liste der Konto-Kennungen aus `FR_CHAT_HOCHLADEN_KONTEN`, Vorgabe leer) |
| `engine/texte_de.py`, `engine/texte_en.py`, alle weiteren `engine/texte_<kürzel>.py` | MODIFY | Texte der Oberfläche in allen Sprachen (zählt als eine Änderung) |
| `betrieb/einstellungen.beispiel`, `docs/betrieb.md` | MODIFY | Schalter beschreiben (Vorgabe leer = aus), Versuch und Abbruchkriterium |
| `docs/konnektor.md` | MODIFY | Ein Absatz: Oberfläche am Werkzeug `bild_hochladelink`, Schalter |
| `engine/tests/test_konnektor_app_583.py`, `engine/tests/seiten_hochladen_app.mjs` | CREATE | Hauptprüfungen und Browsertest |
| `engine/tests/test_texte.py`, `engine/tests/test_betrieb.py` | CHECK | Ausnahmelisten bleiben, Einstellungsbeispiel nennt den Schalter |
| `docs/artifacts/versuch-583-chat-hochladen.md` | CREATE | Versuchsprotokoll (Messpunkte, Ergebnis je Client, Befunde); ohne echte Reisen, Pfade, Adressen |
| `engine/vendor/`, `THIRD_PARTY.md` | CHECK | **Keine** Fremddatei (Entscheidung unten) |

### Estimated Changes

- Dateien: 5 produktiv (`konnektor.py`, `hochladen_app.html`, `rueckmeldungen.py`, `instanz.py`, Textdateien als eine Gruppe), dazu Doku und Tests.
- Zeilen Produktivcode: etwa +230/-5 (`konnektor.py` etwa +90, `hochladen_app.html` etwa +110 einschließlich Skript und Stil, `rueckmeldungen.py` etwa +15, `instanz.py` etwa +10, Textschlüssel etwa +12 je Sprache); Tests etwa +200, Doku und Protokoll etwa +80.
- Das liegt innerhalb der Grenze (4 bis 5 Dateien, ±250 Zeilen Produktivcode). Die Textdateien zählen als eine Gruppe, weil sie nur Schlüssel in allen Sprachen ergänzen. Wächst der Code darüber, wird gestoppt und neu geschätzt.

## Implementation Details

Technische Entscheidungen des Tech Leads.

### Schalter

`FR_CHAT_HOCHLADEN_KONTEN`: Liste von Konto-Kennungen, durch Komma getrennt, Vorgabe leer, aus `instanz.wert` gelesen (Umgebung vor Datei, wie alle Einstellungen). Die Funktion `chat_hochladen_konten()` in `engine/instanz.py` liefert die Menge; der Konnektor prüft damit `zugang["konto_id"]`. **Ohne Eintrag ändert sich nichts**: `initialize` meldet weiter nur `{"tools": {}}`, `tools/list` ist byte-gleich zu heute, `resources/*` antworten wie für eine unbekannte Methode, das Werkzeug gibt nur den Text-Link. Der Versuch läuft damit nur mit dem Testzugang und berührt niemanden sonst. Die Entscheidung gilt je Anfrage, kein Zustand im Prozess.

### Konnektor (beide Endpunkte: `frieda_antwort` konto-weit und `antwort_auf` je Reise)

Für Konten im Schalter, an einer gemeinsamen Stelle, damit beide Endpunkte dasselbe tun:

1. `initialize`: zusätzlich zu `tools` die Erweiterung für MCP Apps und `resources` (nur `list` und `read`, ohne Abonnement). Der genaue Schlüssel der Erweiterung wird beim Bau der Spezifikation entnommen und im Test festgehalten.
2. `resources/list`: genau eine Ressource `ui://frieda/hochladen` mit `mimeType: text/html;profile=mcp-app`, Name und Beschreibung aus dem Textkatalog.
3. `resources/read` für diese Adresse: der HTML-Inhalt aus `engine/hochladen_app.html` (Texte eingesetzt, in der Sprache der Anfrage wie die übrigen Konnektor-Texte) und `_meta.ui.csp.connectDomains = [KN_BASIS]`, sonst keine Domain, keine `resourceDomains`, keine `frameDomains`. Jede andere Adresse gibt den üblichen Fehler „unbekannte Ressource“.
4. `tools/list`: am Werkzeug `bild_hochladelink` `_meta.ui.resourceUri = "ui://frieda/hochladen"` und zusätzlich der Altschlüssel `_meta["ui/resourceUri"]` (Clients, die nur den alten Schlüssel kennen).
5. `tools/call` `bild_hochladelink`: das Ergebnis behält den Text mit dem Link unverändert (Rückfall, falls die Oberfläche nicht erscheint) und trägt zusätzlich `structuredContent` mit `link` (die volle Adresse `<KN_BASIS>/hochladen/<token>`), `minuten`, `max` und `ding`. Der Token entsteht wie heute durch `konten.hochladelink_anlegen`; es gibt keinen zweiten Weg zum Token.

Keine neue Sicherheitsgrenze: Die Oberfläche bekommt nur, was der Chat ohnehin zeigt (den Link). Rolle, Ablauf, Zähler und Bindung an Reise und Person prüft weiter der Rückmeldedienst bei jedem Foto.

### Oberfläche (`engine/hochladen_app.html`)

Eine einzelne HTML-Datei ohne fremde Ressourcen, ohne externe Skripte, Schriften oder Bilder (die CSP der Sandbox lässt ohnehin nur zu, was deklariert ist). Ablauf:

1. **Brücke zum Host** (siehe nächster Abschnitt): initialisieren, dann auf das Werkzeugergebnis warten und den Link aus `structuredContent.link` nehmen. Fehlt er, zeigt die Oberfläche eine Meldung „Bitte Frieda um einen neuen Link“ statt einer Dateiauswahl.
2. **Anzeige:** Überschrift mit Ding, Hinweis zu Menschen auf Fotos (Wortlaut und Reihenfolge wie auf der Seite hinter dem Link, `docs/specs/oberflaeche/bilder-582-eigene-fotos.md`, V17; derselbe Textschlüssel, nicht kopiert), Knopf „Fotos auswählen“ (`<input type="file" accept="image/*" multiple>`), je Foto Zeile mit „wird hochgeladen …“ oder „✓ hochgeladen“ oder Ablehnung mit dem Grund, unten Restzeit und Restzahl.
3. **Senden:** je Foto ein `fetch` POST der rohen Bytes an den Link, wie es die Seite hinter dem Link heute tut (Form von Methode, Kopfzeilen und Antworten wird beim Bau aus `_link` gelesen und nicht neu erfunden). Zwei Fotos höchstens gleichzeitig, kein Zwischenspeichern, keine Warteschlange.
4. **Fehler:** „Link abgelaufen“ (eine Ablehnung für alle Fälle, wie #582), zu groß, falsches Format, Grenze, zu viele Anfragen: die Meldungen und Schlüssel aus #582; neu nur zwei Meldungen für den Versuch: „Keine Verbindung zu Frieda“ (Netzfehler, etwa wenn der Client die Verbindung sperrt) und „Dateiauswahl nicht verfügbar“ (wenn der Knopf keine Auswahl öffnet oder keine Datei ankommt, Zeitgrenze im Skript).
5. **Größe:** meldet dem Host die Höhe (Teil der Brücke); bei 360 px Breite keine Überbreite.

Gestaltung: nur Bausteine und Farben der Vorlage in vereinfachter Form (Atomic Design, ADR-0002). Weil die Datei im Client in einer fremden Sandbox läuft und nicht Teil der Reiseseite ist, kommt sie nicht auf die Bausteinseite; ein Satz in `docs/design.md` genügt erst beim Freischalten für alle. Die Hochlade-Seite ist ohnehin schon eine freigegebene Oberfläche (#582, V17); die Chat-Fläche zeigt dieselben Texte in kleinerer Form. Vor dem Freischalten für alle zeigt Claude den Product Owner einen Entwurf („erst zeigen, dann bauen“, #436); für den Versuch mit dem Testzugang ist kein Entwurf nötig, weil nur der Testzugang die Oberfläche sieht.

### Brücke zum Host: selbst geschrieben, nicht vendort

Entscheidung: **minimal selbst nach Spezifikation**, keine vendorte Datei des SDK `@modelcontextprotocol/ext-apps`. Gründe: (1) Das SDK wird als Paket mit Abhängigkeiten gebündelt (unter anderem eine Schema-Bibliothek) und wäre als einzelne Datei um ein Vielfaches größer als der gesamte restliche Code der Oberfläche; ein Fremdstück, das niemand prüft, in eine Sandbox mit Zugriff auf einen Upload-Link zu legen, ist schlechter als 40 eigene Zeilen. (2) Gebraucht wird nur ein kleiner Ausschnitt: JSON-RPC über `window.parent.postMessage`, eine Anfrage `ui/initialize` (mit Name, Version und Fähigkeiten der App), danach die Benachrichtigung „initialisiert“, Empfang der Benachrichtigung mit dem Werkzeugergebnis und das Melden der Größe. (3) Keine neue Fremdbibliothek ohne ausdrückliche Freigabe (Arbeitsregel); `THIRD_PARTY.md` bleibt unverändert. Die Nachrichtennamen und die Protokollversion werden beim Bau der Spezifikationsseite entnommen und stehen als Konstanten am Dateianfang; der Browsertest bildet den Host nach genau diesen Konstanten nach. Die App antwortet nur auf Nachrichten, deren `source` das Elternfenster ist. Zeigt sich im Versuch, dass der Host etwas verlangt, das die kleine Brücke nicht leistet, ist das ein Befund; dann wird entschieden, ob das SDK vendort wird, nicht vorher.

### Rückmeldedienst (nur falls der Versuch es verlangt)

Die Oberfläche läuft in einem Sandbox-Ursprung, der nicht die Adresse der Instanz ist; ein `fetch` von dort ist eine Anfrage zwischen Ursprüngen. Die Route `/hochladen/<token>` muss sie dann zulassen (Antwortkopf `Access-Control-Allow-Origin`, `OPTIONS` für die Vorabfrage mit erlaubten Köpfen). Festlegungen:

- **Nur** `/hochladen/<token>` (nach `_ist_link`), kein anderer Ort, insbesondere nicht die angemeldeten Routen unter `/<reise>/…`; ein Test belegt, dass andere Orte keine solchen Köpfe tragen.
- Das Geheimnis ist der Token im Pfad; auf dieser Route gibt es keinen Cookie und keine Anmeldung, es werden keine Anmeldedaten mitgeschickt (`Access-Control-Allow-Credentials` wird nie gesetzt). Daher ist `*` als erlaubter Ursprung hier vertretbar, wenn der Sandbox-Ursprung der Clients nicht stabil benennbar ist (gehasht je Sitzung); sonst wird der konkrete Ursprung eingetragen. Welche Lösung gilt, entscheidet der Versuch und steht im Protokoll.
- Die Köpfe werden zuerst nur lokal und im Browsertest gebaut; ob sie im echten Client nötig sind, zeigt der Versuch. Sind sie unnötig (zum Beispiel weil der Client Anfragen über einen eigenen Weg stellt), werden sie nicht ausgeliefert.
- Drosselung, Rollenprüfung, Zähler und Ablauf bleiben unverändert.

### Versuch und Abnahme

Gebaut wird Test-zuerst (RED, dann GREEN) bis zum Zustand „Schalter an, Oberfläche liefert Link und kann senden“, geprüft im Browsertest. Danach läuft der Versuch im echten Client, ausschließlich über den Testzugang `frieda-test` (#648, nie über das Konto des Product Owners; Einladungen nur an Unteradressen des Testpostfachs; Testreise wird danach mit `konten.py vormerken <reise>` entfernt):

| Messpunkt | Frage |
|---|---|
| M1 Erscheinen | Zeigt der Client nach Aufruf von `bild_hochladelink` die Oberfläche im Chat (nicht nur den Text)? |
| M2 Dateiauswahl | Öffnet „Fotos auswählen“ die Auswahl (Galerie, Dateien)? Kommt die Datei im Skript an? |
| M3 Senden | Kommt das Foto an (Bild in der Testreise, Metadaten entfernt, Nennung „Foto: <Name>“)? Welcher Ursprung und welcher Fehler erscheinen, wenn nicht (Konsole, Netzprotokoll)? |
| M4 Fehlerfall | Abgelaufener Link zeigt „Link abgelaufen“ in der Oberfläche; Netz gesperrt zeigt „Keine Verbindung zu Frieda“. |
| M5 Rückfall | Zeigt der Client keine Oberfläche, bleibt der Text-Link im Chat benutzbar. |

Clients: **claude.ai im Browser** (Claude prüft selbst über die Chrome-Erweiterung, mit Netzprotokoll und Konsole) und **Claude Desktop**. Ergebnis je Client und Messpunkt als Protokoll in `docs/artifacts/versuch-583-chat-hochladen.md` (ohne echte Reisen, Adressen, Pfade; Pfade nach `engine/tests/test_protokolle_ohne_pfade.py`) und zusammengefasst im Issue #583.

**Abbruchkriterium:** Erscheint die Oberfläche nicht (M1), lässt sich keine Datei wählen (M2) oder senden (M3) in **mindestens einem** der zwei prüfbaren Clients, wird nichts weiter gebaut. Der Schalter bleibt leer, das Ergebnis geht ins Issue, #583 wird mit dem Befund geschlossen (Weg B bleibt); der Code bleibt nur, wenn er hinter dem leeren Schalter unschädlich ist, sonst wird er in einem eigenen Commit zurückgenommen. Das Protokoll hält fest, an welcher Stelle es scheiterte (zum Beispiel Oberfläche fehlt, Dateiauswahl gesperrt, `connectDomains` ignoriert) und ob Ausweichweg (b) dann überhaupt eine Aussicht hätte.

**Erfolgskriterium des Versuchs:** M1 bis M3 in beiden prüfbaren Clients; M4 und M5 wie beschrieben. Dann ist die Oberfläche für Konten im Schalter brauchbar. Das Freischalten für alle (Schalter, Nutzer-Doku, Entwurf nach #436) ist ein eigener Schritt und braucht eine eigene Entscheidung des Product Owners.

### Abnahmeweg (entschieden 2.12.2026)

- **Nur Browser und Desktop.** Mobile Clients und Offline sind vom Product Owner als nicht relevant gestrichen.
- **claude.ai-Konto:** Der Versuch läuft im claude.ai-Konto des Product Owners mit dem Konnektor des Testzugangs `frieda-test` als zusätzlichem, eigenem Konnektor. Die Sperre aus #648 gilt dem Frieda-Konto des Product Owners, nicht seinem claude.ai-Konto: Alle Schreibvorgänge laufen über das Frieda-Konto des Testzugangs und berühren keine echte Reise. Im Versuch wird nur der Konnektor des Testzugangs aufgerufen; Claude trägt ihn bei Bedarf über die Chrome-Erweiterung ein und prüft claude.ai im Browser selbst, Claude Desktop über die Bildschirmsteuerung.

## Test Plan

### Automated Tests (TDD RED)

Je Fall ein Test, zuerst der Test, dann der Code. Erfundene Konten und Reisen; beide Beispielreisen. Hauptdatei `engine/tests/test_konnektor_app_583.py`.

- [ ] GIVEN ein Konto, das in `FR_CHAT_HOCHLADEN_KONTEN` steht WHEN `initialize` an einem der beiden Endpunkte (`frieda_antwort`, `antwort_auf`) läuft THEN melden beide die Erweiterung für MCP Apps und `resources`; GIVEN ein Konto außerhalb THEN bleibt es bei `{"tools": {}}`.
- [ ] GIVEN ein Konto im Schalter WHEN `resources/list` THEN genau eine Ressource `ui://frieda/hochladen` mit `mimeType` `text/html;profile=mcp-app`; GIVEN ein Konto außerhalb oder ein leerer Schalter THEN antwortet der Konnektor wie auf eine unbekannte Methode.
- [ ] GIVEN ein Konto im Schalter WHEN `resources/read` für die Ressource THEN kommt HTML mit allen eingesetzten Texten (keine unersetzten Platzhalter) und `_meta.ui.csp.connectDomains` ist genau `[KN_BASIS]`, ohne weitere Domains und ohne `resourceDomains` oder `frameDomains`; GIVEN eine andere Adresse THEN Fehler „unbekannte Ressource“.
- [ ] GIVEN ein Konto im Schalter WHEN `tools/list` THEN trägt nur `bild_hochladelink` `_meta.ui.resourceUri` und `_meta["ui/resourceUri"]`; GIVEN ein Konto außerhalb THEN ist die Werkzeugliste **byte-gleich** zu der aus einem Lauf vor dieser Änderung (festgehaltene Prüfsumme der JSON-Ausgabe).
- [ ] GIVEN ein Konto im Schalter WHEN `bild_hochladelink` aufgerufen wird THEN enthält das Ergebnis den Text mit dem Link wie bisher und `structuredContent` mit `link` (`<KN_BASIS>/hochladen/<token>`), `minuten`, `max`, `ding`; der Token steht in `konten.db` nur als Hash; GIVEN ein Konto außerhalb THEN gibt es kein `structuredContent`.
- [ ] GIVEN ein Konto im Schalter, dessen Rolle für Bilder nicht reicht (gast) WHEN `bild_hochladelink` THEN dieselbe Ablehnung wie heute, kein Token, kein `structuredContent`.
- [ ] GIVEN `instanz.chat_hochladen_konten()` THEN ergibt eine leere oder fehlende Einstellung die leere Menge, Leerzeichen und leere Einträge werden ignoriert, die Umgebung gilt vor der Datei.
- [ ] GIVEN `betrieb/einstellungen.beispiel` und `docs/betrieb.md` THEN nennen beide `FR_CHAT_HOCHLADEN_KONTEN` mit der Vorgabe „leer = aus“ (`test_betrieb.py`).
- [ ] GIVEN `engine/tests/test_texte.py` THEN sind alle neuen Schlüssel der Oberfläche in allen Sprachen vorhanden und die Ausnahmelisten nicht länger; die Zusage „Link gilt 30 Minuten, 10 Fotos“ im Text stimmt mit `konten.HOCHLADELINK_MINUTEN` und `HOCHLADELINK_FOTOS` überein.
- [ ] GIVEN `/hochladen/<token>` WHEN eine Anfrage mit fremdem Ursprung kommt (und nur wenn der Versuch die Köpfe verlangt hat) THEN trägt die Antwort die erlaubten Köpfe und nie `Access-Control-Allow-Credentials`; GIVEN eine angemeldete Route unter `/<reise>/…` oder `/hochladen` ohne Token THEN keine solchen Köpfe; `OPTIONS` auf dem Link-Ort antwortet ohne Schreibwirkung.
- [ ] Browsertest `engine/tests/seiten_hochladen_app.mjs` (Chromium, nachgestellter Host mit postMessage gegen den lokalen Rückmeldedienst): GIVEN die Oberfläche in einem iframe und ein Host, der `ui/initialize` beantwortet und das Werkzeugergebnis mit `structuredContent.link` schickt WHEN eine Datei über `setInputFiles` gewählt wird THEN erscheint zuerst der Hinweis zu Menschen auf Fotos, dann kommt der POST am lokalen Dienst an (Foto in der Testreise), die Zeile zeigt „✓ hochgeladen“, und die Oberfläche meldet dem Host ihre Höhe.
- [ ] Browsertest: GIVEN ein abgelaufener Token WHEN gesendet wird THEN zeigt die Oberfläche „Link abgelaufen“; GIVEN kein `structuredContent.link` THEN keine Dateiauswahl, sondern die Meldung „Bitte Frieda um einen neuen Link“; GIVEN eine Nachricht, deren `source` nicht das Elternfenster ist, THEN wird sie ignoriert.
- [ ] Browsertest: GIVEN eine Breite von 360 px THEN keine Überbreite.
- [ ] Altbestand bleibt grün: `test_konnektor.py`, `test_rueckmeldungen.py`, `test_bilder_eigen.py`, `test_sicherheit.py`.

## Acceptance Criteria

- **AC-1:** Given ein leerer Schalter oder ein Konto außerhalb / When der Konnektor genutzt wird / Then sind `initialize`, `tools/list` (byte-gleich) und das Ergebnis von `bild_hochladelink` unverändert, und `resources/*` antworten wie auf unbekannte Methoden.
- **AC-2:** Given ein Konto im Schalter / When `initialize`, `resources/list`, `resources/read` und `tools/list` an einem der beiden Endpunkte laufen / Then bieten beide dieselbe Ressource `ui://frieda/hochladen` an, `connectDomains` enthält ausschließlich `KN_BASIS`, und `bild_hochladelink` verweist darauf.
- **AC-3:** Given ein Konto im Schalter / When `bild_hochladelink` läuft / Then trägt das Ergebnis den Text-Link wie bisher und `structuredContent` mit dem Link; es gibt keinen zweiten Weg zum Token.
- **AC-4:** Given die Oberfläche im nachgestellten Host / When eine Datei gewählt wird / Then erscheint der Hinweis zu Menschen auf Fotos, das Foto kommt am lokalen Dienst an, und Fortschritt und Ergebnis sind sichtbar; abgelaufener Link, fehlender Link und fremde Nachrichten verhalten sich wie im Test Plan beschrieben.
- **AC-5:** Given die Köpfe für Anfragen zwischen Ursprüngen / When sie ausgeliefert werden / Then nur auf `/hochladen/<token>`, ohne Anmeldedaten; andere Orte tragen sie nicht. Werden sie im Versuch nicht gebraucht, werden sie nicht ausgeliefert.
- **AC-6:** Given der Versuch im echten Client / When er gelaufen ist / Then steht für `claude.ai` im Browser und für Claude Desktop je Messpunkt M1 bis M5 ein Ergebnis im Protokoll `docs/artifacts/versuch-583-chat-hochladen.md` und im Issue #583, ausschließlich über den Testzugang.
- **AC-7:** Given das Abbruchkriterium trifft zu / When M1, M2 oder M3 in einem der beiden Clients scheitert / Then bleibt der Schalter leer, es wird nichts weiter gebaut, #583 wird mit dem Befund geschlossen und der Code bleibt nur, wenn er hinter dem leeren Schalter unschädlich ist.
- **AC-8:** Given `betrieb/einstellungen.beispiel` und `docs/betrieb.md` / When sie gelesen werden / Then ist `FR_CHAT_HOCHLADEN_KONTEN` mit Vorgabe leer beschrieben, ebenso der Versuch und das Abbruchkriterium.
- **AC-9:** Given alle Sprachen / When `test_texte.py` läuft / Then sind die neuen Texte vollständig; die Ausnahmelisten wurden nicht länger.
- **AC-10:** Given der Umfang / When gebaut ist / Then höchstens 5 produktive Dateien und etwa ±250 Zeilen Produktivcode; bei Überschreitung wurde gestoppt und neu geschätzt.

## Definition of Done

- [ ] Spec vom Product Owner freigegeben.
- [ ] AC-1 bis AC-5, AC-8 bis AC-10 durch Tests belegt, zuerst die Tests (RED), dann der Code (GREEN); die volle Testsuite ist ohne echte Reisen grün; die Tests der einbindenden Instanz laufen mit dem Branch grün.
- [ ] Versuch im echten Client durchgeführt und protokolliert (AC-6).
- [ ] Ergebnis im Issue #583; bei Abbruch (AC-7) mit Befund geschlossen, bei Erfolg Folgeschritt „für alle freischalten“ als eigenes Issue mit Entscheidung des Product Owners angelegt.

## Prüfstelle ADR-0001 (zehn Fragen)

1. **Ontologie statt Sonderfall:** ja. Keine neue Grundform; das Foto bleibt Bild als Eigenschaft der Grundformen (#582). Durchgespielt an beiden Beispielreisen: Die Oberfläche kennt nur Link, Ding und Zähler; das Stadtwochenende (ohne Bilder) und die Beispielreise (Wanderung) verhalten sich gleich.
2. **Kein Katalog:** ja. Keine Art, kein Merkmal, nichts Reisespezifisches; der Schalter ist eine Einstellung der Instanz.
3. **Keine KI in Frieda:** ja. Reine Anzeige und Übertragung; das Modell sieht das Foto nicht.
4. **Die Tür:** Es entsteht kein neues Werkzeug und kein neuer Schreibweg; das bestehende `bild_hochladelink` bekommt eine Oberfläche und `structuredContent`. Konnektor-Tür für Konten im Schalter: `resources/list` und `resources/read` (eine Ressource).
5. **Herkunft:** unverändert wie #582 (Quelle `eigen`, Name, Besitzkennung, Nennung „Foto: <Name>“, Verantwortung bei der hochladenden Person).
6. **Rollen entscheiden:** unverändert; der Rückmeldedienst prüft Rolle, Ablauf und Zähler bei jedem Foto neu, die Oberfläche entscheidet nichts. Der Schalter entscheidet nur, ob die Oberfläche angeboten wird, nicht, wer hochladen darf.
7. **IDs und Verlauf:** unberührt.
8. **PWA:** unberührt (die Oberfläche gehört nicht zur Reiseseite und nicht in den Service Worker).
9. **Claude Code:** Reiseinhalte entstehen im AI-Client; die Abnahme läuft über den Testzugang (#648), nicht über Claude Code oder das Konto des Product Owners.
10. **Dokumentation:** `docs/betrieb.md`, `betrieb/einstellungen.beispiel`, `docs/konnektor.md`, Versuchsprotokoll. Die Nutzer-Doku `/info/funktionen/` folgt erst beim Freischalten für alle (Begründung im Abschnitt „Nicht Teil“).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Ein Versuch hinter einem Schalter ändert keine Grundform, keinen Schreibweg und keinen Vertrag mit bestehenden Konten; die Entscheidungen (eigene Brücke statt SDK, Köpfe nur auf dem Link-Ort) stehen in dieser Spec. Wird die Oberfläche für alle freigeschaltet, ist zu prüfen, ob die Entscheidung zu Ressourcen und Erweiterungen im Konnektor eine ADR braucht.

## Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| Claude zeigt die Oberfläche bei eigenen Remote-Konnektoren nicht (gemeldete Fehler) | Versuch zuerst, Abbruchkriterium; Text-Link bleibt als Rückfall im selben Ergebnis |
| Dateiauswahl in der Sandbox gesperrt | Messpunkt M2; Meldung „Dateiauswahl nicht verfügbar“; bei Fehlschlag Abbruch, Weg B bleibt |
| Client ignoriert `connectDomains` oder die Sandbox-Köpfe passen nicht | Messpunkt M3 mit Netzprotokoll; Befund im Protokoll; Ausweichweg (b) nicht gebaut |
| Link in der Oberfläche statt nur im Text | Der Link steht ohnehin im Chat; gleiche Grenzen (30 Minuten, 10 Fotos, Bindung an Person, Rolle je Foto); keine Anmeldedaten in der App |
| Köpfe für Anfragen zwischen Ursprüngen erweitern die Angriffsfläche | nur `/hochladen/<token>`, nie mit Anmeldedaten, Test auf andere Orte; werden nur gebaut, wenn der Versuch sie braucht |
| Selbst geschriebene Brücke weicht von der Spezifikation ab | Konstanten aus der Spezifikationsseite, Browsertest mit nachgestelltem Host, Versuch im echten Client; Befund führt zur Entscheidung über das SDK |
| Der Versuch berührt andere Nutzer:innen | Schalter leer als Vorgabe, nur Testzugang, `tools/list` für alle anderen byte-gleich (Test) |
| Konnektor des Testzugangs fehlt im claude.ai-Konto | Claude trägt ihn vor dem Versuch als zusätzlichen Konnektor ein (siehe Abnahmeweg) |
| Instanzen nutzen `initialize` und `tools/list` | Tests der einbindenden Instanz vor dem Vorspulen mit dem Branch |

## Known Limitations

- Mobile Clients (iPhone, Android): vom Product Owner als nicht relevant gestrichen (2.12.2026).
- Der Versuch beweist nur das Verhalten der geprüften Client-Versionen; Claude kann das später ändern. Das Protokoll nennt Datum und Versionen.
- Die Oberfläche ist nur für Konten im Schalter sichtbar; eine Nutzer-Doku gibt es erst beim Freischalten.
- Kein Hochladen ohne Netz und kein Zwischenspeichern: vom Product Owner als nicht relevant gestrichen (Weg D entfällt).

## Changelog

- 2026-12-02: Erste Fassung der Spec zum Versuch Weg C (#583); Weg D gestrichen; eigene Brücke statt SDK; Schalter `FR_CHAT_HOCHLADEN_KONTEN`; Versuch nur über den Testzugang; Abnahmeweg festgelegt.
- 2026-12-02: Mobil und Offline vom Product Owner gestrichen; Abnahme im claude.ai-Konto des PO mit dem Konnektor des Testzugangs.
