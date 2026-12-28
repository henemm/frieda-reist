/* Geräteprotokoll (#784, PWA-25): technische Ereignisse (Fehler, Hänger, Netz an/aus, Version) gehen an den eigenen Dienst.
   Nie Namen, Einträge, Notizen, Suchtexte, E-Mail-Adressen oder Zugangs-Links: Gespeichert werden nur Art, Zahl, Ansicht
   (reise, konto, …) und Pfade der Form api/<name>; Fehlertexte bleiben nur als Fehlerklasse und bekannte Standardwendung.
   Auf dem Gerät 7 Tage (localStorage, Präfix rh-: Abmelden leert es), am Dienst 60 Tage. Nichts davon ist in der App zu sehen;
   jede Funktion hier fängt ihre Fehler selbst ab und verändert Anfragen und Antworten der Seite nicht. */
(function () {
  "use strict";
  if (window.FriedaGeraetelog) return;
  var SCHLUESSEL = "rh-geraetelog", GERAET = "rh-geraetelog-geraet", AUS = "rh-geraetelog-aus";
  var TAGE = 7 * 864e5, MAX = 300, PAUSE = 30e3, STAPEL = 40, HAENGT = 5e3, TRAEGE = 3e3;
  var WICHTIG = {error: 1, rejection: 1, haengt: 1, req: 1, traege: 1, offline: 1};
  var uhr = 0, letzter = 0;

  function stand() {
    try { var w = JSON.parse(localStorage.getItem(SCHLUESSEL)); if (w && Array.isArray(w.z)) return w; } catch (e) {}
    return {s: 0, g: 0, z: []};
  }
  function merke(w) { try { localStorage.setItem(SCHLUESSEL, JSON.stringify(w)); } catch (e) {} }
  var KLASSE = /\b([A-Z][A-Za-z]{0,30}Error)\b/;
  var BEKANNT = /is not (?:a function|defined|an object|iterable|a constructor)|Cannot (?:read|set) properties of (?:undefined|null)|Failed to fetch|Load failed|Script error|NetworkError when attempting to fetch resource|ResizeObserver loop[a-z ]{0,40}|Out of memory|Maximum call stack size exceeded/;
  function kuerzen(t) {         // nur Fehlerklasse und bekannte Standardwendung; freier Text kann Werte der Nutzer enthalten
    if (typeof t !== "string") return "";
    t = t.replace(/"[^"]*"|'[^']*'|`[^`]*`|“[^”]*”|‘[^’]*’/g, "").replace(/\b[a-z][a-z0-9+.-]*:\/\/\S*|\bwww\.\S+/gi, "")
      .replace(/\S*@\S*/g, "").replace(/[A-Za-z0-9_-]{16,}/g, "").replace(/\s+/g, " ").trim();
    var k = KLASSE.exec(t), b = BEKANNT.exec(t);
    return [k && k[0], b && b[0]].filter(Boolean).join(": ").slice(0, 120);
  }
  function ansicht() {
    var p = location.pathname;
    if (window.FRIEDA_ANSICHT) return window.FRIEDA_ANSICHT;
    if (p === "/konto") return "konto";
    if (p === "/anmelden") return "anmelden";
    if (p.indexOf("/info") === 0) return "info";
    if (p.indexOf("/einladung/") === 0) return "einladung";
    if (/^\/(datenschutz|impressum|alpha)/.test(p)) return "recht";
    return "sonst";
  }
  function geraet() {
    try {
      var g = localStorage.getItem(GERAET);
      if (g) return g;
      var b = new Uint8Array(8); crypto.getRandomValues(b);
      g = "g-" + Array.prototype.map.call(b, function (x) { return ("0" + x.toString(16)).slice(-2); }).join("");
      localStorage.setItem(GERAET, g);
      return g;
    } catch (e) { return ""; }
  }
  function pfad(a) {            // nur eigene …/api/<name>-Pfade (die Reise davor bleibt weg); nie Fremdhosts, Abfragen oder Kennungen
    try {
      var u = new URL(typeof a === "string" ? a : (a && a.url) || "", location.href);
      var m = /(?:^|\/)api\/([a-z][a-z0-9_]{0,30})(?:\/|$)/.exec(u.pathname);
      return u.origin === location.origin && m ? "api/" + m[1] : "";
    } catch (e) { return ""; }
  }

  function note(art, d) {
    try {
      var w = stand(), jetzt = Date.now();
      w.s = Math.max(w.s + 1, Math.floor(jetzt / 1000));
      var z = {s: w.s, t: jetzt, k: art};
      if (d) { if (d.m != null) d.m = kuerzen(d.m); if (d.m === "") delete d.m; z.d = d; }
      w.z = w.z.filter(function (x) { return jetzt - x.t < TAGE; }).concat(z).slice(-MAX);
      merke(w);
      if (WICHTIG[art]) planen(art === "offline" ? 0 : 2e3);
    } catch (e) {}
  }
  function planen(warte) {
    try {
      if (uhr || sessionStorage.getItem(AUS)) return;
      uhr = setTimeout(senden, Math.max(warte, PAUSE - (Date.now() - letzter)));
    } catch (e) {}
  }
  function senden(eilig) {
    uhr = 0;
    try {
      var w = stand(), offen = w.z.filter(function (x) { return x.s > w.g; });
      var g = geraet();
      if (!g || !window.__frieda_fetch || sessionStorage.getItem(AUS) || !offen.some(function (x) { return WICHTIG[x.k]; })) return;
      offen = offen.slice(0, STAPEL);
      var bis = offen[offen.length - 1].s;
      letzter = Date.now();
      var c = typeof AbortController === "function" ? new AbortController() : null, z = c ? setTimeout(function () { c.abort(); }, 10e3) : 0;   // Zeitgrenze 10 s wie jede Anfrage (#776)
      window.__frieda_fetch("/geraetelog", {method: "POST", credentials: "same-origin", keepalive: eilig === true, signal: c ? c.signal : undefined,
        headers: {"Content-Type": "application/json"}, body: JSON.stringify({geraet: g, zeilen: offen})}).then(function (r) {
        clearTimeout(z);
        if (r.status === 401) { try { sessionStorage.setItem(AUS, "1"); } catch (e) {} return; }
        if (r.status >= 500 || r.status === 429) return;             // später wieder
        var n = stand(); n.g = Math.max(n.g, bis); merke(n);         // angekommen, oder dauerhaft abgelehnt: nicht noch einmal
        if (n.z.some(function (x) { return x.s > n.g && WICHTIG[x.k]; })) planen(0);
      }, function () { clearTimeout(z); });
    } catch (e) {}
  }

  var orig = window.fetch ? window.fetch.bind(window) : null;
  window.__frieda_fetch = orig;                                      // eigener Weg ohne Mitschrift
  if (orig) window.fetch = function (a, o) {
    var p = pfad(a), t0 = Date.now(), fertig = false, h = 0, r = orig(a, o);
    try {
      if (p) h = setTimeout(function () { if (!fertig) note("haengt", {p: p, a: ansicht()}); }, HAENGT);
      r.then(function (res) {
        fertig = true; clearTimeout(h);
        var ms = Date.now() - t0;
        if (p && (!res.ok || ms >= HAENGT)) note("req", {p: p, ms: Math.min(ms, 36e5), r: res.ok ? "zeit" : "h" + (res.status || 500)});
      }, function (f) {
        fertig = true; clearTimeout(h);
        if (p) note("req", {p: p, ms: Math.min(Date.now() - t0, 36e5), r: f && f.name === "AbortError" ? "abbruch" : "netz"});
      });
    } catch (e) {}
    return r;                                                        // das Versprechen der Seite, unverändert
  };

  addEventListener("error", function (e) {
    note("error", {m: e && e.message, at: e && typeof e.filename === "string" && e.filename ? (String(e.filename).split("/").pop().split("?")[0] + ":" + (e.lineno || 0)) : undefined, a: ansicht()});
  });
  addEventListener("unhandledrejection", function (e) {
    var g = e && e.reason;
    note("rejection", {m: g && (g.message || (typeof g === "string" ? g : "")), a: ansicht()});
  });
  addEventListener("offline", function () { note("offline", {a: ansicht()}); });
  addEventListener("online", function () { note("online", {a: ansicht()}); planen(0); });
  document.addEventListener("visibilitychange", function () {
    note(document.visibilityState === "hidden" ? "hidden" : "shown", {a: ansicht()});
    if (document.visibilityState === "hidden") { clearTimeout(uhr); uhr = 0; senden(true); }
  });
  var SW = !!(navigator.serviceWorker && navigator.serviceWorker.controller);
  note("start", {online: navigator.onLine !== false, standalone: !!(window.matchMedia && matchMedia("(display-mode: standalone)").matches),
                 sw: SW, a: ansicht()});
  var tick = Date.now();                                             // Timer-Verzug: die Seite war beschäftigt oder im Hintergrund
  setInterval(function () {
    var jetzt = Date.now(), verzug = jetzt - tick - 1000; tick = jetzt;
    if (verzug > TRAEGE && document.visibilityState !== "hidden") note("traege", {ms: Math.min(verzug, 36e5), a: ansicht()});
  }, 1000);

  window.FriedaGeraetelog = {note: note, kuerzen: kuerzen};
})();
