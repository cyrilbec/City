"""Relit les fichiers livrés dans un Blender vide : cotes, os, influences, matières ; planches des LOD et fil de fer.
blender -b --factory-startup -P blender/abel/controle.py -- mesure|lod|fil|glb"""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

D = Path("E:/Cities/personnages/Abel/modele")
M = json.loads((D / "Abel_manifeste.json").read_text(encoding="utf8"))
quoi = sys.argv[sys.argv.index("--") + 1]
HORS = ("ToileCiree", "Cheveux")


def vide():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def lit(piece, lod):
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(D / "fbx" / f"SK_Abel_{piece}_LOD{lod}.fbx"), use_anim=False)
    return [o for o in bpy.data.objects if o not in avant]


def bornes(obs):
    P = [o.matrix_world @ v.co for o in obs if o.type == "MESH" for v in o.data.vertices]
    a, b = Vector(map(min, zip(*P))), Vector(map(max, zip(*P)))
    return [round(x, 3) for x in a], [round(x, 3) for x in b]


def tris(o):
    o.data.calc_loop_triangles()
    return len(o.data.loop_triangles)


def scene(larg, haut, dist, centre, l_px, h_px):
    s = bpy.context.scene
    s.render.engine = "BLENDER_WORKBENCH"
    s.render.resolution_x, s.render.resolution_y = l_px, h_px
    s.display.shading.light, s.display.shading.color_type = "STUDIO", "MATERIAL"
    s.display.shading.show_cavity = True
    c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    c.data.type, c.data.ortho_scale = "ORTHO", larg
    c.location = (centre[0], -dist, centre[1])
    c.rotation_euler = (1.5708, 0, 0)
    s.collection.objects.link(c)
    s.camera = c
    s.world = bpy.data.worlds.new("m")
    s.world.color = (.55, .56, .58)


COUL = {"Mackinaw": (.45, .05, .04, 1), "Drap": (.22, .22, .2, 1), "Cuir": (.12, .07, .05, 1), "Peau": (.55, .33, .25, 1), "Cartes": (.75, .73, .7, 1), "Feutre": (.3, .27, .23, 1), "Foulard": (.15, .28, .42, 1), "Orignal": (.5, .33, .2, 1), "Fourrure": (.3, .22, .16, 1)}


def colore():
    for m in bpy.data.materials:
        m.diffuse_color = next((c for k, c in COUL.items() if k.lower() in m.name.lower()), (.4, .33, .25, 1))


ok = True
if quoi == "mesure":
    ref = None
    for p, L in M["composants"].items():
        for m in L:
            if m["lod"] not in (0, 3, 7):
                continue
            vide()
            obs = lit(p, m["lod"])
            me = [o for o in obs if o.type == "MESH"]
            rig = [o for o in obs if o.type == "ARMATURE"]
            os_ = sorted(b.name for b in rig[0].data.bones)
            ref = ref or os_
            inf = max(len([g for g in v.groups if g.weight > 0]) for v in me[0].data.vertices)
            nus = sum(not v.groups for v in me[0].data.vertices)
            t = sum(tris(o) for o in me)
            bon = t == m["triangles"] and os_ == ref and nus == 0 and inf <= 8 and bool(me[0].data.uv_layers)
            ok &= bon
            print("FBX", p, m["lod"], t, "ok" if bon else "ECART", "bornes", *bornes(me), "os", len(os_), "inf", inf, "sans os", nus)
elif quoi == "glb":
    for n in ("Abel_base", "Abel_equipe"):
        vide()
        bpy.ops.import_scene.gltf(filepath=str(D / "glb" / f"{n}.glb"))
        me = [o for o in bpy.data.objects if o.type == "MESH" and o.users_collection and "Icosphere" not in o.name]
        sans = [m.name for m in bpy.data.materials if m.use_nodes and not any(x.type == "TEX_IMAGE" for x in m.node_tree.nodes)]
        print("GLB", n, sum(tris(o) for o in me), "bornes", *bornes(me), "images", len(bpy.data.images), "matières", len(bpy.data.materials), "sans image", sans, "attaches", len([o for o in bpy.data.objects if o.name.startswith("SOCKET")]))
elif quoi in ("lod", "fil"):
    vide()
    for lod in (range(8) if quoi == "lod" else (0, 1)):
        for p in M["composants"]:
            if p in HORS:
                continue
            for o in lit(p, lod):
                if o.type == "ARMATURE":
                    o.hide_render = True
                    o.location.x += lod * 1.25
                elif quoi == "fil":
                    o.color = (.1, .1, .1, 1)
                    w = o.copy()
                    w.modifiers.clear()
                    w.data = o.data.copy()
                    bpy.context.scene.collection.objects.link(w)
                    x = w.modifiers.new("fil", "WIREFRAME")
                    x.thickness, x.use_replace, x.offset = .0006, True, 1
                    x.use_even_offset = False
                    w.data.materials.clear()
                    k = bpy.data.materials.get("fil") or bpy.data.materials.new("fil")
                    w.data.materials.append(k)
    colore()
    if quoi == "lod":
        scene(10.1, 0, 10, (4.38, 1.0), 3200, 700)
        bpy.context.scene.render.filepath = str(D / "controle" / "LOD_0_a_7.png")
        bpy.ops.render.render(write_still=True)
    else:
        bpy.data.materials["fil"].diffuse_color = (.02, .02, .02, 1)
        scene(2.5, 0, 10, (.62, 1.0), 2600, 2150)
        bpy.context.scene.render.filepath = str(D / "controle" / "fil_de_fer_LOD0_LOD1.png")
        bpy.ops.render.render(write_still=True)
print("CONTROLE", quoi, "ok" if ok else "ECART")
