"""Prépare le calage MetaHuman d'une tête TRELLIS : FBX pour Unreal et portrait de face avec la caméra connue d'Unreal.

    blender -b --factory-startup --python-exit-code 1 -P tools/perso/portrait_mh.py -- <tete.glb> <dossier de sortie>

Écrit tete.fbx (entière), tete_calage.fbx (celle du calage), portrait.png et camera.json. La tête regarde -y dans Blender, donc +y dans Unreal ; la caméra Unreal
(cm, lacet -90) est à (0, distance, hauteur des yeux)."""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commun as C  # noqa: E402

Z, DIST, FOV = 1.70, 0.60, 40.0

src, sortie = sys.argv[sys.argv.index("--") + 1:]
sortie = Path(sortie)
sortie.mkdir(parents=True, exist_ok=True)
C.vide()
obj = C.importe(src)
obj.name = "SM_Tete"
lo, hi = C.boite([obj])
obj.data.transform(__import__("mathutils").Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, Z - (lo.z + hi.z) / 2)))
obj.data.update()
bpy.ops.export_scene.fbx(filepath=str(sortie / "tete.fbx"), use_selection=False, object_types={"MESH"}, path_mode="STRIP")

# maillage du calage : une seule paroi (TRELLIS en laisse à l'intérieur, la bouche sort alors cassée), 80 000 triangles, col ouvert
leger = obj.copy()
leger.data = obj.data.copy()
sc_ = bpy.context.scene
sc_.collection.objects.link(leger)
C.nettoie(leger, "tete")
r = leger.modifiers.new("voxel", "REMESH")             # une seule paroi fermée : TRELLIS en laisse à l'intérieur
r.mode, r.voxel_size = "VOXEL", .0012
C.actif(leger)
bpy.ops.object.modifier_apply(modifier=r.name)
C.nettoie(leger, "tete")                                # ne garde que les grands morceaux
bm = bmesh.new()
bm.from_mesh(leger.data)
bm.verts.index_update()
vu, ilots = set(), []
for v0 in bm.verts:
    if v0.index in vu:
        continue
    pile, ilot = [v0], []
    vu.add(v0.index)
    while pile:
        v = pile.pop()
        ilot.append(v)
        for e in v.link_edges:
            w = e.other_vert(v)
            if w.index not in vu:
                vu.add(w.index)
                pile.append(w)
    ilots.append(ilot)
ilots.sort(key=len)
print("ILOTS", [len(i) for i in ilots[::-1][:5]])
bmesh.ops.delete(bm, geom=[v for i in ilots[:-1] for v in i], context="VERTS")
bm.to_mesh(leger.data)
bm.free()
m = leger.modifiers.new("dec", "DECIMATE")
m.ratio = 40000 / max(1, len(leger.data.polygons))
C.actif(leger)
bpy.ops.object.modifier_apply(modifier=m.name)
bm = bmesh.new()
bm.from_mesh(leger.data)
bas = min(v.co.z for v in bm.verts)
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().z < bas + .012 and f.normal.z < -.8], context="FACES")
bm.to_mesh(leger.data)
bm.free()
bpy.ops.export_scene.fbx(filepath=str(sortie / "tete_calage.fbx"), use_selection=True, object_types={"MESH"}, path_mode="STRIP")
bpy.data.objects.remove(leger)

sc, cam = C.studio()
cam.data.type = "PERSP"
cam.data.sensor_fit = "HORIZONTAL"
cam.data.angle = math.radians(FOV)
cam.location = (0, -DIST, Z)
cam.rotation_euler = (math.radians(90), 0, 0)
cam.data.clip_start = .05
sc.render.resolution_x = sc.render.resolution_y = 1024
sc.render.filepath = str(sortie / "portrait.png")
bpy.ops.render.render(write_still=True)
(sortie / "camera.json").write_text(json.dumps(dict(position_cm=[0, DIST * 100, Z * 100], lacet_deg=-90, fov_deg=FOV, taille=1024)), encoding="utf-8")
print("PORTRAIT", sortie)
