"""Cible du calage MetaHuman (chemin « From Custom Mesh ») : tête neutre sans poils, globes compris, et portrait par une caméra connue d'Unreal.
Même convention que tools/perso/portrait_mh.py ; lu par unreal/scripts/tete_mh.py (VC_TETE_DOSSIER = modele/metahuman/calage)."""
import json
import math

import bpy
from mathutils import Matrix

Z, DIST, FOV = 1.70, .60, 40.0


def tout(P, dossier):
    dossier.mkdir(parents=True, exist_ok=True)
    noms = [n for n in ("abel_tete", "abel_oeil_G", "abel_oeil_D") if n in bpy.data.objects]
    L = []
    for n in noms:
        q = bpy.data.objects.new("c_" + n, bpy.data.objects[n].data.copy())
        q.matrix_world = bpy.data.objects[n].matrix_world
        bpy.context.scene.collection.objects.link(q)
        L.append(q)
    bpy.ops.object.select_all(action="DESELECT")
    for q in L:
        q.select_set(True)
    bpy.context.view_layer.objects.active = L[0]
    bpy.ops.object.join()
    t = L[0]
    t.name = "SM_Tete"
    yz = [bpy.data.objects[n] for n in noms[1:]]
    h = sum(sum((o.matrix_world @ v.co).z for v in o.data.vertices) / len(o.data.vertices) for o in yz) / len(yz)
    y0 = sum((t.matrix_world @ v.co).y for v in t.data.vertices) / len(t.data.vertices)
    m = Matrix.Translation((0, -y0, Z - h)) @ t.matrix_world
    t.data.transform(m)
    t.matrix_world = Matrix.Identity(4)
    bpy.ops.export_scene.fbx(filepath=str(dossier / "tete_calage.fbx"), use_selection=True, object_types={"MESH"}, path_mode="STRIP", bake_anim=False)
    sc = bpy.context.scene
    for o in bpy.data.objects:
        if o.type in ("MESH", "CURVES", "CURVE") and o != t:
            o.hide_render = True
    # le portrait garde les cils, sourcils et lampes à leur place : la caméra suit le décalage inverse
    t.data.transform(m.inverted())
    dec = m.inverted().translation
    cam = sc.camera
    cam.data.type, cam.data.sensor_fit = "PERSP", "HORIZONTAL"
    cam.data.sensor_width = 36
    cam.data.angle = math.radians(FOV)
    cam.data.clip_start = .05
    cam.location = (dec.x, dec.y - DIST, dec.z + Z)
    cam.rotation_euler = (math.pi / 2, 0, 0)
    sc.render.resolution_x = sc.render.resolution_y = 1024
    sc.render.filepath = str(dossier / "portrait.png")
    bpy.ops.render.render(write_still=True)
    (dossier / "camera.json").write_text(json.dumps(dict(position_cm=[0, DIST * 100, Z * 100], lacet_deg=-90, fov_deg=FOV, taille=1024)), encoding="utf-8")
    print("PORTRAIT", dossier)
