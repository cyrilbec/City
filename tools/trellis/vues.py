"""blender -b --factory-startup -P vues.py -- modele.glb sortie.png : quatre vues côte à côte."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

src, out = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
mailles = [o for o in bpy.context.scene.objects if o.type == "MESH"]
coins = [o.matrix_world @ Vector(c) for o in mailles for c in o.bound_box]
bas = Vector(map(min, zip(*coins)))
haut = Vector(map(max, zip(*coins)))
centre, taille = (bas + haut) / 2, max(haut - bas)

sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x = sc.render.resolution_y = 700
sc.view_settings.view_transform = "Standard"
monde = bpy.data.worlds.new("m")
sc.world = monde
monde.use_nodes = True
monde.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.35, 0.36, 1)
for az, el, force in ((35, 40, 7.0), (-60, 20, 3.5), (160, 35, 4.0)):
    l = bpy.data.objects.new("l", bpy.data.lights.new("l", "SUN"))
    l.data.energy = force
    l.rotation_euler = (math.radians(90 - el), 0, math.radians(az))
    sc.collection.objects.link(l)
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
cam.data.type = "ORTHO"
cam.data.ortho_scale = taille * 1.15
sc.collection.objects.link(cam)
sc.camera = cam
tuiles = []
for i, az in enumerate((0, 45, 90, 180)):
    a = math.radians(az)
    d = Vector((math.sin(a), -math.cos(a), 0))
    cam.location = centre + d * taille * 3
    cam.rotation_euler = (math.radians(90), 0, a)
    sc.render.filepath = str(Path(out).with_name(f"_vue{i}.png"))
    bpy.ops.render.render(write_still=True)
    tuiles.append(bpy.data.images.load(sc.render.filepath))

planche = bpy.data.images.new("p", 2800, 700, alpha=True)
px = [0.0] * (2800 * 700 * 4)
for i, im in enumerate(tuiles):
    src_px = list(im.pixels)
    for y in range(700):
        deb = (y * 2800 + i * 700) * 4
        px[deb:deb + 2800] = src_px[y * 2800:(y + 1) * 2800]
planche.pixels = px
planche.filepath_raw = out
planche.file_format = "PNG"
planche.save()
