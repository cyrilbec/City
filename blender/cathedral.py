"""Cathédrale Saint-Louis, d'après photographie.

Les hauteurs ont été relevées en pixels sur une vue frontale, corrigées de la
perspective, puis calées sur la hauteur publiée de la flèche (40 m, hors croix).
"""
import math

import portes
from details import (SLATE, TAU, TRIM, WALL, arch_trim, arched_window, band, column, disc, entablature, octagon, portal)

M = "stucco_clean"
COPPER, GREEN = "#6fa896", "#76837a"


def ring(b, F, s, z, r0, r1, d, out, n=36, a0=0., a1=TAU, col=TRIM):
    """Moulure annulaire (cadran, oculus, grand arc)."""
    P = lambda r, k, dd: F.p(s + r * math.cos(a0 + (a1 - a0) * k / n), dd, z + r * math.sin(a0 + (a1 - a0) * k / n))
    for k in range(n):
        b.face([P(r0, k, d - out), P(r1, k, d - out), P(r1, k + 1, d - out), P(r0, k + 1, d - out)], M, col)
        b.face([P(r1, k, d - out), P(r1, k, d), P(r1, k + 1, d), P(r1, k + 1, d - out)], M, col)
        b.face([P(r0, k + 1, d - out), P(r0, k + 1, d), P(r0, k, d), P(r0, k, d - out)], M, col)


def louvres(b, F, c, w, zb, zs, d):
    """Abat-sons : lames claires inclinées dans une baie cintrée."""
    r, top = w / 2, zs + w / 2
    b.arch_fill(F, c, w, zb, zs, d + .42, "iron")
    n = int((top - zb) / .17)
    for k in range(n):
        z = zb + (top - zb) * k / n
        h = r if z < zs else math.sqrt(max(0., r * r - (z - zs) ** 2))
        if h > .06:
            b.face([F.p(c - h, d + .1, z), F.p(c + h, d + .1, z), F.p(c + h, d + .22, z + .17), F.p(c - h, d + .22, z + .17)], M, "#bdbcb0")
            b.box(F, c - h, c + h, d + .085, d + .1, z - .03, z + .012, M, "#c9c8bb")
            b.face([F.p(c - h, d + .22, z + .15), F.p(c + h, d + .22, z + .15), F.p(c + h, d + .1, z - .02), F.p(c - h, d + .1, z - .02)], M, "#a3a296")


def flat_louvres(b, F, c, w, zb, zs, d):
    """Abat-sons rectangulaires du clocher, sous un tympan plein."""
    h = w / 2
    b.wall(F, c - h, c + h, zb, zs, "iron", (1, 1, 1), d + .42)
    b.arch_fill(F, c, w, zs, zs, d + .14, M, WALL)
    b.box(F, c - h, c + h, d + .02, d + .3, zs - .08, zs + .08, M, TRIM)
    n = int((zs - zb - .1) / .15)
    for k in range(n):
        z = zb + (zs - .1 - zb) * k / n
        b.box(F, c - h, c + h, d + .12, d + .13, z - .012, z + .012, M, "#b9b8ab")
        b.face([F.p(c - h, d + .12, z), F.p(c + h, d + .12, z), F.p(c + h, d + .3, z + .14), F.p(c - h, d + .3, z + .14)], M, "#b9b8ab")
        b.face([F.p(c - h, d + .3, z + .12), F.p(c + h, d + .3, z + .12), F.p(c + h, d + .12, z - .02), F.p(c - h, d + .12, z - .02)], M, "#8d8c80")


def courses(b, F, s0, s1, z0, z1, out=.05, h=.86):
    """Table d'enduit à faux joints d'appareil."""
    n = max(1, round((z1 - z0) / h))
    for k in range(n):
        a, e = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n
        b.box(F, s0, s1, -out, 0, a + (.008 if k else 0), e - (.008 if k < n - 1 else 0), M, TRIM)


def panel(b, F, s0, s1, z0, z1, out=.05, t=.07):
    """Cadre mouluré rectangulaire."""
    for a, e, p, q in ((s0, s0 + t, z0, z1), (s1 - t, s1, z0, z1), (s0 + t, s1 - t, z0, z0 + t), (s0 + t, s1 - t, z1 - t, z1)):
        b.box(F, a, e, -out, 0, p, q, M, TRIM)


GLYPH = {"I": (((.0, 0), (.0, 1), .24),), "V": (((-.3, 1), (0, 0), .24), ((.3, 1), (0, 0), .1)),
         "X": (((-.3, 1), (.3, 0), .24), ((.3, 1), (-.3, 0), .1))}


def numeral(b, F, zc, txt, ang, r0, h, d):
    """Chiffre romain rayonnant du cadran."""
    wid = {"I": .34, "V": .72, "X": .72}
    x = -sum(wid[c] for c in txt) / 2
    ca, sa = math.cos(ang), math.sin(ang)
    pt = lambda u, v: F.p((r0 + v) * sa + u * ca, d, zc + (r0 + v) * ca - u * sa)
    for c in txt:
        x += wid[c] / 2
        for (xa, ya), (xb, yb), t in GLYPH[c]:
            t *= h / 2
            a, e = (x + xa) * h, (x + xb) * h
            b.face([pt(a - t, ya * h), pt(e - t, yb * h), pt(e + t, yb * h), pt(a + t, ya * h)], "iron")
        for y in (0, 1):                                          # empattements
            w = (wid[c] / 2 - .04) * h
            b.face([pt(x * h - w, y * h), pt(x * h + w, y * h), pt(x * h + w, y * h + .012), pt(x * h - w, y * h + .012)], "iron")
        x += wid[c] / 2


def blind(b, F, s0, s1, z0, z1, c, w, zb, zs, d, depth=.16):
    """Pan de mur avec arcade aveugle."""
    b.arch_wall(F, s0, s1, z0, z1, [(c, w, zb, zs)], M, WALL, depth, d)
    b.arch_fill(F, c, w, zb, zs, d + depth, M, WALL)
    arch_trim(b, F, c, w, zb, zs, d)


def pilaster(b, F, s, w, d, z0, z1, out=.16):
    b.box(F, s - w / 2 - .05, s + w / 2 + .05, d - out - .05, d, z0, z0 + .28, M, TRIM)
    b.box(F, s - w / 2, s + w / 2, d - out, d, z0 + .28, z1 - .3, M, TRIM)
    for k, e in ((.3, .04), (.2, .09), (.1, .14)):
        b.box(F, s - w / 2 - e, s + w / 2 + e, d - out - e, d, z1 - k, z1 - k + .1, M, TRIM)
    # table rentrante
    if w > .4 and z1 - z0 > 2:
        b.box(F, s - w * .28, s + w * .28, d - out - .025, d - out, z0 + .6, z1 - .65, M, WALL)


def iron_cross(b, F, s, d, z, h, fancy=True):
    b.tube([F.p(s, d, z), F.p(s, d, z + h)], .035, "iron", n=6)
    zz = z + h * .68
    b.tube([F.p(s - h * .25, d, zz), F.p(s + h * .25, d, zz)], .033, "iron", n=6)
    for x, y in ((-h * .25, zz), (h * .25, zz), (0, z + h)):
        disc(b, F, s + x, y, .075, d - .03, d + .03, "iron", (1, 1, 1), 10)
    if fancy:
        for sx in (-1, 1):
            for q in (zz + .2, zz - .2):
                pts = [F.p(s + sx * (.06 + .16 * t), d, q + .1 * math.sin(t * 5)) for t in (k / 6 for k in range(7))]
                b.tube(pts, .014, "iron")
            b.tube([F.p(s + sx * .28, d, z), F.p(s + sx * .2, d, z + h * .16), F.p(s, d, z + h * .3)], .02, "iron")


def slate_cross(b, G, c, z, h):
    """Croix à deux traverses, plaquée sur l'ardoise des flèches latérales (repère incliné)."""
    for s0, s1, z0, z1 in ((-.09, .09, 0, 1), (-.3, .3, .56, .66), (-.2, .2, .76, .85), (-.14, .14, -.04, .05)):
        b.box(G, c + s0 * h * .55, c + s1 * h * .55, -.1, -.02, z + z0 * h, z + z1 * h, "iron")


def spire(b, F, s, d, r, z0, z1, n=8, edge=True, marks=()):
    """Flèche d'ardoise : légère cassure au pied, arêtiers métalliques."""
    h = z1 - z0
    for z, w in marks:                                              # losanges d'ardoise verte
        for k in range(n):
            a = TAU * k / n
            R = (r * .95 + (.06 - r * .95) * (z - z0 - h * .03) / (h * .97)) * math.cos(math.pi / n)
            G, q = F.at(s, d, 0, a + math.pi / 2), (r * .95) * math.cos(math.pi / n) / (h * .97)
            P = lambda x, y: G.p(x, -(R - q * y) - .025, z + y)
            b.face([P(0, -w), P(w * .62, 0), P(0, w), P(-w * .62, 0)], "slate", GREEN)
    r1, r2 = r * .95, .06
    zk = z0 + h * .03
    b.frustum(F, s, d, r, r1, z0, zk, n, "slate", SLATE)
    b.frustum(F, s, d, r1, r2, zk, z1, n, "slate", SLATE)
    if edge:
        for k in range(n):
            a = math.pi / n + TAU * k / n
            b.tube([F.p(s + (r1 + .02) * math.cos(a), d + (r1 + .02) * math.sin(a), zk), F.p(s + r2 * math.cos(a), d + r2 * math.sin(a), z1)], .035, "slate", "#4a3d40")


def centre(b, F, mobiles=None):
    """Avant-corps : trois ordres superposés, horloge et fronton. mobiles : collection parente des vantaux ouvrables du portail (intérieur
    modélisé, blender/portes.py) ; None : vantaux rabattus fixes."""
    H = 6.7
    L1, L2, L3, TOP = 7.6, 14.5, 19.7, 20.9
    # -- murs percés
    b.arch_wall(F, -3.7, 3.7, 0, L1, [(0, 3.2, 0, 3.95)], M, WALL, .5)
    portal(b, F, 0, 3.2, 3.95, .2, ouvert=True, vantaux=mobiles is None)          # porte principale ouverte : on entre dans la nef
    if mobiles is not None:
        portes.cathedrale(F, mobiles)
    b.arch_wall(F, -3.7, 3.7, L1, L2, [(0, 3.1, 8.45, 11.3)], M, WALL, .3)
    b.arch_fill(F, 0, 3.1, 8.45, 11.3, .3, M, WALL)
    arch_trim(b, F, 0, 3.1, 8.45, 11.3, 0)
    for c in (-.73, .73):
        b.arch_fill(F, c, 1.12, 8.7, 10.6, .27, "leaded")
        band(b, F, c, 1.12, 8.7, 10.6, .3, .13, .09)
    b.box(F, -1.55, 1.55, -.08, .3, 11.2, 11.36, M, TRIM)
    b.box(F, -1.5, 1.5, .12, .3, 8.45, 8.7, M, TRIM)
    ops = [(c, .62, 14.95, 16.05) for c in (-1.15, 0, 1.15)]
    b.arch_wall(F, -3.7, 3.7, L2, TOP - .2, ops, M, WALL, .22)
    for c, w, zb, zs in ops:
        b.arch_fill(F, c, w, zb, zs, .2, "leaded" if c == 0 else M, WALL)
        arch_trim(b, F, c, w, zb, zs, 0)
    for s in (-1, 1):
        a, e = sorted((3.7 * s, H * s))
        c = 5.0 * s
        blind(b, F, a, e, 0, L1, c, 2.1, 1.1, 4.45, 0)
        blind(b, F, a, e, L1, L2, c, 2.15, 8.5, 11.5, 0)
        b.arch_wall(F, a, e, L2, TOP - .2, [(c, .62, 15.2, 16.75)], M, WALL, .3)
        arched_window(b, F, c, .62, 15.2, 16.75, 0, "leaded")
        b.box(F, c - .75, c + .75, -.1, 0, 15.02, 15.16, M, TRIM)
        b.box(F, c - 1.05, c + 1.05, -.06, 0, 16.68, 16.8, M, TRIM)
        b.box(F, c - 1.05, c + 1.05, -.05, 0, 4.4, 4.5, M, TRIM)
        b.box(F, c - 1.07, c + 1.07, -.05, 0, 11.45, 11.55, M, TRIM)
        ring(b, F, c, 18.05, .32, .42, 0, .045, 20)
        ring(b, F, c, 16.75, .68, .78, 0, .045, 18, 0, math.pi)
        # retour latéral de l'avant-corps
        G = F.at(H * s, 0 if s > 0 else 6., 0, math.pi / 2 * s)
        b.wall(G, 0, 6., 0, TOP - .2, M, WALL)
    # plaques commémoratives, médaillons et tableau des messes
    b.box(F, -5.4, -4.7, .1, .16, 1.9, 2.8, "bronze")
    disc(b, F, -5.05, 2.8, .2, .1, .16, "bronze", (1, 1, 1), 20)
    for s in (-1, 1):
        ring(b, F, 6.28 * s, 3.05, .2, .3, -.22, .06, 24)
        ring(b, F, 6.28 * s, 3.05, .05, .1, -.22, .05, 14)
        b.box(F, 6.28 * s - .26, 6.28 * s + .26, -.3, -.24, 1.55, 2.6, "trimc", "#e9e8e2")
        b.box(F, 6.28 * s - .2, 6.28 * s + .2, -.306, -.3, 2.38, 2.5, "iron")
        for q in range(6):
            b.box(F, 6.28 * s - .18, 6.28 * s + .12 - .05 * (q % 3), -.304, -.3, 1.7 + q * .1, 1.72 + q * .1, "iron")
        for x, z, o in ((2.25, 6.15, .72), (3.35, 6.15, .72), (6.28, 6.15, .28)):      # disques de la frise
            disc(b, F, x * s, z, .25, -o - .035, -o, M, TRIM, 24)
    # -- ordres : colonnes jumelées au centre, pilastres aux angles
    for s in (-1, 1):
        x0, x1 = sorted((1.72 * s, 3.88 * s))
        for z0, zc, ze, zt, r in ((0, .75, 5.65, L1, .31), (L1, 8.45, 12.95, L2, .27)):
            b.box(F, x0, x1, -.82, 0, z0, zc - .12, M, TRIM)                     # piédestal
            b.box(F, x0 - .07, x1 + .07, -.89, 0, zc - .12, zc, M, TRIM)
            b.box(F, x0 + .15, x1 - .15, -.845, -.82, z0 + .16, zc - .24, M, WALL)
            for x in (2.25, 3.35):
                column(b, F, x * s, -.42, zc, ze, r)
            entablature(b, F, x0 + .06, x1 - .06, -.72, 0, ze, zt - ze, .3, False)
        # troisième ordre, en deux registres
        b.box(F, x0, x1, -.6, 0, L2, 15.15, M, TRIM)
        for x in (2.25, 3.35):
            pilaster(b, F, x * s, .5, 0, 15.15, 16.8, .42)
            pilaster(b, F, x * s, .46, 0, 16.95, 18.75, .4)
        b.box(F, x0 + .1, x1 - .1, -.52, 0, 16.8, 16.95, M, TRIM)
        entablature(b, F, x0 + .08, x1 - .08, -.48, 0, 18.75, L3 - 18.75, .22, False)
        for z0, z1 in ((0, 5.65), (L1, 12.95), (L2, 18.75)):
            pilaster(b, F, 6.28 * s, .66, 0, z0, z1, .22)
            entablature(b, F, *sorted((5.9 * s, 6.72 * s)), -.28, 0, z1, {0: 1.95, L1: 1.55, L2: .95}[z0], .24, False)
        # corniches filantes
        a, e = sorted((3.7 * s, H * s))
        for z0, h in ((6.55, 1.05), (13.6, .9), (18.95, .75)):
            entablature(b, F, a, e, -.1, 0, z0, h, .24, False)
    for z0, h in ((6.55, 1.05), (13.6, .9)):
        entablature(b, F, -1.8, 1.8, -.1, 0, z0, h, .24, False)
    b.box(F, -1.8, 1.8, -.14, 0, 16.75, 16.92, M, TRIM)
    # -- horloge
    zc = 18.25
    ring(b, F, 0, zc, 1.05, 1.22, 0, .2, 48)
    ring(b, F, 0, zc, 1.22, 1.5, 0, .11, 48)
    disc(b, F, 0, zc, 1.06, -.1, 0, "clock", (1, 1, 1))
    ring(b, F, 0, zc, 1.0, 1.07, -.08, .05, 60, col="#26231f")
    ring(b, F, 0, zc, .635, .645, -.098, .006, 60, col="#26231f")
    for k in range(60):
        a = TAU * k / 60
        b.tube([F.p(q * math.sin(a), -.108, zc + q * math.cos(a)) for q in (.94, .985)], .012 if k % 5 == 0 else .005, "iron")
    for k, t in enumerate(("XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI")):
        numeral(b, F, zc, t, TAU * k / 12, .68, .22, -.108)
    for a, l, t in ((math.radians(62), .5, .035), (math.radians(48), .82, .025)):    # 2 h 08, comme sur la photo
        b.tube([F.p(-.12 * math.sin(a), -.14, zc - .12 * math.cos(a)), F.p(l * math.sin(a), -.14, zc + l * math.cos(a))], t, "iron")
    # -- fronton et attique
    top = 21.15
    for s in (-1, 1):
        for k, (dz, o) in enumerate(((0., .62), (.16, .74), (.3, .82))):
            p = [F.p(4.0 * s, -o, L3 - .1 + dz), F.p(0, -o, top - .3 + dz), F.p(0, 0, top - .3 + dz), F.p(4.0 * s, 0, L3 - .1 + dz)]
            q = [F.p(4.0 * s, -o, L3 + .06 + dz), F.p(0, -o, top - .14 + dz), F.p(0, 0, top - .14 + dz), F.p(4.0 * s, 0, L3 + .06 + dz)]
            for f in ((p[0], p[1], q[1], q[0]), (q[0], q[1], q[2], q[3]), (p[3], p[2], p[1], p[0]), (p[0], q[0], q[3], p[3])):
                b.face(list(f) if s < 0 else list(f)[::-1], M, TRIM)
    b.box(F, -H + .15, H - .15, .12, .62, L3, TOP - .18, M, WALL)
    b.box(F, -H + .05, H - .05, .02, .72, TOP - .18, TOP, M, TRIM)
    for s in (-1, 1):
        a, e = sorted((5.75 * s, 6.65 * s))
        b.box(F, a, e, -.1, .8, L3, TOP + .1, M, TRIM)
        b.box(F, a - .08, e + .08, -.18, .88, TOP + .1, TOP + .28, M, TRIM)
    b.flat(F, -H, H, .3, VOUTE0, L3 + .1, "roof_flat")    # s'arrête devant la voûte intérieure


def side_bay(b, F, s):
    """Travée basse entre l'avant-corps et la tour : portail, baie à fronton, gâble à volutes."""
    a, e = sorted((6.7 * s, 10.2 * s))
    c, d = 8.3 * s, .85
    L1, L2 = 7.6, 14.5
    b.arch_wall(F, a, e, 0, L1, [(c, 2.0, 0, 3.75)], M, WALL, .45, d)
    portal(b, F, c, 2.0, 3.75, d + .12)
    G = F.at(0, d)
    for x0, x1, z0, z1 in ((a + .1, a + .19, .5, 5.95), (e - .19, e - .1, .5, 5.95), (a + .19, e - .19, 5.86, 5.95)):
        b.box(G, x0, x1, -.05, 0, z0, z1, M, TRIM)
    for q in (-1, 1):
        disc(b, G, c + 1.12 * q, 5.2, .2, -.05, 0, M, TRIM, 22)
        b.box(G, c + 1.28 * q - .1, c + 1.28 * q + .1, -.08, 0, 3.66, 3.82, M, TRIM)
    b.arch_wall(F, a, e, L1, L2, [(c, 1.42, 8.35, 10.6)], M, WALL, .35, d)
    arched_window(b, F, c, 1.42, 8.35, 10.6, d, "leaded", bars=None)
    for q in (-1, 1):
        b.box(F, c + q * 1.18 - .11, c + q * 1.18 + .11, d - .09, d, 8.28, 11.95, M, TRIM)
    b.box(F, c - 1.3, c + 1.3, d - .16, d, 8.1, 8.28, M, TRIM)
    b.box(F, c - 1.15, c + 1.15, d - .2, d, 11.95, 12.1, M, TRIM)
    for q in (-1, 1):
        b.box(F, c + q * .95 - .1, c + q * .95 + .1, d - .16, d, 11.5, 11.95, M, TRIM)
        p = [F.p(c + 1.22 * q, d - .24, 12.1), F.p(c, d - .24, 12.55), F.p(c, d - .24, 12.72), F.p(c + 1.22 * q, d - .24, 12.27)]
        b.face(p[::-1] if q > 0 else p, M, TRIM)
        t = [F.p(c + 1.22 * q, d - .24, 12.27), F.p(c, d - .24, 12.72), F.p(c, d, 12.72), F.p(c + 1.22 * q, d, 12.27)]
        b.face(t[::-1] if q > 0 else t, M, TRIM)
    b.face([F.p(c - 1.15, d - .05, 12.1), F.p(c + 1.15, d - .05, 12.1), F.p(c, d - .05, 12.6)], M, WALL)
    for z, h in ((6.75, .85), (13.6, .9)):
        entablature(b, F, a, e, d - .08, d, z, h, .2, False)
    blind(b, F, a, e, L2, 16.75, c, 2.05, 14.75, 15.4, d, .14)
    b.box(F, a, e, d, d + .6, L2, 16.7, M, WALL)
    b.box(F, a, e, d - .14, d + .7, 16.65, 16.85, M, TRIM)
    prof = [(1.45, 16.85), (1.42, 17.05), (1.2, 17.2), (.98, 17.42), (.9, 17.72), (.62, 17.82), (.56, 18.2), (.36, 18.28), (.33, 18.5)]
    pts = [(c - x, z) for x, z in prof] + [(c + x, z) for x, z in prof[::-1]]
    b.face([F.p(x, d, z) for x, z in pts[::-1]], M, WALL)
    b.face([F.p(x, d + .4, z) for x, z in pts], M, WALL)
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        b.face([F.p(x0, d - .06, z0), F.p(x1, d - .06, z1), F.p(x1, d + .46, z1), F.p(x0, d + .46, z0)][::-1], M, TRIM)
        b.face([F.p(x0, d - .06, z0 - .1), F.p(x1, d - .06, z1 - .1), F.p(x1, d - .06, z1), F.p(x0, d - .06, z0)], M, TRIM)
    iron_cross(b, F, c, d + .2, 18.5, 1.6)


def corner_tower(b, F, s):
    """Tour octogonale : soubassement, étage vitré, étage d'abat-sons, flèche et coq."""
    cs, cd, r = 12.0 * s, 2.35, 2.78
    L1, L2, L3 = 7.6, 14.8, 20.3
    for k, G, L in octagon(F, cs, cd, r):
        m = L / 2
        b.wall(G, 0, L, 0, L1, M, WALL)
        main = k == 5                                               # pan de façade
        courses(b, G, .3, L - .3, .95, 3.75 if main else 6.35)
        if main:
            courses(b, G, .3, L - .3, 5.85, 6.35)
            for x0, x1 in ((.3, m - .42), (m + .42, L - .3)):
                courses(b, G, x0, x1, 3.75, 5.85)
            b.box(G, m - .4, m + .4, -.012, 0, 4.0, 5.6, "iron")
            for q in range(4):
                b.box(G, m - .4 + .8 * q / 3 - .014, m - .4 + .8 * q / 3 + .014, -.03, -.01, 4.0, 5.6, M, TRIM)
            for q in range(6):
                b.box(G, m - .4, m + .4, -.03, -.01, 4.0 + 1.6 * q / 5 - .014, 4.0 + 1.6 * q / 5 + .014, M, TRIM)
            b.box(G, m - .5, m + .5, -.11, 0, 3.84, 3.98, M, TRIM)
            b.arch_wall(G, 0, L, L1, L2, [(m, 1.2, 9.0, 10.75)], M, WALL, .34)
            arched_window(b, G, m, 1.2, 9.0, 10.75, 0, "leaded", bars=None)
            band(b, G, m, 1.75, 8.9, 10.75, 0, .07, .06)
            b.box(G, m - .95, m + .95, -.14, 0, 8.72, 8.9, M, TRIM)
            b.box(G, m - .75, m + .75, -.08, 0, 8.5, 8.72, M, TRIM)
        else:
            b.wall(G, 0, L, L1, L2, M, WALL)
            if k in (3, 4, 6, 7):                                   # arcades feintes des pans coupés
                band(b, G, m, 1.2, 9.1, 10.75, 0, .08, .05)
                for q, (h, w) in enumerate(((.72, .75), (.62, .12), (.5, .1))):
                    b.box(G, m - .72 + .1 * q, m + .72 - .1 * q, -.05, 0, 9.02 - .09 * q, 9.1 - .09 * q, M, TRIM)
        b.arch_wall(G, 0, L, L2, L3, [(m, 1.12, 15.5, 17.25)], M, WALL, .4)
        louvres(b, G, m, 1.12, 15.5, 17.25, 0)
        arch_trim(b, G, m, 1.12, 15.5, 17.25, 0)
        panel(b, G, .42, L - .42, 18.45, 19.15, .045, .05)
        ring(b, G, m, 18.8, .14, .2, 0, .05, 18)
        for z0, z1 in ((L1 + .1, 13.2), (L2 + .2, 19.3)):           # chaînes d'angle
            for x0, x1 in ((0, .2), (L - .2, L)):
                b.box(G, x0, x1, -.05, 0, z0, z1, M, TRIM)
        nd = int(L / .16)
        for q in range(nd):                                         # denticules sous le chéneau
            x = L * (q + .5) / nd
            b.box(G, x - .04, x + .04, -.3, -.05, L3 - .24, L3 - .14, M, TRIM)
    oc = lambda r0, r1, z0, z1, mat=M, col=TRIM: b.frustum(F, cs, cd, r0, r1, z0, z1, 8, mat, col)
    oc(r + .22, r + .18, 0, .55)
    oc(r + .18, r + .03, .55, .75)
    for z in (6.75, 13.25, 14.15, 19.35):
        oc(r + .05, r + .09, z, z + .3)
        oc(r + .09, r + .34, z + .3, z + .55)
        oc(r + .36, r + .36, z + .55, z + .68)
        oc(r + .36, r + .05, z + .68, z + .82)
    oc(r + .38, r + .4, L3 - .07, L3 + .02, "iron", (1, 1, 1))
    oc(r + .34, 2.62, L3 + .02, L3 + .3, "iron", (1, 1, 1))             # jupe de zinc noir
    spire(b, F, cs, cd, 2.6, L3 + .3, 30.0, marks=((25.1, .34), (26.1, .28)))
    # croix sur le pan de face, inclinée comme l'ardoise
    ap = 2.6 * .95 * math.cos(math.pi / 8)
    k = ap / (30.0 - L3 - .58)
    z = 22.1
    Q = lambda x, y, e=.06: F.p(cs + x, cd - k * (30.0 - z - y) - e, z + y)
    for x0, x1, y0, y1 in ((-.07, .07, 0, 2.15), (-.62, .62, 1.18, 1.32), (-.42, .42, 1.68, 1.8), (-.2, .2, -.1, .02), (-.16, .16, 2.12, 2.22)):
        P = [Q(x0, y0), Q(x1, y0), Q(x1, y1), Q(x0, y1)]
        S = [Q(x0, y0, -.02), Q(x1, y0, -.02), Q(x1, y1, -.02), Q(x0, y1, -.02)]
        b.face(P, "trimc", "#5b5a50")
        for u in range(4):
            b.face([P[(u + 1) % 4], P[u], S[u], S[(u + 1) % 4]], "trimc", "#4a4942")
    st = [Q((.3 if u % 2 == 0 else .12) * math.sin(TAU * u / 10), 2.62 + (.3 if u % 2 == 0 else .12) * math.cos(TAU * u / 10)) for u in range(10)]
    for u in range(10):
        b.face([Q(0, 2.62, .1), st[(u + 1) % 10], st[u]], "trimc", "#5b5a50")
    # épi de faîtage et coq
    b.frustum(F, cs, cd, .16, .05, 29.8, 30.3, 10, "iron")
    b.tube([F.p(cs, cd, 30), F.p(cs, cd, 32.1)], .03, "iron")
    for q in range(5):
        for t in range(4):
            a = TAU * t / 4
            z, w = 30.35 + q * .28, .3 - q * .045
            b.tube([F.p(cs + w * u * math.cos(a), cd + w * u * math.sin(a), z + .22 * math.sin(u * 4.2)) for u in (0, .3, .6, .85, 1)], .013, "iron")
    b.tube([F.p(cs - .28, cd, 32.35), F.p(cs - .05, cd, 32.15), F.p(cs + .12, cd, 32.2), F.p(cs + .22, cd, 32.42), F.p(cs + .34, cd, 32.38)], .07, "iron", n=6)


def bell_tower(b, F):
    """Clocher : souche carrée à baies jumelées sous un grand arc, oculus, flèche à lucarnes."""
    T, w = F.at(0, 3.45), 2.82
    z0, z1 = 19.6, 27.5
    for k in range(4):
        G = T.at(0, 0, 0, math.pi / 2 * k).at(-w, -w)
        c = w
        ops = [(c - .78, 1.06, 21.35, 23.5), (c + .78, 1.06, 21.35, 23.5)]
        b.arch_wall(G, 0, 2 * w, z0, z1, ops, M, WALL, .45)
        for s, ow, zb, zs in ops:
            flat_louvres(b, G, s, ow, zb, zs, 0)
            band(b, G, s, ow, zb, zs, 0, .12, .07)
            band(b, G, s, ow + .24, zb, zs, 0, .05, .11)
        column(b, G, c, -.1, 21.35, 23.55, .13)
        ring(b, G, c, 23.75, 1.72, 1.9, 0, .13, 36, 0, math.pi)
        ring(b, G, c, 23.75, 1.9, 1.96, 0, .17, 36, 0, math.pi)
        ring(b, G, c, 23.75, 1.52, 1.58, 0, .07, 36, 0, math.pi)
        ring(b, G, c, 24.75, .31, .47, 0, .1, 26)
        disc(b, G, c, 24.75, .31, -.03, 0, "leaded", (1, 1, 1), 22)
        for x in (-.1, .1):
            b.box(G, c + x - .015, c + x + .015, -.05, -.03, 24.47, 25.03, M, TRIM)
            b.box(G, c - .28, c + .28, -.05, -.03, 24.75 + x - .015, 24.75 + x + .015, M, TRIM)
        for x in (.3, 2 * w - .3):
            pilaster(b, G, x, .5, 0, 20.9, 23.75, .2)
            pilaster(b, G, x, .5, 0, 23.85, 26.2, .2)
        for x in (.8, 2 * w - .8):
            pilaster(b, G, x, .3, 0, 20.9, 23.75, .12)
        for a, e in ((0, .98), (2 * w - .98, 2 * w)):
            b.box(G, a, e, -.26, 0, 23.62, 23.82, M, TRIM)
        entablature(b, G, 0, 2 * w, -.18, .3, 26.15, z1 - 26.15, .34, False)
    b.box(T, -w - .56, w + .56, -w - .56, w + .56, z1, z1 + .16, "trimc", COPPER)
    b.frustum(T, 0, 0, (w + .5) * 1.414, (w + .1) * 1.414, z1 + .16, z1 + .34, 4, "trimc", COPPER)
    zs, zt, r = z1 + .2, 41.0, 3.08
    spire(b, T, 0, 0, r, zs, zt, marks=((31.2, .42),))
    # lucarnes d'abat-sons sur les quatre faces
    for k in range(4):
        G = T.at(0, 0, 0, math.pi / 2 * k)
        y = -2.5
        for x in (-.56, .56):
            b.box(G, x - .09, x + .09, y, -.6, 28.5, 32.3, "slate", "#4a3d40")
        b.box(G, -.62, .62, y, -1.2, 28.35, 28.52, "slate", "#4a3d40")
        b.box(G, -.72, .72, y - .1, -.9, 32.25, 32.37, "slate", "#4a3d40")
        b.face([G.p(-.72, y - .1, 32.37), G.p(.72, y - .1, 32.37), G.p(0, y - .1, 32.82)], "slate", "#4a3d40")
        for s in (-1, 1):
            p = [G.p(.72 * s, y - .1, 32.37), G.p(0, y - .1, 32.82), G.p(0, -.7, 32.82), G.p(.72 * s, -.7, 32.37)]
            b.face(p if s < 0 else p[::-1], "slate", SLATE)
        b.box(G, -.47, .47, y + .28, y + .3, 28.5, 32.25, "iron")
        for q in range(20):
            z = 28.56 + q * .18
            b.face([G.p(-.47, y + .03, z), G.p(.47, y + .03, z), G.p(.47, y + .22, z + .16), G.p(-.47, y + .22, z + .16)], "trimc", "#6a6660")
    b.frustum(T, 0, 0, .13, .1, zt - .2, zt + .15, 10, "iron")
    for q in range(6):                                              # boule
        a, e = -math.pi / 2 + math.pi * q / 6, -math.pi / 2 + math.pi * (q + 1) / 6
        b.frustum(T, 0, 0, .24 * math.cos(a) + .001, .24 * math.cos(e) + .001, zt + .3 + .24 * math.sin(a), zt + .3 + .24 * math.sin(e), 16, "gold", smooth=True, cap=False)
    for x in (-.055, .055):                                         # croix ajourée
        b.tube([T.p(x, 0, zt + .5), T.p(x, 0, zt + 2.1)], .028, "iron", n=6)
    for z in (-.055, .055):
        b.tube([T.p(-.62, 0, zt + 1.5 + z), T.p(.62, 0, zt + 1.5 + z)], .028, "iron", n=6)


# Coque autour de l'intérieur (references/cathedrale_st_louis/plan_modelisation.json) : son origine est ici à y = .5, z = .5.
NEF, CORNICHE, FAITAGE, CROUPE = 63.1, 13.2, 25., 6.2       # fond de nef ; toit couvrant la voûte (clé à 22 m) ; croupe qui le cache derrière la façade
AVANT, L3_PLAT, VOUTE0 = 6.7, 19.8, 6.45                    # avant-corps : demi-largeur, toit plat ; fin du toit plat, devant la voûte (y = 6,5)
TRAVEES = [6.5 + 5.75 * k for k in range(9)]                # axes des colonnes intérieures


def nave(b, F):
    HW, D, zn, hr = 12.8, NEF, CORNICHE, FAITAGE - CORNICHE
    b.box(F, -HW - .3, HW + .3, 2.2, D, -.4, .5, M, "#a39f94")
    for s in (-1, 1):
        G = F.at(HW * s, 4. if s > 0 else D, 0, math.pi / 2 * s)
        L = D - 4.
        pos = lambda y: y - 4. if s > 0 else D - y
        mid = [pos(y + 2.875) for y in TRAVEES[:-1]]
        low = [(c, 2., 1.5, 5.) for k, c in enumerate(mid) if s > 0 or k > 1]      # à gauche, une chapelle occupe les deux premières travées
        top = [(c, 1.7, 7.9, 10.4) for c in mid]                                    # fenêtres des galeries
        b.arch_wall(G, 0, L, 0, 6.9, low, M, WALL, .35)
        b.arch_wall(G, 0, L, 6.9, zn, top, M, WALL, .35)
        for c, w, zb, zs in low + top:
            arched_window(b, G, c, w, zb, zs, 0, "stained")
            b.box(G, c - w / 2 - .2, c + w / 2 + .2, -.16, .1, zb - .16, zb, M, TRIM)
        b.box(G, 0, L, -.12, 0, 6.55, 6.85, M, TRIM)
        for y in (4.4, *TRAVEES, TRAVEES[-1] + 5.3, D - .4):
            x = pos(y)
            b.box(G, max(0, x - .4), min(L, x + .4), -.35, 0, 0, zn - 1, M, TRIM)
        entablature(b, G, 0, L, -.1, .4, zn - 1., 1., .4, False)
        x = HW + .45
        P = [F.p(x * s, 1.4, zn), F.p(0, CROUPE, zn + hr), F.p(0, D, zn + hr), F.p(x * s, D, zn)]
        sl = math.hypot(x, hr)
        b.face(P[::-1] if s < 0 else P, "slate", SLATE, [(1.4, 0), (CROUPE, sl), (D, sl), (D, 0)][::-1 if s < 0 else 1])
    # croupe, sans la partie enfermée dans l'avant-corps (sous son toit plat) : elle traverserait la tribune de l'orgue
    x, sl = HW + .45, math.hypot(CROUPE - 1.4, hr)
    uv = lambda s, y: (s + x, (y - 1.4) / (CROUPE - 1.4) * sl)
    yc = 1.4 + (L3_PLAT - zn) / hr * (CROUPE - 1.4)                 # la croupe passe au-dessus du toit plat
    yb = 1.4 + (1 - AVANT / x) * (CROUPE - 1.4)                     # bord de la croupe au droit des murs de l'avant-corps
    wc = x * (1 - (yc - 1.4) / (CROUPE - 1.4))
    for pts in ([(-wc, yc), (wc, yc), (0, CROUPE)], [(AVANT, 1.4), (x, 1.4), (AVANT, yb)], [(-x, 1.4), (-AVANT, 1.4), (-AVANT, yb)]):
        b.face([F.p(s, y, zn + hr * (y - 1.4) / (CROUPE - 1.4)) for s, y in pts], "slate", SLATE, [uv(s, y) for s, y in pts])
    G = F.at(HW, D, 0, math.pi)
    W2 = 2 * HW
    ops = [(W2 * .2, 1.9, 4., 8.), (W2 / 2, 3.2, 3.6, 8.2), (W2 * .8, 1.9, 4., 8.)]
    b.arch_wall(G, 0, W2, 0, zn, ops, M, WALL, .4)
    for c, w, zb, zs in ops:
        arched_window(b, G, c, w, zb, zs, 0, "stained")
    for x in (.45, W2 * .34, W2 * .66, W2 - .45):
        b.box(G, x - .45, x + .45, -.3, 0, 0, zn - 1, M, TRIM)
    entablature(b, G, 0, W2, -.2, .3, zn - 1., 1., .4)
    ring(b, G, W2 / 2, zn + 4.6, 1.15, 1.5, 0, .14)
    disc(b, G, W2 / 2, zn + 4.6, 1.16, -.05, 0, "stained", (1, 1, 1))
    b.face([F.p(HW, D, zn), F.p(-HW, D, zn), F.p(0, D, zn + hr - .1)], M, WALL)
    for s in (-1, 1):                                        # vitraux bleus, de part et d'autre du retable
        b.box(G, W2 / 2 + s * 8 - .62, W2 / 2 + s * 8 + .62, -.08, 0, 14.38, 16.62, M, TRIM)
        b.wall(G, W2 / 2 + s * 8 - .5, W2 / 2 + s * 8 + .5, 14.5, 16.5, "stained", (1, 1, 1), -.09)
        q = [(s * (HW + .45), zn - .05), (0, zn + hr - .05), (0, zn + hr + .3), (s * (HW + .45), zn + .3)]      # rive du pignon
        f = [F.p(x, D + .22, z) for x, z in q]
        b.face(f if s < 0 else f[::-1], M, TRIM)
        f = [F.p(*k) for k in ((q[0][0], D + .22, q[0][1]), (0, D + .22, q[1][1]), (0, D, q[1][1]), (q[0][0], D, q[0][1]))]
        b.face(f[::-1] if s < 0 else f, M, TRIM)


def entree(b, F):
    """Porte principale ouverte : marches sur le parvis, seuil, revers de la façade côté nef (y = 0,5, sol intérieur à z = 0,5)."""
    for k in range(3):                                       # trois marches de 0,125 m entre les piédestaux, puis le seuil
        b.box(F, -1.55, 1.55, -.9 + .3 * k, 0, 0, .125 * (k + 1), "flagstone")
    b.box(F, -1.59, 1.59, 0, .5, 0, .5, "flagstone")
    G = F.at(0, .5, 0, math.pi)                               # face tournée vers la nef
    b.arch_wall(G, -AVANT + .01, AVANT - .01, .5, L3_PLAT - .05, [(0, 3.2, .5, 3.95)], M, WALL, 0.)


def cathedral(b, F0, depth, inst, mobiles=None):
    F = F0.at(0, 4.0, .16)
    b.box(F, -10.6, 10.6, -3.1, 1, 0, .15, "flagstone")
    for s in (-1, 1):
        for x in (1.75, 4.5, 6.95, 9.7):
            inst.add("bollard", F.p(s * x, -2.8, .15), F.angle)
        for x0, x1 in ((1.75, 4.5), (4.5, 6.95)):
            n = round((x1 - x0) / 1.)
            for k in range(n):
                x = min(s * (x0 + (x1 - x0) * k / n), s * (x0 + (x1 - x0) * (k + 1) / n))
                inst.add("low_fence", F.p(x, -2.8, .15), F.angle, ((x1 - x0) / n, 1, 1))
        for x, a in ((1.75, 1.25), (6.95, 1.1), (9.7, 1.9)):                 # vantaux rabattus
            inst.add("low_fence", F.p(s * x, -2.8, .15), F.angle + (a if s > 0 else math.pi - a), (1.2, 1, 1))
        inst.add("flag_la" if s < 0 else "flag_fdl", F.p(s * 7.15, .8, 4.3), F.angle)
    inst.add("flag_us", F.p(-1.75, -.1, 4.5), F.angle)
    inst.add("flag_vat", F.p(1.75, -.1, 4.5), F.angle)
    F = F.at(0, 0, .15)
    centre(b, F, mobiles)
    for s in (-1, 1):
        side_bay(b, F, s)
        corner_tower(b, F, s)
    bell_tower(b, F)
    nave(b, F)
    entree(b, F)
    # jardin Saint-Antoine, derrière le chevet
    b.flat(F0, -14, 14, NEF + 5.5, depth - 1, .19, "grass")
    for x, y in ((-9, 0), (9, 0), (-4, 7), (5, 8)):
        inst.add("tree1" if x > 0 else "tree0", F0.p(x, NEF + 14 + y, .16), x, .85)
    return F                                                  # repère de la nef : l'intérieur s'y place (interieur.py)
