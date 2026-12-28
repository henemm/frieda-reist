// Frische Daten bei Rückkehr in die App (#775, PWA-05), aufgerufen von test_frische_daten_775.py.
// Aufruf: node seiten_frische_daten.mjs <playwright-modul> <ordner mit beispiel/> <ablauf>
// Ein kleiner Dienst liefert die Seite aus und stellt api/… nach; `daten` ist der Stand des Dienstes und ändert sich zwischen
// den Schritten. Die Uhr der Seite ist vorgestellt (Playwright clock). Ausgabe: eine JSON-Zeile mit Beobachtungen.
import fs from "node:fs";
import http from "node:http";
import path from "node:path";

const [, , modul, web, nur] = process.argv;
const pw = await import(modul);
const b = await pw[process.env.RH_BROWSER || "chromium"].launch();
const leise = ms => new Promise(r => setTimeout(r, ms));
const TYP = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
  ".json": "application/json", ".png": "image/png", ".webp": "image/webp", ".svg": "image/svg+xml", ".woff2": "font/woff2"};

const rm = (n, text) => ({id: "R-20261201-10000" + n + "-1000", name: "Karl", art: "Kommentar", ziel: "allgemein", text, erstellt: "2026-12-01T10:00:00+00:00", status: "neu", kommentar: ""});
const ag = (n, titel) => ({id: "AG-0" + n, titel, bezug: [], zustaendig: "Karl", prioritaet: "normal", ab: "", frist: "", notiz: "", status: "offen"});
const daten = {rueckmeldungen: [], aufgaben: [], packstand: {}};
let netz = "ok", verzoegert = 0, anfragen = [];
const dienst = http.createServer((q, a) => {
  a.setHeader("Connection", "close");
  const pfad = decodeURIComponent(q.url.split("?")[0]), api = /\/api\/(.*)$/.exec(pfad), stuecke = [];
  q.on("data", s => stuecke.push(s));
  q.on("end", () => {
    const ort = api ? api[1] : null;
    if (ort !== null) anfragen.push({methode: q.method, ort});
    if (ort !== null && netz === "weg") return q.socket.destroy();
    const json = (code, o) => { a.writeHead(code, {"Content-Type": "application/json"}); a.end(JSON.stringify(o)); };
    if (!api) {
      const f = path.join(web, pfad.endsWith("/") ? pfad + "index.html" : pfad);
      if (!fs.existsSync(f) || !fs.statSync(f).isFile()) { a.writeHead(404); return a.end(); }
      a.writeHead(200, {"Content-Type": TYP[path.extname(f)] || "application/octet-stream"});
      return a.end(fs.readFileSync(f));
    }
    if (ort === "gesund") return json(200, {gesund: true});
    if (q.method === "GET") {
      if (ort === "ich") return json(200, {basis: "", meldungen: [], konto: {name: "Karl", email: "karl@beispiel.invalid", sprache: "de"},
        person: {name: "Karl", schluessel: "karl", rolle: "organisator"}});
      if (ort === "brett") return json(200, {wuensche: []});
      if (ort === "belege/") return json(200, []);
      if (ort === "rueckmeldungen" || ort === "aufgaben" || ort === "packstand") {
        const stand = JSON.parse(JSON.stringify(daten[ort]));   // der Stand beim Eintreffen der Anfrage
        if (ort === "aufgaben" && verzoegert) { const ms = verzoegert; verzoegert = 0; return setTimeout(() => json(200, stand), ms); }
        return json(200, stand);
      }
      return json(404, {});
    }
    const eingang = JSON.parse(Buffer.concat(stuecke).toString() || "{}");
    if (ort === "aufgaben") { const neu = {...ag(daten.aufgaben.length + 1, eingang.titel)}; daten.aufgaben.push(neu); return json(201, neu); }
    json(201, {...eingang, id: "R-20261201-100000-1999", erstellt: "2026-12-01T10:00:00+00:00", status: "neu", kommentar: ""});
  });
});
await new Promise(r => dienst.listen(0, "localhost", r));
const SEITE = `http://localhost:${dienst.address().port}/beispiel/`;

const aus = {fehler: []};
let p, ctx;
const vor = async ms => { await p.clock.fastForward(ms); await leise(300); };
const zeile = () => p.evaluate(() => { const z = document.querySelector("#offline"); return z && z.getClientRects().length ? z.textContent.trim() : ""; });
const geladen = () => p.waitForSelector("html[data-geladen]", {state: "attached", timeout: 20000});
async function start() {
  ctx = await b.newContext({viewport: {width: 390, height: 844}, serviceWorkers: "block"});
  p = await ctx.newPage();
  p.setDefaultTimeout(5000);
  p.on("pageerror", e => { if (!/due to access control checks/.test(String(e))) aus.fehler.push(String(e)); });
  p.on("dialog", d => d.accept());
  await ctx.route("https://api.github.com/**", r => r.fulfill({status: 200, json: {}}));
  await p.clock.install();
  await p.goto(SEITE);
  await geladen();
  await leise(400);
  await p.evaluate(() => { window.__marke = 1; });
}
// Rückkehr: Seite war weg und ist wieder da (Sichtbarkeit), das Fenster bekommt den Fokus, oder die Seite kommt aus dem Verlauf zurück
const rueckkehr = async ereignis => {
  await p.evaluate(e => {
    const sicht = z => { Object.defineProperty(document, "visibilityState", {configurable: true, get: () => z}); Object.defineProperty(document, "hidden", {configurable: true, get: () => z === "hidden"}); };
    if (e === "visibilitychange") { sicht("hidden"); document.dispatchEvent(new Event("visibilitychange")); sicht("visible"); document.dispatchEvent(new Event("visibilitychange")); }
    else window.dispatchEvent(new Event(e));
  }, ereignis);
  await leise(600);
};
const stand = () => p.evaluate(() => ({rm: RM.length, ag: AG.length, ps: Object.keys(PS).length, marke: window.__marke, zahl: (document.querySelector('#nav a[href="#zu-tun"] .zahl') || {}).textContent || ""}));

const ABLAEUFE = {
  async holt_neues() {   // jede Art der Rückkehr holt Rückmeldungen, Aufgaben und Packstand von selbst, ohne Neuladen
    await start();
    aus.vorher = await stand();
    aus.je = {};
    let n = 0;
    for (const e of ["visibilitychange", "focus", "pageshow"]) {
      n += 1;
      daten.rueckmeldungen.push(rm(n, "Neu (Beispiel) " + n)); daten.aufgaben.push(ag(n, "Neue Aufgabe (Beispiel) " + n)); daten.packstand["G-0" + n] = {Karl: "2026-12-01T10:00:00+00:00"};
      await vor(16e3);
      await rueckkehr(e);
      aus.je[e] = {...(await stand()), erwartet: n};
    }
  },
  async nicht_dauernd() {   // viele Ereignisse hintereinander fragen nur einmal
    await start();
    await vor(16e3);
    anfragen = [];
    for (let i = 0; i < 5; i++) await rueckkehr("focus");
    aus.abrufe = anfragen.filter(e => e.ort === "rueckmeldungen").length;
  },
  async eingabe() {   // Rückkehr während einer Eingabe: Text, Fenster und Rollstand bleiben; danach ist das Neue da
    await start();
    await p.evaluate(() => { document.body.style.minHeight = "3000px"; window.scrollTo(0, 400); rmFormular("allgemein"); });
    await p.fill("#rm textarea", "Angefangen (Beispiel)");
    await p.evaluate(() => { window.scrollTo(0, 400); });
    daten.rueckmeldungen.push(rm(1, "Neu (Beispiel)")); daten.aufgaben.push(ag(1, "Neue Aufgabe (Beispiel)"));
    await vor(16e3);
    await rueckkehr("visibilitychange");
    aus.waehrend = {wert: await p.inputValue("#rm textarea").catch(() => null), offen: await p.evaluate(() => $("#rm").open),
      fokus: await p.evaluate(() => document.activeElement && document.activeElement.tagName), y: await p.evaluate(() => Math.round(scrollY)), ...(await stand())};
    await p.evaluate(() => $("#rm").close());
    await leise(600);
    aus.danach = await stand();
  },
  async aufgeklappt() {   // neue Daten zeichnen die Ansicht neu; aufgeklappte Teile und der Rollstand bleiben
    await start();
    await p.evaluate(() => { document.body.style.minHeight = "3000px"; });
    const n = await p.evaluate(() => { const d = [...document.querySelectorAll("#main details")]; if (d.length) d[0].open = true; window.scrollTo(0, 300); return d.length; });
    aus.details = n;
    daten.rueckmeldungen.push(rm(1, "Neu (Beispiel)"));
    await vor(16e3);
    await rueckkehr("visibilitychange");
    aus.nachher = await p.evaluate(() => ({offen: [...document.querySelectorAll("#main details")].map(d => d.open), y: Math.round(scrollY), rm: RM.length}));
  },
  async unveraendert() {   // gleiche Daten: nichts wird neu gezeichnet
    await start();
    await p.evaluate(() => { document.querySelector("#main").firstElementChild.dataset.alt = "1"; });
    await vor(16e3);
    await rueckkehr("visibilitychange");
    aus.bleibt = await p.evaluate(() => !!document.querySelector("#main [data-alt]"));
  },
  async ohne_netz() {   // ohne Netz bleibt der gespeicherte Stand, die Zeile sagt es
    daten.rueckmeldungen.push(rm(1, "Gespeichert (Beispiel)")); daten.aufgaben.push(ag(1, "Gespeicherte Aufgabe (Beispiel)"));
    await start();
    aus.vorher = await stand();
    netz = "weg";
    await vor(16e3);
    await rueckkehr("visibilitychange");
    await vor(1000);
    aus.nachher = await stand();
    aus.zeile = await zeile();
  },
  async eigene_aenderung() {   // eine ältere Antwort überschreibt nie, was eben selbst gespeichert wurde
    await start();
    verzoegert = 1500;
    await vor(16e3);
    await rueckkehr("visibilitychange");   // Abruf ist unterwegs und liefert später den alten Stand
    aus.speichern = await p.evaluate(() => agSenden("POST", AG_API, {titel: "Zug prüfen (Beispiel)"}).then(() => "ok", e => String(e)));
    await leise(2500);
    aus.nachher = await p.evaluate(() => AG.map(a => a.titel));
  },
};
try { await ABLAEUFE[nur](); } catch (e) { aus.abbruch = String(e).slice(0, 500); }
console.log(JSON.stringify(aus));
process.exit(0);
