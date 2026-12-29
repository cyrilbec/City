#!/bin/bash
# (Re)construit la carte grise de P1 et P2, /Game/Essais/L_P2. Argument facultatif : étapes de unreal/scripts/p2.py (materiaux,maillages,niveau).
export VC_VERROUS=${VC_VERROUS:-E:/Cities/CityGame/out/verrous}
. "$(dirname "$0")/../histoires/commun.sh"
python "$RACINE/tools/histoire_export.py" && python "$RACINE/tools/p2_relief.py" || exit 1
[ -z "$1" ] || export VC_P2=$1
# les matières se compilent avec la carte graphique ; le reste s'en passe
case "$1" in ""|*materiaux*) RENDU=-AllowCommandletRendering ;; *) RENDU=-nullrhi ;; esac
prendre verrou_ue
"$UE/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$PROJET/VieuxCarre.uproject" -run=pythonscript "-script=$RACINE/unreal/scripts/p2.py" $RENDU -unattended -nosplash "-abslog=$RACINE/out/p2_carte.log" > /dev/null 2>&1
rendre verrou_ue
grep -E "\[p2\]|LogPython: Error|Traceback" "$RACINE/out/p2_carte.log" | sed 's/^\[[^]]*\]\[[^]]*\]//' | cut -c1-250
grep -q "étape finie : niveau\|étape finie : ${1##*,}" "$RACINE/out/p2_carte.log"
