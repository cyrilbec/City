"""Modèles des zones naturelles (Blender) : herbes, fleurs, buissons, arbres, chêne aux papillons, clôtures, buttes...
Tout est calculé, graine fixe par nom ; une couleur par sommet (« Col ») et un petit nombre de matières (feuille, écorce,
bois, pierre, terre, aile). Appelé par nature/rendu.py ; chaque modèle a son axe z, pivot au sol, x vers l'avant.

    build(nom, fiche) -> (objet, objet lointain ou None, {points utiles})
"""
import math
import zlib
from pathlib import Path

import bpy
import numpy as np

import ramure

RACINE = Path(__file__).resolve().parents[2]
ASSETS = RACINE / "assets"


def rngd(nom):
    return np.random.default_rng(zlib.crc32(nom.encode()))


def lin(r, v, b):
    return np.array((r, v, b), float)


# ------------------------------------------------------------------ constructeur de maillage
class M:
    def __init__(s):
        s.v, s.c, s.f, s.m, s.uv, s.n = [], [], [], [], [], 0

    def ajoute(s, v, f, c, mat=0, uv=None):
        v = np.asarray(v, float).reshape(-1, 3)
        c = np.asarray(c, float)
        c = np.broadcast_to(c, v.shape) if c.ndim == 1 else c
        uv = np.zeros((len(v), 2)) if uv is None else np.asarray(uv, float)
        s.v.append(v)
        s.c.append(np.array(c))
        for q in f:
            s.f.append([i + s.n for i in q])
            s.m.append(mat)
            s.uv.extend(uv[list(q)])
        s.n += len(v)

    def tube(s, P, R, cotes, c, mat=0, tuile=1.0, bosse=None):
        """Tube le long de P, rayons R ; couleur unie ou une par anneau."""
        P = np.asarray(P, float)
        k = len(P)
        R = np.asarray(R, float)
        if R.ndim == 1:
            R = np.repeat(R[:, None], cotes, 1)
        if bosse is not None:
            R = R * bosse
        T = np.gradient(P, axis=0)
        T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
        h = np.array([1.0, 0, 0]) if abs(T[0][0]) < 0.8 else np.array([0, 1.0, 0])
        a = np.linspace(0, 2 * np.pi, cotes, endpoint=False)
        V, UV, L = [], [], 0.0
        tours = max(1, round(2 * np.pi * float(R[0].mean()) / tuile))
        for i in range(k):
            u = h - T[i] * (h @ T[i])
            u /= np.linalg.norm(u) + 1e-9
            h, w = u, np.cross(T[i], u)
            V.append(P[i] + R[i][:, None] * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * w))
            L += np.linalg.norm(P[i] - P[i - 1]) if i else 0
            UV += [(tours * j / cotes, L / tuile) for j in range(cotes)]
        base = s.n
        V = np.concatenate(V)
        c = np.asarray(c, float)
        s.v.append(V)
        s.c.append(np.repeat(c, cotes, 0) if c.ndim == 2 else np.broadcast_to(c, V.shape).copy())
        for i in range(k - 1):
            for j in range(cotes):
                j1 = (j + 1) % cotes
                s.f.append([base + i * cotes + j, base + i * cotes + j1, base + (i + 1) * cotes + j1, base + (i + 1) * cotes + j])
                s.m.append(mat)
                a0, a1 = UV[i * cotes + j], UV[(i + 1) * cotes + j]
                du = tours / cotes
                s.uv += [a0, (a0[0] + du, a0[1]), (a1[0] + du, a1[1]), a1]
        s.n += k * cotes

    def lame(s, o, d, haut, penche, largeur, c0, c1, rng, seg=3, mat=0, tors=0.0):
        """Brin courbe : part de o, monte, se couche vers d ; pointe effilée."""
        d = np.array((d[0], d[1], 0.0))
        d /= np.linalg.norm(d) + 1e-9
        w = np.array((-d[1], d[0], 0.0))
        V, C = [], []
        for i in range(seg):
            q = i / seg
            p = o + d * penche * haut * q ** 1.9 + np.array((0, 0, haut * q * (1 - 0.3 * penche * q * q)))
            lw = largeur * (1 - q * 0.75)
            wi = w * math.cos(tors * q) + d * math.sin(tors * q)
            V += [p - wi * lw, p + wi * lw]
            C += [c0 + (c1 - c0) * q] * 2
        V.append(o + d * penche * haut + np.array((0, 0, haut * (1 - 0.3 * penche))))
        C.append(c1)
        F = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(seg - 1)] + [(2 * seg - 2, 2 * seg - 1, 2 * seg)]
        s.ajoute(V, F, np.array(C), mat)

    def feuille(s, o, d, n, L, w, c, mat=0, creux=0.12):
        """Feuille en amande (6 triangles)."""
        d = d / (np.linalg.norm(d) + 1e-9)
        t = np.cross(d, n)
        t /= np.linalg.norm(t) + 1e-9
        n = np.cross(t, d)
        V = [o, o + d * L * 0.3 + t * w, o + d * L * 0.7 + t * w * 0.82, o + d * L, o + d * L * 0.7 - t * w * 0.82,
             o + d * L * 0.3 - t * w, o + d * L * 0.5 - n * w * creux * 4]
        s.ajoute(V, [(0, 1, 6), (1, 2, 6), (2, 3, 6), (3, 4, 6), (4, 5, 6), (5, 0, 6)], c, mat)

    def objet(s, nom, mats, lisse=True):
        me = bpy.data.meshes.new(nom)
        me.from_pydata(np.concatenate(s.v).tolist(), [], s.f)
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", np.asarray(s.m, np.int32))
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(s.uv, np.float32).ravel())
        col = np.ones((s.n, 4), np.float32)
        col[:, :3] = np.concatenate(s.c)
        me.color_attributes.new("Col", "FLOAT_COLOR", "POINT").data.foreach_set("color", col.ravel())
        if lisse:
            me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
        me.update()
        return bpy.data.objects.new(nom, me)


def triangles(ob):
    """Triangles affichés : le maillage et ses rameaux copiés."""
    return sum(len(p.vertices) - 2 for p in ob.data.polygons) + int(ob.get("tris_rameaux", 0))


# ------------------------------------------------------------------ matières
MATS = {}
BRUME = dict(couleur=(0.27, 0.39, 0.60), debut=400.0, fin=7000.0, maxi=0.48)


def brume(t, sortie_shader):
    """Perspective aérienne : loin, tout tire vers le bleu pâle du ciel."""
    cam = t.nodes.new("ShaderNodeCameraData")
    r = t.nodes.new("ShaderNodeMapRange")
    r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = BRUME["debut"], BRUME["fin"]
    r.inputs["To Max"].default_value = BRUME["maxi"]
    t.links.new(cam.outputs["View Distance"], r.inputs["Value"])
    lp = t.nodes.new("ShaderNodeLightPath")
    fois = t.nodes.new("ShaderNodeMath")
    fois.operation = "MULTIPLY"
    t.links.new(r.outputs[0], fois.inputs[0])
    t.links.new(lp.outputs["Is Camera Ray"], fois.inputs[1])
    e = t.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*BRUME["couleur"], 1)
    e.inputs["Strength"].default_value = 0.9
    mx = t.nodes.new("ShaderNodeMixShader")
    t.links.new(fois.outputs[0], mx.inputs[0])
    t.links.new(sortie_shader, mx.inputs[1])
    t.links.new(e.outputs[0], mx.inputs[2])
    t.links.new(mx.outputs[0], t.nodes["Material Output"].inputs["Surface"])


def _neuf(nom):
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    return m, m.node_tree, m.node_tree.nodes["Principled BSDF"]


def _attr(t, nom="Col"):
    a = t.nodes.new("ShaderNodeAttribute")
    a.attribute_name = nom
    return a.outputs["Color"]


def _mel(t, f, a, b, mode="MIX"):
    n = t.nodes.new("ShaderNodeMix")
    n.data_type, n.blend_type = "RGBA", mode
    for cle, v in (("Factor", f), ("A", a), ("B", b)):
        e = [x for x in n.inputs if x.name == cle and (x.type == "RGBA" or cle == "Factor")][0]
        if isinstance(v, (int, float)):
            e.default_value = v
        elif isinstance(v, tuple):
            e.default_value = (*v, 1)[:4]
        else:
            t.links.new(v, e)
    return [o for o in n.outputs if o.type == "RGBA"][0]


def _image(t, chemin, couleur, vec=None):
    n = t.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(str(chemin), check_existing=True)
    n.image.colorspace_settings.name = "sRGB" if couleur else "Non-Color"
    if vec is not None:
        t.links.new(vec, n.inputs["Vector"])
    return n.outputs["Color"]


def vegetal(nom, translu, rug=0.55, spec=0.25, var=0.22):
    """Feuille ou pétale : couleur du sommet, un peu différente d'une copie à l'autre, la lumière traverse."""
    m, t, b = _neuf(nom)
    info = t.nodes.new("ShaderNodeObjectInfo")
    r = t.nodes.new("ShaderNodeMapRange")
    r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = 1 - var, 1 + var
    t.links.new(info.outputs["Random"], r.inputs["Value"])
    hsv = t.nodes.new("ShaderNodeHueSaturation")
    t.links.new(_attr(t), hsv.inputs["Color"])
    t.links.new(r.outputs[0], hsv.inputs["Value"])
    c = hsv.outputs["Color"]
    t.links.new(c, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rug
    b.inputs["Specular IOR Level"].default_value = spec
    tr = t.nodes.new("ShaderNodeBsdfTranslucent")
    t.links.new(_mel(t, 1.0, c, (1.45, 1.6, 0.8), "MULTIPLY"), tr.inputs["Color"])
    mx = t.nodes.new("ShaderNodeMixShader")
    mx.inputs[0].default_value = translu
    t.links.new(b.outputs[0], mx.inputs[1])
    t.links.new(tr.outputs[0], mx.inputs[2])
    brume(t, mx.outputs[0])
    return m


def scanne(nom, dossier, teinte=None, force=0.0, rug=0.9, zoom=1.0, relief=1.0):
    """Matière photographiée (UV), teintée par la couleur du sommet."""
    m, t, b = _neuf(nom)
    u = t.nodes.new("ShaderNodeUVMap")
    mp = t.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (zoom, zoom, zoom)
    t.links.new(u.outputs["UV"], mp.inputs[0])
    c = _image(t, dossier / "diff.jpg", True, mp.outputs[0])
    c = _mel(t, 1.0, c, _attr(t), "MULTIPLY")
    t.links.new(c, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rug
    b.inputs["Specular IOR Level"].default_value = 0.2
    n = t.nodes.new("ShaderNodeNormalMap")
    n.inputs["Strength"].default_value = relief
    s, comb = t.nodes.new("ShaderNodeSeparateColor"), t.nodes.new("ShaderNodeCombineColor")
    t.links.new(_image(t, dossier / "nor_dx.jpg", False, mp.outputs[0]), s.inputs[0])
    inv = t.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    t.links.new(s.outputs[1], inv.inputs[1])
    t.links.new(s.outputs[0], comb.inputs[0]), t.links.new(inv.outputs[0], comb.inputs[1]), t.links.new(s.outputs[2], comb.inputs[2])
    t.links.new(comb.outputs[0], n.inputs["Color"])
    t.links.new(n.outputs[0], b.inputs["Normal"])
    brume(t, b.outputs[0])
    return m


def granuleux(nom, ech, relief):
    """Terre, pierre : la couleur du sommet, mouchetée et bosselée."""
    m, t, b = _neuf(nom)
    geo = t.nodes.new("ShaderNodeNewGeometry")
    n = t.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = ech, 4.0
    t.links.new(geo.outputs["Position"], n.inputs["Vector"])
    r = t.nodes.new("ShaderNodeMapRange")
    r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = 0.32, 0.68
    r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = 0.55, 1.45
    t.links.new(n.outputs["Fac"], r.inputs["Value"])
    hsv = t.nodes.new("ShaderNodeHueSaturation")
    t.links.new(_attr(t), hsv.inputs["Color"])
    t.links.new(r.outputs[0], hsv.inputs["Value"])
    t.links.new(hsv.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.95
    b.inputs["Specular IOR Level"].default_value = 0.1
    bu = t.nodes.new("ShaderNodeBump")
    bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = 1.0, relief
    t.links.new(n.outputs["Fac"], bu.inputs["Height"])
    t.links.new(bu.outputs[0], b.inputs["Normal"])
    brume(t, b.outputs[0])
    return m


def projete(nom, dossier, moyenne, tailles, force, bosse, rug=0.92, lamines=0.0):
    """Roche, sable : la couleur du sommet, modulée par une photo projetée selon les trois axes (sans UV), à deux échelles.
    lamines : fins lits horizontaux du grès (force), en couleur et en relief."""
    m, t, b = _neuf(nom)
    pos = t.nodes.new("ShaderNodeNewGeometry").outputs["Position"]

    def photo(fichier, taille, couleur):
        mp = t.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / taille,) * 3
        t.links.new(pos, mp.inputs[0])
        n = t.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(str(dossier / fichier), check_existing=True)
        n.image.colorspace_settings.name = "sRGB" if couleur else "Non-Color"
        n.projection, n.projection_blend = "BOX", 0.35
        t.links.new(mp.outputs[0], n.inputs["Vector"])
        return n.outputs["Color"]

    c = _attr(t)
    for k, taille in enumerate(tailles):
        lum = t.nodes.new("ShaderNodeRGBToBW")
        t.links.new(photo("diff.jpg", taille, True), lum.inputs[0])
        d = t.nodes.new("ShaderNodeMath")
        d.operation = "DIVIDE"
        t.links.new(lum.outputs[0], d.inputs[0])
        d.inputs[1].default_value = moyenne
        c = _mel(t, force[k], c, _mel(t, 1.0, c, d.outputs[0], "MULTIPLY"))
    normale = None
    if lamines:
        mp = t.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (0.30, 0.30, 11.0)
        t.links.new(pos, mp.inputs[0])
        n = t.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 1.0, 3.0
        t.links.new(mp.outputs[0], n.inputs["Vector"])
        r = t.nodes.new("ShaderNodeMapRange")
        r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = 0.35, 0.65
        r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = 1 - 0.30 * lamines, 1 + 0.18 * lamines
        t.links.new(n.outputs["Fac"], r.inputs["Value"])
        c = _mel(t, 1.0, c, r.outputs[0], "MULTIPLY")
        bu = t.nodes.new("ShaderNodeBump")
        bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = 1.0, 0.035 * lamines
        t.links.new(n.outputs["Fac"], bu.inputs["Height"])
        normale = bu.outputs[0]
    t.links.new(c, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rug
    b.inputs["Specular IOR Level"].default_value = 0.15
    for k, taille in enumerate(tailles):
        bu = t.nodes.new("ShaderNodeBump")
        bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = 1.0, bosse[k]
        t.links.new(photo("disp.jpg", taille, False), bu.inputs["Height"])
        if normale is not None:
            t.links.new(normale, bu.inputs["Normal"])
        normale = bu.outputs[0]
    t.links.new(normale, b.inputs["Normal"])
    brume(t, b.outputs[0])
    return m


def mats():
    if MATS:
        return MATS
    MATS["feuille"] = vegetal("nat_feuille", 0.42)
    MATS["petale"] = vegetal("nat_petale", 0.28, 0.6, 0.15, 0.10)
    MATS["aile"] = vegetal("nat_aile", 0.35, 0.5, 0.2, 0.06)
    MATS["mat"] = vegetal("nat_mat", 0.0, 0.85, 0.1, 0.15)
    MATS["terre"] = granuleux("nat_terre", 26.0, 0.015)
    MATS["chene"] = vegetal("nat_feuille_chene", 0.30, 0.62, 0.22, 0.20)
    MATS["ecorce_chene"] = ramure.mat_ecorce(__import__(__name__))
    MATS["ecorce"] = scanne("nat_ecorce", ASSETS / "montagne" / "textures" / "bark_brown_02", zoom=1.0, relief=1.6)
    MATS["bois"] = scanne("nat_bois_gris", ASSETS / "montagne" / "textures" / "wood_planks_grey", zoom=1.0)
    MATS["roche"] = projete("nat_roche", ASSETS / "montagne" / "textures" / "rock_face_03", 0.158, (4.6, 1.3), (0.80, 0.75), (0.13, 0.035), lamines=0.6)
    MATS["sable"] = projete("nat_sable", ASSETS / "bayou" / "textures" / "damp_sand", 0.127, (1.6, 0.55), (0.5, 0.4), (0.006, 0.003))
    return MATS


# ------------------------------------------------------------------ herbes
VERTS = [lin(0.17, 0.27, 0.035), lin(0.22, 0.33, 0.05), lin(0.14, 0.23, 0.045), lin(0.27, 0.34, 0.055)]
PAILLE = lin(0.42, 0.32, 0.12)


def herbe(nom, p, rng, loin=False):
    x = M()
    n, H, R = p["n"], p["h"], p["rayon"]
    if loin:
        n, seg = 14, 1
    else:
        seg = 3
    for _ in range(n):
        a, r = rng.uniform(0, 6.283), R * 0.82 * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), -0.01))
        d = a + rng.normal(0, 0.9)
        h = H * rng.uniform(0.45, 1.15)
        pen = rng.uniform(0.12, 0.85)
        sec = rng.random() < 0.09
        c1 = PAILLE * rng.uniform(0.8, 1.15) if sec else VERTS[rng.integers(4)] * rng.uniform(0.85, 1.2)
        c0 = c1 * 0.38
        x.lame(o, (math.cos(d), math.sin(d)), h, pen, (0.016 if loin else 0.0042) * rng.uniform(0.8, 1.35), c0, c1, rng, seg, 0, rng.uniform(-1, 1))
    return x


def herbe_haute(nom, p, rng, loin=False):
    """Grandes herbes (barbon de Gérard, faux sorgho) : feuillage en gerbe et chaumes à épis fauves."""
    x = M()
    H, R = p["h"], p["rayon"]
    n = 16 if loin else p["n"]
    for _ in range(n):
        a, r = rng.uniform(0, 6.283), R * 0.45 * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), -0.02))
        d = a + rng.normal(0, 0.5)
        c1 = (lin(0.26, 0.33, 0.07) if rng.random() < 0.65 else lin(0.38, 0.36, 0.11)) * rng.uniform(0.85, 1.15)
        x.lame(o, (math.cos(d), math.sin(d)), H * rng.uniform(0.4, 0.92), rng.uniform(0.2, 0.75), 0.018 if loin else 0.0048 * rng.uniform(0.8, 1.3),
               c1 * 0.35, c1, rng, 1 if loin else 4, 0, rng.uniform(-1.2, 1.2))
    for k in range(p["tiges"]):
        a, r = rng.uniform(0, 6.283), R * 0.4 * rng.random()
        o = np.array((r * math.cos(a), r * math.sin(a), -0.02))
        h = H * rng.uniform(0.95, 1.3)
        pen = rng.uniform(0.04, 0.2)
        d = np.array((math.cos(a), math.sin(a), 0))
        P = [o + d * pen * h * q ** 2 + np.array((0, 0, h * q)) for q in (0, 0.5, 0.82, 1.0)]
        fauve = lin(0.44, 0.24, 0.12) if rng.random() < 0.5 else lin(0.52, 0.36, 0.14)
        x.tube(P, [0.0035, 0.0028, 0.002, 0.0015] if not loin else [0.008] * 4, 3, fauve * 0.75)
        if loin:
            x.lame(P[3], (math.cos(a), math.sin(a)), H * 0.08, 0.3, 0.012, fauve, fauve * 1.2, rng, 1)
            continue
        for j in range(9):
            b = P[3] + (P[2] - P[3]) * j * 0.11 + rng.normal(0, 0.004, 3)
            x.lame(b, (math.cos(a + j * 2.4), math.sin(a + j * 2.4)), rng.uniform(0.028, 0.045), rng.uniform(0.15, 0.55), 0.0032, fauve * 0.8, fauve * 1.15, rng, 1)
    return x


def herbe_seche(nom, p, rng, loin=False):
    """Herbe de l'an passé : brins fins cassés, couchés en tous sens dans le même vent."""
    x = M()
    R = p["rayon"]
    for _ in range(p["n"]):
        a, r = rng.uniform(0, 6.283), R * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), -0.005))
        d = rng.normal(0.4, 0.9)
        c = PAILLE * rng.uniform(0.35, 0.95)
        x.lame(o, (math.cos(d), math.sin(d)), rng.uniform(0.06, 0.2), rng.uniform(0.9, 2.4), 0.0022, c * 0.6, c, rng, 3, 0, rng.uniform(-1, 1))
    return x


def tapis(nom, p, rng, loin=False):
    """Une plaque de sol vivant : touffes rases mêlées, herbe couchée, litière, fétus, tiges sèches, petites rosettes, cailloux."""
    x = M()
    R, H = p["rayon"], p["h"]
    for t in range(int((30 if loin else p["n"]) / (3 if loin else 8))):
        a, r = rng.uniform(0, 6.283), R * math.sqrt(rng.random())
        c = np.array((r * math.cos(a), r * math.sin(a), -0.012))
        couche = rng.random() < 0.16
        sec = rng.random() < p.get("sec", 0.2)
        ton = PAILLE * rng.uniform(0.6, 1.15) if sec else VERTS[rng.integers(4)] * rng.uniform(0.75, 1.25)
        h, d0 = H * rng.uniform(0.45, 1.5), rng.uniform(0, 6.283)
        for k in range(3 if loin else 8):
            o = c + (rng.normal(0, 0.03), rng.normal(0, 0.03), 0)
            d = d0 + rng.normal(0, 0.7) if couche else rng.uniform(0, 6.283)
            pen = rng.uniform(1.5, 2.3) if couche else rng.uniform(0.15, 1.1)
            c1 = ton * rng.uniform(0.8, 1.2)
            x.lame(o, (math.cos(d), math.sin(d)), h * rng.uniform(0.6, 1.2), pen, (0.024 if loin else 0.0062) * rng.uniform(0.7, 1.6), c1 * 0.5, c1 * 1.1, rng, 2 if couche and not loin else 1, 0, rng.uniform(-1.2, 1.2))
    if loin:
        return x
    bruns = (lin(0.23, 0.13, 0.045), lin(0.34, 0.23, 0.085), lin(0.14, 0.085, 0.035), lin(0.45, 0.35, 0.16), lin(0.09, 0.06, 0.03))
    for _ in range(p["litiere"]):                                  # feuilles mortes et brins à plat
        a, r = rng.uniform(0, 6.283), R * 1.05 * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), rng.uniform(0.002, 0.022)))
        d = rng.uniform(0, 6.283)
        u = np.array((math.cos(d), math.sin(d), rng.normal(0, 0.18)))
        v = np.array((-u[1], u[0], rng.normal(0, 0.18)))
        fetu = rng.random() < 0.55
        L, w = (rng.uniform(0.05, 0.16), 0.0022) if fetu else (rng.uniform(0.02, 0.055), rng.uniform(0.008, 0.018))
        x.ajoute([o - u * L / 2, o + v * w, o + u * L / 2, o - v * w], [(0, 1, 2), (0, 2, 3)], bruns[rng.integers(5)] * rng.uniform(0.7, 1.3))
    for _ in range(p.get("tiges", 0)):                             # fétus debout de l'an passé
        a, r = rng.uniform(0, 6.283), R * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), -0.01))
        h = rng.uniform(0.12, 0.34)
        d = np.array((rng.normal(0, 0.3), rng.normal(0, 0.3), 1.0))
        e = o + d * h
        c1 = bruns[rng.integers(4)] * rng.uniform(0.8, 1.3)
        x.tube([o, e], [0.0022, 0.0012], 3, c1)
        for j in range(3):
            x.lame(o + d * h * (1 - j * 0.07), (math.cos(j * 2.1), math.sin(j * 2.1)), 0.025, 0.6, 0.0025, c1, c1 * 1.3, rng, 1)
    for _ in range(p.get("rosettes", 4)):                          # plantain, trèfle : petites feuilles larges au ras
        a, r = rng.uniform(0, 6.283), R * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), 0.006))
        ton = lin(0.055, 0.125, 0.028) * rng.uniform(0.8, 1.6)
        for j in range(7):
            an = j * 0.898 + rng.uniform(-0.2, 0.2)
            x.feuille(o, np.array((math.cos(an), math.sin(an), rng.uniform(0.15, 0.6))), np.array((0, 0, 1.0)), rng.uniform(0.028, 0.055), 0.010, ton * rng.uniform(0.85, 1.2))
    for _ in range(p.get("cailloux", 0)):
        a, r = rng.uniform(0, 6.283), R * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), 0.0))
        caillasse(x, o, rng.uniform(0.008, 0.03), rng)
    return x


def caillasse(x, o, t, rng):
    """Un petit caillou anguleux."""
    V = []
    for i in range(6):
        a = i * 1.047 + rng.uniform(-0.3, 0.3)
        V.append(o + (math.cos(a) * t * rng.uniform(0.7, 1.3), math.sin(a) * t * rng.uniform(0.7, 1.3), -t * 0.2))
    V.append(o + (rng.normal(0, t * 0.3), rng.normal(0, t * 0.3), t * rng.uniform(0.35, 0.75)))
    x.ajoute(V, [(i, (i + 1) % 6, 6) for i in range(6)], lin(0.25, 0.19, 0.12) * rng.uniform(0.6, 1.5))


def couchee(nom, p, rng, loin=False):
    """Herbe foulée du bord des sentiers : touffes aplaties, peignées dans le même sens."""
    x = M()
    R = p["rayon"]
    for _ in range(p["n"]):
        a, r = rng.uniform(0, 6.283), R * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), -0.008))
        d = rng.normal(0.0, 0.5)
        c = (PAILLE * rng.uniform(0.7, 1.1) if rng.random() < 0.4 else VERTS[rng.integers(4)] * rng.uniform(0.8, 1.15))
        x.lame(o, (math.cos(d), math.sin(d)), rng.uniform(0.04, 0.13), rng.uniform(1.6, 2.6), 0.0036, c * 0.55, c, rng, 2, 0, rng.uniform(-0.8, 0.8))
    return x


def gravier(nom, p, rng, loin=False):
    x = M()
    R = p["rayon"]
    for i in range(p["n"]):
        a, r = rng.uniform(0, 6.283), R * math.sqrt(rng.random())
        caillasse(x, np.array((r * math.cos(a), r * math.sin(a), 0.0)), rng.uniform(0.006, 0.022) if i else 0.05, rng)
    return x


# ------------------------------------------------------------------ fleurs
def tige(x, o, a, h, pen, r, c, rng, seg=3):
    d = np.array((math.cos(a), math.sin(a), 0))
    P = [o + d * pen * h * q ** 1.6 + np.array((0, 0, h * q)) for q in np.linspace(0, 1, seg + 1)]
    x.tube(P, np.linspace(r, r * 0.55, seg + 1), 3, c)
    return P[-1], P


def lupin(nom, p, rng, loin=False):
    x = M()
    R = p["rayon"]
    bleu = [lin(0.055, 0.07, 0.52), lin(0.10, 0.08, 0.55), lin(0.045, 0.10, 0.48), lin(0.16, 0.11, 0.55)]
    vert = lin(0.085, 0.17, 0.045)
    for k in range(p["epis"]):
        a, r = rng.uniform(0, 6.283), R * 0.8 * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), -0.01))
        h = p["h"] * rng.uniform(0.48, 1.3)
        ce = bleu[rng.integers(4)]
        an_ = rng.uniform(0, 6.283)
        d = np.array((math.cos(an_), math.sin(an_), 0))
        pen = rng.uniform(0.03, 0.34)
        age = rng.random()                 # < 0.14 en boutons, > 0.86 en gousses
        haut = o + d * pen * h + np.array((0, 0, h))
        base = o + (haut - o) * 0.52
        if loin:
            w = 0.028
            for q in (0.0, 1.57):
                t = np.array((math.cos(q), math.sin(q), 0)) * w
                x.ajoute([base - t * 0.7, base + t * 0.7, haut], [(0, 1, 2)], np.array((ce, ce, lin(0.55, 0.55, 0.8))), 1)
                x.ajoute([base - t * 0.7, base + t * 0.7, base + (haut - base) * 0.45 + t], [(0, 1, 2)], ce * 0.9, 1)
            x.ajoute([o - d * 0.02, o + d * 0.02, base], [(0, 1, 2)], vert, 0)
            continue
        x.tube([o, o + (haut - o) * 0.5 - d * 0.02, haut], [0.005, 0.004, 0.002], 3, vert)
        nb = 11
        if age > 0.86:                                             # monté en graine : gousses pâles et duveteuses
            for i in range(9):
                c_ = base + (haut - base) * (i / 9)
                an = i * 2.4
                u = np.array((math.cos(an), math.sin(an), 0.55))
                x.feuille(c_, u, np.array((0, 0, 1.0)), rng.uniform(0.028, 0.042), 0.0065, lin(0.20, 0.22, 0.11) * rng.uniform(0.7, 1.3))
            continue
        for i in range(nb):
            q = i / (nb - 1)
            c_ = base + (haut - base) * q
            ray = 0.030 * (1 - q * 0.78)
            blanc = q > 0.86
            if age < 0.14:
                ray, blanc = ray * 0.45, False
            for j in range(4 if i < nb - 2 else 3):
                an = j * 1.5708 + i * 0.8 + rng.uniform(-0.25, 0.25)
                u = np.array((math.cos(an), math.sin(an), 0))
                v = np.array((-u[1], u[0], 0))
                s = 0.017 * (1 - q * 0.55)
                pc = c_ + u * ray
                col = vert * rng.uniform(1.2, 2.0) if age < 0.14 else lin(0.62, 0.65, 0.85) if blanc else ce * rng.uniform(0.8, 1.3)
                x.ajoute([c_ + u * ray * 0.25, pc + v * s * 0.75, pc + u * s + np.array((0, 0, s * 0.3)), pc - v * s * 0.75, pc + np.array((0, 0, s * 0.9))],
                         [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], col, 1)
                if j == 0 and not blanc:
                    x.ajoute([pc + v * s * 0.3, pc + u * s * 1.1, pc + np.array((0, 0, s * 0.8))], [(0, 1, 2)], lin(0.55, 0.55, 0.8), 1)
    for _ in range(0 if loin else p["epis"] * 3):
        a, r = rng.uniform(0, 6.283), R * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), 0.03 + rng.random() * p["h"] * 0.35))
        for j in range(6):
            an = j * 1.047 + rng.uniform(-0.1, 0.1)
            u = np.array((math.cos(an), math.sin(an), 0.25))
            x.feuille(o, u, np.array((0, 0, 1.0)), rng.uniform(0.028, 0.045), 0.0065, vert * rng.uniform(0.85, 1.35))
    for _ in range(0 if loin else 26):                            # feuilles palmées en touffe au pied
        a, r = rng.uniform(0, 6.283), R * math.sqrt(rng.random())
        c_ = np.array((r * math.cos(a), r * math.sin(a), rng.uniform(0.04, p["h"] * 0.55)))
        x.tube([(c_[0] * 0.7, c_[1] * 0.7, -0.01), c_], [0.0022, 0.0013], 3, vert)
        ton = vert * rng.uniform(0.9, 1.7)
        for j in range(7):
            an = j * 0.898 + rng.uniform(-0.15, 0.15)
            x.feuille(c_, np.array((math.cos(an), math.sin(an), rng.uniform(0.05, 0.45))), np.array((0, 0, 1.0)), rng.uniform(0.032, 0.048), 0.0062, ton * rng.uniform(0.9, 1.1))
    return x


FLEURS = {
    "coreopsis": dict(n=8, L=0.029, w=0.0105, c=(0.93, 0.60, 0.004), c2=(0.93, 0.48, 0.004), coeur=(0.33, 0.15, 0.008), rc=0.0062, hc=0.004, tombe=0.12, f=(0.11, 0.2, 0.035)),
    "rudbeckie": dict(n=13, L=0.040, w=0.0074, c=(0.86, 0.30, 0.004), c2=(0.90, 0.46, 0.006), coeur=(0.040, 0.016, 0.006), rc=0.0105, hc=0.017, tombe=-0.28, f=(0.085, 0.16, 0.035)),
    "gaillarde": dict(n=12, L=0.033, w=0.0092, c=(0.33, 0.022, 0.012), c2=(0.92, 0.55, 0.006), coeur=(0.11, 0.022, 0.012), rc=0.010, hc=0.010, tombe=0.0, f=(0.11, 0.19, 0.05)),
    "marguerite": dict(n=18, L=0.021, w=0.0028, c=(0.82, 0.80, 0.70), c2=(0.80, 0.74, 0.80), coeur=(0.85, 0.52, 0.006), rc=0.0062, hc=0.005, tombe=0.02, f=(0.12, 0.19, 0.06)),
    "onagre": dict(n=4, L=0.030, w=0.019, c=(0.80, 0.55, 0.62), c2=(0.68, 0.18, 0.30), coeur=(0.85, 0.60, 0.05), rc=0.005, hc=0.004, tombe=0.34, f=(0.10, 0.18, 0.05)),
}


def marguerite(nom, p, rng, loin=False):
    """Fleurs à capitule sur tiges grêles : coréopsis, rudbeckie, gaillarde, marguerite, onagre."""
    x = M()
    F = FLEURS[p["fleur"]]
    R, H = p["rayon"], p["h"]
    vert = lin(*F["f"])
    for k in range(p["n"]):
        a, r = rng.uniform(0, 6.283), R * 0.85 * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), -0.01))
        age = rng.random()                 # < 0.13 bouton, > 0.86 fanée
        h = H * rng.uniform(0.42, 1.34) * (0.85 if age < 0.13 else 1.0)
        pen = rng.uniform(0.04, 0.5)
        an_ = rng.uniform(0, 6.283)
        d = np.array((math.cos(an_), math.sin(an_), 0))
        haut = o + d * pen * h * 0.8 + np.array((0, 0, h * (1 - pen * pen * 0.3)))
        ech = rng.uniform(0.75, 1.2)
        # la fleur se tourne un peu vers le sud
        axe = np.array((d[0] * pen * 1.3 + rng.normal(0, 0.28), -0.3 + d[1] * pen * 1.3 + rng.normal(0, 0.28), 1.0))
        axe /= np.linalg.norm(axe)
        u = np.cross(axe, (1, 0, 0))
        u /= np.linalg.norm(u)
        v = np.cross(axe, u)
        c1, c2 = lin(*F["c"]) * rng.uniform(0.9, 1.1), lin(*F["c2"]) * rng.uniform(0.9, 1.1)
        if loin:
            L = F["L"] * ech * 1.35
            V = [haut + (u * math.cos(q) + v * math.sin(q)) * L for q in (0, 1.257, 2.513, 3.77, 5.027)]
            x.ajoute(V, [(0, 1, 2), (0, 2, 3), (0, 3, 4)], c2 if p["fleur"] != "gaillarde" else (c1 + c2) / 2, 1)
            x.ajoute([o - d * 0.006, o + d * 0.006, haut], [(0, 1, 2)], vert, 0)
            continue
        x.tube([o, o + (haut - o) * 0.33 - d * h * pen * 0.14, o + (haut - o) * 0.68 - d * h * pen * 0.10, haut], [0.0030, 0.0025, 0.0021, 0.0017], 3, vert)
        if age < 0.13:                                             # bouton fermé dans ses bractées
            for j in range(5):
                q = j * 1.2566
                w = u * math.cos(q) + v * math.sin(q)
                x.ajoute([haut + w * 0.006, haut + (u * math.cos(q + 1.26) + v * math.sin(q + 1.26)) * 0.006, haut + axe * 0.017], [(0, 1, 2)], vert * 1.5, 0)
            x.ajoute([haut + axe * 0.012 + u * 0.003, haut + axe * 0.012 - u * 0.003, haut + axe * 0.021], [(0, 1, 2)], c2 * 0.8, 1)
            continue
        fanee = age > 0.86
        if fanee:                                                  # pétales tombés et secs, le cône reste
            c1, c2 = lin(0.20, 0.11, 0.03) * rng.uniform(0.7, 1.3), lin(0.26, 0.15, 0.04) * rng.uniform(0.7, 1.3)
        n = F["n"] if not fanee else max(3, F["n"] // 2)
        for j in range(n):
            q = 6.283 * j / n + rng.uniform(-0.1, 0.1) + k
            w = u * math.cos(q) + v * math.sin(q)
            t = np.cross(axe, w)
            L, lw = F["L"] * ech * rng.uniform(0.85, 1.12) * (0.75 if fanee else 1.0), F["w"] * ech * (0.55 if fanee else 1.0)
            tombe = F["tombe"] - (1.1 if fanee else 0.0)
            t0 = haut + w * F["rc"] * 0.7
            m_ = haut + w * (F["rc"] * 0.7 + L * 0.55) + axe * (tombe * L * 0.55 + 0.003)
            e = haut + w * (F["rc"] * 0.7 + L) + axe * tombe * L * 1.3
            bout = e - w * L * 0.06
            x.ajoute([t0 - t * lw * 0.35, t0 + t * lw * 0.35, m_ + t * lw, bout + t * lw * 0.55, e, bout - t * lw * 0.55, m_ - t * lw],
                     [(0, 1, 2, 6), (6, 2, 3, 5), (5, 3, 4)], np.array((c1, c1, c1 if p["fleur"] == "gaillarde" else c2, c2, c2, c2, c1 if p["fleur"] == "gaillarde" else c2)) * rng.uniform(0.85, 1.12), 1)
        rc, hc = F["rc"] * ech, F["hc"] * ech
        V = [haut + (u * math.cos(q) + v * math.sin(q)) * rc for q in np.linspace(0, 6.283, 7)[:-1]] + \
            [haut + (u * math.cos(q) + v * math.sin(q)) * rc * 0.62 + axe * hc * 0.8 for q in np.linspace(0, 6.283, 7)[:-1]] + [haut + axe * hc]
        x.ajoute(V, [(i, (i + 1) % 6, 6 + (i + 1) % 6, 6 + i) for i in range(6)] + [(6 + i, 6 + (i + 1) % 6, 12) for i in range(6)], lin(*F["coeur"]), 1)
        for j in range(3):                                        # feuilles le long de la tige
            z = o + (haut - o) * rng.uniform(0.08, 0.55)
            an = rng.uniform(0, 6.283)
            x.feuille(z, np.array((math.cos(an), math.sin(an), 0.6)), np.array((0, 0, 1.0)), rng.uniform(0.05, 0.09), 0.0065, vert * rng.uniform(0.8, 1.3))
    for _ in range(0 if loin else 7):                             # rosettes de feuilles à la base
        a, r = rng.uniform(0, 6.283), R * 0.85 * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), 0.004))
        for j in range(6):
            an = j * 1.047 + rng.uniform(-0.3, 0.3)
            x.feuille(o, np.array((math.cos(an), math.sin(an), rng.uniform(0.2, 0.9))), np.array((0, 0, 1.0)), rng.uniform(0.05, 0.11), 0.011, vert * rng.uniform(0.7, 1.35))
    for _ in range(0 if loin else 26):                            # quelques brins au pied
        a, r = rng.uniform(0, 6.283), R * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), -0.01))
        c = VERTS[rng.integers(4)]
        x.lame(o, (math.cos(a), math.sin(a)), H * rng.uniform(0.2, 0.55), rng.uniform(0.2, 0.8), 0.004, c * 0.4, c, rng, 2)
    return x


def asclepiade(nom, p, rng, loin=False):
    x = M()
    H, R = p["h"], p["rayon"]
    vert = lin(0.075, 0.14, 0.055)
    for k in range(7):
        a, r = rng.uniform(0, 6.283), R * 0.7 * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), -0.02))
        h = H * rng.uniform(0.7, 1.1)
        haut, P = tige(x, o, a, h, rng.uniform(0.03, 0.2), 0.008, vert * 1.2, rng, 4)
        for i in range(1, 8):
            z = o + (haut - o) * (i / 8.5)
            for s in (0, 3.1416):
                an = s + i * 1.571
                x.feuille(z, np.array((math.cos(an), math.sin(an), 0.45)), np.array((0, 0, 1.0)), rng.uniform(0.08, 0.13) * (1 - i * 0.04), 0.026, vert * rng.uniform(0.85, 1.3), 0, 0.06)
        orange = rng.random() < 0.45
        for j in range(3):
            c_ = haut + np.array((rng.normal(0, 0.035), rng.normal(0, 0.035), rng.uniform(-0.01, 0.04)))
            for i in range(22):
                q = rng.normal(0, 1, 3)
                q /= np.linalg.norm(q)
                pt = c_ + q * 0.032 * np.array((1, 1, 0.7))
                t = np.cross(q, (0, 0, 1.0))
                t /= np.linalg.norm(t) + 1e-9
                b = np.cross(q, t)
                col = lin(0.85, 0.22, 0.008) if orange else lin(0.62, 0.22, 0.28)
                x.ajoute([pt + t * 0.011, pt + b * 0.011, pt - t * 0.011, pt - b * 0.011], [(0, 1, 2, 3)], col * rng.uniform(0.8, 1.35), 1)
    return x


def jonc(nom, p, rng, loin=False):
    x = M()
    H, R = p["h"], p["rayon"]
    for _ in range(46):
        a, r = rng.uniform(0, 6.283), R * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), -0.05))
        c = lin(0.09, 0.17, 0.05) * rng.uniform(0.8, 1.4)
        x.lame(o, (math.cos(a), math.sin(a)), H * rng.uniform(0.5, 1.05), rng.uniform(0.05, 0.4), 0.0055, c * 0.5, c, rng, 3)
    for _ in range(4):
        a, r = rng.uniform(0, 6.283), R * 0.6 * rng.random()
        o = np.array((r * math.cos(a), r * math.sin(a), 0))
        h = H * rng.uniform(0.85, 1.15)
        x.tube([o, o + (0, 0, h)], [0.004, 0.003], 3, lin(0.13, 0.19, 0.05))
        x.tube([o + (0, 0, h * 0.82), o + (0, 0, h * 0.84), o + (0, 0, h * 0.97), o + (0, 0, h * 0.99)], [0.003, 0.013, 0.012, 0.002], 6, lin(0.085, 0.035, 0.012), 3)
    return x


# ------------------------------------------------------------------ arbustes et arbres
def courbe(p, d, L, n, rng, montee, tors):
    P = [np.asarray(p, float)]
    d = np.asarray(d, float)
    d = d / np.linalg.norm(d)
    for i in range(n):
        d = d + rng.normal(0, tors, 3) + np.array((0, 0, montee))
        d /= np.linalg.norm(d)
        P.append(P[-1] + d * L / n)
    return np.array(P)


_GABARITS = {}


def _gabarits(L, feuille, nb):
    """Huit rameaux types (axe x), construits une fois puis copiés : (sommets, faces, teinte de chaque sommet)."""
    cle = (L, feuille, nb)
    if cle not in _GABARITS:
        rng = rngd("rameau|%s|%s|%s" % cle)
        lot = []
        fl, fw = feuille
        for _ in range(8):
            x = M()
            for k in range(nb):
                a = k * 2.4 + rng.uniform(-0.4, 0.4)
                r = np.array((0.0, math.cos(a), math.sin(a)))
                p = np.array((L * (k / nb), 0, 0)) + r * 0.02
                dirf = np.array((0.45, 0, 0)) + r
                n = np.cross(dirf, np.cross((1.0, 0, 0), dirf)) + rng.normal(0, 0.55, 3) + (0.35, 0, 0)
                x.feuille(p, dirf, n, fl * rng.uniform(0.75, 1.2), fw * rng.uniform(0.8, 1.15), np.ones(3) * rng.uniform(0.8, 1.25), 0, 0.06)
            lot.append((np.concatenate(x.v), x.f, np.concatenate(x.c), np.array(x.uv)))
        _GABARITS[cle] = lot
    return _GABARITS[cle]


def rameau(x, o, d, rng, L, feuille, col, nb, mat=0):
    """Bout de rameau : nb feuilles autour d'un axe court, posé dans la direction d."""
    d = d / (np.linalg.norm(d) + 1e-9)
    u = np.cross(d, (0.3, 0.2, 1.0))
    u /= np.linalg.norm(u) + 1e-9
    v = np.cross(d, u)
    a = rng.uniform(0, 6.283)
    R = np.column_stack([d, u * math.cos(a) + v * math.sin(a), v * math.cos(a) - u * math.sin(a)])
    V, F, C, UV = _gabarits(L, feuille, nb)[rng.integers(8)]
    x.v.append(V @ R.T + o)
    x.c.append(C * col)
    x.f.extend([[i + x.n for i in q] for q in F])
    x.m.extend([mat] * len(F))
    x.uv.extend(UV)
    x.n += len(V)


def pose(o, d, rng, ech, variante, penche=0.3):
    """Un rameau posé en o : cap au hasard, incliné un peu vers la branche qui le porte."""
    d = np.asarray(d, float)
    d = d / (np.linalg.norm(d) + 1e-9)
    return (o, (-d[1] * penche + rng.normal(0, 0.28), d[0] * penche + rng.normal(0, 0.28), rng.uniform(0, 6.283)), ech, int(variante))


def variante(dehors, rng):
    """Cœur sombre, pourtour moyen, quelques jeunes pousses claires."""
    r = rng.random()
    return 2 if r < dehors * 0.22 else 1 if r < 0.25 + dehors * 0.55 else 3 if r < 0.7 + dehors * 0.2 else 0


def buisson(nom, p, rng, loin=False):
    x = M()
    H, R = p["h"], p["rayon"]
    genre = p["genre"]
    rosier = genre == "rosier"
    bois_ = lin(0.12, 0.07, 0.04)
    poses, fleurs = [], []
    rp = ramure.ESPECES[genre]["R"]
    for k in range(20 if rosier else 16):
        a = k * 2.4 + rng.uniform(-0.3, 0.3)
        r = R * 0.3 * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), -0.03))
        P = courbe(o, (math.cos(a) * 0.55, math.sin(a) * 0.55, 1.0), H * rng.uniform(0.62, 1.05), 5, rng, -0.10 if rosier else 0.02, 0.14)
        if not loin:
            x.tube(P, np.linspace(0.012 if rosier else 0.028, 0.004, 6), 4, bois_)
        for i in range(1, 6):
            for _ in range(2):
                q = P[i] + rng.normal(0, rp * 0.7, 3)
                q[2] = max(q[2], rp * 0.35)
                poses.append(pose(q, P[i] - P[i - 1], rng, rng.uniform(0.7, 1.15), variante(i / 5, rng), 0.5))
            if rng.random() < {"rosier": 0.5, "rhodo": 0.55, "myrtillier": 0.7}.get(genre, 0.16):
                fleurs.append(P[i] + rng.normal(0, rp * 0.8, 3) + (0, 0, rp * 0.4))
    for c_ in fleurs:
        if rosier:
            for j in range(5):
                an = j * 1.2566
                u = np.array((math.cos(an), math.sin(an), 0.25))
                x.feuille(c_, u, np.array((0, 0, 1.0)), 0.032 if not loin else 0.05, 0.018, lin(0.82, 0.14, 0.30), 1)
        elif genre == "myrtillier":                                    # baies rouges
            for _ in range(2 if loin else 9):
                b = c_ + rng.normal(0, 0.07, 3)
                s = 0.011 if not loin else 0.022
                x.ajoute([b + (s, 0, 0), b + (0, s, 0), b - (s, 0, 0), b - (0, s, 0), b + (0, 0, s), b - (0, 0, s)],
                         [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)], lin(0.55, 0.022, 0.015), 1)
        elif genre == "rhodo":                                         # boules de corolles roses
            for j in range(3 if loin else 14):
                q = rng.normal(0, 1, 3)
                q /= np.linalg.norm(q)
                q[2] = abs(q[2])
                b = c_ + q * 0.07
                u = np.cross(q, (0.2, 0.1, 1.0))
                u = u / (np.linalg.norm(u) + 1e-9) * (0.035 if not loin else 0.075)
                v = np.cross(q, u)
                x.ajoute([b + u, b + v, b - u, b - v], [(0, 1, 2, 3)], lin(0.72, 0.24, 0.44) * rng.uniform(0.85, 1.5), 1)
        else:
            x.tube([c_, c_ + (0, 0, 0.09), c_ + (0, 0, 0.19)], [0.03, 0.022, 0.004], 5, lin(0.20, 0.03, 0.015))
    if not x.n:
        x.tube([(0, 0, -0.05), (0, 0, 0.1)], [0.01, 0.005], 3, bois_)
    return x, {"poses": poses, "espece": genre}


GENRES = {
    "chene": dict(tronc=0.22, r0=0.048, charp=6, port=(0.25, 0.9), montee=(0.04, 0.05, 0.02), col=(0.115, 0.20, 0.035), col2=(0.17, 0.27, 0.045), feuille=(0.11, 0.043), nb=9, dens=1.0),
    "peuplier": dict(tronc=0.17, r0=0.033, charp=11, port=(0.35, 1.7), montee=(0.11, 0.07, 0.0), col=(0.16, 0.27, 0.045), col2=(0.24, 0.35, 0.06), feuille=(0.092, 0.048), nb=9, dens=0.95),
    "aubepine": dict(tronc=0.16, r0=0.035, charp=6, port=(0.3, 1.2), montee=(0.05, 0.03, 0.0), col=(0.11, 0.19, 0.035), col2=(0.17, 0.26, 0.05), feuille=(0.055, 0.026), nb=8, dens=0.8, fleur=(0.85, 0.84, 0.78)),
    "pommier": dict(tronc=0.2, r0=0.04, charp=5, port=(0.35, 1.1), montee=(0.05, 0.03, -0.02), col=(0.13, 0.22, 0.04), col2=(0.2, 0.3, 0.06), feuille=(0.06, 0.03), nb=8, dens=0.75, fleur=(0.82, 0.46, 0.55)),
    "erable": dict(tronc=0.2, r0=0.028, charp=5, port=(0.45, 1.5), montee=(0.07, 0.03, -0.03), col=(0.10, 0.18, 0.03), col2=(0.2, 0.29, 0.05), feuille=(0.17, 0.08), nb=8, dens=0.9),
}


def arbre(nom, p, rng, loin=False):
    """Tronc, charpentières, branches, rameaux feuillés en géométrie ; fleurs pour l'aubépine et le pommier."""
    g = GENRES[p["genre"]]
    x = M()
    H, E = p["h"], p["envergure"]
    r0 = H * g["r0"]
    ec = lin(0.62, 0.55, 0.47) if p["genre"] != "peuplier" else lin(0.95, 0.93, 0.85)
    Ht = H * g["tronc"]
    Z = np.linspace(-0.4, Ht, 7)
    R = [r0 * (1 + 0.8 * math.exp(-max(z, 0) / (r0 * 1.4))) for z in Z]
    if p["genre"] == "peuplier":                                  # fût unique : il file jusqu'au milieu de la couronne
        Z = np.linspace(-0.4, H * 0.6, 10)
        R = [r0 * (1 + 0.6 * math.exp(-max(z, 0) / (r0 * 1.4))) * (1 - 0.55 * max(z, 0) / (H * 0.6)) for z in Z]
    chene = p["genre"] == "chene"
    mat_b = 2
    if chene:
        ramure.bois(x, [(0.02 * z, 0.01 * z, z) for z in Z], R, 18 if loin else 40, ec, 0.06, 17, mat_b, 1.6, 0.4 if loin else 0.12)
    else:
        x.tube([(0.02 * z, 0.01 * z, z) for z in Z], R, 14, ec, mat_b, 1.6)
    bouts = []

    def pousse(o, d, L, r, niv):
        P = courbe(o, d, L, 5, rng, g["montee"][niv], 0.17)
        if chene and niv == 0 and not loin:
            ramure.bois(x, P, np.linspace(r, r * 0.45, 6), 20, ec, 0.035, 11, 2, 1.4, 0.2)
        else:
            x.tube(P, np.linspace(r, r * 0.45, 6), (9, 6, 4)[niv], ec, 2, (1.4, 1.0, 0.7)[niv])
        if niv == 2:
            for i in range(1, 6):
                bouts.append((P[i], P[i] - P[i - 1]))
            return
        for i in range(1, 6):
            for _ in range(2 if niv == 0 else 1):
                if rng.random() < 0.08:
                    continue
                e = P[i] - P[i - 1]
                e /= np.linalg.norm(e)
                q = rng.normal(0, 1, 3)
                q -= e * (q @ e)
                q /= np.linalg.norm(q) + 1e-9
                pousse(P[i], e * 0.7 + q + (0, 0, 0.15), L * rng.uniform(0.34, 0.52) * (1.1 - 0.3 * i / 5), r * 0.42 * (1.05 - 0.1 * i), niv + 1)
        bouts.append((P[-1], P[-1] - P[-2]))

    nch = g["charp"]
    for k in range(nch):
        az = k * 6.283 / nch + rng.uniform(-0.35, 0.35)
        monte = rng.uniform(*g["port"])
        d = np.array((math.cos(az), math.sin(az), monte))
        L = min(E * 0.5 / (math.cos(math.atan(monte)) + 0.08), H * 0.72) * rng.uniform(0.8, 1.05)
        pousse((0, 0, Ht * rng.uniform(0.82, 1.0) if p["genre"] != "peuplier" else H * rng.uniform(0.17, 0.55)), d, L, r0 * 0.55, 0)
    if p["genre"] == "peuplier":
        pousse((0.012 * H, 0.006 * H, H * 0.59), (0.1, 0.05, 1.0), H * 0.34, r0 * 0.45, 0)
    else:
        pousse((0, 0, Ht * 0.95), (0.1, 0.05, 1.0), (H - Ht) * 0.82, r0 * 0.6, 0)
    haut = max(b[0][2] for b in bouts)
    rp = ramure.ESPECES[p["genre"]]["R"]
    poses = []
    par_bout = {"chene": 4, "peuplier": 3, "aubepine": 2, "pommier": 2, "erable": 2}[p["genre"]]
    for o, d in bouts:
        if rng.random() > g["dens"]:
            continue
        dehors = float(np.clip((o[2] / haut - 0.35) * 1.5 + math.hypot(o[0], o[1]) / E - 0.2, 0, 1))
        for _ in range(par_bout):
            q = o + rng.normal(0, rp * (1.3 if chene else 1.0), 3)
            poses.append(pose(q, d, rng, rng.uniform(0.85, 1.25), variante(dehors, rng)))
        if "fleur" in g and rng.random() < 0.7:
            fc = lin(*g["fleur"])
            for _ in range(3 if loin else 9):
                c_ = o + rng.normal(0, 0.22, 3) + (0, 0, 0.10)
                u = rng.normal(0, 0.03, 3)
                u[2] = 0.028
                v = np.cross(u, (0, 0, 1.0))
                v = v / (np.linalg.norm(v) + 1e-9) * (0.055 if loin else 0.032)
                w = np.cross(v, u)
                w = w / (np.linalg.norm(w) + 1e-9) * (0.055 if loin else 0.032)
                x.ajoute([c_ + v, c_ + w, c_ - v, c_ - w], [(0, 1, 2, 3)], fc * rng.uniform(0.85, 1.12), 1)
    if loin:
        poses = [(o, r, e * 1.35, v) for k, (o, r, e, v) in enumerate(poses) if k % 2 == 0]
    return x, {"poses": poses, "espece": p["genre"]}


def chene_monarques(nom, p, rng, loin=False):
    """Le chêne du haut lieu : tronc de 2,4 m à contreforts, charpentières basses qui ploient jusqu'à terre et se relèvent,
    large dôme. Rend aussi les points où s'accrochent les grappes de papillons."""
    x = M()
    H, E = p["h"], p["envergure"]
    ec = lin(0.86, 0.76, 0.66)
    Z = np.array((-0.6, -0.15, 0.15, 0.5, 1.0, 1.7, 2.5, 3.2, 3.9))
    R = (2.35, 2.05, 1.68, 1.42, 1.22, 1.13, 1.18, 1.32, 1.02)
    pied = lambda z, a: 1 + max(0, 1.0 - z) * 0.28 * (np.cos(a * 5 + 1.3) + 0.55 * np.cos(a * 9)) + 0.07 * np.cos(a * 13 + z * 2.2)
    ramure.bois(x, [(0.05 * z, 0.03 * z, z) for z in Z], R, 48 if loin else 176, ec, 0.11, 31, 2, 1.8, 0.3 if loin else 0.07, pied)
    bouts, grappes, ecorce = [], [], []
    branches = []
    for z, r in ((0.6, 1.3), (1.2, 1.17), (1.9, 1.14), (2.6, 1.2), (3.2, 1.3)):
        for _ in range(34):
            an = rng.uniform(0, 6.283)
            n = np.array((math.cos(an), math.sin(an), 0.0))
            ecorce.append((n * r * rng.uniform(0.98, 1.08) + (0, 0, z + rng.uniform(-0.3, 0.3)), n))

    def membre(P, ray, niv, ramifie):
        if niv <= 1 and not loin:
            ramure.bois(x, P, ray, (36, 16)[niv], ec, (0.07, 0.03)[niv], (19, 9)[niv], 2, (1.6, 1.1)[niv], (0.12, 0.2)[niv])
        else:
            x.tube(P, ray, (16, 9, 5, 4)[niv], ec, 2, (1.6, 1.1, 0.8, 0.5)[niv])
        if niv <= 1:
            for i in range(1, len(P)):
                branches.append((P[i], float(ray[i]), P[i] - P[i - 1]))
        if niv <= 1:
            for i in range(2, len(P) - 1):
                for _ in range(6 if niv == 0 else 2):
                    n = rng.normal(0, 1, 3)
                    e = P[i] - P[i - 1]
                    n -= e * (n @ e) / (e @ e)
                    n /= np.linalg.norm(n) + 1e-9
                    ecorce.append((P[i] + (P[i - 1] - P[i]) * rng.random() + n * ray[i] * 1.02, n))
        for i in ramifie:
            for _ in range(2):
                e = P[i] - P[i - 1]
                e /= np.linalg.norm(e)
                q = rng.normal(0, 1, 3)
                q -= e * (q @ e)
                q /= np.linalg.norm(q) + 1e-9
                if niv == 0:
                    Q = courbe(P[i], e * 0.5 + q + (0, 0, 0.45), rng.uniform(3.0, 6.0), 6, rng, 0.04, 0.17)
                    Q[:, 2] = np.maximum(Q[:, 2], min(P[i][2] - 0.5, 4.6))
                    membre(Q, np.linspace(ray[i] * 0.55, 0.035, 7), 1, range(1, 7))
                elif niv == 1:
                    Q = courbe(P[i], e * 0.6 + q + (0, 0, 0.15), rng.uniform(1.0, 2.3), 4, rng, 0.02, 0.2)
                    Q[:, 2] = np.maximum(Q[:, 2], min(P[i][2] - 0.4, 4.4))
                    x.tube(Q, np.linspace(ray[i] * 0.5, 0.012, 5), 4, ec, 2, 0.5)
                    for j in range(1, 5):
                        bouts.append((Q[j], Q[j] - Q[j - 1]))
        bouts.append((P[-1], P[-1] - P[-2]))

    # charpentières basses : partent à 3 m, ploient ; deux d'entre elles viennent toucher terre et se relèvent
    for k, az in enumerate((0.25, 1.35, 2.55, 3.55, 4.65, 5.6)):
        d = np.array((math.cos(az), math.sin(az), 0.0))
        t = np.array((-d[1], d[0], 0.0))
        L = E * 0.5 * rng.uniform(0.86, 1.02)
        touche = k in (1, 4)
        zs = (2.7, 3.7, 3.4, 2.1, 0.9, 0.28, 2.0) if touche else (2.9, 4.4, 5.2, 5.3, 5.0, 4.7, 5.6)
        P = np.array([d * (0.7 + (L - 0.7) * i / 6) + t * math.sin(i * 0.9 + k) * 1.1 * (i / 6) + (0, 0, zs[i] + rng.uniform(-0.25, 0.25)) for i in range(7)])
        P[0] = d * 0.6 + (0, 0, 2.6)
        membre(P, np.array((0.58, 0.47, 0.39, 0.32, 0.25, 0.18, 0.09)), 0, (2, 3, 4, 5, 6))
    # charpentières montantes : le dôme
    for k in range(7):
        az = k * 0.897 + 0.6
        monte = rng.uniform(0.55, 1.7)
        d = np.array((math.cos(az), math.sin(az), monte))
        P = courbe((0.3 * math.cos(az), 0.3 * math.sin(az), 3.3), d, rng.uniform(11, 14.5), 7, rng, 0.03, 0.12)
        P[:, 2] = np.minimum(P[:, 2], H - 3.0)
        membre(P, np.linspace(0.55, 0.08, 8), 0, (2, 3, 4, 5, 6, 7))
    P = courbe((0, 0, 3.4), (0.05, 0.1, 1.0), H - 8.5, 6, rng, 0.05, 0.1)
    membre(P, np.linspace(0.65, 0.1, 7), 0, (1, 2, 3, 4, 5, 6))
    # la couronne : des masses serrées de petits rameaux sur un dôme large et bas, séparées par des creux d'ombre
    masses = []
    for k in range(150):
        az = k * 2.39996
        q = ((k + 0.5) / 150) ** 0.9                                   # 0 au bord bas, 1 au sommet
        rr = E * 0.47 * math.sqrt(max(0.03, 1 - (q * 0.97) ** 2.3)) * (1 + 0.11 * math.sin(az * 3 + q * 7) + 0.08 * math.sin(az * 7)) * rng.uniform(0.86, 1.03)
        o = np.array((rr * math.cos(az), rr * math.sin(az), 5.0 + q * (H - 6.0) + rng.uniform(-0.7, 0.7)))
        masses.append((o, rng.uniform(1.15, 1.85), 1.0))
    for k in range(60):                                                # à l'intérieur, pour que le ciel ne traverse pas
        az, q = rng.uniform(0, 6.283), rng.uniform(0.05, 0.75)
        rr = E * 0.30 * rng.uniform(0.2, 1.0) * (1 - q * 0.5)
        masses.append((np.array((rr * math.cos(az), rr * math.sin(az), 6.2 + q * (H - 9.0))), 1.6, 0.0))
    poses = []
    for o, ray, ext in masses:
        for _ in range(int(62 * (ray / 1.5) ** 2)):
            q = rng.normal(0, 1, 3)
            q /= np.linalg.norm(q)
            if q[2] < -0.35 and rng.random() < 0.6:
                q[2] = -q[2]
            pt = o + q * ray * np.array((1.0, 1.0, 0.68)) * rng.uniform(0.55, 1.05)
            dehors = float(np.clip((math.hypot(pt[0], pt[1]) / (E * 0.5) - 0.3) * 0.9 + (q[2]) * 0.45 + (pt[2] / H - 0.45), 0, 1)) * ext
            poses.append(pose(pt, q * (1, 1, 0.3), rng, rng.uniform(0.85, 1.3), variante(dehors, rng)))
    for o, d in bouts:                                                 # les rameaux des branches basses
        for _ in range(3):
            poses.append(pose(o + rng.normal(0, 0.3, 3), d, rng, rng.uniform(0.8, 1.15), variante(0.35, rng)))
    if loin:
        poses = [(o, r, e * 1.35, v) for k, (o, r, e, v) in enumerate(poses) if k % 2 == 0]
    # les monarques ne prennent que quelques branches : celles des côtés ouest et sud-ouest, à hauteur d'homme et au-dessus
    for P, ray, d in branches:
        az = math.atan2(P[1], P[0])
        secteur = min(abs((az - c + math.pi) % (2 * math.pi) - math.pi) for c in (1.2, 2.45, -2.2))
        if secteur < 0.42 and 2.2 < P[2] < 9.5 and math.hypot(P[0], P[1]) > 3.0:
            for k in range(2):
                t = rng.random()
                grappes.append((P - d * t + np.array((rng.normal(0, ray), rng.normal(0, ray), -ray - 0.28)), d))
    return x, {"ecorce": ecorce, "grappes": grappes, "poses": poses, "espece": "chene"}


def aile(x, c, avant, haut, ouvert, e, rng, ton_=None):
    """Un monarque : deux ailes orange cernées de noir, ouvertes d'un angle « ouvert ». ton_ : revers terne d'ailes fermées."""
    avant = avant / (np.linalg.norm(avant) + 1e-9)
    cote = np.cross(avant, haut)
    cote /= np.linalg.norm(cote) + 1e-9
    haut = np.cross(cote, avant)
    orange = lin(0.90, 0.20, 0.004) * rng.uniform(0.8, 1.25) if ton_ is None else ton_
    noir = lin(0.012, 0.008, 0.006)
    avant_aile = ((0.011, 0.0), (0.030, 0.028), (0.041, 0.056), (0.026, 0.063), (0.006, 0.048), (-0.003, 0.014))
    arriere = ((0.0, 0.0), (-0.002, 0.028), (-0.016, 0.041), (-0.030, 0.032), (-0.031, 0.014), (-0.014, 0.0))
    blanc = lin(0.85, 0.83, 0.74)
    for s in (1, -1):
        w = cote * s * math.cos(ouvert) + haut * math.sin(ouvert)
        dessus = haut * 0.0007 * e
        for contour, ton in ((avant_aile, 1.0), (arriere, 1.2)):
            V = [c + avant * a * e + w * b * e for a, b in contour]
            W = [c + (v - c) * 0.84 for v in V]                       # l'orange en dedans, jusqu'au corps : une seule aile
            x.ajoute(W, [(0, 1, 2), (0, 2, 3), (0, 3, 5), (5, 3, 4)], orange * ton, 0)
            x.ajoute(V + W, [(k, (k + 1) % 6, 6 + (k + 1) % 6, 6 + k) for k in range(6)], noir, 0)
            for k in (1, 2, 3, 4):                                    # les nervures
                t = W[k] - c
                q = np.cross(t, haut)
                q *= 0.0008 * e / (np.linalg.norm(q) + 1e-9)
                for h in (dessus, -dessus):
                    x.ajoute([c + q + h, W[k] + h, c - q + h], [(0, 1, 2)], noir, 0)
            for k, f in ((1, 0.5), (2, 0.25), (2, 0.75), (3, 0.5)):   # les points blancs du liseré
                m = (V[k] + (V[k + 1] - V[k]) * f) * 0.92 + c * 0.08
                a_, b_ = avant * 0.0017 * e, w * 0.0017 * e
                for h in (dessus, -dessus):
                    x.ajoute([m + a_ + h, m + b_ + h, m - a_ + h, m - b_ + h], [(0, 1, 2, 3)], blanc, 0)
    d = cote * 0.0028 * e
    x.ajoute([c + avant * 0.016 * e, c + d, c - avant * 0.024 * e, c - d], [(0, 1, 2, 3)], noir, 0)
    for s in (1, -1):                                                 # les antennes
        b = c + avant * 0.015 * e
        f = b + avant * 0.018 * e + cote * s * 0.009 * e + haut * 0.004 * e
        x.ajoute([b + d * 0.2, f, b - d * 0.2], [(0, 1, 2)], noir, 0)


REVERS = (lin(0.72, 0.27, 0.030), lin(0.55, 0.23, 0.050), lin(0.82, 0.36, 0.055), lin(0.42, 0.20, 0.060))


def grappe_monarques(nom, rng, n=330, rayon=0.17):
    """Grappe d'hivernage : un fuseau pendant de papillons serrés les uns sur les autres en écailles, tête en haut, ailes
    fermées montrant leur revers ; quelques-uns s'ouvrent au soleil. Un rameau sombre au cœur."""
    x = M()
    x.tube([(0, 0, -0.02), (0.01, -0.01, -0.3), (0, 0.01, -0.5)], [0.012, 0.05, 0.015], 7, lin(0.10, 0.045, 0.010))
    for k in range(n):
        h = (k + rng.random()) / n                                    # 0 en haut, 1 à la pointe
        a = k * 2.39996 + rng.uniform(-0.3, 0.3)
        r = rayon * (0.3 + 0.7 * math.sin(math.pi * min(0.9, h * 0.85 + 0.1))) * rng.uniform(0.72, 1.05)
        if k % 3 == 0:
            r *= 0.45                                                 # au cœur, pour que le jour ne traverse pas
        dehors = np.array((math.cos(a), math.sin(a), 0.0))
        c = dehors * r + (0, 0, -h * 0.6 - 0.02)
        ouvert = rng.random() < 0.08
        avant = np.array((-dehors[0] * 0.25 + rng.normal(0, 0.18), -dehors[1] * 0.25 + rng.normal(0, 0.18), 1.0))
        # ailes fermées : le plan de l'aile dépasse vers le dehors, presque radial ; ouvertes : à plat contre la grappe
        cote = np.cross((0, 0, 1.0), dehors)
        haut_ = dehors + cote * rng.normal(0, 1.1) if k % 3 else rng.normal(0, 1, 3)
        aile(x, c, avant, haut_, rng.uniform(0.2, 0.55) if ouvert else rng.uniform(1.40, 1.54), rng.uniform(1.0, 1.25), rng,
             None if ouvert else REVERS[rng.integers(4)] * rng.uniform(0.8, 1.15))
    return x


def plaque_monarques(nom, rng, n=34, rayon=0.24):
    """Papillons posés serrés sur l'écorce (plan x-y, normale +z), la plupart ailes fermées."""
    x = M()
    for _ in range(n):
        a, r = rng.uniform(0, 6.283), rayon * math.sqrt(rng.random())
        an = rng.normal(1.5708, 0.35)
        ouvert = rng.random() < 0.12
        aile(x, np.array((r * math.cos(a), r * math.sin(a) * 1.6, 0.012 + rng.random() * 0.02)), np.array((math.cos(an), math.sin(an), 0.0)),
             np.array((0, 0, 1.0)), rng.uniform(0.05, 0.4) if ouvert else rng.uniform(1.25, 1.5), rng.uniform(1.2, 1.45), rng,
             None if ouvert else REVERS[rng.integers(4)] * rng.uniform(0.8, 1.2))
    return x


def volant(nom, rng):
    x = M()
    aile(x, np.zeros(3), np.array((1.0, 0, 0)), np.array((0, 0, 1.0)), 0.55, 1.4, rng)
    return x


# ------------------------------------------------------------------ objets
def butte(nom, p, rng, loin=False):
    x = M()
    R, H = p["r"], p["h"]
    n = 28
    profil = ((1.0, -0.06), (0.82, 0.10), (0.58, 0.50), (0.36, 0.86), (0.27, 1.0), (0.20, 0.95), (0.14, 0.55), (0.08, 0.22))
    terre = lin(0.165, 0.092, 0.038)
    V, C = [], []
    for i, (q, z) in enumerate(profil):
        for j in range(n):
            a = 6.283 * j / n
            b = 1 + 0.13 * math.sin(a * 3 + i) * (i < 4) + rng.normal(0, 0.035)
            V.append((R * q * b * math.cos(a), R * q * b * math.sin(a), H * z + rng.normal(0, 0.008)))
            C.append(terre * (0.02 if i == 7 else 0.07 if i == 6 else 1.0 + rng.normal(0, 0.1) if i else 0.8))
    V.append((0, 0, H * 0.25))
    C.append(terre * 0.02)
    F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(profil) - 1) for j in range(n)]
    F += [((len(profil) - 1) * n + j, (len(profil) - 1) * n + (j + 1) % n, len(V) - 1) for j in range(n)]
    x.ajoute(V, F, np.array(C), 0)
    for _ in range(90):                                        # mottes rejetées
        a, q = rng.uniform(0, 6.283), rng.uniform(0.18, 1.05)
        z = H * max(0, 1 - q) ** 0.9
        o = np.array((R * q * math.cos(a), R * q * math.sin(a), z))
        s = rng.uniform(0.008, 0.028)
        x.ajoute([o + (s, 0, 0), o + (-s / 2, s * 0.8, 0), o + (-s / 2, -s * 0.8, 0), o + (0, 0, s)], [(0, 1, 3), (1, 2, 3), (2, 0, 3)], terre * rng.uniform(0.7, 1.3), 0)
    return x


def piquet(nom, p, rng, loin=False):
    """Piquet de cèdre fendu, gris, un peu tordu ; fentes en tête."""
    x = M()
    H, r = p["h"], p["r"]
    cotes = 6 if loin else 9
    Z = np.linspace(-0.25, H, 6)
    bosse = 1 + rng.normal(0, 0.13, (1, cotes)) + rng.normal(0, 0.05, (6, cotes))
    P = [(rng.normal(0, 0.012), rng.normal(0, 0.012), z) for z in Z]
    gris = lin(1.0, 0.86, 0.70)
    x.tube(P, [r * 1.12, r * 1.05, r, r * 0.97, r * 0.93, r * 0.86], cotes, gris, 1, 0.6, np.broadcast_to(bosse, (6, cotes)))
    top = np.array(P[-1])
    V = [top + (r * 0.86 * bosse[0, j % cotes] * math.cos(6.283 * j / cotes), r * 0.86 * bosse[0, j % cotes] * math.sin(6.283 * j / cotes), 0) for j in range(cotes)]
    V.append(top + (rng.normal(0, 0.01), rng.normal(0, 0.01), rng.uniform(0.01, 0.04)))
    x.ajoute(V, [(j, (j + 1) % cotes, cotes) for j in range(cotes)], gris * 0.8, 1, np.array(V)[:, :2] * 3)
    return x


def caillou(nom, p, rng, loin=False):
    x = M()
    R = p["r"]
    n, m = 14, 8
    V, C = [], []
    k = rng.normal(0, 1, (4, 3))
    for i in range(m):
        th = -1.3 + 2.87 * i / (m - 1)
        for j in range(n):
            ph = 6.283 * j / n
            d = np.array((math.cos(th) * math.cos(ph), math.cos(th) * math.sin(ph), math.sin(th)))
            b = 1 + 0.28 * sum(math.sin(3 * float(d @ k[q]) + q) for q in range(4)) / 4 + rng.normal(0, 0.03)
            V.append(d * R * b * np.array((1.2, 0.95, 0.55)) + (0, 0, R * 0.16))
            C.append(lin(0.23, 0.21, 0.17) * rng.uniform(0.8, 1.2))
    F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(m - 1) for j in range(n)]
    F.append(tuple((m - 1) * n + j for j in range(n)))
    x.ajoute(V, F, np.array(C), 0)
    return x


def bouse(nom, p, rng, loin=False):
    x = M()
    R = p["r"]
    n = 12
    V = []
    for q, z in ((1.0, 0.0), (0.8, 0.035), (0.45, 0.05), (0.3, 0.075)):
        V += [(R * q * math.cos(6.283 * j / n) * (1 + rng.normal(0, 0.09)), R * q * math.sin(6.283 * j / n) * (1 + rng.normal(0, 0.09)), z + rng.normal(0, 0.004)) for j in range(n)]
    V.append((0, 0, 0.08))
    F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(3) for j in range(n)]
    F += [(3 * n + j, 3 * n + (j + 1) % n, 4 * n) for j in range(n)]
    x.ajoute(V, F, lin(0.045, 0.028, 0.012), 0)
    return x


def branche(nom, p, rng, loin=False):
    x = M()
    L = p["L"]
    P = courbe((-L / 2, 0, 0.07), (1, 0.1, 0.0), L, 7, rng, 0.0, 0.16)
    P[:, 2] = np.clip(P[:, 2], 0.035, 0.22)
    c = lin(0.55, 0.48, 0.40)
    x.tube(P, np.linspace(0.065, 0.02, 8), 7, c, 2, 0.5)
    for i in (2, 3, 5, 6):
        Q = courbe(P[i], (rng.normal(0.4, 0.3), rng.choice((-1, 1)), rng.uniform(0, 0.4)), rng.uniform(0.3, 0.8), 4, rng, -0.04, 0.2)
        Q[:, 2] = np.maximum(Q[:, 2], 0.02)
        x.tube(Q, np.linspace(0.028, 0.006, 5), 5, c, 2, 0.3)
    return x


FABRIQUES = {"herbe": (herbe, ["feuille"]), "herbe_haute": (herbe_haute, ["feuille"]), "herbe_seche": (herbe_seche, ["mat"]),
             "tapis": (tapis, ["feuille"]), "couchee": (couchee, ["feuille"]), "gravier": (gravier, ["terre"]),
             "lupin": (lupin, ["feuille", "petale"]), "marguerite": (marguerite, ["feuille", "petale"]),
             "asclepiade": (asclepiade, ["feuille", "petale"]), "jonc": (jonc, ["feuille", "petale", "petale", "mat"]),
             "buisson": (buisson, ["feuille", "petale"]), "arbre": (arbre, ["feuille", "petale", "ecorce_chene"]),
             "chene_monarques": (chene_monarques, ["feuille", "petale", "ecorce_chene"]), "butte": (butte, ["terre"]),
             "piquet": (piquet, ["mat", "bois"]), "caillou": (caillou, ["terre"]), "bouse": (bouse, ["terre"]), "branche": (branche, ["mat", "mat", "ecorce"])}
AVEC_LOIN = {"tapis", "herbe", "herbe_haute", "lupin", "marguerite", "buisson", "arbre", "chene_monarques", "piquet"}


def build(nom, fiche):
    """(objet, objet lointain ou None, points utiles du modèle)."""
    f, noms = FABRIQUES[fiche["fab"]]
    ms = [mats()[n] for n in noms]
    if fiche["fab"] == "arbre" and fiche["genre"] != "chene":
        ms = [mats()["feuille"], mats()["petale"], mats()["ecorce"]]
    res = f(nom, fiche, rngd(nom))
    x, pts = res if isinstance(res, tuple) else (res, {})
    plat = fiche["fab"] in ("piquet", "caillou", "gravier", "gravier_rouge")

    def finir(x_, pts_, nom_, l):
        ob_ = x_.objet(nom_, ms, not plat)
        if pts_.get("poses"):
            f_ = mats()["chene" if pts_["espece"] == "chene" else "feuille"]
            ramure.feuillage(ob_, pts_["espece"], l, pts_["poses"], M, [f_, mats()["mat"]])
        return ob_

    ob = finir(x, pts, nom, False)
    loin = None
    if fiche["fab"] in AVEC_LOIN and fiche["loin"] != 0:
        res = f(nom, fiche, rngd(nom), True)
        xl, pl = res if isinstance(res, tuple) else (res, {})
        loin = finir(xl, pl, nom + "_loin", True)
    return ob, loin, pts


# ------------------------------------------------------------------ forêts (module à part, mêmes conventions)
import foret  # noqa: E402

FABRIQUES.update(foret.FABRIQUES)
AVEC_LOIN |= foret.AVEC_LOIN

# ------------------------------------------------------------------ désert : grès, puis plantes
import desert  # noqa: E402
import desert_plantes  # noqa: E402

for _m in (desert, desert_plantes):
    FABRIQUES.update(_m.FABRIQUES)
    AVEC_LOIN |= _m.AVEC_LOIN
