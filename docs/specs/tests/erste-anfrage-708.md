---
entity_id: erste-anfrage-708
type: bugfix
created: 2026-12-02
updated: 2026-12-02
status: draft
workflow: fix-708-erste-anfrage
---

# Erste Anfrage an den frisch gestarteten Dienst läuft in die 10-Sekunden-Grenze (#708)

Grundlage: `docs/context/fix-708-erste-anfrage.md` (Befund, Messung, Analyse). Verwandt: #599 (wackelige Browsertests, auf Zustand statt Zeit gewartet), #491 (Wartefrist erst nach Befund).

## Approval

- [ ] Approved

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reine Technik. Es ändert sich nur, wie `konten.db()` das Schema beim Anlegen schreibt, und wann die Testumgebung die Kontendatenbank anlegt. Keine Änderung an Ontologie, Texten, Oberfläche, Schnittstellen oder Datenformat. Prüfstelle ADR-0001: berührt den Kern nicht.

## Purpose

In der CI lief die erste Anfrage eines Tests an den frisch gestarteten Konnektor fünfmal in die Zeitgrenze von 10 Sekunden (`abruf` in `test_anmeldung.py`), immer im Job `tests (leer)`. Ursache ist das Anlegen der Kontendatenbank in dieser ersten Anfrage: 35 `CREATE`-Anweisungen im Autocommit, jede mit eigenem `fsync`, werden unter Schreiblast des Runners sekundenlang. Künftig schreibt `db()` das Schema in einer Transaktion, und die Testumgebung legt die Datenbank an, bevor die erste Anfrage kommt.

## Problem und Messbefund

Zeitüberschreitung (`TimeoutError: timed out`, `timeout=10`) jeweils bei der ersten Anfrage eines Tests:

| Lauf/Versuch | Test | erste Anfrage |
|---|---|---|
| 45704557945/2 | `test_warteliste::test_eintrag_ueber_die_seite_antwort_ist_immer_gleich` | `POST /anmelden` (Schritt adresse) |
| 46124831768/1 | drei Tests in `test_warteliste` hintereinander | `POST /anmelden`, `GET /warteliste/bestaetigen/…` |
| 45714441681/1 | `test_oauth::test_ohne_token_401_mit_zeiger` | `POST /mcp` mit unbekanntem Token (401) |
| 45856056322/2 | `test_infoseite::test_mein_konto_zwei_spalten_ab_tablet` | `POST /anmelden` |

Messung (Runner `ubuntu-24.04`, Experiment-PR #749, je 30 Wiederholungen, erstes `db()` auf frischem Pfad, Median/Maximum):

| Last | heute (44 fdatasync) | Schema in einer Transaktion (14) | späterer Aufruf | tmpfs |
|---|---|---|---|---|
| Ruhe | 10 / 12 ms | 4 / 5 ms | 0,6 ms | ≤ 2 ms |
| CPU (8 Schleifen) | 78 / 175 ms | 4 / 4 ms | 1,0 ms | ≤ 3 ms |
| Schreiblast (2× dd, IO-Druck ≈ 78 %) | 408 / 2182 ms | 93 / 163 ms | 0,9 / 1,6 ms | ≤ 2 ms |

Root Cause: Das Anlegen im Autocommit wird unter Schreiblast sekundenlang; spätere Anfragen und reine CPU-Last nicht. Die echte Last im vollen Lauf (Browser, Bildtests, vier Worker) ist höher als in der Messung.

## Source

- **File:** `engine/konten.py`, `engine/tests/test_regeln.py`
- **Identifier:** `def db` (mit `SCHEMA`); `Umgebung.__init__`

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `konten.SCHEMA` | Konstante | die `CREATE … IF NOT EXISTS`-Anweisungen; Inhalt unverändert |
| `konten.pfad()` | Funktion | Ort der Kontendatenbank (`FR_KONTEN`); unverändert |
| `sqlite3.connect` | Plattform | Verbindung; im Test umhüllt, um Anweisungen mitzuzählen |
| `test_anmeldung.abruf` | Testhilfe | Zeitgrenze 10 s; bleibt unverändert |
| `test_regeln.Umgebung`, `starten` | Testhilfe | startet den Konnektor je Test mit frischem `tmp_path` |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `engine/konten.py` | MODIFY | `db()`: beim Anlegen `executescript("BEGIN IMMEDIATE;" + SCHEMA + "COMMIT;")`, sonst wie bisher; alles andere unverändert (WAL-Umschaltung davor, `ALTER`-Versuche, `user_version` danach) |
| `engine/tests/test_regeln.py` | MODIFY | `Umgebung.__init__`: nach `monkeypatch.setenv("FR_KONTEN", …)` sofort `konten.db().close()`, bevor der Konnektor startet |
| `engine/tests/test_konten_anlegen_708.py` | CREATE | Tests zu AC-1 bis AC-5 |

Dazu Unterlagen unter `docs/` (Kontext, diese Spec). Unverändert bleiben `SCHEMA`-Inhalt, Datenformat (kein `nachziehen` nötig), Texte, Oberfläche, `betrieb/` und `.github/workflows/tests.yml`.

### Estimated Changes

- Files: 3 (dazu Unterlagen)
- LoC: etwa +60/-2 (überwiegend Test). Grenze ±250.

### Out of Scope

- Längere Zeitgrenze in `abruf` (Vorgabe aus dem Issue, würde nur verdecken).
- tmpfs in der CI (gilt nicht auf den Servern der Instanzen, löst die Ursache nicht).
- Änderung an `SCHEMA`, an den Spaltenergänzungen oder an `user_version`.

## Implementation Details

Änderung 1, `engine/konten.py`, `db()`: Beim Anlegen einer neuen Datenbank läuft das Schema als `executescript("BEGIN IMMEDIATE;" + SCHEMA + "COMMIT;")`, also in einer Transaktion statt 35 Autocommits; `IMMEDIATE`, damit eine zweite Verbindung auf die Sperre wartet, statt mit „database is locked“ abzubrechen. Eine bestehende Datenbank läuft wie bisher (`executescript(SCHEMA)`). Die Reihenfolge in `db()` bleibt: zuerst `PRAGMA journal_mode = WAL` (kann nicht in einer Transaktion laufen), dann das Schema, dann die `ALTER`-Versuche für ältere Stände, zuletzt `user_version`. Auf einer bestehenden Datenbank sind alle Anweisungen `IF NOT EXISTS` und schreiben nicht; der Bestand wird nicht anders behandelt als bisher. Das gilt für jede Instanz.

Änderung 2, `engine/tests/test_regeln.py`, `Umgebung.__init__`: Nach dem Setzen von `FR_KONTEN` ruft die Umgebung `konten.db().close()` auf, bevor der Konnektor startet. Die Datenbank besteht damit vor der ersten Anfrage (Zustand statt Zeit). Kein Test erwartet eine fehlende Datenbank (per grep geprüft).

Ein echter Hänger im Dienst wird weiterhin rot: Die Zeitgrenze bleibt bei 10 s.

## Acceptance Criteria

- **AC-1:** Given ein frischer Pfad / When `konten.db()` die Datenbank anlegt / Then schreibt es das Schema in einer Transaktion: höchstens 3 Schreibtransaktionen (gezählt über den Trace der Anweisungen). Heute rot (35 Autocommits).
- **AC-2:** Given das Anlegen auf frischem Pfad / When es fertig ist / Then existieren alle Tabellen aus `SCHEMA` (`sqlite_master`), `user_version` ist 1, `journal_mode` ist `wal`, und ein zweiter `db()`-Aufruf gelingt.
- **AC-3:** Given eine bestehende Datenbank alten Stands (Tabelle `konten` ohne Spalte `sprache`, `user_version` 0, ein Konto) / When `db()` sie öffnet / Then ist die Spalte `sprache` vorhanden, das Konto hat die Vorgabesprache, und `user_version` ist 1 (wie bisher).
- **AC-4:** Given `Umgebung` ist konstruiert / When noch keine Anfrage gestellt wurde / Then existiert `konten.pfad()` bereits. Heute rot.
- **AC-5:** Given die Änderung / When `abruf` in `test_anmeldung.py` geprüft wird / Then bleibt die Zeitgrenze 10 s unverändert.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `engine/tests/test_konten_anlegen_708.py`:

- [ ] Test 1 (AC-1): GIVEN `konten.sqlite3.connect` ist per `monkeypatch` durch eine Hülle ersetzt, die `set_trace_callback` setzt und mitzählt, WHEN `konten.db()` auf frischem Pfad die Datenbank anlegt, THEN gibt es höchstens 3 Schreibtransaktionen (Zählung der `BEGIN`/`COMMIT` bzw. der Anweisungen außerhalb einer Transaktion). Heute rot.
- [ ] Test 2 (AC-2): GIVEN frischer Pfad, WHEN `db()` angelegt hat, THEN stehen alle Tabellen aus `SCHEMA` in `sqlite_master`, `user_version` ist 1, `journal_mode` ist `wal`, und ein zweiter `db()`-Aufruf gelingt.
- [ ] Test 3 (AC-3): GIVEN eine Datenbank alten Stands (Tabelle `konten` ohne `sprache`, `user_version` 0, ein Konto), WHEN `db()` aufgerufen wird, THEN ist die Spalte `sprache` da, das Konto hat die Vorgabesprache, und `user_version` ist 1.
- [ ] Test 4 (AC-4): GIVEN eine neu konstruierte `Umgebung`, WHEN direkt danach `konten.pfad().exists()` geprüft wird, THEN ist es wahr. Heute rot.
- [ ] Test 5 (AC-5): GIVEN der Quelltext von `test_anmeldung.py`, WHEN `abruf` gelesen wird, THEN steht dort weiterhin `timeout=10`.

Kein längeres Zeitlimit: Der Nachweis ist die Zahl der Schreibvorgänge und der Zustand vor der ersten Anfrage, nicht eine Zeitmessung.

## Definition of Done

- [ ] Tests 1 und 4 vor der Behebung rot, danach grün
- [ ] `engine/.venv/bin/python -m pytest -q -n auto engine/tests` grün ohne echte Reisen
- [ ] Keine Texte, Datenformate oder Instanz-Schnittstellen geändert
- [ ] CI-Pflichtprüfungen grün, auf `main` ausgeliefert
- [ ] Bestätigung im Betrieb: die nächsten CI-Läufe ohne diese Zeitüberschreitung
- [ ] Issue #708 mit Ergebnis kommentiert und geschlossen

## Changelog

- 2026-12-02: Erstfassung (#708).
- 2026-12-02: Umsetzung verfeinert: Transaktion nur beim Anlegen, mit `BEGIN IMMEDIATE`; älterer Wettlauf bei der WAL-Umschaltung als #750 ausgegliedert.
