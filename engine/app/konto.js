/* Skript von „Mein Konto“ (Issue #21, Entscheidung A vom 2.11.2026). Ohne Skript bleibt die Seite voll benutzbar; es
 * ergänzt nur, was ohne Skript nicht geht:
 *  1. Frieda-App: meldet den Worker /sw.js an (nur Push, kein Offline-Speicher, engine/app/sw.js).
 *  2. Benachrichtigungen je Gerät (Baustein pushSchalter, docs/design.md): Zustand dieses Geräts, Ein- und Ausschalten.
 *     Eingeschaltet steht an der Stelle des Einschaltknopfs nur der Zustand; der Knopf zum Ausschalten kommt in den Platz
 *     #push-geraet-aus hinter „Konfigurieren“, damit ein zweites Tippen nicht gleich wieder ausschaltet (#249).
 *     iPhone und iPad bekommen Push nur in der App vom Home-Bildschirm; im Browser zeigt die Karte die Schritte dahin.
 *     Die Frage des Systems kommt nur auf Tippen (iOS lehnt sie sonst ab), requestPermission steht deshalb zuerst.
 *  3. Speichern mit Zustand (Baustein speichernKnopf): Formulare mit data-aenderung lassen den Knopf aus, bis sich ein Feld
 *     geändert hat; Formulare für Handlungen (alle aus, neuer Link, abmelden, löschen) bleiben, wie sie sind.
 * Texte kommen vom Server aus dem Katalog (data-texte), nie aus diesem Skript (ADR-0006). Kein Inline-Skript (CSP).
 */
(function () {
  "use strict";

  // ---------- Speichern mit Zustand ----------
  function stand(form) {
    const teile = [];
    for (const [k, v] of new FormData(form)) teile.push(k + "=" + v);
    return teile.join("&");
  }
  function speichernBeobachten(form) {
    const knopf = form.querySelector("button:not([type=button])");
    if (!knopf) return;
    const anfang = stand(form);      // Stand, wie der Server ihn geliefert hat
    const pruefen = () => { knopf.disabled = stand(form) === anfang; };
    form.addEventListener("input", pruefen);
    form.addEventListener("change", pruefen);
    // Zurück-Taste (bfcache): Der Browser stellt geänderte Felder wieder her, der Knopf muss das wissen
    window.addEventListener("pageshow", e => { if (e.persisted) pruefen(); });
    pruefen();
  }
  document.querySelectorAll("form[data-aenderung]").forEach(speichernBeobachten);

  // ---------- Abmelden leert das Gerät (#778, PWA-11) ----------
  // Vor dem Abmelden werden die Daten dieses Geräts geleert (Merker und Ausgang rh-… im Browserspeicher, Vorrat der Reisen,
  // Worker) und nachgemessen, erst dann geht das Formular ab. Liegt noch Ungesendetes da (Schlüssel …-ausgang), fragt
  // vorher ein Fenster in der Mitte nach: Abmelden verwirft es. Das Abmelden selbst wird nie blockiert, auch wenn der Browser
  // eine Schnittstelle verweigert; die Rückfrage gilt nur dem Verlust, nicht dem Abmelden.
  const ABM_TEXTE = (() => {
    const o = document.getElementById("abmelden-texte");
    try { return JSON.parse((o && o.dataset.texte) || "{}"); } catch (e) { return {}; }
  })();
  function geraeteSchluessel() {
    try { return Object.keys(localStorage).filter(k => k.startsWith("rh-")); } catch (e) { return []; }
  }
  function hatUngesendetes() {
    return geraeteSchluessel().some(k => {
      if (!/-ausgang$/.test(k)) return false;
      try { const w = JSON.parse(localStorage.getItem(k)); return Array.isArray(w) ? w.length > 0 : !!w; } catch (e) { return true; }
    });
  }
  async function einDurchgang() {
    for (const k of geraeteSchluessel()) { try { localStorage.removeItem(k); } catch (e) {} }
    if (SW_DA) {
      try { for (const r of await navigator.serviceWorker.getRegistrations()) { try { await r.unregister(); } catch (e) {} } } catch (e) {}
    }
    if ("caches" in window) {
      try { for (const n of await caches.keys()) { try { await caches.delete(n); } catch (e) {} } } catch (e) {}
    }
  }
  async function istGeleert() {
    try {
      if (geraeteSchluessel().length) return false;
      if (SW_DA && (await navigator.serviceWorker.getRegistrations()).length) return false;
      if ("caches" in window && (await caches.keys()).length) return false;
      return true;
    } catch (e) { return false; }
  }
  // Gemessen am Endzustand, nicht an den Rückgaben: ein Nachzügler (Worker, der seinen Vorrat nachlegt) wird beim nächsten
  // Durchgang miterfasst; der leere Zustand muss eine kurze Ruhezeit halten, sonst endet die Frist.
  async function geraetLeeren() {
    const frist = Date.now() + 5000;
    let leerSeit = null;
    for (;;) {
      await einDurchgang();
      if (await istGeleert()) { if (leerSeit === null) leerSeit = Date.now(); if (Date.now() - leerSeit >= 500) return true; }
      else leerSeit = null;
      if (Date.now() >= frist) return false;
      await new Promise(r => setTimeout(r, 150));
    }
  }
  function ruecksicht(form) {
    const knoepfe = form.querySelectorAll("button");
    knoepfe.forEach(b => { b.disabled = true; });
    geraetLeeren().finally(() => form.submit());   // submit() löst kein submit-Ereignis aus, die Schleife bleibt aus
  }
  function abmeldenFragen(form) {
    const zurueck = document.createElement("button");
    zurueck.type = "button"; zurueck.className = "leise"; zurueck.textContent = ABM_TEXTE.zurueck || "";
    const ja = document.createElement("button");
    ja.type = "button"; ja.className = "gefahr"; ja.textContent = ABM_TEXTE.verwerfen || "";
    const h = document.createElement("h2"); h.id = "abmelden-titel"; h.textContent = ABM_TEXTE.titel || "";
    const p = document.createElement("p"); p.textContent = ABM_TEXTE.text || "";
    const knoepfe = document.createElement("div"); knoepfe.className = "blatt-knoepfe"; knoepfe.append(zurueck, ja);
    const innen = document.createElement("div"); innen.className = "blatt-inhalt"; innen.append(h, p, knoepfe);
    const d = document.createElement("dialog");
    d.className = "blatt"; d.setAttribute("aria-labelledby", "abmelden-titel"); d.append(innen);
    d.addEventListener("close", () => d.remove());
    document.body.append(d);
    zurueck.addEventListener("click", () => d.close());
    ja.addEventListener("click", () => { d.close(); ruecksicht(form); });
    d.showModal();
    zurueck.focus();   // die sichere Antwort zuerst
  }
  document.querySelectorAll("form[data-geraet-leeren]").forEach(form => {
    form.addEventListener("submit", e => {
      e.preventDefault();
      if (hatUngesendetes()) abmeldenFragen(form); else ruecksicht(form);
    });
  });

  // ---------- Frieda-App und Benachrichtigungen ----------
  const ort = document.getElementById("push-geraet");
  const SW_DA = "serviceWorker" in navigator;
  if (SW_DA) navigator.serviceWorker.register("/sw.js", {scope: "/"}).catch(() => {});
  const ALS_APP = navigator.standalone === true || !!(window.matchMedia && matchMedia("(display-mode: standalone)").matches);
  const alsAppPunkt = document.getElementById("als-app");   // #783: in der installierten App ist der Punkt „Als App installieren“ überflüssig
  if (alsAppPunkt && ALS_APP) alsAppPunkt.hidden = true;
  if (!ort) return;
  const ausOrt = document.getElementById("push-geraet-aus");

  let T = {};
  try { T = JSON.parse(ort.dataset.texte || "{}"); } catch (e) { T = {}; }
  const t = k => T[k] || "";
  const SCHLUESSEL = ort.dataset.schluessel || "";
  const PUSH_DA = SW_DA && "PushManager" in window && "Notification" in window;
  const APPLE_MOBIL = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);

  function el(tag, attr, ...kinder) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attr || {})) e.setAttribute(k, v);
    for (const k of kinder) e.append(k);
    return e;
  }
  function zeigen(...kinder) { ort.replaceChildren(...kinder); ort.hidden = !kinder.length; }
  function ausZeigen(...kinder) { if (ausOrt) { ausOrt.replaceChildren(...kinder); ausOrt.hidden = !kinder.length; } }
  function satz(text, klasse) { return el("p", klasse ? {class: klasse} : {}, text); }

  function geraetKennung() {
    try {
      let g = localStorage.getItem("rh-geraet");
      if (!g) {
        g = Array.from(crypto.getRandomValues(new Uint8Array(12)), b => b.toString(16).padStart(2, "0")).join("");
        localStorage.setItem("rh-geraet", g);
      }
      return g;
    } catch (e) { return ""; }
  }
  function schluesselBytes(b64) {
    const roh = atob(b64.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - b64.length % 4) % 4));
    return Uint8Array.from(roh, c => c.charCodeAt(0));
  }
  function zeitzone() { try { return Intl.DateTimeFormat().resolvedOptions().timeZone || ""; } catch (e) { return ""; } }

  // Gleiche Herkunft, Formular wie die übrigen Handlungen von „Mein Konto“ (Origin-Prüfung, Sitzung im Cookie)
  async function senden(felder) {
    const c = new AbortController(), uhr = setTimeout(() => c.abort(), 10000);   // Zeitgrenze (#776)
    try {
      const r = await fetch("/konto", {method: "POST", credentials: "same-origin", signal: c.signal,
        headers: {"Content-Type": "application/x-www-form-urlencoded"}, body: new URLSearchParams(felder)});
      if (!r.ok) throw new Error(String(r.status));
    } finally { clearTimeout(uhr); }
  }
  const fertig = was => { location.replace("/konto?push=" + was + "#push"); };

  // Zeitgrenze auch für das, was der Browser selbst erledigt (#776); nicht für seine Rückfrage: Dort überlegt die Person
  const inZeit = arbeit => new Promise((ja, nein) => { setTimeout(() => nein(new Error("Zeitgrenze")), 10000); arbeit.then(ja, nein); });

  async function abo() {
    const reg = await navigator.serviceWorker.getRegistration("/");
    return reg ? reg.pushManager.getSubscription() : null;
  }

  async function anmelden() {
    await navigator.serviceWorker.register("/sw.js", {scope: "/"});
    const reg = await navigator.serviceWorker.ready;
    return await reg.pushManager.getSubscription()
      || reg.pushManager.subscribe({userVisibleOnly: true, applicationServerKey: schluesselBytes(SCHLUESSEL)});
  }

  async function einschalten() {
    try {
      const erlaubt = await Notification.requestPermission();
      if (erlaubt !== "granted") return darstellen(erlaubt === "denied" ? "" : t("nicht_erlaubt"));
      const a = await inZeit(anmelden());
      await senden({aktion: "push_an", abo: JSON.stringify(a.toJSON()), geraet: geraetKennung(), zeitzone: zeitzone()});
      fertig("an");
    } catch (e) { darstellen(t("fehler")); }
  }

  async function ausschalten() {
    try {
      const dieses = await inZeit(abo());
      if (dieses) {
        await senden({aktion: "push_ab", endpoint: dieses.endpoint});
        await inZeit(dieses.unsubscribe());
      }
      fertig("aus");
    } catch (e) { darstellen(t("fehler")); }
  }

  async function darstellen(meldung) {
    const status = meldung ? [satz(meldung, "fehler")] : [];
    ausZeigen();
    if (!PUSH_DA) {
      if (APPLE_MOBIL && !ALS_APP) {
        return zeigen(el("p", {}, el("strong", {}, t("installieren"))),
          el("ol", {class: "schritte"}, el("li", {}, t("schritt1")), el("li", {}, t("schritt2")), el("li", {}, t("schritt3"))));
      }
      return zeigen(satz(t("kein_browser"), "klein"));
    }
    if (!SCHLUESSEL) return zeigen();
    if (Notification.permission === "denied") return zeigen(satz(t("blockiert"), "fehler"));
    const a = Notification.permission === "granted" ? await inZeit(abo()).catch(() => null) : null;
    if (a) {
      // Beim Öffnen meldet sich ein eingeschaltetes Gerät still neu (Zeitzone für die Ruhezeit, erneuertes Abo)
      senden({aktion: "push_an", abo: JSON.stringify(a.toJSON()), geraet: geraetKennung(), zeitzone: zeitzone()}).catch(() => {});
      const aus = el("button", {type: "button", class: "neutral"}, t("ausschalten"));
      aus.addEventListener("click", () => { aus.disabled = true; ausschalten(); });
      ausZeigen(aus);
      return zeigen(...status, el("p", {class: "aktiv"}, t("an")), satz(t("aus_wo"), "klein"));
    }
    const an = el("button", {type: "button"}, t("einschalten"));
    an.addEventListener("click", () => { an.disabled = true; einschalten(); });
    zeigen(...status, an);
  }

  darstellen("");
})();
