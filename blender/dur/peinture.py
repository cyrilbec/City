"""Sang, traînées, empreintes et griffures peints à plat sur un bois (ponton, rame) : bien plus vrai que des volumes posés."""
import math
import random

import numpy as np

import lib


class Planche:
    """Une zone plane [x0, x1] x [y0, y1] (m) et sa texture : couleur sRGB, rugosité, relief (mm)."""

    def __init__(self, x0, x1, y0, y1, pas, dossier="dark_wood", tuile=1.1, teinte=(1, 1, 1), rug=.55):
        self.x0, self.x1, self.y0, self.y1 = x0, x1, y0, y1
        self.W, self.H = int((x1 - x0) / pas), int((y1 - y0) / pas)
        u, v = np.meshgrid((np.arange(self.W) + .5) / self.W, (np.arange(self.H) + .5) / self.H)
        self.X, self.Y = x0 + u * (x1 - x0), y0 + v * (y1 - y0)
        self.P = np.stack([self.X.ravel(), self.Y.ravel(), np.zeros(self.W * self.H)], 1)
        src = lib.lire(lib.ROOT / "assets" / "textures" / dossier / "diff.jpg")[..., :3]
        n = src.shape[0]
        i = ((self.Y / tuile % 1) * n).astype(int) % n
        j = ((self.X / tuile % 1) * src.shape[1]).astype(int) % src.shape[1]
        self.C = src[i, j].astype(np.float64) * teinte
        self.rug = np.full((self.H, self.W), rug)
        self.relief = np.zeros((self.H, self.W))

    def bruit(self, f, graine, etire=(1, 1, 1)):
        return lib.fbm(self.P * etire, f, graine).reshape(self.H, self.W)

    def grain(self):
        """Un grain fin, calculé une seule fois."""
        if getattr(self, "_grain", None) is None:
            self._grain = lib.lisse(self.bruit(330, 100), .3, .6)
        return self._grain

    def sang(self, k, frais=1.0, graine=0):
        """k : couverture [0, 1]. Frais : sombre et luisant au centre, brun sur les bords minces."""
        k = np.clip(k, 0, 1)
        epais = lib.lisse(k, .45, 1.0)
        col = np.array((.30, .045, .025)) + (np.array((.13, .006, .004)) - (.30, .045, .025)) * epais[..., None]
        caillot = lib.lisse(self.bruit(45, graine + 5), .60, .72) * epais
        col = col * (1 - .55 * caillot[..., None])
        a = lib.lisse(k, .03, .5) * .96
        self.C = self.C * (1 - a[..., None]) + col * a[..., None]
        self.rug = self.rug * (1 - a) + (.07 if frais > .5 else .35) * a
        self.relief += .5 * epais * frais + .25 * caillot

    def _boite(self, ax, ay, bx, by, r):
        sx, sy = (self.x1 - self.x0) / self.W, (self.y1 - self.y0) / self.H
        i0, i1 = int((min(ax, bx) - r - self.x0) / sx) - 1, int((max(ax, bx) + r - self.x0) / sx) + 2
        j0, j1 = int((min(ay, by) - r - self.y0) / sy) - 1, int((max(ay, by) + r - self.y0) / sy) + 2
        return slice(max(j0, 0), max(min(j1, self.H), 0)), slice(max(i0, 0), max(min(i1, self.W), 0))

    def capsule(self, a, b, r0, r1, graine=0, bord=.25):
        """(couverture, position le long de l'axe) d'un trait de a à b, de rayons r0 à r1."""
        ax, ay = a
        bx, by = b
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy + 1e-9
        k, pos = np.zeros((self.H, self.W)), np.zeros((self.H, self.W))
        z = self._boite(ax, ay, bx, by, max(r0, r1) * (1 + bord))
        X, Y = self.X[z], self.Y[z]
        t = np.clip(((X - ax) * dx + (Y - ay) * dy) / L2, 0, 1)
        d = np.hypot(X - ax - t * dx, Y - ay - t * dy)
        r = r0 + (r1 - r0) * t
        k[z] = lib.lisse(d, r * (1 + bord), r * (1 - bord))
        pos[z] = t
        return k, pos

    def flaque(self, c, r, graine=0):
        d = np.hypot(self.X - c[0], self.Y - c[1]) / r
        d = d + .9 * (self.bruit(2.2 / r, graine) - .5) + .25 * (self.bruit(9 / r, graine + 1) - .5)
        k = lib.lisse(d, 1.05, .9)
        halo = lib.lisse(d, 1.3, 1.0) * .25
        return np.maximum(k, halo)

    def gouttes(self, c, etendue, n, r0, r1, graine=0):
        rng = random.Random(graine)
        k = np.zeros((self.H, self.W))
        for _ in range(n):
            a, d = rng.uniform(0, math.tau), rng.random() ** .7 * etendue
            p = (c[0] + math.cos(a) * d, c[1] + math.sin(a) * d * .7)
            r = rng.uniform(r0, r1)
            q = (p[0] + math.cos(a) * r * rng.uniform(0, 3), p[1] + math.sin(a) * r * rng.uniform(0, 2))
            m, _t = self.capsule(p, q, r, r * .4, bord=.3)
            k = np.maximum(k, m)
        return k

    def trainee(self, p0, p1, w0, w1, graine=0, stries=170):
        """Frottis d'un corps tiré : bandes parallèles, déchirées, qui s'épuisent."""
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        L = math.hypot(dx, dy)
        ux, uy = dx / L, dy / L
        t = ((self.X - p0[0]) * ux + (self.Y - p0[1]) * uy) / L
        n = -(self.X - p0[0]) * uy + (self.Y - p0[1]) * ux
        n = n + .030 * (lib.fbm(np.stack([t.ravel() * L, np.zeros(t.size), np.zeros(t.size)], 1), 3.5, graine + 9).reshape(t.shape) - .5) * 2
        w = w0 + (w1 - w0) * np.clip(t, 0, 1)
        q = np.stack([n.ravel() * stries, t.ravel() * L * 5, np.full(t.size, graine * 1.3)], 1)
        s = lib.fbm(q, 1.0, graine).reshape(t.shape)
        gros = lib.fbm(q * (.22, .8, 1), 1.0, graine + 3).reshape(t.shape)
        k = lib.lisse(np.abs(n), w * 1.1, w * .55) * lib.lisse(t, -.02, .06) * lib.lisse(t, 1.05, .55)
        k = k * (lib.lisse(s, .38, .62) * (.45 + .8 * gros) + (1 - lib.lisse(t, .0, .45)) * .6)
        return np.clip(k, 0, 1)

    def main(self, p, cap, taille=1.0, glisse=0.0, graine=0):
        """Empreinte d'une main à plat (doigts vers `cap`, radians), qui a glissé en arrière de `glisse` mètres."""
        rng = random.Random(graine)
        ca, sa = math.cos(cap), math.sin(cap)

        def q(x, y):                                    # x : vers les doigts, y : vers le pouce
            return (p[0] + (x * ca - y * sa) * taille, p[1] + (x * sa + y * ca) * taille)
        parts = [(q(-.030, -.004), q(.018, -.012), .026, .021), (q(-.030, .014), q(.004, .030), .020, .012), (q(.018, -.030), q(.026, .020), .014, .013)]
        doigts = [((.045, .022), (.103, .033)), ((.052, .002), (.122, .004)), ((.048, -.018), (.112, -.025)), ((.036, -.036), (.084, -.052))]
        doigts.append(((-.012, .038), (.030, .070)))
        bouts = []
        for (a, b) in doigts:
            m1 = (a[0] + (b[0] - a[0]) * .40, a[1] + (b[1] - a[1]) * .40)
            m2 = (a[0] + (b[0] - a[0]) * .55, a[1] + (b[1] - a[1]) * .55)
            parts.append((q(*a), q(*m1), .0095, .0088))
            parts.append((q(*m2), q(*b), .0087, .0098))
            bouts.append(b)
        k = np.zeros((self.H, self.W))
        for a, b, r0, r1 in parts:
            m, _t = self.capsule(a, b, r0 * taille, r1 * taille, bord=.14)
            k = np.maximum(k, m)
        grain = self.bruit(260, graine + 2)
        k = k * (.55 + .75 * lib.lisse(grain, .30, .62))
        if glisse:
            for b in bouts + [(.012, .0), (-.01, .02), (-.015, -.02)]:
                debut = q(*b)
                fin = q(b[0] - glisse / taille * rng.uniform(.7, 1.15), b[1] * rng.uniform(.75, 1.1))
                m, t = self.capsule(debut, fin, .0088 * taille, .0032 * taille, bord=.35)
                stries = lib.lisse(self.bruit(320, graine + 4, (.12 if abs(ca) > .7 else 1, .12 if abs(sa) > .7 else 1, 1)), .36, .60)
                k = np.maximum(k, m * (1 - .55 * t) * (.35 + .85 * stries))
        return np.clip(k, 0, 1)

    def griffures(self, p0, p1, n=4, ecart=.019, graine=0):
        """Les ongles dans le bois : sillons clairs à coeur sombre, un peu de sang au bout."""
        rng = random.Random(graine)
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        L = math.hypot(dx, dy)
        nx, ny = -dy / L, dx / L
        for i in range(n):
            o = (i - (n - 1) / 2) * ecart
            a = (p0[0] + nx * o + rng.uniform(-.02, .02), p0[1] + ny * o)
            m = (p0[0] + dx * .5 + nx * (o + rng.uniform(-.006, .006)), p0[1] + dy * .5 + ny * (o + rng.uniform(-.006, .006)))
            b = (p1[0] + nx * o * 1.15 + rng.uniform(-.03, .03), p1[1] + ny * o * 1.15)
            for s, e, r0, r1 in ((a, m, .0042, .0034), (m, b, .0034, .0010)):
                clair, _t = self.capsule(s, e, r0, r1, bord=.3)
                clair *= .5 + .7 * self.grain()
                creux, _t = self.capsule(s, e, r0 * .45, r1 * .45, bord=.4)
                self.C = self.C * (1 - clair[..., None] * .8) + np.array((.52, .36, .20)) * clair[..., None] * .8
                self.C = self.C * (1 - creux[..., None] * .7)
                self.rug = self.rug * (1 - clair) + .75 * clair
                self.relief -= .9 * creux

    def matiere(self, nom):
        C = self.C + (self.bruit(700, 3) - .5)[..., None] * .03
        f = lib.ecrire(lib.COMMUN / f"{nom}.jpg", C, 94)
        r = lib.ecrire(lib.COMMUN / f"{nom}_r.jpg", np.repeat(np.clip(self.rug, .04, 1)[..., None], 3, 2))
        gy, gx = np.gradient(self.relief)
        px = (self.x1 - self.x0) / self.W * 1000            # mm par texel
        N = np.dstack([-gx / px, gy / px, np.ones_like(gx)])
        N /= np.linalg.norm(N, axis=2)[..., None]
        n = lib.ecrire(lib.COMMUN / f"{nom}_n.png", N * .5 + .5)
        return lib.matiere(nom, f, rug=.5, normale=n, rugosite=r, spec=.5)

    def uv_mur(self, ob):
        """Zone debout : u suit x, v suit z (les chants prennent leur profondeur)."""
        me = ob.data
        uvl = me.uv_layers.active.data
        M = ob.matrix_basis
        for p in me.polygons:
            n = p.normal
            for l in p.loop_indices:
                co = M @ me.vertices[me.loops[l].vertex_index].co
                x = co.x + (co.y if abs(n.x) > .5 else 0)
                z = co.z + (co.y if abs(n.z) > .5 else 0)
                uvl[l].uv = ((x - self.x0) / (self.x1 - self.x0), (z - self.y0) / (self.y1 - self.y0))

    def uv(self, ob, decal=(0, 0)):
        """UV à plat (vue de dessus) pour l'objet (placé à son emplacement) sur cette zone."""
        me = ob.data
        uvl = me.uv_layers.active.data
        M = ob.matrix_basis
        for p in me.polygons:
            n = p.normal
            for l in p.loop_indices:
                co = M @ me.vertices[me.loops[l].vertex_index].co
                z = co.z if abs(n.z) < .5 else 0
                uvl[l].uv = ((co.x + decal[0] + z - self.x0) / (self.x1 - self.x0), (co.y + decal[1] + z - self.y0) / (self.y1 - self.y0))
