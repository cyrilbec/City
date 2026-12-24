"""Alentours : faubourgs au-delà de la ville, autre rive du fleuve. Décor lointain, jamais visité de près.

Convention des modules `loin_*` : x le long de la façade, y vers l'intérieur de la parcelle (façade en y = 0),
origine au coin avant gauche, z vers le haut. Une copie se pose donc avec Frame.p(s, retrait, 0) et Frame.angle.
"""
import math
import random

from meshbuf import Frame, ID, MeshBuf

CAP = 12000                      # copies au plus (maisons + arbres)
R = 900                          # profondeur des faubourgs autour des bounds
TRIM = "#f0ece2"
# maisons : (largeur, profondeur) ; (mur, bordure, toit, accent)
HDIM = [(3.9, 14), (4.3, 15), (7.6, 14), (9.2, 11), (9.6, 10.5), (4.2, 16), (8.0, 11), (7.2, 11)]
HPAL = [("#d9c58a", TRIM, "#5e6064", "#3f6b52"), ("#8fb4c4", TRIM, "#6b4a3e", "#2f4f6b"),
        ("#e9e4d6", "#e9e4d6", "#4a4d52", "#2d5a45"), ("#a9b99a", TRIM, "#7a3f30", "#5a3a2a"),
        ("#e0b1a0", TRIM, "#5c5f63", "#2f5d62"), ("#c8a56e", TRIM, "#53565a", "#7b2d26"),
        ("#7f9aa8", TRIM, "#3f4246", "#c9a24c"), ("#efe3c4", "#ffffff", "#6c4b3f", "#3d5f45")]
# immeubles : étages, matériau, couleur, toit, vitrine ; largeurs
BLOCS = [(4, "brick", "#9a5a46", "flat", 0), (5, "stucco", "#d9cbab", "flat", 0), (6, "brick", "#8a4c3a", "flat", 1),
         (4, "stucco", "#cdbfa6", "mansard", 0), (5, "brick", "#a8654f", "mansard", 1), (6, "stucco", "#e2d7bf", "mansard", 0),
         (5, "brick", "#7d5442", "flat", 0), (4, "stucco", "#c9ad8e", "flat", 1)]
BW = [10.4, 9.6, 11.2, 10.0, 12.0, 9.2, 11.0, 10.4]
BD = 16.0


# ---------------------------------------------------------------- briques de modules
def walls4(b, x0, x1, y0, y1, z0, z1, mat, col):
    for (ax, ay), (bx, by) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        b.face([(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)], mat, col)


def win(b, F, c, z0, w, h, trim, shut=None):
    """Fenêtre sur le mur de repère F (d < 0 = dehors) : encadrement, vitrage, volets éventuels."""
    q = lambda s0, s1, za, zb, d: [F.p(s0, d, za), F.p(s1, d, za), F.p(s1, d, zb), F.p(s0, d, zb)]
    b.face(q(c - w / 2 - .07, c + w / 2 + .07, z0 - .07, z0 + h + .07, -.02), "trimc", trim)
    b.face(q(c - w / 2, c + w / 2, z0, z0 + h, -.04), "pane", uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    if shut:
        for sg in (-1, 1):
            e = c + sg * (w / 2 + .07)
            b.face(q(*sorted((e, e + sg * w * .45)), z0, z0 + h, -.04), "trimc", shut)


def door(b, c, z0, w, h, trim, col):
    b.face([(c - w / 2 - .07, -.02, z0), (c + w / 2 + .07, -.02, z0), (c + w / 2 + .07, -.02, z0 + h + .07), (c - w / 2 - .07, -.02, z0 + h + .07)], "trimc", trim)
    b.face([(c - w / 2, -.04, z0), (c + w / 2, -.04, z0), (c + w / 2, -.04, z0 + h), (c - w / 2, -.04, z0 + h)], "trimc", col)


def post(b, x, y, z0, z1, col, t=.07):
    walls4(b, x - t, x + t, y - t, y + t, z0, z1, "trimc", col)


PY = lambda a, c, z: (a, c, z)      # faîtage le long de y
PX = lambda a, c, z: (c, a, z)      # faîtage le long de x


def gable(b, P, a0, a1, c0, c1, z, h, roof, wmat, wall, ov=.3, e=.4, tri=(1, 1)):
    """Toit à deux pans sur [a0,a1] x [c0,c1], égout à la hauteur z, faîtage à z + h."""
    am = (a0 + a1) / 2
    ze = z - ov * h / (am - a0)
    b.face([P(a0 - ov, c0 - e, ze), P(am, c0 - e, z + h), P(am, c1 + e, z + h), P(a0 - ov, c1 + e, ze)], "roof", roof)
    b.face([P(a1 + ov, c1 + e, ze), P(am, c1 + e, z + h), P(am, c0 - e, z + h), P(a1 + ov, c0 - e, ze)], "roof", roof)
    for c, on in zip((c0, c1), tri):
        if on:
            b.face([P(a0, c, z), P(a1, c, z), P(am, c, z + h)], wmat, wall)


def hip(b, P, a0, a1, c0, c1, z, h, roof, ov=.4):
    """Toit à quatre pans (faîtage le long de c, au moins aussi long que large)."""
    am, half = (a0 + a1) / 2, (a1 - a0) / 2
    ze = z - ov * h / half
    e00, e10, e11, e01 = P(a0 - ov, c0 - ov, ze), P(a1 + ov, c0 - ov, ze), P(a1 + ov, c1 + ov, ze), P(a0 - ov, c1 + ov, ze)
    r0, r1 = P(am, c0 + half, z + h), P(am, c1 - half, z + h)
    for f in ([e00, r0, r1, e01], [e10, e11, r1, r0], [e00, e10, r0], [e11, e01, r1]):
        b.face(f, "roof", roof)


def pedestal(b, W, D, hb):
    walls4(b, 0, W, 0, D, 0, hb, "stucco", "#8a8378")


def side_windows(b, W, D, z0, ys, trim, shut=None, h=1.6):
    for F in (Frame((0, D, 0), (0, -1)), Frame((W, 0, 0), (0, 1))):
        for y in ys:
            if y < D - 1.2:
                win(b, F, D - y if F.u[1] < 0 else y, z0, .8, h, trim, shut)


def chimney(b, x, y, z0, z1):
    b.box(ID, x - .3, x + .3, y - .3, y + .3, z0, z1, "brick", "#8a4b3b")


# ---------------------------------------------------------------- maisons basses de Louisiane
def maison(k):
    b = MeshBuf()
    W, D = HDIM[k]
    wall, trim, roof, acc = HPAL[k]
    hb = .55 if k != 7 else .8
    sh = 3.2 if k != 7 else 6.3
    ze = hb + sh
    pedestal(b, W, D, hb)
    if k == 4:                                            # cottage créole : toit unique qui couvre aussi la galerie
        ze = hb + 2.7
        hh = (D + 2.2) / 2 * .58
        b.face([(0, 0, hb), (W, 0, hb), (W, 0, ze + 2.2 * .58), (0, 0, ze + 2.2 * .58)], "wood", wall)
        b.face([(0, D, hb), (W, D, hb), (W, D, ze), (0, D, ze)], "wood", wall)
        for x in (0, W):
            b.face([(x, 0, hb), (x, D, hb), (x, D, ze), (x, 0, ze)], "wood", wall)
            b.face([(x, -2.2, ze), (x, D, ze), (x, (D - 2.2) / 2, ze + hh)], "wood", wall)
        gable(b, PX, -2.2, D, -.3, W + .3, ze, hh, roof, "wood", wall, ov=.25, e=.25, tri=(0, 0))
        b.box(ID, 0, W, -2.2, 0, 0, hb, "wood", "#7a6a58")
        for x in (.2, W / 3, 2 * W / 3, W - .2):
            post(b, x, -2.0, hb, ze, trim, .08)
        door(b, W * .2, hb, .95, 2.3, trim, acc)
        win(b, ID, W * .5, hb + .6, .9, 1.9, trim, acc)
        win(b, ID, W * .8, hb + .6, .9, 1.9, trim, acc)
        Fd = Frame((0, -.35, 0), (1, 0))
        for x in (W * .3, W * .7):                        # lucarnes
            b.box(ID, x - .55, x + .55, -.35, 1.0, ze + .4, ze + 1.95, "wood", wall)
            win(b, Fd, x, ze + 1.15, .6, .65, trim)
        side_windows(b, W, D, hb + .8, (3, 6.5), trim, acc)
        chimney(b, W * .8, D * .5, ze + 1, ze + 3.9)
        return b
    walls4(b, 0, W, 0, D, hb, ze, "wood", wall)
    if k in (0, 1, 2, 5, 6):                              # pignon sur rue
        h = W / 2 * (.7 if k == 6 else .62 if k != 2 else .48)
        gable(b, PY, 0, W, 0, D, ze, h, roof, "wood", wall, ov=.3, e=.35)
        pd, pw = (2.4, W * .55) if k == 6 else (1.9, W)
        px0 = 0 if k != 6 else W * .45
        b.box(ID, px0, px0 + pw, -pd, 0, 0, hb, "wood", "#7a6a58")
        if k == 6:
            b.box(ID, px0, px0 + pw, -pd - .5, -pd, 0, hb * .5, "wood", "#7a6a58")
            for x in (px0 + .3, px0 + pw - .3):
                b.box(ID, x - .25, x + .25, -pd + .1, -pd + .6, hb, hb + .75, "brick", "#7e4a3a")
                post(b, x, -pd + .35, hb + .75, ze - .4, trim, .12)
            b.face([(px0 - .2, 0, ze - .1), (px0 + pw + .2, 0, ze - .1), (px0 + pw + .2, -pd - .2, ze - .45), (px0 - .2, -pd - .2, ze - .45)], "roof", roof)
        else:
            b.box(ID, W * .35, W * .65, -pd - .7, -pd, 0, hb * .5, "wood", "#7a6a58")
            for x in ((.15, W - .15) if k != 2 else (.15, W / 2, W - .15)):
                post(b, x, -pd + .1, hb, ze - .6, trim)
            b.face([(-.15, 0, ze - .3), (W + .15, 0, ze - .3), (W + .15, -pd - .1, ze - .65), (-.15, -pd - .1, ze - .65)], "roof", roof)
        bays = {0: "dw", 1: "wd", 2: "wddw", 5: "dw", 6: "wdw"}[k]
        for i, t in enumerate(bays):
            c = (i + .5) * W / len(bays) if k != 6 else (.18, .66, .88)[i] * W
            door(b, c, hb, .95, 2.25, trim, acc) if t == "d" else win(b, ID, c, hb + .7, .8, 1.7, trim, acc)
        win(b, ID, W / 2, ze + h * .25, .45, .55, trim)   # œil-de-bœuf du pignon
        if k == 5:                                        # « camelback » : étage seulement à l'arrière
            y0 = D * .55
            walls4(b, 0, W, y0, D, ze, ze + 2.9, "wood", wall)
            gable(b, PY, 0, W, y0, D, ze + 2.9, W / 2 * .6, roof, "wood", wall, ov=.25, e=.25)
            for F, ys in ((Frame((0, D, 0), (0, -1)), (D - 2, D - 5)), (Frame((W, 0, 0), (0, 1)), (D - 2, D - 5))):
                for y in ys:
                    win(b, F, (D - y) if F.u[1] < 0 else y, ze + .6, .7, 1.5, trim, acc)
        side_windows(b, W, D, hb + .8, (3, 6.5, 10), trim, acc if k != 2 else None)
        chimney(b, W * .6, D * .45, ze + .3, ze + h + 1.3)
    elif k == 3:                                          # cottage : toit en croupe, pignon central
        hip(b, PX, 0, D, 0, W, ze, D / 2 * .5, roof)
        gable(b, PY, W / 2 - 1.9, W / 2 + 1.9, -2.0, 1.2, ze, 1.5, roof, "wood", wall, ov=.2, e=.2, tri=(1, 0))
        b.box(ID, 0, W, -2.0, 0, 0, hb, "wood", "#7a6a58")
        b.box(ID, W / 2 - 1.2, W / 2 + 1.2, -2.7, -2.0, 0, hb * .5, "wood", "#7a6a58")
        for x in (.2, W / 2 - 1.8, W / 2 + 1.8, W - .2):
            post(b, x, -1.9, hb, ze - .3, trim)
        b.face([(-.2, 0, ze - .25), (W / 2 - 1.9, 0, ze - .25), (W / 2 - 1.9, -2.1, ze - .6), (-.2, -2.1, ze - .6)], "roof", roof)
        b.face([(W / 2 + 1.9, 0, ze - .25), (W + .2, 0, ze - .25), (W + .2, -2.1, ze - .6), (W / 2 + 1.9, -2.1, ze - .6)], "roof", roof)
        door(b, W / 2, hb, 1.0, 2.3, trim, acc)
        for x in (W * .2, W * .8):
            win(b, ID, x, hb + .7, .9, 1.7, trim, acc)
        side_windows(b, W, D, hb + .8, (2.5, 6, 9), trim, acc)
        chimney(b, W * .72, D * .5, ze + 1, ze + 3)
    else:                                                 # k == 7 : maison à galerie, deux niveaux
        hip(b, PX, 0, D, 0, W, ze, D / 2 * .38, roof)
        b.box(ID, 0, W, -2.2, 0, 0, hb, "wood", "#7a6a58")
        b.box(ID, 0, W, -2.2, 0, hb + 3.1, hb + 3.3, "wood", wall)
        for x in (.2, W / 2, W - .2):
            post(b, x, -2.05, hb, hb + 6.1, trim, .08)
        b.box(ID, 0, W, -2.2, -2.1, hb + 3.3, hb + 4.3, "trimc", trim)
        b.box(ID, 0, W, -2.2, -2.1, hb + 6.0, hb + 6.1, "trimc", trim)
        for z, lvl in ((hb, 0), (hb + 3.4, 1)):
            for i, c in enumerate((W * .2, W * .5, W * .8)):
                door(b, c, z, .95, 2.4, trim, acc) if (i == 1 and lvl == 0) else win(b, ID, c, z + .5, .85, 2.0, trim, acc)
        side_windows(b, W, D, hb + .8, (3, 7), trim, acc, 1.8)
        side_windows(b, W, D, hb + 4.2, (3, 7), trim, acc, 1.8)
        chimney(b, W * .8, D * .5, ze + .3, ze + 2.4)
    return b


# ---------------------------------------------------------------- immeubles mitoyens
def bloc(k):
    nf, mat, col, roof, shop = BLOCS[k]
    W, D = BW[k], BD
    b = MeshBuf()
    H = 3.9 + (nf - 1) * 3.3
    walls4(b, 0, W, 0, D, 0, H, mat, col)
    n = 3 if W < 10.6 else 4
    st = W / n
    for f in range(1, nf):
        z0 = 3.9 + (f - 1) * 3.3 + .55
        for i in range(n):
            win(b, ID, (i + .5) * st, z0, .95, 1.95, TRIM)
        for F in (Frame((W, D, 0), (-1, 0)),):
            for c in (W * .3, W * .7):
                win(b, F, c, z0, .95, 1.95, TRIM)
    if shop:                                              # vitrine continue au rez-de-chaussée
        win(b, ID, W * .62, .6, W * .55, 2.5, "#7a6f60")
        door(b, W * .13, 0, 1.1, 2.5, TRIM, "#2f3a3a")
    else:
        door(b, st * .5, 0, 1.1, 2.6, TRIM, "#3d3a35")
        for i in range(1, n):
            win(b, ID, (i + .5) * st, .8, .95, 2.0, TRIM)
    if k in (1, 3, 5):                                    # balcons au premier étage
        b.box(ID, .3, W - .3, -.8, 0, 3.8, 3.9, "trimc", "#2c2c2c")
    b.box(ID, -.15, W + .15, -.35, D + .15, H - .35, H + .15, "trimc", TRIM)
    if roof == "flat":
        b.flat(ID, 0, W, 0, D, H + .2, "roof_flat")
        b.box(ID, W * .35, W * .35 + 2.6, D * .4, D * .4 + 2.8, H + .2, H + 2.6, "stucco", "#b9b2a4")
    else:
        z0, zt, i = H + .15, H + 3.15, 1.5
        sl = "#4b4f56"
        a, c = (-.15, -.35), (W + .15, D + .15)
        b.face([(a[0], a[1], z0), (c[0], a[1], z0), (c[0] - i, a[1] + i, zt), (a[0] + i, a[1] + i, zt)], "roof", sl)
        b.face([(c[0], c[1], z0), (a[0], c[1], z0), (a[0] + i, c[1] - i, zt), (c[0] - i, c[1] - i, zt)], "roof", sl)
        b.face([(a[0], c[1], z0), (a[0], a[1], z0), (a[0] + i, a[1] + i, zt), (a[0] + i, c[1] - i, zt)], "roof", sl)
        b.face([(c[0], a[1], z0), (c[0], c[1], z0), (c[0] - i, c[1] - i, zt), (c[0] - i, a[1] + i, zt)], "roof", sl)
        b.flat(ID, a[0] + i, c[0] - i, a[1] + i, c[1] - i, zt, "roof_flat")
        for j in range(3):                                # lucarnes
            x = (j + .5) * W / 3
            b.box(ID, x - .6, x + .6, -.12, 1.0, z0 + .4, z0 + 2.0, mat, col)
            win(b, Frame((0, -.12, 0), (1, 0)), x, z0 + .6, .6, 1.0, TRIM)
    return b


def clocher():
    b = MeshBuf()
    walls4(b, 0, 9, 0, 22, 0, 7, "stucco", "#e4dccb")
    gable(b, PY, 0, 9, 0, 22, 7, 3.2, "#4b4f56", "stucco", "#e4dccb", ov=.3, e=.3)
    walls4(b, 2.5, 6.5, -2.5, 1.5, 0, 17, "stucco", "#e4dccb")
    for F in (Frame((2.5, -2.5, 0), (1, 0)),):
        win(b, F, 2, 11, 1.2, 2.5, TRIM)
        win(b, F, 2, 3, 1.4, 3.0, TRIM)
    z = 17
    for (ax, ay), (bx, by) in (((2.5, -2.5), (6.5, -2.5)), ((6.5, -2.5), (6.5, 1.5)), ((6.5, 1.5), (2.5, 1.5)), ((2.5, 1.5), (2.5, -2.5))):
        b.face([(ax, ay, z), (bx, by, z), (4.5, -.5, z + 12)], "roof", "#4b4f56")
    return b


def chateau_eau():
    b = MeshBuf()
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.tube([(sx * 3.2, sy * 3.2, 0), (sx * 2.2, sy * 2.2, 18)], .25, "trimc", "#8d9096", n=4)
    b.frustum(ID, 0, 0, 4.5, 4.5, 18, 24, 12, "trimc", "#a8abb0")
    b.frustum(ID, 0, 0, 4.7, 0, 24, 27, 12, "trimc", "#7c8086", cap=False)
    return b


def vieilli(b, seed):
    """Version vieillie d'un module de faubourg (suffixe « v » du nom) : coulures sous l'égout et l'appui, pied de mur humide,
    mousse sur les pans. Simple, car vu de loin : les plaques de salissures.py et vegetal_mur.py sont ajoutées au maillage du module."""
    import salissures
    import vegetal_mur
    salissures.ensure()
    vegetal_mur.ensure()
    rs = random.Random(f"loin|{seed}")
    names = {i: n for n, i in b.mats.items()}
    faces, off = [], 0
    for sz, mi in zip(b.sizes, b.mat):
        faces.append((b.v[off:off + sz], names[mi], b.col[off]))
        off += sz
    dose = rs.uniform(.6, 1.2)
    for pts, mat, col in faces:
        if mat in ("wood", "stucco", "brick") and len(pts) == 4 and abs(pts[0][2] - pts[1][2]) < 1e-3 and abs(pts[2][2] - pts[3][2]) < 1e-3:
            (x0, y0, z0), (x1, y1, _z), (_a, _c, z1) = pts[0], pts[1], pts[2]
            L = math.hypot(x1 - x0, y1 - y0)
            if L < 1.5 or z1 - z0 < 1.2:
                continue
            F = Frame((x0, y0, z0), ((x1 - x0) / L, (y1 - y0) / L))
            tint = rs.choice((salissures.GRIS, salissures.GRIS, salissures.SUIE, salissures.VERT if mat != "brick" else salissures.GRIS))
            for _ in range(int(L * dose / 2.4 + rs.random())):                 # coulures sous l'égout
                ln = min(.7 + 2.2 * rs.random() ** 1.6, (z1 - z0) * .6)
                salissures.strip(b, F, rs.uniform(.3, L - .3), rs.uniform(.15, .45) if rs.random() < .8 else rs.uniform(.5, 1.), z1 - z0 - .05, ln, "sal_coul",
                                 salissures.tone(col, min(.95, rs.uniform(.7, 1.) * (.6 + .4 * dose)), tint), rs.uniform(.5, .9), rs.uniform(-.06, .06))
            if z0 < 1. and L > 2 and rs.random() < .8:                         # pied humide
                salissures._band(b, F, .2, L - .2, 0., rs.uniform(.3, .8), rs, col, min(.95, rs.uniform(.7, 1.) * (.6 + .4 * dose)), mat, rs.random() < .5)
        elif mat == "roof" and len(pts) in (3, 4) and rs.random() < .85:
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = pts[:3]
            nx, ny, nz = (by - ay) * (cz - az) - (bz - az) * (cy - ay), (bz - az) * (cx - ax) - (bx - ax) * (cz - az), (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            nl = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.
            nx, ny, nz = nx / nl, ny / nl, nz / nl
            if nz < 0:
                nx, ny, nz = -nx, -ny, -nz
            if nz < .35 or nz > .97:                                           # ni raide, ni plat
                continue
            zm, sn = min(p[2] for p in pts), math.sqrt(1 - nz * nz)
            dp = rs.uniform(.12, .65) * dose
            b.face([(x + nx * .02, y + ny * .02, z + nz * .02) for x, y, z in pts], "veg_toit", (1, 1, .95), [(dp, (z - zm) / sn) for _x, _y, z in pts])


def modules_for(used):
    out = {}
    for n in used:
        if n.startswith("loin_maison"):
            out[n] = maison(int(n[11:].rstrip("v")))
            if n.endswith("v"):
                vieilli(out[n], n)
        elif n.startswith("loin_bloc"):
            out[n] = bloc(int(n[9:].rstrip("v")))
            if n.endswith("v"):
                vieilli(out[n], n)
    if "loin_clocher" in used:
        out["loin_clocher"] = clocher()
    if "loin_eau" in used:
        out["loin_eau"] = chateau_eau()
    return out


# ---------------------------------------------------------------- berge de la ville (fleuve au sud)
RF = {"side": 2.8, "apron": 17., "rail": 23., "gradins": 40., "crest": 49., "slope": 68., "wharf": 77.}     # distances à la bordure sud de la chaussée (m)
CREST_Z, WHARF_Z = 4.4, 1.0
CONCRETE = "#aaa69d"


def cafe(b, inst, x0, x1, ys, d0, d1, z, rng):
    """Café du Monde : pavillon ouvert à toiture verte, valance rayée vert et blanc, tables et chaises."""
    GREEN, WHITE = "#1f5a3d", "#ece8dc"
    y0, y1 = ys - d1, ys - d0
    b.flat(ID, x0, x1, y0, y1, z + .004, "flagstone")
    H = 3.3
    nx, ny = max(3, round((x1 - x0) / 6)), 3
    for i in range(nx + 1):
        for j in range(ny):
            x, y = x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / (ny - 1)
            if j in (0, ny - 1) or i in (0, nx):
                b.box(ID, x - .09, x + .09, y - .09, y + .09, z, z + H, "trimc", "#e4e0d2")
    b.box(ID, x0 - .5, x1 + .5, y0 - .5, y1 + .5, z + H, z + H + .16, "clothc", GREEN)
    top = z + H + 1.5                                          # toit en pavillon, deux pentes longues, rayé vert et blanc
    ym, zr = (y0 + y1) / 2, z + H + .16
    m = int((x1 - x0 + 1) / 1.1)
    for k in range(m):
        xa, xb = x0 - .5 + (x1 - x0 + 1) * k / m, x0 - .5 + (x1 - x0 + 1) * (k + 1) / m
        col = GREEN if k % 2 else WHITE
        b.face([(xa, y0 - .5, zr), (xb, y0 - .5, zr), (xb, ym, top), (xa, ym, top)], "clothc", col)
        b.face([(xa, y1 + .5, zr), (xa, ym, top), (xb, ym, top), (xb, y1 + .5, zr)], "clothc", col)
    for xx in (x0 - .5, x1 + .5):
        b.face([(xx, y0 - .5, zr), (xx, ym, top), (xx, y1 + .5, zr)], "clothc", GREEN)
    n = int((x1 - x0 + 1) / .55)
    for k in range(n):                                          # valance sur les deux grands côtés
        xa = x0 - .5 + (x1 - x0 + 1) * k / n
        col = GREEN if k % 2 else WHITE
        for yy in (y0 - .5, y1 + .5):
            b.box(ID, xa, xa + (x1 - x0 + 1) / n, yy - .02, yy + .02, z + H - .45, z + H + .16, "clothc", col)
    chairs = []
    for x in [x0 + 1.6 + 2.3 * i for i in range(int((x1 - x0 - 3) // 2.3) + 1)]:
        for y in (y0 + 1.7, (y0 + y1) / 2 + .1, y1 - 1.7):
            if rng.random() < .93:
                inst.add("gueridon", (x, y, z), 0, 1., "#d9d4c6")
                for sg in (-1, 1):
                    r = (math.pi / 2) * -sg + rng.gauss(0, .15)
                    inst.add("chaise", (x + sg * .62, y, z), r, 1., "#2a2d2f")
                    chairs.append((x + sg * .62, y, z, r))
    return chairs


def riverfront(city, b, inst, ys, gx0, gx1):
    """Berge sud d'une ville au bord de l'eau : de la chaussée du quai jusqu'au fleuve.

    ys : bordure sud de la chaussée. Du nord au sud : trottoir, terre-plein (parc ou pelouse), voie ferrée,
    gradins ou talus de la digue, promenade en crête avec garde-corps, talus herbeux côté fleuve, quai, mur de quai.
    Si la ville a une place Jackson, le parc d'artillerie (gradins en béton) lui fait face et un café est à côté."""
    rng = random.Random(1717)
    x0, y0, x1, y1 = city["bounds"]
    wy = [p[1] for p in city["water"]]
    yb = max(wy)
    k = min(1., (ys - yb) / 78.8)                                     # berge plus étroite : tout est resserré
    D = {n: v * k for n, v in RF.items()}
    Dw = ys - yb
    Y = lambda d: ys - d
    jack = next((l for l in city["landmarks"] if l["type"] == "jackson_square"), None)
    xc = jack["origin"][0] if jack else (x0 + x1) / 2
    W = 47.5
    zone = (xc - 330, xc + 330) if jack else (x0, x1)
    z0 = .16

    # Sens des faces : le dessus d'une bande regarde vers le haut, un mur vers son côté bas (vers = +1 : vers la ville, -1 : vers le fleuve).
    # Unreal (Chaos) ignore les faces vues de dos : une bande tournée vers le bas s'affiche (matériau double face) mais ne porte personne
    # (promenade de la berge traversée en jeu jusqu'au 21/12).
    def band(d0, d1, za, zb, mat, xa=gx0, xb=gx1, col=(1, 1, 1)):
        pts = [(xa, Y(d0), za), (xb, Y(d0), za), (xb, Y(d1), zb), (xa, Y(d1), zb)]
        uv = [(xa, d0), (xb, d0), (xb, d1), (xa, d1)] if abs(za - zb) < 1e-6 else None
        if (xb - xa) * (Y(d1) - Y(d0)) < 0:                            # sens horaire vu de dessus : normale vers le bas
            pts, uv = pts[::-1], (uv[::-1] if uv else None)
        b.face(pts, mat, col, uv)

    def wall(d, za, zb, mat, xa=gx0, xb=gx1, col=(1, 1, 1), vers=1):
        pts = [(xa, Y(d), za), (xb, Y(d), za), (xb, Y(d), zb), (xa, Y(d), zb)]
        if -(xb - xa) * (zb - za) * vers < 0:                          # normale (0, -(xb-xa)(zb-za), 0) : du côté voulu
            pts = pts[::-1]
        b.face(pts, mat, col)

    # trottoir côté fleuve, bordure
    wall(0, 0, z0, "curb", gx0, gx1, vers=1)                            # bordure vue de la chaussée
    band(0, D["side"], z0, z0, "sidewalk")
    wall(D["side"], z0 - .02, z0, "curb", vers=-1)
    # terre-plein : pelouse, dallage devant le parc
    band(D["side"], D["apron"], z0 - .03, z0 - .03, "grass", gx0, xc - W)
    band(D["side"], D["apron"], z0 - .03, z0 - .03, "grass", xc + W, gx1)
    band(D["side"], D["apron"], z0 - .01, z0 - .01, "flagstone", xc - W, xc + W)
    if jack:                                                          # allée de brique dans l'axe de la place, jusqu'aux gradins
        band(D["side"], D["apron"], z0 - .005, z0 - .005, "brickpave", xc - 5, xc + 5)
    # voie ferrée : ballast, traverses, rails
    band(D["apron"], D["rail"], z0 + .02, z0 + .12, "aggregate")
    wall(D["apron"], z0 - .03, z0 + .02, "curb", vers=1)
    r0, r1 = D["apron"] + (D["rail"] - D["apron"]) * .3, D["apron"] + (D["rail"] - D["apron"]) * .3 + 1.435
    for yy in (Y(r0), Y(r1)):
        b.box(ID, gx0, gx1, yy - .035, yy + .035, z0 + .12, z0 + .27, "iron", "#5a5048")
    t = zone[0]
    while t < zone[1]:                                                 # traverses : seulement près des vues, ailleurs le ballast suffit
        b.box(ID, t, t + .24, Y(r1) - .55, Y(r0) + .55, z0 + .12, z0 + .17, "planks", "#3b2f27")
        t += .62
    # talus de la digue : gradins devant le parc, herbe ailleurs
    d0, d1, zc = D["rail"], D["gradins"], CREST_Z
    band(d0, d1, z0 + .1, zc, "grass", gx0, xc - W)
    band(d0, d1, z0 + .1, zc, "grass", xc + W, gx1)
    n = 20
    zs = z0 + .12
    run = (d1 - d0) / n
    for i in range(n):                                                  # gradins de béton
        za = zs + (zc - zs) * i / n
        zb = zs + (zc - zs) * (i + 1) / n
        b.box(ID, xc - W, xc + W, Y(d0 + run * (i + 1)), Y(d0 + run * i), za, zb, "stone_smooth", CONCRETE)
    for sx in (-1, 1):                                                  # murets latéraux des gradins
        xa, xb = sorted((xc + sx * W, xc + sx * (W + .7)))
        for i in range(n):
            zb = zs + (zc - zs) * (i + 1) / n
            b.box(ID, xa, xb, Y(d0 + run * (i + 1)), Y(d0 + run * i), z0 - .02, zb + .35, "stone_smooth", "#c3beb2")
    # crête : promenade, garde-corps
    band(D["gradins"], D["crest"], zc, zc, "sidewalk")
    wall(D["crest"], zc, zc - .25, "curb", vers=-1)
    # côté fleuve : talus herbeux, quai, mur
    band(D["crest"], D["slope"], zc, WHARF_Z, "grass")
    band(D["slope"], D["wharf"], WHARF_Z, WHARF_Z, "brickpave")
    band(D["wharf"], Dw, WHARF_Z, -.4, "curb")
    # garde-corps de la crête et lampadaires
    pos = zone[0]
    yR = Y(D["crest"] - .5)
    b.box(ID, zone[0], zone[1], yR - .03, yR + .03, zc + 1.02, zc + 1.08, "iron", "#202326")
    b.box(ID, zone[0], zone[1], yR - .015, yR + .015, zc + .55, zc + .58, "iron", "#202326")
    while pos < zone[1]:
        b.box(ID, pos - .03, pos + .03, yR - .03, yR + .03, zc, zc + 1.08, "iron", "#202326")
        pos += 2.4
    # mobilier, arbres : couronnes et mobilier ne se chevauchent pas (distance >= somme des rayons)
    occ, benches, trunks, lamps = [], [], [], []                                   # (x, y, rayon) ; bancs (x, y, z) ; (x, y, rayon du tronc) pour les passants
    block = []                                                          # rectangles interdits aux arbres (café)
    CROWN = {"tree0": 4.4, "tree1": 4.2, "tree2": 4.4, "palm0": 2., "palm1": 2.2}

    def free(x, y, r):
        return all(math.hypot(x - a, y - e) >= r + q for a, e, q in occ) and \
            all(not (xa - r < x < xb + r and ya - r < y < yb + r) for xa, ya, xb, yb in block)

    def furniture(name, x, y, z, rot, r):
        if free(x, y, r):
            inst.add(name, (x, y, z), rot)
            occ.append((x, y, r))
            if name == "bench":
                benches.append((x, y, z))
            else:
                lamps.append((x, y, z))
            trunks.append((x, y, r))

    def tree(name, x, y, z, sc, rot):
        R = CROWN[name] * sc
        if free(x, y, R):
            inst.add(name, (x, y, z), rot, sc)
            occ.append((x, y, R))
            trunks.append((x, y, .7))

    cafe_box = (xc + W + 7, xc + W + 43) if jack else None
    if cafe_box:
        block.append((cafe_box[0] - 1, Y(14.5) - 1, cafe_box[1] + 1, Y(4.) + 1))
    x = zone[0] + 6
    while x < zone[1]:
        furniture("street_lantern", x, Y(1.0), z0, 0, .3)
        furniture("street_lantern", x + 10, Y(D["gradins"] + 1.3), zc, 0, .3)
        furniture("bench", x + 15, Y(D["crest"] - 2.2), zc, 0, 1.)
        x += 30
    if jack:
        for dx in (-34, -22, 22, 34):
            furniture("bench", xc + dx, Y(15.4), z0, 0, 1.)
    zz = lambda d: zc + (WHARF_Z - zc) * (d - D["crest"]) / (D["slope"] - D["crest"])
    if jack:
        for dx, dd in ((-38, 9.), (-26, 12.5), (27, 11.), (39, 8.), (-44, 14.), (44, 14.)):         # chênes du parc, en rangs de chaque côté de l'axe
            tree(f"tree{rng.randrange(3)}", xc + dx + rng.uniform(-1, 1), Y(dd), z0, rng.uniform(.95, 1.2), rng.uniform(0, 6.3))
        for dx in (-30, -16, 16, 30):
            tree(rng.choice(("palm0", "palm1")), xc + dx, Y(5.5), z0, rng.uniform(.9, 1.15), rng.uniform(0, 6.3))
    x = x0 - 20
    while x < x1 + 20:                                                  # arbres : sur la pelouse du terre-plein et le talus du fleuve
        if not (xc - W - 4 < x < xc + W + 4):
            tree(f"tree{rng.randrange(3)}", x, Y(rng.uniform(D["side"] + 4, D["apron"] - 2.5)), z0 - .03, rng.uniform(.8, 1.1), rng.uniform(0, 6.3))
        d = rng.uniform(D["crest"] + 4, D["slope"] - 2)
        tree(f"tree{rng.randrange(3)}", x + rng.uniform(-5, 5), Y(d), zz(d), rng.uniform(.8, 1.15), rng.uniform(0, 6.3))
        if rng.random() < .6:
            tree(rng.choice(("palm0", "palm1")), x + 9, Y(D["crest"] + 2.5), zz(D["crest"] + 2.5), rng.uniform(.85, 1.1), rng.uniform(0, 6.3))
        x += rng.uniform(14, 26)
    chairs = []
    if jack:
        chairs = cafe(b, inst, cafe_box[0], cafe_box[1], ys, 4., 14.5, z0, rng)
    city["_berge"] = {"xc": xc, "W": W, "ys": ys, "D": D, "run": run, "n": n, "zs": zs, "zc": zc, "z0": z0, "jack": bool(jack), "zone": zone,
                      "benches": benches, "chairs": chairs, "trunks": trunks, "lamps": lamps}
    # voitures garées le long de la bordure sud de la chaussée
    x = x0 + rng.uniform(2, 8)
    while x < x1 - 8:
        if rng.random() < .55 and not (jack and xc - W < x < xc + W):
            inst.add(rng.choice(("car_sedan",) * 4 + ("car_suv",) * 4 + ("car_pickup",) * 2 + ("car_van",)), (x, ys + 1.2, 0.), math.pi / 2, 1., rng.choice(CARS))
        x += rng.uniform(5.6, 8.5)


def berge_life(city, inst, folk, cams=(), night=False):
    """Passants de la berge : promenade en crête et terre-plein, personnes assises sur les bancs et les gradins, clients du café.
    folk : poses disponibles (comme la vie de rue). Les poses voisines ne sont jamais identiques."""
    P = city.get("_berge")
    if not P or not folk:
        return
    from street import PANTS, TOPS
    rng = random.Random(404)
    walkers = [k for k in folk if k.startswith("marche")]
    standers = [k for k in folk if k.startswith("debout")]
    sitters = [k for k in folk if k.startswith("assis")]
    recent = []
    cams = [tuple(c)[:2] for c in cams]
    thin = .3 if night else 1.

    def pick(pool):
        nonlocal recent
        k = rng.choice([k for k in pool if k.split("_")[1] not in recent] or pool)
        recent = (recent + [k.split("_")[1]])[-9:]
        return k

    def ok(x, y, r=.45):
        return all(math.hypot(x - a, y - e) > r + q + .3 for a, e, q in P["trunks"]) and all(math.hypot(x - c[0], y - c[1]) > 6.5 for c in cams)

    def add(pool, x, y, rot, z, r=.4):
        if pool and ok(x, y, r):
            inst.add(pick(pool), (x, y, z), rot, rng.uniform(.98, 1.03), rng.choice(TOPS), rng.choice(PANTS))
            trunks_add(x, y, r)

    def trunks_add(x, y, r):
        P["trunks"].append((x, y, r))

    xc, ys, D, zc, z0 = P["xc"], P["ys"], P["D"], P["zc"], P["z0"]
    Y = lambda d: ys - d
    x0, x1 = P["zone"]
    if P["jack"]:
        x0, x1 = xc - 130, xc + 130
    # promenade en crête : marcheurs dans les deux sens, quelques-uns accoudés au garde-corps
    x = x0 + rng.uniform(0, 6)
    while x < x1:
        if rng.random() < thin:
            k = rng.choice((1, 1, 2))
            sgn = rng.choice((-1, 1))
            d = rng.uniform(D["gradins"] + 1.5, D["crest"] - 1.8)
            for q in range(k):
                add(walkers, x + .6 * q * sgn, Y(d) + rng.uniform(-.25, .25), sgn * math.pi / 2 + rng.gauss(0, .08), zc)
        x += rng.uniform(5, 15)
    for q in range(int(7 * thin)):                                       # accoudés, face au fleuve
        add(standers, rng.uniform(x0 + 20, x1 - 20), Y(D["crest"] - 1.2), rng.gauss(0, .15), zc)
    # terre-plein devant le parc : traversées dans tous les sens, petits groupes debout
    if P["jack"]:
        W = P["W"]
        for q in range(int(20 * thin)):
            x, d = rng.uniform(xc - W + 2, xc + W - 2), rng.uniform(D["side"] + 1.2, D["apron"] - 1.2)
            if rng.random() < .25:
                for j in range(rng.choice((2, 3))):
                    t = rng.uniform(0, 6.3)
                    add(standers, x + .5 * math.cos(t + j * 2.1), Y(d) + .5 * math.sin(t + j * 2.1), t + j * 2.1 + math.pi / 2, z0 - .01, .25)
            else:
                add(walkers, x, Y(d), rng.choice((0, math.pi / 2, -math.pi / 2, math.pi)) + rng.gauss(0, .1), z0 - .01)
    # bancs : à peu près la moitié sont occupés
    for bx, by, bz in P["benches"]:
        if sitters and rng.random() < .5 * thin and ok(bx, by, .1):
            for sh in rng.sample((-.4, .4), rng.choice((1, 1, 2))):
                inst.add(pick(sitters), (bx + sh, by + .0, bz), 0., 1., rng.choice(TOPS), rng.choice(PANTS))
    # gradins : quelques personnes assises, seules ou par deux, tournées vers la place
    if P["jack"] and sitters:
        n, run, zs, W = P["n"], P["run"], P["zs"], P["W"]
        for q in range(int(14 * thin)):
            i = rng.randrange(3, n - 1)
            x = rng.uniform(xc - W + 2, xc + W - 2)
            z = zs + (zc - zs) * (i + 1) / n - .45                     # assis sur la marche i, les pieds sur la marche i - 2
            y = Y(D["rail"] + run * (i + .5))
            if all(math.hypot(x - c[0], y - c[1]) > 6.5 for c in cams):
                for j in range(rng.choice((1, 2))):
                    inst.add(pick(sitters), (x + .7 * j, y, z), math.pi, 1., rng.choice(TOPS), rng.choice(PANTS))
    # café : clients aux tables
    for cx, cy, cz, cr in P["chairs"]:
        if sitters and rng.random() < .22 * (thin if night else 1.):
            inst.add(pick(sitters), (cx - .12 * math.sin(cr), cy + .12 * math.cos(cr), cz), cr, 1., rng.choice(TOPS), rng.choice(PANTS))


CARS = ("#1c1e21", "#c9ccd0", "#e9e8e4", "#6b7076", "#8c1418", "#23406e", "#4a5a4a", "#7a6a52", "#9fb0bd")


# ---------------------------------------------------------------- plan des faubourgs
def sub(r, h):
    """Rectangle r privé du rectangle h (xa, ya, xb, yb) : liste de morceaux."""
    if h[0] >= r[2] or h[2] <= r[0] or h[1] >= r[3] or h[3] <= r[1]:
        return [r]
    xa, xb = max(r[0], h[0]), min(r[2], h[2])
    out = []
    if r[0] < h[0]:
        out.append((r[0], r[1], h[0], r[3]))
    if h[2] < r[2]:
        out.append((h[2], r[1], r[2], r[3]))
    if r[1] < h[1]:
        out.append((xa, r[1], xb, h[1]))
    if h[3] < r[3]:
        out.append((xa, h[3], xb, r[3]))
    return out


def thin(items, cap, rng):
    """Éclaircit au hasard au-delà de cap, en gardant surtout ce qui est proche de la ville."""
    if len(items) <= cap:
        return items
    f = lambda s: sum(min(1, s * 300 / max(it[4], 300)) for it in items)
    lo, hi = 0.0, 10.0
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < cap else (lo, mid)
    return [it for it in items if rng.random() < min(1, lo * 300 / max(it[4], 300))]


def surroundings(city, b, inst):
    """b : MeshBuf du sol ; inst : copies. Réglé par city["outskirts"] : none | houses | blocks."""
    rng = random.Random(1812)
    mode = city.get("outskirts", "houses")
    x0, y0, x1, y1 = city["bounds"]
    st = city["streets"]
    edge = max(s["width"] for s in st.values()) / 2 + 4
    holes = [(x0 - edge, y0 - edge, x1 + edge, y1 + edge)]            # chaussée de la ville
    U = [x0 - R, y0 - R, x1 + R, y1 + R]
    bank = None
    water = city.get("water")
    if water:
        wx, wy = [p[0] for p in water], [p[1] for p in water]
        if max(wy) < y0:
            U[1], bank = max(U[1], y0 - edge), (Frame((max(wx), min(wy), 0), (-1, 0)), max(wx) - min(wx))     # entre la ville et l'eau : la berge de build_city
        elif min(wy) > y1:
            U[3], bank = min(U[3], min(wy) - 12), (Frame((min(wx), max(wy), 0), (1, 0)), max(wx) - min(wx))
        elif max(wx) < x0:
            U[0], bank = max(U[0], max(wx) + 12), (Frame((min(wx), min(wy), 0), (0, 1)), max(wy) - min(wy))
        else:
            U[2], bank = min(U[2], min(wx) - 12), (Frame((max(wx), max(wy), 0), (0, -1)), max(wy) - min(wy))
    band = []                                                          # bande laissée aux tours de night.skyline
    side = city.get("skyline", "none")
    if side != "none":
        L = (y1 - y0) if side in ("west", "east") else (x1 - x0)
        a0, a1 = -.15 * L, 1.15 * L
        band = [{"west": (x0 - 600, y0 + a0, x0 - 80, y0 + a1), "east": (x1 + 80, y0 + a0, x1 + 600, y0 + a1),
                 "south": (x0 + a0, y0 - 600, x0 + a1, y0 - 80), "north": (x0 + a0, y1 + 80, x0 + a1, y1 + 600)}[side]]
    holes += band
    H, T = [], []                                                      # (module, position, rotation, échelle, distance)
    rv = random.Random(2468)                                           # tirage à part : le plan des faubourgs ne change pas
    vieux = lambda: "v" if rv.random() < .5 else ""                   # la moitié des modules est la version vieillie (voir `vieilli`)

    segs = [c["pts"] for c in city["centerlines"]]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    Ro = max(math.hypot(p[0] - cx, p[1] - cy) for sg in segs for p in sg)

    def axial(sg):
        a = math.atan2(sg[1][1] - sg[0][1], sg[1][0] - sg[0][0]) % (math.pi / 2)
        return min(a, math.pi / 2 - a) < .05
    polar = sum(map(axial, segs)) < .8 * len(segs)                      # ville radiale ou organique : trame en couronnes

    def dist(x, y):
        if polar:
            return max(0, math.hypot(x - cx, y - cy) - Ro)
        return math.hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1))

    def inband(p, m):
        return any(h[0] - m < p[0] < h[2] + m and h[1] - m < p[1] < h[3] + m for h in band)

    def free(p, m):
        return not inband(p, m) and U[0] - 40 < p[0] < U[2] + 40 and U[1] - 40 < p[1] < U[3] + 40

    def pieces(r):
        out = [(max(r[0], U[0]), max(r[1], U[1]), min(r[2], U[2]), min(r[3], U[3]))]
        for h in holes:
            out = [q for p in out for q in sub(p, h)]
        return [q for q in out if q[2] - q[0] > 1 and q[3] - q[1] > 1]

    # trame : rues de la ville prolongées, puis rues de 12 m tous les ~107 m
    def lines(axis, lo, hi, ulo, uhi):
        acc = []
        for c in city["centerlines"]:
            (a, bb), (d, e) = c["pts"]
            vert = abs(d - a) < abs(e - bb)
            if vert == (axis == 0):
                acc.append(((a + d) / 2 if vert else (bb + e) / 2, st[c["street"]]["width"]))
        P = []
        for p, w in sorted(acc):
            if P and p - P[-1][0] < 6:
                P[-1][1] = max(P[-1][1], w)
            else:
                P.append([p, w])
        if not P or P[0][0] > lo + 30:
            P.insert(0, [lo, 12])
        if P[-1][0] < hi - 30:
            P.append([hi, 12])
        while P[0][0] > ulo:
            P.insert(0, [P[0][0] - rng.uniform(100, 114), rng.uniform(10, 14)])
        while P[-1][0] < uhi:
            P.append([P[-1][0] + rng.uniform(100, 114), rng.uniform(10, 14)])
        return P
    xs, ys = lines(0, x0, x1, U[0], U[2]), lines(1, y0, y1, U[1], U[3])

    def block(F, w, h, d, kind, zb=0.0):
        """Pâté de repère F (coin, axes le long des côtés), taille w x h, à d mètres de la ville."""
        if min(w, h) < 12:
            return
        b.flat(F, 0, w, 0, h, zb + .12, "sidewalk")
        for s0, s1, dd, G in ((0, w, 0, F), (0, w, h, F), (0, h, 0, F.at(0, 0, 0, math.pi / 2)), (0, h, -w, F.at(0, 0, 0, math.pi / 2))):
            b.wall(G, s0, s1, zb, zb + .12, "curb", (1, 1, 1), dd)
        b.flat(F, 2.4, w - 2.4, 2.4, h - 2.4, zb + .16, "grass")
        z = zb + .16
        if kind == "woods":
            for _ in range(int(w * h / 260)):
                T.append((f"tree{rng.randrange(3)}", F.p(rng.uniform(4, w - 4), rng.uniform(4, h - 4), z), rng.uniform(0, 6.3), rng.uniform(.9, 1.7), d))
            return
        if kind == "park" or min(w, h) < 34:
            for _ in range(int(w * h / 500)):
                T.append((f"tree{rng.randrange(3)}", F.p(rng.uniform(4, w - 4), rng.uniform(4, h - 4), z), rng.uniform(0, 6.3), rng.uniform(.7, 1.3), d))
            return
        m = 29 if kind == "houses" else 18.5
        S = [(Frame(F.p(0, 0, z), F.u), w, 1.5), (Frame(F.p(w, 0, z), F.v), h, m),
             (Frame(F.p(w, h, z), (-F.u[0], -F.u[1])), w, 1.5), (Frame(F.p(0, h, z), (-F.v[0], -F.v[1])), h, m)]
        for G, Ls, s0 in S:
            (row_h if kind == "houses" else row_b)(G, s0, Ls - (s0 if s0 > 2 else 1.5), d)
        for _ in range(int(w * h / (1500 if kind == "houses" else 2600))):      # arrière-cours
            T.append((f"tree{rng.randrange(3)}", F.p(rng.uniform(26, w - 26), rng.uniform(26, h - 26), z), rng.uniform(0, 6.3), rng.uniform(.6, 1.1), d))
        if rng.random() < .012 * (w * h / 9000):
            H.append(("loin_eau", F.p(w / 2, h / 2, z), rng.uniform(0, 6.3), 1.0, d))

    def row_h(G, s0, s1, d):
        s, prev = s0 + rng.uniform(0, 4), -1
        while s < s1 - 4:
            if rng.random() < .09 + d / 5000:                                  # parcelle vide
                lw = rng.uniform(8, 16)
                T.append((f"tree{rng.randrange(3)}", G.p(s + lw / 2, rng.uniform(5, 14), 0), rng.uniform(0, 6.3), rng.uniform(.7, 1.2), d))
                s += lw
                continue
            if rng.random() < .004:
                H.append(("loin_clocher", G.p(s, 6, 0), G.angle, 1.0, d))
                s += 12
                continue
            k = rng.choice([i for i in range(8) if i != prev])
            prev = k
            W, D = HDIM[k]
            sx, sy = rng.uniform(.92, 1.15), rng.uniform(.92, 1.2)
            if s + W * sx > s1:
                break
            sb = rng.uniform(3.2, 7.5)
            H.append((f"loin_maison{k}{vieux()}", G.p(s, sb, 0), G.angle + rng.gauss(0, .03), (sx, sy, rng.uniform(.96, 1.08)), d))
            if rng.random() < .75:
                T.append((f"tree{rng.randrange(3)}", G.p(s + rng.uniform(0, W * sx), sb + D * sy + rng.uniform(2.5, 9), 0), rng.uniform(0, 6.3), rng.uniform(.6, 1.1), d))
            gap = rng.uniform(1.2, 6)
            if rng.random() < .3:
                T.append((f"tree{rng.randrange(3)}", G.p(s + W * sx + gap / 2, rng.uniform(1.8, 3), 0), rng.uniform(0, 6.3), rng.uniform(.5, .9), d))
            s += W * sx + gap

    def row_b(G, s0, s1, d):
        s, prev = s0, -1
        while s1 - s > 7:
            k = rng.choice([i for i in range(8) if i != prev])
            prev = k
            sx = rng.uniform(.95, 1.12)
            w = BW[k] * sx
            if s1 - s - w < 7:                                                  # le reste est trop court : on étire le dernier
                w = s1 - s
                sx = w / BW[k]
                if not .75 < sx < 1.5:
                    break
            H.append((f"loin_bloc{k}{vieux()}", G.p(s, rng.uniform(.4, 1.2), 0), G.angle, (sx, rng.uniform(.95, 1.05), rng.uniform(.9, 1.12)), d))
            if rng.random() < .22:
                T.append((f"tree{rng.randrange(3)}", G.p(s + w / 2, -.3, 0), 0, rng.uniform(.5, .8), d))
            s += w

    def kind_for(d):
        r = rng.random()
        if d < 380 and r < .04:
            return "park"
        if mode == "houses":
            return "woods" if d > 450 and r < min(.45, (d - 450) / 900) else "houses"
        if d < 380:
            return "blocks"
        if d < 700:
            return "blocks" if r < 1 - (d - 380) / 450 else "houses" if r < .88 else "woods"
        return "houses" if r < .65 else "woods"

    if polar:
        T2 = 2 * math.pi
        sp = []
        for c in city["centerlines"]:                                   # avenues rayonnantes de la ville
            (a, bb), (d, e) = c["pts"]
            w, L = st[c["street"]]["width"], math.hypot(d - a, e - bb)
            mx, my = (a + d) / 2 - cx, (bb + e) / 2 - cy
            if w >= 25 and L > 20 and abs((d - a) * my - (e - bb) * mx) < .08 * L * math.hypot(mx, my):
                sp.append((math.atan2(my, mx) % T2, w))
        P = []
        for an, w in sorted(sp):
            if P and an - P[-1][0] < .03:
                P[-1][1] = max(P[-1][1], w)
            else:
                P.append([an, w])
        if len(P) < 3:
            P = [[T2 * i / 8, 14] for i in range(8)]
        sp = P

        def radial(an, w, r0, r1):
            u = (math.sin(an), -math.cos(an))
            b.flat(Frame((cx + r0 * math.cos(an) - u[0] * w / 2, cy + r0 * math.sin(an) - u[1] * w / 2, 0), u), 0, w, 0, r1 - r0, .03, "asphalt")
        for an, w in sp:
            radial(an, w, Ro, Ro + R + 110)
        rings = [Ro + 107 * k for k in range(int(R / 107) + 2)]
        for i in range(len(rings) - 1):
            ri, ro = rings[i] + (15 if i == 0 else 6), rings[i + 1] - 6
            if ri - Ro > R:
                break
            if i:                                                       # rue circulaire en cordes
                r, n = rings[i], max(12, int(T2 * rings[i] / 35))
                for k in range(n):
                    pa, pb = [(cx + r * math.cos(T2 * q / n), cy + r * math.sin(T2 * q / n)) for q in (k, k + 1)]
                    Lc = math.dist(pa, pb)
                    if free(pa, 0):
                        b.flat(Frame(pa, ((pb[0] - pa[0]) / Lc, (pb[1] - pa[1]) / Lc)), -.5, Lc + .5, -6, 6, .03, "asphalt")
            for (a, wa), (b2, wb) in zip(sp, sp[1:] + [[sp[0][0] + T2, sp[0][1]]]):
                n = max(1, round((b2 - a) * ri / 107))
                for j in range(n):
                    ta, tb = a + (b2 - a) * j / n, a + (b2 - a) * (j + 1) / n
                    la, lb = ta + (wa / 2 if j == 0 else 6) / ri, tb - (wb / 2 if j == n - 1 else 6) / ri
                    wd = 2 * ri * math.tan((lb - la) / 2)
                    phi = (la + lb) / 2
                    ux, uy = math.sin(phi), -math.cos(phi)
                    if j and free((cx + rings[i] * math.cos(ta), cy + rings[i] * math.sin(ta)), 0):
                        radial(ta, 12, rings[i], rings[i + 1])
                    if wd < 14 or not free((cx + (ri + ro) / 2 * math.cos(phi), cy + (ri + ro) / 2 * math.sin(phi)), 0):
                        continue
                    d = ri - Ro
                    block(Frame((cx + ri * math.cos(phi) - ux * wd / 2, cy + ri * math.sin(phi) - uy * wd / 2, 0), (ux, uy)), wd, ro - ri, d, kind_for(d))
    else:
        # rues : lignes pleines horizontales, lignes verticales coupées aux carrefours
        for p, w in ys:
            for q in pieces((U[0], p - w / 2, U[2], p + w / 2)):
                b.flat(ID, q[0], q[2], q[1], q[3], 0, "asphalt")
        for p, w in xs:
            for (ya, wa), (yb, wb) in zip(ys, ys[1:]):
                for q in pieces((p - w / 2, ya + wa / 2, p + w / 2, yb - wb / 2)):
                    b.flat(ID, q[0], q[2], q[1], q[3], 0, "asphalt")
        # pâtés
        for (xa, wa), (xb, wb) in zip(xs, xs[1:]):
            for (ya, wc), (yb, wd) in zip(ys, ys[1:]):
                cx, cy = (xa + xb) / 2, (ya + yb) / 2
                if x0 < cx < x1 and y0 < cy < y1:
                    continue
                for q in pieces((xa + wa / 2, ya + wc / 2, xb - wb / 2, yb - wd / 2)):
                    d = dist((q[0] + q[2]) / 2, (q[1] + q[3]) / 2)
                    if d <= R:
                        block(Frame((q[0], q[1], 0), (1, 0)), q[2] - q[0], q[3] - q[1], d, kind_for(d))
    far = []
    # l'autre rive
    BH, BT = [], []
    if bank:
        Fb, Lb = bank
        zb = 1.0
        b.face([Fb.p(0, 0, -3.6), Fb.p(Lb, 0, -3.6), Fb.p(Lb, 10, zb), Fb.p(0, 10, zb)], "grass")     # digue herbeuse
        b.flat(Fb, 0, Lb, 10, 16, zb, "grass")
        b.flat(Fb, 0, Lb, 16, 28, zb, "asphalt")
        b.flat(Fb, 0, Lb, 118, 130, zb, "asphalt")
        b.flat(Fb, -14000, Lb + 14000, 28, 14000, zb - .1, "plain")
        n0, n1 = len(H), len(T)
        for i in range(int(Lb // 107)):
            s = 107 * i
            b.flat(Fb, s, s + 12, 28, 118, zb, "asphalt")
            block(Fb.at(s + 12, 28, 0), 95, 90, 330, "houses" if mode == "houses" else "blocks", zb)
            block(Fb.at(s + 12, 130, 0), 95, 95, 600, "woods", zb)
        s = 6.0
        while s < Lb:                                                   # rideau d'arbres sur la crête
            BT.append((f"tree{rng.randrange(3)}", Fb.p(s, 13, zb), rng.uniform(0, 6.3), rng.uniform(1.1, 1.6), 0))
            s += rng.uniform(11, 19)
        BH, BT = BH + H[n0:], BT + T[n1:]
        del H[n0:], T[n1:]
        for k in range(int(Lb / 90)):                                   # bois épars derrière
            for _ in range(2):
                BT.append((f"tree{rng.randrange(3)}", Fb.p(rng.uniform(0, Lb), rng.uniform(240, 700), zb - .1), rng.uniform(0, 6.3), rng.uniform(1, 1.8), 0))
    H = [it for it in H if free(it[1], 22)]
    T = [it for it in T if free(it[1], 8)]
    BT += far
    rest = CAP - len(BH) - len(BT) - 50
    tcap = min(len(T), int(rest * .4))
    for it in thin(H, rest - tcap, rng) + thin(T, tcap, rng) + BH + BT:
        inst.add(it[0], it[1], it[2], it[3])
