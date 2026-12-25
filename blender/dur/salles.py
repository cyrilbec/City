"""Les lieux et les objets : le ragoût et la chambre froide, les bocaux, les chaussures, le grenier, le studio.

Repère : avant vers -y (devient +X). Murs : face avant vers -y, origine au sol. Objets posés : origine dessous."""
import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import betes
import details
import lib

V = Vector
MANUSCRIT = "C:/Windows/Fonts/segoepr.ttf"
ENCRE = "C:/Windows/Fonts/Inkfree.ttf"


# ------------------------------------------------------------------ écrire
def texte(corps_, taille, pos, mat, rot=(math.pi / 2, 0, 0), police=MANUSCRIT, aligne="CENTER", nom="texte"):
    """Lettres en maillage, debout face à -y par défaut."""
    cu = bpy.data.curves.new(nom, "FONT")
    cu.body = corps_
    cu.size = taille
    cu.align_x = aligne
    cu.align_y = "CENTER"
    if Path(police).exists():
        cu.font = bpy.data.fonts.load(police, check_existing=True)
    tmp = bpy.data.objects.new(nom, cu)
    bpy.context.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    ob = lib.lier(nom, me)
    me.materials.clear()
    me.materials.append(mat)
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    me.uv_layers[0].name = "UVMap"
    ob.location, ob.rotation_euler = pos, rot
    return ob


def encre():
    return lib.matiere("encre", teinte=(.012, .008, .016), rug=.6)


def bois(nom, teinte, rug=.55, dossier="dark_wood"):
    return lib.tex_matiere(nom, dossier, teinte, rug)


def laiton(nom="laiton", teinte=(.62, .42, .14), rug=.28):
    return lib.matiere(nom, teinte=teinte, rug=rug, metal=1.0)


# ------------------------------------------------------------------ le ragoût
def sauce_mat():
    def f(P):
        C = np.tile((.17, .050, .016), (len(P), 1))
        C = lib.mel(C, (.30, .10, .025), lib.lisse(lib.fbm(P, 26, 3), .50, .70))
        C = lib.mel(C, (.07, .016, .008), lib.lisse(lib.fbm(P, 45, 5), .50, .68))
        yeux, _c = lib.craquelures(P, 62, 8)
        C = lib.mel(C, (.55, .30, .07), lib.lisse(lib.fbm(P, 33, 9), .56, .66) * lib.lisse(yeux, .25, .1) * .8)        # ronds de graisse
        C = lib.mel(C, (.20, .22, .05), lib.lisse(lib.bruit(P, 190, 11), .86, .9))                                      # herbes
        return C
    t = lib.texture("sauce", 1024, f, .45)
    return lib.matiere("sauce", t, rug=.07, spec=.65)


def viande(graine, gris=False):
    def f(P):
        C = np.tile((.19, .085, .050) if not gris else (.34, .24, .19), (len(P), 1))
        fib = lib.fbm(P * (8, 1, 1), 26, graine)
        C = C * (.6 + .9 * fib)[:, None]
        C = lib.mel(C, (.62, .47, .30), lib.lisse(lib.fbm(P, 30, graine + 1), .60, .72) * .85)
        C = lib.mel(C, (.08, .02, .012), lib.lisse(lib.fbm(P, 20, graine + 2), .55, .7) * .6)
        return C
    t = lib.texture(f"viande{graine}", 384, f, .2, graine)
    return lib.matiere(f"viande{graine}", t, rug=.18, spec=.6)


def surface(nom, rayon, z, mat, graine, creux=.006, n=56, k=16):
    """Le dessus du bouillon : un disque qui ondule."""
    verts, uvs = [(0, 0, z)], [(.5, .5)]
    for j in range(1, k + 1):
        r = rayon * j / k
        for i in range(n):
            a = math.tau * i / n
            verts.append((r * math.cos(a), r * math.sin(a), z))
            uvs.append((.5 + r * math.cos(a) * 2.2, .5 + r * math.sin(a) * 2.2))
    P = np.array(verts)
    P[:, 2] += (lib.fbm(P, 28, graine) - .5) * 2 * creux * np.clip((rayon - np.hypot(P[:, 0], P[:, 1])) / .03, 0, 1)
    faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    for j in range(k - 1):
        for i in range(n):
            a, b = 1 + j * n + i, 1 + j * n + (i + 1) % n
            faces.append((a, a + n, b + n, b))
    return lib.objet(nom, P, faces, mat, uvs)


def anneau(p, R, r, mat, rot=(0, 0, 0)):
    M = Matrix.Translation(V(p)) @ Matrix.Rotation(rot[2], 4, "Z") @ Matrix.Rotation(rot[1], 4, "Y") @ Matrix.Rotation(rot[0], 4, "X")
    return lib.tube("anneau", [M @ V((math.cos(a) * R, math.sin(a) * R, 0)) for a in np.linspace(0, math.tau, 49)[:-1]], r, mat, n=12, ferme=True)


def ongle(p, cap=0.0, taille=1.0, rouge=True):
    """Un ongle arraché, avec un peu de chair."""
    n, m = 9, 11
    verts, faces = [], []
    for j in range(m):
        v = j / (m - 1)
        larg = .0062 * (1 - (2 * v - 1) ** 4 * .55) * taille
        for i in range(n):
            u = i / (n - 1) * 2 - 1
            verts.append((u * larg, (v - .5) * .0165 * taille, .0022 * (1 - u * u) * taille + (.0006 if v > .85 else 0)))
    for j in range(m - 1):
        for i in range(n - 1):
            a = j * n + i
            faces.append((a, a + 1, a + n + 1, a + n))
    vernis = lib.matiere("vernis", teinte=(.23, .006, .022), rug=.06, spec=.8) if rouge else lib.matiere("ongle_nu", teinte=(.50, .32, .26), rug=.18)
    corne = lib.matiere("corne", teinte=(.66, .55, .42), rug=.2)
    o = lib.objet("ongle", verts, faces, vernis)
    o.data.materials.append(corne)
    for i, poly in enumerate(o.data.polygons):
        if i // (n - 1) >= m - 3:
            poly.material_index = 1
    chair = lib.patate("racine", (0, -.0086 * taille, .0006), (.0052 * taille, .0028 * taille, .0016 * taille), betes.chair(0), 3, .7, 3, 3)
    obs = [o, chair]
    lib.placer(obs, Matrix.Translation(V(p)) @ Matrix.Rotation(cap, 4, "Z"))
    lib.transformer(obs, Matrix())
    return obs


def cheveux(p, n, long, mat, graine, pendant=0.0, ep=.00022):
    rng = random.Random(graine)
    obs = []
    p = V(p)
    for i in range(n):
        s = p + V((rng.uniform(-.004, .004), rng.uniform(-.004, .004), rng.uniform(-.001, .001)))
        a = rng.uniform(-.6, .6)
        d = V((math.cos(a), math.sin(a), 0))
        L = long * rng.uniform(.6, 1.0)
        pts = [s, s + d * L * .3 + V((rng.uniform(-.012, .012), rng.uniform(-.012, .012), -pendant * L * .2)),
               s + d * L * .65 + V((rng.uniform(-.02, .02), rng.uniform(-.02, .02), -pendant * L * .6)), s + d * L + V((rng.uniform(-.015, .015), rng.uniform(-.015, .015), -pendant * L))]
        obs.append(lib.tube("cheveu", lib.courbe(pts, 24), ep, mat, n=4))
    return obs


def couvert_fourchette(p, cap):
    acier = lib.matiere("argent", teinte=(.55, .53, .48), rug=.22, metal=1.0)
    obs = [lib.tube("manche", [(0, -.10, .004), (0, -.03, .005), (0, .012, .006)], [.0065, .0038, .0034], acier, n=10),
           lib.patate("talon", (0, .020, .006), (.0125, .009, .0022), acier, 1, .02, 2, 3)]
    for i in range(4):
        x = -.0095 + .0063 * i
        obs.append(lib.tube("dent", [(x, .022, .006), (x, .045, .008), (x, .068, .004)], [.0019, .0016, .0004], acier, n=8))
    lib.placer(obs, Matrix.Translation(V(p)) @ Matrix.Rotation(cap, 4, "Z"))
    lib.transformer(obs, Matrix())
    return obs


def assiette_pieces():
    faience = lib.matiere("faience", teinte=(.64, .59, .48), rug=.1, spec=.6)
    filet = lib.matiere("filet_bleu", teinte=(.012, .030, .12), rug=.1)
    obs = [lib.revolution("assiette", [(0, .002), (.075, .002), (.085, .006), (.108, .012), (.128, .024), (.133, .025), (.131, .028), (.104, .019), (.086, .011), (.072, .008), (0, .008)], faience, 64),
           anneau((0, 0, .0232), .1185, .0011, filet)]
    s = sauce_mat()
    obs.append(surface("sauce", .093, .0155, s, 3, .0035))
    rng = random.Random(6)
    for i, (x, y, r) in enumerate(((-.045, .030, .026), (.038, .040, .021), (-.020, -.048, .023), (.055, -.015, .017), (-.062, -.012, .015), (.005, .055, .016))):
        obs.append(lib.patate("morceau", (x, y, .0165), (r, r * rng.uniform(.6, .9), r * .48), viande(i % 3, i == 1), i + 3, .55, 2.4, 4, rot=(rng.uniform(-.2, .2), rng.uniform(-.2, .2), rng.uniform(0, 6))))
    carotte = lib.matiere("carotte", teinte=(.45, .13, .008), rug=.2)
    for i in range(5):
        obs.append(lib.patate("carotte", (rng.uniform(-.06, .06), rng.uniform(-.06, .06), .0158), (.011, .010, .0045), carotte, 20 + i, .25, 2, 3))
    or_ = lib.matiere("or", teinte=(.95, .66, .26), rug=.12, metal=1.0)
    obs.append(anneau((.004, -.008, .0182), .0102, .0022, or_, (math.radians(14), math.radians(-6), 0)))
    obs += ongle((.0235, -.016, .0172), math.radians(-55), 1.0, True)
    cheveu = lib.matiere("cheveu_gris", teinte=(.22, .21, .20), rug=.25)
    obs += cheveux((-.060, -.030, .022), 4, .135, cheveu, 4)
    obs += couvert_fourchette((.082, -.036, .020), math.radians(34))
    return obs


def assiette():
    return assiette_pieces(), {"vues": [((.0, -.30, .34), (0, 0, .01), 65, [((-.35, -.2, .45), 4.5, (1.0, .62, .3), .06), ((.3, .2, .35), 1.2, (.55, .66, 1.0), .25)], "")]}


def os_fendu(p, long, r, graine, cap=0.0):
    """Un long os fendu en deux, la moelle à l'air."""
    m = betes.os_mat()
    moelle = lib.matiere("moelle", teinte=(.34, .12, .07), rug=.15)
    obs = []
    n, k = 14, 16
    verts, faces, uvs = [], [], []
    for j in range(k):
        t = j / (k - 1)
        rr = r * (1.0 + 1.15 * math.exp(-(t / .12) ** 2) + .9 * math.exp(-((1 - t) / .12) ** 2))
        for i in range(n):
            a = math.pi + math.pi * i / (n - 1)                  # demi-tube, ouvert vers le haut
            verts.append(((t - .5) * long, math.cos(a) * rr, math.sin(a) * rr))
            uvs.append((t * long * 3, i / n * .2))
    for j in range(k - 1):
        for i in range(n - 1):
            a = j * n + i
            faces.append((a, a + n, a + n + 1, a + 1))
    obs.append(lib.objet("os", verts, faces, m, uvs))
    for s in (1, -1):                                            # les tranches blanches de la fente
        pts = []
        for j in range(k):
            t = j / (k - 1)
            rr = r * (1.0 + 1.15 * math.exp(-(t / .12) ** 2) + .9 * math.exp(-((1 - t) / .12) ** 2))
            pts.append(((t - .5) * long, s * rr * .84, 0))
        obs.append(lib.tube("tranche", pts, r * .2, m, n=8))
    obs.append(lib.tube("moelle", [((j / 9 - .5) * long * .82, 0, -r * .35) for j in range(10)], [r * .55] * 10, moelle, n=10))
    for s in (1, -1):
        obs.append(lib.patate("tete_os", (s * long * .5, 0, -r * .5), (r * 1.7, r * 2.1, r * 1.5), m, graine + s, .3, 2.2, 4))
    lib.placer(obs, Matrix.Translation(V(p)) @ Matrix.Rotation(cap, 4, "Z"))
    lib.transformer(obs, Matrix())
    return obs


def marmite():
    """La marmite, couvercle soulevé : l'os, la mèche collée à la paroi."""
    fonte = lib.matiere("fonte", teinte=(.012, .012, .013), rug=.38, metal=.55)
    obs = [lib.revolution("marmite", [(0, 0), (.150, 0), (.172, .020), (.180, .10), (.178, .230), (.186, .262), (.194, .272), (.192, .282), (.178, .283),
                                      (.168, .268), (.164, .225), (.166, .10), (.155, .030), (0, .024)], fonte, 72)]
    for s in (1, -1):
        obs.append(lib.tube("anse", lib.courbe([(s * .185, -.055, .238), (s * .228, -.035, .248), (s * .232, .035, .248), (s * .185, .055, .238)], 24), .010, fonte, n=10))
    Z = .205
    s = sauce_mat()
    obs.append(surface("bouillon", .1655, Z, s, 5, .006, 64, 18))
    obs += os_fendu((-.012, .002, Z + .020), .245, .0165, 7, math.radians(24))
    rng = random.Random(2)
    for i, (x, y, r) in enumerate(((-.085, .060, .040), (.085, .045, .032), (.045, -.090, .036), (-.070, -.075, .028), (.105, -.030, .022))):
        obs.append(lib.patate("morceau", (x, y, Z - .003), (r, r * rng.uniform(.65, .95), r * .55), viande(i % 3, i == 2), i + 11, .6, 2.3, 4, rot=(rng.uniform(-.3, .3), rng.uniform(-.3, .3), rng.uniform(0, 6))))
    # quelque chose qu'on reconnaît : une oreille, à peine sortie, avec sa boucle
    peau = lib.matiere("peau_cuite", teinte=(.42, .25, .17), rug=.2)
    E = V((.040, .082, Z + .004))
    ourlet = [E + V((.024 * math.cos(a) * (1 - .25 * math.sin(a)), .034 * math.sin(a), .004 + .004 * math.sin(a * 2))) for a in np.linspace(-.6, 4.4, 26)]
    obs.append(lib.tube("oreille", ourlet, [.0062] * 22 + [.006, .0055, .005, .004], peau, n=10))
    obs.append(lib.patate("conque", tuple(E + V((-.002, -.002, 0))), (.019, .027, .0055), peau, 4, .3, 3, 4))
    obs.append(lib.tube("repli", [E + V((.012 * math.cos(a), .019 * math.sin(a), .0075)) for a in np.linspace(-.3, 3.6, 18)], .0032, peau, n=8))
    obs.append(anneau(tuple(E + V((.004, -.033, .004))), .0075, .0011, lib.matiere("or", teinte=(.95, .66, .26), rug=.12, metal=1.0), (1.2, .3, 0)))
    # la mèche poivre et sel, collée contre la paroi
    gris = lib.matiere("cheveu_gris", teinte=(.42, .41, .39), rug=.22)
    noir = lib.matiere("cheveu_noir", teinte=(.018, .014, .012), rug=.22)
    for k in range(70):
        a0 = math.radians(128) + rng.uniform(-.10, .10)
        z0 = .276 + rng.uniform(-.003, .004)
        da = rng.uniform(-.28, .28)
        pts = []
        for j in range(12):
            t = j / 11
            z = z0 - (z0 - Z - .004) * min(1, t * 1.35)
            a = a0 + da * t + .05 * math.sin(t * 7 + k)
            r = float(np.interp(z, [Z, .225, .268, .283], [.1630, .1632, .1668, .178]))
            if t > .75:
                r -= (t - .75) * .12
            pts.append((r * math.cos(a), r * math.sin(a), z))
        obs.append(lib.tube("meche", pts, .00042, gris if k % 3 else noir, n=4))
    obs.append(lib.patate("cuir", (.163 * math.cos(math.radians(128)), .163 * math.sin(math.radians(128)), .275), (.016, .012, .008), betes.chair(0), 8, .7, 3, 3))
    email = lib.matiere("dent", teinte=(.66, .55, .33), rug=.14)
    obs.append(lib.patate("molaire", (-.030, -.108, Z + .006), (.0075, .0068, .0062), email, 5, .3, 2.2, 3))
    for i in range(3):
        obs.append(lib.tube("racine", [(-.030 + .004 * i, -.108, Z + .004), (-.038 + .006 * i, -.116, Z + .003)], [.0028, .0007], email, n=6))
    bulle = lib.matiere("bulle", teinte=(.85, .55, .3), rug=.02, genre="verre", alpha=.25)
    for i in range(60):
        a, r = rng.uniform(0, math.tau), rng.random() ** .5 * .158
        obs.append(lib.patate("bulle", (r * math.cos(a), r * math.sin(a), Z), (rng.uniform(.002, .007),) * 2 + (rng.uniform(.0015, .004),), bulle, i, .05, 2, 2))
    # la louche
    acier = lib.matiere("etain", teinte=(.28, .27, .25), rug=.3, metal=1.0)
    obs.append(lib.tube("louche", lib.courbe([(-.09, -.02, Z - .02), (-.15, -.06, .27), (-.19, -.09, .36), (-.215, -.10, .355)], 20), .0055, acier, n=10))
    return obs, {"vues": [((.0, -.45, .72), (0, 0, .20), 60, [((-.5, -.3, .8), 12, (1.0, .62, .3), .08), ((.4, .3, .7), 3, (.55, .66, 1.0), .3)], "")]}


def paquet(p, demi, graine, mat, ficelle, rot=0.0):
    """Un paquet enveloppé : forme molle, ficelée."""
    o = lib.patate("paquet", (0, 0, 0), demi, mat, graine, .28, 1.7, 4)
    me = o.data
    a = np.array([v.co for v in me.vertices])
    # plus carré qu'une patate : le papier tire droit
    k = np.abs(a / np.array(demi))
    a = np.sign(a) * np.array(demi) * np.clip(k, 0, 1.15) ** .6
    me.vertices.foreach_set("co", a.astype(np.float32).ravel())
    me.update()
    obs = [o]
    dx, dy, dz = demi
    for x in (-.45, .45):
        pts = [(x * dx, math.cos(t) * dy * 1.03 * abs(math.cos(t)) ** -.35 if abs(math.cos(t)) > .05 else 0, math.sin(t) * dz * 1.03 * abs(math.sin(t)) ** -.35 if abs(math.sin(t)) > .05 else 0) for t in np.linspace(0, math.tau, 33)[:-1]]
        obs.append(lib.tube("ficelle", pts, .0022, ficelle, n=5, ferme=True))
    lib.placer(obs, Matrix.Translation(V(p)) @ Matrix.Rotation(rot, 4, "Z"))
    lib.transformer(obs, Matrix())
    return obs


def papier_boucher():
    def f(P):
        C = np.tile((.60, .47, .36), (len(P), 1)) * (.85 + .3 * lib.fbm(P, 40, 2))[:, None]
        C = lib.mel(C, (.30, .045, .030), lib.lisse(lib.fbm(P, 9, 5), .52, .66) * .92)
        C = lib.mel(C, (.14, .010, .010), lib.lisse(lib.fbm(P, 17, 7), .58, .70) * .9)
        pli = np.abs(lib.fbm(P, 16, 9) - .5)
        C = C * (1 - .35 * lib.lisse(pli, .03, .0))[:, None]
        return C
    t = lib.texture("papier_boucher", 1024, f, .6)
    return lib.matiere("papier_boucher", t, rug=.42)


def chambre():
    """La chambre froide : 2,20 x 1,60 x 2,20, ouverte devant. Les formes aux crochets, les paquets datés."""
    zinc = lib.matiere("zinc", teinte=(.30, .34, .36), rug=.35, metal=.6)
    givre = lib.matiere("givre", lib.texture("givre", 512, lambda P: lib.mel(np.tile((.55, .62, .66), (len(P), 1)) * (.8 + .4 * lib.fbm(P, 30, 3))[:, None],
                                                                              (.28, .30, .30), lib.lisse(lib.fbm(P, 6, 4), .5, .7) * .7), 1.0), rug=.28)
    W, D, H = 2.20, 1.60, 2.20
    obs = [lib.cube("fond", (W, .06, H), (0, D / 2, H / 2), givre), lib.cube("sol", (W, D, .04), (0, 0, .02), zinc),
           lib.cube("toit", (W + .12, D + .06, .08), (0, .0, H + .04), zinc)]
    for s in (1, -1):
        obs.append(lib.cube("flanc", (.06, D, H), (s * (W / 2 + .0), 0, H / 2), givre))
        obs.append(lib.cube("chambranle", (.09, .10, H + .08), (s * (W / 2 + .015), -D / 2, H / 2 + .04), zinc, biseau=.012))
        obs.append(lib.tube("joint", [(s * (W / 2 - .04), -D / 2 - .052, .05), (s * (W / 2 - .04), -D / 2 - .052, H)], .014, lib.matiere("caoutchouc", teinte=(.012, .012, .012), rug=.6), n=8))
    obs.append(lib.cube("linteau", (W + .12, .10, .12), (0, -D / 2, H + .02), zinc, biseau=.012))
    lum = lib.matiere("neon_froid", teinte=(.55, .75, 1.0), rug=.5, emission=7.0)
    obs.append(lib.cube("neon", (.9, .07, .035), (0, -.35, H - .03), lum))
    fer = lib.matiere("fer_noir", teinte=(.05, .045, .04), rug=.35, metal=.9)
    obs.append(lib.tube("rail", [(-1.05, .22, 1.96), (1.05, .22, 1.96)], .022, fer, n=10))
    pap, linge = papier_boucher(), betes.tissu_tache("suaire", (.52, .50, .44), 61, .7)
    fic = lib.matiere("ficelle", teinte=(.30, .24, .15), rug=.8)

    def emmaillote(who, garde, mat, graine, x, z_haut, tourne=0.0, renverse=True, gonfle=.012):
        """Un morceau de corps (pris à un passant), enveloppé serré et pendu."""
        c = betes.habille(who, (), "mort", graine, nom=f"forme_{graine}")
        c.poser(None)
        baisse = c.os("L UpperArm").x
        o = c.figer(au_sol=True, centre=None)
        betes.rogner(o, lambda co: garde(co, c.points))
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0015)
        bmesh.ops.holes_fill(bm, edges=bm.edges, sides=0)
        for _ in range(5):
            bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm.normal_update()
        for v in bm.verts:
            v.co += v.normal * gonfle
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
        bm.to_mesh(o.data)
        bm.free()
        co = np.array([v.co for v in o.data.vertices])
        pli = (lib.fbm(co * (1, 1, 5), 16, graine) - .5) * .020 + (lib.fbm(co, 40, graine + 1) - .5) * .006
        no = np.array([v.normal for v in o.data.vertices])
        o.data.vertices.foreach_set("co", (co + no * pli[:, None]).astype(np.float32).ravel())
        o.data.materials.clear()
        o.data.materials.append(mat)
        o.data.polygons.foreach_set("material_index", [0] * len(o.data.polygons))
        lib.boite(o, 1.4)
        o.data.shade_smooth()
        a = np.array([v.co for v in o.data.vertices])
        centre = V(((a[:, 0].max() + a[:, 0].min()) / 2, (a[:, 1].max() + a[:, 1].min()) / 2, (a[:, 2].max() + a[:, 2].min()) / 2))
        o.data.transform(Matrix.Translation(-centre))
        if renverse:
            o.data.transform(Matrix.Rotation(math.pi, 4, "X"))
        o.data.transform(Matrix.Rotation(tourne, 4, "Z"))
        a = np.array([v.co for v in o.data.vertices])
        o.data.transform(Matrix.Translation((x, .20, z_haut - a[:, 2].max())))
        a = np.array([v.co for v in o.data.vertices])
        res = [o]
        rng = random.Random(graine)
        haut, bas = a[:, 2].max(), a[:, 2].min()
        for q in (.10, .38, .66, .90):                        # les ficelles serrent la toile
            z = bas + (haut - bas) * q + rng.uniform(-.02, .02)
            bande = a[np.abs(a[:, 2] - z) < .018]
            if len(bande) > 8:
                cx, cy = bande[:, 0].mean(), bande[:, 1].mean()
                pts = []
                for t in np.linspace(0, math.tau, 40)[:-1]:
                    d = np.array((math.cos(t), math.sin(t)))
                    r = float(np.percentile((bande[:, :2] - (cx, cy)) @ d, 99)) + .002
                    pts.append((cx + d[0] * r, cy + d[1] * r, z + rng.uniform(-.004, .004)))
                res.append(lib.tube("lien", pts, .0042, fic, n=5, ferme=True))
        sommet = a[a[:, 2] > haut - .03].mean(0)
        res.append(lib.tube("crochet", lib.courbe([(x, .22, 1.99), (x + .03, .21, 1.95), (x, .20, 1.91), (sommet[0] - .02, sommet[1], haut + .05), (sommet[0], sommet[1], haut - .05)], 20), .009, fer, n=8))
        res.append(details.flaque((x + rng.uniform(-.05, .05), .18, .041), rng.uniform(.09, .17), graine, .0016, details.sang(), 60, .5))
        res.append(details.coulure((float(sommet[0]) + .01, float(a[:, 1].min()) + .02, bas + .01), .11, .0045, graine, details.sang(False)))
        return res

    def torse(co, pts):
        return (co[:, 2] < pts["Neck"].z + .03) & (co[:, 2] > pts["L Calf"].z + .12) & (np.abs(co[:, 0]) < abs(pts["L UpperArm"].x) + .015)

    def jambe(co, pts):
        return (co[:, 2] < pts["L Thigh"].z - .03) & (co[:, 0] > .012)
    obs += emmaillote("Male_Adult_06", torse, linge, 71, -.64, 1.86, .35)
    obs += emmaillote("Female_Adult_11", jambe, pap, 73, -.08, 1.88, -.5, True, .010)
    obs += emmaillote("Female_Adult_09", torse, pap, 77, .50, 1.84, -.3)
    # un bras qui a glissé hors du linge : la main, l'alliance
    bras, pts, depart, axe = betes.bras_seul("Male_Adult_01", "L", .55, 79, style="noye", doigts=20)
    f_, h = pts["L Forearm"], pts["L Hand"]
    R = (h - f_).normalized().rotation_difference(V((.05, -.06, -1)).normalized()).to_matrix().to_4x4()
    M = Matrix.Translation((-.47, .02, 1.04)) @ R @ Matrix.Translation(-h)
    lib.transformer([bras], M)
    obs.append(bras)
    q = M @ pts["L Finger31"]
    obs.append(anneau(tuple(q), .0105, .0019, lib.matiere("or", teinte=(.95, .66, .26), rug=.12, metal=1.0), (0, 0, 0)))
    # les étagères et les paquets datés
    etiq = lib.matiere("etiquette", teinte=(.70, .64, .50), rug=.7)
    noms = [("L., 2017", -.78, 1.0), ("C., 2020", -.35, 1.0), ("O.", .10, 1.0), ("O.", .50, 1.0), ("O.", .86, 1.0),
            ("A., pour les\ngrandes occasions", .62, .52)]
    for z in (.45, .93):
        obs.append(lib.cube("etagere", (W - .14, .34, .025), (0, .60, z - .012), zinc, biseau=.004))
    rng = random.Random(15)
    for i, (t, x, z) in enumerate(noms):
        grand = z < .8
        demi = (.25, .14, .14) if grand else (.155, .12, .085 + .015 * (i % 2))
        z0 = (.45 if grand else .93) + demi[2]
        obs += paquet((x, .55, z0), demi, 80 + i, pap, fic, rng.uniform(-.12, .12))
        yf = .55 - demi[1] - .022
        obs.append(lib.cube("etiq", (.30 if grand else .17, .004, .095 if grand else .060), (x, yf, z0 - .01), etiq, rot=(0, rng.uniform(-.08, .08), 0)))
        obs.append(texte(t, .030 if grand else .034, (x, yf - .0035, z0 - .01), encre()))
    for i, x in enumerate((-.80, -.38, .02)):
        obs += paquet((x, .55, .45 + .09), (.17, .12, .09), 90 + i, pap, fic, rng.uniform(-.3, .3))
    for i in range(70):
        x = rng.uniform(-1.0, 1.0)
        obs.append(lib.tube("glacon", [(x, -.78, H - .0), (x, -.78, H - rng.uniform(.02, .10))], [.006, .0005], lib.matiere("glace", teinte=(.8, .9, 1.0), rug=.05, genre="verre", alpha=.35), n=5))
    obs.append(details.flaque((.25, -.30, .042), .24, 33, .002, details.sang(), 90, .7))
    obs += betes.empreinte_main((-1.066, -.25, 1.15), 0, .9, 35, details.sang(), .30, (1, 0, 0))
    return obs, {"vues": [((.0, -2.9, 1.45), (0, 0, 1.1), 42, [((-1.2, -2.0, 2.2), 16, (1.0, .66, .4), .2), ((0, -.55, 2.0), 14, (.55, .72, 1.0), .5)], ""),
                          ((-.35, -1.1, 1.25), (-.55, .1, 1.0), 55, [((-.4, -.6, 1.9), 8, (.55, .72, 1.0), .2), ((-1.0, -1.2, 1.0), 3, (1.0, .6, .3), .2)], "_visage")]}


# ------------------------------------------------------------------ la cave du fournisseur
def bocal(p, r, h, contenu, graine, obs, etiquette_=None):
    rng = random.Random(graine)
    p = V(p)
    verre = lib.matiere("bocal", teinte=(.78, .84, .76), rug=.03, genre="verre", alpha=.09, spec=.8)
    liquide = lib.matiere("formol", teinte=(.45, .36, .10), rug=.04, genre="verre", alpha=.10)
    liege = bois("liege", (1.4, 1.05, .7), .8)
    obs.append(lib.revolution("bocal", [(0, 0), (r, 0), (r * 1.04, .012), (r * 1.04, h * .84), (r * .72, h * .93), (r * .72, h), (r * .78, h * 1.01)], verre, 32, tuple(p)))
    obs.append(lib.revolution("liquide", [(0, .006), (r * .96, .006), (r * .97, h * .76), (0, h * .765)], liquide, 28, tuple(p)))
    obs.append(lib.revolution("bouchon", [(r * .70, h * .99), (r * .76, h * 1.10), (0, h * 1.11)], liege, 24, tuple(p)))
    c = p + V((0, 0, h * .40))
    peau = lib.matiere("peau_formol", teinte=(.50, .36, .25), rug=.3)
    viscere = betes.chair(2, True)
    if contenu == "organe":
        obs.append(lib.patate("organe", tuple(c), (r * .62, r * .55, h * .24), viscere, graine, .55, 2.6, 4))
        for i in range(4):
            a = c + V((rng.uniform(-r, r) * .4, rng.uniform(-r, r) * .4, h * .16))
            obs.append(lib.tube("vaisseau", [a, a + V((rng.uniform(-.02, .02), 0, .05))], [.006, .003], viscere, n=6))
    elif contenu == "doigts":
        for i in range(7):
            a = p + V((rng.uniform(-r, r) * .55, rng.uniform(-r, r) * .55, .012 + rng.uniform(0, h * .3)))
            d = V((rng.uniform(-.5, .5), rng.uniform(-.5, .5), 1)).normalized()
            obs.append(lib.tube("doigt", [a, a + d * .032, a + d * .060], [.010, .0094, .0066], peau, n=10))
            obs.append(lib.patate("bout", tuple(a), (.0085,) * 3, betes.chair(1), i, .7, 3, 3))
            obs.append(lib.patate("ongle_b", tuple(a + d * .058 + V((0, -.006, 0))), (.0048, .002, .007), lib.matiere("ongle_nu", teinte=(.5, .32, .26), rug=.18), i, .02, 2, 2))
    elif contenu == "dents":
        email = lib.matiere("dent", teinte=(.66, .55, .33), rug=.2)
        or_ = lib.matiere("or", teinte=(.95, .66, .26), rug=.16, metal=1.0)
        for i in range(90):
            a, rr = rng.uniform(0, math.tau), rng.random() ** .5 * r * .9
            obs.append(lib.patate("dent", tuple(p + V((rr * math.cos(a), rr * math.sin(a), .012 + rng.random() * h * .22))), (.0055, .005, .009), or_ if i % 7 == 0 else email, i, .35, 2, 2,
                                  rot=(rng.uniform(-2, 2), rng.uniform(-2, 2), 0)))
    elif contenu == "yeux":
        blanc = lib.matiere("globe", teinte=(.62, .55, .45), rug=.06, spec=.8)
        iris = lib.matiere("iris_b", teinte=(.05, .09, .10), rug=.03)
        for i in range(6):
            q = p + V((rng.uniform(-r, r) * .55, rng.uniform(-r, r) * .5, .03 + h * .10 * i + rng.uniform(-.01, .01)))
            d = V((rng.uniform(-.4, .4), -1, rng.uniform(-.3, .3))).normalized()
            obs.append(lib.patate("globe", tuple(q), (.0145,) * 3, blanc, i, .04, 2, 3))
            obs.append(lib.patate("iris", tuple(q + d * .0132), (.0064, .0064, .0064), iris, i, .02, 2, 3))
            obs.append(lib.patate("pupille", tuple(q + d * .0182), (.0026,) * 3, lib.matiere("pupille", teinte=(.003, .002, .002), rug=.02), i, .0, 1, 2))
            obs.append(lib.tube("nerf", lib.courbe([q - d * .013, q - d * .025 + V((0, 0, -.008)), q - d * .030 + V((.006, 0, -.024))], 8), [.004, .0034, .003, .0026, .0022, .0018, .0014, .001], viscere, n=6))
    elif contenu == "cheveux":
        mat = lib.matiere("natte", teinte=(.030, .016, .008), rug=.35)
        for k in range(3):
            pts = [c + V((r * .5 * math.sin(t * 9 + k * 2.1), r * .28 * math.cos(t * 9 + k * 2.1), h * (.30 - .55 * t))) for t in np.linspace(0, 1, 26)]
            obs.append(lib.tube("tresse", pts, r * .17, mat, n=8))
        obs.append(anneau(tuple(c + V((0, 0, h * .29))), r * .40, .006, lib.matiere("ruban", teinte=(.25, .02, .02), rug=.5)))
    if etiquette_:
        carton = lib.matiere("carton", teinte=(.46, .36, .21), rug=.8)
        z = h * .50
        obs.append(lib.cube("etiq", (r * 1.55, .003, .052), tuple(p + V((0, -r * 1.07, z))), carton))
        obs.append(texte(etiquette_, .0175, tuple(p + V((0, -r * 1.07 - .003, z))), encre()))


def bocaux():
    """Le mur du fournisseur : 1,40 x 1,80."""
    m = bois("bois_cave", (.55, .42, .32), .7, "distressed_painted_planks")
    ms = bois("bois_noir", (.7, .55, .45), .45)
    rng = random.Random(44)
    obs = []
    x = -.70
    while x < .699:
        l = min(rng.uniform(.13, .19), .70 - x)
        obs.append(lib.cube("planche", (l - .006, .03, 1.80), (x + l / 2, .03, .90), m, biseau=.004))
        x += l
    for z in (.36, .78, 1.20, 1.60):
        obs.append(lib.cube("tablette", (1.40, .20, .03), (0, -.085, z - .015), ms, biseau=.004))
    rangs = {1.20: [("yeux", "nᵒ 31\n400 $"), ("organe", "Foie abîmé\n250 $"), ("doigts", "nᵒ 27\n400 $"), ("cheveux", "Fleuriste\n60 $"), ("dents", "150 $")],
             .78: [("organe", "nᵒ 28"), ("dents", "divers"), ("organe", "nᵒ 30\n150 $"), ("yeux", "bleus, paire"), ("doigts", "nᵒ 29")],
             .36: [("organe", None), ("cheveux", None), ("organe", None), ("organe", None)],
             1.60: [("cheveux", None), ("organe", None), ("yeux", None), ("organe", None), ("dents", None)]}
    for z, liste in rangs.items():
        n = len(liste)
        for i, (contenu, et) in enumerate(liste):
            x = -.55 + 1.10 * i / max(1, n - 1)
            r = rng.uniform(.070, .092) if n < 5 else rng.uniform(.062, .082)
            h = rng.uniform(.17, .235) if z < 1.6 else rng.uniform(.13, .18)
            bocal((x, -.095, z), r, h, contenu, int(z * 100) + i, obs, et)
    obs.append(lib.cube("lampe_rouge", (.05, .03, .02), (.60, -.02, 1.76), lib.matiere("veilleuse", teinte=(1.0, .55, .2), rug=.5, emission=6.0)))
    return obs, {"vues": [((.45, -1.85, 1.35), (0, -.05, .98), 45, [((-1.1, -1.0, 1.9), 16, (1.0, .66, .36), .15), ((1.0, -.7, 1.0), 6, (.6, .75, 1.0), .5), ((0, -.02, 1.56), 1.2, (1.0, .7, .4), .05)], ""),
                          ((-.33, -.78, 1.40), (-.20, -.1, 1.30), 60, [((-.8, -.6, 1.7), 6, (1.0, .66, .36), .08), ((.3, -.4, 1.2), 2, (.6, .75, 1.0), .3)], "_visage")]}


def chaussures():
    """Le tas : des chaussures de tout le monde, chacune son étiquette."""
    paires = []
    obs = []
    rng = random.Random(63)
    for i, who in enumerate(("Female_Adult_11", "Male_Adult_07", "Female_Adult_15", "Male_Adult_14", "Female_Adult_07", "Male_Adult_01")):
        o = betes.chaussures(who, (0, 0, 0), 200 + i)
        souliers = [x for x in o if x.name.startswith("Female") or x.name.startswith("Male") or "pieds" in x.name]
        for x in o:
            if x not in souliers:
                bpy.data.objects.remove(x)
        paires += souliers
    places = []
    for rang, (n, rayon, z) in enumerate(((14, .46, .045), (10, .30, .14), (6, .16, .235), (2, .05, .32))):
        for i in range(n):
            a = math.tau * i / n + rang + rng.uniform(-.2, .2)
            places.append(V((math.cos(a) * rayon * rng.uniform(.8, 1.1), math.sin(a) * rayon * .75 * rng.uniform(.8, 1.1), z + rng.uniform(-.015, .02))))
    for k, p in enumerate(places):
        src = paires[k % len(paires)]
        o = src.copy()
        o.data = src.data.copy()
        bpy.context.scene.collection.objects.link(o)
        a = np.array([v.co for v in o.data.vertices])
        centre = V(tuple((a.max(0) + a.min(0)) / 2))
        o.data.transform(Matrix.Translation(-centre))
        R = Matrix.Rotation(rng.uniform(0, math.tau), 4, "Z") @ Matrix.Rotation(rng.uniform(-.5, .5), 4, "Y") @ Matrix.Rotation(rng.uniform(-.55, .2), 4, "X") @ Matrix.Rotation(math.radians(-74), 4, "X")
        o.data.transform(Matrix.Translation(p) @ R)
        obs.append(o)
        if k % 2 == 0:
            q = p + V((rng.uniform(-.03, .03), -.075, .03))
            obs += betes.etiquette(q, 300 + k)
    for o in paires:
        bpy.data.objects.remove(o)
    bas = min(float(min(v.co.z for v in o.data.vertices)) for o in obs if o.type == "MESH" and o.name.split(".")[0] not in ("ecrit", "ficelle", "etiq"))
    lib.placer(obs, Matrix.Translation((0, 0, -bas * .6)))
    return obs, {"vues": [((.6, -1.5, 1.0), (0, 0, .15), 50, [((-1.0, -.9, 1.2), 14, (1.0, .66, .36), .1), ((1.0, .4, 1.0), 4, (.55, .66, 1.0), .4)], "")]}


def couvercle_griffe():
    """Le couvercle, debout : ce qu'on voit de l'intérieur."""
    import peinture
    bois_ = bois("acajou", (.75, .42, .30), .22)
    L = 1.98
    h = L / 2
    plan = [(-.20, -h), (.20, -h), (.34, -h + .48), (.21, h), (-.21, h), (-.34, -h + .48)]
    contour = [(x, h - y) for x, y in plan]                      # debout : la tête en haut (z), largeur en x
    n = len(contour)
    P = peinture.Planche(-.36, .36, -.01, L + .01, .00085, "dark_wood", .8, (.75, .46, .30), .5)
    X, Z = P.X, P.Y
    rng = random.Random(7)
    # le satin capitonné, et là où il a été arraché
    satin = np.array((.56, .50, .43)) * (.88 + .2 * P.bruit(300, 2))[..., None]
    losange = np.minimum(np.abs(((X + Z) / .14) % 1 - .5), np.abs(((X - Z) / .14) % 1 - .5))
    satin = satin * (1 - .30 * lib.lisse(losange, .06, .0))[..., None] * (1 - .25 * lib.lisse(P.bruit(7, 5), .5, .75))[..., None]
    dechire = np.zeros_like(X)
    for (cx, cz), rx, rz in (((-.06, 1.50), .15, .26), ((.10, 1.42), .13, .24), ((.02, 1.68), .12, .14), ((-.12, 1.24), .08, .14), ((.13, 1.20), .08, .13)):
        d = np.hypot((X - cx) / rx, (Z - cz) / rz) + 1.3 * (P.bruit(14, int(cz * 10)) - .5) + .5 * (P.bruit(45, 3) - .5)
        dechire = np.maximum(dechire, lib.lisse(d, 1.02, .9))
    fibres = lib.lisse(P.bruit(120, 8, (6, .25, 1)), .55, .68)
    bord = np.clip(dechire * (1 - dechire) * 4, 0, 1)
    k = (dechire * (1 - .5 * fibres * lib.lisse(P.bruit(9, 9), .45, .65)))[..., None]
    P.C = satin * (1 - k) + P.C * k
    P.C += bord[..., None] * fibres[..., None] * .18
    P.relief += 2.5 * (1 - dechire) + 1.2 * fibres * bord
    P.rug = .55 * (1 - dechire) + .4 * dechire
    for c, n_g, long in (((-.10, 1.66), 4, .42), ((.04, 1.70), 4, .50), ((.12, 1.60), 4, .40), ((-.04, 1.55), 4, .36), ((-.14, 1.36), 4, .24), ((.14, 1.32), 4, .26), ((.0, 1.40), 3, .30)):
        a = (c[0] + rng.uniform(-.02, .02), c[1])
        b = (a[0] + rng.uniform(-.06, .06), a[1] - long)
        P.griffures(a, b, n_g, .020, int(a[1] * 100) + n_g)
        P.sang(P.trainee((b[0], b[1] + long * .35), (b[0], b[1] - .06), .030, .012, int(b[1] * 100), 300) * .9, .4, 1)
    for k_, (x, z, cap) in enumerate(((-.17, 1.30, 1.9), (.16, 1.58, 1.1), (.05, 1.14, 1.5), (-.13, 1.72, 2.3))):
        P.sang(P.main((x, z), cap, .95, .16 if k_ % 2 else 0.0, 40 + k_), 1, 40 + k_)
    for x, z in ((-.08, 1.20), (.11, 1.24), (.02, .99)):
        P.sang(P.flaque((x, z), .028, int(x * 100) + 50) * .9, 0, 3)
        for i in range(3):
            xx = x + rng.uniform(-.02, .02)
            m_, _t = P.capsule((xx, z), (xx + rng.uniform(-.006, .006), z - rng.uniform(.08, .26)), .0045, .0018, bord=.4)
            P.sang(m_, .5, 60 + i)
    encre_ = P.matiere("couvercle_peint")

    def plaque(k_, y0, y1, mat, nom):
        verts = [(x * k_, y, (z - h) * (.5 + k_ / 2) + h) for y in (y1, y0) for x, z in contour]
        faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        o = lib.objet(nom, verts, faces, mat, lisser=False)
        lib.boite(o)
        return o
    obs = [plaque(1.0, -.0, .045, bois_, "couvercle")]
    dedans = plaque(.90, -.012, .0, encre_, "satin")
    P.uv_mur(dedans)
    obs.append(dedans)
    Y = -.0135
    sang = details.sang(False)
    for x, z in ((-.07, 1.30), (.09, 1.27), (-.02, 1.74)):
        o = ongle((0, 0, 0), 0, 1.0, False)
        lib.placer(o, Matrix.Translation((x, Y - .003, z)) @ Matrix.Rotation(rng.uniform(-1, 1), 4, "Y") @ Matrix.Rotation(math.pi / 2, 4, "X"))
        lib.transformer(o, Matrix())
        obs += o
    fil = betes.tissu_tache("capiton", (.55, .50, .44), 41, .5)
    for i in range(26):
        x, z = rng.uniform(-.2, .2), rng.uniform(1.3, 1.78)
        obs.append(lib.tube("lambeau", lib.courbe([(x, Y, z), (x + rng.uniform(-.015, .015), Y - .022, z - .025), (x + rng.uniform(-.02, .02), Y - .008, z - rng.uniform(.05, .10))], 8), .0016, fil, n=4))
    obs.append(texte("JE SUIS VIVANT", .066, (.0, Y - .002, .86), sang, police=ENCRE))
    for i, x in enumerate((-.17, -.04, .09, .16)):
        obs.append(details.coulure((x, Y - .003, .825), .05 + .03 * (i % 3), .0024, 90 + i, sang))
    lib.transformer(obs, Matrix.Rotation(-.05, 4, "X"))
    return obs, {"vues": [((.5, -2.4, 1.5), (0, 0, 1.15), 55, [((-1.0, -1.2, 1.9), 18, (1.0, .66, .36), .1), ((1.1, -.8, 1.0), 4, (.55, .66, 1.0), .4)], ""),
                          ((.04, -.95, 1.48), (0, -.02, 1.42), 55, [((-.5, -.6, 1.9), 6, (1.0, .66, .36), .08), ((.5, -.3, 1.2), 1.5, (.55, .66, 1.0), .3)], "_visage")]}


def main_cercueil():
    """Une main qui sort de la boîte, les ongles retournés. Origine : le bord qu'elle agrippe ; les doigts vers l'avant."""
    bras, pts, depart, axe = betes.bras_seul("Male_Adult_11", "R", .9, 111, [((-.66, .0, 1.33), .05, (.22, .014, .008), .9), ((-.74, -.02, 1.29), .045, (.14, .006, .004), 1.0), ((-.76, .03, 1.29), .04, (.20, .010, .006), 1.0),
                                                              ((-.72, .02, 1.31), .035, (.10, .004, .004), .8)], doigts=0, style="mort")
    h = pts["R Hand"]
    i2 = pts["R Finger2"]
    u = (i2 - h).normalized()
    n_paume = (i2 - h).normalized().cross((pts["R Finger1"] - pts["R Finger4"]).normalized()).normalized()
    if n_paume.dot(V((0, 0, -1))) < 0:
        n_paume = -n_paume
    obs = [bras]
    M = betes.orienter(obs, i2, i2 - h, -n_paume, (0, 0, .012))
    # les dernières phalanges se referment sur le bord
    a = np.array([v.co for v in bras.data.vertices])
    plie = a[:, 0] > .012
    pivot = V((.012, 0, .008))
    R = Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(64), 4, "Y") @ Matrix.Translation(-pivot)
    for i in np.flatnonzero(plie):
        bras.data.vertices[i].co = R @ bras.data.vertices[i].co
    bras.data.update()
    rng = random.Random(5)
    a = np.array([v.co for v in bras.data.vertices])
    bouts = a[a[:, 0] > np.percentile(a[:, 0], 97)]
    for k in range(4):
        p = bouts[rng.randrange(len(bouts))]
        obs.append(details.coulure(tuple(p), rng.uniform(.03, .09), .0026, k, details.sang(False)))
        obs.append(details.flaque((p[0] - .004, p[1], p[2] + .001), .0075, k, .0012, details.sang(), 16, .6))
    bois_ = bois("acajou", (.75, .42, .30), .22)
    obs.append(lib.cube("bord", (.03, .34, .034), (0.0, 0, -.018), bois_, biseau=.006))
    frais = lib.matiere("bois_frais", teinte=(.34, .19, .09), rug=.75)
    for k in range(7):
        y = -.10 + .03 * k
        obs.append(lib.tube("griffe", [(-.014, y, .0005), (.006, y + rng.uniform(-.008, .008), .0005), (.0165, y, -.012)], [.0012, .002, .001], frais, n=4))
    lib.transformer(obs, Matrix.Rotation(-math.pi / 2, 4, "Z"))
    return obs, {"vues": [((.24, -.40, .22), (0, .02, 0), 70, [((-.3, -.3, .35), 3.5, (1.0, .66, .36), .05), ((.3, .1, .3), 1.2, (.55, .66, 1.0), .2)], "")]}


# ------------------------------------------------------------------ Désiré
def grenier():
    """Les planches de son grenier : les bâtons, les ongles qui montent, la ligne d'eau."""
    import peinture
    W, H = 3.0, 2.2
    P = peinture.Planche(-W / 2, W / 2, 0, H, .0016, "distressed_painted_planks", 1.3, (.62, .52, .40), .7)
    X, Y = P.X, P.Y
    rng = random.Random(19)
    # la ligne d'eau, à hauteur de menton ; dessous, la vase
    onde = 1.50 + .012 * (P.bruit(3, 4) - .5) * 2
    sous = lib.lisse(Y, onde + .004, onde - .012)
    vase = np.array((.085, .068, .040)) * (.7 + .6 * P.bruit(14, 5))[..., None]
    P.C = P.C * (1 - (.62 * sous)[..., None]) + vase * (.62 * sous)[..., None]
    trait = lib.lisse(np.abs(Y - onde - .004), .020, .004)
    P.C = P.C * (1 - (.75 * trait)[..., None]) + np.array((.20, .16, .09)) * (.75 * trait)[..., None]
    for h_, f in ((1.42, .4), (1.30, .25), (1.55, .3)):
        P.C *= (1 - f * lib.lisse(np.abs(Y - h_ - .02 * (P.bruit(2, int(h_ * 10)) - .5)), .012, .0))[..., None]
    P.C *= (1 - .45 * lib.lisse(P.bruit(5, 8), .55, .75))[..., None]
    # trois groupes de bâtons
    for g, (x0, n) in enumerate(((-.98, 24), (-.50, 31), (-.05, 17))):
        for i in range(n):
            col, lig = i % 8, i // 8
            x = x0 + .042 * col + rng.uniform(-.004, .004)
            y = 1.90 - .10 * lig - .015 * g
            if col % 5 == 4:
                a, b = (x - .17, y - .012), (x - .012, y + .05)
            else:
                a, b = (x + rng.uniform(-.004, .004), y), (x + rng.uniform(-.008, .008), y + .06 + rng.uniform(-.008, .008))
            clair, _t = P.capsule(a, b, .0038, .0026, bord=.4)
            P.C = P.C * (1 - clair[..., None]) + np.array((.72, .62, .44)) * clair[..., None]
            P.relief -= 1.2 * clair
    # les traces d'ongles, qui montent
    for k in range(30):
        x = rng.uniform(.25, 1.30)
        y = rng.uniform(.35, 1.30) + .55 * (k / 30)
        P.griffures((x, y), (x + rng.uniform(-.07, .07), min(2.15, y + rng.uniform(.18, .55))), rng.choice((3, 4, 4)), .017, 100 + k)
        if k % 3 == 0:
            P.sang(P.trainee((x, y - .02), (x, min(2.1, y + .3)), .030, .012, 200 + k, 260) * .85, .2, k)
    for k, (x, y, c) in enumerate(((.55, 1.72, 1.7), (.92, 1.86, 1.4), (1.12, 1.55, 1.8))):
        P.sang(P.main((x, y), c, .95, .28, 300 + k) * .85, .2, 300 + k)
    m = P.matiere("grenier_peint")
    obs = []
    x = -W / 2
    while x < W / 2 - .001:
        l = min(rng.uniform(.15, .22), W / 2 - x)
        o = lib.cube("planche", (l - .007, .035, H), (x + l / 2, .0175 + rng.uniform(0, .004), H / 2), m, biseau=.005)
        P.uv_mur(o)
        obs.append(o)
        x += l
    clou = lib.matiere("fer_noir", teinte=(.05, .045, .04), rug=.35, metal=.9)
    x = -W / 2 + .1
    while x < W / 2:
        for z in (.12, 1.1, 2.08):
            obs.append(lib.patate("clou", (x, -.004, z + rng.uniform(-.01, .01)), (.007, .004, .007), clou, 1, .2, 2, 2))
        x += .18
    obs.append(lib.cube("noir", (W, .02, H), (0, .05, H / 2), lib.matiere("noir", teinte=(.004, .003, .003), rug=.9)))
    for x, z, cap in ((.62, 1.93, .4), (1.02, 2.02, -1.1), (.41, 1.62, 2.2)):
        o = ongle((0, 0, 0), 0, 1.0, False)
        lib.placer(o, Matrix.Translation((x, -.005, z)) @ Matrix.Rotation(cap, 4, "Y") @ Matrix.Rotation(math.pi / 2, 4, "X"))
        lib.transformer(o, Matrix())
        obs += o
    return obs, {"vues": [((.6, -3.3, 1.4), (0, 0, 1.15), 45, [((-1.8, -1.3, 2.0), 40, (1.0, .66, .36), .15), ((1.8, -1.0, 1.2), 8, (.55, .66, 1.0), .6)], ""),
                          ((.55, -.95, 1.70), (.65, 0, 1.68), 50, [((-.1, -.7, 2.1), 8, (1.0, .66, .36), .08), ((1.3, -.5, 1.4), 2, (.55, .66, 1.0), .3)], "_visage")]}


def transistor_pieces():
    """Le poste à piles : 24 x 8 x 15 cm, base à z = 0, cadran vers -y."""
    coque = lib.tex_matiere("cuir_poste", "brown_leather", (.55, .28, .16), .4)
    chrome = lib.matiere("chrome", teinte=(.55, .54, .50), rug=.18, metal=1.0)
    grille = lib.matiere("grille_poste", teinte=(.016, .014, .012), rug=.5)
    cadran = lib.matiere("cadran", teinte=(1.0, .62, .18), rug=.3, emission=3.0)
    rouge = lib.matiere("voyant", teinte=(1.0, .03, .01), rug=.2, emission=9.0)
    obs = [lib.cube("boitier", (.24, .078, .15), (0, 0, .075), coque, biseau=.016, segments=3),
           lib.cube("facade", (.212, .006, .118), (0, -.040, .068), chrome, biseau=.002),
           lib.cube("grille", (.108, .004, .098), (-.042, -.0435, .068), grille)]
    for i in range(12):
        obs.append(lib.tube("latte", [(-.092, -.046, .024 + .008 * i), (.008, -.046, .024 + .008 * i)], .0016, chrome, n=6))
    obs.append(lib.cube("vitre", (.072, .004, .036), (.056, -.0438, .100), cadran))
    obs.append(lib.cube("aiguille", (.0016, .002, .034), (.047, -.047, .100), grille))
    for i in range(9):
        obs.append(lib.cube("cran", (.0009, .002, .007), (.026 + .0075 * i, -.0468, .112), grille))
    for x in (.036, .078):
        obs.append(lib.tube("bouton", [(x, -.043, .045), (x, -.058, .045)], .015, chrome, n=20))
        obs.append(lib.tube("repere", [(x, -.0595, .045), (x + .008, -.0595, .056)], .0014, grille, n=5))
    obs.append(lib.patate("voyant", (.092, -.045, .072), (.0042, .0032, .0042), rouge, 1, .0, 1, 2))
    obs.append(lib.tube("poignee", lib.courbe([(-.085, 0, .148), (-.07, 0, .178), (.07, 0, .178), (.085, 0, .148)], 24), .0062, coque, n=10))
    obs.append(lib.tube("antenne", [(.096, .022, .150), (.150, .03, .34), (.175, .034, .43)], [.0028, .0022, .0016], chrome, n=8))
    return obs


def transistor():
    return transistor_pieces(), {"vues": [((.25, -.55, .28), (0, 0, .08), 70, [((-.4, -.4, .5), 4, (1.0, .66, .36), .06), ((.4, .1, .4), 1.5, (.55, .66, 1.0), .2)], "")]}


def studio_radio():
    """La table du studio : lunettes brisées, casque, pantoufle restée dessous, câble tendu."""
    ms = bois("bois_studio", (.85, .66, .50), .35)
    Z = .74
    obs = [lib.cube("plateau", (1.10, .62, .038), (0, 0, Z - .019), ms, biseau=.006)]
    for x in (-.49, .49):
        for y in (-.25, .25):
            obs.append(lib.tube("pied", [(x, y, 0), (x, y, Z - .03)], [.018, .026], ms, n=10))
    chrome = lib.matiere("chrome", teinte=(.55, .54, .50), rug=.18, metal=1.0)
    noir = lib.matiere("bakelite", teinte=(.008, .007, .006), rug=.18)
    # la console et son voyant rouge
    obs.append(lib.cube("console", (.34, .20, .11), (-.32, .12, Z + .055), noir, biseau=.012))
    for i in range(5):
        obs.append(lib.tube("potar", [(-.44 + .06 * i, .018, Z + .045), (-.44 + .06 * i, -.002, Z + .045)], .016, chrome, n=16))
    obs.append(lib.patate("voyant", (-.19, .018, Z + .092), (.011, .009, .011), lib.matiere("voyant", teinte=(1.0, .03, .01), rug=.2, emission=12.0), 1, .0, 1, 3))
    obs.append(texte("ANTENNE", .020, (-.27, .0165, Z + .092), lib.matiere("plaque", teinte=(.6, .5, .3), rug=.4, metal=.5)))
    # le micro sur son pied
    obs.append(lib.revolution("socle", [(0, 0), (.065, 0), (.06, .014), (.012, .022), (0, .022)], noir, 32, (.10, .10, Z)))
    obs.append(lib.tube("tige", [(.10, .10, Z + .02), (.10, .09, Z + .20), (.13, .04, Z + .28)], .009, chrome, n=10))
    obs.append(lib.patate("micro", (.135, .030, Z + .295), (.036, .052, .036), chrome, 2, .02, 1, 4, rot=(.5, 0, -.4)))
    for i in range(6):
        obs.append(anneau((.135, .030 - .030 + .012 * i, Z + .295 - .014 + .0055 * i), .037, .0014, noir, (math.radians(64), 0, -.4)))
    # le casque, jeté
    obs.append(lib.tube("arceau", lib.courbe([(.26, -.12, Z + .025), (.24, -.03, Z + .05), (.31, .05, Z + .05), (.41, .02, Z + .025)], 30), .009, noir, n=10))
    for c, r in (((.26, -.13, Z + .024), (1.35, .3, 0)), ((.42, .01, Z + .024), (1.45, -.4, 0))):
        obs.append(lib.revolution("coque", [(0, -.022), (.034, -.020), (.043, 0), (.040, .012), (.022, .016), (0, .016)], noir, 28, c))
        obs[-1].rotation_euler = r
        obs.append(anneau((c[0], c[1], c[2] + .014), .030, .011, lib.matiere("mousse", teinte=(.012, .009, .008), rug=.9), (r[0] - 1.4, r[1], 0)))
    # les lunettes brisées, dans un peu de sang
    mont = laiton("monture", (.55, .40, .18))
    verre = lib.matiere("verre_lunettes", teinte=(.75, .82, .86), rug=.02, genre="verre", alpha=.18, spec=1.0)
    for dx, tord in ((-.034, 0), (.034, .5)):
        c = V((-.02 + dx, -.16, Z + .008 + (.008 if tord else 0)))
        obs.append(anneau(tuple(c), .028, .0022, mont, (tord * .5, tord * .3, 0)))
    obs.append(lib.tube("pont", [(-.028, -.16, Z + .010), (-.02, -.166, Z + .022), (-.012, -.16, Z + .012)], .0018, mont, n=6))
    obs.append(lib.tube("branche", [(-.082, -.16, Z + .008), (-.10, -.11, Z + .004), (-.095, -.04, Z + .003)], .0018, mont, n=6))
    obs.append(lib.tube("branche2", [(.066, -.16, Z + .016), (.11, -.20, Z + .004), (.17, -.19, Z + .003)], .0018, mont, n=6))
    rng = random.Random(12)
    for i in range(34):
        p = V((-.054 + rng.gauss(0, .035), -.16 + rng.gauss(0, .03), Z + .0012))
        a = rng.uniform(0, math.tau)
        v = [p + V((math.cos(a + k * 2.2) * rng.uniform(.003, .013), math.sin(a + k * 2.2) * rng.uniform(.003, .013), 0)) for k in range(3)]
        obs.append(lib.objet("eclat", v, [(0, 1, 2)], verre, lisser=False))
    for i in range(4):
        a_, b_ = V((.014, -.16, Z + .016)), None
        an = rng.uniform(0, math.tau)
        obs.append(lib.tube("felure", [a_, a_ + V((math.cos(an) * .026, math.sin(an) * .026, 0))], .0004, lib.matiere("felure", teinte=(.8, .85, .9), rug=.1), n=4))
    obs.append(details.flaque((-.055, -.175, Z), .045, 3, .0016, details.sang(False), 48, .8))
    obs.append(details.flaque((-.09, -.27, Z), .018, 4, .0012, details.sang(False), 32, .7))
    obs += betes.empreinte_main((.14, -.20, Z + .0006), math.radians(200), .95, 8, details.sang(), .16)
    obs.append(details.coulure((-.09, -.313, Z - .002), .16, .003, 5, details.sang(False)))
    # le câble, tendu depuis le mur jusqu'au casque
    obs.append(lib.tube("cable", [(.42, .02, Z + .03), (.56, .06, Z + .05), (1.45, .24, 1.04)], .0042, noir, n=8))
    obs.append(lib.tube("cable2", lib.courbe([(.26, -.13, Z + .02), (.30, -.05, Z + .006), (.38, -.06, Z + .012), (.42, .0, Z + .02)], 16), .0042, noir, n=8))
    # la pantoufle restée sous la table
    feutre = lib.tex_matiere("feutre_pantoufle", "velour_velvet", (.20, .06, .05), .95)
    semelle = lib.matiere("semelle", teinte=(.03, .022, .014), rug=.7)
    pant = [lib.patate("semelle", (0, 0, .008), (.052, .128, .008), semelle, 1, .06, 2, 4), lib.patate("dessus", (0, -.045, .030), (.052, .075, .030), feutre, 2, .1, 2, 4),
            anneau((0, .022, .024), .034, .010, feutre, (.25, 0, 0))]
    lib.placer(pant, Matrix.Translation((.16, -.12, 0)) @ Matrix.Rotation(.9, 4, "Z"))
    obs += pant
    return obs, {"vues": [((.65, -1.35, 1.45), (0, -.05, .66), 50, [((-1.0, -.8, 1.7), 18, (1.0, .66, .36), .12), ((1.0, .4, 1.4), 5, (.55, .66, 1.0), .5)], ""),
                          ((.12, -.55, 1.12), (-.02, -.16, .74), 60, [((-.5, -.5, 1.3), 4, (1.0, .66, .36), .06), ((.4, -.1, 1.1), 1.5, (.55, .66, 1.0), .2)], "_visage")]}


def chapeau_flot():
    """Son chapeau, qui la suit sur l'eau."""
    paille = lib.tex_matiere("paille_dame", "brown_leather", (1.7, 1.35, .72), .75)
    ruban = lib.matiere("ruban_violet", teinte=(.055, .012, .10), rug=.5)
    obs = [lib.revolution("chapeau", [(.21, .012), (.19, .004), (.10, .006), (.092, .016), (.088, .060), (.072, .082), (.030, .094), (0, .090)], paille, 48),
           lib.revolution("ruban", [(.0935, .018), (.090, .046)], ruban, 48)]
    for s in (1, -1):
        obs.append(lib.tube("brin", lib.courbe([(.09, s * .01, .03), (.20, s * .05, .016), (.30, s * .03, .006), (.40, s * .10, .002)], 24), [.008] * 24, ruban, n=6))
    fleur = lib.matiere("fleur_fanee", teinte=(.30, .22, .13), rug=.7)
    for i in range(16):
        a = i * 2.4
        obs.append(lib.patate("petale", (-.075 + .022 * math.cos(a), .058 + .022 * math.sin(a), .052 + .004 * (i % 3)), (.016, .010, .005), fleur, i, .4, 3, 2, rot=(0, .4, a)))
    gris = lib.matiere("cheveu_gris", teinte=(.25, .23, .21), rug=.22)
    obs += cheveux((-.02, -.085, .02), 26, .22, gris, 9, 0, .0004)
    obs.append(details.flaque((.04, -.04, .093), .030, 3, .002, details.sang(), 40, .7))
    lib.transformer(obs, Matrix.Rotation(.09, 4, "Y") @ Matrix.Translation((0, 0, -.012)))
    return obs, {"vues": [((.4, -.6, .4), (0, 0, .03), 60, [((-.5, -.4, .6), 5, (1.0, .66, .36), .08), ((.4, .2, .5), 2, (.55, .66, 1.0), .3)], "")]}


def trompette():
    """La trompette écrasée. Pavillon vers l'avant."""
    cuivre = laiton("cuivre_trompette", (.78, .56, .22), .22)
    nacre = lib.matiere("nacre", teinte=(.72, .70, .66), rug=.12)
    obs = []
    R = .0058
    obs.append(lib.tube("embouchure_tube", [(-.245, 0, .030), (-.12, .002, .028), (-.02, .012, .020), (.06, .0, .030)], R, cuivre, n=12))
    obs.append(lib.tube("bec", [(-.275, 0, .030), (-.262, 0, .030), (-.245, 0, .030)], [.0105, .006, .0058], cuivre, n=16))
    obs.append(lib.tube("coude", lib.courbe([(.06, .0, .030), (.10, .012, .034), (.11, .045, .028), (.08, .062, .022), (.02, .058, .018), (-.09, .052, .024), (-.135, .040, .030), (-.13, .02, .034), (-.09, .012, .030)], 40), R * 1.05, cuivre, n=12))
    obs.append(lib.tube("branche_pavillon", lib.courbe([(-.135, .040, .030), (-.14, -.02, .040), (-.10, -.045, .044), (.0, -.040, .034), (.08, -.046, .040), (.155, -.040, .038)], 36), [R * (1.0 + .9 * i / 35) for i in range(36)], cuivre, n=14))
    # le pavillon, enfoncé d'un côté
    pav = lib.revolution("pavillon", [(.011, 0), (.015, .035), (.023, .066), (.040, .090), (.063, .103), (.066, .105)], cuivre, 48)
    a = np.array([v.co for v in pav.data.vertices])
    ang = np.arctan2(a[:, 1], a[:, 0])
    k = np.exp(-((np.angle(np.exp(1j * (ang - 2.3)))) / .7) ** 2) * lib.lisse(a[:, 2], .03, .10)
    a[:, 0] *= 1 - .55 * k
    a[:, 1] *= 1 - .55 * k
    a += ((lib.fbm(a, 60, 3) - .5) * .014 * lib.lisse(a[:, 2], .02, .09))[:, None]
    pav.data.vertices.foreach_set("co", a.astype(np.float32).ravel())
    pav.data.update()
    pav.location, pav.rotation_euler = (.155, -.040, .042), (0, math.radians(94), 0)
    obs.append(pav)
    for i, x in enumerate((-.055, -.022, .011)):
        tord = (.0, .55, -.15)[i]
        obs.append(lib.tube("piston", [(x, .006, -.0), (x, .006, .072)], .011, cuivre, n=18))
        haut = V((x + .022 * tord, .006, .100 - .012 * abs(tord)))
        obs.append(lib.tube("tige_p", [(x, .006, .070), haut], .0042, cuivre, n=8))
        obs.append(lib.patate("bouton", tuple(haut), (.0085, .0085, .0038), nacre, i, .0, 1, 3, rot=(0, tord, 0)))
    obs.append(lib.tube("coulisse", [(.11, .045, .028), (.135, .062, .004), (.162, .092, .004)], R, cuivre, n=10))        # arrachée
    obs.append(details.flaque((-.20, .012, 0), .030, 7, .0012, details.sang(False), 48, .8))
    obs.append(details.flaque((.03, -.07, 0), .018, 8, .001, details.sang(False), 32, .8))
    obs += betes.empreinte_main((.205, -.040, .092), 1.2, .55, 3, details.sang(), .0)
    bas = .0
    lib.transformer(obs, Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Translation((0, 0, bas)))
    return obs, {"vues": [((.45, -.45, .42), (0, 0, .03), 60, [((-.5, -.4, .6), 5, (1.0, .66, .36), .08), ((.4, .2, .5), 2, (.55, .66, 1.0), .3)], "")]}


REGISTRE = {"SM_ragout_assiette": assiette, "SM_ragout_marmite": marmite, "SM_ragout_chambre": chambre, "SM_bocaux": bocaux, "SM_chaussures": chaussures,
            "SM_couvercle_griffe": couvercle_griffe, "SM_main_cercueil": main_cercueil, "SM_grenier": grenier, "SM_transistor": transistor,
            "SM_studio": studio_radio, "SM_chapeau_flot": chapeau_flot, "SM_chien_trompette": trompette}
