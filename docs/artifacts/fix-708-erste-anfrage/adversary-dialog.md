# Adversary Dialog — fix-708-erste-anfrage
Spec: docs/specs/tests/erste-anfrage-708.md
Datum: 2026-12-02 00:47

## Checkliste
- [x] **AC-1:** Given ein frischer Pfad / When `konten.db()` die Datenbank anlegt / Then schreibt es das Schema in einer Transaktion: höchstens 3 Schreibtransaktionen (gezählt über den Trace der Anweisungen). Heute rot (35 Autocommits).
- [x] **AC-2:** Given das Anlegen auf frischem Pfad / When es fertig ist / Then existieren alle Tabellen aus `SCHEMA` (`sqlite_master`), `user_version` ist 1, `journal_mode` ist `wal`, und ein zweiter `db()`-Aufruf gelingt.
- [x] **AC-3:** Given eine bestehende Datenbank alten Stands (Tabelle `konten` ohne Spalte `sprache`, `user_version` 0, ein Konto) / When `db()` sie öffnet / Then ist die Spalte `sprache` vorhanden, das Konto hat die Vorgabesprache, und `user_version` ist 1 (wie bisher).
- [x] **AC-4:** Given `Umgebung` ist konstruiert / When noch keine Anfrage gestellt wurde / Then existiert `konten.pfad()` bereits. Heute rot.
- [x] **AC-5:** Given die Änderung / When `abruf` in `test_anmeldung.py` geprüft wird / Then bleibt die Zeitgrenze 10 s unverändert.

## Dialog

### Runde 1
**Adversary:** Beweis je AC gefordert. Lauf: test_konten_anlegen_708, test_konten, test_regeln, test_warteliste, test_oauth = 185 passed, 0 failed. Angriff: Skript scheitert mittendrin (SCHEMA + kaputte Anweisung).
**Implementierer:** AC-1/2: engine/konten.py:217-218 BEGIN IMMEDIATE, SCHEMA, COMMIT nur wenn neu. AC-3: else-Zweig (konten.py:219-220) ist die alte Zeile. AC-4: Umgebung ruft konten.db().close(). AC-5: abruf timeout=10.

Confirmation:
  AC: AC-1
  Code reference: engine/konten.py:217
  Evidence: Schema in einem BEGIN IMMEDIATE/COMMIT; Test zaehlt Trace (keine CREATE ausserhalb, hoechstens 3 BEGIN), gruen.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: engine/konten.py:214
  Evidence: WAL-Umschaltung davor und user_version-Setzen (konten.py:235-240) unveraendert; Test prueft Tabellen, user_version 1, wal, zweiten Aufruf.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: engine/konten.py:219
  Evidence: Bestehende Datei (neu False) nimmt den unveraenderten Autocommit-Pfad; ALTER-Versuche und user_version-Block danach unveraendert; Test alter Stand gruen.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: engine/tests/test_regeln.py:109
  Evidence: konten.db().close() nach setenv FR_KONTEN, vor Konnektorstart; Test gruen.
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: engine/tests/test_anmeldung.py:45
  Evidence: HTTPConnection(..., timeout=10) unveraendert, nicht im Diff.
  Status: CONFIRMED

Finding:
  ID: F001
  Severity: MEDIUM
  Category: regression
  Code reference: engine/konten.py:217
  Description: Scheitert das Skript BEGIN IMMEDIATE ... mittendrin (Reproduktion: SCHEMA plus "CREATE TABLE kaputt (;"), bleibt die Transaktion offen; die Verbindung v wird nicht geschlossen und haelt die Schreibsperre, bis der Garbage Collector sie freigibt. Ein zweiter db()-Aufruf im selben Prozess lief 10,7 s in "database is locked" (mit gc.collect() davor sofort ok). Vorher (Autocommit) blieb nach einem Fehler keine Sperre.
  Spec requirement: Purpose/Scope, nur das Anlegen schneller, Verhalten sonst unveraendert
  Conflict: Neuer Fehlerpfad (Platte voll, I/O-Fehler) kann den Dienst bis zur GC-Freigabe blockieren; danach ist die Datei da, der naechste Aufruf nimmt neu=False und legt das Schema ohne Transaktion an.
  Remediation: Anlegen in try/except: bei Ausnahme v.close() und erneut werfen.

### Runde 2
**Adversary:** Wechselwirkung BEGIN IMMEDIATE / busy timeout / WAL: 8 Threads legen gleichzeitig eine frische Datenbank an (15 Pfade, 3 Laeufe): vereinzelt "database is locked", Traceback jedes Mal bei konten.py:216 (PRAGMA journal_mode = WAL), nie in Zeile 218. Das ist der bekannte Wettlauf #750, kein Befund dieses Tickets. BEGIN IMMEDIATE wartet bis timeout=10.
**Implementierer:** F001 offen; kleiner Fix moeglich, siehe Remediation.


### Runde 3 (Nachpruefung F001)
**Adversary:** Fix gelesen: engine/konten.py:218-222 faengt BaseException um executescript, schliesst v, wirft erneut. Eigene Reproduktion (kaputte Anweisung am Schema-Ende, dann zweiter db()-Aufruf): ohne gc.collect() jetzt "retry ok" nach 3 ms (vorher 10,7 s "database is locked"). Fehlerfreier Pfad unveraendert; nur der Zweig neu=True betroffen. Lauf: 186 passed, 0 failed (adversary-test-output.txt).
**Implementierer:** F001 behoben, Test test_gescheitertes_anlegen_haelt_keine_sperre (engine/tests/test_konten_anlegen_708.py:101).

Confirmation:
  AC: AC-1
  Code reference: engine/konten.py:219
  Evidence: Schema weiterhin in einer Transaktion; F001 behoben durch close() und raise in engine/konten.py:220-222.
  Status: CONFIRMED

F001 Status: FIXED (Code reference: engine/konten.py:221)

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict

═══════════════════════════════════════
VERDICT: VERIFIED
═══════════════════════════════════════
Tests: 186 passed, 0 failed, 0 uebersprungen
Edge cases: Scheitern mitten im Anlegen behoben, WAL-Wettlauf ist ausgegliedert (750)
Regressions: keine
Proven points: 5/5

## Geprüfte Dateien

- sha256:74b472b9daef6fb4541fbec2cce18e16ecc9590e6e8bad351bda70e03a95644b  engine/konten.py
- sha256:2f74bec4660c932f6028651e2f93b73e6c70e8772e666b31aa7d30d72e788296  engine/tests/test_anmeldung.py
- sha256:29f6fe55f66545c429bce271fd2784d77e5693d52f2aba994d17d54cdf35da53  engine/tests/test_regeln.py

## Prüfbasis

- base: 489f59a94c5ac636743f576c54cc5284acb40c45
- blob:9bfcca5751f15ea49b701447512a29438b6d377c  engine/konten.py
- blob:36df6030b7653fb73112e6427d00b8741733f162  engine/tests/test_anmeldung.py
- blob:eef5ff7d27cb7528ab482fde067f033d20731054  engine/tests/test_regeln.py
