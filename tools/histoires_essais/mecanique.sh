H=C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h
bash $H/build.sh
grep -q "Result: Succeeded" $H/build.log || exit 1
e() { bash $H/essai_ue.sh "$@" > $H/essai_$1.txt 2>&1; echo "fini $1 : $(grep -E 'état final|abandon|FIN |délai|reprise|reparti' $H/essais/$1/journal.txt | cut -c8-170 | tr '\n' ' ')"; }
e mecaA chien_qui_attend -VCHistoireChoix=0,0,0,0,9,0,0,0,9,0,0,0,0,9,0 -VCHistoireReprise=cabane
e mecaB chien_qui_attend -VCHistoireEtape=berge -VCHistoireChoix=9 -VCImagesDures=0
e mecaC betes_arceneaux -VCHistoireEtape=mort_livre
