"""Armes des États-Unis vers 1920 : accessoires de jeu (extérieur seul, sans mécanisme ni marque), un GLB squelettique par objet.

    blender -b --factory-startup --python-exit-code 1 -P blender/armes.py -- --out out/armes [--planche] [--seules revolver,canif]

Repère de chaque objet : x vers la bouche ou la pointe, z vers le haut, origine dans la main. Mètres.
Les textures sont calculées ici (aucun téléchargement) et embarquées dans les GLB.

Squelette : os `racine`, points d'attache `main_droite` (origine), `main_gauche` (main d'appui) et `bouche` (bouche ou pointe), un os par pièce
visible qui bouge (rigide, repos aux axes du monde). Animations de l'arme seule, 30 images/s : `tir`, `rearmer`, `recharger`, `ouvrir`, `fermer`.
Chaque arme reçoit sa texture propre (`armes_cuisson.py`). `--graines 1-5,12` fabrique des variantes (`armes_variantes.py`), écrites
`SK_arme_<nom>_g<graine>.glb` et décrites dans `<out>/referentiel_variantes.json`.
Une construction complète écrit aussi le référentiel `data/armes/referentiel.json` (textes et réglages : `armes_fiches.py`) et une vignette
transparente par arme dans `<out>/vignettes/`."""
import argparse
import contextlib
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import armes_cuisson as cuisson  # noqa: E402
import armes_fiches as fiches  # noqa: E402
import armes_sons  # noqa: E402
import armes_variantes as variantes  # noqa: E402

TRAITS = {"graine": 0}
STOCK = []

V = Vector


# ------------------------------------------------------------------ textures calculées
def bruit(n, cu, cv, graine):
    """Bruit de valeur périodique, n x n, cu x cv cellules (u horizontal)."""
    g = np.random.default_rng(graine).random((cv, cu))
    u = np.arange(n) / n * cu
    v = np.arange(n) / n * cv
    i, j = u.astype(int), v.astype(int)
    fu, fv = u - i, v - j
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    a, b = g[np.ix_(j % cv, i % cu)], g[np.ix_(j % cv, (i + 1) % cu)]
    c, d = g[np.ix_((j + 1) % cv, i % cu)], g[np.ix_((j + 1) % cv, (i + 1) % cu)]
    return (a * (1 - fu) + b * fu) * (1 - fv[:, None]) + (c * (1 - fu) + d * fu) * fv[:, None]


def fbm(n, cu, cv, graine, octaves=4):
    s, poids, total = 0, 1.0, 0.0
    for k in range(octaves):
        s = s + poids * bruit(n, cu << k, cv << k, graine + k)
        total += poids
        poids *= .5
    return s / total


def image(nom, rvb, donnees=False):
    n = rvb.shape[0]
    img = bpy.data.images.new(nom, n, n, alpha=True)
    if donnees:
        img.colorspace_settings.name = "Non-Color"
    px = np.ones((n, n, 4), np.float32)
    px[..., :3] = np.clip(rvb, 0, 1)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img


def normale(h, force):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * force
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * force
    v = np.stack([-dx, -dy, np.ones_like(h)], -1)
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    return v * .5 + .5


def melange(a, b, t):
    return np.asarray(a, float) * (1 - t[..., None]) + np.asarray(b, float) * t[..., None]


MATS = {}


def matiere(nom, couleur, rug, metal=0.0, relief=None, tuile=.25, rug_img=None):
    """couleur : triplet sRGB ou image n x n x 3 ; rug_img : carte de rugosité n x n."""
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rug

    def tex(img):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = img
        return t

    if isinstance(couleur, np.ndarray):
        nt.links.new(tex(image(nom + "_c", couleur)).outputs["Color"], bsdf.inputs["Base Color"])
    else:
        lin = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in couleur]
        bsdf.inputs["Base Color"].default_value = (*lin, 1)
    if rug_img is not None:
        orm = np.stack([np.ones_like(rug_img), rug_img, np.full_like(rug_img, metal)], -1)
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex(image(nom + "_r", orm, True)).outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    if relief is not None:
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(tex(image(nom + "_n", relief, True)).outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    m["tuile"] = tuile
    MATS[nom] = m
    return m


def bois(nom, clair, fonce, graine, rug=.38):
    n = 1024
    ondes = fbm(n, 1, 3, graine) * 2.2 + fbm(n, 3, 14, graine + 9) * .7
    v = np.arange(n)[:, None] / n
    veine = .5 + .5 * np.sin((v * 14 + ondes) * math.tau)
    veine = veine ** 4
    pores = (fbm(n, 90, 420, graine + 3, 2) > .66).astype(float)
    t = np.clip(.28 * veine + .60 * (fbm(n, 2, 90, graine + 5) - .5) + .45 * (fbm(n, 2, 7, graine + 4) - .5) + .38, 0, 1)
    c = melange(clair, fonce, t) * (1 - .22 * pores)[..., None]
    c *= (.9 + .2 * fbm(n, 6, 6, graine + 7))[..., None]
    matiere(nom, c, rug, 0, normale(-pores * .5, .35), .22, np.clip(rug + .2 * pores + .15 * (fbm(n, 8, 8, graine + 8) - .5), 0, 1))


def metal(nom, teinte, usure, rug, graine, part=.5, tuile=.3, piqures=1.0):
    n = 1024
    u = np.clip((fbm(n, 5, 7, graine, 5) - (1 - part)) * 5, 0, 1)
    raies = np.clip((bruit(n, 6, 600, graine + 2) - .80) * 5, 0, 1) * (bruit(n, 24, 40, graine + 4) > .55)
    piq = (fbm(n, 260, 260, graine + 6, 2) > .74) * (fbm(n, 6, 6, graine + 7) > .55) * piqures
    c = melange(teinte, usure, np.clip(u * .7 + raies * .5, 0, 1)) * (1 - .25 * piq)[..., None]
    c *= (.92 + .16 * fbm(n, 40, 40, graine + 8))[..., None]
    matiere(nom, c, rug, 1.0, None, tuile, np.clip(rug + .18 * (fbm(n, 10, 14, graine + 5) - .5) - .10 * u + .25 * piq, .05, 1))


def matieres():
    bois("noyer", (.36, .20, .11), (.15, .075, .04), 11)
    bois("noyer_sombre", (.26, .13, .07), (.09, .045, .028), 23)
    bois("hickory", (.66, .49, .30), (.43, .27, .14), 37, .48)
    metal("acier_bronze", (.135, .145, .170), (.42, .42, .43), .34, 101, .36)
    metal("acier_parker", (.20, .21, .20), (.42, .42, .40), .50, 131, .34)
    metal("acier_lame", (.62, .63, .64), (.78, .78, .78), .24, 151, .5, piqures=.18)
    metal("acier_noirci", (.23, .215, .20), (.52, .52, .52), .44, 171, .34)
    metal("nickel", (.72, .69, .63), (.50, .46, .40), .20, 191, .30)
    metal("laiton", (.72, .56, .27), (.45, .33, .16), .34, 211, .45)
    n = 1024
    a, b = fbm(n, 5, 5, 301), fbm(n, 7, 7, 302)
    c = melange((.29, .28, .27), (.37, .31, .24), np.clip((a - .45) * 3, 0, 1))
    c = melange(c, (.23, .25, .30), np.clip((b - .5) * 3, 0, 1))
    matiere("acier_jaspe", c, .34, 1.0, None, .12)
    grain = fbm(n, 120, 120, 401, 3)
    cuir = melange((.34, .18, .09), (.20, .10, .05), fbm(n, 6, 6, 402)) * (.75 + .5 * grain)[..., None]
    matiere("cuir", cuir, .55, 0, normale(grain, 3), .12)
    rondelles = melange((.42, .24, .11), (.24, .12, .06), (np.sin(np.arange(n) / n * 40 * math.tau) > 0)[None, :] * np.ones((n, 1))) * (.8 + .4 * grain)[..., None]
    matiere("cuir_rondelles", rondelles, .42, 0, None, .16)
    os_ = melange((.86, .80, .66), (.68, .55, .36), np.clip((fbm(n, 6, 20, 501) - .42) * 2.4, 0, 1))
    os_ *= (1 - .30 * (bruit(n, 200, 500, 502) > .80))[..., None]
    matiere("os", os_, .36, 0, None, .10)
    corne = melange((.035, .030, .028), (.16, .09, .045), np.clip((fbm(n, 3, 30, 601) - .55) * 3, 0, 1))
    matiere("corne", corne, .24, 0, None, .12)
    # quadrillage des plaquettes et des poignées : losanges en relief
    yy, xx = np.mgrid[0:512, 0:512] / 512.0
    k = 20
    h = np.minimum(np.abs(((xx * k + yy * k) % 1) - .5), np.abs(((xx * k - yy * k) % 1) - .5))
    q = melange((.11, .055, .03), (.24, .13, .07), np.clip(h * 4, 0, 1))
    matiere("noyer_quadrille", q, .46, 0, normale(h, 6), .030)
    matiere("noir", (.02, .02, .02), .7)
    matiere("caoutchouc", melange((.035, .033, .032), (.085, .080, .076), np.clip(h * 4, 0, 1)), .5, 0, normale(h, 5), .030)
    ecaille = np.clip((fbm(n, 9, 9, 701, 5) - .66) * 9, 0, 1)
    olive = melange((.27, .28, .17), (.21, .22, .14), fbm(n, 5, 5, 702)) * (.92 + .16 * fbm(n, 90, 90, 703, 2))[..., None]
    matiere("peinture_olive", melange(olive, (.24, .19, .14), ecaille), .55, .15, None, .6, np.clip(.55 + .25 * ecaille, 0, 1))


# ------------------------------------------------------------------ maillages
PIECES = []
OS = ["racine"]


@contextlib.contextmanager
def mobile(nom):
    """Les pièces créées dans ce bloc suivent l'os `nom`."""
    OS.append(nom)
    try:
        yield
    finally:
        OS.pop()


def _objet(nom, verts, faces, mat, biseau=0.0, seg=2):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        try:
            bm.faces.new([vs[i] for i in f])
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(nom)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(MATS[mat])
    ob = bpy.data.objects.new(nom, me)
    bpy.context.collection.objects.link(ob)
    if biseau > 0:
        md = ob.modifiers.new("biseau", "BEVEL")
        md.width, md.segments, md.limit_method, md.angle_limit = biseau, seg, "ANGLE", math.radians(38)
        md.use_clamp_overlap = True
    PIECES.append((ob, OS[-1]))
    return ob


def lisse(pts, k=6, ferme=False):
    """Catmull-Rom sur des points de dimension quelconque."""
    P = [np.array(p, float) for p in pts]
    n = len(P)
    out = []
    for i in range(n if ferme else n - 1):
        p0 = P[(i - 1) % n] if ferme or i > 0 else P[0]
        p1, p2 = P[i], P[(i + 1) % n]
        p3 = P[(i + 2) % n] if ferme or i + 2 < n else P[-1]
        for j in range(k):
            t = j / k
            out.append(.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    if not ferme:
        out.append(P[-1])
    return out


def prisme(pts, ep, mat, biseau=.001, y=0.0, seg=2, nom="prisme"):
    """Contour (x, z) extrudé sur l'épaisseur ep."""
    n = len(pts)
    verts = [(x, y - ep / 2, z) for x, z in pts] + [(x, y + ep / 2, z) for x, z in pts]
    faces = [list(range(n)), list(range(n, 2 * n))[::-1]]
    faces += [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    return _objet(nom, verts, faces, mat, biseau, seg)


def boite(cx, cy, cz, lx, ly, lz, mat, biseau=.0008):
    return prisme([(cx - lx / 2, cz - lz / 2), (cx + lx / 2, cz - lz / 2), (cx + lx / 2, cz + lz / 2), (cx - lx / 2, cz + lz / 2)], ly, mat, biseau, cy, nom="boite")


def _anneaux(anneaux, mat, biseau=0.0, nom="loft"):
    n = len(anneaux[0])
    verts = [v for a in anneaux for v in a]
    faces = [list(range(n)), [(len(anneaux) - 1) * n + i for i in range(n)][::-1]]
    for a in range(len(anneaux) - 1):
        for i in range(n):
            q, r = a * n + i, a * n + (i + 1) % n
            faces.append((q, r, r + n, q + n))
    return _objet(nom, verts, faces, mat, biseau)


def loft(stations, mat, n=28, expo=2.6, k=5, biseau=0.0, y=0.0):
    """Corps en long : stations (x, z haut, z bas, demi-largeur), sections en superellipse."""
    anneaux = []
    for x, zh, zb, w in lisse(stations, k):
        a = []
        for i in range(n):
            t = math.tau * i / n
            c, s = math.cos(t), math.sin(t)
            a.append((x, y + w * math.copysign(abs(c) ** (2 / expo), c), (zh + zb) / 2 + (zh - zb) / 2 * math.copysign(abs(s) ** (2 / expo), s)))
        anneaux.append(a)
    return _anneaux(anneaux, mat, biseau)


def tour(profil, mat, o=(0, 0, 0), axe=(1, 0, 0), n=28, biseau=0.0):
    """Solide de révolution : profil [(distance le long de l'axe, rayon)]."""
    d = V(axe).normalized()
    a = d.orthogonal().normalized()
    b = d.cross(a)
    ph = math.pi / n
    anneaux = [[V(o) + d * t + (a * math.cos(math.tau * i / n + ph) + b * math.sin(math.tau * i / n + ph)) * max(r, 1e-4) for i in range(n)] for t, r in profil]
    return _anneaux(anneaux, mat, biseau, "tour")


def canon(x0, x1, r0, r1, z, mat, y=0.0, n=28):
    """Canon plein, avec le fond sombre à peine creusé à la bouche (aucune âme)."""
    tour([(0, r0), (x1 - x0 - .0012, r1), (x1 - x0, r1 - .0008)], mat, (x0, y, z), n=n)
    tour([(0, r1 * .55), (.0004, r1 * .55)], "noir", (x1, y, z), n=20)


def tube(pts, r, mat, n=10, plat=1.0, k=8, large=None):
    """Section elliptique le long d'un chemin ; r : rayon ou liste ; plat : largeur en y (multiple de r)."""
    P = [V(p) if len(p) == 3 else V((p[0], 0, p[1])) for p in pts]
    P = [V(p) for p in lisse(P, k)] if len(P) > 2 else P
    m = len(P)
    rr = np.interp(np.linspace(0, 1, m), np.linspace(0, 1, len(r)), r) if isinstance(r, (list, tuple)) else [r] * m
    T = [(P[min(i + 1, m - 1)] - P[max(i - 1, 0)]).normalized() for i in range(m)]
    b = V((0, 1, 0)) if abs(T[0].y) < .9 else V((0, 0, 1))
    anneaux = []
    for p, t, rayon in zip(P, T, rr):
        b = (b - t * b.dot(t)).normalized()
        a = t.cross(b)
        anneaux.append([p + a * math.cos(math.tau * i / n) * rayon + b * math.sin(math.tau * i / n) * rayon * plat for i in range(n)])
    return _anneaux(anneaux, mat, 0, "tube")


def lame(stations, mat="acier_lame", biseau_frac=.45, double=False):
    """Stations (x, z dos, z fil, épaisseur) ; double : deux tranchants (dague)."""
    anneaux = []
    for x, zd, zf, e in lisse(stations, 5):
        e = max(float(e), .0003)
        zd = max(float(zd), float(zf) + .0002)
        h = zd - zf
        if double:
            zm = (zd + zf) / 2
            a = [(x, 0, zd), (x, e / 2, zm), (x, .00012, zf), (x, -.00012, zf), (x, -e / 2, zm), (x, -.00012, zd)]
            a[0] = (x, .00012, zd)
        else:
            zm = zf + h * biseau_frac
            a = [(x, e / 2, zd), (x, e / 2, zm), (x, .00012, zf), (x, -.00012, zf), (x, -e / 2, zm), (x, -e / 2, zd)]
        anneaux.append(a)
    return _anneaux(anneaux, mat, .00025, "lame")


def vis(x, z, y, r=.0032, mat="acier_bronze"):
    s = 1 if y >= 0 else -1
    tour([(0, r), (.0008, r * .85), (.0012, r * .4)], mat, (x, y - s * .0002, z), (0, s, 0), n=16)
    boite(x, y + s * .0011, z, r * 1.5, .0003, r * .28, "noir", 0)


def panneau(stations, x0, x1, mat="noyer_quadrille", expo=2.4, k=7, ouverture=52):
    """Quadrillage en losange à pointes, à la place de la pastille ovale."""
    P = np.array(lisse(stations, k))
    P = P[np.argsort(P[:, 0])]
    for cote in (0.0, math.pi):
        anneaux = []
        for i, x in enumerate(np.linspace(x0, x1, 21)):
            u = i / 10 - 1
            zh, zb, w = (float(np.interp(x, P[:, 0], P[:, j])) for j in (1, 2, 3))
            bord = math.radians(ouverture) * max(.04, 1 - abs(u) ** 1.25 * .96)

            def pt(t, d):
                c, q = math.cos(t), math.sin(t)
                return (x, (w + d) * math.copysign(abs(c) ** (2 / expo), c), (zh + zb) / 2 + ((zh - zb) / 2 + d) * math.copysign(abs(q) ** (2 / expo), q))

            arc = [cote + a for a in np.linspace(-bord, bord, 12)]
            anneaux.append([pt(t, .0005) for t in arc] + [pt(t, -.0006) for t in arc[::-1]])
        _anneaux(anneaux, mat, 0, "quadrillage")


def section(x, z0=0.0):
    """Coupe des pièces fixes par le plan x : (z du centre, demi-largeur, demi-hauteur) de la pièce la plus proche de (0, z0)."""
    meilleur = None
    for o, os_ in PIECES:
        if os_ != "racine":
            continue
        V_ = [v.co for v in o.data.vertices]
        pts = []
        for e in o.data.edges:
            a, b = V_[e.vertices[0]], V_[e.vertices[1]]
            if (a.x - x) * (b.x - x) <= 0 and abs(b.x - a.x) > 1e-7:
                t = (x - a.x) / (b.x - a.x)
                pts.append((a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t))
        if len(pts) < 6:
            continue
        ys, zs = [p[0] for p in pts], [p[1] for p in pts]
        cy, cz = (max(ys) + min(ys)) / 2, (max(zs) + min(zs)) / 2
        ry, rz = (max(ys) - min(ys)) / 2, (max(zs) - min(zs)) / 2
        if abs(cy) > .004 or ry < .002:
            continue
        note = (abs(cz - z0), -ry * rz)
        if meilleur is None or note < meilleur[0]:
            meilleur = (note, (cz, ry, rz))
    assert meilleur, f"aucune pièce à x={x}"
    return meilleur[1]


def _tour_de(x, cz, ry, rz, i, n=28, expo=2.4):
    c, q = math.cos(math.tau * i / n), math.sin(math.tau * i / n)
    return (x, ry * math.copysign(abs(c) ** (2 / expo), c), cz + rz * math.copysign(abs(q) ** (2 / expo), q))


def collier(x, mat="laiton", ep=.0016, z0=0.0, double=0.0):
    for x_ in ((x,) if not double else (x, x + double)):
        cz, ry, rz = section(x_, z0)
        tube([_tour_de(x_, cz, ry + ep * .3, rz + ep * .3, i) for i in range(29)], ep, mat, n=8, k=1)


def ligature(x0, x1, mat="corde", ep=.0016, z0=0.0):
    tours = max(3, int((x1 - x0) / (ep * 2.6)))
    n = tours * 16
    pts = []
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        cz, ry, rz = section(x, z0)
        pts.append(_tour_de(x, cz, ry + ep * .5, rz + ep * .5, i, 16))
    tube(pts, ep, mat, n=6, k=1)


def clou(x, rayon, mat="laiton", z0=0.0, dz=0.0):
    """Médaillon ou rivet à tête bombée sur les deux flancs."""
    cz, ry, rz = section(x, z0)
    for s in (1, -1):
        tour([(0, rayon), (.0014, rayon * .85), (.0024, rayon * .35)], mat, (x, s * (ry - .0008), cz + dz), (0, s, 0), n=18)


def perle(x, z, rayon=.0026, mat="laiton"):
    tour([(0, rayon * .7), (rayon, rayon), (rayon * 2, rayon * .3)], mat, (x, 0, z), (0, 0, 1), n=12)


def grenadiere(x, z, mat="acier_noirci"):
    """Anneau de bretelle sous l'arme."""
    boite(x, 0, z, .020, .007, .004, mat, .001)
    tube([(x - .011, 0, z - .001), (x - .012, 0, z - .017), (x, 0, z - .022), (x + .012, 0, z - .017), (x + .011, 0, z - .001)], .0019, mat, n=8, k=5)


def goupille_flanc(x, z, y, r=.0028, mat="acier_noirci"):
    s_ = 1 if y > 0 else -1
    tour([(0, r), (.0007, r), (.0010, r * .55)], mat, (x, y - s_ * .0002, z), (0, s_, 0), n=14)


def filet(pts, y, mat="acier_noirci", r=.00055):
    """Trait de gravure ou joint de plaque, sur un flanc."""
    for s_ in (1, -1):
        tube([(px, s_ * y, pz) for px, pz in pts], r, mat, n=6, k=5)


# ------------------------------------------------------------------ armes à feu
def revolver():
    z = .045
    canon(.070, .170, .0082, .0072, z, "acier_bronze")
    boite(.118, 0, z + .0075, .096, .005, .0035, "acier_bronze")
    prisme([(.150, z + .0085), (.168, z + .0085), (.166, z + .0165), (.161, z + .0165)], .0028, "acier_bronze", .0005)
    with mobile("bascule"):
        tour([(0, .0030), (.040, .0030), (.041, .0042), (.052, .0042), (.053, .002)], "acier_bronze", (.070, 0, z - .0145), n=14)
    prisme([(.066, .016), (.082, .030), (.080, .056), (.066, .061)], .016, "acier_bronze", .002)
    boite(.044, 0, .0590, .052, .0115, .0055, "acier_bronze", .0012)
    boite(.044, 0, .0125, .048, .012, .006, "acier_bronze", .0012)
    boite(.119, 0, z + .0098, .001, .001, .001, "acier_bronze", 0)
    with mobile("barillet"):
        # barillet cannelé
        cz, R = .0358, .0188
        anneaux = []
        for x, r, c in [(.0235, R - .004, 0), (.0235, R - .0008, 0), (.0245, R, 0), (.035, R, 0), (.040, R, 1), (.0635, R, 1), (.0645, R - .0012, 1), (.0650, R - .005, 0)]:
            a = []
            for i in range(72):
                th = math.tau * i / 72
                d = (th % (math.pi / 3)) - math.pi / 6
                rr = r - .0034 * c * max(0.0, 1 - (d / .24) ** 2) ** .5
                a.append((x, rr * math.cos(th), cz + rr * math.sin(th)))
            anneaux.append(a)
        _anneaux(anneaux, "acier_bronze", 0, "barillet")
        for i in range(6):
            th = math.tau * (i + .5) / 6
            boite(.030, (R + .0001) * math.cos(th), cz + (R + .0001) * math.sin(th), .005, .0022, .0022, "noir", .0004)
    prisme([(.024, .062), (.024, .010), (.014, .002), (-.004, .000), (-.014, .006), (-.020, .020), (-.012, .036), (-.002, .052), (.008, .061)], .0165, "acier_bronze", .0025, seg=3)
    with mobile("chien"):
        prisme([(.004, .052), (-.002, .064), (-.016, .071), (-.020, .066), (-.010, .058), (-.010, .042)], .0085, "acier_jaspe", .0012)
    tube([(.006, .006), (.006, -.012), (.018, -.022), (.038, -.020), (.050, -.006), (.052, .012)], .0022, "acier_bronze", plat=2.4)
    with mobile("detente"):
        tube([(.027, .012), (.029, .000), (.027, -.008), (.022, -.013)], [.0032, .0030, .0026, .0018], "acier_jaspe", plat=1.3)
    # crosse : deux plaquettes de noyer sur une armature d'acier
    contour = [tuple(p) for p in lisse([(.012, .006), (.006, -.012), (-.004, -.034), (-.012, -.056), (-.018, -.064), (-.044, -.066), (-.050, -.058), (-.042, -.038), (-.030, -.014), (-.022, .008), (-.014, .022), (.000, .012)], 3, True)]
    prisme(contour, .024, "noyer", .0075, seg=4)
    tube([(-.006, .030), (-.018, .012), (-.032, -.018), (-.046, -.050), (-.048, -.064), (-.030, -.068), (-.016, -.065)], .0022, "acier_bronze", plat=2.6)
    for s in (1, -1):
        prisme([(.002, -.004), (-.012, -.046), (-.038, -.052), (-.022, -.006)], .0006, "noyer_quadrille", .0002, s * .0122)
        vis(-.018, -.026, s * .0128, .0034, "nickel")
        vis(.012, .028, s * .0083)
        vis(.000, .012, s * .0083, .0024)
    prisme([(-.002, .040), (.006, .040), (.010, .048), (.002, .050)], .0035, "acier_bronze", .0006, .0098)
    return (.170, 0, z)


def pistolet():
    z = .052
    canon(.020, .156, .0072, .0070, z + .002, "acier_noirci")
    tour([(0, .0060), (.004, .0058)], "acier_parker", (.149, 0, .0405))
    with mobile("culasse"):
        prisme([(-.052, .040), (.148, .040), (.150, .045), (.150, .062), (.146, .067), (-.048, .067), (-.053, .060)], .0232, "acier_parker", .0035, seg=3)
        tour([(0, .0098), (.003, .0098), (.0035, .0085)], "acier_parker", (.149, 0, z + .002))
        tour([(0, .0076), (.0004, .0076)], "noir", (.1524, 0, z + .002))
        for i in range(8):
            for s in (1, -1):
                boite(-.043 + i * .0033, s * .01165, .053, .0012, .0004, .022, "noir", 0)
        boite(.052, .01165, .0605, .040, .0005, .009, "noir", 0)
        boite(-.042, 0, .0690, .009, .012, .005, "acier_parker", .0012)
        boite(.140, 0, .0690, .006, .0028, .0045, "acier_parker", .0006)
    with mobile("chargeur"):
        prisme([(-.022, .024), (.006, .024), (-.016, -.062), (-.044, -.062)], .012, "acier_noirci", .001)
        boite(-.028, 0, -.0655, .048, .020, .006, "acier_noirci", .0015)
    prisme([(-.042, .040), (.118, .040), (.118, .030), (.062, .024), (.022, .024), (-.028, .026), (-.044, .034)], .019, "acier_parker", .0015)
    prisme([(-.030, .032), (.022, .032), (.014, .008), (-.004, -.062), (-.050, -.062), (-.048, -.050), (-.042, -.020), (-.034, .014), (-.048, .034), (-.046, .040), (-.030, .040)], .0215, "acier_parker", .003, seg=3)
    for s in (1, -1):
        prisme([(-.026, .022), (.010, .022), (-.010, -.056), (-.044, -.056)], .0045, "noyer_quadrille", .0016, s * .0122)
        vis(-.010, .010, s * .0146, .0032)
        vis(-.030, -.046, s * .0146, .0032)
    tube([(.018, .020), (.018, .004), (.030, -.002), (.046, .000), (.058, .010), (.062, .028)], .0024, "acier_parker", plat=2.2)
    with mobile("detente"):
        prisme([(.022, .026), (.031, .026), (.030, .014), (.033, .004), (.027, .004), (.022, .014)], .0065, "acier_noirci", .0012)
    with mobile("chien"):
        prisme([(-.044, .040), (-.050, .052), (-.060, .058), (-.066, .066), (-.063, .070), (-.054, .066), (-.047, .062), (-.042, .050)], .0075, "acier_noirci", .0014, seg=3)
        for i in range(3):
            boite(-.0605 + i * .0032, 0, .0668 - i * .0006, .0012, .0078, .0018, "noir", 0)
    boite(.004, .0125, .037, .030, .0028, .007, "acier_noirci", .001)
    boite(-.034, .0122, .037, .016, .0028, .008, "acier_noirci", .001)
    tour([(0, .0036), (.0022, .003)], "acier_noirci", (.028, .0095, .032), (0, 1, 0), n=16)
    return (.156, 0, z + .002)


def derringer():
    with mobile("canons"):
        for z in (.027, .045):
            canon(.008, .082, .0086, .0083, z, "nickel", n=32)
        boite(.045, 0, .036, .072, .0075, .014, "nickel", .001)
        boite(.045, 0, .0545, .072, .0045, .003, "nickel")
        prisme([(.074, .054), (.080, .054), (.079, .059), (.077, .059)], .0025, "nickel", .0004)
    prisme([(.010, .056), (.010, .018), (-.004, .006), (-.018, .010), (-.022, .030), (-.010, .048), (-.002, .056)], .0165, "nickel", .0022, seg=3)
    with mobile("chien"):
        prisme([tuple(p_) for p_ in lisse([(-.006, .048), (-.012, .060), (-.022, .066), (-.031, .070), (-.032, .064), (-.024, .058), (-.022, .048), (-.018, .038), (-.008, .040)], 3, True)], .007, "acier_noirci", .0012)
    with mobile("detente"):
        tube([(.006, .010), (.012, -.004), (.008, -.012)], [.0028, .0024, .0014], "acier_noirci", plat=1.4)
    crosse = [tuple(p) for p in lisse([(.000, .012), (-.012, -.008), (-.018, -.028), (-.028, -.038), (-.042, -.034), (-.040, -.016), (-.028, .010), (-.018, .030), (-.008, .022)], 3, True)]
    prisme(crosse, .019, "os", .0065, seg=4)
    for s in (1, -1):
        vis(-.022, -.012, s * .0096, .003, "nickel")
        vis(.000, .030, s * .0083, .0032, "acier_noirci")
    boite(.012, .0092, .045, .018, .0024, .004, "acier_noirci", .0008)
    return (.082, 0, .036)


def _crosse_longue(fin, mat="noyer"):
    """Crosse d'épaule à poignée demi-pistolet ; la poignée sous la main est à l'origine."""
    STOCK[:] = fin
    loft(fin, mat, expo=2.4, k=7)
    panneau(fin, -.066, .006)
    x, zh, zb, w = fin[0]
    loft([(x - .010, zh - .004, zb + .004, w * .9), (x - .004, zh, zb, w * 1.02), (x + .002, zh, zb, w * 1.01)], "acier_noirci", expo=2.4, k=2)
    vis(x - .001, (zh + zb) / 2, w * .2, .0035)
    for zz in (zh - .020, zb + .020):
        tour([(0, .0040), (.0012, .0032), (.0016, .0014)], "acier_noirci", (x - .0112, 0, zz), (-1, 0, 0), n=14)


def carabine_levier():
    z = .033
    _crosse_longue([(-.322, -.004, -.122, .0215), (-.240, .004, -.096, .0215), (-.140, .012, -.058, .019), (-.070, .018, -.028, .0165), (-.020, .028, -.018, .0150), (.035, .040, -.012, .0165)])
    prisme([(.020, .044), (.060, .050), (.190, .050), (.196, .044), (.196, -.008), (.150, -.018), (.050, -.018), (.028, -.012)], .0335, "acier_noirci", .0035, seg=3)
    prisme([(.070, .026), (.130, .026), (.140, .020), (.130, .014), (.070, .014)], .0012, "acier_bronze", .0004, -.0170)
    boite(.110, 0, .0505, .100, .016, .0015, "noir", 0)
    with mobile("culasse"):
        boite(.105, 0, .0508, .080, .012, .0022, "acier_bronze")
    canon(.194, .665, .0100, .0082, z, "acier_bronze", n=8)
    tour([(0, .0080), (.445, .0080), (.447, .0065)], "acier_bronze", (.194, 0, .0145))
    loft([(.196, .030, -.006, .0180), (.250, .029, -.004, .0182), (.330, .027, .000, .0170), (.410, .026, .002, .0158), (.428, .025, .003, .0150)], "noyer", expo=2.6)
    panneau([(.196, .030, -.006, .0180), (.250, .029, -.004, .0182), (.330, .027, .000, .0170), (.410, .026, .002, .0158), (.428, .025, .003, .0150)], .235, .375, expo=2.6, k=5, ouverture=34)
    filet([(.040, .038), (.180, .038), (.188, .030), (.188, .000), (.178, -.008), (.055, -.008), (.040, .002), (.040, .038)], .01685)
    goupille_flanc(.060, .024, .0168)
    goupille_flanc(.060, .024, -.0168)
    grenadiere(-.230, -.098)
    grenadiere(.405, .000)
    for x, l in ((.425, .016), (.615, .013)):
        loft([(x, z + .012, .004, .0145), (x + l, z + .012, .004, .0145)], "acier_bronze", expo=3.2, k=1, biseau=.0012)
    prisme([(.625, z + .007), (.655, z + .007), (.652, z + .012), (.632, z + .012)], .007, "acier_bronze", .001)
    prisme([(.642, z + .011), (.652, z + .011), (.650, z + .022), (.647, z + .022)], .0022, "laiton", .0004)
    prisme([(.270, z + .008), (.305, z + .008), (.303, z + .013), (.296, z + .013), (.296, z + .020), (.292, z + .020), (.290, z + .013), (.270, z + .011)], .009, "acier_bronze", .0006)
    with mobile("chien"):
        prisme([(.040, .042), (.030, .058), (.010, .066), (.008, .060), (.022, .052), (.022, .034)], .008, "acier_jaspe", .001)
    with mobile("levier"):
        tube([(.115, -.016), (.075, -.022), (.040, -.034), (.000, -.040), (-.045, -.046), (-.056, -.060), (-.040, -.069), (-.005, -.062), (.022, -.044), (.040, -.030)], .0048, "acier_bronze", plat=1.8)
    with mobile("detente"):
        tube([(.048, -.014), (.052, -.024), (.048, -.032), (.040, -.038)], [.0034, .0030, .0024, .0016], "acier_bronze", plat=1.3)
    for s in (1, -1):
        for x, zz in ((.045, .004), (.110, -.008), (.175, .010), (.045, .032)):
            vis(x, zz, s * .0170, .0034)
    tube([(.205, .022, .004), (.205, .028, -.006), (.212, .024, -.014), (.212, .018, -.004), (.205, .022, .004)], .0016, "acier_noirci", k=6)
    return (.665, 0, z)


def fusil_verrou():
    z = .042
    _crosse_longue([(-.350, -.008, -.138, .0230), (-.250, .003, -.105, .0225), (-.130, .012, -.062, .0200), (-.060, .012, -.034, .0170), (-.010, .024, -.028, .0170), (.040, .036, -.020, .0200)])
    loft([(.035, .036, -.020, .0200), (.100, .034, -.032, .0215), (.200, .034, -.030, .0215), (.300, .036, -.012, .0195), (.450, .034, -.002, .0180), (.600, .033, .006, .0160), (.660, .034, .010, .0150)], "noyer", expo=2.7, k=6)
    panneau([(.035, .036, -.020, .0200), (.100, .034, -.032, .0215), (.200, .034, -.030, .0215), (.300, .036, -.012, .0195), (.450, .034, -.002, .0180), (.600, .033, .006, .0160), (.660, .034, .010, .0150)],
            .290, .395, expo=2.7, k=6, ouverture=30)
    filet([(.104, -.004), (.190, -.006)], .0218)
    goupille_flanc(.150, .006, .0212)
    goupille_flanc(.150, .006, -.0212)
    loft([(.250, .055, .034, .0140), (.262, .060, .034, .0160), (.420, .058, .034, .0150), (.600, .055, .034, .0135), (.640, .053, .034, .0120)], "noyer", expo=2.3)
    tour([(0, .0150), (.010, .0172), (.150, .0172), (.160, .0155), (.210, .0130)], "acier_parker", (.040, 0, z))
    with mobile("culasse"):
        tour([(0, .0095), (.112, .0095)], "acier_lame", (.048, 0, z), n=20)
        tour([(0, .0110), (.055, .0110), (.058, .0090)], "acier_lame", (.045, -.010, .050))
        tour([(0, .009), (.008, .012), (.016, .012), (.020, .008)], "acier_parker", (.020, 0, z))
        tube([(.085, -.014, .046), (.085, -.032, .042), (.084, -.044, .022), (.083, -.048, .012)], .0050, "acier_lame")
        tour([(-.010, .003), (-.008, .0082), (0, .0100), (.008, .0082), (.010, .003)], "acier_lame", (.083, -.049, .009), (0, -.3, -1))
    canon(.240, .745, .0105, .0074, z, "acier_parker")
    for x, l in ((.415, .018), (.600, .020)):
        loft([(x, .062, -.008, .0195), (x + l, .061, -.006, .0188)], "acier_noirci", expo=2.7, k=1, biseau=.0014)
    loft([(.655, z + .014, .008, .0155), (.674, z + .013, .014, .0135)], "acier_noirci", expo=2.8, k=1, biseau=.0016)
    boite(.670, 0, .010, .022, .009, .008, "acier_noirci", .001)
    boite(.722, 0, z + .0085, .016, .009, .005, "acier_parker")
    prisme([(.716, z + .010), (.730, z + .010), (.726, z + .023), (.722, z + .023)], .002, "acier_noirci", .0003)
    boite(.270, 0, .062, .045, .022, .006, "acier_parker", .0012)
    prisme([(.255, .064), (.262, .064), (.268, .078), (.262, .078)], .014, "acier_parker", .0006)
    prisme([(.092, -.026), (.190, -.026), (.186, -.036), (.096, -.034)], .022, "acier_noirci", .002)
    tube([(.028, -.022), (.034, -.044), (.058, -.052), (.084, -.046), (.096, -.030)], .0030, "acier_noirci", plat=3.0)
    with mobile("detente"):
        tube([(.062, -.022), (.064, -.033), (.060, -.040), (.052, -.044)], [.0034, .0030, .0024, .0016], "acier_noirci", plat=1.3)
    for x in (.040, .192):
        vis(x, -.012, .0208, .004)
    tube([(-.232, -.098), (-.232, -.112), (-.214, -.110), (-.208, -.092)], .0022, "acier_noirci")
    tube([(.428, -.006), (.428, -.022), (.440, -.022), (.440, -.006)], .0022, "acier_noirci", k=4)
    return (.745, 0, z)


def fusil_deux_coups():
    z = .032
    _crosse_longue([(-.355, -.002, -.128, .0225), (-.270, .005, -.103, .0225), (-.160, .014, -.066, .0200), (-.080, .019, -.034, .0180), (-.025, .028, -.022, .0170), (.035, .044, -.014, .0215)])
    with mobile("canons"):
        for y in (-.0112, .0112):
            canon(.140, .855, .0120, .0100, z, "acier_bronze", y=y, n=32)
        boite(.495, 0, z + .0080, .710, .0090, .0035, "acier_bronze", .0006)
        boite(.495, 0, z - .0075, .710, .0080, .0035, "acier_bronze", .0006)
        tour([(0, .0020), (.004, .0026), (.007, .0012)], "laiton", (.846, 0, z + .0118), (0, 0, 1), n=14)
    prisme([(.022, .044), (.050, .048), (.142, .046), (.142, .016), (.182, .016), (.182, .006), (.140, -.014), (.060, -.020), (.028, -.012)], .046, "acier_jaspe", .006, seg=4)
    filet([(.036, .034), (.070, .040), (.120, .038), (.134, .022), (.116, .002), (.066, -.010), (.038, .006), (.036, .034)], .02325, "acier_noirci")
    filet([(.056, .024), (.070, .030), (.086, .020), (.100, .030), (.114, .018)], .02325, "acier_noirci", .0004)
    filet([(.052, .010), (.072, .002), (.096, .012), (.108, .006)], .02325, "acier_noirci", .0004)
    with mobile("canons"):
        panneau([(.150, .026, -.004, .0215), (.200, .025, -.014, .0235), (.300, .025, -.008, .0220), (.370, .025, .004, .0185), (.392, .025, .012, .0130)], .200, .330, expo=2.3, k=5, ouverture=42)
        grenadiere(.420, .016, "acier_bronze")
        loft([(.150, .026, -.004, .0215), (.200, .025, -.014, .0235), (.300, .025, -.008, .0220), (.370, .025, .004, .0185), (.392, .025, .012, .0130)], "noyer", expo=2.3)
        prisme([(.155, -.006), (.215, -.014), (.215, -.019), (.155, -.012)], .011, "acier_noirci", .0012)
    with mobile("levier"):
        tube([(.050, .049), (.032, .0495), (.012, .046), (.000, .039)], [.0036, .0040, .0046, .0042], "acier_bronze", plat=1.6)
    boite(-.022, 0, .0295, .020, .008, .0035, "acier_bronze", .001)
    tube([(.010, -.010), (.018, -.040), (.050, -.050), (.092, -.042), (.112, -.018)], .0032, "acier_bronze", plat=2.6)
    tube([(-.070, -.028), (-.030, -.024), (.010, -.012)], .0026, "acier_bronze", plat=2.8)
    grenadiere(-.260, -.103, "acier_bronze")
    for i, (x, y) in enumerate(((.038, -.004), (.070, .004))):
        with mobile(f"detente_{i + 1}"):
            tube([(x, y, -.016), (x + .004, y, -.028), (x, y, -.036), (x - .008, y, -.040)], [.0032, .0028, .0022, .0015], "acier_jaspe")
    for s in (1, -1):
        for x, zz, r in ((.045, .020, .0045), (.095, -.004, .004), (.122, .026, .0035)):
            vis(x, zz, s * .0231, r, "acier_noirci")
    return (.855, 0, z)


def fusil_pompe():
    z = .038
    _crosse_longue([(-.335, -.006, -.126, .0222), (-.250, .002, -.100, .0222), (-.140, .010, -.062, .0196), (-.070, .016, -.032, .0172), (-.020, .028, -.020, .0162), (.032, .042, -.014, .0185)])
    prisme([(.022, .046), (.048, .056), (.180, .056), (.205, .048), (.205, -.006), (.180, -.014), (.050, -.020), (.028, -.012)], .036, "acier_bronze", .006, seg=4)
    boite(.140, -.0182, .034, .070, .0006, .018, "noir", 0)
    boite(.128, -.0185, .034, .040, .0005, .012, "acier_noirci", 0)
    filet([(.044, .044), (.188, .044), (.196, .036), (.196, .004), (.182, -.006), (.056, -.010), (.044, .002), (.044, .044)], .01815)
    for x_, z_ in ((.070, .040), (.170, .000)):
        goupille_flanc(x_, z_, .0182)
        goupille_flanc(x_, z_, -.0182)
    grenadiere(-.240, -.101)
    canon(.200, .735, .0130, .0112, z, "acier_bronze")
    tour([(0, .0118), (.440, .0118), (.443, .0135), (.456, .0135), (.458, .009)], "acier_bronze", (.200, 0, .009))
    profil = [(0, .019), (.006, .0232)]
    x = .016
    while x < .140:
        profil += [(x, .0232), (x + .002, .0205), (x + .006, .0205), (x + .008, .0232)]
        x += .014
    profil += [(.152, .0232), (.158, .019)]
    with mobile("pompe"):
        tour(profil, "noyer", (.295, 0, .009), n=32)
        for y in (-.014, .014):
            boite(.250, y, .010, .100, .003, .006, "acier_noirci", .001)
    with mobile("culasse"):
        boite(.100, 0, .0565, .095, .016, .005, "acier_noirci", .0012)
    loft([(.625, .052, -.004, .0150), (.643, .052, -.004, .0150)], "acier_bronze", expo=2.4, k=1, biseau=.0012)
    tour([(0, .0025), (.005, .0028), (.008, .001)], "laiton", (.720, 0, z + .0110), (0, 0, 1), n=14)
    with mobile("chien"):
        prisme([(.038, .048), (.028, .068), (.008, .076), (.006, .070), (.022, .062), (.022, .040)], .010, "acier_noirci", .0012)
    tube([(.040, -.018), (.046, -.042), (.070, -.050), (.100, -.044), (.114, -.020)], .0032, "acier_bronze", plat=2.6)
    with mobile("detente"):
        tube([(.072, -.018), (.075, -.030), (.070, -.038), (.062, -.042)], [.0034, .0030, .0023, .0016], "acier_bronze")
    for s in (1, -1):
        for xx, zz in ((.050, .012), (.120, -.004), (.185, .010)):
            vis(xx, zz, s * .0182, .0038)
    return (.735, 0, z)


def mitraillette():
    z = .058
    prisme([(-.040, .030), (-.040, .076), (-.030, .082), (.225, .082), (.232, .074), (.232, .030)], .040, "acier_bronze", .004, seg=3)
    prisme([(-.040, .032), (.232, .032), (.232, .016), (.196, .012), (.092, .012), (.070, .004), (.030, .004), (-.036, .008)], .036, "acier_bronze", .002)
    boite(.110, 0, .0835, .150, .010, .002, "noir", 0)
    boite(.118, -.0203, .060, .052, .0006, .015, "noir", 0)
    boite(.105, -.0206, .060, .024, .0006, .011, "acier_noirci", 0)
    filet([(-.028, .070), (.215, .070), (.222, .064)], .0202)
    filet([(-.028, .040), (.222, .040)], .0202)
    for x_, z_ in ((.000, .030), (.052, .026), (.150, .024), (.205, .024)):
        goupille_flanc(x_, z_, .0182, .0036)
        goupille_flanc(x_, z_, -.0182, .0036)
    for x_ in (.004, .046):
        tube([(x_, .0188, .024), (x_ + .026, .0196, .022)], .0024, "acier_noirci", n=8)
        tour([(0, .0055), (.003, .0048)], "acier_noirci", (x_, .018, .024), (0, 1, 0), n=16)
    grenadiere(-.230, -.070)
    with mobile("armement"):
        tour([(0, .004), (.010, .004), (.012, .009), (.022, .009), (.024, .004)], "acier_noirci", (.085, 0, .082), (0, 0, 1), n=20)
    profil = [(0, .019), (.020, .019)]
    x = .022
    while x < .150:
        profil += [(x, .0110), (x + .0028, .0110), (x + .0028, .0178), (x + .0060, .0178)]
        x += .0065
    profil += [(.156, .0100), (.262, .0092)]
    tour(profil, "acier_bronze", (.232, 0, z))
    tour([(0, .0115), (.010, .0140), (.058, .0140), (.062, .0115)], "acier_bronze", (.490, 0, z), biseau=.001)
    for i in range(4):
        boite(.505 + i * .012, 0, z + .0138, .004, .016, .001, "noir", 0)
    tour([(0, .0060), (.0004, .0060)], "noir", (.5522, 0, z))
    prisme([(.535, z + .013), (.548, z + .013), (.544, z + .028), (.539, z + .028)], .0025, "acier_noirci", .0004)
    boite(-.012, 0, .086, .040, .026, .009, "acier_noirci", .0015)
    for s in (1, -1):
        prisme([(-.022, .088), (.004, .088), (-.002, .108), (-.016, .108)], .002, "acier_noirci", .0005, s * .0085)
    boite(-.010, 0, .104, .004, .016, .006, "acier_noirci", .0006)
    with mobile("chargeur"):
        # tambour
        c = (.142, -.0285, -.046)
        tour([(0, .060), (.003, .070), (.007, .074), (.011, .070), (.046, .070), (.050, .074), (.054, .070), (.057, .060)], "acier_bronze", c, (0, 1, 0), n=48, biseau=.0008)
        for s, y in ((-1, -.0285), (1, .0285)):
            tour([(0, .050), (.0015, .048), (.002, .030), (.0035, .028), (.004, .012)], "acier_bronze", (.142, y, -.046), (0, s, 0), n=48)
            tour([(0, .009), (.006, .008), (.007, .004)], "acier_noirci", (.142, y + s * .004, -.046), (0, s, 0), n=16)
            boite(.142, y + s * .0115, -.046, .040, .003, .007, "acier_noirci", .001)
    boite(.142, 0, .026, .040, .044, .012, "acier_bronze", .001)
    # poignées et crosse de noyer
    prisme([(-.030, .012), (.022, .012), (.006, -.030), (-.008, -.086), (-.050, -.084), (-.046, -.050)], .027, "noyer", .009, seg=4)
    # poignée avant verticale, à crans, tenue par une ferrure sous le canon
    anneaux = []
    for x, zz, r in lisse([(.330, .036, .0115), (.332, .018, .0140), (.328, -.012, .0150), (.322, -.042, .0155), (.316, -.072, .0165)], 16):
        cran = 1 - .09 * max(0.0, math.sin(zz * math.tau / .024)) ** 4 if zz < .012 else 1
        anneaux.append([(x + r * cran * 1.15 * math.cos(math.tau * i / 24), r * cran * math.sin(math.tau * i / 24), zz) for i in range(24)])
    _anneaux(anneaux, "noyer", .001, "poignee_avant")
    boite(.330, 0, .042, .040, .020, .014, "acier_bronze", .002)
    loft([(-.290, .030, -.094, .0210), (-.220, .040, -.066, .0210), (-.130, .050, -.026, .0185), (-.080, .056, .006, .0170), (-.038, .064, .022, .0180)], "noyer", expo=2.4, k=6)
    loft([(-.300, .027, -.091, .0190), (-.292, .031, -.096, .0215), (-.288, .031, -.096, .0213)], "acier_noirci", expo=2.4, k=2)
    tube([(.022, .008), (.028, -.022), (.052, -.028), (.078, -.020), (.084, .006)], .0030, "acier_noirci", plat=2.6)
    with mobile("detente"):
        tube([(.040, .008), (.043, -.006), (.038, -.016), (.030, -.020)], [.0034, .0030, .0024, .0016], "acier_noirci")
    for s in (1, -1):
        for xx, zz, r in ((-.020, .046, .006), (.030, .022, .004), (.070, .040, .0035), (.200, .060, .0035)):
            vis(xx, zz, s * (.0202 if zz > .03 else .0182), r, "acier_noirci")
    return (.552, 0, z)


# ------------------------------------------------------------------ armement de guerre (1917-1918)
def baionnette_en(x0, z):
    """Baïonnette-sabre : la garde en x0."""
    lame([(x0 + .004, z + .013, z - .013, .0060), (x0 + .060, z + .012, z - .013, .0058), (x0 + .330, z + .011, z - .013, .0050), (x0 + .390, z + .008, z - .008, .0034), (x0 + .425, z + .0005, z - .0005, .0004)], "acier_lame", .5)
    for s_ in (1, -1):
        tube([(x0 + .040, s_ * .0028, z + .002), (x0 + .160, s_ * .0029, z + .002), (x0 + .300, s_ * .0024, z + .002)], [.0012, .0030, .0012], "acier_lame", n=8, plat=.16)
    boite(x0, 0, z + .002, .008, .020, .050, "acier_parker", .0015)
    loft([(x0 - .115, z + .012, z - .016, .0095), (x0 - .100, z + .014, z - .015, .0110), (x0 - .050, z + .012, z - .012, .0105), (x0 - .006, z + .013, z - .013, .0100)], "noyer", expo=2.6)
    boite(x0 - .122, 0, z - .001, .016, .019, .030, "acier_noirci", .003)


def baionnette():
    baionnette_en(.060, 0)
    return (.485, 0, 0)


def fusil_enfield():
    bout = fusil_verrou()
    for s_ in (.0062, -.0062):
        prisme([(.708, .046), (.736, .046), (.732, .068), (.720, .064)], .0022, "acier_parker", .0005, s_)
        prisme([(.015, .050), (.060, .055), (.040, .082), (.022, .074)], .0025, "acier_parker", .0005, s_ * 1.6)
    return bout


def fusil_lunette():
    bout = fusil_verrou()
    lunette(.092)
    return bout


def fusil_tranchee():
    bout = fusil_pompe()
    z = .038
    anneaux = []
    for x in (.215, .217, .598, .600):
        arc = [math.radians(a) for a in range(-25, 206, 15)]
        ep = .0212 if x in (.217, .598) else .0200
        anneaux.append([(x, ep * math.cos(a), z + ep * math.sin(a)) for a in arc] + [(x, .0180 * math.cos(a), z + .0180 * math.sin(a)) for a in arc[::-1]])
    _anneaux(anneaux, "acier_parker", 0, "cache_canon")
    for i in range(11):
        for a in (35, 90, 145):
            d = V((0, math.cos(math.radians(a)), math.sin(math.radians(a))))
            tour([(0, .0055), (.0004, .0055)], "noir", V((.248 + i * .0316, 0, z)) + d * .0209, d, n=12)
    loft([(.596, z + .022, -.008, .019), (.636, z + .022, -.008, .019)], "acier_noirci", expo=2.8, k=1, biseau=.0015)
    with mobile("baionnette"):
        baionnette_en(.738, .006)
    return bout


def fusil_mitrailleur():
    z = .068
    loft([(-.400, .052, -.090, .022), (-.300, .060, -.062, .022), (-.180, .066, -.016, .019), (-.095, .070, .012, .017), (-.028, .086, .016, .020)], "noyer", expo=2.4)
    loft([(-.410, .050, -.088, .0215), (-.401, .054, -.093, .0232), (-.397, .054, -.093, .023)], "acier_noirci", expo=2.4, k=2)
    prisme([(-.030, .020), (-.030, .088), (-.016, .096), (.270, .096), (.282, .088), (.282, .018), (.240, .012), (-.014, .012)], .046, "acier_parker", .004, seg=3)
    prisme([(-.032, .020), (.112, .020), (.102, .000), (.020, -.002), (-.030, .006)], .036, "acier_parker", .002)
    prisme([(-.034, .012), (.014, .012), (-.002, -.034), (-.014, -.074), (-.052, -.072), (-.046, -.034)], .028, "noyer", .009, seg=4)
    tube([(.018, .006), (.024, -.022), (.048, -.028), (.074, -.020), (.082, .002)], .0030, "acier_parker", plat=2.6)
    boite(.150, -.0232, .062, .078, .0006, .022, "noir", 0)
    boite(.132, -.0235, .062, .040, .0006, .015, "acier_noirci", 0)
    filet([(-.022, .080), (.262, .080), (.270, .072), (.270, .030)], .0231)
    filet([(-.022, .034), (.262, .034)], .0231)
    for x_, z_ in ((-.008, .030), (.060, .024), (.245, .030)):
        goupille_flanc(x_, z_, .0232, .0042)
        goupille_flanc(x_, z_, -.0232, .0042)
    tube([(.000, .0245, .018), (.034, .0252, .012)], .0032, "acier_noirci", n=8)
    tour([(0, .0070), (.003, .0060)], "acier_noirci", (.000, .023, .018), (0, 1, 0), n=16)
    tour([(0, .0165), (.030, .0165), (.032, .0130)], "acier_noirci", (.648, 0, .040), n=16, biseau=.001)
    grenadiere(-.290, -.064)
    for s_ in (.0085, -.0085):
        prisme([(.742, .076), (.776, .076), (.772, .100), (.758, .096)], .0022, "acier_parker", .0005, s_)
    with mobile("detente"):
        tube([(.040, .006), (.043, -.008), (.038, -.017), (.030, -.021)], [.0034, .0030, .0024, .0016], "acier_noirci")
    with mobile("chargeur"):
        prisme([(.120, .016), (.212, .016), (.224, -.132), (.132, -.132)], .026, "acier_bronze", .003)
        for d in (.030, .062):
            prisme([(.121 + d, .000), (.127 + d, .000), (.138 + d, -.122), (.132 + d, -.122)], .028, "acier_bronze", .0012)
        prisme([(.130, -.130), (.226, -.130), (.227, -.142), (.131, -.142)], .030, "acier_noirci", .002)
    canon(.280, .800, .0130, .0095, z, "acier_parker")
    tour([(0, .0130), (.050, .0130), (.052, .0110)], "acier_parker", (.752, 0, z))
    for i in range(3):
        for s_ in (1, -1):
            boite(.764 + i * .012, s_ * .0128, z, .004, .001, .014, "noir", 0)
    tour([(0, .0110), (.385, .0110)], "acier_parker", (.280, 0, .040))
    boite(.665, 0, .052, .026, .022, .040, "acier_parker", .003)
    loft([(.284, .072, .018, .026), (.340, .070, .022, .024), (.450, .068, .028, .022), (.552, .064, .030, .018)], "noyer", expo=2.6)
    boite(.005, 0, .101, .050, .022, .009, "acier_noirci", .0015)
    prisme([(-.014, .104), (-.006, .104), (.000, .124), (-.008, .124)], .014, "acier_noirci", .0006)
    prisme([(.752, z + .011), (.768, z + .011), (.764, z + .032), (.759, z + .032)], .0025, "acier_noirci", .0004)
    with mobile("armement"):
        tour([(0, .004), (.016, .004), (.018, .0095), (.030, .0095), (.031, .005)], "acier_noirci", (.205, .022, .070), (0, 1, 0), n=16)
    with mobile("bipied"):
        for s_ in (1, -1):
            tube([(.700, s_ * .020, .056), (.470, s_ * .034, .050)], .0058, "acier_parker", n=10)
            tube([(.470, s_ * .034, .050), (.452, s_ * .036, .049)], .0085, "acier_noirci", n=10)
        boite(.700, 0, .058, .022, .046, .022, "acier_parker", .003)
    for x in (.000, .100, .250):
        for s_ in (1, -1):
            vis(x, .052, s_ * .0232, .0044, "acier_noirci")
    return (.802, 0, z)


def mitrailleuse():
    """Mitrailleuse à refroidissement par eau sur trépied ; origine au sol."""
    z = .56
    tour([(0, .050), (.030, .058), (.060, .050), (.075, .030)], "peinture_olive", (0, 0, z - .200), (0, 0, 1), n=28, biseau=.002)
    for x, y in ((.46, 0), (-.34, .32), (-.34, -.32)):
        tube([(x * .08, y * .10, z - .175), (x, y, .030)], [.022, .017], "peinture_olive", n=12)
        tour([(0, .038), (.014, .030), (.040, .010)], "acier_noirci", (x * 1.01, y * 1.01, 0), (0, 0, 1), n=16)
    for x, y in ((-.34, .32), (-.34, -.32)):
        tube([(x * .55, y * .55, z * .42), (.46 * .55, 0, z * .42)], .007, "acier_noirci")
    tour([(0, .078), (.150, .078), (.162, .060), (.174, .022), (.196, .022), (.200, .028)], "peinture_olive", (.330, -.260, .012), (0, 0, 1), n=24, biseau=.003)
    tube([(.680, .000, z - .034), (.700, -.090, z - .160), (.620, -.220, .300), (.430, -.290, .215), (.330, -.260, .205)], .0095, "noir", n=10, k=8)
    with mobile("lacet"):
        for x_, y_, z_, axe in ((-.090, -.052, z - .135, (0, -1, 0)), (-.052, 0, z - .100, (-1, 0, 0))):
            centre = V((x_, y_, z_))
            d = V(axe)
            a = d.orthogonal().normalized()
            b = d.cross(a)
            tube([tuple(centre + d * .022 + a * (.030 * math.cos(t)) + b * (.030 * math.sin(t))) for t in np.linspace(0, math.tau, 25)], .0042, "acier_noirci", n=8, k=2)
            for i in range(3):
                t = math.tau * i / 3
                tube([tuple(centre + d * .022), tuple(centre + d * .022 + a * (.030 * math.cos(t)) + b * (.030 * math.sin(t)))], .0030, "acier_noirci", n=8)
            tube([tuple(centre - d * .030), tuple(centre + d * .026)], .0075, "acier_noirci", n=10)
        tour([(0, .026), (.050, .026), (.055, .020), (.085, .020)], "acier_noirci", (0, 0, z - .130), (0, 0, 1), n=20)
        for s_ in (1, -1):
            prisme([(-.040, z - .085), (.040, z - .085), (.020, z - .030), (-.020, z - .030)], .012, "peinture_olive", .002, s_ * .043)
        boite(-.015, .130, z - .100, .200, .100, .160, "peinture_olive", .006)
        boite(-.015, .130, z - .016, .206, .106, .010, "peinture_olive", .002)
        tube([(-.015, .090, z - .050), (-.015, .045, z - .070)], .008, "acier_noirci")
    with mobile("site"):
        prisme([(-.225, z - .058), (-.225, z + .052), (-.212, z + .062), (.108, z + .062), (.122, z + .050), (.122, z - .058)], .072, "acier_bronze", .005, seg=3)
        boite(-.045, 0, z + .068, .250, .056, .016, "acier_bronze", .004)
        tour([(0, .040), (.010, .048), (.040, .048), (.044, .0455), (.580, .0455), (.584, .048), (.610, .048), (.622, .036)], "peinture_olive", (.122, 0, z), biseau=.0015)
        tour([(0, .012), (.014, .012), (.018, .006)], "laiton", (.170, 0, z + .044), (0, 0, 1), n=16)
        tube([(.640, .030, z - .034), (.640, .052, z - .048)], .008, "acier_noirci")
        canon(.744, .800, .0125, .0105, z, "acier_bronze")
        boite(.720, 0, z + .055, .016, .008, .022, "acier_noirci", .001)
        prisme([(.712, z + .064), (.728, z + .064), (.723, z + .082), (.718, z + .082)], .003, "acier_noirci", .0004)
        boite(-.150, 0, z + .082, .040, .034, .016, "acier_noirci", .002)
        for s_ in (.014, -.014):
            prisme([(-.162, z + .086), (-.148, z + .086), (-.148, z + .140), (-.158, z + .140)], .003, "acier_noirci", .0005, s_)
        boite(-.154, 0, z + .116, .005, .028, .007, "acier_noirci", .0006)
        prisme([(-.262, z - .030), (-.222, z - .030), (-.232, z - .075), (-.246, z - .150), (-.284, z - .146), (-.272, z - .072)], .030, "noyer", .010, seg=4)
        prisme([(-.262, z - .032), (-.222, z - .014), (-.222, z - .048), (-.252, z - .046)], .026, "acier_bronze", .002)
        for i in range(12):
            for s_ in (1, -1):
                goupille_flanc(-.200 + i * .027, z - .046, s_ * .0362, .0032, "acier_bronze")
                goupille_flanc(-.200 + i * .027, z + .046, s_ * .0362, .0032, "acier_bronze")
        boite(.040, 0, z + .070, .070, .090, .014, "acier_noirci", .003)
        for x_ in (.200, .640):
            tour([(0, .0495), (.012, .0495)], "acier_noirci", (x_, 0, z), n=32, biseau=.0015)
        with mobile("detente"):
            tube([(-.226, z - .056), (-.224, z - .072), (-.230, z - .082)], [.0038, .0032, .0022], "acier_noirci")
        with mobile("armement"):
            tour([(0, .005), (.024, .005), (.026, .011), (.060, .011), (.062, .006)], "noyer", (.030, -.034, z + .012), (0, -1, 0), n=18)
        for x, zz in ((-.190, z - .030), (-.100, z + .030), (.010, z - .030), (.090, z + .030)):
            for s_ in (1, -1):
                vis(x, zz, s_ * .0362, .0065, "acier_noirci")
        with mobile("bande"):
            chemin = lisse([(.042, z + .040), (.070, z + .040), (.102, z + .018), (.116, z - .020), (.116, z - .050)], 4)
            for i, (y, zz) in enumerate(chemin):
                tour([(0, .0055), (.052, .0055), (.064, .0038), (.078, .0012)], "laiton", (-.050, y, zz), (1, 0, 0), n=10)
                boite(-.030, y, zz, .022, .0075, .0125, "cuir", .001)
    return (.802, 0, z)


def mortier():
    """Mortier de tranchée : plaque de base, tube, bipied ; origine au sol."""
    d = V((math.cos(math.radians(55)), 0, math.sin(math.radians(55))))
    bas = V((0, 0, .070))
    boite(-.02, 0, .016, .340, .340, .032, "peinture_olive", .006)
    for s_ in (.11, -.11):
        boite(-.02, s_, .040, .300, .016, .018, "peinture_olive", .003)
    tour([(0, .034), (.030, .040), (.050, .028)], "acier_noirci", (0, 0, .026), (0, 0, 1), n=24, biseau=.002)
    with mobile("obus"):
        tour([(0, .010), (.020, .022), (.070, .022), (.095, .037), (.200, .037), (.250, .022), (.280, .006)], "peinture_olive", bas + d * .06, d, n=24)
        tour([(0, .011), (.030, .009)], "laiton", bas + d * .338, d, n=12)
    with mobile("tube"):
        tour([(-.012, .030), (.000, .052), (.050, .052), (.056, .047), (1.190, .047), (1.195, .053), (1.250, .053), (1.251, .046)], "peinture_olive", bas, d, n=32, biseau=.0015)
        tour([(0, .040), (.0004, .040)], "noir", bas + d * 1.2514, d, n=32)
        tour([(0, .057), (.060, .057)], "acier_noirci", bas + d * .820, d, n=32, biseau=.003)
    col = bas + d * .850
    for s_ in (1, -1):
        tube([(col.x, s_ * .055, col.z), (col.x + .300, s_ * .300, .025)], [.020, .016], "peinture_olive", n=12)
        tour([(0, .040), (.016, .030), (.045, .010)], "acier_noirci", (col.x + .303, s_ * .303, 0), (0, 0, 1), n=16)
    tube([(col.x + .150, .178, col.z * .52), (col.x + .150, -.178, col.z * .52)], .008, "acier_noirci")
    tube([(col.x + .150, 0, col.z * .52), (col.x + .040, 0, col.z - .070)], .011, "acier_noirci")
    tour([(0, .032), (.012, .032)], "laiton", (col.x + .150, .060, col.z * .52), (0, 1, 0), n=20, biseau=.002)
    b = bas + d * 1.25
    return (b.x, 0, b.z)


def roue(y, rayon=.650):
    z = rayon
    cercle = [(rayon - .045) * np.array((math.cos(a), math.sin(a))) for a in np.linspace(0, math.tau, 49)]
    tube([(c[0], y, z + c[1]) for c in cercle], .034, "peinture_olive", n=10, plat=1.0, k=2)
    cercle = [(rayon - .010) * np.array((math.cos(a), math.sin(a))) for a in np.linspace(0, math.tau, 49)]
    tube([(c[0], y, z + c[1]) for c in cercle], .011, "acier_noirci", n=10, plat=3.4, k=2)
    for i in range(12):
        a = math.tau * i / 12
        d = V((math.cos(a), 0, math.sin(a)))
        tour([(.070, .030), (.200, .024), (rayon - .070, .028)], "peinture_olive", (0, y, z), d, n=12)
    s_ = 1 if y > 0 else -1
    tour([(-.085, .070), (-.050, .100), (.040, .100), (.060, .070), (.130, .058), (.145, .030)], "peinture_olive", (0, y, z), (0, s_, 0), n=24, biseau=.004)
    for i in range(6):
        a = math.tau * i / 6
        tour([(0, .010), (.008, .008)], "acier_noirci", (.075 * math.cos(a), y + s_ * .040, z + .075 * math.sin(a)), (0, s_, 0), n=8)


def canon_campagne():
    """Canon de campagne de 75 mm ; origine au sol, entre les roues."""
    za, zc = .650, .985
    with mobile("roue_g"):
        roue(.780)
    with mobile("roue_d"):
        roue(-.780)
    tour([(0, .048), (1.56, .048)], "acier_noirci", (0, -.780, za), (0, 1, 0), n=20)
    for s_ in (1, -1):
        tube([(.020, s_ * .150, za), (-.600, s_ * .120, .500), (-1.950, s_ * .050, .115)], .042, "peinture_olive", n=8, plat=.75)
        boite(.000, s_ * .165, .780, .160, .040, .260, "peinture_olive", .006)
    for x in (-.55, -1.10, -1.60):
        zz = np.interp(x, [-1.95, -.60, .02], [.115, .500, za])
        boite(x, 0, zz, .070, .260 - abs(x) * .08, .050, "peinture_olive", .006)
    prisme([(-2.12, .000), (-1.96, .000), (-1.90, .140), (-2.06, .150)], .240, "acier_noirci", .008)
    tube([(-1.98, -.10, .15), (-2.14, -.08, .22), (-2.14, .08, .22), (-1.98, .10, .15)], .014, "acier_noirci")
    # bouclier
    for s_ in (1, -1):
        boite(.170, s_ * .420, 1.020, .014, .540, .860, "peinture_olive", .004)
        boite(.176, s_ * .420, .470, .012, .540, .200, "peinture_olive", .004)
        for y in (.19, .42, .65):
            for zz in (.64, 1.40):
                tour([(0, .012), (.007, .009)], "acier_noirci", (.162, s_ * y, zz), (-1, 0, 0), n=10)
    boite(.170, 0, 1.320, .012, .320, .260, "peinture_olive", .004)
    with mobile("berceau"):
        boite(.170, 0, .870, 1.300, .190, .110, "peinture_olive", .014)
        tour([(0, .052), (.020, .060), (1.340, .060), (1.360, .045)], "peinture_olive", (-.470, 0, .880), n=28)
        boite(-.100, .150, 1.000, .110, .060, .090, "acier_noirci", .008)
        tour([(0, .020), (.200, .020), (.205, .024), (.240, .024)], "laiton", (-.180, .155, 1.070), n=16)
        for s_ in (1, -1):
            tour([(0, .055), (.012, .055), (.014, .030), (.024, .030)], "acier_noirci", (-.100, s_ * .190, .900), (0, s_, 0), n=24)
            for i in range(6):
                a = math.tau * i / 6
                tour([(0, .007), (.026, .007)], "laiton", (-.100 + .048 * math.cos(a), s_ * .214, .900 + .048 * math.sin(a)), (0, s_, 0), n=8)
        with mobile("canon"):
            tour([(0, .092), (.160, .095), (.340, .085), (.700, .074), (2.140, .050), (2.160, .060), (2.230, .060), (2.232, .050)], "peinture_olive", (-.480, 0, zc), n=36, biseau=.002)
            tour([(0, .0375), (.0005, .0375)], "noir", (1.7525, 0, zc), n=32)
            with mobile("culasse"):
                tour([(0, .060), (.020, .078), (.050, .078)], "acier_lame", (-.531, 0, zc - .012), n=36, biseau=.003)
                tube([(-.535, -.030, zc - .040), (-.580, -.090, zc - .070), (-.585, -.150, zc - .070)], .013, "acier_noirci")
                tour([(-.018, .006), (-.012, .019), (.012, .019), (.018, .006)], "laiton", (-.585, -.155, zc - .070), (0, 1, 0), n=16)
    return (1.752, 0, zc)


def grenade():
    """Grenade quadrillée, tenue verticalement ; origine au milieu du corps."""
    anneaux = []
    for zz, r in lisse([(-.047, .010), (-.044, .020), (-.034, .0265), (-.012, .0295), (.012, .0295), (.032, .0255), (.042, .017), (.046, .012)], 8):
        rainz = 1 - .09 * max(0.0, math.cos((zz + .001) * math.tau / .0185)) ** 14
        a = []
        for i in range(96):
            th = math.tau * i / 96
            rr = r * rainz * (1 - .09 * max(0.0, math.cos(th * 8)) ** 14 * min(1.0, max(0.0, (.040 - abs(zz)) * 120)))
            a.append((rr * math.cos(th), rr * math.sin(th), zz))
        anneaux.append(a)
    _anneaux(anneaux, "peinture_olive", 0, "corps")
    tour([(0, .013), (.012, .013), (.014, .0095), (.030, .0095), (.034, .007)], "acier_noirci", (0, 0, .045), (0, 0, 1), n=24, biseau=.001)
    with mobile("cuillere"):
        tube([(-.006, 0, .079), (.012, 0, .080), (.022, 0, .066), (.030, 0, .040), (.035, 0, .012), (.033, 0, -.022)], .0018, "acier_parker", n=8, plat=4.2)
    with mobile("goupille"):
        tube([(-.002, -.010, .072), (-.002, .012, .072)], .0014, "laiton", n=8)
        tube([(-.002 + .011 * math.cos(a), .023 + .002 * math.sin(a), .072 + .011 * math.sin(a)) for a in np.linspace(math.pi, math.pi * 3, 17)], .0013, "acier_lame", n=8, k=2)
    return (0, 0, .080)


# ------------------------------------------------------------------ armes blanches et de poing
def couteau_chasse():
    loft([(-.056, .013, -.014, .0105), (-.035, .012, -.013, .0095), (-.005, .0135, -.0145, .0115), (.025, .012, -.013, .0100), (.050, .0135, -.015, .0108)], "cuir_rondelles", expo=2.2)
    loft([(-.072, .012, -.012, .0085), (-.068, .0155, -.0165, .012), (-.058, .015, -.016, .012), (-.055, .013, -.014, .0108)], "acier_lame", expo=2.4, k=3)
    boite(.053, 0, -.001, .005, .020, .046, "laiton", .002)
    lame([(.055, .013, -.014, .0048), (.070, .0135, -.0150, .0048), (.100, .0140, -.0160, .0046), (.135, .0135, -.0170, .0042), (.152, .0090, -.0160, .0036), (.166, .0060, -.0130, .0030), (.180, .0055, -.0080, .0022), (.192, .0075, -.0010, .0012), (.200, .0100, .0092, .0003)])
    for s_ in (1, -1):
        tube([(.066, s_ * .00222, .0062), (.100, s_ * .00236, .0068), (.134, s_ * .00196, .0062)], [.0009, .0016, .0009], "acier_lame", n=8, plat=.22)
        tube([(.060, s_ * .00245, .0112), (.140, s_ * .00212, .0108)], .00045, "acier_lame", n=6)
    return (.200, 0, .010)


def canif():
    loft([(-.048, .006, -.006, .0040), (-.042, .0085, -.0088, .0058), (-.015, .0080, -.0080, .0060), (.020, .0088, -.0090, .0060), (.040, .0082, -.0082, .0055), (.046, .006, -.006, .0040)], "os", expo=2.8)
    for x0, x1 in ((-.050, -.038), (.034, .048)):
        loft([(x0, .0070, -.0070, .0048), (x0 + .002, .0092, -.0095, .0064), (x1 - .002, .0092, -.0095, .0064), (x1, .0070, -.0070, .0048)], "laiton", expo=2.8, k=3)
    with mobile("lame"):
        lame([(.046, .0050, -.0060, .0024), (.052, .0068, -.0072, .0026), (.080, .0072, -.0080, .0024), (.100, .0062, -.0075, .0020), (.114, .0030, -.0050, .0014), (.124, -.0014, -.0018, .0003)])
        tube([(.062, .0016, .0045), (.082, .0016, .0048)], .0006, "noir")
    for s in (1, -1):
        for x in (.041, -.020, .006):
            tour([(0, .0022), (.0008, .0016)], "laiton", (x, s * .0062, 0), (0, s, 0), n=14)
    return (.124, 0, -.0016)


def rasoir():
    with mobile("lame"):
        lame([(.012, .0070, -.0085, .0038), (.022, .0085, -.0115, .0050), (.050, .0090, -.0120, .0050), (.084, .0088, -.0115, .0046), (.090, .0070, -.0100, .0028), (.092, .0040, -.0070, .0008)], "acier_lame", .80)
        tube([(.016, .000), (.000, .001), (-.016, .004), (-.030, .012), (-.040, .022)], [.0050, .0042, .0034, .0028, .0016], "acier_lame", plat=.45)
    for s in (1, -1):
        prisme([tuple(p) for p in lisse([(.006, .006), (-.020, -.010), (-.060, -.040), (-.096, -.066), (-.108, -.082), (-.096, -.086), (-.070, -.064), (-.030, -.034), (.000, -.012), (.010, -.002)], 4, True)], .0024, "corne", .0009, s * .0030)
        for x, zz in ((.000, -.000), (-.092, -.072)):
            tour([(0, .0026), (.0008, .0018)], "laiton", (x, s * .0042, zz), (0, s, 0), n=14)
    return (.092, 0, -.002)


def couteau_tranchee():
    loft([(-.055, .011, -.011, .0085), (-.020, .012, -.012, .0095), (.020, .012, -.012, .0095), (.055, .011, -.011, .0085)], "laiton", expo=2.6)
    for i in range(4):
        x = -.041 + i * .0275
        contour = [(x + .0140 * math.cos(t), -.030 + .0215 * math.sin(t)) for t in np.linspace(math.pi / 2, math.pi / 2 + math.tau, 9)]
        tube(contour, .0042, "laiton", plat=1.3, k=5)
        tour([(0, .0045), (.005, .0030), (.010, .0004)], "laiton", (x, 0, -.053), (0, 0, -1), n=14)
    tour([(0, .0100), (.008, .0115), (.012, .0080), (.022, .0004)], "laiton", (-.054, 0, 0), (-1, 0, 0), n=18, biseau=.0006)
    boite(.059, 0, -.003, .008, .022, .040, "laiton", .0025)
    lame([(.062, .0125, -.0125, .0062), (.100, .0130, -.0130, .0060), (.170, .0100, -.0100, .0050), (.210, .0065, -.0065, .0036), (.235, .0004, -.0004, .0004)], "acier_noirci", double=True)
    return (.235, 0, 0)


def coupe_canne():
    loft([(-.075, .014, -.022, .0095), (-.062, .016, -.020, .0105), (-.020, .012, -.016, .0110), (.030, .014, -.016, .0112), (.070, .016, -.018, .0100)], "hickory", expo=2.4)
    for x in (-.045, -.005, .040):
        for s in (1, -1):
            tour([(0, .0050), (.0008, .0044)], "laiton", (x, s * .0106, -.002), (0, s, 0), n=16)
    prisme([(.020, .010), (.080, .014), (.090, .020), (.090, -.022), (.060, -.012), (.020, -.008)], .0042, "acier_noirci", .0006)
    lame([(.085, .0200, -.0220, .0038), (.150, .0240, -.0300, .0036), (.280, .0300, -.0440, .0034), (.385, .0340, -.0520, .0032), (.405, .0340, -.0500, .0028), (.412, .0320, -.0440, .0012)], "acier_noirci", .35)
    lame([(.090, -.0135, -.0224, .0042), (.150, -.0200, -.0304, .0040), (.280, -.0340, -.0444, .0038), (.385, -.0420, -.0524, .0036), (.402, -.0420, -.0505, .0030)], "acier_lame", .6)
    prisme([(.382, .030), (.406, .030), (.408, .052), (.398, .066), (.380, .068), (.368, .060), (.382, .058), (.392, .052)], .0034, "acier_noirci", .0008)
    tube([(-.066, .000, .004), (-.066, .016, -.010), (-.072, .012, -.050), (-.072, -.012, -.050), (-.066, -.016, -.010), (-.066, .000, .004)], .0018, "cuir")
    return (.412, 0, .032)


def hachette():
    loft([(-.085, .016, -.020, .0110), (-.068, .019, -.019, .0125), (-.030, .013, -.013, .0100), (.060, .012, -.012, .0095), (.170, .013, -.013, .0100), (.265, .015, -.015, .0115), (.283, .015, -.015, .0110)], "hickory", expo=2.3)

    def tete(stations, mat):
        anneaux = [[(xa, -e / 2, zz), (xa, e / 2, zz), (xb, e / 2, zz), (xb, -e / 2, zz)] for zz, xa, xb, e in stations]
        _anneaux(anneaux, mat, .0016, "tete")

    tete([(.040, .232, .272, .024), (.022, .232, .272, .030), (-.018, .232, .272, .030), (-.032, .234, .268, .018), (-.060, .226, .272, .011), (-.084, .212, .280, .0070)], "acier_noirci")
    tete([(-.084, .212, .280, .0070), (-.092, .209, .282, .0040), (-.101, .207, .283, .0004)], "acier_lame")
    boite(.252, 0, .0405, .026, .004, .002, "noir", 0)
    return (.245, 0, -.100)


def matraque():
    profil = [(-.100, .006), (-.096, .016), (-.085, .0185), (-.075, .0150)]
    x = -.064
    while x < .040:
        profil += [(x, .0165), (x + .005, .0165), (x + .0065, .0145), (x + .0085, .0145), (x + .010, .0165)]
        x += .016
    profil += [(.048, .0165), (.055, .0195), (.062, .0165), (.200, .0190), (.310, .0205), (.328, .0180), (.336, .010), (.338, .001)]
    tour(profil, "noyer_sombre", n=32)
    tube([(-.070, .0150, .000), (-.085, .034, -.020), (-.100, .028, -.072), (-.108, .000, -.096), (-.100, -.028, -.072), (-.085, -.034, -.020), (-.070, -.0150, .000)], .0022, "cuir", plat=2.0)
    return (.338, 0, 0)


# ------------------------------------------------------------------ finitions de la quatrième passe
def finir_revolver():
    perle(.1635, .045 + .0162, .0020)
    anneau_ = [(-.032 + .0062 * math.cos(a), 0, -.0715 + .0062 * math.sin(a)) for a in np.linspace(0, math.tau, 25)]
    tube(anneau_, .0014, "acier_noirci", n=8, k=2)


def finir_pistolet():
    for s in (1, -1):
        tour([(0, .0058), (.0012, .0048), (.0018, .0016)], "laiton", (-.022, s * .0140, -.020), (0, s, 0), n=18)


def finir_derringer():
    filet([(.000, .050), (-.012, .040), (-.018, .024), (-.010, .014), (.004, .016)], .0083, "laiton", .0006)


def finir_carabine_levier():
    clou(-.230, .010, "laiton", -.055)


def finir_fusil_verrou():
    clou(-.240, .011, "acier_parker", -.055)


def finir_fusil_deux_coups():
    clou(-.250, .012, "os", -.055)


def finir_fusil_pompe():
    clou(-.230, .010, "laiton", -.055)


def finir_mitraillette():
    for s in (1, -1):
        tour([(0, .0060), (.0012, .0050), (.0018, .0018)], "laiton", (-.022, s * .0133, -.046), (0, s, 0), n=18)


def finir_fusil_enfield():
    clou(-.240, .012, "laiton", -.055)
    collier(.520, "laiton", .0016, .02, .008)


def finir_fusil_lunette():
    ligature(-.235, -.155, "cuir", .0022, -.05)


def finir_fusil_tranchee():
    collier(-.150, "cuir", .0028, -.03, .010)


def finir_fusil_mitrailleur():
    clou(-.250, .012, "laiton", -.02)


def finir_mitrailleuse():
    with mobile("lacet"):
        boite(-.015, .181, .56 - .100, .070, .0024, .040, "laiton", .0004)


def finir_mortier():
    d = V((math.cos(math.radians(55)), 0, math.sin(math.radians(55))))
    with mobile("tube"):
        for t in (.400, .440):
            tour([(0, .0495), (.012, .0495)], "laiton", V((0, 0, .070)) + d * t, d, n=32, biseau=.001)


def finir_canon_campagne():
    for s in (1, -1):
        for i in range(8):
            tour([(0, .011), (.006, .008)], "acier_noirci", (.163, s * (.180 + i * .068), 1.425), (-1, 0, 0), n=10)


def finir_grenade():
    tube([(.0136 * math.cos(a), .0136 * math.sin(a), .0505) for a in np.linspace(0, math.tau, 33)], .0012, "laiton", n=8, k=2)


def finir_couteau_chasse():
    collier(-.044, "laiton", .0010, 0, .005)


def finir_baionnette():
    for x in (-.022, .022):
        clou(x, .0042, "laiton")


def finir_canif():
    for s in (1, -1):
        boite(-.008, s * .0061, 0, .018, .0008, .0060, "laiton", 0)


def finir_rasoir():
    for s in (1, -1):
        tour([(0, .0036), (.0009, .0028)], "laiton", (-.048, s * .0040, -.032), (0, s, 0), n=16)


def finir_couteau_tranchee():
    tube([(-.070, .004, 0), (-.086, .016, -.020), (-.094, 0, -.052), (-.086, -.016, -.020), (-.070, -.004, 0)], .0026, "cuir", n=8, k=8)


def finir_coupe_canne():
    ligature(-.068, -.052, "cuir", .0016)


def finir_hachette():
    ligature(-.060, .010, "cuir", .0020)


def finir_matraque():
    collier(.296, "laiton", .0016, 0, .010)


def finie(nom, fabriquer):
    """L'arme puis ses finitions ; les armes dérivées appellent la fonction nue et gardent les leurs."""
    def f():
        bout = fabriquer()
        globals()["finir_" + nom]()
        return bout

    return f


ARMES = {
    "revolver": ("Revolver de service", revolver), "pistolet": ("Pistolet automatique", pistolet), "derringer": ("Pistolet de poche à deux canons", derringer),
    "carabine_levier": ("Carabine à levier", carabine_levier), "fusil_verrou": ("Fusil à verrou", fusil_verrou), "fusil_deux_coups": ("Fusil de chasse à deux coups", fusil_deux_coups),
    "fusil_pompe": ("Fusil à pompe", fusil_pompe), "mitraillette": ("Mitraillette à tambour", mitraillette), "couteau_chasse": ("Couteau de chasse", couteau_chasse),
    "canif": ("Canif en os", canif), "rasoir": ("Rasoir coupe-chou", rasoir), "couteau_tranchee": ("Couteau de tranchée", couteau_tranchee), "coupe_canne": ("Coupe-coupe à canne", coupe_canne),
    "hachette": ("Hachette", hachette), "matraque": ("Matraque", matraque),
    "fusil_enfield": ("Fusil de guerre Enfield", fusil_enfield), "fusil_lunette": ("Fusil à lunette", fusil_lunette), "fusil_tranchee": ("Fusil de tranchée à baïonnette", fusil_tranchee),
    "fusil_mitrailleur": ("Fusil-mitrailleur", fusil_mitrailleur), "baionnette": ("Baïonnette-sabre", baionnette), "grenade": ("Grenade", grenade),
    "mitrailleuse": ("Mitrailleuse sur trépied", mitrailleuse), "mortier": ("Mortier de tranchée", mortier), "canon_campagne": ("Canon de campagne de 75 mm", canon_campagne),
}
ARMES = {n: (titre, finie(n, f)) for n, (titre, f) in ARMES.items()}


# ------------------------------------------------------------------ accessoires des variantes
def surface_crosse(x, angle, d=0.0, expo=2.4):
    """Point sur le flanc de la crosse : angle 0 = côté gauche, pi = côté droit."""
    P = np.array(lisse(STOCK, 7))
    P = P[np.argsort(P[:, 0])]
    zh, zb, w = (float(np.interp(x, P[:, 0], P[:, j])) for j in (1, 2, 3))
    c, q = math.cos(angle), math.sin(angle)
    return V((x, (w + d) * math.copysign(abs(c) ** (2 / expo), c), (zh + zb) / 2 + ((zh - zb) / 2 + d) * math.copysign(abs(q) ** (2 / expo), q)))


def bague(x, expo=2.4, r_=.0009, mat="laiton", d=.0006):
    tube([tuple(surface_crosse(x, a, d, expo)) for a in np.linspace(0, math.tau, 41)], r_, mat, n=6, k=2)


def manche_entoure(x0, x1, mat="cuir"):
    """Tours de lanière autour d'un manche : suit la section des sommets déjà posés."""
    pts = [v.co for o, n_ in PIECES for v in o.data.vertices if n_ == "racine" and x0 - .03 < v.co.x < x1 + .03]
    X = np.array([(v.x, v.y, v.z) for v in pts])
    for x in np.arange(x0, x1, .0042):
        pres = X[np.abs(X[:, 0] - x) < .025]
        if not len(pres):
            continue
        ry, z0, z1 = np.abs(pres[:, 1]).max(), pres[:, 2].min(), pres[:, 2].max()
        tube([(x, (ry + .0006) * math.cos(a), (z0 + z1) / 2 + ((z1 - z0) / 2 + .0006) * math.sin(a)) for a in np.linspace(0, math.tau, 33)], .0022, mat, n=6, plat=1.0, k=2)


def accessoires(nom, t):
    acc = t.get("accessoires", [])
    if "bretelle" in acc:
        (x0, z0), (x1, z1) = (variantes.deformer(t, (x, 0, z))[::2] for x, z in variantes.BRETELLES[nom])
        creux = .055 + .05 * t["sens"]
        tube([(x0, 0, z0), (x0 + (x1 - x0) * .25, .004, z0 + (z1 - z0) * .25 - creux * .8), (x0 + (x1 - x0) * .55, .007, z0 + (z1 - z0) * .55 - creux),
              (x0 + (x1 - x0) * .82, .003, z0 + (z1 - z0) * .82 - creux * .55), (x1, 0, z1)], .0034, "cuir", n=10, plat=3.8, k=10)
    if STOCK and "clous" in acc:
        motif = [(-.215 + i * .016, .0) for i in range(8)] if t["sens"] < .5 else [(-.17 + dx * .011, dz * .40) for dx, dz in
                                                                                  ((0, 0), (1, .5), (1, -.5), (2, 1), (2, 0), (2, -1), (3, .5), (3, -.5), (4, 0))]
        for x, a in motif:
            for cote, signe in ((0.0, 1), (math.pi, -1)):
                p_ = surface_crosse(x, cote + a * signe)
                tour([(0, .0046), (.0012, .0034), (.0017, .0010)], "laiton", p_ - V((0, signe * .0004, 0)), (0, signe, 0), n=12)
    if STOCK and "fourreau_crosse" in acc:
        xs = np.linspace(-.235, -.125, 9)
        _anneaux([[tuple(surface_crosse(x, a, .0016)) for a in np.linspace(0, math.tau, 40, endpoint=False)] for x in xs], "cuir", .0007, "fourreau")
        for i in range(8):
            x = -.228 + i * .0128
            tube([tuple(surface_crosse(x, math.pi / 2 - .35, .0026)), tuple(surface_crosse(x + .0128, math.pi / 2 + .35, .0026))], .0010, "cuir_rondelles", n=6)
            tube([tuple(surface_crosse(x, math.pi / 2 + .35, .0026)), tuple(surface_crosse(x + .0128, math.pi / 2 - .35, .0026))], .0010, "cuir_rondelles", n=6)
    if STOCK and "ligature" in acc:
        for i in range(14):
            bague(-.082 + i * .0021, r_=.0010, mat="laiton" if t["sens"] < .6 else "acier_noirci")
    if STOCK and "encoches" in acc:
        n_ = 3 + int(t["sens"] * 9)
        for i in range(n_):
            x = -.200 + i * .006 + (i // 5) * .006
            tube([tuple(surface_crosse(x, a, .0001)) for a in (.62, .80, .98)], .0007, "noir", n=6)
    if "lunette" in acc:
        lunette(.092 if nom == "fusil_verrou" else .072)
    if "dragonne" in acc:
        x, z = variantes.DRAGONNES[nom]
        tube([(x, 0, z + .004), (x + .008, .012, z - .030), (x - .004, .008, z - .072), (x - .018, -.008, z - .072), (x - .016, -.012, z - .030), (x, 0, z + .004)],
             .0020, "cuir", n=8, plat=1.6)
    if "ligature_manche" in acc:
        manche_entoure(*{"hachette": (-.062, -.006), "matraque": (-.062, .036), "coupe_canne": (-.060, .050), "couteau_chasse": (-.040, .030)}[nom])


def lunette(z):
    tour([(0, .015), (.045, .015), (.070, .0095), (.270, .0095), (.295, .0125), (.345, .0125)], "acier_bronze", (.000, 0, z))
    tour([(0, .012), (.0004, .012)], "noir", (.345, 0, z))
    tour([(0, .0145), (.0004, .0145)], "noir", (-.0004, 0, z))
    for x in (.085, .215):
        boite(x, 0, z - .018, .016, .012, .028, "acier_bronze", .0015)
        tour([(0, .0118), (.016, .0118)], "acier_bronze", (x - .008, 0, z), biseau=.001)
    tour([(0, .007), (.012, .007)], "acier_bronze", (.150, 0, z + .006), (0, 0, 1), n=16, biseau=.001)


def echanger(t):
    """Plaquettes, manche et garnitures d'une variante."""
    swaps = {}
    plaquettes = variantes.PLAQUETTES[t.get("plaquettes", "bois")][0]
    if plaquettes:
        swaps.update({"noyer": plaquettes, "noyer_quadrille": plaquettes, "os": plaquettes})
    manche = t.get("manche", "origine")
    if manche != "origine":
        cible = {"os": "os", "corne": "corne", "bois": "noyer"}[manche]
        swaps.update({k: cible for k in ("cuir_rondelles", "os", "corne", "hickory")})
    garnitures = {"nickel": "nickel", "acier": "acier_parker"}.get(t.get("garnitures"))
    if garnitures:
        swaps["laiton"] = garnitures
    for o, _ in PIECES:
        n_ = o.data.materials[0].name
        if n_ in swaps:
            o.data.materials[0] = MATS[swaps[n_]]


# ------------------------------------------------------------------ squelettes et animations
def R(axe, *cles):
    """Rotation autour d'un axe du monde : (image, degrés)."""
    return ("rotation_euler", "xyz".index(axe), [(f, math.radians(v)) for f, v in cles])


def T(axe, *cles):
    """Glissement : (image, mètres)."""
    return ("location", "xyz".index(axe), list(cles))


def coup(angle, t=2, fin=7):
    return [(0, 0), (t, angle), (fin, 0)]


# "os" : nom -> (pivot, parent) ; "gauche" : (point, parent) de la main d'appui
RIGS = {
    "revolver": {
        "os": {"chien": ((-.004, 0, .048), "racine"), "detente": ((.027, 0, .012), "racine"), "bascule": ((.045, 0, .014), "racine"), "barillet": ((.044, 0, .0358), "bascule")},
        "clips": {
            "tir": {"chien": [R("y", *coup(-30, 3, 5))], "detente": [R("y", *coup(16, 3, 9))], "barillet": [R("x", (0, 0), (3, 60), (9, 60))]},
            "recharger": {"bascule": [R("x", (0, 0), (8, -80), (44, -80), (54, 0))], "barillet": [R("x", (0, 0), (12, 0), (40, 360), (54, 360))]}}},
    "pistolet": {
        "os": {"culasse": ((0, 0, .054), "racine"), "chien": ((-.048, 0, .045), "racine"), "detente": ((.027, 0, .022), "racine"), "chargeur": ((-.020, 0, -.020), "racine")},
        "clips": {
            "tir": {"culasse": [T("x", (0, 0), (2, -.038), (6, 0))], "chien": [R("y", *coup(-35, 2, 8))], "detente": [T("x", *coup(-.004))]},
            "recharger": {"chargeur": [T("x", (0, 0), (8, -.030), (26, -.030), (36, 0), (48, 0)), T("z", (0, 0), (8, -.125), (26, -.125), (36, 0), (48, 0))],
                          "culasse": [T("x", (0, 0), (38, 0), (43, -.038), (48, 0))]}}},
    "derringer": {
        "os": {"canons": ((.006, 0, .056), "racine"), "chien": ((-.012, 0, .044), "racine"), "detente": ((.006, 0, .010), "racine")},
        "clips": {"tir": {"chien": [R("y", *coup(-30, 3, 5))], "detente": [R("y", *coup(16, 3, 9))]}, "recharger": {"canons": [R("y", (0, 0), (10, -70), (32, -70), (42, 0))]}}},
    "carabine_levier": {
        "os": {"levier": ((.112, 0, -.015), "racine"), "detente": ((.048, 0, -.014), "racine"), "chien": ((.030, 0, .040), "racine"), "culasse": ((.105, 0, .050), "racine")},
        "gauche": ((.310, 0, .004), "racine"),
        "clips": {
            "tir": {"chien": [R("y", *coup(-28, 2, 4))], "detente": [R("y", *coup(15))]},
            "rearmer": {"levier": [R("y", (0, 0), (8, -55), (11, -55), (20, 0))], "culasse": [T("x", (0, 0), (8, -.055), (11, -.055), (20, 0))], "chien": [R("y", (0, 0), (8, -28), (22, -28), (25, 0))]}}},
    "fusil_verrou": {
        "os": {"culasse": ((.085, 0, .042), "racine"), "detente": ((.062, 0, -.022), "racine")},
        "gauche": ((.360, 0, 0), "racine"),
        "clips": {
            "tir": {"detente": [R("y", *coup(15))]},
            "rearmer": {"culasse": [R("x", (0, 0), (6, -60), (28, -60), (34, 0)), T("x", (0, 0), (6, 0), (14, -.085), (18, -.085), (28, 0), (34, 0))]}}},
    "fusil_deux_coups": {
        "os": {"canons": ((.150, 0, -.004), "racine"), "levier": ((.042, 0, .048), "racine"), "detente_1": ((.038, -.004, -.016), "racine"), "detente_2": ((.070, .004, -.016), "racine")},
        "gauche": ((.270, 0, -.008), "canons"),
        "clips": {
            "tir": {"detente_1": [R("y", *coup(15))]}, "tir_second": {"detente_2": [R("y", *coup(15))]},
            "recharger": {"levier": [R("z", (0, 0), (5, 25), (12, 25), (16, 0), (50, 0))], "canons": [R("y", (0, 0), (5, 0), (14, 35), (38, 35), (50, 0))]}}},
    "fusil_pompe": {
        "os": {"pompe": ((.370, 0, .009), "racine"), "culasse": ((.100, 0, .056), "racine"), "chien": ((.034, 0, .048), "racine"), "detente": ((.072, 0, -.018), "racine")},
        "gauche": ((.375, 0, .009), "pompe"),
        "clips": {
            "tir": {"chien": [R("y", *coup(-28, 2, 4))], "detente": [R("y", *coup(15))]},
            "rearmer": {"pompe": [T("x", (0, 0), (7, -.085), (10, -.085), (18, 0))], "culasse": [T("x", (0, 0), (7, -.045), (10, -.045), (18, 0))], "chien": [R("y", (0, 0), (7, -28), (20, -28), (23, 0))]}}},
    "mitraillette": {
        "os": {"armement": ((.085, 0, .090), "racine"), "detente": ((.040, 0, .008), "racine"), "chargeur": ((.142, 0, -.046), "racine")},
        "gauche": ((.324, 0, -.030), "racine"),
        "clips": {
            "tir": {"armement": [T("x", (0, 0), (1, -.050), (3, 0))], "detente": [R("y", (0, 12), (3, 12))]},
            "recharger": {"chargeur": [T("y", (0, 0), (10, .160), (30, .160), (40, 0), (52, 0))], "armement": [T("x", (0, 0), (42, 0), (47, -.060), (52, 0))]}}},
    "canif": {"os": {"lame": ((.043, 0, -.0005), "racine")}, "clips": {"fermer": {"lame": [R("y", (0, 0), (14, 180))]}, "ouvrir": {"lame": [R("y", (0, 180), (14, 0))]}}},
    "rasoir": {"os": {"lame": ((0, 0, 0), "racine")}, "clips": {"fermer": {"lame": [R("y", (0, 0), (14, 143))]}, "ouvrir": {"lame": [R("y", (0, 143), (14, 0))]}}},
    "coupe_canne": {"os": {}, "clips": {}},
}


D55 = (math.cos(math.radians(55)), math.sin(math.radians(55)))
RIGS["fusil_enfield"] = RIGS["fusil_lunette"] = RIGS["fusil_verrou"]
RIGS["fusil_tranchee"] = {**RIGS["fusil_pompe"], "os": {**RIGS["fusil_pompe"]["os"], "baionnette": ((.738, 0, .006), "racine")}}
RIGS.update({
    "fusil_mitrailleur": {
        "os": {"detente": ((.040, 0, .008), "racine"), "chargeur": ((.170, 0, -.030), "racine"), "armement": ((.205, .030, .070), "racine"), "bipied": ((.700, 0, .058), "racine")},
        "gauche": ((.420, 0, .030), "racine"),
        "clips": {
            "tir": {"detente": [R("y", *coup(14, 1, 3))]},
            "recharger": {"chargeur": [T("z", (0, 0), (8, -.170), (28, -.170), (38, 0), (52, 0))], "armement": [T("x", (0, 0), (40, 0), (46, -.090), (52, 0))]},
            "deployer": {"bipied": [R("y", (0, 0), (14, -82))]}}},
    "mitrailleuse": {
        "os": {"lacet": ((0, 0, .430), "racine"), "site": ((0, 0, .500), "lacet"), "armement": ((.030, -.070, .572), "site"), "detente": ((-.226, 0, .506), "site"),
               "bande": ((-.030, .100, .560), "site")},
        "gauche": ((-.200, .040, .560), "site"),
        "clips": {
            "tir": {"armement": [T("x", (0, 0), (2, -.070), (4, 0))], "detente": [R("y", (0, 14), (4, 14))], "bande": [T("y", (0, 0), (4, -.008))]},
            "recharger": {"armement": [T("x", (0, 0), (8, -.070), (14, 0), (22, -.070), (28, 0))]},
            "balayer": {"lacet": [R("z", (0, 0), (20, 22), (60, -22), (80, 0))], "site": [R("y", (0, 0), (20, -8), (60, 6), (80, 0))]}}},
    "mortier": {
        "os": {"tube": ((0, 0, .070), "racine"), "obus": ((.135, 0, .263), "racine")},
        "gauche": ((.420, 0, .670), "tube"),
        "clips": {
            "tir": {"tube": [T("x", (0, 0), (2, -.025 * D55[0]), (10, 0)), T("z", (0, 0), (2, -.025 * D55[1]), (10, 0))]},
            "recharger": {"obus": [T("x", (0, 0), (1, 1.20 * D55[0]), (14, 1.20 * D55[0]), (26, 0)), T("z", (0, 0), (1, 1.20 * D55[1]), (14, 1.20 * D55[1]), (26, 0))]}}},
    "canon_campagne": {
        "os": {"roue_g": ((0, .780, .650), "racine"), "roue_d": ((0, -.780, .650), "racine"), "berceau": ((-.100, 0, .900), "racine"), "canon": ((0, 0, .985), "berceau"),
               "culasse": ((-.530, 0, .973), "canon")},
        "gauche": ((-.585, -.155, .915), "culasse"),
        "clips": {
            "tir": {"canon": [T("x", (0, 0), (3, -.700), (26, 0))]},
            "recharger": {"culasse": [R("x", (0, 0), (8, -115), (32, -115), (40, 0))]},
            "rouler": {"roue_g": [R("y", (0, 0), (15, 180), (30, 360))], "roue_d": [R("y", (0, 0), (15, 180), (30, 360))]},
            "pointer": {"berceau": [R("y", (0, 0), (20, -14), (50, -14), (70, 0))]}}},
    "grenade": {
        "os": {"cuillere": ((-.006, 0, .079), "racine"), "goupille": ((-.002, 0, .072), "racine")},
        "clips": {"degoupiller": {"goupille": [T("y", (0, 0), (10, .055))]}, "lacher": {"cuillere": [R("y", (0, 0), (8, -70)), T("x", (0, 0), (8, .040))]}}},
})


def squelette(nom, bout, suffixe=""):
    """Os tous parallèles à +y : au repos, leurs axes sont ceux du monde."""
    rig = RIGS.get(nom, {"os": {}, "clips": {}})
    os_ = {"racine": ((0, 0, 0), None), **rig["os"], "main_droite": ((0, 0, 0), "racine"), "bouche": (bout, rig.get("porte_bouche") or ("canons" if "canons" in rig["os"] else "racine"))}
    if "gauche" in rig:
        os_["main_gauche"] = rig["gauche"]
    os_ = {n: (variantes.deformer(TRAITS, p), parent) for n, (p, parent) in os_.items()}
    arm = bpy.data.armatures.new("SK_arme_" + nom + suffixe)
    ob = bpy.data.objects.new("SK_arme_" + nom + suffixe + "_squelette", arm)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for n, (p, _) in os_.items():
        b = arm.edit_bones.new(n)
        b.head, b.tail, b.roll = V(p), V(p) + V((0, .02, 0)), 0
    for n, (_, parent) in os_.items():
        if parent:
            arm.edit_bones[n].parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in ob.pose.bones:
        pb.rotation_mode = "XYZ"
    return ob, rig


def repos(sq):
    for pb in sq.pose.bones:
        pb.location, pb.rotation_euler = (0, 0, 0), (0, 0, 0)


def animer(sq, rig):
    """Une piste NLA par animation : l'export glTF en fait une animation chacune."""
    durees = {}
    if not rig["clips"]:
        return durees
    ad = sq.animation_data_create()
    for clip, pistes in rig["clips"].items():
        fin = max(f for lst in pistes.values() for _, _, cles in lst for f, _ in cles)
        for n, lst in pistes.items():
            pb = sq.pose.bones[n]
            for chemin, i, cles in lst:
                for f, v in cles:
                    getattr(pb, chemin)[i] = v
                    pb.keyframe_insert(chemin, index=i, frame=f)
        action = ad.action
        action.name = sq.name[:-len("_squelette")] + "_" + clip
        piste = ad.nla_tracks.new()
        piste.name = clip
        piste.strips.new(clip, 0, action)
        piste.mute = True
        ad.action = None
        repos(sq)
        durees[clip] = round(fin / 30, 2)
    for piste in ad.nla_tracks:
        piste.mute = False
    return durees


def poser(sq, rig, clip):
    """Met l'arme à la position la plus ouverte d'une animation (planche de contrôle)."""
    for n, lst in rig["clips"].get(clip, {}).items():
        for chemin, i, cles in lst:
            getattr(sq.pose.bones[n], chemin)[i] = max((v for _, v in cles), key=abs)


# ------------------------------------------------------------------ assemblage
def uv_boite(me):
    uv = me.uv_layers.new(name="UVMap")
    for f in me.polygons:
        t = me.materials[f.material_index]["tuile"]
        nx, ny, nz = (abs(c) for c in f.normal)
        for li in f.loop_indices:
            p = me.vertices[me.loops[li].vertex_index].co
            u, v = (p.x, p.z) if ny >= nx and ny >= nz else ((p.x, p.y) if nz >= nx else (p.y, p.z))
            uv.data[li].uv = (u / t, v / t)


def assembler(nom, sq):
    # `nom` porte la graine pour une variante
    """Applique les modificateurs, réunit les pièces en un maillage lié au squelette."""
    dg = bpy.context.evaluated_depsgraph_get()
    meshes = [(o, n, bpy.data.meshes.new_from_object(o.evaluated_get(dg))) for o, n in PIECES]
    bm = bmesh.new()
    mats, groupes = [], {}
    for o, n, me in meshes:
        if me.materials[0] not in mats:
            mats.append(me.materials[0])
        debut, debut_v = len(bm.faces), len(bm.verts)
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        for f in bm.faces[debut:]:
            f.material_index = mats.index(me.materials[0])
        groupes.setdefault(n, []).extend(range(debut_v, len(bm.verts)))
        bpy.data.meshes.remove(me)
    for o, _, _ in meshes:
        ancien = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(ancien)
    PIECES.clear()
    for v in bm.verts:
        v.co = variantes.deformer(TRAITS, v.co)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    me = bpy.data.meshes.new("SK_arme_" + nom)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(40))
    uv_boite(me)
    ob = bpy.data.objects.new("SK_arme_" + nom, me)
    bpy.context.collection.objects.link(ob)
    inconnus = set(groupes) - set(sq.data.bones.keys())
    assert not inconnus, f"{nom} : os absents {inconnus}"
    for n, ids in groupes.items():
        ob.vertex_groups.new(name=n).add(ids, 1.0, "REPLACE")
    ob.parent = sq
    ob.modifiers.new("squelette", "ARMATURE").object = sq
    return ob


# ------------------------------------------------------------------ référentiel
def arrondi(v):
    return [round(float(c), 4) + 0.0 for c in v]


def unreal(v):
    """Mètres Blender -> centimètres Unreal attendus après import glTF (x avant, y à droite, z en haut)."""
    return [round(float(v[0]) * 100, 2) + 0.0, round(-float(v[1]) * 100, 2) + 0.0, round(float(v[2]) * 100, 2) + 0.0]


def point(v):
    return {"m": arrondi(v), "unreal_cm": unreal(v)}


def emprise(ob, nom_groupe=None):
    if nom_groupe is None:
        pts = [v.co for v in ob.data.vertices]
    else:
        g = ob.vertex_groups.get(nom_groupe)
        pts = [v.co for v in ob.data.vertices if g and any(e.group == g.index for e in v.groups)]
    if not pts:
        return None
    mini = V([min(p[i] for p in pts) for i in range(3)])
    maxi = V([max(p[i] for p in pts) for i in range(3)])
    return mini, maxi, pts


def fiche_arme(nom, ob, sq, rig, durees):
    f = fiches.FICHES[nom]
    cat = fiches.CATEGORIES[f["cat"]]
    mini, maxi, pts = emprise(ob)
    moments = fiches.MOMENTS.get(nom, {})
    assert set(moments) == set(rig["clips"]), f"{nom} : moments {sorted(moments)} et animations {sorted(rig['clips'])} ne concordent pas"

    courses = {}
    animations = {}
    for clip, pistes in rig["clips"].items():
        boucle, evenements, mains = moments[clip]
        fin = max(i for lst in pistes.values() for _, _, cles in lst for i, _ in cles)
        liste = []
        for os_, lst in pistes.items():
            for chemin, axe, cles in lst:
                rot = chemin == "rotation_euler"
                vals = [math.degrees(v) if rot else v for _, v in cles]
                genre, unite = ("rotation", "degres") if rot else ("translation", "m")
                liste.append({"os": os_, "type": genre, "axe": "xyz"[axe], "unite": unite, "cles": [[i, round(v, 4) + 0.0] for (i, _), v in zip(cles, vals)]})
                c = courses.setdefault(os_, {}).setdefault((genre, "xyz"[axe], unite), [0.0, 0.0, set()])
                c[0], c[1] = min(c[0], *vals), max(c[1], *vals)
                c[2].add(clip)
        animations[clip] = {"duree_s": durees[clip], "images": fin, "boucle": boucle, "pistes": liste,
                            "evenements": [{"image": i, "temps_s": round(i / 30, 3), "nom": n, "son": son} for i, n, son in evenements],
                            "mains_du_personnage": [{"main": m, "suit_os": o, "de_image": a, "a_image": b} for m, o, a, b in mains]}

    os_ = []
    for b in sq.data.bones:
        d = {"nom": b.name, "parent": b.parent.name if b.parent else None, "role": dict(zip(("fr", "en"), fiches.ROLES[b.name])), "pivot": point(b.head_local),
             "mobile": b.name in courses}
        e = emprise(ob, b.name)
        if e and b.name != "racine":
            d["piece"] = {"centre": point((e[0] + e[1]) / 2), "taille_m": arrondi(e[1] - e[0])}
        if b.name in courses:
            d["mouvements"] = [{"type": g, "axe": a, "unite": u, "min": round(v[0], 4) + 0.0, "max": round(v[1], 4) + 0.0, "dans": sorted(v[2])}
                               for (g, a, u), v in courses[b.name].items()]
        os_.append(d)

    degats, portee, cadence, capacite, munition, bruit_m, prix = f["jeu"]
    tenue = {"mains": cat["mains"], "posture": cat["posture"], "poignee": cat["poignee"], "axe_poignee_m": cat["axe_poignee"], "rangement": cat["rangement"],
             "main_droite": point(sq.data.bones["main_droite"].head_local),
             "main_gauche": point(sq.data.bones["main_gauche"].head_local) if "main_gauche" in sq.data.bones else None,
             "animations_personnage_a_creer": cat["animations_personnage"]}
    for n in ("detente", "detente_1", "detente_2"):
        e = emprise(ob, n) if n in sq.data.bones else None
        if e:
            # la face avant de la détente, là où se pose la pulpe de l'index
            tenue.setdefault("index_sur_detente", point(((e[0].x + e[1].x) / 2, 0, (e[0].z + e[1].z) / 2)))
    if f["cat"] == "arme_d_epaule":
        arriere = [p for p in pts if p.x < mini.x + .012]
        tenue["appui_epaule"] = point(sum(arriere, V()) / len(arriere))
    bouche = sq.data.bones["bouche"].head_local
    visee = None
    if "visee" in f:
        hausse, guidon = (V(variantes.deformer(TRAITS, v)) for v in f["visee"])
        visee = {"hausse": point(hausse), "guidon": point(guidon), "direction": arrondi((guidon - hausse).normalized()),
                 "usage": "placer l'œil ou la caméra en arrière de la hausse, sur la droite hausse-guidon ; valeurs à ajuster en jeu"}
    fiche = {
        "id": nom,
        "nom": {"fr": ARMES[nom][0], "en": f["en"][0]},
        "description": {"fr": f["fr"], "en": f["en"][1]},
        "categorie": f["cat"], "usage": f["usage"], "poids_kg": f["poids"],
        "jeu": {"degats_0_100": degats, "portee_utile_m": portee, "cadence_coups_min": cadence, "capacite": capacite, "munition": munition,
                "bruit_entendu_m": bruit_m, "prix_dollars_1926": prix, "emplacement_roue": cat["emplacement_roue"], "a_feu": f["cat"] in ("arme_de_poing", "arme_d_epaule") or "visee" in f or nom == "mortier"},
        "fichiers": {"glb": f"out/armes/SK_arme_{nom}.glb", "vignette": f"out/armes/vignettes/{nom}.png", "maillage": f"SK_arme_{nom}"},
        "maillage": {"dimensions_m": arrondi(maxi - mini), "boite_min": point(mini), "boite_max": point(maxi), "triangles": len(ob.data.polygons),
                     "matieres": [m.name for m in ob.data.materials]},
        "tenue": tenue,
        "tir_et_effets": {"bouche": point(bouche), "direction": [1, 0, 0] if nom != "mortier" else arrondi((math.cos(math.radians(55)), 0, math.sin(math.radians(55)))),
                          "visee": visee},
        "os": os_,
        "animations": animations,
    }
    cites = {e["son"] for a in animations.values() for e in a["evenements"] if e["son"]}
    fiche["sons"] = armes_sons.sons_arme(nom, f["cat"], TRAITS, cites)
    if "tranchant" in f:
        fiche["coup"] = {"de": point(variantes.deformer(TRAITS, f["tranchant"][0])), "a": point(variantes.deformer(TRAITS, f["tranchant"][1])), "usage": "tracer ce segment d'une image à l'autre pour détecter la touche"}
    if "servants" in f:
        fiche["jeu"]["servants"] = f["servants"]
    if "meche_s" in f:
        fiche["jeu"]["delai_explosion_s"] = f["meche_s"]
    return fiche


def referentiel(armes):
    return {
        "version": 1,
        "epoque": "États-Unis, années 1920",
        "genere_par": "blender/armes.py (ne pas corriger à la main : textes et réglages dans blender/armes_fiches.py)",
        "regles": {"enfants_jamais_cibles": True, "marques_reelles": False, "modeles": "extérieur seul, sans mécanisme interne",
                   "valeurs_de_jeu": "propositions à équilibrer en jeu, pas des données balistiques"},
        "reperes": {
            "blender": "mètres ; x vers la bouche ou la pointe, y à gauche, z en haut ; origine dans la main droite (au sol pour les armes de position)",
            "unreal": "centimètres ; x avant, y à droite, z en haut : les champs unreal_cm valent (100x, -100y, 100z). Conversion attendue de l'import glTF, "
                      "à vérifier au premier import",
            "rotations": "en degrés autour des axes Blender, règle de la main droite ; au repos, tous les os ont les axes du monde. Dans Unreal, le signe de "
                         "certaines rotations s'inverse avec l'axe y : utiliser de préférence les animations du GLB",
            "images_par_seconde": 30,
            "animations": "celles de l'arme seule ; les courbes sont adoucies et échantillonnées à chaque image dans le GLB, les clés données ici sont les poses utiles",
            "squelette": "un squelette par arme ; chaque sommet suit un seul os, sans déformation",
            "import": "Interchange glTF : maillage squelettique, squelette et animations ; attacher l'arme à une prise (socket) de la main droite, puis viser "
                      "main_gauche par cinématique inverse pour la seconde main"},
        "categories": {k: {"fr": v["fr"], "en": v["en"]} for k, v in fiches.CATEGORIES.items()},
        "armes": armes,
    }


def vignette(ob, dossier):
    """Une image transparente de l'arme, vue de trois quarts, pour la roue d'équipement et l'armurerie."""
    os.makedirs(dossier, exist_ok=True)
    sc = bpy.context.scene
    cam = bpy.data.cameras.new("cam_v")
    cam.type = "ORTHO"
    c = bpy.data.objects.new("cam_v", cam)
    sc.collection.objects.link(c)
    sc.camera = c
    temp = [c]
    for nom, rot, force in (("cle", (50, -25, 0), 3.0), ("appoint", (75, 40, 0), 1.4), ("contour", (-60, 0, 0), 2.0)):
        l = bpy.data.lights.new(nom, "SUN")
        l.energy, l.angle = force, math.radians(25)
        o = bpy.data.objects.new(nom, l)
        o.rotation_euler = [math.radians(a) for a in rot]
        sc.collection.objects.link(o)
        temp.append(o)
    w = sc.world or bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (.75, .77, .82, 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = .75
    sc.render.engine = "CYCLES"
    cuisson.gpu()
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = "RGBA"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 768, 384
    rot = Matrix.Rotation(math.radians(14), 4, "X") @ Matrix.Rotation(math.radians(-30), 4, "Z")
    ob.parent.matrix_world = rot
    bpy.context.view_layer.update()
    coins = [rot @ V(k) for k in ob.bound_box]
    mini = V([min(p[i] for p in coins) for i in range(3)])
    maxi = V([max(p[i] for p in coins) for i in range(3)])
    cam.ortho_scale = max(maxi.x - mini.x, (maxi.z - mini.z) * 2) * 1.08
    c.location = ((mini.x + maxi.x) / 2, mini.y - 5, (mini.z + maxi.z) / 2)
    c.rotation_euler = (math.pi / 2, 0, 0)
    sc.render.filepath = os.path.abspath(os.path.join(dossier, ob.name[len("SK_arme_"):] + ".png"))
    bpy.ops.render.render(write_still=True)
    ob.parent.matrix_world = Matrix()
    for o in temp:
        bpy.data.objects.remove(o)
    sc.render.film_transparent = False
    sc.render.image_settings.color_mode = "RGB"


def planche(objets, chemin, lacet, pente, grandes=False):
    """Toutes les armes sur fond neutre, vues de côté (lacet 0) ou de trois quarts."""
    sc = bpy.context.scene
    lourdes = [o for o in objets if o.name in ("SK_arme_mitrailleuse", "SK_arme_mortier", "SK_arme_canon_campagne")]
    longues = [o for o in objets if o.dimensions.x > .6 and o not in lourdes]
    courtes = [o for o in objets if o.dimensions.x <= .6 and o not in lourdes]
    places = []
    zc = 0.0
    grilles = [([lourdes], 3.3, 2.1)] if grandes else [([longues[i:i + 2] for i in range(0, len(longues), 2)], 1.45, .32), ([courtes[i:i + 4] for i in range(0, len(courtes), 4)], .70, .27)]
    for lignes, pas_x, pas_z in grilles:
        for ligne in lignes:
            for k, o in enumerate(ligne):
                places.append((o, (k + .5) * pas_x - len(ligne) * pas_x / 2, zc - pas_z / 2))
            zc -= pas_z
    for o, x, z in places:
        rot = Matrix.Rotation(math.radians(pente), 4, "X") @ Matrix.Rotation(math.radians(lacet), 4, "Z")
        coins = [rot @ V(c) for c in o.bound_box]
        centre = sum(coins, V()) / 8
        o.parent.matrix_world = Matrix.Translation(V((x, 0, z)) - centre) @ rot
    cam = bpy.data.cameras.new("cam")
    cam.type = "ORTHO"
    largeur, hauteur = (10.4 if grandes else 3.0), -zc + .04
    visibles = [o for o, _, _ in places]
    for o in objets:
        o.hide_render = o not in visibles
    cam.ortho_scale = max(largeur, hauteur)
    c = bpy.data.objects.new("cam", cam)
    c.location = (0, -9, zc / 2)
    c.rotation_euler = (math.pi / 2, 0, 0)
    sc.collection.objects.link(c)
    sc.camera = c
    fond = bpy.data.meshes.new("fond")
    fond.from_pydata([(-6, 2.4, 2), (6, 2.4, 2), (6, 2.4, zc - 2), (-6, 2.4, zc - 2)], [], [(0, 1, 2, 3)])
    mf = bpy.data.materials.new("fond")
    mf.use_nodes = True
    mf.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.42, .40, .37, 1)
    mf.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .9
    fond.materials.append(mf)
    f = bpy.data.objects.new("fond", fond)
    sc.collection.objects.link(f)
    temp = [c, f]
    for nom, rot, force in (("cle", (50, -25, 0), 2.6), ("appoint", (75, 40, 0), 1.0)):
        l = bpy.data.lights.new(nom, "SUN")
        l.energy, l.angle = force, math.radians(25)
        o = bpy.data.objects.new(nom, l)
        o.rotation_euler = [math.radians(a) for a in rot]
        sc.collection.objects.link(o)
        temp.append(o)
    w = sc.world or bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (.75, .77, .82, 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = .75
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for genre in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = genre
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == genre for d in prefs.devices):
            for d in prefs.devices:
                d.use = True
            sc.cycles.device = "GPU"
            break
    sc.cycles.samples = 48
    sc.render.resolution_x = 2400
    sc.render.resolution_y = int(2400 * hauteur / largeur)
    sc.render.filepath = os.path.abspath(chemin)
    bpy.ops.render.render(write_still=True)
    for o in temp:
        bpy.data.objects.remove(o)
    for o in objets:
        o.parent.matrix_world = Matrix()


def liste_graines(texte):
    out = []
    for morceau in texte.split(","):
        a, _, b = morceau.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/armes")
    ap.add_argument("--seules", default="", help="noms d'armes, séparés par des virgules")
    ap.add_argument("--graines", default="0", help="graines, ex. 0 ou 1-5,12 ; 0 = modèle de base")
    ap.add_argument("--texture", type=int, default=0, help="taille des atlas (0 : 2048 pour les grandes armes, 1024 sinon)")
    ap.add_argument("--planche", action="store_true")
    ap.add_argument("--sans-referentiel", action="store_true", help="pour tools/armes_generer.py, qui les écrit à la fin")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(args.out, exist_ok=True)
    bpy.context.scene.render.fps = 30
    matieres()
    noms = [n for n in args.seules.split(",") if n] or list(ARMES)
    graines = liste_graines(args.graines)
    objets, rigs, base, variees = [], [], {}, {}
    for nom in noms:
        for graine in graines:
            TRAITS.clear()
            TRAITS.update(variantes.traits(nom, fiches.FICHES[nom]["cat"], graine))
            STOCK.clear()
            suffixe = f"_g{graine}" if graine else ""
            cle = nom + suffixe
            bout = ARMES[nom][1]()
            if graine:
                echanger(TRAITS)
                accessoires(nom, TRAITS)
            sq, rig = squelette(nom, bout, suffixe)
            ob = assembler(cle, sq)
            matieres_ = [m.name for m in ob.data.materials]
            for autre in objets:
                autre.hide_render = True
            taille = args.texture or (2048 if max(ob.dimensions) > .6 else 1024)
            cuisson.cuire(ob, cle, taille, TRAITS)
            durees = animer(sq, rig)
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            sq.select_set(True)
            bpy.context.view_layer.objects.active = sq
            chemin = os.path.join(args.out, f"SK_arme_{cle}.glb")
            bpy.ops.export_scene.gltf(filepath=chemin, export_format="GLB", use_selection=True, export_yup=True, export_image_format="JPEG", export_image_quality=92,
                                      export_tangents=True, export_skins=True, export_animations=True, export_animation_mode="NLA_TRACKS", export_anim_single_armature=False)
            for piste in (sq.animation_data.nla_tracks if sq.animation_data else []):
                piste.mute = True
            repos(sq)
            bpy.context.view_layer.update()
            f = fiche_arme(nom, ob, sq, rig, durees)
            f["id"] = cle
            f["fichiers"] = {"glb": f"{args.out}/SK_arme_{cle}.glb".replace("\\", "/"), "vignette": f"{args.out}/vignettes/{cle}.png".replace("\\", "/"),
                             "maillage": f"SK_arme_{cle}", "ko": os.path.getsize(chemin) // 1024}
            f["maillage"].update(matieres=["M_arme_" + cle], matieres_d_origine=matieres_, texture_px=taille)
            if graine:
                traits_ = {k: v for k, v in TRAITS.items() if k not in ("teinte_bois", "sens")}
                f.update(graine=graine, variante_de=nom, traits=traits_, apparence=variantes.decrire(TRAITS))
                f["jeu"] = variantes.ajuster_jeu(f["jeu"], TRAITS)
                if "lunette" in TRAITS.get("accessoires", []):
                    z = .092 if nom == "fusil_verrou" else .072
                    f["tir_et_effets"]["visee"] = {"hausse": point(variantes.deformer(TRAITS, (-.0004, 0, z))), "guidon": point(variantes.deformer(TRAITS, (.345, 0, z))),
                                                   "direction": [1, 0, 0], "lunette": True}
                # le reste est identique au modèle : voir `variante_de` dans le référentiel de base
                compacte = {k: f[k] for k in ("id", "variante_de", "graine", "nom", "description", "apparence", "traits", "categorie", "usage", "poids_kg", "jeu", "fichiers",
                                              "maillage", "tir_et_effets", "sons", "coup") if k in f}
                compacte["pivots"] = {o_["nom"]: o_["pivot"] for o_ in f["os"]}
                compacte["tenue"] = {k: f["tenue"][k] for k in ("main_droite", "main_gauche", "index_sur_detente", "appui_epaule") if k in f["tenue"]}
                os.makedirs(os.path.join(args.out, "fiches"), exist_ok=True)
                with open(os.path.join(args.out, "fiches", cle + ".json"), "w", encoding="utf-8", newline="\n") as fh:
                    json.dump(compacte, fh, ensure_ascii=False, separators=(",", ":"))
                variees[cle] = compacte
            else:
                base[cle] = f
            print("ARME", cle, f["maillage"]["dimensions_m"], f["maillage"]["triangles"], f["fichiers"]["ko"], "ko", flush=True)
            vignette(ob, os.path.join(args.out, "vignettes"))
            if args.planche:
                objets.append(ob)
                rigs.append((sq, rig))
            else:
                # libère la mémoire : des centaines de variantes peuvent suivre
                for o in (ob, sq):
                    data = o.data
                    bpy.data.objects.remove(o)
                    (bpy.data.meshes if isinstance(data, bpy.types.Mesh) else bpy.data.armatures).remove(data)
                for bloc in (bpy.data.materials, bpy.data.images, bpy.data.actions):
                    for d in list(bloc):
                        if d.name.startswith(("M_arme_", "T_arme_", "SK_arme_")):
                            bloc.remove(d)

    def ecrire(chemin, armes):
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        anciennes = {}
        if os.path.exists(chemin):
            with open(chemin, encoding="utf-8") as fh:
                anciennes = json.load(fh).get("armes", {})
        anciennes.update(armes)
        with open(chemin, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(referentiel(anciennes), fh, ensure_ascii=False, indent=1)

    if base and not args.sans_referentiel and os.path.normpath(args.out) == os.path.normpath("out/armes"):
        ecrire(os.path.join(os.path.dirname(ICI), "data", "armes", "referentiel.json"), base)
    if variees and not args.sans_referentiel:
        sys.path.insert(0, os.path.join(os.path.dirname(ICI), "tools"))
        import armes_generer
        armes_generer.referentiels()
    if args.planche:
        for o in objets:
            o.hide_render = False
        planche(objets, os.path.join(args.out, "planche_cote.png"), 0, 0)
        planche(objets, os.path.join(args.out, "planche_trois_quarts.png"), -38, 14)
        for sq, rig in rigs:
            for clip in ("recharger", "rearmer", "fermer", "degoupiller"):
                if clip in rig["clips"]:
                    poser(sq, rig, clip)
                    break
        bpy.context.view_layer.update()
        planche(objets, os.path.join(args.out, "planche_ouvertes.png"), -38, 14)
        planche(objets, os.path.join(args.out, "planche_lourdes_ouvertes.png"), -38, 16, True)
        for sq, _ in rigs:
            repos(sq)
        bpy.context.view_layer.update()
        planche(objets, os.path.join(args.out, "planche_lourdes.png"), -38, 16, True)


if __name__ == "__main__":
    main()
