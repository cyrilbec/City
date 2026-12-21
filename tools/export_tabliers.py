"""Serveurs des terrasses (chantier M7) : personnages Rocketbox avec un long tablier de service fondu dans le maillage.

blender -b --factory-startup -P tools/export_tabliers.py -- [<dossier des passants>]      (une minute ; défaut : out/vieux_carre/passants)

Pour chaque personnage de SERVEURS, la variante v0 (même silhouette, même visage que SK_<nom>_v0.fbx) reçoit un tablier noir noué à la taille,
de la ceinture au-dessous du genou : une nappe (12 x 10 carreaux) tendue devant le corps, au plus près de la surface du ventre et des cuisses,
droite entre les jambes, avec ses poids d'os recopiés sur les sommets du corps les plus proches (elle suit le bassin et les cuisses quand le
personnage marche), une face arrière et un ourlet. Écrit Personnages/<nom>/SK_<nom>_tablier.fbx (même squelette que les autres personnages) ;
foule.py l'importe en SKM_<nom>_tablier (étape `metiers` de vivant.py) et le donne aux serveurs. Demande assets/people (Rocketbox).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path += [str(ROOT / "blender"), str(ROOT)]

import bpy  # noqa: E402
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402
from mathutils.kdtree import KDTree  # noqa: E402

import passants as P  # noqa: E402

SERVEURS = ("Male_Adult_14", "Male_Adult_16", "Female_Adult_01", "Female_Adult_15")    # chemise ou corsage, sans accessoire en v0
COULEUR = "1c1c1e"                    # noir de service (sRGB) : emplacement M_acc_tablier_<hex>, couleur unie dans Unreal
COLS, LIGNES = 12, 10


def fbx(path, objs):
    """Mêmes réglages que tools/export_passants.py (fbx)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    kw = dict(filepath=str(path), use_selection=True, object_types={"ARMATURE", "MESH"}, apply_scale_options="FBX_SCALE_ALL", add_leaf_bones=False,
              use_armature_deform_only=False, bake_anim=False, path_mode="RELATIVE", colors_type="LINEAR", primary_bone_axis="Y", secondary_bone_axis="X",
              mesh_smooth_type="FACE")
    ok = bpy.ops.export_scene.fbx.get_rna_type().properties.keys()
    bpy.ops.export_scene.fbx(**{k: v for k, v in kw.items() if k in ok})


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.actions):
        for d in list(coll):
            coll.remove(d)


def tablier(mesh, rig):
    """Ajoute le tablier au maillage `mesh` (repère du monde, au repos, personnage face à -y)."""
    bones = rig.data.bones
    z_taille = (rig.matrix_world @ bones["Bip01 Pelvis"].head_local).z + .06
    z_genou = (rig.matrix_world @ bones["Bip01 L Calf"].head_local).z - .07
    me = mesh.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)
    kd = KDTree(len(me.vertices))
    for v in me.vertices:
        kd.insert(v.co, v.index)
    kd.balance()
    groupes = {g.index: g.name for g in mesh.vertex_groups}

    def surface(x, z):
        """y de la surface avant du corps en (x, z), ou None (hors du corps)."""
        hit = bvh.ray_cast(Vector((x, -1.0, z)), Vector((0, 1, 0)), 2.0)
        return hit[0].y if hit[0] is not None else None
    demi = .23
    grille = []
    for j in range(LIGNES + 1):
        t = j / LIGNES
        z = z_taille + (z_genou - z_taille) * t
        ys = [surface(-demi + 2 * demi * i / COLS, z) for i in range(COLS + 1)]
        avant = min([y for y in ys if y is not None] or [-.15])
        ligne = []
        for i in range(COLS + 1):
            x = -demi + 2 * demi * i / COLS
            # droite entre les jambes (au plus avant de la rangée), cintrée sur les côtés, jamais dans le corps ; s'évase un peu vers le bas
            y = avant - .014 - .018 * t + 1.1 * x * x
            if ys[i] is not None:
                y = min(y, ys[i] - .012)
            ligne.append(Vector((x, y, z)))
        grille.append(ligne)
    # poids : moyenne des 6 sommets du corps les plus proches, le haut tiré vers le bassin
    def poids(p, t):
        w = {}
        for co, idx, d in kd.find_n(p, 6):
            for g in me.vertices[idx].groups:
                w[groupes[g.group]] = w.get(groupes[g.group], 0.0) + g.weight / (d + .01)
        s = sum(w.values()) or 1.0
        w = {k: v / s for k, v in w.items()}
        haut = max(0.0, 1.0 - t * 2.5)
        w = {k: v * (1 - haut) for k, v in w.items()}
        w["Bip01 Pelvis"] = w.get("Bip01 Pelvis", 0.0) + haut
        garde = sorted(w.items(), key=lambda kv: -kv[1])[:4]
        s = sum(v for _, v in garde) or 1.0
        return [(k, v / s) for k, v in garde]
    bm.free()
    bm = bmesh.new()
    av = [[bm.verts.new(p) for p in ligne] for ligne in grille]
    ar = [[bm.verts.new(p + Vector((0, .004, 0))) for p in ligne] for ligne in grille]
    for j in range(LIGNES):
        for i in range(COLS):
            bm.faces.new((av[j][i], av[j][i + 1], av[j + 1][i + 1], av[j + 1][i]))      # face avant (normale vers -y)
            bm.faces.new((ar[j][i], ar[j + 1][i], ar[j + 1][i + 1], ar[j][i + 1]))      # face arrière
    for i in range(COLS):                                                                # ourlet et bords
        bm.faces.new((av[LIGNES][i], av[LIGNES][i + 1], ar[LIGNES][i + 1], ar[LIGNES][i]))
    for j in range(LIGNES):
        bm.faces.new((av[j][0], av[j + 1][0], ar[j + 1][0], ar[j][0]))
        bm.faces.new((av[j][COLS], ar[j][COLS], ar[j + 1][COLS], av[j + 1][COLS]))
    tme = bpy.data.meshes.new("tablier")
    bm.to_mesh(tme)
    bm.free()
    ob = bpy.data.objects.new("tablier", tme)
    bpy.context.scene.collection.objects.link(ob)
    nv = (LIGNES + 1) * (COLS + 1)
    for k, v in enumerate(tme.vertices):
        j = (k % nv) // (COLS + 1)
        for nom, w in poids(v.co, j / LIGNES):
            g = ob.vertex_groups.get(nom) or ob.vertex_groups.new(name=nom)
            g.add([v.index], w, "REPLACE")
    m = bpy.data.materials.get(f"M_acc_tablier_{COULEUR}") or bpy.data.materials.new(f"M_acc_tablier_{COULEUR}")
    tme.materials.append(m)
    for k in me.color_attributes.keys():                                                 # couleur de sommet `zone` : neutre
        a = tme.color_attributes.new(k, "FLOAT_COLOR", "CORNER")
        for d in a.data:
            d.color = (0, 0, 1, 1)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = mesh
    bpy.ops.object.join()
    return z_taille, z_genou


def main():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = Path(a[0]).resolve() if a else ROOT / "out" / "vieux_carre" / "passants"
    import materials
    if not bpy.data.materials.get("clothc"):
        materials.make_all(False)
    for who in SERVEURS:
        key = P.variant_keys(who, 2)[0]
        v = P.build_variant(who, key, "export", out / "Personnages" / who)
        zt, zg = tablier(v["mesh"], v["rig"])
        v["mesh"].name = f"SK_{who}_tablier"
        v["rig"].name = "Armature"
        f = out / "Personnages" / who / f"SK_{who}_tablier.fbx"
        fbx(f, [v["rig"], v["mesh"]])
        print(f"[tabliers] {f.name} : tablier de {zt:.2f} à {zg:.2f} m, échelle {v['echelle']:.3f}", flush=True)
        clear()


main()
