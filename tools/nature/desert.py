"""Grès du désert (Blender), commun aux zones de roche rouge : grande arche, blocs éboulés, dalles, cheminées à chapeau,
gravier et rides de sable. Les plantes sont dans desert_plantes.py ; les tailles, dans monde/commun/nature_modeles.json.

Un rocher est un volume (distance signée sur une grille, en mètres) : une forme simple, creusée par ses bancs horizontaux, ses
fissures verticales et ses écailles, puis changée en maillage (OpenVDB, livré avec Blender). Les couleurs suivent les mêmes
bancs que le relief : un banc tendre est à la fois en creux et plus sombre. Chargé par modeles.py ; graine fixe par nom.
"""
import hashlib
import json
import math
import tempfile
from functools import wraps
from pathlib import Path

import numpy as np

from modeles import M, lin, rngd

TAU = 2 * math.pi


def srgb(h):
    c = np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def mel(a, b, w):
    w = np.asarray(w)[..., None]
    return a * (1 - w) + b * w


def pas_doux(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ bruits sur une grille régulière (produit des trois axes)
def poids(axe, ech):
    """Poids B-spline cubique de chaque point de l'axe sur les nœuds d'un réseau de pas « ech »."""
    t = (axe - axe[0]) / ech
    n = int(t[-1]) + 4
    W = np.zeros((len(axe), n), np.float32)
    i = t.astype(int)
    f = t - i
    r = np.arange(len(axe))
    for k, w in enumerate(((1 - f) ** 3, 3 * f ** 3 - 6 * f ** 2 + 4, -3 * f ** 3 + 3 * f ** 2 + 3 * f + 1, f ** 3)):
        W[r, i + k] = w / 6
    return W


def bruit(axes, ech, rng):
    """Bruit lisse d'écart type voisin de 1 ; ech : taille des bosses (m), une valeur ou (x, y, z)."""
    ech = (ech,) * 3 if np.isscalar(ech) else ech
    Wx, Wy, Wz = (poids(a, e) for a, e in zip(axes, ech))
    R = rng.normal(0, 1, (Wx.shape[1], Wy.shape[1], Wz.shape[1])).astype(np.float32)
    R = np.tensordot(Wx, R, (1, 0))
    R = np.tensordot(R, Wy, (1, 1))                       # x, z, y
    R = np.tensordot(R, Wz, (1, 1))                       # x, y, z
    return R * 3.0


def union(a, b, k):
    """Union adoucie sur k mètres."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


# ------------------------------------------------------------------ bancs
class Bancs:
    """Pile de bancs horizontaux : « creux » (m, positif : en retrait) et couleur selon la hauteur."""

    def __init__(s, z0, z1, rng, tendre_sous=None, teintes=None, epais=(0.9, 3.4)):
        teintes = teintes or TEINTES
        z, L = z0, []
        while z < z1:
            tendre = tendre_sous is not None and z < tendre_sous
            e = rng.uniform(0.22, 0.75) if tendre else rng.uniform(*epais)
            L.append((z, e, rng.uniform(0.0, 0.24 if tendre else 0.13), rng.integers(len(teintes)), rng.uniform(0.82, 1.15), tendre))
            z += e
        zs, cr, co = [], [], []
        for z, e, r, t, k, tendre in L:                            # chaque banc : arête du haut vive, ventre bombé, joint creusé dessous
            j = min(0.10, e * 0.16)
            jr = r + rng.uniform(0.08, 0.20 if tendre else 0.32)
            for f, v in ((0.0, jr), (j / e, jr * 0.9), (0.24, r + 0.05), (0.55, r - 0.03), (0.84, r + 0.01), (0.97, r + 0.10)):
                zs.append(z + f * e)
                cr.append(v)
                co.append(teintes[t] * k * (0.72 if f < 0.1 else 1.0))
        s.z, s.cr, s.co = np.array(zs), np.array(cr), np.array(co)
        n = max(8, int((z1 - z0) / 0.045))                 # fines lamines de couleur à l'intérieur des bancs
        s.lz = np.linspace(z0, z1, n)
        lam = rng.normal(0, 1, n)
        s.lam = np.convolve(lam, (0.25, 0.5, 0.25), "same")

    def creux(s, z):
        return np.interp(z, s.z, s.cr).astype(np.float32)

    def couleur(s, z):
        c = np.stack([np.interp(z, s.z, s.co[:, k]) for k in range(3)], -1)
        return c * np.clip(1 + 0.10 * np.interp(z, s.lz, s.lam), 0.7, 1.3)[..., None]


TEINTES = [srgb("B8663A"), srgb("B26038"), srgb("BA6E40"), srgb("AC5A34"), srgb("BA6A3C"), srgb("C07848")]
VERNIS = srgb("4A281C")
PALE = srgb("CC9466")
POUSSIERE = srgb("C07440")


# ------------------------------------------------------------------ volume -> maillage peint
def moyenne(D, n):
    """Moyenne glissante de D sur (2n+1) cases, axe par axe."""
    for ax in range(3):
        P = np.pad(D, [(n + 1, n) if a == ax else (0, 0) for a in range(3)], "edge")
        S = np.cumsum(P, axis=ax, dtype=np.float64)
        haut = np.take(S, range(2 * n + 1, S.shape[ax]), axis=ax)
        bas = np.take(S, range(0, S.shape[ax] - 2 * n - 1), axis=ax)
        D = ((haut - bas) / (2 * n + 1)).astype(np.float32)
    return D


def lire(D, axes, P):
    """Valeur trilinéaire de la grille aux points P."""
    q = [np.clip((P[:, k] - axes[k][0]) / (axes[k][1] - axes[k][0]), 0, len(axes[k]) - 1.001) for k in range(3)]
    i = [a.astype(int) for a in q]
    f = [a - b for a, b in zip(q, i)]
    r = 0.0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (f[0] if a else 1 - f[0]) * (f[1] if b else 1 - f[1]) * (f[2] if c else 1 - f[2])
                r = r + w * D[i[0] + a, i[1] + b, i[2] + c]
    return r


def mailler(D, axes, adapt=0.0):
    """(sommets, faces, normales) de la surface D = 0 ; adapt : fusion des faces presque planes (0 à 1)."""
    import openvdb as vdb
    pas = float(axes[0][1] - axes[0][0])
    g = vdb.FloatGrid(4 * pas)
    g.copyFromArray(np.clip(D, -4 * pas, 4 * pas))
    g.transform = vdb.createLinearTransform(pas)
    P, T, Q = g.convertToPolygons(isovalue=0.0, adaptivity=adapt)
    P = P + np.array([a[0] for a in axes])
    # l'ordre d'OpenVDB tourne déjà les faces vers le dehors ; retourné, Unreal montrait l'intérieur des roches (Blender montre les deux côtés)
    F = [tuple(int(i) for i in q) for q in Q] + [tuple(int(i) for i in t) for t in T]
    e = pas * 0.75
    N = np.stack([lire(D, axes, P + d) - lire(D, axes, P - d) for d in np.eye(3) * e], -1)
    N /= np.linalg.norm(N, axis=1)[:, None] + 1e-9
    return P, F, N


def garder_principal(P, F, N):
    """Ôte les éclats détachés : on ne garde que le plus gros morceau."""
    n = len(P)
    r = np.arange(n)
    A = np.array([(f[0], f[i]) for f in F for i in range(1, len(f))])
    while True:
        m = np.minimum(r[A[:, 0]], r[A[:, 1]])
        s = r.copy()
        np.minimum.at(s, A[:, 0], m)
        np.minimum.at(s, A[:, 1], m)
        s = s[s]
        if (s == r).all():
            break
        r = s
    v, c = np.unique(r, return_counts=True)
    g = r == v[c.argmax()]
    if g.all():
        return P, F, N
    k = np.cumsum(g) - 1
    return P[g], [tuple(int(k[i]) for i in f) for f in F if g[f[0]]], N[g]


def peindre(P, N, z_, bancs, creux, rng, pied=1.6, vernis=1.0, haut=None):
    """Bancs, vernis du désert en coulures sur les parois, dessus délavés, joints sombres, poussière rouge au pied."""
    ph = rng.uniform(0, TAU, 8)

    def onde(a, f, k):
        return np.sin(a * f + ph[k]) * 0.5 + np.sin(a * f * 2.3 + ph[k + 1] + 1.7 * np.sin(a * f * 0.31 + ph[k + 2])) * 0.5

    C = bancs.couleur(z_)
    x, y, z = P.T
    t = x * 1.0 + y * 0.83                                # abscisse le long des parois : les coulures descendent droit
    taches = onde(x * 0.7 - y, 0.31, 0) * onde(z + x * 0.2, 0.27, 3)
    C = C * (1 + 0.13 * taches)[:, None]
    paroi = pas_doux(0.55, 0.15, np.abs(N[:, 2]))
    coul = pas_doux(0.05, 0.85, onde(t, 1.35, 1) + 0.55 * onde(t, 4.7, 4) + 0.35 * onde(z * 0.35 + t * 0.2, 0.9, 2) - 0.12)
    C = mel(C, VERNIS * np.ones(3), np.clip(coul * paroi * 0.78 * vernis, 0, 1))
    fin = pas_doux(0.35, 1.0, onde(t, 11.0, 0) * 0.6 + onde(t, 3.1, 3) * 0.6 + onde(z * 0.5, 1.1, 1) * 0.3)
    C = mel(C, VERNIS * 0.7 * np.ones(3), fin * paroi * 0.45 * vernis)
    dessus = pas_doux(0.45, 0.95, N[:, 2])
    C = mel(C, PALE * np.ones(3), dessus * 0.42)
    dessous = pas_doux(-0.25, -0.85, N[:, 2])             # sous la voûte : roche fraîche, plus orangée et plus claire
    C = mel(C, srgb("C87C48") * np.ones(3), dessous * 0.45)
    C = C * np.clip(1 - 1.0 * creux, 0.45, 1.22)[:, None]
    if pied:
        w = pas_doux(pied, 0.0, z + 0.25 * taches) * 0.7
        C = mel(C, POUSSIERE * np.ones(3) * 0.92, w)
    gris = (C @ np.array((0.2126, 0.7152, 0.0722)))[:, None]
    return np.clip(gris + (C - gris) * 0.80, 0.004, 0.95)            # grès terni par la poussière : l'orangé pur fait plastique


def en_modele(P, F, C, plat=False):
    x = M()
    x.v.append(P)
    x.c.append(C)
    x.f = F
    x.m = [0] * len(F)
    x.uv = np.zeros((sum(len(f) for f in F), 2)).tolist()
    x.n = len(P)
    return x


def garde(f):
    """Un rocher déjà calculé avec ce même code et cette même fiche est relu (dossier temporaire) au lieu d'être refait."""
    @wraps(f)
    def g(nom, p, rng, loin=False):
        cle = hashlib.sha1(Path(__file__).read_bytes() + json.dumps([nom, p, loin], sort_keys=True).encode()).hexdigest()[:20]
        fichier = Path(tempfile.gettempdir()) / "citygame_gres" / (cle + ".npz")
        if fichier.exists():
            z = np.load(fichier)
            L = np.split(z["i"], np.cumsum(z["n"])[:-1])
            return en_modele(z["P"], [tuple(q.tolist()) for q in L], z["C"])
        x = f(nom, p, rng, loin)
        fichier.parent.mkdir(exist_ok=True)
        np.savez(fichier, P=x.v[0], C=x.c[0], i=np.concatenate([np.asarray(q, np.int32) for q in x.f]), n=np.array([len(q) for q in x.f], np.int32))
        return x
    return g


# ------------------------------------------------------------------ la grande arche
def spline(K, n):
    """Courbe de Catmull-Rom par les points K (toutes colonnes interpolées)."""
    K = np.asarray(K, float)
    t = np.linspace(0, len(K) - 1.0001, n)
    i = t.astype(int)
    f = (t - i)[:, None]
    g = lambda j: K[np.clip(j, 0, len(K) - 1)]
    a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
    return 0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f ** 2 + (3 * b - a - 3 * c + d) * f ** 3)


# x le long de la portée, z ; demi-épaisseur dans le plan, demi-épaisseur en travers, décalage en travers
ARCHE = [(-31.0, -7.0, 9.5, 7.6, 0.6), (-29.8, 0.0, 8.0, 6.4, 0.5), (-28.6, 6.0, 7.0, 5.4, 0.3), (-26.6, 12.5, 6.0, 4.6, 0.0), (-22.6, 19.0, 5.0, 4.0, -0.4),
         (-15.0, 24.2, 3.9, 3.5, -0.7), (-5.0, 26.7, 2.9, 3.0, -0.6), (5.0, 26.8, 2.45, 2.7, -0.2), (14.0, 24.6, 2.8, 2.9, 0.3), (21.0, 19.6, 3.7, 3.4, 0.7),
         (25.4, 12.6, 4.6, 4.1, 0.8), (27.2, 5.5, 5.6, 4.9, 0.8), (28.4, 0.0, 7.0, 6.0, 0.8), (29.4, -7.0, 8.6, 7.4, 0.8)]


@garde
def gres_arche(nom, p, rng, loin=False):
    """Arche de 45 m de portée et 30 m de haut : reste d'une lame de roche, piliers en bancs, voûte amincie."""
    pas = p["pas"] * (3.2 if loin else 1.0)
    ex, ez = p["portee"] / 45.0, p["haut"] / 30.0
    ax = np.arange(-58, 47, pas, dtype=np.float32)
    ay = np.arange(-13, 13, pas, dtype=np.float32)
    az = np.arange(-6.5, 31.5 * ez + 1, pas, dtype=np.float32)
    axes = (ax, ay, az)
    S = spline(ARCHE, 260) * (ex, ez, 1, 1, 1)
    X, Z = np.meshgrid(ax, az, indexing="ij")
    d2 = np.full(X.shape, 1e9, np.float32)
    idx = np.zeros(X.shape, int)
    for i, s in enumerate(S):
        e = ((X - s[0]) ** 2 + (Z - s[1]) ** 2) / s[2] ** 2
        m = e < d2
        d2[m], idx[m] = e[m], i
    r = np.sqrt(d2)                                       # distance dans le plan, en demi-épaisseurs
    a, b, dec = S[idx, 2], S[idx, 3], S[idx, 4]
    Y = ay[None, :, None]
    q = np.abs(Y - dec[:, None, :]) / b[:, None, :]
    n = 2.9
    D = ((np.abs(r)[:, None, :] ** n + q ** n) ** (1 / n) - 1) * np.minimum(a, b)[:, None, :]
    D = D.astype(np.float32)
    # la lame d'origine se prolonge au-delà du pilier ouest : un mur en gradins, puis des moignons
    X3, Z3 = ax[:, None, None], az[None, None, :]
    crete = np.interp(ax, (-58, -54, -51, -47, -44, -40.5, -37, -32), (-3, 1.0, 3.6, 4.6, 8.2, 9.4, 13.5, 17.0))[:, None, None] * ez
    ep = np.interp(ax, (-58, -50, -40, -32), (2.2, 3.4, 4.3, 5.0))[:, None, None]
    mur = np.maximum(np.maximum(np.abs(Y - 0.6) - ep * (1 - 0.018 * np.clip(Z3, 0, 30)), Z3 - crete), X3 + 27.0)
    D = union(D, mur.astype(np.float32), 1.6)
    # socles : la roche s'évase en gradins bas autour des deux pieds
    large, moyen = bruit(axes, (4.5, 4.5, 30.0), rng), bruit(axes, (1.5, 1.5, 20.0), rng)
    for cx, rx, ry, h in ((-31.5, 15.5, 10.5, 2.3), (-34.0, 20.0, 12.0, 0.9), (29.0, 12.5, 9.8, 2.6), (30.5, 15.0, 11.6, 1.1)):
        e = (np.sqrt(((X3 - cx) / rx) ** 2 + ((Y - 0.6) / ry) ** 2) - 1) * ry + 1.5 * large + 0.6 * moyen
        D = union(D, np.maximum(e, Z3 - h - 0.35 * large).astype(np.float32), 0.7)
    # grandes irrégularités, puis bosses
    D += 0.62 * bruit(axes, (7.5, 6.0, 9.0), rng) + 0.22 * bruit(axes, (2.6, 2.6, 2.2), rng)
    # écailles : de larges coups de cuillère laissés par la roche tombée, surtout sous la voûte et sur les flancs
    defaut = bruit(axes, 1.5, rng)
    for k in range(30):
        s = S[rng.integers(20, 240)]
        u = rng.uniform(0, TAU)
        c = np.array((s[0] + s[2] * math.cos(u) * 0.95, s[4] + rng.choice((-1, 1)) * s[3] * rng.uniform(0.5, 1.0), s[1] + s[2] * math.sin(u) * 0.95))
        ray = np.array((rng.uniform(2.2, 5.5), rng.uniform(1.0, 2.2), rng.uniform(1.8, 4.2)))
        prof = rng.uniform(0.30, 0.85)
        sl = [slice(*np.clip(np.searchsorted(A, (c[j] - ray[j] * 1.3, c[j] + ray[j] * 1.3)), 0, len(A))) for j, A in enumerate(axes)]
        g = np.meshgrid(*[A[t] for A, t in zip(axes, sl)], indexing="ij")
        e = np.sqrt(sum(((g[j] - c[j]) / ray[j]) ** 2 for j in range(3)))
        e = e + 0.13 * defaut[tuple(sl)]
        net = pas_doux(-0.7, 0.55, (g[2] - c[2]) / ray[2])       # la cassure est franche en haut, elle se perd en bas
        D[tuple(sl)] += (prof * (net * pas_doux(1.0, 0.86, e) + (1 - net) * pas_doux(1.0, 0.1, e))).astype(np.float32)
    # bancs : la hauteur est un peu gauchie pour que les joints ondulent
    bancs = Bancs(-9, 34 * ez, rngd(nom + "bancs"), tendre_sous=4.2)
    gauchi = 0.32 * bruit(axes, (14.0, 14.0, 12.0), rngd(nom + "gauchi"))
    zb = Z3 + gauchi + 0.022 * X3
    use = 1 + 0.45 * bruit(axes, (3.2, 3.2, 1.6), rng)     # un même banc est tantôt net, tantôt effacé
    D += bancs.creux(zb) * np.clip(use, 0.1, 1.9) * np.interp(Z3, (0.0, 3.0, 6.0), (0.35, 0.55, 1.0))      # au pied, des gradins trapus, pas des lames
    # fissures verticales : quelques plans, ouverts par endroits
    sinue = bruit(axes, (4.0, 4.0, 3.0), rng)
    for k in range(11):
        x0 = rng.uniform(-52, 38)
        an = rng.normal(0, 0.6) if k % 3 else rng.normal(1.45, 0.12)
        pl = (X3 - x0) * math.cos(an) + Y * math.sin(an) + Z3 * rng.normal(0, 0.08)
        pl = pl + 0.42 * sinue + 0.10 * defaut
        zc, zh = rng.uniform(0, 24), rng.uniform(4, 11)
        ouvert = np.clip(use - 0.25, 0, 1.2) * pas_doux(zh, zh * 0.4, np.abs(Z3 - zc + 2 * sinue))
        D += (rng.uniform(0.2, 0.6) * np.exp(-(pl / rng.uniform(0.09, 0.2)) ** 2) * ouvert).astype(np.float32)
    alveoles = np.clip(bruit(axes, (0.95, 0.95, 0.7), rng) - 1.15, 0, 1.2) * np.clip(bruit(axes, (6.0, 6.0, 3.0), rng) - 0.1, 0, 1)
    D += 0.42 * alveoles                                    # nids creusés par le vent, par plages
    D += 0.075 * bruit(axes, (0.8, 0.8, 0.42), rng) + 0.02 * bruit(axes, (0.9, 0.9, 0.34), rng)
    P, F, N = garder_principal(*mailler(D, axes, 0.0 if loin else 0.02))
    flou = moyenne(D, max(1, int(0.7 / pas)))
    creux = (lire(D, axes, P) - lire(flou, axes, P)) / 0.5   # > 0 : arête ; < 0 : creux
    z_ = P[:, 2] + lire(gauchi, axes, P) + 0.022 * P[:, 0]
    C = peindre(P, N, z_, bancs, np.clip(creux, -0.35, 0.8), rngd(nom + "peint"))
    return en_modele(P, F, C)


# ------------------------------------------------------------------ blocs, dalles, cheminées
def grille(lo, hi, pas):
    return tuple(np.arange(a, b + pas, pas, dtype=np.float32) for a, b in zip(lo, hi))


def finir(nom, D, axes, bancs, gauchi, ax_banc, rng, pied, vernis, adapt=0.03):
    P, F, N = garder_principal(*mailler(D, axes, adapt))
    pas = float(axes[0][1] - axes[0][0])
    flou = moyenne(D, 4)
    creux = (lire(D, axes, P) - lire(flou, axes, P)) / (4 * pas)
    z_ = P @ ax_banc + lire(gauchi, axes, P)
    return en_modele(P, F, peindre(P, N, z_, bancs, np.clip(creux, -0.35, 0.8), rng, pied, vernis))


@garde
def gres_bloc(nom, p, rng, loin=False):
    """Bloc tombé : parallélépipède cassé par des plans, bancs penchés comme il est tombé."""
    T = np.array(p["taille"], float)
    pas = float(T.max()) / 62
    axes = grille(-T * (0.66, 0.66, 0.42), T * (0.70, 0.70, 1.20), pas)
    G = np.meshgrid(*axes, indexing="ij")
    X = np.stack(G, -1)
    c = np.array((0, 0, T[2] * 0.30))
    D = np.full(G[0].shape, -1e9, np.float32)
    pl = [(np.eye(3)[k] * s, T[k] / 2) for k in range(3) for s in (-1, 1)]
    for k in range(13):                                    # pans cassés, surtout sur les arêtes du haut
        n = rng.normal(0, 1, 3) * (1, 1, 0.8)
        pl.append((n, None))
    for n, d in pl:
        n = n + rng.normal(0, 0.12, 3)
        n = n / np.linalg.norm(n)
        d = d if d is not None else float(np.abs(n) @ (T / 2)) * rng.uniform(0.68, 0.86)
        D = np.maximum(D, (X - c) @ n - d)
    m = float(T.min())
    D = D + 0.045 * m * bruit(axes, m * 0.75, rng) + 0.018 * m * bruit(axes, m * 0.25, rng)
    ab = np.array((rng.normal(0, 0.3), rng.normal(0, 0.3), 1.0))
    ab /= np.linalg.norm(ab)
    gauchi = 0.05 * m * bruit(axes, m * 0.8, rng)
    bancs = Bancs(-3 * m, 4 * m, rngd(nom + "bancs"), epais=(0.08 * m, 0.30 * m))
    use = np.clip(1 + 0.6 * bruit(axes, m * 0.5, rng), 0, 2)
    D = D + bancs.creux(X @ ab + gauchi) * use * min(0.42, 0.16 * m)
    f = X @ np.array((math.cos(1.1), math.sin(1.1), 0.15)) - 0.12 * T[0] + 0.05 * m * bruit(axes, m * 0.5, rng)
    D = D + 0.09 * m * np.exp(-(f / (0.022 * m + pas * 0.5)) ** 2) * np.clip(use, 0, 1.3)
    D = D + 0.010 * m * bruit(axes, m * 0.10, rng)
    return finir(nom, D.astype(np.float32), axes, bancs, gauchi, ab, rngd(nom + "peint"), 0.22 * T[2], 0.45)


@garde
def gres_dalle(nom, p, rng, loin=False):
    """Dalle affleurante : plaque cassée en polygone, fendue en deux ou trois morceaux décalés, bancs minces sur la tranche."""
    T = np.array(p["taille"], float)
    pas = float(T.max()) / 105
    axes = grille((-T[0] * 0.60, -T[1] * 0.62, -0.45), (T[0] * 0.60, T[1] * 0.62, T[2] * 1.5 + 0.2), pas)
    x, y, z = axes[0][:, None, None], axes[1][None, :, None], axes[2][None, None, :]
    b1, b2 = bruit(axes, (1.3, 1.3, 4.0), rng), bruit(axes, (0.42, 0.42, 1.2), rng)
    n = 8
    al = np.arange(n) / n * TAU + rng.normal(0, 0.16, n)
    bord = np.full((len(axes[0]), len(axes[1]), 1), -1e9)
    for a_ in al:
        d = 1 / math.hypot(math.cos(a_) / (T[0] / 2), math.sin(a_) / (T[1] / 2)) * rng.uniform(0.80, 1.0)
        bord = np.maximum(bord, x * math.cos(a_) + y * math.sin(a_) - d)
    # fentes : chaque côté d'une fente est un peu plus haut ou plus bas et penché à sa façon
    haut = T[2] * (0.72 + 0.10 * b1) + x * rng.normal(0, 0.035) + y * rng.normal(0, 0.035)
    fentes = 0.0
    for k in range(3):
        an, o = rng.uniform(0, math.pi), rng.uniform(-0.28, 0.28) * T[1]
        f = x * math.cos(an) + y * math.sin(an) - o + 0.16 * b1 + 0.05 * b2
        haut = haut + np.where(f > 0, 1, 0) * rng.choice((-1, 1)) * rng.uniform(0.08, 0.30) * T[2]
        fentes = fentes + 0.22 * T[2] * np.exp(-(f / 0.06) ** 2)
    gradin = np.interp(bord + 0.12 * b1, (-0.30 * T[1], -0.27 * T[1], -0.10 * T[1], -0.08 * T[1]), (0.0, 0.10, 0.12, 0.24)) * T[2]
    D = np.maximum(bord + 0.10 * b1 + 0.05 * b2, z - haut + gradin + 0.02 * b2) + fentes
    gauchi = 0.02 * b1
    bancs = Bancs(-2, 3, rngd(nom + "bancs"), epais=(0.16, 0.42))      # peu de bancs, peu creusés : plus minces, la tranche s'effilochait en copeaux
    D = D + bancs.creux(z + gauchi) * 0.15 + 0.012 * bruit(axes, 0.16, rng)
    return finir(nom, D.astype(np.float32), axes, bancs, gauchi, np.array((0, 0, 1.0)), rngd(nom + "peint"), 0.10, 0.1, 0.05)


@garde
def gres_cheminee(nom, p, rng, loin=False):
    """Cheminée de fée : colonne de bancs inégaux, coiffée d'un bloc plus dur ; « tirage » : une autre du même genre."""
    rng = rngd("%s%d" % (nom, p.get("tirage", 0)))
    H, R = p["haut"], p["r"]
    k = p["chapeau"]
    pas = H / 110
    L = R * max(k, 1.6) + 0.9
    axes = grille((-L, -L, -1.2), (L, L, H + 0.8), pas)
    x, y, z = axes[0][:, None, None], axes[1][None, :, None], axes[2][None, None, :]
    zc = H * 0.86
    zz = np.linspace(-1.5, H + 1, 60)
    prof = np.interp(zz, (-1.5, 0, H * 0.10, H * 0.3, H * 0.55, H * 0.78, zc - 0.15, zc + 0.12, H * 0.94, H, H + 1),
                     (2.1, 1.75, 1.25, 1.05, 0.92, 0.80, 0.72, k * 0.92, k, k * 0.72, -1.0)) * R
    prof = prof + np.interp(zz, np.linspace(-1.5, H + 1, 16), rng.normal(0, 0.09, 16)) * R
    dx = np.interp(axes[2], np.linspace(-1.5, H + 1, 6), np.cumsum(rng.normal(0, 0.10, 6)) * R)[None, None, :]
    dy = np.interp(axes[2], np.linspace(-1.5, H + 1, 6), np.cumsum(rng.normal(0, 0.10, 6)) * R)[None, None, :]
    n = 2.6
    an = rng.uniform(0, 1.5)
    u, v = (x - dx) * math.cos(an) + (y - dy) * math.sin(an), -(x - dx) * math.sin(an) + (y - dy) * math.cos(an)
    D = (np.abs(u) ** n + np.abs(v * 1.18) ** n) ** (1 / n) - np.interp(axes[2], zz, prof)[None, None, :]
    D = np.maximum(D * 0.8, z - H + 0.2)
    D = D + 0.13 * R * bruit(axes, (R * 1.1, R * 1.1, R * 1.3), rng) + 0.045 * R * bruit(axes, R * 0.36, rng)
    gauchi = 0.08 * R * bruit(axes, R * 1.6, rng)
    bancs = Bancs(-3, H + 2, rngd(nom + "bancs"), tendre_sous=zc, epais=(1.0, 1.6))
    D = D + bancs.creux(z + gauchi) * np.clip(0.55 + 0.6 * bruit(axes, (R, R, R * 0.5), rng), 0.0, 1.3)
    for i in range(5):                                     # le chapeau est un bloc cassé, pas un disque
        a_ = rng.uniform(0, TAU)
        D = np.where(z > zc - 0.1, np.maximum(D, (x - dx) * math.cos(a_) + (y - dy) * math.sin(a_) + (z - H) * rng.uniform(0, 0.4) - R * k * rng.uniform(0.62, 0.9)), D)
    for i in range(3):
        a_ = rng.uniform(0, math.pi)
        D = D + 0.14 * np.exp(-((x * math.cos(a_) + y * math.sin(a_) + gauchi) / 0.09) ** 2)
    return finir(nom, D.astype(np.float32), axes, bancs, gauchi, np.array((0, 0, 1.0)), rngd(nom + "peint"), 0.9, 0.6)


# ------------------------------------------------------------------ menus débris
def gravier_rouge(nom, p, rng, loin=False):
    """Cailloux et éclats de grès épars, à demi enfouis."""
    x = M()
    T = [srgb(c) for c in ("8E5238", "A05C3A", "B06C46", "7E5A48", "B88A66")]
    for i in range(p["n"]):
        r, a = p["r"] * abs(rng.normal(0, 0.55)), rng.uniform(0, TAU)
        t = min(0.09, 0.011 * math.exp(rng.exponential(0.60)))
        n = 7
        al = np.arange(n) / n * TAU + rng.normal(0, 0.18, n)
        k = rng.uniform(0.7, 1.2, n)
        el, ap = rng.uniform(0.55, 1.0), rng.uniform(0.28, 0.6)
        o = np.array((r * math.cos(a), r * math.sin(a), 0))
        ro = rng.uniform(0, TAU)
        B = np.stack([np.cos(al) * k, np.sin(al) * k * el, np.zeros(n)], 1) * t
        B = np.stack([B[:, 0] * math.cos(ro) - B[:, 1] * math.sin(ro), B[:, 0] * math.sin(ro) + B[:, 1] * math.cos(ro), B[:, 2]], 1)
        H = B * 0.68 + (0, 0, t * ap) + rng.normal(0, t * 0.05, B.shape)
        V = np.concatenate([o + B - (0, 0, t * 0.3), o + H, [o + H.mean(0) + (0, 0, t * 0.06)]])
        F = [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n)] + [(n + j, n + (j + 1) % n, 2 * n) for j in range(n)]
        c = T[rng.integers(5)] * rng.uniform(0.75, 1.15)
        x.ajoute(V, F, np.concatenate([np.tile(c * 0.7, (n, 1)), np.tile(c, (n + 1, 1))]), 0)
    return x


def sable_rides(nom, p, rng, loin=False):
    """Plaque de sable soufflé, ridée par le vent d'ouest, qui se perd dans le sol par ses bords."""
    L, l = p["taille"]
    nx, ny = int(L / 0.035), int(l / 0.11)
    X, Y = np.meshgrid(np.linspace(-L / 2, L / 2, nx), np.linspace(-l / 2, l / 2, ny), indexing="ij")
    A = np.arctan2(Y / l, X / L)
    ph = rng.uniform(0, TAU, 6)
    bord = 0.86 + 0.07 * np.sin(2 * A + ph[0]) + 0.06 * np.sin(3 * A + ph[1]) + 0.03 * np.sin(5 * A + ph[2])
    r = np.hypot(X / (L / 2), Y / (l / 2)) / bord
    w = X + 0.09 * np.sin(Y * 2.1 + ph[3]) + 0.05 * np.sin(Y * 5.3 + X * 1.1 + ph[4])
    f = (w / 0.115) % 1.0                                  # face au vent longue, face abritée courte
    ride = np.where(f < 0.68, f / 0.68, (1 - f) / 0.32)
    env = pas_doux(1.0, 0.45, r)
    Z = -0.05 + 0.085 * env + 0.018 * ride * pas_doux(1.0, 0.7, r)
    C = np.ones(X.shape + (3,)) * np.array((0.42, 0.190, 0.080)) * (0.88 + 0.20 * ride)[..., None]
    I = np.arange(nx * ny).reshape(nx, ny)
    garde = r[:-1, :-1] < 1.04
    F = [(int(I[i, j]), int(I[i + 1, j]), int(I[i + 1, j + 1]), int(I[i, j + 1])) for i, j in np.argwhere(garde)]
    x = M()
    V = np.stack([X, Y, Z], -1).reshape(-1, 3)
    util = np.zeros(len(V), bool)
    util[np.unique(np.array(F))] = True
    k = np.cumsum(util) - 1
    x.ajoute(V[util], [tuple(int(k[i]) for i in q) for q in F], C.reshape(-1, 3)[util], 0)
    return x


FABRIQUES = {"gres_arche": (gres_arche, ["roche"]), "gres_bloc": (gres_bloc, ["roche"]), "gres_dalle": (gres_dalle, ["roche"]),
             "gres_cheminee": (gres_cheminee, ["roche"]), "gravier_rouge": (gravier_rouge, ["terre"]), "sable_rides": (sable_rides, ["sable"])}
AVEC_LOIN = set()
