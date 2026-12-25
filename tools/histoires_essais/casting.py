import bpy, sys, os, math
from pathlib import Path
from mathutils import Vector
SRC = Path("E:/Cities/CityGame/assets/people")
OUT = Path("C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h/casting")
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "TEXTURE"
sc.render.resolution_x, sc.render.resolution_y = 320, 480
cam = bpy.data.cameras.new("c"); cam.type = "ORTHO"
co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co
for d in sorted(SRC.iterdir()):
    fbx = list(d.glob("*.fbx"))
    if not fbx or d.name in ("moves", "gestes", "jpg"): continue
    for o in list(bpy.data.objects):
        if o != co: bpy.data.objects.remove(o)
    bpy.ops.import_scene.fbx(filepath=str(fbx[0]))
    bpy.context.view_layer.update()
    pts = []
    for o in bpy.data.objects:
        if o.type != "MESH": continue
        if any(k in o.name.lower() for k in ("lod", "poly")) and not o.name.lower().endswith("hipoly"): pass
        pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
        for m in o.data.materials:
            if not m or not m.node_tree: continue
            n = m.name.lower()
            key = "head_color" if "head" in n else "opacity_color" if "opac" in n else "body_color"
            tga = list(d.glob(f"*_{key}.tga"))
            if tga:
                t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(tga[0]), check_existing=True)
                m.node_tree.nodes.active = t
    zmin, zmax = min(p.z for p in pts), max(p.z for p in pts)
    H = zmax - zmin
    cam.ortho_scale = H * 1.08
    co.location = (0, -H * 4, zmin + H / 2); co.rotation_euler = (math.radians(90), 0, 0)
    cam.clip_end = H * 20; cam.clip_start = H * 0.05
    sc.render.filepath = str(OUT / f"{d.name}.png")
    bpy.ops.render.render(write_still=True)
