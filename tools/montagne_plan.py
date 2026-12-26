"""Zone montagneuse (région inventée d'allure appalachienne, les « Monts de la Brume ») : relief érodé, lac, torrent, cascade, sentiers, clairières,
emplacements des bâtiments, de la forêt, des rochers, de la vie. Graine fixe : même carte à chaque fois. Voir docs/MONTAGNE.md.

    python tools/montagne_plan.py            # out/montagne/plan/terrain.npz, Data/montagne/montagne.json et Data/montagne/inst/*.bin
    python tools/montagne_plan.py --carte    # en plus : out/montagne/plan/carte.png (relief ombré, eau, sentiers)

Repère : mètres, x vers l'est, y vers le nord, z = 0 à la surface du lac."""
import heapq
import json
import math
import sys
import time
import zlib
import struct
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
PLAN = RACINE / "out" / "montagne" / "plan"
DATA = RACINE / "unreal" / "VieuxCarre" / "Data" / "montagne"
T0 = time.time()


def log(*a):
    print("[plan]", *a, f"({time.time() - T0:.0f} s)", flush=True)


# ------------------------------------------------------------------ bruit
def _grille_alea(graine):
    r = np.random.default_rng(graine)
    a = r.random(512) * 2 * np.pi
    p = r.permutation(512)
    return np.cos(a), np.sin(a), np.concatenate([p, p])


_G = {g: _grille_alea(g) for g in range(12)}


def perlin(x, y, graine=0):
    """Bruit de gradient, environ [-1, 1] ; x, y tableaux (en cycles)."""
    gx, gy, p = _G[graine % 12]
    xi, yi = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    xf, yf = x - xi, y - yi
    u, v = xf * xf * xf * (xf * (xf * 6 - 15) + 10), yf * yf * yf * (yf * (yf * 6 - 15) + 10)
    out = 0
    for dx, wx in ((0, 1 - u), (1, u)):
        for dy, wy in ((0, 1 - v), (1, v)):
            h = p[(p[(xi + dx) & 511] + yi + dy) & 511]
            out = out + wx * wy * (gx[h] * (xf - dx) + gy[h] * (yf - dy))
    return out * 1.5


def fbm(x, y, ech, octaves=4, graine=0, gain=0.5):
    out, a, f, n = 0.0, 1.0, 1.0 / ech, 0.0
    for o in range(octaves):
        out = out + a * perlin(x * f + 17.3 * o, y * f - 9.1 * o, graine + o)
        n += a
        a *= gain
        f *= 2.03
    return out / n


def lisse(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ la forme d'ensemble
# crêtes parallèles (comme dans les Appalaches), axe légèrement tourné ; les plus lointaines sont les plus hautes pour se voir l'une derrière l'autre
ANGLE = math.radians(9.0)
CRETES = [          # position en travers (m, + au nord), hauteur, demi-largeur, graine
    (880, 360, 620, 1), (2350, 470, 640, 2), (4250, 640, 800, 3), (6500, 820, 900, 4), (8900, 1000, 1100, 5),
    (-800, 235, 520, 6), (-2250, 390, 640, 7), (-4100, 560, 780, 8), (-6300, 760, 900, 9), (-8800, 960, 1100, 10),
]
LAC = dict(c=(170.0, -20.0), a=270.0, b=150.0, angle=math.radians(12))


def base(x, y):
    """Altitude avant érosion."""
    wx = x + 260 * fbm(x, y, 1500, 3, 1) + 70 * fbm(x, y, 380, 3, 2)
    wy = y + 260 * fbm(x, y, 1500, 3, 3) + 70 * fbm(x, y, 380, 3, 4)
    u = wx * math.cos(ANGLE) + wy * math.sin(ANGLE)
    v = -wx * math.sin(ANGLE) + wy * math.cos(ANGLE)
    h = 6.0 + 14 * fbm(x, y, 420, 4, 5) + 0.012 * np.maximum(-u - 200, 0)          # le fond de vallée remonte vers l'ouest
    mont = np.zeros_like(x)
    for pos, haut, demi, g in CRETES:
        onde = 180 * fbm(u, u * 0 + g * 137.0, 1700, 3, g % 6)
        d = np.abs(v - pos - onde)
        prof = np.clip(1 - d / (demi * 1.5), 0, 1)
        prof = prof ** 1.55 * (0.82 + 0.18 * lisse(0.0, 0.7, prof))
        mod = 0.80 + 0.34 * fbm(u, u * 0 + g * 71.0, 1100, 3, (g + 2) % 6) + 0.12 * fbm(u, v, 380, 3, (g + 3) % 6)
        # cols : des échancrures qui laissent voir la crête de derrière
        col = 1 - 0.45 * np.exp(-((perlin(u / 1900.0 + g * 3.7, u * 0 + 0.5, g % 6) - 0.25) / 0.12) ** 2) * (abs(pos) > 1500)
        mont = np.maximum(mont, haut * prof * mod * col)
    # contreforts et ravins qui descendent des crêtes
    flanc = lisse(10, 160, mont)
    nervure = 1 - np.abs(fbm(wx, wy * 0.55, 420, 3, 6))
    mont = mont * (1 + 0.22 * (nervure - 0.72) * flanc) + 26 * fbm(wx, wy, 260, 4, 7) * flanc
    return h + mont


def erosion(H, pas, gouttes, graine=3, lot=40000, vie=70):
    """Érosion par gouttes (en lots vectorisés). H : mètres ; pas : taille d'une case en mètres."""
    r = np.random.default_rng(graine)
    n, m = H.shape
    Z = (H / pas).astype(np.float64)          # en cases
    plat = Z.ravel()
    for _ in range(gouttes // lot):
        px = r.random(lot) * (m - 3) + 1
        py = r.random(lot) * (n - 3) + 1
        dx, dy = np.zeros(lot), np.zeros(lot)
        eau, sed, vit = np.ones(lot), np.zeros(lot), np.ones(lot)
        vivant = np.ones(lot, bool)
        for pas_ in range(vie):
            ix, iy = px.astype(np.int64), py.astype(np.int64)
            fx, fy = px - ix, py - iy
            i00 = iy * m + ix
            a, b, c, d = plat[i00], plat[i00 + 1], plat[i00 + m], plat[i00 + m + 1]
            gx = (b - a) * (1 - fy) + (d - c) * fy
            gy = (c - a) * (1 - fx) + (d - b) * fx
            h0 = a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy
            dx, dy = dx * 0.25 - gx * 0.75, dy * 0.25 - gy * 0.75
            L = np.hypot(dx, dy)
            L[L < 1e-9] = 1
            dx, dy = dx / L, dy / L
            nx, ny = px + dx, py + dy
            dedans = (nx >= 1) & (nx < m - 2) & (ny >= 1) & (ny < n - 2) & vivant
            jx, jy = np.clip(nx, 0, m - 2).astype(np.int64), np.clip(ny, 0, n - 2).astype(np.int64)
            gx_, gy_ = np.clip(nx - jx, 0, 1), np.clip(ny - jy, 0, 1)
            j00 = jy * m + jx
            h1 = plat[j00] * (1 - gx_) * (1 - gy_) + plat[j00 + 1] * gx_ * (1 - gy_) + plat[j00 + m] * (1 - gx_) * gy_ + plat[j00 + m + 1] * gx_ * gy_
            dh = h1 - h0
            cap = np.maximum(-dh, 0.01) * vit * eau * 4.0
            depose = np.where(dh > 0, np.minimum(dh, sed), np.maximum(sed - cap, 0) * 0.3)
            creuse = np.where((dh <= 0) & (sed < cap), np.minimum((cap - sed) * 0.32, -dh), 0.0)
            creuse = np.minimum(creuse, 0.2)
            delta = np.where(dedans, depose - creuse, 0.0)
            for off, w in ((0, (1 - fx) * (1 - fy)), (1, fx * (1 - fy)), (m, (1 - fx) * fy), (m + 1, fx * fy)):
                np.add.at(plat, i00 + off, delta * w)
            sed = sed - depose + creuse
            vit = np.sqrt(np.maximum(vit * vit - dh * 4.0, 0.05))
            vit = np.minimum(vit, 4.0)
            eau *= 0.975
            vivant = dedans
            px, py = np.where(dedans, nx, px), np.where(dedans, ny, py)
    out = (plat.reshape(n, m) * pas).astype(np.float64)
    for _ in range(2):          # les ravins les plus fins font des dents : on les adoucit
        b = out.copy()
        b[1:-1, 1:-1] = (4 * out[1:-1, 1:-1] + 2 * (out[:-2, 1:-1] + out[2:, 1:-1] + out[1:-1, :-2] + out[1:-1, 2:]) + out[:-2, :-2] + out[2:, 2:] + out[2:, :-2] + out[:-2, 2:]) / 16
        out = b
    return out


class Grille:
    """Altitudes régulières : x = x0 + i*pas (colonnes), y = y0 + j*pas (lignes)."""

    def __init__(s, x0, y0, x1, y1, pas):
        s.x0, s.y0, s.pas = x0, y0, pas
        s.nx, s.ny = int(round((x1 - x0) / pas)) + 1, int(round((y1 - y0) / pas)) + 1
        s.x = x0 + pas * np.arange(s.nx)
        s.y = y0 + pas * np.arange(s.ny)
        s.X, s.Y = np.meshgrid(s.x, s.y)
        s.H = None

    def lire(s, x, y, A=None, cubique=False):
        A = s.H if A is None else A
        fx = np.clip((np.asarray(x, float) - s.x0) / s.pas, 0, s.nx - 1.001)
        fy = np.clip((np.asarray(y, float) - s.y0) / s.pas, 0, s.ny - 1.001)
        i, j = fx.astype(np.int64), fy.astype(np.int64)
        a, b = fx - i, fy - j
        if not cubique:
            return A[j, i] * (1 - a) * (1 - b) + A[j, i + 1] * a * (1 - b) + A[j + 1, i] * (1 - a) * b + A[j + 1, i + 1] * a * b

        def poids(t):          # B-spline : lisse, sans facettes
            return ((1 - t) ** 3 / 6, (3 * t ** 3 - 6 * t ** 2 + 4) / 6, (-3 * t ** 3 + 3 * t ** 2 + 3 * t + 1) / 6, t ** 3 / 6)
        out = 0
        wa, wb = poids(a), poids(b)
        for m_, q in enumerate(wb):
            for k_, p in enumerate(wa):
                out = out + q * p * A[np.clip(j + m_ - 1, 0, s.ny - 1), np.clip(i + k_ - 1, 0, s.nx - 1)]
        return out

    def pente(s):
        gy, gx = np.gradient(s.H, s.pas)
        return np.hypot(gx, gy), gx, gy


# ------------------------------------------------------------------ polylignes
def spline(pts, pas=2.0):
    """Catmull-Rom rééchantillonnée tous les `pas` mètres."""
    P = np.array(pts, float)
    P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        n = max(2, int(np.linalg.norm(p2 - p1) / pas * 1.5))
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-2])
    out = np.array(out)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(out, axis=0), axis=1))])
    s = np.arange(0, d[-1], pas)
    return np.stack([np.interp(s, d, out[:, k]) for k in range(out.shape[1])], 1)


def distance_ligne(g, P, rayon, valeurs=()):
    """Sur la grille g : distance à la polyligne P (échantillonnée finement), à moins de `rayon` ; et, au point le plus proche, chaque tableau de `valeurs`."""
    D = np.full((g.ny, g.nx), 1e9)
    V = [np.zeros((g.ny, g.nx)) for _ in valeurs]
    k = int(rayon / g.pas) + 2
    for n, (px, py) in enumerate(P[:, :2]):
        i, j = int(round((px - g.x0) / g.pas)), int(round((py - g.y0) / g.pas))
        if not (-k <= i < g.nx + k and -k <= j < g.ny + k):
            continue
        a, b, c, d = max(i - k, 0), min(i + k + 1, g.nx), max(j - k, 0), min(j + k + 1, g.ny)
        dd = np.hypot(g.x[a:b][None, :] - px, g.y[c:d][:, None] - py)
        m = dd < D[c:d, a:b]
        D[c:d, a:b] = np.where(m, dd, D[c:d, a:b])
        for q, val in zip(V, valeurs):
            q[c:d, a:b] = np.where(m, val[n], q[c:d, a:b])
    return (D, V) if valeurs else D


def astar(g, depart, but, interdit, raide=0.16):
    """Sentier : le moins fatigant entre deux points (les lacets viennent du coût de la pente)."""
    pas = g.pas
    H = g.H
    voisins = [(dx, dy, math.hypot(dx, dy) * pas) for dx in range(-2, 3) for dy in range(-2, 3) if (dx, dy) != (0, 0) and math.gcd(abs(dx), abs(dy)) == 1]
    ij = lambda p: (int(round((p[0] - g.x0) / pas)), int(round((p[1] - g.y0) / pas)))
    def libre(c):
        i, j = c
        if not interdit[j, i]:
            return c
        J, I = np.nonzero(~interdit)
        k = int(np.argmin((I - i) ** 2 + (J - j) ** 2))
        return int(I[k]), int(J[k])
    s, t = libre(ij(depart)), libre(ij(but))
    cout = {s: 0.0}
    pere = {}
    tas = [(0.0, s)]
    while tas:
        _, c = heapq.heappop(tas)
        if c == t:
            break
        i, j = c
        hc, cc = H[j, i], cout[c]
        for dx, dy, L in voisins:
            a, b = i + dx, j + dy
            if not (0 <= a < g.nx and 0 <= b < g.ny) or interdit[b, a]:
                continue
            p = abs(H[b, a] - hc) / L
            v = cc + L * (1 + (p / raide) ** 2 * 1.5 + (25 if p > 0.42 else 0))
            if v < cout.get((a, b), 1e18):
                cout[(a, b)] = v
                pere[(a, b)] = c
                heapq.heappush(tas, (v + math.hypot(t[0] - a, t[1] - b) * pas * 1.05, (a, b)))
    if t not in pere:
        raise RuntimeError(f"pas de sentier de {depart} à {but}")
    ch = [t]
    while ch[-1] != s:
        ch.append(pere[ch[-1]])
    P = np.array([(g.x0 + i * pas, g.y0 + j * pas) for i, j in ch[::-1]], float)
    for _ in range(3):
        P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
    return P


# ------------------------------------------------------------------ eau et lieux
TORRENT = [(-1900, -60), (-1350, 20), (-980, -10), (-760, -75), (-560, -20), (-420, 40), (-290, 5), (-180, -25), (-70, -15), (20, -15)]
EMISSAIRE = [(390, -15), (520, -70), (640, -40), (780, -110), (940, -90), (1150, -160), (1600, -140), (2300, -220)]
RUISSEAU_HAUT = [(455, 780), (490, 640), (430, 520), (455, 420), (438, 330), (430, 268)]          # descend de la crête jusqu'à la lèvre de la cascade
# la chute en trois ressauts : (décalage en y depuis la lèvre, altitude de l'eau) ; le terrain suit, un peu en retrait
CHUTE = dict(levre=(430.0, 262.0), pied=(428.0, 228.0),
             profil=[(1.6, None), (0.0, -0.5), (-1.3, 36.6), (-4.8, 35.9), (-6.3, 25.4), (-9.6, 24.7), (-11.6, 13.55)])
RUISSEAU_BAS = [(428, 222), (400, 185), (420, 140), (380, 105), (320, 80)]

BELVEDERE = (-235.0, 505.0)
# le moulin est au bord du torrent : un seuil de pierres retient l'eau en amont (altitude « amont »), le bief y prend sa source,
# la roue la rend à la rivière, qui repart plus bas (« aval ») ; le torrent file droit vers l'est devant le moulin
BARRAGE = dict(x=-548.0, y=-20.0, amont=54.3, aval=51.5)
LIEUX = dict(
    depart=(-930.0, -95.0), moulin=(-539.0, -28.8), cabane=(-128.0, -150.0), cabane2=(-330.0, 120.0), cabane3=(250.0, -330.0), chapelle=(45.0, -345.0),
    ponton=(2.0, -163.0), chute=(428.0, 196.0), belvedere=BELVEDERE, crete=(-600.0, 660.0), sud=(330.0, -470.0))
CLAIRIERES = [((45, -340), 95), ((-150, -185), 55), ((-860, -110), 75), ((300, -320), 60), ((-525, -50), 34), ((-524, -3), 24), ((-550, -20), 22), ((-330, 130), 30), ((-210, 40), 55), ((250, -178), 32), ((8, -178), 30)]


def lac_dist(x, y):
    """Distance signée approximative à la rive (négative dans le lac)."""
    cx, cy = LAC["c"]
    ca, sa = math.cos(LAC["angle"]), math.sin(LAC["angle"])
    u = (x - cx) * ca + (y - cy) * sa
    v = -(x - cx) * sa + (y - cy) * ca
    q = np.hypot(u / LAC["a"], v / LAC["b"])
    bord = 1 + 0.20 * fbm(x, y, 130, 4, 8) + 0.07 * fbm(x, y, 40, 3, 9)
    return (q / bord - 1) * LAC["b"]


def relief():
    loin = Grille(-9600, -9600, 9600, 9600, 16.0)
    loin.H = base(loin.X, loin.Y)
    log("relief de base", loin.H.shape)
    loin.H = erosion(loin.H, loin.pas, 900_000)
    log("érosion au loin")
    milieu = Grille(-3200, -3200, 3200, 3200, 8.0)
    milieu.H = loin.lire(milieu.X, milieu.Y, cubique=True) + 2.5 * fbm(milieu.X, milieu.Y, 90, 4, 10) * lisse(8, 60, loin.lire(milieu.X, milieu.Y))
    milieu.H = erosion(milieu.H, milieu.pas, 500_000, graine=5, vie=50)
    log("érosion au milieu")
    # les Appalaches sont de vieilles montagnes rondes : au-delà de la zone qu'on approche, les crêtes perdent leurs dents
    # (après le calcul du milieu, qui ne change donc pas : mêmes sentiers, mêmes points de vue)
    b = loin.H.copy()
    for _ in range(22):
        b[1:-1, 1:-1] = (4 * b[1:-1, 1:-1] + 2 * (b[:-2, 1:-1] + b[2:, 1:-1] + b[1:-1, :-2] + b[1:-1, 2:]) + b[:-2, :-2] + b[2:, 2:] + b[2:, :-2] + b[:-2, 2:]) / 16
    k = lisse(3200, 4600, np.maximum(np.abs(loin.X), np.abs(loin.Y)))
    loin.H = loin.H * (1 - k) + b * k
    # les vallées filaient jusqu'au bord : une bande plate à l'horizon. Des collines ferment le tour.
    k = lisse(6600, 8800, np.maximum(np.abs(loin.X), np.abs(loin.Y)))
    cible = 430 + 330 * fbm(loin.X, loin.Y, 1100, 3, 5)
    loin.H = loin.H + k * np.maximum(cible - loin.H, 0.0)
    return loin, milieu


def sculpte(g, fin):
    """Lac, cascade, belvédère en falaise sur la grille g (mêmes formules à toutes les finesses)."""
    X, Y = g.X, g.Y
    H = g.H
    # belvédère : replat sur un éperon, falaise au sud
    bx, by = BELVEDERE
    d = np.hypot(X - bx, (Y - by) * 1.25) + 22 * fbm(X, Y, 55, 3, 9)
    z0 = 150.0
    dal = lisse(95, 24, d)
    H = H * (1 - dal) + (z0 + 0.6 * fbm(X, Y, 14, 3, 1)) * dal
    bord = by - 14 + 10 * fbm(X, Y * 0, 45, 3, 2) + 3 * fbm(X, Y, 11, 3, 3)
    large = np.abs(X - bx) + 55 * fbm(X, Y, 90, 4, 4)
    falaise = lisse(150, 35, large) * lisse(0, 5.5, bord - Y) * lisse(175, 60, bord - Y + 30 * fbm(X, Y, 60, 3, 1))
    bas = z0 - 52 - 0.55 * np.maximum(bord - Y - 6, 0)
    H = np.where((Y < bord) & (falaise > 0), H * (1 - falaise) + np.minimum(H, bas + 5 * fbm(X, Y, 18, 4, 5)) * falaise, H)
    # la cascade : une marche de rocher de 30 m en travers du ruisseau, et sa vasque
    lx, ly = CHUTE["levre"]
    haut, pied = 46.0, 15.0
    larg = np.abs(X - lx) + 22 * fbm(X, Y, 40, 4, 6)
    zone = lisse(105, 24, larg) * lisse(95, 26, np.abs(Y - (ly - 8)) + 18 * fbm(X, Y, 45, 3, 5))
    # trois bancs de rocher : le bord de chacun est gauchi, et recule sur les côtés de la coulée
    Yg = Y - 0.09 * np.maximum(np.abs(X - lx) - 6, 0) - 2.2 * fbm(X, Y * 0, 9, 3, 7)
    dYg = Yg - ly
    bancs = np.where(dYg > -0.4, haut + 0.30 * np.maximum(Y - ly, 0) + 0.25 * np.maximum(np.abs(X - lx) - 9, 0),
                     np.where(dYg > -5.6, 34.7 + 1.6 * fbm(X, Y, 7, 3, 2), np.where(dYg > -10.4, 23.4 + 1.8 * fbm(X, Y, 8, 3, 4), pied + 0.04 * np.maximum(Y - (ly - 40), 0))))
    H = H * (1 - zone) + bancs * zone
    vasque = np.hypot(X - lx, (Y - (ly - 24)) * 1.15)
    H = np.where(vasque < 17, np.minimum(H, pied - 3.4 * lisse(17, 8, vasque) + 0.2), H)
    au_pied = np.hypot(X - lx, (Y - (ly - 15)) * 1.1)          # la vasque remonte jusqu'au pied de la chute
    H = np.where((au_pied < 14) & (dYg < -10.6), np.minimum(H, pied - 3.4 * lisse(14, 6, au_pied) + 0.2), H)
    # le lac : berges douces (grèves) puis fond jusqu'à 11 m
    dl = lac_dist(X, Y)
    berge = lisse(55, 0, dl)
    H = H * (1 - berge) + np.minimum(H, 0.9 + np.maximum(dl, 0) * 0.07) * berge
    H = np.where(dl < 0, -0.35 - 10.5 * lisse(0, 90, -dl) + 0.5 * fbm(X, Y, 25, 3, 8) * lisse(0, 20, -dl), H)
    g.H = H
    return g


def cours_eau(g, pts, z0, z1, largeur, pas=2.0, profondeur=1.0, suit=True):
    """Profil d'un cours d'eau : suit le terrain en ne remontant jamais, de z0 à z1. Renvoie (N, 4) : x, y, z de l'eau, demi-largeur."""
    P = spline(pts, pas)
    n = len(P)
    t = np.linspace(0, 1, n)
    if suit:
        z = g.lire(P[:, 0], P[:, 1]) - 0.6
        for _ in range(60):
            z[1:-1] = (z[:-2] + 2 * z[1:-1] + z[2:]) / 4
        z = np.minimum.accumulate(z)
        if z0 is not None:
            z = np.minimum(z, z0 - (z0 - z1) * t * 0.02)
        z = np.maximum(z, z1 + (1 - t) * 0.05)
    else:
        z = z0 + (z1 - z0) * t
    w = largeur * (1 + 0.35 * fbm(np.arange(n) * pas, np.zeros(n), 23, 3, 9))
    hors = lac_dist(P[:, 0], P[:, 1]) > -5          # le lit s'arrête au lac
    return np.stack([P[:, 0], P[:, 1], z, w], 1)[hors]


def meandre(pts, amp, longueur, graine=6):
    """Points d'un cours d'eau sinueux : la ligne de `pts`, déportée de côté par des boucles irrégulières (nulles aux deux bouts)."""
    P = spline(pts, 1.0)
    t = np.gradient(P, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
    n = np.stack([-t[:, 1], t[:, 0]], 1)
    s = np.arange(len(P), dtype=float)
    z0 = np.zeros(len(P))
    phase = s * 2 * math.pi / longueur + 2.6 * fbm(s, z0, 85, 3, graine)
    d = (np.sin(phase) + 0.38 * np.sin(phase * 2.3 + 1.7)) * (0.75 + 0.55 * np.abs(fbm(s, z0 + 7.0, 130, 2, graine + 1)))
    d = d * amp * lisse(0, 110, s) * lisse(s[-1], s[-1] - 70, s)
    return P + n * d[:, None]


def torrent_profil(g, pts, graine=17):
    """Le torrent : méandres, pente d'au moins 1,2 %, escalier de plats et de ressauts, largeur qui se resserre aux ressauts et s'ouvre en vasques.
    Renvoie (N, 4) tous les mètres environ, et les ressauts (indice, hauteur)."""
    P = spline(meandre(pts, 8.5, 74.0).tolist(), 1.0)
    droit = lisse(-602.0, -568.0, P[:, 0]) * lisse(-490.0, -520.0, P[:, 0])          # le bief du moulin : un cours droit
    P[:, 1] = P[:, 1] * (1 - droit) + BARRAGE["y"] * droit
    n = len(P)
    s = np.arange(n, dtype=float)
    z = g.lire(P[:, 0], P[:, 1]) - 0.6
    for _ in range(200):
        z[1:-1] = (z[:-2] + 2 * z[1:-1] + z[2:]) / 4
    for i in range(1, n):
        z[i] = min(z[i], z[i - 1] - 0.012)
    z = np.maximum(z, (1 - s / s[-1]) * 0.05)
    r = np.random.default_rng(graine)
    zs = z.copy()
    bouts, i = [], 0
    while i < n - 8:
        j = min(n - 1, i + int(r.uniform(7, 22)))
        za, zb = z[i], z[j]
        k = j - 2
        u = np.clip((s[i:j] - s[i]) / max(1.0, s[k] - s[i]), 0, 1)
        plat = za - (za - zb) * 0.12 * u
        chute = lisse(s[k] - 0.2, s[j] + 0.01, s[i:j])
        zs[i:j] = plat * (1 - chute) + zb * chute
        if za - zb > 0.12:
            bouts.append((k, float(za - zb)))
        i = j
    zs = np.minimum.accumulate(zs)
    kb = int(np.argmin(np.hypot(P[:, 0] - BARRAGE["x"], P[:, 1] - BARRAGE["y"])))          # le seuil : retenue plate, chute franche
    zs[:kb + 1] = np.maximum(zs[:kb + 1], BARRAGE["amont"])
    zs[kb + 1:] = np.minimum(zs[kb + 1:], BARRAGE["aval"] - 0.0015 * np.arange(n - kb - 1))
    bouts = [(k, float(zs[max(k - 1, 0)] - zs[min(k + 3, n - 1)])) for k, _ in bouts if abs(k - kb) > 6]
    bouts = [(k, h) for k, h in bouts if h > 0.12]
    w = 3.0 * (1 + 0.55 * fbm(s, np.zeros(n), 31, 3, 9) + 0.2 * fbm(s, np.zeros(n), 9, 2, 4))
    for k, h in bouts:          # étranglement à la lèvre, vasque élargie en dessous
        a = np.arange(max(0, k - 5), min(n, k + 14))
        w[a] *= 1 - 0.22 * np.exp(-((a - k) / 2.5) ** 2) + 0.34 * np.exp(-((a - k - 6) / 3.5) ** 2)
    for large, de, a0 in ((5.2, -48.0, 2.0), (4.3, 2.0, 24.0)):          # la retenue, puis la vasque sous la roue
        f_ = lisse(de - 8.0, de + 4.0, s - kb) * lisse(a0 + 8.0, a0 - 2.0, s - kb)
        w = w * (1 - f_) + large * f_
    hors = lac_dist(P[:, 0], P[:, 1]) > -5
    C = np.stack([P[:, 0], P[:, 1], zs, w], 1)[hors]
    return C, [(k, h) for k, h in bouts if k < len(C) - 4]


def creuse_torrent(g, C, berge=True):
    """Lit du torrent : fond inégal (mouilles sous les ressauts, hauts-fonds), berges basses et cassées, fond de vallon large et doux."""
    zl = np.convolve(np.pad(C[:, 2], 30, mode="edge"), np.ones(61) / 61, mode="valid")          # les berges ne sautent pas avec l'eau au seuil
    D, (Z, W, ZL) = distance_ligne(g, C, 46.0, (C[:, 2], C[:, 3], zl))
    q = D / np.maximum(W, 0.1)
    fond = Z - 0.72 * lisse(1.2, 0.1, q) * (1 + 0.6 * fbm(g.X, g.Y, 9, 3, 5)) + 0.08 + 0.28 * fbm(g.X, g.Y, 3.3, 3, 8) * lisse(0.1, 0.6, q)
    Zr = Z + (ZL - Z) * lisse(1.0, 16.0, D - W)
    cible = Zr + 0.12 + np.maximum(D - W, 0) * 0.17 + 0.9 * fbm(g.X, g.Y, 8, 3, 3) * lisse(0.0, 4.0, D - W) + 1.6 * np.maximum(fbm(g.X, g.Y, 27, 3, 1), 0) * lisse(2.0, 9.0, D - W)
    k = lisse(44.0, W * 1.6 + 2, D)
    autour = g.H * (1 - k) + np.minimum(np.maximum(g.H, Zr + 0.15), cible) * k
    g.H = np.where(D < W * 1.1, np.minimum(np.minimum(g.H, fond + 3.0), fond), np.where(D < 45.0, autour, g.H))
    return D, W


def creuse(g, C, profondeur=1.1, berge=2.2):
    """Creuse le lit d'un cours d'eau C dans la grille (fond sous l'eau, berges raccordées)."""
    D, (Z, W) = distance_ligne(g, C, 40.0, (C[:, 2], C[:, 3]))
    fond = Z - profondeur * lisse(1.25, 0.2, D / np.maximum(W, 0.1)) + 0.15
    bord = lisse(W * 2.6 + 6, W * 0.9, D)
    lit = D < W * 1.15
    rive = Z + 0.25 + np.maximum(D - W, 0) / berge * 0.55
    g.H = np.where(lit, np.minimum(g.H, fond), np.where(bord > 0, g.H * (1 - bord) + np.minimum(np.maximum(g.H, Z + 0.2), rive + 1.2) * bord, g.H))
    return D, W


def aplatit(g, x, y, r, z=None, raccord=8.0):
    d = np.hypot(g.X - x, g.Y - y)
    if z is None:
        z = float(np.median(g.lire(x + r * 0.7 * np.cos(np.arange(8) * 0.785), y + r * 0.7 * np.sin(np.arange(8) * 0.785))))
    k = lisse(r + raccord, r, d)
    g.H = g.H * (1 - k) + z * k
    return z


def png(f, a):
    h, w = a.shape[:2]
    brut = b"".join(b"\0" + a[j].tobytes() for j in range(h))

    def bloc(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    Path(f).write_bytes(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + bloc(b"IDAT", zlib.compress(brut, 6)) + bloc(b"IEND", b""))


# ------------------------------------------------------------------ semis
def semis(x0, y0, x1, y1, pas, graine, secoue=0.8):
    """Points en quinconce secoués (distance minimale assurée à peu près)."""
    r = np.random.default_rng(graine)
    nx, ny = int((x1 - x0) / pas), int((y1 - y0) / (pas * 0.866))
    X, Y = np.meshgrid(x0 + pas * np.arange(nx), y0 + pas * 0.866 * np.arange(ny))
    X = X + (np.arange(ny) % 2)[:, None] * pas * 0.5
    X = X + (r.random(X.shape) - 0.5) * pas * secoue
    Y = Y + (r.random(Y.shape) - 0.5) * pas * secoue
    return X.ravel(), Y.ravel(), r


class Lots:
    """Copies par maillage : x, y, z, lacet (degrés du plan), échelle, teinte (0 à 1)."""

    def __init__(s):
        s.d = {}

    def ajoute(s, nom, x, y, z, lacet, ech, teinte=None, incl=None):
        x = np.atleast_1d(x)
        if not len(x):
            return
        n = len(x)
        un = lambda v, d: np.broadcast_to(np.asarray(d if v is None else v, np.float32), (n,))
        a = np.stack([x.astype(np.float32), np.asarray(y, np.float32) * np.ones(n), np.asarray(z, np.float32) * np.ones(n), un(lacet, 0), un(ech, 1), un(teinte, 0.5), un(incl, 0)], 1).astype(np.float32)
        s.d.setdefault(nom, []).append(a)

    def ecrit(s, dossier):
        dossier.mkdir(parents=True, exist_ok=True)
        for f in dossier.glob("*.bin"):
            f.unlink()
        total = {}
        for nom, L in s.d.items():
            a = np.concatenate(L)
            a.tofile(dossier / f"{nom}.bin")
            total[nom] = len(a)
        return total


def main():
    PLAN.mkdir(parents=True, exist_ok=True)
    DATA.mkdir(parents=True, exist_ok=True)
    loin, milieu = relief()
    sculpte(loin, False)
    sculpte(milieu, False)

    # la zone où l'on marche, à 2 m
    pres = Grille(-1280, -832, 1152, 1088, 2.0)
    pres.H = milieu.lire(pres.X, pres.Y, cubique=True)
    rugo = lisse(4, 40, pres.H)
    pres.H = pres.H + 0.9 * fbm(pres.X, pres.Y, 23, 4, 11) * rugo + 0.22 * fbm(pres.X, pres.Y, 6, 3, 2)
    sculpte(pres, True)
    log("zone praticable")

    # cours d'eau
    ruisseau_haut = cours_eau(pres, RUISSEAU_HAUT, None, 46.0, 2.3, profondeur=0.6)
    ruisseau_haut[:, 2] = np.maximum(ruisseau_haut[:, 2], 46.0 + np.linspace(3.0, 0.0, len(ruisseau_haut)))
    ruisseau_bas = cours_eau(pres, RUISSEAU_BAS, 13.2, 0.0, 2.2)
    # le ruisseau de la vasque finissait par un mur d'eau au bord du lac : il descend maintenant sur ses 70 derniers mètres
    reste = np.concatenate([np.cumsum(np.linalg.norm(np.diff(ruisseau_bas[::-1, :2], axis=0), axis=1))[::-1], [0.0]])
    ruisseau_bas[:, 2] = np.minimum(ruisseau_bas[:, 2], 13.2 * np.clip(reste / 70.0, 0.0, 1.0) ** 1.15)
    torrent, marches = torrent_profil(milieu, TORRENT)
    emissaire = cours_eau(milieu, EMISSAIRE, -0.02, -14.0, 4.0)
    d_lit, w_lit = creuse_torrent(pres, torrent)
    lit = pres.H.copy()
    creuse_torrent(milieu, torrent)
    for C, p in ((emissaire, 1.2), (ruisseau_bas, 0.9), (ruisseau_haut, 0.7)):
        creuse(pres, C, p)
        creuse(milieu, C, p, berge=1.0)
    # le lac garde son fond malgré les ruisseaux
    log("cours d'eau")

    # replats des bâtiments
    zb = {}
    for nom, r in (("moulin", 9), ("cabane", 10), ("cabane2", 6), ("cabane3", 6), ("chapelle", 11), ("depart", 14)):
        x, y = LIEUX[nom]
        # le moulin : son plancher se règle sur la rivière, pas sur le terrain
        zb[nom] = aplatit(pres, x, y, 6.5, BARRAGE["aval"] + 1.15, raccord=6.0) if nom == "moulin" else aplatit(pres, x, y, r)
    zb["belvedere"] = float(pres.lire(*BELVEDERE))

    # sentiers
    nav = Grille(pres.x0, pres.y0, pres.x0 + pres.nx * 2 - 2, pres.y0 + pres.ny * 2 - 2, 8.0)
    nav.H = pres.lire(nav.X, nav.Y)
    interdit = (lac_dist(nav.X, nav.Y) < 6) | ((np.abs(nav.X - 428) < 45) & (nav.Y > 205) & (nav.Y < 285))
    bx, by = BELVEDERE
    interdit |= (nav.X > -606) & (nav.X < -500) & (np.abs(nav.Y - BARRAGE["y"]) < 10)          # pas de sentier à travers la retenue ni la roue
    interdit |= (np.abs(nav.X - bx) < 90) & (nav.Y < by - 18) & (nav.Y > by - 110)
    Lx = LIEUX
    # les sentiers vont à la porte des bâtiments, pas à travers eux : (lieu, cap de la façade en degrés, distance)
    portes = {n: (Lx[n][0] + d * math.sin(math.radians(c)), Lx[n][1] - d * math.cos(math.radians(c))) for n, c, d in
              (("moulin", 90.0, 7.0), ("cabane", 122.0, 5.5), ("cabane2", -35.0, 5.5), ("cabane3", 160.0, 5.5), ("chapelle", 12.0, 8.0))}
    batis = {n: (Lx[n], r) for n, r in (("moulin", 6.5), ("cabane", 5.0), ("cabane2", 5.0), ("cabane3", 5.0), ("chapelle", 7.0))}
    Lx = {**LIEUX, **portes}
    trajets = [("depart", "moulin", [Lx["depart"], (-720, -115), (-546, -54), Lx["moulin"]]),
               ("lac", "cabane", [Lx["moulin"], (-330, -85), (-150, -128), Lx["cabane"]]),
               ("rive", "ponton", [Lx["cabane"], (-55, -165), Lx["ponton"]]),
               ("chapelle", "chapelle", [Lx["cabane"], (-60, -260), Lx["chapelle"]]),
               ("tour", "cascade", [Lx["chapelle"], Lx["cabane3"], (470, -230), (560, -60), (510, 80), (455, 160), Lx["chute"]]),
               ("montee", "belvedere", [Lx["moulin"], (-480, -44), (-420, 40), Lx["cabane2"], (-280, 270), (-330, 420), (BELVEDERE[0] - 30, BELVEDERE[1] + 25), BELVEDERE]),
               ("crete", "crete", [BELVEDERE, (-420, 600), Lx["crete"]])]
    sentiers = []
    for nom, _, etapes in trajets:
        P = None
        for a, b in zip(etapes, etapes[1:]):
            q = astar(nav, a, b, interdit)
            P = q if P is None else np.vstack([P, q[1:]])
        P = spline(P[::2].tolist() + [P[-1].tolist()], 1.5)
        for (cx, cy), r in batis.values():
            d = np.hypot(P[:, 0] - cx, P[:, 1] - cy)
            k_ = d < r
            P[k_] = np.array((cx, cy)) + (P[k_] - (cx, cy)) * (r / np.maximum(d[k_], 0.1))[:, None]
        sol = pres.lire(P[:, 0], P[:, 1])
        z = sol.copy()
        for _ in range(120):          # adouci, sans jamais quitter le sol de plus de 90 cm : pas de chaussée en remblai
            z[1:-1] = (z[:-2] + 2 * z[1:-1] + z[2:]) / 4
            z = np.clip(z, sol - 0.9, sol + 0.9)
        sentiers.append((nom, np.stack([P[:, 0], P[:, 1], z], 1)))
    tous = np.concatenate([p for _, p in sentiers])
    # ponts : là où un sentier traverse un cours d'eau
    ponts = []
    for nom, P in sentiers:
        for C in (torrent, emissaire, ruisseau_bas):
            d = np.hypot(P[:, 0, None] - C[None, :, 0], P[:, 1, None] - C[None, :, 1]).min(1)
            sur = d < C[:, 3].mean() + 0.6
            i = 0
            while i < len(P):
                if sur[i]:
                    j = i
                    while j + 1 < len(P) and sur[j + 1]:
                        j += 1
                    a, b = P[max(i - 3, 0)], P[min(j + 3, len(P) - 1)]
                    milieu_ = (a + b) / 2
                    if not any(np.hypot(*(np.array(q["p"][:2]) - milieu_[:2])) < 25 for q in ponts):
                        ze = float(C[np.argmin(np.hypot(C[:, 0] - milieu_[0], C[:, 1] - milieu_[1])), 2])
                        za, zb_ = float(pres.lire(a[0], a[1])), float(pres.lire(b[0], b[1]))
                        ponts.append(dict(p=[float(milieu_[0]), float(milieu_[1]), float(max(za, zb_, ze + 0.9))], cap=math.atan2(b[1] - a[1], b[0] - a[0]),
                                          long=float(np.hypot(b[0] - a[0], b[1] - a[1])), sentier=nom))
                    i = j + 1
                else:
                    i += 1
    Ds, (Zs,) = distance_ligne(pres, tous, 9.0, (tous[:, 2],))
    eau_pres = np.zeros_like(pres.H, bool)
    for C in (torrent, emissaire, ruisseau_bas, ruisseau_haut):
        eau_pres |= distance_ligne(pres, C, 14.0) < np.mean(C[:, 3]) * 1.15
    k = lisse(3.2 + 2.0 * np.minimum(np.abs(Zs - pres.H), 2.5), 1.0, Ds) * ~eau_pres * (lac_dist(pres.X, pres.Y) > 1)
    pres.H = pres.H * (1 - k) + Zs * k
    for nom, r in (("moulin", 6), ("cabane", 10), ("cabane2", 5), ("cabane3", 5), ("chapelle", 9)):          # les replats, après les sentiers
        aplatit(pres, *LIEUX[nom], r, zb[nom], raccord=6.0 if nom == "moulin" else 10.0)
    pres.H = np.where((d_lit < w_lit + 0.3) & (np.abs(pres.X - BARRAGE["x"]) < 60), np.minimum(pres.H, lit), pres.H)          # ni replat ni sentier dans le lit
    # au seuil, le terrain (maille de 2 m) descend sous le mur et non devant : sinon son talus masque la nappe d'eau
    seuil = (np.abs(pres.X - BARRAGE["x"]) < 1.0) & (np.abs(pres.Y - BARRAGE["y"]) < 6.2)
    pres.H = np.where(seuil, np.minimum(pres.H, BARRAGE["aval"] - 0.7), pres.H)
    # la retenue s'approfondit contre le seuil ; au nord, la berge reste au-dessus de la retenue puis descend en pente, au lieu d'un mur de terre
    dx, dy = pres.X - BARRAGE["x"], pres.Y - BARRAGE["y"]
    pres.H = np.where((dx > -4.5) & (dx < -1.0) & (np.abs(dy) < 5.6), np.minimum(pres.H, BARRAGE["amont"] - 1.6), pres.H)
    haut_ = BARRAGE["amont"] + 0.25
    bas_ = pres.lire(np.full_like(pres.X, BARRAGE["x"] + 9.0), pres.Y)
    nord = (dx > -7) & (dx < 9) & (dy > 6.4) & (dy < 16)
    t_ = np.clip(dx / 9.0, 0, 1)
    pres.H = np.where(nord, np.where(dx <= 0, np.maximum(pres.H, haut_), haut_ * (1 - t_) + np.minimum(bas_, haut_) * t_), pres.H)
    for q in sentiers:                                        # altitudes relues sur le sol fini
        q[1][:, 2] = pres.lire(q[1][:, 0], q[1][:, 1])
    log("sentiers", {n: int(len(p) * 1.5) for n, p in sentiers}, "ponts", len(ponts))

    # la grille du milieu reprend celle de près là où elles se recouvrent (raccord)
    dans = (milieu.X >= pres.x0) & (milieu.X <= pres.x[-1]) & (milieu.Y >= pres.y0) & (milieu.Y <= pres.y[-1])
    milieu.H = np.where(dans, pres.lire(milieu.X, milieu.Y), milieu.H)
    dans = (loin.X >= milieu.x0) & (loin.X <= milieu.x[-1]) & (loin.Y >= milieu.y0) & (loin.Y <= milieu.y[-1])
    loin.H = np.where(dans, milieu.lire(loin.X, loin.Y), loin.H)

    # ---------------- masques de la zone de près
    pente, gx, gy = pres.pente()
    dl = lac_dist(pres.X, pres.Y)
    meadow = np.zeros_like(pres.H)
    for (cx, cy), r in CLAIRIERES:
        d = np.hypot(pres.X - cx, pres.Y - cy) * (1 + 0.45 * fbm(pres.X, pres.Y, 35, 3, 3))
        meadow = np.maximum(meadow, lisse(r * 1.1, r * 0.7, d))
    d_eau = np.minimum(dl, 1e9)
    Dc = np.full_like(pres.H, 1e9)
    for C in (torrent, emissaire, ruisseau_bas, ruisseau_haut):
        Dc = np.minimum(Dc, distance_ligne(pres, C, 20.0) - np.mean(C[:, 3]))
    humide = np.maximum(lisse(3.5, 0.0, d_eau), lisse(4.0, 0.2, Dc))
    lx_, ly_ = CHUTE["levre"]          # grève de galets autour de la vasque
    humide = np.maximum(humide, lisse(27.0, 17.0, np.hypot(pres.X - lx_, (pres.Y - (ly_ - 18)) * 0.9) + 5 * fbm(pres.X, pres.Y, 9, 3, 8)) * (pres.Y < ly_))
    sentier = lisse(1.55, 0.75, Ds + 0.35 * fbm(pres.X, pres.Y, 3.0, 2, 4))
    # les cours des bâtiments : terre battue et brune, en plaques, plutôt qu'un pré rasé
    for nom, r_ in (("moulin", 10.0), ("cabane", 9.0), ("chapelle", 6.0)):
        d_ = np.hypot(pres.X - LIEUX[nom][0], pres.Y - LIEUX[nom][1]) + 3.5 * fbm(pres.X, pres.Y, 7, 3, 13)
        sentier = np.maximum(sentier, 0.62 * lisse(r_, r_ * 0.45, d_) * (0.75 + 0.5 * fbm(pres.X, pres.Y, 3.0, 2, 14)))
    roc = lisse(0.85, 1.25, pente + 0.12 * fbm(pres.X, pres.Y, 17, 3, 6))
    np.savez_compressed(PLAN / "terrain.npz",
                        pres=pres.H.astype(np.float32), pres_g=[pres.x0, pres.y0, pres.pas], milieu=milieu.H.astype(np.float32), milieu_g=[milieu.x0, milieu.y0, milieu.pas],
                        loin=loin.H.astype(np.float32), loin_g=[loin.x0, loin.y0, loin.pas],
                        sentier=(sentier * 255).astype(np.uint8), pre=(meadow * 255).astype(np.uint8), humide=(humide * 255).astype(np.uint8), roc=(roc * 255).astype(np.uint8),
                        marches=np.array(marches or [(0, 0.0)], float),
                        torrent=torrent, emissaire=emissaire, ruisseau_bas=ruisseau_bas, ruisseau_haut=ruisseau_haut, sentiers=tous)
    log("terrain écrit")

    # ---------------- la forêt
    lots = Lots()
    pgx, pgy = np.gradient(milieu.H, milieu.pas)[::-1]
    mpente = np.hypot(pgx, pgy)

    def garde(x, y, marge_sentier, marge_eau, pre_ok=False, arbre=False):
        dedans = (x >= pres.x0) & (x <= pres.x[-1]) & (y >= pres.y0) & (y <= pres.y[-1])
        ok = lac_dist(x, y) > marge_eau
        if dedans.any():
            ds = pres.lire(x, y, np.minimum(Ds, 50.0))
            dc = pres.lire(x, y, np.minimum(Dc, 50.0))
            ok &= ~dedans | ((ds > marge_sentier) & (dc > marge_eau))
            if not pre_ok:
                ok &= ~dedans | (pres.lire(x, y, meadow) < 0.35)
        for nom, r in (("moulin", 14), ("cabane", 13), ("cabane2", 10), ("cabane3", 10), ("chapelle", 18), ("depart", 18)):
            lx, ly = LIEUX[nom]
            ok &= np.hypot(x - lx, y - ly) > r
        ok &= (x - LIEUX["moulin"][0]) ** 2 + (y - LIEUX["moulin"][1]) ** 2 > 7.5 ** 2
        for vx, vy, vr in ((-524.0, -9.0, 11.0), (-552.0, -10.0, 9.0), (-520.0, -20.0, 9.0), (-548.0, -20.0, 10.0)):          # on voit la rivière, le seuil et la roue ensemble
            ok &= (x - vx) ** 2 + (y - vy) ** 2 > vr ** 2
        # vasque de la cascade et vue dégagée devant le belvédère
        ok &= np.hypot(x - 428, y - 240) > 30
        ok &= ~((np.abs(x - bx) < 55) & (y < by + 8) & (y > by - 75))
        ok &= np.hypot(x - bx, y - by) > 16
        if arbre:          # la trouée devant la chute, depuis le bout du sentier
            ok &= ~((np.abs(x - 427) < 9 + np.clip(232 - y, 0, None) * 0.14) & (y > 180) & (y < 264))
        return ok

    def especes(x, y, z, r, loin_=False):
        """Choix des essences et des teintes d'automne par taches : renvoie (indice d'essence, teinte 0..1)."""
        n = len(x)
        melange = fbm(x, y, 210, 3, 4) + 0.55 * fbm(x, y, 70, 2, 5) + (z - 140) / 420.0          # les résineux sur les hauteurs et par bosquets
        resineux = melange + (r.random(n) - 0.5) * 0.45 > 0.08
        ton = 0.5 + 0.95 * fbm(x, y, 120, 3, 6) + 0.55 * fbm(x, y, 45, 2, 7) + (r.random(n) - 0.5) * 0.38
        return resineux, np.clip(ton, 0, 1)

    def foret(x, y, z, r, loin_):
        n = len(x)
        res, ton = especes(x, y, z, r)
        lac = r.random(n) * 360
        alea = r.random(n)
        taille = 0.72 + 0.55 * r.random(n) + 0.16 * fbm(x, y, 90, 2, 8)
        rase = lisse(230, 470, z)
        taille = taille * (1 - 0.35 * rase)
        nu = ~res & (fbm(x, y, 75, 3, 10) + 0.8 * (alea - 0.5) + (z - 120) / 700.0 > 0.18)          # des arbres déjà défeuillés, surtout en hauteur
        # la canopée n'est pas une moquette : des sujets qui dépassent, des creux où les arbres restent bas (sans tirage en plus)
        taille = taille * np.where(np.modf(alea * 17.3)[0] > 0.93, 1.32, 1.0) * (1.0 + 0.34 * np.clip(fbm(x, y, 38, 2, 12), -0.6, 0.6))
        taille = taille * np.where(np.hypot(x - LIEUX["crete"][0], y - LIEUX["crete"][1]) < 60.0, 0.72, 1.0)          # au bout du sentier de crête, les arbres ne bouchent pas la vue
        if loin_:
            lots.ajoute("mt_loin_nu", x[nu], y[nu], z[nu] - 0.8, lac[nu], taille[nu], ton[nu])
            res, x, y, z, lac, taille, ton, alea = [a_[~nu] for a_ in (res, x, y, z, lac, taille, ton, alea)]
            for k_, m_ in enumerate((res & (alea < 0.5), res & (alea >= 0.5), ~res & (alea < 0.5), ~res & (alea >= 0.5))):
                lots.ajoute(f"mt_loin_{('sapin_a', 'sapin_b', 'feuillu_a', 'feuillu_b')[k_]}", x[m_], y[m_], z[m_] - 0.8, lac[m_], taille[m_], ton[m_])
            return
        for nom, m_, e in (("mt_sapin_a", res & (alea < 0.28), 1.0), ("mt_sapin_b", res & (alea >= 0.28) & (alea < 0.50), 1.0), ("mt_sapin_c", res & (alea >= 0.50) & (alea < 0.86), 1.0), ("mt_pin", res & (alea >= 0.86), 1.0),
                           ("mt_feuillu_a", ~res & (alea < 0.36), 1.0), ("mt_feuillu_b", ~res & (alea >= 0.36) & (alea < 0.66), 1.0), ("mt_feuillu_c", ~res & (alea >= 0.66) & (alea < 0.96), 1.0),
                           ("mt_chandelle", (alea >= 0.985), 1.0)):
            m_ = m_ & ~nu
            lots.ajoute(nom, x[m_], y[m_], z[m_] - 0.25, lac[m_], taille[m_] * e, ton[m_])
        for k_, m_ in enumerate((nu & (lac % 90 < 45), nu & (lac % 90 >= 45))):
            lots.ajoute(("mt_feuillu_nu", "mt_feuillu_nu_b")[k_], x[m_], y[m_], z[m_] - 0.25, lac[m_], taille[m_], ton[m_])

    # près : toute la zone praticable
    x, y, r = semis(pres.x0, pres.y0, pres.x[-1], pres.y[-1], 5.6, 21)
    ok = garde(x, y, 2.6, 3.0, arbre=True)
    p = pres.lire(x, y, pente)
    ok &= (p < 1.15) & (r.random(len(x)) > 0.35 * lisse(0.75, 1.15, p))
    x, y = x[ok], y[ok]
    foret(x, y, pres.lire(x, y), r, False)
    n_pres = len(x)
    # jeunes sujets entre les grands (deuxième étage), près des sentiers
    x, y, r = semis(pres.x0, pres.y0, pres.x[-1], pres.y[-1], 4.6, 22)
    ds = pres.lire(x, y, np.minimum(Ds, 80.0))
    ok = garde(x, y, 2.0, 1.5, arbre=True) & (ds < 70) & (r.random(len(x)) < 0.38) & (pres.lire(x, y, pente) < 1.0)
    x, y = x[ok], y[ok]
    res, ton = especes(x, y, pres.lire(x, y), r)
    a = r.random(len(x))
    for nom, m_, e0, e1 in (("mt_jeune_sapin", res & (a < 0.6), 0.45, 1.0), ("mt_jeune_pin", res & (a >= 0.6), 0.45, 0.9), ("mt_jeune_feuillu", ~res, 0.35, 0.75)):
        lots.ajoute(nom, x[m_], y[m_], pres.lire(x[m_], y[m_]) - 0.1, r.random(m_.sum()) * 360, e0 + (e1 - e0) * r.random(m_.sum()), ton[m_])
    # lisières : des arbres isolés et des bosquets dans les prés
    x, y, r = semis(pres.x0, pres.y0, pres.x[-1], pres.y[-1], 9.0, 23)
    ok = garde(x, y, 4.0, 4.0, True) & (pres.lire(x, y, meadow) > 0.5) & (fbm(x, y, 28, 2, 2) > 0.32)
    x, y = x[ok], y[ok]
    foret(x, y, pres.lire(x, y), r, False)

    # au loin : arbres simplifiés jusqu'à 3,2 km, plus serrés près de la zone praticable
    x, y, r = semis(-3200, -3200, 3200, 3200, 7.6, 31)
    hors = ~((x > pres.x0) & (x < pres.x[-1]) & (y > pres.y0) & (y < pres.y[-1]))
    d = np.hypot(np.maximum(np.abs(x + 60) - 1200, 0), np.maximum(np.abs(y - 128) - 960, 0))
    hors &= (r.random(len(x)) < 1.0 - 0.45 * lisse(700, 2300, d)) & (lac_dist(x, y) > 6)
    x, y, = x[hors], y[hors]
    z = milieu.lire(x, y)
    ok = (milieu.lire(x, y, mpente) < 1.2)
    for C in (torrent, emissaire):
        ok &= distance_ligne(milieu, C, 40.0)[np.clip(((y - milieu.y0) / 8).astype(int), 0, milieu.ny - 1), np.clip(((x - milieu.x0) / 8).astype(int), 0, milieu.nx - 1)] > 9
    foret(x[ok], y[ok], z[ok], r, True)
    log("forêt :", n_pres, "arbres de près,", int(ok.sum()), "au loin")

    # ---------------- sous-bois, herbes, rochers
    def couvre(nom, pas, graine, portee, proba, ech=(0.8, 1.3), marge=(1.1, 0.4), pre=False, seul_pre=False, rive=None, enfonce=0.05, pentemax=1.0, taches=None, lac_seul=False):
        x, y, r = semis(pres.x0, pres.y0, pres.x[-1], pres.y[-1], pas, graine, 2.0 if seul_pre else 0.9)          # dans les prés, pas de lignes vues d'en haut
        ds = pres.lire(x, y, np.minimum(Ds, 80.0))
        ok = (r.random(len(x)) < proba) & (ds < portee)
        x, y = x[ok], y[ok]
        ok = garde(x, y, marge[0], marge[1], pre or seul_pre) & (pres.lire(x, y, pente) < pentemax)
        if seul_pre:
            ok &= pres.lire(x, y, meadow) > 0.45
        if rive is not None:
            d = lac_dist(x, y) if lac_seul else np.minimum(lac_dist(x, y), pres.lire(x, y, np.minimum(Dc, 50.0)))
            ok &= (d > rive[0]) & (d < rive[1])
        if taches is not None:
            ok &= fbm(x, y, taches[0], 2, graine % 9) > taches[1]
        x, y = x[ok], y[ok]
        n = len(x)
        lots.ajoute(nom, x, y, pres.lire(x, y) - enfonce, r.random(n) * 360, ech[0] + (ech[1] - ech[0]) * r.random(n), np.clip(0.5 + fbm(x, y, 30, 2, 3) + (r.random(n) - 0.5) * 0.5, 0, 1))

    couvre("mt_fougere_a", 1.7, 41, 34, 0.55, (0.7, 1.5), taches=(19, -0.02))
    couvre("mt_fougere_b", 2.1, 42, 34, 0.45, (0.7, 1.4), taches=(13, 0.05))
    couvre("mt_litiere_fougere", 2.6, 43, 60, 0.30, (0.8, 1.6), taches=(31, 0.10))
    couvre("mt_arbuste_a", 4.0, 44, 55, 0.35, (0.7, 1.5), (1.7, 0.8))
    couvre("mt_arbuste_b", 4.6, 45, 55, 0.35, (0.7, 1.6), (1.7, 0.8))
    couvre("mt_touffe", 0.95, 46, 14, 0.42, (0.6, 1.25), (0.65, 0.2), True)
    couvre("mt_herbe_pre", 0.85, 47, 110, 0.75, (0.8, 1.45), (1.0, 0.6), seul_pre=True)
    couvre("mt_herbe_seche", 1.35, 48, 110, 0.45, (0.8, 1.6), (1.0, 0.6), seul_pre=True, taches=(17, 0.0))
    couvre("mt_fleurs", 1.6, 49, 90, 0.35, (0.8, 1.3), (0.9, 0.6), seul_pre=True, taches=(11, 0.18))
    couvre("mt_jonc", 0.9, 50, 90, 0.55, (0.7, 1.4), (1.0, -0.4), True, rive=(-0.6, 1.6), taches=(14, 0.06), lac_seul=True)
    couvre("mt_fougere_a", 1.9, 59, 110, 0.35, (0.6, 1.2), (1.0, 2.2), True, rive=(1.6, 8.0), taches=(9, 0.0))          # les berges : fougères et fourrés
    couvre("mt_arbuste_a", 3.2, 60, 120, 0.40, (0.8, 1.9), (1.5, 3.0), True, rive=(2.5, 10.0), taches=(16, -0.05))
    couvre("mt_racine", 4.2, 63, 9, 0.34, (0.6, 1.5), (0.8, 0.6), enfonce=0.04, pentemax=0.7)
    couvre("mt_caillou_c", 1.5, 64, 4, 0.20, (0.15, 0.55), (0.3, 0.2), True, enfonce=0.03)
    couvre("mt_caillou_c", 3.3, 65, 30, 0.40, (0.4, 1.3), (1.2, 0.3), True, enfonce=0.08, pentemax=1.3, taches=(12, 0.05))
    couvre("mt_caillou_a", 3.4, 51, 45, 0.30, (0.3, 1.0), (1.4, 0.2), True, enfonce=0.12)
    couvre("mt_caillou_b", 9.0, 52, 90, 0.45, (0.5, 1.7), (2.4, 0.5), True, enfonce=0.3, pentemax=1.4)
    couvre("mt_galet", 1.3, 53, 120, 0.65, (0.35, 1.1), (0.7, -2.0), True, rive=(-1.8, 1.0), enfonce=0.1)
    couvre("mt_bloc", 6.0, 54, 150, 0.55, (0.35, 1.25), (2.2, -1.5), True, rive=(-2.2, 1.2), enfonce=0.35)
    couvre("mt_souche", 13.0, 55, 40, 0.45, (0.8, 1.5), (2.0, 1.0), enfonce=0.15)
    couvre("mt_tronc", 15.0, 56, 45, 0.45, (0.7, 1.4), (3.0, 1.0), enfonce=0.18, pentemax=0.55)
    couvre("mt_branches", 7.0, 57, 30, 0.45, (0.7, 1.4), (1.6, 0.5))
    couvre("mt_feuilles_mortes", 1.45, 58, 14, 0.62, (0.7, 1.45), (-1.0, 0.3), enfonce=0.0)
    couvre("mt_champignon_a", 6.5, 66, 14, 0.30, (0.8, 1.6), (0.9, 0.8), enfonce=0.012, taches=(9, 0.02))
    couvre("mt_champignon_b", 7.5, 67, 16, 0.28, (0.8, 1.7), (0.8, 0.6), enfonce=0.01, taches=(8, 0.04))
    couvre("mt_champignon_c", 17.0, 68, 12, 0.34, (0.8, 1.4), (0.9, 1.0), enfonce=0.012)
    couvre("mt_branches", 4.5, 69, 16, 0.30, (0.45, 0.9), (0.9, 0.4))

    # parois : des bancs de rocher sur les pentes les plus raides (falaise du belvédère, cascade, crêtes)
    def parois(g, pas, graine, seuil, ech, noms, proba):
        x, y, r = semis(g.x0 + 8, g.y0 + 8, g.x[-1] - 8, g.y[-1] - 8, pas, graine)
        p, gx_, gy_ = g.pente()
        ok = (g.lire(x, y, p) > seuil) & (r.random(len(x)) < proba) & (lac_dist(x, y) > 2)
        ok &= ~((np.abs(x - 430) < 13) & (y > 222) & (y < 278))
        x, y = x[ok], y[ok]
        n = len(x)
        cap = np.degrees(np.arctan2(-g.lire(x, y, gy_), -g.lire(x, y, gx_)))          # face vers l'aval
        for k_, nom in enumerate(noms):
            m = (np.arange(n) % len(noms)) == k_
            e_ = ech[0] + (ech[1] - ech[0]) * r.random(m.sum()) ** 2
            haut, fond = {"mt_paroi_a": (7.1, 6.6), "mt_paroi_b": (6.1, 5.3), "mt_paroi_c": (11.9, 4.5), "mt_paroi_loin": (10.6, 10.0)}[nom]
            a_ = np.radians(cap[m])          # le sommet du banc reste sous le sol qui le porte (il ne dépasse pas des crêtes et des replats)
            derriere = g.lire(x[m] - np.cos(a_) * fond * e_ * 0.8, y[m] - np.sin(a_) * fond * e_ * 0.8)
            marge = np.where(np.hypot(x[m] - bx, y[m] - by) < 45, -0.3, 0.8)          # rien ne perce la terrasse du belvédère
            zz = np.minimum(g.lire(x[m], y[m]) - 1.2, derriere + marge - haut * e_)
            lots.ajoute(nom, x[m], y[m], zz, cap[m] + 90 + (r.random(m.sum()) - 0.5) * 30, e_, r.random(m.sum()))

    parois(pres, 5.5, 61, 1.25, (0.55, 1.5), ("mt_paroi_a", "mt_paroi_b", "mt_paroi_c"), 0.85)
    parois(pres, 13.0, 62, 0.9, (0.3, 0.9), ("mt_paroi_a", "mt_paroi_b"), 0.25)
    parois(milieu, 34.0, 63, 1.1, (1.4, 3.2), ("mt_paroi_loin",), 0.55)
    # la falaise du belvédère et la marche de la cascade : bancs posés à la main, pour la silhouette
    r = np.random.default_rng(71)
    for k_ in range(120):
        u = r.random() * 2 - 1
        xx = bx + u * 78
        bord = by - 14 + float(10 * fbm(np.array(xx), np.array(0.0), 45, 3, 2))
        yy = bord - 2 - r.random() * 4
        e_ = 0.8 + r.random() * 1.2
        zz = min(150 - 3 - r.random() * 44 - 6, 148.5 - (7.1, 6.1, 11.9)[k_ % 3] * e_)          # aucun banc ne dépasse du replat
        lots.ajoute(("mt_paroi_a", "mt_paroi_b", "mt_paroi_c")[k_ % 3], xx, yy, zz, (r.random() - 0.5) * 40, e_, r.random())
    lx, ly = CHUTE["levre"]
    for k_ in range(90):          # les flancs de la gorge
        u = r.random() * 2 - 1
        xx = lx + u * 42
        if abs(xx - lx) < 13:
            continue
        yy = ly - 2 + 0.10 * max(abs(xx - lx) - 6, 0) - r.random() * 6
        lots.ajoute(("mt_paroi_a", "mt_paroi_b", "mt_paroi_c")[k_ % 3], xx, yy, 13 + r.random() * 27, (r.random() - 0.5) * 44, 0.6 + r.random() * 1.1, r.random())
    blocs = blocs_torrent(lots, pres, torrent, marches)
    blocs += abords_seuil(lots, pres)
    np.save(PLAN / "blocs_eau.npy", np.array(blocs or [(0, 0, 0)], float))
    rochers_chute(lots, pres)
    levres_et_ruisseau(lots, pres, ruisseau_bas)
    sans_cailloux(lots, pres)
    log("sous-bois et rochers ; blocs dans l'eau :", len(blocs))

    total = lots.ecrit(DATA / "inst")
    log("copies :", sum(total.values()), {k_: v for k_, v in sorted(total.items())})

    decor(pres, zb, sentiers, ponts, torrent, ruisseau_bas, marches)

    if "--carte" in sys.argv:
        carte(pres, sentiers, (torrent, emissaire, ruisseau_bas, ruisseau_haut))


ROCS, ROCS_M = ("mt_roc_a", "mt_roc_b", "mt_roc_c"), ("mt_rocm_a", "mt_rocm_b", "mt_rocm_c")          # secs et moussus ; mouillés
# (maillages ramenés à 1 m de plus grande largeur : l'échelle est le diamètre en mètres)


def blocs_torrent(lots, pres, C, marches, graine=81):
    """Le lit et les berges du torrent : barres de blocs aux ressauts, blocs isolés de toutes tailles, berges de rochers moussus, galets.
    Renvoie les blocs qui affleurent (x, y, diamètre) : leur sillage d'écume est peint sur l'eau."""
    r = np.random.default_rng(graine)
    P = C[:, :2]
    n = len(P)
    t = np.gradient(P, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
    nn = np.stack([-t[:, 1], t[:, 0]], 1)
    pres_ = lambda i: -1180 < P[i, 0] < 40
    ponts_libres = [(456, -49), (-423, 36)]
    dans = []

    def lot(noms, x, y, z, d, incl=8.0):
        lots.ajoute(noms[int(r.integers(len(noms)))], x, y, z, r.random() * 360, d, r.random(), (r.random() - 0.5) * incl)

    def pos(i, u, long=0.0):
        W = C[i, 3]
        return float(P[i, 0] + nn[i, 0] * u * W + t[i, 0] * long), float(P[i, 1] + nn[i, 1] * u * W + t[i, 1] * long)

    bief = lambda i: -568.0 < P[i, 0] < -520.0          # devant le moulin : la retenue et la roue restent dégagées
    for k, h in marches:          # la barre de rochers qui fait le ressaut, avec des passages
        if not pres_(k) or h < 0.16 or bief(k):
            continue
        u = -1.15
        while u < 1.15:
            d = float(r.uniform(0.55, 1.5) * (0.8 + min(h, 0.8) * 0.5))
            if r.random() > 0.24:
                x, y = pos(k, u + r.uniform(-0.08, 0.08), r.uniform(-0.5, 0.7))
                z = C[k, 2] - d * r.uniform(0.34, 0.5)
                lot(ROCS_M, x, y, z, d)
                dans.append((x, y, d))
            u += d * r.uniform(0.55, 0.95) / max(C[k, 3], 1.0)
    for i in range(n):
        if not pres_(i):
            continue
        W = C[i, 3]
        z0 = C[i, 2]
        if r.random() < 0.34 and not bief(i):          # dans le courant
            u, d = r.uniform(-0.95, 0.95), float(0.22 + 1.5 * r.random() ** 3.5)
            x, y = pos(i, u, r.uniform(-0.5, 0.5))
            fond = float(pres.lire(x, y))
            z = max(fond - d * 0.18, z0 - d * r.uniform(0.42, 0.7))
            lot(ROCS_M if z + d * 0.62 < z0 + 0.35 else ROCS, x, y, z, d)
            if z + d * 0.6 > z0:
                dans.append((x, y, d))
        for _ in range(int(r.integers(3, 7))):          # le pavage du fond, qu'on voit à travers l'eau claire
            x, y = pos(i, r.uniform(-0.95, 0.95), r.uniform(-0.5, 0.5))
            lots.ajoute(("mt_galet", "mt_caillou_a", "mt_caillou_b")[int(r.integers(3))], x, y, float(pres.lire(x, y)) - 0.06, r.random() * 360, 0.2 + 0.6 * r.random() ** 2, r.random())
        for cote in (() if abs(P[i, 0] - BARRAGE["x"]) < 12 else (1.0,) if bief(i) else (-1.0, 1.0)):
            if r.random() < 0.55:          # la berge : gros blocs à demi enfouis
                u, d = cote * (1.0 + abs(r.normal(0, 0.33))), float(0.45 + 2.3 * r.random() ** 4)
                x, y = pos(i, u, r.uniform(-0.5, 0.5))
                lot(ROCS_M if r.random() < 0.25 and abs(u) < 1.2 else ROCS, x, y, float(pres.lire(x, y)) - d * r.uniform(0.2, 0.34), d, 24.0)
            for _ in range(int(r.integers(1, 4))):          # galets et cailloux, au bord et sous l'eau
                u = cote * r.uniform(0.45, 1.9)
                x, y = pos(i, u, r.uniform(-0.5, 0.5))
                nom = ("mt_galet", "mt_caillou_a", "mt_caillou_c")[int(r.integers(3))]
                lots.ajoute(nom, x, y, float(pres.lire(x, y)) - 0.05, r.random() * 360, 0.3 + 0.95 * r.random() ** 2.5, r.random())
            for _ in range(2):          # la ligne d'eau : des pierres serrées, qui cassent le bord droit de la nappe
                x, y = pos(i, cote * r.uniform(0.9, 1.22), r.uniform(-0.5, 0.5))
                d = 0.28 + 0.75 * r.random() ** 2
                lot(ROCS_M, x, y, min(float(pres.lire(x, y)), C[i, 2]) - d * r.uniform(0.15, 0.3), d, 30.0)
    dans += habille_torrent(lots, pres, C, ponts_libres + [(x_, BARRAGE["y"]) for x_ in (-566, -556, -546, -536, -526)])
    return [q for q in dans if not any(math.hypot(q[0] - a, q[1] - b) < 6 for a, b in ponts_libres)]


def habille_torrent(lots, pres, C, ponts_libres, graine=87):
    """Ce qui fait un torrent de montagne sur les photos : de gros blocs moussus qui sortent de l'eau par groupes, des troncs tombés en travers,
    des branches accrochées, des fourrés qui penchent sur les berges. Tirage à part : le reste du torrent ne bouge pas."""
    r = np.random.default_rng(graine)
    P = C[:, :2]
    t = np.gradient(P, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
    nn = np.stack([-t[:, 1], t[:, 0]], 1)
    dans = []
    libre = lambda x, y, m=8.0: all(math.hypot(x - a, y - b) > m for a, b in ponts_libres)
    ou = lambda i, u: (float(P[i, 0] + nn[i, 0] * u * C[i, 3]), float(P[i, 1] + nn[i, 1] * u * C[i, 3]))
    idx = [i for i in range(len(P)) if -1180 < P[i, 0] < 40]
    prochain_bloc = prochain_tronc = 0
    for i in idx:
        z0, W = float(C[i, 2]), float(C[i, 3])
        if i >= prochain_bloc:          # un groupe : un gros rocher et deux ou trois plus petits serrés contre lui
            prochain_bloc = i + int(r.integers(3, 8))
            u = float(r.uniform(0.25, 1.05)) * (1 if r.random() < 0.5 else -1)
            x, y = ou(i, u)
            d = float(0.8 + 1.5 * r.random() ** 1.6)
            if libre(x, y):
                for k in range(int(r.integers(2, 5))):
                    e = d if k == 0 else d * float(r.uniform(0.3, 0.62))
                    xx, yy = (x, y) if k == 0 else (x + float(r.uniform(-0.75, 0.75)) * d, y + float(r.uniform(-0.75, 0.75)) * d)
                    z = max(float(pres.lire(xx, yy)) - e * 0.25, z0 - e * float(r.uniform(0.22, 0.36)))
                    lots.ajoute(ROCS[int(r.integers(3))], xx, yy, z, r.random() * 360, e, r.random(), (r.random() - 0.5) * 18.0)
                    if z < z0 < z + e * 0.6:
                        dans.append((xx, yy, e * 0.8))
        if i >= prochain_tronc:          # un tronc tombé : en travers, ou échoué le long de la berge
            prochain_tronc = i + int(r.integers(16, 34))
            travers = r.random() < 0.65
            cote = 1 if r.random() < 0.5 else -1
            a = math.atan2(nn[i, 1] * cote, nn[i, 0] * cote) + float(r.uniform(-0.6, 0.6)) if travers else math.atan2(t[i, 1], t[i, 0]) + float(r.uniform(-0.3, 0.3))
            e = float(np.clip((2.0 * W + 2.4) / 6.0, 0.7, 1.55)) if travers else float(r.uniform(0.5, 0.85))
            cx_, cy_ = ou(i, float(r.uniform(-0.2, 0.2)) if travers else cote * float(r.uniform(0.75, 1.05)))
            if libre(cx_, cy_, 12.0):
                incl = float(r.uniform(2.0, 9.0))          # un bout plus haut, posé sur la berge
                # le maillage va de -0,6 à 5,5 m le long de son axe, pour 1,5 m de large
                x, y = cx_ - math.cos(a) * 2.44 * e, cy_ - math.sin(a) * 2.44 * e
                zc = z0 + (0.34 if travers else 0.02) * e
                lots.ajoute("mt_tronc", x, y, zc - 0.3 * e - math.sin(math.radians(incl)) * 2.44 * e, math.degrees(a), e * float(r.uniform(0.92, 1.08)), r.random(), incl)
                for _ in range(int(r.integers(1, 4))):          # le bois mort qui s'y accroche
                    s_ = float(r.uniform(-1.8, 1.8)) * e
                    lots.ajoute("mt_branches", cx_ + math.cos(a) * s_, cy_ + math.sin(a) * s_, z0 - 0.08, r.random() * 360, float(r.uniform(0.5, 1.0)), r.random(), (r.random() - 0.5) * 16.0)
        for cote in (-1.0, 1.0):          # les fourrés et les fougères qui penchent sur l'eau
            if r.random() < 0.30:
                x, y = ou(i, cote * float(r.uniform(1.3, 2.3)))
                if libre(x, y, 6.0):
                    nom = ("mt_arbuste_a", "mt_arbuste_b", "mt_fougere_a", "mt_fougere_b", "mt_touffe")[int(r.integers(5))]
                    e = float(r.uniform(1.0, 1.8)) if nom.startswith("mt_arbuste") else float(r.uniform(0.7, 1.3))
                    lots.ajoute(nom, x, y, float(pres.lire(x, y)) - 0.08, r.random() * 360, e, r.random(), float(r.uniform(-10, 10)))
    return dans


def rochers_chute(lots, pres, graine=83):
    """La cascade : la paroi mouillée de chaque ressaut, les blocs qui divisent la coulée, le chaos du pied et le tour de la vasque."""
    r = np.random.default_rng(graine)
    lx, ly = CHUTE["levre"]

    def roc(noms, x, y, z, d, incl=20.0):
        lots.ajoute(noms[int(r.integers(len(noms)))], x, y, z, r.random() * 360, d, r.random(), (r.random() - 0.5) * incl)

    for dy, zhaut, zbas in ((-0.6, 46.0, 35.0), (-5.4, 35.0, 24.0), (-10.4, 24.0, 13.0)):
        for k in range(46):          # la face du banc : des strates mouillées de part et d'autre de la coulée
            cote = 1 if k % 2 else -1
            d = float(r.uniform(2.0, 4.8))
            u = cote * (2.4 + abs(r.normal(0, 9.0)))
            x = lx + u
            y = ly + dy + 0.09 * max(abs(u) - 6, 0) + 2.2 * float(fbm(np.array(x), np.array(0.0), 9, 3, 7)) + r.uniform(0.2, 1.2)
            z = r.uniform(zbas - 1.0, zhaut - d * 0.55)
            if abs(u) < 4.6:          # juste derrière l'eau : en retrait
                y += 1.2
            noms = ("mt_parm_a", "mt_parm_b", "mt_parm_c", "mt_parm_d")          # quatre formes : moins de répétition
            roc(noms, x, y, z, float(r.uniform(0.35, 0.75)) if abs(u) < 4.6 else float(r.uniform(0.45, 1.15)), 24.0)
        for k in range(26):          # la lèvre du banc : des blocs saillants, qui laissent passer l'eau
            u = (r.uniform(2.2, 13.0)) * (1 if k % 2 else -1)
            d = float(r.uniform(0.7, 2.6))
            roc(ROCS_M, lx + u, ly + dy - r.uniform(0.0, 1.0) + 0.09 * max(abs(u) - 6, 0), zhaut - d * r.uniform(0.45, 0.65), d)
        for u in (-1.4, 1.9):          # un ou deux rochers au milieu, qui partagent la nappe
            d = float(r.uniform(0.9, 1.5))
            roc(ROCS_M, lx + u + r.uniform(-0.5, 0.5), ly + dy - 0.5, zhaut - d * 0.5, d)
    for k in range(230):          # chaos au pied et sur le pourtour de la vasque
        a = r.random() * 6.283
        d_ = float(4.0 + abs(r.normal(0, 7.5)) + (8.0 if k > 120 else 0.0))
        x, y = lx + d_ * math.cos(a), ly - 19 + d_ * math.sin(a) * 0.85
        if y > ly - 9 and abs(x - lx) < 7:
            continue
        d = float(0.35 + 2.4 * r.random() ** 3)
        z = float(pres.lire(x, y)) - d * r.uniform(0.18, 0.35)
        roc(ROCS_M if z < 14.4 else ROCS, x, y, z, d)
    for k in range(340):          # les flancs de la gorge : bancs rocheux de toutes tailles, fougères et touffes dans les joints
        cote = 1 if k % 2 else -1
        x = lx + cote * float(r.uniform(7.0, 36.0))
        y = ly - float(r.uniform(-4.0, 34.0))
        z = float(pres.lire(x, y))
        if abs(float(pres.lire(x, y - 2.5)) - float(pres.lire(x, y + 2.5))) + abs(float(pres.lire(x - 2.5, y)) - float(pres.lire(x + 2.5, y))) < 2.6:
            continue
        if k < 200:
            d = float(0.35 + 1.0 * r.random() ** 2)
            nom = ("mt_parm_c", "mt_parm_d", "mt_parm_b")[int(r.integers(3))]
            haut = {"mt_parm_c": 1.6, "mt_parm_d": 2.0, "mt_parm_b": 3.0}[nom]
            roc((nom,), x, y, z - haut * d * 0.62, d, 28.0)
        else:
            nom = ("mt_fougere_a", "mt_touffe", "mt_fougere_b", "mt_arbuste_a", "mt_touffe", "mt_herbe_seche")[int(r.integers(6))]
            lots.ajoute(nom, x, y, z - 0.1, r.random() * 360, float(r.uniform(0.7, 1.5)), r.random())
    for k in range(900):          # les grèves de la vasque : galets, cailloux, quelques blocs et des fougères, plus de terre nue
        a = r.random() * 6.283
        d_ = float(8.0 + 17.0 * r.random() ** 0.8)
        x, y = lx + d_ * math.cos(a), ly - 19 + d_ * math.sin(a) * 0.85
        if y > ly - 9 and abs(x - lx) < 9:
            continue
        z = float(pres.lire(x, y))
        if z < 12.4:
            continue
        if k % 9 == 0:
            lots.ajoute(("mt_fougere_a", "mt_touffe", "mt_arbuste_a")[int(r.integers(3))], x, y, z - 0.08, r.random() * 360, float(r.uniform(0.6, 1.3)), r.random())
        else:
            nom = ("mt_galet", "mt_galet", "mt_caillou_c", "mt_caillou_a", "mt_caillou_b", "mt_feuilles_mortes")[int(r.integers(6))]
            e = float(r.uniform(0.7, 1.4)) if nom == "mt_feuilles_mortes" else float(0.3 + 1.1 * r.random() ** 2)
            lots.ajoute(nom, x, y, z - (0.0 if nom == "mt_feuilles_mortes" else 0.07), r.random() * 360, e, r.random())
    for k in range(5):
        a = r.uniform(3.3, 6.1)
        lots.ajoute("mt_tronc", lx + 13 * math.cos(a), ly - 20 + 11 * math.sin(a), 14.0, r.random() * 360, r.uniform(0.9, 1.5), 0.5, r.uniform(-14, 14))
    r = np.random.default_rng(graine + 1)
    for k in range(1500):          # le sol du cirque, mouillé par les embruns : fougères, fourrés, feuilles et blocs moussus, plus de terre nue
        a = r.random() * 6.283
        d_ = float(11.0 + 27.0 * r.random())
        x, y = lx + d_ * math.cos(a), ly - 19 + d_ * math.sin(a) * 0.9
        if y > ly - 7 and abs(x - lx) < 10:
            continue
        z = float(pres.lire(x, y))
        if z < 13.0:
            continue
        u = r.random()
        if u < 0.50:
            nom = ("mt_fougere_a", "mt_fougere_b", "mt_touffe", "mt_fougere_a", "mt_arbuste_a", "mt_arbuste_b", "mt_herbe_seche")[int(r.integers(7))]
            lots.ajoute(nom, x, y, z - 0.08, r.random() * 360, float(r.uniform(0.7, 1.7)), r.random())
        elif u < 0.82:
            lots.ajoute("mt_feuilles_mortes", x, y, z + 0.0, r.random() * 360, float(r.uniform(0.7, 1.5)), r.random())
        elif u < 0.985:
            d = float(0.3 + 1.3 * r.random() ** 2.5)
            roc(ROCS, x, y, z - d * 0.25, d)
        else:
            lots.ajoute("mt_tronc", x, y, z - 0.15, r.random() * 360, float(r.uniform(0.6, 1.1)), r.random(), float(r.uniform(-9, 9)))
    for k in range(260):          # les parois de côté : des bancs en plus, des fourrés accrochés
        cote = 1 if k % 2 else -1
        x = lx + cote * float(r.uniform(9.0, 30.0))
        y = ly - float(r.uniform(-1.0, 13.0))
        z = float(pres.lire(x, y))
        if abs(float(pres.lire(x, y - 2.5)) - float(pres.lire(x, y + 2.5))) < 2.2:
            continue
        if k % 3:
            nom = ("mt_parm_c", "mt_parm_d", "mt_parm_b", "mt_parm_a")[int(r.integers(4))]
            d = float(r.uniform(0.5, 1.2))
            roc((nom,), x, y, z - {"mt_parm_c": 1.6, "mt_parm_d": 2.0, "mt_parm_b": 3.0, "mt_parm_a": 3.4}[nom] * d * 0.6, d, 30.0)
        else:
            nom = ("mt_arbuste_a", "mt_fougere_a", "mt_arbuste_b", "mt_jeune_sapin")[int(r.integers(4))]
            lots.ajoute(nom, x, y - 0.4, z - 0.25, r.random() * 360, float(r.uniform(0.35, 0.6)) if nom == "mt_jeune_sapin" else float(r.uniform(0.8, 1.8)), r.random())


def levres_et_ruisseau(lots, pres, bas, graine=89):
    """De petits blocs sur les lèvres de la cascade (le bord de la nappe n'est plus un trait droit) et dans la descente du ruisseau vers le lac."""
    r = np.random.default_rng(graine)
    lx, ly = CHUTE["levre"]
    for dy, z in ((-0.9, 46.0), (-5.8, 35.0), (-10.8, 24.2)):
        for _ in range(16):
            u = float(r.uniform(-4.2, 4.2))
            d = float(r.uniform(0.22, 0.62) if abs(u) < 2.0 else r.uniform(0.4, 1.0))
            lots.ajoute(ROCS_M[int(r.integers(3))], lx + u, ly + dy + float(r.uniform(-0.5, 0.3)), z - d * float(r.uniform(0.35, 0.55)), r.random() * 360, d, r.random(), (r.random() - 0.5) * 24.0)
    for i in range(len(bas)):
        x, y, z, w = bas[i]
        if z > 12.6 or z < 0.1:
            continue
        for cote in (-1.0, 1.0, 0.0):
            if r.random() < 0.6:
                d = float(r.uniform(0.3, 1.3) if cote else r.uniform(0.2, 0.7))
                xx = float(x) + float(r.uniform(-0.6, 0.6)) + cote * float(w) * 0.8
                yy = float(y) + float(r.uniform(-0.6, 0.6)) + cote * float(w) * 0.5
                lots.ajoute(ROCS_M[int(r.integers(3))] if cote == 0 or r.random() < 0.4 else ROCS[int(r.integers(3))], xx, yy, min(float(pres.lire(xx, yy)), float(z)) - d * 0.3,
                            r.random() * 360, d, r.random(), (r.random() - 0.5) * 24.0)


def abords_seuil(lots, pres, graine=91):
    """Le moulin au bord de l'eau : des rochers moussus dans le courant, et des berges vivantes (galets à fleur d'eau, roseaux, fougères, racines,
    feuilles mortes sur l'eau calme). Renvoie les rochers émergés (x, y, diamètre), autour desquels l'eau fait un sillage."""
    r = np.random.default_rng(graine)
    x0, y0, am, av = BARRAGE["x"], BARRAGE["y"], BARRAGE["amont"], BARRAGE["aval"]
    vues = ((-526.0, -11.8), (-520.0, -19.8))          # rien de haut sous l'objectif des points de vue 09 et 25
    blocs = []
    for k, (x, v, d) in enumerate(((-531.5, 3.0, 0.9), (-529.0, -0.6, 0.5), (-526.0, 3.6, 1.2), (-523.5, 0.9, 0.42), (-515.5, -2.4, 1.15), (-513.0, 2.1, 0.7),
                                   (-508.5, -0.4, 1.35), (-504.5, 2.4, 0.8), (-537.0, 4.9, 1.15), (-543.6, 5.2, 0.9), (-532.6, -2.3, 0.55))):
        lots.ajoute(ROCS_M[k % 3], x, y0 + v, av - d * 0.2, r.random() * 360, d, r.random(), (r.random() - 0.5) * 16.0)
        blocs.append((x, y0 + v, d))
        for _ in range(4):
            a_, q = r.random() * 6.283, d * float(r.uniform(0.55, 0.9))
            lots.ajoute("mt_galet", x + q * math.cos(a_), y0 + v + q * math.sin(a_), av - 0.16, r.random() * 360, float(r.uniform(0.25, 0.55)), r.random())

    def pris(x, y):
        return ((-544.5 < x < -533.6) and (-33.0 < y < -24.8)) or ((-552.5 < x < -540.0) and (-25.2 < y < -22.6)) or (abs(x - x0) < 1.7 and abs(y - y0) < 6.6)

    n = 0
    for _ in range(40000):
        if n >= 1900:
            break
        x, y = float(r.uniform(x0 - 26, x0 + 52)), y0 + float(r.uniform(-12.5, 12.5))
        if pris(x, y):
            continue
        h = float(pres.lire(x, y))
        niv = am if x < x0 else av - 0.0016 * (x - x0)
        dz = h - niv
        if dz < -0.45 or dz > 0.85 or (dz > 0.45 and r.random() < 0.5):
            continue
        sous_l_oeil = min(math.hypot(x - vx, y - vy) for vx, vy in vues) < 3.2
        u, cap, tc = r.random(), r.random() * 360, r.random()
        inc = float(r.uniform(-10, 10))
        if dz < -0.08:          # à fleur d'eau : galets, joncs, feuilles qui flottent
            if u < 0.36:
                d = float(r.uniform(0.2, 0.55))
                lots.ajoute("mt_galet", x, y, h - d * 0.1, cap, d, tc, inc)
            elif u < 0.43 and dz > -0.3 and not sous_l_oeil:
                lots.ajoute("mt_jonc", x, y, h - 0.05, cap, float(r.uniform(0.6, 1.05)), tc)
            elif x > x0 + 9 or x < x0 - 6:
                lots.ajoute("mt_feuilles_flot", x, y, niv + 0.006, cap, float(r.uniform(0.35, 0.8)), tc)
            else:
                continue
        elif dz < 0.25:          # la terre mouillée du bord
            if u < 0.30:
                d = float(r.uniform(0.12, 0.42))
                lots.ajoute(("mt_galet", "mt_caillou_a")[int(r.integers(2))], x, y, h - d * 0.12, cap, d, tc, inc)
            elif u < 0.37 and not sous_l_oeil:
                lots.ajoute("mt_jonc", x, y, h - 0.05, cap, float(r.uniform(0.55, 1.0)), tc)
            elif u < 0.62 and not sous_l_oeil:
                lots.ajoute(("mt_fougere_a", "mt_fougere_b")[int(r.integers(2))], x, y, h - 0.04, cap, float(r.uniform(0.5, 0.95)), tc)
            elif u < 0.67:
                lots.ajoute("mt_racine", x, y, h - 0.08, cap, float(r.uniform(0.6, 1.2)), tc, inc)
            elif u < 0.84:
                lots.ajoute("mt_feuilles_mortes", x, y, h + 0.012, cap, float(r.uniform(0.5, 1.1)), tc)
            elif u < 0.91:
                d = float(r.uniform(0.3, 0.8))
                lots.ajoute(ROCS_M[int(r.integers(3))], x, y, h - d * 0.28, cap, d, tc, inc)
            else:
                lots.ajoute("mt_touffe", x, y, h - 0.05, cap, float(r.uniform(0.5, 0.9)), tc)
        else:          # le haut de berge
            if u < 0.34:
                lots.ajoute("mt_touffe", x, y, h - 0.05, cap, float(r.uniform(0.45, 1.0)), tc)
            elif u < 0.62 and not sous_l_oeil:
                lots.ajoute(("mt_fougere_a", "mt_fougere_b")[int(r.integers(2))], x, y, h - 0.04, cap, float(r.uniform(0.55, 1.1)), tc)
            elif u < 0.76:
                lots.ajoute("mt_feuilles_mortes", x, y, h + 0.012, cap, float(r.uniform(0.6, 1.2)), tc)
            elif u < 0.82 and not sous_l_oeil:
                lots.ajoute("mt_arbuste_a", x, y, h - 0.06, cap, float(r.uniform(0.4, 0.75)), tc)
            elif u < 0.88:
                d = float(r.uniform(0.35, 0.9))
                lots.ajoute(ROCS_M[int(r.integers(3))], x, y, h - d * 0.3, cap, d, tc, inc)
            elif not sous_l_oeil:
                lots.ajoute("mt_herbe_seche", x, y, h - 0.05, cap, float(r.uniform(0.5, 0.9)), tc)
            else:
                continue
        n += 1
    for _ in range(420):          # la berge nord au bout du seuil : des rochers à demi enfouis, des fougères
        x, y = float(r.uniform(x0 - 4.0, x0 + 18.0)), y0 + float(r.uniform(6.5, 17.0))
        h = float(pres.lire(x, y))
        if r.random() < 0.22:
            d = float(r.uniform(0.4, 1.3))
            lots.ajoute(ROCS_M[int(r.integers(3))], x, y, h - d * 0.3, r.random() * 360, d, r.random(), float(r.uniform(-14, 14)))
        else:
            nom = ("mt_fougere_a", "mt_fougere_b", "mt_fougere_a", "mt_touffe", "mt_arbuste_a", "mt_racine", "mt_arbuste_b")[int(r.integers(7))]
            lots.ajoute(nom, x, y, h - 0.06, r.random() * 360, float(r.uniform(0.45, 1.0)), r.random())
    return blocs


def sans_cailloux(lots, pres):
    """Dans la clairière du moulin, les petits cailloux semés au hasard faisaient des taches noires isolées : on ne les garde qu'au bord de l'eau."""
    for nom in list(lots.d):
        if not nom.startswith(("mt_caillou", "mt_galet")):
            continue
        A_ = np.concatenate(lots.d[nom])
        x, y = A_[:, 0], A_[:, 1]
        niv = np.where(x < BARRAGE["x"], BARRAGE["amont"], BARRAGE["aval"])
        clair = (x + 537.0) ** 2 + (y + 26.0) ** 2 < 34.0 ** 2
        lots.d[nom] = [A_[~(clair & (pres.lire(x, y) - niv > 0.4))]]
    for nom in list(lots.d):          # rien ne perce la retenue : un bout de rocher luisant au milieu faisait une tache
        if not nom.startswith(("mt_caillou", "mt_galet", "mt_roc")):
            continue
        A_ = np.concatenate(lots.d[nom])
        x, y = A_[:, 0], A_[:, 1]
        retenue = (x > BARRAGE["x"] - 16.0) & (x < BARRAGE["x"] - 1.6) & (np.abs(y - BARRAGE["y"]) < 6.0)
        lots.d[nom] = [A_[~(retenue & (pres.lire(x, y) < BARRAGE["amont"] - 0.25))]]


def carte(g, sentiers, eaux):
    gy, gx = np.gradient(g.H, g.pas)
    ombre = np.clip((-gx * 0.7 + gy * 0.7 + 1) / np.sqrt(gx ** 2 + gy ** 2 + 1) / 1.7, 0, 1)
    t = np.clip(g.H / 320, 0, 1)
    img = np.stack([70 + 150 * t, 110 + 80 * t, 60 + 120 * t], -1) * (0.35 + 0.8 * ombre[..., None])
    img[lac_dist(g.X, g.Y) < 0] = (50, 90, 130)
    for C in eaux:
        img[distance_ligne(g, C, 12.0) < C[:, 3].mean()] = (70, 140, 200)
    for _, P in sentiers:
        img[distance_ligne(g, P, 6.0) < 2.5] = (240, 220, 160)
    for nom, (x, y) in LIEUX.items():
        i, j = int((x - g.x0) / g.pas), int((y - g.y0) / g.pas)
        img[j - 4:j + 5, i - 4:i + 5] = (220, 40, 40)
    png(PLAN / "carte.png", np.clip(img[::-1], 0, 255).astype(np.uint8))


def decor(pres, zb, sentiers, ponts, torrent, ruisseau_bas, marches):
    """Bâtiments, gens, bêtes, sons, lampes, lieux, départ et retour : tout ce que le greffon pose en plus des semis."""
    import montagne_vie
    d = montagne_vie.decor(pres, zb, dict(sentiers), ponts, torrent, ruisseau_bas, LIEUX, CHUTE, BELVEDERE, marches)
    (DATA / "montagne.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    np.savez(PLAN / "decor.npz", ponts=np.array([[*q["p"], q["cap"], q["long"]] for q in ponts] or [[0] * 5]))
    log("décor écrit")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
