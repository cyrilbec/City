"""Commerces : vitrines garnies, étals de trottoir, fleurs, stores, bacs et plantes grimpantes."""
import math
import random

from meshbuf import ID, Frame, MeshBuf, shade

TAU = 2 * math.pi
GAY = ("#b3243c", "#d89a22", "#2b7a4b", "#3a4fa0", "#7a2f8f", "#e6dfcf", "#d4572c", "#1f8c96", "#e2c14a", "#c96a8f")
PETALS = ("#c9264e", "#e8e4da", "#e0782a", "#f0c22e", "#a8489a", "#d977a0", "#7a4fb0", "#f2e6b8", "#b3173a")
# genre de vitrine de chaque commerce de signs.SHOPS
KIND = (9, 6, 7, 2, 8, 0, 1, 0, 9, 1, 5, 3, 7, 1, 9, 8, 5, 7)
GENRES = (0, 1, 2, 3, 5, 6, 7, 8, 9)


def leaves(b, rng, n, spot, size=(.02, .04), mat="leaf"):
    """Semis de feuilles : spot() donne un point."""
    for _ in range(n):
        x, y, z = spot()
        a, s, t = rng.uniform(0, TAU), rng.uniform(*size), rng.uniform(-.8, .8)
        c, d = s * math.cos(a), s * math.sin(a)
        b.face([(x - c, y - d, z - s * t), (x + d * .55, y - c * .55, z), (x + c, y + d, z + s * t), (x - d * .55, y + c * .55, z)], mat)


def bouquet(b, rng, x, y, z, r, h, n, kind=None, mat="clothc"):
    """Gerbe de fleurs coupées."""
    from modules import flower
    kind = kind or rng.choice(("rose", "tournesol", "tulipe", "lavande", "lys"))
    col = {"tournesol": "#e8a91c", "lavande": "#7a5fb8"}.get(kind) or rng.choice(PETALS)
    for k in range(n):
        a, q = k * 2.399, r * math.sqrt((k + .5) / n)
        px, py, pz = x + q * math.cos(a), y + q * math.sin(a), z + h * rng.uniform(.82, 1.08) - q * .4
        b.tube([(x + q * .3 * math.cos(a), y + q * .3 * math.sin(a), z), (px, py, pz)], .003, "leaf", n=3)
        if kind == "lavande":
            for j in range(6):
                b.frustum(Frame((px + rng.gauss(0, .004), py + rng.gauss(0, .004), pz - .02 + .016 * j)), 0, 0, .009, .004, 0, .014, 5, mat, shade(col, rng.uniform(.8, 1.2)))
        elif kind == "tulipe":
            b.frustum(Frame((px, py, pz)), 0, 0, .012, .024, 0, .022, 7, mat, col, smooth=True)
            b.frustum(Frame((px, py, pz)), 0, 0, .024, .013, .022, .055, 7, mat, shade(col, 1.15), smooth=True)
        else:
            R = {"rose": .03, "tournesol": .06, "lys": .05}[kind]
            for lv in range(3 if kind == "rose" else 1):
                flower(b, rng, px, py, pz + .009 * lv, R * (1 - .25 * lv), shade(col, 1 + .08 * lv), {"rose": 6, "tournesol": 14, "lys": 6}[kind])
            if kind == "tournesol":
                b.frustum(Frame((px, py, pz + .012)), 0, 0, .022, .016, 0, .008, 10, mat, "#3a2212")
    leaves(b, rng, n * 2, lambda: (x + rng.gauss(0, r * .55), y + rng.gauss(0, r * .55), z + h * rng.uniform(.35, .85)), (.02, .045), "fern")


def bucket(b, x, y, z, r=.13, h=.28):
    F = Frame((x, y, z))
    b.frustum(F, 0, 0, r * .78, r, 0, h, 18, "alloy", smooth=True, cap=False)
    b.frustum(F, 0, 0, r * 1.04, r * 1.04, h - .012, h + .004, 18, "alloy", cap=False)
    b.flat(F, -r * .6, r * .6, -r * .6, r * .6, h * .8, "rubber")


def flower_stand():
    """Étal de fleuriste à trois gradins et quinze seaux."""
    b, rng = MeshBuf(), random.Random(8)
    for k in range(3):
        y0, z = -.75 + .3 * k, .12 + .26 * k
        for j in range(3):
            b.box(ID, -.95, .95, y0 + .095 * j, y0 + .095 * j + .085, z - .025, z, "planks")
        for x in (-.9, 0, .9):
            b.box(ID, x - .025, x + .025, y0 + .02, y0 + .07, 0, z - .025, "planks")
        for i in range(5):
            x = -.76 + .38 * i + rng.gauss(0, .01)
            bucket(b, x, y0 + .14, z)
            bouquet(b, rng, x, y0 + .14, z + .2, .15, rng.uniform(.3, .42), rng.randint(13, 20))
    return b


def flower_buckets():
    """Trois seaux de fleurs posés au sol."""
    b, rng = MeshBuf(), random.Random(21)
    for x, y in ((-.28, 0), (.05, -.08), (.36, .04)):
        bucket(b, x, y, 0, .15, .34)
        bouquet(b, rng, x, y, .25, .19, rng.uniform(.36, .5), 22)
    return b


def ball(b, x, y, z, r, mat, col, n=10, m=6):
    P = lambda i, j: (x + r * math.cos(TAU * i / n) * math.sin(math.pi * j / m), y + r * math.sin(TAU * i / n) * math.sin(math.pi * j / m), z - r * math.cos(math.pi * j / m))
    for i in range(n):
        for j in range(m):
            q = [P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)]
            b.face(q[1:] if j == 0 else q[:3] if j == m - 1 else q, mat, col, smooth=True)


def fruit_stand():
    """Cageots de fruits inclinés sur tréteaux."""
    b, rng = MeshBuf(), random.Random(12)
    kinds = (("#d9761c", .04), ("#a81f22", .038), ("#d9b92a", .033), ("#5f8f2e", .04), ("#7a1f2c", .03), ("#c9502a", .045), ("#e0c23a", .036), ("#3f6f2c", .05))
    for k in range(2):
        for i in range(4):
            x0, y0, z0 = -.96 + .49 * i, -.62 + .42 * k, .42 + .25 * k
            for a, e, c, d, h0, h1 in ((0, .46, 0, .015, 0, .13), (0, .46, .36, .375, 0, .13), (0, .015, 0, .375, 0, .13), (.445, .46, 0, .375, 0, .13), (0, .46, 0, .375, 0, .012)):
                b.box(ID, x0 + a, x0 + e, y0 + c, y0 + d, z0 + h0, z0 + h1, "planks")
            col, r = kinds[k * 4 + i]
            for lv in range(2):
                n, m = int(.42 / (2 * r)), int(.33 / (2 * r))
                for p in range(n - lv):
                    for q in range(m - lv):
                        ball(b, x0 + .03 + r + 2 * r * (p + .5 * lv) + rng.gauss(0, .002), y0 + .03 + r + 2 * r * (q + .5 * lv), z0 + .06 + r + 1.5 * r * lv, r * rng.uniform(.93, 1.02), "glossc", shade(col, rng.uniform(.8, 1.2)), 9, 5)
            b.box(ID, x0 + .16, x0 + .3, y0 - .01, y0 - .004, z0 + .05, z0 + .16, "clothc", "#efe8d2")
    for x in (-.9, 0, .95):
        for y, z in ((-.55, .42), (-.1, .67)):
            b.box(ID, x - .025, x + .025, y - .025, y + .025, 0, z, "planks")
    return b


def clothes_rail():
    """Portant de vêtements."""
    b, rng = MeshBuf(), random.Random(5)
    for s in (-1, 1):
        b.tube([(s * .62, -.25, .03), (s * .62, .25, .03)], .015, "alloy", n=8)
        b.tube([(s * .62, 0, .03), (s * .62, 0, 1.5)], .014, "alloy", n=8)
    b.tube([(-.62, 0, 1.5), (.62, 0, 1.5)], .014, "alloy", n=8)
    x = -.55
    while x < .56:
        c, w, l, t = rng.choice(GAY + ("#1d1e22", "#e9e6df", "#2b3442")), rng.uniform(.2, .25), rng.uniform(.58, .8), rng.gauss(0, .1)
        F = Frame((x, 0, 0), (math.sin(t), math.cos(t)))
        n = 10
        prof = lambda u: 1.42 - .08 * abs(u) ** 1.5                 # épaules
        for side in (-1, 1):
            d = side * .018
            for i in range(n):
                u0, u1 = -1 + 2 * i / n, -1 + 2 * (i + 1) / n
                f = lambda u, z: (u * w, d + .012 * math.sin(u * 9 + x * 30) * (1.42 - z) * 2, z)
                b.face([F.p(*f(u0, prof(u0) - l)), F.p(*f(u1, prof(u1) - l)), F.p(*f(u1, prof(u1))), F.p(*f(u0, prof(u0)))][::side], "clothc", c, smooth=True)
        b.tube([F.p(-w * .9, 0, prof(.9)), F.p(0, 0, 1.45), F.p(w * .9, 0, prof(.9))], .006, "planks", n=4)
        b.tube([F.p(0, 0, 1.45), F.p(0, 0, 1.51)], .003, "alloy")
        x += rng.uniform(.04, .075)
    return b


def postcards():
    """Tourniquet de cartes postales."""
    from modules import painting
    b, rng = MeshBuf(), random.Random(31)
    b.frustum(ID, 0, 0, .24, .22, 0, .04, 20, "cast")
    b.frustum(ID, 0, 0, .018, .018, .04, 1.72, 8, "alloy")
    for k in range(4):
        F = ID.at(0, 0, 0, TAU * k / 4)
        for i in range(2):
            for j in range(7):
                painting(b, F.at(-.085 + .17 * i, -.2, .52 + .165 * j), .15, .105, rng)
        for j in range(8):
            b.tube([F.p(-.18, -.2, .46 + .165 * j), F.p(.18, -.2, .46 + .165 * j)], .003, "alloy")
    return b


def book_cart(records=False):
    """Bac de bouquiniste, ou de disques d'occasion."""
    b, rng = MeshBuf(), random.Random(44 + records)
    for s in (-1, 1):
        for y in (-.5, -.05):
            b.box(ID, s * .56 - .025, s * .56 + .025, y - .025, y + .025, 0, .7, "planks")
    b.box(ID, -.62, .62, -.56, .0, .68, .7, "planks")
    for y in (-.56, -.02):
        b.box(ID, -.62, .62, y, y + .02, .7, .86, "planks")
    for x in (-.62, 0, .6):
        b.box(ID, x, x + .02, -.56, 0, .7, .86, "planks")
    for half in (-.59, .03):
        if records:
            y = -.5
            while y < -.06:
                c, lean = rng.choice(GAY + ("#1a1a1c", "#1a1a1c", "#e6dfcf")), rng.uniform(.02, .06)
                b.face([(half, y, .71), (half + .315 * 1.7, y, .71), (half + .315 * 1.7, y + lean, 1.02), (half, y + lean, 1.02)], "glossc", c)
                y += rng.uniform(.008, .016)
        else:
            for y in (-.5, -.27):
                x = half
                while x < half + .53:
                    t, h, c = rng.uniform(.014, .04), rng.uniform(.17, .25), rng.choice(GAY + ("#5a3a26", "#23332c", "#6d1f1d", "#1d2b44"))
                    b.box(ID, x, x + t, y, y + .16, .71, .71 + h, "clothc", shade(c, .75))
                    b.box(ID, x + .002, x + t - .002, y + .004, y + .156, .71 + h, .712 + h, "clothc", "#e8e0c8")
                    b.box(ID, x, x + t, y - .001, y, .71 + h * .7, .71 + h * .78, "gold")
                    x += t + .002
    b.box(ID, -.2, .2, -.575, -.562, .72, .84, "clothc", "#f2ecd8")
    return b


def menu_stand():
    """Porte-menu de restaurant."""
    b = MeshBuf()
    b.frustum(ID, 0, 0, .2, .17, 0, .04, 20, "cast")
    b.frustum(ID, 0, 0, .016, .016, .04, 1.1, 8, "iron")
    q = [(-.17, -.02, 1.08), (.17, -.02, 1.08), (.17, .12, 1.5), (-.17, .12, 1.5)]
    b.face(q, "glossc", "#3a2416")
    P = lambda s, t, e=.004: (s * .17, -.02 + .14 * t - e, 1.08 + .42 * t + e * .3)
    b.face([P(-.88, .06), P(.88, .06), P(.88, .94), P(-.88, .94)], "clothc", "#f3ecd8")
    rng = random.Random(2)
    for k in range(14):
        t, w = .12 + .055 * k, rng.uniform(.35, .75)
        b.face([P(-.75, t, .006), P(-.75 + w, t, .006), P(-.75 + w, t + .018, .006), P(-.75, t + .018, .006)], "clothc", "#3a2f2a" if k != 13 else "#8c1f2c")
        b.face([P(.55, t, .006), P(.75, t, .006), P(.75, t + .018, .006), P(.55, t + .018, .006)], "clothc", "#3a2f2a")
    return b


def awning(stripes=True):
    """Store de toile rayée, 1 m de large (mis à l'échelle), accroché en z = 0."""
    b, n = MeshBuf(), 8
    D, H = 1.05, .62
    for k in range(n):
        x0, x1 = k / n, (k + 1) / n
        mat = ("canvas", (1, 1, 1)) if k % 2 or not stripes else ("clothc", "#ece6d6")
        for j in range(4):
            f = lambda t: (-D * t, -H * t - .05 * math.sin(math.pi * t))
            (ya, za), (yb, zb) = f(j / 4), f((j + 1) / 4)
            b.face([(x0, yb, zb), (x1, yb, zb), (x1, ya, za), (x0, ya, za)], *mat, smooth=True)
        c = (x0 + x1) / 2                                          # lambrequin festonné
        pts = [(x0, -D, -H), (x0, -D, -H - .13)] + [(c - (x1 - x0) / 2 * math.cos(math.pi * q / 5), -D, -H - .13 - .05 * math.sin(math.pi * q / 5)) for q in range(1, 5)] + [(x1, -D, -H - .13), (x1, -D, -H)]
        b.face(pts, *mat)
    for x in (.02, .98):
        b.tube([(x, 0, -H), (x, -D, -H)], .012, "alloy", n=6)
    b.box(ID, 0, 1, -.06, 0, -.03, .05, "trim")
    return b


def window_box(seed):
    """Jardinière fleurie, 1,1 m ; origine en haut du bac, contre le mur."""
    from modules import flower
    b, rng = MeshBuf(), random.Random(60 + seed)
    b.box(ID, -.55, .55, -.24, -.02, -.2, 0, "planks" if seed % 2 else "iron")
    cols = ((("#b3173a", "#d0476a")), ("#e8e4da", "#d977a0"), ("#7a4fb0", "#f0c22e"), ("#e0782a", "#c9264e"))[seed % 4]
    spot = lambda: (rng.uniform(-.54, .54), -.14 + rng.gauss(0, .07), rng.uniform(0, .24))
    leaves(b, rng, 520, spot, (.018, .036))
    fall = lambda: (lambda t: (rng.uniform(-.54, .54), -.25 - .05 * math.sin(t * 2) + rng.gauss(0, .02), .03 - .42 * t))(rng.random() ** 1.5)
    leaves(b, rng, 420, fall, (.016, .03), "fern")
    for _ in range(70):
        x, y, z = spot()
        flower(b, rng, x, y, .12 + z * .75, rng.uniform(.02, .036), rng.choice(cols))
    for _ in range(40):
        x, y, z = fall()
        flower(b, rng, x, y - .02, z, rng.uniform(.016, .028), rng.choice(cols))
    return b


def planter(seed):
    """Grand bac de terre cuite : arbuste, fleurs et retombées."""
    from modules import flower
    b, rng = MeshBuf(), random.Random(80 + seed)
    for r0, r1, z0, z1 in ((.2, .29, 0, .42), (.32, .32, .42, .48)):
        b.frustum(ID, 0, 0, r0, r1, z0, z1, 24, "terracotta", smooth=True)
    b.frustum(ID, 0, 0, .28, .28, .48, .485, 18, "bark")
    if seed == 0:                                                  # oranger taillé en boule
        b.tube([(0, 0, .45), (.01, 0, .8), (0, .01, 1.15)], .022, "bark", n=7, smooth=True)
        def ball_(R=.34):
            a, t = rng.uniform(0, TAU), math.acos(rng.uniform(-1, 1))
            q = R * rng.uniform(.75, 1.02)
            return q * math.sin(t) * math.cos(a), q * math.sin(t) * math.sin(a), 1.4 + q * math.cos(t)
        leaves(b, rng, 2600, ball_, (.022, .04))
        for _ in range(16):
            ball(b, *ball_(.35), .033, "glossc", "#d9761c")
    else:
        for _ in range(24):                                        # longues feuilles arquées
            a, L, e = rng.uniform(0, TAU), rng.uniform(.6, 1.), rng.uniform(.9, 1.4)
            P = [(L * t * math.cos(e) * 1.2 * math.cos(a), L * t * math.cos(e) * 1.2 * math.sin(a), .48 + L * (math.sin(e) * t - .45 * t ** 2.4)) for t in (0, .2, .4, .6, .8, 1)]
            for i in range(5):
                w0, w1 = (.028 * math.sin(math.pi * min(1, .15 + .85 * q / 5)) + .002 for q in (i, i + 1))
                dx, dy = -math.sin(a), math.cos(a)
                (x0, y0, z0), (x1, y1, z1) = P[i], P[i + 1]
                b.face([(x0 - dx * w0, y0 - dy * w0, z0), (x0 + dx * w0, y0 + dy * w0, z0), (x1 + dx * w1, y1 + dy * w1, z1), (x1 - dx * w1, y1 - dy * w1, z1)], "banana", smooth=True)
    ring = lambda: (lambda a, q: (q * math.cos(a), q * math.sin(a), .5 + rng.uniform(0, .14) - max(0, q - .3) * 2.2))(rng.uniform(0, TAU), rng.uniform(.1, .42))
    leaves(b, rng, 700, ring, (.016, .032), "fern")
    for _ in range(80):
        x, y, z = ring()
        flower(b, rng, x, y, z + .03, rng.uniform(.02, .032), rng.choice(PETALS[:7] if seed else ("#e8e4da", "#d977a0")))
    return b


def vine(seed, bloom):
    """Plante grimpante contre un mur : 2,4 m de large, 4 m de haut ; avec ou sans fleurs."""
    from modules import flower
    b, rng = MeshBuf(), random.Random(120 + seed)
    tips = []
    for _ in range(9):
        x, z, a = rng.gauss(0, .12), 0., math.pi / 2 + rng.gauss(0, .25)
        P = [(x, -.03, 0)]
        for _ in range(rng.randint(14, 22)):
            a += rng.gauss(0, .24) + (math.pi / 2 - a) * .06
            x, z = x + .19 * math.cos(a), z + .19 * math.sin(a)
            P.append((max(-1.2, min(1.2, x)), -.03 - rng.uniform(0, .03), z))
        b.tube(P, .011, "bark", n=4, r1=.004)
        tips += P[1:]
    near = lambda: (lambda p: (p[0] + rng.gauss(0, .12), -.04 - abs(rng.gauss(0, .06)), max(.05, p[2] + rng.gauss(0, .12))))(rng.choice(tips))
    leaves(b, rng, 5200, near, (.024, .048))
    if bloom:
        for _ in range(420):
            x, y, z = near()
            flower(b, rng, x, y - .04, z, rng.uniform(.026, .042), rng.choice(("#c42a7a", "#d4408c", "#b01f6a")), 3)
    return b


# ---------------------------------------------------------------- vitrines
def window_display(b, x0, x1, h, D, z0, rng, kind):
    """Étalages complémentaires derrière la vitre (voir modules.interior pour les genres 0 à 4)."""
    from modules import R
    W, y0 = x1 - x0, R
    step = lambda k, z, d=.28: b.box(ID, x0, x1, y0 + .12 + d * k, y0 + .12 + d * (k + 1), z - .03, z, "display", "#4a2f1c")
    if kind == 5:                                                  # fleuriste
        for k in range(3):
            z = z0 + .05 + .3 * k
            step(k, z)
            for i in range(5):
                x, y = x0 + W * (i + .5) / 5, y0 + .26 + .28 * k
                b.frustum(Frame((x, y, z)), 0, 0, .06, .085, 0, .2, 12, "display", rng.choice(("#b9bec2", "#c98a5a", "#e8e0cc", "#4f7a8a")), smooth=True)
                bouquet(b, rng, x, y, z + .14, .11, rng.uniform(.22, .34), 12, mat="display")
    elif kind == 6:                                                # librairie
        for k in range(4):
            z = z0 + .04 + .42 * k
            step(k, z, .2)
            x = x0 + .04
            while x < x1 - .06:
                c, y = shade(rng.choice(GAY + ("#5a3a26", "#23332c", "#1d2b44", "#6d1f1d")), .8), y0 + .16 + .2 * k
                if rng.random() < .22:                             # couverture présentée de face
                    w, e = rng.uniform(.14, .19), rng.uniform(.22, .28)
                    b.box(ID, x, x + w, y, y + .025, z, z + e, "display", c)
                    b.wall(ID, x + .02, x + w - .02, z + e * .62, z + e * .8, "display", "#f0e6c8", y - .002)
                    b.wall(ID, x + .035, x + w - .035, z + .04, z + e * .5, "display", rng.choice(GAY), y - .002)
                    x += w + .025
                else:
                    for _ in range(rng.randint(3, 8)):
                        t, e = rng.uniform(.014, .036), rng.uniform(.17, .27)
                        if x + t > x1:
                            break
                        b.box(ID, x, x + t, y + .02, y + .15, z, z + e, "display", shade(rng.choice(GAY + ("#5a3a26", "#23332c")), .7))
                        x += t + .001
                    x += rng.uniform(.01, .05)
    elif kind == 7:                                                # pâtisserie : gâteaux, beignets, pralines
        for k in range(3):
            z = z0 + .08 + .36 * k
            b.box(ID, x0, x1, y0 + .12 + .24 * k, y0 + .42 + .24 * k, z - .02, z, "display", "#e9e2d2")
            for i in range(5):
                x, y, g = x0 + W * (i + .5) / 5, y0 + .27 + .24 * k, (i + k) % 4
                F = Frame((x, y, z))
                b.frustum(F, 0, 0, .05, .02, 0, .05, 14, "display", "#f2eee4", smooth=True)
                b.frustum(F, 0, 0, .14, .145, .05, .06, 22, "display", "#f2eee4")
                if g == 0:                                         # gâteau à étages
                    c = rng.choice(("#f0d2d8", "#f5efe0", "#6b3f24", "#cfe0c4"))
                    for r, a, e in ((.11, .06, .14), (.075, .14, .2)):
                        b.frustum(F, 0, 0, r, r, a, e, 22, "display", c, smooth=True)
                        for q in range(14):
                            ball(b, x + r * math.cos(TAU * q / 14), y + r * math.sin(TAU * q / 14), z + e, .011, "display", "#fbf6ea", 6, 4)
                    ball(b, x, y, z + .215, .016, "display", "#b3173a", 8, 5)
                elif g == 1:                                       # beignets au sucre glace
                    for q in range(9):
                        a, e = TAU * q / 6, .07 if q < 6 else .03
                        b.box(Frame((x + e * math.cos(a), y + e * math.sin(a), z + .06 + (.045 if q >= 6 else 0)), (math.cos(a), math.sin(a))), -.034, .034, -.03, .03, 0, .042, "display", "#f1e2c0")
                elif g == 2:                                       # macarons
                    for q in range(22):
                        a, e = q * 2.4, .1 * math.sqrt(1 - q / 24)
                        ball(b, x + e * math.cos(a), y + e * math.sin(a), z + .07 + .0075 * q, .022, "display", rng.choice(("#e8a0b0", "#b8d08a", "#e8c878", "#b08ac0", "#8a5a3a")), 7, 4)
                else:                                              # tarte aux fruits
                    b.frustum(F, 0, 0, .1, .12, .06, .09, 20, "display", "#c98a45", smooth=True)
                    for q in range(26):
                        a, e = q * 2.4, .1 * math.sqrt(q / 26)
                        ball(b, x + e * math.cos(a), y + e * math.sin(a), z + .095, .014, "display", rng.choice(("#b3173a", "#8e1230", "#3a3f8a")), 6, 4)
    elif kind == 8:                                                # disques et instruments
        for k in range(2):
            z = z0 + .06 + .95 * k
            for i in range(6):
                x = x0 + W * (i + .5) / 6
                c = rng.choice(GAY + ("#1a1a1c",))
                b.box(ID, x - .15, x + .15, y0 + .55 + .1 * k, y0 + .56 + .1 * k, z, z + .3, "display", c)
                b.face([(x + .085 * math.cos(TAU * q / 16), y0 + .545 + .1 * k, z + .15 + .085 * math.sin(TAU * q / 16)) for q in range(16)], "display", rng.choice(("#f0e6c8", "#141414", "#d89a22")))
        for i, x in enumerate((x0 + W * .22, x0 + W * .5, x0 + W * .78)):      # guitares sur pied
            c, y = ("#b8702c", "#7a1f1c", "#d9a35a")[i], y0 + .32
            for q0, q1, rr in ((.0, .0, 1),):
                out = []
                for q in range(28):
                    t = TAU * q / 28
                    rad = .145 + .03 * math.cos(2 * t) - .035 * math.sin(t)
                    out.append((x + rad * .92 * math.cos(t), z0 + .3 + rad * 1.35 * math.sin(t)))
                b.face([(a, y, e) for a, e in out], "display", c)
                for (a, e), (f, g) in zip(out, out[1:] + out[:1]):
                    b.face([(a, y, e), (a, y + .09, e), (f, y + .09, g), (f, y, g)], "display", shade(c, .45))
            b.face([(x + .042 * math.cos(TAU * q / 16), y - .002, z0 + .34 + .042 * math.sin(TAU * q / 16)) for q in range(16)], "display", "#120c08")
            b.box(ID, x - .05, x + .05, y - .01, y, z0 + .19, z0 + .21, "display", "#20140c")
            b.box(ID, x - .023, x + .023, y - .012, y + .02, z0 + .42, z0 + .92, "display", "#2a1a10")
            b.box(ID, x - .035, x + .035, y - .008, y + .012, z0 + .92, z0 + 1.06, "display", c)
            for q in range(6):
                b.box(ID, x - .016 + .0064 * q, x - .0152 + .0064 * q, y - .016, y - .0145, z0 + .2, z0 + .98, "display", "#e8e0c8")
    elif kind == 9:                                                # antiquités : lampes, pendules, vases, chandeliers
        for k in range(3):
            z = z0 + .06 + .5 * k
            step(k, z)
            for i in range(5):
                x, y, g = x0 + W * (i + .5) / 5 + rng.gauss(0, .02), y0 + .26 + .28 * k, rng.randrange(4)
                F = Frame((x, y, z))
                if g == 0:
                    for r0, r1, a, e, c in ((.06, .05, 0, .02, "#8a6a2a"), (.02, .035, .02, .12, "#8a6a2a"), (.035, .012, .12, .2, "#8a6a2a"), (.13, .06, .2, .34, "#e8cf9a")):
                        b.frustum(F, 0, 0, r0, r1, a, e, 16, "display", c, smooth=True)
                elif g == 1:
                    c = rng.choice(("#2f5fa0", "#e8e2d4", "#8c2f39", "#2b6a5a"))
                    prof = ((.04, 0), (.085, .08), (.095, .15), (.05, .24), (.032, .28), (.05, .31))
                    for (r0, a), (r1, e) in zip(prof, prof[1:]):
                        b.frustum(F, 0, 0, r0, r1, a, e, 18, "display", c, smooth=True, cap=False)
                elif g == 2:
                    b.box(F, -.1, .1, -.05, .05, 0, .05, "display", "#4a2a16")
                    b.box(F, -.075, .075, -.04, .04, .05, .26, "display", "#5a3418")
                    b.face([F.p(.055 * math.cos(TAU * q / 20), -.042, .17 + .055 * math.sin(TAU * q / 20)) for q in range(20)], "display", "#f0e8d0")
                    for a, l in ((.6, .04), (2.2, .028)):
                        b.tube([F.p(0, -.045, .17), F.p(l * math.cos(a), -.045, .17 + l * math.sin(a))], .002, "display", "#1a1410")
                else:
                    b.frustum(F, 0, 0, .05, .04, 0, .015, 14, "gold")
                    b.frustum(F, 0, 0, .01, .01, .015, .26, 8, "gold")
                    for s in (-1, 0, 1):
                        b.tube([F.p(0, 0, .16), F.p(s * .05, 0, .15), F.p(s * .08, 0, .22)], .006, "gold", n=5)
                        b.frustum(F, s * .08, 0, .011, .011, .22 + .04 * (s == 0), .32 + .04 * (s == 0), 8, "display", "#f2ead2")


BUILD = {"etal_fleurs": flower_stand, "seaux_fleurs": flower_buckets, "etal_fruits": fruit_stand, "portant": clothes_rail, "cartes": postcards,
         "bac_livres": book_cart, "bac_disques": lambda: book_cart(True), "menu": menu_stand, "store": awning,
         **{f"jardiniere{k}": (lambda k=k: window_box(k)) for k in range(4)}, "bac_oranger": lambda: planter(0), "bac_fleuri": lambda: planter(1),
         "lierre0": lambda: vine(0, False), "lierre1": lambda: vine(1, False), "bougainvillier": lambda: vine(2, True)}


def modules_for(used):
    out = {k: f() for k, f in BUILD.items() if k in used}
    from modules import shop_window
    import objets_vie
    import ouvertures
    out.update(objets_vie.modules_for(used))
    out.update(ouvertures.modules_for(used))
    for k in used:
        if k.startswith(("arch_shop", "shop_")):
            out[k] = shop_window(k)
    return out
