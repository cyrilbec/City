"""Essais de déformation : bras levés, coudes pliés, accroupi, grand pas. Rend les images."""
import math

import bpy
from mathutils import Quaternion, Vector

import studio

# os : (axe du monde, degrés)
POSES = {"bras_leves": {"upperarm_l": ("Y", -85), "upperarm_r": ("Y", 85)},
         "coudes": {"lowerarm_l": ("X", -80), "lowerarm_r": ("X", -80), "head": ("Z", 30)},
         "accroupi": {"thigh_l": ("X", -75), "thigh_r": ("X", -75), "calf_l": ("X", 95), "calf_r": ("X", 95), "spine_01": ("X", 15)},
         "grand_pas": {"thigh_l": ("X", -35), "calf_l": ("X", 15), "thigh_r": ("X", 25), "calf_r": ("X", 20), "upperarm_l": ("X", 25), "upperarm_r": ("X", -25)}}


def pose(rig, d):
    for b in rig.pose.bones:
        b.rotation_mode = "QUATERNION"
        b.matrix_basis.identity()
    for os_, (axe, deg) in d.items():
        b = rig.pose.bones[os_]
        m = b.bone.matrix_local.to_quaternion()
        q = Quaternion({"X": Vector((1, 0, 0)), "Y": Vector((0, 1, 0)), "Z": Vector((0, 0, 1))}[axe], math.radians(deg))
        b.rotation_quaternion = m.inverted() @ q @ m
    bpy.context.view_layer.update()


def anime(P, chemin):
    """Animation d'amplitude (essai A07) : neutre, puis chaque pose tenue, et retour. Bassin abaissé pour garder un pied au sol. 30 images/s, centimètres."""
    from mathutils import Matrix
    rig = P["rig"]
    sc = bpy.context.scene
    sc.render.fps = 30
    pieds = [b for b in rig.pose.bones if b.name in ("ball_l", "ball_r", "foot_l", "foot_r")]
    bas0 = {b.name: b.bone.head_local.z for b in pieds}
    vus = sorted({o for d in POSES.values() for o in d})
    bassin = rig.pose.bones["pelvis"]

    def cle(f):
        for o in vus:
            rig.pose.bones[o].keyframe_insert("rotation_quaternion", frame=f)
        bassin.keyframe_insert("location", frame=f)
    f = 0
    pose(rig, {})
    cle(f)
    for nom, d in POSES.items():
        pose(rig, d)
        dz = -min(b.head.z - bas0[b.name] for b in pieds)
        bassin.location = bassin.bone.matrix_local.to_quaternion().inverted() @ Vector((0, 0, dz * 100))
        cle(f + 25)
        cle(f + 45)
        f += 70
        pose(rig, {})
        cle(f)
    sc.frame_start, sc.frame_end = 0, f
    us = sc.unit_settings
    bpy.ops.object.select_all(action="DESELECT")
    rig.hide_viewport = False
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    rig.data.transform(Matrix.Scale(100, 4))
    us.scale_length = .01
    rig.data.update_tag()                                               # sinon la pose est cuite avec les os encore en mètres
    bpy.context.view_layer.update()
    print("BASSIN cm", [round(x, 2) for x in rig.evaluated_get(bpy.context.evaluated_depsgraph_get()).pose.bones["pelvis"].head])
    vieux, rig.name = rig.name, "Armature"
    bpy.ops.export_scene.fbx(filepath=str(chemin), use_selection=True, object_types={"ARMATURE"}, add_leaf_bones=False, bake_anim=True, bake_anim_use_nla_strips=False,
                             bake_anim_use_all_actions=False, bake_anim_simplify_factor=0, use_armature_deform_only=False, axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_NONE")
    us.scale_length = 1
    rig.name = vieux
    rig.data.transform(Matrix.Scale(.01, 4))
    rig.animation_data_clear()
    pose(rig, {})
    print("ANIM", chemin, f + 1, "images")


def tout(P, cam, dossier, passe):
    rig = P["rig"]
    for nom, d in POSES.items():
        pose(rig, d)
        for v in ("trois_quarts", "dos_quarts"):
            studio.rend(cam, v, dossier / f"p{passe}_{nom}_{v}.png")
