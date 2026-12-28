#!/usr/bin/env bash
# Baut eine Reise-Seite und legt sie in <FR_SEITEN>/<reise>/ ab (nginx liefert von dort aus), bringt Rückmeldedienst
# und Konnektor auf den Stand der Software und prüft, dass alles antwortet (docs/betrieb.md, Veröffentlichen).
# Aufruf:  FR_WURZEL=<Bauordner> betrieb/deploy.sh <reise>   (sonst ruft veroeffentlichen.sh es auf)
# Exit:    0 gelungen, 2 Bau dieser Reise gescheitert, 1 alles andere (FR_WURZEL fehlt, Ordner nicht auf main, Reise
#          oder Ordner fehlt, ungesicherte Änderungen, Prüfungen rot, Dienste nicht bereit, Kopieren gescheitert)
# Die Reise kommt aus dem Ordner, in den veroeffentlichen.sh sie aus dem Reisespeicher materialisiert hat
# (<FR_DIENST>/bau/reisen/<reise>, #348); einen anderen Ort gibt es seit #557 nicht mehr.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/gemeinsam.sh"
fr_nur_main

# deploy.sh --dienste: nur den Code der Dienste auf den Stand des Bauordners bringen und neu starten, ohne eine Reise zu bauen
# (Rückfall auf den letzten guten Software-Stand, veroeffentlichen.sh, #454); die Seiten bleiben, wie sie sind.
NUR_DIENSTE=""
if [ "${1:-}" = --dienste ]; then NUR_DIENSTE=1; fi
REISE="${1:?Aufruf: deploy.sh <reise>}"
WURZEL="$FR_WURZEL"
ZIEL="$FR_SEITEN/$REISE"
DIENST="$FR_DIENST"

# Module, die Rückmeldedienst und Konnektor aus <FR_DIENST> laden. Neue Module, die einer davon (auch mittelbar)
# importiert, hier ergänzen; engine/tests/test_betrieb.py prüft das. stand.py lädt reisespeicher.py (Stufe 3, #348): Jede
# Liste mit stand.py trägt es mit; Rückmeldedienst und Konnektor lesen den Speicher nicht selbst.
# kalender.py lädt routen.py (Zeitpunkte, an die erinnert wird, #665): jede Liste mit kalender.py trägt es mit.
# Sprachdateien (texte_<kürzel>.py): jede Datei im Ordner engine/ zählt, eine neue Sprache braucht hier keinen Eintrag (docs/sprachen.md)
SPRACHDATEIEN=""
for f in "$WURZEL"/engine/texte_??.py "$WURZEL"/engine/texte_???.py; do [ -e "$f" ] && SPRACHDATEIEN="$SPRACHDATEIEN $(basename "$f")"; done
RM_MODULE="rueckmeldungen.py belege.py bilder.py reise.py konten.py mailrahmen.py instanz.py kalender.py routen.py stand.py reisespeicher.py texte.py textform.py $SPRACHDATEIEN"
KN_MODULE="konnektor.py geraetelog.py entwicklung.py schnittstelle.py reise.py routen.py packliste.py bilder.py karte.py konten.py mailrahmen.py anmeldung.py oauth.py instanz.py belege.py kalender.py push.py stand.py reisespeicher.py seitenbild.mjs hochladen_app.html texte.py textform.py $SPRACHDATEIEN"
# Schreibweg (engine/schreiben.py dienst, ADR-0001 O-3): Auch der Schreibvorgang (`anwenden`: Werkzeuge, Probebau,
# Reisespeicher; Stufe 2, #347) läuft mit dem Code aus <FR_DIENST>, deshalb steht hier jedes Modul, das schreiben.py auch in
# Funktionen lädt (engine/tests/test_betrieb.py prüft es gegen die Importe), dazu unten Vorlage, vendor/ und reisevorlage/.
# konten.py lädt beim Konto-Löschen rueckmeldungen.py (Rollen, Ablage; #381), das wiederum belege.py.
SB_MODULE="schreiben.py kartendienst.py reisespeicher.py bauen.py neuerungen.py routen.py packliste.py bilder.py gpx.py karte.py neu.py schnittstelle.py konten.py mailrahmen.py rueckmeldungen.py belege.py reise.py instanz.py kalender.py stand.py texte.py textform.py $SPRACHDATEIEN"
# Push-Dienst (engine/push.py dienst, Issue #21): läuft mit FR_PYTHON (pywebpush), lädt seinen Code aus <FR_DIENST>
PS_MODULE="push.py rueckmeldungen.py belege.py reise.py konten.py mailrahmen.py instanz.py kalender.py routen.py stand.py reisespeicher.py texte.py textform.py $SPRACHDATEIEN"

# Quelle der Reise (Stufe 3, #348): der Ordner, in den veroeffentlichen.sh sie aus dem Reisespeicher materialisiert hat
# (<FR_DIENST>/bau/reisen/<reise>, außerhalb des Software-Klons)
REISEN="$DIENST/bau/reisen"
[ -n "$NUR_DIENSTE" ] || [ -d "$REISEN/$REISE" ] || { echo "Trip '$REISE' does not exist in $REISEN (materialised from the trip store)."; exit 1; }
[ -d "$FR_SEITEN" ] && [ -w "$FR_SEITEN" ] || { echo "$FR_SEITEN is missing or not writable (einrichten.sh, docs/betrieb.md)."; exit 1; }

# Nur gesicherten Stand veröffentlichen: ungesicherte Änderungen an der Software brechen ab
if ! git -C "$WURZEL" diff --quiet HEAD -- engine || [ -n "$(git -C "$WURZEL" ls-files --others --exclude-standard -- engine)" ]; then
  echo "ERROR: uncommitted changes in engine/. Commit first, then publish."; exit 1
fi
# Bau: der erste Schritt mit Wirkung. Scheitert er (Baufehler dieser Reise, deterministisch), endet deploy.sh mit 2;
# veroeffentlichen.sh macht dann mit den anderen Reisen weiter, die Seite bleibt auf ihrem letzten guten Stand.
# Warnungen im Plan sperren nie (bauen.py endet dann mit 0).
if [ -z "$NUR_DIENSTE" ]; then
# Pfad der Seite (erstes location im nginx-Baustein der Reise, <reise>-<token>): daraus macht der Bau die id des Manifests,
# gleich der bisherigen Startadresse, damit schon installierte Apps dieselbe App bleiben (#773). Ohne lesbaren Baustein: keine id.
FR_SEITEN_PFAD="$(sed -n 's|^location \^~ /\([^/ ]*\)/ {.*|\1|p' "${FR_NGINX_SNIPPETS:-/etc/nginx/snippets}/${FR_INSTANZ:-}-$REISE.conf" 2>/dev/null | head -1)" || FR_SEITEN_PFAD=""
export FR_SEITEN_PFAD
"$FR_PYTHON" "$WURZEL/engine/bauen.py" --reisen "$REISEN" --ziel "$WURZEL/dist" "$REISE" \
  || { echo "ERROR: build of $REISE failed, the page stays at the last good state."; exit 2; }
fi
# Prüfungen nur der Software (engine/tests); die Prüfungen der Instanz (<FR_DIENST>/instanz/tests) laufen in veroeffentlichen.sh.
# veroeffentlichen.sh prüft einmal für alle Reisen und setzt FR_GEPRUEFT auf den geprüften Stand
if [ "${FR_GEPRUEFT:-}" != "$(git -C "$WURZEL" rev-parse HEAD)" ]; then
  pruef_tmp="$(mktemp -d)"   # eigener Ordner für die Testdateien, Grund in veroeffentlichen.sh
  parallel=(); "$FR_PYTHON" -c 'import xdist' 2>/dev/null && parallel=(-n "${FR_PRUEF_PROZESSE:-auto}")   # #395
  "$FR_PYTHON" -m pytest "$WURZEL/engine/tests" -q "${parallel[@]}" --basetemp "$pruef_tmp" || { rm -rf "$pruef_tmp"; exit 1; }
  rm -rf "$pruef_tmp"
fi

# Startprobe (#395, Lehre aus #387): die gebaute Seite im Browser laden; ein Seitenfehler beim Start oder eine leere Seite
# heißt Exit 2, die Seite bleibt auf dem letzten guten Stand. Ohne Playwright nur eine Warnung (HTTP 200 allein hätte #387 nicht gefunden).
# Ohne PLAYWRIGHT_MODUL die Kopie der Instanz aus veroeffentlichen.sh (<FR_DIENST>/playwright): Reisen aus dem Reisespeicher
# baut es vor dem Einrichten der Abhängigkeiten, die Probe fiel dort sonst stillschweigend aus (#387).
PW_MODUL="${PLAYWRIGHT_MODUL:-}"
for pw in "$DIENST/playwright/node_modules/playwright/index.mjs" "$WURZEL/engine/tests/playwright/node_modules/playwright/index.mjs"; do
  if [ -z "$PW_MODUL" ] && [ -e "$pw" ]; then PW_MODUL="$pw"; fi
done
# Die Browser der Instanz liegen neben dem Modul (veroeffentlichen.sh, #618); auch beim Aufruf von Hand diese nehmen
if [ -z "${PLAYWRIGHT_BROWSERS_PATH:-}" ] && [ -d "$DIENST/playwright/browser" ]; then
  PLAYWRIGHT_BROWSERS_PATH="$DIENST/playwright/browser"; export PLAYWRIGHT_BROWSERS_PATH
fi
if [ -n "$NUR_DIENSTE" ]; then
  :   # ohne gebaute Seite keine Startprobe
elif [ -e "$PW_MODUL" ] && command -v node > /dev/null; then
  probe_aus="$(node "$FR_BETRIEB/startprobe.mjs" "$PW_MODUL" "$WURZEL/dist/$REISE" 2>&1)" \
    || { echo "$probe_aus" | head -10; echo "ERROR: start probe of $REISE failed (page error or empty page), the page stays at the last good state."; exit 2; }
else
  echo "Warning: start probe skipped (Playwright or node missing, PLAYWRIGHT_MODUL)."
fi

# Rückmelde-Ablage der Reise (außerhalb Repo und Web-Ordner) und Code der Dienste
if [ -z "$NUR_DIENSTE" ]; then
  mkdir -p "$ZIEL" "$FR_ABLAGE/$REISE"
  chmod 750 "$FR_ABLAGE" "$FR_ABLAGE/$REISE"
fi
mkdir -p "$DIENST"
NEU_RM=""; NEU_KN=""; NEU_SB=""; NEU_PS=""
for m in $RM_MODULE; do cmp -s "$WURZEL/engine/$m" "$DIENST/$m" || NEU_RM=1; done
for m in $KN_MODULE; do cmp -s "$WURZEL/engine/$m" "$DIENST/$m" || NEU_KN=1; done
for m in $SB_MODULE; do cmp -s "$WURZEL/engine/$m" "$DIENST/$m" || NEU_SB=1; done
for m in $PS_MODULE; do cmp -s "$WURZEL/engine/$m" "$DIENST/$m" || NEU_PS=1; done
# Nur Geändertes ersetzen und atomar per Umbenennen (#489): Der Schreibweg lädt während eines Software-Wechsels aus
# <FR_DIENST>; install löschte jede Datei kurz und ließ einen gleichzeitigen Schreibvorgang scheitern.
"$FR_BETRIEB/ersetzen.sh" "$DIENST" $(printf '%s\n' $RM_MODULE $KN_MODULE $SB_MODULE $PS_MODULE | sort -u | sed "s|^|$WURZEL/engine/|")
# Friedas Symbol (Favicon, App-Symbol) und die Schrift der Anmeldeseiten; der Konnektor liest die Dateien bei jedem
# Abruf, kein Neustart nötig
rsync -a --delete --chmod=D755,F644 --exclude "*.py" "$WURZEL/engine/marke/" "$DIENST/marke/"
# Frieda-App (#21): Manifest, Worker und Skript von Mein Konto; der Konnektor liefert sie aus app/ (ohne Neustart)
rsync -a --delete --chmod=D755,F644 "$WURZEL/engine/app/" "$DIENST/app/"
rsync -a --delete --chmod=D755,F644 --include "*.woff2" --exclude "*" "$WURZEL/engine/vendor/fonts/" "$DIENST/schrift/"
# Bilder der Infoseite (#436): der Konnektor liefert sie aus info/ (ohne Neustart); das Skript zum Erzeugen bleibt im Repo
rsync -a --delete --chmod=D755,F644 --include "*.webp" --exclude "*" "$WURZEL/engine/info/" "$DIENST/info/"
# Was der Probebau und reise_anlegen des Schreibwegs neben den Modulen lesen (Speicherweg, #347; je Vorgang frisch gelesen)
"$FR_BETRIEB/ersetzen.sh" "$DIENST" "$WURZEL/engine/vorlage.html" "$WURZEL/engine/sw.vorlage.js"
rsync -a --delete --chmod=D755,F644 "$WURZEL/engine/vendor/" "$DIENST/vendor/"
rsync -a --delete --chmod=D755,F644 "$WURZEL/engine/reisevorlage/" "$DIENST/reisevorlage/"
rsync -a --delete --chmod=D755,F644 "$WURZEL/engine/artvorlagen/" "$DIENST/artvorlagen/"   # Vorlagen für Arten (ADR-0011)
mkdir -p "$FR_KONNEKTOR" "$FR_KONTEN" && chmod 700 "$FR_KONNEKTOR" "$FR_KONTEN"
# Geht der Neustart nicht (Lauf ohne Root-Rechte, vom Schreibweg mit NoNewPrivileges angestoßen), wird er in
# <FR_DIENST>/neustart-ausstehend vorgemerkt; der nächste Lauf von veroeffentlichen.sh mit Root-Rechten holt ihn nach (#494).
neustart() {
  if ${FR_SUDO-sudo -n} systemctl restart "$1" 2>/dev/null; then
    echo "$2 restarted."
  else
    grep -qxF "$1" "$DIENST/neustart-ausstehend" 2>/dev/null || echo "$1" >> "$DIENST/neustart-ausstehend"
    echo "Note: $2: code changed, restart not possible in this run (no root rights?); the next timer run restarts $1."
  fi
}
# Neue Bibliotheken in FR_PYTHON (veroeffentlichen.sh, #202): Dienste, die damit laufen, starten neu
[ -n "${FR_BIBLIOTHEKEN_NEU:-}" ] && NEU_SB=1 && NEU_PS=1
# Der Konnektor lädt auch rueckmeldungen.py: ändert sich etwas am Rückmeldedienst, starten beide neu
[ -n "$NEU_RM" ] && neustart "$FR_INSTANZ-rueckmeldungen" "feedback service"
[ -n "$NEU_RM$NEU_KN" ] && neustart "$FR_INSTANZ-konnektor" "Konnektor"
# Der Schreibweg ist nur bei Instanzen aktiv, die ihn eingerichtet haben (einrichten.sh, docs/betrieb.md)
if [ -n "$NEU_SB" ] && systemctl is-enabled --quiet "$FR_INSTANZ-schreiben" 2>/dev/null; then
  neustart "$FR_INSTANZ-schreiben" "Schreibweg"
fi
# Push-Dienst ebenso nur, wenn eingerichtet
if [ -n "$NEU_PS" ] && systemctl is-enabled --quiet "$FR_INSTANZ-push" 2>/dev/null; then
  neustart "$FR_INSTANZ-push" "Push-Dienst"
fi
bereit() { for _ in 1 2 3 4 5 6 7 8 9 10; do curl -fsS -o /dev/null "$1" && return 0; sleep 0.5; done; return 1; }
if [ -n "$NUR_DIENSTE" ]; then
  echo "Done: code of the services at $(git -C "$WURZEL" rev-parse --short HEAD)."
  exit 0
fi
rsync -a --delete --chmod=D755,F644 "$WURZEL/dist/$REISE/" "$ZIEL/"

# Prüfung: Seite samt PWA-Hülle liegt da, die Dienste antworten (nach einem Neustart kurz warten)
for f in index.html sw.js manifest.json; do
  [ -s "$ZIEL/$f" ] || { echo "ERROR: $ZIEL/$f is missing or empty."; exit 1; }
done
bereit "http://127.0.0.1:$FR_RM_PORT/$REISE/gesund" || { echo "ERROR: feedback service does not respond (systemctl status $FR_INSTANZ-rueckmeldungen)."; exit 1; }
if systemctl is-enabled --quiet "$FR_INSTANZ-konnektor" 2>/dev/null; then
  bereit "http://127.0.0.1:$FR_KN_PORT/gesund" || { echo "ERROR: connector not ready (systemctl status $FR_INSTANZ-konnektor)."; exit 1; }
  # Wege von außen (gemeinsam.sh): beim Veröffentlichen einmal je Lauf nach dem Freischalten statt je Reise
  [ -n "${FR_WEGE_SPAETER:-}" ] || wege_pruefen
fi
echo "Done: $ZIEL ($(du -sh "$ZIEL" | cut -f1))"
