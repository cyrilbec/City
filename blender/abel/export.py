"""Export d'Abel pour Unreal et inspection : LOD 0 à 7 par composant, FBX, GLB en pose A, manifeste (budgets, matières, attaches)."""
import json
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

import t_commun as C
import tetes_mh
from corps import SEMELLE

# triangles visés, en milliers (cahier des charges) : tête, corps, vêtements, bottes et moufles, poils, portage
BUDGET = {"tete": (62, 38, 22, 12, 6, 3.5, 2, 1.2), "corps": (10, 7, 5, 3, 2, 1, .6, .3), "vetements": (30, 20, 12, 7, 4, 2.5, 1.4, .8), "bottes": (8, 6, 4, 2, 1, .75, .5, .3),
          "poils": (12, 8, 5, 3, 1.5, .75, .5, .3), "portage": (18, 11, 7, 4, 2.5, 1.5, 1, .6)}
# fichier Unreal : (groupe de budget, objets)
PIECES = {"Tete": ("tete", ["abel_tete", "abel_oeil_G", "abel_oeil_D", "abel_cornee_G", "abel_cornee_D", "abel_dents"]), "Corps": ("corps", ["abel_corps"]),
          "Tenue": ("vetements", ["abel_manteau", "abel_pantalon", "abel_encolure", "abel_chemise", "abel_combinaison", "abel_bretelles"]), "Bottes": ("bottes", ["abel_bottes"]),
          "Barbe": ("poils", ["abel_cartes_barbe", "abel_cartes_sourcils", "abel_cils"]), "Cheveux": ("poils", ["abel_cartes_cheveux", "abel_calotte"]), "CheveuxChapeau": ("poils", ["abel_cartes_cheveux_chapeau"]),
          "Chapeau": ("portage", ["abel_chapeau"]), "Foulard": ("vetements", ["abel_foulard"]), "Moufles": ("bottes", ["abel_moufles"]), "Ceinture": ("portage", ["abel_ceinture"]),
          "Claie": ("portage", ["abel_claie"]), "Ballot": ("portage", ["abel_ballot", "abel_ballot_liens", "abel_cartes_ballot"]), "Raquettes": ("portage", ["abel_raquettes"]),
          "ToileCiree": ("hors", ["abel_toile_ciree"])}
AMOVIBLES = ("Chapeau", "Foulard", "Moufles", "Ceinture", "Claie", "Ballot", "Raquettes", "ToileCiree", "CheveuxChapeau")


def tris(me):
    me.calc_loop_triangles()
    return len(me.loop_triangles)


def copie(o, nom):
    """Copie du maillage, masques appliqués, sans déformation du squelette."""
    masques = [m for m in o.modifiers if m.type == "MASK"]
    etats = [(m, m.show_viewport) for m in o.modifiers]
    for m in o.modifiers:
        m.show_viewport = m in masques
    cache = o.hide_viewport
    o.hide_viewport = False
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()), preserve_all_data_layers=True, depsgraph=bpy.context.evaluated_depsgraph_get())
    for m, e in etats:
        m.show_viewport = e
    o.hide_viewport = cache
    q = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(q)
    if "cache" in q.vertex_groups:
        q.vertex_groups.remove(q.vertex_groups["cache"])
    return q


def influences(o, n):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    if not o.vertex_groups:
        return
    bpy.ops.object.vertex_group_clean(group_select_mode="ALL", limit=.004)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=n)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    pris = {g.group for v in o.data.vertices for g in v.groups}
    for g in [g for g in o.vertex_groups if g.index not in pris]:
        o.vertex_groups.remove(g)


def iles(me):
    """Numéro d'îlot de chaque face, aire et nombre de triangles par îlot."""
    n = len(me.vertices)
    ar = np.empty(len(me.edges) * 2, np.int64)
    me.edges.foreach_get("vertices", ar)
    ar = ar.reshape(-1, 2)
    par = np.arange(n)
    while True:
        q = par.copy()
        np.minimum.at(q, ar[:, 0], par[ar[:, 1]])
        np.minimum.at(q, ar[:, 1], par[ar[:, 0]])
        q = q[q]
        if (q == par).all():
            break
        par = q
    prem = np.array([p.vertices[0] for p in me.polygons])
    aire = np.array([p.area for p in me.polygons])
    nt = np.array([len(p.vertices) - 2 for p in me.polygons])
    _, num = np.unique(par[prem], return_inverse=True)
    return num, np.bincount(num, aire), np.bincount(num, nt)


def quotas(aire, nt, cible):
    """Triangles accordés à chaque îlot : proportionnels à une puissance de son aire ; 0 = supprimé."""
    vif = np.ones(len(nt), bool)
    q = nt.astype(float)
    while True:
        lib, reste, q = vif.copy(), float(cible), np.where(vif, nt, 0).astype(float)
        if q.sum() <= cible:
            break
        while lib.any():
            w = np.where(lib, np.maximum(aire, 1e-9) ** .65, 0)
            part = reste * w / w.sum()
            plein = lib & (part >= nt)
            if not plein.any():
                q[lib] = part[lib]
                break
            reste -= nt[plein].sum()
            lib &= ~plein
        faible = vif & (q < np.minimum(nt, 10))
        if not faible.any() or vif.sum() == 1:
            break
        ordre = np.flatnonzero(faible)[np.argsort(aire[faible])]
        vif[ordre[:max(1, len(ordre) // 3)]] = False
    return np.where(vif, q, 0)


def garde_faces(o, ok):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.flatnonzero(~ok)], context="FACES")
    bm.to_mesh(o.data)
    bm.free()


def decime(o, ratio):
    if ratio < .995:
        m = o.modifiers.new("lod", "DECIMATE")
        m.ratio, m.use_collapse_triangulate = ratio, True
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier="lod")
    o.data.validate(clean_customdata=False)


def allege(o, cible):
    t = tris(o.data)
    if t <= cible:
        o.data.validate(clean_customdata=False)
        return
    num, aire, nt = iles(o.data)
    q = quotas(aire, nt, cible)
    r = q / nt
    gros = aire > .06 * aire.sum()
    lot = np.where(q <= 0, -1, np.where(gros, 100 + np.arange(len(q)), np.ceil(np.clip(r, 0, 1) * 8)))    # grandes pièces à part, petites par taux voisins
    L = []
    for k in np.unique(lot[lot >= 0]):
        dans = lot == k
        p = o.copy()
        p.data = o.data.copy()
        bpy.context.scene.collection.objects.link(p)
        garde_faces(p, dans[num])
        decime(p, float(q[dans].sum() / nt[dans].sum()))
        L.append(p)
    bpy.ops.object.select_all(action="DESELECT")
    for p in L:
        p.select_set(True)
    bpy.context.view_layer.objects.active = L[0]
    if len(L) > 1:
        bpy.ops.object.join()
    vieux = o.data
    o.data = L[0].data
    o.data.validate(clean_customdata=False)
    bpy.data.objects.remove(L[0])
    bpy.data.meshes.remove(vieux)


def eclaircit(o, part, large):
    """Cartes de poils : retire des mèches entières et élargit les autres, sans jamais les écraser."""
    me = o.data
    n = len(me.vertices)
    par = np.arange(n)
    ar = np.array([e.vertices[:] for e in me.edges])
    while True:
        q = par.copy()
        np.minimum.at(q, ar[:, 0], par[ar[:, 1]])
        np.minimum.at(q, ar[:, 1], par[ar[:, 0]])
        if (q == par).all():
            break
        par = q
    ids = np.unique(par)
    garde = set(np.random.default_rng(4).permutation(ids)[:max(6, int(len(ids) * part))])
    import bmesh
    co = np.array([v.co for v in me.vertices])
    for v in range(0, n - 1, 2):                                    # sommets par paires de part et d'autre du fil
        if par[v] == par[v + 1]:
            c = (co[v] + co[v + 1]) / 2
            me.vertices[v].co, me.vertices[v + 1].co = c + (co[v] - c) * large, c + (co[v + 1] - c) * large
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in range(n) if par[i] not in garde], context="VERTS")
    bm.to_mesh(me)
    bm.free()


def tetes_natives(P):
    """Têtes des LOD MetaHuman 1 à 7, portées à la forme d'Abel par le déplacement mesuré au LOD 0."""
    s, dz, _ = P["calage"]
    brut = P["tete_brute"]
    fin = np.array([v.co for v in P["tete"].data.vertices])
    dep = fin - (brut * s + (0, 0, dz + SEMELLE))
    kd = KDTree(len(brut))
    for i, c in enumerate(brut):
        kd.insert(c, i)
    kd.balance()
    noms = {g.index: g.name for g in P["tete"].vertex_groups}
    poids = [{noms[g.group]: g.weight for g in v.groups if noms[g.group] != "cache"} for v in P["tete"].data.vertices]
    cache = P["tete"].vertex_groups.get("cache")
    hors = {v.index for v in P["tete"].data.vertices if cache and any(g.group == cache.index for g in v.groups)}
    res, vus = {}, set()
    for lod in range(1, 8):
        T = tetes_mh.tete("Lorenzo", lod=lod)["head"]
        p, f, uv = T[0], T[1], T[2]
        if len(f) in vus or len(f) >= 48004:
            continue
        vus.add(len(f))
        q, w, ote = np.zeros_like(p), [], []
        for i, c in enumerate(p):
            v = kd.find_n(c, 4)
            k = np.array([1 / (d * d + 1e-10) for _, _, d in v])
            k /= k.sum()
            q[i] = c * s + (0, 0, dz + SEMELLE) + sum(dep[j] * x for (_, j, _), x in zip(v, k))
            w.append(poids[v[0][1]])
            ote.append(v[0][1] in hors)
        ote = np.array(ote)
        garde = ~ote[f].all(1)
        u, inv = np.unique(f[garde], return_inverse=True)
        o = tetes_mh.objet(f"tete_lod{lod}", q[u], inv.reshape(-1, 3), uv[garde], P["tete"].data.materials[0], [w[i] for i in u])
        res[lod] = o
    return res


def normales_peau(o, bvh):
    """Cartes de poils : éclairées comme la peau qu'elles couvrent, sinon chaque carte prend sa propre lumière (mosaïque dans Unreal)."""
    me = o.data
    N = []
    for v in me.vertices:
        c, n, _, _ = bvh.find_nearest(v.co)
        N.append((n + (v.co - c) * 6).normalized())
    me.normals_split_custom_set_from_vertices(N)


def fbx(chemin, rig, obs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in [rig, *obs]:
        o.hide_viewport = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = rig
    us = bpy.context.scene.unit_settings                                # données en centimètres : aucune échelle 100 sur la racine dans Unreal
    for o in [rig, *obs]:
        o.data.transform(Matrix.Scale(100, 4))
    us.scale_length = .01
    vieux, rig.name = rig.name, "Armature"                              # ce nom-là n'ajoute pas d'os dans Unreal
    bpy.ops.export_scene.fbx(filepath=str(chemin), use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False, bake_anim=False, mesh_smooth_type="FACE",
                             use_armature_deform_only=False, axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_NONE", path_mode="STRIP", colors_type="LINEAR", use_tspace=False)
    us.scale_length = 1
    rig.name = vieux
    for o in [rig, *obs]:
        o.data.transform(Matrix.Scale(.01, 4))


def fiche(m):
    """Textures et réglages d'une matière, pour la recréer dans Unreal."""
    d = {"nom": m.name}
    if not m.use_nodes:
        return d
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not b:
        return d
    from pathlib import Path

    def remonte(prise):
        pile, vus = [prise], set()
        while pile:
            s = pile.pop()
            for l in s.links:
                n = l.from_node
                if n.name in vus:
                    continue
                vus.add(n.name)
                if n.type == "TEX_IMAGE":
                    f = Path(bpy.path.abspath(n.image.filepath))
                    g = C.SORTIE / "textures" / f.name
                    if not g.exists():
                        import shutil
                        shutil.copy2(f, g)
                    return f.name
                pile += [i for i in n.inputs]
        return None
    d.update(couleur=[round(x, 4) for x in b.inputs["Base Color"].default_value[:3]], rugosite=round(b.inputs["Roughness"].default_value, 3), metal=b.inputs["Metallic"].default_value,
             T_couleur=remonte(b.inputs["Base Color"]), T_normale=remonte(b.inputs["Normal"]), T_rugosite=remonte(b.inputs["Roughness"]), alpha=bool(b.inputs["Alpha"].links),
             transmission=b.inputs["Transmission Weight"].default_value)
    for n in m.node_tree.nodes:
        if n.type == "MIX" and not n.inputs[7].is_linked:
            d["teinte"] = [round(x, 4) for x in n.inputs[7].default_value[:3]]
        if n.type == "VERTEX_COLOR":
            d["usure"] = True
    return d


def tout(P):
    d = C.SORTIE
    for x in ("fbx", "glb", "metahuman"):
        (d / x).mkdir(exist_ok=True)
    rig = P["rig"]
    natives = tetes_natives(P)
    print("TETES natives", {k: tris(o.data) for k, o in natives.items()})
    src, mats = {}, {}
    for piece, (_, noms) in PIECES.items():
        for n in noms:
            o = bpy.data.objects.get(n)
            if o:
                src[n] = copie(o, n + "_src")
                for m in src[n].data.materials:
                    mats[m.name] = m
    base = {n: tris(o.data) for n, o in src.items()}
    parts = {}
    for g in BUDGET:
        L = [(p, n) for p, (gg, noms) in PIECES.items() if gg == g and p != "CheveuxChapeau" for n in noms if n in src]
        parts[g] = sum(base[n] for _, n in L)
    from mathutils.bvhtree import BVHTree
    te = bpy.data.objects["abel_tete"].data
    peau = BVHTree.FromPolygons([v.co for v in te.vertices], [p.vertices for p in te.polygons])
    mesures, lod0 = {}, {}
    for piece, (g, noms) in PIECES.items():
        mesures[piece] = []
        prec = None
        for lod in range(8):
            obs = []
            for n in noms:
                if n not in src:
                    continue
                if n == "abel_tete" and lod:
                    k = max([x for x in natives if x <= lod], default=None)
                    o = natives[k].copy()
                    o.data = natives[k].data.copy()
                    bpy.context.scene.collection.objects.link(o)
                    for m in list(o.modifiers):
                        o.modifiers.remove(m)
                    allege(o, BUDGET["tete"][lod] * 1000 * .86)
                else:
                    o = src[n].copy()
                    o.data = src[n].data.copy()
                    bpy.context.scene.collection.objects.link(o)
                    cible = (BUDGET[g][lod] * 1000 * base[n] / parts[g]) if g != "hors" else base[n] * .5 ** lod
                    if (g == "poils" and n != "abel_calotte") or "cartes" in n:
                        k = min(1, cible / base[n])
                        if n == "abel_cils":
                            k = min(1, BUDGET[g][lod] / 12)
                        if k < 1:
                            eclaircit(o, k, min(2.6, k ** -.5)) if n != "abel_cils" else allege(o, base[n] * k)
                    elif g == "tete":
                        if "cornee" in n and lod >= 3:
                            bpy.data.objects.remove(o)
                            continue
                        allege(o, base[n] * BUDGET[g][lod] / BUDGET[g][0])
                    else:
                        allege(o, cible)
                if "cartes" in n:
                    normales_peau(o, peau)
                influences(o, 8 if g in ("tete", "corps") else 4)
                obs.append(o)
            if not obs:
                continue
            bpy.ops.object.select_all(action="DESELECT")
            for o in obs:
                o.select_set(True)
            bpy.context.view_layer.objects.active = obs[0]
            if len(obs) > 1:
                bpy.ops.object.join()
            q = obs[0]
            q.name = q.data.name = f"SK_Abel_{piece}" + (f"_LOD{lod}" if lod else "")
            q.parent = rig
            q.modifiers.clear()
            q.modifiers.new("squelette", "ARMATURE").object = rig
            q.data.validate(clean_customdata=False)
            t = tris(q.data)
            inf = max((len(v.groups) for v in q.data.vertices), default=0)
            mesures[piece].append({"lod": lod, "triangles": t, "sommets": len(q.data.vertices), "matieres": len([m for m in q.data.materials if m]), "influences_max": inf})
            fbx(d / "fbx" / f"SK_Abel_{piece}_LOD{lod}.fbx", rig, [q])
            if lod == 0:
                lod0[piece] = q
            else:
                bpy.data.objects.remove(q)
    for o in [*src.values(), *natives.values()]:
        bpy.data.objects.remove(o)
    # GLB : base et équipé, pose A
    for nom, garde in (("Abel_base", [p for p in lod0 if p not in AMOVIBLES]), ("Abel_equipe", [p for p in lod0 if p not in ("ToileCiree", "Cheveux")])):
        bpy.ops.object.select_all(action="DESELECT")
        rig.select_set(True)
        for p in garde:
            lod0[p].select_set(True)
        for o in bpy.data.objects:
            if o.name.startswith("SOCKET_") and nom == "Abel_equipe":
                o.select_set(True)
        for m in mats.values():                                         # la couleur par sommet multiplie d'elle-même dans le format glTF
            nt = m.node_tree
            for n in nt.nodes:
                if n.type == "MIX" and any(l.from_node.type == "VERTEX_COLOR" for l in n.inputs[7].links):
                    nt.links.new(n.inputs[6].links[0].from_socket, nt.nodes["Principled BSDF"].inputs["Base Color"])
        bpy.ops.export_scene.gltf(filepath=str(d / "glb" / f"{nom}.glb"), export_format="GLB", use_selection=True, export_yup=True, export_animations=False, export_apply=False,
                                  export_vertex_color="ACTIVE", export_all_influences=False, export_image_format="AUTO")
    # tête neutre pour MetaHuman : tête et globes séparés, topologie et ordre des points du gabarit conservés
    for n, f in (("abel_tete", "Abel_tete_neutre"), ("abel_oeil_G", "Abel_oeil_gauche"), ("abel_oeil_D", "Abel_oeil_droit"), ("abel_dents", "Abel_dents")):
        o = bpy.data.objects.get(n)
        if not o:
            continue
        q = bpy.data.objects.new(f, o.data.copy())
        bpy.context.scene.collection.objects.link(q)
        bpy.ops.object.select_all(action="DESELECT")
        q.select_set(True)
        bpy.context.view_layer.objects.active = q
        bpy.ops.export_scene.fbx(filepath=str(d / "metahuman" / f"{f}.fbx"), use_selection=True, object_types={"MESH"}, bake_anim=False, mesh_smooth_type="FACE", axis_forward="-Y", axis_up="Z", path_mode="STRIP")
        bpy.data.objects.remove(q)
    tot = [{"lod": i, "base": sum(m[i]["triangles"] for p, m in mesures.items() if p not in AMOVIBLES and len(m) > i),
            "equipe": sum(m[i]["triangles"] for p, m in mesures.items() if p not in ("ToileCiree", "Cheveux") and len(m) > i), "cible_equipe": int(sum(b[i] for b in BUDGET.values()) * 1000)} for i in range(8)]
    json.dump({"totaux": tot, "composants": mesures, "matieres": [fiche(m) for m in mats.values()], "attaches": P["attaches"], "groupes": {p: g for p, (g, _) in PIECES.items()}, "amovibles": AMOVIBLES,
               "seuils_ecran": [1, .55, .32, .18, .10, .055, .030, .015]}, open(d / "Abel_manifeste.json", "w", encoding="utf8"), indent=1, ensure_ascii=False)
    for t in tot:
        print("LOD", t)
