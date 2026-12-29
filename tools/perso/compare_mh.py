"""Tête TRELLIS (en haut) et tête MetaHuman calée (en bas), en argile, mêmes angles et même échelle.

    blender -b --factory-startup --python-exit-code 1 -P tools/perso/compare_mh.py -- <tete.fbx> <MHC_Head.fbx> <sortie.png>
"""
import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commun as C  # noqa: E402
import matieres as Mt  # noqa: E402

*sources, sortie = sys.argv[sys.argv.index("--") + 1:]
sortie = Path(sortie)
lignes = []
for i, f in enumerate(sources):
    C.vide()
    bpy.ops.import_scene.fbx(filepath=f)
    for o in list(bpy.data.objects):                       # un seul niveau de détail
        if o.type == "MESH" and "_LOD" in o.name and not o.name.endswith("_LOD0"):
            bpy.data.objects.remove(o)
    objets = [o for o in bpy.data.objects if o.type == "MESH"]
    bpy.context.view_layer.update()
    for o in objets:                                       # dents, salive, cils, coques d'oeil : ôtés pour juger la peau
        noms = [m.name if m else "" for m in o.data.materials]
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, context="FACES", geom=[f for f in bm.faces if f.material_index < len(noms) and noms[f.material_index].startswith(
            ("teeth", "saliva", "eyeshell", "eyelashes", "eyeEdge", "cartilage"))])
        bm.to_mesh(o.data)
        bm.free()
    for o in objets:
        m = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = m
        for mod in list(o.modifiers):
            o.modifiers.remove(mod)
        o.data.materials.clear()
        o.data.materials.append(Mt.argile())
        for p in o.data.polygons:
            p.material_index, p.use_smooth = 0, True
    for o in list(bpy.data.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o)
    bpy.context.view_layer.update()
    lo, hi = C.boite(objets)
    print("BOITE", [o.name for o in objets], [round(v, 3) for v in hi - lo])
    vise = ((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z - .15)
    tmp = []
    for j, az in enumerate((0, 35, 90, 180)):
        g = sortie.with_name(f"_c{i}{j}.png")
        d = hi - lo                                       # même hauteur de cadre (0,34 m) pour les deux têtes
        C.rend(objets, g, az, 4, zoom=max(d.z, d.x, d.y) / .34 * 1.08, vise=vise)
        tmp.append(g)
    ligne = sortie.with_name(f"_l{i}.png")
    C.planche(tmp, ligne, colonnes=True)
    lignes.append(ligne)
    for g in tmp:
        g.unlink()
C.planche(lignes, sortie)
for g in lignes:
    g.unlink()
