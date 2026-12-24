"""Branches basses des chênes du bayou : disques à heurter, dans le repère de chaque modèle.

Lit les FBX exportés (out/bayou/ue/fbx/chene*.fbx), garde le bois (matériaux « ecorce ») à moins de 3,2 m de haut hors du fût, et le résume par cases de 50 cm
en disques (x, y, rayon, bas, haut), mètres, écrits dans unreal/VieuxCarre/Data/bayou/branches.json. Le jeu (VCBayou::PoserPieds) garde ceux qui sont entre les
genoux et le front une fois l'arbre posé sur le sol, et y met une capsule. À relancer après un changement de modèle d'arbre :

    blender -b --factory-startup -P tools/bayou_branches.py
"""
import json
from pathlib import Path

import bpy
import numpy as np

RACINE = Path(__file__).resolve().parents[1]
FUT = dict(chene5=.7, chene6=.65, chene9=1.1)          # rayons de VCBayou.cpp : le fût est déjà solide
CASE, HAUT = .5, 3.2
res = {}
for nom, fut in FUT.items():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(RACINE / "out" / "bayou" / "ue" / "fbx" / f"{nom}.fbx"))
    pts = []
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        me = o.data
        me.calc_loop_triangles()
        M = np.array(o.matrix_world)
        V = np.array([v.co for v in me.vertices]) @ M[:3, :3].T + M[:3, 3]
        bois = {i for i, m in enumerate(me.materials) if m and "ecorce" in m.name}
        T = np.array([t.vertices for t in me.loop_triangles if t.material_index in bois])
        if not len(T):
            continue
        A, B, C = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
        for u, v in ((.33, .33), (0, 0), (1, 0), (0, 1), (.5, 0), (0, .5), (.5, .5)):
            pts.append(A + (B - A) * u + (C - A) * v)
    P = np.vstack(pts)
    P = P[(P[:, 2] > 0) & (P[:, 2] < HAUT) & (np.hypot(P[:, 0], P[:, 1]) > fut + .15)]
    cases = {}
    for p in P:
        cases.setdefault((int(p[0] // CASE), int(p[1] // CASE), int(p[2] // .8)), []).append(p)
    D = []
    for Q in cases.values():
        if len(Q) < 6:
            continue
        Q = np.array(Q)
        c = (Q[:, :2].max(0) + Q[:, :2].min(0)) / 2
        r = float(np.percentile(np.hypot(*(Q[:, :2] - c).T), 90))
        if r < .04:          # brindille : on passe à travers
            continue
        D.append([round(float(c[0]), 2), round(float(c[1]), 2), round(min(max(r, .12), .34), 2), round(float(Q[:, 2].min()), 2), round(float(Q[:, 2].max()), 2)])
    res[nom] = D
    print(f"[branches] {nom} : {len(D)} disques, bois bas sur {len(P)} points")
(RACINE / "unreal" / "VieuxCarre" / "Data" / "bayou" / "branches.json").write_text(json.dumps(res), encoding="utf-8")
