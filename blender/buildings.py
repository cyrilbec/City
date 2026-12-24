"""Transforme un bâtiment du plan (volumes + style) en murs percés, toitures et modules."""
import math
import random

import habiter
import modules
import ouvertures
import quotidien
import toits
from quotidien import Imp, Sag, wbox
from cityforge.geom import Poly, unit
from meshbuf import Frame, MeshBuf, shade
from night import NEONS
from commerce import KIND
from signs import SHOPS
from salissures import Dirt

FLAGS = ("flag_mg", "flag_mg", "flag_mg", "flag_us", "flag_us", "flag_la", "flag_fdl", "flag_saints", "flag_fr", "flag_rainbow")
IRON = ("#191d1c", "#191d1c", "#20261f", "#5f6c7c", "#5f6c7c", "#3d5648", "#46635a", "#cdbf98", "#d9d4c6", "#2a2f38")
Z0 = .16          # dessus du trottoir
R = modules.R
# volets poussés plus ou moins loin du mur (rad., volet gauche et droit) : s'ajoutent aux quatre de modules.AJAR
modules.AJAR.update({"open4": (.9, .22), "open5": (.18, .5), "open6": (1.25, .95), "open7": (.55, .58), "open8": (.08, 1.05), "open9": (.7, .06)})
NEW_AJAR = ("open4", "open5", "open6", "open7", "open8", "open9", "open1", "open2", "open3")


class Builder:
    def __init__(self, city, inst):
        self.city, self.inst, self.windows = city, inst, {}
        self.windows_light = {}
        self.hand = random.Random(91)                       # volets poussés à la main : jamais tous à plat
        self.shops = []                                     # devantures à garnir : (repère, longueur, genre)
        self.dirt = Dirt()                                  # salissures de façade (salissures.py)
        self.q = quotidien.Quotidien(self)                  # climatiseurs, câbles, enseignes pendues (quotidien.py)
        self.qr = random.Random(5107)                       # tirage à part : les volets de `hand` ne bougent pas
        self._fops, self._g_ops = {}, []                    # baies de la façade en cours, par étage

    def window_key(self, kind, w, h, shut):
        key = f"win_{kind}_{w:.2f}_{h:.2f}_{shut}"
        if key not in self.windows:
            self.windows[key] = modules.window(kind, w, h, shut)
            self.windows_light[key] = modules.window_light(kind, w, h, shut)
        return key

    def ajar(self):
        s = self.hand.choice(("open",) * 5 + ("open1", "open2", "open3", "open3"))
        return self.qr.choice(NEW_AJAR) if self.qr.random() < .6 else s       # la moitié des volets, d'autres angles

    # --------------------------------------------------------------- façade
    @staticmethod
    def levels(V, style):
        """Hauteur de chaque plancher puis du toit."""
        n, gh, fh = V["floors"], V["ground_h"], V["floor_h"]
        z = [0.] + [gh + fh * k for k in range(n)]
        if style == "pontalba" and n == 4:                  # attique bas sous la corniche
            z = [0., gh, gh + 4.5, gh + 8.7, z[-1]]
        return z

    def facade(self, b, F, L, levels, look, rng, role, upper=False, street_front=True):
        """Mur d'une façade avec ses baies. role : front | back | wing"""
        floors, gh = len(levels) - 1, levels[1]
        self._look = look
        mat, col = look["wall"], look["wall_color"]
        W = look["window"]
        if mat == "glass":
            b.wall(F, 0, L, 0, levels[-1], "glass", col)
            return
        kind, w, h0 = W["type"], W["w"], W["h"]
        shut = look["shutters"] and role == "front"
        pitch = max(look["bay"], 2 * w + .06 if shut else w + .7)
        n = max(0, int((L - .5) // pitch))
        if n < 1 and L > w + .5:
            n = 1
        z = 0.0
        self._fops, self._g_ops = {}, []
        imp = look["_imp"]
        for f in range(floors):
            H = levels[f + 1] - levels[f]
            ops = []
            boxed = set()
            if n and f == 0 and not upper and role == "front" and street_front:
                ops = self.ground_floor(L, H, n, look, rng)
            elif n:
                has_deck = look["gallery"] != "none" and role == "front" and f > 0
                k, h, sill = kind, min(h0, H - .75), 0.0
                if k == "french" and not (has_deck or (f == 0 and role == "wing")):
                    k, h = "sash", round(h * .74, 2)
                if k != "french":
                    sill = min(.8, max(.12, H - h - .55))
                if k == "french" and f > 0:
                    sill = .03
                h = round(min(h, H - sill - .35) * 10) / 10
                attic = look["style"] == "pontalba" and f == floors - 1
                if attic:                                   # petites baies carrées de l'attique
                    k, h, sill = "casement", .9, 1.
                for i in range(n):
                    state = "none"
                    if shut and not attic:
                        state = "closed" if rng.random() < .28 else self.ajar()
                    if k != "french" and sill > .3 and not has_deck and role == "front" and f > 0 and look["_green"] and rng.random() < .3 * look["_green"]:
                        self.inst.add(f"jardiniere{look['_box']}", F.p(L * (i + .5) / n, -.02, z + sill - .02), F.angle, (min(1.1, w), 1, 1))
                        boxed.add(i)
                    key = self.window_key(k, w, h, state)
                    ops.append((L * (i + .5) / n, w, sill, sill + h, key, 1.0, look["shutter"]))
            self.pierced(b, F, L, z, z + H, ops, mat, col, look["trim"])
            self.dirt.facade(b, F, L, z, z + H, f, ops, mat, col, role, upper)
            self._fops[f] = (z, ops)
            if f == 0 and role == "front" and street_front:
                self._g_ops = ops
            if role == "front" and n:
                self.q.windows(b, F, L, z, f, ops, boxed, look, imp, self.dirt, True, upper)
            if f and role == "front" and look["style"] != "wood" and mat != "wood":
                wbox(b, F, 0, L, -.05, 0, z - .1, z + .04, "trimc", look["trim"], lambda s, d, f=f: imp.band(s, L, f), 1e9)
            z += H
        if mat == "timber":
            self.beams(b, F, L, floors, gh, levels[-1] - levels[-2], max(1, n), rng)

    def ground_floor(self, L, H, n, look, rng):
        k = min(1., (H - .6) / 3.5)
        if look["_arched"] and L > 3.4 and H > 3.7:             # rez-de-chaussée à arcades vitrées
            k = min(1., (H - .7) / 3.25)
            m = max(1, int((L - .3) // 2.75))
            ops, d = [], rng.randrange(m)
            for i in range(m):
                if i == d or rng.random() < .22:
                    ops.append((L * (i + .5) / m, 1.3, .0, 3.25 * k, "arch_door", (1, 1, k), look["shutter"]))
                else:
                    ops.append((L * (i + .5) / m, 2.1, .0, 3.25 * k, f"arch_shop{KIND[look['_sign']]}", (1, 1, k), look["shutter"]))
            if rng.random() < .85:
                self._sign = (L * rng.uniform(.15, .85), min(H - 1.1, 2.95))
            return ops
        if look["shop"] and L > 3:
            m = max(1, int((L - .4) // 2.7))
            ops = [(L * (i + .5) / m, 2. * min(1, k + .1), .0, 2.95 * k, f"shop_{KIND[look['_sign']]}", (min(1, k + .1), 1, k), look["shutter"]) for i in range(m)]
            i = rng.randrange(m)
            if m > 1:
                ops[i] = (ops[i][0], 1.2, .0, 2.85 * k, "door", (1, 1, k), look["shutter"])
            if rng.random() < .6:
                self._sign = (L * rng.uniform(.2, .8), min(H - .9, 3.0))
            return ops
        W = look["window"]
        french = W["type"] == "french"
        h = round(min(W["h"], H - .8) * 10) / 10
        if not french:
            h = round(min(h, H - 1.5) * 10) / 10
        sill = .05 if french else .85
        ops, d = [], rng.randrange(n)
        for i in range(n):
            state = "none"
            if look["shutters"]:
                state = "closed" if rng.random() < .55 else self.ajar()
            key = self.window_key(W["type"], W["w"], h, state)
            ops.append((L * (i + .5) / n, W["w"], sill, sill + h, key, 1., look["shutter"]))
        kd = min(1., (H - .55) / 3.2)
        ops[d] = (ops[d][0], 1.2, 0., 2.85 * kd, "door", (1, 1, kd), look["shutter"])
        if french and n >= 4 and H > 3.8 and rng.random() < .6:
            e = 0 if d > n // 2 else n - 1
            ops[e] = (ops[e][0], 2.3 * .85, 0., 3.2, "carriageway", (.85, 1, 1), look["shutter"])
        return ops

    def entrance(self, F, c, w, lo, hi):
        """Numéro de rue au-dessus de la porte, boîte aux lettres à côté."""
        h = int(abs(F.o[0] * 7.3 + F.o[1] * 3.1))
        self.inst.add(f"numero:{400 + (h * 37) % 60 * 9}", F.p(c, -.0, hi + .13), F.angle)
        if h % 4 == 0:
            self.inst.add(("boite_lettres", "boite_lettres1", "boite_lettres", "boite_lettres2")[h // 4 % 4], F.p(c + w / 2 + .42, 0, lo + 1.05), F.angle)

    def pierced(self, b, F, L, z0, z1, ops, mat, col, trim):
        x = 0.0
        for c, w, lo, hi, key, scl, tint in sorted(ops, key=lambda o: o[0]):
            a, e, lo, hi = c - w / 2, c + w / 2, z0 + lo, z0 + hi
            b.wall(F, x, a, z0, z1, mat, col)
            b.wall(F, a, e, z0, lo, mat, col)
            if key.startswith("arch"):
                sx, _, sz = scl if isinstance(scl, tuple) else (1, 1, 1)
                rise = w / 2 / sx * sz
                zs = hi - rise
                pts = [(c - w / 2 * math.cos(math.pi * k / 14), zs + rise * math.sin(math.pi * k / 14)) for k in range(15)]
                for (xa, za), (xb, zb) in zip(pts, pts[1:]):
                    b.face([F.p(xa, 0, za), F.p(xb, 0, zb), F.p(xb, 0, z1), F.p(xa, 0, z1)], mat, col, [(xa, za), (xb, zb), (xb, z1), (xa, z1)])
                    b.face([F.p(xb, 0, zb), F.p(xa, 0, za), F.p(xa, R, za), F.p(xb, R, zb)], "trimc", trim)
                for q in ((F.p(a, 0, lo), F.p(a, R, lo), F.p(a, R, zs), F.p(a, 0, zs)), (F.p(e, R, lo), F.p(e, 0, lo), F.p(e, 0, zs), F.p(e, R, zs))):
                    b.face(list(q), "trimc", trim)
                self.inst.add(ouvertures.variante(self, key, F.p(c, 0, lo), self._look), F.p(c, 0, lo), F.angle, scl, tint, trim)
                if key == "arch_door":
                    self.entrance(F, c, w, lo, hi + .14)
                x = e
                continue
            b.wall(F, a, e, hi, z1, mat, col)
            if key == "door":
                self.entrance(F, c, w, lo, hi + .27)
            P = F.p
            for q, uv in (([P(a, 0, lo), P(a, R, lo), P(a, R, hi), P(a, 0, hi)], [(0, lo), (R, lo), (R, hi), (0, hi)]),
                          ([P(e, R, lo), P(e, 0, lo), P(e, 0, hi), P(e, R, hi)], [(0, lo), (R, lo), (R, hi), (0, hi)]),
                          ([P(e, 0, hi), P(a, 0, hi), P(a, R, hi), P(e, R, hi)], [(e, 0), (a, 0), (a, R), (e, R)]),
                          ([P(a, 0, lo), P(e, 0, lo), P(e, R, lo), P(a, R, lo)], [(a, 0), (e, 0), (e, R), (a, R)])):
                b.face(q, mat, col, uv)
            self.inst.add(ouvertures.variante(self, key, P(c, 0, lo), self._look), P(c, 0, lo), F.angle, scl, tint, trim)      # porte ouverte, autre modèle...
            x = e
        b.wall(F, x, L, z0, z1, mat, col)

    def beams(self, b, F, L, floors, gh, fh, n, rng):
        z = 0.
        for f in range(floors):
            H = gh if f == 0 else fh
            b.box(F, 0, L, -.05, 0, z + H - .2, z + H, "beam")
            if f:
                for i in range(n + 1):
                    s = min(max(L * i / n, .08), L - .08)
                    b.box(F, s - .08, s + .08, -.035, 0, z, z + H - .2, "beam")
                    if i < n and L / n > 1.5:
                        for s2, sg in ((L * i / n + .08, 1), (L * (i + 1) / n - .08, -1)):
                            e = s2 + sg * min(.45, L / n * .2)
                            q = [F.p(s2, -.03, z + .7), F.p(s2, -.03, z + .55), F.p(e, -.03, z), F.p(e + sg * .12, -.03, z)]
                            b.face(q if sg < 0 else q[::-1], "beam")
            z += H

    # -------------------------------------------------------------- galerie
    def gallery(self, b, F, L, D, levels, look, rng, kind, at_start, corner):
        """Galerie sur poteaux ou balcon.

        levels : hauteur de chaque plancher, puis du toit. at_start : l'angle de rue de gauche est contourné
        (et dessiné par la façade voisine). corner : (angle, profondeur voisine) si l'angle de droite l'est ; on y trace un arrondi.
        """
        I, rot, iron, trim = self.inst, F.angle, look["_iron"], look["trim"]
        floors = len(levels) - 1
        s0, s1 = (0. if at_start else .06), (L if corner else L - .06)
        decks = list(range(1, floors))
        if look["balcony_floors"] == "french":
            decks = [f for f in (1, floors - 1) if f > 0]
        if look["style"] == "pontalba":
            decks = [1, 2]
        posts = kind == "gallery"
        roofed = posts and look["_roofed"]
        rail = "rail" if look["_lace"] else "rail_plain"
        top = levels[floors]
        n = max(1, round((s1 - s0) / (2.7 if posts else 1.6)))
        # cordes du bord extérieur : (origine, angle, longueur), puis points d'appui des poteaux
        line = [(F.at(s0 + (s1 - s0) * k / n, -D + .03), (s1 - s0) / n, k) for k in range(n)]
        feet = [F.at(s0 + (s1 - s0) * k / n, -D + .03) for k in range(n + 1)]
        imp = look["_imp"]
        sag = Sag(imp, s0, s1, n)                           # affaissement : creux au milieu, nul aux deux bouts
        sline = [s0 + (s1 - s0) * k / n for k in range(n)]
        self._posts_s = [s0 + (s1 - s0) * k / n for k in range(n + 1)] if posts else []
        step = max(.3, (s1 - s0) / n / 3)

        def dzs(gi, u, f, k=1.):
            """Flèche du plancher f à l'abscisse u de la corde gi (les arrondis d'angle restent en place)."""
            return sag(sline[gi] + u, f) * k if gi < n else 0.
        arc = []
        if corner:
            turn, D2 = corner
            q = max(2, round(turn * D / 1.15)) // 2 * 2
            edge = lambda t, off=0.: F.at(L, 0, 0, turn * t).p(0, -(D + (D2 - D) * t) + off, 0)
            for k in range(q):
                A, B_ = edge(k / q, .03), edge((k + 1) / q, .03)
                l = math.dist(A[:2], B_[:2])
                arc.append((Frame(A, ((B_[0] - A[0]) / l, (B_[1] - A[1]) / l)), l, k))
            feet.append(F.at(L, 0, 0, turn / 2).at(0, -(D + D2) / 2 + .03))
            fan = [edge(k / 12, -.0) for k in range(13)]
        bac, pendu = habiter.plantation(look, F)              # jardinières et suspensions propres à la maison
        for f in decks:
            z = levels[f]
            zf = lambda s_, d_, f=f: sag(s_, f) * min(1., max(0., -d_ / D))     # le bord extérieur s'affaisse, le côté mur reste en place
            wbox(b, F, 0, L, -D, 0, z - .06, z, "planks", (1, 1, 1), zf, step)
            wbox(b, F, s0 - .02, s1, -D - .06, -D + .04, z - .27, z + .03, "trimc", trim, zf, step)
            wbox(b, F, s0 - .02, s1, -D - .1, -D - .06, z - .02, z + .03, "trimc", trim, zf, step)
            m = max(1, round(L / .62))
            for k in range(m + 1):
                I.add("joist", F.p(min(L - .04, max(.04, L * k / m)), 0, z - .06), rot, (1, D, 1), trim)
            self.dirt.deck(b, F, L, f, z, look["wall"], look["wall_color"])
            if corner:
                up = lambda P, dz: (P[0], P[1], P[2] + z + dz)
                O = F.p(L, 0, 0)
                for k in range(12):
                    A, B_ = fan[k], fan[k + 1]
                    b.face([up(O, 0), up(A, 0), up(B_, 0)], "planks")
                    b.face([up(O, -.06), up(B_, -.06), up(A, -.06)], "trimc", trim)
                    C, E = edge(k / 12, -.06), edge((k + 1) / 12, -.06)
                    b.face([up(C, -.27), up(E, -.27), up(E, .03), up(C, .03)], "trimc", trim, smooth=True)
                    b.face([up(C, .03), up(E, .03), up(B_, .03), up(A, .03)], "trimc", trim)
                    b.face([up(A, -.27), up(B_, -.27), up(E, -.27), up(C, -.27)], "trimc", trim)
                for k in (.25, .5, .75):
                    I.add("joist", F.p(L, 0, z - .06), rot + corner[0] * k, (1, D, 1), trim)
            party = look["_party"] and f == 1
            for gi, (G, span, k) in enumerate(line + arc):
                m = max(1, round(span / (1. if rail == "rail" else 1.1)))
                for q in range(m):
                    dz = dzs(gi, span * (q + .5) / m, f)
                    I.add(rail, G.p(span * q / m, 0, z + dz), G.angle, (span / m, 1, 1), iron)
                    if party:
                        I.add("garland", G.p(span * q / m, 0, z + .95 + dz), G.angle, (span / m, 1, 1))
                if party:
                    for q in range(max(1, round(span / 1.1))):
                        u = span * (q + .5) / max(1, round(span / 1.1))
                        I.add("pennant", G.p(u, 0, z + .95 + dzs(gi, u, f)), G.angle, 1., ("#5b2180", "#d9921b", "#5b2180", "#157a3c")[(k + q) % 4])
                above = f + 1 in decks or (f == floors - 1 and roofed)
                if above and look["_green"] and rng.random() < look["_green"]:
                    zc = levels[f + 1] - (.22 if f + 1 in decks else .5)
                    nom = rng.choice(("basket0", "basket1"))
                    I.add(nom if pendu is None else f"suspension{pendu}", G.p(span / 2, .22, zc), rng.uniform(0, 6), rng.uniform(.8, 1.12))
                if look["_green"] and rng.random() < look["_green"] * .6:
                    pn = rng.choice(("railpot0", "railpot1"))
                    u = span * rng.uniform(.1, .9)
                    ra, ech = rng.uniform(0, 6), rng.uniform(.9, 1.25)
                    if bac is None or span < 1.:
                        I.add(pn, G.p(u, -.16, z + .78 + dzs(gi, u, f)), ra, ech)
                    else:                                    # bac parallèle au garde-corps, centré pour ne pas dépasser la travée
                        u = min(max(u, .5), span - .5)
                        I.add(f"jardin_rail{bac}", G.p(u, 0, z + .975 + dzs(gi, u, f)), G.angle, (min(ech, 1.1), 1, 1))
                if look["_green"] and rng.random() < look["_green"] * .2:
                    u = span * rng.uniform(.2, .8)
                    I.add("plant", G.p(u, .4, z + dzs(gi, u, f, max(0., 1 - .4 / D))), rng.uniform(0, 6), rng.uniform(.8, 1.2))
            for s, flip in ((s0, at_start), (s1, corner)):
                if not flip:
                    m = max(1, round(D))
                    for q in range(m):
                        I.add(rail, F.p(s, -D + D * q / m, z), rot + math.pi / 2, (D / m, 1, 1), iron)
            if not posts:
                for G in feet:
                    sc = min(max((G.o[0] - F.o[0]) * F.u[0] + (G.o[1] - F.o[1]) * F.u[1], .05), L - .05)
                    I.add("console", F.p(sc, 0, z - .1), rot, (1, D, 1 if D > .8 else .7), iron)
                    self.dirt.console(b, F, sc, z, look["wall_color"])
        if posts:
            up_to = [f for f in range(1, floors) if f + 1 in decks or (f + 1 == floors and roofed)]
            stages = [(0, levels[1] - .27, "column", 0, 1)] + [(levels[f], (levels[f + 1] if f + 1 < floors else top - .45) - .27, "post" if look["_lace"] else "column", f, f + 1) for f in up_to]
            off = [[0., 0.] for _ in feet]                   # décalage du pied de chaque poteau : le sommet de l'étage d'en dessous
            for stage, (za, zb, m, la, lb) in enumerate(stages):
                for gi, G in enumerate(feet):
                    sg = s0 + (s1 - s0) * gi / n if gi <= n else None
                    zA = za + (sag(sg, la) if la and sg is not None else 0.)
                    zB = zb + (sag(sg, lb) if sg is not None else 0.)
                    k = 1. if stage == 0 else .55
                    nm, kx, ky = self.q.post(m, zB - zA, (imp.lean + imp.r.gauss(0, .005)) * k, (imp.lean_d + imp.r.gauss(0, .003)) * k)
                    I.add(nm, G.p(off[gi][0], off[gi][1], zA), G.angle, (1, 1, zB - zA), iron)
                    off[gi][0] += kx
                    off[gi][1] += ky
                    if look["_lace"] and m == "post":
                        I.add("bracket", G.p(off[gi][0], off[gi][1], zB), G.angle, 1., iron)
                if look["_lace"] or look["_frieze"]:
                    for gi, (G, span, _) in enumerate(line + arc):
                        k = max(1, round(span))
                        for q in range(k):
                            I.add("frieze", G.p(span * q / k, 0, zb + dzs(gi, span * (q + .5) / k, lb)), G.angle, (span / k, 1, 1), iron)
            if roofed:
                za, zc = top - .22, top - .55
                def eave(A, B_, C, E, dE=0., dC=0.):
                    """Pan de toit entre le mur (A, B) et la rive (C, E) ; dE, dC : affaissement de la rive à chaque bout."""
                    h = lambda P, z_: (P[0], P[1], F.o[2] + z_)
                    w = math.dist(A[:2], B_[:2]) or 1.
                    top_ = [h(E, zc + dE), h(C, zc + dC), h(B_, za), h(A, za)] if math.dist(A, B_) > 1e-6 else [h(E, zc + dE), h(C, zc + dC), h(A, za)]
                    b.face(top_, "roof", look["roof_color"])
                    b.face([(x, y, z_ - .06) for x, y, z_ in top_[::-1]], "trimc", trim)
                    b.face([h(E, zc - .16 + dE), h(C, zc - .16 + dC), h(C, zc + dC), h(E, zc + dE)], "trimc", trim)
                mt = max(3, math.ceil(L / 1.1))
                for j in range(mt):                         # pan coupé en tronçons qui suivent la flèche de la rive
                    sa, sb = L * j / mt, L * (j + 1) / mt
                    eave(F.p(sa, 0, 0), F.p(sb, 0, 0), F.p(sb, -D - .16, 0), F.p(sa, -D - .16, 0), sag(sa, floors), sag(sb, floors))
                if corner:
                    for k in range(12):
                        eave(F.p(L, 0, 0), F.p(L, 0, 0), edge((k + 1) / 12, -.16), edge(k / 12, -.16))
        if look["_bulbs"]:                                  # ampoules sous les planchers
            for f in decks:
                if f > 1 and rng.random() < .5:
                    continue
                for gi, (G, span, k) in enumerate(line + arc):
                    if posts or k % 2:
                        I.add("ampoule", G.p(span / 2, min(1., D * .55), levels[f] - .27 + dzs(gi, span / 2, f, max(0., 1 - (min(1., D * .55) - .03) / D))), 0, 1., look["_bulbs"])
        if look["_leds"] and decks:
            for f in decks:
                for gi, (G, span, k) in enumerate(line + arc):
                    for q in range(max(1, round(span))):
                        I.add("guirlande_led", G.p(span * q / max(1, round(span)), -.02, levels[f] + .95 + dzs(gi, span * (q + .5) / max(1, round(span)), f)), G.angle, (span / max(1, round(span)), 1, 1), look["_leds"])
        if rng.random() < look["_flags"] and floors > 1:
            for _ in range(rng.choice((1, 1, 2, 3))):
                fl = rng.choice(FLAGS)
                sf = L * rng.uniform(.1, .9)
                I.add(fl, F.p(sf, -D, levels[1] + .55 + sag(sf, 1)), rot, rng.uniform(.95, 1.15))
        habiter.galerie(self, F, L, D, levels, look, decks, line + arc, dzs, sag, roofed, posts, look["_street"])

    # ------------------------------------------------------------- toitures
    def roof(self, b, poly, slopes, pitch, z, look, wallmat, wallcol, mansard=False):
        """Toiture : chaque point monte selon sa distance à la rive la plus proche.

        `slopes` liste les arêtes formant égout ; les autres reçoivent un pignon.
        Une pente sur deux rives donne un toit à deux pans, sur toutes un toit en croupe.
        """
        planes = []
        for i, p, q, _ in poly.edges():
            if i in slopes:
                ux, uy, _l = unit(p, q)
                planes.append((i, -uy, ux, -uy * p[0] + ux * p[1], ux, uy))
        base = Poly(poly.pts, list(range(len(poly))))
        tan = math.tan(math.radians(pitch))
        layers = [(0., None, tan, 0.)]
        if mansard:
            w = 2.7 / math.tan(math.radians(70))
            layers = [(0., w, 2.7 / w, 0.), (w, None, math.tan(math.radians(14)), 2.7)]
        peak = 0.
        for lo, hi, t, h0 in layers:
            for i, nx, ny, k, ux, uy in planes:
                c = base
                for j, mx, my, m, _a, _b in planes:
                    if j != i and len(c) >= 3:
                        c = c.clip(nx - mx, ny - my, k - m)
                if len(c) >= 3 and lo:
                    c = c.clip(-nx, -ny, -(k + lo))
                if len(c) >= 3 and hi:
                    c = c.clip(nx, ny, k + hi)
                if len(c) < 3:
                    continue
                d = lambda p: nx * p[0] + ny * p[1] - k
                ht = lambda p: h0 + (d(p) - lo) * t
                sl = math.sqrt(1 + t * t)
                peak = max(peak, max(ht(p) for p in c.pts))
                b.face([(*p, z + ht(p)) for p in c.pts], "roof", look["roof_color"],
                       [(ux * p[0] + uy * p[1], d(p) * sl) for p in c.pts])
                for _, p, q, lab in c.edges():
                    if lab is not None and lab not in slopes:
                        ha, hb = ht(p), ht(q)
                        pts = [(*p, z), (*q, z), (*q, z + hb), (*p, z + ha)]
                        s = math.dist(p, q)
                        b.face(pts, wallmat, wallcol, [(0, z), (s, z), (s, z + hb), (0, z + ha)])
        return peak

    # ------------------------------------------------------------- bâtiment
    def building(self, b, B):
        rng = random.Random(B["seed"])
        look = dict(B["look"], style=B["style"])
        creole = look["window"]["type"] == "french" or B["style"] == "pontalba"
        look["_lace"] = creole and rng.random() < .72
        look["_frieze"] = creole and rng.random() < .4
        look["_roofed"] = rng.random() < .6
        look["_street"] = B["street"]
        look["_green"] = rng.choice((0, .3, .6, .9, 1.)) if creole else 0
        look["_sign"], look["_box"] = rng.randrange(len(SHOPS)), rng.randrange(4)
        busy = B["street"] in ("Bourbon St", "Royal St")
        look["_iron"] = rng.choice(IRON) if creole else "#191d1c"
        look["_arched"] = creole and look["shop"] and rng.random() < (.8 if busy else .5)
        look["_party"] = creole and rng.random() < (.4 if B["street"] == "Bourbon St" else .22 if busy else .05)
        look["_flags"] = 0 if not creole else .4 if busy else .14
        bourbon = B["street"] == "Bourbon St"
        look["_bulbs"] = None if not creole or rng.random() < (.05 if bourbon else .22) else rng.choice(("#ffb45a", "#ffb45a", "#ffc27a", "#ffa040", *(("#ff3020", "#b050ff", "#40ff80", "#ffa040") if bourbon else ())))
        look["_leds"] = rng.choice(("#a040ff", "#ff3040", "#40a0ff", "#ffb050", "#40ff70")) if creole and rng.random() < (.4 if bourbon else .05) else None
        look["_neon"] = None
        if bourbon and rng.random() < .62:
            self.n_neon = getattr(self, "n_neon", 0) + 3             # jamais deux fois le même côte à côte
            look["_neon"] = self.n_neon % len(NEONS)
        if B["style"] == "pontalba":
            look.update(_bulbs="#ffb45a", _leds=None, _lace=True, _frieze=True, _roofed=False, _green=.45, _arched=False, _party=False, _flags=.0, _iron="#c9c3b4", wall_color="#a4502f")
        look["_imp"] = imp = Imp(B, creole, busy)                # défauts de ce bâtiment (quotidien.py), graine à part
        streets = self.city["streets"]
        side_mat = look["wall"] if look["wall"] in ("wood", "stone", "glass", "brick") else "brick"
        side_col = look["wall_color"]
        if side_mat != look["wall"]:            # mitoyens : brique nue ou enduit passé
            if rng.random() < .5:
                side_mat, side_col = "stucco", shade(look["wall_color"], rng.uniform(.6, .85))
            else:
                side_col = rng.choice(("#6f4436", "#7d4a3a", "#5f3d33", "#86604d"))
        if look["wall"] == "timber":
            side_mat, side_col = "timber", look["wall_color"]
        front = B["front"]
        self._sign = None
        for vi, V in enumerate(B["volumes"]):
            poly = Poly(V["poly"]["pts"], V["poly"]["edges"])
            z = Z0 + V["z"]
            n = len(poly)
            labs = poly.labels
            edges = list(poly.edges())
            free = []
            for i, p, q, lab in edges:
                ux, uy, L = unit(p, q)
                F = Frame((*p, z), (ux, uy))
                hung_s, flag_done, lamp_s, vine_s = [], False, None, None
                along = ux * front[0] + uy * front[1]
                street = lab in streets
                is_front = along > .9 and street
                upper = V["z"] > 0
                role = None
                if V["role"] == "wing":
                    o = V["open_side"]
                    role = "front" if street else "wing" if uy * o[0] - ux * o[1] > .7 else None
                elif street or upper:
                    role = "front"
                elif along < -.7:
                    role = "back"
                elif look.get("_detached") or L > 4 and not street and self._is_gap(B, vi):
                    role = "back"
                if role:
                    free.append(i)
                    self.facade(b, F, L, self.levels(V, B["style"]), look, rng, role, upper, street)
                else:
                    b.wall(F, 0, L, 0, V["height"], side_mat, side_col)
                if role == "front":
                    c = look["cornice"]
                    H = V["height"]
                    e0 = c if labs[i - 1] in streets or upper else 0
                    e1 = c if labs[(i + 1) % n] in streets or upper else 0
                    for k, (dz0, dz1, dep) in enumerate(((-.42, -.28, .25), (-.28, -.12, .6), (-.12, .04, 1.))):
                        # corniche : un peu plus haute ou plus basse que celle du voisin, légèrement inclinée
                        wbox(b, F, -e0 * dep, L + e1 * dep, -c * dep, 0, H + dz0, H + dz1, "trimc", look["trim"],
                             (lambda s_, d_: max(imp.cor(s_, L), -.028)) if k == 2 else (lambda s_, d_: imp.cor(s_, L)), 1e9)
                    if not upper and look["wall"] not in ("wood", "glass", "timber"):
                        # soubassement : interrompu aux portes, portes-fenêtres et porches (il barrait le seuil jusqu'au 23/12)
                        s0 = 0.
                        for c_, w_, lo_, _h, key, *_ in sorted(self._g_ops if street else (), key=lambda o: o[0]):
                            if lo_ > .1 or "shop" in key:
                                continue
                            if c_ - w_ / 2 - .1 > s0 + .02:
                                b.box(F, s0, c_ - w_ / 2 - .1, -.04, 0, 0, .42, "trimc", shade(look["trim"], .55))
                            s0 = c_ + w_ / 2 + .1
                        if L > s0 + .02:
                            b.box(F, s0, L, -.04, 0, 0, .42, "trimc", shade(look["trim"], .55))
                    self.dirt.cornice(b, F, L, H, look["wall"], look["wall_color"])
                if street and not upper and V["role"] == "main" and look["gallery"] != "none" and L > 2.4:
                    sw = streets[lab]["sidewalk"]
                    D = min(sw - .32, 2.6) if look["gallery"] == "gallery" else min(1.0, sw - .4)
                    if D > .5:
                        nxt = labs[(i + 1) % n]
                        corner = None
                        if nxt in streets:
                            _, p2, q2, _ = edges[(i + 1) % n]
                            vx, vy, _l = unit(p2, q2)
                            turn = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
                            s2 = streets[nxt]["sidewalk"]
                            if turn > .3:
                                corner = (turn, min(s2 - .32, 2.6) if look["gallery"] == "gallery" else min(1.0, s2 - .4))
                        self.gallery(b, F, L, D, self.levels(V, B["style"]), look, rng, look["gallery"], labs[i - 1] in streets, corner)
                        if look["gallery"] == "gallery" and role == "front" and is_front and self.city.get("subtropical"):
                            hung_s = self.q.hung(F, L, D, self.levels(V, B["style"]), look, self._g_ops, self._posts_s,
                                                 quotidien.rnd("sign", B["seed"], i), .8 if B["style"] == "pontalba" else .4)
                if street and not upper and B["style"] == "pontalba":
                    self.pediments(b, F, L, V["height"], look)
                if role and not upper and V["height"] > 3 and look["wall"] not in ("glass", "timber"):      # descente d'eaux pluviales
                    s, zt = L - .14, V["height"] - .45
                    pts = [F.p(s, -look["cornice"] * .7, zt + .3), F.p(s, -.07, zt - .05), F.p(s, -.07, .3), F.p(s, -.2, .14)]
                    b.tube(pts, .045, "trimc", shade(look["trim"], .62), n=8, smooth=True)
                    for q in range(int(zt // 2)):
                        b.box(F, s - .06, s + .06, -.12, 0, 1.2 + 2 * q, 1.24 + 2 * q, "iron")
                    self.dirt.downpipe(b, F, s, zt, look["wall"], look["wall_color"])
                if role == "back" and not upper and L > 3 and rng.random() < .35:
                    self.inst.add("_clim", F.p(L - .8, -.35, .02), F.angle)
                if is_front and not upper:
                    meter = rng.random() < .3
                    if meter:
                        self.inst.add("compteur", F.p(.2, 0, 0), F.angle)
                    if look["_arched"] or look["shop"]:
                        self.shops.append((F, L, KIND[look["_sign"]], look["gallery"] == "none"))
                    if creole and L > 5 and look["gallery"] != "gallery" and rng.random() < .07:
                        vn = rng.choice(("lierre0", "lierre1", "bougainvillier"))
                        vine_s = L * rng.choice((.12, .88))
                        self.inst.add(vn, F.p(vine_s, -.01, 0), F.angle, (.8, 1, 1.15))
                    if self._sign:
                        s, zz = self._sign
                        if not any(abs(s - t) < 1.5 for t in hung_s):       # pas deux enseignes l'une sur l'autre sous la galerie
                            self.inst.add(f"neon:{look['_neon']}" if look["_neon"] is not None else f"enseigne:{look['_sign']}", F.p(s, 0, zz), F.angle)
                            flag_done = True
                        self._sign = None
                    if creole and rng.random() < .45:
                        sl = lamp_s = L * rng.choice((.04, .5, .96))
                        self.inst.add("gas_lamp", F.p(sl, 0, 2.75), F.angle)
                        self.dirt.lamp(b, F, sl, 2.75, look["wall_color"])
                    self.everyday(b, B, F, L, V, look, imp, i, meter, flag_done, lamp_s, vine_s)
            self._cap(b, B, V, poly, z, look, rng, side_mat, side_col, front, streets)

    def everyday(self, b, B, F, L, V, look, imp, i, meter, flag_done, lamp_s, vine_s):
        """Détails du quotidien d'une façade sur rue : câbles et coffrets, parabole, enseigne en drapeau au-dessus d'une porte."""
        levels = self.levels(V, B["style"])
        r = quotidien.rnd("day", B["seed"], i)
        habiter.facade(self, B, F, L, look, i, lamp_s, vine_s)
        if look["wall"] != "glass":
            self.q.cables(b, F, L, V["height"], levels, look, imp, self._fops, look["gallery"], lamp_s, vine_s, meter)
        if len(levels) > 2 and look["gallery"] == "none" and r.random() < imp.dish_p:
            self.q.dish_on(F, L, self._fops, levels, r)
        if not flag_done and look["gallery"] == "none" and not look["shop"] and self.city.get("subtropical") and r.random() < .13:
            doors = [(c, w) for c, w, lo, hi, key, *_ in self._g_ops if key == "door"]
            if doors:                                                # drapeau sur potence à côté de la porte (hôtel, bar, pension)
                c, w = doors[0]
                s = c + r.choice((-1, 1)) * (w / 2 + .75)
                if .9 < s < L - .9:
                    self.inst.add(f"enseigne:{r.randrange(len(SHOPS))}", F.p(s, 0, r.uniform(2.85, 3.05)), F.angle, r.uniform(.72, .88))

    def pediments(self, b, F, L, H, look):
        """Frontons de brique à œil-de-bœuf des immeubles Pontalba : aux extrémités et au centre."""
        w = min(6.6, L / 2)
        centres = (w, L / 2, L - w) if L > 40 else (L / 2,)
        col, trim, h = look["wall_color"], look["trim"], w * .4
        for c in centres:
            z = H + .04
            b.face([F.p(c - w, .02, z), F.p(c + w, .02, z), F.p(c, .02, z + h)], look["wall"], col, [(0, 0), (2 * w, 0), (w, h)])
            for s in (-1, 1):
                A = [F.p(c + s * (w + .45), -.45, z), F.p(c, -.45, z + h + .2), F.p(c, 8, z + h + .2), F.p(c + s * (w + .45), 8, z)]
                b.face(A if s < 0 else A[::-1], "roof", look["roof_color"], [(0, 0), (0, w), (8, w), (8, 0)] if s < 0 else [(8, 0), (8, w), (0, w), (0, 0)])
                q = [F.p(c + s * (w + .45), -.45, z - .28), F.p(c, -.45, z + h - .1), F.p(c, -.45, z + h + .2), F.p(c + s * (w + .45), -.45, z)]
                b.face(q if s < 0 else q[::-1], "trimc", trim)
                q = [F.p(c + s * (w + .45), -.45, z - .28), F.p(c, -.45, z + h - .1), F.p(c, .05, z + h - .1), F.p(c + s * (w + .45), .05, z - .28)]
                b.face(q[::-1] if s < 0 else q, "trimc", trim)
            zc, n = z + h * .42, 28
            P = lambda r_, k, d: F.p(c + r_ * math.cos(2 * math.pi * k / n), d, zc + r_ * math.sin(2 * math.pi * k / n))
            for k in range(n):
                b.face([P(.62, k, -.07), P(.85, k, -.07), P(.85, k + 1, -.07), P(.62, k + 1, -.07)], "trimc", trim)
                b.face([P(.85, k, -.07), P(.85, k, .02), P(.85, k + 1, .02), P(.85, k + 1, -.07)], "trimc", trim)
            b.face([P(.62, k, -.02) for k in range(n)], "leaded")
            for x in (-.2, .2):
                b.box(F, c + x - .02, c + x + .02, -.05, -.02, zc - .58, zc + .58, "trimc", trim)
                b.box(F, c - .58, c + .58, -.05, -.02, zc + x - .02, zc + x + .02, "trimc", trim)

    @staticmethod
    def _is_gap(B, vi):
        return B["style"] in ("shotgun_house", "suburban_house") and vi == 0

    def _cap(self, b, B, V, poly, z, look, rng, side_mat, side_col, front, streets):
        H = z + V["height"]
        kind = V["roof"]
        edges = list(poly.edges())
        along = {i: unit(p, q)[0] * front[0] + unit(p, q)[1] * front[1] for i, p, q, _ in edges}
        if kind == "shed":
            o = V["open_side"]
            sl = [i for i, p, q, _ in edges if unit(p, q)[1] * o[0] - unit(p, q)[0] * o[1] > .7]
            if sl:
                self.roof(b, poly, sl[:1], V["pitch"], H, look, side_mat, side_col)
                return
            kind = "flat"
        if kind == "flat":
            b.face([(*p, H) for p in poly.pts], "roof_flat")
            for i, p, q, lab in edges:
                ux, uy, L = unit(p, q)
                F = Frame((*p, H), (ux, uy))
                ph = .75 if lab in streets else .45
                m, c = (look["wall"], look["wall_color"]) if lab in streets else (side_mat, side_col)
                if m == "glass":
                    m = "stone"
                b.box(F, 0, L, 0, .24, 0, ph, m, c)
                b.box(F, -.03, L + .03, -.05, .29, ph, ph + .09, "trimc", look["trim"])
            toits.clutter(self.inst, poly, H, True, self.hand)
            if look["chimneys"] and V["role"] == "main":
                cx, cy = poly.centroid
                self.inst.add("chimney", (cx, cy, H), math.atan2(front[1], front[0]) + math.pi / 2)
            return
        fb = [i for i in along if abs(along[i]) > .7]
        sl = fb if kind in ("gable", "mansard") and len(fb) >= 2 else list(along)
        if kind == "mansard":
            sl = sorted(set(sl) | {i for i, _p, _q, lab in edges if lab in streets})
        toits.clutter(self.inst, poly, H, False, self.hand)
        peak = self.roof(b, poly, sl, V["pitch"], H, look, side_mat, side_col, kind == "mansard")
        tan = math.tan(math.radians(V["pitch"]))
        fi = max(along, key=lambda i: along[i])
        _, p, q, _ = edges[fi]
        ux, uy, L = unit(p, q)
        F = Frame((*p, H), (ux, uy))
        if look["dormers"] and L > 4.5 and kind != "hip" and peak > 2.2:
            n = max(1, int(L // (3.4 if kind == "gable" else 2.6)))
            off, dz = (1.5, tan * 1.5 - .05) if kind == "gable" else (.12, .3)
            for k in range(n):
                self.inst.add("dormer", F.p(L * (k + .5) / n, off, dz), F.angle, 1. if kind == "gable" else (1, .6, 1),
                              look["trim"], look["roof_color"])
        if look["chimneys"] and kind != "hip" and L > 3:
            _, far = poly.extent(-uy, ux)
            mid = (far - (-uy * p[0] + ux * p[1])) / 2
            spots = [.45] if L < 14 else [L * k / round(L / 9) for k in range(1, round(L / 9))]
            for s in spots:
                self.inst.add("chimney", F.p(s, mid, max(0, peak - 1.1)), F.angle + math.pi / 2)
