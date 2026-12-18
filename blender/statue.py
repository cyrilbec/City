"""Statue équestre d'Andrew Jackson, d'après la numérisation de la statuette de Clark Mills (Smithsonian, CC0).

La statuette reprend la composition de la statue, mais la queue, les jarrets et le bicorne y sont un peu
redressés pour la fonte. On recale donc le maillage sur la photographie de la place.
"""
import math

import bpy
import numpy as np

from materials import N
from photo import ASSETS

SCAN = ASSETS / "statue" / "jackson.glb"


def bronze(src):
    """Bronze patiné : la matière suit les creux et l'usure relevés par la numérisation."""
    img = {}
    for n in src.node_tree.nodes:
        if n.type == "TEX_IMAGE":
            to = n.outputs[0].links[0].to_node.type if n.outputs[0].links else ""
            img["nor" if to in ("NORMAL_MAP", "SEPARATE_COLOR") and "nor" not in img else "col" if to not in ("NORMAL_MAP", "SEPARATE_COLOR") else "x"] = n.image
    n = N("bronze_statue")
    p = n.pos()
    uv = n.uv()
    t = n.new("ShaderNodeTexImage", image=img["col"])
    n.set(t.inputs["Vector"], uv)
    lum = n.new("ShaderNodeRGBToBW")
    n.set(lum.inputs[0], t.outputs[0])
    wear = n.ramp(lum.outputs[0], .01, .06)
    col = n.mix(wear, (.034, .029, .023), (.15, .112, .078))
    # coulures vert-de-gris là où la pluie s'attarde
    geo = n.new("ShaderNodeNewGeometry")
    up = n.ramp(n.sep(geo.outputs["Normal"], 2), .1, .9)
    drip = n.ramp(n.noise(n.scale(p, (9, 9, .9)), 1.2, 6, .65), .5, .72)
    col = n.mix(n.math("MULTIPLY", drip, .55), col, (.05, .075, .06))
    col = n.mix(n.math("MULTIPLY", up, n.ramp(n.noise(p, 3., 6, .7), .4, .7, 0, .6)), col, (.12, .125, .1))
    nor = None
    if "nor" in img:
        img["nor"].colorspace_settings.name = "Non-Color"
        q = n.new("ShaderNodeTexImage", image=img["nor"])
        n.set(q.inputs["Vector"], uv)
        nm = n.new("ShaderNodeNormalMap")
        n.set(nm.inputs["Color"], q.outputs[0])
        nor = nm.outputs[0]
    bp = n.new("ShaderNodeBump")
    n.set(bp.inputs["Height"], n.noise(p, 60, 5, .7))
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = .2, .006
    if nor:
        n.set(bp.inputs["Normal"], nor)
    n.out(col, n.ramp(n.noise(p, 7, 5), .3, .7, .46, .66), bp.outputs[0], Metallic=.45)
    return n.m


def scanned_statue(coll):
    """Renvoie l'objet statue : x vers la droite du visiteur, y vers le fond, z depuis le sommet du socle."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(SCAN))
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    ob = next(o for o in new if o.type == "MESH")
    me = ob.data
    me.transform(ob.matrix_world)
    ob.parent = None
    ob.matrix_world.identity()
    for o in new:
        if o != ob:
            bpy.data.objects.remove(o)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    c = co.reshape(-1, 3).astype(float)
    # repère de la photo : 110 pixels par mètre, (X, Y) lus sur l'image de la statue réelle
    X = 235 + (261.5 + c[:, 1] / 1.351 - 150) * 1.327
    Y = 145 + (261.5 - c[:, 2] / 1.351 - 127) * 1.327
    ys = np.arange(-200, 900.)
    f = np.interp(ys, [-200, 290, 373, 457, 510, 900], [-200, 290, 350, 431, 470, 860])
    f = np.convolve(np.pad(f, 20, "reflect", reflect_type="odd"), np.hanning(43)[1:-1] / np.hanning(43).sum(), "valid")
    Y = np.interp(Y, ys, f)
    w = np.clip((X - 512) / 60, 0, 1)                       # la queue se relève
    w = w * w * (3 - 2 * w)
    a = -math.radians(7.6) * w
    dx, dy = X - 520, Y - 290
    X, Y = 520 + dx * np.cos(a) - dy * np.sin(a), 290 + dx * np.sin(a) + dy * np.cos(a)
    s, d, z = (X - 400) / 110, -c[:, 0] * 1.327 / 1.351 / 110, (470 - Y) / 110
    me.vertices.foreach_set("co", np.stack([s, d, z], 1).astype(np.float32).ravel())
    # le rocher de la statuette disparaît : le vrai socle est fait de moellons
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -.07], context="VERTS")
    bm.to_mesh(me)
    bm.free()
    if "custom_normal" in me.attributes:
        me.attributes.remove(me.attributes["custom_normal"])
    me.shade_smooth()
    me.materials[0] = bronze(me.materials[0])
    ob.name = me.name = "statue_jackson"
    for k in list(ob.users_collection):
        k.objects.unlink(ob)
    coll.objects.link(ob)
    return ob
