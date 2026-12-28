// Claude-Verbindungen in Mein Konto anzeigen und einzeln trennen (#782), aufgerufen von test_claude_trennen.py.
// Aufruf: node seiten_claude_trennen.mjs <playwright-modul> <basis-url> <dienst-url> <sitzung>
// Die Seite liegt unter der erfundenen Basisadresse; jede Anfrage geht an den echten Dienst, mit dem Sitzungs-Cookie
// (der Cookie __Host-… verlangt https, deshalb setzt ihn hier die Weiterleitung statt des Browsers). Weiterleitungen
// des Dienstes gibt sie unverändert an den Browser zurück.
// Meldet: Zahl der Verbindungen und ob die Zeile offen ist, vor und nach „Trennen“, den Hinweis danach, Skriptfehler.
const [, , modul, basis, dienst, sitzung] = process.argv;
const pw = await import(modul);
const b = await pw[process.env.RH_BROWSER || "chromium"].launch();
const fehler = [], aus = {};
const ctx = await b.newContext({viewport: {width: 390, height: 900}, serviceWorkers: "block"});
await ctx.route("**/*", async r => {
  const adresse = new URL(r.request().url());
  if (adresse.origin !== new URL(basis).origin) return r.abort();
  const kopf = {...await r.request().allHeaders(), cookie: `__Host-frieda=${sitzung}`};
  try {
    r.fulfill({response: await r.fetch({url: dienst + adresse.pathname + adresse.search, headers: kopf, maxRedirects: 0})});
  } catch (e) {
    if (!/disposed|closed/i.test(String(e))) throw e;
  }
});
const p = await ctx.newPage();
p.on("pageerror", e => fehler.push(String(e)));
const knoepfe = () => p.locator('form:has(input[name="aktion"][value="claude_trennen"]) button');
const zeile = () => p.locator("details", {has: p.locator("summary", {hasText: "Claude-Verbindungen"})});
const stand = async () => ({zeilen: await knoepfe().count(), sichtbar: await knoepfe().first().isVisible().catch(() => false)});

await p.goto(basis + "/konto");
await zeile().locator("summary").click();
aus.vorher = await stand();
await Promise.all([p.waitForLoadState("load"), p.waitForURL("**/konto**"), knoepfe().first().click()]);
await p.waitForFunction(() => /ist getrennt/.test(document.body.innerText), null, {timeout: 10000}).catch(() => {});
aus.hinweis = await p.locator(".kasten").first().textContent().catch(() => "");
aus.nachher = await stand();
aus.fehler = fehler;
await b.close();
console.log(JSON.stringify(aus));
