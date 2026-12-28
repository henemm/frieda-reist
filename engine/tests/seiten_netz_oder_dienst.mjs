// „Ohne Netz“ oder „Frieda ist gerade gestört“ (#777, Spec docs/specs/fast/fix-777-netz-oder-dienst.md), aufgerufen von
// test_netz_oder_dienst_777.py. Aufruf: node seiten_netz_oder_dienst.mjs <playwright-modul> <ordner mit beispiel/> <ablauf>
// Ein kleiner Dienst liefert die Seite aus und stellt api/… nach; wie(anfrage) bestimmt je Anfrage die Antwort:
//   ok     wie der echte Dienst      502   Fehlerseite des Webservers (HTML)
//   weg    die Leitung bricht ab     nie   keine Antwort          eine andere Zahl: dieser Status mit JSON
// Die Uhr der Seite ist vorgestellt (Playwright clock): vor(ms) lässt fällige Zeitgeber laufen.
// Ausgabe: eine JSON-Zeile mit Beobachtungen; bewertet wird in Python.
import fs from "node:fs";
import http from "node:http";
import path from "node:path";

const [, , modul, web, nur] = process.argv;
const pw = await import(modul);
const b = await pw[process.env.RH_BROWSER || "chromium"].launch();
const leise = ms => new Promise(r => setTimeout(r, ms));
const TYP = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
  ".json": "application/json", ".png": "image/png", ".webp": "image/webp", ".svg": "image/svg+xml", ".woff2": "font/woff2"};
const FEHLERSEITE = "<html><head><title>502 Bad Gateway</title></head><body><h1>502 Bad Gateway</h1></body></html>";

let wie = () => "ok", anfragen = [], nr = 0;
const LISTEN = ["rueckmeldungen", "aufgaben", "belege/"];
const dienst = http.createServer((q, a) => {
  // Jede Anfrage bekommt ihre eigene Verbindung: Nach einer abgerissenen („weg“) scheitert in WebKit unter Linux sonst manchmal auch
  // die nächste („WebKit encountered an internal error“) oder hängt, ohne hier anzukommen; der Ablauf wäre dann zufällig rot.
  a.setHeader("Connection", "close");
  const pfad = decodeURIComponent(q.url.split("?")[0]), api = /\/api\/(.*)$/.exec(pfad), stuecke = [];
  q.on("data", s => stuecke.push(s));
  q.on("end", () => {
    const e = {methode: q.method, ort: api ? api[1] : null, pfad};
    anfragen.push(e);
    const w = wie(e);
    if (w === "nie") return;
    if (w === "weg") return q.socket.destroy();
    if (w === 502) { a.writeHead(502, {"Content-Type": "text/html"}); return a.end(FEHLERSEITE); }
    const json = (code, o) => { a.writeHead(code, {"Content-Type": "application/json"}); a.end(JSON.stringify(o)); };
    if (typeof w === "number") return json(w, {fehler: "abgelehnt (Beispiel)"});
    if (!api) {
      const f = path.join(web, pfad.endsWith("/") ? pfad + "index.html" : pfad);
      if (!fs.existsSync(f) || !fs.statSync(f).isFile()) { a.writeHead(404); return a.end(); }
      a.writeHead(200, {"Content-Type": TYP[path.extname(f)] || "application/octet-stream"});
      return a.end(fs.readFileSync(f));
    }
    if (e.ort === "gesund") return json(200, {gesund: true});
    if (e.methode === "GET") {
      if (e.ort === "ich") return json(200, {basis: "", meldungen: [], konto: {name: "Ida", email: "ida@beispiel.invalid", sprache: "de"},
        person: {name: "Ida", schluessel: "ida", rolle: "organisator"}});
      return LISTEN.includes(e.ort) ? json(200, []) : e.ort === "brett" ? json(200, {wuensche: []}) : e.ort === "packliste" ? json(200, {}) : json(404, {});
    }
    nr += 1;
    json(201, {...JSON.parse(Buffer.concat(stuecke).toString() || "{}"), id: "R-20261201-100000-" + (1000 + nr),
      erstellt: "2026-12-01T10:00:00+00:00", status: "neu", kommentar: ""});
  });
});
await new Promise(r => dienst.listen(0, "localhost", r));
const SEITE = `http://localhost:${dienst.address().port}/beispiel/`;

async function bis(bedingung, ms = 6000) {   // echte Zeit; true, sobald die Bedingung gilt
  for (let i = 0; i < ms / 50; i++) { if (await bedingung()) return true; await leise(50); }
  return false;
}
const aus = {fehler: []};
let p, ctx;
const vor = async ms => { await p.clock.fastForward(ms); await leise(300); };
const zeile = () => p.evaluate(() => { const z = document.querySelector("#offline"); return z && z.getClientRects().length ? z.textContent.trim() : ""; });
const zeileBis = async muster => { await bis(async () => muster.test(await zeile()), 4000); return zeile(); };
const geladen = () => p.waitForSelector("html[data-geladen]", {state: "attached", timeout: 20000});
const geraetNetz = an => p.evaluate(x => {   // was das Gerät meldet; die Leitung selbst bestimmt wie()
  Object.defineProperty(navigator, "onLine", {configurable: true, get: () => x});
  window.dispatchEvent(new Event(x ? "online" : "offline"));
}, an);
const alles = x => () => x, nurApi = x => e => e.ort !== null ? x : "ok";
async function start({worker = false, breite = 1000, github = "ok"} = {}) {
  ctx = await b.newContext({viewport: {width: breite, height: 844}, serviceWorkers: worker ? "allow" : "block"});
  p = await ctx.newPage();
  p.setDefaultTimeout(5000);
  p.on("pageerror", e => { if (!/due to access control checks/.test(String(e))) aus.fehler.push(String(e)); });
  p.on("dialog", d => d.accept());
  await ctx.route("**/api/release-vergleich*", r => github === "ok" ? r.fulfill({status: 200, json: {}}) : r.fulfill({status: 502, json: {fehler: "GitHub nicht erreichbar"}}));
  await p.clock.install();
  await p.goto(SEITE);
  await geladen();
  if (worker) await bis(() => p.evaluate(() => navigator.serviceWorker.controller !== null), 20000);
  await leise(400);
}
const rueckmelden = text => p.evaluate(t => senden({name: "Ida", art: "Idee", ziel: "allgemein", text: t}).then(() => "ok", () => "nein"), text);
const ausgang = () => p.evaluate(() => AUSGANG.length);
const wiederDa = async () => { wie = alles("ok"); await vor(16e3); await bis(async () => !(await zeile())); return zeile(); };

const ABLAEUFE = {
  // Öffnen aus dem Speicher, dann kommt der Dienst zurück
  ...Object.fromEntries([["weg", "weg"], ["502", 502]].map(([n, w]) => ["start_" + n, async () => {
    await start({worker: true});
    aus.vorher = await zeile();
    wie = alles(w);
    await p.reload(); await geladen();
    aus.titel = await p.textContent("#titel");
    aus.zeile = await zeileBis(/./);
    await vor(16e3);
    aus.bleibt = await zeile();
    aus.danach = await wiederDa();
  }])),
  async haengt() {
    await start();
    wie = nurApi("nie");
    await p.evaluate(() => { rmLaden(); });
    await leise(200); await vor(9000);
    aus.nach9 = await zeile();
    await vor(1500);
    aus.nach10 = await zeileBis(/./);
  },
  async geraet_ohne_netz() {   // eine Antwort nimmt die Zeile nicht weg, solange das Gerät kein Netz meldet
    await start();
    await geraetNetz(false);
    aus.zeile = await zeile();
    await p.evaluate(() => rmLaden()); await vor(16e3);
    aus.bleibt = await zeile();
    wie = nurApi(502);
    await geraetNetz(true);
    aus.gestoert = await zeileBis(/gestört/);
    aus.danach = await wiederDa();
  },
  async ausgang() {   // ohne Ereignis online geht der Ausgang hinaus
    await start();
    wie = nurApi(502);
    await p.evaluate(() => { AUSGANG = [{lokal: "x", name: "Ida", art: "Idee", ziel: "allgemein", text: "Zug später (Beispiel)", erstellt: new Date().toISOString(), kennung: "a".repeat(32)}]; return rmLaden(); });
    aus.zeile = await zeileBis(/./);
    aus.wartet = await ausgang();
    aus.danach = await wiederDa();
    await bis(async () => !(await ausgang()));
    aus.rest = await ausgang();
    aus.gesendet = anfragen.filter(e => e.methode === "POST" && e.ort === "rueckmeldungen").length;
  },
  async keine_stoerung() {
    await start({github: "weg"});
    aus.zeilen = {};
    for (const [name, w] of [["abgelehnt", 400], ["zu_viele", 429], ["nur_eine_handlung", 500]]) {
      wie = e => e.methode === "POST" ? w : "ok";
      aus.zeilen[name + "_antwort"] = await rueckmelden("etwas");
      await leise(500);
      aus.zeilen[name] = await zeile();
    }
    await p.evaluate(() => anfrage("api/release-vergleich?repo=ida/frieda&commit=" + "0".repeat(40)).catch(() => {})); await leise(300);
    aus.zeilen.github = await zeile();
    wie = nurApi(404);
    await p.reload(); await geladen(); await leise(500);
    aus.zeilen.ohne_dienst = await zeile();
  },
  // Seitenaufruf, der nicht im Speicher steht: mit und ohne gespeicherten Stand
  ...Object.fromEntries([["weg", "weg"], ["502", 502]].flatMap(([n, w]) => [["seite_mit_stand_" + n, async () => {
    await start({worker: true});
    wie = alles(w);
    await p.goto(SEITE + "anderswo"); await geladen();
    aus.titel = await p.textContent("#titel");
  }], ["seite_ohne_stand_" + n, async () => {
    await start({worker: true});
    await p.evaluate(async () => { for (const k of await caches.keys()) await caches.delete(k); });
    wie = alles(w);
    await p.goto(SEITE + "?neu=1");
    aus.seite = await p.evaluate(() => ({titel: (document.querySelector("h1") || {}).textContent || "", text: document.body.innerText,
      knopf: (document.querySelector("button") || {}).textContent || "", lang: document.documentElement.lang,
      breit: document.documentElement.scrollWidth > innerWidth, fremd: document.querySelectorAll("link, img, script[src]").length}));
    if (!aus.seite.knopf) return;
    wie = alles("ok");
    await p.click("button"); await geladen();
    aus.titel = await p.textContent("#titel");
  }]])),
  async lage() {
    await start({breite: 390});
    wie = nurApi(502);
    await p.evaluate(() => rmLaden());
    aus.zeile = await zeileBis(/./);
    if (!aus.zeile) return;
    await p.evaluate(() => { for (const w of ["#neu", "#fuerDich"]) { const k = document.querySelector(w); k.hidden = false; (k.querySelector("span") || k).textContent = "Beispielhinweis über eine ganze Zeile und noch etwas mehr Text"; } });
    const messen = () => p.evaluate(() => { const r = w => { const x = document.querySelector(w).getBoundingClientRect(); return {oben: x.top, unten: x.bottom, links: x.left, rechts: x.right}; };
      return {zeile: r("#offline"), titel: r("#titel"), unter: r("#untertitel"), main: r("#main"), neu: r("#neu"), fd: r("#fuerDich"), breit: document.documentElement.scrollWidth > innerWidth}; });
    aus.oben = await messen();
    await p.evaluate(() => window.scrollTo(0, 1200)); await leise(300);
    aus.gescrollt = await messen();
    aus.knoepfe = await p.locator("#offline button").count();
    if (process.env.RH_BILD) await p.screenshot({path: process.env.RH_BILD});
  },
  async eingabe() {   // Zeile kommt, wechselt und geht; die angefangenen Eingaben bleiben
    await start();
    aus.werte = {};
    for (const [name, auf, feld] of [["rueckmeldung", () => rmFormular("allgemein"), "#rm textarea"], ["aufgabe", () => agFormular("", [], ""), "#ag-titel"]]) {
      await p.evaluate(auf);
      await p.fill(feld, "Angefangen (Beispiel)");
      wie = nurApi("weg");
      await p.evaluate(() => rmLaden()); const a = await zeileBis(/Netz/);
      wie = nurApi(502); await vor(16e3); const c = await zeileBis(/gestört/);
      const d = await wiederDa(); await leise(500);
      aus.werte[name] = {zeilen: [a, c, d], wert: await p.inputValue(feld).catch(() => null)};
      await p.evaluate(() => document.querySelector("#rm").close());
    }
  },
  async meldungen() {   // was die Bereiche bei einer Störung sagen
    await start();
    wie = nurApi(502);
    await p.reload(); await geladen(); await zeileBis(/./);
    aus.texte = {};
    for (const h of ["rueckmeldungen", "aufgaben", "wuensche", "packliste"]) {
      await p.evaluate(x => { location.hash = x; }, h); await leise(300);
      aus.texte[h] = await p.evaluate(() => document.body.innerText);
    }
    for (const [n, auf] of [["rm", () => rmFormular("allgemein")], ["ag", () => agFormular("", [], "")]]) {
      await p.evaluate(auf); aus.texte[n] = await p.evaluate(() => document.querySelector("#rm").innerText);
    }
  },
};
try { await ABLAEUFE[nur](); } catch (e) { aus.abbruch = String(e).slice(0, 500); }
console.log(JSON.stringify(aus));
process.exit(0);
