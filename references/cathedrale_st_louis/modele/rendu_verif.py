"""Rendus Workbench de verification de la coque (brouillon).

Usage :
  blender -b modele/phase1_coque.blend --python modele/rendu_verif.py
Images enregistrees dans modele/verif/. Ne modifie pas le .blend (pas de sauvegarde).
"""
import bpy
import bmesh
import math
import os

from mathutils import Vector

ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(ICI, "verif")
os.makedirs(SORTIE, exist_ok=True)

sc = bpy.context.scene
try:
    sc.render.engine = "BLENDER_WORKBENCH"
except TypeError as err:          # le message liste les moteurs valides
    print("[verif] moteur :", err)
    raise
sh = sc.display.shading
sh.light = "STUDIO"
sh.color_type = "MATERIAL"
sh.show_cavity = True
sh.show_object_outline = True
sh.show_backface_culling = False
sc.render.film_transparent = False
sc.render.image_settings.file_format = "PNG"

D = math.radians


def lignes_coupe(nom, co, no, rayon=0.06):
    """Trait de coupe rouge : intersection des maillages COQ_ avec le plan (co, no)."""
    cu = bpy.data.curves.new(nom, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = rayon
    for ob in [o for o in sc.objects if o.type == "MESH" and o.name.startswith("COQ_")]:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.transform(ob.matrix_world)
        res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                                     plane_co=co, plane_no=no)
        for e in [g for g in res["geom_cut"] if isinstance(g, bmesh.types.BMEdge)]:
            sp = cu.splines.new("POLY")
            sp.points.add(1)
            for k, v in enumerate(e.verts):
                sp.points[k].co = (*v.co, 1.0)
        bm.free()
    mat = bpy.data.materials.new(nom)
    mat.diffuse_color = (0.85, 0.05, 0.05, 1.0)
    cu.materials.append(mat)
    ob = bpy.data.objects.new(nom, cu)
    sc.collection.objects.link(ob)
    return ob


def retirer(ob):
    bpy.data.objects.remove(ob, do_unlink=True)


def rendu(nom, loc, rot_deg=None, ortho=None, focale=None, clip=(0.05, 500), res=(1600, 1000), cible=None):
    """rot_deg : angles d'Euler (degres) ; ou cible : point vise (camera droite, sans roulis)."""
    cam_data = bpy.data.cameras.new(nom)
    if ortho:
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = ortho
    else:
        cam_data.lens = focale
    cam_data.clip_start, cam_data.clip_end = clip
    cam = bpy.data.objects.new(nom, cam_data)
    sc.collection.objects.link(cam)
    cam.location = loc
    if cible is not None:
        cam.rotation_euler = (Vector(cible) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    else:
        cam.rotation_euler = tuple(D(a) for a in rot_deg)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = os.path.join(SORTIE, nom + ".png")
    bpy.ops.render.render(write_still=True)
    print("[verif]", sc.render.filepath)


# 1. Plan : coupe horizontale a z = 8 m (au-dessus des galeries), vue de dessus ; trait de coupe rouge
c = lignes_coupe("coupe_z8", (0, 0, 8.0), (0, 0, 1))
rendu("01_plan_coupe_z8", (0, 31, 60), (0, 0, 0), ortho=68, clip=(51.8, 200), res=(1000, 1600))
retirer(c)
# 2. Coupe transversale a y = 31,875 (milieu de travee : lunette et fenetre haute), regard vers le sanctuaire ; trait de coupe rouge
c = lignes_coupe("coupe_y31.875", (0, 31.875, 0), (0, 1, 0))
rendu("02_coupe_transversale_y31.9", (0, -40, 11.5), (90, 0, 0), ortho=28, clip=(71.675, 300), res=(1400, 1400))
retirer(c)
# 3. Coupe longitudinale sur l'axe (x = 0), regard vers +X : elevation droite ; trait de coupe rouge
c = lignes_coupe("coupe_x0", (0, 0, 0), (1, 0, 0))
rendu("03_coupe_longitudinale", (-60, 31, 11.5), (90, 0, -90), ortho=66, clip=(59.8, 300), res=(1800, 700))
retirer(c)
# 4. Vue axiale depuis l'entree, a hauteur d'oeil, regard horizontal vers le sanctuaire
rendu("04_vue_axiale_entree", (0, 1.0, 1.7), (90, 0, 0), focale=18)
# 5. Perspective depuis la nef (cadrage de St._Louis_Cathedral,_New_Orleans_Sanctuary_and_Galleries.jpg)
rendu("05_persp_nef_vers_sanctuaire", (0, 9.0, 1.7), (90 + 22, 0, 0), focale=13, res=(1920, 1285))
# 6. Perspective vers l'orgue (cadrage de Saint_Louis_Cathedral,_New_Orleans,_November_2025_-_15.jpg) :
#    camera sur l'axe, visee vers le haut du buffet d'orgue (point vise plutot qu'angles d'Euler)
rendu("06_persp_nef_vers_orgue", (0.0, 30.0, 1.7), focale=17, res=(1920, 1446), cible=(0.0, 0.0, 11.0))
