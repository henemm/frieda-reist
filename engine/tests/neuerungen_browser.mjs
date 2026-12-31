// Browser-Prüfung „Was ist neu“ (#769), aufgerufen von test_neuerungen.py.
// Aufruf: node neuerungen_browser.mjs <playwright-modul> <ursprung> <ablauf>
// Der Testserver liefert je Reise (reise-a, reise-b) die Fassung, die /__setze/<reise>/<fassung> bestimmt; jeder Ablauf läuft auf
// einem frischen „Gerät“ (eigener Kontext) über die echten Wege: Worker installieren, Hinweis, Tippen, Neuladen. Ausgabe: JSON.
const [, , modul, ursprung, ablauf] = process.argv;
const pw = await import(modul);
const name = process.env.RH_BROWSER || "chromium";
const b = await pw[name].launch();
const ruhe = ms => new Promise(r => setTimeout(r, ms));
const server = pfad => fetch(ursprung + pfad);
const setze = (reise, fassung) => server(`/__setze/${reise}/${fassung}`);
const FRIST = {timeout: 12000};
const fehler = [];

async function geraet(einstellungen = {}) {
  const ctx = await b.newContext({locale: "de-DE", timezoneId: "Europe/Berlin", viewport: {width: 390, height: 844}, colorScheme: "light", ...einstellungen});
  ctx.setDefaultTimeout(FRIST.timeout);
  return ctx;
}
async function seite(ctx, reise = "reise-a", suche = "") {
  const p = await ctx.newPage();
  // WebKit meldet eine beim Verlassen der Seite abgebrochene Anfrage als „access control checks“; das ist kein Fehler der Seite
  p.on("pageerror", e => { if (!/due to access control checks/.test(String(e))) fehler.push(String(e)); });
  await p.goto(`${ursprung}/${reise}/${suche}`);
  await eingerichtet(p, reise);
  return p;
}
// der Worker dieser Reise (nicht der an der Wurzel) steuert die Seite
const eingerichtet = (p, reise = "reise-a") => p.waitForFunction(r =>
  typeof SW_REG !== "undefined" && SW_REG && (navigator.serviceWorker.controller || {}).scriptURL === `${location.origin}/${r}/sw.js`, reise, FRIST);
const hinweis = p => p.evaluate(() => {
  const n = document.querySelector("#neu");
  return n.hidden ? null : {text: n.querySelector("span").textContent.trim(),
    knoepfe: [...n.querySelectorAll("button")].filter(k => k.offsetParent !== null || k.getClientRects().length).map(k => k.textContent.trim())};
});
const blattLesen = p => p.evaluate(() => {
  const d = document.querySelector("dialog.blatt[open]");
  return d && {titel: d.querySelector("h2").textContent, knoepfe: [...d.querySelectorAll(".blatt-knoepfe button")].map(k => k.textContent.trim()),
    eintraege: [...d.querySelectorAll("li")].map(li => {
      const wann = li.querySelector(".wann").textContent, titel = li.querySelector("b").textContent;
      return [wann, titel, li.textContent.replace(wann, "").replace(titel, "").trim()];
    })};
});
const laufend = p => p.evaluate(() => ((D.neuerungen || [])[0] || {nr: 0}).nr);
const gewartet = p => p.waitForSelector("#neu:not([hidden])", {timeout: FRIST.timeout});
const tippe = (p, wo, text) => p.click(`${wo} button:text-is("${text}")`);
// „kein Hinweis“ heißt: auch nicht, nachdem Worker und api/stand geantwortet haben
async function danach(p) { await ruhe(1200); return hinweis(p); }
async function neuLaden(p) { await p.reload(); await eingerichtet(p); }
// Nach dem Öffnen sieht der Browser selbst nach einem neuen Worker; WebKit lässt das kurz nach einem Wechsel aus. Darum fragt der Test
// wie die Seite beim Zurückholen (reg.update) noch einmal nach.
async function nachsehen(p) {
  await p.waitForFunction(() => typeof SW_REG !== "undefined" && SW_REG, null, FRIST);
  await p.evaluate(() => SW_REG.update().then(() => {}, () => {})).catch(() => {});   // lädt die Seite dabei neu, ist nachgesehen
}
// Gerät kennt Fassung 1, Fassung 2 liegt auf dem Server und wartet nach dem Neuladen
async function wartend(ctx, von, nach) {
  await setze("reise-a", von);
  const p = await seite(ctx);
  await setze("reise-a", nach);
  await p.reload();
  await nachsehen(p);
  await gewartet(p);
  return p;
}
const uebernommen = async (p, nr) => {
  await p.waitForFunction(n => typeof D !== "undefined" && D.neuerungen && D.neuerungen[0].nr === n && document.readyState === "complete", nr, FRIST);
  await eingerichtet(p);
};
const fokus = p => p.evaluate(() => { const a = document.activeElement; return a.closest("#neu") ? "hinweis" : a.closest("#release") ? "fuss" : a.id || a.tagName; });
// Wechsel ohne Nachfrage: Seite schließen, bis der wartende Worker von selbst übernommen hat; nie getippt
async function still(ctx, reise, nr) {
  for (let i = 0; i < 12; i++) {
    const p = await seite(ctx, reise);
    await nachsehen(p);
    // Übernimmt der neue Worker erst, während die Seite schon öffnet, lädt sie sich selbst neu. WebKit lässt sie unter Last manchmal
    // auf dem alten Stand stehen, obwohl der neue Worker schon aktiv ist (keiner wartet); dann zeigt ihn erst das nächste Öffnen
    await p.waitForFunction(n => typeof SW_REG !== "undefined" && SW_REG && (SW_REG.waiting || (D.neuerungen[0] || {}).nr === n), nr, {timeout: 5000}).catch(() => {});
    if (await laufend(p) === nr) { await eingerichtet(p, reise); return p; }
    await p.close();
    await ruhe(400);
  }
  throw new Error(`${reise}: Neuerung ${nr} wurde nie ohne Nachfrage aktiv`);
}

const ABLAEUFE = {
  async hinweis_und_blatt() {
    const ctx = await geraet(), p = await wartend(ctx, "eins", "drei"), e = {};
    e.hinweis = await hinweis(p);
    await ruhe(800);
    e.offenOhneTippen = await blattLesen(p);
    await tippe(p, "#neu", "Was ist neu?");
    e.blatt = await blattLesen(p);
    await tippe(p, "dialog.blatt", "Später");
    e.nachSpaeter = {blatt: await blattLesen(p), hinweis: await danach(p), laufend: await laufend(p), fokus: await fokus(p)};
    // gelesen, aber noch nicht übernommen: auch nach dem Neuladen wartet dieselbe Liste
    await p.reload(); await gewartet(p);
    e.neuGeladen = {hinweis: await hinweis(p), laufend: await laufend(p)};
    await tippe(p, "#neu", "Was ist neu?");
    e.blattWieder = await blattLesen(p);
    await tippe(p, "dialog.blatt", "Aktualisieren");
    await uebernommen(p, 3);
    e.nachAktualisieren = await danach(p);
    await neuLaden(p);
    e.nochmalGeladen = await danach(p);
    await ctx.close(); return e;
  },
  async aktualisieren_ohne_lesen() {
    const e = {};
    for (const [weg, tipp] of [["hinweis", p => tippe(p, "#neu", "Aktualisieren")], ["fuss", async p => {
      await p.click("[data-release-pruefen]"); await p.click('[data-release-knopf="aktualisieren"]'); }]]) {
      const ctx = await geraet(), p = await wartend(ctx, "eins", "drei");
      await tipp(p);
      await uebernommen(p, 3);
      e[weg] = {danach: await danach(p)};
      await neuLaden(p);
      e[weg].wieder = await danach(p);
      await ctx.close();
    }
    return e;
  },
  async noch_ein_stand_bei_offenem_blatt() {   // gelesen ist nur, was das Blatt zeigt, nicht was inzwischen dazukam
    const ctx = await geraet(), p = await wartend(ctx, "eins", "drei"), e = {};
    await tippe(p, "#neu", "Was ist neu?");
    e.blatt = (await blattLesen(p)).eintraege.map(x => x[1]);
    await setze("reise-a", "vier");
    await nachsehen(p);
    await p.waitForFunction(() => NEU_ANGEBOTEN.length && NEU_ANGEBOTEN[0].nr === 4, null, FRIST);
    e.blattUnveraendert = (await blattLesen(p)).eintraege.map(x => x[1]);
    await tippe(p, "dialog.blatt", "Aktualisieren");
    await uebernommen(p, 4);
    e.hinweis = await danach(p);
    if (e.hinweis) { await tippe(p, "#neu", "Was ist neu?"); e.danach = await blattLesen(p); }
    await ctx.close(); return e;
  },
  async aus_dem_fuss_bei_wartendem_stand() {   // das Blatt aus dem Fuß zeigt die laufende Version, nicht was wartet
    const ctx = await geraet(), p = await wartend(ctx, "eins", "drei"), e = {};
    await tippe(p, "#release", "Was ist neu?");
    e.blatt = await blattLesen(p);
    await tippe(p, "dialog.blatt", "Aktualisieren");
    await uebernommen(p, 3);
    e.hinweis = await danach(p);
    if (e.hinweis) {
      await tippe(p, "#neu", "Was ist neu?");
      e.danach = await blattLesen(p);
      await tippe(p, "dialog.blatt", "Schließen");
      e.gelesen = await danach(p);
      await neuLaden(p);
      e.neuGeladen = await danach(p);
    }
    await ctx.close(); return e;
  },
  async tastatur() {
    const ctx = await geraet(), p = await wartend(ctx, "eins", "drei"), e = {};
    await p.focus('#neu button:text-is("Was ist neu?")');
    await p.keyboard.press("Enter");
    e.blatt = !!await blattLesen(p);
    e.fokusImBlatt = await p.evaluate(() => !!document.activeElement.closest("dialog.blatt"));
    await p.keyboard.press("Escape");
    await p.waitForSelector("dialog.blatt", {state: "detached"});
    e.nachEscape = {fokus: await fokus(p), hinweis: await hinweis(p)};
    await p.focus('#release button:text-is("Was ist neu?")');
    await p.keyboard.press("Enter");
    await p.evaluate(() => releaseFuss());   // der Fuß zeichnet sich neu, während das Blatt offen ist (Antwort von api/stand)
    await p.keyboard.press("Escape");
    await p.waitForSelector("dialog.blatt", {state: "detached"});
    e.nachEscapeFuss = await fokus(p);
    await ctx.close(); return e;
  },
  async ohne_neuerung() {
    const e = {};
    for (const [fall, nach, stand] of [["software", "eins_neu", 1], ["reise", "eins_stand2", 2], ["alter_worker", "drei_ohne_liste", 1]]) {
      await server("/__stand/1/0");
      const ctx = await geraet();
      await setze("reise-a", "eins");
      const p = await seite(ctx);
      await setze("reise-a", nach); await server(`/__stand/${stand}/0`);
      await p.reload(); await nachsehen(p); await gewartet(p);
      e[fall] = await danach(p);
      if (fall === "alter_worker") {
        await tippe(p, "#neu", "Aktualisieren");
        await uebernommen(p, 3);
        e.nach_altem_worker = await danach(p);
      }
      await ctx.close();
    }
    await server("/__stand/1/0");
    return e;
  },
  async reihenfolge() {
    const e = {};
    for (const [fall, worker, stand] of [["stand_zuerst", 1500, 0], ["worker_zuerst", 0, 1500]]) {
      await server("/__stand/1/0");
      const ctx = await geraet();
      await setze("reise-a", "eins");
      const p = await seite(ctx);
      // Zeitpunkt der beiden Auskünfte: die Antwort des wartenden Workers und api/stand, je einmal verzögert
      await p.addInitScript(ms => {
        const senden = ServiceWorker.prototype.postMessage;
        ServiceWorker.prototype.postMessage = function (n, t) {
          if (n && n.typ === "stand") setTimeout(() => senden.call(this, n, t), ms); else senden.call(this, n, t);
        };
      }, worker);
      await setze("reise-a", "drei_stand2"); await server(`/__stand/2/${stand}`);
      await p.reload();
      await nachsehen(p);
      await p.waitForFunction(() => RS_NEU === 2 && SW_REG && SW_REG.waiting, null, FRIST);
      await gewartet(p);
      await ruhe(2200);
      e[fall] = await danach(p);
      await p.evaluate(() => reiseStandFragen(true));   // nächste Nachfrage beim Server ändert nichts
      e[fall + "_wieder"] = await (async () => { await ruhe(stand); return danach(p); })();
      await ctx.close();
    }
    await server("/__stand/1/0");
    return e;
  },
  async fuss() {
    const ctx = await geraet(), e = {};
    await setze("reise-a", "drei");
    const p = await seite(ctx);
    await tippe(p, "#release", "Was ist neu?");
    e.blatt = await blattLesen(p);
    await tippe(p, "dialog.blatt", "Schließen");
    e.nachSchliessen = {blatt: await blattLesen(p), fokus: await fokus(p)};
    await server("/__netz/aus");
    if (name === "chromium") await ctx.setOffline(true);   // WebKit kann setOffline nicht mit Service Worker kombinieren
    try {
      await p.reload();
      await tippe(p, "#release", "Was ist neu?");
      e.ohneNetz = await blattLesen(p);
    } finally { if (name === "chromium") await ctx.setOffline(false); await server("/__netz/an"); }
    await p.reload(); await eingerichtet(p);
    // eine Seite ohne Release und ohne Reise-Stand hat den Knopf auch
    e.ohneRelease = await p.evaluate(() => { RELEASE = {}; releaseFuss(); return document.querySelector("#release").checkVisibility() && document.querySelector("#release").textContent; });
    await setze("reise-a", "vier");
    await p.reload(); await nachsehen(p); await gewartet(p);
    await tippe(p, "#release", "Was ist neu?");
    e.wartend = await blattLesen(p);
    await ctx.close(); return e;
  },
  async ohne_nachfrage() {
    const ctx = await geraet(), e = {};
    for (const r of ["reise-a", "reise-b"]) { await setze(r, "eins"); await (await seite(ctx, r)).close(); }
    for (const r of ["reise-a", "reise-b"]) await setze(r, "drei");
    let p = await still(ctx, "reise-a", 3);
    e.hinweis = await danach(p);
    e.offenOhneTippen = await blattLesen(p);
    await tippe(p, "#neu", "Schließen");
    e.geschlossen = {hinweis: await hinweis(p), fokus: await fokus(p)};
    await neuLaden(p);
    e.neuGeladen = await danach(p);
    await p.close();
    p = await still(ctx, "reise-b", 3);
    e.andereReise = await danach(p);
    await p.close();
    // nächste Neuerung, diesmal gelesen statt geschlossen
    for (const r of ["reise-a", "reise-b"]) await setze(r, "vier");
    p = await still(ctx, "reise-a", 4);
    e.hinweis4 = await danach(p);
    await tippe(p, "#neu", "Was ist neu?");
    e.blatt4 = await blattLesen(p);
    await tippe(p, "dialog.blatt", "Schließen");
    e.gelesen = {hinweis: await danach(p), fokus: await fokus(p)};
    await neuLaden(p);
    e.gelesenNeuGeladen = await danach(p);
    await p.close();
    p = await still(ctx, "reise-b", 4);
    e.gelesenAndereReise = await danach(p);
    await ctx.close(); return e;
  },
  async erstes_ausrollen() {   // das Gerät kennt die Reise aus der Zeit vor den Neuerungen: es hat sich noch nichts gemerkt
    const ctx = await geraet(), e = {};
    await setze("reise-a", "ohne");
    let p = await seite(ctx);
    await p.evaluate(() => localStorage.removeItem("rh-neuerung"));   // eine Seite von damals merkt sich nichts
    await p.close();
    await setze("reise-a", "drei");
    await setze("reise-b", "drei");
    p = await still(ctx, "reise-a", 3);
    e.hinweis = await danach(p);
    await neuLaden(p);
    e.ungelesenNeuGeladen = await danach(p);
    const q = await seite(ctx, "reise-b");   // eine Reise, die das Gerät noch nicht kennt, nimmt den Hinweis nicht weg
    await q.close();
    await neuLaden(p);
    e.nachAndererReise = await danach(p);
    await tippe(p, "#neu", "Was ist neu?");
    e.blatt = await blattLesen(p);
    await ctx.close(); return e;
  },
  async von_selbst_uebernommen() {   // aus einer Nachricht (?aktualisieren=1) übernimmt die Seite ohne Tippen
    const ctx = await geraet();
    await setze("reise-a", "eins");
    let p = await seite(ctx);
    await setze("reise-a", "drei");
    await p.goto(`${ursprung}/reise-a/?aktualisieren=1`);
    await uebernommen(p, 3);
    const e = {hinweis: await danach(p)};
    await ctx.close(); return e;
  },
  async erster_besuch() {
    const e = {};
    for (const wurzel of [false, true]) {
      const ctx = await geraet();
      await setze("reise-a", "drei");
      if (wurzel) {   // der Worker der Frieda-App an der Wurzel steuert die Reiseseite schon beim ersten Laden
        const w = await ctx.newPage();
        await w.goto(ursprung + "/");
        await w.evaluate(async () => { await navigator.serviceWorker.register("/sw.js"); await navigator.serviceWorker.ready; });
        await w.waitForFunction(() => navigator.serviceWorker.controller, null, FRIST);
        await w.close();
      }
      const p = await ctx.newPage();
      p.on("pageerror", x => { if (!/due to access control checks/.test(String(x))) fehler.push(String(x)); });
      await p.goto(`${ursprung}/reise-a/`);
      const sofort = await hinweis(p);
      await eingerichtet(p);
      const da = await danach(p);
      await neuLaden(p);
      e[wurzel ? "mit_wurzel" : "ohne_wurzel"] = {sofort, da, wieder: await danach(p), laufend: await laufend(p)};
      await ctx.close();
    }
    return e;
  },
  async englisch() {
    const ctx = await geraet(), p = await wartend(ctx, "eins", "drei"), e = {};
    await p.evaluate(() => spracheWaehlen("en"));
    e.umgeschaltet = await hinweis(p);
    await neuLaden(p); await gewartet(p);
    e.hinweis = await hinweis(p);
    await tippe(p, "#neu", e.hinweis.knoepfe[0]);
    e.blatt = await blattLesen(p);
    await tippe(p, "dialog.blatt", e.blatt.knoepfe[0]);
    e.fuss = await p.evaluate(() => [...document.querySelectorAll("#release button")].map(k => k.textContent));
    await tippe(p, "#neu", e.hinweis.knoepfe.at(-1));
    await uebernommen(p, 3);
    await tippe(p, "#release", e.hinweis.knoepfe[0]);
    e.blattFuss = await blattLesen(p);
    await p.close();
    await setze("reise-a", "vier");
    const q = await still(ctx, "reise-a", 4);
    e.still = await danach(q);
    await ctx.close(); return e;
  },
  async speicher_gesperrt() {
    const ctx = await geraet(), e = {};
    await ctx.addInitScript(() => Object.defineProperty(window, "localStorage", {get() { throw new Error("gesperrt"); }}));
    const p = await wartend(ctx, "eins", "drei");
    await tippe(p, "#neu", "Was ist neu?");
    e.blatt = (await blattLesen(p)).eintraege.map(x => x[1]);
    await tippe(p, "dialog.blatt", "Aktualisieren");
    await uebernommen(p, 3);
    e.laufend = await danach(p);
    await ctx.close(); return e;
  },
  // #774: Solange etwas ungespeichert ist, gibt es weder Hinweis noch Neuladen; beides kommt nach Verwerfen wieder
  async ungespeichert() {
    const e = {};
    const ctx = await geraet(), p = await wartend(ctx, "eins", "drei"), t = {};
    await p.evaluate(() => { window.__marke = "alt"; rmFormular("allgemein", null); });
    await p.fill("#rmText", "Ein angefangener Satz");
    await ruhe(1500);
    e.hinweisBeiEingabe = await hinweis(p);
    // der neue Worker übernimmt ohne Tippen (andere Seite, Nachricht): die Seite lädt nicht neu
    await p.evaluate(() => SW_REG.waiting.postMessage({typ: "uebernehmen"}));
    await ruhe(2500);
    e.marke = await p.evaluate(() => window.__marke || null);
    e.text = await p.inputValue("#rmText").catch(() => null);
    e.spaeter = await p.evaluate(() => [NEU_SPAETER, NEU_GETIPPT, eingabeOffen()]);
    // verwerfen: das Fenster schließt, danach kommt das Neuladen von selbst
    await p.evaluate(() => document.querySelector("#rm").close());
    await p.waitForFunction(() => window.__marke === undefined, null, {timeout: 8000}).catch(() => {});
    e.nachVerwerfen = await p.evaluate(() => window.__marke || null);
    await ctx.close();
    // nur der Hinweis: ohne Eingabe da, mit Eingabe weg, ohne wieder da
    const c2 = await geraet(), q = await wartend(c2, "eins", "drei");
    t.ohne = await hinweis(q);
    await q.evaluate(() => rmFormular("allgemein", null));
    await q.fill("#rmText", "Noch ein Satz");
    await q.evaluate(() => neuHinweis());
    t.mit = await hinweis(q);
    await q.evaluate(() => document.querySelector("#rm").close());   // verwerfen
    await ruhe(1500);
    t.geleert = await hinweis(q);
    await c2.close();
    return {...e, ...t};
  },
  async masse() {
    const e = {};
    for (const breite of [390, 320]) for (const colorScheme of ["light", "dark"]) {
      const ctx = await geraet({viewport: {width: breite, height: breite === 320 ? 568 : 844}, colorScheme});
      const p = await wartend(ctx, "eins", "drei");
      const f = e[`${breite}_${colorScheme}`] = {hinweis: await messen(p, "#neu")};
      await tippe(p, "#neu", "Was ist neu?");
      f.blatt = await messen(p, "dialog.blatt");
      await tippe(p, "dialog.blatt", "Aktualisieren");
      await uebernommen(p, 3);
      await p.close();
      await setze("reise-a", "viele");
      const q = await still(ctx, "reise-a", 15);
      f.still = await messen(q, "#neu");
      await tippe(q, "#release", "Was ist neu?");
      f.lang = await messen(q, "dialog.blatt");
      f.lang.gescrollt = await q.evaluate(() => {
        const d = document.querySelector("dialog.blatt"), oben = [d, ...d.querySelectorAll("*")].every(x => x.scrollTop === 0);
        const rollt = [d, ...d.querySelectorAll("*")].find(x => x.scrollHeight > x.clientHeight + 1 && getComputedStyle(x).overflowY !== "visible");
        if (rollt) rollt.scrollTop = rollt.scrollHeight;
        const letzter = d.querySelector("li:last-child").getBoundingClientRect(), k = d.querySelector(".blatt-knoepfe button").getBoundingClientRect();
        return {oben, rollt: !!rollt, letzterUeberKnoepfen: letzter.bottom <= k.top + 1, letzterSichtbar: letzter.top >= 0};
      });
      await ctx.close();
    }
    return e;
  },
};
// Ragt etwas über den Rand, ist etwas abgeschnitten, wie hoch sind die Knöpfe, wie stark der Kontrast (WCAG) jedes Texts
const messen = (p, wo) => p.evaluate(wo => {
  const farbe = c => { const x = document.createElement("canvas").getContext("2d"); x.fillStyle = c; x.fillRect(0, 0, 1, 1); return [...x.getImageData(0, 0, 1, 1).data]; };
  const hell = f => f.slice(0, 3).map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4).reduce((s, v, i) => s + v * [.2126, .7152, .0722][i], 0);
  const grund = e => { for (; e; e = e.parentElement) { const f = farbe(getComputedStyle(e).backgroundColor); if (f[3] === 255) return f; } return farbe("white"); };
  const k = document.querySelector(wo), innen = [...k.querySelectorAll("*")].filter(e => e.getClientRects().length), r = k.getBoundingClientRect();
  const texte = innen.filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()));
  return {
    imFenster: r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight, seiteBreit: document.documentElement.scrollWidth <= innerWidth,
    ragtHeraus: innen.filter(e => { const x = e.getBoundingClientRect(); return x.left < r.left - .5 || x.right > r.right + .5; }).map(e => e.textContent.slice(0, 40)),
    abgeschnitten: [k, ...innen].filter(e => e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== "inline").map(e => e.textContent.slice(0, 40)),
    knoepfe: innen.filter(e => e.tagName === "BUTTON").map(e => { const x = e.getBoundingClientRect(); return {text: e.textContent, hoch: x.height, sichtbar: x.top >= r.top && x.bottom <= r.bottom + .5}; }),
    kontrast: Math.min(...texte.map(e => { const [a, z] = [hell(farbe(getComputedStyle(e).color)), hell(grund(e))].sort((x, y) => y - x); return (a + .05) / (z + .05); })),
  };
}, wo);

await server("/__stand/1/0"); await server("/__netz/an");
const ergebnis = await ABLAEUFE[ablauf]();
console.log(JSON.stringify({...ergebnis, seitenfehler: fehler}));
await b.close();
