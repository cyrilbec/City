"""Vues à hauteur d'œil de la grande carte, sans Unreal ni export : le relief et les plantes de monde.npz dans Blender (EEVEE).

    blender -b --factory-startup --python-exit-code 1 -P tools/carte_vues.py -- <dossier de monde.npz> <sortie> [--vues a,b] [--taille 1280]

Les vues sont dans monde/commun/relief.json (« vues » : xy, cap en degrés depuis l'est, hauteur, champ, portée en m). Aperçu : le sol
n'a que ses couleurs, les arbres sont des silhouettes ; pour juger les formes, les masses et les points de vue.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np

RACINE = Path(__file__).resolve().parent.parent
a = argparse.ArgumentParser()
a.add_argument("carte")
a.add_argument("sortie")
a.add_argument("--vues", default="")
a.add_argument("--taille", type=int, default=1280)
o = a.parse_args(sys.argv[sys.argv.index("--") + 1:])
D = json.loads((RACINE / "monde" / "commun" / "relief.json").read_text(encoding="utf-8"))
M = json.loads((Path(o.carte) / "monde.json").read_text(encoding="utf-8"))
Z = np.load(Path(o.carte) / "monde.npz")
H, EAU, SOL, CEAU, VEG, GENRE = Z["h"], Z["eau"], Z["sol"], Z["ceau"], Z["veg"], Z["genre"]
X0, Y0, P = M["boite"][0], M["boite"][1], M["pas"]
NY, NX = H.shape
ESP = M["especes"]
FORMES = {  # espèce : forme, hauteur, largeur, couleur
    "epicea": ("cone", 17, 5.5, (.030, .055, .028)), "pin_vent": ("cone", 7, 4, (.05, .075, .035)), "sequoia": ("cone", 48, 12, (.035, .055, .025)),
    "erable": ("boule", 14, 11, (.42, .10, .02)), "chene_dore": ("boule", 14, 12, (.46, .24, .03)), "bouleau": ("boule", 13, 7, (.40, .32, .05)),
    "chene": ("boule", 14, 13, (.07, .11, .03)), "pin_haut": ("cone", 20, 7, (.045, .075, .03)), "cypres": ("cone", 20, 7, (.06, .08, .03)),
    "chene_vert": ("boule", 13, 17, (.05, .08, .025)), "saule": ("boule", 10, 9, (.11, .15, .05)), "genevrier": ("boule", 4, 4, (.05, .07, .035)),
    "pin_parasol": ("boule", 11, 9, (.05, .08, .03)), "rocher": ("roc", 2.4, 3.4, (.19, .175, .155)), "sauge": ("boule", 1, 1.4, (.17, .19, .13)),
    "lupin_alpin": ("boule", .6, 1.6, (.17, .11, .36)), "marguerite": ("boule", .5, 1.4, (.6, .58, .42)), "lupin": ("boule", .8, 1.6, (.16, .11, .38)),
    "coreopsis": ("boule", .6, 1.6, (.62, .40, .03)), "rudbeckie": ("boule", .6, 1.6, (.60, .33, .03)), "rose": ("boule", .8, 1.6, (.5, .16, .2)),
    "fougere": ("boule", .9, 1.8, (.09, .15, .04)), "roseau": ("boule", 1.8, 1.6, (.24, .24, .10))}


def lineaire(c):
    c = c.astype(np.float32) / 255.0
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def lit(x, y):
    i, j = np.clip((y - Y0) / P, 0, NY - 1.001), np.clip((x - X0) / P, 0, NX - 1.001)
    p, q = i.astype(int), j.astype(int)
    u, v = i - p, j - q
    return (H[p, q] * (1 - v) + H[p, q + 1] * v) * (1 - u) + (H[p + 1, q] * (1 - v) + H[p + 1, q + 1] * v) * u


def matiere(nom, attribut=None, couleur=None, rugosite=.95, brume=None):
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    b.inputs["Roughness"].default_value = rugosite
    b.inputs["Specular IOR Level"].default_value = .15 if rugosite > .5 else .5
    if attribut:
        c = n.new("ShaderNodeAttribute")
        c.attribute_name = attribut
        t = n.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value, t.inputs["Detail"].default_value = .35, 8
        g = n.new("ShaderNodeNewGeometry")
        l.new(g.outputs["Position"], t.inputs["Vector"])
        x = n.new("ShaderNodeMix")
        x.data_type, x.blend_type = "RGBA", "OVERLAY"
        x.inputs["Factor"].default_value = .45
        l.new(c.outputs["Color"], x.inputs["A"])
        l.new(t.outputs["Fac"], x.inputs["B"])
        l.new(x.outputs["Result"], b.inputs["Base Color"])
        bo = n.new("ShaderNodeBump")
        bo.inputs["Strength"].default_value, bo.inputs["Distance"].default_value = .7, 1.2
        l.new(t.outputs["Fac"], bo.inputs["Height"])
        l.new(bo.outputs["Normal"], b.inputs["Normal"])
    else:
        b.inputs["Base Color"].default_value = (*couleur, 1)
    # brume d'altitude : l'air bleuit avec la distance
    d = n.new("ShaderNodeCameraData")
    e = n.new("ShaderNodeMath")
    e.operation = "DIVIDE"
    e.inputs[1].default_value = -9500
    l.new(d.outputs["View Distance"], e.inputs[0])
    ex = n.new("ShaderNodeMath")
    ex.operation = "EXPONENT"
    l.new(e.outputs[0], ex.inputs[0])
    em = n.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (.44, .60, .80, 1)
    em.inputs["Strength"].default_value = .95
    mi = n.new("ShaderNodeMixShader")
    l.new(ex.outputs[0], mi.inputs[0])
    l.new(em.outputs[0], mi.inputs[1])
    l.new(b.outputs[0], mi.inputs[2])
    l.new(mi.outputs[0], n["Material Output"].inputs["Surface"])
    return m


def grille(nom, i, j, haut, coul, mat, masque=None):
    ny, nx = len(i), len(j)
    x, y = np.meshgrid(X0 + j * P, Y0 + i * P)
    co = np.column_stack([x.ravel(), y.ravel(), haut.ravel()]).astype(np.float32)
    k = np.arange(ny * nx).reshape(ny, nx)
    q = np.stack([k[:-1, :-1], k[:-1, 1:], k[1:, 1:], k[1:, :-1]], -1).reshape(-1, 4)
    if masque is not None:
        q = q[masque[:-1, :-1].ravel() | masque[1:, 1:].ravel() | masque[:-1, 1:].ravel() | masque[1:, :-1].ravel()]
    me = bpy.data.meshes.new(nom)
    me.vertices.add(len(co))
    me.vertices.foreach_set("co", co.ravel())
    me.loops.add(q.size)
    me.loops.foreach_set("vertex_index", q.ravel())
    me.polygons.add(len(q))
    me.polygons.foreach_set("loop_start", np.arange(0, q.size, 4))
    me.polygons.foreach_set("use_smooth", np.ones(len(q), bool))
    me.update(calc_edges=True)
    at = me.color_attributes.new("sol", "FLOAT_COLOR", "POINT")
    at.data.foreach_set("color", np.column_stack([lineaire(coul).reshape(-1, 3), np.ones(len(co))]).astype(np.float32).ravel())
    me.materials.append(mat)
    ob = bpy.data.objects.new(nom, me)
    bpy.context.collection.objects.link(ob)


def silhouette(forme, rng):
    """Gabarit dans un cube de 1 m centré à l'origine : conifère à étages, feuillu en masses, touffe de brins, bloc."""
    bouts = []

    def solide(ajoute, taille, place, bruit, **k):
        ajoute(location=(0, 0, 0), **k)
        b = bpy.context.object
        v = np.array([p.co[:] for p in b.data.vertices], np.float32)
        v = v * (1 + rng.uniform(-bruit, bruit, v.shape)) * taille + place
        q = [list(p.vertices) for p in b.data.polygons]
        bpy.data.objects.remove(b)
        bouts.append((v, np.array([[c[0], c[k], c[k + 1]] for c in q for k in range(1, len(c) - 1)])))

    cone, boule = bpy.ops.mesh.primitive_cone_add, bpy.ops.mesh.primitive_ico_sphere_add
    if forme == "cone":
        for k in range(6):
            r = 1.0 - k * .155
            solide(cone, (r, r, .34), (0, 0, -.27 + k * .125), .13, vertices=9, radius1=.5, depth=1)
        solide(cone, (.07, .07, .3), (0, 0, -.38), 0, vertices=5, radius1=.5, radius2=.5, depth=1)
    elif forme == "boule":
        for k in range(8):
            a, r = k * 2.4, .27 if k else 0
            t = rng.uniform(.40, .56)
            solide(boule, (t, t, t * .8), (math.cos(a) * r, math.sin(a) * r, .12 + rng.uniform(-.14, .2)), .15, subdivisions=2, radius=.5)
        solide(cone, (.09, .09, .5), (0, 0, -.27), 0, vertices=6, radius1=.5, radius2=.35, depth=1)
    elif forme == "touffe":
        for k in range(26):
            a, r = rng.uniform(0, 6.28), rng.uniform(.05, .5)
            solide(cone, (.055, .055, rng.uniform(.6, 1)), (math.cos(a) * r, math.sin(a) * r, 0), .2, vertices=3, radius1=.5, radius2=.35, depth=1)
    else:
        solide(boule, 1, 0, .2, subdivisions=2, radius=.5)
    n, V, F = 0, [], []
    for v, q in bouts:
        V.append(v), F.append(q + n)
        n += len(v)
    return np.vstack(V).astype(np.float32), np.vstack(F)


def plantes(cx, cy, cap, champ, portee):
    d = np.hypot(VEG[:, 1] - cx, VEG[:, 2] - cy)
    an = np.abs((np.arctan2(VEG[:, 2] - cy, VEG[:, 1] - cx) - cap + np.pi) % (2 * np.pi) - np.pi)
    vu = (d < portee) & ((an < champ * .75) | (d < 60)) & (d > 14)
    rng = np.random.default_rng(5)
    for n, e in enumerate(ESP):
        if e not in FORMES:
            continue
        forme, ht, lg, c = FORMES[e]
        v = VEG[vu & (VEG[:, 0] == n) & (d < (3000 if ht > 3 else 500))]
        if not len(v):
            continue
        bv, bf = silhouette(forme if ht > 3 or forme == "roc" else "touffe", rng)
        s_, l_ = v[:, 4], v[:, 5]
        L, HT = lg * s_, ht * s_
        ca, sa = np.cos(l_), np.sin(l_)
        co = np.empty((len(v), len(bv), 3), np.float32)
        co[..., 0] = v[:, 1, None] + L[:, None] * (bv[None, :, 0] * ca[:, None] - bv[None, :, 1] * sa[:, None])
        co[..., 1] = v[:, 2, None] + L[:, None] * (bv[None, :, 0] * sa[:, None] + bv[None, :, 1] * ca[:, None])
        co[..., 2] = lit(v[:, 1], v[:, 2])[:, None] + HT[:, None] * (bv[None, :, 2] + (.5 if forme != "roc" else .2))
        fa = (bf[None] + (np.arange(len(v)) * len(bv))[:, None, None]).reshape(-1, 3)
        me = bpy.data.meshes.new(e)
        me.vertices.add(co.size // 3)
        me.vertices.foreach_set("co", co.ravel())
        me.loops.add(fa.size)
        me.loops.foreach_set("vertex_index", fa.ravel())
        me.polygons.add(len(fa))
        me.polygons.foreach_set("loop_start", np.arange(0, fa.size, 3))
        me.update(calc_edges=True)
        me.materials.append(matiere(e, couleur=c))
        bpy.context.collection.objects.link(bpy.data.objects.new(e, me))


def niveaux(e, h):
    """Au bord de l'eau, le niveau de la case mouillée voisine (sans lui, la nappe plongeait à zéro)."""
    e = e.copy()
    for _ in range(3):
        v = np.full((4,) + e.shape, np.nan, np.float32)
        v[0, 1:], v[1, :-1], v[2, :, 1:], v[3, :, :-1] = e[:-1], e[1:], e[:, :-1], e[:, 1:]
        n = np.isfinite(v).sum(0)
        e = np.where(np.isnan(e) & (n > 0), np.nansum(v, 0) / np.maximum(n, 1), e)
    return np.where(np.isnan(e), h - 3, e)


def ligne(pts, demi, mat, dz=.25):
    p = np.asarray(pts, float)
    g = np.gradient(p[:, :2], axis=0)
    g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-6)
    n = np.column_stack([-g[:, 1], g[:, 0]])
    co = np.vstack([np.column_stack([p[:, :2] + n * demi, p[:, 2] + dz]), np.column_stack([p[:, :2] - n * demi, p[:, 2] + dz])])
    k = len(p)
    me = bpy.data.meshes.new("ligne")
    me.from_pydata(co.tolist(), [], [(i, i + 1, k + i + 1, k + i) for i in range(k - 1)])
    me.materials.append(mat)
    bpy.context.collection.objects.link(bpy.data.objects.new("ligne", me))


def vue(v):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 16
    sc.eevee.use_shadows = True
    sc.eevee.shadow_pool_size = "1024"                                     # réserve trop petite : des pans entiers sortaient noirs
    cx, cy = v["xy"]
    cap, champ = math.radians(v["cap"]), math.radians(v.get("champ", 75))
    portee = v.get("portee", 6000)
    sol_, eau_ = matiere("sol", "sol"), matiere("eau", couleur=(.018, .055, .075), rugosite=.06)
    # près : la grille entière ; loin : une case sur 4
    ci, cj = (cy - Y0) / P, (cx - X0) / P
    vus = []
    for r, pas, trou in ((1100, 1, 0), (portee, 4, 1030)):
        R = r / P
        i = np.arange(max(0, int(ci - R) // 4 * 4), min(NY, int(ci + R)), pas)
        j = np.arange(max(0, int(cj - R) // 4 * 4), min(NX, int(cj + R)), pas)
        X, Y = np.meshgrid(X0 + j * P, Y0 + i * P)
        m = np.maximum(np.abs(X - cx), np.abs(Y - cy)) >= trou                # tout le tour : un terrain coupé au bord du champ portait une ombre droite
        f = np.ix_(i, j)
        h = H[f].astype(np.float32).copy()
        if pas == 4:
            h -= 1.5
        grille("sol%d" % pas, i, j, h, SOL[f], sol_, m)
        e = EAU[f]
        w = ~np.isnan(e)
        if (w & m).any():
            grille("eau%d" % pas, i, j, niveaux(e, h) + (0 if pas == 1 else -.5), CEAU[f], eau_, m & w)
    plantes(cx, cy, cap, champ, portee)
    rail_ = matiere("rail", couleur=(.10, .075, .06))
    for l in M["rail"]:
        p = np.asarray(l, float)
        p = p[np.hypot(p[:, 0] - cx, p[:, 1] - cy) < portee]
        if len(p) > 3:
            cou = np.flatnonzero(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1) > 80)
            for q in np.split(p, cou + 1):
                if len(q) > 3:
                    ligne(q, 1.8, rail_, .5)
    bois = matiere("bois", couleur=(.16, .10, .06))
    for b in M["ponts"]:
        if b["genre"] == "rail" and "piles" in b:
            for x, y, zb, zh in b["piles"]:
                if math.hypot(x - cx, y - cy) < portee:
                    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, (zb + zh) / 2), scale=(2.2, 2.2, max(zh - zb, .1)))
                    bpy.context.object.data.materials.append(bois)
    s = bpy.data.lights.new("soleil", "SUN")
    s.energy, s.angle, s.color = 3.6, .009, (1, .90, .76)
    s.shadow_maximum_resolution = .5
    so = bpy.data.objects.new("soleil", s)
    az, el = math.radians(v.get("soleil", [215, 28])[0]), math.radians(v.get("soleil", [215, 28])[1])
    from mathutils import Vector
    so.rotation_euler = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))).to_track_quat("Z", "Y").to_euler()
    bpy.context.collection.objects.link(so)
    w = bpy.data.worlds.new("ciel")
    sc.world = w
    w.use_nodes = True
    n, l = w.node_tree.nodes, w.node_tree.links
    c, sx, r = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeValToRGB")
    l.new(c.outputs["Generated"], sx.inputs[0])
    l.new(sx.outputs["Z"], r.inputs[0])
    r.color_ramp.elements[0].color, r.color_ramp.elements[0].position = (.52, .67, .84, 1), .0
    r.color_ramp.elements[1].color, r.color_ramp.elements[1].position = (.10, .25, .58, 1), .55
    l.new(r.outputs[0], n["Background"].inputs[0])
    n["Background"].inputs[1].default_value = .85
    cam = bpy.data.cameras.new("cam")
    cam.angle, cam.clip_end, cam.clip_start = champ, 30000, .3
    co = bpy.data.objects.new("cam", cam)
    z = float(lit(np.array([cx]), np.array([cy]))[0])
    e = EAU[int(round(ci)), int(round(cj))]
    co.location = (cx, cy, (z if np.isnan(e) else max(z, float(e))) + v.get("hauteur", 1.7))
    co.rotation_euler = (math.radians(90 + v.get("plongee", 0)), 0, cap - math.pi / 2)
    bpy.context.collection.objects.link(co)
    sc.camera = co
    sc.render.resolution_x, sc.render.resolution_y = o.taille, int(o.taille * 9 / 16)
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.image_settings.file_format = "JPEG"
    sc.render.filepath = str((Path(o.sortie) / (v["id"] + ".jpg")).resolve())
    bpy.ops.render.render(write_still=True)
    print("vue", v["id"], flush=True)


Path(o.sortie).mkdir(parents=True, exist_ok=True)
choix = [x for x in o.vues.split(",") if x]
for v in D["vues"]:
    if not choix or v["id"] in choix:
        vue(v)
