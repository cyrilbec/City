"""Petites bêtes du bayou sculptées : papillons, libellules, criquet, cigale, abeille, coléoptères, écrevisse, crabe, poissons, chauve-souris.

Même outil que bayou_anatomie (volumes fondus, puis peau) ; tout est modelé à l'échelle 1 et réduit à la fin.
"""
import math

import numpy as np

from bayou_anatomie import A3, Sculpture, bruit, cellules, courbe, echelle, mele, neuf, oeil, pelage, rampe, unite

NOIR = (.012, .012, .014)


def _fini(M, nom, u, tete):
    o = M.fini(nom)
    o["tete"] = [float(q) for q in tete]
    return echelle(o, u)


def nappe(M, A, C, mat, d=None):
    """Surface réglée : A[i, j] points, C[i, j] couleurs."""
    n, m = A.shape[:2]
    M.plan(A.reshape(-1, 3), [(i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j) for i in range(n - 1) for j in range(m - 1)], np.clip(np.broadcast_to(C, A.shape), 0, 1).reshape(-1, 3), mat)


def aile_nervures(M, base, d, w, L, larg, c=(.60, .64, .64), nerv=(.03, .025, .02), ep=.0022, long=6, trav=20, forme=(.15, .62, .95, 1., .92, .62, .12), stigma=True, bombe=.02, mat=2):
    """Aile membraneuse : voile transparente, nervures en relief dans le sens de la longueur et en travers."""
    base, d, w = np.asarray(base, float), unite(d), unite(w)
    n = unite(np.cross(d, w))
    f = np.linspace(0, 1, 28)
    lg = larg * np.interp(f, np.linspace(0, 1, len(forme)), forme)
    lg = np.convolve(np.pad(lg, 2, "edge"), np.ones(5) / 5, "valid")
    lg[-1] *= .5
    P = lambda i, t: base + d * L * f[i] + w * lg[i] * t + n * (bombe * L * math.sin(math.pi * t) + .012 * L * math.sin(f[i] * 9)) - w * .03 * L * math.sin(f[i] * math.pi)
    T = np.linspace(0, 1, 8)
    A = np.array([[P(i, t) for t in T] for i in range(28)])
    nappe(M, A, np.asarray(c), mat)
    for k in range(long):
        t = (k / (long - 1)) ** 1.25
        fin = 28 if k in (0, 1, long - 1) else 26 - 2 * k
        M.fil([P(i, t) for i in list(range(0, fin, 3)) + [fin - 1]], [ep * (1.8 if k == 0 else 1.)] * (len(range(0, fin, 3)) + 1), nerv, 1, 4)
    for j in range(trav):
        i = 2 + int(j * 24 / trav)
        a = M.r.uniform(0, .5)
        M.fil([P(i, a), P(min(27, i + int(M.r.integers(0, 2))), a + M.r.uniform(.2, .5))], [ep * .6] * 2, nerv, 1, 3)
    if stigma:
        q = [P(i, t) + n * ep * s for s in (1.5,) for i, t in ((22, 0), (24, 0), (24, .14), (22, .14))]
        M.plan(q, [(0, 1, 2, 3)], (.05, .03, .02), 1)


def patte(M, P, r, c, epines=0, mat=1):
    """Patte articulée : segments renflés aux jointures, épines, griffe."""
    P = np.asarray(P, float)
    for i, (a, b) in enumerate(zip(P[:-1], P[1:])):
        k = r * (1 - .28 * i)
        M.fil([a, a + (b - a) * .12, a + (b - a) * .5, a + (b - a) * .9, b], [k * .7, k * 1.05, k * .85, k * .72, k * .55], c, mat, 7)
        if i:                              # jointure
            M.boule(a, k * .92, c, mat)
        if epines and i:
            q = unite(np.cross(b - a, (.3, 1, .2)))
            for f in np.linspace(.15, .9, epines):
                o = a + (b - a) * f
                M.fil([o, o + (b - a) * .07 + q * r * 1.6], [r * .22, r * .04], c, mat, 3)


def libellule(c, taille=.075, repli=False):
    M, c = neuf(int(taille * 1000)), np.asarray(c, float)
    S = Sculpture((-.78, -.13, -.13), (.42, .13, .16), .0065)
    S.tube([(.05, 0, .01, .035), (.12, 0, .02, .066, .075), (.21, 0, .025, .070, .085), (.28, 0, .01, .042, .050)], .02, "thorax")
    x = np.linspace(.05, -.72, 11)
    for a, b in zip(x[:-1], x[1:]):
        k = .030 - .008 * math.sin((a + .72) / .77 * math.pi) + .006 * (a < -.5)
        S.tube([(a, 0, .008, k * .82), ((a + b) / 2, 0, .008, k), (b, 0, .008, k * .80)], .003, "abdomen")
    S.oeuf((.325, 0, .0), (.030, .040, .042), .01, "tete")
    P = S.maillage(1, 1)
    k = np.tile(c, (len(P.V), 1)) * (1 + .3 * bruit(P.V, 14)[:, None])
    ab = P.est("abdomen")
    k[ab] = mele(k[ab], NOIR, rampe(np.cos((P.V[ab, 0] - .05) / .077 * 2 * math.pi), .80, .95))
    k = mele(k, c * .4 + .45, np.exp(-((P.V[:, 1] / (P.V[:, 2] + .16)) ** 2 - .20) ** 2 / .004) * P.est("thorax") * .5)
    M.plan(P.V, P.F, k, 1)
    pelage(M, P, k * .8, np.tile(A3(-.4, 0, .6), (len(k), 1)), np.where(P.est("thorax"), .030, 0.), 1600, .03, .7, .3)
    for s in (1, -1):
        oeil(M, (.335, s * .033, .018), .040, c * .5 + [.05, .07, .04], (.4, s, .5), .12)
        for x0, a, l in ((.225, 1.44, .60), (.135, 1.74, .56)):
            d, w = ((math.cos(a), s * math.sin(a), .07), (-1, 0, 0)) if not repli else ((-.86, s * .07, .48), (-.45, 0, -.85))
            aile_nervures(M, (x0, s * .032, .088), d, w, l, .135 if x0 > .2 else .165)
        for j in range(3):
            patte(M, [(.24 - .035 * j, s * .035, -.045), (.27 - .06 * j, s * .13, -.05), (.25 - .09 * j, s * .16, -.125), (.255 - .10 * j, s * .175, -.15)], .0075, NOIR, 4)
    return _fini(M, "libellule", taille, (.30, 0, .02))


def papillon(c, bord, taille=.09, ouvert=.5, queue=False):
    """Ailes à contour souple, nervures sombres, bord ponctué de clair, corps velu, antennes en massue."""
    M, c, bord = neuf(int(taille * 1000) + int(ouvert * 10)), np.asarray(c, float), np.asarray(bord, float)
    S = Sculpture((-.27, -.07, -.07), (.24, .07, .08), .0045)
    S.tube([(-.25, 0, -.012, .008), (-.17, 0, -.004, .022), (-.06, 0, .0, .022)], .008, "abdomen")
    S.tube([(-.05, 0, .002, .026), (.03, 0, .008, .036), (.10, 0, .008, .026)], .012, "thorax")
    S.oeuf((.140, 0, .006), (.020, .022, .020), .008, "tete")
    P = S.maillage(1, 1)
    nuit = bord.sum() > c.sum() * .75 or c.sum() < .70 and not queue
    cc = c * .9 if nuit else np.array([.03, .026, .024])
    k = np.tile(cc, (len(P.V), 1)) * (.8 + .4 * (np.sin(P.V[:, 0] * 190) > 0)[:, None])
    M.plan(P.V, P.F, k, 0)
    pelage(M, P, np.minimum(k * 1.6 + .02, 1), np.tile(A3(-1, 0, .3), (len(k), 1)), np.where(P.est("abdomen"), .020, .042), 5000, .035, .35, .25)
    P1 = [(.095, .02), (.18, .14), (.29, .33), (.345, .47), (.315, .535), (.21, .52), (.10, .47), (.01, .41), (-.03, .27), (.01, .10)]
    P2 = [(.03, .02), (.00, .22), (-.03, .36), (-.12, .42), (-.22, .40), (-.30, .33)] + ([(-.40, .315), (-.50, .33), (-.53, .295), (-.41, .255)] if queue else [(-.345, .25)]) + [(-.33, .17), (-.24, .06)]
    clair = bord.sum() < .3
    for s in (1, -1):
        for w_, (Q, dz) in enumerate(((P1, .010), (P2, .0))):
            Q = np.array(Q)
            n, m = 96, 16
            O = courbe(np.vstack([Q, Q[:1]]), n + 1)[:n]
            O = O + unite(O - O.mean(0)) * (.004 * np.sin(np.arange(n) * 2 * math.pi * 9 / n * 1.0))[:, None]
            o = np.array(Q[0]) * [1, 1] + [(-.02), .0]
            ang = np.arange(n) / n
            nv = np.abs(((ang * 13 + .25) % 1) - .5) * 2            # 1 sur une nervure
            V, C = [], []
            for j in range(m):
                f = (j / (m - 1)) ** .8
                q = o + (O - o) * f
                y = q[:, 1]
                z = y * math.sin(ouvert) + dz + .035 * np.sin(y * 5) * f + .010 * nv * f
                V.append(np.stack([q[:, 0], s * (y * math.cos(ouvert) + .012), z], 1))
                g = np.tile(c, (n, 1)) * (.82 + .25 * f)
                g = g * (1 + .12 * np.sin(np.arange(n) * 1.7 + j)[:, None] * .5)
                vis = rampe(nv, .84, .97) * (.85 if clair else .25)
                g = mele(g, bord, vis)
                if queue and clair:                                  # rayures du porte-queue
                    g = mele(g, bord, rampe(np.sin((q[:, 1] - .55 * q[:, 0]) * 46), .55, .8) * (w_ == 0) * (f < .85))
                g = mele(g, bord, np.full(n, float(rampe(f, .80, .86))) * (np.hypot(*(O - o).T) > .12))
                if clair:
                    g = mele(g, (.80, .76, .66), (nv < .35) * float(.88 < f < .95) * (np.hypot(*(O - o).T) > .2))
                if queue and w_ == 1 and clair:
                    g = mele(g, (.06, .16, .45), (nv < .55) * float(.70 < f < .82) * (q[:, 0] < -.12))
                    g = mele(g, (.60, .14, .03), np.exp(-((q - [-.27, .10]) ** 2).sum(1) / .0012))
                if not clair and taille > .06:                       # ocelles (papillon lune)
                    e = np.linalg.norm(q - ([.13, .33] if w_ == 0 else [-.12, .22]), axis=1)
                    g = mele(mele(g, (.35, .10, .16), rampe(-e, -.036, -.030)), (.75, .70, .42), rampe(-e, -.024, -.018))
                C.append(g)
            V, C = np.concatenate(V), np.clip(np.concatenate(C), 0, 1)
            M.plan(V, [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(m - 1) for i in range(n)], C, 0)
        oeil(M, (.150, s * .017, .010), .0115, (.05, .035, .03), (.3, s, .1), .2)
        A = courbe([(.155, s * .008, .020), (.23, s * .055, .055), (.315, s * .115, .070)], 9)
        M.fil(A, [.0026] * 6 + [.0032, .0060, .0035], NOIR, 1, 5)
        if nuit:
            for q in A[1:]:
                for e in (1, -1):
                    M.fil([q, q + [-.012, e * .022, .004]], [.0013, .0006], c * .5, 0, 3)
        for j in range(3):
            patte(M, [(.09 - .045 * j, s * .018, -.015), (.10 - .06 * j, s * .065, -.018), (.10 - .08 * j, s * .085, -.065)], .0034, NOIR)
    M.fil([(.158 + .012 * math.cos(t), 0, -.012 + .012 * math.sin(t)) for t in np.linspace(1.5, 9, 14)], np.linspace(.003, .0015, 14), NOIR, 1, 4)
    return _fini(M, "papillon", taille, (.05, 0, .10))


def insecte_criquet():
    """Criquet « lubber » : jaune taché de noir, tête haute au front vertical, corselet en selle, élytres courts, cuisses à chevrons."""
    M = neuf(31)
    S = Sculpture((-.62, -.15, -.19), (.52, .15, .20), .0062)
    x = np.linspace(.10, -.54, 10)
    for i, (a, b) in enumerate(zip(x[:-1], x[1:])):
        k = .082 - .0058 * i
        zz = -.004 * i + .0012 * i * i
        S.tube([(a, 0, zz, k * .84, k * 1.02), ((a + b) / 2, 0, zz, k * .90, k * 1.10), (b, 0, zz, k * .74, k * .92)], .003, "abdomen")
    S.tube([(-.555, 0, .040, .026, .020), (-.600, 0, .052, .008, .008)], .012, "abdomen")
    S.tube([(.06, 0, .020, .080, .112), (.17, 0, .026, .092, .120), (.27, 0, .020, .080, .108)], .006, "corselet")       # selle
    S.oeuf((.10, 0, .10), (.075, .030, .040), .03, "corselet")
    S.tube([(.09, 0, -.075, .070, .040), (.27, 0, -.080, .056, .036)], .03, "corselet")
    S.tube([(.325, 0, .075, .056, .040), (.365, 0, .045, .062, .046), (.378, 0, -.020, .050, .038), (.366, 0, -.085, .036, .032)], .010, "tete")
    S.oeuf((.358, .038, -.040), (.034, .016, .050), .014, "tete", True, (0, 0, 1), haut=(0, 1, 0))
    S.oeuf((.375, 0, -.122), (.026, .030, .020), .008, "bouche")
    S.oeuf((.352, .026, -.118), (.022, .016, .024), .006, "bouche", True)
    S.tube([(.395, .013, .060, .0040), (.412, .015, .0, .0040), (.405, .020, -.075, .0035)], .008, "x", True, creuse=True)
    P = S.maillage(1, 1)
    d, h = cellules(P.V, 21.)
    x_, y, z = P.V.T
    te, co, ab = P.est("tete", "bouche"), P.est("corselet"), P.est("abdomen")
    k = np.tile(A3(.60, .37, .045), (len(x_), 1)) * (1 + .22 * bruit(P.V, 9)[:, None])
    k = mele(k, (.62, .44, .12), te * .6)
    n = rampe(d, .06, .15)
    k = mele(k, NOIR, np.maximum((h > .66) * n * co * .95, (h > .80) * n * te * .9))
    k = mele(k, NOIR, ab * np.maximum(rampe(np.cos((x_ - .10) / .0711 * 2 * math.pi), .45, .80), rampe(-np.abs(z - .035 - .1 * bruit(P.V, 14)), -.020, -.012) * .8))
    k = mele(k, (.62, .10, .03), np.exp(-(z - .135) ** 2 / .0003) * co * .85)
    k = mele(k, (.10, .05, .03), P.est("bouche") * .75)
    cou = np.exp(-((x_ - .300 + .10 * np.abs(z)) / .0075) ** 2)
    k = mele(k, (.10, .045, .015), cou * .9)
    P.bosse(-.0085 * cou + .0016 * rampe(cellules(P.V, 80.)[0], 0, .3) * co - .004 * co * sum(np.exp(-((x_ - a) / .0045) ** 2) for a in (.115, .165)) * (z > -.02))
    M.plan(P.V, P.F, np.clip(k, 0, 1), 1)
    J = A3(.60, .37, .045)
    for s in (1, -1):
        oeil(M, (.352, s * .050, .070), .0265, (.24, .085, .03), (.25, s, .15), .16)
        M.boule((.404, s * .018, .070), .0045, (.5, .4, .2))
        M.fil(courbe([(.402, s * .020, .048), (.50, s * .070, .125), (.63, s * .140, .130)], 40), [.0068 if i % 2 else .0052 for i in range(40)], np.repeat([A3(.12, .05, .02) if i % 8 < 6 else A3(.45, .22, .05) for i in range(40)], 6, 0), 1, 6)
        for a in (.0, .018):
            M.fil(courbe([(.375 - a, s * .026, -.122), (.395 - a, s * .040, -.140), (.400 - a, s * .034, -.165)], 7), [.0055, .0065, .005, .0062, .005, .006, .003], (.40, .22, .05), 1, 6)
        f, T = np.linspace(0, 1, 26), np.linspace(0, 1, 10)                       # élytre court, bord arrondi, réseau de nervures
        A = np.array([[(.115 - .40 * q, s * (.012 + (.086 - .012 * q) * math.sin(t * 1.45)), .130 - .135 * (1 - math.cos(t * 1.45)) * math.sqrt(max(1 - max(0, q - .62) ** 2 / .150, .01)) - .050 * q) for t in T] for q in f])
        e, g = cellules(A.reshape(-1, 3), 38.)
        nappe(M, A, mele(mele(np.tile(A3(.50, .25, .06), (len(e), 1)), (.66, .42, .14), rampe(e, .0, .12) * -1 + 1), NOIR, (g > .62) * rampe(e, .05, .18)).reshape(26, 10, 3), 1)
        for t in (0, 3, 6, 9):
            M.fil(A[::3, t] + [0, s * .001, .001], [.0022] * len(A[::3]), (.55, .34, .10), 1, 4)
        F = courbe([(.035, s * .070, -.045), (-.09, s * .118, .085), (-.33, s * .140, .220)], 40)              # cuisse aplatie, chevrons
        w = np.interp(np.linspace(0, 1, 40), [0, .10, .30, .62, .86, .94, 1], [.020, .040, .056, .038, .018, .023, .014])
        e_ = unite(np.gradient(F, axis=0))
        hv = unite(np.cross(e_, (0, s, .15)))
        ep = np.cross(hv, e_)
        an = np.linspace(0, 2 * math.pi, 24, endpoint=False)
        V = np.concatenate([c + r * (math.cos(0) * np.cos(an)[:, None] * u_ + .62 * np.sin(an)[:, None] * v_) for c, r, u_, v_ in zip(F, w, hv, ep)])
        ca = np.tile(np.cos(an), 40)
        q = np.repeat(np.arange(40), 24)
        C = mele(np.tile(J, (len(V), 1)), NOIR, np.maximum(rampe(np.sin(q * 1.05 + np.abs(ca) * 3.2), .62, .80) * (np.abs(ca) < .80) * .85, (q > 35) * .9))
        V += np.repeat(ep, 24, 0) * (.0025 * np.sin(q * 1.05 + np.abs(ca) * 3.2) * (np.abs(ca) < .8))[:, None] * np.sign(np.sin(np.tile(an, 40)))[:, None]
        M.plan(V, [(i * 24 + j_, i * 24 + (j_ + 1) % 24, (i + 1) * 24 + (j_ + 1) % 24, (i + 1) * 24 + j_) for i in range(39) for j_ in range(24)], C, 1)
        G, D, T_ = A3(-.33, s * .140, .220), A3(-.30, s * .158, .02), A3(-.245, s * .162, -.165)
        M.fil(courbe([G, D, T_], 14), np.interp(np.linspace(0, 1, 14), [0, .08, .5, 1], [.014, .017, .0125, .013]), (.46, .075, .025), 1, 9)
        for q_ in np.linspace(.25, .95, 10):
            o = courbe([G, D, T_], 41)[int(q_ * 40)]
            for u_ in (-1, 1):
                M.fil([o, o + [-.030, u_ * .014, -.010]], [.0042, .0006], (.05, .02, .01), 1, 4)
        M.fil(courbe([T_, T_ + [.045, s * .004, -.010], T_ + [.100, s * .010, -.012]], 9), [.011, .008, .010, .008, .010, .008, .009, .007, .005], (.42, .09, .03), 1, 7)
        for x0, dx in ((.245, .060), (.125, -.035)):
            B_ = [A3(x0, s * .060, -.090), A3(x0 + dx * .7, s * .155, -.030), A3(x0 + dx * 1.5, s * .205, -.150), A3(x0 + dx * 1.5 + .055, s * .215, -.176)]
            patte(M, B_, .0125, (.50, .28, .05), 5)
            M.boule(B_[1], .0105, NOIR), M.boule(B_[2], .008, NOIR)
    return _fini(M, "criquet", .070, (.33, 0, .0))


def _repli(P, r, c, cotes=10, n=None):
    """Fil souple : courbe passant par P, rayons interpolés."""
    n = n or 6 * len(P)
    return courbe(P, n), np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(r)), r), c, 1, cotes


def mante():
    """Mante : tête triangulaire, long corselet dressé, pattes ravisseuses dentées, ailes en feuille sur l'abdomen."""
    M, v = neuf(71), A3(.13, .30, .045)
    S = Sculpture((-.60, -.12, .02), (.42, .12, .66), .0070)
    x = np.linspace(-.02, -.50, 8)
    for i, (a, b) in enumerate(zip(x[:-1], x[1:])):
        k = .052 * math.sin(math.pi * (.30 + .60 * i / 7))
        S.tube([(a, 0, .240 + .03 * a, k), ((a + b) / 2, 0, .236 + .03 * a, k * 1.12), (b, 0, .240 + .03 * b, k * .92)], .004, "abdomen")
    S.tube([(.0, 0, .245, .036), (.06, 0, .285, .026), (.15, 0, .360, .0155), (.235, 0, .440, .030, .020), (.275, 0, .485, .020)], .015, "corselet")
    S.oeuf((.300, 0, .515), (.026, .054, .030), .012, "tete", haut=(0, 0, 1))
    S.tube([(.305, 0, .505, .030, .020), (.330, 0, .462, .010, .010)], .015, "tete")
    P = S.maillage(1, 1)
    k = np.tile(v, (len(P.V), 1)) * (1 + .25 * bruit(P.V, 10)[:, None])
    k = mele(k, (.36, .42, .14), rampe(-P.N[:, 2], .1, .7) * .5)
    M.plan(P.V, P.F, k, 1)
    for s in (1, -1):
        oeil(M, (.302, s * .058, .528), .0235, (.30, .42, .12), (.4, s, .2), .14)
        M.fil(*_repli([(.318, s * .012, .540), (.40, s * .05, .62), (.52, s * .11, .64)], [.0032, .0022, .001], (.20, .30, .06), 5))
        f, T = np.linspace(0, 1, 24), np.linspace(0, 1, 9)                         # aile couchée
        A = np.array([[(.03 - .60 * q, s * (.004 + .070 * math.sin(math.pi * min(1, .20 + .72 * q)) * math.sin(t * 1.5) * math.sqrt(max(1 - max(0, q - .80) ** 2 / .0405, .004))), .300 - .060 * t * t * math.sqrt(max(1 - max(0, q - .80) ** 2 / .0405, .004)) - .055 * q + .002 * math.sin(t * 30)) for t in T] for q in f])
        nappe(M, A, np.array([[v * (1.15 - .25 * t) * (1.2 if j % 2 else .92) for j, t in enumerate(T)] for q in f]), 0)
        for j in (1, 3, 5, 8):
            M.fil(A[::4, j] + [0, 0, .0015], [.0022] * 6, v * 1.5, 0, 4)
        C, F, G, H = A3(.225, s * .022, .425), A3(.300, s * .040, .330), A3(.425, s * .045, .455), A3(.348, s * .040, .418)
        M.fil(*_repli([C, (C + F) / 2 + [0, s * .006, 0], F], [.012, .0135, .010], v, 9))
        M.fil(*_repli([F, F * .55 + G * .45 + [.006, 0, -.010], G], [.0115, .0215, .010], v * 1.1, 10, 14))
        M.boule(F, .0115, v), M.boule(G, .0105, v)
        M.fil(*_repli([G, (G + H) / 2 + [.010, 0, -.002], H, H + [-.020, 0, -.014]], [.0095, .0085, .006, .001], v, 8, 12))
        for q in np.linspace(.18, .88, 9):
            o = F + (G - F) * q
            M.fil([o + [-.004, 0, .010], o + [-.020, 0, .030]], [.0032, .0004], (.10, .06, .02), 1, 4)
            o = G + (H - G) * q
            M.fil([o + [-.002, 0, -.004], o + [-.016, 0, -.014]], [.0024, .0003], (.10, .06, .02), 1, 4)
        for x0, dx in ((.03, .07), (-.03, -.13)):
            patte(M, [(x0, s * .022, .235), (x0 + dx * .8, s * .175, .310), (x0 + dx * 1.7, s * .250, .030), (x0 + dx * 1.7 + .05, s * .270, .004)], .0082, v, 0)
    return _fini(M, "mante", .100, (.27, 0, .47))


def phasme():
    """Phasme : brindille à noeuds, écorce, pattes en fil."""
    M, c = neuf(72), A3(.17, .105, .050)
    n = 90
    f = np.linspace(0, 1, n)
    P = np.stack([-.52 + 1.0 * f, .006 * np.sin(f * 9), .150 + .055 * f + .004 * np.sin(f * 21)], 1)
    nd = np.exp(-((f * 9 % 1 - .5) / .10) ** 2)
    r = np.interp(f, [0, .08, .5, .60, .92, .97, 1], [.006, .015, .018, .0165, .0125, .016, .007]) * (1 + .32 * nd)
    col = np.repeat(c * (1 + .5 * M.r.uniform(-.5, .5, (n, 1)) - .35 * nd[:, None]), 12, 0) * M.r.uniform(.8, 1.2, (n * 12, 1))
    M.fil(P, r, np.clip(col, 0, 1), 0, 12)
    for s in (1, -1):
        M.boule(P[89], .0070, c * .8, 0)
        oeil(M, P[86] + [0, s * .012, .005], .0055, (.10, .07, .03), (.3, s, .2), .3)
        M.fil(*_repli([P[89], P[89] + [.20, s * .05, .07], P[89] + [.42, s * .14, .06]], [.0034, .0024, .0010], c * .8, 5))
        for x0, dx in ((80, .24), (54, .08), (44, -.20)):
            o = P[x0]
            patte(M, [o, o + [dx * .55, s * .17, .10], o + [dx * 1.15, s * .30, -o[2] + .012], o + [dx * 1.15 + .035, s * .315, -o[2] + .003]], .0068, c * 1.1, 0, 0)
            M.boule(o + [dx * .55, s * .17, .10], .0066, c * .7, 0)
    return _fini(M, "phasme", .100, (.38, 0, .20))


def sauterelle():
    """Sauterelle-feuille : ailes vertes nervurées comme une feuille, longues pattes arrière, antennes démesurées."""
    M, v = neuf(73), A3(.12, .33, .045)
    S = Sculpture((-.40, -.12, .02), (.40, .12, .36), .0065)
    S.tube([(-.34, 0, .165, .030), (-.15, 0, .175, .062, .066), (.06, 0, .190, .070, .078), (.17, 0, .205, .060, .068)], .03, "corps")
    S.tube([(.12, 0, .235, .062, .045), (.24, 0, .230, .056, .056)], .010, "corselet")
    S.tube([(.275, 0, .250, .044, .036), (.300, 0, .205, .042, .036), (.290, 0, .155, .026, .024)], .010, "tete")
    P = S.maillage(1, 1)
    k = np.tile(v, (len(P.V), 1)) * (1 + .2 * bruit(P.V, 10)[:, None])
    M.plan(P.V, P.F, mele(k, (.42, .50, .16), rampe(-P.V[:, 2], -.17, -.12) * .7), 1)
    for s in (1, -1):
        oeil(M, (.292, s * .041, .252), .0165, (.45, .30, .08), (.3, s, .1), .2)
        M.fil(*_repli([(.312, s * .012, .262), (.55, s * .10, .46), (.95, s * .28, .50), (1.25, s * .42, .36)], [.0040, .0028, .0018, .0007], (.22, .30, .07), 5))
        f, T = np.linspace(0, 1, 40), np.linspace(0, 1, 17)
        h = np.interp(f, [0, .12, .45, .8, .95, 1], [.055, .120, .160, .110, .050, .008])
        A = np.array([[(.20 - .92 * q, s * (.010 + .085 * math.sin(t * 2.2) * (1 - .5 * q)), .285 + .040 * math.sin(q * 3) - .02 * q - 1.15 * hh * t) for t in T] for q, hh in zip(f, h)])
        qq, tt = np.meshgrid(f, T, indexing="ij")
        nv = np.maximum(np.exp(-((tt - .30 - .10 * np.sin(qq * 3)) / .035) ** 2), np.exp(-((((qq * 9 + np.abs(tt - .33) * 2.4) % 1) - .5) / .10) ** 2) * .75)
        A[:, :, 1] += s * .0035 * nv
        C = v[None, None] * (1 + .25 * bruit(A.reshape(-1, 3), 8).reshape(40, 17, 1)) * (1 + .8 * nv[..., None])
        nappe(M, A, C, 0)
        F, G, H = A3(.0, s * .065, .170), A3(-.44, s * .20, .440), A3(-.62, s * .235, .020)
        M.fil(*_repli([F, F * .68 + G * .32, G], [.016, .027, .0085], v * 1.05, 10, 18))
        M.fil(*_repli([G, (G + H) / 2, H], [.0095, .0075, .0065], v * .9, 8, 12))
        for q in np.linspace(.2, .95, 9):
            o = G + (H - G) * q
            M.fil([o, o + [-.022, 0, .006]], [.0025, .0004], (.10, .12, .03), 1, 3)
        patte(M, [H, H + [.05, s * .004, -.014], H + [.095, s * .010, -.016]], .0075, v * .9)
        for x0, dx in ((.24, .10), (.10, .0)):
            patte(M, [(x0, s * .045, .160), (x0 + dx * .6, s * .19, .220), (x0 + dx * 1.5, s * .27, .015), (x0 + dx * 1.5 + .045, s * .285, .004)], .0088, v, 4)
    return _fini(M, "sauterelle", .040, (.25, 0, .20))


def millepattes():
    """Iule : anneaux luisants emboîtés, deux paires de pattes par anneau en vague, antennes coudées."""
    M, N = neuf(74), 38
    n = N * 5
    f = np.linspace(0, 1, n)
    P = np.stack([.50 - 1.0 * f, .12 * np.sin(f * 7), np.full(n, .045)], 1)
    ph = (np.arange(n) % 5) / 4
    r = .0335 * np.interp(f, [0, .02, .06, .94, 1], [.45, .85, 1, .95, .30]) * (.93 + .09 * np.sin(ph * math.pi) + .03 * (ph > .7))
    C = np.where(ph[:, None] > .72, A3(.42, .15, .04), A3(.075, .028, .016)) * (1 + .25 * M.r.uniform(-1, 1, (n, 1)))
    M.fil(P, r, np.repeat(C, 18, 0), 1, 18)
    d = unite(np.gradient(P, axis=0))
    w = np.stack([-d[:, 1], d[:, 0], 0 * f], 1)
    for i in range(3, N):
        for j in (1, 3):
            o, k = P[i * 5 + j], i * 5 + j
            b = math.sin(k * .42)
            for s in (1, -1):
                e = w[k] * s
                a = o + e * .022 + [0, 0, -.024]
                M.fil([a, a + e * .024 + [0, 0, .002] + d[k] * .010 * b, a + e * .044 + d[k] * .024 * b + [0, 0, -.021 + .012 * max(0, b)]], [.0036, .0030, .0008], (.45, .17, .05), 1, 5)
    for s in (1, -1):
        M.boule(P[1] + [.0, s * .020, .012], .0050, NOIR)
        M.fil(*_repli([P[0] + [0, s * .012, 0], P[0] + [.035, s * .040, .010], P[0] + [.060, s * .052, -.012]], [.0040, .0048, .0040], (.20, .07, .03), 7))
        M.boule(P[0] + [.060, s * .052, -.012], .0044, (.20, .07, .03))
    M.boule(P[1] + [.002, 0, -.002], .0245, (.13, .045, .022))
    o = _fini(M, "millepattes", .100, (.44, .02, .045))
    return o


def chenille():
    """Chenille du monarque : rayures jaunes, blanches et noires, plis de chaque segment, fausses pattes, filaments."""
    M, N = neuf(75), 13
    n = N * 9
    f = np.linspace(0, 1, n)
    P = np.stack([.48 - .96 * f, 0 * f, .100 + .030 * np.sin(f * 9) * (f > .12)], 1)
    ph = (np.arange(n) % 9) / 9
    r = .082 * np.interp(f, [0, .05, .14, .85, 1], [.62, .78, .95, 1, .55]) * (1 - .10 * np.exp(-((ph - .02) / .10) ** 2) - .05 * np.exp(-((ph - .55) / .07) ** 2))
    cl = [(.80, .78, .68), (.03, .03, .03), (.03, .03, .03), (.74, .52, .03), (.74, .52, .03), (.03, .03, .03), (.03, .03, .03), (.80, .78, .68), (.80, .78, .68)]
    C = np.array([cl[i % 9] for i in range(n)])
    M.fil(P, r, np.repeat(C, 22, 0) * M.r.uniform(.92, 1.08, (n * 22, 1)), 1, 22)
    S = Sculpture((.42, -.09, .02), (.62, .09, .20), .0060)
    S.oeuf((.505, 0, .108), (.050, .056, .060), .01, "tete")
    T = S.maillage(1, 1)
    M.plan(T.V, T.F, np.where((np.abs(np.sin(np.arctan2(np.abs(T.V[:, 1]), T.V[:, 2] - .06) * 4.5)) > .55)[:, None], A3(.74, .62, .12), A3(*NOIR)), 1)
    for s in (1, -1):
        for i, x in enumerate((4, 13, 22)):
            o = P[x] + [0, s * .045, -.055]
            patte(M, [o, o + [.012, s * .018, -.024], o + [.022, s * .010, -.050]], .012, NOIR)
        for x in (50, 59, 68, 77, 108):
            o = P[x] + [0, s * .040, 0]
            M.fil([(o[0], o[1], o[2] - .040), (o[0], o[1] + s * .006, .028), (o[0], o[1] + s * .006, .004)], [.026, .021, .025], np.repeat([A3(.03, .03, .03), A3(.03, .03, .03), A3(.70, .66, .52)], 10, 0), 1, 10)
        M.fil(*_repli([P[11] + [0, s * .026, .060], P[11] + [.04, s * .055, .135], P[11] + [.12, s * .080, .185]], [.0085, .0055, .0015], NOIR, 7))
        M.fil(*_repli([P[104] + [0, s * .030, .065], P[104] + [-.03, s * .055, .110], P[104] + [-.08, s * .070, .125]], [.0070, .0050, .0015], NOIR, 7))
        for j in range(5):
            M.boule((.535 - .006 * j, s * (.030 + .006 * j), .082 + .006 * j), .0045, NOIR)
    return _fini(M, "chenille", .052, (.44, 0, .10))


def hymenoptere(quoi):
    """Fourmi de feu ou guêpe poliste : tête, thorax, taille étranglée, abdomen annelé."""
    fo = quoi == "fourmi"
    M = neuf(76 + (not fo))
    c, d = (A3(.23, .050, .014), A3(.085, .020, .010)) if fo else (A3(.17, .040, .014), A3(.62, .38, .03))
    S = Sculpture((-.62, -.17, .02), (.56, .17, .50), .0064)
    if fo:
        S.oeuf((.390, 0, .245), (.112, .098, .080), .015, "tete", axe=(1, 0, -.35))
        S.oeuf((.180, 0, .250), (.085, .054, .058), .02, "thorax")
        S.oeuf((.055, 0, .225), (.075, .042, .046), .025, "thorax")
        S.oeuf((-.050, 0, .225), (.026, .030, .046), .012, "taille"), S.oeuf((-.112, 0, .220), (.026, .034, .036), .010, "taille")
        for i in range(4):
            q = i / 4
            S.oeuf((-.205 - .072 * i, 0, .230 - .014 * i), (.072, .112 * math.sqrt(1 - (q - .15) ** 2 * 1.25), .100 * math.sqrt(1 - (q - .15) ** 2 * 1.25)), .004, "abdomen")
    else:
        S.oeuf((.330, 0, .300), (.048, .098, .082), .012, "tete", axe=(1, 0, -.15))
        S.oeuf((.160, 0, .315), (.125, .088, .100), .015, "thorax")
        S.oeuf((.045, 0, .285), (.055, .064, .064), .02, "thorax")
        S.tube([(.0, 0, .270, .020), (-.055, 0, .262, .016), (-.10, 0, .262, .040)], .015, "taille")
        for i in range(6):
            k = (.052, .094, .102, .088, .062, .030)[i]
            S.tube([(-.095 - .075 * i, 0, .262 - .010 * i, k * .90), (-.150 - .075 * i, 0, .256 - .010 * i, k), (-.178 - .070 * i, 0, .252 - .010 * i, k * .90)], .004, "abdomen")
    P = S.maillage(1, 1)
    x, y, z = P.V.T
    k = np.tile(c, (len(x), 1)) * (1 + .2 * bruit(P.V, 9)[:, None])
    ab = P.est("abdomen")
    if fo:
        k = mele(k, d, ab * (.55 + .45 * rampe(np.sin((x + .16) / .072 * 2 * math.pi), .2, .7)))
    else:
        k = mele(k, d, np.maximum(ab * rampe(np.cos((x + .150) / .075 * 2 * math.pi), .0, .35), P.est("thorax") * np.maximum(rampe(-np.abs(np.abs(y) - .040), -.014, -.008) * (z > .33), rampe(-np.abs(x - .055), -.014, -.008))))
        k = mele(k, d, P.est("tete") * (x > .345) * .8)
    M.plan(P.V, P.F, np.clip(k, 0, 1), 1)
    pelage(M, P, np.minimum(k * 2.2 + .04, 1), np.tile(A3(-.6, 0, .8), (len(x), 1)), np.full(len(x), .042 if fo else .018), 700 if fo else 2600, .035, .8, .5)
    for s in (1, -1):
        oeil(M, (.405, s * .082, .270) if fo else (.335, s * .070, .315), .0185 if fo else .042, (.02, .015, .012) if fo else (.05, .03, .02), (.3, s, .1), .2)
        t = A3(.470, 0, .215) if fo else A3(.365, 0, .230)
        M.fil(*_repli([t + [-.03, s * .040, .0], t + [.035, s * .038, -.015], t + [.055, s * .008, -.030]], [.016, .014, .003], c * .6, 7))
        A = [A3(.455, s * .030, .270), A3(.520, s * .150, .370), A3(.640, s * .135, .285)] if fo else [A3(.370, s * .024, .325), A3(.430, s * .075, .400), A3(.610, s * .180, .370)]
        M.fil([A[0], (A[0] + A[1]) / 2, A[1]], [.0105, .0085, .0095], c * .8, 1, 7)
        M.boule(A[1], .0100, c * .8), M.boule(A[2], .006 if fo else .004, c * .8 if fo else d)
        M.fil(courbe([A[1], (A[1] + A[2]) / 2 + [.01, 0, .01], A[2]], 11), [.008, .0095, .008, .0095, .008, .0095, .0085, .010, .012 if fo else .009, .015 if fo else .009, .006], c * .8 if fo else d, 1, 7)
        for j, (x0, dx) in enumerate(((.215, .12), (.150, .01), (.085, -.14))):
            z0 = .200 if fo else .235
            L_ = 1. if fo else 1.12
            patte(M, [(x0, s * .035, z0), (x0 + dx * .3, s * .075, z0 - .040), (x0 + dx * 1.0, s * .235 * L_, z0 + .115), (x0 + dx * 2.0, s * .360 * L_, .075), (x0 + dx * 2.4, s * .420 * L_, .004)], .0165 if fo else .0170, c if fo else (d if j < 2 else d * .9), 2)
        if not fo:
            aile_nervures(M, (.130, s * .070, .395), (-.95, s * .30, .02), (-.35, -s * .90, .0), .66, .130, (.42, .27, .11), (.12, .05, .02), .0040, 5, 8)
            aile_nervures(M, (.090, s * .070, .385), (-.95, s * .22, -.03), (-.30, -s * .92, .0), .46, .095, (.42, .27, .11), (.12, .05, .02), .0036, 4, 5, stigma=False)
    return _fini(M, quoi, .0050 if fo else .022, (.25, 0, .27))


def ephemere():
    """Éphémère : ailes dressées en triangle, abdomen arqué, deux longs cerques."""
    M, c = neuf(78), A3(.52, .42, .26)
    n = 11 * 5
    f = np.linspace(0, 1, n)
    P = np.stack([.10 - .62 * f, 0 * f, .250 + .030 * np.sin(f * 2) + .20 * f ** 2.2], 1)
    ph = (np.arange(n) % 5) / 5
    r = np.interp(f, [0, .10, .22, .9, 1], [.045, .062, .042, .024, .012]) * (1 - .10 * (ph < .15))
    M.fil(P, r, np.repeat(c * np.where((ph > .65)[:, None], .45, 1.), 12, 0), 1, 12)
    S = Sculpture((.0, -.10, .14), (.24, .10, .36), .0065)
    S.oeuf((.075, 0, .262), (.075, .054, .062), .02, "thorax"), S.oeuf((.165, 0, .262), (.034, .040, .036), .012, "tete")
    T = S.maillage(1, 1)
    M.plan(T.V, T.F, np.tile(c * .75, (len(T.V), 1)), 1)
    for s in (1, -1):
        oeil(M, (.172, s * .036, .278), .030, (.32, .13, .05), (.3, s, .4), .1)
        M.fil(*_repli([(.195, s * .012, .270), (.245, s * .030, .300)], [.004, .001], c * .6, 5))
        aile_nervures(M, (.100, s * .030, .310), (-.12, s * .30, .95), (-1, 0, -.10), .78, .40, (.72, .70, .58), (.28, .20, .10), .0034, 9, 26, (.10, .50, .82, 1., .98, .70, .16), stigma=False)
        aile_nervures(M, (.020, s * .030, .310), (-.45, s * .30, .80), (-1, 0, -.35), .30, .18, (.72, .70, .58), (.28, .20, .10), .0028, 5, 6, (.2, .6, .9, 1., .9, .6, .2), stigma=False)
        M.fil(*_repli([P[-1], P[-1] + [-.45, s * .12, .28], P[-1] + [-1.10, s * .34, .40]], [.0056, .0032, .0010], c * .7, 5, 16))
        patte(M, [(.110, s * .030, .215), (.230, s * .080, .270), (.400, s * .090, .330), (.470, s * .092, .335)], .0088, c * .8)
        for x0, dx in ((.07, .03), (.03, -.10)):
            patte(M, [(x0, s * .035, .210), (x0 + dx, s * .160, .260), (x0 + dx * 1.8, s * .235, .030), (x0 + dx * 2.1, s * .255, .004)], .0082, c * .8)
    return _fini(M, "ephemere", .0190, (.09, 0, .30))


def moustique():
    """Moustique tigré : thorax bossu, trompe, pattes interminables annelées de blanc."""
    M, c = neuf(79), A3(.030, .024, .022)
    S = Sculpture((-.12, -.12, -.10), (.40, .12, .22), .0060)
    S.oeuf((.10, 0, .055), (.105, .072, .092), .02, "thorax", axe=(1, 0, -.3))
    S.oeuf((.255, 0, .0), (.046, .046, .046), .010, "tete")
    P = S.maillage(1, 1)
    k = mele(np.tile(c, (len(P.V), 1)), (.78, .76, .70), rampe(-np.abs(P.V[:, 1]), -.011, -.006) * (P.N[:, 2] > .1))
    M.plan(P.V, P.F, k, 1)
    pelage(M, P, k * 1.5 + .02, np.tile(A3(-.6, 0, .7), (len(k), 1)), np.full(len(k), .030), 900, .04, .6, .3)
    n = 8 * 5
    f = np.linspace(0, 1, n)
    A = np.stack([.02 - .52 * f, 0 * f, .030 - .13 * f - .06 * f * f], 1)
    ph = (np.arange(n) % 5) / 5
    M.fil(A, np.interp(f, [0, .2, .7, 1], [.034, .046, .046, .018]) * (1 - .10 * (ph < .2)), np.repeat(np.where((ph < .30)[:, None], A3(.75, .73, .66), c), 12, 0), 1, 12)
    M.fil(*_repli([(.285, 0, -.018), (.40, 0, -.105), (.52, 0, -.20)], [.0095, .0075, .0050], c, 7))
    for s in (1, -1):
        oeil(M, (.262, s * .026, .008), .032, (.05, .10, .07), (.4, s, .2), .1)
        B = courbe([(.285, s * .014, .018), (.36, s * .06, .055), (.44, s * .12, .050)], 9)
        M.fil(B, np.linspace(.0050, .0018, 9), c, 1, 5)
        for q in B[1:]:
            for e in ((0, 1, .3), (0, -1, .3), (0, 0, 1.2)):
                M.fil([q, q + np.array(e) * .035 + [.012, 0, 0]], [.0012, .0004], c, 0, 3)
        aile_nervures(M, (.10, s * .050, .125), (-.86, s * .50, .06), (-.50, -s * .86, 0), .58, .120, (.55, .55, .54), (.05, .04, .035), .0030, 6, 6, (.2, .55, .85, 1., .95, .7, .2), stigma=False)
        for x0, dx, up in ((.17, .30, .0), (.10, -.08, .0), (.04, -.36, .16)):
            Q = [A3(x0, s * .040, -.030), A3(x0 + dx * .6, s * .260, .130 + up), A3(x0 + dx * 1.3, s * .420, -.220 + up), A3(x0 + dx * 1.75, s * .520, -.420 + 1.6 * up)]
            for i, (a, b) in enumerate(zip(Q[:-1], Q[1:])):
                m = 14
                R = np.linspace(.0095 - .0020 * i, .0080 - .0022 * i, m)
                t = np.linspace(0, 1, m)
                M.fil(a + (b - a) * t[:, None] + np.outer(np.sin(t * math.pi) * .010, (0, 0, 1)), R, np.repeat(np.where((((t * (1 if i < 2 else 3)) % 1) < .16)[:, None], A3(.78, .76, .70), c), 6, 0), 1, 6)
    return _fini(M, "moustique", .0075, (.17, 0, .02))


def gerris():
    """Gerris : corps en navette argenté dessous, quatre longues pattes posées sur l'eau (z = 0), deux courtes devant."""
    M, c = neuf(80), A3(.055, .038, .026)
    S = Sculpture((-.40, -.08, .10), (.42, .08, .34), .0058)
    S.tube([(-.36, 0, .215, .014), (-.18, 0, .215, .046, .038), (.06, 0, .220, .058, .046), (.22, 0, .222, .044, .040), (.29, 0, .222, .030, .030)], .02, "corps")
    S.oeuf((.330, 0, .222), (.045, .034, .032), .010, "tete")
    P = S.maillage(1, 1)
    k = mele(np.tile(c, (len(P.V), 1)) * (1 + .3 * bruit(P.V, 14)[:, None]), (.52, .52, .50), rampe(-P.N[:, 2], .0, .5))
    k = mele(k, (.35, .24, .10), rampe(-np.abs(np.abs(P.V[:, 1]) - .040), -.008, -.004) * (P.N[:, 2] > 0) * .7)
    M.plan(P.V, P.F, k, 1)
    pelage(M, P, k * 1.6 + .02, np.tile(A3(-1, 0, .1), (len(k), 1)), np.full(len(k), .016), 2400, .05, .2, .2)
    M.fil(*_repli([(.365, 0, .205), (.355, 0, .165), (.310, 0, .150)], [.0090, .0070, .002], c * .6, 6))
    for s in (1, -1):
        oeil(M, (.335, s * .031, .232), .0175, (.05, .03, .02), (.3, s, .1), .2)
        M.fil(*_repli([(.365, s * .014, .235), (.45, s * .055, .285), (.54, s * .080, .255)], [.0058, .0050, .0036], c, 6))
        patte(M, [(.24, s * .034, .190), (.36, s * .100, .175), (.46, s * .085, .040), (.50, s * .090, .004)], .0098, c)
        for a, l in ((1.35, 1.0), (2.45, .95)):
            e = A3(math.cos(a), s * math.sin(a), 0)
            o = A3(.02 if a < 2 else -.06, s * .045, .200)
            M.fil(*_repli([o, o + e * l * .30 + [0, 0, .090], o + e * l * .52 + [0, 0, .060]], [.0105, .0090, .0075], c, 7))
            M.fil(*_repli([o + e * l * .52 + [0, 0, .060], o + e * l * .82 + [0, 0, -.120], o + e * l * 1.02 + [0, 0, -.196], o + e * l * 1.16 + [0, 0, -.197]], [.0075, .0060, .0050, .0025], c, 6))
    return _fini(M, "gerris", .0165, (.22, 0, .20))


def araignee(rng, toile=True):
    """Néphile dorée au centre de sa toile (plan xz, bête du côté y < 0) : abdomen allongé ponctué, pattes à manchons de poils."""
    M = neuf(81)
    fil, n, m = (.78, .66, .30), 34, 34
    R = [.38 * rng.uniform(.85, 1.25) for _ in range(n)]
    A = [6.283 * k / n + rng.gauss(0, .03) for k in range(n)]
    D = np.array([[math.cos(a), 0, math.sin(a)] for a in A])
    for d, r in zip(D, R) if toile else ():
        M.fil([(0, 0, 0), d * r * 1.5], [.00035, .00035], fil, 1, 3)
    for k in range(2, m) if toile else ():
        for i in range(n):
            if rng.random() < .025:                # fils rompus
                continue
            j = (i + 1) % n
            a, b = D[i] * R[i] * (k + i / n) / m, D[j] * R[j] * (k + (i + 1) / n if j else k + 1) / m
            c = (a + b) / 2
            M.fil([a, c * .985 + [0, .0004, 0], b], [.00020] * 3, fil, 1, 3)
    u = .052
    S = Sculpture((-.17, -.32, -.62), (.17, .02, .34), .0068)
    S.tube([(0, -.135, .020, .050), (0, -.165, -.08, .098, .105), (0, -.165, -.26, .100, .105), (0, -.150, -.42, .066, .070), (0, -.135, -.50, .026)], .03, "abdomen")
    S.oeuf((0, -.120, .135), (.110, .074, .058), .008, "tete", axe=(0, 0, 1), haut=(0, -1, 0))
    S.oeuf((.024, -.120, .245), (.038, .022, .026), .008, "crochet", True, (0, 0, 1), haut=(0, -1, 0))
    P = S.maillage(1, 1)
    x, y, z = P.V.T
    k = np.tile(A3(.46, .27, .045), (len(x), 1)) * (1 + .2 * bruit(P.V, 9)[:, None])
    for a in range(6):
        for s in (1, -1):
            k = mele(k, (.80, .74, .48), rampe(-np.hypot(x - s * .045, z + .02 + .075 * a), -.020, -.013) * (y < -.16) * P.est("abdomen"))
    k = mele(k, (.70, .68, .60), P.est("tete") * rampe(cellules(P.V, 22.)[0], .05, .2) * .9)
    k = mele(k, (.05, .03, .02), P.est("crochet") * .9)
    M.plan(P.V * u, P.F, k, 1)
    P.V = P.V * u
    pelage(M, P, k * 1.2, np.tile(A3(0, -.3, -1.), (len(x), 1)), np.where(P.est("tete"), .0026, .0011), 3000, .05, .3, .2)
    J, N_ = A3(.52, .30, .04), A3(.05, .028, .015)
    for s in (1, -1):
        for a, l in ((1.22, 1.22), (.86, 1.02), (-.42, .62), (-1.12, 1.12)):
            e = A3(s * math.cos(a), 0, math.sin(a))
            o = A3(s * .050, -.120, .135)
            G = courbe([o, o + e * l * .34 + [0, -.10, 0], o + e * l * .60 + [0, -.055, 0], o + e * l * .98 + [0, .100, 0]], 40) * u
            t = np.linspace(0, 1, 40)
            sm = np.exp(-((t - .30) / .035) ** 2) + np.exp(-((t - .62) / .040) ** 2) + (t > .90)
            M.fil(G, np.interp(t, [0, .3, .6, 1], [.0175, .0145, .0115, .0050]) * u, np.repeat(mele(np.tile(J, (40, 1)), N_, sm), 8, 0), 1, 8)
            if l > .7:
                for c0 in (.30, .62):              # manchons de poils
                    for _ in range(70):
                        i = int(np.clip(M.r.normal(c0, .030), 0, .97) * 39)
                        d = unite(G[i + 1] - G[i])
                        q = unite(np.cross(d, M.r.normal(0, 1, 3)))
                        M.fil([G[i], G[i] + (q * .050 + d * .030) * u], [.0030 * u, .0006 * u], N_, 0, 3)
        M.fil(np.array([(s * .03, -.125, .235), (s * .06, -.16, .32), (s * .035, -.13, .37)]) * u, np.array([.013, .011, .008]) * u, J, 1, 6)
        for a, b in ((.018, .228), (.034, .215), (.018, .205)):
            M.boule(np.array((s * a, -.178, b)) * u, .0075 * u, NOIR)
    o = M.fini("araignee")
    o["tete"] = [0., -.008, .0]
    return o


def escargot(c=(.20, .13, .05), u=.045):
    """Ampullaire : coquille globuleuse à spire basse, bandes sombres et stries de croissance, pied charnu, longs tentacules."""
    M, c = neuf(82), np.asarray(c, float)
    n, m = 230, 40
    a = np.linspace(0, 29, n)
    g = np.exp(-.128 * a)
    t = np.linspace(0, 2 * math.pi, m, endpoint=False)
    V, C = [], []
    for ai, gi in zip(a, g):
        r_ = A3(math.cos(ai), math.sin(ai), 0)
        rr, hh = np.cos(t), np.sin(t)
        q = r_ * (gi * (.235 + .275 * rr * (1 + .06 * np.cos(2 * t))))[:, None] + A3(0, 0, 1) * (.42 - gi * .55 + gi * .345 * hh)[:, None]
        st = .0035 * gi * math.sin(ai * 34) + .0025 * gi * math.sin(ai * 91 + 1)
        V.append(q + (r_ * rr[:, None] + A3(0, 0, 1) * hh[:, None]) * st)
        b = np.maximum(rampe(np.sin(t * 7 + .5), .45, .75) * .75, .35 * (math.sin(ai * 13) > .75))
        C.append(mele(np.tile(c * (1.35 + .25 * math.sin(ai * 5)), (m, 1)), c * .22, b))
    V, C = np.concatenate(V), np.concatenate(C)
    def pose_(V):
        x, y, z = V.T
        x, y = -y, x                                       # l'ouverture regarde vers l'avant
        b = -.55
        return np.stack([x * math.cos(b) + z * math.sin(b) - .04, y - .02, -x * math.sin(b) + z * math.cos(b) + .47], 1)
    M.plan(pose_(V), [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(n - 1) for j in range(m)], np.clip(C, 0, 1), 1)
    S = Sculpture((-.62, -.30, -.004), (1.0, .30, .50), .0095)
    S.tube([(-.52, 0, .025, .050, .022), (-.25, 0, .050, .150, .045), (.15, 0, .060, .185, .055), (.48, 0, .055, .150, .050), (.64, 0, .040, .090, .034)], .03, "pied")
    S.tube([(.02, .02, .30, .15), (.25, .0, .22, .125, .115), (.50, 0, .165, .095, .085), (.70, 0, .125, .070, .060)], .06, "tete")
    S.oeuf((.745, .035, .095), (.055, .026, .030), .02, "tete", True, (1, .35, -.3))
    P = S.maillage(2, 1)
    P.bosse(.0050 * rampe(cellules(P.V, 24.)[0], 0, .35))
    q, h = cellules(P.V, 24.)
    k = np.tile(A3(.20, .165, .115), (len(P.V), 1)) * (1 + .3 * bruit(P.V, 8)[:, None])
    k = mele(k, (.07, .055, .04), (h > .6) * rampe(q, .05, .2) * .7)
    M.plan(P.V, P.F, mele(k, (.42, .36, .24), rampe(-P.V[:, 2], -.030, -.012) * .7), 1)
    for s in (1, -1):
        M.fil(*_repli([(.66, s * .055, .150), (.84, s * .20, .27), (1.06, s * .36, .24), (1.24, s * .46, .14)], [.020, .013, .008, .003], (.17, .14, .10), 9))
        M.fil(*_repli([(.76, s * .055, .080), (.88, s * .12, .065), (.98, s * .16, .030)], [.014, .009, .003], (.20, .165, .115), 8))
        M.fil([(.635, s * .068, .160), (.645, s * .095, .200)], [.021, .017], (.20, .165, .115), 1, 9)
        oeil(M, (.647, s * .099, .210), .0165, (.06, .05, .03), (.3, s, .4), .5)
    return _fini(M, "escargot", u, (.45, 0, .22))


def insecte_volant(quoi):
    """Cigale (corps trapu vert et noir, longues ailes en toit) ou abeille (corps velu, ailes à plat)."""
    cig = quoi == "cigale"
    M = neuf(32 + cig)
    S = Sculpture((-.56, -.26, -.24), (.50, .26, .26), .0088)
    n = 7 if cig else 6
    x = np.linspace(.02, -.50, n + 1)
    for i, (a, b) in enumerate(zip(x[:-1], x[1:])):
        q = i / n
        k = (.185 if cig else .160) * math.sqrt(max(1 - q ** 2.4, .03)) * (1 if i or cig else .72)
        S.tube([(a, 0, -.02 * q, k * .92), ((a + b) / 2, 0, -.02 * q, k), (b, 0, -.02 * q, k * .84)], .006, "abdomen")
    S.tube([(.03, 0, .02, .13), (.14, 0, .035, .19 if cig else .165, .175 if cig else .155), (.28, 0, .015, .16 if cig else .11, .13 if cig else .11)], .02, "thorax")
    S.oeuf((.365, 0, .0), (.055, .125, .075) if cig else (.052, .095, .098), .02, "tete")
    P = S.maillage(1, 1)
    x_, y, z = P.V.T
    if cig:
        k = np.tile(A3(.09, .16, .05), (len(x_), 1))
        k = mele(k, NOIR, np.maximum(rampe(np.sin(x_ * 42 + 2 * np.cos(y * 26)), .1, .5) * P.est("thorax"), P.est("abdomen") * .9))
        k = mele(k, (.42, .40, .30), rampe(-z, .06, .11) * .8)
    else:
        k = np.where((np.sin((x_ - .02) / .0867 * math.pi) ** 2 > .45)[:, None] & P.est("abdomen")[:, None], A3(.50, .25, .03), A3(.035, .022, .014))
    M.plan(P.V, P.F, k, 1)
    if not cig:
        pelage(M, P, np.where(P.est("thorax", "tete")[:, None], A3(.42, .27, .09), k * 1.2), np.tile(A3(-.7, 0, .5), (len(k), 1)), np.where(P.est("thorax"), .085, np.where(P.est("tete"), .045, .035)), 9000, .03, .6, .35)
    for s in (1, -1):
        oeil(M, (.375, s * (.125 if cig else .072), .020), .040 if cig else .048, (.40, .05, .025) if cig else (.04, .025, .018), (.3, s, .1), .15)
        if cig:
            aile_nervures(M, (.20, s * .135, .14), (-.95, s * .16, -.10), (-.15, s * .62, -.62), 1.10, .34, (.62, .66, .60), (.10, .18, .06), .0060, 7, 16, stigma=False)
            aile_nervures(M, (.10, s * .13, .11), (-.95, s * .20, -.16), (-.15, s * .62, -.66), .62, .26, (.62, .66, .60), (.10, .18, .06), .0050, 6, 10, stigma=False)
        else:
            aile_nervures(M, (.17, s * .10, .15), (-.62, s * .78, .16), (-.80, -s * .55, 0), .72, .21, (.60, .56, .48), (.10, .06, .03), .0050, 5, 8)
            aile_nervures(M, (.10, s * .10, .14), (-.80, s * .60, .12), (-.70, -s * .65, 0), .48, .16, (.60, .56, .48), (.10, .06, .03), .0045, 4, 5, stigma=False)
        A = courbe([(.405, s * .030, .05), (.48, s * .06, .11), (.60 if not cig else .52, s * .13, .08)], 9)
        M.fil(A, [.010 if not cig else .005] * 9, NOIR, 1, 6)
        c = (.10, .13, .05) if cig else (.045, .025, .015)
        for j in range(3):
            patte(M, [(.24 - .10 * j, s * .08, -.11), (.30 - .19 * j, s * .26, -.06), (.31 - .25 * j, s * .32, -.21), (.35 - .28 * j, s * .34, -.235)], .022 if cig else .020 + .006 * (j == 2), c, 3)
    return _fini(M, quoi, .036 if cig else .016, (.22, 0, .04))


def coleo(c, u=.008, points=None, corne=0.):
    """Coccinelle, gyrin, hanneton, dynaste : élytres séparés par une suture, corselet, tête, pattes articulées."""
    M, c = neuf(int(u * 1e4)), np.asarray(c, float)
    S = Sculpture((-.56, -.42, -.03), (.95, .42, .62), .0125)
    S.oeuf((-.10, 0, .15), (.44, .335, .30), .02, "elytre")
    S.oeuf((.24, 0, .15), (.19, .27, .20), .012, "corselet")
    S.oeuf((.42, 0, .12), (.095, .125, .095), .012, "tete")
    if corne:
        S.tube([(.44, 0, .17, .055), (.62, 0, .25, .040), (.74, 0, .42, .024), (.72, 0, .54, .010)], .03, "corne")
        S.tube([(.26, 0, .32, .06), (.44, 0, .42, .035), (.60, 0, .43, .014)], .04, "corne")
    S.tube([(-.70, 0, -.17, .9, .17), (1., 0, -.17, .9, .17)], .02, "creux", creuse=True)
    P = S.maillage(2, 1)
    x, y, z = P.V.T
    el = P.est("elytre")
    P.bosse(-.012 * np.exp(-(y / .012) ** 2) * el * (z > .1) + (0 if points else .0045) * np.sin(np.arctan2(y, z - .05) * 26) * el)
    k = np.tile(c, (len(x), 1)) * (1 + .15 * bruit(P.V, 5)[:, None])
    if points:
        for a, b in ((.17, .10), (.05, .24), (-.12, .11), (-.22, .25), (-.38, .10)):
            k = mele(k, NOIR, rampe(-np.hypot(x - a, np.abs(y) - b), -.062, -.050) * el)
        k = mele(k, NOIR, P.est("corselet", "tete") * 1.)
        k = mele(k, (.8, .78, .70), rampe(-np.hypot(x - .32, np.abs(y) - .17), -.075, -.06) * P.est("corselet"))
    elif corne:
        k = mele(k, NOIR, np.maximum(rampe(bruit(P.V, 11), .28, .36) * el, P.est("corne") * .9))
    k = mele(k, k * .15, np.exp(-(y / .010) ** 2) * el * (z > .1))
    M.plan(P.V, P.F, np.clip(k, 0, 1), 1)
    n = NOIR if points or corne else c * .5
    for s in (1, -1):
        oeil(M, (.455, s * .095, .150), .026, (.04, .03, .025), (.4, s, .1), .2)
        M.fil(courbe([(.48, s * .06, .12), (.58, s * .16, .15), (.64, s * .22, .11)], 7), [.010] * 5 + [.018, .014], n, 1, 5)
        for x0, dx in ((.26, .16), (.0, -.03), (-.18, -.20)):
            patte(M, [(x0, s * .20, .055), (x0 + dx * .8, s * .42, .13), (x0 + dx * 1.5, s * .50, .025), (x0 + dx * 2.0, s * .54, .010)], .030, n, 4)
    return _fini(M, "coleo", u, (.20, 0, .15))


def crustace(c, crabe=False, u=.1):
    """Écrevisse rouge de Louisiane ou crabe bleu ; pinces ouvertes, carapace grenue."""
    M, c = neuf(41 + crabe), np.asarray(c, float)
    if crabe:
        S = Sculpture((-.62, -1.22, -.02), (1.25, 1.22, .42), .0125)
        S.tube([(0, y, .15 + .02 * (1 - abs(y)), .02 + .30 * (1 - abs(y) ** 1.7), .012 + .105 * (1 - abs(y) ** 1.5)) for y in np.linspace(-.96, .96, 11)], .02, "corps")
        for i in range(8):
            S.tube([(.16 + .030 * i * -.6 + .11, .30 + .075 * i, .165, .030), (.31 - .032 * i, .32 + .078 * i, .175, .006)], .012, "corps", True)
        epaule, bras, main, bout = (.20, .34, .13), (.38, .72, .17), (.62, .70, .17), (1.12, .42, .13)
    else:
        S = Sculpture((-1.02, -.50, -.03), (1.30, .50, .42), .0088)
        S.tube([(-.10, 0, .13, .100, .105), (.08, 0, .145, .128, .125), (.28, 0, .150, .118, .110), (.44, 0, .155, .070, .070), (.58, 0, .165, .014, .012)], .02, "corps")
        for i in range(6):
            a = -.12 - .105 * i
            k = .100 - .007 * i
            zz = .125 - .010 * i - .004 * i * i
            S.tube([(a + .01, 0, zz, k, k * .85), (a - .065, 0, zz - .003, k * 1.06, k * .95), (a - .110, 0, zz - .008, k * .9, k * .78)], .004, "corps")
        epaule, bras, main, bout = (.26, .10, .11), (.42, .26, .15), (.60, .28, .13), (1.10, .20, .10)
    e, b, m, t = (np.array(q) for q in (epaule, bras, main, bout))
    g = 1.35 if crabe else 1.
    S.tube([(*e, .035 * g), (*((e + b) / 2), .042 * g), (*b, .038 * g)], .012, "pince", True)
    S.tube([(*b, .036 * g), (*((b + m) / 2), .046 * g), (*m, .036 * g)], .010, "pince", True)
    d = unite(t - m)
    lat = unite(np.cross((0, 0, 1), d))
    L = np.linalg.norm(t - m)
    S.tube([(*(m + d * L * .05), .040 * g, .032 * g), (*(m + d * L * .30), .075 * g, .050 * g), (*(m + d * L * .50), .070 * g, .045 * g)], .012, "main", True)
    for sg, k in ((1, 1.), (-1, .8)):
        S.tube([(*(m + d * L * .48 + lat * .034 * g * sg), .036 * g * k, .034 * g), (*(m + d * L * .72 + lat * .062 * g * sg), .026 * g * k), (*(m + d * L * 1.0 + lat * .020 * g * sg), .006)], .012, "main", True)
        for i in range(6):
            f = .56 + .065 * i
            S.oeuf(m + d * L * f + lat * sg * g * (.030 + .018 * math.sin((f - .5) * 6)), (.012 * g, .012 * g, .012 * g), .004, "dent", True)
    P = S.maillage(1, 1)
    q, h = cellules(P.V, 30.)
    P.bosse((.0034 if not crabe else .0025) * rampe(q, 0, .35) * P.est("main", "corps", "pince"))
    x, y, z = P.V.T
    if crabe:
        k = mele(np.tile(c * .9 + [.02, .03, .0], (len(x), 1)), (.50, .50, .44), rampe(-z, -.12, -.08))
        k = mele(k, (.05, .16, .42), P.masque("main", "pince", flou=4) * .85)
        k = mele(k, (.55, .10, .04), P.est("main") * rampe(x, .92, 1.05) * .85)
    else:
        k = np.tile(c, (len(x), 1)) * (.55 + .75 * P.est("main", "pince"))[:, None]
        k = mele(k, (.05, .012, .010), rampe(z, .19, .26) * .6)
        k = mele(k, (.55, .07, .03), P.est("main", "dent") * (h > .6) * rampe(q, .1, .3) * .7)
        k = mele(k, c * .15, np.exp(-((x + .02 + .9 * y * y) / .008) ** 2) * (z > .1) * .8)
    k = k * (1 + .25 * bruit(P.V, 9)[:, None])
    M.plan(P.V, P.F, np.clip(k, 0, 1), 1)
    for s in (1, -1):
        for j in range(4):
            if crabe:
                a = .35 - .42 * j
                r_ = A3(math.sin(a) * .9, s * math.cos(a), 0)
                o = A3(.10 - .10 * j, s * (.42 - .05 * j), .11)
                if j == 3:                                 # patte nageuse en palette
                    patte(M, [o, o + r_ * .34 + [0, 0, .08], o + r_ * .56 + [-.05, 0, .05]], .040, c * .9)
                    v, w = o + r_ * .56 + [-.05, 0, .05], unite(np.cross(r_, (0, 0, 1)))
                    B = np.array([[v + r_ * .30 * f + w * .085 * math.sin(math.pi * min(1, .12 + f * .86)) * t + [0, 0, .010 * (1 - t * t)] for t in np.linspace(-1, 1, 7)] for f in np.linspace(0, 1, 10)])
                    nappe(M, B, np.array((.10, .22, .42)), 1)
                    continue
                patte(M, [o, o + r_ * .36 + [0, 0, .16], o + r_ * .62 + [0, 0, .10], o + r_ * .82 + [0, 0, -.105]], .034, (.10, .20, .34))
            else:
                patte(M, [(.20 - .085 * j, s * .09, .08), (.24 - .13 * j, s * .24, .165), (.23 - .17 * j, s * .34, .09), (.24 - .20 * j, s * .40, .004)], .016, c * .8, 0)
        if crabe:
            M.fil([(.27, s * .10, .20), (.33, s * .11, .245)], [.018, .016], c, 1, 8)
            oeil(M, (.335, s * .11, .255), .024, (.05, .04, .03), (.6, s, .2), .3)
        else:
            M.fil([(.46, s * .045, .175), (.50, s * .062, .190)], [.013, .013], c * .6, 1, 8)
            oeil(M, (.505, s * .066, .194), .019, (.03, .02, .02), (.4, s, .2), .3)
            M.fil(courbe([(.52, s * .030, .145), (.75, s * .14, .30), (1.05, s * .42, .26), (1.15, s * .70, .10)], 22), np.linspace(.0095, .0020, 22), c * .9, 1, 5)
            for a in (.01, .03):
                M.fil(courbe([(.54, s * a, .155), (.68, s * (a + .04), .20), (.78, s * (a + .09), .18)], 8), np.linspace(.005, .0015, 8), c * .8, 1, 4)
    if not crabe:
        for j in range(-2, 3):                             # éventail de la queue
            a = j * .52
            r_, w = A3(-math.cos(a), math.sin(a), -.10), A3(math.sin(a), math.cos(a), 0)
            v = A3(-.72, .035 * j, .070)
            B = np.array([[v + r_ * .215 * f + w * .060 * (.45 + .75 * math.sin(math.pi * min(1, .10 + f * .72))) * t * math.sqrt(max(1 - max(0, f - .72) ** 2 / .085, .02)) + [0, 0, .012 * (1 - t * t) - .035 * abs(j) * .3 * f] for t in np.linspace(-1, 1, 9)] for f in np.linspace(0, 1, 12)])
            nappe(M, B, c * .8, 1)
        for i in range(10):
            f = i / 9 - .5
            M.fil([(-.45 + .1 * f, .03 * f, .04), (-.50 + .3 * f, .10 * f, .008)], [.007, .002], c * .5, 1, 4)
    return _fini(M, "crustace", u, (.35, 0, .12))


def _nageoire(M, P0, P1, h, c, incl=(-.5, 0, .9), rayons=14, pointe=0., cote=None):
    """Nageoire : rayons durs et membrane translucide entre deux points de la base."""
    P0, P1, e = np.asarray(P0, float), np.asarray(P1, float), unite(incl)
    f = np.linspace(0, 1, rayons)
    l = h * (np.sin(math.pi * np.minimum(1, .18 + f * .72)) * (1 - pointe) + pointe * (1 - f * .75))
    B = np.array([[P0 + (P1 - P0) * q + e * l_ * t + unite(P1 - P0) * .10 * h * t * q + A3(0, .012 * math.sin(q * 19 + t * 2) * h * 4 * t, 0) for t in np.linspace(0, 1, 7)] for q, l_ in zip(f, l)])
    nappe(M, B, np.asarray(c), 2)
    for i in range(rayons):
        M.fil([B[i, 0], B[i, 3], B[i, 6]], [.0050, .0032, .0012], np.asarray(c) * .55, 1, 4)


def _ecailles(P, f=1.):
    """Écailles en quinconce, bord en relief ; renvoie l'ombre du bord."""
    x, y, z = P.V.T
    a = np.arctan2(z, np.abs(y)) * 9 * f
    b = x * 46 * f
    r = np.floor(b)
    q = (a + .5 * (r % 2)) % 1 - .5
    t = np.clip(b - r - 1.1 * q * q, 0, 1)
    return t


def poisson(L=.9):
    """Lépisosté tacheté : long corps cuirassé, museau étroit denté, nageoires reculées ; dos à fleur d'eau (z = 0)."""
    M = neuf(51)
    S = Sculpture((-.56, -.09, -.12), (.54, .09, .06), .0040)
    S.tube([(-.46, 0, -.030, .018, .034), (-.36, 0, -.030, .036, .046), (-.10, 0, -.032, .052, .055), (.12, 0, -.032, .050, .052), (.24, 0, -.030, .040, .042)], .02, "corps")
    S.tube([(.22, 0, -.030, .040, .040), (.30, 0, -.026, .036, .030), (.36, 0, -.026, .019, .015), (.44, 0, -.026, .013, .0095), (.515, 0, -.025, .014, .0095)], .015, "tete")
    P = S.maillage(1, 1)
    t = _ecailles(P, 1.25)
    te = P.masque("tete", flou=8)
    P.bosse(.0022 * t * (1 - te) - .0040 * np.exp(-((P.V[:, 2] + .030 - .0) / .0022) ** 2) * (P.V[:, 0] > .30))
    x, y, z = P.V.T
    d, h = cellules(P.V, 24.)
    k = np.tile(A3(.15, .145, .065), (len(x), 1)) * (.80 + .3 * t[:, None] * (1 - te[:, None]))
    k = mele(k, (.45, .42, .30), rampe(-z, .040, .062))
    k = mele(k, (.025, .026, .014), (h > .55) * rampe(d, .06, .16) * rampe(z, -.07, -.045) * .9)
    M.plan(P.V, P.F, np.clip(k, 0, 1), 1)
    cn = (.24, .17, .07)
    _nageoire(M, (-.45, 0, .0), (-.47, 0, -.062), .15, cn, (-1, 0, .02), 13)
    _nageoire(M, (-.31, 0, .012), (-.38, 0, .004), .070, cn, (-.75, 0, .7), 8)
    _nageoire(M, (-.31, 0, -.078), (-.37, 0, -.068), .060, cn, (-.75, 0, -.7), 8)
    for s in (1, -1):
        _nageoire(M, (.20, s * .040, -.055), (.185, s * .038, -.070), .070, cn, (-.8, s * .5, -.25), 8)
        _nageoire(M, (-.04, s * .034, -.078), (-.065, s * .032, -.080), .050, cn, (-.8, s * .3, -.5), 7)
        oeil(M, (.312, s * .031, -.022), .0095, (.42, .36, .12), (.2, s, .2), .5)
        for i in range(16):
            q = .345 + .0105 * i
            M.fil([(q, s * (.0150 - .02 * (q - .345)), -.0265), (q, s * (.0160 - .02 * (q - .345)), -.036)], [.0011, .0002], (.75, .72, .62), 1, 3)
    return _fini(M, "poisson", L, (.35, 0, -.02))


def poisson_rond(c, u=.18, barbes=False):
    """Crapet (haut et plat, écailles, épines dorsales) ou poisson-chat (tête large, peau lisse, huit barbillons)."""
    M, c = neuf(52 + barbes), np.asarray(c, float)
    S = Sculpture((-.52, -.20, -.30), (.52, .20, .30), .0070)
    if barbes:
        S.tube([(-.44, 0, .02, .022, .052), (-.28, 0, .01, .052, .080), (-.05, 0, 0, .095, .115), (.18, 0, -.005, .130, .115), (.34, 0, -.015, .130, .080), (.45, 0, -.022, .080, .042)], .02, "corps")
    else:
        S.tube([(-.43, 0, 0, .024, .062), (-.33, 0, 0, .036, .080), (-.14, 0, .005, .066, .185), (.08, 0, .008, .080, .225), (.26, 0, -.005, .072, .165), (.40, 0, -.012, .045, .080), (.465, 0, -.005, .020, .030)], .02, "corps")
    P = S.maillage(2, 1)
    x, y, z = P.V.T
    t = _ecailles(P) if not barbes else np.zeros(len(x))
    corps = rampe(-x, -.24, -.16)
    bz = -.030 if barbes else -.022
    P.bosse(.0050 * (t - .5) * corps - .010 * np.exp(-((z - bz + .25 * np.maximum(.42 - x, 0)) / .0055) ** 2) * rampe(x, .34, .38) - .006 * np.exp(-((x - .22 + .9 * (z + .01) ** 2) / .008) ** 2) * (np.abs(z) < .14))
    k = np.tile(c, (len(x), 1)) * (1 + .25 * bruit(P.V, 7)[:, None])
    k = k * (.70 + .5 * t[:, None] * corps[:, None]) if not barbes else k
    k = mele(k, (.62, .58, .48) if barbes else c * .6 + [.30, .22, .08], rampe(-z, .04, .12) * .85)
    if not barbes:
        k = mele(k, c * .35, rampe(np.sin(x * 36 + 1.5 * bruit(P.V, 5)), .35, .7) * rampe(z, -.10, .02) * corps * .6)
        k = mele(k, (.015, .018, .03), rampe(-np.hypot(x - .185, z - .035), -.036, -.028))
    M.plan(P.V, P.F, np.clip(k, 0, 1), 1)
    n = c * .75
    if barbes:
        _nageoire(M, (.10, 0, .110), (.0, 0, .100), .13, n, (-.45, 0, .9), 8, .7)
        _nageoire(M, (-.16, 0, -.085), (-.36, 0, -.050), .085, n, (-.4, 0, -.9), 16)
        for q in (1, -1):
            _nageoire(M, (-.43, 0, .02 + .045 * q), (-.445, 0, .02), .17, n, (-1, 0, .42 * q), 9, .5)
    else:
        _nageoire(M, (.12, 0, .222), (-.32, 0, .072), .105, n, (-.45, 0, .9), 20)
        _nageoire(M, (-.10, 0, -.180), (-.33, 0, -.068), .10, n, (-.45, 0, -.9), 13)
        for q in (1, -1):
            _nageoire(M, (-.42, 0, .055 * q), (-.435, 0, 0), .15, n, (-1, 0, .38 * q), 9, .5)
    for s in (1, -1):
        _nageoire(M, (.18, s * (.115 if barbes else .072), -.055), (.165, s * (.110 if barbes else .070), -.085), .14, n, (-.8, s * .55, -.15), 9)
        _nageoire(M, (.10 if not barbes else -.10, s * .035, -.19 if not barbes else -.105), (.05 if not barbes else -.14, s * .035, -.19 if not barbes else -.10), .09, n, (-.7, s * .3, -.6), 7)
        oeil(M, (.35, s * (.094 if barbes else .049), .030), .016 if barbes else .027, (.50, .42, .20) if barbes else (.52, .16, .04), (.2, s, .1), .5)
        if barbes:
            M.fil(courbe([(.44, s * .070, -.020), (.52, s * .20, -.04), (.40, s * .34, -.13), (.22, s * .40, -.17)], 14), np.linspace(.0090, .0018, 14), c * .5, 1, 6)
            for a, l in ((.028, .10), (.058, .13)):
                M.fil(courbe([(.42, s * a, -.058), (.44, s * a * 1.4, -.10), (.40, s * a * 1.8, -.06 - l)], 8), np.linspace(.0055, .0012, 8), (.45, .40, .32), 1, 5)
            M.fil(courbe([(.40, s * .04, .035), (.41, s * .055, .085), (.36, s * .07, .115)], 7), np.linspace(.005, .0012, 7), c * .5, 1, 5)
    return _fini(M, "poisson_rond", u, (.30, 0, 0))


def chauve_souris(bat=.3):
    """Chauve-souris en vol : corps velu, doigts visibles sous la membrane, oreilles."""
    M = neuf(61)
    S = Sculpture((-.55, -.24, -.24), (.62, .24, .42), .0090)
    S.tube([(-.42, 0, -.01, .055), (-.15, 0, 0, .150), (.15, 0, .01, .175), (.30, 0, .03, .120)], .05, "corps")
    S.oeuf((.44, 0, .06), (.115, .100, .095), .04, "tete")
    S.oeuf((.54, 0, .035), (.055, .050, .042), .03, "tete")
    S.oeuf((.42, .075, .19), (.030, .060, .115), .02, "oreille", True, (1, .3, 0))
    S.oeuf((.455, .080, .20), (.022, .040, .085), .012, "oreille", True, (1, .3, 0), creuse=True)
    P = S.maillage(2, 1)
    c = np.where(P.est("oreille")[:, None], A3(.05, .030, .022), A3(.115, .060, .030)) * (1 + .3 * bruit(P.V, 6)[:, None])
    M.plan(P.V, P.F, c, 0)
    pelage(M, P, c * 1.15, np.tile(A3(-1, 0, -.1), (len(c), 1)), np.where(P.est("corps"), .11, np.where(P.est("oreille"), .012, .050)), 9000, .035, .28, .15)
    pc, m = (.075, .040, .030), 10
    for s in (1, -1):
        D = lambda x, y, z=0.: A3(x, s * y * math.cos(bat * min(1, .5 + y * .2)), y * math.sin(bat) + z)
        ep, co, po = D(.20, .14, .03), D(.05, .72, .06), D(.42, 1.25, .05)
        doigts = [[po, D(.40, 1.75, .05), D(.18, 2.35, 0)], [po, D(.15, 1.75, .06), D(-.28, 2.05, 0)], [po, D(-.05, 1.45, .06), D(-.52, 1.55, 0)], [co, D(-.25, .85, .05), D(-.60, 1.00, 0)], [ep, D(-.20, .22, .0), D(-.62, .20, -.02)]]
        G = [courbe(q, m) for q in doigts]
        G[3] = courbe([po, D(-.10, 1.05, .05), D(-.60, 1.00, 0)], m)
        for a, b in zip(G[:-1], G[1:]):
            f = np.linspace(0, 1, m)
            B = np.array([a + (b - a) * t for t in np.linspace(0, 1, 9)])
            for i, t in enumerate(np.linspace(0, 1, 9)):       # bord festonné et voile qui se gonfle
                k = 4 * t * (1 - t)
                B[i] = B[i] + (np.mean([ep, po], 0) - B[i]) * (k * .22 * f ** 3)[:, None] + A3(0, 0, 1) * (k * .07 * np.sin(f * math.pi))[:, None]
            nappe(M, B, np.array(pc), 2)
        M.fil([ep, co, po], [.034, .024, .016], (.09, .05, .035), 1, 8)
        for q in G[:4]:
            M.fil(q, np.linspace(.013, .004, m), (.10, .055, .04), 1, 6)
        M.fil([po, po + D(.11, .05, .02) - D(0, 0, 0)], [.012, .003], (.05, .03, .02), 1, 5)
        oeil(M, (.505, s * .062, .085), .013, (.02, .015, .012), (.5, s, .2), .5)
    return _fini(M, "chauve", .085, (.40, 0, .08))
