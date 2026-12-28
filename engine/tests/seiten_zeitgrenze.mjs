// Zeitgrenzen und Kennungen der Seiten (#776, Spec docs/specs/fast/fix-776-zeitgrenze.md), aufgerufen von test_zeitgrenze_776.py.
// Aufruf: node seiten_zeitgrenze.mjs <playwright-modul> <angaben-json> <ablauf>
//   angaben: {web, app, link, konto, fotos: [a, b], pdf, sc}  (web: Ordner mit beispiel/, die übrigen: fertige HTML-Dateien
//   bzw. Skript, sc: structuredContent der Hochladeseite der App ohne link)
// Ein kleiner Dienst liefert die Seiten aus und stellt api/… nach. Je Anfrage bestimmt der Ablauf, wie er antwortet:
//   ok      sofort und vollständig          kopf    nur der Kopf (201/200), der Inhalt kommt nie
//   nie     gar nicht                       warten  gar nicht, bis der Ablauf antworte() ruft
// Die Uhr der Seite ist vorgestellt (Playwright clock): vor(ms) lässt fällige Zeitgeber laufen. Die Zeitgrenze der Seite muss
// darum an setTimeout hängen; AbortSignal.timeout folgt der vorgestellten Uhr nicht.
// Ausgabe: eine JSON-Zeile {…Beobachtungen…, abbruch?: Meldung, fehler?: […]}; bewertet wird in Python.
import fs from "node:fs";
import http from "node:http";
import path from "node:path";

const [, , modul, angabenJson, nur] = process.argv;
const A = JSON.parse(angabenJson);
const pw = await import(modul);
const b = await pw[process.env.RH_BROWSER || "chromium"].launch();
const leise = ms => new Promise(r => setTimeout(r, ms));
const TYP = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
  ".json": "application/json", ".png": "image/png", ".webp": "image/webp", ".svg": "image/svg+xml", ".woff2": "font/woff2"};

// ---------- Dienst ----------
let anfragen = [], modus = () => "ok", nr = 0;
const ICH = {basis: "", meldungen: [], konto: {name: "Ida", email: "ida@beispiel.invalid", sprache: "de"},
  person: {name: "Ida", schluessel: "ida", rolle: "organisator"}};

function inhalt(e) {   // vollständige Antwort je Ort
  const zeit = "2026-12-01T10:00:00+00:00", d = e.json || {};
  if (e.methode === "GET") {
    if (e.ort === "ich") return [200, ICH];
    if (e.ort === "brett") return [200, {wuensche: []}];
    if (e.ort === "packliste") return [200, {}];
    return ["rueckmeldungen", "aufgaben", "belege/"].includes(e.ort) ? [200, []] : [404, {}];
  }
  nr += 1;
  if (e.ort === "aufgaben") return [201, {id: "AG-" + (50 + nr), bezug: [], zustaendig: "", prioritaet: "normal", ab: "", frist: "", notiz: "",
    status: "offen", ...d, erstellt: zeit, erstellt_von: "Ida", geaendert: zeit, erledigt: "", verlauf: [{zeit, wer: "Ida", was: "angelegt"}]}];
  if (e.ort === "rueckmeldungen") return [201, {...d, id: "R-20261201-100000-" + (1000 + nr), erstellt: zeit, status: "neu", kommentar: ""}];
  if (e.ort === "bilder") return [201, {ok: true, id: "BI-" + (100 + nr)}];
  if (e.ort === "status") return [200, {ok: true, status: d.status}];
  if (e.ort === "hochladen") return [201, {ok: true, id: "BI-" + (100 + nr), rest: 5}];
  return [200, {ok: true}];
}
const dienst = http.createServer((q, a) => {
  const pfad = decodeURIComponent(q.url.split("?")[0]);
  const datei = (f, typ) => { a.writeHead(200, {"Content-Type": typ || TYP[path.extname(f)] || "application/octet-stream"}); a.end(fs.readFileSync(f)); };
  if (q.method === "OPTIONS") {
    a.writeHead(204, {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "POST", "Access-Control-Allow-Headers": "Content-Type, X-Frieda-Kennung"});
    return a.end();
  }
  const api = /\/api\/(.*)$/.exec(pfad), link = pfad === "/hochladen/x", konto = pfad === "/konto";
  if (q.method === "GET" && link) return datei(A.link);
  if (q.method === "GET" && konto) return datei(A.konto);
  if (q.method === "GET" && !api) {
    const f = path.join(A.web, pfad.endsWith("/") ? pfad + "index.html" : pfad);
    if (fs.existsSync(f) && fs.statSync(f).isFile()) return datei(f);
    a.writeHead(404); return a.end();
  }
  const stuecke = [];
  q.on("data", s => stuecke.push(s));
  q.on("end", () => {
    const body = Buffer.concat(stuecke), e = {methode: q.method, ort: link ? "hochladen" : konto ? "konto" : api ? api[1] : pfad,
      kennung: q.headers["x-frieda-kennung"] || null, laenge: body.length, text: body.length < 5000 ? body.toString() : "",
      beantwortet: false, abgebrochen: false};
    try { e.json = JSON.parse(e.text); } catch (x) { e.json = null; }
    const kopf = {"Content-Type": "application/json", ...(link ? {"Access-Control-Allow-Origin": "*"} : {})};
    e.antworte = () => { const [code, o] = inhalt(e); e.beantwortet = true; a.writeHead(code, kopf); a.end(JSON.stringify(o)); };
    a.on("close", () => { if (!e.beantwortet) e.abgebrochen = true; });
    anfragen.push(e);
    const m = modus(e);
    if (m === "ok") e.antworte();
    else if (m === "kopf") { a.writeHead(e.methode === "POST" ? 201 : 200, kopf); a.flushHeaders(); }
  });
});
await new Promise(r => dienst.listen(0, "127.0.0.1", r));
const basis = `http://127.0.0.1:${dienst.address().port}`;
ICH.basis = basis;

// ---------- Hilfen ----------
const kurz = e => ({kennung: e.kennung, laenge: e.laenge, abgebrochen: e.abgebrochen, beantwortet: e.beantwortet});
const an = (ort, methode = "POST") => anfragen.filter(e => e.ort === ort && e.methode === methode);
async function bis(bedingung, ms = 3000) {   // echte Zeit; true, sobald die Bedingung gilt
  for (let i = 0; i < ms / 50; i++) { if (await bedingung()) return true; await leise(50); }
  return false;
}
async function kontext(vorher, worker = "block") {
  anfragen = []; modus = () => "ok";
  const ctx = await b.newContext({viewport: {width: 1000, height: 900}, serviceWorkers: worker});
  const p = await ctx.newPage();
  p.setDefaultTimeout(4000);
  p.fehler = [];
  // WebKit meldet eine beim Verlassen der Seite abgebrochene Anfrage als „access control checks“; das ist kein Fehler der Seite
  p.on("pageerror", e => { if (!/due to access control checks/.test(String(e))) p.fehler.push(String(e)); });
  p.on("dialog", d => d.accept());
  await ctx.route("**/api/release-vergleich*", () => {});   // GitHub antwortet nie
  await p.clock.install();
  if (vorher) await vorher(p, ctx);
  return {ctx, p, vor: async ms => { await p.clock.fastForward(ms); await leise(250); }};
}
async function reise(hash = "") {
  const k = await kontext();
  k.laden = async () => { await k.p.goto(basis + "/beispiel/" + hash); await k.p.waitForSelector("html[data-geladen]", {state: "attached", timeout: 15000}); };
  await k.laden();
  return k;
}
const text = (p, wahl) => p.evaluate(w => [...document.querySelectorAll(w)].map(e => e.textContent).join(" ").trim(), wahl);
const gesperrt = (p, wahl) => p.locator(wahl).first().evaluate(e => e.disabled);
const nochmalKlicken = (p, wahl) => p.locator(wahl).first().click({force: true, timeout: 1000}).catch(() => {});
const nochmalWaehlen = (p, wahl, dateien) => p.locator(wahl).first().setInputFiles(dateien, {timeout: 700}).catch(() => {});

const aus = {};
async function ablauf(name, fn) {
  if (name !== nur) return;
  const o = aus[name] = {};
  let k = null;
  try { await fn(o, x => (k = x)); } catch (e) { o.abbruch = String(e).slice(0, 400); }
  if (k) { if (k.p.fehler.length) o.fehler = k.p.fehler; await k.ctx.close(); }
}

// ---------- Reiseseite: Aufgabe (AC-1, AC-6, AC-9) ----------
const TITEL = "Fahrplan prüfen (Beispiel)", AG = "#agForm button[type=submit]";
async function aufgabe(p, titel = TITEL) {
  await p.evaluate(() => { if (document.querySelector("#rm").open) document.querySelector("#rm").close(); agFormular("", [], ""); });
  await p.fill("#ag-titel", titel);
}
for (const art of ["nie", "kopf"]) await ablauf("aufgabe_" + art, async (o, merke) => {
  const k = merke(await reise()), {p, vor} = k;
  modus = e => e.methode === "POST" ? art : "ok";
  await aufgabe(p);
  const hinweis = await text(p, "#agMeldung");
  await p.click(AG);
  await bis(() => an("aufgaben").length);
  o.gesperrt = await gesperrt(p, AG);
  await nochmalKlicken(p, AG);
  await p.locator("#ag-titel").press("Enter", {timeout: 1000}).catch(() => {});
  await leise(300);
  o.anfragenBeimSenden = an("aufgaben").length;
  await vor(8000);
  o.nach8 = {abgebrochen: an("aufgaben")[0].abgebrochen, meldungNeu: await text(p, "#agMeldung") !== hinweis};
  await vor(2500);
  o.abgebrochen = await bis(() => an("aufgaben")[0].abgebrochen);
  o.meldung = await text(p, "#agMeldung");
  o.gesperrtDanach = await gesperrt(p, AG);
  o.eingabe = await p.inputValue("#ag-titel");
  // Nochmal: unverändert dieselbe Kennung, geändert eine neue, zurückgeändert und angekommen, danach wieder eine neue
  const nochmal = async titel => { const n = an("aufgaben").length; if (titel) await p.fill("#ag-titel", titel); await p.click(AG, {timeout: 1500}); await bis(() => an("aufgaben").length > n); return an("aufgaben").at(-1).kennung; };
  o.kennungen = {erst: an("aufgaben")[0].kennung};
  o.kennungen.nochmal = await nochmal(); await vor(10500);
  o.kennungen.geaendert = await nochmal(TITEL + " heute");
  modus = () => "ok";
  await vor(10500);
  o.kennungen.angekommen = await nochmal();
  o.meldungAngekommen = await bis(async () => /AG-/.test(await text(p, "#agMeldung"))) && await text(p, "#agMeldung");
  await aufgabe(p, TITEL + " heute");
  o.kennungen.nachErfolg = await nochmal();
});
await ablauf("aufgabe_neu_geladen", async (o, merke) => {
  const k = merke(await reise()), {p, vor} = k;
  modus = e => e.methode === "POST" ? "nie" : "ok";
  await aufgabe(p); await p.click(AG); await bis(() => an("aufgaben").length); await vor(10500);
  o.erst = an("aufgaben")[0].kennung;
  await k.laden();
  await aufgabe(p); await p.click(AG); await bis(() => an("aufgaben").length > 1);
  o.nachNeuladen = an("aufgaben").at(-1).kennung;
});

// ---------- Reiseseite: Rückmeldung, Wunsch und Ausgang ----------
const ausgang = p => p.evaluate(() => lies("ausgang", []).map(e => e.text));
const RM = "#rmForm button[type=submit]";
async function rueckmeldung(p, t) { await p.evaluate(() => rmFormular("T-01", null)); await p.fill("#rmText", t); }
await ablauf("kennung_verfaellt", async (o, merke) => {   // Klarstellung: 7 Tage; Einträge im Ausgang behalten ihre
  const k = merke(await reise()), {p, vor} = k, TAG = 864e5;
  modus = e => e.methode === "POST" ? "nie" : "ok";
  const senden = async () => { const n = an("aufgaben").length; await aufgabe(p); await p.click(AG); await bis(() => an("aufgaben").length > n); await vor(10500); return an("aufgaben").at(-1).kennung; };
  o.erst = await senden();
  await rueckmeldung(p, "Bleibt im Ausgang (Beispiel)"); await p.click(RM); await bis(() => an("rueckmeldungen").length); await vor(10500);
  o.eintrag = an("rueckmeldungen")[0].kennung;
  await vor(6.9 * TAG); await k.laden();
  o.nach6_9 = await senden();
  await vor(0.2 * TAG); await k.laden();
  o.nach7_1 = await senden();
  o.wiederholt = await senden();
  o.ausgang = await p.evaluate(() => lies("ausgang", []).map(e => e.kennung));
  await p.evaluate(() => merke("kennungen", [["\"alt\"", "11112222-3333-4444-8555-666677778888"]])); await k.laden();
  o.ohneZeit = await p.evaluate(() => kennungFuer("alt"));   // ohne Zeitpunkt gemerkt: gilt als verfallen
});
for (const art of ["nie", "kopf"]) await ablauf("rueckmeldung_" + art, async (o, merke) => {
  const k = merke(await reise()), {p, vor} = k;
  modus = e => e.methode === "POST" ? art : "ok";
  await rueckmeldung(p, "Wir landen erst 21 Uhr (Beispiel)");
  await p.click(RM);
  await bis(() => an("rueckmeldungen").length);
  o.gesperrt = await gesperrt(p, RM);
  await nochmalKlicken(p, RM); await leise(300);
  o.anfragenBeimSenden = an("rueckmeldungen").length;
  await vor(8000);
  o.nach8 = {abgebrochen: an("rueckmeldungen")[0].abgebrochen, ausgang: await ausgang(p)};
  await vor(2500);
  o.abgebrochen = await bis(() => an("rueckmeldungen")[0].abgebrochen);
  o.meldung = await text(p, "#rmMeldung");
  o.gesperrtDanach = await gesperrt(p, RM);
  o.ausgang = await ausgang(p);
  // Neu laden: Der Ausgang geht von selbst hinaus, mit derselben Kennung; danach eine neue Eingabe mit einer neuen
  o.erst = an("rueckmeldungen")[0].kennung;
  const n = an("rueckmeldungen").length;
  modus = () => "ok";
  await k.laden();
  await bis(() => an("rueckmeldungen").length > n);
  o.ausDemAusgang = (an("rueckmeldungen")[n] || {}).kennung || null;
  o.ausgangLeer = await bis(async () => !(await ausgang(p)).length);
  await rueckmeldung(p, "Etwas anderes (Beispiel)");
  await p.click(RM);
  await bis(() => an("rueckmeldungen").length > n + 1);
  o.andere = (an("rueckmeldungen")[n + 1] || {}).kennung || null;
});
await ablauf("wunsch", async (o, merke) => {
  const k = merke(await reise("#wuensche")), {p, vor} = k, WU = "#wuForm button[type=submit]";
  modus = e => e.methode === "POST" ? "nie" : "ok";
  await p.evaluate(() => { document.querySelector(".wu-neu").open = true; });
  await p.fill("#wuText", "Bootsfahrt auf der Kirnitzsch (Beispiel)");
  await p.click(WU);
  await bis(() => an("rueckmeldungen").length);
  o.gesperrt = await gesperrt(p, WU);
  await nochmalKlicken(p, WU); await leise(300);
  o.anfragenBeimSenden = an("rueckmeldungen").length;
  o.kennung = an("rueckmeldungen")[0].kennung;
  await vor(10500);
  o.abgebrochen = await bis(() => an("rueckmeldungen")[0].abgebrochen);
  o.ausgang = await ausgang(p);
});
// Der Ausgang wird gerade nachgereicht (zwei Einträge, je 10 s), währenddessen landet eine neue Eingabe darin: nichts geht verloren
await ablauf("ausgang_waehrend_des_nachreichens", async (o, merke) => {
  const k = merke(await reise()), {p, vor} = k;
  await p.evaluate(() => globalThis.eval('merke("ausgang", ["eins", "zwei"].map(t => ({name: "Ida", art: "Kommentar", ziel: "T-01", text: t, quelle: "", erstellt: "2026-12-01T10:00:00Z", lokal: t})))'));
  modus = e => e.methode === "POST" ? "nie" : "ok";
  await p.goto(basis + "/beispiel/");
  await bis(() => an("rueckmeldungen").length);
  await vor(5000);
  await rueckmeldung(p, "drei"); await p.click(RM);
  await bis(() => an("rueckmeldungen").length > 1);
  await vor(5500); await bis(() => an("rueckmeldungen").length > 2);
  await vor(5000); await vor(5500); await leise(300);
  o.offen = an("rueckmeldungen").filter(e => !e.abgebrochen).length;
  o.ausgang = (await ausgang(p)).sort();
});
// Dasselbe für die Haken der Packliste und des Wunsch-Bretts: Während der erste unterwegs ist, kommt ein zweiter dazu
for (const [name, ort, setzen, senden, speicher, kennung] of [
  ["packliste", "packstand", g => `PS_AUSGANG = [...PS_AUSGANG, {gid: "${g}", name: "Ida", gepackt: true}]; merke("packstand-ausgang", PS_AUSGANG)`, "psSenden()", "packstand-ausgang", "gid"],
  ["brett", "rueckmeldungen/eins", g => `BR_AUSGANG = [...BR_AUSGANG, {rid: "${g}", name: "Ida"}]; merke("brett-ausgang", BR_AUSGANG)`, "brAusgangSenden()", "brett-ausgang", "rid"]])
  for (const art of ["nie", "warten"]) await ablauf(`ausgang_${name}_${art}`, async (o, merke) => {
    const k = merke(await reise()), {p, vor} = k, tun = js => p.evaluate(js => { globalThis.eval(js); }, js);
    modus = e => e.methode === "PATCH" ? (e.ort === ort && !an(ort, "PATCH").slice(0, -1).length ? art : "nie") : "ok";
    await tun(setzen("eins")); await tun(senden); await bis(() => an(ort, "PATCH").length);
    await tun(setzen("zwei"));
    if (art === "warten") { an(ort, "PATCH")[0].antworte(); await leise(300); }
    await vor(10500); await vor(10500);
    o.ausgang = await p.evaluate(([s, id]) => lies(s, []).map(a => a[id]), [speicher, kennung]);
    o.abgebrochen = an(ort, "PATCH")[0].abgebrochen;
  });
await ablauf("jetzt_senden_doppelt", async (o, merke) => {
  const k = merke(await reise("#rueckmeldungen")), {p, vor} = k, JETZT = "[data-nachreichen]";
  modus = e => e.methode === "POST" ? "nie" : "ok";
  await rueckmeldung(p, "eins"); await p.click(RM); await bis(() => an("rueckmeldungen").length); await vor(10500);
  await p.evaluate(() => { document.querySelector("#rm").close(); location.hash = "rueckmeldungen"; });
  o.imAusgang = await ausgang(p);
  await p.locator(JETZT).first().click();
  await bis(() => an("rueckmeldungen").length > 1);
  await nochmalKlicken(p, JETZT); await leise(300);
  o.anfragen = an("rueckmeldungen").length - 1;
});

// ---------- Reiseseite: Beleg (120 s) ----------
await ablauf("beleg", async (o, merke) => {
  const k = merke(await reise("#B-01")), {p, vor} = k, FELD = 'form[data-bl-form="B-01"] input[type=file]', M = 'form[data-bl-form="B-01"] .bl-meldung';
  modus = e => e.methode === "POST" ? "nie" : "ok";
  const belege = () => an("belege/B-01");
  await p.locator(FELD).first().setInputFiles(A.pdf);
  await bis(() => belege().length);
  o.laeuft = await text(p, M);
  await nochmalWaehlen(p, FELD, A.fotos[0]); await leise(300);
  o.anfragenBeimSenden = belege().length;
  await vor(110000);
  o.nach110 = {abgebrochen: belege()[0].abgebrochen, meldung: await text(p, M)};
  await vor(11000);
  o.abgebrochen = await bis(() => belege()[0].abgebrochen);
  o.meldung = await text(p, M);
  o.gesperrtDanach = await gesperrt(p, FELD);
  // Nochmal wie von Hand: auf „+ Beleg anhängen“ tippen und dieselbe Datei wählen (der Browser meldet sie nur, wenn das Feld leer ist)
  const nochmal = async f => {
    const n = belege().length;
    const [wahl] = await Promise.all([p.waitForEvent("filechooser", {timeout: 2000}), p.locator(FELD).first().evaluate(i => i.click())]);
    await wahl.setFiles(f);
    return await bis(() => belege().length > n) ? belege().at(-1).kennung : "nichts gesendet";
  };
  o.kennungen = {erst: belege()[0].kennung, nochmal: await nochmal(A.pdf)}; await vor(121000);
  modus = () => "ok";
  o.kennungen.angekommen = await nochmal(A.pdf); await leise(500);
  o.kennungen.nachErfolg = await nochmal(A.pdf);
});

// ---------- Reiseseite: eigene Fotos (200 s) ----------
const BLATT = "dialog.blatt[open]", LOS = BLATT + " button:not(.secondary)";
async function blatt(p, fotos) { await p.locator("input[data-bild-hinzu]").first().setInputFiles(fotos); await p.waitForSelector(LOS); }
await ablauf("fotos", async (o, merke) => {
  const k = merke(await reise("#O-01")), {p, vor} = k;
  const [gA, gB] = A.fotos.map(f => fs.statSync(f).size), bilder = () => an("bilder");
  modus = e => e.methode === "POST" && e.laenge === gB ? "nie" : "ok";   // das erste kommt an, das zweite hängt
  await blatt(p, A.fotos); await p.click(LOS);
  await bis(() => bilder().length > 1);
  o.gesperrt = await gesperrt(p, LOS);
  await nochmalKlicken(p, LOS); await leise(300);
  o.anfragenBeimSenden = bilder().map(e => e.laenge === gA ? "a" : "b").join("");
  await vor(190000);
  o.nach190 = bilder()[1].abgebrochen;
  await vor(11000);
  o.abgebrochen = await bis(() => bilder()[1].abgebrochen);
  o.meldung = await text(p, BLATT + " [aria-live], " + BLATT + " .meldung");
  o.gesperrtDanach = await gesperrt(p, LOS);
  modus = () => "ok";
  await p.click(LOS, {timeout: 1500});
  await bis(async () => !(await p.locator(BLATT).count()));
  o.gesendet = bilder().map(e => [e.laenge === gA ? "a" : "b", e.kennung]);
});
await ablauf("foto_antwort_nach_150", async (o, merke) => {
  const k = merke(await reise("#O-01")), {p, vor} = k;
  modus = e => e.methode === "POST" ? "warten" : "ok";
  await blatt(p, [A.fotos[0]]); await p.click(LOS); await bis(() => an("bilder").length);
  await vor(150000);
  o.abgebrochen = an("bilder")[0].abgebrochen;
  if (!o.abgebrochen) an("bilder")[0].antworte();
  o.zu = await bis(async () => !(await p.locator(BLATT).count()));
});
await ablauf("foto_neu_geladen", async (o, merke) => {
  const k = merke(await reise("#O-01")), {p, vor} = k;
  modus = e => e.methode === "POST" ? "nie" : "ok";
  await blatt(p, [A.fotos[0]]); await p.click(LOS); await bis(() => an("bilder").length); await vor(201000);
  o.erst = an("bilder")[0].kennung;
  await k.p.reload(); await k.laden();
  await blatt(p, [A.fotos[0]]); await p.click(LOS); await bis(() => an("bilder").length > 1);
  o.nachNeuladen = (an("bilder")[1] || {}).kennung || null;
});
await ablauf("foto_entfernen", async (o, merke) => {
  const k = merke(await reise()), {p, vor} = k, JA = BLATT + " button:not(.secondary)", weg = () => an("bilder/BI-90", "DELETE");
  modus = e => e.methode === "DELETE" ? "nie" : "ok";
  await p.evaluate(() => { bildEntfernenFragen({id: "BI-90"}); });
  await p.click(JA); await bis(() => weg().length);
  await vor(190000);
  o.nach190 = weg()[0].abgebrochen;
  await vor(11000);
  o.abgebrochen = await bis(() => weg()[0].abgebrochen);
  o.meldung = await text(p, BLATT + " [aria-live], " + BLATT + " .meldung");
  o.gesperrtDanach = await gesperrt(p, JA);
});

// ---------- Reiseseite: Status der Reise (200 s) ----------
for (const art of ["nie", "warten"]) await ablauf("status_" + art, async (o, merke) => {
  const k = merke(await reise()), {p, vor} = k, JA = "#reiseStatus .status-knoepfe .ja";
  modus = e => e.ort === "status" ? art : "ok";
  await p.locator("#reiseStatus button.status-pille").click();
  await p.locator('#reiseStatus input[value="fest"]').check();
  await p.click(JA); await bis(() => an("status").length);
  o.gesperrt = await gesperrt(p, JA);
  await vor(150000);
  o.nach150 = an("status")[0].abgebrochen;
  if (art === "warten") {
    if (!o.nach150) an("status")[0].antworte();
    o.umgestellt = await bis(async () => (await text(p, "#reiseStatus .status-pille")).startsWith("Fest"));
    return;
  }
  await vor(40000);
  o.nach190 = an("status")[0].abgebrochen;
  await vor(11000);
  o.abgebrochen = await bis(() => an("status")[0].abgebrochen);
  o.meldung = await text(p, "#reiseStatus .status-meldung");
  o.gesperrtDanach = await gesperrt(p, JA);
  o.gewaehlt = await p.locator('#reiseStatus input[value="fest"]').isChecked();
});

// ---------- Reiseseite: Laden beim Start und Prüfung auf eine neue Version (AC-1, AC-4) ----------
for (const art of ["nie", "kopf"]) await ablauf("start_" + art, async (o, merke) => {
  const k = merke(await kontext()), {p, vor} = k;
  modus = () => art;
  await p.clock.pauseAt(Date.now() + 1000);   // Uhr angehalten: nur vor() zählt, die Laufzeit des Rechners nicht
  await p.goto(basis + "/beispiel/", {waitUntil: "commit"});   // hängende Abfragen belegen alle Verbindungen: „load“ kommt nie
  await bis(() => anfragen.length > 4, 6000); await leise(1500);   // wie auf einem langsamen Rechner
  const erste = anfragen.slice();
  o.anzahl = erste.length;
  await vor(9900);
  o.frueh = erste.filter(e => e.abgebrochen).length;
  await vor(200);
  await bis(() => erste.every(e => e.abgebrochen));
  o.haengen = erste.filter(e => !e.abgebrochen).map(e => e.ort);
  o.geladen = await bis(() => p.evaluate(() => document.documentElement.dataset.geladen === "1"));
});
for (const art of ["worker", "github"]) await ablauf("version_" + art, async (o, merke) => {
  const k = merke(await reise()), {p, vor} = k, Z = "#release .fuss-stand";
  await p.evaluate(art => globalThis.eval(`
    SW_REG = {update: () => ${art === "worker" ? "new Promise(() => {})" : "Promise.resolve()"}, installing: null, waiting: null, addEventListener() {}};
    RELEASE = {nummer: 1, kennung: "abc1234", commit: "abc1234", github: ${art === "worker" ? '""' : '"beispiel/beispiel"'}}; releaseFuss();`), art);
  await p.locator("[data-release-pruefen]").evaluate(e => e.click());
  await leise(200);
  o.laeuft = await text(p, Z);
  for (let i = 0; i < 3; i++) await vor(10500);   // höchstens zwei Prüfungen des Workers und der Vergleich, je 10 s
  o.danach = await text(p, Z);
});

// ---------- Hochlade-Link, Hochladeseite der App (200 s), Konto-App (10 s): AC-3 ----------
async function hochladen(o, k, wurzel) {
  const {vor} = k, FELD = "input[type=file]", [gA] = A.fotos.map(f => fs.statSync(f).size), alle = () => an("hochladen");
  const wer = e => e.laenge === gA ? "a" : "b", feld = wurzel.locator(FELD).first();
  await feld.setInputFiles(A.fotos);
  await bis(() => alle().length > 1);
  await feld.setInputFiles([A.fotos[0]], {timeout: 700}).catch(() => {}); await leise(300);   // zweite Wahl während des Sendens
  o.anfragenBeimSenden = alle().map(wer).sort().join("");
  await vor(190000);
  o.nach190 = alle().filter(e => e.abgebrochen).length;
  await vor(11000);
  o.abgebrochen = await bis(() => alle().filter(e => e.abgebrochen).length === 1);
  o.zeilen = await wurzel.locator("#liste li").allTextContents();
  o.gesperrtDanach = await feld.evaluate(i => i.disabled);
  modus = () => "ok";
  await feld.setInputFiles(A.fotos, {timeout: 1500});   // dieselbe Wahl noch einmal: nur das fehlende Foto geht hinaus
  await bis(() => alle().length > 2); await leise(500);
  o.gesendet = alle().map(e => [wer(e), e.kennung]);
  o.zeilenDanach = await wurzel.locator("#liste li").allTextContents();
}
for (const art of ["nie", "kopf"]) {
  const haengt = e => e.methode === "POST" && e.laenge === fs.statSync(A.fotos[1]).size ? art : "ok";
  await ablauf("link_" + art, async (o, merke) => {
    const k = merke(await kontext());
    modus = haengt;
    await k.p.goto(basis + "/hochladen/x");
    await hochladen(o, k, k.p);
  });
  await ablauf("app_" + art, async (o, merke) => {
    const k = merke(await kontext(null, "allow")), {p} = k;   // „block“ scheitert in WebKit am iframe ohne eigenen Ursprung
    modus = haengt;
    await p.goto(basis + "/beispiel/manifest.json");
    await p.setContent("<!doctype html><title>Host</title>");
    await p.evaluate(({app, sc}) => {
      const f = document.createElement("iframe");
      f.setAttribute("sandbox", "allow-scripts"); f.id = "app"; f.style.cssText = "width:700px;height:600px";
      window.addEventListener("message", e => {
        const m = e.data || {}, senden = x => f.contentWindow.postMessage({jsonrpc: "2.0", ...x}, "*");
        if (e.source !== f.contentWindow) return;
        if (m.method === "ui/initialize") senden({id: m.id, result: {protocolVersion: "2026-01-26", hostInfo: {name: "testhost", version: "1"}, hostCapabilities: {}, hostContext: {}}});
        if (m.method === "ui/notifications/initialized") senden({method: "ui/notifications/tool-result", params: {content: [], structuredContent: sc}});
      });
      f.srcdoc = app;
      document.body.append(f);
    }, {app: fs.readFileSync(A.app, "utf-8"), sc: {...A.sc, link: basis + "/hochladen/x"}});
    const rahmen = await (await p.waitForSelector("#app")).contentFrame();
    await rahmen.waitForSelector("#auswahl:not([hidden])", {timeout: 10000});
    await hochladen(o, k, rahmen);
  });
}
await ablauf("konto", async (o, merke) => {
  const k = merke(await kontext(p => p.addInitScript(() => {   // eingeschaltetes Gerät nachgestellt: das Abo liegt beim Browser
    const abo = {endpoint: "https://push.invalid/x", toJSON: () => ({endpoint: "https://push.invalid/x"}), unsubscribe: async () => true};
    const reg = {pushManager: {getSubscription: async () => abo}};
    Object.defineProperty(window, "Notification", {configurable: true, value: {permission: "granted", requestPermission: async () => "granted"}});
    Object.defineProperty(window, "PushManager", {configurable: true, value: function () {}});
    Object.defineProperty(navigator, "serviceWorker", {configurable: true, value: {register: async () => reg, getRegistration: async () => reg, ready: Promise.resolve(reg)}});
  }))), {p, vor} = k, AUS = "#push-geraet-aus button";
  modus = () => "nie";
  await p.goto(basis + "/konto");
  await p.click(AUS);
  const abmelden = () => an("konto").filter(e => e.text.includes("push_ab"));
  await bis(() => abmelden().length);
  await nochmalKlicken(p, AUS); await leise(300);
  o.anfragenBeimSenden = abmelden().length;
  await vor(8000);
  o.nach8 = abmelden()[0].abgebrochen;
  await vor(2500);
  o.abgebrochen = await bis(() => abmelden()[0].abgebrochen);
  o.meldung = await text(p, "#push-geraet");
  o.knopfDa = await bis(async () => await p.locator(AUS).count() === 1 && !(await gesperrt(p, AUS)));
});

// Klarstellung F004: Anmelden beim Browser hängt (register, ready, getSubscription, subscribe); Abmelden (unsubscribe) ebenso
for (const haengt of ["register", "ready", "subscribe", "unsubscribe"]) await ablauf("konto_haengt_" + haengt, async (o, merke) => {
  const k = merke(await kontext(p => p.addInitScript(haengt => {
    const nie = new Promise(() => {}), oder = (name, wert) => haengt === name ? nie : Promise.resolve(wert);
    const abo = {endpoint: "https://push.invalid/x", toJSON: () => ({endpoint: "https://push.invalid/x"}), unsubscribe: () => oder("unsubscribe", true)};
    const reg = {pushManager: {getSubscription: async () => haengt === "unsubscribe" ? abo : null, subscribe: () => new Promise(ja => { window.spaet = () => ja(abo); if (haengt !== "subscribe") ja(abo); })}};
    window.gefragt = null;
    Object.defineProperty(window, "Notification", {configurable: true, value: {permission: "granted", requestPermission: () => new Promise(ja => { window.gefragt = () => ja("granted"); })}});
    Object.defineProperty(window, "PushManager", {configurable: true, value: function () {}});
    Object.defineProperty(navigator, "serviceWorker", {configurable: true, value: {register: () => oder("register", reg), getRegistration: async () => reg, ready: oder("ready", reg)}});
  }, haengt))), {p, vor} = k, ab = haengt === "unsubscribe", KNOPF = ab ? "#push-geraet-aus button" : "#push-geraet button";
  await p.goto(basis + "/konto");
  await p.click(KNOPF);
  if (!ab) {   // die Frage des Browsers hat keine Grenze: Dort überlegt die Person
    await vor(60000);
    o.beimFragen = {gesperrt: await gesperrt(p, KNOPF), meldung: await text(p, "#push-geraet .fehler")};
    await p.evaluate(() => window.gefragt());
  }
  await leise(300);
  await vor(8000);
  o.nach8 = await gesperrt(p, KNOPF);
  await vor(2500);
  o.meldung = await text(p, "#push-geraet .fehler");
  o.knopfDa = await bis(async () => await p.locator(KNOPF).count() === 1 && !(await gesperrt(p, KNOPF)));
  const vorher = an("konto").length;
  if (haengt === "subscribe") await p.evaluate(() => window.spaet());   // kommt doch noch: nicht hinterrücks weitermachen
  await leise(300);
  o.danachGesendet = an("konto").length - vorher; o.ort = new URL(p.url()).search;
});

await b.close();
dienst.close(); dienst.closeAllConnections();
console.log(JSON.stringify(aus[nur] || {abbruch: "unbekannter Ablauf"}));
