"""Constructions des lieux du grand bayou (chantier M21) : ponts, passerelle, chapelle et tombes, sucrerie en ruine, épave, cabane, pontons, barque.
Chargé par bayou_export.py dans la scène de la maquette (matières de bayou_maison.py) ; tout est en mètres, repère du plan (bayou_plan.py)."""
import math
import random

import bpy
import numpy as np
from mathutils import Vector

MATS = ["m_planche", "m_barque", "m_brique", "m_enduit_blanche", "m_ardoise_planteur", "m_fer", "lanterne", "m_verre", "m_bois_blanche", "m_volet_blanche", "m_corde", "d_cire", "d_flamme", "m_dedans_blanche", "d_rouge", "m_bois_piles",
        "m_clins_ecailles", "m_chaux_ecaillee", "vitrail_rouge", "vitrail_bleu", "vitrail_ambre", "vitrail_vert", "f_lierre", "f_fleur_blanche", "f_fleur_rouge"]
PLANCHE, VIEUX, BRIQUE, CHAUX, ARDOISE, FER, LANTERNE, VERRE, BLANC, VERT, CORDE, CIRE, FLAMME, DEDANS, ROUGE, GRIS = range(16)
ECAILLE, CHAULE, V_ROUGE, V_BLEU, V_AMBRE, V_VERT, LIERRE, F_BLANCHE, F_ROUGE = range(16, 25)
VITRAUX = (V_ROUGE, V_BLEU, V_AMBRE, V_VERT)


def materiaux():
    """Matières propres à la chapelle et au cimetière : peinture écaillée, chaux qui s'en va, verres de couleur, lierre, fleurs."""
    import bayou_maison as MA
    MA.mat_ville("m_clins_ecailles", "wood_peeling_paint_weathered", (.62, .60, .53), 1., .55, 1.6, pied=True, taches=.75)
    MA.mat_ville("m_chaux_ecaillee", "peeling_painted_wall", (.22, .212, .178), 1., .6, 2.0, pied=True, taches=.95)
    for n, c in (("vitrail_rouge", (.20, .016, .012)), ("vitrail_bleu", (.012, .035, .17)), ("vitrail_ambre", (.34, .15, .018)), ("vitrail_vert", (.018, .095, .045))):
        MA.mat_uni(n, c, .12)
    MA.B.mat_feuille("f_lierre", (.030, .060, .014), (.070, .105, .026), .4, .5)
    MA.B.mat_feuille("f_fleur_blanche", (.78, .76, .66), (.82, .78, .55), .4, .6)
    MA.B.mat_feuille("f_fleur_rouge", (.45, .015, .02), (.55, .07, .12), .4, .6)


def feuilles(B, rng, centres, mats, n, etale, taille):
    """Petites feuilles (ou pétales) en losange autour de points."""
    for c in centres:
        for _ in range(n):
            p = np.array(c, float) + [rng.gauss(0, etale[0]), rng.gauss(0, etale[1]), rng.gauss(0, etale[2])]
            a, l = rng.uniform(0, 6.283), rng.uniform(*taille)
            u, v = np.array([math.cos(a), math.sin(a), rng.uniform(-.7, .7)]) * l, np.array([-math.sin(a), math.cos(a), rng.uniform(-.7, .7)]) * l * .42
            B.faces([p, p + u * .5 + v, p + u, p + u * .5 - v], [(0, 1, 2, 3)], [((0, .5), (.5, 1), (1, .5), (.5, 0))], rng.choice(mats))


class Bois:
    """Poutres et planches orientées, dans un repère local (origine, cap)."""

    def __init__(self, o=(0, 0, 0), cap=0., gite=0.):
        self.v, self.f, self.uv, self.m, self.n = [], [], [], [], 0
        self.o, self.c, self.s, self.g = np.array(o, float), math.cos(cap), math.sin(cap), gite
        self.rng = random.Random(3)

    def monde(self, P):
        P = np.atleast_2d(np.asarray(P, float))
        x, y, z = P.T
        if self.g:                                                 # gîte : tourne autour de l'axe long (x)
            y, z = y * math.cos(self.g) - z * math.sin(self.g), y * math.sin(self.g) + z * math.cos(self.g)
        return np.c_[self.c * x - self.s * y, self.s * x + self.c * y, z] + self.o

    def faces(self, V, F, UV, mat):
        self.v.append(self.monde(V))
        for f, u in zip(F, UV):
            self.f.append([i + self.n for i in f])
            self.uv += list(u)
            self.m.append(mat)
        self.n += len(V)

    def poutre(self, p, q, l, h, mat, haut=(0, 0, 1), roulis=0.):
        """Boîte de p à q, de largeur l (horizontale) et d'épaisseur h."""
        p, q = np.asarray(p, float), np.asarray(q, float)
        d = q - p
        L = np.linalg.norm(d) + 1e-9
        d = d / L
        u = np.array(haut, float) if abs(d @ np.array(haut, float)) < .97 else np.array([1., 0, 0])
        a = np.cross(u, d)
        a /= np.linalg.norm(a)
        b = np.cross(d, a)
        if roulis:
            a, b = a * math.cos(roulis) + b * math.sin(roulis), b * math.cos(roulis) - a * math.sin(roulis)
        c = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        V = [w + a * i * l / 2 + b * j * h / 2 for w in (p, q) for i, j in c]
        F = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (3, 2, 1, 0), (4, 5, 6, 7)]
        t = self.rng.random() * 3
        larg = (l, h, l, h)
        UV = [((t, 0), (t + larg[k], 0), (t + larg[k], L), (t, L)) for k in range(4)] + [((t, 0), (t + l, 0), (t + l, h), (t, h))] * 2
        self.faces(V, F, UV, mat)

    def tube(self, P, R, mat, cotes=10, ferme=True):
        P = np.asarray(P, float)
        R = np.broadcast_to(np.asarray(R, float), len(P))
        T = np.gradient(P, axis=0)
        T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
        h = np.array([1., 0, 0]) if abs(T[0][0]) < .8 else np.array([0, 1., 0])
        V, a, L, UV = [], np.linspace(0, 2 * np.pi, cotes, endpoint=False), 0., []
        for i in range(len(P)):
            u = h - T[i] * (h @ T[i])
            h = u = u / np.linalg.norm(u)
            w = np.cross(T[i], u)
            V += list(P[i] + R[i] * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * w))
            L += np.linalg.norm(P[i] - P[i - 1]) if i else 0
            UV.append(L)
        F, U = [], []
        t = 2 * np.pi * float(R.max()) / cotes
        for i in range(len(P) - 1):
            for j in range(cotes):
                k = (j + 1) % cotes
                F.append((i * cotes + j, i * cotes + k, (i + 1) * cotes + k, (i + 1) * cotes + j))
                U.append(((j * t, UV[i]), (j * t + t, UV[i]), (j * t + t, UV[i + 1]), (j * t, UV[i + 1])))
        if ferme:
            for i, s in ((0, -1), (len(P) - 1, 1)):
                f = [i * cotes + j for j in range(cotes)][::s]
                F.append(tuple(f))
                U.append([(math.cos(a[j]) * R[i], math.sin(a[j]) * R[i]) for j in range(cotes)])
        self.faces(V, F, U, mat)

    def tourne(self, x, y, profil, mat, cotes=20):
        self.tube([(x, y, z + 1e-4 * i) for i, (z, r) in enumerate(profil)], [r for _, r in profil], mat, cotes)

    def quad(self, P, mat, uv=None):
        P = [np.asarray(p, float) for p in P]
        a, b = P[1] - P[0], P[-1] - P[0]
        L = np.linalg.norm(a) + 1e-9
        e = a / L
        U = uv or [((p - P[0]) @ e, np.linalg.norm((p - P[0]) - e * ((p - P[0]) @ e))) for p in P]
        self.faces(P, [tuple(range(len(P)))], [U], mat)

    def boite(self, a, b, mat):
        """Boîte alignée entre deux coins."""
        (x0, y0, z0), (x1, y1, z1) = a, b
        self.poutre((x0, (y0 + y1) / 2, (z0 + z1) / 2), (x1, (y0 + y1) / 2, (z0 + z1) / 2), y1 - y0, z1 - z0, mat)

    def mur(self, p, q, z0, z1, ep, mat, baies=(), ruine=None, arc=True):
        """Mur de p à q (plan), percé de baies (s0, s1, z0, z1) ; ruine(s) rend la hauteur restante. Monté par colonnes de 0,3 m, joints compris."""
        p, q = np.asarray(p, float), np.asarray(q, float)
        L = np.linalg.norm(q - p)
        d = (q - p) / L
        S = sorted({0., L} | {v for b in baies for v in b[:2]} | set(np.arange(0, L, .3 if ruine or arc and baies else 2.).round(3)))
        for s0, s1 in zip(S[:-1], S[1:]):
            if s1 - s0 < 1e-3:
                continue
            m = (s0 + s1) / 2
            haut = min(z1, ruine(m)) if ruine else z1
            T = [(z0, haut)]
            for a, b, c, e in baies:
                if a - 1e-4 <= s0 and s1 <= b + 1e-4:
                    e2 = e - (((m - (a + b) / 2) / ((b - a) / 2)) ** 2 * (b - a) * .32 if arc else 0)
                    T = [w for t0, t1 in T for w in ((t0, min(t1, c)), (max(t0, e2), t1)) if w[1] - w[0] > .02]
            for t0, t1 in T:
                n = np.array([-d[1], d[0]]) * ep / 2
                A, B = p + d * s0, p + d * s1
                V = [(*(A - n), t0), (*(B - n), t0), (*(B - n), t1), (*(A - n), t1), (*(A + n), t0), (*(B + n), t0), (*(B + n), t1), (*(A + n), t1)]
                F = [(0, 1, 2, 3), (5, 4, 7, 6), (3, 2, 6, 7), (4, 5, 1, 0), (4, 0, 3, 7), (1, 5, 6, 2)]
                u = [((s0, t0), (s1, t0), (s1, t1), (s0, t1)), ((s1, t0), (s0, t0), (s0, t1), (s1, t1))] + [((s0, 0), (s1, 0), (s1, ep), (s0, ep))] * 2 + [((0, t0), (ep, t0), (ep, t1), (0, t1))] * 2
                self.faces(V, F, u, mat)

    def objet(self, nom):
        me = bpy.data.meshes.new(nom)
        me.from_pydata(np.concatenate(self.v).tolist(), [], self.f)
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(self.uv, np.float32).ravel())
        for m in MATS:
            me.materials.append(bpy.data.materials[m])
        me.polygons.foreach_set("material_index", self.m)
        me.update()
        return bpy.data.objects.new(nom, me)


def garde_corps(B, P, mat, h=.95, pas=1.6, croix=False):
    """Lisse et potelets le long de la ligne P (points 3D)."""
    P = np.asarray(P, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    n = max(1, int(round(s[-1] / pas)))
    Q = np.array([[np.interp(t, s, P[:, k]) for k in range(3)] for t in np.linspace(0, s[-1], n + 1)])
    for q in Q:
        B.poutre(q - (0, 0, .15), q + (0, 0, h), .085, .085, mat)
    for a, b in zip(Q[:-1], Q[1:]):
        B.poutre(a + (0, 0, h), b + (0, 0, h), .11, .05, mat)
        if croix:
            B.poutre(a + (0, 0, .12), b + (0, 0, h - .08), .05, .04, mat), B.poutre(a + (0, 0, h - .08), b + (0, 0, .12), .05, .04, mat)
        else:
            B.poutre(a + (0, 0, h * .5), b + (0, 0, h * .5), .07, .035, mat)


def tablier(B, P, larg, mat, alea=.02, manque=0.):
    """Planches en travers de la ligne P (points 3D), deux longerons dessous."""
    P = np.asarray(P, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    f = lambda t: np.array([np.interp(t, s, P[:, k]) for k in range(3)])
    r, t = B.rng, 0.
    while t < s[-1]:
        l = r.uniform(.15, .20)
        if r.random() > manque:
            c, d = f(t), f(min(s[-1], t + .3)) - f(max(0, t - .1))
            n = np.array([-d[1], d[0], 0]) / (math.hypot(d[0], d[1]) + 1e-9)
            e = larg / 2 + r.uniform(-.05, .05)
            B.poutre(c - n * e + (0, 0, r.gauss(0, alea * .5)), c + n * e + (0, 0, r.gauss(0, alea * .5)), l - .012, .038, mat, np.cross(d / np.linalg.norm(d), n))
        t += l
    for a, b in zip(P[:-1], P[1:]):
        d = b - a
        n = np.array([-d[1], d[0], 0]) / (math.hypot(d[0], d[1]) + 1e-9)
        for sg in (-1, 1):
            B.poutre(a + n * sg * larg * .36 - (0, 0, .10), b + n * sg * larg * .36 - (0, 0, .10), .09, .15, mat)
    return f, s[-1]


def pont(a, b, zm, h):
    """Passerelle bossue : arche, pieux moisés, garde-corps croisés."""
    a, b = np.array(a, float), np.array(b, float)
    za, zb = h(*a) + .05, h(*b) + .05
    T = np.linspace(0, 1, 33)
    P = [(*(a + (b - a) * t), za + (zb - za) * t + (zm - (za + zb) / 2) * math.sin(math.pi * t) ** 1.25) for t in T]
    B = Bois()
    f, L = tablier(B, P, 1.9, PLANCHE, .012)
    d = (b - a) / np.linalg.norm(b - a)
    n = np.array([-d[1], d[0], 0])
    for s in (-1, 1):
        garde_corps(B, [np.array(p) + n * s * .92 for p in P], PLANCHE, 1.0, 2.1, True)
    for t in np.arange(2.2, L - 1.5, 3.7):
        c = f(t)
        if abs(t - L / 2) < 2.6:                                   # travée centrale libre pour les barques
            continue
        for s in (-1, 1):
            q = c + n * s * .8
            B.tube([(q[0] + n[0] * s * .15, q[1] + n[1] * s * .15, min(h(*c[:2]), 0) - 1.2), (*q[:2], c[2] - .1)], [.13, .11], PLANCHE, 12)
        B.poutre(c - n * 1.05 - (0, 0, .26), c + n * 1.05 - (0, 0, .26), .14, .16, PLANCHE)
        if c[2] > 1.3:
            B.poutre(c - n * .85 - (0, 0, .3), c + n * .9 - (0, 0, c[2] - .15), .08, .05, PLANCHE), B.poutre(c + n * .85 - (0, 0, .3), c - n * .9 - (0, 0, c[2] - .15), .08, .05, PLANCHE)
    return B.objet("pont"), [np.array(P[3]) + n * .92 + (0, 0, 1.0), np.array(P[-4]) - n * .92 + (0, 0, 1.0)]


def passerelle(P, h):
    """Caillebotis au ras de l'eau, vieux et de guingois, qui s'élève au-dessus du chenal."""
    P = np.asarray(P, float)
    H = np.array([h(*p) for p in P])
    prof = H < -.95
    d = np.array([min([np.linalg.norm(p - q) for q in P[prof]] or [99]) for p in P])
    z = .60 + 1.95 * np.clip(1 - np.maximum(d - 1.5, 0) / 9.5, 0, 1) ** 1.4
    z[:4], z[-4:] = np.maximum(z[:4], H[:4] + .06), np.maximum(z[-4:], H[-4:] + .06)
    z = np.maximum(z, H + .10)
    rng = np.random.default_rng(4)
    z = z + np.convolve(rng.normal(0, .05, len(z) + 4), np.ones(5) / 5, "valid")
    Q = np.c_[P, z]
    B = Bois()
    f, L = tablier(B, Q, 1.45, VIEUX, .03, .035)
    lampes, k = [], 0
    for t in np.arange(.6, L, 2.4):
        c, e = f(t), f(min(L, t + .5)) - f(max(0, t - .5))
        n = np.array([-e[1], e[0], 0]) / math.hypot(e[0], e[1])
        if d[min(len(d) - 1, int(t))] < 2.2:                         # travée au-dessus du chenal
            continue
        for s in (-1, 1):
            q, haut = c + n * s * .66, 1.0 if (k // 5) % 3 and s > 0 or c[2] > 1. else .12
            B.tube([(q[0], q[1], min(H.min(), -.6) - .5), (q[0] + rng.normal(0, .04), q[1] + rng.normal(0, .04), c[2] + haut)], [.075, .06], VIEUX, 9)
        B.poutre(c - n * .8 - (0, 0, .24), c + n * .8 - (0, 0, .24), .10, .12, VIEUX)
        if k % 9 == 4:
            q = c + n * .74
            B.poutre(q - (0, 0, .2), q + (0, 0, 1.75), .09, .09, VIEUX), B.poutre(q + (0, 0, 1.7), q + (0, 0, 1.7) - n * .35, .05, .05, VIEUX)
            lampes.append(q + (0, 0, 1.30) - n * .30)
        k += 1
    for a, b in zip(np.arange(.6, L - 2.4, 2.4), np.arange(3., L, 2.4)):          # main courante de corde, d'un seul côté
        i = int(round((a - .6) / 2.4))
        if (i // 5) % 3 == 0:
            continue
        p, q = f(a), f(b)
        e = q - p
        n = np.array([-e[1], e[0], 0]) / math.hypot(e[0], e[1])
        T = np.linspace(0, 1, 7)
        B.tube([p + (q - p) * t + n * .66 + (0, 0, .92 - .22 * math.sin(math.pi * t)) for t in T], .016, CORDE, 6)
    return B.objet("passerelle"), lampes


def chapelle(c, cap, z):
    B = Bois((c[0], c[1], z), cap)          # x : le long de la nef, porte en -x
    L, W, H, S = 9.6, 5.8, 3.5, .55
    for x in np.linspace(-L / 2 + .3, L / 2 - .3, 5):
        for y in (-W / 2 + .3, 0, W / 2 - .3):
            B.boite((x - .25, y - .25, -.6), (x + .25, y + .25, S - .1), BRIQUE)
    B.boite((-L / 2, -W / 2, S - .22), (L / 2, W / 2, S), PLANCHE)
    for k in range(int(W / .16)):
        y = -W / 2 + .08 + k * .16
        B.poutre((-L / 2 + .1, y, S + .012), (L / 2 - .1, y, S + .012), .152, .024, GRIS)
    fen = [(s - .45, s + .45, S + .9, S + 2.75) for s in (1.8, 4.8, 7.8)]
    B.mur((-L / 2, -W / 2), (L / 2, -W / 2), S, S + H, .16, BLANC, fen), B.mur((-L / 2, W / 2), (L / 2, W / 2), S, S + H, .16, BLANC, fen)
    B.mur((-L / 2, -W / 2), (-L / 2, W / 2), S, S + H, .16, BLANC, [(W / 2 - .7, W / 2 + .7, S - .1, S + 2.6)]), B.mur((L / 2, -W / 2), (L / 2, W / 2), S, S + H, .16, BLANC, [(W / 2 - .5, W / 2 + .5, S + 1.6, S + 3.1)])
    F = 2.9
    for x in (-L / 2, L / 2):                                    # pignons
        B.quad([(x - .08, -W / 2, S + H), (x - .08, W / 2, S + H), (x - .08, 0, S + H + F)], BLANC), B.quad([(x + .08, W / 2, S + H), (x + .08, -W / 2, S + H), (x + .08, 0, S + H + F)], BLANC)
    for s in (-1, 1):                                            # clins, ébrasements, toit
        for z_ in np.arange(S + .1, S + H, .17):
            for x0, x1 in ((-L / 2, -L / 2 + 1.35), (-L / 2 + 2.25, -L / 2 + 4.35), (-L / 2 + 5.25, -L / 2 + 7.35), (-L / 2 + 8.25, L / 2)) if S + .8 < z_ < S + 2.75 else ((-L / 2, L / 2),):
                B.poutre((x0, s * (W / 2 + .09), z_), (x1, s * (W / 2 + .09), z_), .02, .165, ECAILLE, roulis=s * .06 + B.rng.gauss(0, .025))
        a, n = math.atan2(F, W / 2), 17
        P = lambda t, x: np.array([x, s * (W / 2 + .45) * (1 - t) + s * .02 * t, S + H - .42 + (F + .46) * t])
        for k in range(n):
            t0, t1 = k / n, (k + 1.35) / n
            B.quad([P(t0, -L / 2 - .4)[[0, 1, 2]] + (0, 0, .05), P(t0, L / 2 + .4) + (0, 0, .05), P(min(t1, 1), L / 2 + .4) + (0, 0, .02), P(min(t1, 1), -L / 2 - .4) + (0, 0, .02)][::s], ARDOISE)
        B.quad([P(0, -L / 2 - .4), P(0, L / 2 + .4), P(1, L / 2 + .4), P(1, -L / 2 - .4)][::-s], PLANCHE)
        for k in range(3):                                        # vitraux passés
            x = -L / 2 + 1.8 + 3 * k
            for u in (-.42, 0, .42):
                B.poutre((x + u, s * W / 2, S + .9), (x + u, s * W / 2, S + 2.6), .05, .05, VERT)
            for v in (.9, 1.4, 1.9, 2.4):
                B.poutre((x - .45, s * W / 2, S + v), (x + .45, s * W / 2, S + v), .05, .05, VERT)
            for i in range(4):                                     # verres de couleur, dépareillés
                for j in range(7):
                    u0, v0 = -.45 + i * .225, .9 + j * (1.85 / 7)
                    q = [(x + u0, s * W / 2, S + v0), (x + u0 + .22, s * W / 2, S + v0), (x + u0 + .22, s * W / 2, S + v0 + .26), (x + u0, s * W / 2, S + v0 + .26)]
                    m = VITRAUX[(i * 3 + j * 5 + k + B.rng.randrange(2)) % 4]
                    B.quad(q, m), B.quad(q[::-1], m)
    # clins des deux pignons (la façade n'était qu'une plaque), planches cornières, chambranles et fronton de la porte
    for x, sens in ((-L / 2 - .09, -1), (L / 2 + .09, 1)):
        for z_ in np.arange(S + .1, S + H + F - .15, .17):
            l = W / 2 + .05 if z_ < S + H else (W / 2) * (1 - (z_ - S - H) / F)
            porte = sens < 0 and z_ < S + 2.68
            fente = sens > 0 and S + 1.55 < z_ < S + 3.15
            trou = .82 if porte else .55 if fente else 0.
            for y0, y1 in (((-l, -trou), (trou, l)) if trou else ((-l, l),)):
                if y1 - y0 > .08:
                    B.poutre((x, y0, z_), (x, y1, z_ + B.rng.gauss(0, .006)), .02, .165, ECAILLE, roulis=B.rng.gauss(0, .022))
        for s in (-1, 1):
            B.poutre((x, s * (W / 2 + .07), S - .2), (x, s * (W / 2 + .07), S + H + .05), .08, .16, BLANC)
            B.poutre((x + sens * .02, s * (W / 2 + .3), S + H - .22), (x + sens * .02, 0, S + H + F + .02), .07, .17, BLANC)
    for s in (-1, 1):
        B.poutre((-L / 2 - .13, s * .79, S), (-L / 2 - .13, s * .79, S + 2.66), .09, .14, VIEUX)
        B.poutre((-L / 2 - .13, s * 1.0, S + 2.7), (-L / 2 - .13, 0, S + 3.12), .09, .11, VIEUX)
    B.poutre((-L / 2 - .13, -1.0, S + 2.69), (-L / 2 - .13, 1.0, S + 2.69), .11, .13, VIEUX)
    B.boite((-L / 2 + .2, -.85, S + H + F - .9), (-L / 2 + 1.9, .85, S + H + F + 1.3), BLANC)          # clocheton
    zt = S + H + F + 1.3
    for x0, y0 in ((.3, -.75), (.3, .75), (1.8, -.75), (1.8, .75)):
        B.poutre((-L / 2 + x0, y0, zt), (-L / 2 + x0, y0, zt + 1.2), .14, .14, BLANC)
    cx = -L / 2 + 1.05
    q = [(cx - 1.05, -1.05, zt + 1.2), (cx + 1.05, -1.05, zt + 1.2), (cx + 1.05, 1.05, zt + 1.2), (cx - 1.05, 1.05, zt + 1.2)]
    for i in range(4):
        B.quad([q[i], q[(i + 1) % 4], (cx, 0, zt + 3.5)], ARDOISE)
    B.quad(q[::-1], PLANCHE)
    pivot = B.monde((cx, 0, zt + .92))[0]
    B.poutre((cx, -.75, zt + .98), (cx, .75, zt + .98), .1, .12, VIEUX)
    C = Bois((0, 0, 0))
    C.tourne(0, 0, [(-.67, .36), (-.62, .37), (-.47, .27), (-.22, .22), (-.10, .1)], FER)
    C.poutre((0, 0, -.10), (0, 0, .02), .07, .07, FER), C.poutre((0, 0, -.2), (0, 0, -.72), .03, .03, FER)
    # rosace au-dessus de la porte
    P_ = lambda a, r, x=-L / 2 - .17: (x, r * math.cos(a), S + H + .55 + r * math.sin(a))
    n = 24
    for k in range(n):
        a0, a1, p = k * math.tau / n, (k + 1) * math.tau / n, k // 3
        # cœur d'ambre, huit pétales bleus et rouges, couronne de petits verres dépareillés
        for r0, r1, m in ((.0, .14, V_AMBRE), (.14, .36, V_BLEU if p % 2 else V_ROUGE), (.36, .48, VITRAUX[(k * 3 + p) % 4])):
            q = [P_(a0, max(r0, .002)), P_(a0, r1), P_(a1, r1), P_(a1, max(r0, .002))]
            B.quad(q, m), B.quad(q[::-1], m)
        for r in (.14, .36, .48):
            B.poutre(P_(a0, r), P_(a1, r), .022, .022, FER)
        if k % 3 == 0:
            B.poutre(P_(a0, .14), P_(a0, .48), .022, .022, FER)
        B.poutre(P_(a0, .545, -L / 2 - .17), P_(a1, .545, -L / 2 - .17), .09, .09, VIEUX)
    # lierre qui grimpe à l'angle, herbes folles au pied des murs
    g = random.Random(21)
    for _ in range(420):
        t = g.random() ** 1.6
        feuilles(B, g, [(L / 2 + .14 - g.random() * 1.9 * (1 - t), W / 2 + .14, S - .4 + t * 3.6)], [LIERRE], 5, (.07, .02, .07), (.05, .11))
        if g.random() < .5:
            feuilles(B, g, [(L / 2 + .14, W / 2 + .14 - g.random() * 1.6 * (1 - t), S - .4 + t * 3.1)], [LIERRE], 5, (.02, .07, .07), (.05, .11))
    for _ in range(300):
        s, x = g.choice((-1, 1)), g.uniform(-L / 2, L / 2)
        feuilles(B, g, [(x, s * (W / 2 + g.uniform(.05, .45)), g.uniform(0, .2))], [LIERRE], 6, (.1, .06, .06), (.06, .14))
    B.poutre((cx, 0, zt + 3.4), (cx, 0, zt + 4.6), .07, .07, FER), B.poutre((cx, -.32, zt + 4.2), (cx, .32, zt + 4.2), .07, .07, FER)
    for s in (-1, 1):                                             # porte ouverte à deux vantaux, marches
        B.poutre((-L / 2 - .1, s * .72, S + 1.25), (-L / 2 - .78, s * 1.02, S + 1.25), .06, 2.5, VERT)
    for k in range(3):
        x0, x1, haut = -L / 2 - .35 * (3 - k) - .1, -L / 2 - .35 * (2 - k) - .1, S - .19 * (2 - k) - .02
        B.boite((x0 + .03, -1.08, -.2), (x1, 1.08, haut - .07), VIEUX)
        for i in range(14):                                       # usées au milieu par les pas
            y = -1.1 + i * .157
            h_ = haut - .028 * math.exp(-((y + .08) / .42) ** 2) - B.rng.uniform(0, .006)
            B.boite((x0, y, h_ - .05), (x1 - .004, y + .155, h_), PLANCHE)
    for k in range(5):                                            # bancs, autel, cierges
        x = -L / 2 + 2.2 + k * 1.05
        for s in (-1, 1):
            r = B.rng.gauss(0, .05)
            B.poutre((x + r, s * .55, S + .47), (x - r, s * 2.45, S + .47), .36, .04, GRIS), B.poutre((x + .2 + r, s * .55, S + .8), (x + .2 - r, s * 2.45, S + .8), .03, .30, GRIS)
            for y in (.65, 2.35):
                B.boite((x - .16, s * y - .02, S), (x + .20, s * y + .02, S + .46), GRIS)
    x = L / 2 - 1.3
    B.boite((x - .35, -1., S), (x + .35, 1., S + .95), DEDANS), B.boite((x - .42, -1.1, S + .95), (x + .42, 1.1, S + 1.0), GRIS)
    B.poutre((L / 2 - .15, 0, S + 1.1), (L / 2 - .15, 0, S + 2.7), .09, .05, VIEUX), B.poutre((L / 2 - .15, -.45, S + 2.2), (L / 2 - .15, .45, S + 2.2), .09, .05, VIEUX)
    lum = []
    for k in range(13):
        y, hh = -.95 + .158 * k, B.rng.uniform(.10, .26)
        B.tourne(x + B.rng.uniform(-.2, .2), y, [(S + 1.0, .022), (S + 1.0 + hh, .02)], CIRE, 10), B.tourne(x, y, [(S + 1.02 + hh, .004), (S + 1.04 + hh, .008), (S + 1.07 + hh, .001)], FLAMME, 6)
    lum.append(B.monde((x - .2, 0, S + 1.55))[0])
    return B.objet("chapelle"), lum, C.objet("cloche"), pivot


def tombes(c, h, n=15):
    """Tombeaux maçonnés hors sol, croix penchées, grille de fer."""
    r, O, places, cierges = random.Random(8), Bois(), [], []
    for k in range(400):
        a, d = r.uniform(0, 6.283), r.uniform(8.2, 17)
        x, y = c[0] + d * math.cos(a), c[1] + d * math.sin(a) * .85
        if h(x, y) > .35 and all(math.dist((x, y), q) > 3.1 for q in places) and not (abs(x - c[0]) < 3 and y < c[1]):
            places.append((x, y))
        if len(places) >= n:
            break
    for k, (x, y) in enumerate(places):
        B = Bois((x, y, h(x, y) - .1), r.choice((0, math.pi / 2)) + r.gauss(0, .1), r.gauss(0, .035))
        L, W, H = r.uniform(1.9, 2.3), r.uniform(.95, 1.25), r.uniform(.8, 1.7)
        g = random.Random(100 + k)
        B.boite((-L / 2 - .15, -W / 2 - .15, -.2), (L / 2 + .15, W / 2 + .15, .18), CHAULE), B.boite((-L / 2, -W / 2, .18), (L / 2, W / 2, H), CHAULE if k % 3 else BRIQUE)
        B.boite((-L / 2 - .08, -W / 2 - .08, H), (L / 2 + .08, W / 2 + .08, H + .1), CHAULE)
        if k % 2:
            for s in (-1, 1):
                B.quad([(-L / 2, s * W / 2, H + .1), (L / 2, s * W / 2, H + .1), (L / 2, 0, H + .5), (-L / 2, 0, H + .5)][::s], CHAULE)
                B.quad([(s * L / 2, -W / 2, H + .1), (s * L / 2, W / 2, H + .1), (s * L / 2, 0, H + .5)][::s], CHAULE)
            zc = H + .45
        else:
            a = np.linspace(0, math.pi, 13)
            for q0, q1 in zip(a[:-1], a[1:]):
                B.quad([(-L / 2, W / 2 * math.cos(q0), H + .1 + .38 * math.sin(q0)), (-L / 2, W / 2 * math.cos(q1), H + .1 + .38 * math.sin(q1)), (L / 2, W / 2 * math.cos(q1), H + .1 + .38 * math.sin(q1)), (L / 2, W / 2 * math.cos(q0), H + .1 + .38 * math.sin(q0))], CHAULE)
            for s in (-1, 1):
                B.quad([(s * L / 2, W / 2 * math.cos(q), H + .1 + .38 * math.sin(q)) for q in a][::s], CHAULE)
            zc = H + .46
        if k % 3:                                                   # l'enduit est tombé au pied : assises de briques apparentes, au bord irrégulier
            for s in (-1, 1):
                u, n = g.uniform(-L / 2 + .45, L / 2 - .45), g.randint(2, 6)
                large = g.uniform(.35, .8)
                for r_ in range(n):
                    l = large * (1 - .75 * r_ / n) * g.uniform(.7, 1.15)
                    x_ = u - l / 2 + (r_ % 2) * .08 + g.gauss(0, .04)
                    for b_ in range(max(1, int(l / .17))):
                        x0_ = min(max(x_ + b_ * .17, -L / 2 + .03), L / 2 - .19)
                        B.boite((x0_, min(s * (W / 2 - .03), s * (W / 2 + .006)), .19 + r_ * .07), (x0_ + .158, max(s * (W / 2 - .03), s * (W / 2 + .006)), .19 + r_ * .07 + .058), BRIQUE if g.random() < .7 else VIEUX)
        feuilles(B, g, [(g.uniform(-L / 2, L / 2), g.uniform(-W / 2, W / 2) * .4, zc - .05) for _ in range(g.randint(0, 5))], [LIERRE], 16, (.12, .09, .025), (.025, .06))
        m = FER if k % 4 == 0 else CHAULE
        B.poutre((-L / 2 + .15, 0, zc - .1), (-L / 2 + .15, 0, zc + .75), .10, .08, m), B.poutre((-L / 2 + .15, -.24, zc + .5), (-L / 2 + .15, .24, zc + .5), .10, .08, m)
        B.boite((-L / 2 - .03, -W / 2 + .15, .35), (-L / 2 + .01, W / 2 - .15, H - .15), ARDOISE)          # la plaque d'ardoise
        for a_, b_ in (((-W / 2 + .09, .29), (W / 2 - .09, .35)), ((-W / 2 + .09, H - .15), (W / 2 - .09, H - .09)), ((-W / 2 + .09, .35), (-W / 2 + .15, H - .15)), ((W / 2 - .15, .35), (W / 2 - .09, H - .15))):
            B.boite((-L / 2 - .075, a_[0], a_[1]), (-L / 2 + .01, b_[0], b_[1]), CHAULE)                    # son cadre en saillie
        for j in range(max(2, int((H - .65) / .11))):                                                       # lignes gravées, effacées par endroits
            l_ = (W - .5) * g.uniform(.35, .9)
            for u_ in np.arange(-l_ / 2, l_ / 2, .055):
                if g.random() < .78:
                    B.boite((-L / 2 - .034, u_, H - .27 - j * .11), (-L / 2 - .02, u_ + g.uniform(.022, .045), H - .27 - j * .11 + g.uniform(.022, .04)), CHAULE)
        for sx in (-1, 1):                                                                                  # pilastres d'angle et bandeau sous la corniche
            for sy in (-1, 1):
                x_, y_ = sx * (L / 2 - .05), sy * (W / 2 - .05)
                B.boite((x_ - .085, y_ - .085, .18), (x_ + .085, y_ + .085, H), CHAULE)
        B.boite((-L / 2 - .045, -W / 2 - .045, H - .07), (L / 2 + .045, W / 2 + .045, H - .02), CHAULE)
        if k % 5 == 1:                                              # grille
            for s in (-1, 1):
                for u in np.arange(-L / 2 - .6, L / 2 + .61, .14):
                    B.poutre((u, s * (W / 2 + .55), -.1), (u, s * (W / 2 + .55), .95), .018, .018, FER)
                B.poutre((-L / 2 - .6, s * (W / 2 + .55), .8), (L / 2 + .6, s * (W / 2 + .55), .8), .03, .02, FER)
        if k % 3 != 2:                                              # bouquets fanés ou frais dans un pot
            y = g.uniform(-.3, .3)
            B.tourne(-L / 2 - .3, y, [(.08, .05), (.16, .08), (.26, .05), (.30, .065)], BRIQUE if k % 2 else VIEUX, 10)
            for _ in range(7):
                B.poutre((-L / 2 - .3, y, .28), (-L / 2 - .3 + g.gauss(0, .06), y + g.gauss(0, .06), .46), .006, .006, VERT)
            feuilles(B, g, [(-L / 2 - .3, y, .47)], [F_BLANCHE if k % 4 < 2 else F_ROUGE], 46, (.06, .06, .03), (.025, .05))
        if k % 2 == 0:                                              # cierges sur la dalle
            for j in range(g.randint(2, 6)):
                x_, y_, hh = -L / 2 - .12 + g.uniform(-.05, .05), g.uniform(-W / 2, W / 2), g.uniform(.05, .17)
                B.tourne(x_, y_, [(.18, .018), (.18 + hh, .016)], CIRE, 8), B.tourne(x_, y_, [(.19 + hh, .004), (.21 + hh, .007), (.235 + hh, .001)], FLAMME, 6)
            cierges.append(B.monde((-L / 2 - .3, 0, .42))[0])
        feuilles(B, g, [(g.uniform(-L / 2, L / 2), s_ * (W / 2 + .2), .06) for s_ in (-1, 1) for _ in range(5)], [LIERRE], 9, (.12, .06, .05), (.05, .12))
        V, i = np.concatenate(B.v), 0
        for f, m in zip(B.f, B.m):                                  # briques couchées sur les faces verticales
            n = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]])
            n = n / (np.linalg.norm(n) + 1e-9)
            if m in (CHAULE, BRIQUE) and abs(n[2]) < .7:
                e = np.array([-n[1], n[0], 0]) / math.hypot(n[0], n[1])
                B.uv[i:i + len(f)] = [(float(V[j] @ e), float(V[j][2])) for j in f]
            i += len(f)
        O.v.append(np.concatenate(B.v)), O.f.extend([[i + O.n for i in f] for f in B.f]), O.uv.extend(B.uv), O.m.extend(B.m)
        O.n += B.n
    return O.objet("tombes"), places, cierges


def sucrerie(c, cap, z):
    B = Bois((c[0], c[1], z), cap)
    r = B.rng
    b = lambda k, n: [((i + .5) * 3.6 + .55, (i + .5) * 3.6 + 2.05, .1 if i in k else 1.1, 3.3) for i in range(n)]
    crete = lambda ph, bas, haut: (lambda s: bas + (haut - bas) * max(0., min(1., .5 + .42 * math.sin(s * .42 + ph) + .20 * math.sin(s * 1.3 + 2 * ph) + .08 * math.sin(s * 5.1))) // .09 * .09)
    B.mur((-11.5, -6), (11.5, -6), -.4, 7, .5, BRIQUE, b((2,), 6), crete(.4, 1.6, 6.4)), B.mur((-11.5, 6), (11.5, 6), -.4, 7, .5, BRIQUE, b((1, 4), 6), crete(2.6, .7, 5.6))
    B.mur((-11.5, -6), (-11.5, 6), -.4, 9, .5, BRIQUE, [(4.6, 7.4, .0, 3.6), (5.2, 6.8, 4.7, 6.3)], lambda s: 8.6 - abs(s - 6) * .62 // .09 * .09 - (1.2 if s > 9 else 0))
    B.mur((11.5, -6), (11.5, 6), -.4, 7, .5, BRIQUE, [(4.8, 7.2, .0, 3.2)], crete(1.1, .5, 4.2)), B.mur((2.5, -6), (2.5, 3.5), -.4, 5, .4, BRIQUE, [(3, 4.6, 0, 2.5)], crete(4.2, .4, 3.6))
    x0, y0 = 15.5, 2.                                                # cheminée carrée, couronne, base voûtée
    for k in range(48):
        z0, t = -.4 + k * .32, k / 47
        w = 1.55 - .62 * t + (.12 if k in (5, 6, 43, 44, 45) else 0)
        if k == 47:
            break
        for a in range(4):
            q = a * math.pi / 2
            p = [np.array([x0 + math.cos(q + s) * w * 1.414, y0 + math.sin(q + s) * w * 1.414]) for s in (-math.pi / 4, math.pi / 4)]
            if a == 2 and k < 6:                                     # gueule du foyer
                e = (p[1] - p[0]) / 3
                B.mur(p[0], p[0] + e, z0, z0 + .32, .3, BRIQUE, arc=False), B.mur(p[1] - e, p[1], z0, z0 + .32, .3, BRIQUE, arc=False)
            else:
                B.mur(p[0], p[1], z0, z0 + .32, .3, BRIQUE, arc=False)
    for k in range(560):                                             # briques tombées au pied des murs
        s = r.choice((-1, 1))
        x, y = (r.uniform(-12, 12), s * 6 + r.gauss(0, 1.1)) if r.random() < .8 else (r.choice((-11.5, 11.5)) + r.gauss(0, 1.), r.uniform(-6, 6))
        a, zz = r.uniform(0, 3.14), .03 + abs(r.gauss(0, .12))
        d = np.array([math.cos(a), math.sin(a), r.gauss(0, .3)]) * .105
        B.poutre(np.array([x, y, zz]) - d, np.array([x, y, zz]) + d, .10, .062, BRIQUE, roulis=r.uniform(-1, 1))
    B.tube([(-7.5, 1.2, .95), (-7.3, 1.2, .95), (-1.2, 1.6, .92), (-1., 1.6, .92)], [.85, .95, .95, .85], FER, 28)          # chaudière et rivets
    for x in np.arange(-7., -1.2, 1.1):
        B.tube([(x, 1.22 + .065 * (x + 7.3), .95), (x + .07, 1.22 + .065 * (x + 7.3), .95)], [.985, .985], FER, 28)
    B.tube([(-4.2, 1.4, 1.8), (-4.2, 1.4, 2.35), (-3.6, 1.45, 2.6)], [.17, .15, .15], FER, 12)
    for s in (-1, 1):                                                # moulin à cannes : rouages et cylindres
        B.tube([(6.2 + .65 * (s + 1), -2.4, .9), (6.2 + .65 * (s + 1), 0., .9)], [.42, .42], FER, 20)
    a = np.linspace(0, 2 * math.pi, 41)
    B.tube([(6.8 + 1.5 * math.cos(q), .5, 1.55 + 1.5 * math.sin(q)) for q in a], .085, FER, 8)
    for k in range(40):
        q = k * math.pi / 20
        B.poutre((6.8 + 1.5 * math.cos(q), .5, 1.55 + 1.5 * math.sin(q)), (6.8 + 1.68 * math.cos(q), .5, 1.55 + 1.68 * math.sin(q)), .16, .09, FER, (0, 1, 0))
    for k in range(6):
        q = k * math.pi / 3
        B.poutre((6.8, .5, 1.55), (6.8 + 1.5 * math.cos(q), .5, 1.55 + 1.5 * math.sin(q)), .10, .06, FER, (0, 1, 0))
    for k in range(9):                                               # charpente écroulée
        x = r.uniform(-9, 9)
        B.poutre((x, r.uniform(-5, 0), r.uniform(.1, .4)), (x + r.uniform(-4, 4), r.uniform(1, 5.6), r.uniform(.4, 3.2)), .20, .22, PLANCHE, roulis=r.uniform(0, 1))
    haut = []                                                        # crêtes où poussent les fougères
    for f, y, k in ((crete(.4, 1.6, 6.4), -6, 0), (crete(2.6, .7, 5.6), 6, 1)):
        for s in np.arange(.5, 23, .55):
            if r.random() < .55:
                haut.append(B.monde((-11.5 + s, y + r.uniform(-.15, .15), f(s) - .05))[0])
    return B.objet("sucrerie"), haut


def epave(c, cap):
    """Bateau à aubes échoué : coque ouverte, deux ponts, cabine de pilotage, cheminées dont une couchée, roue arrière."""
    B = Bois((c[0], c[1], -1.05), cap, .10)
    r, L, W = B.rng, 34., 8.
    xs = np.linspace(-L / 2, L / 2, 41)
    demi = lambda x: W / 2 * min(1., (1 - max(0., (x - 7) / 10.2) ** 2.2)) if x > 7 else W / 2
    for x0, x1 in zip(xs[:-1], xs[1:]):                             # bordé à clins, quelques virures arrachées
        for s in (-1, 1):
            for k in range(9):
                if r.random() < .06 + .10 * (k > 6):
                    continue
                z0, w0, w1 = -.75 + k * .27, demi(x0), demi(x1)
                f = .55 + .45 * min(1., (k + 1) / 4)
                B.poutre((x0, s * w0 * f, z0 + .13), (x1 + .02, s * w1 * f, z0 + .13), .05, .285, VIEUX if (k + int(x0)) % 5 else PLANCHE, roulis=r.gauss(0, .03))
    for x in xs[::2]:
        for s in (-1, 1):
            B.poutre((x, s * demi(x) * .60, -.8), (x, s * demi(x) * .97, 1.7), .12, .12, VIEUX)
    def pont_(z, x0, x1, marge, trous):
        for y in np.arange(-W / 2, W / 2, .17):
            a = x0
            while a < x1:
                e = min(x1, a + r.uniform(1.8, 4.2))
                m = (a + e) / 2
                if abs(y) < demi(m) - marge and r.random() > trous and not (3 < m < 8 and y > 1.2 and z > 3):
                    B.poutre((a, y + .085, z + r.gauss(0, .006)), (e - .02, y + .085, z + r.gauss(0, .006)), .162, .045, GRIS)
                a = e
        for x in np.arange(x0 + .3, x1, 1.7):
            B.poutre((x, -demi(x) + marge, z - .10), (x, demi(x) - marge, z - .10), .11, .15, VIEUX)
    pont_(1.62, -L / 2, L / 2 - .4, .05, .02), pont_(4.35, -13, 11, .25, .07), pont_(6.75, -9, 6, 1.1, .10)
    for x in np.arange(-13, 11.1, 2.):                              # colonnettes et garde-corps
        for s in (-1, 1):
            y = s * (demi(x) - .35)
            if r.random() > .10:
                B.poutre((x, y, 1.6), (x + r.gauss(0, .05), y, 4.35), .11, .11, BLANC)
            if x < 6 and abs(x) < 9.5 and r.random() > .15:
                B.poutre((x, y * .75, 4.35), (x, y * .75, 6.7), .09, .09, BLANC)
            if r.random() > .30 and x < 10:
                y2 = s * (demi(x + 2) - .35)
                B.poutre((x, y, 5.25), (x + 2, y2, 5.25), .09, .05, BLANC), B.poutre((x, y, 4.55), (x + 2, y2, 4.55), .06, .05, BLANC)
                for u in np.arange(.2, 2, .22):
                    if r.random() > .12:
                        yy = y + (y2 - y) * u / 2
                        B.poutre((x + u, yy, 4.55), (x + u, yy, 5.25), .035, .035, BLANC)
    for z0, x0, x1, w, n in ((1.65, -10.5, 6., 2.5, 5), (4.38, -8.5, 4.4, 2.3, 4)):          # cabines percées de portes et fenêtres
        pas = (x1 - x0) / n
        baies = [(i * pas + .5, i * pas + 1.45, z0 + (.02 if i % 2 else .9), z0 + 2.05) for i in range(n)]
        for s in (-1, 1):
            B.mur((x0, s * w), (x1, s * w), z0, z0 + 2.55, .09, BLANC, baies, arc=False)
        B.mur((x0, -w), (x0, w), z0, z0 + 2.55, .09, BLANC, [(w - .5, w + .5, z0, z0 + 2.05)], arc=False), B.mur((x1, -w), (x1, w), z0, z0 + 2.55, .09, BLANC, [(w - .5, w + .5, z0, z0 + 2.05)], arc=False)
    B.mur((-2.2, -1.3), (1.2, -1.3), 6.78, 9.2, .08, BLANC, [(.4, 3., 7.7, 8.8)], arc=False), B.mur((-2.2, 1.3), (1.2, 1.3), 6.78, 9.2, .08, BLANC, [(.4, 3., 7.7, 8.8)], arc=False)
    B.mur((1.2, -1.3), (1.2, 1.3), 6.78, 9.2, .08, BLANC, [(.2, 2.4, 7.7, 8.8)], arc=False), B.mur((-2.2, -1.3), (-2.2, 1.3), 6.78, 9.2, .08, BLANC, [(.8, 1.7, 6.8, 8.8)], arc=False)
    q = [(-2.6, -1.7, 9.2), (1.6, -1.7, 9.2), (1.6, 1.7, 9.2), (-2.6, 1.7, 9.2)]
    for i in range(4):
        B.quad([q[i], q[(i + 1) % 4], (-.5, 0, 10.1)], ARDOISE)
    B.quad(q[::-1], BLANC)
    B.tube([(7.6, -1.9, 1.6), (7.6, -1.9, 12.4), (7.6, -1.9, 12.6), (7.6, -1.9, 13.2)], [.42, .40, .55, .62], FER, 22, False)          # cheminées
    B.tube([(8., 1.6, 4.6), (3.2, 6.6, 2.2), (.6, 9.4, .9)], [.42, .41, .40], FER, 22, False)
    xr, zr, R = -L / 2 - 3.1, 2.3, 2.75                             # roue à aubes
    for y in (-3., -1., 1., 3.):
        a = np.linspace(0, 2 * math.pi, 33)
        B.tube([(xr + R * .92 * math.cos(q), y, zr + R * .92 * math.sin(q)) for q in a], .055, FER, 6), B.tube([(xr + R * .5 * math.cos(q), y, zr + R * .5 * math.sin(q)) for q in a], .05, FER, 6)
        for k in range(14):
            q = k * 2 * math.pi / 14
            B.poutre((xr, y, zr), (xr + R * math.cos(q), y, zr + R * math.sin(q)), .10, .07, ROUGE, (0, 1, 0))
    for k in range(14):
        q = k * 2 * math.pi / 14
        if k in (3, 9):
            continue
        for f in (.80, .93):
            B.poutre((xr + R * f * math.cos(q), -3.1, zr + R * f * math.sin(q)), (xr + R * f * math.cos(q), 3.1 - (1.6 if k == 6 else 0), zr + R * f * math.sin(q)), .30, .045, VIEUX, (-math.sin(q), 0, math.cos(q)))
    B.tube([(xr, -3.6, zr), (xr, 3.6, zr)], .14, FER, 14)
    for y in (-3.55, 3.55):
        B.poutre((-L / 2 + 1, y, 1.4), (xr - .3, y, zr - .05), .22, .30, VIEUX)
    haut = [B.monde((r.uniform(-12, 10), r.choice((-1, 1)) * r.uniform(1.5, 3.4), z))[0] for z in (1.66, 4.40, 4.40, 6.80) for _ in range(16)]
    return B.objet("epave"), haut, [B.monde((-2, 0, 3.6))[0], B.monde((-.5, 0, 8.6))[0]]


def ponton(p, cap, L, h, nom="ponton", larg=1.5):
    """Petit appontement : part de p dans la direction cap ; lampe au bout."""
    p, d = np.array(p[:2], float), np.array([math.cos(cap), math.sin(cap)])
    P = [(*(p + d * t), max(.52, h(*(p + d * t)) + .05)) for t in np.linspace(0, L, max(3, int(L)))]
    B = Bois()
    f, l = tablier(B, P, larg, VIEUX, .015, .01)
    n = np.array([-d[1], d[0], 0])
    for t in np.arange(.4, l, 2.1):
        c = f(t)
        for s in (-1, 1):
            q = c + n * s * (larg / 2 - .04)
            B.tube([(q[0], q[1], min(h(*c[:2]), 0) - .8), (q[0], q[1], c[2] + (.9 if t > l - 2.3 else .22))], [.085, .07], VIEUX, 10)
    q = f(l - .25) + n * (larg / 2 + .02)
    B.poutre(q - (0, 0, .3), q + (0, 0, 1.75), .09, .09, VIEUX), B.poutre(q + (0, 0, 1.70), q + (0, 0, 1.70) - n * .36, .05, .05, VIEUX)
    return B.objet(nom), q + (0, 0, 1.30) - n * .31


def cabane(c, cap, h):
    """Cabane de pêcheur sur pilotis, galerie, échelle, casiers, filets."""
    B = Bois((c[0], c[1], 0), cap)
    r, S, L, W, H = B.rng, 1.55, 6.4, 5., 2.6
    for x in np.linspace(-L / 2, L / 2, 4):
        for y in (-W / 2 - 1.9, -W / 2, 0, W / 2):
            B.tube([(x + r.gauss(0, .05), y + r.gauss(0, .05), -2.6), (x, y, S if y > -W / 2 - 1 else S + 2.45)], [.12, .10], VIEUX, 10)
    for y in np.arange(-W / 2 - 2.05, W / 2 + .1, .17):
        B.poutre((-L / 2 - .15, y, S + r.gauss(0, .005)), (L / 2 + .15, y, S + r.gauss(0, .005)), .16, .045, GRIS)
    for x in np.linspace(-L / 2, L / 2, 6):
        B.poutre((x, -W / 2 - 2.1, S - .11), (x, W / 2 + .1, S - .11), .10, .16, VIEUX)
    B.mur((-L / 2, -W / 2), (L / 2, -W / 2), S, S + H, .10, VIEUX, [(1., 1.95, S, S + 2.05), (3.6, 4.7, S + .85, S + 1.9)], arc=False), B.mur((-L / 2, W / 2), (L / 2, W / 2), S, S + H, .10, VIEUX, [(2.6, 3.8, S + .85, S + 1.9)], arc=False)
    B.mur((-L / 2, -W / 2), (-L / 2, W / 2), S, S + H, .10, VIEUX, [(2., 3., S + .85, S + 1.9)], arc=False), B.mur((L / 2, -W / 2), (L / 2, W / 2), S, S + H, .10, VIEUX, arc=False)
    F = 1.5
    for x in (-L / 2, L / 2):
        B.quad([(x, -W / 2, S + H), (x, W / 2, S + H), (x, 0, S + H + F)], VIEUX), B.quad([(x, W / 2, S + H), (x, -W / 2, S + H), (x, 0, S + H + F)], VIEUX)
    for s, bas in ((1, W / 2 + .5), (-1, W / 2 + 2.3)):              # tôles de toit
        za = S + H - .28 if s > 0 else S + H - .16
        for k in range(17):
            x = -L / 2 - .4 + k * .45
            g = r.gauss(0, .015)
            P = [(x, s * bas, za - (0 if s > 0 else .25) + g), (x + .47, s * bas, za - (0 if s > 0 else .25) + g), (x + .47, 0, S + H + F + .04 + g), (x, 0, S + H + F + .04 + g)]
            if s < 0:
                m = -W / 2 - .3
                B.quad([(x, m, za + .02 + g), (x + .47, m, za + .02 + g), *P[2:]][::s], FER if k % 5 else ROUGE), B.quad([*P[:2], (x + .47, m, za + .02 + g), (x, m, za + .02 + g)][::s], FER)
                B.quad([*P[:2], (x + .47, m, za - .02 + g), (x, m, za - .02 + g)][::-s], PLANCHE)
            else:
                B.quad(P[::s], FER if k % 4 else ROUGE)
            B.tube([(x, s * bas, P[0][2] + .02), (x, (-W / 2 - .3) if s < 0 else W / 2, za + .04 + g if s < 0 else za + .30), (x, 0, S + H + F + .07)], .02, FER, 5)
        B.quad([(-L / 2 - .4, s * bas * .98, za - .05 - (0 if s > 0 else .25)), (L / 2 + .4, s * bas * .98, za - .05 - (0 if s > 0 else .25)), (L / 2 + .4, 0, S + H + F - .02), (-L / 2 - .4, 0, S + H + F - .02)][::-s], PLANCHE)
    garde_corps(B, [(-L / 2 + 1.6, -W / 2 - 1.95, S), (L / 2, -W / 2 - 1.95, S)], VIEUX), garde_corps(B, [(L / 2, -W / 2 - 1.95, S), (L / 2, -W / 2, S)], VIEUX)
    for k in range(6):                                               # escalier vers le ponton
        B.poutre((-L / 2 + .1, -W / 2 - 2.2 - k * .30, S - .06 - k * .19), (-L / 2 + 1.4, -W / 2 - 2.2 - k * .30, S - .06 - k * .19), .29, .045, VIEUX)
    for x in (.08, 1.42):
        B.poutre((-L / 2 + x, -W / 2 - 2., S), (-L / 2 + x, -W / 2 - 4.1, .42), .05, .24, VIEUX)
    B.poutre((-L / 2 + 1., -W / 2 - .05, S + 1.02), (-L / 2 + .45, -W / 2 - .85, S + 1.02), .05, 2.04, VERT)
    B.boite((1.0, .9, S), (3., 2.3, S + .45), GRIS), B.boite((1.05, .95, S + .45), (2.95, 2.25, S + .62), DEDANS), B.boite((2.45, 1., S + .62), (2.9, 2.2, S + .75), BLANC)          # lit
    B.boite((-2.9, 1.6, S + .85), (-.6, 2.35, S + .9), GRIS)
    for x in (-2.8, -.7):
        B.boite((x - .04, 1.7, S), (x + .04, 2.3, S + .85), GRIS)
    for k in range(5):                                               # casiers à crabes
        x, y, z0 = 1.4 + (k % 3) * .62, -W / 2 - 1.5, S + .04 + (k // 3) * .38
        for u in np.linspace(-.27, .27, 7):
            for a, b in (((x + u, y - .27), (x + u, y + .27)), ((x - .27, y + u), (x + .27, y + u))):
                for zz in (0, .34):
                    B.poutre((*a, z0 + zz), (*b, z0 + zz), .007, .007, FER)
            for a in ((x + u, y - .27), (x + u, y + .27), (x - .27, y + u), (x + .27, y + u)):
                B.poutre((*a, z0), (*a, z0 + .34), .007, .007, FER)
    for i in range(24):                                              # filet qui sèche
        t = i / 23
        B.tube([(L / 2 + .12, -W / 2 + .3 + 3.6 * t, S + 2.3 - .5 * math.sin(math.pi * t)), (L / 2 + .16, -W / 2 + .3 + 3.6 * t, S + .7 + .2 * math.sin(9 * t))], .004, CORDE, 4)
    for i in range(12):
        T = np.linspace(0, 1, 12)
        B.tube([(L / 2 + .14, -W / 2 + .3 + 3.6 * t, S + 2.3 - .5 * math.sin(math.pi * t) - i * .13) for t in T], .004, CORDE, 4)
    return B.objet("cabane"), [B.monde((-L / 2 + 2.4, -W / 2 - 1.6, S + 2.0))[0], B.monde((-1.7, 1.9, S + .92))[0]], [B.monde(p)[0] for p in ((-1.2, .9, S + .03), (2.2, -.2, S + .03), (-2.6, -1.2, S + .03))], B.monde((-L / 2 + .75, -W / 2 - 4., 0))[0]


def cercueil():
    """Cercueil des funérailles (M31), couvert de fleurs blanches qui débordent ; long de x, posé à z = 0."""
    B, g = Bois(), random.Random(31)
    P = [(-1.0, .17), (-.55, .33), (1.0, .21)]                     # tête large, pieds étroits
    for (x0, w0), (x1, w1) in zip(P[:-1], P[1:]):
        for s in (-1, 1):
            B.quad([(x0, s * w0 * .8, 0), (x1, s * w1 * .8, 0), (x1, s * w1, .34), (x0, s * w0, .34)][::s], VIEUX)
            B.poutre((x0, s * w0, .345), (x1, s * w1, .345), .035, .035, FER)
        B.quad([(x0, -w0, .34), (x1, -w1, .34), (x1, 0, .42), (x0, 0, .42)], VIEUX), B.quad([(x0, 0, .42), (x1, 0, .42), (x1, w1, .34), (x0, w0, .34)], VIEUX)
    for x, w, s in ((-1.0, .17, -1), (1.0, .21, 1)):
        B.quad([(x, -w * .8, 0), (x, w * .8, 0), (x, w, .34), (x, 0, .42), (x, -w, .34)][::s], VIEUX)
    for _ in range(330):                                           # la gerbe
        x = g.gauss(.1, .48)
        if not -.95 < x < .98:
            continue
        w = .17 + .16 * max(0, 1 - abs(x + .55) / 1.3)
        y = g.gauss(0, w * .55)
        z = .44 + g.uniform(0, .10) * max(0, 1 - (y / w) ** 2) - max(0, abs(y) - w * .7) * .9
        feuilles(B, g, [(x, y, z)], [F_BLANCHE], 14, (.035, .035, .018), (.028, .055))
        if g.random() < .45:
            feuilles(B, g, [(x, y, z - .035)], [LIERRE], 9, (.06, .06, .02), (.04, .09))
    for _ in range(26):                                            # retombées le long des flancs
        x, s = g.uniform(-.8, .8), g.choice((-1, 1))
        w = .19 + .14 * max(0, 1 - abs(x + .55) / 1.3)
        for k in range(g.randint(2, 6)):
            feuilles(B, g, [(x + g.gauss(0, .02), s * (w + .03), .36 - k * .055)], [F_BLANCHE if k % 2 else LIERRE], 7, (.025, .012, .025), (.025, .05))
    return B.objet("cercueil")


def petales():
    """Pétales et deux fleurs à la dérive, à plat sur l'eau."""
    B, g = Bois(), random.Random(7)
    for _ in range(34):
        x, y, a, l = g.gauss(0, .3), g.gauss(0, .3), g.uniform(0, 6.28), g.uniform(.022, .042)
        u, v = (math.cos(a) * l, math.sin(a) * l, 0), (-math.sin(a) * l * .55, math.cos(a) * l * .55, 0)
        c = np.array((x, y, .004))
        B.quad([c - u, c - np.array(v), c + u, c + np.array(v)], F_BLANCHE)
    for x, y in ((.12, -.05), (-.3, .22)):
        for k in range(9):
            a = k * math.tau / 9
            u, v = np.array((math.cos(a), math.sin(a), .25)), np.array((-math.sin(a), math.cos(a), 0))
            c = np.array((x, y, .008))
            B.quad([c, c + u * .035 - v * .018, c + u * .075, c + u * .035 + v * .018], F_BLANCHE)
    return B.objet("petales")


def barque():
    """Barque à fond plat de 4,6 m, moteur hors-bord ; proue vers +x, ligne d'eau à z = 0, banc du pilote à x = -1,35."""
    B = Bois()
    X = np.linspace(-2.2, 2.4, 24)
    w = lambda x: .60 + .06 * math.sin((x + 2.2) / 4.6 * math.pi) - .42 * max(0., (x - .7) / 1.7) ** 1.7
    fond = lambda x: -.11 + .36 * max(0., (x - .8) / 1.6) ** 1.8
    bord = lambda x: .31 + .13 * max(0., (x - .4) / 2.) ** 1.5
    for x0, x1 in zip(X[:-1], X[1:]):
        P = lambda x, k, s, e=0.: np.array([x, s * ((w(x) - .10) * (1 - k) + (w(x) + .07) * k - e), fond(x) * (1 - k) + bord(x) * k])
        for s in (-1, 1):
            for a, b in ((0, .5), (.5, 1)):
                B.quad([P(x0, a, s), P(x1, a, s), P(x1, b, s), P(x0, b, s)][::-s], VERT), B.quad([P(x0, a, s, .025), P(x1, a, s, .025), P(x1, b, s, .025), P(x0, b, s, .025)][::s], VIEUX)
            B.poutre(P(x0, 1, s) + (0, 0, .01), P(x1, 1, s) + (0, 0, .01), .06, .035, VIEUX)
        B.quad([(x0, -w(x0) + .10, fond(x0)), (x0, w(x0) - .10, fond(x0)), (x1, w(x1) - .10, fond(x1)), (x1, -w(x1) + .10, fond(x1))], VERT)
        B.quad([(x0, -w(x0) + .10, fond(x0) + .03), (x1, -w(x1) + .10, fond(x1) + .03), (x1, w(x1) - .10, fond(x1) + .03), (x0, w(x0) - .10, fond(x0) + .03)], VIEUX)
    B.poutre((-2.2, 0, .10), (-2.14, 0, .10), 1.26, .43, VIEUX), B.poutre((2.38, 0, .36), (2.44, 0, .36), .42, .22, VERT)
    for x in np.arange(-1.9, 1.9, .42):
        B.poutre((x, -w(x) + .12, fond(x) + .055), (x, w(x) - .12, fond(x) + .055), .05, .05, VIEUX)
    for x, l in ((-1.35, .30), (.15, .28), (1.45, .26)):
        B.poutre((x, -w(x) - .02, .235), (x, w(x) + .02, .235), l, .035, PLANCHE)
        for s in (-1, 1):
            B.poutre((x, s * .30, fond(x)), (x, s * .30, .22), .05, .05, VIEUX)
    # moteur : capot, arbre, hélice, barre franche
    B.boite((-2.40, -.13, .52), (-2.10, .13, .80), FER), B.poutre((-2.42, 0, .83), (-2.12, 0, .83), .20, .08, ROUGE), B.boite((-2.33, -.06, -.42), (-2.21, .06, .52), FER), B.boite((-2.30, -.10, .28), (-2.12, .10, .44), FER)
    B.tube([(-2.42, 0, -.40), (-2.10, 0, -.40)], [.05, .04], FER, 10), B.quad([(-2.33, 0, -.42), (-2.20, 0, -.42), (-2.30, 0, -.60)], FER), B.quad([(-2.33, 0, -.42), (-2.30, 0, -.60), (-2.20, 0, -.42)], FER)
    for k in range(3):
        a = k * 2.094
        B.poutre((-2.44, .03 * math.cos(a), -.40 + .03 * math.sin(a)), (-2.44, .13 * math.cos(a), -.40 + .13 * math.sin(a)), .015, .07, FER, (1, 0, 0), .5)
    B.tube([(-2.12, 0, .62), (-1.85, .10, .60), (-1.60, .22, .56)], [.018, .016, .021], FER, 8)
    # à bord : rame, cordage lové, seau, caisse, lanterne à la proue
    B.tube([(-.9, -.42, .02), (1.3, -.46, .10)], .018, PLANCHE, 8), B.poutre((1.3, -.46, .10), (1.75, -.46, .12), .13, .018, PLANCHE)
    a = np.linspace(0, 8 * math.pi, 90)
    B.tube([(1.0 + (.17 - .002 * i / 9) * math.cos(q), .10 + .17 * math.sin(q), .05 + .022 * (i // 23)) for i, q in enumerate(a)], .012, CORDE, 6)
    B.tourne(.62, .30, [(-.06, .11), (.17, .135)], FER, 16), B.boite((-.75, .05, -.06), (-.25, .42, .17), PLANCHE)
    B.poutre((2.30, 0, .30), (2.30, 0, 1.18), .04, .04, VIEUX), B.poutre((2.30, 0, 1.16), (2.52, 0, 1.16), .03, .03, VIEUX)
    return B.objet("barque"), np.array([2.48, 0, .81])
