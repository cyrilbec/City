C=C:/Users/Cyril/AppData/Local/Temp/claude/s/126119070582/scratchpad; H=C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad
export MSYS_NO_PATHCONV=1
while ! mkdir $C/verrou_ue 2>/dev/null; do sleep 3; done
"/c/Users/Cyril/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript -script="$H/gueule/importer_gueule.py" -unattended -nosplash -abslog=$H/h/gueule.log >/dev/null 2>&1
echo code $?; rmdir $C/verrou_ue
grep "GUEULE" $H/h/gueule.log | cut -c1-250
