"""Oiseaux, déchets, feuilles mortes et fils électriques."""
import math
import random

import bpy
import numpy as np

from commerce import ball, shade
from meshbuf import ID, Frame, MeshBuf

TAU = 2 * math.pi


# ---------------------------------------------------------------- oiseaux (vers -y)
def bird(name, coll, pose):
    """Oiseau posé : volumes fondus ; bec, yeux et pattes ajoutés. pose : debout | picore | marche"""
    from vehicles import limb
    V, T = [], []
    L = lambda *p: limb(V, T, p, 14)
    L((0, .1, .13, .035), (0, .04, .145, .056), (0, -.04, .165, .058), (0, -.085, .19, .042))
    L((0, .09, .13, .026), (0, .16, .115, .02), (0, .22, .105, .014))                      # queue
    for s in (-1, 1):                                                                     # ailes repliées
        L((s * .042, -.05, .17, .03), (s * .05, .04, .155, .028), (s * .03, .13, .13, .013), (s * .016, .17, .122, .006))
    if pose == "picore":
        head = (0, -.155, .055)
        L((0, -.08, .185, .036), (0, -.125, .14, .027), (*head, .025))
        beak = [(0, -.172, .042), (0, -.188, .012)]
    else:
        dy = -.02 if pose == "marche" else 0
        head = (0, -.115 + dy, .285)
        L((0, -.08, .195, .038), (0, -.1 + dy, .24, .027), (*head, .026))
        beak = [(0, -.136 + dy, .283), (0, -.165 + dy, .273)]
    me = bpy.data.meshes.new("brut")
    me.from_pydata(np.concatenate(V).tolist(), [], np.concatenate(T).tolist())
    ob = bpy.data.objects.new("brut", me)
    coll.objects.link(ob)
    r = ob.modifiers.new("r", "REMESH"); r.mode, r.voxel_size, r.use_smooth_shade = "VOXEL", .0055, True
    m = ob.modifiers.new("s", "SMOOTH"); m.factor, m.iterations = .5, 4
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob)
    b = MeshBuf()
    n = len(out.vertices)
    co = np.empty(n * 3, np.float32); out.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    ang = math.atan2(head[2] - .19, .03)
    for p in out.polygons:                                                                # couleurs du plumage
        c = co[list(p.vertices)]
        x, y, z = c.mean(0)
        d = math.dist((x, y, z), head)
        near_neck = y < -.075 and d > .03
        if d < .034:
            col = "#39414c"
        elif near_neck:
            col = "#3f5f56" if z > .2 - (.05 if pose == "picore" else 0) else "#5b4a66"
        elif y > .17:
            col = "#3a3f47" if y > .2 else "#6f7680"
        elif abs(x) > .034 and z > .12 and (.045 < y < .06 or .085 < y < .1):
            col = "#2a2e35"                                                               # barres alaires
        elif abs(x) > .03 and y > .11:
            col = "#4a5059"
        else:
            col = "#8a929c"
        b.face([tuple(v) for v in c], "plumage", col, smooth=True)
    b.tube(beak, .0065, "clothc", "#2b2a2a", n=6, r1=.0015)
    for s in (-1, 1):
        ball(b, head[0] + s * .0235, head[1] - .006, head[2] + .004, .0055, "glossc", "#c9581c", 8, 6)
        ball(b, head[0] + s * .0265, head[1] - .007, head[2] + .004, .0032, "glossc", "#0a0808", 6, 4)
        fy = s * .035 if pose == "marche" else 0
        F = (s * .026, -.005 + fy, .004)
        b.tube([(s * .024, .015, .11), (s * .026, .02 + fy * .4, .06), F], .005, "clothc", "#a8382e", n=6)
        for a in (-.5, 0, .5, math.pi):
            l = .032 if a < 3 else .016
            b.tube([F, (F[0] + l * math.sin(a), F[1] - l * math.cos(a), .003)], .003, "clothc", "#a8382e", n=4, r1=.0015)
    return b.build(name, coll)


def flying(name, coll, up, gull=False):
    """Oiseau en vol, ailes levées ou baissées."""
    b, n = MeshBuf(), 14
    k = 1.55 if gull else 1.
    body, back, tip = ("#f1f1ee", "#a9b1b8", "#1d1f22") if gull else ("#8a929c", "#767e88", "#3a3f47")
    prof = [(-.17, .004), (-.155, .02), (-.12, .03), (-.07, .045), (0, .055), (.08, .042), (.15, .02), (.19, .008)]
    P = lambda i, a: (k * prof[i][1] * math.cos(a), k * prof[i][0], k * prof[i][1] * .9 * math.sin(a))
    for i in range(len(prof) - 1):
        for q in range(n):
            a, e = TAU * q / n, TAU * (q + 1) / n
            b.face([P(i, a), P(i, e), P(i + 1, e), P(i + 1, a)], "plumage", "#39414c" if not gull and i < 2 else body, smooth=True)
    for q in range(7):                                                                     # queue en éventail
        a, e = -.38 + .76 * q / 7, -.38 + .76 * (q + 1) / 7
        f = lambda t, r: (k * r * math.sin(t), k * (.13 + r * math.cos(t)), .0)
        b.face([f(a, .02), f(a, .15), f(e, .15), f(e, .02)], "plumage", body if gull else "#5a616b")
    dih = (.75, -.1) if up else (-.35, -.25)
    for s in (-1, 1):                                                                      # aile : bras puis main, rémiges découpées
        m = 12
        def rib(t):
            """Bord d'attaque, bord de fuite de l'aile à l'envergure t."""
            in_, out_ = min(t, .45), max(0, t - .45)
            x = .03 + .36 * (in_ * math.cos(dih[0]) + out_ * math.cos(dih[0] + dih[1]))
            z = .02 + .36 * (in_ * math.sin(dih[0]) + out_ * math.sin(dih[0] + dih[1]))
            lead = -.075 - .06 * math.sin(math.pi * min(1, t / .9)) + .13 * t ** 3
            chord = .13 * (1 - t ** 3.2 * .72)
            return x, z, lead, lead + chord
        for i in range(m):
            (x0, z0, a0, c0), (x1, z1, a1, c1) = rib(i / m), rib((i + 1) / m)
            notch = .018 * (i % 2)
            c0, c1 = c0 - notch, c1 - notch
            mid = lambda a, c: a + (c - a) * .35
            col = tip if i > m * (.78 if gull else .7) else back
            for (pa, pb, qa, qb, dz0, dz1, cc) in ((a0, mid(a0, c0), a1, mid(a1, c1), 0, .008, shade(col, 1.15)), (mid(a0, c0), c0, mid(a1, c1), c1, .008, 0, col)):
                q = [(s * k * x0, k * pa, k * (z0 + dz0)), (s * k * x1, k * qa, k * (z1 + dz0)), (s * k * x1, k * qb, k * (z1 + dz1)), (s * k * x0, k * pb, k * (z0 + dz1))]
                b.face(q if s > 0 else q[::-1], "plumage", cc, smooth=True)
    b.tube([(0, -.165 * k, 0), (0, -.2 * k, -.006)], .007 * k, "clothc", "#d9962a" if gull else "#2b2a2a", n=6, r1=.002)
    for s in (-1, 1):
        ball(b, s * .02 * k, -.145 * k, .008 * k, .004 * k, "glossc", "#0a0808", 6, 4)
    return b.build(name, coll)


# ---------------------------------------------------------------- déchets
def lying(b, r0, r1, l, mat, col, crush=0., seed=0, n=16):
    """Cylindre couché au sol le long de x, un peu écrasé."""
    rng = random.Random(seed)
    dent = [rng.uniform(1 - crush, 1) for _ in range(6)]
    m = 6
    R = max(r0, r1)
    def P(i, a):
        r = (r0 + (r1 - r0) * i / m) * (dent[i % 6] if 0 < i < m else 1)
        return (-l / 2 + l * i / m, r * math.cos(a), max(.001, R * .97 + r * math.sin(a) * (1 - crush * .5) - (R - r) * .6 - crush * R * .45))
    for i in range(m):
        for k in range(n):
            a, e = TAU * k / n, TAU * (k + 1) / n
            b.face([P(i, a), P(i, e), P(i + 1, e), P(i + 1, a)], mat, col(i) if callable(col) else col, smooth=True)
    return [P(0, TAU * k / n) for k in range(n)], [P(m, TAU * k / n) for k in range(n)]


def cup(kind):
    """Gobelet couché : café en carton ou plastique à paille."""
    b = MeshBuf()
    if kind == 0:
        A, B = lying(b, .03, .042, .115, "clothc", lambda i: "#8a5a34" if 1 <= i <= 3 else "#efebe0")
        b.face(A, "clothc", "#efebe0")
        b.face(B[::-1], "clothc", "#2a1c12")
        b.frustum(Frame((.11, .05, 0)), 0, 0, .045, .042, 0, .012, 18, "clothc", "#f4f2ec", smooth=True)      # couvercle
    else:
        A, B = lying(b, .031, .046, .13, "glossc", lambda i: "#c9d2d4" if i > 1 else "#b8c4c0", .1)
        b.face(A, "glossc", "#c9d2d4")
        b.face(B[::-1], "glossc", "#6f7a72")
        b.tube([(.02, .01, .04), (.15, .03, .02)], .0035, "glossc", "#c8242c", n=6)
    return b


def can(seed):
    b = MeshBuf()
    c = ("#b3202a", "#2b5f3a", "#c9ccd0")[seed]
    A, B = lying(b, .032, .032, .12, "alloy" if seed == 2 else "glossc", lambda i: c if 0 < i < 5 else "#b9bdc2", .34 if seed else .1, seed)
    b.face(A, "alloy"); b.face(B[::-1], "alloy")
    return b


def bottle():
    b = MeshBuf()
    c = "#3a1d0c"
    lying(b, .031, .031, .15, "glossc", c)
    A, _ = lying(b, .031, .031, .15, "glossc", c)
    b.face(A, "glossc", c)
    for (x0, r0), (x1, r1) in (((.075, .031), (.11, .014)), ((.11, .014), (.165, .013))):
        for k in range(14):
            a, e = TAU * k / 14, TAU * (k + 1) / 14
            P = lambda x, r, t: (x, r * math.cos(t), .03 + r * math.sin(t))
            b.face([P(x0, r0, a), P(x0, r0, e), P(x1, r1, e), P(x1, r1, a)], "glossc", c, smooth=True)
    for k in range(10):                                                                    # étiquette
        a, e = .4 + 2.3 * k / 10, .4 + 2.3 * (k + 1) / 10
        P = lambda x, t: (x, .0316 * math.cos(t), .03 + .0316 * math.sin(t))
        b.face([P(-.045, a), P(-.045, e), P(.04, e), P(.04, a)], "clothc", "#e8dcb8", smooth=True)
    return b


def sheet(seed, w, h, rumple, col, prints=0, mat="clothc"):
    """Feuille de papier plus ou moins froissée."""
    b, rng, n = MeshBuf(), random.Random(seed), 9
    ph = [(rng.uniform(4, 22) / w * .1, rng.uniform(4, 22) / h * .1, rng.uniform(0, 6), rng.uniform(.3, 1)) for _ in range(5)]
    def P(i, j):
        x, y = w * (i / n - .5), h * (j / n - .5)
        z = sum(q * math.sin(a * x * 10 + c * y * 10 + d) for a, c, d, q in ph) / 3
        return (x * (1 - rumple * .5 * abs(z)), y * (1 - rumple * .5 * abs(z)), .003 + rumple * .5 * min(w, h) * .5 * (z + 1.1) * .5)
    for i in range(n):
        for j in range(n):
            c = prints if prints and j % 2 and 0 < i < n - 1 and 0 < j < n - 1 and i != n // 2 and rng.random() < .85 else col
            b.face([P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)], mat, c, smooth=rumple < .4)
    return b


def crumpled(seed):
    """Boule de papier."""
    b, rng = MeshBuf(), random.Random(seed)
    n, m, c = 11, 7, ("#e9e4d6", "#b89468", "#e9e4d6")[seed % 3]
    R = [[rng.uniform(.68, 1.1) for _ in range(m + 1)] for _ in range(n)]
    def P(i, j):
        r = .038 * (R[i % n][j] if 0 < j < m else .85)
        a, t = TAU * i / n, math.pi * j / m
        return r * math.cos(a) * math.sin(t) * 1.15, r * math.sin(a) * math.sin(t), .032 - r * .85 * math.cos(t)
    for i in range(n):
        for j in range(m):
            q = [P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)]
            b.face(q[1:] if j == 0 else q[:3] if j == m - 1 else q, "clothc", shade(c, rng.uniform(.85, 1.05)))
    return b


def butts():
    """Mégots et capsules éparpillés."""
    b, rng = MeshBuf(), random.Random(9)
    for _ in range(9):
        x, y, a = rng.gauss(0, .22), rng.gauss(0, .09), rng.uniform(0, TAU)
        c, s = math.cos(a), math.sin(a)
        b.tube([(x, y, .004), (x + .02 * c, y + .02 * s, .004)], .0038, "clothc", "#e6e0d2", n=6)
        b.tube([(x + .02 * c, y + .02 * s, .004), (x + .032 * c, y + .032 * s, .004)], .0039, "clothc", "#b8742e", n=6)
    for _ in range(3):
        b.frustum(Frame((rng.gauss(0, .25), rng.gauss(0, .1), 0)), 0, 0, .016, .013, 0, .006, 14, "alloy")
    return b


def beads():
    """Colliers de Mardi gras tombés au sol, ou accrochés ; teinte donnée par la copie."""
    b, rng = MeshBuf(), random.Random(3)
    for k in range(2):
        ph, cx, cy = rng.uniform(0, 6), rng.gauss(0, .05), rng.gauss(0, .05)
        for q in range(64):
            a = TAU * q / 64
            r = .115 + .03 * math.sin(2 * a + ph) + .018 * math.sin(3 * a + 2 * ph)
            ball(b, cx + r * math.cos(a), cy + r * .8 * math.sin(a), .006 + .006 * k, .0062, "ironp", (1, 1, 1), 6, 4)
    return b


def gum():
    """Vieux chewing-gums et taches incrustés dans le trottoir."""
    b, rng = MeshBuf(), random.Random(15)
    for _ in range(26):
        x, y, r = rng.uniform(-1, 1), rng.uniform(-.7, .7), rng.uniform(.008, .02)
        c = rng.choice(("#2b2a29", "#3a3835", "#4a4743"))
        b.face([(x + r * rng.uniform(.75, 1.1) * math.cos(TAU * k / 9), y + r * rng.uniform(.75, 1.1) * math.sin(TAU * k / 9), .0022) for k in range(9)], "clothc", c)
    return b


def dead_leaves(seed, n=60, sx=.6, sy=.13):
    """Feuilles mortes amassées (dans le caniveau, au pied des murs)."""
    b, rng = MeshBuf(), random.Random(200 + seed)
    for _ in range(n):
        x, y, a = max(-1.4 * sx, min(1.4 * sx, rng.gauss(0, sx * .6))), rng.gauss(0, sy), rng.uniform(0, TAU)
        l, w, up = rng.uniform(.018, .042), rng.uniform(.007, .0145), rng.uniform(.003, .012)
        c, s = math.cos(a), math.sin(a)
        z = rng.uniform(.003, .022) * math.exp(-(y / sy) ** 2)
        P = lambda u, v, h: (x + u * c - v * s, y + u * s + v * c, z + h)
        col = shade(rng.choice(("#6b4423", "#8a5a2a", "#4a3018", "#a3762f", "#5c4a26", "#7a6a34")), rng.uniform(.7, 1.2))
        pts = (-1, 0), (-.45, 1), (.25, .85), (1, 0)
        for sg in (-1, 1):
            q = [P(l * u, sg * w * v, up * (abs(u) ** 2 + .8 * v)) for u, v in pts]
            b.face(q if sg < 0 else q[::-1], "clothc", col, smooth=True)
    return b


def overflow():
    """Trop-plein posé sur une poubelle : gobelets, papiers, boîte à pizza ; origine au bord du seau."""
    b, rng = MeshBuf(), random.Random(33)
    b.box(Frame((-.02, .03, .05), (math.cos(.5), math.sin(.5))), -.16, .16, -.16, .16, 0, .035, "clothc", "#b08a5e")
    for k in range(9):
        a, q = k * 2.4, rng.uniform(.02, .2)
        x, y, z = q * math.cos(a), q * math.sin(a), .03 + .1 * (1 - q / .2) + rng.uniform(0, .03)
        F = Frame((x, y, z), (math.cos(a), math.sin(a)))
        if k % 3 == 0:
            b.frustum(F, 0, 0, .03, .042, 0, .11, 16, "clothc", "#efebe0", smooth=True)
            b.frustum(F, 0, 0, .0335, .0385, .03, .075, 16, "clothc", rng.choice(("#8a5a34", "#b3202a", "#2b5f3a")), smooth=True, cap=False)
        else:
            ball(b, x, y, z + .03, rng.uniform(.035, .055), "clothc", rng.choice(("#e9e4d6", "#b89468", "#dfe3e6", "#c9b48c")), 7, 5)
    return b


def meter():
    """Compteur électrique, gaine et coffret sur façade ; origine au bas de la gaine."""
    b = MeshBuf()
    b.tube([(0, -.03, 0), (0, -.03, 3.1)], .02, "alloy", n=8)
    b.box(ID, -.11, .11, -.11, 0, 1.25, 1.62, "alloy")
    F = Frame((0, -.11, 1.5), (1, 0))
    for (r0, y0), (r1, y1) in (((.085, 0), (.085, -.05)), ((.085, -.05), (.06, -.075)), ((.06, -.075), (.001, -.08))):
        for k in range(20):
            a, e = TAU * k / 20, TAU * (k + 1) / 20
            P = lambda r, y, t: (r * math.cos(t), -.11 + y, 1.5 + r * math.sin(t))
            b.face([P(r0, y0, a), P(r0, y0, e), P(r1, y1, e), P(r1, y1, a)], "carglass" if r1 < .08 else "alloy", smooth=True)
    b.box(ID, .16, .4, -.1, 0, 1.2, 1.7, "alloy")
    b.tube([(0, -.03, 1.3), (.2, -.03, 1.25)], .015, "alloy", n=6)
    return b


def mailbox():
    b = MeshBuf()
    b.box(ID, -.16, .16, -.11, 0, 0, .22, "iron")
    b.box(ID, -.175, .175, -.13, 0, .2, .235, "iron")
    b.wall(ID, -.1, .1, .05, .13, "gold", (1, 1, 1), -.112)
    return b


def house_number(n):
    """Numéro de rue en chiffres de laiton sur plaque émaillée."""
    from signs import oval, write
    b = MeshBuf()
    oval(b, ID, .13, .085, 0, -.012, "#f0ece0")
    oval(b, ID, .12, .075, 0, -.014, "#15233f")
    write(b, ID, str(n), "serif", 0, -.032, .07, -.016, "#f0ece0", fit=.19)
    return b


def pole():
    """Poteau électrique en bois : traverse, isolateurs, transformateur."""
    b = MeshBuf()
    b.frustum(ID, 0, 0, .16, .11, 0, 10.2, 14, "bark", smooth=True)
    for z in (9.6, 8.9):
        b.box(ID, -1.1, 1.1, -.14, -.04, z - .06, z + .06, "planks")
        for x in (-1., -.45, .45, 1.):
            b.frustum(Frame((x, -.09, z + .06)), 0, 0, .03, .045, 0, .1, 10, "glossc", "#6a7f86", smooth=True)
    b.frustum(Frame((0, .34, 7.4)), 0, 0, .22, .22, 0, .85, 18, "alloy", smooth=True)
    b.frustum(Frame((0, .34, 8.25)), 0, 0, .225, .1, 0, .07, 18, "alloy", smooth=True)
    for x in (-.1, .1):
        b.tube([(x, .34, 8.3), (x * 3, .1, 8.8), (x * 4.5, -.09, 8.95)], .009, "rubber", n=5)
    b.tube([(.17, 0, 0), (.14, 0, 7.3)], .02, "alloy", n=6)
    return b



# ---------------------------------------------------------------- végétation spontanée (murs, corniches, toits)
def frond(b, rng, x, y, z, az, L, el, droop, w, n=12, mat="fern", lobed=True):
    """Fronde de fougère : rachis arqué, pinnules en lobes de part et d'autre. az : cap, el : site de départ (rad)."""
    ca, sa = math.cos(az), math.sin(az)
    pts = []
    for k in range(n + 1):
        t = k / n
        r = L * t * math.cos(el * (1 - .6 * t))
        h = L * (t * math.sin(el) - droop * t * t)
        pts.append((x + r * ca, y + r * sa, z + h))
    for k in range(n):
        (x0, y0, z0), (x1, y1, z1) = pts[k], pts[k + 1]
        t = (k + .5) / n
        ww = w * math.sin(math.pi * min(1., .12 + .88 * (1 - t) ** .8 if t > .3 else .25 + t * 2.2)) * (1. if lobed else .6)
        for sg in (-1, 1):
            ox, oy = -sa * sg * ww, ca * sg * ww
            tip = ((x0 + x1) / 2 + ox + ca * ww * .7, (y0 + y1) / 2 + oy + sa * ww * .7, (z0 + z1) / 2 - ww * .3)
            b.face([(x0, y0, z0), tip, (x1, y1, z1)] if sg > 0 else [(x0, y0, z0), (x1, y1, z1), tip], mat)


def resurrection_fern(seed, n=44, span=.22):
    """Fougère résurrection : tapis de petites frondes dressées le long d'un rhizome rampant (origine au pied, étalé en x)."""
    rng, b = random.Random(500 + seed), MeshBuf()
    for _ in range(n):
        x, y = rng.uniform(-span, span), rng.gauss(0, span * .13)
        frond(b, rng, x, y, .004, rng.uniform(0, TAU), rng.uniform(.05, .12), rng.uniform(.5, 1.25), rng.uniform(.1, .5), rng.uniform(.009, .014), 8)
    b.tube([(-span * 1.05, 0, .003), (0, .004, .006), (span * 1.05, -.004, .003)], .0025, "bark", n=4)
    return b


def small_fern(seed, fronds=11):
    """Petite fougère touffue de fissure ou de gouttière : frondes arquées de 15 à 28 cm."""
    rng, b = random.Random(520 + seed), MeshBuf()
    for k in range(fronds):
        frond(b, rng, rng.gauss(0, .012), rng.gauss(0, .012), .01, k * 2.399 + rng.uniform(-.3, .3), rng.uniform(.14, .28), rng.uniform(.65, 1.2),
              rng.uniform(.3, .75), rng.uniform(.02, .03), 13)
    return b


def weed_tuft(seed, n=34):
    """Touffe d'herbes folles dans un joint : lames arquées de 8 à 22 cm."""
    rng, b = random.Random(540 + seed), MeshBuf()
    for _ in range(n):
        a, h = rng.uniform(0, TAU), rng.uniform(.07, .22)
        x, y = rng.gauss(0, .014), rng.gauss(0, .014)
        d, w = rng.uniform(.02, .09) * h / .15, .0032
        ca, sa = math.cos(a), math.sin(a)
        P = [(x + ca * d * t * t, y + sa * d * t * t, .004 + h * t) for t in (0, .35, .7, 1)]
        for i in range(3):
            ww = w * (1 - i / 3.4)
            b.face([(P[i][0] - sa * ww, P[i][1] + ca * ww, P[i][2]), (P[i][0] + sa * ww, P[i][1] - ca * ww, P[i][2]),
                    (P[i + 1][0] + sa * ww * .6, P[i + 1][1] - ca * ww * .6, P[i + 1][2]), (P[i + 1][0] - sa * ww * .6, P[i + 1][1] + ca * ww * .6, P[i + 1][2])], "blade")
    return b


def moss_cushion(seed, n=9):
    """Coussinets de mousse sur un rebord : petits dômes serrés, de 1 à 4 cm."""
    import vegetal_mur
    vegetal_mur.ensure()
    rng, b = random.Random(560 + seed), MeshBuf()
    for _ in range(n):
        r = rng.uniform(.012, .034)
        ball(b, rng.gauss(0, .045), rng.gauss(0, .025), 0, r, "moss", shade(rng.choice(("#46602a", "#58712f", "#3a5424", "#6d7f3a", "#7a8a45")), rng.uniform(.8, 1.15)), 8, 4)
    return b


def ivy_leaf(b, x, d, z, size, a, tilt, mat, col, shape="ovate", smooth=False):
    """Feuille plaquée contre un mur (plan x-z ; d < 0 en avant du mur) : a : rotation dans le plan, tilt : pointe décollée du mur."""
    ca, sa = math.cos(a), math.sin(a)
    if shape == "ivy":                       # feuille lobée à trois pointes
        poly = [(-.5, 0), (-.28, .34), (.0, .3), (.12, .55), (.4, .2), (.62, 0), (.4, -.2), (.12, -.55), (0, -.3), (-.28, -.34)]
    else:                                    # ovale cordé du figuier rampant
        poly = [(-.42, 0), (-.2, .3), (.3, .27), (.55, 0), (.3, -.27), (-.2, -.3)]
    b.face([(x + size * (u * ca - v * sa), d - tilt * size * max(0., u + .5), z + size * (u * sa + v * ca)) for u, v in poly], mat, col, smooth=smooth)


def wall_plant(seed, kind, hang=False):
    """Plante couvrante plaquée contre un mur, pour un module de 2,4 m de large : figuier rampant (kind 0) ou lierre (kind 1).
    Pousse depuis le sol sur 3 m (le haut est effiloché) ; hang : retombe depuis le sommet sur 2,2 m. Origine au pied (ou au sommet)."""
    import vegetal_mur
    vegetal_mur.ensure()
    rng, b = random.Random(600 + seed + 40 * kind + 7 * hang), MeshBuf()
    H = 2.2 if hang else 3.2
    mat = "figuier" if kind == 0 else "lierre"
    size = (.026, .042) if kind == 0 else (.045, .075)
    pal = (("#5c8a2e", "#4a7a28", "#6f9a36", "#3d6a22", "#86a842", "#9ab84c") if kind == 0 else ("#2f4f22", "#27441d", "#3a5c2a", "#1f3a18", "#456a30"))
    sgn = -1. if hang else 1.
    tips = []
    for _ in range(18 if kind == 0 else 11):
        x, z, a = rng.gauss(0, .55), 0., (-math.pi / 2 if hang else math.pi / 2) + rng.gauss(0, .3)
        P = [(x, -.012, 0.)]
        for _k in range(rng.randint(10, 22)):
            a += rng.gauss(0, .3) + ((-math.pi / 2 if hang else math.pi / 2) - a) * .1
            x, z = x + .17 * math.cos(a), z + .17 * math.sin(a)
            if abs(z) > H or abs(x) > 1.2:
                break
            P.append((x, -.012 - rng.uniform(0, .01), z))
        if len(P) > 2:
            b.tube(P, .006 if kind == 0 else .009, "bark", n=3, r1=.002)
            tips += P[1:]
    for _ in range(int((8000 if kind == 0 else 2800) * (H / 3.2))):
        x0, _y, z0 = rng.choice(tips)
        x, z = x0 + rng.gauss(0, .12), z0 + rng.gauss(0, .12)
        if abs(x) > 1.25 or (z * sgn) < -.05 or abs(z) > H:
            continue
        dd = -.012 - .05 * rng.random() ** 1.5
        c = shade(rng.choice(pal), rng.uniform(.65, 1.2) * (1 - .35 * (abs(z) / H) ** 2))
        ivy_leaf(b, x, dd, z + .0, rng.uniform(*size), rng.uniform(0, TAU), rng.uniform(.0, .9) if kind else rng.uniform(.0, .55), mat, c, "ivy" if kind else "ovate")
    return b

WIRES = [(x, z) for z in (9.06, 9.76) for x in (-1., -.45, .45, 1.)] + [(.13, 6.7), (.13, 6.4)]

BUILD = {"gobelet0": lambda: cup(0), "gobelet1": lambda: cup(1), "canette0": lambda: can(0), "canette1": lambda: can(1), "canette2": lambda: can(2), "bouteille": bottle,
         "papier0": lambda: sheet(1, .1, .14, .5, "#efebe0"), "papier1": lambda: sheet(2, .21, .29, .16, "#ece7da", "#a9a59a"), "serviette": lambda: sheet(3, .13, .13, .7, "#f4f2ec"),
         "journal": lambda: sheet(4, .56, .38, .1, "#d9d4c6", "#8f8c84"), "sachet": lambda: sheet(5, .12, .17, .6, "#c9402a", "#e8c22e", "glossc"), "boulette0": lambda: crumpled(0), "boulette1": lambda: crumpled(1),
         "megots": butts, "perles": beads, "gommes": gum, "feuilles0": lambda: dead_leaves(0), "feuilles1": lambda: dead_leaves(1, 95, .8, .1), "feuilles2": lambda: dead_leaves(2, 34, .55, .3),
         "trop_plein": overflow, "compteur": meter, "boite_lettres": mailbox, "poteau": pole,
         "fougere_resu0": lambda: resurrection_fern(0), "fougere_resu1": lambda: resurrection_fern(1, 28, .15), "fougere_petite0": lambda: small_fern(0), "fougere_petite1": lambda: small_fern(1, 8),
         "herbe_fente0": lambda: weed_tuft(0), "herbe_fente1": lambda: weed_tuft(1, 20), "mousse_coussin": lambda: moss_cushion(0),
         "figuier0": lambda: wall_plant(0, 0), "figuier1": lambda: wall_plant(1, 0), "figuier2": lambda: wall_plant(2, 0),
         "lierre_mur0": lambda: wall_plant(0, 1), "lierre_mur1": lambda: wall_plant(1, 1),
         "figuier_haut0": lambda: wall_plant(0, 0, True), "figuier_haut1": lambda: wall_plant(1, 0, True),
         "lierre_haut0": lambda: wall_plant(0, 1, True), "lierre_haut1": lambda: wall_plant(1, 1, True)}
LITTER = ("gobelet0", "gobelet0", "gobelet1", "gobelet1", "canette0", "canette1", "canette2", "bouteille", "papier0", "papier0", "papier1", "serviette", "serviette", "journal", "sachet", "boulette0", "boulette1")
BIRDS = {"pigeon0": ("debout",), "pigeon1": ("picore",), "pigeon2": ("marche",)}


def modules_for(used):
    out = {k: f() for k, f in BUILD.items() if k in used}
    out.update({k: house_number(int(k.split(":")[1])) for k in used if k.startswith("numero:")})
    return out


def birds_for(used, coll):
    out = {k: bird(k, coll, *a) for k, a in BIRDS.items() if k in used}
    for k, up, gull in (("vol0", True, False), ("vol1", False, False), ("mouette0", True, True), ("mouette1", False, True)):
        if k in used:
            out[k] = flying(k, coll, up, gull)
    low = {}
    for k, ob in list(out.items()):
        if k in BIRDS:                                                                     # version légère pour l'écran
            o = bpy.data.objects.new("x", ob.data.copy())
            coll.objects.link(o)
            o.modifiers.new("d", "DECIMATE").ratio = .07
            low[k] = bpy.data.objects.new(k + "_leger", bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())))
            bpy.data.objects.remove(o)
            coll.objects.link(low[k])
    return out, low
