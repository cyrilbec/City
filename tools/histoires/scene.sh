#!/bin/bash
# tools/histoires/scene.sh <essai> <histoire> [options d'essai.sh…] : tout ce qu'il faut entre une modification et ses captures, dans l'ordre :
# contrôle de la fiche, compilation (VC_SANS_COMPILER=1 : non), lèvres des voix nouvelles, partie, tri. S'arrête au premier échec.
D=$(dirname "$0")
[ -n "$2" ] || { echo "usage : scene.sh <essai> <histoire> [options…]"; exit 2; }
ESSAI=$1 HIST=$2; shift 2
date +"contrôle %H:%M:%S"
python "$D/../verif_histoires.py" "$HIST" | grep -v "  avis" ; [ "${PIPESTATUS[0]}" = 0 ] || exit 1
if [ -z "$VC_SANS_COMPILER" ]; then date +"compilation %H:%M:%S"; bash "$D/compiler.sh" || exit 1; fi
date +"lèvres %H:%M:%S"; bash "$D/visages.sh" "$HIST" > /tmp/lv_$$ 2>&1; C=$?; grep -E "ÉCHEC|REVOIR|terminé|à revoir|Error" /tmp/lv_$$ | cut -c1-260; rm -f /tmp/lv_$$
grep -q " faits, 0 ratés" "$D/../../out/visages_$HIST.log" || { echo "lèvres : code $C"; exit 1; }
date +"partie %H:%M:%S"; bash "$D/essai.sh" "$ESSAI" "$HIST" "$@"
date +"fin %H:%M:%S"
