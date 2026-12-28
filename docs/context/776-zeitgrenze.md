# 776-zeitgrenze: Hinweise für die Umsetzung

Spec: `docs/specs/fast/fix-776-zeitgrenze.md`, Briefing: `docs/briefings/776-zeitgrenze.md`.

- Ein Ticket; unabhängige Gegenprüfung; deutlich mehr als 250 Zeilen App-Code: anhalten, melden, Doppelschutz zuerst.
- `X-Frieda-Kennung` in `Access-Control-Allow-Headers` (`rueckmeldungen.py`, `do_OPTIONS`) aufnehmen, sonst
  scheitert die Hochladeseite der App an der Vorabfrage des Browsers.
- Mittesten: Kennung übersteht Neuladen und Ausgang; Eingabe bleibt auch auf den Hochladeseiten; 10-min-Grenze beim
  Vorab-Speichern; angekommene Fotos werden nicht erneut gesendet.
