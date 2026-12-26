#!/bin/bash
# tools/histoires/modeles.sh construire|images|importer <noms…> : modèles des images dures (appelé par fabrique.py).
#   construire  blender/dur/build.py → out/dur/<nom>/ (carte graphique : « verrou »)
#   images      blender/dur/images.py : images d'examen rendues (noms : ses fonctions ; « verrou »)
#   importer    unreal/scripts/dur.py avec VC_DUR → /Game/Histoires/Dur (« verrou_ue ») ; journal : out/dur/import_fabrique.log
. "$(dirname "$0")/commun.sh"
export MSYS_NO_PATHCONV=1
cd "$RACINE" || exit 1
BLENDER=${BLENDER:-"C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"}
QUOI=$1; shift
[ $# -gt 0 ] || { echo "usage : modeles.sh construire|images|importer <noms…>"; exit 2; }
mkdir -p "$RACINE/out/dur"
case $QUOI in
  construire|images)
    SCRIPT=build.py; FIN=--sans-apercu; [ "$QUOI" = images ] && { SCRIPT=images.py; FIN=; }
    prendre verrou 10
    "$BLENDER" -b --factory-startup --python-exit-code 1 -P "$RACINE/blender/dur/$SCRIPT" -- "$@" $FIN 2>&1 | grep -E "\[dur\]|Error|Traceback"
    CODE=${PIPESTATUS[0]}
    rendre verrou
    exit $CODE ;;
  importer)
    export VC_DUR=$(IFS=,; echo "$*")
    LOG=$RACINE/out/dur/import_fabrique.log
    rm -f "$LOG"
    prendre verrou_ue
    "$UE/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$PROJET/VieuxCarre.uproject" -run=pythonscript -script="$RACINE/unreal/scripts/dur.py" \
      -AllowCommandletRendering -unattended -nosplash -SCCProvider=None -stdout > "$LOG" 2>&1
    CODE=$?
    rendre verrou_ue
    grep -E "\[dur\]" "$LOG" | cut -c1-220 | tail -30
    # Unreal sort avec le code 0 même quand il n'a pas démarré (greffon pas compilé, script introuvable) : rien d'importé, c'est un échec
    if ! grep -q "Python script executed successfully" "$LOG"; then
      echo "ÉCHEC : l'import n'est pas allé au bout (voir $LOG)"; grep -E "Error: Plugin|could not be found|Could not load Python" "$LOG" | cut -c1-220 | head -3
      exit 1
    fi
    exit $CODE ;;
  *) echo "action inconnue : $QUOI"; exit 2 ;;
esac
