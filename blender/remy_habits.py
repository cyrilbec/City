"""Habille le corps MetaHuman de Rémy (héros masculin, unreal/scripts/remy.py) avec la chemise, le pantalon de toile et les chaussures d'un personnage
Rocketbox (assets/people, licence MIT).

    blender -b --factory-startup -P blender/remy_habits.py [-- --corps <fbx> --tenue Male_Adult_14]

Les habits sont posés sur les articulations du corps MetaHuman, écartés de la peau, puis pondérés par le corps lui-même : ils bougent exactement comme lui.
La peau cachée est retirée : aucune jambe ne peut traverser le pantalon. Sorties dans out/vieux_carre/remy : SK_Remy_Body.fbx, habits_couleur.png,
habits_normale.png et des vues de contrôle.
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

ROOT = Path(__file__).resolve().parent.parent
SORTIE = ROOT / "out" / "vieux_carre" / "remy"
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(nom, defaut):
    return ARGS[ARGS.index(nom) + 1] if nom in ARGS else defaut


CORPS = arg("--corps", str(SORTIE / "MHC_Remy_Body.fbx"))
TENUE = arg("--tenue", "Male_Adult_14")
ENCOLURE = float(arg("--encolure", "0.005"))         # hauteur de l'encolure par rapport à la base du cou, m
CEINTURE = float(arg("--ceinture", "1.005"))        # hauteur du haut du pantalon, m

# os Rocketbox -> segment MetaHuman (début, fin) ; le segment Rocketbox va de l'os à l'os nommé
SEGMENTS = {"Pelvis": ("Spine", "pelvis", "spine_01"), "Spine": ("Spine1", "spine_01", "spine_03"), "Spine1": ("Spine2", "spine_03", "spine_05"),
            "Spine2": ("Neck", "spine_05", "neck_01"), "Neck": ("Head", "neck_01", "head")}
for c, s in (("L", "l"), ("R", "r")):
    SEGMENTS.update({f"{c} Clavicle": (f"{c} UpperArm", f"clavicle_{s}", f"upperarm_{s}"), f"{c} UpperArm": (f"{c} Forearm", f"upperarm_{s}", f"lowerarm_{s}"),
                     f"{c} Forearm": (f"{c} Hand", f"lowerarm_{s}", f"hand_{s}"), f"{c} Thigh": (f"{c} Calf", f"thigh_{s}", f"calf_{s}"),
                     f"{c} Calf": (f"{c} Foot", f"calf_{s}", f"foot_{s}"), f"{c} Foot": (f"{c} Toe0", f"foot_{s}", f"ball_{s}")})


def importe(chemin):
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(chemin))
    return [o for o in bpy.data.objects if o not in avant]


def region_os(nom):
    """Région d'un os, pour que les habits ne prennent pas les poids du membre voisin."""
    n = nom.lower().replace("bip01 ", "")
    cote = "l" if n.startswith("l ") or n.endswith("_l") else "r" if n.startswith("r ") or n.endswith("_r") else ""
    if any(k in n for k in ("thigh", "calf", "foot", "toe", "ball", "ankle", "knee")):
        return "jambe_" + cote
    if any(k in n for k in ("upperarm", "forearm", "lowerarm", "hand", "finger", "thumb", "index", "middle", "ring", "pinky", "wrist", "elbow")):
        return "bras_" + cote
    return "tronc"


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs = importe(CORPS)
    arm = next(o for o in objs if o.type == "ARMATURE")
    peau = next(o for o in objs if o.type == "MESH" and o.name.endswith("LOD0")) if any(o.name.endswith("LOD0") for o in objs) else next(o for o in objs if o.type == "MESH")
    for o in [o for o in objs if o.type == "MESH" and o is not peau]:
        bpy.data.objects.remove(o)
    J = {b.name: arm.matrix_world @ b.head_local for b in arm.data.bones}

    robj = importe(ROOT / "assets" / "people" / TENUE / f"{TENUE}.fbx")
    rarm = next(o for o in robj if o.type == "ARMATURE")
    hab = next(o for o in robj if o.type == "MESH")
    # soudure des coutures puis maille plus fine et plis arrondis (le personnage Rocketbox est très léger)
    bm = bmesh.new()
    bm.from_mesh(hab.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bm.to_mesh(hab.data)
    bm.free()
    for m in list(hab.modifiers):
        hab.modifiers.remove(m)
    bpy.context.view_layer.objects.active = hab
    sub = hab.modifiers.new("fin", "SUBSURF")
    sub.levels = 2
    bpy.ops.object.modifier_apply(modifier=sub.name)
    R = {b.name.replace("Bip01 ", "").replace("Bip01", "Root"): rarm.matrix_world @ b.head_local for b in rarm.data.bones}
    nom_os = {g.index: g.name.replace("Bip01 ", "") for g in hab.vertex_groups}

    # -------- transformation par os : rotation et longueur du segment
    T = {}
    for os_r, (fin_r, a, b) in SEGMENTS.items():
        if os_r not in R or fin_r not in R or a not in J or b not in J:
            continue
        dr, dm = R[fin_r] - R[os_r], J[b] - J[a]
        rot = dr.rotation_difference(dm).to_matrix()
        u = dr.normalized()
        k = dm.length / max(dr.length, 1e-4)
        etire = Matrix.Identity(3) + (k - 1.0) * Matrix([[u[i] * u[j] for j in range(3)] for i in range(3)])
        T[os_r] = (R[os_r].copy(), J[a].copy(), rot @ etire)

    def os_utile(n):
        """Os Rocketbox sans segment (doigts, orteils, visage) : celui dont il dépend."""
        if n in T:
            return n
        b = rarm.data.bones.get("Bip01 " + n)
        while b and b.parent:
            b = b.parent
            m = b.name.replace("Bip01 ", "")
            if m in T:
                return m
        return "Pelvis"

    MW = hab.matrix_world
    P, DOM = [], []
    for v in hab.data.vertices:
        p0 = MW @ v.co
        acc, tot, meilleur = Vector(), 0.0, (0.0, "Pelvis")
        for g in v.groups:
            n = os_utile(nom_os[g.group])
            pr, pm, m = T[n]
            acc += (pm + m @ (p0 - pr)) * g.weight
            tot += g.weight
            if g.weight > meilleur[0]:
                meilleur = (g.weight, nom_os[g.group])
        P.append(acc / tot if tot > 1e-6 else p0)
        DOM.append(meilleur[1])

    # -------- faces gardées : ni tête, ni mains, ni peau du cou et des poignets (reconnue à sa couleur)
    img = bpy.data.images.load(str(ROOT / "assets" / "people" / TENUE / next(f.name for f in (ROOT / "assets" / "people" / TENUE).glob("*_body_color.tga"))))
    W, H = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)
    uv = hab.data.uv_layers.active.data

    def couleur(poly):
        c = np.mean([uv[i].uv[:] for i in poly.loop_indices], axis=0)
        return px[int((c[1] % 1) * (H - 1)), int((c[0] % 1) * (W - 1)), :3]

    def chair(c):
        r, g, b = c
        return r > 0.45 and r > g * 1.18 and g > b * 1.03 and r - b > 0.13

    tete = {i for i, m in enumerate(hab.data.materials) if "head" in m.name}
    gardees = []
    for f in hab.data.polygons:
        doms = [DOM[i] for i in f.vertices]
        if f.material_index in tete or any(d.startswith(("Head", "L Finger", "R Finger", "MJaw")) or d.endswith("Hand") for d in doms):
            continue
        if any(d in ("Neck", "L Forearm", "R Forearm") for d in doms) and chair(couleur(f)):
            continue
        gardees.append(f)

    # -------- corps MetaHuman : arbres de proximité par région
    mw = peau.matrix_world
    V = [mw @ v.co for v in peau.data.vertices]
    peau.data.calc_loop_triangles()
    tris = [tuple(t.vertices) for t in peau.data.loop_triangles]
    g_nom = {g.index: g.name for g in peau.vertex_groups}
    poids = [{g_nom[g.group]: g.weight for g in v.groups if g.weight > 0} for v in peau.data.vertices]
    reg_v = [region_os(max(p, key=p.get)) if p else "tronc" for p in poids]
    voisins = {"tronc": ("tronc",), "jambe_l": ("jambe_l",), "jambe_r": ("jambe_r",), "bras_l": ("bras_l",), "bras_r": ("bras_r",)}

    def arbre(regs):
        t = [tri for tri in tris if any(reg_v[i] in regs for i in tri)]
        return BVHTree.FromPolygons(V, t, epsilon=1e-6), t

    A = {k: arbre(v) for k, v in voisins.items()}
    A["haut"] = arbre(("tronc", "bras_l", "bras_r"))
    A["bassin"] = arbre(("tronc", "jambe_l", "jambe_r"))
    A["tout"] = (BVHTree.FromPolygons(V, tris), tris)

    def cle(n):
        r = region_os(n)
        m = n.replace("Bip01 ", "")
        if m in ("L Clavicle", "R Clavicle", "Spine2", "Spine1", "L UpperArm", "R UpperArm"):
            return "haut" if "UpperArm" not in m else ("bras_l" if m[0] == "L" else "bras_r")
        if m in ("Pelvis", "L Thigh", "R Thigh"):
            return "bassin" if m == "Pelvis" else r
        return r

    utiles = sorted({i for f in gardees for i in f.vertices})
    KEYS = {i: cle(DOM[i]) for i in utiles}
    aisance = {i: (0.012 if KEYS[i] in ("tronc", "haut") else 0.006 if DOM[i].endswith("Foot") or "Toe" in DOM[i] else 0.009) for i in utiles}

    # -------- écarter de la peau (champ de déplacement lissé)
    voisinage = {i: set() for i in utiles}
    for f in gardees:
        vs = list(f.vertices)
        for a, b in zip(vs, vs[1:] + vs[:1]):
            voisinage[a].add(b)
            voisinage[b].add(a)
    kd = KDTree(len(utiles))
    for k, i in enumerate(utiles):
        kd.insert(P[i], k)
    kd.balance()
    for passe in range(5):
        D = {}
        for i in utiles:
            p = P[i]
            loc, nor, idx, dist = A[KEYS[i]][0].find_nearest(p)
            if loc is None:
                D[i] = Vector()
                continue
            d = (p - loc).dot(nor)
            D[i] = nor * (aisance[i] - d) if d < aisance[i] and (p - loc).length < 0.12 else Vector()
        for _ in range(2 if passe < 4 else 0):
            D = {i: (D[i] + sum((D[j] for j in voisinage[i]), Vector()) / max(1, len(voisinage[i]))) * 0.5 if voisinage[i] else D[i] for i in utiles}
        for i in utiles:
            P[i] = P[i] + D[i]

    # entrejambe : le champ d'écartement y fait une bosse (les deux cuisses se font face) ; maille lissée
    centre = J["thigh_l"].z
    fourche = [i for i in utiles if abs(P[i].x) < 0.07 and centre - 0.17 < P[i].z < centre - 0.01 and voisinage[i]]
    for _ in range(25):
        nouv = {i: P[i].lerp(sum((P[j] for j in voisinage[i]), Vector()) / len(voisinage[i]), 0.6) for i in fourche}
        for i, q in nouv.items():
            P[i] = q

    # col : bâillant et dentelé (faces du cou retirées), il faisait une capuche dès que la tête se penche ; couché sur le cou, plus bas, bord lissé
    bas_cou = J["neck_01"].z
    col = [i for i in utiles if P[i].z > bas_cou - 0.06 and abs(P[i].x) < 0.13 and voisinage[i]]
    for i in col:
        loc, nor, _, _ = A["tronc"][0].find_nearest(P[i])
        if loc is not None:
            force = 0.45 * min(1.0, max(0.0, (P[i].z - (bas_cou - 0.06)) / 0.05))
            P[i] = P[i].lerp(loc + nor * 0.006, force)
    bord = {}
    for f in gardees:
        vs = list(f.vertices)
        for a, b in zip(vs, vs[1:] + vs[:1]):
            bord[frozenset((a, b))] = bord.get(frozenset((a, b)), 0) + 1
    lisiere = {i for e, n in bord.items() if n == 1 for i in e}
    for _ in range(3):                                                                            # le bord reste en place (sinon il se rétracte)
        nouv = {i: P[i].lerp(sum((P[j] for j in voisinage[i]), Vector()) / len(voisinage[i]), 0.4) for i in col if i not in lisiere}
        for i, q in nouv.items():
            P[i] = q
    for i in col:                                                                                 # jamais sous la peau
        loc, nor, _, _ = A["tronc"][0].find_nearest(P[i])
        if loc is not None and (P[i] - loc).dot(nor) < 0.005:
            P[i] = P[i] + nor * (0.005 - (P[i] - loc).dot(nor))

    # -------- poids pris au corps
    W_hab = {}
    for i in utiles:
        arbre_i, t = A[KEYS[i]]
        loc, nor, idx, dist = arbre_i.find_nearest(P[i])
        tri = t[idx]
        d = [max((V[j] - loc).length, 1e-5) for j in tri]
        w = [1 / x for x in d]
        s = sum(w)
        acc = {}
        for j, wj in zip(tri, w):
            for n, v in poids[j].items():
                acc[n] = acc.get(n, 0.0) + v * wj / s
        W_hab[i] = acc
    for _ in range(2):
        W_hab = {i: ({n: 0.5 * W_hab[i].get(n, 0) + 0.5 * sum(W_hab[j].get(n, 0) for j in voisinage[i]) / len(voisinage[i])
                      for n in set(W_hab[i]).union(*[W_hab[j] for j in voisinage[i]])} if voisinage[i] else W_hab[i]) for i in utiles}

    # -------- nouvelle maille des habits (repère local du corps)
    inv = mw.inverted()
    idx = {i: k for k, i in enumerate(utiles)}
    me = bpy.data.meshes.new("habits")
    me.from_pydata([inv @ P[i] for i in utiles], [], [[idx[i] for i in f.vertices] for f in gardees])
    cou = me.uv_layers.new(name=peau.data.uv_layers.active.name)
    k = 0
    for f in gardees:
        for li in f.loop_indices:
            cou.data[k].uv = uv[li].uv
            k += 1
    for poly in me.polygons:
        poly.use_smooth = True
    ob = bpy.data.objects.new("habits", me)
    bpy.context.scene.collection.objects.link(ob)
    mat = bpy.data.materials.new("habits")
    me.materials.append(mat)
    groupes = {}
    for i in utiles:
        tot = sum(sorted(W_hab[i].values(), reverse=True)[:8]) or 1.0
        for n, v in sorted(W_hab[i].items(), key=lambda x: -x[1])[:8]:
            if n not in groupes:
                groupes[n] = ob.vertex_groups.new(name=n)
            groupes[n].add([idx[i]], v / tot, "REPLACE")
    ob.parent = peau.parent
    ob.matrix_world = mw.copy()

    # encolure ronde : le col d'origine, replié et dentelé par les faces du cou retirées, est ôté au-dessus de la poitrine et remplacé par une
    # coque tirée de la peau (6 mm d'écart, mêmes poids : rien ne bâille ni ne traverse), coupée net, un peu plus haut dans la nuque
    cou = J["neck_01"].z
    R = mw.to_3x3()

    def coupe(bm, z, pente, zone):
        co = inv @ Vector((0.0, 0.0, z))
        nor = (R.transposed() @ Vector((0.0, -pente, 1.0))).normalized()
        fs = [f for f in bm.faces if zone(mw @ f.calc_center_median())]
        geo = fs + list({e for f in fs for e in f.edges}) + list({v for f in fs for v in f.verts})
        bmesh.ops.bisect_plane(bm, geom=geo, plane_co=co, plane_no=nor, clear_outer=True)

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    coupe(bm, cou - 0.115, 0.0, lambda q: abs(q.x) < 0.205 and q.z > cou - 0.16)
    for v in bm.verts:                                                                            # haut coupé : rentré sous la coque
        q = mw @ v.co
        if abs(q.x) < 0.205 and q.z > cou - 0.17:
            loc, n_, _, _ = A["tronc"][0].find_nearest(q)
            if loc is not None and (q - loc).length < 0.06:
                v.co = inv @ q.lerp(loc + n_ * 0.0095, min(1.0, (q.z - (cou - 0.17)) / 0.035))
    bm.verts.index_update()
    dessous = BVHTree.FromPolygons([mw @ v.co for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces])
    d_hab, uvl = bm.verts.layers.deform.verify(), bm.loops.layers.uv.active
    # tissu : la texture de la poitrine, prolongée à plat
    ref = min((f for f in bm.faces), key=lambda f: ((mw @ f.calc_center_median()) - Vector((0.095, -0.2, cou - 0.23))).length)
    uv0 = sum((l[uvl].uv for l in ref.loops), Vector((0.0, 0.0))) / len(ref.loops)
    dens = sum((ref.loops[k][uvl].uv - ref.loops[k - 1][uvl].uv).length for k in range(len(ref.loops))) / max(1e-6, sum(e.calc_length() * R.to_scale()[0] for e in ref.edges))
    g_ob = {g.name: g.index for g in ob.vertex_groups}
    objs_t = importe(Path(CORPS).with_name(Path(CORPS).name.replace("Body", "Head")))
    bpy.context.view_layer.update()
    mailles_t = [o for o in objs_t if o.type == "MESH"]
    tete_o = next((o for o in mailles_t if o.name.endswith("LOD0")), mailles_t[0])
    coque = []
    # peau du corps et peau de la tête sont complémentaires (bords identiques) : réunies et soudées en une seule surface avant de les gonfler
    src_bm = bmesh.new()
    d_src = src_bm.verts.layers.deform.verify()
    noms = []
    for src in (peau, tete_o):
        ms = src.matrix_world
        nom_g = {g.index: g.name for g in src.vertex_groups}
        faits = {}
        for f in src.data.polygons:
            q = ms @ f.center
            if (src is tete_o and not src.data.materials[f.material_index].name.startswith("head")) or not (abs(q.x) < 0.232 and cou - 0.17 < q.z < cou + 0.08):
                continue
            for i in f.vertices:
                if i not in faits:
                    w = faits[i] = src_bm.verts.new(ms @ src.data.vertices[i].co)
                    for ge in src.data.vertices[i].groups:
                        n = nom_g.get(ge.group)
                        if n not in noms:
                            noms.append(n)
                        w[d_src][noms.index(n)] = ge.weight
            src_bm.faces.new([faits[i] for i in f.vertices])
    bmesh.ops.remove_doubles(src_bm, verts=list(src_bm.verts), dist=0.0005)
    if True:
        co = Vector((0.0, 0.0, cou + ENCOLURE))
        nor = Vector((0.0, -0.27, 1.0)).normalized()
        bmesh.ops.bisect_plane(src_bm, geom=list(src_bm.verts) + list(src_bm.edges) + list(src_bm.faces), plane_co=co, plane_no=nor, clear_outer=True)
        src_bm.normal_update()
        ms, Rs = Matrix(), Matrix().to_3x3()                                                      # déjà dans le repère du monde
        besoin = {}
        for v in src_bm.verts:
            q0, n_ = ms @ v.co, (Rs @ v.normal).normalized()
            e = 0.006 + 0.0048 * min(1.0, max(0.0, (cou - 0.05 - q0.z) / 0.06))
            e -= 0.0022 * min(1.0, max(0.0, (q0.z - (cou - 0.03)) / 0.025))                      # au ras du cou
            if q0.z < cou - 0.07:                                                                 # en bas, la coque passe par-dessus la chemise coupée
                hit = dessous.ray_cast(q0, n_, 0.028)[0]
                if hit is not None:
                    e = max(e, (hit - q0).length + 0.002)
            besoin[v] = e
        ecarts = dict(besoin)
        for _ in range(12):                                                                       # sans marche ni bosse
            ecarts = {v: max(besoin[v] * 0.8, 0.5 * ecarts[v] + 0.5 * sum(ecarts[e.other_vert(v)] for e in v.link_edges) / max(1, len(v.link_edges)))
                      for v in ecarts}
        for v in src_bm.verts:                                                                    # pourtour (bas et côtés) : glissé sous la chemise, sans arête
            q0, n_ = ms @ v.co, (Rs @ v.normal).normalized()
            bord = max((cou - 0.14 - q0.z) / 0.022, (abs(q0.x) - 0.207) / 0.018)
            if bord > 0:
                hit = dessous.ray_cast(q0, n_, 0.035)[0]
                if hit is not None:
                    h = (hit - q0).length
                    ecarts[v] = max(0.0015, ecarts[v] + (h - 0.005 - ecarts[v]) * min(1.0, bord))
        haut = lambda q: abs((q - Vector((0.0, 0.0, cou + ENCOLURE))).dot(Vector((0.0, -0.27, 1.0)).normalized())) < 0.0015
        nouveaux = {}
        for v in src_bm.verts:
            if not v.link_faces:
                continue
            q0, n_, ecart = ms @ v.co, (Rs @ v.normal).normalized(), ecarts[v]
            w = bm.verts.new(inv @ (q0 + n_ * ecart))
            poids_v = {noms[gi]: val for gi, val in v[d_src].items() if val > 0 and noms[gi] in arm.data.bones}       # sans les os du visage
            somme = sum(poids_v.values())
            if somme < 0.05:
                poids_v, somme = {"neck_01": 1.0}, 1.0
            for nom, val in poids_v.items():
                if nom not in g_ob:
                    g_ob[nom] = ob.vertex_groups.new(name=nom).index
                w[d_hab][g_ob[nom]] = val / somme
            nouveaux[v] = w
        for f in src_bm.faces:
            g = bm.faces.new([nouveaux[v] for v in f.verts])
            g.smooth = True
            coque.append(g)
        dessus = {}                                                                               # bord de l'encolure replié jusqu'à la peau : on ne voit pas dedans
        for e_ in src_bm.edges:
            if not e_.is_boundary or not all(haut(ms @ v.co) for v in e_.verts):
                continue
            l0 = e_.link_loops[0]
            a, b = l0.vert, l0.link_loop_next.vert
            for v in (a, b):
                if v not in dessus:
                    w = bm.verts.new(inv @ (ms @ v.co + (Rs @ v.normal).normalized() * 0.0006))
                    for k_, val in nouveaux[v][d_hab].items():
                        w[d_hab][k_] = val
                    dessus[v] = w
            g = bm.faces.new((nouveaux[b], nouveaux[a], dessus[a], dessus[b]))
            g.smooth = True
            coque.append(g)
        src_bm.free()
    pli = lambda t, p: abs((t / p) % 2.0 - 1.0) * p - p / 2                                       # va-et-vient sur un coin de tissu uni (ni boutons ni patte)
    for g in coque:
        for l in g.loops:
            q = mw @ l.vert.co
            l[uvl].uv = uv0 + Vector((pli(q.x + q.y * 0.5, 0.045), pli(q.z + q.y * 0.3, 0.07))) * dens
    for o in objs_t:
        bpy.data.objects.remove(o)
    bmesh.ops.remove_doubles(bm, verts=list({v for f in coque for v in f.verts}), dist=0.0015)
    couture = [v for v in {v for f in coque if f.is_valid for v in f.verts if v.is_valid} if v.is_boundary and (mw @ v.co).z < cou - 0.035]
    bmesh.ops.remove_doubles(bm, verts=couture, dist=0.014)                                       # jonction corps / tête fermée
    print("REMY cou", round(cou, 3), "coque", len(coque), "faces")
    bm.to_mesh(ob.data)
    bm.free()

    # -------- retirer la peau couverte
    hb = BVHTree.FromPolygons([mw @ v.co for v in ob.data.vertices], [tuple(f.vertices) for f in ob.data.polygons])      # après la coupe de l'encolure
    nm = mw.to_3x3().normalized()
    normales = [nm @ Vector(n.vector) for n in peau.data.vertex_normals]
    couvert = []
    for i, v in enumerate(V):
        if v.z < CEINTURE - 0.02 and not reg_v[i].startswith("bras"):          # tout est sous le pantalon ou dans les chaussures
            couvert.append(True)
            continue
        if v.z > J["neck_01"].z - 0.09 and abs(v.x) < 0.16:                                       # sous l'encolure la peau reste (sinon trou quand le col bouge)
            couvert.append(False)
            continue
        hit = hb.ray_cast(v - normales[i] * 0.004, normales[i], 0.09)[0]
        couvert.append(hit is not None)
    bm = bmesh.new()
    bm.from_mesh(peau.data)
    bm.verts.ensure_lookup_table()
    main_ = [bool(poids[i]) and region_os(max(poids[i], key=poids[i].get)).startswith("bras") and
             max(poids[i], key=poids[i].get).startswith(("hand", "thumb", "index", "middle", "ring", "pinky", "wrist")) for i in range(len(V))]
    a_oter = [f for f in bm.faces if all(couvert[v.index] and not main_[v.index] for v in f.verts)]
    bmesh.ops.delete(bm, geom=a_oter, context="FACES")
    bm.to_mesh(peau.data)
    bm.free()
    print("REMY habits", len(utiles), "sommets ; peau retirée", len(a_oter), "faces, reste", len(peau.data.polygons))

    # -------- textures : chemise teintée lin crème (tons gris peu saturés du haut), pantalon et chaussures gardés
    SORTIE.mkdir(parents=True, exist_ok=True)
    masque = np.zeros((H, W), bool)
    for f in gardees:
        if sum(P[i].z for i in f.vertices) / len(f.vertices) < CEINTURE - 0.09:   # bien sous la ceinture : teinte gardée (le bas de la chemise descend jusqu'à la ceinture)
            continue
        t = np.array([uv[i].uv[:] for i in f.loop_indices]) % 1.0 * (W - 1, H - 1)
        for a in range(1, len(t) - 1):
            tri = t[[0, a, a + 1]]
            x0, y0 = np.floor(tri.min(0)).astype(int) - 1
            x1, y1 = np.ceil(tri.max(0)).astype(int) + 1
            x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W - 1), min(y1, H - 1)
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
            d = (tri[1, 1] - tri[2, 1]) * (tri[0, 0] - tri[2, 0]) + (tri[2, 0] - tri[1, 0]) * (tri[0, 1] - tri[2, 1])
            if abs(d) < 1e-6:
                continue
            l1 = ((tri[1, 1] - tri[2, 1]) * (gx - tri[2, 0]) + (tri[2, 0] - tri[1, 0]) * (gy - tri[2, 1])) / d
            l2 = ((tri[2, 1] - tri[0, 1]) * (gx - tri[2, 0]) + (tri[0, 0] - tri[2, 0]) * (gy - tri[2, 1])) / d
            dedans = (l1 >= -0.05) & (l2 >= -0.05) & (1 - l1 - l2 >= -0.05)
            masque[gy[dedans], gx[dedans]] = True
    out = px.copy()
    rgb = out[..., :3]
    mx, mn = rgb.max(-1), rgb.min(-1)
    tissu = masque & ((mx - mn) < 0.10)
    lum = rgb[tissu].mean(-1, keepdims=True)
    rgb[tissu] = np.clip(lum / max(float(lum.mean()), 1e-3) * np.array([0.74, 0.69, 0.57], np.float32), 0, 1)
    res = bpy.data.images.new("habits_couleur", W, H, alpha=True)
    res.pixels = out.ravel()
    res.filepath_raw, res.file_format = str(SORTIE / "habits_couleur.png"), "PNG"
    res.save()
    nimg = bpy.data.images.load(str(next((ROOT / "assets" / "people" / TENUE).glob("*_body_normal.tga"))))
    nimg.pixels[0]                                                                  # image chargée à la demande
    nimg.filepath_raw, nimg.file_format = str(SORTIE / "habits_normale.png"), "PNG"
    nimg.save()

    # -------- vues de contrôle
    for o in robj:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o)
    vues(ob, peau, res)

    # -------- export : peau restante + habits, un seul maillage, même squelette
    bpy.ops.object.select_all(action="DESELECT")
    peau.data.materials[0].name = "peau"
    ob.select_set(True)
    peau.select_set(True)
    bpy.context.view_layer.objects.active = peau
    bpy.ops.object.join()
    if not any(m.type == "ARMATURE" for m in peau.modifiers):
        peau.modifiers.new("Armature", "ARMATURE").object = arm
    # pour Unreal : l'objet d'armature est l'os « root » (échelle 1) ; données en centimètres, unité de scène 0,01
    monde_a, monde_m = arm.matrix_world.copy(), peau.matrix_world.copy()
    peau.parent = None
    arm.parent = None
    arm.matrix_world, peau.matrix_world = monde_a, monde_m
    bpy.context.scene.unit_settings.scale_length = 0.01
    for o in (arm, peau):
        o.matrix_world = Matrix.Scale(100, 4) @ o.matrix_world
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    peau.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    peau.parent = arm
    arm.name = arm.data.name = "root"
    bpy.ops.export_scene.fbx(filepath=str(SORTIE / "SK_Remy_Body.fbx"), use_selection=True, add_leaf_bones=False, bake_anim=False,
                             object_types={"ARMATURE", "MESH"}, mesh_smooth_type="FACE", apply_scale_options="FBX_SCALE_NONE")
    print("REMY écrit", SORTIE / "SK_Remy_Body.fbx")


def vues(habits, peau, image):
    sc = bpy.context.scene

    def mat(o, nom, tex=None, coul=None):
        m = bpy.data.materials.new(nom)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        if tex:
            t = m.node_tree.nodes.new("ShaderNodeTexImage")
            t.image = tex
            m.node_tree.links.new(t.outputs[0], b.inputs["Base Color"])
        else:
            b.inputs["Base Color"].default_value = coul
        b.inputs["Roughness"].default_value = 0.8
        o.data.materials[0] = m

    origine, origine_h = peau.data.materials[0], habits.data.materials[0]
    mat(habits, "v_hab", tex=image)
    mat(peau, "v_peau", coul=(0.45, 0.24, 0.16, 1))
    cam = bpy.data.cameras.new("c")
    cam.type, cam.ortho_scale = "ORTHO", 1.75
    co = bpy.data.objects.new("c", cam)
    sc.collection.objects.link(co)
    sc.camera = co
    L = bpy.data.lights.new("s", "SUN")
    L.energy = 3
    lo = bpy.data.objects.new("s", L)
    sc.collection.objects.link(lo)
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.4, 0.42, 0.46, 1)
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 700, 1200
    for nom, a in (("face", 0), ("profil", 90), ("dos", 180), ("trois_quarts", 40)):
        r = math.radians(a)
        co.location = (3 * math.sin(r), -3 * math.cos(r), 0.82)
        co.rotation_euler = (math.pi / 2, 0, r)
        lo.rotation_euler = (math.radians(55), 0, r + math.radians(30))
        sc.render.filepath = str(SORTIE / f"habits_{nom}.png")
        bpy.ops.render.render(write_still=True)
    peau.data.materials[0], habits.data.materials[0] = origine, origine_h


main()
