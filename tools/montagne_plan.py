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
CHUTE = dict(levre=(430.0, 262.0), pied=(428.0, 228.0))
RUISSEAU_BAS = [(428, 222), (400, 185), (420, 140), (380, 105), (320, 80)]

BELVEDERE = (-235.0, 505.0)
LIEUX = dict(
    depart=(-930.0, -95.0), moulin=(-505.0, -62.0), cabane=(-128.0, -150.0), cabane2=(-330.0, 120.0), cabane3=(250.0, -330.0), chapelle=(45.0, -345.0),
    ponton=(2.0, -163.0), chute=(428.0, 196.0), belvedere=BELVEDERE, crete=(-600.0, 660.0), sud=(330.0, -470.0))
CLAIRIERES = [((45, -340), 95), ((-150, -185), 55), ((-860, -110), 75), ((300, -320), 60), ((-505, -90), 45), ((-330, 130), 30), ((-210, 40), 55), ((250, -178), 32), ((8, -178), 30)]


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
    seuil = ly - 1 + 0.10 * np.maximum(np.abs(X - lx) - 6, 0) + 2.5 * fbm(X, Y * 0, 9, 3, 7)
    marche = np.where(Y > seuil, haut + 0.30 * np.maximum(Y - seuil, 0) + 0.25 * np.maximum(np.abs(X - lx) - 9, 0), pied + 0.04 * np.maximum(Y - (ly - 40), 0))
    H = H * (1 - zone) + marche * zone
    vasque = np.hypot(X - lx, (Y - (ly - 24)) * 1.15)
    H = np.where(vasque < 17, np.minimum(H, pied - 3.4 * lisse(17, 8, vasque) + 0.2), H)
    au_pied = np.hypot(X - lx, (Y - (ly - 11)) * 1.1)          # la vasque remonte jusqu'au pied de la chute
    H = np.where((au_pied < 14) & (Y < seuil - 0.5), np.minimum(H, pied - 3.4 * lisse(14, 6, au_pied) + 0.2), H)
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
def semis(x0, y0, x1, y1, pas, graine):
    """Points en quinconce secoués (distance minimale assurée à peu près)."""
    r = np.random.default_rng(graine)
    nx, ny = int((x1 - x0) / pas), int((y1 - y0) / (pas * 0.866))
    X, Y = np.meshgrid(x0 + pas * np.arange(nx), y0 + pas * 0.866 * np.arange(ny))
    X = X + (np.arange(ny) % 2)[:, None] * pas * 0.5
    X = X + (r.random(X.shape) - 0.5) * pas * 0.8
    Y = Y + (r.random(Y.shape) - 0.5) * pas * 0.8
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
    ruisseau_haut = cours_eau(pres, RUISSEAU_HAUT, None, 46.0, 1.6, profondeur=0.6)
    ruisseau_haut[:, 2] = np.maximum(ruisseau_haut[:, 2], 46.0 + np.linspace(3.0, 0.0, len(ruisseau_haut)))
    ruisseau_bas = cours_eau(pres, RUISSEAU_BAS, 13.2, 0.0, 2.2)
    torrent = cours_eau(milieu, TORRENT, None, 0.0, 4.2)
    emissaire = cours_eau(milieu, EMISSAIRE, -0.02, -14.0, 4.0)
    for C, p in ((torrent, 1.25), (emissaire, 1.2), (ruisseau_bas, 0.9), (ruisseau_haut, 0.7)):
        creuse(pres, C, p)
        creuse(milieu, C, p, berge=1.0)
    # le lac garde son fond malgré les ruisseaux
    log("cours d'eau")

    # replats des bâtiments
    zb = {}
    for nom, r in (("moulin", 9), ("cabane", 10), ("cabane2", 6), ("cabane3", 6), ("chapelle", 11), ("depart", 14)):
        x, y = LIEUX[nom]
        zb[nom] = aplatit(pres, x, y, r)
    zb["belvedere"] = float(pres.lire(*BELVEDERE))

    # sentiers
    nav = Grille(pres.x0, pres.y0, pres.x0 + pres.nx * 2 - 2, pres.y0 + pres.ny * 2 - 2, 8.0)
    nav.H = pres.lire(nav.X, nav.Y)
    interdit = (lac_dist(nav.X, nav.Y) < 6) | ((np.abs(nav.X - 428) < 45) & (nav.Y > 205) & (nav.Y < 285))
    bx, by = BELVEDERE
    interdit |= (np.abs(nav.X - bx) < 90) & (nav.Y < by - 18) & (nav.Y > by - 110)
    Lx = LIEUX
    # les sentiers vont à la porte des bâtiments, pas à travers eux : (lieu, cap de la façade en degrés, distance)
    portes = {n: (Lx[n][0] + d * math.sin(math.radians(c)), Lx[n][1] - d * math.cos(math.radians(c))) for n, c, d in
              (("moulin", 114.4, 7.0), ("cabane", 122.0, 5.5), ("cabane2", -35.0, 5.5), ("cabane3", 160.0, 5.5), ("chapelle", 12.0, 8.0))}
    batis = {n: (Lx[n], r) for n, r in (("moulin", 6.5), ("cabane", 5.0), ("cabane2", 5.0), ("cabane3", 5.0), ("chapelle", 7.0))}
    Lx = {**LIEUX, **portes}
    trajets = [("depart", "moulin", [Lx["depart"], (-720, -115), Lx["moulin"]]),
               ("lac", "cabane", [Lx["moulin"], (-330, -85), (-150, -128), Lx["cabane"]]),
               ("rive", "ponton", [Lx["cabane"], (-55, -165), Lx["ponton"]]),
               ("chapelle", "chapelle", [Lx["cabane"], (-60, -260), Lx["chapelle"]]),
               ("tour", "cascade", [Lx["chapelle"], Lx["cabane3"], (470, -230), (560, -60), (510, 80), (455, 160), Lx["chute"]]),
               ("montee", "belvedere", [Lx["moulin"], (-420, 40), Lx["cabane2"], (-280, 270), (-330, 420), (BELVEDERE[0] - 30, BELVEDERE[1] + 25), BELVEDERE]),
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
    for nom, r in (("moulin", 8), ("cabane", 10), ("cabane2", 5), ("cabane3", 5), ("chapelle", 9)):          # les replats, après les sentiers
        aplatit(pres, *LIEUX[nom], r, zb[nom], raccord=10.0)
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
    roc = lisse(0.85, 1.25, pente + 0.12 * fbm(pres.X, pres.Y, 17, 3, 6))
    np.savez_compressed(PLAN / "terrain.npz",
                        pres=pres.H.astype(np.float32), pres_g=[pres.x0, pres.y0, pres.pas], milieu=milieu.H.astype(np.float32), milieu_g=[milieu.x0, milieu.y0, milieu.pas],
                        loin=loin.H.astype(np.float32), loin_g=[loin.x0, loin.y0, loin.pas],
                        sentier=(sentier * 255).astype(np.uint8), pre=(meadow * 255).astype(np.uint8), humide=(humide * 255).astype(np.uint8), roc=(roc * 255).astype(np.uint8),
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
        if loin_:
            for k_, m_ in enumerate((res & (alea < 0.5), res & (alea >= 0.5), ~res & (alea < 0.5), ~res & (alea >= 0.5))):
                lots.ajoute(f"mt_loin_{('sapin_a', 'sapin_b', 'feuillu_a', 'feuillu_b')[k_]}", x[m_], y[m_], z[m_] - 0.8, lac[m_], taille[m_], ton[m_])
            return
        for nom, m_, e in (("mt_sapin_a", res & (alea < 0.28), 1.0), ("mt_sapin_b", res & (alea >= 0.28) & (alea < 0.50), 1.0), ("mt_sapin_c", res & (alea >= 0.50) & (alea < 0.86), 1.0), ("mt_pin", res & (alea >= 0.86), 1.0),
                           ("mt_feuillu_a", ~res & (alea < 0.36), 1.0), ("mt_feuillu_b", ~res & (alea >= 0.36) & (alea < 0.66), 1.0), ("mt_feuillu_c", ~res & (alea >= 0.66) & (alea < 0.96), 1.0),
                           ("mt_chandelle", (alea >= 0.985), 1.0)):
            lots.ajoute(nom, x[m_], y[m_], z[m_] - 0.25, lac[m_], taille[m_] * e, ton[m_])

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
    def couvre(nom, pas, graine, portee, proba, ech=(0.8, 1.3), marge=(1.1, 0.4), pre=False, seul_pre=False, rive=None, enfonce=0.05, pentemax=1.0, taches=None):
        x, y, r = semis(pres.x0, pres.y0, pres.x[-1], pres.y[-1], pas, graine)
        ds = pres.lire(x, y, np.minimum(Ds, 80.0))
        ok = (r.random(len(x)) < proba) & (ds < portee)
        x, y = x[ok], y[ok]
        ok = garde(x, y, marge[0], marge[1], pre or seul_pre) & (pres.lire(x, y, pente) < pentemax)
        if seul_pre:
            ok &= pres.lire(x, y, meadow) > 0.45
        if rive is not None:
            d = np.minimum(lac_dist(x, y), pres.lire(x, y, np.minimum(Dc, 50.0)))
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
    couvre("mt_jonc", 0.9, 50, 90, 0.55, (0.7, 1.4), (1.0, -0.4), True, rive=(-0.6, 1.6), taches=(14, 0.06))
    couvre("mt_caillou_a", 3.4, 51, 45, 0.30, (0.3, 1.0), (1.4, 0.2), True, enfonce=0.12)
    couvre("mt_caillou_b", 9.0, 52, 90, 0.45, (0.5, 1.7), (2.4, 0.5), True, enfonce=0.3, pentemax=1.4)
    couvre("mt_galet", 1.3, 53, 120, 0.65, (0.35, 1.1), (0.7, -2.0), True, rive=(-1.8, 1.0), enfonce=0.1)
    couvre("mt_bloc", 6.0, 54, 150, 0.55, (0.35, 1.25), (2.2, -1.5), True, rive=(-2.2, 1.2), enfonce=0.35)
    couvre("mt_souche", 13.0, 55, 40, 0.45, (0.8, 1.5), (2.0, 1.0), enfonce=0.15)
    couvre("mt_tronc", 15.0, 56, 45, 0.45, (0.7, 1.4), (3.0, 1.0), enfonce=0.18, pentemax=0.55)
    couvre("mt_branches", 7.0, 57, 30, 0.45, (0.7, 1.4), (1.6, 0.5))
    couvre("mt_feuilles_mortes", 1.6, 58, 12, 0.55, (0.8, 1.5), (-1.0, 0.3), enfonce=0.0)

    # parois : des bancs de rocher sur les pentes les plus raides (falaise du belvédère, cascade, crêtes)
    def parois(g, pas, graine, seuil, ech, noms, proba):
        x, y, r = semis(g.x0 + 8, g.y0 + 8, g.x[-1] - 8, g.y[-1] - 8, pas, graine)
        p, gx_, gy_ = g.pente()
        ok = (g.lire(x, y, p) > seuil) & (r.random(len(x)) < proba) & (lac_dist(x, y) > 2)
        ok &= ~((np.abs(x - 428) < 9) & (y > 225) & (y < 275))
        x, y = x[ok], y[ok]
        n = len(x)
        cap = np.degrees(np.arctan2(-g.lire(x, y, gy_), -g.lire(x, y, gx_)))          # face vers l'aval
        for k_, nom in enumerate(noms):
            m = (np.arange(n) % len(noms)) == k_
            e_ = ech[0] + (ech[1] - ech[0]) * r.random(m.sum()) ** 2
            haut, fond = {"mt_paroi_a": (7.1, 6.6), "mt_paroi_b": (6.1, 5.3), "mt_paroi_c": (11.9, 4.5), "mt_paroi_loin": (10.6, 10.0)}[nom]
            a_ = np.radians(cap[m])          # le sommet du banc reste sous le sol qui le porte (il ne dépasse pas des crêtes et des replats)
            derriere = g.lire(x[m] - np.cos(a_) * fond * e_ * 0.8, y[m] - np.sin(a_) * fond * e_ * 0.8)
            zz = np.minimum(g.lire(x[m], y[m]) - 1.2, derriere + 0.8 - haut * e_)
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
    for k_ in range(130):
        u = r.random() * 2 - 1
        xx = lx + u * 42
        if abs(xx - lx) < 6.5:
            continue
        yy = ly - 2 + 0.10 * max(abs(xx - lx) - 6, 0) - r.random() * 3
        lots.ajoute(("mt_paroi_a", "mt_paroi_b", "mt_paroi_c")[k_ % 3], xx, yy, 13 + r.random() * 27, (r.random() - 0.5) * 44, 0.6 + r.random() * 1.1, r.random())
    for k_ in range(26):          # derrière la nappe d'eau
        lots.ajoute("mt_paroi_c", lx + (r.random() - 0.5) * 11, ly + 1.6 + r.random() * 1.5, 13 + r.random() * 30, (r.random() - 0.5) * 20, 0.5 + r.random() * 0.7, 0.1)
    for k_ in range(60):          # blocs au pied de la chute
        a = r.random() * 6.283
        d_ = 5 + r.random() ** 0.5 * 17
        xx, yy = lx + d_ * math.cos(a), ly - 24 + d_ * math.sin(a) * 0.8
        lots.ajoute("mt_bloc", xx, yy, float(pres.lire(xx, yy)) - 0.3, r.random() * 360, 0.5 + r.random() * 1.6, r.random())
    log("sous-bois et rochers")

    total = lots.ecrit(DATA / "inst")
    log("copies :", sum(total.values()), {k_: v for k_, v in sorted(total.items())})

    decor(pres, zb, sentiers, ponts, torrent, ruisseau_bas)

    if "--carte" in sys.argv:
        carte(pres, sentiers, (torrent, emissaire, ruisseau_bas, ruisseau_haut))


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


def decor(pres, zb, sentiers, ponts, torrent, ruisseau_bas):
    """Bâtiments, gens, bêtes, sons, lampes, lieux, départ et retour : tout ce que le greffon pose en plus des semis."""
    import montagne_vie
    d = montagne_vie.decor(pres, zb, dict(sentiers), ponts, torrent, ruisseau_bas, LIEUX, CHUTE, BELVEDERE)
    (DATA / "montagne.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    np.savez(PLAN / "decor.npz", ponts=np.array([[*q["p"], q["cap"], q["long"]] for q in ponts] or [[0] * 5]))
    log("décor écrit")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
