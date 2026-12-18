"""Salissures de façade : coulures, remontées d'humidité, rouille, descentes d'eau.

Fines plaques (décalques) posées à 4 mm du mur, dans un objet à part par îlot (`ilot_xxx_sal`, ombre désactivée),
avec un matériau semi-transparent procédural, sans émission.
Aucune plaque ne consomme le générateur aléatoire du bâtiment : chaque série a sa propre graine, tirée
de la position de la façade. Même fiche, même ville, et la ville sans salissures reste identique.

Dosage : une teinte de tache n'est qu'un assombrissement relatif de la couleur du mur (calculé ici, passé par Col),
donc un enduit rose reste rose. L'intensité est le coefficient k de ce mélange ; la forme vient du matériau
(u : travers de la plaque, v : le long ; le bruit est lu en coordonnées du monde, donc chaque plaque est unique).
"""
import math
import random

import bpy

from materials import N
from meshbuf import MeshBuf, lin

OFF = {"coul": .004, "pied": .003, "sel": .0035, "rouille": .0048}
GRIS, VERT, SUIE = (.14, .13, .12), (.16, .18, .10), (.11, .11, .10)     # assombrissement relatif de (r, v, b)
PIED = (.14, .12, .10)
SEL = (.56, .55, .5)                                                     # efflorescence : couleur de sel, en lumière linéaire
ROUILLE = (.2, .068, .022)
FORCE = {"stucco": 1., "brick": .85, "stone": .7, "wood": .75, "timber": .85}       # selon le mur : la brique cache mieux, la pierre se lave
NAMES = ("sal_coul", "sal_pied", "sal_sel", "sal_rouille")


# ------------------------------------------------------------------ matériaux
def _alpha(n, a):
    """Transparence. L'absence d'ombre vient de l'objet (visible_shadow), pas du matériau : le nœud
    « Is Shadow Ray » renvoie 1 aux rayons de la caméra dans la scène complète."""
    return a


def _base(name):
    n = N(name)
    n.out(n.attr("Col"), .92, Specular_IOR_Level=.08)
    uv = n.uv()
    return n, n.sep(uv, 0), n.sep(uv, 1), n.pos()


def _streak(name, amax, fall):
    """Coulure : profil en travers (bords déchirés), filets verticaux, fondu vers le bas (v : 0 en haut, 1 en bas)."""
    n, u, v, p = _base(name)
    e = n.math("SUBTRACT", 1., n.math("ABSOLUTE", n.math("SUBTRACT", n.math("MULTIPLY", u, 2.), 1.)))
    edge = n.noise(n.scale(p, (14., 14., 1.2)), 1., 3, .6)
    e = n.math("ADD", e, n.math("MULTIPLY", n.math("SUBTRACT", edge, .5), .75))
    across = n.ramp(e, .16, .6)
    fil = n.ramp(n.noise(n.scale(p, (5.5, 5.5, .22)), 1.8, 3, .6), .28, .72, .72, 1.)
    t = n.math("SUBTRACT", 1., v)
    low = n.noise(n.scale(p, (3., 3., 1.4)), 1., 3, .6)
    tt = n.math("ADD", t, n.math("MULTIPLY", n.math("SUBTRACT", low, .5), .4))
    along = n.math("MULTIPLY", n.ramp(tt, .02, fall), n.ramp(t, 0., .14))
    along = n.math("MULTIPLY", along, n.math("ADD", .3, n.math("MULTIPLY", t, .7)))
    gust = n.ramp(n.noise(p, .7, 2), .2, .8, .8, 1.)            # d'une plaque à l'autre : plus ou moins marquée
    a = n.math("MULTIPLY", n.math("MULTIPLY", across, fil), n.math("MULTIPLY", along, n.math("MULTIPLY", gust, amax)))
    n.set(n.b.inputs["Alpha"], _alpha(n, a))


def _damp(name, amax):
    """Humidité : v de 0 (pied) à 1 (haut de la bande), bord supérieur ondulé et un peu déchiqueté."""
    n, u, v, p = _base(name)
    wave = n.noise(n.scale(p, (3.2, 3.2, 2.)), 1., 4, .6)
    fine = n.noise(n.scale(p, (16., 16., 9.)), 1., 3, .6)
    x = n.math("SUBTRACT", v, n.math("ADD", n.math("MULTIPLY", n.math("SUBTRACT", wave, .5), .5), n.math("MULTIPLY", n.math("SUBTRACT", fine, .5), .22)))
    top = n.ramp(x, .5, .82, 1., 0.)
    patch = n.ramp(n.noise(n.scale(p, (1.1, 1.1, 1.)), 1., 3, .6), .22, .7, .4, 1.)
    foot = n.math("ADD", .72, n.math("MULTIPLY", n.math("SUBTRACT", 1., v), .28))
    a = n.math("MULTIPLY", n.math("MULTIPLY", top, patch), n.math("MULTIPLY", foot, amax))
    n.set(n.b.inputs["Alpha"], _alpha(n, a))


def _salt(name, amax):
    """Efflorescence : voile granuleux au-dessus de la ligne d'humidité, par endroits."""
    n, u, v, p = _base(name)
    band = n.math("MULTIPLY", n.ramp(v, 0., .18), n.ramp(v, .3, 1., 1., 0.))
    grain = n.ramp(n.noise(n.scale(p, (70., 70., 45.)), 1., 3, .7), .46, .68, .3, 1.)
    patch = n.ramp(n.noise(n.scale(p, (2.2, 2.2, 1.6)), 1., 3, .6), .42, .64)
    a = n.math("MULTIPLY", n.math("MULTIPLY", band, grain), n.math("MULTIPLY", patch, amax))
    n.set(n.b.inputs["Alpha"], _alpha(n, a))


def ensure():
    """Crée les quatre matériaux, une seule fois (après ceux de materials.py et photo.py)."""
    if NAMES[0] in bpy.data.materials:
        return
    _streak("sal_coul", 2.4, .6)
    _damp("sal_pied", .9)
    _salt("sal_sel", .5)
    _streak("sal_rouille", 1.1, .45)


# ----------------------------------------------------------------- couleurs
def tone(wall, k, m):
    """Couleur du mur assombrie du facteur relatif m, au degré k (0 : mur nu, 1 : tache franche)."""
    return tuple(max(0., x * (1 - k * (1 - mm))) for x, mm in zip(lin(wall), m))


def toward(wall, k, target):
    return tuple(x + k * (t - x) for x, t in zip(lin(wall), target))


# ------------------------------------------------------------------- formes
def buf(b):
    """Maillage des plaques de l'îlot dont `b` est le maillage : créé au premier appel, construit avec lui, sans ombre portée."""
    if getattr(b, "is_sal", False):
        return b
    if getattr(b, "sal", None) is None:
        b.sal = MeshBuf()
        b.sal.is_sal = True
        build = b.build

        def build_all(name, coll):
            ob = build(name, coll)
            if b.sal.v:
                so = b.sal.build(name + "_sal", coll)
                so.visible_shadow = False
            return ob
        b.build = build_all
    return b.sal


def strip(b, F, s, w, ztop, length, mat, col, taper=.7, drift=0., rows=4, off=None):
    """Plaque verticale de la hauteur ztop vers le bas, un peu plus étroite et déviée en bas. u : 0 à 1 en travers, v : 0 en haut."""
    d = -(off if off is not None else OFF["coul"])
    pts = []
    for r in range(rows + 1):
        t = r / rows
        c, h = s + drift * t * t, w / 2 * (1 - (1 - taper) * t)
        pts.append((c - h, c + h, ztop - length * t, t))
    for (l0, r0, z0, v0), (l1, r1, z1, v1) in zip(pts, pts[1:]):
        b.face([F.p(l1, d, z1), F.p(r1, d, z1), F.p(r0, d, z0), F.p(l0, d, z0)], mat, col, [(0, v1), (1, v1), (1, v0), (0, v0)])


class Dirt:
    """Un par Builder. `facade` mémorise les baies de la façade en cours ; les appels suivants (corniche, galerie) s'en servent."""

    def __init__(self):
        ensure()
        self.cur = None                                   # (repère, {étage: [(centre, largeur, bas, haut, clé)]}, force, plinthe)

    # -------------------------------------------------------------- utilitaires
    @staticmethod
    def rng(F, tag, *k):
        return random.Random(f"sal|{tag}|{F.o[0]:.2f}|{F.o[1]:.2f}|{F.o[2]:.2f}|{F.angle:.3f}|{'|'.join(map(str, k))}")

    def mine(self, F):
        return self.cur is not None and self.cur[0] is F

    def piers(self, F, L, f):
        """Pans de mur pleins de l'étage f : (début, fin), baies et linteaux déduits."""
        ops = sorted(self.cur[1].get(f, ()))
        out, x = [], 0.
        for c, w, lo, hi, key in ops:
            a = c - w / 2 - (.18 if key.startswith("win_") else .03)
            if a - x > .3:
                out.append((x, a))
            x = max(x, c + w / 2 + (.18 if key.startswith("win_") else .03))
        if L - x > .3:
            out.append((x, L))
        return out

    def limit(self, s0, s1, ztop, floor):
        """Altitude à ne pas dépasser vers le bas : sommet de la baie la plus haute en dessous, qui chevauche [s0, s1]."""
        lim = floor
        for f, ops in self.cur[1].items():
            for c, w, lo, hi, key in ops:
                if hi < ztop - .05 and c - w / 2 - .12 < s1 and c + w / 2 + .12 > s0:
                    lim = max(lim, hi + (.34 if key.startswith("win_") else .08))
        return lim

    def pick(self, r, wall):
        return r.choice((GRIS, GRIS, GRIS, SUIE, VERT if wall != "brick" else GRIS))

    # -------------------------------------------------------------------- façade
    def facade(self, b, F, L, z0, z1, f, ops, mat, col, role, upper):
        """À appeler après `pierced` : ops de l'étage f entre z0 et z1 (bas et haut relatifs à z0)."""
        b = buf(b)
        if self.cur is None or self.cur[0] is not F:
            r0 = self.rng(F, "dose")
            plinth = .42 if role == "front" and mat not in ("wood", "glass", "timber") and not upper else 0.
            self.cur = (F, {}, FORCE.get(mat, .8) * r0.choice((.35, .6, .8, .8, 1., 1.2)), plinth)
        F, store, dose, plinth = self.cur
        store[f] = [(c, w, z0 + lo, z0 + hi, key) for c, w, lo, hi, key, _s, _t in ops]
        r = self.rng(F, "fac", f)
        if f == 0 and not upper:
            self.damp(b, F, L, ops, mat, col, plinth, dose, r)
        if f and role == "front":
            self.course(b, F, L, z0, f, mat, col)
        for c, w, lo, hi, key, _s, _t in ops:
            if key.startswith("win_") and lo > .3 and r.random() < min(.9, .6 * dose + .3):
                self.sill(b, F, c, w, z0 + lo, mat, col, dose, r, plinth)

    def sill(self, b, F, c, w, zs, mat, col, dose, r, plinth):
        """Coulures aux extrémités de l'appui (une ou deux), parfois un voile plus large dessous."""
        ztop = zs - .1
        ends = r.choice(((-1, 1), (-1, 1), (-1,), (1,)))
        tint = self.pick(r, mat)
        for sg in ends:
            ln = min(.5 + 2. * r.random() ** 1.8, 2.5)
            s = c + sg * (w / 2 + r.uniform(-.03, .07))
            ln = min(ln, ztop - self.limit(s - .1, s + .1, ztop, plinth + .15))
            if ln < .3:
                continue
            k = min(.95, r.uniform(.8, 1.) * (.8 + .2 * dose))
            strip(b, F, s, r.uniform(.18, .4), ztop, ln, "sal_coul", tone(col, k, tint), r.uniform(.5, .9), r.uniform(-.06, .06))
        if r.random() < .5:
            ln = min(r.uniform(.3, .8), ztop - self.limit(c - w / 2, c + w / 2, ztop, plinth + .15))
            if ln > .25:
                strip(b, F, c, w + r.uniform(.05, .25), ztop, ln, "sal_coul", tone(col, .5 * dose + .25, tint), .8, 0.)

    def damp(self, b, F, L, ops, mat, col, plinth, dose, r):
        """Bande sombre au pied du mur, bord supérieur ondulé ; efflorescence au-dessus, par endroits."""
        if r.random() < .22 or dose < .3 and r.random() < .5:
            return
        z_low = plinth
        reach = r.uniform(.3, 1.2 - plinth) if plinth else r.uniform(.3, 1.0)
        reach = max(reach, .22)
        ph = [r.uniform(0, 6.3) for _ in range(3)]
        wav = lambda s: .5 + .25 * math.sin(s * .9 + ph[0]) + .15 * math.sin(s * 2.3 + ph[1]) + .1 * math.sin(s * 5.1 + ph[2])
        height = lambda s: z_low + reach * (.55 + .7 * wav(s))
        cuts = {0., L}
        for c, w, lo, hi, key, _s, _t in ops:
            cuts.update((max(0., c - w / 2), min(L, c + w / 2)))
        xs = sorted(cuts)
        pts = []
        for a, e in zip(xs, xs[1:]):                                # une suite de points tous les ~.3 m dans chaque intervalle
            m = max(1, round((e - a) / .3))
            pts += [(a + (e - a) * k / m, k == 0, k == m) for k in range(m + 1)]
        salt = r.random() < .6 and mat in ("stucco", "brick", "stone")
        k = min(.95, r.uniform(.7, 1.) * (.6 + .4 * dose))
        tp = tone(col, k, PIED)
        ts = toward(col, min(.9, .55 + .3 * dose), SEL)
        for (s0, _a0, _e0), (s1, _a1, _e1) in zip(pts, pts[1:]):
            if s1 - s0 < 1e-3:
                continue
            mid = (s0 + s1) / 2
            top0, top1 = height(s0), height(s1)
            blocked = False
            for c, w, lo, hi, key, _s, _t in ops:
                if c - w / 2 - 1e-3 <= mid <= c + w / 2 + 1e-3:
                    if lo - .06 > z_low + .1 and key.startswith("win_"):
                        top0, top1 = min(top0, lo - .05), min(top1, lo - .05)
                    else:
                        blocked = True
                    break
            if blocked or min(top0, top1) - z_low < .08:
                continue
            d = -OFF["pied"]
            b.face([F.p(s0, d, z_low), F.p(s1, d, z_low), F.p(s1, d, top1), F.p(s0, d, top0)], "sal_pied", tp, [(s0, 0), (s1, 0), (s1, 1), (s0, 1)])
            if salt:
                e0, e1 = r.uniform(.12, .32), r.uniform(.12, .32)
                d = -OFF["sel"]
                b.face([F.p(s0, d, top0 - .04), F.p(s1, d, top1 - .04), F.p(s1, d, top1 + e1), F.p(s0, d, top0 + e0)],
                       "sal_sel", ts, [(s0, 0), (s1, 0), (s1, 1), (s0, 1)])

    def course(self, b, F, L, z, f, mat, col):
        """Voile sombre court sous le bandeau d'étage (z : plancher de l'étage f), dans les trumeaux de l'étage dessous."""
        if not self.mine(F) or f - 1 not in self.cur[1] or mat in ("wood", "glass"):
            return
        dose, plinth = self.cur[2], self.cur[3]
        r = self.rng(F, "course", f)
        tint = self.pick(r, mat)
        for a, e in self.piers(F, L, f - 1):
            if r.random() > .6 * dose:
                continue
            w = e - a - r.uniform(.08, .3)
            ztop = z - .1
            ln = min(r.uniform(.25, .6), ztop - self.limit(a, e, ztop, plinth + .5))
            if w < .25 or ln < .2:
                continue
            strip(b, F, (a + e) / 2 + r.uniform(-.05, .05), w, ztop, ln, "sal_coul", tone(col, min(.85, r.uniform(.55, .9) * (.6 + .4 * dose)), tint), .95, 0., rows=2)

    # ------------------------------------------------------------------ corniche
    def cornice(self, b, F, L, H, mat, col):
        """Coulures sous la corniche, dans les trumeaux de l'étage supérieur."""
        b = buf(b)
        if not self.mine(F) or not self.cur[1]:
            return
        dose, plinth = self.cur[2], self.cur[3]
        r = self.rng(F, "cor")
        top = max(self.cur[1])
        tint = self.pick(r, mat)
        for a, e in self.piers(F, L, top):
            if r.random() > .55 * dose:
                continue
            w = min(r.uniform(.14, .4), e - a - .1)
            s = (a + e) / 2 + r.uniform(-.1, .1) * (e - a)
            ztop = H - .42
            ln = min(.6 + 1.6 * r.random() ** 1.6, ztop - self.limit(s - w / 2, s + w / 2, ztop, plinth + .5))
            if w < .1 or ln < .4:
                continue
            k = min(.95, r.uniform(.7, 1.) * (.7 + .3 * dose))
            strip(b, F, s, w, ztop, ln, "sal_coul", tone(col, k, tint), r.uniform(.45, .8), r.uniform(-.05, .05))

    # --------------------------------------------------------------------- galerie
    def deck(self, b, F, L, f, z, mat, col):
        """Sous la dalle d'une galerie ou d'un balcon (étage f) : coulures dans les trumeaux de l'étage dessous."""
        b = buf(b)
        if not self.mine(F) or f - 1 not in self.cur[1]:
            return
        dose, plinth = self.cur[2], self.cur[3]
        r = self.rng(F, "deck", f)
        tint = self.pick(r, mat)
        for a, e in self.piers(F, L, f - 1):
            if r.random() > .55 * dose:
                continue
            w = min(r.uniform(.14, .32), e - a - .1)
            s = (a + e) / 2 + r.uniform(-.1, .1) * (e - a)
            ztop = z - .14
            ln = min(r.uniform(.4, 1.3), ztop - self.limit(s - w / 2, s + w / 2, ztop, plinth + .5))
            if w < .1 or ln < .3:
                continue
            strip(b, F, s, w, ztop, ln, "sal_coul", tone(col, min(.95, r.uniform(.7, 1.) * (.7 + .3 * dose)), tint), r.uniform(.5, .85), r.uniform(-.04, .04))

    def console(self, b, F, s, z, col):
        """Rouille sous une console de balcon (z : niveau du plancher)."""
        b = buf(b)
        r = self.rng(F, "con", f"{s:.2f}", f"{z:.2f}")
        if r.random() > .32:
            return
        strip(b, F, s, r.uniform(.08, .15), z - .25, r.uniform(.5, 1.), "sal_rouille", toward(col, r.uniform(.55, .95), ROUILLE),
              r.uniform(.4, .8), r.uniform(-.02, .02), off=OFF["rouille"])

    def lamp(self, b, F, s, z, col):
        """Rouille sous la platine d'une lanterne murale."""
        b = buf(b)
        r = self.rng(F, "lamp", f"{s:.2f}")
        if r.random() > .4:
            return
        strip(b, F, s, r.uniform(.07, .13), z - .1, r.uniform(.3, .6), "sal_rouille", toward(col, r.uniform(.5, .85), ROUILLE),
              r.uniform(.4, .8), 0., off=OFF["rouille"])

    # ----------------------------------------------------------------- descente d'eau
    def downpipe(self, b, F, s, zt, mat, col):
        """Traînée sombre le long de la descente (large voile), plus marquée sous chaque collier et au pied."""
        b = buf(b)
        r = self.rng(F, "pipe", f"{s:.2f}")
        dose = self.cur[2] if self.mine(F) else .8
        if r.random() > .8:
            return
        tint = self.pick(r, mat)
        k = min(.9, r.uniform(.6, .9) * (.7 + .3 * dose))
        strip(b, F, s, r.uniform(.22, .32), zt + .25, zt + .25 - .45, "sal_coul", tone(col, k, tint), .9, r.uniform(-.02, .02), rows=8)
        for q in range(int(zt // 2)):                               # colliers à 1,2 + 2q
            if r.random() < .6:
                z = 1.2 + 2 * q
                strip(b, F, s, r.uniform(.12, .2), z, min(r.uniform(.4, 1.), z - .45), "sal_coul", tone(col, min(.95, k * 1.15), SUIE), .6, r.uniform(-.03, .03))


# ------------------------------------------------------- murs nus : mitoyens, pignons, cours, clôtures
def _band(b, F, s0, s1, zlow, reach, r, col, k, mat, salt):
    """Bande sombre de pied de mur ou de solin, bord supérieur ondulé ; efflorescence au-dessus si `salt`."""
    ph = [r.uniform(0, 6.3) for _ in range(3)]
    wav = lambda s: .5 + .25 * math.sin(s * .9 + ph[0]) + .15 * math.sin(s * 2.3 + ph[1]) + .1 * math.sin(s * 5.1 + ph[2])
    m = max(1, round((s1 - s0) / .3))
    tp = tone(col, k, PIED)
    ts = toward(col, min(.9, .55 + .3 * k), SEL)
    for q in range(m):
        a, e = s0 + (s1 - s0) * q / m, s0 + (s1 - s0) * (q + 1) / m
        ta, te = zlow + reach * (.55 + .7 * wav(a)), zlow + reach * (.55 + .7 * wav(e))
        d = -OFF["pied"]
        b.face([F.p(a, d, zlow), F.p(e, d, zlow), F.p(e, d, te), F.p(a, d, ta)], "sal_pied", tp, [(a, 0), (e, 0), (e, 1), (a, 1)])
        if salt:
            e0, e1 = r.uniform(.12, .3), r.uniform(.12, .3)
            d = -OFF["sel"]
            b.face([F.p(a, d, ta - .04), F.p(e, d, te - .04), F.p(e, d, te + e1), F.p(a, d, ta + e0)], "sal_sel", ts, [(a, 0), (e, 0), (e, 1), (a, 1)])


def _muted(col):
    """Couleur de mur pour une tache : le matériau photo est plus sombre et moins saturé que la teinte (Col) ; on désature et on assombrit."""
    c = lin(col)
    y = .3 * c[0] + .59 * c[1] + .11 * c[2]
    return tuple(.8 * (y + (x - y) * .45) for x in c)


MILD = .62                      # murs nus : coulures et bandes plus discrètes que sur les façades (plaques souvent saturées)


def mur_nu(b, F, runs, top, col, mat, r, dose=1., drips=True):
    """Salissures d'un mur sans ouverture (mitoyen, pignon, mur de cour ou de clôture).
    b : MeshBuf des plaques ; F : repère au bas du mur ; runs : [(s0, s1, bas)] tronçons visibles, `bas` = hauteur du toit voisin
    (0 : sol) ; top(s) : haut du mur ; col : couleur supposée ; dose : intensité (0 à 1,2) ; drips : coulures sous le chaperon ou le rampant."""
    col = _muted(col)
    for s0, s1, lo in runs:
        W = s1 - s0
        zt = min(top(s0), top(s1))
        if W < .5 or zt - lo < .7:
            continue
        tint = r.choice((GRIS, GRIS, SUIE, VERT if mat != "brick" else GRIS))
        if drips:                                                        # coulures sous le haut du mur
            for _ in range(int(W * dose * .55 + r.random())):
                s = r.uniform(s0 + .1, s1 - .1)
                ztop = top(s) - .04
                ln = min(.7 + 3. * r.random() ** 1.7, ztop - lo - .05)
                if ln < .45:
                    continue
                w = r.uniform(.14, .4) if r.random() < .75 else r.uniform(.5, 1.1)
                strip(b, F, s, w, ztop, ln, "sal_coul", tone(col, min(.95, r.uniform(.7, 1.) * (.7 + .3 * dose)) * MILD, tint), r.uniform(.45, .9), r.uniform(-.06, .06))
        if lo < .2:                                                      # pied : humidité, sel
            if r.random() < .75:
                _band(b, F, s0, s1, 0., r.uniform(.35, 1.1), r, col, min(.95, r.uniform(.7, 1.) * (.6 + .4 * dose)) * MILD, mat, r.random() < .6)
        elif r.random() < .8:                                            # solin : le mur boit l'eau du toit voisin
            _band(b, F, s0, s1, lo - .02, r.uniform(.25, .6), r, col, min(.9, r.uniform(.6, .9) * (.6 + .4 * dose)) * MILD, mat, False)
