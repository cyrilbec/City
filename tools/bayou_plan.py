"""Plan du grand bayou (chantier M21, docs/BAYOU.md) : relief, eau, chenaux, sentiers, lieux et semis. Python pur (numpy, scipy), graine fixe.

    python tools/bayou_plan.py            écrit out/bayou/plan/ : hauteur.npy, grille.bin, semis/*.bin, plan.json, apercu.png

Repère : mètres, x vers l'est, y vers le nord, z = 0 à la surface de l'eau. Le village (maquette de bayou_blender.py) est posé avec son origine en VILLAGE :
son relief vient de mock_h.npy (hauteur() de la maquette, échantillonnée par tools/bayou_relief.py, lancé au besoin : il faut alors Blender),
pour que maisons, allées et débarcadères tombent juste.
"""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commun.chemins import BLENDER     # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "out" / "bayou" / "plan"
LX, LY, PAS = 1000., 800., .5
VILLAGE = (430., 130.)

# ------------------------------------------------------------------ dessin : chenaux (largeur, profondeur), levées, sentiers, lieux
CHENAUX = [      # nom, demi-largeur (m), fond (m), points
    ("boucle", 7.5, -1.7, [(470, 152), (400, 157), (330, 156), (255, 160), (185, 185), (130, 235), (100, 310), (108, 390), (150, 455), (205, 505), (262, 560), (330, 610), (420, 655),
                           (520, 690), (625, 688), (705, 640), (775, 585), (845, 545), (893, 480), (900, 400), (868, 325), (806, 265), (735, 218), (665, 178), (585, 156), (520, 153), (470, 152)]),
    ("nef", 4.6, -1.5, [(462, 155), (458, 200), (446, 250), (452, 300), (478, 350), (500, 400), (505, 440), (488, 495), (455, 545), (425, 600), (415, 652)]),
    ("travers", 4.2, -1.4, [(503, 420), (560, 440), (625, 428), (690, 452), (760, 478), (830, 470), (893, 470)]),
    ("cabane", 3.8, -1.3, [(118, 400), (165, 385), (205, 352), (232, 372), (245, 420), (300, 445), (360, 440), (430, 425), (500, 415)]),
    ("lucioles", 3.4, -1.2, [(625, 428), (640, 480), (672, 530), (668, 580), (705, 640)])]
LACS = [         # nom, centre, rayons, angle, fond
    ("lotus", (262, 566), (72, 46), .5, -1.5), ("nef", (503, 425), (27, 31), 0, -1.8), ("herons", (775, 600), (62, 44), -.5, -1.7), ("epave", (884, 420), (40, 52), .2, -2.4),
    ("cabane", (205, 358), (26, 22), .3, -1.4)]
LEVEES = [       # nom, demi-largeur, hauteur, points
    ("chenes", 11, .85, [(338, 176), (326, 215), (304, 262), (292, 305), (286, 340)]),
    ("sucrerie", 12, .8, [(610, 300), (640, 262), (655, 215), (652, 193)])]
ILES = [         # nom, centre, rayons, hauteur
    ("chapelle", (284, 352), (30, 24), 1.0), ("sucrerie", (606, 318), (36, 28), 1.05), ("herons", (775, 602), (15, 11), .75), ("lucioles", (694, 548), (24, 20), .8),
    ("lotus", (318, 548), (13, 10), .7), ("epave", (856, 372), (15, 12), .75)]
PONTS = [((333, 141), (337, 178), 2.7), ((652, 160), (652, 196), 2.7)]          # passerelles bossues au-dessus de la boucle : départ, arrivée, hauteur au milieu
PASSERELLE = [(300, 283), (330, 290), (365, 280), (402, 292), (428, 288), (470, 287), (505, 300), (545, 306), (580, 312)]       # caillebotis de l'allée des chênes à la sucrerie
SENTIERS = [[(425, 140), (398, 135), (360, 134), (333, 141)], [(337, 178), (326, 215), (304, 262), (292, 305), (284, 340)], [(580, 312), (606, 306), (640, 262), (655, 215), (652, 196)],
            [(652, 160), (640, 140), (600, 134), (565, 136), (545, 137)], [(425, 140), (450, 134), (483, 137), (520, 134), (545, 137)]]
LIEUX = [        # nom, position, cap (deg), accès, texte
    ("Waltz Pilings", (460, 146), 90, "pied", "Trois maisons créoles, leurs galeries et le ponton où attend la barque."),
    ("Humpback Bridge", (335, 160), 90, "pied", "Une arche de bois au-dessus du chenal ; les barques passent dessous."),
    ("Bayou Oak Lane", (318, 235), 110, "pied", "Des chênes centenaires se rejoignent au-dessus du sentier, chargés de mousse."),
    ("Our Lady of the Bayou", (285, 352), 90, "pied", "Une chapelle de bois blanc et ses tombes, sur une île que l'eau gagne."),
    ("Lost Walkway", (430, 288), 0, "pied", "Trois cents mètres de planches entre les cyprès, au ras de l'eau noire."),
    ("Swallowed Sugar Works", (606, 318), 45, "pied", "Des murs de brique ouverts sur le ciel et une cheminée prise par les figuiers."),
    ("Cypress Cathedral", (503, 425), 90, "barque", "Un cercle de géants millénaires autour d'une eau immobile."),
    ("Yellow Lotus Lake", (262, 566), 45, "barque", "Des centaines de lotus jaunes ouverts sur l'eau claire."),
    ("Heron Island", (775, 602), 0, "barque", "Une colonie d'aigrettes et de spatules roses dans les arbres."),
    ("Belle Aurore Wreck", (884, 420), -90, "barque", "Un bateau à aubes échoué, que la forêt a commencé à manger."),
    ("Fisherman's Shanty", (205, 352), 180, "barque", "Une cabane sur pilotis, ses filets et une lampe qui ne s'éteint jamais."),
    ("Lightning Bug Glade", (694, 548), 0, "barque", "La nuit, des milliers de lucioles s'allument ensemble.")]


# ------------------------------------------------------------------ outils
def bruit(forme, maille, graine, octaves=4):
    """Bruit lisse entre -1 et 1 (interpolation cubique de grilles aléatoires) ; maille en mètres."""
    r, t, amp, som = np.random.default_rng(graine), np.zeros(forme, np.float32), 1., 0.
    for o in range(octaves):
        m = max(1.5, maille / 2 ** o) / PAS
        n = (int(forme[0] / m) + 5, int(forme[1] / m) + 5)
        g = r.uniform(-1, 1, n).astype(np.float32)
        y, x = np.meshgrid(np.arange(forme[0]) / m + 1, np.arange(forme[1]) / m + 1, indexing="ij")
        t += amp * ndi.map_coordinates(g, [y, x], order=3 if o < 2 else 1, mode="nearest")
        som += amp
        amp *= .5
    return t / som * 1.9


def lisse(P, n=14, ferme=False):
    """Courbe de Catmull-Rom passant par P."""
    P = np.asarray(P, float)
    Q = np.vstack([P[-2] if ferme else 2 * P[0] - P[1], P, P[1] if ferme else 2 * P[-1] - P[-2]])
    r = []
    for i in range(1, len(Q) - 2):
        a, b, c, d = Q[i - 1:i + 3]
        for t in np.linspace(0, 1, n, endpoint=False):
            r.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(r + [P[-1]])


def pas_regulier(P, pas):
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    t = np.arange(0, s[-1], pas)
    return np.c_[np.interp(t, s, P[:, 0]), np.interp(t, s, P[:, 1])]


def distance(P, forme):
    """Distance (m) de chaque point de la grille à la ligne P."""
    Q = pas_regulier(np.asarray(P, float), .25)
    M = np.ones(forme, bool)
    i, j = np.round(Q[:, 1] / PAS).astype(int), np.round(Q[:, 0] / PAS).astype(int)
    ok = (i >= 0) & (i < forme[0]) & (j >= 0) & (j < forme[1])
    M[i[ok], j[ok]] = False
    return ndi.distance_transform_edt(M).astype(np.float32) * PAS


pente = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def relief_village():
    """mock_h.npy et mock_b.npy, refaits par Blender (tools/bayou_relief.py) s'ils manquent ou si la maquette a changé depuis."""
    faits = [SORTIE / "mock_h.npy", SORTIE / "mock_b.npy"]
    sources = [RACINE / "tools" / n for n in ("bayou_blender.py", "bayou_maison.py", "bayou_relief.py")]
    if all(f.exists() for f in faits) and min(f.stat().st_mtime for f in faits) >= max(s.stat().st_mtime for s in sources):
        return
    subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(sources[-1]), "--", "--out", str(SORTIE)], check=True)


class Plan:
    def __init__(self):
        relief_village()
        self.forme = f = (int(LY / PAS) + 1, int(LX / PAS) + 1)
        self.x, self.y = np.arange(f[1], dtype=np.float32) * PAS, np.arange(f[0], dtype=np.float32) * PAS
        self.X, self.Y = np.meshgrid(self.x, self.y)
        self.rng = np.random.default_rng(77)
        self.semis = {}
        self.relief()

    # -------------------------------------------------------------- relief
    def relief(self):
        f, X, Y = self.forme, self.X, self.Y
        n1, n2 = bruit(f, 13, 1, 5), bruit(f, 34, 2, 3)
        self.touffe = bruit(f, 26, 5, 3)
        mb = np.load(SORTIE / "mock_b.npy")                              # berge(x) de la maquette, x de -700 à 800 par 0,5 m
        berge = np.interp(self.x - VILLAGE[0], np.arange(-700, 800, .5), mb) + VILLAGE[1]
        loin = pente(np.maximum(305 - self.x, self.x - 690), 0, 60)          # loin du village et des ponts, la rive ondule largement
        berge = berge - loin * (9 + 11 * np.sin(self.x * .031 + 1.2) + 5 * np.sin(self.x * .083))
        d = Y - berge[None]
        self.rive = d                                                        # > 0 : au nord de la berge du village
        H = np.where(d < 0, .06 + .78 * (1 - np.exp(np.minimum(d, 0) / 2.6)) + .10 * n1 * np.minimum(1, -d / 2), -.42 + .80 * np.maximum(0, n2 + .02) * .8 + .13 * n1)
        sud = pente(-d, 40, 95)                                              # au sud du village, la terre se perd de nouveau dans le marais
        H = H * (1 - sud) + sud * (-.30 + .6 * np.maximum(0, n2) + .12 * n1)
        for nom, l, h, P in LEVEES:
            e = distance(lisse(P), f) + 2.2 * n2
            H = np.maximum(H, h - (h + .55) * pente(e, l * .55, l * 1.5) + .06 * n1)
        for nom, c, (a, b), h in ILES:
            e = np.hypot((X - c[0]) / a, (Y - c[1]) / b) + .16 * n2
            H = np.maximum(H, h - (h + .6) * pente(e, .62, 1.25) + .07 * n1)
        self.d_chenal = np.full(f, 1e3, np.float32)
        for nom, l, z, P in CHENAUX:
            e = distance(lisse(P, 14, nom == "boucle"), f)
            self.d_chenal = np.minimum(self.d_chenal, e - l)
            k = 1 - pente(e + .9 * n1, l * .55, l * 1.55)
            H = H * (1 - k) + np.minimum(H, z + .12 * n1) * k
        self.d_lac = np.full(f, 9., np.float32)
        for nom, c, (a, b), t, z in LACS:
            u, v = (X - c[0]) * math.cos(t) + (Y - c[1]) * math.sin(t), -(X - c[0]) * math.sin(t) + (Y - c[1]) * math.cos(t)
            e = np.hypot(u / a, v / b) + .10 * n2
            ile = np.zeros(f, bool)
            for _, q, (p, r), _ in ILES:
                ile |= np.hypot((X - q[0]) / p, (Y - q[1]) / r) < 1.3
            self.d_lac = np.minimum(self.d_lac, np.where(ile, 9, e))
            k = (1 - pente(e, .72, 1.12)) * ~ile
            H = H * (1 - k) + np.minimum(H, z + .15 * n1) * k
        # village : relief exact de la maquette, fondu sur 14 m
        M = np.load(SORTIE / "mock_h.npy")
        x0, y0 = int((VILLAGE[0] - 80) / PAS), int((VILLAGE[1] - 60) / PAS)
        v = np.zeros(f, np.float32)
        v[y0 + 60:y0 + 166, x0 + 90:x0 + 440] = 1                              # x -35..140, y -30..23 de la maquette
        v = pente(-(ndi.distance_transform_edt(v == 0) * PAS), -14, 0)
        P = np.zeros(f, np.float32)
        P[y0:y0 + M.shape[0], x0:x0 + M.shape[1]] = M
        H = H * (1 - v) + P * v
        self.village = v
        # sentiers : aplanis, un peu creusés
        self.d_sentier = np.full(f, 1e3, np.float32)
        lisseH = ndi.gaussian_filter(H, 3)
        for S in SENTIERS:
            self.d_sentier = np.minimum(self.d_sentier, distance(lisse(S), f))
        k = (1 - pente(self.d_sentier, .7, 2.2)) * (H > .1) * (1 - v)
        H = H * (1 - k) + (lisseH - .04) * k
        self.H = H.astype(np.float32)
        self.d_pont = np.minimum.reduce([distance([a, b], f) for a, b, _ in PONTS] + [distance(lisse(PASSERELLE), f)])
        self.d_bord = np.minimum.reduce([X, Y, LX - X, LY - Y])

    def h(self, x, y):
        return ndi.map_coordinates(self.H, [np.asarray(y) / PAS, np.asarray(x) / PAS], order=1, mode="nearest")

    def lit(self, champ, x, y):
        return champ[np.clip((np.asarray(y) / PAS).round().astype(int), 0, self.forme[0] - 1), np.clip((np.asarray(x) / PAS).round().astype(int), 0, self.forme[1] - 1)]

    # -------------------------------------------------------------- semis
    def tire(self, pas, proba, zone=(0, 0, LX, LY), jeu=.46):
        """Points d'une grille de maille `pas` décalés au hasard, gardés avec la probabilité `proba(x, y)`."""
        x, y = np.meshgrid(np.arange(zone[0], zone[2], pas), np.arange(zone[1], zone[3], pas))
        x[1::2] += pas / 2
        x, y = x.ravel(), y.ravel()
        x, y = x + self.rng.uniform(-jeu, jeu, x.size) * pas, y + self.rng.uniform(-jeu, jeu, x.size) * pas
        ok = (x > zone[0]) & (x < zone[2]) & (y > zone[1]) & (y < zone[3])
        x, y = x[ok], y[ok]
        ok = self.rng.random(x.size) < proba(x, y)
        return x[ok], y[ok]

    def met(self, noms, x, y, z, e, poids=None, penche=0., cap=None):
        """Répartit les points entre les modèles `noms`."""
        n = len(x)
        k = self.rng.choice(len(noms), n, p=None if poids is None else np.array(poids) / sum(poids))
        cap = self.rng.uniform(0, 2 * math.pi, n) if cap is None else np.broadcast_to(cap, n)
        T = np.c_[x, y, np.broadcast_to(z, n), cap, np.broadcast_to(e, n), self.rng.normal(0, penche, n) if penche else np.zeros(n), self.rng.normal(0, penche, n) if penche else np.zeros(n)].astype(np.float32)
        for i, nom in enumerate(noms):
            if (k == i).any():
                self.semis.setdefault(nom, []).append(T[k == i])

    def seme(self):
        r, L = self.rng, self.lit
        d_ch, d_la, d_se, d_po, vil, H = self.d_chenal, self.d_lac, self.d_sentier, self.d_pont, self.village, self.H
        rive = self.rive
        libre = (d_ch > 1.2) & (d_la > 1.02) & (d_se > 1.6) & (d_po > 2.6)
        devant = (vil > .02) & (rive > -34) & (rive < 26)                      # maisons, pelouses et eau dégagée devant elles
        batis = np.zeros(self.forme, bool)
        for c, m in (((284, 352), 11), ((606, 318), 19), ((884, 420), 30), ((205, 352), 11)):
            batis |= np.hypot(self.X - c[0], self.Y - c[1]) < m
        self.libre = libre & ~devant & ~batis

        # cyprès : forêt inondée, plus claire près des lacs ; géants autour de la nef et en bordure des chenaux
        ok = self.libre & (H < .22) & (H > -1.)
        dens = np.where(ok, np.clip(.62 + .55 * self.touffe, .12, 1), 0)
        x, y = self.tire(4.5, lambda x, y: L(dens, x, y))
        z = np.minimum(0, self.h(x, y))
        e = r.uniform(.72, 1.18, x.size)
        g = np.hypot(x - 503, y - 425)
        e = np.where(g < 46, e * 1.5, e)
        self.met([f"cypres{k}" for k in (1, 2, 3, 4, 5)], x, y, z, e, (4, .7, 4, 3, 4), .02)
        self.troncs = [(x, y, .75 * e)]
        self.pieds = (x, y, e)
        a = np.linspace(0, 2 * math.pi, 15, endpoint=False) + r.normal(0, .06, 15)            # la nef : un cercle de géants
        x, y = 503 + 33 * np.cos(a), 425 + 37 * np.sin(a)
        k = L(d_ch, x, y) > 1.5
        self.met(["cypres1", "cypres3"], x[k], y[k], np.minimum(0, self.h(x[k], y[k])), r.uniform(1.9, 2.35, k.sum()), None, .01)
        self.troncs.append((x[k], y[k], np.full(k.sum(), 1.9)))
        # genoux de cyprès autour des pieds
        px, py, pe = self.pieds
        n = r.integers(1, 6, px.size)
        i = np.repeat(np.arange(px.size), n)
        a, d = r.uniform(0, 6.283, i.size), r.uniform(1., 3.2, i.size) * pe[i]
        x, y = px[i] + d * np.cos(a), py[i] + d * np.sin(a)
        z = self.h(x, y)
        k = (z > -.55) & L(self.libre, x, y)
        self.met([f"genou{q}" for q in range(6)], x[k], y[k], np.maximum(-.35, z[k]) - .02, r.uniform(.6, 1.35, k.sum()), None, .08)

        # chênes : allée, îles, arrière du village
        A = pas_regulier(lisse(LEVEES[0][3]), 11.)
        T = np.gradient(A, axis=0)
        T /= np.hypot(*T.T)[:, None]
        for s in (-1, 1):
            q = A + s * 6.3 * np.c_[-T[:, 1], T[:, 0]] + r.normal(0, .5, A.shape)
            self.met(["chene5", "chene6"], q[:, 0], q[:, 1], self.h(q[:, 0], q[:, 1]) - .12, r.uniform(.95, 1.2, len(q)))
            self.troncs.append((q[:, 0], q[:, 1], np.full(len(q), .8)))
        dens = np.where(self.libre & (H > .42), .5 + .4 * self.touffe, 0)
        x, y = self.tire(13., lambda x, y: L(dens, x, y))
        q = np.array([np.hypot(x - a, y - b) for a, b in A]).min(0) > 11
        x, y = x[q], y[q]
        self.met(["chene5", "chene6"], x, y, self.h(x, y) - .12, r.uniform(.75, 1.2, x.size))
        self.troncs.append((x, y, np.full(x.size, .8)))
        for a, b, c, e in ((22.6, None, 1.45, 1.), (80.5, None, 1.4, 1.), (-60, None, 1.3, 1.1), (118, None, 1.7, 1.)):      # chênes penchés sur l'eau, au bord du village
            x = VILLAGE[0] + a
            y = np.interp(x, self.x, np.array([self.y[np.argmin(np.abs(rive[:, int(x / PAS)]))]] * len(self.x))) - 1.3
            self.met(["chene9"], np.array([x]), np.array([y]), self.h([x], [y]) - .1, e, cap=c)
            self.troncs.append((np.array([x]), np.array([y]), np.array([.8])))
        v = np.array([(-12, 11), (25, 3), (37.5, -5), (22, -13), (45, -21), (60, -23), (70, -14), (112, 0), (-14, 5), (31, -20), (83, -18), (104, -12)], float) + VILLAGE
        self.met(["chene5", "chene6"], v[:, 0], v[:, 1], self.h(v[:, 0], v[:, 1]) - .1, r.uniform(.95, 1.25, len(v)))
        self.troncs.append((v[:, 0], v[:, 1], np.full(len(v), .8)))

        # sous-bois
        terre = self.libre & (H > .1) & (d_se > 2.)
        dens = np.where(terre, .30 + .5 * self.touffe, np.where(self.libre & (H > -.25), .10, 0))
        x, y = self.tire(3.1, lambda x, y: L(dens, x, y))
        self.met([f"fe{k}" for k in (11, 12, 13, 14, 15, 16)], x, y, np.maximum(self.h(x, y), -.2) - .05, r.uniform(.6, 1.2, x.size), (3, 2.4, 4, 1.1, 1, .8))
        dens = np.where(self.libre & (H > .05), .42 + .75 * self.touffe, 0)
        x, y = self.tire(1.9, lambda x, y: L(dens, x, y))
        self.met(["palmetto0", "palmetto1", "palmetto2"], x, y, self.h(x, y), r.uniform(.8, 1.5, x.size))
        dens = np.where((d_se > 1.) & (d_po > .9) & (H > .04) & (~devant) & ~batis, .30 + .6 * self.touffe, 0)
        x, y = self.tire(1.25, lambda x, y: L(dens, x, y))
        self.met(["fougere0", "fougere1"], x, y, self.h(x, y) + .02, r.uniform(.5, 1.3, x.size))

        # bord de l'eau : roseaux et iris par nappes, nénuphars et lotus dans les eaux calmes, jacinthes en radeaux
        bord = (H > -.5) & (H < .12) & (d_po > 1.6) & ~batis & ~((vil > .3) & (rive > -3) & (rive < 24))
        t2 = bruit(self.forme, 19, 9, 3)
        pres = np.clip(1.25 - np.maximum(d_ch, 0) / 7, 0, 1)
        lac = np.clip(1 - np.abs(d_la - 1.08) / .16, 0, 1)
        dens = np.where(bord & (d_ch > .3) & (t2 > -.02), np.maximum(pres, lac) * .8, 0)
        x, y = self.tire(.95, lambda x, y: L(dens, x, y))
        self.met(["roseaux0", "roseaux1", "roseaux2"], x, y, self.h(x, y), r.uniform(.65, 1.2, x.size))
        dens = np.where(bord & (H > -.25) & (d_ch > 0) & (t2 < .1) & (t2 > -.45), .5 * np.maximum(pres, lac) + .03, 0)
        x, y = self.tire(.8, lambda x, y: L(dens, x, y))
        self.met(["iris0", "iris1", "iris2"], x, y, self.h(x, y) - .03, r.uniform(.75, 1.2, x.size))
        t3 = bruit(self.forme, 15, 12, 3)
        eau = (H < -.12) & (d_po > 1.) & ~batis
        calme = np.where(eau & (d_ch > -3.0) & (d_ch < 5) & (t3 > .34), .55, 0)
        calme = np.where(eau & (d_la < 1.) & (d_ch > 0) & (t3 > .02), .5, calme)
        lot = np.hypot((self.X - 262) / 72, (self.Y - 566) / 46) < 1.12
        calme = np.where(vil > .5, calme * .5, calme)
        x, y = self.tire(.42, lambda x, y: L(np.where(lot, 0, calme), x, y))
        self.met([f"nenuphar{k}" for k in range(4)], x, y, r.uniform(.002, .012, x.size), r.uniform(.8, 1.6, x.size), (3, 3, 3, .8))
        dens = np.where(lot & eau & (d_ch > -4.5) & (t3 > -.32), .62, 0)
        x, y = self.tire(.46, lambda x, y: L(dens, x, y))
        self.met(["nenuphar4", "nenuphar5", "nenuphar6", "nenuphar0", "nenuphar3"], x, y, .004, r.uniform(.9, 1.7, x.size), (3, 3, 2.2, 1.6, .5))
        dens = np.where((H < -.15) & (d_ch > -2.6) & (d_ch < 1.5) & (d_po > 3) & (t3 < -.62), .85, 0)
        x, y = self.tire(.34, lambda x, y: L(dens, x, y))
        self.met([f"jacinthes{k}" for k in range(5)], x, y, -.01, r.uniform(.5, .95, x.size), None, .08)

        # bois mort, racines, souches
        x, y = self.tire(17, lambda x, y: L(np.where(self.libre & (H > -1.) & (H < .3), .55, 0), x, y))
        self.met(["dead_tree_trunk", "dead_tree_trunk_02", "tree_stump_01", "dry_branches_medium_01", "root_cluster_01"], x, y, np.maximum(self.h(x, y), -.25) - .04, r.uniform(.75, 1.2, x.size), (2, 2, 2, 4, 1.2), .03)
        self.couches = (x, y)
        # lointain : trois rangs d'arbres hors de la zone
        x, y = r.uniform(-190, LX + 190, 9000), r.uniform(-190, LY + 190, 9000)
        k = (x < -3) | (x > LX + 3) | (y < -3) | (y > LY + 3)
        d = np.maximum.reduce([-x, x - LX, -y, y - LY])
        k &= r.random(9000) < np.where(d < 60, 1, .55)
        self.met([f"cypres{q}" for q in (1, 2, 3, 4, 5)], x[k], y[k], -.2, r.uniform(.8, 1.25, k.sum()), (4, .6, 4, 3, 4), .02)

    # -------------------------------------------------------------- bêtes : densités de BAYOU.md, deux fois plus le long des chenaux
    def betes(self):
        r, L, H, B = self.rng, self.lit, self.H, []
        d_ch = self.d_chenal
        def pose(espece, conduite, x, y, z, e=1., cap=None, groupe=0):
            for i in range(len(x)):
                B.append(dict(e=espece if isinstance(espece, str) else str(r.choice(espece)), c=conduite, p=[round(float(x[i]), 2), round(float(y[i]), 2), round(float(np.broadcast_to(z, len(x))[i]), 2)],
                              a=round(float(r.uniform(0, 6.283) if cap is None else cap[i]), 2), t=round(float(np.broadcast_to(e, len(x))[i]), 2), g=groupe))
        def pris(n, masque):
            i, j = np.nonzero(masque)
            k = r.choice(len(i), min(n, len(i)), replace=False)
            return self.x[j[k]].astype(float), self.y[i[k]].astype(float)
        gue = (H > -.38) & (H < -.05) & (d_ch > .5) & (self.d_bord > 15) & (self.d_pont > 4)
        eau = (d_ch < -1) & (H < -.7)
        x, y = pris(60, gue & (d_ch < 7))
        pose(["aigrette_guet", "aigrette_peche", "heron_guet"], "guet", x, y, self.h(x, y), r.uniform(.9, 1.1, x.size))
        x, y = pris(26, gue & (d_ch < 12))
        pose(["spatule", "ibis"], "guet", x, y, self.h(x, y))
        a = r.uniform(0, 6.283, 34)                                            # la colonie de l'île aux hérons
        x, y = 775 + 15 * np.cos(a) * r.uniform(.4, 1.5, 34), 602 + 11 * np.sin(a) * r.uniform(.4, 1.5, 34)
        z = self.h(x, y)
        pose(["aigrette_guet", "spatule", "aigrette_peche", "ibis"], "guet", x, y, np.maximum(z, -.3))
        x, y = pris(34, eau | ((H < -.3) & (d_ch < 5) & (d_ch > -2)))
        pose("alligator", "nage", x, y, .02, r.choice([.45, .6, .8, 1.05], 34, p=[.35, .3, .22, .13]))
        x, y = pris(6, (H > .05) & (H < .3) & (d_ch > 1) & (d_ch < 8) & (self.village < .1) & (self.d_sentier > 9))
        pose("alligator", "repos", x, y, self.h(x, y) + .02, r.uniform(.7, 1.1, x.size))
        k = L(d_ch, *self.couches) < 14
        tx, ty = self.couches[0][k], self.couches[1][k]
        x, y = pris(150, (H < -.25) & (d_ch > -1.5) & (d_ch < 4))
        pose("tortue", "flotte", x, y, -.03, r.uniform(.6, 1.2, x.size))
        x, y = pris(46, eau)
        pose(["colvert", "carolin", "anhinga_nage"], "nage", x, y, .0)
        x, y = pris(26, (H > .3) & (self.village < .2) & (self.d_sentier > 6))
        pose(["cerf", "biche"], "broute", x[:9], y[:9], self.h(x[:9], y[:9]))
        pose(["raton", "opossum", "tatou", "ecureuil"], "broute", x[9:], y[9:], self.h(x[9:], y[9:]))
        x, y = pris(20, (H > -.12) & (H < .12) & (d_ch > 0) & (d_ch < 6))
        pose("ragondin", "broute", x, y, np.maximum(self.h(x, y), -.05))
        x, y = pris(170, (H > -.18) & (H < .25) & (d_ch > 0) & (d_ch < 10))
        pose(["ouaouaron", "rainette"], "saute", x, y, np.maximum(self.h(x, y), 0) + .01)
        for k in range(16):                                                    # vols : une boucle autour d'un centre
            x, y = pris(1, d_ch < 2)
            n = int(r.choice([1, 3, 5, 9]))
            pose("aigrette_vol", "vol", np.repeat(x, n), np.repeat(y, n), r.uniform(9, 26), 1.15, groupe=k + 1)
        for k in range(8):
            x, y = pris(1, H < .3)
            pose(["pygargue", "vautour", "buse"], "plane", x, y, r.uniform(38, 70), 1., groupe=k + 1)
        return B

    # -------------------------------------------------------------- sorties
    def ecrit(self):
        (SORTIE / "semis").mkdir(parents=True, exist_ok=True)
        for f in (SORTIE / "semis").glob("*.bin"):
            f.unlink()
        np.save(SORTIE / "hauteur.npy", self.H)
        cpt = {}
        for nom in [k for k in self.semis if k.startswith("chene")]:          # le ponton d'arrivée et la vue sur les trois maisons restent dégagés
            T = np.concatenate(self.semis[nom])
            self.semis[nom] = [T[~((np.abs(T[:, 0] - 462) < 34) & (T[:, 1] > 112) & (T[:, 1] < 160))]]
        for nom, L in self.semis.items():
            T = np.concatenate(L)
            T.tofile(SORTIE / "semis" / f"{nom}.bin")
            cpt[nom] = len(T)
        # grille du jeu : hauteur du sol (cm, int16), et obstacles pour la barque (octet : 1 tronc)
        obs = np.zeros(self.forme, np.uint8)
        for x, y, ray in self.troncs:
            for a, b, c in zip(x, y, ray):
                i0, j0, n = int(b / PAS), int(a / PAS), int(c / PAS) + 2
                for i in range(i0 - n, i0 + n + 1):
                    for j in range(j0 - n, j0 + n + 1):
                        if 0 <= i < self.forme[0] and 0 <= j < self.forme[1] and math.hypot(i * PAS - b, j * PAS - a) < c + .25:
                            obs[i, j] = 1
        with open(SORTIE / "grille.bin", "wb") as f:
            np.array([self.forme[1], self.forme[0], int(PAS * 100)], np.int32).tofile(f)
            np.round(self.H * 100).astype(np.int16).tofile(f)
            obs.tofile(f)
        betes = self.betes()
        json.dump(dict(lx=LX, ly=LY, village=VILLAGE, lieux=[dict(nom=n, x=p[0], y=p[1], cap=c, acces=a, texte=t) for n, p, c, a, t in LIEUX],
                       chenaux=[dict(nom=n, l=l, p=np.round(pas_regulier(lisse(P, 14, n == "boucle"), 4), 2).tolist()) for n, l, _, P in CHENAUX],
                       sentiers=[np.round(pas_regulier(lisse(P), 2), 2).tolist() for P in SENTIERS], ponts=PONTS, passerelle=np.round(pas_regulier(lisse(PASSERELLE), 1), 2).tolist(),
                       betes=betes, compte=cpt), open(SORTIE / "plan.json", "w", encoding="utf-8"), ensure_ascii=False)
        self.obs = obs
        return cpt, betes

    def apercu(self):
        from PIL import Image, ImageDraw
        H = self.H
        c = np.zeros((*self.forme, 3), np.float32)
        t = np.clip((H + 1.7) / 1.7, 0, 1)[..., None]
        c[:] = np.where(H[..., None] < 0, np.array([28, 46, 52]) * (1 - t) + np.array([92, 96, 62]) * t, np.array([120, 126, 74]) + 60 * np.clip(H, 0, 1)[..., None])
        c[self.d_sentier < 1.1] = (214, 190, 140)
        im = Image.fromarray(np.clip(c, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(im, "RGBA")
        for nom, col, k in (("cypres", (30, 74, 30, 120), 4), ("chene", (60, 100, 20, 190), 11), ("nenuphar", (120, 200, 90, 160), 1), ("roseaux", (190, 180, 80, 120), 1), ("jacinthes", (170, 120, 210, 200), 1)):
            for n, L in self.semis.items():
                if n.startswith(nom):
                    for x, y, *q in np.concatenate(L):
                        x, y, e = x / PAS, y / PAS, k * (q[2] if k > 2 else 1)
                        d.ellipse((x - e, y - e, x + e, y + e), fill=col)
        for P in [[a, b] for a, b, _ in PONTS] + [lisse(PASSERELLE)]:
            d.line([(x / PAS, y / PAS) for x, y in P], fill=(150, 90, 50, 255), width=5)
        im = im.transpose(Image.FLIP_TOP_BOTTOM)
        d = ImageDraw.Draw(im)
        from PIL import ImageFont
        fo = ImageFont.truetype("arialbd.ttf", 26)
        for n, p, *_ in LIEUX:
            x, y = p[0] / PAS, self.forme[0] - p[1] / PAS
            d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=(255, 80, 40), outline="white", width=3)
            d.text((x + 13, y - 15), n, font=fo, fill="white", stroke_width=3, stroke_fill="black")
        im.save(SORTIE / "apercu.png")

    # -------------------------------------------------------------- contrôle
    def controle(self):
        """La barque passe partout (gabarit de 0,9 m), chaque lieu est atteint à pied ou en barque ; rend la liste des défauts."""
        D = []
        nav = (self.H < -.45) & (self.obs == 0)
        nav = ndi.binary_erosion(nav, iterations=2)
        lab, _ = ndi.label(nav)
        i = lambda p: (int(p[1] / PAS), int(p[0] / PAS))
        port = lab[i((470, 152))]
        if not port:
            D.append("le port n'est pas navigable")
        for n, l, z, P in CHENAUX:
            Q = pas_regulier(lisse(P, 14, n == "boucle"), 3)
            bouche = [q for q in Q if not (lab[i(q)[0] - 4:i(q)[0] + 5, i(q)[1] - 4:i(q)[1] + 5] == port).any()]
            if bouche:
                D.append(f"chenal {n} bouché en {len(bouche)} points, le premier : {np.round(bouche[0])}")
        pied = self.H > -.35
        for P in [[a, b] for a, b, _ in PONTS] + [lisse(PASSERELLE)]:
            pied |= distance(P, self.forme) < 1.
        lab2, _ = ndi.label(pied & (self.obs == 0))
        dep = lab2[i((440, 139))]
        for n, p, c, a, t in LIEUX:
            lb, q = (lab2, dep) if a == "pied" else (lab, port)
            k = 70 if a == "barque" else 10
            y, x = i(p)
            if not (lb[y - k:y + k, x - k:x + k] == q).any():
                D.append(f"{n} : hors d'atteinte ({a})")
        return D


def main():
    P = Plan()
    P.seme()
    import bayou_rituel_plan
    bayou_rituel_plan.applique(P, sys.modules[__name__])          # l'îlot des tambours, après le semis : le reste ne bouge pas
    cpt, betes = P.ecrit()
    import bayou_degage
    if bayou_degage.EMPRISES.exists():
        print("dégagement des constructions :", bayou_degage.degage(SORTIE))
    P.apercu()
    D = P.controle()
    print("modèles :", len(cpt), "; copies :", sum(cpt.values()), "; bêtes :", len(betes))
    print({k: v for k, v in sorted(cpt.items(), key=lambda q: -q[1])})
    print("eau profonde", round(float((P.H < -.45).mean()), 3), "gué", round(float(((P.H >= -.45) & (P.H < 0)).mean()), 3), "terre", round(float((P.H >= 0).mean()), 3))
    for d in D:
        print("DÉFAUT", d)
    sys.exit(1 if D else 0)


if __name__ == "__main__":
    main()
