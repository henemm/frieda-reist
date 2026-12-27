// Vorschau „Was ist neu“ (#769): fotografiert die gebaute Beispielreise mit eingesetzten Entwürfen (hell, 390 px).
// Aufruf: node entwurf.mjs <playwright-modul> <ordner der gebauten Reise> <zielordner>
import http from "node:http"; import fs from "node:fs"; import path from "node:path";
const [, , modul, ordner, ziel] = process.argv;
const { chromium } = (await import(modul)).default ?? await import(modul);
const typ = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp", ".woff2": "font/woff2"};
const s = http.createServer((q, a) => {
  const f = path.join(ordner, decodeURIComponent(new URL(q.url, "http://x").pathname).replace(/\/$/, "/index.html"));
  if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) return a.writeHead(404).end();
  a.writeHead(200, {"Content-Type": typ[path.extname(f)] || "application/octet-stream"}).end(fs.readFileSync(f));
}).listen(0, "127.0.0.1");
await new Promise(r => s.once("listening", r));
const b = await chromium.launch();
const NEU = [
  ["24. November", "Fotos groß ansehen", "Tippe auf ein Foto. Dann kannst du wischen und zoomen."],
  ["23. November", "Mehr Überblick", "Einzelheiten starten zugeklappt. Tippe auf eine Überschrift, um sie zu öffnen."],
  ["21. November", "Eigene Fotos hinzufügen", "Tippe bei einer Unterkunft, einer Strecke oder einem Ort auf „+ Foto hinzufügen“."],
];
const STIL = `.hinweis button,.hinweis span{white-space:nowrap}
 .hinweis button.leise{background:none;color:var(--acc);padding:6px 4px;text-decoration:underline;text-underline-offset:2px}
 .neues{list-style:none;margin:0 0 14px;padding:0}.pico .neues li,.neues li{list-style:none!important;margin:0;padding:10px 0;border-top:1px solid var(--line)}.neues li:first-child{border-top:0;padding-top:0}
 .neues .wann{display:block;font-size:var(--t-etikett);color:var(--mut)}.neues b{display:block}
 .kurz{margin:0 0 10px;padding-left:1.2rem}.kurz li{margin:0 0 4px}
 .blatt .mehr{background:none;border:0;color:var(--acc);padding:0;min-height:44px;text-decoration:underline;text-underline-offset:2px}`;
async function bild(name, tun, arg) {
  const c = await b.newContext({viewport: {width: 390, height: 844}, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: "light", locale: "de-DE", serviceWorkers: "block"});
  const p = await c.newPage();
  await p.goto(`http://127.0.0.1:${s.address().port}/`); await p.waitForTimeout(900);
  await p.addStyleTag({content: STIL});
  await p.evaluate(tun, arg); await p.waitForTimeout(400);
  await p.screenshot({path: path.join(ziel, name + ".jpg"), type: "jpeg", quality: 80}); await c.close();
}
await bild("heute", () => { document.querySelector("#neu").hidden = false; });
await bild("a-hinweis", () => { const n = document.querySelector("#neu"); n.hidden = false;
  n.querySelector("span").textContent = "Neue Version.";
  const k = document.createElement("button"); k.type = "button"; k.className = "leise"; k.textContent = "Was ist neu?"; n.querySelector("#neuLaden").before(k); });
await bild("a-blatt", NEU => { const n = document.querySelector("#neu"); n.hidden = true;
  const ul = `<ul class="neues">${NEU.map(([w, t, x]) => `<li><span class="wann">${w}</span><b>${t}</b>${x}</li>`).join("")}</ul>`;
  const d = document.createElement("div"); d.innerHTML = ul;
  const k = (t, c) => { const e = document.createElement("button"); e.type = "button"; if (c) e.className = c; e.textContent = t; return e; };
  blatt("Was ist neu", d.firstElementChild, [k("Später", "secondary"), k("Aktualisieren")]); document.querySelector("dialog.blatt").classList.add("pico"); document.activeElement.blur(); }, NEU);
await bild("a-fuss", () => { const st = document.querySelector("#release .fuss-stand"), k = document.createElement("button");
  k.type = "button"; k.textContent = "Was ist neu?"; st.before(" ", k); window.scrollTo(0, document.body.scrollHeight); });
await bild("b-blatt", NEU => { document.querySelector("#neu").hidden = true;
  const d = document.createElement("div");
  d.innerHTML = `<p>3 Neuerungen auf einmal:</p><ul class="kurz">${NEU.map(([, t]) => `<li>${t}</li>`).join("")}</ul><button type="button" class="mehr">Mehr erfahren</button>`;
  const k = (t, c) => { const e = document.createElement("button"); e.type = "button"; if (c) e.className = c; e.textContent = t; return e; };
  blatt("Eine neue Version ist da", d, [k("Später", "secondary"), k("Aktualisieren")]); document.querySelector("dialog.blatt").classList.add("pico"); document.activeElement.blur(); }, NEU);
// Übersicht
const u = await (await b.newContext({viewport: {width: 1800, height: 100}, colorScheme: "light", deviceScaleFactor: 1.5})).newPage();
const kachel = (n, t, x) => `<figure><figcaption><b>${t}</b><br>${x}</figcaption><img src="${n}.jpg"></figure>`;
const html = `<!DOCTYPE html><html lang="de"><meta charset="utf-8"><title>Was ist neu – Vorschau #769</title><style>
 body{margin:0;padding:28px;background:#fff;color:#1d2420;font:17px/1.4 "Source Sans 3","Segoe UI",Roboto,sans-serif}
 h2{margin:0 0 4px;font-size:22px}section{display:inline-block;vertical-align:top;margin-right:34px;margin-bottom:30px}
 .r{display:flex;gap:18px}figure{margin:0;width:300px}figcaption{min-height:76px;font-size:16px}img{width:300px;border:1px solid #cdd3cc;border-radius:22px;display:block}</style>
 <div class="r" style="gap:44px"><section><h2>Heute</h2><div class="r">${kachel("heute", "Hinweis", "sagt nicht, was neu ist")}</div></section>
 <section><h2>Entwurf A: Nachlesen auf Tippen</h2><div class="r">${kachel("a-hinweis", "1. Hinweis", "bleibt klein, neu ist „Was ist neu?“")}${kachel("a-blatt", "2. Nach dem Tippen", "alles seit deinem letzten Stand")}${kachel("a-fuss", "3. Später", "jederzeit im Fuß der Seite")}</div></section>
 <section><h2>Entwurf B: wie Kotoba-Line</h2><div class="r">${kachel("b-blatt", "Öffnet sich von selbst", "über der Seite, bis man antwortet")}</div></section></div></html>`;
fs.writeFileSync(path.join(ziel, "vorschau.html"), html);
await u.goto("file://" + path.join(path.resolve(ziel), "vorschau.html")); await u.waitForTimeout(300); await u.screenshot({path: path.join(ziel, "vorschau.png"), fullPage: true});
await b.close(); s.close();
