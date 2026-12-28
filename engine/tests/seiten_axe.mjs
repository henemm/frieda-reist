// Barrierefreiheit (PWA-26, frieda-reist#785), aufgerufen von test_axe.py.
// Aufruf: node seiten_axe.mjs <playwright-modul> <basis-url> <axe.min.js>
// Prüft die Hauptansichten der Beispielreise hell und dunkel mit dem vollen axe-Regelsatz (alle Regeln, nichts abgeschaltet).
// axe-core liegt als feste Fassung neben Playwright (engine/tests/playwright/package.json); es wird aus der Datei eingespielt,
// nichts kommt zur Laufzeit von einem fremden Server. Meldet je Ansicht und Farbschema die Verstöße (Regel, Wirkung, Knoten).
import fs from "node:fs";
const [, , modul, basis, axeDatei] = process.argv;
const pw = await import(modul);
const axe = fs.readFileSync(axeDatei, "utf8");
const b = await pw[process.env.RH_BROWSER || "chromium"].launch();
const ANSICHTEN = (process.env.AXE_ANSICHTEN || "fest/#reise,fest/#plaene,fest/#T-02,fest/#O-01,fest/#wissen,fest/#zu-tun,fest/#wuensche,fest/#packliste,fest/#bausteine,offen/#reise").split(",");
const fehler = [], verstoesse = [], gesehen = [];
for (const schema of ["light", "dark"]) {
  for (const breite of [390, 1300]) {
    const ctx = await b.newContext({viewport: {width: breite, height: 900}, colorScheme: schema, serviceWorkers: "block"});
    await ctx.route("**/api/**", r => r.abort());
    await ctx.route(u => !/^http:\/\/127\.0\.0\.1[:/]/.test(u.href) && !/^(data|blob):/.test(u.href), r => r.abort());   // nichts von fremden Servern
    const p = await ctx.newPage();
    p.on("pageerror", e => fehler.push(`${schema} ${breite}: ${e}`));
    for (const a of ANSICHTEN) {
      await p.goto(basis + a);
      await p.waitForSelector("#main *");
      await p.waitForTimeout(400);
      const titel = await p.evaluate(() => (document.querySelector("#main h2, #main h1") || {}).textContent || "");
      gesehen.push([schema, breite, a, titel.trim().slice(0, 40)]);
      await p.evaluate(axe);
      const e = await p.evaluate(() => axe.run(document, {resultTypes: ["violations"]}));
      for (const v of e.violations) verstoesse.push({schema, breite, ansicht: a, regel: v.id, wirkung: v.impact, hilfe: v.help,
        knoten: v.nodes.slice(0, 4).map(n => n.target.join(" ") + " :: " + (n.any[0] || n.all[0] || n.none[0] || {message: ""}).message.slice(0, 140)),
        // Verschachtelte Bedienelemente: jeder verschachtelte Knopf mit Kopf seines Quelltexts (test_axe.py erlaubt nur „Anmerken“), ohne Kürzung auf vier Knoten
        verschachtelt: v.id !== "nested-interactive" ? undefined : v.nodes.flatMap(n => (n.any[0] || n.all[0] || n.none[0] || {relatedNodes: []}).relatedNodes
          .map(r => ({html: r.html.slice(0, 300), ziel: r.target.join(" ")})))});
    }
    await ctx.close();
  }
}
await b.close();
console.log(JSON.stringify({fehler, verstoesse, gesehen}));
