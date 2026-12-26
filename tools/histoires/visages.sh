#!/bin/bash
# tools/histoires/visages.sh <histoire> : anime la bouche et la mine de chacun d'après sa voix (unreal/scripts/visages_histoire.py). Seules les prises nouvelles ou changées sont refaites.
. "$(dirname "$0")/commun.sh"
export MSYS_NO_PATHCONV=1
[ -n "$1" ] || { echo "usage : visages.sh <histoire>"; exit 2; }
export VC_HISTOIRE=$1
LOG=$RACINE/out/visages_$1.log
rm -f "$LOG"
prendre verrou_ue
# le greffon d'Epic n'est chargé que pour ce calcul : le projet n'est pas modifié
"$UE/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$PROJET/VieuxCarre.uproject" -run=pythonscript -script="$RACINE/unreal/scripts/visages_histoire.py" \
  -EnablePlugins=MetaHuman -AllowCommandletRendering -unattended -nosplash -SCCProvider=None -stdout > "$LOG" 2>&1
rendre verrou_ue
grep "\[visages\]" "$LOG" | sed 's/.*\[visages\]/[visages]/' | tail -90
grep -q "\[visages\] terminé : .* 0 ratés" "$LOG" || { echo "ÉCHEC : voir $LOG"; grep -E "Error" "$LOG" | cut -c1-220 | sort -u | head -8; exit 1; }
python "$RACINE/tools/histoires/levres.py" --controle "$1" | tail -80
