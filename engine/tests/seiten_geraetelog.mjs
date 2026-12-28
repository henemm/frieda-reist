// Geräteprotokoll der Seiten (#784), aufgerufen von test_geraetelog_seiten.py.
// Aufruf: node seiten_geraetelog.mjs <playwright-modul> <angaben-json> <seite>   (seite: konto | reise)
// angaben: {konto: <Datei der gebauten Kontoseite>, skript: <engine/app/geraetelog.js>, web: <Ordner mit beispiel/>}
// Ein kleiner Dienst liefert die Seiten, nimmt POST /geraetelog an (Antwort je Ablauf) und stellt api/… nach.
// Die Uhr der Seite läuft vorgestellt (Playwright clock), damit Hänger (5 s) und Wartezeiten nicht echt abgewartet werden.
// Ausgabe: eine JSON-Zeile {ablauf: {gesendet: [Bodies], speicher: <rh-geraetelog>, vorher, nachher, fehler: []}}.
import fs from "node:fs";
import http from "node:http";
import path from "node:path";

const [, , modul, angabenJson, seite] = process.argv;
const A = JSON.parse(angabenJson);
const pw = await import(modul);
const b = await pw[process.env["RH_BROWSER"] || "chromium"].launch();
const TYP = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
  ".json": "application/json", ".png": "image/png", ".webp": "image/webp", ".svg": "image/svg+xml", ".woff2": "font/woff2"};
let gesendet = [], logAntwort = 204;
const ICH = {basis: "", meldungen: [], konto: {name: "Ida", email: "ida@beispiel.invalid", sprache: "de"}, person: {name: "Ida", schluessel: "ida", rolle: "organisator"}};
const dienst = http.createServer((q, a) => {
  const pfad = decodeURIComponent(q.url.split("?")[0]);
  const datei = (f, typ) => { a.writeHead(200, {"Content-Type": typ || TYP[path.extname(f)] || "application/octet-stream"}); a.end(fs.readFileSync(f)); };
  const json = (code, o) => { a.writeHead(code, {"Content-Type": "application/json"}); a.end(JSON.stringify(o)); };
  if (q.method === "POST" && pfad === "/geraetelog") {
    const s = []; q.on("data", x => s.push(x));
    return q.on("end", () => { gesendet.push(JSON.parse(Buffer.concat(s).toString())); a.writeHead(logAntwort); a.end(); });
  }
  if (q.method !== "GET") { const s = []; q.on("data", x => s.push(x)); return q.on("end", () => json(200, {ok: true})); }
  if (pfad === "/konto") return datei(A.konto);
  if (pfad === "/geraetelog.js") return datei(A.skript);
  if (/\/api\/haengt$/.test(pfad)) return;                       // antwortet nie
  if (/\/api\/fehler$/.test(pfad)) return json(500, {});
  if (/\/api\/ich$/.test(pfad)) return json(200, ICH);
  if (/\/api\//.test(pfad)) return /rueckmeldungen|aufgaben|belege/.test(pfad) ? json(200, []) : json(404, {});
  const f = path.join(A.web, pfad.endsWith("/") ? pfad + "index.html" : pfad);
  if (fs.existsSync(f) && fs.statSync(f).isFile()) return datei(f);
  a.writeHead(404); a.end();
});
await new Promise(r => dienst.listen(0, "127.0.0.1", r));
const basis = `http://127.0.0.1:${dienst.address().port}`;
const start = seite === "konto" ? "/konto" : "/beispiel/";

async function neu() {
  gesendet = []; logAntwort = 204;
  const ctx = await b.newContext({viewport: {width: 390, height: 800}});
  const p = await ctx.newPage();
  const fehler = [];
  p.on("pageerror", e => fehler.push(String(e)));
  await p.clock.install();
  await p.goto(basis + start);
  await p.waitForTimeout(1500);
  await p.clock.runFor(1500);
  return {ctx, p, fehler};
}
const text = p => p.evaluate(() => document.body.innerText);
const speicher = p => p.evaluate(() => localStorage.getItem("rh-geraetelog") || "");
// ein absichtlich geworfener Fehler in einem Zeitgeber kommt auch aus runFor zurück: hier erwartet
const abwarten = (p, ms) => p.clock.runFor(ms).catch(() => {});
const aus = {};

// 1. Fehler im Skript und abgelehntes Versprechen, mit erfundenen Inhalten im Text
{
  const {ctx, p, fehler} = await neu();
  const vorher = await text(p);
  await p.evaluate(() => {
    window.addEventListener("rh-fehlertest", () => { throw new Error("Cannot read 'Karl Beispiel' of \"Notiz-Geheim-17\" bei karl@beispiel.invalid unter https://frieda.beispiel.invalid/beispielreise-Zugang-Link-Token-abc123xyz/ Suche-nach-Sonnenblume"); });
    Promise.reject(new Error("Tante Mathilde fehlt: 'Hotel Sonnenschein'"));
  });
  await p.evaluate(() => window.dispatchEvent(new Event("rh-fehlertest")));     // wirft im echten Ereignis, die Seite meldet es als Fehler
  await abwarten(p, 3000); await abwarten(p, 31000); await p.waitForTimeout(500);
  aus.fehler = {gesendet, speicher: await speicher(p), vorher, nachher: await text(p), fehler};
  await ctx.close();
}
// 2. Hänger: Anfrage ohne Antwort, nach 7 s abgebrochen; dazu eine normale schnelle und eine mit Serverfehler
{
  const {ctx, p, fehler} = await neu();
  const vorher = await text(p);
  const ergebnis = await p.evaluate(async () => {
    const c = new AbortController(); setTimeout(() => c.abort(), 7000);
    fetch("api/haengt?q=Suche-nach-Sonnenblume&name=Karl%20Beispiel", {signal: c.signal}).catch(() => {});
    const ok = await fetch("api/ich"); const j = await ok.json();
    const f = await fetch("api/fehler");
    return {okStatus: ok.status, okName: j && j.konto && j.konto.name, fehlerStatus: f.status};
  });
  await abwarten(p, 6000);
  const zwischen = await speicher(p);
  await abwarten(p, 6000);
  await abwarten(p, 31000); await p.waitForTimeout(500);
  aus.haengt = {gesendet, speicher: await speicher(p), zwischen, ergebnis, vorher, nachher: await text(p), fehler};
  await ctx.close();
}
// 3. Offline und Rückkehr
{
  const {ctx, p, fehler} = await neu();
  await ctx.setOffline(true); await abwarten(p, 500);
  await ctx.setOffline(false); await abwarten(p, 31000); await p.waitForTimeout(500);
  aus.offline = {gesendet, speicher: await speicher(p), fehler};
  await ctx.close();
}
// 4. Der Dienst nimmt nicht an (500): Seite läuft weiter, nichts wird als gesendet vermerkt; danach 401: keine weiteren Versuche
{
  const {ctx, p, fehler} = await neu();
  logAntwort = 500;
  await p.evaluate(() => window.FriedaGeraetelog.note("offline", {}));
  await abwarten(p, 3000); await p.waitForTimeout(500);
  const nach500 = gesendet.length, stand500 = await speicher(p);
  logAntwort = 401;
  await abwarten(p, 40000); await p.evaluate(() => window.FriedaGeraetelog.note("offline", {}));
  await abwarten(p, 3000); await p.waitForTimeout(500);
  const nach401 = gesendet.length;
  await abwarten(p, 40000); await p.evaluate(() => window.FriedaGeraetelog.note("offline", {}));
  await abwarten(p, 3000); await p.waitForTimeout(500);
  aus.dienstfehler = {nach500, stand500, nach401, spaeter: gesendet.length, fehler, bereit: await p.evaluate(() => document.readyState)};
  await ctx.close();
}
// 5. Auf dem Gerät halten Ereignisse 7 Tage: ein 8 Tage altes verschwindet beim nächsten Eintrag, ein 6 Tage altes bleibt
{
  const {ctx, p, fehler} = await neu();
  await p.evaluate(() => {
    const j = Date.now();
    localStorage.setItem("rh-geraetelog", JSON.stringify({s: 5, g: 5, z: [{s: 1, t: j - 8 * 864e5, k: "error"}, {s: 2, t: j - 6 * 864e5, k: "hidden"}]}));
    window.FriedaGeraetelog.note("shown", {});
  });
  const w = JSON.parse(await speicher(p));
  aus.frist = {arten: w.z.map(z => z.k), fehler};
  await ctx.close();
}
console.log(JSON.stringify(aus));
await b.close(); dienst.close();
