#!/bin/bash
# Doppelklick im Finder: holt die neueste Version und startet den Dart-Scorer.
cd "$(dirname "$0")" || exit 1

echo "Suche nach Updates …"
if git pull --ff-only; then
  echo "Auf dem neuesten Stand."
else
  echo "Update nicht möglich (kein Internet?) – starte die vorhandene Version."
fi
echo
# Neue Pakete (z. B. fuers Online-Duell) nachinstallieren – dauert nur beim ersten Mal etwas
# Nur fertige Pakete (aeltere Macs: sonst versucht pip OpenCV stundenlang selbst zu bauen)
python3.13 -m pip install -q --only-binary=:all: -r requirements.txt >/dev/null 2>&1 || true

# Einmalig: das Dart-Scorer-Icon auf diese Startdatei setzen
if [ ! -f .icon_gesetzt ] && [ -f web/icon/icon.icns ]; then
  osascript -e 'use framework "AppKit"' \
    -e "set bild to current application's NSImage's alloc()'s initWithContentsOfFile:\"$PWD/web/icon/icon.icns\"" \
    -e "current application's NSWorkspace's sharedWorkspace()'s setIcon:bild forFile:\"$PWD/start.command\" options:0" \
    >/dev/null 2>&1 && touch .icon_gesetzt
fi

# Rechner ohne Kamerasystem (z. B. nur zum Mitspielen mit Handy-Eingabe): Datei .ohne_kamera anlegen
if [ -f .ohne_kamera ]; then
  python3.13 app.py --ohne-kamera "$@"
else
  # Noch nie kalibriert (z. B. Rechner ohne Dart-Kameras)? Dann ohne Kamera starten, Eingabe per Handy/Laptop.
if [ $# -eq 0 ] && [ ! -f kalibrierung.json ]; then
  echo "Keine Kamera-Kalibrierung gefunden - starte ohne Kameras (Eingabe per Handy/Laptop)."
  set -- --ohne-kamera
fi
python3.13 app.py "$@"
fi
