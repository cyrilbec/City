"""Végétation spontanée et salissures des murs nus : fougères, figuier rampant et lierre, mousse des toits.

Passe d'après-coup, séparée de buildings.py : elle relit les volumes de city.json (et les copies déjà posées dans `inst`),
refait les arêtes de toit avec `Builder.roof` (sur un enregistreur) et ne dépend d'aucun tirage du plan ni du bâtiment :
chaque choix a sa graine, tirée de la position. Même fiche, même ville ; sans cette passe, la ville est inchangée.

- mousse et lichens : plaques semi-transparentes sur les pans (matériau `veg_toit`), plus denses à l'égout et au nord ;
  voiles autour des cheminées (`veg_toit_c`) ;
- fougères, herbes et coussinets de mousse : copies sur corniches, rebords, appuis de fenêtre et pieds de mur ;
- figuier rampant et lierre : modules plaqués sur les murs nus et pignons visibles, les murs de cour et de clôture ;
- salissures (salissures.mur_nu) sur les murs mitoyens visibles.
Densité inégale : un facteur par îlot, puis par bâtiment ; beaucoup de bâtiments restent nus.
"""
import math
import random

import bpy

from materials import N
from meshbuf import ID, Frame, MeshBuf, lin, shade

NAMES = ("figuier", "lierre", "moss", "veg_toit", "veg_toit_c")


# ------------------------------------------------------------------ matériaux
def _leaf(name, a, b, rough, tr):
    n = N(name)
    rnd = n.new("ShaderNodeNewGeometry").outputs["Random Per Island"]
    col = n.mix(rnd, a, b)
    n.out(col, rough, Specular_IOR_Level=.2)
    t, mx = n.new("ShaderNodeBsdfTranslucent"), n.new("ShaderNodeMixShader")
    n.set(t.inputs[0], n.mix(rnd, (a[0] * 3.2, a[1] * 3.2, a[2] * 2), (b[0] * 2.6, b[1] * 2.4, b[2] * 1.6)))
    mx.inputs[0].default_value = tr
    o = next(x for x in n.nt.nodes if x.type == "OUTPUT_MATERIAL")
    n.nt.links.new(n.b.outputs[0], mx.inputs[1])
    n.nt.links.new(t.outputs[0], mx.inputs[2])
    n.nt.links.new(mx.outputs[0], o.inputs["Surface"])


def _moss_color(n, p, tint):
    """Mousse verte, lichen gris-vert et petites rosettes de lichen orangé, par plages. tint : teinte propre à la plaque (Col)."""
    patch = n.noise(n.scale(p, (1.6, 1.6, 1.6)), 1., 3, .6)
    moss = n.mix(n.noise(p, 9., 4, .6), (.010, .021, .006), (.036, .054, .016))
    lich = n.mix(n.ramp(n.noise(p, 3.3, 3, .6), .45, .7, 0., .7), moss, (.13, .14, .1))
    dots = n.ramp(n.noise(p, 38., 2, .7), .62, .7)
    orange = n.mix(n.math("MULTIPLY", dots, n.ramp(n.noise(p, 2.2, 2), .5, .65)), lich, (.42, .25, .05))
    col = n.mix(n.ramp(patch, .45, .6), orange, n.mul(moss, (.7, .85, .6)))
    return n.mul(col, tint)


def ensure():
    """Crée les matériaux, une seule fois (après ceux de materials.py et photo.py)."""
    if NAMES[0] in bpy.data.materials:
        return
    _leaf("figuier", (.03, .075, .012), (.1, .2, .03), .42, .4)
    _leaf("lierre", (.012, .032, .01), (.05, .1, .025), .5, .3)
    n = N("moss")
    p = n.pos()
    n.out(n.mix(n.new("ShaderNodeNewGeometry").outputs["Random Per Island"], (.04, .075, .016), (.11, .15, .04)), 1., n.bump(n.noise(p, 60, 3, .7), .6, .01))
    # plaques de mousse sur les pans : u = intensité de la plaque, v = distance à l'égout (m), le long du pan
    n = N("veg_toit")
    p = n.pos()
    uv = n.uv()
    dose, v = n.sep(uv, 0), n.sep(uv, 1)
    edge = n.ramp(v, 3.2, .1, 0., 1.)                                    # plus dense au bas du pan
    low = n.noise(n.scale(p, (1.2, 1.2, 1.2)), 1., 5, .62)
    fine = n.noise(p, 16., 3, .6)
    big = n.noise(n.scale(p, (.35, .35, .35)), 1., 3, .6)                  # grandes plages : certaines parties du pan restent nues
    x = n.math("ADD", n.math("ADD", n.math("MULTIPLY", edge, n.math("ADD", .24, n.math("MULTIPLY", dose, .5))), n.math("MULTIPLY", n.math("SUBTRACT", low, .5), 1.1)),
               n.math("ADD", n.math("MULTIPLY", n.math("SUBTRACT", fine, .5), .25), n.math("MULTIPLY", n.math("SUBTRACT", big, .5), .9)))
    a = n.math("MULTIPLY", n.ramp(x, .26, .5), .9)
    n.out(_moss_color(n, p, n.attr("Col")), .96, n.bump(n.noise(p, 90., 3, .7), .5, .006), Specular_IOR_Level=.05)
    n.set(n.b.inputs["Alpha"], a)
    # voile autour d'une cheminée : u, v = coordonnées dans le disque (rayon 1)
    n = N("veg_toit_c")
    p = n.pos()
    uv = n.uv()
    r = n.math("SQRT", n.math("ADD", n.math("MULTIPLY", n.sep(uv, 0), n.sep(uv, 0)), n.math("MULTIPLY", n.sep(uv, 1), n.sep(uv, 1))))
    low = n.noise(n.scale(p, (1.4, 1.4, 1.4)), 1., 5, .62)
    fine = n.noise(p, 16., 3, .6)
    x = n.math("ADD", n.math("SUBTRACT", 1., r), n.math("ADD", n.math("MULTIPLY", n.math("SUBTRACT", low, .5), .7), n.math("MULTIPLY", n.math("SUBTRACT", fine, .5), .2)))
    n.out(_moss_color(n, p, n.attr("Col")), .96, n.bump(n.noise(p, 90., 3, .7), .5, .006), Specular_IOR_Level=.05)
    n.set(n.b.inputs["Alpha"], n.math("MULTIPLY", n.ramp(x, .3, .62), .9))


# ------------------------------------------------------------------ analyse des volumes
Z0 = .16                       # dessus du trottoir (comme buildings.Z0)
MOUSSE_P, FOUGERE_P, PIED_P = .45, .3, .22              # part des bâtiments concernés (avant le facteur d'îlot)
MUR_P = .08                                             # part des murs nus visibles couverts de plantes


class Index:
    """Volumes de la ville rangés par cases : hauteur du voisin devant un point."""
    CELL = 24.

    def __init__(self, city):
        from toits import inside
        self.inside, self.grid = inside, {}
        for B in city["buildings"]:
            for vi, V in enumerate(B["volumes"]):
                pts = V["poly"]["pts"]
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                rise = 0.
                if V["roof"] != "flat":
                    w = min(max(xs) - min(xs), max(ys) - min(ys))
                    rise = math.tan(math.radians(V["pitch"])) * w * (.25 if V["roof"] != "shed" else .5)
                it = (min(xs), min(ys), max(xs), max(ys), pts, Z0 + V["z"] + V["height"] + rise, (B["id"], vi))
                for cx in range(int(min(xs) // self.CELL), int(max(xs) // self.CELL) + 1):
                    for cy in range(int(min(ys) // self.CELL), int(max(ys) // self.CELL) + 1):
                        self.grid.setdefault((cx, cy), []).append(it)

    def top_at(self, x, y, me):
        best = None
        for x0, y0, x1, y1, pts, top, key in self.grid.get((int(x // self.CELL), int(y // self.CELL)), ()):
            if key != me and x0 <= x <= x1 and y0 <= y <= y1 and (best is None or top > best) and self.inside(pts, x, y):
                best = top
        return best

    def runs(self, me, p, ux, uy, L, zbase, top):
        """Tronçons visibles d'un mur (arête p, direction u, longueur L, base à zbase, haut `top` au-dessus de la base) :
        [(s0, s1, bas)], `bas` = hauteur du toit voisin qui le cache (0 : sol)."""
        n, out = max(2, int(L / .5)), []
        for k in range(n):
            s0, s1 = L * k / n, L * (k + 1) / n
            sm = (s0 + s1) / 2
            t = self.top_at(p[0] + ux * sm + uy * .3, p[1] + uy * sm - ux * .3, me)
            lo = 0. if t is None or t - zbase < .2 else t - zbase
            if lo > top - .7:
                continue
            if out and abs(s0 - out[-1][1]) < 1e-6 and abs(lo - out[-1][2]) < .5:
                out[-1] = (out[-1][0], s1, max(lo, out[-1][2]))
            else:
                out.append((s0, s1, lo))
        return out


KEEP = {}                       # îlot -> MeshBuf des bâtiments, déposé par build_city (couleurs réelles des murs)


def keep(k, b):
    KEEP[k] = b


def wall_colors(b):
    """Murs d'un îlot : {(x0, y0, x1, y1, z) : (matériau, couleur)} lu dans les faces à quatre sommets (bas du mur de p vers q)."""
    names = {i: n for n, i in b.mats.items()}
    out, off = {}, 0
    for sz, mi in zip(b.sizes, b.mat):
        if sz == 4 and names[mi] in ("brick", "stucco", "stone", "wood", "timber"):
            (x0, y0, z0), (x1, y1, z1) = b.v[off], b.v[off + 1]
            if abs(z0 - z1) < 1e-4 and b.v[off + 2][2] - z0 > 1.:
                out[(round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2), round(z0, 2))] = (names[mi], b.col[off])
        off += sz
    return out


class Rec:
    """Enregistreur qui remplace le MeshBuf pour Builder.roof : garde les faces de toit et de pignon."""

    def __init__(self):
        self.roof, self.gable = [], []

    def face(self, pts, mat, col=None, uv=None, smooth=False):
        (self.roof if mat == "roof" else self.gable).append((pts, uv))


def roof_of(B, V, poly, look, front, streets):
    """Refait les pans de toit de buildings._cap : (toit plat ?, enregistreur)."""
    from buildings import Builder
    from cityforge.geom import unit
    edges = list(poly.edges())
    along = {i: unit(p, q)[0] * front[0] + unit(p, q)[1] * front[1] for i, p, q, _ in edges}
    kind, rec, z = V["roof"], Rec(), Z0 + V["z"] + V["height"]
    if kind == "shed":
        o = V["open_side"]
        sl = [i for i, p, q, _ in edges if unit(p, q)[1] * o[0] - unit(p, q)[0] * o[1] > .7]
        if not sl:
            return True, rec
        Builder.roof(None, rec, poly, sl[:1], V["pitch"], z, look, "_g", "#888888")
        return False, rec
    if kind == "flat":
        return True, rec
    fb = [i for i in along if abs(along[i]) > .7]
    sl = fb if kind in ("gable", "mansard") and len(fb) >= 2 else list(along)
    if kind == "mansard":
        sl = sorted(set(sl) | {i for i, _p, _q, lab in edges if lab in streets})
    Builder.roof(None, rec, poly, sl, V["pitch"], z, look, "_g", "#888888", kind == "mansard")
    return False, rec


def _plane(pts):
    """Plan z = a x + b y + c d'une face 3D (moindres carrés sur trois points non alignés)."""
    (x0, y0, z0), (x1, y1, z1) = pts[0], pts[1]
    for x2, y2, z2 in pts[2:]:
        det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(det) > 1e-4:
            a = ((z1 - z0) * (y2 - y0) - (z2 - z0) * (y1 - y0)) / det
            b = ((x1 - x0) * (z2 - z0) - (x2 - x0) * (z1 - z0)) / det
            return a, b, z0 - a * x0 - b * y0
    return None


# ------------------------------------------------------------------ choix des plantes
SUB_LEDGE = (("fougere_resu0", 3.), ("fougere_resu1", 2.), ("fougere_petite0", 2.), ("fougere_petite1", 1.), ("herbe_fente0", 1.), ("herbe_fente1", 1.), ("mousse_coussin", 1.4))
TMP_LEDGE = (("herbe_fente0", 3.), ("herbe_fente1", 2.), ("mousse_coussin", 1.5))
SUB_FOOT = (("fougere_petite0", 2.), ("fougere_petite1", 1.), ("herbe_fente0", 2.), ("herbe_fente1", 2.), ("fougere_resu1", 1.))
TMP_FOOT = (("herbe_fente0", 3.), ("herbe_fente1", 2.))


def _pick(r, table):
    return r.choices([k for k, _w in table], [w for _k, w in table])[0]


def _scale(name, r):
    return r.uniform(.8, 1.5) if name.startswith(("fougere_resu", "mousse")) else r.uniform(.7, 1.3)


def _wall_plants(r, F, runs, top, zb, sub, inst, grass):
    """Plaque de figuier ou de lierre sur un mur nu : grimpe du sol (tronçon sans toit voisin), sinon retombe du sommet."""
    cand = [(s0, s1, lo) for s0, s1, lo in runs if s1 - s0 >= 1.8 and top(s0) - lo >= 1.6]
    if not cand:
        return
    s0, s1, lo = r.choice(cand)
    w = min(s1 - s0, r.uniform(2.4, 7.))
    a = r.uniform(s0, s1 - w)
    nmod = max(1, round(w / 2.2))
    fig = sub and r.random() < .62
    hang = lo > .2 or not grass or r.random() < .25
    for q in range(nmod):
        s = a + w * (q + .5) / nmod
        ht = top(s) - lo
        if hang:
            sz = min(r.uniform(.8, 1.4), (ht - .1) / 2.2)
            if sz < .5:
                continue
            name = ("figuier_haut%d" if fig else "lierre_haut%d") % r.randrange(2)
            inst.add(name, F.p(s, 0, zb + top(s) + (.0 if lo > .2 else 0) - .08), F.angle, (w / nmod / 2.2 * r.uniform(1., 1.15), 1., sz))
        else:
            sz = min(r.uniform(.75, 1.5), (ht - .3) / 3.2)
            if sz < .45:
                continue
            name = ("figuier%d" % r.randrange(3)) if fig else ("lierre_mur%d" % r.randrange(2))
            inst.add(name, F.p(s, 0, zb + lo), F.angle, (w / nmod / 2.2 * r.uniform(1., 1.15), 1., sz))


# ------------------------------------------------------------------ passe principale
def pose(city, inst, coll, sub):
    """À appeler après la construction des bâtiments et avant `inst.build`. sub : ville subtropicale (fougères, figuier)."""
    from cityforge.geom import Poly, unit
    import salissures
    ensure()
    salissures.ensure()
    streets = city["streets"]
    idx = Index(city)
    nd = math.radians(city.get("north_deg", 0))
    north = (-math.sin(nd), math.cos(nd))
    blk = {P["id"]: P["block"] for P in city["parcels"]}
    bfac, sal, mou = {}, {}, {}
    for k in {P["block"] for P in city["parcels"]}:
        bfac[k] = random.Random(f"vegb|{k}").choice((.1, .35, .7, 1., 1., 1.4, 1.8))
        sal[k], mou[k] = MeshBuf(), MeshBuf()
    cols = {k: wall_colors(KEEP[k]) for k in sal if k in KEEP}
    KEEP.clear()
    faces = {}                                              # pans moussus par case : pour les cheminées
    stat = {"fougeres": 0, "murs": 0, "plantes": 0, "clotures": 0}
    for B in city["buildings"]:
        k = blk[B["parcel"]]
        bf = bfac[k]
        r = random.Random(f"veg|{B['id']}|{B['seed']}")
        look, front = B["look"], B["front"]
        dose_m = r.uniform(.35, 1.) if r.random() < MOUSSE_P * bf * (1. if sub else .3) else 0.
        nfern = r.randint(2, 8) if r.random() < FOUGERE_P * bf * (1. if sub else .25) else 0
        foot = r.random() < PIED_P * bf * (1. if sub else .5)
        dirty = r.uniform(.4, 1.2) * (.5 + .5 * bf)
        wcol = look["wall_color"] if look["wall"] in ("wood", "stone", "brick", "timber") else "#7a4638"
        wmat = look["wall"] if look["wall"] in ("wood", "stone", "brick", "timber") else "brick"
        for vi, V in enumerate(B["volumes"]):
            poly = Poly(V["poly"]["pts"], V["poly"]["edges"])
            labs, n = poly.labels, len(poly)
            z0, Hh = Z0 + V["z"], V["height"]
            flat, rec = roof_of(B, V, poly, look, front, streets)
            if rec.roof and dose_m:                         # mousse et lichens sur les pans
                _moss(r, rec, dose_m, north, mou[k], faces, k)
            for i, p, q, lab in poly.edges():
                ux, uy, L = unit(p, q)
                if L < .5:
                    continue
                F = Frame((*p, z0), (ux, uy))
                street = lab in streets
                # ---- rebords : corniche sur rue, chaperon des toits plats
                if V["z"] == 0 and nfern:
                    if street and L > 2:
                        for _ in range(max(0, round(r.uniform(0, nfern) * L / 18))):
                            s = r.choice((r.uniform(.4, L - .4), r.uniform(.3, 1.2), L - r.uniform(.3, 1.2)))
                            nm = _pick(r, SUB_LEDGE if sub else TMP_LEDGE)
                            inst.add(nm, F.p(max(.3, min(L - .3, s)), -look["cornice"] * r.uniform(.2, .85), Hh + .04), F.angle + r.uniform(-.25, .25), _scale(nm, r))
                            stat["fougeres"] += 1
                    elif flat and L > 2.5 and r.random() < .5:
                        nm = _pick(r, SUB_LEDGE if sub else TMP_LEDGE)
                        inst.add(nm, F.p(r.uniform(.5, L - .5), .13, Hh + (.45 if not street else .75) + .09), F.angle, _scale(nm, r))
                        stat["fougeres"] += 1
                if foot and street and V["z"] == 0 and L > 2.5:      # pied de mur : joints du trottoir
                    for _ in range(r.randint(1, 3)):
                        nm = _pick(r, SUB_FOOT if sub else TMP_FOOT)
                        s = r.choice((L - .14 + r.uniform(-.3, .1), r.uniform(.3, L - .3)))
                        inst.add(nm, F.p(max(.2, min(L - .2, s)), -.1 - r.uniform(0, .06), 0), F.angle + r.uniform(-.4, .4), _scale(nm, r))
                        stat["fougeres"] += 1
                # ---- mur nu (sans ouvertures) : le même classement que buildings.building
                along = ux * front[0] + uy * front[1]
                if V["role"] == "wing":
                    o = V["open_side"]
                    role = "front" if street else "wing" if uy * o[0] - ux * o[1] > .7 else None
                elif street or V["z"] > 0:
                    role = "front"
                elif along < -.7:
                    role = "back"
                elif L > 4 and B["style"] in ("shotgun_house", "suburban_house") and vi == 0:
                    role = "back"
                else:
                    role = None
                if role is None and L > 1.2:
                    ph = 0. if not flat else .45
                    gab = _gables(rec, p, ux, uy, L, z0)
                    top = (lambda s, g=gab, hh=Hh + ph: hh + _interp(g, s))
                    runs = idx.runs((B["id"], vi), p, ux, uy, L, z0, Hh)
                    if runs:
                        stat["murs"] += 1
                        rs = random.Random(f"mur|{B['id']}|{vi}|{i}")
                        mt, cl = cols.get(k, {}).get((round(p[0], 2), round(p[1], 2), round(q[0], 2), round(q[1], 2), round(z0, 2)), (wmat, wcol))
                        salissures.mur_nu(sal[k], F, runs, top, cl, mt, rs, dirty)
                        if rs.random() < MUR_P * (bf if sub else .3):
                            _wall_plants(rs, F, runs, top, 0., sub, inst, True)
                            stat["plantes"] += 1
    # ---- clôtures de cour sur rue (comme build_city.ground)
    detached = {B["parcel"] for B in city["buildings"] if B["style"] in ("suburban_house", "shotgun_house")}
    for P in city["parcels"]:
        pts, labs = P["poly"]["pts"], P["poly"]["edges"]
        for i, lab in enumerate(labs):
            if lab in streets and P["id"] not in detached and not (P["use"] == "built" and lab == P["front"]) and P["use"] != "landmark":
                p, q = pts[i], pts[(i + 1) % len(pts)]
                ux, uy, L = unit(p, q)
                if L < 2:
                    continue
                F = Frame((*p, Z0), (ux, uy))
                rs = random.Random(f"clo|{P['id']}|{i}")
                bf = bfac[P["block"]]
                if rs.random() < .6:                                    # salissures du mur de clôture (face sur rue à d = .22)
                    salissures.mur_nu(sal[P["block"]], Frame(F.p(0, .22, 0), (ux, uy)), [(.3, L - .3, 0.)], lambda s: 2.7, "#80493a", "brick", rs,
                                      rs.uniform(.4, 1.1) * (.5 + .5 * bf))
                if rs.random() < .16 * bf * (1. if sub else .4):
                    Fw = Frame((*p, Z0), (ux, uy))
                    _fence_plants(rs, Fw, L, sub, inst)
                    stat["clotures"] += 1
    # ---- appuis de fenêtre
    for key, rows in list(inst.pts.items()):
        if key.startswith("win_sash") or key.startswith("win_casement"):
            for x, y, z, rot, *_ in rows:
                f = .5 + .5 * math.sin(x / 41. + 1.1) * math.sin(y / 33. + .4)
                rs = random.Random(f"sill|{x:.2f}|{y:.2f}|{z:.2f}")
                if rs.random() < (.05 if sub else .015) * f * 2:
                    nm = _pick(rs, SUB_FOOT if sub else TMP_FOOT)
                    Fw = Frame((x, y, z), (math.cos(rot), math.sin(rot)))
                    inst.add(nm, Fw.p(rs.uniform(-.25, .25), -.06, 0), rot + rs.uniform(-.5, .5), rs.uniform(.5, .9))
                    stat["fougeres"] += 1
    # ---- voiles autour des cheminées
    for x, y, z, rot, *_ in inst.pts.get("chimney", ()):
        _chimney(x, y, z, faces, mou)
    for k in sal:
        for buf, nm in ((sal[k], "mur"), (mou[k], "mousse")):
            if buf.v:
                ob = buf.build(f"ilot_{k:03d}_{nm}", coll)
                ob.visible_shadow = False
    return stat


# ------------------------------------------------------------------ outils de la passe
def _interp(g, s):
    """Hauteur du pignon au-dessus de l'égout à l'abscisse s (segments (s0, h0, s1, h1))."""
    for s0, h0, s1, h1 in g:
        if s0 - 1e-3 <= s <= s1 + 1e-3 and s1 - s0 > 1e-6:
            return h0 + (h1 - h0) * (s - s0) / (s1 - s0)
    return 0.


def _gables(rec, p, ux, uy, L, z0):
    """Pignons enregistrés qui reposent sur l'arête (p, u, L) : segments (s0, h0, s1, h1), triés."""
    out = []
    for pts, _uv in rec.gable:
        (ax, ay, az), (bx, by, bz), (cx, cy, cz), (dx, dy, dz) = pts
        da = abs((ax - p[0]) * uy - (ay - p[1]) * ux)
        db = abs((bx - p[0]) * uy - (by - p[1]) * ux)
        if da < .06 and db < .06:
            s0, s1 = (ax - p[0]) * ux + (ay - p[1]) * uy, (bx - p[0]) * ux + (by - p[1]) * uy
            if s1 - s0 > .05:
                out.append((s0, dz - az, s1, cz - bz))
    return sorted(out)


def _moss(r, rec, dose, north, buf, faces, k):
    """Plaques de mousse sur les pans d'un bâtiment : plus au nord, moins sur les pentes raides."""
    for pts, uv in rec.roof:
        pl = _plane(pts)
        if not pl:
            continue
        a, b, c = pl
        g = math.hypot(a, b)
        if g < .05:
            continue
        o = -(a * north[0] + b * north[1]) / g                 # +1 : le pan descend vers le nord
        dp = dose * (1 + .7 * o) * (.4 if g > 1.4 else 1.) * r.uniform(.6, 1.15)
        dp = max(0., min(1., dp))
        if dp < .18:
            continue
        nz = 1 / math.sqrt(1 + g * g)
        off = (-a * nz * .014, -b * nz * .014, nz * .014)
        t = r.uniform(.8, 1.1)
        col = (t, t * r.uniform(.92, 1.), t * .9)
        buf.face([(x + off[0], y + off[1], z + off[2]) for x, y, z in pts], "veg_toit", col, [(dp, w[1]) for w in uv])
        cx, cy = sum(x for x, _y, _z in pts) / len(pts), sum(y for _x, y, _z in pts) / len(pts)
        faces.setdefault((int(cx // 10), int(cy // 10)), []).append((pts, pl, buf, dp, col))


def _chimney(x, y, z, faces, mou):
    """Voile de mousse et de lichen de part et d'autre d'une cheminée posée sur un pan moussu."""
    from cityforge.geom import Poly
    from toits import edge_dist, inside
    rs = random.Random(f"chim|{x:.2f}|{y:.2f}")
    R = 1.35
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for pts, (a, b, c), buf, dp, col in faces.get((int(x // 10) + dx, int(y // 10) + dy), ()):
                if abs(a * x + b * y + c - z) > 2.4:
                    continue
                poly2 = [(px, py) for px, py, _z in pts]
                edges = [(poly2[i], poly2[(i + 1) % len(poly2)]) for i in range(len(poly2))]
                if not inside(poly2, x, y) and edge_dist(edges, x, y) > .9:
                    continue
                if rs.random() > .8 * min(1., dp + .2):
                    continue
                P = Poly(poly2, [None] * len(poly2))
                for nx, ny, cc in ((1, 0, x + R), (-1, 0, -(x - R)), (0, 1, y + R), (0, -1, -(y - R))):
                    if len(P) >= 3:
                        P = P.clip(nx, ny, cc)
                if len(P) < 3:
                    continue
                g = math.hypot(a, b)
                nz = 1 / math.sqrt(1 + g * g)
                buf.face([(px - a * nz * .016, py - b * nz * .016, a * px + b * py + c + nz * .016) for px, py in P.pts], "veg_toit_c", col,
                         [((px - x) / R, (py - y) / R) for px, py in P.pts])


def _fence_plants(rs, F, L, sub, inst):
    """Figuier ou lierre sur un mur de clôture de 2,8 m (face sur rue à d = 0,22)."""
    w = min(L - .8, rs.uniform(2.2, 6.))
    if w < 1.6:
        return
    a = rs.uniform(.4, L - .4 - w)
    n = max(1, round(w / 2.2))
    fig = sub and rs.random() < .6
    for q in range(n):
        name = ("figuier%d" % rs.randrange(3)) if fig else ("lierre_mur%d" % rs.randrange(2))
        inst.add(name, F.p(a + w * (q + .5) / n, .215, 0), F.angle, (w / n / 2.2 * rs.uniform(1., 1.15), 1., rs.uniform(.6, .85)))
