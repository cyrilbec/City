"""Assemblage d'un maillage de bête : morceaux avec poids et UV, tubes, plumes, peau sculptée (bayou_anatomie.Sculpture, sans la modifier)."""
import math
import sys

import numpy as np

import commun as C

sys.path.insert(0, str(C.RACINE / "tools"))
from bayou_anatomie import Sculpture, courbe      # noqa: E402  (lecture seule)

HAUT_ATLAS = .25          # bas de la texture : bande des plumes, yeux (v < HAUT_ATLAS) ; le reste : surfaces dépliées


class Maillage:
    def __init__(self, sq):
        self.sq = sq
        self.V, self.F, self.W, self.part, self.uv = [], [], [], [], []
        self.n = 0
        self.parts = []

    def num(self, part):
        if part not in self.parts:
            self.parts.append(part)
        return self.parts.index(part)

    def ajoute(self, part, V, F, poids, uv=None):
        """poids : nom d'os, ou tableau (nv, nb). uv : (nv, 2) dans la bande d'atlas, ou None (surface à déplier)."""
        V = np.asarray(V, float)
        nv = len(V)
        if isinstance(poids, str):
            W = np.zeros((nv, len(self.sq)), np.float32)
            W[:, self.sq.i[poids]] = 1
        else:
            W = np.asarray(poids, np.float32)
        self.V.append(V)
        self.W.append(W)
        ip = self.num(part)
        self.part.append(np.full(nv, ip))
        for f in F:
            self.F.append(tuple(self.n + int(i) for i in f))
            self.uv.append(None if uv is None else [tuple(uv[int(i)]) for i in f])
        self.n += nv

    def tableaux(self):
        return np.concatenate(self.V), self.F, np.concatenate(self.W), np.concatenate(self.part), self.uv


# ------------------------------------------------------------------ tubes
def tube(P, rl, rh=None, cotes=10, haut=(0, 0, 1), n=None, bouts=(True, True), ecrase_bas=1.):
    """Tube lissé le long de P ; rl, rh : demi-largeur et demi-hauteur par point. -> (V, F, f) ; f : fraction le long du tube par sommet."""
    P = np.asarray(P, float)
    rl = np.asarray(rl, float)
    rh = rl if rh is None else np.asarray(rh, float)
    n = n or max(3, 3 * (len(P) - 1) + 1)
    if len(P) > 2:
        Q = courbe(np.column_stack([P, rl, rh]), n)
    else:
        Q = np.column_stack([P, rl, rh])[0] + (np.column_stack([P, rl, rh])[1] - np.column_stack([P, rl, rh])[0]) * np.linspace(0, 1, n)[:, None]
    P, rl, rh = Q[:, :3], np.maximum(Q[:, 3], 0), np.maximum(Q[:, 4], 0)
    V, f = [], []
    a = np.linspace(0, 2 * math.pi, cotes, endpoint=False)
    for i in range(len(P)):
        e = C.unite(P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)])
        w = np.cross(haut, e)
        w = C.unite(w) if np.linalg.norm(w) > 1e-3 else np.array([0, 1., 0])
        u = np.cross(e, w)
        s = np.sin(a)
        V.append(P[i] + np.outer(np.cos(a) * rl[i], w) + np.outer(np.where(s < 0, s * ecrase_bas, s) * rh[i], u))
        f.append(np.full(cotes, i / (len(P) - 1)))
    V, f = np.concatenate(V), np.concatenate(f)
    F = []
    for i in range(len(P) - 1):
        for j in range(cotes):
            a_, b_ = i * cotes + j, i * cotes + (j + 1) % cotes
            F.append((a_, b_, b_ + cotes, a_ + cotes))
    for bout, i0, sens in ((bouts[0], 0, -1), (bouts[1], len(P) - 1, 1)):
        if bout:
            k = len(V)
            V = np.vstack([V, P[i0][None]])
            f = np.append(f, i0 / (len(P) - 1))
            for j in range(cotes):
                a_, b_ = i0 * cotes + j, i0 * cotes + (j + 1) % cotes
                F.append((b_, a_, k) if sens < 0 else (a_, b_, k))
    return V, F, f


# ------------------------------------------------------------------ plumes et cartes
# emplacements de l'atlas (u0, v0, u1, v1) : deux colonnes, cinq rangées dans le bas de la texture
def case(k):
    col, lig = k % 2, k // 2
    h = HAUT_ATLAS / 5
    return (col * .5 + .004, lig * h + .003, col * .5 + .496, (lig + 1) * h - .003)


FORMES = {   # profil de largeur le long de la plume (0 base -> 1 bout), largeur gauche et droite
    "remige": ([0, .08, .25, .55, .80, .93, 1], [.25, .62, .80, .78, .60, .36, .04], [.30, .80, 1.0, .96, .80, .52, .04]),
    "secondaire": ([0, .08, .3, .6, .85, .95, 1], [.3, .75, 1., 1., .85, .55, .12], [.3, .8, 1., 1., .9, .6, .12]),
    "couverture": ([0, .2, .5, .8, 1], [.5, .95, 1., .7, .08], [.5, .95, 1., .7, .08]),
    "rectrice": ([0, .1, .4, .75, .92, 1], [.35, .7, .85, .95, .75, .08], [.35, .75, .95, 1.05, .8, .08]),
    # tectrice au bout arrondi : la « couverture » finit en pointe et dentelle l'aile repliée en dents de scie
    "ronde": ([0, .2, .5, .76, .91, 1], [.55, .95, 1., .88, .64, .22], [.55, .95, 1., .88, .64, .22]),
}


def plume(base, axe, normale, long, large, forme, emplacement, courbure=.06, creux=.14):
    """Plume en lame : nervure relevée, deux bords. -> (V, F, uv). large : demi-largeur maximale."""
    t, g, d = FORMES[forme]
    a = C.unite(axe)
    n = C.unite(np.asarray(normale, float) - a * (np.dot(normale, a)))
    s = np.cross(n, a)
    u0, v0, u1, v1 = case(emplacement)
    V, uv = [], []
    for ti, gi, di in zip(t, g, d):
        c = np.asarray(base, float) + a * long * ti - n * long * courbure * ti ** 2
        for k, (q, w) in enumerate(((-gi, large), (0, 0), (di, large))):
            V.append(c + s * q * large - n * abs(q) * large * creux + (n * large * .06 if k == 1 else 0))
            uv.append((u0 + (u1 - u0) * ti, (v0 + v1) / 2 + (v1 - v0) / 2 * q * .92))
    V = np.array(V)
    F = []
    for i in range(len(t) - 1):
        o = 3 * i
        F += [(o, o + 3, o + 4, o + 1), (o + 1, o + 4, o + 5, o + 2)]
    return V, F, np.array(uv)


def globe(c, r, regard, emplacement, n=14, m=10):
    """Globe d'oeil ; l'atlas reçoit une projection autour du regard (iris au centre de la case)."""
    c, e = np.asarray(c, float), C.unite(regard)
    w = C.unite(np.cross(e, (0, 0, 1)))
    u = np.cross(w, e)
    u0, v0, u1, v1 = case(emplacement)
    cu, cv, ru, rv = (u0 + u1) / 2, (v0 + v1) / 2, (v1 - v0) / 2 * 1.0, (v1 - v0) / 2
    V, uv = [], []
    for i in range(m):
        a = math.pi * i / (m - 1)
        for j in range(n):
            t = 2 * math.pi * j / n
            V.append(c + r * (math.cos(a) * e + math.sin(a) * (math.cos(t) * w + math.sin(t) * u)))
            q = min(a / (math.pi * .55), 1.)
            uv.append((cu + ru * q * math.cos(t), cv + rv * q * math.sin(t)))
    # faces tournées vers l'extérieur : à l'envers, Blender montre encore l'oeil mais Unreal le supprime (face arrière)
    F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(m - 1) for j in range(n)]
    return np.array(V), F, np.array(uv)


# ------------------------------------------------------------------ poids d'une peau continue
def dist_segment(P, a, b):
    ab = np.asarray(b, float) - a
    t = np.clip((P - a) @ ab / max(ab @ ab, 1e-12), 0, 1)
    return np.linalg.norm(P - a - t[:, None] * ab, axis=1)


def poids_peau(sq, V, E, etiquettes, regles, lisse=6, dur=4.):
    """regles : {étiquette de partie sculptée: {os: (a, b, rayon)}} ; poids ∝ (rayon / distance) ** dur, puis lissés sur les arêtes."""
    W = np.zeros((len(V), len(sq)))
    for et, os_ in regles.items():
        i = np.flatnonzero(etiquettes == et)
        if not len(i):
            continue
        for nom, (a, b, r) in os_.items():
            W[i, sq.i[nom]] = (r / (dist_segment(V[i], np.asarray(a, float), b) + r * .25)) ** dur
    W /= W.sum(1, keepdims=True) + 1e-12
    k = np.bincount(E.ravel(), minlength=len(V))[:, None] + 1.
    for _ in range(lisse):
        S = W.copy()
        np.add.at(S, E[:, 0], W[E[:, 1]])
        np.add.at(S, E[:, 1], W[E[:, 0]])
        W = S / k
    # quatre influences au plus
    if W.shape[1] > 4:
        seuil = -np.sort(-W, axis=1)[:, 3:4]
        W = np.where(W >= seuil, W, 0)
    W /= W.sum(1, keepdims=True) + 1e-12
    return W.astype(np.float32)
