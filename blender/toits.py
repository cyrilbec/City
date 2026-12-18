"""Équipements de toiture : évents, paraboles, climatiseurs, trappes."""
import math

from meshbuf import ID, MeshBuf

TAU = math.tau
# nom du module : rayon d'emprise (m), poids du tirage
KINDS = {"toit_vent": (.45, 3), "toit_turbine": (.45, 1.2), "toit_ac0": (.95, 3), "toit_ac1": (1.3, 1.5), "toit_hatch": (1., 1.2),
         "toit_dish": (.75, 1.2), "toit_pipes": (.7, 2)}


def clutter(inst, poly, H, flat, rng):
    """poly : contour (cityforge.geom.Poly) du volume ; H : hauteur du toit plat ou de l'égout."""
    if not flat or poly.area < 45 or rng.random() < .25:      # pentes : hauteur non fiable, on ne pose rien
        return
    pts = poly.pts
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    edges = [(p, q) for _i, p, q, _l in poly.edges()]
    # axe du plus long côté : les objets sont posés parallèlement au bâtiment
    p, q = max(edges, key=lambda e: math.dist(*e))
    axis = math.atan2(q[1] - p[1], q[0] - p[0])
    cen = poly.centroid
    placed, last = [], None
    for _ in range(min(5, 1 + int(poly.area / 110))):
        names = [k for k in KINDS if k != last]
        name = rng.choices(names, [KINDS[k][1] for k in names])[0]
        r = KINDS[name][0]
        for _try in range(30):
            x, y = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
            if (math.hypot(x - cen[0], y - cen[1]) < r + 1.3 or not inside(pts, x, y) or edge_dist(edges, x, y) < .8 + r
                    or any(math.hypot(x - u, y - v) < r + s + .6 for u, v, s in placed)):
                continue
            rot = axis + rng.choice((0, math.pi / 2, math.pi, -math.pi / 2)) + rng.uniform(-.06, .06)
            if name == "toit_dish":
                rot = math.radians(-35) + rng.uniform(-.35, .35)           # visée vers le ciel du sud-est
            inst.add(name, (x, y, H), rot, rng.uniform(.88, 1.18))
            placed.append((x, y, r))
            last = name
            break


def inside(pts, x, y):
    c, n = False, len(pts)
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) / (y1 - y0) * (x1 - x0):
            c = not c
    return c


def edge_dist(edges, x, y):
    best = 1e9
    for (x0, y0), (x1, y1) in edges:
        dx, dy = x1 - x0, y1 - y0
        t = max(0., min(1., ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy or 1.)))
        best = min(best, math.hypot(x - x0 - t * dx, y - y0 - t * dy))
    return best


# ---------------------------------------------------------------- modules
def vent():
    """Colonne de ventilation avec collerette et chapeau chinois."""
    b = MeshBuf()
    b.frustum(ID, 0, 0, .2, .2, 0, .08, 12, "curb")
    b.frustum(ID, 0, 0, .1, .1, .08, .7, 12, "alloy", smooth=True, cap=False)
    for a in (0, TAU / 3, 2 * TAU / 3):
        b.box(ID, .09 * math.cos(a) - .012, .09 * math.cos(a) + .012, .09 * math.sin(a) - .012, .09 * math.sin(a) + .012, .7, .8, "alloy")
    b.frustum(ID, 0, 0, .24, .03, .8, .93, 14, "alloy")
    return b


def turbine():
    """Ventilateur éolien : bulbe à ailettes sur un fût."""
    b = MeshBuf()
    b.frustum(ID, 0, 0, .13, .1, 0, .45, 10, "alloy", smooth=True, cap=False)
    prof = [(.1, .45), (.22, .5), (.3, .62), (.31, .78), (.24, .93), (.1, 1.02), (0, 1.05)]
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        b.frustum(ID, 0, 0, r0, r1, z0, z1, 16, "alloy", smooth=True, cap=False, rot=0)
    for k in range(16):                          # ailettes
        a = TAU * k / 16
        c, s = math.cos(a), math.sin(a)
        b.face([(.2 * c, .2 * s, .53), (.33 * c, .33 * s, .65), (.33 * c, .33 * s, .8), (.2 * c, .2 * s, .93)], "alloy")
    return b


def ac(two):
    """Groupe extérieur de climatisation (un ou deux ventilateurs), sur patins, avec liaisons frigorifiques."""
    col = (.74, .76, .76) if not two else (.64, .66, .67)
    w = 1.45 if two else .85
    b = MeshBuf()
    for x in (-w / 2 + .1, w / 2 - .1):
        b.box(ID, x - .05, x + .05, -.35, .35, 0, .1, "curb")
    b.box(ID, -w / 2, w / 2, -.36, .36, .1, .82, "glossc", col)
    b.box(ID, -w / 2 - .02, w / 2 + .02, -.38, .38, .82, .86, "glossc", tuple(c * .8 for c in col))
    for i in range(2 if two else 1):
        x = (i - .5) * w / 2 * 1.0 if two else 0
        b.frustum(ID, x, 0, .27, .27, .86, .875, 20, "iron")
        for k in range(6):                       # grille du ventilateur
            a = TAU * k / 6
            b.box(ID, x + .13 * math.cos(a) - .01, x + .13 * math.cos(a) + .01, .13 * math.sin(a) - .01, .13 * math.sin(a) + .01, .875, .89, "iron")
    for k in range(7):                            # persiennes de la face d'aspiration
        b.box(ID, -w / 2 + .08, w / 2 - .08, .36, .385, .2 + .08 * k, .24 + .08 * k, "iron")
    b.tube([(w / 2, .1, .45), (w / 2 + .25, .1, .45), (w / 2 + .5, .1, .3), (w / 2 + .9, .1, .06)], .022, "rubber", n=6)
    b.tube([(w / 2, .17, .5), (w / 2 + .3, .17, .5), (w / 2 + .6, .17, .32), (w / 2 + .9, .17, .06)], .012, "alloy", n=6)
    return b


def hatch():
    """Trappe d'accès au toit : cage en maçonnerie, porte métallique et couvertine."""
    b = MeshBuf()
    b.box(ID, -.65, .65, -.55, .55, 0, 1.15, "curb")
    b.box(ID, -.7, .7, -.6, .6, 1.15, 1.23, "curb")
    b.box(ID, -.3, .3, .55, .575, 0, 1.0, "iron")
    b.box(ID, .26, .28, .575, .59, .45, .6, "alloy")
    return b


def dish():
    """Parabole de réception sur mât, inclinée vers le ciel (axe de visée vers -x)."""
    b = MeshBuf()
    b.frustum(ID, 0, 0, .2, .2, 0, .05, 10, "curb")
    b.frustum(ID, 0, 0, .035, .035, .05, 1.0, 8, "alloy", smooth=True)
    el = math.radians(42)
    ax, ux = (-math.cos(el), 0, math.sin(el)), (math.sin(el), 0, math.cos(el))   # axe de visée et un axe du disque
    ctr, R, nr, na = (0, 0, 1.0), .42, 3, 18
    P = lambda r, t, dep: (ctr[0] + r * math.cos(t) * ux[0] + dep * ax[0], ctr[1] + r * math.sin(t), ctr[2] + r * math.cos(t) * ux[2] + dep * ax[2])
    rings = [[P(R * i / nr, TAU * k / na, .12 * (R * i / nr / R) ** 2) for k in range(na)] for i in range(nr + 1)]
    for k in range(na):
        m = (k + 1) % na
        b.face([rings[0][k], rings[1][k], rings[1][m]], "alloy", smooth=True)
        for i in range(1, nr):
            b.face([rings[i][k], rings[i][m], rings[i + 1][m], rings[i + 1][k]], "alloy", smooth=True)
    t = (ctr[0] + ax[0] * .45, 0, ctr[2] + ax[2] * .45)
    b.tube([ctr, t], .012, "iron", n=4)
    b.box(ID, t[0] - .035, t[0] + .035, -.03, .03, t[2] - .04, t[2] + .04, "iron")
    return b


def pipes():
    """Tuyaux de descente et de ventilation avec coudes, en ordre dispersé."""
    b = MeshBuf()
    for x, y, h, r, m in ((0, 0, .9, .07, "alloy"), (.28, .05, .6, .045, "iron"), (-.25, -.12, 1.3, .055, "iron")):
        b.tube([(x, y, 0), (x, y, h * .7), (x + .05, y, h * .7 + .08), (x + .14, y, h)], r, m, n=8, smooth=True)
        b.frustum(ID, x, y, r * 1.5, r * 1.5, 0, .03, 8, "curb")
    b.tube([(-.25, -.12, .55), (-.1, -.06, .55), (.0, .0, .55)], .03, "iron", n=6)
    return b


def modules_for(used):
    build = {"toit_vent": vent, "toit_turbine": turbine, "toit_ac0": lambda: ac(False), "toit_ac1": lambda: ac(True),
             "toit_hatch": hatch, "toit_dish": dish, "toit_pipes": pipes}
    return {k: f() for k, f in build.items() if k in used}
