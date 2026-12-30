"""Abel Thibodeaux, modélisé dans Blender d'après ses planches.

    blender -b --factory-startup --python-exit-code 1 -P blender/abel/build.py -- [--etapes corps,poils,habits,materiel] [--vues ...] [--passe N] [--blanc] [--blend] [--garde-peau]
"""
import argparse
import importlib
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=DeprecationWarning)
import bpy

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI), str(ICI.parent / "trappeurs"), str(ICI.parent)]
import t_commun as C

C.SORTIE = Path("E:/Cities/personnages/Abel/modele")
import studio


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--etapes", default="corps,poils,habits,materiel")
    ap.add_argument("--vues", default="")
    ap.add_argument("--passe", default="essai")
    ap.add_argument("--blanc", action="store_true", help="matière mate unie, sans textures")
    ap.add_argument("--poses", action="store_true", help="essais de déformation")
    ap.add_argument("--portrait", action="store_true", help="cible et portrait du calage MetaHuman local")
    ap.add_argument("--export", action="store_true", help="LOD 0 à 7, FBX, GLB et manifeste")
    ap.add_argument("--blend", action="store_true")
    ap.add_argument("--garde-peau", action="store_true", help="réutilise les textures de peau déjà cuites")
    ap.add_argument("--cartes", action="store_true", help="poils en cartes au lieu des brins")
    ap.add_argument("--equipe", action="store_true", help="montre le matériel amovible")
    ap.add_argument("--ech", type=int, default=64)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    (C.SORTIE / "textures").mkdir(parents=True, exist_ok=True)
    import corps
    P = corps.construit(not a.garde_peau)
    for e in a.etapes.split(","):
        if e != "corps":
            importlib.import_module(e).construit(P)
    P["gabarit"].hide_render = P["gabarit"].hide_viewport = True
    for o in bpy.data.objects:
        if o.get("amovible"):
            o.hide_render = o.hide_viewport = not a.equipe or bool(o.get("variante"))
    for o in P.get("brins", []):
        o.hide_render = a.cartes or o.name.endswith("cheveux" if a.equipe else "chapeau")
    for o in P.get("cartes", []):
        o.hide_render = not a.cartes or o.name.endswith("cheveux" if a.equipe else "chapeau")
    d = C.SORTIE / "controle"
    d.mkdir(exist_ok=True)
    if a.export:
        import export
        export.tout(P)
        import poses
        poses.anime(P, C.SORTIE / "fbx" / "A_Abel_Amplitude.fbx")
        return
    if a.blend:
        for im in bpy.data.images:
            if im.filepath:
                im.filepath = bpy.path.relpath(im.filepath, start=str(C.SORTIE))
        bpy.ops.wm.save_as_mainfile(filepath=str(C.SORTIE / "Abel.blend"))
    cam = studio.installe(a.ech)
    if a.portrait:
        import portrait
        portrait.tout(P, C.SORTIE / "metahuman" / "calage")
        return
    if a.blanc:
        m = bpy.data.materials.new("blanc")
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (.55, .55, .55, 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .8
        for x in bpy.data.materials:                             # tout blanc, en gardant le relief fin des cartes de normales et les iris
            p = x.node_tree.nodes.get("Principled BSDF") if x.use_nodes else None
            if p and x.name not in ("M_Abel_Oeil", "blanc", "sol_studio"):
                for l in list(p.inputs["Base Color"].links) + list(p.inputs["Roughness"].links):
                    x.node_tree.links.remove(l)
                p.inputs["Base Color"].default_value = (.55, .55, .55, 1)
                p.inputs["Roughness"].default_value = .8
                p.inputs["Subsurface Weight"].default_value = 0
                p.inputs["Sheen Weight"].default_value = 0
        for o in bpy.data.objects:                             # cils : lames sans transparence en blanc ; lumière plus rasante
            if o.name in ("abel_cils", "abel_cornee_G", "abel_cornee_D"):
                o.hide_render = True
        bpy.data.lights["remplit"].energy = 6
        bpy.data.objects["cle"].location = (-2.6, -1.3, 2.6)
        bpy.data.objects["cle"].rotation_euler = (__import__("mathutils").Vector((0, 0, 1.3)) - bpy.data.objects["cle"].location).to_track_quat("-Z", "Y").to_euler()
        bpy.data.worlds["studio"].node_tree.nodes["Background"].inputs[1].default_value = .25
    for v in [x for x in a.vues.split(",") if x]:
        studio.rend(cam, v, d / f"p{a.passe}_{v}{'_blanc' if a.blanc else ''}.png")
    if a.poses:
        import poses
        poses.tout(P, cam, d, a.passe)
    n = 0
    for o in bpy.data.objects:
        if o.type == "MESH" and not o.hide_render and o.name != "sol":
            me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            me.calc_loop_triangles()
            print("TRIS", o.name, len(me.loop_triangles))
            n += len(me.loop_triangles)
    print("TRIS total", n)


main()
