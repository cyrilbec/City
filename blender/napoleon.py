"""Napoléon (Napoleon House, 500 rue de Chartres, angle de la rue St. Louis) : volume et façades extérieures.

Repère de la parcelle d'angle posé par cityforge (`landmarks`, type `napoleon_house`). Hypothèses tirées des photos de
references/napoleon_house/ (1978, deux photos récentes de l'angle ; référence visée : l'état patiné) :
- le bâtiment tient l'angle : façade courte de 4 travées sur Chartres, façade longue de 7 travées sur St. Louis (vue du carrefour,
  la rue St. Louis est à gauche, Chartres à droite) ; trois niveaux, croupe d'ardoise, belvédère octogonal, lucarnes cintrées ;
- rez-de-chaussée : marquise continue sur poteaux de fonte le long des deux rues, entrée d'angle en retrait sous un poteau d'angle ;
- 1er étage : portes-fenêtres, balcon de fonte sur consoles (travées 1 à 3 sur Chartres, 1 à 6 sur St. Louis), garde-corps seul
  à la travée d'angle ; 2e étage : fenêtres plus courtes ; volets à persiennes vert-turquoise ;
- cour à l'arrière de la parcelle, murée, avec un portail sur St. Louis.

Repères : `C` = façade sur la rue `facing`, s depuis l'angle ; `G` = façade sur la rue `corner`, s depuis le fond vers l'angle ;
`H` = mur mitoyen côté Toulouse ; `Rr` = mur arrière sur cour. Aucun tirage ne consomme les générateurs du plan ou de `Builder`.
"""
import math
import random

import salissures
from details import octagon
from meshbuf import Frame, shade
from quotidien import Imp, wbox

Z0 = .16
LV = (0., 4.2, 8.7, 12.2)                   # planchers puis corniche (hauteurs relatives au trottoir)
NOTCH = 2.2                                 # retrait de l'entrée d'angle
AJAR = ("open", "open1", "open2", "open3", "open4", "open5", "open6", "open7", "open8", "open9")

PAL = {
    "patine": {"wall": "#dcc99f", "wall_g": "#c8ab74", "trim": "#e3d6b4", "frame": "#dccaa3", "frame_g": "#25332d", "shutter": "#1f7f77", "iron": "#27604f", "awning": "#324a3d",
               "roof": "#4a4947", "cap": "#aab5aa", "cupola": "#d7c493", "cheek": "#c8b68f", "arch": "#8fa592", "yard": "#b9a98a",
               "dose": 2.3, "closed": (.62, .82)},
    "recent": {"wall": "#bdb4a3", "wall_g": "#a99f8a", "trim": "#cbc3b2", "frame": "#e9e6dc", "frame_g": "#2a2f2d", "shutter": "#6a837b", "iron": "#2a3030", "awning": "#4a4f4a",
               "roof": "#4a4947", "cap": "#c9cbc2", "cupola": "#cdac70", "cheek": "#b8a89a", "arch": "#8e9591", "yard": "#b9ad9a",
               "dose": .8, "closed": (.4, .65)},
}


def footprint(lm):
    """Emprise au sol du bâtiment (rectangle, repère de la ville) : pour les cours et les plantations alentour."""
    c, s = math.cos(lm["angle"]), math.sin(lm["angle"])
    hw, Db = lm["width"] / 2, min(lm.get("batie", 22.), lm["depth"] - 5.)
    P = lambda a, d: (lm["origin"][0] + c * a - s * d, lm["origin"][1] + s * a + c * d)
    return [P(-hw, 0), P(hw, 0), P(hw, Db), P(-hw, Db)]


def centres(L, n, corner_at_end, pier_c=1.15, pier_f=.75):
    """Centres des n travées d'une façade de longueur L ; liste (rang depuis l'angle, centre, entraxe)."""
    pitch = (L - pier_c - pier_f) / n
    out = []
    for i in range(n):
        c = (L - pier_c - pitch * (i + .5)) if corner_at_end else (pier_c + pitch * (i + .5))
        out.append((i, c, pitch))
    return out


def punch(b, F, L, z0, z1, ops, mat, col, reveal=.14):
    """Mur plein percé de baies rectangulaires (centre, largeur, bas, haut) avec vitre en fond."""
    x = 0.
    for c, w, lo, hi in sorted(ops):
        a, e = c - w / 2, c + w / 2
        b.wall(F, x, a, z0, z1, mat, col)
        b.wall(F, a, e, z0, lo, mat, col)
        b.wall(F, a, e, hi, z1, mat, col)
        b.face([F.p(a, 0, lo), F.p(a, reveal, lo), F.p(a, reveal, hi), F.p(a, 0, hi)], mat, col)
        b.face([F.p(e, reveal, lo), F.p(e, 0, lo), F.p(e, 0, hi), F.p(e, reveal, hi)], mat, col)
        b.face([F.p(e, 0, hi), F.p(a, 0, hi), F.p(a, reveal, hi), F.p(e, reveal, hi)], mat, col)
        b.face([F.p(a, 0, lo), F.p(e, 0, lo), F.p(e, reveal, lo), F.p(a, reveal, lo)], mat, col)
        b.face([F.p(a, reveal, lo), F.p(e, reveal, lo), F.p(e, reveal, hi), F.p(a, reveal, hi)], "pane", ((e - a), hi - lo, .8),
               [(0, 0), (1, 0), (1, 1), (0, 1)])
        x = e
    b.wall(F, x, L, z0, z1, mat, col)


class Napoleon:
    def __init__(self, b, F0, lm, inst, bd):
        self.b, self.inst, self.bd, self.lm = b, inst, bd, lm
        self.pal = PAL.get(lm.get("etat", "patine"), PAL["patine"])
        self.rng = random.Random(f"napoleon|{lm['origin'][0]:.1f}|{lm['origin'][1]:.1f}")
        self.W = lm["width"]
        self.Db = min(lm.get("batie", 22.), lm["depth"] - 5.)
        self.H = LV[-1]
        st = bd.city["streets"]
        self.Dc = max(1., st[lm["facing"]]["sidewalk"] - .35)        # profondeur de la marquise le long de la façade principale
        self.Ds = max(1., st[lm["corner"]]["sidewalk"] - .35)        # ... et le long du retour
        self.sw = (st[lm["facing"]]["sidewalk"], st[lm["corner"]]["sidewalk"])
        o = F0.p(-self.W / 2, 0, Z0)
        self.C = Frame(o, F0.u)
        C = self.C
        self.G = Frame(C.p(0, self.Db, 0), (C.u[1], -C.u[0]))
        self.Hh = Frame(C.p(self.W, 0, 0), C.v)
        self.Rr = Frame(C.p(self.W, self.Db, 0), (-C.u[0], -C.u[1]))
        self.imp = Imp({"seed": int(abs(lm["origin"][0] * 100)) % 100003, "style": "napoleon_house", "street": lm["facing"]}, True, False)
        self.look = {"wall_color": self.pal["wall"], "trim": self.pal["trim"]}

    # ------------------------------------------------------------------ façades
    def window_ops(self, f, cs, balcony):
        """Baies de l'étage f (1 ou 2) : cs = [(rang, centre, entraxe)]."""
        p, r = self.pal, self.rng
        ops = []
        for i, c, pitch in cs:
            closed = r.random() < p["closed"][f - 1]
            state = "closed" if closed else r.choice(AJAR)
            if f == 1:
                key = self.bd.window_key("french", 1.2, 2.95, state)
                ops.append((c, 1.2, .03, 2.98, key, 1., p["shutter"]))
            else:
                key = self.bd.window_key("sash", 1.15, 2.1, state)
                ops.append((c, 1.15, .7, 2.8, key, 1., p["shutter"]))
        return ops

    def ground_ops(self, Lg, n, corner_at_end, door):
        p, r = self.pal, self.rng
        pitch = Lg / n
        ops = []
        for i in range(n):
            c = (i + .5) * pitch
            if i == door:
                ops.append((c, 1.2, 0., 2.85, "door", (1., 1., 1.), p["shutter"]))
            else:
                key = self.bd.window_key("french", 1.3, 3.1, "none")
                ops.append((c, 1.3, .06, 3.16, key, 1., p["shutter"]))
        return ops

    def stage(self, F, L, f, ops, upper):
        b, bd, p = self.b, self.bd, self.pal
        z0, z1 = LV[f], LV[f + 1]
        wall = p["wall"] if upper else p["wall_g"]
        bd.pierced(b, F, L, z0, z1, ops, "stucco", wall, p["frame"] if upper else p["frame_g"])
        bd.dirt.facade(b, F, L, z0, z1, f, ops, "stucco", wall, "front", upper)
        if upper and bd.dirt.cur is not None and bd.dirt.cur[0] is F:
            c = bd.dirt.cur
            bd.dirt.cur = (c[0], c[1], p["dose"], c[3])                  # la patine du Napoléon : plus de coulures que la moyenne
        if upper:
            bd.q.windows(b, F, L, z0, f, ops, set(), self.look, self.imp, bd.dirt, True, True)

    def marbrures(self, F, L, ops, z0, z1, f, wall):
        """Grandes plaques sombres dans les trumeaux : marbrures de l'enduit."""
        sb = salissures.buf(self.b)
        r = random.Random(f"napo|marb|{F.o[0]:.1f}|{F.o[1]:.1f}|{f}")
        xs = [0.] + [x for c, w, *_ in sorted(ops) for x in (c - w / 2 - .15, c + w / 2 + .15)] + [L]
        for a, e in zip(xs[::2], xs[1::2]):
            if e - a < .35:
                continue
            for _ in range(r.choice((3, 4, 5))):
                w = r.uniform(.6, min(2.3, e - a))
                s = r.uniform(a + w / 2, max(a + w / 2, e - w / 2))
                ln = r.uniform(1., min(3.4, z1 - z0 - .5))
                top = r.uniform(z0 + ln, z1 - .3)
                tint = r.choice((salissures.GRIS, salissures.GRIS, salissures.SUIE))
                salissures.strip(sb, F, s, w, top, ln, "sal_coul", salissures.tone(wall, r.uniform(.4, .7), tint), r.uniform(.3, .7), r.uniform(-.25, .25), off=.0042 + .0004 * r.random())

    def facades(self):
        """Les deux façades sur rue : rez-de-chaussée en retrait à l'angle, deux étages, bandeaux, corniche."""
        b, p = self.b, self.pal
        W, Db = self.W, self.Db
        for name, F, L, n, at_end in (("C", self.C, W, 4, False), ("G", self.G, Db, 7, True)):
            cs = centres(L, n, at_end)
            # rez-de-chaussée : de l'angle en retrait à l'autre bout
            Lg = L - NOTCH
            Fg = F.at(NOTCH, 0, 0) if not at_end else F
            gdoor = 2 if name == "C" else 3
            gops = self.ground_ops(Lg, n, at_end, gdoor if not at_end else n - 1 - gdoor)
            self.stage(Fg, Lg, 0, gops, False)
            b.box(Fg, 0, Lg, -.05, 0, 0, .45, "trimc", shade(p["wall_g"], .55))
            ops1, ops2 = self.window_ops(1, cs, True), self.window_ops(2, cs, False)
            self.stage(F, L, 1, ops1, True)
            if self.bd.dirt.cur is not None and self.bd.dirt.cur[0] is F:   # le rez-de-chaussée, vu des étages : pour les coulures sous les balcons
                off = NOTCH if not at_end else 0.
                self.bd.dirt.cur[1][0] = [(c + off, w, LV[0] + lo, LV[0] + hi, key) for c, w, lo, hi, key, *_ in gops]
            self.stage(F, L, 2, ops2, True)
            self.marbrures(F, L, ops1, LV[1], LV[2], 1, p["wall"])
            self.marbrures(F, L, ops2, LV[2], LV[3], 2, p["wall"])
            self.marbrures(Fg, Lg, gops, LV[0] + .5, LV[1] - .2, 0, p["wall_g"])
            # bandeaux d'étage, corniche
            for z in (LV[1] - .22, LV[2] - .18):
                b.box(F, -.02 if not at_end else 0, L + (.02 if at_end else 0), -.1, 0, z, z + .34, "trimc", p["trim"])
            self.cornice(F, L, at_end)
            self.bd.dirt.cornice(b, F, L, self.H, "stucco", p["wall"])
            for s in ((.16,) if at_end else (L - .16,)) + ((L * .46,) if at_end else ()):    # descentes d'eaux pluviales
                self.downpipe(F, s)
            self.balconies(F, L, cs, at_end, name)
        # retrait d'angle : murs du fond, plafond, porte et poteau
        self.notch()

    def cornice(self, F, L, at_end):
        p, b = self.pal, self.b
        for dz0, dz1, dep in ((-.8, -.56, .16), (-.56, -.34, .36), (-.34, -.12, .54), (-.12, .1, .62)):
            e0 = dep if not at_end else 0.                      # la façade sur Chartres déborde aux deux bouts : elle ferme les angles
            wbox(b, F, -e0, L + e0, -dep, 0, self.H + dz0, self.H + dz1, "trimc", p["trim"], lambda s, d: 0., 1e9)

    def downpipe(self, F, s):
        b, p = self.b, self.pal
        zt = self.H - .5
        pts = [F.p(s, -.55, zt + .3), F.p(s, -.07, zt - .05), F.p(s, -.07, .3), F.p(s, -.2, .14)]
        b.tube(pts, .05, "trimc", shade(p["iron"], .8), n=8, smooth=True)
        for q in range(int(zt // 2)):
            b.box(F, s - .065, s + .065, -.12, 0, 1.2 + 2 * q, 1.25 + 2 * q, "iron")
        self.bd.dirt.downpipe(b, F, s, zt, "stucco", p["wall"])

    # ------------------------------------------------------------------ balcons
    def balcony(self, F, s0, s1, D, z, closed_ends=True):
        b, inst, p = self.b, self.inst, self.pal
        iron = p["iron"]
        b.box(F, s0, s1, -D, 0, z - .1, z, "trimc", iron)
        b.box(F, s0 - .03, s1 + .03, -D - .05, -D + .04, z - .27, z + .03, "trimc", iron)
        m = max(1, round((s1 - s0) / 1.05))
        for q in range(m):
            inst.add("rail_plain", F.p(s0 + (s1 - s0) * q / m, -D + .03, z), F.angle, ((s1 - s0) / m, 1, 1), iron)
        k = max(1, round(D / 1.0))
        for s in (s0, s1):
            for q in range(k):
                inst.add("rail_plain", F.p(s, -D + D * q / k, z), F.angle + math.pi / 2, (D / k, 1, 1), iron)
        n = max(2, round((s1 - s0) / 1.6))
        for q in range(n + 1):
            sc = s0 + (s1 - s0) * q / n
            inst.add("console", F.p(sc, 0, z - .1), F.angle, (1, D, 1 if D > .8 else .7), iron)
            self.bd.dirt.console(b, F, sc, z, p["wall"])

    def juliet(self, F, c):
        """Garde-corps seul devant une porte-fenêtre : appui étroit et barreaux."""
        self.balcony(F, c - .85, c + .85, .38, LV[1])

    def balconies(self, F, L, cs, at_end, name):
        by = {i: (c, pitch) for i, c, pitch in cs}
        last = 6 if name == "G" else 3
        c0, pitch = by[1]
        cl, _ = by[last]
        s0, s1 = sorted((c0, cl))
        self.balcony(F, s0 - pitch / 2 + .25, s1 + pitch / 2 - .25, 1.2, LV[1])
        self.juliet(F, by[0][0])
        self.bd.dirt.deck(self.b, F, L, 1, LV[1], "stucco", self.pal["wall"])

    # ----------------------------------------------------- entrée d'angle en retrait
    def notch(self):
        b, p, inst = self.b, self.pal, self.inst
        C, N = self.C, NOTCH
        G = self.G
        # murs du retrait : en d = N (face à -d) et en s = N (face à -s), chacun percé d'une porte vitrée à deux vantaux
        door = [(N / 2, 1.4, 0., 2.85, "door", (1.17, 1., 1.), p["shutter"])]
        self.bd.pierced(b, C.at(0, N, 0), N, 0., LV[1], door, "stucco", p["wall"], p["frame"])
        self.bd.pierced(b, Frame(C.p(N, N, 0), G.u), N, 0., LV[1], door, "stucco", p["wall"], p["frame"])
        b.face([C.p(0, 0, LV[1] - .02), C.p(0, N, LV[1] - .02), C.p(N, N, LV[1] - .02), C.p(N, 0, LV[1] - .02)], "trimc", shade(p["trim"], .8))
        # poteau d'angle (fonte) ; enseigne : planche sans texte au-dessus de la porte
        inst.add("column", C.p(.02, .02, 0), 0., (2.2, 2.2, LV[1] - .12), p["iron"])
        b.box(C, .3, N - .25, N - .05, N, 3.3, 3.85, "trimc", shade(p["iron"], .55))
        b.box(C, .27, N - .22, N - .07, N - .05, 3.27, 3.88, "trimc", "#a98f4c")
        inst.add("ampoule", C.p(N / 2, N - .7, LV[1] - .4), 0, 1., "#ffc27a")

    # ------------------------------------------------------------------ marquise
    def marquise(self):
        """Auvent continu sur poteaux de fonte, le long des deux rues ; un pan de coin en croupe."""
        b, p, inst = self.b, self.pal, self.inst
        C, G, W, Db, Dc, Ds = self.C, self.G, self.W, self.Db, self.Dc, self.Ds
        zw, ze = 3.85, 3.35
        col = p["awning"]
        top = lambda s, d, z: C.p(s, d, z)
        # pans : A le long de Chartres, B le long de St. Louis, C au coin (deux triangles)
        def quad(a, b_, c, d):
            b.face([a, b_, c, d], "trimc", col)
            b.face([(x, y, z - .07) for x, y, z in (d, c, b_, a)], "trimc", "#b9b29b")
        quad(top(0, 0, zw), top(0, -Dc, ze), top(W, -Dc, ze), top(W, 0, zw))
        quad(top(0, 0, zw), top(0, Db, zw), top(-Ds, Db, ze), top(-Ds, 0, ze))
        for a, b_, c in ((top(0, 0, zw), top(-Ds, 0, ze), top(-Ds, -Dc, ze)), (top(0, 0, zw), top(-Ds, -Dc, ze), top(0, -Dc, ze))):
            b.face([a, b_, c], "trimc", col)
            b.face([(x, y, z - .07) for x, y, z in (c, b_, a)], "trimc", "#b9b29b")
        # rive : poutre verte
        b.box(C, -Ds - .03, W, -Dc - .04, -Dc + .03, ze - .22, ze + .04, "trimc", p["iron"])
        b.box(G, 0, Db + Dc + .03, -Ds - .04, -Ds + .03, ze - .22, ze + .04, "trimc", p["iron"])
        # poteaux de fonte : fins, ronds, tous les ~2,9 m
        n = max(2, round((W + Ds) / 2.9))
        pts = [C.p(-Ds + .12 + (W + Ds - .12) * k / n, -Dc + .12, 0) for k in range(n + 1)]
        m = max(2, round((Db + Dc) / 2.9))
        pts += [G.p(Db + Dc - .12 - (Db + Dc - .12) * k / m, -Ds + .12, 0) for k in range(m)]
        for q in pts:
            inst.add("column", q, 0., (1.45, 1.45, ze - .22), p["iron"])
        # ampoules sous la marquise
        for k in range(int(W // 2.2) + 1):
            inst.add("ampoule", C.p(.9 + 2.2 * k, -Dc * .5, ze - .1), 0, 1., "#ffc27a")
        for k in range(int(Db // 2.2)):
            inst.add("ampoule", G.p(1.2 + 2.2 * k, -Ds * .5, ze - .1), 0, 1., "#ffc27a")
        # bornes de fonte au bord du trottoir
        for k in range(3):
            inst.add("bollard", C.p(1. + k * 3.8, -self.sw[0] + .35, 0), 0., .9)
        for k in range(3):
            inst.add("bollard", G.p(2. + k * 5.5, -self.sw[1] + .35, 0), 0., .9)

    # ------------------------------------------------------------------ murs, toit
    def walls(self):
        """Mur mitoyen côté Toulouse, mur arrière sur la cour."""
        b, p = self.b, self.pal
        b.wall(self.Hh, 0, self.Db, 0, self.H, "stucco", p["wall"])
        L = self.W
        for f, (w, lo, hi, kind, hh) in enumerate(((1.3, .06, 3.16, "french", 3.1), (1.2, .03, 2.98, "french", 2.95), (1.15, .7, 2.8, "sash", 2.1))):
            fo = []
            for i in range(3):
                state = "none" if (f == 0 and i == 1) else "closed"
                fo.append((L * (i + .5) / 3, w, lo, hi, self.bd.window_key(kind, w, hh, state), 1., p["shutter"]))
            self.bd.pierced(b, self.Rr, L, LV[f], LV[f + 1], fo, "stucco", p["wall"], p["frame"])
        self.cornice_back()

    def cornice_back(self):
        p, b = self.pal, self.b
        for dz0, dz1, dep in ((-.8, -.56, .16), (-.56, -.34, .36), (-.34, -.12, .54), (-.12, .1, .62)):
            wbox(b, self.Rr, -dep, self.W + dep, -dep, 0, self.H + dz0, self.H + dz1, "trimc", p["trim"], lambda s, d: 0., 1e9)
            wbox(b, self.Hh, 0, self.Db, -dep, 0, self.H + dz0, self.H + dz1, "trimc", p["trim"], lambda s, d: 0., 1e9)

    def roof(self):
        """Croupe d'ardoise (pente 32 degrés) posée sur la rive de la corniche ; lucarnes cintrées et belvédère octogonal."""
        b, p, inst = self.b, self.pal, self.inst
        C, W, Db = self.C, self.W, self.Db
        ov, tan = .62, math.tan(math.radians(32.))
        z = self.H + .1
        hw = (W + 2 * ov) / 2
        rise = hw * tan
        r0, r1 = -ov + hw, Db + ov - hw
        A, B_ = (-ov, -ov), (W + ov, -ov)
        Cc, D = (W + ov, Db + ov), (-ov, Db + ov)
        R0, R1 = (W / 2, r0), (W / 2, r1)
        P = lambda q, h=0.: C.p(q[0], q[1], z + h)
        sl = math.sqrt(1 + tan * tan)
        col = p["roof"]
        b.face([P(A), P(B_), P(R0, rise)], "roof", col, [(0, 0), (W + 2 * ov, 0), (W / 2 + ov, hw * sl)])
        b.face([P(B_), P(Cc), P(R1, rise), P(R0, rise)], "roof", col, [(0, 0), (Db + 2 * ov, 0), (r1 + ov, hw * sl), (r0 + ov, hw * sl)])
        b.face([P(Cc), P(D), P(R1, rise)], "roof", col, [(0, 0), (W + 2 * ov, 0), (W / 2 + ov, hw * sl)])
        b.face([P(D), P(A), P(R0, rise), P(R1, rise)], "roof", col, [(0, 0), (Db + 2 * ov, 0), (r0 + ov, hw * sl), (r1 + ov, hw * sl)])
        # rive : planche de rive sombre
        for (a, e) in ((A, B_), (B_, Cc), (Cc, D), (D, A)):
            L = math.dist(a, e)
            b.face([P(a), P(e), P(e, .12), P(a, .12)], "trimc", shade(p["trim"], .5))
        # lucarnes : quatre sur St. Louis, une sur Chartres (cheek = joues d'enduit, arch = encadrement gris-cuivre)
        G = self.G
        for i in (1, 2, 4, 5):
            c = centres(Db, 7, True)[6 - i][1]
            d = 1.1
            inst.add("dormer_arch", G.p(c, d, z + (d + ov) * tan), G.angle, (1.12, 1.12, 1.12), p["cheek"], p["arch"])
        c = centres(W, 4, False)[3][1]
        d = 1.1
        inst.add("dormer_arch", C.p(c, d, z + (d + ov) * tan), C.angle, (1.12, 1.12, 1.12), p["cheek"], p["arch"])
        self.cupola(z + rise, r0 + 1.1)

    def cupola(self, zb, d):
        """Belvédère octogonal à persiennes, calotte pyramidale, épi."""
        b, p = self.b, self.pal
        C = Frame(self.C.p(0, 0, zb), self.C.u)
        s = self.W / 2
        r = 2.3
        col = p["cupola"]
        for _, G, L in octagon(C, s, d, r):
            b.wall(G, 0, L, -1.7, .5, "stucco", col)
            b.box(G, -.03, L + .03, -.06, 0, .5, .62, "trimc", p["trim"])
            punch(b, G, L, .62, 2.85, [(L / 2, .8, .95, 2.5)], "stucco", col, .12)
            for k in range(9):                                         # persiennes : lames inclinées dans l'ouverture
                z = .98 + k * .165
                b.box(G, L / 2 - .37, L / 2 + .37, .04, .08, z, z + .05, "trimc", shade(col, .45))
            b.box(G, -.04, L + .04, -.08, 0, 2.85, 3.05, "trimc", p["trim"])
        b.frustum(C, s, d, r * 1.12, .12, 3.05, 4.55, 8, "trimc", p["cap"])
        b.tube([C.p(s, d, 4.5), C.p(s, d, 5.25)], .035, "iron", n=6)
        b.frustum(C, s, d, .09, .09, 4.75, 4.85, 8, "gold")

    # ------------------------------------------------------------------ cour
    def yard(self):
        """Cour derrière le bâtiment : murs de 3 m, portail sur la rue latérale."""
        b, p = self.b, self.pal
        C, G, W, Db = self.C, self.G, self.W, self.Db
        dep = self.lm["depth"]
        h = 3.1
        wall = p["yard"]
        Gy = Frame(C.p(0, dep, 0), G.u)             # s de 0 (fond de la parcelle) à L (face arrière du bâtiment)
        L = dep - Db
        gate = L * .5
        b.arch_wall(Gy, 0, L, 0, h, [(gate, 2.3, 0., 2.25)], "stucco", wall, .25)
        b.arch_fill(Gy, gate, 2.3, 0., 2.25, .1, "trimc", p["shutter"])
        b.box(Gy, -.05, L, -.05, .3, h, h + .09, "trimc", p["trim"])
        b.wall(Frame(C.p(W, dep, 0), G.u), 0, L, 0, h, "stucco", wall)          # côté Toulouse, vu de la cour
        b.wall(Frame(C.p(0, dep, 0), C.u), 0, W, 0, h, "stucco", wall)          # fond, vu de la cour

    def build(self):
        self.facades()
        self.walls()
        self.roof()
        self.marquise()
        self.yard()


def build(b, F, lm, inst, coll, bd):
    Napoleon(b, F, lm, inst, bd).build()
