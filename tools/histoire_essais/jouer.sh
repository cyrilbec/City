#!/bin/bash
# Jouer P1 et P2 dans la carte grise, ou y faire passer des essais.
#   bash tools/histoire_essais/jouer.sh                        reprendre la partie (ou la commencer)
#   bash tools/histoire_essais/jouer.sh neuve                  depuis le réveil
#   bash tools/histoire_essais/jouer.sh dp.p.2.e5              départ direct à une étape
#   bash tools/histoire_essais/jouer.sh --essai p2/laisse ...  un ou plusieurs scénarios (out/scenarios), avec leurs captures en JPEG
#   bash tools/histoire_essais/jouer.sh --muet p2/laisse ...   les mêmes sans image, bien plus vite
# Résultats des essais : out/essais_histoire/jeu/<groupe>_<cas>/{journal.txt, resultat.json, *.jpg}
export VC_VERROUS=${VC_VERROUS:-E:/Cities/CityGame/out/verrous}
. "$(dirname "$0")/../histoires/commun.sh"
export MSYS2_ARG_CONV_EXCL="/Game"          # sinon Git Bash prend le nom de la carte pour un chemin
JEU="$UE/Engine/Binaries/Win64/UnrealEditor.exe"
if [ "$1" != "--essai" ] && [ "$1" != "--muet" ]; then
  "$JEU" "$PROJET/VieuxCarre.uproject" /Game/Essais/L_P2 -game -VCSansMenu ${1:+-VCHistoire=$1} "-abslog=$RACINE/out/p2_jeu.log"
  exit
fi
RENDU="-RenderOffScreen -windowed -ResX=1280 -ResY=720 -nosound"; [ "$1" = "--muet" ] && RENDU="-nullrhi -nosound"
IMAGES=$1; shift
python "$RACINE/tools/histoire_essais/scenarios.py" > /dev/null && python "$RACINE/tools/histoire_export.py" > /dev/null || exit 1
prendre verrou_ue
CODE=0
essai() {
  local d="$RACINE/out/essais_histoire/jeu/${1//\//_}"
  timeout -k 20 ${VC_DELAI:-1500} "$JEU" "$PROJET/VieuxCarre.uproject" /Game/Essais/L_P2 -game $RENDU -unattended -nosplash -SCCProvider=None -VCSansMenu "-VCHistoireEssai=$1" \
    -ExecCmds=DisableAllScreenMessages "-abslog=$d.log" > /dev/null 2>&1
  if [ -f "$d/resultat.json" ]; then tail -1 "$d/journal.txt"; grep "ÉCART" "$d/journal.txt"; else echo "$1 : pas de résultat (voir $d.log)"; grep -E "Fatal|Assertion|LogVCHistoire: Error" "$d.log" | head -5; fi
}
mkdir -p "$RACINE/out/essais_histoire/jeu"
[ "$IMAGES" = "--muet" ] || prendre verrou
trap "rmdir '$VERROUS/verrou_ue' 2>/dev/null; [ '$IMAGES' = --muet ] || rmdir '$VERROUS/verrou' 2>/dev/null" EXIT
if [ "$IMAGES" = "--muet" ]; then
  # sans carte graphique, plusieurs parties tiennent à la fois
  for e in "$@"; do essai "$e" & while [ "$(jobs -r | wc -l)" -ge "${VC_EN_MEME_TEMPS:-3}" ]; do sleep 0.5; done; done; wait
else
  for e in "$@"; do essai "$e"; done
  rmdir "$VERROUS/verrou" 2>/dev/null
fi
rmdir "$VERROUS/verrou_ue" 2>/dev/null; trap - EXIT
python - "$RACINE/out/essais_histoire/jeu" <<'P'
import sys, pathlib
from PIL import Image
for f in pathlib.Path(sys.argv[1]).glob("*/*.png"):
    Image.open(f).convert("RGB").save(f.with_suffix(".jpg"), quality=85); f.unlink()
P
