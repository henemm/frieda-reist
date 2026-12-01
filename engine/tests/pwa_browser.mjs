// Browser-Prüfung der Offline-Fähigkeit (Issue #6), aufgerufen von test_pwa.py.
// Aufruf: node pwa_browser.mjs <playwright-modul> <basis-url> <web-ordner der Reise>
// Prüft: Vorab-Speicher vollständig, Lesen ohne Netz (Seite und Bild), Update-Hinweis und
// Übernahme, verworfenes Update bei fehlender Datei.
import fs from "node:fs";
import path from "node:path";

const [, , modul, basis, ordner] = process.argv;
const pw = await import(modul);
const b = await pw[process.env.RH_BROWSER || "chromium"].launch();
const ctx = await b.newContext();
const p = await ctx.newPage();
const fehler = [];
p.on("pageerror", e => fehler.push(String(e)));
const ergebnis = {};

const swVersion = () => p.evaluate(() => new Promise(r => {
  const c = new MessageChannel(); c.port1.onmessage = e => r(e.data);
  navigator.serviceWorker.controller.postMessage({typ: "version"}, [c.port2]);
}));
const swDatei = path.join(ordner, "sw.js");
const swText = fs.readFileSync(swDatei, "utf8");
const liste = JSON.parse(/const DATEIEN = (\[.*\]);/.exec(swText)[1]);
const neueVersion = (v) => fs.writeFileSync(swDatei, swText.replace(/const VERSION = "[^"]*"/, `const VERSION = "${v}"`));

await p.goto(basis);
await p.evaluate(() => navigator.serviceWorker.ready);
await p.waitForFunction(() => navigator.serviceWorker.controller !== null, null, {timeout: 15000});
ergebnis.version1 = await swVersion();
ergebnis.gespeichert = await p.evaluate(async () => {
  const n = (await caches.keys()).filter(k => k.startsWith("rh:"));
  return n.length === 1 ? (await (await caches.open(n[0])).keys()).length : -n.length;
});
ergebnis.erwartet = liste.length;

// Ohne Netz neu laden. Der Testserver antwortet nicht mehr (wie ein Funkloch); Chromium meldet
// zusätzlich „offline“ an die Seite. WebKit kann setOffline nicht mit Service Worker kombinieren.
const chromium = (process.env.RH_BROWSER || "chromium") === "chromium";
await fetch(new URL("/__netz/aus", basis));
if (chromium) await ctx.setOffline(true);
await p.reload();
await p.waitForSelector("#titel:not(:empty)");
ergebnis.offlineTitel = await p.textContent("#titel");
ergebnis.offlineHinweis = chromium ? await p.isVisible("#offline") : null;
const bild = liste.find(f => f.startsWith("medien/"));
ergebnis.offlineBild = bild ? await p.evaluate(src => new Promise(r => {
  const i = new Image(); i.onload = () => r(i.naturalWidth > 0); i.onerror = () => r(false); i.src = src;
}), bild) : null;
if (chromium) await ctx.setOffline(false);
await fetch(new URL("/__netz/an", basis));

// Update mit fehlender Datei: alte Version bleibt, kein Hinweis.
// Gewartet wird auf Zustände, nicht auf eine feste Zeit (#154): Bis 31.10.2026 kam die Datei nach 1,5 s zurück. War
// die Installation von „kaputt“ unter Last dann noch nicht fertig, gelang sie doch, und „kaputt“ übernahm beim Tippen
// statt „neu“. Jetzt bleibt die Datei bis zum Schluss weg; das ordentliche Update braucht sie nicht, unveränderte
// Dateien kommen aus dem alten Speicher (#64).
const leise = ms => new Promise(r => setTimeout(r, ms));
const keinerInstalliert = async () => {
  for (let i = 0; i < 150; i++) {
    if (await p.evaluate(async () => {
      const r = await navigator.serviceWorker.getRegistration();
      return !r.installing && !r.waiting;
    })) return true;
    await leise(100);
  }
  return false;
};
const fehlend = bild ? path.join(ordner, bild) : null;
if (bild) {
  fs.renameSync(fehlend, fehlend + ".weg");
  // Hash ändern, damit die Datei geladen werden muss (unveränderte übernimmt der Worker aus dem alten Speicher)
  fs.writeFileSync(swDatei, swText.replace(/const VERSION = "[^"]*"/, 'const VERSION = "kaputt"').replace(`"${bild}": "`, `"${bild}": "x`));
  await fetch(new URL("/__log/leeren", basis));
  await p.evaluate(() => navigator.serviceWorker.getRegistration().then(r => r.update()).catch(() => {}));
  // Der Versuch hat die fehlende Datei angefragt (Protokoll des Testservers), danach ist er entschieden
  for (let i = 0; i < 150; i++) {
    const log = await (await fetch(new URL("/__log/zeigen", basis))).json();
    if ((ergebnis.kaputtVersucht = log.some(x => x.endsWith("/" + bild)))) break;
    await leise(100);
  }
  fs.writeFileSync(swDatei, swText);   // nichts mehr, was der Browser noch einmal versuchen könnte
  ergebnis.kaputtEntschieden = await keinerInstalliert();
  ergebnis.kaputtHinweis = await p.isVisible("#neu");
  ergebnis.kaputtVersion = await swVersion();
}

// Ordentliches Update: Hinweis erscheint, Tippen übernimmt und lädt neu. Unveränderte Dateien
// kommen aus dem alten Speicher: außer sw.js geht keine Anfrage an den Server (Issue #64).
await fetch(new URL("/__log/leeren", basis));
neueVersion("neu");
await p.evaluate(() => navigator.serviceWorker.getRegistration().then(r => r.update()));
await p.waitForSelector("#neu:not([hidden])", {timeout: 15000});
ergebnis.updateHinweis = true;
ergebnis.wartet = await p.evaluate(async () => {   // wer beim Tippen übernimmt
  const w = (await navigator.serviceWorker.getRegistration()).waiting;
  const c = new MessageChannel();
  return w && new Promise(r => { c.port1.onmessage = e => r(e.data); w.postMessage({typ: "version"}, [c.port2]); });
});
ergebnis.geladenBeimInstallieren = await (await fetch(new URL("/__log/zeigen", basis))).json();
await Promise.all([p.waitForEvent("load"), p.click("#neuLaden")]);
await p.waitForFunction(() => navigator.serviceWorker.controller !== null);
ergebnis.version2 = await swVersion();
ergebnis.speicherNachUpdate = await p.evaluate(async () => (await caches.keys()).filter(k => k.startsWith("rh:")).length);
ergebnis.geladenBeimUpdate = await (await fetch(new URL("/__log/zeigen", basis))).json();

// Manuelles Update im Fuß (Product Owner 1.11.2026): „Auf Neueres prüfen“ fragt den Server; liegt dort ein neuer Stand,
// heißt der Knopf „Jetzt aktualisieren“ und übernimmt ihn.
// #705: Gezielt die Lage aus der CI: Eine Prüfung läuft schon (wie die des Browsers nach dem Laden) und hat den alten Stand
// gelesen, ihre Antwort hält der Testserver zurück. Erst dann kommt der neue Stand, und erst dann wird getippt. Der Browser
// legt den Klick mit der laufenden Prüfung zusammen; die Seite muss trotzdem den neuen Stand finden.
const swAnfragen = async () => (await (await fetch(new URL("/__log/zeigen", basis))).json()).filter(x => x.endsWith("/sw.js")).length;
await fetch(new URL("/__log/leeren", basis));
await fetch(new URL("/__verz/3000", basis));
await p.evaluate(() => { navigator.serviceWorker.getRegistration().then(r => r.update()).catch(() => {}); });
for (let i = 0; i < 150 && !(ergebnis.zusammengelegtVersucht = (await swAnfragen()) > 0); i++) await leise(100);
neueVersion("neu2");
await fetch(new URL("/__verz/0", basis));
await p.click("[data-release-pruefen]");
await p.waitForSelector('[data-release-knopf="aktualisieren"]', {timeout: 30000});
ergebnis.fussBereit = await p.textContent("#release .fuss-stand");
await Promise.all([p.waitForEvent("load"), p.click('[data-release-knopf="aktualisieren"]')]);
await p.waitForFunction(() => navigator.serviceWorker.controller !== null);
ergebnis.version3 = await swVersion();

// Push (Issue #21): der Worker zeigt eine Nachricht mit Titel, Text, Link und Kennung der Reise. Chromium stellt sie über
// das Protokoll der Entwicklerwerkzeuge zu (ein echter Push-Dienst ist im Test nicht erreichbar). Benachrichtigungen
// erlaubt der Browser ohne Fenster nie; der Test fängt darum showNotification im Worker ab und liest, was gezeigt würde.
if (chromium) {
  const worker = ctx.serviceWorkers().filter(w => w.url().startsWith(basis)).pop();   // der zuletzt gestartete, nicht der ersetzte
  await worker.evaluate(() => {
    self.GEZEIGT = [];
    ServiceWorkerRegistration.prototype.showNotification = function (titel, o) { self.GEZEIGT.push({titel, ...o}); return Promise.resolve(); };
  });
  const cdp = await ctx.newCDPSession(p);
  const regs = [];
  cdp.on("ServiceWorker.workerRegistrationUpdated", e => regs.push(...e.registrations));
  await cdp.send("ServiceWorker.enable");
  for (let i = 0; i < 50 && !regs.some(r => r.scopeURL === basis && !r.isDeleted); i++) await leise(100);
  const reg = regs.find(r => r.scopeURL === basis && !r.isDeleted);
  // Neue Push-Adressen tragen #zu-tun; bereits versandte mit #offen (bis #215) zeigt der Worker genauso (die Seite leitet um)
  for (const [n, url] of [[1, basis + "#zu-tun"], [2, basis + "#offen"]]) {
    await cdp.send("ServiceWorker.deliverPushMessage", {origin: new URL(basis).origin, registrationId: reg.registrationId,
      data: JSON.stringify({titel: "Testreise", text: "Neue Aufgabe für dich", url, tag: "frieda-test"})});
    for (let i = 0; i < 50; i++) {
      ergebnis.push = await worker.evaluate(() => self.GEZEIGT.map(n => ({titel: n.titel, text: n.body, url: n.data && n.data.url, tag: n.tag})));
      if (ergebnis.push.length >= n) break;
      await leise(100);
    }
  }
}
// #705: Wie oft „Auf Neueres prüfen“ den Server fragt. Die Prüfung ist zu Ende, wenn der Fuß weder „prüfe“ noch „lädt“ zeigt.
// Den Vergleich auf GitHub (die Seite fragt ihn, wenn der Server nichts Neues hat) schaltet der Test ab: Playwright fängt die
// Anfrage in WebKit nicht ab, sie ginge sonst nach außen. Ohne ihn meldet die Seite „Server aktuell“.
await p.evaluate(() => { RELEASE.github = ""; });
const pruefenZaehlen = async () => {
  await fetch(new URL("/__log/leeren", basis));
  await p.click("[data-release-pruefen]");
  await p.waitForFunction(() => RELEASE_STAND && !["seite.rahmen.release.pruefe", "seite.rahmen.release.laedt"].includes(RELEASE_STAND.schluessel),
    null, {timeout: 30000});
  return {schluessel: await p.evaluate(() => RELEASE_STAND.schluessel), swAnfragen: await swAnfragen()};
};
// Kein neuer Stand: genau eine Wiederholung, keine Schleife
await keinerInstalliert();
ergebnis.keinNeuerStand = {...await pruefenZaehlen(),
  installiert: await p.evaluate(async () => { const r = await navigator.serviceWorker.getRegistration(); return !!(r.installing || r.waiting); }),
  knopf: await p.isVisible('[data-release-knopf="aktualisieren"]')};
// Offline (nur Chromium, siehe oben): keine Prüfung
if (chromium) {
  await ctx.setOffline(true);
  ergebnis.offlinePruefen = await pruefenZaehlen();
  await ctx.setOffline(false);
}
// Die erste Prüfung findet den neuen Stand: keine zweite
neueVersion("neu3");
await fetch(new URL("/__log/leeren", basis));
await p.click("[data-release-pruefen]");
ergebnis.neuerStandEinmal = {knopf: await p.waitForSelector('[data-release-knopf="aktualisieren"]', {timeout: 30000}).then(() => true, () => false),
  swAnfragen: await swAnfragen()};

ergebnis.basis = basis;
ergebnis.fehler = fehler;
console.log(JSON.stringify(ergebnis));
await b.close();
