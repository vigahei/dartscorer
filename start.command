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

python3.13 app.py "$@"
