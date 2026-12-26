"""« Long Live Royal », scène 3.3, « Le cercueil » : le tombeau de Jack Royal, ce qui le ferme, le cercueil et les objets de la nuit.

Les mesures et le repère viennent de royal_plan.py : façade vers -y, origine au sol au milieu de la façade. Sauf pivot annoncé,
chaque modèle est construit à sa place de départ dans ce repère. Tout est vieux et terne : on le verra à la lampe à pétrole.
Les textures sont peintes ici (bruits de lib) et gardées dans out/dur/_tex/royal_* ; elles ne sont refaites que si leur recette change.
"""
import hashlib
import inspect
import math
import random
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import lib
import royal_plan as plan

V = Vector
CHAUD, FROID = (1.0, .60, .28), (.55, .66, 1.0)
POLICE = "C:/Windows/Fonts/timesbd.ttf"               # capitales à empattements ; sans elle, la police de Blender
TUILE = {}                                             # matière -> (largeur, hauteur) de la zone que couvre sa texture (m)
mel, lisse, fbm = lib.mel, lib.lisse, lib.fbm


# ------------------------------------------------------------------ peindre
def T(c, n):
    return np.tile(np.asarray(c, np.float64), (n, 1))


def P2(x, y):
    return np.stack([np.ravel(x), np.ravel(y), np.zeros(np.size(x))], 1)


def flou(A, s):
    """Flou gaussien (écart-type s en texels) d'une image (h, w)."""
    if s <= 0:
        return A
    r = max(1, int(3 * s))
    k = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2)
    k /= k.sum()
    B = sum(np.roll(A, i - r, 0) * k[i] for i in range(2 * r + 1))
    return sum(np.roll(B, i - r, 1) * k[i] for i in range(2 * r + 1))


def peindre(nom, large, haut, px, f, deps=(), cle="", rgba=False, force=1.0, **mat):
    """Matière peinte : f(P (n, 3) en mètres, x dans [0, large], y dans [0, haut]) -> C, ou (C, rugosité), ou (C, rugosité, relief en mm).

    Une unité d'UV = la zone entière (large x haut). Les fichiers sont gardés tant que la recette (source de f et de deps, cle) ne change pas."""
    nom = f"royal_{nom}"
    m = bpy.data.materials.get(nom)
    if m:
        return m
    W, H = int(px), max(4, int(round(px * haut / large)))
    fc = lib.COMMUN / f"{nom}.{'png' if rgba else 'jpg'}"
    fr, fn, fk = lib.COMMUN / f"{nom}_r.jpg", lib.COMMUN / f"{nom}_n.png", lib.COMMUN / f"{nom}.cle"
    sig = hashlib.md5((repr((large, haut, px, cle, rgba, force)) + inspect.getsource(f) + "".join(inspect.getsource(d) for d in deps)).encode()).hexdigest()
    if not (fc.exists() and fk.exists() and fk.read_text() == sig):
        u, v = np.meshgrid((np.arange(W) + .5) / W * large, (np.arange(H) + .5) / H * haut)
        r = f(P2(u, v))
        C, R, rel = (tuple(r) + (None, None))[:3] if isinstance(r, tuple) else (r, None, None)
        lib.ecrire(fc, np.asarray(C).reshape(H, W, -1), 93)
        for p in (fr, fn):
            if p.exists():
                p.unlink()
        if R is not None:
            lib.ecrire(fr, np.repeat(np.clip(np.asarray(R, np.float64), .04, 1).reshape(H, W, 1), 3, 2))
        if rel is not None:
            gy, gx = np.gradient(np.asarray(rel, np.float64).reshape(H, W))
            pas = large / W * 1000                                   # mm par texel
            N = np.dstack([-gx / pas * force, gy / pas * force, np.ones_like(gx)])    # vert vers le bas, comme lib/peinture.py (Unreal)
            N /= np.linalg.norm(N, axis=2)[..., None]
            lib.ecrire(fn, N * .5 + .5)
        fk.write_text(sig)
    m = lib.matiere(nom, fc, normale=fn if fn.exists() else None, rugosite=fr if fr.exists() else None, **mat)
    TUILE[m.name] = (large, haut)
    return m


def appareil(h, z, long=.203, haut=.057, joint=.010, graine=0):
    """Briques à la course : (écart au joint en m, négatif dans le joint ; tirage par brique)."""
    pz, pl = haut + joint, long + joint
    rang = np.floor(z / pz)
    t = h / pl + .5 * (rang % 2) + .11 * np.sin(rang * 12.9898)
    col = np.floor(t)
    fh, fz = (t - col) * pl, (z / pz - rang) * pz
    dj = np.minimum(np.minimum(fh, pl - fh), np.minimum(fz, pz - fz)) - joint / 2
    ident = lib._hash(col.astype(np.int64), rang.astype(np.int64), np.zeros(len(col), np.int64), graine)
    return dj, ident


def fissures(P, f, graine, rare=.5):
    """Quelques fissures fines qui serpentent et se perdent (0..1) : f par mètre, rare vers 0,6 = presque aucune."""
    a = fbm(P, f, graine, 4)
    return lisse(np.abs(a - .5), .0032, .0008) * lisse(fbm(P, f * .6, graine + 1), rare, rare + .12)


def marbre(P, graine=3, veine=1.0):
    """Marbre blanc : nuées grises floues, quelques veines fines qui filent en biais et se perdent."""
    n = len(P)
    c, s = math.cos(.62), math.sin(.62)
    R = np.stack([P[:, 0] * c + P[:, 1] * s, -P[:, 0] * s + P[:, 1] * c, P[:, 2]], 1)
    Q = R * (1.0, 2.6, 1) + np.stack([fbm(R, 3.0, graine) - .5, fbm(R, 3.0, graine + 5) - .5, np.zeros(n)], 1) * .5
    C = T((.72, .71, .68), n) * (.84 + .26 * fbm(Q, 3.5, graine + 3, 5))[:, None]
    C = mel(C, (.50, .51, .53), lisse(fbm(Q, 6, graine + 7, 5), .52, .75) * .45 * veine)
    veines = lisse(np.abs(fbm(Q, 7, graine + 1, 5) - .5), .016, .0) * lisse(fbm(R, 4.5, graine + 4), .42, .68)
    C = mel(C, (.30, .31, .34), veines * .65 * veine)
    fines = lisse(np.abs(fbm(Q * (1, 1.3, 1), 19, graine + 2, 4) - .5), .012, .0) * lisse(fbm(R, 8, graine + 8), .5, .7)
    C = mel(C, (.42, .42, .42), fines * .45 * veine)
    return C * (.97 + .06 * lib.bruit(P, 900, graine + 6))[:, None]


def vieux_marbre(P):
    """Le marbre du tombeau : jauni, gris de pluie, piqué."""
    n = len(P)
    C = marbre(P, 9, 1.3)
    C = mel(C, (.44, .40, .31), .35 + .3 * fbm(P, 5, 61))
    C = mel(C, (.13, .13, .12), lisse(fbm(P * (18, 1.1, 1), 1, 62, 4), .50, .85) * .45)           # coulures
    C = mel(C, (.16, .16, .14), lisse(fbm(P, 9, 63), .50, .85) * .35)                             # gris par plaques, sans bord
    C = mel(C, (.06, .06, .05), lisse(fbm(P, 170, 66, 3), .68, .78) * lisse(fbm(P, 6, 67), .40, .75) * .5)      # piqûres noires
    C = mel(C, (.10, .12, .06), lisse(fbm(P, 12, 64), .60, .85) * .22)
    fis = fissures(P, 3.0, 68, .56)
    C = mel(C, (.05, .05, .045), fis * .7)
    return C, np.full(n, .72), 1.2 * (fbm(P, 60, 65) - .5) - 1.5 * fis


def crepi(base, noir, mousse, graine):
    """Enduit à la chaux sans brique apparente : toit, corniche, socle, marche."""
    def f(P):
        n = len(P)
        C = T(base, n) * (.8 + .35 * fbm(P, 5, graine))[:, None]
        C = mel(C, (.085, .085, .075), lisse(fbm(P, 2.6, graine + 1), .62 - .3 * noir, .95 - .3 * noir) * .8)
        C = mel(C, (.06, .06, .055), lisse(fbm(P, 150, graine + 8, 3), .64, .76) * lisse(fbm(P, 7, graine + 9), .35, .7) * .6)
        fis = np.maximum(fissures(P, 2.2, graine + 2, .50), fissures(P, 7, graine + 10, .56) * .6)
        C = mel(C, (.045, .045, .04), fis * .75)
        C = mel(C, (.40, .42, .33), lisse(fbm(P, 28, graine + 3), .62, .78) * .22)                 # lichens
        mo = lisse(fbm(P, 6, graine + 4) + .10 * fbm(P, 50, graine + 6), .76 - .22 * mousse, .96 - .22 * mousse)
        C = mel(C, (.065, .09, .04), mo * .8)
        C = mel(C, (.13, .16, .06), mo * lisse(fbm(P, 110, graine + 7), .5, .7) * .5)
        return C, np.full(n, .93), 1.4 * (fbm(P, 50, graine + 5) - .5) - 1.8 * fis + 2.0 * mo
    return f


def metal(nom, base, sombre, k_sombre=.5, rouille=0.0, blanc=0.0, fleurs=0.0, rug=(.3, .7), graine=0, tuile=.4, px=512, metal_=1.0):
    """Tôle ou pièce de métal qui a vécu : taches sombres, voile blanc (zinc), piqûres de rouille, fleurs de galvanisation."""
    def f(P):
        n = len(P)
        C = T(base, n) * (.82 + .36 * fbm(P, 35, graine))[:, None]
        t = lisse(fbm(P, 8, graine + 1), .40, .72)
        C = mel(C, sombre, t * k_sombre)
        R = rug[0] + (rug[1] - rug[0]) * np.clip(t * 1.1 + .5 * (fbm(P, 90, graine + 7) - .5), 0, 1)
        if fleurs:
            _b, c = lib.craquelures(P, 70, graine + 2)
            C = C * (1 - fleurs * .5 + fleurs * c)[:, None]
        if blanc:
            b = lisse(fbm(P, 15, graine + 3), .50, .72) * blanc
            C = mel(C, (.56, .58, .58), b)
            R = np.maximum(R, b * .9)
        if rouille:
            r = lisse(fbm(P, 18, graine + 4) + .25 * fbm(P, 95, graine + 5), .72 - .25 * rouille, .80 - .25 * rouille)
            C = mel(C, (.15, .08, .04), r * .85)
            C = mel(C, (.07, .03, .02), r * lisse(fbm(P, 70, graine + 6), .5, .7) * .7)
            R = np.maximum(R, r * .9)
        C = C * (1 - .25 * lisse(lib.bruit(P * (500, 14, 1), 1, graine + 8), .78, .9))[:, None]       # fines rayures
        return C, R
    return peindre(nom, tuile, tuile, px, f, cle=repr((base, sombre, k_sombre, rouille, blanc, fleurs, rug, graine)), rug=.5, metal=metal_)


def fer_blanc():
    return metal("fer_blanc", (.42, .42, .40), (.10, .09, .08), .6, rouille=.55, rug=(.32, .75), graine=3)


def laiton_terni():
    return metal("laiton", (.34, .24, .10), (.075, .055, .03), .8, rouille=0, rug=(.34, .66), graine=7, tuile=.25)


def nickel():
    return metal("nickel", (.80, .78, .73), (.30, .29, .27), .35, rug=(.14, .38), graine=9, tuile=.2)


def acier():
    return metal("acier", (.30, .30, .30), (.07, .06, .05), .6, rouille=.45, rug=(.35, .8), graine=13, tuile=.3)


def vieux_bois(nom="bois", base=(.25, .18, .11), gris=.35, graine=5, poli=False):
    """Bois brut, sali, le fil le long de u. poli : une crosse, un manche que la main a lustré."""
    def f(P):
        n = len(P)
        fil = fbm(P * (4, 70, 1), 1, graine, 5)
        C = T(base, n) * (.55 + .9 * fil)[:, None]
        C = mel(C, np.array(base) * .35, lisse(fbm(P * (2, 22, 1), 1, graine + 1, 3), .52, .70) * .7)
        C = mel(C, (.30, .28, .25), lisse(fbm(P, 7, graine + 2), .45, .75) * gris)
        C = mel(C, (.035, .03, .025), lisse(fbm(P, 5, graine + 3), .55, .82) * .65)
        return C, (.32 if poli else .7) + .25 * fil, -(.4 if poli else 1.5) * lisse(fil, .5, .25)
    return peindre(nom, .5, .5, 512, f, cle=repr((base, gris, graine, poli)), rug=.8, spec=.3)


def brique_mat():
    """La face d'une brique rouge ordinaire, avec ce que la truelle y a laissé."""
    def f(P):
        n = len(P)
        C = mel(T((.23, .10, .072), n), (.30, .145, .098), lisse(fbm(P, 5, 71), .35, .7))
        C = mel(C, (.17, .08, .07), lisse(fbm(P, 7, 72), .60, .80) * .6)
        g = fbm(P, 45, 73)
        C = C * (.72 + .56 * g)[:, None]
        C = mel(C, (.07, .045, .04), lisse(lib.bruit(P, 420, 74), .84, .93) * .7)
        C = mel(C, (.42, .30, .23), lisse(lib.bruit(P, 300, 75), .93, .98) * .4)
        cim = lisse(fbm(P, 30, 76) + .30 * fbm(P, 110, 77), .84, .98)                             # ce que la truelle a laissé : peu, sans bord net
        voile = lisse(fbm(P, 9, 78), .45, .85) * .26 * (.5 + g)                                  # un voile de ciment essuyé
        C = mel(C, (.36, .345, .31), np.clip(cim * .6 + voile, 0, 1))
        return C, np.full(n, .92), 1.6 * (g - .5) + .8 * cim
    return peindre("brique", .6, .6, 768, f, rug=.92, spec=.3)


def ciment_mat():
    def f(P):
        n = len(P)
        g = fbm(P, 70, 81)
        C = T((.50, .49, .45), n) * (.8 + .4 * g)[:, None]
        C = mel(C, (.36, .35, .32), lisse(fbm(P, 9, 82), .5, .75) * .5)
        C = mel(C, (.66, .65, .60), lisse(lib.bruit(P, 380, 83), .82, .92) * .5)                # grains de sable
        return C, np.full(n, .95), 1.8 * (g - .5)
    return peindre("ciment", .4, .4, 512, f, rug=.95, spec=.25)


# ------------------------------------------------------------------ maillages
def uv_fn(ob, fn):
    """UV par coin : fn(position, normale de la face) -> (u, v)."""
    me = ob.data
    uvl = me.uv_layers.active.data
    for p in me.polygons:
        for l in p.loop_indices:
            uvl[l].uv = fn(me.vertices[me.loops[l].vertex_index].co, p.normal)
    return ob


def ech(ob, k, decal=(0, 0)):
    uvl = ob.data.uv_layers.active.data
    a = np.empty(len(uvl) * 2, np.float32)
    uvl.foreach_get("uv", a)
    a = a.reshape(-1, 2) * k + decal
    uvl.foreach_set("uv", a.astype(np.float32).ravel())
    return ob


def au_metre(ob, decal=(0, 0)):
    """UV en mètres -> en tuiles de la matière de l'objet."""
    l, h = TUILE.get(ob.data.materials[0].name, (1.0, 1.0))
    return ech(ob, (1 / l, 1 / h), decal)


def cube(nom, taille, pos, mat, rot=(0, 0, 0), biseau=0.0, segments=2, decal=(0, 0)):
    return au_metre(lib.cube(nom, taille, pos, mat, rot, biseau, segments), decal)


def tube(nom, points, rayons, mat, n=8, bouts=True, ferme=False):
    return au_metre(lib.tube(nom, points, rayons, mat, n, bouts, ferme))


def tour(nom, profil, mat, n=32, pos=(0, 0, 0), rot=(0, 0, 0)):
    """Solide de révolution autour de z, profil = [(rayon, z)], UV en mètres ramenés à la tuile."""
    verts, faces, uvs = [], [], []
    rmax = max(r for r, _z in profil)
    long = [0.0]
    for i in range(1, len(profil)):
        long.append(long[-1] + math.dist(profil[i], profil[i - 1]))
    for i, (r, z) in enumerate(profil):
        for k in range(n + 1):
            a = math.tau * k / n
            verts.append((r * math.cos(a), r * math.sin(a), z))
            uvs.append((k / n * math.tau * rmax, long[i]))
    for i in range(len(profil) - 1):
        for k in range(n):
            a = i * (n + 1) + k
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    ob = lib.objet(nom, verts, faces, mat, uvs)
    ob.location, ob.rotation_euler = pos, rot
    return au_metre(ob)


def grille(nom, f, nu, nv, mat, uv=None, serre=False):
    """Surface f(u, v), u et v dans [0, 1]. serre : les points se resserrent vers les bords. La normale suit du x dv."""
    def t(i, n):
        return .5 - .5 * math.cos(math.pi * i / n) if serre else i / n
    verts, uvs, faces = [], [], []
    for j in range(nv + 1):
        for i in range(nu + 1):
            u, v = t(i, nu), t(j, nv)
            verts.append(tuple(f(u, v)))
            uvs.append(uv(u, v) if uv else (u, v))
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            faces.append((a, a + 1, a + nu + 2, a + nu + 1))
    return lib.objet(nom, verts, faces, mat, uvs)


def contour(x0, x1, y0, y1, r, n=6):
    """Rectangle aux coins arrondis, sens direct vu de dessus. r : un rayon, ou quatre pour (x0,y0), (x1,y0), (x1,y1), (x0,y1)."""
    r = (r,) * 4 if np.isscalar(r) else r
    pts = []
    for (cx, cy, a0), rr in zip(((x0, y0, math.pi), (x1, y0, 1.5 * math.pi), (x1, y1, 0.0), (x0, y1, .5 * math.pi)), r):
        rr = max(rr, 1e-4)
        ox = cx + rr if cx == x0 else cx - rr
        oy = cy + rr if cy == y0 else cy - rr
        for k in range(n + 1):
            a = a0 + .5 * math.pi * k / n
            pts.append((ox + rr * math.cos(a), oy + rr * math.sin(a)))
    return pts


def loft(nom, anneaux, mat, fond=False, dessus=False, lisser=True):
    """Peau tendue d'un anneau fermé au suivant (mêmes nombres de points, sens direct vu de dessus pour une normale vers l'extérieur
    quand on monte). UV en mètres : u le long du plus grand anneau, v d'un anneau à l'autre."""
    m = len(anneaux[0])
    per = [sum(math.dist(a[k], a[k - 1]) for k in range(m)) for a in anneaux]
    ref = anneaux[int(np.argmax(per))]
    arc = [0.0]
    for k in range(1, m + 1):
        arc.append(arc[-1] + math.dist(ref[k % m], ref[k - 1]))
    verts, uvs, faces = [], [], []
    v = 0.0
    for i, a in enumerate(anneaux):
        if i:
            v += float(np.mean([math.dist(a[k], anneaux[i - 1][k]) for k in range(m)]))
        for k in range(m + 1):
            verts.append(tuple(a[k % m]))
            uvs.append((arc[k], v))
    for i in range(len(anneaux) - 1):
        for k in range(m):
            q = i * (m + 1) + k
            faces.append((q, q + 1, q + m + 2, q + m + 1))
    if fond:
        faces.append(tuple(range(m - 1, -1, -1)))
    if dessus:
        faces.append(tuple((len(anneaux) - 1) * (m + 1) + k for k in range(m)))
    return au_metre(lib.objet(nom, verts, faces, mat, uvs, lisser=lisser))


class Sac:
    """Des rectangles à plat, chacun avec ses UV, réunis en un objet."""

    def __init__(self):
        self.v, self.f, self.uv = [], [], []

    def quad(self, pts, uvs):
        n = len(self.v)
        self.v += [tuple(p) for p in pts]
        self.uv += [tuple(q) for q in uvs]
        self.f.append((n, n + 1, n + 2, n + 3))

    def objet(self, nom, mat):
        return lib.objet(nom, self.v, self.f, mat, self.uv, lisser=False)


def bornes(obs):
    bpy.context.view_layer.update()
    P = np.array([o.matrix_world @ v.co for o in obs for v in o.data.vertices], np.float64)
    return P.min(0), P.max(0)


def vue(cam, vise, foc=55, suf="", lampe=None, w=1.0, appoint=1.0):
    """Une vue éclairée comme à la lampe : une source chaude et basse, un appoint froid très faible."""
    cam, vise = V(cam), V(vise)
    d = (cam - vise).length
    lampe = V(lampe) if lampe is not None else vise + V((-.42 * d, -.55 * d, .30 * d))
    dl = (lampe - vise).length
    return (cam, vise, foc, [(lampe, 9.0 * w * dl * dl, CHAUD, .08 * dl), (vise + V((.6 * d, -.4 * d, .7 * d)), .7 * appoint * d * d, FROID, .5 * d),
                             (vise + V((-.1 * d, -.3 * d, 1.5 * d)), 1.6 * appoint * d * d, (.75, .78, .9), 2.5 * d)], suf)


def vues_objet(obs, dirs=((.55, -1, .45, ""), (-.35, -.55, 1.0, "_haut")), dist=3.4):
    a, b = bornes(obs)
    c, r = V((a + b) / 2), float(np.linalg.norm(b - a)) / 2
    out = []
    for dx, dy, dz, suf in dirs:
        d = V((dx, dy, dz)).normalized() * r * dist
        out.append((c + d, c, 60, [(c + V((-1.2 * r, -1.6 * r, 1.4 * r)), 28 * r * r, CHAUD, .3 * r), (c + V((2 * r, -.3 * r, 1.0 * r)), 7 * r * r, FROID, r)], suf))
    return out


def centrer(obs, origine):
    """Déplace les objets pour que `origine` devienne (0, 0, 0)."""
    lib.transformer(obs, Matrix.Translation(-V(origine)))
    return obs


# ------------------------------------------------------------------ la plaque
def vis_plaque():
    """Les quatre vis de la plaque : (x, z) depuis le milieu de son bas."""
    l, h, m = plan.PLAQUE["large"], plan.PLAQUE["haut"], .016
    return [(sx * (l / 2 - m), z) for z in (m, h - m) for sx in (-1, 1)]


def lettres(lignes, large, haut, W, H, espace=1.1, police=POLICE):
    """Masque (H, W) des lignes écrites : [(texte, z du milieu, hauteur des capitales, largeur permise[, x du milieu])], en mètres depuis le bas gauche."""
    S = 2
    M = np.zeros((H * S, W * S), np.float32)
    for corps_, zc, cap, lmax, *reste in lignes:
        xc = reste[0] if reste else large / 2
        cu = bpy.data.curves.new("_lettres", "FONT")
        cu.body, cu.size, cu.align_x, cu.space_character = corps_, 1.0, "CENTER", espace
        cu.resolution_u = 6
        if Path(police).exists():
            cu.font = bpy.data.fonts.load(police, check_existing=True)
        tmp = bpy.data.objects.new("_lettres", cu)
        bpy.context.scene.collection.objects.link(tmp)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
        bpy.data.objects.remove(tmp)
        co = np.array([v.co for v in me.vertices])[:, :2]
        a, b = co.min(0), co.max(0)
        s = min(cap / (b[1] - a[1]), lmax / (b[0] - a[0]))
        px = ((co - (a + b) / 2) * s + (xc, zc)) / (large, haut) * (W * S, H * S) - .5
        me.calc_loop_triangles()
        for t in me.loop_triangles:
            (ax, ay), (bx, by), (cx, cy) = px[list(t.vertices)]
            d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(d) < 1e-9:
                continue
            x0, x1 = max(int(math.floor(min(ax, bx, cx))), 0), min(int(math.ceil(max(ax, bx, cx))), W * S - 1)
            y0, y1 = max(int(math.floor(min(ay, by, cy))), 0), min(int(math.ceil(max(ay, by, cy))), H * S - 1)
            if x1 < x0 or y1 < y0:
                continue
            xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
            w0 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / d
            w1 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / d
            m = (w0 >= 0) & (w1 >= 0) & (w0 + w1 <= 1)
            M[ys[m], xs[m]] = 1.0
        bpy.data.meshes.remove(me)
        bpy.data.curves.remove(cu)
    return M.reshape(H, S, W, S).mean((1, 3)).astype(np.float64)


def tete_de_vis(p, mat, rng, r=.0072):
    """Tête de vis bombée à fente, l'axe vers -y, posée en p."""
    t = tour("vis", [(r, 0), (r * .88, r * .14), (r * .5, r * .24), (0, r * .27)], mat, 14, tuple(p), (math.pi / 2, 0, 0))
    noir = lib.matiere("royal_fente", teinte=(.02, .017, .012), rug=.8)
    f = lib.cube("fente", (r * 1.7, r * .2, r * .2), (p[0], p[1] - r * .24, p[2]), noir, rot=(0, rng.uniform(0, math.pi), 0))
    return [t, f]


def plaque():
    """La plaque de marbre : origine au milieu du bas de sa face arrière, le texte vers -y."""
    l, h, e = plan.PLAQUE["large"], plan.PLAQUE["haut"], plan.PLAQUE["epais"]
    W = 2048
    H = int(round(W * h / l))
    t0, t1, t2 = plan.PLAQUE_TEXTE
    lignes = [(t0, .600, .095, .72), (t1, .415, .055, .50), (t2, .250, .034, .76)]
    M = lettres(lignes, l, h, W, H)
    # un filet gravé tout autour, à 4,5 cm du bord
    u, v = np.meshgrid((np.arange(W) + .5) / W * l, (np.arange(H) + .5) / H * h)
    d = np.minimum(np.minimum(u, l - u), np.minimum(v, h - v)) - .045
    M = np.maximum(M, lisse(np.abs(d), .0016, .0008) * .9)
    doux, large_ = flou(M, 1.3), flou(M, 9.0)

    def f(P):
        n = len(P)
        C = marbre(P + (3.1, 1.7, 0), 5, 1.0)
        C = mel(C, (.52, .49, .42), .10 + .25 * fbm(P, 3, 91))                               # dix semaines dehors : à peine terni
        C = mel(C, (.20, .20, .18), lisse(fbm(P * (20, 1.0, 1), 1, 92, 4), .58, .85) * .22)
        m, dx, lg = M.ravel(), doux.ravel(), large_.ravel()
        C = mel(C, (.30, .29, .26), np.clip(lg * 1.4 - m, 0, 1) * .16)                       # la poussière autour des creux
        C = mel(C, (.050, .045, .040), m * (.86 + .12 * fbm(P, 300, 93)))                    # les lettres remplies de sombre
        R = .30 + .25 * fbm(P, 30, 94) + .4 * m
        return C, R, -1.6 * dx + .25 * (fbm(P, 200, 95) - .5)
    face = peindre("plaque", l, h, W, f, deps=(marbre, lettres), cle=repr(lignes), rug=.35, spec=.5)
    chant = peindre("marbre", .5, .5, 512, lambda P: (marbre(P, 5, 1.0), np.full(len(P), .45)), deps=(marbre,), rug=.45)
    ob = lib.cube("plaque", (l, e, h), (0, -e / 2, h / 2), chant, biseau=.003, segments=2)
    au_metre(ob)
    ob.data.materials.append(face)
    for p in ob.data.polygons:
        if p.normal.y < -.95:
            p.material_index = 1
            for li in p.loop_indices:
                c = ob.data.vertices[ob.data.loops[li].vertex_index].co
                ob.data.uv_layers.active.data[li].uv = (c.x / l + .5, c.z / h + .5)
    obs = [ob]
    rng = random.Random(4)
    lt = laiton_terni()
    for x, z in vis_plaque():
        obs += tete_de_vis((x, -e, z), lt, rng)
    vues = [vue((.35, -1.75, .50), (0, 0, .41), 50, "", lampe=(-.9, -1.0, .25), w=1.2),
            vue((-.10, -.62, .44), (0, 0, .41), 45, "_texte", lampe=(-.55, -.45, .15), w=1.0),
            vue((.50, -.26, .80), (.40, 0, .76), 60, "_vis", lampe=(.1, -.4, .6))]
    return obs, dict(vues=vues, vis=[lib.ue((x, -e, z)) for x, z in vis_plaque()])


# ------------------------------------------------------------------ le mur de briques
def brique(dims, pos, rot, mat, rng):
    o = lib.cube("brique", dims, pos, mat, rot, biseau=.0018, segments=1)
    return ech(o, 1 / TUILE[mat.name][0], (rng.uniform(0, 1), rng.uniform(0, 1)))


def bande(k):
    """Une des quatre bandes du mur qui ferme la case du haut : trois rangs de briques dans leur ciment, à leur place."""
    B, cx = plan.BRIQUES, plan.CASE_X
    zb, zh = plan.CASE_HAUT
    hb = (zh - zb) / B["bandes"]
    z0 = zb + (k - 1) * hb
    rangs = 3
    hc, hbr, prof = hb / rangs, .053, .086
    ym = (B["y0"] + B["y1"]) / 2
    rng = random.Random(100 + k)
    bri, cim = brique_mat(), ciment_mat()
    obs = []
    for r in range(rangs):
        g = rangs * (k - 1) + r
        longs = [.203] * 4 if g % 2 == 0 else [.0965, .203, .203, .203, .0965]
        x = -cx + .009
        for L in longs:
            pos = (x + L / 2 + rng.uniform(-.002, .002), ym + rng.uniform(-.004, .004), z0 + r * hc + .005 + hbr / 2 + rng.uniform(-.0012, .0012))
            rot = (math.radians(rng.uniform(-1.6, 1.6)), math.radians(rng.uniform(-1.1, 1.1)), math.radians(rng.uniform(-1.5, 1.5)))
            obs.append(brique((L - rng.uniform(0, .003), prof, hbr), pos, rot, bri, rng))
            x += L + .010
    # le ciment : une âme un peu en retrait, qui bave par endroits
    ya, yb = B["y0"] + .0125, B["y1"] - .003
    za, zc = z0 + .0006, z0 + hb - .0006

    def devant(u, v):
        x, z = -cx + u * 2 * cx, za + v * (zc - za)
        q = np.array([[x, z, k * .7]])
        d = (float(fbm(q, 11, 56, 3)[0]) - .5) * .013 + (float(fbm(q, 45, 55, 3)[0]) - .5) * .004           # il bave par endroits jusque sur la brique
        return (x, ya + d, z)
    f = grille("ciment", devant, 86, 19, cim, uv=lambda u, v: (u * 2 * cx, v * hb))
    obs.append(au_metre(f))
    s = Sac()
    s.quad([(-cx, yb, za), (cx, yb, za), (cx, ya, za), (-cx, ya, za)], [(0, 0), (2 * cx, 0), (2 * cx, yb - ya), (0, yb - ya)])            # dessous
    s.quad([(-cx, ya, zc), (cx, ya, zc), (cx, yb, zc), (-cx, yb, zc)], [(0, .2), (2 * cx, .2), (2 * cx, .2 + yb - ya), (0, .2 + yb - ya)])  # dessus
    s.quad([(cx, yb, za), (-cx, yb, za), (-cx, yb, zc), (cx, yb, zc)], [(0, .4), (2 * cx, .4), (2 * cx, .4 + hb), (0, .4 + hb)])            # dos
    s.quad([(-cx, yb, za), (-cx, ya, za), (-cx, ya, zc), (-cx, yb, zc)], [(0, 0), (yb - ya, 0), (yb - ya, hb), (0, hb)])
    s.quad([(cx, ya, za), (cx, yb, za), (cx, yb, zc), (cx, ya, zc)], [(0, 0), (yb - ya, 0), (yb - ya, hb), (0, hb)])
    obs.append(au_metre(s.objet("ame", cim)))
    zm = z0 + hb / 2
    vues = [vue((.45, -1.5, zm + .25), (0, ym, zm), 55, "", lampe=(-.8, -.7, zm + .25)),
            vue((-.25, -.5, zm + .05), (-.1, ym, zm), 50, "_pres", lampe=(-.7, -.35, zm + .25))]
    return obs, dict(vues=vues)


# ------------------------------------------------------------------ le seau
def seau_pieces():
    zinc = metal("zinc", (.34, .36, .37), (.11, .11, .10), .55, rouille=.10, blanc=.55, fleurs=.35, rug=(.42, .8), graine=21, tuile=.5, px=768)
    H, rb, rt = .28, .105, .150

    def r_ext(z):
        nerv = .003 * math.exp(-((z - .085) / .006) ** 2) + .003 * math.exp(-((z - .200) / .006) ** 2)
        return rb + (rt - rb) * z / H + nerv
    zs = [float(z) for z in np.linspace(.006, H - .010, 26)]
    prof = [(0, .012), (rb - .010, .012), (rb - .005, .0), (rb, .0)] + [(r_ext(z), z) for z in zs]
    prof += [(rt + .003, H - .006), (rt + .0062, H - .003), (rt + .0045, H), (rt + .001, H - .0005), (rt - .0015, H - .006)]           # le bord roulé
    prof += [(r_ext(z) - .0016, z) for z in zs[::-1]] + [(rb - .004, .0145), (0, .0145)]
    ob = tour("seau", prof, zinc, 56)
    co = np.array([v.co for v in ob.data.vertices], np.float64)
    r, th, z = np.hypot(co[:, 0], co[:, 1]), np.arctan2(co[:, 1], co[:, 0]), co[:, 2]
    k = 1 + (z / H) * (.028 * np.cos(2 * th + .7) + .012 * np.cos(3 * th + 2.0))                 # il n'est plus rond
    dr = np.zeros(len(co))
    for th0, z0, rho, creux in ((-1.2, .15, .050, .013), (-2.3, .06, .035, .008), (.4, .21, .040, .009), (1.9, .12, .060, .010), (2.9, .235, .030, .007), (-.3, .05, .03, .006)):
        da = (th - th0 + math.pi) % math.tau - math.pi
        dr -= creux * np.exp(-(np.hypot(da * r, z - z0) / rho) ** 2)
    dr += (fbm(co, 28, 5) - .5) * .003
    rn = np.where(r > 1e-6, r * k + dr * (r > rb * .8), r)
    co[:, 0], co[:, 1] = rn * np.cos(th), rn * np.sin(th)
    ob.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
    ob.data.update()
    obs = [ob]
    ac = acier()
    Rb, zc, phi = rt + .013, H - .020, math.radians(27)
    for s in (1, -1):
        obs.append(cube("oreille", (.006, .030, .036), (s * (rt + .0035), 0, H - .024), zinc, biseau=.002))
        obs.append(tour("rivet", [(.0045, 0), (.003, .002), (0, .0025)], zinc, 10, (s * (rt + .0065), 0, H - .034), (0, s * math.pi / 2, 0)))
    anse = [(Rb * math.cos(t), Rb * math.sin(t) * math.cos(phi), zc - Rb * math.sin(t) * math.sin(phi)) for t in np.linspace(0, math.pi, 33)]
    anse = [(rt + .004, 0, zc)] + anse + [(-rt - .004, 0, zc)]
    obs.append(tube("anse", anse, .0028, ac, n=8))
    return obs, (H, rb, rt)


def seau(plein=False):
    obs, (H, rb, rt) = seau_pieces()
    if plein:
        bri = brique_mat()
        rng = random.Random(8)
        zb = .083                                        # là où quatre briques debout se coincent contre la tôle
        for sx in (-1, 1):
            for sy in (-1, 1):
                pos = (sx * (.049 + rng.uniform(0, .003)), sy * (.0285 + rng.uniform(0, .002)), zb + .1015 + rng.uniform(0, .006))
                rot = (math.radians(rng.uniform(-1.5, 1.5)), math.radians(rng.uniform(-1.5, 1.5)), math.radians(rng.uniform(-2, 2)))
                obs.append(brique((.094, .054, .203), pos, rot, bri, rng))
        for sy in (-1, 1):                               # deux à plat par-dessus
            pos = (rng.uniform(-.01, .01), sy * .051, zb + .203 + .010 + .027)
            obs.append(brique((.203, .094, .054), pos, (math.radians(rng.uniform(-2, 2)), 0, math.radians(rng.uniform(-6, 6))), bri, rng))
    c = (0, 0, H / 2)
    vues = [vue((.50, -.85, .62), c, 55, "", lampe=(-.55, -.55, .45)), vue((-.20, -.42, .80), (0, 0, .12), 50, "_dedans", lampe=(-.35, -.15, .75))]
    return obs, dict(vues=vues)


# ------------------------------------------------------------------ le gobelet de café
def gobelet():
    def papier(P):
        n = len(P)
        C = T((.76, .74, .68), n) * (.9 + .16 * fbm(P, 60, 101))[:, None]
        C = mel(C, (.42, .36, .26), lisse(fbm(P, 9, 102), .55, .8) * .35)
        coul = lisse(np.abs(P[:, 0] - .03 - .004 * fbm(P, 30, 103)), .004, .001) * lisse(P[:, 1], .035, .06)       # une coulure de café
        C = mel(C, (.20, .11, .05), coul * .7)
        return C, np.full(n, .8)
    carton = peindre("carton_blanc", .25, .25, 384, papier, rug=.8, spec=.3)
    plast = lib.matiere("royal_couvercle_gobelet", teinte=(.50, .49, .45), rug=.42, spec=.5)
    h, rb, rt = .092, .0285, .040
    obs = [tour("gobelet", [(0, .004), (rb - .003, .004), (rb - .002, 0), (rb, 0), (rb + (rt - rb) * .5, h * .5), (rt, h), (rt + .0016, h + .001), (rt + .0016, h + .003)], carton, 32)]
    cv = [(rt + .0026, h - .004), (rt + .0030, h + .003), (rt + .0018, h + .0055), (rt - .004, h + .0055), (rt - .006, h + .0025), (rt - .012, h + .0025), (rt - .014, h + .0040), (0, h + .0040)]
    obs.append(tour("couvercle", cv, plast, 32))
    obs.append(lib.cube("bec", (.012, .007, .0006), (0, -(rt - .019), h + .0043), lib.matiere("royal_bec", teinte=(.30, .29, .26), rug=.5)))
    return obs, dict(vues=vues_objet(obs))


# ------------------------------------------------------------------ le cahier
def cahier():
    lx, ly, ep = .190, .245, .0105

    def couv(P):
        n = len(P)
        Q = P + np.stack([fbm(P, 40, 111) - .5, fbm(P, 40, 112) - .5, np.zeros(n)], 1) * .012
        blanc = lisse(fbm(Q, 150, 113, 3), .47, .53)
        C = mel(T((.028, .028, .030), n), (.52, .50, .44), blanc)
        x, y = P[:, 0], P[:, 1]
        C = mel(C, (.02, .02, .022), lisse(x, .026, .024))                                        # le dos de toile noire
        d = np.maximum(np.abs(x - .108) - .050, np.abs(y - .165) - .026)                          # l'étiquette, restée vide
        C = mel(C, (.55, .52, .44), lisse(d, .001, -.001))
        C = mel(C, (.03, .03, .03), lisse(np.abs(d + .004), .0011, .0004) * .9)
        for yy in (.172, .160, .148):
            C = mel(C, (.20, .20, .22), lisse(np.abs(y - yy), .0006, .0002) * (np.abs(x - .108) < .040) * (d < -.006) * .6)
        use = lisse(np.minimum(np.minimum(x, lx - x), np.minimum(y, ly - y)) + .012 * (fbm(P, 30, 114) - .5), .006, .0)
        C = mel(C, (.40, .37, .31), use * .7)                                                      # les bords usés
        C = mel(C, (.25, .20, .13), lisse(fbm(P, 7, 115), .5, .8) * .35)
        return C, .55 + .3 * use
    cv = peindre("cahier", lx, ly, 512, couv, rug=.6, spec=.4)

    def tranche(P):
        n = len(P)
        C = T((.52, .49, .40), n) * (.75 + .5 * lib.bruit(P * (1, 900, 1), 1, 116))[:, None]
        return mel(C, (.25, .20, .12), lisse(fbm(P, 20, 117), .45, .8) * .5)
    tr = peindre("tranche", .1, .1, 256, tranche, rug=.85, spec=.2)
    ob = lib.cube("cahier", (lx, ly, ep), (0, 0, ep / 2), tr, biseau=.0008, segments=1)
    au_metre(ob)
    ob.data.materials.append(cv)
    uvl = ob.data.uv_layers.active.data
    for p in ob.data.polygons:
        if abs(p.normal.z) > .9 or p.normal.x < -.9:
            p.material_index = 1
            for li in p.loop_indices:
                c = ob.data.vertices[ob.data.loops[li].vertex_index].co
                uvl[li].uv = ((c.x / lx + .5) if abs(p.normal.z) > .9 else .02, c.y / ly + .5)
    obs = [ob]
    # le crayon de bois, posé en travers
    jaune = lib.matiere("royal_crayon", teinte=(.50, .36, .07), rug=.45)
    bois = vieux_bois("bois_crayon", (.50, .36, .22), .1, 9)
    mine = lib.matiere("royal_mine", teinte=(.03, .03, .035), rug=.35, metal=.3)
    virole = laiton_terni()
    gomme = lib.matiere("royal_gomme", teinte=(.42, .22, .20), rug=.9)
    r, L = .0036, .142
    z = ep + r * .87
    a, d = V((-.055, -.045, z)), V((.80, .60, 0)).normalized()
    pc = [tube("crayon", [a, a + d * L], r, jaune, n=6, bouts=False),
          tube("taille", [a + d * L, a + d * (L + .016)], [r * .98, .0011], bois, n=12, bouts=False),
          tube("mine", [a + d * (L + .0155), a + d * (L + .0205)], [.0012, .0002], mine, n=8),
          tube("virole", [a - d * .012, a + d * .001], r * 1.07, virole, n=12),
          tube("gomme", [a - d * .019, a - d * .011], r * .95, gomme, n=12)]
    for o in pc[:1]:
        o.data.polygons.foreach_set("use_smooth", [False] * len(o.data.polygons))
    obs += pc
    c = (0, 0, 0)
    vues = [vue((.22, -.42, .36), c, 55, "", lampe=(-.3, -.25, .25)), vue((.02, -.10, .52), c, 50, "_haut", lampe=(-.3, -.2, .3))]
    return obs, dict(vues=vues)


# ------------------------------------------------------------------ le ticket de pressing
TICKET_LIGNES = {                                       # (texte, z du milieu, hauteur des capitales, largeur permise[, x du milieu]) en mètres
    "imprime": [("DRY CLEANING", .1105, .0046, .050), ("AND PRESSING", .1030, .0030, .034), ("NAME", .0880, .0019, .010, .0100), ("ITEM", .0660, .0019, .010, .0100),
                ("PICK UP BY", .0445, .0024, .022, .0160), ("NO.", .0135, .0024, .008, .0100), ("NOT RESPONSIBLE FOR GOODS", .0262, .0016, .048), ("LEFT OVER 30 DAYS", .0228, .0016, .034)],
    "main": [("ROYAL", .0855, .0088, .034, .0365), ("1 suit", .0650, .0072, .026, .0345), ("Oct. 30", .0385, .0088, .036, .0330)],
    "numero": [("0417", .0135, .0056, .024, .0320)],
}


def ticket():
    """Le ticket rose : imprimé en noir, rempli au stylo bleu. Lisible à trente centimètres : c'est ce que dit la scène."""
    lx, ly = .060, .120
    W, H = 1024, 2048
    L = TICKET_LIGNES
    impr = lettres(L["imprime"], lx, ly, W, H, 1.08, "C:/Windows/Fonts/arialbd.ttf")
    main = lettres(L["main"], lx, ly, W, H, 1.0, "C:/Windows/Fonts/segoepr.ttf")
    num = lettres(L["numero"], lx, ly, W, H, 1.15, "C:/Windows/Fonts/courbd.ttf")
    main = np.clip(flou(main, 1.2) * 1.5, 0, 1)

    def f(P):
        n = len(P)
        x, y = P[:, 0], P[:, 1]
        C = T((.62, .385, .385), n) * (.93 + .10 * fbm(P, 90, 121))[:, None] * (.97 + .06 * lib.bruit(P, 2600, 128))[:, None]
        C = mel(C, (.56, .43, .33), lisse(fbm(P, 14, 122), .45, .8) * .40)                         # sali, passé
        eau = fbm(P, 11, 129, 4)
        C = mel(C, (.50, .31, .28), lisse(eau, .50, .56) * .35)
        C = mel(C, (.44, .27, .24), lisse(np.abs(eau - .53), .020, .002) * .30)                    # l'eau est montée, puis a séché
        prise = 1 - .45 * lisse(fbm(P, 420, 123, 2), .55, .70)                                    # l'encre n'a pas pris partout, mais tout se lit
        noir = (.075, .060, .085)
        C = mel(C, noir, np.clip(impr.ravel() * prise, 0, 1) * .88)
        for y0, a, b in ((.0965, .005, .055), (.0790, .018, .055), (.0585, .018, .055), (.0312, .005, .055), (.0192, .005, .055)):     # les filets
            C = mel(C, noir, lisse(np.abs(y - y0), .00020, .00008) * (x > a) * (x < b) * prise * .7)
        C = mel(C, (.36, .055, .060), np.clip(num.ravel() * prise, 0, 1) * .85)                    # le numéro, au tampon rouge
        C = mel(C, (.050, .070, .240), np.clip(main.ravel() * (.80 + .20 * fbm(P, 200, 125)), 0, 1) * .92)
        C = mel(C, (.05, .035, .035), lisse(np.hypot(x - .030, y - .1172), .0014, .0011))        # le trou de l'épingle
        pli = lisse(np.abs(y - .0525 - .003 * (x / lx)), .0010, .0002)
        C = mel(C, (.70, .53, .51), pli * .55)
        rel = .25 * fbm(P, 160, 130, 3) - .18 * pli - .05 * main.ravel()
        return C, .80 + .12 * fbm(P, 60, 127), rel
    papier = peindre("ticket", lx, ly, W, f, deps=(lettres,), cle=repr(L), rug=.85, spec=.25)

    def surf(u, v):
        x, y = (u - .5) * lx, (v - .5) * ly
        q = np.array([[x, y, 0.0]])
        z = .0026 * float(fbm(q, 22, 131, 3)[0]) + .0014 * float(fbm(q, 60, 132, 2)[0]) + .009 * abs(v - .44) * (1 + .3 * u) + .0025 * (u - .5) ** 2 * 4 * (v > .5)
        return (x, y, z)
    haut = grille("ticket", surf, 30, 60, papier)
    co = np.array([v.co for v in haut.data.vertices])
    zmin = float(co[:, 2].min())
    haut.data.transform(Matrix.Translation((0, 0, .0003 - zmin)))
    dos = grille("dos", lambda u, v: V(surf(1 - u, v)) + V((0, 0, .0001 - zmin)), 30, 60, papier, uv=lambda u, v: (1 - u, v))
    obs = [haut, dos]
    vues = [vue((.06, -.14, .17), (0, 0, 0), 55, "", lampe=(-.12, -.10, .05)), vue((.0, -.02, .22), (0, 0, 0), 55, "_haut", lampe=(-.15, -.08, .12))]
    return obs, dict(vues=vues)


# ------------------------------------------------------------------ le tombeau
T_MUR = 2.72                                           # côté de la texture des murs : h le long du mur, z vers le haut


def chaux(P):
    """Le mur du tombeau : brique tendre, chaux qui s'écaille, noir d'humidité en pied, mousse. P = (h le long du mur, z)."""
    g, n = 11, len(P)
    z = P[:, 1]
    W = P + np.stack([fbm(P, 7, g) - .5, fbm(P, 7, g + 1) - .5, np.zeros(n)], 1) * .008
    dj, ident = appareil(W[:, 0], W[:, 1], graine=g)
    grain = fbm(P, 90, g + 2)
    B = mel(T((.235, .115, .08), n), (.33, .185, .12), ident)
    B = mel(B, (.15, .085, .075), lisse((ident * 7.13) % 1, .80, .9))
    B = B * (.66 + .68 * grain)[:, None]
    B = mel(B, (.09, .075, .06), lisse(fbm(P, 5, g + 19), .40, .80) * .5)                          # la brique noircit par plaques
    kj = lisse(dj + .002 * (fbm(P, 160, g + 20) - .5), .0015, -.0015)
    F = mel(B, T((.30, .28, .24), n) * (.72 + .56 * fbm(P, 140, g + 3))[:, None], kj)
    rel = -5.0 - 4.0 * kj + 2.4 * (grain - .5)
    # ce qui reste de chaux
    m = fbm(P, 1.7, g + 4, 5) + .18 * (fbm(P, 9, g + 5) - .5) + .05 * (fbm(P, 60, g + 6, 3) - .5) + .15 * lisse(z, 1.1, .1)
    k = lisse(m, .600, .588)
    lavis = lisse(m, .70, .60) * (.3 + .7 * lisse(fbm(P, 30, g + 7), .35, .65))
    Cc = T((.54, .52, .46), n) * (.80 + .34 * fbm(P, 4, g + 8))[:, None]
    Cc = mel(Cc, (.43, .38, .28), lisse(fbm(P, 2.6, g + 9), .48, .78) * .5)
    coul = lisse(fbm(P * (16, .9, 1), 1, g + 10, 4), .48, .82)
    Cc = mel(Cc, (.15, .15, .135), coul * .5)
    Cc = mel(Cc, (.07, .07, .06), lisse(fbm(P, 160, g + 21, 3), .66, .76) * lisse(fbm(P, 6, g + 22), .4, .7) * .55)       # piqûres
    fis = np.maximum(fissures(P, 2.4, g + 11, .47), fissures(P, 7, g + 12, .55) * .6)
    Cc = mel(Cc, (.08, .075, .065), fis * .8)
    C = mel(F, (.50, .48, .42), lavis * .6)
    C = mel(C, Cc, k)
    rel = rel * (1 - k) + (.9 * (fbm(P, 45, g + 14) - .5) - 1.8 * fis) * k
    hum = lisse(z + .5 * (fbm(P, 2.3, g + 15) - .5), .85, .0) * (.5 + .7 * fbm(P, 14, g + 16))
    C = mel(C, (.032, .033, .028), np.clip(hum * .9 + lisse(z, 1.9, 2.25) * coul * .5, 0, .93))
    mousse = lisse(fbm(P, 9, g + 17) * .7 + .42 * lisse(z, .65, .0) + .10 * (1 - k) + .25 * lisse(z, 2.05, 2.3), .56, .80)
    C = mel(C, (.065, .09, .04), mousse * .8)
    C = mel(C, (.13, .16, .065), mousse * lisse(fbm(P, 120, g + 18), .5, .7) * .5)
    return C, .93 - .3 * np.clip(hum, 0, 1), rel + 2.0 * mousse


def brique_case(P):
    """Les murs des cases, dedans : brique sombre, restes de chaux, salpêtre. P = (y, z depuis le sol de la case)."""
    g, n = 41, len(P)
    W = P + np.stack([fbm(P, 7, g) - .5, fbm(P, 7, g + 1) - .5, np.zeros(n)], 1) * .008
    dj, ident = appareil(W[:, 0], W[:, 1] + .02, graine=g)
    grain = fbm(P, 80, g + 2)
    C = mel(T((.15, .075, .055), n), (.21, .115, .075), ident) * (.6 + .8 * grain)[:, None]
    kj = lisse(dj, .0015, -.0015)
    C = mel(C, T((.20, .185, .155), n) * (.7 + .6 * fbm(P, 120, g + 3))[:, None], kj)
    C = mel(C, (.34, .33, .29), lisse(fbm(P, 5, g + 4) + .2 * (grain - .5), .56, .70) * .55)
    C = mel(C, (.42, .42, .40), lisse(fbm(P, 22, g + 5), .66, .76) * .35 * lisse(P[:, 1], .5, .1))
    C = mel(C, (.025, .025, .022), lisse(fbm(P, 2.4, g + 6), .40, .72) * .7)
    C = mel(C, (.03, .03, .027), lisse(P[:, 1] + .1 * (fbm(P, 6, g + 7) - .5), .12, .0) * .7)
    return C, np.full(n, .93), -3.5 * kj + 2 * (grain - .5)


def dalle(P):
    g, n = 51, len(P)
    C = T((.20, .195, .18), n) * (.75 + .5 * fbm(P, 30, g))[:, None]
    C = mel(C, (.33, .31, .27), lisse(fbm(P, 6, g + 1), .45, .85) * .5)
    C = mel(C, (.05, .05, .045), lisse(fbm(P, 3, g + 2), .5, .85) * .6)
    fis = fissures(P, 1.6, g + 3, .50)
    C = mel(C, (.03, .03, .03), fis * .8)
    return C, np.full(n, .9), 1.5 * (fbm(P, 60, g + 4) - .5) - 2 * fis


def cadre_marbre(x0, z0, lx, lz):
    """Le devant de marbre des deux cases, d'un seul tenant dans la texture : joints, trous de vis, propre là où la plaque le couvrait."""
    cx, (b0, b1), (h0, h1), pl = plan.CASE_X, plan.CASE_BAS, plan.CASE_HAUT, plan.PLAQUE
    trous = [(x, pl["bas"] + z, False) for x, z in vis_plaque()] + [(sx * (cx + .014), z, True) for z in (b0 - .014, b1 + .014) for sx in (-1, 1)]

    def f(P):
        x, z = P[:, 0] + x0, P[:, 1] + z0
        Q = P + (1.3, .4, 0)
        C, R, rel = vieux_marbre(Q)
        sous = lisse(np.maximum(np.abs(x) - pl["large"] / 2, np.maximum(pl["bas"] - z, z - pl["bas"] - pl["haut"])), .004, -.004)
        C = mel(C, marbre(Q, 9, 1.3) * (.78, .76, .70), sous * .65)
        hum = lisse(z + .25 * (fbm(P, 4, 141) - .5), .58, .16) * (.5 + .6 * fbm(P, 16, 142))
        C = mel(C, (.04, .04, .035), np.clip(hum * .85, 0, .9))
        bandes = (z < b0) | ((z > b1) & (z < h0)) | (z > h1)
        j = lisse(np.abs(np.abs(x) - cx), .0018, .0007) * bandes
        C = mel(C, (.03, .03, .028), j * .85)
        rel = rel - 2.5 * j
        for tx, tz, vieux in trous:
            d = np.hypot(x - tx, z - tz)
            t = lisse(d, .0036, .0026)
            if vieux:                                    # la vis a rouillé là des années
                w = lisse(np.abs(x - tx - .004 * (fbm(P, 30, 143) - .5)), .007, .001) * lisse(tz - z, -.004, .008) * lisse(tz - z, .14, .02)
                C = mel(C, (.20, .10, .04), w * .55)
            C = mel(C, (.012, .010, .008), t)
            rel = rel - 5 * t
        return C, R, rel
    return peindre("cadre", lx, lz, 1024, f, deps=(marbre, vieux_marbre, fissures), cle=repr((x0, z0, trous)), rug=.7, spec=.4)


def couchage(zs):
    """La couverture grise pliée en couchage, sur la dalle de la case du bas : un bout replié en oreiller du côté de l'ouverture."""
    x0, x1, y0, y1 = -.37, .33, .44, 2.26
    lx, ly = x1 - x0, y1 - y0

    def laine(P):
        n = len(P)
        y = P[:, 1]
        C = T((.185, .185, .18), n) * (.62 + .76 * lib.bruit(P, 700, 151))[:, None]
        C = C * (.8 + .4 * fbm(P * (1, 30, 1), 12, 152))[:, None]
        for yy in (.13, .19, ly - .13, ly - .19):
            C = mel(C, (.05, .055, .075), lisse(np.abs(y - yy), .022, .017) * .8)
        C = mel(C, (.26, .21, .14), lisse(fbm(P, 5, 153), .45, .75) * .5)
        C = mel(C, (.06, .055, .05), lisse(fbm(P, 9, 154), .58, .78) * .6)
        C = mel(C, (.34, .33, .31), lisse(fbm(P, 25, 155), .62, .75) * .3)
        return C, np.full(n, .96), 1.2 * (lib.bruit(P, 500, 156) - .5) + .8 * (fbm(P, 60, 157) - .5)
    mat = peindre("couverture", lx, ly, 512, laine, rug=.96, spec=.2)
    nx, ny = int(round(lx / .014)), int(round(ly / .014))
    U, W = np.meshgrid(np.linspace(0, 1, nx + 1), np.linspace(0, 1, ny + 1))
    X, Y = U * lx, W * ly
    P = P2(X, Y)

    def prof(d, w):
        return np.sqrt(np.clip(1 - (1 - np.clip(d / w, 0, 1)) ** 2, 0, 1))

    def b(f_, g_, o=3):
        return fbm(P, f_, g_, o).reshape(X.shape)
    bord = np.minimum(np.minimum(X, lx - X), np.minimum(Y, ly - Y))
    H = .030 * prof(bord, .030)
    yo, yr = .36, .52
    H += .040 * prof(np.minimum(bord, yo - Y), .035) * (Y < yo)
    H += .018 * prof(np.minimum(bord - .02, Y - yr), .03) * (Y > yr) + .020 * np.exp(-((Y - yr - .06) / .045) ** 2) * prof(bord - .02, .03)
    ride = fbm(P * (1, 2.4, 1), 9, 158).reshape(X.shape)
    H += (.020 * (ride - .5) + .008 * (b(30, 159) - .5)) * prof(bord, .06)
    H -= .010 * np.exp(-((X - lx / 2) / .15) ** 2) * lisse(Y, yr, yr + .2) * prof(bord, .06)
    H = np.maximum(H, .0015)
    Xw = x0 + X + .012 * np.sin(Y * 3.1) + .010 * (b(4, 160) - .5)
    Yw = y0 + Y + .010 * np.sin(X * 5)
    verts = np.stack([Xw.ravel(), Yw.ravel(), zs + H.ravel()], 1)
    uvs = np.stack([U.ravel(), W.ravel()], 1)
    faces = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)]
    return lib.objet("couverture", verts, faces, mat, uvs)


def casserole(p, cap=0.0):
    alu = metal("alu", (.36, .36, .35), (.03, .028, .025), .85, rug=(.40, .85), graine=31, tuile=.3)
    r, h = .072, .062
    obs = [tour("casserole", [(0, 0), (r - .006, 0), (r, .006), (r + .002, h), (r + .004, h + .002), (r, h + .002), (r - .002, .008), (r - .008, .003), (0, .003)], alu, 32)]
    obs.append(cube("queue", (.135, .020, .004), (r + .060, 0, h - .006), alu, biseau=.0015))
    obs.append(cube("manche", (.080, .024, .013), (r + .095, 0, h - .006), lib.matiere("royal_bakelite", teinte=(.012, .011, .010), rug=.45), biseau=.004))
    lib.placer(obs, Matrix.Translation(V(p)) @ Matrix.Rotation(cap, 4, "Z"))
    return obs


def gobelet_fer(p, cap=0.0):
    fb = fer_blanc()
    r, h = .036, .082
    obs = [tour("timbale", [(0, 0), (r - .003, 0), (r, .003), (r + .001, h - .004), (r + .003, h - .002), (r + .003, h), (r, h), (r - .0012, .005), (r - .004, .002), (0, .002)], fb, 28)]
    anse = lib.courbe([(r, 0, h * .82), (r + .018, 0, h * .80), (r + .026, 0, h * .52), (r + .016, 0, h * .24), (r, 0, h * .20)], 14)
    obs.append(tube("anse", anse, .0032, fb, n=6))
    lib.placer(obs, Matrix.Translation(V(p)) @ Matrix.Rotation(cap, 4, "Z"))
    return obs


def tombeau():
    """Le tombeau de famille : chaux sur brique, deux cases ouvertes, devant de marbre, dessus arrondi. La case du bas est habitée."""
    L, PF, HT = plan.LARGEUR, plan.PROFONDEUR, plan.HAUTEUR
    hx, cx, fond = L / 2, plan.CASE_X, plan.CASE_FOND
    (b0, b1), (h0, h1) = plan.CASE_BAS, plan.CASE_HAUT
    YF = .008                                            # la chaux est en retrait du marbre, qui reste à y = 0 sous la plaque
    MX, MZ0, MZ1 = .53, plan.MARCHE["z"], h1 + .09       # le devant de marbre
    mur = peindre("chaux", T_MUR, T_MUR, 2048, chaux, deps=(appareil, fissures), rug=.9, spec=.3)
    pt, pp = ((.44, .43, .38), .7, .7, 31), ((.36, .35, .32), .9, 1.0, 37)
    toit = peindre("enduit", 1.4, 1.4, 1024, crepi(*pt), deps=(fissures,), cle=repr(pt), rug=.93, spec=.3)
    pierre = peindre("pierre", 1.2, 1.2, 1024, crepi(*pp), deps=(fissures,), cle=repr(pp), rug=.93, spec=.3)
    cadre = cadre_marbre(-MX, MZ0, 2 * MX, MZ1 - MZ0)
    vm = peindre("vieux_marbre", .8, .8, 768, vieux_marbre, deps=(marbre, fissures), rug=.72, spec=.4)
    case_m = peindre("case", 2.45, .80, 1536, brique_case, deps=(appareil,), rug=.93, spec=.25)
    dal = peindre("dalle", 1.0, 1.0, 768, dalle, deps=(fissures,), rug=.9, spec=.3)
    obs = []
    # ---- la façade : chaux autour, marbre au milieu, deux trous
    sc, sm = Sac(), Sac()
    xs = [-hx, -MX, -cx, cx, MX, hx]
    zs = [0, MZ0, b0, b1, h0, h1, MZ1, HT]
    for i in range(len(xs) - 1):
        for j in range(len(zs) - 1):
            xa, xb, za, zb = xs[i], xs[i + 1], zs[j], zs[j + 1]
            xm, zm = (xa + xb) / 2, (za + zb) / 2
            if abs(xm) < cx and (b0 < zm < b1 or h0 < zm < h1):
                continue
            if abs(xm) < MX and MZ0 < zm < MZ1:
                sm.quad([(xa, 0, za), (xb, 0, za), (xb, 0, zb), (xa, 0, zb)], [((x + MX) / (2 * MX), (z - MZ0) / (MZ1 - MZ0)) for x, z in ((xa, za), (xb, za), (xb, zb), (xa, zb))])
            else:
                sc.quad([(xa, YF, za), (xb, YF, za), (xb, YF, zb), (xa, YF, zb)], [((x + hx) / T_MUR, z / T_MUR) for x, z in ((xa, za), (xb, za), (xb, zb), (xa, zb))])
    obs += [sc.objet("facade", mur), sm.objet("devant", cadre)]
    # le chant du marbre, qui dépasse de la chaux
    s = Sac()
    for sx in (-1, 1):
        pts = [(sx * MX, YF, MZ0), (sx * MX, 0, MZ0), (sx * MX, 0, MZ1), (sx * MX, YF, MZ1)]
        s.quad(pts if sx < 0 else pts[::-1], [(0, MZ0), (YF, MZ0), (YF, MZ1), (0, MZ1)])
    s.quad([(-MX, 0, MZ1), (MX, 0, MZ1), (MX, YF, MZ1), (-MX, YF, MZ1)], [(0, 0), (2 * MX, 0), (2 * MX, YF), (0, YF)])

    # ---- les deux cases : l'épaisseur du marbre, puis la brique, la dalle dessous et dessus
    sb, sd = Sac(), Sac()

    def case(za, zb, miroir):
        for y0, y1, sac, lu in ((0.0, .03, s, 1.0), (.03, fond, sb, 2.45)):
            def uv(y, z, flip):
                if sac is s:
                    return (y, z)
                u = y / lu
                return ((1 - u) if flip != miroir else u, (z - za) / .80)
            sac.quad([(-cx, y0, za), (-cx, y1, za), (-cx, y1, zb), (-cx, y0, zb)], [uv(y0, za, 0), uv(y1, za, 0), uv(y1, zb, 0), uv(y0, zb, 0)])
            sac.quad([(cx, y1, za), (cx, y0, za), (cx, y0, zb), (cx, y1, zb)], [uv(y1, za, 1), uv(y0, za, 1), uv(y0, zb, 1), uv(y1, zb, 1)])
            sol = s if sac is s else sd
            sol.quad([(-cx, y0, za), (cx, y0, za), (cx, y1, za), (-cx, y1, za)], [(-cx, y0 + za), (cx, y0 + za), (cx, y1 + za), (-cx, y1 + za)])
            sol.quad([(-cx, y1, zb), (cx, y1, zb), (cx, y0, zb), (-cx, y0, zb)], [(-cx, y1 + zb + .3), (cx, y1 + zb + .3), (cx, y0 + zb + .3), (-cx, y0 + zb + .3)])
        u0 = .55 if miroir else .10
        sb.quad([(-cx, fond, za), (cx, fond, za), (cx, fond, zb), (-cx, fond, zb)], [(u0, 0), (u0 + 2 * cx / 2.45, 0), (u0 + 2 * cx / 2.45, (zb - za) / .80), (u0, (zb - za) / .80)])
    case(b0, b1, False)
    case(h0, h1, True)
    obs += [au_metre(s.objet("chants", vm)), sb.objet("cases", case_m), au_metre(sd.objet("dalles", dal))]
    # tablettes de marbre sous les cases, et un bandeau au-dessus (hors de l'emprise de la plaque)
    obs.append(cube("tablette_haut", (2 * MX - .04, .034, .038), (0, -.017, plan.PLAQUE["bas"] - .024), vm, biseau=.004))
    obs.append(cube("tablette_bas", (2 * MX - .04, .040, .050), (0, -.020, b0 - .045), vm, biseau=.004, decal=(.3, .2)))
    obs.append(cube("bandeau", (2 * MX + .04, .045, .055), (0, -.0225 + YF, MZ1 + .0275), vm, biseau=.006, decal=(.1, .5)))

    # ---- les flancs et le dos : une peau un peu bosselée
    def mur_plan(nom, a, b, uv0, sens):
        """Mur vertical de a à b (x, y), hauteur HT, bosselé vers l'extérieur ; uv : h = uv0 + sens * distance depuis a."""
        a, b = V((*a, 0)), V((*b, 0))
        d = b - a
        nrm = V((d.y, -d.x, 0)).normalized()
        nu, nv = int(d.length / .08), int(HT / .08)

        def f(u, v):
            p = a + d * u
            q = np.array([[p.x * 1.0 + 7 * nrm.x, p.y + 7 * nrm.y, v * HT]])
            bosse = (float(fbm(q, 2.2, 171, 3)[0]) - .5) * .020 * min(1.0, 8 * min(u, 1 - u, v, 1 - v))
            return (p.x + nrm.x * bosse, p.y + nrm.y * bosse, v * HT)
        return grille(nom, f, nu, nv, mur, uv=lambda u, v: ((uv0 + sens * u * d.length) / T_MUR, v * HT / T_MUR))
    obs.append(mur_plan("flanc_d", (hx, YF), (hx, PF), .06, 1))
    obs.append(mur_plan("flanc_g", (-hx, PF), (-hx, YF), .06, 1))
    obs.append(mur_plan("dos", (hx, PF), (-hx, PF), 1.30, 1))
    # ---- le socle, la marche, la corniche
    M = plan.MARCHE
    obs.append(cube("socle", (L + .10, PF + .05 - .004, .22), (0, .004 + (PF + .05 - .004) / 2, .11), pierre, biseau=.012))
    obs.append(cube("marche", (2 * M["x"], M["y1"] - M["y0"], M["z"]), (0, (M["y0"] + M["y1"]) / 2, M["z"] / 2), pierre, biseau=.012, decal=(.37, .21)))
    obs.append(cube("corniche1", (L + .06, PF + .06, .045), (0, PF / 2, HT - .0775), toit, biseau=.006))
    obs.append(cube("corniche2", (L + .12, PF + .12, .060), (0, PF / 2, HT - .030), toit, biseau=.008, decal=(.5, .3)))
    # ---- le dessus arrondi, à 2,65 m
    c, fl = L + .12, 2.65 - HT
    R = (c * c / 4 + fl * fl) / (2 * fl)
    a0, zc = math.asin(c / 2 / R), 2.65 - R
    ya, yb = -.06, PF + .06
    obs.append(au_metre(grille("voute", lambda u, v: (R * math.sin(-a0 + u * 2 * a0), ya + v * (yb - ya), zc + R * math.cos(-a0 + u * 2 * a0)), 24, 12, toit,
                               uv=lambda u, v: (v * (yb - ya), u * 2 * a0 * R))))

    def tympan(y, sens):
        def f(u, v):
            x = sens * (-c / 2 + u * c)
            return (x, y, HT + v * (zc + math.sqrt(max(R * R - x * x, 0)) - HT))
        return au_metre(grille("tympan", f, 24, 3, toit, uv=lambda u, v: (.2 + u * c, .6 + v * fl)))
    obs += [tympan(ya, 1), tympan(yb, -1)]
    # ---- la case du bas : quelqu'un y dort depuis dix semaines
    obs.append(couchage(b0))
    obs += casserole((-.24, .22, b0), math.radians(245))
    obs += gobelet_fer((-.03, .17, b0), math.radians(-40))
    zb_, zh_ = (b0 + b1) / 2, (h0 + h1) / 2
    vues = [vue((1.9, -3.6, 1.55), (0, .3, 1.25), 38, "", lampe=(-.9, -1.5, .45), w=1.3, appoint=1.6),
            vue((.0, -3.3, 1.30), (0, 0, 1.30), 42, "_face", lampe=(-.7, -1.3, .40), w=1.4, appoint=1.2),
            vue((.25, -1.25, zb_ + .28), (-.05, .45, zb_ - .22), 40, "_bas", lampe=(-.35, -.35, zb_ + .05), w=1.2),
            vue((-.2, -1.15, zh_ + .15), (0, .6, zh_ - .1), 40, "_haut", lampe=(.25, -.30, zh_), w=1.2),
            vue((-.75, -.50, 1.10), (-.44, 0, 1.06), 55, "_vis", lampe=(-.9, -.6, 1.5)),
            vue((-2.6, 1.3, 1.6), (0, 1.3, 1.2), 40, "_flanc", lampe=(-2.2, -.6, .6), w=1.3, appoint=1.5)]
    return obs, dict(vues=vues, trous=[lib.ue((x, 0, plan.PLAQUE["bas"] + z)) for x, z in vis_plaque()])


# ------------------------------------------------------------------ le cercueil
def bois_verni():
    """Le bois sombre et verni du cercueil (photo dark_wood, le fil le long de u)."""
    if (lib.ROOT / "assets" / "textures" / "dark_wood").exists():
        m = lib.tex_matiere("royal_acajou", "dark_wood", (.20, .145, .122), .3)
        TUILE[m.name] = (1.0, 1.0)
        return m
    return vieux_bois("acajou", (.15, .065, .04), .1, 17, poli=True)


def satin_mat():
    """Satin jauni, froncé : les plis courent le long de v."""
    def f(P):
        n = len(P)
        x = P[:, 0] + .006 * (fbm(P * (1, 6, 1), 8, 181) - .5)
        h = .7 * (np.sin(x / .5 * math.tau * 36) * .5 + .5) + .5 * fbm(P * (60, 3, 1), 1, 182)
        C = T((.56, .49, .34), n) * (.70 + .38 * h)[:, None]
        C = mel(C, (.44, .35, .19), lisse(fbm(P, 6, 183), .45, .8) * .22)
        C = mel(C, (.24, .18, .10), lisse(fbm(P, 40, 184), .64, .8) * .30)
        return C, .34 + .2 * fbm(P, 40, 185), 1.6 * h
    return peindre("satin", .5, .5, 1024, f, rug=.4, spec=.6)


def satin_uni():
    """Le même satin, sans fronces : l'oreiller."""
    def f(P):
        n = len(P)
        h = fbm(P * (3, 14, 1), 1, 186, 4)
        C = T((.58, .51, .36), n) * (.78 + .30 * h)[:, None]
        C = mel(C, (.42, .33, .18), lisse(fbm(P, 5, 187), .40, .8) * .35)
        C = mel(C, (.22, .17, .10), lisse(fbm(P, 30, 188), .66, .8) * .30)
        return C, .32 + .2 * fbm(P, 40, 189), 1.2 * (h - .5)
    return peindre("satin_uni", .5, .5, 512, f, rug=.4, spec=.6)


def dore_terni():
    return metal("dore", (.50, .38, .16), (.13, .09, .04), .7, rug=(.28, .6), graine=11, tuile=.25)


def fond_capitonne(x0, x1, y0, y1, zs):
    """Le fond du cercueil : satin capitonné à boutons, taché d'auréoles."""
    lx, ly, ecart = x1 - x0, y1 - y0, .115

    def bouton(X, Y):
        a = np.hypot((X / ecart + .5) % 1 - .5, (Y / ecart + .5) % 1 - .5)
        b = np.hypot((X / ecart) % 1 - .5, (Y / ecart) % 1 - .5)
        return np.minimum(a, b) * ecart

    def f(P):
        n = len(P)
        x, y = P[:, 0], P[:, 1]
        d = bouton(x, y)
        C = T((.60, .53, .38), n) * (.78 + .26 * lisse(d, 0, .05))[:, None] * (.90 + .2 * fbm(P * (50, 4, 1), 1, 191))[:, None]
        C = mel(C, (.28, .22, .12), lisse(d, .007, .004))
        for (ax, ay), r, col, force in (((.30, 1.05), .17, (.30, .20, .08), .75), ((.22, .80), .11, (.26, .17, .07), .6), ((.34, 1.42), .13, (.33, .24, .10), .6), ((.28, .45), .09, (.30, .22, .10), .45)):
            dd = np.hypot(x - ax, y - ay) / r + .9 * (fbm(P, 9, 192) - .5)
            C = mel(C, col, np.clip(lisse(dd, 1.02, .5) * force + lisse(np.abs(dd - 1.0), .10, .02) * force * .6, 0, 1))
        C = mel(C, (.08, .09, .06), lisse(fbm(P, 28, 193), .66, .76) * .5 * lisse(fbm(P, 3, 194), .4, .6))
        return C, .36 + .3 * fbm(P, 30, 195), 4 * lisse(d, 0, .05)
    mat = peindre("capiton", lx, ly, 512, f, cle=repr((lx, ly)), rug=.4, spec=.55)
    nx, ny = int(round(lx / .014)), int(round(ly / .014))
    U, W = np.meshgrid(np.linspace(0, 1, nx + 1), np.linspace(0, 1, ny + 1))
    X, Y = U * lx, W * ly
    bord = np.minimum(np.minimum(X, lx - X), np.minimum(Y, ly - Y))
    H = .020 + .014 * lisse(bouton(X, Y), 0, .05) - .012 * (1 - lisse(bord, 0, .025))
    verts = np.stack([x0 + X.ravel(), y0 + Y.ravel(), zs + H.ravel()], 1)
    faces = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)]
    return lib.objet("fond_capitonne", verts, faces, mat, np.stack([U.ravel(), W.ravel()], 1))


def couvercle_pieces(ya, yb, coins, bois, satin):
    """Une moitié du couvercle, fermée, dans le repère du tombeau : cadre, dessus bombé, doublure de satin dessous.
    coins : rayons des coins (-x, ya), (+x, ya), (+x, yb), (-x, yb)."""
    hx, zc, ep = plan.CERCUEIL["x"], plan.COUVERCLE["z"], plan.COUVERCLE["epais"]
    rb, inset = .024, .030

    def an(d, z, r=None):
        rr = [max(c - d, .0015) for c in coins] if r is None else r
        return [(x, y, zc + z) for x, y in contour(-hx + d, hx - d, ya + d, yb - d, rr)]
    obs = [loft("cadre_couvercle", [an(inset, 0), an(0, 0), an(0, 0), an(0, rb - .005), an(.005, rb), an(.005, rb), an(inset, rb, .0015)], bois)]
    x0, x1, y0, y1 = -hx + inset, hx - inset, ya + inset, yb - inset

    def S(t, p):
        return max(0.0, 1 - abs(t) ** p) ** .5
    obs.append(au_metre(grille("bombe", lambda u, v: (x0 + u * (x1 - x0), y0 + v * (y1 - y0), zc + rb + (ep - rb) * S(2 * u - 1, 3.0) * S(2 * v - 1, 8.0)), 24, 32, bois,
                               uv=lambda u, v: (y0 + v * (y1 - y0), .37 + x0 + u * (x1 - x0)), serre=True)))
    obs.append(au_metre(grille("doublure", lambda u, v: (x0 + u * (x1 - x0), y1 - v * (y1 - y0), zc + .0005 + .020 * S(2 * u - 1, 4.0) * S(2 * v - 1, 6.0)), 16, 20, satin,
                               uv=lambda u, v: (x0 + u * (x1 - x0), v * (y1 - y0)), serre=True)))
    return obs


def poignee(p0, t, n, long, attaches, mat):
    """Poignée à barre qui pend : p0 au milieu, sur la paroi ; t le long de la barre ; n vers le dehors."""
    p0, t, n, bas = V(p0), V(t), V(n), V((0, 0, -1))
    obs = []
    for s in attaches:
        p = p0 + t * s
        obs.append(cube("platine", (.046, .005, .052) if abs(t.x) > .5 else (.005, .046, .052), tuple(p + n * .0025), mat, biseau=.002))
        obs.append(tube("bras", [p + n * .003 + bas * .004, p + n * .020 + bas * .006, p + n * .032 + bas * .030], .006, mat, n=8))
    axe = p0 + n * .032 + bas * .030
    obs.append(tube("barre", [axe + t * (long / 2 * k) for k in (-1, -.985, -.96, -.9, 0, .9, .96, .985, 1)], [.006, .0105, .0115, .0105, .0105, .0105, .0115, .0105, .006], mat, n=12))
    return obs


def cercueil():
    """Le cercueil dans la case du haut, la moitié des pieds fermée ; la moitié de tête du couvercle est un autre modèle."""
    Cq, CV = plan.CERCUEIL, plan.COUVERCLE
    hx, y0, y1, z0, ht = Cq["x"], Cq["y0"], Cq["y1"], Cq["z0"], Cq["haut"]
    cy, zc = (y0 + y1) / 2, z0 + ht
    bois, satin, lt = bois_verni(), satin_mat(), dore_terni()

    def an(prof, rmin):
        return [[(x, y, z0 + z) for x, y in contour(-hx + d, hx - d, y0 + d, y1 - d, max(.040 - d, rmin))] for d, z in prof]
    dehors = [(.006, 0), (0, .008), (0, .045), (0, .045), (.008, .055), (.014, .066), (.014, .066), (.014, .335), (.014, .335), (.009, .345), (.002, .360), (0, .375), (0, .396),
              (.003, .400), (.003, .400), (.030, .400), (.030, .400), (.032, .396)]
    obs = [loft("caisse", an(dehors, .006), bois, fond=True)]
    obs.append(loft("garniture", an([(.031, .397), (.036, .392), (.041, .30), (.040, .12), (.044, .045), (.045, .009)], .012), satin))
    obs.append(fond_capitonne(-hx + .044, hx - .044, y0 + .044, y1 - .044, z0))
    # le plancher de la caisse, sous le matelas (dont le point le plus bas est à z0 + 8 mm : plus haut, il perçait à chaque bouton)
    obs.append(cube("plancher", (2 * hx - .030, y1 - y0 - .030, .003), (0, cy, z0 + .0035), bois))
    # l'oreiller, creusé par la tête
    tete = V(plan.TETE)
    o = lib.patate("oreiller", (0, tete.y, z0 + .064), (.200, .135, .040), satin_uni(), 7, .06, 2.0, 3)
    for v in o.data.vertices:
        u, w = v.co.x / .200, v.co.y / .135               # un oreiller est un rectangle aux coins ronds, pas un œuf
        r, m = math.hypot(u, w), max(abs(u), abs(w))
        if m > 1e-6:
            k = 1 + .6 * (r / m - 1)
            v.co.x, v.co.y = v.co.x * k, v.co.y * k
        if v.co.z > 0:
            v.co.z -= .034 * math.exp(-(math.hypot(v.co.x, v.co.y) / .085) ** 2)
    au_metre(o, (.3, .1))
    obs.append(o)
    # la moitié des pieds du couvercle, fermée
    obs += couvercle_pieces(CV["y1"], y1, (.004, .004, .040, .040), bois, satin)
    # les poignées : une barre de chaque côté, une à chaque bout
    zp = z0 + .215
    for s in (1, -1):
        obs += poignee((s * (hx - .014), cy, zp), (0, 1, 0), (s, 0, 0), 1.50, (-.60, -.20, .20, .60), lt)
    obs += poignee((0, y0 + .014, zp), (1, 0, 0), (0, -1, 0), .36, (-.12, .12), lt)
    obs += poignee((0, y1 - .014, zp), (1, 0, 0), (0, 1, 0), .36, (-.12, .12), lt)
    # les charnières (+x) et les deux fermoirs (-x) de la moitié de tête
    for y in (y0 + .20, CV["y1"] - .20, CV["y1"] + .20, y1 - .20):
        obs.append(tube("charniere", [(hx + .004, y - .03, zc), (hx + .004, y + .03, zc)], .0055, lt, n=10))
        obs.append(cube("feuille", (.003, .056, .028), (hx + .0012, y, zc - .016), lt, biseau=.001))
    for y in (y0 + .26, CV["y1"] - .26):
        obs.append(cube("platine_fermoir", (.004, .044, .030), (-hx - .0015, y, zc - .024), lt, biseau=.0015))
        obs.append(cube("fermoir", (.005, .024, .036), (-hx - .0058, y, zc - .003), lt, biseau=.002))
        obs.append(tube("bouton_fermoir", [(-hx - .008, y, zc - .028), (-hx - .013, y, zc - .028)], [.006, .0045], lt, n=10))
    vues = [vue((-1.5, -.75, 2.45), (0, 1.15, 1.25), 40, "", lampe=(-.9, -.3, 1.9), w=1.3, appoint=1.5),
            vue((-.10, -.25, 2.05), (0, .78, 1.14), 40, "_dedans", lampe=(-.55, .1, 1.9), w=1.2),
            vue((-1.25, 1.75, 1.50), (-.33, 1.25, 1.28), 45, "_poignee", lampe=(-1.2, .6, 1.6)),
            vue((-.80, .30, 1.66), (-.33, .52, 1.45), 55, "_fermoir", lampe=(-.9, .9, 1.7)),
            vue((.9, -.9, 1.75), (.1, .35, 1.28), 45, "_tete", lampe=(.2, -.8, 1.5)),
            vue((.0, .28, 2.55), (0, .80, 1.12), 40, "_oreiller", lampe=(-.5, .2, 2.0), w=1.2)]
    return obs, dict(vues=vues, oreiller=lib.ue((0, tete.y, z0 + .150)), fond=lib.ue((0, cy, z0 + .034)))


def couvercle(ouvert=0.0):
    """La moitié de tête du couvercle. Origine sur la charnière : (charniere_x, y0, z) du plan ; il s'étend vers -x et +y."""
    CV = plan.COUVERCLE
    obs = couvercle_pieces(CV["y0"], CV["y1"], (.040, .040, .004, .004), bois_verni(), satin_mat())
    centrer(obs, (CV["charniere_x"], CV["y0"], CV["z"]))
    if ouvert:                                           # pour le regarder par-dessous (essai seulement)
        lib.transformer(obs, Matrix.Translation((0, 0, .7)) @ Matrix.Rotation(math.radians(ouvert), 4, "Y"))
        return obs, dict(vues=[vue((-1.5, -.6, 1.2), (.0, .5, 1.0), 45, "", lampe=(-1.2, .2, 1.3))])
    vues = [vue((-1.25, -1.0, .95), (-.33, .5, .02), 45, "", lampe=(-.9, -.4, .6), w=1.2), vue((-.33, -.9, .12), (-.33, .3, .03), 50, "_profil", lampe=(-1.0, -.6, .4))]
    return obs, dict(vues=vues)


# ------------------------------------------------------------------ la lampe-tempête
def lampe():
    """Lampe-tempête à pétrole, 30 cm, l'anse retombée en arrière. Origine au milieu de la base ; repère « flamme »."""
    fb = metal("lanterne", (.30, .31, .30), (.06, .055, .05), .7, rouille=.42, rug=(.38, .85), graine=41, tuile=.3)
    hv = .125

    def verre_f(P):
        n = len(P)
        suie = lisse(P[:, 1] / hv + .35 * (fbm(P, 14, 201) - .5), .35, 1.05)
        C = mel(T((.55, .52, .42), n), (.035, .028, .02), suie)
        a = .10 + .75 * suie + .12 * lisse(fbm(P, 30, 202), .5, .8)
        return np.concatenate([C, np.clip(a, 0, .95)[:, None]], 1)
    verre = peindre("verre_lampe", .30, hv, 256, verre_f, rgba=True, genre="nappe", rug=.12, spec=.7)
    obs = [tour("reservoir", [(0, 0), (.058, 0), (.064, .004), (.066, .010), (.066, .014), (.063, .018), (.063, .046), (.058, .056), (.040, .062), (.030, .064)], fb, 32)]
    obs.append(tour("bec", [(.030, .064), (.030, .078), (.034, .080), (.034, .086), (.026, .090), (.018, .100), (.012, .104), (.0, .104)], fb, 24))
    obs.append(tour("porte_verre", [(.030, .0855), (.048, .086), (.050, .092), (.046, .0925), (.034, .091)], fb, 32))
    obs.append(tour("verre", [(.034, .091), (.040, .100), (.046, .125), (.047, .140), (.043, .165), (.036, .190), (.031, .208)], verre, 32))
    obs.append(tour("chapeau", [(.036, .205), (.038, .212), (.034, .224), (.024, .244), (.022, .270), (.022, .270), (.034, .272), (.037, .279), (.031, .288), (.013, .298), (.0, .300)], fb, 28))
    for s in (1, -1):                                    # les deux tubes d'air
        pts = lib.courbe([(s * .056, 0, .050), (s * .070, 0, .070), (s * .074, 0, .110), (s * .074, 0, .200), (s * .066, 0, .236), (s * .040, 0, .254), (s * .022, 0, .258)], 22)
        obs.append(tube("tube_air", pts, .0085, fb, n=10))
        obs.append(cube("oreille", (.004, .012, .014), (s * .083, 0, .214), fb, biseau=.001))
    fil = acier()
    for z, R in ((.118, .0525), (.172, .0495)):          # le grillage qui garde le verre
        obs.append(tube("garde", [(R * math.cos(a), R * math.sin(a), z) for a in np.linspace(0, math.tau, 33)[:-1]], .0013, fil, n=5, ferme=True))
    for a in (math.pi / 2, -math.pi / 2):
        obs.append(tube("garde_v", [(.0525 * math.cos(a), .0525 * math.sin(a), .118), (.051 * math.cos(a), .051 * math.sin(a), .145), (.0495 * math.cos(a), .0495 * math.sin(a), .172)], .0013, fil, n=5))
    Rb, zb, phi = .086, .214, math.radians(50)
    obs.append(tube("anse", [(Rb * math.cos(t), Rb * math.sin(t) * math.cos(phi), zb - Rb * math.sin(t) * math.sin(phi)) for t in np.linspace(0, math.pi, 31)], .0017, fil, n=6))
    obs.append(tube("molette_axe", [(0, -.026, .076), (0, -.062, .076)], .0018, fil, n=6))
    obs.append(tube("molette", [(0, -.062, .076), (0, -.066, .076)], .009, fb, n=14))
    obs.append(tour("bouchon", [(.011, 0), (.011, .007), (.008, .009), (0, .009)], fb, 14, (.036, .030, .058)))
    obs.append(cube("meche", (.012, .003, .008), (0, 0, .106), lib.matiere("royal_meche", teinte=(.03, .025, .02), rug=.9)))
    flamme = lib.matiere("royal_flamme", teinte=(1.0, .55, .16), rug=.5, emission=14.0)
    f = lib.revolution("flamme", [(0, 0), (.0042, .002), (.0068, .009), (.0052, .018), (.0022, .027), (0, .033)], flamme, 12, (0, 0, .108))
    f.scale = (1.0, .55, 1.0)
    obs.append(f)
    vues = [vue((.34, -.62, .30), (0, 0, .15), 50, "", lampe=(-.45, -.45, .45), w=1.6, appoint=2.0), vue((-.10, -.34, .20), (0, 0, .13), 50, "_pres", lampe=(-.4, -.3, .35), w=1.5, appoint=2.0)]
    return obs, dict(vues=vues, flamme=lib.ue((0, 0, .122)))


# ------------------------------------------------------------------ la caisse à outils
def prisme(nom, pts, ep, mat, biseau=0.0, segments=2, M=None):
    """Contour (x, y) en sens direct, épais de `ep` le long de z (centré), bords adoucis ; M le place."""
    n = len(pts)
    verts = [(x, y, -ep / 2) for x, y in pts] + [(x, y, ep / 2) for x, y in pts]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    ob = lib.objet(nom, verts, faces, mat, lisser=False)
    if biseau:
        m = ob.modifiers.new("b", "BEVEL")
        m.width, m.segments, m.limit_method = biseau, segments, "ANGLE"
        lib.appliquer(ob)
        ob.data.shade_smooth()
        try:
            ob.data.set_sharp_from_angle(angle=math.radians(35))
        except Exception:
            pass
    if M is not None:
        ob.data.transform(M)
    lib.boite(ob)
    return au_metre(ob)


def aplatir(ob, axe, k, centre=0.0):
    for v in ob.data.vertices:
        v.co[axe] = centre + (v.co[axe] - centre) * k
    return ob


def caisse_outils():
    """Caisse à outils en bois, à poignée, ouverte : marteau, ciseau de maçon, tournevis. Origine au milieu de la base."""
    bois = vieux_bois("bois_caisse", (.24, .17, .10), .4, 23)
    manche = vieux_bois("bois_manche", (.30, .20, .10), .15, 27, poli=True)
    ac = acier()
    lx, ly, hb, ep, epb = .45, .20, .105, .012, .016
    obs = [cube("fond", (lx, ly, ep), (0, 0, ep / 2), bois, biseau=.0015)]
    for s in (1, -1):
        obs.append(cube("cote", (lx - 2 * epb, ep, hb), (0, s * (ly / 2 - ep / 2), ep + hb / 2), bois, biseau=.0015, decal=(.2 * s, .3)))
        bout = [(-ly / 2, 0), (ly / 2, 0), (ly / 2, ep + hb), (.034, .205), (-.034, .205), (-ly / 2, ep + hb)]
        Mb = Matrix.Translation((s * (lx / 2 - epb / 2), 0, 0)) @ Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))      # (x, y, z) local -> (z, x, y)
        obs.append(prisme("bout", bout, epb, bois, .0015, 1, Mb))
    obs.append(tube("poignee", [(-lx / 2 + .003, 0, .176), (lx / 2 - .003, 0, .176)], .0135, manche, n=14))
    for x in (-.15, -.05, .06, .16):                    # têtes de clous
        for s in (1, -1):
            obs.append(tour("clou", [(.003, 0), (.002, .0008), (0, .001)], ac, 8, (x, s * ly / 2, ep / 2), (-s * math.pi / 2, 0, 0)))
    z = ep
    # le marteau, couché
    xm, ym = .095, -.022
    obs.append(tube("manche_marteau", [(xm - .285, ym, z + .0135), (xm - .15, ym, z + .0135), (xm - .02, ym, z + .0125), (xm + .012, ym, z + .0125)], [.0125, .0135, .0105, .0105], manche, n=12))
    obs.append(tube("table", [(xm, ym - .056, z + .0125), (xm, ym - .034, z + .0125)], .0135, ac, n=14))
    obs.append(tube("col", [(xm, ym - .034, z + .0125), (xm, ym - .012, z + .0125)], [.0095, .0115], ac, n=12))
    obs.append(cube("oeil", (.027, .030, .025), (xm, ym, z + .0125), ac, biseau=.004))
    obs.append(tube("panne", lib.courbe([(xm, ym + .012, z + .0125), (xm - .004, ym + .034, z + .0125), (xm - .014, ym + .050, z + .0125), (xm - .030, ym + .060, z + .0125)], 10),
                    [.0115, .0108, .010, .009, .008, .007, .006, .005, .004, .0028], ac, n=8))
    # le ciseau de maçon : une barre à huit pans, la lame plate
    Mc = Matrix.Translation((-.055, .060, z)) @ Matrix.Rotation(math.radians(4), 4, "Z")
    c1 = tube("ciseau", [(-.110, 0, .0085), (.045, 0, .0085)], .0085, ac, n=8)
    c2 = tube("tete_ciseau", [(-.118, 0, .0085), (-.108, 0, .0085)], [.0090, .0108], ac, n=10)
    c3 = prisme("lame", [(.040, -.0085), (.105, -.024), (.122, -.024), (.122, .024), (.105, .024), (.040, .0085)], .0075, ac, .0015, 1, Matrix.Translation((0, 0, .0085)))
    for o in (c1,):
        o.data.polygons.foreach_set("use_smooth", [False] * len(o.data.polygons))
    lib.placer([c1, c2, c3], Mc)
    obs += [c1, c2, c3]
    # le tournevis, couché entre les deux, la pointe au fond
    a, b = V((-.165, .006, z + .0035)), V((.055, .013, z + .0135))
    d = (b - a).normalized()
    rouge = lib.matiere("royal_manche_rouge", teinte=(.075, .028, .02), rug=.6)
    obs.append(tube("tournevis", [b - d * .095, b - d * .085, b - d * .045, b - d * .012, b], [.0085, .0125, .0135, .0125, .008], rouge, n=12))
    obs.append(tube("tige", [a + d * .004, b - d * .090], .0032, ac, n=8))
    obs.append(aplatir(tube("bout_tournevis", [a - d * .010, a + d * .006], [.0026, .0034], ac, n=8), 2, .35, a.z))
    vues = [vue((.55, -.85, .62), (0, 0, .08), 50, "", lampe=(-.5, -.5, .5), w=1.6, appoint=2.0), vue((.05, -.30, .80), (0, 0, .03), 50, "_dedans", lampe=(-.45, -.25, .6), w=1.6, appoint=2.0),
            vue((-.05, .30, .80), (0, 0, .03), 50, "_dedans2", lampe=(.45, .25, .6), w=1.6, appoint=2.0)]
    return obs, dict(vues=vues)


# ------------------------------------------------------------------ le revolver
def revolver_pieces():
    """Revolver nickelé à canon court, couché sur le flanc : le canon vers -y (l'âme sur x = 0), la crosse vers +x, le dessous à z = 0.

    Construit dans le plan de l'arme (X vers la bouche, Z vers le haut, Y l'épaisseur), puis couché. Aucune marque."""
    ni = nickel()
    noyer = vieux_bois("noyer", (.13, .06, .035), .05, 31, poli=True)
    noir = lib.matiere("royal_ame", teinte=(.008, .008, .008), rug=.6)
    DEBOUT = Matrix.Rotation(math.pi / 2, 4, "X")       # (x, y) du contour -> (X, Z) de l'arme
    zc, R, xa, xb = -.011, .0178, -.016, .020           # le barillet
    obs = [tube("canon", [(.019, 0, 0), (.071, 0, 0), (.073, 0, 0)], [.0086, .0086, .0078], ni, n=16)]
    obs.append(tube("ame", [(.0728, 0, 0), (.0733, 0, 0)], .0046, noir, n=12))
    obs.append(cube("bande", (.050, .0052, .004), (.045, 0, .0092), ni, biseau=.001))
    obs.append(prisme("guidon", [(.054, .010), (.070, .010), (.068, .0185), (.064, .0185)], .003, ni, .0005, 1, DEBOUT))
    obs.append(tube("baguette", [(.021, 0, -.0148), (.050, 0, -.0148), (.051, 0, -.0148), (.058, 0, -.0148)], [.0027, .0027, .0040, .0040], ni, n=10))
    obs.append(cube("console", (.022, .0085, .012), (.031, 0, -.0085), ni, biseau=.0015))
    # le barillet et ses six cannelures
    st = [(xa, R - .0045, 0), (xa, R - .001, 0), (xa + .001, R, 0), (xa + .010, R, 0), (xa + .015, R, 1), (xb - .001, R, 1), (xb, R - .001, 1), (xb, R - .0045, 0)]
    nb = 48
    verts, faces, uvs = [], [], []
    for i, (x, r, w) in enumerate(st):
        for k in range(nb + 1):
            th = math.tau * k / nb
            d = (th + math.pi / 6) % (math.pi / 3) - math.pi / 6
            rr = r - .0032 * w * float(lisse(abs(d), .21, .06))
            verts.append((x, rr * math.cos(th), zc + rr * math.sin(th)))
            uvs.append((k / nb * math.tau * R, x - xa))
    for i in range(len(st) - 1):
        for k in range(nb):
            q = i * (nb + 1) + k
            faces.append((q, q + 1, q + nb + 2, q + nb + 1))
    obs.append(au_metre(lib.objet("barillet", verts, faces, ni, uvs)))
    obs.append(tube("axe_barillet", [(xa, 0, zc), (xb, 0, zc)], R - .0040, ni, n=20))
    obs.append(tube("bouclier", [(xa - .0055, 0, zc + .004), (xa - .0010, 0, zc + .004)], [.0150, .0165], ni, n=20))
    # la carcasse, le chien, la détente et son pontet
    carcasse = [(.019, -.030), (.026, -.019), (.026, .012), (-.020, .012), (-.032, .009), (-.040, .000), (-.046, -.014), (-.058, -.040), (-.068, -.074), (-.070, -.086), (-.044, -.090), (-.036, -.066),
                (-.026, -.042), (-.018, -.030)]
    obs.append(prisme("carcasse", carcasse, .0145, ni, .002, 2, DEBOUT))
    obs.append(prisme("chien", [(-.034, .004), (-.036, .016), (-.050, .020), (-.052, .015), (-.043, .008), (-.044, -.004)], .008, ni, .0012, 1, DEBOUT))
    obs.append(aplatir(tube("pontet", lib.courbe([(-.018, 0, -.030), (-.014, 0, -.046), (-.002, 0, -.054), (.012, 0, -.052), (.020, 0, -.042), (.022, 0, -.028)], 16), .0024, ni, n=8), 1, 2.2))
    obs.append(aplatir(tube("detente", lib.courbe([(.000, 0, -.028), (.003, 0, -.038), (.001, 0, -.047)], 8), [.003, .003, .0029, .0028, .0027, .0025, .0022, .002], ni, n=8), 1, 1.5))
    obs.append(cube("verrou", (.012, .004, .008), (-.027, .0088, -.004), ni, biseau=.001))
    # la crosse de bois sombre, sans médaillon
    crosse = [(-.022, -.034), (-.034, -.018), (-.046, -.016), (-.052, -.022), (-.062, -.042), (-.072, -.076), (-.074, -.090), (-.066, -.095), (-.044, -.096), (-.038, -.090), (-.032, -.068),
              (-.024, -.046)]
    obs.append(prisme("crosse", crosse, .030, noyer, .007, 3, DEBOUT))
    for s in (1, -1):
        obs.append(tour("vis_crosse", [(.0032, 0), (.0026, .0008), (0, .001)], ni, 10, (-.050, s * .015, -.058), (-s * math.pi / 2, 0, 0)))
    COUCHE = Matrix(((0, 0, -1, 0), (-1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))        # X -> -y, Y -> +z, Z -> -x
    lib.transformer(obs, COUCHE)
    a, _b = bornes(obs)
    lib.transformer(obs, Matrix.Translation((0, 0, -float(a[2]))))
    return obs


def revolver():
    obs = revolver_pieces()
    a, b = bornes(obs)
    centrer(obs, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0))
    vues = [vue((.10, -.22, .26), (0, 0, .015), 55, "", lampe=(-.25, -.2, .22)), vue((.0, -.02, .36), (0, 0, .0), 55, "_haut", lampe=(-.3, -.15, .25)),
            vue((-.20, .12, .10), (0, 0, .015), 55, "_bas", lampe=(-.3, -.1, .3))]
    return obs, dict(vues=vues)


# ------------------------------------------------------------------ le gant de scène
def satin_noir():
    def f(P):
        n = len(P)
        c, s_ = math.cos(.4), math.sin(.4)
        R = np.stack([P[:, 0] * c + P[:, 1] * s_, -P[:, 0] * s_ + P[:, 1] * c, P[:, 2]], 1)
        pli = fbm(R * (9, 40, 1), 1, 221, 4)
        fin = lib.bruit(R * (1, 14, 1), 900, 222)
        C = T((.030, .029, .034), n) * (.7 + .6 * pli)[:, None] * (.85 + .3 * fin)[:, None]
        C = mel(C, (.075, .068, .060), lisse(fbm(P, 12, 223), .6, .8) * .30)
        return C, .44 + .20 * pli, .45 * (pli - .5) + .10 * (fin - .5)
    return peindre("satin_noir", .2, .2, 512, f, rug=.5, spec=.45)


# Le gant est plié en deux autour du revolver : la manche dessous, l'arme dedans, la main rabattue dessus, la crosse qui sort. Construit à plat
# (le pli vers -y, l'ouverture vers +y), puis tourné de GANT_LACET et couché sur la pente de la veste : il tient au creux du bras gauche.
GANT_LACET = -66.0
GANT_ARME = (.012, .036)                                # à plat : où passe l'âme du canon (x), où est le X = 0 de l'arme (y)


def pente_veste(x, y):
    """Ce que le devant du mort descend autour de plan.GANT_NOIR (relevé sur royal_corps._Buste) ; x, y depuis ce point."""
    X = np.asarray(x) + plan.GANT_NOIR[0]
    s, s0 = np.clip(-X, 0, None), -plan.GANT_NOIR[0]
    h = lambda q: -.05 * q - 1.55 * q ** 2 - 9.0 * np.clip(q - .11, 0, None) ** 2
    return h(s) - h(s0) - .16 * np.asarray(y)


def drap(nom, X, Y, D, H, base, mat, pas):
    """Nappe découpée par le champ de distance D (négatif dedans) : dessus à la hauteur H, bords rabattus jusqu'à `base`."""
    gy, gx = np.gradient(D, pas)
    k = np.hypot(gx, gy) + 1e-9
    proche = (D > 0) & (D < pas * 1.3)
    Xs, Ys = np.where(proche, X - D * gx / k, X), np.where(proche, Y - D * gy / k, Y)
    dedans = D < -1e-5
    ny, nx = X.shape
    faces = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            q = ((j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i))
            if all(dedans[a] or proche[a] for a in q) and any(dedans[a] for a in q):
                faces.append(q)
    aretes = {}
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1]):
            aretes[(a, b)] = 1
    bord = [(a, b) for a, b in aretes if (b, a) not in aretes]
    idx, verts, uvs = {}, [], []

    def som(p, bas=False):
        if (p, bas) not in idx:
            idx[(p, bas)] = len(verts)
            verts.append((Xs[p], Ys[p], base[p] if bas else H[p]))
            uvs.append((Xs[p] + (.004 if bas else 0), Ys[p]))
        return idx[(p, bas)]
    F = [tuple(som(p) for p in f) for f in faces]
    F += [(som(b), som(a), som(a, True), som(b, True)) for a, b in bord]
    return au_metre(lib.objet(nom, verts, F, mat, uvs))


def gant(plein):
    """Le gant noir de Ruby, plié. plein : le revolver est dedans, on voit sa forme sous le satin et sa crosse dehors ; sinon il est plat."""
    satin = satin_noir()
    pas = .0022
    xs, ys = np.arange(-.092, .096, pas), np.arange(-.105, .080, pas)
    X, Y = np.meshgrid(xs, ys)
    ny, nx = X.shape

    def sdf(parts):
        d = np.full(X.shape, 9.0)
        for (ax, ay), (bx, by), ra, rb in parts:
            dx, dy = bx - ax, by - ay
            t = np.clip(((X - ax) * dx + (Y - ay) * dy) / (dx * dx + dy * dy), 0, 1)
            e = np.hypot(X - ax - t * dx, Y - ay - t * dy) - (ra + (rb - ra) * t)
            h = np.clip(.5 + .5 * (d - e) / .004, 0, 1)     # les doigts se fondent dans la paume
            d = d * (1 - h) + e * h - .004 * h * (1 - h)
        return d

    def prof(d, w):
        return np.sqrt(np.clip(1 - (1 - np.clip(-d / w, 0, 1)) ** 2, 0, 1))

    def lisser(H, s):
        n = int(4 * s) + 2
        return flou(np.pad(H, n, mode="edge"), s)[n:-n, n:-n]

    def tendre(dur, tours, chute):
        H = dur.copy()
        for _ in range(tours):
            B = np.pad(H, 1, mode="edge")
            H = np.maximum(dur, (B[:-2, 1:-1] + B[2:, 1:-1] + B[1:-1, :-2] + B[1:-1, 2:]) / 4 - chute)
        return H
    P = P2(X, Y)

    def cassures(fx, fy, f, g):
        return ((1 - np.abs(2 * fbm(P * (fx, fy, 1), f, g, 3) - 1)) ** 3).reshape(X.shape)
    manche = np.maximum(sdf([((0, -.045), (.002, .20), .046, .045)]), Y - (.052 + .0025 * np.sin(X * 90) + .06 * X))
    main = sdf([((-.003, -.050), (-.004, -.022), .0405, .043), ((-.030, -.018), (-.041, .036), .0108, .0085), ((-.012, -.012), (-.020, .067), .0116, .0090),
                ((.010, -.012), (.014, .061), .0112, .0086), ((.030, -.020), (.041, .034), .0102, .0080), ((.028, -.060), (.058, -.012), .0140, .0105)])
    obs, rep = [], {}
    bosse = np.zeros(X.shape)
    if plein:
        arme = revolver_pieces()
        a, b = bornes(arme)                                 # couché sur l'autre flanc : la crosse vers -x
        lib.transformer(arme, Matrix.Translation((GANT_ARME[0], GANT_ARME[1], float(b[2]) + .0030)) @ Matrix.Rotation(math.pi, 4, "Y"))
        rep["revolver"] = True
        vs, fs = [], []
        for o in arme:
            k = len(vs)
            vs += [v.co.copy() for v in o.data.vertices]
            fs += [[k + i for i in p.vertices] for p in o.data.polygons]
        arbre = BVHTree.FromPolygons(vs, fs)
        for j in range(ny):
            for i in range(nx):
                p = arbre.ray_cast(V((X[j, i], Y[j, i], 1.0)), V((0, 0, -1)))[0]
                if p is not None:
                    bosse[j, i] = p.z
        obs += arme
    # la manche, dessous
    HA = (.0050 + .0050 * cassures(.6, 2.2, 13, 231) + .0020 * fbm(P, 40, 232, 3).reshape(X.shape)) * prof(manche, .007)
    if plein:
        dur = np.where(bosse > 0, bosse + .0022, 0) * (manche < -.001)
        dur = np.maximum(dur, lisser(dur, 1.1) * (dur > 0))
        T_ = tendre(dur, 220, .00055)
        T_ = np.maximum(lisser(T_, .9), dur) + .0016 * cassures(1.6, .8, 24, 233) * (T_ > .003)
        HA = np.maximum(HA, T_ * prof(manche, .012))
    obs.append(drap("manche", X, Y, manche, HA, np.full(X.shape, -.009), satin, pas))
    # la main, rabattue par-dessus : elle épouse ce qu'il y a dessous
    sous = np.where(manche < 0, HA, np.where(bosse > 0, bosse, 0))
    dur = sous
    sous = np.maximum(lisser(tendre(sous, 160, .00045), 2.6) + .0006, lisser(np.maximum(sous, tendre(sous, 6, .0005)), 1.0))
    dos = lisse(Y, .000, -.030)
    HB = sous + (.0052 + .0036 * cassures(.7, 2.0, 21, 234) * dos + .0016 * cassures(1.5, 1.5, 45, 235)) * prof(main, .0085) + .0006
    HB = np.where(main < 0, np.maximum(HB, dur + .0010), HB)
    obs.append(drap("main", X, Y, main, HB, np.where(manche < -.004, sous - .001, -.009), satin, pas))
    ourlet = [(x, .052 + .0025 * math.sin(x * 90) + .06 * x) for x in np.linspace(-.043, .046, 40)]
    j = lambda y: int(np.clip(round((y - ys[0]) / pas) - 1, 0, ny - 1))
    obs.append(tube("ourlet", [(x, y, float(HA[j(y), int(round((x - xs[0]) / pas))]) + .0002) for x, y in ourlet], .0017, satin, n=8))
    lib.transformer(obs, Matrix.Rotation(math.radians(GANT_LACET), 4, "Z"))
    for o in obs:                                           # il suit la pente de la veste
        for v in o.data.vertices:
            v.co.z += float(pente_veste(v.co.x, v.co.y))
        o.data.update()
    vues = [vue((-.02, -.16, .62), (0, 0, .0), 50, "", lampe=(-.45, -.15, .22), w=1.3), vue((.16, -.30, .28), (0, .0, .01), 55, "_cote", lampe=(-.25, .25, .30), w=1.2)]
    return obs, dict(vues=vues)


def tournevis():
    """Le tournevis en service, planté dans une vis de la plaque : la pointe à l'origine, le manche vers -y (dehors). 22 cm, manche de bois verni."""
    ac = nickel()
    manche = lib.matiere("royal_manche_rouge", teinte=(.075, .028, .02), rug=.42)
    laiton = lib.matiere("royal_virole", teinte=(.42, .30, .12), rug=.35, metal=1.0) if "metal" in lib.matiere.__code__.co_varnames else ac
    y = lambda *L: [(0, -a, 0) for a in L]
    obs = [tube("manche", y(.118, .122, .140, .165, .190, .208, .218, .221), [.0085, .0118, .0128, .0150, .0158, .0148, .0100, .0040], manche, n=20),
           tube("virole", y(.106, .108, .119, .121), [.0070, .0082, .0082, .0070], laiton, n=16),
           tube("tige", y(.012, .108), .0034, ac, n=12),
           aplatir(tube("pointe", y(0, .003, .014), [.0040, .0042, .0034], ac, n=12), 2, .32, 0.0)]
    return obs, dict(vues=[vue((.30, -.24, .16), (0, -.11, 0), 60, "")])


REGISTRE = {"SM_royal_tournevis": tournevis, "SM_royal_tombeau": tombeau, "SM_royal_plaque": plaque, "SM_royal_seau": lambda: seau(False), "SM_royal_seau_plein": lambda: seau(True),
            "SM_royal_gobelet": gobelet, "SM_royal_cahier": cahier, "SM_royal_ticket": ticket, "SM_royal_cercueil": cercueil, "SM_royal_couvercle": couvercle,
            "SM_royal_lampe": lampe, "SM_royal_caisse": caisse_outils, "SM_royal_revolver": revolver, "SM_royal_gant_noir": lambda: gant(True),
            "SM_royal_gant_vide": lambda: gant(False)}
for _k in range(1, plan.BRIQUES["bandes"] + 1):
    REGISTRE[f"SM_royal_briques_{_k}"] = lambda _k=_k: bande(_k)
