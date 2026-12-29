#!/bin/bash
# Tests d'automatisation du greffon VCHistoire, sans rendu. Argument : préfixe des tests (défaut : VCHistoire). Journal : out/tests_histoire.log.
export VC_VERROUS=${VC_VERROUS:-E:/Cities/CityGame/out/verrous}
. "$(dirname "$0")/../histoires/commun.sh"
mkdir -p "$RACINE/out"
python "$RACINE/tools/histoire_essais/scenarios.py" && python "$RACINE/tools/histoire_export.py" || exit 1
prendre verrou_ue
"$UE/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$PROJET/VieuxCarre.uproject" /Engine/Maps/Entry "-ExecCmds=Automation RunTests ${1:-VCHistoire};Quit" -unattended -nullrhi -nosplash -nosound -NoLoadingScreen \
  "-abslog=$RACINE/out/tests_histoire.log" > /dev/null 2>&1
CODE=$?
rendre verrou_ue
grep -E "Result=\{Fail\}|Controller: Error: |No automation tests|LogVCHistoireTest: Error|Fatal|Assertion" "$RACINE/out/tests_histoire.log" | sed -E 's/^\[[^]]*\]\[[^]]*\]LogAutomationController: Error: //; s/ \[[A-Z]:.*//; s/Test Completed. Result=.Fail. Name=.*Path=/ÉCHEC /' | cut -c1-260 | head -${LIGNES:-80}
R=$(grep -c "Result={Success}" "$RACINE/out/tests_histoire.log"); E=$(grep -c "Result={Fail}" "$RACINE/out/tests_histoire.log")
echo "réussis : $R ; ratés : $E (code du moteur : $CODE)"
[ "$R" -gt 0 ] && [ "$E" -eq 0 ]
