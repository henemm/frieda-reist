/* Service Worker einer Reise-Seite (Issue #6). Erzeugt von engine/bauen.py aus engine/sw.vorlage.js.
 *
 * Bewährtes Muster für Service Worker, mit diesen Lehren:
 *  - Liegt unter /<reise>-<token>/sw.js, Scope ist genau dieser Pfad.
 *  - Seite, Daten und die Bilder aus DATEIEN werden bei der Installation vorab gespeichert, damit das
 *    Handbuch unterwegs ohne Netz vollständig ist (Karten, Höhenprofile). Von den Bildern der Reise (#455, V20) stehen
 *    dort die kleinen Fassungen aller und die großen von Titel-, Kopf- und Textbildern; die übrigen großen Fassungen
 *    speichert der Worker erst beim Ansehen (ausSpeicher), nach einer neuen Version beim nächsten Ansehen erneut.
 *  - /api/ (Rückmeldungen, api/stand mit dem Reise-Stand auf dem Server, Epic #223) geht nie über den Speicher; ohne Netz
 *    sammelt die Seite selbst. So sieht die Seite einen neuen Reise-Stand, auch wenn der Worker noch den alten hält.
 *  - Eine neue Version wartet, bis man auf der Seite „Aktualisieren“ tippt. Sofortiges Übernehmen
 *    tauscht die Daten unter einer laufenden Seite aus.
 *  - Ein Update, das nicht vollständig geladen wurde (Funkloch), wird verworfen; die alte,
 *    vollständige Version bleibt.
 *  - Mehrere Reisen teilen sich eine Domain; jede räumt nur ihre eigenen Speicher auf.
 *  - Die Offline-Grundkarte (grundkarte.pmtiles, einige 10 MB) wird ganz gespeichert; Bereichsanfragen
 *    der Karte beantwortet der Worker aus dieser Kopie (bereich()).
 *  - Ein entferntes Bild (#582) nimmt schon die Installation des nächsten Stands aus allen Speichern der Reise (bilderVergessen).
 *    Damit ein Abruf, der davor begonnen hat, es nicht zurücklegt (#702), hinterlegt die Installation die Bilder ihres Stands in
 *    BILDERLISTE; der laufende Worker nimmt ein Bild, das diese Liste nicht kennt, nach dem Speichern wieder heraus (merken).
 *  - Push-Nachrichten (Issue #21, engine/push.py): Jede Nachricht wird angezeigt (iOS entzieht einem Worker, der eine
 *    Nachricht empfängt und nichts zeigt, die Erlaubnis). Tippen öffnet die Stelle in einem offenen Fenster der Seite
 *    oder in einem neuen; eine Nachricht zu einem neuen Release öffnet die Seite mit ?aktualisieren=1 (vorlage.html).
 */
const VERSION = "__VERSION__";
const RELEASE = __RELEASE__;  // Release der Software dieses Stands ({nummer, kennung} oder {}), für „Neuer Stand bereit“
const NEUERUNGEN = __NEUERUNGEN__;  // Neuerungen dieses Stands (#769); der wartende Worker nennt sie der laufenden Seite
const DATEIEN = __DATEIEN__;
const STAND = __STAND__;  // Datei -> Inhalts-Hash; gespeichert wird unter „Datei?v=Hash“
const BILDER_JETZT = __BILDER__;  // alle Bilddateien der Reise in diesem Stand (medien/bilder/…), auch die erst beim Ansehen geladenen
const ERSATZ = __ERSATZ__;  // Texte der Ersatzseite in der Sprache der Reise, schon für HTML maskiert (#777)
const UMZUG_NACH = __UMZUG__;  // null oder neue Adresse (Ursprung), wenn die Seiten umgezogen sind
const UMZUG = UMZUG_NACH && UMZUG_NACH !== self.location.origin ? UMZUG_NACH : null;  // auf der neuen Adresse selbst gilt der Umzug nicht

const scope = new URL("./", self.location).pathname;
const PREFIX = "rh:" + scope + ":";
const SPEICHER = PREFIX + VERSION;
const BILDERLISTE = "rh-bilder:" + scope;  // Bilder des zuletzt installierten Stands (#702); kein Speicher eines Stands

// Zeitgrenzen der Netzzugriffe (#776): Seitenaufruf, übrige Dateien, je Datei beim Vorab-Speichern (Karten, im Hintergrund)
const GRENZE_SEITE = 10e3, GRENZE_DATEI = 120e3, GRENZE_VORAB = 600e3;
// Abruf mit Grenze; weiter(antwort) läuft noch in derselben Frist (Vorab-Speichern liest den Inhalt darin)
async function abrufen(req, opts, grenze, weiter = r => r) {
  const c = new AbortController(), uhr = setTimeout(() => c.abort(), grenze);
  try { return await weiter(await fetch(req, {...opts, signal: c.signal})); } finally { clearTimeout(uhr); }
}

self.addEventListener("install", event => {
  if (UMZUG) { self.skipWaiting(); return; }  // nichts vorab speichern, sofort übernehmen
  event.waitUntil((async () => {
    const cache = await caches.open(SPEICHER);
    let fehlt = 0;
    // Einzeln statt cache.addAll: addAll bricht bei einer fehlenden Datei alles ab.
    // Höchstens 6 gleichzeitig, damit ein schwaches Netz nicht an 40 Bildern auf einmal hängt.
    // Unveränderte Dateien (gleicher Hash) aus den bisherigen Speichern dieser Reise übernehmen, nicht neu laden:
    // sonst lädt jede Aktualisierung des Texts auch alle Grundkarten (rund 100 MB) erneut (Issue #64).
    const alt = [];
    for (const name of await caches.keys()) if (name.startsWith(PREFIX) && name !== SPEICHER) alt.push(await caches.open(name));
    // Erst die Liste, dann aufräumen: Ein laufender Abruf des alten Workers sieht so entweder die Liste oder
    // bilderVergessen seinen Eintrag (#702).
    await (await caches.open(BILDERLISTE)).put(scope + "bilder.json", new Response(
      JSON.stringify(BILDER_JETZT.map(f => scope + f)), {headers: {"Content-Type": "application/json"}}));
    await bilderVergessen(alt);
    const offen = DATEIEN.map(f => [scope + f, `${scope}${f}?v=${STAND[f]}`]);
    async function arbeiter() {
      while (offen.length) {
        const [url, schluessel] = offen.shift();
        try {
          let r = null;
          for (const c of alt) if ((r = await c.match(schluessel))) break;
          const ablegen = async a => { if (a.ok) await cache.put(schluessel, a); else fehlt++; };
          if (r) await ablegen(r); else await abrufen(url, {cache: "reload"}, GRENZE_VORAB, ablegen);
        } catch (e) { fehlt++; }
      }
    }
    await Promise.all(Array.from({length: 6}, arbeiter));
    // Erstinstallation: lieber teilweise als gar nicht (der Rest füllt sich beim Lesen).
    // Update: unvollständig heißt verwerfen, die laufende Version bleibt.
    if (fehlt && self.registration.active) {
      await caches.delete(SPEICHER);
      throw new Error(`${SPEICHER}: ${fehlt} Datei(en) nicht geladen, alte Version bleibt`);
    }
  })());
});

/* Entfernte Bilder (#582, AC-15): Ein endgültig entferntes eigenes Foto darf auf dem Gerät nicht bleiben. Schon bei der
   Installation eines neuen Stands (auch wenn er noch auf „Aktualisieren“ wartet) nimmt der Worker jedes Bild der Reise aus
   den bisherigen Speichern, das dieser Stand nicht mehr kennt; der laufende Stand lädt es dann vergeblich aus dem Netz. */
async function bilderVergessen(speicher) {
  const jetzt = new Set(BILDER_JETZT.map(f => scope + f));
  for (const c of speicher) {
    for (const r of await c.keys()) {
      const pfad = new URL(r.url).pathname;
      if (pfad.startsWith(scope + "medien/bilder/") && !jetzt.has(pfad)) await c.delete(r);
    }
  }
}

self.addEventListener("message", event => {
  if (event.data && event.data.typ === "version") event.ports[0] && event.ports[0].postMessage(VERSION);
  if (event.data && event.data.typ === "stand") event.ports[0] && event.ports[0].postMessage({version: VERSION, release: RELEASE, neuerungen: NEUERUNGEN});
  if (event.data && event.data.typ === "uebernehmen") self.skipWaiting();
});

/* Umzug: gespeicherte Seiten verwerfen und den Worker abmelden. Ein Worker darf Fenster nicht auf eine andere Domain
   schicken (Client.navigate nur im selben Ursprung); das übernimmt die frisch geladene Seite (bauen.py, Kopf von index.html).
   Dass die Fenster neu laden, löst der Wechsel des Workers aus (controllerchange in vorlage.html). */
async function umziehen() {
  for (const name of await caches.keys()) if (name.startsWith(PREFIX)) await caches.delete(name);
  await caches.delete(BILDERLISTE);
  await self.registration.unregister();
}

self.addEventListener("activate", event => {
  if (UMZUG) { event.waitUntil(umziehen()); return; }
  event.waitUntil((async () => {
    for (const name of await caches.keys()) {
      if (name.startsWith(PREFIX) && name !== SPEICHER) await caches.delete(name);
    }
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", event => {
  if (UMZUG) return;
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin || !url.pathname.startsWith(scope)) return;
  if (url.pathname.startsWith(scope + "api/") || url.pathname === scope + "sw.js") return;
  event.respondWith(req.headers.has("range") ? bereich(req) : ausSpeicher(req, event));
});

/* Bereichsanfragen (Offline-Grundkarte, PMTiles): die Karte liest nur die Stücke, die sie braucht.
   Gespeichert ist die ganze Datei; das gewünschte Stück wird daraus geschnitten (206). */
let GANZ = null;  // [url, Blob, Kopfzeilen] der zuletzt gelesenen Datei
async function bereich(req) {
  const url = new URL(req.url).pathname;
  if (!GANZ || GANZ[0] !== url) {
    const cache = await caches.open(SPEICHER);
    const r = await cache.match(url, {ignoreSearch: true});
    if (!r) return abrufen(req, {}, GRENZE_DATEI);  // noch nicht gespeichert: direkt vom Server (der kann Bereiche selbst)
    GANZ = [url, await r.blob(), r.headers];
  }
  const [, blob, kopf] = GANZ;
  const m = /^bytes=(\d*)-(\d*)$/.exec((req.headers.get("range") || "").trim());
  if (!m || (!m[1] && !m[2])) return new Response(blob, {status: 200, headers: {"Content-Type": kopf.get("Content-Type") || "application/octet-stream"}});
  let start = m[1] ? +m[1] : Math.max(0, blob.size - +m[2]);
  let ende = m[1] && m[2] ? Math.min(+m[2], blob.size - 1) : blob.size - 1;
  if (start >= blob.size || start > ende) return new Response(null, {status: 416, headers: {"Content-Range": `bytes */${blob.size}`}});
  const h = {"Content-Range": `bytes ${start}-${ende}/${blob.size}`, "Content-Length": String(ende - start + 1),
             "Content-Type": kopf.get("Content-Type") || "application/octet-stream", "Accept-Ranges": "bytes"};
  if (kopf.get("ETag")) h.ETag = kopf.get("ETag");
  return new Response(blob.slice(start, ende + 1), {status: 206, statusText: "Partial Content", headers: h});
}

/* Zuerst aus dem Speicher; was fehlt, aus dem Netz (und merken). Ohne Netz: Seite statt Fehler, ebenso wenn ihr Inhalt nach
   GRENZE_SEITE nicht vollständig da ist oder der Webserver mit einem Fehler ab 500 antwortet (#777). Gibt es keine gespeicherte
   Seite, wartet der Aufruf ohne Grenze auf das Netz (#776); scheitert er, erscheint die Ersatzseite. */
async function ausSpeicher(req, event) {
  const cache = await caches.open(SPEICHER);
  const treffer = await cache.match(req, {ignoreSearch: true});
  if (treffer) return treffer;
  let r;
  if (req.mode === "navigate") {
    const seite = await cache.match(scope + "index.html", {ignoreSearch: true}) || await cache.match(scope, {ignoreSearch: true});
    try {
      r = seite ? await abrufen(req, {}, GRENZE_SEITE, async a => { await a.clone().arrayBuffer(); return a; }) : await fetch(req);
    } catch (e) { return seite || ersatz("netz"); }
    if (r.status >= 500) return seite || ersatz("dienst");
  } else r = await abrufen(req, {}, GRENZE_DATEI);
  if (r.ok && r.status !== 206 && r.type === "basic") {
    // Scheitert das Merken, bekommt die Seite trotzdem die gelungene Antwort
    const merkt = merken(cache, req, r.clone()).catch(() => {});
    try { event.waitUntil(merkt); } catch (e) {}
  }
  return r;
}

/* Ersatzseite (#777), wenn nichts gespeichert ist: art „netz“ (keine Antwort) oder „dienst“ (Fehler ab 500). Ohne weitere Dateien,
   hell und dunkel; Farben wie die Tokens der Vorlage. Der Knopf versucht denselben Aufruf noch einmal. */
function ersatz(art) {
  const {titel, text} = ERSATZ[art];
  return new Response(`<!doctype html><html lang="${ERSATZ.lang}" dir="${ERSATZ.dir}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="light dark"><title>${titel}</title>
<style>:root{--bg:#f8f8f5;--fg:#1d2420;--acc:#1f7a57}@media (prefers-color-scheme:dark){:root{--bg:#151816;--fg:#eceee9;--acc:#5cbf86}}
body{margin:0;background:var(--bg);color:var(--fg);font:1.0625rem/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
main{max-width:30rem;margin:0 auto;padding:20vh 1.25rem 2rem;overflow-wrap:break-word}h1{font-size:1.75rem;line-height:1.1;margin:0 0 .75rem}
button{font:inherit;font-weight:600;min-height:44px;padding:0 1.25rem;border:0;border-radius:99px;background:var(--acc);color:var(--bg)}</style></head>
<body><main><h1>${titel}</h1><p>${text}</p><button type="button" onclick="location.reload()">${ERSATZ.nochmal}</button></main></body></html>`,
    {status: 503, headers: {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store"}});
}

/* Speichern nach einem Abruf aus dem Netz. Ein Bild, das der zuletzt installierte Stand nicht mehr kennt, kommt gleich wieder
   heraus: Der Abruf kann vor dessen Installation begonnen haben, die es schon aus allen Speichern genommen hat (#702). */
async function merken(cache, req, antwort) {
  await cache.put(req, antwort);
  const pfad = new URL(req.url).pathname;
  if (!pfad.startsWith(scope + "medien/bilder/")) return;
  const liste = await (await caches.open(BILDERLISTE)).match(scope + "bilder.json");
  if (liste && !(await liste.json()).includes(pfad)) await cache.delete(req);
}

/* Push-Nachricht: {titel, text, url, tag}. Gleicher tag (eine Reise) ersetzt die vorige Nachricht, renotify meldet sich
   trotzdem neu. Ohne lesbaren Inhalt zeigt der Worker den Namen der Seite (iOS verlangt eine sichtbare Nachricht). */
self.addEventListener("push", event => {
  let d = {};
  try { d = event.data ? event.data.json() : {}; } catch (e) { d = {text: event.data ? event.data.text() : ""}; }
  const tag = d.tag || "frieda";
  event.waitUntil(self.registration.showNotification(d.titel || "Frieda", {
    body: d.text || "", tag, renotify: true, icon: scope + "icon-192.png", badge: scope + "icon-192.png",
    data: {url: d.url || scope}}));
});

self.addEventListener("notificationclick", event => {
  event.notification.close();
  const ziel = new URL((event.notification.data && event.notification.data.url) || scope, self.location.origin);
  event.waitUntil((async () => {
    // Nur Fenster dieser Reise (matchAll liefert alle Fenster der Domain, auch anderer Reisen und „Mein Konto“)
    const fenster = (await self.clients.matchAll({type: "window", includeUncontrolled: true}))
      .filter(c => new URL(c.url).pathname.startsWith(scope));
    // Ein offenes Fenster übernimmt (kein zweites Fenster); navigate nur, wenn das Ziel in diesem Scope liegt
    const offen = ziel.pathname.startsWith(scope) && (fenster.find(c => new URL(c.url).pathname === ziel.pathname) || fenster[0]);
    if (offen) {
      try { const c = await offen.navigate(ziel.href); if (c) return c.focus(); } catch (e) {}
      try { return await offen.focus(); } catch (e) {}
    }
    return self.clients.openWindow(ziel.href);
  })());
});
