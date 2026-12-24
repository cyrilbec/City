"""Exporte le grand bayou vers Unreal (chantier M21) : à lancer dans Blender, d'après la maquette assemblée et le plan.

    blender -b --factory-startup -P tools/bayou_export.py -- --maquette <bayou.blend> [--lots arbres,plantes,betes,village,lieux,terrain] [--seul nom]

Écrit out/bayou/ue/fbx/<module>.fbx, matieres.json (ce que lit unreal/scripts/bayou.py) et ajouts_<lot>.json (lampes, copies en plus).
Couleur de sommet « Col » : racine carrée de la couleur linéaire (8 bits dans Unreal : garde les tons sombres), relevée au carré dans le matériau.
"""
import json
import math
import random
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

RACINE = Path(__file__).resolve().parent.parent
PLAN, SORTIE = RACINE / "out" / "bayou" / "plan", RACINE / "out" / "bayou" / "ue"
sys.path.insert(0, str(RACINE / "tools"))
arg = sys.argv[sys.argv.index("--") + 1:]
lit = lambda n, d: arg[arg.index(n) + 1] if n in arg else d
LOTS = lit("--lots", "arbres,plantes,betes,village,lieux,terrain").split(",")
SEUL = lit("--seul", "")

bpy.ops.wm.open_mainfile(filepath=lit("--maquette", ""))
_src = open(RACINE / "tools" / "bayou_blender.py", encoding="utf-8").read().replace("\r", "").rsplit("if __name__", 1)[0]
exec(compile(_src, "bayou_blender", "exec"), sys.modules["__main__"].__dict__)          # Maille, matériaux : le module se croit __main__
RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "out" / "bayou" / "ue"
(SORTIE / "fbx").mkdir(parents=True, exist_ok=True)
VILLAGE = Vector((430., 130., 0.))
MATIERES, FAITS = {}, {}

# ------------------------------------------------------------------ matières
VERRES = {"m_verre", "lantern_chandelier_01_glass", "vintage_cabinet_01_glass", "vintage_grandfather_clock_01_glass", "vintage_oil_lamp_glass", "d_gaze", "b_aile"}
ILOTS = {        # couleur tirée par pièce : palettes
    "d_livre": ((.22, .06, .04), (.06, .10, .07), (.05, .07, .13), (.25, .17, .08), (.10, .05, .03), (.30, .25, .16)), "d_perle": ((.30, .03, .35), (.03, .30, .06), (.60, .42, .05), (.50, .03, .05)),
    "d_plume": ((.35, .05, .40), (.05, .35, .20), (.60, .45, .06), (.50, .05, .06)), "d_piment": ((.45, .02, .01), (.32, .015, .01), (.55, .06, .01)),
    "d_courtepointe": ((.45, .08, .07), (.08, .16, .30), (.62, .55, .42), (.18, .28, .14), (.55, .36, .10)), "d_tresse": ((.36, .10, .06), (.42, .33, .18), (.08, .13, .17), (.25, .18, .10)),
    "d_pate": ((.62, .40, .18), (.50, .27, .10)), "d_bocal": ((.40, .14, .03), (.20, .26, .05), (.45, .34, .08), (.30, .04, .03))}
UNIS = {"d_papier_bleu": (.42, .49, .48), "d_papier_ocre": (.58, .43, .21), "d_papier_rouge": (.24, .05, .048), "d_papier_vert": (.31, .37, .27), "m_coquillage": (.40, .355, .28), "d_feu": (1., .30, .05), "m_fourmiliere": (.24, .15, .08)}


def base(n):
    return n.rsplit(".", 1)[0] if n[-4:-3] == "." and n[-3:].isdigit() else n


def matiere(m):
    """Décrit un matériau de la maquette pour Unreal ; rend son nom d'emplacement."""
    n = "vide" if m is None else base(m.name)
    if n in MATIERES or m is None:
        MATIERES.setdefault("vide", dict(genre="uni", c=(.3, .3, .3), rug=.6))
        return n
    T = m.node_tree.nodes if m.use_nodes else []
    b = next((q for q in T if q.type == "BSDF_PRINCIPLED"), None)
    im = {}
    for q in T:
        if q.type == "TEX_IMAGE" and q.image:
            f = Path(bpy.path.abspath(q.image.filepath))
            g = f.name.lower()
            im["N" if "nor" in g or "normal" in g else "A" if "arm" in g else "R" if "rough" in g else "C" if any(k in g for k in ("diff", "basecolor", "_col")) or f.suffix == ".png" else "X"] = str(f)
    mel = [tuple(i.default_value[:3]) for q in T if q.type == "MIX" for i in q.inputs if i.type == "RGBA" and not i.is_linked]
    zoom = next((q.inputs["Scale"].default_value[0] for q in T if q.type == "MAPPING"), 1.)
    rug = b.inputs["Roughness"].default_value if b else .6
    if n.startswith(("b_", "v_", "e_")):
        d = dict(genre="verre" if n == "b_aile" else "col", rug=rug)
    elif n in ("ecorce_cypres", "ecorce_chene"):
        d = dict(genre="ecorce", im=im, teinte=mel[0], crue=float(n == "ecorce_cypres"))
    elif n.startswith("f_") or n in ("massette", "m_rideau"):
        a = mel if n != "massette" else [(.07, .028, .01), (.09, .04, .015)]
        d = dict(genre="feuille", clair=a[0], sombre=a[1], rug=rug, lum=a[3] if len(a) > 3 else (.3, .2, .05))
    elif n in VERRES:
        d = dict(genre="verre", c=(.6, .6, .55) if n == "d_gaze" else (.05, .05, .045))
    elif n in ILOTS:
        d = dict(genre="col", rug=rug)
    elif im and ("Mapping" in {q.bl_label for q in T} or any(q.type == "RGBTOBW" for q in T)):
        t = [q for q in T if q.type == "RGBTOBW"]
        d = dict(genre="tex", im=im, zoom=zoom, rug=rug if not t or "R" not in im and "A" not in im else -1.)
        if t:                                    # mat_ville : gris de la photo x teinte ; la première couleur du mélange est la teinte x 0,62 ou x 0,35
            d["teinte"] = [min(1., q / (.35 if len(mel) > 1 and mel[1][0] > mel[0][0] * 1.5 and n.startswith(("m_planche", "m_ardoise", "d_parquet")) else .62)) for q in mel[0]] if mel else (.5, .5, .5)
            d["gris"] = 1.
        else:
            d["teinte"], d["gris"] = [min(1.5, q * 1.7) for q in mel[0]] if mel else (1, 1, 1), 0.
    elif im.get("C"):
        d = dict(genre="tex", im=im, zoom=1., rug=-1. if "A" in im or "R" in im else rug, teinte=(1, 1, 1), gris=0., masque=float("alpha" in " ".join(q.image.name for q in T if q.type == "TEX_IMAGE" and q.image)), gl=1.)
        if not Path(im["C"]).exists():
            d = dict(genre="uni", c=(.3, .25, .2), rug=.5)
    else:
        c = UNIS.get(n) or (tuple(b.inputs["Base Color"].default_value[:3]) if b else (.5, .5, .5))
        em = {"lanterne": 30., "d_flamme": 40., "d_braise": 6., "d_feu": 14., "lucioles": 30., "vintage_oil_lamp_flame": 20., "lantern_chandelier_01_lamp": 12., "lamps_classic_chandelier_1": 6., "vitrail_rouge": 1.1, "vitrail_bleu": 1.2, "vitrail_ambre": 1.4, "vitrail_vert": 1.0}.get(n, 0.)
        d = dict(genre="uni", c=c, rug=rug, metal=float(b.inputs["Metallic"].default_value) if b else 0., emis=em)
    MATIERES[n] = d
    return n


# ------------------------------------------------------------------ fusion de maillages
def composantes(nv, ar):
    """Numéro de la pièce de chaque sommet (propagation du plus petit indice)."""
    c = np.arange(nv)
    for _ in range(200):
        d = c.copy()
        np.minimum.at(d, ar[:, 0], c[ar[:, 1]]), np.minimum.at(d, ar[:, 1], c[ar[:, 0]])
        d = d[d]
        if (d == c).all():
            break
        c = d
    return c


class Fusion:
    def __init__(self):
        self.L, self.cache = [], {}

    def lit(self, me):
        """Tableaux d'un maillage : sommets, tailles des faces, boucles, uv, couleur, normales, matières."""
        if me.name in self.cache:
            return self.cache[me.name]
        nv, nl, nf = len(me.vertices), len(me.loops), len(me.polygons)
        V, B, T, M, N = np.empty(nv * 3, np.float32), np.empty(nl, np.int32), np.empty(nf, np.int32), np.empty(nf, np.int32), np.empty(nl * 3, np.float32)
        me.vertices.foreach_get("co", V), me.loops.foreach_get("vertex_index", B), me.polygons.foreach_get("loop_total", T), me.polygons.foreach_get("material_index", M)
        me.corner_normals.foreach_get("vector", N)
        U, C = np.zeros(nl * 2, np.float32), np.ones((nl, 3), np.float32) * .5
        if me.uv_layers:
            (next((u for u in me.uv_layers if u.active_render), me.uv_layers[0])).data.foreach_get("uv", U)
        a = me.attributes.get("Teinte")
        if a:
            c = np.empty(len(a.data) * 4, np.float32)
            a.data.foreach_get("color", c)
            c = c.reshape(-1, 4)[:, :3]
            C = c[B] if a.domain == "POINT" else c
        noms = [matiere(m) for m in me.materials] or ["vide"]
        if any(n in ILOTS for n in noms):
            ar = np.empty(len(me.edges) * 2, np.int32)
            me.edges.foreach_get("vertices", ar)
            k = composantes(nv, ar.reshape(-1, 2))[B]
            mf = np.repeat(M, T)
            for i, n in enumerate(noms):
                if n in ILOTS:
                    p, s = np.array(ILOTS[n]), mf == i
                    C[s] = p[(k[s] * 7919 + 13) % len(p)] * (.8 + .4 * ((k[s] * 104729) % 97 / 97))[:, None]
        r = self.cache[me.name] = (V.reshape(-1, 3), T, B, U.reshape(-1, 2), np.sqrt(np.clip(C, 0, 1)), N.reshape(-1, 3), M, noms)
        return r

    def ajoute(self, me, mat=None):
        V, T, B, U, C, N, M, noms = self.lit(me)
        if mat is not None:
            A = np.array(mat, np.float32)
            V = V @ A[:3, :3].T + A[:3, 3]
            K = np.linalg.inv(A[:3, :3])
            N = N @ K
            N = N / (np.linalg.norm(N, axis=1)[:, None] + 1e-9)
        self.L.append((V, T, B, U, C, N, M, noms))

    def essaim(self, me, P, X, Nz, E):
        """Copies de `me` (petit) : positions, axes x, normales, échelles ; tout en tableaux."""
        V, T, B, U, C, N, M, noms = self.lit(me)
        n, nv = len(P), len(V)
        X = X / (np.linalg.norm(X, axis=1)[:, None] + 1e-9)
        Y = np.cross(Nz, X)
        Y /= np.linalg.norm(Y, axis=1)[:, None] + 1e-9
        Z = np.cross(X, Y)
        R = np.stack([X, Y, Z], 2)                               # colonnes
        W = np.einsum("nij,vj->nvi", R, V) * E[:, None, None] + P[:, None]
        Q = np.einsum("nij,vj->nvi", R, N)
        self.L.append((W.reshape(-1, 3).astype(np.float32), np.tile(T, n), (B[None] + (np.arange(n) * nv)[:, None]).ravel(), np.tile(U, (n, 1)), np.tile(C, (n, 1)), Q.reshape(-1, 3).astype(np.float32), np.tile(M, n), noms))

    def maillage(self, nom, garde=None, renomme=None):
        """Un seul maillage ; garde(nom de matière) choisit les faces."""
        slots, V, T, B, U, C, N, M, d = {}, [], [], [], [], [], [], [], 0
        for v, t, b, u, c, n, m, noms in self.L:
            m = np.minimum(m, len(noms) - 1)
            if garde:
                ok = np.array([garde(q) for q in noms])[m]
                if not ok.any():
                    continue
                s = np.repeat(ok, t)
                b, u, c, n, t, m = b[s], u[s], c[s], n[s], t[ok], m[ok]
                w, b = np.unique(b, return_inverse=True)
                v = v[w]
            k = np.array([slots.setdefault((renomme or (lambda q: q))(q), len(slots)) if q in {noms[i] for i in np.unique(m)} else 0 for q in noms])
            V.append(v), T.append(t), B.append(b + d), U.append(u), C.append(c), N.append(n), M.append(k[m])
            d += len(v)
        if not V:
            return None
        V, T, B, U, C, N, M = (np.concatenate(q) for q in (V, T, B, U, C, N, M))
        me = bpy.data.meshes.new(nom)
        me.vertices.add(len(V)), me.loops.add(len(B)), me.polygons.add(len(T))
        me.vertices.foreach_set("co", V.astype(np.float32).ravel()), me.loops.foreach_set("vertex_index", B.astype(np.int32))
        me.polygons.foreach_set("loop_start", np.r_[0, np.cumsum(T)[:-1]].astype(np.int32)), me.polygons.foreach_set("material_index", M.astype(np.int32))
        me.polygons.foreach_set("use_smooth", np.ones(len(T), bool))
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", U.astype(np.float32).ravel())
        me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.c_[C, np.ones(len(C))].astype(np.float32).ravel())
        for s in slots:
            me.materials.append(bpy.data.materials.get("UE_" + s) or bpy.data.materials.new("UE_" + s))
        me.update(calc_edges=True)
        me.normals_split_custom_set(N.astype(np.float64))
        return me


def ecrit(nom, me, reduit=0):
    if me is None:
        return
    ob = bpy.data.objects.new(nom, me)
    sc = bpy.data.scenes.get("export") or bpy.data.scenes.new("export")
    bpy.context.window.scene = sc
    sc.collection.objects.link(ob)
    m = ob.modifiers.new("t", "TRIANGULATE")
    m.keep_custom_normals = True
    if reduit:
        n = sum(len(p.vertices) - 2 for p in me.polygons)
        if n > reduit:
            q = ob.modifiers.new("d", "DECIMATE")
            q.ratio = reduit / n
    for o in sc.collection.objects:
        o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=str(SORTIE / "fbx" / f"{nom}.fbx"), use_selection=True, object_types={"MESH"}, use_mesh_modifiers=True, mesh_smooth_type="OFF", use_tspace=False, colors_type="LINEAR",
                             axis_forward="-Z", axis_up="Y", global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", bake_space_transform=False, add_leaf_bones=False, bake_anim=False, path_mode="AUTO")
    FAITS[nom] = len(me.polygons)
    sc.collection.objects.unlink(ob)
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    print(f"[export] {nom} : {FAITS[nom]} faces, {time.time() - T0:.0f} s", flush=True)


# ------------------------------------------------------------------ arbres et plantes
def mousse_legere(L, n, graine):
    """Rideau de mousse espagnole : fils plats de quelques segments, qui s'enroulent. Origine en haut."""
    r, M = random.Random(graine), Maille()
    for _ in range(n):
        l, a, x, y = L * r.uniform(.35, 1.), r.uniform(0, 6.28), r.gauss(0, .075), r.gauss(0, .055)
        k, w = max(3, int(l / .22)), r.uniform(.006, .012)
        P = [Vector((x, y, .02))]
        for i in range(k):
            P.append(P[-1] + Vector((r.gauss(0, .024) - x * .06, r.gauss(0, .024) - y * .06, -l / k)))
        V = [p + Vector((math.cos(a + i * .7), math.sin(a + i * .7), 0)) * s * w * (1 - (i / (k + .3)) ** 3) for i, p in enumerate(P) for s in (-1, 1)]
        M.ajoute([tuple(v) for v in V], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(k)], [(s, i / k) for i in range(k + 1) for s in (0, 1)])
    return M.objet("mousse_l", [bpy.data.materials["f_mousse"]]).data


def rameau_leger(mat, u=1., graine=1, fin=False, n_=13, petit=1.):
    """Bouquet de 13 feuilles pliées, 45 cm, sans brindille. fin : vraie forme de feuille (bord courbe, pointe, limbe qui retombe) au lieu d'un losange."""
    r, M = random.Random(graine), Maille()
    for k in range(n_):
        x, s = .03 + .40 * k / n_, 1 if k % 2 else -1
        a, l, w = s * r.uniform(.5, 1.15), r.uniform(.085, .125) * petit, r.uniform(.017, .025) * petit
        d, n, z = Vector((math.cos(a), math.sin(a), r.uniform(-.25, .35))).normalized(), Vector((-math.sin(a), math.cos(a), r.uniform(-.3, .3))), Vector((0, 0, 1))
        o = Vector((x, 0, r.gauss(0, .012)))
        if fin:
            ch, V, U = r.uniform(.012, .034), [o], [(0, .5)]
            for t, q in ((.14, .50), (.34, .95), (.56, .98), (.78, .58)):
                c = o + d * l * t - z * ch * t * t
                V += [c + n * w * q + z * .30 * w * q, c, c - n * w * q + z * .30 * w * q]
                U += [(t, .5 + .5 * q), (t, .5), (t, .5 - .5 * q)]
            V.append(o + d * l * 1.04 - z * ch * 1.1)
            U.append((1, .5))
            Q = [(0, 2, 1), (0, 3, 2), (13, 10, 11), (13, 11, 12)]
            for i in (1, 4, 7):
                Q += [(i, i + 1, i + 4, i + 3), (i + 1, i + 2, i + 5, i + 4)]
            M.ajoute([tuple(v * u) for v in V], Q, U)
            continue
        # limbe ovale à pointe : deux quadrilatères pliés sur la nervure (quatre triangles, comme un losange, mais un contour de feuille)
        V = [o, o + d * l * .24 + n * w * .92 + z * .005, o + d * l * .64 + n * w * .84 + z * .001, o + d * l * 1.06 - z * .016, o + d * l * .64 - n * w * .84 + z * .001, o + d * l * .24 - n * w * .92 + z * .005]
        M.ajoute([tuple(v * u) for v in V], [(0, 3, 2, 1), (0, 5, 4, 3)], [(0, .5), (.24, .96), (.64, .92), (1, .5), (.64, .08), (.24, .04)])
    return M.objet("rameau_l", [mat]).data


def penne_legere(mat, graine):
    """Penne de cyprès chauve, 44 cm : onze paires de lamelles effilées."""
    r, M = random.Random(graine), Maille()
    for k in range(22):
        x, s = .02 + .0175 * k, 1 if k % 2 else -1
        l, a = (.145 - .0045 * k) * r.uniform(.85, 1.1), s * r.uniform(.75, 1.05)
        d = Vector((math.cos(a), math.sin(a), r.uniform(-.3, .12))).normalized()
        n, o = Vector((-math.sin(a), math.cos(a), r.uniform(-1.1, 1.1))).normalized() * .0095, Vector((x, 0, -.07 * (x / .4) ** 2))          # lamelles vrillées : vues par la tranche, elles gardent une surface
        V = [o, o + d * l * .35 + n, o + d * l - Vector((0, 0, .02)), o + d * l * .35 - n]
        M.ajoute([tuple(v) for v in V], [(0, 3, 1), (3, 2, 1)], [(0, .5), (.3, 1), (1, .5), (.3, 0)])
    return M.objet("penne_l", [mat]).data


def poses(ob):
    """Poses d'un essaim de la maquette (une petite face par copie)."""
    V = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get("co", V)
    V = V.reshape(-1, 4, 3)
    X, Y = V[:, 1] - V[:, 0], V[:, 3] - V[:, 0]
    return V.mean(1), X, np.cross(X, Y), np.linalg.norm(X, axis=1)


def arbre(nom, coll, feuille, part, grossit, mousses, part_m):
    r, F = np.random.default_rng(5), Fusion()
    for o in bpy.data.collections[coll].objects:
        if o.parent:
            continue
        if o.instance_type != "FACES":
            F.ajoute(o.data)
            continue
        P, X, N, E = poses(o)
        q, g, me = (part_m, 1.25, mousses[int(o.name.split("_m")[1][0])]) if "_m" in o.name else (part, grossit, feuille)
        s = r.random(len(P)) < q
        if "_m" in o.name and nom.startswith("chene"):               # la mousse s'arrête au-dessus des têtes : les rideaux trop longs sont raccourcis ou retirés
            place = (P[:, 2] - 2.7) / ((.95, 1.8, 2.8)[int(o.name.split("_m")[1][0])] * g)
            s &= place > .35
            E = np.minimum(E, np.maximum(place, .01) * r.uniform(.75, 1., len(P)))
        elif nom.startswith("chene"):
            s &= P[:, 2] > 2.5                                       # on passe dessous sans rideau de feuilles
        if s.any():
            F.essaim(me, P[s], X[s], N[s], E[s] * g)
    if nom.startswith("chene"):
        fougeres_hautes(F, coll, r)
    ecrit(nom, F.maillage(nom))


def fougeres_hautes(F, coll, r, combien=170):
    """Fougères de résurrection en touffes sur le dessus des charpentières, comme sur les vieux chênes de Louisiane."""
    o = next(q for q in bpy.data.collections[coll].objects if not q.parent and q.instance_type != "FACES")
    me = o.data
    me.calc_loop_triangles()
    V = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", V)
    V = V.reshape(-1, 3)
    T = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", T)
    T = T.reshape(-1, 3)
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    aire = np.linalg.norm(n, axis=1) + 1e-12
    n /= aire[:, None]
    C = V[T].mean(1)
    bon = np.flatnonzero((n[:, 2] > .65) & (C[:, 2] > 1.6) & (C[:, 2] < .7 * V[:, 2].max()))
    if not len(bon):
        return
    centres = C[r.choice(bon, combien, p=aire[bon] / aire[bon].sum())]
    P = np.repeat(centres, 9, 0) + r.normal(0, 1, (combien * 9, 3)) * (.09, .09, .008)
    a = r.uniform(0, 6.283, len(P))
    X = np.c_[np.cos(a), np.sin(a), r.uniform(.15, 1.0, len(P))]
    Z = np.c_[-np.cos(a) * .6, -np.sin(a) * .6, np.ones(len(P))]
    F.essaim(penne_legere(bpy.data.materials["f_cirier"], 7), P, X, Z, r.uniform(.30, .62, len(P)))


def lot_arbres():
    M = [mousse_legere(L, n, k) for k, (L, n) in enumerate(((.95, 34), (1.8, 44), (2.8, 52)))]
    f = bpy.data.materials
    pe = [penne_legere(f[n], k) for k, n in enumerate(("f_cypres", "f_cypres_roux"))]
    ra = {n: rameau_leger(f[n], u, k) for k, (n, u) in enumerate((("f_chene", .68), ("f_cirier", 1.), ("f_sousbois", 1.2), ("f_erable", 1.)))}
    bu = {n: rameau_leger(f[n], u, k, n_=21, petit=.74) for k, (n, u) in enumerate((("f_cirier", 1.), ("f_sousbois", 1.2), ("f_erable", 1.)), 5)}
    for k in range(1, 6):
        veut(f"cypres{k}") and arbre(f"cypres{k}", f"cypres{k}", pe[k == 2], .80, 1.22, M, .75)
    for k in (5, 6, 9):
        veut(f"chene{k}") and arbre(f"chene{k}", f"chene{k}", ra["f_chene"], .17, 1.30, M, .24)        # petites feuilles, frondaison trouée : à .25 il faisait nuit dessous en plein matin et le maillage pesait 3 millions de faces
    for k, n in ((11, "f_cirier"), (12, "f_sousbois"), (13, "f_sousbois"), (14, "f_sousbois"), (15, "f_cirier"), (16, "f_erable")):
        veut(f"fe{k}") and arbre(f"fe{k}", f"fe{k}", bu[n], .75, 1.3, M, .6)          # buissons : on les frôle, feuilles plus petites et plus nombreuses


veut = lambda nom: not SEUL or nom in SEUL.split(",")


def seul(nom, me, reduit=0, renomme=None, mat=None):
    if veut(nom):
        F = Fusion()
        F.ajoute(me, mat)
        ecrit(nom, F.maillage(nom, None, renomme), reduit)


def lot_plantes():
    me = bpy.data.meshes
    for k in range(6):
        seul(f"genou{k}", me["genou" if not k else f"genou.00{k}"])
    for n, src in (("palmetto", "palmetto"), ("roseaux", "roseaux"), ("iris", "iris"), ("gazon", "gazon")):
        for k in range(3):
            seul(f"{n}{k}", me[src if not k else f"{src}.00{k}"])
    for k in range(7):
        seul(f"nenuphar{k}", me["nenuphar" if not k else f"nenuphar.00{k}"])
    for k in range(5):
        seul(f"jacinthes{k}", me["jacinthe" if not k else f"jacinthe.00{k}"])
    seul("fougere0", me["fougere.002"]), seul("fougere1", me["fougere.003"]), seul("polypore", me["polypore"]), seul("luciole", me["luciole"]), seul("lampe_tempete", me["lampe_tempete"])
    for k, n in enumerate(("Plane.041", "Plane.024", "Plane.036")):
        seul(f"buisson{k}", me[n], 8000)
    for k, n in enumerate(("Plane.011", "Plane.008", "Plane.007")):
        seul(f"celandine{k}", me[n])
    for nom, mt, n in (("dead_tree_trunk", "dead_tree_trunk", 60000), ("dead_tree_trunk_02", "dead_tree_trunk_02", 60000), ("tree_stump_01", "tree_stump_01", 30000), ("dry_branches_medium_01", "dry_branches_medium_01", 8000), ("root_cluster_01", "root_cluster_01", 60000)):
        seul(nom, max((q for q in me if q.materials and q.materials[0] and q.materials[0].name == mt), key=lambda q: len(q.polygons)), n)


BETES = {      # module : (maillage de la maquette, animé par le matériau : v_ ailes, e_ ondulation)
    "aigrette_guet": ("oiseau", ""), "aigrette_peche": ("oiseau.001", ""), "heron_guet": ("oiseau.002", ""), "ibis": ("oiseau.003", ""), "spatule": ("oiseau.005", ""), "heron_vert": ("oiseau.008", ""),
    "alligator": ("alligator", "e_"), "tortue": ("tortue", ""), "colvert": ("canard.001", ""), "carolin": ("canard", ""), "anhinga_nage": ("canard.002", ""), "anhinga": ("anhinga", ""), "pelican": ("pelican", ""), "cormoran": ("cormoran", ""),
    "gallinule": ("gallinule", ""), "cerf": ("biche_regard", ""), "biche": ("biche_broute", ""), "faon": ("faon", ""), "raton": ("raton_laveur", ""), "opossum": ("opossum", ""), "tatou": ("tatou", ""), "ecureuil": ("ecureuil", ""),
    "ragondin": ("ragondin", ""), "lapin": ("lapin_des_marais", ""), "loutre": ("loutre", "e_"), "sanglier": ("sanglier", ""), "renard": ("renard_gris", ""), "ouaouaron": ("grenouille.001", ""), "rainette": ("grenouille", ""),
    "aigrette_vol": ("vol.001", "v_"), "pygargue": ("pygargue", ""), "vautour": ("urubu_vol", ""), "buse": ("balbuzard", ""), "chat": ("chat", ""), "chien": ("chien_catahoula", ""),
    "chouette": ("chouette_rayee", ""), "martin_pecheur": ("martin_pecheur", ""), "cardinal": ("cardinal", ""), "geai": ("geai_bleu", ""), "carouge": ("carouge", ""), "paruline": ("paruline_orangee", ""), "pic": ("grand_pic", ""),
    "libellule": ("libellule", "v_"), "demoiselle": ("libellule.003", ""), "monarque": ("papillon", "v_"), "papillon_tigre": ("papillon.001", "v_"), "lune": ("papillon.004", "v_"), "poisson": ("poisson", "e_"), "crevasse": ("ecrevisse", ""),
    "serpent": ("serpent", ""), "couleuvre": ("serpent.001", "e_"), "araignee": ("araignee", ""), "cigale": ("cigale", ""), "criquet": ("criquet", ""), "chauve_souris": ("chauve.001", "v_"), "hirondelle": ("hirondelle.002", "v_")}


def lot_betes():
    for nom, (src, anim) in BETES.items():
        ren = (lambda q, a=anim: a + q[2:] if a and q.startswith("b_") else q)
        seul(nom, bpy.data.meshes[src], 6000 if nom in ("libellule", "demoiselle", "monarque", "papillon_tigre", "lune", "criquet", "cigale", "hirondelle", "paruline", "crevasse", "rainette") else 26000, ren)
        for q in ("b_mat", "b_luisant", "b_aile", "b_oeil"):
            if anim and q in MATIERES:
                MATIERES[anim + q[2:]] = dict(MATIERES[q], anim=anim[0])


# ------------------------------------------------------------------ envol des hérons (M30)
def lot_detail():
    """Détail du sol : tapis de feuilles mortes recroquevillées et brindilles, racines qui affleurent, champignons en touffes."""
    MATIERES["f_morte"] = dict(genre="feuille", clair=(.115, .056, .018), sombre=(.030, .017, .009), rug=.72, lum=(.18, .10, .035))
    MATIERES["f_morte2"] = dict(genre="feuille", clair=(.17, .115, .032), sombre=(.060, .040, .016), rug=.68, lum=(.24, .17, .05))
    MATIERES["brindille"] = dict(genre="uni", c=(.050, .033, .020), rug=.85, metal=0., emis=0.)
    MATIERES["racine"] = dict(genre="uni", c=(.070, .050, .033), rug=.78, metal=0., emis=0.)
    MATIERES["m_chapeau"] = dict(genre="uni", c=(.30, .115, .030), rug=.35, metal=0., emis=0.)
    MATIERES["m_chapeau2"] = dict(genre="uni", c=(.55, .46, .30), rug=.45, metal=0., emis=0.)
    MATIERES["m_pied"] = dict(genre="uni", c=(.52, .46, .34), rug=.6, metal=0., emis=0.)
    noms = list(MATIERES)

    def fini(nom, M, mats):
        me = M.objet(nom + "_m", [bpy.data.materials.get(q) or bpy.data.materials.new(q) for q in mats]).data
        me.calc_loop_triangles()
        ob = bpy.data.objects.new(nom, me)
        sc = bpy.data.scenes.get("export") or bpy.data.scenes.new("export")
        bpy.context.window.scene = sc
        sc.collection.objects.link(ob)
        for i, q in enumerate(mats):
            me.materials[i] = bpy.data.materials.get("UE_" + q) or bpy.data.materials.new("UE_" + q)
        me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER").data.foreach_set("color", [.5, .5, .5, 1.] * len(me.loops))
        for o in sc.collection.objects:
            o.select_set(o == ob)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=str(SORTIE / "fbx" / f"{nom}.fbx"), use_selection=True, object_types={"MESH"}, mesh_smooth_type="OFF", use_tspace=False, colors_type="LINEAR",
                                 axis_forward="-Z", axis_up="Y", global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", bake_space_transform=False, add_leaf_bones=False, bake_anim=False, path_mode="AUTO")
        FAITS[nom] = len(me.polygons)
        sc.collection.objects.unlink(ob)
        bpy.data.objects.remove(ob)
        print(f"[export] {nom} : {FAITS[nom]} faces", flush=True)

    def brin(M, r, p, q, ray, mat, n=4, ondule=.03, cotes=4):
        P = [p + (q - p) * (i / n) + Vector((r.gauss(0, ondule), r.gauss(0, ondule), r.gauss(0, ondule * .25))) for i in range(n + 1)]
        M.tube([tuple(v) for v in P], [ray * (1 - .75 * i / n) for i in range(n + 1)], cotes, mat, .3)

    for k in range(3):
        r, M = random.Random(40 + k), Maille()
        for _ in range(170):
            a, d = r.uniform(0, 6.283), .95 * r.random() ** .6
            o = Vector((d * math.cos(a), d * math.sin(a), r.uniform(.004, .03)))
            a, l = r.uniform(0, 6.283), r.uniform(.04, .095)
            x, y = Vector((math.cos(a), math.sin(a), r.uniform(-.22, .22))), Vector((-math.sin(a), math.cos(a), r.uniform(-.3, .3)))
            w, c = l * r.uniform(.22, .34), r.uniform(.004, .022)          # largeur, bords relevés
            V = [o, o + x * l * .22 + y * w * .9 + Vector((0, 0, c * .8)), o + x * l * .66 + y * w * r.uniform(.6, 1.05) + Vector((0, 0, c)), o + x * l + Vector((0, 0, c * r.uniform(-.3, 1.4))),
                 o + x * l * .66 - y * w * r.uniform(.6, 1.05) + Vector((0, 0, c)), o + x * l * .22 - y * w * .9 + Vector((0, 0, c * .8))]
            M.ajoute([tuple(v) for v in V], [(0, 3, 2, 1), (0, 5, 4, 3)], [(0, .5), (.22, .95), (.66, .92), (1, .5), (.66, .08), (.22, .05)], 1 if r.random() < .28 else 0)
        for _ in range(14):
            a, d = r.uniform(0, 6.283), .85 * r.random() ** .5
            p = Vector((d * math.cos(a), d * math.sin(a), .012))
            a = r.uniform(0, 6.283)
            brin(M, r, p, p + Vector((math.cos(a), math.sin(a), 0)) * r.uniform(.12, .38), r.uniform(.003, .007), 2, 4, .018)
        if veut(f"litiere{k}"):
            fini(f"litiere{k}", M, ["f_morte", "f_morte2", "brindille"])
    for k in range(3):
        r, M = random.Random(60 + k), Maille()
        for j in range(r.randint(4, 6)):
            a = j * 6.283 / 5 + r.uniform(-.5, .5)
            p, ray = Vector((math.cos(a), math.sin(a), 0)) * .35, r.uniform(.07, .12)
            P, R = [p + Vector((0, 0, .10))], [ray]
            n = r.randint(9, 15)
            for i in range(1, n + 1):
                a += r.gauss(0, .28)
                p = p + Vector((math.cos(a), math.sin(a), 0)) * .19
                z = ray * (.55 * math.sin(i * 1.25 + j) - .05) - .10 * (i / n) ** 2          # elle plonge et ressort
                P.append(p + Vector((0, 0, z))), R.append(ray * (1 - .86 * i / n))
                if i % 4 == 2:
                    b = a + r.choice((-1, 1)) * r.uniform(.7, 1.3)
                    brin(M, r, p + Vector((0, 0, z)), p + Vector((math.cos(b) * .5, math.sin(b) * .5, -.04)), R[-1] * .55, 0, 4, .03, 5)
            M.tube([tuple(v) for v in P], R, 7, 0, .5)
        if veut(f"racine{k}"):
            fini(f"racine{k}", M, ["racine"])
    for k in range(2):
        r, M = random.Random(80 + k), Maille()
        for _ in range(11):
            o = Vector((r.gauss(0, .09), r.gauss(0, .09), -.01))
            h, R = r.uniform(.025, .085), r.uniform(.018, .048)
            t = o + Vector((r.gauss(0, .012), r.gauss(0, .012), h))
            M.tube([tuple(o), tuple((o + t) / 2 + Vector((r.gauss(0, .006), 0, 0))), tuple(t)], [R * .28, R * .2, R * .18], 6, 1, .2)
            n, V, F = 10, [], []
            prof = ((0, .42), (.45, .36), (.82, .2), (1., -.02), (.62, .05), (0, .1))
            for q, z in prof:
                V += [tuple(t + Vector((math.cos(i * 6.283 / n) * R * q, math.sin(i * 6.283 / n) * R * q, R * z * 1.5))) for i in range(n)]
            for j in range(len(prof) - 1):
                F += [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n)[::-1] for i in range(n)]
            M.ajoute(V, F, None, 0)
        if veut(f"champi{k}"):
            fini(f"champi{k}", M, ["m_chapeau" if not k else "m_chapeau2", "m_pied"])


def lot_envol():
    """Arbres du dortoir presque nus avec leurs perchoirs (posés sur les vraies branches), aigrette ailes à plat, aigrette endormie, plume qui tombe."""
    from mathutils.bvhtree import BVHTree
    import bayou_nature as NA
    AN = NA.AN
    M = [mousse_legere(L, n, k) for k, (L, n) in enumerate(((.95, 34), (1.8, 44), (2.8, 52)))]
    pe = penne_legere(bpy.data.materials["f_cypres"], 0)
    P = {}
    for nom, coll, seme in (("cypres7", "cypres4", 3), ("cypres8", "cypres2", 4)):
        if veut(nom):
            arbre(nom, coll, pe, .10, 1.15, M, .30)
        o = next(q for q in bpy.data.collections[coll].objects if not q.parent and q.instance_type != "FACES")
        me = o.data
        V = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", V)
        V = V.reshape(-1, 3)
        me.calc_loop_triangles()
        T = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", T)
        T = T.reshape(-1, 3)
        N = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
        N /= np.linalg.norm(N, axis=1)[:, None] + 1e-12
        C = V[T].mean(1)
        haut = V[:, 2].max()
        r_ = np.hypot(C[:, 0], C[:, 1])
        bon = np.flatnonzero((N[:, 2] > .8) & (C[:, 2] > .30 * haut) & (r_ > .9))
        bvh = BVHTree.FromPolygons([tuple(q) for q in V], [tuple(map(int, q)) for q in T])
        rr = np.random.default_rng(seme)
        L = []
        for i in rr.permutation(bon)[:60000]:
            c = C[i]
            if any((c[0] - q[0]) ** 2 + (c[1] - q[1]) ** 2 + (c[2] - q[2]) ** 2 < .52 ** 2 for q in L):
                continue
            v = Vector(c)
            if bvh.ray_cast(v + Vector((0, 0, .04)), Vector((0, 0, 1)), 1.05)[0] is not None:
                continue
            # la branche doit être assez large pour deux pattes et assez fine pour qu'on les voie
            L.append([round(float(q), 3) for q in c])
            if len(L) >= 90:
                break
        P[nom] = dict(haut=float(haut), rayon=float(np.percentile(r_, 99)), p=L)
        print("[envol]", nom, "hauteur", round(float(haut), 1), "rayon", round(float(np.percentile(r_, 99)), 1), len(L), "perchoirs", flush=True)
    json.dump(P, open(SORTIE / "perchoirs.json", "w"))
    AN.DENSITE = .6
    seul("aigrette_envol", AN.aigrette_vol(0.).data, 14000, lambda q: "v_" + q[2:] if q.startswith("b_") else q)
    seul("aigrette_dort", AN._ech("f_plume", "a_bec", "a_patte", pose_="dort")().data, 14000)
    B = AN.neuf(7)
    AN.plumes(B, np.array([[0., 0, 0]]), np.array([[1., 0, 0]]), np.array([[0, 0, 1.]]), .13, .016, (.80, .80, .77), .35, .1, .02)
    seul("plume", B.fini("plume").data)
    for q in ("b_mat", "b_luisant"):
        if q in MATIERES:
            MATIERES["v_" + q[2:]] = dict(MATIERES[q], anim="v")


# ------------------------------------------------------------------ village
PLANTES = {"nettle_plant", "celandine_01", "shrub_02", "shrub_sorrel_01", "moss_01", "grass_medium_02", "dead_tree_trunk", "dead_tree_trunk_02", "tree_stump_01", "dry_branches_medium_01", "root_cluster_01", "root_cluster_02", "sol", "eau",
           "ecorce_cypres", "ecorce_chene", "m_polypore", "m_boulettes", "m_fourmiliere", "lucioles", "f_palmetto", "f_roseau", "f_sousbois", "f_cirier"}
BATI = ("maison", "allee", "chemin", "debarcadere", "etendoir", "Plane.065", "Plane.066", "Plane.067", "Plane.069", "cloisons", "boiseries")


def lot_village():
    import bayou_maison as MA
    C = [S["centre"] for S in MA.MAISONS]
    G, lampes, n = {}, [], 0
    bpy.context.view_layer.update()
    for o in bpy.context.scene.objects:
        if o.type == "LIGHT":
            p = o.matrix_world.translation + VILLAGE
            lampes.append(dict(p=list(p), w=float(o.get("watts", o.data.energy)), n=o.name))
            continue
        if o.type != "MESH" or o.parent or o.instance_type != "NONE" or not o.data.materials or not o.data.materials[0]:
            continue
        m = base(o.data.materials[0].name)
        if m in PLANTES or m.startswith("b_") or o.data.name.startswith("pirogue.002") or o.hide_get() and not o.data.name.startswith("lampe"):
            continue
        b = o.matrix_world @ (sum((Vector(q) for q in o.bound_box), Vector()) / 8)
        k = min(range(3), key=lambda i: (b.x - C[i][0]) ** 2 + (b.y - C[i][1]) ** 2)
        g = "bati" if o.data.name.startswith(BATI) else "jardin" if m.startswith("f_") or o.data.name.startswith("pot") else "decor"
        G.setdefault((g, k), Fusion()).ajoute(o.data, Matrix.Translation(VILLAGE) @ o.matrix_world)
        n += 1
    print("[export] village :", n, "objets,", len(lampes), "lampes")
    verre = lambda q: MATIERES[q]["genre"] == "verre"
    for (g, k), F in sorted(G.items()):
        if veut(f"village_{g}{k}"):
            ecrit(f"village_{g}{k}", F.maillage("v", lambda q: not verre(q)))
            ecrit(f"village_{g}{k}__verre", F.maillage("v", verre))
    fumees = []
    for S in MA.MAISONS:
        MA.regle(S)
        haut = (S["D"] / 2 + .5) * math.tan(math.radians(36))
        fumees += [list(MA.vers_monde((x, y, MA.ZE + haut + 1.5)) + VILLAGE) for x, y in S["cheminees"]]
    json.dump(dict(lampes=lampes, fumees=fumees), open(SORTIE / "ajouts_village.json", "w"))
    # la maquette a des ardoises partout : la maison sur pilotis reçoit un toit de tôle rouillée
    d = RACINE / "assets" / "textures" / "green_metal_rust"
    for n, q in MATIERES.items():
        if n.startswith("m_ardoise_piles") and (d / "diff.jpg").exists():
            q.update(im=dict(C=str(d / "diff.jpg"), N=str(d / "nor.jpg"), R=str(d / "rough.jpg")), teinte=[.36, .18, .09], gris=1., zoom=.7)
    if veut("village_filets"):
        filets()


def filets():
    """Filets de pêche qui sèchent sur les galeries, avec leurs flotteurs."""
    import bayou_lieux as L
    import bayou_maison as MA
    L.materiaux()
    O = L.Bois()
    g = random.Random(4)
    for S in MA.MAISONS:
        MA.regle(S)
        for x0, l, h in ((-4.9, 1.8, 1.3), (4.4, 1.5, 1.15)):
            nx, nz = int(l / .09), int(h / .09)
            def pt(i, j):
                u, v = i / nx, j / nz
                q = MA.vers_monde((x0 + u * l, .16 - .10 * math.sin(math.pi * u) * (1 - v), .28 + v * h - .16 * math.sin(math.pi * u) * v)) + VILLAGE
                return (q.x + g.gauss(0, .004), q.y + g.gauss(0, .004), q.z)
            P = {(i, j): pt(i, j) for i in range(nx + 1) for j in range(nz + 1)}
            for i in range(nx):
                for j in range(nz):
                    O.tube([P[i, j], P[i + 1, j + 1]], .0035, L.CORDE, 3), O.tube([P[i + 1, j], P[i, j + 1]], .0035, L.CORDE, 3)
            O.tube([P[i, nz] for i in range(nx + 1)], .011, L.CORDE, 5)
            for i in range(0, nx + 1, 3):
                O.tube([(*P[i, 0][:2], P[i, 0][2] - .02), (*P[i, 0][:2], P[i, 0][2] + .06)], .028, L.ROUGE if i % 2 else L.CIRE, 8)
    F = Fusion()
    F.ajoute(O.objet("filets").data)
    ecrit("village_filets", F.maillage("v"))


# ------------------------------------------------------------------ lieux
def lot_lieux():
    import bayou_lieux as L
    L.materiaux()
    H = np.load(PLAN / "hauteur.npy")
    P = json.load(open(PLAN / "plan.json", encoding="utf-8"))

    def h(x, y):
        i, j = min(max(y / .5, 0), H.shape[0] - 1.01), min(max(x / .5, 0), H.shape[1] - 1.01)
        a, b = int(i), int(j)
        u, v = i - a, j - b
        return float((H[a, b] * (1 - v) + H[a, b + 1] * v) * (1 - u) + (H[a + 1, b] * (1 - v) + H[a + 1, b + 1] * v) * u)
    lampes, copies = [], {}
    add = lambda n, p, r=0., e=1.: copies.setdefault(n, []).append([*map(float, p), float(r), float(e)])

    def pose_(nom, ob, verre=False):
        if veut(nom):
            F = Fusion()
            F.ajoute(ob.data)
            ecrit(nom, F.maillage(nom))
    lampe = lambda p, w=9.: (lampes.append(dict(p=[float(q) for q in p], w=w, n="lieu")), add("lampe_tempete", (p[0], p[1], p[2] - .125), 1.))
    for k, (a, b, z) in enumerate(P["ponts"]):
        o, l = L.pont(a, b, z, h)
        pose_(f"pont{k}", o)
        [lampe(q, 6.) for q in l]
    o, l = L.passerelle(P["passerelle"], h)
    pose_("passerelle", o)
    [lampe(q) for q in l]
    c = (284., 352.)
    o, l, cloche, pivot = L.chapelle(c, math.radians(90), h(*c) - .06)
    pose_("chapelle", o)
    pose_("cloche", cloche)
    lampes += [dict(p=[float(q) for q in l[0]], w=4.5, n="cierges")]
    o, _, cierges = L.tombes(c, h)
    pose_("tombes", o)
    lampes += [dict(p=[float(q) for q in p], w=1.6, n="cierges") for p in cierges]
    c = (606., 318.)
    o, haut = L.sucrerie(c, math.radians(12), h(*c) - .05)
    pose_("sucrerie", o)
    r = random.Random(2)
    for q in haut:
        add(r.choice(("fougere0", "fougere1", "fougere1", "fe13")), q, r.uniform(0, 6), r.uniform(.45, .9))
    o, haut, l = L.epave((884., 420.), math.radians(-62))
    pose_("epave", o)
    for q in haut:
        add(r.choice(("fougere0", "fougere1", "fe13", "palmetto0")), q, r.uniform(0, 6), r.uniform(.4, .85))
    o, l, meubles, port = L.cabane((205., 352.), math.radians(180), h)
    pose_("cabane", o)
    [lampe(q, 8.) for q in l]
    for p, d, n, nom in ((port, math.radians(90), 6., "ponton_cabane"), ((318, 548 + 9), math.radians(105), 6., "ponton_lotus"), ((694 - 21, 548), math.radians(180), 7., "ponton_lucioles"), ((856 + 10, 372 + 8), math.radians(35), 7., "ponton_epave"),
                         ((283, 352 + 21), math.radians(90), 12., "ponton_chapelle"), ((622, 336), math.radians(80), 9., "ponton_sucrerie")):
        o, l = L.ponton(p, d, n, h, nom)
        pose_(nom, o)
        lampe(l)
    o, l = L.barque()
    pose_("barque", o)
    pose_("cercueil", L.cercueil())
    pose_("petales", L.petales())
    for k in range(7):                       # cercle de souches de la clairière
        a = k * .9
        add("tree_stump_01", (694 + 3.1 * math.cos(a), 548 + 3.1 * math.sin(a), h(694 + 3.1 * math.cos(a), 548 + 3.1 * math.sin(a)) - .1), a, .42)
    json.dump(dict(lampes=lampes, copies=copies, port=[float(q) for q in port], cloche=[float(q) for q in pivot]), open(SORTIE / "ajouts_lieux.json", "w"))


# ------------------------------------------------------------------ terrain
def lot_terrain():
    H = np.load(PLAN / "hauteur.npy")
    MATIERES["sol"], MATIERES["eau"] = dict(genre="sol"), dict(genre="eau")

    def grille(nom, X, Y, Z, mat):
        n, m = len(X), len(Y)
        gx, gy = np.meshgrid(X, Y)
        V = np.c_[gx.ravel(), gy.ravel(), Z.ravel()].astype(np.float32)
        i = (np.arange(m - 1)[:, None] * n + np.arange(n - 1)[None]).ravel()
        B = np.c_[i, i + 1, i + n + 1, i + n].ravel()
        dy, dx = np.gradient(Z, Y, X)
        N = np.stack([-dx, -dy, np.ones_like(Z)], 2).reshape(-1, 3)
        N /= np.linalg.norm(N, axis=1)[:, None]
        F = Fusion()
        F.L.append((V, np.full(len(i), 4, np.int32), B, V[B, :2], np.full((len(B), 3), .5, np.float32), N[B].astype(np.float32), np.zeros(len(i), np.int32), [mat]))
        ecrit(nom, F.maillage(nom))
    for a in range(8):
        for b in range(10):
            if veut("sol"):
                Z = H[a * 200:a * 200 + 201, b * 200:b * 200 + 201]
                grille(f"sol_{a}_{b}", np.arange(b * 200, b * 200 + 201) * .5, np.arange(a * 200, a * 200 + 201) * .5, Z, "sol")
    r = np.random.default_rng(1)
    X, Y = np.arange(-260, 1261, 10.), np.arange(-260, 1061, 10.)
    gx, gy = np.meshgrid(X, Y)
    Z = np.where((gx > 5) & (gx < 995) & (gy > 5) & (gy < 795), -4., -.35 + r.normal(0, .12, gx.shape))
    grille("sol_loin", X, Y, Z, "sol")
    X, Y = np.arange(-260, 1261, 20.), np.arange(-260, 1061, 20.)
    grille("eau", X, Y, np.zeros((len(Y), len(X))), "eau")


T0 = time.time()
for q in LOTS:
    globals()["lot_" + q]()
    json.dump(dict(matieres=MATIERES, modules=FAITS), open(SORTIE / f"matieres_{q}.json", "w"), indent=0)
print("[export] fini", LOTS, round(time.time() - T0), "s", flush=True)
