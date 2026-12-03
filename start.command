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
python3.13 -m pip install -q -r requirements.txt >/dev/null 2>&1 || true

python3.13 app.py "$@"
