// Browser-Prüfung der Installationshilfe (#783, PWA-24), aufgerufen von test_installieren.py.
// Aufruf: node installieren_browser.mjs <playwright-modul> <basis-url> <web-ordner der Reise>
// Prüft die Karte „Frieda als App“ der Reiseseite: iPhone (Safari), Android mit und ohne Installationsangebot, einmal wegtippen
// und neu laden, installierte App, wartende neue Version, offenes Fenster und ungespeicherte Eingabe, schmales Handy.
import fs from "node:fs";
import path from "node:path";

const [, , modul, basis, ordner] = process.argv;
const pw = await import(modul);
const art = process.env.RH_BROWSER || "chromium";
const b = await pw[art].launch();
const fehler = [], e = {};
const IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1";
const ANDROID = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Mobile Safari/537.36";
const leise = ms => new Promise(r => setTimeout(r, ms));

async function neu(opt = {}, init = null) {
  const ctx = await b.newContext({locale: "de-DE", viewport: {width: 390, height: 780}, hasTouch: true, isMobile: art === "chromium",
    ...opt});
  if (init) await ctx.addInitScript(init);
  const p = await ctx.newPage();
  p.on("pageerror", x => fehler.push(String(x)));
  await p.goto(basis);
  await p.waitForSelector("#titel:not(:empty)");
  await p.evaluate(() => navigator.serviceWorker.ready);
  return {ctx, p};
}
const angebot = p => p.evaluate(() => {
  const a = new Event("beforeinstallprompt");
  a.prompt = () => { window.__prompt = (window.__prompt || 0) + 1; return Promise.resolve(); };
  a.userChoice = Promise.resolve({outcome: "accepted"});
  window.dispatchEvent(a);
});
const karte = async p => {   // sichtbar nur mit Inhalt; sonst null
  await leise(1500);
  return p.evaluate(() => {
    const k = document.querySelector("#installieren");
    if (!k || k.hidden || !k.getClientRects().length) return null;
    const r = k.getBoundingClientRect(), l = document.querySelector(".leiste").getBoundingClientRect();
    return {titel: k.querySelector("strong").textContent, text: k.querySelector("p").textContent,
      knoepfe: [...k.querySelectorAll("button")].filter(x => x.getClientRects().length).map(x => x.textContent),
      ueberLeiste: r.bottom <= l.top + 1, imBild: r.left >= 0 && r.right <= innerWidth && r.top >= 0, rolle: k.getAttribute("role")};
  });
};

// 1. iPhone (Safari): Karte mit „Teilen“-Weg und „Verstanden“; weggetippt, kommt sie nie wieder
{
  const {ctx, p} = await neu({userAgent: IPHONE});
  e.iphone = await karte(p);
  await p.click("#installieren button:visible");
  e.iphoneNachTipp = await karte(p);
  e.merker = await p.evaluate(() => localStorage.getItem("rh-installhinweis"));
  await p.reload(); await p.waitForSelector("#titel:not(:empty)");
  e.iphoneNeuGeladen = await karte(p);
  await ctx.close();
}
// 2. Android mit Installationsangebot: „Installieren“ und „Später“; beides blendet für immer aus
{
  const {ctx, p} = await neu({userAgent: ANDROID});
  e.androidOhneAngebot = await karte(p);
  await angebot(p);
  e.android = await karte(p);
  await p.click("#installieren >> text=Installieren");
  e.prompt = await p.evaluate(() => window.__prompt || 0);
  e.androidNachInstall = await karte(p);
  await ctx.close();
}
{
  const {ctx, p} = await neu({userAgent: ANDROID});
  await angebot(p);
  await karte(p);
  await p.click("#installieren >> text=Später");
  e.androidSpaeter = await karte(p);
  await p.reload(); await p.waitForSelector("#titel:not(:empty)");
  await angebot(p);
  e.androidNeuGeladen = await karte(p);
  await ctx.close();
}
// 3. Installierte App: keine Karte
{
  const {ctx, p} = await neu({userAgent: IPHONE}, () => Object.defineProperty(navigator, "standalone", {get: () => true}));
  e.alsApp = await karte(p);
  await ctx.close();
}
// 4. Ungespeicherte Eingabe und offenes Fenster: keine Karte, danach kommt sie
{
  const {ctx, p} = await neu({userAgent: IPHONE});
  await p.evaluate(() => {
    const t = document.createElement("textarea"); t.id = "probe"; document.body.append(t);
    t.value = "Entwurf"; t.dispatchEvent(new Event("input", {bubbles: true}));
  });
  e.mitEingabe = await karte(p);
  await p.evaluate(() => { const t = document.getElementById("probe"); t.value = ""; t.dispatchEvent(new Event("input", {bubbles: true})); });
  e.eingabeWeg = await karte(p);
  await p.evaluate(() => { const d = document.createElement("dialog"); d.id = "probeD"; d.textContent = "x"; document.body.append(d); d.showModal(); });
  e.mitFenster = await karte(p);
  await p.evaluate(() => document.getElementById("probeD").close());
  e.fensterZu = await karte(p);
  await ctx.close();
}
// 5. Neue Version wartet: der Versionshinweis hat Vorrang, die Karte kommt nie zugleich
{
  const swDatei = path.join(ordner, "sw.js"), swText = fs.readFileSync(swDatei, "utf8");
  const {ctx, p} = await neu({userAgent: IPHONE});
  fs.writeFileSync(swDatei, swText.replace(/const VERSION = "[^"]*"/, 'const VERSION = "installhinweis-neu"'));
  await p.evaluate(() => navigator.serviceWorker.getRegistration().then(r => r.update()));
  await p.waitForSelector("#neu:not([hidden])", {timeout: 15000});
  const zugleich = [];
  for (let i = 0; i < 6; i++) {
    zugleich.push(await p.evaluate(() => !document.querySelector("#neu").hidden && !document.querySelector("#installieren").hidden));
    await leise(300);
  }
  e.zugleich = zugleich.some(Boolean);
  e.mitVersion = await karte(p);
  fs.writeFileSync(swDatei, swText);
  await ctx.close();
}
// 6. Schmales Handy: die Karte passt ins Bild und über die Leiste
{
  const {ctx, p} = await neu({userAgent: IPHONE, viewport: {width: 320, height: 568}});
  e.schmal = await karte(p);
  await ctx.close();
}
e.fehler = fehler;
await b.close();
console.log(JSON.stringify(e));
