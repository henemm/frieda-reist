---
entity_id: wal-umschaltung-750
type: bugfix
created: 2026-12-02
updated: 2026-12-02
status: draft
workflow: fix-750-wal-umschaltung
---

# Zwei gleichzeitige erste Zugriffe scheitern an der WAL-Umschaltung (#750)

Grundlage: `docs/context/fix-750-wal-umschaltung.md` (Befund, Nachstellung, Prototyp, Analyse). Vorgänger: #708 (Schema der Kontendatenbank in einer Transaktion; dort gefunden).

## Approval

- [ ] Approved

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reine Technik. Es ändert sich nur, wie `konten.db()` und `reisespeicher.db()` eine neue Datenbank auf WAL umschalten. Keine Änderung an Ontologie, Texten, Oberfläche, Schnittstellen oder Datenformat (kein `nachziehen` nötig). Prüfstelle ADR-0001: berührt den Kern nicht.

## Purpose

Treffen zwei Verbindungen gleichzeitig auf eine noch nicht vorhandene Datenbank, halten beide sie für neu (`neu = not p.exists()`) und schalten beide mit `PRAGMA journal_mode = WAL` um. Die Umschaltung braucht eine exklusive Sperre, der Busy-Handler von SQLite greift dabei nicht: Eine Verbindung bricht sofort mit `sqlite3.OperationalError: database is locked` ab. Künftig wartet sie innerhalb der vorhandenen Wartezeit und gelingt.

## Problem und Befund

Nachgestellt am 2.12.2026 (SQLite 3.53.4, zwei Threads, `threading.Barrier`, frischer Pfad je Runde):

| Datenbank | gescheitert | Ort |
|---|---|---|
| Kontendatenbank (`konten.db()`) | 4–9 von 20 Runden | `engine/konten.py:216` |
| Reisespeicher (`reisespeicher.db()`) | 7–8 von 20 Runden | `engine/reisespeicher.py:171` |

Das Issue nennt nur die Kontendatenbank; der Reisespeicher hat denselben Fehler an derselben Stelle und wird mit behoben. Im Betrieb nur beim allerersten Anlegen einer Instanz denkbar, in Tests, wenn zwei Threads gleichzeitig die erste Anfrage stellen.

## Source

- **File:** `engine/instanz.py`, `engine/konten.py`, `engine/reisespeicher.py`
- **Identifier:** neu `def wal_einschalten(v, frist)`; `konten.db`; `reisespeicher.db`

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `instanz` | Modul | wird von `konten` und `reisespeicher` schon importiert; Heimat des Helfers, kein neues Modul (kein Eintrag in `betrieb/deploy.sh` nötig) |
| `sqlite3.connect(..., timeout=…)` | Plattform | Wartezeit auf Sperren; der Helfer nimmt dieselbe Frist |
| `reisespeicher.db(timeout)` | Funktion | Frist des Schreibwegs; der Helfer bekommt `timeout` als Frist |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `engine/instanz.py` | MODIFY | neuer Helfer `wal_einschalten(v, frist)` (Import `sqlite3`, `time`) |
| `engine/konten.py` | MODIFY | `db()`: `instanz.wal_einschalten(v, 10)` statt `v.execute("PRAGMA journal_mode = WAL")` |
| `engine/reisespeicher.py` | MODIFY | `db(timeout)`: `instanz.wal_einschalten(v, timeout)` statt `v.execute("PRAGMA journal_mode = WAL")` |
| `engine/tests/test_wal_umschaltung_750.py` | CREATE | Tests zu AC-1 bis AC-5 |

Dazu Unterlagen unter `docs/` (Kontext, diese Spec). Unverändert: Schema, Datenformat, Texte, Oberfläche, `betrieb/`.

### Estimated Changes

- Files: 4 (dazu Unterlagen)
- LoC: etwa +100/-2 (überwiegend Test). Grenze ±250.

### Out of Scope

- Sperrdatei oder anderer zweiter Sperrmechanismus neben SQLite.
- Änderungen am Anlegen des Schemas (#708) oder an bestehenden Datenbanken.
- Andere Datenbanken der Engine (keine weitere Stelle schaltet auf WAL um; `journal_mode = DELETE` nur in Sicherungskopien).

## Implementation Details

`instanz.wal_einschalten(v, frist)`: führt `PRAGMA journal_mode = WAL` aus. Scheitert es mit `sqlite3.OperationalError`, dessen Text „locked“ enthält (die andere Verbindung schaltet gerade um), wartet der Helfer 10 ms und versucht es erneut, bis `frist` Sekunden (gemessen mit `time.monotonic`) abgelaufen sind; dann reicht er den letzten Fehler weiter. Jeder andere Fehler geht sofort weiter. Ist die Datenbank inzwischen auf WAL, gelingt der nächste Versuch sofort (Umschalten auf den schon gültigen Modus braucht keine exklusive Sperre). Das Ergebnis des PRAGMA wird wie bisher nicht geprüft.

`konten.db()`: Frist 10 Sekunden, wie `connect(timeout=10)`. `reisespeicher.db(timeout)`: Frist `timeout`, damit der Schreibweg seine Restzeit einhält. Der Aufruf bleibt im Zweig `if neu:`; bestehende Datenbanken laufen den Helfer nie.

Prototyp (Scratchpad, gleiche Logik): je 100 Runden mit 2 und 4 Threads je Datenbank, 0 von 400 gescheitert.

## Acceptance Criteria

- **AC-1:** Given ein frischer Pfad für die Kontendatenbank / When zwei Threads gleichzeitig (Barrier) `konten.db()` aufrufen, 20 Runden mit je frischem Pfad / Then gelingen in jeder Runde beide Aufrufe, und die Datenbank steht auf `wal`. Heute rot.
- **AC-2:** Given ein frischer Pfad für den Reisespeicher / When zwei Threads gleichzeitig `reisespeicher.db()` aufrufen, 20 Runden / Then gelingen in jeder Runde beide Aufrufe, und der Speicher steht auf `wal`. Heute rot.
- **AC-3:** Given eine Datenbank, auf der eine zweite Verbindung eine exklusive Sperre hält und nach 0,2 s freigibt / When `wal_einschalten(v, frist=5)` aufgerufen wird / Then gelingt es, und `journal_mode` ist `wal`.
- **AC-4:** Given die exklusive Sperre wird nicht freigegeben / When `wal_einschalten(v, frist=0.1)` aufgerufen wird / Then kommt `sqlite3.OperationalError` mit „locked“, nach höchstens etwa 1 s (keine Endlosschleife).
- **AC-5:** Given ein Fehler, der nichts mit einer Sperre zu tun hat (z. B. `OperationalError` „disk I/O error“ aus einer Verbindungshülle) / When `wal_einschalten` aufgerufen wird / Then geht der Fehler beim ersten Versuch weiter, ohne Wiederholung.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `engine/tests/test_wal_umschaltung_750.py`:

- [ ] Test 1 (AC-1): GIVEN `FR_KONTEN` auf frischem `tmp_path`-Unterordner je Runde, WHEN zwei Threads nach `threading.Barrier(2)` `konten.db().close()` aufrufen, 20 Runden, THEN keine Ausnahme in irgendeiner Runde und `journal_mode` ist `wal`. Heute rot (Wahrscheinlichkeit, dass 20 Runden ohne Fix zufällig gelingen, unter 0,1 %).
- [ ] Test 2 (AC-2): wie Test 1 mit `FR_SPEICHER` und `reisespeicher.db()`. Heute rot.
- [ ] Test 3 (AC-3): GIVEN eine Datenbank im Modus `delete`, eine zweite Verbindung hält `BEGIN EXCLUSIVE` und gibt per `threading.Timer(0.2)` frei, WHEN `instanz.wal_einschalten(v, 5)` auf einer Verbindung mit `timeout=0`, THEN gelingt es, `journal_mode` ist `wal`. Heute rot (Helfer fehlt).
- [ ] Test 4 (AC-4): GIVEN die Sperre bleibt gehalten, WHEN `instanz.wal_einschalten(v, 0.1)`, THEN `OperationalError` mit „locked“ und Dauer unter 1 s.
- [ ] Test 5 (AC-5): GIVEN eine Verbindungshülle, deren `execute` `OperationalError("disk I/O error")` wirft und die Aufrufe zählt, WHEN `instanz.wal_einschalten(hülle, 5)`, THEN der Fehler kommt sofort, genau ein Aufruf.

Kein Zeitlimit als Nachweis der Behebung: AC-1 und AC-2 prüfen den Zustand (beide gelingen), AC-4 nur eine Obergrenze gegen Endlosschleifen.

## Definition of Done

- [ ] Tests vor der Behebung rot, danach grün
- [ ] `engine/.venv/bin/python -m pytest -q -n auto engine/tests` grün ohne echte Reisen
- [ ] Keine Texte, Datenformate oder Instanz-Schnittstellen geändert
- [ ] CI-Pflichtprüfungen grün, auf `main` ausgeliefert
- [ ] Issue #750 mit Ergebnis kommentiert und geschlossen

## Changelog

- 2026-12-02: Erstfassung (#750).
