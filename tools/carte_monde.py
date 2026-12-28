"""Géographie de la grande carte : un vrai champ de hauteurs (crêtes, vallées, érosion), rivières qui descendent,
lacs, mer, milieux fondus, routes et voie ferrée qui suivent le terrain, bâti et végétation.

    python tools/carte_monde.py                  écrit out/carte/monde.npz et out/carte/monde.json
    python tools/carte_monde.py --apercu x.png   et un aperçu ombré rapide (sans Blender)
    python tools/carte_monde.py --sortie <dossier>   essai : écrit ailleurs, out/carte reste en place

Repère : mètres, x vers l'est, y vers le nord, z vers le haut, mer à 0. Suite : tools/carte_rendu.py (Blender),
puis tools/carte_habillage.py (noms, cartouche, légende). Graines fixes : même carte à chaque fois.
"""
import heapq
import json
import math
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

sys.path.insert(0, str(Path(__file__).resolve().parent))
from carte_bruit import cretes, fbm, lisse  # noqa: E402
import carte_sud  # noqa: E402
import carte_sentiers  # noqa: E402
import carte_iles
import carte_relief
import carte_villages  # noqa: E402
from carte_blocs import ZONE_DE  # noqa: E402
from commun import donnees  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
SORTIE = Path(sys.argv[sys.argv.index("--sortie") + 1]) if "--sortie" in sys.argv else RACINE / "out" / "carte"

X0, X1, Y0, Y1 = -8300.0, 8500.0, -6900.0, 7400.0
PAS = 6.4                                              # mètres par case
NX, NY = int((X1 - X0) / PAS) + 1, int((Y1 - Y0) / PAS) + 1
RNG = np.random.default_rng(26121984)
T0 = time.time()


def note(s):
    print("[%5.1f s] %s" % (time.time() - T0, s), flush=True)


xs = (X0 + np.arange(NX, dtype=np.float32) * PAS)
ys = (Y0 + np.arange(NY, dtype=np.float32) * PAS)       # ligne 0 = sud
X, Y = np.meshgrid(xs, ys)


def km(pts):
    return [(x * 1000.0, y * 1000.0) for x, y in pts]


def ij(x, y):
    return (int(round((y - Y0) / PAS)), int(round((x - X0) / PAS)))


def masque_poly(poly):
    im = Image.new("1", (NX, NY), 0)
    ImageDraw.Draw(im).polygon([((x - X0) / PAS, (y - Y0) / PAS) for x, y in poly], fill=1)
    return np.array(im, dtype=bool)


def catmull(pts, pas=20.0):
    """Courbe lisse passant par les points, échantillonnée tous les « pas » mètres."""
    p = np.array([pts[0]] + list(pts) + [pts[-1]], np.float64)
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        n = max(2, int(np.linalg.norm(p2 - p1) / pas))
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                          + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    out.append(p[-2][None])
    return np.concatenate(out)


def meandre(c, amp, long_onde, graine):
    """Ajoute des méandres à une ligne échantillonnée (extrémités fixes)."""
    d = np.gradient(c, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    dec = fbm(s.astype(np.float32), np.full(len(s), 17.0 * graine, np.float32), long_onde, 3, 0.55, graine) * amp * 2.2
    dec *= np.clip(np.minimum(s, s[-1] - s) / 250.0, 0, 1)
    return c + np.stack([-d[:, 1], d[:, 0]], axis=1) * dec[:, None]


def champ_ligne(c, rayon_max):
    """Distance à une ligne et abscisse du point le plus proche (inf au-delà de rayon_max)."""
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    dist = np.full((NY, NX), np.inf, np.float32)
    absc = np.zeros((NY, NX), np.float32)
    marge = rayon_max + 30
    j0 = max(0, int((c[:, 0].min() - marge - X0) / PAS))
    j1 = min(NX, int((c[:, 0].max() + marge - X0) / PAS) + 2)
    i0 = max(0, int((c[:, 1].min() - marge - Y0) / PAS))
    i1 = min(NY, int((c[:, 1].max() + marge - Y0) / PAS) + 2)
    if j1 <= j0 or i1 <= i0:
        return dist, absc
    pris = np.zeros((i1 - i0, j1 - j0), bool)
    val = np.zeros((i1 - i0, j1 - j0), np.float32)
    # échantillons serrés
    n = max(2, int(s[-1] / (PAS * 0.6)))
    sf = np.linspace(0, s[-1], n)
    px = np.interp(sf, s, c[:, 0])
    py = np.interp(sf, s, c[:, 1])
    jj = np.round((px - X0) / PAS).astype(int) - j0
    ii = np.round((py - Y0) / PAS).astype(int) - i0
    ok = (ii >= 0) & (ii < i1 - i0) & (jj >= 0) & (jj < j1 - j0)
    pris[ii[ok], jj[ok]] = True
    val[ii[ok], jj[ok]] = sf[ok]
    d, (ni, nj) = ndi.distance_transform_edt(~pris, return_indices=True)
    d = (d * PAS).astype(np.float32)
    d[d > rayon_max] = np.inf
    dist[i0:i1, j0:j1] = d
    absc[i0:i1, j0:j1] = val[ni, nj]
    return dist, absc


def ellipse_n(cx, cy, rx, ry, ang=0.0, bruit=None):
    """Distance normalisée à une ellipse (1 sur le bord), coordonnées en mètres."""
    wx, wy = (X, Y) if bruit is None else bruit
    ca, sa = math.cos(ang), math.sin(ang)
    u = (wx - cx) * ca + (wy - cy) * sa
    v = -(wx - cx) * sa + (wy - cy) * ca
    return np.sqrt((u / rx) ** 2 + (v / ry) ** 2)


note("grille %d x %d" % (NX, NY))
# coordonnées tordues : côtes et frontières naturelles
WX = X + fbm(X, Y, 1500, 5, 0.55, 1) * 330 + fbm(X, Y, 260, 3, 0.5, 2) * 70
WY = Y + fbm(X, Y, 1500, 5, 0.55, 4) * 330 + fbm(X, Y, 260, 3, 0.5, 5) * 70


def tordu(m):
    i = np.clip(((WY - Y0) / PAS).astype(np.int32), 0, NY - 1)
    j = np.clip(((WX - X0) / PAS).astype(np.int32), 0, NX - 1)
    return m[i, j]


# ------------------------------------------------------------------ 1. contour
CONTINENT = km([
    (-7.55, 2.55), (-7.05, 3.55), (-6.35, 4.55), (-5.3, 5.55), (-4.1, 6.05), (-3.1, 6.6), (-1.9, 6.45), (-0.7, 6.9),
    (0.7, 6.65), (1.9, 6.85), (3.1, 6.3), (4.4, 6.2), (5.2, 5.55), (6.3, 4.95), (6.85, 4.05), (7.95, 2.95),
    (7.6, 2.55),
    (7.35, 1.9), (7.55, 1.1), (7.05, .9), (7.55, .8), (8.15, .74), (8.36, .48), (8.15, .2), (7.5, .2), (6.95, .0),
    (6.45, -.04), (5.7, 0.15), (5.45, -0.35), (5.9, -0.75), (6.5, -0.8),
    (7.05, -1.35), (7.75, -1.75), (7.6, -2.1), (6.85, -1.95), (6.3, -2.25), (5.75, -2.2), (5.35, -2.75), (5.3, -3.45),
    (5.1, -4.1), (4.6, -4.55),
    (3.0, -4.9), (1.0, -4.6), (-1.0, -4.9), (-3.0, -4.85), (-4.4, -4.6),
    (-5.0, -3.7), (-5.5, -3.0), (-5.15, -2.35), (-5.75, -1.95), (-5.35, -1.35), (-4.75, -1.05), (-5.3, -0.85),
    (-6.15, -1.05), (-7.05, -0.45), (-7.3, 0.45), (-6.65, 0.85), (-6.9, 1.35), (-6.1, 1.55), (-5.55, 1.75),
    (-6.05, 2.05), (-6.85, 2.05)])

# le Mississippi : ligne médiane, en croissant le long de la ville
FLEUVE_PTS = km([(8.9, -5.75), (7.4, -5.3), (6.0, -4.7), (4.9, -4.2), (4.0, -3.98), (3.3, -4.38), (2.5, -4.74),
                 (1.7, -4.44), (0.95, -3.84), (0.1, -3.9), (-0.9, -4.36), (-2.0, -4.25), (-3.1, -4.38), (-4.2, -4.28),
                 (-5.0, -4.55)])
FLEUVE = catmull(FLEUVE_PTS, 20)
FDEMI = 300.0                                          # demi-largeur du fleuve
dfl, sfl = champ_ligne(FLEUVE, 1600)
lfl = fbm(X, Y, 900, 3, 0.5, 7) * 45
terre = tordu(masque_poly(CONTINENT))
terre &= ~(dfl < FDEMI + lfl)
# rive d'en face : bande basse et marécageuse, brisée en îles vers l'ouest, puis le golfe
cote_sud = np.interp(X, FLEUVE[::-1, 0], FLEUVE[::-1, 1])
large = 620 + fbm(X, Y, 1100, 3, 0.5, 8) * 420
rive = (Y < cote_sud - FDEMI + 30) & (dfl > FDEMI + lfl) & (Y > cote_sud - FDEMI - large) & (X > -3400)
rive &= fbm(X, Y, 650, 4, 0.55, 9) > lisse(-3400, 500, X) * -0.75 + 0.05
rive &= fbm(X, Y, 420, 4, 0.55, 10) > lisse(6200, 7900, X) * 1.3 - 0.75
rive = tordu(rive) & (dfl > FDEMI * 0.9) & (X < 7900)
terre |= rive

# delta en patte d'oie
DELTA_BRAS = [
    km([(-4.2, -4.27), (-5.0, -4.55), (-5.75, -4.6), (-6.45, -4.75), (-7.35, -4.55)]),
    km([(-5.0, -4.55), (-5.35, -5.05), (-5.65, -5.5), (-6.35, -6.0)]),
    km([(-4.55, -4.38), (-4.55, -4.95), (-4.85, -5.55), (-4.65, -6.25)]),
    km([(-5.0, -4.55), (-5.5, -4.2), (-6.0, -3.75), (-6.75, -3.55)]),
    km([(-5.75, -4.6), (-6.25, -5.15), (-7.05, -5.35)]),
]
terre_delta = ellipse_n(-4400, -3950, 1150, 800, bruit=(WX, WY)) < 1.0
# le fleuve garde son lit jusqu'au delta, puis se resserre avant de se diviser
chenaux = (dfl < np.interp(X, [-4900, -4200, -3200], [0.22 * FDEMI, 0.62 * FDEMI, FDEMI + 60]) + lfl * 0.6) & (X < -2900)
for k, br in enumerate(DELTA_BRAS):
    c = meandre(catmull(br, 20), 110, 700, 20 + k)
    d, s = champ_ligne(c, 500)
    lg = max(s.max(), 1.0)
    w = 300 - 225 * np.clip(s / lg, 0, 1) + fbm(X, Y, 320, 3, 0.55, 30 + k) * 120
    terre_delta |= d < w
    chenaux |= d < 62 - 38 * np.clip(s / lg, 0, 1)
dec = ellipse_n(-5600, -4500, 2500, 1900) < 1.0
terre |= terre_delta
terre &= ~chenaux
lagunes = dec & (fbm(WX, WY, 430, 4, 0.55, 33) > 0.22) & terre_delta
terre &= ~lagunes

# îles et archipels
ILES = [(-6.75, -1.55, .28, .18), (-7.25, -2.15, .2, .26), (-6.5, -2.45, .14, .1), (-7.5, -1.2, .12, .09),
        (-6.2, -1.95, .09, .07), (-7.7, -2.8, .1, .08), (-6.95, -3.05, .17, .11),
        (7.95, 1.55, .17, .3), (8.05, .65, .12, .1), (7.75, 0.2, .08, .08), (8.0, 2.05, .1, .08),
        (7.5, -2.75, .34, .13), (6.75, -3.15, .26, .1), (8.1, -2.45, .1, .09), (6.2, -3.6, .1, .06),
        (-7.75, 1.7, .2, .14), (-7.9, 0.95, .09, .09), (7.6, 4.45, .16, .22), (6.85, 5.75, .13, .16)]
iles = np.zeros((NY, NX), bool)
WXi = WX + fbm(X, Y, 180, 3, 0.55, 12) * 90
for cx, cy, rx, ry in ILES:
    iles |= ellipse_n(cx * 1000, cy * 1000, rx * 1000, ry * 1000, bruit=(WXi, WY)) < 1.0
del WXi
terre |= iles
note("contour")

# fjords (découpés dans la côte nord-est)
FJORDS = [
    (km([(8.4, 2.35), (7.25, 2.45), (6.4, 2.2), (5.6, 2.55), (4.85, 2.45), (4.2, 2.9)]), 265),
    (km([(5.6, 2.55), (5.15, 3.15), (5.3, 3.75)]), 175),
    (km([(8.1, 3.55), (6.9, 3.5), (6.15, 3.85), (5.65, 3.6), (5.0, 4.15), (4.55, 4.75)]), 225),
    (km([(8.4, 1.35), (7.2, 1.45), (6.55, 1.2), (5.85, 1.55), (5.1, 1.45)]), 205),
    (km([(6.55, 1.2), (6.3, 0.75), (5.7, 0.75)]), 125),
]
FJ = []
dfj = np.full((NY, NX), np.inf, np.float32)
for k, (pts, w) in enumerate(FJORDS):
    c = meandre(catmull(pts, 20), 130, 800, 40 + k)
    d, s = champ_ligne(c, 1400)
    lg = np.linalg.norm(np.diff(c, axis=0), axis=1).sum()
    wl = w * (1.15 - 0.6 * np.clip(s / lg, 0, 1)) * (1 + 0.35 * fbm(X, Y, 500, 3, 0.5, 44 + k))
    dfj = np.minimum(dfj, np.where(np.isfinite(d), d - wl, np.inf))
    FJ.append(c)

# ------------------------------------------------------------------ 2. relief
CTRL = [  # x, y, altitude, portée (km)
    (2.5, -3.55, 4, .55), (3.6, -3.4, 3, .5), (0.9, -3.3, 5, .5), (-0.8, -3.3, 6, .6), (-2.6, -3.3, 8, .7),
    (1.0, -2.6, 5, .6), (-4.6, -4.3, 2, .8), (2.8, -1.6, 2, .8), (1.4, -1.5, 5, .6), (4.4, -1.4, 4, .65),
    (-2.3, -1.4, 34, .85), (-3.7, -2.3, 14, .8), (-1.0, -2.2, 16, .7), (3.3, 0.6, 42, .85), (5.6, 0.2, 30, .5),
    (6.4, -1.4, 10, .6), (-0.45, 0.45, 82, .65), (1.3, 0.6, 70, .55), (-2.0, 0.2, 100, .55),
    (0.9, 2.3, 320, .65), (-0.2, 2.55, 390, .55), (2.1, 2.7, 340, .65), (2.3, 1.7, 160, .55),
    (-1.3, 1.35, 265, .55), (-2.7, 2.0, 230, .65), (-4.6, 2.8, 170, .95), (-6.4, 2.6, 130, .6),
    (-4.7, 0.3, 96, .95), (-3.2, 0.2, 100, .6), (-3.6, -0.9, 60, .6),
    (5.2, 2.6, 190, .9), (5.6, 4.0, 290, .8), (3.6, 3.6, 560, .8), (-0.1, 4.3, 760, .85), (-2.4, 4.3, 620, .75),
    (1.9, 4.4, 660, .7), (-4.4, 4.4, 420, .7),
]
num = np.zeros((NY, NX), np.float32)
den = np.full((NY, NX), 1e-9, np.float32)
for cx, cy, h, p in CTRL:
    w = np.exp(-((WX - cx * 1000) ** 2 + (WY - cy * 1000) ** 2) / (2 * (p * 620) ** 2)).astype(np.float32)
    num += w * h
    den += w
fond = np.where(den > 1e-6, num / den, 3.0).astype(np.float32)
del num, den

# distance à la côte (positive sur terre), avant fjords
dist_cote = (ndi.distance_transform_edt(terre) * PAS).astype(np.float32)
dist_mer = (ndi.distance_transform_edt(~terre) * PAS).astype(np.float32)

# caractère de la côte : 0 plage douce, 1 falaise
falaise = np.zeros((NY, NX), np.float32)
for cx, cy, r, v in [(-7.0, 0.6, 1.3, 1.0), (-6.8, 2.6, 1.3, 1.0), (-6.0, 4.6, 1.8, 1.0), (-3.0, 6.3, 2.2, 1.0),
                     (0.5, 6.6, 2.4, 1.0), (3.6, 6.2, 2.2, 1.0), (6.4, 4.4, 1.8, 1.0), (7.1, 2.3, 1.7, 1.0),
                     (6.8, 0.9, 1.0, 0.6), (7.6, .48, 1.05, 1.0), (7.4, -1.8, 0.7, 0.45), (-5.8, -1.3, 0.8, 0.35)]:
    falaise = np.maximum(falaise, v * np.exp(-(((X - cx * 1000) ** 2 + (Y - cy * 1000) ** 2) / (r * 800) ** 2) ** 2))
rampe = 650 * (1 - falaise) + 55 * falaise
h = fond * (lisse(0, 1, dist_cote / rampe) * 0.92 + 0.08)
h = np.where(terre, h + 0.8 + 3.0 * lisse(0, 260, dist_cote), 0).astype(np.float32)

# collines
collines = lisse(8, 60, fond)
h += terre * (fbm(WX, WY, 1100, 5, 0.5, 50) * (2.5 + 34 * collines) + fbm(X, Y, 240, 4, 0.5, 51) * (0.6 + 7 * collines))
h += terre * collines * (cretes(WX, WY, 900, 5, 52) - 0.35) * np.clip(fond * 0.28, 0, 95)

# la grande muraille du nord : arête, sommets et contreforts
ARETE = km([(-7.6, 2.55), (-6.6, 3.65), (-5.55, 4.6), (-4.1, 5.15), (-2.7, 5.65), (-1.4, 5.45), (0.0, 5.8),
            (1.5, 5.5), (2.9, 5.6), (4.1, 5.1), (5.3, 4.95), (6.2, 4.2), (6.9, 3.6), (7.75, 2.85)])
ARETE_C = meandre(catmull(ARETE, 25), 150, 900, 60)
dar, sar = champ_ligne(ARETE_C, 2600)
dar = np.where(np.isfinite(dar), dar, 5000).astype(np.float32)
lar = np.linalg.norm(np.diff(ARETE_C, axis=0), axis=1).sum()
u = sar / lar
haut_arete = np.interp(u, [0, .06, .2, .36, .5, .64, .8, .93, 1], [330, 900, 1450, 1650, 1900, 1550, 1100, 650, 300])
haut_arete = haut_arete * (1 + 0.22 * fbm(X, Y, 1400, 3, 0.5, 61) + 0.16 * np.sin(u * 61))
rid = cretes(WX, WY, 1500, 7, 62, 1.45)
dw = dar * (1 + 0.45 * fbm(WX, WY, 800, 4, 0.55, 63))
muraille = haut_arete * np.exp(-(np.abs(dw) / 1080.0) ** 1.35) * (0.6 + 0.66 * rid)
contre = 430 * np.exp(-(dw / 1650.0) ** 2) * cretes(WX, WY, 750, 6, 64, 1.6)
plonge = lisse(0, 1, dist_cote / (90 + 260 * (1 - falaise)))
h = np.where(terre, np.maximum(h, (muraille + contre * lisse(150, 900, fond)) * plonge + h * 0.25), 0)

# sommets nommés
SOMMETS = [(-0.75, 5.05, 2350, 1.15, "White Tooth"), (-3.55, 5.3, 1950, .95, "Three Sisters"),
           (-3.1, 5.5, 1750, .7, ""), (-4.0, 5.05, 1650, .65, ""), (2.35, 5.15, 2050, 1.05, "Crow Needle"),
           (4.6, 4.75, 1500, .8, ""), (-5.6, 4.35, 1300, .75, "The Big Watchman"), (1.0, 5.75, 1750, .75, ""),
           (-2.0, 5.55, 1700, .75, ""), (6.45, 4.3, 900, .55, "")]
for k, (cx, cy, hs, r, _n) in enumerate(SOMMETS):
    cx, cy, r = cx * 1000, cy * 1000, r * 1000
    ux, uy = X - cx + fbm(X, Y, 500, 4, 0.55, 70) * 150, Y - cy + fbm(X, Y, 500, 4, 0.55, 71) * 150
    dd = np.hypot(ux, uy)
    ang = np.arctan2(uy, ux)
    n_ar = 3 + (k % 3)
    aretes = 1 + 0.34 * np.abs(np.sin(ang * n_ar / 2 + k)) ** 0.6 - 0.2
    cone = hs * np.clip(1 - dd / (r * aretes * 1.42), 0, 1) ** 1.45
    cone *= 0.9 + 0.2 * cretes(X, Y, 420, 4, 72 + k, 1.6)
    h = np.where(terre & (cone > h), cone, h)

# massifs secondaires : (cx, cy, rx, ry, amplitude, échelle)
for k, (cx, cy, rx, ry, amp, ech) in enumerate([
        (5.4, 3.0, 2.0, 1.9, 320, 750), (6.2, 0.9, 1.3, 0.9, 150, 500), (0.4, 2.9, 2.6, 1.0, 190, 700),
        (-4.6, 3.1, 2.1, 1.4, 210, 750), (-6.3, 2.5, 1.0, .8, 180, 500), (-2.4, 3.6, 1.8, 1.1, 360, 700),
        (2.6, 3.5, 1.6, 1.1, 330, 650)]):
    m = lisse(1.25, 0.35, ellipse_n(cx * 1000, cy * 1000, rx * 1000, ry * 1000, bruit=(WX, WY)))
    h += terre * m * amp * np.clip(cretes(WX, WY, ech, 6, 80 + k, 1.7) - 0.18, 0, 1) * lisse(0, 300, dist_cote)
# crête côtière à l'ouest des terres rouges (elle arrête la pluie) et épine du cap de l'est
CRETE_O = catmull(km([(-6.35, -1.05), (-6.6, -.45), (-6.74, .3), (-6.52, .95), (-6.15, 1.45), (-5.6, 1.95)]), 25)
CAP_E = catmull(km([(5.85, .45), (6.7, .42), (7.5, .5), (8.22, .47)]), 25)


def crete_basse(ligne, hauteurs, sigma, graine):
    d_, s_ = champ_ligne(ligne, sigma * 3)
    lg = np.linalg.norm(np.diff(ligne, axis=0), axis=1).sum()
    d_ = np.where(np.isfinite(d_), d_, sigma * 9)
    ht = np.interp(s_ / lg, np.linspace(0, 1, len(hauteurs)), hauteurs)
    dd = d_ * (1 + 0.35 * fbm(WX, WY, 420, 4, 0.55, graine))
    return (ht * np.exp(-(dd / sigma) ** 2) * (0.6 + 0.65 * cretes(WX, WY, 380, 5, graine + 1, 1.5))).astype(np.float32)


h = np.maximum(h, terre * crete_basse(CRETE_O, [150, 330, 430, 390, 360, 300], 340, 86) * lisse(0, 1, dist_cote / 120))
h = np.maximum(h, terre * crete_basse(CAP_E, [190, 230, 170, 120], 250, 88) * lisse(0, 1, dist_cote / 60))
h = h.astype(np.float32)
note("relief brut")

# ------------------------------------------------------------------ 3. érosion (puissance de l'eau et éboulis)
FAC = 3
ch = h[::FAC, ::FAC].copy()
cterre = terre[::FAC, ::FAC]
cny, cnx = ch.shape
CP = PAS * FAC
VOIS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def remplir(z, mer):
    """Comble les cuvettes (inondation par priorité) pour que l'eau s'écoule toujours."""
    ny, nx = z.shape
    zz = z.ravel().tolist()
    vu = bytearray(ny * nx)
    tas = []
    bord = mer.copy()
    bord[0, :] = bord[-1, :] = bord[:, 0] = bord[:, -1] = True
    cote = bord & ndi.binary_dilation(~bord)
    for i in np.flatnonzero(bord.ravel()).tolist():
        vu[i] = 1
    for i in np.flatnonzero(cote.ravel()).tolist():
        tas.append((zz[i], i))
    heapq.heapify(tas)
    push, pop = heapq.heappush, heapq.heappop
    deltas = [di * nx + dj for di, dj in VOIS]
    n = ny * nx
    while tas:
        v, i = pop(tas)
        for d in deltas:
            j = i + d
            if 0 <= j < n and not vu[j]:
                vu[j] = 1
                if zz[j] <= v:
                    zz[j] = v + 0.02
                push(tas, (zz[j], j))
    return np.array(zz, np.float32).reshape(ny, nx)


def ecoulement(z):
    """Receveur de chaque case (D8), distance, et cases rangées par profondeur dans l'arbre."""
    ny, nx = z.shape
    idx = np.arange(ny * nx, dtype=np.int64).reshape(ny, nx)
    meilleur = np.zeros((ny, nx), np.float32)
    rec = idx.copy()
    dist = np.ones((ny, nx), np.float32) * CP
    zp = np.pad(z, 1, mode="edge")
    ip = np.pad(idx, 1, mode="edge")
    for di, dj in VOIS:
        L = CP * math.hypot(di, dj)
        pente = (z - zp[1 + di:1 + di + ny, 1 + dj:1 + dj + nx]) / L
        m = pente > meilleur
        meilleur[m] = pente[m]
        rec[m] = ip[1 + di:1 + di + ny, 1 + dj:1 + dj + nx][m]
        dist[m] = L
    rec = rec.ravel()
    soi = np.arange(ny * nx)
    prof = (rec != soi).astype(np.int32)
    p = rec.copy()
    while True:
        q = p[p]
        prof = prof + prof[p]
        if np.array_equal(q, p):
            break
        p = q
    ordre = np.argsort(prof, kind="stable")
    bornes = np.searchsorted(prof[ordre], np.arange(prof.max() + 2))
    return rec, dist.ravel(), ordre, bornes


def aire_drainee(rec, ordre, bornes):
    A = np.full(rec.size, CP * CP, np.float64)
    for lv in range(len(bornes) - 2, 0, -1):
        idx = ordre[bornes[lv]:bornes[lv + 1]]
        np.add.at(A, rec[idx], A[idx])
    return A


def eboulis(z, talus, pas, n, masque=None, frac=0.12):
    for _ in range(n):
        zp = np.pad(z, 1, mode="edge")
        dz = np.zeros_like(z)
        ny, nx = z.shape
        for di, dj in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            d = z - zp[1 + di:1 + di + ny, 1 + dj:1 + dj + nx]
            dz -= np.clip(d - talus * pas, 0, None) * frac
            dz += np.clip(-d - talus * pas, 0, None) * frac
        z = z + (dz if masque is None else dz * masque)
    return z


force = (lisse(12, 260, ch) * cterre).ravel()
ch0 = ch.copy()
pluie = (1.0 + 0.6 * fbm(X[::FAC, ::FAC], Y[::FAC, ::FAC], 500, 3, 0.5, 90)).ravel()
rec = None
for it in range(44):
    if it % 3 == 0:
        plein = remplir(ch, ~cterre)
        rec, dist, ordre, bornes = ecoulement(plein)
        A = aire_drainee(rec, ordre, bornes)
        f = (0.015 * np.sqrt(A * pluie) / dist * force).astype(np.float32)
    z = ch.ravel()
    for lv in range(1, len(bornes) - 1):
        idx = ordre[bornes[lv]:bornes[lv + 1]]
        r = rec[idx]
        neuf = (z[idx] + f[idx] * z[r]) / (1 + f[idx])
        z[idx] = np.where(z[r] < z[idx], neuf, z[idx])
    ch = z.reshape(cny, cnx)
    ch = eboulis(ch, 1.15, CP, 2, cterre)
    if it % 10 == 9:
        note("érosion %d" % (it + 1))
# on remonte les crêtes pour garder la hauteur voulue
gain = np.clip(ndi.gaussian_filter(ch0, 18) / np.maximum(ndi.gaussian_filter(ch, 18), 1.0), 1.0, 1.45)
ch = np.where(cterre, ch * gain, ch0).astype(np.float32)
ero = ndi.zoom(ch - ch0, (NY / cny, NX / cnx), order=3)
h = np.where(terre, np.maximum(h + ero, 0.7), 0).astype(np.float32)
del ero
# détail fin là où la pente est forte
gy, gx = np.gradient(h, PAS)
pente = np.hypot(gx, gy).astype(np.float32)
rude = lisse(0.18, 0.8, pente)
h += terre * rude * ((cretes(WX, WY, 190, 4, 95, 1.4) - 0.45) * 22 + fbm(X, Y, 55, 3, 0.55, 96) * 5)
h = eboulis(h, 1.5, PAS, 3, terre)
h = np.where(terre, np.maximum(h, 0.6), 0).astype(np.float32)
note("érosion")

# ------------------------------------------------------------------ 4. terres rouges : mesas et buttes
dr_ = (ellipse_n(-4550, 170, 1750, 1300, bruit=(WX, WY)) - 1.0) * 1508 + fbm(X, Y, 300, 4, 0.55, 113) * 170
x_crete = np.interp(Y, CRETE_O[:, 1], CRETE_O[:, 0])
dans_crete = (lisse(-1800, -1150, Y) * lisse(2700, 2050, Y) * (X < -3500)).astype(np.float32)
abri = 1 - dans_crete * (1 - lisse(-60, 420, X - x_crete + fbm(X, Y, 200, 3, 0.55, 114) * 110))
m_rouge = (lisse(330, -330, dr_) * abri).astype(np.float32)
m_sec = (lisse(1350, 650, dr_) * abri).astype(np.float32)                    # ceinture sèche, 700 m de plus
m_mouille = (dans_crete * lisse(140, -300, X - x_crete) * lisse(-1700, -1200, Y)).astype(np.float32)  # côté océan
nm = fbm(WX, WY, 900, 4, 0.5, 100)
lav = 1 - np.abs(fbm(WX, WY, 750, 4, 0.5, 101))          # ravines sèches
plat = 62 + fbm(X, Y, 600, 3, 0.5, 102) * 14 - lisse(0.9, 0.99, lav) * 30
mesa = plat + lisse(0.15, 0.19, nm) * 105 + lisse(0.34, 0.365, nm) * 75 + lisse(0.08, 0.15, nm) * 16
BUTTES = [(-5.7, 0.72, 120, 215), (-5.55, 0.95, 70, 170), (-5.75, 0.15, 90, 190), (-4.0, 0.95, 140, 200),
          (-3.75, 0.55, 60, 150), (-5.15, -0.55, 100, 180), (-4.35, -0.35, 55, 135), (-5.85, -0.3, 60, 140),
          (-4.6, 1.15, 80, 185)]
for k, (bx, by, r, hb) in enumerate(BUTTES):
    dd = np.hypot(X - bx * 1000, Y - by * 1000) * (1 + 0.28 * fbm(X, Y, 190, 3, 0.55, 103 + k))
    mesa = np.maximum(mesa, plat + lisse(r * 1.12, r * 0.86, dd) * (hb - 62) + lisse(r * 2.3, r, dd) * 28)
mesa += fbm(X, Y, 70, 3, 0.5, 112) * 2.5
mesa *= lisse(0, 1, dist_cote / 45) * 0.9 + 0.1
h = np.where(terre, h * (1 - m_rouge) + mesa * m_rouge, 0).astype(np.float32)

# ------------------------------------------------------------------ 5. lacs
LACS = {"gele": (-450, 4120, 610, 400, 840.0, 0.35), "corbeaux": (950, 2320, 440, 300, 298.0, -0.5),
        "grand": (-480, 430, 1080, 740, 62.0, 0.2)}
eau = np.full((NY, NX), np.nan, np.float32)              # niveau de l'eau
genre = np.zeros((NY, NX), np.uint8)                     # 1 mer, 2 fleuve, 3 lac, 4 rivière, 5 bayou, 6 gelé
lac_masques = {}
for nom, (cx, cy, rx, ry, niv, ang) in LACS.items():
    mou = 340 if nom == "grand" else 150
    bx = WX + fbm(X, Y, 520 if nom == "grand" else 420, 4, 0.55, 120) * mou
    by = WY + fbm(X, Y, 520 if nom == "grand" else 420, 4, 0.55, 121) * mou
    e = ellipse_n(cx, cy, rx, ry, ang, bruit=(bx, by))
    dedans = e < 1.0
    if nom == "grand":
        for bx_, by_, ax, ay, an in ((340, 1000, 560, 260, 0.9), (-1500, 60, 520, 250, 0.45), (480, 180, 470, 230, -0.3)):
            dedans |= ellipse_n(bx_, by_, ax, ay, an, bruit=(bx, by)) < 1.0
        ile = ellipse_n(-180, 330, 250, 165, 0.4, bruit=(bx, by)) < 1.0
        dedans &= ~ile
    lac_masques[nom] = dedans
    dout = (ndi.distance_transform_edt(~dedans) * PAS).astype(np.float32)
    din = (ndi.distance_transform_edt(dedans) * PAS).astype(np.float32)
    # berges : au moins au niveau de l'eau, sans dominer le lac de trop près
    berge = niv + 2.0 + dout * 0.06
    plafond = niv + 6 + dout * (1.6 if nom == "gele" else 0.75) + 60 * lisse(300, 900, dout)
    zone = (dout < 1100) & ~dedans & terre
    h = np.where(zone, np.maximum(np.minimum(h, plafond), berge - np.clip(dout - 250, 0, None) * 0.5), h)
    h = np.where(dedans, niv - 2 - np.minimum(din * 0.12, 45), h)
    eau[dedans] = niv
    genre[dedans] = 6 if nom == "gele" else 3
    if nom == "grand":
        h = np.where(ile, niv + 3 + 16 * lisse(0, 110, (ndi.distance_transform_edt(ile) * PAS)), h)
h = h.astype(np.float32)

# ------------------------------------------------------------------ 6. rivières (profil toujours descendant)
RIVIERES = []


def riviere(nom, pts, niveaux, largeurs, pente_berge, gorge=None, graine=0, amp=55):
    """pts : points de passage ; niveaux : [(point, altitude)] ; la rivière descend toujours."""
    global h
    c = meandre(catmull(km(pts), 12), amp, 420, 130 + graine)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    reperes = [(s[np.argmin(np.hypot(c[:, 0] - pts[i][0] * 1000, c[:, 1] - pts[i][1] * 1000))], z) for i, z in niveaux]
    z = np.interp(s, [r[0] for r in reperes], [r[1] for r in reperes])
    # sous le terrain quand c'est possible
    ii = np.clip(((c[:, 1] - Y0) / PAS).astype(int), 0, NY - 1)
    jj = np.clip(((c[:, 0] - X0) / PAS).astype(int), 0, NX - 1)
    sol = np.where(terre[ii, jj], h[ii, jj] - 3, z)
    z = np.minimum(z, ndi.uniform_filter1d(np.maximum(sol, z - 25), 15))
    z = np.minimum.accumulate(z)
    z = np.maximum(z, 0.0)
    w = np.interp(s / s[-1], np.linspace(0, 1, len(largeurs)), largeurs)
    rayon = 800
    d, sa = champ_ligne(c, rayon)
    zz = np.interp(sa, s, z).astype(np.float32)
    ww = (np.interp(sa, s, w) * (1 + 0.25 * fbm(X, Y, 140, 3, 0.5, 140 + graine))).astype(np.float32)
    bord = d - ww
    lit = (bord < 0) & terre
    hors_lac = ~(genre == 3) & ~(genre == 6)
    var = 1 + 0.4 * fbm(X, Y, 260, 4, 0.55, 150 + graine)
    pb = pente_berge * var
    cap = zz + 1.5 + np.clip(bord, 0, None) * pb + np.clip(bord - 260, 0, None) * 0.9
    if gorge is not None:
        g0, g1 = gorge
        ga = s[np.argmin(np.hypot(c[:, 0] - pts[g0][0] * 1000, c[:, 1] - pts[g0][1] * 1000))]
        gb = s[np.argmin(np.hypot(c[:, 0] - pts[g1][0] * 1000, c[:, 1] - pts[g1][1] * 1000))]
        fg = (lisse(ga - 220, ga + 120, sa) * lisse(gb + 220, gb - 120, sa)).astype(np.float32)
        # parois en gradins
        b = np.clip(bord * var - 8, 0, None)
        marche = np.minimum(b, 40) * 2.4 + np.clip(b - 70, 0, 45) * 2.1 + np.clip(b - 145, 0, None) * 1.5
        cap = np.where(fg > 0.01, zz + 1.5 + marche * fg + (np.clip(bord, 0, None) * pb) * (1 - fg), cap)
        # plateau autour pour que le canyon soit profond
        rel = zz + 190 + fbm(X, Y, 300, 4, 0.5, 160) * 30
        monte = fg * lisse(620, 180, d) * terre * hors_lac
        h = np.where((rel > h) & (monte > 0), h + (rel - h) * monte, h).astype(np.float32)
    proche = np.isfinite(d) & terre & hors_lac
    h = np.where(proche, np.minimum(h, cap), h)
    h = np.where(proche & (bord > 0) & (bord < 55), np.maximum(h, zz + 0.8 + bord * 0.03), h)
    h = np.where(lit & hors_lac, zz - 1.0 - 2.0 * np.clip(-bord / np.maximum(ww, 1), 0, 1), h).astype(np.float32)
    mo = lit & hors_lac
    eau[mo] = zz[mo]
    genre[mo] = 4
    RIVIERES.append({"nom": nom, "xy": c, "z": z, "w": w})


riviere("Freshet Creek", [(-.42, 3.78), (-.1, 3.5), (.28, 3.22), (.42, 3.02), (.62, 2.78), (.82, 2.52), (.95, 2.36)],
        [(0, 839), (2, 770), (3, 735), (4, 420), (5, 320), (6, 298)], [13, 18, 24], 0.9, graine=1, amp=30)
riviere("Haze River", [(.75, 2.2), (.35, 1.98), (-.25, 2.02), (-.78, 1.78), (-1.3, 1.6), (-1.18, 1.22),
                                (-1.62, .98), (-1.38, .66), (-.95, .5)],
        [(0, 298), (2, 225), (3, 190), (6, 92), (7, 66), (8, 62)], [20, 30, 36, 38, 46], 0.55, gorge=(2, 6), graine=2, amp=38)
riviere("Big Lake River", [(.3, .05), (.8, -.55), (1.35, -1.0), (1.95, -1.52), (2.75, -1.68), (3.55, -1.42),
                                 (4.35, -1.85), (5.15, -2.2), (5.75, -2.55)],
        [(0, 62), (1, 30), (2, 8), (3, 1.2), (5, .5), (8, 0)], [30, 40, 52, 62, 75], 0.12, graine=3, amp=110)
riviere("Giants River", [(-3.9, 3.7), (-3.55, 3.0), (-3.15, 2.2), (-2.75, 1.35), (-2.85, .55), (-2.7, -.2),
                              (-2.95, -.9), (-3.35, -1.7), (-3.6, -2.55), (-4.15, -3.35), (-4.45, -3.95), (-4.55, -4.35)],
        [(0, 560), (2, 190), (4, 80), (6, 30), (8, 7), (11, 0)], [10, 18, 26, 34, 48, 55], 0.22, graine=4, amp=90)
riviere("Fjord Branch", [(3.3, 4.6), (3.75, 4.0), (4.2, 3.55), (4.2, 2.92)],
        [(0, 620), (1, 420), (2, 230), (3, 0)], [8, 13, 18], 0.8, graine=5, amp=45)
riviere("Bog Branch", [(1.9, 2.1), (2.6, 1.5), (3.1, .75), (3.55, -.25), (3.7, -1.35)],
        [(0, 280), (1, 110), (2, 45), (3, 12), (4, .6)], [7, 10, 14, 18], 0.25, graine=6, amp=80)
note("lacs et rivières")

# ------------------------------------------------------------------ 7. fjords
pf = fbm(X, Y, 200, 4, 0.55, 170)
dp = np.clip(dfj, 0, None) * (1 + 0.45 * pf)
paroi = 1.5 + np.minimum(dp, 55) * 2.6 + np.clip(dp - 55, 0, 90) * 1.0 + np.clip(dp - 145, 0, None) * 0.8 \
    + np.clip(dp - 500, 0, None) * 2.0
fj_zone = np.isfinite(dfj) & terre
h = np.where(fj_zone, np.minimum(h, paroi), h)
fj_eau = (dfj < 0) & (X > 3800)
h = np.where(fj_eau, -4 - np.clip(-dfj * 0.5, 0, 90), h).astype(np.float32)
terre = terre & ~fj_eau

# ------------------------------------------------------------------ 8. bayou : mares et chenaux
m_bayou = lisse(1.18, 0.7, ellipse_n(2650, -1550, 2350, 1020, bruit=(WX, WY)))
ca = fbm(WX, WY, 520, 4, 0.55, 180)
cb = fbm(WX, WY, 300, 3, 0.55, 181)
mares = ((np.abs(ca) < 0.062) | (cb > 0.19) | ((np.abs(fbm(WX, WY, 800, 3, 0.5, 182)) < 0.04))) & (m_bayou > 0.55) & terre
mares &= np.isnan(eau) & (h < 14) & (dist_cote > 60) & (Y > -2600)
h = np.where(m_bayou > 0.3, np.where(h < 14, np.minimum(h, 2.2 + h * (1 - m_bayou)), h), h)
h = np.where(mares, 0.0, h)
eau[mares] = 0.9
genre[mares] = 5
h = h.astype(np.float32)

# gouilles des tourbières
tb = lisse(0.1, 0.24, fbm(WX, WY, 330, 4, 0.55, 213)) * lisse(1.15, 0.7, ellipse_n(3250, 800, 2000, 1350, 0.15, bruit=(WX, WY)))
gouilles = (tb > 0.55) & (fbm(WX, WY, 120, 3, 0.55, 183) > 0.2) & terre & np.isnan(eau) & (h < 90)
gy_, gx_ = np.gradient(ndi.gaussian_filter(h, 4), PAS)
gouilles &= np.hypot(gx_, gy_) < 0.09
eau[gouilles] = h[gouilles] - 0.4
genre[gouilles] = 5
h = np.where(gouilles, h - 1.6, h).astype(np.float32)
del gy_, gx_

# mer
mer = (~terre) & np.isnan(eau)
h = np.where(mer, -1.5 - np.minimum(dist_mer * 0.045, 80) - (fbm(X, Y, 700, 4, 0.5, 190) + 0.6) * np.minimum(dist_mer * 0.02, 14), h)
h = h.astype(np.float32)
eau[mer] = 0.0
genre[mer] = 1
fl = (dfl < FDEMI + 80) & (genre == 1)
h = np.where(fl, -3 - 14 * lisse(FDEMI + 60, 40, dfl), h).astype(np.float32)
genre[fl] = 2
# terre émergée mais plus basse que la mer (bords) : relevée
h = np.where(terre & np.isnan(eau), np.maximum(h, 0.8), h).astype(np.float32)
note("fjords, bayou, mer")

# ------------------------------------------------------------------ 9. villes, routes, rail


def bord_fleuve(x):
    """Point de la rive nord du fleuve et sa normale (vers l'intérieur), à l'abscisse est x."""
    y = np.interp(x, FLEUVE[::-1, 0], FLEUVE[::-1, 1])
    dy = (np.interp(x + 60, FLEUVE[::-1, 0], FLEUVE[::-1, 1]) - np.interp(x - 60, FLEUVE[::-1, 0], FLEUVE[::-1, 1])) / 120
    n = np.array([-dy, 1.0]) / math.hypot(dy, 1.0)
    return np.array([x, y]) + n * (FDEMI + 45), n


def courbe_rive(x0, x1, pas=10):
    return np.array([bord_fleuve(x)[0] for x in np.arange(x0, x1 + pas, pas)])


VC = courbe_rive(1780, 3300)
VCs = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(VC, axis=0), axis=1))])


def vc(s, d):
    """Vieux Carré : s le long du fleuve (m), d vers l'intérieur des terres."""
    p = np.array([np.interp(s, VCs, VC[:, 0]), np.interp(s, VCs, VC[:, 1])])
    q = np.array([np.interp(s + 5, VCs, VC[:, 0]), np.interp(s + 5, VCs, VC[:, 1])])
    r = np.array([np.interp(s - 5, VCs, VC[:, 0]), np.interp(s - 5, VCs, VC[:, 1])])
    t = q - r
    t = t / max(np.linalg.norm(t), 1e-6)
    n = np.array([-t[1], t[0]])
    return p + n * d, math.atan2(t[1], t[0])


def sol(x, y):
    i, j = ij(x, y)
    i, j = min(max(i, 0), NY - 1), min(max(j, 0), NX - 1)
    return float(h[i, j])


def a_sec(x, y):
    i, j = ij(x, y)
    return 0 <= i < NY and 0 <= j < NX and np.isnan(eau[i, j])


BATI = []                                              # genre, x, y, z, angle, lx, ly, hauteur
TYPES = {"maison": 0, "brique": 1, "manoir": 2, "entrepot": 3, "cabane": 4, "grange": 5, "pilotis": 6, "tente": 7,
         "shotgun": 8, "flottante": 9, "commerce": 10,
         "usine": 11, "cheminee": 12, "chateau_eau": 13, "grue": 14, "eglise_bois": 15, "ecole": 16, "hangar": 17,
         "coque": 18}


def bati(genre_, x, y, ang, lx, ly, ht, z=None):
    BATI.append((TYPES[genre_], x, y, sol(x, y) if z is None else z, ang, lx, ly, ht))


def aplanir(masque, cible, force=1.0):
    global h
    w = ndi.gaussian_filter(masque.astype(np.float32), 8)
    m = (w > 0.01) & np.isnan(eau)
    h = np.where(m, h + (cible - h) * np.clip(w * 1.6, 0, 1) * force, h).astype(np.float32)


# emprises urbaines (sol plat)
ville_poly = [vc(s, -10)[0] for s in np.linspace(0, 1420, 30)] + [vc(s, 670)[0] for s in np.linspace(1420, 0, 30)]
m_ville = masque_poly(ville_poly)
aplanir(m_ville, 4.0)
JACKSON = 710.0
CATHEDRALE, ANG_CATH = vc(JACKSON, 185)
for bs in range(14):
    for bd in range(6):
        s0, s1 = bs * 101.4 + 7, (bs + 1) * 101.4 - 7
        d0, d1 = bd * 110 + 12, (bd + 1) * 110 - 4
        if 6 <= bs <= 7 and bd == 0:                   # la place
            continue
        if 6 <= bs <= 7 and bd == 1:                   # cathédrale, Cabildo, Presbytère
            for dss in (-62, 62):
                p, a = vc(JACKSON + dss, 170)
                bati("commerce", p[0], p[1], a, 56, 26, 17)
            continue
        # maisons en bordure d'îlot, cour au milieu
        for cote, (sa, da, sb, db) in enumerate(((s0, d0, s1, d0), (s1, d0, s1, d1), (s1, d1, s0, d1), (s0, d1, s0, d0))):
            L = math.hypot(sb - sa, db - da)
            t = 0.0
            while t < L - 16:
                l = float(RNG.uniform(14, 25))
                m = t + l / 2
                p, a = vc(sa + (sb - sa) * m / L, da + (db - da) * m / L)
                if a_sec(*p):
                    g = "brique" if RNG.random() < 0.3 else "maison"
                    bati(g, p[0], p[1], a + math.atan2(db - da, sb - sa), l * 0.97, float(RNG.uniform(13, 17)),
                         float(RNG.uniform(9, 15)))
                t += l
# quartier d'affaires bas (amont) et faubourg (aval) : plus clairsemés
for s, d in [(x, y) for x in np.arange(-380, -30, 62) for y in np.arange(30, 560, 58)]:
    if RNG.random() < 0.72:
        p, a = vc(0, d)
        t = np.array([math.cos(a), math.sin(a)])
        p = p + t * s
        if a_sec(*p):
            bati("entrepot" if d < 150 else "brique", p[0], p[1], a, float(RNG.uniform(26, 42)),
                 float(RNG.uniform(18, 30)), float(RNG.uniform(9, 18)))
for s, d in [(x, y) for x in np.arange(1460, 1960, 46) for y in np.arange(40, 620, 52)]:
    if RNG.random() < 0.6 - (s - 1460) / 1200:
        p, a = vc(1420, d)
        t = np.array([math.cos(a), math.sin(a)])
        p = p + t * (s - 1420) + RNG.uniform(-10, 10, 2)
        if a_sec(*p):
            bati("shotgun", p[0], p[1], a + math.pi / 2, 24, 9, 6)
# quais et entrepôts du port
for s in np.arange(40, 420, 75):
    p, a = vc(s, -18)
    bati("entrepot", p[0], p[1], a, 60, 18, 8, z=3.0)

# Garden District : grandes maisons dans les jardins
GD = courbe_rive(480, 1320)
GDs = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(GD, axis=0), axis=1))])
gd_masque = []


def le_long(c, cs, s, d):
    p = np.array([np.interp(s, cs, c[:, 0]), np.interp(s, cs, c[:, 1])])
    t = np.array([np.interp(s + 5, cs, c[:, 0]) - np.interp(s - 5, cs, c[:, 0]),
                  np.interp(s + 5, cs, c[:, 1]) - np.interp(s - 5, cs, c[:, 1])])
    t /= max(np.linalg.norm(t), 1e-6)
    return p + np.array([-t[1], t[0]]) * d, math.atan2(t[1], t[0])


for s in np.arange(30, GDs[-1] - 20, 74):
    for d in (60, 140, 265, 345, 460):
        p, a = le_long(GD, GDs, s + RNG.uniform(-9, 9), d + RNG.uniform(-7, 7))
        if a_sec(*p) and RNG.random() < 0.9:
            bati("manoir", p[0], p[1], a + (math.pi if RNG.random() < 0.3 else 0), float(RNG.uniform(24, 32)),
                 float(RNG.uniform(17, 22)), float(RNG.uniform(10, 14)))
m_garden = masque_poly([le_long(GD, GDs, s, 20)[0] for s in np.linspace(0, GDs[-1], 20)]
                       + [le_long(GD, GDs, s, 520)[0] for s in np.linspace(GDs[-1], 0, 20)])
aplanir(m_garden, 5.0, 0.8)

# village de la levée (shotguns) entre le Garden District et la route du fleuve
for x in np.arange(-150, 360, 30):
    for d in (55, 105, 170):
        if RNG.random() < 0.72:
            p, n = bord_fleuve(x)
            p = p + n * (d + RNG.uniform(-6, 6))
            if a_sec(*p):
                bati("shotgun", p[0], p[1], math.atan2(n[1], n[0]), 26, 9, 6)


# ----------------------------------------------- routes : plus court chemin qui respecte le terrain
RP = 5
rh = h[::RP, ::RP]
reau = ~np.isnan(eau[::RP, ::RP])
rgenre = genre[::RP, ::RP]
rny, rnx = rh.shape
R_CP = PAS * RP


def graphe(pente_ref, cout_eau, reseau):
    base = np.arange(rny * rnx).reshape(rny, rnx)
    I, J, V = [], [], []
    for di, dj in VOIS:
        a = base[max(0, -di):rny - max(0, di), max(0, -dj):rnx - max(0, dj)]
        b = base[max(0, di):rny + min(0, di), max(0, dj):rnx + min(0, dj)]
        ia, ib = a.ravel(), b.ravel()
        L = R_CP * math.hypot(di, dj)
        za, zb = rh.ravel()[ia], rh.ravel()[ib]
        ea, eb = reau.ravel()[ia], reau.ravel()[ib]
        p = np.abs(zb - za) / L
        p = np.where(ea | eb, 0, p)
        c = L * (1 + (p / pente_ref) ** 2)
        g = rgenre.ravel()[ib]
        c = np.where(eb, c * np.where(g == 1, 120.0, np.where(g == 2, 40.0, np.where((g == 3) | (g == 6), 30.0, cout_eau))), c)
        c = np.where(reseau.ravel()[ib], c * 0.45, c)
        c *= 1 + np.clip(zb - 900, 0, None) / 60
        I.append(ia)
        J.append(ib)
        V.append(c)
    return csr_matrix((np.concatenate(V).astype(np.float64), (np.concatenate(I), np.concatenate(J))), shape=(rny * rnx,) * 2)


def noeud(x, y):
    i = min(max(int(round((y - Y0) / R_CP)), 0), rny - 1)
    j = min(max(int(round((x - X0) / R_CP)), 0), rnx - 1)
    if reau[i, j]:
        d, (ni, nj) = ndi.distance_transform_edt(reau, return_indices=True)
        i, j = int(ni[i, j]), int(nj[i, j])
    return i * rnx + j


def adoucir(pts, n=3):
    p = np.array(pts, np.float64)
    for _ in range(2):
        p[1:-1] = ndi.uniform_filter1d(p, 5, axis=0)[1:-1]
    for _ in range(n):
        q = np.empty((2 * len(p), 2))
        q[0::2] = p * 0.75 + np.roll(p, -1, 0) * 0.25
        q[1::2] = p * 0.25 + np.roll(p, -1, 0) * 0.75
        p = np.concatenate([p[:1], q[:-2], p[-1:]])
    return p


def tracer(chemins, pente_ref, cout_eau, reseau):
    sorties = []
    for pts in chemins:
        G = graphe(pente_ref, cout_eau, reseau)
        route = []
        for a, b in zip(pts, pts[1:]):
            na, nb = noeud(a[0] * 1000, a[1] * 1000), noeud(b[0] * 1000, b[1] * 1000)
            _, pred = dijkstra(G, indices=na, return_predecessors=True)
            k, tr = nb, [nb]
            while k != na and pred[k] >= 0:
                k = pred[k]
                tr.append(k)
            route += tr[::-1][(1 if route else 0):]
        for k in route:
            i, j = divmod(k, rnx)
            reseau[i, j] = True
        xy = [(X0 + (k % rnx) * R_CP, Y0 + (k // rnx) * R_CP) for k in route]
        sorties.append(adoucir(xy))
    return sorties


reseau = np.zeros((rny, rnx), bool)
_p = lambda p: (p[0] / 1000, p[1] / 1000)
CARREFOUR = vc(710, 690)[0]
ROUTES = tracer([
    [_p(CARREFOUR), (2.0, -2.3), (1.2, -0.9), (1.55, .65), (1.85, 1.7), (1.35, 2.15)],            # ville -> monts (Esplanade)
    [(1.55, .65), (.7, 1.2), (-.55, 1.45), (-1.9, 1.0), (-3.3, .7), (-4.5, .35), (-5.55, .45)],      # vers la mine
    [_p(CARREFOUR), _p(vc(10, 600)[0]), _p(le_long(GD, GDs, 420, 560)[0]), (0.05, -3.35), (-1.3, -3.25), (-2.8, -3.0),
     (-3.45, -2.1), (-2.45, -1.5)],                                                                    # route du fleuve
    [(-2.45, -1.5), (-1.45, -.95), (-.3, -.75), (1.2, -.9)],                                           # ranch -> gare
    [(-2.45, -1.5), (-2.15, -.3), (-2.2, .45), (-1.9, 1.0)],                                           # prairies -> lac
    [(1.55, .65), (2.9, 1.55), (3.9, .55), (5.45, .5)],                                                # pinèdes -> port
    [(3.9, .55), (4.6, -.9), (6.3, -1.3), (7.25, -1.75)],                                              # phare
    [(1.35, 2.15), (2.3, 2.3), (3.3, 2.3), (4.15, 2.75)],                                              # village des fjords
], 0.09, 9.0, reseau)
note("routes")
sent = np.zeros_like(reseau)
SENTIERS = tracer([
    [(1.35, 2.15), (.55, 2.75), (-.15, 3.35), (-1.05, 3.85)],                                          # refuge
    [(-.55, 1.45), (-2.1, 2.0), (-3.3, 2.5), (-4.55, 3.0), (-5.35, 2.55)],                             # forêt des géants
    [(-4.55, 3.0), (-4.6, 3.75)],
    [(1.35, 2.15), (2.6, 3.1), (3.7, 3.4), (4.9, 3.25)],
    [(-1.05, 3.85), (-1.9, 3.6), (-2.4, 3.95)],
], 0.22, 6.0, sent)
note("sentiers")
rail_res = np.zeros_like(reseau)
RAIL = tracer([[_p(vc(1420, 640)[0]), (2.6, -2.45), (.6, -2.25), (-.75, -1.85), (-1.55, -.85), (-.6, -.65), (1.2, -.35),
                (2.9, .15), (4.45, .35), (4.85, -.85), (4.55, -2.0), (4.3, -2.9), _p(vc(1420, 640)[0])]], 0.028, 14.0, rail_res)
note("voie ferrée")


def terrasser(lignes, demi, talus):
    """Déblai et remblai : la route repose à plat, avec un profil adouci."""
    global h
    for c in lignes:
        ii = np.clip(((c[:, 1] - Y0) / PAS).astype(int), 0, NY - 1)
        jj = np.clip(((c[:, 0] - X0) / PAS).astype(int), 0, NX - 1)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
        pas_m = s[-1] / max(len(s) - 1, 1)
        z = h[ii, jj].copy()
        sec = np.isnan(eau[ii, jj])
        z = np.where(sec, z, np.nan)
        z = np.interp(s, s[sec], z[sec])
        z = ndi.gaussian_filter1d(z, max(1.0, 90 / max(pas_m, 1)))
        d, sa = champ_ligne(c, demi + talus)
        zz = np.interp(sa, s, z).astype(np.float32)
        w = lisse(demi + talus, demi, d) * np.isnan(eau) * terre
        h = np.where(w > 0, h + (zz - h) * w, h).astype(np.float32)
        yield np.column_stack([c, np.where(sec, z, np.maximum(np.where(sec, z, z), np.nan_to_num(eau[ii, jj]) + 6))]), sec


ROUTES3 = list(terrasser(ROUTES, 14, 40))
RAIL3 = list(terrasser(RAIL, 10, 40))
SENT3 = [(np.column_stack([c, [sol(*p) for p in c]]), np.array([a_sec(*p) for p in c])) for c in SENTIERS]
h = np.where(np.isnan(eau), np.maximum(h, 0.6), h).astype(np.float32)

# ------------------------------------------------------------------ 10. lieux et hauts lieux


def terre_proche(x, y, rayon=260, pente_max=0.5, au_bord=None):
    """Point sec et assez plat près de (x, y) (km)."""
    x, y = x * 1000, y * 1000
    for r in np.arange(0, rayon * 3, 20):
        for a in np.linspace(0, 2 * math.pi, max(1, int(r / 14)), endpoint=False):
            p, q = x + r * math.cos(a), y + r * math.sin(a)
            if not a_sec(p, q):
                continue
            z = sol(p, q)
            if max(abs(sol(p + 25, q) - z), abs(sol(p, q + 25) - z), abs(sol(p - 25, q) - z),
                   abs(sol(p, q - 25) - z)) < 25 * pente_max:
                return [p, q]
    return [x, y]


def rivage(x, y, rayon=900):
    """Point d'eau le plus proche du bord."""
    x, y = x * 1000, y * 1000
    for r in np.arange(0, rayon, 12):
        for a in np.linspace(0, 2 * math.pi, max(1, int(r / 10)), endpoint=False):
            p, q = x + r * math.cos(a), y + r * math.sin(a)
            if not a_sec(p, q):
                return [p, q]
    return [x, y]


def village(centre, genre_, n, rayon, lx, ly, ht, jit=0.6):
    fait = 0
    essais = 0
    pris = []
    while fait < n and essais < 900:
        essais += 1
        p = np.array(centre) + RNG.normal(0, rayon / 2, 2)
        if not a_sec(*p) or any(np.hypot(*(p - q)) < max(lx, ly) * 1.15 for q in pris):
            continue
        z = sol(*p)
        if abs(sol(p[0] + 15, p[1]) - z) + abs(sol(p[0], p[1] + 15) - z) > 14:
            continue
        pris.append(p)
        bati(genre_, p[0], p[1], float(RNG.uniform(-jit, jit)), lx * RNG.uniform(.85, 1.15), ly * RNG.uniform(.85, 1.15), ht)
        fait += 1


LIEUX = {}


def lieu(cle, nom, p, zone=None, haut=False, z=None):
    LIEUX[cle] = {"nom": nom, "xy": [float(p[0]), float(p[1])], "z": float(sol(*p) if z is None else z),
                  "haut": haut, "zone": zone}


# hauts lieux
grotte = terre_proche(-1.05, 3.9)
lieu("grotte_glace", "Blue Ice Cave", grotte, 1, True)
c2 = FJ[2]
i = int(len(c2) * 0.42)
t = c2[i + 3] - c2[i - 3]
n = np.array([-t[1], t[0]]) / np.linalg.norm(t)
if n[1] < 0:
    n = -n
chute_fj = c2[i] + n * 190
lieu("cascade_fjord", "Sea Veil Falls", chute_fj, 2, True)
arbre = terre_proche(-4.55, 3.05)
lieu("arbre_creux", "The Hollow Giant", arbre, 3, True)
rv = RIVIERES[0]
i = int(np.argmin(np.abs(rv["z"] - 600)))
lieu("chute_voile", "Bridal Veil Drop", rv["xy"][i], 4, True, z=600)
gz = RIVIERES[1]
i = int(np.argmin(np.abs(gz["z"] - 120)))
lieu("sources", "Curtain Falls and Hot Springs", terre_proche(gz["xy"][i][0] / 1000 + .12, gz["xy"][i][1] / 1000 + .09, pente_max=1.6), 5, True)
arche = terre_proche(-5.35, .05)
lieu("arche", "The Great Arch", arche, 6, True)
lieu("ile_ruines", "Island of Ruins", (-180, 330), 7, True)
lieu("carnivores", "Pitcher Plant Savanna", terre_proche(3.45, 1.25), 8, True)
monarques = terre_proche(-2.15, -.95)
lieu("monarques", "Monarch Oak", monarques, 9, True)
cath_cypres = terre_proche(2.45, -1.2, 120)
lieu("cypres", "Cypress Cathedral", RIVIERES[2]["xy"][int(len(RIVIERES[2]["xy"]) * 0.47)], 10, True)
oiseaux = terre_proche(-5.55, -5.15)
lieu("oiseaux", "Bird Island", oiseaux, 11, True)
p, n = bord_fleuve(-1500)
maison = p + n * 560
lieu("allee", "The Long Oak Walk", maison, 12, True)
# la voûte est dans le quartier posé : sa place est celle de son point d'intérêt (monde/zones/13_garden_district/lieux.json)
lieu("voute", "Streetcar Arbor", next(p["xy"] for p in donnees.points_interet() if p["id"] == "voute"), 13, True)
lieu("cathedrale", "St. Louis Cathedral", CATHEDRALE, 14, True)
phare = terre_proche(7.45, -1.8, 100)
lieu("phare", "The Great Light", phare, 15, True)
p, n = bord_fleuve(4050)
lieu("gare_triage", "Port and Switchyard", p + n * 140, 16, True)
lieu("faubourg", "Pecan Shade Porches", terre_proche(2.75, -3.05), 17, True)

# lieux à découvrir
p = terre_proche(-1.0, 3.62)
village(p, "cabane", 3, 70, 22, 16, 9)
lieu("refuge", "Graystone Refuge", p, 1)
p = terre_proche(4.2, 2.66)
village(p, "maison", 16, 170, 22, 15, 10)
lieu("village_fjords", "Codfish Steps", p, 2)
p = terre_proche(-4.55, 3.75)
village(p, "tente", 7, 110, 16, 16, 10)
lieu("trappeurs", "Mossback Trappers' Camp", p, 3)
p = terre_proche(1.35, 2.15)
village(p, "cabane", 9, 150, 22, 15, 9)
lieu("hameau", "Lakehead Forge", p, 4)
p = terre_proche(-5.55, .45)
village(p, "cabane", 5, 100, 20, 14, 8)
lieu("mine", "Played-Out Mine", p, 6)
p = terre_proche(-3.3, .72)
village(p, "grange", 3, 80, 34, 20, 11)
lieu("relais", "Old Stage Stand", p, 6)
p = terre_proche(1.05, .15)
lieu("fort", "Fort Desolation", p, 7)
p = terre_proche(-2.45, -1.5)
village(p, "grange", 5, 140, 40, 24, 12)
village(p, "maison", 3, 140, 22, 15, 9)
lieu("ranch", "Lazy Spur Ranch", p, 9)
p = terre_proche(-.75, -1.85, 120)
village(p, "maison", 22, 190, 22, 14, 9)
village(p, "commerce", 4, 80, 34, 18, 11, 0.1)
lieu("gare", "Hatcher's Switch", p, 9)
p = terre_proche(3.9, .55)
village(p, "entrepot", 4, 110, 44, 20, 9)
village(p, "cabane", 4, 130, 20, 14, 8)
lieu("scierie", "Yellow Row", p, 8)
p = terre_proche(5.45, .5, 120)
village(p, "maison", 15, 150, 21, 14, 9)
lieu("port", "Mullet Harbor", p, 8)
q = np.array(rivage(5.75, .45))
quais = [[list(p), list(p + (q - p) * 1.6)], [[p[0] + 40, p[1] - 90], [q[0] + 90, q[1] - 90]]]


def sur_eau(x, y, n, rayon, genre_bati, lx, ly, ht, niv=None):
    fait, essais = 0, 0
    pris = []
    while fait < n and essais < 2000:
        essais += 1
        p = np.array([x * 1000, y * 1000]) + RNG.normal(0, rayon / 2, 2)
        i, j = ij(*p)
        if a_sec(*p) or any(np.hypot(*(p - q)) < 40 for q in pris):
            continue
        pris.append(p)
        bati(genre_bati, p[0], p[1], float(RNG.uniform(-.7, .7)), lx, ly, ht, z=float(eau[i, j]))
        fait += 1
    return pris


pp = sur_eau(3.15, -1.5, 11, 280, "pilotis", 20, 13, 8)
lieu("pilotis", "Waltz Pilings", np.mean(pp, axis=0) if pp else (3150, -1500), 10, z=1.0)
p = terre_proche(1.85, -1.95)
lieu("eglise_bayou", "Our Lady of the Bayou", p, 10)
village(p, "maison", 4, 110, 18, 12, 7)
pp = sur_eau(-5.0, -4.0, 8, 380, "flottante", 20, 13, 7)
lieu("cabanes", "Shantyboat Bend", np.mean(pp, axis=0) if pp else (-5000, -4000), 11, z=0.5)
lieu("plantation", "Bellefontaine Manor", maison, 12)
p = terre_proche(-2.75, -2.9)
village(p, "maison", 7, 120, 20, 13, 8)
village(p, "grange", 3, 100, 44, 20, 11)
lieu("sucrerie", "Cold Chimney Quarters", p, 12)
lieu("hameau_levee", "Roustabout Landing", bord_fleuve(90)[0] + bord_fleuve(90)[1] * 105, None)

# ------------------------------------------------------------------ 11. milieux : poids fondus
note("milieux")


def zone_w(cx, cy, rx, ry, ang=0.0, larg=650, graine=0):
    """Poids d'une zone ; larg : largeur en mètres de la bande de mélange avec la voisine."""
    e = ellipse_n(cx * 1000, cy * 1000, rx * 1000, ry * 1000, ang, bruit=(ZX, ZY))
    e = e + fbm(X, Y, 210, 3, 0.6, 300 + graine) * 0.08
    mou = larg / (4.4 * math.sqrt(rx * ry) * 1000)
    return (1.0 / (1.0 + np.exp(np.clip((e - 1.0) / mou, -20, 20)))).astype(np.float32)


ZX = WX + fbm(X, Y, 520, 4, 0.6, 200) * 260
ZY = WY + fbm(X, Y, 520, 4, 0.6, 201) * 260
W = {
    "fjords": zone_w(5.6, 2.7, 1.9, 1.75, graine=1), "geants": zone_w(-4.65, 2.95, 2.15, 1.45, graine=2),
    "monts": zone_w(.75, 2.35, 2.35, 1.05, -.05, graine=3), "gorges": zone_w(-1.4, 1.45, 1.15, .75, -.3, 550, 4),
    "rouges": m_rouge, "lac": zone_w(-.45, .45, 1.75, 1.2, .2, graine=5), "pins": zone_w(3.25, .8, 2.0, 1.35, .15, graine=6),
    "prairies": zone_w(-2.2, -1.35, 2.05, 1.4, .1, graine=7), "bayou": zone_w(2.65, -1.55, 2.35, 1.0, graine=8),
    "delta": zone_w(-5.3, -4.4, 2.0, 1.5, graine=9), "fleuve": zone_w(-1.55, -3.15, 2.05, .75, graine=10),
    "nord_rive": zone_w(3.0, -5.6, 5.5, .9, graine=11), "sec": m_sec, "mouille": m_mouille,
}
gy, gx = np.gradient(h, PAS)
pente = np.hypot(gx, gy).astype(np.float32)
alt = np.where(np.isnan(eau), h, eau).astype(np.float32)
W["alpin"] = lisse(560, 880, alt + fbm(X, Y, 400, 4, 0.55, 202) * 130)
for k in W:
    if k != "alpin":
        W[k] = W[k] * (1 - W["alpin"] * (0.0 if k in ("rouges", "delta") else 0.92))
for k in W:                                              # la ceinture sèche et le versant mouillé l'emportent sur les voisins
    if k not in ("rouges", "sec", "mouille", "alpin", "delta"):
        W[k] = (W[k] * (1 - 0.92 * m_sec) * (1 - 0.88 * m_mouille)).astype(np.float32)
plage_est = lisse(3600, 4300, X) * lisse(330, -120, Y)
plage = lisse(190, 80, dist_cote + fbm(X, Y, 300, 3, 0.5, 203) * 60) * (falaise < 0.55) * terre * (h < 14)
dune = lisse(430, 180, dist_cote) * plage_est * terre * (h < 20) * (falaise < 0.55)
plage = np.maximum(plage * np.maximum(plage_est, 0.55), dune * 0.6).astype(np.float32)
plage *= (1 - W["delta"] * 0.7) * (1 - W["bayou"] * 0.5 * (1 - plage_est)) * (1 - W["nord_rive"] * 0.7)

# champs d'arpents le long du fleuve : longues bandes perpendiculaires à la rive
dfl2, sfl2 = champ_ligne(FLEUVE, 1700)
m_champs = (dfl2 < FDEMI + 1150 + fbm(X, Y, 500, 3, 0.5, 204) * 300) & (dfl2 > FDEMI + 70) & (Y > np.interp(X, FLEUVE[::-1, 0], FLEUVE[::-1, 1]))
m_champs &= (X < -150) & (X > -3500) & terre & np.isnan(eau) & (h < 45)
bande = np.floor(sfl2 / 64.0).astype(np.int32)
long_ = np.floor((np.where(np.isfinite(dfl2), dfl2, 0) - FDEMI - 70) / 430.0 + (bande % 3) * 0.33).astype(np.int32)
num_champ = ((bande // 2) * 7919 + long_ * 104729 + (bande % 2) * 13) % 1000
bord_ch = np.maximum(np.maximum(lisse(-800, -200, X), lisse(-2850, -3450, X)),
                     lisse(FDEMI + 700, FDEMI + 1250, np.where(np.isfinite(dfl2), dfl2, 9000)))
m_champs &= ((num_champ * 37) % 101) / 101.0 > bord_ch * 0.85
allee_p = np.array(maison)
q, nn = bord_fleuve(-1500)
d_allee = np.abs((X - q[0]) * nn[1] - (Y - q[1]) * nn[0])
along = (X - q[0]) * nn[0] + (Y - q[1]) * nn[1]
allee = (d_allee < 62) & (along > 40) & (along < 620)
m_champs &= ~allee & ~(np.hypot(X - maison[0], Y - maison[1]) < 150)

# ------------------------------------------------------------------ 12. couleurs du sol
note("couleurs")


def C(r, g, b):
    return np.array((r, g, b), np.float32)


g1 = lisse(-0.35, 0.35, fbm(WX, WY, 380, 4, 0.6, 210))
g2 = lisse(-0.3, 0.3, fbm(X, Y, 120, 4, 0.6, 211))
g3 = fbm(X, Y, 38, 3, 0.6, 212)


def mel(a, b, t):
    return a + (b - a) * t[..., None]


def teinte(c1, c2, c3=None):
    t = mel(c1, c2, g1) if not np.isscalar(g1) else c1
    if c3 is not None:
        t = mel(t, c3, g2 * 0.6)
    return t


def poser(w, c):
    global col
    col = col + (c - col) * np.clip(w, 0, 1)[..., None].astype(np.float32)


tourbe = lisse(0.1, 0.24, fbm(WX, WY, 330, 4, 0.55, 213)) * W["pins"]
COUCHES = [
    ("prairies", lambda: teinte(C(132, 164, 58), C(178, 182, 72), C(112, 150, 54))),
    ("pins", lambda: mel(teinte(C(78, 100, 56), C(120, 118, 66), C(62, 86, 48)), teinte(C(134, 72, 56), C(158, 112, 56),
                         C(112, 66, 60)), lisse(0.1, 0.24, fbm(WX, WY, 330, 4, 0.55, 213)) * 0.82)),
    ("lac", lambda: teinte(C(92, 138, 62), C(134, 160, 72), C(72, 116, 56))),
    ("monts", lambda: teinte(C(134, 98, 46), C(168, 112, 44), C(98, 104, 46))),
    ("geants", lambda: teinte(C(46, 86, 40), C(70, 112, 48), C(98, 116, 52))),
    ("fjords", lambda: teinte(C(46, 86, 56), C(74, 106, 62), C(36, 68, 52))),
    ("bayou", lambda: teinte(C(84, 120, 48), C(128, 140, 52), C(56, 96, 52))),
    ("delta", lambda: teinte(C(166, 150, 72), C(196, 172, 82), C(112, 128, 62))),
    ("nord_rive", lambda: teinte(C(66, 90, 48), C(130, 128, 68), C(50, 76, 46))),
    ("gorges", lambda: teinte(C(152, 116, 66), C(178, 136, 82), C(112, 112, 58))),
    # ceinture sèche : herbe jaune, sauge, terre ocre
    ("sec", lambda: mel(teinte(C(194, 166, 86), C(182, 136, 80), C(206, 184, 108)), C(146, 148, 112),
                        lisse(0.02, 0.24, fbm(X, Y, 130, 4, 0.6, 214)) * 0.75)),
    ("mouille", lambda: teinte(C(48, 88, 52), C(70, 108, 58), C(40, 72, 50))),
]
poids = np.clip(1 - sum(W[k] for k, _ in COUCHES) - W["rouges"], 0.0001, 1).astype(np.float32)
col = teinte(C(96, 128, 56), C(128, 148, 64), C(84, 112, 48)).astype(np.float32) * poids[..., None]     # campagne
somme = poids.copy()
for i_, (k_, c_) in enumerate(COUCHES):
    w_ = (W[k_] * np.exp(np.clip(fbm(X, Y, 230, 3, 0.62, 340 + i_) * 2.6, -1.6, 1.6))).astype(np.float32)
    col += c_() * w_[..., None]
    somme += w_
col /= somme[..., None]
del poids, somme, w_

# champs de canne, parcelles
PALETTE = np.array([(172, 188, 66), (128, 162, 52), (204, 180, 84), (108, 142, 50), (182, 150, 80), (150, 172, 58),
                    (92, 126, 48), (214, 196, 112), (142, 106, 64)], np.float32)
cc = PALETTE[num_champ % len(PALETTE)]
rangs = (np.floor(sfl2 / 9.0) % 2).astype(np.float32)
cc = cc * (0.93 + 0.1 * rangs)[..., None]
fosse = ((sfl2 % 64.0) < 5.0) | (((np.where(np.isfinite(dfl2), dfl2, 0) - FDEMI - 70) / 430.0 + (bande % 3) * 0.33) % 1.0 < 0.014)
cc = np.where(fosse[..., None], C(78, 84, 40), cc)
col = np.where(m_champs[..., None], cc, col)
del cc

# fleurs des prairies : grandes coulées peintes
fx = X + fbm(X, Y, 700, 4, 0.5, 220) * 420
fy = Y + fbm(X, Y, 700, 4, 0.5, 221) * 420
m_fleurs = np.zeros((NY, NX), np.float32)
m_fleur_type = np.zeros((NY, NX), np.uint8)
for k, (coul, seuil, gr) in enumerate([(C(92, 100, 206), 0.13, 222), (C(246, 200, 40), 0.15, 223),
                                       (C(232, 126, 34), 0.2, 224), (C(240, 240, 228), 0.24, 225),
                                       (C(214, 98, 148), 0.22, 226)]):
    n = fbm(fx * 0.6 + fy * 0.25, fy * 1.5 - fx * 0.2, 520, 4, 0.55, gr)
    w = lisse(seuil + 0.015, seuil + 0.11, n) * W["prairies"] * lisse(-0.45, 0.25, g3 + fbm(X, Y, 90, 3, 0.6, 227 + k))
    w = w * (~m_champs)
    poser(w * 0.7, coul)
    m_fleur_type = np.where(w > np.maximum(m_fleurs, 0.45), k + 1, m_fleur_type).astype(np.uint8)
    m_fleurs = np.maximum(m_fleurs, w).astype(np.float32)

# terres rouges : strates et sable
strate = alt + fbm(X, Y, 300, 3, 0.5, 230) * 9
BANDES = np.array([(150, 64, 40), (188, 86, 46), (214, 128, 68), (166, 70, 44), (232, 172, 106), (178, 78, 46),
                   (120, 50, 36), (204, 104, 54)], np.float32)
cs_ = BANDES[(np.floor(strate / 17.0).astype(np.int32)) % len(BANDES)]
sable_r = teinte(C(206, 118, 62), C(224, 150, 84), C(184, 96, 54))
rr = mel(sable_r, cs_, lisse(0.3, 0.8, pente))
rr = mel(rr, C(176, 92, 52), lisse(100, 140, alt) * (1 - lisse(0.3, 0.7, pente)) * 0.7)
rr = mel(rr, C(150, 138, 88), lisse(0.12, 0.3, fbm(X, Y, 90, 3, 0.6, 231)) * (pente < 0.3) * 0.55)
rr = np.where((lisse(0.9, 0.99, lav) > 0.6)[..., None], mel(rr, C(236, 196, 138), np.ones((NY, NX), np.float32) * 0.6), rr)
frange = (W["rouges"] > 0.02) & (W["rouges"] < 0.98)
poser(np.clip(W["rouges"] + fbm(X, Y, 140, 4, 0.6, 320) * 0.55 * frange, 0, 1), rr)
del rr

# toundra et roche alpines
alpe = teinte(C(128, 128, 82), C(150, 138, 96), C(98, 116, 74))
alpe = mel(alpe, C(122, 96, 164), lisse(0.2, 0.3, fbm(WX, WY, 210, 4, 0.55, 232)) * (pente < 0.6) * 0.75)
alpe = mel(alpe, C(192, 122, 52), lisse(0.24, 0.34, fbm(WX, WY, 150, 4, 0.55, 233)) * 0.6)
poser(W["alpin"], alpe)
montagne = (lisse(900, 1500, Y) * (1 - W["rouges"]) * (1 - m_sec * 0.8)).astype(np.float32)
n_alt = (alt + fbm(X, Y, 280, 4, 0.6, 330) * 120).astype(np.float32)
poser(lisse(230, 420, n_alt) * lisse(780, 600, n_alt) * montagne * 0.62, teinte(C(44, 74, 50), C(62, 90, 52), C(38, 64, 48)))
poser(lisse(600, 730, n_alt) * lisse(920, 800, n_alt) * montagne * 0.78, teinte(C(118, 138, 74), C(150, 146, 88), C(100, 122, 68)))
m_eboulis = (lisse(760, 890, n_alt) * montagne * lisse(-0.28, 0.14, fbm(X, Y, 90, 4, 0.65, 331))).astype(np.float32)
poser(m_eboulis * 0.85, teinte(C(146, 138, 126), C(172, 162, 146), C(114, 110, 106)))

# la roche sur les pentes fortes
roche = teinte(C(112, 108, 104), C(140, 132, 122), C(86, 84, 88))
roche = np.where((W["monts"] > 0.5)[..., None], mel(roche, C(134, 112, 92), g1), roche)
roche = np.where((W["fjords"] > 0.4)[..., None], mel(C(74, 80, 86), C(112, 114, 112), g2), roche)
rocg = BANDES[(np.floor(strate / 13.0).astype(np.int32)) % len(BANDES)] * 0.45 + C(196, 156, 100) * 0.55
roche = np.where((W["gorges"] > 0.35)[..., None], rocg, roche)
roche = mel(roche, roche * 1.22, lisse(-0.1, 0.5, g3))
seuil_r = 0.75 + g3 * 0.25 - W["alpin"] * 0.28
w_roche = lisse(seuil_r - 0.14, seuil_r + 0.2, pente) * (1 - W["rouges"]) * (1 - W["geants"] * 0.45) * (1 - W["monts"] * 0.25) * (1 - m_mouille * 0.55)
poser(w_roche, roche)

# plages et dunes
sable = teinte(C(236, 214, 158), C(246, 228, 178), C(220, 196, 140))
herbe_dune = lisse(0.06, 0.2, fbm(X * 1.6, Y * 0.7, 140, 3, 0.6, 234)) * lisse(70, 190, dist_cote)
sable = mel(sable, C(150, 156, 88), herbe_dune * 0.8)
sable = np.where((W["rouges"] > 0.4)[..., None], C(222, 158, 100), sable)
poser(np.clip(plage * 1.5, 0, 1), sable)
# rives des eaux douces et vase
d_eau = (ndi.distance_transform_edt(np.isnan(eau) | (genre == 1)) * PAS).astype(np.float32)
berge = lisse(34, 6, d_eau) * np.isnan(eau) * (1 - W["rouges"] * 0.5)
poser(berge * 0.7, teinte(C(150, 134, 90), C(108, 112, 70)))
# villes et jardins
poser(ndi.gaussian_filter(m_ville.astype(np.float32), 2), teinte(C(150, 132, 118), C(166, 146, 128)))
poser(ndi.gaussian_filter(m_garden.astype(np.float32), 5) * 0.9, teinte(C(78, 138, 60), C(104, 160, 68)))
m_jackson = masque_poly([vc(JACKSON - 88, 10)[0], vc(JACKSON + 88, 10)[0], vc(JACKSON + 88, 112)[0], vc(JACKSON - 88, 112)[0]])
col = np.where(m_jackson[..., None], C(86, 146, 62), col)
ss = (np.abs(((X - CATHEDRALE[0]) * math.cos(ANG_CATH) + (Y - CATHEDRALE[1]) * math.sin(ANG_CATH))))
col = np.where((m_jackson & (ss < 8))[..., None], C(214, 196, 160), col)
# zones ajoutées au sud : zone industrielle et faubourgs (tools/carte_sud.py)
sud = carte_sud.Sud(SimpleNamespace(
    X=X, Y=Y, X0=X0, Y0=Y0, PAS=PAS, h=h, eau=eau, courbe_rive=courbe_rive, le_long=le_long, champ_ligne=champ_ligne,
    ville_poly=ville_poly, routes=[c for c, s in ROUTES3], rail=[c for c, s in RAIL3]), TYPES, None)
col = sud.peindre(col)
# bourgs, hameaux et fermes (tools/carte_villages.py) : plans et sol ; bâti et plantes après ceux du sud
villages = carte_villages.Villages(SimpleNamespace(
    X0=X0, Y0=Y0, PAS=PAS, h=h, eau=eau, routes=[c for c, s in ROUTES3], rail=[c for c, s in RAIL3],
    rues=sud.rues + sud.chemins, bati=BATI), TYPES)
col = villages.peindre(col)
# rues du Vieux Carré
for bd in range(7):
    pts = [vc(s, bd * 110 + 2)[0] for s in np.linspace(0, 1420, 60)]
    d_, _s = champ_ligne(np.array(pts), 10)
    col = np.where((d_ < 6.5)[..., None], C(112, 100, 96), col)
for bs in range(15):
    d_, _s = champ_ligne(np.array([vc(bs * 101.4, 2)[0], vc(bs * 101.4, 662)[0]]), 10)
    col = np.where((d_ < 5.5)[..., None], C(112, 100, 96), col)
# allée de chênes : chemin clair
col = np.where((allee & (d_allee < 9) & np.isnan(eau))[..., None], C(216, 190, 140), col)


def peindre_lignes(lignes, demi, couleur):
    global col
    for c, sec in lignes:
        d_, _s = champ_ligne(c[:, :2], demi + 14)
        w = lisse(demi + 7, demi - 2, d_) * np.isnan(eau)
        col = col + (C(*couleur) - col) * w[..., None].astype(np.float32)


peindre_lignes(ROUTES3, 7.5, (222, 196, 148))
peindre_lignes(RAIL3, 7.0, (92, 80, 74))
peindre_lignes(SENT3, 2.0, (176, 140, 100))

# neige
limite = 900 + fbm(X, Y, 650, 5, 0.6, 240) * 210 + fbm(X, Y, 120, 3, 0.6, 241) * 70
face_nord = np.clip(gy * -0.6, -0.5, 0.8)                    # versant nord : plus de neige
limite = limite - face_nord * 260 - W["fjords"] * 260
couloirs = lisse(0.55, 0.9, cretes(X * 1.5, Y * 0.55, 170, 4, 242, 1.5))
neige = lisse(limite - 90, limite + 130, alt) * lisse(2.35, 1.15, pente - couloirs * 0.55)
neige = np.maximum(neige, lisse(limite + 380, limite + 640, alt) * lisse(3.2, 2.0, pente) * 0.92)
# névés autour du lac gelé
neige = np.maximum(neige, lisse(0.02, 0.2, fbm(WX, WY, 260, 4, 0.55, 243)) * lisse(760, 900, alt) * (pente < 0.9))
neige = np.where(np.isnan(eau), neige, 0).astype(np.float32)
lim_tex = limite - 70 - lisse(0.0, 0.22, fbm(WX, WY, 260, 4, 0.55, 243)) * lisse(720, 880, alt) * 260
lim_tex = np.where((W["rouges"] > 0.4) | ~np.isnan(eau), 4000.0, lim_tex).astype(np.float32)

# ombrage de creux (les vallées ressortent)
large_ = ndi.gaussian_filter(h, 14)
creux = np.clip((h - large_) / 38.0, -1, 1)
col *= (1.0 + 0.2 * creux * lisse(8, 40, alt))[..., None]
col *= (1.0 + g3 * 0.07)[..., None]
for cle_, ray_, c_ in (("arbre_creux", 200, (150, 150, 72)), ("monarques", 220, (176, 190, 66)), ("fort", 110, (156, 150, 92))):
    dd_ = np.hypot(X - LIEUX[cle_]["xy"][0], Y - LIEUX[cle_]["xy"][1]) * (1 + 0.3 * fbm(X, Y, 110, 3, 0.55, 261))
    col = col + (C(*c_) - col) * (lisse(ray_ * 1.1, ray_ * 0.45, dd_) * 0.8 * np.isnan(eau))[..., None]
col = np.clip(col, 0, 255).astype(np.uint8)
del large_, creux, roche, alpe, sable, sable_r, cs_, rocg

# couleur de l'eau
note("eau")
prof = np.where(np.isnan(eau), 0, np.clip(eau - h, 0, None)).astype(np.float32)
dt = (ndi.distance_transform_edt(~np.isnan(eau)) * PAS).astype(np.float32)        # distance au rivage
ceau = np.zeros((NY, NX, 3), np.float32)
ceau[:] = C(10, 38, 70)
bruit_e = fbm(WX, WY, 900, 4, 0.55, 250)
# mer : turquoise près des côtes, bleu nuit au large
falaise_m = ndi.gaussian_filter(falaise, 40)
d_m = np.where(genre == 1, dt * (0.95 + 1.3 * fbm(X, Y, 1300, 4, 0.55, 259)) * (1 + falaise_m * 3.5), 0).astype(np.float32)
d_m = np.clip(d_m, 0, None)
mm = mel(C(96, 190, 178), C(34, 132, 156), lisse(0, 110, d_m))
mm = mel(mm, C(18, 86, 128), lisse(90, 380, d_m))
mm = mel(mm, C(10, 48, 88), lisse(330, 1300, d_m))
mm = mel(mm, C(8, 32, 64), lisse(1200, 2800, d_m))
est_ = lisse(3800, 4700, X)
mm = mel(mm, C(16, 52, 72), (lisse(250, 800, Y) * est_ * lisse(1700, 200, d_m) * 0.7).astype(np.float32))
chaud = mel(C(92, 190, 182), C(22, 118, 158), lisse(50, 500, d_m))
mm = mel(mm, chaud, (lisse(380, -150, Y) * est_ * lisse(800, 200, d_m) * 0.8).astype(np.float32))
ceau = np.where((genre == 1)[..., None], mm, ceau)
# fjords sombres
ceau = np.where(((genre == 1) & (dfj < 30) & (X > 3800))[..., None], mel(C(30, 108, 106), C(8, 44, 62), lisse(0, 110, dt)), ceau)
# Mississippi : brun doré, et panache de limon dans le golfe
limon = mel(C(134, 122, 88), C(98, 100, 82), lisse(-0.3, 0.3, fbm(sfl2, np.where(np.isfinite(dfl2), dfl2, 0) * 5, 700, 4, 0.55, 251)))
ceau = np.where((genre == 2)[..., None], mel(C(30, 108, 122), limon, lisse(-5300, -3000, X + fbm(X, Y, 500, 4, 0.55, 260) * 500)), ceau)
d_delta = ellipse_n(-6300, -4900, 2100, 1600, bruit=(WX + fbm(X, Y, 500, 4, 0.55, 252) * 500, WY + fbm(X, Y, 500, 4, 0.55, 253) * 500))
pan = lisse(1.25, 0.45, d_delta) * ((genre == 1) | (genre == 2))
ceau = mel(ceau, mel(C(138, 140, 98), C(70, 140, 130), lisse(0.45, 1.0, d_delta)), pan * 0.85)
# lacs
ceau = np.where((genre == 3)[..., None], mel(C(66, 156, 150), C(12, 62, 92), lisse(0, 170, dt * (1 + 0.3 * bruit_e))), ceau)
cuivre = ((genre == 3) & (alt > 250))[..., None]
ceau = np.where(cuivre, mel(C(46, 132, 140), C(14, 52, 74), lisse(0, 110, dt)), ceau)
# rivières, gorges émeraude, bayou couleur thé
ceau = np.where((genre == 4)[..., None], C(54, 122, 142), ceau)
ceau = np.where(((genre == 4) & (W["gorges"] > 0.3))[..., None], C(20, 160, 134), ceau)
ceau = np.where(((genre == 4) & (W["bayou"] > 0.4))[..., None], C(40, 96, 84), ceau)
ceau = np.where((genre == 5)[..., None], mel(C(30, 84, 76), C(62, 108, 80), g1), ceau)
bord = np.minimum(np.minimum(X - X0, X1 - X), np.minimum(Y - Y0, Y1 - Y))
fin_b = (lisse(1400, 80, bord) * (genre == 1)).astype(np.float32)
fin_e = (lisse(7200, 8300, X) * (genre == 2)).astype(np.float32)
ceau = mel(ceau, C(8, 32, 64), np.maximum(fin_b, fin_e))
# glace du lac gelé : plaques et failles sombres
glace = mel(C(186, 222, 238), C(232, 244, 250), lisse(-0.2, 0.25, fbm(X, Y, 260, 4, 0.55, 254)))
faille = (np.abs(fbm(WX * 1.3, WY, 210, 3, 0.5, 255)) < 0.018) | (np.abs(fbm(X, Y * 1.4, 130, 3, 0.5, 256)) < 0.013)
glace = np.where(faille[..., None], C(62, 138, 176), glace)
glace = mel(glace, C(36, 112, 158), lisse(0.18, 0.34, fbm(WX, WY, 380, 3, 0.5, 257)))
ceau = np.where((genre == 6)[..., None], glace, ceau)
# liseré d'écume sur les côtes rocheuses et les plages
ecume = lisse(17, 3, dt + fbm(X, Y, 45, 3, 0.6, 258) * 16) * (genre == 1) * (1 - pan * 0.8)
ceau = mel(ceau, C(226, 240, 238), ecume.astype(np.float32) * 0.85)
vague = lisse(0.55, 0.95, np.sin(dt / 13.0) * 0.5 + 0.5) * lisse(95, 30, dt) * (genre == 1) * lisse(-0.1, 0.3, bruit_e)
ceau = mel(ceau, C(180, 226, 220), (vague * 0.4 * (1 - pan)).astype(np.float32))
ceau = np.clip(ceau, 0, 255).astype(np.uint8)
del mm, limon, glace

# ------------------------------------------------------------------ 13. végétation
note("végétation")
ESP = ["epicea", "pin_vent", "sequoia", "erable", "chene_dore", "bouleau", "chene", "pin_haut", "cypres", "chene_vert",
       "saule", "genevrier", "yucca", "cactus", "palmette", "roseau", "pin_parasol", "lupin", "coreopsis",
       "rudbeckie", "marguerite", "rose", "fougere", "rocher", "azalee", "magnolia", "bananier", "arbre_mort",
       "sarracenie", "nenuphar", "lupin_alpin", "sauge"]
E = {n: i for i, n in enumerate(ESP)}
VEG = []                                              # (espèce, x, y, z, échelle, lacet)

occupe = np.zeros((NY, NX), bool)
for lignes, r in ((ROUTES3, 16), (RAIL3, 14), (SENT3, 7)):
    for c, sec in lignes:
        d_, _s = champ_ligne(c[:, :2], r + 4)
        occupe |= d_ < r
for b in BATI:
    i, j = ij(b[1], b[2])
    r = int(max(b[5], b[6]) / PAS / 2) + 2
    occupe[max(0, i - r):i + r + 1, max(0, j - r):j + r + 1] = True
occupe |= m_ville | m_jackson
for cle, v in LIEUX.items():
    ray = {"arbre_creux": 210, "monarques": 230, "arche": 170, "carnivores": 130, "fort": 90, "phare": 70,
           "grotte_glace": 90, "allee": 110, "eglise_bayou": 50, "trappeurs": 120, "cascade_fjord": 60}.get(cle)
    if ray:
        occupe |= np.hypot(X - v["xy"][0], Y - v["xy"][1]) < ray
occupe |= allee
libre = np.isnan(eau) & ~occupe


def semer(espece, densite, pas_m, ech=(0.75, 1.25), ou=None, dans_eau=False, pente_max=1.15, z_off=0.0):
    """Semis sur grille secouée ; densite : tableau 0..1."""
    nx_, ny_ = int((X1 - X0) / pas_m), int((Y1 - Y0) / pas_m)
    gx_, gy_ = np.meshgrid(np.arange(nx_), np.arange(ny_))
    px = X0 + (gx_.ravel() + RNG.uniform(0.05, 0.95, nx_ * ny_)) * pas_m
    py = Y0 + (gy_.ravel() + RNG.uniform(0.05, 0.95, nx_ * ny_)) * pas_m
    ii = np.clip(((py - Y0) / PAS).astype(int), 0, NY - 1)
    jj = np.clip(((px - X0) / PAS).astype(int), 0, NX - 1)
    p = densite[ii, jj]
    ok = RNG.random(p.size) < p
    if not dans_eau:
        ok &= libre[ii, jj] & (pente[ii, jj] < pente_max)
    else:
        ok &= ~np.isnan(eau[ii, jj]) & ~occupe[ii, jj]
    px, py, ii, jj = px[ok], py[ok], ii[ok], jj[ok]
    n = len(px)
    z = (eau[ii, jj] if dans_eau else h[ii, jj]) + z_off
    e = RNG.uniform(ech[0], ech[1], n)
    VEG.append(np.column_stack([np.full(n, E[espece]), px, py, z, e, RNG.uniform(0, 6.283, n)]).astype(np.float32))


amas = lisse(-0.22, 0.12, fbm(WX, WY, 430, 4, 0.6, 260))           # bosquets et clairières
amas2 = lisse(-0.05, 0.2, fbm(X, Y, 270, 4, 0.6, 261))
sans_roche = 1 - w_roche * 0.85
sous_neige = (1 - lisse(0.1, 0.6, neige)).astype(np.float32)
foret_b = (1 - m_champs) * (1 - plage) * sans_roche * sous_neige * (1 - W["rouges"]) * (1 - W["delta"] * 0.95) \
    * (1 - ndi.gaussian_filter(m_garden.astype(np.float32), 3)) * (1 - 0.95 * m_sec)

# forêt des géants
d = W["geants"] * foret_b * (0.55 + 0.45 * amas) * lisse(780, 560, alt)
semer("sequoia", d * 0.82, 31, (0.85, 1.75))
semer("epicea", d * amas2 * 0.5, 22, (0.6, 1.0))
semer("fougere", W["geants"] * sans_roche * (1 - amas) * 0.7, 17, (0.7, 1.4))
# fjords : épicéas accrochés
semer("epicea", W["fjords"] * sous_neige * (0.25 + 0.75 * amas) * (1 - w_roche * 0.6), 20, (0.6, 1.15), pente_max=1.9)
semer("fougere", W["fjords"] * sans_roche * 0.25, 22, (0.6, 1.1))
# monts de la Brume : automne
m_ = W["monts"] * sous_neige * sans_roche * lisse(660, 430, n_alt) * (1 - 0.9 * m_sec)
semer("erable", m_ * lisse(-0.02, 0.2, fbm(WX, WY, 300, 3, 0.55, 262)) * 0.95, 19, (0.7, 1.3))
semer("chene_dore", m_ * lisse(-0.0, 0.2, fbm(WX, WY, 340, 3, 0.55, 263)) * 0.9, 19, (0.7, 1.3))
semer("bouleau", m_ * lisse(0.02, 0.22, fbm(WX, WY, 260, 3, 0.55, 264)) * 0.8, 20, (0.7, 1.15))
semer("epicea", m_ * (0.16 + 0.5 * lisse(380, 620, alt)) * amas2, 21, (0.7, 1.2), pente_max=1.4)
# alpages : pins tordus clairsemés et lupins
a_ = W["alpin"] * sous_neige * sans_roche
semer("pin_vent", a_ * lisse(1000, 720, alt) * amas2 * 0.55, 24, (0.55, 1.1))
semer("lupin_alpin", a_ * lisse(0.18, 0.3, fbm(WX, WY, 210, 4, 0.55, 232)) * 0.6, 14, (0.8, 1.3))
semer("epicea", a_ * lisse(850, 600, alt) * amas * 0.5, 21, (0.55, 1.0), pente_max=1.4)
semer("rocher", (W["alpin"] * 0.09 + W["fjords"] * 0.02 + W["monts"] * 0.02).astype(np.float32), 30, (0.5, 1.8), pente_max=2.2)
# étages de la montagne, quelle que soit la zone : sapins, puis pins tordus, puis éboulis
semer("epicea", lisse(260, 430, n_alt) * lisse(790, 620, n_alt) * montagne * sous_neige * (1 - w_roche * 0.6) * (0.14 + 0.55 * amas)
      * (1 - 0.6 * W["geants"]), 20, (0.55, 1.05), pente_max=1.7)
semer("pin_vent", lisse(620, 730, n_alt) * lisse(980, 830, n_alt) * montagne * sous_neige * amas2 * 0.3, 22, (0.45, 0.9), pente_max=1.5)
semer("rocher", (m_eboulis * 0.16).astype(np.float32), 24, (0.5, 1.3), pente_max=2.2)
# ceinture sèche : sauge, genévriers, pins clairsemés
sv = (m_sec * (1 - W["rouges"] * 0.75) * sans_roche * (1 - plage)).astype(np.float32)
semer("sauge", sv * (0.1 + 0.32 * amas2), 15, (0.7, 1.4), pente_max=1.2)
semer("genevrier", sv * amas * 0.15, 22, (0.45, 0.95))
semer("pin_haut", sv * lisse(0.08, 0.26, fbm(WX, WY, 340, 3, 0.55, 271)) * 0.13, 27, (0.55, 0.9))
semer("yucca", sv * 0.022, 24, (0.7, 1.1), pente_max=0.5)
# versant mouillé face à l'océan : forêt dense
semer("epicea", m_mouille * sans_roche * sous_neige * (1 - plage) * (0.25 + 0.6 * amas), 19, (0.7, 1.2), pente_max=1.7)
semer("chene", m_mouille * sans_roche * (1 - plage) * amas2 * 0.25, 22, (0.6, 1.0))
semer("fougere", m_mouille * sans_roche * 0.2, 20, (0.6, 1.0))
# gorges : genévriers et saules au bord de l'eau
semer("genevrier", W["gorges"] * (0.35 * amas2 + 0.12) * (1 - w_roche * 0.5), 19, (0.6, 1.3), pente_max=2.0)
semer("saule", W["gorges"] * lisse(60, 15, d_eau) * 0.5, 22, (0.6, 1.0), pente_max=1.6)
semer("chene", W["gorges"] * (1 - w_roche) * amas * 0.3, 24, (0.6, 1.0))
# terres rouges
semer("yucca", W["rouges"] * 0.11 * lisse(-0.1, 0.25, fbm(X, Y, 250, 3, 0.55, 265)), 24, (0.8, 1.4), pente_max=0.5)
semer("cactus", W["rouges"] * 0.09 * amas2, 26, (0.8, 1.5), pente_max=0.5)
semer("genevrier", W["rouges"] * (0.05 + 0.2 * lisse(0.9, 0.99, lav)), 24, (0.4, 0.9), pente_max=0.6)
semer("rocher", (W["rouges"] * 0.035).astype(np.float32), 32, (0.6, 1.6), pente_max=1.4)
# grand lac : saules, bouleaux, nénuphars
l_ = W["lac"] * foret_b
semer("saule", l_ * lisse(120, 25, d_eau) * 0.65, 24, (0.8, 1.3))
semer("bouleau", l_ * amas * 0.4, 22, (0.7, 1.2))
semer("chene", l_ * lisse(0.0, 0.2, fbm(WX, WY, 420, 3, 0.55, 266)) * 0.65, 22, (0.7, 1.2))
semer("nenuphar", ((genre == 3) * lisse(70, 25, dt) * amas2 * (W["lac"] > 0.4) * 0.6).astype(np.float32), 15, (0.7, 1.3), dans_eau=True, z_off=0.3)
# pinèdes et tourbières
p_ = W["pins"] * foret_b * (1 - tourbe * 0.88)
semer("pin_haut", p_ * (0.3 + 0.7 * amas), 21, (0.75, 1.25))
semer("sarracenie", tourbe * 0.5, 13, (0.8, 1.3))
semer("pin_haut", (tourbe * 0.035).astype(np.float32), 30, (0.6, 0.9))
# prairies : touffes de fleurs, arbres isolés
for k, nom in enumerate(["lupin", "coreopsis", "rudbeckie", "marguerite", "rose"]):
    semer(nom, ((m_fleur_type == k + 1) * m_fleurs * 0.5).astype(np.float32), 13, (0.7, 1.3))
semer("chene", W["prairies"] * lisse(0.2, 0.3, fbm(WX, WY, 380, 3, 0.55, 267)) * 0.35 * (~m_champs), 26, (0.7, 1.1))
# bayou : cyprès chauves, dans l'eau et sur les bords
semer("cypres", W["bayou"] * foret_b * (0.3 + 0.62 * amas), 22, (0.7, 1.3))
semer("cypres", ((genre == 5) * 0.13 + (genre == 4) * (W["bayou"] > 0.5) * lisse(18, 6, dt) * 0.3).astype(np.float32), 22,
      (0.6, 1.1), dans_eau=True, z_off=-1)
semer("arbre_mort", ((genre == 5) * 0.025).astype(np.float32), 24, (0.7, 1.2), dans_eau=True, z_off=-1)
semer("nenuphar", ((genre == 5) * amas2 * 0.22).astype(np.float32), 15, (0.7, 1.2), dans_eau=True, z_off=0.3)
semer("palmette", W["bayou"] * sans_roche * 0.07, 22, (0.7, 1.2))
# delta : roseaux dorés, palmettos
dl = (W["delta"] * (1 - plage * 0.4)).astype(np.float32)
semer("roseau", dl * (0.25 + 0.6 * amas2), 14, (0.7, 1.4))
semer("roseau", ((W["delta"] > 0.3) * lisse(30, 8, dt) * 0.3 * ((genre == 1) | (genre == 2))).astype(np.float32), 15, (0.6, 1.1), dans_eau=True)
semer("palmette", dl * amas * 0.1, 22, (0.8, 1.3))
semer("saule", dl * lisse(0.18, 0.3, fbm(WX, WY, 300, 3, 0.55, 268)) * 0.3, 24, (0.6, 1.0))
# campagne, transitions et rive d'en face
reste = np.clip(1 - sum(W[k] for k in ("fjords", "geants", "monts", "gorges", "rouges", "lac", "pins", "prairies",
                                        "bayou", "delta", "alpin", "sec", "mouille")), 0, 1).astype(np.float32)
boq = lisse(0.04, 0.24, fbm(WX, WY, 520, 4, 0.6, 269))
semer("chene", reste * foret_b * boq * 0.75 * (1 - W["nord_rive"]), 22, (0.7, 1.2))
semer("pin_haut", reste * foret_b * boq * lisse(20, 80, alt) * 0.25, 23, (0.6, 1.0))
semer("cypres", W["nord_rive"] * foret_b * amas * 0.55, 24, (0.6, 1.1))
semer("chene", W["nord_rive"] * foret_b * amas2 * 0.35, 24, (0.6, 1.1))
# haies d'arbres entre les champs
semer("chene_vert", (m_champs * (((sfl2 % 384.0) < 14) * 0.5)).astype(np.float32), 26, (0.45, 0.75))
# plages : pins parasols en arrière des dunes
semer("pin_parasol", (plage_est * lisse(120, 220, dist_cote) * lisse(520, 300, dist_cote) * (falaise < 0.55)
                      * lisse(0.0, 0.2, fbm(WX, WY, 260, 3, 0.55, 270)) * 0.55 * (h < 30)).astype(np.float32), 23, (0.7, 1.25))
semer("palmette", (plage * plage_est * lisse(80, 160, dist_cote) * 0.07).astype(np.float32), 22, (0.6, 1.0))
# ville et jardins
g_ = m_garden.astype(np.float32)
libre_sauve = libre.copy()
semer("chene_vert", g_ * 0.55, 34, (0.55, 0.95))
semer("azalee", g_ * 0.3, 17, (0.7, 1.3))
semer("magnolia", g_ * 0.3, 27, (0.7, 1.1))


def pose(espece, x, y, ech, z=None, lacet=None):
    VEG.append(np.array([[E[espece], x, y, sol(x, y) if z is None else z, ech,
                          RNG.uniform(0, 6.283) if lacet is None else lacet]], np.float32))


# chênes de la place et des patios, bananiers
for s in np.arange(JACKSON - 80, JACKSON + 84, 26):
    for dd_ in (22, 100):
        p, a = vc(s, dd_)
        pose("magnolia", p[0], p[1], 0.62)
for k in range(220):
    s, dd_ = RNG.uniform(20, 1400), RNG.integers(0, 6) * 110 + RNG.uniform(42, 76)
    if abs(s - JACKSON) < 100 and dd_ < 220:
        continue
    p, a = vc(s, dd_)
    pose("bananier" if RNG.random() < 0.6 else "magnolia", p[0], p[1], RNG.uniform(0.5, 0.8))
for s in np.arange(-300, 1900, 27):                   # le long de la levée
    p, a = vc(max(0, min(s, 1420)), -26)
    if s < 0 or s > 1420:
        p = p + np.array([math.cos(a), math.sin(a)]) * (s if s < 0 else s - 1420)
    if a_sec(*p) and RNG.random() < 0.55:
        pose("chene_vert", p[0], p[1], 0.4)
# voûte du tramway (Garden District) et terre-plein de l'Esplanade
for s in np.arange(10, GDs[-1] - 5, 17):
    for dd_ in (188, 222):
        p, a = le_long(GD, GDs, s, dd_)
        if a_sec(*p):
            pose("chene_vert", p[0], p[1], RNG.uniform(0.75, 0.95))
esp = ROUTES3[0][0]
s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(esp[:, :2], axis=0), axis=1))])
for s in np.arange(20, 1500, 24):
    p = np.array([np.interp(s, s_, esp[:, 0]), np.interp(s, s_, esp[:, 1])])
    t = np.array([np.interp(s + 8, s_, esp[:, 0]), np.interp(s + 8, s_, esp[:, 1])]) - p
    t /= max(np.linalg.norm(t), 1e-6)
    for c_ in (-24, 24):
        q_ = p + np.array([-t[1], t[0]]) * c_
        if a_sec(*q_):
            pose("chene_vert", q_[0], q_[1], 0.55)
    if s < 1150 and RNG.random() < 0.55 - s / 2600:
        c_ = 55 if RNG.random() < 0.5 else -55
        q_ = p + np.array([-t[1], t[0]]) * c_
        if a_sec(*q_) and not occupe[ij(*q_)]:
            bati("maison", q_[0], q_[1], math.atan2(t[1], t[0]), 20, 13, 9)
# allée de chênes de la plantation
q, nn = bord_fleuve(-1500)
for s in np.arange(55, 470, 33):
    for c_ in (-38, 38):
        p = q + nn * s + np.array([-nn[1], nn[0]]) * c_
        pose("chene_vert", p[0], p[1], 1.05)
for k in range(70):
    p = maison + RNG.normal(0, 60, 2)
    if np.hypot(*(p - maison)) > 62 and a_sec(*p) and abs((p - q)[0] * nn[1] - (p - q)[1] * nn[0]) > 60:
        pose("magnolia" if RNG.random() < 0.6 else "azalee", p[0], p[1], RNG.uniform(0.6, 1.0))
# cathédrale de cyprès : double rangée serrée de part et d'autre du bayou
rb = RIVIERES[2]
i0 = int(len(rb["xy"]) * 0.41)
i1 = int(len(rb["xy"]) * 0.54)
for k in range(i0, i1, 2):
    p = rb["xy"][k]
    t = rb["xy"][k + 1] - rb["xy"][k - 1]
    t /= np.linalg.norm(t)
    w = rb["w"][k]
    for c_ in (-(w + 8), w + 8, -(w + 30), w + 30):
        q_ = p + np.array([-t[1], t[0]]) * (c_ + RNG.uniform(-4, 4))
        pose("cypres", q_[0], q_[1], RNG.uniform(1.25, 1.65))
# tapis de sarracénies au haut lieu
c_ = np.array(LIEUX["carnivores"]["xy"])
for k in range(900):
    p = c_ + RNG.normal(0, 55, 2)
    if a_sec(*p):
        pose("sarracenie", p[0], p[1], RNG.uniform(0.9, 1.5))
# iris et buissons autour du chêne aux monarques
c_ = np.array(LIEUX["monarques"]["xy"])
for k in range(1500):
    p = c_ + RNG.normal(0, 95, 2)
    if a_sec(*p) and np.hypot(*(p - c_)) > 45:
        pose(["lupin", "coreopsis", "rudbeckie", "marguerite"][int(RNG.integers(0, 4))], p[0], p[1], RNG.uniform(0.7, 1.2))
veg = np.concatenate(VEG)
sud.E = E
veg, BATI = sud.implanter(veg, BATI)
veg, BATI = villages.implanter(veg, BATI, E)
note("%d plantes et rochers" % len(veg))

# ------------------------------------------------------------------ 14. enregistrement
SORTIE.mkdir(parents=True, exist_ok=True)
MILIEUX = ["campagne", "alpin", "fjords", "geants", "monts", "gorges", "rouges", "lac", "pins", "prairies", "bayou", "delta", "plage",
           "champs", "ville", "sec", "mouille", "industrie", "faubourgs"]
pile = np.stack([np.full((NY, NX), 0.45, np.float32)] + [W[k] for k in MILIEUX[1:12]] + [plage * 1.2, m_champs * 1.5,
                 ((m_ville | m_jackson) * 2.0).astype(np.float32), W["sec"] * 1.05, W["mouille"] * 1.05])
milieu = np.argmax(pile, axis=0).astype(np.uint8)
del pile
sud.milieux(milieu, MILIEUX)
# ponts : portions des routes et du rail au-dessus de l'eau
PONTS = []
for genre_p, lignes in (("route", ROUTES3), ("rail", RAIL3), ("sentier", SENT3)):
    for c, sec in lignes:
        mouille = ~np.array([a_sec(*p[:2]) for p in c])
        lab, n = ndi.label(mouille)
        for k in range(1, n + 1):
            idx = np.flatnonzero(lab == k)
            a, b = max(idx[0] - 3, 0), min(idx[-1] + 3, len(c) - 1)
            i, j = ij(*c[idx[len(idx) // 2], :2])
            niv = float(eau[i, j]) if not np.isnan(eau[i, j]) else 0.0
            seg = c[a:b + 1, :2]
            za, zb = sol(*c[a, :2]), sol(*c[b, :2])
            zs = np.linspace(max(za, niv + 5), max(zb, niv + 5), len(seg))
            PONTS.append({"genre": genre_p, "pts": np.column_stack([seg, zs]).round(1).tolist(), "eau": niv})


def liste(c, pas=1):
    c = np.asarray(c)
    return np.round(c[::pas], 1).tolist() + ([np.round(c[-1], 1).tolist()] if (len(c) - 1) % pas else [])


ZONES = [(1, "Hautes montagnes", (-2.2, 4.25)), (2, "Fjords", (5.55, 3.2)), (3, "Forêt des géants", (-4.8, 2.35)),
         (4, "Monts de la Brume", (2.0, 2.85)), (5, "Gorges", (-2.15, 1.45)), (6, "Terres rouges", (-4.65, .55)),
         (7, "Grand lac", (-.55, .25)), (8, "Pinèdes et tourbières", (3.1, .9)), (9, "Prairies fleuries", (-2.15, -1.6)),
         (10, "Bayou", (3.15, -1.95)), (11, "Delta", (-5.0, -4.65)), (12, "Route du fleuve", (-2.0, -3.15)),
         (13, "Garden District", (.9, -3.15)), (14, "Vieux Carré", (2.6, -3.3)), (15, "Plages", (5.9, -1.35)),
         (16, "Zone industrielle", (4.15, -3.4)), (17, "Faubourgs", (2.75, -2.95))]
zones = []
for num_, nom, (x, y) in ZONES:
    zones.append({"num": num_, "nom": nom, "xy": [x * 1000, y * 1000], "z": sol(x * 1000, y * 1000)})

# chemins, sentiers et sentes sur toute la carte (tools/carte_sentiers.py)
note("réseau de chemins")
res = carte_sentiers.Reseau(SimpleNamespace(
    X0=X0, Y0=Y0, PAS=PAS, h=h, eau=eau, genre=genre, milieu=milieu, noms=MILIEUX, zone_de=ZONE_DE, bati=BATI,
    gd=[le_long(GD, GDs, s, 205)[0] for s in np.linspace(0, GDs[-1], 24)], lieux=LIEUX,
    pois=[p_ for p_ in donnees.points_interet() if p_.get("zone") != carte_iles.ZONE and not p_.get("relief")],       # « relief » : lieu né du relief travaillé (section 16)
    zones=zones, adoucir=adoucir,
    habites=villages.habites,
    existant=[c[:, :2] for c, s in ROUTES3] + [c[:, :2] for c, s in SENT3] + sud.rues + sud.chemins))
res.construire()
ouvrages, ponts_res = res.finir()
PONTS += ponts_res
col = res.peindre(col)
veg = res.degager(veg)
note("%d tracés, %.0f km, %d ouvrages, %d tours" % (len(res.traces), sum(t["long"] for t in res.traces) / 1000, len(ouvrages), res.tours))
TRANS = [("A", "Esplanade", ROUTES3[0][0], 0.16), ("B", "Avenue St. Charles", ROUTES3[2][0], 0.06),
         ("C", "Roustabout Landing", ROUTES3[2][0], 0.245), ("D", "Du bayou aux pinèdes", ROUTES3[0][0], 0.45),
         ("E", "Du fleuve aux prairies", ROUTES3[2][0], 0.75), ("F", "Montée vers les neiges", SENT3[0][0], 0.6)]
trans = []
for lettre, nom, c, f in TRANS:
    s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c[:, :2], axis=0), axis=1))])
    p = (float(np.interp(f * s_[-1], s_, c[:, 0])), float(np.interp(f * s_[-1], s_, c[:, 1])))
    trans.append({"lettre": lettre, "nom": nom, "xy": list(p), "z": sol(*p)})
sommets = [{"nom": n, "xy": [x * 1000, y * 1000], "z": sol(x * 1000, y * 1000)} for x, y, _h, _r, n in SOMMETS if n]
# surfaces
gy, gx = np.gradient(h, PAS)
pente = np.hypot(gx, gy)
km2 = PAS * PAS / 1e6
principal, nlab = ndi.label(terre | (~np.isnan(eau) & (genre != 1) & (genre != 2)))
tailles = np.bincount(principal.ravel())
tailles[0] = 0
grand = principal == int(np.argmax(tailles))
mur = (dar < 950) | (h > 1150)
surf = {"terre_totale": float(terre.sum() * km2), "principale": float(grand.sum() * km2),
        # à pied : terre ferme, sous 900 m, pente de moins de 45 degrés, hors eaux
        "parcourable": float((grand & np.isnan(eau) & (h < 900) & (pente < 1.0)).sum() * km2),
        "muraille": float((grand & mur).sum() * km2),
        "iles_et_delta": float((terre & ~grand).sum() * km2),
        "eau_interieure": float((((genre == 3) | (genre == 4) | (genre == 5) | (genre == 6)) & grand & ~mur).sum() * km2),
        "altitude_max": float(h.max())}
note("surfaces : " + ", ".join("%s %.1f" % kv for kv in surf.items()))
# Contrôle : les rivières descendent toujours
for r in RIVIERES:
    assert np.all(np.diff(r["z"]) <= 1e-6), r["nom"]

data = {
    "boite": [X0, Y0, X0 + (NX - 1) * PAS, Y0 + (NY - 1) * PAS], "pas": PAS, "nx": NX, "ny": NY,
    "surfaces": surf, "zones": zones, "lieux": LIEUX, "transitions": trans, "sommets": sommets,
    "rivieres": [{"nom": r["nom"], "pts": liste(np.column_stack([r["xy"], r["z"]]), 4), "w": liste(r["w"], 4)} for r in RIVIERES],
    "fleuve": liste(FLEUVE, 3), "arete": liste(ARETE_C, 4), "fjords": [liste(c, 4) for c in FJ],
    "routes": [liste(c, 3) for c, s in ROUTES3], "rail": [liste(c, 3) for c, s in RAIL3],
    "sentiers": [liste(c, 3) for c, s in SENT3], "ponts": PONTS,
    "quais": quais + [[[round(float(v), 1) for v in p] for p in q] for q in sud.quais],
    "gare": [liste(np.column_stack([c, [sol(*p) for p in c]]), 2) for c in sud.gare],
    "rues": [liste(c, 3) for c in sud.rues], "chemins": [liste(c, 3) for c in sud.chemins], "wagons": sud.wagons, "cheminees": sud.cheminees,
    "ville": {"poly": [list(map(float, p)) for p in ville_poly], "cathedrale": [float(CATHEDRALE[0]), float(CATHEDRALE[1]), ANG_CATH],
              "gd": [list(map(float, le_long(GD, GDs, s, 205)[0])) for s in np.linspace(0, GDs[-1], 24)],
              "maison": [float(maison[0]), float(maison[1]), float(math.atan2(nn[1], nn[0]))]},
    "bati_types": TYPES, "especes": ESP, "milieux": MILIEUX,
    "reseau": res.exporter(), "ouvrages": ouvrages,
    "rues_villages": [liste(c, 2) for c in villages.rues], "villages": villages.export(),
    "pirogues": [np.round(p, 1).tolist() for p in res.pirogues],
}
# ------------------------------------------------------------------ 15. les îles au large (tools/carte_iles.py)
# La carte ci-dessus est finie ; la grille est maintenant agrandie vers le large, sans rien déplacer.
note("îles au large")
MILIEUX.append("iles")
neige = np.dstack([np.clip(lim_tex / 4000.0, 0, 1), np.clip(W["rouges"], 0, 1), np.clip(W["gorges"], 0, 1)]).__mul__(255).astype(np.uint8)
iles = carte_iles.Iles(SimpleNamespace(X0=X0, Y0=Y0, PAS=PAS, h=h, eau=eau, genre=genre, col=col, ceau=ceau, neige=neige, milieu=milieu))
iles.relief()
veg, BATI, habitants = iles.peupler(veg, BATI, TYPES, E, [c[:, :2] for c, s in ROUTES3], [c[:, :2] for c, s in RAIL3],
                                    sud.rues + sud.chemins)
pois_ = [p_ for p_ in donnees.points_interet() if not p_.get("relief")]
quais_i, sentiers_i, ouvrages_i, barques, fiches_i = iles.relier(pois_, habitants)
veg = iles.degager(veg, sentiers_i)
iles.milieux(MILIEUX)
za = carte_iles.zone()
centre_ = fiches_i[0]["centre"]
zones.append({"num": za["num"], "nom": za["nom"], "xy": [float(centre_[0]), float(centre_[1])], "z": 4.0})
X0, Y0, NX, NY = iles.X0, iles.Y0, iles.NX, iles.NY
data.update({"boite": [X0, Y0, X0 + (NX - 1) * PAS, Y0 + (NY - 1) * PAS], "nx": NX, "ny": NY, "iles": fiches_i, "barques": barques,
             "limite_marge": iles.def_["cadre"]["marge_limite"]})
data["quais"] += quais_i
data["reseau"] += sentiers_i
data["ouvrages"] += ouvrages_i
data["rues_villages"] += [liste(c, 2) for c in habitants.rues]
data["villages"].update(habitants.export())
h, eau, genre, col, ceau, neige, milieu = iles.h, iles.eau, iles.genre, iles.col, iles.ceau, iles.neige, iles.milieu
note("%d îles, carte agrandie à %d x %d" % (len(fiches_i), NX, NY))

champs = {"h": h.astype(np.float32), "eau": eau.astype(np.float32), "genre": genre, "sol": col, "ceau": ceau, "neige": neige,
          "veg": veg.astype(np.float32), "bati": np.array(BATI, np.float32), "milieu": milieu}
# ------------------------------------------------------------------ 16. le relief travaillé et le train de montagne (tools/carte_relief.py)
# La carte est placée ; le terrain est maintenant sculpté dessous, et tout ce qui est posé suit. « --sans-relief » écrit la carte d'avant
# cette étape : la base sur laquelle régler le relief seul, en une minute, avec tools/carte_relief.py.
data = json.loads(json.dumps(data, ensure_ascii=False))
if "--sans-relief" not in sys.argv:
    data, champs = carte_relief.modeler(data, champs)
    h, eau, col, ceau = (champs[k] for k in ("h", "eau", "sol", "ceau"))
    note("relief")

(SORTIE / "monde.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
np.savez_compressed(SORTIE / "monde.npz", **champs)
note("monde.npz écrit")

if "--apercu" in sys.argv:
    z = np.where(np.isnan(eau), h, eau)
    gy, gx = np.gradient(z, PAS)
    n = np.dstack([-gx * 1.6, -gy * 1.6, np.ones_like(z)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    l = np.array([-0.6, 0.45, 0.66])
    l /= np.linalg.norm(l)
    om = np.clip(n @ l, 0, 1)
    img = np.where(np.isnan(eau)[..., None], col, ceau).astype(np.float32) * (0.35 + 0.95 * om)[..., None]
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)[::-1])
    d = ImageDraw.Draw(im)
    for c, s in ROUTES3:
        d.line([((p[0] - X0) / PAS, NY - 1 - (p[1] - Y0) / PAS) for p in c], fill=(250, 230, 180), width=2)
    for c, s in RAIL3:
        d.line([((p[0] - X0) / PAS, NY - 1 - (p[1] - Y0) / PAS) for p in c], fill=(30, 20, 20), width=2)
    for v in LIEUX.values():
        x, y = (v["xy"][0] - X0) / PAS, NY - 1 - (v["xy"][1] - Y0) / PAS
        d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=(255, 60, 60) if v["haut"] else (255, 255, 255))
    im.save(sys.argv[sys.argv.index("--apercu") + 1])
    note("aperçu")
