# attend la compilation (dll plus récente que les sources) puis enchaîne les essais ; verrous pris par essai.sh
H=C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h
P=/e/Cities/CityGame/unreal/VieuxCarre/Plugins/VCHistoires
until [ $P/Binaries/Win64/UnrealEditor-VCHistoires.dll -nt $P/Source/VCHistoires/Private/VCEssai.cpp ]; do sleep 20; done
for e in "$@"; do set -- $e; bash $H/essai.sh $@ > $H/essai_$1.txt 2>&1; echo "fini $1 : $(grep -E 'état final|ÉCHEC|abandon|FIN ' $H/essais/$1/journal.txt | tail -2 | cut -c8-160 | tr '\n' ' ')"; sleep 40; done
