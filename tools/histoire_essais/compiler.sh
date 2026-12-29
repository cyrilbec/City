#!/bin/bash
# Compile les greffons depuis ce dossier de travail ; sans argument : tous ; sinon les modules nommés (la première fois : tous, sinon le .modules manque).
# Verrou commun à toutes les sessions : celui de la copie principale. Journal : out/compilation.log.
export VC_VERROUS=${VC_VERROUS:-E:/Cities/CityGame/out/verrous}
. "$(dirname "$0")/../histoires/commun.sh"
M=""; for m in "$@"; do M="$M -Module=$m"; done
mkdir -p "$RACINE/out"
prendre verrou_ue
"$UE/Engine/Build/BatchFiles/Build.bat" VieuxCarreEditor Win64 Development -Project="$PROJET/VieuxCarre.uproject" $M -NoEngineChanges -NoHotReloadFromIDE -WaitMutex > "$RACINE/out/compilation.log" 2>&1
CODE=$?
rendre verrou_ue
grep -E "error|Result|warning C|Total time" "$RACINE/out/compilation.log" | sort -u | cut -c1-300 | head -40
exit $CODE
