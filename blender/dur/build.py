"""Construit les images dures : blender -b --factory-startup -P blender/dur/build.py -- [noms...] [--sans-apercu]
Sans nom : tout. Sorties dans out/dur/<nom>/ (FBX, textures, fiche.json), aperçus dans out/dur/_apercus/."""
import sys
import time
import traceback
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path += [str(ICI), str(ICI.parent), str(ICI.parent.parent)]

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

import lib  # noqa: E402

APERCUS = lib.SORTIE / "_apercus"
CHAUD, FROID = (1.0, .60, .28), (.55, .66, 1.0)


def vues_auto(ob, rep):
    """Une vue d'ensemble de trois quarts, et un gros plan sur le visage s'il y en a un."""
    co = np.array([v.co for v in ob.data.vertices])
    a, b = co.min(0), co.max(0)
    c = (a + b) / 2
    r = float(np.linalg.norm(b - a)) / 2
    d = Vector((.55, -1, .45)).normalized() * r * 3.6
    vues = [(Vector(c) + d, Vector(c), 60, [(Vector(c) + Vector((-1.2 * r, -1.6 * r, 1.4 * r)), 28 * r * r, CHAUD, .3 * r), (Vector(c) + Vector((2 * r, -.3 * r, 1.0 * r)), 9 * r * r, FROID, r)], "")]
    if "visage" in rep:
        v, n = rep["visage"]
        v, n = Vector(v), Vector(n).normalized()
        u = n.orthogonal() if abs(n.z) > .9 else Vector((0, 0, 1))
        cote = n.cross(u).normalized()
        cam = v + n * .42 + cote * .08 + Vector((0, 0, .02))
        vues.append((cam, v, 70, [(v + n * .5 - cote * .5 + Vector((0, 0, .12)), 7, CHAUD, .1), (v + n * .1 + cote * .6 + Vector((0, 0, .35)), 2.2, FROID, .4)], "_visage"))
    return vues


def main():
    import table
    registre = {}
    for n in table.CONVIVES:
        def f(n=n):
            obs, c, rep = table.construire(n)
            yeux = (c.points["LEye"] + c.points["REye"]) / 2
            face = c.points["MNose"] - c.points["Head"]
            rep["visage"] = [list(yeux + Vector((0, -.02, -.03))), [face.x, face.y, face.z * .3]]
            return obs, rep
        registre[f"SM_table_{n}"] = f
    registre["SM_larme"] = lambda: (table.larme(), {})
    registre["SM_mouche"] = lambda: (table.mouche_seule(), {})
    registre["SM_bobine"] = lambda: (table.bobine(), {})
    registre["SM_coussin_c"] = lambda: (table.coussin("C"), {})
    registre["SM_coussin_r"] = lambda: (table.coussin("R"), {})
    registre["SM_mains_cousues"] = lambda: table.mains_cousues()
    for mod in ("betes", "salles", "gisants", "royal", "royal_corps"):
        if (ICI / f"{mod}.py").exists():
            registre.update(__import__(mod).REGISTRE)
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    apercu = "--sans-apercu" not in args
    noms = [a for a in args if not a.startswith("--")] or list(registre)
    APERCUS.mkdir(parents=True, exist_ok=True)
    echecs = []
    for nom in noms:
        t = time.time()
        try:
            lib.vider()
            obs, rep = registre[nom]()
            infos = {k: v for k, v in rep.items() if k not in ("vues", "visage")}
            ob = lib.exporter(nom, obs, {"reperes": infos})
            if apercu:
                for cam, vise, foc, lum, suf in rep.get("vues") or vues_auto(ob, rep):
                    lib.studio(cam, vise, APERCUS / f"{nom}{suf}.png", focale=foc, taille=(800, 800), lumieres=lum, sol=float(min(v.co.z for v in ob.data.vertices)), samples=24)
            print(f"[dur] {nom} fait en {time.time() - t:.0f} s ; repères {infos}", flush=True)
        except Exception:
            traceback.print_exc()
            echecs.append(nom)
    print("[dur] échecs :", echecs or "aucun", flush=True)


main()
