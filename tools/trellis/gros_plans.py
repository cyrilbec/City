"""blender -b --factory-startup -P gros_plans.py -- modele.glb|.blend sortie.png z_centre champ [azimuts]

Vues orthographiques éclairées doucement (les modèles gris clair saturent avec vues.py), centrées à la hauteur z_centre."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def rend(out, z, champ, azimuts=(0, 45, 90, 180), taille=900):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = sc.render.resolution_y = taille
    sc.view_settings.view_transform = "Standard"
    for o in [o for o in sc.objects if o.type in ("LIGHT", "CAMERA")]:
        bpy.data.objects.remove(o)
    monde = bpy.data.worlds.new("m")
    sc.world = monde
    monde.use_nodes = True
    monde.node_tree.nodes["Background"].inputs[0].default_value = (0.12, 0.12, 0.13, 1)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    cam.data.type, cam.data.ortho_scale = "ORTHO", champ
    sc.collection.objects.link(cam)
    sc.camera = cam
    lampes = []
    for daz, el, force in ((35, 35, 2.2), (-60, 10, 0.7), (160, 35, 1.2)):
        l = bpy.data.objects.new("l", bpy.data.lights.new("l", "SUN"))
        l.data.energy = force
        sc.collection.objects.link(l)
        lampes.append((l, daz, el))
    fichiers = []
    for i, az in enumerate(azimuts):
        a = math.radians(az)
        cam.location = Vector((0, 0, z)) + Vector((math.sin(a), -math.cos(a), 0)) * 6
        cam.rotation_euler = (math.radians(90), 0, a)
        for l, daz, el in lampes:                       # les lampes suivent la caméra
            l.rotation_euler = (math.radians(90 - el), 0, a + math.radians(daz))
        sc.render.filepath = str(Path(out).with_name(f"_g{i}.png"))
        bpy.ops.render.render(write_still=True)
        fichiers.append(sc.render.filepath)
    images = [bpy.data.images.load(f, check_existing=False) for f in fichiers]
    n = len(images)
    p = bpy.data.images.new("p", n * taille, taille, alpha=True)
    px = [0.0] * (n * taille * taille * 4)
    for i, im in enumerate(images):
        s = list(im.pixels)
        for y in range(taille):
            d = (y * n * taille + i * taille) * 4
            px[d:d + taille * 4] = s[y * taille * 4:(y + 1) * taille * 4]
    p.pixels = px
    p.filepath_raw, p.file_format = str(out), "PNG"
    p.save()
    for im in images + [p]:
        bpy.data.images.remove(im)
    for f in fichiers:
        Path(f).unlink()


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=a[0])
    rend(a[1], float(a[2]), float(a[3]), *([tuple(map(float, a[4].split(",")))] if len(a) > 4 else []))
