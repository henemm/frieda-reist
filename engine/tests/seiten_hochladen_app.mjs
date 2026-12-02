// Oberfläche „Fotos im Chat hochladen“ (#583, Spec docs/specs/konnektor/bilder-583-chat-hochladen.md), aufgerufen von
// test_konnektor_app_583.py:
//   node seiten_hochladen_app.mjs <playwright-modul> <app.html> <structuredContent-json> <abgelaufener-link> <foto> <texte-json>
// Der Host ist nachgestellt nach der Spezifikation der MCP-Apps-Erweiterung (Stand 2026-01-26): Die Oberfläche läuft in
// einem iframe mit sandbox="allow-scripts" (undurchsichtiger Ursprung wie in den Clients), spricht JSON-RPC über
// postMessage, der Host beantwortet ui/initialize, schickt nach ui/notifications/initialized die Benachrichtigungen
// ui/notifications/tool-input und ui/notifications/tool-result und merkt sich ui/notifications/size-changed.
// Gesendet wird echt an den lokalen Rückmeldedienst. Fälle: ok, abgelaufen, ohneLink, fremd (Nachricht aus einem
// Nachbar-iframe statt vom Elternfenster), schmal (360 px). Ausgabe: eine JSON-Zeile {fehler, aus}.
import fs from "node:fs";

const [, , modul, appDatei, scJson, abgelaufenLink, foto, texteJson] = process.argv;
const pw = await import(modul);
const b = await pw[process.env.RH_BROWSER || "chromium"].launch();
const APP = fs.readFileSync(appDatei, "utf-8");
const SC = JSON.parse(scJson);
const T = JSON.parse(texteJson);
const fehler = [];
const leise = ms => new Promise(r => setTimeout(r, ms));

const HOST = `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<style>html,body{margin:0;padding:0}iframe{border:0;width:100%;height:600px;display:block}</style></head><body></body></html>`;

// Im Host-Fenster: iframe anlegen, Handschlag, Ergebnis schicken. fall.sc === null: kein tool-result vom Host.
function hostStarten({app, sc, fremdSc}) {
  window.__host = {initialisiert: false, hoehen: [], nachrichten: []};
  const f = document.createElement("iframe");
  f.setAttribute("sandbox", "allow-scripts");
  f.id = "app";
  document.body.appendChild(f);
  window.addEventListener("message", e => {
    if (e.source !== f.contentWindow) return;
    const m = e.data || {};
    window.__host.nachrichten.push(m.method || ("antwort:" + m.id));
    const an = x => f.contentWindow.postMessage(x, "*");
    if (m.method === "ui/initialize" && m.id !== undefined) {
      an({jsonrpc: "2.0", id: m.id, result: {protocolVersion: "2026-01-26", hostInfo: {name: "testhost", version: "1"},
          hostCapabilities: {}, hostContext: {theme: "light", displayMode: "inline"}}});
    } else if (m.method === "ui/notifications/initialized") {
      window.__host.initialisiert = true;
      an({jsonrpc: "2.0", method: "ui/notifications/tool-input", params: {arguments: {zu: "O-01"}}});
      if (sc !== null) {
        an({jsonrpc: "2.0", method: "ui/notifications/tool-result",
            params: {content: [{type: "text", text: "Link"}], ...(sc === undefined ? {} : {structuredContent: sc})}});
      }
    } else if (m.method === "ui/notifications/size-changed") {
      window.__host.hoehen.push((m.params || {}).height);
    } else if (m.id !== undefined && m.method) {
      an({jsonrpc: "2.0", id: m.id, result: {}});
    }
  });
  f.srcdoc = app;
  if (fremdSc) {   // Nachbar-iframe schickt ein gefälschtes Ergebnis direkt an die Oberfläche
    const n = document.createElement("iframe");
    n.setAttribute("sandbox", "allow-scripts");
    n.srcdoc = `<script>const sc=${JSON.stringify(fremdSc)};let i=0;const t=setInterval(()=>{` +
      `parent.frames[0].postMessage({jsonrpc:"2.0",method:"ui/notifications/tool-result",params:{content:[],structuredContent:sc}},"*");` +
      `parent.frames[0].postMessage({jsonrpc:"2.0",id:99,result:{protocolVersion:"2026-01-26",hostInfo:{name:"x",version:"1"},hostCapabilities:{},hostContext:{}}},"*");` +
      `if(++i>15)clearInterval(t)},100)</script>`;
    document.body.appendChild(n);
  }
}

// In der Oberfläche: gibt es eine benutzbare Dateiauswahl? (das Feld selbst darf versteckt sein, sein Umfeld nicht)
function auswahlDa() {
  return [...document.querySelectorAll("input[type=file]")].some(i => {
    if (i.disabled) return false;
    for (let e = i.parentElement; e; e = e.parentElement) {
      if (e.hidden || getComputedStyle(e).display === "none" || getComputedStyle(e).visibility === "hidden") return false;
    }
    return true;
  });
}

async function fall({sc, fremdSc, breite = 700, waehlen = false, warten = null}) {
  const ctx = await b.newContext({viewport: {width: breite, height: 900}});
  const p = await ctx.newPage();
  p.on("pageerror", e => fehler.push("pageerror: " + e));
  p.on("console", m => { if (/Content.Security.Policy|Refused to (load|execute)|Uncaught/i.test(m.text())) fehler.push("console: " + m.text()); });
  const gesendet = [];
  p.on("request", r => { if (/\/hochladen\//.test(r.url()) && r.method() === "POST") gesendet.push(r.url()); });
  await p.setContent(HOST);
  await p.evaluate(hostStarten, {app: APP, sc, fremdSc});
  const frame = await (await p.waitForSelector("#app")).contentFrame();
  const aus = {};
  try {
    await p.waitForFunction(() => window.__host.initialisiert, null, {timeout: 10000});
    aus.initialisiert = true;
  } catch {
    aus.initialisiert = false;
  }
  if (waehlen) {
    try {
      await frame.locator("input[type=file]").first().setInputFiles(foto, {timeout: 10000});
    } catch (e) {
      aus.waehlenFehler = String(e).slice(0, 300);
    }
  }
  if (warten) {
    try {
      await frame.waitForFunction(t => document.body.innerText.includes(t), warten, {timeout: 20000});
    } catch {
      /* Text kam nicht: der Test sieht es an aus.text */
    }
  } else {
    await leise(1500);
  }
  aus.text = await frame.evaluate(() => document.body.innerText);
  aus.auswahl = await frame.evaluate(auswahlDa);
  aus.gesendet = gesendet.length;
  aus.hinweisVorKnopf = await frame.evaluate(h => {
    const knopf = document.querySelector("input[type=file]");
    const kandidaten = [...document.querySelectorAll("p,div,section,li,span")].filter(e => e.textContent.includes(h.slice(0, 30)));
    const hinweis = kandidaten[kandidaten.length - 1];
    return !!(knopf && hinweis && (hinweis.compareDocumentPosition(knopf) & Node.DOCUMENT_POSITION_FOLLOWING));
  }, T.hinweis);
  aus.zeile = await frame.evaluate(() => [...document.querySelectorAll("li")].map(e => e.innerText).join("\n"));
  aus.ueberbreite = await frame.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1);
  const host = await p.evaluate(() => window.__host);
  aus.hoehe = Math.max(0, ...host.hoehen.filter(h => typeof h === "number"));
  aus.nachrichten = host.nachrichten;
  await ctx.close();
  return aus;
}

const aus = {};
try {
  aus.ok = await fall({sc: SC, waehlen: true, warten: T.fertig});
  aus.abgelaufen = await fall({sc: {...SC, link: abgelaufenLink}, waehlen: true, warten: T.abgelaufen});
  const {link: _weg, ...ohne} = SC;
  aus.ohneLink = await fall({sc: ohne, warten: T.keinLink});
  aus.fremd = await fall({sc: null, fremdSc: SC});
  aus.schmal = await fall({sc: SC, breite: 360});
} catch (e) {
  fehler.push("ablauf: " + String(e).slice(0, 500));
}
await b.close();
console.log(JSON.stringify({fehler, aus}));
