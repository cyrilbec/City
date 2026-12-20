"""Du préréglage au plan complet : rues, îlots, parcelles, bâtiments, mobilier."""
import math
import random

from .geom import Poly, contains, overlap_depth, rect, unit
from .layouts import LAYOUTS


CORNER_TYPES = ("napoleon_house",)               # repères posés sur une parcelle d'angle d'un îlot bâti (le reste de l'îlot est parcellé normalement)


def pick(rng, weights):
    items = [(k, w) for k, w in weights.items() if w > 0]
    r = rng.random() * sum(w for _, w in items)
    for k, w in items:
        r -= w
        if r <= 0:
            return k
    return items[-1][0]


def span(rng, v):
    return rng.uniform(*v) if isinstance(v, list) else v


def front_edge(poly, lab, direction=None):
    """Indice de la plus longue arête donnant sur la rue `lab` (dans cette direction)."""
    best = None
    for i, a, b, l in poly.edges():
        ux, uy, ln = unit(a, b)
        if l == lab and (direction is None or ux * direction[0] + uy * direction[1] > .999):
            if best is None or ln > best[0]:
                best = (ln, i)
    return best[1] if best else None


class City:
    def __init__(self, cfg):
        self.cfg = cfg
        self.rng = random.Random(cfg["seed"])
        self.blocks, self.parcels, self.buildings = [], [], []
        self.landmarks, self.props, self.streets = [], [], {}
        self._corners = {}                           # îlot -> repères d'angle (napoleon_house), taillés dans le parcellaire de l'îlot

    # ---------------------------------------------------------------- îlots
    def generate(self):
        cfg = self.cfg
        cells, self.streets = LAYOUTS[cfg["layout"]](cfg, self.rng)
        xs = [p[0] for c in cells for p in c.pts]
        ys = [p[1] for c in cells for p in c.pts]
        self.bounds = (min(xs), min(ys), max(xs), max(ys))
        self.half = max(max(map(abs, xs)), max(map(abs, ys)))
        self.centerlines = self._centerlines(cells)

        curb = lambda lab: self.streets[lab]["width"] / 2 - self._sidewalk(lab)
        walk = lambda lab: self._sidewalk(lab)
        for n, cell in enumerate(cells):
            slab = cell.inset(curb)
            land = slab.inset(walk)
            if len(land) < 3 or land.area < 40:
                continue
            kind = "park" if self.rng.random() < cfg["parks"]["share"] else "built"
            if cfg["layout"] == "radial" and n == 0:
                kind = "park"                        # la place centrale
            self.blocks.append({"id": len(self.blocks), "slab": slab, "land": land, "kind": kind})

        rows = self._place_landmarks()
        for b in self.blocks:
            if b["kind"] == "built":
                self._parcel_block(b, rows.get(b["id"], []))
            elif b["kind"] == "park":
                self._fill_park(b)
        self._street_props()
        self._water()
        return self

    def _sidewalk(self, lab):
        s = self.streets[lab]
        return min(self.cfg["sidewalk"][s["class"]], s["width"] / 2 - 1.2)

    def _centerlines(self, cells):
        seen, out = set(), []
        for c in cells:
            for _, a, b, lab in c.edges():
                key = tuple(sorted([(round(a[0], 1), round(a[1], 1)), (round(b[0], 1), round(b[1], 1))]))
                if key not in seen:
                    seen.add(key)
                    out.append({"street": lab, "a": a, "b": b})
        return out

    def find_block(self, streets):
        want = set(streets)
        hits = [b for b in self.blocks if want <= set(b["slab"].labels)]
        if not hits:
            raise ValueError(f"Aucun îlot n'est bordé par : {', '.join(streets)}")
        return hits[0]

    def _place_landmarks(self):
        """Un monument occupe un îlot entier ; une rangée (`row`) en borde un côté."""
        rows = {}
        for lm in self.cfg["landmarks"]:
            b = self.find_block(lm["streets"])
            if lm["type"] == "row":
                rows.setdefault(b["id"], []).append(lm)
                continue
            if lm["type"] in CORNER_TYPES:
                self._corners.setdefault(b["id"], []).append(lm)
                continue
            b["kind"] = "landmark"
            # Repère local : origine au milieu de la façade, x le long de la rue, y vers l'îlot.
            for _, p, q, lab in b["land"].edges():
                if lab == lm["facing"]:
                    ux, uy, ln = unit(p, q)
                    _, d1 = b["land"].extent(-uy, ux)
                    d0 = -uy * p[0] + ux * p[1]
                    self.landmarks.append({
                        "type": lm["type"], "block": b["id"],
                        "origin": ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2),
                        "angle": math.atan2(uy, ux), "width": ln, "depth": d1 - d0})
                    break
            else:
                raise ValueError(f"Monument {lm['type']} : « {lm['facing']} » ne borde pas l'îlot.")
        return rows

    # ------------------------------------------------------------ parcelles
    def district_for(self, pt, street):
        for d in self.cfg["districts"]:
            z = d["zone"]
            t = z.get("type", "all")
            if t == "all":
                return d
            if t == "radius" and math.hypot(*pt) <= z["max"] * self.half:
                return d
            if t == "band":
                v = pt[0 if z["axis"] == "x" else 1] / self.half
                if z.get("min", -9) <= v <= z.get("max", 9):
                    return d
            if t == "along" and street in z["streets"]:
                return d
        return self.cfg["districts"][-1]

    def _parcel_block(self, b, rows):
        corners = self._corners.get(b["id"])
        if not corners:
            return self._parcel_poly(b, b["land"], rows)
        # Îlot à repère d'angle : on parcelle d'abord l'îlot entier comme avant, pour consommer les mêmes tirages (les îlots suivants
        # ne bougent pas), puis on jette ce résultat et on recommence autour du repère avec un générateur à part.
        n = (len(self.parcels), len(self.buildings), len(self.props))
        self._parcel_poly(b, b["land"], rows)
        del self.parcels[n[0]:], self.buildings[n[1]:], self.props[n[2]:]
        keep, self.rng = self.rng, random.Random(f"{self.cfg['seed']}|coin|{b['id']}")
        try:
            pieces = self._corner_parcel(b, corners[0])
            for k, piece in enumerate(pieces):
                self._parcel_poly(b, piece, rows if k == 0 else [])
        finally:
            self.rng = keep

    def _corner_parcel(self, b, lm):
        """Réserve la parcelle d'angle d'un repère (façade principale sur `facing`, retour sur `corner`) et rend les deux
        morceaux convexes restants de l'îlot : tout ce qui est plus profond que la parcelle, puis la bande le long de `facing`."""
        land = b["land"]
        edges = lambda lab: sorted(((math.dist(p, q), p, q) for _, p, q, l in land.edges() if l == lab), reverse=True)
        fe, ce = edges(lm["facing"]), edges(lm["corner"])
        if not fe or not ce:
            raise ValueError(f"Repère {lm['type']} : « {lm['facing']} » et « {lm['corner']} » doivent border l'îlot.")
        _, p0, p1 = fe[0]
        _, c0, c1 = ce[0]
        if math.dist(c1, p0) > .5:
            raise ValueError(f"Repère {lm['type']} : « {lm['corner']} » doit se terminer à l'angle de départ de « {lm['facing']} » "
                             f"(angle à gauche de la façade, vue de la rue).")
        ux, uy, _l = unit(p0, p1)
        nx, ny = -uy, ux
        wx, wy, _l = unit(c0, c1)
        mx, my = -wy, wx
        wid, dep = lm.get("width", 12.6), lm.get("depth", 30.0)
        base, side = nx * p0[0] + ny * p0[1], mx * c1[0] + my * c1[1]
        res = land.clip(nx, ny, base + dep).clip(mx, my, side + wid)
        if len(res) < 3:
            raise ValueError(f"Repère {lm['type']} : la parcelle d'angle ne tient pas dans l'îlot.")
        far = land.clip(-nx, -ny, -(base + dep))
        strip = land.clip(nx, ny, base + dep).clip(-mx, -my, -(side + wid))
        pid = len(self.parcels)
        self.parcels.append({"id": pid, "block": b["id"], "poly": res, "front": lm["facing"], "use": "landmark", "district": lm["type"]})
        a, c = next((p, q) for _, p, q, l in res.edges() if l == lm["facing"])
        ln = math.dist(a, c)
        self.landmarks.append({
            "type": lm["type"], "block": b["id"], "parcel": pid, "facing": lm["facing"], "corner": lm["corner"], "etat": lm.get("etat", "patine"),
            "origin": ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2), "angle": math.atan2(c[1] - a[1], c[0] - a[0]),
            "width": ln, "depth": dep, "batie": lm.get("batie", 22.0)})
        yard = res.clip(-nx, -ny, -(base + lm.get("batie", 22.0) + 1.0))
        if len(yard) >= 3:
            self._scatter(yard, "courtyard_tree", self.cfg["courtyard_trees"] * yard.area / 40)
        return [p for p in (far, strip) if len(p) >= 3]

    def _parcel_poly(self, b, rest, rows):
        order = []
        for lm in rows:
            for _, p, q, lab in rest.edges():
                if lab == lm["facing"]:
                    order.append((p, q, lab, lm))
        done = {o[2] for o in order}
        edges = [(p, q, lab) for _, p, q, lab in rest.edges() if lab not in done and lab in self.streets]
        # Les rues principales et les longs côtés reçoivent les façades en premier.
        edges.sort(key=lambda e: (-self.streets[e[2]]["width"], -math.dist(e[0], e[1])))
        order += [(p, q, lab, None) for p, q, lab in edges]

        for p, q, lab, lm in order:
            if len(rest) < 3:
                break
            ux, uy, _ = unit(p, q)
            nx, ny = -uy, ux                         # vers l'intérieur
            base = nx * p[0] + ny * p[1]
            d = self.district_for(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), lab)
            if lm:
                depth = lm["depth"]
            else:
                _, far = rest.extent(nx, ny)
                total = far - base
                depth = d["depth"]
                if total < depth * 1.1:
                    depth = total                    # îlot mince : parcelles traversantes
                elif total < depth * 2.3:
                    depth = total / 2                # deux rangées dos à dos
            strip = rest.clip(nx, ny, base + depth)
            rest = rest.clip(-nx, -ny, -(base + depth))
            if len(strip) < 3:
                continue
            i = front_edge(strip, lab, (ux, uy))
            if i is None:
                self._courtyard(b, strip)
                continue
            if lm:
                self._add_parcel(b, strip, lab, d, style=lm["style"])
                continue
            a, c = strip.pts[i], strip.pts[(i + 1) % len(strip)]
            s0, s1 = sorted((ux * a[0] + uy * a[1], ux * c[0] + uy * c[1]))
            if s1 - s0 < 3:
                self._courtyard(b, strip)
                continue
            cuts, s = [], s0
            while s1 - s > d["frontage"][0] * 1.6:
                s += self.rng.uniform(*d["frontage"])
                if s1 - s < d["frontage"][0] * 0.8:
                    break
                cuts.append(s)
            piece = strip
            for cut in cuts:
                left, piece = piece.split(ux, uy, cut)
                self._add_parcel(b, left, lab, d)
            self._add_parcel(b, piece, lab, d)
        if len(rest) >= 3 and rest.area > 20:
            self._courtyard(b, rest)

    def _courtyard(self, b, poly):
        self.parcels.append({"id": len(self.parcels), "block": b["id"], "poly": poly,
                             "front": None, "use": "courtyard"})
        self._scatter(poly, "courtyard_tree", self.cfg["courtyard_trees"] * poly.area / 60)

    # ------------------------------------------------------------ bâtiments
    def _add_parcel(self, b, poly, lab, d, style=None):
        if len(poly) < 3 or lab not in poly.labels:
            if len(poly) >= 3:
                self._courtyard(b, poly)
            return
        pid = len(self.parcels)
        use = "built"
        if style is None and self.rng.random() < d["empty"]:
            use = "garden"
        self.parcels.append({"id": pid, "block": b["id"], "poly": poly, "front": lab,
                             "use": use, "district": d["name"]})
        if use == "garden":
            self._scatter(poly, "courtyard_tree", poly.area / 70)
            return
        sname = style or pick(self.rng, d["styles"])
        self._building(pid, poly, lab, d, sname, self.cfg["styles"][sname])

    def _building(self, pid, poly, lab, d, sname, st):
        rng = self.rng
        i = front_edge(poly, lab)
        p, q = poly.pts[i], poly.pts[(i + 1) % len(poly)]
        ux, uy, front = unit(p, q)
        nx, ny = -uy, ux
        base = nx * p[0] + ny * p[1]
        setback, depth = span(rng, st["setback"]), span(rng, st["depth"])
        _, far = poly.extent(nx, ny)
        depth = min(depth, far - base - setback)
        # Une parcelle traversante est bâtie jusqu'à la rue arrière.
        streets_behind = any(l in self.streets and l != lab for l in poly.labels)
        # Parcelle d'angle : le bâti doit aussi tenir l'alignement de la rue latérale.
        corner = None
        if not setback and not st["side_gap"]:
            for _, a, c, l in poly.edges():
                ex, ey, el = unit(a, c)
                if l in self.streets and l != lab and abs(ex * ux + ey * uy) < .5 and el > 3:
                    corner = 1 if ey * ux - ex * uy > 0 else -1      # 1 : rue à droite
            if corner and far - base - depth < 9:
                depth = far - base
        body = poly
        if setback:
            body = body.clip(-nx, -ny, -(base + setback), lab)
        if far - base - setback - depth > 2.5 or not streets_behind:
            body = body.clip(nx, ny, base + setback + depth)
        if st["side_gap"]:
            for _, a, c, l in list(body.edges()):
                if l is None:
                    ex, ey, _l = unit(a, c)
                    if abs(ex * ux + ey * uy) < 0.7:
                        body = body.clip(ey, -ex, ey * a[0] - ex * a[1] - st["side_gap"])
                        if len(body) < 3:
                            return
        if len(body) < 3 or body.area < 18 or lab not in body.labels:
            return
        floors = rng.randint(*st["floors"])
        gh, fh = span(rng, st["ground_h"]), span(rng, st["floor_h"])
        wall = pick(rng, st["wall"])
        palette = st["brick_colors"] if wall == "brick" else st["wall_colors"]
        gal = pick(rng, {**st["gallery"], "none": max(0.0, 1 - sum(st["gallery"].values()))})
        look = {
            "wall": wall, "wall_color": rng.choice(palette),
            "trim": rng.choice(st["trim_colors"]), "shutter": rng.choice(st["shutter_colors"]),
            "roof_color": rng.choice(st["roof_colors"]), "shutters": rng.random() < st["shutters"],
            "window": st["window"], "ground": st["ground"], "shop": rng.random() < d["shops"],
            "gallery": gal if floors > 1 else "none", "balcony_floors": st["balcony_floors"],
            "bay": span(rng, st["bay"]), "cornice": st["cornice"],
            "dormers": rng.random() < st["dormers"], "chimneys": rng.random() < st["chimneys"],
        }
        roof = pick(rng, st["roof"])
        vols = []
        tiers = st["tiers"] or [[1.0, 0]]
        z, foot, used = 0.0, body, 0
        for k, (frac, inset) in enumerate(tiers):
            n = max(1, round(floors * frac)) if k < len(tiers) - 1 else max(1, floors - used)
            if inset:
                cand = foot.inset(inset)
                if len(cand) < 3 or cand.area < 60:
                    n, cand = 0, None
                foot = cand or foot
            if n <= 0:
                continue
            h = (gh if k == 0 else fh) + (n - 1) * fh
            vols.append({"poly": foot, "z": z, "floors": n, "ground_h": gh if k == 0 else fh,
                         "floor_h": fh, "height": h, "roof": "flat", "pitch": st["pitch"], "role": "main"})
            z += h
            used += n
        vols[-1]["roof"] = roof
        back = base + setback + depth
        if (corner or rng.random() < st["rear_wing"]) and far - back > 6:
            wing = poly.clip(-nx, -ny, -back).clip(nx, ny, far if corner else min(far, back + rng.uniform(8, 16)))
            if len(wing) >= 3:
                lo, hi = wing.extent(ux, uy)
                w = min(6.5 if corner else 4.8, (hi - lo) * (.6 if corner else .5))
                side = corner < 0 if corner else rng.random() < .5
                wing = wing.clip(ux, uy, lo + w) if side else wing.clip(-ux, -uy, -(hi - w))
                if len(wing) >= 3 and wing.area > 18:
                    n = min(2, floors)
                    vols.append({"poly": wing, "z": 0.0, "floors": n, "ground_h": gh * .85,
                                 "floor_h": fh * .85, "height": (gh + (n - 1) * fh) * .85,
                                 "roof": "shed", "pitch": 22, "role": "wing",
                                 "open_side": [ux, uy] if side else [-ux, -uy]})
        yard = poly.clip(-nx, -ny, -(back + 2))
        if len(yard) >= 3 and yard.area > 25:
            blockers = [v["poly"].pts for v in vols]
            self._scatter(yard, "courtyard_tree", self.cfg["courtyard_trees"] * yard.area / 60, blockers)
        self.buildings.append({"id": len(self.buildings), "parcel": pid, "style": sname, "street": lab,
                               "front": [ux, uy], "volumes": vols, "look": look,
                               "seed": rng.randrange(1 << 30)})

    # -------------------------------------------------------------- mobilier
    def _prop(self, kind, x, y, rot=0.0, scale=1.0):
        self.props.append({"type": kind, "pos": (x, y), "rot": rot, "scale": scale})

    def _scatter(self, poly, kind, expected, avoid=()):
        rng = self.rng
        inner = poly.inset(1.4)
        if len(inner) < 3:
            return
        n = int(expected) + (rng.random() < expected % 1)
        (x0, x1), (y0, y1) = inner.extent(1, 0), inner.extent(0, 1)
        placed = []
        for _ in range(n * 12):
            if len(placed) >= n:
                break
            p = (rng.uniform(x0, x1), rng.uniform(y0, y1))
            if contains(inner.pts, [p], 0) and all(math.dist(p, o) > 3.5 for o in placed) \
                    and not any(contains(a, [p], 1.0) for a in avoid):
                placed.append(p)
                self._prop(kind, *p, rng.uniform(0, 6.28), rng.uniform(.75, 1.2))

    def _fill_park(self, b):
        self._scatter(b["land"], "park_tree", b["land"].area / 90)

    def _hors_axe(self, x, y, ux, uy):
        """Décale (x, y) le long du bord de rue s'il tombe sur l'axe du portail central d'une cathédrale, devant ses marches : on entre dans la nef à
        pied, un lampadaire planté là (1,3 m devant les marches) bloquait le passage. Aucun tirage aléatoire : le reste de la ville ne bouge pas."""
        for lm in self.landmarks:
            if lm["type"] != "st_louis_cathedral":
                continue
            c, e = math.cos(lm["angle"]), math.sin(lm["angle"])
            ox, oy = lm["origin"]
            s, d = (x - ox) * c + (y - oy) * e, -(x - ox) * e + (y - oy) * c       # s le long de la façade, d vers l'intérieur
            k = ux * c + uy * e                                                       # le bord de rue est-il parallèle à la façade ?
            if abs(s) < 2.6 and -5.0 < d < 0.0 and abs(k) > .5:
                cible = 2.7 if s >= 0 else -2.7
                x, y = x + ux * (cible - s) / k, y + uy * (cible - s) / k
        return x, y

    def _street_props(self):
        pr = self.cfg["props"]
        for b in self.blocks:
            for _, p, q, lab in b["slab"].edges():
                ux, uy, ln = unit(p, q)
                nx, ny = -uy, ux
                rot = math.atan2(uy, ux)
                if pr["lamp_spacing"]:
                    n = max(1, int(ln // pr["lamp_spacing"]))
                    for k in range(n):
                        s = ln * (k + .5) / n
                        self._prop("street_lamp", *self._hors_axe(p[0] + ux * s + nx * .45, p[1] + uy * s + ny * .45, ux, uy), rot)
                if pr["tree_spacing"] and self._sidewalk(lab) >= 3:
                    n = int((ln - 10) // pr["tree_spacing"])
                    for k in range(n):
                        s = 5 + (ln - 10) * (k + .5) / n + 2.5
                        if s < ln - 3:
                            self._prop("street_tree", p[0] + ux * s + nx * .9, p[1] + uy * s + ny * .9,
                                       self.rng.uniform(0, 6.28), self.rng.uniform(.8, 1.1))

    def _water(self):
        w = self.cfg["water"]
        self.water = None
        if w["side"] == "none":
            return
        x0, y0, x1, y1 = self.bounds
        d, W, far = w["distance"], w["width"], 900
        self.water = {
            "south": ([(x0 - far, y0 - d - W), (x1 + far, y0 - d - W), (x1 + far, y0 - d), (x0 - far, y0 - d)]),
            "north": ([(x0 - far, y1 + d), (x1 + far, y1 + d), (x1 + far, y1 + d + W), (x0 - far, y1 + d + W)]),
            "west": ([(x0 - d - W, y0 - far), (x0 - d, y0 - far), (x0 - d, y1 + far), (x0 - d - W, y1 + far)]),
            "east": ([(x1 + d, y0 - far), (x1 + d + W, y0 - far), (x1 + d + W, y1 + far), (x1 + d, y1 + far)]),
        }[w["side"]]

    # -------------------------------------------------------------- contrôle
    def check(self):
        """Vérifie le plan terminé, indépendamment de la façon dont il a été construit."""
        errs = []
        by_block = {}
        for b in self.buildings:
            par = self.parcels[b["parcel"]]
            if b["street"] not in par["poly"].labels:
                errs.append(f"bâtiment {b['id']} sans accès à la rue")
            for v in b["volumes"]:
                if not contains(par["poly"].pts, v["poly"].pts):
                    errs.append(f"bâtiment {b['id']} déborde de sa parcelle")
                by_block.setdefault(par["block"], []).append((b["id"], v["poly"].pts))
        for b in self.blocks:
            inside = [p for p in self.parcels if p["block"] == b["id"]]
            for p in inside:
                if not contains(b["land"].pts, p["poly"].pts):
                    errs.append(f"parcelle {p['id']} déborde de l'îlot {b['id']}")
            if b["kind"] == "built":
                gap = abs(sum(p["poly"].area for p in inside) - b["land"].area)
                if gap > 0.02 * b["land"].area + 5:
                    errs.append(f"îlot {b['id']} : {gap:.0f} m² non attribués")
            vols = by_block.get(b["id"], [])
            for i in range(len(vols)):
                for j in range(i + 1, len(vols)):
                    if vols[i][0] != vols[j][0] and overlap_depth(vols[i][1], vols[j][1]) > 0.05:
                        errs.append(f"bâtiments {vols[i][0]} et {vols[j][0]} se chevauchent")
        for i in range(len(self.blocks)):
            for j in range(i + 1, len(self.blocks)):
                if overlap_depth(self.blocks[i]["slab"].pts, self.blocks[j]["slab"].pts) > 0.05:
                    errs.append(f"îlots {i} et {j} se chevauchent")
        return errs

    # ---------------------------------------------------------------- export
    def to_dict(self):
        r = lambda pts: [[round(x, 3), round(y, 3)] for x, y in pts]
        poly = lambda p: {"pts": r(p.pts), "edges": p.labels}
        return {
            "format": "cityforge/1", "units": "m", "name": self.cfg["name"], "seed": self.cfg["seed"],
            "north_deg": self.cfg["north_deg"], "bounds": [round(v, 2) for v in self.bounds],
            "lamp": self.cfg["props"]["lamp"], "signs": self.cfg["props"]["signs"], "crowd": self.cfg["props"]["crowd"], "skyline": self.cfg["props"]["skyline"], "outskirts": self.cfg["props"]["outskirts"],
            "streets": {k: {**v, "sidewalk": self._sidewalk(k)} for k, v in self.streets.items()},
            "centerlines": [{"street": c["street"], "pts": r([c["a"], c["b"]])} for c in self.centerlines],
            "blocks": [{"id": b["id"], "kind": b["kind"], "slab": poly(b["slab"]), "land": poly(b["land"])}
                       for b in self.blocks],
            "parcels": [{**p, "poly": poly(p["poly"])} for p in self.parcels],
            "buildings": [{**b, "volumes": [{**v, "poly": poly(v["poly"])} for v in b["volumes"]]}
                          for b in self.buildings],
            "landmarks": self.landmarks, "props": self.props,
            "water": r(self.water) if self.water else None,
        }
