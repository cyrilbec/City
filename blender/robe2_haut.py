"""Corsage et manches de la robe portefeuille en maillage de peau (et non plus en tissu) : coutures fermées et poids lissés.

Le corsage était un tissu entièrement attaché aux os, dont le maillage simulé, réduit à 10 %, était troué : à l'épaule, aux coudes et dans le dos, le maillage affiché qui le suivait
se déchirait. Ici : les manches, chiffonnées et percées au coude, sont coupées net au-dessus du coude et finies par un revers ; les petits trous sont bouchés ; chaque sommet reçoit les
poids du corps, lissés sur la surface. Deux sommets à la même place ont les mêmes poids : aucune couture ne peut s'ouvrir.
Les fentes d'emmanchure restantes sont fermées en éventail.

    blender.exe -b --factory-startup -P blender/robe2_haut.py -- [dossier de robe2]

Entrées : `out/camille/corps.fbx`, `<dossier>/haut_rendu.fbx`. Sorties : `<dossier>/haut_peau.fbx` (lu par l'étape `haut4` de `unreal/scripts/robe.py`), `haut_poids.json`."""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc
from mathutils.kdtree import KDTree

RACINE = Path(__file__).resolve().parent.parent
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
S = Path(args[0]) if args else RACINE / "out" / "camille" / "robe2"
MANCHE = 0.5            # une boucle de bord plus longue (m) est le bout d'une manche : elle reste ouverte
SOUDURE = 0.0025        # bords à moins de cette distance : soudés (les coutures du modèle laissaient un trait pointillé)
COUTURE = 0.012         # deux bords à moins de cette distance sont les deux lèvres d'une même couture : mêmes poids
LISSAGE = 12            # passes de lissage des poids sur la surface
COUPE = 0.205           # les manches sont coupées à cette distance de l'épaule le long du bras (le coude est à 0,27) : au-delà, le modèle mis à la taille était chiffonné
REVERS = 0.036          # hauteur du revers qui finit la manche
PANS = 72               # facettes du revers


def corps():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(RACINE / "out" / "camille" / "corps.fbx"))
    o = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("LOD0"))
    noms = [g.name for g in o.vertex_groups]
    V = [o.matrix_world @ v.co for v in o.data.vertices]
    F = [list(p.vertices) for p in o.data.polygons]
    W = np.zeros((len(V), len(noms)))
    for v in o.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    W /= W.sum(1, keepdims=True) + 1e-12
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    J = {b.name: arm.matrix_world @ b.head_local for b in arm.data.bones}
    return noms, V, F, W, J


def boucles(bm):
    reste = {e for e in bm.edges if len(e.link_faces) == 1}
    res = []
    while reste:
        e = reste.pop()
        pile, boucle = [e], [e]
        while pile:
            for v in pile.pop().verts:
                for f in v.link_edges:
                    if f in reste:
                        reste.remove(f)
                        pile.append(f)
                        boucle.append(f)
        res.append(boucle)
    return res


def manche(bm, M, J, cote, uv):
    """Coupe la manche de ce côté au-dessus du coude et la finit par un revers net (bord replié à l'intérieur)."""
    signe = 1 if cote == "l" else -1
    a = J[f"upperarm_{cote}"]
    u = (J[f"lowerarm_{cote}"] - a).normalized()
    e1 = u.orthogonal().normalized()
    e2 = u.cross(e1)
    Mi = M.inverted()

    def repere(p):
        q = p - a
        t = q.dot(u)
        r = q - u * t
        return t, r.length, math.atan2(r.dot(e2), r.dot(e1))

    def dans(v, t0, rayon=0.11):
        p = M @ v.co
        t, r, _ = repere(p)
        return p.x * signe > 0.16 and t > t0 and r < rayon

    geom = [f for f in bm.faces if all(dans(v, COUPE - 0.06) for v in f.verts)]
    geom += list({e for f in geom for e in f.edges}) + list({v for f in geom for v in f.verts})
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Mi @ (a + u * COUPE), plane_no=(M.to_3x3().transposed() @ u).normalized(), clear_outer=True, dist=1e-6)
    reste = [v for v in bm.verts if dans(v, COUPE + 0.0015, 0.13)]         # ce qui dépasse encore (revers d'origine, côté avant-bras)
    bmesh.ops.delete(bm, geom=reste, context="VERTS")
    # rayon du revers, par secteur : le tissu le plus au large dans la hauteur du revers
    R = np.zeros(PANS)
    echelle = []
    for f in bm.faces:
        if not all(dans(v, COUPE - REVERS - 0.012) for v in f.verts):
            continue
        for v in f.verts:
            t, r, th = repere(M @ v.co)
            k = int((th + math.pi) / (2 * math.pi) * PANS) % PANS
            R[k] = max(R[k], r)
        if uv:
            l = f.loops
            d3 = (l[1].vert.co - l[0].vert.co).length * M.median_scale
            if d3 > 0.002:
                echelle.append(((l[1][uv].uv - l[0][uv].uv).length / d3, l[0][uv].uv.copy()))
    plein = R > 0.02
    R = np.interp(np.arange(PANS), np.arange(PANS)[plein], R[plein], period=PANS)
    for _ in range(6):                                              # contour adouci, sans jamais rentrer sous le tissu
        R = np.maximum(R - 0.0015, 0.25 * np.roll(R, 1) + 0.5 * R + 0.25 * np.roll(R, -1))
    dens = float(np.median([e[0] for e in echelle])) if echelle else 0.5
    uv0 = echelle[len(echelle) // 2][1] if echelle else Vector((0.5, 0.5))
    # (position le long du bras, écart au rayon) : bord haut rentré, plat légèrement bombé, lisière ronde, ourlet rentré
    profil = ((-REVERS, -0.0015), (-REVERS + 0.001, 0.0028), (-REVERS + 0.005, 0.0042), (-REVERS * 0.5, 0.0046), (-0.006, 0.0042), (-0.001, 0.0034), (0.002, 0.0016), (0.001, -0.0008), (-0.008, -0.0025), (-REVERS * 0.8, -0.003))
    anneaux = []
    for s, dr in profil:
        an = []
        for k in range(PANS):
            th = -math.pi + (k + 0.5) / PANS * 2 * math.pi
            p = a + u * (COUPE + s) + (e1 * math.cos(th) + e2 * math.sin(th)) * (R[k] + dr)
            an.append(bm.verts.new(Mi @ p))
        anneaux.append(an)
    faces = []
    for i in range(len(profil) - 1):
        for k in range(PANS):
            j = (k + 1) % PANS
            f = bm.faces.new((anneaux[i][k], anneaux[i][j], anneaux[i + 1][j], anneaux[i + 1][k]))
            f.smooth = True
            faces.append(f)
            if uv:
                for l, (ii, kk) in zip(f.loops, ((i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k))):
                    l[uv].uv = (uv0.x + dens * kk / PANS * 2 * math.pi * 0.055, uv0.y + dens * profil[ii][0])
    f = faces[3 * PANS]                                             # normales vers l'extérieur
    f.normal_update()
    c = M @ f.calc_center_median()
    if (M.to_3x3() @ f.normal).dot(c - (a + u * (c - a).dot(u))) < 0:
        bmesh.ops.reverse_faces(bm, faces=faces)
    print(f"[haut] manche {cote} : coupée à {COUPE} m de l'épaule, revers de rayon {R.min() * 100:.1f} à {R.max() * 100:.1f} cm")


noms, V, F, W, J = corps()
arbre = BVHTree.FromPolygons(V, F)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(S / "haut_rendu.fbx"))
obj = next(o for o in bpy.data.objects if o.type == "MESH")

# 1. fentes bouchées (le maillage est soudé par position ; les UV, portés par les coins de face, restent)
bm = bmesh.new()
bm.from_mesh(obj.data)
M = obj.matrix_world
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005 / M.median_scale)
bmesh.ops.remove_doubles(bm, verts=list({v for e in bm.edges if len(e.link_faces) == 1 for v in e.verts}), dist=SOUDURE / M.median_scale)   # coutures entrouvertes
uv = bm.loops.layers.uv.active
for cote in ("l", "r"):
    manche(bm, M, J, cote, uv)
bouchees, ajoutees = 0, 0
for b in boucles(bm):
    b = [e for e in b if e.is_valid]
    long = sum((M @ e.verts[0].co - M @ e.verts[1].co).length for e in b)
    if long > MANCHE:
        continue
    coin = {v: l[uv].uv.copy() for e in b for v in e.verts for l in v.link_loops} if uv else {}
    faces = bmesh.ops.holes_fill(bm, edges=b, sides=0)["faces"]
    if not faces:
        continue
    for f in faces:
        f.smooth = True
        for l in f.loops:
            if l.vert in coin:
                l[uv].uv = coin[l.vert]
    bmesh.ops.triangulate(bm, faces=faces)
    bouchees += 1
    ajoutees += len(faces)
# 1 bis. les fentes d'emmanchure restantes (contours ramifiés, que holes_fill laisse) s'ouvraient en trou à l'épaule quand le bras se lève : fermées en éventail depuis leur centre
eventails = 0
for b in boucles(bm):
    bouts = {v for e in b for v in e.verts}
    c = sum((M @ v.co for v in bouts), Vector()) / len(bouts)
    long = sum((M @ e.verts[0].co - M @ e.verts[1].co).length for e in b)
    if not (0.02 < long < MANCHE and 0.11 < abs(c.x) < 0.2 and c.z > 1.18):
        continue
    centre = bm.verts.new(M.inverted() @ (c - Vector((0.006 if c.x > 0 else -0.006, 0, 0))))      # un peu rentré
    solde, uvs, faces = {}, {}, []
    for e in b:
        l = e.link_loops[0]
        v1, v2 = l.vert, l.link_loop_next.vert
        if uv:
            uvs[v1], uvs[v2] = l[uv].uv.copy(), l.link_loop_next[uv].uv.copy()
        solde[v1] = solde.get(v1, 0) + 1
        solde[v2] = solde.get(v2, 0) - 1
        faces.append((v2, v1, centre))
    plus = [v for v, k in solde.items() for _ in range(max(k, 0))]           # bouts d'un contour qui ne se referme pas : reliés deux à deux, au plus près
    moins = [v for v, k in solde.items() for _ in range(max(-k, 0))]
    for v in plus:
        if moins:
            w = min(moins, key=lambda o: (o.co - v.co).length)
            moins.remove(w)
            faces.append((v, w, centre))
    for t in faces:
        if len(set(t)) < 3 or bm.faces.get(t):
            continue
        f = bm.faces.new(t)
        f.smooth = True
        if uv:
            for m in f.loops:
                m[uv].uv = uvs.get(m.vert, next(iter(uvs.values())))
    eventails += 1
print(f"[haut] fentes d'emmanchure fermées en éventail : {eventails}")
bm.normal_update()
print(f"[haut] fentes bouchées : {bouchees} ({ajoutees} faces)")

# 2. poids : ceux du point de la peau visé à travers le tissu (le long de la normale), sinon le plus proche
bm.verts.index_update()
P = [M @ v.co for v in bm.verts]
N = [(M.to_3x3() @ v.normal).normalized() for v in bm.verts]
H = np.zeros((len(P), len(noms)))
dist = np.zeros(len(P))
for i, p in enumerate(P):
    q, n, f, d = arbre.find_nearest(p)
    dist[i] = d
    r = arbre.ray_cast(p, -N[i], 0.05)
    if r[0] is not None and r[1].dot(N[i]) > 0.3 and r[3] < d * 2.5 + 0.01:
        q, f = r[0], r[2]
    k = poly_3d_calc([V[j] for j in F[f]], q)
    H[i] = sum(w * W[j] for w, j in zip(k, F[f]))
kd = KDTree(len(P))
for i, p in enumerate(P):
    kd.insert(p, i)
kd.balance()
paires = [(e.verts[0].index, e.verts[1].index) for e in bm.edges]
bord = {v.index for e in bm.edges if len(e.link_faces) == 1 for v in e.verts}
for i in bord:                                      # les lèvres d'une couture : liées pour le lissage
    paires += [(i, j) for _q, j, d in kd.find_range(P[i], COUTURE) if j != i]
E = np.array(paires)
deg = np.zeros(len(P))
np.add.at(deg, E[:, 0], 1)
np.add.at(deg, E[:, 1], 1)
for _ in range(LISSAGE):
    Z = np.zeros_like(H)
    np.add.at(Z, E[:, 0], H[E[:, 1]])
    np.add.at(Z, E[:, 1], H[E[:, 0]])
    H = 0.4 * H + 0.6 * Z / np.maximum(deg, 1)[:, None]
    H /= H.sum(1, keepdims=True) + 1e-12
for i, p in enumerate(P):                           # mêmes poids à la même place
    for _q, j, _d in kd.find_range(p, 0.001):
        if j > i:
            H[j] = H[i] = (H[i] + H[j]) / 2
print("[haut] distance à la peau (mm) : médiane %.1f, max %.1f" % (np.median(dist) * 1000, dist.max() * 1000))

bm.to_mesh(obj.data)
bm.free()
res = []
for i, p in enumerate(P):
    k = np.argsort(H[i])[::-1][:8]
    k = [int(j) for j in k if H[i][j] > 0.004]
    s = float(H[i][k].sum())
    res.append([round(p.x * 100, 3), round(-p.y * 100, 3), round(p.z * 100, 3)] + [x for j in k for x in (j, round(float(H[i][j]) / s, 4))])
utiles = sorted({r[m] for r in res for m in range(3, len(r), 2)})
print("[haut] sommets", len(res), "os utiles", len(utiles), [noms[j] for j in utiles])
(S / "haut_poids.json").write_text(json.dumps({"os": noms, "sommets": res}, separators=(",", ":")), encoding="utf-8")
bpy.ops.object.select_all(action="DESELECT")
obj.select_set(True)
bpy.context.view_layer.objects.active = obj
# mêmes réglages d'export que robe2_camille.py
bpy.ops.export_scene.fbx(filepath=str(S / "haut_peau.fbx"), use_selection=True, object_types={"MESH"}, mesh_smooth_type="FACE", add_leaf_bones=False)
