"""Éléments d'architecture classique : colonnes, entablements, baies en plein cintre."""
import math

from meshbuf import Frame

TAU = 2 * math.pi
WALL, TRIM, SLATE = "#cfccba", "#d5d2c2", "#4c4d54"


def column(b, F, s, d, z0, z1, r, col=TRIM):
    """Colonne engagée avec base et chapiteau."""
    m = "stucco_clean"
    b.box(F, s - r * 1.5, s + r * 1.5, d - r * 1.5, d + r * 1.5, z0, z0 + r * .7, m, col)
    b.frustum(F, s, d, r * 1.3, r * 1.1, z0 + r * .7, z0 + r * 1.3, 20, m, col)
    b.frustum(F, s, d, r, r * .86, z0 + r * 1.3, z1 - r * 1.8, 24, m, col, smooth=True)
    b.frustum(F, s, d, r * .9, r * 1.35, z1 - r * 1.8, z1 - r * .6, 20, m, col)
    b.box(F, s - r * 1.5, s + r * 1.5, d - r * 1.5, d + r * 1.5, z1 - r * .6, z1, m, col)


def entablature(b, F, s0, s1, d0, d1, z, h, out=.45, dentils=True, col=TRIM):
    m = "stucco_clean"
    b.box(F, s0, s1, d0, d1, z, z + h * .55, m, col)
    b.box(F, s0 - out * .4, s1 + out * .4, d0 - out * .4, d1, z + h * .55, z + h * .72, m, col)
    b.box(F, s0 - out, s1 + out, d0 - out, d1, z + h * .72, z + h * .9, m, col)
    b.box(F, s0 - out * 1.2, s1 + out * 1.2, d0 - out * 1.2, d1, z + h * .9, z + h, m, col)
    if dentils:
        n = int((s1 - s0) / .34)
        for k in range(n):
            s = s0 + (s1 - s0) * (k + .5) / n
            b.box(F, s - .085, s + .085, d0 - out * .75, d0, z + h * .56, z + h * .72, m, col)


def arch_trim(b, F, c, w, zb, zs, d, col=TRIM):
    """Archivolte à deux bandeaux autour d'une baie."""
    band(b, F, c, w, zb, zs, d, .2, .07, col)
    band(b, F, c, w + .27, zb, zs, d, .065, .115, col)


def band(b, F, c, w, zb, zs, d, t, out, col=TRIM):
    """Moulure suivant le contour d'une baie cintrée : largeur t, saillie out."""
    r, seg = w / 2, 20
    m = "stucco_clean"
    pt = lambda rr, a, dd: F.p(c - rr * math.cos(a), dd, zs + rr * math.sin(a))
    for k in range(seg):
        a, e = math.pi * k / seg, math.pi * (k + 1) / seg
        b.face([pt(r, a, d - out), pt(r, e, d - out), pt(r + t, e, d - out), pt(r + t, a, d - out)], m, col)
        b.face([pt(r + t, a, d - out), pt(r + t, e, d - out), pt(r + t, e, d), pt(r + t, a, d)], m, col)
        b.face([pt(r, e, d - out), pt(r, a, d - out), pt(r, a, d), pt(r, e, d)], m, col)
    for s in (-1, 1):
        b.box(F, c + s * (r + t / 2) - t / 2, c + s * (r + t / 2) + t / 2, d - out, d, zb, zs, m, col)


def arched_window(b, F, c, w, zb, zs, d, glass="pane", trim=True, bars="trimc"):
    b.arch_fill(F, c, w, zb, zs, d + .3, glass)
    if not bars:
        return arch_trim(b, F, c, w, zb, zs, d) if trim else None
    for k in range(1, 4):
        x = c - w / 2 + w * k / 4
        top = zs + math.sqrt(max(0, (w / 2) ** 2 - (x - c) ** 2))
        b.box(F, x - .025, x + .025, d + .24, d + .3, zb, top, bars, TRIM)
    n = max(2, int((zs - zb) / .7))
    for k in range(1, n + 1):
        z = zb + (zs - zb) * k / n
        b.box(F, c - w / 2, c + w / 2, d + .24, d + .3, z - .025, z + .025, bars, TRIM)
    if trim:
        arch_trim(b, F, c, w, zb, zs, d)


def portal(b, F, c, w, zs, d, ouvert=False, vantaux=True):
    """Portail : vantaux de bois et tympan vitré en éventail. ouvert : vantaux rabattus vers l'intérieur, contre l'embrasure.
    vantaux=False (avec ouvert) : baie vide sous l'imposte, les vantaux ouvrables sont des objets à part (blender/portes.py)."""
    if ouvert and not vantaux:
        pass
    elif ouvert:
        for k in (-1, 1):                                  # chaque vantail tourne autour de son gond, côté embrasure
            G = F.at(c + k * w / 2, d + .3, 0, math.pi / 2)    # G : s vers l'intérieur, d vers −s de F
            e = k                                              # signe de d qui ramène le vantail dans la baie
            b.box(G, 0, w / 2, *sorted((0, e * .06)), .0, zs, "beam")
            for z0, z1 in ((.25, zs * .3), (zs * .35, zs * .62), (zs * .67, zs * .94)):
                b.box(G, .12, w / 2 - .12, *sorted((e * .06, e * .11)), z0, z1, "beam")
    else:
        b.box(F, c - w / 2, c + w / 2, d + .3, d + .36, .0, zs, "beam")
        for k in range(2):
            a = c - w / 2 + w / 2 * k
            for z0, z1 in ((.25, zs * .3), (zs * .35, zs * .62), (zs * .67, zs * .94)):
                b.box(F, a + .12, a + w / 2 - .12, d + .25, d + .3, z0, z1, "beam")
        b.box(F, c - .03, c + .03, d + .24, d + .3, 0, zs, "beam")
    b.arch_fill(F, c, w, zs, zs, d + .32, "pane")
    for k in range(1, 6):
        a = math.pi * k / 6
        b.tube([F.p(c, d + .3, zs), F.p(c - w / 2 * math.cos(a), d + .3, zs + w / 2 * math.sin(a))], .03, "beam")
    b.box(F, c - w / 2, c + w / 2, d + .22, d + .34, zs - .08, zs + .08, "trimc", TRIM)
    arch_trim(b, F, c, w, 0, zs, d)


def cross(b, F, s, d, z, h):
    b.tube([F.p(s, d, z), F.p(s, d, z + h)], .07, "gold", n=6)
    b.tube([F.p(s - h * .28, d, z + h * .66), F.p(s + h * .28, d, z + h * .66)], .065, "gold", n=6)
    b.frustum(F, s, d, .2, .2, z - .25, z + .1, 12, "gold")


def balustrade(b, F, s0, s1, d, z, h=1.05):
    m = "stucco_clean"
    b.box(F, s0, s1, d - .16, d + .16, z, z + .16, m, TRIM)
    b.box(F, s0, s1, d - .18, d + .18, z + h - .16, z + h, m, TRIM)
    n = max(1, int((s1 - s0) / .34))
    for k in range(n):
        s = s0 + (s1 - s0) * (k + .5) / n
        b.frustum(F, s, d, .06, .1, z + .16, z + h * .42, 8, m, TRIM, cap=False)
        b.frustum(F, s, d, .1, .05, z + h * .42, z + h - .16, 8, m, TRIM, cap=False)


def octagon(F, s, d, r):
    """Les huit faces d'une tour octogonale, chacune avec son repère."""
    pts = [(s + r * math.cos(math.pi / 8 + TAU * k / 8), d + r * math.sin(math.pi / 8 + TAU * k / 8)) for k in range(8)]
    for k in range(8):
        (a, e), (c, f) = pts[k], pts[(k + 1) % 8]
        o, q = F.p(a, e, 0), F.p(c, f, 0)
        L = math.dist(o[:2], q[:2])
        yield k, Frame(o, ((q[0] - o[0]) / L, (q[1] - o[1]) / L)), L


def disc(b, F, s, z, r, d0, d1, mat, col, n=40):
    pt = lambda k, d: F.p(s + r * math.cos(TAU * k / n), d, z + r * math.sin(TAU * k / n))
    b.face([pt(k, d0) for k in range(n)], mat, col)
    for k in range(n):
        b.face([pt(k + 1, d0), pt(k, d0), pt(k, d1), pt(k + 1, d1)], mat, col)
