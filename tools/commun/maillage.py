"""Pièces de maillage partagées par les ateliers (Garden District, route du fleuve). `B` est un bayou_lieux.Bois.
Ces fonctions tirent des nombres et ajoutent des faces dans un ordre précis : y toucher change les maillages de tous les ateliers."""
import math

import numpy as np


def facteur_photo(f):
    """Ce que M_BTexture applique à la teinte pour une photo en gris=1 : lerp(.5, 1.45, luminance linéaire moyenne). Sous Blender."""
    import bpy
    im = bpy.data.images.load(str(f), check_existing=False)
    im.scale(64, 64)
    a = np.array(im.pixels[:], np.float32).reshape(-1, 4)[:, :3]
    bpy.data.images.remove(im)
    a = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
    return .5 + .95 * float((a @ np.array((.35, .5, .15), np.float32)).mean())


def monde(B, a, b, mat):
    """Boîte à UV en mètres projetées selon la face : les textures gardent leur échelle sur les murs, les sols et les toits."""
    x0, y0, z0 = a
    x1, y1, z1 = b
    F = (([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], 0, 2), ([(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)], 0, 2),
         ([(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], 1, 2), ([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], 1, 2),
         ([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], 0, 1), ([(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)], 0, 1))
    for V, u, v in F:
        B.faces(V, [(0, 1, 2, 3)], [[(p[u], p[v]) for p in V]], mat)


def troue(a0, a1, z0, z1, trous):
    """Découpe un mur [a0,a1] x [z0,z1] en rectangles autour des trous (centre, largeur, bas, haut)."""
    coupes = sorted({a0, a1, *[v for c, w, _, _ in trous for v in (c - w / 2, c + w / 2) if a0 < v < a1]})
    for u, v in zip(coupes[:-1], coupes[1:]):
        m, z = (u + v) / 2, z0
        for zb, zt in sorted((zb, zt) for c, w, zb, zt in trous if abs(m - c) < w / 2):
            if zb > z + .005:
                yield u, v, z, min(zb, z1)
            z = max(z, zt)
        if z1 > z + .005:
            yield u, v, z, z1


def feuillage(B, g, centre, rayons, n, mats, taille):
    """n feuilles (losanges) tirées dans un ellipsoïde, matière prise au hasard dans `mats`, longueur dans `taille`."""
    for _ in range(n):
        while True:
            q = np.array([g.uniform(-1, 1) for _ in range(3)])
            if q @ q <= 1:
                break
        p = np.asarray(centre, float) + q * rayons
        a, l = g.uniform(0, 6.283), g.uniform(*taille)
        u, v = np.array([math.cos(a), math.sin(a), g.uniform(-.8, .8)]) * l, np.array([-math.sin(a), math.cos(a), g.uniform(-.8, .8)]) * l * .42
        B.faces([p, p + u * .5 + v, p + u, p + u * .5 - v], [(0, 1, 2, 3)], [((0, .5), (.5, 1), (1, .5), (.5, 0))], g.choice(mats))
