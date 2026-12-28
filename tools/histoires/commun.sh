# Commun aux scripts : racine du dépôt, moteur, verrous. À charger avec « . "$(dirname "$0")/commun.sh" ».
RACINE=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && (pwd -W 2>/dev/null || pwd))
PROJET=$RACINE/unreal/VieuxCarre
UE=${UE:-"$HOME/Epic Games/UE_5.9"}
# verrous partagés entre sessions : verrou_ue (Unreal, Build.bat) et verrou (carte graphique)
VERROUS=${VC_VERROUS:-$RACINE/out/verrous}
mkdir -p "$VERROUS"
# VC_MARQUE : fichier où noter le verrou tenu, pour qu'un programme appelant le rende s'il doit arrêter le script
prendre() { until mkdir "$VERROUS/$1" 2>/dev/null; do sleep "${2:-5}"; done; trap "rmdir '$VERROUS/$1' 2>/dev/null; rm -f '$VC_MARQUE'" EXIT; [ -z "$VC_MARQUE" ] || echo "$1" > "$VC_MARQUE"; }
rendre() { [ -z "$VC_MARQUE" ] || rm -f "$VC_MARQUE"; rmdir "$VERROUS/$1" 2>/dev/null; trap - EXIT; }
