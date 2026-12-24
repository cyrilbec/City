"""Bêtes du bayou, sculptées : volumes fondus dans une grille de distances (os, muscles, orbites, gueule), puis peau en relief, pelage couché et plumes.

Le résultat est un maillage par espèce avec l'attribut « Teinte » (voir `bayou_nature.Bete`). Tête vers +x, pattes au sol en z = 0, mètres.
Essai d'une espèce seule : blender -b --factory-startup -P tools/bayou_anatomie.py -- <espèce> <image.png> [échantillons]
"""
import math
import sys

import bpy
import numpy as np
import openvdb
from mathutils import Vector, noise

DENSITE = 1.                             # part des poils et des plumes (la scène complète en met moins, plus larges)
A3 = lambda *p: np.asarray(p, np.float32)


def unite(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


def courbe(P, n):
    """Points d'une courbe de Catmull-Rom passant par P (colonnes quelconques : position et rayons ensemble)."""
    P = np.asarray(P, float)
    if len(P) == 2:
        return P[0] + (P[1] - P[0]) * np.linspace(0, 1, n)[:, None]
    P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    f = np.linspace(0, len(P) - 3 - 1e-6, n)
    i, t = f.astype(int), (f % 1)[:, None]
    a, b, c, d = P[i], P[i + 1], P[i + 2], P[i + 3]
    return .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)


class Sculpture:
    """Grille de distances signées où l'on ajoute et creuse des volumes ; chaque point garde le nom de la partie la plus proche."""

    def __init__(self, bas, haut, pas):
        self.o, self.pas = np.asarray(bas, float), pas
        self.n = np.ceil((np.asarray(haut, float) - self.o) / pas).astype(int) + 1
        self.D = np.full(self.n, 9 * pas, np.float32)
        self.Q = np.zeros(self.n, np.int16)
        self.noms = []

    def _boite(self, a, b, marge):
        i = np.clip(((np.asarray(a) - marge - self.o) / self.pas).astype(int), 0, self.n - 1)
        j = np.clip(((np.asarray(b) + marge - self.o) / self.pas).astype(int) + 2, 1, self.n)
        s = tuple(slice(p, q) for p, q in zip(i, j))
        g = np.meshgrid(*[(self.o[k] + self.pas * np.arange(i[k], j[k])).astype(np.float32) for k in range(3)], indexing="ij", sparse=True)
        return s, g

    def _fond(self, s, d, k, nom, creuse=False):
        D = self.D[s]
        if creuse:
            h = np.maximum(k - np.abs(D + d), 0) / k
            self.D[s] = np.maximum(D, -d) + h * h * k * .25
            return
        if nom not in self.noms:
            self.noms.append(nom)
        q = self.Q[s]
        q[d < D] = self.noms.index(nom)
        h = np.maximum(k - np.abs(D - d), 0) / k
        self.D[s] = np.minimum(D, d) - h * h * k * .25

    def tube(self, P, k=.01, nom="corps", mir=False, n=0, haut=(0, 0, 1), creuse=False):
        """Volume le long d'une courbe ; P : (x, y, z, demi-largeur, demi-hauteur) à chaque point."""
        P = np.asarray([p if len(p) == 5 else (*p, p[3]) for p in P], float)
        for m in ((1, -1) if mir else (1,)):
            C = courbe(P * [1, m, 1, 1, 1], n or max(2, 5 * (len(P) - 1)))
            C[:, 3:] = np.maximum(C[:, 3:], self.pas * .3)
            r = C[:, 3:].max()
            s, (x, y, z) = self._boite(C[:, :3].min(0), C[:, :3].max(0), r + k + 2 * self.pas)
            best = None
            for a, b in zip(C[:-1], C[1:]):
                ab = b[:3] - a[:3]
                t = np.clip(((x - a[0]) * ab[0] + (y - a[1]) * ab[1] + (z - a[2]) * ab[2]) / max(ab @ ab, 1e-12), 0, 1)
                q = [x - a[0] - t * ab[0], y - a[1] - t * ab[1], z - a[2] - t * ab[2]]
                e = unite(ab)
                w = np.cross(haut, e)
                w = unite(w) if np.linalg.norm(w) > .05 else A3(0, 1, 0)
                u, l = np.cross(e, w), a[3:] + (b[3:] - a[3:]) * t[..., None]
                qw, qu, qe = (sum(q[i] * float(v[i]) for i in range(3)) for v in (w, u, e))
                lw, lu = l[..., 0], l[..., 1]
                mn = np.minimum(lw, lu)
                d = (np.sqrt((qw / lw) ** 2 + (qu / lu) ** 2 + (qe / mn) ** 2) - 1) * mn
                best = d if best is None else np.minimum(best, d)
            self._fond(s, best.astype(np.float32), k, nom, creuse)

    def oeuf(self, c, r, k=.01, nom="corps", mir=False, axe=(1, 0, 0), creuse=False, haut=(0, 0, 1)):
        """Ellipsoïde de rayons r = (le long de l'axe, en largeur, en hauteur)."""
        for m in ((1, -1) if mir else (1,)):
            c_, e = np.asarray(c, float) * [1, m, 1], unite(np.asarray(axe, float) * [1, m, 1])
            w = unite(np.cross(np.asarray(haut, float) * [1, m, 1], e))
            u = np.cross(e, w)
            s, (x, y, z) = self._boite(c_, c_, max(r) + k + 2 * self.pas)
            q = [x - c_[0], y - c_[1], z - c_[2]]
            a, b, d = (sum(q[i] * float(v[i]) for i in range(3)) / rr for v, rr in ((e, r[0]), (w, r[1]), (u, r[2])))
            n1 = np.sqrt(a * a + b * b + d * d)
            n2 = np.sqrt((a / r[0]) ** 2 + (b / r[1]) ** 2 + (d / r[2]) ** 2)
            self._fond(s, (n1 * (n1 - 1) / np.maximum(n2, 1e-6)).astype(np.float32), k, nom, creuse)

    def maillage(self, lisse=2, fin=0):
        g = openvdb.FloatGrid(9 * self.pas)
        g.copyFromArray(self.D)
        V, F = g.convertToQuads(0.)
        me = bpy.data.meshes.new("s")
        me.from_pydata((V * self.pas + self.o).tolist(), [], F.tolist())
        me.validate()
        o = bpy.data.objects.new("s", me)
        bpy.context.scene.collection.objects.link(o)
        if lisse:
            q = o.modifiers.new("l", "SMOOTH")
            q.factor, q.iterations = .5, lisse
        if fin:
            q = o.modifiers.new("f", "SUBSURF")
            q.levels = q.render_levels = fin
        r = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(me)
        return Peau(r, self)


class Peau:
    """Maillage sculpté sous forme de tableaux : V, F (quadrilatères), N, partie de chaque sommet."""

    def __init__(self, me, S):
        n = len(me.vertices)
        self.V, self.N = np.empty(n * 3), np.empty(n * 3)
        me.vertices.foreach_get("co", self.V)
        me.vertices.foreach_get("normal", self.N)
        self.V, self.N = self.V.reshape(-1, 3), self.N.reshape(-1, 3)
        F = np.empty(len(me.loops), int)
        me.loops.foreach_get("vertex_index", F)
        t = np.empty(len(me.polygons), int)
        me.polygons.foreach_get("loop_total", t)
        d = np.cumsum(t) - t
        self.F = [tuple(F[a:a + b]) for a, b in zip(d, t)]
        self.F4 = np.array([f if len(f) == 4 else (*f, f[-1]) for f in self.F])
        self.noms, self.pas = S.noms, S.pas
        i = np.clip(np.rint((self.V - S.o) / S.pas).astype(int), 0, S.n - 1)
        self.q = S.Q[i[:, 0], i[:, 1], i[:, 2]]
        E = np.empty(len(me.edges) * 2, int)
        me.edges.foreach_get("vertices", E)
        self.E = E.reshape(-1, 2)
        bpy.data.meshes.remove(me)

    def est(self, *noms):
        return np.isin(self.q, [self.noms.index(n) for n in noms if n in self.noms])

    def moyenne(self, A, n):
        """Lisse une valeur par sommet sur ses voisins, n fois."""
        A = np.asarray(A, float).reshape(len(self.V), -1)
        k = np.bincount(self.E.ravel(), minlength=len(A))[:, None] + 1.
        for _ in range(n):
            B = A.copy()
            for c in range(A.shape[1]):
                B[:, c] += np.bincount(self.E[:, 0], A[self.E[:, 1], c], len(A)) + np.bincount(self.E[:, 1], A[self.E[:, 0], c], len(A))
            A = B / k
        return A

    def masque(self, *noms, flou=6):
        return self.moyenne(self.est(*noms), flou)[:, 0]

    def colle(self, o, jeu, portee):
        """Ramène des points à la distance `jeu` de la peau s'ils en sont à moins de `portee`."""
        if getattr(self, "kd", None) is None:
            from mathutils import kdtree
            self.kd = kdtree.KDTree(len(self.V))
            for i, v in enumerate(self.V):
                self.kd.insert(v, i)
            self.kd.balance()
        i = np.array([self.kd.find(q)[1] for q in o])
        h = ((o - self.V[i]) * self.N[i]).sum(1)
        t = np.where(h < jeu, jeu - h, -(h - jeu) * (1 - rampe(h, portee * .5, portee)))
        t = np.where(np.linalg.norm(o - self.V[i], axis=1) > np.maximum(portee, 1e-9) * 2.5, 0, t)
        return o + self.N[i] * t[:, None]

    def bosse(self, h):
        """Déplace la peau le long des normales, puis recalcule celles-ci."""
        self.V = self.V + self.N * np.asarray(h)[:, None]
        a, b, c, d = (self.V[self.F4[:, k]] for k in range(4))
        n, N = np.cross(c - a, d - b), np.zeros_like(self.V)
        for k in range(4):
            for j in range(3):
                N[:, j] += np.bincount(self.F4[:, k], n[:, j], len(N))
        N = unite(N)
        self.N = N * np.sign((N * self.N).sum(1))[:, None]


def bruit(P, f, g=0):
    return np.array([noise.noise(Vector(p)) for p in np.asarray(P) * f + g])


def cellules(P, f):
    """Voronoï : distance au bord entre cellules (0 au bord) et tirage par cellule."""
    d, h = np.empty(len(P)), np.empty(len(P))
    for i, p in enumerate(np.asarray(P) * f):
        a, q = noise.voronoi(Vector(p))
        d[i], h[i] = a[1] - a[0], noise.cell(q[0] * 37.)
    return d, h


def mele(a, b, t):
    t = np.clip(np.asarray(t, float), 0, 1)[:, None]
    return np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t


def rampe(x, a, b):
    t = np.clip((np.asarray(x) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def pelage(M, S, C, sens, long, n=70000, large=.045, leve=.22, desordre=.10, bout=.35, fonce=.55, sauf=None):
    """Poils couchés le long du champ `sens` (par sommet), effilés en trois segments ; racine sombre, pointe claire."""
    a, b, c = S.V[S.F4[:, 0]], S.V[S.F4[:, 1]], S.V[S.F4[:, 2]]
    A = np.linalg.norm(np.cross(b - a, c - a), axis=1) + np.linalg.norm(np.cross(c - a, S.V[S.F4[:, 3]] - a), axis=1)
    n, large = int(n * DENSITE), large / math.sqrt(DENSITE)
    lf = long[S.F4].mean(1)
    A = A * (lf > 1e-4) / np.maximum(lf, .3 * lf.max()) ** .7
    i = M.r.choice(len(A), n, p=A / A.sum())
    w = M.r.dirichlet((1, 1, 1, 1), n)[..., None]
    f = S.F4[i]
    p, N, d, L, co = ((X[f] * w).sum(1) for X in (S.V, S.N, sens, long[:, None], C))
    N = unite(N)
    d = unite(d) + M.r.normal(0, desordre, d.shape) + .10 * np.stack([bruit(p, 9 / max(np.ptp(S.V[:, 0]), .1), g) for g in (0, 7, 13)], 1)
    d = unite(d - N * (d * N).sum(1)[:, None])
    t = unite(np.cross(d, N))
    garde = M.r.random((n, 1)) < .07                                        # longs poils de garde
    L = L * M.r.uniform(.65, 1.2, (n, 1)) * np.where(garde, 1.45, 1.)
    W = L * large * np.where(garde, .32, .5)
    co = co * np.where(garde, M.r.choice([.55, 1.45], (n, 1)), 1.)
    c_ = np.floor(p / (np.maximum(lf[i][:, None], .15 * lf.max()) * .62) + M.r.normal(0, .12, (n, 3))).astype(int)      # mèches : les pointes se rejoignent
    _, g = np.unique(c_ @ np.array([73856093, 19349663, 83492791]), return_inverse=True)
    k = np.maximum(np.bincount(g), 1)
    tend = np.stack([np.bincount(g, (p + d * L)[:, q]) / k for q in range(3)], 1)[g] - (p + d * L)
    tend -= N * (tend * N).sum(1)[:, None]
    tend *= .55 * np.minimum(1, .7 * L / (np.linalg.norm(tend, axis=1)[:, None] + 1e-9))
    p = p - N * L * .04
    X = np.stack([p - t * W, p + t * W, p + d * L * .38 + N * L * leve * .55 + t * W * .9, p + d * L * .38 + N * L * leve * .55 - t * W * .9,
                  p + tend * .55 + d * L * .72 + N * L * leve * .72 + t * W * .6, p + tend * .55 + d * L * .72 + N * L * leve * .72 - t * W * .6, p + tend + d * L + N * L * leve * .62], 1).reshape(-1, 3)
    j = 7 * np.arange(n)[:, None]
    F = np.concatenate([j + [0, 1, 2, 3], j + [3, 2, 4, 5]]).tolist() + (j + [5, 4, 6]).tolist()
    co = co * M.r.uniform(.80, 1.2, (n, 1))
    c7 = np.stack([co * fonce] * 2 + [co] * 2 + [co * (1 + bout * .5)] * 2 + [co * (1 + bout)], 1).reshape(-1, 3)
    M.plan(X, [tuple(q) for q in F], np.clip(c7, 0, 1), 0)


def oeil(M, c, r, iris, reg, pupille=.52, fente=False):
    """Globe : sclère sombre, iris, pupille, le tout vernis ; reg : direction du regard."""
    c, e = np.asarray(c, float), unite(reg)
    w = unite(np.cross(e, (0, 0, 1)))
    u = np.cross(w, e)
    V, C = [], []
    n, m = 40, 26
    for i in range(m):
        a = math.pi * i / (m - 1)
        for j in range(n):
            t = 2 * math.pi * j / n
            V.append(c + r * (math.cos(a) * e + math.sin(a) * (math.cos(t) * w + math.sin(t) * u)))
            ap = pupille / math.hypot(math.cos(t) * (1. if fente == 'h' else 3.4), math.sin(t) * (3.4 if fente == 'h' else 1.)) if fente else pupille
            C.append((.004, .004, .004) if a < ap * .95 else np.asarray(iris) * (.55 + .6 * (a - ap)) if a < .98 else (.03, .02, .015))
    M.plan(V, [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(m - 1) for j in range(n)], C, 3)


def tourne(o, nom, virage=0., baisse=0., x0=None, x1=None, z0=None):
    """Variante d'attitude : l'encolure et la tête pivotent en douceur (virage : côté ; baisse : vers le sol, en radians)."""
    me = o.data.copy()
    me.name = nom
    V = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", V)
    V = V.reshape(-1, 3)
    t = np.array(o["tete"])
    x1 = t[0] if x1 is None else x1
    w = rampe(V[:, 0], x0, x1) * (rampe(V[:, 2], z0 - .10 * t[2], z0 + .05 * t[2]) if z0 is not None else 1.)
    c = np.array([x0, 0, (z0 if z0 is not None else t[2])])
    d = V - c
    a, b = virage * w, baisse * w
    x, z = d[:, 0] * np.cos(b) + d[:, 2] * np.sin(b), -d[:, 0] * np.sin(b) + d[:, 2] * np.cos(b)
    X = np.stack([x * np.cos(a) - d[:, 1] * np.sin(a), x * np.sin(a) + d[:, 1] * np.cos(a), z], 1) + c
    me.vertices.foreach_set("co", X.astype(np.float32).ravel())
    me.update()
    n = o.copy()
    n.data = me
    return n


# ---------------------------------------------------------------- mammifères
def mammifere(nom, L, H, poitrine, taille, croupe, tete, T, larg, museau, inc=.25, cou=(.10, .10), oreille=(.05, .025, .5), queue=(), queue_poil=0., patte=.02, doigts=4, sabot=False,
              pose=(.05, -.04, -.05, .05), couleur=None, poil=.02, longs=None, n=80000, iris=(.10, .05, .02), oeil_r=.055, oeil_p=(.47, .72, .14), nez=(.012, .010, .010), pas=None, bosse=0., plante=False, seed=1, fin=.03, joue=1., griffe=(.05, .04, .03), haut=1., front=1., relief=None, pupille=.62, fente=False, dents=False, defenses=False, pointe=False, court=1., truffe=.50, moust=1.):
    """L : de l'épaule à la hanche ; H : garrot ; poitrine, taille, croupe : (demi-largeur, demi-hauteur) ; tete : base du crâne (x depuis l'épaule, z) ; T : longueur de tête ;
    larg : demi-largeur du crâne ; museau : (demi-largeur à la base, au bout, demi-hauteur au bout) ; pose : avancée de chaque pied (avant gauche, avant droit, arrière gauche, arrière droit)."""
    import bayou_nature as NA
    NA.matieres()
    M = NA.Bete(seed)
    xe, xh = L / 2, -L / 2
    ze, zh = H - poitrine[1], H * 1. - croupe[1] + bosse
    B = np.array([xe + tete[0], 0, tete[1]])
    d, u = np.array([math.cos(inc), 0, -math.sin(inc)]), np.array([math.sin(inc), 0, math.cos(inc)])
    h = lambda x, y, z: B + d * x * T + u * z * T + np.array([0, y * larg, 0])
    pas = pas or max(L + T, H) / 190
    lar = max(poitrine[0], croupe[0], taille[0]) * 1.5 + .03
    Q = [np.array([xh + q[0], 0, zh + q[1], q[2]]) for q in queue]
    ext = [h(1.1, 0, 0), h(0, 0, .4)] + [q[:3] for q in Q]
    e0 = oreille[0]
    S = Sculpture((min(xh - croupe[1] * 1.2, *[q[0] for q in ext]) - .04 * H - .02, -max(lar, larg * 1.3 + e0), -.004), (max(q[0] for q in ext) + e0 + .02, max(lar, larg * 1.3 + e0), max(H + bosse, *[q[2] for q in ext]) + e0 + .04 * H + .02), pas)
    k = poitrine[1]
    # tronc : bassin, reins, cage, poitrail
    S.tube([(xh - .16 * L, 0, zh - .12 * croupe[1], croupe[0] * .55, croupe[1] * .62), (xh, 0, zh, croupe[0] * .92, croupe[1] * .98), (xh + .30 * L, 0, (zh + ze) / 2 + .35 * (k - taille[1]) + .4 * bosse, *taille),
            (xh + .62 * L, 0, ze + bosse * .3, poitrine[0] * 1.02, k * .98), (xe - .06 * L, 0, ze - .02 * k, poitrine[0] * .92, k), (xe + .10 * L, 0, ze - .06 * k, poitrine[0] * .60, k * .70)], .25 * k, "corps")
    S.oeuf((xe - .05 * L, poitrine[0] * .62, ze + .12 * k), (.42 * k, .36 * poitrine[0], .80 * k), .30 * k, "epaule", True, (.35, 0, -1), haut=(1, 0, 0))
    S.oeuf((xh + .02 * L, croupe[0] * .52, zh - .22 * croupe[1]), (.95 * croupe[1], .52 * croupe[0], .74 * croupe[1]), .30 * k, "cuisse", True, (.42, 0, -1), haut=(1, 0, 0))
    # cou
    S.tube([(xe - .10 * L, 0, ze + .18 * k, poitrine[0] * .70, k * .74), (*(np.array([xe, 0, ze]) * .45 + B * .55 + [0, 0, .03 * H * (B[2] > ze)]), (cou[0] + poitrine[0] * .55) / 2, (cou[1] + k * .62) / 2), (*h(.10, 0, -.03), *cou)], .30 * k, "cou")
    # crâne, arcades, joues, museau, mâchoire
    q = .05 * T
    S.oeuf(h(.24, 0, .06), (.30 * T, larg, .23 * T * haut), .10 * T, "tete", axe=d, haut=u)
    S.oeuf(h(.34, .48, -.07), (.20 * T, .46 * larg * joue, .15 * T), .09 * T, "tete", True, d, haut=u)
    S.oeuf(h(oeil_p[0] - .02, oeil_p[1] * .66, oeil_p[2] + .055), (.10 * T, .28 * larg, .045 * T * front), .05 * T, "tete", True, d, haut=u)
    m0, m1, mz = museau
    if not (sabot or defenses):           # bout du museau affiné : l'arrondi du volume en rajoute
        m1, mz = m1 * .84, mz * .84
    mx = lambda v: .38 + (v - .38) * court
    S.tube([(*h(.38, 0, .02), m0 * 1.15, .165 * T), (*h(mx(.62), 0, .005), m0, .125 * T), (*h(mx(.84), 0, -.01), (m0 + m1) / 2, (mz + .10 * T) / 2), (*h(mx(.96), 0, -.015), m1, mz)], .07 * T, "museau", haut=u)
    S.tube([(*h(.30, 0, -.16), larg * .52, .06 * T), (*h(mx(.60), 0, -.125), m0 * .72, .048 * T), (*h(mx(.90), 0, -.085), m1 * .74, .034 * T)], .035 * T, "machoire", haut=u)
    S.oeuf(h(mx(.985), 0, .025), (.045 * T, m1 * .62, mz * .52), .015 * T, "nez", axe=d, haut=u)
    S.tube([(*(h(mx(.975), 0, -.060) + [0, m1 * .55, 0]), pas * .55), (*(h(mx(.80), 0, -.075) + [0, (m0 + m1) * .52, 0]), pas * .55), (*(h(mx(.60), 0, -.085) + [0, m0 * 1.0, 0]), pas * .5)], .018 * T, "x", True, creuse=True)
    S.oeuf(h(mx(1.02), 0, .03) + [0, m1 * .34, 0], (.022 * T, m1 * .17, mz * .16), .008 * T, "x", True, d, True)
    ro = oeil_r * T
    pe = h(*oeil_p)
    S.oeuf(pe - [0, ro * .10, 0], (ro * 1.30, ro * .62, ro * 1.12), ro * .7, "paupiere", True, d)
    S.oeuf(pe + [0, ro * .42, 0], (ro * .95, ro * .55, ro * .70), ro * .30, "x", True, d, True)
    # oreilles : coque creuse
    lo, lw, ecart = oreille
    a = h(.08, .66, .19)
    dv = unite(u * 1. + np.array([0, ecart, 0]) - d * .22)
    av = unite(d * .80 + np.array([0, .60, 0]))
    if ecart > 1.5:                       # oreille tombante, plaquée contre la joue
        y_ = np.array([0, 1., 0])
        q = lambda e, b, v: a + y_ * e * T - u * b * lo + d * v * lo
        S.tube([(*q(-.02, -.05, -.05), lw * .55, lw * .20), (*q(.07, .02, .02), lw * .80, lw * .20), (*q(.115, .38, .12), lw * .95, lw * .15), (*q(.105, .78, .20), lw * .72, lw * .13), (*q(.085, 1.05, .28), lw * .25, lw * .10)], .03 * T, "oreille", True, haut=(0, 1, .3))
    elif pointe:
        w = lambda f, l, e: (*(a + dv * lo * f + av * lw * e), lw * l)
        S.tube([(*w(-.05, .80, 0), lw * .60), (*w(.25, 1.0, 0), lw * .50), (*w(.60, .74, .05), lw * .34), (*w(.86, .36, .10), lw * .20), (*w(1.02, .06, .14), lw * .05)], .03 * T, "oreille", True, haut=av)
        S.tube([(*w(.12, .55, .42), lw * .34), (*w(.32, .72, .40), lw * .36), (*w(.62, .50, .34), lw * .28), (*w(.84, .20, .26), lw * .16)], lw * .12, "x", True, haut=av, creuse=True)
    else:
        S.oeuf(a + dv * lo * .46, (lo * .56, lw, lw * .42), .035 * T, "oreille", True, dv, haut=av)
        S.oeuf(a + dv * lo * .54 + av * lw * .34, (lo * .47, lw * .76, lw * .40), lw * .15, "x", True, dv, True, av)
    # membres : (épaule, coude, poignet, boulet, pied) et (hanche, genou, jarret, boulet, pied)
    G = []
    p = patte
    for i, s in enumerate((1, -1)):
        f, y = pose[i], s * poitrine[0] * .62
        ze0, zc, zp = ze - .30 * k, max(H * .50, .2 * H), H * .27
        zb = 0. if plante else H * .085
        J = [(xe - .02 * L, y * 1.05, ze0, p * 2.6, p * 3.6), (xe - .10 * L + f * .25, y * 1.10, zc, p * 1.55, p * 2.1), (xe - .055 * L + f * .6, y * 1.02, (zc + zp) / 2, p * 1.12, p * 1.35), (xe - .03 * L + f * .8, y, zp, p * 1.08, p * 1.15), (xe - .035 * L + f * .95, y, (zp + zb) / 2 + p * .4, p * .78, p * .88), (xe - .03 * L + f, y, zb + p * .9, p * .98, p * 1.02)]
        S.tube([(a, b, c, w, t) for a, b, c, w, t in J], .35 * p + .10 * k, "jambe", haut=(1, 0, 0))
        G.append(((xe - .03 * L + f, y, zb), 1))
        f, y = pose[2 + i], s * croupe[0] * .58
        zg, zj = H * .50, H * (.10 if plante else .27)
        J = [(xh + .02 * L, y, zh - .45 * croupe[1], p * 3.0, p * 5.0), (xh + .13 * L + f * .3, y * 1.12, zg, p * 1.9, p * 2.7), (xh + .02 * L + f * .6, y * 1.05, (zg + zj) / 2, p * 1.15, p * 1.65), (xh - .09 * L + f * .8, y, zj, p * .92, p * 1.35), (xh - .065 * L + f * .95, y, (zj + zb) / 2 + p * .4, p * .80, p * .95), (xh - .04 * L + f, y, zb + p * .9, p * .98, p * 1.02)]
        S.tube(J, .35 * p + .10 * k, "jambe", haut=(1, 0, 0))
        G.append(((xh - .04 * L + f, y, zb), -1))
    for (x, y, zb), av_ in G:
        if sabot:
            for s in (1, -1):
                S.tube([(x + p * .2, y + s * p * .45, zb + p * .5, p * .62, p * .75), (x + p * 1.35, y + s * p * .52, p * .95, p * .55, p * .80), (x + p * 2.35, y + s * p * .42, p * .42, p * .34, p * .40)], p * .18, "sabot", haut=(0, 0, 1))
            S.oeuf((x - p * .75, y, zb + p * 1.7), (p * .30, p * .55, p * .45), p * .3, "sabot")
        else:
            lp = p * (3.4 if plante else 2.0)
            if zb > p * .5:                # paturon : relie le boulet au pied
                S.tube([(x, y, zb + p * .9, p * .95, p * .98), (x + p * .12, y, (zb + p * 1.9) / 2, p * .92, p * .95), (x + p * .25, y, p * 1.0, p * 1.0, p * 1.05)], p * .6, "pied", haut=(1, 0, 0))
            S.tube([(x - p * (.9 if plante else .3), y, p * .95, p * 1.0, p * .85), (x + lp * .45, y, p * .95, p * 1.35, p * .90)], p * .8, "pied")
            for j in range(doigts):
                t = (j - (doigts - 1) / 2) / max(doigts - 1, 1)
                b = np.array([x + lp * (.95 - .55 * t * t) + p * .5, y + t * p * 2.5, p * .62])
                S.tube([(x + lp * .35, y + t * p * 1.5, p * .95, p * .42, p * .55), (*b, p * .44, p * .56)], p * .22, "doigt")
                G_ = [b + [p * .30, 0, p * .10], b + [p * .85, t * p * .3, p * .05], b + [p * 1.25, t * p * .4, -p * .38]]
                M.fil(courbe(G_, 6), np.linspace(p * .20, p * .03, 6), griffe, 1, 7)
    if Q:
        S.tube([(*q[:3], q[3], q[3]) for q in Q], .12 * croupe[1], "queue")
    P = S.maillage(3)
    # champ du poil
    sens = np.tile(A3(-1., 0, -.28), (len(P.V), 1))
    sens[P.est("cou")] = unite(np.array([xe, 0, ze - .4 * k]) - B)
    sens[P.est("epaule", "cuisse")] = (-.55, 0, -.85)
    sens[P.est("jambe", "pied")] = (-.15, 0, -1)
    sens[P.est("doigt", "sabot")] = (.6, 0, -.6)
    te = P.est("tete", "museau", "machoire", "nez", "paupiere")
    sens[te] = -d - .15 * u + np.stack([np.zeros(te.sum()), np.sign(P.V[te, 1]) * .35, np.zeros(te.sum())], 1)
    if P.est("oreille").any():
        o_ = P.est("oreille")
        sens[o_] = dv * np.stack([np.ones(o_.sum()), np.sign(P.V[o_, 1]), np.ones(o_.sum())], 1)
    if Q:
        i = np.where(P.est("queue"))[0]
        R = np.array([q[:3] for q in Q])
        j = np.clip(np.argmin(np.linalg.norm(P.V[i, None] - R[None], axis=2), 1), 0, len(R) - 2)
        sens[i] = unite(R[j + 1] - R[j])
    sens = P.moyenne(sens, 14)
    lon = np.full(len(P.V), poil)
    for n_, f in (longs or {}).items():
        lon[P.est(n_)] = poil * f
    for n_, f in (("jambe", .55), ("pied", .35), ("doigt", .3), ("tete", .5), ("museau", .28), ("machoire", .4), ("oreille", .35), ("paupiere", .1), ("nez", 0.), ("sabot", 0.)):
        if n_ not in (longs or {}):
            lon[P.est(n_)] = poil * f
    if queue_poil:
        lon[P.est("queue")] = queue_poil
    lon = P.moyenne(lon, 7)[:, 0]
    lon[P.est("nez", "sabot")] = 0
    r_ = np.linalg.norm(np.abs(P.V - [0, 0, 0]) - np.abs(pe), axis=1) / ro
    lon *= rampe(r_, 1.2, 2.2) * rampe(-(P.V - B) @ d / T, -mx(.95), -mx(.88))
    P.h = lambda x, y, z: h(x, y, z)
    P.rep = ((P.V - B) @ d / T, P.V[:, 1] / larg, (P.V - B) @ u / T)          # repère de la tête, sans unité
    P.dim = dict(xe=xe, xh=xh, ze=ze, zh=zh, H=H, L=L, k=k)
    if relief:
        relief(P)
    C = couleur(P)
    C = np.clip(C * (1 + .16 * bruit(P.V, 5 / H))[:, None], 0, 1)
    r_ = np.linalg.norm((P.V * [1, 1, 1] - np.stack([np.full(len(P.V), pe[0]), np.sign(P.V[:, 1]) * pe[1], np.full(len(P.V), pe[2])], 1)), axis=1) / ro
    C = mele(C, (.012, .009, .008), rampe(-r_, -1.38, -1.12))                    # bord sombre des paupières
    a, b, t = P.rep
    C = mele(C, nez, rampe(a + .35 * np.minimum(t, .02), mx(.945), mx(.962)) * (t > -.045 * truffe / .8) * (np.abs(P.V[:, 1]) < m1 * truffe * (1 + .5 * np.clip(t / .05, -1, 1))))
    C[P.est("sabot")] = (.022, .018, .014)
    P.bosse(P.est("nez") * pas * .25 * bruit(P.V, 900 * .1 / T, 3))
    M.plan(P.V, P.F, C * .8, 0)
    if poil:
        pelage(M, P, C, sens, lon, n, fin)
    if dents:                                            # incisives orange des rongeurs
        for s in (1, -1):
            M.fil([h(mx(.95), 0, -.05) + [0, s * T * .018, 0], h(.99, 0, -.13) + [0, s * T * .017, 0], h(.965, 0, -.19) + [0, s * T * .016, 0]], [T * .020, T * .019, T * .012], (.55, .22, .03), 1, 6)
    if defenses:
        for s in (1, -1):
            M.fil(courbe([h(.74, 0, -.10) + [0, s * m0 * .75, 0], h(.78, 0, -.05) + [0, s * m0 * 1.2, 0], h(.76, 0, .05) + [0, s * m0 * 1.35, 0]], 8), np.linspace(T * .022, T * .003, 8), (.62, .56, .42), 1, 8)
    for s in (1, -1):
        c = pe * [1, s, 1] - np.array([0, s * ro * .36, 0])
        oeil(M, c, ro * .93, iris, (d[0] * .45, s, .05), pupille, fente)
        if not sabot:                                    # moustaches
            for _ in range(int(9 * moust)):
                b = h(mx(.86) + .06 * M.r.random(), 0, -.02 + .03 * M.r.normal()) + [0, s * (m1 + m0) * .5, 0]
                v = unite(np.array([-.25 + .3 * M.r.normal(), s * 1., .1 * M.r.normal() - .1])) * T * M.r.uniform(.35, .6)
                M.fil(courbe([b, b + v * .5, b + v - [0, 0, .06 * T]], 5), [.0045 * T, .004 * T, .003 * T, .002 * T, .0005 * T], (.45, .43, .40), 1, 3)
    o = M.fini(nom)
    o["tete"] = [float(v) for v in h(.5, 0, .05)]
    return o


def cerf_couleur(faon=False):
    def g(P):
        x, y, z = P.V.T
        q, H = P.dim, P.dim["H"]
        c = np.tile(A3(.27, .145, .065), (len(x), 1)).astype(float)
        c = mele(c, (.17, .085, .04), rampe(z, q["zh"] + .02 * H, H * 1.02) * .7)                      # échine sombre
        c = mele(c, (.62, .56, .46), P.moyenne(((z < q["ze"] - .45 * q["k"]) & P.est("corps")) * 1., 10)[:, 0])          # ventre
        c = mele(c, (.62, .57, .50), P.moyenne(((x < q["xh"] - .07 * q["L"]) & (z < q["zh"] + .1 * H) & P.est("corps", "cuisse", "queue") & (np.abs(y) < .07 * H)) * 1., 8)[:, 0])
        a, b, t = P.rep
        te = P.masque("tete", "museau", "machoire", "paupiere", flou=8)
        c = mele(c, (.21, .115, .055), te * .6 * (t > .05))
        c = mele(c, (.66, .60, .52), te * np.maximum(rampe(-t, .06, .13), .5 * np.exp(-((a - .47) / .11) ** 2 - ((np.abs(b) - .80) / .30) ** 2 - ((t - .10) / .10) ** 2)) * .9)
        c = mele(c, (.10, .06, .035), te * np.exp(-((a - .93) / .03) ** 2) * .9)
        c = mele(c, (.62, .56, .48), P.masque("cou", flou=5) * np.exp(-((x - P.h(.12, 0, 0)[0]) / .05) ** 2) * (z < P.h(0, 0, -.12)[2]) * .7)
        c = mele(c, (.40, .30, .22), P.masque("oreille", flou=2) * .5)
        if faon:
            d_, h_ = cellules(P.V, 22.)
            r = np.array([noise.voronoi(Vector(p * 22.))[0][0] for p in P.V])
            c = mele(c, (.72, .66, .56), rampe(-r, -.33, -.22) * P.masque("corps", "cuisse", "epaule", flou=3) * (z > q["zh"] - .1 * H))
        return c
    return g


def raton_couleur(P):
    a, b, t = P.rep
    x, y, z = P.V.T
    c = np.tile(A3(.21, .185, .155), (len(x), 1)).astype(float)
    c = mele(c, (.07, .06, .052), rampe(z, P.dim["zh"] + .03, P.dim["H"] + .01) * .7)
    te = P.masque("tete", "museau", "machoire", "paupiere", flou=3)
    c = mele(c, (.30, .275, .24), te)
    c = mele(c, (.75, .72, .66), te * np.maximum(rampe(a, .56, .66), np.exp(-((a - .40) / .16) ** 2 - ((t - .27 + .10 * np.abs(b)) / .055) ** 2)) * (np.abs(b) > .10))
    m = np.exp(-((a - .45) / .17) ** 4 - ((t - .085 + .10 * np.abs(b)) / .13) ** 4) * (np.abs(b) > .20)
    c = mele(c, (.012, .010, .010), te * np.maximum(m, (np.abs(b) < .13) * rampe(a, .36, .5) * (t > 0)))
    o = P.masque("oreille", flou=2)
    c = mele(c, (.60, .57, .52), o * .75)
    c = mele(c, (.045, .038, .033), P.masque("pied", "doigt", flou=5) * .8)
    q = P.masque("queue", flou=2)
    return mele(c, np.where((np.sin((P.dim["xh"] - x) * 95) > .1)[:, None], [[.022, .018, .016]], [[.33, .28, .22]]), q)


def robe(base, dos=None, ventre=None, face=None, pattes=None, queue=None, oreilles=None, motif=None, museau=None, var=.25):
    """Robe ordinaire : fond, échine, dessous, tête, pattes, queue, oreilles ; motif(P, c) pour le reste."""
    def g(P):
        x, y, z = P.V.T
        q, H = P.dim, P.dim["H"]
        c = np.tile(A3(*base), (len(x), 1)).astype(float) * (1 + var * bruit(P.V, 14 / H, 5))[:, None]
        if dos:
            c = mele(c, dos, rampe(z, q["zh"] + .10 * q["k"], H * 1.0) * .8)
        if ventre:
            c = mele(c, ventre, P.moyenne(((z < q["ze"] - .50 * q["k"]) & P.est("corps", "epaule", "cuisse", "cou")) * np.where(P.est("cuisse"), rampe(-P.N[:, 2], .1, .5), 1.), 9)[:, 0])
        if pattes:
            c = mele(c, pattes, P.moyenne((P.est("jambe", "pied", "doigt") & (z < .42 * H)) * 1., 12)[:, 0])
        if queue:
            c = mele(c, queue, P.masque("queue", flou=5))
        a, b, t = P.rep
        te = P.masque("tete", "museau", "machoire", "paupiere", flou=5)
        if face:
            c = mele(c, face, te)
        if museau:
            c = mele(c, museau, te * np.maximum(rampe(-t, .05, .13), rampe(a, .72, .90)))
        if oreilles:
            c = mele(c, oreilles, P.masque("oreille", flou=2))
        return motif(P, c) if motif else c
    return g


def m_lynx(P, c):
    x, y, z = P.V.T
    a, b, t = P.rep
    d = np.array([noise.voronoi(Vector(p * [24., 24., 30.]))[0][0] for p in P.V])
    c = mele(c, (.045, .030, .020), rampe(-d, -.33, -.22) * P.masque("corps", "cuisse", "epaule", "jambe", flou=3) * .85)
    te = P.masque("tete", "museau", "machoire", "cou", flou=3)
    c = mele(c, (.62, .57, .48), te * np.exp(-((a - .52) / .16) ** 2 - ((np.abs(b) - .80) / .28) ** 2) * .7)
    c = mele(c, (.05, .035, .025), te * (np.sin(np.abs(b) * 17 + a * 7) > .72) * (t > .06) * .8)
    return mele(c, (.03, .02, .015), P.est("queue") * (np.sin(x * 130) > .3) * .8)


def m_chat(P, c):
    x, y, z = P.V.T
    a, b, t = P.rep
    n = bruit(P.V, 16)
    c = mele(c, (.26, .105, .030), (np.sin(x * 95 + 2.6 * n + z * 14) > .25) * P.masque("corps", "cuisse", "epaule", "jambe", "queue", flou=2) * .85)
    te = P.masque("tete", "museau", flou=3)
    c = mele(c, (.24, .10, .03), te * (np.sin(b * 11) > .55) * (t > .10) * .8)
    return mele(c, (.68, .60, .50), np.maximum(te * rampe(a, .62, .80) * (t < .06), P.est("pied", "doigt") * .9))


def m_chien(P, c):
    n = bruit(P.V, 11, 4) + .5 * bruit(P.V, 26, 9)
    a, b, t = P.rep
    mu = P.masque("museau", "machoire", "nez", flou=8)
    c = mele(c, (.030, .030, .034), rampe(n - .5 * mu, .10, .20))
    c = mele(c, (.040, .036, .036), P.masque("oreille", flou=2) * .92)
    te = P.masque("tete", "museau", "machoire", flou=3)
    c = mele(c, (.62, .60, .56), te * rampe(-np.abs(b), -.22, -.10) * rampe(t, .0, .06) * .8 if np.ptp(b) > .5 else 0 * te)
    c = mele(c, (.30, .15, .06), np.maximum(te * rampe(-t, -.02, .08), P.moyenne((P.est("jambe", "pied") & (P.V[:, 2] < .26)) * 1., 9)[:, 0]) * .8)
    return mele(c, (.62, .59, .54), P.masque("pied", "doigt", flou=9) * rampe(-P.V[:, 2], -.075, -.030) * .85)


def m_mouffette(P, c):
    x, y, z = P.V.T
    a, b, t = P.rep
    v = np.exp(-((np.abs(y) - .026) / .014) ** 2) * (z > P.dim["zh"] + .2 * P.dim["k"]) * P.masque("corps", "cou", "epaule", "cuisse", flou=2)
    te = P.masque("tete", "museau", flou=2)
    return mele(c, (.74, .72, .68), np.maximum.reduce([v, te * (np.abs(b) < .12) * (t > .05) * (a > .2), P.est("queue") * (np.abs(y) > .012) * .8, P.est("cou") * (np.abs(y) < .03) * (z > P.dim["ze"] + .5 * P.dim["k"])]))


def m_opossum(P, c):
    a, b, t = P.rep
    te = P.masque("tete", "museau", "machoire", flou=4)
    c = mele(c, (.055, .045, .040), te * np.exp(-((a - .46) / .10) ** 2 - ((np.abs(b) - .62) / .30) ** 2) * .85)
    q = P.est("queue") & (P.V[:, 0] < P.dim["xh"] - .10)
    c[q] = np.where((np.sin(P.V[q, 0] * 900) > 0)[:, None], [[.42, .28, .23]], [[.34, .22, .18]])
    return c


def m_ours(P, c):
    a, b, t = P.rep
    return mele(c, (.20, .115, .06), P.masque("tete", "museau", "machoire", flou=8) * rampe(a, .58, .72))


def m_renard(P, c):
    x, y, z = P.V.T
    a, b, t = P.rep
    H = P.dim["H"]
    c = mele(c, (.38, .165, .055), np.maximum(P.masque("cou", "jambe", "oreille", flou=10) * .8, P.moyenne(((z < P.dim["ze"] - .2 * P.dim["k"]) & P.est("corps", "epaule", "cuisse")) * 1., 12)[:, 0] * .8))
    te = P.masque("tete", "museau", "machoire", flou=4)
    c = mele(c, (.70, .66, .60), te * np.maximum(rampe(-t, .03, .10), np.exp(-((a - .70) / .10) ** 2 - ((np.abs(b) - .5) / .25) ** 2)))
    c = mele(c, (.03, .025, .022), te * np.exp(-((a - .76) / .06) ** 2) * (np.abs(b) > .22) * (t > -.06))
    return mele(c, (.025, .022, .02), P.est("queue") * np.maximum(rampe(-x, -(P.dim["xh"] - .24), -(P.dim["xh"] - .28)), (z > P.dim["zh"] + .0 - .25 * (P.dim["xh"] - x)) * .7))


def r_tatou(P):
    """Cuirasse : neuf bandes mobiles, boucliers à petites plaques, écailles des pattes et de la queue."""
    x, y, z = P.V.T
    q = P.dim
    c = P.masque("corps", "epaule", "cuisse", flou=2) * rampe(z, q["ze"] - .55 * q["k"], q["ze"] - .35 * q["k"])
    s = (x - q["xh"]) / q["L"]
    milieu = (s > .26) & (s < .80)
    bande = np.abs(((s - .26) / .06) % 1 - .1)
    d, _ = cellules(P.V, 130.)
    f, _ = cellules(P.V, 210.)
    P.bosse(c * np.where(milieu, .0030 * rampe(bande, 0, .16) + .0012 * rampe(1 - ((s - .26) / .06) % 1, 0, .9), .0026) + .0011 * rampe(d, 0, .22) * c * ~milieu + .0007 * rampe(f, 0, .2) * (1 - c) * P.masque("queue", "jambe", "tete", "pied", flou=1))
    P.creux_ = np.where(milieu, rampe(bande, 0, .13), rampe(d, 0, .18)) * c + (1 - c)


def c_tatou(P):
    x, y, z = P.V.T
    c = np.tile(A3(.20, .160, .125), (len(x), 1)).astype(float)
    c = mele(c, (.36, .25, .20), 1 - P.masque("corps", "epaule", "cuisse", flou=2) * rampe(z, P.dim["ze"] - .55 * P.dim["k"], P.dim["ze"] - .3 * P.dim["k"]))
    c = mele(c, (.40, .24, .20), P.est("oreille"))
    return c * (.35 + .65 * P.creux_)[:, None]


# ---------------------------------------------------------------- reptiles et batraciens
def neuf(seed=1):
    import bayou_nature as NA
    NA.matieres()
    return NA.Bete(seed)


def echelle(o, e):
    import mathutils
    o.data.transform(mathutils.Matrix.Scale(e, 4))
    if "tete" in o:
        o["tete"] = [v * e for v in o["tete"]]
    return o


def alligator():
    """Alligator d'Amérique de 3 m, ligne d'eau en z = 0 ; pattes écartées, queue à double crête, cuirasse carénée."""
    M = neuf(41)
    yc = lambda x: .20 * math.sin((x + .30) * 2.1) * max(0, -x - .35) ** .9
    S = Sculpture((-2.02, -.62, -.34), (1.22, .62, .24), .0068)
    X = [(-1.98, -.10, .006, .012), (-1.6, -.10, .016, .055), (-1.2, -.10, .040, .085), (-.85, -.10, .085, .105), (-.55, -.10, .135, .120), (-.25, -.10, .195, .135), (.05, -.10, .215, .140), (.30, -.095, .185, .125), (.48, -.075, .125, .095), (.62, -.060, .118, .078)]
    S.tube([(x, yc(x), z, w, h) for x, z, w, h in X], .05, "corps", n=40)
    S.tube([(.56, 0, -.045, .130, .070), (.70, 0, -.030, .150, .062), (.84, 0, -.035, .112, .046), (.98, 0, -.040, .096, .036), (1.10, 0, -.040, .086, .032), (1.165, 0, -.042, .058, .024)], .045, "tete", n=26)
    S.tube([(.54, 0, -.085, .125, .040), (.72, 0, -.085, .132, .034), (.90, 0, -.080, .092, .024), (1.14, 0, -.075, .064, .016)], .02, "machoire", n=20)
    S.oeuf((.655, 0, .018), (.085, .080, .022), .03, "tete")
    S.oeuf((.735, .066, .030), (.046, .026, .030), .022, "arcade", True)
    S.oeuf((1.115, .024, -.012), (.032, .022, .017), .015, "narine", True)
    S.oeuf((1.122, .024, .004), (.010, .006, .010), .005, "x", True, creuse=True)
    C = [(.60, .148, -.066), (.70, .160, -.058), (.78, .138, -.070), (.88, .112, -.058), (.96, .104, -.066), (1.06, .096, -.056), (1.13, .074, -.062), (1.175, .03, -.060)]
    S.tube([(*q, .0062) for q in C], .010, "x", True, n=40, creuse=True)
    for x0, (y0, y1, y2), av in ((.33, (.15, .30, .34), 1), (-.36, (.14, .32, .33), -1)):
        for s in (1, -1):
            dx = .05 * s
            S.tube([(x0, s * y0, -.11, .062, .075), (x0 - .06 * av + dx, s * y1, -.15, .046, .055), (x0 + .05 + dx, s * y2, -.265, .030, .036), (x0 + .11 + dx, s * (y2 + .01), -.300, .040, .020)], .05, "jambe", haut=(1, 0, 0))
            for j in range(5 if av > 0 else 4):
                t = (j - 2) / 2
                S.tube([(x0 + .10 + dx, s * (y2 + .01) + .022 * t, -.302, .014, .014), (x0 + .19 + dx - .03 * t * t, s * (y2 + .02) + .062 * t, -.312, .009, .009)], .014, "doigt")
    # crêtes de la queue et rangées du dos
    for x in np.arange(-1.93, -.42, .052):
        for sy in ((0,) if x < -1.25 else (1, -1)):
            r = float(np.interp(x, [q[0] for q in X], [q[3] for q in X]))
            w = float(np.interp(x, [q[0] for q in X], [q[2] for q in X]))
            hh = .040 if x < -.8 else .026
            S.oeuf((x, yc(x) + sy * w * .42, -.10 + r * (1. if sy == 0 else .93) + hh * .25), (.030, .0085, hh * .8), .008, "crete", axe=(1, 0, .35))
    P = S.maillage(2, 1)
    x, y, z = P.V.T
    w = np.interp(x, [q[0] for q in X], [q[2] for q in X])
    v = (y - np.vectorize(yc)(x)) / w
    haut = rampe(P.N[:, 2], .15, .55)
    dos = haut * P.est("corps") * (x < .52) * (x > -1.3)
    a, b = (x / .058) % 1, (v * 3.6 + .5) % 1
    bord = np.minimum(np.minimum(a, 1 - a) * 2.2, np.minimum(b, 1 - b) * 2)
    carene = np.exp(-((b - .5) / .13) ** 2) * (1 - a) ** .7 * rampe(a, 0, .12)
    d, h_ = cellules(P.V * [1, 1, 1.4], 42.)
    f, _ = cellules(P.V, 95.)
    te = P.masque("tete", "machoire", "arcade", flou=3)
    flanc = (1 - dos) * (1 - te)
    P.bosse(dos * (.0075 * rampe(bord, .02, .30) + .017 * carene) + flanc * (.0045 * rampe(d, 0, .22) + .0012 * rampe(f, 0, .2)) + te * (.0022 * rampe(d, 0, .15) + .0016 * bruit(P.V, 55) + .0010 * bruit(P.V, 130, 3)))
    c = np.tile(A3(.050, .050, .034), (len(x), 1)).astype(float)
    c = c * (1 + .55 * bruit(P.V, 9)[:, None]) * (1 + .3 * bruit(P.V, 60, 4)[:, None])
    c = mele(c, (.115, .100, .058), np.maximum(rampe(np.sin(x * 15 + 1.5 * bruit(P.V, 4)), .55, .95) * (1 - te) * .75, 0))
    c = mele(c, (.36, .33, .22), rampe(-P.N[:, 2], -.10, .45) * rampe(-z, .055, .13))
    c = mele(c, (.33, .29, .18), te * rampe(-z, .062, .085) * .8)
    creux = np.minimum(np.where(dos > .5, rampe(bord, 0, .22), rampe(d, 0, .16)), 1)
    c = c * (.45 + .55 * creux)[:, None]
    c = mele(c, (.10, .16, .03), rampe(bruit(P.V, 7, 9), .22, .42) * haut * .45)                   # algues, lentilles d'eau collées
    M.plan(P.V, P.F, np.clip(c, 0, 1), 1)
    for s in (1, -1):
        oeil(M, (.742, s * .083, .034), .0175, (.42, .34, .10), (.35, s, .25), .62, True)
        Cc = courbe([(*q, 0) for q in C], 27)[2:-1, :3]
        for k, q in enumerate(Cc):
            l = (.010 + .010 * M.r.random()) * (1.5 if k in (8, 9, 17) else 1)
            t = -1 if k % 2 else 1
            M.fil([q * [1, s, 1] + [0, s * .001, .002 * t], q * [1, s, 1] + [0, s * .004, -l * .55 * t], q * [1, s, 1] + [0, s * .002, -l * t]], [.0042, .0030, .0005], (.62, .56, .40), 1, 7)
    o = M.fini("alligator")
    o["tete"] = [.84, 0, 0]
    return o


def tortue():
    """Tortue de Floride (carapace de 28 cm), cou tendu au soleil ; ventre en z = 0,015."""
    M = neuf(42)
    S = Sculpture((-.21, -.17, -.004), (.27, .17, .15), .0021)
    S.oeuf((0, 0, .040), (.146, .112, .066), .012, "dos")
    S.tube([(-.152, 0, .038, .060, .012), (-.08, 0, .036, .108, .013), (.05, 0, .036, .110, .013), (.142, 0, .040, .062, .012)], .014, "bord")
    S.oeuf((0, 0, .030), (.128, .088, .016), .010, "ventre")
    S.oeuf((.150, 0, .052), (.05, .040, .014), .010, "x", creuse=True)
    S.tube([(.09, 0, .045, .026, .022), (.150, 0, .060, .0215, .019), (.188, 0, .082, .0195, .0175), (.206, 0, .090, .0215, .019)], .006, "cou")
    S.oeuf((.222, 0, .094), (.029, .0205, .0175), .010, "tete", axe=(1, 0, -.12))
    S.oeuf((.246, 0, .090), (.013, .0125, .0100), .010, "tete")
    S.tube([(.256, .003, .085, .0010), (.240, .0150, .0835, .0010), (.222, .0195, .0850, .0010)], .002, "x", True, creuse=True)
    S.oeuf((.233, .0165, .0985), (.0062, .0030, .0056), .003, "x", True, creuse=True)
    for x0, av in ((.088, 1), (-.092, -1)):
        for s in (1, -1):
            e = .012 * s * av
            S.tube([(x0, s * .070, .034, .022, .017), (x0 + .034 * av + e, s * .122, .028, .0185, .014), (x0 + .046 * av + e, s * .146, .012, .0165, .0075)], .010, "patte")
            for j in range(5):
                t = (j - 2) / 2
                b = np.array([x0 + (.060 - .006 * t * t) * av + .014 * t + e, s * (.164 - .004 * abs(t)), .007])
                S.tube([(x0 + .046 * av + e + .009 * t, s * .146, .011, .0050), (*b, .0040)], .006, "doigt")
                M.fil([b, b + [.007 * av, s * .006, .0], b + [.013 * av, s * .010, -.004]], [.0019, .0013, .0002], (.05, .04, .03), 1, 6)
    S.tube([(-.135, 0, .030, .010), (-.165, .010, .018, .006), (-.190, .022, .010, .0015)], .006, "queue")
    P = S.maillage(2, 1)
    x, y, z = P.V.T
    cen = np.array([(-.115, 0), (-.062, 0), (0, 0), (.060, 0), (.112, 0)] + [(q, s * .066) for q in (-.092, -.033, .030, .088) for s in (1, -1)])
    dd = np.sort(np.linalg.norm((P.V[:, None, :2] - cen[None]) * [1., 1.05], axis=2), 1)
    g = dd[:, 1] - dd[:, 0]
    an, ray = np.arctan2(y / .112, x / .146), np.sqrt((x / .146) ** 2 + (y / .112) ** 2)
    marge = rampe(ray, .845, .86)
    ga = np.abs(((an / (2 * math.pi) * 24) % 1) - .5) * .024
    g = np.where(marge > .5, np.minimum(ga, np.abs(ray - .85) * .10), np.minimum(g, np.abs(ray - .85) * .10))
    co = P.est("dos", "bord") * rampe(P.N[:, 2], -.05, .25)
    anneau = np.sin(dd[:, 0] * 950)
    P.bosse(-co * .0014 * (1 - rampe(g, 0, .0030)) + co * .00022 * anneau - (1 - co) * .0005 * (1 - rampe(cellules(P.V, 260.)[0], 0, .2)) * P.est("cou", "patte", "queue"))
    c = np.tile(A3(.075, .082, .034), (len(x), 1)).astype(float) * (1 + .35 * bruit(P.V, 34)[:, None])
    c = mele(c, (.34, .30, .07), co * rampe(np.sin(y * 330 + 3 * bruit(P.V, 22)), .72, .95) * .55)
    c = mele(c, (.020, .020, .012), co * (1 - rampe(g, .0004, .0035)) * .85)
    c = mele(c, (.09, .14, .03), co * rampe(bruit(P.V, 17, 5), .15, .4) * .6)
    c = mele(c, (.55, .42, .10), P.est("ventre") * 1. + P.est("bord") * rampe(-P.N[:, 2], .1, .5))
    ch = P.est("cou", "tete", "patte", "doigt", "queue")
    ligne = np.sin(np.where(P.est("cou", "tete"), np.arctan2(y, z - .078 - (x - .15) * .3) * 9.5, (y * .7 + x) * 520))
    c = mele(c, mele(np.tile(A3(.050, .070, .030), (len(x), 1)), (.52, .50, .10), rampe(ligne, .45, .8)), ch * 1.)
    c = mele(c, (.62, .045, .015), P.est("cou", "tete") * np.exp(-((x - .207) / .013) ** 4 - ((z - .0945) / .0050) ** 4) * (np.abs(y) > .008))
    M.plan(P.V, P.F, np.clip(c, 0, 1), 1)
    for s in (1, -1):
        oeil(M, (.233, s * .0155, .0985), .0055, (.42, .46, .09), (.3, s, .1), .42)
        M.boule((.2585, s * .0028, .0925), .0010, (.01, .01, .01))
    o = M.fini("tortue")
    o["tete"] = [.20, 0, .085]
    return o


def grenouille(c, ventre, taille=.06, rainette=True, crapaud=False):
    """Grenouille assise, cuisses repliées ; sculptée pour une longueur de 1 puis réduite. Rainette : ventouses et bande claire du flanc."""
    M = neuf(int(taille * 1000))
    S = Sculpture((-.58, -.72, -.012), (.66, .72, .66), .0088)
    S.tube([(-.44, 0, .15, .09, .08), (-.30, 0, .235, .19, .15), (-.10, 0, .315, .245, .185), (.10, 0, .365, .235, .175), (.28, 0, .395, .205, .125), (.42, 0, .400, .140, .082), (.505, 0, .390, .060, .045)], .06, "corps")
    S.oeuf((.02, 0, .24), (.27, .22, .15), .08, "ventre")
    S.oeuf((.275, .150, .478), (.082, .066, .072), .045, "paupiere", True, (1, .2, 0))
    S.oeuf((.290, .205, .492), (.050, .035, .045), .015, "x", True, (1, .2, 0), True)
    S.tube([(.512, 0, .366, .0085), (.44, .110, .358, .0085), (.32, .190, .345, .0085), (.20, .218, .325, .0085)], .015, "x", True, creuse=True)
    S.oeuf((.150, .228, .400), (.034, .010, .034), .008, "tympan", True, (1, -.1, 0))
    for s in (1, -1):
        S.tube([(-.31, s * .13, .20, .085, .085), (-.14, s * .28, .215, .098, .105), (.09, s * .385, .165, .070, .078)], .045, "cuisse")
        S.tube([(.10, s * .395, .155, .060, .066), (-.10, s * .425, .120, .064, .070), (-.31, s * .385, .062, .036, .042)], .018, "cuisse")
        S.tube([(-.31, s * .385, .052, .034, .036), (-.10, s * .455, .030, .030, .026), (.02, s * .485, .024, .034, .020)], .022, "pied")
        for j in range(5):
            a = (-.75 + .36 * j) * s
            l = (.13, .18, .25, .20, .14)[j]
            b = np.array([.01 + l * math.cos(a), s * .485 + l * math.sin(a), .017])
            S.tube([(.01, s * .485, .022, .016), (*(np.array([.01, s * .485, .02]) * .5 + b * .5), .0125), (*b, .0115)], .014, "doigt")
            if rainette:
                S.oeuf(b + [.012 * math.cos(a), .012 * math.sin(a), 0], (.027, .025, .014), .010, "doigt", axe=(math.cos(a), math.sin(a), 0))
        S.tube([(.17, s * .175, .285, .062, .066), (.13, s * .325, .185, .045, .048), (.225, s * .315, .060, .030, .032), (.255, s * .300, .026, .034, .020)], .040, "bras")
        for j in range(4):
            a = (-.85 + .55 * j) * s - .25 * s
            b = np.array([.255 + .115 * math.cos(a), s * .300 + .115 * math.sin(a), .017])
            S.tube([(.250, s * .300, .022, .0150), (*b, .0115)], .012, "doigt")
            if rainette:
                S.oeuf(b, (.028, .026, .014), .010, "doigt")
    P = S.maillage(2, 1)
    x, y, z = P.V.T
    grain = rampe(cellules(P.V, 34. if not crapaud else 17.)[0], 0, .35)
    des = rampe(P.N[:, 2], -.25, .35)
    P.bosse((.0016 if rainette else .0022 if not crapaud else .015) * grain * (.35 + .65 * (1 - des) if rainette else 1.))
    k = np.tile(A3(*c), (len(x), 1)).astype(float) * (1 + .30 * bruit(P.V, 6)[:, None] + .15 * bruit(P.V, 30, 3)[:, None])
    k = mele(k, ventre, P.moyenne(((P.N[:, 2] < -.05) & P.est("corps", "ventre", "cuisse", "bras") | (z < .33) & (x > .28) & P.est("corps")) * 1., 8)[:, 0])
    if rainette:                                          # bande crème de la lèvre à la hanche
        lig = .350 - .10 * rampe(-x, -.15, .35)
        k = mele(k, (.80, .78, .56), P.est("corps", "ventre") * np.exp(-((z - lig) / .020) ** 4) * (x > -.30) * (x < .44))
    else:
        t = rampe(bruit(P.V, 5.5, 8), .10, .22) * des
        k = mele(k, np.asarray(c) * .35, t * .85)
        k = mele(k, np.asarray(c) * .35, P.est("cuisse", "bras") * rampe(np.sin(x * 26), .35, .65) * des * .8)
    k = mele(k, np.asarray(c) * (.8 if rainette else .55), P.est("tympan") * 1.)
    M.plan(P.V, P.F, np.clip(k * (.90 + .10 * grain)[:, None], 0, 1), 1)
    for s in (1, -1):
        oeil(M, (.288, s * .168, .490), .056, (.50, .33, .07), (.25, s, .12), .80, "h")
        M.boule((.488, s * .034, .412), .0055, (.01, .01, .01))
    o = M.fini("grenouille")
    o["tete"] = [.30, 0, .40]
    return echelle(o, taille)


def serpent(c, bande, L=1., r=.022, love=True):
    """Serpent lové ou qui ondule : écailles en losanges carénés, tête en triangle, langue."""
    M = neuf(int(L * 100) + love)
    n, m = int(520 * max(1, L)), 56
    f = np.linspace(0, 1, n)
    if love:
        a = 2 * math.pi * 2.6 * f
        R = r * (2.2 + 7.2 * (1 - f) ** .9)
        C = np.stack([R * np.cos(a), R * np.sin(a), r * .95 + r * 1.5 * rampe(f, .55, .9) + r * 1.6 * rampe(f, .9, 1.)], 1)
    else:
        C = np.stack([L * (f - .5), L * .075 * np.sin(f * 15) * (1 - .45 * f), r * .9 + r * .9 * rampe(f, .90, 1.)], 1)
    T = unite(np.gradient(C, axis=0))
    rr = r * np.interp(f, [0, .04, .25, .6, .88, .935, .945, .965, .985, 1], [.05, .22, .75, 1, .72, .55, .72, .92, .62, .10])
    W = unite(np.cross((0, 0, 1), T))
    U = np.cross(T, W)
    t = np.linspace(0, 2 * math.pi, m, endpoint=False)
    s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    tt, ss = np.meshgrid(t, s_)
    te = (f > .945)[:, None]
    pas = r * .30
    q1, q2 = ss / pas * .5 + tt / (2 * math.pi) * 14, ss / pas * .5 - tt / (2 * math.pi) * 14
    e = np.minimum(np.minimum(q1 % 1, 1 - q1 % 1), np.minimum(q2 % 1, 1 - q2 % 1))
    ven = np.cos(tt - 1.5 * math.pi) > .72                       # grandes plaques du ventre
    e = np.where(ven, np.minimum((ss / pas) % 1, .5), e)
    h = r * .075 * rampe(e, 0, .20) * ~te + r * .045 * np.exp(-(((q1 - q2) % 1 - .5) / .12) ** 2) * ~ven * ~te
    pl = np.where(te, .72, .90)
    ray = rr[:, None] + h * np.minimum(1, rr / (r * .5))[:, None]
    V = C[:, None] + W[:, None] * (np.cos(tt) * ray * np.where(te, 1.12, 1.02))[..., None] + U[:, None] * (np.sin(tt) * ray * pl)[..., None]
    F = [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(n - 1) for j in range(m)]
    dos = np.sin(tt)
    k = np.tile(np.asarray(c, float), (n, m, 1)) * (1 + .18 * np.sin(q1 * 2.1) * np.sin(q2 * 1.7))[..., None]
    sel = rampe(np.sin(ss / r * .85) + .5 * np.abs(np.cos(tt)), .25, .55)
    k = k * (1 - sel[..., None]) + np.asarray(bande)[None, None] * sel[..., None]
    k = np.where((dos < -.70)[..., None], A3(.42, .38, .27), k) * (.45 + .55 * rampe(e, 0, .15) * ~te + .55 * te)[..., None]
    k = np.where((te & (np.abs(tt - math.pi / 2) > 1.05) & (np.abs(tt - math.pi / 2) < 1.35))[..., None], A3(.03, .022, .016), k)
    M.plan(V.reshape(-1, 3), F, np.clip(k.reshape(-1, 3), 0, 1), 1)
    i = int(n * .972)
    for s in (1, -1):
        oeil(M, C[i] + W[i] * s * rr[i] * .86 + U[i] * rr[i] * .42, r * .17, (.45, .33, .08), W[i] * s + T[i] * .35, .5, True)
        b = C[-1] - U[-1] * r * .08
        M.fil([b, b + T[-1] * r * .9, b + T[-1] * r * 1.35 + W[-1] * s * r * .25 + U[-1] * r * .1], [r * .035, r * .03, r * .008], (.05, .01, .01), 0, 5)
    o = M.fini("serpent")
    o["tete"] = [float(v) for v in C[i]]
    return o


def lezard(c, taille=.16, tachete=None):
    """Anole (fanon rose déployé) ou salamandre (tachete : couleur des selles, peau lisse, sans fanon). Longueur 1 puis réduite."""
    M = neuf(int(taille * 1000) + 5)
    S = Sculpture((-.60, -.24, -.008), (.46, .24, .20), .0042)
    mou = tachete is not None
    S.tube([(-.56, .06, .012, .003, .003), (-.40, .03, .016, .010, .011), (-.20, -.02, .030, .018, .020), (-.05, 0, .045, .030, .028), (.08, 0, .055, .037, .034), (.18, 0, .068, .028, .027), (.25, 0, .082, .021, .021)], .02, "corps", n=30)
    if mou:
        S.tube([(.24, 0, .062, .034, .024), (.32, 0, .060, .040, .023), (.40, 0, .055, .022, .014)], .02, "tete")
    else:
        S.tube([(.24, 0, .086, .024, .023), (.30, 0, .092, .029, .022), (.345, 0, .086, .019, .014), (.385, 0, .081, .009, .007)], .015, "tete")
    S.oeuf((.315, .024, .098 if not mou else .072), (.013, .009, .012), .008, "paupiere", True)
    for x0, av in ((.16, 1), (-.07, -1)):
        for s in (1, -1):
            e = .02 * s * av
            S.tube([(x0, s * .020, .050, .014), (x0 - .035 * av + e, s * .085, .058, .010), (x0 + .012 * av + e, s * .120, .012, .0065)], .012, "jambe")
            for j in range(4 if mou and av > 0 else 5):
                a = (-.9 + .45 * j)
                b = np.array([x0 + .012 * av + e + .042 * math.cos(a) , s * (.120 + .042 * abs(math.sin(a)) * (1 if a > 0 else -.6)), .004])
                S.tube([(x0 + .012 * av + e, s * .120, .009, .0045), (*b, .0036)], .005, "doigt")
    P = S.maillage(2, 1)
    x, y, z = P.V.T
    if not mou:
        P.bosse(.0011 * rampe(cellules(P.V, 95.)[0], 0, .25))
    k = np.tile(np.asarray(c, float), (len(x), 1)) * (1 + .22 * bruit(P.V, 12)[:, None])
    k = mele(k, (.62, .66, .46) if not mou else (.05, .05, .055), P.moyenne((P.N[:, 2] < -.2) * 1., 6)[:, 0])
    if mou:
        k = mele(k, tachete, rampe(np.sin(x * 38 + 1.5 * bruit(P.V, 9)), .30, .55) * rampe(P.N[:, 2], -.1, .3))
    M.plan(P.V, P.F, np.clip(k, 0, 1), 1)
    if not mou:                                            # fanon
        A = np.linspace(0, math.pi, 14)
        V = [(.235, 0, .072)] + [(.215 + .075 * math.cos(a), .0015 * math.sin(7 * a), .070 - .072 * math.sin(a)) for a in A]
        M.plan(V, [(0, i, i + 1) for i in range(1, 14)], [(.70, .16, .16)] + [(.72, .20 + .1 * (i % 2), .20) for i in range(14)], 0)
    for s in (1, -1):
        oeil(M, (.317, s * .0275, .099 if not mou else .073), .0085, (.10, .07, .04), (.2, s, .1), .5)
    o = M.fini("lezard")
    o["tete"] = [.28, 0, .08]
    return echelle(o, taille / .98)


# ---------------------------------------------------------------- oiseaux
PROFIL = np.array([.34, .78, 1., .94, .52, .10])           # largeur d'une plume de la base à la pointe


def plumes(M, A, E, N, L, W, C, creux=.10, leve=.0, bord=.12, mat=0, peau=None, jeu=0.):
    """Plumes en une fois : base A, direction E, normale N, longueur L, demi-largeur W, couleur C ; rachis clair, lame bombée, bout rond."""
    A, E, N = (np.atleast_2d(np.asarray(v, float)) for v in (A, E, N))
    n = len(A)
    L, W = np.broadcast_to(np.asarray(L, float), (n,))[:, None], np.broadcast_to(np.asarray(W, float), (n,))[:, None]
    C = np.broadcast_to(np.asarray(C, float), (n, 3))
    E = unite(E - N * (E * N).sum(1)[:, None])
    T = np.cross(N, E)
    f = np.linspace(0, 1, len(PROFIL))
    X, K = [], []
    for q, w in zip(f, PROFIL):
        o = A + E * L * q + N * L * (leve * q - creux * .5 * q * q)
        if peau is not None:                 # la plume épouse le corps au lieu de s'y enfoncer ou de flotter
            o = peau.colle(o, L[:, 0] * (.012 + .040 * q) + jeu, L[:, 0] * .22)
        for s in (-1, 0, 1):
            X.append(o + T * W * w * s - N * W * w * abs(s) * .22)
            K.append(C * ((.62 + .38 * min(1, q * 2.2)) * (1. if s else 1.05) + (bord if s else 0) * q))
    X, K = np.stack(X, 1).reshape(-1, 3), np.stack(K, 1).reshape(-1, 3)
    m = 3 * len(PROFIL)
    b = np.array([[3 * i + j, 3 * i + j + 1, 3 * i + j + 4, 3 * i + j + 3] for i in range(len(PROFIL) - 1) for j in range(2)])
    M.plan(X, [tuple(q) for q in (np.arange(n)[:, None, None] * m + b[None]).reshape(-1, 4).tolist()], np.clip(K, 0, 1), mat)


def plumage(M, P, coul, sens, lon, n=5200, large=.36, leve=.035, var=.10, coupe=1e-5):
    """Plumes de contour en tuiles, réparties à peu près régulièrement ; lon : longueur par sommet (0 : peau nue)."""
    a, b, c, d = (P.V[P.F4[:, k]] for k in range(4))
    A = (np.linalg.norm(np.cross(b - a, c - a), axis=1) + np.linalg.norm(np.cross(c - a, d - a), axis=1)) / 2
    lf = lon[P.F4].mean(1)
    pr = A * (lf > coupe) / np.maximum(lf, .15 * lf.max()) ** 1.5
    n = int(n * DENSITE)
    i = M.r.choice(len(A), 3 * n, p=pr / pr.sum())
    p, l = P.V[P.F4[i]].mean(1), lf[i]
    g = np.floor(p / (l[:, None] * .20)).astype(int)                       # au plus une plume par case
    _, u = np.unique(g @ np.array([73856093, 19349663, 83492791]), return_index=True)
    u = M.r.permutation(u)[:2 * n]
    i, p, l = i[u], p[u], l[u]
    N, E = unite(P.N[P.F4[i]].mean(1)), sens[P.F4[i]].mean(1) + M.r.normal(0, .05, (len(i), 3))
    l = l * M.r.uniform(.88, 1.12, len(i))
    plumes(M, p - N * l[:, None] * .02, E, N, l, l * large, coul(p) * M.r.uniform(1 - var, 1 + var, (len(i), 1)), .10, leve + .02, peau=P)


def pied(M, b, s, u, c, av=0., palme=False, zyg=False):
    """Pied d'oiseau en b (cheville au sol) : trois doigts devant, un derrière, griffes."""
    D = []
    for t in ((-.45, 0., .45, 3.14) if not zyg else (-.2, .25, 2.9, 3.4)):
        l = u * (.62 if t > 2 else 1. if t == 0 else .88)
        e = np.array([math.cos(t + av), math.sin(t + av), 0])
        q = [b + [0, 0, .10 * u], b + e * l * .30 + [0, 0, .115 * u], b + e * l * .62 + [0, 0, .055 * u], b + e * l * .92 + [0, 0, .05 * u]]
        M.fil(courbe(q, 9), np.array([.066, .060, .066, .050, .058, .046, .052, .042, .034]) * u, c, 1, 7)
        M.fil([b + e * l * .90 + [0, 0, .06 * u], b + e * l * 1.04 + [0, 0, .06 * u], b + e * l * 1.14 + [0, 0, .008 * u]], [.026 * u, .018 * u, .003 * u], (.03, .026, .022), 1, 5)
        D.append(b + e * l * .9 + [0, 0, .045 * u])
    if palme:
        o = b + [0, 0, .07 * u]
        M.plan([o, D[0], (D[0] + D[1]) / 2 * .93 + o * .07, D[1], (D[1] + D[2]) / 2 * .93 + o * .07, D[2]], [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5)], np.asarray(c) * .85, 1)


def aile_pliee(M, ep, bout, y_, haut, L, coul, seed=0, long=1., peau=None):
    """Aile repliée : deux rangs de couvertures, secondaires puis primaires qui se recouvrent, des deux côtés. ep : épaule ; bout : pointe de l'aile (y > 0) ; haut : normale vers le dos."""
    ep, bout = np.asarray(ep, float), np.asarray(bout, float)
    e = unite(bout - ep)
    for s in (1, -1):
        m = np.array([1, s, 1])
        for rang, (n, f0, f1, dl, l, w, dn) in enumerate(((7, .30, .52, .10, .74, .050, .000), (10, .10, .46, .30, .50, .056, .006), (12, .02, .52, .42, .30, .048, .012), (13, -.02, .46, .50, .20, .042, .017))):
            f = np.linspace(0, 1, n)
            v = np.linspace(-.24, .16, n) if rang else np.linspace(-.20, -.02, n)
            a = ep + e * L * (f0 + (f1 - f0) * (f if rang == 0 else 1 - f) * .55)[:, None] + np.asarray(haut) * (v * L * (.62 if rang else .7))[:, None]
            nor = unite(np.asarray(y_) + np.asarray(haut) * (v * 1.6)[:, None])
            a = a + nor * (dn * L + .010 * L * f)[:, None]
            dr = e + np.asarray(haut) * (-.10 * v)[:, None]
            lg = np.full(n, l * L) * (long if rang == 0 else 1) * (.80 + .20 * f)
            a = a if rang else a + e * L * .02
            plumes(M, a * m, dr * m, nor * m, lg, w * L, coul((a + e * lg[:, None] * .5) * m) * (.80 if rang == 0 else 1.) * M.r.uniform(.92, 1.08, (n, 1)), .05, 0., .22, peau=peau, jeu=(dn + .012) * L + .010 * L * f)


def oiseau(nom, L, couleur, bec, cbec, queue=.45, huppe=0., inc=.75, gros=1., aile=None, seed=1, patte=None, cpat=(.02, .017, .015), crochet=.25, iris=(.05, .03, .02), palme=False, fort=1.):
    """Oiseau posé de longueur L (bec à queue) : même signature que l'ancien `bayou_nature.oiseau`, corps sculpté et plumage en tuiles."""
    M, u = neuf(seed), L
    if patte is None:                      # robes réglées pour des pattes plus hautes : on décale la lecture
        patte, k_, a_ = .21, couleur, aile
        couleur = lambda P: k_(np.asarray(P) + [0, 0, .14 * L])
        aile = a_ and (lambda P: a_(np.asarray(P) + [0, 0, .14 * L]))
    d = np.array([math.cos(inc), 0, math.sin(inc)])
    up = np.array([-d[2], 0, d[0]])
    o = np.array([0, 0, patte * u + .12 * u * gros])
    p = lambda s, k=0., y=0.: o + d * s * u + up * k * u + np.array([0, y * u, 0])
    g = gros
    t = p(.31) + [.03 * u, 0, .05 * u]
    hu = np.array([0, 0, 1.])
    ext = np.array([p(-.45), p(.2), t, o]) 
    S = Sculpture((ext[:, 0].min() - .12 * u, -.24 * u * g, -.004), (ext[:, 0].max() + .20 * u, .24 * u * g, ext[:, 2].max() + (.16 + huppe) * u), .0085 * u)
    S.tube([(*p(-.36, .015), .022 * u, .020 * u), (*p(-.22, .005), .070 * u * g, .062 * u * g), (*p(-.06, -.012 * g), .110 * u * g, .108 * u * g), (*p(.08, -.012 * g), .116 * u * g, .122 * u * g), (*p(.20, .004), .090 * u * g, .100 * u * g), (*(p(.29) * .55 + t * .45), .068 * u * g, .076 * u * g)], .05 * u, "corps", haut=up)
    S.oeuf(t + [.004 * u, 0, .008 * u], (.078 * u * g, .064 * u * g, .066 * u * g), .045 * u, "tete")
    S.oeuf(t + [.050 * u * g, 0, -.002 * u], (.046 * u * g, .036 * u * g * fort, .036 * u * g * fort), .03 * u, "tete")
    if huppe:
        S.tube([(*(t + [.030 * u, 0, .050 * u]), .026 * u, .020 * u), (*(t + [-.035 * u, 0, (.070 + huppe * .35) * u]), .018 * u, .016 * u), (*(t + [-.095 * u, 0, (.075 + huppe * .55) * u]), .004 * u, .004 * u)], .03 * u, "huppe")
    for s in (1, -1):
        S.tube([(*p(-.03, -.07, s * .055), .036 * u * g, .040 * u * g), (*(o + [.012 * u, s * .050 * u, -.105 * u * g]), .014 * u, .015 * u)], .03 * u, "cuisse")
    oe = t + np.array([.034 * u * g, .0535 * u * g, .016 * u])
    S.oeuf(oe + [0, .012 * u, 0], (.021 * u, .014 * u, .021 * u), .010 * u, "x", True, creuse=True)
    P = S.maillage(3)
    x, y, z = P.V.T
    sens = np.tile(-d - .10 * up, (len(x), 1))
    te = P.est("tete")
    v = P.V[te] - (t + [.075 * u * g, 0, 0])
    sens[te] = unite(v) * .9 - d * .5
    if huppe:
        sens[P.est("huppe")] = unite([-.75, 0, .45])
    sens[P.est("cuisse")] = (-.15, 0, -1)
    sens = P.moyenne(sens, 10)
    lon = np.full(len(x), .088 * u)
    lon[te] = .036 * u
    lon[P.est("huppe")] = .060 * u
    lon[P.est("cuisse")] = .050 * u
    lon = P.moyenne(lon, 12)[:, 0]
    db = np.linalg.norm(P.V - (t + [.092 * u * g, 0, -.004 * u]), axis=1)
    lon *= .42 + .58 * rampe(db, .03 * u, .10 * u)
    lon[np.linalg.norm(np.abs(P.V) - np.abs(oe), axis=1) < .024 * u] = 0
    M.plan(P.V, P.F, couleur(P.V) * .62, 0)
    plumage(M, P, couleur, sens, lon)
    ca = aile or couleur
    aile_pliee(M, p(.17, .012, .100 * g), p(-.36, .030, .040 * g), np.array([-.08 * d[0], 1., .10]), up, .56 * u, ca, peau=P)
    n = 11                                    # queue : rectrices en éventail, les centrales dessus
    k = np.linspace(-1, 1, n)
    k = k[np.argsort(-np.abs(k))]
    a = np.tile(p(-.27, .028), (n, 1)) + np.stack([0 * k, k * .016 * u, 0 * k], 1) + up * (.010 * u * (1 - np.abs(k)))[:, None]
    lq = queue * u * (1.06 - .10 * np.abs(k))
    ed = -d + np.stack([0 * k, k * .14, 0 * k], 1)
    plumes(M, a, ed, np.tile(up, (n, 1)), lq, .030 * u, ca(a + ed * lq[:, None] * .5) * .85, .04, 0., .18)
    # bec : deux mandibules, arête, crochet, narine
    b = t + [.070 * u * g, 0, .001 * u]
    lb, hb = bec * u, .030 * u * fort * (1 + .3 * (bec > .1)) * min(1.15, g)
    f = np.linspace(0, 1, 12)
    pr = (1 - f ** 1.7) ** .8
    M.fil(np.stack([b[0] + lb * f, 0 * f, b[2] + hb * .30 * (1 - f) - lb * crochet * .42 * f ** 3], 1), np.maximum(hb * .80 * pr, hb * .03), cbec, 1, 12)
    M.fil(np.stack([b[0] + lb * .90 * f, 0 * f, b[2] - hb * .42 * (1 - f) - lb * crochet * .22 * f ** 3], 1), np.maximum(hb * .56 * pr, hb * .03), np.asarray(cbec) * .82, 1, 10)
    for s in (1, -1):
        M.boule(b + [lb * .24, s * hb * .60, hb * .52], hb * .11, (.01, .01, .01))
        oeil(M, oe * [1, s, 1] - [0, s * .0060 * u, 0], .0185 * u, iris, (.30, s, .05), .55)
        h0, pi = o + [.012 * u, s * .050 * u, -.105 * u * g], np.array([.006 * u, s * .052 * u, 0.])
        M.fil(courbe([h0 + [0, 0, .02 * u], h0 * .5 + (pi + [0, 0, .008 * u]) * .5 + [-.012 * u, 0, 0], pi + [0, 0, .010 * u]], 9), np.array([.0125, .011, .0095, .009, .0105, .009, .0085, .0088, .010]) * u, cpat, 1, 8)
        pied(M, pi, s, .115 * u * (1 + .25 * palme), cpat, s * .10, palme)
    r_ = M.fini(nom)
    r_["tete"] = [float(q) for q in t]
    return r_


ROBES = {"f_plume": ((.80, .80, .77),) * 3, "f_heron": ((.21, .255, .32), (.42, .39, .36), (.10, .12, .16)), "f_spatule": ((.80, .40, .43), (.80, .73, .69), (.64, .09, .15)), "f_heronvert": ((.075, .125, .105), (.26, .080, .040), (.045, .085, .078))}
BECS = {"a_bec": (.75, .40, .03), "a_orange": (.62, .17, .04), "a_patte": (.02, .02, .018), "f_heron": (.30, .31, .27)}


def echassier(mats, pose_, ech=1., bec="droit"):
    """Héron, aigrette, ibis ou spatule, taille d'une grande aigrette (1 m) avant l'échelle ; pose « guet » ou « peche »."""
    M = neuf(int(ech * 100) + len(pose_) + len(bec))
    dos, cou_, aile = (np.asarray(q, float) for q in ROBES[mats[0].name.split(".")[0]])
    cb, cp = BECS[mats[1].name.split(".")[0]], BECS[mats[2].name.split(".")[0]]
    if pose_ == "guet":
        cou = [(.13, .690), (.200, .715), (.250, .775), (.245, .845), (.200, .905), (.186, .970), (.212, 1.030), (.262, 1.052)]
        d = np.array([.985, 0, -.17])
    elif pose_ == "dort":                      # cou rentré entre les épaules, bec sur le jabot
        cou = [(.13, .690), (.190, .715), (.222, .760), (.200, .805), (.150, .826), (.138, .862), (.172, .888), (.205, .888)]
        d = np.array([.90, 0, -.436])
    else:
        cou = [(.13, .690), (.235, .755), (.335, .785), (.425, .755), (.490, .680), (.535, .595), (.565, .535)]
        d = np.array([.50, 0, -.866])
    Lc = courbe([(x, 0, z) for x, z in cou], 30)
    f = np.linspace(0, 1, 30)
    ep = np.interp(f, [0, .10, .22, .45, .8, .93, 1], [.062, .044, .031, .0225, .0185, .0195, .022])
    o, h_ = Lc[-1], np.cross(d, [0, 1, 0])
    h_ = h_ if h_[2] > 0 else -h_
    S = Sculpture((-.34, -.14, .36), (max(.40, o[0] + .12), .14, max(.80, o[2] + .07)), .0052)
    S.tube([(-.285, 0, .520, .018, .012), (-.20, 0, .553, .050, .044), (-.09, 0, .598, .080, .078), (.02, 0, .636, .088, .090), (.10, 0, .665, .070, .076), (.155, 0, .692, .048, .052)], .04, "corps", n=26)
    S.tube([(*q, e * .84, e * 1.12) for q, e in zip(Lc, ep)], .03, "cou", n=30)
    S.oeuf(o + d * .004 + h_ * .003, (.040, .0225, .0245), .014, "tete", axe=d, haut=h_)
    S.oeuf(o + d * .038, (.026, .0135, .0150), .014, "tete", axe=d, haut=h_)
    oe = o + d * .024 + h_ * .005 + np.array([0, .0205, 0])
    S.oeuf(oe + [0, .003, 0], (.0080, .0045, .0080), .004, "x", True, creuse=True)
    for q in (1, -1):
        S.tube([(-.005, q * .040, .565, .042, .046), (.010, q * .040, .490, .026, .028), (.020, q * .039, .415, .0095, .010)], .03, "cuisse")
    P = S.maillage(3)
    x, y, z = P.V.T
    sens = np.tile(A3(-.93, 0, -.36), (len(x), 1)).astype(float)
    i = np.where(P.est("cou"))[0]
    j = np.argmin(np.linalg.norm(P.V[i, None] - Lc[None], axis=2), 1)
    sens[i] = -unite(np.gradient(Lc, axis=0))[j]
    te = P.est("tete")
    sens[te] = -d + .2 * h_
    sens[P.est("cuisse")] = (-.1, 0, -1)
    sens = P.moyenne(sens, 12)
    lon = np.full(len(x), .062)
    lon[P.est("cou")] = .030
    lon[te] = .015
    lon[P.est("cuisse")] = .032
    lon = P.moyenne(lon, 16)[:, 0]
    lon *= np.where(np.linalg.norm(P.V - o, axis=1) < .08, rampe(-(P.V - o) @ d, -.052, -.030) * .75 + .25, 1.)
    lon[((P.V - o) @ d > .050) & (np.linalg.norm(P.V - o, axis=1) < .08)] = 0
    lon[np.linalg.norm(np.abs(P.V) - np.abs(oe), axis=1) < .0085] = 0
    dc = np.minimum(np.linalg.norm(P.V[:, None] - Lc[None, 4:], axis=2).min(1), 9)
    def coul(Q):
        q = rampe(-np.linalg.norm(Q[:, None] - Lc[None, 5:], axis=2).min(1), -.060, -.040)
        return mele(np.tile(dos, (len(Q), 1)), cou_, q)
    base = coul(P.V) * .72
    base = mele(base, np.asarray(cb) * .75, rampe((P.V - o) @ d, .034, .046) * (np.linalg.norm(P.V - o, axis=1) < .08))                    # lores nus
    M.plan(P.V, P.F, base, 0)
    plumage(M, P, coul, sens, lon, 7000, .30, .02, .05)
    aile_pliee(M, (.115, .080, .668), (-.33, .030, .500), np.array([0, 1., .16]), unite([-.30, 0, .92]), .46, lambda Q: np.tile(aile * .35 + dos * .65, (len(Q), 1)), long=1.05, peau=P)
    k = np.linspace(-1, 1, 9)
    plumes(M, np.stack([0 * k - .235, k * .014, .545 + .006 * (1 - np.abs(k))], 1), np.stack([0 * k - .88, k * .10, 0 * k - .46], 1), np.tile(unite([-.46, 0, .88]), (9, 1)), .135, .020, aile, .03)
    if bec == "droit":                         # aigrettes du dos et du jabot : brins fins et souples
        for k in range(90):
            jab = k > 58
            a = np.array([.243, M.r.normal(0, .009), .80 - .0022 * (k - 58)]) if jab else np.array([-.02 - .13 * M.r.random(), M.r.normal(0, .036), .672 - .10 * M.r.random() * .5])
            l = M.r.uniform(.05, .11) if jab else M.r.uniform(.17, .30)
            e = np.array([.10, M.r.normal(0, .10), -1.]) if jab else np.array([-.90, M.r.normal(0, .10), -.28])
            M.fil(courbe([a, a + e * l * .5 + [0, 0, l * .03], a + e * l + [0, 0, -l * .20]], 6), np.linspace(.0013, .0002, 6), np.clip((cou_ if jab else dos) * 1.04, 0, 1), 0, 3)
        if mats[0].name.startswith("f_heron"):
            for q in (1, -1):
                M.fil(courbe([o + d * .02 + h_ * .021 + [0, q * .010, 0], o - d * .03 + h_ * .022 + [0, q * .013, 0], o - d * .135 - h_ * .004 + [0, q * .006, 0]], 9), np.linspace(.0050, .0006, 9), (.018, .022, .035), 0, 6)
    nb = 14
    f = np.linspace(0, 1, nb)
    if bec == "courbe":
        M.fil(courbe([o + d * .052, o + d * .10 + h_ * .002, o + d * .15 - h_ * .012, o + d * .188 - h_ * .044], nb), np.interp(f, [0, .1, .6, 1], [.0112, .0092, .0055, .0018]), cb, 1, 12)
    elif bec == "spatule":
        w = np.array([0, 1., 0])
        lg = np.interp(f, [0, .12, .5, .72, .86, .95, 1], [.0125, .0105, .0085, .0155, .0250, .0235, .006])
        ha = np.interp(f, [0, .3, .7, 1], [.0095, .0050, .0028, .0010])
        for s, c in ((1, (.42, .43, .36)), (-1, (.34, .35, .29))):
            V = np.concatenate([[o + d * (.050 + .165 * q) + w * l * g + h_ * s * h * (1 - g * g) + h_ * s * .0006 for g in (-1, -.5, 0, .5, 1)] for q, l, h in zip(f, lg, ha)])
            M.plan(V, [(5 * i + j, 5 * i + j + 1, 5 * i + j + 6, 5 * i + j + 5) for i in range(nb - 1) for j in range(4)], c, 1)
    else:
        for s, r0, c, lb in ((1, .0088, np.asarray(cb), .150), (-1, .0066, np.asarray(cb) * .86, .143)):
            M.fil(np.stack([o + d * (.044 + lb * q) + h_ * s * .0040 * (1 - q) for q in f]), r0 * np.maximum((1 - f ** 1.4), .04), c, 1, 12)
    for q in (1, -1):
        M.boule(o + d * .066 + h_ * .0060 + [0, q * .0055, 0], .0012, (.01, .01, .01))
        oeil(M, oe * [1, q, 1] - [0, q * .0030, 0], .0072, (.78, .62, .10) if bec == "droit" else (.45, .10, .05), (.25, q, .0), .40)
        a = .035 if q > 0 else -.055
        J = courbe([(.018, q * .039, .43), (.026 + a * .4, q * .037, .320), (.030 + a * .5, q * .036, .296), (.024 + a * .6, q * .036, .270), (.008 + a * .85, q * .036, .15), (a, q * .036, .016)], 26)
        g = np.linspace(0, 1, 26)
        M.fil(J, np.interp(g, [0, .28, .40, .52, .8, 1], [.0082, .0064, .0098, .0062, .0056, .0074]) * (1 + .04 * np.sin(g * 150)), cp, 1, 10)
        pied(M, np.array([a, q * .036, 0.]), q, .098, cp, q * .08)
    r_ = M.fini("oiseau")
    r_["tete"] = [float(v) for v in o]
    return echelle(r_, ech)


def _ech(*n, **k):
    class m:
        def __init__(self, n):
            self.name = n
    return lambda: echassier([m(q) for q in n], **k)


def _u(c, v=.2, f=30.):
    return lambda P: np.clip(np.asarray(c)[None] * (1 + v * bruit(P, f))[:, None], 0, 1)


def aile_ouverte(M, ep, env, corde, bat, coul, dessous, doigts=.0, fleche=.0, n=24, casse=.35):
    """Aile déployée des deux côtés : bras, avant-bras et main, rémiges qui se recouvrent, deux rangs de couvertures dessus et un dessous. env : longueur d'une aile."""
    ep = np.asarray(ep, float)
    f = np.linspace(0, 1, n)
    av = corde * (.10 * np.sin(np.pi * np.minimum(f / .62, 1)) - fleche * np.maximum(f - .5, 0) ** 1.6)
    an = bat * (1 - casse * f * 1.6)
    dy, dz = np.cumsum(np.cos(an)) / n, np.cumsum(np.sin(an)) / n
    B = np.stack([ep[0] + av, ep[1] + env * .80 * dy, ep[2] + env * .80 * dz], 1)
    nor = unite(np.stack([0 * f + .06, -np.sin(an), np.cos(an)], 1))
    ou_ = rampe(f, .55, 1.)[:, None]
    ext = np.stack([0 * f, np.cos(an), np.sin(an)], 1)
    dr = unite(A3(-1., 0, 0) * (1 - ou_ * (.55 + .35 * doigts)) + ext * (.10 + ou_ * (1.05 + .2 * doigts)))
    lg = corde * (.86 + .10 * np.sin(np.pi * f) + ou_[:, 0] * (.10 + .42 * doigts))
    w = corde * (.105 - .030 * doigts * ou_[:, 0]) * (24 / n)
    for s in (1, -1):
        m = np.array([1, s, 1])
        N = nor * m
        plumes(M, (B + nor * (-.004 * corde + .010 * corde * f[:, None])) * m, dr * m, N, lg, w, coul(f, 0), .05, 0., .15)
        for l, dn, p0, rg in ((.52, .020, .05, 1), (.33, .034, -.02, 2), (.20, .044, -.06, 3)):
            k = np.linspace(.01, .97, int(n * 1.3))
            Bk, Nk, dk = (np.stack([np.interp(k, f, X[:, q]) for q in range(3)], 1) for X in (B, nor, dr))
            for c_, sg in ((coul, 1),) + (((dessous, -1),) if rg < 3 else ()):
                plumes(M, (Bk + dk * corde * p0 * 0 + Nk * corde * dn * sg) * m, dk * m, Nk * m * sg, corde * l * (1 - .25 * k), corde * .075, c_(k, rg) * M.r.uniform(.9, 1.1, (len(k), 1)), .06 if sg > 0 else -.02, 0., .12)
        M.fil(np.concatenate([[ep - [0, .01 * env, 0]], B]) * m, np.concatenate([[.060], .040 * (1 - .70 * f)]) * corde, coul(np.array([.1]), 3)[0], 0, 8)


def en_vol(nom, u, couleur, coul, dessous, env, corde, bat, tete=(.30, .03), cou=.05, bec=(.10, .013, .3), cbec=(.05, .045, .04), queue=(.16, .5), gros=1., doigts=0., fleche=0., pattes=None, seed=1, iris=(.4, .3, .05), fourche=0.):
    """Oiseau en vol, tête vers +x, corps de longueur u ; pattes : couleur si elles traînent derrière."""
    M = neuf(seed)
    g = gros
    t = np.array([tete[0] * u, 0, tete[1] * u])
    S = Sculpture((-.52 * u, -.17 * u * g, -.17 * u * g), (t[0] + .14 * u, .17 * u * g, max(.17 * g, tete[1] + .11) * u), .0095 * u)
    S.tube([(-.42 * u, 0, .0, .020 * u, .012 * u), (-.24 * u, 0, -.005 * u, .060 * u * g, .050 * u * g), (-.02 * u, 0, -.012 * u, .095 * u * g, .092 * u * g), (.13 * u, 0, -.004 * u, .080 * u * g, .082 * u * g), (.21 * u, 0, .008 * u, .055 * u * g, .058 * u * g)], .04 * u, "corps")
    S.tube([(.16 * u, 0, .005 * u, cou * u * 1.2), (*(t - [.03 * u, 0, .004 * u]), cou * u)], .05 * u, "cou")
    S.oeuf(t, (.056 * u, .040 * u, .042 * u), .03 * u, "tete")
    P = S.maillage(3)
    sens = np.tile(A3(-1., 0, 0), (len(P.V), 1)).astype(float)
    lon = np.where(P.est("tete"), .030, np.where(P.est("cou"), .045, .080)) * u
    M.plan(P.V, P.F, couleur(P.V) * .7, 0)
    plumage(M, P, couleur, sens, P.moyenne(lon, 8)[:, 0], 2600, .34)
    aile_ouverte(M, (.10 * u, .055 * u * g, .035 * u), env, corde, bat, coul, dessous, doigts, fleche)
    k = np.linspace(-1, 1, 11)
    k = k[np.argsort(-np.abs(k))]
    e = np.stack([0 * k - 1, k * queue[1], 0 * k], 1)
    a = np.stack([0 * k - .30 * u, k * .018 * u, .008 * u * (1 - np.abs(k))], 1)
    lq = queue[0] * u * (1.05 - .08 * np.abs(k) + fourche * k * k) + .1 * u
    plumes(M, a, e, np.tile(A3(0, 0, 1), (11, 1)), lq, .034 * u, couleur(a - [.2 * u, 0, 0]) * .9, .02, 0., .15)
    b, (lb, rb, cr) = t + [.045 * u, 0, -.004 * u], bec
    f = np.linspace(0, 1, 9)
    M.fil(np.stack([b[0] + lb * u * f, 0 * f, b[2] - lb * u * cr * .5 * f ** 3], 1), rb * u * np.maximum(1 - f ** 1.6, .05), cbec, 1, 10)
    for s in (1, -1):
        oeil(M, t + [.020 * u, s * .034 * u, .010 * u], .0095 * u, iris, (.3, s, 0), .5)
        if pattes is not None:
            M.fil(courbe([(-.26 * u, s * .022 * u, -.03 * u), (-.48 * u, s * .020 * u, -.035 * u), (-.70 * u, s * .018 * u, -.045 * u)], 8), np.linspace(.0085, .0055, 8) * u, pattes, 1, 7)
            for q in (-.12, 0, .12):
                M.fil([(-.70 * u, s * .018 * u, -.045 * u), (-.80 * u, s * .018 * u + q * .12 * u, -.055 * u)], [.004 * u, .0015 * u], pattes, 1, 5)
    o = M.fini(nom)
    o["tete"] = [float(q) for q in t]
    return o


def rapace(nom, env, corps, dessous, seed=1, bat=.18):
    u = env * .42
    k = env / 1.
    c = lambda f, rg: np.concatenate([np.asarray(corps(np.array([[-.01 * k, .3 * k * q, .001]]))) for q in f]) * (.8 if rg == 0 else 1.)
    d = lambda f, rg: np.concatenate([np.asarray(dessous(np.array([[q, (i % 2) if rg == 1 else 0, 0]])))[:1] for i, q in enumerate(f)])
    return en_vol(nom, u, corps, c, d, env * .48, env * .165, bat, (.31, .02), .052, (.095, .022, .9), (.55, .40, .08) if "pyg" in nom else (.10, .09, .08), (.20, .42), 1.05, 1., 0., None, seed)


def aigrette_vol(bat):
    b = lambda f, rg: np.tile(A3(.80, .80, .77), (len(f), 1)) * (.95 if rg == 0 else 1.)
    o = en_vol("vol", .62, lambda P: np.tile(A3(.80, .80, .77), (len(P), 1)), b, b, .74, .235, bat, (.34, .035), .040, (.20, .016, .05), (.75, .40, .03), (.12, .30), .82, .15, .25, (.02, .02, .018), 9, (.75, .6, .1))
    return o


def hirondelle(c, ventre, u=.16, bat=.5, colibri=False):
    c, ventre = np.asarray(c, float), np.asarray(ventre, float)
    q = lambda P: np.where((P[:, 2] < -.02 * u)[:, None], ventre, c)
    a = lambda f, rg: np.tile(c * (.55 if rg == 0 else 1.), (len(f), 1))
    b = lambda f, rg: np.tile(ventre * .8, (len(f), 1))
    if colibri:
        return en_vol("hirondelle", u, q, a, b, u * .62, u * .20, bat, (.31, .05), .055, (.30, .008, .0), (.02, .02, .02), (.12, .3), 1.05, 0., .5, None, 6, (.02, .02, .02))
    return en_vol("hirondelle", u, q, a, b, u * 1.05, u * .30, bat, (.27, .02), .060, (.05, .014, .3), (.02, .02, .02), (.20, .30), .95, .0, 1.1, None, 7, (.02, .02, .02), .9)


def anhinga(seed=3):
    """Anhinga perché, ailes ouvertes au soleil."""
    M = neuf(seed)
    n = lambda P: np.tile(A3(.018, .020, .019), (len(P), 1))
    Lc = courbe([(.03, 0, .44), (.085, 0, .53), (.035, 0, .61), (.045, 0, .69), (.110, 0, .735)], 24)
    S = Sculpture((-.24, -.12, .16), (.24, .12, .80), .0052)
    S.tube([(-.16, 0, .235, .030, .022), (-.09, 0, .30, .068, .062), (-.01, 0, .38, .074, .072), (.03, 0, .45, .050, .050)], .04, "corps", haut=(-.7, 0, .7))
    S.tube([(*q, r_) for q, r_ in zip(Lc, np.linspace(.034, .015, 24))], .02, "cou", n=24)
    S.oeuf((.130, 0, .742), (.036, .016, .017), .012, "tete", axe=(1, 0, .12))
    P = S.maillage(3)
    sens = P.moyenne(np.where(P.est("cou", "tete")[:, None], A3(-.2, 0, -1), A3(-.72, 0, -.70)), 9)
    M.plan(P.V, P.F, n(P.V), 0)
    plumage(M, P, n, sens, P.moyenne(np.where(P.est("cou", "tete"), .022, .058), 9)[:, 0], 4200, .32)
    f = np.linspace(0, 1, 9)
    M.fil(np.stack([.160 + .105 * f, 0 * f, .746 + .010 * f], 1), .0078 * np.maximum(1 - f, .05), (.62, .45, .10), 1, 10)
    k = np.linspace(0, 1, 26)
    for s in (1, -1):
        m = np.array([1, s, 1])
        B_ = np.stack([.03 - .05 * k, .05 + .44 * k, .455 + .135 * np.sin(k * 2.5)], 1)
        ou_ = rampe(k, .5, 1.)[:, None]
        e = unite(A3(-.22, 0, -1.) + ou_ * A3(0, .95, .35))
        N = np.tile(unite(A3(-1., .1, .1)), (26, 1))
        plumes(M, B_ * m, e * m, N * m, .235 + .035 * np.sin(k * 3), .0185, (.018, .020, .019), .05, 0., .3)
        for l, dn, c_ in ((.125, .010, (.44, .46, .45)), (.075, .018, (.05, .055, .055))):
            for sg in (1, -1):
                plumes(M, (B_ + N * dn * sg) * m, e * m, N * m * sg, l, .013, np.asarray(c_) if sg > 0 else (.03, .03, .03), .05, 0., .1)
        M.fil(B_ * m, .017 * (1 - .7 * k), (.02, .022, .021), 0, 8)
        M.fil(courbe([(-.03, s * .035, .27), (.0, s * .040, .14), (-.01, s * .042, .010)], 8), np.linspace(.013, .008, 8), (.30, .24, .10), 1, 8)
        pied(M, np.array([-.01, s * .042, 0.]), s, .085, (.30, .24, .10), 0, True)
        oeil(M, (.142, s * .0135, .748), .0050, (.45, .06, .03), (.3, s, 0), .45)
    q = np.linspace(-1, 1, 11)
    plumes(M, np.stack([0 * q - .13, q * .012, 0 * q + .255], 1), np.stack([0 * q - .62, q * .24, 0 * q - .80], 1), np.tile(unite(A3(-.8, 0, .6)), (11, 1)), .235, .021, (.022, .024, .022), .02, 0., .5)
    o = M.fini("anhinga")
    o["tete"] = [.12, 0, .70]
    return o


def pelican():
    """Pélican brun posé, cou en S rentré, poche repliée sous le bec."""
    M = neuf(5)
    Lc = courbe([(.20, 0, .52), (.315, 0, .60), (.300, 0, .72), (.225, 0, .80), (.225, 0, .895), (.300, 0, .945)], 28)
    def g(P):
        d = np.linalg.norm(P[:, None] - Lc[None, 6:], axis=2).min(1)
        c = np.tile(A3(.21, .18, .15), (len(P), 1)) * (1 + .25 * bruit(P, 22)[:, None])
        c = mele(c, (.72, .68, .56), rampe(-d, -.075, -.055))
        return mele(c, (.76, .60, .24), rampe(P[:, 2], .925, .96))
    S = Sculpture((-.50, -.23, .16), (.48, .23, 1.03), .0072)
    S.tube([(-.44, 0, .345, .035, .022), (-.30, 0, .375, .100, .085), (-.08, 0, .405, .155, .150), (.10, 0, .455, .145, .150), (.21, 0, .53, .085, .095)], .06, "corps")
    S.tube([(*q, r_) for q, r_ in zip(Lc, np.interp(np.linspace(0, 1, 28), [0, .2, .6, 1], [.075, .054, .042, .044]))], .03, "cou", n=28)
    S.oeuf((.325, 0, .952), (.062, .037, .038), .025, "tete", axe=(1, 0, -.35))
    for s in (1, -1):
        S.tube([(-.03, s * .075, .33, .055), (0, s * .080, .22, .022)], .04, "cuisse")
    P = S.maillage(3)
    sens = np.tile(A3(-.95, 0, -.25), (len(P.V), 1)).astype(float)
    i = np.where(P.est("cou", "tete"))[0]
    sens[i] = -unite(np.gradient(Lc, axis=0))[np.argmin(np.linalg.norm(P.V[i, None] - Lc[None], axis=2), 1)]
    sens[P.est("cuisse")] = (0, 0, -1)
    lon = P.moyenne(np.where(P.est("cou"), .030, np.where(P.est("tete"), .016, .085)), 12)[:, 0]
    M.plan(P.V, P.F, g(P.V) * .7, 0)
    plumage(M, P, g, P.moyenne(sens, 10), lon, 7500, .32)
    aile_pliee(M, (.15, .140, .50), (-.46, .045, .37), np.array([-.05, 1., .12]), unite([-.22, 0, .97]), .60, lambda Q: np.tile(A3(.235, .205, .175), (len(Q), 1)) * (1 + .3 * bruit(Q, 30)[:, None]), peau=P)
    q = np.linspace(-1, 1, 11)
    plumes(M, np.stack([0 * q - .36, q * .03, 0 * q + .37], 1), np.stack([0 * q - 1, q * .25, 0 * q - .12], 1), np.tile(A3(-.1, 0, 1), (11, 1)), .17, .028, (.17, .15, .13), .02)
    f = np.linspace(0, 1, 18)
    d, h_ = unite([.80, 0, -.60]), unite([.60, 0, .80])
    o = np.array([.362, 0, .935])
    wb = np.interp(f, [0, .3, .85, .96, 1], [.026, .019, .023, .014, .004])
    for a, b, ep, c, rr in ((0, 0, 1, (.50, .42, .26), .012), (1, 0, 1, (.40, .33, .22), .008)):
        V = np.concatenate([[o + d * .335 * q + np.array([0, w * t, 0]) + h_ * ((rr * (1 - .7 * q) * (1 - t * t) + .001) * (1 if a == 0 else -1) - .006 * a - (.020 * (q > .955) * (1 - abs(t)) if a == 0 else 0)) for t in (-1, -.6, -.2, .2, .6, 1)] for q, w in zip(f, wb)])
        M.plan(V, [(6 * i + j, 6 * i + j + 1, 6 * i + j + 7, 6 * i + j + 6) for i in range(17) for j in range(5)], c, 1)
    V = np.concatenate([[o + d * .325 * q + np.array([0, w * .92 * math.cos(t), 0]) - h_ * (.007 + (.075 * math.sin(math.pi * min(1, q * .9 + .12)) ** 1.2) * math.sin(t)) for t in np.linspace(0, math.pi, 13)] for q, w in zip(f, wb)])
    M.plan(V, [(13 * i + j, 13 * i + j + 1, 13 * i + j + 14, 13 * i + j + 13) for i in range(17) for j in range(12)], [(.17 + .05 * math.sin(j * 1.7), .115, .065) for i in range(18) for j in range(13)], 1)
    for s in (1, -1):
        oeil(M, (.350, s * .0315, .962), .0085, (.62, .60, .50), (.3, s, .05), .42)
        M.fil(courbe([(0, s * .080, .24), (-.012, s * .080, .12), (0, s * .080, .015)], 9), np.array([.018, .016, .014, .0135, .016, .0135, .013, .0135, .015]), (.045, .042, .038), 1, 9)
        pied(M, np.array([0, s * .080, 0.]), s, .150, (.045, .042, .038), s * .15, True)
    r_ = M.fini("pelican")
    r_["tete"] = [.38, 0, .90]
    return r_


def canard(tete, corps, flanc, seed=1, huppe=False):
    """Canard qui nage : ligne d'eau en z = 0. Miroir bleu de l'aile, bec plat à onglet, collier blanc des mâles."""
    M = neuf(seed)
    K = lambda c, P: np.asarray(c(P) if callable(c) else np.tile(np.asarray(c, float), (len(P), 1)))
    male = seed == 1 or not callable(tete)
    S = Sculpture((-.33, -.125, -.075), (.31, .125, .27), .0042)
    S.tube([(-.285, 0, .088, .022, .010), (-.22, 0, .062, .058, .036), (-.10, 0, .036, .092, .074), (.04, 0, .032, .100, .086), (.13, 0, .044, .076, .074), (.175, 0, .070, .046, .050)], .035, "corps")
    S.tube([(.140, 0, .070, .046, .050), (.168, 0, .120, .031, .034), (.178, 0, .158, .029, .031)], .028, "cou")
    S.oeuf((.190, 0, .176), (.042, .0300, .0320), .015, "tete")
    S.oeuf((.214, 0, .166), (.026, .0205, .0190), .015, "tete")
    if huppe:
        S.tube([(.175, 0, .200, .020), (.135, 0, .180, .020), (.105, 0, .135, .008)], .018, "tete")
    P = S.maillage(3)
    def g(Q):
        x, y, z = Q.T
        c = K(corps, Q)
        c = mele(c, K(flanc, Q), rampe(np.abs(y), .055, .075) * rampe(-x, -.10, -.06) * rampe(-z, -.085, -.065))
        c = mele(c, K(tete, Q), rampe(z + .35 * (x - .14), .112, .118))
        if male:
            c = mele(c, (.72, .71, .67), np.exp(-((z + .35 * (x - .14) - .110) / .0055) ** 4) * (x > .10))
        return mele(c, (.03, .03, .03), rampe(-x, .235, .255) * .8)
    sens = np.tile(A3(-1., 0, .05), (len(P.V), 1)).astype(float)
    sens[P.est("cou")] = (-.45, 0, -.9)
    te = P.est("tete")
    sens[te] = (-1, 0, -.25)
    lon = P.moyenne(np.where(te, .013, np.where(P.est("cou"), .019, .042)), 10)[:, 0]
    lon *= rampe(-P.V[:, 0], -.236, -.216)
    lon[np.linalg.norm(np.abs(P.V) - [.204, .0275, .183], axis=1) < .0072] = 0
    M.plan(P.V, P.F, g(P.V) * .75, 0)
    plumage(M, P, g, P.moyenne(sens, 8), lon, 6500, .34, .02, .06)
    ca = lambda Q: mele(K(corps, Q) * .55 + K(flanc, Q) * .35, (.035, .07, .32), np.exp(-((Q[:, 0] + .095) / .022) ** 4) * (np.abs(Q[:, 1]) > .06) * .9)
    aile_pliee(M, (.085, .086, .078), (-.27, .030, .098), np.array([0, 1., .30]), unite([.05, 0, 1.]), .33, ca, peau=P)
    q = np.linspace(-1, 1, 9)
    plumes(M, np.stack([0 * q - .215, q * .018, 0 * q + .078], 1), np.stack([0 * q - 1, q * .28, 0 * q + .22], 1), np.tile(A3(.2, 0, 1), (9, 1)), .10, .016, (.40, .38, .34) if male else (.24, .18, .11), -.05)
    f = np.linspace(0, 1, 12)
    cb = (.60, .42, .05) if not huppe else (.55, .10, .04)
    wb = np.interp(f, [0, .35, .8, .95, 1], [.0145, .0120, .0140, .0095, .003])
    for s, hh, c in ((1, .0085, cb), (-1, .0045, np.asarray(cb) * .8)):
        V = np.concatenate([[(.226 + .056 * q, w * t, .163 - .012 * q - .004 * math.sin(q * 3) + s * (hh * (1 - .75 * q) * (1 - t * t) + .0006) + .0015 * s) for t in (-1, -.6, -.2, .2, .6, 1)] for q, w in zip(f, wb)])
        M.plan(V, [(6 * i + j, 6 * i + j + 1, 6 * i + j + 7, 6 * i + j + 6) for i in range(11) for j in range(5)], [np.asarray(c) * (.15 if q > .94 else 1.) for q in f for _ in range(6)], 1)
    for s in (1, -1):
        M.boule((.240, s * .0065, .1715), .0014, (.01, .01, .01))
        oeil(M, (.204, s * .0255, .183), .0064, (.07, .035, .015) if not huppe else (.5, .05, .02), (.3, s, .05), .5)
    o = M.fini("canard")
    o["tete"] = [.19, 0, .15]
    return o


ESPECES = {
    "pygargue": lambda: rapace("pygargue", 2.1, lambda P: np.where(((P[:, 0] > .24) | (P[:, 0] < -.24))[:, None], A3(.78, .76, .72), A3(.055, .036, .022)), lambda P: np.tile(A3(.05, .033, .022), (len(P), 1)), 3, .05),
    "vol": lambda: aigrette_vol(.45), "hirondelle": lambda: hirondelle((.03, .05, .13), (.42, .17, .07), .17, .3), "anhinga": anhinga, "pelican": pelican,
    "colvert": lambda: canard((.015, .10, .045), _u((.16, .10, .07), .3), _u((.42, .40, .37), .2)),
    "aigrette": _ech("f_plume", "a_bec", "a_patte", pose_="guet"), "aigrette_peche": _ech("f_plume", "a_bec", "a_patte", pose_="peche"), "heron": _ech("f_heron", "a_bec", "a_patte", pose_="guet", ech=1.25),
    "ibis": _ech("f_plume", "a_orange", "a_orange", pose_="guet", ech=.68, bec="courbe"), "spatule": _ech("f_spatule", "f_heron", "a_orange", pose_="peche", ech=.85, bec="spatule"),
    "cardinal": lambda: oiseau("cardinal", .22, lambda P: np.where((np.hypot(np.hypot(P[:, 0] - .074, P[:, 1]), P[:, 2] - .161) < .0175)[:, None], A3(.025, .012, .010), _u((.50, .022, .014))(P)), .052, (.62, .13, .02), .5, .09, fort=1.25),
    "geai": lambda: oiseau("geai_bleu", .27, lambda P: np.where((P[:, 0] > .04)[:, None], A3(.55, .55, .56), _u((.05, .15, .42))(P)), .08, (.02, .02, .02), .5, .09),
    "alligator": alligator, "tortue": tortue,
    "rainette": lambda: grenouille((.12, .29, .030), (.66, .68, .50), .055),
    "ouaouaron": lambda: grenouille((.115, .150, .035), (.52, .50, .30), .14, False),
    "crapaud": lambda: grenouille((.17, .115, .065), (.45, .38, .26), .085, False, True),
    "mocassin": lambda: serpent((.105, .078, .045), (.035, .026, .018), 1., .024, True),
    "couleuvre": lambda: serpent((.13, .14, .055), (.045, .048, .030), 1., .012, False),
    "anole": lambda: lezard((.10, .27, .028)), "salamandre": lambda: lezard((.022, .022, .028), .13, (.55, .56, .58)),
    "biche": lambda: mammifere("biche", .74, .92, (.140, .200), (.120, .150), (.138, .178), (.27, 1.18), .30, .070, (.038, .023, .025), .42, (.056, .072), (.165, .040, .85), [(-.12, .05, .035), (-.17, -.02, .040), (-.19, -.11, .030), (-.19, -.17, .012)], .06, .0155, sabot=True,
                               pose=(.07, -.05, -.10, .07), couleur=cerf_couleur(), poil=.022, n=120000, iris=(.030, .015, .008), oeil_r=.066, oeil_p=(.46, .82, .10), pupille=.8, pointe=True, front=.5, truffe=.85),
    "faon": lambda: mammifere("faon", .38, .54, (.076, .100), (.068, .080), (.076, .090), (.14, .69), .19, .050, (.027, .017, .017), .40, (.034, .042), (.105, .028, .85), [(-.06, .03, .020), (-.09, -.01, .024), (-.10, -.06, .018), (-.10, -.09, .008)], .035, .0105, sabot=True,
                              pose=(.04, -.03, -.05, .04), couleur=cerf_couleur(True), poil=.016, n=90000, iris=(.030, .015, .008), oeil_r=.085, oeil_p=(.46, .80, .10), pupille=.8, pointe=True, front=.5, truffe=.85, seed=2),
    "raton_laveur": lambda: mammifere("raton_laveur", .27, .27, (.075, .088), (.078, .085), (.083, .095), (.075, .235), .118, .058, (.026, .013, .014), .30, (.052, .054), (.040, .022, .55), [(-.035, .0, .028), (-.11, -.045, .034), (-.21, -.10, .034), (-.29, -.115, .018)], .034, .0115, 5,
                                      pose=(.03, -.02, -.02, .03), couleur=raton_couleur, poil=.034, n=110000, oeil_r=.070, oeil_p=(.50, .56, .08), plante=True, bosse=.025, joue=1.4, haut=1.25),
    "ragondin": lambda: mammifere("ragondin", .26, .19, (.080, .080), (.088, .084), (.092, .090), (.055, .135), .125, .050, (.032, .021, .020), .22, (.050, .055), (.016, .012, .5), [(-.02, -.05, .017), (-.14, -.105, .012), (-.28, -.118, .009), (-.40, -.120, .004)], .004, .0115, 5,
                                  pose=(.02, -.015, -.02, .02), couleur=robe((.145, .072, .030), (.095, .048, .022), (.20, .115, .055), museau=(.42, .38, .33), queue=(.06, .045, .035), pattes=(.05, .035, .028)), poil=.036, n=110000, oeil_r=.048, oeil_p=(.46, .66, .14), plante=True, bosse=.02, dents=True, court=.72, truffe=0.24, haut=1.1, seed=3),
    "opossum": lambda: mammifere("opossum", .22, .18, (.056, .062), (.060, .064), (.062, .068), (.055, .155), .125, .040, (.021, .009, .010), .25, (.036, .038), (.034, .021, .55), [(-.02, -.02, .016), (-.12, -.07, .011), (-.26, -.09, .008), (-.38, -.05, .0045)], .001, .0085, 5,
                                 pose=(.02, -.015, -.015, .02), couleur=robe((.33, .31, .28), (.16, .145, .13), face=(.72, .69, .63), pattes=(.05, .04, .035), oreilles=(.025, .02, .02), motif=m_opossum), poil=.036, n=90000, oeil_r=.055, plante=True, nez=(.42, .20, .18), seed=4, pupille=.95),
    "tatou": lambda: mammifere("tatou", .22, .185, (.082, .078), (.090, .086), (.088, .084), (.06, .105), .115, .028, (.016, .009, .009), .50, (.026, .028), (.042, .014, .25), [(-.02, -.02, .026), (-.12, -.075, .017), (-.24, -.105, .009), (-.32, -.112, .003)], 0, .0105, 4,
                               pose=(.015, -.01, -.01, .015), couleur=c_tatou, poil=0, relief=r_tatou, oeil_r=.045, plante=True, bosse=.01, nez=(.35, .20, .17), griffe=(.36, .30, .22), pas=.0021, seed=5),
    "lapin_des_marais": lambda: mammifere("lapin_des_marais", .15, .155, (.052, .058), (.058, .062), (.068, .078), (.045, .165), .082, .030, (.021, .0095, .010), .35, (.030, .032), (.066, .017, .30), [(-.02, .01, .020), (-.035, .02, .014)], .018, .0075, 4,
                                          pose=(.015, .0, .035, .03), couleur=robe((.165, .105, .055), (.085, .055, .032), (.42, .35, .27), oreilles=(.17, .11, .07)), poil=.022, n=80000, oeil_r=.085, oeil_p=(.46, .78, .10), plante=True, haut=1.25, seed=6, pupille=.8, court=.52, truffe=.22, moust=.7),
    "ecureuil": lambda: mammifere("ecureuil", .105, .092, (.026, .030), (.027, .029), (.032, .036), (.032, .100), .050, .0165, (.011, .006, .007), .25, (.015, .017), (.0135, .0075, .45), [(-.012, .0, .010), (-.038, .015, .014), (-.056, .070, .018), (-.040, .125, .018), (-.062, .165, .015), (-.090, .160, .006)], .044, .0042, 4,
                                  pose=(.01, -.01, .012, .0), couleur=robe((.20, .145, .095), (.13, .085, .05), (.58, .52, .44), queue=(.27, .23, .18)), poil=.010, n=90000, oeil_r=.085, oeil_p=(.46, .74, .10), plante=True, haut=1.2, seed=7, pupille=.85, court=0.6, truffe=0.24, moust=0.6),
    "loutre": lambda: mammifere("loutre", .46, .215, (.074, .076), (.076, .074), (.076, .080), (.14, .245), .125, .056, (.036, .024, .020), .12, (.056, .058), (.015, .013, .6), [(-.03, -.02, .058), (-.18, -.09, .038), (-.34, -.14, .022), (-.46, -.155, .008)], .010, .0125, 5,
                                pose=(.03, -.03, -.03, .03), couleur=robe((.092, .052, .028), (.062, .036, .020), (.24, .175, .115), museau=(.34, .27, .20)), poil=.014, n=130000, oeil_r=.045, oeil_p=(.50, .60, .13), plante=True, bosse=.015, seed=8, court=.72, truffe=0.28),
    "ours_noir": lambda: mammifere("ours_noir", .80, .82, (.215, .255), (.215, .235), (.215, .240), (.27, .76), .37, .125, (.064, .034, .036), .30, (.145, .165), (.085, .052, .55), [(-.10, .0, .04), (-.15, -.05, .025)], .05, .046, 5,
                                   pose=(.08, -.08, -.06, .08), couleur=robe((.014, .012, .011), motif=m_ours, var=.1), poil=.060, n=130000, oeil_r=.030, oeil_p=(.52, .56, .13), plante=True, haut=1.05, seed=9, fin=.028, court=.86, truffe=.42, moust=0),
    "lynx_roux": lambda: mammifere("lynx_roux", .43, .47, (.090, .110), (.086, .095), (.090, .110), (.12, .475), .140, .066, (.038, .026, .025), .20, (.060, .066), (.062, .029, .35), [(-.03, .03, .024), (-.09, .0, .022), (-.13, -.05, .016)], .024, .0185, 4,
                                   pose=(.05, -.04, -.05, .05), couleur=robe((.33, .20, .105), (.20, .115, .06), (.62, .56, .47), museau=(.66, .61, .52), motif=m_lynx), poil=.026, n=120000, longs={"joue": 1.}, iris=(.34, .24, .06), oeil_r=.080, oeil_p=(.53, .54, .10), haut=1.45, joue=1.5, pointe=True, court=.62, truffe=0.24, seed=10, fente=True),
    "renard_gris": lambda: mammifere("renard_gris", .37, .34, (.062, .075), (.056, .062), (.060, .070), (.09, .385), .145, .046, (.026, .012, .013), .28, (.040, .044), (.062, .025, .45), [(-.03, .0, .028), (-.14, -.08, .042), (-.27, -.16, .038), (-.35, -.19, .014)], .040, .0118, 4,
                                     pose=(.05, -.03, -.05, .04), couleur=robe((.21, .20, .19), (.10, .095, .09), (.60, .54, .46), motif=m_renard), poil=.028, n=120000, iris=(.28, .15, .04), oeil_r=.055, oeil_p=(.45, .62, .11), pointe=True, seed=11, fente=True),
    "coyote": lambda: mammifere("coyote", .56, .56, (.092, .118), (.082, .092), (.086, .100), (.14, .61), .215, .062, (.036, .018, .020), .28, (.060, .068), (.100, .036, .42), [(-.04, .0, .036), (-.12, -.13, .052), (-.17, -.27, .046), (-.18, -.35, .016)], .050, .0175, 4,
                                pose=(.07, -.05, -.07, .06), couleur=robe((.26, .20, .14), (.12, .095, .075), (.60, .53, .43), pattes=(.36, .235, .13), face=(.27, .19, .12), museau=(.62, .55, .46), oreilles=(.33, .19, .10)), poil=.042, n=130000, iris=(.36, .22, .05), oeil_r=.055, oeil_p=(.45, .62, .11), pointe=True, seed=12),
    "vison": lambda: mammifere("vison", .24, .105, (.034, .036), (.034, .035), (.036, .038), (.07, .118), .062, .025, (.016, .010, .009), .15, (.024, .026), (.010, .009, .55), [(-.02, .0, .020), (-.11, -.03, .017), (-.20, -.055, .006)], .018, .0062, 5,
                               pose=(.02, -.015, -.015, .02), couleur=robe((.060, .030, .016), (.040, .020, .011)), poil=.012, n=90000, oeil_r=.050, oeil_p=(.48, .60, .12), plante=True, bosse=.012, seed=13, court=.60, truffe=.24),
    "mouffette": lambda: mammifere("mouffette", .21, .165, (.054, .058), (.060, .062), (.064, .068), (.050, .140), .085, .031, (.018, .009, .010), .28, (.034, .038), (.013, .011, .5), [(-.02, .02, .020), (-.08, .08, .024), (-.13, .17, .024), (-.19, .20, .012)], .075, .0085, 5,
                                   pose=(.02, -.015, -.015, .02), couleur=robe((.013, .012, .012), motif=m_mouffette, var=.1), poil=.032, n=110000, oeil_r=.062, plante=True, bosse=.03, seed=14, longs={"tete": .28, "cou": .7}),
    "sanglier": lambda: mammifere("sanglier", .72, .70, (.155, .225), (.140, .180), (.140, .175), (.22, .56), .40, .082, (.055, .040, .042), .50, (.110, .165), (.095, .045, .50), [(-.09, .06, .014), (-.13, -.02, .010), (-.14, -.13, .008), (-.14, -.20, .005)], .03, .0215, sabot=True,
                                  pose=(.06, -.05, -.06, .06), couleur=robe((.050, .038, .029), (.022, .017, .014), (.085, .068, .05), pattes=(.020, .016, .014)), poil=.060, n=100000, oeil_r=.026, oeil_p=(.42, .66, .13), nez=(.15, .085, .07), pointe=True, seed=15, fin=.020, defenses=True),
    "chat": lambda: mammifere("chat", .25, .255, (.045, .055), (.044, .048), (.046, .056), (.065, .275), .086, .040, (.023, .015, .014), .18, (.033, .036), (.040, .021, .35), [(-.02, .02, .012), (-.08, .08, .0105), (-.10, .17, .010), (-.06, .25, .009), (-.02, .27, .006)], .012, .0098, 4,
                              pose=(.03, -.02, -.03, .03), couleur=robe((.48, .255, .095), ventre=(.66, .56, .44), motif=m_chat), poil=.015, n=110000, iris=(.30, .36, .06), oeil_r=.084, oeil_p=(.53, .54, .10), haut=1.45, joue=1.3, pointe=True, court=.55, truffe=.24, seed=16, fente=True, nez=(.45, .20, .17)),
    "chien_catahoula": lambda: mammifere("chien_catahoula", .55, .57, (.088, .138), (.070, .080), (.082, .108), (.17, .665), .220, .064, (.036, .028, .031), .22, (.064, .080), (.098, .038, 1.6), [(-.04, .03, .020), (-.13, .10, .015), (-.22, .21, .010), (-.24, .28, .006)], .010, .0205, 4,
                                         pose=(.06, -.05, -.07, .06), couleur=robe((.27, .27, .28), motif=m_chien, var=.12), poil=.017, n=130000, iris=(.30, .42, .50), oeil_r=.052, oeil_p=(.45, .66, .15), seed=17, pupille=.45, moust=.35, court=.94, truffe=.62, joue=1.12, front=1.5),
}


def essai(nom, image, ech=48):
    """Planche de contrôle : profil, trois quarts et tête."""
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent))
    import bayou_blender as B
    sys.modules["__main__"] = B
    import time
    t0 = time.time()
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    import bayou_anatomie as AN
    AN.menues()
    o = AN.ESPECES[nom]()
    if o.name not in bpy.context.scene.collection.all_objects:
        bpy.context.scene.collection.objects.link(o)
    o.hide_render = False
    print("[bete]", nom, len(o.data.vertices), "sommets", round(time.time() - t0, 1), "s", [round(x, 3) for x in o.dimensions], flush=True)
    V = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get("co", V)
    V = V.reshape(-1, 3)
    a, z = V.min(0), V.max(0)
    c, D = (a + z) / 2, np.linalg.norm(z - a)
    m = bpy.data.materials.new("sol")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.16, .18, .12, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .95
    bpy.ops.mesh.primitive_plane_add(size=60 * D, location=(0, 0, min(0, a[2]) if nom != 'alligator_eau' else 0))
    bpy.context.object.data.materials.append(m)
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world, w.use_nodes = w, True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.55, .68, .85, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = .55
    L = bpy.data.lights.new("s", "SUN")
    L.energy, L.angle, L.color = 3.6, .03, (1., .9, .76)
    s = bpy.data.objects.new("s", L)
    s.rotation_euler = (math.radians(48), 0, math.radians(35))
    bpy.context.scene.collection.objects.link(s)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    bpy.context.scene.collection.objects.link(cam)
    sc = bpy.context.scene
    sc.camera, sc.render.engine, sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = cam, "CYCLES", "CPU", ech, True
    sc.render.threads_mode, sc.render.threads = "FIXED", 8
    sc.view_settings.view_transform = "AgX"
    cam.data.clip_start = .001
    te = np.array(o.get("tete", (z[0] - .10 * (z[0] - a[0]), 0, z[2] - .16 * (z[2] - a[2]))))
    base = Path(image)
    print("[bete] tete", te, flush=True)
    for k, (dir_, cible, dist, res) in enumerate((((.12, -1, .16), c, 1.55 * D, (900, 620)), ((.85, -.75, .30), c, 1.5 * D, (620, 620)), ((.75, -.85, .22), te, AN.GROS.get(nom, .42) * D, (900, 620)))):
        cam.location = cible + unite(dir_) * dist
        cam.rotation_euler = (Vector(cible) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens, cam.data.clip_end = 50, 200
        sc.render.resolution_x, sc.render.resolution_y = res
        sc.render.filepath = str(base.with_name(f"{base.stem}_{k}.png"))
        bpy.ops.render.render(write_still=True)
    print("[bete] rendu", round(time.time() - t0, 1), "s", flush=True)


TETES, GROS = {}, {}


def menues():
    """Petites bêtes de bayou_menues, pour les planches de contrôle."""
    import bayou_menues as ME
    ESPECES.update({
        "libellule": lambda: ME.libellule((.02, .22, .42)), "demoiselle": lambda: ME.libellule((.05, .25, .55), .045, True),
        "monarque": lambda: ME.papillon((.55, .19, .015), (.02, .015, .012), .10, .6), "porte_queue": lambda: ME.papillon((.62, .47, .05), (.02, .018, .015), .12, .9, True), "lune": lambda: ME.papillon((.42, .62, .40), (.55, .60, .42), .11, .25, True),
        "criquet": ME.insecte_criquet, "cigale": lambda: ME.insecte_volant("cigale"), "abeille": lambda: ME.insecte_volant("abeille"),
        "coccinelle": lambda: ME.coleo((.45, .025, .01), .008, (.01, .01, .01)), "dynaste": lambda: ME.coleo((.14, .15, .05), .038, None, 1.),
        "mante": ME.mante, "phasme": ME.phasme, "sauterelle": ME.sauterelle, "millepattes": ME.millepattes, "chenille": ME.chenille, "fourmi": lambda: ME.hymenoptere("fourmi"), "guepe": lambda: ME.hymenoptere("guepe"),
        "ephemere": ME.ephemere, "moustique": ME.moustique, "gerris": ME.gerris, "araignee": lambda: ME.araignee(__import__("random").Random(3)), "araignee_seule": lambda: ME.araignee(__import__("random").Random(3), False), "escargot": ME.escargot,
        "ecrevisse": lambda: ME.crustace((.30, .035, .015), u=.075), "crabe": lambda: ME.crustace((.07, .12, .17), True, .085),
        "lepisoste": ME.poisson, "crapet": lambda: ME.poisson_rond((.10, .16, .12), .19), "poisson_chat": lambda: ME.poisson_rond((.09, .08, .06), .55, True), "chauve_souris": ME.chauve_souris})

if __name__ == "__main__":
    A = sys.argv[sys.argv.index("--") + 1:]
    essai(A[0], A[1], int(A[2]) if len(A) > 2 else 48)
