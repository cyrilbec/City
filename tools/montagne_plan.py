"""Zone montagneuse (région inventée d'allure appalachienne, les « Monts de la Brume ») : relief érodé, lac, torrent, cascade, sentiers, clairières,
emplacements des bâtiments, de la forêt, des rochers, de la vie. Graine fixe : même carte à chaque fois. Voir docs/MONTAGNE.md.

    python tools/montagne_plan.py            # out/montagne/plan/terrain.npz, out/secteurs/montagne/{plat.json, inst/}, puis la fiche
                                             # du secteur (tools/secteurs.py) ; Data/montagne/ garde vues.json et grille.bin
    python tools/montagne_plan.py --carte    # en plus : out/montagne/plan/carte.png (relief ombré, eau, sentiers)

Posé sur la grande carte (« place » remplie dans monde/zones/04_monts_de_la_brume/zone.json), le relief, le lac et le cours d'eau viennent
de la carte et chaque groupe du quartier (moulin, chute, belvédère, cabane...) y est transporté d'un bloc (CARTE_GROUPES) ; sinon on
engendre le plan à part, comme avant. Options (aussi pour montagne_export.py, après « -- ») :
    --a-part            le plan à part, même si la fiche a une place
    --pose place.json   une place pas encore inscrite dans la fiche
    --sortie DOSSIER    DOSSIER/plan, DOSSIER/Data, DOSSIER/ue au lieu des dossiers du jeu

Repère : mètres, x vers l'est, y vers le nord, z = 0 à la surface du lac."""
import heapq
import json
import math
import sys
import time
import zlib
import struct
import subprocess
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
T0 = time.time()


def _option(nom):
    return sys.argv[sys.argv.index(nom) + 1] if nom in sys.argv else None


def _place():
    """La place du quartier dans la grande carte (champs de Data/zones.json), ou None : plan à part."""
    if "--a-part" in sys.argv:
        return None
    if _option("--pose"):
        return json.loads(Path(_option("--pose")).read_text(encoding="utf-8"))["place"]
    sys.path.insert(0, str(RACINE / "tools"))
    from commun import donnees
    return donnees.places().get("montagne")


POSE = _place()
CARTE = POSE is not None
SORTIE = Path(_option("--sortie")).resolve() if _option("--sortie") else None
PLAN = SORTIE / "plan" if SORTIE else RACINE / "out" / "montagne" / "plan"
DATA = SORTIE / "Data" if SORTIE else RACINE / "unreal" / "VieuxCarre" / "Data" / "montagne"       # vues.json, grille.bin
ATELIER = SORTIE / "Data" if SORTIE else RACINE / "out" / "secteurs" / "montagne"
PLAT = ATELIER / ("montagne.json" if SORTIE else "plat.json")                                      # avec --sortie : un lot, comme avant
UE = SORTIE / "ue" if SORTIE else RACINE / "out" / "montagne" / "ue"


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


def astar(g, depart, but, interdit, raide=0.16, penal=None):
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
            if penal is None:
                v = cc + L * (1 + (p / raide) ** 2 * 1.5 + (25 if p > 0.42 else 0))
            else:          # versants de la carte : on regarde aussi le milieu du pas (pas de ravin enjambé), et l'eau coûte
                m = (H[j + dy // 2, i + dx // 2] + H[j + (dy + 1) // 2, i + (dx + 1) // 2]) / 2
                p = max(p, 2 * abs(m - hc) / L, 2 * abs(H[b, a] - m) / L)
                v = cc + L * (1 + (p / raide) ** 2 * 1.5 + (12 if p > 0.34 else 0) + (90 if p > 0.55 else 0) + (900 if p > 0.9 else 0) + penal[b, a])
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


def astar_cap(g, depart, but, interdit, penal):
    """Sentier de montagne : comme astar, mais le cap fait partie de l'état et tourner coûte, d'où de longs lacets ; au-delà de 45 %,
    le pas est presque interdit."""
    pas, H = g.pas, g.H
    D = [(1, 0), (2, 1), (1, 1), (1, 2), (0, 1), (-1, 2), (-1, 1), (-2, 1), (-1, 0), (-2, -1), (-1, -1), (-1, -2), (0, -1), (1, -2), (1, -1), (2, -1)]
    pas_ = []          # (dx, dy, longueur, points intermédiaires à sonder)
    for dx, dy in D:
        L = math.hypot(dx, dy) * pas
        m = [(dx // 2, dy // 2), ((dx + 1) // 2, (dy + 1) // 2)] if max(abs(dx), abs(dy)) > 1 else []
        pas_.append((dx, dy, L, m))
    virage = [0.0] + [2.0, 6.0, 14.0, 30.0, 60.0, 100.0, 160.0, 240.0]
    nx, ny = g.nx, g.ny
    h = H.tolist()
    ko = interdit.tolist()
    pe = penal.tolist()

    def libre(p):
        i, j = min(max(int(round((p[0] - g.x0) / pas)), 0), nx - 1), min(max(int(round((p[1] - g.y0) / pas)), 0), ny - 1)
        if not ko[j][i]:
            return i, j
        J, I = np.nonzero(~interdit)
        k = int(np.argmin((I - i) ** 2 + (J - j) ** 2))
        return int(I[k]), int(J[k])
    s, t = libre(depart), libre(but)
    cout, pere = {}, {}
    tas = []
    for k in range(16):
        cout[(s[0], s[1], k)] = 0.0
        tas.append((0.0, 0.0, s[0], s[1], k))
    fin = None
    while tas:
        _, cc, i, j, k = heapq.heappop(tas)
        if cc > cout[(i, j, k)]:
            continue
        if (i, j) == t:
            fin = (i, j, k)
            break
        hc = h[j][i]
        for dk in (0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6, 7, -7, 8):
            k2 = (k + dk) % 16
            dx, dy, L, m = pas_[k2]
            a, b = i + dx, j + dy
            if not (0 <= a < nx and 0 <= b < ny) or ko[b][a]:
                continue
            p = abs(h[b][a] - hc) / L
            if m:
                zm = (h[j + m[0][1]][i + m[0][0]] + h[j + m[1][1]][i + m[1][0]]) / 2
                p = max(p, 2 * abs(zm - hc) / L, 2 * abs(h[b][a] - zm) / L)
            v = cc + L * (1 + (p / 0.2) ** 2 + (8 if p > 0.32 else 0) + (40 if p > 0.45 else 0) + (200 if p > 0.7 else 0) + (900 if p > 1.0 else 0)) + virage[abs(dk)] + pe[b][a]
            if v < cout.get((a, b, k2), 1e18):
                cout[(a, b, k2)] = v
                pere[(a, b, k2)] = (i, j, k)
                heapq.heappush(tas, (v + math.hypot(t[0] - a, t[1] - b) * pas * 1.3, v, a, b, k2))
    if fin is None:
        raise RuntimeError(f"pas de sentier de {depart} à {but}")
    ch = [fin]
    while ch[-1] in pere:
        ch.append(pere[ch[-1]])
    P = np.array([(g.x0 + i * pas, g.y0 + j * pas) for i, j, _ in ch[::-1]], float)
    for _ in range(2):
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


# ------------------------------------------------------------------ posé sur la grande carte
def _origine():
    """Le point de la carte (repère de out/carte) où tombe l'origine du plan ; les axes du plan restent ceux de la carte."""
    from commun import donnees
    monde = json.loads((RACINE / "out" / "carte" / "monde.json").read_text(encoding="utf-8"))
    v = donnees.socle()["vieux_carre"]
    cx, cy, ang = monde["ville"]["cathedrale"]
    th = ang - v["cap_cathedrale_ville_rad"]
    assert abs(math.radians(POSE["cap"]) + th) < 1e-4, "cap : le plan doit rester aligné sur la carte"
    du, dw = POSE["u"] - v["cathedrale_ville"][0], POSE["v"] - v["cathedrale_ville"][1]
    return round(cx + math.cos(th) * du - math.sin(th) * dw, 3), round(cy + math.sin(th) * du + math.cos(th) * dw, 3)


ORIGINE = _origine() if CARTE else (0.0, 0.0)
ALT_LAC = POSE["z"] if CARTE else 0.0          # altitude (carte) du z = 0 du plan
EMPRISE = POSE["emprise"] if CARTE else None


def P_(x, y):
    """Point de la grande carte -> plan."""
    return (x - ORIGINE[0], y - ORIGINE[1])


# Chaque groupe garde sa composition d'origine ; posé sur la carte, il tourne autour de son ancre et s'y transporte.
#   nom : (ancre du plan à part x, y, z), (point de la carte x, y), z dans le nouveau plan, cap (degrés), échelle en plan, en hauteur
CARTE_GROUPES = {
    "moulin": ((-548.0, -20.0, 51.5), (712.0, 2582.0), 1.0, -70.0, 1.0, 1.0),          # sur le delta à l'embouchure, le bief vers le SSE
    "chute": ((430.0, 262.0, 13.55), (640.0, 2740.0), 28.0, 31.0, 1.0, 1.0),          # sur Freshet Creek, au pied du versant : le bloc d'origine, tourné
    "belvedere": ((-235.0, 505.0, 150.0), (903.0, 2978.0), 139.0, 0.0, 1.0, 1.0),          # « Watcher's Ledge »
    "belvue": ((-235.0, 505.0, 150.0), (903.0, 2978.0), 139.0, -28.0, 1.0, 1.0),          # ce qu'on regarde de là-haut
    "ponton": ((2.0, -163.0, 0.0), (1056.0, 2696.0), 0.0, 89.0, 1.0, 1.0),          # rive de la cabane : en face, la falaise et la chute se reflètent
    "cabane": ((-128.0, -150.0, 0.0), (1040.0, 2780.0), 0.0, -162.0, 1.0, 1.0),
    "chapelle": ((45.0, -345.0, 52.83), (205.0, 2390.0), 147.8, -82.0, 1.0, 1.0),          # le plateau du sud-ouest : la montagne boisée au fond
    "depart": ((-930.0, -95.0, 0.0), (300.0, 2548.0), 0.0, 25.0, 1.0, 1.0),          # au bout du chemin forestier de la carte
    "cabane2": ((-330.0, 120.0, 0.0), (188.0, 2668.0), 0.0, 135.0, 1.0, 1.0),
    "cabane3": ((250.0, -330.0, 0.0), (1180.0, 2652.0), 0.0, 155.0, 1.0, 1.0),
    "crete": ((-600.0, 660.0, 0.0), (1085.0, 3095.0), 0.0, 0.0, 1.0, 1.0),
    "sud": ((330.0, -470.0, 0.0), (420.0, 2420.0), 0.0, 0.0, 1.0, 1.0),
    "lac": ((170.0, -20.0, 0.0), (1010.0, 2388.0), 0.0, 0.0, 1.7, 1.0),
}


def T(g, x, y):
    """Plan à part -> plan posé, pour le groupe g (sans effet à part)."""
    if not CARTE:
        return x, y
    (ax, ay, _), vers, _, cap, k, _ = CARTE_GROUPES[g]
    c, s = math.cos(math.radians(cap)), math.sin(math.radians(cap))
    ox, oy = P_(*vers)
    dx, dy = (x - ax) * k, (y - ay) * k
    return ox + c * dx - s * dy, oy + s * dx + c * dy


def Ti(g, x, y):
    """L'inverse de T."""
    if not CARTE:
        return x, y
    (ax, ay, _), vers, _, cap, k, _ = CARTE_GROUPES[g]
    c, s = math.cos(math.radians(cap)), math.sin(math.radians(cap))
    ox, oy = P_(*vers)
    dx, dy = x - ox, y - oy
    return ax + (c * dx + s * dy) / k, ay + (-s * dx + c * dy) / k


def Z(g, z):
    if not CARTE:
        return z
    (_, _, az), _, vz, _, _, kv = CARTE_GROUPES[g]
    return vz + (z - az) * kv


def Zi(g, z):
    if not CARTE:
        return z
    (_, _, az), _, vz, _, _, kv = CARTE_GROUPES[g]
    return az + (z - vz) / kv


def CAP(g, a):
    """Un cap (radians) du groupe g."""
    return a + math.radians(CARTE_GROUPES[g][3]) if CARTE else a


class Vue:
    """Une grille posée, lue dans le repère d'origine d'un groupe : les gabarits du quartier s'y appliquent sans changement."""

    def __init__(s, g, groupe):
        s.g, s.groupe = g, groupe

    def lire(s, x, y, A=None, cubique=False):
        X, Y = T(s.groupe, x, y)
        v = s.g.lire(X, Y, A, cubique)
        return Zi(s.groupe, v) if A is None else v


class LotsGroupe:
    """Les copies posées en coordonnées d'origine d'un groupe, rangées à leur place."""

    def __init__(s, lots, groupe):
        s.lots, s.groupe = lots, groupe

    def ajoute(s, nom, x, y, z, lacet, ech, teinte=None, incl=None):
        if CARTE:
            x, y = T(s.groupe, np.asarray(x, float), np.asarray(y, float))
            z = Z(s.groupe, np.asarray(z, float))
            lacet = np.asarray(lacet, float) + CARTE_GROUPES[s.groupe][3]
        s.lots.ajoute(nom, x, y, z, lacet, ech, teinte, incl)


def courbe_posee(groupe, C):
    """Un cours d'eau (x, y, z, demi-largeur) du repère d'origine, posé à sa place."""
    if not CARTE:
        return C
    x, y = T(groupe, C[:, 0], C[:, 1])
    return np.stack([x, y, Z(groupe, C[:, 2]), C[:, 3]], 1)


if CARTE:
    LIEUX = {n: T(g, *LIEUX[n]) for n, g in (("depart", "depart"), ("moulin", "moulin"), ("cabane", "cabane"), ("cabane2", "cabane2"), ("cabane3", "cabane3"),
                                             ("chapelle", "chapelle"), ("ponton", "ponton"), ("chute", "chute"), ("belvedere", "belvedere"), ("crete", "crete"), ("sud", "sud"))}
    BELVEDERE = LIEUX["belvedere"]
    CLAIRIERES = [(P_(x, y), r) for (x, y), r in (((205, 2390), 80), ((728, 2566), 22), ((1035, 2788), 50), ((300, 2548), 36), ((708, 2590), 40), ((702, 2622), 22), ((714, 2566), 22),
                                                 ((188, 2668), 26), ((1180, 2652), 34), ((988, 2784), 26))]


_LAC = None


def lac_dist(x, y):
    """Distance signée approximative à la rive (négative dans le lac)."""
    if CARTE:          # le lac de la carte, avec ses baies, le delta et le pré (lac_carte, écrit par main)
        global _LAC
        if _LAC is None:
            _LAC = dict(np.load(PLAN / "lac.npz"))
        d, (x0, y0, pas) = _LAC["d"], _LAC["g"]
        fx = np.clip((np.asarray(x, float) - x0) / pas, 0, d.shape[1] - 1.001)
        fy = np.clip((np.asarray(y, float) - y0) / pas, 0, d.shape[0] - 1.001)
        i, j = fx.astype(np.int64), fy.astype(np.int64)
        a, b = fx - i, fy - j
        return d[j, i] * (1 - a) * (1 - b) + d[j, i + 1] * a * (1 - b) + d[j + 1, i] * (1 - a) * b + d[j + 1, i + 1] * a * b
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
    H = cascade(belvedere(g.H, X, Y, *BELVEDERE, 150.0), X, Y)
    # le lac : berges douces (grèves) puis fond jusqu'à 11 m
    dl = lac_dist(X, Y)
    berge = lisse(55, 0, dl)
    H = H * (1 - berge) + np.minimum(H, 0.9 + np.maximum(dl, 0) * 0.07) * berge
    H = np.where(dl < 0, -0.35 - 10.5 * lisse(0, 90, -dl) + 0.5 * fbm(X, Y, 25, 3, 8) * lisse(0, 20, -dl), H)
    g.H = H
    return g


def redans(X, Y, bx):
    """De combien la lèvre de la falaise du Guetteur recule (> 0 : vers le nord) : piliers, rentrants et deux couloirs."""
    s = X - bx
    r = 46.0 * fbm(X, X * 0, 61, 3, 71) + 20.0 * fbm(X, Y * 0.4, 19, 3, 72)
    r = np.where(r < 0, r * lisse(12.0, 55.0, np.abs(s)), r)          # rien n'avance devant le point de vue : le lac reste entier
    r += 25.0 * np.exp(-((s - 44.0 - 32.0 * fbm(Y, Y * 0, 23, 2, 73)) / 8.0) ** 2)
    r += 19.0 * np.exp(-((s + 66.0 - 30.0 * fbm(Y, Y * 0, 29, 2, 74)) / 10.0) ** 2)
    return np.minimum(r * lisse(17.0, 36.0, np.abs(s)), 9.0)          # jamais plus au nord que le replat : le sentier de la crête passe derrière


def belvedere(H, X, Y, bx, by, z0):
    """Replat sur un éperon, falaise au sud."""
    d = np.hypot(X - bx, (Y - by) * 1.25) + 22 * fbm(X, Y, 55, 3, 9)
    dal = lisse(95, 24, d)
    H = H * (1 - dal) + (z0 + 0.6 * fbm(X, Y, 14, 3, 1)) * dal
    bord = by - 14 + 10 * fbm(X, Y * 0, 45, 3, 2) + 3 * fbm(X, Y, 11, 3, 3)
    if CARTE:
        bord = bord + redans(X, Y, bx)
    large = np.abs(X - bx) + 55 * fbm(X, Y, 90, 4, 4)
    falaise = lisse(150, 35, large) * lisse(0, 5.5, bord - Y) * lisse(175, 60, bord - Y + 30 * fbm(X, Y, 60, 3, 1))
    if CARTE:
        k = lisse(19.0, 14.0, np.abs(X - bx)) * lisse(by + 9.0, by + 4.0, Y) * (Y >= bord)
        H = H * (1 - k) + z0 * k
    bas = z0 - 52 - 0.55 * np.maximum(bord - Y - 6, 0)
    return np.where((Y < bord) & (falaise > 0), H * (1 - falaise) + np.minimum(H, bas + 5 * fbm(X, Y, 18, 4, 5)) * falaise, H)


def cascade(H, X, Y):
    """Une marche de rocher de 30 m en travers du ruisseau, et sa vasque (repère d'origine)."""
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
    return np.where((au_pied < 14) & (dYg < -10.6), np.minimum(H, pied - 3.4 * lisse(14, 6, au_pied) + 0.2), H)


# ------------------------------------------------------------------ le relief de la carte
def socle_hauteurs(boite, pas):
    """Altitudes du socle de la grande carte sur boite (carrée, repère de la carte), sans le quartier. Gardées dans PLAN."""
    cle = f"{[float(v) for v in boite]} {pas} {(RACINE / 'out' / 'carte' / 'monde.npz').stat().st_mtime_ns} {(RACINE / 'tools' / 'socle_export.py').stat().st_mtime_ns}"
    f = PLAN / f"socle_{int(pas)}.npz"
    if f.exists():
        d = np.load(f)
        if str(d["cle"]) == cle:
            return d["h"]
    from commun import donnees
    places = donnees.places
    donnees.places = lambda: {k: v for k, v in places().items() if k != "montagne"}          # la carte seule
    try:
        import socle_export
        h = socle_export.Socle().terrain(boite, float(pas))[0] / 100.0
    finally:
        donnees.places = places
    np.savez_compressed(f, h=h.astype(np.float32), cle=cle)
    return h.astype(np.float32)


def carte_monde():
    """(monde.json, champs de monde.npz) de la grande carte."""
    monde = json.loads((RACINE / "out" / "carte" / "monde.json").read_text(encoding="utf-8"))
    z = np.load(RACINE / "out" / "carte" / "monde.npz")
    return monde, {k: z[k] for k in ("h", "eau")}


def lit_carte(monde, champ, X, Y, ordre=1):
    """Un champ de la grille de 6,4 m aux points (X, Y) du plan."""
    from scipy import ndimage as ndi
    x0, y0 = monde["boite"][:2]
    return ndi.map_coordinates(champ, [(Y + ORIGINE[1] - y0) / monde["pas"], (X + ORIGINE[0] - x0) / monde["pas"]], order=ordre, mode="nearest")


def bord_emprise(X, Y, large=80.0):
    """0 au bord du quartier, 1 à `large` mètres à l'intérieur : tout détail s'y éteint, hauteurs et pentes égalent la carte."""
    x0, y0, x1, y1 = EMPRISE
    return lisse(0.0, large, np.minimum(np.minimum(X - x0, x1 - X), np.minimum(Y - y0, y1 - Y)))


def ellipse(X, Y, x, y, a, b, graine=5, flou=0.18):
    """Distance signée approximative (m) à une forme arrondie irrégulière centrée en (x, y) du plan ; négative dedans."""
    q = np.hypot((X - x) / a, (Y - y) / b) / (1 + flou * fbm(X, Y, 42, 3, graine) * 2)
    return (q - 1) * min(a, b)


APEX = (706.0, 2652.0)          # où Freshet Creek quitte le versant (repère de la carte)


def eventail(X, Y):
    """Le cône de déjection de Freshet Creek : (distance signée au bord, négative dedans ; rayon relatif 0 à l'apex, 1 au bord ; angle)."""
    ax, ay = P_(*APEX)
    r = np.hypot(X - ax, Y - ay)
    th = (np.arctan2(Y - ay, X - ax) - math.radians(-74.0) + math.pi) % (2 * math.pi) - math.pi
    q = th / math.radians(66.0)
    R = 150.0 * (1.0 + 0.34 * fbm(th * 3.1, th * 0 + 0.7, 1.0, 3, 41)) * (1.0 - 0.34 * np.clip(np.abs(q), 0, 1) ** 2.0)
    R = R * (1.0 + 0.5 * np.exp(-((q + 0.6) / 0.45) ** 2))          # la langue du sud-ouest
    d = np.maximum(r - R, (np.abs(q) - 1.0) * np.maximum(r, 30.0) * 0.8)
    d = d + (10.0 * fbm(X, Y, 27, 3, 42) + 4.5 * fbm(X, Y, 8, 2, 43)) * lisse(20.0, 60.0, r)          # anses et pointes
    racine = (np.hypot((X - ax + 78.0) / 80.0, (Y - ay + 68.0) / 82.0) - 1.0) * 62.0 + 11.0 * fbm(X, Y, 31, 3, 44) + 4.0 * fbm(X, Y, 9, 2, 45)
    d = np.minimum(d, racine)
    return np.where(r < 14.0, np.minimum(d, -1.0), d), np.clip(r / np.maximum(R, 1.0), 0, 1), th


def ravins(H, pas):
    """Profondeur des ravines : là seulement où l'eau se rassemble (accumulation d'écoulement sur une grille de 4 m)."""
    from scipy import ndimage as ndi
    B = ndi.gaussian_filter(H[::2, ::2], 1.0)
    ny, nx = B.shape
    n = ny * nx
    idx = np.arange(n).reshape(ny, nx)
    vers, mieux = idx.copy(), np.zeros((ny, nx))
    P = np.pad(B, 1, mode="edge")
    I = np.pad(idx, 1, mode="edge")
    for dj, di in ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)):
        s = (B - P[1 + dj:ny + 1 + dj, 1 + di:nx + 1 + di]) / math.hypot(dj, di)
        m = s > mieux
        mieux = np.where(m, s, mieux)
        vers = np.where(m, I[1 + dj:ny + 1 + dj, 1 + di:nx + 1 + di], vers)
    acc = [1.0] * n
    v = vers.ravel().tolist()
    for i in np.argsort(-B.ravel(), kind="stable").tolist():
        if v[i] != i:
            acc[v[i]] += acc[i]
    A = np.array(acc).reshape(ny, nx)
    p = np.clip((np.log(A) - math.log(18.0)) / 3.2, 0, 1)
    p = ndi.gaussian_filter(p, 1.1) * 1.5
    return ndi.zoom(p, (H.shape[0] / ny, H.shape[1] / nx), order=1)


# Les lieux repris en bloc du quartier d'origine : centre, demi-côtés, fondu et fondu côté sud (l'aval), dans le repère d'origine.
BLOCS = {"chute": ((430.0, 252.0), (70.0, 72.0), 34.0, 90.0), "chapelle": ((45.0, -345.0), (75.0, 75.0), 28.0, 28.0)}
_ORIGINE = None


def bloc_origine():
    """Le quartier tel qu'il était composé à part (engendré à la demande, au même octet près) : relief, cours d'eau et copies."""
    global _ORIGINE
    if _ORIGINE is None:
        d = PLAN / "origine"
        if not (d / "plan" / "terrain.npz").exists() or (d / "plan" / "terrain.npz").stat().st_mtime < Path(__file__).stat().st_mtime:
            subprocess.run([sys.executable, str(Path(__file__).resolve()), "--a-part", "--sortie", str(d)], check=True, stdout=subprocess.DEVNULL)
        t = np.load(d / "plan" / "terrain.npz")
        x0, y0, pas = (float(v) for v in t["pres_g"])
        g = Grille(x0, y0, x0 + (t["pres"].shape[1] - 1) * pas, y0 + (t["pres"].shape[0] - 1) * pas, pas)
        g.H = t["pres"].astype(np.float64)
        _ORIGINE = dict(sol=g, bas=t["ruisseau_bas"], haut=t["ruisseau_haut"],
                        inst={f.stem: np.fromfile(f, np.float32).reshape(-1, 7) for f in sorted((d / "Data" / "inst").glob("*.bin"))})
    return _ORIGINE


def poids_bloc(g, x, y):
    """1 dans le bloc repris, 0 au-delà du fondu (x, y dans le repère d'origine), bord irrégulier."""
    (cx, cy), (dx, dy), marge, sud = BLOCS[g]
    d = np.maximum(np.maximum((np.abs(x - cx) - dx) / marge, (y - cy - dy) / marge), (cy - y - dy) / sud) + 0.22 * fbm(x, y, 23, 3, 81)
    return lisse(1.0, 0.0, d)


def feuillus_autour(lots, centre, rayon, garde=0.12, graine=91):
    """Autour d'un pré, la lisière est d'automne : les résineux semés par la carte y deviennent des feuillus (quelques-uns restent)."""
    rng = np.random.default_rng(graine)
    feuillus = [n for n in ("mt_feuillu_a", "mt_feuillu_b", "mt_feuillu_c") if n in lots.d]
    for nom in sorted(n for n in lots.d if n.startswith(("mt_sapin", "mt_pin")) or n in ("mt_jeune_sapin", "mt_jeune_pin")):
        a = np.concatenate(lots.d[nom])
        pris = (np.hypot(a[:, 0] - centre[0], a[:, 1] - centre[1]) < rayon) & (rng.random(len(a)) > garde)
        lots.d[nom] = [a[~pris]]
        b = a[pris]
        if not len(b):
            continue
        if nom.startswith("mt_jeune"):
            lots.d.setdefault("mt_jeune_feuillu", []).append(b)
            continue
        quel = rng.integers(len(feuillus), size=len(b))
        for i, n in enumerate(feuillus):
            lots.d[n].append(b[quel == i])


# hauteurs des rochers sculptés (montagne_batis), pour savoir où ils culminent
HAUT_ROC = {"mt_paroi_a": 7.1, "mt_paroi_b": 6.4, "mt_paroi_c": 12.1, "mt_parm_a": 4.3, "mt_parm_b": 6.4, "mt_parm_c": 1.3, "mt_parm_d": 1.2,
            "mt_roc_a": 0.6, "mt_roc_b": 0.5, "mt_roc_c": 0.4, "mt_rocm_a": 0.6, "mt_rocm_b": 0.5, "mt_rocm_c": 0.4}


def retouche_chute(lots, pres, graine=97):
    """La cascade reprise, retouchée : les deux masses de rochers n'ont plus la même taille (celle de gauche, haute, recule dans le
    versant ; celle de droite, basse, passe sous la lèvre), des fougères et des blocs moussus garnissent le mur derrière l'eau,
    quelques érables penchés passent devant le bord."""
    rng = np.random.default_rng(graine)
    lx, ly = CHUTE["levre"]
    cap = CARTE_GROUPES["chute"][3]
    for nom, h in HAUT_ROC.items():
        if nom not in lots.d:
            continue
        a = np.concatenate(lots.d[nom]).copy()
        x, y = Ti("chute", a[:, 0].astype(float), a[:, 1].astype(float))
        z = a[:, 2] - Z("chute", 0.0)
        haut = z + h * a[:, 4]
        pres_levre = (np.abs(x - lx) > 9.0) & (np.abs(x - lx) < 45.0) & (y > ly - 14.0) & (y < ly + 12.0)
        gauche = pres_levre & (x < lx) & (haut > 40.0)
        droite = pres_levre & (x > lx) & (haut > 41.0)
        # à gauche : un pas en arrière, les plus hauts encore un peu plus haut
        nx, ny = T("chute", x, y + 2.6 * gauche)
        a[:, 0], a[:, 1] = nx, ny
        a[:, 2] += np.where(gauche & (haut > 48.0), 1.8, 0.0)
        # à droite : la masse descend sous la lèvre
        baisse = np.where(droite, np.minimum(haut - 42.0, 7.0) * 0.85, 0.0)
        a[:, 2] -= baisse
        lots.d[nom] = [a.astype(np.float32)]

    def seme(noms, n, ux, uy, ech, enfonce, incl=10.0, raide=None):
        """n copies sur le sol, de part et d'autre de l'eau : ux = écart à la coulée, uy = recul sous la lèvre (repère d'origine)."""
        u = rng.uniform(*ux, n) * np.where(rng.random(n) < 0.5, -1.0, 1.0)
        v = rng.uniform(*uy, n)
        X, Y = T("chute", lx + u, ly - v)
        z = pres.lire(X, Y)
        for i in range(n):
            lots.ajoute(noms[int(rng.integers(len(noms)))], X[i], Y[i], z[i] - enfonce, rng.random() * 360, float(rng.uniform(*ech)), rng.random(), (rng.random() - 0.5) * incl)

    seme(("mt_fougere_a", "mt_fougere_b", "mt_fougere_a", "mt_touffe", "mt_arbuste_a"), 520, (3.6, 19.0), (-2.0, 34.0), (0.8, 1.7), 0.15)
    seme(("mt_rocm_a", "mt_rocm_b", "mt_rocm_c"), 300, (3.4, 17.0), (0.0, 30.0), (0.7, 2.2), 0.35, 26.0)
    seme(("mt_parm_c", "mt_parm_d"), 240, (3.8, 15.0), (1.0, 28.0), (0.5, 1.25), 0.55, 22.0)          # des bancs mouillés sur le mur clair
    # les épaulements du haut, roche nue depuis que la masse de droite est plus basse : fourrés, fougères et jeunes érables
    for x0_, x1_, y0_, y1_, n_ in ((444.0, 482.0, 250.0, 280.0, 620), (384.0, 414.0, 252.0, 278.0, 300)):
        x, y = rng.uniform(x0_, x1_, n_), rng.uniform(y0_, y1_, n_)
        X, Y = T("chute", x, y)
        z = pres.lire(X, Y)
        for i in range(n_):
            nom = ("mt_arbuste_a", "mt_arbuste_b", "mt_fougere_a", "mt_touffe", "mt_jeune_feuillu")[int(rng.integers(5 if i % 4 == 0 else 4))]
            lots.ajoute(nom, X[i], Y[i], z[i] - 0.25, rng.random() * 360, float(rng.uniform(1.0, 2.1)), 0.55 + 0.45 * rng.random())
    for x, y, e, vers_ in ((413.5, 250.0, 1.15, 0.0), (408.0, 256.0, 1.05, -15.0), (446.5, 249.0, 1.0, 180.0), (452.0, 254.0, 1.2, 165.0), (443.5, 263.5, 0.8, 200.0), (401.0, 246.0, 1.25, 10.0)):
        X, Y = T("chute", x, y)
        lots.ajoute(("mt_feuillu_a", "mt_feuillu_c", "mt_feuillu_b")[int(rng.integers(3))], X, Y, float(pres.lire(X, Y)) - 0.4, vers_ + cap, e, 0.66 + 0.3 * rng.random(), 9.0)


def habille_ressaut(lots, pres, graine=103):
    """L'escarpement de la carte qui domine la rive, entre la chute et le lac : arbres et fourrés accrochés à la roche, qui ne reste
    nue que par plaques (sans eux, une grande dalle claire se reflète dans le lac)."""
    rng = np.random.default_rng(graine)
    def raideur(x, y):
        return np.hypot(pres.lire(x + 1.0, y) - pres.lire(x - 1.0, y), pres.lire(x, y + 1.0) - pres.lire(x, y - 1.0)) / 2.0

    # semis à la surface de la paroi et non en plan : par case d'un mètre, d'autant plus qu'elle est raide
    x, y = np.meshgrid(np.arange(878.0, 966.0, 1.0), np.arange(384.0, 566.0, 1.0))
    n = rng.poisson(np.hypot(1.0, raideur(x.ravel(), y.ravel())) / 5.0)
    x, y = np.repeat(x.ravel(), n), np.repeat(y.ravel(), n)
    x, y = x + rng.uniform(-0.5, 0.5, x.size), y + rng.uniform(-0.5, 0.5, y.size)
    z = pres.lire(x, y)
    pente = raideur(x, y)
    bon = (z > 1.0) & (z < 85.0) & (pente > 0.7) & (fbm(x, y, 9, 3, graine) + 0.35 * fbm(x, z, 5, 2, graine + 1) > -0.55)
    noms = ("mt_feuillu_a", "mt_feuillu_b", "mt_feuillu_c", "mt_jeune_feuillu", "mt_jeune_pin", "mt_arbuste_a", "mt_arbuste_b")
    for i in np.nonzero(bon)[0]:
        k = int(rng.integers(len(noms)))
        e = float(rng.uniform(0.35, 0.65)) if k < 3 else float(rng.uniform(0.9, 1.8))
        lots.ajoute(noms[k], x[i], y[i], z[i] - 0.3 - 0.25 * min(float(pente[i]), 3.0), rng.random() * 360, e, rng.random())


def greffe_blocs(lots, pres):
    """Les copies (rochers, arbres, fougères, hautes herbes) des blocs repris remplacent celles semées là, au même endroit relatif."""
    o = bloc_origine()
    for g in BLOCS:
        cap = CARTE_GROUPES[g][3]
        for nom, L in list(lots.d.items()):
            a = np.concatenate(L)
            lots.d[nom] = [a[poids_bloc(g, *Ti(g, a[:, 0].astype(float), a[:, 1].astype(float))) < 0.5]]
        for nom, a in o["inst"].items():
            b = a[poids_bloc(g, a[:, 0].astype(float), a[:, 1].astype(float)) >= 0.5].copy()
            if not len(b):
                continue
            haut = b[:, 2] - o["sol"].lire(b[:, 0].astype(float), b[:, 1].astype(float))          # la même hauteur sur le sol, fondu compris
            X, Y = T(g, b[:, 0].astype(float), b[:, 1].astype(float))
            b[:, 0], b[:, 1], b[:, 2] = X, Y, pres.lire(X, Y) + haut
            b[:, 3] += cap
            lots.d.setdefault(nom, []).append(b)


def lac_carte(monde, champs):
    """La rive du lac posé : celle de la carte, découpée de baies et de pointes, plus le delta (moulin) et le pré au bord de l'eau
    (ponton, cabane). Écrit PLAN/lac.npz (distance signée tous les 2 m sur tout le lac) et le renvoie par lac_dist."""
    from scipy import ndimage as ndi
    global _LAC
    pas = 2.0
    x0, y0 = P_(380.0, 1880.0)
    nx, ny = int(1300 / pas) + 1, int(1100 / pas) + 1
    X, Y = np.meshgrid(x0 + pas * np.arange(nx), y0 + pas * np.arange(ny))
    eau = lit_carte(monde, ((champs["eau"] > ALT_LAC - 0.05) & (champs["eau"] < ALT_LAC + 0.05)).astype(np.float32), X, Y) > 0.5
    num, _ = ndi.label(eau)
    eau = num == np.bincount(num[num > 0]).argmax()
    d = np.where(eau, -ndi.distance_transform_edt(eau), ndi.distance_transform_edt(~eau)) * pas
    d = ndi.gaussian_filter(d, 3.0)
    e = bord_emprise(X, Y, 120.0)
    d = d + e * (15.0 * fbm(X, Y, 120, 3, 8) + 6.0 * fbm(X, Y, 34, 3, 9))
    for (cx, cy), a, b, g in (((1022, 2800), 108, 44, 6), ((1183, 2656), 46, 42, 7)):          # pré du ponton et anse du trappeur
        d = np.maximum(d, -ellipse(X, Y, *P_(cx, cy), a, b, g))
    d = np.maximum(d, -eventail(X, Y)[0])          # le cône de déjection du torrent, gagné sur le lac
    PLAN.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(PLAN / "lac.npz", d=d.astype(np.float32), g=[x0, y0, pas])
    _LAC = None


def sculpte_carte(g, monde):
    """Le détail fin que la maille de 6,4 m n'a pas, sur la grille g dont H est le terrain de la carte : ravines, grèves, delta,
    belvédère et cascade. (Le bord est raccordé à la fin, après les cours d'eau et les sentiers.)"""
    from scipy import ndimage as ndi
    X, Y = g.X, g.Y
    carte_ = g.H
    riv = next(r for r in monde["rivieres"] if r.get("nom") == "Freshet Creek")
    Dr = distance_ligne(g, spline([list(P_(q[0], q[1])) for q in riv["pts"]], 2.0), 50.0)
    # falaises et crêtes gauchies (déplacement horizontal) et marches de la maille effacées ; le vallon du torrent reste en place
    lisse_ = ndi.gaussian_filter(carte_, 2.5)
    w = lisse(12.0, 40.0, Dr) * bord_emprise(X, Y, 110.0)
    wx = w * (38.0 * fbm(X, Y, 150, 3, 21) + 11.0 * fbm(X, Y, 42, 3, 23))
    wy = w * (38.0 * fbm(X, Y, 150, 3, 22) + 11.0 * fbm(X, Y, 42, 3, 24))
    g.H = lisse_
    H0 = g.lire(X + wx, Y + wy)
    H0 = carte_ * (1 - lisse(8.0, 30.0, Dr) * bord_emprise(X, Y, 60.0)) + H0 * (lisse(8.0, 30.0, Dr) * bord_emprise(X, Y, 60.0))
    gy, gx = np.gradient(H0, g.pas)
    p0 = np.hypot(gx, gy)
    raide = lisse(0.3, 0.9, p0)
    # le détail ajouté aux versants change d'échelle et de force d'un endroit à l'autre : de grandes bosses ici, rien là, et des
    # ravines seulement dans les creux où l'eau se rassemble
    Xg, Yg = X + 40 * fbm(X, Y, 120, 3, 1), Y + 40 * fbm(X, Y, 120, 3, 2)
    m1 = lisse(-0.20, 0.24, fbm(X, Y, 210, 2, 31))
    m2 = lisse(-0.06, 0.26, fbm(X, Y, 85, 2, 34))
    H = H0 + raide * (m1 * 10.0 * fbm(Xg, Yg, 115, 4, 6) + m2 * 2.6 * fbm(Xg, Yg, 24, 3, 4))
    H = H + (1 - raide) * lisse(25.0, 70.0, H0) * (10.0 * fbm(Xg, Yg, 130, 4, 15) + 1.6 * fbm(X, Y, 28, 3, 16))          # le plateau : buttes et creux
    H = H - 4.5 * ravins(H, g.pas) * raide * lisse(-0.22, 0.12, fbm(X, Y, 260, 2, 35))
    H = H + 0.45 * fbm(X, Y, 23, 3, 11) * lisse(1.0, 12.0, H0) + 0.16 * fbm(X, Y, 6, 3, 2)
    # des replats sur les pentes, allongés suivant les courbes de niveau
    r_ = np.random.default_rng(77)
    cand = np.argwhere((raide > 0.55) & (H0 > 14.0) & (Dr > 40.0))
    gxs, gys = ndi.gaussian_filter(gx, 8), ndi.gaussian_filter(gy, 8)
    for j, i in cand[r_.integers(0, len(cand), 55)]:
        t = math.atan2(gys[j, i], gxs[j, i]) + math.pi / 2
        a_, b_ = r_.uniform(16, 36), r_.uniform(6, 13)
        k_ = int((a_ * 1.6) / g.pas)
        z_ = (slice(max(j - k_, 0), j + k_ + 1), slice(max(i - k_, 0), i + k_ + 1))
        dx, dy = X[z_] - X[j, i], Y[z_] - Y[j, i]
        q = np.hypot((dx * math.cos(t) + dy * math.sin(t)) / a_, (-dx * math.sin(t) + dy * math.cos(t)) / b_) + 0.35 * fbm(X[z_], Y[z_], 14, 3, 36)
        k = lisse(1.45, 0.65, q) * 0.9
        H[z_] = H[z_] * (1 - k) + H[j, i] * k
    # le vallon de Freshet Creek reste celui de la carte : son lit y est déjà sous l'eau et ne remonte jamais
    k = lisse(34.0, 12.0, Dr)
    H = H * (1 - k) + (H0 + 1.4 * fbm(X, Y, 11, 3, 14) * lisse(6.0, 14.0, Dr)) * k
    log("versants")
    # les appuis : un sol doux sous les prés, la chapelle, les cabanes et le départ (un replat à 9 % au plus dans la pente)
    for (cx, cy), r in (((300, 2548), 38.0), ((188, 2668), 28.0), ((1180, 2652), 30.0), ((1040, 2780), 28.0)):
        px, py = P_(cx, cy)
        d = np.hypot(X - px, Y - py) + 9.0 * fbm(X, Y, 31, 3, 37)
        m = d < r
        A = np.stack([np.ones(int(m.sum())), X[m] - px, Y[m] - py], 1)
        c = np.linalg.lstsq(A, H0[m], rcond=None)[0]
        p_ = math.hypot(c[1], c[2])
        if p_ > 0.09:
            c[1:] *= 0.09 / p_
        k = lisse(r * 1.9, r * 0.9, d) * lisse(8.0, 22.0, Dr)
        H = H * (1 - k) + (c[0] + c[1] * (X - px) + c[2] * (Y - py) + 0.35 * fbm(X, Y, 13, 3, 38)) * k
    # les grèves : un replat au bord de l'eau, large dans les prés, étroit sous les rochers
    dl = lac_dist(X, Y)
    large = 7.0 + 22.0 * np.clip(fbm(X, Y, 95, 3, 4), 0, 1)
    for (cx, cy), r in (((712, 2590), 95.0), ((1030, 2806), 92.0), ((1190, 2672), 40.0), ((990, 2790), 50.0)):
        px, py = P_(cx, cy)
        large = np.maximum(large, r * lisse(r * 1.35, r * 0.7, np.hypot(X - px, Y - py)))
    greve = 0.35 + np.maximum(dl, 0) * 0.055 + 0.55 * fbm(X, Y, 21, 3, 5) * lisse(1.0, 9.0, dl)
    bas_ = lisse(48.0, 22.0, H0)          # on ne taille pas les versants : la grève ne prend que le terrain déjà bas
    k = lisse(large + 30.0, large, dl) * bas_
    H = H * (1 - k) + np.minimum(H, greve) * k
    H = np.where((dl >= 0) & (dl < large) & (bas_ > 0.5), np.maximum(H, np.minimum(greve, 0.25 + 0.4 * dl)), H)
    # le cône de déjection : des pierres roulées en éventail, plus raide près de l'apex, rayé d'anciens chenaux
    dc, rr, th = eventail(X, Y)
    r = rr * 150.0
    z = 0.35 + 8.6 * (1 - rr) ** 1.25 + 0.55 * fbm(X, Y, 19, 3, 44) * lisse(0.0, 6.0, dl) + 0.25 * fbm(X, Y, 5, 2, 45)
    z = z - 0.7 * lisse(0.16, 0.02, np.abs(fbm(th * 4.3 + 0.012 * r, th * 0 + r / 210.0, 1.0, 3, 46))) * lisse(14.0, 40.0, r) * lisse(1.0, 8.0, dl)
    z = np.maximum(z, np.minimum(0.25 + 0.3 * dl, 0.9))
    k = lisse(10.0, -4.0, dc) * lisse(-1.0, 1.5, dl) * lisse(34.0, 14.0, H0)
    H = H * (1 - k) + z * k
    fond = -0.35 - 10.5 * lisse(0, 60, -dl) + 0.5 * fbm(X, Y, 25, 3, 8) * lisse(0, 20, -dl)
    k = lisse(55.0, 130.0, -dl)
    H = np.where(dl < 0, fond * (1 - k) + np.minimum(H0, -0.35) * k, H)
    H = belvedere(H, X, Y, *BELVEDERE, Z("belvedere", 150.0))
    # en amont de la chute la vallée s'ouvre (du ciel au-dessus de la lèvre), puis les blocs repris d'origine prennent leur place
    xl, yl = Ti("chute", X, Y)
    plafond = Z("chute", 49.0 + 0.22 * np.maximum(yl - 322.0, 0) + 0.4 * np.maximum(np.abs(xl - 430.0) - 75.0, 0)) + 4.0 * fbm(X, Y, 37, 3, 82)
    k = lisse(150.0, 100.0, np.abs(xl - 430.0)) * lisse(285.0, 315.0, yl) * lisse(600.0, 500.0, yl)
    H = H * (1 - k) + np.minimum(H, plafond) * k
    o = bloc_origine()["sol"]
    for nom in BLOCS:
        xo, yo = Ti(nom, X, Y)
        k = poids_bloc(nom, xo, yo)
        H = H * (1 - k) + Z(nom, o.lire(xo, yo)) * k
    g.H = H
    return g


def cours_carte(monde, g):
    """Freshet Creek dans le quartier, au fil de la rivière de la carte : en amont de la chute (haut), puis de la vasque au lac (bas).
    L'eau suit le niveau de la carte, abaissé là où les berges du terrain sculpté g sont plus basses, et ne remonte jamais.
    Renvoie (haut, bas), tableaux x, y, z de l'eau, demi-largeur."""
    from scipy import ndimage as ndi
    r = next(r for r in monde["rivieres"] if r.get("nom") == "Freshet Creek")
    pts = np.array(r["pts"], float)
    s0 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts[:, :2], axis=0), axis=1))])
    P = spline(pts[:, :2].tolist(), 4.0)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    s = s * s0[-1] / s[-1]
    zP = np.interp(s, s0, pts[:, 2]) - ALT_LAC
    wP = np.interp(s, s0, np.array(r["w"], float))
    PP = np.stack([P[:, 0] - ORIGINE[0], P[:, 1] - ORIGINE[1]], 1)

    def station(x, y):
        return float(s[np.argmin(np.hypot(P[:, 0] - x, P[:, 1] - y))])

    def trace(a, b):
        return [list(P_(*P[i])) for i in range(len(P)) if a < s[i] < b and i % 8 == 0]

    def le_long(p, w, libre, pas=1.5, graine=51):
        """Points tous les 1,5 m en méandres courts, recalés au fond du vallon (là où `libre`), niveau de la rivière et des berges."""
        base = spline(p, 3.0).tolist()
        B_ = spline(base, 1.0)
        M_ = B_ + (meandre(base, 4.5, 55.0, graine) - B_) * lisse(70.0, 230.0, EMPRISE[3] - B_[:, 1])[:, None]
        Q = spline(M_.tolist(), pas)
        t = np.gradient(Q, axis=0)
        t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
        n = np.stack([-t[:, 1], t[:, 0]], 1)
        d = np.arange(-16.0, 16.1, 1.0)
        h = g.lire(Q[:, 0, None] + n[:, 0, None] * d[None], Q[:, 1, None] + n[:, 1, None] * d[None]) + 0.012 * d[None] ** 2
        dec = ndi.gaussian_filter1d(ndi.median_filter(d[np.argmin(h, 1)], 15), 14.0) * libre(Q) * 0.6
        Q = Q + n * dec[:, None]
        k = np.argmin(np.hypot(Q[:, 0, None] - PP[None, :, 0], Q[:, 1, None] - PP[None, :, 1]), 1)
        larg = w(Q, wP[k])
        bk = np.minimum(*[g.lire(Q[:, 0] + n[:, 0] * c * (larg * 1.15 + 1.5), Q[:, 1] + n[:, 1] * c * (larg * 1.15 + 1.5)) for c in (-1, 1)])
        bk = ndi.gaussian_filter1d(ndi.median_filter(bk, 15), 4.0)
        return Q, zP[k], bk, larg

    o = bloc_origine()

    def repris(C, y0_, y1_):
        """Le cours d'eau d'origine entre deux ordonnées (repère d'origine), posé avec le bloc."""
        C = C[(C[:, 1] >= y0_) & (C[:, 1] <= y1_) & (np.abs(C[:, 0] - 430.0) < 90.0)].astype(float)
        X_, Y_ = T("chute", C[:, 0], C[:, 1])
        return np.stack([X_, Y_, Z("chute", C[:, 2]), C[:, 3]], 1)

    haut_nord = EMPRISE[3] + 60.0
    nord = [i for i in range(len(P)) if P[i, 1] - ORIGINE[1] < haut_nord]
    d_haut = repris(o["haut"], 250.0, 420.0)          # du nord vers la lèvre
    d_bas = repris(o["bas"], 180.0, 260.0)          # de la vasque vers la sortie
    tete = d_haut[0]
    nord_k = lambda Q: lisse(110.0, 0.0, EMPRISE[3] - Q[:, 1])          # au bord nord, la largeur et le niveau de la carte
    amont = trace(float(s[nord[0]]), station(tete[0] + ORIGINE[0], tete[1] + ORIGINE[1]) - 60.0) + [list(tete[:2])]
    Q, zr, bk, w = le_long(amont, lambda Q, wm: 3.2 * (1 + 0.3 * fbm(Q[:, 0], Q[:, 1], 23, 3, 9)) * (1 - nord_k(Q)) + wm * nord_k(Q),
                           lambda Q: bord_emprise(Q[:, 0], Q[:, 1], 90.0) * lisse(15.0, 60.0, np.hypot(*(Q - tete[:2]).T)))
    z = zr + (np.minimum(zr, bk - 0.25) - zr) * bord_emprise(Q[:, 0], Q[:, 1], 90.0)
    z = np.maximum(np.minimum.accumulate(z), tete[2])
    z, w = paliers(Q, z, w, 61, garde=(1 - nord_k(Q)) * lisse(2.0, 14.0, np.hypot(*(Q - tete[:2]).T)))
    haut = np.concatenate([np.stack([Q[:, 0], Q[:, 1], np.maximum(z, tete[2]), w], 1), d_haut[1:]])

    fin = d_bas[-1]
    aval = [list(fin[:2])] + [list(P_(*q)) for q in ((712, 2626), (742, 2614), (762, 2590), (780, 2560), (796, 2528))]
    apex = np.array(P_(712.0, 2626.0))
    Q, zr, bk, w = le_long(aval, lambda Q, wm: 3.6 * (1 + 0.35 * fbm(Q[:, 0], Q[:, 1], 19, 3, 9)),
                           lambda Q: lisse(10.0, 50.0, np.hypot(*(Q - fin[:2]).T)) * lisse(10.0, 45.0, np.hypot(*(Q - apex).T)) * (lac_dist(Q[:, 0], Q[:, 1]) > 25))
    s2 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))])
    z = np.minimum(np.minimum(zr, bk - 0.25), fin[2] - 0.02 * s2)
    reste = s2[-1] - s2          # jusqu'au lac sans mur d'eau : la fin descend en rampe (les derniers 60 m seulement)
    z = np.minimum(z, 0.22 * np.maximum(reste - 6.0, 0.0) + 400.0 * lisse(40.0, 90.0, reste))
    z, w = paliers(Q, np.minimum.accumulate(z), w, 62, garde=lisse(4.0, 25.0, reste) * lisse(6.0, 20.0, s2))
    bas = np.concatenate([d_bas, np.stack([Q[:, 0], Q[:, 1], np.minimum(z, fin[2]), w], 1)[1:]])
    return haut, bas[lac_dist(bas[:, 0], bas[:, 1]) > -6]


def paliers(Q, z, w, graine, garde):
    """Un torrent va par paliers : des plats, des ressauts, la largeur qui se pince à la lèvre et s'ouvre en vasque dessous."""
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))])
    r = np.random.default_rng(graine)
    n, zs, w0 = len(z), z.copy(), w.copy()
    w = w * (1 + 0.32 * fbm(s, s * 0, 29, 3, graine % 12) + 0.1 * fbm(s, s * 0, 11, 2, (graine + 3) % 12))
    i = 0
    while i < n - 6:
        j = min(n - 1, i + int(r.uniform(5, 16)))
        chute_max = r.uniform(0.6, 1.4)
        while j > i + 2 and z[i] - z[j] > chute_max:
            j -= 1
        za, zb = z[i], z[j]
        k = max(i, j - 1)
        u = np.clip((s[i:j] - s[i]) / max(1.0, s[k] - s[i]), 0, 1)
        plat = za - (za - zb) * 0.18 * u
        f = lisse(s[k] - 0.3, s[j] + 0.01, s[i:j])
        zs[i:j] = plat * (1 - f) + zb * f
        if za - zb > 0.25:
            a = np.arange(max(0, k - 3), min(n, k + 10))
            w[a] *= 1 - 0.3 * np.exp(-((a - k) / 2.0) ** 2) + 0.55 * np.exp(-((a - k - 4) / 2.5) ** 2)
        i = j
    zs = np.minimum.accumulate(z * (1 - garde) + zs * garde)
    return zs, np.maximum(w0 * (1 - garde) + w * garde, 1.6)


def tient(g, C, sauf=None):
    """Le terrain porte l'eau du cours C : ni vide sous le lit, ni berge plus basse que l'eau (un bourrelet de rocher au besoin)."""
    I = np.arange(len(C), dtype=float)
    D, (Zc, W, Ic) = distance_ligne(g, C, 40.0, (C[:, 2], C[:, 3], I))
    le_long = (Ic > 1.5) & (Ic < len(C) - 2.5) & (lac_dist(g.X, g.Y) > 2) & (D < W * 1.15 + 7.0)          # près du lit, pas au-delà des bouts
    lit = (D < W * 1.15) & le_long
    g.H = np.where(lit, np.maximum(g.H, Zc - 1.8), g.H)
    berge = Zc + 0.35 + 0.5 * fbm(g.X, g.Y, 7, 3, 12) - np.maximum(D - W * 1.15 - 2.5, 0) * 0.8
    pose = le_long & ~lit & (D < 39.0)
    if sauf is not None:
        pose &= ~sauf
    g.H = np.where(pose, np.maximum(g.H, berge), g.H)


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


def torrent_profil(g, pts, graine=17, rive=None):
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
    if rive is not None:          # posé : de la gorge à la retenue, un escalier de roches au lieu de deux grands voiles d'eau larges comme la route
        fin_ = max(6.0, float(s[kb]) - 11.0)          # la retenue : les 11 derniers mètres avant le seuil, à plat
        zc = np.interp(np.clip(np.floor(s / 2.6) * 2.6, 0.0, fin_), [0.0, fin_], [float(z[0]), BARRAGE["amont"]])
        zs[:kb + 1] = zc[:kb + 1]
        zs[kb + 1:] = np.minimum(zs[kb + 1:], BARRAGE["aval"])
        bouts = [(k, h) for k, h in bouts if k > kb + 6]
        bouts += [(int(i) - 1, float(zs[i - 1] - zs[i])) for i in range(1, kb - 6) if zs[i - 1] - zs[i] > 0.12]
        f_ = lisse(fin_ + 6.0, fin_ - 3.0, s)
        w = w * (1 - f_) + (1.9 + 0.5 * fbm(s, np.zeros(n), 7, 2, 12)) * f_
    hors = (rive or lac_dist)(P[:, 0], P[:, 1]) > -5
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
    ATELIER.mkdir(parents=True, exist_ok=True)
    if CARTE:
        loin = milieu = None
        monde, champs = carte_monde()
        x0, y0, x1, y1 = EMPRISE
        pres = Grille(x0, y0, x1, y1, 2.0)
        cote = max(x1 - x0, y1 - y0)
        h = socle_hauteurs((ORIGINE[0] + x0, ORIGINE[1] + y0, ORIGINE[0] + x0 + cote, ORIGINE[1] + y0 + cote), 2.0)
        socle = h[:pres.ny, :pres.nx].astype(np.float64) - ALT_LAC
        log("terrain de la carte")
        lac_carte(monde, champs)
        pres.H = socle.copy()
        sculpte_carte(pres, monde)
    else:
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
    if CARTE:
        ruisseau_haut, ruisseau_bas = cours_carte(monde, pres)
        # le bief du moulin : pris à la sortie de la gorge, il traverse le delta jusqu'au lac ; même profil et même seuil qu'à part
        pts = [Ti("moulin", *P_(712.0, 2624.0)), (-572.0, -20.0), (-530.0, -20.0), (-500.0, -20.0), (-476.0, -20.0)]
        bief, marches = torrent_profil(Vue(pres, "moulin"), [(float(a), float(b)) for a, b in pts], rive=lambda x, y: lac_dist(*T("moulin", x, y)))
        k = lisse(-512.0, -478.0, bief[:, 0])
        bief[:, 2] = np.minimum.accumulate(bief[:, 2] * (1 - k) + Zi("moulin", 0.02) * k)
        torrent = courbe_posee("moulin", bief)
        emissaire = np.array([[1e5, 1e5, 0.0, 1.0], [1e5 + 2, 1e5, 0.0, 1.0]])          # la Haze River sort du quartier : le socle la dessine
        creuse(pres, ruisseau_haut, 1.3)
        creuse(pres, ruisseau_bas, 1.6)
        tient(pres, ruisseau_haut)
        tient(pres, ruisseau_bas)
        d_lit, w_lit = creuse_torrent(pres, torrent)
        lit = pres.H.copy()
    else:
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
        zb[nom] = aplatit(pres, x, y, 6.5, Z("moulin", BARRAGE["aval"] + 1.15), raccord=6.0) if nom == "moulin" else aplatit(pres, x, y, r)
    zb["belvedere"] = float(pres.lire(*BELVEDERE))

    # sentiers
    nav = Grille(pres.x0, pres.y0, pres.x0 + pres.nx * 2 - 2, pres.y0 + pres.ny * 2 - 2, 8.0)
    nav.H = pres.lire(nav.X, nav.Y)
    Xc, Yc = Ti("chute", nav.X, nav.Y)
    interdit = (lac_dist(nav.X, nav.Y) < 6) | ((np.abs(Xc - 428) < 45) & (Yc > (218 if CARTE else 205)) & (Yc < 285))
    bx, by = BELVEDERE
    Xm, Ym = Ti("moulin", nav.X, nav.Y)
    interdit |= (Xm > -606) & (Xm < -500) & (np.abs(Ym - BARRAGE["y"]) < 10)          # pas de sentier à travers la retenue ni la roue
    interdit |= (np.abs(nav.X - bx) < 90) & (nav.Y < by - (6 if CARTE else 18)) & (nav.Y > by - 110)
    Lx = LIEUX
    # les sentiers vont à la porte des bâtiments, pas à travers eux : (lieu, cap de la façade en degrés, distance)
    tourne_ = lambda n: CARTE_GROUPES[n][3] if CARTE else 0.0
    portes = {n: (Lx[n][0] + d * math.sin(math.radians(c + tourne_(n))), Lx[n][1] - d * math.cos(math.radians(c + tourne_(n)))) for n, c, d in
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
    if CARTE:          # mêmes sentiers, entre les lieux posés ; les passages obligés sont ceux des chemins de la carte
        trajets = [("depart", "moulin", [Lx["depart"], P_(308, 2542), P_(468, 2620), P_(590, 2612), Lx["moulin"]]),          # sous la chute, sans la traverser
                   ("lac", "cabane", [Lx["moulin"], P_(850, 2585), P_(975, 2720), Lx["cabane"]]),
                   ("rive", "ponton", [Lx["cabane"], P_(1010, 2790), Lx["ponton"]]),
                   ("chapelle", "chapelle", [Lx["depart"], Lx["chapelle"]]),
                   ("tour", "trappeur", [Lx["cabane"], P_(1140, 2730), Lx["cabane3"], P_(1262, 2700)]),
                   ("montee", "belvedere", [Lx["depart"], P_(468, 2668), P_(545, 2815), P_(625, 2872), P_(730, 2888), P_(848, 2938), Lx["belvedere"]]),
                   ("chute", "chute", [Lx["moulin"], T("chute", 421.0, 197.0)]),          # au fil du ruisseau : le tracé est calculé sur l'eau
                   ("crete", "crete", [Lx["belvedere"], Lx["crete"]])]
    sentiers = []
    penal = None
    if CARTE:
        penal = np.zeros_like(nav.H)
        for C in (torrent, ruisseau_bas, ruisseau_haut):
            raide_ = np.abs(C[np.minimum(np.arange(len(C)) + 8, len(C) - 1), 2] - C[np.maximum(np.arange(len(C)) - 8, 0), 2]) > 8.0          # cascades
            penal += 250.0 * (distance_ligne(nav, C, 30.0) < np.mean(C[:, 3]) + 7.0)
            if raide_.any():          # on ne traverse pas au milieu d'une cascade
                penal += 3000.0 * (distance_ligne(nav, C[raide_], 30.0) < np.mean(C[:, 3]) + 6.0)

    def trajet(nom, etapes):
        P = None
        for a, b in zip(etapes, etapes[1:]):
            q = astar_cap(nav, a, b, interdit, penal) if CARTE else astar(nav, a, b, interdit, 0.16)
            P = q if P is None else np.vstack([P, q[1:]])
        P = spline(P[::2].tolist() + [P[-1].tolist()], 1.5)
        pose_sentier(nom, P)

    def pose_sentier(nom, P):
        for (cx, cy), r in batis.values():
            d = np.hypot(P[:, 0] - cx, P[:, 1] - cy)
            k_ = d < r
            P[k_] = np.array((cx, cy)) + (P[k_] - (cx, cy)) * (r / np.maximum(d[k_], 0.1))[:, None]
        sol = pres.lire(P[:, 0], P[:, 1])
        z = sol.copy()
        jeu = 2.4 if CARTE else 0.9          # sur les versants de la carte, le sentier est taillé en corniche
        for _ in range(400 if CARTE else 120):          # adouci, sans jamais quitter le sol de plus de 90 cm : pas de chaussée en remblai
            z[1:-1] = (z[:-2] + 2 * z[1:-1] + z[2:]) / 4
            z = np.clip(z, sol - jeu, sol + jeu)
        if CARTE:          # pente tenue à 30 % : le sentier entaille ou remblaie le versant là où il le faut
            ds = np.linalg.norm(np.diff(P, axis=0), axis=1) * 0.30
            av, ar = z.copy(), z.copy()
            for i in range(1, len(z)):
                av[i] = min(max(z[i], av[i - 1] - ds[i - 1]), av[i - 1] + ds[i - 1])
            for i in range(len(z) - 2, -1, -1):
                ar[i] = min(max(z[i], ar[i + 1] - ds[i]), ar[i + 1] + ds[i])
            z = np.clip((av + ar) / 2, sol - 5.0, sol + 5.0)
            for C in (torrent, ruisseau_bas, ruisseau_haut):          # au franchissement, le sentier descend à hauteur de pont
                D_ = np.hypot(P[:, 0, None] - C[None, :, 0], P[:, 1, None] - C[None, :, 1])
                d_, i_ = D_.min(1), D_.argmin(1)
                pres_ = d_ < C[i_, 3] + 1.0
                suite = np.convolve(pres_.astype(float), np.ones(31))[15:15 + len(pres_)]          # un sentier qui longe l'eau n'y descend pas
                for i in np.nonzero(pres_ & (suite < 22) & (np.abs(C[i_, 2] + 1.1 - sol) < 4.0))[0]:          # pas au droit d'une chute
                    cible = C[i_[i], 2] + 1.1
                    loin = np.abs(np.arange(len(z)) - i) * 1.5          # et ses abords suivent à 30 %
                    z = np.minimum(z, cible + np.maximum(loin - 6.0, 0) * 0.30)
                    z = np.maximum(z, cible - np.maximum(loin - 6.0, 0) * 0.30)
            z = np.clip(z, sol - 6.0, sol + 6.0)
            for _ in range(10):          # sans ressaut au raccord des ponts
                z[1:-1] = (z[:-2] + 2 * z[1:-1] + z[2:]) / 4
        sentiers.append((nom, np.stack([P[:, 0], P[:, 1], z], 1)))

    for nom, _, etapes in trajets:
        if CARTE and nom == "chute":          # dans la gorge le tracé longe l'eau, rive est, que le chercheur de chemins fuit
            C = ruisseau_bas
            xo, yo = Ti("chute", C[:, 0], C[:, 1])
            fil = C[(yo > 122.0) & (yo < 196.0) & (np.abs(xo - 415.0) < 45.0)][::-1]          # d'aval en amont
            t_ = np.gradient(fil[:, :2], axis=0)
            n_ = np.stack([-t_[:, 1], t_[:, 0]], 1) / (np.linalg.norm(t_, axis=1)[:, None] + 1e-9)
            est = Ti("chute", *(fil[:, :2] + n_).T)[0] - Ti("chute", fil[:, 0], fil[:, 1])[0]
            bord = fil[:, :2] + n_ * (np.sign(est.sum()) * (fil[:, 3] + 2.4))[:, None]
            acces = astar_cap(nav, etapes[0], tuple(bord[2]), interdit, penal)          # du moulin au pied de la gorge, sans enjamber l'eau au hasard
            pose_sentier(nom, spline([tuple(q) for q in acces[:-1:2]] + [tuple(q) for q in bord[3::5]] + [etapes[-1]], 1.5))
        else:
            trajet(nom, etapes)
    if CARTE:          # les chemins et sentiers de la carte arrivent au bord : chacun rejoint le plus proche des nôtres
        from scipy.spatial import cKDTree
        n_ = 0
        for q in entrees_carte(monde, 60.0):
            reseau = np.concatenate([p for _, p in sentiers])[:, :2]
            d, i = cKDTree(reseau).query(q)
            if d > 8.0 and lac_dist(np.array([q[0]]), np.array([q[1]]))[0] > 4.0:
                trajet(f"carte_{n_}", [q, tuple(reseau[i])])
                nom_, P_c = sentiers[-1]          # la carte descend parfois tout droit un escarpement : le chemin s'arrête au bord
                pas_ = np.linalg.norm(np.diff(P_c[:, :2], axis=0), axis=1)
                s_ = np.concatenate([[0], np.cumsum(pas_)])
                q_ = np.arange(0.0, max(s_[-1] - 16.0, 1.0), 4.0)
                raide_ = np.abs(np.interp(q_ + 16.0, s_, P_c[:, 2]) - np.interp(q_, s_, P_c[:, 2])) / 16.0 > 0.55
                if raide_.sum() > 6:
                    fin_ = int(np.searchsorted(s_, q_[raide_][0]))
                    if s_[fin_] > 60.0:
                        sentiers[-1] = (nom_, P_c[:fin_])
                        log("chemin de la carte arrêté au bord de l'escarpement", nom_, int(s_[fin_]), "m sur", int(s_[-1]), "; entrée", [round(float(v)) for v in q])
                    else:
                        sentiers.pop()
                        log("chemin de la carte non raccordé (trop raide)", [round(float(v)) for v in q])
                n_ += 1
    tous = np.concatenate([p for _, p in sentiers])
    if CARTE:
        np.savez_compressed(PLAN / "sentiers_noms.npz", **{n: p for n, p in sentiers})          # pour les contrôles
    # ponts : là où un sentier traverse un cours d'eau
    ponts = []
    for nom, P in sentiers:
        for C in (torrent, emissaire, ruisseau_bas) + ((ruisseau_haut,) if CARTE else ()):
            D_ = np.hypot(P[:, 0, None] - C[None, :, 0], P[:, 1, None] - C[None, :, 1])
            d = D_.min(1)
            sur = d < (C[D_.argmin(1), 3] if CARTE else C[:, 3].mean()) + 0.6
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
                        za, zb_ = (float(a[2]), float(b[2])) if CARTE else (float(pres.lire(a[0], a[1])), float(pres.lire(b[0], b[1])))
                        ponts.append(dict(p=[float(milieu_[0]), float(milieu_[1]), float(max(za, zb_, ze + 0.9))], cap=math.atan2(b[1] - a[1], b[0] - a[0]),
                                          long=float(np.hypot(b[0] - a[0], b[1] - a[1])), sentier=nom))
                    i = j + 1
                else:
                    i += 1
    Ds, (Zs,) = distance_ligne(pres, tous, 18.0 if CARTE else 9.0, (tous[:, 2],))
    eau_pres = np.zeros_like(pres.H, bool)
    for C in (torrent, emissaire, ruisseau_bas, ruisseau_haut):
        eau_pres |= distance_ligne(pres, C, 14.0) < np.mean(C[:, 3]) * 1.15
    large = 3.4 + 1.3 * np.minimum(np.abs(Zs - pres.H), 11.0) if CARTE else 3.2 + 2.0 * np.minimum(np.abs(Zs - pres.H), 2.5)
    k = lisse(large, 1.3 if CARTE else 1.0, Ds) * ~eau_pres * (lac_dist(pres.X, pres.Y) > 1)
    pres.H = pres.H * (1 - k) + Zs * k
    for nom, r in (("moulin", 6), ("cabane", 10), ("cabane2", 5), ("cabane3", 5), ("chapelle", 9)):          # les replats, après les sentiers
        aplatit(pres, *LIEUX[nom], r, zb[nom], raccord=6.0 if nom == "moulin" else 10.0)
    Xm, Ym = Ti("moulin", pres.X, pres.Y)          # le moulin et son seuil, dans leur repère d'origine
    pres.H = np.where((d_lit < w_lit + 0.3) & (np.abs(Xm - BARRAGE["x"]) < 60), np.minimum(pres.H, lit), pres.H)          # ni replat ni sentier dans le lit
    if CARTE:          # le coeur des lieux repris garde son relief d'origine : ni sentier, ni replat, ni lit neuf ne l'entament
        coeur_ = []
        for g_ in BLOCS:
            xo, yo = Ti(g_, pres.X, pres.Y)
            k = lisse(0.6, 1.0, poids_bloc(g_, xo, yo))
            pres.H = pres.H * (1 - k) + Z(g_, bloc_origine()["sol"].lire(xo, yo)) * k
            coeur_.append(k)
        k = Grille(pres.x0, pres.y0, pres.x0 + (pres.H.shape[1] - 1) * pres.pas, pres.y0 + (pres.H.shape[0] - 1) * pres.pas, pres.pas)
        k.H = np.maximum(*coeur_)
        for _, P in sentiers:          # les sentiers y suivent le sol (P est modifié sur place)
            k_ = k.lire(P[:, 0], P[:, 1])
            P[:, 2] = P[:, 2] * (1 - k_) + pres.lire(P[:, 0], P[:, 1]) * k_
        tous = np.concatenate([p for _, p in sentiers])
    if CARTE:          # le lit de l'escalier suit l'eau : ni nappe suspendue, ni torrent au fond d'une tranchée
        xm_ = Ti("moulin", torrent[:, 0], torrent[:, 1])[0]
        C_ = torrent[xm_ < BARRAGE["x"] - 1.0]
        D_, (Zc, Wc) = distance_ligne(pres, C_, 9.0, (C_[:, 2], C_[:, 3]))
        Wc = np.maximum(Wc, 0.5)
        libre = Ds > 1.6
        k = lisse(1.5, 1.05, D_ / Wc) * libre * (Xm < BARRAGE["x"] - 1.0)
        pres.H = pres.H * (1 - k) + (Zc - 0.5) * k
        berge_ = (D_ >= Wc * 1.5) & (D_ < Wc * 1.5 + 2.5) & libre & (Xm < BARRAGE["x"] - 1.0)
        pres.H = np.where(berge_, np.maximum(pres.H, Zc + 0.15 - 0.4 * np.maximum(D_ - Wc * 1.5 - 1.0, 0)), pres.H)
    # au seuil, le terrain (maille de 2 m) descend sous le mur et non devant : sinon son talus masque la nappe d'eau
    seuil = (np.abs(Xm - BARRAGE["x"]) < 1.0) & (np.abs(Ym - BARRAGE["y"]) < 6.2)
    pres.H = np.where(seuil, np.minimum(pres.H, Z("moulin", BARRAGE["aval"] - 0.7)), pres.H)
    # la retenue s'approfondit contre le seuil ; au nord, la berge reste au-dessus de la retenue puis descend en pente, au lieu d'un mur de terre
    dx, dy = Xm - BARRAGE["x"], Ym - BARRAGE["y"]
    pres.H = np.where((dx > -4.5) & (dx < -1.0) & (np.abs(dy) < 5.6), np.minimum(pres.H, Z("moulin", BARRAGE["amont"] - 1.6)), pres.H)
    haut_ = BARRAGE["amont"] + 0.25
    Ho = Zi("moulin", pres.H)
    bas_ = Vue(pres, "moulin").lire(np.full_like(pres.X, BARRAGE["x"] + 9.0), Ym)
    nord = (dx > -7) & (dx < 9) & (dy > 6.4) & (dy < 16)
    t_ = np.clip(dx / 9.0, 0, 1)
    pres.H = np.where(nord, Z("moulin", np.where(dx <= 0, np.maximum(Ho, haut_), haut_ * (1 - t_) + np.minimum(bas_, haut_) * t_)), pres.H)
    if CARTE:          # les sentiers et les replats n'ont pas le droit de vider les berges
        tient(pres, ruisseau_haut, Ds < 2.5)
        tient(pres, ruisseau_bas, Ds < 2.5)
    if CARTE:          # rien ne dépasse sous le regard depuis le rocher du Guetteur : le lac doit se voir en entier
        bx_, by_ = BELVEDERE
        zo = float(pres.lire(bx_, by_ + 3.0)) + 1.7
        loin_ = by_ + 3.0 - pres.Y + redans(pres.X, pres.Y, bx_) * lisse(2.0, 12.0, by_ + 3.0 - pres.Y)
        plafond = zo - 0.34 * loin_ - 1.0
        k = lisse(17.0, 22.0, loin_) * lisse(75.0, 45.0, np.abs(pres.X - bx_) - 0.35 * loin_) * lisse(230.0, 170.0, loin_)
        pres.H = pres.H * (1 - k) + np.minimum(pres.H, plafond + 1.5 * fbm(pres.X, pres.Y, 11, 3, 5)) * k
    if CARTE:          # au bord du quartier, hauteurs et pentes sont exactement celles de la carte
        pres.H = socle + (pres.H - socle) * bord_emprise(pres.X, pres.Y, 70.0)
    for q in sentiers:                                        # altitudes relues sur le sol fini
        q[1][:, 2] = pres.lire(q[1][:, 0], q[1][:, 1])
    log("sentiers", {n: int(len(p) * 1.5) for n, p in sentiers}, "ponts", len(ponts))

    if CARTE:          # au-delà du quartier, c'est le socle qu'on voit : les grilles du milieu et du lointain ne servent plus qu'aux calculs
        milieu = Grille(pres.x0, pres.y0, pres.x[-1], pres.y[-1], 8.0)
        milieu.H = pres.lire(milieu.X, milieu.Y)
        loin = Grille(pres.x0, pres.y0, pres.x[-1], pres.y[-1], 16.0)
        loin.H = pres.lire(loin.X, loin.Y)
    else:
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
    if CARTE:          # une clairière s'arrête où la paroi commence
        meadow = meadow * lisse(0.55, 0.30, pente)
    d_eau = np.minimum(dl, 1e9)
    Dc = np.full_like(pres.H, 1e9)
    for C in (torrent, emissaire, ruisseau_bas, ruisseau_haut):
        Dc = np.minimum(Dc, distance_ligne(pres, C, 20.0) - np.mean(C[:, 3]))
    humide = np.maximum(lisse(3.5, 0.0, d_eau), lisse(4.0, 0.2, Dc))
    lx_, ly_ = CHUTE["levre"]          # grève de galets autour de la vasque
    Xc, Yc = Ti("chute", pres.X, pres.Y)
    humide = np.maximum(humide, lisse(27.0, 17.0, np.hypot(Xc - lx_, (Yc - (ly_ - 18)) * 0.9) + 5 * fbm(pres.X, pres.Y, 9, 3, 8)) * (Yc < ly_))
    sentier = lisse(1.55, 0.75, Ds + 0.35 * fbm(pres.X, pres.Y, 3.0, 2, 4))
    # les cours des bâtiments : terre battue et brune, en plaques, plutôt qu'un pré rasé
    for nom, r_ in (("moulin", 10.0), ("cabane", 9.0), ("chapelle", 6.0)):
        d_ = np.hypot(pres.X - LIEUX[nom][0], pres.Y - LIEUX[nom][1]) + 3.5 * fbm(pres.X, pres.Y, 7, 3, 13)
        sentier = np.maximum(sentier, 0.62 * lisse(r_, r_ * 0.45, d_) * (0.75 + 0.5 * fbm(pres.X, pres.Y, 3.0, 2, 14)))
    if CARTE:          # le mur derrière la coulée, sombre et ruisselant
        humide = np.maximum(humide, lisse(24.0, 13.0, np.abs(Xc - lx_) + 5 * fbm(pres.X, pres.Y, 6, 3, 83)) * (Yc > ly_ - 30) * (Yc < ly_ + 3.0) * lisse(0.25, 0.7, pente))
    roc = lisse(0.85, 1.25, pente + 0.12 * fbm(pres.X, pres.Y, 17, 3, 6))
    np.savez_compressed(PLAN / "terrain.npz", **(dict(socle=socle.astype(np.float32)) if CARTE else {}),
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
        xm, ym = Ti("moulin", x, y)
        for vx, vy, vr in ((-524.0, -9.0, 11.0), (-552.0, -10.0, 9.0), (-520.0, -20.0, 9.0), (-548.0, -20.0, 10.0)):          # on voit la rivière, le seuil et la roue ensemble
            ok &= (xm - vx) ** 2 + (ym - vy) ** 2 > vr ** 2
        # vasque de la cascade et vue dégagée devant le belvédère
        xc, yc = Ti("chute", x, y)
        ok &= np.hypot(xc - 428, yc - 240) > 30
        ok &= ~((np.abs(x - bx) < 55) & (y < by + 8) & (y > by - 75))
        ok &= np.hypot(x - bx, y - by) > 16
        if arbre:          # la trouée devant la chute, depuis le bout du sentier
            ok &= ~((np.abs(xc - 427) < 9 + np.clip(232 - yc, 0, None) * 0.14) & (yc > 180) & (yc < 264))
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
    if CARTE:
        x, y, z, r = semis_alentour(monde, champs, pres)
        foret(x, y, z, r, True)
        n_loin = len(x)
    x, y, r = semis(-3200, -3200, 3200, 3200, 7.6, 31) if not CARTE else (np.zeros(0), np.zeros(0), r)
    hors = ~((x > pres.x0) & (x < pres.x[-1]) & (y > pres.y0) & (y < pres.y[-1]))
    d = np.hypot(np.maximum(np.abs(x + 60) - 1200, 0), np.maximum(np.abs(y - 128) - 960, 0))
    hors &= (r.random(len(x)) < 1.0 - 0.45 * lisse(700, 2300, d)) & (lac_dist(x, y) > 6)
    x, y, = x[hors], y[hors]
    if CARTE:
        x, y = x[:0], y[:0]
    z = milieu.lire(x, y)
    ok = (milieu.lire(x, y, mpente) < 1.2)
    for C in (torrent, emissaire):
        ok &= distance_ligne(milieu, C, 40.0)[np.clip(((y - milieu.y0) / 8).astype(int), 0, milieu.ny - 1), np.clip(((x - milieu.x0) / 8).astype(int), 0, milieu.nx - 1)] > 9
    if not CARTE:
        foret(x[ok], y[ok], z[ok], r, True)
        n_loin = int(ok.sum())
    log("forêt :", n_pres, "arbres de près,", n_loin, "au loin")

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
        xc, yc = Ti("chute", x, y)
        ok &= ~((np.abs(xc - 430) < 13) & (yc > 222) & (yc < 278))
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
        z0 = Z("belvedere", 150.0)
        zz = min(z0 - 3 - r.random() * 44 - 6, z0 - 1.5 - (7.1, 6.1, 11.9)[k_ % 3] * e_)          # aucun banc ne dépasse du replat
        lots.ajoute(("mt_paroi_a", "mt_paroi_b", "mt_paroi_c")[k_ % 3], xx, yy, zz, (r.random() - 0.5) * 40, e_, r.random())
    lx, ly = CHUTE["levre"]
    for k_ in range(90):          # les flancs de la gorge
        u = r.random() * 2 - 1
        xx = lx + u * 42
        if abs(xx - lx) < 13:
            continue
        yy = ly - 2 + 0.10 * max(abs(xx - lx) - 6, 0) - r.random() * 6
        LotsGroupe(lots, "chute").ajoute(("mt_paroi_a", "mt_paroi_b", "mt_paroi_c")[k_ % 3], xx, yy, 13 + r.random() * 27, (r.random() - 0.5) * 44, 0.6 + r.random() * 1.1, r.random())
    # le moulin et la chute s'habillent dans leur repère d'origine
    lm, vm = LotsGroupe(lots, "moulin"), Vue(pres, "moulin")
    lc, vc = LotsGroupe(lots, "chute"), Vue(pres, "chute")
    if CARTE:
        xm, ym = Ti("moulin", torrent[:, 0], torrent[:, 1])
        blocs = blocs_torrent(lm, vm, np.stack([xm, ym, Zi("moulin", torrent[:, 2]), torrent[:, 3]], 1), marches)
    else:
        blocs = blocs_torrent(lots, pres, torrent, marches)
    blocs += abords_seuil(lm, vm)
    if CARTE:
        blocs = [(*T("moulin", x_, y_), d_) for x_, y_, d_ in blocs]
    np.save(PLAN / "blocs_eau.npy", np.array(blocs or [(0, 0, 0)], float))
    rochers_chute(lc, vc)
    if CARTE:          # la chute est plus haute et plus large : deux fois plus de rochers, et le ruisseau habillé de bout en bout
        rochers_chute(lc, vc, graine=183)
        levres_et_ruisseau(lots, pres, ruisseau_bas, lots_levres=lc, z_lit=(0.1, Z("chute", 13.0)))
        ponts_ = [(q["p"][0], q["p"][1]) for q in ponts]
        habille_torrent(lots, pres, ruisseau_bas, ponts_, graine=97, bornes=(-1e9, 1e9))
        habille_torrent(lots, pres, ruisseau_haut, ponts_, graine=98, bornes=(-1e9, 1e9))
        ecarte_des_sentiers(lots, pres, Ds)
    else:
        levres_et_ruisseau(lots, pres, ruisseau_bas)
    sans_cailloux(lots, pres)
    if CARTE:
        habille_eventail(lots, pres, Ds, (torrent, ruisseau_bas))
        habille_abords(lots, pres, sentiers, [LIEUX[n] for n in ("moulin", "cabane", "cabane2", "cabane3", "chapelle", "depart")],
                       (torrent, ruisseau_bas, ruisseau_haut))
        feuillus_autour(lots, LIEUX["chapelle"], 330.0)
        greffe_blocs(lots, pres)
        retouche_chute(lots, pres)
        habille_ressaut(lots, pres)
        nettoie(lots, pres, (torrent, ruisseau_bas, ruisseau_haut))
    log("sous-bois et rochers ; blocs dans l'eau :", len(blocs))

    if CARTE:
        decor(pres, zb, sentiers, ponts, torrent, ruisseau_bas, marches)
        degage_vues(lots, json.loads((DATA / "vues.json").read_text(encoding="utf-8"))["vues"])
    total = lots.ecrit(ATELIER / "inst")
    log("copies :", sum(total.values()), {k_: v for k_, v in sorted(total.items())})

    if not CARTE:
        decor(pres, zb, sentiers, ponts, torrent, ruisseau_bas, marches)
    if CARTE:
        ecrit_sol(pres)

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

    bief = lambda i: (BARRAGE["x"] - 11.0 if CARTE else -568.0) < P[i, 0] < -520.0          # devant le moulin : la retenue et la roue restent dégagées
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


def habille_torrent(lots, pres, C, ponts_libres, graine=87, bornes=(-1180, 40)):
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
    idx = [i for i in range(len(P)) if bornes[0] < P[i, 0] < bornes[1]]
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


def levres_et_ruisseau(lots, pres, bas, graine=89, lots_levres=None, z_lit=(0.1, 12.6)):
    """De petits blocs sur les lèvres de la cascade (le bord de la nappe n'est plus un trait droit) et dans la descente du ruisseau vers le lac."""
    r = np.random.default_rng(graine)
    lx, ly = CHUTE["levre"]
    for dy, z in ((-0.9, 46.0), (-5.8, 35.0), (-10.8, 24.2)):
        for _ in range(16):
            u = float(r.uniform(-4.2, 4.2))
            d = float(r.uniform(0.22, 0.62) if abs(u) < 2.0 else r.uniform(0.4, 1.0))
            (lots_levres or lots).ajoute(ROCS_M[int(r.integers(3))], lx + u, ly + dy + float(r.uniform(-0.5, 0.3)), z - d * float(r.uniform(0.35, 0.55)), r.random() * 360, d, r.random(), (r.random() - 0.5) * 24.0)
    for i in range(len(bas)):
        x, y, z, w = bas[i]
        if z > z_lit[1] or z < z_lit[0]:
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
        x, y = Ti("moulin", A_[:, 0], A_[:, 1])
        niv = np.where(x < BARRAGE["x"], BARRAGE["amont"], BARRAGE["aval"])
        clair = (x + 537.0) ** 2 + (y + 26.0) ** 2 < 34.0 ** 2
        lots.d[nom] = [A_[~(clair & (Vue(pres, "moulin").lire(x, y) - niv > 0.4))]]
    for nom in list(lots.d):          # rien ne perce la retenue : un bout de rocher luisant au milieu faisait une tache
        if not nom.startswith(("mt_caillou", "mt_galet", "mt_roc")):
            continue
        A_ = np.concatenate(lots.d[nom])
        x, y = Ti("moulin", A_[:, 0], A_[:, 1])
        retenue = (x > BARRAGE["x"] - 16.0) & (x < BARRAGE["x"] - 1.6) & (np.abs(y - BARRAGE["y"]) < 6.0)
        lots.d[nom] = [A_[~(retenue & (Vue(pres, "moulin").lire(x, y) < BARRAGE["amont"] - 0.25))]]


def entrees_carte(monde, ecart=40.0):
    """Les points du bord du quartier (un peu à l'intérieur) où arrivent les routes, chemins et sentiers de la carte."""
    x0, y0, x1, y1 = EMPRISE
    lignes = list(monde["routes"]) + list(monde["sentiers"]) + [r["pts"] for r in monde["reseau"]]
    res = []
    for l in lignes:
        p = np.array([P_(q[0], q[1]) for q in l], float)
        dans = (p[:, 0] > x0) & (p[:, 0] < x1) & (p[:, 1] > y0) & (p[:, 1] < y1)
        for i in np.nonzero(dans[1:] != dans[:-1])[0]:
            a, b = (p[i], p[i + 1]) if dans[i + 1] else (p[i + 1], p[i])          # a dehors, b dedans
            for t in np.linspace(0, 1, 40):
                q = a + (b - a) * t
                if x0 < q[0] < x1 and y0 < q[1] < y1:
                    break
            q = (float(np.clip(q[0], x0 + 4, x1 - 4)), float(np.clip(q[1], y0 + 4, y1 - 4)))
            if all(math.dist(q, o) > ecart for o in res):
                res.append(q)
    return res


def semis_alentour(monde, champs, pres):
    """Les arbres lointains autour du quartier (ce qu'on voit du belvédère et de la rive), posés sur le terrain du socle : hors de l'eau,
    des villages, des chemins et des pentes nues, plus clairsemés au loin. Le socle n'y a que des arbres provisoires très clairs."""
    from scipy.spatial import cKDTree
    from commun import donnees
    x0, y0, x1, y1 = EMPRISE
    X0, Y0, X1, Y1 = -1304.0, 1096.0, 2504.0, 4904.0          # repère de la carte
    g = Grille(X0 - ORIGINE[0], Y0 - ORIGINE[1], X1 - ORIGINE[0], Y1 - ORIGINE[1], 8.0)
    g.H = socle_hauteurs((X0, Y0, X1, Y1), 8.0).astype(np.float64) - ALT_LAC
    pente = g.pente()[0]
    x, y, r = semis(x0 - 1100, y0 - 900, x1 + 1100, y1 + 1000, 7.2, 31)
    d = np.hypot(np.maximum(np.maximum(x0 - x, x - x1), 0), np.maximum(np.maximum(y0 - y, y - y1), 0))
    ok = (d > 0) & (r.random(len(x)) < 1.0 - 0.6 * lisse(250, 1100, d))
    x, y = x[ok], y[ok]
    ok = lit_carte(monde, np.isnan(champs["eau"]).astype(np.float32), x, y) > 0.999
    ok &= g.lire(x, y, pente) < 1.9 - 0.65 * np.random.default_rng(34).random(len(x)) ** 3
    z = g.lire(x, y)
    ok &= z + ALT_LAC < 900 + 60 * fbm(x, y, 130, 3, 2)          # la limite des arbres
    lignes = list(monde["routes"]) + list(monde["sentiers"]) + [q["pts"] for q in monde["reseau"]]
    pts = np.concatenate([spline([P_(q[0], q[1]) for q in l], 3.0) for l in lignes if len(l) > 1
                          and any(-2000 < q[0] - ORIGINE[0] < 2400 and -1800 < q[1] - ORIGINE[1] < 2000 for q in l)])
    ok &= cKDTree(pts).query(np.stack([x, y], 1))[0] > 7.0
    for v in donnees.villages():
        px, py = P_(*v["xy"])
        ok &= np.hypot(x - px, y - py) > v.get("emprise", v.get("rayon", 80)) + 12
    ok &= lac_dist(x, y) > 6
    return x[ok], y[ok], z[ok], r


def habille_eventail(lots, pres, Ds, eaux):
    """Le cône de déjection : grèves et anciens chenaux de galets, fourrés bas (des saules) le long de l'eau, joncs à la rive."""
    r = np.random.default_rng(93)
    ax, ay = P_(*APEX)
    n = 60000
    x, y = ax + r.uniform(-150.0, 160.0, n), ay + r.uniform(-175.0, 30.0, n)
    dc, rr, th = eventail(x, y)
    dl = lac_dist(x, y)
    z = pres.lire(x, y)
    ds = pres.lire(x, y, np.minimum(Ds, 50.0))
    de = np.full(n, 1e9)
    for C in eaux:
        for i in range(0, len(C), 3):
            de = np.minimum(de, np.hypot(x - C[i, 0], y - C[i, 1]) - C[i, 3])
    sur = (dc < 3.0) & (dl > -0.3) & (z < 14.0) & (ds > 1.6) & (de > 0.0) & (np.hypot(x - LIEUX["moulin"][0], y - LIEUX["moulin"][1]) > 13.0)
    chenal = np.abs(fbm(th * 4.3 + 0.012 * rr * 150.0, th * 0 + rr * 150.0 / 210.0, 1.0, 3, 46))
    pierres = sur & (((dl < 6.0) & (r.random(n) < 0.5)) | ((chenal < 0.07) & (r.random(n) < 0.45)) | ((de < 3.5) & (r.random(n) < 0.6)))
    for nom, part, e0, e1 in (("mt_galet", 0.55, 0.6, 1.6), ("mt_caillou_b", 0.3, 0.5, 1.3), ("mt_caillou_c", 0.15, 0.6, 1.8)):
        m = pierres & (r.random(n) < part)
        lots.ajoute(nom, x[m], y[m], z[m] - 0.03, r.uniform(0, 360, int(m.sum())), r.uniform(e0, e1, int(m.sum())))
    fourre = sur & (dl > 1.5) & ((dl < 24.0) | (de < 9.0)) & (fbm(x, y, 17, 3, 47) > 0.10) & (ds > 2.5) & (de > 1.0)
    for nom, part, e0, e1 in (("mt_arbuste_a", 0.07, 0.9, 1.9), ("mt_arbuste_b", 0.05, 0.9, 1.7), ("mt_jeune_feuillu", 0.012, 0.8, 1.3)):
        m = fourre & (r.random(n) < part)
        lots.ajoute(nom, x[m], y[m], z[m] - 0.05, r.uniform(0, 360, int(m.sum())), r.uniform(e0, e1, int(m.sum())), r.uniform(0.05, 0.4, int(m.sum())))
    joncs = (dc < 3.0) & (dl > -0.8) & (dl < 1.8) & (z < 1.6) & (fbm(x, y, 11, 3, 48) > 0.14) & (r.random(n) < 0.35)
    lots.ajoute("mt_jonc", x[joncs], y[joncs], z[joncs] - 0.05, r.uniform(0, 360, int(joncs.sum())), r.uniform(0.6, 1.2, int(joncs.sum())))


def habille_abords(lots, pres, sentiers, pts, eaux):
    """Près des sentiers, des maisons et de la chute, le terrain raide ne reste pas lisse : bancs de rocher sculptés sur les parois,
    blocs et buissons au pied (la jonction avec le sol ne se voit plus)."""
    from scipy.spatial import cKDTree
    r = np.random.default_rng(131)
    x0, y0, x1, y1 = EMPRISE
    x, y, _ = semis(x0 + 8, y0 + 8, x1 - 8, y1 - 8, 2.9, 131)
    p, gx, gy = pres.pente()
    pe, ex, ey = pres.lire(x, y, p), pres.lire(x, y, gx), pres.lire(x, y, gy)
    xc, yc = Ti("chute", x, y)
    chute = (np.abs(xc - 430.0) < 68) & (yc > 188) & (yc < 274)
    d_s = cKDTree(np.concatenate([q for _, q in sentiers])[:, :2]).query(np.stack([x, y], 1))[0]
    d_b = cKDTree(np.array(pts, float)).query(np.stack([x, y], 1))[0]
    pres_ = ((d_s < 26) | chute | (d_b < 45)) & (d_s > 2.3) & (lac_dist(x, y) > 0.5) & (d_b > 9)
    for C in eaux:
        d_e, i_e = cKDTree(C[:, :2]).query(np.stack([x, y], 1))
        pres_ &= d_e > C[i_e, 3] * 1.1
    pres_ &= ~((np.abs(xc - 430.0) < 7) & (yc > 222) & (yc < 270))          # la coulée de la chute
    mur = pres_ & (pe > 1.05) & (r.random(len(x)) < np.where(chute, 0.85, 0.55))
    n = int(mur.sum())
    lequel = r.integers(0, 4, n)
    ech = 0.6 + 1.5 * r.random(n) ** 2
    cap = np.degrees(np.arctan2(-ey[mur], -ex[mur])) + 90
    for k_, (nom, haut) in enumerate((("mt_parm_b", 3.0), ("mt_parm_c", 1.6), ("mt_parm_d", 2.0), ("mt_rocm_a", 1.0))):
        m = lequel == k_
        e_ = ech[m] * (1.2 if k_ == 3 else 1.0)
        X_, Y_, yaw_, ton_ = x[mur][m], y[mur][m], cap[m] + r.uniform(-25, 25, int(m.sum())), r.random(int(m.sum()))
        Z_ = pres.lire(X_, Y_) - haut * e_ * 0.58
        if CARTE:          # sous la terrasse du belvédère, aucun banc de roche ne dépasse le replat (vu du garde-corps : des dalles noires)
            garde_ = ~((np.hypot(X_ - BELVEDERE[0], Y_ - BELVEDERE[1]) < 34.0) & (Z_ + HAUT_ROC[nom] * e_ > float(pres.lire(BELVEDERE[0], BELVEDERE[1] + 3.0)) - 0.4))
            X_, Y_, Z_, yaw_, e_, ton_ = X_[garde_], Y_[garde_], Z_[garde_], yaw_[garde_], e_[garde_], ton_[garde_]
        lots.ajoute(nom, X_, Y_, Z_, yaw_, e_, ton_)
    gl = np.maximum(np.hypot(ex, ey), 1e-6)
    amont = pres.lire(x + 4.0 * ex / gl, y + 4.0 * ey / gl, p)
    pied = pres_ & (pe > 0.25) & (pe < 1.05) & (amont > 1.2)
    for nom, part, e0, e1, sous in (("mt_roc_a", 0.12, 0.5, 1.6, 0.3), ("mt_roc_b", 0.12, 0.5, 1.5, 0.3), ("mt_rocm_c", 0.1, 0.4, 1.2, 0.3),
                                    ("mt_arbuste_a", 0.2, 0.8, 1.7, 0.05), ("mt_arbuste_b", 0.15, 0.8, 1.6, 0.05), ("mt_fougere_a", 0.25, 0.8, 1.5, 0.05)):
        m = pied & (r.random(len(x)) < part)
        e_ = r.uniform(e0, e1, int(m.sum()))
        lots.ajoute(nom, x[m], y[m], pres.lire(x[m], y[m]) - e_ * sous, r.uniform(0, 360, int(m.sum())), e_, r.random(int(m.sum())))


def degage_vues(lots, vues):
    """Rien ne bouche les points de vue : arbres et buissons retirés devant l'objectif (distance propre à chaque vue)."""
    loin = {"01": 9, "04": 10, "05": 8, "06": 8, "08": 16, "09": 24, "13": 14, "19": 9}          # 07 et 12 : reprises telles quelles
    gros = ("mt_feuillu", "mt_sapin", "mt_pin", "mt_jeune", "mt_chandelle", "mt_arbuste", "mt_loin")
    for nom, L in lots.d.items():
        if not nom.startswith(gros):
            continue
        a = np.concatenate(L)
        garde = np.ones(len(a), bool)
        for v in vues:
            n = v["nom"][:2]
            if n not in loin:
                continue
            x, y, z = v["p"]
            c, s = math.cos(math.radians(v["cap"])), math.sin(math.radians(v["cap"]))
            u = (a[:, 0] - x) * c + (a[:, 1] - y) * s
            w = -(a[:, 0] - x) * s + (a[:, 1] - y) * c
            demi = math.tan(math.radians(min(v.get("champ", 75), 76) * (0.36 if n == "07" else 0.45)))
            garde &= ~((u > -3.0) & (u < loin[n]) & (np.abs(w) < 3.5 + demi * np.maximum(u, 0)))
            garde &= ~(np.hypot(a[:, 0] - x, a[:, 1] - y) < 5.5)
        lots.d[nom] = [a[garde]]


def nettoie(lots, pres, eaux):
    """Sur les versants raides de la carte : retire ce qui flotte, et la végétation tombée dans l'eau."""
    for nom in list(lots.d):
        if nom.startswith(("mt_paroi", "mt_parm", "mt_feuilles_flot", "mt_loin")):
            continue
        A_ = np.concatenate(lots.d[nom])
        x, y, z = A_[:, 0], A_[:, 1], A_[:, 2]
        dans = (x >= pres.x0) & (x <= pres.x[-1]) & (y >= pres.y0) & (y <= pres.y[-1])
        arbre = nom.startswith(("mt_sapin", "mt_pin", "mt_feuillu", "mt_jeune", "mt_chandelle"))
        ko = dans & (z - pres.lire(x, y) > (1.1 if arbre else 0.55))
        if not nom.startswith(("mt_roc", "mt_galet", "mt_caillou", "mt_bloc", "mt_jonc", "mt_tronc", "mt_racine", "mt_branches")):
            ko |= dans & (lac_dist(x, y) < -0.6) & (pres.lire(x, y) < 1.0)          # une paroi qui sort de l'eau n'est pas dans l'eau
            for C in eaux:
                D_ = np.full(len(x), 1e9)
                W_ = np.zeros(len(x))
                for i in range(0, len(C), 3):
                    d = np.hypot(x - C[i, 0], y - C[i, 1])
                    W_ = np.where(d < D_, C[i, 3], W_)
                    D_ = np.minimum(D_, d)
                ko |= D_ < W_ * 0.85
        lots.d[nom] = [A_[~ko]]


def ecarte_des_sentiers(lots, pres, Ds):
    """Ni rocher ni tronc de l'habillage sur un sentier."""
    for nom in list(lots.d):
        if not nom.startswith(("mt_roc", "mt_parm", "mt_tronc", "mt_bloc")):
            continue
        A_ = np.concatenate(lots.d[nom])
        lots.d[nom] = [A_[pres.lire(A_[:, 0], A_[:, 1], np.minimum(Ds, 50.0)) > 1.3]]


ECHELLE_SOL = 2          # la grille « sol » est en pas de 2 cm (« sol_echelle ») : plus de 327 m de dénivelé au-dessus du lac


def ecrit_sol(g):
    """Le sol du quartier pour le socle de la grande carte (place « sol ») : int32 nx, ny, pas (cm), puis int16, hauteurs au-dessus de z."""
    h = np.round(g.H * 100.0 / ECHELLE_SOL)
    assert np.abs(h).max() < 32767
    (DATA / "grille.bin").write_bytes(np.array((g.nx, g.ny, int(g.pas * 100)), "<i4").tobytes() + h.astype("<i2").tobytes())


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
    PLAT.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    np.savez(PLAN / "decor.npz", ponts=np.array([[*q["p"], q["cap"], q["long"]] for q in ponts] or [[0] * 5]))
    log("décor écrit")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
    if not SORTIE:                             # dans les dossiers du jeu : la fiche du secteur suit
        import secteurs
        secteurs.ecrire("montagne")
