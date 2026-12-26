"""Étage Blender du kit venu de 3D Builds : export « built » -> pièces (atelier) -> FBX + manifestes par module, maison d'exemple et images.

    blender -b --factory-startup --python-exit-code 1 -P tools/kit3d/blender_kit.py -- built.json dossier_de_sortie [--sans-assets]
"""
import base64
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import atelier as A  # noqa: E402

# solide 3D Builds (un fichier .part) -> matière du projet
MATIERE = {"mur_plein_bardage": "bois_blanchi", "mur_fenetre_bardage": "bois_blanchi", "mur_porte_bardage": "bois_blanchi", "pignon_bardage": "bois_blanchi",
           "mur_plein_dedans": "cypres", "mur_fenetre_dedans": "cypres", "mur_porte_dedans": "cypres", "pignon_dedans": "sombre",
           "mur_fenetre_cadre": "peint_blanc", "mur_porte_cadre": "peint_blanc", "pignon_cadre": "peint_vert", "cornier": "peint_blanc",
           "fenetre_bois": "peint_blanc", "fenetre_vitre": "verre", "fenetre_vitre_cassee": "verre", "porte_battant": "peint_vert", "porte_fer": "fer",
           "volet_g_bois": "peint_vert", "volet_g_fer": "fer", "volet_d_bois": "peint_vert", "volet_d_fer": "fer",
           "plancher": "cypres", "plancher_galerie": "cypres", "poteau": "peint_blanc", "garde_corps": "peint_blanc", "poutre": "peint_blanc", "escalier": "cypres",
           "faitage": "cypres_sombre", "rampant": "peint_blanc", "pilier_brique": "brique", "pilier_mortier": "mortier", "cheminee_brique": "brique", "cheminee_mortier": "mortier",
           "tonneau_douves": "chene", "tonneau_fonds": "chene", "tonneau_cercles": "fer_rouille", "caisse_planches": "pin", "caisse_clous": "fer_rouille", "cloture_bois": "cypres",
           "puits_brique": "brique", "puits_mortier": "mortier", "puits_margelle": "pierre", "puits_bois": "cypres", "puits_fer": "fer", "puits_corde": "corde",
           "puits_seau_bois": "chene", "puits_seau_fer": "fer_rouille", "puits_toit_bois": "cypres", "puits_toit_bardeau": "bardeau"}
for _p in ("avant", "arriere", "galerie"):
    for _s in ("", "_rive"):
        MATIERE[f"toit_{_p}{_s}_bois"], MATIERE[f"toit_{_p}{_s}_bardeau"] = "cypres", "bardeau"

# module exporté -> solides qui le composent
MODULES = {**{n: [n + s for s in ("_bardage", "_dedans", "_cadre") if n + s in MATIERE] for n in ("mur_plein", "mur_fenetre", "mur_porte", "pignon")},
           **{n: [n] for n in ("cornier", "plancher", "plancher_galerie", "poteau", "garde_corps", "poutre", "escalier", "faitage", "rampant")},
           "fenetre": ["fenetre_bois", "fenetre_vitre"], "fenetre_cassee": ["fenetre_bois", "fenetre_vitre_cassee"], "porte": ["porte_battant", "porte_fer"],
           "volet_g": ["volet_g_bois", "volet_g_fer"], "volet_d": ["volet_d_bois", "volet_d_fer"],
           **{f"toit_{p}{s}": [f"toit_{p}{s}_bois", f"toit_{p}{s}_bardeau"] for p in ("avant", "arriere", "galerie") for s in ("", "_rive")},
           "pilier": ["pilier_brique", "pilier_mortier"], "cheminee": ["cheminee_brique", "cheminee_mortier"],
           "tonneau": ["tonneau_douves", "tonneau_fonds", "tonneau_cercles"], "caisse": ["caisse_planches", "caisse_clous"], "cloture": ["cloture_bois"],
           "puits": [n for n in MATIERE if n.startswith("puits_")]}
CASSABLES = {"tonneau", "caisse", "cloture", "fenetre_cassee"}


def composantes(forme):
    """Les solides disjoints d'un maillage exporté : [(V, F)], en mètres, faces coplanaires refondues."""
    P = np.frombuffer(base64.b64decode(forme["positions"]), np.float32).reshape(-1, 3).astype(float) / 1000
    I = np.frombuffer(base64.b64decode(forme["indices"]), np.uint32).reshape(-1, 3)
    cles, inverse = np.unique(np.round(P, 5), axis=0, return_inverse=True)
    I = inverse.reshape(-1)[I]
    I = I[(I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])]
    pere = list(range(len(cles)))

    def racine(i):
        while pere[i] != i:
            pere[i] = pere[pere[i]]
            i = pere[i]
        return i
    for a, b, c in I:
        r = racine(a)
        pere[racine(b)] = r
        pere[racine(c)] = r
    groupes = {}
    for t in I:
        groupes.setdefault(racine(t[0]), []).append(t)
    res = []
    for tris in groupes.values():
        bm = bmesh.new()
        ids = {}
        for t in tris:
            vs = []
            for i in t:
                if i not in ids:
                    ids[i] = bm.verts.new(cles[i])
                vs.append(ids[i])
            try:
                bm.faces.new(vs)
            except ValueError:
                pass
        bm.normal_update()
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.4), verts=bm.verts[:], edges=bm.edges[:])
        bm.verts.index_update()
        res.append(([v.co.copy() for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces]))
        bm.free()
    return res


def fil_de(V):
    """Sens du fil : le grand axe des sommets."""
    a = np.array([tuple(v) for v in V])
    val, vec = np.linalg.eigh(np.cov((a - a.mean(0)).T))
    return vec[:, -1]


def ajoute(m, solide, comps, M=None):
    mat = MATIERE[solide]
    for V, F in comps:
        fil = (0, 1, 0) if solide.endswith("bardeau") else fil_de(V)
        if M:
            V = [M @ v for v in V]
            F = [f[::-1] for f in F] if M.to_3x3().determinant() < 0 else F
            fil = M.to_3x3() @ Vector(fil)
        var = 0.0 if mat in ("verre", "sombre", "mortier") else (0.3 if mat in ("brique", "bardeau") else 0.14)
        m.piece(V, F, mat, fil=fil, var=var, intact=solide != "fenetre_vitre_cassee", casse=mat != "verre" or solide == "fenetre_vitre_cassee")


def T(x=0, y=0, z=0, rz=0, rx=0, sx=1, sy=1, sz=1):
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(rz), 4, "Z") @ Matrix.Rotation(math.radians(rx), 4, "X") @ Matrix.Diagonal((sx, sy, sz, 1))


def collisions(m, nom):
    lo, hi = (np.round(b, 3) for b in m.bornes())
    baie = {"mur_fenetre": (0.5, 0.8, 2.3), "mur_porte": (0.55, 0.0, 2.35)}.get(nom)
    if baie:                                       # quatre boîtes autour de la baie
        w, z0, z1 = baie
        for x0, x1, a, b in ((lo[0], -w, lo[2], hi[2]), (w, hi[0], lo[2], hi[2]), (-w, w, z1, hi[2]), (-w, w, lo[2], z0)):
            if x1 - x0 > 0.01 and b - a > 0.01:
                m.collision(x0, x1, -0.05, 0.1, a, b)
    elif nom == "puits":
        for k in range(10):
            a0, a1 = 2 * math.pi * k / 10, 2 * math.pi * (k + 1) / 10
            m.collision_points([(r * math.cos(a), r * math.sin(a), z) for a in (a0, a1) for r in (0.45, 0.66) for z in (0, 0.85)])
        for x in (-0.66, 0.66):
            m.collision(x - 0.06, x + 0.06, -0.06, 0.06, 0, 2.25)
    else:
        m.collision(lo[0], hi[0], lo[1], hi[1], lo[2], max(hi[2], lo[2] + 0.02))


def modules(built, dossier):
    d = json.loads(Path(built).read_text(encoding="utf-8"))
    solides = {b["file"].removesuffix(".part"): composantes(d["shapes"][b["shape"]]) for b in d["bodies"]}
    absents = set(MATIERE) - set(solides)
    if absents:
        raise SystemExit(f"Solides absents de l'export : {sorted(absents)}")
    objets, manifestes, defauts = {}, {}, []
    for nom, liste in MODULES.items():
        m = A.Modele(nom, graine=sum(map(ord, nom)), pivot="module")
        for s in liste:
            if nom == "puits" and s.startswith("puits_toit"):          # pans modelés à plat : posés à 35 degrés
                ajoute(m, s, solides[s], T(0, -0.525, 2.23, rx=35))
                ajoute(m, s, solides[s], T(0, 0.525, 2.23, rz=180, rx=35))
            else:
                ajoute(m, s, solides[s])
        collisions(m, nom)
        ob, man, dfx = A.exporte(m, dossier, nom in CASSABLES, "kit_maison_creole", garde=True, extra=dict(solides=liste))
        objets[nom], manifestes[nom] = ob, man
        defauts += [f"{nom} : {x}" for x in dfx]
    return objets, manifestes, defauts


def maison(objets):
    """Maison d'exemple assemblée par copies liées des modules."""
    poses = []

    def pose(nom, x=0.0, y=0.0, z=0.0, rz=0, rx=0, **k):
        o = bpy.data.objects.new(f"m_{nom}", objets[nom].data)
        bpy.context.scene.collection.objects.link(o)
        o.matrix_world = T(x, y, z, rz, rx, **k)
        poses.append((nom, o.matrix_world.copy()))
    F = 0.772
    for x in (-4.42, -2.7, -0.9, 0.9, 2.7, 4.42):
        for y in (-1.9, 0.12, 2.7, 5.28):
            pose("pilier", x, y)
    travees = [-3.6, -1.8, 0.0, 1.8, 3.6]
    for x in travees:
        for y in (0.9, 2.7, 4.5):
            pose("plancher", x, y, 0.622)
        pose("plancher_galerie", x, -1.05, 0.622)
    facades = [("fpfpf", 0, lambda u: (u, 0.0), travees), ("_fpf_", 180, lambda u: (-u, 5.4), travees),
               ("f_f", 90, lambda u: (4.5, 2.7 + u), [-1.8, 0, 1.8]), ("f_f", -90, lambda u: (-4.5, 2.7 - u), [-1.8, 0, 1.8])]
    n_porte = 0
    for genres, rz, place, us in facades:
        R = Matrix.Rotation(math.radians(rz), 3, "Z")
        for g, u in zip(genres, us):
            x, y = place(u)
            pose({"f": "mur_fenetre", "p": "mur_porte", "_": "mur_plein"}[g], x, y, F, rz)

            def local(dx, dy):
                v = R @ Vector((dx, dy, 0))
                return x + v.x, y + v.y
            if g == "f":
                pose("fenetre", *local(0, 0), F + 0.8, rz)
                for nom, sg in (("volet_g", -1), ("volet_d", 1)):             # rabattus contre le mur
                    pose(nom, *local(sg * 0.515, -0.095), F + 0.805, rz + 180, sx=0.84)
            elif g == "p":
                pose("porte", *local(-0.524, 0), F, rz + (68 if n_porte == 1 else 0))
                n_porte += 1
    for x, y, rz in ((-4.5, 0, 0), (4.5, 0, 90), (4.5, 5.4, 180), (-4.5, 5.4, -90)):
        pose("cornier", x, y, F, rz)
    for x, rz in ((4.5, 90), (-4.5, -90)):
        pose("pignon", x, 2.7, F + 2.9, rz)
    for x in (-4.43, -2.7, -0.9, 0.9, 2.7, 4.43):
        pose("poteau", x, -1.98, F)
    for x in travees:
        if x:
            pose("garde_corps", x, -1.98, F)
        pose("poutre", x, -1.98, F + 2.12)
        pose("toit_galerie", x, -2.3, F + 2.327, 0, 14)
        pose("toit_avant", x, 0.0, F + 2.92, 0, 40)
        pose("toit_arriere", x, 5.75, F + 2.627, 180, 40)
        pose("faitage", x, 2.7, F + 5.156)
    for sg in (-1, 1):
        pose("garde_corps", sg * 4.43, -0.99, F, 90, sx=1.1)
        pose("poutre", sg * 4.43, -0.99, F + 2.12, 90, sx=1.08)
        pose("toit_galerie_rive", sg * 4.625, -2.3, F + 2.327, 0, 14)
        pose("toit_avant_rive", sg * 4.625, 0.0, F + 2.92, 0, 40)
        pose("toit_arriere_rive", sg * 4.625, 5.75, F + 2.627, 180, 40)
        pose("rampant", sg * 4.76, 0.0, F + 2.92, 0, 40, sy=3.525)
        pose("rampant", sg * 4.76, 5.75, F + 2.627, 180, 40, sy=3.981)
        pose("rampant", sg * 4.76, -2.3, F + 2.327, 0, 14, sy=2.371)
    pose("cheminee", 4.53, 2.7, 0.0, 90)
    pose("escalier", 0.0, -3.6, 0.0)
    pose("tonneau", -3.9, -0.55, F)
    pose("caisse", -3.0, -0.5, F, 14)
    pose("tonneau", 6.3, 0.4, 0.0)
    pose("caisse", 6.4, -0.5, 0.0, -20)
    for i in range(4):
        pose("cloture", -5.4 + i * 1.8, -5.6, 0.0)
    pose("puits", -7.0, -2.2, 0.0, 20)
    return poses


def images(objets, manifestes, dossier):
    for o in objets.values():
        o.hide_render = True
    poses = maison(objets)
    A.sol(400)
    A.reglages(96, (1600, 1000))
    for nom, cible, depuis, focale in (("maison_trois_quarts", (0.2, 0.8, 2.3), (-11.5, -13.5, 4.6), 42), ("maison_face", (0, 0.5, 2.4), (0.6, -17.5, 2.2), 45),
                                       ("maison_galerie", (1.2, -0.6, 1.9), (-4.2, -5.4, 2.3), 32), ("maison_objets", (4.9, 0.0, 0.9), (9.2, -5.0, 2.0), 45)):
        A.camera(cible, depuis, focale)
        A.rend(dossier / f"{nom}.png")
    for o in list(bpy.context.scene.collection.objects):
        if o.name.startswith("m_"):
            bpy.data.objects.remove(o)
    # planche des pièces séparées : une vignette par module
    bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 320, 240
    bpy.context.scene.cycles.samples = 24
    for nom, o in objets.items():
        o.hide_render = False
        lo = Vector([min(v.co[i] for v in o.data.vertices) for i in range(3)])
        hi = Vector([max(v.co[i] for v in o.data.vertices) for i in range(3)])
        o.location = (0, 0, -lo.z + 0.002)
        lo.z, hi.z = 0.002, hi.z - lo.z + 0.002
        A.cadre_objet(lo, hi, azimut=-32, hauteur=28)
        A.rend(dossier / "vignettes" / f"{nom}.png")
        o.hide_render = True
        o.location = (0, 0, 0)
    (dossier / "maison_exemple.json").write_text(json.dumps([dict(module=n, matrice=[[round(v, 5) for v in ligne] for ligne in M]) for n, M in poses], indent=0), encoding="utf-8")


if __name__ == "__main__":
    args = [a for a in sys.argv[sys.argv.index("--") + 1:] if a != "--sans-assets"]
    built, dossier = args[0], Path(args[1])
    A.scene_vide()
    objets, manifestes, defauts = modules(built, dossier)
    for d in defauts:
        print("KIT DEFAUT", d)
    images(objets, manifestes, dossier)
    tri = sum(m["triangles"] for m in manifestes.values())
    (dossier / "kit.json").write_text(json.dumps(dict(modules=sorted(manifestes), cassables=sorted(CASSABLES), triangles=tri, defauts=defauts), ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"KIT FINI {len(manifestes)} modules, {tri} triangles, {len(defauts)} défaut(s)")
