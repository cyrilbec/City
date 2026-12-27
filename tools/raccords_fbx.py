"""Pièces qui manquent pour raccorder le Vieux Carré et le bayou à la grande carte (lots M6 et M7). Dans Blender, quelques secondes :

    blender -b --factory-startup --python-exit-code 1 -P tools/raccords_fbx.py [-- --apercu <fichier.npz>]

- La berge. Dans L_Monde, unreal/scripts/socle.py retire de la ville les plaques de plus de 5 km, donc toute la bande du fleuve (levée,
  promenade, quai, voie ferrée). Elle est reprise des FBX déjà exportés (out/vieux_carre/unreal/meshes), coupée à la largeur du sol de
  la ville, avec un talus à chaque bout et un mur de quai sur les côtés est et ouest. Sortie : out/raccords/berge/*.fbx et out/raccords/raccords.json.
- La ceinture. unreal/scripts/socle.py garde ou retire les plaques de sol de la ville d'après leur centre : au bord il restait des dents de
  scie (pointes d'herbe et de chaussée dans le fleuve, trous au nord). Les plaques qui dépassent le sol de la ville à l'est, à l'ouest ou
  au nord sont coupées net. Sortie : out/raccords/ceinture/*.fbx, même raccords.json.
- La nappe du bayou arrêtée à son emprise (au-delà, c'est l'eau de la carte), tirée de out/bayou/ue/fbx/eau.fbx.
  Sortie : out/bayou/ue/fbx/nappe_carte.fbx (la même que celle de tools/bayou_export.py, sans avoir besoin de la maquette).

--apercu : écrit aussi les triangles de la berge (repère de la ville) pour les contrôles en Python.
"""
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

RACINE = Path(__file__).resolve().parent.parent
VILLE = RACINE / "out" / "vieux_carre" / "unreal"
SORTIE = RACINE / "out" / "raccords"
arg = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
APERCU = arg[arg.index("--apercu") + 1] if "--apercu" in arg else None
CFG = json.loads((RACINE / "monde" / "commun" / "socle.json").read_text(encoding="utf-8"))["vieux_carre"]
X0, Y0, X1, Y1 = CFG["emprise_sol"]
TALUS, FOND, QUAI = 12.0, -1.0, -4.0        # longueur et pied du talus de bout ; pied du mur de quai

# mêmes réglages que blender/export_unreal.py (ville) et tools/bayou_export.py (bayou) : les pièces se posent comme les leurs
FBX_VILLE = dict(use_selection=True, use_visible=False, use_active_collection=False, global_scale=1.0, apply_unit_scale=True,
                 apply_scale_options="FBX_SCALE_NONE", object_types={"MESH"}, use_mesh_modifiers=True, mesh_smooth_type="OFF",
                 use_mesh_edges=False, use_triangles=False, use_tspace=False, colors_type="LINEAR", prioritize_active_color=False,
                 add_leaf_bones=False, bake_anim=False, axis_forward="-Y", axis_up="Z", path_mode="STRIP", embed_textures=False,
                 use_custom_props=False, bake_space_transform=False)
FBX_BAYOU = dict(use_selection=True, object_types={"MESH"}, use_mesh_modifiers=True, mesh_smooth_type="OFF", use_tspace=False, colors_type="LINEAR",
                 axis_forward="-Z", axis_up="Y", global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                 bake_space_transform=False, add_leaf_bones=False, bake_anim=False, path_mode="AUTO")


def charge(fichier):
    """Scène vide puis le FBX seul (les noms de matières restent ceux du fichier) ; transformations appliquées : coordonnées du plan, en mètres."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fichier), colors_type="LINEAR")
    ob = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    ob.data.transform(ob.matrix_world)
    ob.matrix_world = Matrix.Identity(4)
    return ob


def coupe(bm, axe, valeur, garde_dessous):
    n = Vector((0, 0, 0))
    n[axe] = 1.0
    p = Vector((0, 0, 0))
    p[axe] = valeur
    bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=p, plane_no=n, clear_outer=garde_dessous, clear_inner=not garde_dessous)


def talus(bm, x, sens):
    """Prolonge en pente jusqu'au sol le profil ouvert par la coupe en x."""
    bords = [e for e in bm.edges if e.is_boundary and all(abs(v.co.x - x) < 0.01 for v in e.verts)]
    if not bords:
        return 0
    uv = bm.loops.layers.uv.active
    r = bmesh.ops.extrude_edge_only(bm, edges=bords)
    neufs = [g for g in r["geom"] if isinstance(g, bmesh.types.BMVert)]
    for v in neufs:
        v.co.x = x + sens * TALUS
        v.co.z = min(v.co.z, FOND)
    for f in (g for g in r["geom"] if isinstance(g, bmesh.types.BMFace)):
        f.normal_update()
        if f.normal.z < -1e-6 or (abs(f.normal.z) <= 1e-6 and f.normal.x * sens < 0):
            f.normal_flip()
        if uv:                                                  # texture à l'échelle du mètre, comme le reste
            for l in f.loops:
                l[uv].uv = (l.vert.co.x, l.vert.co.y)
    return len(bords)


def mur(bm, x, sens, y0, y1, mat):
    """Mur de quai vertical au bord est ou ouest du sol de la ville, tourné vers l'extérieur."""
    uv = bm.loops.layers.uv.active
    col = bm.loops.layers.float_color.active or bm.loops.layers.color.active
    n = int((y1 - y0) // 10) + 1
    for k in range(n):
        a, b = y0 + (y1 - y0) * k / n, y0 + (y1 - y0) * (k + 1) / n
        P = [(x, a, QUAI), (x, b, QUAI), (x, b, 0.0), (x, a, 0.0)]
        if sens < 0:
            P.reverse()
        f = bm.faces.new([bm.verts.new(p) for p in P])
        f.material_index = mat
        for l in f.loops:
            if uv:
                l[uv].uv = (l.vert.co.y, l.vert.co.z)
            if col:
                l[col] = (0.6, 0.6, 0.6, 1.0)


def ecrit(ob, chemin, reglages):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    for o in bpy.context.scene.objects:
        o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=str(chemin), **reglages)


def triangles(ob):
    me = ob.data
    me.calc_loop_triangles()
    V = np.array([v.co for v in me.vertices], np.float64)
    T = np.array([t.vertices for t in me.loop_triangles], np.int64)
    m = np.array([me.materials[t.material_index].name.split(".")[0] if me.materials else "" for t in me.loop_triangles])
    return V, T, m


def berge():
    M = json.loads((VILLE / "manifest.json").read_text(encoding="utf-8"))["meshes"]
    noms = sorted(n for n, q in M.items() if q.get("source") == "sol" and q["boite"][1][0] - q["boite"][0][0] > 5000
                  and q["boite"][0][1] >= Y0 - 2 and q["boite"][1][1] <= -300)
    if not noms:
        raise SystemExit("aucune plaque de berge dans le manifeste de la ville")
    pieces, AV, AT, Am, n = [], [], [], [], 0
    for k, nom in enumerate(noms):
        ob = charge(VILLE / M[nom]["fbx"])
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
        coupe(bm, 0, X1, True)
        coupe(bm, 0, X0, False)
        nb = talus(bm, X1, 1) + talus(bm, X0, -1)
        if k == 0:                                               # les murs de quai voyagent avec la première pièce
            mats = [m.name for m in ob.data.materials]
            if "curb" not in mats:
                ob.data.materials.append(bpy.data.materials.new("curb"))
                mats.append("curb")
            mur(bm, X0, -1, -335.2, Y1, mats.index("curb"))
            mur(bm, X1, 1, -335.2, Y1, mats.index("curb"))
        bm.to_mesh(ob.data)
        bm.free()
        nom_piece = "berge_" + nom[5:]
        ob.name = ob.data.name = nom_piece
        ecrit(ob, SORTIE / "berge" / (nom_piece + ".fbx"), FBX_VILLE)
        V, T, m = triangles(ob)
        AV.append(V), AT.append(T + n), Am.append(m)
        n += len(V)
        pieces.append({"nom": nom_piece, "modele": nom, "fbx": "out/raccords/berge/%s.fbx" % nom_piece, "triangles": int(len(T)),
                       "boite": [[round(float(t), 2) for t in V.min(0)], [round(float(t), 2) for t in V.max(0)]]})
        print("[raccords]", nom_piece, len(T), "triangles,", nb, "arêtes en talus", pieces[-1]["boite"])
    return pieces, (AV, AT, Am)


def ceinture(apercus):
    """Plaques de sol à cheval sur le bord est, ouest ou nord du sol de la ville, coupées à ce bord (au sud, rien n'est coupé)."""
    M = json.loads((VILLE / "manifest.json").read_text(encoding="utf-8"))["meshes"]
    noms = []
    for n, q in sorted(M.items()):
        (ax, ay, _), (bx, by, _) = q["boite"]
        if q.get("source") != "sol" or q["materiaux"] == ["water"] or max(bx - ax, by - ay) > 5000:
            continue
        if bx > X0 and ax < X1 and by > -335.2 and ay < Y1 and (ax < X0 - 0.5 or bx > X1 + 0.5 or by > Y1 + 0.5):
            noms.append(n)
    AV, AT, Am = apercus
    pieces, n = [], sum(len(v) for v in AV)
    for nom in noms:
        ob = charge(VILLE / M[nom]["fbx"])
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        coupe(bm, 0, X1, True)
        coupe(bm, 0, X0, False)
        coupe(bm, 1, Y1, True)
        vide = not bm.faces
        bm.to_mesh(ob.data)
        bm.free()
        piece = {"nom": "ceinture_" + nom[5:], "modele": nom}
        if not vide:
            ob.name = ob.data.name = piece["nom"]
            ecrit(ob, SORTIE / "ceinture" / (piece["nom"] + ".fbx"), FBX_VILLE)
            V, T, m = triangles(ob)
            AV.append(V), AT.append(T + n), Am.append(m)
            n += len(V)
            piece |= {"fbx": "out/raccords/ceinture/%s.fbx" % piece["nom"], "triangles": int(len(T)),
                      "boite": [[round(float(t), 2) for t in V.min(0)], [round(float(t), 2) for t in V.max(0)]]}
        pieces.append(piece)                                    # sans « fbx » : rien n'en reste, la plaque est seulement retirée
    print("[raccords] ceinture :", len(pieces), "plaques,", sum(p.get("triangles", 0) for p in pieces), "triangles")
    return pieces


def nappe():
    z = json.loads((RACINE / "monde" / "zones" / "10_bayou" / "zone.json").read_text(encoding="utf-8"))
    x0, y0, x1, y1 = z["secteurs"][0]["place"]["emprise"]
    source = RACINE / "out" / "bayou" / "ue" / "fbx" / "eau.fbx"
    ob = charge(source)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for axe, a, b in ((0, x0, x1), (1, y0, y1)):
        coupe(bm, axe, b, True)
        coupe(bm, axe, a, False)
    bm.to_mesh(ob.data)
    bm.free()
    ob.name = ob.data.name = "nappe_carte"
    V = np.array([v.co for v in ob.data.vertices])
    print("[raccords] nappe_carte", len(ob.data.polygons), "faces,", V.min(0).round(2).tolist(), V.max(0).round(2).tolist(), [m.name for m in ob.data.materials])
    ecrit(ob, source.parent / "nappe_carte.fbx", FBX_BAYOU)


P_BERGE, APERCUS = berge()
P_CEINTURE = ceinture(APERCUS)
(SORTIE / "raccords.json").write_text(json.dumps({"berge": P_BERGE, "ceinture": P_CEINTURE}, ensure_ascii=False, indent=1), encoding="utf-8")
if APERCU:
    np.savez_compressed(APERCU, V=np.concatenate(APERCUS[0]), T=np.concatenate(APERCUS[1]), m=np.concatenate(APERCUS[2]))
nappe()
