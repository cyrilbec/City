"""Détails du quotidien accrochés aux façades, et imperfections des bâtiments.

- `Imp` : défauts propres à un bâtiment (corniche de travers, galerie affaissée, poteaux penchés).
- `wbox`, `Sag` : boîtes dont les altitudes suivent une fonction (flèche des planchers, corniches inclinées).
- `Quotidien` : climatiseurs de fenêtre, câbles et boîtiers en façade, paraboles, enseignes pendues sous les galeries.

Aucun tirage ne consomme le générateur du plan ni celui de `Builder` : chaque série a sa propre graine,
tirée du bâtiment ou de la position de la façade. Même fiche, même ville ; sans ce fichier le plan reste identique.
Les modules créés ici sont rangés dans `Builder.windows` (construits seulement s'ils sont utilisés).
"""
import math
import random

import modules
import salissures
from meshbuf import ID, Frame, MeshBuf, shade

TAU = math.tau
MODEST = {"shotgun_house": 1., "creole_cottage": .75, "commercial_brick": .45, "creole_townhouse": .3, "pontalba": .03}


def rnd(*k):
    return random.Random("quot|" + "|".join(str(x) for x in k))


# ------------------------------------------------------------------ imperfections
class Imp:
    """Défauts d'un bâtiment, tirés de sa graine."""

    def __init__(self, B, creole, busy):
        r = self.r = rnd("imp", B["seed"])
        self.cor_off = r.uniform(-.02, .035)                     # corniche : un peu plus haut ou plus bas que sa voisine
        self.cor_slope = max(-.0018, min(.0018, r.gauss(0, .0009)))
        self.band_off = r.uniform(-.018, .018)
        self.band_slope = max(-.0015, min(.0015, r.gauss(0, .0008)))
        self.sag = r.uniform(.0014, .0042)                       # flèche de la galerie (fraction de sa longueur)
        self.span = r.uniform(.004, .011)                        # flèche d'une portée entre deux poteaux
        self.lean = math.radians(r.uniform(.5, 1.5)) * r.choice((-1, 1))
        self.lean_d = math.radians(r.uniform(-.35, .35))
        self.sagged = r.random() < .85                           # quelques galeries restent saines
        style = B["style"]
        street = B["street"]
        p = MODEST.get(style, .2) * r.choice((0, 0, .5, 1, 1.6, 2.6))
        cls = {"Bourbon St": .7, "Royal St": .75, "Decatur St": .85, "Chartres St": .85}.get(street, 1.1)
        self.ac_p = min(.8, .8 * p * cls) if creole else min(.3, .08 * p * cls)
        self.cable_p = (.55 if creole else .35) * (.65 if style == "pontalba" else 1.)
        self.dish_p = .05 * cls

    def cor(self, s, L):
        return self.cor_off + self.cor_slope * (s - L / 2)

    def band(self, s, L, f):
        return self.band_off * (1 + .3 * (f % 3)) + self.band_slope * (s - L / 2)


class Sag:
    """Affaissement d'une galerie : creux global au milieu, plus un creux par portée. Nul aux deux bouts."""

    def __init__(self, imp, s0, s1, n):
        self.s0, self.s1, self.n = s0, s1, max(1, n)
        r = imp.r
        L = max(s1 - s0, 1.)
        self.A = min(.075, imp.sag * L) if imp.sagged else .004
        self.a = imp.span if imp.sagged else .002
        self.k = [r.uniform(.5, 1.4) for _ in range(self.n)]

    def __call__(self, s, lev=1):
        u = (s - self.s0) / (self.s1 - self.s0 or 1.)
        if u <= 0. or u >= 1.:
            return 0.
        v = u * self.n
        i = min(int(v), self.n - 1)
        w = v - i
        return -self.A * 4 * u * (1 - u) * (1 + .12 * (lev - 1)) - self.a * self.k[i] * 4 * w * (1 - w)


def wbox(b, F, s0, s1, d0, d1, z0, z1, mat, col, dz, step=1.6):
    """Comme MeshBuf.box, mais chaque coin est décalé de dz(s, d) en hauteur. Coupée en tronçons de `step` mètres."""
    n = max(1, math.ceil((s1 - s0) / step))
    P = F.p
    for i in range(n):
        a, c = s0 + (s1 - s0) * i / n, s0 + (s1 - s0) * (i + 1) / n
        o = {(x, d): dz(x, d) for x in (a, c) for d in (d0, d1)}

        def pt(x, d, z):
            return P(x, d, z + o[(x, d)])
        a0, b0, c0, e0 = pt(a, d0, z0), pt(c, d0, z0), pt(c, d1, z0), pt(a, d1, z0)
        A, B, C, E = pt(a, d0, z1), pt(c, d0, z1), pt(c, d1, z1), pt(a, d1, z1)
        b.face([a0, b0, B, A], mat, col, [(a, z0), (c, z0), (c, z1), (a, z1)])
        if i == n - 1:
            b.face([b0, c0, C, B], mat, col, [(d0, z0), (d1, z0), (d1, z1), (d0, z1)])
        b.face([c0, e0, E, C], mat, col, [(c, z0), (a, z0), (a, z1), (c, z1)])
        if i == 0:
            b.face([e0, a0, A, E], mat, col, [(d1, z0), (d0, z0), (d0, z1), (d1, z1)])
        b.face([A, B, C, E], mat, col, [(a, d0), (c, d0), (c, d1), (a, d1)])
        b.face([e0, c0, b0, a0], mat, col, [(a, d1), (c, d1), (c, d0), (a, d0)])


# ------------------------------------------------------------------ modules : poteaux penchés
def lean_module(base, kx, ky):
    """Poteau ou colonne de hauteur 1 dont le sommet est décalé de kx (le long de la galerie) et ky (vers l'intérieur) mètres.
    Mis à l'échelle en hauteur h par l'instance, l'inclinaison vaut atan(k / h)."""
    mb = {"post": modules.post, "column": modules.column}[base]()
    mb.v = [(x + kx * z, y + ky * z, z) for x, y, z in mb.v]
    return mb


# ------------------------------------------------------------------ modules : climatiseurs de fenêtre
# largeur, hauteur du caisson, couleur, grille sombre
AC_SPECS = [(.58, .36, "#cfc6ad", "#26292a"), (.64, .40, "#a7abac", "#202324"), (.52, .34, "#dcdad2", "#2a2c2d"),
            (.60, .37, "#bdb394", "#25282a"), (.66, .42, "#d8d6ce", "#222527")]


def ac_unit(spec, fill):
    """Climatiseur de fenêtre. Origine : centre, sur l'appui, dans le plan du mur ; il sort de .40 m vers la rue.
    fill : largeur de chaque panneau de joue (plastique plissé) de part et d'autre du caisson, jusqu'à l'encadrement."""
    w, h, col, dark = AC_SPECS[spec]
    b = MeshBuf()
    y0, y1 = -.40, .11
    b.box(ID, -w / 2, w / 2, y0, y1, .0, h, "glossc", col)
    b.box(ID, -w / 2 - .012, w / 2 + .012, y0 - .012, y0 + .03, -.008, h + .012, "glossc", shade(col, .9))     # collerette de la face extérieure
    for k in range(7):                                         # grille de la face extérieure
        z = .03 + (h - .06) * k / 6
        b.box(ID, -w / 2 + .035, w / 2 - .035, y0 - .02, y0 - .008, z, z + .022, "glossc", dark)
    b.box(ID, -w / 2 + .03, -w / 2 + .045, y0 - .02, y0 - .008, .03, h - .03, "glossc", dark)
    b.box(ID, w / 2 - .045, w / 2 - .03, y0 - .02, y0 - .008, .03, h - .03, "glossc", dark)
    for sg in (-1, 1):                                         # ouïes latérales
        x = sg * w / 2
        for k in range(6):
            z = .06 + (h - .12) * k / 5
            b.box(ID, x - .003 if sg > 0 else x - .007, x + .007 if sg > 0 else x + .003, y0 + .08, y0 + .27, z, z + .016, "glossc", dark)
    if fill > .02:                                             # joues pliantes de part et d'autre
        for sg in (-1, 1):
            x0, x1 = sorted((sg * (w / 2 - .01), sg * (w / 2 + fill)))
            b.box(ID, x0, x1, -.008, .04, .0, h * .96, "glossc", "#d9d6cb")
            for k in range(1, 4):
                b.box(ID, x0 + (x1 - x0) * k / 4 - .002, x0 + (x1 - x0) * k / 4 + .002, -.011, -.008, .01, h * .95, "glossc", "#bdbab0")
    for sg in (-1, 1):                                         # équerres sous le caisson, scellées dans le mur
        x = sg * (w / 2 - .07)
        b.tube([(x, -.01, -.3), (x, -.04, -.3), (x, -.36, -.004)], .009, "iron", n=4)
        b.tube([(x, -.02, -.02), (x, -.34, -.012)], .008, "iron", n=4)
    b.tube([(w / 2 - .02, -.05, h * .35), (w / 2 + .03, -.07, h * .15), (w / 2 + .04, -.045, -.1), (w / 2 + .02, -.03, -.26)], .005, "rubber", n=4)   # cordon d'alimentation
    return b


# ------------------------------------------------------------------ modules : parabole murale
def dish(yaw):
    """Parabole d'abonné de 46 cm sur une potence de 35 cm. Origine : scellement au mur, axe de visée dirigé vers la rue et le ciel."""
    b = MeshBuf()
    el = math.radians(36)
    A = (math.sin(yaw) * math.cos(el), -math.cos(yaw) * math.cos(el), math.sin(el))
    U = (math.cos(yaw), math.sin(yaw), 0.)
    V = (A[1] * U[2] - A[2] * U[1], A[2] * U[0] - A[0] * U[2], A[0] * U[1] - A[1] * U[0])
    C = (A[0] * -.06 + 0, -.40, .18)
    R, nr, na = .23, 3, 20
    P = lambda r, t, dep: tuple(C[i] + r * math.cos(t) * U[i] + r * math.sin(t) * V[i] - A[i] * dep for i in range(3))
    rings = [[P(R * i / nr, TAU * k / na, .075 * (1 - (i / nr) ** 2)) for k in range(na)] for i in range(nr + 1)]
    for k in range(na):
        m = (k + 1) % na
        b.face([rings[0][k], rings[1][k], rings[1][m]], "glossc", "#d3d2cc", smooth=True)
        for i in range(1, nr):
            b.face([rings[i][k], rings[i][m], rings[i + 1][m], rings[i + 1][k]], "glossc", "#d3d2cc", smooth=True)
    b.box(ID, -.05, .05, -.02, 0, .08, .24, "alloy")
    b.tube([(0, -.015, .16), (0, -.2, .17), (C[0] - A[0] * .05, C[1] - A[1] * .05, C[2] - A[2] * .05)], .014, "alloy", n=6)
    foc = tuple(C[i] + A[i] * .3 for i in range(3))
    b.tube([(C[0], C[1], C[2]), foc], .007, "alloy", n=4)
    b.box(ID, foc[0] - .02, foc[0] + .02, foc[1] - .02, foc[1] + .02, foc[2] - .03, foc[2] + .03, "glossc", "#2a2d2e")
    b.tube([(foc[0], foc[1], foc[2] - .03), (foc[0] * .2, -.09, .0), (0, -.03, -.05), (0, -.03, -.9), (0, -.0, -.95)], .006, "rubber", n=4)
    return b


# ------------------------------------------------------------------ modules : enseignes pendues
def hung_sign(k, chain):
    """Panneau de bois peint pendu par deux chaînes à une barre. Origine : la barre, sous le plafond de la galerie.
    Le panneau est dans le plan x-z (lisible de ±y) ; tourné de 90° par l'instance, il se lit en marchant le long de la rue."""
    from signs import SHOPS, oval, outline_rect, write
    name, sub, form, bg, fg, kind = SHOPS[k]
    b = MeshBuf()
    W, H = .46, .25
    zc = -chain - H                                            # centre du panneau
    b.box(ID, -W * .8, W * .8, -.012, .012, -.016, 0, "iron")  # barre de suspension
    for sg in (-1, 1):
        x = sg * W * .72
        b.box(ID, x - .02, x + .02, -.02, .02, -.006, .0, "iron")
        n = int((chain + .03) / .042)
        for q in range(n):                                     # chaînes : maillons croisés
            z0 = -.016 - q * .042
            if q % 2:
                b.box(ID, x - .004, x + .004, -.009, .009, z0 - .046, z0, "iron")
            else:
                b.box(ID, x - .009, x + .009, -.004, .004, z0 - .046, z0, "iron")
        b.box(ID, x - .016, x + .016, -.016, .016, zc + H - .006, zc + H + .016, "iron")                  # œillet sur le panneau
    C = Frame((0, 0, zc), (1, 0))
    for F, s in ((C, 1), (Frame((0, 0, zc), (-1, 0)), -1)):
        if form == "oval":
            oval(b, F, W, H, 0, -.026, fg)
            oval(b, F, W - .022, H - .022, 0, -.028, bg)
        else:
            b.wall(F, -W, W, -H, H, "glossc", bg, -.024)
            outline_rect(b, F, W - .022, H - .022, 0, -.027, .012, fg)
        fit = 1.5 * W if form == "oval" else 1.7 * W
        words = name.split(" ")
        big = .13 if sub else .15
        if len(name) > 12 and len(words) > 1:
            cut = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
            write(b, F, " ".join(words[:cut]), kind, 0, .015, .1, -.029, fg, fit=fit * .9)
            write(b, F, " ".join(words[cut:]), kind, 0, -.1, .1, -.029, fg, fit=fit)
        else:
            write(b, F, name, kind, 0, -.04 if sub else -.065, big, -.029, fg, fit=fit)
            if sub:
                write(b, F, sub, "sans", 0, -.16, .04, -.029, fg, fit=fit * .78)
    if form == "oval":
        n = 36
        for j in range(n):
            a, e = TAU * j / n, TAU * (j + 1) / n
            rim = lambda t, d: (W * math.cos(t), d, zc + H * math.sin(t))
            b.face([rim(a, -.026), rim(e, -.026), rim(e, .026), rim(a, .026)], "glossc", fg)
    else:
        b.box(C, -W, W, -.0235, .0235, -H, H, "glossc", bg)
    return b


# ------------------------------------------------------------------ pose sur les façades
class Quotidien:
    def __init__(self, builder):
        self.B = builder
        self.last_sign = -1

    def module(self, name, make):
        if name not in self.B.windows:
            self.B.windows[name] = make()
        return name

    # --------------------------------------------------------- poteaux
    def post(self, base, h, tx, ty):
        """Nom du module de poteau penché de tx, ty radians sur la hauteur h ; sinon le module droit."""
        kx, ky = round(h * math.tan(tx) / .02) * .02, round(h * math.tan(ty) / .02) * .02
        if abs(kx) < .01 and abs(ky) < .01:
            return base, 0., 0.
        name = f"{base}~{round(kx * 50)}~{round(ky * 50)}"
        self.module(name, lambda: lean_module(base, kx, ky))
        return name, kx, ky

    # --------------------------------------------------------- climatiseurs
    def windows(self, b, F, L, z, f, ops, boxed, look, imp, dirt, creole, upper):
        """Climatiseurs sous la partie basse des fenêtres à guillotine, ou dans l'imposte des portes-fenêtres."""
        if imp.ac_p <= .0 or not self.B.city.get("subtropical"):
            return
        inst = self.B.inst
        r = rnd("ac", F.o[0].__round__(2), F.o[1].__round__(2), F.o[2].__round__(2), f)
        for i, (c, w, lo, hi, key, scl, tint) in enumerate(ops):
            if not key.startswith("win_") or i in boxed:
                continue
            _, kind, ww, hh, state = key.split("_")
            ww, hh = float(ww), float(hh)
            if state == "closed":
                continue
            french = kind == "french"
            p = imp.ac_p * (.45 if french else 1.) * (.75 if f == 0 else 1.)
            if r.random() > p:
                continue
            if french:
                spec = 2
                z0 = z + lo + hh * .8 + .02
                if hh * .2 < .45:
                    continue
            else:
                spec = r.choice((0, 0, 1, 2, 3, 4)) if ww > .85 else 2
                z0 = z + lo
                if hh < AC_SPECS[spec][1] + .45:
                    continue
            wa = AC_SPECS[spec][0]
            fill = max(0., min(.4, round(((ww - wa) / 2) / .05) * .05))
            name = self.module(f"clim{spec}_{round(fill * 20)}", lambda: ac_unit(spec, fill))
            s = c + r.uniform(-.025, .025)
            inst.add(name, F.p(s, 0, z0), F.angle, 1.)
            if r.random() < .55 and not french:                # traînée d'eau sous l'appui
                try:
                    sb = salissures.buf(b)
                    ztop = z0 - .1
                    ln = r.uniform(.55, 1.3)
                    if dirt.cur is not None and dirt.cur[0] is F:
                        ln = min(ln, ztop - dirt.limit(s - .1, s + .1, ztop, dirt.cur[3] + .5))
                    if ln > .3:
                        sc = salissures
                        k = r.uniform(.6, .95)
                        sc.strip(sb, F, s + r.uniform(-.08, .08), r.uniform(.12, .22), ztop, ln, "sal_coul",
                                 sc.tone(look["wall_color"], k, sc.GRIS), r.uniform(.45, .8), r.uniform(-.04, .04))
                except Exception:
                    pass

    # --------------------------------------------------------- câbles
    def cables(self, b, F, L, H, levels, look, imp, fops, gal, lamp_s, vine_s, meter):
        """Faisceau de fils le long de la corniche (ou sous le plafond de la galerie), qui descend vers le compteur ou un coffret.

        fops : {étage: (altitude du plancher, baies)}. meter : un compteur est posé à s = 0,2 (sa gaine monte à 3,1 m)."""
        r = rnd("cab", round(F.o[0], 2), round(F.o[1], 2), round(F.angle, 3))
        used = [(c - w / 2 - .4, c + w / 2 + .4) for _z, ops in fops.values() for c, w, *_ in ops]
        used.append((L - .5, L))
        used += [(s - .6, s + .6) for s in (lamp_s, vine_s) if s is not None]
        free = [s for s in (L * k / 40 for k in range(2, 39)) if not any(a < s < e for a, e in used)]
        has_route = r.random() < imp.cable_p
        has_box = r.random() < (.35 if has_route else .1)
        if meter and r.random() < .8:
            has_route = True
        if not (has_route or has_box) or not (free or meter):
            return
        gallery = gal in ("gallery", "balcony") and levels[1] > 3.3
        wall_up = (levels[1] - .4) if gallery else H - .52
        if gallery:                                              # sous la dalle, au-dessus des portes et vitrines du rez-de-chaussée
            top = max((hi for *_, hi, _k, _s, _t in fops[0][1]), default=0.) if 0 in fops else 0.
            if wall_up < top + .12:
                return
        dd, dv = (-.045, -.04) if gallery else (-.09, -.065)
        if meter:
            s_v, zb = .2, 3.1
        else:
            third = max(1, len(free) // 3)
            s_v = r.choice(free[:third] + free[-third:] if len(free) > 3 else free)
            zb = r.uniform(1.9, 2.5)
            has_box = True
        n_w = r.choice((2, 3, 3))
        rad = [r.uniform(.0045, .0062) for _ in range(n_w)]
        dark = "rubber"
        top_wire = wall_up if (has_route or meter) else min(wall_up, zb + r.uniform(.7, 1.6))
        s_a = None
        if has_route or meter:                                   # tracé horizontal : entre par un perçage, colliers tous les ~1,2 m
            s_a = (.16 if s_v > L / 2 else L - .45) if not meter else L * r.uniform(.4, .9)
            if abs(s_v - s_a) < .8:
                s_a = L - .45 if s_v < L / 2 else .16
            span = abs(s_v - s_a)
            nc = max(1, round(span / 1.2))
            sag = r.uniform(.006, .02)
            ns = nc * 4
            sgn = 1 if s_v > s_a else -1
            for q in range(n_w):
                zq = top_wire - q * .013
                pts = []
                for j in range(ns + 1):
                    t = j / ns
                    u = (t * nc) % 1.
                    pts.append(F.p(s_a + (s_v - s_a) * t, dd, zq - sag * 4 * u * (1 - u)))
                pts[0] = F.p(s_a, dd, zq)
                # coude, puis descente (ou arrêt du tracé dans le mur côté compteur)
                x = s_v + (q - (n_w - 1) / 2) * .011
                pts.append(F.p(x, dv, zq - .1))
                if top_wire > zb + .3:
                    pts.append(F.p(x, dv, (zq + zb) / 2))
                    pts.append(F.p(x, dv, zb + .02 if not meter else zb))
                b.tube(pts, rad[q], dark, n=3)
                b.tube([F.p(s_a, dd, zq), F.p(s_a - sgn * .035, dd * .4, zq + .01), F.p(s_a - sgn * .06, 0, zq + .012)], rad[q], dark, n=3)
            for j in range(nc + 1):
                s = s_a + (s_v - s_a) * j / nc
                b.box(F, s - .012, s + .012, dd - .012, 0, top_wire - .03, top_wire + .016, "iron")
        else:                                                    # fils qui descendent seuls depuis le plafond de la galerie
            for q in range(n_w):
                x = s_v + (q - (n_w - 1) / 2) * .011
                b.tube([F.p(x, dv, top_wire), F.p(x, dv, (top_wire + zb) / 2), F.p(x, dv, zb + .02)], rad[q], dark, n=3)
        for q in range(int((top_wire - zb) / .8)):               # colliers de la descente
            z = top_wire - .45 - q * .8
            if z > zb + .1:
                b.box(F, s_v - .02, s_v + .02, dv - .01, 0, z, z + .025, "iron")
        if has_box and not meter:                                # coffret de raccordement
            bw, bh = r.choice((.22, .26, .3)), r.choice((.3, .36, .44))
            col = r.choice(("#8e9494", "#a9aca8", "#7d8386", "#b4b2a6"))
            b.box(F, s_v - bw / 2, s_v + bw / 2, -.11, 0, zb - bh, zb, "glossc", col)
            b.box(F, s_v - bw / 2 + .018, s_v + bw / 2 - .018, -.118, -.11, zb - bh + .018, zb - .018, "glossc", shade(col, .88))
            b.box(F, s_v + bw / 2 - .05, s_v + bw / 2 - .035, -.124, -.118, zb - bh * .55, zb - bh * .45, "iron")
            b.tube([F.p(s_v, -.04, zb - bh), F.p(s_v, -.045, zb - bh - .4), F.p(s_v, -.04, max(.3, zb - bh - 1.3))], .02, "alloy", n=6)
            if r.random() < .5:
                b.tube([F.p(s_v + bw * .25, -.11, zb - bh), F.p(s_v + bw * .3, -.14, zb - bh - .25), F.p(s_v + bw * .55, -.05, zb - bh - .55), F.p(s_v + bw * .55, -.01, zb - bh - .6)], .007, dark, n=3)

    # --------------------------------------------------------- parabole
    def dish_on(self, F, L, fops, levels, r):
        """Petite parabole sur un trumeau d'un étage supérieur."""
        free = [s for s in (L * k / 30 for k in range(2, 29)) if not any(c - w / 2 - .5 < s < c + w / 2 + .5 for _z, ops in fops.values() for c, w, *_ in ops)]
        if not free or len(levels) < 3:
            return
        s = r.choice(free)
        z = levels[len(levels) - 2] + r.uniform(1.4, 2.0)
        yaw = r.choice((-.35, 0., .3))
        name = self.module(f"parabole{round(yaw * 10)}", lambda: dish(yaw))
        self.B.inst.add(name, F.p(s, 0, z), F.angle, r.uniform(.92, 1.1))

    # --------------------------------------------------------- enseignes
    def hung(self, F, L, D, levels, look, gops, posts_s, r, style_p):
        """Enseignes de bois pendues sous le plafond de la galerie, devant les commerces. Renvoie les s occupés."""
        from signs import SHOPS
        taken = []
        m = max(1, round(L / .62))
        mids = [(a + b) / 2 for a, b in zip(posts_s, posts_s[1:])]
        shops = [(c, w) for c, w, lo, hi, key, *_ in gops if key.startswith(("shop_", "arch_shop"))]
        for c, w in shops:
            if r.random() > style_p:
                continue
            s = L * round(c / L * m) / m                           # à l'aplomb d'une solive
            if any(abs(s - x) < .45 for x in posts_s) or any(abs(s - x) < .5 for x in mids):
                s += .62 * r.choice((-1, 1))
                s = L * round(s / L * m) / m
                if any(abs(s - x) < .45 for x in posts_s) or any(abs(s - x) < .5 for x in mids):
                    continue
            if s < .5 or s > L - .5 or any(abs(s - x) < 1.5 for x in taken):
                continue
            k = r.randrange(len(SHOPS))
            while k == self.last_sign:
                k = r.randrange(len(SHOPS))
            self.last_sign = k
            zc = levels[1] - .22
            ok = [c for c in (5, 8, 11) if c / 10 <= zc - 2.4 - .5]          # le bas du panneau reste à plus de 2,4 m
            if not ok:
                continue
            ci = r.choice(ok)
            name = self.module(f"pendu:{k}:{ci}", lambda: hung_sign(k, ci / 10))
            across = r.random() < .72
            self.B.inst.add(name, F.p(s, -D * r.uniform(.4, .6), zc), F.angle + (math.pi / 2 if across else 0.) + r.uniform(-.06, .06), 1.)
            taken.append(s)
        return taken
