"""blender -b --factory-startup --python-exit-code 1 -P tools/trellis/abel_blanc.py -- PASSE

Abel en blanc mat (essai 1024) : tête générée seule montée sur le corps, avec le recalage et la coupe d'abel.py.
Sorties dans E:/Cities/personnages/Abel/essai_1024 ; rendus en matière unie pour juger la forme."""
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).parent))
import abel
from gros_plans import rend

SORTIE = Path("E:/Cities/personnages/Abel/essai_1024")
# plan de coupe dans le repère de la tête (0,40 m) : (y, z) sous la barbe, (y, z) au-dessus du col derrière
abel.AVANT, abel.ARRIERE = (-0.11, 0.100), (0.11, 0.142)
abel.ECHELLE0 = 1.0
abel.RECOUVRE = 0.045
COU_Y, COU_R = -0.01, 0.085
HAUT_COL = 0.148                         # dessus du col du buste (repère de la tête)
FONDU_HAUT, FONDU_BAS = -0.015, -0.045      # hauteurs (repère de la tête) du raccord du cou


def ferme_col(corps, neuve):
    """Rabat le bord ouvert du col sur le cou et efface la bosse inventée au dos du col."""
    bm = bmesh.new()
    bm.from_mesh(corps.data)
    cibles = {}
    for v in bm.verts:
        if v.is_boundary and v.co.z > 1.45:
            q, n, _, d = neuve.find_nearest(v.co)
            if d < 0.05:
                cibles[v] = q - n * 0.002
    anneau, poids = list(cibles), dict.fromkeys(cibles, 1.0)
    dep = {v: cibles[v] - v.co for v in anneau}
    for w in (0.8, 0.6, 0.4, 0.2):                      # le déplacement s'éteint sur quelques rangs
        suite = []
        for v in anneau:
            for e in v.link_edges:
                o = e.other_vert(v)
                if o not in dep:
                    dep[o] = dep[v]
                    poids[o] = w
                    suite.append(o)
        anneau = suite
    for v, d in dep.items():
        v.co += d * poids[v]
    bord = [v for v in bm.verts if v.is_boundary and v.co.z > 1.45]
    for _ in range(20):                                 # dents de la coupe
        neuf = {}
        for v in bord:
            vs = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
            if len(vs) == 2:
                neuf[v] = v.co.lerp((vs[0] + vs[1]) / 2, 0.6)
        for v, co in neuf.items():
            v.co = co
    for _ in range(8):
        bmesh.ops.smooth_vert(bm, verts=list(dep), factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bosse = [v for v in bm.verts if abs(v.co.x) < 0.05 and abs(v.co.z - 1.571) < 0.024 and v.co.y > 0.06]
    for _ in range(60):
        bmesh.ops.smooth_vert(bm, verts=bosse, factor=0.6, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    print("COL bord", len(cibles), "bosse", len(bosse))
    bm.to_mesh(corps.data)
    bm.free()


def monte(passe):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    corps, tete = abel.importe("abelblanc_34_s101"), abel.importe("abelblanc_tete_s101")
    corps.name, tete.name = "abel_corps", "abel_tete"
    s, R, t = abel.recale(tete, corps)
    inv = lambda c: (c - t) @ R / s                     # corps -> repère de la tête
    axe = t + s * R @ np.array((0, COU_Y, 0.15))

    def garde_tete(c):
        h = c[:, 2] - abel.z_coupe(c[:, 1])
        r = np.hypot(c[:, 0], c[:, 1] - COU_Y)
        col = (r > 0.095) & (c[:, 2] < HAUT_COL) & (c[:, 1] > -0.08)          # col du buste, hors barbe
        col |= (c[:, 1] > 0.072) & (c[:, 2] < HAUT_COL + 0.009)             # plateau du col derrière la nuque
        cheveux = (r > 0.06) & (c[:, 2] >= HAUT_COL) & (c[:, 1] > 0)          # mèches qui descendent sur la nuque
        return (((h > 0.012) | cheveux) & ~col) | ((h > -abel.RECOUVRE) & (r < COU_R))

    peau = BVHTree.FromObject(corps, bpy.context.evaluated_depsgraph_get())    # corps avant la coupe
    abel.coupe(tete, garde_tete, 2500)
    v = abel.sommets(tete)
    neuve = BVHTree.FromPolygons([Vector(s * R @ q + t) for q in v], [list(f.vertices) for f in tete.data.polygons])

    def garde_corps(c):
        b = inv(c)
        h = b[:, 2] - abel.z_coupe(b[:, 1])
        r = np.linalg.norm(c[:, :2] - axe[:2], axis=1)
        retire = np.zeros(len(c), bool)
        for i in np.nonzero((h > -0.035) & (r < 0.19))[0]:     # seulement ce que la nouvelle tête remplace
            d = neuve.find_nearest(Vector(c[i]))[3]
            if h[i] > 0:
                retire[i] = h[i] > 0.075 or d < 0.016
            else:                                               # peau du cou doublée
                retire[i] = r[i] < 0.08 and d < 0.009
        return ~retire

    abel.coupe(corps, garde_corps)
    ferme_col(corps, neuve)
    co = abel.sommets(tete)                             # repère de la tête, avant la pose
    h = co[:, 2] - abel.z_coupe(co[:, 1])
    cou = np.hypot(co[:, 0], co[:, 1] - COU_Y) < COU_R
    tete.data.transform(Matrix([[*(s * R[i]), t[i]] for i in range(3)] + [[0, 0, 0, 1]]))
    for i in np.nonzero(cou & (h < FONDU_HAUT))[0]:     # bas du cou plaqué sur le cou du corps
        v = tete.data.vertices[i]
        q, n, _, d = peau.find_nearest(v.co)
        if d > 0.03:
            continue
        w = min(1.0, (FONDU_HAUT - h[i]) / (FONDU_HAUT - FONDU_BAS))
        w = w * w * (3 - 2 * w)
        v.co = v.co.lerp(q + n * 0.0007, w)
    bpy.ops.export_scene.gltf(filepath=str(SORTIE / "abel.glb"), export_format="GLB")
    for o in (corps, tete):
        o.data.calc_loop_triangles()
        print("TRIANGLES", o.name, len(o.data.loop_triangles))
    print("HAUTEUR", max(v.co.z for o in (corps, tete) for v in o.data.vertices))
    mat = bpy.data.materials.new("argile")
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.5, 0.49, 0.48, 1)
    b.inputs["Roughness"].default_value = 0.8
    for o in (corps, tete):
        o.data.materials.clear()
        o.data.materials.append(mat)
    rend(SORTIE / f"montage{passe}_cou.png", 1.575, 0.26, (0, 40, -40, 90))
    rend(SORTIE / f"montage{passe}_haut.png", 1.66, 0.55, (0, 45, 90, 180))
    rend(SORTIE / f"montage{passe}_pied.png", 0.93, 2.05, (0, 45, 90, 180))


monte(sys.argv[sys.argv.index("--") + 1])
