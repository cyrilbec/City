"""Petits objets des scènes animées (bayou et Garden District) : lanternes, lampions, ombrelles de second line, cannes, piste de bal.

    blender -b --factory-startup -P tools/magie_mesh.py        ->  out/magie/fbx/*.fbx  (puis unreal/scripts/magie.py)

Deux matières, d'après le nom de la fente : UE_lueur (émissive, couleur des sommets) et UE_peint (mate, couleur des sommets). Mètres, z vers le haut, origine au sol ou au centre.
"""
import math
import random
from pathlib import Path

import bpy

SORTIE = Path(__file__).resolve().parents[1] / "out" / "magie" / "fbx"


class Forme:
    def __init__(self):
        self.V, self.F, self.C, self.M = [], [], [], []

    def face(self, pts, cols, mat):
        n = len(self.V)
        self.V += [tuple(p) for p in pts]
        self.F.append(tuple(range(n, n + len(pts))))
        self.C.append([tuple(c) for c in cols] if isinstance(cols[0], (tuple, list)) else [tuple(cols)] * len(pts))
        self.M.append(mat)

    def tour(self, o, profil, mat, n=16, teinte=None):
        """Révolution autour de z ; profil : (z, rayon, couleur). teinte(k) multiplie la couleur du quartier k."""
        for (z0, r0, c0), (z1, r1, c1) in zip(profil[:-1], profil[1:]):
            for k in range(n):
                a, b = math.tau * k / n, math.tau * (k + 1) / n
                q = teinte(k) if teinte else (1, 1, 1)
                p = [(o[0] + r0 * math.cos(a), o[1] + r0 * math.sin(a), o[2] + z0), (o[0] + r0 * math.cos(b), o[1] + r0 * math.sin(b), o[2] + z0),
                     (o[0] + r1 * math.cos(b), o[1] + r1 * math.sin(b), o[2] + z1), (o[0] + r1 * math.cos(a), o[1] + r1 * math.sin(a), o[2] + z1)]
                c = [tuple(u * v for u, v in zip(c0, q))] * 2 + [tuple(u * v for u, v in zip(c1, q))] * 2
                self.face(p, c, mat)

    def tige(self, a, b, r0, r1, col, mat="peint", n=6):
        ax = [v - u for u, v in zip(a, b)]
        L = math.sqrt(sum(v * v for v in ax)) or 1.
        ax = [v / L for v in ax]
        s = (1, 0, 0) if abs(ax[0]) < .9 else (0, 1, 0)
        u = (ax[1] * s[2] - ax[2] * s[1], ax[2] * s[0] - ax[0] * s[2], ax[0] * s[1] - ax[1] * s[0])
        Lu = math.sqrt(sum(v * v for v in u))
        u = [v / Lu for v in u]
        w = (ax[1] * u[2] - ax[2] * u[1], ax[2] * u[0] - ax[0] * u[2], ax[0] * u[1] - ax[1] * u[0])
        P = lambda o, r, k: tuple(o[i] + r * (u[i] * math.cos(math.tau * k / n) + w[i] * math.sin(math.tau * k / n)) for i in range(3))
        for k in range(n):
            self.face([P(a, r0, k), P(a, r0, k + 1), P(b, r1, k + 1), P(b, r1, k)], col, mat)

    def boite(self, a, b, col, mat="peint"):
        x0, y0, z0 = a
        x1, y1, z1 = b
        v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.face([v[i] for i in f], col, mat)

    def ecrit(self, nom):
        me = bpy.data.meshes.new(nom)
        me.from_pydata(self.V, [], self.F)
        mats = []
        for q in self.M:
            if q not in mats:
                mats.append(q)
        for q in mats:
            me.materials.append(bpy.data.materials.get("UE_" + q) or bpy.data.materials.new("UE_" + q))
        me.polygons.foreach_set("material_index", [mats.index(q) for q in self.M])
        me.polygons.foreach_set("use_smooth", [True] * len(self.F))
        col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        col.data.foreach_set("color", [v for f in self.C for c in f for v in (*c, 1.)])
        me.uv_layers.new(name="UVMap")
        me.update()
        ob = bpy.data.objects.new(nom, me)
        bpy.context.scene.collection.objects.link(ob)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=str(SORTIE / (nom + ".fbx")), use_selection=True, object_types={"MESH"}, mesh_smooth_type="OFF", use_tspace=False, colors_type="LINEAR",
                                 axis_forward="-Z", axis_up="Y", apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", bake_space_transform=False, bake_anim=False)
        bpy.data.objects.remove(ob)
        print(f"[magie] {nom} : {len(self.F)} faces", flush=True)


def lanterne_ciel():
    """Lanterne céleste : papier de riz ouvert en bas, plus clair près de la flamme."""
    F = Forme()
    c = lambda q, v: (q[0] * v, q[1] * v, q[2] * v)
    O = (1., .46, .11)
    F.tour((0, 0, 0), [(0, .15, c(O, 1.25)), (.10, .21, c(O, 1.05)), (.26, .26, c(O, .72)), (.42, .255, c(O, .50)), (.52, .20, c(O, .38)), (.57, .10, c(O, .30)), (.585, .004, c(O, .28))], "lueur", 20,
           teinte=lambda k: (1, 1, 1) if k % 5 else (.78, .74, .70))
    F.tour((0, 0, .03), [(-.02, .004, (3., 1.9, .8)), (.02, .045, (3.4, 2.0, .7)), (.09, .025, (2.6, 1.2, .3)), (.15, .003, (1.6, .6, .1))], "lueur", 8)
    for a in range(4):
        F.tige((0, 0, .03), (.15 * math.cos(a * math.pi / 2), .15 * math.sin(a * math.pi / 2), 0), .003, .003, (.06, .04, .02))
    F.ecrit("lanterne_ciel")


def lanterne_eau():
    """Lanterne flottante en fleur de lotus, bougie au cœur."""
    F = Forme()
    for rang, (n, L, H, ech, col) in enumerate(((10, .24, .055, 0, (.42, .055, .11)), (8, .19, .11, .5, (.78, .16, .22)), (6, .13, .15, 0, (1., .42, .34)))):
        for k in range(n):
            a = math.tau * (k + ech) / n
            d, t = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
            P = lambda r, l, z: (d[0] * r + t[0] * l, d[1] * r + t[1] * l, z)
            w = L * .30
            base, mil_g, mil_d, bout = P(.05, 0, .012), P(.05 + L * .55, w, H * .55), P(.05 + L * .55, -w, H * .55), P(.05 + L, 0, H + .012)
            creux = P(.05 + L * .55, 0, H * .30)
            clair, bas = tuple(v * 1.5 for v in col), tuple(v * .8 for v in col)
            F.face([base, mil_d, creux], [clair, col, clair], "lueur"), F.face([base, creux, mil_g], [clair, clair, col], "lueur")
            F.face([creux, mil_d, bout], [clair, col, bas], "lueur"), F.face([creux, bout, mil_g], [clair, bas, col], "lueur")
    F.tour((0, 0, 0), [(0, .001, (.02, .06, .02)), (.004, .17, (.02, .07, .025)), (.014, .16, (.03, .09, .03))], "peint", 14)
    F.tour((0, 0, .012), [(0, .022, (.9, .55, .25)), (.055, .021, (1.3, .9, .45)), (.057, .001, (1.3, .9, .45))], "lueur", 8)
    F.tour((0, 0, .072), [(0, .004, (3., 1.6, .4)), (.016, .014, (6., 3.6, 1.2)), (.062, .001, (3.5, 1.4, .2))], "lueur", 8)
    F.ecrit("lanterne_eau")


def ampoule():
    F = Forme()
    F.tour((0, 0, 0), [(-.045, .002, (1., .60, .24)), (-.032, .030, (1., .66, .30)), (0, .038, (1., .70, .34)), (.024, .022, (.8, .48, .18))], "lueur", 8)
    F.tour((0, 0, .022), [(0, .017, (.02, .02, .02)), (.035, .014, (.02, .02, .02)), (.04, .002, (.02, .02, .02))], "peint", 8)
    F.ecrit("ampoule")


def lampion():
    """Lampion de papier plissé, pour les guirlandes de bal."""
    F = Forme()
    for k, col in enumerate(((1., .12, .05), (1., .55, .08), (.95, .80, .30))):
        F = Forme()
        prof = [(-.13, .045, col), (-.11, .09, col), (-.055, .128, col), (0, .14, col), (.055, .128, col), (.11, .09, col), (.13, .045, col)]
        prof = [(z, r, tuple(v * (1. - .25 * abs(z) / .13) for v in c)) for z, r, c in prof]
        F.tour((0, 0, 0), prof, "lueur", 14, teinte=lambda q: (1, 1, 1) if q % 2 else (.72, .70, .66))
        for z in (-.145, .128):
            F.tour((0, 0, z), [(0, .048, (.03, .02, .015)), (.018, .048, (.03, .02, .015)), (.019, .001, (.03, .02, .015))], "peint", 10)
        F.ecrit(f"lampion{k}")


def ombrelles():
    """Ombrelle de second line : quartiers bicolores, franges, rubans ; poignée à l'origine, coupole à 70 cm."""
    for k, (a, b) in enumerate((((.55, .02, .03), (.80, .77, .68)), ((.02, .16, .50), (.82, .55, .05)), ((.015, .30, .10), (.60, .04, .30)), ((.80, .78, .72), (.82, .80, .74)))):
        F, g = Forme(), random.Random(k)
        F.tige((0, 0, -.06), (0, 0, .93), .011, .009, (.30, .18, .07))
        F.tour((0, 0, .70), [(0, .46, (1, 1, 1)), (.07, .37, (1, 1, 1)), (.14, .24, (1, 1, 1)), (.19, .11, (1, 1, 1)), (.205, .008, (1, 1, 1))], "peint", 16, teinte=lambda q, a=a, b=b: a if q % 2 else b)
        for q in range(48):
            t = math.tau * q / 48
            x, y = .46 * math.cos(t), .46 * math.sin(t)
            F.face([(x, y, .70), (.46 * math.cos(t + .09), .46 * math.sin(t + .09), .70), (x * 1.02, y * 1.02, .70 - g.uniform(.05, .09))], b if q % 2 else a, "peint")
        for q in range(8):
            t = math.tau * (q + .5) / 8
            x, y = .46 * math.cos(t), .46 * math.sin(t)
            F.face([(x, y, .70), (x + .012, y + .012, .70), (x * 1.05 + .012, y * 1.05, .42), (x * 1.05, y * 1.05 - .012, .43)], (a, b)[q % 2], "peint")
        F.tour((0, 0, .90), [(0, .02, (.8, .55, .1)), (.03, .028, (.8, .55, .1)), (.06, .002, (.8, .55, .1))], "peint", 8)
        F.ecrit(f"ombrelle{k}")


def canne():
    """Canne de bambou : poignée à l'origine, 2,6 m le long de +x, relevée ; le fil tombe de la pointe."""
    F = Forme()
    P = [(x, 0, .75 * (x / 2.6) ** .8) for x in (0, .65, 1.3, 1.95, 2.6)]
    for i, (a, b) in enumerate(zip(P[:-1], P[1:])):
        F.tige(a, b, .016 - .003 * i, .013 - .003 * i, (.36, .26, .09))
    F.tige(P[-1], (2.68, 0, -.9), .0015, .0015, (.55, .55, .5), n=3)
    F.tour((2.68, 0, -.93), [(0, .002, (.6, .03, .02)), (.025, .028, (.6, .03, .02)), (.05, .002, (.85, .83, .78))], "peint", 8)
    F.ecrit("canne")


def piste():
    """Piste de bal : lames de 14 cm sur 7 x 6 m, dessus à z = 0,06."""
    F, g = Forme(), random.Random(3)
    y = -3.
    while y < 2.99:
        x = -3.5
        while x < 3.49:
            L = min(g.uniform(1.0, 2.6), 3.5 - x)
            v = g.uniform(.7, 1.25)
            F.boite((x + .004, y + .004, -.12), (x + L - .004, min(y + .14, 3.) - .004, .06 + g.uniform(-.002, .002)), (.16 * v, .085 * v, .038 * v))
            x += L
        y += .14
    F.ecrit("piste")


def fil_et_poteau():
    F = Forme()
    F.tige((-.5, 0, 0), (.5, 0, 0), .006, .006, (.012, .011, .010), n=4)
    F.ecrit("fil")
    F = Forme()
    F.tige((0, 0, -.3), (0, 0, 3.3), .055, .04, (.10, .065, .032), n=9)
    F.tour((0, 0, 3.3), [(0, .05, (.10, .065, .032)), (.04, .001, (.10, .065, .032))], "peint", 9)
    F.ecrit("poteau")


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
SORTIE.mkdir(parents=True, exist_ok=True)
for f in (lanterne_ciel, lanterne_eau, ampoule, lampion, ombrelles, canne, piste, fil_et_poteau):
    f()
