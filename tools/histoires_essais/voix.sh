# génère les voix, histoire par histoire ; verrou (GPU) rendu entre deux
C=C:/Users/Cyril/AppData/Local/Temp/claude/s/126119070582/scratchpad
cd /e/Cities/CityGame
for h in "$@"; do
  until mkdir $C/verrou 2>/dev/null; do sleep 10; done
  echo "== $h $(date +%H:%M:%S)"
  PYTHONIOENCODING=utf-8 assets/generateur_voix/venv/Scripts/python.exe tools/generer_voix.py --histoires $h 2>&1 | grep -vE "Warning|warn|^\s*$|Setting .pad_token" 
  rmdir $C/verrou
  sleep 20
done
echo FINI
