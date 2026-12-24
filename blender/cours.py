"""Cours intérieures : cœur des îlots, arrière des parcelles.

Le plan donne les empreintes des bâtiments (`city["buildings"][i]["volumes"]`) et le contour de chaque îlot
(`blocks[i]["land"]`). Ce qui reste est la cour. On le quadrille, on garde les cases libres (à l'écart des murs),
on les regroupe en cours, puis chaque cour reçoit une végétation selon un « degré de verdure » : dense à certains
endroits, absente ailleurs.

- `plan(city, ...)` : calcul pur (sans Blender), renvoie plantes, massifs de gazon et bassins.
- `ground(...)` : massifs de gazon et bassins, dans le maillage du sol.
- `plant(...)` : arbres, palmiers, bananiers, fougères et pots, en copies.

Un arbre n'est planté que si sa couronne reste à l'écart des empreintes des bâtiments (aucun arbre dans un toit).
"""
import math
import random

import numpy as np

import autos
import napoleon

STEP = 1.                     # côté d'une case (m)
WALL = .8                     # distance minimale d'une case libre aux murs
CAM = 8.                      # rien près d'un objectif
TAU = 2 * math.pi
PAINT = ("#1c1e21", "#1c1e21", "#c9ccd0", "#c9ccd0", "#e9e8e4", "#e9e8e4", "#6b7076", "#8c1418", "#23406e", "#4a5a4a", "#7a6a52", "#9fb0bd")

# espèce : (modèle photographié, échelle mini, maxi, rayon de couronne à l'échelle 1), (modèle calculé, idem)
# Le modèle photographié n'est tiré que dans une part des cas (il pèse des millions de triangles) ; sans assets/, seul le calculé sert.
SPECIES = {
    "chene": (("oak", .34, .5, 10.), ("tree0", .7, .95, 4.4)),
    "chene2": (("oak", .3, .44, 10.), ("tree2", .62, .85, 4.3)),
    "magnolia": (("tree_small", 1.35, 1.8, 2.0), ("tree1", .5, .68, 4.0)),
    "myrte": (("tree_small", .85, 1.2, 2.0), ("tree1", .38, .52, 4.0)),
    "tilleul": (("oak", .3, .42, 10.), ("tree1", .62, .8, 4.0)),
}


# ---------------------------------------------------------------- géométrie sur grille
def _inside(X, Y, pts):
    """Cases dont le centre est dans le polygone (règle des croisements)."""
    ins = np.zeros(X.shape, bool)
    n = len(pts)
    for i in range(n):
        (ax, ay), (bx, by) = pts[i], pts[(i + 1) % n]
        if ay == by:
            continue
        cond = (ay > Y) != (by > Y)
        xi = ax + (Y - ay) * (bx - ax) / (by - ay)
        ins ^= cond & (X < xi)
    return ins


def _edge_dist(X, Y, pts):
    """Distance de chaque case au contour du polygone."""
    d = np.full(X.shape, 1e9)
    n = len(pts)
    for i in range(n):
        (ax, ay), (bx, by) = pts[i], pts[(i + 1) % n]
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy or 1e-9
        t = np.clip(((X - ax) * dx + (Y - ay) * dy) / L2, 0, 1)
        d = np.minimum(d, np.hypot(X - (ax + t * dx), Y - (ay + t * dy)))
    return d


def _label(free):
    """Composantes connexes (4 voisins) d'un masque : tableau d'entiers, 0 hors masque."""
    lab = np.zeros(free.shape, np.int32)
    n = 0
    H, W = free.shape
    for i, j in zip(*np.nonzero(free)):
        if lab[i, j]:
            continue
        n += 1
        lab[i, j] = n
        stack = [(i, j)]
        while stack:
            a, b = stack.pop()
            for c, e in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                if 0 <= c < H and 0 <= e < W and free[c, e] and not lab[c, e]:
                    lab[c, e] = n
                    stack.append((c, e))
    return lab, n


# rayon approximatif de la couronne ou de l'emprise à l'échelle 1 (contrôle et dessins de mise au point)
RADIUS = {"oak": 10., "tree0": 4.4, "tree1": 4., "tree2": 4.3, "tree_small": 2., "palm0": 1.9, "palm1": 2.1, "palmclump0": 3.3, "palmclump1": 3.,
          "banana0": 1.6, "banana1": 1.5, "banana2": 1.4, "fernbed": .55, "fern0": .45}


# ---------------------------------------------------------------- plan
class Court:
    """Une cour : cases libres, avec leur distance aux murs."""

    def __init__(self, pts, db, de, area):
        self.pts, self.db, self.de, self.area = pts, db, de, area      # pts (n, 2) ; db : distance aux bâtiments ; de : au bord de l'îlot


def greenness(x, y, ph):
    """Verdure du quartier, entre 0 et 1 : de grandes plages, des îlots entiers presque nus, d'autres très garnis."""
    return max(0., min(1., .5 + .27 * math.sin(x * .021 + ph[0]) * math.cos(y * .017 + ph[1]) + .16 * math.sin(x * .047 + y * .031 + ph[2])
                       + .1 * math.sin(y * .083 + ph[3]) * math.sin(x * .071 + ph[4])))


def courts(city, seed=0):
    """Toutes les cours des îlots bâtis."""
    by_block = {}
    for B in city["buildings"]:
        by_block.setdefault(city["parcels"][B["parcel"]]["block"], []).append(B)
    out = []
    for blk in city["blocks"]:
        if blk["kind"] not in ("built",):
            continue
        land = [tuple(p) for p in blk["land"]["pts"]]
        xs, ys = [p[0] for p in land], [p[1] for p in land]
        gx0, gy0 = min(xs), min(ys)
        nx, ny = int((max(xs) - gx0) / STEP) + 1, int((max(ys) - gy0) / STEP) + 1
        X, Y = np.meshgrid(gx0 + STEP * (np.arange(nx) + .5), gy0 + STEP * (np.arange(ny) + .5), indexing="ij")
        inside = _inside(X, Y, land)
        de = _edge_dist(X, Y, land)
        db = np.full(X.shape, 1e9)
        polys = [v["poly"]["pts"] for B in by_block.get(blk["id"], ()) for v in B["volumes"]]
        polys += [napoleon.footprint(l) for l in city["landmarks"] if l["type"] == "napoleon_house" and l["block"] == blk["id"]]
        for pts in polys:
            pts = [tuple(p) for p in pts]
            px, py = [p[0] for p in pts], [p[1] for p in pts]
            M = 14.
            i0, i1 = max(0, int((min(px) - M - gx0) / STEP)), min(nx, int((max(px) + M - gx0) / STEP) + 1)
            j0, j1 = max(0, int((min(py) - M - gy0) / STEP)), min(ny, int((max(py) + M - gy0) / STEP) + 1)
            if i0 >= i1 or j0 >= j1:
                continue
            x, y = X[i0:i1, j0:j1], Y[i0:i1, j0:j1]
            d = np.where(_inside(x, y, pts), 0., _edge_dist(x, y, pts))
            db[i0:i1, j0:j1] = np.minimum(db[i0:i1, j0:j1], d)
        free = inside & (db >= WALL) & (de >= WALL + .2)
        lab, n = _label(free)
        for k in range(1, n + 1):
            m = lab == k
            area = m.sum() * STEP * STEP
            if area < 14:
                continue
            out.append((blk["id"], Court(np.stack([X[m], Y[m]], 1), db[m], de[m], area)))
    return out


def plan(city, real=True, cams=(), seed=7):
    """Renvoie (plantes, massifs, bassins, voitures).

    plantes : (module, x, y, rotation, échelle) ; massifs : (x, y, rayon) de gazon ; bassins : (type, x, y, angle, taille) ;
    voitures : (module, x, y, rotation, teinte), dans les grandes cours nues transformées en parking.
    """
    sub = bool(city.get("subtropical"))
    rng = random.Random(seed)
    ph = [rng.uniform(0, TAU) for _ in range(5)]
    plants, beds, basins, cars = [], [], [], []
    cams = np.array([tuple(c)[:2] for c in cams], float).reshape(-1, 2)
    for bid, C in courts(city):
        cx, cy = C.pts.mean(0)
        g = .6 * greenness(cx, cy, ph) + .4 * rng.random()
        if not sub:
            g *= .75                                       # ailleurs qu'en Louisiane : cours plus sages
        A, P = C.area, C.pts
        free = np.ones(len(P), bool)
        for c in cams:                                     # rien près d'un objectif
            free &= np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]) > CAM
        taken, crowns = np.zeros((0, 3)), np.zeros((0, 3))     # (x, y, rayon) : troncs et objets ; couronnes

        def spot(db_min, de_min, spacing, far=None, crown=None):
            """Point libre au hasard : à db_min des bâtiments, de_min du bord de l'îlot, à `spacing` des objets posés.
            crown : rayon de couronne ; deux couronnes peuvent se chevaucher jusqu'à 25 % de leurs rayons."""
            m = free & (C.db >= db_min) & (C.de >= de_min)
            if far is not None:
                m &= C.db <= far
            if len(taken):
                d = np.hypot(P[:, 0, None] - taken[None, :, 0], P[:, 1, None] - taken[None, :, 1]) - taken[None, :, 2]
                m &= (d >= spacing).all(1)
            if crown is not None and len(crowns):
                d = np.hypot(P[:, 0, None] - crowns[None, :, 0], P[:, 1, None] - crowns[None, :, 1]) - .75 * (crown + crowns[None, :, 2])
                m &= (d >= 0).all(1)
            idx = np.nonzero(m)[0]
            if not len(idx):
                return None
            i = int(rng.choice(idx))
            return float(P[i, 0]), float(P[i, 1])

        def add(x, y, r):
            nonlocal taken
            taken = np.vstack([taken, (x, y, r)])

        lush, mid = g > .54, g > .4
        if A < 24 and not lush:
            continue
        # bassin : fontaine ou piscine, dans les plus grandes cours
        if lush and A > (80 if sub else 300) and rng.random() < .22:
            p = spot(3.3, 2.5, 0)
            if p:
                basins.append(("fontaine", p[0], p[1], rng.uniform(0, TAU), rng.uniform(.85, 1.15)))
                add(p[0], p[1], 2.4)
        elif lush and A > 160 and rng.random() < .14:
            p = spot(4.6, 2.5, 0)
            if p:
                basins.append(("piscine", p[0], p[1], 0., rng.uniform(.9, 1.1)))
                add(p[0], p[1], 4.6)
        # arbres : grands, couronnes qui peuvent se toucher ; la part de ciel couverte dépend de la verdure
        cover = (.42 if lush else .17 if mid else .025) * A
        used, tries = 0., 0
        kinds, wts = (("chene", "chene2", "magnolia", "myrte", "tilleul"), (3, 2, 3, 2, 1)) if sub else (("chene", "chene2", "tilleul"), (1, 1, 5))
        while used < cover and tries < 40:
            tries += 1
            kind = rng.choices(kinds, wts)[0]
            (m1, a0, a1, R), (m2, b0, b1, R2) = SPECIES[kind]
            if real and rng.random() < (.65 if m1 == "oak" else .45):      # les arbres photographiés pèsent des millions de triangles : seulement une part
                m1, a0, a1, R = m2, b0, b1, R2
            name, s0, s1, R1 = (m1, a0, a1, R) if real else (m2, b0, b1, R2)
            for k in range(4):                                       # si la place manque, un arbre plus petit
                s = rng.uniform(s0, s1) * (1 - .17 * k)
                rc = R1 * s
                p = spot(rc * .9, rc * .45, 0, crown=rc)
                if p:
                    plants.append((name, p[0], p[1], rng.uniform(0, TAU), s))
                    crowns = np.vstack([crowns, (p[0], p[1], rc)])
                    add(p[0], p[1], .45)
                    used += math.pi * rc * rc * .6
                    break
        if sub:
            # palmiers : au milieu des feuillus
            for k in range(int(A / 260 * (1.6 if lush else .8 if mid else .15) + rng.random())):
                p = spot(1.6, 1.0, 2.4)
                if p:
                    plants.append((rng.choice(("palm0", "palm1", "palm0")), p[0], p[1], rng.uniform(0, TAU), rng.uniform(.8, 1.15)))
                    add(p[0], p[1], .35)
            if lush and A > 110 and rng.random() < .4:
                p = spot(3.4, 2.0, 2.4)
                if p:
                    plants.append((rng.choice(("palmclump0", "palmclump1")), p[0], p[1], rng.uniform(0, TAU), rng.uniform(.75, 1.0)))
                    add(p[0], p[1], 1.4)
            # bananiers : par touffes de deux à quatre, près des murs
            for k in range(int((A / 260) * (1.5 if lush else .5 if mid else 0) + rng.random())):
                c = spot(1.9, 1.0, 1.8, far=4.5)
                if c:
                    for q in range(rng.randint(2, 4)):
                        x, y = c[0] + rng.gauss(0, .85), c[1] + rng.gauss(0, .85)
                        i = int(np.argmin((P[:, 0] - x) ** 2 + (P[:, 1] - y) ** 2))
                        if free[i] and C.db[i] >= 1.5 and C.de[i] >= .9 and math.hypot(P[i, 0] - x, P[i, 1] - y) < .8 \
                                and (np.hypot(taken[:, 0] - x, taken[:, 1] - y) - taken[:, 2]).min(initial=9) >= .9:
                            plants.append((f"banana{rng.randrange(3)}", x, y, rng.uniform(0, TAU), rng.uniform(.8, 1.2)))
                            add(x, y, .45)
        # massifs de gazon et fougères
        if lush or (mid and rng.random() < .5):
            for k in range(int(A / (150 if lush else 280))):
                r = rng.uniform(.9, 1.9)
                p = spot(r + .3, r * .6, 0, far=r + 7)
                if p:
                    beds.append((p[0], p[1], r))
                    for q in range(rng.randint(1, 3 if lush else 2) if sub else 0):
                        x, y = p[0] + rng.gauss(0, r * .4), p[1] + rng.gauss(0, r * .4)
                        plants.append(("fernbed", x, y, rng.uniform(0, 6.3), rng.uniform(1.1, 2.0)))
        # pots et bacs au long des murs
        for k in range(rng.randint(2, 7) if lush else rng.randint(0, 4) if mid else rng.randint(0, 2)):
            p = spot(.85, .9, .5, far=1.5)
            if p:
                plants.append((rng.choice(("pot_a", "pot_b", "bac_oranger", "bac_fleuri", "bac_fleuri")) if real else rng.choice(("bac_oranger", "bac_fleuri")),
                               p[0], p[1], rng.uniform(0, TAU), rng.uniform(.85, 1.15)))
                add(p[0], p[1], .35)
        # grande cour nue : parking de quelques rangées, dans un coin
        if sub and not mid and A > 220 and rng.random() < .5:
            ok = free & (C.db >= 2.4) & (C.de >= 1.6)
            if len(taken):
                ok &= (np.hypot(P[:, 0, None] - taken[None, :, 0], P[:, 1, None] - taken[None, :, 1]) - taken[None, :, 2] >= 1.6).all(1)
            idx = np.nonzero(ok)[0]
            if len(idx) > 40:
                x0, y0 = P[idx].min(0)
                cell = {(int(math.floor(P[i, 0] / STEP)), int(math.floor(P[i, 1] / STEP))): i for i in idx}
                row = 0
                y = y0 + 2.7
                while y < P[idx, 1].max() and row < 3:
                    x, n = x0 + 1.4, 0
                    while x < P[idx, 0].max() and n < 14:
                        pts = [(x + dx, y + dy) for dx in (-1., 1.) for dy in (-2.4, 2.4)]
                        if all((int(math.floor(a / STEP)), int(math.floor(b / STEP))) in cell for a, b in pts) and rng.random() < .75:
                            cars.append((rng.choice(("car_sedan",) * 4 + ("car_suv",) * 4 + ("car_pickup",) * 2 + ("car_van",)), x, y, rng.choice((0., math.pi)) + rng.gauss(0, .03), rng.choice(PAINT)))
                            n += 1
                        x += 2.6
                    y += 6.6
                    row += 1
    # sans assets/, les modèles photographiés cèdent la place à leurs remplaçants calculés
    if not real:
        plants = [(("fern0" if n == "fernbed" else n), *r) for n, *r in plants]
    return plants, beds, basins, cars


# ---------------------------------------------------------------- sol et copies
def ground(b, beds, basins, z):
    """Massifs de gazon (disques posés sur le dallage) ; margelles et eau des bassins."""
    for x, y, r in beds:
        n = 14
        b.face([(x + r * (1 + .12 * math.sin(3 * TAU * k / n + x)) * math.cos(TAU * k / n), y + r * (1 + .12 * math.sin(3 * TAU * k / n + x)) * math.sin(TAU * k / n), z + .025) for k in range(n)], "grass")
    from meshbuf import Frame
    for kind, x, y, a, s in basins:
        F = Frame((x, y, z), (math.cos(a), math.sin(a)))
        if kind == "fontaine":                              # bassin rond de pierre, eau, vasque centrale
            R, n = 1.45 * s, 28
            C = lambda r, z, k: F.p(r * math.cos(TAU * k / n), r * math.sin(TAU * k / n), z)
            for k in range(n):
                for r0, z0, r1, z1, m, col in ((R + .18, 0, R + .14, .62, "stone_smooth", "#bfb09e"), (R + .14, .62, R, .62, "stone_smooth", "#cbbfae"), (R, .62, R - .01, .5, "stone_smooth", "#a89c8b")):
                    b.face([C(r0, z0, k), C(r0, z0, k + 1), C(r1, z1, k + 1), C(r1, z1, k)], m, col)
            b.face([C(R - .01, .5, k) for k in range(n)], "pool")
            b.frustum(F, 0, 0, .2, .15, 0, .75, 12, "stone_smooth", "#bfb09e")
            b.frustum(F, 0, 0, .55, .12, .75, .98, 16, "cast", cap=False)
            b.face([F.p(.5 * math.cos(TAU * k / 16), .5 * math.sin(TAU * k / 16), .93) for k in range(16)], "pool")
        else:                                               # piscine rectangulaire, margelle claire
            w, h, c = 3.0 * s, 7.0 * s, .45
            for (s0, s1, d0, d1) in ((-w / 2 - c, w / 2 + c, -h / 2 - c, -h / 2), (-w / 2 - c, w / 2 + c, h / 2, h / 2 + c), (-w / 2 - c, -w / 2, -h / 2, h / 2), (w / 2, w / 2 + c, -h / 2, h / 2)):
                b.box(F, s0, s1, d0, d1, 0, .26, "stone_smooth", "#d8d0c0")
            b.flat(F, -w / 2, w / 2, -h / 2, h / 2, .14, "pool")


def plant(inst, z, plants, cars=()):
    for name, x, y, rot, s in plants:
        inst.add(name, (x, y, z), rot, s)
    for name, x, y, rot, col in cars:
        inst.add(autos.variante(name, x, y), (x, y, z), rot, 1., col)          # posées sur le dallage des cours, comme les plantes


def modules_for(used):
    return {}
