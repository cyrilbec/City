#!/bin/bash
# tools/histoires/personnage_mh.sh <Nom> <étapes> : tête MetaHuman d'un personnage secondaire (unreal/scripts/personnage_mh.py : modele, rig, assembler, importer).
# « rig » envoie le visage au service d'Epic : accord de l'utilisateur d'abord.
. "$(dirname "$0")/commun.sh"
export MSYS_NO_PATHCONV=1
[ -n "$2" ] || { echo "usage : personnage_mh.sh <Nom> modele|rig|assembler|importer[,...]"; exit 2; }
# « importer » dans la séance qui vient d'assembler enregistre des liaisons de cheveux incomplètes (perruque tombée dans la nuque, royal7) : séance à part
case "$2" in *assembler*,importer) bash "$0" "$1" "${2%,importer}" && exec bash "$0" "$1" importer; exit 1;; esac
export VC_PERSO=$1 VC_PERSO_ETAPES=$2
LOG=$RACINE/out/personnage_$1.log
rm -f "$LOG"
prendre verrou_ue
"$UE/Engine/Binaries/Win64/UnrealEditor.exe" "$PROJET/VieuxCarre.uproject" -RenderOffScreen -unattended -nosplash -SCCProvider=None -abslog="$LOG" \
  "-ExecCmds=py $RACINE/unreal/scripts/personnage_mh.py"
rendre verrou_ue
grep "\[remy\]" "$LOG" | sed 's/.*\[remy\] //' | cut -c1-600 | tail -60
grep -q "\[remy\] terminé" "$LOG" || { echo "ÉCHEC : voir $LOG"; exit 1; }
