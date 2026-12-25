"""Détails vus de trop près : fil ciré cousu, mouches, larme, sang, matières communes."""
import math
import random

import numpy as np
from mathutils import Matrix, Vector

import lib


def fil_noir():
    return lib.matiere("fil_noir", teinte=(.008, .006, .005), rug=.34)


def fil_rougi():
    return lib.matiere("fil_rougi", teinte=(.035, .006, .004), rug=.28)


def couture_bouche(corps, n=7, rayon=.00075, serre=1.0, graine=0, jusqu_a=None, pendant=True, **k):
    """Points en croix à travers les lèvres. jusqu_a : ne coud que les n premiers points (bouche à demi cousue)."""
    rng = random.Random(graine)
    haut, bas = corps.levres(n, **k)
    paires = list(zip(haut, bas))[: jusqu_a or len(haut)]
    obs = []
    for i, ((a, na), (b, nb)) in enumerate(paires):
        fil = fil_noir()
        dx = Vector((.0024 * serre * (1 if i % 2 else -1) + rng.uniform(-.0006, .0006), 0, 0))
        for d in (dx, -dx * .7):
            p0 = a + d + na * .0001
            p1 = b - d + nb * .0001
            m = (p0 + p1) / 2 + (na + nb).normalized() * (.0022 + rng.uniform(-.0005, .0006))
            obs.append(lib.tube("point", lib.courbe([p0 - na * .002, p0 + na * .0007, m, p1 + nb * .0007, p1 - nb * .002], 14), rayon, fil, n=6))
        # le noeud
        obs.append(lib.patate("noeud", a + dx + na * .0009, (rayon * 2.1,) * 3, fil, graine + i, .5, 500, 2))
    # fil qui court d'un point à l'autre, tendu
    for i in range(len(paires) - 1):
        (a, na), (b, nb) = paires[i][i % 2], paires[i + 1][(i + 1) % 2]
        obs.append(lib.tube("tendu", lib.courbe([a + na * .0009, (a + b) / 2 + (na + nb) * .0011 + Vector((0, 0, rng.uniform(-.0008, .0008))), b + nb * .0009], 10), rayon * .8, fil_noir(), n=6))
    if pendant and paires:
        (a, na), _ = paires[-1][1], None
        p = a + na * .001
        pts = [p, p + Vector((.002, -.004, -.006)), p + Vector((.004, -.003, -.022)), p + Vector((.001, -.001, -.041)), p + Vector((.003, .001, -.055))]
        obs.append(lib.tube("bout", lib.courbe(pts, 24), rayon * .8, fil_noir(), n=6))
    return obs


def couture_tour(centre, axe, rayon, support=None, graine=0, tours=4, gros=.0016, mat=None):
    """Fil enroulé et passé à travers : autour d'un poignet (centre, axe de l'avant-bras) et dans son support."""
    rng = random.Random(graine)
    a = Vector(axe).normalized()
    u = a.orthogonal().normalized()
    v = a.cross(u)
    obs = []
    mat = mat or fil_noir()
    for t in range(tours):
        d = (t - (tours - 1) / 2) * .0085 + rng.uniform(-.002, .002)
        pts = []
        for i in range(29):
            an = i / 28 * math.tau
            pts.append(Vector(centre) + a * (d + rng.uniform(-.0012, .0012)) + (u * math.cos(an) + v * math.sin(an)) * rayon * rng.uniform(.97, 1.03))
        obs.append(lib.tube("tour", pts, gros, mat, n=6))
    return obs


def mouche(p, normale, cap=0.0, taille=1.0, nom="mouche"):
    """Une mouche posée en `p` sur une surface de normale `normale`."""
    n = Vector(normale).normalized()
    avant = Vector((math.cos(cap), 0, math.sin(cap)))
    avant = (avant - n * avant.dot(n))
    avant = avant.normalized() if avant.length > 1e-5 else n.orthogonal().normalized()
    cote = n.cross(avant)
    M = Matrix((avant, cote, n)).transposed().to_4x4()
    M.translation = Vector(p)
    noir = lib.matiere("mouche_noir", teinte=(.010, .011, .010), rug=.25, metal=.2)
    ventre = lib.matiere("mouche_ventre", teinte=(.022, .035, .028), rug=.16, metal=.65)
    oeil = lib.matiere("mouche_oeil", teinte=(.10, .012, .006), rug=.12)
    aile = lib.matiere("mouche_aile", teinte=(.20, .19, .17), rug=.12, genre="verre", alpha=.28)
    s = .001 * taille
    obs = [lib.patate("abdomen", (-2.6 * s, 0, 2.0 * s), (2.6 * s, 1.7 * s, 1.5 * s), ventre, 1, .18, 3, 3),
           lib.patate("thorax", (.6 * s, 0, 2.2 * s), (1.7 * s, 1.5 * s, 1.4 * s), noir, 2, .2, 3, 3),
           lib.patate("tete", (2.7 * s, 0, 2.0 * s), (.95 * s, 1.15 * s, .95 * s), noir, 3, .15, 3, 3)]
    for g in (1, -1):
        obs.append(lib.patate("oeilm", (3.0 * s, g * .75 * s, 2.2 * s), (.65 * s, .55 * s, .65 * s), oeil, 4, .05, 3, 3))
        w = [(.8, .5, 3.3), (-.4, 2.0, 3.7), (-3.4, 3.0, 3.5), (-6.0, 2.7, 3.2), (-6.2, 1.7, 3.2), (-3.0, .7, 3.4)]
        obs.append(lib.objet("aile", [(x * s, g * y * s, z * s) for x, y, z in w], [(0, 1, 2, 3, 4, 5) if g > 0 else (5, 4, 3, 2, 1, 0)], aile, lisser=False))
        for i, (x0, dx) in enumerate(((1.4, 2.6), (.5, .2), (-.4, -2.6))):
            pts = [(x0 * s, g * .9 * s, 1.6 * s), ((x0 + dx * .45) * s, g * 2.6 * s, 2.4 * s), ((x0 + dx * .8) * s, g * 3.4 * s, .9 * s), ((x0 + dx) * s, g * 3.9 * s, 0)]
            obs.append(lib.tube("patte", pts, [.18 * s, .15 * s, .1 * s, .07 * s], noir, n=4))
    lib.placer(obs, M)
    return obs


def sang(sombre=True):
    return lib.matiere("sang_fige" if sombre else "sang_frais", teinte=(.040, .0035, .0022) if sombre else (.085, .006, .004), rug=.30 if sombre else .07, spec=.6)


def flaque(centre, rayon, graine=0, z=.0015, mat=None, n=64, irregulier=.45):
    """Flaque au contour irrégulier, légèrement bombée."""
    c = Vector(centre)
    ang = np.linspace(0, math.tau, n, endpoint=False)
    P = np.stack([np.cos(ang), np.sin(ang), np.zeros(n)], 1)
    k = 1 + irregulier * (lib.fbm(P, 2.2, graine, 4) - .5) * 2.4
    verts = [c + Vector((0, 0, z * 1.6))]
    for f, h in ((.55, 1.5), (.88, 1.1), (1.0, .15)):
        for i in range(n):
            r = rayon * k[i] * f
            verts.append(c + Vector((math.cos(ang[i]) * r, math.sin(ang[i]) * r, z * h)))
    faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    for r in range(2):
        for i in range(n):
            a, b = 1 + r * n + i, 1 + r * n + (i + 1) % n
            faces.append((a, a + n, b + n, b))
    return lib.objet("flaque", verts, faces, mat or sang())


def coulure(p, longueur, rayon=.0022, graine=0, mat=None):
    """Filet qui descend depuis p."""
    rng = random.Random(graine)
    p = Vector(p)
    pts = [p]
    for i in range(1, 9):
        pts.append(p + Vector((rng.uniform(-.003, .003), rng.uniform(-.0015, .0015), -longueur * i / 8)))
    R = [rayon * (1 - .55 * i / 17) for i in range(18)]
    R[-2] = R[-1] = rayon * .9
    return lib.tube("coulure", lib.courbe(pts, 18), R, mat or sang(), n=6)
