#!/bin/bash
# tools/histoires/voix.sh <id>… : voix des répliques manquantes ou changées, histoire par histoire (carte graphique rendue entre deux).
. "$(dirname "$0")/commun.sh"
cd "$RACINE" || exit 1
for h in "$@"; do
  prendre verrou 10
  echo "== $h $(date +%H:%M:%S)"
  PYTHONIOENCODING=utf-8 assets/generateur_voix/venv/Scripts/python.exe tools/generer_voix.py --histoires "$h" 2>&1 | grep -vE "Warning|warn|^\s*$|Setting .pad_token"
  rendre verrou
done
