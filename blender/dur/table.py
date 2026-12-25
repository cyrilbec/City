"""« La table dressée » : convives morts, fardés, cousus à leurs chaises ; l'un d'eux vit et pleure.

Repère des convives : origine au sol sous le centre de l'assise, regard vers -y (devient +X dans Unreal)."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

import corps
import details
import lib

# who, tête, coiffure, couleur des cheveux ; réglages de pose
CONVIVES = {
    "theophile": ("Business_Male_01", "Walter", "Hair_S_SlickBack", (.45, .43, .40), dict(graine=11, fard=1.0, penche=4, incline=-3, clin=(.55, .55), machoire=5.0, regard=(0, -10), chaise=True)),
    "odile": ("Female_Adult_11", "Ada", "Hair_S_Updo", (.012, .009, .007), dict(graine=3, penche=2, incline=14, clin=(.30, .30), sourire=True, regard=(14, -4))),
    "gaspard": ("Male_Adult_07", "Lorenzo", "Hair_S_SideSweptFringe", (.07, .04, .022), dict(graine=5, penche=12, incline=-10, clin=(.85, .7), machoire=8.0, regard=(-12, -18))),
    "mireille": ("Female_Adult_09", "Grace", "Hair_S_UpdoBuns", (.30, .29, .28), dict(graine=7, penche=-4, incline=7, clin=(.15, .4), machoire=2.0, regard=(0, 6))),
    "aurelien": ("Business_Male_02", "Jorge", "Hair_S_Clean", (.030, .018, .011), dict(graine=9, penche=8, incline=16, clin=(.6, .9), machoire=3.0, regard=(8, -8))),
    "achille": ("Male_Adult_08", "Dominic", "Hair_S_SlickBack", (.012, .009, .007), dict(graine=13, penche=3, incline=2, clin=(0, 0), regard=(0, -2), vivant=True, poignets=True)),
    "clarisse": ("Female_Adult_08", None, None, None, dict(graine=15, cle="marche_10_0", penche=6, incline=-11, clin=(.45, .45), machoire=1.0, poignets=True, coudre=True)),
    "octave": ("Male_Adult_03", None, None, None, dict(graine=17, cle="marche_22_0", penche=14, incline=8, clin=(.7, .5), machoire=7.0)),
}
ASSISE = .46                                           # hauteur d'assise de la chaise du niveau (dining_chair_02)


def personnage(nom):
    who, tete, coiffe, teinte, o = CONVIVES[nom]
    vivant = o.get("vivant")
    c = corps.Corps(who, tete=tete, cheveux=coiffe, teinte=teinte or (.03, .018, .011), nom=nom, cle=o.get("cle", "dur_x"))
    g = o["graine"]
    trous = c.trous_bouche(8) if vivant or o.get("sourire") or o.get("coudre") else ()
    if o.get("sourire"):
        b = c.bouche
        trous = list(trous) + [np.array((s * x, c.avant + .017, b + dz)) for s in (1, -1) for x, dz in ((.030, .000), (.038, .006), (.045, .014))]
    c.peindre("farde", graine=g, trous=trous, larme=(1,) if vivant else None, fard=1.0, vif=bool(vivant))
    visage = dict(clin=o.get("clin", (.3, .3)), machoire=o.get("machoire", 0.0), regard=o.get("regard", (0, 0)))
    if o.get("sourire"):
        visage.update(coinL=(.35, .75, -.1), coinR=(.35, .75, -.1), joue=.35)
    if vivant:
        visage.update(sourcil=.55, sourcil_ext=-.15, plisse=.0, haut=(0, -.05))
    c.poser("sit_table_idle_neutral_01", .2, os_=[("Spine", "x", -o.get("penche", 0) * .4), ("Spine1", "x", -o.get("penche", 0) * .6),
                                                    ("Neck", "y", o.get("incline", 0) * .7), ("Head", "y", o.get("incline", 0) * .3)], visage=visage)
    # la tête tombe un peu en avant chez les morts
    if not vivant:
        c.tourner("Neck", "x", 3 + .4 * o.get("penche", 0))
    if o.get("poignets"):
        for cote, s in (("L", 1), ("R", -1)):
            c.bras(cote, (s * .255, -.20, .715), coude_cote=.5, coude_bas=.6, coude_arriere=1.0)
            c.main(cote, (s * .12, -1, -.12), (0, 0, -1))
            c.doigts(cote, 16 if vivant else 9)
    return c


def construire(nom):
    """Un convive complet (fils compris)."""
    lib.vider()
    o = CONVIVES[nom][4]
    c = personnage(nom)
    ob = c.figer(au_sol=False, centre=None)
    # assise à la hauteur de la chaise : le bassin juste au-dessus du siège, les pieds au sol
    bas = float(np.percentile(c.co[:, 2], 0.05))
    pel = c.points["Pelvis"]
    T = Matrix.Translation((-pel.x, -pel.y + .035, ASSISE + .12 - pel.z))
    ob.data.transform(T)
    c.points = {k: T @ v for k, v in c.points.items()}
    # les semelles au sol : on étire les mollets plutôt que de laisser les pieds en l'air ou dans le plancher
    co = np.array([v.co for v in ob.data.vertices])
    bas = float(np.percentile(co[:, 2], 0.05))
    genou = c.points["L Calf"].z
    k = co[:, 2] < genou - .03
    co[k, 2] = (co[k, 2] - (genou - .03)) * ((genou - .03) / max(.05, genou - .03 - bas)) + (genou - .03)
    ob.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
    ob.data.update()
    obs = [ob]
    rep = {}
    if o.get("vivant") or o.get("coudre"):
        obs += details.couture_bouche(c, 7, graine=o["graine"], rayon=.00085)
    if o.get("sourire"):
        for s in (1, -1):
            pts = [c.proche((s * x, c.avant + .017, c.bouche + dz)) for x, dz in ((.024, .0005), (.031, .003), (.039, .008), (.046, .015))]
            for (p, n), (q, m) in zip(pts, pts[1:]):
                d = (q - p).orthogonal().normalized()
                obs.append(lib.tube("sourire", lib.courbe([p + n * .0004, (p + q) / 2 + (n + m) * .0012, q + m * .0004], 10), .0007, details.fil_noir(), n=6))
                mi, mn = (p + q) / 2, (n + m).normalized()
                t = (q - p).normalized().cross(mn).normalized()
                obs.append(lib.tube("point", [mi - t * .0035 - mn * .0008, mi + mn * .0022, mi + t * .0035 - mn * .0008], .0007, details.fil_noir(), n=6))
    if o.get("poignets"):
        for cote, s in (("L", 1), ("R", -1)):
            h, f = c.points[f"{cote} Hand"], c.points[f"{cote} Forearm"]
            axe = (h - f).normalized()
            w = h - axe * .025
            obs += details.couture_tour(w, axe, .0345, graine=o["graine"] + s, tours=5, gros=.0017)
            obs += accoudoir(w, s)
            obs.append(details.coulure(w + Vector((s * .01, -.012, -.035)), .09, .0022, o["graine"] + 3))
            obs.append(details.flaque((w.x + s * .012, w.y - .012, .0), .035, o["graine"] + 4))
            rep[f"poignet_{cote}"] = lib.ue(w)
    yg, yd = c.points["LEye"], c.points["REye"]
    bouche = c.proche((0, c.avant - .007, c.bouche))[0]
    joue = c.proche((.036, c.avant + .023, c.yeux - .028))[0]
    rep.update(oeil_gauche=lib.ue(yg + Vector((0, -.012, 0))), oeil_droit=lib.ue(yd + Vector((0, -.012, 0))),
               joue=lib.ue(joue), bouche=lib.ue(bouche), crane=lib.ue(c.points["Head"] + Vector((0, 0, .19))))
    if o.get("chaise"):
        obs += haute_chaise()
    return obs, c, rep


def accoudoir(w, s):
    """Accoudoir et montants sous un poignet."""
    bois = lib.tex_matiere("bois_noir", "dark_wood", (.45, .36, .30), .4)
    z = w.z - .052
    a = lib.cube("accoudoir", (.058, .40, .032), (w.x, w.y + .12, z), bois, biseau=.012)
    p = lib.cube("montant", (.036, .036, z - ASSISE), (w.x, w.y + .02, (z + ASSISE) / 2), bois, biseau=.006)
    q = lib.cube("retour", (abs(w.x) - .19 + .03, .036, .03), (s * ((abs(w.x) + .19) / 2), w.y + .02, ASSISE + .005), bois)
    return [a, p, q]


def haute_chaise():
    """La chaise de Monsieur : haut dossier de bois sombre, coiffé, assise de velours."""
    bois = lib.tex_matiere("bois_noir", "dark_wood", (.45, .36, .30), .4)
    velours = lib.tex_matiere("velours_sang", "velour_velvet", (.32, .05, .045), .85)
    obs = [lib.cube("assise", (.54, .50, .06), (0, .05, ASSISE - .045), bois, biseau=.01),
           lib.cube("coussin", (.46, .42, .045), (0, .04, ASSISE - .005), velours, biseau=.018, segments=3)]
    for s in (1, -1):
        obs.append(lib.tube("pied", [(s * .24, -.18, 0), (s * .235, -.175, .2), (s * .24, -.18, ASSISE - .05)], [.022, .03, .028], bois))
        obs.append(lib.tube("montant", [(s * .25, .28, 0), (s * .24, .28, ASSISE), (s * .255, .31, 1.0), (s * .26, .33, 1.52)], [.028, .032, .028, .024], bois))
        obs.append(lib.patate("pomme", (s * .26, .33, 1.55), (.033, .033, .045), bois, 1, .03))
    obs.append(lib.cube("dossier", (.38, .035, .72), (0, .315, 1.0), velours, rot=(math.radians(-3), 0, 0), biseau=.015))
    obs.append(lib.tube("fronton", lib.courbe([(-.26, .33, 1.42), (-.13, .33, 1.46), (0, .33, 1.56), (.13, .33, 1.46), (.26, .33, 1.42)], 30), .028, bois))
    return obs


# ------------------------------------------------------------------ petits objets
def larme():
    lib.vider()
    eau = lib.matiere("larme", teinte=(.75, .78, .80), rug=.02, genre="verre", alpha=.35)
    goutte = lib.revolution("goutte", [(0.0, -.0052), (.0022, -.0045), (.0032, -.0022), (.0028, .0008), (.0015, .0035), (.0004, .0062), (0.0, .0068)], eau, 20)
    goutte.scale = (1.0, .65, 1.0)
    return [goutte]


def mouche_seule():
    lib.vider()
    return details.mouche((0, 0, 0), (0, -1, 0), cap=1.9, taille=1.15)


def bobine():
    lib.vider()
    bois = lib.tex_matiere("bois_clair", "dark_wood", (1.5, 1.2, .9), .5)
    fil = details.fil_noir()
    acier = lib.matiere("acier", teinte=(.35, .34, .32), rug=.28, metal=1.0)
    obs = [lib.revolution("joue", [(0, 0), (.026, 0), (.026, .006), (.012, .008), (.012, .05), (.026, .052), (.026, .058), (0, .058)], bois, 28)]
    pts = []
    for i in range(520):
        t = i / 519
        a = t * math.tau * 24
        r = .0185 + .0022 * math.sin(i * 1.7) * .25
        pts.append((r * math.cos(a), r * math.sin(a), .009 + t * .040))
    obs.append(lib.tube("enroule", pts, .0011, fil, n=5))
    bout = [(.0185, 0, .022), (.05, -.02, .004), (.09, -.01, .0012), (.12, -.05, .0012), (.17, -.04, .0012), (.21, -.07, .0012)]
    obs.append(lib.tube("bout", lib.courbe(bout, 40), .0008, fil, n=5))
    obs.append(lib.tube("aiguille", [(.20, -.066, .0022), (.268, -.072, .0022)], [.00125, .0002], acier, n=8))
    obs.append(lib.tube("chas", lib.courbe([(.20, -.066, .0022), (.195, -.0645, .0026), (.19, -.066, .0022), (.195, -.0675, .0018), (.20, -.066, .0022)], 16), .0006, acier, n=6))
    de = lib.revolution("de", [(.0105, 0), (.0100, .006), (.0088, .017), (.0075, .022), (.004, .0245), (0, .025)], acier, 24, pos=(-.055, -.03, 0))
    obs.append(de)
    return obs


def coussin(lettre):
    """Coussin d'assise aux initiales brodées (« C. » ou « R. »), pour la chaise du joueur."""
    lib.vider()
    velours = lib.tex_matiere("velours_creme", "velour_velvet", (.85, .72, .55), .9)
    fil = lib.matiere("fil_broderie", teinte=(.10, .012, .012), rug=.45)
    c = lib.cube("coussin", (.34, .10, .24), (0, .2, ASSISE + .15), velours, rot=(math.radians(-8), 0, 0), biseau=.045, segments=4)
    c2 = lib.cube("assise", (.40, .38, .05), (0, .02, ASSISE + .02), velours, biseau=.022, segments=3)
    obs = [c, c2]
    M = Matrix.Translation((0, .2, ASSISE + .15)) @ Matrix.Rotation(math.radians(-8), 4, "X")
    traits = {"C": [[(.045, .055), (.01, .075), (-.035, .06), (-.055, .01), (-.04, -.045), (0, -.07), (.045, -.05)]],
              "R": [[(-.045, -.072), (-.043, 0), (-.045, .072)], [(-.043, .07), (.01, .075), (.04, .045), (.02, .008), (-.042, .002)], [(-.015, .004), (.02, -.03), (.05, -.072)]]}[lettre]
    traits = traits + [[(.066, -.070), (.072, -.066), (.068, -.062), (.066, -.070)]]
    for t in traits:
        pts = [M @ Vector((x, -.0525, z)) for x, z in t]
        ligne = lib.courbe(pts, 40)
        obs.append(lib.tube("broderie", ligne, .0028, fil, n=6))
        for i in range(1, len(ligne) - 1):                      # points de broderie
            d = (ligne[i + 1] - ligne[i - 1]).normalized()
            t_ = d.cross(Vector((0, -1, 0))).normalized()
            obs.append(lib.tube("point", [ligne[i] - t_ * .0055, ligne[i] + Vector((0, -.0035, 0)), ligne[i] + t_ * .0055], .0010, fil, n=4))
    return obs


def mains_cousues():
    """La fin « ne rien faire » : tes avant-bras et tes mains, cousus aux accoudoirs de la chaise."""
    lib.vider()
    c = corps.Corps("Female_Adult_09", tete="Ada", cheveux="Hair_S_Updo", nom="joueur")
    c.peindre("vivant", graine=31)
    c.poser("sit_table_idle_neutral_01", .2, os_=[("Head", "x", 10)])
    for cote, s in (("L", 1), ("R", -1)):
        c.bras(cote, (s * .235, -.27, .735), coude_cote=.45, coude_bas=.5, coude_arriere=1.0)
        c.main(cote, (s * .06, -1, -.10), (0, 0, -1))
        c.doigts(cote, 22 if cote == "L" else 10)
    ob = c.figer(au_sol=False, centre=None)
    pel = c.points["Pelvis"]
    T = Matrix.Translation((-pel.x, -pel.y + .035, ASSISE + .12 - pel.z))
    ob.data.transform(T)
    c.points = {k: T @ v for k, v in c.points.items()}
    # on ne garde que les avant-bras et les mains
    import bmesh
    garde = []
    for cote in "LR":
        h, f = c.points[f"{cote} Hand"], c.points[f"{cote} Forearm"]
        garde.append((h, f))
    bm = bmesh.new()
    bm.from_mesh(ob.data)

    def dehors(v):
        for h, f in garde:
            a = (h - f).normalized()
            t = (v.co - f).dot(a)
            r = (v.co - f - a * t).length
            if t > -.03 and t < (h - f).length + .22 and r < .09:
                return False
        return True
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if dehors(v)], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    obs = [ob]
    rep = {}
    for cote, s in (("L", 1), ("R", -1)):
        h, f = c.points[f"{cote} Hand"], c.points[f"{cote} Forearm"]
        axe = (h - f).normalized()
        w = h - axe * .03
        obs += details.couture_tour(w, axe, .033, graine=40 + s, tours=5, gros=.0018)
        obs += accoudoir(w, s)
        for k in range(3):
            obs.append(details.coulure(w + Vector((s * (.008 + .008 * k), -.008 - .01 * k, -.018)), .035 + .02 * k, .0024, 50 + k + s))
        obs.append(details.flaque((w.x + s * .018, w.y - .015, w.z - .0355), .030, 60 + s))
        rep[f"poignet_{cote}"] = lib.ue(w)
    # et le fil traverse la main : des points en croix sur le dos, de chaque côté jusque dans le bois
    from mathutils.bvhtree import BVHTree
    arbre = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
    fil, sang = details.fil_noir(), details.sang(False)
    rng = __import__("random").Random(8)
    for cote, s in (("L", 1), ("R", -1)):
        h, majeur = c.points[f"{cote} Hand"], c.points[f"{cote} Finger2"]
        u = (majeur - h).normalized()
        t = u.cross(Vector((0, 0, 1))).normalized()
        w = h - (h - c.points[f"{cote} Forearm"]).normalized() * .03
        rangs = []
        for k, q in enumerate((.18, .46, .74)):
            paire = []
            for g in (1, -1):
                m = h.lerp(majeur, q) + t * g * (.022 - .002 * k)
                p, n, _, _ = arbre.ray_cast(m + Vector((0, 0, .09)), (0, 0, -1))
                paire.append(p if p is not None else m)
            rangs.append(paire)
        for k, (a_, b_) in enumerate(rangs):
            for p, q in ((a_, rangs[min(k + 1, 2)][1]), (b_, rangs[min(k + 1, 2)][0])) if k < 2 else ((a_, b_),):
                haut = (p + q) / 2 + Vector((0, 0, .011))
                obs.append(lib.tube("point", lib.courbe([p - Vector((0, 0, .003)), p + Vector((0, 0, .0022)), haut, q + Vector((0, 0, .0022)), q - Vector((0, 0, .003))], 18), .00095, fil, n=6))
            for p, g in ((a_, 1), (b_, -1)):
                bas = Vector((p.x, p.y, w.z - .052)) + t * g * .016
                obs.append(lib.tube("attache", lib.courbe([p, p.lerp(bas, .4) + t * g * .006, bas], 10), .00095, fil, n=6))
                obs.append(details.flaque((p.x, p.y, p.z - .0008), .0046 + rng.uniform(0, .0018), 70 + k, .0012, sang, 18, .6))
                obs.append(details.coulure(p + t * g * .002, .018 + rng.uniform(0, .022), .0017, 80 + k, sang))
    # l'aiguille encore dans la peau
    h, f = c.points["R Hand"], c.points["R Forearm"]
    w = h - (h - f).normalized() * .055
    acier = lib.matiere("acier", teinte=(.35, .34, .32), rug=.25, metal=1.0)
    obs.append(lib.tube("aiguille", [w + Vector((-.03, -.01, .03)), w + Vector((.008, .004, .026))], [.0014, .0009], acier, n=8))
    obs.append(lib.tube("fil", lib.courbe([w + Vector((-.03, -.01, .03)), w + Vector((-.05, .02, .012)), w + Vector((-.03, .04, -.01)), w + Vector((-.01, .02, .0))], 30), .0009, details.fil_noir(), n=5))
    rep["vues"] = [((.55, -.95, 1.15), (0, -.22, .70), 55, [((-.7, -.7, 1.2), 9, (1.0, .6, .3), .1), ((.8, -.1, 1.1), 3, (.55, .66, 1.0), .4)], ""),
                   ((.0, -.34, 1.05), (.16, -.30, .72), 55, [((-.4, -.5, 1.1), 4, (1.0, .6, .3), .06), ((.5, -.1, 1.0), 1, (.55, .66, 1.0), .3)], "_visage")]
    return obs, rep
