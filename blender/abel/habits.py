"""Tenue de départ d'Abel : coupe relevée sur les silhouettes des vues blanches 01 à 05, plis lus dans leur ombrage."""
import math

import bpy
import numpy as np
from mathutils import Vector

import matieres as M
import t_commun as C
import visage as Vz

V = Vector
SF, SP = .0012533, .001267                       # m par pixel : vues de face et dos, vues de profil
YP = 529.0                                       # pixel du profil où y = 0


def doux(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unit(a):
    return a / (np.linalg.norm(a, axis=-1, keepdims=True) + 1e-12)


def spline(t, pts, x):
    """Catmull-Rom non uniforme (Hermite, tangentes bornées) de pts aux paramètres t, évaluée en x."""
    t, p, x = np.asarray(t, float), np.asarray(pts, float), np.asarray(x, float)
    if p.ndim == 1:
        return spline(t, p[:, None], x)[:, 0]
    if t[0] > t[-1]:
        return spline(-t, p, -x)
    d = np.diff(p, axis=0) / np.diff(t)[:, None]
    m = np.vstack([d[:1], (d[1:] + d[:-1]) / 2, d[-1:]])
    i = np.clip(np.searchsorted(t, x) - 1, 0, len(t) - 2)
    h = (t[i + 1] - t[i])[:, None]
    u = np.clip((x - t[i])[:, None] / h, 0, 1)
    return (2 * u ** 3 - 3 * u ** 2 + 1) * p[i] + (u ** 3 - 2 * u ** 2 + u) * h * m[i] + (-2 * u ** 3 + 3 * u ** 2) * p[i + 1] + (u ** 3 - u ** 2) * h * m[i + 1]


# ------------------------------------------------------------------ images : silhouettes et plis
class Planches:
    def __init__(self):
        self.lum, self.alpha = {}, {}
        for cle, nom in (("face", "01_BLANC_CORPS_FACE"), ("dos", "05_BLANC_CORPS_DOS"), ("g", "03_BLANC_CORPS_PROFIL_1"), ("d", "04_BLANC_CORPS_PROFIL_2")):
            im = bpy.data.images.load(str(Vz.IMAGES / f"{nom}.png"), check_existing=True)
            l, h = im.size
            a = np.empty(l * h * 4, np.float32)
            im.pixels.foreach_get(a)
            a = a.reshape(h, l, 4)[::-1]
            m = a[..., 3]
            L = a[..., :3].mean(2) * m + (1 - m) * .8
            self.alpha[cle] = m > .5
            self.lum[cle] = (Vz.flou(L, 3) - Vz.flou(L, 22)) * (Vz.flou(m.astype(np.float32), 5) > .97)

    def px(self, P, vue):
        if vue in ("face", "dos"):
            s = 1 if vue == "face" else -1
            return 512 + s * P[:, 0] / SF, (1520 if vue == "face" else 1523) - P[:, 2] / SF
        s = 1 if vue == "g" else -1
        return (YP if vue == "g" else 1007 - YP) + s * P[:, 1] / SP, (1505 if vue == "g" else 1521) - P[:, 2] / SP

    def plis(self, P, N):
        """Relief relatif (-1..1 environ) lu dans l'ombrage de la vue la plus de face."""
        h, tot = np.zeros(len(P)), np.zeros(len(P)) + 1e-6
        for vue, d in (("face", (0, -1, 0)), ("dos", (0, 1, 0)), ("g", (1, 0, 0)), ("d", (-1, 0, 0))):
            w = np.clip(N @ np.array(d, float) - .25, 0, 1) ** 1.5
            u, v = self.px(P, vue)
            L = self.lum[vue]
            i, j = np.clip(np.round(u).astype(int), 0, L.shape[1] - 1), np.clip(np.round(v).astype(int), 0, L.shape[0] - 1)
            h += L[j, i] * w
            tot += w
        return np.clip(h / tot * 9, -1, 1)

    def segments(self, vue, y):
        a = self.alpha[vue][int(y)]
        x = np.flatnonzero(np.diff(np.r_[0, a.astype(int), 0]))
        return [(x[i], x[i + 1]) for i in range(0, len(x), 2) if x[i + 1] - x[i] > 8]


# ------------------------------------------------------------------ nappes : grilles interpolées
class Nappe:
    """Surface échantillonnée P[v, u] ; u fermé ou non. Point, normale et longueur d'arc en (u, v) réels."""

    def __init__(self, P, ferme=True, sortant=None):
        self.P, self.ferme = P, ferme
        self.nv, self.nu = P.shape[:2]
        du = (np.roll(P, -1, 1) - np.roll(P, 1, 1)) if ferme else np.gradient(P, axis=1)
        self.N = unit(np.cross(du, np.gradient(P, axis=0)))
        c = P.mean(1, keepdims=True)
        if ((P - c) * self.N).sum() < 0:
            self.N = -self.N

    def at(self, u, v, h=0.0):
        """u en colonnes, v en lignes (réels)."""
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        s = u.shape
        u, v = u.ravel(), np.clip(v.ravel(), 0, self.nv - 1.0001)
        if not self.ferme:
            u = np.clip(u, 0, self.nu - 1.0001)
        i, j = np.floor(u).astype(int), np.floor(v).astype(int)
        a, b = (u - i)[:, None], (v - j)[:, None]
        i0, i1 = (i % self.nu, (i + 1) % self.nu) if self.ferme else (i, i + 1)
        f = lambda G: (G[j, i0] * (1 - a) + G[j, i1] * a) * (1 - b) + (G[j + 1, i0] * (1 - a) + G[j + 1, i1] * a) * b
        n = unit(f(self.N))
        return (f(self.P) + n * np.broadcast_to(np.asarray(h, float), s).ravel()[:, None]).reshape(*s, 3)

    def norm(self, u, v):
        e = 1e-9
        return unit(self.at(u, v, 1.0) - self.at(u, v, 0.0) + e)


def grille(P, ferme=True, dos=False):
    """Faces et UV (longueurs d'arc centrées sur la colonne 0) d'une grille P[v, u]."""
    nv, nu = P.shape[:2]
    seg = np.linalg.norm(np.diff(np.concatenate([P, P[:, :1]], 1) if ferme else P, axis=1), axis=2)
    arc = np.concatenate([np.zeros((nv, 1)), np.cumsum(seg, 1)], 1)
    if ferme:                                    # couture à l'opposé de la colonne 0
        moitie = nu // 2
        arc2 = arc.copy()
        arc2[:, moitie + 1:] = arc[:, moitie + 1:] - arc[:, -1:]
    lig = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1))])
    F, U = [], []
    for j in range(nv - 1):
        for i in range(nu if ferme else nu - 1):
            k = (i + 1) % nu
            F.append((j * nu + i, (j + 1) * nu + i, (j + 1) * nu + k, j * nu + k))
            if ferme:
                m = nu // 2
                a0, b0 = (arc[j, i], arc[j + 1, i]) if i <= m - 1 or i < m else (arc[j, i] - arc[j, -1], arc[j + 1, i] - arc[j + 1, -1])
                a1, b1 = (arc[j, i + 1], arc[j + 1, i + 1]) if i < m else (arc[j, i + 1] - arc[j, -1], arc[j + 1, i + 1] - arc[j + 1, -1])
            else:
                a0, b0, a1, b1 = arc[j, i], arc[j + 1, i], arc[j, i + 1], arc[j + 1, i + 1]
            if dos and nu // 4 <= i < nu - nu // 4:          # moitié arrière mesurée depuis la couture du dos
                d0, d1 = arc[j, m], arc[j + 1, m]
                a0, b0, a1, b1 = arc[j, i] - d0, arc[j + 1, i] - d1, arc[j, i + 1] - d0, arc[j + 1, i + 1] - d1
            U.append([(a0, -lig[j]), (b0, -lig[j + 1]), (b1, -lig[j + 1]), (a1, -lig[j])])
    return F, U


def oriente(ob, vers=None):
    """Normales vers l'extérieur."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


# ------------------------------------------------------------------ manteau
# z, demi-largeur, avant (y), arrière (y) : vues 01 et 03
BUSTE = np.array([
    (1.602, .080, -.055, .086), (1.578, .118, -.082, .102), (1.548, .165, -.108, .114), (1.518, .202, -.130, .123), (1.470, .213, -.155, .133), (1.400, .207, -.178, .141),
    (1.328, .194, -.192, .143), (1.253, .189, -.196, .132), (1.203, .185, -.198, .118), (1.153, .186, -.202, .114), (1.078, .205, -.208, .128), (1.028, .221, -.213, .139),
    (.952, .236, -.220, .153), (.877, .249, -.227, .166), (.802, .260, -.236, .177), (.745, .268, -.242, .183), (.722, .271, -.244, .185)])
NU_B = 88


def superellipse(th, a, av, ar, e=2.35):
    """Section du buste : th = 0 devant, tourne vers +x ; av < 0 < ar."""
    s, c = np.sin(th), np.cos(th)
    m, d = (av + ar) / 2, (ar - av) / 2
    k = (np.abs(s) ** e + np.abs(c) ** e) ** (-1 / e)
    return a * k * s, m - d * k * c


def buste(nv=64):
    z = np.interp(np.linspace(0, 1, nv), np.linspace(0, 1, 9), np.interp(np.linspace(0, 1, 9), (0, .16, 1), (1.602, 1.50, .722)))
    s = spline(BUSTE[:, 0], BUSTE[:, 1:], z)
    th = 2 * math.pi * np.arange(NU_B) / NU_B
    P = np.zeros((nv, NU_B, 3))
    for j in range(nv):
        x, y = superellipse(th, *s[j])
        P[j] = np.stack([x, y, np.full(NU_B, z[j])], 1)
    # légère ampleur : plis verticaux de la jupe, creux du croisement
    t = doux(-z, -1.10, -.75)[:, None]
    P[..., :2] *= 1 + (.010 * np.sin(th * 7 + .8) + .007 * np.sin(th * 11 + 2.1))[None, :, None] * t[..., None] * doux(np.abs(th - math.pi) * -1, -2.6, -2.0)[None, :, None]
    P[..., 2] -= t * .004 * np.sin(th * 3)[None]
    return Nappe(P), z


def cadre(nappe, U, Vv, ep, mat, nom, arrondi=.25, bosse=0.0, rayon_px=None, creux=.0015):
    """Pièce cousue sur une nappe : U, Vv grilles (réels), épaisseur ep, bord retombant."""
    m, n = U.shape
    a, b = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, m))
    d = np.minimum(np.minimum(a, 1 - a) * n, np.minimum(b, 1 - b) * m)
    h = ep * (1 - np.clip(1 - d / 1.0, 0, 1) ** 2 * .45) + bosse * np.sin(math.pi * a) * np.sin(math.pi * b)
    P = nappe.at(U, Vv, h)
    B = nappe.at(U, Vv, -.002)
    F, W = grille(P, ferme=False)
    verts = list(P.reshape(-1, 3))
    tour = [(0, i) for i in range(n)] + [(j, n - 1) for j in range(1, m)] + [(m - 1, i) for i in range(n - 2, -1, -1)] + [(j, 0) for j in range(m - 2, 0, -1)]
    k0 = len(verts)
    verts += [B[j, i] for j, i in tour]
    for k in range(len(tour)):
        l = (k + 1) % len(tour)
        p, q = tour[k], tour[l]
        F.append((p[0] * n + p[1], k0 + k, k0 + l, q[0] * n + q[1]))
        W.append([(0, 0), (0, .006), (.01, .006), (.01, 0)])
    ob = oriente(M.objet(nom, verts, F, W, mat))
    return ob, [V(P[p]) for p in tour]


def liser(nom, pts, mat="mackinaw", r=.0026, n=5, ferme=False):
    o = M.tube(nom, pts, r, mat, n=n, ferme=ferme)
    if mat in ("mackinaw", "drap"):                                # couture : fil sombre au fond du pli
        o.data.color_attributes["usure"].data.foreach_set("color", np.tile((.62, .60, .60, 1), len(o.data.vertices)).astype(np.float32))
    return o


def points(pts, normales, mat="fil", pas=.011, r=.0010, long=.011, nom="point"):
    """Points de reprise en travers d'un bord."""
    obs, acc = [], 0.0
    n = len(pts)
    for i in range(n - 1):
        a, b = V(pts[i]), V(pts[i + 1])
        L = (b - a).length
        while acc < L:
            p = a.lerp(b, acc / L)
            t = (b - a).normalized()
            no = V(normales[i])
            c = t.cross(no).normalized()
            obs.append(M.tube(nom, [p - c * long * .5 - no * .0016, p + no * .0004, p + c * long * .5 - no * .0016], r, mat, n=4, bouts=False))
            acc += pas
        acc -= L
    return obs


# col châle : (x, z, y ou None) ; y None = posé sur le buste
COL_I = [(.008, 1.412, None), (.000, 1.428, None), (-.036, 1.500, None), (-.060, 1.555, -.092), (-.077, 1.612, -.046), (-.082, 1.652, .022), (-.050, 1.668, .078), (0, 1.672, .094)]
COL_O = [(-.030, 1.372, None), (-.052, 1.392, None), (-.138, 1.478, None), (-.166, 1.542, -.075), (-.168, 1.566, .000), (-.142, 1.576, .072), (-.080, 1.574, .118), (0, 1.572, .132)]
COL_IG = [(-.079, 1.318, None), (-.050, 1.352, None), (.006, 1.430, None), (.036, 1.500, None), (.060, 1.555, -.092), (.077, 1.612, -.046), (.082, 1.652, .022), (.050, 1.668, .078)]
COL_OG = [(-.074, 1.312, None), (-.022, 1.362, None), (.072, 1.418, None), (.140, 1.490, None), (.166, 1.545, -.075), (.168, 1.566, .000), (.142, 1.576, .072), (.080, 1.574, .118)]


def col_chale(nap, surf):
    def pose(L, h):
        r = []
        for x, z, y in L:
            if y is None:
                hit = surf.bvh.ray_cast(V((x, -.6, z)), V((0, 1, 0)), 1)[0]
                y = hit.y - h
            r.append((x, y, z))
        return r
    dr_i, dr_o = pose(COL_I, .008), pose(COL_O, .010)
    ga_i, ga_o = pose(COL_IG, .018), pose(COL_OG, .020)
    I = np.array(dr_i + ga_i[::-1])
    O = np.array(dr_o + ga_o[::-1])
    n = 76
    t = np.linspace(0, len(I) - 1, n)
    I, O = spline(np.arange(len(I)), I, t), spline(np.arange(len(O)), O, t)
    c = (I + O) / 2
    ang = np.arctan2(c[:, 0], -(c[:, 1] - .02))
    ext = unit(np.stack([np.sin(ang), -np.cos(ang), np.full(n, .55)], 1))
    larg = np.linalg.norm(O - I, axis=1)[:, None]
    ctrl = c + ext * larg * (.27 + .10 * doux(c[:, 1], -.02, .09)[:, None])
    k = 9
    w = np.linspace(0, 1, k)[None, :, None]
    S = I[:, None] * (1 - w) ** 2 + 2 * ctrl[:, None] * w * (1 - w) + O[:, None] * w ** 2
    N = unit(np.cross(np.gradient(S, axis=0), np.gradient(S, axis=1)))
    if (N[n // 2, k // 2] @ np.array((0, .7, .7))) < 0:
        N = -N
    tw = unit(np.gradient(S, axis=1))
    fin = np.clip(np.minimum(np.arange(n), n - 1 - np.arange(n)) / 4, .35, 1)[:, None]
    # section fermée : dessus, bourrelet du bord, dessous, bord du cou
    ep = .0065
    # surpiqûre à 2,2 cm du bord : léger sillon
    dist = larg * (1 - w[0, :, 0][None])
    sillon = -.0022 * np.exp(-((dist - .022) / .006) ** 2)
    dessus = S + N * (ep * fin + sillon)[..., None]
    e = O[:, None]
    ro = .0078 * fin
    bour = np.stack([O + N[:, -1] * ro * math.cos(a) + tw[:, -1] * ro * 1.15 * math.sin(a) for a in (.35, .85, 1.35, 1.9, 2.5)], 1)
    dessous = S[:, ::-1] - N[:, ::-1] * (ep * fin)[..., None]
    bi = np.stack([I - tw[:, 0] * ep * fin * 1.0], 1)
    R = np.concatenate([dessus, bour, dessous[:, 1::2], bi], 1)
    F, U = grille(R, ferme=True)
    m = R.shape[1]
    F += [tuple(range(m)), tuple((n - 1) * m + i for i in range(m))[::-1]]
    U += [[(0, 0)] * m] * 2
    # tissu dans le sens du col : u le long, v en travers
    U = [[(b, a) for a, b in f] for f in U]
    ob = oriente(M.objet("col", R.reshape(-1, 3), F, U, "mackinaw", usure_bruit(R.reshape(-1, 3), .08)))
    return ob, I


def usure_bruit(P, force, graine=0):
    import t_corps
    return 1 + force * 2 * (t_corps.bruit3(np.asarray(P), 9, graine) * .6 + t_corps.bruit3(np.asarray(P), 40, graine + 1) * .4 - .5)


# manche : bord extérieur (x, z), bord intérieur (x, z), y du centre, demi-profondeur
MANCHE = [((.150, 1.512), (.150, 1.328), .003, .080), ((.196, 1.519), (.180, 1.318), .004, .088), ((.224, 1.503), (.186, 1.302), .006, .093), ((.258, 1.464), (.193, 1.278), .010, .094), ((.291, 1.404), (.203, 1.248), .014, .089),
          ((.326, 1.329), (.215, 1.218), .017, .083), ((.360, 1.258), (.240, 1.176), .018, .079), ((.392, 1.188), (.268, 1.120), .015, .076), ((.420, 1.120), (.296, 1.060), .008, .071),
          ((.440, 1.073), (.313, 1.018), .001, .067), ((.452, 1.040), (.328, .985), -.004, .066)]


def manche(s, pl, mat="mackinaw"):
    n, nv = 30, 40
    t = np.arange(len(MANCHE))
    A = np.array([(o[0], o[1], i[0], i[1], y, d) for o, i, y, d in MANCHE])
    L = spline(t, A, np.linspace(0, t[-1], nv))
    th = 2 * math.pi * np.arange(n) / n
    P = np.zeros((nv, n, 3))
    for j, (ox, oz, ix, iz, y, d) in enumerate(L):
        c, r = np.array(((ox + ix) / 2, (oz + iz) / 2)), np.array(((ox - ix) / 2, (oz - iz) / 2))
        P[j, :, 0] = s * (c[0] + r[0] * np.cos(th))
        P[j, :, 2] = c[1] + r[1] * np.cos(th)
        P[j, :, 1] = y + d * np.sin(th)
    nap = Nappe(P)
    k = doux(np.arange(nv), 6, 11) * (1 - doux(np.arange(nv), nv - 7, nv - 3))
    h = pl.plis(P.reshape(-1, 3), nap.N.reshape(-1, 3)).reshape(nv, n) * k[:, None] * .0055
    # plis de coude, en creux devant
    v = np.arange(nv)[:, None]
    for c0, a, f in ((19.5, .0045, 0), (22.6, .0055, .7), (25.8, .0045, 1.6), (29.5, .0030, 2.2)):
        h += -a * np.exp(-((v - c0 - 1.4 * np.sin(th + f)[None]) / .9) ** 2) * (.35 + .65 * np.clip(-np.sin(th + .4), 0, 1))[None]
    nap = Nappe(P + nap.N * h[..., None])
    # revers de manche : rabat épais puis ourlet rentré
    fin = nap.P[-1]
    ax = unit(nap.P[-1].mean(0) - nap.P[-6].mean(0))
    c = fin.mean(0)
    rad = unit(fin - c)
    lig = [nap.P[j] for j in range(nv)]
    anneaux = [(-.050, .0005), (-.050, .0065), (-.046, .0085), (-.024, .0088), (-.004, .0100), (.004, .0085), (.007, .002), (.003, -.006), (-.030, -.008)]
    lig += [fin + ax * a + rad * b for a, b in anneaux]
    G = np.stack(lig)
    F, U = grille(G)
    us = usure_bruit(G.reshape(-1, 3), .08, 3)
    us[(nv + 3) * n:(nv + 6) * n] *= 1.12                      # bord frotté
    ob = oriente(M.objet("manche", G.reshape(-1, 3), F, U, mat, us))
    pieces = [ob, liser("surpiqure", [V(p) for p in (fin + ax * -.030 + rad * .0090)], r=.0011, n=4, ferme=True)]
    # reprise du coude : drap gris cousu au fil gris, vers l'arrière et le dehors
    cu = .95 / (2 * math.pi) * n
    uu, vv = np.meshgrid(np.linspace(-1, 1, 11), np.linspace(-1, 1, 12))
    r = np.maximum(np.abs(uu), np.abs(vv))
    q = np.hypot(uu, vv) + 1e-9
    k = r / q * (1 + .06 * np.sin(3 * np.arctan2(vv, uu) + s))
    p, tour = cadre(nap, cu + uu * k * 4.0, 22.2 + vv * k * 3.3, .0032, "reprise", "reprise_coude", bosse=.0012)
    nn = [V(x) for x in nap.norm(cu + 4 * np.cos(np.linspace(0, 6.28, len(tour))), np.full(len(tour), 22.2))]
    pieces.append(p)
    pieces += points(tour + tour[:1], nn, pas=.0105, r=.0010, long=.013)
    return pieces, nap


def manteau(P, pl):
    nap, z = buste()
    th = 2 * math.pi * np.arange(NU_B) / NU_B
    nv = nap.nv
    # la matière du buste, percée au décolleté
    G = nap.P.copy()
    h = pl.plis(G.reshape(-1, 3), nap.N.reshape(-1, 3)).reshape(nv, NU_B)
    dos = np.clip(-np.cos(th), 0, 1)[None] * doux(-z, -1.5, -1.4)[:, None]
    G += nap.N * (np.clip(h, -.5, .5) * .004 * dos * (np.abs(np.sin(th)) > .1))[..., None]
    nap = Nappe(G)
    b = G[-1]
    c = b.mean(0)
    rad = unit((b - c) * (1, 1, 0))
    bas = [b + rad * .0025 + (0, 0, -.004), b + rad * .001 + (0, 0, -.009), b - rad * .006 + (0, 0, -.008), b - rad * .012 + (0, 0, .004), b - rad * .014 + (0, 0, .05)]
    R = np.concatenate([G, np.stack(bas)], 0)
    F, U = grille(R, dos=True)
    iz = np.array([p[1] for p in COL_IG]), np.array([p[0] for p in COL_IG])
    garde = []
    for k, f in enumerate(F):
        m = R.reshape(-1, 3)[list(f)].mean(0)
        dans = m[1] < .03 and m[2] > 1.395 and abs(m[0]) < np.interp(m[2], (1.395, 1.43, 1.50, 1.555, 1.61), (.0, .012, .046, .072, .090))
        garde.append(not (dans or m[2] > 1.592))
    F2, U2 = [f for f, g in zip(F, garde) if g], [u for u, g in zip(U, garde) if g]
    us = usure_bruit(R.reshape(-1, 3), .08, 1)
    us[(nv - 2) * NU_B:] *= 1.08
    corps = oriente(M.objet("buste", R.reshape(-1, 3), F2, U2, "mackinaw", us))
    entier = M.objet("tmp", R.reshape(-1, 3), F, U, "mackinaw")
    surf = C.Surface(entier)
    obs = [corps]

    def u_de_x(x, zz, dos=False):
        """Colonne de la nappe où x est atteint devant, à la hauteur zz."""
        j = np.interp(-zz, -z, np.arange(nv))
        uu = np.linspace(-NU_B / 4, NU_B / 4, 361)
        xs = nap.at(uu, np.full(361, j))[:, 0]
        return np.interp(x, xs, uu), j
    vz = lambda zz: np.interp(-np.asarray(zz), -z, np.arange(nv))
    # pan croisé : bord épais à x = -8 cm, posé par-dessus
    m, n = 34, 12
    zs = np.linspace(1.385, .7135, m)
    U_, V_ = np.zeros((m, n)), np.zeros((m, n))
    for j, zz in enumerate(zs):
        g = -.080 + .062 * doux(zz, 1.318, 1.385)
        for i, x in enumerate(np.linspace(g, .094, n)):
            U_[j, i], V_[j, i] = u_de_x(x, max(zz, .7225))
    a = np.linspace(0, 1, n)[None]
    ep = .0085 * (1 - doux(a, .75, 1.0)) + .0012
    Pp = nap.at(U_, V_, np.broadcast_to(ep, U_.shape))
    Pp[..., 2] = np.where(zs[:, None] < .7225, zs[:, None], Pp[..., 2])
    bord = nap.at(U_[:, :1] - .02, V_[:, :1], -.001)
    basp = Pp[-1:] + (0, .010, .004)
    Gp = np.concatenate([np.concatenate([bord, basp[:, :1]], 0), np.concatenate([Pp, basp], 0)], 1)
    Fp, Up = grille(Gp, ferme=False)
    # carreaux raccordés à ceux du buste : même origine d'arc
    dec = -np.interp(0, np.linspace(-.080, .094, n), np.linspace(0, .176, n))
    Up = [[(x + dec, y - (1.602 - 1.385) * 1.05) for x, y in f] for f in Up]
    obs.append(oriente(M.objet("pan", Gp.reshape(-1, 3), Fp, Up, "mackinaw", usure_bruit(Gp.reshape(-1, 3), .08, 1))))
    obs.append(liser("bord_pan", [V(p) for p in Pp[4:, 0]], r=.0042, n=6))
    obs.append(liser("piqure_pan", [V(p) for p in nap.at(U_[4:, 1] + .1, V_[4:, 1], .0088)], r=.0010, n=4))
    # coutures verticales
    for x in (.0945,):
        zz = np.linspace(1.375, .725, 26)
        uv = np.array([u_de_x(x, k) for k in zz])
        obs.append(liser("couture", [V(p) for p in nap.at(uv[:, 0], uv[:, 1], .0008)], r=.0021, n=5))
    vv = np.linspace(vz(1.575), nv - 1.01, 30)
    obs.append(liser("couture_dos", [V(p) for p in nap.at(np.full(30, NU_B / 2), vv, .0004)], r=.0019, n=5))
    # ourlet : bourrelet et surpiqûre
    uu = np.linspace(0, NU_B, NU_B // 2, endpoint=False)
    obs.append(liser("ourlet", [V(p) for p in nap.at(uu, np.full(len(uu), vz(.757)), .0006)], r=.0024, n=5, ferme=True))
    # boutons de corne
    for x, zz in [(a, b_) for b_ in (1.304, 1.196, 1.089) for a in (-.0463, .0585)]:
        u, j = u_de_x(x, zz)
        p, no = V(nap.at(u, j, .0088)), V(nap.norm(u, j))
        obs += bouton(p, no, .0145)
        if x < 0:
            t = V((1, 0, 0))
            obs.append(M.tube("boutonniere", [p + t * k_ + no * .0002 for k_ in (.012, .018, .025)], .0014, "fil", n=4))
    # poches plaquées à rabat
    for s in (-1, 1):
        def bande(z0, z1, x0, x1, nn, mm, ep_, nom, pointe=0.0):
            UU, VV = np.zeros((mm, nn)), np.zeros((mm, nn))
            for j in range(mm):
                for i in range(nn):
                    a_, b_ = i / (nn - 1), j / (mm - 1)
                    zz = z0 + (z1 - z0) * b_ - pointe * b_ * max(0, 1 - abs(a_ - .5) * 5) + .006 * pointe * 0
                    ca, cb = abs(a_ - .5) * 2, b_
                    r_ = max(0, ca - .86) / .14 * max(0, cb - .88) / .12 if not pointe else 0     # coins bas arrondis
                    u0, jj = u_de_x(s * (x0 + .012 * b_), zz)
                    u1 = s * (NU_B / 4) * x1
                    UU[j, i] = u0 + (u1 - u0) * (a_ * (1 - .04 * r_) + .02 * r_)
                    VV[j, i] = jj - r_ * .9
            return cadre(nap, UU, VV, ep_, "mackinaw", nom, bosse=.004 if not pointe else .001)
        p, tour = bande(1.052, .842, .100, .93, 12, 14, .0055, "poche")
        obs += [p, liser("bord_poche", [q for q in tour] , r=.0026, n=5, ferme=True)]
        p, tour = bande(1.070, 1.004, .094, .97, 13, 6, .0120, "rabat", .013)
        obs += [p, liser("bord_rabat", [q for q in tour], r=.0032, n=5, ferme=True)]
        u0, j = u_de_x(s * .150, 1.012)
        obs += bouton(V(nap.at(u0 * 1.0, j, .0125)), V(nap.norm(u0, j)), .0115)
    col, I = col_chale(nap, surf)
    obs.append(col)
    for s in (-1, 1):
        mm, nm = manche(s, pl)
        obs += mm
        # couture d'emmanchure : à l'intersection manche et buste
        anneau = nm.at(np.arange(30), np.full(30, 5.6), .0002)
        q = []
        for p in anneau:
            loc, no, d = surf.proche(V(p))
            q.append(loc + no * .0012 if d < .03 else V(p))
        q = [(q[i - 1] + q[i] * 2 + q[(i + 1) % 30]) / 4 for i in range(30)]
        obs.append(liser("emmanchure", q, r=.0024, n=5, ferme=True))
    bpy.data.objects.remove(entier, do_unlink=True)
    ob = M.fusion("abel_manteau", obs)
    P["manteau_nappe"] = nap
    return ob


def bouton(p, no, r):
    a = no.orthogonal().normalized()
    b = no.cross(a)
    prof = [(0, .0040), (.42, .0040), (.58, .0032), (.72, .0046), (.90, .0044), (1.0, .0026), (.92, 0)]
    vs, fs, us = [], [], []
    n = 14
    for q, h in prof[1:]:
        for k in range(n):
            t = 2 * math.pi * k / n
            vs.append(p + (a * math.cos(t) + b * math.sin(t)) * r * q + no * h)
    m = len(prof) - 1
    fs.append(tuple(range(n)))
    for j in range(m - 1):
        for k in range(n):
            l = (k + 1) % n
            fs.append((j * n + k, (j + 1) * n + k, (j + 1) * n + l, j * n + l))
    us = [[((vs[i] - p).dot(a), (vs[i] - p).dot(b)) for i in f] for f in fs]
    o = oriente(M.objet("bouton", vs, fs, us, "corne"))
    fil = [M.tube("fil_bouton", [p + a * s * r * .16 - b * r * .16 + no * .0046, p + a * s * r * .16 + b * r * .16 + no * .0046], .0009, "fil", n=4) for s in (-1, 1)]
    return [o] + fil


# ------------------------------------------------------------------ pantalon
def pantalon(P, pl):
    """Bassin et jambes d'un seul tenant ; silhouette de chaque jambe lue ligne à ligne sur les planches."""
    H = 32                                                          # demi-tour de bassin
    ny = np.concatenate([np.linspace(958, 1296, 40), [1303]])
    zj = (1520 - ny) * SF
    rangs = {-1: [], 1: []}
    for y in ny:
        a, b = pl.segments("face", y)[:2]
        yp = 1505 - (1520 - y) * SF / SP
        q = pl.segments("g", min(yp, 1286))
        q0, q1 = min(x for x, _ in q), max(x for _, x in q)
        av, ar = (q0 + 9 - YP) * SP, (q1 - YP) * SP
        rangs[-1].append(((a[0] - 512) * SF, (a[1] - 512) * SF, av, ar))
        rangs[1].append(((b[0] - 512) * SF, (b[1] - 512) * SF, av, ar))
    pont = 7
    n = H + 1 + pont
    zb = np.array([1.085, 1.06, 1.02, .98, .94, .90, .865])
    lb = np.array([(.160, -.135, .108), (.164, -.138, .110), (.172, -.142, .114), (.182, -.145, .120), (.190, -.146, .124), (.197, -.144, .124), (.202, -.140, .120)])
    tt = 2 * math.pi * np.arange(2 * H) / (2 * H)
    B = []
    for z, (a, av, ar) in zip(zb, lb):
        x, y = superellipse(tt, a, av, ar, 2.2)
        B.append(np.stack([x, y, np.full(2 * H, z)], 1))
    B = np.stack(B)
    verts = list(B.reshape(-1, 3))
    F, U = grille(B)
    F, U = list(F), list(U)
    base = (len(zb) - 1) * 2 * H
    zc = zb[-1] - .012
    devant, derriere = B[-1, 0], B[-1, H]
    ip = []
    for k in range(1, pont + 1):                                    # pont d'entrejambe, de l'arrière vers l'avant
        t = k / (pont + 1)
        ip.append(len(verts))
        verts.append(derriere * (1 - t) + devant * t + np.array((0, 0, -.030 * math.sin(math.pi * t))))
    faces, uvs = F, U
    for s in (1, -1):
        haut = [base + (s * k) % (2 * H) for k in range(H + 1)] + ip   # devant → côté → arrière → pont
        prem = np.array([verts[i] for i in haut])
        R = np.array(rangs[s])
        for c in range(4):
            R[:, c] = np.convolve(np.pad(R[:, c], 1, mode="edge"), (.25, .5, .25), "valid")
        zh = np.linspace(zc - .02, zj[0], 9)[:-1]
        ang = np.concatenate([np.linspace(0, math.pi, H + 1), math.pi + math.pi * np.arange(1, pont + 1) / (pont + 1)])
        G = []
        for z in np.concatenate([zh, zj]):
            i = np.interp(-z, -zj, np.arange(len(zj)))
            x0, x1, av, ar = (np.interp(i, np.arange(len(zj)), R[:, c]) for c in range(4))
            if z > zj[0]:
                e = (z - zj[0]) / (zc - zj[0])
                x_in, x_out = (x0, x1) if s > 0 else (x1, x0)
                x_in = x_in * (1 - e) + s * .004 * e
                x_out = x_out * (1 - e) + s * .204 * e
                av, ar = av * (1 - e) - .138 * e, ar * (1 - e) + .118 * e
            else:
                x_in, x_out = (x0, x1) if s > 0 else (x1, x0)
            cx, rx = (x_in + x_out) / 2, abs(x_out - x_in) / 2
            k = (np.abs(np.sin(ang)) ** 2.2 + np.abs(np.cos(ang)) ** 2.2) ** (-1 / 2.2)
            G.append(np.stack([cx + s * rx * np.sin(ang) * k, (av + ar) / 2 - (ar - av) / 2 * np.cos(ang) * k, np.full(n, z)], 1))
        G = np.stack(G)
        m = len(zh)
        nap = Nappe(G)
        h = pl.plis(G.reshape(-1, 3), nap.N.reshape(-1, 3)).reshape(G.shape[:2])
        for _ in range(2):
            h[1:-1] = (h[:-2] + 2 * h[1:-1] + h[2:]) / 4
            h = (np.roll(h, 1, 1) + 2 * h + np.roll(h, -1, 1)) / 4
        ouv = doux(-G[:, 0, 2], -.70, -.60)[:, None]
        G = G + nap.N * (h * .0135 * ouv)[..., None]
        # raccord lisse avec le bassin
        for j in range(3):
            w = (j + 1) / 4
            G[j] = G[j] * w + (prem + (0, 0, G[j, 0, 2] - zb[-1])) * (1 - w)
        # ourlet froncé rentré
        b = G[-1]
        c = b.mean(0)
        rad = unit((b - c) * (1, 1, 0))
        G = np.concatenate([G, np.stack([b * 1 + rad * -.004 + (0, 0, -.008), c + (b - c) * .86 + (0, 0, -.006), c + (b - c) * .80 + (0, 0, .03)])], 0)
        i0 = len(verts)
        verts += list(G.reshape(-1, 3))
        for i in range(n):
            k = (i + 1) % n
            f = (haut[i], i0 + i, i0 + k, haut[k])
            faces.append(f)
            uvs.append([(verts[q][0] + verts[q][1] * .5, verts[q][2]) for q in f])
        f2, u2 = grille(G)
        faces += [tuple(i0 + q for q in f) for f in f2]
        uvs += u2
        P.setdefault("jambes", {})[s] = Nappe(G)
    us = usure_bruit(np.array(verts), .10, 5)
    zz = np.array(verts)[:, 2]
    us *= 1 - .22 * (1 - doux(zz, .28, .50))                                                 # bas mouillé et sali
    ob = oriente(M.objet("pantalon", verts, faces, uvs, "drap", us))
    obs = [ob]
    for s in (-1, 1):
        nj = P["jambes"][s]
        k = nj.nv - 5
        obs.append(liser("couture_cote", [V(p) for p in nj.at(np.full(k, H / 2), np.arange(1, k + 1), .0002)], "drap", r=.0013, n=4))
    # ceinture montée
    ab = M.objet("tmp", B.reshape(-1, 3), F[:0], [], "drap") if False else None
    haut = B[0]
    for r_, dz in ((.0025, 0),):
        obs.append(M.tube("ceinture_montee", [V(p) + V((0, 0, dz)) for p in haut[::2]], .009, "drap", n=8, ferme=True, aplati=.35, ref=(0, 0, 1)))
    return M.fusion("abel_pantalon", obs)


# ------------------------------------------------------------------ bottes
# profil : devant (y, z), arrière (y, z), demi-largeur
BOTTE = [((-.060, .292), (.072, .292), .0530), ((-.060, .262), (.072, .262), .0530), ((-.059, .225), (.070, .226), .0525), ((-.060, .190), (.067, .192), .0510), ((-.066, .160), (.067, .156), .0490),
         ((-.079, .137), (.073, .117), .0465), ((-.096, .120), (.079, .078), .0455), ((-.114, .109), (.079, .045), .0450), ((-.130, .103), (.036, .036), .0430), ((-.150, .098), (-.026, .036), .0470),
         ((-.171, .094), (-.088, .036), .0510), ((-.192, .086), (-.148, .036), .0510), ((-.208, .072), (-.184, .037), .0440), ((-.216, .057), (-.206, .040), .0280)]


def botte(s, pl):
    n, nv = 32, 52
    t = np.arange(len(BOTTE))
    A = np.array([(*a, *b, w) for a, b, w in BOTTE])
    L = spline(t, A, np.linspace(0, t[-1], nv))
    th = 2 * math.pi * np.arange(n) / n
    G = np.zeros((nv, n, 3))
    for j, (ay, az, by, bz, w) in enumerate(L):
        k = (np.abs(np.sin(th)) ** 2.3 + np.abs(np.cos(th)) ** 2.3) ** (-1 / 2.3)
        c, r = np.array((ay + by, az + bz)) / 2, np.array((ay - by, az - bz)) / 2
        G[j, :, 0] = w * np.sin(th) * k
        G[j, :, 1] = c[0] + r[0] * np.cos(th) * k
        G[j, :, 2] = np.maximum(c[1] + r[1] * np.cos(th) * k, .034)
    nap = Nappe(G)
    v = np.arange(nv)[:, None]
    h = np.zeros((nv, n))
    for c0, a, f in ((13, .0028, 0), (16.5, .0034, .8), (20, .0026, 1.7)):                    # plis de cheville
        h -= a * np.exp(-((v - c0 - 1.1 * np.sin(2 * th + f)[None]) / .8) ** 2) * doux(np.abs(np.sin(th)), .35, .8)[None]
    for c0 in (37.5, 39.5):                                                                    # pli de marche
        h -= .0014 * np.exp(-((v - c0) / .6) ** 2) * doux(np.cos(th), 0, .6)[None]
    G = G + nap.N * h[..., None]
    nap = Nappe(G)
    b = G[0]
    c = b.mean(0)
    haut = [c + (b - c) * k + np.array((0, 0, dz)) for k, dz in ((.88, -.035), (.90, 0), (.95, .0025))]
    R = np.concatenate([np.stack(haut), G], 0)
    F, U = grille(R)
    F.append(tuple((len(R) - 1) * n + i for i in range(n)))
    U.append([(0, 0)] * n)
    us = usure_bruit(R.reshape(-1, 3), .16, 7)
    zz = R.reshape(-1, 3)[:, 2]
    us *= .80 + .20 * doux(zz, .05, .12)
    us += .20 * doux(-R.reshape(-1, 3)[:, 1], .185, .215)                                     # bout éraflé
    obs = [oriente(M.objet("tige", R.reshape(-1, 3), F, U, "cuir", us))]

    def ligne(uv, r=.0014, h_=.0006, mat="cuir"):
        uv = np.array(uv, float)
        q = spline(np.arange(len(uv)), uv, np.linspace(0, len(uv) - 1, 5 * len(uv)))
        return M.tube("piqure", [V(p) for p in nap.at(q[:, 0], q[:, 1], h_)], r, mat, n=5)
    # quartiers, contrefort, couture arrière
    for c_ in (1, -1):
        obs.append(ligne([(c_ * 3.0, 1), (c_ * 3.0, 14), (c_ * 3.4, 25), (c_ * 4.2, 31), (c_ * 7.0, 33.5), (c_ * 9.6, 33)], .0017))
        obs.append(ligne([(c_ * 3.9, 1), (c_ * 3.9, 14), (c_ * 4.3, 24), (c_ * 5.2, 29.5), (c_ * 7.6, 32), (c_ * 9.8, 31.6)], .0008))
        obs.append(ligne([(16, 16), (16 - c_ * 2.4, 17), (16 - c_ * 4.6, 21), (16 - c_ * 6.0, 26), (16 - c_ * 6.6, 29)], .0015))
    obs.append(ligne([(16, 0.5), (16, 8), (16, 16)], .0014))
    obs.append(ligne([(-8.4, 41), (-4, 39.4), (0, 39), (4, 39.4), (8.4, 41)], .0012))
    # languette
    uu, vv = np.meshgrid(np.linspace(-1.9, 1.9, 7), np.linspace(-.0, 27, 24))
    p, _ = cadre(nap, uu, vv, .0022, "cuir", "languette")
    p.data.color_attributes["usure"].data.foreach_set("color", np.tile((.72, .72, .72, 1), len(p.data.vertices)).astype(np.float32))
    obs.append(p)
    # œillets et lacets
    rangees = np.linspace(2.4, 26.5, 9)
    oeil = {}
    laiton = M.metal()
    for k, v0 in enumerate(rangees):
        for c_ in (1, -1):
            q, no = V(nap.at(c_ * 3.55, v0, .0012)), V(nap.norm(c_ * 3.55, v0))
            oeil[k, c_] = (q, no)
            a = no.orthogonal().normalized()
            b_ = no.cross(a)
            obs.append(M.tube("oeillet", [q + (a * math.cos(x) + b_ * math.sin(x)) * .0036 for x in np.linspace(0, 6.283, 9)[:-1]], .0011, laiton, n=4, ferme=True))
    for k in range(len(rangees) - 1):
        for c_ in (1, -1):
            w = np.linspace(0, 1, 9)
            q = nap.at(c_ * 3.55 * (1 - 2 * w), rangees[k + 1] * (1 - w) + rangees[k] * w, .0012 + (.0036 + .0011 * c_) * np.sin(math.pi * np.clip(w, .0, 1)) ** .5)
            obs.append(M.tube("lacet", [V(p) for p in q], .0017, "lacet", n=5))
    w = np.linspace(-1, 1, 9)
    obs.append(M.tube("lacet", [V(p) for p in nap.at(3.55 * w, np.full(9, rangees[8]), .0012 + .0030 * (1 - w ** 2) ** .5)], .0017, "lacet", n=5))
    o0 = (oeil[0, 1][0] + oeil[0, -1][0]) / 2 + V((0, -.010, 0))
    for c_ in (1, -1):
        obs.append(M.tube("lacet", [oeil[0, c_][0], o0.lerp(oeil[0, c_][0], .5) + V((0, -.004, 0)), o0], .0017, "lacet", n=5))
        obs.append(M.tube("boucle", C.courbe([o0, o0 + V((c_ * .018, -.007, .006)), o0 + V((c_ * .038, -.006, -.006)), o0 + V((c_ * .036, -.005, -.021)), o0 + V((c_ * .017, -.007, -.013)), o0 + V((0, -.002, -.001))], 4), .0017, "lacet", n=5))
        obs.append(M.tube("bout", C.courbe([o0, o0 + V((c_ * .008, -.007, -.013)), o0 + V((c_ * .013, -.006, -.034)), o0 + V((c_ * .012, -.004, -.050))], 4), .0016, "lacet", n=5))
    obs.append(M.tube("noeud", [o0 + V((-.0055, -.002, .001)), o0 + V((0, -.005, .001)), o0 + V((.0055, -.002, .001))], [.0032, .0042, .0032], "lacet", n=7))
    # semelle : trépointe, semelle, crampons, talon
    lg = [(-.222, .000), (-.216, .024), (-.196, .044), (-.160, .0565), (-.120, .0555), (-.070, .0465), (-.020, .0415), (.030, .0445), (.066, .0425), (.082, .028), (.087, .0)]
    yy = np.array([p[0] for p in lg])
    xx = np.array([p[1] for p in lg])
    tt = np.linspace(0, len(lg) - 1, 31)
    dem = np.stack([spline(np.arange(len(lg)), xx, tt), spline(np.arange(len(lg)), yy, tt)], 1)
    dem[:, 0] = np.maximum(dem[:, 0], 0)
    cont = np.concatenate([dem, dem[-2:0:-1] * (-1, 1)], 0)
    m = len(cont)
    cen = np.array((0, -.07))

    def tranche(niv, mat, us_=None):
        vs, fs, uv = [], [], []
        for e, z in niv:
            d = unit(cont - cen)
            vs += [(*(p + q * e), z) for p, q in zip(cont, d)]
        for j in range(len(niv) - 1):
            for i in range(m):
                k = (i + 1) % m
                fs.append((j * m + i, (j + 1) * m + i, (j + 1) * m + k, j * m + k))
                uv.append([(i * .012, niv[j][1]), (i * .012, niv[j + 1][1]), (i * .012 + .012, niv[j + 1][1]), (i * .012 + .012, niv[j][1])])
        for j in (0, len(niv) - 1):
            fs.append(tuple(j * m + i for i in range(m)))
            uv.append([(vs[j * m + i][0], vs[j * m + i][1]) for i in range(m)])
        return oriente(M.objet("semelle", vs, fs, uv, mat, lisse=False))
    obs.append(tranche([(-.006, .046), (.0005, .0455), (.0015, .042), (.0005, .039)], "cuir"))
    obs.append(tranche([(.0, .039), (.0015, .037), (.0015, .009), (-.002, .007)], "semelle"))
    for i in range(0, m, 3):                                                                   # crampons bas
        p, q = cont[i], cont[(i + 1) % m]
        y = (p[1] + q[1]) / 2
        if -.035 < y < .014:
            continue
        d = unit(((p + q) / 2 - cen)[None])[0]
        quad = [p + d * .001, q + d * .001, q - d * .017, p - d * .017]
        vs = [(*a, z) for z in (.011, 0) for a in quad]
        fs = [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        obs.append(oriente(M.objet("crampon", vs, fs, [[(vs[a][0], vs[a][2]) for a in f] for f in fs], "semelle", lisse=False)))
    for y0, y1 in ((.016, .070), (-.17, -.045)):                                               # cœur du talon et de l'avant
        vs = [(x * k, y, z) for z in (.011, .001) for x, y, k in ((-.030, y0, 1), (.030, y0, 1), (.030, y1, .85), (-.030, y1, .85))]
        fs = [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        obs.append(oriente(M.objet("crampon", vs, fs, [[(vs[a][0], vs[a][1]) for a in f] for f in fs], "semelle", lisse=False)))
    # chausson de feutre qui dépasse
    b = nap.at(np.arange(0, n, 2), np.zeros(n // 2), -.004)
    obs.append(M.tube("chausson", [V(p) + V((0, 0, .001)) for p in b], .0042, "laine", n=7, ferme=True))
    ob = M.fusion("botte", obs)
    for v in ob.data.vertices:                                                                 # semelle fine ; la tige rejoint sa hauteur à 15 cm
        z = v.co.z
        v.co.z = z * .028 / .046 if z < .046 else z if z > .15 else .028 + (z - .046) * (.15 - .028) / (.15 - .046)
    from mathutils import Matrix
    if s < 0:
        ob.data.transform(Matrix.Diagonal((-1, 1, 1, 1)))
        ob.data.flip_normals()
    ob.data.transform(Matrix.Translation((s * .1375, 0, 0)) @ Matrix.Rotation(math.radians(s * 9), 4, "Z"))
    return ob


# ------------------------------------------------------------------ dessous
def dessous(P):
    """Combinaison, chemise de flanelle et bretelles, taillées sur le corps par les outils communs."""
    import t_habits as H
    T = H.Tenue(P)
    T._dessous_obj = []
    H.combinaison(T)
    cb = T.pieces["combinaison"]["objet"]
    H.chemise(T, dessous=((C.Surface(cb), .002),))
    H.bretelles(T, T.pieces["chemise"]["objet"], P["pantalon"])
    P["encolure"] = encolure(P)
    # l'encolure passe par-dessus le cou sculpté, plus large que celui du gabarit
    cou = C.Surface(P["tete"], P["corps"])
    for k, e in (("combinaison", .0030), ("chemise", .0062)):
        for v in T.pieces[k]["objet"].data.vertices:
            if v.co.z > 1.40 and abs(v.co.x) < .20:
                o = V((0, .012, v.co.z - .02))
                d = v.co - o
                r = cou.rayon(o, d, .4)
                if r and (r[0] - o).length + e > d.length:
                    v.co = r[0] + d.normalized() * e
    P["habits"] = {"outil": T, "pieces": T.pieces}
    res = {k: T.pieces[k]["objet"] for k in ("combinaison", "chemise", "bretelles")}
    for k, o in res.items():
        o.name = "abel_" + k
    return res


def encolure(P):
    """Haut de la combinaison (col boutonné) et de la chemise de flanelle, posés sur le cou et la poitrine sculptés."""
    s0 = C.Surface(P["tete"], P["corps"])
    n, nv = 64, 18
    th = 2 * math.pi * np.arange(n) / n
    dev = np.clip(np.cos(th), 0, 1)
    obs = []
    prec = None
    for nom, mat, ec, haut in (("combinaison", "laine", .0035, 1.578 - .052 * dev ** 1.5), ("chemise", "flanelle", .0085, 1.592 - .135 * dev ** 2.2)):
        G = np.zeros((nv, n, 3))
        for i, a in enumerate(th):
            d = V((math.sin(a), -math.cos(a), 0))
            for j in range(nv):
                z = 1.36 + (haut[i] - 1.36) * j / (nv - 1)
                o = V((0, .012, z))
                r = s0.rayon(o, d, .4)
                r = (r[0] - o).length if r else .10
                lim = float(np.interp(-z, -BUSTE[:, 0], BUSTE[:, 1])) - .030
                G[j, i] = np.array(o) + np.array(d) * (min(r, max(lim, .080)) + ec)
        R = np.linalg.norm(G[..., :2] - (0, .012), axis=2)
        for _ in range(4):
            m = (np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4
            m[1:-1] = (m[:-2] + 2 * m[1:-1] + m[2:]) / 4
            R = np.maximum(R, m)
        if prec is not None:
            R = np.maximum(R, prec + .0035)
        prec = R
        G[..., 0], G[..., 1] = np.sin(th) * R, .012 - np.cos(th) * R
        rad = np.stack([np.sin(th), -np.cos(th), np.zeros(n)], 1)
        G = np.concatenate([G, (G[-1] + rad * .0012 + (0, 0, .0022))[None], (G[-1] - rad * .0022 + (0, 0, .001))[None], (G[-1] - rad * .0030 + (0, 0, -.012))[None]], 0)
        F, U = grille(G)
        obs.append(oriente(M.objet("encolure_" + nom, G.reshape(-1, 3), F, U, mat, usure_bruit(G.reshape(-1, 3), .10, 2))))
        nap = Nappe(G)
        if nom == "combinaison":
            c = nap.at(np.arange(n), np.full(n, nv - 3.0), .0006)
            obs.append(M.tube("cote", [V(p) for p in c], .0022, "laine", n=5, ferme=True, aplati=.6))
            obs.append(M.tube("patte", [V(p) for p in nap.at(np.full(10, .9), np.linspace(6, nv - 1.2, 10), .0004)], .0016, "laine", n=4))
            for v in (nv - 2.6, nv - 6.2, nv - 9.8):
                obs += bouton(V(nap.at(-.1, v, .0004)), V(nap.norm(-.1, v)), .0058)
        else:
            k = [i for i in range(-28, 29)]                                    # col rabattu, ouvert devant
            for s in (1, -1):
                ii = [i % n for i in range(4, 33)] if s > 0 else [(-i) % n for i in range(4, 33)]
                b = G[nv - 1][ii]
                r = rad[ii]
                w = np.linspace(1, .85, len(ii))[:, None]
                L = [b + r * .001, b + r * .003 + (0, 0, .010), b + r * .008 + (0, 0, .013), b + r * .014 + (0, 0, .004), b + r * (.019 * w) + np.array((0, 0, -.026)) * w, b + r * (.017 * w) + np.array((0, 0, -.026)) * w, b + r * .011 + (0, 0, .004)]
                Q = np.stack(L, 1)
                f, u = grille(Q, ferme=False)
                obs.append(oriente(M.objet("col", Q.reshape(-1, 3), f, u, mat)))
            obs.append(M.tube("bord_chemise", [V(p) for p in nap.at(np.arange(-12, 13), np.full(25, nv - 1.6), .0006)], .0015, mat, n=4))
    return M.fusion("abel_encolure", obs)


def cache(ob, dessus, dist=.06, marge=2, garde=None, force=None):
    """Retire de l'affichage ce que la couche du dessus recouvre (modificateur Masque, réversible)."""
    surf = C.Surface(*dessus)
    me = ob.data
    sous = np.zeros(len(me.vertices), bool)
    for v in me.vertices:
        n = v.normal
        p = ob.matrix_world @ v.co
        sous[v.index] = surf.bvh.ray_cast(p + n * 1e-4, n, dist)[0] is not None or surf.bvh.ray_cast(p - n * 1e-4, -n, .03)[0] is not None
    ar = np.array([e.vertices[:] for e in me.edges])
    for _ in range(marge):
        vis = ~sous
        t = vis[ar[:, 0]] | vis[ar[:, 1]]
        sous[ar[t].ravel()] = False
    co = np.array([v.co for v in me.vertices])
    if garde is not None:
        sous &= ~garde(co)
    if force is not None:
        sous |= force(co)
    g = ob.vertex_groups.new(name="cache")
    if sous.any():
        g.add([int(i) for i in np.flatnonzero(sous)], 1, "REPLACE")
    m = ob.modifiers.new("masque", "MASK")
    m.vertex_group, m.invert_vertex_group = "cache", True
    return sous.mean()


def construit(P):
    pl = Planches()
    rig = P["rig"]
    corps = C.Surface(P["gabarit"])
    P["pantalon"] = pantalon(P, pl)
    P["manteau"] = manteau(P, pl)
    P["bottes"] = M.fusion("abel_bottes", [botte(1, pl), botte(-1, pl)])
    d = dessous(P)
    P.update(d)
    J = {b.name: b.head_local for b in rig.data.bones}

    def bras_a_part(o):
        """Vrai pour les sommets des manches (îlots loin de l'axe) : le reste du manteau ne suit pas le bras."""
        import export
        me = o.data
        num, aire, _ = export.iles(me)
        s = np.zeros((len(aire), 2))
        n = np.zeros(len(aire))
        res = np.zeros(len(me.vertices), bool)
        for f, k in zip(me.polygons, num):
            s[k] += abs(f.center.x), f.center.z
            n[k] += 1
        m = (s[:, 0] / n > .215) & (s[:, 1] / n > 1.0)
        for f, k in zip(me.polygons, num):
            if m[k]:
                res[list(f.vertices)] = True
        return res

    def poids_manteau(p, manche_):
        w = corps.poids_en(p)
        if not manche_:
            f = .55 * float(doux(p.z, 1.40, 1.53))                     # sous l'aisselle, le buste reste avec la colonne
            for n in list(w):
                if any(m in n for m in ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "wrist")):
                    w[n] *= f
            t = sum(w.values())
            if t < .999:
                r = float(doux(p.z, 1.12, 1.34))
                for n, x in (("spine_04", r), ("spine_02", 1 - r)):
                    w[n] = w.get(n, 0) + (1 - t) * x
        if p.z < 1.02 and abs(p.x) < .30:                          # jupe : entre bassin et cuisses
            k = .92 * float(doux(-p.z, -1.02, -.84))
            g = float(doux(p.x, -.10, .10))
            j = {"pelvis": 1 - k, "thigh_l": k * g, "thigh_r": k * (1 - g)}
            a = float(doux(-p.z, -1.02, -.94))
            w = {n: w.get(n, 0) * (1 - a) + j.get(n, 0) * a for n in {*w, *j}}
        return w

    def poids_botte(p):
        c = "l" if p.x > 0 else "r"
        a = float(doux(p.z, .13, .24))
        b = float(doux(-p.y, .10, .15)) * (1 - a)
        return {"calf_" + c: a, "foot_" + c: (1 - a) * (1 - b), "ball_" + c: (1 - a) * b}
    mch = bras_a_part(P["manteau"])
    for o, f in ((P["pantalon"], corps.poids_en), (P["manteau"], None), (P["bottes"], poids_botte)):
        C.pese(o, [f(v.co) if f else poids_manteau(v.co, mch[v.index]) for v in o.data.vertices])
        C.arme(o, rig)
    man, pan, bot = P["manteau"], P["pantalon"], P["bottes"]
    col = lambda c: (c[:, 1] < .06) & (np.abs(c[:, 0]) < .115) & (c[:, 2] > 1.36)
    enc = P["encolure"]
    C.suit(enc, C.Surface(P["tete"], P["corps"]), rig)
    cache(P["chemise"], [man, pan], .11, force=lambda c: c[:, 2] > 1.37)
    cache(P["combinaison"], [P["chemise"], man, pan, bot], .11, force=lambda c: c[:, 2] > 1.36)
    cache(P["corps"], [P["combinaison"], P["chemise"], man, pan, bot], .11, force=lambda c: (c[:, 2] < .30) | (c[:, 2] > 1.075) | (np.abs(c[:, 0]) < .26))
    cache(P["tete"], [enc, man], .05, 3)
    cache(pan, [man], .001, force=lambda c: c[:, 2] > .945)       # haut du pantalon, jamais visible sous le manteau
