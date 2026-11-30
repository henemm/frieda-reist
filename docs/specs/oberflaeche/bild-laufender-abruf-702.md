---
entity_id: bild-laufender-abruf-702
type: bugfix
created: 2026-11-28
updated: 2026-11-28
status: draft
workflow: fix-702-bild-zurueck
---

# Entferntes Bild gelangt durch einen laufenden Abruf nicht zurück in den alten Speicher (#702)

Grundlage: `docs/context/fix-702-bild-zurueck.md` (Ursache, Gegenprüfung, Analyse). Vorgänger: `docs/specs/oberflaeche/bilder-582-eigene-fotos.md`, AC-15.

## Approval

- [ ] Approved

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Es ändert sich nur das Speichern im Service Worker einer Reise-Seite. Dazu kommen keine Grundform, kein Baustein, keine Reisedaten, keine Schnittstelle und kein sichtbarer Text. Der Kern (ADR-0001) bleibt unberührt.

## Purpose

Ein endgültig entferntes Foto darf auf dem Gerät nicht bleiben (#582, AC-15). Heute nimmt die Installation eines neuen Stands das Foto aus allen Speichern der Reise. Lädt der noch laufende alte Stand dieses Foto in dem Moment gerade herunter (großes Foto, schwaches Netz), legt er es nach dem Download wieder in seinen Speicher. Dort bleibt es, bis jemand „Aktualisieren“ tippt. Künftig gilt: Auch ein Abruf, der vor dem Entfernen begonnen hat, hinterlässt das Foto nicht im Speicher. Noch gültige Fotos speichert der alte Stand weiter für unterwegs, auch während ein neuer Stand wartet.

## Ursache (im Code belegt)

`ausSpeicher` (`engine/sw.vorlage.js:140-155`) legt nach einem Speicher-Fehltreffer jede gelungene Antwort per `cache.put` ungeprüft in `SPEICHER` des eigenen Stands (Z. 146, nicht abgewartet). `bilderVergessen` (Z. 69-80) läuft nur einmal, beim `install` des neuen Stands (Z. 46). Kommt die Antwort eines vorher begonnenen Abrufs erst danach an, entsteht der Eintrag neu. `activate` (Z. 96-104) räumt ihn erst bei der Übernahme ab. Weitere Wege gibt es nicht: Die Installation übernimmt aus alten Speichern nur `DATEIEN` des neuen Stands, `bereich()` speichert nichts, und neue Abrufe nach dem Entfernen bekommen 404.

## Source

- **File:** `engine/sw.vorlage.js`, `engine/tests/seiten_bilder_eigen.mjs`, `engine/tests/test_bilder_eigen.py`
- **Identifier:** `install`-Hörer, `ausSpeicher`, neue Funktion `merken`, `umziehen`, Konstante `BILDERLISTE` (Worker); Art `sw-laufend` (Skript); `_Server` mit `zurueckhalten`, `test_browser_service_worker_laufender_abruf` (Python)

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| Cache Storage (Browser) | Plattform | gemeinsamer, geordneter Speicher aller Worker des Ursprungs; trägt die Bilderliste |
| `bilderVergessen`, `BILDER_JETZT` | Worker | unverändert; die Liste besteht aus denselben Pfaden |
| `engine/bauen.py` | Generator | unverändert; füllt die Platzhalter der Vorlage wie bisher |
| `test_wackel_654.py` | Tests | nutzt `_Server` und `_sw_ablauf`; muss unverändert grün bleiben |
| Playwright (Chromium, WebKit) | extern | Browsertests lokal und in der CI |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `engine/sw.vorlage.js` | MODIFY | Bilderliste beim `install` schreiben, `merken` statt ungeprüftem `put`, `umziehen` löscht die Liste, Kopfkommentar |
| `engine/tests/seiten_bilder_eigen.mjs` | MODIFY | neue Art `sw-laufend` |
| `engine/tests/test_bilder_eigen.py` | MODIFY | `_Server(zurueckhalten=…)` mit Freigabe-Adresse, neuer Browsertest (chromium, webkit) |
| `docs/specs/oberflaeche/bilder-582-eigene-fotos.md` | MODIFY | Changelog-Eintrag zu AC-15 mit Verweis hierher |

Dazu Unterlagen unter `docs/` (Kontext, diese Spec, Briefing). Unverändert bleiben die übrige Engine, die Texte, `docs/funktionen/`, die Info-Seiten, `betrieb/` und das Datenformat (kein `nachziehen` nötig).

### Estimated Changes

- Files: 4 (dazu Unterlagen)
- LoC: etwa +120/-5 (Worker rund +20, Rest Tests). Grenze ±250.

### Out of Scope

- Prüfung über `registration.installing/waiting` (verworfen: Der Zustand im alten Worker wird asynchron nachgezogen, das hinterlässt ein Restfenster. Außerdem würden auch gültige Bilder verworfen, solange ein neuer Stand wartet).
- Nachrichten zwischen altem und neuem Worker.
- Geräte, deren aktiver Worker noch einen älteren Stand der Software hat: Dort wirkt der Schutz erst, wenn der Stand mit diesem Fix aktiv ist. Bis dahin räumt wie bisher `activate` spätestens bei „Aktualisieren“ ab.

## Implementation Details

```js
const BILDERLISTE = "rh-bilder:" + scope;   // bewusst nicht unter PREFIX: kein Speicher eines Stands

// install, vor bilderVergessen(alt):
await (await caches.open(BILDERLISTE)).put(scope + "bilder.json",
  new Response(JSON.stringify(BILDER_JETZT.map(f => scope + f)), {headers: {"Content-Type": "application/json"}}));

// fetch-Hörer: event.respondWith(... ausSpeicher(req, event))
// ausSpeicher: if (r.ok && r.status !== 206 && r.type === "basic") event.waitUntil(merken(cache, req, r.clone()));

/* #702: Das put abwarten; ein Bild danach wieder entfernen, wenn der zuletzt installierte Stand es nicht mehr kennt. */
async function merken(cache, req, antwort) {
  await cache.put(req, antwort);
  const pfad = new URL(req.url).pathname;
  if (!pfad.startsWith(scope + "medien/bilder/")) return;
  const liste = await (await caches.open(BILDERLISTE)).match(scope + "bilder.json");
  if (liste && !(await liste.json()).includes(pfad)) await cache.delete(req);
}

// umziehen: zusätzlich await caches.delete(BILDERLISTE);
```

**Warum ohne Lücke:** Der alte Worker liest die Liste erst nach dem abgeschlossenen `put`. Liest er sie vor dem Schreiben der neuen Liste, ist sein Eintrag schon da, und `bilderVergessen` sieht ihn, denn es läuft erst nach dem Schreiben. Liest er sie danach, fehlt der Pfad, und er löscht selbst. Cache Storage ist für alle Worker eines Ursprungs derselbe Speicher.

**Fehler beim Merken** (z. B. Speicher voll): `merken` wirft wie bisher das nicht abgewartete `put` ins Leere. Die Antwort an die Seite ist davon unabhängig, weil sie vorher zurückgegeben wird.

## Acceptance Criteria

- **AC-1:** Given ein großes Bild, das noch nicht im Speicher liegt, und die Seite ruft es ab, während der Server die Antwort zurückhält / When inzwischen ein neuer Stand ohne dieses Bild veröffentlicht und installiert ist (wartet, alter Worker noch aktiv) und danach die Antwort ankommt / Then liegt das Bild in keinem Speicher der Reise, und der Abruf selbst ist gelungen (200). In Chromium und WebKit.
- **AC-2:** Given ein neuer Stand wartet / When der alte Stand ein Bild abruft, das auch der neue Stand noch kennt / Then legt er es weiter in seinen Speicher (offline verfügbar).
- **AC-3:** Given der bisherige Nachweis zu #582 AC-15 und die Nachweise aus #654 / When sie laufen / Then sind sie unverändert grün.
- **AC-4:** Given der Worker zieht um (`UMZUG`) / When `umziehen` läuft / Then ist auch der Speicher der Bilderliste gelöscht.

## Test Plan

- Neuer Browsertest `test_browser_service_worker_laufender_abruf[chromium|webkit]` (AC-1, AC-2): Der Testserver liest das zurückgehaltene Bild beim Eingang der Anfrage und antwortet erst, wenn das Skript die Freigabe-Adresse aufruft. Das Skript entfernt beide Bilder (eins bleibt im neuen Stand, eins nicht) aus den Speichern, startet ihre Abrufe aus der Seite, legt den neuen Stand hin, stößt `update()` an, bis ein Worker wartet, gibt frei, wartet die Abrufe ab und zählt nach einer kurzen Wartezeit. Erwartet: entferntes Bild 0 Einträge, gültiges Bild ≥ 1 Eintrag, beide Abrufe 200, alter Worker noch aktiv, neuer wartet. Vor dem Fix rot (entferntes Bild ≥ 1).
- Statischer Test (AC-4): Die erzeugte `sw.js` löscht in `umziehen` den Speicher der Bilderliste.
- Bestehende Tests: `test_bilder_eigen.py`, `test_wackel_654.py`, `test_pwa.py` grün (AC-3).

## Definition of Done

- [ ] Neuer Browsertest vor dem Fix rot (entferntes Bild liegt wieder im Speicher), danach grün, in Chromium und WebKit
- [ ] Statischer Test zu `umziehen` grün
- [ ] `engine/.venv/bin/python -m pytest -q -n auto engine/tests` grün ohne echte Reisen
- [ ] CI-Pflichtprüfungen grün, auf `main` ausgeliefert
- [ ] Changelog der #582-Spec ergänzt, Issue #702 mit Ergebnis kommentiert und geschlossen

## Changelog

- 2026-11-28: Erstfassung (#702).
