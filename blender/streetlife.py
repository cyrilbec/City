"""Objets de la vie de rue : parasols, tables, chaises, toiles d'artistes, marquages au sol, avaloirs."""
import math
import random

from meshbuf import ID, Frame, MeshBuf

TAU = 2 * math.pi


def parasol():
    """Parasol de 2,7 m, toile teintée par `tint`."""
    b, n = MeshBuf(), 8
    R, zt, ze = 1.36, 2.62, 2.12
    P = lambda t, k: (R * t * math.cos(TAU * k / n), R * t * math.sin(TAU * k / n), zt - (zt - ze) * t ** 1.15)
    for k in range(n):
        for i in range(5):                                        # pans légèrement creusés entre les baleines
            for j in range(4):
                def Q(t, u):
                    A, B = P(t, k), P(t, k + 1)
                    return (A[0] + (B[0] - A[0]) * u, A[1] + (B[1] - A[1]) * u, A[2] - .07 * t * 4 * u * (1 - u))
                c = [(i / 5, j / 4), ((i + 1) / 5, j / 4), ((i + 1) / 5, (j + 1) / 4), (i / 5, (j + 1) / 4)]
                q = [Q(t, u) for t, u in c]
                b.face(q[1:] if i == 0 else q, "canvas", smooth=True)
        for j in range(4):                                        # lambrequin
            def Q(t, u):
                A, B = P(t, k), P(t, k + 1)
                return (A[0] + (B[0] - A[0]) * u, A[1] + (B[1] - A[1]) * u, A[2] - .07 * 4 * u * (1 - u))
            A, B = Q(1, j / 4), Q(1, (j + 1) / 4)
            b.face([(A[0], A[1], A[2] - .16), (B[0], B[1], B[2] - .16), B, A], "canvas")
        b.tube([(0, 0, 2.0), tuple(v * .62 for v in P(1, k)[:2]) + (P(.62, k)[2] - .02,)], .007, "alloy")
        A, M, B = P(.02, k), P(.5, k), P(1, k)
        b.tube([(x, y, z - .012) for x, y, z in (A, M, B)], .007, "alloy")
    b.frustum(ID, 0, 0, .022, .022, .05, 2.7, 10, "alloy", smooth=True)
    b.frustum(ID, 0, 0, .26, .22, 0, .07, 20, "cast")
    return b


def round_table():
    """Guéridon de bistrot en fonte."""
    b = MeshBuf()
    b.frustum(ID, 0, 0, .36, .36, .71, .735, 32, "ironp")
    b.frustum(ID, 0, 0, .03, .03, .1, .71, 10, "ironp", smooth=True)
    for k in range(3):
        a = TAU * k / 3
        c, s = math.cos(a), math.sin(a)
        b.tube([(0, 0, .16), (.15 * c, .15 * s, .12), (.27 * c, .27 * s, .015)], .016, "ironp", n=6)
    for x, y, h in ((.12, .1, .1), (-.14, .05, .12), (.02, -.17, .09)):      # verres
        b.frustum(ID, x, y, .03, .036, .735, .735 + h, 12, "carglass")
    return b


def cloth_table():
    """Table pliante couverte d'une nappe (`tint`) : cartes et bougies des voyantes."""
    b = MeshBuf()
    rng = random.Random(4)
    b.box(ID, -.46, .46, -.36, .36, .72, .74, "canvas")
    for k in range(4):                                            # plis de la nappe
        F = ID.at(0, 0, 0, math.pi / 2 * k)
        L, d = (.46, .36) if k % 2 == 0 else (.36, .46)
        n = 14
        f = lambda t, z: (-L + 2 * L * t, -d - (.74 - z) * .12 - .035 * math.sin(t * 26) * (.74 - z) / .5, z)
        for i in range(n * 2):
            for za, zb in ((.2, .47), (.47, .74)):
                b.face([F.p(*f(i / n / 2, za)), F.p(*f((i + 1) / n / 2, za)), F.p(*f((i + 1) / n / 2, zb)), F.p(*f(i / n / 2, zb))], "canvas", smooth=True)
    for k in range(6):
        x, y = -.26 + .1 * k, rng.uniform(-.08, .05)
        G = ID.at(x, y, 0, rng.uniform(-.2, .2))
        b.box(G, -.035, .035, -.06, .06, .74, .743, "glossc", rng.choice(("#8c2f39", "#e8ddc4", "#27508c")))
    for x, y in ((-.34, .24), (.34, .22)):
        b.frustum(ID, x, y, .03, .03, .74, .85, 10, "clothc", "#efe6cf")
        b.frustum(ID, x, y, .008, .001, .86, .9, 6, "flame")
    return b


def chair():
    """Chaise pliante en bois et métal, assise vers -y."""
    b = MeshBuf()
    for k in range(5):
        b.box(ID, -.2, .2, -.22 + .085 * k, -.15 + .085 * k, .44, .458, "planks")
    for z in (.66, .76, .86):
        b.box(ID, -.2, .2, .2 + (z - .44) * .16, .215 + (z - .44) * .16, z, z + .06, "planks")
    for s in (-1, 1):
        b.tube([(s * .21, .3, .93), (s * .21, .19, .45), (s * .21, -.24, 0)], .011, "ironp", n=6)
        b.tube([(s * .19, -.2, .44), (s * .19, .28, 0)], .011, "ironp", n=6)
    return b


def canvases(seed):
    """Trois mètres de toiles accrochées à la grille (posées face à -y)."""
    from modules import painting
    b, rng = MeshBuf(), random.Random(90 + seed)
    x = -1.45
    while x < 1.2:
        w = rng.choice((.42, .55, .7, .85))
        if x + w > 1.5:
            break
        z, top = .5, 2.05
        while z < top - .4:
            h = min(rng.choice((.4, .52, .68)), top - z)
            painting(b, ID.at(x + w / 2, -.035, z + h / 2), w * rng.uniform(.88, 1), h * .93, rng)
            z += h + .03
        x += w + .05
    return b


def easel(seed):
    """Chevalet d'artiste et sa toile."""
    from modules import painting
    b, rng = MeshBuf(), random.Random(70 + seed)
    for p, q in (((-.32, -.1, 0), (-.04, .12, 1.7)), ((.32, -.1, 0), (.04, .12, 1.7)), ((0, .62, 0), (0, .13, 1.62))):
        b.tube([p, q], .016, "planks")
    b.box(ID, -.36, .36, -.06, .04, .74, .77, "planks")
    painting(b, ID.at(0, -.03, 1.1), .72, .62, rng)
    return b


def zebra():
    b = MeshBuf()                                                 # 1 m de long (x) sur 0,5 m
    b.flat(ID, 0, 1, -.24, .24, .006, "paintline")
    return b


def gully():
    """Avaloir : bouche sous la bordure et grille de fonte dans le caniveau."""
    b = MeshBuf()
    b.box(ID, -.5, .5, -.012, .02, .015, .115, "rubber")
    for z0, z1 in ((.115, .135), (0, .015)):
        b.box(ID, -.54, .54, -.02, .02, z0, z1, "cast")
    for s in (-1, 1):
        b.box(ID, *sorted((s * .5, s * .54)), -.02, .02, 0, .135, "cast")
    b.box(ID, -.4, .4, -.48, -.06, -.02, .004, "rubber")
    for k in range(11):
        x = -.4 + .8 * k / 10
        b.box(ID, x - .018, x + .018, -.5, -.04, 0, .013, "cast")
    for y in (-.5, -.28, -.06):
        b.box(ID, -.42, .42, y - .015, y + .015, 0, .013, "cast")
    return b


# points d'attache des fils sur un poteau (x en travers de la rue, z au-dessus du sol) : rayon, matériau, flèche relative à la portée
POLE_WIRES = [(0., 10.8, .0085, "alloy", .011), (-.95, 9.72, .0085, "alloy", .011), (.95, 9.72, .0085, "alloy", .011),   # phases
              (.3, 8.75, .0075, "alloy", .014),                                                                           # neutre
              (.3, 8.2, .013, "rubber", .017),                                                                            # torsadé basse tension
              (.24, 6.7, .03, "rubber", .024), (.28, 6.28, .019, "rubber", .022)]                                         # câble TV et fibre sur leur porteur


def _insulator(b, x, z, y=0., h=.17):
    """Isolateur à jupes : tige, trois cloches de verre ou de porcelaine."""
    F = Frame((x, y, z))
    b.frustum(F, 0, 0, .012, .012, 0, h, 8, "alloy")
    for k, (r0, r1) in enumerate(((.05, .042), (.044, .036), (.036, .026))):
        b.frustum(F, 0, 0, r0, r1, .02 + .045 * k, .06 + .045 * k, 12, "glossc", "#7d9298", smooth=True)


def wood_pole(trans=0):
    """Poteau de distribution en bois : traverse à jambes de force, isolateurs, console basse tension, câbles de télécoms, parfois transformateur(s)."""
    b = MeshBuf()
    H = 10.6
    b.frustum(ID, 0, 0, .178, .115, -.3, H, 18, "beam", smooth=True)
    b.frustum(ID, 0, 0, .125, .02, H - .01, H + .1, 12, "beam", smooth=True)
    zc = 9.5                                                          # traverse
    b.box(ID, -1.35, 1.35, -.2, -.1, zc - .06, zc + .06, "beam")
    for sg in (-1, 1):
        b.tube([(sg * .92, -.15, zc - .04), (sg * .08, -.13, zc - .9)], .012, "alloy", n=4)               # jambes de force
        b.box(ID, *sorted((sg * .1, sg * .16)), -.185, -.1, zc - .1, zc + .1, "alloy")
        _insulator(b, sg * .95, zc + .06, -.15)
    b.tube([(0, -.15, zc + .06), (0, -.1, zc + .1)], .01, "alloy", n=4)
    _insulator(b, 0, H + .08)                                         # isolateur de tête
    b.tube([(-.1, -.2, zc), (.1, -.08, zc)], .007, "alloy", n=4)       # boulon traversant
    for z, x, mat in ((8.75, .3, "alloy"), (8.2, .3, "alloy")):       # consoles du neutre et du torsadé
        b.tube([(0, .1, z), (x, .1, z)], .011, "alloy", n=5)
        b.frustum(Frame((x, .1, z)), 0, 0, .026, .026, -.03, .03, 8, "glossc", "#cfc9bc")
    for z, x in ((6.7, .24), (6.28, .28)):                            # crochets des télécoms
        b.tube([(0, .12, z + .05), (x, .12, z + .05), (x, .12, z + .01)], .008, "alloy", n=4)
    b.tube([(.24, .12, 6.8), (.28, .12, 6.4)], .003, "alloy", n=3)
    # transformateurs : cuve grise, couvercle, traversée haute tension, jumeaux de fusibles
    for k in range(trans):
        y = (-.3 if k == 0 else .3) if trans == 2 else -.0
        x = -.42
        z0 = 8.35
        F = Frame((x, y - .05 if trans == 1 else y, z0))
        b.frustum(F, 0, 0, .225, .225, 0, .75, 20, "glossc", "#7f8480", smooth=True)
        b.frustum(F, 0, 0, .23, .1, .75, .83, 20, "glossc", "#7f8480", smooth=True)
        b.frustum(F, 0, 0, .05, .035, .83, .96, 10, "glossc", "#8d9a9e", smooth=True)
        b.tube([(x, y - .05 if trans == 1 else y, z0 + .96), (x * .5, -.12, zc - .02)], .007, "rubber", n=4)
        for zz in (z0 + .12, z0 + .62):
            b.tube([(x + .0, y + (-.05 if trans == 1 else 0) + .2, zz), (-.12, -.1, zz)], .014, "alloy", n=4)   # ferrures de suspension
    b.box(ID, .12, .16, .105, .125, 0, 8.9, "alloy")                  # moulure de la mise à la terre
    b.tube([(.13, .12, 0), (.13, .12, 3.2)], .03, "alloy", n=8)       # gaine
    b.box(ID, -.05, .05, .11, .125, 2.6, 2.75, "alloy")               # plaque d'immatriculation du poteau
    for z in (1.3, 1.9, 3.3):                                         # agrafes d'affiches
        b.box(ID, -.02, .02, .115, .13, z, z + .03, "alloy")
    return b


BUILD = {"poteau_bois": wood_pole, "poteau_tr1": lambda: wood_pole(1), "poteau_tr2": lambda: wood_pole(2), "parasol": parasol, "gueridon": round_table, "table_nappe": cloth_table, "chaise": chair, "zebra": zebra, "avaloir": gully,
         **{f"toiles{k}": (lambda k=k: canvases(k)) for k in range(4)}, **{f"chevalet{k}": (lambda k=k: easel(k)) for k in range(3)}}


def modules_for(used):
    return {k: f() for k, f in BUILD.items() if k in used}
