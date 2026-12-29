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
RAYON_COU, Z_DEVANT, Z_DOS = 0.066, 1.568, 1.614     # volume retiré du corps : rayon du cou, hauteur du col
Y_DOS, RABAT = 0.075, 0.4                    # col du dos rabattu au-delà de cette profondeur
HAUT_COL = 0.148                         # dessus du col du buste (repère de la tête)
FONDU_HAUT, FONDU_BAS = -0.015, -0.045      # hauteurs (repère de la tête) du raccord du cou


def creuse(corps, pose, s):
    """Retire du corps sa tête, ses cheveux et la peau du cou avec un volume plein : la coupe reste fermée."""
    n = 96
    anneaux = []
    for i in range(n):
        a = 2 * np.pi * i / n                           # 0 = devant
        d = np.array((np.sin(a), -np.cos(a)))
        y = COU_Y + d[1] * RAYON_COU / s
        bas = pose(np.array((d[0] * RAYON_COU / s, y, abel.z_coupe(y) - 0.035)))
        axe = pose(np.array((0, COU_Y, 0.15)))
        haut = Z_DEVANT + (Z_DOS - Z_DEVANT) * min(1.0, (1 - np.cos(a)) / 1.0)
        cote = min(1.0, (1 - np.cos(a)) / 0.8)              # devant, rien ne monte : l'ancienne barbe part
        def p(r, z):
            return (axe[0] + d[0] * r, axe[1] + d[1] * r, z)
        anneaux.append([tuple(bas), p(RAYON_COU, haut - 0.018), p(RAYON_COU + 0.022, haut), p(0.105, haut + 0.006 * cote), p(0.15, haut + 0.05 * cote), p(0.24, haut + 0.07 * cote), p(0.24, 2.1)])
    bm = bmesh.new()
    col = [[bm.verts.new(q) for q in c] for c in anneaux]
    fond = bm.verts.new(np.mean([c[0] for c in anneaux], axis=0))
    ciel = bm.verts.new((np.mean([c[6][0] for c in anneaux]), np.mean([c[6][1] for c in anneaux]), 2.1))
    for i in range(n):
        u, v = col[i], col[(i + 1) % n]
        bm.faces.new((fond, v[0], u[0]))
        for k in range(6):
            bm.faces.new((u[k], v[k], v[k + 1], u[k + 1]))
        bm.faces.new((ciel, u[6], v[6]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("gabarit")
    bm.to_mesh(me)
    bm.free()
    outil = bpy.data.objects.new("gabarit", me)
    bpy.context.scene.collection.objects.link(outil)
    me.materials.append(corps.data.materials[0])
    m = corps.modifiers.new("coupe", "BOOLEAN")
    m.operation, m.object, m.solver = "DIFFERENCE", outil, "EXACT"
    m.use_self, m.use_hole_tolerant = False, True
    bpy.context.view_layer.objects.active = corps
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(outil)
    abel.coupe(corps, lambda c: np.ones(len(c), bool))   # seuls les débris détachés partent
    bm = bmesh.new()
    bm.from_mesh(corps.data)
    print("CORPS bord", sum(e.is_boundary for e in bm.edges), "faces", len(bm.faces))
    bm.free()


def adoucit(corps):
    """Arrondit l'arête laissée par la coupe en haut du col et efface la bosse inventée dans le dos."""
    bm = bmesh.new()
    bm.from_mesh(corps.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=4e-4)
    for centre, demi, tours in ((None, None, 30), ((0, 0.12, 1.571), (0.05, 0.08, 0.024), 60)):
        if centre is None:
            zone = [v for v in bm.verts if 1.55 < v.co.z < 1.66 and v.co.z > Z_DEVANT - 0.016
                    and abs(v.co.x) < 0.17 and any(e.calc_face_angle(0) > 0.6 for e in v.link_edges)]
            zone = list({o for v in zone for e in v.link_edges for o in e.verts})
        else:
            zone = [v for v in bm.verts if all(abs(v.co[i] - centre[i]) < demi[i] for i in range(3))]
        for _ in range(tours):
            bmesh.ops.smooth_vert(bm, verts=zone, factor=0.6, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        print("ADOUCI", len(zone))
    bm.to_mesh(corps.data)
    bm.free()


def degonfle(corps):
    """Le col du dos, gonflé en capuche, est rabattu vers le corps."""
    co = abel.sommets(corps)
    x, y, z = co.T
    poids = np.clip((0.15 - np.abs(x)) / 0.06, 0, 1) * np.clip((z - 1.46) / 0.05, 0, 1) * np.clip((1.64 - z) / 0.02, 0, 1)
    for i in np.nonzero((poids > 0) & (y > Y_DOS))[0]:
        v = corps.data.vertices[i].co
        v.y -= (v.y - Y_DOS) * RABAT * poids[i]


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
        col |= (c[:, 1] > 0.068) & (c[:, 2] < HAUT_COL + 0.014)             # plateau du col derrière la nuque
        cheveux = (r > 0.06) & (c[:, 2] >= HAUT_COL) & (c[:, 1] > 0)          # mèches qui descendent sur la nuque
        return (((h > 0.012) | cheveux) & ~col) | ((h > -abel.RECOUVRE) & (r < COU_R))

    peau = BVHTree.FromObject(corps, bpy.context.evaluated_depsgraph_get())    # corps avant la coupe
    abel.coupe(tete, garde_tete, 2500)
    v = abel.sommets(tete)
    neuve = BVHTree.FromPolygons([Vector(s * R @ q + t) for q in v], [list(f.vertices) for f in tete.data.polygons])

    creuse(corps, lambda b: t + s * R @ b, s)
    adoucit(corps)
    degonfle(corps)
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
    rend(SORTIE / f"montage{passe}_cou.png", 1.575, 0.30, (0, 40, 90, 140))
    rend(SORTIE / f"montage{passe}_haut.png", 1.66, 0.55, (0, 90, 140, 180))
    rend(SORTIE / f"montage{passe}_pied.png", 0.93, 2.05, (0, 45, 90, 180))


monte(sys.argv[sys.argv.index("--") + 1])
