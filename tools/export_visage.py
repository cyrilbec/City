"""Mouvements du visage des clips Rocketbox (paroles, rires, clignements) pour le greffon VCVisage.

    blender -b --factory-startup -P tools/export_visage.py -- [clip,clip...]

Les clips exportés par `passants.bake` ne portent que des rotations : les lèvres, les joues et les paupières, qui bougent par translation, y sont perdues.
Ce script les relève dans les mêmes fichiers et écrit `unreal/VieuxCarre/Data/visage_clips.json` : 15 valeurs par seconde, au même temps que les clips.
Canaux (int8, base64, image par image) : voir CANAUX ; valeur = octet / 127 x échelle. Les clips dont le visage ne bouge pas sont omis.
"""
import base64
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "blender"), str(ROOT)]
import passants as P  # noqa: E402
import people  # noqa: E402

DST = ROOT / "unreal" / "VieuxCarre" / "Data" / "visage_clips.json"
# nom, échelle : degrés (mâchoire), centimètres (lèvres, coins, joues, sourcils), 0 à 1 (paupières fermées, yeux plissés)
CANAUX = [("machoire", 12.), ("bas_avant", 1.5), ("bas_haut", 1.5), ("haut_avant", 1.5), ("haut_haut", 1.5),
          ("coinG_dehors", 1.5), ("coinG_haut", 1.5), ("coinG_avant", 1.5), ("coinD_dehors", 1.5), ("coinD_haut", 1.5), ("coinD_avant", 1.5),
          ("joue", 1.2), ("sourcil", 1.2), ("sourcil_ext", 1.2), ("clin", 1.), ("plisse", 1.)]
PAS = 2                                                # une image sur deux : 15 par seconde


def releve(g, clip):
    obs = people.load(P.move_path(g, clip))
    a = next(o for o in obs if o.type == "ARMATURE")
    f0, f1 = (int(x) for x in a.animation_data.action.frame_range)
    f0, f1 = max(f0, 1), min(f1, 900)                  # même fenêtre que export_passants.py
    B, sc = a.data.bones, bpy.context.scene
    tete = B["Bip01 Head"].matrix_local
    H = (a.matrix_world @ tete).to_3x3().normalized()
    ech = a.matrix_world.to_scale()[0] * 100           # unités du fichier vers cm
    rel = {k: tete.inverted() @ B["Bip01 " + k].matrix_local for k in ("MJaw", "MUpperLip", "LMouthCorner", "RMouthCorner", "LCheek", "RCheek", "LInnerEyebrow",
           "RInnerEyebrow", "MMiddleEyebrow", "LOuterEyebrow", "ROuterEyebrow", "LEyeBlinkTop", "REyeBlinkTop", "LEyeBlinkBottom", "REyeBlinkBottom")}
    lev0 = B["Bip01 MJaw"].matrix_local.inverted() @ B["Bip01 MBottomLip"].matrix_local
    res = []
    for f in range(f0, f1 + 1, PAS):
        sc.frame_set(f)
        h = a.pose.bones["Bip01 Head"].matrix.inverted()
        M = {k: h @ a.pose.bones["Bip01 " + k].matrix for k in rel}
        d = {k: H @ (M[k].translation - rel[k].translation) * ech for k in rel}
        mach = math.degrees((H @ (M["MJaw"].to_3x3().normalized() @ rel["MJaw"].to_3x3().normalized().inverted()) @ H.inverted()).to_euler().x)
        lev = a.pose.bones["Bip01 MJaw"].matrix.inverted() @ a.pose.bones["Bip01 MBottomLip"].matrix
        dl = H @ (rel["MJaw"].to_3x3() @ (lev.translation - lev0.translation)) * ech + d["MJaw"]
        demi = math.radians(mach / 2)
        ligne = [mach, -dl.y, dl.z, -d["MUpperLip"].y, d["MUpperLip"].z]
        for c, sg in (("L", 1), ("R", -1)):
            r = H @ (rel[c + "MouthCorner"].translation - rel["MJaw"].translation) * ech       # la moitié du mouvement de la mâchoire est rendue par le jeu
            dy, dz = r.y * math.cos(demi) - r.z * math.sin(demi) - r.y, r.y * math.sin(demi) + r.z * math.cos(demi) - r.z
            q = d[c + "MouthCorner"]
            ligne += [sg * q.x, q.z - dz, -(q.y - dy)]
        ligne += [(d["LCheek"].z + d["RCheek"].z) / 2, (d["LInnerEyebrow"].z + d["RInnerEyebrow"].z + d["MMiddleEyebrow"].z) / 3,
                  (d["LOuterEyebrow"].z + d["ROuterEyebrow"].z) / 2,
                  float(np.clip(-(d["LEyeBlinkTop"].z + d["REyeBlinkTop"].z) / 2 / 1.15, 0, 1)),
                  float(np.clip((d["LEyeBlinkBottom"].z + d["REyeBlinkBottom"].z) / 2 / .8, 0, 1))]
        res.append(ligne)
    people.drop(obs)
    return np.array(res)


def main():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    voulus = a[0].split(",") if a else None
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ech = np.array([e for _, e in CANAUX])
    out = {"fps": P.FPS / PAS, "canaux": [n for n, _ in CANAUX], "echelles": ech.tolist(), "clips": {}}
    for g in ("F", "M"):
        for clip in P.available(g):
            if voulus and clip not in voulus:
                continue
            try:
                q = releve(g, clip)
            except (KeyError, StopIteration, RuntimeError) as e:
                print("sans visage :", g, clip, e, flush=True)
                continue
            amp = np.ptp(q[:, :11], 0).max()
            if amp < .12 and np.ptp(q[:, 11:], 0).max() < .12:
                continue
            i8 = np.clip(np.round(q / ech * 127), -127, 127).astype(np.int8)
            parole = np.ptp(q[:, 2]) > .5
            out["clips"][f"{g}_{clip}"] = {"n": len(q), "parole": bool(parole), "d": base64.b64encode(i8.tobytes()).decode()}
            print(g, clip, len(q), "parole" if parole else "", "machoire %.1f" % q[:, 0].max(), "coin %.2f" % q[:, 6].max(), flush=True)
    dst = DST if not voulus else Path(a[1])
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print("écrit", dst, len(out["clips"]), "clips", dst.stat().st_size // 1024, "Ko")


main()
