// Zeitgrenzen des Service Workers (#776, AC-4), aufgerufen von test_zeitgrenze_776.py. Zwei Arten:
//   node sw_zeitgrenze.mjs uhr <sw.js>
//     sw.js läuft in node:vm mit nachgestelltem Cache, Netz und einer Uhr, die nur vor() weiterstellt: So lassen sich
//     10 min prüfen, ohne zu warten (die vorgestellte Uhr von Playwright gilt nicht im Worker).
//   node sw_zeitgrenze.mjs browser <basis> <playwright-modul>
//     Echter Worker, echte 10 s: ein nicht gespeicherter Seitenaufruf hängt (Pfad mit „haengt“ antwortet nie).
// Ausgabe: eine JSON-Zeile mit Beobachtungen; bewertet wird in Python.
import fs from "node:fs";
import vm from "node:vm";

const [, , art, ziel, modul] = process.argv;
const aus = {};

if (art === "uhr") {
  const SW = fs.readFileSync(ziel, "utf-8"), BASIS = "https://beispiel.invalid/test-abc/";

  // Eine Welt mit eigenem Speicher und eigener Uhr. netz(url) -> "ok" | "nie" | "kopf" | Response | Promise<Response>
  function welt(netz, aktiv = false) {
    let jetzt = 0, nr = 0;
    const zeitgeber = new Map(), speicher = new Map(), hoerer = {}, abrufe = [];
    const schluessel = (r, ohne) => { const u = new URL(typeof r === "string" ? r : r.url, BASIS); return ohne ? u.origin + u.pathname : u.href; };
    class Cache {
      constructor() { this.m = new Map(); }
      async put(r, a) { const inhalt = await a.arrayBuffer(); this.m.set(schluessel(r), [inhalt, a.status, [...a.headers]]); }
      async match(r, o = {}) {
        for (const [k, [i, status, headers]] of this.m) if (schluessel(k, o.ignoreSearch) === schluessel(r, o.ignoreSearch)) return new Response(i, {status, headers});
      }
      async keys() { return [...this.m.keys()].map(url => ({url})); }
      async delete(r) { return this.m.delete(schluessel(r)); }
    }
    const caches = {open: async n => { if (!speicher.has(n)) speicher.set(n, new Cache()); return speicher.get(n); },
      keys: async () => [...speicher.keys()], delete: async n => speicher.delete(n)};
    const fetch = (r, o = {}) => {
      const url = schluessel(r), signal = o.signal || (typeof r === "object" && r.signal) || null, e = {url, bei: jetzt, abgebrochen: null};
      abrufe.push(e);
      const abbruch = f => signal && (signal.aborted ? f() : signal.addEventListener("abort", f, {once: true}));
      abbruch(() => { e.abgebrochen = jetzt - e.bei; });
      const wie = netz(url);
      if (wie instanceof Response || wie instanceof Promise) return Promise.resolve(wie);
      if (wie === "nie") return new Promise((_, nein) => abbruch(() => nein(new DOMException("abgebrochen", "AbortError"))));
      const typ = {status: 200, headers: {"Content-Type": "text/plain"}};
      const a = wie === "kopf" ? new Response(new ReadableStream({start(c) { abbruch(() => c.error(new DOMException("abgebrochen", "AbortError"))); }}), typ) : new Response("aus dem Netz", typ);
      Object.defineProperty(a, "type", {value: "basic"});
      return Promise.resolve(a);
    };
    const self = {location: new URL(BASIS + "sw.js"), addEventListener: (n, f) => { hoerer[n] = f; }, skipWaiting() {},
      clients: {claim: async () => {}}, registration: {active: aktiv ? {} : null}};
    vm.runInNewContext(SW, {self, caches, fetch, URL, Response, Request, Headers, Blob, Promise, AbortController, AbortSignal, DOMException, Date, console,
      setTimeout: (f, ms, ...a) => { zeitgeber.set(++nr, [jetzt + (ms || 0), () => f(...a)]); return nr; },
      clearTimeout: n => zeitgeber.delete(n)});
    const ruhe = async () => { for (let i = 0; i < 60; i++) await new Promise(r => setImmediate(r)); };
    return {abrufe, caches, ruhe,
      async vor(ms) {   // fällige Zeitgeber der Reihe nach, dazwischen alles auslaufen lassen
        const ende = jetzt + ms;
        await ruhe();
        for (;;) {
          const n = [...zeitgeber].filter(([, [t]]) => t <= ende).sort((a, b) => a[1][0] - b[1][0])[0];
          if (!n) break;
          jetzt = n[1][0]; zeitgeber.delete(n[0]); n[1][1](); await ruhe();
        }
        jetzt = ende;
      },
      ereignis(name, extra = {}) {   // -> {stand: "offen" | "fertig" | "gescheitert", wert}
        const o = {stand: "offen", wert: null}, folge = v => { v.then(w => { o.stand = "fertig"; o.wert = w; }, () => { o.stand = "gescheitert"; }); };
        hoerer[name]({waitUntil: v => { if (name === "install") folge(v); else v.catch(() => {}); }, respondWith: folge, ...extra});
        return o;
      },
      anfrage: (pfad, {seite = false, bereich = null} = {}) => ({url: BASIS + pfad, method: "GET", mode: seite ? "navigate" : "cors",
        headers: new Headers(bereich ? {range: bereich} : {})})};
  }

  const lesen = a => a.wert && Promise.race([a.wert.text().catch(() => "abgeschnitten"), new Promise(r => setTimeout(() => r("unvollständig"), 500))]);

  // Installation: eine Datei hängt (ganz oder nach dem Kopf), alle anderen kommen
  for (const wie of ["nie", "kopf"]) {
    const w = welt(url => url.includes("karte.png") ? wie : "ok"), i = w.ereignis("install");
    const o = aus["vorab_" + wie] = {};
    await w.vor(9.5 * 60e3);
    o.nach9_5 = i.stand;
    await w.vor(31e3);
    o.nach10 = i.stand;   // Erstinstallation: lieber teilweise als gar nicht
    o.grenze = (w.abrufe.find(e => e.url.includes("karte.png")) || {}).abgebrochen;
  }
  { // Eine neue Version mit einer hängenden Datei wird nach der Grenze verworfen, die alte bleibt
    const w = welt(url => url.includes("karte.png") ? "nie" : "ok", true), i = w.ereignis("install");
    await w.vor(10 * 60e3 + 1000);
    aus.vorab_update = i.stand;
  }
  // Große statische Datei und Bereichsanfrage der Karte, beide nicht gespeichert: 120 s
  for (const [name, pfad, o] of [["datei", "medien/gross.webp", {}], ["bereich", "grundkarte.pmtiles", {bereich: "bytes=0-99"}]]) {
    const w = welt(() => "nie"), a = w.ereignis("fetch", {request: w.anfrage(pfad, o)});
    await w.vor(110e3);
    aus[name] = {nach110: a.stand};
    await w.vor(11e3);
    aus[name].nach121 = a.stand;
  }
  { // Seitenaufruf hängt: nach 10 s der gespeicherte Stand
    const w = welt(url => url.includes("haengt") ? "nie" : "ok");
    w.ereignis("install"); await w.ruhe();
    const a = w.ereignis("fetch", {request: w.anfrage("haengt", {seite: true})});
    await w.vor(9000);
    aus.seite = {nach9: a.stand};
    await w.vor(1500);
    aus.seite.nach10 = a.stand;
    aus.seite.inhalt = a.wert ? await a.wert.text() : null;
  }
  { // Seitenaufruf: der Kopf kommt, der Inhalt nicht vollständig; nach 10 s der gespeicherte Stand
    const w = welt(url => url.includes("haengt") ? "kopf" : "ok");
    w.ereignis("install"); await w.ruhe();
    const a = w.ereignis("fetch", {request: w.anfrage("haengt", {seite: true})});
    await w.vor(9000);
    aus.seite_kopf = {nach9: a.stand};
    await w.vor(1500);
    aus.seite_kopf.nach10 = a.stand;
    aus.seite_kopf.inhalt = await lesen(a);
  }
  // Seitenaufruf ohne gespeicherten Stand: weiter auf das Netz warten, nichts abschneiden (Kopf spät oder Inhalt spät)
  for (const spaet of ["kopf", "inhalt"]) {
    let kopf, rest;
    const antwort = new Response(new ReadableStream({start(c) { c.enqueue(new TextEncoder().encode("Anfang, ")); rest = () => { c.enqueue(new TextEncoder().encode("Ende")); c.close(); }; }}));
    const w = welt(() => spaet === "kopf" ? new Promise(ja => { kopf = () => ja(antwort); }) : antwort);
    const a = w.ereignis("fetch", {request: w.anfrage("etwas", {seite: true})});
    await w.vor(60e3);
    const o = aus["seite_ohne_stand_" + spaet] = {abgebrochen: w.abrufe[0].abgebrochen, stand: a.stand};
    if (kopf) kopf();
    rest(); await w.vor(1000);
    o.inhalt = await lesen(a);
  }
  { // Seitenaufruf mit gespeichertem Stand, das Netz antwortet: die Antwort des Netzes, unverändert
    const w = welt(url => url.includes("andere") ? new Response("die andere Seite", {status: 404, headers: {"X-Marke": "da"}}) : "ok");
    w.ereignis("install"); await w.ruhe();
    const a = w.ereignis("fetch", {request: w.anfrage("andere", {seite: true})});
    await w.vor(1000);
    aus.seite_netz = {status: a.wert && a.wert.status, marke: a.wert && a.wert.headers.get("X-Marke"), inhalt: a.wert && await a.wert.text()};
  }
  // Was sich nicht ändern darf: Antworten ohne Inhalt und Teilantworten gehen unverändert durch
  aus.durch = {};
  for (const status of [204, 304, 206]) {
    const w = welt(() => new Response(status === 206 ? "stück" : null, {status, headers: {"X-Marke": "da"}}));
    const a = w.ereignis("fetch", {request: w.anfrage(status === 206 ? "grundkarte.pmtiles" : "etwas", status === 206 ? {bereich: "bytes=0-4"} : {})});
    await w.vor(1000);
    aus.durch[status] = {stand: a.stand, status: a.wert && a.wert.status, marke: a.wert && a.wert.headers.get("X-Marke"), inhalt: a.wert && await a.wert.text()};
  }
} else {
  const pw = await import(modul);
  const b = await pw[process.env.RH_BROWSER || "chromium"].launch();
  const p = await (await b.newContext()).newPage();
  await p.goto(ziel);
  await p.waitForFunction(() => navigator.serviceWorker.controller !== null, null, {timeout: 20000});
  const start = Date.now();
  try {
    await p.goto(ziel + "haengt", {timeout: 16000, waitUntil: "domcontentloaded"});
    await p.waitForSelector("#titel:not(:empty)", {timeout: 5000});
    aus.titel = await p.textContent("#titel");
  } catch (e) { aus.abbruch = String(e).slice(0, 200); }
  aus.sekunden = (Date.now() - start) / 1000;
  await b.close();
}
console.log(JSON.stringify(aus));
process.exit(0);
