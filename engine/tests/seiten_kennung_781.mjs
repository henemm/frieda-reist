// Vorgemerkte Eingaben mit eigener Kennung (#781, PWA-17), aufgerufen von test_kennung_781.py.
// Aufruf: node seiten_kennung_781.mjs <playwright-modul> <ordner mit beispiel/> <ablauf>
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


// Der Dienst hält fest, welche Kennung jede Sendung an rueckmeldungen trug. "verlieren": die ersten n Sendungen kommen an (werden
// vermerkt), die Antwort geht aber verloren (Verbindung bricht ab).
const gesendet = [];
let netz = "ok", verlieren = 0;
const dienst = http.createServer((q, a) => {
  a.setHeader("Connection", "close");
  const pfad = decodeURIComponent(q.url.split("?")[0]), api = /\/api\/(.*)$/.exec(pfad), stuecke = [];
  q.on("data", s => stuecke.push(s));
  q.on("end", () => {
    const ort = api ? api[1] : null;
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
      if (ort === "rueckmeldungen" || ort === "aufgaben") return json(200, []);
      if (ort === "packstand") return json(200, {});
      return json(404, {});
    }
    const eingang = JSON.parse(Buffer.concat(stuecke).toString() || "{}");
    gesendet.push({ort, kennung: q.headers["x-frieda-kennung"] || "", text: eingang.text || eingang.titel || ""});
    if (verlieren > 0) { verlieren--; return q.socket.destroy(); }
    json(201, {...eingang, id: "R-20261201-100000-" + gesendet.length, erstellt: "2026-12-01T10:00:00+00:00", status: "neu", kommentar: ""});
  });
});
await new Promise(r => dienst.listen(0, "localhost", r));
const SEITE = `http://localhost:${dienst.address().port}/beispiel/`;

const aus = {fehler: []};
let p, ctx;
const geladen = () => p.waitForSelector("html[data-geladen]", {state: "attached", timeout: 20000});
async function start(vorher) {
  ctx = await b.newContext({viewport: {width: 390, height: 844}, serviceWorkers: "block"});
  if (vorher) await ctx.addInitScript(vorher);
  p = await ctx.newPage();
  p.setDefaultTimeout(5000);
  p.on("pageerror", e => { if (!/due to access control checks/.test(String(e))) aus.fehler.push(String(e)); });
  p.on("dialog", d => d.accept());
  await ctx.route("https://api.github.com/**", r => r.fulfill({status: 200, json: {}}));
  await p.goto(SEITE);
  await geladen();
  await leise(400);
}
const ausgang = () => p.evaluate(() => AUSGANG.map(e => ({text: e.text, kennung: e.kennung || ""})));
const speichern = text => p.evaluate(t => rmSpeichern("Karl", "Kommentar", "allgemein", t, ""), text);
const senden = async () => { await p.evaluate(() => { API_OK = true; return ausgangSenden(); }); await leise(400); };

const ABLAEUFE = {
  async gleicher_text() {   // zwei Eingaben mit gleichem Text ohne Netz: zwei Einträge mit zwei Kennungen, beide kommen an
    await start();
    netz = "weg";
    await speichern("Gleicher Text (Beispiel)");
    await speichern("Gleicher Text (Beispiel)");
    aus.imAusgang = await ausgang();
    netz = "ok";
    await senden();
    aus.gesendet = gesendet.filter(g => g.ort === "rueckmeldungen");
    aus.danach = await ausgang();
  },
  async antwort_verloren() {   // die Sendung kommt an, die Antwort nicht: dieselbe Kennung beim zweiten Mal, nichts geht verloren
    await start();
    verlieren = 1;
    await speichern("Fahrplan geprüft (Beispiel)");
    aus.imAusgang = await ausgang();
    await senden();
    aus.gesendet = gesendet.filter(g => g.ort === "rueckmeldungen");
    aus.danach = await ausgang();
  },
  async alt_ohne_kennung() {   // Eintrag aus einer älteren Fassung (ohne Kennung): geht nicht verloren, bekommt vor dem Senden eine und behält sie
    netz = "weg";
    const schluessel = await spKey();
    await start(`if (!localStorage.getItem("__gesetzt")) { localStorage.setItem("__gesetzt", "1");
      localStorage.setItem(${JSON.stringify(schluessel)}, JSON.stringify([{name: "Karl", art: "Kommentar", ziel: "allgemein", text: "Von früher (Beispiel)", quelle: "", erstellt: "2026-12-01T09:00:00.000Z", lokal: "1-aaaa"}])); }`);
    // Beim Laden geht der Ausgang von selbst hinaus; ohne Netz scheitert das, der Eintrag bekommt dabei seine Kennung und behält sie
    aus.nachLaden = await ausgang();
    aus.gespeichert = await p.evaluate(() => JSON.parse(localStorage.getItem(SP + "ausgang")).map(e => e.kennung || ""));
    netz = "ok"; verlieren = 1;
    await senden();
    await senden();
    aus.gesendet = gesendet.filter(g => g.ort === "rueckmeldungen");
    aus.danach = await ausgang();
  },
};
async function spKey() {   // Schlüssel des Speichers: Vorsatz der Seite + "ausgang"
  const c = await b.newContext({serviceWorkers: "block"}); const q = await c.newPage();
  await q.goto(`http://localhost:${dienst.address().port}/beispiel/`); await q.waitForSelector("html[data-geladen]", {state: "attached"});
  const k = await q.evaluate(() => SP + "ausgang"); await c.close(); return k;
}
try { await ABLAEUFE[nur](); } catch (e) { aus.abbruch = String(e).slice(0, 500); }
console.log(JSON.stringify(aus));
process.exit(0);
