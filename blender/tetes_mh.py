"""Têtes MetaHuman posées sur les corps habillés de la foule (visages inventés par Epic, écrits par `unreal/scripts/mh_foule.py` dans out/vieux_carre/mh).

Le corps garde son squelette, ses animations et ses vêtements ; sa tête et ses cheveux (matières `head` et `opacity`) sont retirés, la tête MetaHuman est
placée d'après les yeux, son cou rejoint la couture du cou d'origine, puis des yeux peints, des cils et une coiffure en cartes sont ajoutés.
Sans le dossier d'export (`disponible()` faux), la foule garde ses têtes d'origine.
"""
import json
import math
import os
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix
from mathutils.kdtree import KDTree

import visage_mh

ROOT = Path(__file__).resolve().parent.parent
MH = ROOT / "out" / "vieux_carre" / "mh"
CACHE = MH / "cache"
LOD = 2                                   # niveau de la tête : 17 000 faces avec dents et paupières, 9 000 une fois triée
CALAGE = {"Grace": ((0, -.015, 1.47), (-.0052, .027, .9775)), "Bruce": ((0, -.015, 1.83), (-.001, -.2158, .9025))}      # centre, décalage y et z, échelle
GARDE = {"head": "peau", "teeth": "dents", "eyeLeft": "oeil", "eyeRight": "oeil"}
VISAGE = True                             # faux : tête figée sur l'os « Head » (comparaisons)


def disponible():
    return (MH / "coiffures" / "fiche.json").exists() and all((MH / n / "fiche.json").exists() for n in CALAGE)


def noms():
    return sorted(p.parent.name for p in MH.glob("*/fiche.json") if p.parent.name != "coiffures")


# Personnages inventés d'Epic (MetaHuman Creator Core Data) ; Celeste et Vivian, dont l'ancienne héroïne est tirée, ne sont pas données à la foule.
FEMMES = ("Ada", "Aera", "Asha", "Etta", "Grace", "Jelena", "Lani", "Sook-ja", "Sunita", "Tuya", "Zuri")
HOMMES = ("Aoi", "Bo", "Bruce", "Cameron", "Dominic", "Isaiah", "Jorge", "Kelvin", "Lorenzo", "Mateo", "Mikel", "Omari", "Orlando", "Trey", "Victor", "Walter")
COIFFES_F = ("Hair_L_MessyClumps", "Hair_L_Straight", "Hair_M_BobBangs", "Hair_M_BobCurly", "Hair_M_BobMessy", "Hair_M_BobStraight", "Hair_S_BobLayered",
             "Hair_S_LowPonytail", "Hair_S_Pixie", "Hair_S_Updo", "Hair_S_UpdoBuns")
COIFFES_F_CREPUES = ("Hair_L_AfroCurly", "Hair_S_UpdoBraids", "Hair_M_BobCurly", "Hair_S_Coil", "Hair_S_UpdoBuns", "Hair_S_LowPonytail")
COIFFES_H = ("Hair_S_Casual", "Hair_S_Clean", "Hair_S_Messy", "Hair_S_SideSweptFringe", "Hair_S_SlickBack", "Hair_S_SweptUp",
             "Hair_S_BrushCut", "Hair_M_FauxMohawk")
COIFFES_H_CREPUES = ("Hair_S_AfroFade", "Hair_S_CurlyFade", "Hair_S_Coil", "Hair_S_BrushCut", "Hair_S_Cornrows")
COULEURS = ((.012, .009, .007), (.03, .018, .011), (.07, .04, .022), (.13, .075, .04), (.24, .15, .075), (.42, .3, .16), (.2, .06, .025), (.3, .29, .28), (.6, .59, .57))
FACES_MAX = 12500                         # triangles de cartes par coiffure


def clarte(px):
    m = (px[..., 0] > .02) & (px[..., 0] > px[..., 2] * 1.05)
    return px[m].mean(0) if m.any() else px.reshape(-1, 3).mean(0)


def peau_mh(nom):
    """Couleur linéaire moyenne des joues et du cou."""
    px = _image(MH / nom / "T_Face_Basecolor.png", 256)[..., :3] ** 2.2
    return clarte(px[60:120, 70:186])


AGES = {"Ada": 28, "Aera": 23, "Aoi": 48, "Asha": 27, "Bo": 30, "Bruce": 56, "Cameron": 28, "Dominic": 42, "Etta": 26, "Grace": 62, "Isaiah": 36, "Jelena": 27,
        "Jorge": 38, "Kelvin": 29, "Lani": 55, "Lorenzo": 58, "Mateo": 27, "Mikel": 24, "Omari": 33, "Orlando": 30, "Sook-ja": 70, "Sunita": 28, "Trey": 26,
        "Tuya": 30, "Victor": 34, "Walter": 64, "Zuri": 24}          # âge apparent, estimé sur les visages rendus sans cheveux (22/12) ; un visage ajouté plus tard : 35


def ages_corps(who):
    """Âge apparent (min, max) du corps `who`, celui que les dialogues lui donnent."""
    f = Path(__file__).resolve().parent.parent / "dialogue" / "personnages" / "apparences.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))["ages"].get(who, (20, 60))
    except (OSError, KeyError, ValueError):
        return 20, 60


def repartition():
    """Table de tools/repartition_visages.py ; vide si elle manque."""
    f = Path(__file__).resolve().parent / "tetes_repartition.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def choix(who, cle, femme, peau, rng):
    """Visage, coiffure et couleurs d'une variante, d'après la clarté de la peau du corps `peau` (couleur linéaire)."""
    L = [n for n in (FEMMES if femme else HOMMES) if n in noms()]
    lum = lambda c: float(np.dot(c, (.2126, .7152, .0722)))
    a0, a1 = ages_corps(who)
    ecart = lambda n: max(0, a0 - AGES.get(n, 35) - 4, AGES.get(n, 35) - a1 - 4)                # années hors de la tranche du corps
    L.sort(key=lambda n: abs(math.log(lum(peau_mh(n)) / max(lum(peau), .01))) + ecart(n) * .05)
    nom = rng.choice(L[:5])
    prevu = repartition().get(f"{who}|{cle}")                                              # visages répartis entre tous les passants
    nom = prevu if prevu in L else nom
    c = peau_mh(nom)
    mat = lum(c) < .13
    memes = [n for n in L if n != nom and (lum(peau_mh(n)) < .13) == mat]
    autre = rng.choice(memes) if memes else None
    coiffes = (COIFFES_F_CREPUES if mat else COIFFES_F) if femme else (COIFFES_H_CREPUES if mat else COIFFES_H)
    ans = AGES.get(nom, 35)
    gris = rng.random() + (ans - 45) * .022                                                # à 45 ans, un sur six ; à 60, un sur deux ; jamais avant 35
    teinte = COULEURS[8 if gris > 1.1 else 7 if gris > .83 and ans > 34 else rng.choice((0, 0, 0, 1)) if mat else rng.choice((1, 1, 2, 2, 3, 3, 4, 5, 6))]
    iris = (.1, .045, .015) if mat else rng.choice(((.2, .09, .03), (.16, .12, .05), (.16, .25, .34), (.2, .27, .17), (.12, .05, .02)))
    return {"nom": nom, "autre": autre, "melange": round(rng.uniform(.1, .45), 2) if autre else 0., "cheveux": rng.choice(coiffes), "teinte": teinte, "iris": iris,
            "graine": rng.randrange(6), "epais": round(rng.uniform(.75, 1.35), 1)}


def _fbx(chemin):
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(chemin), use_anim=False)
    return [o for o in bpy.data.objects if o not in avant]


def _points(me, M=None):
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3).astype(np.float64)
    if M is not None:
        M = np.array(M)
        co = co @ M[:3, :3].T + M[:3, 3]
    return co


def _pose(tmp, dest):
    """Met en place un fichier terminé ; si un autre processus lit ou vient d'écrire le même, le sien convient."""
    try:
        os.replace(tmp, dest)
    except PermissionError:
        if not dest.exists():
            raise
        tmp.unlink()


def brute(chemin, lod):
    """Tête exportée : tableaux (points du monde, faces, matière par face, UV par coin)."""
    c = CACHE / f"{chemin.stem}_{lod}.npz"
    if c.exists() and c.stat().st_mtime > chemin.stat().st_mtime:
        return dict(np.load(c, allow_pickle=True))
    obs = _fbx(chemin)
    o = next((x for x in obs if x.type == "MESH" and x.name.split(".")[0].endswith(f"LOD{lod}")), None) or next(x for x in obs if x.type == "MESH")
    me = o.data
    me.calc_loop_triangles()
    tri = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", tri)
    lo = np.empty(len(tri), np.int32); me.loop_triangles.foreach_get("loops", lo)
    mi = np.empty(len(me.loop_triangles), np.int32); me.loop_triangles.foreach_get("material_index", mi)
    uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get("uv", uv)
    res = {"p": _points(me, o.matrix_world), "f": tri.reshape(-1, 3), "m": mi, "uv": uv.reshape(-1, 2)[lo].reshape(-1, 3, 2),
           "noms": np.array([m.name if m else "" for m in me.materials])}
    CACHE.mkdir(parents=True, exist_ok=True)
    t = c.with_name(f"{c.stem}.{os.getpid()}.npz")                 # écrit à part puis renommé : plusieurs exports en parallèle, arrêts brusques
    np.savez(t, **res)
    _pose(t, c)
    for x in obs:
        bpy.data.objects.remove(x)
    return res


def morceau(b, garde):
    """Faces dont la matière commence par une clé de `garde` : (points, faces, uv, matière par face), sommets inutiles retirés."""
    nom = [next((v for k, v in garde.items() if n.startswith(k + "_")), "") for n in b["noms"]]
    part = np.array(nom, dtype=object)[b["m"]]
    ok = part != ""
    f, uv, part = b["f"][ok], b["uv"][ok], part[ok]
    u, inv = np.unique(f, return_inverse=True)
    return b["p"][u], inv.reshape(-1, 3), uv, part, u


# ------------------------------------------------------------------ géométrie
def par_uv(uv_src, uv_cible):
    """Indice du sommet cible de même UV pour chaque sommet source (toutes les têtes ont le même dépliage)."""
    t = KDTree(len(uv_cible))
    for i, q in enumerate(uv_cible):
        t.insert((q[0], q[1], 0), i)
    t.balance()
    return np.array([t.find((q[0], q[1], 0))[1] for q in uv_src])


def uv_sommet(n, f, uv):
    r = np.zeros((n, 2))
    r[f.ravel()] = uv.reshape(-1, 2)
    return r


def tete(nom, autre=None, melange=0., lod=LOD):
    """Morceaux de la tête `nom`, mêlée à `autre` (mêmes sommets : un visage de plus sans texture de plus). {partie: (points, faces, uv, matières)}."""
    b = brute(MH / nom / f"MHC_{nom}_Head.fbx", lod)
    if autre and melange:
        c = brute(MH / autre / f"MHC_{autre}_Head.fbx", lod)
        if len(c["p"]) == len(b["p"]):
            y = lambda q: morceau(q, {"eyeLeft": "o", "eyeRight": "o"})[0].mean(0)
            b = {**b, "p": b["p"] * (1 - melange) + (c["p"] - y(c) + y(b)) * melange}
    res = {k: morceau(b, {k: v})[:4] for k, v in GARDE.items() if k != "teeth"}
    res["eyelashes"] = morceau(b, {"eyelashes": "cils"})[:4]
    if VISAGE and lod == LOD:                                           # dents et langue du niveau 3, liseré humide de l'œil
        res["bord"] = visage_mh.bord_humide(b, morceau)
        d = brute(MH / nom / f"MHC_{nom}_Head.fbx", 3)
        if autre and melange:
            c = brute(MH / autre / f"MHC_{autre}_Head.fbx", 3)
            if len(c["p"]) == len(d["p"]):
                y = lambda q: morceau(q, {"eyeLeft": "o", "eyeRight": "o"})[0].mean(0)
                d = {**d, "p": d["p"] * (1 - melange) + (c["p"] - y(c) + y(d)) * melange}
        res["denture"] = visage_mh.denture(d, morceau)
    return res


def bords(me, matieres):
    """Sommets de la couture entre la tête d'origine et le reste du corps."""
    de = {}
    for p in me.polygons:
        t = p.material_index in matieres
        for e in p.edge_keys:
            de.setdefault(e, set()).add(t)
    return sorted({v for e, s in de.items() if len(s) == 2 for v in e})


def lisse(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def raccord(p, f, L, yeux_z):
    """Amène le cou `p` sur la couture `L` (points du corps) ; rend (points, faces gardées). La peau plonge un peu sous le vêtement."""
    c = np.array([L[:, 0].mean(), (L[:, 1].min() + L[:, 1].max()) / 2])
    an = lambda q: np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0])
    ra = lambda q: np.hypot(q[:, 0] - c[0], q[:, 1] - c[1])
    o = np.argsort(an(L))
    A, R, Z = an(L)[o], ra(L)[o], L[o, 2]
    per = lambda t, v: np.interp(t, np.r_[A - 2 * math.pi, A, A + 2 * math.pi], np.r_[v, v, v])
    t, r = an(p), ra(p)
    zb, rb = per(t, Z), per(t, R)
    # rayon de la tête au niveau de la couture, par secteur
    N = 48
    s = ((t + math.pi) / (2 * math.pi) * N).astype(int) % N
    rm = np.full(N, np.nan)
    for k in range(N):
        i = np.where((s == k) & (abs(p[:, 2] - zb) < .012))[0]
        if len(i):
            rm[k] = np.median(r[i])
    ok = ~np.isnan(rm)
    if not ok.any():
        raise RuntimeError("raccord : le cou ne descend pas jusqu'à la couture")
    g = (np.arange(N) + .5) / N * 2 * math.pi - math.pi
    rm = np.interp(g, np.r_[g[ok] - 2 * math.pi, g[ok], g[ok] + 2 * math.pi], np.tile(rm[ok], 3))
    rm = np.convolve(np.r_[rm[-2:], rm, rm[:2]], [.1, .2, .4, .2, .1], "valid")
    d = rb - np.interp(t, np.r_[g - 2 * math.pi, g, g + 2 * math.pi], np.tile(rm, 3))
    h = p[:, 2] - zb
    haut = np.maximum(.05, np.minimum(.11, (yeux_z - .115) - zb))        # la correction s'éteint sous la mâchoire
    w = 1 - lisse(h / haut)
    k = (r + d * w - .004 * lisse(-h / .012)) / np.maximum(r, 1e-6)
    q = p.copy()
    q[:, 0], q[:, 1] = c[0] + (p[:, 0] - c[0]) * k, c[1] + (p[:, 1] - c[1]) * k
    dehors = (np.hypot(q[:, 0] - c[0], q[:, 1] - c[1]) > rb + .007) & (h < .03)      # épaules nues sous le vêtement
    return q, (h[f] > -.014).any(1) & ~dehors[f].any(1)


def poids(p, ob, rig_prefixe, yeux_z):
    """Poids des sommets : ceux de l'ancienne peau du cou (os du visage ramenés sur la tête), la tête entière au-dessus de la mâchoire."""
    noms_ = {g.index: g.name for g in ob.vertex_groups}
    corps = ("Neck", "Spine", "Clavicle", "UpperArm")
    t = KDTree(len(ob.data.vertices))
    W = []
    for v in ob.data.vertices:
        t.insert(v.co, v.index)
        w = {}
        for g in v.groups:
            n = noms_[g.group]
            n = n if any(k in n for k in corps) else rig_prefixe + "Head"
            w[n] = w.get(n, 0) + g.weight
        W.append(w)
    t.balance()
    res = []
    for q in p:
        a = float(lisse((q[2] - (yeux_z - .16)) / .05))
        w = {}
        if a < 1:
            for _, i, d in t.find_n(q, 6):
                e = 1 / (d + .004)
                for n, x in W[i].items():
                    w[n] = w.get(n, 0) + x * e
            s = sum(w.values()) or 1
            w = {n: x / s * (1 - a) for n, x in w.items()}
        w[rig_prefixe + "Head"] = w.get(rig_prefixe + "Head", 0) + a
        res.append(w)
    return res


def objet(nom, p, f, uv, mat, groupes):
    me = bpy.data.meshes.new(nom)
    me.from_pydata([tuple(x) for x in p], [], [tuple(int(i) for i in x) for x in f])
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.reshape(-1).astype(np.float32))
    me.materials.append(mat)
    a = me.color_attributes.new("zone", "FLOAT_COLOR", "CORNER")
    a.data.foreach_set("color", np.tile(np.array((0, 0, .5, 1), np.float32), len(me.loops)))
    me.color_attributes.active_color = a
    me.shade_smooth()
    ob = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(ob)
    par = {}
    if isinstance(groupes, str):
        par[groupes] = [(i, 1.) for i in range(len(p))]
    else:
        for i, w in enumerate(groupes):
            for n, x in w.items():
                if x > .004:
                    par.setdefault(n, []).append((i, x))
    for n, L in par.items():
        g = ob.vertex_groups.new(name=n)
        for i, x in L:
            g.add([i], x, "REPLACE")
    return ob


def uv_cils(p, f):
    """UV de 0 à 1 sur chaque petite carte de cils, racine (contre la paupière, donc vers l'arrière) en bas."""
    par = np.arange(len(p))
    while True:                                                         # cartes : morceaux de maillage séparés
        m = par[f].min(1)
        q = par.copy()
        for k in range(3):
            np.minimum.at(q, f[:, k], m)
        if (q == par).all():
            break
        par = q
    uv = np.zeros((len(p), 2))
    for c in np.unique(par[f]):
        i = np.where(par == c)[0]
        x = p[i] - p[i].mean(0)
        _, _, V = np.linalg.svd(x, full_matrices=False)
        # la longueur du cil suit l'axe qui avance le plus ; la largeur suit l'autre
        a, b = x @ V[0], x @ V[1]
        if abs(V[1][1]) * np.ptp(b) > abs(V[0][1]) * np.ptp(a):
            a, b = b, a
        if np.corrcoef(a, x[:, 1])[0, 1] > 0:
            a = -a
        uv[i, 0], uv[i, 1] = (b - b.min()) / (np.ptp(b) + 1e-9), (a - a.min()) / (np.ptp(a) + 1e-9)
    return uv[f]


# ------------------------------------------------------------------ matières
def matiere(nom, couleur=None, relief=None, alpha=False, teinte=(1, 1, 1), rug=.5):
    m = bpy.data.materials.get(nom)
    if m:
        return m
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rug
    if couleur:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(couleur), check_existing=True)
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs[0].default_value, mx.inputs[7].default_value = 1, (*teinte, 1)
        nt.links.new(t.outputs[0], mx.inputs[6]); nt.links.new(mx.outputs[2], b.inputs["Base Color"])
        if alpha:
            nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
            m.surface_render_method = "DITHERED"
    else:
        b.inputs["Base Color"].default_value = (*teinte, 1)
    if relief:
        t, n = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeNormalMap")
        t.image = bpy.data.images.load(str(relief), check_existing=True)
        t.image.colorspace_settings.name = "Non-Color"
        nt.links.new(t.outputs[0], n.inputs["Color"]); nt.links.new(n.outputs[0], b.inputs["Normal"])
    return m


def fiche_matiere(m):
    """Ce que foule.py doit savoir d'une matière M_MH_* : genre, images, couleur."""
    n = m.name
    d = {"genre": "peau" if "_peau_" in n else "poils" if "_poils_" in n else "cils" if "cils" in n else "oeil"}
    for t in m.node_tree.nodes:
        if t.type == "TEX_IMAGE":
            d["relief" if t.image.colorspace_settings.name == "Non-Color" else "couleur"] = Path(bpy.path.abspath(t.image.filepath)).resolve().relative_to(MH).as_posix()
        elif t.type == "MIX":
            d["teinte"] = [round(x, 4) for x in t.inputs[7].default_value[:3]]
    return d


def coiffe(nom, T, pose, os_tete, teinte, lod=2, sous=None):
    """Coiffure en cartes posée sur la tête `T` ; `sous` : hauteur au-dessus de laquelle les cartes sont ôtées (chapeau)."""
    P, F, U = cartes(nom, lod)
    q = pose(vers_tete(P, T))
    if sous is not None:
        k = (q[F][:, :, 2] < sous).all(1)
        F, U = F[k], U[k]
        u, inv = np.unique(F, return_inverse=True)
        q, F = q[u], inv.reshape(-1, 3)
    return objet(f"cheveux_{nom}", q, F, U, matiere(f"M_MH_poils_{nom[5:]}_" + "%02x%02x%02x" % tuple(int(255 * c ** .5) for c in teinte), texture_cheveux(nom), alpha=True, teinte=teinte, rug=.4), os_tete)


def greffe(mesh, rig, folder, nom, partie, autre=None, melange=0., cheveux=None, teinte=(.05, .03, .02), iris=(.16, .08, .03), graine=0, epais=1., sous=None, femme=False):
    """Remplace la tête du passant `mesh` (repère du monde, lié à `rig`) par la tête `nom`. Rend (objets ajoutés, transformation MetaHuman -> passant)."""
    from bmesh import new as bm_new, ops
    me = mesh.data
    noms_ = [partie(m, folder) for m in me.materials]
    H = {i for i, n in enumerate(noms_) if n == "head"}
    pre = next(b.name for b in rig.data.bones if b.name.endswith("Head"))[:-4]
    P = _points(me)
    L = P[bords(me, H | {i for i, n in enumerate(noms_) if n == "opacity"})]
    os_ = {k: np.array(rig.data.bones[pre + k].head_local) for k in ("LEye", "REye")}
    yeux = (os_["LEye"] + os_["REye"]) / 2
    T = tete(nom, autre, melange)
    eg, ed = T["eyeLeft"][0], T["eyeRight"][0]
    cm = np.array([0, (eg[:, 1].min() + ed[:, 1].min()) / 2, (eg[:, 2].mean() + ed[:, 2].mean()) / 2])
    s = float(np.clip(abs(os_["LEye"][0] - os_["REye"][0]) / abs(eg[:, 0].mean() - ed[:, 0].mean()), .98, 1.06))
    pose = lambda q: (q - cm) * s + np.array([yeux[0], yeux[1] - .006, yeux[2]])
    p, f, uv, _ = T["head"]
    p, garde = raccord(pose(p), f, L, yeux[2])
    f, uv = f[garde], uv[garde]
    u, inv = np.unique(f, return_inverse=True)
    p, f = p[u], inv.reshape(-1, 3)
    d = MH / nom
    homme = not femme
    q3 = "%02x%02x%02x" % tuple(int(255 * c ** .5) for c in teinte)
    peau = f"{nom}_{graine}{int(epais * 10)}_{(cheveux or 'nu').replace('Hair_', '')}_{q3}"
    peau = peinture(nom, cheveux, np.minimum(np.array(teinte) * .45, (.09, .07, .055)), MH / "textures" / f"T_MH_{peau}{'_b' if VISAGE else ''}.jpg", graine, epais, homme)
    W = poids(p, mesh, pre, yeux[2])
    if VISAGE:                                                          # paupières, mâchoire, lèvres, joues, sourcils
        F = visage_mh.masque(T)
        visage_mh.applique(F[u], W, pre)
    obs = [objet(f"tete_{nom}", p, f, uv, matiere("M_MH_peau_" + peau.stem[5:], peau, d / "T_Face_Normal.png", rug=.48), W)]
    m_oeil = matiere("M_MH_oeil_%02x%02x%02x" % tuple(int(255 * c) for c in iris), oeil(iris, MH / "textures" / ("T_MH_oeil%s_%02x%02x%02x.png" % ("2" if VISAGE else "", *(int(255 * c) for c in iris)))), rug=.08)
    for k, o in (("eyeLeft", "LEye"), ("eyeRight", "REye")):
        q, g, v, _ = T[k]
        obs.append(objet(k, pose(q), g, v, m_oeil, pre + o))
    if T.get("denture"):
        q, g, v, bas = T["denture"]
        obs.append(objet("dents", pose(q), g, v, m_oeil, [{pre + ("MJaw" if b else "Head"): 1.} for b in bas]))
    if T.get("bord"):
        q, g, v, _ = T["bord"]
        obs.append(objet("bord", pose(q), g, v, m_oeil, visage_mh.suit_bord(q, g, T, F, pre)))
    q, g, _, _ = T["eyelashes"]
    if len(g):
        obs.append(objet("cils", pose(q), g, uv_cils(q, g), matiere("M_MH_cils", cils(MH / "textures" / "T_MH_cils.png"), alpha=True, teinte=(.03, .02, .015)), visage_mh.suit_bord(q, g, T, F, pre) if VISAGE else pre + "Head"))
    if cheveux:
        obs.append(coiffe(cheveux, T, pose, pre + "Head", teinte, sous=sous and p[:, 2].max() - sous))
    b = bm_new()
    b.from_mesh(me)
    ote = H | {i for i, n in enumerate(noms_) if n == "opacity"}
    ops.delete(b, geom=[x for x in b.faces if x.material_index in ote], context="FACES")
    b.to_mesh(me)
    b.free()
    for i in sorted(ote, reverse=True):
        me.materials.pop(index=i)
    for o in obs:
        o.data.uv_layers[0].name = me.uv_layers[0].name                  # `join` réunit les UV de même nom
    return obs, pose


# ------------------------------------------------------------------ poils : cartes de cheveux, sourcils et barbes peints dans la peau
def _image(chemin, taille, mode=None):
    """Image réduite en tableau (h, l, canaux), lignes de bas en haut comme les UV."""
    c = CACHE / f"{chemin.parent.name}_{chemin.stem}_{taille}.npy"
    if c.exists() and c.stat().st_mtime > chemin.stat().st_mtime:
        return np.load(c)
    im = bpy.data.images.load(str(chemin), check_existing=False)
    im.colorspace_settings.name = "Non-Color"
    n = im.size[0]
    px = np.empty(n * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(px)
    px = px.reshape(im.size[1], n, 4)
    k = n // taille
    if k > 1:
        px = px.reshape(taille, k, taille, k, 4).mean((1, 3))
    bpy.data.images.remove(im)
    CACHE.mkdir(parents=True, exist_ok=True)
    t = c.with_name(f"{c.stem}.{os.getpid()}.npy")
    np.save(t, px)
    _pose(t, c)
    return px


def _ecrit(chemin, px, qualite=None):
    """Écrit un tableau (h, l, 3 ou 4) en PNG, ou en JPEG si l'extension le demande."""
    h, l, c = px.shape
    im = bpy.data.images.new(chemin.stem, l, h, alpha=c == 4)
    im.colorspace_settings.name = "sRGB"
    q = np.ones((h, l, 4), np.float32)
    q[..., :c] = np.clip(px, 0, 1)
    im.alpha_mode = "CHANNEL_PACKED"
    im.pixels.foreach_set(q.ravel())
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_name(f"{chemin.stem}.{os.getpid()}{chemin.suffix}")
    im.filepath_raw, im.file_format = str(tmp), "JPEG" if chemin.suffix == ".jpg" else "PNG"
    im.save(quality=95) if chemin.suffix == ".jpg" else im.save()
    bpy.data.images.remove(im)
    _pose(tmp, chemin)


def fiche_coiffures():
    return json.loads((MH / "coiffures" / "fiche.json").read_text(encoding="utf-8"))


def cartes(nom, lod):
    """Toutes les cartes d'une coiffure au niveau `lod` (ou le plus proche écrit) : (points, faces, uv)."""
    if lod < 3:
        r = _cartes(nom, lod)
        return r if len(r[1]) <= FACES_MAX else _cartes(nom, 3)
    return _cartes(nom, lod)


def _cartes(nom, lod):
    L = [e for e in fiche_coiffures()[nom] if e["maillage"] and (MH / "coiffures" / nom / f"{e['maillage']}.fbx").exists()]
    P, F, U, n = [], [], [], 0
    for g in sorted({e["groupe"] for e in L}):
        e = min((x for x in L if x["groupe"] == g), key=lambda x: abs(x["lod"] - lod))
        b = brute(MH / "coiffures" / nom / f"{e['maillage']}.fbx", 0)
        P.append(b["p"]); F.append(b["f"] + n); U.append(b["uv"])
        n += len(b["p"])
    return np.concatenate(P), np.concatenate(F), np.concatenate(U)


def attributs(nom, taille=1024):
    e = next(x for x in fiche_coiffures()[nom] if x["textures"])
    return _image(MH / "coiffures" / nom / f"{e['textures']['1']}.png", taille), _image(MH / "coiffures" / nom / f"{e['textures']['0']}.png", 512)


def texture_cheveux(nom, taille=1024):
    """Texture des cartes : clarté des mèches (profondeur, graine, racine) en RVB, couverture en alpha. La couleur vient du matériau."""
    dst = MH / "textures" / f"T_MH_{nom}.png"
    if not dst.exists():
        a, t = attributs(nom, taille)
        k = taille // 512
        u = np.repeat(np.repeat(t[..., 3], k, 0), k, 1)               # position le long de la mèche : racines sombres
        v = (.42 + .5 * a[..., 1] + .34 * (a[..., 2] - .5)) * (.55 + .45 * lisse(u / .3))
        c = np.clip(a[..., 0] * 1.35, 0, 1)
        _ecrit(dst, np.dstack([v, v, v, c]).astype(np.float32))
    return dst


def reference(homme):
    """Peau de la tête sur laquelle Epic a posé ses coiffures : une par sexe, retrouvée en calant le crâne de Grace (ou Bruce) sous les coiffures rases."""
    nom = "Bruce" if homme else "Grace"
    r, f, uv, _, _ = morceau(brute(MH / nom / f"MHC_{nom}_Head.fbx", LOD), {"head": "p"})
    c, (dy, dz, s) = CALAGE[nom]
    c = np.array(c)
    return (r - c) * s + c + np.array([0, dy, dz]), f, uv


def vers_tete(p, T):
    """Points définis sur la tête de référence (coiffures) portés sur la tête `T` : déplacement des points de peau voisins."""
    r, f, uv = reference(p[:, 2].max() > 1.7)
    a = uv_sommet(len(r), f, uv)
    q, g, v, _ = T["head"]
    d = q[par_uv(a, uv_sommet(len(q), g, v))] - r
    i = np.where(r[:, 2] > r[:, 2].max() - .32)[0]
    t = KDTree(len(i))
    for k in i:
        t.insert(r[k], int(k))
    t.balance()
    res = np.empty_like(p)
    for n, x in enumerate(p):
        L = t.find_n(x, 10)
        w = np.array([1 / (e + .003) ** 2 for _, _, e in L])
        res[n] = x + (d[[j for _, j, _ in L]] * w[:, None]).sum(0) / w.sum()
    return res


def peinture(nom, coiffure, couleur, dst, graine=0, epais=1., homme=False, taille=2048):
    """Peau de la tête `nom` avec ses sourcils et les racines de sa coiffure peints ; chaque point couvert d'une carte de cheveux est reporté sur
    la peau la plus proche de la tête de référence, dans ses UV."""
    if dst.exists():
        return dst
    from mathutils.bvhtree import BVHTree
    poils = [(coiffure, .8, .007)] if coiffure else []
    r, f, uv = reference(bool(coiffure) and cartes(coiffure, 2)[0][:, 2].max() > 1.7)
    arbre = BVHTree.FromPolygons([tuple(x) for x in r], [tuple(int(i) for i in x) for x in f])
    rng = np.random.default_rng(7)
    m = sourcils(taille, graine, epais, homme)
    for c, force, loin in poils:
        P, F, U = _cartes(c, 1)
        A, _ = attributs(c)
        T = P[F]
        aire = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
        n = 120000
        k = rng.choice(len(F), n, p=aire / aire.sum())
        b = rng.random((n, 2)); s = b.sum(1) > 1; b[s] = 1 - b[s]
        w = np.c_[1 - b.sum(1), b]
        q, a = (T[k] * w[:, :, None]).sum(1), (U[k] * w[:, :, None]).sum(1)
        N = A.shape[0]
        al = A[np.clip((a[:, 1] % 1 * N).astype(int), 0, N - 1), np.clip((a[:, 0] % 1 * N).astype(int), 0, N - 1), 0]
        q = q[al > .35]
        lu, lv = [], []
        for x in q:
            h, _, i, e = arbre.find_nearest(x, loin)
            if h is None:
                continue
            A0, B0, C0 = r[f[i]]
            v0, v1, v2 = B0 - A0, C0 - A0, np.array(h) - A0
            d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1
            z = d00 * d11 - d01 * d01 + 1e-18
            b1, b2 = (d11 * d20 - d01 * d21) / z, (d00 * d21 - d01 * d20) / z
            t = uv[i][0] * (1 - b1 - b2) + uv[i][1] * b1 + uv[i][2] * b2
            lu.append(t[0]); lv.append(t[1])
        if not lu:
            continue
        g = np.zeros_like(m)
        np.add.at(g, (np.clip((np.array(lv) * taille).astype(int), 0, taille - 1), np.clip((np.array(lu) * taille).astype(int), 0, taille - 1)), 1.)
        for ax in (0, 1, 0, 1):                                        # étale chaque point sur un poil de peau
            g = (np.roll(g, 1, ax) + 2 * g + np.roll(g, -1, ax)) / 2
        m = np.maximum(m, np.clip(g / 1.2, 0, 1) * force)
    px = _image(MH / nom / "T_Face_Basecolor.png", taille)[..., :3].copy()
    c = np.array(couleur) ** (1 / 2.2)
    px += (c - px) * m[..., None]
    if VISAGE:                                                          # la bouche s'ouvre sur du sombre
        px = visage_mh.assombrit(px, tete(nom))
    _ecrit(dst, px.astype(np.float32))
    return dst


def cils(dst, taille=256):
    """Cinq cils effilés par carte (alpha)."""
    if not dst.exists():
        rng = np.random.default_rng(5)
        v, u = (np.mgrid[0:taille, 0:taille] + .5) / taille
        a = np.zeros((taille, taille), np.float32)
        for k in range(5):
            x0, L, e = .1 + .2 * k + rng.uniform(-.05, .05), rng.uniform(.6, 1.), rng.uniform(-.12, .12)
            larg = .035 * np.clip(1 - v / L, 0, 1) ** .6
            a = np.maximum(a, np.clip((larg - abs(u - x0 - e * v * v)) * taille / 2, 0, 1))
        _ecrit(dst, np.dstack([np.ones((taille, taille, 3), np.float32), a]).astype(np.float32))
    return dst


def sourcils(taille, graine, epais, homme):
    """Masque des sourcils, poil par poil, dans les UV communes à toutes les têtes."""
    rng = np.random.default_rng(graine)
    m = np.zeros((taille, taille), np.float32)
    arc, haut = rng.uniform(.6, 1.2), rng.uniform(-.004, .004)
    n = int((420 if homme else 300) * epais)
    for cote in (-1, 1):
        for _ in range(n):
            t = rng.beta(1.1, 1.25)
            x = .5 + cote * (.056 + .136 * t)
            y = .676 + haut + arc * .022 * math.sin(math.pi * min(t / 1.3, 1)) - .016 * max(0, t - .72) / .28
            e = (.0085 if homme else .0065) * epais ** .5 * (1 - .75 * max(0, t - .3) / .7) * (.55 + .45 * min(1, t / .12))
            y += rng.normal(0, .5) * e
            an = math.radians(rng.normal(78 - 78 * min(1, t / .38) - 22 * max(0, t - .6), 12))
            L = rng.uniform(.010, .018) * (1 - .35 * t)
            for k in np.linspace(0, 1, 30):
                a = an - .5 * k
                X, Y = (x + cote * L * k * math.cos(a)) * taille, (y + L * k * math.sin(a)) * taille
                i, j = int(X), int(Y)
                fx, fy = X - i, Y - j
                z = .95 * (1 - .6 * k)
                for di, dj, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
                    m[j + dj, i + di] = max(m[j + dj, i + di], z * w ** .5)
    return m


def oeil(couleur, dst, taille=512):
    """Œil peint : blanc veiné, iris rayonné cerné de sombre, pupille. UV exportées : iris au centre, rayon 0,165."""
    if dst.exists():
        return dst
    rng = np.random.default_rng(3)
    y, x = (np.mgrid[0:taille, 0:taille] + .5) / taille - .5
    r, a = np.hypot(x, y), np.arctan2(y, x)
    fib = sum(rng.uniform(.4, 1) * np.sin(a * k + rng.uniform(0, 6.3) + 6 * np.sin(r * 40 + k)) for k in (23, 37, 53, 71, 97)) / 5
    blanc = np.stack([np.full_like(r, .77), .72 - .14 * lisse((r - .22) / .25), .68 - .16 * lisse((r - .22) / .25)], -1)
    veine = np.clip(np.sin(a * 9 + 5 * np.sin(r * 23) + 3 * np.sin(a * 4 + r * 31)) - .975, 0, 1) * 40 * lisse((r - .24) / .12)
    blanc[..., 1] -= .1 * veine; blanc[..., 2] -= .1 * veine
    R = .165
    iris = np.array(couleur)[None, None] * (1 + .5 * fib[..., None]) * (.75 + .55 * np.exp(-((r / R - .45) / .16) ** 2))[..., None]
    iris *= (1 - .8 * lisse((r / R - .78) / .22))[..., None]
    iris *= lisse((r / R - .34) / .07)[..., None]
    w = lisse((r - R * .97) / (R * .1))[..., None]
    if VISAGE:                                                          # iris plus clair au bas (la cornée y concentre la lumière), petit reflet du ciel
        clair = lisse((max(couleur) - .16) / .12)
        iris = iris * (1 - .3 * clair) + iris.mean(-1, keepdims=True) * .3 * clair                     # yeux clairs : gris bleu, pas bleu vif
        iris = iris * ((1.25 - .3 * clair) * (1 + .36 * lisse((-y / R + .1) / .8) * lisse((r / R - .3) / .1)))[..., None]
    px = iris * (1 - w) + blanc * w
    if VISAGE:
        c = .62 * np.exp(-(((x + .052) / .020) ** 2 + ((y - .062) / .026) ** 2) ** 1.6)[..., None]
        px = px + (np.array((.86, .92, 1.)) - px) * c
    _ecrit(dst, (visage_mh.pastilles(px) if VISAGE else px).astype(np.float32))
    return dst
