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
  # Aeltere Macs: laeuft OpenCV unter Python 3.13 nicht, aber unter einem installierten Python 3.12, dann das nehmen
PY=python3.13
if ! python3.13 -c "import cv2" >/dev/null 2>&1 && command -v python3.12 >/dev/null 2>&1 \
   && python3.12 -c "import cv2" >/dev/null 2>&1; then
  PY=python3.12
  echo "Nutze Python 3.12 (dort laeuft die Kamera-Erkennung auf diesem Mac)."
fi
$PY app.py "$@"
fi
