H=C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h
for e in "$@"; do set -- $e; bash $H/essai.sh $@ > $H/essai_$1.txt 2>&1; echo "fini $1 : $(grep -E 'état final|ÉCHEC|abandon|FIN |délai' $H/essais/$1/journal.txt | tail -2 | cut -c8-160 | tr '\n' ' ')"; sleep 45; done
