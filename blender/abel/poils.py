"""Cheveux, barbe, moustache et sourcils d'Abel : implantés là où la planche 07 montre des poils, orientés comme sur l'image.

Deux versions tirées des mêmes guides : brins (« abel_brins_* », objets Curves, pour les gros plans et le groom Unreal) et cartes
(« abel_cartes_* », pour le jeu et le GLB)."""
import math

import bpy
import numpy as np
from mathutils import Vector

import t_commun as C
import t_poils
import tetes_mh
import visage as Vz
from corps import SEMELLE

V = Vector


def doux(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unit(a):
    return a / (np.linalg.norm(a, axis=-1, keepdims=True) + 1e-9)


class Tete:
    """Tête posée : tirage de racines, lecture des planches en tout point."""

    def __init__(self, P):
        ob = P["tete"]
        self.s, self.dz, self.oy = P["calage"]
        self.surf = C.Surface(ob)
        me = ob.data
        me.calc_loop_triangles()
        co = np.array([v.co for v in me.vertices])
        no = np.array([v.normal for v in me.vertices])
        t = np.array([x.vertices[:] for x in me.loop_triangles])
        self.tri, self.nor = co[t], no[t]
        self.aire = np.linalg.norm(np.cross(self.tri[:, 1] - self.tri[:, 0], self.tri[:, 2] - self.tri[:, 0]), axis=1)
        q = self.avant(co)
        self.cale = Vz.cale_profil(q, self.oy)
        px = Vz.lit("07_COULEUR_VISAGE.png")
        self.F, self.G = Vz.tuile(px, 2, 2), Vz.tuile(px, 1026, 2)
        self.fl = [np.stack([Vz.flou(t[..., k], 2) for k in range(3)], -1) for t in (self.F, self.G)]
        self.dir = [self.tenseur(t.mean(2)) for t in (self.F, self.G)]

    def avant(self, p):
        return (np.asarray(p) - (0, 0, self.dz + SEMELLE)) / self.s

    @staticmethod
    def tenseur(g):
        g = Vz.flou(g, 1)
        gy, gx = np.gradient(g)
        a, b, c = Vz.flou(gx * gx, 5), Vz.flou(gx * gy, 5), Vz.flou(gy * gy, 5)
        th = .5 * np.arctan2(2 * b, a - c) + math.pi / 2          # le long du poil
        coh = np.sqrt((a - c) ** 2 + 4 * b * b) / (a + c + 1e-7)
        return np.stack([np.cos(2 * th), np.sin(2 * th), coh], -1)

    def pixels(self, p, n):
        q = self.avant(p)
        u, v = q[:, 0] / Vz.PXF + Vz.UF, (Vz.YEUX_Z - q[:, 2]) / Vz.PXF + Vz.VF
        pu, pv = self.cale(q[:, 1], q[:, 2])
        return u, v, pu, pv, Vz.poids_vues(n, q, self.oy)

    def couleur(self, p, n):
        u, v, pu, pv, w = self.pixels(p, n)
        w = w[:, None]
        return Vz.echantillonne(self.fl[0], u, v) * w + Vz.echantillonne(self.fl[1], pu, pv) * (1 - w)

    def champ(self, p, n, prior):
        """Direction du poil lue sur l'image, orientée comme `prior`."""
        u, v, pu, pv, w = self.pixels(p, n)
        f, g = Vz.echantillonne(self.dir[0], u, v), Vz.echantillonne(self.dir[1], pu, pv)
        a, b = .5 * np.arctan2(f[:, 1], f[:, 0]), .5 * np.arctan2(g[:, 1], g[:, 0])
        z = np.zeros(len(p))
        df = np.stack([np.cos(a), z, -np.sin(a)], 1)
        dg = np.stack([z, np.cos(b), -np.sin(b)], 1)
        res = []
        for d, coh in ((df, f[:, 2]), (dg, g[:, 2])):
            d = unit(d - n * (d * n).sum(1, keepdims=True))
            d *= np.where((d * prior).sum(1, keepdims=True) < 0, -1, 1)
            res.append(d * np.clip(coh * 1.6, 0, 1)[:, None])
        w = w[:, None]
        return res[0] * w + res[1] * (1 - w)

    def tire(self, n, garde, rng):
        ok, nn = [], []
        k = 0
        while k < n:
            i = rng.choice(len(self.tri), n * 6, p=self.aire / self.aire.sum())
            a, b = rng.random(len(i)), rng.random(len(i))
            f = a + b > 1
            a[f], b[f] = 1 - a[f], 1 - b[f]
            L = np.stack([1 - a - b, a, b], 1)[..., None]
            p, no = (self.tri[i] * L).sum(1), unit((self.nor[i] * L).sum(1))
            g = garde(p, no)
            g = rng.random(len(g)) < g
            ok.append(p[g])
            nn.append(no[g])
            k += g.sum()
            if not g.any():
                break
        return np.concatenate(ok)[:n], np.concatenate(nn)[:n]


def pousse(T, p, n, prior, long, seg, pied, volume, gravite, image, onde=0.0, periode=.045, rng=None, tombe=None):
    """Fait pousser les guides ensemble : (guides, seg + 1, 3) points et normales de la peau."""
    m = len(p)
    q = p.copy()
    d = unit(prior - n * (prior * n).sum(1, keepdims=True))
    pts, nors = [p - n * .0008], [n]
    ds = (long / seg)[:, None]
    ph = p[:, 2] * 60 + p[:, 1] * 35 + p[:, 0] * 20 + rng.uniform(-.8, .8, m)
    nn = n
    for i in range(1, seg + 1):
        t = i / seg
        c = T.champ(q, nn, d)
        d = unit(d * (1 - image * .5) + c * image * .5 + np.array((0, 0, -1)) * (gravite * t)[:, None])
        q = q + d * ds
        h = pied + volume * math.sin(math.pi * min(t * .8, 1)) ** .8
        for k in range(m):
            loc, no, _ = T.surf.proche(q[k])
            no = V(no)
            e = (V(q[k]) - loc).dot(no)
            if e < h[k]:
                q[k] = q[k] + np.array(no) * (h[k] - e)
            elif e > h[k] + .004 and t < .75:
                q[k] = q[k] - np.array(no) * (e - h[k]) * .3
            nn[k] = no
        nn = unit(nn)
        cote = unit(np.cross(d, nn))
        a = 2 * math.pi * t * long / periode + ph
        amp = (onde * min(1, t * 1.7))[:, None]
        pts.append(q + cote * amp * np.sin(a)[:, None] + nn * amp * (.5 * np.cos(a) + .4)[:, None])
        nors.append(nn.copy())
    return np.stack(pts, 1), np.stack(nors, 1)


def brins(nom, G, N, par, rayon0, rayon1, epais, coul, rng, mat, frise=.0006):
    """Brins autour de chaque guide, resserrés vers la pointe. G : (m, k, 3)."""
    m, k, _ = G.shape
    t = np.linspace(0, 1, k)
    tan = unit(np.gradient(G, axis=1))
    A = unit(np.cross(tan, N))
    B = np.cross(A, tan)
    th, r = rng.uniform(0, 2 * math.pi, (m, par)), np.sqrt(rng.random((m, par)))
    ray = (rayon0 * (1 - t) + rayon1 * t)[None, None, :, None]
    f1, f2 = rng.uniform(0, 6.3, (m, par, 1)), rng.uniform(1.5, 4, (m, par, 1))
    fr = (frise * t * np.sin(f1 + f2 * t * 6.3))[..., None]
    dev = rng.normal(0, 1, (m, par, 2))[:, :, None] * frise * 1.6 * (t ** 2)[None, None, :, None]
    P = G[:, None] + A[:, None] * ((np.cos(th) * r)[..., None, None] * ray + fr + dev[..., :1]) + B[:, None] * ((np.sin(th) * r)[..., None, None] * ray * .6 + dev[..., 1:])
    P = P.reshape(m * par, k, 3)
    # longueurs inégales
    lg = rng.uniform(.68, 1.0, (m * par, 1))
    s = t[None] * lg * (k - 1)
    i = np.minimum(s.astype(int), k - 2)
    f = (s - i)[..., None]
    P = np.take_along_axis(P, i[..., None], 1) * (1 - f) + np.take_along_axis(P, (i + 1)[..., None], 1) * f
    cu = bpy.data.hair_curves.new(nom)
    cu.add_curves([k] * (m * par))
    cu.attributes["position"].data.foreach_set("vector", P.astype(np.float32).ravel())
    ra = np.tile(epais * (1 - .75 * t ** 3), m * par)
    (cu.attributes.get("radius") or cu.attributes.new("radius", "FLOAT", "POINT")).data.foreach_set("value", ra.astype(np.float32))
    c = np.repeat(coul, par, 0) * rng.uniform(.6, 1.3, (m * par, 1))
    a = cu.attributes.new("couleur", "FLOAT_COLOR", "CURVE")
    a.data.foreach_set("color", np.hstack([np.clip(c, 0, 1), np.ones((len(c), 1))]).astype(np.float32).ravel())
    cu.materials.append(mat)
    o = bpy.data.objects.new(nom, cu)
    bpy.context.scene.collection.objects.link(o)
    return o


CHAPEAU_Y, CHAPEAU_H, CHAPEAU_PENTE = .010, .008, math.radians(15)      # assise du chapeau : relevé devant, plus bas sur la nuque (planche 07)


def bord(T, y):
    """Hauteur du bord du chapeau à la profondeur y."""
    return T.s * Vz.YEUX_Z + T.dz + SEMELLE + CHAPEAU_H - math.tan(CHAPEAU_PENTE) * (np.asarray(y) - CHAPEAU_Y)


def sous_chapeau(T, G):
    """Mèches plantées sous le bord : les seules visibles avec le chapeau."""
    return G[:, 0, 2] < bord(T, G[:, 0, 1]) - .002 + .030 * doux((G[:, 0, 1] - .02) / .06, 0, 1)


def rabat(T, G):
    """Tasse les mèches sous le bord du chapeau : aucune ne le traverse."""
    G = G.copy()
    z, lim = G[..., 2], bord(T, G[..., 1]) - .009
    G[..., 2] = np.where(z > lim - .012, lim - .012 * np.exp(-np.clip(z - lim + .012, 0, 1) / .012), z)
    return G


def meches(G, N, rng, n, serre, boucle, tours, pointe=1.0):
    """Regroupe les guides en mèches qui ondulent ensemble et finissent en boucle. boucle : rayon par guide (m)."""
    m, k, _ = G.shape
    c = repartit(G[:, 0], n, rng)
    d = np.linalg.norm(G[:, None, 0] - G[None, c, 0], axis=2)
    a = d.argmin(1)
    t = np.linspace(0, 1, k)[None, :, None]
    C_ = G[c][a]
    e = G - C_
    G = C_ + e * (1 - serre * t ** 1.2)                                     # les guides convergent vers celui de tête
    tan = unit(np.gradient(C_, axis=1))
    A = unit(np.cross(tan, N[c][a]))
    B = np.cross(A, tan)
    ph, sens, tr = rng.uniform(0, 6.3, n)[a], rng.choice((-1., 1.), n)[a], (tours * rng.uniform(.75, 1.3, n))[a]
    f = np.clip((t[..., 0] - .25) / .75, 0, 1)
    r = boucle[:, None] * f ** 1.1 * pointe
    th = ph[:, None] + sens[:, None] * tr[:, None] * 2 * math.pi * f ** 1.2
    dec = A * (np.cos(th) - np.cos(ph)[:, None])[..., None] + B * (np.sin(th) - np.sin(ph)[:, None])[..., None]
    return G + dec * r[..., None], a


def repartit(P, n, rng):
    """n racines bien réparties (point le plus éloigné des précédents) : pas de trou entre les mèches."""
    P = np.asarray(P)
    n = min(n, len(P))
    ids = [int(rng.integers(len(P)))]
    d = np.linalg.norm(P - P[ids[0]], axis=1)
    while len(ids) < n:
        i = int(d.argmax())
        ids.append(i)
        d = np.minimum(d, np.linalg.norm(P - P[i], axis=1))
    return np.array(ids)


def lisse(G, k=4):
    G = G.copy()
    for _ in range(k):
        G[:, 1:-1] = (G[:, :-2] + 2 * G[:, 1:-1] + G[:, 2:]) / 4
    return G


def calotte(nom, P, T, cuir):
    """Fond de chevelure sous les cartes : le crâne ne se voit pas entre deux mèches."""
    import bmesh
    me = P["tete"].data.copy()
    o = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(o)
    p, n = np.array([v.co for v in me.vertices]), np.array([v.normal for v in me.vertices])
    ok = cuir(p, n) > 0
    ar = np.array([e.vertices[:] for e in me.edges])
    for _ in range(6):                                           # recul de six rangs sous la lisière
        k = ok[ar].all(1)
        mord = np.zeros(len(p), bool)
        mord[ar[~k].ravel()] = True
        ok &= ~mord
    prof = np.zeros(len(p))                                      # 0 au bord : la lisière plonge dans la peau, sans marche ni liseré
    dedans = ok.copy()
    for _ in range(4):
        prof += dedans
        mord = np.zeros(len(p), bool)
        mord[ar[~dedans[ar].all(1)].ravel()] = True
        dedans &= ~mord
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        v.co += v.normal * (-.0014 + .0030 * float(np.clip((prof[v.index] - 1) / 3, 0, 1)))
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.flatnonzero(~ok)], context="VERTS")
    bm.to_mesh(me)
    bm.free()
    me.materials.clear()
    me.materials.append(C.matiere_simple("M_Abel_Calotte", (.30, .275, .245), .9))
    for q in me.polygons:
        q.material_index = 0
    o.vertex_groups.clear()
    m = o.modifiers.new("d", "DECIMATE")
    m.ratio = min(1, 520 / max(1, sum(len(q.vertices) - 2 for q in me.polygons)))
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier="d")
    return o


def cartes(nom, G, N, large, coul, rng, mat, pas, v0=0.0):
    ct = t_poils.Cartes(rng)
    G = lisse(G, 2) if G.shape[1] > 8 else G
    clair = coul.mean(1)
    rang = np.argsort(np.argsort(clair)) / max(1, len(clair) - 1)
    for i in range(len(G)):
        idx = list(range(0, G.shape[1], pas))
        if idx[-1] != G.shape[1] - 1:
            idx.append(G.shape[1] - 1)
        ct.ajoute([V(G[i, j]) for j in idx], [V(N[i, j]) for j in idx], large * rng.uniform(.8, 1.2), col=int(min(3, rang[i] * 4)), v0=v0)
    return ct.objet(nom, mat)


def atlas_meches(nom="Meches", brins_=100, gros=1.0):
    """Quatre mèches (sombre à blanc) de cheveux fins : racines et pointes échelonnées, sans bord franc."""
    dst = C.SORTIE / "textures" / f"T_Abel_{nom}.png"
    if dst.exists():
        return dst
    H, L = 1024, 256
    rng = np.random.default_rng(3)
    img = np.zeros((H, L * 4, 4), np.float32)
    v = np.linspace(0, 1, H)
    j = np.arange(H)
    for k, clarte in enumerate((.58, .74, .88, 1.0)):
        a, c = np.zeros((H, L), np.float32), np.full((H, L), clarte * .72, np.float32)
        for _ in range(brins_):
            x0 = np.clip(rng.normal(.5, .21) if gros == 1 else rng.uniform(.06, .94), .05, .95) * L
            deb, fin = rng.uniform(0, .10) + .10 * abs(x0 / L - .5), rng.uniform(.60, 1.0) - .25 * abs(x0 / L - .5) - (0 if gros == 1 else rng.uniform(0, .3))
            x = x0 + rng.uniform(2, 9) * np.sin(v * rng.uniform(3, 8) + rng.uniform(0, 6.3)) + (L / 2 - x0) * rng.uniform(.1, .5) * v ** 2
            val = np.clip(clarte * rng.uniform(.62, 1.15), 0, 1) * (.80 + .20 * doux(v, 0, .35))
            larg = gros * rng.uniform(1.0, 1.9) * (1 - .5 * v ** 3)
            for dx in range(-5, 6):
                i = np.clip(np.round(x).astype(int) + dx, 0, L - 1)
                cov = np.clip(larg - abs(np.round(x) + dx - x), 0, 1) * np.clip((fin - v) / .16, 0, 1) * np.clip((v - deb) / .07, 0, 1)
                plus = cov > a[j, i]
                a[j[plus], i[plus]] = cov[plus]
                c[j[plus], i[plus]] = val[plus]
        img[:, k * L:(k + 1) * L] = np.dstack([c, c * .975, c * .94, a])
    C.ecrit_png(dst, img)
    return dst


def lineaire(c):
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def matiere_brins(nom, rug):
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    s, a = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeAttribute")
    a.attribute_name = "couleur"
    h = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
    h.parametrization = "COLOR"
    h.inputs["Roughness"].default_value = rug
    h.inputs["Radial Roughness"].default_value = .55
    nt.links.new(a.outputs["Color"], h.inputs["Color"])
    nt.links.new(h.outputs[0], s.inputs[0])
    return m


def construit(P):
    T = Tete(P)
    rig = P["rig"]
    rng = np.random.default_rng(12)

    def gris(p, n):
        c = T.couleur(p, n)
        return doux(1 - (c[:, 0] - c[:, 2]) / (c.max(1) + .02), .66, .80), c

    def infos(p, n):
        u, v, pu, pv, w = T.pixels(p, n)
        return u, v, pu, pv, w

    def oreille(pu, pv):
        return np.hypot((pu - 603) / 62, (pv - 458) / 104) < 1

    # ---------------------------------------------------------------- cheveux
    def cuir(p, n):
        u, v, pu, pv, w = infos(p, n)
        du = np.abs(u - 518)
        ligne = 128 + 70 * doux(du, 90, 165) + 230 * doux(du, 168, 196)
        devant = np.where(v < ligne, 1.0, 0.0)
        # de profil : tempe, tour d'oreille, nuque
        bord = 400 + 40 * doux(pv, 240, 420) - 30 * doux(pv, 150, 210)
        cote = (pu > bord) & (pv < 660) & ~oreille(pu, pv) & ((pu > 640) | (pv < 440))
        cote &= ~((pu > 560) & (pu < 660) & (pv > 420))
        nuque = pv < 600 + 60 * doux(pu, 700, 860)
        r = np.where(w > .55, devant, (cote & nuque).astype(float))
        return r * (np.where(w > .55, 1, 1) > 0)

    p, n = T.tire(3600, cuir, rng)
    u, v, pu, pv, w = infos(p, n)
    q = T.avant(p)
    X, Y, Z = q[:, 0], q[:, 1] - T.oy, q[:, 2] - Vz.YEUX_Z
    haut = doux(Z, .045, .095)
    avant = 1 - doux(Y, .02, .09)
    arr = doux(Y, .10, .16)
    raie = .026                                             # raie à sa gauche
    sx = np.where(X > raie, 1.0, -1.0)
    prior = np.stack([sx * (.75 * haut * avant + .15), .95 - .35 * haut * avant - .60 * arr, .10 * haut * avant - .30 * (1 - haut) - .60 * arr], 1)
    prior += rng.normal(0, .10, prior.shape)
    bas = doux(-Z, .02, .06)
    long = (.104 * haut + .080 * (1 - haut) + .014 * arr - .022 * bas) * rng.uniform(.80, 1.15, len(p))
    vol = .004 + .011 * haut + .010 * avant * haut * doux(np.abs(X - raie), .0, .03) + .022 * (1 - haut) * (1 - arr) + .012 * arr
    G, N = pousse(T, p, n, prior, long, 16, np.full(len(p), .0015), vol, .04 + .11 * (1 - haut), .80, np.full(len(p), .0036), .068, rng)
    nuque = (1 - haut) * doux(Y, .035, .085)
    cote = (1 - haut) * (1 - nuque)
    G, qui = meches(G, N, rng, 430, .46, .0028 * haut + .0052 * cote + .0095 * nuque, 1.15)
    _, c = gris(p, n)
    g = c.mean(1, keepdims=True)
    c = np.clip(g + (c - g) * .7, 0, 1)
    ombre = rng.uniform(.55, 1.12, 430)[qui][:, None] * rng.uniform(.8, 1.15, (len(c), 1))
    c = lineaire(np.clip(c * .52 + np.array((.76, .70, .62)) * .48, 0, 1)) * .66 * ombre
    mb = matiere_brins("M_Abel_Brins", .27)
    P["brins"] = [brins("abel_brins_cheveux", G, N, 26, .0044, .0016, .000064, c, rng, mb, .0008)]
    sc = sous_chapeau(T, G)
    b2 = brins("abel_brins_cheveux_chapeau", rabat(T, G[sc]), N[sc], 26, .0044, .0016, .000064, c[sc], rng, mb, .0008)
    P["brins"].append(b2)
    sel = repartit(G[:, 0], 640, rng)
    tex = atlas_meches()
    m = tetes_mh.matiere("M_Abel_Cartes", tex, alpha=True, teinte=(.60, .57, .52), rug=.5)
    ras = atlas_meches("Poils", 20, 2.6)                          # barbe et sourcils : poils séparés, la peau se devine
    mp = tetes_mh.matiere("M_Abel_Cartes_Barbe", ras, alpha=True, teinte=(.74, .70, .64), rug=.5)
    ms = tetes_mh.matiere("M_Abel_Cartes_Sourcils", ras, alpha=True, teinte=(.50, .43, .36), rug=.6)
    cart = [cartes("abel_cartes_cheveux", G[sel], N[sel], .023, c[sel], rng, m, 2), calotte("abel_calotte", P, T, cuir)]
    sel = np.flatnonzero(sc)
    sel = sel[repartit(G[sel, 0], int(640 * sc.mean()) + 60, rng)]
    cart.append(cartes("abel_cartes_cheveux_chapeau", rabat(T, G[sel]), N[sel], .023, c[sel], rng, m, 2))

    # ---------------------------------------------------------------- barbe et moustache
    def zone(p, n):
        u, v, pu, pv, w = infos(p, n)
        k, _ = gris(p, n)
        face = (w > .45)
        lisse = 1 - doux(v, 742, 765)
        joue = np.where(face, (v > 498), (pv > 455) & (pu < 545) & (pv < 755) & (pv > 455 + .55 * np.clip(300 - pu, 0, 200)))
        fav = (~face) & (pu > 425) & (pu < 520) & (pv > 400) & (pv <= 520)           # pattes
        r = (joue | fav) * k
        r = np.where(face & (v > 600) & (v < 745) & (np.abs(u - 518) < 200), np.maximum(r, .55 * doux(v, 600, 640)), r)
        levre = np.hypot((u - 518) / 92, (v - 580) / 15) < 1
        narine = np.hypot((u - 521) / 62, (v - 486) / 22) < 1
        return np.where(levre | narine | oreille(pu, pv) | (n[:, 2] < -.93), 0, r) * lisse

    p, n = T.tire(6500, zone, rng)
    u, v, pu, pv, w = infos(p, n)
    mou = (w > .4) & (v < 572) & (np.abs(u - 518) < 118)
    s = np.sign(u - 518)
    prior = np.stack([s * (.10 + .55 * mou), -.12 * np.ones(len(p)) - .25 * mou, -np.ones(len(p))], 1) + rng.normal(0, .30, (len(p), 3))
    menton = doux(v, 600, 690) * (1 - doux(np.abs(u - 518), 70, 170)) * w
    long = np.where(mou, .0155, .0120 + .0090 * menton) * rng.uniform(.75, 1.2, len(p))
    long *= np.where((w < .45) & (pv < 560), .75, 1)
    G, N = pousse(T, p, n, prior, long, 5, np.full(len(p), .0004), .0022 + .0040 * menton + .0026 * mou, np.full(len(p), .12), .50, np.full(len(p), .0009), .013, rng)
    _, c = gris(p, n)
    g = c.mean(1, keepdims=True)
    c = lineaire(np.clip((g + (c - g) * .45) * .62 + np.array((.84, .80, .74)) * .38, 0, 1)) * .66 * rng.uniform(.40, 1.45, (len(p), 1))
    P["brins"].append(brins("abel_brins_barbe", G, N, 4, .0017, .0015, .000088, c, rng, mb, .0009))
    seul = np.array([np.partition(np.linalg.norm(G[:, 0] - g, axis=1), 12)[12] for g in G[:, 0]])       # touffes isolées en haut des joues : des pastilles en jeu
    sel = np.flatnonzero((v < 712) & ((w > .45) | (pv < 690)) & (seul < np.quantile(seul, .86)))
    sel = sel[repartit(G[sel, 0], 1500, rng)]
    cart.append(cartes("abel_cartes_barbe", G[sel], N[sel], .0098, c[sel], rng, mp, 3))

    # ---------------------------------------------------------------- sourcils
    arcs = [np.array(a, float) for a in (((487, 336), (455, 322), (415, 316), (375, 320), (342, 335)), ((547, 333), (580, 318), (622, 312), (662, 318), (690, 335)))]

    def sour(p, n):
        u, v, _, _, w = infos(p, n)
        r = np.zeros(len(p))
        for a in arcs:
            o = np.argsort(a[:, 0])
            va = np.interp(u, a[o, 0], a[o, 1]) + 3
            t = np.abs(u - a[0, 0]) / abs(a[-1, 0] - a[0, 0])
            ep = 12.5 - 6 * t
            r = np.maximum(r, (u > a[:, 0].min()) * (u < a[:, 0].max()) * (1 - doux(np.abs(v - va), ep * .7, ep)))
        return r * (w > .2)

    p, n = T.tire(1250, sour, rng)
    u, v, *_ = infos(p, n)
    s = np.sign(u - 518)
    t = np.clip((np.abs(u - 518) - 30) / 150, 0, 1)
    prior = np.stack([s * (.35 + .8 * t), -.25 * np.ones(len(p)), .75 - 1.15 * t], 1) + rng.normal(0, .15, (len(p), 3))
    G, N = pousse(T, p, n, prior, rng.uniform(.007, .013, len(p)), 4, np.full(len(p), .0003), np.full(len(p), .0022), np.full(len(p), .05), .35, np.full(len(p), .0002), .01, rng)
    c = T.couleur(p, n)
    c = c.mean(1, keepdims=True) + (c - c.mean(1, keepdims=True)) * .45
    c = lineaire(np.clip(c * .60 + np.array((.66, .58, .49)) * .40, 0, 1)) * rng.choice((.36, .68, 1.35, 3.2), (len(p), 1), p=(.28, .30, .22, .20))
    P["brins"].append(brins("abel_brins_sourcils", G, N, 2, .0009, .0011, .000075, c, rng, mb, .0008))
    sel = rng.permutation(len(G))[:260]
    cart.append(cartes("abel_cartes_sourcils", G[sel], N[sel], .0050, c[sel], rng, ms, 2))
    for o in cart:
        C.rigide(o, "head", rig)
        o.hide_render = True                                   # gros plans en brins ; les cartes sortent dans le GLB et le FBX
    for o in P["brins"]:
        k = o.constraints.new("ARMATURE").targets.new()         # suit l'os de la tête
        k.target, k.subtarget = rig, "head"
    P["cartes"] = cart
