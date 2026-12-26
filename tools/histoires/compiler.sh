#!/bin/bash
# tools/histoires/compiler.sh : compile les greffons du jeu (jamais pendant une session Unreal). Journal : out/compilation.log.
. "$(dirname "$0")/commun.sh"
M=""
for m in VCAmbiance VCAnimaux VCBayou VCCarte VCChargement VCCommerces VCCourse VCDialogue VCFleuve VCFoule VCGarden VCInteractions VCMenu VCMeteo VCMontagne VCPhysique VCReglages VCSons VCVisage; do M="$M -Module=$m"; done
prendre verrou_ue
"$UE/Engine/Build/BatchFiles/Build.bat" VieuxCarreEditor Win64 Development -Project="$PROJET/VieuxCarre.uproject" $M -NoEngineChanges -NoHotReloadFromIDE -WaitMutex > "$RACINE/out/compilation.log" 2>&1
CODE=$?
rendre verrou_ue
grep -E "error|Result|warning C" "$RACINE/out/compilation.log" | sort -u | cut -c1-260 | head -40
exit $CODE
