# Prüfphase #782 (28.12.2026)

- Gegenprüfung: `adversary_dialog.py validate` gültig, 7 Punkte bewiesen, Verdict VERIFIED.
- Volllauf in CI (Linux, maßgeblich): Commit 788222e, `tests (leer)` und `tests (instanz)` je 4158 passed, gitleaks grün (siehe `voll-suite.txt`).
- Volllauf lokal (macOS, `-n auto`): 3969 passed, 33 failed, 156 skipped. Alle 33 Fehler liegen außerhalb der Änderung:
  - 19 scheitern an macOS-Werkzeugen (`flock` fehlt, `find -perm /6000`, `rsync --chmod`) in `test_kartendienst_skript.py` und `test_betrieb.py`, auf `origin/main` identisch.
  - 9 Browser-Tests (`test_seite_ansehen.py`, `test_zeitleiste_bewegung.py`) scheitern lokal auf `origin/main` genauso (gleiche Liste, mit derselben Playwright-Umgebung).
  - 5 (`test_packliste.py`, `test_seite.py`, `test_seite_bilder.py`, `test_zeitgrenze_776.py`) nur unter Parallellast; einzeln nachgelaufen grün.
- Umfang: App-Code rund 100 Zeilen in 6 Dateien (zwei davon Sprachdateien), im Rahmen der Spec.
- Doku: `docs/konten.md` (Verbindungen einzeln sehen und trennen), `docs/konnektor.md` (readOnlyHint).
- Prüfwerkzeug: `qa_gate.test_command` fehlte; jetzt in `openspec.yaml` eingetragen, wirksam nach dem Ausliefern.
