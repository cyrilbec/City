"""Les bords du Garden District dans la grande carte (L_Monde) : fins d'avenue et de rues, talus, jardins, potagers et bosquets de
l'anneau entre les maisons et l'emprise. Rien de ceci n'existe sur la carte à part du quartier.

Maillages gd_monde_* : posés par unreal/scripts/socle.py (« maillages » de la fiche de la zone 13), sans collision propre.
Copies et collisions : « copies_monde » et « boites_monde » de l'atelier (poses et collisions « monde » de la fiche du secteur), pour la grande carte seulement ;
« degage » y ôte les arbres du quartier qui tomberaient sur la route ou les chemins neufs. Plan du quartier, sol à z = 0, terrain à -0,25.
"""
import json
import math
import random
from pathlib import Path

import numpy as np

SOL = -.25                                                            # terrain de la carte sous le quartier
AV = -12.35                                                           # axe de l'avenue
# écart de la route de la carte à l'axe (x, mètres), relevé sur la carte validée (out/carte/monde.json) : à remesurer si la route change
ROUTE = ((-290., -9.6), (-268., -6.94), (-252., -5.2), (-240., -3.68), (-226., -2.42), (-215., -1.56), (-201., -.70), (-150., .35), (290., .35))
# chemins de la carte qui entrent dans l'emprise (on n'y plante rien)
CHEMINS_CARTE = (((-246, 121), (-242, 91), (-240, 61), (-239, 31), (-239, 1), (-239, -12)), ((-175, 51), (-189, 58), (-202, 64), (-216, 71), (-229, 78), (-239, 83)),
                 ((230, 0), (268, 2), (275, 2)), ((209, 119), (248, 121), (275, 123)))
# chemins de terre neufs qui prolongent les rues : (points, raccord au réseau de la carte ou None quand il se perd dans les arbres)
PISTES = {
    "ouest_36": ((-215, 36), (-227, 35.4), (-239, 31)),               # rejoint le chemin du nord
    "est_36": ((215, 36), (225, 33), (232, 22), (236, 9), (241, .5)),  # rejoint le chemin de l'est
    "ouest_58": ((-215, -58), (-231, -60), (-245, -69), (-252, -86), (-263, -97), (-269, -110)),
    "est_58": ((215, -58), (229, -64), (240, -80), (249, -99), (263, -117)),       # rejoint la rue du village de l'est
    "nord_118": ((118, 90), (122, 102), (139, 112), (170, 117), (209, 119)),       # rejoint le chemin du nord-est
    "nord_-118": ((-118, 90), (-122, 103), (-133, 115), (-137, 129)),
    "sud_118": ((118, -90), (126, -105), (141, -119), (149, -139)),
    "sud_-118": ((-118, -90), (-124, -104), (-141, -115), (-150, -139)),
}
GRILLES = ((-52., 90.), (52., 90.), (-52., -90.), (52., -90.))        # rues fermées par une grille (x de l'axe, y du bout)
POTAGERS = ((-189, 112, 20, 13), (-22, 113, 24, 13), (83, 112, 20, 13), (-181, -118, 22, 16), (-27, -119, 26, 16), (81, -117, 20, 15),
            (-254, 56, 15, 20), (247, 58, 18, 18), (248, -38, 16, 14))
ARBRES = ("chene", "cypres")


def lisse(t):
    t = min(1., max(0., t))
    return t * t * (3 - 2 * t)


def axe(x):
    """y de l'axe de la route de la carte, en x."""
    return AV + float(np.interp(x, [a for a, b in ROUTE], [b for a, b in ROUTE]))


def segments(pts):
    """Côtés d'une ligne brisée, sans les côtés nuls (à la pointe du terre-plein, les deux rives se rejoignent : une poutre y serait
    sans direction, donc sans coordonnées valides)."""
    return [(a, b) for a, b in zip(pts[:-1], pts[1:]) if math.hypot(b[0] - a[0], b[1] - a[1]) > 1e-4]


def pres(x, y, pts, r):
    for (ax, ay), (bx, by) in segments(pts):
        dx, dy = bx - ax, by - ay
        t = max(0., min(1., ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy + 1e-9)))
        if (x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2 < r * r:
            return True
    return False


class Bruit:
    """Bruit de valeur, graine fixe : les limites entre pavé, gravier et terre."""

    def __init__(s, graine, pas):
        s.g, s.pas = np.random.default_rng(graine).random((256, 256)), pas

    def __call__(s, x, y):
        u, v = x / s.pas, y / s.pas
        i, j = math.floor(u), math.floor(v)
        a, b = lisse(u - i), lisse(v - j)
        h = lambda p, q: s.g[p % 256, q % 256]
        return (h(i, j) * (1 - a) + h(i + 1, j) * a) * (1 - b) + (h(i, j + 1) * (1 - a) + h(i + 1, j + 1) * a) * b


class Bords:
    def __init__(s, T):
        s.T, s.g = T, random.Random(1313)
        s.copies, s.boites, s.degage = {}, [], []
        s.TERRE = T.tex("gd_terre_chemin", "aerial_asphalt_01", (.122, .084, .048), .45, .95)        # la « terre » du sol de la carte
        s.GRAVIER = T.tex("gd_gravier", "aerial_asphalt_01", (.180, .152, .112), .9, .95)
        s.CAILLOU = T.uni("gd_caillou", (.135, .108, .078), .95)
        s.GLEBE = T.tex("gd_terre_potager", "concrete_floor_worn_001", (.055, .034, .020), .9, .95)
        s.ORNIERE = T.tex("gd_orniere", "aerial_asphalt_01", (.098, .067, .039), .45, .95)
        s.bruit, s.fin = Bruit(5, 3.2), Bruit(9, .9)

    # ------------------------------------------------------------ données
    def met(s, nom, x, y, z=SOL, a=None, e=1.):
        a = s.g.uniform(0, 6.283) if a is None else a
        s.copies.setdefault(nom, []).append([round(float(x), 3), round(float(y), 3), round(float(z), 3), round(float(a), 4), round(float(e), 3)])

    def coll(s, cx, cy, cz, dx, dy, dz, cap=0.):
        s.boites.append([round(float(v), 4) for v in (cx, cy, cz, dx, dy, dz, cap, 0.)])

    def coll_ligne(s, p, q, h, ep=.2):
        d = math.hypot(q[0] - p[0], q[1] - p[1])
        s.coll((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, SOL + h / 2, d / 2, ep, h / 2, math.atan2(q[1] - p[1], q[0] - p[0]))

    # ------------------------------------------------------------ surfaces
    def quad(s, B, P, mat):
        """Face horizontale ou penchée, vue de dessus (sommets dans le sens direct), UV en mètres."""
        a = (P[1][0] - P[0][0]) * (P[2][1] - P[0][1]) - (P[1][1] - P[0][1]) * (P[2][0] - P[0][0])
        a += (P[2][0] - P[0][0]) * (P[3][1] - P[0][1]) - (P[2][1] - P[0][1]) * (P[3][0] - P[0][0])
        if a < 0:
            P = P[::-1]
        B.faces(P, [(0, 1, 2, 3)], [[(p[0], p[1]) for p in P]], mat)

    def nappe(s, B, rang, mat, nt=8):
        """Surface entre deux bords : rang = liste de (p_a, p_b) en (x, y, z), de proche en proche ; mat(x, y) par case."""
        for (a0, b0), (a1, b1) in zip(rang[:-1], rang[1:]):
            for k in range(nt):
                t0, t1 = k / nt, (k + 1) / nt
                lerp = lambda a, b, t: tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
                P = [lerp(a0, b0, t0), lerp(a1, b1, t0), lerp(a1, b1, t1), lerp(a0, b0, t1)]
                if abs(P[0][0] - P[2][0]) + abs(P[0][1] - P[2][1]) < 1e-3:
                    continue
                s.quad(B, P, mat(sum(p[0] for p in P) / 4, sum(p[1] for p in P) / 4))

    def frange(s, B, bord, mat, touffe=.45):
        """Bord fondu : éclats de terre de plus en plus petits et rares au-delà de la ligne, et des touffes d'herbe à cheval dessus.
        bord : [(x, y, nx, ny)], la normale vers l'herbe ; mat(x, y) : la matière à cet endroit."""
        g, reste = s.g, 0.
        for (ax, ay, nx, ny), (bx, by, mx, my) in zip(bord[:-1], bord[1:]):
            d = math.hypot(bx - ax, by - ay)
            for k in range(int(d / .09 + g.random())):
                t = g.random()
                o = min(1.1, abs(g.gauss(0, .4))) - .12
                x, y = ax + (bx - ax) * t + nx * o, ay + (by - ay) * t + ny * o
                r = g.uniform(.05, .17) * max(.25, 1 - o / 1.2)
                z = SOL + .004 + g.random() * .006
                s.quad(B, [(x + math.cos(a) * r * g.uniform(.5, 1.5), y + math.sin(a) * r * g.uniform(.5, 1.5), z) for a in (0., 1.57, 3.14, 4.71)], mat(x, y))
            reste += d
            while reste > touffe:
                reste -= touffe
                t, o = g.random(), g.uniform(-.2, .6)
                s.met("gazon%d" % g.randrange(3), ax + (bx - ax) * t + nx * o, ay + (by - ay) * t + ny * o, SOL - .015, None, g.uniform(.6, 1.3))

    def piste(s, B, pts, l0, l1, z0, mat0=None, fondu=5., z1=SOL + .012):
        """Chemin de terre : largeur l0 au départ, l1 ensuite, bords irréguliers ; commence dans la matière mat0 et passe à la terre."""
        P = []
        for (ax, ay), (bx, by) in segments(pts):
            n = max(1, int(math.hypot(bx - ax, by - ay) / .45))
            P += [(ax + (bx - ax) * k / n, ay + (by - ay) * k / n) for k in range(n)]
        P.append(pts[-1])
        rang, d, D = [], 0., []
        for i, p in enumerate(P):
            q, r = P[max(0, i - 1)], P[min(len(P) - 1, i + 1)]
            tx, ty = r[0] - q[0], r[1] - q[1]
            n = math.hypot(tx, ty) or 1.
            nx, ny = -ty / n, tx / n
            d += math.hypot(p[0] - q[0], p[1] - q[1]) if i else 0.
            l = l0 + (l1 - l0) * lisse(d / max(fondu, .1))
            z = z0 + (z1 - z0) * lisse(d / max(fondu, .1))
            wa = l / 2 + (s.fin(p[0], p[1] + 40) - .5) * .5 * lisse(d / 3)
            wb = l / 2 + (s.fin(p[0] + 40, p[1]) - .5) * .5 * lisse(d / 3)
            rang.append(((p[0] + nx * wa, p[1] + ny * wa, z), (p[0] - nx * wb, p[1] - ny * wb, z)))
            D.append((p, d))
        arr = np.array([p for p, d in D])

        def mat(x, y):
            if mat0 is None:
                return s.TERRE
            d = D[int(np.argmin(np.hypot(arr[:, 0] - x, arr[:, 1] - y)))][1] + (s.bruit(x, y) - .5) * 4. + s.g.gauss(0, .8)
            return mat0 if d < fondu * .35 else s.GRAVIER if d < fondu * .9 else s.TERRE

        s.nappe(B, rang, mat, max(3, int(max(l0, l1) / (.7 if mat0 is None else .35))))
        for cote in (0, 1):                                            # accotements en pente douce : pas de flanc vertical
            bord = []
            for a, b in rang:
                p, o = (a, b) if cote == 0 else (b, a)
                dx, dy = p[0] - o[0], p[1] - o[1]
                n = math.hypot(dx, dy) or 1.
                e = max(.12, (p[2] - SOL) * 2.5)
                bord.append((p, (p[0] + dx / n * e, p[1] + dy / n * e, SOL - .004)))
            s.nappe(B, bord, mat, 1)
            lisiere = []
            for (a, b) in bord:
                dx, dy = b[0] - a[0], b[1] - a[1]
                n = math.hypot(dx, dy) or 1.
                lisiere.append((b[0], b[1], dx / n, dy / n))
            if mat0 is not None:                                        # le début du chemin est pris entre les bordures de la rue
                lisiere = lisiere[5:]
            s.frange(B, lisiere, mat, .6)

    def talus(s, B, p, q, dehors, large=1.1):
        """Pelouse qui descend du bord du quartier (z = -0,012) au terrain : plus de marche."""
        n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / 3))
        rang = []
        for k in range(n + 1):
            x, y = p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n
            rang.append(((x, y, -.012), (x + dehors[0] * large, y + dehors[1] * large, SOL - .004)))
        s.nappe(B, rang, lambda x, y: s.T.HERBE, 1)

    def bordure(s, B, pts, z=.02, l=.2, mat=None):
        for a, b in segments(pts):
            B.poutre((a[0], a[1], (z + SOL) / 2), (b[0], b[1], (z + SOL) / 2), l, z - SOL, s.T.PIERRE if mat is None else mat)

    def dalle(s, B, x0, y0, x1, y1, z, mat):
        s.T.monde(B, (min(x0, x1), min(y0, y1), SOL - .03), (max(x0, x1), max(y0, y1), z), mat)

    # ------------------------------------------------------------ végétaux cuits
    def haie(s, B, p, q, h=.95, l=.65, fleurs=None):
        T, g = s.T, s.g
        d = math.hypot(q[0] - p[0], q[1] - p[1])
        if d < .6:
            return
        B.poutre((p[0], p[1], SOL + (h - .2) / 2), (q[0], q[1], SOL + (h - .2) / 2), l * .55, h - .2, T.BUIS)
        n = max(1, int(d / .5))
        for k in range(n):
            t = (k + .5) / n
            c = (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, SOL + h * .56 + g.uniform(-.06, .1))
            T.feuillage(B, g, c, (.42, .42, h * .5), 80, [T.BUIS], (.06, .11))
            if fleurs and k % 3 == 0:
                T.feuillage(B, g, (c[0], c[1], c[2] + h * .3), (.34, .34, .18), 26, [fleurs], (.05, .08))
        s.coll_ligne(p, q, h + .1, l * .4)

    def herbes(s, x, y, n=5, r=.8):
        for _ in range(n):
            s.met("gazon%d" % s.g.randrange(3), x + s.g.uniform(-r, r), y + s.g.uniform(-r, r), SOL - .02, None, s.g.uniform(1.4, 2.6))

    def fleurs(s, B, x, y, z, r, mat, n=60):
        T, g = s.T, s.g
        T.feuillage(B, g, (x, y, z + .12), (r, r, .14), int(n * 1.3), [T.GAZON], (.07, .13))
        T.feuillage(B, g, (x, y, z + .25), (r * .85, r * .85, .1), n, [mat], (.04, .07))

    # ------------------------------------------------------------ ouvrages
    def pilier(s, B, x, y, h=2.2, c=.62, lanterne=True):
        T = s.T
        T.monde(B, (x - c / 2 - .06, y - c / 2 - .06, SOL), (x + c / 2 + .06, y + c / 2 + .06, SOL + .42), T.PIERRE)
        T.monde(B, (x - c / 2, y - c / 2, SOL + .42), (x + c / 2, y + c / 2, h), T.BRIQUE)
        T.monde(B, (x - c / 2 - .1, y - c / 2 - .1, h), (x + c / 2 + .1, y + c / 2 + .1, h + .14), T.PIERRE)
        if lanterne:
            B.tourne(x, y, [(h + .14, .1), (h + .3, .05), (h + .42, .07)], T.FER, 8)
            T.lanterne(B, x, y, h + .57)
        else:
            B.tourne(x, y, [(h + .14, .14), (h + .2, .09), (h + .28, .17), (h + .42, .17), (h + .52, .09), (h + .56, .01)], T.PIERRE, 12)
        s.coll(x, y, SOL + (h - SOL) / 2, c / 2, c / 2, (h - SOL) / 2)

    def grille(s, B, p, q, h=1.5, muret=True):
        """Grille de fer forgé sur muret, comme devant les jardins."""
        T = s.T
        d = math.hypot(q[0] - p[0], q[1] - p[1])
        if d < .3:
            return
        u = ((q[0] - p[0]) / d, (q[1] - p[1]) / d)
        P = lambda t, z: (p[0] + u[0] * t, p[1] + u[1] * t, z)
        bas = .06
        if muret:
            B.poutre(P(0, (SOL + bas + .2) / 2), P(d, (SOL + bas + .2) / 2), .24, bas + .2 - SOL, T.PIERRE)
        for z, e in ((bas + .34, .028), (h - .14, .032)):
            B.poutre(P(0, z), P(d, z), .034, e, T.FER)
        n = max(1, int(d / .13))
        for k in range(n + 1):
            x, y, _ = P(d * k / n, 0)
            z0 = bas + .2 if muret else SOL
            B.tube([(x, y, z0), (x, y, h)], .009, T.FER, 4)
            B.tourne(x, y, [(h, .012), (h + .04, .026), (h + .13, .002)], T.FER, 5)
        for k in range(int(d / 2.6) + 1):
            x, y, _ = P(min(d, k * 2.6), 0)
            B.tourne(x, y, [(SOL, .07), (h + .12, .05), (h + .2, .08), (h + .32, .002)], T.FER, 8)
        s.coll_ligne(p, q, h + .2 - SOL, .14)

    def cloture_bois(s, B, p, q, h=.95):
        T = s.T
        d = math.hypot(q[0] - p[0], q[1] - p[1])
        u = ((q[0] - p[0]) / d, (q[1] - p[1]) / d)
        P = lambda t, z: (p[0] + u[0] * t, p[1] + u[1] * t, z)
        for k in range(int(d / 2.) + 1):
            x, y, _ = P(min(d, k * 2.), 0)
            B.tube([(x, y, SOL), (x, y, SOL + h + .08)], .06, T.PLANCHER, 6)
        for z in (.32, h - .22):
            B.poutre(P(0, SOL + z), P(d, SOL + z), .04, .09, T.PLANCHER)
        for k in range(int(d / .19)):
            t = (k + .5) * .19
            B.poutre(P(t - .045, SOL + h / 2 + .03), P(t + .045, SOL + h / 2 + .03), .022, h - .1, T.PLANCHER)
        s.coll_ligne(p, q, h, .08)

    def perron(s, B, x0, x1, y0, y1, sens):
        """Bout de trottoir : bordure en travers et deux marches de pierre vers le jardin. sens = direction de sortie (vecteur unitaire sur x ou y)."""
        T = s.T
        for k, z in enumerate((-.09, -.17)):
            a, b = k * .42, (k + 1) * .42
            if sens[0]:
                s.dalle(B, x0 + sens[0] * a, y0 + .12 * k, x0 + sens[0] * b, y1 - .12 * k, z, T.PIERRE)
            else:
                s.dalle(B, x0 + .12 * k, y0 + sens[1] * a, x1 - .12 * k, y0 + sens[1] * b, z, T.PIERRE)

    def heurtoir(s, B, x, y, sg):
        """Butoir de fin de voie : deux jambes de rail boulonnées, traverse peinte et lanterne rouge."""
        T = s.T
        for c in (-.72, .72):
            B.poutre((x + sg * .9, y + c, -.02), (x, y + c, .62), .09, .11, T.FER)
            B.poutre((x, y + c, -.02), (x, y + c, .68), .11, .11, T.FER)
            B.tourne(x - sg * .2, y + c, [(.56, .02), (.6, .11), (.66, .11), (.7, .02)], T.ACIER, 10)
        T.monde(B, (x - .12, y - 1.0, .5), (x + .12, y + 1.0, .78), T.PLANCHER)
        for k in range(8):
            T.monde(B, (x - sg * .14 - .012, y - .98 + k * .245, .52), (x - sg * .14 + .012, y - .98 + (k + 1) * .245, .76), T.TRAM_ROUGE if k % 2 else T.EMAIL_BLANC)
        B.tube([(x, y, .78), (x, y, 1.05)], .025, T.FER, 6)
        B.tourne(x, y, [(1.05, .02), (1.08, .09), (1.2, .09), (1.24, .02)], T.FEU_ROUGE, 10)
        s.coll(x, y, .35, .25, 1.0, .5)

    # ------------------------------------------------------------ bouts de l'avenue
    def bouts(s, R, F):
        """R : sols (route, pelouses, bordures) ; F : fer (rails, butoirs, grilles, piliers)."""
        T = s.T
        for sg in (-1, 1):
            X = lambda u: sg * u
            centre = lambda u: AV + (axe(X(u)) - AV) * lisse((u - 221.) / 14.)
            demi = lambda u: 6.25 if u <= 222 else 6.25 * math.sqrt(max(0., 1 - ((u - 222.) / 11.) ** 2))
            route = lambda u: 4.5 - .3 * lisse((u - 246.) / 20.)                               # la route de la carte : 4,5 de demi-largeur
            bn = lambda u: -3.6 + (axe(X(u)) + route(u) + 3.6) * lisse((u - 215.5) / 25.)           # bord nord de la chaussée
            bs = lambda u: -21.1 + (axe(X(u)) - route(u) + 21.1) * lisse((u - 215.5) / 25.)
            zr = lambda u: -.14 + (SOL + .014 + .14) * lisse((u - 232.) / 30.)
            us = [215 + .35 * k for k in range(int((269 - 215) / .35) + 1)]
            xfin = [min(u, 268.5) for u in us]

            def mat(x, y):
                u = abs(x) + (s.bruit(x, y) - .5) * 6. + (s.fin(x, y) - .5) * 1.6 + s.g.gauss(0, 1.1)
                return T.PAVE if u < 237.5 else s.GRAVIER if u < 251 else s.TERRE

            for cote, bord in ((1, bn), (-1, bs)):
                rang = []
                for u in xfin:
                    yi = centre(u) + cote * (demi(u) + .1) if u < 233 else centre(u)
                    ye = bord(u) + (s.fin(u * 1.3, cote * 20) - .5) * .9 * lisse((u - 242) / 10)
                    rang.append(((X(u), yi, zr(u)), (X(u), ye, zr(u))))
                s.nappe(R, rang, mat, 20)
                epaule = [((a[0], b[1], b[2]), (a[0], b[1] + cote * (.55 + .5 * lisse((abs(a[0]) - 230) / 20)), SOL - .006)) for a, b in rang]
                s.nappe(R, epaule, mat, 1)
                s.frange(R, [(a[0], b[1], 0., float(cote)) for a, b in epaule if abs(a[0]) > 233.], mat, .4)
                s.bordure(R, [(X(u), bord(u) + cote * .05) for u in np.linspace(215, 231, 17)], .0, .22)
            # la terre de la campagne : deux ornières, une crête d'herbe entre elles, des cailloux sur les rives
            for cote in (1, -1):                                        # les ornières naissent d'un filet et se creusent peu à peu
                rang = []
                for u in np.arange(241., 268.7, .35):
                    f = lisse((u - 241.) / 19.)
                    y = axe(X(u)) + cote * 1.25 + (s.bruit(u * .5, cote * 7.) - .5) * .16
                    l = .2 * f ** 1.4 * (.55 + .9 * s.fin(u * 1.7, cote * 9.)) + .004
                    rang.append(((X(u), y + l, zr(u) + .006), (X(u), y - l, zr(u) + .006)))
                s.nappe(R, rang, lambda x, y: s.ORNIERE, 1)
            for k in range(46):
                u = s.g.uniform(249., 268.)
                s.met("gazon%d" % (k % 3), X(u), axe(X(u)) + s.g.uniform(-.5, .5), zr(u), None, s.g.uniform(.6, 1.1))
            for k in range(520):                                       # gravillons des deux rives, surtout dans la partie gravillonnée
                u = s.g.triangular(226., 268., 243.)
                cote, bord = (-1, bs) if k % 2 else (1, bn)
                y = bord(u) + cote * s.g.uniform(-1.1, .55)
                r = s.g.uniform(.012, .034)
                R.tourne(X(u), y, [(zr(u) - .02, r), (zr(u) + r * .45, r * .85), (zr(u) + r * .65, r * .25)], s.CAILLOU, 5)
            # sol sous les pieds : les boîtes du quartier s'arrêtent à u = 215, le terrain est 25 cm plus bas
            for ua, ub, haut in ((215., 224., -.14), (224., 233., -.14), (233., 242., -.165), (242., 250., -.2)):
                ya, yb = bs((ua + ub) / 2), bn((ua + ub) / 2)
                s.coll(X((ua + ub) / 2), (ya + yb) / 2, haut - .25, (ub - ua) / 2, (yb - ya) / 2, .25)
            for ua, ub in zip((215., 222., 226., 229., 231.5), (222., 226., 229., 231.5, 232.8)):
                um = (ua + ub) / 2
                s.coll(X(um), centre(um), -.27, (ub - ua) / 2, demi(um), .25)
            for ya, yb in ((-3.6, -.1), (-24.6, -21.1)):               # marches des perrons
                for k, haut in enumerate((-.09, -.17)):
                    s.coll(X(215.21 + .42 * k), (ya + yb) / 2, haut - .25, .21, (yb - ya) / 2 - .12 * k, .25)
            # pointe arrondie du terre-plein, bordée de pierre et fleurie
            nez = [215 + .5 * k for k in range(37)]                      # jusqu'à u = 233
            s.nappe(R, [((X(u), centre(u) + demi(u), -.02), (X(u), centre(u) - demi(u), -.02)) for u in nez], lambda x, y: T.HERBE, 8)
            tour = [(X(u), centre(u) + demi(u)) for u in nez] + [(X(u), centre(u) - demi(u)) for u in nez[::-1]]
            s.bordure(R, tour, .035, .24)
            for k in range(26):
                u = s.g.uniform(228., 231.4)
                y = centre(u) + s.g.uniform(-1, 1) * max(0, demi(u) - .7)
                s.fleurs(F, X(u), y, -.02, .45, (T.FL_ROUGE, T.FL_BLANC, T.FL_ROSE)[k % 3], 40)
            s.met("/Game/Ville/Modules/SM_palm%d" % (sg > 0), X(229.6), centre(229.6), -.02, None, .75)
            s.coll(X(229.6), centre(229.6), .6, .25, .25, .7)
            # tramway : butoirs au bout des deux voies, aiguillage entre elles
            for v in (-10.6, -14.1):
                s.heurtoir(F, X(225.6), v, sg)
            courbe = [(u, -10.6 - 3.5 * lisse((u - 198.) / 15.)) for u in np.linspace(198, 213, 31)]
            for c in (-.72, .72):
                for (ua, ya), (ub, yb) in zip(courbe[:-1], courbe[1:]):
                    F.poutre((X(ua), ya + c, -.028), (X(ub), yb + c, -.028), .07, .23, T.ACIER)
            for ua, ya in courbe[1:-1:2]:
                T.monde(R, (min(X(ua), X(ua + .24)), ya - 1.2, -.06), (max(X(ua), X(ua + .24)), ya + 1.2, .009), T.PLANCHER)
            for u, v, c in ((196.8, -8.9, T.FEU_ROUGE), (214.4, -15.8, T.EMAIL_BLANC)):     # leviers d'aiguille et leurs disques
                F.tourne(X(u), v, [(-.02, .14), (.06, .11), (.1, .04), (.85, .035), (.9, .05)], T.FER, 8)
                F.tube([(X(u), v, .25), (X(u) - sg * .35, v, .95)], .02, T.FER, 6)
                F.boite((X(u) - .02, v - .16, .9), (X(u) + .02, v + .16, 1.2), c)
                s.coll(X(u), v, .4, .15, .15, .45)
            # trottoirs : perron à leur bout, piliers d'entrée de l'avenue et grilles le long des jardins d'angle
            for ya, yb in ((-3.6, -.1), (-24.6, -21.1)):
                s.perron(R, X(215.), X(215.), ya, yb, (sg, 0))
            for y, dy in ((.45, 1), (-25.15, -1)):
                s.pilier(F, X(216.3), y, 2.5, .74)
                bout = 29.3 if dy > 0 else -51.3
                s.grille(F, (X(216.3), y + dy * .45), (X(216.3), y + dy * 8.2), 1.5)
                s.pilier(F, X(216.3), y + dy * 8.6, 1.75, .5, False)
                s.grille(F, (X(216.3), y + dy * 9.0), (X(216.3), bout), 1.35)
                s.pilier(F, X(216.3), bout, 1.75, .5, False)
                s.haie(F, (X(217.3), y + dy * 1.2), (X(217.3), bout - dy * .4), .9, .7, T.FL_ROSE if dy > 0 else T.FL_BLANC)
                for k in range(9):                                     # buissons et hautes herbes autour des piliers
                    px, py = X(s.g.uniform(218.6, 222.5)), y + dy * s.g.uniform(2.2, 7.5) + dy * k * .25
                    s.met("buisson%d" % (k % 3), px, py, SOL - .05, None, s.g.uniform(.7, 1.25))
                    s.herbes(px, py, 4, 1.1)
            for u, hw in ((236., 1.), (244., 1.), (253., 1.)):          # hautes herbes le long de la route qui s'éloigne
                for cote, bord in ((1, bn), (-1, bs)):
                    for k in range(14):
                        uu = u + s.g.uniform(-4, 4)
                        s.herbes(X(uu), bord(uu) + cote * s.g.uniform(1.0, 3.2), 3, .6)
                        if k % 5 == 0:
                            s.met("fougere%d" % (k % 2), X(uu), bord(uu) + cote * s.g.uniform(1.6, 3.5), SOL, None, s.g.uniform(.8, 1.3))
            s.degage += [[X(216), AV, X(240), axe(X(240)), 8.], [X(240), axe(X(240)), X(272), axe(X(272)), 7.]]

    # ------------------------------------------------------------ bouts des rues
    def rues(s, R, F):
        T = s.T
        for sg in (-1, 1):
            for y0, y1 in ((30., 42.), (-64., -52.)):                   # rues parallèles, bouts est et ouest
                m = (y0 + y1) / 2
                pts = PISTES[("est_" if sg > 0 else "ouest_") + ("36" if m > 0 else "58")]
                s.piste(R, pts, y1 - y0 - 5.2, 3.0, -.14, T.BITUME, 13.)
                for ya, yb in ((y0, y0 + 2.6), (y1 - 2.6, y1)):
                    s.perron(R, sg * 215., sg * 215., ya, yb, (sg, 0))
                for y, dy in ((y0 + .5, 1), (y1 - .5, -1)):
                    s.pilier(F, sg * 216.6, y - dy * .1, 1.75, .5, False)
                    for k in range(5):
                        s.met("buisson%d" % (k % 3), sg * s.g.uniform(218, 225), y - dy * s.g.uniform(.6, 2.4), SOL - .05, None, s.g.uniform(.7, 1.3))
                        s.herbes(sg * s.g.uniform(217, 228), y - dy * s.g.uniform(0, 1.5), 4)
        for y in (90., -90.):
            dy = 1 if y > 0 else -1
            for xm in (-118., -52., 52., 118.):
                a, b = xm - 6., xm + 6.
                if abs(xm) > 100:                                       # la rue devient un chemin de terre
                    s.piste(R, PISTES[("nord_" if dy > 0 else "sud_") + str(int(xm))], 6.8, 2.8, -.14, T.BITUME, 14.)
                    for xa in (a, b - 2.5):
                        s.perron(R, xa, xa + 2.5, y, y, (0, dy))
                        s.pilier(F, xa + (.4 if xa == a else 2.1), y + dy * 1.6, 1.75, .5, False)
                else:                                                   # rue fermée : grille d'entrée de parc, parterre derrière
                    s.dalle(R, a + 2.5, y, b - 2.5, y + dy * .7, -.14, T.PIERRE)
                    for xa, xb in ((a, a + 2.5), (b - 2.5, b)):
                        s.perron(R, xa, xb, y, y, (0, dy))
                    for x, h, c in ((a - .2, 2.3, .66), (xm - 1.7, 2.7, .62), (xm + 1.7, 2.7, .62), (b + .2, 2.3, .66)):
                        s.pilier(F, x, y + dy * 1.25, h, c, abs(x - xm) < 3)
                    s.grille(F, (a + .2, y + dy * 1.25), (xm - 2.05, y + dy * 1.25), 1.75)
                    s.grille(F, (xm + 2.05, y + dy * 1.25), (b - .2, y + dy * 1.25), 1.75)
                    s.grille(F, (xm - 1.35, y + dy * 1.25), (xm + 1.35, y + dy * 1.25), 2.05, False)
                    for x0, x1 in ((a - 7., a - .55), (b + .55, b + 7.)):
                        s.haie(F, (x0, y + dy * 1.3), (x1, y + dy * 1.3), 1.25, .8, T.FL_BLANC)
                    cy = y + dy * 9.
                    for k in range(44):                                  # massif rond au bout de la perspective
                        t = k * 2.39996
                        r = 3.3 * math.sqrt((k + .5) / 44)
                        s.fleurs(F, xm + r * math.cos(t), cy + r * math.sin(t), SOL, .5, (T.FL_ROUGE, T.FL_ROSE, T.FL_BLANC, T.FL_MAUVE)[int(r) % 4], 34)
                    s.bordure(R, [(xm + 3.8 * math.cos(t), cy + 3.8 * math.sin(t)) for t in np.linspace(0, math.tau, 25)], -.14, .18)
                    s.met("/Game/Ville/Modules/SM_palm%d" % (xm > 0), xm, cy, SOL, None, 1.)
                    s.coll(xm, cy, .8, .3, .3, 1.1)
                    for k in range(7):
                        x = xm + (k - 3) * 3.1
                        s.met("chene%d" % (5 + k % 2), x + s.g.uniform(-1, 1), y + dy * s.g.uniform(19, 25), SOL, None, s.g.uniform(.7, .95))
                        s.coll(x, y + dy * 22, 1.5, .55, .55, 1.8)

    # ------------------------------------------------------------ talus et haies du pourtour
    def pourtour(s, R, V):
        T = s.T
        for sg in (-1, 1):
            for ya, yb in ((-90., -64.), (-52., -24.6), (-.1, 30.), (42., 90.)):
                s.talus(R, (sg * 215., ya), (sg * 215., yb), (sg, 0))
                if not -30 < (ya + yb) / 2 < 20:                        # le long de l'avenue : grilles et haies des bouts
                    morceaux = [(ya + .7, yb - .7)]
                    if sg < 0 and ya > 40:                                # le sentier de la carte entre dans le quartier par là
                        morceaux = [(ya + .7, 67.5), (75.5, yb - .7)]
                    for a, b in morceaux:
                        s.haie(V["e" if sg > 0 else "o"], (sg * 216.6, a), (sg * 216.6, b), 1.05, .75)
        for dy in (-1, 1):
            cle = "n" if dy > 0 else "s"
            for xa, xb in ((-215., -124.), (-112., -58.), (-46., 46.), (58., 112.), (124., 215.)):
                s.talus(R, (xa, dy * 90.), (xb, dy * 90.), (0, dy))
                x = xa + .6
                while x < xb - 3:                                        # haie coupée de passages vers les jardins
                    l = min(s.g.uniform(13, 24), xb - .6 - x)
                    s.haie(V[cle], (x, dy * 91.5), (x + l, dy * 91.5), s.g.uniform(.85, 1.15), .75, (None, T.FL_BLANC, None, T.FL_ROSE)[s.g.randrange(4)])
                    x += l + 3.

    # ------------------------------------------------------------ l'anneau : potagers, chemins, bosquets
    def potager(s, V, R, x, y, w, h):
        T = s.T
        x0, y0, x1, y1 = x - w / 2, y - h / 2, x + w / 2, y + h / 2
        porte = y0 if y > 0 else y1
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            if a[1] == b[1] == porte:
                m = (a[0] + b[0]) / 2
                s.cloture_bois(V, a, (m - 1.1 * np.sign(b[0] - a[0]), porte))
                s.cloture_bois(V, (m + 1.1 * np.sign(b[0] - a[0]), porte), b)
            else:
                s.cloture_bois(V, a, b)
        n = int((w - 2.6) / 1.5)
        for k in range(n):
            xx = x0 + 1.3 + (k + .5) * (w - 2.6) / n
            s.quad(R, [(xx - .5, y0 + 1., SOL + .03), (xx + .5, y0 + 1., SOL + .03), (xx + .5, y1 - 1., SOL + .03), (xx - .5, y1 - 1., SOL + .03)], s.GLEBE)
            genre = (k * 3 + int(abs(x))) % 5
            for yy in np.arange(y0 + 1.3, y1 - 1.1, .55 if genre != 2 else .9):
                c = (xx + s.g.uniform(-.08, .08), yy, SOL + .12)
                if genre == 0:
                    T.feuillage(V, s.g, c, (.24, .24, .13), 24, [T.BANANE], (.11, .2))
                elif genre == 1:
                    T.feuillage(V, s.g, c, (.16, .16, .2), 30, [T.GAZON], (.1, .22))
                elif genre == 2:                                        # tuteurs de tomates
                    V.tube([(c[0], c[1], SOL), (c[0], c[1], SOL + 1.15)], .016, T.PLANCHER, 4)
                    T.feuillage(V, s.g, (c[0], c[1], SOL + .6), (.26, .26, .42), 70, [T.BUIS], (.07, .12))
                    T.feuillage(V, s.g, (c[0], c[1], SOL + .6), (.26, .26, .36), 7, [T.FL_ROUGE], (.05, .07))
                elif genre == 3:
                    T.feuillage(V, s.g, c, (.3, .3, .18), 28, [T.MAGNOLIA], (.1, .17))
                else:
                    T.feuillage(V, s.g, c, (.2, .2, .1), 20, [T.GAZON], (.08, .15))
                    T.feuillage(V, s.g, (c[0], c[1], c[2] + .1), (.14, .14, .05), 6, [T.FL_BLANC], (.03, .05))
        for cx, cy in ((x0 - 1.2, y0 - 1.0), (x1 + 1.2, y1 + 1.0), (x0 - 1.0, y1 + .8), (x1 + 1.0, y0 - .8)):
            s.met("buisson%d" % s.g.randrange(3), cx, cy, SOL - .05, None, s.g.uniform(.8, 1.3))
            s.herbes(cx, cy, 5)

    def banc(s, B, x, y, sens):
        """Banc de jardin : lattes et pieds de fonte, le dossier du côté -sens (on regarde vers sens en y)."""
        T = s.T
        for k in range(3):
            T.monde(B, (x - .8, y - .22 + k * .16, SOL + .43), (x + .8, y - .09 + k * .16, SOL + .47), T.PLANCHER)
        for k in range(2):
            d = y - sens * (.29 + k * .02)
            T.monde(B, (x - .8, d - .02, SOL + .58 + k * .17), (x + .8, d + .02, SOL + .70 + k * .17), T.PLANCHER)
        for dx in (-.74, .74):
            B.poutre((x + dx, y + sens * .22, SOL), (x + dx, y + sens * .22, SOL + .43), .05, .05, T.FER)
            B.poutre((x + dx, y - sens * .24, SOL), (x + dx, y - sens * .3, SOL + .93), .05, .05, T.FER)
            B.poutre((x + dx, y + sens * .22, SOL + .41), (x + dx, y - sens * .27, SOL + .41), .05, .05, T.FER)
        s.coll(x, y, SOL + .45, .85, .3, .45)

    def lampe(s, B, x, y, sens):
        """Lanterne de promenade sur un poteau de fer (la crosse vers sens en y)."""
        T = s.T
        B.tube([(x, y, SOL), (x, y, SOL + 2.7), (x, y + sens * .12, SOL + 2.95), (x, y + sens * .42, SOL + 2.98)], .045, T.FER, 6)
        B.tourne(x, y, [(SOL, .11), (SOL + .12, .1), (SOL + .35, .055)], T.FER, 8)
        T.lanterne(B, x, y + sens * .42, SOL + 2.42)
        s.coll(x, y, SOL + 1.4, .1, .1, 1.4)

    def souche(s, B, x, y, a):
        """Tronc couché, à demi moussu, au pied des bosquets."""
        T = s.T
        l = s.g.uniform(1.4, 2.8)
        dx, dy = math.cos(a) * l / 2, math.sin(a) * l / 2
        B.tube([(x - dx, y - dy, SOL + .15), (x, y, SOL + .19), (x + dx, y + dy, SOL + .13)], s.g.uniform(.15, .24), T.PLANCHER, 8)
        T.feuillage(B, s.g, (x, y, SOL + .34), (abs(dx) * .7 + .12, abs(dy) * .7 + .12, .07), 46, [T.BUIS], (.04, .09))
        s.coll_ligne((x - dx, y - dy), (x + dx, y + dy), .4, .2)

    def anneau(s, R, V, pris):
        """pris : positions des arbres déjà là (ceinture de gd_extension, rideau de cyprès)."""
        T = s.T
        X0, Y0, X1, Y1 = EMPRISE_CARTE
        ondule = lambda x, dy: dy * (99. + 2.6 * math.sin(x * .043 + dy) + 1.4 * math.sin(x * .11))
        promenades = [[(x, ondule(x, dy)) for x in range(-214, 215, 6)] for dy in (1, -1)]
        for p in promenades:
            s.piste(R, p, 1.7, 1.7, SOL + .016)
        for x, y, w, h in POTAGERS:
            s.potager(V["n" if y > 90 else "s" if y < -90 else "o" if x < 0 else "e"], R, x, y, w, h)
            bord = (x, math.copysign(99., y)) if abs(y) > 90 else (math.copysign(216., x), y)
            porte = (x, y - math.copysign(h / 2 - .5, y))
            if abs(y) > 90:
                s.piste(R, (bord, porte), 1.3, 1.3, SOL + .02)
        pistes = list(PISTES.values())

        def libre(x, y, r=0.):
            if not (X0 + 1 < x < X1 - 1 and Y0 + 1 < y < Y1 - 1) or (abs(x) < 217.8 + r and abs(y) < 92.8 + r):
                return False
            if abs(x) > 214:
                u = abs(x)
                if abs(y - axe(x)) < (13.5 if u < 240 else 7.5) + r:
                    return False
                if r >= 1. and u < 262 and abs(y - axe(x)) < 19. + r:       # grands arbres : la perspective de l'avenue reste ouverte
                    return False
            if any(pres(x, y, p, 3.0 + r) for p in pistes) or any(pres(x, y, p, 2.6 + r) for p in CHEMINS_CARTE) or any(pres(x, y, p, 1.5 + r) for p in promenades):
                return False
            if any(abs(x - px) < w / 2 + 1.6 + r and abs(y - py) < h / 2 + 1.6 + r for px, py, w, h in POTAGERS):
                return False
            return not any(abs(x - gx) < 8 + r and 88 < y * math.copysign(1, gy) < 108 + r for gx, gy in GRILLES if (y > 0) == (gy > 0))

        g = s.g
        arbres = list(pris)

        def grille_alea(pas):
            for y in np.arange(Y0 + 2, Y1 - 1, pas):
                for x in np.arange(X0 + 2, X1 - 1, pas):
                    yield float(x) + g.uniform(-.45, .45) * pas, float(y) + g.uniform(-.45, .45) * pas

        bosquet = Bruit(21, 34.)
        d_bord = lambda x, y: max(abs(x) - 215., abs(y) - 90.)
        d_fin = lambda x, y: min(x - X0, X1 - x, y - Y0, Y1 - y)

        def loin_des_arbres(x, y, r):
            return all((x - a) ** 2 + (y - b) ** 2 > r * r for a, b in arbres)

        for x, y in grille_alea(12.5):                                  # grands chênes, clairsemés
            if libre(x, y, 3.) and d_bord(x, y) > 6 and d_fin(x, y) > 4 and bosquet(x, y) < .58 and g.random() < .6 and loin_des_arbres(x, y, 9.5):
                arbres.append((x, y))
                s.met("chene%d" % (5 + g.randrange(2)), x, y, SOL, None, g.uniform(.62, 1.0))
                s.coll(x, y, 1.5, .55, .55, 1.8)
        for x, y in grille_alea(7.4):                                   # bosquets de cyprès
            if libre(x, y, 1.) and d_bord(x, y) > 9 and bosquet(x, y) > .6 and g.random() < .68 and loin_des_arbres(x, y, 5.2):
                arbres.append((x, y))
                n = g.choice(("cypres1", "cypres4", "cypres5", "cypres7", "cypres7", "cypres8", "cypres8"))
                s.met(n, x, y, SOL - .05, None, g.uniform(.55, .9) if n[-1] in "145" else g.uniform(.8, 1.2))
                s.coll(x, y, 1.5, .35, .35, 1.8)
        for x, y in grille_alea(3.4):                                   # sous-bois et lisière
            if not libre(x, y):
                continue
            d, b, t = d_bord(x, y), bosquet(x, y), g.random()
            if d < 7:
                if t < .34:
                    s.met("buisson%d" % g.randrange(3), x, y, SOL - .06, None, g.uniform(.55, 1.15))
                elif t < .46:
                    s.fleurs(V["n" if y > 90 else "s" if y < -90 else "o" if x < 0 else "e"], x, y, SOL, g.uniform(.4, .75), (T.FL_ROSE, T.FL_BLANC, T.FL_MAUVE, T.FL_ROUGE)[int((x + 900) / 23) % 4], 34)
            elif b > .52:
                if t < .2:
                    s.met("palmetto%d" % g.randrange(3), x, y, SOL, None, g.uniform(.8, 1.5))
                elif t < .5:
                    s.met("fougere%d" % g.randrange(2), x, y, SOL, None, g.uniform(.8, 1.6))
                elif t < .6:
                    s.met("buisson%d" % g.randrange(3), x, y, SOL - .08, None, g.uniform(.7, 1.3))
            elif t < .07:
                s.met("buisson%d" % g.randrange(3), x, y, SOL - .1, None, g.uniform(.5, .9))
        cote_de = lambda x, y: V["n" if y > 90 else "s" if y < -90 else "o" if x < 0 else "e"]
        pres_fleuri = Bruit(33, 11.)
        for x, y in grille_alea(4.6):                                   # prés fleuris : taches d'une couleur dans les clairières
            if libre(x, y, .8) and 4 < d_bord(x, y) and bosquet(x, y) < .5 and pres_fleuri(x, y) > .66:
                c = (T.FL_BLANC, T.FL_MAUVE, T.FL_ROSE, T.FL_BLANC, T.FL_ROUGE)[int((x + 900) / 37 + (y + 900) / 29) % 5]
                for k in range(3):
                    T.feuillage(cote_de(x, y), g, (x + g.uniform(-1.5, 1.5), y + g.uniform(-1.5, 1.5), SOL + .2), (.45, .45, .1), 12, [c], (.025, .05))
                s.herbes(x, y, 4, 1.6)
        for x, y in grille_alea(13.):                                   # troncs couchés sous les cyprès
            if libre(x, y, 2.) and bosquet(x, y) > .6 and g.random() < .35 and loin_des_arbres(x, y, 2.2):
                s.souche(cote_de(x, y), x, y, g.uniform(0, math.pi))
        for dy in (1, -1):                                              # bancs et lanternes au bord des promenades
            for k, x in enumerate(range(-196, 197, 28)):
                if any(abs(x - gx) < 9 for gx, gy in GRILLES if (gy > 0) == (dy > 0)):
                    continue
                B = V["n" if dy > 0 else "s"]
                if k % 2:
                    s.banc(B, float(x), ondule(x, dy) + dy * 1.6, -dy)
                else:
                    s.lampe(B, float(x), ondule(x, dy) - dy * 1.45, dy)
        for x, y in grille_alea(2.3):                                   # hautes herbes par plaques (vues de près seulement)
            if libre(x, y) and s.bruit(x * .45, y * .45) > .52 and g.random() < .8:
                s.herbes(x, y, 2, 1.0)


EMPRISE_CARTE = None


def bords(T, arbres_du_quartier=()):
    """Écrit les maillages gd_monde_* ; rend copies_monde, boites_monde et degage pour l'atelier du quartier (unreal/scripts/garden.py)."""
    global EMPRISE_CARTE
    from commun import donnees
    EMPRISE_CARTE = tuple(donnees.places()["garden"]["emprise"])
    s = Bords(T)
    pris = [(x, y) for x, y in arbres_du_quartier]
    f = Path(T.RACINE) / "out" / "bayou" / "ue" / "ajouts_garden3.json"
    if f.exists():                                                     # la ceinture de chênes de gd_extension.py
        for n, l in json.loads(f.read_text(encoding="utf-8"))["copies"].items():
            if n.startswith(ARBRES):
                pris += [(q[0], q[1]) for q in l]
    R, F, V = T.Bois(), T.Bois(), {k: T.Bois() for k in "nsoe"}
    s.bouts(R, F)
    s.rues(R, F)
    s.pourtour(R, V)
    s.anneau(R, V, pris)
    for chemin in PISTES.values():
        s.degage += [[a[0], a[1], b[0], b[1], 3.2] for a, b in segments(chemin)]
    T.ecrit("gd_monde_sols", R)
    T.ecrit("gd_monde_ferronnerie", F)
    for k, B in V.items():
        T.ecrit("gd_monde_jardins_" + k, B)
    return dict(copies_monde=s.copies, boites_monde=s.boites, degage=[[round(float(v), 2) for v in d] for d in s.degage])
