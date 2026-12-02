# Kontext: fix-750-wal-umschaltung (#750)

## Request Summary
Zwei gleichzeitige erste Zugriffe auf eine noch nicht vorhandene SQLite-Datenbank halten sie beide für neu
(`neu = not p.exists()`) und schalten beide mit `PRAGMA journal_mode = WAL` um. Die Umschaltung braucht eine
exklusive Sperre; der Busy-Handler greift dabei nicht, eine Verbindung bricht sofort mit
`sqlite3.OperationalError: database is locked` ab.

## Nachgestellt (2.12.2026, SQLite 3.53.4, zwei Threads mit `threading.Barrier`, je 20 Runden)
- `konten.db()`: 4–9 von 20 Runden scheitern, Traceback endet in `engine/konten.py:216` (`PRAGMA journal_mode = WAL`).
- `reisespeicher.db()`: 7–8 von 20 Runden scheitern, Traceback endet in `engine/reisespeicher.py:171`, gleiches Muster.
  Das Issue nennt nur die Kontendatenbank; der Reisespeicher hat denselben Fehler (gleiche Zeilen, gleiche Ursache).

## Related Files
- `engine/konten.py` `db()` (Z. 204–242): Anlegen, WAL, Schema in `BEGIN IMMEDIATE` (#708).
- `engine/reisespeicher.py` `db(timeout=10)` (Z. 155–182): Anlegen, WAL, Schema, Authorizer.
- `engine/instanz.py`: von beiden importiert (Pfade der Instanz) – möglicher Ort für einen gemeinsamen Helfer.
- `engine/tests/test_konten_anlegen_708.py`: Tests zum Anlegen der Kontendatenbank (#708).

## Existing Patterns
- Reisespeicher fängt `OperationalError` beim ALTER TABLE ab, wenn „ein anderer Prozess schneller war“ (Z. 174–178).
- Wartezeit auf Sperren: `sqlite3.connect(..., timeout=10)`; Reisespeicher reicht `timeout` durch (Schreibweg-Frist).

## Dependencies / Dependents
- Jede Anfrage an Konnektor und Rückmeldedienst öffnet `konten.db()`; Schreibweg und Veröffentlichen öffnen `reisespeicher.db()`.
- Kein neues Modul nötig (sonst Eintrag in `betrieb/deploy.sh`).

## Existing Specs
- Keine eigene Spec zum Anlegen; #708 (Schema in einer Transaktion) ist der Vorgänger.

## Risks
- Wiederholschleife darf nicht endlos laufen: an die vorhandene Wartezeit (`timeout`) binden.
- Andere `OperationalError` (kein „locked“) müssen weiter sofort durchschlagen.
- Wackelige Tests vermeiden: Test mit Barrier und mehreren Runden, deterministisch grün nach dem Fix.

## Analysis

**Type:** Bug (Ursache belegt, nachgestellt, s. o.)

**Affected Files**
| Datei | Change | Grund |
|---|---|---|
| `engine/instanz.py` | MODIFY | gemeinsamer Helfer `wal_einschalten(v, frist)` (beide Datenbanken importieren `instanz`; kein neues Modul) |
| `engine/konten.py` | MODIFY | `db()`: Helfer statt `v.execute("PRAGMA journal_mode = WAL")`, Frist 10 s wie `connect` |
| `engine/reisespeicher.py` | MODIFY | `db(timeout)`: Helfer mit `timeout` als Frist (Schreibweg-Frist bleibt gewahrt) |
| `engine/tests/test_wal_umschaltung_750.py` | CREATE | gleichzeitiges Anlegen beider Datenbanken; Helfer: wartet, gibt nach Frist auf, reicht andere Fehler durch |

**Scope/Risk:** 3 Dateien Code (~25 LoC) + 1 Testdatei (~90 LoC). Risiko niedrig: nur der Pfad „Datenbank neu“ ändert sich, bestehende Datenbanken laufen den Helfer nie.

**Technical Approach:** `PRAGMA journal_mode = WAL` bei `OperationalError` mit „locked“ alle 10 ms wiederholen, bis die Frist abläuft; dann den Fehler weiterreichen. Andere Fehler sofort weiterreichen. Ist die Datenbank inzwischen von der anderen Verbindung umgeschaltet, gelingt die Wiederholung sofort (Umschalten auf WAL bei WAL ist ohne Sperre).

**Prototyp (Scratchpad, Verbindungsklasse mit Wiederholung):** je 100 Runden, 2 und 4 Threads, beide Datenbanken: 0 von 400 gescheitert, 7–44 Wiederholungen je 100 Runden. Ohne Wiederholung: 20–45 % der Runden gescheitert.

**Verworfene Varianten**
| Variante | Warum nicht |
|---|---|
| Nur bei Fehler `PRAGMA journal_mode` lesen und `wal` hinnehmen (Vorschlag im Issue) | Liest während der Umschaltung u. U. noch `delete` und bricht dann trotzdem ab; Wiederholen deckt den Fall mit ab |
| Datei mit Sperrdatei (`fcntl`) exklusiv anlegen | Mehr Code, zweiter Sperrmechanismus neben SQLite |
| Nur `konten.py` reparieren | Reisespeicher hat denselben Fehler (nachgestellt); Schreibweg und Veröffentlichen könnten ihn beim ersten Anlegen treffen |

**Tests (RED vor dem Fix):** 20 Runden mit Barrier je Datenbank (Wahrscheinlichkeit, dass alle 20 ohne Fix zufällig gelingen, < 0,1 %); Helfer deterministisch: eine zweite Verbindung hält eine exklusive Sperre 0,2 s → Helfer gelingt; Frist 0,05 s bei gehaltener Sperre → `OperationalError`; geschlossene Verbindung (`ProgrammingError`) bzw. Nicht-„locked“-Fehler → sofort durchgereicht.

**Open Questions:** keine (rein technisch, keine Produktfrage).
