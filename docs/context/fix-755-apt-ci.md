# Kontext: fix-755-apt-ci (#755)

## Anfrage
Lauf auf `main` vom 1.12.2026 wurde in `tests (leer)` rot, weil apt im Schritt „Python-Pakete“ `nginx-core` nicht vom
Ubuntu-Spiegel laden konnte (`Connection failed`, Exit 100). Kein Test war rot. Ziel: kurzer Spiegelausfall macht die
Pflichtprüfung nicht mehr rot.

## Betroffene Dateien
- `.github/workflows/tests.yml`, Schritt „Python-Pakete“ (Zeilen ~60–64): `apt-get update` + `apt-get install libcairo2 nginx-core`,
  ein Versuch, kein Ausweichen.
- `engine/tests/test_ci_workflow.py`: Struktur-Tests des CI-Ablaufs (Zeitgrenzen #356/#390, Paket-Cache #496, Ausweichen #523).

## Bestehende Muster
- `apt-Zeitgrenzen` (#356, #390, #496): `Acquire::Retries 3`, Timeouts 30 s, Lock-Timeout, Pakete bleiben im Archiv.
  Retries greifen innerhalb eines apt-Laufs; bei abgewiesener Verbindung zum Spiegel scheitert der Lauf dennoch.
- Paket-Cache (#496): `~/apt-pakete` wird vor jedem apt nach `/var/cache/apt/archives` kopiert und nach dem
  Playwright-Schritt gespeichert (nur ohne Cache-Treffer). Damit liegen auch `nginx-core`/`libcairo2` samt Abhängigkeiten im Cache,
  da „Python-Pakete“ vor „Paket-Cache füllen“ läuft.
- Ausweichen im Playwright-Schritt (#523): nach zwei gescheiterten Versuchen die noch nicht installierten `.deb` aus
  `~/apt-pakete` mit `apt-get install --no-download --no-install-recommends` installieren; nie ein installiertes Paket herabstufen.

## Warum apt trotz Cache lud
Nach `apt-get update` war eine neuere Fassung (`nginx-core 1.24.0-2ubuntu7.21`) Kandidat als die im Cache; apt lädt dann.
`--no-download` mit Paketnamen hilft deshalb nicht; die Cache-Dateien müssen als Pfade übergeben werden (wie #523).

## Abhängigkeiten
- Ohne Cache-Treffer (neuer Schlüssel nach Playwright-Update) gibt es kein Ausweichen; dann bleibt nur die Wiederholung.
- `test_betrieb.py` braucht `nginx` (Prüfung der Vorlagen), libcairo2 die Bildverarbeitung.

## Risiken
- Pflichtprüfung für `main`: ein Fehler im Ablauf blockiert jede Auslieferung. Änderung nur in der CI, nicht auf Instanzen.
- Ausweichen darf Fehler nicht verdecken, wenn weder Wiederholung noch Cache helfen: dann weiterhin rot mit klarer Meldung.

## Analysis

**Type:** Bugfix (Robustheit der CI), Ursache belegt: `.github/workflows/tests.yml:62-63`, ein einziger apt-Lauf ohne
Wiederholung und ohne Ausweichen. Der Paket-Cache (Schlüssel vom 10.11.2026, `nginx-core` seit 1.11. im Schritt) enthält
`nginx-core`, `libcairo2` und ihre Abhängigkeiten, weil „Paket-Cache füllen“ das ganze apt-Archiv nach beiden Schritten sichert.

**Affected Files:**
- `.github/ci/pakete-aus-cache.sh` (CREATE): das Ausweichen aus #523 als eigenes Skript (fehlende `.deb` aus `~/apt-pakete`
  mit `--no-download --no-install-recommends`, nie herabstufen, laufendes `apt-get` vorher beenden). Eine Quelle für beide Schritte.
- `.github/workflows/tests.yml` (MODIFY): „Python-Pakete“ mit zwei Versuchen (`apt-get update` und `install`, Pause dazwischen),
  danach Ausweichen über das Skript, wenn ein Cache-Treffer da ist; sonst rot mit `::error::`. Playwright-Schritt ruft dasselbe Skript.
- `engine/tests/test_ci_workflow.py` (MODIFY): Tests für Wiederholung und Ausweichen im Schritt „Python-Pakete“, Test von #523 auf das Skript umstellen.

**Scope/Risk:** 3 Dateien, ~50 LoC. Risiko mittel: Pflichtprüfung für `main`; Fehler im Ablauf zeigt sich aber sofort im eigenen PR-Lauf.

**Technical Approach:** Muster aus #523 wiederverwenden statt zweite Fassung. `--no-download` mit Paketnamen genügt nicht, weil nach
`apt-get update` eine neuere Fassung Kandidat ist; deshalb Pfade der Cache-Dateien. Das Ausweichen installiert alle noch fehlenden
Cache-Pakete (auch die für die Browser), was der Playwright-Schritt sonst ohnehin täte.

**Dependencies:** Cache-Treffer nötig fürs Ausweichen; ohne Treffer (neuer Schlüssel nach Playwright-Update) bleibt nur die Wiederholung.

**Open Questions:** keine (reine CI-Technik).
