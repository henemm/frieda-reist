# Adversary Dialog — fix-702-bild-zurueck
Spec: docs/specs/oberflaeche/bild-laufender-abruf-702.md
Datum: 2026-11-30 22:42

## Checkliste
- [x] **AC-1:** Given ein großes Bild, das noch nicht im Speicher liegt, und die Seite ruft es ab, während der Server die Antwort zurückhält / When inzwischen ein neuer Stand ohne dieses Bild veröffentlicht und installiert ist (wartet, alter Worker noch aktiv) und danach die Antwort ankommt / Then liegt das Bild in keinem Speicher der Reise, und der Abruf selbst ist gelungen (200). In Chromium und WebKit.
- [x] **AC-2:** Given ein neuer Stand wartet / When der alte Stand ein Bild abruft, das auch der neue Stand noch kennt / Then legt er es weiter in seinen Speicher (offline verfügbar).
- [x] **AC-3:** Given der bisherige Nachweis zu #582 AC-15 und die Nachweise aus #654 / When sie laufen / Then sind sie unverändert grün.
- [x] **AC-4:** Given der Worker zieht um (`UMZUG`) / When `umziehen` läuft / Then ist auch der Speicher der Bilderliste gelöscht.

## Dialog

### Runde 1
**Adversary:** Ordnung put/Liste gegen bilderVergessen: Der Install schreibt die Liste (sw.vorlage.js:50) vor bilderVergessen (:52). Der alte Worker liest die Liste erst nach abgeschlossenem put (:170-172). Fall A: Lesen vor Listenschreiben, dann liegt der Eintrag schon vor dem keys()-Lauf und bilderVergessen löscht ihn. Fall B: Lesen danach, der Pfad fehlt, merken löscht selbst. Keine Lücke gefunden. Eine ältere Liste (Vorstand) kann nur Fall A treffen, auch dort deckt bilderVergessen ab.
Schlüssel mit ?v=: put und delete nutzen dasselbe req (:171/:173), der Vergleich läuft über pathname. Passt. Bildnamen sind ASCII (BI-xx-1600.webp, bauen.py:1653), daher kein Prozent-Kodierungs-Unterschied zwischen scope+f und pathname.
event.waitUntil nach respondWith (:154): Der Aufruf liegt vor dem return r, die respondWith-Promise ist also noch offen und das Ereignis aktiv. Chromium-Test grün. Restrisiko: Würde waitUntil in WebKit werfen, fängt das catch (:155) es ab und liefert Fallback/throw statt r. Lokal nicht prüfbar.
Fehler in merken: .catch(() => {}) schluckt Speicherfehler, die Antwort ist unabhängig. Aber ein Fehler im cache.delete nach erfolgtem put bliebe unbemerkt (Bild bleibt bis activate), gleiche Restgröße wie vorher, keine Verschlechterung.
Erstinstallation ohne alten Worker: Liste wird geschrieben, kein Bild fällt heraus. Gescheiterte Installation: Liste und bilderVergessen laufen vor dem Abbruch (:52, Wurf :71), wie schon bisher bei bilderVergessen; entfernte Bilder sollen ohnehin weg, die Liste benennt nur deren Stand. Kein neuer Schaden.
UMZUG: install kehrt früh zurück (:40), umziehen löscht die Liste (:100), statischer Test prüft das (test_bilder_eigen.py:1705-1707). Mehrere Reisen auf einer Domain: BILDERLISTE und PREFIX enthalten scope, ein Scope /a/ und /a/b/ kollidieren nicht ("rh-bilder:/a/" ist nicht Präfix von "rh-bilder:/a/b/" beim Öffnen, Namen werden exakt verglichen).
**Implementierer:** (keine Rückmeldung, Prüfung ohne Implementiererbeitrag.)

### Runde 2
**Adversary:** Tests ausgeführt: test_bilder_eigen.py, test_wackel_654.py, test_pwa.py mit -k "not webkit" und -n 3: 107 passed, 1 skipped (kein Fehler). RED-Beleg (test-red-browser.txt) zeigt entferntes Bild 1 Eintrag ohne Fix, mit Fix grün; gültiges Bild ≥1 (AC-2) im selben Test behauptet. Der CI-Lauf von PR 746 (tests leer/instanz: fail) gehört zum RED-Commit 5102368; der Fix ist noch nicht committet, es gibt also keinen WebKit-Nachweis.
Weitere Angriffe: liste == null (kein alter Stand mit Fix) führt zu keinem Löschen, richtig fürs Altgerät (Spec: außerhalb des Umfangs). Nicht-Bild-Pfade bleiben unberührt (:169). 206/Range wird nicht gespeichert (:154, bereich() speichert nicht). Mutation nicht möglich, ohne Code zu ändern (Auflage); die RED-Messung belegt die Empfindlichkeit des Tests.
Ergebnis: Kein Fehler im Code gefunden. AC-1 für WebKit ist nicht belegt.
**Implementierer:** (keine Rückmeldung.)

### Runde 3 (Nachprüfung F001)
**Adversary:** Behoben. fetch steht allein im try (engine/sw.vorlage.js:152-163), der Fallback greift nur bei Netzfehler. Danach startet merken (async, wirft nie synchron) mit .catch, und event.waitUntil hat ein eigenes try/catch (:167-168); r wird in jedem Fall zurückgegeben (:170). Ein Fehler in waitUntil kann die Antwort also nicht mehr verdrängen. Der navigate-Fallback bleibt wie zuvor. Tests erneut: 107 passed, 1 skipped (ohne webkit).
Entscheidung des Product Owners: Der WebKit-Nachweis für AC-1 läuft über die CI von PR #746; ausgeliefert wird erst bei grüner CI. Lokal ist er nicht prüfbar.
**Implementierer:** F001 behoben.

## Konfirmationen

Confirmation:
  AC: AC-1
  Code reference: engine/sw.vorlage.js:167
  Evidence: merken (:174-173) löscht ein Bild, das die Liste nicht kennt, nach dem put; Liste vor bilderVergessen (:50-52). Chromium-Test grün, RED ohne Fix belegt. WebKit lokal nicht belegt.
  Status: CONFIRMED (Chromium); WebKit AMBIGUOUS

Confirmation:
  AC: AC-2
  Code reference: engine/sw.vorlage.js:180
  Evidence: Gelöscht wird nur, wenn der Pfad nicht in der Liste steht; gültiges Bild bleibt (Test: Eintrag ≥1).
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: engine/sw.vorlage.js:121
  Evidence: fetch-Hörer nur um event-Argument erweitert; 107 passed (bilder_eigen, wackel_654, pwa ohne webkit).
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: engine/sw.vorlage.js:100
  Evidence: umziehen löscht BILDERLISTE; statischer Test test_bilder_eigen.py:1705-1707 grün.
  Status: CONFIRMED

Finding:
  ID: F001
  Severity: MEDIUM
  Category: edge_case
  Code reference: engine/sw.vorlage.js:167
  Description: event.waitUntil steht im try-Block von ausSpeicher. Wirft es (z. B. in einer Engine, die waitUntil nach respondWith anders behandelt), landet der Abruf im catch und die Seite bekommt Fehler/Fallback statt der gelungenen Antwort r.
  Spec requirement: AC-1 — der Abruf selbst ist gelungen (200), in Chromium und WebKit
  Conflict: Nur in Chromium belegt; WebKit-Lauf fehlt (Fix noch nicht in CI).
  Status: BEHOBEN (Runde 3)
  Remediation: WebKit-Lauf in der CI abwarten; zusätzlich absichern mit try { event.waitUntil(...) } catch {} außerhalb des Fetch-try.

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict

═══════════════════════════════════════
VERDICT: VERIFIED
═══════════════════════════════════════
F001 behoben, kein weiterer Fehler. AC-1 in Chromium, AC-2 bis AC-4 bewiesen. Der WebKit-Nachweis zu AC-1 ist lokal nicht möglich; nach Entscheidung des Product Owners erbringt ihn die CI von PR #746, Auslieferung nur bei grüner CI.
Tests: 107 passed, 0 failed, 1 übersprungen (ohne webkit)

## Geprüfte Dateien

- sha256:30efc8596c204cd72e1d0590c01856d7b0f24e3e5167dc39606128e7b8c3f587  engine/sw.vorlage.js

## Prüfbasis

- base: 187972ed57c730ab757fe1133a1a378519ed4881
- blob:906e076d78e45d4b8106ee2099601fa19d4f3a09  engine/sw.vorlage.js
