"""Décor du rite de l'îlot des tambours (chantier M24) : tout est modelé ici, d'après out/bayou/plan/rituel.json (tools/bayou_rituel_plan.py).

    blender -b --factory-startup -P tools/bayou_rituel.py -- [--seul nom,nom] [--apercu image.png]

Écrit out/bayou/ue/fbx/rite_*.fbx (lus par unreal/scripts/bayou_rituel.py). Couleur de sommet « Col » : racine carrée de la couleur linéaire.
Modules posés à l'origine du plan (rite_sol, rite_veve, rite_feu, rite_poteau, rite_autel, rite_tambours, rite_bancs, rite_guirlandes, rite_ponton),
modules répétés ou portés (rite_bougie, rite_flamme, rite_radeau, rite_lanterne0..2, rite_etincelle, rite_carte, rite_jupe0..3, rite_foulard0..3, rite_ceinture0..2, rite_asson).
Les habits portés sont modelés dans le repère d'un passant debout : pieds à z = 0, face vers -y.
Les motifs (vévé, bannières) sont inventés : aucun signe d'un culte réel n'est recopié.
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np

RACINE = Path(__file__).resolve().parent.parent
PLAN, SORTIE = RACINE / "out" / "bayou" / "plan", RACINE / "out" / "bayou" / "ue" / "fbx"
arg = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
lit = lambda n, d: arg[arg.index(n) + 1] if n in arg else d
SEUL = [q for q in lit("--seul", "").split(",") if q]
APERCU = lit("--apercu", "")
R = json.load(open(PLAN / "rituel.json", encoding="utf-8"))
S = R["sol"]
TAU = 2 * math.pi
rng = random.Random(12)
V = np.array

BLANC, ECRU, NOIR = (.72, .70, .64), (.55, .47, .34), (.012, .011, .010)
ROUGE, INDIGO, BLEU, OCRE, VIOLET, VERT, OR, ARGENT = (.36, .022, .018), (.018, .028, .16), (.03, .14, .40), (.52, .24, .025), (.11, .018, .15), (.022, .11, .04), (.75, .45, .09), (.55, .56, .58)
BOIS, BOIS_S, ECORCE = (.16, .085, .038), (.055, .03, .016), (.075, .052, .036)


# ------------------------------------------------------------------ maillage
class M:
    def __init__(self):
        self.v, self.f, self.uv, self.c, self.m, self.slots = [], [], [], [], [], {}

    def faces(self, P, F, col, mat, uv=None):
        n = len(self.v)
        self.v += [tuple(map(float, q)) for q in P]
        s = self.slots.setdefault(mat, len(self.slots))
        for k, f in enumerate(F):
            self.f.append([i + n for i in f])
            self.uv += uv[k] if uv is not None else [(P[i][0], P[i][1]) for i in f]
            self.c.append(col(k) if callable(col) else col)
            self.m.append(s)

    def boite(self, centre, dims, col, mat="r_mat", cap=0.):
        c, s = math.cos(cap), math.sin(cap)
        x, y, z = (d / 2 for d in dims)
        P = [(centre[0] + c * i * x - s * j * y, centre[1] + s * i * x + c * j * y, centre[2] + k * z) for k in (-1, 1) for j in (-1, 1) for i in (-1, 1)]
        for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (1, 3, 7, 5), (0, 4, 6, 2)):
            self.faces([P[i] for i in f], [(0, 1, 2, 3)], col, mat, [[(0, 0), (1, 0), (1, 1), (0, 1)]])

    def tube(self, P, ray, col, mat="r_mat", cotes=10, bouts=True, bosse=0.):
        P = np.asarray(P, float)
        ray = np.broadcast_to(np.asarray(ray, float), len(P))
        T = np.gradient(P, axis=0)
        T /= np.linalg.norm(T, axis=1)[:, None] + 1e-12
        h = V((1., 0, 0)) if abs(T[0][0]) < .8 else V((0, 1., 0))
        W, L = [], [0.]
        for i in range(len(P)):
            u = h - T[i] * (h @ T[i])
            h = u = u / (np.linalg.norm(u) + 1e-12)
            w = np.cross(T[i], u)
            for j in range(cotes):
                a = TAU * j / cotes
                W.append(P[i] + ray[i] * (1 + bosse * rng.uniform(-1, 1)) * (math.cos(a) * u + math.sin(a) * w))
            if i:
                L.append(L[-1] + np.linalg.norm(P[i] - P[i - 1]))
        F, U = [], []
        for i in range(len(P) - 1):
            for j in range(cotes):
                k = (j + 1) % cotes
                F.append((i * cotes + j, i * cotes + k, (i + 1) * cotes + k, (i + 1) * cotes + j))
                U.append([(j / cotes, L[i]), ((j + 1) / cotes, L[i]), ((j + 1) / cotes, L[i + 1]), (j / cotes, L[i + 1])])
        self.faces(W, F, col if not callable(col) else (lambda k: col(k // cotes, k % cotes)), mat, U)
        if bouts:
            for i, s in ((0, -1), (len(P) - 1, 1)):
                f = [W[i * cotes + j] for j in range(cotes)][::s]
                self.faces(f, [tuple(range(cotes))], col(i, 0) if callable(col) else col, mat)

    def tour(self, o, prof, col, mat="r_mat", cotes=16, bosse=0.):
        """Solide de révolution : prof = [(z, rayon)] ; col(i, j) possible."""
        self.tube([(o[0], o[1], o[2] + z + 1e-5 * i) for i, (z, r) in enumerate(prof)], [r for _, r in prof], col, mat, cotes, True, bosse)

    def boule(self, c, r, col, mat="r_mat", n=10, bosse=0., ech=(1, 1, 1)):
        self.tube([(c[0], c[1], c[2] - r * ech[2] * math.cos(math.pi * i / (n // 2 + 2))) for i in range(n // 2 + 3)],
                  [max(1e-4, r * math.sin(math.pi * i / (n // 2 + 2))) for i in range(n // 2 + 3)], col, mat, n, False, bosse)

    def ruban(self, pts, larg, col, mat="r_farine", normale=(0, 0, 1)):
        P = np.asarray(pts, float)
        if len(P) < 2:
            return
        T = np.gradient(P, axis=0)
        N = np.cross(np.asarray(normale, float), T)
        N /= np.linalg.norm(N, axis=1)[:, None] + 1e-12
        W = []
        for p, n in zip(P, N):
            e = larg / 2 * rng.uniform(.75, 1.25)
            W += [p + n * e, p - n * e]
        self.faces(W, [(2 * i + 1, 2 * i + 3, 2 * i + 2, 2 * i) for i in range(len(P) - 1)], col, mat)

    def voile(self, a, b, h, col, mat="r_tissu", nx=8, nz=8, plis=.03, nplis=3, haut=0., pointe=0., loques=0.):
        """Tissu pendu sous le bord a-b, haut de h ; uv.y = distance au bord accroché (le vent en dépend). col(i, k) possible. Rend la surface f(u, t)."""
        a, b = V(a, float), V(b, float)
        d = b - a
        n = V((-d[1], d[0], 0.))
        n /= np.linalg.norm(n) + 1e-12
        ph = rng.uniform(0, 6)
        lg = [1 - loques * rng.random() for _ in range(nx + 1)]

        def f(u, t, ecart=0.):
            return a + d * u + V((0, 0, -h * t * lg[int(round(u * nx))])) + n * (plis * math.sin(TAU * nplis * u + ph) * (.25 + t) + plis * .4 * math.sin(TAU * nplis * 2.3 * u - ph + 3 * t) * t + ecart)
        W = [f(i / nx, k / nz) for k in range(nz + 1) for i in range(nx + 1)]
        F, U = [], []
        for k in range(nz):
            for i in range(nx):
                q = k * (nx + 1) + i
                F.append((q, q + 1, q + nx + 2, q + nx + 1))
                U.append([(i / nx, haut + h * k / nz), ((i + 1) / nx, haut + h * k / nz), ((i + 1) / nx, haut + h * (k + 1) / nz), (i / nx, haut + h * (k + 1) / nz)])
        self.faces(W, F, (lambda q: col(q % nx, q // nx)) if callable(col) else col, mat, U)
        return f

    def sequins(self, f, pts, col, larg, h, pas=.017, r=.0085, mat="r_paillettes", faces=(-1, 1)):
        """Chapelet de sequins le long d'un trait (u, t en mètres depuis le milieu du haut) sur la surface f d'un tissu de larg x h."""
        P = np.asarray(pts, float)
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        for q in np.arange(0, L[-1], pas):
            x, y = np.interp(q, L, P[:, 0]), np.interp(q, L, P[:, 1])
            u, t = .5 + x / larg, y / h
            if not (0 < u < 1 and 0 < t < 1):
                continue
            du, dt, c = r / larg, r / h, ton(col, .3)
            for e in faces:
                Q = [f(u + du * math.cos(k * TAU / 6), t + dt * math.sin(k * TAU / 6), .007 * e) for k in range(6)]
                self.faces(Q, [tuple(range(6))[::e]], c, mat, [[(u, t * h)] * 6])

    def objet(self, nom):
        me = bpy.data.meshes.new(nom)
        me.from_pydata(self.v, [], self.f)
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(self.uv, np.float32).ravel())
        C = np.repeat(np.asarray(self.c, np.float32), [len(f) for f in self.f], axis=0)
        me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.c_[np.sqrt(np.clip(C, 0, 1)), np.ones(len(C))].astype(np.float32).ravel())
        for s in self.slots:
            me.materials.append(bpy.data.materials.get("UE_" + s) or bpy.data.materials.new("UE_" + s))
        me.polygons.foreach_set("material_index", self.m)
        me.polygons.foreach_set("use_smooth", np.ones(len(self.f), bool))
        me.update()
        ob = bpy.data.objects.new(nom, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


melange = lambda a, b, t: tuple(x + (y - x) * t for x, y in zip(a, b))
ton = lambda c, k=.18: tuple(x * rng.uniform(1 - k, 1 + k) for x in c)


# ------------------------------------------------------------------ sol, vévé
def sol():
    B = M()
    C, F, Vv = R["centre"], R["feu"], R["veve"]
    na, nr = 96, 30
    ph = [rng.uniform(0, 6) for _ in range(3)]
    ray = lambda a: 11.6 + .7 * math.sin(3 * a + ph[0]) + .4 * math.sin(7 * a + ph[1])
    W = []
    for k in range(nr + 1):
        for i in range(na):
            a = TAU * i / na
            d = max(.02, ray(a) * (k / nr))
            W.append((C[0] + d * math.cos(a), C[1] + d * math.sin(a), S + .018 - (.04 * max(0, k / nr - .9) * 10)))
    F_, cols = [], []
    for k in range(nr):
        for i in range(na):
            j = (i + 1) % na
            q = (k * na + i, (k + 1) * na + i, (k + 1) * na + j, k * na + j)
            F_.append(q)
            m = V([W[x] for x in q]).mean(0)
            d = math.hypot(m[0] - F[0], m[1] - F[1])
            terre = melange((.20, .125, .07), (.085, .065, .035), min(1, max(0, (k / nr - .55) * 2.4)))       # terre battue, puis feuilles mortes au bord
            if d < 2.3:
                terre = melange((.23, .21, .19), terre, max(0, (d - 1.2) / 1.1))
            if d < 1.0:
                terre = (.045, .038, .033)
            piste = math.exp(-((d - 4.3) / 1.0) ** 2)                                                          # la piste des danseurs, tassée
            terre = melange(terre, (.26, .17, .095), piste * .6)
            cols.append(ton(terre, .16))
    B.faces(W, F_, lambda k: cols[k], "r_sol", [[(W[i][0] / 2.2, W[i][1] / 2.2) for i in f] for f in F_])
    for _ in range(420):                                                                                       # cailloux et brindilles
        a, d = rng.uniform(0, TAU), rng.uniform(2.6, 11.2)
        x, y = C[0] + d * math.cos(a), C[1] + d * math.sin(a)
        if math.hypot(x - Vv[0], y - Vv[1]) < 2.5:
            continue
        if rng.random() < .5:
            B.boule((x, y, S + .02), rng.uniform(.012, .04), ton((.11, .10, .085), .3), n=6, bosse=.3, ech=(1, 1, .5))
        else:
            b = rng.uniform(0, TAU)
            B.tube([(x, y, S + .03), (x + .2 * math.cos(b), y + .2 * math.sin(b), S + .032)], .006, ton(BOIS_S, .4), cotes=4)
    return B


def motif_veve():
    """Motif inventé, à quatre quartiers en miroir : étoile à huit branches, deux cercles, volutes doubles, losanges quadrillés, chapelets de points."""
    L, P = [], []
    arc = lambda cx, cy, r, a0, a1, n=24: [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in np.linspace(a0, a1, n)]
    L.append(arc(0, 0, 2.15, 0, TAU, 160))
    L.append(arc(0, 0, 1.98, 0, TAU, 150))
    L.append(arc(0, 0, .52, 0, TAU, 60))
    e = []
    for k in range(17):
        a, r = TAU * k / 16, .50 if k % 2 == 0 else .2
        e.append((r * math.cos(a), r * math.sin(a)))
    L.append(e)
    for q in range(4):
        a = q * math.pi / 2
        c, s = math.cos(a), math.sin(a)
        rot = lambda pts: [(c * x - s * y, s * x + c * y) for x, y in pts]
        L.append(rot([(.52, 0), (1.66, 0)]))
        for m in (-1, 1):                                        # deux volutes qui s'enroulent de part et d'autre du bras
            sp = []
            for t in np.linspace(0, 1, 56):
                th = math.pi * 1.5 - t * math.pi * 2.6
                r = .34 * (1 - .78 * t)
                sp.append((1.36 + r * math.cos(th), m * (.34 + r * math.sin(th))))
            L.append(rot(sp))
        L.append(rot([(1.66, 0), (1.80, .11), (1.93, 0), (1.80, -.11), (1.66, 0)]))
        P += rot([(2.32, 0), (2.42, .12), (2.42, -.12)])
        b = math.pi / 4
        cb, sb = math.cos(b), math.sin(b)
        rot2 = lambda pts: rot([(cb * x - sb * y, sb * x + cb * y) for x, y in pts])
        L.append(rot2([(.62, 0), (1.05, .26), (1.55, 0), (1.05, -.26), (.62, 0)]))
        for t in (.35, .65):
            L.append(rot2([(.62 + .43 * t, .26 * t), (1.55 - .50 * (1 - t), -.26 * (1 - t))]))
            L.append(rot2([(.62 + .43 * t, -.26 * t), (1.55 - .50 * (1 - t), .26 * (1 - t))]))
        P += rot2([(1.72, 0), (1.85, 0), (.86, .40), (.86, -.40), (1.30, .38), (1.30, -.38)])
        L.append(rot2([(1.62, -.2), (1.86, 0), (1.62, .2)]))
    P += [(.36 * math.cos(a), .36 * math.sin(a)) for a in np.linspace(0, TAU, 9)[:-1] + math.pi / 8]
    return L, P


def veve(jour=False):
    B = M()
    cx, cy, _ = R["veve"]
    L, P = motif_veve()
    r = random.Random(4)
    for l in L:
        pts = []
        for (x0, y0), (x1, y1) in zip(l[:-1], l[1:]):
            n = max(1, int(math.hypot(x1 - x0, y1 - y0) / .045))
            pts += [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n)]
        pts.append(l[-1])
        run = []
        for x, y in pts:
            efface = jour and (math.sin(x * 3.1 + 1) * math.sin(y * 2.3) + math.sin((x + y) * 5.3) * .5 > -.05)
            if efface:
                B.ruban(run, .034 if jour else .045, (.30, .27, .22) if jour else (.80, .77, .68))
                run = []
                continue
            run.append((cx + x + r.gauss(0, .004), cy + y + r.gauss(0, .004), S + .032 + r.uniform(0, .002)))
        B.ruban(run, .034 if jour else .048, (.30, .27, .22) if jour else (.80, .77, .68))
    for x, y in P:
        if not jour or r.random() < .4:
            B.boule((cx + x, cy + y, S + .028), .035, (.30, .27, .22) if jour else (.82, .79, .70), "r_farine", n=8, ech=(1, 1, .35))
    for _ in range(0 if jour else 700):                              # poussière de farine
        a, d = r.uniform(0, TAU), 2.2 * math.sqrt(r.random())
        x, y = cx + d * math.cos(a), cy + d * math.sin(a)
        B.ruban([(x, y, S + .025), (x + .012, y + .008, S + .025)], .008, (.55, .52, .45))
    return B


# ------------------------------------------------------------------ feu
def feu():
    B = M()
    x, y, z = R["feu"]
    for k in range(17):
        a = TAU * k / 17 + rng.uniform(-.1, .1)
        B.boule((x + 1.02 * math.cos(a), y + 1.02 * math.sin(a), z + .07), rng.uniform(.13, .2), ton((.085, .072, .062), .25), "r_mat", n=9, bosse=.22, ech=(1, 1, .72))
    for k in range(11):                                              # bûches en faisceau
        a = TAU * k / 11 + rng.uniform(-.2, .2)
        r0, h = rng.uniform(.62, .86), rng.uniform(.95, 1.35)
        p0 = V((x + r0 * math.cos(a), y + r0 * math.sin(a), z + .06))
        p1 = V((x - .07 * math.cos(a) + rng.uniform(-.05, .05), y - .07 * math.sin(a), z + h))
        P = [p0 + (p1 - p0) * t + V((rng.gauss(0, .012), rng.gauss(0, .012), 0)) for t in np.linspace(0, 1, 7)]
        rr = rng.uniform(.055, .085)
        B.tube(P, [rr * (1 - .25 * t) for t in np.linspace(0, 1, 7)], lambda i, j: melange(ton(ECORCE, .3), (.008, .007, .006), min(1, i / 2.6)), "r_mat", 9, True, .12)
        for _ in range(9):                                           # crevasses qui rougeoient, côté feu
            t = rng.uniform(.18, .72)
            q = p0 + (p1 - p0) * t + V((x, y, (p0 + (p1 - p0) * t)[2])) * 0
            vers = V((x - q[0], y - q[1], 0))
            vers /= np.linalg.norm(vers) + 1e-9
            q = q + vers * rr * .93
            d = (p1 - p0) / np.linalg.norm(p1 - p0)
            B.tube([q, q + d * rng.uniform(.03, .11)], rng.uniform(.008, .016), ton((1., .22, .02), .2), "r_braise", 5)
    for a in (0.3, 1.9, 3.6, 5.1):
        c, s = math.cos(a), math.sin(a)
        B.tube([(x + c * .9, y + s * .9, z + .09), (x + c * .1 - s * .15, y + s * .1 + c * .15, z + .16)], .075, ton(ECORCE, .2), "r_mat", 9, True, .12)
    for _ in range(340):
        a, d = rng.uniform(0, TAU), .72 * math.sqrt(rng.random())
        chaud = max(0, 1 - d / .72)
        allume = rng.random() < .35 + .5 * chaud
        B.boule((x + d * math.cos(a), y + d * math.sin(a), z + .04 + .11 * chaud * rng.random()), rng.uniform(.022, .055),
                melange((.55, .045, .0), (1., .36, .03), chaud * rng.random()) if allume else (.02, .016, .014), "r_braise" if allume else "r_mat", n=6, bosse=.35, ech=(1, 1, .65))
    return B


# ------------------------------------------------------------------ poteau central
def poteau():
    B = M()
    x, y, z = R["poteau"]
    B.tour((x, y, z), [(0, .78), (.05, .8), (.22, .76), (.235, .70), (.24, .02)], lambda i, j: (BLANC if j % 4 else (ROUGE, BLEU, OCRE, VERT)[(j // 4) % 4]) if i < 3 else (.45, .42, .36), "r_mat", 32)
    n, cotes, H = 180, 80, 3.55
    bandes = (ROUGE, ROUGE, ECRU, NOIR, BLEU, BLEU, BLEU, ECRU, NOIR, OCRE)
    rayon = lambda h: .105 - .02 * h / H
    vrille = lambda h: -.9 * math.pi * h + .10 * math.sin(h * 11) + .05 * math.sin(h * 29)      # les rubans s'enroulent, d'une main qui tremble
    milieu = lambda h: .46 < h < H - .36

    def peint(i, j):
        h = i / n * H
        if not milieu(h):
            c = (ROUGE, OCRE, BLEU)[int(h * 9) % 3]
            if abs((j % 10) - 5) + abs((h * 9 % 1) - .5) * 12 < 3.5:
                c = ECRU
        else:
            c = bandes[int((j / cotes * 2 % 1) * 10)]
        use = math.sin(j * .39 + h * 17) * math.sin(h * 7.3 - j * .16) + .5 * math.sin(h * 43 + j * .86)
        if use > 1.05:
            c = melange(c, BOIS, .7)                                     # la peinture écaillée laisse voir le bois
        return ton(c, .09)
    n0 = len(B.v)
    B.tube([(x, y, z + .24 + H * i / n) for i in range(n + 1)], [rayon(H * i / n) for i in range(n + 1)], peint, "r_sat", cotes, False)
    for i in range(n + 1):                                               # les colonnes du maillage suivent la spirale : bords nets
        h = H * i / n
        if milieu(h):
            c_, s_ = math.cos(vrille(h)), math.sin(vrille(h))
            for k in range(n0 + i * cotes, n0 + (i + 1) * cotes):
                vx, vy, vz = B.v[k]
                B.v[k] = (x + c_ * (vx - x) - s_ * (vy - y), y + s_ * (vx - x) + c_ * (vy - y), vz)

    def sur(h, a, e=.0015):
        return (x + (rayon(h) + e) * math.cos(a), y + (rayon(h) + e) * math.sin(a), z + .24 + h)
    h = .5
    while h < H - .4:                                                    # points peints au doigt sur le bleu
        for tour in (0, math.pi):
            for dec in (.0, .035):
                a0 = math.pi * .55 + tour + vrille(h + dec) + (dec * 4)
                r_ = rng.uniform(.011, .016) * (1 if dec == 0 else .6)
                centre = sur(h + dec, a0)
                bord = [sur(h + dec + r_ * math.sin(t), a0 + r_ * math.cos(t) / rayon(h)) for t in np.linspace(0, TAU, 11)[:-1]]
                B.faces([centre] + bord, [(0, 1 + k, 1 + (k + 1) % 10) for k in range(10)], ton(OR, .15), "r_sat")
        h += rng.uniform(.085, .105)
    for h_ in (.46, H - .36):                                            # filets dorés
        anneau_ = [sur(h_, t, .004) for t in np.linspace(0, TAU, 40)]
        B.tube(anneau_, .008, OR, "r_or", 6, False)
    top = z + .24 + H
    B.tour((x, y, top), [(0, .09), (.04, .24), (.09, .25), (.12, .08), (.2, .06), (.3, .09), (.36, .01)], lambda i, j: OR if i < 3 else (ROUGE if i < 5 else OR), "r_sat", 16)
    for k, col in enumerate((ROUGE, BLANC, INDIGO, OCRE, BLANC, VIOLET, ROUGE, BLEU)):            # rubans noués en haut
        a = TAU * k / 8 + .2
        p0 = V((x + .1 * math.cos(a), y + .1 * math.sin(a), top + .02))
        t = V((-math.sin(a), math.cos(a), 0)) * .05
        o = V((math.cos(a), math.sin(a), 0))
        nbr, W = 14, []
        lg = rng.uniform(1.0, 1.9)
        for i in range(nbr + 1):
            u = i / nbr
            q = p0 + o * (.22 * math.sqrt(u) + .25 * u) + V((0, 0, -lg * u))
            W += [q - t, q + t]
        B.faces(W, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(nbr)], ton(col, .1), "r_tissu",
                [[(0, lg * i / nbr), (1, lg * i / nbr), (1, lg * (i + 1) / nbr), (0, lg * (i + 1) / nbr)] for i in range(nbr)])
    return B


# ------------------------------------------------------------------ autel
def bouteille(B, p, k):
    col = [(.015, .10, .03), (.20, .07, .008), (.012, .03, .16), (.35, .36, .33), (.16, .006, .012), (.09, .012, .12)][k % 6]
    e = rng.uniform(.8, 1.25)
    r = rng.uniform(.042, .06)
    forme = [[(0, r), (.2, r), (.245, r * .45), (.31, .016), (.325, .019)], [(0, r * .7), (.02, r * 1.35), (.12, r * 1.4), (.19, r * .5), (.26, .017), (.27, .02)], [(0, r * .8), (.24, r * .8), (.27, r * .4), (.29, r * .42)]][k % 3]
    B.tour(p, [(z * e, rr) for z, rr in forme], col, "r_luisant", 14)
    B.tour((p[0], p[1], p[2] + forme[-1][0] * e), [(0, .02), (.03, .018)], (.3, .2, .08) if k % 2 else ROUGE, "r_sat", 8)
    if k % 4 == 1:                                                     # nœud de ruban au goulot
        B.tour((p[0], p[1], p[2] + forme[-2][0] * e - .015), [(0, .026), (.022, .026)], (BLANC, ROUGE, OCRE)[k % 3], "r_sat", 10)


def fleurs(B, p, col, n=26, r=.16):
    B.tour(p, [(0, .05), (.02, .085), (.16, .06), (.2, .075)], (.10, .16, .28), "r_luisant", 12)
    for _ in range(n):
        a, d, h = rng.uniform(0, TAU), r * math.sqrt(rng.random()), rng.uniform(.3, .5)
        t = V((p[0] + d * math.cos(a), p[1] + d * math.sin(a) * .6, p[2] + h - d * .5))
        B.tube([V(p) + (0, 0, .18), t], .004, (.02, .07, .015), cotes=4)
        c = ton(col, .15)
        B.boule(t, .024, melange(c, OCRE, .5), n=6, ech=(1, 1, .6))
        for k in range(6):
            b = TAU * k / 6 + a
            B.boule(t + V((.034 * math.cos(b), .034 * math.sin(b), -.006)), .026, c, "r_sat", n=6, ech=(1, 1, .4))
        if rng.random() < .5:
            b = rng.uniform(0, TAU)
            B.boule(t + V((.05 * math.cos(b), .05 * math.sin(b), -.07)), .045, ton((.02, .09, .02), .3), n=6, ech=(1.3, .6, .25))


def banniere(B, x, y, z, cap, fond, motif, k):
    """Bannière à paillettes sur hampe : losanges, bordure et étoile centrale ; motif inventé."""
    c, s = math.cos(cap), math.sin(cap)
    B.tube([(x, y, z), (x, y, z + 2.85)], .022, BOIS_S, "r_bois", 8)
    B.boule((x, y, z + 2.9), .05, OR, "r_or", n=10)
    a, b = (x - .42 * c, y - .42 * s, z + 2.72), (x + .42 * c, y + .42 * s, z + 2.72)
    B.tube([a, b], .016, BOIS_S, "r_bois", 6)
    f = B.voile(a, b, 1.3, lambda i, k_: ton(fond, .12), "r_paillettes", 42, 52, .012, 2)
    arc = lambda cx, cy, r, a0=0., a1=TAU: [(cx + r * math.cos(t), cy + r * math.sin(t)) for t in np.linspace(a0, a1, 90)]
    cadre = lambda m: [(-.42 + m, m), (.42 - m, m), (.42 - m, 1.3 - m), (-.42 + m, 1.3 - m), (-.42 + m, m)]
    broder = lambda pts, c, **q: B.sequins(f, pts, c, .84, 1.3, **q)
    broder(cadre(.035), ARGENT), broder(cadre(.06), motif), broder(cadre(.082), OR)
    br = 8 if k == 0 else 6
    etoile = [((.27 if i % 2 == 0 else .11) * math.cos(TAU * i / (2 * br) - math.pi / 2), .62 + (.27 if i % 2 == 0 else .11) * math.sin(TAU * i / (2 * br) - math.pi / 2)) for i in range(2 * br + 1)]
    broder(etoile, OR), broder([(x_ * .72, .62 + (y_ - .62) * .72) for x_, y_ in etoile], ARGENT)
    broder(arc(0, .62, .075), ARGENT), broder(arc(0, .62, .04), OR), broder(arc(0, .62, .31), motif), broder(arc(0, .62, .335), ARGENT)
    for sx in (-1, 1):
        for y0, sy in ((.17, 1), (1.13, -1)):                          # volutes aux quatre coins
            broder([(sx * (.25 + .11 * (1 - q) * math.cos(q * 9)), y0 + sy * .11 * (1 - q) * math.sin(q * 9)) for q in np.linspace(0, .85, 60)], OR)
    for y_ in (.14, 1.18):
        broder([(x_, y_ + .028 * math.sin(x_ * 45)) for x_ in np.linspace(-.17, .17, 60)], ARGENT)
    for i in range(17):                                               # franges
        t = V(a) + (V(b) - V(a)) * (i + .5) / 17 - (0, 0, 1.3)
        B.tube([t, t - (0, 0, .14)], .006, OR, "r_or", 4)


def autel():
    B = M()
    x, y, z = R["autel"]
    H = .9
    for i in (-1, 1):
        for j in (-1, 1):
            B.boite((x + i * 1.22, y + j * .36, z + H / 2), (.09, .09, H), BOIS_S, "r_bois")
    B.boite((x, y, z + H), (2.7, .9, .045), BOIS, "r_bois")
    # nappe blanche qui tombe devant et sur les côtés, chemin indigo à liseré d'or
    B.faces([(x - 1.37, y - .46, z + H + .025), (x + 1.37, y - .46, z + H + .025), (x + 1.37, y + .46, z + H + .025), (x - 1.37, y + .46, z + H + .025)], [(0, 1, 2, 3)], BLANC, "r_mat")
    dentelle = lambda i, k: (.62, .60, .54) if k < 10 else (BLANC if (i % 2) else (.30, .29, .27))
    B.voile((x - 1.37, y - .462, z + H + .025), (x + 1.37, y - .462, z + H + .025), .72, dentelle, "r_nappe", 60, 12, .022, 13)
    for sx in (-1.372, 1.372):
        B.voile((x + sx, y - .46, z + H + .025), (x + sx, y + .46, z + H + .025), .7, dentelle, "r_nappe", 20, 12, .02, 4)
    f = B.voile((x - .42, y - .49, z + H + .032), (x + .42, y - .49, z + H + .032), .84, INDIGO, "r_nappe", 24, 24, .006, 2)
    broder = lambda pts, c: B.sequins(f, pts, c, .84, .84, pas=.015, r=.0075, faces=(-1,))
    arc = lambda r_: [(r_ * math.cos(t), .43 + r_ * math.sin(t)) for t in np.linspace(0, TAU, 80)]
    for m_, c_ in ((.03, OR), (.055, ARGENT)):
        broder([(-.42 + m_, .0), (-.42 + m_, .84 - m_), (.42 - m_, .84 - m_), (.42 - m_, 0)], c_)
    broder(arc(.22), OR), broder(arc(.245), ARGENT), broder(arc(.045), ARGENT)
    broder([((.19 if i % 2 == 0 else .07) * math.cos(TAU * i / 12), .43 + (.19 if i % 2 == 0 else .07) * math.sin(TAU * i / 12)) for i in range(13)], OR)
    broder([(u, .74 + .02 * math.sin(u * 55)) for u in np.linspace(-.33, .33, 90)], OR)
    # gradin
    for i in (-1.15, 0, 1.15):
        B.boite((x + i, y + .28, z + H + .18), (.08, .2, .33), BOIS_S, "r_bois")
    B.boite((x, y + .28, z + H + .36), (2.5, .34, .035), BOIS, "r_bois")
    B.voile((x - 1.25, y + .108, z + H + .378), (x + 1.25, y + .108, z + H + .378), .17, lambda i, k: ROUGE if k < 2 else (ROUGE if i % 2 == 0 else OR), "r_nappe", 40, 3, .008, 10)
    # dais : poteaux, traverse et grand voile indigo étoilé
    for i in (-1.5, 1.5):
        B.tube([(x + i, y + .62, z), (x + i, y + .62, z + 2.75)], .045, BOIS_S, "r_bois", 8)
    B.tube([(x - 1.62, y + .62, z + 2.66), (x + 1.62, y + .62, z + 2.66)], .035, BOIS_S, "r_bois", 8)
    f = B.voile((x - 1.5, y + .6, z + 2.64), (x + 1.5, y + .6, z + 2.64), 2.2, lambda i, k: ton(INDIGO, .1), "r_nappe", 120, 60, .035, 5)
    broder = lambda pts, c, **q: B.sequins(f, pts, c, 3.0, 2.2, faces=(-1,), **{**dict(pas=.024, r=.012), **q})
    arc = lambda cx, cy, r, a0=0., a1=TAU: [(cx + r * math.cos(t), cy + r * math.sin(t)) for t in np.linspace(a0, a1, 160)]
    cy = .68
    broder(arc(0, cy, .46), OR), broder(arc(0, cy, .50), ARGENT), broder(arc(0, cy, .11), OR), broder(arc(0, cy, .055), ARGENT)
    et = [((.40 if i % 4 == 0 else .27 if i % 2 == 0 else .12) * math.cos(TAU * i / 16), cy + (.40 if i % 4 == 0 else .27 if i % 2 == 0 else .12) * math.sin(TAU * i / 16)) for i in range(17)]
    broder(et, OR), broder([(u * .75, cy + (v - cy) * .75) for u, v in et], ARGENT)
    broder([(-1.45, .07), (1.45, .07)], OR), broder([(u, .13 + .03 * math.sin(u * 22)) for u in np.linspace(-1.45, 1.45, 300)], ARGENT)
    r2 = random.Random(8)
    for _ in range(46):
        u, v, t = r2.uniform(-1.38, 1.38), r2.uniform(.2, 1.3), r2.uniform(.018, .045)
        if math.hypot(u, v - cy) < .58:
            continue
        broder([(u - t, v), (u + t, v)], ARGENT, pas=.012, r=.0065), broder([(u, v - t), (u, v + t)], ARGENT, pas=.012, r=.0065)
    for i in range(7):                                                  # pans blancs noués à la traverse
        u = x - 1.6 + i * .533
        if i in (0, 6):
            B.voile((u - .16, y + .58, z + 2.68), (u + .16, y + .58, z + 2.68), 2.3, BLANC, "r_tissu", 6, 16, .05, 2)
    banniere(B, x - 2.05, y + .1, z, .28, ROUGE, BLEU, 0)
    banniere(B, x + 2.05, y + .1, z, -.28, BLEU, ROUGE, 1)
    # offrandes
    ht = z + H + .03
    for k, (u, v) in enumerate(((-1.12, .02), (-.98, -.12), (-.82, .08), (-.62, -.02), (.66, .05), (.80, -.14), (.98, .02), (1.15, -.1))):
        bouteille(B, (x + u, y + v, ht), k)
    for k, u in enumerate((-1.05, -.7, -.42, .35, .68, 1.02)):
        bouteille(B, (x + u, y + .3 + rng.uniform(-.04, .04), z + H + .38), k + 3)
    fleurs(B, (x - .14, y + .26, z + H + .38), (.78, .76, .68), 36, .22)
    fleurs(B, (x + .14, y + .26, z + H + .38), (.85, .35, .012), 22, .16)
    fleurs(B, (x - 1.22, y + .28, z + H + .38), (.85, .35, .012), 20, .14)
    fleurs(B, (x + 1.24, y + .28, z + H + .38), (.78, .76, .68), 20, .14)
    for cx_, n in ((-.34, 11), (.40, 12)):                                # coupes de fruits
        B.tour((x + cx_, y - .08, ht), [(0, .07), (.02, .05), (.05, .09), (.11, .21), (.12, .215)], (.09, .038, .012), "r_sat", 20)
        for k in range(n):
            a, d = rng.uniform(0, TAU), .14 * math.sqrt(rng.random())
            q = (x + cx_ + d * math.cos(a), y - .08 + d * math.sin(a), ht + .13 + .07 * (1 - d / .14) * rng.random() + .02)
            if k % 4 == 3:
                arc = [V(q) + (.09 * math.cos(t) * math.cos(a), .09 * math.cos(t) * math.sin(a), .05 * math.sin(t)) for t in np.linspace(.2, 2.6, 7)]
                B.tube(arc, [.008, .019, .022, .022, .021, .017, .006], (.75, .50, .025), "r_sat", 8)
            else:
                c = [(.80, .25, .008), (.40, .02, .012), (.30, .36, .03), (.80, .25, .008)][k % 4]
                B.boule(q, rng.uniform(.042, .056), ton(c, .1), "r_sat", n=12)
    B.tour((x + .06, y - .24, ht), [(0, .08), (.015, .06), (.07, .14), (.075, .145)], (.62, .63, .60), "r_luisant", 20)          # bassine d'eau claire
    B.tour((x + .06, y - .24, ht + .06), [(0, .13), (.002, .001)], (.02, .05, .07), "r_luisant", 20)
    for u, h in ((-1.28, .34), (1.3, .4), (-.52, .26), (.55, .3)):        # grands cierges coulés
        p = (x + u, y - .3, ht)
        B.tour(p, [(0, .07), (.015, .055), (.03, .032), (h, .027), (h + .01, .012)], (.62, .52, .33), "r_cire", 12, .08)
        for _ in range(6):
            a = rng.uniform(0, TAU)
            B.tube([(p[0] + .027 * math.cos(a), p[1] + .027 * math.sin(a), ht + h), (p[0] + .033 * math.cos(a), p[1] + .033 * math.sin(a), ht + h - rng.uniform(.05, .2))], [.007, .009], (.66, .56, .36), "r_cire", 6)
    # nattes et paniers au pied
    for u, c in ((-1.05, OCRE), (1.05, ECRU)):
        B.tour((x + u, y - .62, z), [(0, .16), (.14, .23), (.2, .22)], ton(c, .2), "r_mat", 18, .04)
        for _ in range(14):
            a, d = rng.uniform(0, TAU), .17 * math.sqrt(rng.random())
            B.boule((x + u + d * math.cos(a), y - .62 + d * math.sin(a), z + .22), .05, ton((.55, .30, .02) if u < 0 else (.30, .12, .03), .25), "r_sat", n=8)
    return B


# ------------------------------------------------------------------ tambours, bancs
def tambours():
    B = M()
    tailles = ((.215, .97, (.19, .075, .025)), (.18, .985, (.26, .13, .035)), (.155, .995, (.12, .045, .02)))
    for t, (r, h, bois) in zip(R["tambourinaires"], tailles):
        x, y, z = t["p"]
        c = math.radians(t["cap"])
        x, y = x + .37 * math.cos(c), y + .37 * math.sin(c)

        def douves(i, j, bois=bois):
            c_ = bois if j % 2 else melange(bois, BOIS_S, .3)
            if i in (9, 10):
                c_ = (ROUGE, BLEU, VERT)[j % 3] if (j + i) % 2 else BLANC
            return c_
        prof = [(0, r * .52), (.02, r * .56), (.12, r * .50), (.25, r * .55), (.37, r * .66), (.49, r * .80), (.60, r * .93), (.70, r * 1.02), (h - .2, r * 1.06), (h - .15, r * 1.075), (h - .12, r * 1.08), (h - .05, r * 1.03), (h - .012, r)]
        B.tour((x, y, z), prof, douves, "r_bois", 24)
        B.tour((x, y, z + h - .016), [(0, r * 1.05), (.012, r * 1.07), (.02, r * 1.0), (.021, .002)], (.56, .42, .22), "r_peau", 30)
        B.tour((x, y, z + h - .01), [(0, r * 1.1), (.016, r * 1.1)], (.05, .03, .015), "r_mat", 30)
        for k in range(9):                                              # chevilles et cordage en zigzag
            a, a2 = TAU * k / 9, TAU * (k + .5) / 9
            q = lambda an, hh, rr: (x + rr * math.cos(an), y + rr * math.sin(an), z + hh)
            B.tube([q(a, h, r * 1.11), q(a2, h - .30, r * 1.07), q(a + TAU / 9, h, r * 1.11)], .006, (.42, .32, .17), "r_mat", 5, False)
            B.tube([q(a2, h - .29, r * .98), q(a2, h - .31, r * 1.25)], .016, BOIS_S, "r_bois", 6)
    return B


def bancs():
    B = M()
    for x, y, z, cap in R["bancs"]:
        c, s = math.cos(math.radians(cap)), math.sin(math.radians(cap))
        B.tube([(x - c * 1.2, y - s * 1.2, z + .40), (x + c * 1.2, y + s * 1.2, z + .40)], .17, ton((.085, .06, .04), .2), "r_bois", 14, True, .07)
        for u in (-.8, .8):
            B.tour((x + c * u, y + s * u, z), [(0, .17), (.27, .14)], ECORCE, "r_bois", 12, .1)
        if cap > 90:
            B.tour((x + c * .5, y + s * .5, z + .57), [(0, .08), (.1, .15), (.16, .11), (.2, .045), (.25, .05)], (.30, .09, .03), "r_sat", 16)      # cruche oubliée
    return B


# ------------------------------------------------------------------ guirlandes, ponton
def mousse(B, p, lg, r):
    """Une touffe de mousse espagnole : mèches grises qui pendent et se tortillent."""
    for _ in range(r.randint(9, 15)):
        x, y, z = p[0] + r.uniform(-.13, .13), p[1] + r.uniform(-.13, .13), p[2] + r.uniform(-.05, .03)
        l, ph, a = lg * r.uniform(.35, 1.), r.uniform(0, 6), r.uniform(0, 3.14)
        col = tuple(c * r.uniform(.75, 1.2) for c in (.17, .19, .14))
        W = []
        for i in range(8):
            t = i / 7
            o = V((x + .035 * math.sin(ph + t * 9) * t, y + .035 * math.cos(ph * 1.7 + t * 7) * t, z - l * t))
            e = V((math.cos(a), math.sin(a), 0)) * (.017 * (1 - .8 * t) + .002) * (1 + .6 * math.sin(ph + i * 2.6))
            W += [o - e, o + e]
        B.faces(W, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(7)], col, "r_tissu", [[(0, l * i / 7), (1, l * i / 7), (1, l * (i + 1) / 7), (0, l * (i + 1) / 7)] for i in range(7)])


def guirlandes():
    B = M()
    r = random.Random(41)
    linges = (BLANC, BLANC, (.62, .58, .48), (.50, .50, .48), ECRU, (.66, .64, .60))
    for c in R["cordes"]:
        P = V(c)
        B.tube(P, .016, (.10, .075, .04), "r_bois", 6, False, .15)
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        point = lambda t: V([np.interp(t, L, P[:, i]) for i in range(3)])
        t = r.uniform(.5, 2.)
        while t < L[-1] - 1.0:                                        # linges par petits groupes, de longueurs très inégales
            for _ in range(r.choice((1, 1, 2, 3))):
                l = r.uniform(.14, .42)
                if t + l > L[-1] - .3:
                    break
                a, b = point(t), point(t + l)
                h = r.uniform(.8, 1.7) if r.random() < .75 else r.uniform(2.0, 2.9)
                h = min(h, max(.5, min(a[2], b[2]) - 2.5))
                col = r.choice(linges)
                B.voile(a, b, h, lambda i, q, col=col: tuple(v * (1 - .018 * q) * r.uniform(.94, 1.04) for v in col), "r_tissu", 6, 18, .045, 1, loques=.14)
                t += l + r.uniform(.02, .2)
            t += r.uniform(.8, 2.4)
        t = r.uniform(.3, 1.)
        while t < L[-1] - .3:                                         # bouteilles bleues et mousse
            q = point(t)
            if r.random() < .5:
                fil = r.uniform(.2, .9)
                B.tube([q, q - (0, 0, fil)], .003, (.09, .07, .04), "r_mat", 3, False)
                e, bleu = r.uniform(.8, 1.15), r.choice(((.008, .05, .45), (.01, .09, .55), (.004, .03, .28)))
                B.tour((q[0], q[1], q[2] - fil - .30 * e), [(0, .046 * e), (.015 * e, .055 * e), (.17 * e, .055 * e), (.22 * e, .022 * e), (.29 * e, .018 * e), (.30 * e, .022 * e)], bleu, "r_luisant", 14)
            else:
                mousse(B, q, r.uniform(.4, 1.1), r)
            t += r.uniform(.35, .9)
    for x, y, z, _ in R["lanternes"]:
        c = min(R["cordes"], key=lambda c: min((q[0] - x) ** 2 + (q[1] - y) ** 2 for q in c))
        q = min(c, key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2)
        B.tube([(x, y, z + .2), (x, y, q[2])], .006, (.05, .035, .02), "r_mat", 4, False)
    F = R["feu"]
    for gx, gy, ge, _ in R["geants"]:                                  # la mousse pend des grands cyprès, côté clairière
        vx, vy = F[0] - gx, F[1] - gy
        n_ = math.hypot(vx, vy)
        vx, vy = vx / n_, vy / n_
        for _ in range(44):
            av, cote = r.uniform(.4, 5.5), r.uniform(-3.2, 3.2)
            mousse(B, (gx + vx * av - vy * cote, gy + vy * av + vx * cote, r.uniform(4.6, 11.5)), r.uniform(.6, 1.9), r)
    return B


def racines():
    """Racines et genoux de cyprès qui sortent de la berge."""
    B = M()
    r = random.Random(23)
    C = R["centre"]
    bois = lambda i, j: tuple(v * r.uniform(.75, 1.25) for v in ((.095, .068, .045) if i > 1 else (.06, .05, .03)))
    for _ in range(64):
        a = r.uniform(0, TAU)
        if 250 < math.degrees(a) < 290:
            continue
        d0, d1 = r.uniform(10.2, 12.2), r.uniform(13.2, 15.8)
        P, ph = [], r.uniform(0, 6)
        for i in range(14):
            t = i / 13
            d, b = d0 + (d1 - d0) * t, a + .07 * math.sin(ph + t * 6) * t
            P.append((C[0] + d * math.cos(b), C[1] + d * math.sin(b), S - .05 + .13 * math.sin(math.pi * t * 2.3 + ph) * (1 - t) - (S + .25) * max(0, t - .35) / .65))
        ep = r.uniform(.05, .13)
        B.tube(P, [ep * (1 - .6 * i / 13) for i in range(14)], bois, "r_bois", 9, True, .18)
    for _ in range(120):
        a = r.uniform(0, TAU)
        if 252 < math.degrees(a) < 288:
            continue
        d = r.uniform(11.4, 17.5)
        x, y = C[0] + d * math.cos(a), C[1] + d * math.sin(a)
        z = S - .08 if d < 11.8 else -.25
        h, e = r.uniform(.25, .95), r.uniform(.05, .13)
        B.tour((x, y, z), [(0, e * 1.7), (h * .25, e * 1.15), (h * .55, e * .8), (h * .85, e * .55), (h, e * .2)], bois, "r_bois", 9, .22)
    return B


def ponton():
    B = M()
    x, y = R["accostage"]
    y0 = y - 2.2
    k = 0
    for t in np.arange(0, 4.6, .19):
        z = max(.22, .22 + (S - .22) * max(0, (t - 2.4) / 2.2)) + rng.uniform(-.008, .008)
        B.boite((x + rng.uniform(-.03, .03), y0 + t, z), (1.5 + rng.uniform(-.1, .1), .17, .045), ton((.11, .085, .06), .25), "r_bois", rng.uniform(-.03, .03))
        k += 1
    for u in (-.72, .72):
        for t, h in ((.0, 1.25), (1.5, .55), (2.9, .9)):
            B.tube([(x + u, y0 + t, -1.3), (x + u * 1.02, y0 + t, .22 + h)], [.085, .065], ton(ECORCE, .25), "r_bois", 9, True, .1)
        B.tube([(x + u, y0, 1.22), (x + u, y0 + 1.5, .66), (x + u, y0 + 2.9, 1.02)], .012, (.25, .19, .10), "r_mat", 5, False)
    return B


# ------------------------------------------------------------------ petits objets répétés
def bougie():
    B = M()
    B.tour((0, 0, 0), [(0, .055), (.008, .062), (.012, .04), (.02, .03), (.13, .027), (.142, .029), (.146, .014), (.14, .002)], lambda i, j: (.56, .43, .24), "r_cire", 10, .07)
    for k in range(4):
        a = TAU * k / 4 + .5
        B.tube([(.027 * math.cos(a), .027 * math.sin(a), .14), (.032 * math.cos(a), .032 * math.sin(a), .14 - (.03, .08, .05, .11)[k])], [.006, .008], (.74, .64, .44), "r_cire", 5)
    B.tube([(0, 0, .14), (0, 0, .162)], .0022, (.01, .008, .006), "r_mat", 4)
    W = [(0, 0, .011)] + [((d := .062 + .045 * max(0, math.sin(3 * a + 1)) * math.sin(5 * a) ** 2 + .012 * math.sin(2 * a)) * math.cos(a), d * math.sin(a), .004) for a in np.linspace(0, TAU, 25)[:-1]]
    B.faces(W, [(0, 1 + i, 1 + (i + 1) % 24) for i in range(24)], (.68, .58, .38), "r_cire")                # la flaque de cire
    return B


def flamme():
    B = M()
    prof = [(0, .002), (.009, .0095), (.023, .0128), (.042, .009), (.064, .0044), (.096, .0004)]
    B.tour((0, 0, .158), prof, lambda i, j: (.8, .10, .0) if i == 0 else (1., .36, .05) if i < 3 else (1., .12, .0), "r_flamme_bougie", 8)
    return B


def radeau():
    B = M()
    for k in range(7):
        v = -.27 + k * .09
        l = rng.uniform(.30, .42)
        B.tube([(-l, v, .02), (l, v + rng.uniform(-.02, .02), .02)], rng.uniform(.035, .048), ton((.09, .06, .035), .3), "r_bois", 7, True, .12)
    for u in (-.2, .2):
        B.tube([(u, -.31, .06), (u, .31, .06)], .012, (.30, .23, .11), "r_mat", 5)
    B.tour((0, 0, .05), [(0, .28), (.012, .27), (.013, .002)], (.025, .09, .02), "r_sat", 18, .12)          # feuille
    for _ in range(46):
        a, d = rng.uniform(0, TAU), rng.uniform(.12, .31)
        B.boule((d * math.cos(a), d * math.sin(a), .075), rng.uniform(.016, .032), ton(rng.choice([BLANC, BLANC, (.85, .32, .012), (.55, .03, .06)]), .15), "r_sat", n=6, ech=(1, 1, .45))
    return B


def lanterne(k):
    """Lanterne tempête en fer : petite flamme dans sa cage."""
    B = M()
    fer, e = (.028, .018, .012), (1., 1.15, .85)[k]
    B.tour((0, 0, -.17), [(0, .02), (.012, .085), (.045, .08), (.05, .03)], fer, "r_mat", 12)
    for j in range(5):
        a = TAU * j / 5 + .3
        B.tube([(rr * e * math.cos(a), rr * e * math.sin(a), z) for z, rr in ((-.125, .07), (-.05, .088), (.03, .086), (.10, .06))], .0055, fer, "r_mat", 4, False)
    B.tour((0, 0, .095), [(0, .075 * e), (.012, .095 * e), (.06, .035), (.085, .03), (.09, .004)], fer, "r_mat", 12)
    B.tube([(.06 * math.cos(t), 0, .17 + .05 * math.sin(t)) for t in np.linspace(0, math.pi, 10)], .004, fer, "r_mat", 4, False)
    B.tube([(0, 0, -.125), (0, 0, -.075)], .011, (.6, .5, .3), "r_cire", 8)
    B.tour((0, 0, -.072), [(0, .002), (.014, .016), (.034, .019), (.06, .012), (.10, .001)], lambda i, j: (1., .56, .16) if i < 3 else (1., .30, .04), "r_flamme_bougie", 8)
    return B


def etincelle():
    B = M()
    B.boule((0, 0, 0), .01, (1., .42, .06), "r_etincelle", n=6, ech=(.7, .7, 2.2))
    return B


def carte():
    B = M()
    W, F, U = [], [], []
    for k in range(9):
        for i in range(5):
            W.append((i / 4 - .5, 0, k / 8))
    for k in range(8):
        for i in range(4):
            q = k * 5 + i
            F.append((q, q + 1, q + 6, q + 5))
            U.append([(i / 4, k / 8), ((i + 1) / 4, k / 8), ((i + 1) / 4, (k + 1) / 8), (i / 4, (k + 1) / 8)])
    B.faces(W, F, (1, 1, 1), "r_flamme", U)
    return B


# ------------------------------------------------------------------ habits
def anneau(B, z, rx, ry, col, mat, ep=.03, h=.09, n=40, bosse=.04, penche=0.):
    B.tube([((rx) * math.cos(TAU * i / n), (ry) * math.sin(TAU * i / n), z + penche * math.sin(TAU * i / n) + .006 * math.sin(i * 2.7)) for i in range(n + 1)], ep, col, mat, 9, False, bosse)


def jupe(k):
    """Grande jupe à plis et volant, ceinture nouée ; pieds à z = 0."""
    ceinture, bordure = [(ROUGE, ROUGE), (INDIGO, BLANC), (OCRE, ROUGE), (INDIGO, OR)][k]
    B = M()
    n, nz = 72, 16
    W = []
    ph = k * 1.3
    for q in range(nz + 1):
        t = q / nz
        z = 1.035 - .945 * t
        for i in range(n):
            a = TAU * i / n
            r = .142 + .36 * t ** .72 + (.010 + .065 * t ** 1.3) * math.sin(11 * a + ph + 1.3 * math.sin(3 * a)) + .012 * t * math.sin(23 * a)
            ry = r * (.86 + .14 * t)
            W.append((r * 1.06 * math.cos(a), ry * math.sin(a) + .012, z + (.02 * math.sin(5 * a + ph) if q == nz else 0)))
    F, U, cols = [], [], []
    for q in range(nz):
        for i in range(n):
            j = (i + 1) % n
            F.append((q * n + i, (q + 1) * n + i, (q + 1) * n + j, q * n + j))
            U.append([(i / n, q / nz), (i / n, (q + 1) / nz), ((i + 1) / n, (q + 1) / nz), ((i + 1) / n, q / nz)])
            cols.append(bordure if (q == nz - 3 and k != 0) or (k == 3 and q == nz - 1) else BLANC if q != 12 or k != 0 else (.60, .56, .48))
    B.faces(W, F, lambda q: cols[q], "r_jupe", U)
    anneau(B, 1.035, .146, .124, ceinture, "r_sat", .019, bosse=.02)
    return B


def foulard(k):
    """Foulard de tête noué (tignon) : origine au centre du crâne, face vers -y."""
    col, liser = [(BLANC, BLANC), (BLANC, ECRU), (ROUGE, OCRE), (BLANC, INDIGO)][k]
    B = M()
    prof = [(-.005, .104), (.03, .112), (.07, .114), (.11, .102), (.14, .074), (.155, .03), (.157, .002)] if k != 3 else [(-.005, .106), (.035, .116), (.09, .124), (.15, .125), (.19, .10), (.212, .05), (.215, .002)]
    n = 36
    W = []
    for q, (z, r) in enumerate(prof):
        for i in range(n):
            a = TAU * i / n
            pli = 1 + .035 * math.sin(7 * a + q * 2.1) + .02 * math.sin(13 * a - q)
            front = .030 * max(0, -math.sin(a)) * (1 if q == 0 else 0)          # le bord remonte sur le front
            W.append((r * pli * math.cos(a), r * pli * 1.08 * math.sin(a) + .006 + .022 * max(0, z), z + front - (.028 * max(0, math.sin(a)) if q == 0 else 0)))
    F, cols = [], []
    for q in range(len(prof) - 1):
        for i in range(n):
            j = (i + 1) % n
            F.append((q * n + i, q * n + j, (q + 1) * n + j, (q + 1) * n + i))
            cols.append(liser if q == 1 else col)
    B.faces(W, F, lambda q: cols[q], "r_sat")
    zc = prof[3][0]
    B.boule((0, -.085, zc + .03), .032, liser, "r_sat", n=10, bosse=.2)
    for s in (-1, 1):
        B.tube([(0, -.09, zc + .03), (s * .045, -.092, zc + .042), (s * .08, -.065, zc + .03)], [.022, .014, .002], col, "r_sat", 8)
    return B


def ceinture(k):
    col = [ROUGE, INDIGO, OCRE][k]
    B = M()
    anneau(B, 1.02, .162, .128, col, "r_sat", .028, bosse=.02)
    B.voile((-.17, -.01, 1.0), (-.17, .09, 1.0), .46, col, "r_sat", 3, 6, .01, 1)
    B.voile((-.175, -.055, 1.0), (-.175, .02, 1.0), .34, col, "r_sat", 3, 5, .01, 1)
    return B


def asson():
    """Hochet rituel : calebasse dans sa résille de perles, manche et clochette. Origine dans la main."""
    B = M()
    B.tube([(0, 0, -.07), (0, 0, .09)], .016, BOIS_S, "r_bois", 8)
    B.boule((0, 0, .155), .07, (.42, .24, .05), "r_sat", n=20)
    for k in range(10):
        for i in range(9):
            a, b = TAU * (k + .5 * (i % 2)) / 10, .35 + i * .31
            B.boule((.074 * math.sin(b) * math.cos(a), .074 * math.sin(b) * math.sin(a), .155 - .074 * math.cos(b)), .0085, (BLANC, ROUGE, BLEU, OCRE)[(k + i) % 4], "r_luisant", n=6)
    B.tour((0, .0, -.13), [(0, .026), (.02, .024), (.045, .012), (.055, .004)], OR, "r_or", 12)
    return B


MODULES = dict(rite_sol=sol, rite_veve=veve, rite_veve_jour=lambda: veve(True), rite_feu=feu, rite_poteau=poteau, rite_autel=autel, rite_tambours=tambours, rite_bancs=bancs,
               rite_guirlandes=guirlandes, rite_racines=racines, rite_ponton=ponton, rite_bougie=bougie, rite_flamme=flamme, rite_radeau=radeau, rite_etincelle=etincelle, rite_carte=carte, rite_asson=asson,
               **{f"rite_lanterne{k}": (lambda k=k: lanterne(k)) for k in range(3)}, **{f"rite_jupe{k}": (lambda k=k: jupe(k)) for k in range(4)},
               **{f"rite_foulard{k}": (lambda k=k: foulard(k)) for k in range(4)}, **{f"rite_ceinture{k}": (lambda k=k: ceinture(k)) for k in range(3)})


def exporte(ob):
    sc = bpy.context.scene
    m = ob.modifiers.new("t", "TRIANGULATE")
    for o in sc.collection.objects:
        o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=str(SORTIE / f"{ob.name}.fbx"), use_selection=True, object_types={"MESH"}, use_mesh_modifiers=True, mesh_smooth_type="OFF", use_tspace=False, colors_type="LINEAR",
                             axis_forward="-Z", axis_up="Y", global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", bake_space_transform=False, add_leaf_bones=False, bake_anim=False, path_mode="AUTO")
    ob.modifiers.remove(m)


def apercu(objs):
    """Brouillon Cycles (processeur) : le décor seul, de nuit."""
    sc = bpy.context.scene
    par = {o.name: o for o in objs}

    def mat(nom, emis=0., rug=.8, metal=0.):
        m = bpy.data.materials.get("UE_" + nom)
        if not m:
            return
        m.use_nodes = True
        T = m.node_tree.nodes
        b = T["Principled BSDF"]
        a = T.new("ShaderNodeAttribute")
        a.attribute_name = "Col"
        g = T.new("ShaderNodeGamma")
        g.inputs["Gamma"].default_value = 2.
        m.node_tree.links.new(a.outputs["Color"], g.inputs["Color"])
        m.node_tree.links.new(g.outputs["Color"], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rug, metal
        if emis:
            m.node_tree.links.new(g.outputs["Color"], b.inputs["Emission Color"])
            b.inputs["Emission Strength"].default_value = emis
    for n in ("r_mat", "r_farine", "r_sol", "r_tissu", "r_nappe", "r_jupe", "r_cire", "r_bois", "r_peau"):
        mat(n)
    mat("r_sat", rug=.45), mat("r_luisant", rug=.1), mat("r_or", rug=.3, metal=1.), mat("r_paillettes", rug=.22, metal=.8)
    mat("r_braise", 8.), mat("r_flamme_bougie", 30.), mat("r_lanterne", 5.), mat("r_etincelle", 30.), mat("r_flamme", 3.)

    def copie(nom, pos, rz=0., e=1.):
        o = bpy.data.objects.new(nom + "_c", par[nom].data)
        sc.collection.objects.link(o)
        o.location, o.rotation_euler.z, o.scale = pos, rz, (e, e, e)
    for b in R["bougies"]:
        copie("rite_bougie", b[:3], 0, b[3]), copie("rite_flamme", b[:3], 0, b[3])
    for x, y, z, c in R["radeaux"]:
        copie("rite_radeau", (x, y, z), math.radians(c))
    for x, y, z, k in R["lanternes"]:
        copie(f"rite_lanterne{int(k)}", (x, y, z))
    for k, d in enumerate(R["danseurs"]):
        a = math.radians(d["angle"])
        p = (R["feu"][0] + d["rayon"] * math.cos(a), R["feu"][1] + d["rayon"] * math.sin(a), S)
        if "Female" in d["nom"]:
            copie(f"rite_jupe{k % 3}", p)
            copie(f"rite_foulard{k % 2}", (p[0], p[1], S + 1.62))
    for n in ("rite_bougie", "rite_flamme", "rite_radeau", "rite_etincelle", "rite_carte", "rite_asson", "rite_veve_jour", *[f"rite_lanterne{k}" for k in range(3)],
              *[f"rite_jupe{k}" for k in range(4)], *[f"rite_foulard{k}" for k in range(4)], *[f"rite_ceinture{k}" for k in range(3)]):
        if n in par:
            par[n].hide_render = True
    for o in list(sc.collection.objects):
        if o.name.endswith("_c"):
            o.hide_render = False

    def lampe(p, w, col, ray=.2):
        l = bpy.data.lights.new("l", "POINT")
        l.energy, l.color, l.shadow_soft_size = w, col, ray
        o = bpy.data.objects.new("l", l)
        o.location = p
        sc.collection.objects.link(o)
    F = R["feu"]
    lampe((F[0], F[1], S + .9), 900, (1, .42, .13), .3)
    lampe((R["autel"][0], R["autel"][1] - .9, S + 1.5), 60, (1, .55, .2))
    s = bpy.data.lights.new("lune", "SUN")
    s.energy, s.color = .25, (.45, .6, 1.)
    o = bpy.data.objects.new("lune", s)
    o.rotation_euler = (math.radians(50), 0, math.radians(140))
    sc.collection.objects.link(o)
    eau = bpy.data.meshes.new("eau")
    eau.from_pydata([(F[0] - 60, F[1] - 60, 0), (F[0] + 60, F[1] - 60, 0), (F[0] + 60, F[1] + 60, 0), (F[0] - 60, F[1] + 60, 0)], [], [(0, 1, 2, 3)])
    me = bpy.data.materials.new("eau_a")
    me.use_nodes = True
    b = me.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (.004, .003, .002, 1), .03
    eau.materials.append(me)
    sc.collection.objects.link(bpy.data.objects.new("eau", eau))
    w = bpy.data.worlds.new("n")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (.012, .02, .05, 1)
    cam = bpy.data.cameras.new("c")
    cam.lens = 30
    co = bpy.data.objects.new("c", cam)
    sc.collection.objects.link(co)
    sc.camera = co
    from mathutils import Vector
    sc.render.engine = "CYCLES"
    sc.cycles.device, sc.cycles.samples = "CPU", 24
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    for suffixe, pos, vise in (("a", (F[0] + .5, F[1] - 17, 3.4), (F[0], F[1], 1.6)), ("b", (F[0] - 4.5, F[1] + 2.0, 2.2), (R["autel"][0], R["autel"][1], 1.7)), ("c", (F[0] + .2, F[1] - 11.5, 4.2), (R["veve"][0], R["veve"][1] + 1.2, .4))):
        co.location = pos
        co.rotation_euler = (Vector(vise) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = APERCU.replace(".png", f"_{suffixe}.png")
        bpy.ops.render.render(write_still=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    SORTIE.mkdir(parents=True, exist_ok=True)
    objs = []
    for nom, f in MODULES.items():
        if SEUL and nom not in SEUL:
            continue
        ob = f().objet(nom)
        objs.append(ob)
        exporte(ob)
        print(f"[rite] {nom} : {len(ob.data.polygons)} faces", flush=True)
    if APERCU:
        apercu(objs)


main()
