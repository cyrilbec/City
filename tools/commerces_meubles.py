"""Meubles soignés des intérieurs (M19) : modèles Poly Haven, matières `i_*`, imprimés, objets de la vie courante. Appelé par tools/commerces_blender.py.

- `Buf` : MeshBuf dont les pavés ont des arêtes cassées (elles accrochent la lumière) et le fil du bois dans le sens de la longueur.
- `Meuble` : un `Buf` et des modèles de assets/interieurs/models (glTF 1k) réunis dans un seul maillage à l'export.
- `matieres(b)` : emplacements de la ville (trimc, glossc, clothc...) -> matières d'intérieur `i_*` (unreal/scripts/commerces.py, MATIERES).
- `installe(K)` : remplace les meubles de K.MEUBLES (K : commerces_blender). Sans assets/interieurs, les anciens meubles restent.
Repère d'un meuble : origine au sol, au milieu du devant ; le devant regarde vers -y."""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np

RACINE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RACINE / "blender"), str(RACINE / "tools")]
import commerce
from commerces_atlas import CASES, DOS
from meshbuf import ID, NO_UV, Frame, MeshBuf, lin, planar, shade

MODELES = RACINE / "assets" / "interieurs" / "models"
TAU = 2 * math.pi
VERSION = 1                                                     # à augmenter si la lecture des modèles change (empreinte des FBX)
EXT = "ext:"                                                    # préfixe des emplacements à laisser tels quels (devanture vue de la rue)
LAITON = "gold"
K = None                                                        # commerces_blender, donné par installe()


# ------------------------------------------------------------------ maillages
def _pave():
    """Pavé à arêtes cassées : 24 points (coin, axe de la face) et faces orientées vers l'extérieur."""
    C = [(i, j, k) for k in (-1, 1) for j in (-1, 1) for i in (-1, 1)]
    num = {(c, a): 3 * n + a for n, c in enumerate(C) for a in range(3)}
    P = lambda c, a: np.array([c[q] * (1. if q == a else .8) for q in range(3)])
    faces = []

    def pose(cles, sorte):
        Q = np.array([P(*x) for x in cles])
        m = Q.mean(0)
        n = m / np.linalg.norm(m)
        ref = Q[0] - m
        u = np.cross(n, ref)
        ordre = sorted(range(len(cles)), key=lambda q: math.atan2(float((Q[q] - m) @ u), float((Q[q] - m) @ ref)))
        faces.append(([num[cles[q]] for q in ordre], sorte))
    for a in range(3):
        for s in (-1, 1):
            pose([(c, a) for c in C if c[a] == s], a)
    for a in range(3):                                          # arêtes parallèles à l'axe a
        b, e = [q for q in range(3) if q != a]
        for s in (-1, 1):
            for t in (-1, 1):
                pose([(c, f) for c in C if c[b] == s and c[e] == t for f in (b, e)], 3)
    for c in C:
        pose([(c, 0), (c, 1), (c, 2)], 3)
    return C, faces


COINS, FACES_PAVE = _pave()
BOIS = {"trimc", "glossc", "i_bois", "i_vernis"}


class Buf(MeshBuf):
    """biseau : largeur des arêtes cassées, en mètres (0 : pavés simples)."""

    def __init__(self, biseau=.0025):
        super().__init__()
        self.biseau = biseau

    def box(self, F, s0, s1, d0, d1, z0, z1, mat, col=(1, 1, 1)):
        dim = (abs(s1 - s0), abs(d1 - d0), abs(z1 - z0))
        c = min(self.biseau, min(dim) * .3)
        if min(dim) < .0035 or c < .0006 or mat in ("neon", "lampglass", "toile"):
            c = 0.
        lo, hi = (min(s0, s1), min(d0, d1), min(z0, z1)), (max(s0, s1), max(d0, d1), max(z0, z1))
        g = dim.index(max(dim))                                # sens du fil
        dec = (math.sin(12.9898 * s0 + 78.233 * d0 + 37.719 * z0) * 437.5453) % 1. if mat in BOIS else 0.
        if c == 0.:
            k = len(self.uv)
            super().box(F, s0, s1, d0, d1, z0, z1, mat, col)
            if mat in BOIS or mat in NO_UV:
                self.uv[k:] = [self._uv(p, a, g, dec) for a, q in ((1, (0, 1, 5, 4)), (0, (1, 2, 6, 5)), (1, (2, 3, 7, 6)), (0, (3, 0, 4, 7)), (2, (4, 5, 6, 7)), (2, (3, 2, 1, 0)))
                               for p in (((s0, d0, z0), (s1, d0, z0), (s1, d1, z0), (s0, d1, z0), (s0, d0, z1), (s1, d0, z1), (s1, d1, z1), (s0, d1, z1))[i] for i in q)]
            return
        L = []
        for i, j, k in COINS:
            e = [(hi if t > 0 else lo)[q] for q, t in enumerate((i, j, k))]
            r = [v - c * t for v, t in zip(e, (i, j, k))]
            L += [(e[0], r[1], r[2]), (r[0], e[1], r[2]), (r[0], r[1], e[2])]
        W = [F.p(*p) for p in L]
        for idx, sorte in FACES_PAVE:
            a = sorte if sorte < 3 else 1
            self.face([W[q] for q in idx], mat, shade(col, 1.22) if sorte == 3 and mat in BOIS else col, [self._uv(L[q], a, g, dec) for q in idx])

    @staticmethod
    def _uv(p, a, g, dec):
        """Coordonnées en mètres dans la face d'axe a ; u suit le fil g."""
        u, v = [q for q in range(3) if q != a]
        if g == v:
            u, v = v, u
        return p[u] + dec, p[v] + dec * .618


def case(genre, k):
    """Rectangle (u0, v0, u1, v1) d'une case de imprimes.png, v vers le haut."""
    x, y, w, h, nx, n = CASES[genre]
    k %= n
    x, y = x + w * (k % nx), y + h * (k // nx)
    return (x + 1) / 2048, 1 - (y + h - 1) / 2048, (x + w - 1) / 2048, 1 - (y + 1) / 2048


def imprime(b, F, genre, k, s0, s1, z0, z1, d=0.):
    """Image debout, tournée vers -d."""
    u0, v0, u1, v1 = case(genre, k)
    b.face([F.p(s0, d, z0), F.p(s1, d, z0), F.p(s1, d, z1), F.p(s0, d, z1)], "i_imprime", (1, 1, 1), [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])


def imprime_plat(b, F, genre, k, s0, s1, d0, d1, z):
    """Image posée à plat, lue depuis -d."""
    u0, v0, u1, v1 = case(genre, k)
    b.face([F.p(s0, d0, z), F.p(s1, d0, z), F.p(s1, d1, z), F.p(s0, d1, z)], "i_imprime", (1, 1, 1), [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])


def rond(b, x, y, z0, prof, mat, col, n=24):
    """Tourné : profil (rayon, hauteur) ; cassures nettes là où le profil tourne de plus de 50 degrés."""
    prof = [(max(r, .0004), z) for r, z in prof]
    a = [TAU * k / n for k in range(n + 1)]
    L = 0.
    ang = [math.atan2(z1 - z0_, r1 - r0) for (r0, z0_), (r1, z1) in zip(prof, prof[1:])]
    for i, ((r0, za), (r1, zb)) in enumerate(zip(prof, prof[1:])):
        l = math.hypot(r1 - r0, zb - za)
        # un anneau décalé d'un dixième de millimètre n'est pas soudé au précédent : l'arête reste vive
        e = 3e-4 * (i % 2) if i and abs((ang[i] - ang[i - 1] + math.pi) % TAU - math.pi) > .87 else 0.
        for k in range(n):
            P = [(x + (r + e) * math.cos(t), y + (r + e) * math.sin(t), z0 + z) for r, z, t in ((r0, za, a[k]), (r0, za, a[k + 1]), (r1, zb, a[k + 1]), (r1, zb, a[k]))]
            m = max(r0, r1)
            b.face(P, mat, col, [(m * a[k], L), (m * a[k + 1], L), (m * a[k + 1], L + l), (m * a[k], L + l)], smooth=True)
        L += l


def coussin(b, F, s0, s1, d0, d1, z0, z1, mat, col, r=.045, gonfle=.35, n=5):
    """Bloc rembourré : pavé à bords ronds, dessus et dessous bombés."""
    lo, hi = np.array((s0, d0, z0), float), np.array((s1, d1, z1), float)
    demi, mil = (hi - lo) / 2, (lo + hi) / 2
    r = min(r, demi.min() * .98)
    t = np.concatenate((np.linspace(-1, -.72, 3), np.linspace(-.4, .4, n - 1), np.linspace(.72, 1, 3)))
    ax = int(np.argmin(demi))                                  # l'axe mince se bombe
    for a in range(3):
        u, v = (a + 1) % 3, (a + 2) % 3
        for s in (-1, 1):
            G = {}
            for i, p in enumerate(t):
                for j, q in enumerate(t):
                    c = np.zeros(3)
                    c[a], c[u], c[v] = s, p, q
                    e = np.clip(c * demi, -(demi - r), demi - r)
                    w = c * demi - e
                    w = np.where(np.abs(np.abs(c) - 1) < 1e-9, np.sign(c) * r, w)
                    w = w / (np.linalg.norm(w) or 1) * r
                    x = e + w
                    if a == ax:
                        x[ax] += s * r * gonfle * (1 - p * p) * (1 - q * q)
                    x = x + mil
                    G[i, j] = (F.p(*x), (float(x[u]), float(x[v])))
            for i in range(len(t) - 1):
                for j in range(len(t) - 1):
                    Q = [G[i, j], G[i + 1, j], G[i + 1, j + 1], G[i, j + 1]]
                    if s < 0:
                        Q.reverse()
                    b.face([q[0] for q in Q], mat, col, [q[1] for q in Q], smooth=True)


def livre(b, x, t, y, prof, z, h, k, ancien, F=ID):
    """Livre debout : dos arrondi illustré vers -y, plats, tranche de tête."""
    W, H, nx, ny = DOS
    u0, u1 = (k % nx + .06) / nx, (k % nx + .94) / nx
    v0, v1 = (1 - .5 + .004, 1 - .004) if ancien else (.004, .5 - .004)
    e = min(.006, t * .28)
    S = ((0., e), (.18, e * .25), (.5, 0.), (.82, e * .25), (1., e))
    um = lambda q: u0 + (u1 - u0) * q
    for (a, da), (c, dc) in zip(S, S[1:]):
        b.face([F.p(x + t * a, y + da, z), F.p(x + t * c, y + dc, z), F.p(x + t * c, y + dc, z + h), F.p(x + t * a, y + da, z + h)], "i_livre", (1, 1, 1),
               [(um(a), v0), (um(c), v0), (um(c), v1), (um(a), v1)], smooth=True)
    vm = v0 + (v1 - v0) * .44
    for X, sens in ((x, -1), (x + t, 1)):                       # plats : la couleur de la reliure
        P = [F.p(X, y + e, z), F.p(X, y + prof, z), F.p(X, y + prof, z + h), F.p(X, y + e, z + h)]
        b.face(P if sens > 0 else P[::-1], "i_livre", (1, 1, 1), [(um(.42), vm), (um(.58), vm), (um(.58), vm + .012), (um(.42), vm + .012)])
    m = min(.0025, t * .15)
    b.face([F.p(x + m, y + e, z + h - .004), F.p(x + t - m, y + e, z + h - .004), F.p(x + t - m, y + prof - .003, z + h - .004), F.p(x + m, y + prof - .003, z + h - .004)], "i_mat", "#d9cba8")
    for q in (x, x + t - m):                                    # épaisseur des plats
        b.face([F.p(q, y + e, z + h), F.p(q + m, y + e, z + h), F.p(q + m, y + prof, z + h), F.p(q, y + prof, z + h)], "i_livre", (1, 1, 1), [(um(.5), vm)] * 4)


def livre_couche(b, F, w, p, z, e, k, ancien=False):
    """Livre à plat, couverture illustrée, dos vers -d."""
    b.box(F, -w / 2 + .003, w / 2 - .003, -p / 2 + .002, p / 2 - .003, z + .002, z + e - .002, "i_mat", "#ddd0ae")
    imprime_plat(b, F, "couverture", k, -w / 2, w / 2, -p / 2, p / 2, z + e)
    W, H, nx, ny = DOS
    u0, u1 = (k % nx + .06) / nx, (k % nx + .94) / nx
    v0, v1 = (.504, .996) if ancien else (.004, .496)
    b.face([F.p(-w / 2, -p / 2, z), F.p(w / 2, -p / 2, z), F.p(w / 2, -p / 2, z + e), F.p(-w / 2, -p / 2, z + e)], "i_livre", (1, 1, 1), [(u0, v0), (u0, v1), (u1, v1), (u1, v0)])
    u, v = (u0 + u1) / 2, v0 + .22
    b.face([F.p(w / 2, -p / 2, z + e), F.p(-w / 2, -p / 2, z + e), F.p(-w / 2, -p / 2 + .0015, z + e + .0004), F.p(w / 2, -p / 2 + .0015, z + e + .0004)], "i_livre", (1, 1, 1), [(u, v)] * 4)
    b.box(F, -w / 2, w / 2, -p / 2, p / 2, z, z + .002, "i_mat", "#3a2a20")


def rangee(b, rng, x0, x1, y, z, hmax, prof=.17, ancien=None, F=ID):
    """Rayon de livres : séries, livres penchés ou couchés, vides."""
    x = x0
    while x < x1 - .025:
        t_ = rng.random()
        if t_ < .07 and x + .25 < x1:
            zz = z
            for _ in range(rng.randint(2, 5)):
                e = rng.uniform(.02, .038)
                a = rng.uniform(-.05, .05)
                G = Frame(F.p(x + .115, y + prof / 2 + .01, 0), (F.u[0] * math.cos(a) - F.u[1] * math.sin(a), F.u[1] * math.cos(a) + F.u[0] * math.sin(a)))
                livre_couche(b, G, .215, .15, zz, e, rng.randrange(64))
                zz += e + .0006
            x += .245
            continue
        if t_ < .14:
            x += rng.uniform(.02, .09)                          # un livre vendu, une place vide
            continue
        k, anc = rng.randrange(64), (rng.random() < .6 if ancien is None else ancien)
        hs = min(hmax, rng.uniform(.19, .29))
        for _ in range(rng.randint(2, 8)):
            t, h = rng.uniform(.018, .042), min(hmax, hs + rng.uniform(-.012, .012))
            if x + t > x1:
                return
            livre(b, x, t, y + rng.uniform(0, .022), prof, z, h, k, anc, F)
            x += t + .0012
            k = k + 1 if rng.random() < .8 else rng.randrange(64)


FORMES = (((.036, 0), (.038, .006), (.038, .165), (.031, .195), (.0145, .222), (.0135, .285), (.0155, .287), (.0155, .3)),          # bourbon
          ((.031, 0), (.033, .005), (.033, .17), (.029, .2), (.014, .24), (.0125, .305), (.0145, .307), (.0145, .32)),              # vin
          ((.041, 0), (.043, .008), (.043, .11), (.038, .14), (.015, .165), (.0135, .215), (.016, .217), (.016, .235)),             # rhum trapu
          ((.028, 0), (.03, .005), (.027, .2), (.012, .26), (.0115, .31), (.0135, .312), (.0135, .325)))                            # liqueur
VERRES = ("#1f3d25", "#4a2208", "#8a5a1c", "#5c1216", "#b9a678", "#16241d", "#9a4a12", "#b8b49a", "#0f1a2a")


def bouteille(b, x, y, z, rng, ech=1., n=16):
    f = rng.randrange(len(FORMES))
    P = [(r * ech, h * ech) for r, h in FORMES[f]]
    c = rng.choice(VERRES)
    rond(b, x, y, z, P[:-2], "i_verre", c, n)
    rond(b, x, y, z, P[-3:] + [(0, P[-1][1])], "i_email" if rng.random() < .5 else "i_mat", rng.choice(("#1b1b1b", "#8c1f24", "#c9a24a", "#b58a5a", "#e6e2d6")), n)
    k, r = rng.randrange(16), P[2][0] + .0006
    u0, v0, u1, v1 = case("etiquette", k)
    z0, z1 = z + P[2][1] * .22, z + P[2][1] * .88
    a0 = -math.pi / 2 + rng.uniform(-.5, .5)
    N = 6
    for q in range(N):
        a, e = a0 + 1.15 * (q / N * 2 - 1), a0 + 1.15 * ((q + 1) / N * 2 - 1)
        ua, ue = u0 + (u1 - u0) * q / N, u0 + (u1 - u0) * (q + 1) / N
        b.face([(x + r * math.cos(a), y + r * math.sin(a), z0), (x + r * math.cos(e), y + r * math.sin(e), z0), (x + r * math.cos(e), y + r * math.sin(e), z1), (x + r * math.cos(a), y + r * math.sin(a), z1)],
               "i_imprime", (1, 1, 1), [(ua, v0), (ue, v0), (ue, v1), (ua, v1)], smooth=True)
    return P[-1][1]


def verre(b, x, y, z, h=.11, r=.034, plein=None):
    rond(b, x, y, z, ((0, .004), (r * .8, .004), (r * .82, 0), (r, h), (r * .94, h), (r * .76, .01)), "i_cristal", "#dfe8ea", 16)
    if plein:
        rond(b, x, y, z, ((r * .78, .012), (r * .86, h * .6), (0, h * .6)), "i_verre", plein, 14)


def chapeau(b, x, y, z, rng, tourne=0.):
    """Feutre ou paille : calotte pincée, bord roulé, ruban."""
    paille = rng.random() < .4
    c = rng.choice(("#c8ab74", "#d9c48f", "#e2d3ac")) if paille else rng.choice(("#231e1c", "#5b3d28", "#7a7268", "#5e1a18", "#1f2b42", "#b8a88c", "#3a4a3a", "#8a6a4a"))
    m = "i_paille" if paille else "i_feutre"
    R, h, a0 = rng.uniform(.145, .175), rng.uniform(.105, .13), tourne + rng.uniform(-.4, .4)
    N, roule = 40, rng.uniform(.015, .04)
    P = [(R, .0), (R * .985, .006), (R * .8, -.002), (.1, .002), (.098, .012), (.0955, h * .55), (.088, h * .86), (.07, h), (.04, h * .93), (0, h * .84)]

    def pt(i, r, zz):
        t = TAU * i / N
        cx, cy = r * 1.0 * math.cos(t), r * .86 * math.sin(t)
        bord = max(0., (r - .1) / (R - .1))
        dz = roule * bord ** 2 * math.cos(t) ** 2 * 1.6 - .012 * bord * abs(math.sin(t))
        if zz > h * .5:                                         # pincements de l'avant
            pin = max(0., -math.sin(t)) ** 2 * (zz / h - .5) * 2
            cx *= 1 - .28 * pin
            dz += .008 * pin
        ca, sa = math.cos(a0), math.sin(a0)
        return x + cx * ca - cy * sa, y + cx * sa + cy * ca, z + .012 + zz + dz
    L = 0.
    for (r0, z0), (r1, z1) in zip(P, P[1:]):
        l = math.hypot(r1 - r0, z1 - z0)
        for i in range(N):
            f = lambda i_, r, zz, v: (pt(i_, r, zz), (max(r0, r1) * TAU * i_ / N, v))
            Q = [f(i, r0, z0, L), f(i + 1, r0, z0, L), f(i + 1, r1, z1, L + l), f(i, r1, z1, L + l)]
            b.face([q[0] for q in Q], m, c, [q[1] for q in Q], smooth=True)
        L += l
    ruban = rng.choice(("#17130f", "#5e1a22", "#1f2b42", "#7a5a2c"))
    for i in range(N):                                          # ruban et son noeud
        Q = [pt(i, .0995, .012), pt(i + 1, .0995, .012), pt(i + 1, .098, .042), pt(i, .098, .042)]
        b.face(Q, "i_soie", ruban, smooth=True)
    p = pt(0, .101, .027)
    b.box(Frame(p, (math.cos(a0), math.sin(a0))), -.002, .006, -.022, .022, -.014, .014, "i_soie", ruban)


def bougie(b, x, y, z, h, c="#e9dcc0", r=.02, flamme=True):
    rond(b, x, y, z, ((r, 0), (r, h - .003), (r * .9, h), (r * .55, h - .002), (0, h - .006)), "i_cire", c, 14)
    for q in range(3):                                          # coulures
        a = 2.1 * q + 13 * x
        b.tube([(x + r * math.cos(a), y + r * math.sin(a), z + h - .002), (x + r * 1.06 * math.cos(a), y + r * 1.06 * math.sin(a), z + h * (.75 - .18 * q))], .0035, "i_cire", c, n=6, r1=.002, smooth=True)
    b.tube([(x, y, z + h - .006), (x, y, z + h + .008)], .0012, "i_mat", "#1a1410", n=4)
    if flamme:
        rond(b, x, y, z + h + .004, ((0, 0), (.0045, .009), (.0035, .02), (0, .034)), "i_flamme", (1., .62, .25), 8)


def bouquet(b, rng, x, y, z, r, h, n, kind=None):
    commerce.bouquet(b, rng, x, y, z, r, h, n, kind, "i_petale")


def abat(b, x, y, z, r0, r1, h, col="#e8d9b4", n=30):
    """Abat-jour de toile : la lumière passe au travers (i_abat), cerclages, ampoule visible dessous."""
    for i in range(n):
        a, e = TAU * i / n, TAU * (i + 1) / n
        P = [(x + r0 * math.cos(a), y + r0 * math.sin(a), z), (x + r0 * math.cos(e), y + r0 * math.sin(e), z), (x + r1 * math.cos(e), y + r1 * math.sin(e), z + h), (x + r1 * math.cos(a), y + r1 * math.sin(a), z + h)]
        b.face(P, "i_abat", col, [(i / n * 6, 0), ((i + 1) / n * 6, 0), ((i + 1) / n * 6, 1), (i / n * 6, 1)], smooth=True)
    for r, zz in ((r0, z), (r1, z + h)):
        b.tube([(x + r * math.cos(TAU * i / n), y + r * math.sin(TAU * i / n), zz) for i in range(n + 1)], .004, "i_soie", shade(col, .55), n=6, smooth=True)
    ampoule(b, x, y, z + h * .32)


def ampoule(b, x, y, z, r=.03, bas=False):
    """Ampoule à filament : boule claire et culot. bas : culot en haut."""
    s = -1 if bas else 1
    P = [(0, s * r * 2.05), (r * .62, s * r * 1.85), (r, s * r * 1.1), (r * .8, s * r * .3), (r * .42, -s * r * .35), (r * .42, -s * r * .5)]
    rond(b, x, y, z, P if bas else P[::-1], "i_ampoule", (1., .78, .5), 14)
    rond(b, x, y, z, ((r * .44, -s * r * .5), (r * .44, -s * r * 1.4)) if bas else ((r * .44, -s * r * 1.4), (r * .44, -s * r * .5)), LAITON, (1, 1, 1), 12)


# ------------------------------------------------------------------ modèles Poly Haven
_modeles = {}
TEXTURES = {}                                                   # emplacement ph_* -> images du modèle (écrit dans le manifeste)
JETE = ("glass", "fringe", "flame")                             # vitres et franges translucides : Nanite n'en veut pas
AMPOULES = ("lamps_classic_chandelier_1", "Chandelier_02_bulb", "lantern_chandelier_01_lamp", "desk_lamp_arm_01_light")


def presents():
    return (MODELES / "Sofa_01" / "Sofa_01.gltf").exists()


def _images(nom):
    """Images de chaque matériau d'un glTF : couleur, normale (OpenGL), occlusion-rugosité-métal."""
    g = json.loads((MODELES / nom / f"{nom}.gltf").read_text(encoding="utf-8"))
    im = lambda t: str(MODELES / nom / g["images"][g["textures"][t["index"]]["source"]]["uri"]).replace("\\", "/") if t else None
    res = {}
    for m in g.get("materials", ()):
        p = m.get("pbrMetallicRoughness", {})
        res[m["name"]] = {"C": im(p.get("baseColorTexture")), "N": im(m.get("normalTexture")), "ARM": im(p.get("metallicRoughnessTexture")),
                          "couleur": p.get("baseColorFactor", [1, 1, 1, 1])[:3], "rug": p.get("roughnessFactor", 1.), "metal": p.get("metallicFactor", 1.)}
    return res


def modele(nom):
    """Objets d'un modèle : {objet: (maillage prêt, sommets)}, transformations appliquées, matériaux renommés ph_*."""
    if nom in _modeles:
        return _modeles[nom]
    avant, mats = set(bpy.data.objects), set(bpy.data.materials)
    bpy.ops.import_scene.gltf(filepath=str(MODELES / nom / f"{nom}.gltf"))
    images, res = _images(nom), {}
    for m in set(bpy.data.materials) - mats:
        base = m.name if m.name in images else m.name.rsplit(".", 1)[0]
        m.name = "ph_" + base.replace(" ", "_")
        m["ph"] = base
    neufs = [o for o in set(bpy.data.objects) - avant if o.type == "MESH"]
    bpy.context.view_layer.update()
    for o in sorted(neufs, key=lambda o: o.name):
        me = o.data.copy()
        R = o.matrix_world.to_euler()
        me.transform(o.matrix_world)
        if "GothicCabinet_01_door" in o.name or "painted_wooden_cabinet_door" in o.name:       # portes entrouvertes dans le modèle : on les ferme
            from mathutils import Matrix
            t = o.matrix_world.translation
            me.transform(Matrix.Translation(t) @ Matrix.Rotation(-R.z, 4, "Z") @ Matrix.Translation(-t))
        if "drawer" in o.name and nom == "CashRegister_01":
            from mathutils import Matrix
            me.transform(Matrix.Translation((0, .185, 0)))
        jete = [i for i, m in enumerate(me.materials) if m and any(j in m["ph"] for j in JETE) and "wine" not in m["ph"]]
        if jete:
            import bmesh
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in jete], context="FACES")
            bm.to_mesh(me)
            bm.free()
        if not len(me.polygons):
            continue
        if len(me.polygons) > 45000 and nom not in ("book_encyclopedia_set_01",):       # petits objets trop détaillés pour leur taille
            t_ = bpy.data.objects.new("t_", me)
            bpy.context.scene.collection.objects.link(t_)
            d = t_.modifiers.new("d", "DECIMATE")
            d.ratio = 30000 / len(me.polygons)
            bpy.context.view_layer.update()
            me = bpy.data.meshes.new_from_object(t_.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            bpy.data.objects.remove(t_)
        for u in list(me.uv_layers)[1:]:
            me.uv_layers.remove(u)
        me.uv_layers[0].name = "UVMap"
        for a in list(me.color_attributes):
            me.color_attributes.remove(a)
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        res[o.name.split(".")[0]] = (me, co.reshape(-1, 3))
        for m in me.materials:
            if m:
                TEXTURES.setdefault(m.name, dict(images.get(m["ph"], {}), ampoule=m["ph"] in AMPOULES))
    for o in set(bpy.data.objects) - avant:
        bpy.data.objects.remove(o)
    _modeles[nom] = res
    return res


class Meuble:
    """Un Buf (géométrie dessinée ici) et des copies de modèles."""

    def __init__(self, b=None):
        self.b, self.pieces = b or Buf(), []

    def ph(self, nom, x=0., y=0., z=0., rot=0., ech=1., col=(1, 1, 1), garde=None, sauf=(), centre=False, coucher=0.):
        """Pose un modèle. ech : nombre ou (x, y, z). garde : morceaux gardés (par bout de nom). centre : ramené sur son milieu au sol."""
        from mathutils import Matrix
        e = ech if isinstance(ech, tuple) else (ech,) * 3
        M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(rot, 4, "Z") @ Matrix.Rotation(coucher, 4, "X") @ Matrix.Diagonal((*e, 1.))
        O = {n: v for n, v in modele(nom).items() if (garde is None or any(g in n for g in garde)) and not any(s in n for s in sauf)}
        if not O:
            raise SystemExit(f"modèle {nom} : aucun morceau {garde}")
        if centre:
            P = np.concatenate([v[1] for v in O.values()])
            lo, hi = P.min(0), P.max(0)
            M = M @ Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
        self.pieces += [(nom, n, me, co, M, tuple(lin(col))) for n, (me, co) in O.items()]
        return self

    @property
    def mats(self):
        r = dict.fromkeys(self.b.mats)
        for p in self.pieces:
            r.update(dict.fromkeys(m.name for m in p[2].materials if m))
        return r

    @property
    def sizes(self):
        return range(len(self.b.sizes) + sum(len(p[2].polygons) for p in self.pieces))

    def sommets(self):
        L = [np.array(self.b.v, np.float32).reshape(-1, 3)]
        for _, _, _, co, M, _ in self.pieces:
            A = np.array(M, np.float32)
            L.append(co @ A[:3, :3].T + A[:3, 3])
        return np.concatenate(L)

    def cle(self):
        return [VERSION] + [(n, m, [round(x, 5) for r in M for x in r], c) for n, m, _, _, M, c in self.pieces]

    def build(self, nom, coll):
        obs = [self.b.build(nom, coll)] if self.b.sizes else []
        for _, n, me, _, M, c in self.pieces:
            m2 = me.copy()
            m2.transform(M)
            A = m2.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
            A.data.foreach_set("color", np.tile(np.array((*c, 1.), np.float32), len(m2.loops)))
            o = bpy.data.objects.new(nom + "_" + n, m2)
            coll.objects.link(o)
            obs.append(o)
        ob = obs[0]
        if len(obs) > 1:
            for m in [o.data for o in obs]:
                m.color_attributes.active_color = m.color_attributes["Col"]
            vl = bpy.context.view_layer
            vl.update()
            for o in vl.objects:
                if o:
                    o.select_set(False)
            for o in obs:
                o.select_set(True)
            vl.objects.active = ob
            restes = [o.data for o in obs[1:]]
            bpy.ops.object.join()
            for m in restes:
                if not m.users:
                    bpy.data.meshes.remove(m)
        ob.name = ob.data.name = nom
        return ob


# ------------------------------------------------------------------ matières
def matieres(b):
    """Emplacements de la ville -> matières d'intérieur ; donne des UV en mètres aux faces qui n'en ont pas."""
    noms = {k: m for m, k in b.mats.items()}
    fixe = {"iron": "i_fer", "gold": "i_laiton", "alloy": "i_acier", "bronze": "i_bronze", "stone_smooth": "i_marbre", "curb": "i_marbre", "reflecteur": "i_miroir", "shopglass": "i_vitre",
            "clothc": "i_tissu", "trimc.": "i_peint", "stucco_clean": "i_mur", "beam": "i_poutre", "planks": "i_plancher", "rubber": "i_mat"}
    n = 0
    mats = dict(b.mats)
    for f, (k, t) in enumerate(zip(b.mat, b.sizes)):
        m = noms[k]
        if m.startswith(EXT):
            n += t
            continue
        s = fixe.get(m)
        if m in ("trimc", "glossc"):
            r, g, bl = b.col[n][:3]
            lum = .21 * r + .72 * g + .07 * bl
            brun = r > 1.25 * g and g > 1.15 * bl and lum < .26
            s = (("i_bois" if brun or lum < .03 else "i_peint") if m == "trimc" else ("i_vernis" if brun and lum < .12 else "i_email"))
        if s:
            b.mat[f] = mats.setdefault(s, len(mats))
            m = s
        if m.startswith("i_") and all(q == (0.0, 0.0) for q in b.uv[n:n + t]):
            b.uv[n:n + t] = planar(b.v[n:n + t])
        n += t
    noms = {k: m for m, k in mats.items()}
    utiles = sorted(set(b.mat))
    b.mats = {noms[k]: i for i, k in enumerate(utiles)}
    rang = {k: i for i, k in enumerate(utiles)}
    b.mat = [rang[k] for k in b.mat]
    return b


def protege(b):
    """Devanture : bois et enduits restent ceux de la ville, vus de la rue ; la vitre prend ses traces."""
    b.mats = {(m if m == "shopglass" or m.startswith("i_") else EXT + m): k for m, k in b.mats.items()}
    return b


def libere(b):
    b.mats = {m.removeprefix(EXT): k for m, k in b.mats.items()} if len({m.removeprefix(EXT) for m in b.mats}) == len(b.mats) else b.mats
    if any(m.startswith(EXT) for m in b.mats):                  # le même emplacement des deux côtés : on réunit
        uns, corr = {}, {}
        for m, k in b.mats.items():
            corr[k] = uns.setdefault(m.removeprefix(EXT), len(uns))
        b.mats, b.mat = uns, [corr[k] for k in b.mat]
    return b


# ------------------------------------------------------------------ commerces
BRUN, BRUN2 = "#3a2113", "#5b3a22"


def comptoir(clair=False):
    b = Buf(.004)
    bas = "#b9c8bc" if clair else "#472814"
    m = "i_peint" if clair else "i_vernis"
    b.box(ID, -.5, .5, .075, .55, .1, 1.03, m, bas)
    b.box(ID, -.5, .5, .1, .55, 0, .1, "i_peint", "#1c1511")
    if clair:
        b.box(ID, -.5, .5, -.06, .6, 1.035, 1.08, "i_marbre", "#eeeae2")
    else:
        b.box(ID, -.5, .5, -.06, .6, 1.035, 1.08, "i_vernis", "#5a2f18")
        rond_long(b, -.5, .5, -.06, 1.0575, .0225, "i_vernis", "#5a2f18")
    K.moulure(b, Frame((-.5, .075, 0)), 1., .94, ((0, 0), (.015, .02), (.02, .05), (.05, .085), (.055, .098), (0, .098)), m, bas)
    for s in (-.25, .25):                                       # panneaux à plate-bande
        K.cadre(b, Frame((s, .075, 0)), -.23, .23, .16, .93, m, bas, .05, .018)
        b.box(ID, s - .15, s + .15, .068, .08, .24, .85, m, shade(bas, 1.12))
    b.tube([(-.5, -.08, .2), (.5, -.08, .2)], .02, LAITON, n=14, smooth=True)
    b.tube([(0, .08, .2), (0, -.08, .2)], .011, LAITON, n=8, smooth=True)
    rond(b, 0, .07, .165, ((.0, 0), (.0, .001)), LAITON, (1, 1, 1), 6)
    return b


def rond_long(b, x0, x1, y, z, r, mat, col, n=8):
    """Demi-rond horizontal devant une tablette."""
    P = [(y - r * math.sin(math.pi * k / n), z - r * math.cos(math.pi * k / n)) for k in range(n + 1)]
    for (y0, z0), (y1, z1) in zip(P, P[1:]):
        b.face([(x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1)], mat, col, [(x0, y0 + z0), (x1, y0 + z0), (x1, y1 + z1), (x0, y1 + z1)], smooth=True)


def caisse_ancienne():
    m = Meuble()
    m.ph("CashRegister_01", 0, .22, 0, math.pi, .92)
    rond(m.b, .36, .2, 0, ((0, .003), (.05, .003), (.052, 0), (.055, .13), (.052, .135), (.05, .13), (.047, .008)), "i_cristal", "#dfe8ea", 18)
    for k in range(6):
        b_ = Frame((.36, .2, .012 + .013 * k), (math.cos(k * 1.9), math.sin(k * 1.9)))
        m.b.box(b_, -.036, .03, -.017, .017, 0, .002, "i_mat", ("#8fa57c", "#7c9468")[k % 2])
    return m


def caisse():
    b = Buf()
    b.box(ID, -.2, .2, .1, .46, 0, .09, "i_plastique", "#1c1a18")
    b.box(ID, -.18, .18, .095, .105, .02, .075, "i_acier")
    F = Frame((0, .26, .3))
    b.box(F, -.17, .17, -.012, .012, -.12, .12, "i_plastique", "#111214")
    b.wall(F, -.155, .155, -.105, .105, "i_ecran", "#16324a", .0135)
    b.box(ID, -.03, .03, .25, .29, .09, .2, "i_plastique", "#1c1a18")
    b.box(ID, -.34, -.24, .16, .32, 0, .05, "i_plastique", "#26282b")
    b.box(ID, -.325, -.255, .23, .305, .05, .056, "i_ecran", "#203038")
    rond(b, .31, .28, 0, ((0, .003), (.05, .003), (.052, 0), (.058, .14), (.054, .142), (.049, .008)), "i_cristal", "#dfe8ea", 18)
    for k in range(5):
        b.box(Frame((.31, .28, .012 + .012 * k), (math.cos(k * 1.7), math.sin(k * 1.7))), -.04, .03, -.017, .017, 0, .002, "i_mat", "#8fa57c")
    imprime_plat(b, Frame((-.28, .08, .001), (.99, .12)), "papier", 0, -.03, .03, -.05, .05, 0)
    return b


def arriere_bar(v):
    b, rng = Buf(.003), random.Random(300 + v)
    b.box(ID, -.6, .6, 0, .42, .08, .92, "i_vernis", "#3a2010")
    b.box(ID, -.6, .6, .03, .42, 0, .08, "i_peint", "#140f0b")
    b.box(ID, -.6, .6, -.03, .42, .92, .96, "i_marbre", "#2a2826")
    for s in (-.3, .3):
        K.cadre(b, Frame((s, 0, 0)), -.28, .28, .11, .89, "i_vernis", "#4a2a15", .055)
        b.box(ID, s - .19, s + .19, -.008, .004, .2, .8, "i_vernis", "#44260f")
        rond(b, s + (.2 if s < 0 else -.2), -.03, .5, ((.0, 0), (.014, .005), (.014, .02), (0, .025)), LAITON, (1, 1, 1), 12)
    b.box(ID, -.6, .6, .36, .42, .96, 2.55, "i_vernis", "#2e190c")
    b.box(ID, -.54, .54, .352, .36, 1.05, 2.3, "i_miroir")
    for s in (-.6, .54):
        b.box(ID, s, s + .06, .1, .42, .96, 2.45, "i_vernis", "#3a2010")
        rond(b, s + .03, .09, .97, ((.026, 0), (.03, .02), (.02, .05), (.019, 1.3), (.03, 1.34), (.026, 1.36)), "i_vernis", "#4a2a15", 16)
    for k, z in enumerate((.96, 1.42, 1.86)):
        if k:
            b.box(ID, -.54, .54, .14, .36, z - .022, z, "i_vernis", "#4a2c18")
            b.box(ID, -.54, .54, .136, .142, z - .004, z + .02, LAITON)
        for y in ((.29, .2) if k else (.28, .17, .07)):
            x = -.5 + rng.uniform(0, .04)
            while x < .5:
                if rng.random() < .87:
                    bouteille(b, x, y + rng.uniform(-.012, .012), z, rng, rng.uniform(.92, 1.08), 14)
                x += rng.uniform(.082, .1)
    b.box(ID, -.54, .54, .3, .31, 2.3, 2.32, "i_flamme", (1., .72, .4))       # réglette lumineuse sous la corniche
    K.moulure(b, Frame((-.62, .1, 0)), 1.24, 2.42, ((0, 0), (.03, .03), (.05, .09), (.12, .13), (.12, .17), (-.3, .17)), "i_vernis", "#3a2010")
    return b


def tabouret():
    m = Meuble()
    m.ph("bar_chair_round_01", 0, 0, 0, math.pi)
    return m


def suspension(chute=.9, col="#1f3a30"):
    """Suspension à abat-jour émaillé, blanche dedans, ampoule visible. Origine : au plafond."""
    b = Buf()
    b.tube([(0, 0, 0), (0, 0, -chute + .02)], .0045, "i_mat", "#15120f", n=8, smooth=True)
    rond(b, 0, 0, -.035, ((.0, 0), (.045, .004), (.055, .02), (.055, .035)), LAITON, (1, 1, 1), 20)
    z = -chute - .2
    rond(b, 0, 0, z, ((.2, 0), (.203, .004), (.196, .03), (.165, .075), (.11, .115), (.055, .15), (.045, .165), (.043, .215), (.02, .235), (0, .236)), "i_email", col, 36)
    rond(b, 0, 0, z, ((.05, .148), (.105, .112), (.16, .072), (.191, .028), (.198, .002)), "i_email", "#f2eee2", 36)
    ampoule(b, 0, 0, z + .085, .033, True)
    return b


def ventilateur():
    m = Meuble()
    m.ph("ceiling_fan", col="#c9a888")
    b = m.b
    rond(b, 0, 0, -.6, ((.0, 0), (.055, .012), (.085, .05), (.08, .1)), "i_opale", (1., .86, .66), 24)
    rond(b, 0, 0, -.505, ((.082, 0), (.086, .012), (.06, .03)), "i_bronze", (1, 1, 1), 24)
    return m


def rayon_chapeaux(v):
    b, rng = Buf(), random.Random(320 + v)
    c = "#e8dfc8"
    b.box(ID, -.6, .6, .38, .4, 0, 2.6, "i_papier1", "#b9a98a")
    for s in (-.6, .57):
        b.box(ID, s, s + .03, 0, .4, 0, 2.6, "i_peint", c)
    b.box(ID, -.57, .57, 0, .4, 0, .5, "i_peint", c)
    for s in (-.285, .285):
        K.cadre(b, Frame((s, 0, 0)), -.27, .27, .08, .46, "i_peint", "#d9ceb4", .04)
        rond(b, s * .15, -.03, .27, ((0, 0), (.013, .004), (.013, .018), (0, .022)), LAITON, (1, 1, 1), 12)
    for k in range(5):
        z = .5 + .42 * k
        b.box(ID, -.57, .57, .0, .38, z, z + .024, "i_peint", c)
        for i in range(3):
            x = -.38 + .38 * i + rng.uniform(-.02, .02)
            if rng.random() < .16:                              # carton à chapeau
                e = rng.choice(("#7d8f86", "#c9a2a0", "#e9e2d0", "#3a4a5a"))
                rond(b, x, .19, z + .024, ((.0, 0), (.15, 0), (.15, .15), (.156, .15), (.156, .195), (0, .197)), "i_papier1", e, 32)
                b.box(ID, x - .012, x + .012, .034, .346, z + .222, z + .2235, "i_soie", "#5e1a22")
                continue
            if rng.random() < .3:
                rond(b, x, .19, z + .024, ((.05, 0), (.045, .01), (.008, .016), (.008, .05), (.05, .06), (0, .062)), LAITON, (1, 1, 1), 16)
                chapeau(b, x, .19, z + .024 + .025, rng)
            else:
                chapeau(b, x, .19, z + .02, rng)
                if rng.random() < .35:
                    chapeau(b, x + .01, .185, z + .062, rng)
    K.moulure(b, Frame((-.62, 0, 0)), 1.24, 2.6, ((0, 0), (.04, .05), (.06, .1), (-.4, .1)), "i_peint", c)
    return b


def table_chapeaux(v):
    b, rng = Buf(), random.Random(340 + v)
    rond(b, 0, 0, 0, ((.3, 0), (.3, .03), (.26, .05), (.07, .1), (.05, .16), (.075, .3), (.05, .55), (.09, .68), (.2, .7)), "i_vernis", BRUN2, 36)
    rond(b, 0, 0, .7, ((.0, 0), (.54, 0), (.56, .012), (.56, .03), (.54, .042), (0, .043)), "i_vernis", BRUN2, 48)
    rond(b, 0, 0, .7435, ((.44, 0), (0, .0008)), "i_velours", ("#4a1a24", "#22382f")[v], 48)
    for i in range(6):
        a, h = TAU * i / 6, (.14, .34, .24)[i % 3]
        x, y = .37 * math.cos(a), .37 * math.sin(a)
        rond(b, x, y, .744, ((.06, 0), (.058, .008), (.012, .016), (.007, .03), (.007, h - .03), (.045, h - .012), (0, h)), LAITON, (1, 1, 1), 18)
        chapeau(b, x, y, .744 + h - .085, rng, a)
    rond(b, 0, 0, .744, ((.07, 0), (.066, .01), (.012, .02), (.01, .6), (.05, .63), (0, .64)), LAITON, (1, 1, 1), 18)
    chapeau(b, 0, 0, 1.29, rng)
    return b


def miroir_psyche():
    b = Buf(.004)
    for s in (-.36, .3):
        b.box(ID, s, s + .06, 0, .05, .0, 1.95, "i_vernis", BRUN)
        rond(b, s + .03, .025, 1.95, ((.03, 0), (.034, .015), (.02, .03), (.026, .05), (0, .075)), "i_vernis", BRUN, 16)
    b.box(ID, -.36, .36, 0, .05, 1.89, 1.95, "i_vernis", BRUN)
    b.box(ID, -.36, .36, 0, .05, .1, .18, "i_vernis", BRUN)
    b.box(ID, -.3, .3, .02, .035, .18, 1.89, "i_miroir")
    for s in (-.33, .33):
        b.tube([(s, -.2, .015), (s, -.1, .07), (s, .02, .12), (s, .2, .06), (s, .3, .015)], .02, "i_vernis", BRUN, n=10, smooth=True)
    return b


MESURES = ((.9, .65), (.6, .85), (1.3, .9), (.5, .5), (.7, 1.), (1.1, .75), (.45, .6), (.8, .8))


def tableau(v):
    """Toile dans un cadre doré ou de bois mouluré ; quelques cadres anciens et affiches. Origine : au milieu, contre le mur."""
    m, rng = Meuble(), random.Random(360 + v)
    w, h = MESURES[v]
    if v in (0, 5):
        m.ph("fancy_picture_frame_01", 0, 0, 0, ech=(w / .6, 1.6, h / .46))
        return m
    if v == 1:
        m.ph("fancy_picture_frame_02", 0, 0, 0, ech=(w / .66, 1.05, h / .77))
        return m
    b = m.b
    if v in (4, 6):                                             # affiche sous passe-partout
        K.cadre(b, ID, -w / 2, w / 2, -h / 2, h / 2, "i_vernis", "#1c1512", .025, .03)
        b.wall(ID, -w / 2 + .02, w / 2 - .02, -h / 2 + .02, h / 2 - .02, "i_mat", "#e9e2d2", -.004)
        t = .07
        imprime(b, ID, "affiche", (v // 2) + 1, -w / 2 + t, w / 2 - t, -h / 2 + t, h / 2 - t, -.006)
        return b
    c, mat = ((1, 1, 1), LAITON) if v != 3 else ("#4a2814", "i_vernis")
    for t, a, e in ((.075, 0., .022), (.05, .012, .04), (.018, .046, .03), (.012, 0., .034)):
        K.cadre(b, ID, -w / 2 + a, w / 2 - a, -h / 2 + a, h / 2 - a, mat, c, t - a, e)
    iw, ih = w - .13, h - .13
    b.face([(-iw / 2, -.012, -ih / 2), (iw / 2, -.012, -ih / 2), (iw / 2, -.012, ih / 2), (-iw / 2, -.012, ih / 2)], "toile", (rng.random(), iw / ih, 0.), [(0, 0), (1, 0), (1, 1), (0, 1)])
    return b


def socle(v):
    m, b = Meuble(), None
    b = m.b
    b.box(ID, -.2, .2, -.2, .2, .03, 1.0, "i_peint", "#efece4")
    b.box(ID, -.18, .18, -.18, .18, 0, .03, "i_peint", "#8a867c")
    if v == 0:
        m.ph("marble_bust_01", 0, 0, 1., ech=1.15)
    elif v == 1:
        m.ph("brass_vase_01", 0, 0, 1., ech=.95)
    else:
        m.ph("antique_ceramic_vase_01", 0, 0, 1., ech=1.25)
    return m


def banc():
    b = Buf()
    coussin(b, ID, -.75, .75, -.22, .22, .38, .48, "i_cuir", "#2b211b", .03, .25, 7)
    b.box(ID, -.72, .72, -.19, .19, .33, .385, "i_vernis", BRUN2)
    for s in (-.7, .64):
        for d in (-.18, .12):
            b.box(ID, s, s + .06, d, d + .06, 0, .34, "i_vernis", BRUN2)
    return b


def pochette(b, F, x, z, k, h=.31):
    b.box(F, x - h / 2, x + h / 2, -.004, 0, z, z + h, "i_mat", "#d8cfba")
    imprime(b, F, "pochette", k, x - h / 2, x + h / 2, z, z + h, -.0045)


def mur_pochettes(v):
    b, rng = Buf(), random.Random(400 + v)
    ks = rng.sample(range(32), 15)
    for k in range(4):
        z = 1.05 + .37 * k
        b.box(ID, -.6, .6, -.05, 0, z - .02, z, "i_vernis", BRUN2)
        b.box(ID, -.6, .6, -.05, -.044, z, z + .018, "i_vernis", BRUN2)
        for i in range(3):
            pochette(b, Frame((0, -.03 + rng.uniform(-.004, .004), 0)), -.38 + .38 * i + rng.uniform(-.012, .012), z + .003, ks[(3 * k + i) % 15])
    return b


def bac_vinyles(v):
    b, rng, c = Buf(), random.Random(420 + v), "#6a4526"
    b.box(ID, -.65, .65, -.42, .42, .14, .56, "i_bois", c)
    b.box(ID, -.6, .6, -.37, .37, 0, .14, "i_peint", "#1c140e")
    for s in (-.6, .1):
        for d in (-1, 1):
            K.cadre(b, Frame((0, .42 * d, 0), (-d, 0)), s, s + .5, .18, .52, "i_bois", c, .04)
    for s in (-.65, -.336, -.0125, .311, .625):
        b.box(ID, s, s + .025, -.45, .45, .56, .8, "i_bois", c)
    for d in (-.45, -.012, .425):
        b.box(ID, -.65, .65, d, d + .025, .56, .82 if abs(d) < .1 else .74, "i_bois", c)
    for i in range(4):
        for t in (0, 1):
            xc, n = -.4875 + .325 * i, rng.randint(14, 24)
            s_ = 1 if t == 0 else -1                             # chaque moitié se lit depuis son côté
            for q in range(n):
                y = s_ * (-.415 + .36 * q / n)
                k = .06 + .05 * q / n
                j = rng.uniform(-.004, .004)
                F = Frame((xc + j, y, .6 + rng.uniform(-.004, .012)), (s_, 0))
                P = [F.p(-.148, 0, 0), F.p(.148, 0, 0), F.p(.148, k, .3), F.p(-.148, k, .3)]
                u0, v0, u1, v1 = case("pochette", rng.randrange(32))
                b.face(P, "i_imprime", (1, 1, 1), [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
                b.face([F.p(-.148, .004, 0), F.p(-.148, k + .004, .3), F.p(.148, k + .004, .3), F.p(.148, .004, 0)], "i_mat", "#cfc6b0")
                b.face([P[3], P[2], F.p(.148, k + .004, .3), F.p(-.148, k + .004, .3)], "i_mat", rng.choice(("#e9e2d0", "#c8402f", "#22242a", "#e0b13a", "#d8d0bc")))
            b.box(Frame((xc, s_ * -.22, .9), (s_, 0)), -.07, .07, 0, .003, 0, .05, "i_mat", "#f1ecdc")
    return b


def platine():
    m = Meuble()
    b = m.b
    b.box(ID, -.5, .5, 0, .5, .1, .85, "i_vernis", BRUN2)
    b.box(ID, -.47, .47, .03, .47, 0, .1, "i_peint", "#1c140e")
    for s in (-.25, .25):
        K.cadre(b, Frame((s, 0, 0)), -.23, .23, .14, .81, "i_vernis", BRUN, .035)
    b.box(ID, -.45, .0, .06, .42, .87, .94, "i_vernis", "#6a3a1c")
    for x in (-.41, -.04):
        for y in (.1, .38):
            rond(b, x, y, .85, ((.018, 0), (.018, .02)), "i_mat", "#15130f", 12)
    rond(b, -.25, .24, .94, ((.152, 0), (.152, .012), (0, .0125)), "i_acier", (1, 1, 1), 40)
    rond(b, -.25, .24, .953, ((.15, 0), (.15, .002), (.055, .0022)), "i_email", "#0a0a0b", 48)
    rond(b, -.25, .24, .9553, ((.052, 0), (0, .0002)), "i_mat", "#c8402f", 28)
    rond(b, -.25, .24, .955, ((.004, 0), (.003, .012), (0, .013)), "i_acier", (1, 1, 1), 10)
    rond(b, -.045, .37, .94, ((.022, 0), (.022, .03), (.012, .035), (0, .036)), "i_acier", (1, 1, 1), 16)
    b.tube([(-.045, .37, .967), (-.05, .24, .968), (-.12, .155, .962)], .0045, "i_acier", n=8, smooth=True)
    b.box(Frame((-.127, .147, .957), (.75, .66)), -.012, .012, -.02, .012, 0, .01, "i_plastique", "#15130f")
    m.ph("boombox", .25, .28, .85, 0, .62)
    return m


def piano():
    b, c = Buf(.004), "#3a1a0c"
    m = "i_vernis"
    b.box(ID, -.74, .74, .28, .62, .03, 1.24, m, c)
    b.box(ID, -.77, .77, .24, .65, 1.24, 1.28, m, c)
    b.box(ID, -.74, .74, .0, .3, .6, .7, m, c)
    for k in range(47):
        x = -.66 + 1.32 * k / 47
        b.box(ID, x + .0008, x + .0272, .012, .17, .7, .722, "i_ivoire", "#ebe3cf")
        if k and k % 7 not in (0, 3):
            b.box(ID, x - .007, x + .007, .07, .17, .722, .735, "i_plastique", "#0c0c0d")
    b.box(ID, -.66, .66, .165, .175, .7, .74, "i_velours", "#5e1a1a")
    for s in (-.74, .68):
        b.box(ID, s, s + .06, .0, .28, .7, .8, m, c)
        rond(b, s + .03, .07, 0, ((.03, 0), (.035, .05), (.022, .1), (.034, .3), (.024, .5), (.036, .6)), m, c, 18)
    for s in (-.36, .36):
        K.cadre(b, Frame((s, .28, 0)), -.34, .34, .8, 1.2, m, shade(c, 1.4), .035, .014)
    b.box(ID, -.34, .34, .19, .21, .82, .84, m, c)
    for s, k in ((-.15, 2), (.16, 2)):
        F = Frame((s, .215, .84))
        imprime(b, F, "papier", k, -.14, .14, 0, .26, 0)
        b.wall(F, -.14, .14, 0, .26, "i_mat", "#e9e0c8", .002)
    for x in (-.1, 0., .1):
        b.box(ID, x - .02, x + .02, .2, .3, .05, .065, LAITON)
    b.tube([(-.68, .25, .1), (.68, .25, .1)], .012, m, c, n=8, smooth=True)
    coussin(b, ID, -.36, .36, -.56, -.22, .44, .52, "i_velours", "#5e1a1a", .025, .4, 6)
    b.box(ID, -.34, .34, -.54, -.24, .39, .445, m, c)
    for s in (-.31, .31):
        for d in (-.51, -.27):
            rond(b, s, d, 0, ((.015, 0), (.022, .06), (.016, .12), (.026, .3), (.02, .39)), m, c, 14)
    return b


def assiette(b, x, y, z, r=.1, col="#f1ede2"):
    rond(b, x, y, z, ((.0, .003), (r * .55, .003), (r * .58, 0), (r * .66, .004), (r, .017), (r, .02), (r * .64, .008), (0, .006)), "i_email", col, 28)


def plat_pied(b, x, y, z, r, h):
    rond(b, x, y, z, ((r * .45, 0), (r * .42, .006), (.014, .016), (.012, h - .02), (r * .5, h - .008), (r, h - .004), (r, h + .004), (0, h + .003)), "i_email", "#f3efe6", 32)


def vitrine_gateaux(v):
    m, rng = Meuble(), random.Random(440 + v)
    b = m.b
    b.box(ID, -.6, .6, .02, .72, .08, .42, "i_peint", "#e9e2d2")
    b.box(ID, -.6, .6, .06, .7, 0, .08, "i_peint", "#23201d")
    K.cadre(b, Frame((0, .02, 0)), -.56, .56, .11, .39, "i_peint", "#9fb3a5", .04)
    b.box(ID, -.6, .6, .02, .74, .42, .455, "i_marbre", "#eeeae2")
    b.box(ID, -.6, .6, .7, .74, .455, 1.34, "i_peint", "#efe9dc")
    b.box(ID, -.6, .6, .12, .74, 1.34, 1.37, "i_marbre", "#eeeae2")
    b.box(ID, -.58, .58, .16, .19, 1.325, 1.338, "i_flamme", (1., .8, .55))
    for z, y in ((.76, .16), (1.05, .24)):                      # tablettes de verre
        b.box(ID, -.59, .59, y, .69, z, z + .008, "i_cristal", "#cfdedd")
        for s in (-.585, .575):
            b.box(ID, s, s + .01, y, .69, z - .012, z, "i_acier")
    for i in range(7):                                          # croissants en deux rangs
        for j in range(2):
            m.ph("croissant", -.45 + .15 * i + rng.uniform(-.012, .012), .3 + .17 * j, 1.058, rng.uniform(.9, 1.9), .95)
    if v == 0:
        for x, n in ((-.36, "carrot_cake"), (.02, "strawberry_chocolate_cake"), (.38, "carrot_cake")):
            plat_pied(b, x, .4, .455, .15, .07)
            m.ph(n, x, .4, .528, rng.uniform(0, 6), 1.1)
        L = range(9)
    else:
        for x in (-.4, .4):
            plat_pied(b, x, .4, .455, .15, .07)
            m.ph("strawberry_chocolate_cake", x, .4, .528, rng.uniform(0, 6), 1.1)
        L = range(9)
        for i in range(4):                                      # pralines sur un plateau
            for j in range(5):
                rond(b, -.11 + .075 * i, .24 + .08 * j, .47, ((.0, 0), (.028, .002), (.031, .01), (.02, .017), (0, .019)), "i_mat", ("#7a4a22", "#8a5a30")[(i + j) % 2], 12)
        b.box(ID, -.17, .17, .19, .61, .455, .47, "i_acier")
    for i in L:                                                 # beignets poudrés, tartelettes, éclairs
        x = -.5 + .125 * i
        for j in range(3):
            y = .25 + .14 * j
            if (i // 3 + v) % 3 == 0:
                coussin(b, Frame((x, y, .77), (math.cos(i + j), math.sin(i + j))), -.036, .036, -.036, .036, 0, .036, "i_mat", ("#d9a860", "#f2e8d6")[j % 2], .016, .8, 3)
            elif (i // 3 + v) % 3 == 1:
                rond(b, x, y, .77, ((.034, 0), (.045, .022), (.042, .022), (.036, .018)), "i_mat", "#b8803e", 18)
                rond(b, x, y, .787, ((.038, 0), (0, .004)), "i_email", ("#8c1f24", "#e8c65a", "#6b3f24")[j], 18)
                commerce.ball(b, x, y, .797, .011, "i_email", "#fbf6ea", 10, 6)
            else:
                coussin(b, Frame((x, y, .77), (.2, .98)), -.055, .055, -.019, .019, 0, .032, "i_mat", "#c08a48", .015, .3, 3)
                b.box(Frame((x, y, .8), (.2, .98)), -.047, .047, -.014, .014, 0, .005, "i_email", ("#3a1d10", "#f0d2d8", "#e9d9b0")[j])
    for i, k in enumerate((0, 1, 2)):
        b.box(Frame((-.4 + .4 * i, .2, .772)), -.035, .035, 0, .002, 0, .045, "i_mat", "#f4efe0")
    b.face([(-.6, .02, .455), (.6, .02, .455), (.6, .12, 1.34), (-.6, .12, 1.34)], "shopglass")
    for z, y in ((.46, .02), (1.335, .12)):
        b.tube([(-.6, y, z), (.6, y, z)], .007, "i_acier", n=8, smooth=True)
    for s in (-.6, .595):
        b.tube([(s, .02, .455), (s, .12, 1.34)], .005, "i_acier", n=6, smooth=True)
    return m


def seau(b, x, y, z, rng, r=.11, h=.25):
    c, mat = rng.choice(((None, "i_zinc"), (None, "i_zinc"), ("#c08050", "i_terre"), ("#e8e0cc", "i_email"), ("#4f7a8a", "i_email")))
    rond(b, x, y, z, ((r * .7, 0), (r * .72, .006), (r * .97, h - .01), (r * 1.03, h - .008), (r * 1.03, h), (r * .95, h), (r * .72, .03), (0, .03)), mat, c or (1, 1, 1), 24)
    if mat == "i_zinc":
        for q in (.3, .7):
            rr = r * (.72 + .26 * q)
            rond(b, x, y, z + h * q - .004, ((rr, 0), (rr + .004, .004), (rr + .001, .008)), mat, (1, 1, 1), 24)
    rond(b, x, y, z + h * .78, ((r * .9, 0), (0, .0005)), "i_verre", "#2a3a34", 20)


def etabli_fleurs():
    m, rng = Meuble(), random.Random(460)
    b = m.b
    for k in range(5):
        b.box(ID, -.9, .9, .14 * k + .001, .14 * (k + 1) - .001, .875, .92, "i_bois", shade("#8a6a48", rng.uniform(.8, 1.1)))
    b.box(ID, -.86, .86, .06, .64, .8, .875, "i_peint", "#dfd6bf")
    for s in (-.86, .78):
        for d in (.04, .58):
            b.box(ID, s, s + .08, d, d + .08, 0, .86, "i_peint", "#dfd6bf")
    b.box(ID, -.86, .86, .06, .64, .25, .28, "i_bois", "#8a6a48")
    b.tube([(-.75, .55, .98), (-.05, .55, .98)], .05, "i_mat", "#b58d5e", n=18, smooth=True)
    b.box(Frame((-.35, .3, .921), (.99, .1)), -.27, .27, -.19, .19, 0, .002, "i_mat", "#c9a678")
    bouquet(b, rng, -.32, .3, .96, .1, .22, 16)
    for i, c in enumerate(("#b3173a", "#c9a24a", "#efe6cf")):
        rond(b, .1 + .11 * i, .55, .92, ((.045, 0), (.045, .03), (.02, .03), (.02, .0)), "i_soie", c, 24)
    for q, (x, y) in enumerate(((.02, .16), (-.02, .13), (.06, .1), (.1, .18), (-.05, .08))):          # chutes de tiges
        b.tube([(x, y, .925), (x + .07 * math.cos(q * 2.1), y + .07 * math.sin(q * 2.1), .925)], .003, "leaf", n=4)
    for s in (-1, 1):                                           # sécateur
        b.tube([(.13, .3, .926), (.2 + .03 * s, .24, .926), (.27, .2 + .02 * s, .926)], .006, "i_plastique", "#8c1f24", n=8, smooth=True)
    for x in (.45, .72):
        seau(b, x, .34, .92, rng, .1, .24)
        bouquet(b, rng, x, .34, 1.1, .13, .3, 18)
    for i in range(4):
        seau(b, -.6 + .36 * i, .35, .28, rng, .13, .27)
    m.ph("wicker_basket_01", .55, .2, 0, .3, 1.2)
    return m


def gradins_fleurs(v):
    m, rng = Meuble(), random.Random(470 + v)
    b = m.b
    for k in range(3):
        y, z = .12 + .3 * k, .12 + .32 * k
        b.box(ID, -.7, .7, y + .02, y + .3, 0, z - .025, "i_peint", "#6d7f6c")
        b.box(ID, -.71, .71, y, y + .3, z - .025, z, "i_bois", "#8a6a48")
        for i in range(4):
            x = -.52 + .347 * i + rng.uniform(-.02, .02)
            if rng.random() < .12 and k < 2:
                m.ph("potted_plant_04", x, y + .15, z, rng.uniform(0, 6), 1.1)
                continue
            seau(b, x, y + .15, z, rng)
            bouquet(b, rng, x, y + .15, z + .16, .14, rng.uniform(.26, .4), 15)
    return m


def masque(b, x, z, rng, d=.0):
    """Loup de carnaval : plumes courbes en deux rangs, visage bombé percé d'yeux en amande, galon doré, pierre au front."""
    c = rng.choice(("#6d2a8c", "#c99a2e", "#1f7a4c", "#a8325a", "#1d4f86", "#e6dcc4", "#2a2622"))
    c2 = rng.choice(("#c99a2e", "#1f7a4c", "#6d2a8c", "#e6dcc4", "#b3173a"))
    n = rng.randint(11, 15)
    for rang, (cl, lg) in enumerate(((c2, 1.), (c, .62))):
        for k in range(n):
            a = math.pi * (.06 + .88 * (k + .5 * rang) / (n - 1 + .5 * rang)) + rng.uniform(-.04, .04)
            l, w = lg * rng.uniform(.2, .27) * (.75 + .35 * math.sin(a)), .017
            ux, uz, q = math.cos(a), math.sin(a), 7
            ox, oz = x + .075 * ux, z + .02 + .04 * uz
            col, L = shade(cl, rng.uniform(.65, 1.15)), []
            for i in range(q + 1):                              # nervure qui se recourbe vers le bas et vers l'avant
                t = i / q
                larg = w * math.sin(math.pi * min(1., .12 + .86 * t)) ** .7
                px, pz = ox + ux * l * t + .02 * ux * t * t, oz + uz * l * t - .05 * t ** 3 * abs(ux)
                y = d - .012 - .008 * rang - .05 * math.sin(math.pi * .7 * t)
                L.append(((px - uz * larg, y + .006, pz + ux * larg), (px, y - .003, pz), (px + uz * larg, y + .006, pz - ux * larg)))
            for A, E in zip(L, L[1:]):
                for P in ([A[0], A[1], E[1], E[0]], [A[1], A[2], E[2], E[1]]):
                    b.face(P, "i_plume", col, smooth=True)
                    b.face(P[::-1], "i_plume", shade(col, .6), smooth=True)
    G, H = 28, 12

    def pt(i, j):
        u, v = -1 + 2 * i / G, -1 + 2 * j / H
        haut = .05 * (1 - .28 * u * u) + .014 * abs(u) ** 1.5
        bas = .05 * (1 - .15 * abs(u)) - .03 * math.exp(-(u / .22) ** 2)          # échancrure du nez
        return x + .108 * u, d - .06 * math.sqrt(max(0., 1 - .8 * u * u)) * (1 - .3 * v * v) - .012 - .012 * math.exp(-(u / .16) ** 2) * (v < .3), z + (haut if v > 0 else bas) * v + .02 * abs(u) ** 2
    for i in range(G):
        for j in range(H):
            u, v = -1 + (2 * i + 1) / G, -1 + (2 * j + 1) / H
            oeil = ((abs(u) - .46) / .24) ** 2 + ((v - .02 - .3 * (abs(u) - .46)) / .36) ** 2 < 1
            b.face([pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)], "i_mat" if oeil else "i_email", "#070605" if oeil else shade(c, 1. if (i // 2 + j) % 5 else 1.35), smooth=not oeil)
    P = lambda i, j: (lambda p: (p[0], p[1] - .003, p[2]))(pt(i, j))
    b.tube([P(i, H) for i in range(G + 1)], .0032, LAITON, n=6, smooth=True)
    b.tube([P(i, 0) for i in range(G + 1)], .0032, LAITON, n=6, smooth=True)
    for s in (-1, 1):                                           # tour des yeux
        T = []
        for k in range(17):
            a = TAU * k / 16
            u = .46 + .25 * math.cos(a)
            v = .02 + .3 * (u - .46) + .38 * math.sin(a)
            T.append(P((s * u + 1) * G / 2, (v + 1) * H / 2))
        b.tube(T, .0026, LAITON, n=5, smooth=True)
    p = pt(G / 2, H)
    commerce.ball(b, p[0], p[1] - .006, p[2] + .004, .012, "i_verre", c2, 12, 8)


def mur_masques(v):
    """Panneau de velours d'un mètre vingt couvert de masques, cadre doré."""
    b, rng = Buf(), random.Random(640 + v)
    b.wall(ID, -.58, .58, .95, 2.75, "i_velours", ("#2a1230", "#14251c", "#30100f")[v % 3], -.02)
    K.cadre(b, ID, -.6, .6, .93, 2.77, LAITON, (1, 1, 1), .035, .035)
    K.cadre(b, ID, -.575, .575, .955, 2.745, LAITON, (1, 1, 1), .014, .045)
    for i in range(3):
        for j in range(4):
            masque(b, -.37 + .37 * i + rng.uniform(-.02, .02), 1.12 + .42 * j + (.05 if i == 1 else 0), rng, -.02)
    return b


def table_voyance():
    m = Meuble(K.table_voyance_nue())
    b = m.b
    for k in range(5):
        a = -.55 + .27 * k
        F = Frame((.3 * math.sin(a), -.3 * math.cos(a), .7632), (math.cos(a), math.sin(a)))
        b.box(F, -.036, .036, -.055, .055, 0, .0012, "i_mat", "#e9dcb8")
        imprime_plat(b, F, "tarot", 11 if k == 4 else 2 * k + 1, -.036, .036, -.055, .055, .0016)
    F = Frame((-.16, .12, .7632), (.94, .34))
    b.box(F, -.036, .036, -.055, .055, 0, .022, "i_mat", "#e9dcb8")
    imprime_plat(b, F, "tarot", 11, -.036, .036, -.055, .055, .0225)
    m.ph("brass_candleholders", .22, .22, .762, .4, .55, garde=("holder_02",), centre=True)
    for x, y, h in ((-.27, .24, .13), (.3, .06, .08)):
        bougie(b, x, y, .768, h)
        assiette(b, x, y, .762, .045, "#8a7a4a")
    return m


def fiole(b, x, y, z, rng):
    r, h = rng.uniform(.026, .042), rng.uniform(.08, .15)
    c = rng.choice(("#1f5a44", "#6a3a10", "#1f4470", "#6a1f44", "#9a7418", "#c9c0a0"))
    rond(b, x, y, z, ((r * .92, 0), (r, .005), (r, h * .62), (r * .8, h * .74), (r * .4, h * .84), (r * .38, h), (r * .5, h), (r * .5, h + .008), (0, h + .008)), "i_verre", c, 18)
    rond(b, x, y, z + h + .006, ((r * .34, 0), (r * .4, .018), (0, .02)), "i_mat", "#a8804e", 12)
    u0, v0, u1, v1 = case("etiquette", rng.randrange(16))
    N = 4
    for q in range(N):
        a, e = -math.pi / 2 + .8 * (q / N * 2 - 1), -math.pi / 2 + .8 * ((q + 1) / N * 2 - 1)
        ua, ue, R = u0 + (u1 - u0) * q / N, u0 + (u1 - u0) * (q + 1) / N, r + .0005
        b.face([(x + R * math.cos(a), y + R * math.sin(a), z + h * .12), (x + R * math.cos(e), y + R * math.sin(e), z + h * .12), (x + R * math.cos(e), y + R * math.sin(e), z + h * .55),
                (x + R * math.cos(a), y + R * math.sin(a), z + h * .55)], "i_imprime", (1, 1, 1), [(ua, v0), (ue, v0), (ue, v1), (ua, v1)], smooth=True)
    return r


def rayon_curiosites(v):
    m, rng, bois = Meuble(), random.Random(660 + v), "#2f1c22"
    b = m.b
    b.box(ID, -.6, .6, .36, .38, 0, 2.5, "i_bois", shade(bois, .8))
    for s in (-.6, .565):
        b.box(ID, s, s + .035, 0, .38, 0, 2.5, "i_bois", bois)
    b.box(ID, -.565, .565, .02, .38, 0, .5, "i_bois", bois)
    for s in (-.28, .28):
        K.cadre(b, Frame((s, .02, 0)), -.27, .27, .05, .47, "i_bois", shade(bois, 1.4), .045)
        rond(b, s * .2, -.01, .28, ((0, 0), (.012, .004), (.012, .016), (0, .02)), LAITON, (1, 1, 1), 12)
    for k in range(5):
        z = .525 + .4 * k
        b.box(ID, -.565, .565, 0, .37, z - .025, z, "i_bois", bois)
        x = -.5
        while x < .48:
            t, y = rng.random(), rng.uniform(.12, .2)
            if t < .24:
                bougie(b, x, y, z, rng.uniform(.06, .19), rng.choice(("#e9dcc0", "#6a1a26", "#33184a", "#1c332b", "#15120f")), rng.uniform(.018, .03), rng.random() < .35)
                x += .085
            elif t < .52:
                x += 2 * fiole(b, x, y, z, rng) + .02
            elif t < .6:
                m.ph("brass_goblets", x + .05, y, z, rng.uniform(0, 6), .7, garde=(f"goblet_0{rng.randint(1, 3)}",), centre=True)
                x += .15
            elif t < .68:
                n = rng.choice(("brass_vase_02", "brass_vase_03", "ceramic_vase_03"))
                m.ph(n, x + .05, y + .02, z, rng.uniform(0, 6), {"brass_vase_02": .55, "brass_vase_03": 1.2, "ceramic_vase_03": .65}[n])
                x += .16
            elif t < .74 and x < .3:
                m.ph("treasure_chest", x + .11, y + .02, z, rng.uniform(-.2, .2), .24)
                x += .26
            elif t < .8:                                        # boule de cristal sur pied
                rond(b, x + .03, y, z, ((.05, 0), (.045, .015), (.02, .03), (.034, .044)), LAITON, (1, 1, 1), 20)
                rond(b, x + .03, y, z + .038, tuple((.056 * math.sin(math.pi * q / 12), .056 - .056 * math.cos(math.pi * q / 12)) for q in range(13)), "i_cristal", rng.choice(("#9fb8d8", "#c8a8d8", "#e6e2ee")), 24)
                x += .16
            elif t < .87:                                       # cartes en éventail contre le fond
                for q in range(3):
                    imprime(b, Frame((x + .05 + .05 * q, .3 - .012 * q, z)), "tarot", rng.randrange(11), -.036, .036, 0, .108)
                x += .2
            else:
                rangee(b, rng, x, min(x + .22, .55), .1, z, .24, .16, True)
                x += .24
    K.moulure(b, Frame((-.62, .0, 0)), 1.24, 2.5, ((0, 0), (.03, .03), (.05, .09), (-.36, .09)), "i_bois", bois)
    return m


def mur_livres(v):
    m, rng = Meuble(), random.Random(600 + v)
    b, c = m.b, "#5e3216"
    b.box(ID, -.6, .6, .36, .38, 0, 2.6, "i_vernis", shade(c, .7))
    b.box(ID, -.6, .6, .0, .38, 0, .62, "i_vernis", c)
    for s in (-.3, .3):
        K.cadre(b, Frame((s, 0, 0)), -.27, .27, .1, .56, "i_vernis", shade(c, 1.2), .05)
        b.box(ID, s - .19, s + .19, -.008, .004, .18, .48, "i_vernis", shade(c, 1.1))
        rond(b, s + (.2 if s < 0 else -.2), -.03, .34, ((0, 0), (.014, .006), (.014, .02), (0, .026)), LAITON, (1, 1, 1), 12)
    b.box(ID, -.62, .62, -.04, .38, .62, .66, "i_vernis", shade(c, 1.1))
    for s in (-.6, .56):
        b.box(ID, s, s + .04, .06, .38, .66, 2.55, "i_vernis", c)
    for k in range(6):
        z = .66 + .315 * k
        if k:
            b.box(ID, -.56, .56, .08, .37, z - .022, z, "i_vernis", c)
        if k == 2 + v % 3 and v % 2 == 0:                       # une encyclopédie entière
            m.ph("book_encyclopedia_set_01", -.53, .205, z, ech=(1., 1., 1.08))
            rangee(b, rng, .03, .55, .1, z, .285, ancien=True)
        else:
            rangee(b, rng, -.55, .55, .1, z, .285, ancien=(v + k) % 3 == 0 or None)
        if k:                                                   # étiquette du rayon
            b.box(ID, -.05, .05, .074, .08, z - .02, z - .002, LAITON)
            b.box(ID, -.043, .043, .072, .0745, z - .018, z - .004, "i_mat", "#efe6cf")
    b.box(ID, -.6, .6, .04, .38, 2.55, 2.62, "i_vernis", c)
    K.moulure(b, Frame((-.62, .04, 0)), 1.24, 2.6, ((0, 0), (.03, .02), (.05, .08), (-.34, .08)), "i_vernis", c)
    return m


def table_livres(v):
    b, rng, c = Buf(.003), random.Random(620 + v), "#5e3216"
    b.box(ID, -.8, .8, -.45, .45, .75, .79, "i_vernis", c)
    b.box(ID, -.74, .74, -.39, .39, .65, .75, "i_vernis", shade(c, .85))
    b.box(ID, -.72, .72, -.37, .37, .16, .19, "i_vernis", c)
    for x in (-.71, .71):
        for y in (-.36, .36):
            rond(b, x, y, 0, ((.022, 0), (.03, .02), (.022, .06), (.03, .1), (.034, .16), (.034, .2), (.02, .24), (.032, .42), (.022, .56), (.036, .6), (.036, .65)), "i_vernis", shade(c, .85), 16)
    for i in range(7):
        for j in range(3):
            if rng.random() < .07:
                continue
            k, n = rng.randrange(64), rng.randint(1, 7)
            x, y, z = -.68 + .225 * i + rng.uniform(-.012, .012), -.29 + .29 * j + rng.uniform(-.012, .012), .79
            w, p, e = rng.uniform(.135, .16), rng.uniform(.2, .225), rng.uniform(.016, .034)
            for q in range(n):
                a = rng.uniform(-.06, .06) if q < n - 1 else rng.uniform(-.14, .14)
                livre_couche(b, Frame((x, y, 0), (math.cos(a), math.sin(a))), w, p, z, e, k)
                z += e + .0006
    for x, k in ((-.56, 5), (.12, 19), (.57, 27)):              # présentés debout, sur chevalet
        F = Frame((x, .03, .79 + .0))
        zt = .79
        b.tube([(x - .05, .06, zt), (x - .05, .1, zt + .16)], .004, LAITON, n=6)
        b.tube([(x + .05, .06, zt), (x + .05, .1, zt + .16)], .004, LAITON, n=6)
    rangee(b, rng, -.68, .68, -.3, .19, .27, ancien=None)
    G = Frame((0, 0, 0), (-1, 0))
    rangee(b, rng, -.68, .68, -.3, .19, .27, ancien=None, F=G)
    imprime_plat(b, Frame((.66, -.36, .7915), (.96, .28)), "papier", 0, -.05, .05, -.075, .075, 0)
    return b


def commode(v):
    m = Meuble()
    b, rng = m.b, random.Random(760 + v)
    if v == 0:
        m.ph("GothicCommode_01", 0, .24, 0, ech=(.96, .9, .8))
        z = 1.21 * .8
    elif v == 1:
        m.ph("painted_wooden_cabinet", 0, .28, 0, ech=(.97, .92, .82))
        z = 1.18 * .82
    else:
        m.b = b = K.commode_nue(0)
        z = .87
    if v == 0:
        m.ph("mantel_clock_01", 0, .22, z, ech=1.5)
        m.ph("brass_vase_02", -.42, .24, z, ech=.8)
        m.ph("brass_vase_03", .43, .22, z, ech=1.2)
    elif v == 1:
        m.ph("ceramic_vase_02", -.36, .24, z)
        bouquet(b, rng, -.36, .24, z + .24, .1, .26, 14)
        m.ph("brass_candleholders", .38, .25, z, .6, .55, garde=("holder_02",), centre=True)
        livre_couche(b, Frame((.05, .2, 0), (.96, .28)), .16, .22, z, .03, 9, True)
        livre_couche(b, Frame((.05, .2, 0), (.99, -.1)), .15, .2, z + .031, .026, 22)
    else:
        m.ph("antique_ceramic_vase_01", 0, .2, z, ech=.95)
        m.ph("brass_goblets", .38, .18, z, .3, .75, garde=("goblet_01",), centre=True)
        m.ph("ceramic_vase_01", -.4, .2, z, ech=.8)
    return m


def horloge():
    m = Meuble()
    m.ph("vintage_grandfather_clock_01", 0, .19, 0, ech=(.92, .8, 1.))
    return m


def lustre(v):
    """0 : lustre à abat-jour ; 1 : grand lustre de laiton ; 2 : lanterne. Origine : au plafond."""
    m = Meuble()
    b = m.b
    nom, chute, ech = (("Chandelier_01", .34, 1.05), ("Chandelier_03", .1, 1.0), ("lantern_chandelier_01", .3, 1.0))[v]
    m.ph(nom, 0, 0, -chute, ech=ech)
    rond(b, 0, 0, -.03, ((.0, 0), (.05, .005), (.06, .02), (.06, .03)), LAITON, (1, 1, 1), 24)
    for q in range(int(chute / .028)):                          # chaîne
        z = -.02 - .028 * q
        P = [(.008 * math.cos(TAU * i / 8), .017 * math.sin(TAU * i / 8)) for i in range(9)]
        b.tube([((x if q % 2 else 0), (0 if q % 2 else x), z - .014 + y) for x, y in P], .0022, LAITON, n=5, smooth=True)
    if v == 1:                                                  # bobèches du modèle : une ampoule flamme sur chacune
        for n, r, z in ((8, .335, -.62), (4, .19, -.4)):
            pass
    return m


def miroir_dore():
    m = Meuble()
    m.ph("ornate_mirror_01", 0, 0, .06, ech=(1.95, 1.5, 1.75))
    return m


def vaisselier(v):
    m, rng, c = Meuble(), random.Random(700 + v), ("#5b3018", "#ddd3bc")[v % 2]
    b, mat = m.b, ("i_vernis", "i_peint")[v % 2]
    b.box(ID, -.6, .6, 0, .45, .08, .85, mat, c)
    b.box(ID, -.57, .57, .03, .43, 0, .08, "i_peint", "#1c1511")
    for s in (-.3, .3):
        K.cadre(b, Frame((s, 0, 0)), -.27, .27, .14, .8, mat, shade(c, 1.12), .055)
        b.box(ID, s - .18, s + .18, -.007, .004, .24, .7, mat, shade(c, 1.08))
        rond(b, s + (.2 if s < 0 else -.2), -.03, .48, ((0, 0), (.013, .005), (.013, .018), (0, .023)), LAITON, (1, 1, 1), 12)
    b.box(ID, -.63, .63, -.03, .46, .85, .89, mat, shade(c, 1.1))
    b.box(ID, -.58, .58, .42, .44, .89, 2.15, mat, shade(c, .75))
    for s in (-.58, .55):
        b.box(ID, s, s + .03, .14, .44, .89, 2.15, mat, c)
    for k in range(3):
        z = .92 + .4 * k
        b.box(ID, -.55, .55, .15, .43, z - .02, z, mat, c)
        b.box(ID, -.55, .55, .17, .178, z, z + .012, mat, c)
        for i in range(5):
            x, t = -.44 + .22 * i + rng.uniform(-.015, .015), (i + k + v) % 3
            liser = rng.choice(("#22406e", "#22406e", "#8c5a3a", "#5a7a62"))
            if t == 0:                                          # assiette debout, inclinée, à liseré
                e = .30
                for r0, r1, col in ((.0, .062, "#f1ede2"), (.062, .07, liser), (.07, .094, "#f1ede2"), (.094, .102, liser)):
                    for q in range(28):
                        f = lambda a, r: (x + r * math.cos(a), .385 + (-r * math.sin(a)) * -e * .35 - (.010 if r > .07 else 0.), z + .1 + r * math.sin(a))
                        a0, a1 = TAU * q / 28, TAU * (q + 1) / 28
                        P = [f(a0, r0), f(a0, r1), f(a1, r1), f(a1, r0)]
                        b.face(P if r0 else P[1:3] + [f(0, 0.)], "i_email", col, smooth=False)
            elif t == 1:
                n = rng.choice(("ceramic_vase_01", "ceramic_vase_02", "ceramic_vase_03", "antique_ceramic_vase_01", "brass_vase_03"))
                m.ph(n, x, .29, z, rng.uniform(0, 6), {"ceramic_vase_01": .55, "ceramic_vase_02": .62, "ceramic_vase_03": .62, "antique_ceramic_vase_01": .5, "brass_vase_03": 1.}[n])
            else:
                for q in range(3):                              # tasses empilées sur leurs soucoupes
                    tasse(b, x, .28, z + .052 * q, "#f1ede2", liser, q % 2)
    K.cadre(b, Frame((0, .14, 0)), -.58, .58, .89, 2.15, mat, c, .05, .02)
    K.moulure(b, Frame((-.6, .12, 0)), 1.2, 2.13, ((0, 0), (.03, .03), (.06, .1), (-.32, .1)), mat, c)
    return m


def tasse(b, x, y, z, col="#f1ede2", liser=None, sens=0, cafe=None):
    rond(b, x, y, z, ((0, .004), (.024, .004), (.026, 0), (.04, .03), (.042, .055), (.0395, .055), (.037, .032), (.022, .008)), "i_email", col, 20)
    if liser:
        rond(b, x, y, z, ((.0425, .049), (.0428, .054)), "i_email", liser, 20)
    s = -1 if sens else 1
    b.tube([(x + s * .039, y, z + .046), (x + s * .058, y, z + .044), (x + s * .06, y, z + .025), (x + s * .035, y, z + .016)], .0035, "i_email", col, n=6, smooth=True)
    if cafe:
        rond(b, x, y, z + .044, ((.0385, 0), (0, .0003)), "i_email", cafe, 18)


def plante(v):
    return K.plante_nue(v)


def bureau():
    m, c = Meuble(), "#4f2410"
    b = m.b
    b.box(ID, -.65, .65, -.35, .35, .72, .76, "i_vernis", c)
    b.box(ID, -.55, .55, -.27, .22, .759, .762, "i_cuir", "#1f3b30")
    for s in (-.62, .24):
        b.box(ID, s, s + .38, -.32, .32, .08, .72, "i_vernis", shade(c, .9))
        b.box(ID, s + .02, s + .36, -.3, .3, 0, .08, "i_vernis", shade(c, .6))
        for k in range(3):
            K.cadre(b, Frame((s + .19, -.32, 0)), -.17, .17, .1 + .205 * k, .29 + .205 * k, "i_vernis", shade(c, 1.25), .02, .01)
            rond(b, s + .19, -.35, .19 + .205 * k, ((0, 0), (.012, .005), (.012, .015), (0, .02)), LAITON, (1, 1, 1), 12)
    b.box(ID, -.24, .24, -.3, .3, .6, .72, "i_vernis", shade(c, .9))
    x, y = .44, .16                                             # lampe de banquier
    rond(b, x, y, .76, ((.0, 0), (.08, 0), (.078, .012), (.03, .022), (.011, .03), (.009, .27), (.016, .28), (0, .29)), LAITON, (1, 1, 1), 24)
    b.tube([(x - .06, y - .03, 1.06), (x, y, 1.04), (x + .06, y - .03, 1.06)], .005, LAITON, n=8, smooth=True)
    N = 10
    for q in range(N):
        a, e = math.pi * q / N, math.pi * (q + 1) / N
        f = lambda t, r: (y - .03 - r * math.cos(t), 1.035 + r * .85 * math.sin(t))
        for r, mat, col, sens in ((.075, "i_opale_verte", "#1f6a48", 1), (.071, "i_opale", (1., .86, .66), -1)):
            (ya, za), (ye, ze) = f(a, r), f(e, r)
            P = [(x - .13, ya, za), (x + .13, ya, za), (x + .13, ye, ze), (x - .13, ye, ze)]
            b.face(P if sens > 0 else P[::-1], mat, col, smooth=True)
    for k in range(3):
        imprime_plat(b, Frame((-.12 + .05 * k, -.06, .7628 + .0008 * k), (math.cos(.2 * k - .1), math.sin(.2 * k - .1))), "papier", (0, 0, 2)[k], -.09, .09, -.13, .13, 0)
    b.tube([(-.02, -.16, .768), (.08, -.05, .77)], .004, "i_plastique", "#15130f", n=8, smooth=True)
    livre_couche(b, Frame((-.45, .12, 0), (.98, .2)), .17, .24, .76, .04, 3, True)
    livre_couche(b, Frame((-.45, .12, 0), (.99, -.12)), .16, .22, .801, .03, 14, True)
    tasse(b, .22, .1, .762, "#e8e2d4", "#22406e", 1, "#24130a")
    return m


def podium(genre):
    """Étalage bas derrière une vitrine de 2 m : on voit la salle par-dessus."""
    m, rng = Meuble(), random.Random(480 + genre)
    b = m.b
    c = {5: "#7d8f7c", 7: "#e9e2d2", 3: "#e8dfc8", 2: "#f0ede6"}.get(genre)
    b.box(ID, -.95, .95, 0, .55, 0, .47, "i_peint" if c else "i_vernis", c or BRUN2)
    b.box(ID, -.97, .97, -.015, .56, .47, .5, "i_peint" if c else "i_vernis", shade(c or BRUN2, 1.08))
    if genre in (0, 9):
        b.box(ID, -.9, .9, .02, .53, .5, .506, "i_velours", {0: "#2a1230", 9: "#4a1a20"}[genre])
    for i in range(4):
        x = -.69 + .46 * i
        if genre == 1:
            q = x - .16
            while q < x + .17:
                bouteille(b, q, .32, .5, rng, 1.05)
                q += .095
            if i % 2:
                for q in range(3):
                    verre(b, x - .09 + .09 * q, .16, .5)
        elif genre == 2 and i in (0, 2):
            w = Frame((x + .2, .3, .86))
            K.cadre(b, w, -.3, .3, -.31, .31, LAITON, (1, 1, 1), .05, .03)
            P = [w.p(s, -.008, z) for s, z in ((-.26, -.27), (.26, -.27), (.26, .27), (-.26, .27))]
            b.face(P, "toile", (rng.random(), 1., 0.), [(0, 0), (1, 0), (1, 1), (0, 1)])
            b.tube([(x + .1, .4, .5), (x + .2, .34, 1.2)], .008, "i_vernis", BRUN2, n=6)
            b.tube([(x + .3, .4, .5), (x + .2, .34, 1.2)], .008, "i_vernis", BRUN2, n=6)
        elif genre == 3:
            h = .2 + .1 * (i % 2)
            rond(b, x, .28, .5, ((.06, 0), (.055, .008), (.01, .02), (.007, h - .03), (.045, h - .012), (0, h)), LAITON, (1, 1, 1), 18)
            chapeau(b, x, .28, .5 + h - .08, rng)
        elif genre == 5:
            seau(b, x, .28, .5, rng, .11, .22)
            bouquet(b, rng, x, .28, .66, .13, .3, 16)
        elif genre == 7:
            plat_pied(b, x, .28, .5, .17, .17)
            if i % 2:
                for q in range(6):
                    a = TAU * q / 6
                    m.ph("croissant", x + .085 * math.cos(a), .28 + .085 * math.sin(a), .674, a + 1.5, .85)
                m.ph("croissant", x, .28, .715, 1., .85)
            else:
                m.ph("carrot_cake" if i else "strawberry_chocolate_cake", x, .28, .674, i, 1.25)
        elif genre == 0:
            for q in range(3):
                bougie(b, x - .12 + .1 * q, .14 + .1 * (q % 2), .506, rng.uniform(.08, .22), rng.choice(("#e9dcc0", "#6a1a26", "#33184a")), .026, q == 1)
            if i % 2:
                b.box(ID, x - .17, x + .17, .42, .45, .506, 1.05, "i_velours", "#2a1230")
                masque(b, x, .74, rng, .42)
            else:
                m.ph("brass_goblets", x + .03, .33, .506, i, .9, garde=(f"goblet_0{1 + i // 2}",), centre=True)
        elif genre == 6:
            for q in range(2):
                F = Frame((x - .09 + .2 * q, .3 - .1 * q, .5), (.98, .2 * (1 - 2 * q)))
                h = rng.uniform(.22, .27)
                b.box(F, -h * .34, h * .34, .001, .026, 0, h, "i_mat", "#ddd0ae")
                imprime(b, F, "couverture", rng.randrange(32), -h * .35, h * .35, 0, h)
            z = .5
            for q in range(4):
                livre_couche(b, Frame((x + .02, .45, 0), (math.cos(.1 * q), math.sin(.1 * q))), .17, .15, z, .028, rng.randrange(64), True)
                z += .0286
        elif genre == 9:
            n = ("antique_ceramic_vase_01", "mantel_clock_01", "brass_vase_01", "ceramic_vase_01")[i]
            m.ph(n, x, .28, .506, ech={"antique_ceramic_vase_01": .95, "mantel_clock_01": 1.4, "brass_vase_01": .75, "ceramic_vase_01": 1.}[n])
            m.ph("brass_vase_03", x + .2, .16, .506, i, .9)
        elif genre == 8:
            pochette(b, Frame((x, .34, .5), (.985, .17 * (1 if i % 2 else -1))), 0, .02 + .08 * (i % 2), rng.randrange(32))
            b.box(ID, x - .1, x + .1, .345, .37, .5, .6, "i_vernis", BRUN)
    if genre == 8:
        m.ph("boombox", 0, .42, .5, 0, .8)
    if genre == 9:
        m.ph("brass_goblets", -.46, .16, .506, 1., .7, garde=("goblet_03",), centre=True)
    return m


def gueridon():
    """Guéridon de café : marbre cerclé de laiton, pied de fonte."""
    b = Buf()
    rond(b, 0, 0, 0, ((.24, 0), (.235, .015), (.16, .035), (.05, .06), (.035, .12), (.045, .2), (.028, .35), (.028, .55), (.05, .64), (.12, .7), (.2, .715)), "i_fer", (1, 1, 1), 28)
    rond(b, 0, 0, .715, ((.0, 0), (.32, 0), (.324, .004), (.324, .024)), LAITON, (1, 1, 1), 44)
    rond(b, 0, 0, .739, ((.323, 0), (.318, .003), (0, .003)), "i_marbre", "#e9e5dc", 44)
    return b


def chaise_bistrot():
    """Chaise de bois courbé : assise ronde, dossier en deux arceaux."""
    b, c = Buf(), "#3a1c0e"
    m = "i_vernis"
    rond(b, 0, 0, .435, ((0, 0), (.195, 0), (.205, .008), (.205, .026), (.19, .034), (.17, .03), (0, .027)), m, c, 36)
    rond(b, 0, 0, .4665, ((.172, 0), (0, .0005)), "i_paille", "#b8904e", 30)
    for s in (-1, 1):
        b.tube([(s * .15, -.14, .44), (s * .17, -.17, .2), (s * .185, -.2, 0)], .015, m, c, n=10, r1=.012, smooth=True)
        b.tube([(s * .19, .24, 0), (s * .175, .185, .25), (s * .168, .165, .45), (s * .175, .2, .68), (s * .15, .235, .82), (s * .08, .255, .895), (0, .26, .91)], .0145, m, c, n=10, smooth=True)
        b.tube([(s * .105, .17, .45), (s * .11, .2, .65), (s * .07, .23, .77), (0, .24, .8)], .009, m, c, n=8, smooth=True)
    P = [(.15 * math.cos(TAU * k / 28), .15 * math.sin(TAU * k / 28), .22) for k in range(29)]
    b.tube(P, .009, m, c, n=8, smooth=True)
    return b


# ------------------------------------------------------------------ appartements
def canape(v):
    m = Meuble()
    if v == 0:
        m.ph("Sofa_01", 0, .38, 0, ech=1.24, col="#c9d2c0")
    elif v == 1:
        m.ph("sofa_03", 0, .36, 0, ech=(.77, .77, .8))
    else:
        m.ph("sofa_02", 0, .38, 0, ech=1.08)
    z = (.44, .42, .40)[v]
    if v != 1:
        F = Frame((-.55, .42, z), (.93, .36))
        K.incline(m.b, lambda b: coussin(b, ID, -.2, .2, -.06, .06, 0, .38, "i_tissu", ("#a8552e", "#c9a24a", "#7a1f2b")[v], .05, .8, 5), F, .3)
    return m


def fauteuil(v):
    m = Meuble()
    n, y, e, c = (("ArmChair_01", .36, 1., "#b7c4b4"), ("ArmChair_01", .36, 1., "#c98f7a"), ("mid_century_lounge_chair", .5, .84, (1, 1, 1)), ("Rockingchair_01", .45, 1., (1, 1, 1)))[v]
    m.ph(n, 0, y, 0 if v != 3 else -.1, ech=e, col=c)
    return m


def table_basse():
    m = Meuble()
    b = m.b
    m.ph("CoffeeTable_01", ech=(.76, .66, .82))
    z = .53 * .82
    livre_couche(b, Frame((-.24, -.03, 0), (.97, .22)), .22, .29, z, .028, 7)
    livre_couche(b, Frame((-.23, -.03, 0), (.99, -.1)), .19, .25, z + .0285, .024, 21)
    tasse(b, .06, -.15, z + .012, "#e8e2d4", "#22406e", 0, "#24130a")
    assiette(b, .06, -.15, z, .07)
    m.ph("ceramic_vase_02", .32, .06, z, ech=.62)
    bouquet(b, random.Random(9), .32, .06, z + .14, .08, .2, 12)
    return m


def tapis(v, w=1.3, p=.9):
    """Tapis noué, un rien gondolé, franges aux deux bouts."""
    b, rng = Buf(), random.Random(90 + v)
    n, q = 16, 12
    f = lambda i, j: (-w + 2 * w * i / n, -p + 2 * p * j / q, .009 + .0035 * math.sin(i * 1.3 + v) * math.sin(j * 1.7) * (0 < i < n) * (0 < j < q))
    for i in range(n):
        for j in range(q):
            K4 = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
            b.face([f(*c) for c in K4], "i_tapis", (1, 1, 1), [((v + .004 + .992 * c[1] / q) / 2, .004 + .992 * c[0] / n) for c in K4], smooth=True)
    b.box(ID, -w + .002, w - .002, -p + .002, p - .002, 0, .0055, "i_mat", "#2a1c16")
    for s in (-1, 1):
        for k in range(90):
            y, d = -p + .01 + (2 * p - .02) * k / 89, rng.uniform(-.008, .008)
            b.tube([(s * w, y, .006), (s * (w + .03), y + d * .5, .005), (s * (w + rng.uniform(.05, .065)), y + d, .003)], .0022, "i_mat", "#d6cbb0", n=4)
    return b


def bibliotheque(v):
    m, rng = Meuble(), random.Random(500 + v)
    b, c, mat = m.b, ("#5e3216", "#d8d0bc")[v], ("i_vernis", "i_peint")[v]
    b.box(ID, -.55, .55, .28, .3, 0, 2.2, mat, shade(c, .8))
    for s in (-.55, .52):
        b.box(ID, s, s + .03, 0, .3, 0, 2.2, mat, c)
    b.box(ID, -.52, .52, .015, .28, 0, .06, mat, shade(c, .8))
    for k in range(7):
        z = .08 + .35 * k
        b.box(ID, -.52, .52, 0, .28, z - .022, z, mat, c)
        if k == 6:
            break
        t = (k + 3 * v) % 4
        if t == 1:
            rangee(b, rng, -.51, .1, .05, z, .29)
            n, e = rng.choice((("ceramic_vase_01", .62), ("ceramic_vase_03", .65), ("brass_vase_02", .55), ("antique_ceramic_vase_01", .58)))
            m.ph(n, .3, .15, z, 1., e)
        elif t == 3:
            m.ph("wicker_basket_01", -.28, .15, z, .05, 1.05)
            rangee(b, rng, -.02, .51, .05, z, .29)
        else:
            rangee(b, rng, -.51, .51, .05, z, .29)
    K.moulure(b, Frame((-.56, 0, 0)), 1.12, 2.17, ((0, 0), (.015, .015), (.035, .05), (-.29, .05)), mat, c)
    m.ph("potted_plant_04", -.3, .15, 2.22, 0, .9)
    return m


def cuisine():
    """Bloc de 3 m : meubles peints, plan de marbre, évier d'émail, cuisinière, réfrigérateur arrondi, vaisselle."""
    m, rng, c = Meuble(), random.Random(33), "#7d8f86"
    b = m.b
    b.box(ID, -1.5, .0, .06, .6, .1, .88, "i_peint", c)
    b.box(ID, .6, .84, .06, .6, .1, .88, "i_peint", c)
    b.box(ID, -1.5, .84, .1, .6, 0, .1, "i_peint", "#2a2a28")
    b.box(ID, -1.52, -.01, 0, .62, .88, .92, "i_marbre", "#e6e0d2")
    b.box(ID, .59, .86, 0, .62, .88, .92, "i_marbre", "#e6e0d2")
    for x0, x1 in ((-1.5, -1.0), (-1.0, -.5), (-.5, -.02), (.6, .84)):
        K.cadre(b, Frame((0, .06, 0)), x0 + .015, x1 - .015, .13, .68, "i_peint", shade(c, 1.1), .055)
        b.box(ID, x0 + .015, x1 - .015, .042, .06, .71, .86, "i_peint", shade(c, 1.1))
        for z, xx in ((.785, (x0 + x1) / 2), (.42, x1 - .06 if x1 - x0 > .3 else x0 + .05)):
            b.tube([(xx, .045, z), (xx, .012, z)], .0045, LAITON, n=6)
            commerce.ball(b, xx, .008, z, .012, LAITON, (1, 1, 1), 12, 8)
    rond_carre(b, -.78, .31, .9225, .27, .19, .17)              # évier
    b.tube([(-.78, .54, .92), (-.78, .54, 1.18), (-.78, .5, 1.235), (-.78, .43, 1.24), (-.78, .38, 1.2), (-.78, .37, 1.16)], .011, "i_acier", n=12, smooth=True)
    for s in (-.09, .09):
        rond(b, -.78 + s, .54, .92, ((.02, 0), (.018, .03), (.008, .04), (.008, .055), (0, .057)), "i_acier", (1, 1, 1), 14)
        b.tube([(-.78 + s - .025, .54, .968), (-.78 + s + .025, .54, .968)], .005, "i_acier", n=8, smooth=True)
    m.ph("electric_stove", .29, .33, 0, ech=(1.18, .96, 1.06))
    rond(b, .15, .42, .915, ((0, 0), (.09, 0), (.098, .012), (.1, .12), (.103, .122), (.097, .122), (.09, .012)), "i_email", "#a83a24", 32)
    rond(b, .15, .42, 1.035, ((.104, 0), (.1, .008), (.04, .02), (.012, .024), (.012, .034), (.02, .04), (0, .046)), "i_email", "#a83a24", 32)
    for s in (-1, 1):
        b.tube([(.15 + s * .098, .4, 1.0), (.15 + s * .13, .41, 1.005), (.15 + s * .13, .43, 1.005), (.15 + s * .098, .44, 1.0)], .006, "i_email", "#a83a24", n=8, smooth=True)
    f = "#cfdcd4"                                              # réfrigérateur des années cinquante
    coussin(b, ID, .88, 1.5, .06, .66, .05, 1.75, "i_email", "#c4d2ca", .05, 0., 4)
    coussin(b, ID, .885, 1.495, -.005, .075, .08, 1.18, "i_email", f, .04, .1, 5)
    coussin(b, ID, .885, 1.495, -.005, .075, 1.2, 1.73, "i_email", f, .04, .1, 5)
    b.box(ID, .92, 1.46, .1, .6, 0, .06, "i_plastique", "#1a1a1a")
    for z0, z1 in ((.72, 1.02), (1.32, 1.52)):
        b.tube([(.95, .0, z0), (.95, -.04, z0 + .02), (.95, -.04, z1 - .02), (.95, .0, z1)], .011, "i_acier", n=10, smooth=True)
    for k, (x, z, g, q, w, h) in enumerate(((1.12, 1.44, "papier", 1, .1, .15), (1.27, 1.5, "tarot", 5, .06, .09), (1.33, .82, "papier", 0, .1, .14))):
        F = Frame((x, -.0125, z), (1, 0))
        imprime(b, F, g, q, -w / 2, w / 2, -h / 2, h / 2)
        rond_plat(b, x, -.014, z + h / 2 - .012, .011, "i_email", ("#8c1f24", "#e0b13a", "#22406e")[k])
    b.box(ID, -1.5, .9, .612, .622, .92, 1.42, "i_mat", "#a8a294")                    # crédence, joints puis carreaux
    for k in range(20):
        for j in range(4):
            b.box(ID, -1.5 + .12 * k + .0015, -1.5 + .12 * (k + 1) - .0015, .604, .616, .94 + .12 * j, 1.057 + .12 * j, "i_email", shade("#efece2", .88 + .12 * rng.random()))
    for x0 in (-1.5, -.92):                                    # meubles hauts
        b.box(ID, x0, x0 + .56, .28, .62, 1.5, 2.25, "i_peint", c)
        for q in (0, .28):
            K.cadre(b, Frame((0, .28, 0)), x0 + q + .01, x0 + q + .27, 1.52, 2.23, "i_peint", shade(c, 1.1), .05)
            commerce.ball(b, x0 + q + (.245 if q == 0 else .035), .25, 1.58, .011, LAITON, (1, 1, 1), 12, 8)
    b.box(ID, -.3, .84, .36, .62, 1.62, 1.65, "i_bois", "#7a5230")
    for x in (-.2, .74):
        b.tube([(x, .62, 1.45), (x, .44, 1.62)], .008, "i_fer", n=8)
    x = -.24
    while x < .78:
        t = rng.random()
        if t < .4:
            tasse(b, x, .48, 1.65, rng.choice(("#e8e2d4", "#c98a5a", "#4f7a8a")), None, rng.random() < .5)
            x += .13
        elif t < .7:
            for q in range(rng.randint(3, 6)):
                assiette(b, x + .03, .49, 1.65 + .009 * q, .095, "#efeae0")
            x += .23
        else:
            rond(b, x, .49, 1.65, ((0, 0), (.045, 0), (.048, .01), (.048, .11), (.04, .125), (.044, .13), (.044, .15), (0, .152)), "i_cristal", "#dfe8ea", 18)
            rond(b, x, .49, 1.655, ((.043, 0), (.043, .08), (0, .082)), "i_mat", rng.choice(("#c9a060", "#e9e2d0", "#6b3f24")), 16)
            x += .13
    for k, x in enumerate((-1.42, -1.33, -1.25)):
        bouteille(b, x, .5, .92, random.Random(4 + k), .95)
    b.box(Frame((-.33, .3, .92), (.98, .2)), -.17, .17, -.11, .11, 0, .018, "i_bois", "#a87a4a")      # planche, pain
    coussin(b, Frame((-.33, .31, .938), (.98, .2)), -.12, .12, -.05, .05, 0, .075, "i_mat", "#b0763a", .036, .3, 4)
    for q in range(3):                                         # vaisselle qui sèche
        K.incline(b, lambda b_: assiette(b_, 0, 0, 0, .1), Frame((-1.13 + .035 * q, .3, 1.02), (0, 1)), 1.35)
    b.box(ID, -1.2, -.98, .16, .44, .921, .932, "i_acier")
    F = Frame((-.52, -.005, .0))                               # torchon pendu à la poignée du four
    for k in range(8):
        a, e = .2 + .03 * k, .23 + .03 * k
        g = lambda s: -.02 - .012 * math.sin((s - .2) * 60)
        b.face([(a, g(a), .4), (e, g(e), .4), (e, g(e) * .9, .7), (a, g(a) * .9, .7)], "i_tissu", "#c9523a" if k in (1, 2, 6) else "#e9e2d0", smooth=True)
    return m


def rond_plat(b, x, y, z, r, mat, col, n=16):
    """Pastille verticale tournée vers -y."""
    b.face([(x + r * math.cos(TAU * k / n), y, z + r * math.sin(TAU * k / n)) for k in range(n)], mat, col)


def rond_carre(b, x, y, z, rx, ry, prof, n=40):
    """Cuve d'évier encastrée, bord d'émail."""
    p = lambda t, k: (x + rx * k * math.copysign(abs(math.cos(t)) ** .45, math.cos(t)), y + ry * k * math.copysign(abs(math.sin(t)) ** .45, math.sin(t)))
    prof_ = ((1.08, 0.), (1.07, .008), (1., .008), (.97, 0.), (.95, -.02))     # la cuve ne descend que de 2 cm : le fond est peint sombre
    for (k0, z0), (k1, z1) in zip(prof_, prof_[1:]):
        for i in range(n):
            a, e = TAU * i / n, TAU * (i + 1) / n
            b.face([(*p(a, k0), z + z0), (*p(e, k0), z + z0), (*p(e, k1), z + z1), (*p(a, k1), z + z1)], "i_email", "#f2eee6", smooth=True)
    b.face([(*p(TAU * i / n, .955), z + .001) for i in range(n)], "i_email", "#a9a69e")
    rond(b, x, y, z + .002, ((.022, 0), (.02, .002), (0, .0022)), "i_acier", (1, 1, 1), 18)


def table_repas(v):
    m, rng = Meuble(), random.Random(810 + v)
    b, z = m.b, .76
    if v == 0:
        for k in range(5):
            b.box(ID, -.7, .7, -.42 + .168 * k + .0006, -.42 + .168 * (k + 1) - .0006, .725, .76, "i_bois", shade("#6b4020", rng.uniform(.85, 1.12)))
        b.box(ID, -.62, .62, -.35, .35, .635, .725, "i_vernis", "#4a2810")
        for s in (-.6, .6):
            for d in (-.33, .33):
                rond(b, s, d, 0, ((.02, 0), (.028, .02), (.02, .06), (.034, .26), (.024, .32), (.04, .4), (.03, .46), (.045, .52), (.045, .72)), "i_vernis", "#4a2810", 18)
    else:
        m.ph("round_wooden_table_01", ech=(.82, .82, .76))
    rond(b, 0, 0, z, ((0, .004), (.05, .004), (.055, 0), (.07, .012), (.15, .055), (.165, .085), (.16, .087), (.14, .055), (0, .014)), "i_email", "#e9e2d2", 36)
    for q in range(8):
        a = q * 2.4
        commerce.ball(b, .072 * math.cos(a), .072 * math.sin(a), z + .062 + .03 * (q % 3), .036, "i_fruit", ("#d9742a", "#a31730", "#c9b23a", "#6a8a2a")[q % 4], 16, 10)
    x = -.45 if v == 0 else -.36
    assiette(b, x, -.02, z, .125)
    assiette(b, x, -.02, z + .009, .095)
    b.tube([(x - .15, -.1, z + .004), (x - .15, .09, z + .004)], .003, "i_acier", n=6, smooth=True)
    b.tube([(x + .15, -.1, z + .004), (x + .15, .09, z + .004)], .003, "i_acier", n=6, smooth=True)
    verre(b, x + .13, .17, z, .11, .032, "#7a1420")
    F = Frame((.4 if v == 0 else .33, .05, z + .001), (.35, -.94))
    imprime_plat(b, F, "journal", v, -.12, .12, -.15, .15, .0015)
    b.box(F, -.118, .118, -.148, .148, 0, .0012, "i_mat", "#d8d0bc")
    tasse(b, .3 if v == 0 else .2, -.24, z, "#c98a5a", None, 1, "#24130a")
    return m


def chaise(v):
    if v == 1:
        m = Meuble()
        m.ph("dining_chair_02", 0, -.02, 0)
        return m
    b = K.chaise_bois_nue()
    return b


def lit(v):
    m, rng = Meuble(), random.Random(820 + v)
    b = m.b
    if v == 0:
        m.ph("GothicBed_01", -.035, 1.02, 0, 0., (1.08, 1., 1.))
        return m
    m.ph("old_bed_frame", 0, 1.05, 0, 0, (1.72, 1., .95))
    coussin(b, ID, -.74, .74, .08, 2.0, .42, .62, "i_tissu", "#e9e4d8", .05, .1, 6)
    col = "#4a6274"
    # courtepointe : retombe des deux côtés, plis
    n, q = 36, 22

    def f(i, j):
        s, t = -1.02 + 2.04 * i / n, .1 + 1.32 * j / q
        d = max(0., abs(s) - .76)
        x = math.copysign(min(abs(s), .76) + (.02 + .015 * math.sin(t * 21)) * (d > 0), s)
        z = .655 - d + .012 * math.sin(3.1 * s + 5 * t) * math.sin(4.7 * t) - (.05 if j == 0 else 0)
        return x, t, z
    for i in range(n):
        for j in range(q):
            Q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            b.face([f(*c) for c in Q], "i_tissu", col, [(2.04 * c[0] / n, 1.32 * c[1] / q) for c in Q], smooth=True)
    coussin(b, ID, -.77, .77, 1.36, 1.58, .62, .675, "i_tissu", "#efeadd", .025, .3, 7)
    for s in (-.37, .37):
        K.incline(b, lambda b_: coussin(b_, ID, -.33, .33, -.21, .21, -.07, .08, "i_tissu", "#f1ede2", .07, .7, 6), Frame((s, 1.8, .75), (.99, .05 * s)), -.25)
    m.ph("throw_pillows_01", .1, 1.62, .64, 0, .8, garde=("pillow01",), centre=True)
    return m


def chevet(v=0):
    m = Meuble()
    b = m.b
    if v == 0:
        m.ph("ClassicNightstand_01", 0, .21, 0, ech=(.8, .88, .8), col="#e0b890")
        z = .56
    else:
        m.ph("side_table_01", 0, .21, 0, ech=(.8, .85, 1.), col="#b09070")
        z = .55
    m.ph("ceramic_vase_02", -.03, .24, z, ech=.72, col="#8fb0ba")
    rond(b, -.03, .24, z + .222, ((.028, 0), (.02, .01), (.008, .014), (.008, .1)), LAITON, (1, 1, 1), 16)
    abat(b, -.03, .24, z + .27, .155, .1, .2)
    livre_couche(b, Frame((.1, .09, 0), (.9, .43)), .11, .17, z, .022, 12)
    return m


def armoire(v=0):
    m = Meuble()
    if v == 0:
        m.ph("GothicCabinet_01", 0, .30, 0, ech=(.78, .56, .9))
        return m
    m.b = K.armoire_nue()
    m.ph("vintage_suitcase", -.1, .3, 2.22, 0, .8, garde=("suitcase_01",), centre=True)
    return m


def cheminee():
    m, c = Meuble(), "#e4ddcf"
    b = m.b
    b.biseau = .004
    for s in (-.75, .52):
        b.box(ID, s, s + .23, 0, .3, .035, 1.12, "i_marbre", c)
        K.cadre(b, Frame((0, 0, 0)), s + .03, s + .2, .24, .98, "i_marbre", shade(c, .97), .025)
        b.box(ID, s - .02, s + .25, -.02, .3, .035, .18, "i_marbre", c)
        b.box(ID, s - .01, s + .24, -.012, .3, 1.04, 1.12, "i_marbre", c)
        rond_plat(b, s + .115, -.013, 1.0, .04, "i_marbre", shade(c, .94), 24)
    b.box(ID, -.52, .52, 0, .3, .88, 1.12, "i_marbre", c)
    b.box(ID, -.26, .26, -.012, .004, .93, 1.07, "i_marbre", shade(c, 1.03))
    K.moulure(b, Frame((-.8, .0, 0)), 1.6, 1.08, ((0, 0), (.02, .01), (.05, .03), (.08, .04)), "i_marbre", c)
    b.box(ID, -.85, .85, -.1, .3, 1.12, 1.17, "i_marbre", c)
    rond_long(b, -.85, .85, -.1, 1.145, .025, "i_marbre", c)
    b.box(ID, -.52, .52, .27, .3, .035, .88, "i_brique", "#3a2a24")
    for s in (-.52, .5):
        b.box(ID, s, s + .02, .02, .28, .035, .88, "i_brique", "#3a2a24")
    b.box(ID, -.85, .85, -.42, .3, .0, .035, "i_marbre", "#4a4a48")
    for s in (-.24, .24):                                       # chenets
        b.tube([(s, .0, .04), (s, .0, .2)], .012, LAITON, n=10, smooth=True)
        commerce.ball(b, s, .0, .225, .026, LAITON, (1, 1, 1), 14, 10)
        b.tube([(s, .0, .08), (s, .24, .08)], .01, "i_fer", n=8, smooth=True)
    for k in range(4):
        x, y, z, a = ((0, .09, .125, .08), (.02, .18, .125, -.1), (-.02, .13, .2, .3), (.05, .15, .265, -.25))[k]
        b.tube([(x - .24, y - .24 * a, z), (x, y + .01, z + .01), (x + .24, y + .24 * a, z)], .038 - .004 * k, "bark", (.6, .5, .4), n=12, smooth=True)
    m.ph("ornate_mirror_01", 0, .3, 1.98, ech=(2., 1.4, 1.75))
    m.ph("mantel_clock_01", 0, .1, 1.17, ech=1.5)
    for s in (-.62, .62):
        m.ph("brass_candleholders", s, .1, 1.17, .3 + s, .8, garde=("holder_01",), centre=True)
    m.ph("ceramic_vase_03", .4, .14, 1.17, ech=.7)
    return m


def lampadaire():
    b = Buf()
    rond(b, 0, 0, 0, ((.0, 0), (.14, 0), (.142, .006), (.13, .02), (.03, .035), (.013, .05), (.011, .7), (.018, .72), (.011, .74), (.011, 1.42)), LAITON, (1, 1, 1), 32)
    b.tube([(0, 0, 1.42), (0, 0, 1.45)], .011, LAITON, n=10, smooth=True)
    abat(b, 0, 0, 1.38, .23, .15, .29)
    b.tube([(.05, 0, 1.44), (.05, 0, 1.3)], .0012, LAITON, n=4)
    return b


def plafonnier():
    b = Buf()
    rond(b, 0, 0, -.14, ((0, 0), (.08, .01), (.15, .042), (.185, .09), (.19, .12)), "i_opale", (1., .86, .66), 36)
    rond(b, 0, 0, -.145, ((0, 0), (.012, .003), (.012, .01)), LAITON, (1, 1, 1), 16)
    rond(b, 0, 0, -.03, ((.186, 0), (.2, .004), (.2, .022), (.15, .03)), LAITON, (1, 1, 1), 36)
    return b


def buffet():
    m = Meuble()
    m.ph("painted_wooden_cabinet", 0, .28, 0, ech=(.93, .9, .78))
    b, z = m.b, 1.18 * .78
    m.ph("antique_ceramic_vase_01", -.36, .24, z, ech=.72)
    bouquet(b, random.Random(12), -.36, .24, z + .28, .1, .28, 16)
    m.ph("wine_bottles_01", .12, .3, z, .4, 1., garde=("bordeaux",), centre=True)
    m.ph("wine_bottles_01", .25, .32, z, 1.4, 1., garde=("burgundy",), centre=True)
    for k in range(3):
        verre(b, .1 + .09 * k, .16, z, .12, .034)
    m.ph("wicker_basket_01", .42, .2, z, .2, .62)
    return m


def baignoire():
    b = K.baignoire_nue()
    for i in range(5):                                          # serviette sur le bord
        a, e = -.1 + .05 * i, -.05 + .05 * i
        g = .004 * (i % 2)
        for y0, z0, y1, z1 in ((.0 - .015, .3, -.02, .6), (-.02, .6, .0, .652), (.0, .652, .05, .655), (.05, .655, .08, .6)):
            b.face([(a, y0 - g, z0), (e, y0 - g, z0), (e, y1 - g, z1), (a, y1 - g, z1)], "i_tissu", "#b0c0c4", smooth=True)
    return b


def rideaux(v, w=1.15, h=2.75):
    """Tringle de laiton à anneaux, pans doublés à plis profonds, embrasses."""
    b, col = Buf(), ("#9a6a34", "#6d8078")[v]
    b.tube([(-w / 2 - .42, -.09, h + .16), (w / 2 + .42, -.09, h + .16)], .013, LAITON, n=12, smooth=True)
    for s in (-1, 1):
        commerce.ball(b, s * (w / 2 + .44), -.09, h + .16, .028, LAITON, (1, 1, 1), 16, 10)
        n, Z = 60, (.015, .25, .6, .95, 1.08, 1.2, 1.5, 2.0, 2.5, h + .12)

        def f(k, z):
            t = k / n
            serre = math.exp(-((z - 1.08) / .3) ** 2) * .55 + .25 * max(0., (1.08 - z) / 1.08) * .5      # embrasse
            x = w / 2 - .06 + .42 * (t * (1 - serre) + serre)
            pli = .034 * math.sin(k * TAU / 7.5) + .008 * math.sin(k * .5 + 3 * z)
            return s * x, -.09 - pli * (1 - .45 * serre), z
        for k in range(n):
            for z0, z1 in zip(Z, Z[1:]):
                P = [(f(k, z0), (k / n * .9, z0)), (f(k + 1, z0), ((k + 1) / n * .9, z0)), (f(k + 1, z1), ((k + 1) / n * .9, z1)), (f(k, z1), (k / n * .9, z1))]
                b.face([p[0] for p in P], "i_rideau", col, [p[1] for p in P], smooth=True)
        for q in range(8):
            x = s * (w / 2 - .06 + .42 * (q + .5) / 8)
            b.tube([(x, -.09 + .02 * math.cos(TAU * i / 10), h + .16 + .02 * math.sin(TAU * i / 10)) for i in range(11)], .003, LAITON, n=5, smooth=True)
        xm = s * (w / 2 - .06 + .42 * .78)
        b.tube([(xm - .1, -.125, 1.07), (xm, -.145, 1.05), (xm + .1, -.125, 1.07), (xm + .1, -.04, 1.1)], .011, "i_soie", shade(col, .6), n=8, smooth=True)
    return b


# ------------------------------------------------------------------ traces de vie (vie_*), posées par Salle.traces
def vie_tasse(v):
    b = Buf()
    if v == 0:
        assiette(b, 0, 0, 0, .072)
        tasse(b, 0, 0, .008, "#efeae0", "#22406e", 0, "#2a170c")
        b.tube([(-.05, -.045, .014), (.04, -.055, .018)], .002, "i_acier", n=6, smooth=True)
    elif v == 1:                                                # gobelet de carton et sa serviette
        rond(b, 0, 0, 0, ((0, .002), (.03, .002), (.031, 0), (.041, .1), (.043, .102), (.043, .11), (.038, .116), (0, .117)), "i_mat", "#e9e4d6", 22)
        rond(b, 0, 0, .03, ((.0345, 0), (.0385, .042)), "i_mat", "#7a4a2a", 22)
        b.box(Frame((.09, -.02, 0), (.9, .43)), -.05, .05, -.05, .05, 0, .003, "i_mat", "#efeadd")
    else:                                                       # vaisselle sale : assiette, fourchette, verre
        assiette(b, 0, 0, 0, .105)
        for q in range(7):
            a = q * 2.4
            rond(b, .05 * math.cos(a) * (q % 3) / 2, .05 * math.sin(a) * (q % 3) / 2, .0065, ((.006 + .002 * (q % 2), 0), (0, .004)), "i_mat", ("#a8742e", "#6b2f1a")[q % 2], 7)
        b.tube([(-.06, -.05, .02), (.09, -.02, .022)], .0028, "i_acier", n=6, smooth=True)
        verre(b, .13, .08, 0, .1, .031, "#7a3d10")
    return b


def vie_journal(v):
    b = Buf()
    F = Frame((0, 0, 0), (math.cos(.2 - .5 * v), math.sin(.2 - .5 * v)))
    for q in range(4):                                          # feuilles un peu ouvertes
        n = 6
        for i in range(n):
            f = lambda t: (-.14 + .28 * t, .001 + .002 * q + (.012 + .005 * q) * t ** 4)
            (a, z0), (e, z1) = f(i / n), f((i + 1) / n)
            if q < 3:
                b.face([F.p(a, -.18, z0), F.p(e, -.18, z1), F.p(e, .18, z1), F.p(a, .18, z0)], "i_mat", "#d8d0bc", smooth=True)
            else:
                u0, v0, u1, v1 = case("journal", v)
                ua, ue = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
                b.face([F.p(a, -.18, z0), F.p(e, -.18, z1), F.p(e, .18, z1), F.p(a, .18, z0)], "i_imprime", (1, 1, 1), [(ua, v0), (ue, v0), (ue, v1), (ua, v1)], smooth=True)
    if v == 1:                                                  # lunettes posées dessus
        for s in (-.033, .033):
            b.tube([(s + .024 * math.cos(TAU * i / 14), -.02 + .019 * math.sin(TAU * i / 14), .024) for i in range(15)], .0016, "i_fer", n=5, smooth=True)
            b.tube([(s * 1.7, -.02, .024), (s * 1.75, .09, .022)], .0015, "i_fer", n=5)
        b.tube([(-.01, -.02, .024), (.01, -.02, .024)], .0014, "i_fer", n=5)
    return b


def vie_papiers(v):
    b, rng = Buf(), random.Random(900 + v)
    for q in range(4 + 2 * v):
        a = rng.uniform(-.5, .5)
        F = Frame((rng.uniform(-.05, .05), rng.uniform(-.04, .04), .0008 * (q + 1)), (math.cos(a), math.sin(a)))
        imprime_plat(b, F, "papier", rng.choice((0, 0, 1, 2)), -.055, .055, -.082, .082, 0)
    b.tube([(-.03, -.05, .012), (.07, .04, .012)], .004, "i_plastique", ("#15130f", "#22406e")[v], n=8, smooth=True)
    if v:                                                       # trousseau de clés
        b.tube([(.12 + .014 * math.cos(TAU * i / 12), .014 * math.sin(TAU * i / 12), .005) for i in range(13)], .0014, "i_acier", n=5, smooth=True)
        for q in range(3):
            a = -.9 + .7 * q
            b.box(Frame((.12 + .034 * math.cos(a), .034 * math.sin(a), .002 + .0025 * q), (math.cos(a), math.sin(a))), -.022, .024, -.004, .004, 0, .002, ("i_acier", LAITON)[q % 2])
    return b


def vie_cartons(v):
    b, rng = Buf(), random.Random(920 + v)
    L = (((0, 0, 0, .46, .36, .3, .06), (.03, .02, .3, .36, .3, .24, -.2)), ((0, 0, 0, .4, .4, .4, -.1),), ((0, 0, 0, .5, .34, .22, .0), (-.04, .0, .22, .44, .32, .22, .13), (.05, .01, .44, .3, .24, .2, -.3)))[v]
    for i, (x, y, z, w, p, h, a) in enumerate(L):
        F = Frame((x, y + .2, z), (math.cos(a), math.sin(a)))
        c = shade("#a87e50", rng.uniform(.85, 1.1))
        ouvert = i == len(L) - 1 and v != 0
        b.box(F, -w / 2, w / 2, -p / 2, p / 2, 0, h - (.004 if ouvert else 0), "i_carton", c)
        b.box(F, -.028, .028, -p / 2 - .0006, p / 2 + .0006, h * .55, h + .0008 - (.004 if ouvert else 0), "i_mat", "#b8935e")
        imprime(b, F, "papier", 3, w * .08, w * .4, h * .2, h * .8, -p / 2 - .0012)
        if ouvert:                                              # rabats relevés, papier de soie
            b.box(F, -w / 2 + .006, w / 2 - .006, -p / 2 + .006, p / 2 - .006, h - .004, h - .003, "i_mat", "#3a2a1c")
            for s in (-1, 1):
                b.face([F.p(-w / 2, s * p / 2, h), F.p(w / 2, s * p / 2, h), F.p(w / 2, s * (p / 2 + .11), h + .09), F.p(-w / 2, s * (p / 2 + .11), h + .09)], "i_carton", c)
                b.face([F.p(s * w / 2, -p / 2, h), F.p(s * w / 2, p / 2, h), F.p(s * (w / 2 + .05), p / 2, h + .13), F.p(s * (w / 2 + .05), -p / 2, h + .13)], "i_carton", c)
            coussin(b, F, -w * .36, w * .36, -p * .34, p * .34, h - .05, h + .03, "i_mat", "#e9e4d8", .03, .8, 5)
    return b


def vie_manteau(v):
    """Patère, manteau pendu, parapluie ou écharpe. Origine : au mur, au sol."""
    b, c = Buf(), ("#2b2f3a", "#6a4a2c", "#5a1f26")[v]
    b.box(ID, -.36, .36, -.022, 0, 1.68, 1.78, "i_vernis", BRUN2)
    for x in (-.26, 0, .26):
        b.tube([(x, -.02, 1.74), (x, -.07, 1.73), (x, -.09, 1.76), (x, -.085, 1.785)], .007, LAITON, n=8, smooth=True)
        commerce.ball(b, x, -.085, 1.792, .013, LAITON, (1, 1, 1), 12, 8)
    n, Z = 48, ((1.75, .03, .02), (1.7, .07, .045), (1.6, .17, .07), (1.45, .2, .085), (1.15, .205, .095), (.86, .23, .1))
    def f(k, i):
        z, rx, ry = Z[i]
        t = math.pi * k / n
        pli = 1 + .16 * min(1, i / 2) * math.sin(k * 1.31 + .6 * v) + .06 * math.sin(k * .47)
        return -.13 + rx * math.cos(t), -.03 - ry * pli * math.sin(t) ** .7, z + .012 * math.sin(k * .8) * (i == 5)
    for k in range(n):
        for i in range(len(Z) - 1):
            Q = [f(k + 1, i + 1), f(k, i + 1), f(k, i), f(k + 1, i)]
            b.face(Q[::-1], "i_feutre", c, [(p[0], p[2]) for p in Q[::-1]], smooth=True)
    for q in range(4):
        rond_plat(b, -.125, -.137, 1.42 - .13 * q, .011, "i_plastique", "#17130f", 12)
    if v == 0:                                                  # parapluie
        b.tube([(.26, -.075, 1.0), (.26, -.08, 1.66)], .024, "i_soie", "#17181c", n=10, r1=.034, smooth=True)
        b.tube([(.26, -.08, 1.66), (.26, -.08, 1.72), (.275, -.08, 1.75), (.29, -.08, 1.72)], .008, "i_vernis", BRUN2, n=8, smooth=True)
    elif v == 1:                                                # écharpe
        for s in (-1, 1):
            for i in range(8):
                z0, z1 = 1.76 - .09 * i, 1.67 - .09 * i
                w = .04 + .012 * math.sin(i)
                b.face([(.26 + s * .03 - w, -.1 - .01 * s, z1), (.26 + s * .03 + w, -.1 - .01 * s, z1), (.26 + s * .03 + w, -.1 - .01 * s, z0), (.26 + s * .03 - w, -.1 - .01 * s, z0)], "i_tissu", "#c9a24a" if i % 2 else "#8c2f39", smooth=True)
    else:
        chapeau(b, .26, -.12, 1.72, random.Random(5))
    return b


def vie_balai(v):
    """Balai et pelle contre le mur, ou escabeau. Origine : au mur, au sol."""
    b = Buf()
    if v == 0:
        b.tube([(0, -.16, .2), (.02, -.015, 1.45)], .012, "i_bois", "#a87a4a", n=10, smooth=True)
        for q in range(26):
            x = -.13 + .26 * q / 25
            b.tube([(x * .55, -.165, .24), (x, -.19 - .02 * (q % 2), .012)], .006, "i_paille", "#b8944e", n=4)
        b.box(ID, -.075, .075, -.185, -.145, .2, .27, "i_mat", "#8c2f24")
        F = Frame((.24, -.05, 0))
        b.box(F, -.11, .11, -.03, .0, .02, .26, "i_email", "#5a7a62")
        b.tube([(.24, -.055, .26), (.24, -.02, .78)], .01, "i_email", "#5a7a62", n=8, smooth=True)
    else:
        for s in (-.2, .2):
            b.tube([(s, -.4, 0), (s * .8, -.2, .78)], .016, "i_bois", "#a87a4a", n=6)
            b.tube([(s, -.03, 0), (s * .8, -.18, .78)], .013, "i_bois", "#a87a4a", n=6)
        for q in range(3):
            y, z, w = -.4 + .066 * (q + 1), .26 * (q + 1), .2 - .013 * q
            b.box(ID, -w, w, y - .07, y + .07, z - .02, z, "i_bois", "#b08452")
    return b


def vie_valise():
    m = Meuble()
    m.ph("vintage_suitcase", 0, .12, 0, 0, .95, garde=("suitcase_02",), centre=True)
    return m


def vie_echecs():
    m = Meuble()
    m.ph("chess_set", 0, 0, 0, .25, .72)
    return m


def vie_plaid(v):
    """Plaid jeté, à cheval sur un dossier : origine au milieu, au sommet du dossier, en travers de y."""
    b, col, n, q = Buf(), ("#a8552e", "#48604e")[v], 18, 24
    def f(i, j):
        s, t = -.3 + .6 * i / n + .02 * math.sin(j * .7), -.55 + 1.1 * j / q
        y = math.copysign(min(abs(t), .055) + .02 * max(0., abs(t) - .055), t)
        z = .012 - max(0., abs(t) - .055) + .004 * math.sin(i * 1.4)
        return s, y + .008 * math.sin(i * 1.4 + j * .3), z
    for i in range(n):
        for j in range(q):
            Q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            raie = (i // 3) % 3 == 1 or (j // 4) % 4 == 1
            b.face([f(*c) for c in Q], "i_tissu", shade(col, 1.6) if raie else col, [(.6 * c[0] / n, 1.1 * c[1] / q) for c in Q], smooth=True)
    return b


# ------------------------------------------------------------------ installation
def incline(b, dessine, F, a):
    """Dessine dans un Buf à part, le bascule de a (autour de x) puis le pose en F."""
    t = Buf(b.biseau)
    dessine(t)
    c, s = math.cos(a), math.sin(a)
    noms = {i: n for n, i in t.mats.items()}
    b.v.extend(F.p(x, y * c - z * s, y * s + z * c) for x, y, z in t.v)
    b.uv.extend(t.uv); b.col.extend(t.col); b.sizes.extend(t.sizes); b.smooth.extend(t.smooth)
    b.mat.extend(b.mats.setdefault(noms[i], len(b.mats)) for i in t.mat)


def installe(k):
    """Remplace les meubles de commerces_blender (module k). Rend vrai si les modèles Poly Haven sont là."""
    global K
    K = k
    k.incline = incline
    M = k.MEUBLES
    # versions sans objets posés, reprises par les nouvelles
    k.table_voyance_nue, k.commode_nue, k.plante_nue = k.table_voyance, k.commode, k.plante
    k.chaise_bois_nue, k.armoire_nue, k.baignoire_nue = k.chaise_bois, k.armoire, k.baignoire
    ok = presents()
    if not ok:                                                  # sans assets : les anciens meubles, sous tous les noms demandés par les salles
        for nom, vieux in (("com_caisse_ancienne", "com_caisse"), ("com_socle2", "com_socle1"), ("com_lustre2", "com_lustre1"), ("app_canape2", "app_canape0"), ("app_table1", "app_table"), ("app_table0", "app_table"),
                           ("app_chaise1", "app_chaise"), ("app_chevet1", "app_chevet"), ("app_armoire1", "app_armoire"), *((f"app_fauteuil{q}", "app_fauteuil") for q in range(4))):
            M[nom] = M[vieux]
    else:
        k.coussin, k.rond, k.bougie, k.chapeau = coussin, rond, bougie, chapeau
        N = {"com_comptoir": comptoir, "com_comptoir_clair": lambda: comptoir(True), "com_caisse": caisse, "com_caisse_ancienne": caisse_ancienne, "com_tabouret": tabouret, "com_lampe": suspension,
             "com_lampe_creme": lambda: suspension(.7, "#e4d9bc"), "com_ventilateur": ventilateur, "com_miroir": miroir_psyche, "com_banc": banc, "com_platine": platine, "com_piano": piano,
             "com_etabli_fleurs": etabli_fleurs, "com_table_voyance": table_voyance, "com_horloge": horloge, "com_miroir_dore": miroir_dore, "com_bureau": bureau, "app_buffet": buffet,
             "app_table_basse": table_basse, "app_cuisine": cuisine, "app_chaise": lambda: chaise(0), "app_chaise1": lambda: chaise(1), "app_chevet": chevet, "app_chevet1": lambda: chevet(1),
             "app_armoire": armoire, "app_armoire1": lambda: armoire(1), "app_cheminee": cheminee, "app_lampadaire": lampadaire, "app_plafonnier": plafonnier, "app_baignoire": baignoire}
        for nom, f, n in (("com_arriere_bar", arriere_bar, 3), ("com_rayon_chapeaux", rayon_chapeaux, 3), ("com_table_chapeaux", table_chapeaux, 2), ("com_tableau", tableau, 8), ("com_socle", socle, 3),
                          ("com_pochettes", mur_pochettes, 3), ("com_bac_vinyles", bac_vinyles, 3), ("com_vitrine_gateaux", vitrine_gateaux, 2), ("com_gradins_fleurs", gradins_fleurs, 3),
                          ("com_rayon_curiosites", rayon_curiosites, 3), ("com_mur_masques", mur_masques, 3), ("com_mur_livres", mur_livres, 4), ("com_table_livres", table_livres, 2), ("com_commode", commode, 3), ("com_lustre", lustre, 3),
                          ("com_vaisselier", vaisselier, 2), ("app_canape", canape, 3), ("app_fauteuil", fauteuil, 4), ("app_tapis", tapis, 2), ("app_bibliotheque", bibliotheque, 2),
                          ("app_table", table_repas, 2), ("app_lit", lit, 2), ("app_rideaux", rideaux, 2)):
            N.update({f"{nom}{v}": (lambda v=v, f=f: f(v)) for v in range(n)})
        N.update({f"com_podium{g}": (lambda g=g: podium(g)) for g in k.GENRES})
        M.pop("app_table", None), M.pop("app_fauteuil", None)
        M.update(N)
        M.update({"vie_valise": vie_valise, "vie_echecs": vie_echecs})
    M["com_gueridon"], M["com_chaise"] = gueridon, chaise_bistrot
    for nom, f, n in (("vie_tasse", vie_tasse, 3), ("vie_journal", vie_journal, 2), ("vie_papiers", vie_papiers, 2), ("vie_cartons", vie_cartons, 3), ("vie_manteau", vie_manteau, 3), ("vie_balai", vie_balai, 2), ("vie_plaid", vie_plaid, 2)):
        M.update({f"{nom}{v}": (lambda v=v, f=f: f(v)) for v in range(n)})
    k.SOLIDES += ("com_gueridon", "com_chaise", "vie_cartons", "vie_valise")
    return ok
