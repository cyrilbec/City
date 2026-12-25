# essai.sh <nom> <histoire> [options…] : déroulé scripté ; verrous pris et rendus ; jamais deux Unreal à la fois
C=C:/Users/Cyril/AppData/Local/Temp/claude/s/126119070582/scratchpad; H=C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h
export MSYS_NO_PATHCONV=1
NOM=$1; HIST=$2; shift 2
CARTE=/Game/Ville/L_VieuxCarre
# la carte vient du « niveau » de l'histoire (celui de l'en-tête)
NIV=$(python -c "import json;print(json.load(open(r'E:/Cities/CityGame/unreal/VieuxCarre/Data/histoires/$HIST/histoire.json',encoding='utf-8'))['niveau'])")
case "$NIV" in garden) CARTE=/Game/Garden/L_GardenDistrict;; bayou) CARTE=/Game/Bayou/L_Bayou;; esac
while true; do
  if mkdir $C/verrou_ue 2>/dev/null; then if mkdir $C/verrou 2>/dev/null; then break; fi; rmdir $C/verrou_ue; fi
  sleep 2
done
D=$H/essais/$NOM; rm -rf $D; mkdir -p $D
timeout -k 20 3600 "/c/Users/Cyril/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe" E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject $CARTE -game -windowed -ResX=1600 -ResY=900 -unattended -nosplash -VCSansMenu -VCHistoireEssai=$D -VCHistoire=$HIST "$@" -ExecCmds=DisableAllScreenMessages -abslog=$H/jeu_$NOM.log >/dev/null 2>&1
echo code $?; rmdir $C/verrou $C/verrou_ue
cat $D/journal.txt 2>/dev/null
grep -E "LogVCHistoire|LogVCRecit|LogVCAnim|Fatal|Assertion failed|Unhandled Exception" $H/jeu_$NOM.log | grep -v "Display: " | cut -c1-230 | sort -u | head -30
ls $D
