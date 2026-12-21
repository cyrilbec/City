"""Monuments modélisés sur mesure. Chacun reçoit un repère local : s vers la droite, d vers l'îlot."""
import math
import random

import interieur
from cathedral import cathedral
from details import (SLATE, TAU, TRIM, WALL, arch_trim, arched_window, disc, entablature, octagon)
from meshbuf import Frame
from square import jackson_square


MANSARD = "#4d4a50"


def cabildo(b, F0, s0, s1, depth, inst, col):
    """Cabildo et Presbytère : double arcade de neuf travées, fronton, comble à la Mansart."""
    m = "stucco_clean"
    F = F0.at((s0 + s1) / 2, 1.2, .16)
    hw, D = (s1 - s0) / 2, depth
    za, zb = 6.2, 12.2
    n = 9
    bay = 2 * hw / n
    trim = "#dccdaa"
    cs = [-hw + bay * (k + .5) for k in range(n)]
    b.arch_wall(F, -hw, hw, 0, za, [(c, bay * .64, 0, 3.5) for c in cs], m, col, .75, seg=16)
    b.arch_wall(F, -hw, hw, za, zb, [(c, bay * .62, za + .75, za + 3.35) for c in cs], m, col, .4, seg=16)
    for c in cs:
        arched_window(b, F, c, bay * .62, za + .75, za + 3.35, 0)
        arch_trim(b, F, c, bay * .64, 0, 3.5, 0, trim)
        b.box(F, c - bay * .36, c + bay * .36, -.12, .1, za + .55, za + .72, m, trim)
        for k in range(3):                                         # garde-corps de fonte verte entre les pilastres
            inst.add("rail", F.p(c - bay * .34 + bay * .68 * k / 3, -.1, za + .72), F.angle, (bay * .68 / 3, 1, 1), "#3d5a4c")
    # fond de la loggia du rez-de-chaussée
    b.wall(F, -hw, hw, 0, za, m, col, 3.6)
    b.flat(F, -hw, hw, 0, 3.6, .03, "flagstone")
    b.face([F.p(-hw, 3.6, 5.6), F.p(hw, 3.6, 5.6), F.p(hw, .7, 5.6), F.p(-hw, .7, 5.6)], "trimc", trim)
    for k, c in enumerate(cs):
        inst.add("door", F.p(c, 3.58, 0), F.angle, (1.3, .5, 1.1), "#2c3b33", trim)
        if k % 2 == 0:
            inst.add("gas_lamp", F.p(c + bay / 2 if k < n - 1 else c - bay / 2, 0, 3.3), F.angle, 1.4)
    for k in range(n + 1):
        x = -hw + bay * k
        w = .36
        for z0, z1 in ((0, za - .5), (za + .2, zb - .9)):
            b.box(F, max(-hw, x - w), min(hw, x + w), -.2, 0, z0, z1, m, trim)
    entablature(b, F, -hw, hw, -.22, .3, za - .55, .75, .3, False, trim)
    entablature(b, F, -hw, hw, -.22, .3, zb - .95, 1., .5, True, trim)
    for s in (-1, 1):
        G = F.at(hw * s, 0 if s > 0 else D, 0, math.pi / 2 * s)
        ops = [(D * (k + .5) / 6, 1.5, za + .9, za + 3.2) for k in range(6)]
        b.wall(G, 0, D, 0, za, m, col)
        b.arch_wall(G, 0, D, za, zb, ops, m, col, .3)
        for c, w, p, q in ops:
            arched_window(b, G, c, w, p, q, 0)
        entablature(b, G, 0, D, -.15, .3, zb - .95, 1., .45, False, trim)
    b.wall(F.at(hw, D, 0, math.pi), 0, 2 * hw, 0, zb, m, col)
    # fronton central sur trois travées
    f = bay * 1.5
    b.face([F.p(-f - .4, -.6, zb + .05), F.p(f + .4, -.6, zb + .05), F.p(0, -.6, zb + 2.4)], m, col)
    for s in (-1, 1):
        P = [F.p((f + .6) * s, -.85, zb + .05), F.p(0, -.85, zb + 2.6), F.p(0, 4, zb + 2.6), F.p((f + .6) * s, 4, zb + .05)]
        b.face(P[::-1] if s < 0 else P, "roof", SLATE, [(0, 0), (0, f), (5, f), (5, 0)])
        b.tube([F.p((f + .6) * s, -.75, zb + .1), F.p(0, -.75, zb + 2.6)], .16, m, trim)
    disc(b, F, 0, zb + .95, .55, -.68, -.6, m, trim)
    # comble brisé
    i, h = 1.5, 4.0
    lo = [(-hw, 0), (hw, 0), (hw, D), (-hw, D)]
    hi = [(-hw + i, i), (hw - i, i), (hw - i, D - i), (-hw + i, D - i)]
    for k in range(4):
        a, e, c, d = lo[k], lo[(k + 1) % 4], hi[(k + 1) % 4], hi[k]
        L = math.dist(a, e)
        b.face([F.p(*a, zb), F.p(*e, zb), F.p(*c, zb + h), F.p(*d, zb + h)], "roof", MANSARD, [(0, 0), (L, 0), (L - i, 4.3), (i, 4.3)])
    b.face([F.p(*p, zb + h) for p in hi], "roof_flat")
    b.box(F, -hw + i - .15, hw - i + .15, i - .15, i + .2, zb + h - .1, zb + h + .25, m, trim)
    for k, c in enumerate(cs):
        if abs(c) > f:
            inst.add("dormer_arch", F.p(c, .2, zb + .55), F.angle, 1., "#e2ddcd", MANSARD)
    # lanterneau
    b.frustum(F, 0, D / 2, 2.1, 2.1, zb + h, zb + h + .6, 8, m, trim)
    for _, G, L in octagon(F, 0, D / 2, 1.7):
        b.arch_wall(G, 0, L, zb + h + .6, zb + h + 3.4, [(L / 2, .7, zb + h + 1., zb + h + 2.4)], m, trim, .2)
        b.arch_fill(G, L / 2, .7, zb + h + 1., zb + h + 2.4, .18, "pane")
    b.frustum(F, 0, D / 2, 2.05, 2.05, zb + h + 3.4, zb + h + 3.7, 8, m, trim)
    for k in range(6):
        a, e = math.pi / 2 * k / 6, math.pi / 2 * (k + 1) / 6
        b.frustum(F, 0, D / 2, 1.8 * math.cos(a), max(.05, 1.8 * math.cos(e)), zb + h + 3.7 + 1.9 * math.sin(a), zb + h + 3.7 + 1.9 * math.sin(e), 16, "roof", SLATE, smooth=True, cap=False)
    b.tube([F.p(0, D / 2, zb + h + 5.5), F.p(0, D / 2, zb + h + 7.2)], .05, "gold", n=6)


def cathedral_group(b, F, lm, inst, coll):
    w = lm["width"] / 2
    b.flat(F, -w, w, 0, lm["depth"], .175, "flagstone")
    interieur.build(cathedral(b, F, lm["depth"], inst, coll if interieur.disponible() else None), coll)      # intérieur d'après references/cathedrale_st_louis ; vantaux ouvrables s'il existe
    cabildo(b, F, -w + 1, -19.2, 26, inst, "#cdb78f")      # Cabildo, côté St. Peter
    cabildo(b, F, 19.2, w - 1, 26, inst, "#d3bf98")        # Presbytère, côté St. Ann
    for s in (-1, 1):
        for d in (12, 30, 48, 66):
            inst.add("street_lantern", F.p(s * 16.2, d, .17), 0)
        # bâtiments arrière bordant les ruelles
        a, e = sorted((s * 19.6, s * (w - 1)))
        G = F.at(0, 0, .16)
        for k, (d0, d1, hh, c) in enumerate(((30, 46, 9.5, "#a86f52"), (46.2, 60, 8.2, "#c9b48a"), (60.2, lm["depth"] - .5, 10.2, "#b98a72"))):
            for q, turn, L in (((e if s < 0 else a), 0, 0),):
                pass
            b.box(G, a, e, d0, d1, 0, hh, "stucco", c)
            b.box(G, a - .25, e + .25, d0 - .05, d1 + .05, hh, hh + .3, "trimc", TRIM)
            H = G.at(e, d0, 0, math.pi / 2) if s < 0 else G.at(a, d1, 0, -math.pi / 2)
            n = int((d1 - d0) // 2.7)
            for j in range(n):
                x = (d1 - d0) * (j + .5) / n
                for z in (.1, 4.4):
                    inst.add("_window", H.p(x, -.19, z), H.angle, 1., "#24402f", "#ddd6c6")


BUILD = {"st_louis_cathedral": cathedral_group, "jackson_square": jackson_square}
