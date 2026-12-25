# compile puis essais à la suite ; chaine.sh "nom histoire options" ...
H=C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h
bash $H/build.sh > $H/build_resume.log 2>&1
grep -q "Result: Succeeded" $H/build.log || { echo COMPILATION ECHOUEE; cat $H/build_resume.log; exit 1; }
for e in "$@"; do set -- $e; bash $H/essai.sh $@ > $H/essai_$1.txt 2>&1; echo "fini $1"; sleep 25; done
