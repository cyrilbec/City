"""Mobilier et décor du rez-de-chaussée de l'habitation : cheminées de marbre, sièges Empire, guéridon, longue table, commode,
rideaux drapés à festons et franges, lustres à pampilles, tapis et marbres peints. Appelé par fleuve_export (lot maison).
Repère de la maison (x le long de la façade, y vers le fond), ZP = dessus du parquet. F : maillage à facettes ; S : maillage lissé."""
import math
import random
import sys

import bpy
import numpy as np

E = sys.modules["__main__"]
ZP = E.ZP

ACAJOU = E.tex("fv_acajou", "lacquered_cherry_wood", (.085, .026, .012), .9, .2, gris=1.)
VELOURS_B = E.uni("fv_velours_bleu", (.018, .070, .125), .92)
VELOURS_R = E.uni("fv_velours_rouge", (.150, .016, .018), .92)
VELOURS_V = E.uni("fv_velours_rideau", (.010, .052, .058), .88)
VELOURS_G = E.uni("fv_velours_grenat", (.105, .012, .022), .88)
FRANGE = E.uni("fv_frange_or", (.42, .26, .060), .45, .35)
DORE = E.uni("fv_bois_dore", (.50, .32, .085), .28, 1.)
CUIR = E.uni("fv_cuir_livre", (.055, .016, .010), .6)


def fusion(dst, src):
    """Ajoute au maillage dst ce qui a été construit dans src (repère local du meuble)."""
    dst.v += src.v
    dst.f += [[i + dst.n for i in f] for f in src.f]
    dst.uv += src.uv
    dst.m += src.m
    dst.n += src.n


def coussin(B, c, r, mat, e=.35, n=10, m=28, penche=0.):
    """Coussin rebondi (superellipsoïde). penche : dy par mètre de hauteur."""
    f = lambda t: math.copysign(abs(t) ** e, t)
    V = []
    for i in range(n + 1):
        u = -math.pi / 2 + math.pi * i / n
        for j in range(m + 1):
            v = -math.pi + 2 * math.pi * j / m
            z = r[2] * f(math.sin(u))
            V.append((c[0] + r[0] * f(math.cos(u)) * f(math.cos(v)), c[1] + r[1] * f(math.cos(u)) * f(math.sin(v)) + penche * z, c[2] + z))
    F, UV = [], []
    for i in range(n):
        for j in range(m):
            a = i * (m + 1) + j
            F.append((a, a + 1, a + m + 2, a + m + 1))
            UV.append(((j / m * 3, i / n), ((j + 1) / m * 3, i / n), ((j + 1) / m * 3, (i + 1) / n), (j / m * 3, (i + 1) / n)))
    B.faces(V, F, UV, mat)


def chaise(F, S, x, y, vers, tissu, fauteuil=False, z=ZP, gite=0., cap=None):
    """Siège Empire : pieds avant tournés, pieds arrière en sabre, assise et dossier garnis, traverse haute à crosses. vers : point regardé."""
    a = cap if cap is not None else math.atan2(vers[0] - x, -(vers[1] - y))
    B = E.Bois((x, y, z), a, gite)
    for s in (-1, 1):
        B.tourne(s * .215, -.195, [(0, .012), (.04, .021), (.07, .013), (.12, .019), (.34, .031), (.37, .020), (.40, .030), (.445, .030)], ACAJOU, 14)
        B.tube([(s * .215, .295, .0), (s * .22, .235, .2), (s * .222, .215, .45), (s * .222, .228, .7), (s * .215, .285, .97)], [.017, .023, .028, .022, .020], ACAJOU, 10)
        B.tourne(s * .215, -.195, [(.40, .033), (.412, .033)], DORE, 14)
    E.monde(B, (-.245, -.225, .375), (.245, .215, .435), ACAJOU)
    B.tube([(-.245, -.228, .405), (.245, -.228, .405)], .006, DORE, 6)
    coussin(B, (0, -.01, .462), (.236, .222, .048), tissu, .38)
    coussin(B, (0, .248, .76), (.178, .036, .165), tissu, .32, penche=.17)
    B.tube([(-.215, .232, .575), (0, .245, .59), (.215, .232, .575)], .020, ACAJOU, 8)
    B.tube([(-.262, .262, .945), (-.215, .285, .975), (-.10, .295, 1.005), (0, .298, 1.012), (.10, .295, 1.005), (.215, .285, .975), (.262, .262, .945)], [.030, .040, .036, .042, .036, .040, .030], ACAJOU, 12)
    for s in (-1, 1):
        B.tourne(s * .262, .262, [(.915, .004), (.93, .034), (.955, .040), (.98, .030), (.99, .004)], ACAJOU, 10)
    if fauteuil:
        for s in (-1, 1):
            B.tube([(s * .225, .225, .70), (s * .262, .05, .668), (s * .265, -.13, .662), (s * .262, -.20, .650), (s * .255, -.215, .615), (s * .25, -.185, .600)], [.018, .022, .027, .034, .026, .014], ACAJOU, 10)
            B.tube([(s * .235, -.17, .43), (s * .262, -.20, .53), (s * .255, -.165, .645)], [.024, .019, .022], ACAJOU, 10)
            coussin(B, (s * .262, -.03, .695), (.033, .12, .018), tissu, .5, 6, 14)
    fusion(S, B)


def tabouret(F, S, x, y, tissu, a=0.):
    B = E.Bois((x, y, ZP), a)
    for s in (-1, 1):
        for t in (-1, 1):
            B.tourne(s * .20, t * .15, [(0, .012), (.05, .022), (.09, .013), (.27, .028), (.31, .019), (.34, .030)], ACAJOU, 12)
    E.monde(B, (-.23, -.18, .31), (.23, .18, .37), ACAJOU)
    coussin(B, (0, 0, .405), (.232, .182, .055), tissu, .36)
    fusion(S, B)


def gueridon(F, S, x, y, marbre, r=.55, h=.76):
    """Table ronde à plateau de marbre sur fût central et trois griffes."""
    S.tourne(x, y, [(ZP + h - .045, r * .5), (ZP + h - .04, r - .02), (ZP + h - .005, r), (ZP + h, r - .015), (ZP + h, .002)], marbre, 40)
    S.tourne(x, y, [(ZP + h - .11, r - .09), (ZP + h - .04, r - .06)], ACAJOU, 40)
    E._anneau(S, x, y, ZP + h - .11, r - .085, .008, DORE, 40)
    S.tourne(x, y, [(ZP + .12, .06), (ZP + .16, .13), (ZP + .2, .14), (ZP + .27, .075), (ZP + .42, .055), (ZP + .55, .09), (ZP + .58, .075), (ZP + h - .1, .17)], ACAJOU, 24)
    for k in range(3):
        a = 2 * math.pi * k / 3 + .5
        c, s = math.cos(a), math.sin(a)
        S.tube([(x + c * q, y + s * q, ZP + w) for q, w in ((.06, .19), (.18, .17), (.30, .08), (.36, .035), (.40, .03))], [.055, .048, .036, .032, .042], ACAJOU, 10)
        S.tourne(x + c * .40, y + s * .40, [(ZP, .03), (ZP + .02, .05), (ZP + .045, .032)], DORE, 10)


def table_longue(F, S, x, y, lx=1.3, ly=3.4, h=.79):
    """Longue table d'acajou aux bouts arrondis, sur deux fûts à quatre pieds."""
    n = 64
    f = lambda t, e: math.copysign(abs(t) ** e, t)
    P = [(x + lx / 2 * f(math.cos(t), .35), y + ly / 2 * f(math.sin(t), .45)) for t in np.linspace(0, 2 * math.pi, n, endpoint=False)]
    E.pan(F, [(px, py, ZP + h) for px, py in P], ACAJOU)
    for i in range(n):
        (ax, ay), (bx, by) = P[i], P[(i + 1) % n]
        E.pan(F, [(ax, ay, ZP + h - .045), (bx, by, ZP + h - .045), (bx, by, ZP + h), (ax, ay, ZP + h)], ACAJOU, True)
    E.monde(F, (x - lx / 2 + .14, y - ly / 2 + .2, ZP + h - .14), (x + lx / 2 - .14, y + ly / 2 - .2, ZP + h - .045), ACAJOU)
    for t in (-1, 1):
        cy = y + t * (ly / 2 - .75)
        S.tourne(x, cy, [(ZP + .14, .06), (ZP + .2, .11), (ZP + .26, .065), (ZP + .42, .085), (ZP + .52, .05), (ZP + h - .13, .09)], ACAJOU, 20)
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            c, s = math.cos(a), math.sin(a)
            S.tube([(x + c * q, cy + s * q, ZP + w) for q, w in ((.05, .2), (.2, .16), (.34, .05), (.42, .035))], [.05, .04, .028, .034], ACAJOU, 10)
            S.tourne(x + c * .42, cy + s * .42, [(ZP, .025), (ZP + .02, .042), (ZP + .045, .026)], DORE, 10)


def commode(F, S, x, y, n, marbre, l=1.2, h=.98):
    """Commode à quatre tiroirs, poignées de laiton, dessus de marbre ; face vers n."""
    a = math.atan2(n[0], -n[1])
    B = E.Bois((x, y, ZP), a)
    E.monde(B, (-l / 2, -.26, .12), (l / 2, .24, h - .04), ACAJOU)
    E.monde(B, (-l / 2 - .03, -.29, h - .04), (l / 2 + .03, .25, h), marbre)
    for k in range(4):
        z = .16 + k * (h - .22) / 4
        E.monde(B, (-l / 2 + .05, -.275, z), (l / 2 - .05, -.26, z + (h - .22) / 4 - .03), ACAJOU)
        for s in (-1, 1):
            E._anneau(B, s * l * .28, -.285, z + (h - .22) / 8, .001, .016, DORE, 6)
            B.tube([(s * l * .28 - .035, -.29, z + (h - .22) / 8), (s * l * .28, -.30, z + (h - .22) / 8 - .028), (s * l * .28 + .035, -.29, z + (h - .22) / 8)], .006, DORE, 5)
    for s in (-1, 1):
        for t in (-.2, .18):
            B.tourne(s * (l / 2 - .07), t, [(0, .02), (.05, .045), (.08, .025), (.12, .04)], ACAJOU, 12)
        B.tourne(s * (l / 2 - .02), -.27, [(.12, .022), (h - .04, .022)], ACAJOU, 10)
    fusion(F, B)


def cheminee(F, S, fx, s, marbre, clair, g):
    """Cheminée de marbre : âtre, pilastres cannelés, frise, denticules, tablette moulurée (dessus à ZP + 1,33), chenets, bûches, garde-feu."""
    def bx(d0, d1, ya, yb, za, zb, m, B=F):
        E.monde(B, (min(fx + s * d0, fx + s * d1), ya, ZP + za), (max(fx + s * d0, fx + s * d1), yb, ZP + zb), m)
    bx(0, .80, -1.08, 1.08, 0, .035, clair)
    for t in (-1, 1):
        c = t * .87
        bx(0, .46, c - .16, c + .16, 0, .19, marbre)
        bx(0, .39, c - .125, c + .125, .19, 1.0, marbre)
        for k in range(4):                                             # cannelures
            yy = c - .078 + k * .052
            S.tube([(fx + s * .392, yy, ZP + .25), (fx + s * .392, yy, ZP + .94)], .017, marbre, 8)
        bx(0, .45, c - .15, c + .15, 1.0, 1.035, marbre), bx(0, .42, c - .135, c + .135, 1.035, 1.14, marbre), bx(0, .46, c - .16, c + .16, 1.14, 1.18, marbre)
        S.tourne(fx + s * .43, c, [(ZP + 1.05, .02), (ZP + 1.085, .048), (ZP + 1.12, .02)], DORE, 14)
    bx(0, .34, -.75, -.60, .035, .98, clair), bx(0, .34, .60, .75, .035, .98, clair), bx(0, .34, -.75, .75, .86, .99, clair)       # chambranle clair
    bx(0, .37, -.75, .75, .99, 1.18, marbre)
    bx(.37, .40, -.27, .27, 1.02, 1.15, clair)
    S.tourne(fx + s * .40, 0., [(ZP + 1.05, .015), (ZP + 1.085, .042), (ZP + 1.12, .015)], DORE, 14)
    for k in range(9):                                                  # panneaux cannelés de la frise
        for t in (-1, 1):
            yy = t * (.33 + k * .045)
            S.tube([(fx + s * .372, yy, ZP + 1.02), (fx + s * .372, yy, ZP + 1.15)], .012, marbre, 6)
    for k in range(int(1.98 / .052)):                                  # denticules
        yy = -.99 + k * .052
        bx(.3, .475, yy, yy + .03, 1.18, 1.215, marbre)
    bx(0, .46, -1.04, 1.04, 1.18, 1.245, marbre), bx(0, .52, -1.09, 1.09, 1.245, 1.29, marbre), bx(0, .56, -1.13, 1.13, 1.29, 1.33, marbre)
    bx(0, .03, -.60, .60, .035, .88, E.BRIQUE_V), bx(.03, .032, -.42, .42, .035, .66, E.NOIR)                                      # foyer et suie
    bx(.03, .34, -.60, -.56, .035, .86, E.BRIQUE_V), bx(.03, .34, .56, .60, .035, .86, E.BRIQUE_V), bx(.03, .34, -.60, .60, .035, .06, E.BRIQUE_V)
    for yy in (-.34, .34):                                             # chenets de laiton
        S.tourne(fx + s * .42, yy, [(ZP + .035, .075), (ZP + .07, .03), (ZP + .13, .02), (ZP + .17, .045), (ZP + .21, .018), (ZP + .36, .014), (ZP + .42, .042), (ZP + .47, .016), (ZP + .52, .002)], DORE, 14)
        S.tube([(fx + s * .42, yy, ZP + .12), (fx + s * .08, yy, ZP + .11)], .016, E.FER, 6)
    for k, (d, z, a) in enumerate(((.14, .17, .05), (.26, .17, -.04), (.19, .26, .12))):
        p, q = (fx + s * d, -.45 - a, ZP + z), (fx + s * (d + a * .4), .45 - a, ZP + z + .01)
        S.tube([p, q], .055 + .006 * k, E.SOMBRE, 10)
        for qq, sg in ((p, -1), (q, 1)):
            E.pan(F, [(qq[0] + .05 * math.cos(t), qq[1] + sg * .002, qq[2] + .05 * math.sin(t)) for t in np.linspace(0, 6.28, 12, endpoint=False)], E.GRIS_C, True)
    S.tube([(fx + s * .45, -.90, ZP + .15), (fx + s * .72, -.82, ZP + .15), (fx + s * .72, .82, ZP + .15), (fx + s * .45, .90, ZP + .15)], .022, DORE, 8)      # garde-feu
    S.tube([(fx + s * .72, -.82, ZP + .05), (fx + s * .72, .82, ZP + .05)], .014, DORE, 6)
    for k in range(17):
        yy = -.8 + k * .1
        S.tube([(fx + s * .72, yy, ZP + .05), (fx + s * .72, yy + .03, ZP + .10), (fx + s * .72, yy, ZP + .15)], .006, DORE, 5)
    for yy in (-.82, 0., .82):
        S.tourne(fx + s * .72, yy, [(ZP + .03, .028), (ZP + .16, .018), (ZP + .19, .034), (ZP + .23, .004)], DORE, 10)


def rideau(S, g, x, y, z0, z1, l, n, cote, tissu, dechire=0.):
    """Rideau de velours relevé par une embrasse : plis profonds, frange d'or, gland. cote : ±1, le côté vers lequel il est tiré."""
    nx, ny = n
    u = (-ny, nx)
    nt, nh, ht = 48, 34, .64
    ph = g.uniform(0, 6.28)
    def largeur(h):
        if h < ht:
            return 1.0 - .62 * (h / ht) ** 2.0
        return .38 + .42 * min(1.0, (h - ht) / (1 - ht)) ** .6
    def pt(t, h):
        f = largeur(h)
        a = cote * (l / 2) - cote * (1 - t) * l * f
        d = .085 + (.028 + .035 * (1 - f)) * math.sin(t * 2 * math.pi * 5 + ph + .9 * math.sin(h * 3.1)) + .012 * math.sin(t * 29 + h * 7)
        z = z1 - h * (z1 - z0) - .16 * (1 - t) * math.exp(-((h - ht + .05) / .13) ** 2)
        if h > .97:
            d += .05 * (h - .97) / .03
        if dechire and h > .75:
            z += dechire * (h - .75) * 2.4 * (.5 + .5 * math.sin(t * 23 + ph)) * (z1 - z0) * .25
        return (x + u[0] * a + nx * d, y + u[1] * a + ny * d, z)
    G = [[pt(i / nt, j / nh) for i in range(nt + 1)] for j in range(nh + 1)]
    V = [p for r in G for p in r]
    F = [(j * (nt + 1) + i, j * (nt + 1) + i + 1, (j + 1) * (nt + 1) + i + 1, (j + 1) * (nt + 1) + i) for j in range(nh) for i in range(nt)]
    UV = [((i / nt, j / nh), ((i + 1) / nt, j / nh), ((i + 1) / nt, (j + 1) / nh), (i / nt, (j + 1) / nh)) for j in range(nh) for i in range(nt)]
    S.faces(V, F, UV, tissu)
    S.faces([(p[0] - nx * .006, p[1] - ny * .006, p[2]) for p in V], [f[::-1] for f in F], [q[::-1] for q in UV], tissu)
    S.tube([(G[j][0][0] + nx * .006, G[j][0][1] + ny * .006, G[j][0][2]) for j in range(nh + 1)], .013, FRANGE, 6, False)          # galon du bord libre
    for j in range(1, nh * 2):
        p = pt(0., j / (nh * 2))
        q = (p[0] - u[0] * cote * .05 + nx * .01, p[1] - u[1] * cote * .05 + ny * .01, p[2] - .035)
        S.tube([p, q], [.007, .003], FRANGE, 4)
    bas = G[nh]
    for i in range(0, nt + 1):
        p = bas[i]
        S.tube([p, (p[0] + nx * .008, p[1] + ny * .008, p[2] - .075)], [.008, .004], FRANGE, 4)
    j = int(ht * nh)
    a, b = G[j][0], G[j][nt]
    milieu = [(a[k] + (b[k] - a[k]) * q for k in range(3)) for q in (0, .5, 1)]
    milieu = [list(m) for m in milieu]
    for m, av in zip(milieu, (.17, .20, .14)):
        m[0] += nx * av - nx * .085
        m[1] += ny * av - ny * .085
    milieu[1][2] -= .05
    S.tube(milieu, .024, FRANGE, 8, False)                              # embrasse et gland
    c = milieu[0]
    S.tube([c, (c[0] + nx * .03, c[1] + ny * .03, c[2] - .12)], .008, FRANGE, 5)
    S.tourne(c[0] + nx * .03, c[1] + ny * .03, [(c[2] - .30, .03), (c[2] - .22, .045), (c[2] - .15, .022), (c[2] - .12, .03), (c[2] - .10, .006)], FRANGE, 12)


def feston(S, g, x, y, z, l, n, tissu):
    """Cantonnière : deux festons drapés, chutes plissées, frange et glands, tringle dorée à fleurons."""
    nx, ny = n
    u = (-ny, nx)
    def p(a, w, d):
        return (x + u[0] * a + nx * d, y + u[1] * a + ny * d, w)
    for k in range(2):
        a0 = -l / 2 + k * l / 2
        nu, nw = 22, 24
        def q(i, j):
            t, w = i / nu, j / nw
            chute = .09 + .50 * math.sin(math.pi * t) ** .8
            return p(a0 + l / 2 * t, z - w * chute, .15 + .038 * math.sin(w * math.pi * 7 + .4 * math.sin(t * 9)) * math.sin(math.pi * t) + .075 * w * math.sin(math.pi * t))
        G = [[q(i, j) for i in range(nu + 1)] for j in range(nw + 1)]
        V = [v for r in G for v in r]
        F = [(j * (nu + 1) + i, (j + 1) * (nu + 1) + i, (j + 1) * (nu + 1) + i + 1, j * (nu + 1) + i + 1) for j in range(nw) for i in range(nu)]
        UV = [((i / nu, j / nw), (i / nu, (j + 1) / nw), ((i + 1) / nu, (j + 1) / nw), ((i + 1) / nu, j / nw)) for j in range(nw) for i in range(nu)]
        S.faces(V, F, UV, tissu)
        S.faces(V, [f[::-1] for f in F], [t[::-1] for t in UV], tissu)
        S.tube(G[nw], .016, FRANGE, 6, False)
        for i in range(nu * 2 + 1):
            a = a0 + l / 2 * i / (nu * 2)
            b = G[nw][min(nu, i // 2)] if i % 2 == 0 else tuple((G[nw][i // 2][c] + G[nw][min(nu, i // 2 + 1)][c]) / 2 for c in range(3))
            S.tube([b, (b[0], b[1], b[2] - .085)], [.009, .004], FRANGE, 4)
    for s in (-1, 1):                                                  # chutes aux deux bouts
        nu, nw = 20, 8
        def q(i, j):
            t, w = i / nu, j / nw
            a = s * (l / 2 + .06 - t * .34)
            bas = .58 + .55 * (1 - t)
            return p(a, z + .02 - w * bas * (1 - .1 * w), .19 + .035 * math.sin(t * math.pi * 7) * (.4 + w))
        G = [[q(i, j) for i in range(nu + 1)] for j in range(nw + 1)]
        V = [v for r in G for v in r]
        F = [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i) for j in range(nw) for i in range(nu)]
        UV = [((i / nu, j / nw), ((i + 1) / nu, j / nw), ((i + 1) / nu, (j + 1) / nw), (i / nu, (j + 1) / nw)) for j in range(nw) for i in range(nu)]
        S.faces(V, F, UV, tissu)
        S.faces(V, [f[::-1] for f in F], [t[::-1] for t in UV], tissu)
        S.tube(G[nw], .014, FRANGE, 6, False)
    S.tube([p(-l / 2 - .16, z + .045, .15), p(l / 2 + .16, z + .045, .15)], .030, DORE, 12)
    for a in (-l / 2 - .16, l / 2 + .16, 0.):
        c = p(a, z + .045, .17)
        S.tourne(c[0], c[1], [(c[2] - .08, .012), (c[2] - .05, .045), (c[2], .075), (c[2] + .06, .03), (c[2] + .09, .05), (c[2] + .14, .004)], DORE, 14)
    for a in (-l / 2, 0., l / 2):                                      # cordons et glands
        c = p(a, z, .26)
        S.tube([c, (c[0], c[1], c[2] - .38)], .008, FRANGE, 5)
        S.tourne(c[0], c[1], [(c[2] - .56, .028), (c[2] - .46, .045), (c[2] - .42, .018), (c[2] - .39, .03), (c[2] - .37, .006)], FRANGE, 12)


def lustre(F, S, g, x, y, zp, chute=1.2, bras=10, r=.50, penche=0.):
    """Lustre à pampilles : couronne haute, rideau de perles, grand cercle à bougies, corbeille et boule de cristal."""
    E.rosace(F, x, y, zp)
    zc = zp - chute
    S.tube([(x, y, zp), (x + penche * .4, y, zc + .62)], .012, E.FER, 6)
    x += penche
    perle = lambda px, py, pz, l=.038, w=.012: E._cristal(F, px, py, pz, l, w)
    def fil(a, b, fleche, pas=.033, taille=1.):
        a, b = np.array(a), np.array(b)
        n = max(2, int(np.linalg.norm(b - a) / pas))
        for k in range(n + 1):
            t = k / n
            q = a + (b - a) * t
            perle(q[0], q[1], q[2] - fleche * 4 * t * (1 - t), .038 * taille, .0115 * taille)
    S.tourne(x, y, [(zc + .20, .016), (zc + .27, .055), (zc + .34, .022), (zc + .50, .04), (zc + .56, .016), (zc + .64, .03), (zc + .68, .008)], DORE, 16)
    E._anneau(S, x, y, zc + .50, r * .34, .012, DORE, 28)
    E._anneau(S, x, y, zc + .02, r * .74, .022, DORE, 44)
    E._anneau(S, x, y, zc - .03, r * .72, .009, DORE, 44)
    for k in range(30):                                                # du haut vers le grand cercle
        a = math.tau * k / 30
        c, s_ = math.cos(a), math.sin(a)
        if g.random() < .07:
            fil((x + c * r * .34, y + s_ * r * .34, zc + .50), (x + c * r * .38, y + s_ * r * .38, zc + .2), 0.)
            continue
        fil((x + c * r * .34, y + s_ * r * .34, zc + .49), (x + c * r * .74, y + s_ * r * .74, zc + .04), .055)
    for k in range(32):                                                # la corbeille
        a = math.tau * (k + .5) / 32
        c, s_ = math.cos(a), math.sin(a)
        fil((x + c * r * .72, y + s_ * r * .72, zc - .04), (x + c * .03, y + s_ * .03, zc - .34), -.035, .031, .9)
    for k in range(44):                                                # prismes pendus au cercle
        a = math.tau * k / 44
        perle(x + math.cos(a) * r * .74, y + math.sin(a) * r * .74, zc - .085, .11, .011)
    for i in range(bras):
        a = math.tau * i / bras
        c, s_ = math.cos(a), math.sin(a)
        P = [(x + c * q, y + s_ * q, zc + w) for q, w in ((r * .74, .0), (r * .88, -.07), (r * 1.04, -.06), (r * 1.13, .01), (r * 1.14, .09))]
        S.tube(P, .012, DORE, 8, False)
        bx, by, bz = P[-1]
        S.tourne(bx, by, [(bz, .012), (bz + .015, .055), (bz + .028, .048), (bz + .032, .016)], DORE, 12)
        haut = bz + .032 + g.uniform(.11, .2)
        S.tourne(bx, by, [(bz + .032, .013), (haut, .012), (haut + .004, .002)], E.CIRE, 10)
        for j in range(5):
            aa = a + math.tau * j / 5
            perle(bx + .05 * math.cos(aa), by + .05 * math.sin(aa), bz - .045, .085, .01)
        q = (x + math.cos(a + math.tau / bras) * r * 1.13, y + math.sin(a + math.tau / bras) * r * 1.13, zc)
        if g.random() > .15:
            fil((bx, by, bz - .01), q, .14, .04, .85)
    perle(x, y, zc - .43, .14, .05)


def miroir_rond(F, S, x, y, z, n, r=.30):
    """Miroir bombé à cadre doré, aigle et deux bras de lumière."""
    nx, ny = n
    u = np.array((-ny, nx, 0.))
    nv = np.array((nx, ny, 0.))
    c = np.array((x, y, z))
    anneaux = [(r * k / 6, .03 + .075 * (1 - (k / 6) ** 2)) for k in range(7)]
    m = 36
    P = lambda rr, d, a: tuple(c + u * rr * math.cos(a) + np.array((0, 0, 1.)) * rr * math.sin(a) + nv * d)
    for (r0, d0), (r1, d1) in zip(anneaux, anneaux[1:]):
        for i in range(m):
            a0, a1 = math.tau * i / m, math.tau * (i + 1) / m
            E.pan(S, [P(r0, d0, a0), P(r1, d1, a0), P(r1, d1, a1), P(r0, d0, a1)], E.MIROIR, True)
    for rr, ep, d in ((r + .02, .022, .05), (r + .075, .040, .045), (r + .13, .018, .035)):
        S.tube([P(rr, d, a) for a in np.linspace(0, math.tau, m + 1)], ep, DORE, 8, False)
    for i in range(28):
        q = P(r + .075, .085, math.tau * i / 28)
        S.tourne(q[0], q[1], [(q[2] - .018, .004), (q[2], .02), (q[2] + .018, .004)], DORE, 8)
    haut = r + .17
    S.tourne(x + nx * .07, y + ny * .07, [(z + haut, .05), (z + haut + .07, .035), (z + haut + .13, .02), (z + haut + .17, .035), (z + haut + .2, .004)], DORE, 12)
    for s in (-1, 1):                                                  # ailes de l'aigle
        for k in range(6):
            a = .25 + k * .13
            p0 = c + np.array((0, 0, haut + .08)) + u * s * .03 + nv * .06
            p1 = p0 + u * s * (.30 - k * .025) * math.cos(a * .6) + np.array((0, 0, .17 * math.sin(a * 1.8) - k * .018))
            S.tube([tuple(p0), tuple((p0 + p1) / 2 + (0, 0, .045)), tuple(p1)], [.018, .016, .004], DORE, 6)
        b = c + u * s * (r + .1) - np.array((0, 0, r * .45))
        bout = b + u * s * .12 + nv * .14
        S.tube([tuple(b), tuple(b + u * s * .10 + nv * .08 - (0, 0, .08)), tuple(bout)], .011, DORE, 6, False)
        S.tourne(bout[0], bout[1], [(bout[2], .01), (bout[2] + .012, .035), (bout[2] + .022, .012)], DORE, 10)
        S.tourne(bout[0], bout[1], [(bout[2] + .022, .011), (bout[2] + .15, .010)], E.CIRE, 8)


def corniche(F, x0, x1, y0, y1, z):
    """Corniche à denticules autour d'une pièce, au ras du plafond."""
    for a, b, mur, sens, axe in ((x0, x1, y0, 1, 0), (x0, x1, y1, -1, 0), (y0, y1, x0, 1, 1), (y0, y1, x1, -1, 1)):
        def bx(u0, u1, d, za, zb):
            f = mur + sens * d
            p, q = ((u0, min(mur, f), za), (u1, max(mur, f), zb)) if axe == 0 else ((min(mur, f), u0, za), (max(mur, f), u1, zb))
            E.monde(F, p, q, E.MOULURE)
        bx(a, b, .06, z - .15, z - .11), bx(a, b, .12, z - .065, z - .035), bx(a, b, .17, z - .035, z)
        for k in range(int((b - a) / .11)):
            bx(a + k * .11, a + k * .11 + .06, .10, z - .11, z - .065)


# ------------------------------------------------------------------ images peintes : marbres, tapis
def _grille(h, w):
    return np.mgrid[0:h, 0:w]


def _enregistre(nom, img, rug, zoom=1., crasse=.05):
    h, w, _ = img.shape
    f = E.SORTIE / "toiles" / nom / "diff.png"
    f.parent.mkdir(parents=True, exist_ok=True)
    o = bpy.data.images.new(nom, w, h, alpha=True)
    o.pixels = np.dstack((np.clip(img, 0, 1), np.ones((h, w))))[::-1].astype(np.float32).ravel()
    o.filepath_raw, o.file_format = str(f), "PNG"
    o.save()
    bpy.data.images.remove(o)
    d = E.TEX / "painted_plaster_wall"
    return E._ajoute(nom, dict(genre="tex", im=dict(C=str(f), N=str(d / "nor.jpg"), R=str(d / "rough.jpg")), teinte=[1., 1., 1.], gris=0., zoom=zoom, rug=rug, crasse=crasse))


def marbre(nom, fond, veine, graine, force=1.):
    """Marbre veiné, raccordable."""
    g = np.random.default_rng(graine)
    n = 1024
    i, j = _grille(n, n)

    def br(pas):
        k = n // pas
        T = g.uniform(-1, 1, (k, k))
        u, v = i / pas, j / pas
        a, b = u.astype(int), v.astype(int)
        fu, fv = u - a, v - b
        fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
        return (T[a % k, b % k] * (1 - fv) + T[a % k, (b + 1) % k] * fv) * (1 - fu) + (T[(a + 1) % k, b % k] * (1 - fv) + T[(a + 1) % k, (b + 1) % k] * fv) * fu

    tord = br(256) * 2.2 + br(64) * 1.0 + br(16) * .35
    img = np.array(fond)[None, None] * (1 + .25 * br(128) + .12 * br(32))[..., None]
    for freq, ep, q in ((2, .10, 1.0), (3, .06, .6), (7, .05, .35)):
        v = np.abs(np.sin((i * freq + j * (freq + 1)) * math.pi / n + tord * 1.6 + br(128) * 2))
        t = np.clip(1 - v / ep, 0, 1) * np.clip(br(128) * 1.5 + .55, 0, 1) * q * force
        img = img * (1 - t[..., None]) + np.array(veine)[None, None] * t[..., None]
    return _enregistre(nom, img, .14, .9)


def tapis(nom, lx, ly, fond, bordure, clair, accent, graine):
    """Tapis à la française : listels, bordure à rosaces et rinceaux, champ à treillis, médaillon central, écoinçons ; usé."""
    g = np.random.default_rng(graine)
    w, h = int(lx * 250), int(ly * 250)
    i, j = _grille(h, w)
    x, y = j / 250 - lx / 2, i / 250 - ly / 2
    img = np.zeros((h, w, 3)) + np.array(fond)
    mets = lambda masque, c: np.copyto(img, img * (1 - masque[..., None]) + np.array(c) * masque[..., None])
    doux = lambda d: np.clip(.5 - d * 250 / 1.5, 0, 1)

    def fleur(cx, cy, r, n, c1, c2, rot=0.):
        dx, dy = cx, cy
        rr, th = np.hypot(dx, dy), np.arctan2(dy, dx) + rot
        mets(doux(rr - r * (.78 + .22 * np.abs(np.cos(th * n / 2)) ** .5)), c1)
        mets(doux(rr - r * (.45 + .14 * np.cos(th * n))), c2)
        mets(doux(rr - r * .17), accent)

    d = np.minimum(lx / 2 - np.abs(x), ly / 2 - np.abs(y))                # distance au bord
    pas = .16                                                            # treillis du champ
    u, v = (x + y) / pas, (x - y) / pas
    mets(doux(np.minimum(np.abs(u - np.round(u)), np.abs(v - np.round(v))) * pas - .006), clair)
    fleur((np.mod(x + y + pas / 2, pas) - pas / 2 + np.mod(x - y + pas / 2, pas) - pas / 2) / 2 * 1.0, (np.mod(x + y + pas / 2, pas) - np.mod(x - y + pas / 2, pas)) / 2, .030, 6, accent, bordure)
    el = np.hypot(x / (lx * .30), y / (ly * .26))                          # médaillon
    th = np.arctan2(y / ly, x / lx)
    mets(doux((el - 1.0 - .09 * np.abs(np.cos(th * 8))) * .6), bordure)
    mets(doux((el - .93 - .08 * np.abs(np.cos(th * 8))) * .6), clair)
    mets(doux((el - .72 - .05 * np.cos(th * 16)) * .6), fond)
    mets(doux((el - .66) * .6), bordure)
    mets(doux((el - .60) * .6), clair)
    for k in range(12):
        a = math.tau * k / 12
        fleur(x - math.cos(a) * lx * .135, y - math.sin(a) * ly * .118, .075, 6, fond, clair, a)
    mets(doux(np.hypot(x, y) - .27 - .06 * np.abs(np.cos(np.arctan2(y, x) * 6))), fond)
    fleur(x, y, .22, 10, accent, clair)
    fleur(x, y, .11, 8, bordure, clair, .4)
    for s in (-1, 1):
        for t in (-1, 1):                                                # écoinçons
            r = np.hypot(x - s * (lx / 2 - .48), y - t * (ly / 2 - .48))
            th2 = np.arctan2(y - t * (ly / 2 - .48), x - s * (lx / 2 - .48))
            mets(doux(r - .46 - .05 * np.abs(np.cos(th2 * 10))) * doux(.48 - d), bordure)
            mets(doux(r - .36) * doux(.48 - d), clair)
            fleur(x - s * (lx / 2 - .62), y - t * (ly / 2 - .62), .15, 8, fond, accent)
    band = doux(d - .48)                                                 # la bordure
    mets(band, bordure)
    long_ = np.where((ly / 2 - np.abs(y)) < (lx / 2 - np.abs(x)), x, y)
    travers = d - .27
    mets(band * doux(np.abs(travers - .085 * np.sin(long_ * math.tau / .42)) - .016), clair)
    m = np.mod(long_ + .21, .42) - .21
    fleur(m, travers, .10, 8, clair, fond)
    m2 = np.mod(long_, .42) - .21
    fleur(m2, travers - .07 * np.sign(np.sin(long_ * math.tau / .84)), .042, 5, accent, clair)
    for a, b, c in ((0, .04, fond), (.04, .065, clair), (.065, .085, accent), (.44, .465, clair), (.465, .50, fond), (.50, .515, accent)):
        mets(doux(a - d) * doux(d - b), c)
    # trame, usure, poussière, fanure
    bruit = lambda p: np.kron(g.uniform(-1, 1, (h // p + 1, w // p + 1)), np.ones((p, p)))[:h, :w]

    def lisse(p):
        T = g.uniform(-1, 1, (h // p + 3, w // p + 3))
        a, b = (i / p).astype(int), (j / p).astype(int)
        fu, fv = i / p - a, j / p - b
        return (T[a, b] * (1 - fv) + T[a, b + 1] * fv) * (1 - fu) + (T[a + 1, b] * (1 - fv) + T[a + 1, b + 1] * fv) * fu

    img *= (1 + .13 * bruit(2) + .08 * bruit(5) + .10 * lisse(40))[..., None]
    use = np.clip((lisse(180) + lisse(60) * .5 - .15) * 1.6, 0, 1) * .55
    img = img * (1 - use[..., None]) + np.array((.33, .28, .22)) * use[..., None]
    img *= (1 - .22 * np.clip(lisse(300) + .3, 0, 1))[..., None]
    return _enregistre(nom, img, .97, 1., .1)


def pose_tapis(F, mat, x0, x1, y0, y1, pli=False):
    """Un quadrillage posé sur le parquet ; un coin retroussé si pli."""
    nx, ny = 24, 30
    def p(i, j):
        u, v = i / nx, j / ny
        z = ZP + .012
        x, y = x0 + (x1 - x0) * u, y0 + (y1 - y0) * v
        if pli:
            q = max(0., (u - .78) / .22 + (.22 - v) / .22 - 1.0)
            if q > 0:
                z += .10 * math.sin(min(1, q) * 2.6)
                x, y = x - q * .30, y + q * .30
        return (x, y, z)
    for j in range(ny):
        for i in range(nx):
            F.faces([p(i, j), p(i + 1, j), p(i + 1, j + 1), p(i, j + 1)], [(0, 1, 2, 3)],
                    [((i / nx, j / ny), ((i + 1) / nx, j / ny), ((i + 1) / nx, (j + 1) / ny), (i / nx, (j + 1) / ny))], mat)
    for j in range(ny * 4):                                              # franges des deux bouts
        pass
    for k in range(int((x1 - x0) / .025)):
        x = x0 + k * .025
        for y, s in ((y0, -1), (y1, 1)):
            E.pan(F, [(x, y, ZP + .008), (x + .008, y, ZP + .008), (x + .008 + .006 * math.sin(k), y + s * .07, ZP + .004), (x + .006 * math.sin(k), y + s * .07, ZP + .004)], E.NAPPE, True)
