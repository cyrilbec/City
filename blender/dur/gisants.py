"""Les corps : le vieux dans son fauteuil, les noyés, le gisant sous la couverture, le mort qui n'est pas mort, l'attaché.

Repère : avant vers -y (devient +X). Fauteuils : origine au sol sous l'assise, regard vers -y. Couchés : tête vers -y."""
import math
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import betes
import corps
import details
import lib
import table

V = Vector


def cheveux_mh(nom):
    return nom


def bvh(obs):
    """Arbre de rayons de plusieurs objets (au repère monde)."""
    bpy.context.view_layer.update()
    vs, fs = [], []
    for o in obs:
        n = len(vs)
        M = o.matrix_world
        vs += [M @ v.co for v in o.data.vertices]
        fs += [[n + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(vs, fs)


def baisse_bras(c, ecart=.0, avant=.0):
    """Bras le long du corps (le corps au repos les tient écartés)."""
    for cote, s in (("L", 1), ("R", -1)):
        e = c.os(f"{cote} UpperArm")
        c.bras(cote, (s * (abs(e.x) + .09 + ecart), e.y - avant, e.z - .52), coude_cote=.6, coude_bas=.3, coude_arriere=.5)


# ------------------------------------------------------------------ fauteuils
def fauteuil():
    obs = lib.modele("ArmChair_01", (.55, .47, .42), .7, "f_")
    a = np.array([v.co for o in obs for v in o.data.vertices])
    haut = a[:, 2].max()
    # le dossier doit être derrière (+y)
    dossier = a[a[:, 2] > haut * .85][:, 1].mean()
    if dossier < 0:
        lib.transformer(obs, Matrix.Rotation(math.pi, 4, "Z"))
    return obs


def assise_fauteuil(obs):
    """Hauteur du siège et des accoudoirs, demi-écart des accoudoirs."""
    arbre = bvh(obs)

    def hauteur(x, y):
        p, _n, _i, _d = arbre.ray_cast(V((x, y, 2.0)), V((0, 0, -1)))
        return p.z if p else 0.0
    siege = hauteur(0, -.05)
    profil = [(x, hauteur(x, -.08)) for x in np.linspace(.18, .50, 33)]
    acc = max(z for _x, z in profil)
    x = float(np.mean([x for x, z in profil if z > acc - .03]))
    return siege, acc, x


def assis_fauteuil(c, chaise, renverse=0.0, penche=0.0, visage=None, doigts=10, radio=False):
    siege, acc, ax = assise_fauteuil(chaise)
    c.poser("sit_chair_idle_neutral_01", .3, os_=[("Spine", "x", -renverse * .35), ("Spine1", "x", -renverse * .35),
                                                    ("Neck", "x", -renverse * .5), ("Neck", "y", penche * .6), ("Head", "y", penche * .4)], visage=visage)
    pel = c.os("Pelvis")
    # les bras sur les accoudoirs ou les mains sur le poste, exprimés dans le repère d'avant le placement
    T = V((-pel.x, -pel.y + .10, siege + .11 - pel.z))
    for cote, s in (("L", 1), ("R", -1)):
        if radio:
            cible = V((s * .135, -.20, siege + .235))
            c.bras(cote, cible - T, coude_cote=.9, coude_bas=.7, coude_arriere=.5)
            c.main(cote, (-s * .75, -.5, -.15), (-s * .5, 0, -.3))
        else:
            cible = V((s * min(ax, .34), -.17, acc + .035))
            c.bras(cote, cible - T, coude_cote=.6, coude_bas=.5, coude_arriere=1.0)
            c.main(cote, (s * .1, -1, -.2), (0, 0, -1))
        c.doigts(cote, doigts)
    ob = c.figer(au_sol=False, centre=None)
    ob.data.transform(Matrix.Translation(T))
    c.points = {k: T + v for k, v in c.points.items()}
    # les pieds au sol
    co = np.array([v.co for v in ob.data.vertices])
    bas = float(np.percentile(co[:, 2], 0.05))
    genou = c.points["L Calf"].z - .03
    k = co[:, 2] < genou
    co[k, 2] = (co[k, 2] - genou) * (genou / max(.05, genou - bas)) + genou
    ob.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
    ob.data.update()
    return ob, siege


def reperes_tete(c):
    yg, yd = c.points["LEye"], c.points["REye"]
    return dict(oeil_gauche=lib.ue(yg + V((0, -.012, 0))), oeil_droit=lib.ue(yd + V((0, -.012, 0))), crane=lib.ue(c.points["Head"] + V((0, 0, .19))),
                bouche=lib.ue(c.proche((0, c.avant - .007, c.bouche))[0]))


def visage_vues(c, loin=((1.1, -2.0, 1.45), (0, -.05, .75))):
    yeux = (c.points["LEye"] + c.points["REye"]) / 2
    n = c.points["MNose"] - c.points["Head"]
    n = V((n.x, n.y, n.z * .35)).normalized()
    cote = n.cross(V((0, 0, 1))).normalized()
    v = yeux + V((0, 0, -.035))
    chaud, froid = (1.0, .6, .28), (.55, .66, 1.0)
    return [(loin[0], loin[1], 55, [((-1.3, -1.4, 1.7), 22, chaud, .15), ((1.4, -.4, 1.3), 6, froid, .6)], ""),
            (v + n * .46 - cote * .10, v, 70, [(v + n * .5 + cote * .45 + V((0, 0, .1)), 6, chaud, .08), (v - cote * .6 + V((0, 0, .3)), 2, froid, .3)], "_visage")]


def bave(c, graine=0):
    """Un filet de salive au coin de la bouche qui ne se ferme plus."""
    eau = lib.matiere("salive", teinte=(.8, .82, .8), rug=.02, genre="verre", alpha=.4)
    p, n = c.proche((.020, c.avant + .006, c.bouche - .006))
    p = p + n * .0015
    pts = [p, p + V((.001, -.001, -.012)), p + V((.001, -.002, -.030)), p + V((.001, -.002, -.048))]
    return [lib.tube("salive", lib.courbe(pts, 16), [.0016, .0011, .0007, .0005, .0005, .0004, .0004, .0004, .0004, .0004, .0005, .0006, .0008, .0012, .0016, .0009], eau, n=8)]


def honore(vivant):
    nom = "honore_v" if vivant else "honore_m"
    c = corps.Corps("Male_Adult_06", tete="Walter", cheveux="Hair_S_SideSweptFringe", teinte=(.55, .53, .50), nom=nom)
    if vivant:
        c.peindre("vivant", graine=41)
        visage = dict(clin=(.0, .06), machoire=13.0, regard=(9, -3), sourcil=.6, haut=(0, .1), coinR=(-.1, -.5, 0))
    else:
        c.peindre("mort", graine=43)
        visage = dict(clin=(.42, .62), machoire=19.0, regard=(3, 16), coinL=(0, -.4, 0), coinR=(0, -.5, 0))
    chaise = fauteuil()
    ob, siege = assis_fauteuil(c, chaise, renverse=2 if vivant else 24, penche=9 if vivant else 22, visage=visage, radio=True, doigts=14)
    obs = [ob] + chaise
    poste = transistor_pieces()
    zc = siege + .235
    lib.placer(poste, Matrix.Translation((0, -.245, zc - .075)))
    obs += poste
    obs += bave(c, 2)
    if not vivant:
        for p in ((.036, c.avant + .020, c.yeux + .004), (-.006, c.avant + .004, c.bouche - .006)):
            q, n = c.proche(p)
            obs += details.mouche(q + n * .001, n, cap=random.Random(int(p[0] * 100)).uniform(0, 6), taille=1.2)
        q, n = c.points["L Hand"], V((0, 0, 1))
        obs += details.mouche(q + V((-.02, -.02, .022)), n, cap=2.4, taille=1.2)
    return obs, dict(reperes_tete(c), vues=visage_vues(c))


def alcide():
    c = corps.Corps("Male_Adult_07", tete="Lorenzo", cheveux="Hair_S_SideSweptFringe", teinte=(.42, .40, .37), nom="alcide")
    c.peindre("mort", graine=51)
    chaise = fauteuil()
    ob, siege = assis_fauteuil(c, chaise, renverse=14, penche=-26, visage=dict(clin=(.55, .48), machoire=15.0, regard=(-6, 9), coinL=(0, -.3, 0)), doigts=5)
    obs = [ob] + chaise
    obs += bave(c, 3)
    q, n = c.proche((-.030, c.avant + .018, c.yeux + .006))
    obs += details.mouche(q + n * .001, n, cap=1.0, taille=1.2)
    # la tasse renversée et ce qu'elle contenait
    faience = lib.matiere("faience", teinte=(.66, .62, .52), rug=.12)
    the = lib.matiere("tisane", teinte=(.045, .022, .006), rug=.05)
    tasse = lib.revolution("tasse", [(0, 0), (.022, 0), (.032, .012), (.040, .062), (.037, .062), (.029, .016), (0, .012)], faience, 28)
    tasse.location, tasse.rotation_euler = (.16, -.42, .040), (math.radians(94), 0, math.radians(30))
    obs.append(tasse)
    obs.append(details.flaque((.10, -.47, 0), .11, 5, .0018, the, 64, .8))
    return obs, dict(reperes_tete(c), vues=visage_vues(c))


# ------------------------------------------------------------------ les noyés
def flotter(obs, c, hors=.045):
    """Debout -> à plat ventre, la tête vers l'avant (-y) ; seul le dos affleure."""
    R = Matrix.Rotation(math.pi / 2, 4, "X")
    lib.transformer(obs, R)
    pts = {k: R @ v for k, v in c.points.items()}
    a = np.array([v.co for v in obs[0].data.vertices])
    centre = pts["Spine2"]
    dos = float(np.percentile(a[(np.abs(a[:, 0]) < .2) & (np.abs(a[:, 1] - centre.y) < .25), 2], 99))
    T = Matrix.Translation((-centre.x, -centre.y, hors - dos))
    lib.transformer(obs, T)
    c.points = {k: T @ v for k, v in pts.items()}


def cheveux_dans_l_eau(centre, n, long, couleur, graine):
    rng = random.Random(graine)
    mat = lib.matiere(f"meches{graine}", teinte=couleur, rug=.14)
    obs = []
    c = V(centre)
    for i in range(n):
        a = rng.uniform(0, math.tau)
        d = V((math.cos(a), math.sin(a), 0))
        s = c + d * rng.uniform(.02, .075)
        s.z = c.z + rng.uniform(-.01, .02)
        L = long * rng.uniform(.4, 1.0)
        t = V((-d.y, d.x, 0))
        pts = [s, s + d * L * .3 + t * rng.uniform(-.05, .05), s + d * L * .65 + t * rng.uniform(-.09, .09), s + d * L + t * rng.uniform(-.12, .12)]
        for p in pts[1:]:
            p.z = rng.uniform(-.001, .008)
        obs.append(lib.tube("meche", lib.courbe(pts, 18), [.0009 * (1 - .7 * j / 17) for j in range(18)], mat, n=4))
    return obs


def noye(femme):
    if femme:
        c = corps.Corps("Female_Adult_11", tete="Grace", cheveux="Hair_S_Updo", teinte=(.20, .17, .15), nom="noyee")
    else:
        c = corps.Corps("Male_Adult_14", tete="Bruce", cheveux="Hair_S_SideSweptFringe", teinte=(.18, .15, .12), nom="noye")
    c.peindre("noye", graine=61 if femme else 67)
    c.poser(None, visage=dict(clin=(.15, .35), machoire=11.0, regard=(4, -8)))
    c.tourner("Neck", "z", 48 if femme else -52)
    c.tourner("Head", "z", 26 if femme else -30)
    for cote, s in (("L", 1), ("R", -1)):
        e = c.os(f"{cote} UpperArm")
        haut = (cote == "L") == femme
        c.bras(cote, (s * (.36 if haut else .46), e.y - .12, e.z + (.34 if haut else -.34)), coude_cote=1.0, coude_bas=.2, coude_arriere=.6)
        c.doigts(cote, 16)
    ob = c.figer(au_sol=False, centre=None)
    obs = [ob]
    flotter(obs, c)
    crane = c.points["Head"]
    obs += cheveux_dans_l_eau((crane.x, crane.y - .08, 0), 260 if femme else 60, .34 if femme else .12, (.035, .028, .022) if femme else (.05, .04, .03), 5 + femme)
    eau = []
    rng = random.Random(9)
    feuille = lib.matiere("lentilles", teinte=(.10, .17, .03), rug=.4)
    for i in range(130):                                             # les lentilles d'eau s'agglutinent sur lui
        p = V((rng.gauss(0, .24), rng.gauss(0, .40), .002))
        a = bvh([ob]).ray_cast(V((p.x, p.y, 1)), V((0, 0, -1)))[0] if i < 40 else None
        if a is not None and a.z > 0:
            p = a + V((0, 0, .0015))
        r = rng.uniform(.004, .009)
        eau.append(details.flaque(tuple(p), r, i, .0008, feuille, 8, .3))
    obs += eau
    vis = [((.75, -1.35, .85), (0, -.15, 0), 50, [((-1.0, -.8, 1.0), 14, (1.0, .6, .3), .1), ((.9, .3, .9), 8, (.55, .66, 1.0), .5)], ""),
           ((crane.x + (.33 if femme else -.33), crane.y - .22, .30), (crane.x, crane.y, -.01), 70, [((crane.x + .4, crane.y - .5, .4), 4, (1.0, .6, .3), .05), ((crane.x - .3, crane.y, .5), 2, (.55, .66, 1.0), .2)], "_visage")]
    return obs, dict(vues=vis)


def marionnette():
    """Le pantin de bois, sur le dos, qui sourit."""
    bois = lib.tex_matiere("bois_pantin", "dark_wood", (2.2, 1.7, 1.25), .3)
    email = lib.matiere("email", teinte=(.74, .60, .46), rug=.18)
    blanc = lib.matiere("oeil_verre_b", teinte=(.72, .70, .62), rug=.02, spec=.9)
    iris = lib.matiere("oeil_verre_i", teinte=(.04, .10, .14), rug=.02, spec=.9)
    noir = lib.matiere("pupille", teinte=(.004, .003, .002), rug=.02)
    rouge = lib.matiere("levre_pantin", teinte=(.22, .012, .008), rug=.22)
    dent = lib.matiere("dent", teinte=(.66, .55, .33), rug=.2)
    habit = lib.tex_matiere("habit", "velour_velvet", (.09, .05, .12), .9)
    chemise = betes.tissu_tache("plastron", (.55, .52, .44), 31, .25)
    obs = []
    # la tête, grande comme celle d'un enfant de bois : regarde le ciel
    T = V((0, -.30, .045))
    obs.append(lib.patate("crane", tuple(T), (.078, .092, .068), email, 1, .03, 1.5, 4))
    face = T + V((0, 0, .058))
    for s in (1, -1):
        o = face + V((s * .031, -.022, -.002))
        obs.append(lib.patate("globe", tuple(o), (.019, .016, .012), blanc, 2, .01, 1, 3))
        obs.append(lib.patate("iris", tuple(o + V((0, .001, .0108))), (.0088, .0088, .003), iris, 3, .01, 1, 3))
        obs.append(lib.patate("pup", tuple(o + V((0, .001, .0136))), (.0042, .0042, .0014), noir, 4, .01, 1, 2))
        arc = [o + V((s * (-.018 + .036 * i / 6), -.020 - .009 * math.sin(math.pi * i / 6), .006)) for i in range(7)]
        obs.append(lib.tube("sourcil", lib.courbe(arc, 14), .0024, noir, n=6))
        obs.append(lib.patate("joue", tuple(face + V((s * .046, .018, -.012))), (.017, .017, .006), rouge, 5, .02, 1, 3))
    obs.append(lib.patate("nez", tuple(face + V((0, .006, .006))), (.010, .019, .016), email, 6, .02, 1, 3))
    # la bouche : large, fendue jusqu'aux joues, la mâchoire à part
    obs.append(lib.patate("trou", tuple(face + V((0, .041, -.008))), (.038, .015, .006), noir, 7, .02, 1, 3))
    for k, dz in ((1, .030), (-1, .054)):
        arc = [face + V((x, dz + .014 * (1 - (abs(x) / .046) ** 2) * (1 if k < 0 else .25) - .010 * (abs(x) / .046) ** 3 * 1.0, -.004)) for x in np.linspace(-.046, .046, 9)]
        obs.append(lib.tube("levre", lib.courbe(arc, 20), .0034, rouge, n=8))
    for i in range(9):
        x = -.030 + .0075 * i
        obs.append(lib.cube("dent", (.0062, .009, .006), tuple(face + V((x, .034 + .002 * (abs(x) / .03) ** 2, -.0035))), dent, biseau=.0012))
    for s in (1, -1):
        obs.append(lib.tube("fente", [face + V((s * .030, .052, -.006)), face + V((s * .027, .082, -.018))], .0012, noir, n=4))
    meche = lib.matiere("laine", teinte=(.012, .006, .003), rug=.7)
    rng = random.Random(3)
    for i in range(140):
        a = rng.uniform(math.pi, math.tau)
        s = T + V((.078 * math.cos(a) * rng.uniform(.7, 1), .092 * math.sin(a) * rng.uniform(.7, 1), rng.uniform(-.01, .05)))
        obs.append(lib.tube("cheveu", [s, s + V((rng.uniform(-.02, .02), -rng.uniform(.01, .05), rng.uniform(-.02, .01)))], [.0016, .0004], meche, n=4))
    # le corps et les membres articulés
    obs.append(lib.patate("torse", (0, -.11, .0), (.105, .14, .055), habit, 8, .1, 2, 4))
    obs.append(lib.patate("plastron", (0, -.15, .050), (.040, .070, .014), chemise, 9, .2, 3, 3))
    obs.append(lib.patate("noeud", (0, -.208, .062), (.035, .012, .012), rouge, 10, .3, 3, 3))

    def membre(pts, r, mat, graine):
        P = [V(p) for p in pts]
        o = []
        for a, b in zip(P, P[1:]):
            o.append(lib.tube("os", [a, a.lerp(b, .5), b], [r, r * 1.15, r * .8], mat, n=10))
        for p in P[1:-1]:
            o.append(lib.patate("rotule", tuple(p), (r * 1.15,) * 3, bois, graine, .02, 1, 3))
        return o
    obs += membre([(.09, -.19, .0), (.21, -.11, -.008), (.26, -.24, .012)], .021, habit, 1)
    obs += membre([(-.09, -.19, .0), (-.23, -.20, .004), (-.33, -.32, .006)], .021, habit, 2)
    obs += membre([(.05, .0, -.005), (.09, .17, .004), (.07, .34, -.008)], .030, habit, 3)
    obs += membre([(-.05, .0, -.005), (-.13, .15, .0), (-.22, .28, -.006)], .030, habit, 4)
    for p, d in (((.26, -.24, .012), (.25, -.75, .2)), ((-.33, -.32, .006), (-.6, -.7, .1))):
        d = V(d).normalized()
        t = d.cross(V((0, 0, 1))).normalized()
        obs.append(lib.patate("paume", tuple(V(p) + d * .025), (.020, .022, .009), bois, 11, .05, 2, 3))
        for i in range(4):
            a = V(p) + d * .035 + t * (-.012 + .008 * i)
            obs.append(lib.tube("doigt", [a, a + d * .030 + V((0, 0, .004)), a + d * .050 + V((0, 0, -.004))], [.0046, .0040, .0034], bois, n=8))
    for p in ((.07, .36, -.01), (-.23, .30, -.01)):
        obs.append(lib.patate("soulier", p, (.030, .055, .028), lib.matiere("cuir_noir", teinte=(.008, .006, .005), rug=.2), 12, .06, 2, 3))
    fil = lib.matiere("ficelle", teinte=(.30, .24, .15), rug=.8)
    for i, p in enumerate(((.26, -.24, .02), (-.33, -.32, .015), (.09, .17, .03), (0, -.30, .11))):
        pts = [V(p), V(p) + V((rng.uniform(-.12, .12), rng.uniform(-.14, -.04), .004)), V(p) + V((rng.uniform(-.25, .25), rng.uniform(-.35, -.1), -.001)), V((rng.uniform(-.3, .3), -.75, 0))]
        obs.append(lib.tube("fil", lib.courbe(pts, 30), .0011, fil, n=5))
    vis = [((.45, -.9, .85), (0, -.12, 0), 55, [((-.8, -.6, .8), 10, (1.0, .6, .3), .1), ((.7, .2, .7), 5, (.55, .66, 1.0), .4)], ""),
           ((.06, -.46, .42), (0, -.29, .08), 70, [((-.3, -.5, .45), 2.5, (1.0, .6, .3), .04), ((.35, -.1, .35), 1, (.55, .66, 1.0), .15)], "_visage")]
    return obs, dict(vues=vis)


# ------------------------------------------------------------------ sous un tissu
def drap(nom, obs_dessous, mat, x0, x1, y0, y1, pas=.011, epais=.022, trous=None, plis=.012, graine=1, sol=.004, ourlet=.12):
    """Un tissu posé sur ce qu'il y a dessous : grille abaissée jusqu'au contact, puis détendue. trous(x, y) -> vrai : pas de tissu."""
    arbre = bvh(obs_dessous)
    xs, ys = np.arange(x0, x1 + 1e-6, pas), np.arange(y0, y1 + 1e-6, pas)
    H = np.full((len(ys), len(xs)), sol)
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            p = arbre.ray_cast(V((x, y, 3.0)), V((0, 0, -1)))[0]
            if p is not None:
                H[j, i] = max(sol, p.z + epais)
    dur = H.copy()
    for _ in range(90):                                  # la toile se tend entre les reliefs et retombe en pente
        M = (np.roll(H, 1, 0) + np.roll(H, -1, 0) + np.roll(H, 1, 1) + np.roll(H, -1, 1)) / 4
        H = np.maximum(dur, M - .00012)
    X, Y = np.meshgrid(xs, ys)
    P = np.stack([X.ravel(), Y.ravel(), np.zeros(X.size)], 1)
    haut = np.clip((H - sol) / .1, 0, 1)
    ride = (lib.fbm(P * (1.6, 1, 1), 11, graine).reshape(H.shape) - .5) * 2
    H = H + plis * ride * (1 - .6 * haut) + plis * .6 * np.maximum(0, lib.fbm(P, 22, graine + 1).reshape(H.shape) - .55) * 3
    H = np.maximum(H, np.where(dur > sol, dur - epais * .35, sol))
    bord = np.minimum(np.minimum(X - x0, x1 - X), np.minimum(Y - y0, y1 - Y))
    H = np.where(bord < ourlet, sol + (H - sol) * lib.lisse(bord, 0, ourlet), H)
    garde = np.ones(H.shape, bool) if trous is None else ~trous(X, Y)
    idx = -np.ones(H.shape, int)
    idx[garde] = np.arange(garde.sum())
    verts = np.stack([X[garde], Y[garde], H[garde]], 1)
    uvs = np.stack([(X[garde] - x0) / (x1 - x0), (Y[garde] - y0) / (y1 - y0)], 1)
    faces = []
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            q = idx[j, i], idx[j, i + 1], idx[j + 1, i + 1], idx[j + 1, i]
            if min(q) >= 0:
                faces.append(q)
    return lib.objet(nom, verts, faces, mat, uvs), H


def toile(nom, fond, taches, x0, x1, y0, y1, graine=1, laine=False):
    """Texture d'un drap ou d'une couverture : trame, crasse, taches (centre, rayon, couleur, force)."""
    W, Hh = 768, int(768 * (y1 - y0) / (x1 - x0))
    u, v = np.meshgrid((np.arange(W) + .5) / W, (np.arange(Hh) + .5) / Hh)
    X, Y = x0 + u * (x1 - x0), y0 + v * (y1 - y0)
    P = np.stack([X.ravel(), Y.ravel(), np.zeros(X.size)], 1)
    C = np.tile(fond, (len(P), 1)) * (.9 + .2 * lib.bruit(P, 380, graine))[:, None]
    if laine:
        C = C * (.75 + .5 * lib.fbm(P, 90, graine + 1))[:, None]
        for f, col in ((.11, (.30, .10, .07)), (.29, (.16, .14, .10))):
            k = lib.lisse(np.abs((P[:, 0] / f) % 1 - .5), .08, .03) + lib.lisse(np.abs((P[:, 1] / f) % 1 - .5), .08, .03)
            C = lib.mel(C, col, k * .45)
    C = lib.mel(C, (.26, .20, .10), lib.lisse(lib.fbm(P, 6, graine + 2), .48, .75) * .55)
    for (cx, cy), r, col, force in taches:
        d = np.hypot(P[:, 0] - cx, P[:, 1] - cy) / r + 1.0 * (lib.fbm(P, 11, graine + 7) - .5)
        aureole = lib.lisse(np.abs(d - 1.0), .12, .02) * .55
        k = lib.lisse(d, 1.02, .55)
        C = lib.mel(C, col, np.clip(k * force + aureole * force * .7, 0, 1))
        C = lib.mel(C, np.array(col) * .4, lib.lisse(d, .45, .1) * lib.lisse(lib.fbm(P, 25, graine + 8), .45, .65) * force)
    t = lib.ecrire(lib.COMMUN / f"{nom}.jpg", C.reshape(Hh, W, 3), 93)
    return lib.matiere(nom, t, rug=.92, spec=.25)


def corps_couverture():
    """Quelqu'un, par terre, sous une couverture. Un mouchoir sur la figure, pour la poussière."""
    c = corps.Corps("Male_Adult_03", tete="Walter", cheveux="Hair_S_SideSweptFringe", teinte=(.3, .28, .25), nom="couvert")
    c.peindre("mort", graine=71)
    c.poser(None, visage=dict(clin=(.8, .7), machoire=14.0))
    baisse_bras(c, -.02)
    ob = c.figer(au_sol=False, centre=None)
    R = Matrix.Rotation(-math.pi / 2, 4, "X")            # sur le dos, la tête vers -y
    lib.transformer([ob], R)
    a = np.array([v.co for v in ob.data.vertices])
    T = Matrix.Translation((0, -float((a[:, 1].max() + a[:, 1].min()) / 2), -float(np.percentile(a[:, 2], .3))))
    lib.transformer([ob], T)
    c.points = {k: T @ R @ v for k, v in c.points.items()}
    tete = c.points["Head"]
    # le bras droit sort de la couverture : on le refera à part
    h, f = c.points["R Hand"], c.points["R Forearm"]
    y_haut = c.points["Neck"].y - .02
    mat = toile("couverture", (.17, .14, .11), [((0.04, -.25), .17, (.10, .012, .008), .7), ((-.12, .15), .10, (.14, .10, .04), .5)], -.55, .55, y_haut, .70, 3, True)

    def trous(X, Y):
        a_ = np.array((h.x, h.y))
        b_ = np.array((f.x, f.y))
        u = b_ - a_
        t = np.clip(((X - a_[0]) * u[0] + (Y - a_[1]) * u[1]) / (u @ u), 0, .55)
        main = np.hypot(X - a_[0] - t * u[0], Y - a_[1] - t * u[1]) < .065
        bout = np.hypot(X - h.x, Y - h.y - .08) < .09
        return main | bout
    d, _H = drap("couverture", [ob], mat, -.55, .55, y_haut, .70, trous=trous, graine=5, epais=.020)
    obs = [ob, d]
    linge = toile("mouchoir", (.62, .58, .50), [((tete.x + .012, tete.y - .02), .036, (.20, .09, .04), .7)], tete.x - .15, tete.x + .15, tete.y - .16, tete.y + .15, 9)
    m, _H = drap("mouchoir", [ob], linge, tete.x - .13, tete.x + .13, tete.y - .11, tete.y + .10, pas=.005, epais=.0045, plis=.004, graine=9, sol=max(0.0, tete.z - .07), ourlet=.02)
    obs.append(m)
    obs += details.mouche((tete.x + .02, tete.y + .015, float(max(v.co.z for v in m.data.vertices)) - .004), (0, 0, 1), cap=1.3, taille=1.2)
    obs += details.mouche((h.x + .01, h.y - .02, h.z + .022), (0, 0, 1), cap=4.0, taille=1.2)
    vis = [((1.2, -1.5, 1.25), (0, -.1, .05), 50, [((-1.0, -.9, 1.2), 22, (1.0, .6, .3), .12), ((1.0, .5, 1.1), 7, (.55, .66, 1.0), .5)], ""),
           ((tete.x + .30, tete.y - .42, tete.z + .34), tuple(tete), 70, [((tete.x - .4, tete.y - .3, .5), 4, (1.0, .6, .3), .05), ((tete.x + .4, tete.y + .2, .5), 1.5, (.55, .66, 1.0), .2)], "_visage")]
    return obs, dict(vues=vis, mouchoir=lib.ue(tete + V((0, 0, .1))))


def table_drap():
    """Sur la table du docteur : une femme sous un drap taché. Le drap respire. Un bras pend."""
    c = corps.Corps("Female_Adult_01", tete="Ada", cheveux="Hair_S_Updo", nom="endormie")
    c.peindre("vivant", graine=81)
    c.poser(None, visage=dict(clin=(.93, .72), machoire=6.0, regard=(12, 4)))
    baisse_bras(c, -.03)
    c.tourner("Neck", "z", 24)
    ob = c.figer(au_sol=False, centre=None)
    R = Matrix.Rotation(-math.pi / 2, 4, "X")
    lib.transformer([ob], R)
    a = np.array([v.co for v in ob.data.vertices])
    Z = .78
    T = Matrix.Translation((0, -float((a[:, 1].max() + a[:, 1].min()) / 2), Z + .03 - float(np.percentile(a[:, 2], .3))))
    lib.transformer([ob], T)
    c.points = {k: T @ R @ v for k, v in c.points.items()}
    tete = c.points["Head"]
    # le bras gauche glisse hors de la table
    h, f, e = c.points["L Hand"], c.points["L Forearm"], c.points["L UpperArm"]
    a = np.array([v.co for v in ob.data.vertices])
    bras = betes.segment_proche(a, f, h + (h - f) * .9, .11, .02, 1.0)
    axe = V((0, 1, 0)).cross((h - f).normalized()).normalized()
    M = Matrix.Translation(f) @ (h - f).normalized().rotation_difference(V((.42, .1, -.9)).normalized()).to_matrix().to_4x4() @ Matrix.Translation(-f)
    for i in np.flatnonzero(bras):
        v = ob.data.vertices[i]
        v.co = M @ v.co
    ob.data.update()
    y_cou = c.points["Neck"].y + .045
    bois = lib.tex_matiere("bois_noir", "dark_wood", (.6, .46, .36), .35)
    plateau = [lib.cube("plateau", (.66, 1.95, .05), (-.02, 0, Z - .012), bois, biseau=.008)]
    for sx in (-.28, .24):
        for sy in (-.88, .88):
            plateau.append(lib.cube("pied", (.07, .07, Z - .03), (sx, sy, (Z - .03) / 2), bois, biseau=.008))
    mat = toile("drap", (.56, .53, .45), [((-.05, -.10), .16, (.20, .020, .012), .95), ((.02, .06), .09, (.16, .012, .008), .9), ((-.02, .40), .12, (.30, .20, .07), .6),
                                            ((.14, -.22), .05, (.20, .020, .012), .8)], -.50, .46, y_cou, 1.00, 13)
    d, _H = drap("drap", [ob] + plateau, mat, -.335, .295, y_cou, .93, epais=.016, plis=.008, graine=15, sol=Z + .016, ourlet=.02)
    # les pans qui retombent
    pans = []
    me = d.data
    for s, x in ((-1, -.335), (1, .295)):
        bords = sorted([v for v in me.vertices if abs(v.co.x - x) < .006], key=lambda v: v.co.y)
        verts, faces, uvs = [], [], []
        for j, v in enumerate(bords):
            for k in range(8):
                t = k / 7
                verts.append((v.co.x + s * (.03 * math.sin(t * 2.0) + .018 * math.sin(v.co.y * 26) * t), v.co.y, v.co.z - .34 * t))
                uvs.append(((v.co.x - s * .34 * t * .4 + .50) / .96, (v.co.y - y_cou) / (1.0 - y_cou)))
        for j in range(len(bords) - 1):
            for k in range(7):
                q = j * 8 + k
                faces.append((q, q + 8, q + 9, q + 1) if s > 0 else (q, q + 1, q + 9, q + 8))
        if faces:
            pans.append(lib.objet("pan", verts, faces, mat, uvs))
    obs = [ob, d] + pans + plateau
    # le drap qui respire : la poitrine est pondérée en rouge (le matériau « souffle » la soulève)
    mb = mat.copy()
    mb.name = "drap_souffle"
    lib.MATIERES[mb.name] = dict(lib.MATIERES[mat.name], genre="souffle", souffle_cm=1.6, periode_s=6.0)
    poitrine = c.points["Spine2"]
    for o in obs:
        col = o.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        w = np.zeros(len(o.data.vertices))
        if o is d:
            co = np.array([v.co for v in o.data.vertices])
            w = lib.lisse(1 - np.hypot(co[:, 0] - poitrine.x, (co[:, 1] - poitrine.y - .03) * .8) / .24, 0, .8)
            o.data.materials[0] = mb
        col.data.foreach_set("color", np.stack([w, w, w, np.ones_like(w)], 1).astype(np.float32).ravel())
    vis = [((1.45, -1.45, 1.75), (0, -.1, .72), 50, [((-.9, -.9, 2.0), 20, (1.0, .6, .3), .12), ((1.2, .5, 1.6), 6, (.55, .66, 1.0), .5)], ""),
           ((tete.x + .34, tete.y - .32, tete.z + .36), (tete.x, tete.y + .02, tete.z), 70, [((tete.x - .4, tete.y - .3, 1.5), 4, (1.0, .6, .3), .05), ((tete.x + .4, tete.y + .2, 1.4), 1.5, (.55, .66, 1.0), .2)], "_visage")]
    return obs, dict(vues=vis, poitrine=lib.ue(poitrine + V((0, 0, .15))), tete=lib.ue(tete))


# ------------------------------------------------------------------ la boîte
def caisse(L=1.98, z0=.19, z1=.54):
    """Un cercueil ouvert (six pans), capitonné ; long axe sur y, la tête vers -y."""
    bois = lib.tex_matiere("acajou", "dark_wood", (.75, .42, .30), .22)
    satin = betes.tissu_tache("capiton", (.55, .50, .44), 41, .12)
    fer = lib.matiere("laiton", teinte=(.55, .38, .14), rug=.3, metal=1.0)
    h = L / 2
    plan = [(-.20, -h), (.20, -h), (.34, -h + .48), (.21, h), (-.21, h), (-.34, -h + .48)]
    obs = []

    def mur(a, b, ep, zb, zt, mat, nom):
        a, b = V((*a, 0)), V((*b, 0))
        d = b - a
        o = lib.cube(nom, (d.length + ep * .8, ep, zt - zb), tuple((a + b) / 2 + V((0, 0, (zb + zt) / 2))), mat, rot=(0, 0, math.atan2(d.y, d.x)), biseau=.005)
        obs.append(o)
    for i in range(6):
        a, b = plan[i], plan[(i + 1) % 6]
        mur(a, b, .030, z0, z1, bois, "flanc")
        dedans = [(x * .91, y * .975) for x, y in (a, b)]
        mur(*dedans, .014, z0 + .04, z1 - .015, satin, "capiton")
        mur(*[(x * 1.03, y * 1.008) for x, y in (a, b)], .016, z1 - .035, z1 - .010, fer, "filet")
    n = len(plan)
    for z, m, k in ((z0, bois, 1.0), (z0 + .045, satin, .93)):
        obs.append(lib.objet("fond", [(x * k, y * k, z) for x, y in plan], [tuple(range(n))], m, lisser=False))
    obs.append(lib.patate("oreiller", (0, -h + .19, z0 + .08), (.15, .13, .05), satin, 3, .12, 2.5, 4))
    for y in (-.62, .62):                                        # les tréteaux
        obs.append(lib.cube("treteau", (.56, .06, .05), (0, y, z0 - .025), bois))
        for s in (1, -1):
            obs.append(lib.tube("jambe", [(s * .22, y, z0 - .04), (s * .29, y, 0)], .022, bois, n=8))
    return obs, bois, satin


def elphege():
    """Il n'est pas mort. La bouche à moitié cousue, les yeux grands ouverts, fardé pour la vente."""
    c = corps.Corps("Male_Adult_11", tete="Mateo", cheveux="Hair_S_Clean", teinte=(.015, .010, .007), nom="elphege")
    trous = c.trous_bouche(7)
    c.peindre("vivant", graine=91, trous=trous)
    # la pâleur d'un mort par-dessus la peau d'un vivant
    for i in c.idx["peau"]:
        m = c.ob.data.materials[i]
        d = lib.MATIERES[m.name]
        a = lib.lire(d["couleur"])
        gris = a[..., :3] @ (.3, .55, .15)
        a[..., :3] = a[..., :3] * .45 + gris[..., None] * (.55 * np.array((.98, 1.0, 1.02))) + .03
        lib.ecrire(d["couleur"], a, 94)
        for img in bpy.data.images:
            if img.filepath and bpy.path.abspath(img.filepath) == d["couleur"]:
                img.reload()
    c.poser(None, visage=dict(clin=(.0, .0), machoire=4.5, regard=(16, 6), sourcil=.9, sourcil_ext=.2))
    baisse_bras(c, -.06)
    for cote, s in (("L", 1), ("R", -1)):
        p = c.os("Spine1")
        c.bras(cote, (s * .05, p.y - .17, p.z - .06 - .02 * s), coude_cote=.6, coude_bas=.8, coude_arriere=.3)
        c.main(cote, (-s, 0, -.1), (0, 1, 0))
        c.doigts(cote, 22)
    c.tourner("Neck", "z", -12)
    ob = c.figer(au_sol=False, centre=None)
    R = Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Rotation(-math.pi / 2, 4, "X")      # couché, la tête vers -y
    lib.transformer([ob], R)
    a = np.array([v.co for v in ob.data.vertices])
    z0 = .19
    T = Matrix.Translation((0, -.99 + .06 - float(a[:, 1].min()), z0 + .055 - float(np.percentile(a[:, 2], 1.0))))
    lib.transformer([ob], T)
    c.points = {k: T @ R @ v for k, v in c.points.items()}
    obs, bois, satin = caisse()
    obs = [ob] + obs
    obs += details.couture_bouche(c, 7, graine=5, rayon=.00085, jusqu_a=4)
    fil = details.fil_noir()
    p, n = c.proche((-.006, c.avant - .005, c.bouche + .006))                        # l'aiguille est restée plantée
    acier = lib.matiere("acier", teinte=(.35, .34, .32), rug=.25, metal=1.0)
    obs.append(lib.tube("aiguille", [p - n * .004, p + n * .012 + V((-.022, .0, .010))], [.0004, .0010], acier, n=8))
    obs.append(lib.tube("brin", lib.courbe([p + n * .012 + V((-.022, 0, .010)), p + V((-.035, .02, .02)), p + V((-.055, .03, -.02)), p + V((-.075, .05, -.05))], 24), .0006, fil, n=5))
    # le bas du couvercle, encore en place sur les jambes
    y0 = c.points["Pelvis"].y - .02
    plan = [(-.325, y0), (.325, y0), (.23, 1.005), (-.23, 1.005)]
    z = .555
    obs.append(lib.objet("demi_couvercle", [(x, y, zz) for zz in (z, z + .035) for x, y in plan],
                          [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], bois, lisser=False))
    lib.boite(obs[-1])
    obs += details.mouche(tuple(c.proche((.030, c.avant + .022, c.yeux + .012))[0] + V((0, 0, .001))), (0, 0, 1), cap=2.0, taille=1.1)
    tete = c.points["Head"]
    yeux = (c.points["LEye"] + c.points["REye"]) / 2
    vis = [((1.3, -1.5, 1.6), (0, -.15, .4), 50, [((-.9, -1.1, 1.6), 20, (1.0, .6, .3), .12), ((1.2, .5, 1.4), 6, (.55, .66, 1.0), .5)], ""),
           (tuple(yeux + V((.13, -.20, .40))), tuple(yeux + V((0, .02, -.01))), 70, [(tuple(yeux + V((-.4, -.2, .4))), 4, (1.0, .6, .3), .05), (tuple(yeux + V((.4, .3, .4))), 1.5, (.55, .66, 1.0), .2)], "_visage")]
    return obs, dict(vues=vis, bouche=lib.ue(p), oeil=lib.ue(yeux + V((0, 0, .02))), tete=lib.ue(tete))


# ------------------------------------------------------------------ l'attaché et ses mains
def chien_attache():
    """Attaché sur une chaise, la tête tombée, le visage enflé."""
    c = corps.Corps("Male_Adult_01", tete="Trey", cheveux="Hair_S_BrushCut", teinte=(.012, .008, .006), nom="attache")
    R = c.R
    oeil, nez = R["LEye"], R["MNose"]
    coups = [(tuple(oeil + np.array((.004, -.012, -.004))), .036), (tuple(R["REye"] + np.array((-.018, 0, -.040))), .040), ((.012, c.avant, c.bouche - .006), .026),
             ((-.040, c.avant + .03, c.yeux + .034), .030)]
    taches = [((0, -.12, 1.36), .11, (.13, .006, .004), .8), ((.06, -.11, 1.20), .08, (.11, .006, .004), .6), ((-.04, -.10, 1.48), .06, (.15, .008, .005), .9)]
    c.peindre("vivant", graine=95, coups=coups, taches=taches, sang_bouche=1.0)
    # l'arcade et la joue enflées
    co = np.array([v.co for v in c.ob.data.vertices])
    no = np.array([v.normal for v in c.ob.data.vertices])
    for centre, r in coups[:3]:
        d = np.linalg.norm(co - np.array(centre), axis=1) / r
        co = co + no * (.0085 * lib.lisse(d, 1.1, .1))[:, None]
    c.ob.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
    c.ob.data.update()
    c.poser("sit_chair_idle_neutral_01", .3, os_=[("Spine", "x", 12), ("Spine1", "x", 12), ("Neck", "x", 6), ("Head", "x", -4), ("Head", "y", 17)],
            visage=dict(clin=(.97, .62), machoire=9.0, regard=(0, -20), coinL=(0, -.3, 0)))
    pel = c.os("Pelvis")
    T = V((-pel.x, -pel.y + .05, table.ASSISE + .11 - pel.z))
    for cote, s in (("L", 1), ("R", -1)):
        cible = V((-s * .012, .265, table.ASSISE + .17 + s * .02))
        c.bras(cote, cible - T, coude_cote=1.1, coude_bas=.25, coude_arriere=.6)
        c.main(cote, (-s * .7, .1, -.7), (0, -1, 0))
        c.doigts(cote, 28)
    for cote, s in (("L", 1), ("R", -1)):
        c.jambe(cote, V((s * .20, .02, .11)) - T, (s * .3, -1, .2))
    ob = c.figer(au_sol=False, centre=None)
    ob.data.transform(Matrix.Translation(T))
    c.points = {k: T + v for k, v in c.points.items()}
    obs = [ob]
    bois = lib.tex_matiere("bois_chaise", "dark_wood", (.9, .7, .5), .4)
    z = table.ASSISE
    obs.append(lib.cube("assise", (.42, .42, .035), (0, .03, z - .015), bois, biseau=.006))
    for x in (-.18, .18):
        obs.append(lib.tube("pied_av", [(x, -.15, 0), (x, -.15, z - .02)], .022, bois, n=10))
        obs.append(lib.tube("montant", [(x, .22, 0), (x, .215, z), (x, .25, .98)], [.022, .024, .019], bois, n=10))
    for zz in (.66, .82, .95):
        obs.append(lib.cube("barreau", (.36, .022, .05), (0, .232 + .02 * (zz - .66), zz), bois, biseau=.006))
    corde = lib.matiere("corde", lib.texture("corde", 128, lambda P: np.tile((.36, .28, .16), (len(P), 1)) * (.6 + .8 * lib.lisse(np.abs(((P[:, 0] + P[:, 1]) * 90) % 1 - .5), .1, .4))[:, None], .12), rug=.9)
    arbre = bvh([ob])

    def ceinture(zz, rx, ry, yc, gros, graine):
        rng = random.Random(graine)
        pts = []
        for i in range(48):
            a = math.tau * i / 48
            d = V((math.cos(a), math.sin(a), 0))
            o = V((0, yc, zz))
            p = arbre.ray_cast(o + d * .6, -d)[0]
            r = (p - o).length + .004 if p is not None and (p - o).length < .34 else (abs(d.x) * rx + abs(d.y) * ry)
            pts.append(o + d * max(r, .06) + V((0, 0, rng.uniform(-.002, .002))))
        return [lib.tube("corde", pts, gros, corde, n=8, ferme=True), lib.tube("corde2", [q + V((0, 0, .024)) for q in pts], gros, corde, n=8, ferme=True)]
    poitrine = c.points["Spine1"]
    obs += ceinture(poitrine.z + .02, .22, .20, poitrine.y + .03, .0085, 3)
    obs += ceinture(z + .10, .24, .22, .07, .0085, 4)
    for cote, s in (("L", 1), ("R", -1)):
        h, f = c.points[f"{cote} Hand"], c.points[f"{cote} Forearm"]
        obs += details.couture_tour(h - (h - f).normalized() * .03, (h - f).normalized(), .036, graine=9 + s, tours=4, gros=.0075, mat=corde)
        a = c.points[f"{cote} Foot"]
        obs += details.couture_tour(a + V((0, 0, .07)), V((0, 0, 1)), .058, graine=12 + s, tours=4, gros=.008, mat=corde)
    bouche = c.proche((.010, c.avant, c.bouche - .006))[0]
    obs.append(details.coulure(bouche + V((0, -.002, -.004)), .075, .0026, 4, details.sang(False)))
    obs.append(details.flaque((bouche.x + .01, bouche.y + .01, 0), .085, 17, .0016, details.sang(False), 80, .7))
    rng = random.Random(23)
    for i in range(46):
        a, r = rng.uniform(0, math.tau), rng.random() ** .6 * .40
        obs.append(details.flaque((bouche.x + math.cos(a) * r, bouche.y + math.sin(a) * r * .8, 0), rng.uniform(.004, .014), 100 + i, .001, details.sang(i % 3 == 0), 12, .5))
    dent = lib.matiere("dent", teinte=(.66, .55, .33), rug=.2)
    obs.append(lib.patate("dent", (bouche.x + .07, bouche.y - .05, .005), (.0042, .0042, .0075), dent, 3, .3, 2, 2, rot=(1.4, .3, .5)))
    tete = c.points["Head"]
    vis = [((1.1, -1.7, 1.25), (0, 0, .6), 55, [((-1.1, -1.1, 1.8), 18, (1.0, .6, .3), .1), ((1.3, .3, 1.2), 6, (.55, .66, 1.0), .5)], ""),
           ((tete.x + .14, tete.y - .55, tete.z - .10), (tete.x, tete.y - .05, tete.z + .02), 70, [((tete.x - .35, tete.y - .5, tete.z - .10), 6, (1.0, .6, .3), .06), ((tete.x + .5, tete.y - .1, tete.z + .3), 1.5, (.55, .66, 1.0), .25)], "_visage")]
    return obs, dict(vues=vis, tete=lib.ue(tete))


def chien_main():
    """La main d'un vieil homme à plat sur le plancher, les doigts cassés un par un."""
    bras, pts, depart, axe = betes.bras_seul("Male_Adult_05", "L", .97, 101, [((.66, .0, 1.33), .12, (.20, .012, .008), .9)], doigts=0, style="vivant")
    co = np.array([v.co for v in bras.data.vertices])
    h = pts["L Hand"]
    u = (h - pts["L Forearm"]).normalized()
    i2 = pts["L Finger2"]
    n_paume = (i2 - h).normalized().cross((pts["L Finger1"] - pts["L Finger4"]).normalized()).normalized()
    if n_paume.dot(V((0, 0, -1))) < 0:
        n_paume = -n_paume
    # chaque doigt part de travers à sa jointure
    plis = {"1": ((-48, 10), None), "2": ((0, -72), None), "3": ((34, -20), None), "4": ((58, 30), None)}
    for f, ((lat, dos), _x) in plis.items():
        base, mid, bout = pts[f"L Finger{f}"], pts.get(f"L Finger{f}1"), pts.get(f"L Finger{f}2")
        pivot = base.lerp(mid, .65) if mid is not None else base
        d = (bout - base).normalized()
        M = (Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(lat), 4, n_paume) @ Matrix.Rotation(math.radians(dos), 4, d.cross(n_paume).normalized())
             @ Matrix.Translation(-pivot))
        a = np.array([v.co for v in bras.data.vertices])
        k = betes.segment_proche(a, pivot, pivot + d * .10, .0135, 0.0, 1.0)
        for i in np.flatnonzero(k):
            bras.data.vertices[i].co = M @ bras.data.vertices[i].co
    bras.data.update()
    obs = [bras]
    obs += betes.moignon(depart, axe, .037, 103, .0, 0)[:1]
    M = betes.orienter(obs, h, i2 - h, -n_paume, (0, 0, .022))
    lib.transformer(obs, Matrix.Rotation(-math.pi / 2, 4, "Z"))
    a = np.array([v.co for v in bras.data.vertices])
    T = Matrix.Translation((0, -float(np.median(a[:, 1])) * 0, -float(a[:, 2].min()) + .001))
    lib.transformer(obs, T)
    for p, r, g in (((.01, -.06, 0), .05, 3), ((-.03, -.10, 0), .022, 4), ((.05, .03, 0), .016, 5)):
        obs.append(details.flaque(p, r, g, .0012, details.sang(False), 48, .7))
    or_ = lib.matiere("or", teinte=(.95, .66, .26), rug=.16, metal=1.0)
    obs.append(lib.tube("alliance", [(.055 + math.cos(t) * .011, -.14 + math.sin(t) * .011, .003) for t in np.linspace(0, math.tau, 33)[:-1]], .0019, or_, n=8, ferme=True))
    return obs, dict(vues=[((.22, -.38, .34), (0, -.04, .01), 70, [((-.3, -.3, .35), 3.5, (1.0, .6, .3), .05), ((.3, .2, .3), 1.2, (.55, .66, 1.0), .2)], "")])


REGISTRE = {"SM_honore_vivant": lambda: honore(True), "SM_honore_mort": lambda: honore(False), "SM_alcide_fauteuil": alcide,
            "SM_noye_h": lambda: noye(False), "SM_noye_f": lambda: noye(True), "SM_marionnette": marionnette,
            "SM_corps_couverture": corps_couverture, "SM_table_drap": table_drap, "SM_elphege_cercueil": elphege,
            "SM_chien_attache": chien_attache, "SM_chien_main": chien_main}


def transistor_pieces():
    import salles
    return salles.transistor_pieces()
