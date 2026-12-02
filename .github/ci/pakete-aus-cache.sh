#!/usr/bin/env bash
# Systempakete aus dem Paket-Cache (~/apt-pakete) ohne Download installieren, wenn der Ubuntu-Spiegel nicht antwortet
# (#523, #755). Nur Pakete, die noch nicht installiert sind; ein installiertes wird nie auf die Cache-Fassung
# zurückgestuft. Übergeben werden Dateipfade statt Paketnamen: Nach `apt-get update` ist sonst eine neuere Fassung
# Kandidat, und apt will sie trotz --no-download laden. Exit 0, wenn nichts fehlt oder die Installation gelingt.
set -u

# Ein hängendes apt aus einem früheren Versuch beenden; es hängt beim Laden, noch vor dpkg.
if sudo pkill -x apt-get; then
  sleep 3
fi

shopt -s nullglob
debs=(~/apt-pakete/*.deb)
if [ "${#debs[@]}" = 0 ]; then
  echo "Paket-Cache ~/apt-pakete enthält keine .deb-Dateien" >&2
  exit 1
fi

fehlend=()
for d in "${debs[@]}"; do
  dpkg -s "$(dpkg-deb -f "$d" Package)" >/dev/null 2>&1 || fehlend+=("$d")
done
if [ "${#fehlend[@]}" = 0 ]; then
  exit 0
fi
sudo apt-get install -y -q --no-download --no-install-recommends "${fehlend[@]}"
