# Kontext: #583 Bilder später – Hochladen im Claude-Chat (MCP Apps) und Reisetagebuch

## Anfrage

Teil des Bildkonzepts aus #455 (Wege C und D), nach Stufe 2 (#582, geschlossen):

- **Weg C:** Upload-Fläche direkt im Chat über die MCP-Apps-Erweiterung; das Foto geht vom Gerät an Frieda, nicht über das Modell. Laut Konzept erst bauen, wenn die Claude-Apps (auch mobil) das verlässlich können; **zuerst ein Versuch**.
- **Weg D:** Fotos unterwegs an den Tag hängen (Reisetagebuch); Hochladen ohne Netz über eine Warteschlange im Browser. Weg B (#582) ist die Grundlage.

Meilenstein M6 „Später“, Ort `imac` (Abnahme in der Claude-App).

## Stand im Code (gelesen 2.12.2026)

- **Konnektor** (`engine/konnektor.py`, ~3900 Zeilen): eigenes JSON-RPC ohne MCP-SDK. `initialize` meldet nur `capabilities: {"tools": {}}` (Zeilen ~2777 und ~3622, zwei Endpunkte: je Reise und Konto-weit). Keine `resources/*`, keine `_meta`-Felder, keine Extensions. Für MCP Apps nötig: `resources/list`/`resources/read` mit `ui://`-Ressource (HTML), `_meta.ui.resourceUri` am Werkzeug, Erweiterung in den Capabilities, CSP-Angaben für den Upload-Server.
- **Weg B vorhanden (#582):** Werkzeug `bild_hochladelink` (Zeile ~3264/3642) gibt einen Link `/hochladen/<token>` aus (30 Minuten, 10 Fotos, an eine ID gebunden; `konten.hochladelink_anlegen`). Der Rückmeldedienst (`engine/rueckmeldungen.py`) bedient `GET/POST /hochladen/<token>` (Zeilen ~1282, ~1699) und `POST /<reise>/bilder?zu=<ID>` (angemeldet, ab mitwirkend, ~1643); beides geht roh an den Schreibweg `bild_hochladen` (Metadaten entfernen, HEIC→JPEG, Ablage).
- **Reiseseite** (`engine/vorlage.html`): „Fotos hinzufügen“ an Dingen (`bild-hinzu`, `hochladenBlatt`, ~1604–1674), Hinweis zu Menschen auf Fotos, sendet sofort; **keine Warteschlange ohne Netz**.
- **Service Worker** (`engine/sw.vorlage.js`, 206 Zeilen): Vorab-Speicher, Entfernen gelöschter Fotos; keine Background-Sync-/Warteschlangenlogik.
- `engine/bilder.py`: Datenmodell der Bilder (BI-…, `an`, Herkunft, eigen/urheber).

## Bestehende Specs

`docs/specs/oberflaeche/bilder-455-stufe1.md`, `bilder-455-p2.md`, `bilder-455-p3.md`, `bilder-582-eigene-fotos.md`, `bilder-lizenzhinweis-613.md`, `bild-laufender-abruf-702.md`.

## Muster und Regeln

- Texte nur in `engine/texte_<sprache>.py` (ADR-0006); Werkzeugnamen englisch mit deutschem Alias (`schnittstelle.py`).
- Atomic Design (ADR-0002), neue Bausteine auf die Bausteinseite und `docs/design.md`.
- „Erst zeigen, dann bauen“ (#436): sichtbare Oberfläche zuerst als Artefakt-Entwurf.
- Nutzer-Doku `/info/funktionen/` (Bilder-Unterseite) im selben PR nachziehen.
- Abnahmen über den Konnektor nur mit dem Testzugang `frieda-test` (#648).

## Abhängigkeiten / Betroffene

- Weg C: Konnektor (beide Endpunkte), ein neuer Upload-Weg im Rückmeldedienst oder Wiederverwendung von `/hochladen/<token>` (Token aus dem Werkzeug an die App), nginx/CSP der Instanz (Upload aus einem Sandbox-iframe von claude.ai), `betrieb/deploy.sh` falls neues Modul.
- Weg D: Vorlage (Warteschlange, Anzeige „wartet auf Netz“), Service Worker oder IndexedDB im Seitenskript, Rückmeldedienst unverändert (gleiche Route).

## Risiken

- **Weg C hängt an Claude:** Ob claude.ai, die Desktop- und die mobilen Apps MCP-Apps-Oberflächen zeigen und darin eine Dateiauswahl sowie Netzanfragen an fremde Server erlauben, ist offen und nur im echten Client prüfbar (Versuch über `frieda-test`). Fällt der Versuch negativ aus, entfällt Weg C bis auf Weiteres.
- **Umfang:** Beide Wege zusammen überschreiten deutlich die Grenze je Änderung (4–5 Dateien, ±250 Zeilen); sie sind fachlich unabhängig. Teilung naheliegend: C (Versuch, dann ggf. Bau) und D getrennt.
- **Weg D braucht Produktklärung:** „Reisetagebuch“ kann mehr meinen als eine Warteschlange (z. B. Fotos automatisch dem heutigen Tag zuordnen, Text zum Tag). Offline-Hochladen mit Anmeldung: Sitzung kann ablaufen, während das Foto wartet.
- Datenschutz wie Weg B: Metadaten entfernen, Hinweis zu Menschen auf Fotos.

## Analysis

**Type:** Feature (zwei fachlich unabhängige Teile).

### Recherche MCP Apps (2.12.2026, Claude-Doku und MCP-Spezifikation)

- Claude zeigt MCP Apps auf claude.ai, Desktop und mobil (native WebView: WKWebView auf iOS, WebView auf Android). Android: kein Zugriff auf Kamera, Mikrofon, Standort; iOS: Kamera nur mit `_meta.ui.permissions` und Zustimmung.
- Netz: alle fremden Ursprünge gesperrt, außer in `_meta.ui.csp.connectDomains` (Claude übernimmt die Einträge). App kann Werkzeuge über den Host aufrufen (`app.callServerTool`); Werkzeuge nur für die App mit `_meta.ui.visibility: ["app"]`.
- Deklaration: Ressource `ui://…`, `mimeType: text/html;profile=mcp-app`, am Werkzeug `_meta.ui.resourceUri`.
- **Nicht belegt:** ob `<input type="file">` (Galerie-Auswahl) in der Sandbox der Claude-Apps funktioniert, besonders mobil; Grenzen für Werkzeug-Argumente (Base64-Foto über `callServerTool`). Nur durch einen Versuch im echten Client klärbar.
- Quellen: https://claude.com/docs/connectors/building/mcp-apps/design-guidelines, https://claude.com/docs/connectors/building/mcp-apps/quickstart.md, https://claude.com/docs/connectors/building/mcp-apps/embedded-sites.md, https://modelcontextprotocol.io/extensions/apps/overview.md

### Affected Files (Weg C, falls gebaut)

- `engine/konnektor.py` MODIFY: `resources/list`, `resources/read` (ui://-Ressource), `_meta.ui.resourceUri` an `bild_hochladelink` (oder neuem Werkzeug), Capability; beide Endpunkte.
- `engine/vorlage_hochladen_app.html` o. ä. CREATE: kleine Upload-Fläche (Dateiauswahl, Hinweis zu Menschen auf Fotos, Fortschritt), lädt per `fetch` an `/hochladen/<token>` (vorhandener Weg aus #582, connectDomains = eigene Instanz) – kein neuer Schreibweg.
- `engine/texte_*.py` MODIFY, Tests CREATE, Doku-Unterseite Bilder MODIFY.

### Affected Files (Weg D)

- `engine/vorlage.html` MODIFY: Warteschlange (IndexedDB), Anzeige „wartet auf Netz“, erneutes Senden bei `online`; evtl. `engine/sw.vorlage.js`. Rückmeldedienst unverändert.

### Scope / Risk

- Zusammen > 5 Dateien und > 250 Zeilen → Teilung. C: Unsicherheit hoch (Client-Verhalten), Risiko mittel (Konnektor-Schnittstelle). D: Unsicherheit mittel, Risiko mittel (Vorlage, Sitzung kann während des Wartens ablaufen).

### Technical Approach (Empfehlung)

1. **Zuerst Versuch zu C** (wie im Konzept #455 vorgesehen): kleinste MCP-App am Werkzeug `bild_hochladelink`, die den vorhandenen Hochlade-Link nutzt; nur über den Testzugang `frieda-test` in claude.ai, Desktop, iPhone und Android prüfen (Galerie-Auswahl, Hochladen, Anzeige). Ergebnis ins Issue. Fällt er positiv aus: Bau mit Spec; sonst bleibt Weg B (Link) und C ruht.
2. **D als eigenes Issue**, nach Klärung, was „Reisetagebuch“ umfassen soll.

### Open Questions (Product Owner)

- Teilung C/D und Reihenfolge freigeben.
- Umfang von D: nur „Fotos ohne Netz merken und später hochladen“ oder mehr (Fotos automatisch dem heutigen Tag zuordnen, Text zum Tag)?

### Entscheidungen des Product Owners (2.12.2026)

- **Weg D entfällt:** nicht bauen, „ein anderes Produkt, ein anderer Fokus“. Kein eigenes Issue.
- **Weg C nur, wenn technisch möglich.** Hinweis des PO: In Claude erstellte App-Symbole lassen sich schon hochladen (`icon_set`).
  Einordnung: `icon_set` geht, weil Claude das Symbol selbst als Text (SVG/kleines PNG in Base64) erzeugt und als Werkzeug-Argument schickt. Ein Handyfoto (1–5 MB) müsste das Modell Zeichen für Zeichen als Base64 ausgeben (Millionen Zeichen); Claude hat die Bytes eines Fotos aus dem Chat nicht als Text. Dieser Weg trägt für Fotos nicht; für C bleibt nur die Hochlade-Fläche (MCP App), deren Dateiauswahl im Versuch zu prüfen ist.
- Damit schrumpft #583 auf: Versuch zu C, bei Erfolg Bau.

### Nachrecherche Machbarkeit C (2.12.2026)

- Kein Beleg, dass `<input type="file">` in der Sandbox der Claude-Apps geht; ein Vorschlag für eine vom Host vermittelte Dateiauswahl (`mcp.selectFile()`, SEP-2356) ist ausdrücklich zurückgestellt, mit dem Hinweis, dass Sandboxen Dateiauswahl blockieren können (https://github.com/panyam/mcpkit/issues/370).
- Gemeldete Probleme mit Claude als Host: Oberfläche wird bei eigenen Remote-Konnektoren teils gar nicht gezeigt (https://github.com/anthropics/claude-ai-mcp/issues/471, /165, /729); claude.ai beachtete `_meta.ui.csp` (auch `connectDomains`) zeitweise nicht (https://github.com/anthropics/claude-ai-mcp/issues/40). Die aktuelle Claude-Doku sagt dagegen, `connectDomains` werde übernommen.
- Folge für den Versuch: zwei Sendewege prüfen. (a) `fetch` an `/hochladen/<token>` (braucht `connectDomains`), (b) Ausweichweg ohne fremden Ursprung: Werkzeug nur für die App (`_meta.ui.visibility: ["app"]`) nimmt das Foto als Base64 über `app.callServerTool` an (geht nicht durch das Modell; Größengrenze unbekannt).
- Abnahme: Der Versuch braucht einen echten Claude-Client mit dem Konnektor des Testzugangs; das Konto des Product Owners darf dafür nicht genutzt werden (#648). Ob claude.ai im Browser mit dem Testzugang erreichbar ist, ist in der Spec zu klären; die mobile Prüfung braucht ein Handy.
