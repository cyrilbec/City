"""Planche d'essai de quelques modèles du catalogue, hors de toute zone : on juge la forme avant de la semer.

    blender -b --factory-startup --python-exit-code 1 -P tools/nature/planche.py -- nat_yucca_a,nat_yucca_b
        --sortie out/zones/06/plantes/passe_1 [--vue ensemble|pres|dos] [--ecart 1.3] [--sol 0.45,0.20,0.09]
        [--soleil azimut,hauteur] [--loin] [--echantillons 64] [--nom fichier]

Les modèles sont rangés sur une ligne, l'un à côté de l'autre, avec une mire de 1,80 m ; « pres » : cadrage sur le pied, à
hauteur d'œil ; « dos » : l'autre côté ; --loin : la version lointaine. Affiche les triangles de chaque modèle.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ICI = Path(__file__).resolve().parent
RACINE = ICI.parents[1]
sys.path.insert(0, str(ICI))
import modeles as MD                                        # noqa: E402
import rendu as R                                           # noqa: E402


def main():
    a = argparse.ArgumentParser()
    a.add_argument("modeles")
    a.add_argument("--sortie", required=True)
    a.add_argument("--nom", default="")
    a.add_argument("--vue", default="ensemble")
    a.add_argument("--ecart", type=float, default=1.25)
    a.add_argument("--sol", default="0.42,0.19,0.085")
    a.add_argument("--soleil", default="215,38")
    a.add_argument("--loin", action="store_true")
    a.add_argument("--echantillons", type=int, default=64)
    a = a.parse_args(sys.argv[sys.argv.index("--") + 1:])
    catalogue = json.loads((RACINE / "monde/commun/nature_modeles.json").read_text(encoding="utf-8"))["modeles"]
    sc = R.scene_(a.echantillons, 100)
    MD.MATS.clear()
    x, haut, tri = 0.0, 0.0, {}
    for n in a.modeles.split(","):
        ob, loin, _ = MD.build(n, catalogue[n])
        tri[n] = [MD.triangles(ob), MD.triangles(loin) if loin else 0]
        ob = loin if a.loin and loin else ob
        R.lien(ob)
        V = np.empty(len(ob.data.vertices) * 3, np.float32)
        ob.data.vertices.foreach_get("co", V)
        V = V.reshape(-1, 3)
        lo, hi = V.min(0), V.max(0)
        l = max(hi[0] - lo[0], 0.3) * a.ecart
        ob.location = (x + l / 2 - (lo[0] + hi[0]) / 2, 0, 0)
        x += l
        haut = max(haut, hi[2])
    mire = R.maillage("mire", [(x + .1, 0, 0), (x + .45, 0, 0), (x + .45, 0, 1.8), (x + .1, 0, 1.8)], [(0, 1, 2, 3)], [R.mat_couleur("mire")],
                      np.array([(0.05, 0.22, 0.24)] * 4))
    mire.location.y = 0.3
    x += 0.55
    g = 60 + 6 * x
    R.maillage("table", [(-g, -g, 0), (g, -g, 0), (g, g, 0), (-g, g, 0)], [(0, 1, 2, 3)], [R.mat_couleur("table", bosse=0.1, ech=14.0)],
               np.array([tuple(float(v) for v in a.sol.split(","))] * 4))
    az, el = (float(v) for v in a.soleil.split(","))
    R.ciel(az, 0.8)
    R.lampe_soleil(az, el, 3.0, (1.0, 0.90, 0.76))
    cam = bpy.data.cameras.new("cam")
    c = R.lien(bpy.data.objects.new("cam", cam))
    sc.camera = c
    cam.clip_end = 5000
    s = 1 if a.vue == "dos" else -1
    large = max(x * 1.04, haut * 1.95)
    cible = Vector((x / 2, 0, haut * 0.46))
    cam.lens = 40
    d = large / 2 / math.tan(math.atan(18 / cam.lens))
    c.location = (x / 2, s * d, max(haut * 0.55, 0.25 * d * 0.7))
    if a.vue == "pres":
        cam.lens = 32
        large = min(large, 3.2)
        d = max(1.1, large / 2 / math.tan(math.atan(18 / cam.lens)))
        c.location, cible = (x / 2 - 0.3, -d, 1.55), Vector((x / 2, 0, min(haut * 0.4, 1.3)))
    c.rotation_euler = (cible - c.location).to_track_quat("-Z", "Y").to_euler()
    d_ = RACINE / a.sortie
    d_.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(d_ / ((a.nom or a.modeles.split(",")[0] + "_" + a.vue + ("_loin" if a.loin else "")) + ".jpg"))
    bpy.ops.render.render(write_still=True)
    R.log("planche", sc.render.filepath, tri)


main()
