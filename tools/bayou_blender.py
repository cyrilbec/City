"""Bayou (M21, docs/BAYOU.md) : carré d'essai de 60 m, de la berge du bayou Saint-Jean aux premiers cyprès. Hors de la chaîne de la ville.

blender -b --factory-startup --python-exit-code 1 -P tools/bayou_blender.py -- [--vue berge|marais|haut|cypres] [--heure aube|midi|soir|nuit] [--ech 48] [--taille 960]
Écrit out/bayou/<vue>_<heure>.png. Rendu par le processeur : la carte graphique reste libre pour Unreal.
Repère : mètres, x le long de la berge, y de la terre (0) vers le marais (60), surface de l'eau à z = 0.
"""
import math
import random
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

if __name__ == "__main__":                  # lancé par -P : les modules satellites, qui font « import bayou_blender », reçoivent ce même module
    sys.modules.setdefault("bayou_blender", sys.modules[__name__])

RACINE = Path(__file__).resolve().parent.parent
ASSETS, SORTIE = RACINE / "assets" / "bayou", RACINE / "out" / "bayou"
COTE = 60.


# ------------------------------------------------------------------ maillages
class Maille:
    """Sommets, faces, UV ; matériaux par indice."""

    def __init__(self):
        self.v, self.f, self.uv, self.m, self.n = [], [], [], [], 0

    def ajoute(self, v, f, uv=None, mat=0):
        """v (n,3) ; f liste d'indices par face ; uv (n,2) par sommet."""
        self.v.append(np.asarray(v, float))
        uv = np.zeros((len(v), 2)) if uv is None else np.asarray(uv, float)
        for q in f:
            self.f.append([i + self.n for i in q])
            self.uv.extend(uv[list(q)])
            self.m.append(mat)
        self.n += len(v)

    def tube(self, pts, ray, cotes=8, mat=0, tuile=1.):
        """Tube le long de pts ; ray : rayon par point, ou tableau (points, cotes) pour une section découpée."""
        P = np.asarray(pts, float)
        k = len(P)
        R = np.asarray(ray, float)
        R = np.repeat(R[:, None], cotes, 1) if R.ndim == 1 else R
        T = np.gradient(P, axis=0)
        T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
        h = np.array([1., 0, 0]) if abs(T[0][0]) < .8 else np.array([0, 1., 0])
        a = np.linspace(0, 2 * np.pi, cotes, endpoint=False)
        V, L = [], 0.
        tours = max(1, round(2 * np.pi * R[0].mean() / tuile))
        UV = []
        for i in range(k):
            u = h - T[i] * (h @ T[i])
            u /= np.linalg.norm(u)
            h, w = u, np.cross(T[i], u)
            V.append(P[i] + R[i][:, None] * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * w))
            L += np.linalg.norm(P[i] - P[i - 1]) if i else 0
            UV += [(tours * j / cotes, L / tuile) for j in range(cotes)]
        F, base = [], self.n
        self.v.append(np.concatenate(V))
        for i in range(k - 1):
            for j in range(cotes):
                j1 = (j + 1) % cotes
                self.f.append([base + i * cotes + j, base + i * cotes + j1, base + (i + 1) * cotes + j1, base + (i + 1) * cotes + j])
                a0, a1 = UV[i * cotes + j], UV[(i + 1) * cotes + j]
                du = tours / cotes
                self.uv += [a0, (a0[0] + du, a0[1]), (a1[0] + du, a1[1]), a1]
                self.m.append(mat)
        self.n += k * cotes

    def objet(self, nom, mats, lisse=True):
        me = bpy.data.meshes.new(nom)
        me.from_pydata(np.concatenate(self.v).tolist(), [], self.f)
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(self.uv, np.float32).ravel())
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", self.m)
        if lisse:
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.update()
        return bpy.data.objects.new(nom, me)


def pose(ob, coll=None):
    (coll or bpy.context.scene.collection).objects.link(ob)
    return ob


def essaim(nom, enfant, poses):
    """Copies instanciées d'un objet : (position, direction de l'axe x, normale, échelle). Une petite face par copie ; Cycles ne stocke l'enfant qu'une fois."""
    V, F = [], []
    for p, x, n, e in poses:
        x, n = Vector(x).normalized(), Vector(n)
        y = n.cross(x)
        y = (y if y.length > 1e-4 else x.orthogonal()).normalized()
        s = e * .5
        b = len(V)
        p = Vector(p)
        V += [p - x * s - y * s, p + x * s - y * s, p + x * s + y * s, p - x * s + y * s]
        F.append((b, b + 1, b + 2, b + 3))
    me = bpy.data.meshes.new(nom)
    me.from_pydata([tuple(v) for v in V], [], F)
    ob = pose(bpy.data.objects.new(nom, me))
    ob.instance_type, ob.use_instance_faces_scale = "FACES", True
    ob.show_instancer_for_render = ob.show_instancer_for_viewport = False
    c = enfant.copy()
    pose(c)
    c.parent = ob
    c.matrix_local = Matrix()
    return ob


# ------------------------------------------------------------------ matériaux
def noeuds(nom):
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    t = m.node_tree
    return m, t, t.nodes["Principled BSDF"]


def image(t, chemin, couleur, uv=None):
    n = t.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(str(chemin), check_existing=True)
    n.image.colorspace_settings.name = "sRGB" if couleur else "Non-Color"
    if uv:
        t.links.new(uv, n.inputs["Vector"])
    return n.outputs["Color"]


def lie(t, a, b):
    t.links.new(a, b)


def calc(t, op, a, b=0., c=None):
    n = t.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, x in enumerate((a, b) if c is None else (a, b, c)):
        if isinstance(x, (int, float)):
            n.inputs[i].default_value = x
        else:
            lie(t, x, n.inputs[i])
    return n.outputs[0]


def melange(t, f, a, b, mode="MIX"):
    n = t.nodes.new("ShaderNodeMix")
    n.data_type, n.blend_type = "RGBA", mode
    for e, x in ((n.inputs[0], f), (n.inputs[6], a), (n.inputs[7], b)):
        if hasattr(x, "links"):
            lie(t, x, e)
        else:
            e.default_value = x if isinstance(x, (int, float)) else (*x, 1)
    return n.outputs[2]


def bruit(t, ech, detail=5., coord=None):
    n = t.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = ech, detail
    if coord is None:
        g = t.nodes.new("ShaderNodeNewGeometry")
        coord = g.outputs["Position"]
    lie(t, coord, n.inputs["Vector"])
    return n.outputs["Fac"]


def rampe(t, f, x0, x1):
    n = t.nodes.new("ShaderNodeMapRange")
    n.interpolation_type = "SMOOTHSTEP"
    n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = x0, x1
    lie(t, f, n.inputs["Value"])
    return n.outputs["Result"]


def position(t, axe):
    g, s = t.nodes.new("ShaderNodeNewGeometry"), t.nodes.new("ShaderNodeSeparateXYZ")
    lie(t, g.outputs["Position"], s.inputs[0])
    return s.outputs[axe]


def scan(t, b, nom, zoom, relief=1.):
    """Matière photographiée ; rend (couleur, rugosité) et branche la normale (OpenGL attendu par Blender : canal vert retourné)."""
    u, mp = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (zoom, zoom, zoom)
    lie(t, u.outputs["UV"], mp.inputs[0])
    d = ASSETS / "textures" / nom
    s, c = t.nodes.new("ShaderNodeSeparateColor"), t.nodes.new("ShaderNodeCombineColor")
    lie(t, image(t, d / "nor_dx.jpg", False, mp.outputs[0]), s.inputs[0])
    lie(t, s.outputs[0], c.inputs[0]), lie(t, calc(t, "SUBTRACT", 1., s.outputs[1]), c.inputs[1]), lie(t, s.outputs[2], c.inputs[2])
    n = t.nodes.new("ShaderNodeNormalMap")
    n.inputs["Strength"].default_value = relief
    lie(t, c.outputs[0], n.inputs["Color"]), lie(t, n.outputs[0], b.inputs["Normal"])
    a = t.nodes.new("ShaderNodeSeparateColor")
    lie(t, image(t, d / "arm.jpg", False, mp.outputs[0]), a.inputs[0])
    return image(t, d / "diff.jpg", True, mp.outputs[0]), a.outputs[1]


def mat_ecorce(nom, tex, teinte, zoom=1., ligne_eau=True):
    m, t, b = noeuds(nom)
    c, r = scan(t, b, tex, zoom, 1.4)
    c = melange(t, .55, c, teinte, "MULTIPLY")
    z = position(t, 2)
    if ligne_eau:      # pied noirci et lisse jusqu'à la ligne de crue, puis mousse et lichen clair
        crue = calc(t, "ADD", z, calc(t, "MULTIPLY", bruit(t, 2.5), .5))
        c = melange(t, rampe(t, crue, 1.15, .55), c, melange(t, .8, c, (.10, .085, .07), "MULTIPLY"))
        vert = calc(t, "MULTIPLY", rampe(t, bruit(t, 3.), .52, .68), rampe(t, z, 3.2, .7))
        c = melange(t, calc(t, "MULTIPLY", vert, .7), c, (.075, .11, .028))
    c = melange(t, calc(t, "MULTIPLY", rampe(t, bruit(t, 1.7, 8.), .56, .7), .4), c, (.42, .45, .38))
    lie(t, c, b.inputs["Base Color"]), lie(t, r, b.inputs["Roughness"])
    return m


def mat_feuille(nom, clair, sombre, translu=.5, rug=.5, lum=(.45, .62, .08)):
    """Feuille : diffuse des deux côtés, lumière qui traverse, teinte propre à chaque copie."""
    m, t, b = noeuds(nom)
    i = t.nodes.new("ShaderNodeObjectInfo")
    al = calc(t, "FRACT", calc(t, "ADD", i.outputs["Random"], calc(t, "MULTIPLY", bruit(t, .35), 1.)))
    c = melange(t, al, clair, sombre)
    lie(t, c, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rug
    b.inputs["Specular IOR Level"].default_value = .35
    tr, mx = t.nodes.new("ShaderNodeBsdfTranslucent"), t.nodes.new("ShaderNodeMixShader")
    lie(t, melange(t, .6, c, (.55, .75, .12), "MULTIPLY"), tr.inputs["Color"])
    h = melange(t, .55, c, lum)
    lie(t, h, tr.inputs["Color"])
    mx.inputs[0].default_value = translu
    lie(t, b.outputs[0], mx.inputs[1]), lie(t, tr.outputs[0], mx.inputs[2])
    lie(t, mx.outputs[0], t.nodes["Material Output"].inputs["Surface"])
    return m


def mat_sol():
    m, t, b = noeuds("sol")
    herbe, r1 = scan(t, b, "forest_leaves_03", .45)
    boue, r2 = scan(t, b, "brown_mud_leaves_01", .4, 1.2)
    z = calc(t, "ADD", position(t, 2), calc(t, "MULTIPLY", calc(t, "SUBTRACT", bruit(t, 1.2), .5), .5))
    f = rampe(t, z, .12, .42)
    c = melange(t, f, melange(t, .75, boue, (.42, .36, .28), "MULTIPLY"), melange(t, .7, herbe, (.42, .50, .17), "MULTIPLY"))
    lie(t, c, b.inputs["Base Color"])
    mouille = rampe(t, position(t, 2), .3, .03)
    lie(t, calc(t, "SUBTRACT", calc(t, "MAXIMUM", r1, r2), calc(t, "MULTIPLY", mouille, .55)), b.inputs["Roughness"])
    return m


def mat_eau():
    """Eau brune de tanins : on voit le fond au bord (attribut « fond »), noire et miroir au large ; nappes de lentilles d'eau à l'abri du courant."""
    m, t, b = noeuds("eau")
    a = t.nodes.new("ShaderNodeAttribute")
    a.attribute_name = "fond"
    b.inputs["Base Color"].default_value = (.012, .0095, .004, 1)
    b.inputs["Roughness"].default_value, b.inputs["IOR"].default_value = .035, 1.33
    bp = t.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = .12, .02
    ronds = 0.
    for x, y, r in ((28.4, 21.3, 1.), (57.5, 27.6, 1.3), (24.9, 20.4, .6), (36.8, 36.0, .7), (47., 27.5, 1.2), (98, 27, 1.1), (3, 25, 1.)):          # ondes laissées par les poissons
        vm = t.nodes.new("ShaderNodeVectorMath")
        vm.operation = "DISTANCE"
        lie(t, t.nodes.new("ShaderNodeNewGeometry").outputs["Position"], vm.inputs[0])
        vm.inputs[1].default_value = (x, y, 0)
        q = vm.outputs["Value"]
        ronds = calc(t, "ADD", ronds, calc(t, "MULTIPLY", calc(t, "SINE", calc(t, "MULTIPLY", q, 38. / r)), rampe(t, q, r, .15 * r)))
    lie(t, calc(t, "ADD", calc(t, "MULTIPLY", ronds, .28), calc(t, "ADD", bruit(t, 1.3, 2.), calc(t, "MULTIPLY", bruit(t, 6., 2.), .25))), bp.inputs["Height"])
    lie(t, bp.outputs[0], b.inputs["Normal"])
    fres, tr, gl = t.nodes.new("ShaderNodeFresnel"), t.nodes.new("ShaderNodeBsdfTransparent"), t.nodes.new("ShaderNodeMixShader")
    fres.inputs["IOR"].default_value = 1.33
    lie(t, bp.outputs[0], fres.inputs["Normal"])
    tr.inputs["Color"].default_value = (.62, .42, .18, 1)
    opaque = calc(t, "MAXIMUM", rampe(t, a.outputs["Fac"], .0, .62), fres.outputs[0])
    lie(t, opaque, gl.inputs[0]), lie(t, tr.outputs[0], gl.inputs[1]), lie(t, b.outputs[0], gl.inputs[2])
    # lentilles d'eau : mille petites feuilles, nappes déchirées
    l = t.nodes.new("ShaderNodeBsdfPrincipled")
    vo = t.nodes.new("ShaderNodeTexVoronoi")
    vo.inputs["Scale"].default_value = 95.
    g = t.nodes.new("ShaderNodeNewGeometry")
    lie(t, g.outputs["Position"], vo.inputs["Vector"])
    grain = t.nodes.new("ShaderNodeSeparateColor")
    lie(t, vo.outputs["Color"], grain.inputs[0])
    lie(t, melange(t, grain.outputs[0], (.045, .10, .010), (.11, .19, .022)), l.inputs["Base Color"])
    l.inputs["Roughness"].default_value = .45
    b2 = t.nodes.new("ShaderNodeBump")
    b2.invert = True
    b2.inputs["Strength"].default_value, b2.inputs["Distance"].default_value = .5, .004
    lie(t, vo.outputs["Distance"], b2.inputs["Height"]), lie(t, b2.outputs[0], l.inputs["Normal"])
    ab = t.nodes.new("ShaderNodeAttribute")
    ab.attribute_name = "abri"
    nappe = calc(t, "ADD", calc(t, "MULTIPLY", bruit(t, .32, 6.), .75), calc(t, "MULTIPLY", ab.outputs["Fac"], .34))
    bord = calc(t, "ADD", nappe, calc(t, "MULTIPLY", grain.outputs[1], .09))
    masque = calc(t, "GREATER_THAN", bord, .73)
    fin = t.nodes.new("ShaderNodeMixShader")
    lie(t, masque, fin.inputs[0]), lie(t, gl.outputs[0], fin.inputs[1]), lie(t, l.outputs[0], fin.inputs[2])
    lie(t, fin.outputs[0], t.nodes["Material Output"].inputs["Surface"])
    return m


# ------------------------------------------------------------------ plantes
def penne_cypres(mat, rng):
    """Rameau de cyprès chauve : 9 paires de brindilles plumeuses, aiguilles sur deux rangs. Axe +x, 40 cm."""
    M = Maille()
    M.tube([(0, 0, 0), (.2, 0, -.004), (.4, 0, -.025)], [.0022, .0015, .0006], 4)
    for k in range(19):
        x, sg = .03 + .0195 * k, 1 if k % 2 else -1
        L = .125 * math.sin(math.pi * min(1, .25 + .78 * k / 19)) + .02
        a = math.radians(52 - k * .8) * sg
        d, w = np.array([math.cos(a), math.sin(a), rng.uniform(-.25, .05)]), np.array([-math.sin(a), math.cos(a), 0])
        o, nb = np.array([x, 0, -.06 * (x / .4) ** 2 * .4]), 11
        for j in range(nb):
            c = o + d * L * (j + .4) / nb + np.array([0, 0, -.25 * (L * j / nb) ** 2 / .1])
            l = .0155 * math.sin(math.pi * (.2 + .75 * j / nb))
            for s in (1, -1):
                e = c + w * s * l + d * l * .45
                M.ajoute([c - d * .0013, e, c + d * .0022], [(0, 1, 2)], mat=1)
        M.ajoute([o, o + d * L, o + w * .0009], [(0, 1, 2)], mat=1)
    return M.objet("penne", mat)


def rameau_chene(mat, rng):
    M = Maille()
    M.tube([(0, 0, 0), (.16, .01, .01), (.32, 0, 0)], [.004, .003, .001], 4)
    for k in range(24):
        x, a = .04 + .28 * k / 24, k * 2.4
        d = Vector((.55, math.cos(a) * .8, math.sin(a) * .6 + .15)).normalized()
        s = d.cross(Vector((0, 0, 1))).normalized() * .5
        n = s.cross(d) * .16
        L, w = rng.uniform(.05, .078), rng.uniform(.022, .032)
        o = Vector((x, 0, 0))
        M.ajoute([o, o + d * L * .35 + s * w + n * w, o + d * L * .75 + s * w * .85 + n * w, o + d * L, o + d * L * .75 - s * w * .85 + n * w, o + d * L * .35 - s * w + n * w, o + d * L * .5],
                 [(0, 1, 6), (1, 2, 6), (2, 3, 6), (3, 4, 6), (4, 5, 6), (5, 0, 6)], mat=1)
    return M.objet("rameau_chene", mat)


def mousse_espagnole(mat, rng, L=1.2, n=70):
    """Tillandsia : écheveau de brins gris-vert de 2 mm, hérissés de vrilles bouclées, plus long au milieu. Pend vers -z."""
    M = Maille()
    for _ in range(n):
        a, r = rng.uniform(0, 6.283), rng.uniform(0, .10) ** 1.0
        l = L * rng.uniform(.3, 1) * (1 - r * 3.2)
        o, ph, k = np.array([r * math.cos(a) * 1.7, r * math.sin(a), rng.uniform(-.03, .03)]), rng.uniform(0, 6), max(6, int(l / .038))
        f = np.linspace(0, 1, k + 1)[:, None]
        i = np.arange(k + 1)[:, None]
        V = o * (1 - .45 * f) + np.concatenate([.016 * np.sin(ph + i * 1.1) + .03 * np.sin(ph + i * .23) * f, .016 * np.cos(ph * 2 + i * .95) + .03 * np.cos(ph + i * .19) * f, -l * f], 1)
        w = .0011 * np.array([math.cos(ph), math.sin(ph), 0])
        M.ajoute(np.concatenate([V - w, V + w]), [(j, j + 1, k + 2 + j, k + 1 + j) for j in range(k)])
        W, F = [], []
        for q in V[1:]:                    # vrilles : arcs de trois brins qui retombent en boucle
            for _ in range(2):
                b, e = rng.uniform(0, 6.283), rng.uniform(.028, .062)
                d, c = np.array([math.cos(b), math.sin(b), 0]), len(W)
                t = np.array([-d[1], d[0], 0]) * .0009
                for x, z in ((0, 0), (.62, .10), (.95, -.35), (.70, -.95)):
                    p = q + d * e * x + [0, 0, e * z]
                    W += [p - t, p + t + [0, 0, .0008]]
                F += [(c + 2 * j, c + 2 * j + 1, c + 2 * j + 3, c + 2 * j + 2) for j in range(3)]
        M.ajoute(W, F)
    return M.objet("mousse", mat)


def palmetto(mats, rng, n=11):
    """Palmier nain (Sabal minor) : éventails plissés sur de longs pétioles partant du sol."""
    M = Maille()
    for k in range(n):
        az, inc = k * 2.4 + rng.uniform(-.3, .3), math.radians(rng.uniform(38, 80))
        Lp, R = rng.uniform(.55, 1.05), rng.uniform(.42, .62)
        d = np.array([math.cos(az) * math.cos(inc), math.sin(az) * math.cos(inc), math.sin(inc)])
        P = [d * Lp * f + [0, 0, -.1 * f * f] for f in (0, .5, 1)]
        M.tube(P, [.009, .007, .005], 5, 0)
        o, h = P[2], np.array([-math.sin(az), math.cos(az), 0])
        d2 = d * .8 + np.array([math.cos(az), math.sin(az), -.25]) * .45
        d2 /= np.linalg.norm(d2)
        nz = np.cross(h, d2) * -1
        nb = 26
        for j in range(nb):
            t = (j / (nb - 1) - .5) * math.radians(235)
            dj = d2 * math.cos(t) + h * math.sin(t)
            wj = -d2 * math.sin(t) + h * math.cos(t)
            r = R * (1 - .22 * abs(t) / 2) * rng.uniform(.93, 1.04)
            e = .023
            pli = nz * .008
            mi, bo = o + dj * r * .55, o + dj * r + np.array([0, 0, -.16 * R * rng.uniform(.4, 1.5)])
            M.ajoute([o, mi - wj * e + pli, mi - nz * .008, mi + wj * e + pli, bo], [(0, 1, 2), (0, 2, 3), (1, 4, 2), (2, 4, 3)], mat=1)
    return M.objet("palmetto", mats, False)


def roseaux(mats, rng, n=34, H=1.7, massettes=5):
    M = Maille()
    for k in range(n):
        a, r = rng.uniform(0, 6.283), .28 * math.sqrt(rng.random())
        h, b, pen = H * rng.uniform(.55, 1.05), rng.uniform(0, 6.283), rng.uniform(.05, .45)
        o, w = np.array([r * math.cos(a), r * math.sin(a), -.25]), .008 * np.array([-math.sin(b), math.cos(b), 0])
        V = [o + np.array([math.cos(b) * pen * f ** 2.2, math.sin(b) * pen * f ** 2.2, h * f * (1 - .12 * pen * f * f)]) for f in np.linspace(0, 1, 8)]
        L = [w * (1 - f ** 3) for f in np.linspace(0, 1, 8)]
        M.ajoute([v - l for v, l in zip(V, L)] + [v + l for v, l in zip(V, L)], [(i, i + 1, i + 9, i + 8) for i in range(7)], mat=1)
    for k in range(massettes):
        a, r = rng.uniform(0, 6.283), .2 * rng.random()
        o, h = np.array([r * math.cos(a), r * math.sin(a), -.2]), H * rng.uniform(.95, 1.2)
        t = np.array([rng.uniform(-.08, .08), rng.uniform(-.08, .08), h])
        M.tube([o, o + t * .5, o + t], [.004, .0035, .002], 5, 0)
        M.tube([o + t * f for f in (.80, .805, .85, .915, .92)], [.003, .0115, .0125, .011, .002], 8, 2)
    return M.objet("roseaux", mats)


def gazon(mat, rng, n=130, H=.2, R=.34):
    """Plaque d'herbe grasse (Saint-Augustin) : brins larges et courbés de longueurs mêlées, quelques-uns couchés."""
    M = Maille()
    for _ in range(n):
        a, r = rng.uniform(0, 6.283), R * math.sqrt(rng.random())
        b, h, pen = rng.uniform(0, 6.283), H * rng.uniform(.35, 1.1), rng.uniform(.25, 1.1)
        o, d, l = np.array([r * math.cos(a), r * math.sin(a), 0]), np.array([math.cos(b), math.sin(b), 0]), rng.uniform(.0022, .0042)
        w = l * np.array([-math.sin(b), math.cos(b), 0])
        V = [o + d * pen * h * f ** 1.8 + np.array([0, 0, h * f * (1 - .35 * pen * f)]) for f in (0, .35, .7, 1)]
        M.ajoute([V[0] - w, V[0] + w, V[1] - w, V[1] + w, V[2] - w * .7, V[2] + w * .7, V[3]], [(0, 1, 3, 2), (2, 3, 5, 4), (4, 5, 6)])
    return M.objet("gazon", [mat])


def courbe(p, d, L, n, rng, montee=0., tors=.12):
    """Ligne de branche : départ p, direction d ; montee courbe vers le haut (>0) ou la fait ployer (<0)."""
    P, d = [Vector(p)], Vector(d).normalized()
    for i in range(n):
        d = (d + Vector((rng.gauss(0, tors), rng.gauss(0, tors), rng.gauss(0, tors * .7) + montee / n))).normalized()
        P.append(P[-1] + d * L / n)
    return P


def cypres(seed, mats, H=20., r0=.42):
    """Cyprès chauve : pied en contreforts cannelés, fût droit, branches étagées presque horizontales. Rend (objet, poses des pennes, poses de la mousse)."""
    rng, M = random.Random(seed), Maille()
    C, nc, ph = 72, rng.choice((6, 7, 8)), rng.uniform(0, 6)
    Z = np.concatenate([np.linspace(-1.3, 3.2, 30), np.linspace(3.7, H, 24)])
    a = np.linspace(0, 2 * np.pi, C, endpoint=False)
    derive = [rng.uniform(-.35, .35) for _ in range(4)]
    P, R = [], []
    for z in Z:
        f = max(0, z) / H
        r = r0 * (1 - f) ** .75 + .015
        evase = math.exp(-max(0, z + .2) / .95) * r0 * 1.55
        cote = np.abs(np.cos(a * nc / 2 + ph + .25 * np.sin(a * 2 + seed))) ** .8 * 1.25 - .35
        prof = .20 * math.exp(-max(0, z) / 2.6)
        bosse = np.array([noise.noise(Vector((math.cos(x) * 1.4, math.sin(x) * 1.4, z * .5 + seed))) for x in a])
        R.append(r * (1 + prof * cote + .07 * bosse) + evase * (.55 + .75 * cote.clip(-.2)))
        P.append((derive[0] * math.sin(f * 2.2) + derive[1] * f, derive[2] * math.sin(f * 2.6) + derive[3] * f, z))
    M.tube(P, np.array(R), C, 0, .9)
    axe = lambda z: Vector(np.array([np.interp(z, Z, [p[i] for p in P]) for i in range(3)]))
    F, T = [], []
    nb = int(H * 2.5)
    for k in range(nb):
        u = k / (nb - 1)
        z = H * (.36 + .635 * u ** .92)
        az = k * 2.39996 + rng.uniform(-.45, .45)
        manque = noise.noise(Vector((math.cos(az) * 1.3 + seed * 5, math.sin(az) * 1.3, z * .33)))
        if u < .9 and (manque < -.16 or rng.random() < .16):          # trouées
            continue
        L = (3.6 * (1 - u ** 3.2) + 1.5) * (1 + .9 * manque) * rng.uniform(.6, 1.2) * H / 20
        B = courbe(axe(z), (math.cos(az), math.sin(az), .10 + .55 * u + rng.uniform(-.1, .15)), L, 9, rng, .1 - .3 * rng.random(), .17)
        rb = .018 * L + .012
        M.tube(B, [rb * (1 - .88 * i / 9) for i in range(10)], 7, 0, .5)
        for i in range(2, 10):
            f = i / 9
            for sg in (1, -1):
                if rng.random() > .93:
                    continue
                d = (B[i] - B[i - 1]).normalized()
                c = d.cross(Vector((0, 0, 1))).normalized() * sg
                l = (.42 * L * (1 - f) + .38) * rng.uniform(.65, 1.1)
                S = courbe(B[i], d * .75 + c + Vector((0, 0, rng.uniform(-.12, .2))), l, 4, rng, -.22, .09)
                M.tube(S, [.009, .007, .005, .003, .0015], 4, 0, .3)
                np_ = max(4, int(l / .05))
                for j in range(np_):
                    g = (j + .5) / np_ * 3.999
                    q = S[int(g)].lerp(S[int(g) + 1], g % 1)
                    e = (S[int(g) + 1] - S[int(g)]).normalized()
                    c2 = e.cross(Vector((0, 0, 1))).normalized() * (1 if j % 2 else -1)
                    x = (e * rng.uniform(.4, 1.) + c2 * .8 + Vector((0, 0, rng.uniform(-.55, .1)))).normalized()
                    e_ = rng.uniform(.95, 1.6)
                    F.append((q + x * 0, x, Vector((rng.gauss(0, .3), rng.gauss(0, .3), 1)), e_))
        for _ in range(rng.choice((1, 3, 4, 6, 8, 11)) if u < .85 else 0):
            g = rng.uniform(.25, .95) * 8.99
            T.append((B[int(g)].lerp(B[int(g) + 1], g % 1), rng.uniform(.6, 1.7)))
    return M.objet(f"cypres{seed}", mats), F, T


def chene(seed, mats, envergure=10., penche=0.):
    """Chêne de Virginie : tronc court et massif, grosses charpentières qui s'étalent et ploient."""
    rng, M, F, T = random.Random(seed), Maille(), [], []
    a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    Z = np.linspace(-.5, 2.3, 14)
    R = [.62 * (1 + .9 * math.exp(-max(0, z + .3) / .4) * (.6 + .5 * np.cos(a * 5 + seed)) + .12 * np.cos(a * 3 + z)) * (1 + .22 * max(0, z - 1.4)) for z in Z]
    pied = [(0.06 * z, 0, z) for z in Z]
    if penche:                      # tronc couché vers l'eau (+x), qui se redresse
        f = np.linspace(0, 1, 14)
        pied = [(penche * q ** .9, .35 * math.sin(q * 5) * q, -.5 + penche * .82 * q ** 1.25) for q in f]
        R = [R[0] * (1 - q * 3) + r * q * 3 if q < .33 else R[5] * (1.0 - .45 * q) for q, r in zip(f, [R[5]] * 14)]
    haut = Vector(pied[-1])
    M.tube(pied, np.array(R), 40, 0, 1.)

    def pousse(p, d, L, r, niv):
        n = 9 if niv == 0 else 6
        B = courbe(p, d, L, n, rng, (.35, .5, .1, -.1)[niv], (.17, .16, .15, .1)[niv])
        M.tube(B, [r * (1 - .62 * i / n) for i in range(n + 1)], (14, 8, 5, 4)[niv], 0, (1., .7, .5, .3)[niv])
        if niv == 3:
            for i in range(1, n + 1):
                for _ in range(3):
                    x = (B[i] - B[i - 1]).normalized() + Vector((rng.gauss(0, .7), rng.gauss(0, .7), rng.gauss(.15, .4)))
                    F.append((B[i], x, Vector((rng.gauss(0, .4), rng.gauss(0, .4), 1)), rng.uniform(1., 1.7)))
            return
        for i in range(2 if niv == 0 else 1, n + 1):
            for _ in range((2, 2, 2)[niv]):
                if rng.random() < .12:
                    continue
                e = (B[i] - B[i - 1]).normalized()
                q = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(.25, .4)))
                q = (q - e * q.dot(e)).normalized()
                pousse(B[i], e * .55 + q, L * rng.uniform(.34, .56) * (1.1 - .35 * i / n), r * (1 - .62 * i / n) * .5, niv + 1)
            for _ in range((4, 2, 1)[niv]):
                if rng.random() < .8:
                    T.append((B[i].lerp(B[i - 1], rng.random()), rng.uniform(.5, 1.95)))
    for k in range(6):
        az = k * 1.047 + rng.uniform(-.3, .3)
        if penche:
            q = Vector(pied[(13, 13, 12, 10, 8, 13)[k]])
            pousse(q, (math.cos(az) + .5, math.sin(az), rng.uniform(.3, 1.1)), envergure * rng.uniform(.6, .95), .23, 0)
            continue
        pousse(haut + Vector((.3 * math.cos(az), .3 * math.sin(az), -.25)), (math.cos(az), math.sin(az), rng.uniform(.25, .8)), envergure * rng.uniform(.75, 1.05), .34, 0)
    return M.objet(f"chene{seed}", mats), F, T


def genou(mat, rng):
    """Pneumatophore de cyprès : cône noueux au sommet arrondi et luisant."""
    M, h, r = Maille(), rng.uniform(.3, .85), rng.uniform(.07, .13)
    a = np.linspace(0, 2 * np.pi, 16, endpoint=False)
    f = np.array([-.6, -.2, 0, .15, .35, .55, .75, .88, .96, 1.])
    s = np.array([2.1, 1.8, 1.55, 1.25, 1.0, .85, .75, .66, .45, .05])
    k = rng.uniform(0, 6)
    M.tube([(rng.gauss(0, .012), rng.gauss(0, .012), h * x) for x in f], np.array([r * y * (1 + .16 * np.cos(a * 3 + k + x) + .08 * np.cos(a * 5 + k)) for x, y in zip(f, s)]), 16, 0, .5)
    return M.objet("genou", [mat])


def pirogue(mats):
    """Pirogue cajun à fond plat, 4,3 m : bordés, fond, plats-bords, deux bancs, pagaie."""
    M, n = Maille(), 25
    X = np.linspace(-2.15, 2.15, n)
    f = 1 - np.abs(X / 2.15) ** 2.4
    lb, lh, zb = .30 * f ** .8 + .012, .43 * f ** .72 + .016, .10 * np.abs(X / 2.15) ** 2.5
    zh = .34 + .13 * np.abs(X / 2.15) ** 2.2
    for e, sens in ((0., 1), (.022, -1)):
        V = np.concatenate([np.stack([X, sg * (l - e), z + (e if sens < 0 else 0)], 1) for sg, l, z in ((-1, lh, zh), (-1, lb, zb), (1, lb, zb), (1, lh, zh))])
        M.ajoute(V, [q[::sens] for i in range(n - 1) for q in [(k * n + i, k * n + i + 1, (k + 1) * n + i + 1, (k + 1) * n + i) for k in range(3)]], np.stack([V[:, 0], V[:, 1] + V[:, 2]], 1) * .6)
    for sg in (1, -1):
        M.tube([(x, sg * l, z) for x, l, z in zip(X, lh, zh)], [.02] * n, 6, 0, .5)
    for x in (-.95, .75):
        l = float(np.interp(x, X, lh)) - .02
        V = [(x + u, v * l, .27 + w) for u in (-.12, .12) for v in (-1, 1) for w in (0, .025)]
        M.ajoute(V, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3), (0, 2, 6, 4)], [(v[0], v[1]) for v in V])
    M.tube([(-.6, .08, .31), (.1, .12, .33), (.75, .16, .335)], [.014] * 3, 6, 1, .5)
    V = [(.72, .13, .335), (.9, .08, .335), (1.25, .1, .33), (1.27, .26, .33), (.9, .25, .335), (.72, .19, .335)]
    M.ajoute(V + [(x, y, z + .012) for x, y, z in V], [(5, 4, 3, 2, 1, 0), (6, 7, 8, 9, 10, 11)], [(v[0], v[1]) for v in V] * 2, 1)
    return M.objet("pirogue", mats, False)


# ------------------------------------------------------------------ terrain
def berge(x):
    return 17. + 2.2 * math.sin(x * .13 + .6) + 1.1 * math.sin(x * .31 + 2.)


def hauteur(x, y):
    """Sol : pelouse à +0,8 m, talus, chenal de 1,6 m, puis hauts-fonds du marais avec quelques buttes."""
    d = y - berge(x)
    n = noise.fractal(Vector((x * .16, y * .16, 3.)), 1., 2., 5)
    n2 = noise.noise(Vector((x * .09 + 7, y * .09, 9.)))
    if d < 0:
        s = sys.modules["bayou_maison"].plat(x, y)
        if s > 0:
            n = n * (1 - s)
        return .06 + .78 * (1 - math.exp(d / 2.6)) + .10 * n * min(1, -d / 2)
    chenal = -1.6 * (1 - math.exp(-d / 2.2))
    marais = min(1, max(0, (d - 11) / 9))
    return chenal * (1 - marais) + marais * (-.42 + .75 * max(0, n2 + .12) + .12 * n) + .06 * min(1, d)


def terrain(m_sol, m_eau):
    X = np.concatenate([np.linspace(-115, -27, 30), np.linspace(-26, COTE + 54, 330), np.linspace(COTE + 55, COTE + 115, 20)])
    n = len(X)
    V = np.array([(x, y, hauteur(x, y)) for y in X for x in X])
    F = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(n - 1) for i in range(n - 1)]
    for nom, mat in (("sol", m_sol), ("eau", m_eau)):
        W = V.copy()
        if nom == "eau":
            W[:, 2] = 0
        M = Maille()
        M.ajoute(W, F, W[:, :2])
        ob = pose(M.objet(nom, [mat]))
        if nom == "eau":
            ob.data.attributes.new("fond", "FLOAT", "POINT").data.foreach_set("value", np.clip(-V[:, 2], 0, 3).astype(np.float32))
            abri = np.array([min(1, max(0, (y - berge(x) - 8) / 14)) * .9 + (.5 if 0 < y - berge(x) < 1.6 else 0) for x, y, _ in V], np.float32)
            ob.data.attributes.new("abri", "FLOAT", "POINT").data.foreach_set("value", abri)


def modele(nom, dossier=None):
    """Modèle Poly Haven : liste des objets importés, cachés, remis à l'origine."""
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str((dossier or ASSETS / "models") / nom / f"{nom}.gltf"))
    res = []
    for o in set(bpy.data.objects) - avant:
        if o.type == "MESH":
            me = o.data
            me.transform(o.matrix_world)
            B = np.array([v.co for v in me.vertices])
            c = (B.min(0) + B.max(0)) / 2
            me.transform(Matrix.Translation((-c[0], -c[1], -B[:, 2].min())))
            res.append((o.name, me, B.max(0) - B.min(0)))
        bpy.data.objects.remove(o)
    return sorted(res, key=lambda r: r[0])


def copie(me, p, rot=0., ech=1., penche=(0, 0)):
    o = pose(bpy.data.objects.new("c", me))
    o.location, o.rotation_euler, o.scale = p, (penche[0], penche[1], rot), (ech,) * 3
    return o


def compose():
    import bayou_decor as DE
    import bayou_maison as MA
    import bayou_nature as NA
    rng = random.Random(21)
    ec, br = mat_ecorce("ecorce_cypres", "metasequoia_bark", (.62, .55, .48)), mat_ecorce("ecorce_chene", "bark_willow", (.45, .40, .34), 1., False)
    f_cy, f_ch = mat_feuille("f_cypres", (.085, .165, .022), (.17, .24, .04), .5), mat_feuille("f_chene", (.045, .095, .018), (.08, .14, .026), .4, .4)
    f_mo = mat_feuille("f_mousse", (.20, .225, .165), (.29, .30, .22), .55, .9, (.66, .58, .33))
    f_pa, f_ro = mat_feuille("f_palmetto", (.05, .12, .02), (.09, .17, .03), .35, .4), mat_feuille("f_roseau", (.10, .17, .03), (.24, .25, .07), .45)
    m_mas = noeuds("massette")
    m_mas[2].inputs["Base Color"].default_value, m_mas[2].inputs["Roughness"].default_value = (.07, .028, .01, 1), .95
    m_bois, t, b = noeuds("bois_pirogue")
    c, r = scan(t, b, "moss_wood", 1.)
    lie(t, melange(t, .8, c, (.34, .27, .2), "MULTIPLY"), b.inputs["Base Color"]), lie(t, r, b.inputs["Roughness"])
    terrain(mat_sol(), mat_eau())

    penne, ram = penne_cypres([ec, f_cy], rng), rameau_chene([br, f_ch], rng)
    rousse = penne_cypres([ec, mat_feuille("f_cypres_roux", (.36, .13, .025), (.30, .22, .04), .55, .5, (.85, .36, .05))], rng)          # cyprès d'automne
    mousses = [mousse_espagnole([f_mo], rng, l, n) for l, n in ((1.0, 150), (1.8, 210), (2.8, 250))]
    scene = bpy.context.scene.collection

    def espece(gen, feuille, nom):
        """Arbre complet (bois, feuillage, mousse) dans une collection hors scène ; chaque pied n'en est qu'une copie."""
        ob, F, T = gen
        coll = bpy.data.collections.new(nom)
        coll.objects.link(ob)
        avant = set(scene.objects)
        essaim(nom + "_f", feuille, F)
        for k in range(3):
            P = [(q, (math.cos(q[0] * 9), math.sin(q[0] * 9), 0), (0, 0, 1), rng.uniform(.8, 1.2)) for q, l in T if min(2, int(l / .65)) == k]
            if P:
                essaim(f"{nom}_m{k}", mousses[k], P)
        for o in set(scene.objects) - avant:
            scene.objects.unlink(o)
            coll.objects.link(o)
        return coll

    def plante(coll, p, rot, e):
        o = pose(bpy.data.objects.new("arbre", None))
        o.instance_type, o.instance_collection = "COLLECTION", coll
        o.location, o.rotation_euler, o.scale = p, (rng.gauss(0, .02), rng.gauss(0, .02), rot), (e, e, e * rng.uniform(.93, 1.08))

    esp = [espece(cypres(s, [ec], h, r), rousse if s == 2 else penne, f"cypres{s}") for s, h, r in ((1, 21., .46), (2, 17.5, .36), (3, 23., .56), (4, 14.5, .27), (5, 19.5, .5))]
    pieds = [(15.5, 30.5), (43, 29), (33.6, 36.4), (37.6, 30.2), (46.5, 33.2), (41.2, 41.5)]                      # premiers cyprès, de part et d'autre du chenal
    essais = 0
    while len(pieds) < 62 and essais < 9000:
        essais += 1
        x, y = rng.uniform(-18, COTE + 18), rng.uniform(31, COTE + 22)
        chenal = abs(x - (30 + 5 * math.sin(y * .12))) < 3.6                 # passage de la barque
        if not chenal and not NA.degage(x, y) and not (48 < x < 72 and y < 37) and all((x - a) ** 2 + (y - b) ** 2 > 4.3 ** 2 for a, b in pieds):
            pieds.append((x, y))
    genoux = [genou(ec, rng) for _ in range(6)]
    for i, (x, y) in enumerate(pieds):
        plante(esp[i % 5], (x, y, min(0, hauteur(x, y))), rng.uniform(0, 6.283), rng.uniform(.82, 1.12))
        for _ in range(rng.randrange(5, 15)):
            a, d = rng.uniform(0, 6.283), rng.uniform(1.0, 3.4)
            gx, gy = x + d * math.cos(a), y + d * math.sin(a)
            copie(rng.choice(genoux).data, (gx, gy, max(-.35, hauteur(gx, gy)) - .02), a, rng.uniform(.6, 1.35), (rng.gauss(0, .08), rng.gauss(0, .08)))
    for _ in range(420):                                  # lointain : la forêt continue autour du carré
        x, y = rng.uniform(-110, COTE + 110), rng.uniform(34, COTE + 110)
        if not (-19 < x < COTE + 19 and y < COTE + 23) and not (80 < x < 108 and y < 48) and not NA.degage(x, y) and abs(x - (30 + 5 * math.sin(y * .12))) > 3.6:
            plante(esp[rng.randrange(5)], (x, y, -.2), rng.uniform(0, 6.283), rng.uniform(.8, 1.2))
    for k in range(26):                                   # rideau d'arbres bas au bout de la trouée du levant
        u, v = rng.uniform(100, 118), rng.uniform(-14, 14)
        plante(esp[k % 5], (31 + .883 * u + .469 * v, 31 + .469 * u - .883 * v, -.2), rng.uniform(0, 6.283), rng.uniform(.35, .6))
    for _ in range(150):                                  # bois derrière la maison
        x, y = rng.uniform(-60, COTE + 70), rng.uniform(-75, -13)
        if MA.emprise(x, y, 6.5):
            continue
        plante(esp[rng.randrange(5)], (x, y, hauteur(x, y) - .1), rng.uniform(0, 6.283), rng.uniform(.6, 1.))
    ch = [espece(chene(5, [br], 9.), ram, "chene5"), espece(chene(6, [br], 8.), ram, "chene6")]
    cp = espece(chene(9, [br], 6.5, 5.5), ram, "chene9")
    for x, d, r, e in ((22.6, -1.2, 1.45, 1.), (40.6, -1.6, 1.15, 1.15), (-3.5, -1.5, 1.2, 1.1), (80.5, -1.5, 1.4, 1.)):            # chênes penchés sur l'eau
        plante(cp, (x, berge(x) + d, hauteur(x, berge(x) + d) - .1), r, e)
    for i, (x, y, r, e) in enumerate(((-12, 11, 0, 1.), (25, 3, 2, 1.), (74, 4, 1, 1.05), (37.5, -5, 3, 1.1), (-14, 5, 4, 1.), (-40, 8, 3, 1.1), (112, 0, 5, 1.), (22, -13, 2, 1.1), (45, -21, 1, 1.3), (60, -23, 4, 1.4), (70, -14, 2, 1.2), (31, -20, 5, 1.3), (83, -27, 0, 1.4), (52, -30, 3, 1.5), (12, -24, 1, 1.4))):
        plante(ch[i % 2], (x, y, hauteur(x, y) - .1), r, e)

    pal = [palmetto([f_pa, f_pa], rng, n) for n in (8, 11, 14)]
    for _ in range(420):
        x, y = rng.uniform(-12, COTE + 12), rng.uniform(-6, COTE + 10)
        z = hauteur(x, y)
        if z > .1 and (y > 25 or rng.random() < .16 + .5 * (noise.noise(Vector((x * .15, y * .15, 8.))) > .12)) and not (26 < x < 36 and y < 25) and not MA.emprise(x, y, 1.2):
            copie(rng.choice(pal).data, (x, y, z), rng.uniform(0, 6.28), rng.uniform(.8, 1.4))
    ro = [roseaux([f_ro, f_ro, m_mas[0]], rng, n, h, k) for n, h, k in ((34, 1.7, 4), (26, 1.3, 0), (42, 2.0, 7))]
    for _ in range(420):
        x = rng.uniform(-20, COTE + 20)
        y = berge(x) + rng.gauss(.5, .55) if rng.random() < .75 else rng.uniform(27, COTE + 15)
        z = hauteur(x, y)
        touffe = noise.noise(Vector((x * .22, y * .1, 4.)))
        if -.5 < z < .12 and touffe > -.05 and not 26.5 < x < 34 and not 49.5 < x < 56:
            copie(rng.choice(ro).data, (x, y, z), rng.uniform(0, 6.28), rng.uniform(.75, 1.15))

    # objets Poly Haven : herbes, buissons, souches, racines, jetée
    f_he = mat_feuille("f_herbe", (.055, .125, .016), (.115, .185, .03), .45, .45)
    H = [(f"gazon{k}", gazon(f_he, rng, n, h).data, (1, 1, 1)) for k, (n, h) in enumerate(((150, .13), (140, .19), (120, .28)))] + [x for x in modele("grass_medium_02") if x[2][0] > .2]
    poses, tailles = {}, [max(t[0], t[1]) for _, _, t in H]
    grands = [k for k in range(len(H)) if tailles[k] > .12] or list(range(len(H)))
    for _ in range(92000):
        x, y = rng.uniform(-24, COTE + 52), rng.uniform(-14, 21)
        if y > berge(x) or abs(noise.noise(Vector((x * .3, y * .3, 1.)))) < .035 or MA.emprise(x, y, -.1):          # quelques passages usés
            continue
        z = hauteur(x, y)
        if z > .09:
            sauvage = noise.noise(Vector((x * .12, y * .12, 5.))) + (.45 if y > berge(x) - 1.4 else 0)      # plus haute au bord de l'eau et par nappes
            k = rng.choices(grands, [3 if sauvage < .1 else .6, 2, 1.6 if sauvage > .05 else .15] + [.05 + .25 * max(0, sauvage)] * (len(grands) - 3))[0]
            haut = .75 + 1.1 * max(0, noise.noise(Vector((x * .12, y * .12, 5.))) + .25)
            poses.setdefault(k, []).append(((x, y, z - .015), (math.cos(x * 9), math.sin(x * 9), 0), (rng.gauss(0, .12), rng.gauss(0, .12), 1), haut * rng.uniform(.8, 1.3)))
    print("[bayou] herbe :", {H[k][0]: len(P) for k, P in poses.items()}, flush=True)
    for k, P in poses.items():
        essaim(f"herbe{k}", bpy.data.objects.new(f"h{k}", H[k][1]), P)
    for nom, nb, zone, e0, e1 in (("shrub_02", 16, "terre", .7, 1.2), ("shrub_sorrel_01", 60, "terre", .8, 1.4), ("nettle_plant", 34, "terre", .8, 1.2), ("celandine_01", 70, "terre", .9, 1.5),
                                  ("dead_tree_trunk", 3, "marais", .8, 1.1), ("dead_tree_trunk_02", 4, "marais", .8, 1.2), ("tree_stump_01", 4, "marais", .8, 1.3),
                                  ("dry_branches_medium_01", 14, "marais", .8, 1.3), ("root_cluster_01", 7, "bord", .25, .4), ("root_cluster_02", 7, "bord", .25, .4), ("moss_01", 60, "butte", 1., 2.)):
        V = modele(nom)
        print("[bayou]", nom, [[round(float(q), 2) for q in v[2]] for v in V], flush=True)
        for _ in range(nb):
            for _ in range(60):
                x = rng.uniform(-8, COTE + 8)
                y = {"terre": rng.uniform(-6, 17), "bord": berge(x) + rng.uniform(-.7, .3), "marais": rng.uniform(26, COTE), "butte": rng.uniform(0, COTE)}[zone]
                z = hauteur(x, y)
                if not 26 < x < 35 and not MA.emprise(x, y, 1.) and not (zone == "marais" and 48 < x < 72 and y < 36) and (zone in ("marais", "bord") or z > .1):
                    break
            copie(rng.choice(V)[1], (x, y, max(z, -.3) - .03), rng.uniform(0, 6.28), rng.uniform(e0, e1))
    t0 = time.time()
    for i, S in enumerate(MA.MAISONS):
        MA.maison(S, random.Random(5 + i)), DE.decore(S, random.Random(30 + i))
    MA.amenage(random.Random(6), f_he), MA.abords(random.Random(8)), MA.animaux(random.Random(7))
    NA.vegetation(espece, plante, random.Random(9), ec, br, pieds, f_ro, ro, pal), NA.faune(random.Random(10), pieds), NA.faune2(random.Random(11), pieds), NA.lanternes(random.Random(12))
    print("[bayou] maison, jardin, animaux :", round(time.time() - t0, 1), "s", flush=True)
    return modele("modular_wooden_pier"), pirogue([m_bois, m_bois])


# ------------------------------------------------------------------ heures, vues
HEURES = {      # soleil : hauteur, cap (degrés), force, couleur ; ciel ; brume (densité, épaisseur) ; exposition
    "aube": dict(h=8, cap=62, f=9., c=(1., .62, .30), ciel=.55, brume=.013, ep=2.4, expo=1.1, int=.25, teinte=(1., .72, .50)),
    "matin": dict(teinte=(1., .90, .80), h=17, cap=60, f=8.5, c=(1., .66, .36), ciel=.8, brume=.006, ep=1.6, expo=1.),
    "midi": dict(h=58, cap=20, f=4.6, c=(1., .95, .87), ciel=.9, brume=.0012, ep=8., expo=.1),
    "soir": dict(teinte=(1., .80, .68), h=9, cap=128, f=4., c=(1., .56, .27), ciel=.5, brume=.006, ep=3.5, expo=1.2, int=.5),
    "nuit": dict(h=17, cap=66, f=.30, c=(.62, .76, 1.), ciel=.02, brume=.010, ep=2., expo=3., int=1.)}
INTERIEURS = {      # maison, position et cible dans son repère (z depuis le plancher), étage, focale
    "salon": (0, (5.3, 3.3, 1.55), (1.7, 8.0, 1.15), 1, 18), "chambre": (0, (-5.25, 3.2, 1.6), (-2.7, 8.6, 1.0), 1, 18), "cuisine": (0, (-5.3, 3.2, 1.6), (-1.9, 8.8, 1.05), 0, 18),
    "musique": (0, (5.3, 3.2, 1.6), (2.5, 9.4, 1.2), 0, 18), "salon2": (1, (4.0, 2.7, 1.55), (1.6, 7.0, 1.15), 1, 18), "couloir3": (2, (.6, 2.9, 1.6), (-.05, 9.4, 1.35), 1, 20)}
VUES = {"cerfs": ((46.6, 15.2, 1.75), (41.4, 10.4, 1.35), 30), "ragondins": ((16.35, 20.75, .50), (17.28, 18.2, .22), 34), "ponton": ((26.6, 22.6, 1.5), (31.6, 18.2, .75), 26), "ratons": ((30.15, 19.40, 1.10), (30.6, 17.1, .70), 34), "blanche": ((104, 33.5, 1.3), (93.5, 4, 4.2), 30), "piles": ((11.5, 30.5, 2.6), (6.6, 2, 4.1), 27), "brume": ((31, 31, .9), (48, 40, 2.5), 26), "faune": ((14.6, 26.4, .8), (18.4, 17.4, .85), 28), "macro": ((26.72, 18.22, .24), (26.12, 17.36, .07), 40), "maison": ((59.5, 32.5, 1.0), (52.6, 6, 3.7), 30), "galerie": ((46.2, 14.8, 2.6), (54, 6.2, 3.3), 24), "rive": ((63, 25.5, .9), (45, 17, 1.6), 30), "berge": ((25.5, 9.5, 2.45), (32.5, 34, 2.6), 24), "marais": ((29.5, 28.5, .95), (32.5, 46, 2.8), 22), "haut": ((-6, -14, 21), (32, 32, 3), 24), "sol": ((20, 6.5, 2.1), (27, 14, .5), 24), "cypres": ((9.5, 21.5, 1.4), (15.8, 31, 2.6), 26)}


def lumiere(heure):
    h, sc = HEURES[heure], bpy.context.scene
    w = bpy.data.worlds.new("ciel")
    sc.world, w.use_nodes = w, True
    t = w.node_tree
    s = t.nodes.new("ShaderNodeTexSky")
    s.sky_type = "MULTIPLE_SCATTERING"
    s.sun_disc = False
    s.sun_elevation, s.sun_rotation = math.radians(h["h"]), math.radians(h["cap"])
    f = t.nodes["Background"]
    lie(t, melange(t, 1., s.outputs[0], h.get("teinte", (1., 1., 1.)), "MULTIPLY"), f.inputs["Color"])
    f.inputs["Strength"].default_value = h["ciel"] * .22
    if heure == "nuit":                    # ciel de lune : bleu profond, à peine plus clair à l'horizon
        t.links.remove(f.inputs["Color"].links[0])
        f.inputs["Strength"].default_value = .06
        co, vo, se = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeTexVoronoi"), t.nodes.new("ShaderNodeSeparateColor")
        vo.inputs["Scale"].default_value = 130.
        lie(t, co.outputs["Generated"], vo.inputs["Vector"]), lie(t, vo.outputs["Color"], se.inputs[0])
        etoile = calc(t, "MULTIPLY", rampe(t, vo.outputs["Distance"], .11, .02), calc(t, "MULTIPLY", calc(t, "POWER", se.outputs[0], 9.), 60.))
        x = t.nodes.new("ShaderNodeSeparateXYZ")
        lie(t, co.outputs["Generated"], x.inputs[0])
        fond = melange(t, rampe(t, x.outputs[2], .0, .55), (.16, .24, .40), (.045, .085, .20))
        lie(t, melange(t, 1., fond, melange(t, etoile, (0., 0., 0.), (1., .95, .85)), "ADD"), f.inputs["Color"])
        a, e = math.radians(h["cap"]), math.radians(h["h"])                  # lune gibbeuse, un peu plus grosse que nature
        M = Maille()
        n, k = 48, 24
        M.ajoute([(8 * math.cos(v) * math.cos(u), 8 * math.cos(v) * math.sin(u), 8 * math.sin(v)) for v in np.linspace(-1.5707, 1.5707, k) for u in np.linspace(0, 6.2832, n, endpoint=False)], [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(k - 1) for i in range(n)])
        m, t2, b = noeuds("lune")
        em, ob_ = t2.nodes.new("ShaderNodeEmission"), t2.nodes.new("ShaderNodeTexCoord")
        lie(t2, melange(t2, rampe(t2, bruit(t2, .16, 7., ob_.outputs["Object"]), .42, .62), (.95, .92, .82), (.42, .43, .44)), em.inputs["Color"])
        em.inputs["Strength"].default_value = 1.1
        lie(t2, em.outputs[0], t2.nodes["Material Output"].inputs["Surface"])
        l = pose(M.objet("soleil_lune", [m]))
        l.location = Vector((40, 30, 0)) + 900 * Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    L = bpy.data.lights.new("soleil", "SUN")
    L.energy, L.color, L.angle = h["f"], h["c"], math.radians(.6)
    o = pose(bpy.data.objects.new("soleil", L))
    a, e = math.radians(h["cap"]), math.radians(h["h"])
    o.rotation_euler = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))).to_track_quat("Z", "Y").to_euler()
    M = Maille()
    x0, x1, z0, z1 = -115, COTE + 115, .01, 14
    M.ajoute([(x, y, z) for z in (z0, z1) for x, y in ((x0, x0), (x1, x0), (x1, x1), (x0, x1))], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    m = bpy.data.materials.new("brume")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.remove(t.nodes["Principled BSDF"])
    v = t.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value, v.inputs["Anisotropy"].default_value = (.95, .97, 1, 1), .55
    z = position(t, 2)
    lie(t, calc(t, "MULTIPLY", calc(t, "MULTIPLY", calc(t, "EXPONENT", calc(t, "DIVIDE", z, -h["ep"])), h["brume"]), calc(t, "MULTIPLY", rampe(t, bruit(t, .13, 3.), .3, .75), 2.)), v.inputs["Density"])
    lie(t, v.outputs[0], t.nodes["Material Output"].inputs["Volume"])
    pose(M.objet("brume", [m], False)).visible_shadow = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = h["expo"]


def assemble():
    jetee, pir = compose()
    print("[bayou] jetée :", [(n, [round(float(x), 2) for x in t]) for n, _, t in jetee], flush=True)
    # jetée : quatre travées à la suite, tablier à 0,55 m au-dessus de l'eau (cote où se trouve le plus de surface horizontale)
    T = [r for r in jetee if "section_0" in r[0] and r[2][2] < 5]
    y = berge(30.5) - 2.2
    for k, (nom, me, t) in enumerate(T):
        z, h = {}, 0.
        for f in me.polygons:
            if f.normal.z > .9:
                z[round(f.center.z, 1)] = z.get(round(f.center.z, 1), 0) + f.area
        h = max(z, key=z.get)
        copie(me, (30.5, y + 1.26, .55 - h), math.pi / 2)
        print("[bayou]", nom, "tablier", h, flush=True)
        y += 2.49
    p = pose(pir)
    p.location, p.rotation_euler = (39.6, 33.9, -.09), (0, .012, -.35)


BESTIAIRE = [      # planches : (nom du maillage dans la scène, étiquette)
    [("oiseau", "grande aigrette"), ("oiseau.002", "grand héron"), ("oiseau.003", "ibis blanc"), ("oiseau.005", "spatule rosée"), ("oiseau.008", "héron vert"), ("anhinga", "anhinga"), ("pelican", "pélican brun"), ("canard", "canard branchu"), ("canard.001", "colvert"),
     ("cormoran", "cormoran"), ("gallinule", "gallinule"), ("becassine", "bécassine"), ("dindon_sauvage", "dindon sauvage"), ("urubu", "urubu"), ("chouette_rayee", "chouette rayée"), ("grand_pic", "grand pic"), ("martin_pecheur", "martin-pêcheur"), ("cardinal", "cardinal rouge"),
     ("geai_bleu", "geai bleu"), ("carouge", "carouge"), ("paruline_orangee", "paruline orangée"), ("moqueur", "moqueur"), ("mesange", "mésange"), ("tourterelle", "tourterelle"), ("hirondelle", "colibri"), ("hirondelle.001", "hirondelle"), ("balbuzard", "balbuzard")],
    [("raton_laveur", "raton laveur"), ("ragondin", "ragondin"), ("opossum", "opossum"), ("tatou", "tatou"), ("biche", "cerf de Virginie"), ("faon", "faon"), ("lapin_des_marais", "lapin des marais"), ("ecureuil", "écureuil"), ("loutre", "loutre"), ("ours_noir", "ours noir"), ("lynx_roux", "lynx roux"),
     ("renard_gris", "renard gris"), ("coyote", "coyote"), ("vison", "vison"), ("mouffette", "mouffette"), ("sanglier", "sanglier"), ("chat", "chat"), ("chien_catahoula", "chien catahoula"), ("chauve", "chauve-souris"), ("alligator", "alligator"), ("tortue", "tortue"), ("serpent", "mocassin d'eau"),
     ("serpent.001", "couleuvre"), ("anole", "anole vert"), ("salamandre", "salamandre"), ("poisson", "lépisosté"), ("poisson_rond.001", "poisson-chat")],
    [("libellule", "libellule"), ("libellule.003", "demoiselle"), ("papillon", "monarque"), ("papillon.001", "papillon tigré"), ("papillon.004", "papillon lune"), ("criquet", "criquet lubber"), ("cigale", "cigale"), ("abeille", "abeille"), ("moustique", "moustique"), ("gerris", "gerris"),
     ("mante", "mante"), ("phasme", "phasme"), ("sauterelle", "sauterelle"), ("millepattes", "mille-pattes"), ("chenille", "chenille"), ("fourmi", "fourmi de feu"), ("guepe", "guêpe"), ("ephemere", "éphémère"), ("coleo", "coccinelle"), ("coleo.001", "dynaste"), ("coleo.002", "gyrin"),
     ("araignee", "néphile dorée"), ("escargot", "ampullaire"), ("ecrevisse", "écrevisse"), ("crabe", "crabe bleu"), ("grenouille", "rainette verte"), ("grenouille.001", "ouaouaron")]]


def bestiaire(cam, k):
    """Planche k : chaque bête seule, ramenée à la même taille, avec son nom. Rend les objets ajoutés et ceux qu'elle a cachés."""
    caches = [o for o in bpy.data.objects if not o.hide_render]
    for o in caches:
        o.hide_render = True
    m, t, b = noeuds("fond_planche")
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (.10, .115, .08, 1), .95
    enc = noeuds("encre")
    enc[2].inputs["Base Color"].default_value = (.9, .88, .8, 1)
    M, neufs, dz = Maille(), [], 500.
    M.ajoute([(-30, -30, dz), (30, -30, dz), (30, 30, dz), (-30, 30, dz)], [(0, 1, 2, 3)])
    neufs.append(pose(M.objet("fond", [m])))
    for i, (n, etiq) in enumerate(BESTIAIRE[k]):
        x, y = (i % 9 - 4) * 1.32, ((len(BESTIAIRE[k]) - 1) // 9 / 2 - i // 9) * 2.75
        me = bpy.data.meshes.get(n)
        if me is None:
            print("[bayou] bestiaire, absent :", n, flush=True)
        else:
            V = np.empty(len(me.vertices) * 3)
            me.vertices.foreach_get("co", V)
            V = V.reshape(-1, 3)
            a, z = V.min(0), V.max(0)
            e = 1.42 / max(np.linalg.norm((z - a)[:2]), (z - a)[2] * 1.05)
            c = (a + z) / 2
            o = pose(bpy.data.objects.new("b", me))
            r = -.75 if n != "araignee" else 0.
            o.rotation_euler, o.scale = (0, 0, r), (e,) * 3
            o.location = (x - e * (c[0] * math.cos(r) - c[1] * math.sin(r)), y - e * (c[0] * math.sin(r) + c[1] * math.cos(r)), dz - a[2] * e + .002)
            neufs.append(o)
        cu = bpy.data.curves.new("t", "FONT")
        cu.body, cu.size, cu.align_x = etiq, .15, "CENTER"
        cu.materials.append(enc[0])
        t_ = pose(bpy.data.objects.new("t", cu))
        t_.location, t_.rotation_euler = (x, y - .92, dz + .02), (math.radians(48), 0, 0)
        neufs.append(t_)
    for p, e, c, ta in (((-6, -9, dz + 9), 2600, (1., .93, .82), 2.), ((8, -4, dz + 7), 500, (.75, .85, 1.), 5.)):
        L = bpy.data.lights.new("l", "AREA")
        L.energy, L.color, L.size = e, c, ta
        o = pose(bpy.data.objects.new("l", L))
        o.location = p
        o.rotation_euler = (Vector((0, 0, dz)) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
        neufs.append(o)
    cam.location, cam.data.type, cam.data.ortho_scale = (0, -14.9, dz + 13.3), 'ORTHO', 12.3
    cam.rotation_euler = (Vector((0, -.05, dz + .3)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value *= .22
    bpy.context.scene.view_settings.exposure = .2
    return neufs, caches


def trouees():
    """Coulées des bêtes : pas de roseaux ni d'iris devant les ragondins, qu'on voie la berge depuis l'eau."""
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o.data.name.split(".")[0] in ("roseaux", "iris", "palmetto"):
            x, y = o.matrix_world.translation[:2] if o.parent else o.location[:2]
            if any((x - a) ** 2 + (y - b) ** 2 < d * d for a, b, d in ((17.2, 19.0, 1.2), (16.8, 19.9, 1.))):
                bpy.data.objects.remove(o)


def mesure_lumiere(sc, cible=.30, plus=2.6):
    """Comme un appareil photo (ou Unreal) : une vignette, puis la pose augmentée si la vue est à l'ombre, sans brûler les clairs."""
    import tempfile
    r_, ech, f = sc.render, sc.cycles.samples, str(Path(tempfile.gettempdir()) / "bayou_vignette.png")
    t = r_.resolution_x, r_.resolution_y
    r_.resolution_x, r_.resolution_y, sc.cycles.samples, r_.filepath = 160, 90, 8, f
    base = sc.view_settings.exposure
    for _ in range(3):
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(f, check_existing=False)
        a = np.array(im.pixels[:]).reshape(-1, im.channels)[:, :3] @ np.array([.21, .72, .07])
        bpy.data.images.remove(im)
        manque = min(cible - float(a.mean()), (.93 - float(np.percentile(a, 97))) * 1.2)
        if manque < .02:
            break
        sc.view_settings.exposure = min(base + plus, sc.view_settings.exposure + manque * 6)
    r_.resolution_x, r_.resolution_y, sc.cycles.samples = *t, ech
    print("[bayou] pose :", round(sc.view_settings.exposure - base, 2), "de plus", flush=True)


def main():
    arg = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    lit = lambda n, d: arg[arg.index(n) + 1] if n in arg else d
    vues, heures = lit("--vue", "berge").split(","), lit("--heure", "aube").split(",")
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import bayou_maison as MA
    scene = lit("--scene", "")                 # scène assemblée, gardée d'un essai à l'autre (à effacer après un changement de géométrie)
    if scene and Path(scene).exists():
        bpy.ops.wm.open_mainfile(filepath=scene)
    else:
        t0 = time.time()
        assemble()
        print("[bayou] assemblage :", round(time.time() - t0), "s", flush=True)
        if scene:
            bpy.ops.wm.save_as_mainfile(filepath=scene)
    trouees()
    if "--vue" not in arg:
        return
    for n, (i, a, b, e, f) in INTERIEURS.items():
        MA.regle(MA.MAISONS[i])
        z = MA.Z1 + .06 if e else .11
        VUES[n] = (MA.vers_monde((a[0], a[1], a[2] + z)), MA.vers_monde((b[0], b[1], b[2] + z)), f)
    sc = bpy.context.scene
    sc.render.engine, sc.cycles.device = "CYCLES", "CPU"
    if "--carte" in arg:                       # carte graphique, seulement si Unreal ne s'en sert pas
        pr = bpy.context.preferences.addons["cycles"].preferences
        pr.compute_device_type = "OPTIX"
        pr.get_devices()
        for d in pr.devices:
            d.use = d.type == "OPTIX"
        sc.cycles.device = "GPU"
    sc.render.threads_mode, sc.render.threads = "FIXED", 10
    sc.render.use_persistent_data = True
    sc.cycles.samples, sc.cycles.use_denoising = int(lit("--ech", "48")), True
    sc.cycles.max_bounces, sc.cycles.transparent_max_bounces, sc.cycles.volume_bounces = 6, 12, 1
    sc.cycles.sample_clamp_indirect = 6.
    sc.render.resolution_x = int(lit("--taille", "960"))
    sc.render.resolution_y = sc.render.resolution_x * 9 // 16
    SORTIE.mkdir(parents=True, exist_ok=True)
    cam = pose(bpy.data.objects.new("cam", bpy.data.cameras.new("cam")))
    sc.camera = cam
    for h in heures:
        for n in [o for o in bpy.data.objects if o.name.startswith(("soleil", "brume"))]:
            bpy.data.objects.remove(n)
        lumiere(h)
        MA.eclaire(HEURES[h].get("int", 0))
        for v in vues:
            if v.startswith("bestiaire"):
                cam.data.clip_start, cam.data.clip_end, cam.data.dof.use_dof = .02, 3000, False
                neufs, caches = bestiaire(cam, int(v[-1]) - 1)
                sc.render.filepath = str(SORTIE / f"{v}.png")
                bpy.ops.render.render(write_still=True)
                print("[bayou] écrit", sc.render.filepath, flush=True)
                for o in neufs:
                    bpy.data.objects.remove(o)
                for o in caches:
                    o.hide_render = False
                continue
            a, b, f = VUES[v]
            cam.data.type = "PERSP"
            cam.location, cam.data.lens = a, f
            cam.data.clip_start, cam.data.clip_end = {"galerie": 4.5, "cerfs": 3.8}.get(v, .02), 3000          # mousse trop près de l'objectif
            sc.view_settings.exposure = 1.7 if v in INTERIEURS else HEURES[h]["expo"]
            cam.data.dof.use_dof, cam.data.dof.focus_distance, cam.data.dof.aperture_fstop = v == "macro", (Vector(b) - Vector(a)).length, 5.6
            cam.rotation_euler = (Vector(b) - Vector(a)).to_track_quat("-Z", "Y").to_euler()
            if h == "matin" and v not in INTERIEURS:
                mesure_lumiere(sc)
            sc.render.filepath = str(SORTIE / f"{v}_{h}.png")
            bpy.ops.render.render(write_still=True)
            print("[bayou] écrit", sc.render.filepath, flush=True)


if __name__ == "__main__":
    main()
