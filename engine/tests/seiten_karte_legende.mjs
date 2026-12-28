// Legende der Karten nach Arten am Telefon (ADR-0007 Schritt d, frieda-reist#296), aufgerufen von test_karte_legende.py.
// Aufruf: node seiten_karte_legende.mjs <playwright-modul> <basis-url> <breite>
// Misst an der Etappenkarte (Ebenenwahl nach Arten) und an der Karte eines Wissensabschnitts (Legende unter der Karte):
// Einträge mit Art-Namen, alles im Fenster, kein waagerechtes Scrollen, Ebene ausblenden und einblenden.
const [, , modul, basis, breite] = process.argv;
const pw = await import(modul);
const b = await pw[process.env.RH_BROWSER || "chromium"].launch();
const fehler = [], aus = {};
const ctx = await b.newContext({viewport: {width: Number(breite), height: 900}, serviceWorkers: "block", hasTouch: Number(breite) < 600, isMobile: Number(breite) < 600});
// Der Dienst antwortet ohne Daten: Ein Abbruch hieße „Ohne Netz“, und die Netzzeile (#777) läge dort, wohin Playwright den Knopf rollt
await ctx.route("**/api/**", r => r.fulfill({status: 404, contentType: "application/json", body: "{}"}));
const p = await ctx.newPage();
p.on("pageerror", e => fehler.push(String(e)));
const imFenster = (sel, ctxSel = "document") => p.evaluate(([s]) => [...document.querySelectorAll(s)].map(x => {
  const r = x.getBoundingClientRect();
  return {text: x.textContent.trim(), links: Math.round(r.left), rechts: Math.round(r.right), breit: Math.round(r.width), hoch: Math.round(r.height), innen: r.left >= -1 && r.right <= innerWidth + 1};
}), [sel]);
// Etappenkarte
await p.goto(basis + "#E-01");
await p.waitForSelector("html[data-geladen]", {state: "attached"});   // erst nach dem Neuzeichnen mit den Live-Daten zugreifen (#568)
await p.waitForSelector(".ekarte", {state: "attached"});
await p.locator(".ekarte").first().scrollIntoViewIfNeeded();   // gezeichnet wird erst, wenn die Karte im Bild ist
await p.waitForSelector(".ekarte .leaflet-marker-icon", {state: "attached"});
const marken = () => p.evaluate(() => document.querySelectorAll(".ekarte .rh-pw").length);
aus.etappe = {markenVorher: await marken(), schalter: await imFenster(".ekarte .leaflet-control-layers-toggle")};
// Erst messen, wenn die Liste aufgeklappt und ausgelegt ist (#369): auf langsamen Läufern haben die Zeilen sonst Breite 0, und
// Leaflet klappt die Liste auf Touch-Geräten manchmal gleich wieder zu. Darum liefert die Wartebedingung die Messung selbst:
// Prüfung und Messwerte stammen aus demselben Augenblick. Zeigt die Seite keine Ebenen, läuft die Zeitgrenze ab, und die
// Messung danach zeigt es wie bisher.
let schnappschuss = null;
for (let versuch = 0; versuch < 4 && !schnappschuss; versuch++) {
  // Klick nur, solange die Liste zu ist: ein Klick auf eine offene Liste würde sie wieder zuklappen; Leaflet ignoriert Klicks
  // kurz nach dem Aufklappen (_expandSafely) und auf langsamen Läufern geht der erste Klick ins Leere.
  if (!await p.evaluate(() => !!document.querySelector(".ekarte .leaflet-control-layers-expanded")))
    await p.locator(".ekarte .leaflet-control-layers-toggle").first().click();
  try {
    schnappschuss = await (await p.waitForFunction(() => {
      const zeilen = [...document.querySelectorAll(".ekarte .leaflet-control-layers-list label")];
      if (!document.querySelector(".ekarte .leaflet-control-layers-expanded") || !zeilen.length) return false;
      const werte = zeilen.map(x => {
        const r = x.getBoundingClientRect();
        return {text: x.textContent.trim(), links: Math.round(r.left), rechts: Math.round(r.right), breit: Math.round(r.width), hoch: Math.round(r.height), innen: r.left >= -1 && r.right <= innerWidth + 1};
      });
      return werte.every(w => w.breit > 0 && w.hoch > 0) ? werte : false;
    }, null, {timeout: 2000})).jsonValue();
  } catch (e) { /* Zeitgrenze: nächster Versuch, am Ende weiter wie bisher */ }
}
aus.etappe.ebenen = schnappschuss || await imFenster(".ekarte .leaflet-control-layers-list label");
if (aus.etappe.ebenen.length) {
  // Leaflet klappt die Ebenenwahl beim Verlassen mit der Maus zu; Playwright rollt vor dem Klick, darum schaltet das DOM selbst
  // Leaflet ignoriert Klicks kurz nach dem Aufklappen (Control.Layers._expandSafely): auf langsamen Läufern erst warten, dann klicken, bis das
  // Häkchen umspringt, und auf die Änderung der Punkte warten; die Diagnose steht in der Fehlermeldung des Tests
  const schalten = async () => {
    const vor = await marken();
    let d;
    for (let versuch = 1; versuch <= 4; versuch++) {
      await p.waitForTimeout(300);
      d = await p.evaluate(() => { const i = document.querySelector(".ekarte .leaflet-control-layers-list input"), war = i.checked; i.click();
        return {war, angehakt: i.checked, aufgeklappt: i.closest(".leaflet-control-layers").className.includes("expanded"), eingaben: document.querySelectorAll(".ekarte .leaflet-control-layers-selector").length}; });
      d.versuch = versuch;
      if (d.angehakt !== d.war) break;
    }
    await p.waitForFunction(v => document.querySelectorAll(".ekarte .rh-pw").length !== v, vor, {timeout: 5000}).catch(() => {});
    return d;
  };
  aus.etappe.diagnose = [await schalten()];
  aus.etappe.markenAus = await marken();
  aus.etappe.diagnose.push(await schalten());
  aus.etappe.markenWieder = await marken();
}
aus.etappe.waagerecht = await p.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
// Karte eines Wissensabschnitts
const bloecke = await p.evaluate(() => Object.keys(D.wissen_karte ? D.wissen_karte.punkte : {}));
aus.bloecke = bloecke;
if (bloecke.length) {
  await p.goto(basis + "#" + bloecke[0].split(".")[0]);
  await p.waitForSelector(".wkarte", {state: "attached"});
  await p.locator(".wkarte").first().scrollIntoViewIfNeeded();
  await p.waitForSelector(".wkarte .legende span", {state: "attached"});
  aus.wissen = {legende: await imFenster(".wkarte .legende span"), waagerecht: await p.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1)};
}
await ctx.close();
await b.close();
console.log(JSON.stringify({fehler, aus}));
