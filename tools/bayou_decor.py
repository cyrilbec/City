"""Intérieurs des maisons du bayou (M21) : meubles Poly Haven déjà téléchargés pour la ville et décoration louisianaise modelée ici. Appelé après bayou_maison.maison (repère local en cours)."""
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import bayou_maison as MA

B = sys.modules["__main__"]
R = MA.RACINE
CACHE, MT, ARBRES = {}, {}, {}


def charge(nom):
    """Modèle entier, toutes pièces réunies, centré, posé en z = 0 ; None s'il manque."""
    if nom not in CACHE:
        d = next((d for d in (R / "assets" / "interieurs" / "models", R / "assets" / "models", R / "assets" / "bayou" / "models") if (d / nom / f"{nom}.gltf").exists()), None)
        CACHE[nom] = None
        if d:
            avant = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=str(d / nom / f"{nom}.gltf"))
            neufs = [o for o in bpy.data.objects if o not in avant]
            L = [o for o in neufs if o.type == "MESH"]
            for o in neufs:
                o.select_set(o in L)
            bpy.context.view_layer.objects.active = L[0]
            for o in L:
                o.data = o.data.copy() if o.data.users > 1 else o.data
            if len(L) > 1:
                bpy.ops.object.join()
            me = L[0].data
            me.transform(L[0].matrix_world)
            V = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", V)
            V = V.reshape(-1, 3)
            c = (V.min(0) + V.max(0)) / 2
            me.transform(Matrix.Translation((-c[0], -c[1], -V[:, 2].min())))
            me.use_fake_user = True
            for o in [o for o in bpy.data.objects if o not in avant]:
                bpy.data.objects.remove(o)
            CACHE[nom] = me
        else:
            print("[bayou] absent :", nom, flush=True)
    return CACHE[nom]


def met(nom, p, rot=0., e=1., couche=None):
    """Meuble posé dans le repère de la maison ; rot 0 : face vers la façade (-y). p[2] : bas de l'objet."""
    me = charge(nom)
    return B.copie(me, MA.vers_monde(p), rot + MA.ANGLE, e, couche or (0, 0)) if me else None


def dessus(nom, e=1., dx=0., dy=0.):
    """Hauteur du plateau d'un meuble au point (dx, dy) de son repère, mesurée par un rayon vertical."""
    me = charge(nom)
    if not me:
        return .75 * e
    if nom not in ARBRES:
        ARBRES[nom] = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])
    h = ARBRES[nom].ray_cast(Vector((dx / e, dy / e, 9)), Vector((0, 0, -1)))[0]
    return (h.z if h else .75) * e


def ilots(nom, couleurs, rug=.7, vernis=0.):
    """Matière dont chaque morceau séparé prend une des couleurs."""
    m, t, b = B.noeuds(nom)
    c = t.nodes.new("ShaderNodeValToRGB")
    c.color_ramp.interpolation = "CONSTANT"
    el = c.color_ramp.elements
    while len(el) < len(couleurs):
        el.new(.5)
    for i, q in enumerate(couleurs):
        el[i].position, el[i].color = i / len(couleurs), (*q, 1)
    B.lie(t, MA.ilot(t), c.inputs[0]), B.lie(t, c.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value, b.inputs["Coat Weight"].default_value = rug, vernis
    return m


def materiaux():
    if MT:
        return
    U = MA.mat_uni
    MT.update(cypres=MA.mat_ville("d_cypres", "dark_wood", (.24, .125, .055), .8, .7, .6, rug=.42), fer=U("d_fonte", (.018, .017, .016), .55, .6), laiton=U("d_laiton", (.55, .36, .10), .25, 1.),
              drap=U("d_drap", (.78, .75, .68), .9), courtepointe=ilots("d_courtepointe", [(.42, .05, .04), (.06, .10, .28), (.75, .68, .52), (.62, .36, .05), (.10, .22, .12), (.55, .22, .20), (.30, .38, .48)], .92),
              tresse=ilots("d_tresse", [(.30, .05, .04), (.42, .33, .20), (.05, .09, .15), (.10, .16, .09), (.55, .45, .30)], .95), plume=ilots("d_plume", [(.24, .02, .36), (.02, .30, .10), (.80, .48, .03), (.02, .22, .42)], .6),
              perle=ilots("d_perle", [(.22, .02, .34), (.02, .26, .08), (.75, .45, .04)], .12, 1.), bocal=ilots("d_bocal", [(.45, .04, .01), (.10, .20, .03), (.50, .25, .03), (.20, .07, .02), (.55, .45, .25), (.06, .14, .16)], .08, 1.),
              os=U("d_os", (.62, .55, .42), .6), braise=U("d_braise", (1., .22, .03), .8, 0, 7.), corde=U("d_corde", (.34, .25, .13), .95), piment=ilots("d_piment", [(.45, .015, .01), (.55, .05, .01), (.35, .01, .01)], .25, .5),
              cuir=U("d_cuir", (.10, .035, .015), .45), rouge=U("d_rouge", (.35, .015, .02), .3), ivoire=U("d_ivoire", (.75, .70, .58), .35), paille=MA.mat_ville("d_paille", "weathered_planks", (.55, .40, .17), .5, 2., .5),
              brique=bpy.data.materials["m_brique"], noir=U("d_suie", (.012, .011, .010), .95), cire=U("d_cire", (.72, .62, .42), .5), flamme=U("d_flamme", (1., .55, .18), .5, 0, 45.), mousse=bpy.data.materials["f_mousse"],
              livre=ilots("d_livre", [(.22, .03, .02), (.04, .10, .06), (.03, .05, .13), (.28, .17, .06), (.10, .06, .03), (.35, .30, .20), (.16, .02, .07)], .6), pate=ilots("d_pate", [(.55, .30, .09), (.62, .38, .14), (.48, .24, .07)], .8), mais=U("d_mais", (.78, .50, .05), .45), cuivre=U("d_cuivre", (.70, .28, .13), .22, 1.), cafe=U("d_cafe", (.16, .075, .03), .12), sucre=U("d_sucre", (.85, .84, .80), .95))
    MT["parquet"] = MA.mat_ville("d_parquet", "dark_wood", (.42, .22, .10), .75, .9, .5, ilots=.45, rug=.42, taches=.15)
    MT["parquet"].node_tree.nodes["Principled BSDF"].inputs["Coat Weight"].default_value = .12
    MT["velours"] = MA.mat_uni("d_velours", (.23, .018, .025), .85)
    MT["velours"].node_tree.nodes["Principled BSDF"].inputs["Sheen Weight"].default_value = .8
    MT["ebene"], MT["blanc"] = MA.mat_uni("d_ebene", (.014, .010, .009), .12), MA.mat_uni("d_boiserie", (.70, .66, .56), .38)
    for nom, c in (("lambris_vert", (.055, .115, .085)), ("lambris_bleu", (.07, .14, .17)), ("lambris_prune", (.13, .035, .05)), ("lambris_creme", (.62, .56, .43))):
        MT[nom] = MA.mat_ville("d_" + nom, "white_planks_clean", c, .35, .6, .35, rug=.36, taches=.1)
    for nom, a, b_ in (("papier_vert", (.34, .40, .29), (.28, .345, .25)), ("papier_bleu", (.46, .52, .50), (.38, .46, .465)), ("papier_rouge", (.27, .060, .055), (.215, .042, .042)), ("papier_ocre", (.62, .47, .24), (.55, .40, .19))):
        # papier peint : bandes de 9 cm, filets, semis de fleurons
        m, t, b = B.noeuds("d_" + nom)
        u = t.nodes.new("ShaderNodeTexCoord")
        x = t.nodes.new("ShaderNodeSeparateXYZ")
        B.lie(t, u.outputs["UV"], x.inputs[0])
        on = lambda e, f: B.calc(t, "SINE", B.calc(t, "MULTIPLY", e, f))
        bande = B.rampe(t, on(x.outputs[0], 2 * math.pi / .13), -.08, .08)
        filet = B.rampe(t, B.calc(t, "ABSOLUTE", on(x.outputs[0], 2 * math.pi / .13)), .16, .10)
        px, py = B.calc(t, "SUBTRACT", B.calc(t, "FRACT", B.calc(t, "DIVIDE", x.outputs[0], .13)), .25), B.calc(t, "SUBTRACT", B.calc(t, "FRACT", B.calc(t, "DIVIDE", x.outputs[1], .13)), .5)
        ang, ray = B.calc(t, "ARCTAN2", py, px), B.calc(t, "SQRT", B.calc(t, "ADD", B.calc(t, "MULTIPLY", px, px), B.calc(t, "MULTIPLY", py, py)))
        fleur = B.rampe(t, B.calc(t, "SUBTRACT", ray, B.calc(t, "MULTIPLY", B.calc(t, "ABSOLUTE", on(ang, 2.5)), .17)), .035, .0)
        c = B.melange(t, B.calc(t, "MULTIPLY", fleur, .34), B.melange(t, B.calc(t, "MULTIPLY", filet, .35), B.melange(t, bande, a, b_), (.62, .47, .20)), (.66, .52, .26))
        B.lie(t, B.melange(t, B.calc(t, "MULTIPLY", B.bruit(t, 1.1), .22), c, tuple(q * .55 for q in b_)), b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = .62
        MT[nom] = m
    m, t, b = B.noeuds("d_feu")                 # flamme : jaune à la base, orange, puis transparente à la pointe
    g, z = t.nodes.new("ShaderNodeAttribute"), None
    u, x, tr, em, mx = (t.nodes.new(q) for q in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeBsdfTransparent", "ShaderNodeEmission", "ShaderNodeMixShader"))
    B.lie(t, u.outputs["Generated"], x.inputs[0])
    B.lie(t, B.melange(t, B.rampe(t, x.outputs[2], .1, .8), (1., .52, .14), (1., .14, .015)), em.inputs["Color"])
    em.inputs["Strength"].default_value = 11.
    B.lie(t, B.calc(t, "MULTIPLY", B.rampe(t, x.outputs[2], 1., .35), B.rampe(t, B.bruit(t, 16.), .28, .6)), mx.inputs[0]), B.lie(t, tr.outputs[0], mx.inputs[1]), B.lie(t, em.outputs[0], mx.inputs[2]), B.lie(t, mx.outputs[0], t.nodes["Material Output"].inputs["Surface"])
    MT["feu"] = m
    m, t, b = B.noeuds("d_gaze")
    tr, tl, mx = t.nodes.new("ShaderNodeBsdfTransparent"), t.nodes.new("ShaderNodeBsdfTranslucent"), t.nodes.new("ShaderNodeMixShader")
    tl.inputs["Color"].default_value, mx.inputs[0].default_value = (.85, .82, .74, 1), .24
    B.lie(t, tr.outputs[0], mx.inputs[1]), B.lie(t, tl.outputs[0], mx.inputs[2]), B.lie(t, mx.outputs[0], t.nodes["Material Output"].inputs["Surface"])
    MT["gaze"] = m
    for i, f in enumerate(("berge_aube", "marais_soir", "berge_soir", "marais_aube", "sol_soir")):      # tableaux : nos propres vues du bayou
        m, t, b = B.noeuds(f"d_toile{i}")
        c = R / "out" / "bayou" / f"{f}.png"
        if c.exists():
            u = t.nodes.new("ShaderNodeTexCoord")
            B.lie(t, B.melange(t, .25, B.image(t, c, True, u.outputs["UV"]), (.9, .62, .28), "SOFT_LIGHT"), b.inputs["Base Color"])
        else:
            b.inputs["Base Color"].default_value = (.12, .16, .08, 1)
        b.inputs["Roughness"].default_value = .4
        MT[f"toile{i}"] = m


class Objet(MA.Bati):
    """Objet de décor : matériaux par nom."""

    def __init__(self):
        super().__init__()
        self.noms = []

    def k(self, nom):
        if nom not in self.noms:
            self.noms.append(nom)
        return self.noms.index(nom)

    def pose(self, p, rot=0., lisse=False, penche=(0, 0)):
        o = B.pose(self.objet("decor", [MT[n] for n in self.noms], lisse))
        o.location, o.rotation_euler = MA.vers_monde(p), (*penche, rot + MA.ANGLE)
        return o


def lit(p, rot, rng):
    """Lit à colonnes, courtepointe en carrés, moustiquaire relevée d'un côté."""
    O, L, l = Objet(), 2.05, 1.55
    for x in (-l / 2, l / 2):
        for y in (0, L):
            O.tourne(x, y, [(0, .045), (.1, .05), (.12, .035), (.3, .055), (.62, .055), (.64, .035), (.7, .05), (1.2, .035), (1.9, .024), (2.12, .03), (2.16, .045), (2.2, .01)], O.k("cypres"), 14)
    c = O.k("cypres")
    for y in (-.02, L - .02):
        O.boite(-l / 2, l / 2, y, y + .045, .28, .48, c), O.boite(-l / 2, l / 2, y, y + .03, 2.08, 2.12, c)
    for x in (-l / 2 - .02, l / 2 - .02):
        O.boite(x, x + .045, 0, L, .28, .48, c), O.boite(x, x + .03, 0, L, 2.08, 2.12, c)
    O.boite(-l / 2, l / 2, L, L + .05, .48, 1.25, c)
    O.boite(-l / 2 + .03, l / 2 - .03, .04, L - .02, .4, .64, O.k("drap"))
    q, a = O.k("courtepointe"), .1
    n, m = int(l / a) + 6, 15
    for i in range(n):
        for j in range(m):
            def pt(u, v):
                x, z = (u - n / 2) * a, .665 + .008 * math.sin(u * 1.7) * math.sin(v * 1.3)
                d = max(0, abs(x) - l / 2 + .02)
                return (math.copysign(min(abs(x), l / 2 + .02 + d * .1), x), v * a - .0, z - d * .97)
            P = [pt(i + .02, j + .02), pt(i + .98, j + .02), pt(i + .98, j + .98), pt(i + .02, j + .98)]
            (O.ajoute(P, [(0, 1, 2), (0, 2, 3)], mat=q) if (i + j) % 3 else O.ajoute(P, [(0, 1, 2, 3)], mat=q))
    for x in (-.38, .38):
        V = [(x + .33 * math.cos(t) * math.cos(f) ** .5, L - .25 + .2 * math.sin(t) * math.cos(f) ** .5, .72 + .1 * math.sin(f)) for f in (-1.4, -.7, 0, .7, 1.4) for t in np.linspace(0, 6.283, 18, endpoint=False)]
        O.ajoute(V, [(i * 18 + j, i * 18 + (j + 1) % 18, (i + 1) * 18 + (j + 1) % 18, (i + 1) * 18 + j) for i in range(4) for j in range(18)] + [tuple(range(72, 90))], mat=O.k("drap"))
    g = O.k("gaze")
    for x, y0, y1, serre in ((-l / 2, 0, L, .0), (l / 2, 0, L, .72), (None, 0, 0, .0)):
        n = 40
        V = []
        for f in np.linspace(0, 1, 9):
            for i in range(n + 1):
                u = i / n
                r = 1 - serre * math.sin(math.pi * min(1, f * 1.1)) ** 1.5
                w = .035 * math.sin(i * 1.45) * (.3 + f)
                V.append((x + w, y1 - (y1 - y0) * u * r, 2.1 - 2.02 * f) if x is not None else ((u - .5) * l, -.03 + w, 2.1 - 2.02 * f * (.35 + .65 * abs(2 * u - 1) ** .6)))
        O.ajoute(V, [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(8) for i in range(n)], mat=g)
    O.ajoute([(-l / 2, 0, 2.11), (l / 2, 0, 2.11), (l / 2, L, 2.11), (-l / 2, L, 2.11)], [(0, 1, 2, 3)], mat=g)
    O.pose(p, rot, True)


def tapis(p, a, b, rot=0.):
    """Tapis ovale de tresses cousues en spirale."""
    O, n = Objet(), int(b / .035)
    for k in range(n):
        f = (k + .7) / n
        t = np.linspace(0, 2 * math.pi, 73)
        O.tube([(((a - b) + b * f) * math.cos(u), b * f * math.sin(u), .012 + .003 * math.sin(u * 40 + k)) for u in t], [.017] * 73, 6, O.k("tresse"), .1)
    O.pose(p, rot, True)


def tableau(p, rot, l, h, i, cadre="laiton"):
    """Cadre mouluré contre un mur ; centre p ; face vers -y."""
    O, c = Objet(), None
    c, t = O.k(cadre), O.k(f"toile{i % 5}")
    for e, f, g in ((0, .035, .05), (.035, .065, .035), (.065, .09, .045)):
        for s in (-1, 1):
            O.boite(*sorted((s * (l / 2 + .09 - e), s * (l / 2 + .09 - f))), -g, 0, -h / 2 - .09 + e, h / 2 + .09 - e, c), O.boite(-l / 2 - .09 + e, l / 2 + .09 - e, -g, 0, *sorted((s * (h / 2 + .09 - e), s * (h / 2 + .09 - f))), c)
    O.ajoute([(-l / 2, -.015, -h / 2), (l / 2, -.015, -h / 2), (l / 2, -.015, h / 2), (-l / 2, -.015, h / 2)], [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], t)
    O.pose(p, rot)


def masque(p, rot, rng):
    """Masque de carnaval emplumé, colliers de perles pendus dessous."""
    O, V, n = Objet(), [], 13
    for j in range(7):
        for i in range(n):
            u, v = (i / (n - 1) - .5) * 2, (j / 6 - .5) * 2
            V.append((.105 * u, -.075 * math.sqrt(max(0, 1 - u * u * .8)) - (.035 if abs(u) < .2 and v < .2 else 0), .06 * v * (1 - .35 * u * u) + .02 * u * u))
    O.ajoute(V, [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(6) for i in range(n - 1) if not (j in (2, 3) and i in (2, 3, 4, 7, 8, 9))], mat=O.k("laiton"))
    for k in range(17):
        a = math.radians(-65 + 130 * k / 16)
        L, o = rng.uniform(.2, .34), np.array([.09 * math.sin(a), -.02, .05 + .015 * math.cos(a)])
        d, w = np.array([math.sin(a), -.15, math.cos(a)]), np.array([math.cos(a), 0, -math.sin(a)]) * .017
        O.ajoute([o, o + d * L * .4 + w, o + d * L * .85 + w * 1.3 + [0, -.02, 0], o + d * L + [0, -.05, 0], o + d * L * .85 - w * 1.3 + [0, -.02, 0], o + d * L * .4 - w], [(0, 1, 2, 3, 4, 5)], mat=O.k("plume"))
    for c in range(3):
        l = rng.uniform(.22, .42)
        for i in range(34):
            t = i / 33 * math.pi
            O.tube([(.07 * math.cos(t) * (1 + .15 * c), -.03, -.05 - l * math.sin(t) - .0055), (.07 * math.cos(t) * (1 + .15 * c), -.03, -.05 - l * math.sin(t)), (.07 * math.cos(t) * (1 + .15 * c), -.03, -.05 - l * math.sin(t) + .0055)], [.001, .0062, .001], 6, O.k("perle"))
    O.pose(p, rot, True)


def etagere(p, rot, l, rangs, rng, quoi="bocal"):
    """Tablettes de cyprès chargées de bocaux, sauces piquantes, vaisselle."""
    O = Objet()
    c = O.k("cypres")
    for s in (-1, 1):
        O.boite(s * l / 2 - .02, s * l / 2 + .02, -.24, 0, 0, rangs * .34, c)
    O.boite(-l / 2, l / 2, -.015, 0, 0, rangs * .34, c)
    for r in range(rangs + 1):
        z = r * .34
        O.boite(-l / 2, l / 2, -.25, 0, z, z + .022, c)
        if r == rangs:
            continue
        x = -l / 2 + .07
        while x < l / 2 - .07:
            a, h = rng.uniform(.022, .05), rng.uniform(.1, .25)
            for y in ((-.17, -.08) if a < .04 else (-.12,)):
                if quoi == "vaisselle" and rng.random() < .55:
                    O.tourne(x, y, [(z + .022, .02), (z + .03, a), (z + .08, a * 1.15), (z + .082, a * 1.05), (z + .035, a * .8)], O.k("ivoire"), 14)
                else:
                    O.tourne(x, y, [(z + .022, a), (z + .022 + h * .62, a), (z + .022 + h * .74, a * .45), (z + .022 + h * .93, a * .38)] if rng.random() < .6 else [(z + .022, a), (z + .022 + h * .8, a), (z + .022 + h * .85, a * .85)], O.k("bocal"), 12)
                    O.tourne(x, y, [(z + .022 + h * .85, a * .5), (z + .022 + h, a * .5), (z + .024 + h, .002)], O.k("fer" if rng.random() < .5 else "corde"), 10)
            x += a * 2 + rng.uniform(.012, .05)
    O.pose(p, rot, False)


def bibliotheque(p, rot, l, rangs, rng):
    """Étagère pleine : livres droits ou couchés, bibelots, coquillages, fiole."""
    O, c = Objet(), None
    c, pas = O.k("cypres"), .36
    for s in (-1, 1):
        O.boite(s * l / 2 - .02, s * l / 2 + .02, -.30, 0, 0, rangs * pas + .04, c)
    O.boite(-l / 2, l / 2, -.015, 0, 0, rangs * pas, c), O.boite(-l / 2 - .04, l / 2 + .04, -.33, .01, rangs * pas + .03, rangs * pas + .07, c)
    for r in range(rangs + 1):
        z = r * pas + .05
        O.boite(-l / 2, l / 2, -.29, 0, z - .025, z, c)
        x = -l / 2 + .03
        while x < l / 2 - .08 and r < rangs:
            q = rng.random()
            if q < .80:
                e, h, d = rng.uniform(.018, .048), rng.uniform(.18, .28), rng.uniform(.13, .19)
                O.boite(x, x + e, -.25, -.25 + d, z, z + h, O.k("livre")), O.boite(x + .003, x + e - .003, -.248, -.25 + d + .002, z + .004, z + h + .001, O.k("ivoire"))
                for f in (.18, .8):
                    O.boite(x + .001, x + e - .001, -.2515, -.249, z + h * f, z + h * f + .006, O.k("laiton"))
                x += e + .002
            elif q < .9:
                for k in range(rng.randrange(2, 5)):
                    O.boite(x, x + .2, -.26, -.11, z + .035 * k, z + .035 * k + .032, O.k("livre"))
                x += .22
            else:
                O.tourne(x + .06, -.15, [(z, .035), (z + .02, .05), (z + .09, .055), (z + .13, .025), (z + .17, .03)], O.k(rng.choice(("bocal", "ivoire", "laiton"))), 14)
                x += .13
    O.pose(p, rot)


def gouter(p, rng, r=.33):
    """Beignets au sucre glace, café au lait, partie de cartes en cours."""
    O = Objet()
    O.tourne(0, 0, [(0, .07), (.006, .11), (.014, .145), (.016, .14), (.009, .10)], O.k("ivoire"), 28)
    for k in range(6):
        a, z = k * 2.1, .035 + (.035 if k > 3 else 0)
        x, y, s = .06 * math.cos(a) * (k < 4), .06 * math.sin(a) * (k < 4), .032
        for m, dz, e in (("pate", 0, 1.), ("sucre", .012, .86)):
            V = [(x + s * e * (abs(math.cos(t)) ** .5) * math.copysign(1, math.cos(t)) * math.cos(f), y + s * e * (abs(math.sin(t)) ** .5) * math.copysign(1, math.sin(t)) * math.cos(f), z + dz + .018 * math.sin(f)) for f in (-1.5, -.7, 0, .7, 1.5) for t in np.linspace(.01, 6.27, 16, endpoint=False)]
            O.ajoute(V, [(i * 16 + j, i * 16 + (j + 1) % 16, (i + 1) * 16 + (j + 1) % 16, (i + 1) * 16 + j) for i in range(4) for j in range(16)], mat=O.k(m))
    for a in (.5, 3.4):
        x, y = r * .8 * math.cos(a), r * .8 * math.sin(a)
        O.tourne(x, y, [(0, .04), (.004, .07), (.01, .075)], O.k("ivoire"), 22), O.tourne(x, y, [(.01, .028), (.03, .04), (.075, .044), (.076, .040), (.066, .039)], O.k("ivoire"), 22), O.tourne(x, y, [(.066, .038), (.067, .001)], O.k("cafe"), 18)
        O.tube([(x + .042, y, .06), (x + .068, y, .05), (x + .06, y, .028), (x + .038, y, .025)], [.005] * 4, 6, O.k("ivoire"))
    for k in range(9):
        a, x, y = rng.uniform(-.6, .6) + (0 if k < 5 else 3), rng.gauss(0, .05) + (.02 if k < 5 else -.1), (-r * .78 if k < 5 else r * .75) + rng.gauss(0, .02)
        c, s = math.cos(a), math.sin(a)
        O.ajoute([(x + c * u - s * v, y + s * u + c * v, .002 + .0008 * k) for u, v in ((-.029, -.044), (.029, -.044), (.029, .044), (-.029, .044))], [(0, 1, 2, 3)], mat=O.k("ivoire" if k % 3 else "rouge"))
    O.pose(p, rng.uniform(0, 6))


def table_ferme(p, rot, rng, L=1.9, l=.95):
    """Table de cyprès, bancs, papier journal et « crawfish boil » : écrevisses, maïs, pommes de terre, citrons, bouteilles de sauce."""
    import bayou_nature as NA
    NA.matieres()
    O = Objet()
    c = O.k("cypres")
    for k in range(6):
        O.boite(-L / 2, L / 2, -l / 2 + k * l / 6 + .002, -l / 2 + (k + 1) * l / 6 - .002, .735 + rng.uniform(0, .003), .775, c)
    for x in (-L / 2 + .1, L / 2 - .1):
        for y in (-l / 2 + .08, l / 2 - .08):
            O.tourne(x, y, [(0, .025), (.1, .032), (.4, .045), (.58, .03), (.62, .045), (.735, .045)], c, 12)
    O.boite(-L / 2 + .06, L / 2 - .06, -l / 2 + .05, -l / 2 + .075, .64, .735, c), O.boite(-L / 2 + .06, L / 2 - .06, l / 2 - .075, l / 2 - .05, .64, .735, c)
    for s in (-1, 1):                         # bancs
        y = s * (l / 2 + .32)
        O.boite(-L / 2 + .1, L / 2 - .1, y - .14, y + .14, .42, .455, c)
        for x in (-L / 2 + .3, L / 2 - .3):
            O.boite(x - .02, x + .02, y - .12, y + .12, 0, .42, c)
        O.boite(-L / 2 + .3, L / 2 - .3, y - .015, y + .015, .14, .2, c)
    O.boite(-.62, .62, -.32, .32, .7785, .7795, O.k("ivoire"))
    for k in range(90):
        a, q = k * 2.4, math.sqrt(rng.random())
        x, y, z = .5 * q * math.cos(a), .24 * q * math.sin(a), .80 + .07 * (1 - q) * rng.random()
        u = rng.random()
        if u < .22:                            # épis coupés
            b = rng.uniform(0, 6.28)
            O.tube([(x - .035 * math.cos(b), y - .035 * math.sin(b), z), (x + .035 * math.cos(b), y + .035 * math.sin(b), z)], [.022, .022], 10, O.k("laiton" if False else "mais")), O.ajoute([(x + .0352 * math.cos(b) + .021 * (-math.sin(b)) * math.cos(t), y + .0352 * math.sin(b) + .021 * math.cos(b) * math.cos(t), z + .021 * math.sin(t)) for t in np.linspace(0, 6.28, 10, endpoint=False)], [tuple(range(10))], mat=O.k("mais"))
        elif u < .38:
            O.tourne(x, y, [(z - .02, .004), (z - .012, .02), (z, .026), (z + .012, .02), (z + .02, .004)], O.k("pate"), 12)
        elif u < .45:
            O.tourne(x, y, [(z - .02, .004), (z - .01, .018), (z, .022), (z + .01, .018), (z + .022, .003)], O.k("mais"), 12)
    for k, (x, y) in enumerate(((-.75, .3), (-.68, .34), (.74, -.3), (.8, .3), (-.8, -.28))):
        O.tourne(x, y, [(.776, .026), (.90, .026), (.93, .012), (.965, .011), (.967, .001)], O.k("bocal"), 14), O.tourne(x, y, [(.965, .013), (.985, .012), (.986, .001)], O.k("rouge"), 10)
    O.pose(p, rot)
    e = NA.crustace((.46, .035, .012), u=.068)
    co, si = math.cos(rot), math.sin(rot)
    for k in range(75):
        a, q = k * 2.4, math.sqrt(rng.random())
        x, y = .5 * q * math.cos(a), .25 * q * math.sin(a)
        B.copie(e.data, MA.vers_monde((p[0] + co * x - si * y, p[1] + si * x + co * y, p[2] + .79 + .10 * (1 - q) * rng.random())), rng.uniform(0, 6.28), rng.uniform(.8, 1.15), (rng.gauss(0, .5), rng.gauss(0, .4)))


def casseroles(p, rot, rng):
    """Barre pendue au plafond (en z = 0), poêles et casseroles de cuivre."""
    O = Objet()
    f, k_ = O.k("fer"), O.k("cuivre")
    for x in (-.6, .6):
        O.tube([(x, 0, 0), (x, 0, -.45)], [.006, .006], 5, f)
    O.tube([(-.75, 0, -.45), (.75, 0, -.45)], [.011, .011], 8, f)
    for k, x in enumerate((-.62, -.36, -.08, .22, .5)):
        r, h = rng.uniform(.085, .13), rng.uniform(.03, .10)
        O.tube([(x, 0, -.45), (x, .015, -.50)], [.004, .004], 4, f), O.tube([(x, .01, -.49), (x, 0, -.72)], [.009, .007], 6, f)
        z = -.72 - r
        O.tube([(x, -h, z), (x, -h + .005, z), (x, .0, z), (x, .002, z), (x, -h * .9, z)], [.002, r * .9, r, r * .95, r * .85], 26, k_)
    O.pose(p, rot)


def cheminee(p, rot, feu=True):
    """Foyer de brique, manteau de cyprès, marmite de gombo à la crémaillère, braises. Dos en y = 0, saillie vers -y."""
    O = Objet()
    b, n, c, f = O.k("brique"), O.k("noir"), O.k("cypres"), O.k("fer")
    O.boite(-.95, -.55, -.5, 0, 0, 1.25, b), O.boite(.55, .95, -.5, 0, 0, 1.25, b), O.boite(-.95, .95, -.5, 0, 1.0, 1.32, b), O.boite(-.6, .6, -.5, 0, 1.32, 3., b), O.boite(-1.05, 1.05, -.95, -.02, 0, .05, b)
    O.boite(-.55, .55, -.04, 0, 0, 1., n), O.boite(-1.1, 1.1, -.62, 0, 1.32, 1.42, c), O.boite(-1.0, 1., -.56, 0, 1.24, 1.32, c)
    for k, (x, y, z, a) in enumerate(((-.25, -.28, .13, .1), (.02, -.2, .14, -.1), (.0, -.3, .24, .3))):
        O.tube([(x - .28, y - a * .3, z), (x + .3, y + a * .3, z + .02)], [.055, .05], 9, n)
    for k in range(26):
        a = k * 2.4
        O.tube([(.24 * math.cos(a) * (k / 26) ** .5, -.26 + .13 * math.sin(a) * (k / 26) ** .5, .055 + .05 * (k % 3)), (.24 * math.cos(a) * (k / 26) ** .5 + .03, -.26 + .13 * math.sin(a) * (k / 26) ** .5, .075 + .05 * (k % 3))], [.024, .018], 6, O.k("braise"))
    F = Objet()
    for k in range(13):
        x, y, hh = -.30 + .05 * k, -.24 + .06 * math.sin(k * 2.3), .20 + .20 * abs(math.sin(k * 1.7 + .6)) * (1 - abs(k - 6) / 9)
        F.tube([(x + .022 * math.sin(k * 3 + f * 6) * f, y + .012 * math.cos(k + f * 5), .17 + hh * f) for f in np.linspace(0, 1, 9)], [.012, .030, .036, .034, .028, .021, .013, .006, .001], 9, F.k("feu"))
    F.pose(p, rot, True)
    O.tube([(-.5, -.22, .86), (.12, -.24, .88)], [.012, .012], 6, f), O.tube([(.0, -.24, .87), (.0, -.24, .66)], [.006, .006], 5, f)
    O.tourne(.0, -.24, [(.33, .03), (.34, .13), (.42, .165), (.52, .16), (.58, .13), (.60, .15), (.61, .14), (.56, .12)], f, 20)
    for x, h in ((-.8, .22), (-.62, .16), (.7, .2)):
        O.tourne(x, -.32, [(1.42, .035), (1.43, .02), (1.50, .012), (1.52, .024)], O.k("laiton"), 10), O.tourne(x, -.32, [(1.52, .012), (1.52 + h * .6, .011)], O.k("cire"), 8)
        O.tourne(x, -.32, [(1.525 + h * .6, .002), (1.54 + h * .6, .006), (1.565 + h * .6, .001)], O.k("flamme"), 6)
    O.pose(p, rot)


def piano(p, rot, rng):
    """Piano droit de salon : clavier complet, partition, bougeoirs. Dos en y = 0."""
    O = Objet()
    e, w = O.k("ebene"), 1.46
    O.boite(-w / 2, w / 2, -.34, 0, .06, 1.26, e), O.boite(-w / 2 - .03, w / 2 + .03, -.38, .01, 1.26, 1.30, e), O.boite(-w / 2, w / 2, -.62, -.34, .60, .70, e), O.boite(-w / 2 - .02, w / 2 + .02, -.40, .0, 0, .08, e)
    for s in (-1, 1):
        O.boite(*sorted((s * w / 2, s * (w / 2 - .05))), -.63, -.3, .60, .84, e), O.tourne(s * (w / 2 - .04), -.57, [(0, .03), (.05, .035), (.1, .025), (.3, .045), (.5, .032), (.58, .045), (.6, .045)], e, 12)
        O.boite(*sorted((s * .60, s * .10)), -.352, -.34, .80, 1.16, O.k("cypres")), O.boite(*sorted((s * .58, s * .12)), -.356, -.35, .82, 1.14, e)
        O.tube([(s * .62, -.35, .98), (s * .62, -.46, .97), (s * .62, -.47, 1.01)], [.006] * 3, 6, O.k("laiton")), O.tourne(s * .62, -.47, [(1.01, .035), (1.015, .012)], O.k("laiton"), 12), O.tourne(s * .62, -.47, [(1.015, .010), (1.12, .009)], O.k("cire"), 8), O.tourne(s * .62, -.47, [(1.123, .002), (1.135, .006), (1.16, .001)], O.k("flamme"), 6)
        O.tourne(s * .06, -.46, [(.08, .02), (.085, .03)], O.k("laiton"), 10)
    n, l = 52, (w - .12) / 52
    for k in range(n):
        x = -w / 2 + .06 + k * l
        O.boite(x + .0006, x + l - .0006, -.60, -.45, .70, .722, O.k("ivoire"))
        if k % 7 in (0, 1, 3, 4, 5) and k < n - 1:
            O.boite(x + l - .0055, x + l + .0055, -.55, -.45, .722, .733, O.k("noir"))
    O.boite(-.30, .30, -.41, -.355, .86, .875, e)
    for s in (-1, 1):
        O.ajoute([(0, -.375, .877), (s * .21, -.392, .877), (s * .21, -.37, 1.16), (0, -.355, 1.16)], [(0, 1, 2, 3)], mat=O.k("ivoire"))
        for q in range(8):
            for u in range(3):
                O.boite(*sorted((s * .02, s * .19)), -.3945 + .0025 * q, -.393 + .0025 * q, .905 + .031 * q + .005 * u, .9058 + .031 * q + .005 * u, O.k("noir"))
    O.pose(p, rot)
    T = Objet()
    T.tourne(0, 0, [(0, .17), (.02, .18), (.05, .03), (.42, .03), (.45, .17), (.5, .19), (.53, .17), (.535, .01)], T.k("velours"), 22)
    c, s_ = math.cos(rot), math.sin(rot)
    T.pose((p[0] + s_ * 1.0, p[1] - c * 1.0, p[2]), 0, True)


def velours(p, rot, l, h):
    """Paire de lourds rideaux retenus par une embrasse, sous une cantonnière ; plan du mur en y = 0, face -y, p au sol, milieu de la baie."""
    O = Objet()
    v = O.k("velours")
    O.tube([(-l / 2 - .22, -.12, h), (l / 2 + .22, -.12, h)], [.018, .018], 10, O.k("laiton"))
    for s in (-1, 1):
        O.tourne(s * (l / 2 + .24), -.12, [(h - .035, .004), (h - .02, .03), (h, .036), (h + .02, .03), (h + .035, .004)], O.k("laiton"), 12)
        n, k, V = 44, 16, []
        for j in range(k + 1):
            f = j / k
            z = h - .01 - f * (h - .02)
            serre = 1 - .58 * math.exp(-((z - 1.05) / .32) ** 2) - (.25 if z < 1.05 else 0) * (1 - math.exp(-((z - 1.05) / .32) ** 2))
            for i in range(n + 1):
                u = i / n
                larg = l * .40 * serre
                V.append((s * (l / 2 + .16 - larg * u), -.10 - .032 * math.sin(u * 44) * (.6 + .4 * f), z))
        O.ajoute(V, [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(k) for i in range(n)], mat=v)
        O.tube([(s * (l / 2 + .20), -.02, 1.12), (s * (l / 2 + .10), -.16, 1.04), (s * (l / 2 - .02), -.12, 1.06)], [.012] * 3, 8, O.k("laiton"))
    V, n = [], 60
    for i in range(n + 1):
        u = i / n
        x = (u - .5) * (l + .44)
        V += [(x, -.15 - .015 * math.sin(u * 60), h + .03), (x, -.16 - .02 * math.sin(u * 60), h - .20 - .09 * abs(math.sin(u * math.pi * 3)))]
    O.ajoute(V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], mat=v)
    O.pose(p, rot, True)


def habille(S, z, zt, xb, y0, y1, h, etage):
    """Boiseries : parquet ciré, lambris à panneaux, papier peint, cimaise, corniche et chambranles, interrompus aux portes-fenêtres."""
    k = (MA.W / 2 - MA.G) / 5.9
    bx, D, G = [q * k for q in (-4.55, -2.3, 0, 2.3, 4.55)], MA.D, MA.G
    by = [G + (D - 2 * G) * f for f in (.2, .5, .8)]
    styles = {"planteur": (("papier_ocre", "lambris_vert"), ("papier_vert", "lambris_creme"), ("papier_rouge", "lambris_prune")), "blanche": (("papier_bleu", "lambris_creme"), ("papier_bleu", "lambris_bleu"), ("papier_vert", "lambris_vert")),
              "piles": (("papier_ocre", "lambris_prune"), ("papier_rouge", "lambris_prune"), ("papier_bleu", "lambris_bleu"))}[S["nom"]]
    if not etage:                        # cuisine ocre et verte, salle de musique bleue
        styles = (("papier_ocre", "lambris_vert"), styles[1], ("papier_bleu", "lambris_bleu"))
    M, noms = MA.Bati(), []

    def mt(n):
        if n not in noms:
            noms.append(n)
        return noms.index(n)

    def pan(p, q, trous, papier, lam):
        """Paroi de p à q (axe du monde local) ; pièce à gauche du sens de marche ; trous : (centre, largeur) mesurés depuis p."""
        L = math.dist(p, q)
        ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
        nx, ny = -uy, ux
        def b(a, c, e0, e1, za, zb, m):
            P = [(p[0] + ux * s + nx * e, p[1] + uy * s + ny * e, zz) for zz in (za, zb) for s, e in ((a, e0), (c, e0), (c, e1), (a, e1))]
            for f in ((3, 2, 6, 7), (4, 7, 6, 5), (0, 1, 2, 3), (0, 3, 7, 4), (2, 1, 5, 6)):
                Q = [P[i] for i in f]
                M.ajoute(Q, [(0, 1, 2, 3)], [((i in (1, 2, 5, 6)) * (c - a) + a, P[i][2]) for i in f], m)
        def plein(a, c):
            if c - a < .04:
                return
            la, bl = mt(lam), mt("blanc" if lam != "lambris_creme" else lam)
            b(a, c, 0, .012, z + .95, zt - .02, mt(papier)), b(a, c, 0, .016, z, z + .95, la), b(a, c, 0, .034, z, z + .15, la), b(a, c, 0, .040, z + .93, z + .975, la), b(a, c, 0, .028, z + .90, z + .93, la)
            n = max(1, round((c - a) / .55))
            for i in range(n):
                s0, s1 = a + (c - a) * i / n + .06, a + (c - a) * (i + 1) / n - .06
                if s1 - s0 > .06:
                    for q0, q1, z0, z1 in ((s0, s1, .23, .255), (s0, s1, .825, .85), (s0, s0 + .025, .255, .825), (s1 - .025, s1, .255, .825)):
                        b(q0, q1, .014, .030, z + z0, z + z1, la)
        s = 0.
        for c, w in sorted(trous):
            plein(s, c - w / 2 - .10)
            b(c - w / 2 - .10, c + w / 2 + .10, 0, .012, z + (2.42 if w == 1.1 else min(2.66, zt - z - .16)), zt - .02, mt(papier))
            s = c + w / 2 + .10
        plein(s, L)
        co = mt("blanc")
        for e, dz in ((.10, .05), (.07, .10), (.035, .15)):          # corniche
            b(0, L, 0, e, zt - dz, zt - dz + .055, co)
    for i, (a, c) in enumerate(((-xb, -h - .06), (-h + .06, h - .06), (h + .06, xb))):
        pa, la = styles[i]
        tf = [(q - a, 1.5 if q == 0 else 1.12) for q in bx if a < q < c]
        pan((a, y0), (c, y0), tf, pa, la), pan((c, y1), (a, y1), [(c - q, 1.12) for q in bx if a < q < c], pa, la)
        m = (y0 + y1) / 2
        pan((c, y0), (c, y1), [(m - y0, 1.1)] if i < 2 else [(q - y0, 1.05) for q in by], pa, la)
        pan((a, y1), (a, y0), [(y1 - m, 1.1)] if i > 0 else [(y1 - q, 1.05) for q in by], pa, la)
        n = round((c - a) / .16)
        for j in range(n):                                     # lames de parquet, aboutées au hasard
            y, x = y0, a + (c - a) * j / n
            r = random.Random(j * 7 + i)
            while y < y1:
                l = min(y1 - y, r.uniform(1.2, 2.6))
                M.ajoute([(x + .001, y + .001, z + .004), (x + (c - a) / n - .001, y + .001, z + .004), (x + (c - a) / n - .001, y + l - .001, z + .004), (x + .001, y + l - .001, z + .004)], [(0, 1, 2, 3)], [(q0 + r.random() * 3, q1) for q0, q1 in ((0, y), (.16, y), (.16, y + l), (0, y + l))], mt("parquet"))
                y += l
    for x in (-h, h):                                          # chambranles des passages
        m = (y0 + y1) / 2
        co = mt("blanc")
        for s in (-1, 1):
            M.boite(x - .10, x + .10, *sorted((m + s * .55, m + s * .67)), z, z + 2.36, co)
        M.boite(x - .115, x + .115, m - .72, m + .72, z + 2.25, z + 2.42, co)
    o = B.pose(M.objet("boiseries", [MT[n] for n in noms], False))
    o.location, o.rotation_euler = MA.vers_monde((0, 0, 0)), (0, 0, MA.ANGLE)
    if etage:
        for i, q in enumerate(bx):
            if q and S["nom"] != "piles" or q > 0:
                velours((q, y1 - .02, z), 0, 1.12, min(2.72, zt - z - .2)), velours((q, y0 + .02, z), math.pi, 1.12, min(2.72, zt - z - .2))


def leurre(p, rot, rng):
    """Appelant de bois peint pour la chasse au canard."""
    O = Objet()
    O.tube([(-.17, 0, .10), (-.12, 0, .08), (0, 0, .075), (.09, 0, .08), (.13, 0, .10)], [.01, .055, .078, .062, .02], 14, O.k("cypres"))
    O.tube([(.08, 0, .11), (.10, 0, .16), (.115, 0, .185), (.15, 0, .185)], [.034, .028, .036, .02], 12, O.k(rng.choice(("fer", "cuir", "bocal"))))
    O.tube([(.155, 0, .178), (.205, 0, .172)], [.016, .009], 8, O.k("laiton"))
    O.pose(p, rot, True)


def accordeon(p, rot):
    """Accordéon diatonique cajun."""
    O = Objet()
    O.boite(-.16, -.09, -.08, .08, 0, .27, O.k("rouge")), O.boite(.09, .16, -.08, .08, 0, .27, O.k("rouge"))
    for k in range(12):
        x = -.09 + .015 * k
        O.boite(x, x + .0075, -.083, .083, .005, .265, O.k("ivoire" if k % 2 else "noir")), O.boite(x + .0075, x + .015, -.072, .072, .015, .255, O.k("cuir"))
    for k in range(10):
        O.tourne(.125, -.06 + .0135 * k, [(.27, .005), (.282, .005)], O.k("laiton"), 8)
    O.pose(p, rot)


def banjo(p, rot, penche=(0, 0)):
    O = Objet()
    O.tube([(0, -.04, 0), (0, .04, 0)], [.14, .14], 28, O.k("laiton")), O.ajoute([(.138 * math.cos(a), -.041, .138 * math.sin(a)) for a in np.linspace(0, 6.283, 28, endpoint=False)], [tuple(range(28))], mat=O.k("ivoire"))
    O.boite(-.022, .022, -.045, -.01, .13, .68, O.k("cypres")), O.boite(-.035, .035, -.045, -.02, .68, .82, O.k("cypres"))
    for k in range(5):
        x = -.014 + .007 * k
        O.tube([(x, -.052, -.05), (x, -.049, .72)], [.0009, .0009], 3, O.k("laiton"))
    O.pose(p, rot, False, penche)


def filet(p, rot, l=1.7, h=1.0):
    """Épervier de pêche tendu au mur, flotteurs de liège, deux pagaies croisées."""
    O = Objet()
    n, m = 22, 13
    pt = lambda i, j: (-l / 2 + l * i / n, -.03 - .03 * math.sin(i * .8), h / 2 - h * j / m - .16 * math.sin(math.pi * i / n) - .05 * math.sin(i * 1.7 + j))
    for i in range(n):
        for j in range(m):
            O.tube([pt(i, j), pt(i + 1, j + 1)], [.0036] * 2, 3, O.k("drap")), O.tube([pt(i + 1, j), pt(i, j + 1)], [.0036] * 2, 3, O.k("drap"))
    for i in range(0, n + 1, 2):
        x, y, z = pt(i, 0)
        O.tube([(x - .03, y, z), (x, y, z), (x + .03, y, z)], [.014, .022, .014], 8, O.k("paille"))
    for s in (-1, 1):
        O.tube([(-s * .7, -.075, -.65), (s * .5, -.075, .45)], [.015, .015], 8, O.k("cypres"))
        d, w = np.array([s * .737, 0, .676]), np.array([-.676 * s, 0, .737])
        o = np.array([s * .5, -.075, .45])
        O.ajoute([o + w * .02, o + d * .12 + w * .075, o + d * .42 + w * .075, o + d * .48, o + d * .42 - w * .075, o + d * .12 - w * .075, o - w * .02], [tuple(range(7)), tuple(range(7))[::-1]], mat=O.k("cypres"))
    O.pose(p, rot)


def crane(p, rot):
    """Crâne d'alligator."""
    O, a = Objet(), np.linspace(0, 6.283, 14, endpoint=False)
    X, R_ = np.linspace(0, .46, 14), np.interp(np.linspace(0, .46, 14), [0, .08, .16, .3, .42, .46], [.085, .1, .075, .055, .05, .025])
    for z0, k in ((.035, .5), (.005, .25)):
        V = np.concatenate([np.stack([np.full(14, x), r * np.cos(a), z0 + r * k * np.sin(a)], 1) for x, r in zip(X, R_)])
        O.ajoute(V, [(i * 14 + j, i * 14 + (j + 1) % 14, (i + 1) * 14 + (j + 1) % 14, (i + 1) * 14 + j) for i in range(13) for j in range(14)], mat=O.k("os"))
    for s in (-1, 1):
        O.tube([(.10, s * .045, .07), (.11, s * .045, .092)], [.026, .02], 10, O.k("os")), O.tube([(.105, s * .045, .088), (.11, s * .045, .0935)], [.016, .015], 10, O.k("noir"))
        for i in range(15):
            x = .17 + .019 * i
            O.tube([(x, s * float(np.interp(x, X, R_)) * .93, .028), (x, s * float(np.interp(x, X, R_)) * .97, .006)], [.0045, .0005], 5, O.k("ivoire"))
    O.pose(p, rot, True)


def guirlande(p, rng, quoi="piment", n=70, h=.75):
    """Tresse de piments ou couronne d'ail suspendue."""
    O = Objet()
    O.tube([(0, 0, .15), (0, 0, -h)], [.006, .006], 5, O.k("corde"))
    for k in range(n):
        a, z = k * 2.4, -h * k / n
        d = np.array([math.cos(a), math.sin(a), 0])
        if quoi == "piment":
            L = rng.uniform(.06, .1)
            O.tube([d * .01 + [0, 0, z], d * .045 + [0, 0, z - .015], d * .05 + [0, 0, z - .015 - L]], [.004, .011, .001], 6, O.k("piment"))
        elif k % 3 == 0:
            O.tube([d * .04 + [0, 0, z - .03], d * .045 + [0, 0, z], d * .035 + [0, 0, z + .035]], [.012, .029, .005], 9, O.k("ivoire"))
    O.pose(p, 0, True)


def bougies(p, rng, n=9, r=.28, h=.0):
    O = Objet()
    for k in range(n):
        x, y, z = r * rng.uniform(-1, 1), r * .45 * rng.uniform(-1, 1), rng.uniform(.05, .2)
        c = O.k(rng.choice(("cire", "ivoire", "rouge", "drap")))
        O.tourne(x, y, [(0, .026), (.006, .024), (z, .021), (z + .004, .015)], c, 12), O.tourne(x, y, [(z + .008, .002), (z + .02, .006), (z + .045, .0008)], O.k("flamme"), 6)
    O.pose(p, 0, True)


def enseigne(p, rot, texte, taille=.13):
    """Planche peinte à la main."""
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y, cu.extrude = texte, taille, "CENTER", "CENTER", .003
    t = bpy.data.objects.new("t", cu)
    B.pose(t)
    bpy.context.view_layer.update()
    l, h = t.dimensions.x / 2 + .07, t.dimensions.y / 2 + .05
    O = Objet()
    O.boite(-l, l, -.02, 0, -h, h, O.k("cypres"))
    O.pose(p, rot)
    cu.materials.append(MT["ivoire"])
    a = rot + MA.ANGLE
    t.location = MA.vers_monde(p) + Vector((math.sin(a) * .024, -math.cos(a) * .024, 0))
    t.rotation_euler = (math.pi / 2, 0, a)


def chapeau(p, rot=0., penche=(0, 0)):
    O = Objet()
    O.tourne(0, 0, [(.0, .20), (.012, .205), (.008, .12), (.012, .092), (.09, .08), (.115, .055), (.11, .005)], O.k("paille"), 24), O.tourne(0, 0, [(.016, .094), (.04, .09)], O.k("cuir"), 24)
    O.pose(p, rot, True, penche)


def piece_lum(nom, p, watts, rayon=.09):
    L = bpy.data.lights.new("piece_" + nom, "POINT")
    L.color, L.shadow_soft_size = (1., .60, .30), rayon
    o = B.pose(bpy.data.objects.new("piece_" + nom, L))
    o.location, o["watts"] = MA.vers_monde(p), watts * 1.5


def cloison(M, x, y0, y1, z, zt, mat):
    """Cloison le long de y percée d'un passage de 1,1 m au milieu."""
    m = (y0 + y1) / 2
    for a, b, c, d in ((y0, m - .55, z, zt), (m + .55, y1, z, zt), (m - .55, m + .55, z + 2.25, zt)):
        M.boite(x - .06, x + .06, a, b, c, d, mat)


def decore(S, rng):
    """Étage : chambre, couloir, salon. Rez-de-chaussée (sauf caisse) : cuisine, entrée, salle à musique."""
    MA.regle(S)
    materiaux()
    n = S["nom"]
    xb, y0, y1, h = MA.W / 2 - MA.G - .34, MA.G + .34, MA.D - MA.G - .34, 1.3
    ym = (y0 + y1) / 2
    for etage, z in ((1, MA.Z1 + .062), (0, .112)):
        if not etage and S["bas"] == "caisse":
            continue
        zt = MA.ZE + .08 if etage else MA.Z1 - .17
        M = MA.Bati()
        for x in (-h, h):
            cloison(M, x, y0, y1, z, zt, 0)
        o = B.pose(M.objet("cloisons", [bpy.data.materials["m_dedans_" + n], MT["cypres"]], False))
        o.location, o.rotation_euler = MA.vers_monde((0, 0, 0)), (0, 0, MA.ANGLE)
        habille(S, z, zt, xb, y0, y1, h, etage)
        g, d = (-xb - h) / 2, (xb + h) / 2
        P, PI = math.pi / 2, math.pi
        # couloir ou entrée
        met("vintage_grandfather_clock_01", (-h + .32, y0 + 1.3, z), P), met("ClassicConsole_01", (h - .3, y1 - 1.5, z), -P), met("lantern_chandelier_01", (0, ym, zt - 1.0))
        tableau((-h + .07, y1 - 1.4, z + 1.55), P, .8, .5, 0), tableau((h - .07, y0 + 1.4, z + 1.6), -P, .6, .42, 1), tapis((0, ym, z), 1.5, .62, P), met("antique_ceramic_vase_01", (h - .3, y1 - 1.5, z + dessus("ClassicConsole_01")), 0, .8)
        enseigne((0, y1 - .36, z + 2.72), 0, "Laissez les bons temps rouler", .12), piece_lum(f"{n}{etage}c", (0, ym, zt - 1.1), 26)
        if etage:
            # chambre (gauche)
            lit((g, y1 - 2.35, z), 0, rng), met("ClassicNightstand_01", (g - 1.1, y1 - .45, z)), met("vintage_oil_lamp", (g - 1.1, y1 - .45, z + dessus("ClassicNightstand_01")), 0, .7), piece_lum(n + "ch", (g - 1.1, y1 - .72, z + 1.05), 20), piece_lum(n + "c2", (-h - .45, y0 + 1.5, z + 1.75), 26), met("vintage_oil_lamp", (-h - .38, y0 + 1.45, z + dessus("GothicCommode_01" if n != "blanche" else "drawer_cabinet", 1., -.35)), 0, .7), met("lantern_chandelier_01", (g, y0 + 2.1, zt - 1.3)), piece_lum(n + "c3", (g, y0 + 2.1, zt - 1.1), 30), tableau((g, y1 - .02, z + 1.95), 0, .85, .5, 3), met("treasure_chest", (g + .1, y1 - 2.9, z), 0, .9), masque((-h - .08, y0 + 2.15, z + 1.7), -P, rng)
            met("GothicCommode_01" if n != "blanche" else "drawer_cabinet", (-h - .38, y0 + 1.1, z), -P), met("ornate_mirror_01", (-h - .1, y0 + 1.1, z + (1.32 if n != "blanche" else 1.95)), -P), met("brass_vase_02", (-h - .38, y0 + .8, z + dessus("GothicCommode_01" if n != "blanche" else "drawer_cabinet", 1., .3))), met("vintage_suitcase", (-xb + .5, y0 + 2.7, z), .8)
            met("Rockingchair_01", (-xb + .75, y0 + .9, z), -.7), tapis((g, y0 + 2.0, z), 1.25, .8), met("wicker_basket_01", (-xb + .45, y0 + 2.0, z)), tableau((-h - .07, y1 - 1.3, z + 1.65), -P, .7, .45, 2), chapeau((-xb + .5, y0 + 2.7, z + dessus("vintage_suitcase") - .01), .4)
            guirlande((-xb + .5, y1 - .4, z + 2.5), rng, "ail", 40, .5)
            # salon (droite) : cheminée sur la cloison, sofa face au feu
            cheminee((h + .07, ym + 1.6, z), P)
            met("Sofa_01" if n == "planteur" else "sofa_02" if n == "blanche" else "sofa_03", (xb - .95, ym + 1.6, z), -P), met("ArmChair_01", (d - .1, y1 - .75, z), .35), met("CoffeeTable_01", (d + .15, ym + 1.6, z), P)
            tapis((d, ym + 1.6, z), 1.35, .95, P), leurre((h + .35, ym + 1.35, z + 1.42), .4, rng), crane((h + .3, ym + 1.75, z + 1.42), -.3), tableau((h + .59, ym + 1.6, z + 2.05), P, .75, .47, 3)
            accordeon((d + .15, ym + 1.35, z + dessus("CoffeeTable_01")), .6), bibliotheque((h + .07, y0 + .85, z), P, 1.35, 6, rng), met("potted_plant_04", (xb - .4, y0 + .45, z)), met("round_wooden_table_01", (d, y0 + 1.15, z), 0, .85), met("vintage_oil_lamp", (d + .12, y0 + 1.35, z + dessus("round_wooden_table_01", .85)), 0, .7), gouter((d - .08, y0 + 1.05, z + dessus("round_wooden_table_01", .85) + .002), rng)
            met("ClassicNightstand_01", (xb - .35, y1 - .4, z), -.7), met("brass_vase_03", (xb - .35, y1 - .4, z + dessus("ClassicNightstand_01")))
            met("gallinera_chair", (d + .75, y0 + 1.15, z), -P), met("gallinera_chair", (d - .75, y0 + 1.2, z), P), piece_lum(n + "sa", (d + .12, y0 + 1.35, z + 1.55), 22), piece_lum(n + "fe", (h + .75, ym + 1.6, z + .5), 16, .2)
            for k in range(3):
                masque((h + .08, y0 + 1.75 + .42 * k, z + 1.75 + .12 * (k % 2)), P, rng)
            banjo((h + .2, ym + .35, z + .32), P, (0, .0))
            met("Chandelier_01", (d, ym, zt - 1.05), 0, .8), piece_lum(n + "lu", (d, ym, zt - .95), 26)
        else:
            # cuisine (gauche)
            cheminee((-h - .07, ym + 1.7, z), -P), table_ferme((g - .25, ym + .15, z), P, rng), casseroles((g - .25, ym + .15, zt - .02), P, rng)
            etagere((g, y1 - .02, z + 1.0), 0, 1.5, 4, rng), etagere((-h - .08, y0 + 1.0, z + 1.1), -P, 1.3, 3, rng, "vaisselle"), met("painted_wooden_cabinet", (g, y1 - .35, z), 0, .8)
            for k in range(3):
                guirlande((-h - .25 - .22 * k, ym + .72, zt - .35), rng, "piment" if k % 2 == 0 else "ail", 70, .6)
            met("wicker_basket_01", (g + .6, y0 + .5, z))
            piece_lum(n + "cu", (g, ym + .3, z + 1.95), 34), piece_lum(n + "fc", (-h - .8, ym + 1.7, z + .5), 18, .2), met("wine_barrel_01", (-xb + .45, y1 - .5, z))
            # salle du pêcheur et de musique (droite)
            dt = dessus("dining_table", .8) + .004
            piano((h + .06, y0 + 1.75, z), P, rng), filet((d, y1 - .02, z + 1.75), 0), met("GothicCabinet_01" if n == "planteur" else "vintage_cabinet_01", (h + .4, y1 - 1.1, z), P), crane((d - .3, ym + .1, z + dt), .5), met("dining_table", (d, ym + .1, z), P, .8)
            for k in range(4):
                met("dining_chair_02", (d + (.8 if k % 2 else -.8), ym - .35 + .85 * (k // 2), z), -P if k % 2 else P)
            for k in range(3):
                leurre((xb - .3, y0 + 1.05 + .35 * k, z + dessus("ClassicConsole_01")), rng.uniform(-.5, .5) + P, rng)
            met("ClassicConsole_01", (xb - .32, y0 + .5 + .9, z), -P), enseigne((h + .09, y0 + 1.75, z + 2.45), P, "GUMBO · CRAWFISH · BEIGNETS", .085), tableau((h + .08, ym + 1.25, z + 1.65), P, .7, .44, 4), bougies((d + .15, ym + .1, z + dt), rng)
            banjo((xb - .25, y1 - .35, z + .33), .3, (0, 0)), accordeon((d + .25, ym - .5, z + dt), -.5), gouter((d - .1, ym + .45, z + dt), rng, .25), tapis((d, ym + .1, z), 1.6, 1.1, P), piece_lum(n + "mu", (d, ym + .1, z + 2.0), 46), met("lantern_chandelier_01", (d, ym + .1, zt - 1.05)), masque((h + .09, y0 + 1.35, z + 1.8), P, rng), masque((h + .09, y0 + 2.15, z + 1.8), P, rng), tableau((xb - .02, ym - .05, z + 1.6), -P, .5, .34, 2)
    if n == "piles":          # petit autel de la troisième maison
        z = MA.Z1 + .062
        met("side_table_01", (0, y1 - .45, z)), bougies((0, y1 - .45, z + dessus("side_table_01")), rng, 14, .22), etagere((-.0, y1 - .02, z + 1.2), 0, .9, 1, rng)
