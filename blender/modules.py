"""Bibliothèque de modules : fenêtres, portes, ferronneries, lanternes, plantes.

Convention : x le long du mur, -y vers la rue, z vers le haut, origine au bas de la baie.
"""
import math
import random

from meshbuf import ID, Frame, MeshBuf, shade

from details import band  # noqa: E402

R = .17  # profondeur du tableau des baies
TAU = 2 * math.pi


def pane(b, x0, x1, z0, z1, y, floor=.8):
    """Vitre. La couleur de face porte les mesures que le matériau « pane » veut pour la pièce derrière : largeur, hauteur, distance au sol
    sous le bas de la vitre (m). Les UV vont de 0 à 1."""
    b.face([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], "pane", (x1 - x0, z1 - z0, floor), uv=[(0, 0), (1, 0), (1, 1), (0, 1)])


def frame(b, x0, x1, z0, z1, y0, y1, t, mat):
    b.box(ID, x0, x0 + t, y0, y1, z0, z1, mat)
    b.box(ID, x1 - t, x1, y0, y1, z0, z1, mat)
    b.box(ID, x0 + t, x1 - t, y0, y1, z0, z0 + t, mat)
    b.box(ID, x0 + t, x1 - t, y0, y1, z1 - t, z1, mat)


def swing(b, start, x, y, angle):
    """Fait pivoter autour d'un gond vertical les faces ajoutées depuis `start`."""
    c, s = math.cos(angle), math.sin(angle)
    b.v[start:] = [(x + (p[0] - x) * c - (p[1] - y) * s, y + (p[0] - x) * s + (p[1] - y) * c, p[2]) for p in b.v[start:]]


AJAR = {"open": (0, 0), "open1": (.34, .05), "open2": (.04, .62), "open3": (.12, .16)}      # écart au mur des deux volets, en radians


def louvre(b, x0, x1, z0, z1, y, mat="paint"):
    """Persienne : cadre, traverse et lames inclinées."""
    t = .055
    frame(b, x0, x1, z0, z1, y - .02, y + .02, t, mat)
    mid = z0 + (z1 - z0) * .46
    b.box(ID, x0 + t, x1 - t, y - .018, y + .018, mid - .04, mid + .04, mat)
    for a, c in ((z0 + t, mid - .04), (mid + .04, z1 - t)):
        n = max(3, int((c - a) / .052))
        h = (c - a) / n
        for k in range(n):
            z = a + h * k
            b.face([(x0 + t, y - .016, z), (x1 - t, y - .016, z),
                    (x1 - t, y + .014, z + h * 1.1), (x0 + t, y + .014, z + h * 1.1)], mat)
    b.face([(x0 + t, y + .015, z0), (x1 - t, y + .015, z0), (x1 - t, y + .015, z1), (x0 + t, y + .015, z1)], mat)


def surround(b, w, h, sill):
    b.box(ID, -w / 2 - .12, w / 2 + .12, -.035, .0, h, h + .2, "trim")
    b.box(ID, -w / 2 - .16, w / 2 + .16, -.075, .0, h + .2, h + .26, "trim")
    if sill:
        b.box(ID, -w / 2 - .1, w / 2 + .1, -.08, R, -.09, 0, "trim")


def window(kind, w, h, shutters):
    """kind : french | sash | casement ; shutters : none | open | closed"""
    b = MeshBuf()
    surround(b, w, h, kind != "french")
    x0, x1 = -w / 2, w / 2
    fl = .03 if kind == "french" else .8                 # sol de la pièce sous le bas de la vitre : porte-fenêtre ou allège
    if shutters == "closed":
        louvre(b, x0 + .01, -.005, .02, h - .01, .03)
        louvre(b, .005, x1 - .01, .02, h - .01, .03)
        pane(b, x0, x1, 0, h, R, fl)
        return b
    frame(b, x0, x1, 0, h, R - .07, R + .02, .055, "trim")
    pane(b, x0, x1, 0, h, R - .01, fl)
    bar = lambda a, c, z0, z1: b.box(ID, a, c, R - .035, R, z0, z1, "trim")
    if kind == "french":
        tr = h * .8                                     # imposte vitrée
        b.box(ID, x0, x1, R - .06, R, tr - .035, tr + .035, "trim")
        for k in (1, 2):
            x = x0 + w * k / 3
            bar(x - .012, x + .012, tr, h)
        for a, c in ((x0 + .05, -.004), (.004, x1 - .05)):
            frame(b, a, c, .02, tr - .03, R - .05, R, .07, "trim")
            b.box(ID, a + .07, c - .07, R - .04, R - .005, .08, tr * .3, "trim")
            m = (a + c) / 2
            bar(m - .011, m + .011, tr * .3, tr - .08)
            for k in range(1, 4):
                z = tr * .3 + (tr * .7 - .08) * k / 4
                bar(a + .06, c - .06, z - .011, z + .011)
    else:
        if kind == "sash":
            b.box(ID, x0, x1, R - .06, R, h / 2 - .03, h / 2 + .03, "trim")
            cols, rows = 3, 4
        else:
            b.box(ID, -.04, .04, R - .06, R, 0, h, "trim")
            cols, rows = 2, 3
        for k in range(1, cols):
            x = x0 + w * k / cols
            bar(x - .011, x + .011, 0, h)
        for k in range(1, rows):
            z = h * k / rows
            bar(x0, x1, z - .011, z + .011)
    if shutters in AJAR:
        for s, a in zip((-1, 1), AJAR[shutters]):
            k = len(b.v)
            louvre(b, *sorted((s * (w / 2 + .015), s * (w + .015))), .02, h - .01, -.045)
            swing(b, k, s * (w / 2 + .015), -.045, -s * a)
        for x in (x0 - .015, x1 + .015):
            for z in (h * .15, h * .5, h * .85):
                b.box(ID, x - .03, x + .03, -.07, 0, z - .03, z + .03, "iron")
    return b


def window_light(kind, w, h, shutters):
    """Même fenêtre en une cinquantaine de triangles, pour la vue interactive."""
    b = MeshBuf()
    b.box(ID, -w / 2 - .14, w / 2 + .14, -.06, 0, h, h + .25, "trim")
    if kind != "french":
        b.box(ID, -w / 2 - .1, w / 2 + .1, -.08, R, -.09, 0, "trim")
    if shutters == "closed":
        for a, c in ((-w / 2 + .01, -.006), (.006, w / 2 - .01)):
            b.box(ID, a, c, .01, .05, .02, h - .01, "paint")
        return b
    pane(b, -w / 2, w / 2, 0, h, R - .01, .03 if kind == "french" else .8)
    cols, rows = (3, 4) if kind == "sash" else (2, 3) if kind == "casement" else (4, 5)
    for k in range(cols + 1):
        x, t = -w / 2 + w * k / cols, .03 if k in (0, cols) or 2 * k == cols else .012
        b.wall(ID, x - t, x + t, 0, h, "trim", (1, 1, 1), R - .03)
    for k in range(rows + 1):
        z, t = h * k / rows, .03 if k in (0, rows) else .012
        b.wall(ID, -w / 2, w / 2, z - t, z + t, "trim", (1, 1, 1), R - .031)
    if shutters in AJAR:
        for s, a in zip((-1, 1), AJAR[shutters]):
            k = len(b.v)
            b.box(ID, *sorted((s * (w / 2 + .015), s * (w + .015))), -.065, -.025, .02, h - .01, "paint")
            swing(b, k, s * (w / 2 + .015), -.045, -s * a)
    return b


def door(w, h):
    b = MeshBuf()
    surround(b, w, h, False)
    x0, x1, tr = -w / 2, w / 2, h * .78
    frame(b, x0, x1, 0, h, R - .09, R + .02, .07, "trim")
    pane(b, x0, x1, tr, h, R - .01, tr + .03)
    b.box(ID, x0, x1, R - .07, R, tr - .05, tr + .03, "trim")
    b.box(ID, x0 + .06, x1 - .06, R - .05, R, .02, tr - .05, "paint")
    for a, c in ((x0 + .16, -.06), (.06, x1 - .16)):
        for z0, z1 in ((.2, tr * .38), (tr * .44, tr * .9)):
            frame(b, a, c, z0, z1, R - .075, R - .05, .035, "paint")
    b.frustum(Frame((x1 - .14, R - .08, tr * .42)), 0, 0, .03, .03, 0, .05, 8, "gold")
    b.box(ID, x0 - .1, x1 + .1, -.28, R, -.06, .03, "curb")
    return b


def shop_window(key):
    """Module de vitrine demandé par son nom : arch_shop5, shop_6..."""
    arche, nom = key.startswith("arch"), key.replace("arch_shop", "").replace("shop_", "")
    v = "abc".index(nom[-1]) if nom[-1] in "abc" else 0             # shop_5b, shop_5c : même genre, autre étalage, vitre lettrée
    k = int(nom.rstrip("abc"))
    b = arch_shop(k, v=v) if arche else shop(2., 2.95, k, v)
    if v:
        import ouvertures
        ouvertures.vitre_lettree(b, 2.1 if arche else 2., .72 if arche else .55, 2.2 if arche else 2.3, k, v)
    return b


def shop(w, h, kind=4, v=0):
    """Devanture droite : soubassement à panneaux, montants, étalage derrière la vitre."""
    b = MeshBuf()
    x0, x1, z0 = -w / 2, w / 2, .55
    b.box(ID, x0 - .12, x1 + .12, -.09, 0, h, h + .42, "paint")
    b.box(ID, x0 - .18, x1 + .18, -.17, 0, h + .42, h + .52, "trim")
    frame(b, x0, x1, 0, h, R - .12, R + .02, .08, "paint")
    b.wall(ID, x0, x1, z0, h, "shopglass", (1, 1, 1), R - .01)
    interior(b, x0, x1, h, 1.3, z0, random.Random(50 + kind + 100 * v), kind)
    b.box(ID, x0, x1, R - .08, R, .02, z0, "paint")
    for k in range(3):
        a = x0 + .12 + (w - .24) * k / 3
        frame(b, a + .04, a + (w - .24) / 3 - .04, .12, z0 - .06, R - .1, R - .08, .03, "paint")
    for k in (1, 2):
        x = x0 + w * k / 3
        b.box(ID, x - .03, x + .03, R - .09, R, z0, h, "paint")
    b.box(ID, x0, x1, R - .08, R, h * .78, h * .78 + .05, "paint")
    return b


def carriageway(w, h):
    """Passage cocher : grande porte à deux vantaux menant à la cour."""
    b = MeshBuf()
    x0, x1 = -w / 2, w / 2
    b.box(ID, x0 - .2, x0, -.06, 0, 0, h + .2, "trim")
    b.box(ID, x1, x1 + .2, -.06, 0, 0, h + .2, "trim")
    b.box(ID, x0 - .26, x1 + .26, -.1, 0, h, h + .28, "trim")
    for a, c in ((x0, -.01), (.01, x1)):
        b.box(ID, a, c, R - .05, R, .03, h, "paint")
        for k in range(3):
            z0 = .15 + (h - .2) * k / 3
            frame(b, a + .12, c - .12, z0, z0 + (h - .2) / 3 - .12, R - .085, R - .05, .05, "paint")
    for z in (h * .2, h * .75):
        b.box(ID, x0 + .02, -.15, R - .1, R - .085, z, z + .06, "iron")
        b.box(ID, .15, x1 - .02, R - .1, R - .085, z, z + .06, "iron")
    return b


def spiral(cx, cz, r0, r1, turns, a0, flip=1, n=15):
    return [(cx + flip * (r0 + (r1 - r0) * t) * math.cos(a0 + turns * TAU * t), 0,
             cz + (r0 + (r1 - r0) * t) * math.sin(a0 + turns * TAU * t)) for t in (k / n for k in range(n + 1))]


def ring(b, cx, cz, r, t, n=12, mat="ironp"):
    b.tube([(cx + r * math.cos(TAU * k / n), 0, cz + r * math.sin(TAU * k / n)) for k in range(n + 1)], t, mat)


def foliage(b, x, z, a, l, w, t=.012, mat="ironp"):
    """Feuille de fonte en relief, pointe dans la direction a."""
    c, s = math.cos(a), math.sin(a)
    P = lambda u, v, y: (x + u * c - v * s, y, z + u * s + v * c)
    for y in (-t, t):
        for k in (-1, 1):
            b.face([P(0, 0, y * 1.4), P(l * .35, k * w, y * .3), P(l * .62, k * w * .8, y * .3), P(l, 0, y * .2)], mat)


def rail():
    """Garde-corps en dentelle de fonte, 1 m de large : palmettes, rinceaux et crête."""
    b = MeshBuf()
    b.box(ID, 0, 1, -.035, .035, .93, .975, "ironp")
    b.box(ID, 0, 1, -.016, .016, .8, .82, "ironp")
    b.box(ID, 0, 1, -.02, .02, .07, .1, "ironp")
    for k in range(8):
        x = (k + .5) / 8
        ring(b, x, .875, .045, .007, 8)
        foliage(b, x, .97, math.pi / 2, .075, .022)                     # crête
    for c in (.125, .375, .625, .875):
        b.box(ID, c - .131, c - .119, -.01, .01, .07, .8, "ironp")
        ring(b, c, .45, .055, .01, 10)
        foliage(b, c, .45, 0, .04, .018); foliage(b, c, .45, math.pi, .04, .018)
        for s in (-1, 1):                                               # deux motifs en miroir
            z = lambda v: .45 + s * v
            b.tube([(c, 0, z(.055)), (c, 0, z(.34))], .008, "ironp")
            foliage(b, c, z(.2), s * math.pi / 2, .14, .032)
            for sx in (-1, 1):
                sp = [(c + sx * abs(x), 0, z(.08 + y)) for x, _, y in spiral(.058, .07, .05, .012, 1.15, -math.pi / 2, 1, 11)]
                b.tube(sp, .0075, "ironp")
                sp = [(c + sx * abs(x), 0, z(.24 + y)) for x, _, y in spiral(.062, .03, .045, .012, 1.1, math.pi / 2, 1, 11)]
                b.tube(sp, .007, "ironp")
                foliage(b, c + sx * .02, z(.17), (math.pi / 2 if s > 0 else -math.pi / 2) - sx * s * .9, .1, .024)
    return b


def rail_plain():
    b = MeshBuf()
    b.box(ID, 0, 1, -.03, .03, .93, .97, "ironp")
    b.box(ID, 0, 1, -.015, .015, .1, .125, "ironp")
    b.box(ID, 0, 1, -.015, .015, .78, .8, "ironp")
    for k in range(9):
        x = (k + .5) / 9
        b.box(ID, x - .008, x + .008, -.008, .008, .1, .95, "ironp")
        if k % 2 == 0:
            ring(b, x, .865, .05, .006, 8)
    return b


def frieze():
    b = MeshBuf()
    b.box(ID, 0, 1, -.02, .02, -.05, 0, "ironp")
    b.box(ID, 0, 1, -.012, .012, -.32, -.3, "ironp")
    for k in range(5):
        c = (k + .5) / 5
        ring(b, c, -.175, .05, .009, 10)
        for q in range(4):
            foliage(b, c, -.175, math.pi / 4 + math.pi / 2 * q, .115, .026)
        b.tube([(x, 0, z) for x, _, z in spiral(c - .075, -.175, .035, .01, 1.1, 0)], .007, "ironp")
        b.tube([(x, 0, z) for x, _, z in spiral(c + .075, -.175, .035, .01, 1.1, math.pi)], .007, "ironp")
        foliage(b, c, -.32, -math.pi / 2, .09, .04)
        b.tube([(c - .1, 0, -.31), (c - .05, 0, -.36), (c, 0, -.34), (c + .05, 0, -.36), (c + .1, 0, -.31)], .007, "ironp")
    return b


def post():
    """Montant ajouré en rinceaux, hauteur 1 (étiré à la hauteur d'étage)."""
    b = MeshBuf()
    for x in (-.125, .125):
        b.box(ID, x - .014, x + .014, -.014, .014, 0, 1, "ironp")
    for z in (0, .985):
        b.box(ID, -.15, .15, -.03, .03, z, z + .015, "ironp")
    n = 9
    for k in range(n):
        z0, s = k / n, 1 if k % 2 else -1
        pts = [(s * .1 * math.sin(math.pi * t), 0, z0 + t / n) for t in (q / 8 for q in range(9))]
        b.tube(pts, .009, "ironp")
        c = [(x, 0, z0 + .5 / n + (z - .5) * .3) for x, _, z in spiral(-s * .03, .5, .07, .015, 1.4, math.pi if s > 0 else 0, 1, 12)]
        b.tube(c, .008, "ironp")
        for q, a in ((.25, .7), (.75, -.7)):
            foliage(b, s * .1 * math.sin(math.pi * q), z0 + q / n, math.pi / 2 + s * (math.pi / 2 + a) if q < .5 else math.pi / 2 + s * a, .035, .02)
    return b


def column():
    b = MeshBuf()
    b.frustum(ID, 0, 0, .052, .045, 0, 1, 12, "ironp", smooth=True)
    b.frustum(ID, 0, 0, .1, .085, 0, .05, 8, "ironp")
    b.frustum(ID, 0, 0, .065, .065, .05, .07, 12, "ironp")
    b.frustum(ID, 0, 0, .05, .1, .955, .985, 12, "ironp")
    b.box(ID, -.1, .1, -.1, .1, .985, 1, "ironp")
    return b


def bracket():
    """Écoinçon en dentelle, sous la rive, des deux côtés du montant."""
    b = MeshBuf()
    arc = lambda a, r: (r * (1 - math.cos(a)) + .13, -1.0 + (1.0 - .02) * math.sin(a))
    for s in (-1, 1):
        q = [math.pi / 2 * k / 14 for k in range(15)]
        b.tube([(s * arc(a, .78)[0], 0, arc(a, .78)[1]) for a in q], .014, "ironp")
        b.tube([(s * (arc(a, .72)[0]), 0, arc(a, .72)[1] + .05) for a in q[2:12]], .008, "ironp")
        for k in range(1, 14, 2):                                         # feuilles pendant de l'arc
            x, z = arc(q[k], .78)
            foliage(b, s * x, z, -math.pi / 2 + s * .5 if s > 0 else -math.pi / 2 - .5, .06, .02)
        for cx, cz, r, t in ((.27, -.2, .12, 1.5), (.5, -.11, .075, 1.3), (.66, -.065, .04, 1.2), (.215, -.47, .075, 1.4), (.17, -.68, .04, 1.2), (.42, -.28, .05, 1.2)):
            b.tube(spiral(s * cx, cz, r, r * .18, t, math.pi, s), .0095, "ironp")
            for e in range(3):
                foliage(b, s * cx, cz, e * 2.1 + cx * 9, r * .75, r * .22)
    return b


def console():
    """Support de balcon scellé dans le mur."""
    b = MeshBuf()
    b.box(ID, -.02, .02, -1, 0, -.04, 0, "ironp")
    b.box(ID, -.02, .02, -.04, 0, -.75, 0, "ironp")
    b.tube([(0, -.03, -.73), (0, -.25, -.5), (0, -.6, -.16), (0, -.95, -.04)], .018, "ironp")
    b.tube([(0, -.26 + .13 * math.cos(TAU * k / 12), -.2 + .13 * math.sin(TAU * k / 12)) for k in range(13)], .012, "ironp")
    return b


def lantern_head(b, F, z, w, glass):
    if glass:
        b.frustum(F, 0, 0, w * .5, w * .78, z, z + w * 1.7, 4, glass, cap=False)
    for k in range(4):
        a = math.pi / 4 + math.pi / 2 * k
        b.tube([F.p(w * .5 * math.cos(a), w * .5 * math.sin(a), z),
                F.p(w * .79 * math.cos(a), w * .79 * math.sin(a), z + w * 1.7)], .012, "iron")
    b.frustum(F, 0, 0, w * .95, w * .25, z + w * 1.7, z + w * 2.35, 4, "iron")
    b.frustum(F, 0, 0, w * .2, .0, z + w * 2.35, z + w * 2.9, 8, "iron")
    b.frustum(F, 0, 0, w * .3, w * .55, z - w * .25, z, 4, "iron")


def street_lantern():
    b = MeshBuf()
    for r0, r1, z0, z1 in ((.2, .19, 0, .12), (.15, .11, .12, .75), (.12, .12, .75, .82),
                           (.065, .05, .82, 2.95), (.085, .085, 2.1, 2.16), (.05, .11, 2.95, 3.08)):
        b.frustum(ID, 0, 0, r0, r1, z0, z1, 12, "iron")
    b.tube([(-.36, 0, 2.75), (.36, 0, 2.75)], .016, "iron")
    lantern_head(b, ID, 3.15, .27, "lampglass")
    return b


def modern_lamp():
    b = MeshBuf()
    b.frustum(ID, 0, 0, .1, .06, 0, 8, 10, "iron", smooth=True)
    b.tube([(0, 0, 7.8), (0, -.8, 8.3), (0, -2.2, 8.4)], .05, "iron", n=8)
    b.box(ID, -.15, .15, -2.8, -2., 8.36, 8.46, "iron")
    b.box(ID, -.11, .11, -2.75, -2.05, 8.34, 8.36, "lampglass")
    return b


def gas_lamp():
    """Lanterne à gaz de façade : la lanterne PEND, par une courte chaîne, au crochet d'un bras en volute scellé au mur (elle se balance au vent dans Unreal : genre
    « lanterne » de tissus.py, pivot au crochet z = 0,58 m, axe de la lanterne en y = -0,3 m). Platine, bras et volute sont fixes ; seul ce qui pend, autour de l'axe, bouge."""
    b = MeshBuf()
    zb = .6                                                     # niveau du bras
    b.box(ID, -.06, .06, -.035, 0, zb - .2, zb + .22, "iron")   # platine au mur
    b.tube([(0, -.02, zb), (0, -.12, zb + .035), (0, -.23, zb + .03), (0, -.3, zb - .01)], .014, "iron")        # bras horizontal, retombant en crochet
    b.tube([(0, -.04, zb + .19), (0, -.1, zb + .12), (0, -.2, zb + .08), (0, -.24, zb + .05)], .009, "iron")    # volute au-dessus
    F = Frame((0, -.3, 0))
    for k in range(3):                                          # chaîne : trois maillons entre le crochet et le sommet de la lanterne
        b.box(F, -.006, .006, -.004, .004, .5 + k * .03, .52 + k * .03, "iron")
    lantern_head(b, F, 0, .17, None)
    b.frustum(F, 0, 0, .016, .03, .05, .11, 6, "flame")
    b.frustum(F, 0, 0, .03, .0, .11, .21, 6, "flame")
    return b


def sign():
    b = MeshBuf()
    b.tube([(0, 0, .42), (0, -1.05, .42)], .016, "iron")
    b.tube([(0, 0, .75), (0, -.8, .43)], .01, "iron")
    b.box(ID, -.025, .025, -1., -.15, -.28, .34, "sign")
    b.box(ID, -.03, .03, -.94, -.21, .0, .07, "trim")
    b.box(ID, -.03, .03, -.8, -.35, -.14, -.1, "trim")
    return b


def flag():
    b = MeshBuf()
    b.tube([(0, 0, 0), (0, -1.35, .95)], .014, "iron")
    pts = []
    for i in range(9):
        t = i / 8
        top = (0, -.45 - .9 * t, .32 + .63 * t)
        pts.append((top, (.07 * math.sin(t * 7) + .05, top[1] + .06, top[2] - .95 - .05 * math.sin(t * 5))))
    for (p, q), (r, s) in zip(pts, pts[1:]):
        b.face([q, s, r, p], "cloth")
    return b


def fern(seed, pot, fronds=58):
    rng, b = random.Random(seed), MeshBuf()
    z0 = 0.
    if pot:
        b.frustum(ID, 0, 0, .13, .19, 0, .32, 14, "terracotta")
        z0 = .32
    else:
        b.frustum(ID, 0, 0, .06, .19, -.16, .0, 12, "bark")
        for k in range(3):
            b.tube([(.18 * math.cos(2.1 * k), .18 * math.sin(2.1 * k), 0), (0, 0, .5)], .004, "iron")
    for _ in range(fronds):
        a, L, up = rng.uniform(0, TAU), rng.uniform(.34, .62), rng.uniform(.05, .34)
        ca, sa = math.cos(a), math.sin(a)
        q = lambda r, w, z: (r * ca - w * sa, r * sa + w * ca, z)
        prev = None
        for k in range(10):
            t = k / 9
            r = L * t * .85
            z = z0 + up * math.sin(t * 2.6) * 1.1 - (.22 if pot else .42) * t * t * L * 1.6
            if prev:
                w = .062 * math.sin(math.pi * min(1, t * .88 + .12))
                rm, zm = (prev[0] + r) / 2, (prev[1] + z) / 2
                for s in (-1, 1):
                    b.face([q(prev[0], 0, prev[1]), q(rm - .012, s * w, zm - .012), q(rm + .02, s * w * .9, zm - .016), q(r, 0, z)], "fern")
            prev = (r, z)
    return b


def tree(seed, height, spread, leaves, size=1., lod=False):
    """Chêne : charpente récursive, puis feuilles autour des rameaux."""
    rng, b = random.Random(seed), MeshBuf()
    tips = []

    def grow(p, d, L, r, lvl):
        pts, q = [p], p
        for _ in range(4):
            d = [x + rng.gauss(0, .13) for x in d]
            d[2] += .05 if lvl else 0
            n = math.sqrt(sum(x * x for x in d))
            d = [x / n for x in d]
            q = tuple(q[i] + d[i] * L / 4 for i in range(3))
            pts.append(q)
        if not lod:
            b.tube(pts, r, "bark", n=max(4, 11 - lvl * 2), r1=r * .62, smooth=True)
        elif lvl < 4:
            b.tube(pts[::2], r, "bark", n=6 if lvl == 0 else 3, r1=r * .62, smooth=True)
        if lvl >= 2:
            tips.extend(pts[2:] if lvl == 2 else pts[1:])
        if lvl == 5:
            return
        k = (4 if lvl == 0 else 3) if lvl < 3 else 2
        a0 = rng.uniform(0, TAU)
        for j in range(k):
            a, o = a0 + TAU * j / k + rng.uniform(-.4, .4), rng.uniform(.55, .95) * spread
            nd = [d[0] * .6 + math.cos(a) * o * .8, d[1] * .6 + math.sin(a) * o * .8, d[2] * .85 + (rng.uniform(.45, .9) if j == 0 else rng.uniform(-.1, .45))]
            grow(q if j or lvl else pts[3], nd, L * rng.uniform(.62, .82), r * .6, lvl + 1)

    grow((0, 0, -.1), [0, 0, 1], height * .3, height * .034, 0)
    for _ in range(leaves):
        p = rng.choice(tips)
        c = [p[i] + rng.gauss(0, .42 if i < 2 else .34) for i in range(3)]
        a, t, s = rng.uniform(0, TAU), rng.gauss(0, .75), rng.uniform(.05, .09) * size
        u = (math.cos(a) * s, math.sin(a) * s, math.sin(t) * s * .7)
        w = (-math.sin(a) * s * .48, math.cos(a) * s * .48, math.cos(t * 2) * s * .25)
        add = lambda m, k: tuple(c[i] + k * m[i] for i in range(3))
        b.face([add(u, -1), add(w, 1), add(u, 1), add(w, -1)], "leaf")
    return b


def palm(seed, h, lod=False):
    rng, b = random.Random(seed), MeshBuf()
    lean = rng.uniform(.2, .7)
    pts = [(lean * (k / 8) ** 2, 0, h * k / 8) for k in range(9)]
    b.tube(pts, .19, "palmbark", n=10, r1=.13, smooth=True)
    tx, _, tz = pts[-1]
    segs = 9 if lod else 38
    for i in range(26):
        a, el, L = i * 2.4 + rng.uniform(-.2, .2), rng.uniform(-.5, 1.05), rng.uniform(1.9, 2.6)
        ca, sa = math.cos(a), math.sin(a)
        q = lambda r, w, z: (tx + r * ca - w * sa, r * sa + w * ca, tz + z)
        spine = [(0., 0.)]
        for k in range(segs):
            e = el - 1.75 * ((k + 1) / segs) ** 1.5
            spine.append((spine[-1][0] + math.cos(e) * L / segs, spine[-1][1] + math.sin(e) * L / segs))
        for k in range(1, segs):                 # folioles étroites, souples, qui retombent
            t = k / segs
            if t < .14:
                continue
            (r0, z0), (r1, z1) = spine[k], spine[k + 1]
            cr, cz = (r1 - r0) * segs / L, (z1 - z0) * segs / L
            l = (.62 * math.sin(math.pi * min(1., .16 + t * .8)) + .06) * rng.uniform(.85, 1.1)
            w = .075 if lod else .017
            for s in (-1, 1):
                d = rng.uniform(.16, .42)
                m = (r0 + cr * l * .3, s * l * .48, z0 + cz * l * .3 + .02)
                e = (r0 + cr * l * .62, s * l * .78, z0 + cz * l * .62 - d * l)
                b.face([q(r0 - w * cr, 0, z0 - w * cz), q(r0 + w * cr, 0, z0 + w * cz), q(m[0] + w * cr, m[1], m[2] + w * cz), q(m[0] - w * cr, m[1], m[2] - w * cz)], "palmleaf")
                b.face([q(m[0] - w * cr, m[1], m[2] - w * cz), q(m[0] + w * cr, m[1], m[2] + w * cz), q(*e)], "palmleaf")
        if not lod:
            b.tube([q(r, 0, z) for r, z in spine[::3]], .02, "palmleaf", n=4, r1=.004)
    return b


def grass(seed):
    rng, b = random.Random(seed), MeshBuf()
    for _ in range(420):
        x, y, a, h = rng.uniform(-.5, .5), rng.uniform(-.5, .5), rng.uniform(0, TAU), rng.uniform(.035, .085)
        w, l, c, s = .0035, rng.uniform(0, .04), math.cos(a), math.sin(a)
        b.face([(x - w * c, y - w * s, 0), (x + w * c, y + w * s, 0), (x - s * l, y + c * l, h)], "blade")
    return b


def hedge(seed, leaves=9000, size=1.):
    """Buis taillé, 1 m de long : rameaux sombres au cœur, trois épaisseurs de feuilles, arêtes arrondies par la repousse, jeunes pousses qui dépassent."""
    rng, b = random.Random(seed), MeshBuf()
    b.box(ID, -.44, .44, -.09, .09, .04, .44, "bark", shade("#4a3524", .3))
    ph = [rng.uniform(0, TAU) for _ in range(4)]
    for i in range(leaves):
        e = 1 - abs(rng.gauss(0, .13)) if i % 3 else rng.uniform(.72, .9)          # profondeur : 1 = surface de taille
        x, a = rng.uniform(-.5, .5), rng.uniform(-.12, math.pi + .12)
        # section en rectangle arrondi (superellipse), un peu bombée et irrégulière
        ca, sa = math.cos(a), math.sin(a)
        r = (abs(ca) ** 5 + abs(sa) ** 5) ** -.2
        bosse = 1 + .035 * math.sin(TAU * x + ph[0]) + .03 * math.sin(TAU * 2 * x + 3 * a + ph[1]) + .025 * math.sin(5 * a + ph[2])
        y, z = .27 * r * ca * e * bosse, .1 + .5 * r * sa * e * bosse
        if ca * ca > .5 and rng.random() < .5:
            z = rng.uniform(.01, .5)                                               # flancs garnis jusqu'au sol
        if i % 11 == 0:                                                            # bouts : la haie s'arrête parfois sur une allée
            x, y, z = rng.choice((-1, 1)) * rng.uniform(.44, .52), rng.uniform(-.25, .25), rng.uniform(.02, .58)
        if i % 60 == 0:
            z += rng.uniform(.02, .07) * (sa > .7)                                 # pousses de l'année
        z = max(z, .012)
        g, s, t = rng.uniform(0, TAU), size * rng.uniform(.013, .026), rng.uniform(-.9, .9)
        c, n, p = s * math.cos(g), s * math.sin(g), s * rng.uniform(-.25, .25)
        b.face([(x - c, y - n, z - s * t), (x + n * .5, y - c * .5, z + p), (x + c, y + n, z + s * t), (x - n * .5, y + c * .5, z - p)], "leaf")
    return b


def fence():
    """Grille de square, travée de 2 m."""
    b = MeshBuf()
    b.box(ID, 0, 2, -.16, .16, 0, .42, "curb")
    for z in (.55, 1.75):
        b.box(ID, 0, 2, -.02, .02, z, z + .045, "iron")
    for k in range(14):
        x = (k + .5) / 7
        b.box(ID, x - .011, x + .011, -.011, .011, .42, 2., "iron")
        b.frustum(Frame((x, 0, 2.)), 0, 0, .028, 0, 0, .13, 4, "iron")
    b.box(ID, -.05, .05, -.05, .05, .42, 2.15, "iron")
    b.frustum(Frame((0, 0, 2.15)), 0, 0, .075, 0, 0, .2, 6, "iron")
    return b


def gate_post():
    """Pilier de fonte ajouré de Jackson Square, coiffé d'une lanterne."""
    b = MeshBuf()
    m = "iron"
    for w, z0, z1 in ((.42, 0, .12), (.37, .12, .3), (.33, .3, .42), (.27, .42, 2.75), (.31, 2.75, 2.82), (.36, 2.82, 2.9), (.41, 2.9, 3.), (.34, 3., 3.08)):
        b.box(ID, -w, w, -w, w, z0, z1, m)
    for k in range(4):
        F = ID.at(0, 0, 0, math.pi / 2 * k)
        for x in (-.245, .205):                                  # cadre, motifs en relief
            b.box(F, x, x + .04, -.3, -.27, .46, 2.72, m)
        for z in (.46, 1.0, 1.9, 2.68):
            b.box(F, -.245, .245, -.3, -.27, z, z + .04, m)
        for z, n in ((1.07, 3), (1.97, 3)):
            for q in range(n):
                c = z + .12 + q * .25
                G = F.at(0, -.285)
                for s in (-1, 1):
                    b.tube([G.p(*p) for p in spiral(s * .09, c, .085, .02, 1.3, math.pi / 2, s)], .012, m)
                b.tube([G.p(0, 0, c - .1), G.p(0, -.02, c), G.p(0, 0, c + .1)], .018, m)
        ring_ = [F.p(.13 * math.cos(TAU * q / 14), -.29, .73 + .17 * math.sin(TAU * q / 14)) for q in range(15)]
        b.tube(ring_, .016, m)
        for s in (-1, 1):                                        # volutes d'amortissement
            b.tube([F.at(0, 0, 0, math.pi / 4).p(x, 0, z) for x, z in ((s * .42, 3.08), (s * .4, 3.22), (s * .26, 3.24), (s * .2, 3.4), (s * .07, 3.5))], .028, m)
    for r0, r1, z0, z1 in ((.13, .07, 3.08, 3.3), (.07, .05, 3.3, 3.6), (.09, .09, 3.6, 3.66), (.045, .038, 3.66, 4.55), (.07, .07, 4.2, 4.25), (.04, .1, 4.55, 4.68)):
        b.frustum(ID, 0, 0, r0, r1, z0, z1, 12, m)
    b.tube([(-.2, 0, 4.4), (.2, 0, 4.4)], .013, m)
    lantern_head(b, ID, 4.75, .25, "lampglass")
    return b


def gate_leaf():
    """Vantail de grille, 1 m de large."""
    b = MeshBuf()
    for x in (0, .96):
        b.box(ID, x, x + .04, -.02, .02, .06, 2.45, "iron")
    for z in (.1, .62, 1.9, 2.15):
        b.box(ID, 0, 1, -.016, .016, z, z + .04, "iron")
    for k in range(8):
        x = (k + .5) / 8
        b.box(ID, x - .009, x + .009, -.009, .009, .1, 2.4, "iron")
        b.frustum(Frame((x, 0, 2.4)), 0, 0, .024, 0, 0, .13, 4, "iron")
        if k % 2:
            ring(b, x - .0625, .37, .055, .008, 10, "iron")
            ring(b, x - .0625, 2.04, .05, .008, 10, "iron")
    return b


def banana(seed, lod=False):
    """Touffe de bananiers : faux troncs et grandes feuilles arquées, déchirées par le vent."""
    rng, b = random.Random(seed), MeshBuf()
    for _ in range(5):
        x0, y0, h = rng.uniform(-.55, .55), rng.uniform(-.55, .55), rng.uniform(1.5, 3.2)
        lx, ly = rng.uniform(-.25, .25), rng.uniform(-.25, .25)
        pts = [(x0 + lx * t * t, y0 + ly * t * t, h * t) for t in (k / 5 for k in range(6))]
        b.tube(pts, .12, "husk", n=5 if lod else 10, r1=.07, smooth=True)
        tx, ty, tz = pts[-1]
        for i in range(9):
            a, el, L = i * 2.4 + rng.uniform(-.4, .4), rng.uniform(.35, 1.35), rng.uniform(1.4, 2.2)
            dead = i == 0 and h > 1.5
            if dead:
                el, L = -.5, 1.2
            ca, sa = math.cos(a), math.sin(a)
            n = 6 if lod else 22
            droop, W, tilt = rng.uniform(.5, 1.05), rng.uniform(.19, .26), rng.uniform(-.5, .5)
            spine = []
            for k in range(n + 1):
                t = k / n
                e = el - droop * 1.9 * t * t
                if k == 0:
                    r, z = 0., 0.
                else:
                    r, z = spine[-1][0] + math.cos(e) * L / n, spine[-1][1] + math.sin(e) * L / n
                spine.append((r, z))
            q = lambda r, w, z: (tx + r * ca - w * sa, ty + r * sa + w * ca, tz + z)
            wid = lambda t: 0. if t < .14 else W * min(1., (t - .14) * 5.5) ** .6 * (1 - max(0, t - .55) / .45 * .999) ** .55
            mat = "husk" if dead else "banana"
            for s in (-1, 1):
                fold = rng.uniform(.1, .5)
                for k in range(n):
                    w0, w1 = wid(k / n), wid((k + 1) / n)
                    if w1 < .01 and w0 < .01:
                        continue
                    if rng.random() < .24:                       # lanière détachée : elle pend davantage
                        fold = rng.uniform(.1, .95)
                    (r0, z0), (r1, z1) = spine[k], spine[k + 1]
                    g = .016 if not lod and rng.random() < .4 else 0
                    m0, m1 = w0 * .5, w1 * .5
                    b.face([q(r0, 0, z0), q(r1 - g, 0, z1), q(r1 - g, s * m1, z1 + .35 * m1 - fold * m1 * .5), q(r0, s * m0, z0 + .35 * m0 - fold * m0 * .5)], mat, smooth=True)
                    b.face([q(r0, s * m0, z0 + .35 * m0 - fold * m0 * .5), q(r1 - g, s * m1, z1 + .35 * m1 - fold * m1 * .5),
                            q(r1 - g, s * w1 * .95, z1 - fold * w1), q(r0, s * w0 * .95, z0 - fold * w0)], mat, smooth=True)
            if not lod:
                b.tube([q(r, 0, z - .008) for r, z in spine[::2]], .022, mat, n=5, r1=.005, smooth=True)
    return b


def fan_leaf(b, q, rng, r, n, mat):
    """Feuille en éventail : n segments raides, pliés, aux pointes souples. q(x, y, z) place la feuille."""
    for k in range(n):
        a = (k + .5) / n * 4.5 - 2.25
        l = r * (1 - .16 * abs(a) / 2.25) * rng.uniform(.9, 1.05)
        ca, sa, w = math.cos(a), math.sin(a), r * 2.25 / n * 1.05
        dr = rng.uniform(.02, .16) * r
        m = .58 * l
        b.face([q(.02 * ca, .02 * sa, 0), q(m * ca + w * .55 * sa, m * sa - w * .55 * ca, .02), q(l * ca, l * sa, -dr), q(m * ca - w * .55 * sa, m * sa + w * .55 * ca, -.015)], mat)


def palm_clump(seed, lod=False):
    """Palmiers nains en bouquet : plusieurs stipes courbes et hirsutes partant d'une même souche."""
    rng, b = random.Random(seed), MeshBuf()
    rs = random.Random(seed + 70)                                 # souche basse et brune, gaines sèches couchées autour
    b.frustum(ID, 0, 0, .62, .3, -.05, .2, 14, "bark", shade("#4a3524", .5), smooth=True)
    for _ in range(0 if lod else 700):
        g, r, l = rs.uniform(0, TAU), .75 * math.sqrt(rs.random()), rs.uniform(.08, .26)
        c, d, z, e = math.cos(g), math.sin(g), .02 + .2 * max(0, 1 - r / .62), rs.uniform(-.7, .7)
        b.face([(r * c - .016 * d, r * d + .016 * c, z), (r * c + .016 * d, r * d - .016 * c, z),
                ((r + l) * c - e * l * d, (r + l) * d + e * l * c, max(.015, z + rs.uniform(-.06, .1)))], "husk")
    n = 8
    for i in range(n):
        a = TAU * i / n + rng.uniform(-.25, .25)
        H, out = rng.uniform(2.2, 5.2), rng.uniform(.9, 3.2)
        ca, sa = math.cos(a), math.sin(a)
        pts = []
        for k in range(13):
            t = k / 12
            r = .25 + out * (1 - (1 - t) ** 2.1)
            pts.append((r * ca - .15 * math.sin(3 * t) * sa, r * sa + .15 * math.sin(3 * t) * ca, .1 + H * (.35 * t + .65 * t * t)))
        b.tube(pts, .12, "palmbark", n=6 if lod else 12, r1=.11, smooth=True)
        if not lod:                                              # manchon de gaines mortes
            for _ in range(520):
                t = rng.uniform(.38, 1.) ** .8
                k = min(11, int(t * 12))
                f = t * 12 - k
                p = [pts[k][j] + (pts[k + 1][j] - pts[k][j]) * f for j in range(3)]
                g, l, R0 = rng.uniform(0, TAU), rng.uniform(.1, .24), .1 + .07 * t
                c, d = math.cos(g), math.sin(g)
                e = rng.uniform(.08, .16)
                b.face([(p[0] + R0 * c - .022 * d, p[1] + R0 * d + .022 * c, p[2]), (p[0] + R0 * c + .022 * d, p[1] + R0 * d - .022 * c, p[2]),
                        (p[0] + (R0 + e) * c, p[1] + (R0 + e) * d, p[2] + l * rng.choice((-.6, .5, 1)))], "husk")
        tx, ty, tz = pts[-1]
        for j in range(16 if lod else 44):
            g, el = j * 2.4 + rng.uniform(-.2, .2), rng.uniform(-.75, 1.4)
            dead = el < -.55
            pl = rng.uniform(.32, .6)
            cg, sg, ce, se = math.cos(g), math.sin(g), math.cos(el), math.sin(el)
            roll = rng.uniform(-.5, .5)
            def q(x, y, z, cg=cg, sg=sg, ce=ce, se=se, pl=pl, roll=roll):
                y, z = y * math.cos(roll) - z * math.sin(roll), y * math.sin(roll) + z * math.cos(roll)
                x += pl
                r_, h_ = x * ce - z * se, x * se + z * ce - .1 * x * x
                return (tx + r_ * cg - y * sg, ty + r_ * sg + y * cg, tz + h_)
            b.tube([q(-pl, 0, 0), q(0, 0, 0)], .011, "palmleaf", n=3)
            fan_leaf(b, q, rng, rng.uniform(.42, .6), 7 if lod else 26, "husk" if dead else "palmleaf")
    return b


def flower(b, rng, x, y, z, r, col, petals=5):
    t0, ax, ay = rng.uniform(0, 6), rng.gauss(0, .35), rng.gauss(0, .35)
    for k in range(petals):
        a = t0 + TAU * k / petals
        P = lambda q, e: (x + r * q * math.cos(a + e), y + r * q * math.sin(a + e), z + r * q * (ax * math.cos(a + e) + ay * math.sin(a + e)) + r * .25 * q)
        b.face([P(.08, 0), P(.75, -.5), P(1., 0), P(.75, .5)], "clothc", col)
    b.frustum(Frame((x, y, z)), 0, 0, r * .16, 0, 0, r * .2, 5, "clothc", "#d9b22e", cap=False)


def flowerbed(seed):
    """Plate-bande blanche, 1 m sur 0,8."""
    rng, b = random.Random(seed), MeshBuf()
    for _ in range(1500):
        x, y = rng.uniform(-.5, .5), rng.uniform(-.4, .4)
        h = .34 * (1 - (y / .46) ** 4)
        z, a, s = rng.uniform(.25, 1) * h, rng.uniform(0, TAU), rng.uniform(.02, .042)
        c, n, t = s * math.cos(a), s * math.sin(a), rng.uniform(-.6, .6)
        b.face([(x - c, y - n, z - s * t), (x + n * .5, y - c * .5, z), (x + c, y + n, z + s * t), (x - n * .5, y + c * .5, z)], "leaf")
    for _ in range(210):
        x, y = rng.uniform(-.5, .5), rng.uniform(-.4, .4)
        flower(b, rng, x, y, .34 * (1 - (y / .46) ** 4) + rng.uniform(-.04, .05), rng.uniform(.022, .034), rng.choice(("#f4f2ea", "#f4f2ea", "#ece8dc")))
    return b


def rosebush(seed):
    rng, b = random.Random(seed), MeshBuf()
    tips = []
    for _ in range(26):
        a, h, o = rng.uniform(0, TAU), rng.uniform(.5, 1.05), rng.uniform(.1, .48)
        pts = [(o * t * math.cos(a), o * t * math.sin(a), h * t ** .9) for t in (0, .33, .66, 1)]
        b.tube(pts, .008, "bark", n=3)
        tips.append(pts)
    for _ in range(1500):
        p = rng.choice(tips)
        q = p[rng.choice((1, 2, 2, 3, 3))]
        x, y, z = (q[i] + rng.gauss(0, .075) for i in range(3))
        a, s, t = rng.uniform(0, TAU), rng.uniform(.018, .034), rng.uniform(-.8, .8)
        c, n = s * math.cos(a), s * math.sin(a)
        b.face([(x - c, y - n, z - s * t), (x + n * .6, y - c * .6, z), (x + c, y + n, z + s * t), (x - n * .6, y + c * .6, z)], "leaf")
    for p in tips:
        x, y, z = p[3]
        col = rng.choice(("#b3173a", "#c9264e", "#8e1230", "#d0476a"))
        for lv in range(3):
            flower(b, rng, x, y, z + .02 + .012 * lv, .05 - .013 * lv, col, 6)
    return b


def urn():
    """Vasque de fonte sur piédouche, garnie."""
    b = MeshBuf()
    b.box(ID, -.36, .36, -.36, .36, 0, .5, "stone_smooth", "#8b877d")
    prof = [(.3, .5), (.3, .56), (.2, .62), (.1, .74), (.08, .86), (.14, .94), (.3, 1.), (.46, 1.12), (.52, 1.3), (.5, 1.42), (.6, 1.5), (.6, 1.54), (.48, 1.5), (.1, 1.45)]
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        b.frustum(ID, 0, 0, r0, r1, z0, z1, 32, "iron", smooth=True, cap=False)
    for s in (-1, 1):
        b.tube([(s * .5, 0, 1.2), (s * .72, 0, 1.28), (s * .74, 0, 1.5), (s * .58, 0, 1.52)], .025, "iron", n=6, smooth=True)
    rng = random.Random(3)
    for _ in range(900):
        a, r = rng.uniform(0, TAU), .5 * math.sqrt(rng.random())
        x, y, z = r * math.cos(a), r * math.sin(a), 1.5 + (.55 - r * .7) * rng.uniform(.3, 1)
        s, t, g = rng.uniform(.025, .05), rng.uniform(-.8, .8), rng.uniform(0, TAU)
        c, n = s * math.cos(g), s * math.sin(g)
        b.face([(x - c, y - n, z - s * t), (x + n * .5, y - c * .5, z), (x + c, y + n, z + s * t), (x - n * .5, y + c * .5, z)], "leaf")
    for _ in range(90):
        a, r = rng.uniform(0, TAU), .52 * math.sqrt(rng.random())
        flower(b, rng, r * math.cos(a), r * math.sin(a), 1.53 + (.55 - r * .7), .035, rng.choice(("#e0a92a", "#d9c13a", "#c9264e")))
    return b


def dormer_arch():
    """Lucarne cintrée des combles du Cabildo : encadrement crème à volutes, petit bois blanc."""
    b = MeshBuf()
    w, zs = .62, 1.35
    b.arch_wall(ID, -.95, .95, 0, 2.35, [(0, 2 * w, .12, zs)], "paint", (1, 1, 1), .12)
    b.arch_fill(ID, 0, 2 * w, .12, zs, .1, "pane", (2 * w, zs + w - .12, .1))
    for k in range(1, 4):
        x = -w + 2 * w * k / 4
        b.box(ID, x - .016, x + .016, .04, .1, .12, zs + math.sqrt(max(0, w * w - x * x)), "paint")
    for k in range(1, 5):
        z = .12 + (zs - .12) * k / 4
        b.box(ID, -w, w, .04, .1, z - .014, z + .014, "paint")
    pt = lambda r, a, d: (-r * math.cos(a), d, 1.62 + r * math.sin(a))
    for k in range(14):                                          # couronnement cintré
        a, e = math.pi * k / 14, math.pi * (k + 1) / 14
        for r0, r1, d in ((.86, 1.02, -.16), (.74, .86, -.08)):
            b.face([pt(r0, a, d), pt(r0, e, d), pt(r1, e, d), pt(r1, a, d)], "paint")
            b.face([pt(r1, a, d), pt(r1, e, d), pt(r1, e, 1.6), pt(r1, a, 1.6)], "paint" if r1 < 1 else "roofi")
    for s in (-1, 1):
        b.tube(spiral(s * 1.08, .24, .2, .03, 1.2, math.pi / 2, s), .06, "paint", n=6)
        b.box(ID, *sorted((s * .95, s * 1.1)), -.06, .1, .3, 1.5, "paint")
        b.wall(Frame((s * .95, 0, 0), (0, 1)), 0, 2.2, 0, 1.75, "paint", (1, 1, 1))
        b.wall(Frame((s * .95, 2.2, 0), (0, -1)), 0, 2.2, 0, 1.75, "paint", (1, 1, 1))
    b.box(ID, -1.1, 1.1, -.12, .1, 0, .1, "paint")
    return b


def arched(b, w, h, leaf):
    """Cadre cintré commun : montants, imposte en éventail, vitrage. Renvoie la hauteur de naissance de l'arc."""
    r_, zs = w / 2, h - w / 2
    for wd, t, out in ((w, .13, .03), (w + .26, .035, .06)):
        for m in (b,):
            n0 = len(b.mat)
            band(b, ID, 0, wd, 0, zs, 0, t, out, (1, 1, 1))
            k = b.mats.setdefault("trim", len(b.mats))
            for q in range(n0, len(b.mat)):
                b.mat[q] = k
    y0, y1 = R - .08, R
    for s in (-1, 1):
        b.box(ID, *sorted((s * r_, s * (r_ - .06))), y0, y1, 0, zs, leaf)
    n = 16
    P = lambda rr, a, y: (-rr * math.cos(a), y, zs + rr * math.sin(a))
    for k in range(n):
        a, e = math.pi * k / n, math.pi * (k + 1) / n
        b.face([P(r_ - .06, a, y0), P(r_ - .06, e, y0), P(r_, e, y0), P(r_, a, y0)], leaf)
        b.face([P(r_ - .06, e, y0), P(r_ - .06, a, y0), P(r_ - .06, a, y1), P(r_ - .06, e, y1)], leaf)
        b.face([P(.18 * r_, a, y0 + .02), P(.18 * r_, e, y0 + .02), P(.26 * r_, e, y0 + .02), P(.26 * r_, a, y0 + .02)], leaf)
    b.box(ID, -r_, r_, y0 - .02, y1, zs - .05, zs + .05, leaf)
    for k in range(1, 6):
        a = math.pi * k / 6
        b.tube([P(.2 * r_, a, y0 + .03), P(r_ - .04, a, y0 + .03)], .012, leaf)
    b.face([P(r_, math.pi * k / n, y1 - .01) for k in range(n + 1)], "shopglass")
    return zs


def arch_door(w=1.3, h=3.25):
    """Porte-fenêtre cintrée à deux vantaux vitrés."""
    b = MeshBuf()
    zs = arched(b, w, h, "trim")
    for a, c in ((-w / 2 + .06, -.005), (.005, w / 2 - .06)):
        frame(b, a, c, .02, zs - .05, R - .07, R - .02, .085, "trim")
        b.box(ID, a + .08, c - .08, R - .06, R - .03, .1, .75, "trim")
        frame(b, a + .12, c - .12, .16, .69, R - .075, R - .06, .025, "trim")
        b.box(ID, a + .08, c - .08, R - .065, R - .025, .75, .82, "trim")
        for k in (1, 2, 3):
            z = .82 + (zs - 1.) * k / 4
            b.box(ID, a + .08, c - .08, R - .06, R - .03, z - .012, z + .012, "trim")
        m = (a + c) / 2
        b.box(ID, m - .012, m + .012, R - .06, R - .03, .82, zs - .1, "trim")
        b.wall(ID, a + .06, c - .06, .8, zs - .08, "shopglass", (1, 1, 1), R - .04)
    b.frustum(Frame((.06, R - .1, 1.05)), 0, 0, .022, .022, 0, .12, 8, "gold")
    b.box(ID, -w / 2 - .1, w / 2 + .1, -.2, R, -.08, .02, "curb")
    interior(b, -w / 2, w / 2, h, 1.4, 0, random.Random(5), 4)
    return b


def interior(b, x0, x1, h, D, z0, rng, kind):
    """Petit décor derrière la vitre : murs chauds, plafond lumineux, rayonnages garnis."""
    wall = rng.choice(("#b08a5a", "#c9b48c", "#8c5a44", "#6f7f78", "#d8ccb4"))
    y0, y1 = R, R + D
    # le mur du fond est une fenêtre sur une boutique plus profonde (matériau « boutique », même méthode que « pane ») :
    # rayonnages, comptoir, plafonniers et carrelage au-delà des étalages. Col : largeur, hauteur, genre de boutique + couleur de mur (numéro dans MURS, dixièmes)
    wi = {"#b08a5a": 7, "#c9b48c": 1, "#8c5a44": 4, "#6f7f78": 8, "#d8ccb4": 0}[wall]
    b.face([(x0 - .3, y1, 0), (x1 + .3, y1, 0), (x1 + .3, y1, h + .1), (x0 - .3, y1, h + .1)], "boutique", (x1 - x0 + .6, h + .1, kind + (wi + .5) / 10),
           uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    for x, s in ((x0 - .3, 1), (x1 + .3, -1)):
        q = [(x, y0, 0), (x, y1, 0), (x, y1, h + .1), (x, y0, h + .1)]
        b.face(q, "display", shade(wall, .4))
    b.face([(x0 - .3, y0, z0 + .01), (x1 + .3, y0, z0 + .01), (x1 + .3, y1, z0 + .01), (x0 - .3, y1, z0 + .01)], "display", "#4a3220")
    b.face([(x0 - .3, y1, h + .1), (x1 + .3, y1, h + .1), (x1 + .3, y0, h + .1), (x0 - .3, y0, h + .1)], "display", "#c9b899")
    for x in (x0 + .3, 0, x1 - .3):
        b.frustum(Frame((x, y0 + D * .45, 0)), 0, 0, .03, .09, h - .45, h - .25, 10, "lampglass")
        b.tube([(x, y0 + D * .45, h - .25), (x, y0 + D * .45, h + .1)], .006, "iron")
    gay = ("#b3243c", "#d89a22", "#2b7a4b", "#3a4fa0", "#7a2f8f", "#e6dfcf", "#d4572c", "#1f8c96", "#e2c14a", "#c96a8f")
    if kind == 4:                                               # simple fond de boutique
        for k in range(3):
            z = .9 + .6 * k
            b.box(ID, x0, x1, y1 - .3, y1 - .02, z, z + .03, "display", "#5a3d26")
            for i in range(7):
                x = x0 + (x1 - x0) * (i + .5) / 7
                b.box(ID, x - .05, x + .05, y1 - .22, y1 - .1, z + .03, z + rng.uniform(.12, .4), "display", rng.choice(gay))
        return
    W = x1 - x0
    if kind > 4:
        from commerce import window_display
        return window_display(b, x0, x1, h, D, z0, rng, kind)
    if kind == 0:                                               # masques, colliers et boas
        for k in range(3):
            z = z0 + .12 + .5 * k
            b.box(ID, x0, x1, y0 + .25 + .22 * k, y0 + .5 + .22 * k, z - .03, z, "display", "#3a2416")
            for i in range(6):
                x, c = x0 + W * (i + .5) / 6, rng.choice(gay)
                y = y0 + .3 + .22 * k
                b.frustum(Frame((x, y + .05, 0)), 0, 0, .05, .02, z, z + .18, 8, "display", "#2a2320")
                n = 10
                b.face([(x + .13 * math.cos(TAU * q / n), y, z + .28 + .075 * math.sin(TAU * q / n)) for q in range(n)], "display", c)
                for s in (-1, 1):
                    b.face([(x + s * .05 + .028 * math.cos(TAU * q / 8), y - .004, z + .28 + .016 * math.sin(TAU * q / 8)) for q in range(8)], "display", "#14100e")
                for q in range(9):                              # plumes
                    a = .5 + 2.1 * q / 8
                    b.face([(x + .03 * math.cos(a), y + .004, z + .33), (x + .2 * math.cos(a + .08), y + .004, z + .32 + .2 * math.sin(a + .08)), (x + .25 * math.cos(a), y + .004, z + .32 + .26 * math.sin(a)),
                            (x + .2 * math.cos(a - .08), y + .004, z + .32 + .2 * math.sin(a - .08))], "display", rng.choice((c, rng.choice(gay))))
    elif kind == 1:                                             # bouteilles et bocaux
        for k in range(4):
            z = z0 + .1 + .46 * k
            b.box(ID, x0, x1, y0 + .3 + .1 * k, y0 + .55 + .1 * k, z - .03, z, "display", "#5a3d26")
            for i in range(13):
                x, c = x0 + W * (i + .5) / 13, rng.choice(("#2f5a35", "#7a3d14", "#b98a3a", "#8c1f24", "#d9c79a", "#23332c"))
                F, e = Frame((x, y0 + .4 + .1 * k, z)), rng.uniform(.17, .24)
                b.frustum(F, 0, 0, .036, .036, 0, e, 9, "display", c, smooth=True)
                b.frustum(F, 0, 0, .036, .013, e, e + .05, 9, "display", c, smooth=True)
                b.frustum(F, 0, 0, .013, .014, e + .05, e + .13, 8, "display", "#1c1a18")
                b.frustum(F, 0, 0, .0372, .0372, e * .3, e * .7, 9, "display", "#efe6cf", cap=False)
    elif kind == 2:                                             # tableaux
        for i in range(5):
            w, hh = rng.uniform(.3, .55), rng.uniform(.35, .7)
            x, z, y = x0 + W * (i + .5) / 5, z0 + rng.uniform(.35, 1.3), y0 + rng.uniform(.5, D - .1)
            painting(b, ID.at(x, y, z), w, hh, rng, "display")
    else:                                                       # vêtements et chapeaux
        for i in range(4):
            x, c, y = x0 + W * (i + .5) / 4, rng.choice(gay), y0 + .4 + .25 * (i % 2)
            F = Frame((x, y, z0))
            for r0, r1, a, e in ((.16, .17, .55, .8), (.17, .2, .8, 1.05), (.2, .19, 1.05, 1.2), (.19, .06, 1.2, 1.28), (.05, .05, 1.28, 1.36)):
                b.frustum(F, 0, 0, r0, r1, a, e, 14, "display", c, smooth=True)
            b.frustum(F, 0, 0, .015, .015, 0, .55, 6, "iron")
            b.frustum(F, 0, 0, .2, .2, 1.4, 1.41, 18, "display", "#c8ab74")
            b.frustum(F, 0, 0, .1, .09, 1.41, 1.52, 16, "display", "#c8ab74", smooth=True)
            for q in range(5):
                b.box(ID, x - .2 + .09 * q, x - .13 + .09 * q, y - .22, y - .1, z0 + .02, z0 + rng.uniform(.08, .25), "display", rng.choice(gay))


def painting(b, F, w, h, rng, mat="clothc"):
    """Toile encadrée. L'image est peinte par le matériau « toile » (« toilev » en vitrine, éclairé) : bayou, rue créole,
    jazzman ou abstraction selon la graine portée par la couleur de la face (r = graine, g = largeur/hauteur)."""
    b.box(F, -w / 2, w / 2, 0, .03, -h / 2, h / 2, mat, rng.choice(("#2a211a", "#b08d3f", "#e8e2d2", "#5a3a22")))
    iw, ih = w - .07, h - .07
    P = lambda s, z: F.p(s, -.003, z)
    b.face([P(-iw / 2, -ih / 2), P(iw / 2, -ih / 2), P(iw / 2, ih / 2), P(-iw / 2, ih / 2)], "toilev" if mat == "display" else "toile",
           (rng.random(), iw / ih, 0.), uv=[(0, 0), (1, 0), (1, 1), (0, 1)])


def arch_shop(kind, w=2.1, h=3.25, v=0):
    """Vitrine cintrée crème sur soubassement à panneaux."""
    b = MeshBuf()
    zs = arched(b, w, h, "trim")
    zb = .72
    b.box(ID, -w / 2, w / 2, R - .1, R, 0, zb, "trim")
    b.box(ID, -w / 2 - .02, w / 2 + .02, R - .16, R, zb - .06, zb, "trim")
    for k in range(3):
        a = -w / 2 + .1 + (w - .2) * k / 3
        frame(b, a + .04, a + (w - .2) / 3 - .04, .1, zb - .12, R - .115, R - .1, .03, "trim")
    for k in (1, 2):
        x = -w / 2 + w * k / 3
        b.box(ID, x - .025, x + .025, R - .07, R, zb, zs, "trim")
    for z in (zb + (zs - zb) * .5,):
        b.box(ID, -w / 2, w / 2, R - .05, R - .02, z - .014, z + .014, "trim")
    b.wall(ID, -w / 2, w / 2, zb, zs, "shopglass", (1, 1, 1), R - .02)
    interior(b, -w / 2, w / 2, h, 1.3, zb, random.Random(20 + kind + 100 * v), kind)
    return b


def basket(seed, fronds=120, segs=16, wide=1.):
    """Grosse fougère de Boston suspendue, 1,5 m d'envergure. Origine : le crochet."""
    rng, b = random.Random(seed), MeshBuf()
    z0 = -.95
    b.frustum(ID, 0, 0, .09, .21, z0 - .2, z0, 12, "bark", smooth=True)
    for k in range(3):
        b.tube([(.2 * math.cos(2.1 * k), .2 * math.sin(2.1 * k), z0), (0, 0, -.25), (0, 0, 0)], .004, "iron", n=3)
    for i in range(fronds):
        a, u = i * 2.399, (i + .5) / fronds
        L, el = rng.uniform(.55, .95) * (.7 + .3 * u), 1.45 - 1.5 * u ** .8 + rng.gauss(0, .1)
        ca, sa = math.cos(a), math.sin(a)
        q = lambda r, w, z: (r * ca - w * sa, r * sa + w * ca, z0 + z)
        r, z, e, n = .05, 0., el, segs
        bend = rng.uniform(1.5, 2.3)
        for k in range(n):
            t = k / n
            e = el - bend * t * 1.25
            r1, z1 = r + math.cos(e) * L / n, z + math.sin(e) * L / n
            w = wide * .085 * math.sin(math.pi * min(1, .1 + t * .9)) + .006
            rm, zm = (r + r1) / 2, (z + z1) / 2
            for s in (-1, 1):
                b.face([q(r, 0, z), q(rm + .008, s * w, zm - .25 * w), q(rm + .03, s * w * .92, zm - .3 * w), q(r1, 0, z1)], "fern")
            r, z = r1, z1
    return b


def railpot(seed):
    """Pot de terre cuite accroché au garde-corps, plante retombante."""
    rng, b = random.Random(seed), MeshBuf()
    ring_ = [(.13 * math.cos(TAU * k / 12), .13 * math.sin(TAU * k / 12), 0) for k in range(13)]
    b.tube(ring_, .007, "iron")
    b.frustum(ID, 0, 0, .075, .125, -.18, .02, 14, "terracotta", smooth=True)
    b.frustum(ID, 0, 0, .14, .14, .02, .055, 14, "terracotta")
    for _ in range(260):
        a, l, d = rng.uniform(0, TAU), rng.uniform(.03, .26), rng.uniform(-.28, .2)
        x, y, z = l * math.cos(a), l * math.sin(a), .07 + (d if l > .13 else abs(d) * .8)
        g, s, t = rng.uniform(0, TAU), rng.uniform(.018, .035), rng.uniform(-.8, .8)
        c, n = s * math.cos(g), s * math.sin(g)
        b.face([(x - c, y - n, z - s * t), (x + n * .6, y - c * .6, z), (x + c, y + n, z + s * t), (x - n * .6, y + c * .6, z)], "fern")
    return b


def pennant():
    """Fanion de carnaval drapé sur le garde-corps ; `tint` : couleur."""
    b = MeshBuf()
    n, m = 12, 9
    P = lambda i, j: ((i / n - .5) * .62 * (1 - .93 * (j / m) ** 1.5), -.055 - .03 * math.sin(i * 1.1 + j * .4) * (1 - abs(2 * i / n - 1) * .5), -.66 * j / m - .02 * math.sin(i))
    for i in range(n):
        for j in range(m):
            b.face([P(i, j + 1), P(i + 1, j + 1), P(i + 1, j), P(i, j)], "cloth", smooth=True)
    return b


def garland():
    """Guirlande de carnaval, 1 m : feuillage, rubans et perles."""
    rng, b = random.Random(8), MeshBuf()
    sag = lambda x: -.07 * math.sin(math.pi * x)
    for _ in range(620):
        x, a, r = rng.random(), rng.uniform(0, TAU), rng.uniform(.01, .085)
        y, z = -.05 + r * math.cos(a), sag(x) + r * math.sin(a)
        g, s, t = rng.uniform(0, TAU), rng.uniform(.018, .04), rng.uniform(-1, 1)
        c, n = s * math.cos(g), s * math.sin(g)
        q = [(x - c, y - n, z - s * t), (x + n * .35, y - c * .35, z), (x + c, y + n, z + s * t), (x - n * .35, y + c * .35, z)]
        if rng.random() < .55:
            b.face(q, "leaf")
        else:
            b.face(q, "glossc", rng.choice(("#5b2180", "#d9a21b", "#157a3c")))
    for k in range(5):                                           # colliers de perles qui pendent
        x, l, c = rng.random(), rng.uniform(.2, .5), rng.choice(("#6a2a94", "#e0ab25", "#1c8a46"))
        pts = [(x - .04 + .08 * t, -.07, sag(x) - l * math.sin(math.pi * t)) for t in (q / 10 for q in range(11))]
        b.tube(pts, .007, "glossc", c, n=4)
    return b


def joist():
    b = MeshBuf()
    b.box(ID, -.035, .035, -1, 0, -.16, 0, "paint")
    return b


def low_fence():
    """Grille basse à hauteur d'appui, 1 m de large."""
    b = MeshBuf()
    for z in (.1, .86, 1.02):
        b.box(ID, 0, 1, -.016, .016, z, z + .035, "iron")
    for k in range(9):
        x = (k + .5) / 9
        b.box(ID, x - .008, x + .008, -.008, .008, .1, 1.04, "iron")
        ring(b, x, .955, .042, .006, 8, "iron")
    b.tube(spiral(.5, .42, .2, .03, 1.3, math.pi / 2), .012, "iron")
    return b


def bollard():
    """Borne de fonte à tête ronde."""
    b = MeshBuf()
    for r0, r1, z0, z1 in ((.15, .15, 0, .1), (.12, .1, .1, .2), (.085, .075, .2, 1.22), (.11, .11, 1.22, 1.28), (.05, .05, 1.28, 1.34)):
        b.frustum(ID, 0, 0, r0, r1, z0, z1, 16, "iron", smooth=True)
    for k in range(8):
        a, e = -math.pi / 2 + math.pi * k / 8, -math.pi / 2 + math.pi * (k + 1) / 8
        b.frustum(ID, 0, 0, .1 * math.cos(a) + .001, .1 * math.cos(e) + .001, 1.42 + .1 * math.sin(a), 1.42 + .1 * math.sin(e), 16, "iron", smooth=True, cap=False)
    return b


# motifs (u le long de la hampe, v vers le bas, de 0 à 1) -> couleur
def stars_stripes(u, v):
    if v < .54 and u < .4:
        return "#f2f0ea" if (int(u * 27) + int(v * 18)) % 2 == 0 and (u * 27) % 1 < .5 and (v * 18) % 1 < .6 else "#1d2c5e"
    return "#a3202c" if int(v * 13) % 2 == 0 else "#eeebe3"


def tricolor(*cols):
    return lambda u, v: cols[min(len(cols) - 1, int(u * len(cols)))]


def rows(*cols):
    return lambda u, v: cols[min(len(cols) - 1, int(v * len(cols)))]


def lily(bg, fg):
    """Fleur de lys au centre du drapeau."""
    def f(u, v):
        x, y = (u - .5) * 1.5, v - .5
        on = abs(x) < .085 * (1 - ((y + .05) / .33) ** 2) if abs(y + .05) < .33 else False
        on |= abs(math.hypot(abs(x) - .17, y + .03) - .1) < .04 and (y < .02 or abs(x) < .17)
        return fg if on or (abs(y - .1) < .025 and abs(x) < .15) else bg
    return f


FLAGS = {"flag_us": stars_stripes, "flag_la": lily("#2c5f9e", "#f1ece0"), "flag_fdl": lily("#f1ece0", "#b08a2c"), "flag_vat": tricolor("#e0b92e", "#f1ece0"),
         "flag_mg": tricolor("#5b2180", "#d9a21b", "#157a3c"), "flag_saints": lily("#15130f", "#c9a552"), "flag_fr": tricolor("#24408e", "#f1ece0", "#b3202c"),
         "flag_rainbow": rows("#c8202c", "#e0792a", "#e5c42f", "#2a8a43", "#2a4d9b", "#6a2c86")}


def printed_flag(pat, seed, nu=30, nv=26, w=1.35, h=.9):
    """Drapeau sur hampe oblique, en façade : la toile pend en plis depuis la hampe."""
    rng, b = random.Random(seed), MeshBuf()
    b.tube([(0, 0, 0), (0, -1.75, 1.2)], .016, "iron", n=6)
    b.frustum(Frame((0, -1.75, 1.2)), 0, 0, .03, .0, 0, .08, 8, "gold")
    ph, k1 = rng.uniform(0, 6), rng.uniform(9, 13)
    P = []
    for i in range(nu + 1):
        u = i / nu
        for j in range(nv + 1):
            v = j / nv
            top = (0., -1.72 + .0, 1.18)
            # bord fixé le long de la hampe (v), toile qui retombe (u)
            y0, z0 = -1.72 + v * h * .82, 1.18 - v * h * .57
            g = u * w
            x = (.09 * math.sin(k1 * v + ph + 2.2 * u) + .05 * math.sin(5 * u + ph)) * min(1, u * 2.5)
            P.append((x, y0 + .12 * g * (1 - v) + .05 * math.sin(7 * v + ph) * u, z0 - g * .97))
    for i in range(nu):
        for j in range(nv):
            q = [P[(i + a) * (nv + 1) + j + c] for a, c in ((0, 0), (1, 0), (1, 1), (0, 1))]
            b.face(q, "clothc", pat((i + .5) / nu, (j + .5) / nv), smooth=True)
    return b


def bench():
    b = MeshBuf()
    for k in range(5):
        b.box(ID, -.85, .85, -.5 + k * .1, -.42 + k * .1, .43, .46, "planks")
    for k in range(4):
        b.box(ID, -.85, .85, k * .025, .025 + k * .025, .55 + k * .11, .63 + k * .11, "planks")
    for x in (-.75, 0, .75):
        b.tube([(x, -.5, 0), (x, -.48, .42), (x, .0, .42), (x, .1, .98)], .02, "iron")
        b.tube([(x, .0, .42), (x, .08, 0)], .02, "iron")
    for x in (-.86, .86):                                  # accoudoirs en volute
        arm = [(x, .04, .72), (x, -.12, .76), (x, -.32, .74), (x, -.5, .68)]
        curl = [(x, -.5 - .0 + .07 * math.sin(t) * (1 - t / 9), .62 + .06 * math.cos(t) * (1 - t / 9)) for t in (0, .8, 1.6, 2.4, 3.2, 4., 4.8, 5.6, 6.4)]
        b.tube(arm + curl, .011, "iron", n=6)
        b.tube([(x, -.42, .71), (x, -.46, .56), (x, -.4, .44)], .011, "iron", n=6)
        for s in (-1, 1):
            b.tube([(x, -.24 + s * .1 * math.sin(t) * (1 - t / 8), .22 + .1 * math.cos(t) * (1 - t / 8)) for t in (0, .8, 1.6, 2.4, 3.2, 4., 4.8, 5.6)], .009, "iron", n=5)
    return b


def dormer():
    """Lucarne à fronton ; `tint` : murs, `tint2` : toiture et menuiseries."""
    b = MeshBuf()
    w, h, D = .68, 1.55, 2.4
    for a, c, z0 in ((-w, -w + .16, 0), (w - .16, w, 0), (-w + .16, w - .16, h - .14)):
        b.wall(ID, a, c, z0, h, "paint", (1, 1, 1))
    b.face([(-w, 0, h), (w, 0, h), (0, 0, h + .55)], "paint")
    b.face([(-w, D, 0), (-w, 0, 0), (-w, 0, h), (-w, D, h)], "paint")
    b.face([(w, 0, 0), (w, D, 0), (w, D, h), (w, 0, h)], "paint")
    for s in (-1, 1):
        p = [(s * (w + .12), -.12, h - .1), (0, -.12, h + .58), (0, D, h + .58), (s * (w + .12), D, h - .1)]
        b.face(p if s < 0 else p[::-1], "roofi")
    frame(b, -w + .12, w - .12, .02, h - .1, -.03, .04, .06, "paint")
    pane(b, -w + .16, w - .16, 0, h - .1, .03, .05)
    b.box(ID, -w + .16, w - .16, -.01, .03, h * .47, h * .47 + .045, "paint")
    b.box(ID, -.012, .012, -.01, .03, 0, h - .1, "paint")
    return b


def chimney():
    b = MeshBuf()
    b.box(ID, -.5, .5, -.28, .28, 0, 2.2, "brick", (.2, .085, .055))
    b.box(ID, -.57, .57, -.35, .35, 2.2, 2.36, "brick", (.16, .07, .05))
    for x in (-.25, .25):
        b.frustum(ID, x, 0, .13, .1, 2.36, 2.8, 10, "terracotta")
    return b


def light():
    """Versions allégées, utilisées seulement dans la vue interactive."""
    def lace(z0, z1, x0=0, x1=1):
        b = MeshBuf()
        for k in range(5):
            x = x0 + (x1 - x0) * (k + .5) / 5
            b.wall(ID, x - .02, x + .02, z0, z1, "ironp", (1, 1, 1))
        for z in (z0, (z0 + z1) / 2, z1 - .05):
            b.box(ID, x0, x1, -.02, .02, z, z + .05, "ironp")
        return b
    post_l, br, garland_l = MeshBuf(), MeshBuf(), MeshBuf()
    garland_l.tube([(0, -.05, 0), (.5, -.05, -.07), (1, -.05, 0)], .06, "leaf", n=4)
    for x in (-.125, .125):
        post_l.box(ID, x - .014, x + .014, -.014, .014, 0, 1, "ironp")
    for s in (-1, 1):
        br.tube([(s * .13, 0, -1.), (s * .3, 0, -.3), (s * .9, 0, -.02)], .025, "ironp")
    return {"tree0": tree(11, 10, 1.25, 1000, 5.2, True), "tree1": tree(12, 9, 1.4, 950, 5.2, True), "tree2": tree(15, 11.5, 1.15, 1100, 5.2, True),
            "rail": lace(.07, .95), "rail_plain": lace(.1, .95), "frieze": lace(-.35, 0), "post": post_l, "bracket": br,
            "grass0": MeshBuf(), "grass1": MeshBuf(),
            "palm0": palm(1, 4.2, True), "palm1": palm(2, 6.5, True),
            "palmclump0": palm_clump(5, True), "palmclump1": palm_clump(9, True), "banana0": banana(1, True), "banana1": banana(2, True), "banana2": banana(3, True),
            **{q: hedge(k, 420, 3.2) for k, q in enumerate(("hedge", "hedge1", "hedge2"), 1)}, "basket0": basket(1, 22, 6, 1.9), "basket1": basket(2, 22, 6, 1.9), "railpot0": fern(5, True, 6), "railpot1": fern(6, True, 6), "garland": garland_l, "fern0": fern(1, False, 13), "fern1": fern(2, False, 13), "plant": fern(3, True, 13)}


def simple():
    return {
        "door": door(1.2, 2.85), "carriageway": carriageway(2.3, 3.2),
        "rail": rail(), "rail_plain": rail_plain(), "frieze": frieze(), "post": post(), "column": column(),
        "bracket": bracket(), "console": console(), "street_lantern": street_lantern(), "modern_lamp": modern_lamp(),
        "gas_lamp": gas_lamp(), "sign": sign(), "flag": flag(),
        "fern0": fern(1, False), "fern1": fern(2, False), "plant": fern(3, True),
        "tree0": tree(11, 10, 1.25, 120000), "tree1": tree(12, 9, 1.4, 110000), "tree2": tree(15, 11.5, 1.15, 135000),
        "palm0": palm(1, 4.2), "palm1": palm(2, 6.5), "grass0": grass(1), "grass1": grass(2), "hedge": hedge(1), "hedge1": hedge(2), "hedge2": hedge(3),
        "gate_post": gate_post(), "gate_leaf": gate_leaf(), "banana0": banana(1), "banana1": banana(2), "banana2": banana(3),
        **{k: printed_flag(p, i) for i, (k, p) in enumerate(FLAGS.items())}, "arch_door": arch_door(), "basket0": basket(1), "basket1": basket(2),
        "railpot0": railpot(1), "railpot1": railpot(2), "pennant": pennant(), "garland": garland(), "joist": joist(),
        "low_fence": low_fence(), "bollard": bollard(),
        "palmclump0": palm_clump(5), "palmclump1": palm_clump(9), "flowerbed": flowerbed(1), "rosebush": rosebush(2), "urn": urn(), "dormer_arch": dormer_arch(),
        "fence": fence(), "bench": bench(), "dormer": dormer(), "chimney": chimney(),
    }
