// Abmelden leert das Gerät (#778), aufgerufen von test_abmelden_geraet.py.
// Aufruf: node seiten_abmelden.mjs <playwright-modul> <konto.html> <konto.js>
// Ein kleiner Dienst liefert die gebaute Kontoseite und ihr Skript aus; /abmelden leitet auf /anmelden und zählt mit.
// Je Ablauf (neuer Browserkontext): Gerät füllen (Merker, Vorrat, Worker), Knopf antippen, danach am Endzustand messen.
import {readFileSync} from "node:fs";
import http from "node:http";
const [, , modul, htmlDatei, skriptDatei] = process.argv;
const pw = await import(modul);
const abmeldungen = [];
const dienst = http.createServer((q, a) => {
  const pfad = q.url.split("?")[0];
  const sende = (st, typ, text) => { a.writeHead(st, {"Content-Type": typ}); a.end(text); };
  if (pfad === "/konto") return sende(200, "text/html; charset=utf-8", readFileSync(htmlDatei));
  if (pfad === "/konto.js") return sende(200, "text/javascript", readFileSync(skriptDatei));
  if (pfad === "/sw.js") return sende(200, "text/javascript", "self.addEventListener('install', () => self.skipWaiting());");
  if (pfad === "/abmelden" && q.method === "POST") {
    abmeldungen.push(q.url);
    a.writeHead(303, {Location: "/anmelden"}); return a.end();
  }
  if (pfad === "/anmelden") return sende(200, "text/html; charset=utf-8", "<!DOCTYPE html><title>a</title><h1 id=a>Anmelden</h1>");
  sende(404, "text/plain", "");
});
await new Promise(r => dienst.listen(0, "127.0.0.1", r));
const basis = `http://127.0.0.1:${dienst.address().port}`;
const b = await pw[process.env.RH_BROWSER || "chromium"].launch();
const fehler = [];
const aus = {};

async function oeffnen() {
  const ctx = await b.newContext({viewport: {width: 390, height: 800}});
  const p = await ctx.newPage();
  p.on("pageerror", e => fehler.push(String(e)));
  await p.goto(basis + "/konto");
  await p.evaluate(() => navigator.serviceWorker.ready);
  return {ctx, p};
}
// Gerät füllen: Merker der Reise, Vorrat (zwei Speicher), optional Ungesendetes (Ausgang, wie die Reiseseite ihn schreibt)
const fuellen = (p, ungesendet) => p.evaluate(async ungesendet => {
  localStorage.setItem("rh-beispielreise-sprache", JSON.stringify("de"));
  localStorage.setItem("rh-name", "Ida");
  localStorage.setItem("rh-beispielreise-ausgang", JSON.stringify(ungesendet ? [{id: "x1", ziel: "T-01", text: "noch nicht gesendet"}] : []));
  localStorage.setItem("fremd-schluessel", "bleibt");
  await (await caches.open("rh:/beispielreise/:v1")).put("/beispielreise/", new Response("seite"));
  await (await caches.open("rh-bilder:/beispielreise/")).put("/x.json", new Response("[]"));
}, ungesendet);
const zustand = p => p.evaluate(async () => ({
  rh: Object.keys(localStorage).filter(k => k.startsWith("rh-")),
  fremd: localStorage.getItem("fremd-schluessel"),
  speicher: (await caches.keys()).length,
  worker: (await navigator.serviceWorker.getRegistrations()).length,
}));
const knopf = (p, gruppe) => gruppe === "alle"
  ? p.locator('form:has(input[value="alle_abmelden"]) button')
  : p.locator('form[action="/abmelden"] button');

// 1. Nichts Ungesendetes: kein Fenster, Gerät danach leer, abgemeldet
{
  const {ctx, p} = await oeffnen();
  await fuellen(p, false);
  await knopf(p, "kopf").click();
  await p.waitForURL("**/anmelden", {timeout: 15000});
  aus.leer = {zustand: await zustand(p), abmeldungen: abmeldungen.length};
  await ctx.close();
}
// 2. Ungesendetes da: Fenster in der Mitte; „Zurück“ ändert nichts; „Abmelden und verwerfen“ leert und meldet ab
{
  abmeldungen.length = 0;
  const {ctx, p} = await oeffnen();
  await fuellen(p, true);
  await knopf(p, "kopf").click();
  const fenster = p.locator("dialog.blatt[open]");
  await fenster.waitFor({timeout: 5000});
  const box = await fenster.boundingBox();
  if (process.env.RH_BILD) await p.screenshot({path: process.env.RH_BILD});   // nur zum Ansehen, kein Teil der Prüfung
  aus.fenster = {
    text: await fenster.innerText(),
    mitte: Math.abs((box.x + box.width / 2) - 195) < 20 && Math.abs((box.y + box.height / 2) - 400) < 80,
    breite: box.width,
    modal: await p.evaluate(() => document.querySelector("dialog.blatt").matches(":modal")),
    knoepfe: await fenster.locator("button").count(),
  };
  await fenster.locator("button").first().click();   // Zurück
  await p.waitForFunction(() => !document.querySelector("dialog.blatt"));
  aus.zurueck = {zustand: await zustand(p), abmeldungen: abmeldungen.length, url: p.url().replace(basis, "")};
  await knopf(p, "kopf").click();
  await p.locator("dialog.blatt[open] button").last().click();   // Abmelden und verwerfen
  await p.waitForURL("**/anmelden", {timeout: 15000});
  aus.verworfen = {zustand: await zustand(p), abmeldungen: abmeldungen.length};
  await ctx.close();
}
// 3. „Auf allen Geräten abmelden“ verhält sich ebenso (Fenster, dann leeren)
{
  abmeldungen.length = 0;
  const {ctx, p} = await oeffnen();
  await fuellen(p, true);
  await knopf(p, "alle").click();
  await p.locator("dialog.blatt[open]").waitFor({timeout: 5000});
  aus.alleFenster = true;
  await ctx.close();
}
aus.fehler = fehler;
await b.close();
dienst.close();
console.log(JSON.stringify(aus));
