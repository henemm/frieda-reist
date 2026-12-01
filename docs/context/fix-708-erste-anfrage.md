# Kontext: Erste Anfrage an den frisch gestarteten Dienst läuft in die 10-Sekunden-Grenze (#708)

Stand 2.12.2026. Meilenstein M7 „Nach dem Start“, wackelige Tests.

## Befund aus der CI (Läufe der letzten Woche, 99 Läufe ausgewertet)

Dieselbe Zeitüberschreitung (`TimeoutError: timed out` in `abruf`, `engine/tests/test_anmeldung.py:42`, `timeout=10`) trat fünfmal auf, jedes Mal im Job `tests (leer)`, und immer bei der **ersten** Anfrage eines Tests an den gerade gestarteten Konnektor:

| Lauf/Versuch | Test | erste Anfrage |
|---|---|---|
| 45704557945/2 | `test_warteliste::test_eintrag_ueber_die_seite_antwort_ist_immer_gleich` | `POST /anmelden` (Schritt adresse) |
| 46124831768/1 | drei Tests in `test_warteliste` hintereinander auf `gw3` (FFF) | `POST /anmelden`, `GET /warteliste/bestaetigen/…` |
| 45714441681/1 | `test_oauth::test_ohne_token_401_mit_zeiger` | `POST /mcp` mit unbekanntem Token (nur Prüfung, 401) |
| 45856056322/2 | `test_infoseite::test_mein_konto_zwei_spalten_ab_tablet` | `POST /anmelden` |

Auch triviale Anfragen (401 ohne Arbeit, 404 für ein unbekanntes Wort) sind betroffen. Die Fortschrittszeilen um die Fehlschläge zeigen einen stark ausgebremsten Runner (72 Tests in 94–117 s statt 10–20 s).

## Was alle ersten Anfragen gemeinsam haben

Jede dieser Anfragen öffnet als Erstes `konten.db()` (`engine/konten.py:205`). Im Test liegt die Kontendatenbank je Test in einem frischen `tmp_path` (`FR_KONTEN`, `engine/tests/test_regeln.py:107`), die erste Anfrage **legt sie also an**: `PRAGMA journal_mode = WAL` und `executescript(SCHEMA)` mit 35 `CREATE …`-Anweisungen. `executescript` läuft im Autocommit-Modus, jede Anweisung ist eine eigene Transaktion; mit der Vorgabe `synchronous=FULL` schreibt SQLite dabei jedes Mal mit `fsync` auf die Platte. Spätere `db()`-Aufrufe ändern nichts (`IF NOT EXISTS`) und schreiben nicht.

Hypothese (noch zu messen): Unter Schreiblast des Runners (Browser, Bildtests, Bauen in parallelen Workern) warten diese vielen `fsync` auf das Rückschreiben fremder Daten; zusammen übersteigt das 10 s. CPU-Last allein würde auch spätere Anfragen treffen.

## Betroffene Dateien

- `engine/konten.py`: `db()`, `SCHEMA`.
- `engine/tests/test_anmeldung.py`: `abruf` (Zeitgrenze 10 s), Fixture `welt`.
- `engine/tests/test_regeln.py`: `Umgebung`, `starten`.
- `.github/workflows/tests.yml`: `pytest -n auto` auf `ubuntu-24.04` (4 Worker).

## Bestehende Muster

- #599 (`engine/tests/test_wackel_599.py`): wackelige Browsertests unter künstlich nachgestellter Last nachgewiesen, dann auf Zustand statt Zeit gewartet.
- #491: Wartefrist erst nach Befund verlängert.
- Vorgabe aus dem Issue: keine längere Wartezeit ohne Befund.

## Risiken

- Die Kontendatenbank ist produktiv; eine Änderung an `db()` gilt für jede Instanz. Ein bestehender Bestand darf nicht anders behandelt werden (Spaltenergänzungen, `user_version`).
- Ein echter Hänger im Dienst muss weiterhin rot werden.

## Analysis

**Type:** Bugfix (unzuverlässiger Test, Ursache gemessen).

**Messung** (Runner `ubuntu-24.04`, Experiment-PR #749, je 30 Wiederholungen, erstes `db()` auf frischem Pfad, Median/Maximum):

| Last | heute (44 fdatasync) | Schema in einer Transaktion (14) | späterer Aufruf | tmpfs |
|---|---|---|---|---|
| Ruhe | 10 / 12 ms | 4 / 5 ms | 0,6 ms | ≤ 2 ms |
| CPU (8 Schleifen) | 78 / 175 ms | 4 / 4 ms | 1,0 ms | ≤ 3 ms |
| Schreiblast (2× dd, IO-Druck ≈ 78 %) | 408 / 2182 ms | 93 / 163 ms | 0,9 / 1,6 ms | ≤ 2 ms |

Root Cause bestätigt: Das Anlegen der Kontendatenbank in der ersten Anfrage (35 `CREATE` im Autocommit, je mit fsync) wird unter Schreiblast des Runners sekundenlang; spätere Anfragen und reine CPU-Last nicht. Die echte Last im vollen Lauf (Browser, Bildtests, 4 Worker) ist höher als in der Messung, daher die 10 s.

**Affected Files:**
- `engine/konten.py` (MODIFY): `db()` führt `SCHEMA` in einer Transaktion aus (`executescript("BEGIN;" + SCHEMA + "COMMIT;")`). Gilt für jede Instanz; bestehende Datenbanken: nur lesende `IF NOT EXISTS`, kein Schreibvorgang (Messung „späterer Aufruf“ unverändert).
- `engine/tests/test_regeln.py` (MODIFY): `Umgebung.__init__` legt die Kontendatenbank nach dem Setzen von `FR_KONTEN` an, bevor der Konnektor startet (Zustand statt Zeit). Kein Test erwartet eine fehlende Datenbank (grep).
- `engine/tests/test_konten_anlegen_708.py` (CREATE): RED-Tests: (1) Anlegen auf frischem Pfad in höchstens wenigen Transaktionen (Trace der Anweisungen über eine umhüllte `sqlite3.connect`), alle Tabellen vorhanden, zweiter Aufruf läuft; (2) bestehende Datenbank alten Stands (ohne Spalte `sprache`, `user_version` 0) wird wie bisher ergänzt; (3) `Umgebung` hat die Kontendatenbank schon vor der ersten Anfrage.

**Scope/Risk:** 3 Dateien, ca. 60 LoC (überwiegend Test). Risiko niedrig bis mittel: `db()` ist produktiv, die Änderung betrifft nur, wie das Schema geschrieben wird.

**Verworfen:** Zeitgrenze erhöhen (Issue-Vorgabe, verdeckt), tmpfs in der CI (gilt nicht auf den Servern der Instanzen, löst die Ursache nicht).

**Open Questions:** keine. Bestätigung im Betrieb: die nächsten CI-Läufe.
