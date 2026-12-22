"""Poses des musiciens de rue : mains posées sur les instruments de `instruments.py` par cinématique inverse, position par position (notes, frappes, coulisse).

blender -b --factory-startup -P tools/pose_musiciens.py -- [poses séparées par des virgules, défaut : toutes] [--ecrit] [--images DOSSIER] [--corps Male_Adult_11:1] [--sangles]
  --ecrit    met à jour `unreal/VieuxCarre/Data/musiciens.json`, lu par `foule.py` (animations, objets portés, distribution) ; ne touche que les poses demandées
  --images   planche de contrôle par pose : <dossier>/<pose>.png (quatre vues de la première position, deux de la suivante)
  --sangles  recalcule d'abord `tools/sangles.json` : tracés plaqués sur tous les corps qui portent l'instrument
Le squelette au repos est le même pour tous les hommes, et le même pour toutes les femmes : une pose par sexe suffit. Le buste est celui de `idle_neutral_01` à t = 0, figé
dans l'animation : l'instrument est rigide, la bouche et les mains ne doivent pas glisser dessus. Les rotations sont écrites dans le repère du personnage d'Unreal.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path += [str(ROOT / "blender"), str(ROOT), str(ROOT / "tools")]

import bpy  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import instruments as I  # noqa: E402

PASS = ROOT / "out" / "vieux_carre" / "passants"
DATA = ROOT / "unreal" / "VieuxCarre" / "Data" / "musiciens.json"
V = Vector

CORPS = I.CORPS
# objets portés : instrument -> (os, pose) ; le premier objet de la pose est l'instrument, les autres suivent les mains
OBJETS = {
    "joue_trompette": {"trompette": "Bip01-Spine2"}, "joue_trombone": {"trombone": "Bip01-Spine2", "trombone_coulisse": "Bip01-R-Hand"}, "joue_saxophone": {"saxophone": "Bip01-Spine2"},
    "joue_souba": {"soubassophone": "Bip01-Spine2"}, "joue_tambour": {"tambour": "Bip01-Spine2", "baguette_d": "Bip01-R-Hand", "baguette_g": "Bip01-L-Hand"},
    "joue_grosse_caisse": {"grosse_caisse": "Bip01-Spine2", "mailloche": "Bip01-R-Hand", "tige": "Bip01-L-Hand"}, "joue_guitare": {"guitare": "Bip01-Spine2"},
    "chante": {"micro": "Bip01-R-Hand"}, "chante_f": {"micro_f": "Bip01-R-Hand"},
}
DECALE = {"micro_f": (.0, .03, -.062)}                            # lèvres des femmes par rapport à celles des hommes (tête 6 cm plus bas)


# ------------------------------------------------------------------ corps
class Corps:
    def __init__(self, nom, var):
        self.sexe = "F" if "Female" in nom else "M"
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(PASS / f"Personnages/{nom}/SK_{nom}_v{var}.fbx"))
        self.arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
        avant = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(PASS / f"Animations/{self.sexe}/idle_neutral_01.fbx"))
        neufs = [o for o in bpy.data.objects if o not in avant]
        a2 = next(o for o in neufs if o.type == "ARMATURE")
        bpy.context.scene.frame_set(int(a2.animation_data.action.frame_range[0]))
        bpy.context.view_layer.update()
        T = {b.name: b.matrix.copy() for b in a2.pose.bones}
        for b in self.arm.pose.bones:
            b.rotation_mode = "QUATERNION"

        def descend(b):
            """Rotations du clip, longueurs du personnage (comme dans Unreal)."""
            if b.name in T and "Bip01" in b.name:
                rl = (b.parent.bone.matrix_local.inverted() @ b.bone.matrix_local) if b.parent else b.bone.matrix_local
                base = (rl.inverted() @ b.parent.matrix.inverted() @ T[b.name]) if b.parent else rl.inverted() @ T[b.name]
                b.matrix_basis = base if b.name == "Bip01 Pelvis" else base.to_quaternion().to_matrix().to_4x4()
                bpy.context.view_layer.update()
            for c in b.children:
                descend(c)
        for b in self.arm.pose.bones:
            if not b.parent:
                descend(b)
        for o in neufs:
            bpy.data.objects.remove(o)
        self.W = self.arm.matrix_world.copy()
        self.repos = {b.name: b.matrix_basis.copy() for b in self.arm.pose.bones}
        self.mods, self.pouces = [], {}

    def remet(self):
        for b in self.arm.pose.bones:
            b.matrix_basis = self.repos[b.name]
        bpy.context.view_layer.update()
        self.mods = []

    def P(self, n):
        return self.W @ self.arm.pose.bones["Bip01 " + n].head

    def os(self, n):
        return self.W @ self.arm.pose.bones["Bip01 " + n].matrix

    def tourne(self, n, q):
        """Rotation q (monde) autour de la tête de l'os ; notée dans le repère d'Unreal (y retourné)."""
        b = self.arm.pose.bones["Bip01 " + n]
        m = self.W @ b.matrix
        p = m.translation.copy()
        b.matrix = self.W.inverted() @ (Matrix.Translation(p) @ q.to_matrix().to_4x4() @ Matrix.Translation(-p) @ m)
        bpy.context.view_layer.update()
        ax, an = q.to_axis_angle()
        self.mods.append({"os": "Bip01-" + n.replace(" ", "-"), "axe": [round(-ax.x, 4), round(ax.y, 4), round(-ax.z, 4)], "deg": round(math.degrees(an), 2)})

    def ik(self, c, cible, coude):
        s, e, w = (self.P(f"{c} {x}") for x in ("UpperArm", "Forearm", "Hand"))
        a, b = (e - s).length, (w - e).length
        d = cible - s
        D = min(d.length, a + b - .002)
        u = d.normalized()
        x = (a * a - b * b + D * D) / (2 * D)
        h = math.sqrt(max(a * a - x * x, 0))
        v = coude - s
        v = (v - u * v.dot(u)).normalized()
        self.tourne(c + " UpperArm", (e - s).rotation_difference(u * x + v * h))
        self.tourne(c + " Forearm", (self.P(c + " Hand") - self.P(c + " Forearm")).rotation_difference(cible - self.P(c + " Forearm")))
        return (self.P(c + " Hand") - cible).length

    def base_main(self, c):
        """Colonnes : direction des doigts, côté de l'index, normale sortant de la paume."""
        s = 1 if c == "L" else -1
        f = (self.P(c + " Finger2") - self.P(c + " Hand")).normalized()
        t = (self.P(c + " Finger1") - self.P(c + " Finger4")).normalized()
        n = (f.cross(t) * s).normalized()
        return Matrix((f, (n.cross(f) * s).normalized(), n)).transposed()

    def main(self, c, poignet, coude, doigts, paume, plis, pouce=(0, 0, 0), T=None):
        """Pose une main : poignet, coude (de quel côté il part), direction des doigts, normale de la paume ; `plis` : trois angles par doigt (ou un triplet pour tous) ; `T` : déplacement
        rigide du monde appliqué à la main entière (l'objet tenu la suit)."""
        T = T or Matrix()
        R = T.to_3x3()
        r = self.ik(c, T @ V(poignet), V(coude))
        s = 1 if c == "L" else -1
        f = (R @ V(doigts)).normalized()
        n = R @ V(paume)
        n = (n - f * n.dot(f)).normalized()
        C = Matrix((f, (n.cross(f) * s).normalized(), n)).transposed()
        self.tourne(c + " Hand", (C @ self.base_main(c).transposed()).to_quaternion())
        if not isinstance(plis[0], (tuple, list)):
            plis = [plis] * 4
        for k, angles in enumerate(plis, 1):
            for j, a in zip(("", "1", "2"), angles):
                B = self.base_main(c)
                self.tourne(f"{c} Finger{k}{j}", Quaternion(B.col[0].cross(B.col[2]), math.radians(a)))
        for j, a in zip(("", "1", "2"), pouce):                  # le pouce se referme vers l'auriculaire, dans le plan de la paume
            if a:
                B = self.base_main(c)
                self.tourne(f"{c} Finger0{j}", Quaternion(B.col[2] * s, math.radians(a)))
        return r


    def baguette(self, c, prise, bout, paume, coude, bouge=lambda w: Matrix(), plis=(62, 62, 35)):
        """Main refermée sur une baguette qui va de `prise` (pincée entre le pouce et l'index) à `bout` : elle traverse la paume en biais et ressort sous le talon de la main, du côté de
        l'auriculaire (elle ne croise donc pas l'avant-bras). `bouge(poignet)` : déplacement du monde de cette position (la baguette suit la main)."""
        s = 1 if c == "L" else -1
        A, d = V(prise), (V(bout) - V(prise)).normalized()
        n = V(paume)
        n = (n - d * n.dot(d)).normalized()
        f = (Quaternion(n, math.radians(BIAIS) * -s) @ d).normalized()              # doigts : la baguette part vers le pouce
        t = n.cross(f) * s
        if d.dot(t) < 0:
            f = (Quaternion(n, math.radians(BIAIS) * s) @ d).normalized()
            t = n.cross(f) * s
        w = A - f * .088 - t * .028 - n * .027
        T = bouge(w)
        res = self.main(c, tuple(w), coude, tuple(f), tuple(n), plis, T=T)
        R = T.to_3x3()
        # pouce : sa pulpe se pose sur la baguette, du côté opposé à l'index
        e = (t * .8 + n * .45)
        e = (e - d * e.dot(d)).normalized()
        self.pose_pouce(c, T @ (A + d * .012 + e * .017))
        return res

    def pose_pouce(self, c, Q):
        """Plie le pouce pour amener sa pulpe en Q (monde)."""
        pulpe = lambda: self.P(c + " Finger02") + (self.P(c + " Finger02") - self.P(c + " Finger01")).normalized() * .024
        for _ in range(3):
            for j, part in (("2", .5), ("1", .7), ("", 1.)):
                o = self.P(f"{c} Finger0{j}")
                q = (pulpe() - o).rotation_difference(Q - o)
                self.tourne(f"{c} Finger0{j}", Quaternion().slerp(q, part))
        self.pouces[c] = (pulpe() - Q).length


BIAIS = 31.                                                       # angle entre la baguette et l'axe de la main


def autour(p, axe, deg, dz=0.):
    """Rotation de `deg` autour de l'axe `axe` passant par p, puis montée de dz."""
    return Matrix.Translation(V(p) + V((0, 0, dz))) @ Matrix.Rotation(math.radians(deg), 4, V(axe)) @ Matrix.Translation(-V(p))


def appuis(base, combi, creux):
    """Plis des quatre doigts, les doigts de `combi` (0 à 3) enfoncés de `creux` degrés."""
    return [(a + (creux if k in combi else 0), b, c) for k, (a, b, c) in enumerate(base)]


# ------------------------------------------------------------------ réglages : pose -> (positions, ordre, tours par clip, part de transition)
# Le clip de base dure 11,67 s : 24 temps à 123 à la minute, les mêmes pour toute la fanfare (48 positions par clip : des croches ; 96 : des doubles croches).
def r_trompette(c, k):
    c.main("L", (.085, -.292, 1.478), (.5, .0, 1.1), (-.35, -.55, .75), (-.95, -.15, -.3), (38, 55, 35), (15, 15, 10))
    return c.main("R", (-.118, -.285, 1.625), (-.6, .0, 1.2), (.78, -.55, .12), (.25, .1, -1), appuis([(16, 34, 22)] * 3 + [(20, 40, 30)], ((), (0, 1), (0,), (1,), (0, 2), (0, 1, 2))[k], 9))


def r_trombone(c, k):
    d = V(tuple(I.A_TROMBONE.d)) * (0., .06, .115, .17)[k]
    c.main("L", (.118, -.2, 1.468), (.5, .1, 1.1), (-.55, -.55, .6), (-.8, .25, -.45), (45, 55, 30), (20, 20, 10))
    return c.main("R", (-.055, -.262, 1.49), (-.5, .05, 1.1), (.5, -.75, .35), (.75, .55, -.1), (45, 55, 35), (20, 20, 10), Matrix.Translation(d))


def r_saxophone(c, k):
    haut, bas = (((), ()), ((0, 1), ()), ((0, 1, 2), (0,)), ((0, 1, 2), (0, 1, 2)), ((0,), ()), ((0, 1, 2), (0, 1)))[k]
    c.main("L", (.052, -.335, 1.385), (.5, -.05, 1.15), (-.95, -.12, -.12), (-.05, 1, .05), appuis([(22, 38, 25)] * 3 + [(18, 30, 20)], haut, 8), (15, 10, 0))
    return c.main("R", (-.222, -.32, 1.16), (-.55, .2, 1.1), (.93, -.2, -.1), (.12, 1, .05), appuis([(22, 38, 25)] * 3 + [(18, 30, 20)], bas, 8), (15, 10, 0))


def r_souba(c, k):
    c.main("L", (.20, -.235, 1.29), (.6, .1, 1.0), (-.65, -.05, .75), (-.2, 1, .1), (35, 35, 25))
    return c.main("R", (-.19, -.215, 1.415), (-.6, .0, 1.1), (.35, -.85, -.35), (0, -.2, -1), appuis([(15, 20, 12)] * 4, ((), (0,), (0, 1), (1,), (0, 2))[k], 8))


def r_tambour(c, k):
    leve = ((0, 0), (1, 0), (0, 1), (.35, .35))[k]
    for m, s, a in (("R", -1, leve[0]), ("L", 1, leve[1])):
        r = c.baguette(m, *I.BAG[m], (-s * .2, 0, -1), (s * .45, .25, 1.0), lambda w: autour(w, (1, s * .55, 0), -28 * a, .03 * a))
    return r


def r_grosse_caisse(c, k):
    d, g = ((0, 0), (1, 0), (0, 1), (1, 1))[k]
    r = c.baguette("R", *I.MAILLOCHE, (.55, .1, -.8), (-.6, .2, 1.1), lambda w: autour(w, (0, 0, 1), -32 * d))
    c.baguette("L", *I.TIGE, (-.1, .1, -1), (.6, .1, 1.2), lambda w: autour(w, (1, .6, 0), -26 * g, .02 * g))
    return r


def r_guitare(c, k):
    bas, accord = ((0, 0), (1, 0), (0, 1), (1, 1))[k]
    a = I.GUITARE
    T = Matrix.Translation(V(tuple(a.x)) * (.045 if a.x[2] < 0 else -.045) * bas + V(tuple(-a.x)) * (.045 if a.x[2] < 0 else -.045) * (1 - bas))
    c.main("L", tuple(V(tuple(a.p(.245 + .06 * accord))) + V((.02, -.045, -.105))), (.6, .1, .95), (-.12, -.02, 1), (-.1, 1, .05),
           [(25, 50, 32), (30, 52, 34), (22, 48, 30), (30, 45, 30)] if accord else [(32, 52, 34), (24, 48, 32), (30, 50, 30), (26, 45, 30)], (25, 10, 0))
    return c.main("R", tuple(V(tuple(a.p(-.17))) + V((-.045, -.075, .105))), (-.6, .15, 1.2), (.5, .12, -.85), (.1, 1, .1), (25, 35, 22), (20, 10, 0), T)


def r_chant(c, k, o=(0, 0, 0)):
    o = V(o)
    c.main("R", tuple(V((-.09, -.232, 1.475)) + o), (-.5, .05, 1.1), (.55, -.42, .7), (.72, .62, -.2), (58, 62, 40))
    m, d = I.LEVRES + (0, -.028, -.004), V((-.12, -.62, -.78)).normalized()         # axe du micro (instruments.micro)
    e = V((-.35, .85, -.4))                                            # pouce derrière le manche, du côté du visage
    c.pose_pouce("R", V(tuple(m)) + o + d * .085 + (e - d * e.dot(d)).normalized() * .024)
    w, f, n = (((.31, -.2, 1.08), (-.05, -.95, .25), (-.55, .1, .85)), ((.35, -.32, 1.2), (.25, -.85, .45), (-.35, .3, .9)), ((.24, -.3, 1.16), (-.35, -.85, .3), (-.3, .2, .95)))[k]
    return c.main("L", tuple(V(w) + o), (.55, .2, 1.0), f, n, (12, 18, 12), (0, 0, 0))


REGLAGES = {
    "joue_trompette": (r_trompette, 6, [0, 1, 2, 0, 3, 1, 4, 0, 2, 5, 1, 0, 3, 2, 0, 1], 3, .3, .13),
    "joue_trombone": (r_trombone, 4, [0, 0, 2, 1, 0, 3, 2, 2, 0, 1, 3, 1], 2, .35, .13),
    "joue_saxophone": (r_saxophone, 6, [0, 1, 2, 3, 5, 2, 1, 4, 0, 2, 3, 2, 5, 1, 4, 1], 3, .3, .13),
    "joue_souba": (r_souba, 5, [0, 1, 1, 2, 0, 3, 2, 4], 3, .3, .13),
    "joue_tambour": (r_tambour, 4, [0, 1, 0, 2, 0, 1, 0, 1, 0, 2, 0, 3, 0, 2, 0, 1], 6, .8, .0),
    "joue_grosse_caisse": (r_grosse_caisse, 4, [0, 1, 2, 1, 0, 1, 2, 3], 6, .7, .0),
    "joue_guitare": (r_guitare, 4, [0, 1, 0, 1, 0, 1, 0, 1, 2, 3, 2, 3, 2, 3, 2, 3], 3, .8, .0),
    "chante": (r_chant, 3, [0, 0, 1, 1, 2, 2], 1, .6, .0),
    "chante_f": (lambda c, k: r_chant(c, k, DECALE["micro_f"]), 3, [0, 1, 1, 2, 2, 0], 1, .6, .0),
}

# ------------------------------------------------------------------ sangles : (points, normales) ; une normale nulle : point libre (attache sur l'instrument)
SANGLES = {
    "saxophone": ("joue_saxophone", [((-.075, -.275, 1.3), 0), ((-.04, -.2, 1.42), (-.1, -1, .2)), ((-.075, -.06, 1.51), (-.4, -.6, .8)), ((-.07, .05, 1.56), (-.6, .2, .6)), ((0, .1, 1.56), (0, 1, .3)),
                                     ((.06, .05, 1.56), (.6, .2, .6)), ((.065, -.06, 1.51), (.4, -.6, .8)), ((.02, -.2, 1.42), (.1, -1, .2)), ((-.07, -.275, 1.3), 0)]),
    "tambour_d": ("joue_tambour", [((-.09, -.205, 1.075), 0), ((-.1, -.16, 1.25), (0, -1, .1)), ((-.11, -.1, 1.45), (0, -1, .7)), ((-.115, .0, 1.51), (0, 0, 1)), ((-.1, .1, 1.45), (0, 1, .6)), ((-.03, .13, 1.25), (0, 1, 0)),
                                    ((.08, .12, 1.12), (.2, 1, 0)), ((.17, .02, 1.05), (1, 0, 0)), ((.13, -.13, 1.05), (.6, -1, 0)), ((.09, -.205, 1.05), 0)]),
    "tambour_g": ("joue_tambour", [((.08, -.205, 1.075), 0), ((.09, -.16, 1.25), (0, -1, .1)), ((.1, -.1, 1.45), (0, -1, .7)), ((.105, .0, 1.51), (0, 0, 1)), ((.09, .1, 1.45), (0, 1, .6)), ((.02, .13, 1.25), (0, 1, 0)),
                                    ((-.09, .12, 1.12), (-.2, 1, 0)), ((-.18, .02, 1.05), (-1, 0, 0)), ((-.14, -.13, 1.05), (-.6, -1, 0)), ((-.1, -.205, 1.05), 0)]),
    "guitare": ("joue_guitare", [((.05, -.2, 1.13), 0), ((.075, -.17, 1.3), (.2, -1, .1)), ((.1, -.1, 1.45), (.1, -1, .7)), ((.11, .0, 1.51), (0, 0, 1)), ((.08, .1, 1.45), (0, 1, .6)), ((-.03, .13, 1.25), (0, 1, 0)),
                                  ((-.14, .1, 1.08), (-.5, 1, 0)), ((-.2, .0, 1.0), (-1, 0, 0)), ((-.33, -.13, .975), (-1, 0, 0)), ((-.47, -.185, .955), 0)]),
}
SANGLES["caisse_d"] = ("joue_grosse_caisse", [((-.08, -.195, 1.28), 0)] + SANGLES["tambour_d"][1][2:-2] + [((.15, -.16, 1.1), (.6, -1, 0)), ((.09, -.2, 1.08), 0)])
SANGLES["caisse_g"] = ("joue_grosse_caisse", [((.07, -.195, 1.28), 0)] + SANGLES["tambour_g"][1][2:-2] + [((-.16, -.16, 1.1), (-.6, -1, 0)), ((-.1, -.2, 1.08), 0)])


def maillage(c):
    dg = bpy.context.evaluated_depsgraph_get()
    S, F = [], []
    for o in bpy.data.objects:
        if o.type == "MESH" and o.parent is c.arm:
            m = o.evaluated_get(dg).to_mesh()
            n = len(S)
            S += [o.matrix_world @ v.co for v in m.vertices]
            F += [[n + i for i in p.vertices] for p in m.polygons]
    return S, F


def calcule_sangles():
    res = {}
    for pose, q in [(p, q) for p in sorted({p for p, _ in SANGLES.values()}) for q in CORPS[p]]:
        c = Corps(*q.split(":"))
        REGLAGES[pose][0](c, 0)
        S, F = maillage(c)
        t = BVHTree.FromPolygons(S, F)
        for nom, (p_, ctrl) in SANGLES.items():
            if p_ != pose:
                continue
            N = [V(n) if n else V((0, -1, 0)) for _, n in ctrl]
            pts = [V(tuple(p)) for p in I._lisse([p for p, _ in ctrl], 60)]
            cum = [0]
            for a, b in zip(ctrl, ctrl[1:]):
                cum.append(cum[-1] + (V(b[0]) - V(a[0])).length)
            sortie, normales = [], []
            for i, p in enumerate(pts):
                s = cum[-1] * i / 59
                k = max(j for j in range(len(ctrl) - 1) if cum[j] <= s + 1e-9)
                u = (s - cum[k]) / (cum[k + 1] - cum[k])
                n = N[k].lerp(N[k + 1], u).normalized()
                touche = t.ray_cast(p + n * .1, -n, .3)          # départ court : sinon le rayon part de la tête ou du chapeau
                libre = (1 - u if k == 0 else 0) if ctrl[k][1] == 0 else (u if ctrl[k + 1][1] == 0 else 0)
                w = p if touche[0] is None else touche[0] + n * .006
                if libre:                                      # près de l'attache : du corps vers l'instrument, sans rentrer dans le corps
                    w2 = w.lerp(p, libre)
                    w = w2 if (w2 - w).dot(n) >= 0 else w.lerp(p, libre ** 3)
                sortie.append(w)
                normales.append(n)
            for _ in range(4):
                sortie = [sortie[0]] + [(a + b * 2 + d) / 4 for a, b, d in zip(sortie, sortie[1:], sortie[2:])] + [sortie[-1]]
            res[f"{nom}|{q}"] = {"points": [[round(x, 4) for x in p] for p in sortie], "normales": [[round(x, 3) for x in n] for n in normales]}
    I.SANGLES.write_text(json.dumps(res), encoding="utf-8")
    print("INFO sangles", {k: len(v["points"]) for k, v in res.items()})


# ------------------------------------------------------------------ images et écriture
def scene_images():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 16
    sc.view_settings.view_transform = "Standard"
    w = sc.world = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.55, .6, .7, 1)
    s = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
    s.data.energy, s.rotation_euler = 3, (.8, .2, -.6)
    sc.collection.objects.link(s)
    for nom, metal, rug in (("acc_laiton", .75, .28), ("acc_mat", 0, .5), ("acc_cuir", 0, .5)):
        m = bpy.data.materials.get(nom) or bpy.data.materials.new(nom)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metal, rug
        v = m.node_tree.nodes.new("ShaderNodeVertexColor")
        v.layer_name = "Col"
        m.node_tree.links.new(v.outputs[0], b.inputs[0])
    cam = sc.camera = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    return cam


VUES = (("face", -90, 1.5, 3.6, 1.2, 50, 0), ("gauche", -35, 1.55, 3.6, 1.2, 50, 0), ("droite", -145, 1.55, 3.6, 1.2, 50, 0), ("dos", 110, 1.6, 3.6, 1.2, 50, 0),
        ("mains_g", -50, 1.6, 1.35, 1.33, 40, 0), ("mains_d", -130, 1.6, 1.35, 1.33, 40, 1),
        ("R", -90, .12, .42, 0, 45, 0), ("L", -90, .12, .42, 0, 45, 0), ("R", -200, .1, .42, 0, 45, 0), ("L", 20, .1, .42, 0, 45, 0))      # quatre gros plans : chaque main, de face puis de côté


def joue(pose, corps, images):
    fn, n, suite, cycles, trans, _ = REGLAGES[pose]
    nom, var = corps.split(":")
    c = Corps(nom, var)
    cles, H = [], []
    for k in range(n):
        c.remet()
        r = fn(c, k)
        if r > .003:
            print("INFO ATTENTION", pose, "position", k, "poignet droit à", round(r * 1000), "mm de sa cible")
        for m, e in c.pouces.items():
            if e > .025:
                print("INFO ATTENTION", pose, "position", k, "pouce", m, "à", round(e * 1000), "mm de son appui")
        cles.append(c.mods)
        H.append({x: c.os(x) for x in ("R Hand", "L Hand")})
    if images:
        import numpy as np
        cam = scene_images()
        sc = bpy.context.scene
        obs = {}
        for o, os_ in OBJETS[pose].items():
            ob = I.INSTRUMENTS[I.variante(o.removesuffix("_f"), corps)]().build(o, sc.collection)
            ob.data.calc_loop_triangles()
            print("INFO", pose, o, len(ob.data.vertices), "sommets", len(ob.data.loop_triangles), "triangles")
            obs[ob] = (os_[6:].replace("-", " "), Matrix.Translation(V(DECALE.get(o, (0, 0, 0)))))
        sc.render.resolution_x, sc.render.resolution_y = 480, 640
        bande = []
        for v, az, h, d, vise, foc, k in VUES:
            k = min(k, n - 1)
            c.remet()
            fn(c, k)
            for ob, (os_, M0) in obs.items():
                ob.matrix_world = (H[k][os_] @ H[0][os_].inverted() if os_ in H[0] else Matrix()) @ M0
            a = math.radians(az)
            cam.location, cam.data.lens = (d * math.cos(a), d * math.sin(a), h), foc
            but = V((0, -.12, vise))
            if v in "RL":                                         # gros plan d'une main
                but = (c.P(v + " Hand") + c.P(v + " Finger2")) / 2
                cam.location += V((but.x, but.y, but.z))
            cam.data.clip_start = .01
            cam.rotation_euler = (but - cam.location).to_track_quat("-Z", "Y").to_euler()
            f = sc.render.filepath = str(images / f"_{pose}_{v}.png")
            bpy.ops.render.render(write_still=True)
            i = bpy.data.images.load(f)
            bande.append(np.array(i.pixels[:]).reshape(640, 480, 4))
            Path(f).unlink()
        p = np.concatenate(bande, axis=1)
        i = bpy.data.images.new("planche", p.shape[1], p.shape[0])
        i.pixels = p.ravel()
        i.filepath_raw, i.file_format = str(images / f"{pose}.png"), "PNG"
        i.save()
    return {"sexe": c.sexe, "base": "idle_neutral_01", "cles": cles, "suite": suite, "cycles": cycles, "transition": trans,
            "corps": {q: {I.variante(o, q): {"os": os_, "fbx": I.variante(o.removesuffix("_f"), q), "decale": DECALE.get(o, (0, 0, 0))} for o, os_ in OBJETS[pose].items()} for q in CORPS[pose]}}


def main():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    val = lambda o: a[a.index(o) + 1] if o in a else None
    if "--sangles" in a:
        calcule_sangles()
    poses = a[0].split(",") if a and not a[0].startswith("--") else list(REGLAGES)
    images = Path(val("--images")) if val("--images") else None
    if images:
        images.mkdir(parents=True, exist_ok=True)
    if a and a[0] == "aucune":
        return
    res = {p: joue(p, val("--corps") or CORPS[p][0], images) for p in poses}
    if "--ecrit" in a:
        d = json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else {}
        d.update(res)
        DATA.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace('},"', '},\n"') + "\n", encoding="utf-8")
        print("INFO écrit", DATA, len(d), "poses")


main()
