"""Nature du bayou (M21) : sous-bois, lianes, plantes d'eau, et la faune de Louisiane, insectes compris. Tout est modelé ici, sans téléchargement. Appelé par bayou_blender.compose."""
import math
import random
import sys

import bpy
import numpy as np
from mathutils import Vector, noise

import bayou_maison as MA

B = sys.modules["__main__"]
OR_, NOIR = (.75, .38, .03), (.012, .011, .01)


# ------------------------------------------------------------------ plantes
def feuillu(seed, mats, H, tiges, r0, port=.35):
    """Arbuste ou petit arbre à une ou plusieurs tiges : (objet, poses des rameaux, poses de la mousse)."""
    rng, M, F, T = random.Random(seed), B.Maille(), [], []
    for k in range(tiges):
        az = k * 2.4 + rng.uniform(-.5, .5)
        pen = port * (.4 + rng.random()) if tiges > 1 else rng.uniform(0, .18)
        A = B.courbe((.12 * math.cos(az) * (tiges > 1), .12 * math.sin(az) * (tiges > 1), -.1), (math.cos(az) * pen, math.sin(az) * pen, 1), H * rng.uniform(.75, 1.05), 12, rng, .15, .09)
        r = r0 * rng.uniform(.7, 1.1)
        M.tube(A, [r * (1 - .9 * i / 12) for i in range(13)], 8, 0, .5)
        for i in range(2 if tiges > 1 else 4, 13):
            for _ in range(3):
                a = rng.uniform(0, 6.283)
                L = H * (.32 if tiges > 1 else .30) * (1.15 - .7 * i / 12) * rng.uniform(.6, 1.2)
                C = B.courbe(A[i], (math.cos(a), math.sin(a), rng.uniform(.1, .8)), L, 6, rng, -.05, .16)
                M.tube(C, [.35 * r * (1 - .85 * j / 6) * (1.1 - .6 * i / 12) + .002 for j in range(7)], 5, 0, .3)
                for j in range(1, 7):
                    for _ in range(4):
                        x = (C[j] - C[j - 1]).normalized() + Vector((rng.gauss(0, .8), rng.gauss(0, .8), rng.gauss(.05, .5)))
                        F.append((C[j] + Vector((rng.gauss(0, .05), rng.gauss(0, .05), rng.gauss(0, .05))), x, (rng.gauss(0, .4), rng.gauss(0, .4), 1), rng.uniform(.9, 1.5)))
                if tiges == 1 and rng.random() < .35:
                    T.append((C[3], rng.uniform(.5, 1.7)))
    return M.objet(f"feuillu{seed}", mats), F, T


def nenuphar(mats, rng, leve=0., fleur=False, R=.13):
    """Feuille fendue ; leve > 0 : lotus d'Amérique, feuille ronde en coupe dressée hors de l'eau."""
    M = B.Maille()
    n, V = 30, [(0, 0, leve - (.05 if leve else 0) + .004)]
    f0 = .0 if leve else .16
    for q in (.5, 1.):
        for i in range(n + 1):
            a = f0 + (2 * math.pi - 2 * f0) * i / n
            V.append((R * q * math.cos(a), R * q * math.sin(a), leve + .004 + (.05 * (q * q - 1) if leve else 0) + .004 * math.sin(a * 5) * q + (.006 if q == 1 else 0)))
    M.ajoute(V, [(0, 1 + i, 2 + i) for i in range(n)] + [(1 + i, n + 2 + i, n + 3 + i, 2 + i) for i in range(n)], mat=0)
    if leve:
        M.tube([(0, 0, -.4), (.02, 0, leve * .5), (0, 0, leve - .045)], [.007, .006, .005], 6, 0)
    if fleur:
        z = leve + .12 if leve else .012
        if leve:
            M.tube([(R, 0, -.4), (R * 1.1, .02, z)], [.006, .005], 6, 0)
        for c, (m, l, inc) in enumerate(((11, .085, .35), (9, .075, .75), (7, .055, 1.15))):
            for k in range(m):
                a = 6.283 * k / m + c * .3
                d, w = np.array([math.cos(a) * math.cos(inc), math.sin(a) * math.cos(inc), math.sin(inc)]), np.array([-math.sin(a), math.cos(a), 0]) * .016
                o = np.array([R * 1.1 if leve else R * .5, .02, z])
                M.ajoute([o, o + d * l * .5 + w, o + d * l + [0, 0, .008], o + d * l * .5 - w, o + d * l * .5 - [0, 0, .006]], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], mat=1)
        M.tube([(R * 1.1 if leve else R * .5, .02, z), (R * 1.1 if leve else R * .5, .02, z + .03)], [.012, .016], 8, 2)
    return M.objet("nenuphar", mats)


def iris(mats, rng, blanc=False):
    """Iris de Louisiane (bleu-violet) ou lis-araignée (blanc) : touffe de lames et fleurs."""
    M = B.Maille()
    for k in range(16):
        a, h, p = rng.uniform(0, 6.283), rng.uniform(.4, .8), rng.uniform(.05, .3)
        o, d, w = np.array([.07 * math.cos(k), .07 * math.sin(k * 1.7), 0]), np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0]) * .011
        V = [o + d * p * f ** 2 + [0, 0, h * f] for f in (0, .4, .8, 1)]
        M.ajoute([V[0] - w, V[0] + w, V[1] + w, V[1] - w, V[2] + w * .7, V[2] - w * .7, V[3]], [(0, 1, 2, 3), (3, 2, 4, 5), (5, 4, 6)], mat=0)
    for _ in range(4):
        a, h = rng.uniform(0, 6.283), rng.uniform(.6, .9)
        o = np.array([.1 * math.cos(a), .1 * math.sin(a), h])
        M.tube([(o[0] * .3, o[1] * .3, 0), o], [.005, .004], 5, 0)
        for k in range(6):
            q = 1.047 * k
            d, w = np.array([math.cos(q), math.sin(q), .25 if k % 2 else -.05]), np.array([-math.sin(q), math.cos(q), 0]) * (.006 if blanc else .021)
            l = .10 if blanc else (.055 if k % 2 else .075)
            M.ajoute([o, o + d * l * .55 + w, o + d * l + [0, 0, -.02], o + d * l * .55 - w], [(0, 1, 2), (0, 2, 3)], mat=1)
            if not blanc and not k % 2:
                M.ajoute([o + d * .012 + w * .2 + [0, 0, .003], o + d * .04 + [0, 0, .004], o + d * .012 - w * .2 + [0, 0, .003]], [(0, 1, 2)], mat=2)
    return M.objet("iris", mats)


def feuille_eau(mat):
    M = B.Maille()
    M.ajoute([(-.04, 0, 0), (-.01, .014, .002), (.035, .003, .004), (-.008, -.014, .001)], [(0, 1, 2, 3)])
    return M.objet("feuille_eau", [mat])


def polypore(mat):
    M = B.Maille()
    for k in range(5):
        z, r = .05 * k, .05 + .02 * math.sin(k * 2)
        a = np.linspace(-1.57, 1.57, 12)
        V = [(0, 0, z)] + [(r * math.cos(q) * 1.1, r * math.sin(q) * 1.3, z + .004) for q in a] + [(0, 0, z + .02)]
        M.ajoute(V, [(i, i + 1, 13) for i in range(1, 12)] + [(0, i + 1, i) for i in range(1, 12)])
    return M.objet("polypore", [mat])


def degage(x, y):
    """Zones à laisser ouvertes : chenal, ponton, devant des maisons, allée d'eau de la vue « brume »."""
    d = y - B.berge(x)
    if d > 0 and abs(x - (30 + 5 * math.sin(y * .12))) < 3.6 or 26 < x < 35 and y < 26:
        return True
    if -1.5 < d < 20 and (46 < x < 74 or 84 < x < 112 or -2 < x < 15):
        return True
    if -9 < d <= -1.5 and (45 < x < 60 or 86 < x < 104 or -1 < x < 14):          # pelouse devant les façades
        return True
    u, v = (x - 31) * .883 + (y - 31) * .469, (x - 31) * .469 - (y - 31) * .883          # le long et en travers de l'axe du soleil levant
    return -3 < u < 105 and abs(v) < 2.6 + .06 * u or MA.emprise(x, y, 2.)


def vegetation(espece, plante, rng, ec, br, pieds, f_ro, roseau, palme):
    h, berge, copie, essaim = B.hauteur, B.berge, B.copie, B.essaim
    clair = B.mat_feuille("f_sousbois", (.075, .17, .022), (.13, .23, .035), .5, .4)
    fonce = B.mat_feuille("f_cirier", (.04, .10, .022), (.08, .15, .035), .4, .45)
    roux = B.mat_feuille("f_erable", (.34, .06, .012), (.40, .20, .025), .5, .5)
    r1, r2, r3 = B.rameau_chene([br, clair], rng), B.rameau_chene([br, fonce], rng), B.rameau_chene([br, roux], rng)
    r1.data.transform(__import__("mathutils").Matrix.Scale(1.35, 4))
    A = [espece(feuillu(s, [br], H, t, r), f, f"fe{s}") for s, H, t, r, f in ((11, 2.2, 7, .022, r2), (12, 3.2, 6, .03, r1), (13, 1.5, 8, .016, r1), (14, 8.5, 1, .11, r1), (15, 6.5, 1, .085, r2), (16, 7.5, 1, .1, r3))]
    n = 0
    for _ in range(2600):
        x, y = rng.uniform(-55, 125), rng.uniform(-32, 95)
        z, d = h(x, y), y - berge(x)
        if degage(x, y) or MA.emprise(x, y, 3.6):
            continue
        if d < 0:                      # terre : lisière fournie derrière et entre les maisons, haies au bord de l'eau
            p = .75 if y < -9 else .5 if d > -2.5 else .16
            if rng.random() < p * (.55 + noise.noise(Vector((x * .11, y * .11, 2.)))):
                plante(A[rng.choices(range(6), (3, 3, 4, 2 if y < -8 else .4, 2 if y < -8 else .4, .7 if y < -8 else .1))[0]], (x, y, z - .05), rng.uniform(0, 6.28), rng.uniform(.65, 1.25))
                n += 1
        elif d > 15 and z > -.32 and rng.random() < .55:              # buttes du marais
            plante(A[rng.choices(range(6), (3, 2, 4, 1.2, 1, .9))[0]], (x, y, max(z, -.2) - .05), rng.uniform(0, 6.28), rng.uniform(.6, 1.15))
            n += 1
    print("[bayou] sous-bois :", n, flush=True)
    # roseaux et palmettes : lisière d'eau continue, prairie flottante au fond
    for _ in range(1500):
        x = rng.uniform(-50, 120)
        y = berge(x) + rng.gauss(.3, .7) if rng.random() < .45 else rng.uniform(32, 95)
        z = h(x, y)
        if -.5 < z < .2 and not degage(x, y) and noise.noise(Vector((x * .16, y * .1, 14.))) > -.12:
            copie(rng.choice(roseau).data, (x, y, z), rng.uniform(0, 6.28), rng.uniform(.6, 1.2))
    for _ in range(500):
        x, y = rng.uniform(-40, 115), rng.uniform(-22, 60)
        if h(x, y) > .1 and not degage(x, y) and (y < -7 or rng.random() < .3):
            copie(rng.choice(palme).data, (x, y, h(x, y)), rng.uniform(0, 6.28), rng.uniform(.8, 1.6))
    # lianes : troncs habillés de feuilles, cordes tendues d'un arbre à l'autre
    P, M = [], B.Maille()
    for i, (x, y) in enumerate(pieds):
        if i % 3 == 0 or i in (2, 3):
            a, haut = rng.uniform(0, 6.28), rng.uniform(3, 9)
            z = max(-.1, h(x, y))
            for k in range(int(haut * 42)):
                q, zz = a + rng.gauss(0, .75), z + haut * rng.random() ** 1.3
                r = .40 + .75 * math.exp(-max(0, zz) / .95)
                nx = Vector((math.cos(q), math.sin(q), .25))
                P.append(((x + r * math.cos(q), y + r * math.sin(q), zz), (rng.gauss(0, .5) - math.sin(q), math.cos(q), -.6), nx, rng.uniform(.6, 1.1)))
    for _ in range(26):
        a, b = rng.sample(pieds, 2)
        if math.dist(a, b) < 11 and not any(degage(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f) for f in (.3, .5, .7)):
            z0, z1, fl = rng.uniform(5, 10), rng.uniform(4, 9), rng.uniform(1.5, 4)
            C = [(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, z0 + (z1 - z0) * f - fl * math.sin(math.pi * f)) for f in np.linspace(0, 1, 22)]
            M.tube(C, [.018] * 22, 6, 0, .5)
            P += [(Vector(q) + Vector((rng.gauss(0, .06), rng.gauss(0, .06), rng.gauss(-.05, .08))), (rng.gauss(0, 1), rng.gauss(0, 1), -.7), (rng.gauss(0, .5), rng.gauss(0, .5), 1), rng.uniform(.5, .9)) for q in C for _ in range(4)]
    if M.v:
        B.pose(M.objet("lianes", [br]))
    essaim("vigne", r1, P)
    # plantes d'eau
    pad, lot = B.mat_feuille("f_nenuphar", (.05, .13, .02), (.12, .19, .035), .15, .22), B.mat_feuille("f_lotus", (.09, .19, .05), (.14, .25, .07), .4, .5)
    blanc, creme, jaune = B.mat_feuille("f_petale", (.80, .78, .72), (.85, .74, .74), .4, .5), B.mat_feuille("f_lotusfl", (.80, .72, .30), (.85, .80, .45), .4, .5), MA.mat_uni("a_etamine", (.75, .45, .03), .6)
    N = [nenuphar([pad, blanc, jaune], rng, 0, k == 3, .10 + .02 * k) for k in range(4)] + [nenuphar([lot, creme, jaune], rng, .22 + .13 * k, k == 2, .17 + .02 * k) for k in range(3)]
    ps = [[] for _ in N]
    for cx, cy, r, nb, lotus in ((26., 17.4, 1.5, 70, 0), (18.5, 20.6, 2.2, 110, 0), (41.5, 34.5, 2.0, 90, 0), (24.5, 34, 1.8, 70, 0), (70, 24.6, 3.4, 260, 1), (-4, 20.5, 3.2, 230, 1), (42., 22.4, 1.8, 90, 1), (108, 21, 3, 200, 1), (12., 38, 3, 160, 1), (52, 44, 3.5, 200, 1), (36.2, 38.4, 1.2, 40, 0), (87, 20.5, 2., 80, 0)):
        for _ in range(nb):
            x, y = cx + rng.gauss(0, r * .55), cy + rng.gauss(0, r * .4)
            if h(x, y) < -.06:
                ps[rng.choice((4, 4, 5, 5, 6)) if lotus and rng.random() < .8 else rng.choice((0, 0, 1, 1, 2, 2, 3))].append(((x, y, .002 + rng.uniform(0, .004)), (rng.gauss(0, 1), rng.gauss(0, 1), 0), (rng.gauss(0, .02), rng.gauss(0, .02), 1), rng.uniform(.6, 1.15)))
    for k, p in enumerate(ps):
        if p:
            essaim(f"nenuphars{k}", N[k], p)
    bleu, lisb = B.mat_feuille("f_iris", (.13, .08, .48), (.24, .10, .50), .35, .6), B.mat_feuille("f_lis", (.82, .82, .78), (.80, .82, .74), .4, .6)
    I = [iris([f_ro, bleu, jaune], rng), iris([f_ro, bleu, jaune], rng), iris([f_ro, lisb, jaune], rng, True)]
    for _ in range(420):
        x = rng.uniform(-30, 115)
        y = berge(x) + rng.uniform(-1.3, .5)
        if noise.noise(Vector((x * .3, 3., 3.))) > .08 and not 27 < x < 34 and not MA.emprise(x, y, .3):
            copie(rng.choice(I).data, (x, y, h(x, y) - .03), rng.uniform(0, 6.28), rng.uniform(.75, 1.2))
    fg = [MA.fougere_boston(clair, rng, 26, .8), MA.fougere_boston(fonce, rng, 20, .55)]
    for _ in range(900):                    # fougères au sol et fougères de résurrection au pied des arbres
        x, y = rng.uniform(-40, 115), rng.uniform(-20, 70)
        if h(x, y) > .06 and not MA.emprise(x, y, .4) and (y < -6 or berge(x) - y < 2.2 or y > berge(x)) and not 27 < x < 34:
            copie(rng.choice(fg).data, (x, y, h(x, y) + .02), rng.uniform(0, 6.28), rng.uniform(.5, 1.25))
    # feuilles mortes et pollen qui flottent, champignons sur les troncs
    for k, c in enumerate(((.20, .09, .025), (.30, .19, .04), (.09, .12, .03))):
        fe = feuille_eau(MA.mat_uni(f"m_flotte{k}", c, .6))
        essaim(f"flottantes{k}", fe, [((x, y, .004), (rng.gauss(0, 1), rng.gauss(0, 1), 0), (0, 0, 1), rng.uniform(.4, 1.3)) for x, y in ((rng.uniform(-15, 105), rng.uniform(17, 58)) for _ in range(5200)) if h(x, y) < -.03 and noise.noise(Vector((x * .35, y * .35, 6.))) > .02])
    po = polypore(MA.mat_uni("m_polypore", (.42, .27, .12), .8))
    for x, y in pieds[2:40:4]:
        a = rng.uniform(0, 6.28)
        copie(po.data, (x + .62 * math.cos(a), y + .62 * math.sin(a), rng.uniform(.7, 1.6)), a, rng.uniform(.9, 1.6))


# ------------------------------------------------------------------ animaux : corps fondus, couleur par sommet, poils ou plumes
def mat_bete(nom, rug, translu=0., vernis=0.):
    m, t, b = B.noeuds(nom)
    a = t.nodes.new("ShaderNodeAttribute")
    a.attribute_name = "Teinte"
    B.lie(t, a.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value, b.inputs["Coat Weight"].default_value = rug, vernis
    if translu:
        tr, mx, tp, m2 = (t.nodes.new(n) for n in ("ShaderNodeBsdfTranslucent", "ShaderNodeMixShader", "ShaderNodeBsdfTransparent", "ShaderNodeMixShader"))
        B.lie(t, a.outputs["Color"], tr.inputs["Color"])
        mx.inputs[0].default_value, m2.inputs[0].default_value = .5, translu
        B.lie(t, b.outputs[0], mx.inputs[1]), B.lie(t, tr.outputs[0], mx.inputs[2]), B.lie(t, mx.outputs[0], m2.inputs[1]), B.lie(t, tp.outputs[0], m2.inputs[2])
        B.lie(t, m2.outputs[0], t.nodes["Material Output"].inputs["Surface"])
    return m


class Bete(B.Maille):
    MATS = None                          # mat, luisant, aile transparente

    def __init__(self, seed=1):
        super().__init__()
        self.c, self.r = [], np.random.default_rng(seed)

    def teinte(self, c):
        n = self.n - sum(len(x) for x in self.c)
        if n:
            self.c.append(np.asarray(c, float) if np.ndim(c) == 2 else np.tile(np.asarray(c, float)[None, :3], (n, 1)))

    def fil(self, pts, ray, c, mat=0, cotes=8):
        self.tube(pts, ray, cotes, mat), self.teinte(c)

    def plan(self, V, F, c, mat=0):
        self.ajoute(V, F, mat=mat), self.teinte(c)

    def boule(self, o, r, c, mat=1):
        o = np.asarray(o, float)
        self.fil([o + [0, 0, r * q] for q in (-1, -.8, -.4, 0, .4, .8, 1)], [r * q for q in (.02, .6, .92, 1, .92, .6, .02)], c, mat, 10)

    def corps(self, tubes, couleur, voxel, poil=0, l=.02, large=.09, lisse=5, sens=(-1, 0, -.35), mat=0):
        """Fond les tubes en une seule peau ; couleur(P) vectorielle ; poil : nombre de poils ou de plumes."""
        m = B.Maille()
        for P, R in tubes:
            P = [np.asarray(p, float) for p in P]
            a, b = P[0] - (P[1] - P[0]) * .02 - 1e-4, P[-1] + (P[-1] - P[-2]) * .02 + 1e-4
            m.tube([a] + P + [b], [1e-4] + list(R) + [1e-4], 16)
        o = B.pose(m.objet("t", []))
        q = o.modifiers.new("r", "REMESH")
        q.mode, q.voxel_size = "VOXEL", voxel
        s = o.modifiers.new("s", "SMOOTH")
        s.factor, s.iterations = .5, lisse
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        V = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", V)
        V = V.reshape(-1, 3)
        F = [tuple(p.vertices) for p in me.polygons]
        self.plan(V, F, couleur(V), mat)
        if poil:
            N, A, C = np.array([p.normal[:] for p in me.polygons]), np.array([p.area for p in me.polygons]), np.array([p.center[:] for p in me.polygons])
            i = self.r.choice(len(F), poil, p=A / A.sum())
            p, n = C[i] + self.r.normal(0, voxel * .5, (poil, 3)), N[i]
            d = np.asarray(sens, float) + self.r.normal(0, .18, (poil, 3))
            d -= n * (d * n).sum(1)[:, None]
            d = d / (np.linalg.norm(d, axis=1)[:, None] + 1e-6) + n * .28
            w = np.cross(d, n)
            L = l * self.r.uniform(.6, 1.25, (poil, 1))
            W = np.stack([p - w * L * large, p + w * L * large, p + d * L * .55 + w * L * large * .8, p + d * L, p + d * L * .55 - w * L * large * .8], 1).reshape(-1, 3)
            c = np.repeat(couleur(p) * self.r.uniform(.72, 1.28, (poil, 1)), 5, 0)
            self.plan(W, [(5 * k, 5 * k + 1, 5 * k + 2, 5 * k + 3, 5 * k + 4) for k in range(poil)], np.clip(c, 0, 1), mat)
        bpy.data.objects.remove(o)

    def fini(self, nom):
        o = self.objet(nom, self.MATS)
        c = np.concatenate(self.c)
        o.data.attributes.new("Teinte", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.concatenate([c, np.ones((len(c), 1))], 1).astype(np.float32).ravel())
        return o


def uni(c, var=.15, f=30.):
    def g(P):
        n = np.array([noise.noise(Vector(p * f)) for p in P])[:, None]
        return np.clip(np.asarray(c)[None] * (1 + var * n), 0, 1)
    return g


def ou(cond, a, b):
    """Couleur a où cond(P), sinon b ; a et b : couleurs ou fonctions."""
    e = lambda q, P: q(P) if callable(q) else np.tile(np.asarray(q, float)[None], (len(P), 1))
    return lambda P: np.where(cond(P)[:, None], e(a, P), e(b, P))


X_, Y_, Z_ = (lambda P: P[:, 0]), (lambda P: P[:, 1]), (lambda P: P[:, 2])


def quadrupede(nom, L, H, r, cou, tete, mus, oreille, queue, patte, couleur, poil=9000, lp=.03, dos=0., seed=1, bas=0., nez=NOIR):
    """L : longueur du tronc ; H : hauteur du dos ; r : rayon du tronc ; cou : (dx, dz) de la tête ; mus : longueur du museau ; oreille : (longueur, largeur) ; queue : [(x, z, rayon)] depuis la croupe."""
    M, z = Bete(seed), H - r
    T = [([(-L / 2, 0, z - .1 * r), (-L / 4, 0, z + dos), (0, 0, z + dos * 1.1), (L / 4, 0, z + dos * .4), (L / 2, 0, z)], [r * q for q in (.72, 1.05, 1., .95, .7)])]
    h = np.array([L / 2 + cou[0], 0, z + cou[1]])
    d = np.array([math.cos(.3 + bas), 0, -math.sin(.3 + bas)])
    T += [([(L / 2 * .8, 0, z + .15 * r), (L / 2 + cou[0] * .5, 0, z + cou[1] * .45), h], [r * .75, (r * .45 + tete * .5), tete * .85]),
          ([h - d * tete * .7, h, h + d * tete * .8, h + d * (tete * .8 + mus * .6), h + d * (tete * .8 + mus)], [tete * .7, tete, tete * .78, tete * .46, tete * .3])]
    for s in (-1, 1):
        o = h + [-tete * .35, s * tete * .6, tete * .6]
        T += [([o, o + [-.25 * oreille[0], s * oreille[0] * .35, oreille[0] * .6], o + [-.3 * oreille[0], s * oreille[0] * .5, oreille[0]]], [oreille[1] * .6, oreille[1], oreille[1] * .25])]
        for x, k in ((L * .38, 1), (-L * .36, -1)):
            y, a = s * r * .55, .04 * H * (s * k)
            T += [([(x, y, z), (x + (.05 if k > 0 else .12) * z, y * 1.05, z * .62), (x - (.03 if k > 0 else .16) * z + a, y, z * .33), (x + a, y, patte * .8), (x + a + patte * 2.2, y, patte * .5)], [patte * 2.4 if k < 0 else patte * 1.9, patte * 1.7, patte, patte * .8, patte * .7])]
    if queue:
        T += [([(-L / 2 + x, 0, z + zz) for x, zz, _ in queue], [q for *_, q in queue])]
    M.corps(T, couleur, max(.004, min(r, tete) * .12), poil, lp)
    for s in (-1, 1):
        M.boule(h + d * tete * .72 + [0, s * tete * .62, tete * .22], tete * .13, NOIR)
    M.boule(h + d * (tete * .82 + mus) + [0, 0, tete * .08], tete * .16, nez)
    return M.fini(nom)


def oiseau(nom, L, couleur, bec, cbec, queue=.45, huppe=0., inc=.75, gros=1., aile=None, seed=1, patte=.35, cpat=NOIR):
    """Oiseau posé, longueur L du bec à la queue ; pattes au sol en z = 0."""
    M, u = Bete(seed), L
    d = np.array([math.cos(inc), 0, math.sin(inc)])
    o = np.array([0, 0, patte * u + .12 * u * gros])
    p = lambda s, k=0.: o + d * s * u + np.array([-d[2], 0, d[0]]) * k * u
    t = p(.31) + [.03 * u, 0, .05 * u]
    M.corps([([p(-.28), p(-.15), p(0), p(.14), p(.24), t], [u * q * gros for q in (.03, .085, .125, .115, .08, .07)]), ([t - [.03 * u, 0, 0], t, t + [.045 * u, 0, 0]], [.05 * u * gros, .078 * u * gros, .05 * u * gros])]
             + ([([t + [-.02 * u, 0, .04 * u], t + [-.09 * u, 0, (.09 + huppe) * u]], [.04 * u, .008 * u])] if huppe else []), couleur, u * .011, 5200, u * .055, .28, 3, -d)
    ca = aile or couleur
    for s in (-1, 1):                      # ailes repliées : rémiges en écailles
        for k in range(11):
            a = p(.12 - .03 * k) + [0, s * u * .118 * gros * (1 - .04 * k), 0]
            e, w = -d + np.array([0, -s * .16, 0]), np.array([-d[2], 0, d[0]])
            l = u * (.2 + .016 * k)
            V = np.array([a + w * .035 * u, a + e * l * .5 + w * .035 * u, a + e * l, a + e * l * .5 - w * .035 * u, a - w * .03 * u])
            M.plan(V, [(0, 1, 2, 3, 4)], ca(V))
    for k in range(-3, 4):
        a, e, w = p(-.24), -d + np.array([0, k * .055, 0]), np.array([0, 1., 0]) * .022 * u
        V = np.array([a - w, a + w, a + e * queue * u + w, a + e * queue * u * 1.03, a + e * queue * u - w])
        M.plan(V, [(0, 1, 2, 3, 4)], ca(V))
    b = t + [.065 * u * gros, 0, 0]
    M.fil([b - [.02 * u, 0, 0], b + [bec * .4 * u, 0, -.004 * u], b + [bec * u, 0, -.02 * u]], [.032 * u, .02 * u, .002 * u], cbec, 1)
    for s in (-1, 1):
        M.boule(t + [.035 * u, s * .06 * u * gros, .02 * u], .012 * u, NOIR)
        M.fil([o + [0, s * .04 * u, -.06 * u], (0, s * .045 * u, .01 * u)], [.012 * u, .008 * u], cpat, 0, 6)
        for q in (-.5, 0, .5, 3.14):
            M.fil([(0, s * .045 * u, .008 * u), (.08 * u * math.cos(q), s * .045 * u + .08 * u * math.sin(q), .002 * u)], [.007 * u, .003 * u], cpat, 0, 4)
    return M.fini(nom)


def rapace(nom, env, corps, dessous, seed=1, bat=.18):
    """Oiseau de proie qui plane : envergure env, rémiges digitées."""
    M, e = Bete(seed), env
    M.corps([([(-.18 * e, 0, 0), (-.05 * e, 0, 0), (.08 * e, 0, .005 * e), (.15 * e, 0, .01 * e), (.19 * e, 0, 0)], [.02 * e, .045 * e, .048 * e, .032 * e, .008 * e])], corps, e * .009, 2500, .035 * e, .3)
    for s in (-1, 1):
        for k in range(24):
            f = k / 23
            y = s * e * (.04 + .36 * f)
            z = e * .4 * f * math.sin(bat)
            r = np.array([.05 * e * (1 - f ** 3), y, z])
            doigt = max(0, f - .72) / .28
            d = np.array([-math.cos(doigt * 1.25), s * math.sin(doigt * 1.25), .1 * doigt])
            l, w = e * (.15 + .02 * doigt), np.array([-d[1], d[0], 0]) * e * .013
            V = np.array([r - w, r + w, r + d * l + w * .7, r + d * l * 1.04, r + d * l - w * .7])
            M.plan(V, [(0, 1, 2, 3, 4)], dessous(np.tile([[f, k % 2, 0]], (5, 1))))
    for k in range(-4, 5):
        a = k * .09
        d, w = np.array([-math.cos(a), math.sin(a), 0]), np.array([0, 1, 0]) * e * .012
        o = np.array([-.13 * e, 0, 0])
        V = np.array([o - w * .4, o + w * .4, o + d * e * .17 + w, o + d * e * .17 - w])
        M.plan(V, [(0, 1, 2, 3)], corps(V))
    return M.fini(nom)


def libellule(c, taille=.075, repli=False):
    """Libellule (ailes à plat) ou demoiselle (ailes relevées)."""
    M, u, B_ = Bete(), taille, np.array(c)
    M.fil([(.06 * u, 0, 0), (.12 * u, 0, .01 * u), (.24 * u, 0, .015 * u), (.32 * u, 0, 0)], [.03 * u, .075 * u, .085 * u, .03 * u], B_ * .8, 1, 10)
    M.fil([(.07 * u - .78 * u * f, 0, .012 * u * math.sin(f * 3)) for f in np.linspace(0, 1, 12)], [u * (.026 if i % 2 else .031) for i in range(11)] + [.01 * u], B_, 1, 8)
    for s in (-1, 1):
        M.boule((.35 * u, s * .04 * u, .015 * u), .052 * u, B_ * .5 + [.02, .05, .02])
        for x, a in ((.24, 1.45), (.14, 1.75)):
            d = np.array([math.cos(a), s * math.sin(a), .06]) if not repli else np.array([-.85, s * .06, .5])
            w = np.array([-.95, 0, 0]) if not repli else np.array([-.4, 0, -.7])
            n, o = 12, np.array([x * u, s * .03 * u, .07 * u])
            V = np.array([o + d * u * .62 * f for f in np.linspace(0, 1, n)] + [o + d * u * .62 * f + w * u * (.05 + .13 * math.sin(math.pi * min(1, .15 + f * .8))) for f in np.linspace(0, 1, n)])
            M.plan(V, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], (.55, .60, .60), 2)
            M.fil([o + d * u * .62 * f for f in (0, .5, 1)], [.0045 * u] * 3, NOIR, 1, 4)
            q = o + d * u * .54 + [0, 0, .002 * u]
            M.plan([q, q + d * u * .055, q + d * u * .055 + w * u * .022, q + w * u * .022], [(0, 1, 2, 3)], NOIR, 1)
        for k in range(3):
            M.fil([(.22 * u - .04 * u * k, s * .04 * u, -.04 * u), (.27 * u - .06 * u * k, s * .13 * u, -.08 * u), (.28 * u - .07 * u * k, s * .15 * u, -.15 * u)], [.006 * u, .005 * u, .003 * u], NOIR, 1, 4)
    return M.fini("libellule")


def papillon(c, bord, taille=.09, ouvert=.5, queue=False):
    M, u = Bete(), taille
    M.fil([(-.2 * u, 0, 0), (-.08 * u, 0, 0), (.08 * u, 0, .01 * u), (.15 * u, 0, .01 * u), (.19 * u, 0, .005 * u)], [.008 * u, .022 * u, .035 * u, .022 * u, .02 * u], NOIR, 0, 8)
    c, bord = np.array(c), np.array(bord)
    for s in (-1, 1):
        M.fil([(.18 * u, s * .01 * u, .015 * u), (.32 * u, s * .09 * u, .06 * u)], [.004 * u, .003 * u], NOIR, 0, 4)
        P1 = [(.10, .02), (.24, .20), (.33, .42), (.30, .52), (.16, .50), (.02, .42), (-.03, .25), (.0, .02)]
        P2 = [(.02, .02), (-.02, .25), (-.03, .37), (-.16, .42), (-.30, .33), (-.40, .30) if queue else (-.32, .26), (-.32, .18), (-.20, .03)]
        for P, dz in ((P1, .004), (P2, 0)):
            A = np.array(P)
            m = A.mean(0)
            z = lambda q: np.array([q[0] * u, s * q[1] * u * math.cos(ouvert), q[1] * u * math.sin(ouvert) + dz * u])
            n = len(A)
            I, O = [m + (q - m) * .80 for q in A], list(A)
            M.plan([z(m)] + [z(q) for q in I], [(0, i + 1, (i + 1) % n + 1) for i in range(n)], c, 0)
            M.plan([z(q) for q in I] + [z(q) for q in O], [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], bord, 0)
            for q in A:
                a, b = z(m + (q - m) * .1) + [0, 0, .0015 * u], z(q) + [0, 0, .0015 * u]
                M.fil([a, b], [.004 * u, .003 * u], bord, 0, 3)
    return M.fini("papillon")


def grenouille(c, ventre, taille=.06):
    """Rainette ou ouaouaron accroupi ; museau vers +x."""
    M, u = Bete(), taille
    T = [([(-.45 * u, 0, .15 * u), (-.2 * u, 0, .26 * u), (.12 * u, 0, .34 * u), (.38 * u, 0, .38 * u), (.52 * u, 0, .36 * u)], [.09 * u, .24 * u, .26 * u, .2 * u, .08 * u])]
    for s in (-1, 1):
        T += [([(-.36 * u, s * .1 * u, .16 * u), (.05 * u, s * .34 * u, .22 * u), (-.40 * u, s * .36 * u, .06 * u), (-.05 * u, s * .44 * u, .03 * u), (.12 * u, s * .5 * u, .015 * u)], [.09 * u, .1 * u, .055 * u, .035 * u, .025 * u]),
              ([(.22 * u, s * .17 * u, .24 * u), (.2 * u, s * .30 * u, .14 * u), (.32 * u, s * .30 * u, .02 * u), (.42 * u, s * .32 * u, .015 * u)], [.06 * u, .05 * u, .035 * u, .025 * u]), ([(.33 * u, s * .12 * u, .47 * u), (.33 * u, s * .14 * u, .54 * u)], [.085 * u, .05 * u])]
    M.corps(T, ou(lambda P: P[:, 2] < .17 * u, ventre, uni(c, .3, 6 / u)), u * .022, 0, lisse=3, mat=1)
    for s in (-1, 1):
        M.boule((.35 * u, s * .175 * u, .50 * u), .065 * u, (.45, .30, .03)), M.boule((.375 * u, s * .212 * u, .505 * u), .036 * u, NOIR)
    return M.fini("grenouille")


def serpent(c, bande, L=1.0, r=.022, love=True):
    M = Bete()
    if love:
        t = np.linspace(0, 1, 90)
        P = np.stack([(.05 + .16 * (1 - t)) * np.cos(t * 17), (.05 + .16 * (1 - t)) * np.sin(t * 17), r + t * .055], 1)
        P[-9:] += np.linspace(0, 1, 9)[:, None] ** 2 * [[.12, .02, .05]]
    else:
        t = np.linspace(0, 1, 90)
        P = np.stack([-L / 2 + L * t, .07 * np.sin(t * 15) * (1 - t * .5), .003 + .02 * t ** 8], 1)
    R = r * np.interp(t, [0, .3, .7, .9, .95, .985, 1], [.12, .8, 1, .55, .75, .7, .25])
    c1 = np.where((np.sin(t * 95) > .25)[:, None], np.array(c), np.array(bande))
    M.fil(P, R, np.repeat(c1, 10, 0), 1, 10)
    d = P[-1] - P[-4]
    d /= np.linalg.norm(d)
    w = np.array([-d[1], d[0], 0])
    for s in (-1, 1):
        M.boule(P[-3] + w * s * r * .62 + [0, 0, r * .35], r * .16, NOIR)
    return M.fini("serpent")


def lezard(c, taille=.16):
    """Anole vert, fanon rose déployé."""
    M, u = Bete(), taille
    T = [([(-.62 * u, .05 * u, .02 * u), (-.35 * u, -.03 * u, .03 * u), (-.1 * u, 0, .055 * u), (.05 * u, 0, .065 * u), (.18 * u, 0, .08 * u), (.27 * u, 0, .115 * u), (.38 * u, 0, .12 * u)], [.004 * u, .015 * u, .035 * u, .045 * u, .032 * u, .035 * u, .01 * u])]
    for s in (-1, 1):
        T += [([(x * u, s * .03 * u, .05 * u), ((x + .02) * u, s * .1 * u, .06 * u), ((x + .05) * u, s * .12 * u, .008 * u)], [.018 * u, .012 * u, .008 * u]) for x in (-.09, .13)]
    M.corps(T, uni(c, .2, 60), u * .008, 0, lisse=2, mat=1)
    M.plan([(.17 * u, 0, .065 * u), (.2 * u, 0, -.02 * u), (.27 * u, 0, -.005 * u), (.31 * u, 0, .09 * u)], [(0, 1, 2, 3)], (.60, .07, .12))
    for s in (-1, 1):
        M.boule((.3 * u, s * .028 * u, .13 * u), .009 * u, NOIR)
    return M.fini("anole")


def crustace(c, crabe=False, u=.1):
    M, s1 = Bete(), (-1, 1)
    if crabe:
        M.fil([(0, y * u, .04 * u + .0 * y) for y in (-1.0, -.7, -.3, 0, .3, .7, 1.0)], [u * q for q in (.01, .13, .24, .27, .24, .13, .01)], c, 1, 12)
    else:
        M.fil([(x * u, 0, z * u) for x, z in ((-.75, .04), (-.6, .07), (-.45, .09), (-.3, .1), (0, .13), (.25, .13), (.5, .1), (.62, .1))], [u * q for q in (.05, .075, .085, .1, .13, .12, .06, .005)], c, 1, 12)
        for k in range(-2, 3):
            M.plan([(-.75 * u, 0, .04 * u), (-(.95 - abs(k) * .03) * u, (k * .09 - .045) * u, .02 * u), (-(.95 - abs(k) * .03) * u, (k * .09 + .045) * u, .02 * u)], [(0, 1, 2)], c, 1)
    for s in s1:
        e = 1.0 if crabe else .35
        M.fil([(.2 * u, s * .1 * u, .1 * u), (.42 * u, s * .42 * u * e * 1.6, .14 * u), (.72 * u, s * .42 * u * e * 1.2, .1 * u)], [.03 * u, .035 * u, .06 * u], c, 1)
        for a in (.06, -.05):
            M.fil([(.7 * u, s * (.42 * e * 1.2 + a) * u, .1 * u), (.88 * u, s * (.42 * e * 1.2 + a * 1.4) * u, .1 * u), (1.05 * u, s * (.42 * e * 1.2 + a * .2) * u, .09 * u)], [.055 * u, .04 * u, .004 * u], np.array(c) * (1.2 if a > 0 else .9), 1)
        for k in range(4):
            x = (.14 - .13 * k) * u
            M.fil([(x, s * .1 * u, .07 * u), (x * 1.3, s * (.38 + .3 * crabe) * u, .16 * u), (x * 1.7, s * (.5 + .55 * crabe) * u, 0)], [.02 * u, .016 * u, .004 * u], np.array(c) * .8, 1, 5)
        M.boule((.3 * u if crabe else .5 * u, s * .07 * u, .17 * u), .022 * u, NOIR)
        if not crabe:
            M.fil([(.55 * u, s * .03 * u, .12 * u), (.9 * u, s * .25 * u, .25 * u), (1.2 * u, s * .6 * u, .12 * u)], [.006 * u, .004 * u, .002 * u], c, 1, 4)
    return M.fini("crustace")


def insecte(quoi):
    """Criquet « lubber », cigale, abeille, moustique, gerris, coccinelle."""
    M = Bete()
    def pattes(c, L, x0, pas, dz=0., n=3, r=.03):
        for s in (-1, 1):
            for k in range(n):
                x = x0 - pas * k
                M.fil([(x, s * L * .1, 0), (x + (.35 - .35 * k) * L, s * L * .55, L * .25), (x + (.5 - .5 * k) * L, s * L * .8, -L * .3 - dz)], [L * r, L * r * .8, L * r * .4], c, 1, 4)
    if quoi == "criquet":
        o, n = (.62, .33, .02), (.03, .025, .02)
        M.fil([(-.04 + .008 * k, 0, 0) for k in range(9)], [.003] + [.006 if k % 2 else .0068 for k in range(7)] + [.006], np.repeat(np.array([o if k % 2 else n for k in range(9)]), 10, 0), 1, 10)
        M.fil([(.02, 0, .001), (.028, 0, .002), (.036, 0, 0)], [.0065, .0075, .004], o, 1, 10), pattes(n, .022, .018, .008)
        for s in (-1, 1):
            M.boule((.033, s * .0055, .003), .0018, NOIR), M.fil([(.036, s * .002, .003), (.055, s * .01, .012)], [.0006, .0004], n, 1, 4), M.fil([(.0, s * .006, 0), (-.022, s * .012, .02), (-.012, s * .014, -.008), (-.004, s * .015, -.009)], [.0032, .0022, .001, .0006], (.55, .05, .02), 1, 6)
            M.plan([(.018, s * .004, .007), (-.02, s * .008, .008), (-.026, s * .003, .006), (.016, 0, .009)], [(0, 1, 2, 3)], (.60, .10, .06))
    elif quoi in ("cigale", "abeille"):
        u, c, d = (.032, (.05, .09, .03), (.10, .13, .04)) if quoi == "cigale" else (.014, (.55, .27, .02), (.03, .02, .012))
        M.fil([(x * u, 0, 0) for x in (-.5, -.4, -.25, -.1, .05, .2, .35, .45)], [u * q for q in (.02, .12, .17, .16, .2, .2, .17, .05)], np.repeat(np.array([c, d] * 4), 10, 0), 1, 10), pattes(d, u * .4, .25 * u, .12 * u)
        for s in (-1, 1):
            M.boule((.38 * u, s * .15 * u, .03 * u), .05 * u, (.35, .03, .02) if quoi == "cigale" else NOIR)
            f = 1.15 if quoi == "cigale" else .7
            M.plan([(.2 * u, s * .1 * u, .17 * u), (-.2 * u, s * .4 * u, .16 * u), (-f * u, s * .35 * u, .02 * u), (-.8 * f * u, s * .1 * u, .08 * u)], [(0, 1, 2, 3)], (.6, .62, .55), 2)
    elif quoi == "moustique":
        M.fil([(-.003, 0, -.0006), (0, 0, 0), (.0015, 0, .0004)], [.0003, .0006, .0003], (.05, .04, .035), 0, 4), pattes((.04, .035, .03), .004, .001, .0008, .001)
        for s in (-1, 1):
            M.plan([(0, 0, .0006), (-.0015, s * .0035, .0018), (-.003, s * .003, .0016)], [(0, 1, 2)], (.5, .5, .5), 2)
    elif quoi == "gerris":
        M.fil([(-.007, 0, .004), (0, 0, .005), (.006, 0, .004)], [.0005, .0013, .0006], (.05, .035, .025), 1, 6)
        for s in (-1, 1):
            for a, l in ((.5, .009), (1.5, .017), (2.5, .016)):
                M.fil([(0, 0, .0045), (l * .5 * math.cos(a), s * l * .5 * math.sin(a), .007), (l * math.cos(a), s * l * math.sin(a), .0005)], [.0004] * 3, NOIR, 1, 4)
    return M.fini(quoi)


def araignee(rng):
    """Néphile dorée au centre de sa grande toile, dans le plan xz."""
    M = Bete()
    fil = (.78, .66, .30)
    n = 26
    R = [.38 * rng.uniform(.85, 1.25) for _ in range(n)]
    A = [6.283 * k / n + rng.gauss(0, .03) for k in range(n)]
    for a, r in zip(A, R):
        M.fil([(0, 0, 0), (r * 1.5 * math.cos(a), 0, r * 1.5 * math.sin(a))], [.0004, .0004], fil, 1, 3)
    for k in range(1, 24):
        for i in range(n):
            j = (i + 1) % n
            p, q = R[i] * k / 24, R[j] * k / 24
            P, Q = np.array([p * math.cos(A[i]), 0, p * math.sin(A[i])]), np.array([q * math.cos(A[j]), 0, q * math.sin(A[j])])
            M.fil([P, (P + Q) / 2 * .985, Q], [.00028] * 3, fil, 1, 3)
    M.fil([(0, -.006, .012), (0, -.007, .004), (0, -.007, -.012), (0, -.005, -.026)], [.003, .006, .007, .003], (.50, .30, .03), 1, 10), M.fil([(0, -.006, .012), (0, -.006, .02)], [.004, .0045], (.65, .62, .55), 1, 8)
    for s in (-1, 1):
        for a, l in ((1.25, .055), (.85, .045), (-.5, .03), (-1.1, .05)):
            M.fil([(0, -.006, .014), (s * l * .5 * math.cos(a), -.012, .014 + l * .5 * math.sin(a)), (s * l * math.cos(a), -.002, .014 + l * math.sin(a))], [.0011, .0014, .0007], (.45, .25, .02), 1, 5)
    return M.fini("araignee")


def anhinga(seed=3):
    """Anhinga qui sèche ses ailes ouvertes."""
    M, n = Bete(seed), uni((.018, .02, .018), .3)
    M.corps([([(-.12, 0, .30), (-.03, 0, .33), (.05, 0, .42), (.07, 0, .50)], [.03, .075, .07, .04]), ([(.07, 0, .48), (.11, 0, .56), (.06, 0, .64), (.09, 0, .72), (.14, 0, .735)], [.035, .02, .016, .02, .016])], n, .008, 2500, .035, .25)
    M.fil([(.14, 0, .735), (.25, 0, .76)], [.009, .001], (.6, .45, .1), 1)
    for s in (-1, 1):
        for k in range(18):
            f = k / 17
            r = np.array([.02 - .05 * f, s * (.05 + .42 * f), .46 + .16 * math.sin(f * 2.4)])
            d = np.array([-.25, s * .55 * f, -1.])
            l, w = .22 + .03 * math.sin(f * 3), np.array([0, .019, 0])
            V = [r - w, r + w, r + d * l + w, r + d * l - w]
            M.plan(V, [(0, 1, 2, 3)], [(.018, .02, .018)] * 4)
            M.plan([v + np.array([.006, 0, 0]) for v in (r - w * .8, r + w * .8, r + d * l * .4 + w * .8, r + d * l * .4 - w * .8)], [(0, 1, 2, 3)], (.45, .47, .46) if k % 2 else (.03, .03, .03))
        M.fil([(-.02, s * .035, .30), (.0, s * .04, .0)], [.012, .01], (.3, .22, .1), 1, 6)
    for k in range(-3, 4):
        M.plan([(-.1, -.01, .28), (-.1, .01, .28), (-.28, .02 + k * .025, .03), (-.28, -.02 + k * .025, .03)], [(0, 1, 2, 3)], (.02, .022, .02))
    return M.fini("anhinga")


def pelican():
    M, g, b = Bete(5), uni((.20, .17, .14), .4, 18), (.72, .66, .50)
    M.corps([([(-.42, 0, .30), (-.25, 0, .33), (0, 0, .36), (.18, 0, .42), (.26, 0, .52)], [.04, .13, .17, .13, .07]), ([(.24, 0, .50), (.32, 0, .62), (.24, 0, .74), (.24, 0, .86), (.32, 0, .92)], [.06, .045, .04, .042, .05])], ou(lambda P: (P[:, 2] > .62), b, g), .013, 5200, .06, .28)
    M.fil([(.35, 0, .91), (.5, 0, .80), (.66, 0, .66)], [.028, .018, .006], (.45, .38, .22), 1), M.fil([(.34, 0, .885), (.45, 0, .74), (.62, 0, .665)], [.02, .05, .006], (.20, .14, .08), 0)
    for s in (-1, 1):
        M.boule((.34, s * .038, .935), .009, (.6, .55, .3)), M.fil([(-.02, s * .07, .24), (0, s * .07, .02)], [.022, .014], NOIR, 1, 6), M.plan([(0, s * .07, .01), (.13, s * .03, .004), (.14, s * .12, .004)], [(0, 1, 2)], NOIR, 1)
        for k in range(12):
            a = np.array([.12 - .035 * k, s * (.165 - .004 * k), .44 - .008 * k])
            V = [a, a + [-.16, -s * .01, .01], a + [-.30, -s * .03, -.05], a + [-.15, 0, -.07]]
            M.plan(V, [(0, 1, 2, 3)], np.array((.17, .145, .12)) * (.8 + .4 * (k % 2)))
    return M.fini("pelican")


def canard(tete, corps, flanc, seed=1, huppe=False):
    """Canard qui nage : ligne d'eau en z = 0."""
    M = Bete(seed)
    f = ou(lambda P: P[:, 2] > .125, tete, ou(lambda P: (np.abs(P[:, 1]) > .055) & (P[:, 0] < .1), flanc, corps))
    M.corps([([(-.25, 0, .07), (-.17, 0, .045), (0, 0, .03), (.12, 0, .04), (.17, 0, .07)], [.012, .06, .088, .07, .04]), ([(.13, 0, .06), (.165, 0, .12), (.18, 0, .165), (.215, 0, .165)], [.05, .033, .042, .03])] + ([([(.165, 0, .18), (.10, 0, .15), (.09, 0, .11)], [.03, .024, .01])] if huppe else []), f, .007, 4500, .032, .25)
    M.fil([(.235, 0, .163), (.265, 0, .155), (.295, 0, .15)], [.018, .015, .010], (.55, .30, .04) if not huppe else (.5, .08, .04), 1)
    for s in (-1, 1):
        M.boule((.205, s * .033, .175), .006, NOIR)
    return M.fini("canard")


def poisson(L=.9):
    """Lépisosté tacheté, dos à fleur d'eau."""
    M = Bete()
    c = lambda P: np.where((np.sin(P[:, 0] * 60) * np.sin(P[:, 1] * 90 + P[:, 0] * 20) > .55)[:, None], [[.03, .03, .02]], [[.16, .17, .08]])
    M.corps([([(-.5 * L, 0, -.02), (-.35 * L, .02, -.025), (0, 0, -.03), (.22 * L, 0, -.028), (.32 * L, 0, -.022), (.5 * L, 0, -.018)], [.018 * L, .04 * L, .055 * L, .045 * L, .02 * L, .008 * L])], c, .009, 0, mat=1)
    M.plan([(-.48 * L, .01, -.02), (-.62 * L, .03, .03), (-.66 * L, .035, -.02), (-.6 * L, .03, -.07)], [(0, 1, 2, 3)], (.2, .15, .06), 1), M.plan([(-.3 * L, .015, .01), (-.38 * L, .02, .05), (-.4 * L, .02, .01)], [(0, 1, 2)], (.2, .15, .06), 1)
    return M.fini("poisson")


def chauve_souris(bat=.3):
    M = Bete()
    M.corps([([(-.03, 0, 0), (0, 0, 0), (.03, 0, .004), (.042, 0, .004)], [.008, .013, .011, .005])], uni((.06, .035, .02)), .003, 500, .008)
    for s in (-1, 1):
        P = np.array([(.015, .01), (.045, .06), (.05, .09), (.02, .16), (-.012, .13), (-.008, .095), (-.03, .075), (-.018, .045), (-.035, .012)])
        V = [(x, s * y * math.cos(bat), y * math.sin(bat)) for x, y in P]
        M.plan(V, [tuple(range(9))], (.035, .022, .018))
    return M.fini("chauve")


def cheminee_ecrevisse(mat, rng):
    """Cheminée de boulettes de boue au-dessus du terrier."""
    M = B.Maille()
    for z in range(8):
        for k in range(9):
            a, r = .698 * k + z * .3, .055 - .0025 * z
            o = np.array([r * math.cos(a), r * math.sin(a), .017 * z + rng.uniform(-.004, .004)])
            s = rng.uniform(.012, .017)
            M.tube([o + [0, 0, -s], o + [0, 0, -s * .5], o + [0, 0, s * .5], o + [0, 0, s]], [s * .2, s, s, s * .2], 7)
    return M.objet("chem_ecr", [mat])


def matieres():
    """Matières des bêtes : poil et plume (un peu translucides à contre-jour), peau humide à grain fin, aile transparente, oeil."""
    if Bete.MATS is None:
        Bete.MATS = [mat_bete("b_mat", .62), mat_bete("b_luisant", .30, 0, .25), mat_bete("b_aile", .25, .62), mat_bete("b_oeil", .04, 0, 1.)]
        for m in Bete.MATS[:2]:
            t = m.node_tree
            b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
            a = next(n for n in t.nodes if n.type == "ATTRIBUTE")
            if m is Bete.MATS[0]:
                b.inputs["Specular IOR Level"].default_value, b.inputs["Sheen Weight"].default_value, b.inputs["Sheen Roughness"].default_value = .25, .25, .4
                tr, mx = t.nodes.new("ShaderNodeBsdfTranslucent"), t.nodes.new("ShaderNodeMixShader")
                mx.inputs[0].default_value = .16
                B.lie(t, a.outputs["Color"], tr.inputs["Color"]), B.lie(t, b.outputs[0], mx.inputs[1]), B.lie(t, tr.outputs[0], mx.inputs[2])
                B.lie(t, mx.outputs[0], t.nodes["Material Output"].inputs["Surface"])
            else:                            # grain : creux fins et plaques plus ou moins mouillées
                co = t.nodes.new("ShaderNodeTexCoord")
                n1, n2, v = t.nodes.new("ShaderNodeTexNoise"), t.nodes.new("ShaderNodeTexNoise"), t.nodes.new("ShaderNodeTexVoronoi")
                n1.inputs["Scale"].default_value, n2.inputs["Scale"].default_value, v.inputs["Scale"].default_value = 9., 170., 120.
                for q in (n1, n2, v):
                    B.lie(t, co.outputs["Generated"], q.inputs["Vector"])
                B.lie(t, B.calc(t, "MULTIPLY_ADD", B.rampe(t, n1.outputs[0], .35, .65), .30, .20), b.inputs["Roughness"])
                bu = t.nodes.new("ShaderNodeBump")
                bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = .22, .0012
                B.lie(t, B.calc(t, "ADD", n2.outputs[0], v.outputs["Distance"]), bu.inputs["Height"])
                B.lie(t, bu.outputs[0], b.inputs["Normal"])
                b.inputs["Subsurface Weight"].default_value, b.inputs["Subsurface Scale"].default_value = .08, .004


def faune(rng, arbres):
    matieres()
    h, copie, berge = B.hauteur, B.copie, B.berge
    sol = lambda x, y: max(0., h(x, y)) if h(x, y) > -.03 else -.0
    fait = {}

    def met(ob, x, y, rot, e=1., z=None, penche=(0, 0)):
        copie(ob.data, (x, y, h(x, y) if z is None else z), rot, e, penche)
        fait[ob.data.name.split(".")[0]] = fait.get(ob.data.name.split(".")[0], 0) + 1
    bd = lambda x, d: (x, berge(x) + d)
    # mammifères
    gris, roux, brun = (.17, .145, .12), (.30, .17, .08), (.12, .07, .035)
    masque_ = lambda hx: ou(lambda P: (P[:, 0] > hx) & (P[:, 0] < hx + .05) & (P[:, 2] > .2), (.015, .013, .012), ou(lambda P: P[:, 0] > hx + .05, (.45, .42, .37), ou(lambda P: (P[:, 0] < -.26) & (np.sin(P[:, 0] * 62) > 0), (.02, .018, .015), ou(lambda P: P[:, 2] < .06, (.04, .035, .03), uni(gris, .5)))))
    raton = quadrupede("raton_laveur", .38, .30, .105, (.12, .06), .062, .06, (.045, .022), [(0, 0, .04), (-.08, -.03, .045), (-.2, -.1, .042), (-.3, -.14, .018)], .016, masque_(.33), 14000, .032, .02)
    ragondin = quadrupede("ragondin", .42, .24, .115, (.09, .0), .06, .05, (.018, .013), [(0, -.05, .022), (-.15, -.10, .014), (-.36, -.115, .006)], .015, ou(lambda P: P[:, 0] > .40, (.40, .36, .30), ou(lambda P: P[:, 0] < -.24, (.05, .04, .035), uni((.15, .075, .03), .4))), 16000, .034, .02, nez=NOIR)
    opossum = quadrupede("opossum", .34, .22, .08, (.10, .03), .045, .075, (.034, .017), [(0, 0, .02), (-.12, -.05, .012), (-.3, -.09, .008), (-.4, -.04, .005)], .011, ou(lambda P: (P[:, 0] > .24) & (P[:, 2] < .23), (.70, .66, .58), ou(lambda P: P[:, 0] < -.2, (.35, .24, .19), uni((.30, .28, .25), .6))), 13000, .04, nez=(.45, .18, .15))
    tatou = quadrupede("tatou", .36, .22, .105, (.1, -.03), .04, .075, (.05, .014), [(0, -.02, .035), (-.12, -.09, .022), (-.32, -.14, .005)], .015, lambda P: np.where((np.sin(P[:, 0] * 130) > .2)[:, None], [[.20, .165, .13]], [[.11, .09, .07]]), 0, 0, .02, bas=.3, nez=(.4, .2, .16))
    cerf = quadrupede("biche", 1.0, .98, .20, (.24, .40), .085, .15, (.15, .04), [(0, .05, .035), (-.08, -.03, .045), (-.14, -.14, .02)], .024, ou(lambda P: (P[:, 2] < .66) & (P[:, 2] > .5) & (np.abs(P[:, 0]) < .4), (.55, .50, .42), uni((.27, .155, .075), .25, 8)), 26000, .028, .01)
    faon = quadrupede("faon", .55, .58, .105, (.16, .22), .06, .085, (.11, .03), [(0, .03, .022), (-.05, -.02, .028), (-.08, -.07, .012)], .014, ou(lambda P: (P[:, 2] > .5) & (np.sin(P[:, 0] * 75) * np.sin(P[:, 1] * 80 + 1.2) > .55), (.62, .55, .45), uni((.29, .15, .07), .2, 8)), 18000, .02)
    lapin = quadrupede("lapin_des_marais", .22, .20, .085, (.07, .06), .046, .035, (.075, .017), [(0, 0, .03), (-.03, .01, .022)], .012, uni((.16, .10, .055), .5), 11000, .024, .02)
    ecureuil = quadrupede("ecureuil", .15, .115, .042, (.05, .04), .028, .02, (.022, .010), [(0, 0, .014), (-.05, .05, .034), (-.06, .13, .040), (-.02, .19, .03), (.0, .20, .012)], .007, ou(lambda P: P[:, 2] < .05, (.42, .25, .12), uni((.19, .13, .08), .4)), 9000, .022, .01)
    loutre = quadrupede("loutre", .55, .24, .085, (.14, .07), .06, .045, (.015, .013), [(0, 0, .055), (-.2, -.06, .035), (-.42, -.12, .01)], .017, ou(lambda P: (P[:, 0] > .33) & (P[:, 2] < .2), (.35, .28, .20), uni((.085, .05, .027), .3)), 17000, .02, .03)
    ours = quadrupede("ours_noir", 1.15, .88, .30, (.24, .05), .155, .15, (.09, .055), [(0, 0, .07), (-.06, -.05, .03)], .05, ou(lambda P: (P[:, 0] > .97) & (P[:, 2] < .66), (.20, .12, .07), uni((.016, .014, .013), .4, 6)), 32000, .06, .03)
    cochon = quadrupede("lynx_roux", .55, .50, .13, (.13, .13), .085, .045, (.07, .03), [(0, .03, .03), (-.12, -.02, .025)], .024, lambda P: np.where((np.sin(P[:, 0] * 55) * np.sin(P[:, 2] * 60) > .45)[:, None], [[.05, .035, .025]], [[.30, .18, .095]]), 20000, .028)
    met(raton, 30.45, 17.35, 2.5, 1., .56), met(AN.tourne(raton, "raton_guet", -.8, -.15, .10, .24), 30.75, 16.75, 1.95, .85, .56), met(raton, 48.2, 13.4, 1.8), met(ragondin, *bd(17.6, -.15), 1.2), met(ragondin, *bd(16.9, -.55), .3, .8), met(AN.tourne(ragondin, "ragondin_mange", .5, .25, .08, .24), *bd(62.8, -.2), 1.9), met(opossum, 24.2, 10.6, 2.4), met(opossum, 78, 9, 1.)
    met(tatou, 20.3, 11.4, .4), met(tatou, 71, 7.2, 2.), met(cerf, 42.6, 10.6, 2.5), met(faon, 43.9, 10.1, 2.1), met(AN.tourne(cerf, "biche_broute", .25, 1.55, .26, .62, .80), 22, 6.5, .3), met(AN.tourne(cerf, "biche_regard", 1.05, 0., .30, .70, .80), 12.8, 33.8, -1., 1., max(-.1, h(12.8, 33.8))), met(lapin, 58.6, 14.7, 2.6), met(AN.tourne(lapin, "lapin_guet", .7, -.2, .04, .14), 24.8, 12.6, .7), met(lapin, 84, 11, .7)
    met(ecureuil, 20.6, 13.9, 1.1), met(ecureuil, 61.4, 13.8, 2.9), met(loutre, *bd(24.4, -.3), 1.3), met(loutre, *bd(24.9, .9), 1.1, .95, -.13), met(ours, 26, -8.5, 1.2), met(cochon, 13.6, 13.5, .6)
    # oiseaux posés et nageurs
    cardinal = oiseau("cardinal", .22, ou(lambda P: np.hypot(np.hypot(P[:, 0] - .074, P[:, 1]), P[:, 2] - .161) < .0175, (.02, .012, .01), uni((.48, .02, .012), .3)), .055, (.6, .12, .02), .5, .09)
    carouge = oiseau("carouge", .23, uni((.012, .012, .015), .3), .10, NOIR, .4, 0, .8, .95, ou(lambda P: P[:, 2] > .125, (.60, .07, .01), (.015, .015, .018)))
    martin = oiseau("martin_pecheur", .32, ou(lambda P: (P[:, 0] > -.03) & (P[:, 2] < .176) & (P[:, 2] > .150), (.72, .70, .66), uni((.11, .19, .29), .3)), .20, (.05, .05, .055), .28, .07, .95, 1.2, uni((.10, .17, .26), .3), patte=.16)
    pic = oiseau("grand_pic", .44, ou(lambda P: P[:, 2] > .35, (.50, .025, .015), uni((.016, .015, .016), .3)), .16, (.12, .11, .1), .42, .12, 1.25, .85, patte=.12)
    chouette = oiseau("chouette_rayee", .5, lambda P: np.where((np.sin(P[:, 2] * 130 + P[:, 1] * 25) > .1)[:, None], [[.36, .30, .23]], [[.12, .085, .055]]), .03, (.5, .36, .08), .32, 0, 1.2, 1.35, patte=.1)
    geai = oiseau("geai_bleu", .27, ou(lambda P: (P[:, 0] > 0) & (P[:, 2] - .1975 < (P[:, 0] - .0693) * .6 - .004), (.55, .55, .56), uni((.05, .15, .42), .3)), .08, NOIR, .5, .09)
    poule = oiseau("gallinule", .34, ou(lambda P: P[:, 2] < .16, (.09, .07, .05), uni((.045, .055, .07), .3)), .09, (.6, .06, .015), .22, 0, .35, 1.1, patte=.42, cpat=(.35, .38, .06))
    vaut = oiseau("urubu", .66, ou(lambda P: P[:, 2] > .55, (.07, .06, .06), uni((.018, .016, .016), .4)), .09, (.3, .26, .2), .3, 0, .9, 1.1, patte=.2)
    for ob, x, y, z, r in ((cardinal, 27.9, 15.5, 1.05, .5), (cardinal, 51.2, 6.2, 4.56, 1.4), (carouge, 25.1, 18.4, 1.2, -.5), (carouge, 41., 23.4, 1.3, 2.), (carouge, 70.3, 25., .55, 3.), (martin, 31.65, 21.6, 1.62, 1.), (martin, 52.74, 21.6, 2.42, 2.5), (geai, 47.3, 7., 4.56, 1.9)):
        met(ob, x, y, r, 1., z)
    met(poule, *bd(19.9, .25), .8), met(poule, *bd(41.9, 1.3), 2.2, 1., -.08), met(poule, 70.8, 24.2, .2, 1., -.06), met(chouette, 23.4, 15.2, .6, 1., 4.35), met(pic, 34.45, 35.6, .8, 1., 3.2), met(vaut, 89.8, 0, 1., 1., 10.4)
    an, pe = anhinga(), pelican()
    met(an, 21.0, berge(21) + 4.4, -1.1, 1., .30), met(an, 44.8, 33.2, -2.3, 1., .15), met(pe, 30.1, 25.6, 1.2, 1., .57), met(pe, 63.2, 26.8, 2.7, 1., -.27)
    br_, col, fem = canard(ou(lambda P: np.sin(P[:, 0] * 55 + P[:, 2] * 40) > .75, (.65, .64, .6), (.02, .09, .06)), uni((.13, .05, .035), .3), uni((.42, .27, .10), .3), 1, True), canard((.015, .10, .045), uni((.16, .10, .07), .3), uni((.42, .41, .38), .3), 2), canard(uni((.24, .17, .10), .4), uni((.20, .135, .075), .6, 60), uni((.20, .135, .075), .6, 60), 3)
    for ob, x, y, r, e in ((br_, 23.2, 22.3, .4, 1.), (fem, 22.4, 22.9, .5, .92), (br_, 38.4, 35.8, 2.5, 1.), (col, 56.2, 29.4, 1.6, 1.15), (fem, 55.3, 29.9, 1.4, 1.1), (fem, 55.1, 29.3, 1.5, .5), (fem, 54.85, 29.55, 1.4, .5), (fem, 54.8, 29.2, 1.6, .5), (fem, 54.6, 29.4, 1.5, .5), (col, 95, 25.6, 2., 1.15), (fem, 94, 26.2, 2.2, 1.1), (br_, 6, 25, .3, 1.)):
        met(ob, x, y, r, e, 0.)
    # en vol : balbuzard, urubus, pygargue, ibis
    bal = rapace("balbuzard", 1.6, ou(lambda P: P[:, 0] > .2, (.72, .70, .66), uni((.10, .07, .05))), lambda P: np.where((P[:, 1] > .5)[:, None], [[.55, .52, .46]], [[.16, .12, .09]]))
    uru = rapace("urubu_vol", 1.7, uni((.02, .018, .018)), lambda P: np.where((P[:, 0] > .4)[:, None], [[.10, .095, .09]], [[.02, .018, .018]]), 2, .3)
    pyg = rapace("pygargue", 2.1, ou(lambda P: (P[:, 0] > .24) | (P[:, 0] < -.24), (.78, .76, .72), uni((.055, .035, .022))), lambda P: np.tile([[.05, .033, .022]], (len(P), 1)), 3, .05)
    for ob, x, y, z, r in ((bal, 46, 26, 9.5, 2.2), (uru, 70, 2, 26, .4), (uru, 77, 9, 29, 1.7), (uru, 40, -6, 31, 3.), (pyg, 36, 40, 15, -.6), (uru, 15, 30, 27, 5.)):
        met(ob, x, y, r, 1., z, (.25, 0))
    # reptiles, amphibiens, crustacés, poissons
    rai, oua = grenouille((.13, .34, .035), (.55, .58, .40), .055), grenouille((.10, .13, .035), (.35, .34, .16), .14)
    met(rai, 26.02, 17.32, .9, 1.1, .009), met(rai, 26.55, 17.05, 2.3, 1., .009), met(oua, *bd(26.7, -.25), 1.2), met(oua, *bd(20.6, .05), 1.), met(rai, 18.5, 20.6, 1., 1., .009), met(oua, 36.4, 38.3, -1.8, 1., .006)
    moc, cou = serpent((.055, .04, .025), (.15, .10, .06), 1., .026), serpent((.05, .06, .025), (.12, .13, .05), 1.1, .013, False)
    met(moc, *bd(23.6, -.35), 2.2), met(cou, 22.4, berge(22.4) + 2.6, .4, 1., 0.), met(moc, 14.2, 31.4, 1., 1., max(0, h(14.2, 31.4))), met(cou, 40.6, 31.8, 2.3, 1., 0.)
    ano = lezard((.13, .40, .04))
    for x, y, z, r in ((29.45, 17.9, .56, .7), (53.0, 18.9, .50, 2.), (49.2, 6.55, 4.545, 0.), (8.4, 4.1, 3.94, .3)):
        met(ano, x, y, r, 1., z)
    ecr, crb = crustace((.30, .035, .015), u=.075), crustace((.07, .12, .17), True, .085)
    ecr.data.name, crb.data.name = "ecrevisse", "crabe"
    boue = MA.mat_uni("m_boulettes", (.12, .085, .055), .85)
    che = cheminee_ecrevisse(boue, rng)
    for x in (27.2, 25.3, 22.9, 20.2, 45.2, 57.4, 60.4, 88., 12.2):
        x_, y_ = bd(x, -rng.uniform(.25, .6))
        met(che, x_, y_, x, rng.uniform(.8, 1.3)), met(ecr, x_ + .16, y_ + .1, x * 3)
    met(crb, 51.7, 19.0, .7, 1., .50), met(crb, *bd(58.2, -.12), 2.), met(crb, 30.8, 19.8, 1., 1., .56)
    poi = poisson()
    met(poi, 28.4, 21.3, .5, 1., .0), met(poi, 57.5, 27.6, 2.5, .8, .0), met(poi, 24.9, 20.4, 2.6, .6, .005)
    A = bpy.data.objects.get("alligator") or next(o for o in bpy.data.meshes if o.name.startswith("alligator"))
    A = A if hasattr(A, "vertices") else A.data
    x, y = bd(15.2, -.5)
    copie(A, (x, y, h(x, y) + .17), 1.9, 1.15), copie(A, (24.2, 29.4, .03), -.4, 1.2), copie(A, (100.5, 23.5, .03), 2., 1.1), copie(A, (10.8, 25.6, .02), .3, .55), copie(A, (11.5, 25.2, .02), .5, .5)
    # insectes
    lib = [libellule(c, t, r) for c, t, r in (((.02, .22, .42), .075, False), ((.42, .05, .02), .068, False), ((.04, .33, .10), .08, False), ((.05, .25, .55), .045, True))]
    met(lib[0], 26.28, 17.55, 2.2, 1., .135, (0, -.15)), met(lib[1], 26.75, 17.62, 1.2, 1., .33), met(lib[3], 26.38, 17.1, .4, 1., .22), met(lib[2], 29.35, 17.4, 2., 1., 1.02)
    pap = [papillon((.55, .19, .015), (.02, .015, .012), .10, .6), papillon((.62, .47, .05), (.02, .018, .015), .12, .9, True), papillon((.03, .06, .12), (.012, .012, .016), .11, .5, True), papillon((.68, .60, .10), (.50, .42, .08), .055, 1.1)]
    met(pap[0], 25.72, 17.0, 1., 1., .27, (.2, .3))
    L_, Pp = [[] for _ in lib], [[] for _ in pap]
    for _ in range(330):
        x = rng.uniform(-10, 108)
        y = berge(x) + rng.gauss(1.5, 2.6)
        L_[rng.randrange(4)].append(((x, y, max(.15, h(x, y)) + abs(rng.gauss(.4, .5))), (rng.gauss(0, 1), rng.gauss(0, 1), 0), (rng.gauss(0, .15), rng.gauss(0, .15), 1), rng.uniform(.9, 1.2)))
    for _ in range(260):
        x, y = rng.uniform(-10, 108), rng.uniform(-6, 21)
        Pp[rng.choice((0, 0, 1, 2, 3, 3))].append(((x, y, max(0, h(x, y)) + rng.uniform(.3, 2.2)), (rng.gauss(0, 1), rng.gauss(0, 1), 0), (rng.gauss(0, .5), rng.gauss(0, .5), 1), rng.uniform(.85, 1.2)))
    for k, p in enumerate(L_):
        B.essaim(f"libellules{k}", lib[k], p)
    for k, p in enumerate(Pp):
        B.essaim(f"papillons{k}", pap[k], p)
    mou, ger, abe = insecte("moustique"), insecte("gerris"), insecte("abeille")
    p = []
    for _ in range(34):                        # nuées dansant en colonnes au-dessus de l'eau
        x, y, z = rng.uniform(5, 100), rng.uniform(17, 42), rng.uniform(1.2, 2.6)
        p += [((x + rng.gauss(0, .28), y + rng.gauss(0, .28), z + rng.gauss(0, .5)), (rng.gauss(0, 1), rng.gauss(0, 1), 0), (0, 0, 1), rng.uniform(1., 1.6)) for _ in range(150)]
    B.essaim("moustiques", mou, p)
    B.essaim("gerris_", ger, [((x + rng.gauss(0, .4), y + rng.gauss(0, .4), .001), (rng.gauss(0, 1), rng.gauss(0, 1), 0), (0, 0, 1), rng.uniform(.9, 1.4)) for x, y in ((26.2, 17.7), (27, 18.5), (20, 21), (33, 34), (52, 22), (24, 19)) for _ in range(16)])
    B.essaim("abeilles", abe, [((x + rng.gauss(0, .9), y + rng.gauss(0, .5), z + rng.gauss(0, .3)), (rng.gauss(0, 1), rng.gauss(0, 1), 0), (0, 0, 1), 1.) for x, y, z in ((61.5, 24.6, .4), (42, 21, .8), (26, 17.4, .3), (70, 24.6, .7), (4, 12, 1.2)) for _ in range(22)])
    cri, cig = insecte("criquet"), insecte("cigale")
    met(cri, 25.55, 16.55, .8, 1.25, .30), met(cri, 29.4, 16.9, 1.3, 1., .565), met(cri, 53., 19.6, 2., 1., .50)
    for x, y in arbres[:10]:
        a = rng.uniform(0, 6.28)
        copie(cig.data, (x + .60 * math.cos(a), y + .60 * math.sin(a), rng.uniform(1.4, 2.)), a, 1.2, (0, -1.45))
    ar = araignee(rng)
    met(ar, 28.75, 17.6, .35, 1.1, 1.55), met(ar, 33.0, 35.2, .9, 1.2, 2.3), met(ar, 50.6, 6.9, 0., 1., 2.45)
    # chauves-souris : sorties au crépuscule seulement
    cs = [chauve_souris(b) for b in (.6, .1, -.5)]
    for k in range(3):
        o = B.essaim(f"nocturne_chauves{k}", cs[k], [((rng.uniform(15, 85), rng.uniform(12, 48), rng.uniform(4, 13)), (rng.gauss(0, 1), rng.gauss(0, 1), 0), (rng.gauss(0, .5), rng.gauss(0, .5), 1), rng.uniform(1., 1.4)) for _ in range(34)])
    # échassiers manquants : ibis, spatules, aigrette neigeuse, héron vert, bihoreau
    bl, ja, no, gr = (bpy.data.materials[n] for n in ("f_plume", "a_bec", "a_patte", "f_heron"))
    rose, orange, vert = B.mat_feuille("f_spatule", (.72, .22, .26), (.80, .42, .42), .15, .7), MA.mat_uni("a_orange", (.62, .16, .04), .4), B.mat_feuille("f_heronvert", (.05, .10, .09), (.20, .07, .04), .08, .7)
    E = [MA.echassier([bl, orange, orange], "guet", .68, "courbe"), MA.echassier([bl, orange, orange], "peche", .68, "courbe"), MA.echassier([rose, gr, orange], "peche", .85, "spatule"), MA.echassier([rose, gr, orange], "guet", .85, "spatule"), MA.echassier([bl, no, no], "guet", .66), MA.echassier([vert, no, ja], "guet", .45), MA.echassier([gr, no, ja], "guet", .62)]
    for k, x, d, r in ((0, 18.4, .5, 1.), (1, 19.1, .8, .4), (1, 17.7, .9, 1.6), (0, 87.5, .5, 1.), (1, 88.6, .7, 2.), (2, 12.3, 1.0, 1.1), (3, 11.4, .8, .5), (2, 10.6, 1.1, 2.), (2, 66.2, 1.0, 1.9), (3, 67.1, .8, 2.6), (4, 23.1, .55, 1.2), (4, 45.1, .6, 2.), (5, 27.6, .25, 1.4), (5, 60.9, .3, 2.2), (6, 39.4, .4, 1.8), (6, 25.3, .4, .8)):
        x, y = bd(x, d)
        copie(E[k].data, (x, y, max(-.2, h(x, y))), r)
    # aigrettes de la vue « brume » et vol au ras de l'eau
    G = next(m for m in bpy.data.meshes if m.name.startswith("oiseau"))
    copie(G, (35.9, 35.2, max(-.24, h(35.9, 35.2))), -.6, 1.1)
    V = [m for m in bpy.data.meshes if m.name.startswith("vol")]
    copie(V[0], (40.5, 38.0, 1.5), 2.8, 1.4, (.15, -.1))
    print("[bayou] faune :", {k: v for k, v in sorted(fait.items())}, flush=True)


# ------------------------------------------------------------------ complément : le reste des insectes et des bêtes du bayou
def coleo(c, u=.008, points=None, corne=0.):
    """Scarabée, coccinelle, gyrin : élytres bombés, tête, six pattes ; corne pour le dynaste."""
    M, n, k, V, C = Bete(), 16, 7, [], []
    for j in range(k):
        f = j / (k - 1) * math.pi / 2
        for a in np.linspace(0, 2 * math.pi, n, endpoint=False):
            V.append((u * .5 * math.cos(f) * math.cos(a) - .05 * u, u * .38 * math.cos(f) * math.sin(a), u * (.06 + .32 * math.sin(f))))
            q = points and math.sin(a * 3 + 1) * math.sin(f * 5) > .55
            C.append(points if q else (NOIR if abs(math.sin(a)) * math.cos(f) < .04 else c))
    M.plan(V, [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(k - 1) for i in range(n)], np.array(C, float), 1)
    M.boule((.46 * u, 0, .14 * u), .17 * u, NOIR if points else np.array(c) * .6)
    if corne:
        M.fil([(.5 * u, 0, .2 * u), (.8 * u, 0, .42 * u), (1.05 * u, 0, .40 * u)], [.06 * u, .035 * u, .012 * u], NOIR, 1, 6)
    for s in (-1, 1):
        for x in (.25, 0, -.25):
            M.fil([(x * u, s * .25 * u, .1 * u), (x * 1.4 * u, s * .52 * u, .16 * u), (x * 1.7 * u, s * .62 * u, 0)], [.03 * u, .022 * u, .01 * u], NOIR, 1, 4)
    return M.fini("coleo")


def longiligne(quoi):
    """Mante religieuse, phasme, sauterelle-feuille, mille-pattes, chenille, fourmi, guêpe, éphémère."""
    M = Bete()
    v, br_ = (.13, .32, .05), (.20, .12, .05)
    pat = lambda o, a, b, r, c: M.fil([o, a, b], [r, r * .8, r * .4], c, 1, 4)
    if quoi == "mante":
        M.fil([(-.045, 0, .018), (-.03, 0, .021), (-.01, 0, .022), (.0, 0, .024)], [.003, .0055, .005, .002], v, 1), M.fil([(0, 0, .024), (.018, 0, .036), (.026, 0, .043)], [.0018, .0019, .0014], v, 1), M.boule((.029, 0, .045), .003, v)
        for s in (-1, 1):
            M.boule((.030, s * .003, .047), .0014, (.35, .45, .1)), M.fil([(.024, s * .001, .040), (.034, s * .004, .030), (.040, s * .003, .043), (.043, s * .003, .034)], [.0014, .0017, .0013, .0005], v, 1, 6)
            for x in (-.004, -.014):
                pat((x, s * .002, .021), (x - .006, s * .018, .030), (x - .012, s * .024, 0), .0008, v)
            M.plan([(0, s * .001, .026), (-.025, s * .006, .026), (-.05, s * .003, .020), (-.03, 0, .024)], [(0, 1, 2, 3)], v)
    elif quoi == "phasme":
        M.fil([(-.05, 0, .012), (-.02, 0, .015), (.02, 0, .017), (.045, 0, .018)], [.0012, .0018, .0018, .0013], br_, 1, 6)
        for s in (-1, 1):
            for x in (.03, .005, -.01):
                pat((x, 0, .016), (x + .012 * (1 if x > 0 else -1), s * .02, .026), (x + .022 * (1 if x > 0 else -1), s * .034, 0), .0006, br_)
            M.fil([(.045, s * .001, .018), (.085, s * .012, .026)], [.0004, .0002], br_, 1, 3)
    elif quoi == "sauterelle":
        M.fil([(-.018, 0, .008), (0, 0, .010), (.012, 0, .011), (.017, 0, .010)], [.002, .004, .004, .002], v, 1)
        for s in (-1, 1):
            M.plan([(.012, s * .003, .016), (-.01, s * .006, .021), (-.034, s * .004, .015), (-.012, s * .005, .007)], [(0, 1, 2, 3)], (.15, .38, .06)), pat((-.002, s * .004, .009), (-.02, s * .011, .025), (-.027, s * .013, 0), .0011, v), pat((.008, s * .003, .009), (.012, s * .012, .013), (.015, s * .015, 0), .0007, v)
            M.fil([(.017, s * .001, .012), (.05, s * .02, .03)], [.0003, .0001], v, 1, 3)
    elif quoi == "millepattes":
        t = np.linspace(0, 1, 40)
        P = np.stack([.05 - .10 * t, .012 * np.sin(t * 7), np.full(40, .0035)], 1)
        M.fil(P, [.0022] + [.0032 if i % 2 else .0027 for i in range(38)] + [.0015], np.repeat(np.array([(.10, .03, .015) if i % 2 else (.35, .12, .03) for i in range(40)]), 8, 0), 1)
        for p in P[1:]:
            for s in (-1, 1):
                M.fil([p, p + [0, s * .006, -.003]], [.0004, .0002], (.4, .2, .05), 1, 3)
    elif quoi == "chenille":
        t = np.linspace(0, 1, 26)
        M.fil(np.stack([.025 - .05 * t, 0 * t, .005 + .002 * np.sin(t * 9)], 1), [.002] + [.0046 if i % 2 else .004 for i in range(24)] + [.002], np.repeat(np.array([[(.72, .55, .05), (.02, .02, .02), (.75, .72, .62)][i % 3] for i in range(26)]), 8, 0), 1)
    elif quoi in ("fourmi", "guepe"):
        u, c, d = (.005, (.22, .045, .012), (.10, .02, .01)) if quoi == "fourmi" else (.022, (.22, .05, .015), (.62, .40, .03))
        M.fil([(x * u, 0, .16 * u) for x in (-.5, -.35, -.18, -.08, .02, .15, .26, .32, .42, .5)], [u * q for q in (.02, .14, .13, .02, .06, .08, .03, .09, .10, .02)], np.repeat(np.array([c, d, c, c, c, d, c, c, c, c]), 8, 0), 1)
        for s in (-1, 1):
            for x in (.2, .12, .05):
                pat((x * u, 0, .14 * u), ((x + (x - .12) * 2) * u, s * .26 * u, .26 * u), ((x + (x - .12) * 4) * u, s * .4 * u, 0), .018 * u, d if quoi == "guepe" else c)
            if quoi == "guepe":
                M.plan([(.12 * u, s * .06 * u, .24 * u), (-.2 * u, s * .2 * u, .27 * u), (-.55 * u, s * .16 * u, .24 * u), (-.2 * u, s * .06 * u, .24 * u)], [(0, 1, 2, 3)], (.25, .14, .05), 2)
    elif quoi == "ephemere":
        M.fil([(-.012, 0, .008), (0, 0, .004), (.004, 0, .005)], [.0005, .0011, .0009], (.5, .42, .28), 1, 5)
        for s in (-1, 1):
            M.plan([(.001, 0, .005), (.003, s * .003, .018), (-.006, s * .004, .018), (-.004, s * .001, .007)], [(0, 1, 2, 3)], (.7, .7, .62), 2), M.fil([(-.012, 0, .008), (-.032, s * .006, .016)], [.0002, .0001], (.4, .35, .25), 1, 3)
    return M.fini(quoi)


def nid_guepes():
    """Nid de guêpes papetières : gâteau d'alvéoles ouvert, pendu par un pédoncule (attache en z = 0)."""
    M = Bete()
    M.fil([(0, 0, 0), (0, 0, -.02)], [.003, .003], (.15, .12, .09), 0, 6)
    for q in range(-6, 7):
        for r in range(-6, 7):
            x, y = .0075 * (q + r / 2), .0065 * r
            if x * x + y * y < .0018:
                z = -.022 - .004 * (1 - (x * x + y * y) / .0018)
                M.fil([(x, y, z), (x, y, z - .016), (x, y, z - .0155), (x, y, z - .006)], [.0042, .0042, .0034, .0034], (.30, .27, .22), 0, 6)
    return M.fini("nid")


def escargot(c=(.20, .13, .05), u=.045):
    """Ampullaire (pomacée) : coquille spiralée."""
    M, t = Bete(), np.linspace(0, 1, 70)
    a, r = t * 17, .30 * np.exp(-2.4 * t)
    P = np.stack([r * np.cos(a) * 1.0, r * np.sin(a) * .9, .34 + .5 * t - .1], 1) * u
    M.fil(P, r * .95 * u, np.where((np.sin(t * 60) > .6)[:, None], [[.10, .06, .03]], [list(c)]).repeat(12, 0), 1, 12)
    M.fil([(-.35 * u, 0, .04 * u), (0, 0, .07 * u), (.5 * u, 0, .06 * u), (.72 * u, 0, .1 * u)], [.03 * u, .16 * u, .13 * u, .05 * u], (.17, .13, .09), 1)
    for s in (-1, 1):
        M.fil([(.68 * u, s * .04 * u, .12 * u), (.86 * u, s * .13 * u, .3 * u)], [.018 * u, .008 * u], (.17, .13, .09), 1, 4)
    return M.fini("escargot")


def ponte():
    """Grappe d'oeufs roses de pomacée, collée aux tiges."""
    M, r = Bete(), random.Random(4)
    for k in range(110):
        a, z = k * 2.4, .045 * k / 110
        w = .009 * math.sin(math.pi * min(1, .15 + .8 * k / 110))
        M.boule((w * math.cos(a), w * math.sin(a), z), .0021 * r.uniform(.85, 1.1), (.80, .16, .28), 1)
    return M.fini("ponte")


def hirondelle(c, ventre, u=.16, bat=.5, colibri=False):
    M = Bete()
    M.corps([([(-.35 * u, 0, 0), (-.1 * u, 0, 0), (.15 * u, 0, .01 * u), (.32 * u, 0, .03 * u), (.42 * u, 0, .03 * u)], [.02 * u, .09 * u, .11 * u, .085 * u, .04 * u])], ou(lambda P: P[:, 2] < -.01 * u, ventre, uni(c, .3, 60)), .017 * u, 900, .07 * u, .3, 3)
    M.fil([(.42 * u, 0, .03 * u), ((.95 if colibri else .52) * u, 0, .02 * u)], [.02 * u, .004 * u], NOIR, 1, 6)
    for s in (-1, 1):
        n = 10
        A = [np.array([.15 * u - .45 * u * f * f, s * u * (.08 + (.5 if colibri else .95) * f * math.cos(bat)), .05 * u + u * .8 * f * math.sin(bat)]) for f in np.linspace(0, 1, n)]
        C = [a - [.26 * u * (1 - f) + .03 * u, 0, 0] for a, f in zip(A, np.linspace(0, 1, n))]
        M.plan(A + C, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], np.array(c) * .7, 2 if colibri else 0)
        M.plan([(-.3 * u, s * .02 * u, 0), (-.3 * u, s * .06 * u, 0), (-.75 * u, s * .2 * u, 0), (-.5 * u, s * .04 * u, 0)], [(0, 1, 2, 3)], np.array(c) * .7)
    return M.fini("hirondelle")


def poisson_rond(c, u=.18, barbes=False):
    """Crapet arlequin ou poisson-chat."""
    M = Bete()
    T = [((x * u, 0, 0), r * u) for x, r in ((-.42, .04), (-.25, .10), (0, .20), (.22, .19), (.38, .12), (.48, .03))]
    n = Bete()
    M.fil([p for p, _ in T], [r for _, r in T], c, 1, 12)
    for v in M.v:
        v[:, 1] *= .9 if barbes else .42
        v[:, 2] *= .6 if barbes else 1.25
    M.plan([(-.40 * u, 0, 0), (-.62 * u, .02 * u, .17 * u), (-.55 * u, 0, 0), (-.62 * u, .02 * u, -.17 * u)], [(0, 1, 2), (0, 2, 3)], np.array(c) * .7, 1), M.plan([(.2 * u, 0, .2 * u), (.05 * u, 0, .34 * u), (-.25 * u, 0, .24 * u), (-.2 * u, 0, .1 * u)], [(0, 1, 2, 3)], np.array(c) * .7, 1)
    for s in (-1, 1):
        M.boule((.33 * u, s * (.10 if barbes else .055) * u, .05 * u), .025 * u, NOIR)
        if barbes:
            for a in (.1, .3):
                M.fil([(.45 * u, s * .06 * u, 0), (.55 * u, s * (.15 + a * .4) * u, -.05 * u), (.45 * u, s * (.3 + a * .4) * u, -.1 * u)], [.008 * u, .006 * u, .002 * u], NOIR, 1, 4)
    return M.fini("poisson_rond")


def salamandre(u=.13):
    M = Bete()
    T = [([(-.6 * u, .08 * u, .03 * u), (-.3 * u, 0, .05 * u), (0, 0, .07 * u), (.25 * u, 0, .07 * u), (.38 * u, 0, .08 * u), (.5 * u, 0, .06 * u)], [.01 * u, .035 * u, .07 * u, .06 * u, .07 * u, .03 * u])]
    for s in (-1, 1):
        T += [([(x * u, s * .04 * u, .06 * u), ((x + .04) * u, s * .15 * u, .05 * u), ((x + .09) * u, s * .18 * u, .012 * u)], [.022 * u, .017 * u, .014 * u]) for x in (-.12, .2)]
    M.corps(T, lambda P: np.where((np.sin(P[:, 0] / u * 24 + np.sin(P[:, 1] / u * 9)) > .5)[:, None], [[.62, .60, .55]], [[.02, .02, .022]]), .012 * u, 0, lisse=2, mat=1)
    return M.fini("salamandre")


def fourmiliere(mat, rng):
    """Dôme de terre fine des fourmis de feu."""
    M, n, k = B.Maille(), 28, 9
    V = [(.22 * math.cos(a) * math.cos(f) ** .8 * (1 + .08 * math.sin(a * 3)), .20 * math.sin(a) * math.cos(f) ** .8, .14 * math.sin(f) + rng.uniform(-.004, .004)) for f in np.linspace(-.1, 1.5, k) for a in np.linspace(0, 6.283, n, endpoint=False)]
    M.ajoute(V, [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(k - 1) for i in range(n)] + [tuple(range((k - 1) * n, k * n))])
    return M.objet("fourmiliere", [mat])


def faune2(rng, arbres):
    """Deuxième vague : petites bêtes, insectes de nuit autour des lampes, poissons, passereaux, mammifères discrets, chat et chien de la maison."""
    matieres()
    h, copie, berge, essaim = B.hauteur, B.copie, B.berge, B.essaim
    bd = lambda x, d: (x, berge(x) + d)
    noms = []

    def met(ob, x, y, rot, e=1., z=None, penche=(0, 0)):
        copie(ob.data, (x, y, h(x, y) if z is None else z), rot, e, penche), noms.append(ob.data.name.split(".")[0])

    def nuee(nom, ob, P):
        if P:
            essaim(nom, ob, P)
            noms.append(nom)
    dirh = lambda: (rng.gauss(0, 1), rng.gauss(0, 1), 0)
    mante, phasme, saut, mille, chen, fourmi, guepe, ephe = (longiligne(q) for q in ("mante", "phasme", "sauterelle", "millepattes", "chenille", "fourmi", "guepe", "ephemere"))
    cocci, dyn, gyrin, hann = coleo((.45, .025, .01), .008, NOIR), coleo((.14, .15, .05), .038, None, 1.), coleo((.015, .017, .02), .007), coleo((.20, .10, .03), .02)
    # à portée de l'oeil : ponton, nénuphars, galerie
    met(mante, 29.38, 18.2, 2.4, 1.1, .565), met(phasme, 29.6, 17.2, .3, 1., .565), met(saut, 25.9, 17.55, .7, 1.1, .009), met(dyn, 29.5, 16.4, 1.5, 1.1, .56), met(dyn, 52.4, 19.2, 2., 1., .50), met(mille, 24.6, 13.4, .7), met(mille, 51.5, 12.5, .2)
    met(cocci, 26.2, 17.43, 1., 1., .010), met(cocci, 26.08, 17.5, 2.6, 1., .010), met(chen, 26.35, 17.24, .4, 1., .011)
    # nuées
    nuee("gyrins", gyrin, [((x + rng.gauss(0, .22), y + rng.gauss(0, .22), .0), dirh(), (0, 0, 1), rng.uniform(.8, 1.2)) for x, y in ((26.6, 18.2), (20.8, 21.6), (35, 34.4), (53.5, 23.4), (90, 21)) for _ in range(45)])
    nuee("ephemeres", ephe, [((rng.uniform(0, 100), rng.uniform(17, 45), abs(rng.gauss(.1, .9)) + .02), dirh(), (rng.gauss(0, .3), rng.gauss(0, .3), 1), rng.uniform(.8, 1.3)) for _ in range(900)])
    nuee("mouches", hann, [((x + rng.gauss(0, 1.2), y + rng.gauss(0, 1.2), abs(rng.gauss(.9, .5)) + .2), dirh(), (rng.gauss(0, .5), rng.gauss(0, .5), 1), .32) for x, y in ((29, 13), (52, 5), (16, 20), (45, 14), (90, 10), (8, 8)) for _ in range(30)])
    sable = MA.mat_uni("m_fourmiliere", (.24, .15, .08), .95)
    fo, P = fourmiliere(sable, rng), []
    for x, y in ((24.4, 13.2), (59.8, 13.6), (35.8, 11.8), (85.5, 13.5), (3.6, 13.8)):
        z = h(x, y)
        copie(fo.data, (x, y, z - .01), rng.uniform(0, 6))
        for _ in range(130):
            a, q = rng.uniform(0, 6.283), rng.random()
            if q < .6:
                f = rng.uniform(0, 1.3)
                p = (x + .215 * math.cos(a) * math.cos(f) ** .8, y + .20 * math.sin(a) * math.cos(f) ** .8, z - .006 + .14 * math.sin(f))
            else:                                 # colonne vers la berge
                p = (x + .3 * math.sin(q * 9), y + (q - .6) * 6, h(x + .3 * math.sin(q * 9), y + (q - .6) * 6) + .002)
            P.append((p, dirh(), (0, 0, 1), rng.uniform(.9, 1.3)))
    nuee("fourmis", fourmi, P)
    # guêpes papetières sous les galeries
    nid = nid_guepes()
    P = []
    for S, lx in ((MA.MAISONS[0], 5.6), (MA.MAISONS[1], -3.4), (MA.MAISONS[2], 5.2)):
        MA.regle(S)
        q = MA.vers_monde((lx, .8, MA.ZE - .045))
        copie(nid.data, q, 1., 1.3)
        P += [(q + Vector((rng.gauss(0, .035), rng.gauss(0, .035), -.05 - .01 * rng.random())), dirh(), (0, 0, -1), 1.) for _ in range(9)] + [(q + Vector((rng.gauss(0, .4), rng.gauss(0, .4), -abs(rng.gauss(.2, .25)))), dirh(), (0, 0, 1), 1.) for _ in range(8)]
    nuee("guepes", guepe, P)
    # escargots et pontes roses sur les tiges, chenilles, coccinelles et sauterelles dans les herbes de berge
    esc, pon = escargot(), ponte()
    PE, PP, PC, PS, PK, PM = [], [], [], [], [], []
    for _ in range(420):
        x = rng.uniform(-10, 108)
        y = berge(x) + rng.gauss(.15, .5)
        z = max(0, h(x, y))
        u = rng.random()
        if u < .16:
            PE.append(((x, y, z + .004), dirh(), (0, 0, 1), rng.uniform(.6, 1.2)))
        elif u < .34:
            PP.append(((x, y, z + rng.uniform(.1, .35)), dirh(), (0, 0, 1), rng.uniform(.8, 1.3)))
        elif u < .55:
            PC.append(((x, y - 1, max(z, h(x, y - 1)) + rng.uniform(.08, .5)), dirh(), (rng.gauss(0, 1), rng.gauss(0, 1), .6), 1.))
        elif u < .72:
            PS.append(((x, y - 1.2, h(x, y - 1.2) + rng.uniform(.1, .5)), dirh(), (rng.gauss(0, .5), rng.gauss(0, .5), 1), 1.))
        elif u < .84:
            PK.append(((x, y - .6, max(0, h(x, y - .6)) + rng.uniform(.1, .4)), dirh(), (rng.gauss(0, 1), rng.gauss(0, 1), .4), 1.))
        else:
            PM.append(((x, y - 1.5, h(x, y - 1.5) + rng.uniform(.2, .6)), dirh(), (rng.gauss(0, .3), rng.gauss(0, .3), 1), 1.))
    nuee("escargots", esc, PE), nuee("pontes", pon, PP), nuee("coccinelles", cocci, PC), nuee("sauterelles", saut, PS), nuee("chenilles", chen, PK), nuee("mantes", mante, PM)
    # papillons de nuit, dont le papillon-lune, autour de chaque lanterne : du crépuscule à l'aube
    lune, noct = papillon((.42, .62, .40), (.55, .60, .42), .11, .25, True), papillon((.30, .22, .13), (.17, .12, .07), .04, .3)
    L = [o.location.copy() for o in bpy.data.objects if o.name.startswith("lampe_")]
    nuee("nocturne_papillons", noct, [(p + Vector((rng.gauss(0, .28), rng.gauss(0, .28), rng.gauss(-.02, .2))), dirh(), (rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)), rng.uniform(.5, 1.2)) for p in L for _ in range(16)])
    nuee("nocturne_lunes", lune, [(p + Vector((rng.gauss(0, .5), rng.gauss(.3, .4), rng.gauss(0, .3))), dirh(), (rng.gauss(0, .6), rng.gauss(0, .6), 1), 1.) for p in L[::2]] + [((rng.uniform(0, 95), rng.uniform(10, 30), rng.uniform(.8, 3)), dirh(), (0, 0, 1), 1.) for _ in range(14)])
    # oiseaux : colibris, hirondelles, paruline orangée, sterne, cormoran, dindons, grèbes
    col = hirondelle((.03, .20, .06), (.55, .53, .48), .075, .7, True)
    for x, y, z, r in ((61.2, 24.3, .55, 2.), (45.6, 13.4, 1.0, .4), (4.5, 11.8, 1.2, 1.), (26.6, 14.2, .95, -.6), (96.6, 12, 1.1, 2.)):
        met(col, x, y, r, 1., z, (0, -.6))
    hir = [hirondelle((.03, .05, .13), (.42, .17, .07), .17, b) for b in (.7, 0., -.5)]
    for k in range(3):
        nuee(f"hirondelles{k}", hir[k], [((rng.uniform(0, 100), rng.uniform(17, 34), abs(rng.gauss(0, 3)) + .5), dirh(), (rng.gauss(0, .4), rng.gauss(0, .4), 1), rng.uniform(.9, 1.1)) for _ in range(9)])
    paru = oiseau("paruline_orangee", .14, ou(lambda P: P[:, 0] < -.005, (.10, .13, .16), uni((.72, .44, .02), .2)), .09, NOIR, .4, aile=uni((.13, .17, .21), .2))
    mesa = oiseau("mesange", .12, ou(lambda P: P[:, 2] > .095, (.02, .02, .02), uni((.42, .40, .36), .2)), .05, NOIR, .45)
    tour = oiseau("tourterelle", .31, uni((.32, .24, .18), .25), .055, NOIR, .6, 0, .45, 1.)
    dinde = oiseau("dindon_sauvage", 1.05, ou(lambda P: P[:, 0] > .33, (.40, .16, .16), uni((.075, .045, .03), .6)), .04, (.45, .35, .2), .45, 0, .5, 1.15, patte=.42, cpat=(.35, .15, .1))
    corm = oiseau("cormoran", .8, uni((.02, .022, .02), .3), .09, (.45, .3, .05), .3, 0, 1.15, .85, patte=.08)
    becas = oiseau("becassine", .27, lambda P: np.where((np.sin(P[:, 0] * 150 + P[:, 1] * 90) > .2)[:, None], [[.40, .30, .18]], [[.11, .07, .04]]), .26, (.3, .22, .13), .2, 0, .45, 1.1, patte=.3)
    gobe = oiseau("moqueur", .25, ou(lambda P: P[:, 2] < .13, (.62, .60, .56), uni((.24, .24, .24), .2)), .06, NOIR, .6)
    for ob, x, y, z, r in ((paru, 33.0, 21.8, 1.62, .6), (paru, 44.2, 27.3, .5, 2.), (mesa, 31.7, 18.0, 1.62, 1.8), (mesa, 60.2, 6.2, 4.56, .4), (gobe, 13.4, 3.9, 3.95, 1.1), (corm, 47.6, 25.0, .30, 2.4), (corm, 73.4, 27., .1, 1.2)):
        met(ob, x, y, r, 1., z)
    for ob, x, y, r in ((tour, 46.3, 14.1, .5), (tour, 46.7, 14.5, 1.9), (tour, 15.2, 12.8, 2.), (dinde, 38.8, 9.6, 2.), (dinde, 37.7, 10.5, 1.3), (dinde, 77.4, 10.4, 2.5), (becas, *bd(19.6, .1), 1.7), (becas, *bd(59.2, .1), .8)):
        met(ob, x, y, r)
    # poissons visibles sous la surface et qui sautent, grenouilles de plus, salamandres, tortue-alligator
    cra, chat_, mul = poisson_rond((.10, .16, .12), .19), poisson_rond((.09, .08, .06), .55, True), poisson_rond((.35, .37, .36), .36)
    for x, y, r, e in ((27.1, 17.9, .4, 1.), (26.7, 18.1, 1.1, .8), (27.4, 17.6, 2., .9), (25.3, 18.3, .3, 1.), (53.4, 20.6, 1., 1.), (53.9, 20.4, 1.6, .9), (20.4, 20.8, 2., 1.)):
        met(cra, x, y, r, e, -.09)
    met(chat_, 31.6, 20.6, .6, 1., -.16), met(chat_, 52.6, 22.8, 2.4, 1., -.15), met(mul, 47., 27.5, 2.8, 1., .34, (.3, -.75)), met(mul, 98., 27., .6, 1., .30, (.2, -.7))
    sal, cra_ = salamandre(), grenouille((.15, .10, .055), (.45, .38, .26), .085)
    met(sal, 24.1, 12.0, .5), met(sal, 44.4, 11.6, 2.), met(cra_, 50.7, 12.9, 1.4), met(cra_, 23.2, 14.6, 2.2)
    r2 = grenouille((.13, .34, .035), (.55, .58, .40), .05)
    nuee("rainettes", r2, [((x, y, z), dirh(), (0, 0, 1), rng.uniform(.8, 1.15)) for x, y, z in ((rng.uniform(16, 21), rng.uniform(19.4, 21.8), .008) for _ in range(14))] + [((26 + rng.gauss(0, .8), 17.6 + rng.gauss(0, .5), .008), dirh(), (0, 0, 1), 1.) for _ in range(6)])
    T = next(m for m in bpy.data.meshes if m.name.startswith("tortue"))
    copie(T, (*bd(28.9 - 3.2, .2), .0), 1.2, 2.6), copie(T, (*bd(18.9, -.3), h(*bd(18.9, -.3))), 1.6, 1.4), copie(T, (30.9, 24.0, -.05), 2., 1.2)
    # mammifères : chat et chien de la maison, renard, coyote, vison, mouffette, sanglier
    roux = (.38, .17, .05)
    chat = quadrupede("chat", .30, .27, .075, (.07, .07), .046, .018, (.04, .018), [(0, .02, .018), (-.08, .10, .016), (-.10, .22, .014), (-.05, .30, .010)], .012, lambda P: np.where((np.sin(P[:, 0] * 95 + P[:, 2] * 20) > .3)[:, None], [[.22, .10, .035]], [[.48, .27, .11]]), 14000, .018)
    chien = quadrupede("chien_catahoula", .58, .56, .125, (.16, .14), .075, .09, (.07, .035), [(0, .04, .024), (-.12, .10, .018), (-.22, .22, .010)], .02, lambda P: np.where((np.sin(P[:, 0] * 23) * np.sin(P[:, 2] * 31 + P[:, 1] * 27) > .25)[:, None], [[.03, .03, .035]], [[.30, .29, .29]]), 17000, .016)
    ren = quadrupede("renard_gris", .46, .36, .09, (.12, .09), .058, .07, (.06, .024), [(0, 0, .035), (-.16, -.06, .055), (-.34, -.12, .03)], .013, ou(lambda P: P[:, 2] < .2, roux, uni((.23, .22, .21), .5)), 16000, .03)
    coy = quadrupede("coyote", .68, .60, .13, (.18, .13), .075, .11, (.09, .03), [(0, 0, .04), (-.10, -.12, .055), (-.17, -.28, .03)], .019, ou(lambda P: P[:, 2] < .32, (.36, .24, .14), uni((.25, .20, .15), .6)), 19000, .04)
    vis = quadrupede("vison", .34, .12, .042, (.07, .03), .032, .022, (.012, .010), [(0, 0, .02), (-.12, -.02, .022), (-.2, -.04, .008)], .009, uni((.06, .03, .016), .3), 10000, .014, .02)
    mouf = quadrupede("mouffette", .30, .22, .078, (.08, .01), .042, .04, (.016, .012), [(0, .02, .03), (-.06, .14, .05), (-.12, .26, .05), (-.2, .30, .025)], .012, ou(lambda P: (np.abs(P[:, 1]) < .028) & (P[:, 2] > .17), (.72, .70, .66), (.015, .014, .014)), 15000, .05)
    san = quadrupede("sanglier", .95, .72, .23, (.22, -.04), .13, .24, (.09, .04), [(0, .02, .02), (-.06, -.10, .012), (-.05, -.2, .014)], .03, uni((.045, .035, .028), .5, 8), 22000, .06, .05, nez=(.16, .09, .07))
    MA.regle(MA.MAISONS[0])
    q = MA.vers_monde((-1.9, .9, .1))
    copie(chat.data, q, 1.2), noms.append("chat")
    q = MA.vers_monde((1.6, -1.6, 0))
    met(chien, q.x, q.y, 1.9), met(ren, 41.4, 13.4, 2.6), met(coy, 33.5, -4.5, 1.), met(vis, *bd(16.2, -.1), .6), met(mouf, 73.5, 12.4, 2.4), met(san, 24.5, -4.6, .8), met(san, 23.2, -5.4, .5, .45), met(san, 23.9, -5.9, .9, .4)
    print("[bayou] faune, suite :", len(set(noms)), "sortes :", sorted(set(noms)), flush=True)


def lampe_tempete(crochet=True):
    """Lampe tempête à pétrole : réservoir, globe de verre, cage, anse. Origine au fond du réservoir ; 32 cm."""
    M = MA.Bati()
    M.tourne(0, 0, [(0, .06), (.004, .066), (.045, .066), (.06, .045), (.066, .03), (.085, .03), (.09, .045), (.095, .02)], 0, 20)
    M.tourne(0, 0, [(.205, .036), (.21, .05), (.225, .046), (.24, .03), (.262, .032), (.27, .012)], 0, 18)
    M.tourne(0, 0, [(.095, .032), (.125, .050), (.16, .052), (.19, .042), (.205, .034)], 2, 20)
    M.tourne(0, 0, [(.098, .004), (.112, .011), (.132, .008), (.155, .0012)], 1, 8)
    for s in (-1, 1):
        M.tube([(s * .055, 0, .05), (s * .078, 0, .08), (s * .080, 0, .20), (s * .035, 0, .245)], [.006] * 4, 7, 0)
    if crochet:
        a = np.linspace(0, math.pi, 13)
        M.tube([(.078 * math.cos(q), 0, .20 + .125 * math.sin(q)) for q in a], [.0022] * 13, 5, 0)
    return M.objet("lampe_tempete", [bpy.data.materials["m_fer"], bpy.data.materials["lanterne"], bpy.data.materials["m_verre"]])


def lanternes(rng):
    """Lampes tempête là où l'on vit : potences des chemins, ponton, débarcadère, barques, marches ; plus deux feux de pêcheurs au loin."""
    T, k = lampe_tempete(), 0
    fer = bpy.data.materials["m_fer"]

    def lampe(x, y, z, w=5.):
        nonlocal k
        k += 1
        B.copie(T.data, (x, y, z), rng.uniform(0, 6))
        L = bpy.data.lights.new(f"lampe_t{k}", "POINT")
        L.color, L.shadow_soft_size = (1., .52, .20), .03
        o = B.pose(bpy.data.objects.new(f"lampe_t{k}", L))
        o.location, o["watts"] = (x, y, z + .125), w

    def potence(x, y, r):
        z = B.hauteur(x, y)
        c, s = math.cos(r), math.sin(r)
        M = B.Maille()
        M.tube([(x, y, z - .3), (x, y, z + 1.35), (x + .05 * c, y + .05 * s, z + 1.52), (x + .16 * c, y + .16 * s, z + 1.58), (x + .27 * c, y + .27 * s, z + 1.52), (x + .28 * c, y + .28 * s, z + 1.46)], [.011] * 6, 8)
        B.pose(M.objet("potence", [fer]))
        lampe(x + .28 * c, y + .28 * s, z + 1.135, 6.)
    for x, y, r in ((50.6, 12.6, 0.), (53.4, 9.4, 3.1), (50.8, 6.9 + 8.6, 0.), (31.9, 11.8, 3.), (29.2, 14.2, 0.), (89.6, 13.2, 1.), (95.4, 10.6, 2.), (3.2, 12.8, .4), (9.4, 13.4, 2.6)):
        potence(x, y, r)
    y = B.berge(30.5)
    for d, s in ((.4, -1.), (2.6, 1.), (4.4, -1.)):
        lampe(30.5 + s * 1.05, y + d, .565)
    # proue des barques, premier palier, tronc du grand cyprès
    lampe(41.2, 33.3, .33, 7.), lampe(37.9, 34.5, .18, 3.)
    lampe(54.0, B.berge(52) + 3.2, .40)
    # pêcheurs lointains : deux points chauds dans la brume
    for x, y in ((22., 58.), (30.5, 74.), (70., 45.)):
        lampe(x, y, .9, 16.)


def lisse_ligne(P, n=26):
    """Courbe de Catmull-Rom par les points P."""
    P = [np.asarray(p, float) for p in P]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    R = []
    for f in np.linspace(0, len(P) - 3 - 1e-6, n):
        i, t = int(f), f % 1
        a, b, c, d = P[i:i + 4]
        R.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return R


ROBES = {"f_plume": ((.80, .80, .77),) * 3, "f_heron": ((.19, .235, .30), (.40, .37, .34), (.09, .11, .15)), "f_spatule": ((.78, .36, .40), (.78, .70, .66), (.62, .07, .13)), "f_heronvert": ((.07, .115, .10), (.24, .07, .035), (.04, .075, .07))}
BECS = {"a_bec": (.75, .38, .03), "a_orange": (.62, .16, .04), "a_patte": (.02, .02, .018), "f_heron": (.30, .31, .27)}


def echassier(mats, pose_, ech=1., bec="droit"):
    """Héron, aigrette, ibis ou spatule : corps fondu, plumes en écailles, rémiges, aigrettes du dos et du jabot. Bec vers +x, pattes au sol en z = 0."""
    matieres()
    M = Bete(int(ech * 100) + len(pose_) + len(bec))
    dos, cou_, aile = ROBES[mats[0].name.split(".")[0]]
    cb, cp = BECS[mats[1].name.split(".")[0]], BECS[mats[2].name.split(".")[0]]
    if pose_ == "guet":
        cou = [(.17, .70), (.235, .755), (.262, .83), (.225, .905), (.178, .965), (.178, 1.03), (.222, 1.075), (.272, 1.082)]
        d = np.array([.985, 0, -.17])
    else:
        cou = [(.17, .70), (.255, .765), (.345, .785), (.43, .752), (.492, .68), (.535, .595), (.565, .535)]
        d = np.array([.50, 0, -.866])
    L = lisse_ligne([(x, 0, z) for x, z in cou])
    ep = np.interp(np.linspace(0, 1, 26), [0, .12, .35, .7, .9, 1], [.050, .034, .0215, .0175, .0195, .023])
    o = L[-1]
    T = [([(-.27, 0, .515), (-.20, 0, .545), (-.10, 0, .585), (.01, 0, .625), (.10, 0, .66), (.17, 0, .70)], [.014, .046, .078, .092, .080, .050]), (L, list(ep)), ([o - d * .018, o + d * .012, o + d * .045, o + d * .062], [.021, .0245, .018, .010])]
    for q in (1, -1):
        T.append(([(-.01, q * .035, .57), (.005, q * .037, .50), (.018, q * .037, .42)], [.040, .026, .010]))
    teinte = ou(lambda P: ((P[:, 0] > .19) | (P[:, 2] > .72)), uni(cou_, .10, 40), uni(dos, .12, 25))
    M.corps(T, teinte, .0062, 7000, .030, .21, 3, (-.93, 0, -.36))
    # ailes repliées : trois rangs de couvertures puis rémiges
    for q in (1, -1):
        for rang, (n, l, w) in enumerate(((9, .10, .021), (10, .15, .023), (12, .23, .021))):
            for k in range(n):
                f = k / (n - 1)
                a = np.array([.115 - .055 * rang - .16 * f, q * (.083 + .006 * (2 - rang) - .022 * f), .69 - .020 * rang - .075 * f - .010 * rang])
                e, h_ = np.array([-.92, -q * .07, -.36 + .05 * rang]), np.array([-.30, q * .22, .92])
                V = [a + h_ * w, a + e * l * .55 + h_ * w * 1.05, a + e * l, a + e * l * .55 - h_ * w * 1.05, a - h_ * w]
                M.plan(V, [(0, 1, 2, 3, 4)], np.array(aile if rang == 2 else dos) * M.r.uniform(.84, 1.08))
    for k in range(-4, 5):                    # queue
        e, w = np.array([-.88, k * .05, -.44]), np.array([0, .017, 0])
        a = np.array([-.22, k * .006, .545])
        M.plan([a - w * .5, a + w * .5, a + e * .13 + w, a + e * .145, a + e * .13 - w], [(0, 1, 2, 3, 4)], np.array(aile) * M.r.uniform(.85, 1.05))
    if bec == "droit":                        # plumes vaporeuses du dos et du jabot
        for k in range(46):
            jab = k > 30
            a = np.array([.235, M.r.normal(0, .010), .80 - .0035 * (k - 30)]) if jab else np.array([-.03 - .10 * M.r.random(), M.r.normal(0, .035), .665 - .02 * M.r.random()])
            l = M.r.uniform(.05, .10) if jab else M.r.uniform(.16, .27)
            e = np.array([.12, M.r.normal(0, .1), -1.]) if jab else np.array([-.90, M.r.normal(0, .10), -.30])
            M.fil([a, a + e * l * .5, a + e * l + [0, 0, -l * .16]], [.0016, .0011, .0003], np.array(cou_ if jab else dos) * 1.02, 0, 3)
        if mats[0].name.startswith("f_heron"):          # huppe noire du héron
            for q in (1, -1):
                M.fil([o + [.01, q * .015, .018], o + [-.05, q * .014, .022], o + [-.13, q * .008, -.012]], [.006, .005, .001], (.02, .025, .04), 0, 5)
    # bec, oeil, lores
    if bec == "courbe":
        M.fil(lisse_ligne([o + d * .050, o + d * .10 + [0, 0, .002], o + d * .15 + [0, 0, -.014], o + d * .187 + [0, 0, -.046]], 12), np.linspace(.0105, .0022, 12), cb, 1, 10)
    elif bec == "spatule":
        w = np.array([0, 1., 0])
        for dz in (0, .005):
            V = [o + d * (.05 + .17 * f) + w * q * g + [0, 0, dz] for f, g in ((0, .012), (.3, .009), (.6, .010), (.78, .022), (.92, .026), (1, .014)) for q in (-1, 1)]
            M.plan(V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(5)], cb, 1)
    else:
        M.fil([o + d * .048, o + d * .09, o + d * .14, o + d * .185], [.0115, .0088, .0052, .0007], cb, 1, 10)
        M.fil([o + d * .050 + [0, 0, .0004], o + d * .175], [.0118, .0012], np.array(cb) * .55, 1, 4)
    h_ = np.cross(d, [0, 1, 0])
    for q in (1, -1):
        M.boule(o + d * .030 + [0, q * .0195, 0] - h_ * .005, .0062, (.75, .55, .08)), M.boule(o + d * .031 + [0, q * .0235, 0] - h_ * .005, .0036, NOIR)
        a = .03 if q > 0 else -.05            # pattes : tibia, genou noueux, tarse, quatre doigts et griffes
        M.fil([(.016, q * .037, .44), (.024 + a * .5, q * .036, .315), (.026 + a * .5, q * .036, .30), (.022 + a * .5, q * .036, .285), (a, q * .036, .018)], [.0085, .0068, .0105, .0070, .0062], cp, 1, 9)
        for t in (-.55, 0, .55, 3.14):
            r_ = .062 if t == 3.14 else .085
            M.fil([(a, q * .036, .013), (a + r_ * .5 * math.cos(t), q * .036 + r_ * .5 * math.sin(t), .009), (a + r_ * math.cos(t), q * .036 + r_ * math.sin(t), .003)], [.0055, .0042, .0012], cp, 1, 6)
    ob = M.fini("oiseau")
    ob.data.transform(__import__("mathutils").Matrix.Scale(ech, 4))
    return ob


# ------------------------------------------------------------------ bêtes sculptées (bayou_anatomie) à la place des premières versions
import bayou_anatomie as AN  # noqa: E402
import bayou_menues as ME  # noqa: E402

AN.DENSITE = .45                         # bêtes copiées dans la scène : moins de poils, un peu plus larges


def quadrupede(nom, *a, **k):
    return AN.ESPECES[nom]()


def grenouille(c, ventre, taille=.06):
    if c[1] < c[0]:
        return AN.grenouille(c, ventre, taille, False, True)
    return AN.grenouille(c, ventre, taille, taille < .07)


def lezard(c, taille=.16):
    o = AN.lezard((.10, .27, .028), taille)
    o.data.name = "anole"
    return o


def salamandre(u=.13):
    o = AN.lezard((.022, .022, .028), u, (.55, .56, .58))
    o.data.name = "salamandre"
    return o


oiseau, echassier, rapace, serpent, anhinga, pelican, canard, hirondelle = AN.oiseau, AN.echassier, AN.rapace, AN.serpent, AN.anhinga, AN.pelican, AN.canard, AN.hirondelle


def insecte(quoi):
    return {"criquet": ME.insecte_criquet, "moustique": ME.moustique, "gerris": ME.gerris}.get(quoi, lambda: ME.insecte_volant(quoi))()


def longiligne(quoi):
    return ME.hymenoptere(quoi) if quoi in ("fourmi", "guepe") else getattr(ME, quoi)()


araignee, escargot = ME.araignee, ME.escargot
libellule, papillon, coleo, crustace, poisson, poisson_rond, chauve_souris = ME.libellule, ME.papillon, ME.coleo, ME.crustace, ME.poisson, ME.poisson_rond, ME.chauve_souris
