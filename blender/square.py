"""Jackson Square : jardin, grille, fontaine et statue équestre d'Andrew Jackson (d'après photographies)."""
import math
import random

import bpy
import numpy as np

from details import TAU
from meshbuf import Frame, shade
from statue import SCAN, scanned_statue

GRANITE, ROCK = "#76746f", "#a3947a"


class Scaled(Frame):
    """Repère réduit ou agrandi d'un bloc."""

    def __init__(self, F, k):
        super().__init__(F.o, F.u)
        self.k = k

    def p(self, s, d, z):
        return super().p(s * self.k, d * self.k, z * self.k)

    def at(self, s, d=0, z=0, turn=0):
        return Scaled(super().at(s, d, z, turn), self.k)


def lathe(b, F, s, d, prof, mat, col=(1, 1, 1), n=32):
    """Solide de révolution : prof = [(rayon, hauteur), ...]."""
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        b.frustum(F, s, d, max(r0, .002), max(r1, .002), z0, z1, n, mat, col, smooth=True, cap=False)


# relevé sur la photo : (x vers l'avant, hauteur) en mètres, y = côté gauche du cheval
def statue(coll):
    """Cheval cabré et cavalier saluant, volumes fondus par remaillage."""
    # les masses (corps, membres) sont fondues plus fort que les détails (crinière, habit, harnais)
    groups = {"masses": ([], [], 34), "details": ([], [], 3)}
    nu, nv = 20, 12
    th, ph = np.meshgrid(np.linspace(0, TAU, nu, endpoint=False), np.linspace(0, math.pi, nv))
    unit = np.stack([np.sin(ph) * np.cos(th), np.sin(ph) * np.sin(th), np.cos(ph)], -1).reshape(-1, 3)

    def grid(pts, rows, cols, r):
        """Ajoute une surface fermée en anneaux."""
        V, T, _ = groups["masses" if r >= .08 else "details"]
        n0 = sum(map(len, V))
        i, j = np.meshgrid(np.arange(rows - 1), np.arange(cols), indexing="ij")
        a, b_ = i * cols + j, i * cols + (j + 1) % cols
        V.append(pts)
        T.append(np.stack([a, a + cols, b_ + cols, b_], -1).reshape(-1, 4) + n0)

    def ball(c, r, sc=(1, 1, 1), rot=0.):
        p = unit * r * np.array(sc)
        k, q = math.cos(rot), math.sin(rot)
        grid(np.stack([p[:, 0] * k + p[:, 2] * q, p[:, 1], p[:, 2] * k - p[:, 0] * q], 1) + np.array(c), nv, nu, r)

    def limb(*pts):
        """Membre : suite de points (x, y, z, rayon) reliés par une courbe lisse."""
        P = np.array(pts, float)
        Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
        out = []
        for k in range(1, len(P)):                          # Catmull-Rom
            for t in np.linspace(0, 1, 6, endpoint=False):
                a, b_, c, d = Q[k - 1:k + 3]
                out.append(.5 * (2 * b_ + (c - a) * t + (2 * a - 5 * b_ + 4 * c - d) * t ** 2 + (3 * b_ - a - 3 * c + d) * t ** 3))
        C = np.array(out + [P[-1]])
        C[:, 3] = np.clip(C[:, 3], P[:, 3].min(), P[:, 3].max())
        d = np.gradient(C[:, :3], axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None] + 1e-9
        ref = np.where(np.abs(d[:, 1:2]) < .85, np.array([[0, 1., 0]]), np.array([[1., 0, 0]]))
        u = np.cross(d, ref); u /= np.linalg.norm(u, axis=1)[:, None]
        w = np.cross(d, u)
        a = np.linspace(0, TAU, 20, endpoint=False)
        # extrémités arrondies
        cap = [(-.95, .31), (-.7, .71), (-.35, .94)]
        rows = [(C[0, :3] + d[0] * e * C[0, 3], u[0], w[0], C[0, 3] * f) for e, f in cap]
        rows += [(c[:3], x, y, c[3]) for c, x, y in zip(C, u, w)]
        rows += [(C[-1, :3] - d[-1] * e * C[-1, 3], u[-1], w[-1], C[-1, 3] * f) for e, f in cap[::-1]]
        rows = [(rows[0][0], u[0], w[0], 1e-4)] + rows + [(rows[-1][0], u[-1], w[-1], 1e-4)]
        grid(np.concatenate([o + r * (np.cos(a)[:, None] * x + np.sin(a)[:, None] * y) for o, x, y, r in rows]), len(rows), 20, P[:, 3].max())

    # -- cheval : corps
    limb((-.46, 0, 1.45, .47), (-.1, 0, 1.5, .45), (.3, 0, 1.62, .44), (.72, 0, 1.85, .44), (1.02, 0, 2.08, .42))
    ball((-.55, .17, 1.45), .37); ball((-.55, -.17, 1.45), .37)
    ball((1.15, .16, 2.0), .29); ball((1.15, -.16, 2.0), .29)
    limb((1.02, 0, 2.25, .37), (1.0, 0, 2.62, .3), (1.0, 0, 2.95, .24), (1.06, 0, 3.22, .19))
    # tête : chanfrein, ganache, naseaux, oreilles
    limb((1.1, 0, 3.33, .165), (1.34, 0, 3.2, .145), (1.55, 0, 3.08, .105), (1.7, 0, 3.02, .098))
    limb((1.16, .05, 3.17, .13), (1.34, .04, 3.08, .1), (1.6, 0, 2.97, .06)); ball((1.18, -.05, 3.17), .13)
    ball((1.76, .045, 3.04), .045); ball((1.76, -.045, 3.04), .045)
    for y in (-.085, .085):
        limb((1.03, y, 3.44, .05), (1.01, y * 1.15, 3.55, .035), (1.02, y * 1.1, 3.64, .008))
    # crinière
    for k in range(13):
        t = k / 12
        x, z = .78 + .2 * t ** 2 - .05 * math.sin(t * 3), 2.45 + 1.0 * t
        limb((x + .06, .03 * math.sin(k * 2.1), z, .07), (x - .04, .05 + .03 * math.sin(k), z - .09, .05), (x - .06, .12, z - .2, .02))
    for q in range(3):                                               # mèches couchées sur l'encolure
        for k in range(9):
            t = k / 8
            x, z, y = .83 + .2 * t, 2.55 + .85 * t, .27 - .09 * t
            w = .04 * math.sin(k * 2.3 + q)
            for sy in (-1, 1):
                limb((x - .02, sy * .06, z + .05, .035), (x + .05 + q * .05, sy * (y * .85), z - .03 + w, .035), (x + .08 + q * .07, sy * (y + .015), z - .16 + w, .026), (x + .06 + q * .09, sy * (y + .01), z - .3, .006))
    for sy in (-1, 1):                                                # yeux, joues, muscles du poitrail et de la croupe
        ball((1.27, sy * .125, 3.3), .034); ball((1.22, sy * .085, 3.15), .115)
        limb((1.0, sy * .3, 2.3, .12), (1.22, sy * .3, 2.05, .13), (1.3, sy * .24, 1.85, .12))
        limb((-.75, sy * .27, 1.6, .18), (-.6, sy * .36, 1.3, .19), (-.4, sy * .33, 1.02, .16))
    limb((1.12, 0, 3.5, .05), (1.24, .02, 3.42, .035), (1.32, .03, 3.3, .015))
    # antérieurs repliés
    limb((1.3, .2, 1.95, .2), (1.62, .22, 1.87, .155), (2.08, .22, 1.78, .1), (2.14, .22, 1.7, .088), (2.3, .22, 1.46, .058), (2.36, .22, 1.34, .068), (2.4, .22, 1.22, .058))
    limb((2.4, .22, 1.2, .07), (2.46, .22, 1.1, .085))
    limb((1.28, -.2, 1.78, .2), (1.58, -.22, 1.62, .15), (1.96, -.22, 1.52, .1), (2.02, -.22, 1.44, .088), (2.1, -.22, 1.14, .058), (2.1, -.22, 1.0, .068), (2.06, -.22, .93, .058))
    limb((2.06, -.22, .92, .07), (2.0, -.22, .82, .085))
    # postérieurs très fléchis, sabots à l'avant sous le corps
    for y, o in ((.23, 0.), (-.23, -.1)):
        limb((-.52 + o, y, 1.3, .37), (-.3 + o, y * 1.05, .98, .28), (-.16 + o, y, .78, .2), (-.3 + o, y, .6, .13), (-.5 + o, y, .44, .105),
             (-.38 + o, y, .34, .088), (.06 + o, y, .2, .066), (.2 + o, y, .15, .078), (.32 + o, y, .1, .07))
        limb((.32 + o, y, .1, .08), (.44 + o, y, .05, .1))
    # queue déployée, en mèches ondulées
    for k in range(22):
        a, u = k * 2.4, math.sqrt((k + .5) / 22)
        y, o, l = .15 * u * math.cos(a), .17 * u * math.sin(a), .85 + .3 * ((k * 7) % 11) / 10
        w = .035 * math.sin(k * 1.7)
        limb((-.86, y * .3, 1.62, .06), (-1.1, y * .7, 1.79 + o * .4, .055), (-1.34, y, 1.72 + o * .8 + w, .05), (-1.52, y * 1.2, 1.42 + o + w, .045),
             (-1.6 - .1 * l, y * 1.3, 1.1 + o - w, .036), (-1.68 - .16 * l, y * 1.3, .86 + o * 1.1 + w, .026), (-1.78 - .24 * l, y * 1.2, .62 + o * 1.5, .007))
    # -- harnachement
    ball((.28, 0, 1.98), .5, (1.05, .98, .42), -.32)
    limb((.62, .42, 1.95, .1), (.52, .5, 2.12, .1)); limb((.62, -.42, 1.95, .1), (.52, -.5, 2.12, .1))      # fontes
    # -- cavalier
    limb((.14, 0, 2.22, .24), (.13, 0, 2.42, .2), (.17, 0, 2.66, .225), (.2, 0, 2.88, .23), (.17, 0, 3.02, .17))
    limb((.17, .1, 3.0, .12), (.15, .27, 2.97, .115)); limb((.2, -.1, 3.0, .12), (.26, -.27, 3.0, .115))
    ball((.14, .31, 3.01), .12, (1.1, 1, .55)); ball((.27, -.31, 3.04), .12, (1.1, 1, .55))                     # épaulettes
    limb((.14, 0, 3.08, .11), (.11, 0, 3.22, .085), (.07, 0, 3.32, .085))
    ball((.03, 0, 3.46), .135, (1, .88, 1.15)); ball((.09, 0, 3.4), .1)
    limb((.15, 0, 3.47, .035), (.19, 0, 3.42, .026)); limb((.12, 0, 3.35, .05), (.16, 0, 3.34, .035))           # nez, menton
    for k in range(9):                                                                                          # chevelure
        a = .5 + k * .3
        ball((.03 + .13 * math.cos(a), .05 * math.sin(k * 2.3), 3.5 + .14 * math.sin(a)), .052)
    # bras droit levé, bicorne à la main
    limb((.28, -.31, 2.97, .1), (.42, -.4, 2.84, .088), (.5, -.43, 2.9, .075), (.6, -.44, 3.18, .058), (.63, -.43, 3.34, .05)); ball((.64, -.43, 3.4), .062)
    for k in range(19):
        t = k / 18 * 2 - 1
        x, z = .37 - .26 * t + .05 * t * t, 3.66 + .27 * t + .05 * t * t
        ball((x, -.43, z), .03 + .19 * (1 - t * t), (1., .24, 1.))
        ball((x - .03, -.43, z - .03), .025 + .08 * (1 - t * t), (1., .95, 1.))
    # bras gauche, rênes
    limb((.13, .32, 2.95, .1), (.0, .4, 2.72, .085), (.04, .4, 2.58, .075), (.28, .3, 2.5, .058), (.46, .18, 2.5, .05)); ball((.5, .15, 2.5), .06)
    for y in (-1, 1):
        limb((1.62, .09 * y, 2.98, .012), (1.3, .2 * y, 2.72, .012), (.9, .22 * y, 2.5, .012), (.52, .13, 2.49, .012))
    # jambes : cuisse à l'horizontale, botte, étrier
    for y in (-1, 1):
        limb((.22, .2 * y, 2.16, .2), (.5, .4 * y, 2.1, .165), (.76, .49 * y, 2.0, .12), (.8, .5 * y, 1.86, .115), (.9, .5 * y, 1.58, .095),
             (.98, .5 * y, 1.34, .068), (1.0, .5 * y, 1.27, .07), (1.14, .51 * y, 1.2, .06), (1.3, .52 * y, 1.19, .045))
        limb((1.12, .51 * y, 1.1, .022), (1.04, .62 * y, 1.22, .016), (.86, .52 * y, 1.75, .014))
    # habit : collet, revers, boutons, ceinture, plis des manches, revers de bottes
    for k in range(14):
        t = TAU * k / 14
        ball((.13 + .115 * math.cos(t), .12 * math.sin(t), 3.17 + .02 * math.cos(t)), .035)
        ball((.13 + .215 * math.cos(t), .205 * math.sin(t), 2.38), .032)
    for y in (-.07, .07):
        for k in range(6):
            ball((.4 + .02 * math.sin(k), y, 2.55 + .075 * k), .02)
    for y, x in ((.31, .14), (-.31, .27)):
        for k in range(9):
            t = TAU * k / 9
            limb((x + .12 * math.cos(t), y + .11 * math.sin(t), 2.99, .014), (x + .135 * math.cos(t), y + .13 * math.sin(t), 2.87, .009))
    for y in (-1, 1):
        for k in range(10):
            t = TAU * k / 10
            ball((.81 + .12 * math.cos(t), .5 * y + .115 * math.sin(t), 1.8 + .03 * math.cos(t)), .027)
    # basques de l'habit, sabre
    limb((-.02, .12, 2.25, .15), (-.18, .22, 2.02, .12), (-.25, .33, 1.82, .05)); limb((-.02, -.12, 2.25, .15), (-.18, -.22, 2.02, .12), (-.25, -.33, 1.82, .05))
    limb((.52, .5, 2.4, .035), (.46, .53, 2.2, .032), (.34, .58, 1.6, .03), (.2, .58, .95, .028))
    limb((.6, .5, 2.34, .03), (.42, .5, 2.42, .03))
    obs = []
    for name, (V, T, it) in groups.items():
        me = bpy.data.meshes.new("statue_" + name)
        me.from_pydata(np.concatenate(V).tolist(), [], np.concatenate(T).tolist())
        ob = bpy.data.objects.new("statue_" + name, me)
        coll.objects.link(ob)
        me.materials.append(bpy.data.materials["bronze"])
        r = ob.modifiers.new("r", "REMESH")
        r.mode, r.voxel_size, r.use_smooth_shade = "VOXEL", .011, True
        s = ob.modifiers.new("s", "SMOOTH")
        s.factor, s.iterations = .5, it
        obs.append(ob)
    return obs


PED = 4.2                                            # hauteur du dé de granit, relevée sur la photo


def stones(b, G, rng, n, ext, z0, mound):
    """Moellons arrondis jetés en lit : chacun est une boule bosselée et aplatie."""
    nu, nv = 11, 7
    for _ in range(n):
        x, y = rng.uniform(-1, 1), rng.uniform(-1, 1)
        r = rng.uniform(.07, .155)
        rx, ry, rz = r * rng.uniform(.9, 1.35), r * rng.uniform(.8, 1.1), r * rng.uniform(.6, .85)
        x, y = x * (ext[0] - rx), y * (ext[1] - ry)
        z = z0 + mound * (1 - (x / ext[0]) ** 2) * (1 - .7 * (y / ext[1]) ** 2) + rng.uniform(-.02, .03)
        turn, ph = rng.uniform(0, 6), [rng.uniform(0, 6) for _ in range(4)]
        col = shade(ROCK, rng.uniform(.75, 1.4))
        ct, st = math.cos(turn), math.sin(turn)
        P = []
        for i in range(nv):
            f = math.pi * i / (nv - 1)
            for k in range(nu):
                t = TAU * k / nu
                q = 1 + .12 * math.sin(2 * t + ph[0]) * math.sin(f) + .09 * math.sin(3 * t + ph[1] + 2 * f) + .08 * math.sin(4 * f + ph[2])
                u, v = rx * q * math.sin(f) * math.cos(t), ry * q * math.sin(f) * math.sin(t)
                P.append(G.p(x + u * ct - v * st, y + u * st + v * ct, z + rz * q * math.cos(f)))
        for i in range(nv - 1):
            for k in range(nu):
                m = (k + 1) % nu
                b.face([P[i * nu + k], P[(i + 1) * nu + k], P[(i + 1) * nu + m], P[i * nu + m]], "rock", col, smooth=True)


def pedestal(b, G, coll, rng):
    """Dé de granit en grands blocs appareillés, coiffé d'un lit de moellons."""
    for a, e, z0, z1 in ((3.3, 2.25, 0, .28), (2.95, 1.9, .28, .52)):
        b.box(G, -a, a, -e, e, z0, z1, "stone_smooth", "#77756f")
    J = .012                                              # joints creux entre blocs
    for hw, hd, levels in ((2.48, 1.43, (.52, 1.45, 2.4, 3.34)), (2.25, 1.22, (3.34, PED))):
        b.box(G, -hw + .03, hw - .03, -hd + .03, hd - .03, levels[0], levels[-1] - .01, "stone_smooth", "#3d3c3a")
        for c, (z0, z1) in enumerate(zip(levels, levels[1:])):
            cuts = (-1, -.36, .34, 1) if c % 2 else (-1, -.62, 0., .64, 1)
            if hw < 2.3:
                cuts = (-1, .33, 1)
            for x0, x1 in zip(cuts, cuts[1:]):
                b.box(G, x0 * hw + J, x1 * hw - J, -hd, hd, z0 + J, z1 - J, "stone_smooth", shade(GRANITE, rng.uniform(.88, 1.08)))
    stones(b, G, rng, 520, (2.14, 1.12), PED + .03, .16)


def fountain(b, G, x, y):
    """Bassin de pierre mouluré et fontaine de fonte à trois vasques."""
    F = Scaled(G.at(x, y), .885)
    lathe(b, F, 0, 0, [(3.0, 0), (3.02, .05), (2.98, .1), (2.9, .13), (2.88, .17), (2.78, .22), (2.7, .3), (2.655, .4), (2.64, .48), (2.66, .52), (2.76, .55), (2.79, .6), (2.8, .72), (2.77, .77),
                       (2.7, .79), (2.4, .79), (2.33, .77), (2.3, .72), (2.28, .1)], "stone_smooth", "#c0ab98", 96)
    for k in range(12):                                                  # joints entre les blocs de la margelle
        a = TAU * (k + .5) / 12
        H = F.at(0, 0, 0, a)
        b.box(H, 2.31, 2.803, -.004, .004, .6, .793, "stone_smooth", "#6d6257")
    n = 64
    b.face([F.p(2.3 * math.cos(TAU * k / n), 2.3 * math.sin(TAU * k / n), .56) for k in range(n)], "pool")
    b.box(F, -.33, .33, -.33, .33, .2, .66, "rock", "#7b5a3c")
    b.box(F, -.29, .29, -.29, .29, .66, 1.0, "rock", "#6f6858")
    F = Scaled(G.at(x, y, .07), .885)
    lathe(b, F, 0, 0, [(.27, .9), (.25, .96), (.13, 1.03), (.09, 1.1), (.15, 1.19), (.165, 1.28), (.1, 1.37), (.065, 1.47), (.1, 1.56), (.07, 1.64), (.17, 1.72),
                       (.36, 1.79), (.45, 1.85), (.46, 1.87), (.43, 1.87), (.2, 1.82), (.05, 1.81)], "cast", n=40)
    lathe(b, F, 0, 0, [(.05, 1.81), (.09, 1.9), (.045, 1.98), (.08, 2.08), (.045, 2.2), (.06, 2.36), (.1, 2.44), (.22, 2.53), (.29, 2.59), (.295, 2.61), (.27, 2.6), (.04, 2.57)], "cast", n=32)
    lathe(b, F, 0, 0, [(.04, 2.57), (.06, 2.66), (.03, 2.76), (.05, 2.86), (.05, 2.93), (.13, 2.98), (.19, 3.02), (.195, 3.04), (.04, 3.01), (.055, 3.1), (.035, 3.18), (.012, 3.28)], "cast", n=24)
    for r, z, m in ((.445, 1.86, 22), (.285, 2.6, 16), (.185, 3.03, 12)):                # festons et eau des vasques
        for k in range(m):
            a = TAU * k / m
            b.frustum(F, r * math.cos(a), r * math.sin(a), .03, .02, z - .06, z + .02, 6, "cast")
        b.face([F.p((r - .03) * math.cos(TAU * k / 32), (r - .03) * math.sin(TAU * k / 32), z) for k in range(32)], "pool")
    rng = random.Random(4)
    for r0, z0, z1, m in ((.46, 1.86, .56, 22), (.295, 2.6, 1.86, 16), (.19, 3.03, 2.6, 10)):   # filets d'eau
        for k in range(m):
            a, v = TAU * k / m + rng.uniform(-.08, .08), rng.uniform(.08, .25)
            T = math.sqrt((z0 - z1) / 4.9)
            for q in range(7):
                t = T * (q + rng.random()) / 7
                r, z, h = r0 + v * t, z0 - 4.9 * t * t, .012 + .035 * t
                b.frustum(F, r * math.cos(a), r * math.sin(a), .006, .004, z - h, z + h, 5, "spray", smooth=True)
    for q in range(26):
        z = 3.28 + .4 * rng.random()
        b.frustum(F, rng.gauss(0, .018), rng.gauss(0, .018), .009, .005, z, z + .04, 5, "spray", smooth=True)


def round_bed(b, G, inst, rng):
    """Massif circulaire au pied du socle : buis taillés, rosiers, grille basse et ruban de fleurs blanches."""
    n = 96
    for k in range(n):
        a, e = TAU * k / n, TAU * (k + 1) / n
        P = lambda r, t, z: G.p(r * math.cos(t), r * math.sin(t), z)
        b.face([P(2.2, a, .12), P(9.4, a, .12), P(9.4, e, .12), P(2.2, e, .12)], "bark", shade("#4a3524", .6))
        for r0, r1, z0, z1 in ((9.6, 9.6, .0, .2), (9.6, 9.4, .2, .2), (9.4, 9.4, .2, .1)):
            b.face([P(r0, a, z0), P(r0, e, z0), P(r1, e, z1), P(r1, a, z1)], "curb")
    def ring_of(mod, r, step, z=.12, scale=1., width=1.):
        m = max(6, round(TAU * r / step))
        for k in range(m):
            a = TAU * (k + .5) / m
            inst.add(mod if isinstance(mod, str) else mod[k * 7 % 5 % len(mod)], G.p(r * math.cos(a), r * math.sin(a), z), G.angle + a + math.pi / 2, (TAU * r / m / step * 1.04 * step, width, scale))
    for r, sc in ((4.1, 1.75), (4.75, 1.7), (5.35, 1.6)):                # buis en coussin
        ring_of(("hedge", "hedge1", "hedge2"), r, 1., scale=sc, width=1.3)
    m = 34
    for k in range(m):
        a = TAU * k / m
        inst.add("rosebush", G.p(6.7 * math.cos(a), 6.7 * math.sin(a), .1), rng.uniform(0, 6), rng.uniform(.85, 1.2))
    ring_of("low_fence", 7.75, 1.)
    for r in (8.25, 8.95):
        ring_of("flowerbed", r, 1., width=1.)


def flagpole(b, F):
    """Mât de vingt mètres et drapeau, côté fleuve."""
    from modules import stars_stripes
    b.frustum(F, 0, 0, .5, .5, 0, .35, 24, "stone_smooth", GRANITE)
    b.frustum(F, 0, 0, .12, .055, .35, 20, 16, "cast", smooth=True)
    lathe(b, F, 0, 0, [(.02, 19.98), (.1, 20.03), (.14, 20.12), (.1, 20.22), (.02, 20.26)], "gold", n=16)
    nu, nv, W, H = 60, 39, 3.4, 2.1
    P = []
    for i in range(nu + 1):
        u = i / nu
        for j in range(nv + 1):
            v = j / nv
            w = .28 * u ** .7
            P.append(F.p(-.08 - W * u * .72, w * math.sin(u * 8 + v * 1.6) + .05 * math.sin(v * 7 + u * 3), 19.6 - H * v - .95 * u ** 1.5 - .1 * math.sin(u * 6 + 1) * u))
    for i in range(nu):
        for j in range(nv):
            b.face([P[(i + a) * (nv + 1) + j + c] for a, c in ((0, 0), (1, 0), (1, 1), (0, 1))], "clothc", stars_stripes((i + .5) / nu, (j + .5) / nv), smooth=True)


def jackson_square(b, F, lm, inst, coll):
    w, D = lm["width"] / 2, lm["depth"]
    rng = random.Random(7)
    S = F.at(0, 0, .16)
    cy = D / 2
    b.flat(F, -w, w, 0, D, .17, "flagstone")
    b.flat(F, -w - 12.2, w + 12.2, -2.4, D + 12.0, .155, "flagstone")      # rues piétonnes alentour
    q = w - 4.5                                                          # bord du jardin clos
    b.flat(S, -q, q, cy - q, cy + q, .03, "grass")
    z, n, mat = .045, 64, "aggregate"
    for r0, r1 in ((9.6, 13.4), (27, 30.5)):
        for k in range(n):
            a, e = TAU * k / n, TAU * (k + 1) / n
            b.face([S.p(r * math.cos(t), cy + r * math.sin(t), z) for r, t in ((r0, a), (r1, a), (r1, e), (r0, e))], mat)
    for k in range(8):
        hw, far = (2.6 if k % 2 == 0 else 1.6), (q if k % 2 == 0 else 28)
        b.flat(S.at(0, cy, 0, TAU * k / 8), 11, far, -hw, hw, z + .004, mat)
    FY = 31.5                                                            # fontaine, sur l'axe de la cathédrale
    b.flat(S, -8.5, 8.5, cy + 25.5, cy + q, z + .008, mat)
    in_court = lambda x, y: abs(x) < 8.9 and y > 25.2
    G = S.at(0, cy)
    fountain(b, G, 0, FY)
    # grille, piliers de fonte à lanterne et vantaux ouverts
    for k in range(4):
        H = G.at(0, 0, 0, math.pi / 2 * k).at(-q, -q)
        m = int(2 * q // 2)
        st = 2 * q / m
        for j in range(m):
            if abs(st * (j + .5) - q) > 3.6:
                inst.add("fence", H.p(st * j, 0, 0), H.angle, (st / 2, 1, 1))
        for s in (-1, 1):
            for x in (1.45, 3.25):
                inst.add("gate_post", H.p(q + s * x, 0, 0), H.angle)
            inst.add("fence", H.p(q + s * 3.6, 0, 0), H.angle if s > 0 else H.angle + math.pi, (.25, 1, 1))
            inst.add("gate_leaf", H.p(q + s * 1.25, .1, 0), H.angle + math.pi / 2, (1.35, 1, 1))
            inst.add("gate_leaf", H.p(q + s * 3.05, .1, 0), H.angle + math.pi / 2, (.8, 1, 1))
    # massifs de bananiers de part et d'autre de la grille, côté cathédrale et côté fleuve
    for side in (1, -1):
        for s in (-1, 1):
            for k in range(20):
                x = s * rng.uniform(5.6 if side < 0 else 6.2, 17.)
                y = side * rng.uniform(q - 4.2, q - 1.1)
                inst.add(f"banana{rng.randrange(3)}", G.p(x, y, .02), rng.uniform(0, 6), rng.uniform(.9, 1.25))
            for k in range(16):
                inst.add("fernbed", G.p(s * rng.uniform(5, 18), side * rng.uniform(q - 4.6, q - .7), .03), rng.uniform(0, 6), rng.uniform(.8, 1.5))
    for r in (26.1,):
        m = int(TAU * r)
        for k in range(m):
            a = TAU * k / m
            x, y = r * math.cos(a), r * math.sin(a)
            if min(abs(x), abs(y)) > 3.2 and abs(abs(x) - abs(y)) > 2.8 and not in_court(x, y):
                inst.add(("hedge", "hedge1", "hedge2")[k * 7 % 5 % 3], G.p(x, y, .03), G.angle + a + math.pi / 2 + math.pi * (k % 2), (TAU * r / m * 1.02, 1, 1))
    for sx in (-1, 1):
        for sy in (-1, 1):
            for x, y, t, sc in ((20, 33, "oak", .62), (34, 19, "oak", .55), (34.5, 35, "oak", .5),
                                (8.6, 21.5, "palmclump0" if sx * sy > 0 else "palmclump1", 1.), (16, 22, "tree_small", 1.5), (23, 9, "tree_small", 1.3)):
                inst.add(t, G.p(sx * x + rng.uniform(-1, 1), sy * y + rng.uniform(-1, 1), .0), rng.uniform(0, 6), sc * rng.uniform(.9, 1.1))
            for r in (12.6, 25.):
                a = math.atan2(sy, sx) + (.42 if r < 13 else .3)
                inst.add("bench", G.p(r * math.cos(a), r * math.sin(a), .045), G.angle + a - math.pi / 2)
            inst.add("street_lantern", G.p(sx * 10.2, sy * 10.2, .04), 0)
            inst.add("street_lantern", G.p(sx * 3.4, sy * 22, .04), 0)
            inst.add("street_lantern", G.p(sx * (q + 2.2), sy * 22, .04), 0)
    # pelouse : tuiles de brins en quadtree, de plus en plus fines près des allées réelles (5 cm de marge)
    def box(ex, ey):                                                     # distance à un rectangle, d'après ses écarts signés
        return math.hypot(max(ex, 0), max(ey, 0)) if max(ex, ey) > 0 else max(ex, ey)

    def gap(x, y):
        """Distance (m) à l'allée, au massif ou au parvis le plus proche (négative dessus), et au bord du jardin."""
        r = math.hypot(x, y)
        d = min(r - 13.4, max(27 - r, r - 30.5), box(abs(x) - 8.5, max(25.5 - y, y - q)), q - max(abs(x), abs(y)))
        for k in range(8):
            c, s_ = math.cos(TAU * k / 8), math.sin(TAU * k / 8)
            u, v = x * c + y * s_, -x * s_ + y * c
            hw, far = (2.6, q) if k % 2 == 0 else (1.6, 28)
            d = min(d, box(max(11 - u, u - far), abs(v) - hw))
        return d
    ph = [rng.uniform(0, TAU) for _ in range(6)]
    def bruit(x, y):                                                     # relief doux des zones, entre 0 et 1
        return .5 + .25 * math.sin(x * .21 + ph[0]) * math.cos(y * .17 + ph[1]) + .15 * math.sin(x * .53 + y * .41 + ph[2]) + .1 * math.sin(y * .9 + ph[3]) * math.sin(x * .77 + ph[4])
    def tile(x, y, s):
        n = bruit(x, y)
        hz = .75 + .7 * n + rng.uniform(-.12, .12)                       # hauteur : herbe plus haute par plages
        if n < .3 and rng.random() < (.3 - n) * 4:                       # zones pelées : le sol reste visible
            return
        inst.add(rng.choice(("grass0", "grass1")), G.p(x, y, .03), rng.randrange(4) * math.pi / 2, (s * 1.04, s * 1.04, hz))
    def quad(x, y, s):
        d = gap(x, y)
        if d >= s * .7071 + .05:
            tile(x, y, s)
        elif d > -s * .7071 and s > .13:
            for dx in (-1, 1):
                for dy in (-1, 1):
                    quad(x + dx * s / 4, y + dy * s / 4, s / 2)
        elif d >= .05 + s * .3 and d > 0:
            tile(x, y, s)
    step = 1.6
    m = int(2 * q / step)
    for i in range(m):
        for j in range(m):
            quad(-q + step * (i + .5), -q + step * (j + .5), step)
    round_bed(b, G, inst, rng)
    flagpole(b, G.at(13.5, -q + 5.5))
    for sx in (-1, 1):                                                   # vasques fleuries à l'entrée du fleuve
        inst.add("urn", G.p(sx * 5.2, -q + 2.6, .03), 0, 1.)
    pedestal(b, G, coll, rng)
    if SCAN.exists():
        ob = scanned_statue(coll)
        ob.location, ob.rotation_euler = G.p(.15, 0, PED + .25), (0, 0, G.angle)
    else:
        for ob in statue(coll):
            ob.location = G.p(.1, 0, PED + .2)
            ob.rotation_euler = (0, 0, G.angle + math.pi)                    # tourné vers la gauche, face au visiteur
