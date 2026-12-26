#!/bin/bash
# tools/histoires/essai.sh <nom> <histoire> [options…] : déroulé scripté d'une histoire dans Unreal.
# Sortie : out/essais/<nom>/ (journal.txt, captures) et out/essais/<nom>.log. Options : voir docs/HISTOIRES.md, « Essayer ».
. "$(dirname "$0")/commun.sh"
export MSYS_NO_PATHCONV=1
NOM=$1; HIST=$2
[ -n "$HIST" ] || { echo "usage : essai.sh <nom> <histoire> [options…]"; exit 2; }
shift 2
FICHE=$PROJET/Data/histoires/$HIST/histoire.json
NIV=$(python -c "import json,sys;print(json.load(open(sys.argv[1],encoding='utf-8')).get('niveau','ville'))" "$FICHE") || exit 2
case "$NIV" in garden) CARTE=/Game/Garden/L_GardenDistrict;; bayou) CARTE=/Game/Bayou/L_Bayou;; *) CARTE=/Game/Ville/L_VieuxCarre;; esac
D=$RACINE/out/essais/$NOM
rm -rf "$D"; mkdir -p "$D"
# VC_MENU=1 : garder le menu (pour voir le retour au menu d'une mort) ; VC_DELAI : arrêt forcé, en secondes
SANSMENU=-VCSansMenu; [ -n "$VC_MENU" ] && SANSMENU=
prendre verrou_ue 2
timeout -k 20 ${VC_DELAI:-3600} "$UE/Engine/Binaries/Win64/UnrealEditor.exe" "$PROJET/VieuxCarre.uproject" $CARTE -game -windowed -ResX=1600 -ResY=900 \
  -unattended -nosplash $SANSMENU -VCHistoireEssai="$D" -VCHistoire="$HIST" "$@" -ExecCmds=DisableAllScreenMessages -abslog="$D.log" >/dev/null 2>&1
echo "code $?"
rendre verrou_ue
grep -v "mesure " "$D/journal.txt" 2>/dev/null | cut -c8-200
grep -E "Fatal|Assertion failed|Unhandled Exception|LogVCHistoire: (Warning|Error)" "$D.log" | cut -c1-220 | sort -u | head -20
# les captures à regarder d'abord : le tri voit les images brûlées, trop sombres ou mal cadrées, il ne juge pas la beauté
python "$RACINE/tools/histoires/tri.py" "$D" "$HIST" 2>&1 | cut -c1-200 | tail -40
