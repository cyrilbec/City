C=C:/Users/Cyril/AppData/Local/Temp/claude/s/126119070582/scratchpad; S=C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h
until mkdir $C/verrou_ue 2>/dev/null; do sleep 5; done
cd /e/Cities/CityGame
"/c/Users/Cyril/Epic Games/UE_5.9/Engine/Build/BatchFiles/Build.bat" VieuxCarreEditor Win64 Development -Project="E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject" -Module=VCHistoires -Module=VCDialogue -Module=VCInteractions -Module=VCMenu -Module=VCCarte -Module=VCBayou -Module=VCGarden -Module=VCReglages -Module=VCCourse -NoEngineChanges -NoHotReloadFromIDE -WaitMutex > $S/build.log 2>&1
echo code $?
rmdir $C/verrou_ue
P=unreal/VieuxCarre/Plugins
if [ -f $P/VCHistoires/Binaries/Win64/UnrealEditor-VCHistoires.dll ] && [ ! -f $P/VCHistoires/Binaries/Win64/UnrealEditor.modules ]; then sed 's/VCCarte/VCHistoires/g' $P/VCCarte/Binaries/Win64/UnrealEditor.modules > $P/VCHistoires/Binaries/Win64/UnrealEditor.modules; fi
grep -E "error|Error|Result|Total|warning C" $S/build.log | sort -u | cut -c1-300 | head -40
