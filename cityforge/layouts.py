"""Trames de rues. Chaque trame renvoie (cellules, rues).

Une cellule est un Poly mesuré à l'axe des rues ; ses étiquettes d'arêtes sont
des identifiants de rue. `rues` associe à chaque identifiant sa classe, son
emprise (largeur de façade à façade) et son nom.
"""
import math

from .geom import Poly, rect, unit


def _street(streets, sid, cls, cfg, name=None, width=None):
    streets[sid] = {
        "name": name or sid,
        "class": cls,
        "width": width if width is not None else cfg["widths"][cls],
    }
    return sid


def grid(cfg, rng):
    g = cfg["grid"]
    streets = {}

    def axis(names, count, size, axis_name):
        n = len(names) if names else count + 1
        lo, hi = size if isinstance(size, list) else (size, size)
        pos, ids = [0.0], []
        for i in range(n):
            nm = names[i] if names else f"{axis_name}{i + 1}"
            main = nm in g["main"] or (g["main_every"] and i % g["main_every"] == 0)
            _street(streets, nm, "main" if main else "minor", cfg,
                    width=g["street_widths"].get(nm))
            ids.append(nm)
        for i in range(n - 1):
            half = (streets[ids[i]]["width"] + streets[ids[i + 1]]["width"]) / 2
            pos.append(pos[-1] + half + rng.uniform(lo, hi))
        mid = pos[-1] / 2
        return ids, [p - mid for p in pos]

    xs, px = axis(g["x_streets"], g["columns"], g["block_w"], g["x_prefix"])
    ys, py = axis(g["y_streets"], g["rows"], g["block_h"], g["y_prefix"])

    # Déformation légère : chaque carrefour bouge un peu, les rues restent continues.
    jit = g["jitter"]
    node = {
        (i, j): (px[i] + rng.uniform(-jit, jit), py[j] + rng.uniform(-jit, jit))
        for i in range(len(px)) for j in range(len(py))
    }
    cells = []
    for j in range(len(py) - 1):
        for i in range(len(px) - 1):
            cells.append(Poly(
                [node[i, j], node[i + 1, j], node[i + 1, j + 1], node[i, j + 1]],
                [ys[j], xs[i + 1], ys[j + 1], xs[i]]))

    # Rues partielles : elles ne coupent que certains îlots (ex. Orleans St).
    for s in g["partial_streets"]:
        _street(streets, s["name"], s.get("class", "minor"), cfg, width=s.get("width"))
        a, b = s["between"]
        j0, j1 = ys.index(s["from"]), ys.index(s["to"])
        rows = {frozenset((ys[j], ys[j + 1])) for j in range(min(j0, j1), max(j0, j1))}
        out = []
        for c in cells:
            labs = set(c.labels)
            if a in labs and b in labs and any(r <= labs for r in rows):
                cx = c.centroid[0]
                out += [p for p in c.split(1, 0, cx, s["name"]) if len(p) > 2]
            else:
                out.append(c)
        cells = out
    return cells, streets


def organic(cfg, rng):
    """Tissu ancien : cellules de Voronoï, avec des avenues entre noyaux."""
    o = cfg["organic"]
    R, size = o["radius"], o["block_size"]
    n = max(6, int(math.pi * R * R / (size * size)))
    sites = []
    tries = 0
    while len(sites) < n and tries < n * 200:
        tries += 1
        r, a = R * math.sqrt(rng.random()), rng.uniform(0, 2 * math.pi)
        p = (r * math.cos(a), r * math.sin(a))
        mind = size * (0.45 + 0.4 * (1 - o["irregularity"]))
        if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > mind * mind for q in sites):
            sites.append(p)
    bound = [(R * math.cos(2 * math.pi * k / 40) * (1 + 0.08 * math.sin(3 * k * 0.157 + 1)),
              R * math.sin(2 * math.pi * k / 40) * (1 + 0.08 * math.sin(3 * k * 0.157 + 1)))
             for k in range(40)]
    nuclei = [(0.0, 0.0)] + [
        (0.62 * R * math.cos(t), 0.62 * R * math.sin(t))
        for t in (2 * math.pi * (k + rng.uniform(-.2, .2)) / max(1, o["nuclei"])
                  for k in range(o["nuclei"]))]

    def owner(p):
        return min(range(len(nuclei)),
                   key=lambda k: (p[0] - nuclei[k][0]) ** 2 + (p[1] - nuclei[k][1]) ** 2)

    def cell(i, pts):
        c = Poly(bound, ["boundary"] * len(bound))
        x, y = pts[i]
        for j, (a, b) in sorted(enumerate(pts), key=lambda t: (t[1][0]-x)**2 + (t[1][1]-y)**2):
            if j == i:
                continue
            c = c.clip(a - x, b - y, (a * a + b * b - x * x - y * y) / 2, (min(i, j), max(i, j)))
            if len(c) < 3:
                break
        return c

    for _ in range(o["relax"]):
        sites = [cell(i, sites).centroid for i in range(len(sites))]

    streets = {}
    _street(streets, "boundary", "main", cfg, "Boulevard de ceinture")
    own = [owner(s) for s in sites]
    cells = []
    for i in range(len(sites)):
        c = cell(i, sites)
        if len(c) < 3:
            continue
        for k, lab in enumerate(c.labels):
            if lab != "boundary":
                main = own[lab[0]] != own[lab[1]]
                sid = f"{'A' if main else 'R'}{lab[0]}-{lab[1]}"
                if sid not in streets:
                    _street(streets, sid, "main" if main else "minor", cfg)
                c.labels[k] = sid
        cells.append(c)
    return cells, streets


def radial(cfg, rng):
    """Ville en étoile : place centrale, boulevards rayonnants et anneaux."""
    r = cfg["radial"]
    S, rings = r["spokes"], [r["plaza_radius"] + r["ring_step"] * k for k in range(r["rings"] + 1)]
    off = rng.uniform(0, 2 * math.pi)
    ang = [off + 2 * math.pi * (k + rng.uniform(-.12, .12)) / S for k in range(S)]
    streets = {}
    for k in range(S):
        _street(streets, f"Avenue {k + 1}", "main", cfg)
    for k in range(len(rings)):
        main = k in (0, len(rings) - 1)
        _street(streets, f"Anneau {k + 1}", "main" if main else "minor", cfg)
    pt = lambda rad, a: (rad * math.cos(a), rad * math.sin(a))
    cells = [Poly([pt(rings[0], a) for a in ang], ["Anneau 1"] * S)]
    count = [0]

    def subdivide(c):
        ux, uy, w, h = c.longest_axis()
        if w <= r["block_size"] * 1.35:
            return [c]
        count[0] += 1
        sid = _street(streets, f"Rue {count[0]}", "minor", cfg)
        lo, hi = c.extent(ux, uy)
        cut = lo + (hi - lo) * rng.uniform(.42, .58)
        a, b = c.split(ux, uy, cut, sid)
        return subdivide(a) + subdivide(b)

    for k in range(S):
        a0, a1 = ang[k], ang[(k + 1) % S]
        for j in range(len(rings) - 1):
            c = Poly([pt(rings[j], a0), pt(rings[j + 1], a0), pt(rings[j + 1], a1), pt(rings[j], a1)],
                     [f"Avenue {k + 1}", f"Anneau {j + 2}", f"Avenue {(k + 1) % S + 1}", f"Anneau {j + 1}"])
            cells += subdivide(c)
    return cells, streets


LAYOUTS = {"grid": grid, "organic": organic, "radial": radial}
