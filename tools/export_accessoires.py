"""Exporte en FBX les accessoires que les passants tiennent en main dans Unreal : sacs de courses, instruments des musiciens de rue, palette et pinceau.

blender -b --factory-startup -P tools/export_accessoires.py -- <dossier de sortie>      (quelques secondes ; défaut : out/vieux_carre/passants/Accessoires)

Un FBX par objet (mètres dans Blender, FBX en centimètres comme le reste de l'export des passants), sans os : maillage statique avec la couleur de sommet `Col`
et un à trois emplacements de matériau : `clothc` (papier et toile des sacs) ou `acc_mat` (bois, peau de tambour) : couleur de sommet, `acc_laiton` (cuivres : métal),
`acc_cuir`. Dans Unreal ils sont attachés à un os de la main (`foule.py`, étape `accessoires`) : l'origine de chaque objet est l'endroit où on le tient,
l'objet est construit debout (z vers le haut, la longueur selon y) ; `foule.py` règle la position et l'orientation relatives par objet (table `ACC`).
Les sacs reprennent `people.bag` (papier à poignées) avec cinq couleurs fixes.
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path += [str(ROOT / "blender"), str(ROOT)]

import bpy  # noqa: E402

from meshbuf import Frame, MeshBuf  # noqa: E402

TAU = 2 * math.pi
F0 = Frame((0, 0, 0), (1, 0))


def sac(col, doublure="#e6d9b8"):
    """Sac en papier à poignées : même forme que people.bag ; origine à la poignée, le sac pend sous la main."""
    b = MeshBuf()
    b.box(F0, -.15, .15, -.06, .06, -.42, -.08, "clothc", col)
    b.wall(F0, -.07, .07, -.3, -.2, "clothc", doublure, -.061)
    for d in (-.055, .055):
        b.tube([(d, -.06, -.09), (d * .4, -.025, .015), (d * .4, .025, .015), (d, .06, -.09)], .005, "acc_cuir", "#5a4630", n=4)
    return b


def sac_toile(col):
    """Cabas en toile : plus mou et plus haut, anses longues."""
    b = MeshBuf()
    b.box(F0, -.17, .17, -.05, .05, -.40, -.10, "clothc", col)
    for d in (-.1, .1):
        b.tube([(d, -.05, -.1), (d * .5, -.03, -.0), (d * .3, 0, .06), (d * .5, .03, -.0), (d, .05, -.1)], .006, "clothc", col, n=4)
    b.box(F0, -.17, .17, -.052, -.05, -.28, -.2, "clothc", "#e9e5dc")
    return b


def cone(b, p0, p1, r0, r1, mat, col, n=12):
    b.tube([p0, p1], r0, mat, col, n=n, r1=r1, smooth=True)


def courbe(b, pts, rs, mat, col, n=12):
    """Tube dont le rayon change à chaque point (pavillon d'un cuivre)."""
    for i in range(len(pts) - 1):
        b.tube([pts[i], pts[i + 1]], rs[i], mat, col, n=n, r1=rs[i + 1], smooth=True)


def trompette():
    """Origine : les pistons. Le tuyau va du bec (y = -.2) au pavillon (y = +.27)."""
    b = MeshBuf()
    L = "acc_laiton"
    c = "#c9a24a"
    cone(b, (0, -.2, 0), (0, -.07, 0), .004, .007, L, "#d8d8d0")                    # bec argenté
    cone(b, (0, -.17, 0), (0, -.02, 0), .007, .007, L, c, 8)                       # tube d'embouchure
    for y in (-.025, 0, .025):                                                      # trois pistons
        b.frustum(Frame((0, y, 0)), 0, 0, .0105, .0105, -.035, .045, 12, L, c, smooth=True)
        b.frustum(Frame((0, y, 0)), 0, 0, .005, .005, .045, .06, 10, L, "#e0dbc8", smooth=True)
    courbe(b, [(0, .03, 0), (0, .08, 0), (0, .15, 0), (0, .21, 0), (0, .25, 0), (0, .27, 0)], [.007, .008, .014, .03, .05, .066], L, c, 16)
    b.tube([(.0, -.02, .0), (.03, -.02, .0), (.03, .09, .0), (0, .09, 0)], .006, L, c, n=8, smooth=True)      # coulisse
    b.tube([(0, -.04, -.01), (-.035, -.04, -.01), (-.035, .11, -.01), (0, .11, -.01)], .006, L, c, n=8, smooth=True)
    return b


def saxophone():
    """Origine : au milieu du corps. Le corps pend vers le bas (z), le bec est en haut et en avant (y négatif), le pavillon remonte en bas."""
    b = MeshBuf()
    L = "acc_laiton"
    c = "#d1ad52"
    cone(b, (0, -.2, .34), (0, -.1, .3), .007, .01, "acc_cuir", "#1c1c1e", 8)     # bec noir
    courbe(b, [(0, -.1, .3), (0, -.03, .26), (0, 0, .2), (0, 0, .1)], [.01, .011, .013, .016], L, c, 12)   # bocal
    courbe(b, [(0, 0, .1), (0, 0, -.05), (0, 0, -.2), (0, 0, -.3)], [.016, .021, .027, .031], L, c, 14)     # corps
    arc = [(0, .09 * math.sin(a), -.3 - .09 * (1 - math.cos(a))) for a in (0, .5, 1.0, 1.5, 2.0, 2.6, 3.1)]
    courbe(b, arc, [.031, .033, .036, .04, .05, .06, .07], L, c, 16)                # courbe puis pavillon
    for z in (.12, .02, -.08, -.18):                                                 # clés
        b.frustum(Frame((0, .03, z)), 0, 0, .008, .008, -.004, .01, 8, L, "#e0dbc8", smooth=True)
    b.tube([(0, .03, .18), (0, .03, -.24)], .004, L, "#e0dbc8", n=6)
    return b


def tambour():
    """Caisse claire : origine au centre, axe vertical z ; fût rouge, peaux claires."""
    b = MeshBuf()
    b.frustum(F0, 0, 0, .17, .17, -.07, .07, 20, "acc_mat", "#7a1f1c", smooth=True)
    b.frustum(F0, 0, 0, .175, .175, .07, .082, 20, "acc_laiton", "#bfbab0", smooth=True)
    b.frustum(F0, 0, 0, .175, .175, -.082, -.07, 20, "acc_laiton", "#bfbab0", smooth=True)
    b.frustum(F0, 0, 0, .165, .165, .082, .084, 20, "acc_mat", "#e9e5d8", smooth=True)
    for k in range(10):
        a = TAU * k / 10
        b.tube([(.176 * math.cos(a), .176 * math.sin(a), -.07), (.176 * math.cos(a), .176 * math.sin(a), .07)], .003, "acc_laiton", "#bfbab0", n=4)
    return b


def guitare():
    """Guitare acoustique : origine à la jonction table-manche ; le manche part vers +y, la caisse vers -y, la table regarde -z... (face +x)."""
    b = MeshBuf()
    n = 24
    # caisse en huit : deux ellipses se recoupant, épaisseur .1, face avant en +x
    def lobe(cy, ry, rx, ep, col):
        for k in range(n):
            a, e = TAU * k / n, TAU * (k + 1) / n
            p = lambda t, x: (x, cy + ry * math.cos(t), rx * math.sin(t))
            b.face([p(a, -ep / 2), p(e, -ep / 2), p(e, ep / 2), p(a, ep / 2)], "acc_mat", "#8a4a22", smooth=True)
            b.face([(ep / 2, cy, 0), p(e, ep / 2), p(a, ep / 2)], "acc_mat", col)
            b.face([(-ep / 2, cy, 0), p(a, -ep / 2), p(e, -ep / 2)], "acc_mat", "#6b3518")
    lobe(-.13, .1, .12, .095, "#b9733b")
    lobe(-.34, .13, .16, .095, "#b9733b")
    b.frustum(Frame((.0, 0, 0)), 0, -.25, .045, .045, .046, .048, 14, "acc_cuir", "#1c1410")                 # rosace
    b.box(F0, -.02, .02, 0, .5, -.012, .012, "acc_mat", "#3a261a")                                           # manche
    b.box(F0, -.022, .022, .5, .62, -.016, .016, "acc_mat", "#2a1c12")                                       # tête
    return b


def micro():
    """Microphone à main : origine à la prise, la tête (grille) est au-dessus."""
    b = MeshBuf()
    b.frustum(F0, 0, 0, .017, .014, -.09, .05, 12, "acc_cuir", "#222226", smooth=True)
    b.frustum(F0, 0, 0, .026, .026, .05, .105, 14, "acc_laiton", "#8a8a90", smooth=True)
    return b


def palette():
    """Palette de peintre : ovale à plat (plan x, y), trou du pouce ; origine au trou ; peinture en taches."""
    b = MeshBuf()
    n = 28
    for k in range(n):
        a, e = TAU * k / n, TAU * (k + 1) / n
        p = lambda t, z: (.15 * math.cos(t) * (1 + .1 * math.cos(2 * t)), .1 * math.sin(t) + .05, z)
        b.face([(0, .05, .004), p(a, .004), p(e, .004)], "acc_mat", "#b88f5a")
        b.face([(0, .05, 0), p(e, 0), p(a, 0)], "acc_mat", "#b88f5a")
        b.face([p(a, 0), p(e, 0), p(e, .004), p(a, .004)], "acc_mat", "#9b7646", smooth=True)
    for k, col in enumerate(("#c8352a", "#e2b231", "#2e5fa5", "#f2efe4", "#2f7a46", "#7a4a1d")):
        a = 1.0 + .75 * k
        b.frustum(Frame((.1 * math.cos(a), .1 * math.sin(a) + .05, .004)), 0, 0, .013, .011, 0, .006, 8, "acc_mat", col, smooth=True)
    return b


def pinceau():
    """Pinceau : origine au milieu du manche, le poil est du côté +y."""
    b = MeshBuf()
    b.tube([(0, -.1, 0), (0, .06, 0)], .0035, "acc_mat", "#2a2018", n=6)
    b.tube([(0, .06, 0), (0, .075, 0)], .0045, "acc_laiton", "#bfbab0", n=6)
    cone(b, (0, .075, 0), (0, .105, 0), .0045, .001, "acc_mat", "#c8352a", 6)
    return b


OBJETS = {"sac_kraft": lambda: sac("#b89468"), "sac_blanc": lambda: sac("#e9e5dc", "#8c1f2c"), "sac_noir": lambda: sac("#1e1d20", "#c8352a"),
          "sac_violet": lambda: sac("#5b2180", "#e6d9b8"), "sac_vert": lambda: sac("#3c6b5a"), "cabas_toile": lambda: sac_toile("#c9b99a"),
          "trompette": trompette, "saxophone": saxophone, "tambour": tambour, "guitare": guitare, "micro": micro, "palette": palette, "pinceau": pinceau}


def exporte(dossier):
    dossier.mkdir(parents=True, exist_ok=True)
    for nom in ("clothc", "acc_mat", "acc_laiton", "acc_cuir"):
        if nom not in bpy.data.materials:
            bpy.data.materials.new(nom)
    ok = bpy.ops.export_scene.fbx.get_rna_type().properties.keys()
    for nom, f in OBJETS.items():
        b = f()
        ob = b.build(nom, bpy.context.scene.collection)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        kw = dict(filepath=str(dossier / f"{nom}.fbx"), use_selection=True, object_types={"MESH"}, apply_scale_options="FBX_SCALE_ALL",
                  path_mode="RELATIVE", colors_type="LINEAR", mesh_smooth_type="FACE", add_leaf_bones=False)
        bpy.ops.export_scene.fbx(**{k: v for k, v in kw.items() if k in ok})
        print("accessoire", nom, len(ob.data.vertices), "sommets ;", [m.name for m in ob.data.materials])
        bpy.data.objects.remove(ob)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    exporte(Path(a[0]).resolve() if a else ROOT / "out" / "vieux_carre" / "passants" / "Accessoires")
