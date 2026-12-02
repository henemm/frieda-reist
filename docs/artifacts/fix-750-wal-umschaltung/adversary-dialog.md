# Adversary Dialog — fix-750-wal-umschaltung
Spec: docs/specs/tests/wal-umschaltung-750.md
Datum: 2026-12-02 01:59

## Checkliste
- [x] **AC-1:** Given ein frischer Pfad für die Kontendatenbank / When zwei Threads gleichzeitig (Barrier) `konten.db()` aufrufen, 20 Runden mit je frischem Pfad / Then gelingen in jeder Runde beide Aufrufe, und die Datenbank steht auf `wal`. Heute rot.
- [x] **AC-2:** Given ein frischer Pfad für den Reisespeicher / When zwei Threads gleichzeitig `reisespeicher.db()` aufrufen, 20 Runden / Then gelingen in jeder Runde beide Aufrufe, und der Speicher steht auf `wal`. Heute rot.
- [x] **AC-3:** Given eine Datenbank, auf der eine zweite Verbindung eine exklusive Sperre hält und nach 0,2 s freigibt / When `wal_einschalten(v, frist=5)` aufgerufen wird / Then gelingt es, und `journal_mode` ist `wal`.
- [x] **AC-4:** Given die exklusive Sperre wird nicht freigegeben / When `wal_einschalten(v, frist=0.1)` aufgerufen wird / Then kommt `sqlite3.OperationalError` mit „locked“, nach höchstens etwa 1 s (keine Endlosschleife).
- [x] **AC-5:** Given ein Fehler, der nichts mit einer Sperre zu tun hat (z. B. `OperationalError` „disk I/O error“ aus einer Verbindungshülle) / When `wal_einschalten` aufgerufen wird / Then geht der Fehler beim ersten Versuch weiter, ohne Wiederholung.

## Dialog

### Runde 1
**Adversary:** Beweis je AC? Test-Lauf: `test_wal_umschaltung_750.py` 5 passed (adversary-test-output.txt). Negativkontrolle: Helfer durch das alte nackte PRAGMA ersetzt, 20 Runden mit 2 Threads: Kontendatenbank 4, Reisespeicher 6 Runden rot. Die Tests sind also nicht trivial grün. Eigene Probe: 100 Runden mit je 2, 4 und 8 Threads, beide Datenbanken, 0 von 600 Fehlern; Reisespeicher mit timeout=0.3 und 4 Threads: 0 von 100.
**Implementierer:** (Code) `engine/instanz.py:147` wal_einschalten: Schleife, nur bei „locked“ und vor Fristende Wiederholung, sonst raise. Aufruf `engine/konten.py:216` (Frist 10) und `engine/reisespeicher.py:171` (Frist timeout).

### Runde 2
**Adversary:** Folgesperren? `reisespeicher.db()` führt danach `executescript(SCHEMA)` ohne BEGIN IMMEDIATE aus (`engine/reisespeicher.py:172`). Probe mit 8 Threads, 100 Runden: kein Fehler; die Schreibsperre läuft über den normalen Busy-Handler (timeout), kein Befund. Bestehende Datenbank: Helfer durch eine Funktion ersetzt, die wirft; zweiter db()-Aufruf gelingt, der Helfer läuft nie (`if neu:`). Frist: Sperre dauerhaft, frist=0.3: OperationalError locked nach 0,37 s, keine Endlosschleife. Flakiness: Testdatei plus test_konten 5 mal mit -n auto: stets grün (39 passed). Sonderfall: Frist 0 oder negativ (reisespeicher.db(timeout=0)): genau ein Versuch, dann Fehler, entspricht dem Vertrag.
**Implementierer:** Keine Gegenrede; geringfügige Frist-Überschreitung (0,07 s, Schlaf 10 ms plus Schedulerjitter) ist laut Spec zulässig („etwa“).

## Findings
Finding:
  ID: F001
  Severity: LOW
  Category: edge_case
  Code reference: engine/instanz.py:159
  Description: Die Schleife schläft 10 ms auch kurz vor Fristende, die Frist kann um wenige Dutzend ms überschritten werden (gemessen 0,37 s bei 0,3).
  Spec requirement: AC-4 — höchstens etwa 1 s
  Conflict: Keiner, nur Hinweis; AC-4 erfüllt.
  Remediation: Keine nötig.

## Confirmations
Confirmation:
  AC: AC-1
  Code reference: engine/konten.py:216
  Evidence: Test 1 grün, 0/600 Fehler bei 2/4/8 Threads; ohne Helfer 4/20 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: engine/reisespeicher.py:171
  Evidence: Test 2 grün, 0/600 Fehler; ohne Helfer 6/20 rot; Folge-executescript ohne Fehler.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: engine/instanz.py:154
  Evidence: Test 3 grün: Wiederholung bei „locked“ bis Sperre frei, danach wal.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: engine/instanz.py:157
  Evidence: Test 4 grün; Probe mit frist 0.3 endet nach 0,37 s mit „database is locked“.
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: engine/instanz.py:157
  Evidence: Test 5 grün: genau ein Aufruf bei „disk I/O error“ (Bedingung `"locked" not in str(fehler)` löst raise aus).
  Status: CONFIRMED

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)


## Verdict

═══════════════════════════════════════
VERDICT: VERIFIED
═══════════════════════════════════════
Tests: 5 passed (neue Datei), 39 passed mit test_konten, 0 failed, 0 übersprungen
Edge cases: 2/4/8 Threads, bestehende Datenbank, Frist, Folge-executescript, -n auto: keine gebrochen
Regressions: None found
Checklist: 5/5 points proven

## Geprüfte Dateien

- sha256:e69c557fc3bf8a4301cbb1fd8e4c73306c291a5bd42755ca14ffc3e610433499  engine/instanz.py
- sha256:a804668a07b31f5f619c38e7d84c8dfc2ac103ce67c564dca827385c997884f3  engine/konten.py
- sha256:dab829ecd58fd18bb4c91a121d7c32d22f7486edafa9bd07b2df54e5e0991aa8  engine/reisespeicher.py

## Prüfbasis

- base: 64f6cd2f1dc84fae99e4101d505c447d2da110bc
- blob:c703ab9815688519756c6c8b973eccb12b29eecd  engine/instanz.py
- blob:2dffb6001b1b6656c41dcc582f280b68d7f7dc72  engine/konten.py
- blob:664b24deb390948404395fc5511c2f7952840b2f  engine/reisespeicher.py

## Geprüfte Dateien

- sha256:e69c557fc3bf8a4301cbb1fd8e4c73306c291a5bd42755ca14ffc3e610433499  engine/instanz.py
- sha256:a804668a07b31f5f619c38e7d84c8dfc2ac103ce67c564dca827385c997884f3  engine/konten.py
- sha256:dab829ecd58fd18bb4c91a121d7c32d22f7486edafa9bd07b2df54e5e0991aa8  engine/reisespeicher.py

## Prüfbasis

- base: 64f6cd2f1dc84fae99e4101d505c447d2da110bc
- blob:c703ab9815688519756c6c8b973eccb12b29eecd  engine/instanz.py
- blob:2dffb6001b1b6656c41dcc582f280b68d7f7dc72  engine/konten.py
- blob:664b24deb390948404395fc5511c2f7952840b2f  engine/reisespeicher.py
