"""Objets de la vie quotidienne : galeries habitées, tables servies, livraisons, trottoir lavé, affiches, plaques, place Jackson.

Modules seulement ; leur placement est dans `habiter.py`. Aucun matériau nouveau : `clothc`, `glossc`, `ironp`, `cloth`, `canvas`, `planks`...
Convention des modules : x le long du mur, -y vers la rue, z vers le haut. Textes, commerces et groupes de musique inventés.
`commerce.modules_for` les construit quand la scène les utilise.
"""
import math
import random

from meshbuf import ID, Frame, MeshBuf, shade

TAU = math.tau
CRAIE = ("#efece2", "#f0d879", "#e9a3b4", "#9fd0c8", "#f2b06a")
BOIS = ("#5a3a24", "#6b4a2e", "#4a3222")


# ------------------------------------------------------------------ outils
def disque(b, x, y, z, r, mat, col=(1, 1, 1), n=18):
    b.face([(x + r * math.cos(TAU * k / n), y + r * math.sin(TAU * k / n), z) for k in range(n)], mat, col)


def profil(b, x, y, z, prof, mat, col=(1, 1, 1), n=14, fond=False):
    """Pièce tournée : prof = ((rayon, hauteur), ...)."""
    F = Frame((x, y, z))
    for (r0, a), (r1, e) in zip(prof, prof[1:]):
        b.frustum(F, 0, 0, max(r0, 1e-4), max(r1, 1e-4), a, e, n, mat, col, smooth=True, cap=False)
    if fond:
        disque(b, x, y, z + prof[-1][1], prof[-1][0], mat, col, n)


def balle(b, x, y, z, r, mat, col, n=8, m=5):
    from commerce import ball
    ball(b, x, y, z, r, mat, col, n, m)


def texte(b, F, txt, police, s, z, h, d, col, mat="glossc", fit=None):
    from signs import write
    write(b, F, txt, police, s, z, h, d, col, mat, fit)


def feuilles(b, rng, n, spot, taille=(.02, .04), mat="leaf"):
    from commerce import leaves
    leaves(b, rng, n, spot, taille, mat)


def tissu(b, P, nu, nv, mat, col):
    """Nappe de tissu : P(u, v) donne le point, col(i, j) la couleur."""
    for i in range(nu):
        for j in range(nv):
            c = col(i, j) if callable(col) else col
            b.face([P(i / nu, (j + 1) / nv), P((i + 1) / nu, (j + 1) / nv), P((i + 1) / nu, j / nv), P(i / nu, j / nv)], mat, c, smooth=True)


# ------------------------------------------------------------------ jardinières et suspensions
def jardin_rail(k):
    """Bac accroché au garde-corps, 80 cm : origine sur la lisse, plante du côté rue. Six plantations, une par maison."""
    from modules import flower
    rng, b = random.Random(300 + k), MeshBuf()
    L, y0, y1, zt, zb = .4, -.27, -.04, -.04, -.24
    genre = ("coco", "fer", "bois", "fer", "coco", "bois")[k]
    for s in (-.28, .28):                                              # crochets sur la lisse
        b.tube([(s, .045, -.03), (s, .045, .012), (s, -.045, .012), (s, -.045, zb + .03), (s, y0 + .02, zb)], .006, "iron", n=4)
    if genre == "coco":                                                # corbeille de fer à garniture de coco
        n = 8
        Q = lambda t, x: (x, (y0 + y1) / 2 - (y1 - y0) / 2 * math.cos(math.pi * t), zt - .2 * math.sin(math.pi * t))
        for i in range(n):
            b.face([Q(i / n, -L), Q((i + 1) / n, -L), Q((i + 1) / n, L), Q(i / n, L)], "husk", smooth=True)
        for x in (-L, L):
            b.face([Q(i / n, x) for i in range(n + 1)], "husk")
        for x in (-L, -L / 2, 0, L / 2, L):
            b.tube([Q(i / 6, x * 1.01) for i in range(7)], .005, "iron", n=4)
        for t in (0, .22, .5, .78, 1):
            b.tube([Q(t, -L), Q(t, L)], .005, "iron", n=4)
    else:
        m, c = ("iron", (1, 1, 1)) if genre == "fer" else ("planks", (1, 1, 1))
        b.box(ID, -L, L, y0, y1, zb, zt, m, c)
        b.box(ID, -L - .012, L + .012, y0 - .012, y1 + .012, zt - .025, zt, m, c)
    haut = lambda: (rng.uniform(-L, L), rng.uniform(y0 + .01, y1), zt + abs(rng.gauss(0, .075)))
    lianes = []

    def chute(q, p=1.4):
        """Point le long d'une des tiges retombantes ; elles naissent au premier appel."""
        if not lianes:
            for _ in range(int(16 + 14 * q)):
                x, w, l = rng.uniform(-L, L), rng.uniform(0, 6), q * rng.uniform(.45, 1.) ** p
                P = [(x + .03 * math.sin(w + 4 * t) * t, y0 - .015 - .06 * math.sin(min(1, t * 2.2) * 1.57), zt + .03 - l * t) for t in (i / 6 for i in range(7))]
                b.tube(P, .0026, "leaf", n=3)
                lianes.append((P, l))
        P, l = rng.choices(lianes, [e[1] for e in lianes])[0]
        t = rng.random() * 5.99
        a, e, f = P[int(t)], P[int(t) + 1], t % 1
        return a[0] + (e[0] - a[0]) * f + rng.gauss(0, .014), a[1] + (e[1] - a[1]) * f + rng.gauss(0, .014), a[2] + (e[2] - a[2]) * f
    if k == 0:                                                         # géraniums rouges
        feuilles(b, rng, 420, haut, (.022, .04))
        feuilles(b, rng, 160, lambda: chute(.18), (.02, .034))
        for _ in range(26):
            x, y, z = haut()
            for _ in range(5):
                flower(b, rng, x + rng.gauss(0, .018), y + rng.gauss(0, .018), z + .09 + rng.gauss(0, .012), .017, rng.choice(("#c01f2e", "#d2303a", "#a8182a")), 4)
    elif k == 1:                                                       # lierre et fleurs blanches (photo de l'immeuble d'angle)
        feuilles(b, rng, 300, haut, (.018, .034))
        feuilles(b, rng, 460, lambda: chute(.5), (.018, .034))
        for _ in range(90):
            x, y, z = haut()
            flower(b, rng, x, y - .02, z + .07, rng.uniform(.018, .027), rng.choice(("#f1eee4", "#f6f3ea", "#e9e4d6")), 5)
    elif k == 2:                                                       # patate douce d'ornement, vert acide, longue retombée
        feuilles(b, rng, 220, haut, (.03, .052), "fern")
        feuilles(b, rng, 420, lambda: chute(.75, 1.1), (.03, .05), "fern")
    elif k == 3:                                                       # fougère basse et bégonias roses
        for _ in range(40):
            _fronde(b, rng, rng.uniform(-L, L), -.15, zt, rng.uniform(.22, .4))
        for _ in range(34):
            x, y, z = haut()
            flower(b, rng, x, y - .03, z + .05, rng.uniform(.018, .026), rng.choice(("#d977a0", "#e38fb0", "#c85a86")), 4)
    elif k == 4:                                                       # pétunias violets et jaunes, débordants
        feuilles(b, rng, 320, haut, (.016, .03))
        feuilles(b, rng, 320, lambda: chute(.36), (.016, .03))
        for j in range(100):
            x, y, z = haut() if j % 2 else chute(.34)
            flower(b, rng, x, y - .02, z + (.06 if j % 2 else .02), rng.uniform(.022, .034), rng.choice(("#5b2a86", "#6f3aa0", "#7a4fb0", "#e2c14a")), 5)
    else:                                                              # bac oublié : tiges sèches et quelques feuilles
        feuilles(b, rng, 90, haut, (.018, .032))
        for _ in range(34):
            x, a = rng.uniform(-L, L), rng.uniform(0, TAU)
            b.tube([(x, -.15, zt - .02), (x + .05 * math.cos(a), -.15 + .05 * math.sin(a), zt + rng.uniform(.08, .2)), (x + .13 * math.cos(a), -.17 + .1 * math.sin(a), zt + rng.uniform(.02, .16))], .0024, "husk", n=3)
    return b


def _fronde(b, rng, x, y, z, L, mat="fern", az=None, n=15):
    from nature import frond
    frond(b, rng, x, y, z, rng.uniform(0, TAU) if az is None else az, L, rng.uniform(.5, 1.25), rng.uniform(.9, 1.7), .042, n, mat)


def suspension(k):
    """Corbeilles suspendues autres que la grosse fougère : 0 pothos retombant, 1 boule de pétunias, 2 petite fougère claire. Origine : le crochet."""
    from modules import flower
    rng, b = random.Random(330 + k), MeshBuf()
    z0 = (-.62, -.7, -.58)[k]
    b.frustum(ID, 0, 0, .08, .17, z0 - .15, z0, 14, "husk" if k == 1 else "terracotta" if k == 0 else "iron", smooth=True)
    for i in range(3):
        a = TAU * i / 3
        b.tube([(.165 * math.cos(a), .165 * math.sin(a), z0), (0, 0, -.12), (0, 0, 0)], .003, "iron", n=3)
    if k == 0:
        for _ in range(16):                                            # lianes
            a, q, r = rng.uniform(0, TAU), rng.uniform(.35, 1.05), rng.uniform(.15, .21)
            c, s, w = math.cos(a), math.sin(a), rng.uniform(0, 6)
            P = [((r + .03 * math.sin(w + 5 * t)) * c, (r + .03 * math.sin(w + 5 * t)) * s, z0 + .04 - q * t) for t in (i / 7 for i in range(8))]
            b.tube(P, .0035, "leaf", n=3)
            spot = lambda P=P: (lambda p: (p[0] + rng.gauss(0, .025), p[1] + rng.gauss(0, .025), p[2] + rng.gauss(0, .02)))(rng.choice(P))
            feuilles(b, rng, int(26 * q), spot, (.026, .046))
        feuilles(b, rng, 150, lambda: (rng.gauss(0, .09), rng.gauss(0, .09), z0 + .05 + rng.uniform(0, .1)), (.03, .05))
    elif k == 1:
        def p():
            a, t = rng.uniform(0, TAU), math.acos(rng.uniform(-.75, 1))
            r = .27 * rng.uniform(.85, 1.05)
            return r * math.sin(t) * math.cos(a), r * math.sin(t) * math.sin(a), z0 - .02 + r * .85 * math.cos(t)
        balle(b, 0, 0, z0 - .02, .215, "leaf", (1, 1, 1), 12, 8)
        feuilles(b, rng, 620, p, (.018, .034))
        for _ in range(130):
            flower(b, rng, *p(), rng.uniform(.022, .034), rng.choice(("#c9264e", "#e8e4da", "#d977a0", "#d95f8c")), 5)
    else:
        for i in range(52):
            _fronde(b, rng, 0, 0, z0, rng.uniform(.34, .6), az=i * 2.399)
    return b


def pot_porte(k):
    """Pot de seuil : 0 buis en boule, 1 palmier d'intérieur, 2 sansevière dans un pot vernissé, 3 aloès dans un pot ébréché."""
    rng, b = random.Random(350 + k), MeshBuf()
    disque(b, 0, 0, (.342, .382, .325, .282)[k], (.19, .185, .158, .155)[k], "soil", (1, 1, 1), 16)
    if k == 0:
        for r0, r1, z0, z1, m in ((.14, .19, 0, .3, "cast"), (.215, .215, .3, .34, "cast")):
            b.frustum(ID, 0, 0, r0, r1, z0, z1, 18, m, smooth=True)
        b.tube([(0, 0, .32), (0, 0, .62)], .017, "bark", n=6)

        def p():
            a, t, r = rng.uniform(0, TAU), math.acos(rng.uniform(-1, 1)), .23 * rng.uniform(.86, 1.03)
            return r * math.sin(t) * math.cos(a), r * math.sin(t) * math.sin(a), .8 + r * math.cos(t)
        balle(b, 0, 0, .8, .2, "leaf", (1, 1, 1), 14, 9)
        feuilles(b, rng, 1500, p, (.014, .028))
    elif k == 1:
        b.frustum(ID, 0, 0, .15, .2, 0, .34, 18, "terracotta", smooth=True)
        b.frustum(ID, 0, 0, .215, .215, .34, .38, 18, "terracotta")
        for i in range(9):                                             # palmes pennées
            a, L, e = i * 2.399, rng.uniform(.75, 1.15), rng.uniform(1.0, 1.45)
            ca, sa = math.cos(a), math.sin(a)
            P = [(L * t * math.cos(e) * (1 + .7 * t) * ca, L * t * math.cos(e) * (1 + .7 * t) * sa, .36 + L * (math.sin(e) * t - .4 * t ** 2.6)) for t in (q / 8 for q in range(9))]
            b.tube(P, .006, "palmleaf", n=3, r1=.002)
            for q in range(3, 9):
                x, y, z = P[q]
                for sg in (-1, 1):
                    l = .26 * math.sin(math.pi * min(1, .2 + q / 9.5)) + .05
                    for f in (0, .5):
                        x2, y2, z2 = (x + (P[q - 1][0] - x) * f, y + (P[q - 1][1] - y) * f, z + (P[q - 1][2] - z) * f)
                        tip = (x2 - sg * sa * l * .8 + ca * l * .5, y2 + sg * ca * l * .8 + sa * l * .5, z2 - l * .3)
                        m = ((x2 + tip[0]) / 2 + ca * .012, (y2 + tip[1]) / 2 + sa * .012, (z2 + tip[2]) / 2 + .012)
                        b.face([(x2, y2, z2), ((x2 + tip[0]) / 2 - ca * .012, (y2 + tip[1]) / 2 - sa * .012, (z2 + tip[2]) / 2 + .012), tip, m], "palmleaf")
    elif k == 2:
        c = "#2f5f72"
        profil(b, 0, 0, 0, ((.13, 0), (.19, .1), (.2, .2), (.16, .31), (.18, .34), (.165, .34)), "glossc", c, 18)
        for i in range(17):
            a, r, L = i * 2.399, .11 * math.sqrt(i / 17), rng.uniform(.4, .72)
            x, y, t = r * math.cos(a), r * math.sin(a), rng.uniform(-.1, .1)
            dx, dy = .024 * math.cos(a + 1.3), .024 * math.sin(a + 1.3)
            P = [(x + t * z * math.cos(a) + .3 * r * z * math.cos(a) * 6 * z, y + t * z * math.sin(a), .33 + L * z) for z in (0, .3, .65, 1)]
            for (p, w0), (q, w1) in zip(zip(P, (.8, 1.1, .9)), zip(P[1:], (1.1, .9, .05))):
                b.face([(p[0] - dx * w0, p[1] - dy * w0, p[2]), (p[0] + dx * w0, p[1] + dy * w0, p[2]), (q[0] + dx * w1, q[1] + dy * w1, q[2]), (q[0] - dx * w1, q[1] - dy * w1, q[2])], "banana", smooth=True)
    else:
        b.frustum(ID, 0, 0, .12, .165, 0, .24, 16, "terracotta", smooth=True)
        b.frustum(ID, 0, 0, .18, .18, .24, .28, 16, "terracotta")
        for i in range(20):
            a, L, e = i * 2.399, rng.uniform(.24, .4), .35 + 1.1 * (i / 20)
            ca, sa = math.cos(a), math.sin(a)
            P = [(L * t * math.cos(e) * ca, L * t * math.cos(e) * sa, .27 + L * (math.sin(e) * t + .12 * t * t)) for t in (0, .4, .75, 1)]
            for (p, w0), (q, w1) in zip(zip(P, (.022, .021, .013)), zip(P[1:], (.021, .013, .001))):
                b.face([(p[0] - sa * w0, p[1] + ca * w0, p[2]), (p[0] + sa * w0, p[1] - ca * w0, p[2]), (q[0] + sa * w1, q[1] - ca * w1, q[2]), (q[0] - sa * w1, q[1] + ca * w1, q[2])], "banana", smooth=True)
    return b


# ------------------------------------------------------------------ mobilier des galeries
def gal_chaise():
    """Fauteuil de galerie en fer peint (`tint`), dossier en éventail."""
    b = MeshBuf()
    disque(b, 0, 0, .44, .2, "ironp", n=22)
    b.frustum(ID, 0, 0, .205, .205, .425, .442, 22, "ironp", smooth=True, cap=False)
    for a in (.7, 2.44, 3.84, 5.58):
        c, s = math.cos(a), math.sin(a)
        b.tube([(.17 * c, .17 * s, .43), (.2 * c, .2 * s, .2), (.25 * c, .25 * s, 0)], .011, "ironp", n=6)
    arc = [(.165 * math.cos(math.pi * k / 12) * (1 + .3 * math.sin(math.pi * k / 12)), .11 + .14 * math.sin(math.pi * k / 12), .44 + .46 * math.sin(math.pi * k / 12)) for k in range(13)]
    b.tube(arc, .011, "ironp", n=6)
    for k in range(2, 11):
        b.tube([(.05 * math.cos(math.pi * k / 12), .17, .44), arc[k]], .005, "ironp", n=4)
    for s in (-1, 1):
        b.tube([(s * .185, .19, .64), (s * .235, .06, .66), (s * .235, -.1, .645), (s * .16, -.12, .44)], .01, "ironp", n=6)
    return b


def gal_berceuse(k):
    """Rocking-chair en bois, blanc ou vert sombre."""
    b, c = MeshBuf(), ("#e6e2d6", "#24382f")[k]
    B = lambda *a: b.box(ID, *a, "trimc", c)
    for i in range(7):
        x = -.24 + .08 * i
        b.tube([(x, .24, .42), (x * 1.02, .4, 1.08)], .012, "trimc", c, n=5)          # barreaux du dossier
        B(-.27, .27, -.25 + .072 * i, -.19 + .072 * i, .4, .42)
    b.tube([(-.29, .41, 1.12), (0, .43, 1.15), (.29, .41, 1.12)], .03, "trimc", c, n=6)
    for s in (-1, 1):
        P = [(s * .28, -.5 + 1.12 * t, .035 + .16 * (2 * t - 1) ** 2) for t in (q / 10 for q in range(11))]
        b.tube(P, .019, "trimc", c, n=6)
        for y0, z0, y1, z1 in ((-.24, .08, -.23, .64), (.2, .05, .41, 1.12)):
            b.tube([(s * .28, y0, z0), (s * .28, y1, z1)], .019, "trimc", c, n=6)
        B(*sorted((s * .24, s * .34)), -.3, .28, .635, .66)
    b.tube([(-.28, -.24, .25), (.28, -.24, .25)], .012, "trimc", c, n=5)
    if k:                                                               # coussin usé
        b.box(ID, -.21, .21, -.2, .22, .42, .47, "clothc", "#8c4a3a")
    return b


def gal_table(k):
    """Petite table de galerie : 0 deux verres et une bouteille, 1 plante, livre et cendrier."""
    b, rng = MeshBuf(), random.Random(370 + k)
    disque(b, 0, 0, .6, .25, "ironp", n=26)
    b.frustum(ID, 0, 0, .255, .255, .58, .602, 26, "ironp", smooth=True, cap=False)
    for i in range(3):
        a = TAU * i / 3
        b.tube([(.18 * math.cos(a), .18 * math.sin(a), .59), (.06 * math.cos(a), .06 * math.sin(a), .3), (.23 * math.cos(a), .23 * math.sin(a), 0)], .011, "ironp", n=5)
    if k == 0:
        bouteille(b, .08, .06, .602, "#2f4a2c", "#efe6cf")
        verre(b, -.1, .02, .602, "#8a4a1c")
        verre(b, .02, -.13, .602, "#c9c2a8")
    else:
        b.frustum(ID, .05, .08, .05, .07, .602, .7, 12, "terracotta", smooth=True)
        for i in range(14):
            _fronde(b, rng, .05, .08, .7, rng.uniform(.12, .2), az=i * 2.4, n=7)
        b.box(Frame((-.09, -.06, .602), (.9, .43)), -.055, .055, -.08, .08, 0, .022, "clothc", "#7b2430")
        b.box(Frame((-.09, -.06, .602), (.9, .43)), -.05, .057, -.078, .078, .003, .019, "clothc", "#e8e0c8")
        profil(b, .12, -.12, .602, ((.045, 0), (.05, .025), (.04, .012)), "glossc", "#e6dfcf", 14, True)
    return b


def verre(b, x, y, z, col, h=.12, r=.034, plein=.65):
    """Verre plein jusqu'à `plein`, paroi claire au-dessus : opaque, un matériau translucide n'a pas sa place dans ces objets."""
    b.frustum(Frame((x, y, z)), 0, 0, r * .86, r * .985, 0, h * plein, 12, "glossc", col, smooth=True, cap=False)
    b.frustum(Frame((x, y, z)), 0, 0, r * .985, r, h * plein, h, 12, "glossc", "#aab6b4", smooth=True, cap=False)
    b.frustum(Frame((x, y, z)), 0, 0, r * .95, r * .95, h * plein, h * .985, 12, "glossc", "#7f8b8a", smooth=True, cap=False)
    b.frustum(Frame((x, y, z)), 0, 0, r * .88 + .001, r * .95 + .001, .004, h * plein, 12, "glossc", col, smooth=True)


def bouteille(b, x, y, z, col, etiq="#efe6cf", h=.24, r=.034):
    F = Frame((x, y, z))
    b.frustum(F, 0, 0, r, r, 0, h * .62, 10, "glossc", col, smooth=True, cap=False)
    b.frustum(F, 0, 0, r, r * .38, h * .62, h * .78, 10, "glossc", col, smooth=True, cap=False)
    b.frustum(F, 0, 0, r * .38, r * .4, h * .78, h, 8, "glossc", col, smooth=True)
    b.frustum(F, 0, 0, r * 1.03, r * 1.03, h * .18, h * .5, 10, "clothc", etiq, smooth=True, cap=False)


def tapis_rail(k):
    """Tapis mis à l'air sur le garde-corps : 0 rouge à médaillon, 1 rayé, 2 serviettes de plage. Origine sur la lisse."""
    b, rng = MeshBuf(), random.Random(390 + k)
    W = (.95, .7, .62)[k]
    for part in range(2 if k == 2 else 1):
        dx, a0 = (part - .5) * .8 if k == 2 else 0, (.62, .8, .55)[k] + .1 * part
        ar = .38
        T = a0 + .09 + ar

        def P(u, v, dx=dx, a0=a0):
            t = v * T
            x = dx + W * (u - .5)
            onde = .012 * math.sin(u * 13 + part) * min(1, abs(t - a0) * 2.5)
            if t < a0:
                return x, -.05 + onde - .02 * (1 - t / a0), -(a0 - t) - .012 * math.sin(u * 7)
            if t < a0 + .09:
                q = (t - a0) / .09
                return x, -.05 + .1 * q, .014 * math.sin(math.pi * q) + .008
            return x, .05 + onde, -(t - a0 - .09)
        if k == 0:
            def col(i, j):
                u, v = abs(i / 19 * 2 - 1), abs(j / 23 * 2 - 1)
                if u > .9 or v > .93:
                    return "#2a2036"
                if u > .74 or v > .84:
                    return "#b08a4a" if (i + j) % 2 else "#7a1f24"
                return "#d2b98a" if .18 < u * .9 + v < .36 else "#23304c" if u * .9 + v < .5 else "#7a1f24"
            tissu(b, P, 20, 24, "clothc", col)
        elif k == 1:
            C = ("#c9b48c", "#2f5f72", "#c9b48c", "#a8452c", "#e6dcc0", "#a8452c", "#c9b48c", "#d49a3a")
            tissu(b, P, 8, 32, "clothc", lambda i, j: C[(j // 2) % 8])
        else:
            C = (("#e8e4da", "#1f7f96"), ("#e2822c", "#f0e2b8"))[part]
            tissu(b, P, 12, 12, "clothc", lambda i, j, C=C: C[(i // 2) % 2])
    if k < 2:                                                           # frange
        for i in range(24):
            u = (i + .5) / 24
            x, y, z = P(u, 0)
            b.tube([(x, y, z), (x + rng.gauss(0, .004), y - .003, z - .05)], .0025, "clothc", "#d9ccaa", n=3)
    return b


def _long(P, t):
    """Point à la fraction t de la longueur d'une ligne brisée."""
    D = [math.dist(a, e) for a, e in zip(P, P[1:])]
    r = t * sum(D)
    for a, e, d in zip(P, P[1:], D):
        if r <= d:
            return tuple(u + (v - u) * r / d for u, v in zip(a, e))
        r -= d
    return P[-1]


def colliers_rail(k):
    """Poignée de colliers de perles restés sur le garde-corps. Origine sur la lisse."""
    b, rng = MeshBuf(), random.Random(410 + k)
    for i in range(6 + 3 * k):
        x, L, w = rng.gauss(0, .1 + .12 * k), rng.uniform(.2, .55), rng.uniform(.03, .07)
        c = rng.choice(("#5b2180", "#d9a21b", "#157a3c", "#b9bdc2", "#6a2a94", "#c9921a"))
        P = []
        for q in range(17):
            t = q / 16
            y = -.05 if .12 < t < .88 else (.05 if t in (0, 1) else -.0)
            P.append((x + w * math.cos(math.pi * t), y - .004 * i, .014 if t in (0, 1) else -L * math.sin(math.pi * t) ** .8))
        P[0], P[-1] = (x + w, -.03, .012), (x - w, -.03, .012)
        F = [_long(P, (q + .5) / 34) for q in range(34)]
        for A, B in zip(F, F[1:]):                                      # chaque perle : un fuseau de quatre pans
            M = tuple((u + v) / 2 for u, v in zip(A, B))
            b.tube([A, M], .0025, "glossc", c, n=4, r1=.0085)
            b.tube([M, B], .0085, "glossc", c, n=4, r1=.0025)
    return b


def carillon():
    """Carillon à vent, suspendu."""
    b = MeshBuf()
    b.tube([(0, 0, 0), (0, 0, -.16)], .002, "iron", n=3)
    b.frustum(ID, 0, 0, .06, .055, -.18, -.16, 14, "planks", smooth=True)
    for k in range(6):
        a, L = TAU * k / 6, .22 + .03 * k
        x, y = .045 * math.cos(a), .045 * math.sin(a)
        b.tube([(x, y, -.18), (x, y, -.22)], .001, "iron", n=3)
        b.tube([(x, y, -.22), (x, y, -.22 - L)], .008, "alloy", n=6)
    b.tube([(0, 0, -.18), (0, 0, -.52)], .001, "iron", n=3)
    b.box(ID, -.03, .03, -.002, .002, -.6, -.52, "planks")
    return b


def store_bambou():
    """Store de lattes de bambou à demi déroulé sous une galerie, 1,8 m. Origine au plafond, au milieu."""
    b, rng = MeshBuf(), random.Random(9)
    z, w = -.03, .9
    for k in range(34):
        c = shade("#a8884e", rng.uniform(.75, 1.15))
        b.box(ID, -w + rng.uniform(0, .01), w - rng.uniform(0, .01), -.004, .004, z - .024, z - .004, "clothc", c)
        z -= .026
    b.tube([(-w, 0, z - .03), (w, 0, z - .03)], .034, "clothc", "#9c7c46", n=10, smooth=True)
    for x in (-.6, .6):
        b.tube([(x, -.012, 0), (x, -.03, z - .06), (x, .04, z - .03), (x, .012, 0)], .003, "clothc", "#d8ceb0", n=3)
    return b


def rideau_galerie():
    """Rideau de toile écrue noué au poteau d'une galerie. Origine au plafond, contre le poteau ; tombe jusqu'à -2,7 m."""
    b = MeshBuf()
    b.tube([(0, 0, -.06), (.62, 0, -.06)], .01, "iron", n=6)
    n, H = 28, 2.62

    def P(u, v):
        noeud = math.exp(-((v - .56) / .13) ** 2)
        large = .5 * (1 - .8 * noeud) * (1 - .25 * v)
        return .05 + large * u, .035 * math.sin(u * 26) * (1 - .6 * noeud) - .02, -.07 - H * v
    tissu(b, P, n, 14, "clothc", "#e4dcc6")
    b.tube([(.04, -.05, -.07 - H * .56), (.17, -.06, -.07 - H * .56), (.17, .03, -.07 - H * .56), (.04, .03, -.07 - H * .56), (.04, -.05, -.07 - H * .56)], .012, "clothc", "#8c7a52", n=5)
    return b


def panneau_rail(k):
    """Pancarte accrochée au garde-corps : à louer, concert, appartement. Origine sur la lisse."""
    b = MeshBuf()
    W, H, bg, fg, L = ((.42, .3, "#b3201c", "#f4f0e4", (("FOR RENT", "black", .16, .11), ("2 BR · BALCONY", "sans", .055, -.03), ("ask at the shop", "script", .07, -.17))),
                       (.75, .22, "#1c2a4a", "#e8c96a", (("LIVE JAZZ NIGHTLY", "black", .13, .03), ("doors 8 pm · no cover", "sans", .05, -.12))),
                       (.6, .2, "#efe8d6", "#1f5a3c", (("GUEST HOUSE", "serif", .12, .0), ("vacancy", "script", .1, -.145))))[k]
    z = -.42
    b.box(ID, -W, W, -.062, -.055, z - H, z + H, "glossc", bg)
    from signs import outline_rect
    outline_rect(b, ID, W - .02, H - .02, z, -.065, .008, fg)
    for t, p, h, dz in L:
        texte(b, ID, t, p, 0, z + dz, h, -.067, fg, fit=1.8 * W)
    for x in (-W * .8, W * .8):
        b.tube([(x, -.058, z + H), (x, 0, .0)], .003, "rubber", n=3)
    return b


# ------------------------------------------------------------------ tables servies
def _assiette(b, x, y, z, r=.105, col="#eeeade"):
    profil(b, x, y, z, ((r * .6, 0), (r * .72, .008), (r, .018), (r * .97, .02), (r * .7, .011)), "glossc", col, 20)
    disque(b, x, y, z + .011, r * .7, "glossc", col, 20)


def _couverts(b, x, y, z, a):
    F = Frame((x, y, z), (math.cos(a), math.sin(a)))
    b.box(F, -.032, .032, -.08, .08, 0, .004, "clothc", "#efe9dc")        # serviette pliée
    for s in (-.012, .012):
        b.box(F, s - .004, s + .004, -.085, .075, .004, .0065, "alloy")
    b.box(F, .004, .02, .05, .085, .0045, .0065, "alloy")


def couvert(k):
    """Ce qu'il y a sur un guéridon de 72 cm. Origine : le milieu du plateau.
    0 déjeuner à deux, 1 bières et panier frit, 2 cafés au lait et beignets, 3 table pas encore débarrassée, 4 cocktails, 5 table dressée qui attend."""
    b, rng = MeshBuf(), random.Random(430 + k)
    if k == 0:
        for s in (-1, 1):
            _assiette(b, s * .19, .02 * s, 0)
            for _ in range(12):                                        # haricots rouges et riz, herbes
                a, q = rng.uniform(0, TAU), .05 * math.sqrt(rng.random())
                balle(b, s * .19 + q * math.cos(a), .02 * s + q * math.sin(a), .018 + rng.uniform(0, .012), rng.uniform(.008, .013), "clothc", rng.choice(("#7a2f1c", "#8a3a20", "#efe8d2", "#efe8d2", "#4a6a2a")), 5, 3)
            _couverts(b, s * .2, .15 * s, 0, .1 * s)
            verre(b, s * .07, -.17 * s, 0, "#a8641f", .13)
        profil(b, 0, .02, 0, ((.045, 0), (.05, .1), (.03, .15), (.038, .19)), "glossc", "#a3b2b3", n=14)      # carafe d'eau
        profil(b, .0, .02, 0, ((.043, .003), (.047, .085)), "glossc", "#b9c6c8", 14, True)
        b.frustum(ID, .06, .24, .018, .018, 0, .1, 9, "glossc", "#a8241c", smooth=True)               # sauce piquante
        b.frustum(ID, .06, .24, .01, .012, .1, .125, 8, "glossc", "#e8e4da", smooth=True)
    elif k == 1:
        for x, y, c in ((-.2, .06, "#c98a1e"), (.18, -.12, "#5a2f12")):
            verre(b, x, y, 0, c, .155, .038, .8)
            b.frustum(ID, x, y, .0375, .038, .124, .142, 12, "clothc", "#f2ecda", smooth=True)
        F = Frame((.02, .08, 0), (.95, .3))
        b.box(F, -.11, .11, -.075, .075, 0, .012, "glossc", "#a8241c")
        for s, d0, d1, s0, s1 in ((0, -.08, -.072, -.115, .115), (0, .072, .08, -.115, .115), (0, -.08, .08, -.115, -.108), (0, -.08, .08, .108, .115)):
            b.box(F, s0, s1, d0, d1, 0, .045, "glossc", "#a8241c")
        b.box(F, -.105, .105, -.07, .07, .012, .03, "clothc", "#ece6d6")
        for _ in range(26):
            G = Frame(F.p(rng.gauss(0, .045), rng.gauss(0, .03), .03 + rng.uniform(0, .025)), (math.cos(rng.uniform(0, 6)), math.sin(rng.uniform(0, 6))))
            b.box(G, -.03, .03, -.006, .006, 0, .011, "clothc", rng.choice(("#c98f3c", "#d9a550", "#b5772c")))
        b.frustum(ID, -.05, -.18, .022, .024, 0, .06, 10, "glossc", "#a8241c", smooth=True)
        for _ in range(4):
            b.box(Frame((.2 + rng.gauss(0, .02), .14 + rng.gauss(0, .02), 0), (math.cos(k), math.sin(k))), -.05, .05, -.05, .05, 0, .003 + .002 * _, "clothc", "#efe9dc")
    elif k == 2:
        for x, y in ((-.16, .08), (.17, -.07)):                        # tasses et soucoupes
            _assiette(b, x, y, 0, .07)
            profil(b, x, y, .012, ((.025, 0), (.04, .02), (.043, .06)), "glossc", "#efebe0", 14)
            disque(b, x, y, .062, .04, "glossc", "#9a6a42", 14)
            b.tube([(x + .042, y, .06), (x + .066, y, .045), (x + .04, y, .027)], .0045, "glossc", "#efebe0", n=5)
        for x, y in ((.0, .15), (-.02, -.16)):                         # trois beignets sous le sucre glace
            _assiette(b, x, y, 0, .085)
            for q in range(3):
                a = TAU * q / 3 + x * 9
                G = Frame((x + .034 * math.cos(a), y + .034 * math.sin(a), .012 + .004 * q), (math.cos(a + .5), math.sin(a + .5)))
                b.box(G, -.032, .032, -.026, .026, 0, .026, "clothc", "#c58a45")
                b.box(G, -.033, .033, -.027, .027, .02, .033, "clothc", "#f4f0e8")
        for _ in range(26):                                            # sucre tombé sur la table
            r = rng.uniform(.003, .01)
            disque(b, rng.gauss(0, .11), rng.gauss(0, .12), .0012 + .0002 * _, r, "clothc", "#f2efe8", 6)
        b.box(Frame((.23, .13, 0)), -.045, .045, -.028, .028, 0, .09, "alloy")                      # distributeur de serviettes
        b.box(Frame((.23, .13, 0)), -.038, .038, -.029, -.02, .015, .08, "clothc", "#f2efe8")
    elif k == 3:
        for x, y, q in ((-.18, .1, .1), (.12, -.17, .25), (.16, .12, .06)):
            verre(b, x, y, 0, rng.choice(("#b8742e", "#c9c2a8", "#7a2f1c")), rng.choice((.12, .15)), .036, q)
        _assiette(b, -.12, -.12, 0)
        _assiette(b, -.115, -.125, .012)
        for _ in range(3):
            balle(b, -.12 + rng.gauss(0, .03), -.12 + rng.gauss(0, .03), .045, rng.uniform(.02, .03), "clothc", "#ebe5d6", 6, 4)
        b.box(Frame((-.1, -.13, .03), (.8, .6)), -.004, .004, -.09, .08, 0, .003, "alloy")
        b.box(Frame((.03, .02, 0), (.94, .33)), -.05, .05, -.09, .09, 0, .006, "rubber")             # addition et pourboire
        b.box(Frame((.03, .02, .006), (.94, .33)), -.035, .035, -.075, .06, 0, .002, "clothc", "#efeadc")
        b.box(Frame((.04, .03, .008), (.7, .7)), -.033, .033, -.078, .078, 0, .001, "clothc", "#7f8f6e")
        bouteille(b, .02, .2, 0, "#3a1d0c", "#d8a53a", .23, .031)
    elif k == 4:
        for x, y, c, g in ((-.17, .06, "#c8242c", "#e88a2c"), (.17, -.08, "#3f8f4a", "#e2c14a"), (.03, .2, "#e07a2a", "#c8242c")):      # verres tulipe
            profil(b, x, y, 0, ((.034, 0), (.034, .008), (.01, .016), (.01, .04), (.036, .07), (.03, .11), (.04, .17)), "glossc", c, n=12)
            profil(b, x, y, 0, ((.012, .045), (.037, .072), (.0312, .11), (.0375, .155)), "glossc", c, 12, True)
            b.tube([(x, y, .1), (x + .03, y + .02, .235)], .003, "glossc", g, n=5)
            disque(b, x - .036, y, .168, .022, "clothc", g, 10)
        profil(b, 0, 0, 0, ((.035, 0), (.04, .06)), "glossc", "#7a1f24", 12)                        # bougie dans un verre
        disque(b, 0, 0, .035, .034, "clothc", "#efe6cf", 12)
        b.frustum(ID, 0, 0, .006, .001, .04, .062, 6, "flame")
        profil(b, .22, .12, 0, ((.04, 0), (.055, .035)), "glossc", "#e6dfcf", 12)
        for _ in range(16):
            balle(b, .22 + rng.gauss(0, .02), .12 + rng.gauss(0, .02), .03 + rng.uniform(0, .015), .011, "clothc", rng.choice(("#b5772c", "#c98f3c")), 5, 3)
    else:
        for s in (-1, 1):
            _couverts(b, s * .2, .0, 0, .05)
            verre(b, s * .12, .16 * s, 0, "#c2cccb", .14, .034, .55)
        F = Frame((0, .02, 0), (.92, .39))                             # carte dans son chevalet
        for sg in (-1, 1):
            b.face([F.p(-.05, .03 * sg, 0), F.p(.05, .03 * sg, 0), F.p(.05, 0, .16), F.p(-.05, 0, .16)][::sg], "clothc", "#efe6cf")
            for q in range(5):
                t = .25 + .13 * q
                w = rng.uniform(.018, .036)
                y = (.03 * (1 - t) + .0015) * sg
                b.face([F.p(-w, y, .16 * t), F.p(w, y, .16 * t), F.p(w, y - .001 * sg, .16 * t + .007), F.p(-w, y - .001 * sg, .16 * t + .007)][::sg], "clothc", "#5a2a20")
        for x, c in ((-.03, "#efebe0"), (.0, "#2a2320")):              # sel et poivre
            b.frustum(ID, x, .16, .014, .011, 0, .055, 9, "glossc", c, smooth=True)
            b.frustum(ID, x, .16, .012, .009, .055, .066, 9, "alloy", smooth=True)
        b.frustum(ID, .06, .16, .017, .017, 0, .1, 9, "glossc", "#a8241c", smooth=True)
    return b


# ------------------------------------------------------------------ devant les commerces
ARDOISES = (("HAPPY HOUR", ("3 to 6", "draft beer  $4", "hurricane  $8", "oysters  $1.50"), "tonight: jazz"),
            ("TODAY", ("red beans & rice", "shrimp po'boy", "crawfish pie", "bread pudding"), "come on in"),
            ("COFFEE", ("cafe au lait", "iced chicory", "beignets, hot", "pralines"), "open late"),
            ("LIVE MUSIC", ("brass band  7 pm", "piano  9 pm", "no cover", "one drink min."), "everybody dances"),
            ("SALE", ("masks", "beads", "hats", "postcards 4 / $1"), "yes we ship"),
            ("OPEN", ("tarot", "candles", "tea leaves", "no appointment"), "upstairs"))


def ardoise(k):
    """Chevalet de trottoir à deux ardoises écrites à la craie."""
    b, rng = MeshBuf(), random.Random(470 + k)
    titre, lignes, pied = ARDOISES[k]
    W, H, e = .29, .98, .27
    peint = ("#5a3a24", "#1f3b30", "#7a1f24", "#20242a", "#5a3a24", "#4c1c63")[k]
    for sg in (-1, 1):
        ang = sg < 0
        F = ID if ang else ID.at(0, 0, 0, math.pi)
        P = lambda x, t, o=0.: F.p(x, -e * (1 - t) - .012 - o, H * t + .02)
        # planche, ardoise, cadre
        b.face([P(-W, 0), P(W, 0), P(W, 1), P(-W, 1)], "glossc", peint)
        b.face([P(W, 0, -.02), P(-W, 0, -.02), P(-W, 1, -.02), P(W, 1, -.02)], "planks")
        for x0, x1, t0, t1 in ((-W, -W + .035, 0, 1), (W - .035, W, 0, 1), (-W, W, .965, 1), (-W, W, .1, .14)):
            b.face([P(x0, t0, .012), P(x1, t0, .012), P(x1, t1, .012), P(x0, t1, .012)], "glossc", shade(peint, 1.25))
            b.face([P(x0, t0), P(x1, t0), P(x1, t0, .012), P(x0, t0, .012)], "glossc", shade(peint, .7))
        b.face([P(-W + .035, .14, .003), P(W - .035, .14, .003), P(W - .035, .965, .003), P(-W + .035, .965, .003)], "clothc", "#1c211f")
        n = len(b.v)
        texte(b, ID, titre, "sans" if len(titre) > 6 else "black", 0, .83 if ang else .5, .1, 0, rng.choice(CRAIE[1:]), "clothc", 2 * W - .12)
        for i, t in enumerate(lignes if ang else ()):
            texte(b, ID, t, "script" if i == 0 else "sans", rng.gauss(0, .012), .68 - .125 * i, .078 if i == 0 else .052, 0, rng.choice(CRAIE[:2] + CRAIE[:1]), "clothc", 2 * W - .11)
        if ang:
            texte(b, ID, pied, "sans", 0, .2, .036, 0, rng.choice(CRAIE[2:]), "clothc", 2 * W - .14)
        b.v[n:] = [P(x, z, .006) for x, _y, z in b.v[n:]]
        for s in (-1, 1):
            b.box(ID, *sorted((s * (W - .04), s * W)), *sorted((sg * (e + .012), sg * (e - .02))), 0, .035, "planks")
    b.box(ID, -W, W, -.03, .03, H + .005, H + .03, "glossc", peint)
    b.tube([(W - .02, -.17, .4), (W - .02, 0, .36), (W - .02, .17, .4)], .003, "alloy", n=3)
    return b


def paillasson(k):
    b, rng = MeshBuf(), random.Random(k)
    c = ("#6a5230", "#2a2a2b", "#5a3b2a")[k]
    b.box(ID, -.42, .42, -.27, .27, 0, .014, "clothc", c)
    for q in range(26):
        x = -.41 + .82 * q / 25
        b.box(ID, x - .011, x + .011, -.262, .262, .014, .02, "clothc", shade(c, rng.uniform(.75, 1.15)))
    if k != 1:
        n = len(b.v)
        texte(b, ID, ("WELCOME", "", "HEY Y'ALL")[k], "black", 0, -.06, .13, 0, "#1d1712", "clothc", .68)
        b.v[n:] = [(x, z, .0212) for x, _y, z in b.v[n:]]
    return b


def caisses(k):
    """Livraison du matin : 0 casiers de bouteilles, 1 cartons et cageots de légumes, 2 fûts de bière et bidon, 3 sacs de linge du restaurant, 4 cartons repliés contre le mur."""
    b, rng = MeshBuf(), random.Random(490 + k)
    if k == 0:
        for i, (x, z, t, c) in enumerate(((-.24, 0, .03, "#a3262a"), (-.23, .3, -.04, "#2c5a8c"), (-.25, .6, .06, "#a3262a"), (.26, 0, -.05, "#d8a53a"), (.25, .3, .02, "#a3262a"))):
            F = Frame((x, 0, z), (math.cos(t), math.sin(t)))
            for s0, s1, d0, d1 in ((-.2, .2, -.15, -.14), (-.2, .2, .14, .15), (-.2, -.19, -.15, .15), (.19, .2, -.15, .15)):
                b.box(F, s0, s1, d0, d1, 0, .1, "glossc", c)
                b.box(F, s0, s1, d0, d1, .2, .27, "glossc", c)
                for q in ((s0 * .95, d0), (s1 * .95, d1)):
                    b.box(F, q[0] - .02, q[0] + .02, q[1] - .004, q[1] + .008, .1, .2, "glossc", c)
            b.box(F, -.19, .19, -.14, .14, .0, .012, "glossc", shade(c, .6))
            if i in (2, 4):
                for u in range(6):
                    for v in range(4):
                        if rng.random() < .8:
                            G = F.p(-.158 + .063 * u, -.105 + .07 * v, .012)
                            col = "#3a1d0c" if i == 2 else "#2f5a35"
                            b.frustum(Frame(G), 0, 0, .027, .027, 0, .17, 7, "glossc", col, smooth=True, cap=False)
                            b.frustum(Frame(G), 0, 0, .027, .011, .17, .24, 7, "glossc", col, smooth=True, cap=False)
                            b.frustum(Frame(G), 0, 0, .012, .012, .24, .262, 7, "alloy")
    elif k == 1:
        for x, y, z, w, d, h, t, c in ((-.3, 0, 0, .25, .18, .3, .04, "#a98154"), (-.28, .01, .3, .22, .17, .24, -.1, "#b48c5e"), (-.3, 0, .54, .17, .14, .2, .15, "#9c754a")):
            F = Frame((x, y, z), (math.cos(t), math.sin(t)))
            b.box(F, -w, w, -d, d, 0, h, "clothc", c)
            b.box(F, -w - .001, w + .001, -.026, .026, .001, h + .0015, "clothc", shade(c, 1.22))
            b.box(F, -w * .6, -w * .1, -d - .001, -d, h * .4, h * .7, "clothc", "#e9e4d6")
        for j, (x, y, z) in enumerate(((.26, 0, 0), (.27, .01, .2))):
            F = Frame((x, y, z), (math.cos(.05 * j), math.sin(.05 * j)))
            for q in range(3):
                for d in (-.19, .18):
                    b.box(F, -.25, .25, d, d + .01, .015 + .06 * q, .062 + .06 * q, "planks")
                for s in (-.25, .24):
                    b.box(F, s, s + .01, -.19, .19, .015 + .06 * q, .062 + .06 * q, "planks")
            b.box(F, -.25, .25, -.19, .19, 0, .012, "planks")
        for _ in range(34):                                            # tomates vertes, citrons, poivrons
            balle(b, .27 + rng.uniform(-.2, .2), rng.uniform(-.14, .14), .36 + rng.uniform(0, .035), rng.uniform(.028, .042), "glossc", rng.choice(("#b7281c", "#c93a22", "#6f8f2e", "#d9b92a")), 7, 5)
        feuilles(b, rng, 60, lambda: (.27 + rng.uniform(-.23, .23), rng.uniform(-.16, .16), .39 + rng.uniform(0, .05)), (.03, .06))
    elif k == 2:
        for x, y in ((-.27, 0), (.17, -.03)):
            profil(b, x, y, 0, ((.17, 0), (.19, .02), (.19, .05), (.2, .07), (.2, .3), (.205, .32), (.2, .34), (.2, .55), (.19, .57), (.19, .62), (.18, .64), (.17, .6)), "alloy", n=20)
            disque(b, x, y, .6, .172, "alloy", n=20)
            b.frustum(ID, x, y, .03, .028, .6, .625, 10, "cast")
            b.frustum(ID, x, y, .2015, .2015, .13, .22, 20, "glossc", "#1f5a3c" if x < 0 else "#a3262a", smooth=True, cap=False)
        F = Frame((-.05, .02, .64), (.97, .2))
        b.box(F, -.4, .28, -.14, .14, 0, .05, "clothc", "#a98154")
    elif k == 3:
        for i, (x, y, r, h, c) in enumerate(((-.3, 0, .24, .55, "#dcd8cc"), (.12, -.03, .22, .5, "#31496b"), (-.08, .06, .2, .86, "#e2ded2"))):
            n, m = 14, 8
            ph = rng.uniform(0, 6)
            z0 = .34 if i == 2 else 0
            hh = h - z0

            def Q(u, v, x=x, y=y, r=r, hh=hh, z0=z0, ph=ph):
                a = TAU * u
                rr = r * (math.sin(math.pi * min(1, .28 + v * .74)) ** .6) * (1 + .07 * math.sin(3 * a + ph) + .05 * math.sin(5 * a + 7 * v + ph))
                return x + rr * math.cos(a), y + rr * .8 * math.sin(a), z0 + hh * v
            for a in range(n):
                for e in range(m):
                    b.face([Q(a / n, e / m), Q((a + 1) / n, e / m), Q((a + 1) / n, (e + 1) / m), Q(a / n, (e + 1) / m)], "clothc", c, smooth=True)
            b.frustum(Frame((x, y, h - .03)), 0, 0, .035, .07, 0, .09, 9, "clothc", c, smooth=True)
            b.frustum(Frame((x, y, h - .025)), 0, 0, .04, .04, 0, .018, 9, "clothc", "#8a7a5a", smooth=True)
    else:
        for i in range(6):
            w, h, y = rng.uniform(.35, .5), rng.uniform(.55, .85), -.05 - .022 * i
            c, x = shade("#a98154", rng.uniform(.85, 1.15)), rng.gauss(0, .05)
            q = [(x - w, y - .1, 0), (x + w, y - .1, 0), (x + w, y + .02, h), (x - w, y + .02, h)]
            b.face(q, "clothc", c)
            b.face([(p[0], p[1] + .006, p[2]) for p in q[::-1]], "clothc", shade(c, .8))
        b.tube([(-.5, -.22, .32), (.5, -.22, .32)], .003, "clothc", "#d8ceb0", n=3)
    return b


def poubelle_roulante(k):
    """Bac roulant de ville, 1,05 m ; vert presque noir ou bleu de recyclage ; le second a son couvercle entrouvert sur un sac."""
    b, rng = MeshBuf(), random.Random(k)
    c = ("#1c2a22", "#23456f")[k]
    P = lambda z, w0, w1, d0, d1: (w0 + (w1 - w0) * z, d0 + (d1 - d0) * z)
    H = .92
    for z0, z1 in ((.03, H),):
        (a, e), (f, g) = (.21, .22), (.28, .31)
        lo, hi = [(-a, -e, z0), (a, -e, z0), (a, e - .04, z0), (-a, e - .04, z0)], [(-f, -g, z1), (f, -g, z1), (f, g - .06, z1), (-f, g - .06, z1)]
        for i in range(4):
            j = (i + 1) % 4
            b.face([lo[i], lo[j], hi[j], hi[i]], "glossc", c)
        b.face(lo[::-1], "glossc", c)
    b.box(ID, -.3, .3, -.33, .27, H - .05, H, "glossc", shade(c, 1.15))
    n = len(b.v)
    b.box(ID, -.31, .31, -.36, .29, H + .002, H + .035, "glossc", shade(c, .95))
    b.box(ID, -.22, .22, -.28, .2, H + .035, H + .055, "glossc", shade(c, .95))
    if k:
        t = .28
        cs, sn = math.cos(t), math.sin(t)
        b.v[n:] = [(x, .29 + (y - .29) * cs + (z - H) * sn, H - (y - .29) * sn + (z - H) * cs) for x, y, z in b.v[n:]]
        for _ in range(8):
            balle(b, rng.uniform(-.2, .2), rng.uniform(-.25, .1), H + .03, rng.uniform(.06, .09), "rubber", (1, 1, 1), 7, 5)
    b.tube([(-.27, .3, H - .02), (-.27, .37, H - .01), (.27, .37, H - .01), (.27, .3, H - .02)], .016, "glossc", c, n=6)
    for s in (-1, 1):
        x0, x1 = sorted((s * .24, s * .29))
        for q in range(14):
            a, e = TAU * q / 14, TAU * (q + 1) / 14
            C = lambda x, t: (x, .22 + .12 * math.cos(t), .12 + .12 * math.sin(t))
            b.face([C(x0, a), C(x1, a), C(x1, e), C(x0, e)], "rubber", smooth=True)
        for x in (x0, x1):
            b.face([(x, .22 + .12 * math.cos(TAU * q / 14), .12 + .12 * math.sin(TAU * q / 14)) for q in range(14)], "rubber")
    texte(b, ID, ("TRASH", "RECYCLE")[k], "sans", 0, .55, .06, -.29, "#cfd4cf", "clothc", .3)
    return b


def tuyau_lavage():
    """Trottoir qu'on vient de laver : tuyau d'arrosage qui serpente du mur (y = 0) vers la rue, lance au bout, seau à essoreuse et balai-brosse."""
    b, rng = MeshBuf(), random.Random(17)
    vert = "#2f6a3a"
    P = [(-.0, -.03, .62), (0, -.07, .45), (.02, -.1, .15), (.08, -.14, .014)]
    x, y = .08, -.14
    for k in range(34):
        t = k / 33
        P.append((.1 + 2.1 * t + .1 * math.sin(6 * t), -.16 - .2 * math.sin(math.pi * t) - .1 * math.sin(9 * t), .012))
    b.tube(P, .011, "glossc", vert, n=6, smooth=True)
    x, y, z = P[-1]
    b.tube([(x, y, .014), (x + .12, y + .02, .02)], .013, "alloy", n=8)
    b.tube([(x + .12, y + .02, .02), (x + .2, y + .035, .03)], .008, "alloy", n=8, r1=.013)
    b.tube([(0, 0, .66), (0, -.05, .66), (0, -.05, .61)], .012, "gold", n=8)                       # robinet de puisage
    b.box(ID, -.03, .03, -.062, -.05, .665, .678, "iron")
    rond = [(.3 + .17 * math.cos(t) * (1 + .02 * k), -.2 + .15 * math.sin(t), .012 + .021 * (k // 14)) for k, t in ((k, TAU * k / 14) for k in range(43))]
    b.tube(rond, .011, "glossc", vert, n=6, smooth=True)                                           # trois tours lovés
    return b


def seau_essoreur():
    """Seau jaune à roulettes, essoreuse et balai à franges appuyé au mur (y = 0)."""
    b, rng = MeshBuf(), random.Random(18)
    c = "#d9a81c"
    for (w0, d0, z0), (w1, d1, z1) in (((.16, .1, .07), (.2, .14, .4)),):
        lo, hi = [(-w0, -.3 - d0, z0), (w0, -.3 - d0, z0), (w0, -.3 + d0, z0), (-w0, -.3 + d0, z0)], [(-w1, -.3 - d1, z1), (w1, -.3 - d1, z1), (w1, -.3 + d1, z1), (-w1, -.3 + d1, z1)]
        for i in range(4):
            j = (i + 1) % 4
            b.face([lo[i], lo[j], hi[j], hi[i]], "glossc", c)
            b.face([hi[i], hi[j], lo[j], lo[i]], "glossc", shade(c, .5))
    b.face([(-.18, -.42, .3), (.18, -.42, .3), (.18, -.18, .3), (-.18, -.18, .3)], "glossc", "#4a4f48")
    b.box(ID, .0, .19, -.42, -.18, .38, .56, "glossc", c)
    b.tube([(.1, -.3, .54), (.16, -.3, .82)], .012, "alloy", n=6)
    for x in (-.14, .14):
        for y in (-.38, -.22):
            b.frustum(ID, x, y, .028, .028, 0, .055, 9, "rubber")
    texte(b, ID, "CAUTION", "sans", -.02, .2, .035, -.425, "#1a1712", "clothc", .2)
    b.tube([(-.34, -.18, .16), (-.3, -.02, 1.45)], .012, "planks", n=6)
    for _ in range(46):
        a, r = rng.uniform(0, TAU), rng.uniform(.02, .13)
        b.tube([(-.34, -.18, .2), (-.34 + .5 * r * math.cos(a), -.18 + .5 * r * math.sin(a), .1), (-.34 + r * math.cos(a), -.18 + r * math.sin(a), .008)], .005, "clothc", rng.choice(("#cfc9ba", "#b9b3a4", "#a39d8e")), n=3)
    return b


def chevalet_mouille():
    """Chevalet jaune « sol mouillé »."""
    b, c = MeshBuf(), "#e2b61e"
    for sg in (-1, 1):
        F = ID if sg < 0 else ID.at(0, 0, 0, math.pi)
        P = lambda x, t, o=0.: F.p(x * (1 - .28 * t), -.15 * (1 - t) - .006 - o, .6 * t)
        b.face([P(-.14, .06), P(.14, .06), P(.14, 1), P(-.14, 1)], "glossc", c)
        for s in (-1, 1):
            b.face([P(s * .14, 0), P(s * .1, 0), P(s * .1, .07), P(s * .14, .07)], "glossc", c)
        n = len(b.v)
        texte(b, ID, "CAUTION", "sans", 0, .8, .07, 0, "#1a1712", "clothc", .19)
        texte(b, ID, "WET FLOOR", "sans", 0, .2, .06, 0, "#1a1712", "clothc", .21)
        b.v[n:] = [P(x, z, .003) for x, _y, z in b.v[n:]]
        b.face([P(-.075, .38, .002), P(.075, .38, .002), P(0, .72, .002)], "clothc", "#1a1712")
        b.face([P(-.05, .41, .004), P(.05, .41, .004), P(0, .65, .004)], "glossc", c)
        b.face([P(-.006, .47, .005), P(.006, .47, .005), P(.009, .57, .005), P(-.009, .57, .005)], "clothc", "#1a1712")
    b.box(ID, -.1, .1, -.012, .012, .59, .625, "glossc", c)
    return b


def flaque(k):
    """Trottoir encore humide : une nappe aux bords fondus et une langue vers le caniveau. y de 0 (mur) à -2,2 m (bordure).
    Matière `w_track` (sombre, lissée, masque nul au bord v = 0 et plein à v = 1/2)."""
    b, rng = MeshBuf(), random.Random(510 + k)
    for i, (x, y, a, e, t) in enumerate(((0, -1.05, 1.5, .75, .05), (1.75, -1.5, .75, .5, -.5), (-1.85, -.8, .6, .42, .4)) if k == 0 else ((0, -.95, 1.2, .7, -.1), (-1.5, -1.45, .8, .5, .35))):
        F, n = Frame((x, y, .0024 + .0004 * i), (math.cos(t), math.sin(t))), 26
        jit = [rng.uniform(.8, 1.1) for _ in range(n)]
        R_ = [F.p(a * jit[q] * math.cos(TAU * q / n), e * jit[q] * math.sin(TAU * q / n), 0) for q in range(n)]
        for q in range(n):
            b.face([F.p(0, 0, 0), R_[q], R_[(q + 1) % n]], "w_track", (1, 1, 1), [(q / n, .5), (q / n, 0), ((q + 1) / n, 0)])
    return b


def journaux(k):
    """Distributeur de journaux gratuits, 1,15 m, posé près de la bordure (face à -y)."""
    b = MeshBuf()
    c, t = (("#8c2226", "THE LEVEE"), ("#d8a53a", "GUMBO WEEKLY"), ("#24508a", "APARTMENTS"))[k]
    b.box(ID, -.2, .2, -.17, .17, .32, 1.12, "glossc", c)
    b.face([(-.2, -.17, 1.12), (.2, -.17, 1.12), (.2, .17, 1.2), (-.2, .17, 1.2)], "glossc", shade(c, 1.1))
    for s in (-1, 1):
        b.face([(s * .2, -.17, 1.12), (s * .2, .17, 1.12), (s * .2, .17, 1.2)], "glossc", c)
        b.tube([(s * .15, 0, .34), (s * .15, 0, .02)], .02, "iron", n=6)
        b.box(ID, *sorted((s * .1, s * .2)), -.16, .16, 0, .025, "iron")
    b.face([(-.2, .17, 1.12), (.2, .17, 1.12), (.2, .17, 1.2), (-.2, .17, 1.2)][::-1], "glossc", c)
    b.wall(ID, -.165, .165, .72, 1.06, "rubber", (1, 1, 1), -.172)
    b.wall(ID, -.13, .13, .74, 1.0, "clothc", "#e4dfd0", -.176)
    texte(b, ID, t, "serif", 0, .93, .04, -.178, "#1a1a1a", "clothc", .23)
    b.wall(ID, -.11, .02, .78, .9, "toile", (.31 + .2 * k, 1.1, 0), -.178)
    for q in range(5):
        b.wall(ID, .035, .115, .79 + .022 * q, .797 + .022 * q, "clothc", "#6a665c", -.178)
    b.tube([(-.1, -.18, .69), (-.1, -.21, .69), (.1, -.21, .69), (.1, -.18, .69)], .008, "alloy", n=5)
    texte(b, ID, "FREE", "black", 0, .45, .11, -.174, "#f2eee2", "clothc", .3)
    return b


# ------------------------------------------------------------------ affiches, autocollants, plaques
AFFICHES = (("RIVER RATS", "BRASS BAND", "FRI · 9 PM", "#e0b02c", "#1a1712", "black"), ("GHOST WALK", "every night at eight", "meet at the pump", "#16151c", "#d8d2c0", "serif"),
            ("Mama Tessier", "sings the blues", "thursdays", "#23406e", "#f0d9a0", "script"), ("LOST CAT", "gray · answers to Roux", "reward: pralines", "#efeadc", "#1a1a1a", "black"),
            ("SWAMP TOUR", "airboats · gators", "ask inside", "#2c5a36", "#f2e2a0", "black"), ("SECOND LINE", "sunday · noon", "bring a handkerchief", "#5b2180", "#f0c94b", "black"),
            ("ROOM 4 RENT", "quiet street, loud cat", "tear a number", "#f0ead8", "#8c1f2c", "sans"), ("OPEN MIC", "poets & liars", "tuesdays 8 pm", "#b8431f", "#fff3d6", "serif"))


def _affiche(b, F, k, w, h, d=0., rng=None):
    """Affichette dans le plan de F : fond, image peinte, trois lignes ; coin inférieur parfois décollé."""
    t, s, q, bg, fg, pol = AFFICHES[k % len(AFFICHES)]
    P = lambda x, z, o=0.: F.p(x, d - .002 - o, z)
    n = 4                                                               # bandes : l'affiche peut être enroulée sur un poteau
    for q in range(n):
        x0, x1 = -w + 2 * w * q / n, -w + 2 * w * (q + 1) / n
        if q < n - 1:
            b.face([P(x0, -h), P(x1, -h), P(x1, h), P(x0, h)], "clothc", bg)
        else:
            b.face([P(x0, -h), P(w * .55, -h), P(w, -h * .75), P(w, h), P(x0, h)], "clothc", bg)
        u0, u1, a = q / n, (q + 1) / n, w * .82
        if k % 8 != 3:
            b.face([P(-a + 2 * a * u0, -h * .38, .001), P(-a + 2 * a * u1, -h * .38, .001), P(-a + 2 * a * u1, h * .42, .001), P(-a + 2 * a * u0, h * .42, .001)], "toile", ((k * .37 + .13) % 1., w / (h * .49), 0.),
                   uv=[(u0, 0), (u1, 0), (u1, 1), (u0, 1)])
    if k % 8 == 3:                                                      # portrait du chat perdu
        r = h * .3
        b.face([P(-w * .7, -h * .36, .001), P(w * .7, -h * .36, .001), P(w * .7, h * .42, .001), P(-w * .7, h * .42, .001)], "clothc", "#b9b4a6")
        b.face([P(r * math.cos(TAU * q / 14), -h * .03 + r * .86 * math.sin(TAU * q / 14), .0016) for q in range(14)], "clothc", "#5b5b60")
        for sg in (-1, 1):
            b.face([P(sg * r * .9, h * .02, .0016), P(sg * r * .8, h * .36, .0016), P(sg * r * .2, h * .2, .0016)][::-sg], "clothc", "#5b5b60")
            b.face([P(sg * r * .42 + r * .17 * math.cos(TAU * q / 8), r * .13 * math.sin(TAU * q / 8), .0022) for q in range(8)], "clothc", "#d9b92a")
        b.face([P(-r * .1, -h * .09, .0022), P(0, -h * .13, .0022), P(r * .1, -h * .09, .0022)], "clothc", "#c98a8a")
    b.face([P(w * .55, -h, .0005), P(w * .98, -h * .93, .025), P(w, -h * .75, .0005)], "clothc", shade("#e6e0d0", .9))
    texte(b, F, t, pol if pol != "script" else "serif", 0, h * .54, h * .3, d - .0035, fg, "clothc", 1.75 * w)
    texte(b, F, s, "sans", 0, -h * .6, h * .13, d - .0035, fg, "clothc", 1.7 * w)
    b.wall(F, -w * .6, w * .3, -h * .8, -h * .75, "clothc", fg, d - .0035)      # la dernière ligne n'est plus lisible à cette taille


def affiches_mur(k):
    """Trois à cinq affichettes collées de travers sur un mur, avec les restes des précédentes. Origine : au milieu, z = 0 à 1,5 m du sol."""
    b, rng = MeshBuf(), random.Random(530 + k)
    for i in range(7):                                                 # restes de papier déchiré
        x, z, r = rng.uniform(-.5, .5), rng.uniform(-.4, .4), rng.uniform(.05, .13)
        b.face([(x + r * rng.uniform(.5, 1.2) * math.cos(TAU * q / 9), -.001, z + r * 1.2 * rng.uniform(.5, 1.2) * math.sin(TAU * q / 9)) for q in range(9)], "clothc", shade("#b9b09a", rng.uniform(.7, 1.1)))
    x = -.42
    for i in range((3, 4, 3, 4)[k]):
        w, t = rng.uniform(.105, .15), rng.gauss(0, .035)
        n = len(b.v)
        _affiche(b, ID, (k * 3 + i * 5 + (i > 2)) % 8, w, w * 1.42, -.001 * i)
        c, s, cx, cz = math.cos(t), math.sin(t), x + w, rng.uniform(-.2, .16)
        b.v[n:] = [(cx + p[0] * c - p[2] * s, p[1], cz + p[0] * s + p[2] * c) for p in b.v[n:]]
        x += 2 * w + rng.uniform(-.02, .05)
    return b


def affiches_poteau(k):
    """Affichettes et agrafes autour d'un poteau de bois (rayon 0,17 m). Origine : l'axe du poteau, à 1,5 m du sol."""
    b, rng = MeshBuf(), random.Random(550 + k)
    for i in range(3 + k):
        a, z, w = i * 1.7 + rng.gauss(0, .2), rng.uniform(-.35, .35), rng.uniform(.09, .12)
        n = len(b.v)
        _affiche(b, ID, (k * 2 + i * 3) % 8, w, w * 1.4, -.0015 * i)
        R = .176
        t, c, s = rng.gauss(0, .05), math.cos(a), math.sin(a)
        out = []
        for x, y, h in b.v[n:]:                                        # enroulée sur le fût
            x, h = x * math.cos(t) - h * math.sin(t), x * math.sin(t) + h * math.cos(t)
            q, r = x / R, R - y
            u, v = r * math.sin(q), -r * math.cos(q)
            out.append((u * c - v * s, u * s + v * c, z + h))
        b.v[n:] = out
    for _ in range(40):
        a, z = rng.uniform(0, TAU), rng.uniform(-.55, .6)
        F = Frame((.174 * math.cos(a), .174 * math.sin(a), z), (-math.sin(a), math.cos(a)))
        b.box(F, -.006, .006, -.003, .003, 0, .002, "alloy")
    return b


def autocollants(k):
    """Grappe d'autocollants de groupes et de graffeurs, 30 cm. Plan y = 0."""
    b, rng = MeshBuf(), random.Random(570 + k)
    mots = ("ROUX", "504", "BRASS", "HI MOM", "BAYOU", "NOPE", "YA YA", "FUNK", "EAT", "GATOR")
    for i in range(6 + 2 * k):
        x, z, t = rng.gauss(0, .075), rng.gauss(0, .12), rng.gauss(0, .3)
        w, h = rng.uniform(.03, .055), rng.uniform(.018, .034)
        F = Frame((x, -.0012 * (i + 1), z))
        bg, fg = rng.choice((("#efeadc", "#1a1a1a"), ("#1a1a1a", "#efeadc"), ("#b3201c", "#f4f0e4"), ("#e0b02c", "#1a1712"), ("#1f7f96", "#f4f0e4"), ("#5b2180", "#f0c94b")))
        n = len(b.v)
        if i % 3 == 0:
            b.face([F.p(w * math.cos(TAU * q / 16), 0, w * math.sin(TAU * q / 16)) for q in range(16)], "glossc", bg)
        else:
            b.wall(F, -w, w, -h, h, "glossc", bg)
        texte(b, F, rng.choice(mots), "black", 0, -h * .5, h, -.0006, fg, "clothc", 1.5 * w)
        c, s = math.cos(t), math.sin(t)
        b.v[n:] = [(x + (p[0] - x) * c - (p[2] - z) * s, p[1], z + (p[0] - x) * s + (p[2] - z) * c) for p in b.v[n:]]
    return b


PLAQUES = (("MAISON DUFOUR", "built 1824", "for a sea captain and his nine parrots"), ("HISTORIC RESIDENCE", "circa 1831", "carriageway and courtyard restored 1974"),
           ("THE OLD PRINT SHOP", "1849 - 1911", "the city's first songbook was set here"))
PLAQUETTES = (("GUEST HOUSE", "please ring", "#8a6a2a", "#1a1408"), ("NO PUBLIC RESTROOM", "really. we checked.", "#efeadc", "#8c1f2c"), ("NOTARY", "2nd floor", "#14181c", "#d8c07a"),
              ("PRIVATE COURTYARD", "residents only", "#1f3b30", "#e9dcae"), ("SMILE", "camera in use", "#e0b02c", "#1a1712"))


def plaque_histo(k):
    """Plaque de bronze scellée au mur, 46 x 34 cm."""
    b = MeshBuf()
    t, d, s = PLAQUES[k]
    b.box(ID, -.23, .23, -.016, 0, -.17, .17, "bronze")
    b.box(ID, -.215, .215, -.019, -.016, -.155, .155, "glossc", "#2a1f12")
    for z, h, x, p, f in ((.075, .05, t, "serif", .39), (.0, .035, d, "roman", .25)):
        texte(b, ID, x, p, 0, z, h, -.0205, "#b8924a", "glossc", f)
    m = s.split(" ")
    i = (len(m) + 1) // 2
    texte(b, ID, " ".join(m[:i]), "roman", 0, -.06, .026, -.0205, "#b8924a", "glossc", .37)
    texte(b, ID, " ".join(m[i:]), "roman", 0, -.105, .026, -.0205, "#b8924a", "glossc", .37)
    for x in (-.205, .205):
        for z in (-.145, .145):
            b.tube([(x, -.018, z), (x, -.026, z)], .007, "gold", n=6)
    return b


def plaquette(k):
    b = MeshBuf()
    t, s, bg, fg = PLAQUETTES[k]
    b.box(ID, -.15, .15, -.008, 0, -.075, .075, "glossc", bg)
    texte(b, ID, t, "serif" if k != 1 else "sans", 0, .005, .045, -.0095, fg, "clothc", .26)
    texte(b, ID, s, "sans", 0, -.045, .024, -.0095, fg, "clothc", .24)
    return b


def interphone():
    b = MeshBuf()
    b.box(ID, -.055, .055, -.022, 0, -.11, .11, "alloy")
    for k in range(5):
        b.wall(ID, -.045, .012, .02 - .024 * k, .037 - .024 * k, "clothc", "#ece6d4", -.0225)
        b.tube([(.031, -.022, .029 - .024 * k), (.031, -.028, .029 - .024 * k)], .008, "gold", n=8)
    for k in range(5):
        b.wall(ID, -.03, .03, .06 + .008 * k, .063 + .008 * k, "rubber", (1, 1, 1), -.0225)
    return b


def camera_mur():
    b = MeshBuf()
    b.frustum(Frame((0, 0, 0)), 0, -.03, .03, .03, -.03, .03, 12, "glossc", "#dcdcd6")
    b.tube([(0, -.03, 0), (0, -.13, .03)], .011, "glossc", "#dcdcd6", n=6)
    F = Frame((0, -.17, .045), (.88, -.47))
    b.box(F, -.035, .035, -.1, .08, -.035, .035, "glossc", "#dcdcd6")
    b.box(F, -.042, .042, -.13, .08, .035, .042, "glossc", "#dcdcd6")
    b.wall(F, -.028, .028, -.028, .028, "rubber", (1, 1, 1), -.101)
    b.tube([(0, -.02, -.03), (.02, -.02, -.12), (.02, 0, -.16)], .004, "rubber", n=4)
    return b


def compteur_gaz():
    """Compteur à gaz au pied du mur : tuyaux jaunes ternis, boîtier gris, régulateur."""
    b = MeshBuf()
    c = "#8a8f8c"
    b.tube([(-.16, -.09, 0), (-.16, -.09, .52), (-.1, -.1, .56), (-.06, -.1, .5)], .018, "glossc", "#a08a3a", n=7)
    b.tube([(.06, -.1, .5), (.1, -.1, .56), (.18, -.09, .6), (.2, 0, .62)], .018, "glossc", "#a08a3a", n=7)
    b.box(ID, -.12, .12, -.19, -.03, .18, .46, "glossc", c)
    b.box(ID, -.1, .1, -.205, -.19, .2, .34, "glossc", shade(c, .85))
    b.box(ID, -.09, .09, -.2, -.19, .36, .44, "glossc", "#1a1c1c")
    b.wall(ID, -.075, .075, .375, .425, "clothc", "#e8e4d6", -.2015)
    for x in (-.06, .06):
        b.frustum(ID, x, -.1, .026, .026, .46, .51, 10, "cast")
    b.tube([(-.16, -.14, .24), (-.16, -.04, .24)], .05, "glossc", c, n=12)
    return b


def boite_lettres(k):
    """Variantes de boîte aux lettres : 0 fente de laiton et courrier qui dépasse, 1 rangée de trois casiers d'immeuble."""
    b = MeshBuf()
    if k == 0:
        b.box(ID, -.19, .19, -.1, 0, 0, .26, "glossc", "#5b1f22")
        b.face([(-.2, -.12, .25), (.2, -.12, .25), (.2, 0, .32), (-.2, 0, .32)], "glossc", "#4a181b")
        b.wall(ID, -.13, .13, .17, .2, "gold", (1, 1, 1), -.102)
        for x, t, c in ((-.06, .06, "#ece6d4"), (.03, .1, "#cfd8dc"), (.07, .04, "#e9d9a0")):
            b.face([(x - .09, -.11, .24), (x + .09, -.11, .24), (x + .09, -.05 - t * .2, .24 + t + .05), (x - .09, -.05 - t * .2, .24 + t + .02)], "clothc", c)
    else:
        for i in range(3):
            x = -.17 + .17 * i
            b.box(ID, x - .08, x + .08, -.1, 0, 0, .34, "alloy")
            b.wall(ID, x - .06, x + .06, .25, .275, "rubber", (1, 1, 1), -.1015)
            b.wall(ID, x - .05, x + .05, .16, .2, "clothc", "#ece6d4", -.1015)
            b.tube([(x + .05, -.1, .1), (x + .05, -.108, .1)], .009, "gold", n=8)
    return b


def marque_sol(k):
    """Marques à la bombe des services : flèches et lettres de repérage des réseaux, à demi effacées."""
    b, rng = MeshBuf(), random.Random(590 + k)
    c = ("#c8501e", "#2c6fb0", "#c9b52c")[k]

    def trait(p, q, w=.035):
        n = max(2, int(math.dist(p, q) / .08))
        for i in range(n):
            if rng.random() < .2:
                continue
            a, e = i / n, (i + .9) / n
            dx, dy = q[0] - p[0], q[1] - p[1]
            L = math.hypot(dx, dy)
            nx, ny, h = -dy / L * w / 2, dx / L * w / 2, .0042
            j = lambda: rng.gauss(0, .004)
            b.face([(p[0] + dx * a + nx + j(), p[1] + dy * a + ny + j(), h), (p[0] + dx * a - nx + j(), p[1] + dy * a - ny + j(), h),
                    (p[0] + dx * e - nx + j(), p[1] + dy * e - ny + j(), h), (p[0] + dx * e + nx + j(), p[1] + dy * e + ny + j(), h)], "clothc", shade(c, rng.uniform(.45, .8)))
    trait((-.9, 0), (.9, 0))
    trait((.9, 0), (.72, .12)); trait((.9, 0), (.72, -.12))
    if k != 1:
        trait((-.9, -.2), (-.9, .2))
    n = len(b.v)
    texte(b, ID, ("COMM", "W 6\"", "GAS")[k], "sans", 0, .1, .18, 0, shade(c, .6), "clothc", .7)
    b.v[n:] = [(x, z, .0042) for x, _y, z in b.v[n:]]
    return b


# ------------------------------------------------------------------ place Jackson
def pose_voyante(k):
    """Ce qu'une voyante pose sur sa nappe (plateau à 0,74 m du sol, origine au sol, au milieu de la table) et sa pancarte devant."""
    b, rng = MeshBuf(), random.Random(610 + k)
    z = .744
    if k == 0:
        b.frustum(ID, .05, .12, .055, .04, z, z + .04, 14, "gold", smooth=True)
        balle(b, .05, .12, z + .095, .065, "carglass", (1, 1, 1), 16, 10)
        b.tube([(-.28, .1, z), (-.28, .1, z + .02)], .05, "gold", n=12)
    elif k == 1:
        balle(b, -.02, .15, z + .07, .065, "clothc", "#e4dcc4", 12, 8)         # crâne de résine
        b.box(ID, -.045, .005, .085, .14, z, z + .045, "clothc", "#dcd2b8")
        for s in (-1, 1):
            disque_v(b, -.02 + s * .026, .086, z + .075, .017, "clothc", "#17120e")
        for x, y in ((.2, .16), (.27, .1), (-.2, .2)):
            b.frustum(ID, x, y, .022, .022, z, z + rng.uniform(.06, .13), 9, "clothc", rng.choice(("#6a2a7a", "#7a1f24", "#efe6cf")), smooth=True)
    else:
        for i in range(9):                                                      # pierres et petits flacons
            x, y = rng.uniform(-.27, .27), rng.uniform(.08, .28)
            if i % 2:
                bouteille(b, x, y, z, rng.choice(("#2f5a72", "#6a2a7a", "#7a5a1c")), "#efe6cf", .1, .016)
            else:
                balle(b, x, y, z + .016, .022, "glossc", rng.choice(("#7a4fb0", "#d977a0", "#2b7a4b", "#e8e4da")), 6, 4)
    bg, fg, t, s = (("#3d1c52", "#e8c96a", "TAROT", "palms & cards"), ("#14110f", "#e6dfcf", "READINGS", "past · future · parking"), ("#7a1f24", "#f2e2b0", "ASK ME", "first question free"))[k]
    F = ID.at(0, -.44, 0)
    b.box(F, -.22, .22, -.012, 0, .36, .68, "clothc", bg)
    texte(b, F, t, "serif", 0, .54, .08, -.0135, fg, "clothc", .38)
    texte(b, F, s, "script", 0, .42, .055, -.0135, fg, "clothc", .38)
    for x in (-.18, .18):
        b.tube([(x, -.44, .68), (x * .95, -.38, z)], .002, "rubber", n=3)
    return b


def disque_v(b, x, y, z, r, mat, col, n=10):
    b.face([(x + r * math.cos(TAU * k / n), y, z + r * math.sin(TAU * k / n)) for k in range(n)], mat, col)


def materiel_peintre(k):
    """Matériel d'un peintre de la place : 0 bac d'estampes sous cache, 1 glacière, sac et bouteille d'eau, 2 petite table à couleurs."""
    from modules import painting
    b, rng = MeshBuf(), random.Random(630 + k)
    if k == 0:
        for s in (-1, 1):
            for y in (-.2, .2):
                b.tube([(s * .36, y, 0), (s * .36, -y, .62)], .013, "planks", n=5)
        b.box(ID, -.42, .42, -.22, .22, .5, .52, "planks")
        for y in (-.22, .2):
            b.box(ID, -.42, .42, y, y + .02, .52, .68, "planks")
        for x in (-.42, 0, .4):
            b.box(ID, x, x + .02, -.22, .22, .52, .68, "planks")
        for h in (-.2, .21):
            for i in range(9):
                painting(b, Frame((h + rng.gauss(0, .006), -.17 + .04 * i, .72 + rng.uniform(-.02, .02))), .34, .4, rng)
        b.box(ID, -.16, .16, -.235, -.222, .54, .66, "clothc", "#efe9d8")
        texte(b, ID, "PRINTS $15", "black", 0, .575, .06, -.237, "#8c1f2c", "clothc", .27)
    elif k == 1:
        b.box(ID, -.26, .2, -.16, .16, .02, .3, "glossc", "#23508c")
        b.box(ID, -.275, .215, -.175, .175, .3, .37, "glossc", "#e8e6de")
        b.tube([(-.28, 0, .3), (-.3, 0, .16), (.24, 0, .16), (.22, 0, .3)], .009, "glossc", "#e8e6de", n=5)
        bouteille(b, .36, -.08, 0, "#5f8fa6", "#e8e6de", .25, .035)
    else:
        b.box(ID, -.28, .28, -.2, .2, .6, .62, "planks")
        for s in (-1, 1):
            b.tube([(s * .24, -.17, 0), (s * .24, .17, .6)], .011, "alloy", n=5)
            b.tube([(s * .24, .17, 0), (s * .24, -.17, .6)], .011, "alloy", n=5)
        for i in range(16):                                             # tubes de couleur
            c = rng.choice(("#b3243c", "#d89a22", "#2b7a4b", "#3a4fa0", "#7a2f8f", "#e6dfcf", "#1f8c96", "#17140f"))
            F = Frame((rng.uniform(-.24, .05), rng.uniform(-.16, .16), .621), (math.cos(i * 1.9), math.sin(i * 1.9)))
            b.box(F, -.035, .02, -.009, .009, 0, .012, "alloy")
            b.box(F, .02, .032, -.006, .006, 0, .012, "glossc", c)
            b.box(F, -.01, .012, -.0095, .0095, .0, .0128, "glossc", c)
        for x, y, c in ((.14, .09, "#7f9aa0"), (.21, -.02, "#8a6f5a")):  # pots et pinceaux
            b.frustum(ID, x, y, .035, .04, .62, .73, 12, "alloy", smooth=True, cap=False)
            disque(b, x, y, .7, .036, "glossc", c, 12)
            for q in range(6):
                a = q * 1.1
                b.tube([(x, y, .66), (x + .05 * math.cos(a), y + .05 * math.sin(a), .86)], .004, "planks", n=4)
                b.tube([(x + .05 * math.cos(a), y + .05 * math.sin(a), .86), (x + .057 * math.cos(a), y + .057 * math.sin(a), .89)], .006, "clothc", rng.choice(("#3a2a1c", "#b3243c", "#3a4fa0")), n=4, r1=.002)
        b.tube([(.12, -.12, .64), (.12, -.2, .5), (.1, -.21, .36)], .02, "clothc", "#8a9a9c", n=5)          # chiffon
    return b


# ------------------------------------------------------------------ vélos
def velo(k):
    """1 : vélo de plage à guidon haut, sans panier ; 2 : vélo de livreur, porte-bagages et caisse ; antivol en U. Couleur par `tint`."""
    b = MeshBuf()
    mt = "carpaint"
    r = .34 if k == 1 else .33
    for y in (-.56, .54):
        P = lambda rr, a, u=0., y=y: (u, y + rr * math.cos(a), r + rr * math.sin(a))
        b.tube([P(r - .024, TAU * q / 32) for q in range(33)], .026 if k == 1 else .017, "rubber", n=8, smooth=True)
        b.tube([P(r - .056, TAU * q / 32) for q in range(33)], .012, "glossc", "#e6e0d0" if k == 1 else "#2a2a2c", n=6)
        for q in range(16):
            b.tube([P(.02, TAU * q / 16 + .3, .03 * (-1) ** q), P(r - .056, TAU * q / 16)], .0016, "alloy", n=3)
        b.tube([(-.05, y, r), (.05, y, r)], .02, "alloy", n=8)
    t = lambda p, q, rr=.017: b.tube([p, q], rr, mt, n=8)
    if k == 1:                                                            # cadre courbe
        b.tube([(0, -.42, .74), (0, -.2, .52), (0, .05, .33), (0, .1, .3)], .02, mt, n=8, smooth=True)
        b.tube([(0, -.41, .82), (0, -.15, .68), (0, .15, .6), (0, .4, .46), (0, .54, r)], .016, mt, n=8, smooth=True)
        t((0, .1, .3), (0, .26, .8)); t((0, .54, r), (0, .1, .3), .011)
        t((0, -.56, r), (0, -.4, .98), .015)
        b.tube([(-.36, .06, 1.16), (-.34, -.1, 1.2), (-.18, -.33, 1.18), (0, -.39, 1.02), (.18, -.33, 1.18), (.34, -.1, 1.2), (.36, .06, 1.16)], .012, "alloy", n=6, smooth=True)
        g = ((.355, .02, 1.17), (.365, .13, 1.15))
    else:
        t((0, .08, .29), (0, .24, .86)); t((0, .08, .29), (0, -.43, .7), .021); t((0, .22, .8), (0, -.42, .82)); t((0, .54, r), (0, .23, .78), .01); t((0, .54, r), (0, .08, .29), .011)
        t((0, -.56, r), (0, -.4, .96), .014)
        b.tube([(-.28, -.42, .98), (0, -.42, .96), (.28, -.42, .98)], .012, "alloy", n=6)
        g = ((.18, -.42, .975), (.29, -.42, .98))
        for s in (-1, 1):
            b.tube([(s * .06, .3, .76), (s * .06, .72, .76), (s * .05, .54, r)], .006, "alloy", n=4)
        b.box(ID, -.21, .21, .3, .72, .775, 1.05, "glossc", "#8a2a24")    # caisse de livraison fatiguée
        b.box(ID, -.215, .215, .295, .725, 1.03, 1.07, "rubber")
        texte(b, ID.at(0, 0, 0, math.pi / 2), "PO'BOYS", "black", .51, .87, .09, -.212, "#efe6cf", "clothc", .34)
        texte(b, ID.at(0, 0, 0, -math.pi / 2), "PO'BOYS", "black", -.51, .87, .09, -.212, "#efe6cf", "clothc", .34)
    for s in (-1, 1):
        b.tube([(s * g[0][0], *g[0][1:]), (s * g[1][0], *g[1][1:])], .018, "rubber", n=8)
        b.tube([(s * .05, .1, .3), (s * .06, .1 + s * .13, .3 - s * .1)], .009, "alloy", n=4)
        b.box(ID, *sorted((s * .06, s * .15)), .1 + s * .13 - .035, .1 + s * .13 + .035, .29 - s * .1, .31 - s * .1, "rubber")
    y = .28 if k == 1 else .255
    b.tube([(0, y - .02, .8), (0, y, .93)], .013, "alloy", n=8)
    b.box(ID, -.11 if k == 1 else -.07, .11 if k == 1 else .07, y - .06, y + .19, .92, .985, "clothc", "#5a3a24")
    b.box(ID, -.03, .03, y - .17, y - .06, .935, .975, "clothc", "#5a3a24")
    b.tube([(.05, .1 + .09 * math.cos(TAU * q / 18), .3 + .09 * math.sin(TAU * q / 18)) for q in range(19)], .005, "alloy")
    b.tube([(-.02, -.2, .5), (-.1, -.2, .5), (-.12, -.26, .46), (-.1, -.32, .5), (-.02, -.32, .55)], .009, "rubber", n=6)      # antivol
    b.tube([(0, .1, .3), (.15, .17, .02)], .009, "alloy")
    return b


BUILD = {**{f"jardin_rail{k}": (lambda k=k: jardin_rail(k)) for k in range(6)}, **{f"suspension{k}": (lambda k=k: suspension(k)) for k in range(3)},
         **{f"pot_porte{k}": (lambda k=k: pot_porte(k)) for k in range(4)}, "gal_chaise": gal_chaise, **{f"gal_berceuse{k}": (lambda k=k: gal_berceuse(k)) for k in range(2)},
         **{f"gal_table{k}": (lambda k=k: gal_table(k)) for k in range(2)}, **{f"tapis_rail{k}": (lambda k=k: tapis_rail(k)) for k in range(3)},
         **{f"colliers_rail{k}": (lambda k=k: colliers_rail(k)) for k in range(2)}, "carillon": carillon, "store_bambou": store_bambou, "rideau_galerie": rideau_galerie,
         **{f"panneau_rail{k}": (lambda k=k: panneau_rail(k)) for k in range(3)}, **{f"couvert{k}": (lambda k=k: couvert(k)) for k in range(6)},
         **{f"menu_ardoise{k}": (lambda k=k: ardoise(k)) for k in range(6)}, **{f"paillasson{k}": (lambda k=k: paillasson(k)) for k in range(3)},
         **{f"livraison{k}": (lambda k=k: caisses(k)) for k in range(5)}, **{f"bac_roulant{k}": (lambda k=k: poubelle_roulante(k)) for k in range(2)},
         "tuyau_lavage": tuyau_lavage, "seau_essoreur": seau_essoreur, "chevalet_mouille": chevalet_mouille, **{f"trottoir_mouille{k}": (lambda k=k: flaque(k)) for k in range(2)},
         **{f"journaux{k}": (lambda k=k: journaux(k)) for k in range(3)}, **{f"affiches_mur{k}": (lambda k=k: affiches_mur(k)) for k in range(4)},
         **{f"affiches_poteau{k}": (lambda k=k: affiches_poteau(k)) for k in range(3)}, **{f"autocollants{k}": (lambda k=k: autocollants(k)) for k in range(3)},
         **{f"plaque_histo{k}": (lambda k=k: plaque_histo(k)) for k in range(3)}, **{f"plaquette{k}": (lambda k=k: plaquette(k)) for k in range(5)},
         "interphone": interphone, "camera_mur": camera_mur, "compteur_gaz": compteur_gaz, **{f"boite_lettres{k + 1}": (lambda k=k: boite_lettres(k)) for k in range(2)},
         **{f"marque_sol{k}": (lambda k=k: marque_sol(k)) for k in range(3)}, **{f"voyante{k}": (lambda k=k: pose_voyante(k)) for k in range(3)},
         **{f"peintre{k}": (lambda k=k: materiel_peintre(k)) for k in range(3)}, **{f"bike{k}": (lambda k=k: velo(k)) for k in (1, 2)}}


def modules_for(used):
    return {k: f() for k, f in BUILD.items() if k in used}
