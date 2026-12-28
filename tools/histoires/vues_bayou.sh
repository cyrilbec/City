#!/bin/bash
# tools/histoires/vues_bayou.sh <nom> [fichier.json] [options…] : les vues d'une liste de Data/bayou (vues_assise.json par défaut : le joueur
# assise dans la barque, de près) sans histoire. Sorties : out/essais/<nom>/*.png et out/essais/<nom>.log (lignes « diag » : -VCDiagPerso).
. "$(dirname "$0")/commun.sh"
export MSYS_NO_PATHCONV=1
NOM=$1; FICHIER=${2:-vues_assise.json}
[ -n "$NOM" ] || { echo "usage : vues_bayou.sh <nom> [fichier.json] [options…]"; exit 2; }
shift; [ $# -gt 0 ] && shift
D=$RACINE/out/essais/$NOM
rm -rf "$D"; mkdir -p "$D"
prendre verrou_ue 2
timeout -k 20 ${VC_DELAI:-900} "$UE/Engine/Binaries/Win64/UnrealEditor.exe" "$PROJET/VieuxCarre.uproject" /Game/Bayou/L_Bayou -game -windowed -ResX=1600 -ResY=900 \
  -unattended -nosplash -VCSansMenu -VCBayouEssai="$D" -VCBayouVuesFichier="$PROJET/Data/bayou/$FICHIER" "$@" -ExecCmds=DisableAllScreenMessages -abslog="$D.log" >/dev/null 2>&1
echo "code $?"
rendre verrou_ue
ls "$D"
