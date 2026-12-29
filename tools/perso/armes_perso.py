"""Armes de scène : un modèle de blender/armes.py (extérieur seul, inerte), debout, canon vers le haut."""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "blender"))


def construit(modele):
    """`modele` : nom d'une fonction de blender/armes.py, par exemple carabine_levier."""
    import armes
    armes.PIECES.clear()
    armes.MATS.clear()
    armes.OS[:] = ["racine"]
    armes.matieres()
    getattr(armes, modele)()
    dg = bpy.context.evaluated_depsgraph_get()
    objets = []
    for o, _ in armes.PIECES:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        n = bpy.data.objects.new("piece", me)
        n.matrix_world = o.matrix_world
        bpy.context.scene.collection.objects.link(n)
        objets.append(n)
    for o, _ in armes.PIECES:
        bpy.data.objects.remove(o)
    bois = []
    for o in objets:                                      # deux matières : acier (0) et bois (1)
        m = o.data.materials[0].name if o.data.materials else ""
        bois.append(1 if m.startswith(("noyer", "hickory")) else 0)
    for o, b in zip(objets, bois):
        o.data.materials.clear()
        o.data.materials.append(armes.MATS["acier_bronze"])
        o.data.materials.append(armes.MATS["noyer"])
        o.data.polygons.foreach_set("material_index", np.full(len(o.data.polygons), b, np.int32))
    bpy.ops.object.select_all(action="DESELECT")
    for o in objets:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objets[0]
    bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.data.transform(Matrix.Rotation(-math.pi / 2, 4, "Y") @ obj.matrix_world)
    obj.matrix_world.identity()
    return obj
