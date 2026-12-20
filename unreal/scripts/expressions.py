"""Exporte les courbes faciales des poses MetaHuman d'Epic (Facial_Poses) vers Data/expressions_camille.json.

Lu par le greffon VCDialogue (VCScene) : pour chaque émotion renvoyée par le moteur, Camille mélange ces poses
(happy, sad, anger, fear, surprise) en courbes CTRL_expressions_*, que le visage MetaHuman recopie du corps.
Commande : UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/expressions.py -unattended
"""
import json
import os
import unreal

RACINE = "/MetaHumanCharacter/Optional/Animation/TemplateAnimations/Facial_Poses/"
POSES = {"anger": "Anger", "fear": "Fear", "happy": "Happy", "sad": "Sad", "surprise": "Surprise"}
SORTIE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "VieuxCarre", "Data", "expressions_camille.json"))

lib = unreal.AnimationLibrary
res = {}
for cle, dossier in POSES.items():
    a = unreal.load_asset("%s%s/mhc_mh002_fmn_f_gpf_%s_s001" % (RACINE, dossier, cle))
    if a is None:
        unreal.log_warning("[expressions] pose absente : " + cle)
        continue
    courbes = {}
    for n in lib.get_animation_curve_names(a, unreal.RawCurveTrackTypes.RCT_FLOAT):
        _t, v = lib.get_float_keys(a, n)
        if len(v) and abs(v[0]) > 1e-4:
            courbes[str(n)] = round(float(v[0]), 4)
    res[cle] = courbes
    unreal.log("[expressions] %s : %d courbes" % (cle, len(courbes)))
with open(SORTIE, "w", encoding="utf-8") as f:
    json.dump(res, f, indent=0, sort_keys=True)
unreal.log_warning("[expressions] écrit " + SORTIE)
