"""Rendus de contrôle : Cycles sur la carte graphique, lumière neutre, vues nommées."""
import math

import bpy
from mathutils import Vector

V = Vector
# azimut (0 = face, 90 = son côté gauche), centre visé, hauteur cadrée (m), largeur/hauteur en pixels
VUES = {
    "face": (0, (0, 0, .95), 2.0, (800, 1400)), "profil_g": (90, (0, 0, .95), 2.0, (800, 1400)), "profil_d": (-90, (0, 0, .95), 2.0, (800, 1400)),
    "dos": (180, (0, 0, .95), 2.0, (800, 1400)), "trois_quarts": (35, (0, 0, .95), 2.0, (800, 1400)), "dos_quarts": (145, (0, 0, .95), 2.0, (800, 1400)),
    "visage": (0, (0, -.03, 1.755), .36, (1000, 1000)), "visage_tq": (38, (0, -.02, 1.755), .36, (1000, 1000)), "visage_tqd": (-38, (0, -.02, 1.755), .36, (1000, 1000)),
    "visage_profil": (90, (0, -.01, 1.755), .36, (1000, 1000)), "visage_dos": (180, (0, 0, 1.755), .36, (1000, 1000)),
    "oeil_g": (-12, (.032, -.08, 1.765), .06, (900, 700)), "oeil_d": (12, (-.032, -.08, 1.765), .06, (900, 700)),
    "yeux": (8, (0, -.08, 1.765), .11, (1200, 700)),
    "main_g": (60, (.42, -.06, .93), .30, (900, 900)), "main_d": (-60, (-.42, -.06, .93), .30, (900, 900)),
    "main_g_face": (0, (.42, -.06, .93), .30, (900, 900)), "main_g_dos": (75, (.42, -.04, .93), .26, (900, 900)),
    "main_d_dos": (-75, (-.42, -.04, .93), .26, (900, 900)), "main_d_face": (0, (-.42, -.06, .93), .30, (900, 900)),
    "main_d_gros": (-115, (-.43, .0, .92), .20, (900, 900)), "main_g_gros": (115, (.43, .0, .92), .20, (900, 900)), "main_g_doigts": (-20, (.43, -.04, .90), .20, (900, 900)),
    "buste": (20, (0, -.05, 1.45), .75, (1000, 1000)), "buste_dos": (160, (0, 0, 1.45), .75, (1000, 1000)), "poches": (15, (0, 0, .95), .75, (1000, 1000)),
    "bottes": (35, (0, -.05, .17), .50, (1100, 900)), "bottes_dos": (150, (0, 0, .17), .50, (1100, 900)), "jambes": (0, (0, 0, .5), .95, (900, 1200)),
    "equipe": (35, (0, .1, 1.05), 2.45, (1000, 1400)), "equipe_dos": (150, (0, .1, 1.05), 2.45, (1000, 1400)), "equipe_face": (0, (0, .1, 1.05), 2.45, (1000, 1400)),
    "chapeau_face": (0, (0, -.01, 1.79), .44, (1000, 1000)), "chapeau_tq": (38, (0, -.01, 1.79), .44, (1000, 1000)), "chapeau_profil": (90, (0, .0, 1.79), .44, (1000, 1000)),
    "yeux_face": (0, (0, -.08, 1.757), .15, (1000, 900)),
    "equipe_profil": (90, (0, .1, 1.05), 2.45, (1000, 1400)),
}


def installe(ech=64):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    p = bpy.context.preferences.addons["cycles"].preferences
    for g in ("OPTIX", "CUDA"):
        try:
            p.compute_device_type = g
            p.get_devices()
            for d in p.devices:
                d.use = d.type != "CPU"
            sc.cycles.device = "GPU"
            break
        except TypeError:
            continue
    sc.cycles.samples = ech
    sc.cycles.use_denoising = True
    sc.cycles.transparent_max_bounces = 48
    w = bpy.data.worlds.new("studio")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.30, .31, .33, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = .75
    col = bpy.data.collections.new("studio")
    sc.collection.children.link(col)
    for nom, e, pos, t in (("cle", 75, (-1.7, -2.6, 2.9), 1.3), ("remplit", 26, (2.4, -1.6, 1.5), 2.0), ("contre", 34, (1.2, 2.4, 2.6), 1.2), ("contre2", 20, (-1.6, 2.2, 1.6), 1.2)):
        l = bpy.data.lights.new(nom, "AREA")
        l.energy, l.size = e, t
        o = bpy.data.objects.new(nom, l)
        col.objects.link(o)
        o.location = pos
        o.rotation_euler = (V((0, 0, 1.1)) - V(pos)).to_track_quat("-Z", "Y").to_euler()
    me = bpy.data.meshes.new("sol")
    me.from_pydata([(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)], [], [(0, 1, 2, 3)])
    m = bpy.data.materials.new("sol_studio")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (.2, .2, .2, 1)
    me.materials.append(m)
    col.objects.link(bpy.data.objects.new("sol", me))
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = .35
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    col.objects.link(cam)
    sc.camera = cam
    return cam


def rend(cam, vue, fichier):
    # gros plans du visage : lumière douce de face, comme sur les planches 07 et 08
    doux = vue.startswith(("visage", "chapeau", "yeux", "oeil"))
    blanc = fichier.stem.endswith("_blanc")
    for n, (e, pos) in {"cle": ((40, (-1.7, -2.4, 2.8)) if doux else (75, (-1.7, -2.6, 2.9))), "remplit": ((44, (2.1, -1.9, 2.2)) if doux else (26, (2.4, -1.6, 1.5))),
                        "contre": ((14 if doux else 34), (1.2, 2.4, 2.6)), "contre2": ((9 if doux else 20), (-1.6, 2.2, 1.6))}.items():
        if doux or not blanc:
            bpy.data.lights[n].energy = e * (1.25 if blanc else 1)
            bpy.data.objects[n].location = pos
            bpy.data.objects[n].rotation_euler = (V((0, 0, 1.7 if doux else 1.1)) - V(pos)).to_track_quat("-Z", "Y").to_euler()
    az, c, h, (lx, ly) = VUES[vue]
    a, c = math.radians(az), V(c)
    dist = max(1.1, h * 3.6)
    cam.location = c + V((math.sin(a) * dist, -math.cos(a) * dist, 0))
    cam.rotation_euler = (math.pi / 2, 0, a)
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = 24
    cam.data.lens = 24 * dist / h
    r = bpy.context.scene.render
    r.resolution_x, r.resolution_y = lx, ly
    r.filepath = str(fichier)
    bpy.ops.render.render(write_still=True)
