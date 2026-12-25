"""Portraits de l'habitation : bustes de personnages Rocketbox (déjà dans assets/people, MIT) éclairés comme en atelier, habillés
et repeints « à l'huile » (lissage par plages, vernis brun, craquelures). Aucune personne réelle. Sortie : out/fleuve/ue/toiles/portraitK/diff.png.

    blender -b --factory-startup --python-exit-code 1 -P tools/fleuve_portraits.py          # --essai : planche des visages disponibles
"""
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

RACINE = Path(__file__).resolve().parent.parent
GENS = RACINE / "assets" / "people"
SORTIE = RACINE / "out" / "fleuve" / "ue" / "toiles"
# personnage, habit (couleur), col (dentelle blanche ou cravate), fond, rotation de la tête vers le peintre
CHOIX = [("Male_Adult_03", (.012, .011, .012), "cravate", (.060, .034, .018), 22),
         ("Female_Adult_05", (.085, .010, .012), "dentelle", (.030, .034, .022), -18),
         ("Male_Adult_12", (.016, .020, .032), "cravate", (.075, .045, .022), -25),
         ("Female_Adult_11", (.010, .030, .022), "dentelle", (.050, .028, .020), 16),
         ("Female_Adult_02", (.012, .010, .014), "dentelle", (.070, .048, .028), 24)]
L, H = 480, 620


def lit(nom):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(GENS / nom / f"{nom}.fbx"), use_anim=False)
    obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in obs:
        for s in o.material_slots:
            m = s.material
            if not m:
                continue
            part = next((q for q in ("head", "body", "opacity") if q in m.name.lower()), "body")
            col = next((GENS / nom).glob(f"*_{part}_color.tga"), None)
            m.use_nodes = True
            t = m.node_tree
            t.nodes.clear()
            out, b = t.nodes.new("ShaderNodeOutputMaterial"), t.nodes.new("ShaderNodeBsdfPrincipled")
            t.links.new(b.outputs[0], out.inputs[0])
            b.inputs["Roughness"].default_value = .55
            if col:
                im = t.nodes.new("ShaderNodeTexImage")
                im.image = bpy.data.images.load(str(col))
                t.links.new(im.outputs[0], b.inputs["Base Color"])
                if part == "opacity":
                    t.links.new(im.outputs[1], b.inputs["Alpha"])
    return obs


def tete(obs):
    """Centre de la tête et sens du regard : moyenne des sommets des faces au matériau « head »."""
    P, N = [], []
    for o in obs:
        dg = bpy.context.evaluated_depsgraph_get()
        me = o.evaluated_get(dg).to_mesh()
        rangs = {i for i, s in enumerate(o.material_slots) if s.material and "head" in s.material.name.lower()}
        for p in me.polygons:
            if p.material_index in rangs:
                P.append(o.matrix_world @ p.center)
    P = np.array(P)
    haut = P[:, 2].max()
    T = P[P[:, 2] > haut - .24]
    return Vector(((T[:, 0].min() + T[:, 0].max()) / 2, (T[:, 1].min() + T[:, 1].max()) / 2, haut - .125)), T


def peint(nom, lacet, fichier):
    obs = lit(nom)
    c, T = tete(obs)
    sc = bpy.context.scene
    cam = bpy.data.cameras.new("c")
    cam.lens = 135
    co = bpy.data.objects.new("c", cam)
    sc.collection.objects.link(co)
    a = math.radians(lacet)
    d = 2.25
    co.location = c + Vector((math.sin(a) * d, -math.cos(a) * d, .04))
    co.rotation_euler = (c + Vector((0, 0, -.075)) - co.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = co
    for pos, puissance, taille, teinte in (((-1.1, -1.0, .75), 24, .6, (1., .86, .66)), ((1.3, -.9, .0), 4, 1.4, (.75, .80, .95)), ((.6, .8, .5), 14, .5, (1., .8, .55))):
        la = bpy.data.lights.new("l", "AREA")
        la.energy, la.size, la.color = puissance, taille, teinte
        lo = bpy.data.objects.new("l", la)
        sc.collection.objects.link(lo)
        lo.location = c + Vector(pos)
        lo.rotation_euler = (-Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = L, H
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.filepath = str(fichier)
    bpy.ops.render.render(write_still=True)
    # où tombe le menton dans l'image : sert à habiller le buste
    from bpy_extras.object_utils import world_to_camera_view
    return 1.0 - world_to_camera_view(sc, co, c + Vector((0, -.07, -.105))).y


def bruit(g, h, w, pas):
    i, j = np.mgrid[0:h, 0:w]
    T = g.uniform(-1, 1, (h // pas + 3, w // pas + 3))
    u, v = i / pas, j / pas
    a, b = u.astype(int), v.astype(int)
    fu, fv = u - a, v - b
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    return (T[a, b] * (1 - fv) + T[a, b + 1] * fv) * (1 - fu) + (T[a + 1, b] * (1 - fv) + T[a + 1, b + 1] * fv) * fu


def plages(img, r):
    """Filtre de Kuwahara : chaque point prend la moyenne du quartier le plus uni, comme des touches posées à plat."""
    h, w, _ = img.shape
    P = np.pad(img, ((r, r), (r, r), (0, 0)), mode="edge").astype(np.float64)
    S = np.zeros((P.shape[0] + 1, P.shape[1] + 1, 3))
    S[1:, 1:] = P.cumsum(0).cumsum(1)
    lum = P @ np.array((.3, .55, .15))
    S2 = np.zeros(S.shape[:2])
    S2[1:, 1:] = (lum ** 2).cumsum(0).cumsum(1)
    S1 = np.zeros(S.shape[:2])
    S1[1:, 1:] = lum.cumsum(0).cumsum(1)
    n = (r + 1) ** 2
    boite = lambda T, y, x: T[y + r + 1, x + r + 1] - T[y, x + r + 1] - T[y + r + 1, x] + T[y, x]
    yy, xx = np.mgrid[0:h, 0:w]
    M, V = [], []
    for dy in (0, r):
        for dx in (0, r):
            y, x = yy + dy, xx + dx
            M.append(boite(S, y, x) / n)
            V.append(boite(S2, y, x) / n - (boite(S1, y, x) / n) ** 2)
    k = np.argmin(np.stack(V), 0)
    return np.take_along_axis(np.stack(M), k[None, :, :, None], 0)[0]


def habille(k, brut, menton, habit, col, fond):
    g = np.random.default_rng(1850 + k)
    im = bpy.data.images.load(str(brut))
    A = np.array(im.pixels[:], np.float32).reshape(H, L, 4)[::-1].copy()
    bpy.data.images.remove(im)
    U, V = np.meshgrid((np.arange(L) + .5) / L, (np.arange(H) + .5) / H)          # V vers le bas
    srgb = lambda c: np.where(np.asarray(c) <= .0031308, np.asarray(c) * 12.92, 1.055 * np.asarray(c) ** (1 / 2.4) - .055)
    n1, n2 = bruit(g, H, L, 60), bruit(g, H, L, 14)
    img = srgb(np.array(fond))[None, None] * (1.0 + .28 * n1 + .10 * n2)[..., None]
    img *= (1.0 + .55 * np.exp(-((U - .68) ** 2 / .09 + (V - .36) ** 2 / .10)))[..., None]         # halo derrière l'épaule
    a = A[..., 3:4]
    img = img * (1 - a) + A[..., :3] * a
    # le buste : habit d'époque aux épaules rondes, à la place des vêtements modernes
    cou = menton + .040
    x = np.abs(U - .5)
    ss = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - a) / (b - a), 0, 1))
    haut = .036 if col == "cravate" else .026                           # le col monte plus haut chez les hommes
    ligne = cou - haut + (haut - .004) * ss(.040, .150, x) + .072 * ss(.140, .260, x) + .075 * ss(.250, .350, x) + .9 * np.maximum(0, x - .340) ** 1.35 + .005 * n1
    corps = np.clip((V - ligne) / .006, 0, 1)
    ciel = img.copy()                                                  # le fond seul, pour effacer ce qui dépasse de l'habit
    ciel[:] = srgb(np.array(fond))[None, None] * (1.0 + .28 * n1 + .10 * n2)[..., None]
    ciel *= (1.0 + .55 * np.exp(-((U - .68) ** 2 / .09 + (V - .36) ** 2 / .10)))[..., None]
    dehors = np.clip((x - .125) / .012, 0, 1) * np.clip((V - cou + .030) / .008, 0, 1) * (1 - corps)
    img = img * (1 - dehors[..., None]) + ciel * dehors[..., None]
    du, dv, d = U - .5, V - (cou + .062), V - ligne
    plis = 1.0 + .22 * bruit(g, H, L, 46) + .12 * bruit(g, H, L, 19)
    plis *= 1.0 + np.clip(-du * 1.5, -.45, .6)                          # jour de gauche
    plis *= 1.0 + (1.1 if col != "cravate" else .7) * np.exp(-((d - .012) / .014) ** 2) * np.clip(.7 - du * 2.2, 0, 1)      # arête éclairée de l'épaule
    bras = .235 + .10 * np.clip(V - cou - .12, 0, 1)
    plis *= 1.0 - .55 * np.exp(-((x - bras) / .012) ** 2) * np.clip((d - .07) / .08, 0, 1)                                  # le bras se détache du buste
    plis *= 1.0 + .35 * np.exp(-((x - bras - .035) / .025) ** 2) * np.clip((d - .07) / .08, 0, 1)
    drap = srgb(np.array(habit))[None, None] * np.clip(plis, .25, 2.4)[..., None]
    img = img * (1 - corps[..., None]) + drap * corps[..., None]

    def pose(masque, couleur):
        nonlocal img
        m = np.clip(masque, 0, 1)[..., None]
        img = img * (1 - m) + np.asarray(couleur) * m

    def rond(a, b, ra, rb, doux=.25):
        return np.clip((1 - ((du - a) / ra) ** 2 - ((dv - b) / rb) ** 2) / doux, 0, 1)

    if col == "cravate":                                                # gilet, plastron, col montant, cravate de soie
        ouvre = np.clip(.105 * (1 - (dv - .0) / .30), 0, 1)
        gilet = np.clip((ouvre - x) / .006, 0, 1) * np.clip((dv - .005) / .01, 0, 1) * corps
        pose(gilet, np.array((.17, .13, .10))[None, None] * (1 - .25 * np.sin(U * 300) * np.sin(V * 300) + .2 * n2)[..., None])
        plastron = np.clip((ouvre * .55 - x) / .006, 0, 1) * np.clip((dv - .005) / .008, 0, 1) * corps
        pose(plastron, np.array((.74, .70, .60))[None, None] * (1 + .18 * bruit(g, H, L, 9) - .5 * np.clip(du * 6, -.2, .4))[..., None])
        for s in (-1, 1):
            pointe = np.clip((.024 - np.abs(du - s * .038 + s * dv * .45)) / .005, 0, 1) * np.clip((dv + .040) / .006, 0, 1) * np.clip((.040 - dv) / .006, 0, 1)
            pose(pointe, np.array((.80, .76, .66))[None, None] * (.9 + .12 * n2)[..., None])
            bord = du - s * (ouvre + .004)                              # les revers du col de l'habit, crantés
            large = .052 * np.clip(1 - np.abs(dv - .06) / .16, 0, 1) * np.where((dv > .035) & (dv < .055), .45, 1.0)
            revers = np.clip((large - s * bord) / .005, 0, 1) * np.clip((s * bord) / .005, 0, 1) * corps
            pose(revers, drap * (1.5 if s < 0 else 1.15) + .025)
            pose(revers * np.clip((.005 - np.abs(s * bord - large)) / .004, 0, 1), (.01, .008, .008))
        noeud = rond(0., .040, .058, .024) + rond(-.012, .085, .020, .045)
        pose(noeud, np.array((.050, .040, .048))[None, None] * (1 + .7 * bruit(g, H, L, 7) - 3 * du)[..., None])
    else:                                                              # berthe de dentelle le long des épaules, perles et camée
        bas = .070 + .006 * np.sin(U * 150) + .030 * np.clip(1 - x / .12, 0, 1)
        dent = np.clip((bas - d) / .008, 0, 1) * np.clip((d - .004) / .006, 0, 1) * np.clip((.30 - x) / .04, 0, 1) * corps
        jour = .62 + .26 * np.sin(U * 420 + V * 180) * np.sin(V * 470 - U * 160) + .12 * n2
        pose(.88 * dent * np.clip(jour, .2, 1), np.array((.80, .75, .63))[None, None] * (1 - .5 * np.clip(du * 2.2, -.2, .5))[..., None])
        pose(.7 * np.clip((.004 - np.abs(d - bas)) / .003, 0, 1) * np.clip((.30 - x) / .04, 0, 1), (.82, .77, .66))
        for i in range(27):                                             # le rang de perles
            a = math.radians(15 + 150 * i / 26)
            pa, pb = .070 * math.cos(a), -.045 + .072 * math.sin(a)
            pose(rond(pa, pb, .0085, .0066, .5), (.66, .62, .54))
            pose(rond(pa - .002, pb - .002, .0032, .0026, .5), (.95, .93, .86))
        pose(rond(0., .066, .024, .027, .2), (.55, .38, .13))
        pose(rond(0., .066, .015, .018, .3), (.72, .47, .35))
        pose(rond(-.003, .062, .006, .009, .5), (.86, .66, .52))
    # la peinture : touches, chaleur du vernis, bords assombris, craquelures
    img = np.clip(img, 0, 1)
    img = plages(img, 3) * .85 + img * .15
    img = img + (.022 * bruit(g, H, L, 3))[..., None] + (.012 * bruit(g, H, L, 2))[..., None]
    img = np.clip((img - .02) * 1.04, 0, 1) ** np.array((.96, 1.02, 1.14))
    img *= (1.0 - .62 * np.clip(((U - .5) ** 2 * 1.9 + (V - .42) ** 2 * 1.25 - .12) * 2.0, 0, 1))[..., None]
    craq = np.maximum(1 - np.abs(bruit(g, H, L, 17)) / .030, 0) * np.maximum(bruit(g, H, L, 70) + .3, 0)
    img = np.clip(img * (1 - .17 * np.clip(craq, 0, 1))[..., None], 0, 1)
    return img


def enregistre(img, f):
    f.parent.mkdir(parents=True, exist_ok=True)
    h, w, _ = img.shape
    o = bpy.data.images.new("o", w, h, alpha=True)
    o.pixels = np.dstack((img, np.ones((h, w))))[::-1].astype(np.float32).ravel()
    o.filepath_raw, o.file_format = str(f), "PNG"
    o.save()
    bpy.data.images.remove(o)


for k, (nom, habit, col, fond, lacet) in enumerate(CHOIX):
    d = SORTIE / f"portrait{k}"
    d.mkdir(parents=True, exist_ok=True)
    brut = d / "brut.png"
    menton = peint(nom, lacet, brut)
    enregistre(habille(k, brut, menton, habit, col, fond), d / "diff.png")
    print(f"[portraits] {k} {nom} menton {menton:.3f}", flush=True)
