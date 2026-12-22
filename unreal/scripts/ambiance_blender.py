"""Maillages de l'ambiance (étape `ambiance`, voir ambiance.py) : écrit les FBX de out/<ville>/unreal/ambiance/.

    blender.exe -b --factory-startup --python-exit-code 1 -P unreal/scripts/ambiance_blender.py -- <dossier> [--apercu image.png]

Conventions lues par les matériaux d'ambiance.py (repère local d'Unreal : x = x de Blender, y = -y, z = z ; cm ; v d'Unreal = 1 - v de Blender) :
  particules : un quadrilatère par grain, UV0 = coin (0..1), UV1 = (hasard du grain, genre) ; les grains plats au sol sont dans le plan XY, les autres
  dans le plan XZ ; le matériau retrouve le centre du grain (coin connu, côté connu) et le déplace.
  ventilateur, girouette, libellule : UV1.x = partie mobile (0 fixe, 1 pale ou flèche, 2 à 5 ailes), UV1.y = teinte.
Tirages à graine fixe.
"""
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DOSSIER = Path(ARGS[0])
DOSSIER.mkdir(parents=True, exist_ok=True)

# nom -> côté du grain au repos (m) : à garder d'accord avec ambiance.py (COTE)
COTE = {"litiere": 0.08, "poussiere": 0.008, "insectes": 0.012, "vapeur": 0.30, "goutte": 0.03, "bulles": 0.06, "tache": 0.30}


class M:
    def __init__(s, nom):
        s.nom = nom
        s.bm = bmesh.new()
        s.u0 = s.bm.loops.layers.uv.new("UVMap")
        s.u1 = s.bm.loops.layers.uv.new("UV1")

    def face(s, pts, uvs, u1):
        vs = [s.bm.verts.new(p) for p in pts]
        f = s.bm.faces.new(vs)
        for lo, uv in zip(f.loops, uvs):
            lo[s.u0].uv = uv
            lo[s.u1].uv = (u1[0], 1.0 - u1[1])          # l'import FBX retourne v : le matériau lit directement (hasard, genre)
        return f

    def grain(s, c, cote, u1, plat=False):
        h = cote / 2
        x, y, z = c
        coins = ((-h, -h), (h, -h), (h, h), (-h, h))
        pts = [(x + a, y + b, z) if plat else (x + a, y, z + b) for a, b in coins]
        s.face(pts, ((0, 0), (1, 0), (1, 1), (0, 1)), u1)

    def prisme(s, bas, haut, r0, r1, n, u1):
        """Tronc de cône d'axe vertical, de z = bas à z = haut (rayons r0, r1), bouchons compris."""
        a = [(r0 * math.cos(2 * math.pi * k / n), r0 * math.sin(2 * math.pi * k / n), bas) for k in range(n)]
        b = [(r1 * math.cos(2 * math.pi * k / n), r1 * math.sin(2 * math.pi * k / n), haut) for k in range(n)]
        for k in range(n):
            j = (k + 1) % n
            s.face((a[k], a[j], b[j], b[k]), ((k / n, 0), ((k + 1) / n, 0), ((k + 1) / n, 1), (k / n, 1)), u1)
        s.face(tuple(reversed(a)), [(0, 0)] * n, u1)
        s.face(tuple(b), [(0, 0)] * n, u1)

    def boite(s, c, d, u1, rot_z=0.0, roulis=0.0):
        """Pavé de centre c et dimensions d, tourné de `roulis` autour de son axe x puis de `rot_z` autour de z (axe du monde)."""
        def p(i, j, k):
            v = Vector(((i - 0.5) * d[0], (j - 0.5) * d[1], (k - 0.5) * d[2]))
            cr, sr = math.cos(roulis), math.sin(roulis)
            v = Vector((v.x, v.y * cr - v.z * sr, v.y * sr + v.z * cr)) + Vector(c)
            cz, sz = math.cos(rot_z), math.sin(rot_z)
            return (v.x * cz - v.y * sz, v.x * sz + v.y * cz, v.z)
        for q in (((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)), ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)),
                  ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)), ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1))):
            s.face([p(*t) for t in q], ((0, 0), (1, 0), (1, 1), (0, 1)), u1)

    def ecrit(s):
        me = bpy.data.meshes.new("SM_Amb_" + s.nom)
        s.bm.to_mesh(me)
        s.bm.free()
        ob = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(ob)
        mat = bpy.data.materials.new("amb_" + s.nom)
        me.materials.append(mat)
        for o in bpy.context.scene.collection.objects:
            o.select_set(o is ob)
        bpy.ops.export_scene.fbx(filepath=str(DOSSIER / f"SM_Amb_{s.nom}.fbx"), use_selection=True, global_scale=1.0, apply_unit_scale=True,
                                 apply_scale_options="FBX_SCALE_NONE", object_types={"MESH"}, mesh_smooth_type="FACE", use_triangles=True,
                                 add_leaf_bones=False, bake_anim=False, axis_forward="-Y", axis_up="Z")
        return ob


def litiere():
    # 36 débris sur une bande de trottoir de 4 m x 1,2 m : feuilles mortes surtout, quelques confettis et de rares papiers
    r = random.Random(11)
    m = M("litiere")
    for k in range(36):
        genre = 0.2 if k < 24 else (0.7 if k < 32 else 0.95)
        m.grain((r.uniform(-2.0, 2.0), r.triangular(-0.6, 0.6, r.choice((-0.45, 0.45))), 0.006 + r.random() * 0.004), COTE["litiere"], (r.random(), genre), plat=True)
    return m


def nuage(nom, n, boite, graine):
    r = random.Random(graine)
    m = M(nom)
    (x0, x1), (y0, y1), (z0, z1) = boite
    for _ in range(n):
        m.grain((r.uniform(x0, x1), r.uniform(y0, y1), r.uniform(z0, z1)), COTE[nom], (r.random(), r.random()))
    return m


def vapeur():
    # colonne de 14 bouffées : le matériau les fait monter de 0 à 2 m ; les quadrilatères au repos couvrent la boîte englobante
    m = M("vapeur")
    r = random.Random(17)
    for k in range(14):
        m.grain((r.uniform(-0.15, 0.15), r.uniform(-0.15, 0.15), 2.2 * k / 13), COTE["vapeur"], (k / 14.0, r.random()))
    return m


def goutte():
    m = M("goutte")
    m.grain((0.0, 0.0, 0.0), COTE["goutte"], (0.5, 0.0))
    return m


def tache():
    m = M("tache")
    m.grain((0.0, 0.0, 0.004), COTE["tache"], (0.5, 0.0), plat=True)
    return m


def ventilateur():
    """Ventilateur de plafond de galerie : origine au plafond, pales à 45 cm dessous, rayon 66 cm."""
    m = M("ventilateur")
    m.prisme(-0.03, 0.0, 0.08, 0.08, 14, (0, 0.0))
    m.prisme(-0.36, -0.03, 0.013, 0.013, 8, (0, 0.0))
    m.prisme(-0.50, -0.36, 0.095, 0.11, 16, (0, 0.0))
    m.prisme(-0.56, -0.50, 0.05, 0.095, 16, (0, 0.5))
    for k in range(5):
        a = 2 * math.pi * k / 5
        m.boite((0.17, 0.0, -0.445), (0.16, 0.035, 0.008), (1, 0.0), rot_z=a)                  # patte de laiton
        m.boite((0.44, 0.0, -0.445), (0.44, 0.13, 0.009), (1, 1.0), rot_z=a, roulis=0.2)       # pale en bois
    return m


def girouette():
    """Girouette de toit : mât avec croix des vents (fixe), flèche à empennage (tourne)."""
    m = M("girouette")
    m.prisme(0.0, 0.85, 0.014, 0.010, 8, (0, 0.0))
    m.prisme(0.85, 0.90, 0.028, 0.004, 8, (0, 0.0))
    for a in (0.0, math.pi / 2):
        m.boite((0.0, 0.0, 0.50), (0.44, 0.012, 0.012), (0, 0.0), rot_z=a)
    m.boite((0.0, 0.0, 0.72), (0.62, 0.014, 0.014), (1, 0.0))
    m.face([(0.30, 0, 0.67), (0.43, 0, 0.72), (0.30, 0, 0.77)], [(0, 0)] * 3, (1, 0.0))        # pointe
    m.face([(-0.14, 0, 0.72), (-0.34, 0, 0.63), (-0.44, 0, 0.63), (-0.36, 0, 0.72), (-0.44, 0, 0.82), (-0.34, 0, 0.82)], [(0, 0)] * 6, (1, 0.0))
    return m


def libellule():
    """Libellule de 7 cm, tête vers +x : corps fixe (UV1.x 0), quatre ailes (UV1.x 2 à 5)."""
    m = M("libellule")
    m.boite((-0.022, 0, 0), (0.044, 0.004, 0.004), (0, 0.0))
    m.boite((0.006, 0, 0.001), (0.018, 0.009, 0.009), (0, 0.5))
    m.boite((0.020, 0, 0.001), (0.009, 0.011, 0.008), (0, 1.0))
    for i, (x, cote) in enumerate(((0.010, 1), (0.010, -1), (-0.001, 1), (-0.001, -1))):
        pts = [(x - 0.004, 0.003 * cote, 0.006), (x + 0.004, 0.003 * cote, 0.006), (x + 0.003, 0.040 * cote, 0.006), (x - 0.006, 0.038 * cote, 0.006)]
        m.face(pts, ((0, 0), (1, 0), (1, 1), (0, 1)), (2 + i, 0.0))
    return m


bpy.ops.wm.read_factory_settings(use_empty=True)
pieces = [litiere(), nuage("poussiere", 160, ((-2.5, 2.5), (-2.5, 2.5), (0.0, 3.2)), 13), nuage("insectes", 16, ((-0.45, 0.45), (-0.45, 0.45), (-0.35, 0.35)), 19),
          vapeur(), goutte(), tache(), nuage("bulles", 30, ((-1.6, 1.6), (-1.6, 1.6), (-0.6, 1.8)), 23), ventilateur(), girouette(), libellule()]
objets = [p.ecrit() for p in pieces]
for o in objets:
    bb = [Vector(c) for c in o.bound_box]
    d = [max(v[i] for v in bb) - min(v[i] for v in bb) for i in range(3)]
    print(f"[ambiance] {o.name} : {len(o.data.polygons)} faces, boîte {d[0]:.2f} x {d[1]:.2f} x {d[2]:.2f} m")

if "--apercu" in ARGS:                          # planche des trois objets solides, pour les regarder (moteur de rendu matériel)
    garde = ("SM_Amb_ventilateur", "SM_Amb_girouette", "SM_Amb_libellule")
    sc = bpy.context.scene
    for o in objets:
        o.hide_render = o.name not in garde
        o.location = {"SM_Amb_ventilateur": (-1.0, 0, 0.8), "SM_Amb_girouette": (0.45, 0, 0.0), "SM_Amb_libellule": (1.4, 0, 0.5)}.get(o.name, (0, 0, 0))
        if o.name == "SM_Amb_libellule":
            o.scale = (8, 8, 8)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type, cam.data.ortho_scale = "ORTHO", 3.7
    cam.location = (0.1, -5, 3.0)
    cam.rotation_euler = (math.radians(62), 0, 0)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = 1500, 800
    sc.display.shading.light = "STUDIO"
    sc.display.shading.show_cavity = True
    sc.render.filepath = ARGS[ARGS.index("--apercu") + 1]
    bpy.ops.render.render(write_still=True)
