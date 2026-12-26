"""Partie Blender de la chaîne : objet et armature, dépliage, textures peintes en numpy, animations (une piste NLA par clip), niveaux de détail, export GLB."""
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

import commun as C
import maillage as M


def vide():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = C.IPS


def lie(o):
    bpy.context.scene.collection.objects.link(o)
    return o


def seul(*objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


# ------------------------------------------------------------------ armature
def armature(nom, sq, long=.01):
    arm = bpy.data.armatures.new(nom)
    ao = lie(bpy.data.objects.new(nom, arm))
    seul(ao)
    bpy.ops.object.mode_set(mode="EDIT")
    for k, n in enumerate(sq.noms):
        b = arm.edit_bones.new(n)
        b.head = sq.tete[k]
        b.tail = sq.tete[k] + np.array([0, long, 0])
        b.roll = 0
        if sq.parent[k] >= 0:
            b.parent = arm.edit_bones[sq.noms[sq.parent[k]]]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in ao.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return ao


# ------------------------------------------------------------------ objet
def deplie(V, F, faces, marge=.003):
    """Dépliage automatique des faces données -> liste d'UV par face, dans [0, 1]²."""
    me = bpy.data.meshes.new("uv")
    me.from_pydata(V.tolist(), [], [F[i] for i in faces])
    me.uv_layers.new(name="UVMap")
    o = lie(bpy.data.objects.new("uv", me))
    seul(o)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(70), island_margin=marge, area_weight=.0, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers[0].uv.foreach_get("vector", uv)
    uv = uv.reshape(-1, 2)
    res = []
    for p in me.polygons:
        res.append([tuple(uv[li]) for li in p.loop_indices])
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(me)
    return res


def objet(nom, maillage, sq, ao):
    """-> (objet, UV finales par face, faces dépliées)."""
    V, F, W, part, uv = maillage.tableaux()
    a_deplier = [i for i, u in enumerate(uv) if u is None]
    depl = deplie(V, F, a_deplier)
    h = M.HAUT_ATLAS
    uv = list(uv)
    for i, u in zip(a_deplier, depl):
        uv[i] = [(x, h + .002 + y * (1 - h - .004)) for x, y in u]
    # cartes reportées : elles prennent la texture de la peau qu'elles couvrent
    for i, u in enumerate(uv):
        if isinstance(u, tuple) and u[0] == "r":
            src = u[1]
            a, b, c = (V[F[src][k]] for k in (0, 1, 2))
            ua = np.array(uv[src][:3])
            e1, e2 = b - a, c - a
            G = np.array([[e1 @ e1, e1 @ e2], [e1 @ e2, e2 @ e2]]) + np.eye(2) * 1e-14
            res = []
            for v in F[i]:
                q = V[v] - a
                l = np.linalg.solve(G, np.array([q @ e1, q @ e2]))
                l = np.clip(l, -.6, 1.6)
                t = (1 - l[0] - l[1]) * ua[0] + l[0] * ua[1] + l[1] * ua[2]
                res.append((float(np.clip(t[0], 0, 1)), float(np.clip(t[1], h, 1))))
            uv[i] = res
    me = bpy.data.meshes.new(nom)
    me.from_pydata(V.tolist(), [], F)
    me.uv_layers.new(name="UVMap")
    plat = np.array([c for u in uv for q in u for c in q], np.float32)
    me.uv_layers[0].uv.foreach_set("vector", plat)
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
    me.update()
    # le duvet prend l'éclairement de la peau qu'il couvre : sans cela chaque lame fait une écaille de carton
    reportees = {i: u[1] for i, u in enumerate(maillage.tableaux()[4]) if isinstance(u, tuple) and u[0] == "r"}
    if reportees:
        ns = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("normal", ns)
        ns = ns.reshape(-1, 3)
        coins = np.zeros((len(me.loops), 3), np.float32)
        for i, src in reportees.items():
            p = me.polygons[i]
            peau = ns[list(F[src])].sum(0)
            n = peau / (np.linalg.norm(peau) + 1e-12) * .82 + np.array(p.normal) * .18
            coins[p.loop_start:p.loop_start + p.loop_total] = n / (np.linalg.norm(n) + 1e-12)
        me.normals_split_custom_set(coins.tolist())
    o = lie(bpy.data.objects.new(nom, me))
    for k, n in enumerate(sq.noms):
        i = np.flatnonzero(W[:, k] > .002)
        if len(i):
            g = o.vertex_groups.new(name=n)
            for v in i:
                g.add([int(v)], float(W[v, k]), "REPLACE")
    o.parent = ao
    mod = o.modifiers.new("squelette", "ARMATURE")
    mod.object = ao
    return o, uv, a_deplier


# ------------------------------------------------------------------ textures
def raster(o, uv, faces, taille):
    """Position et repère de surface de chaque texel des faces dépliées. -> dict de tableaux (un élément par texel couvert)."""
    me = o.data
    V = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", V)
    V = V.reshape(-1, 3)
    N = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("normal", N)
    N = N.reshape(-1, 3)
    fait = np.zeros((taille, taille), bool)
    P = np.zeros((taille, taille, 3), np.float32)
    Nn = np.zeros((taille, taille, 3), np.float32)
    T = np.zeros((taille, taille, 3), np.float32)
    B = np.zeros((taille, taille, 3), np.float32)
    VS = np.zeros((taille, taille), np.int32)        # sommet le plus proche : porte la partie
    for i in faces:
        p = me.polygons[i]
        vs = list(p.vertices)
        for k in range(1, len(vs) - 1):
            idx = (0, k, k + 1)
            t = np.array([uv[i][j] for j in idx]) * taille - .5
            x = np.array([V[vs[j]] for j in idx])
            nn = np.array([N[vs[j]] for j in idx])
            e1, e2 = t[1] - t[0], t[2] - t[0]
            det = e1[0] * e2[1] - e1[1] * e2[0]
            if abs(det) < 1e-9:
                continue
            q1, q2 = x[1] - x[0], x[2] - x[0]
            tg = (q1 * e2[1] - q2 * e1[1]) / det
            bg = (q2 * e1[0] - q1 * e2[0]) / det
            lo = np.maximum(np.floor(t.min(0) - 1).astype(int), 0)
            hi = np.minimum(np.ceil(t.max(0) + 1).astype(int), taille - 1)
            if (hi < lo).any():
                continue
            gx, gy = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
            dx, dy = gx - t[0, 0], gy - t[0, 1]
            b1 = (dx * e2[1] - dy * e2[0]) / det
            b2 = (dy * e1[0] - dx * e1[1]) / det
            b0 = 1 - b1 - b2
            m = (b0 >= -.04) & (b1 >= -.04) & (b2 >= -.04)
            if not m.any():
                continue
            gx, gy, b = gx[m], gy[m], np.stack([b0[m], b1[m], b2[m]], 1)
            P[gy, gx] = b @ x
            Nn[gy, gx] = C.unite(b @ nn)
            T[gy, gx] = C.unite(tg)
            B[gy, gx] = C.unite(bg)
            VS[gy, gx] = np.array([vs[j] for j in idx])[b.argmax(1)]
            fait[gy, gx] = True
    j = np.nonzero(fait)
    return dict(j=j, P=P[j].astype(float), N=Nn[j].astype(float), T=T[j].astype(float), B=B[j].astype(float), v=VS[j], fait=fait)


def dilate(img, fait, n=6):
    img, fait = img.copy(), fait.copy()
    for _ in range(n):
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            src = np.roll(np.roll(fait, dy, 0), dx, 1)
            m = src & ~fait
            img[m] = np.roll(np.roll(img, dy, 0), dx, 1)[m]
            fait |= m
    return img


def textures(o, uv, faces, taille, partie_sommet, noms_parts, peintre):
    """peintre : .corps(P, N, part, noms) -> (rgb, rugosité), .relief(P, part, noms) -> m, .atlas(t, a, case) -> (rgb, rugosité, relief).
    -> (albédo, normale, orm) : tableaux (taille, taille, 3), ligne 0 en bas."""
    r = raster(o, uv, faces, taille)
    alb = np.zeros((taille, taille, 3), np.float32)
    nor = np.zeros((taille, taille, 3), np.float32)
    nor[...] = (.5, .5, 1.)
    orm = np.zeros((taille, taille, 3), np.float32)
    orm[...] = (1., .6, 0.)
    part = partie_sommet[r["v"]]
    j = r["j"]
    rgb, rug = peintre.corps(r["P"], r["N"], part, noms_parts)
    alb[j] = np.clip(rgb, 0, 1)
    orm[j[0], j[1], 1] = np.clip(rug, 0, 1)
    eps = peintre.pas_relief
    h0 = peintre.relief(r["P"], part, noms_parts)
    hu = peintre.relief(r["P"] + r["T"] * eps, part, noms_parts)
    hv = peintre.relief(r["P"] + r["B"] * eps, part, noms_parts)
    nt = C.unite(np.stack([-(hu - h0) / eps, -(hv - h0) / eps, np.ones_like(h0)], 1))
    nor[j] = nt * .5 + .5
    fait = r["fait"]
    alb, nor, orm = dilate(alb, fait), dilate(nor, fait), dilate(orm, fait)
    # bande d'atlas : chaque case peinte en coordonnées (t le long, a en travers)
    for k in range(10):
        u0, v0, u1, v1 = M.case(k)
        x0, x1 = int(u0 * taille) - 3, int(math.ceil(u1 * taille)) + 3
        y0, y1 = int(v0 * taille) - 2, int(math.ceil(v1 * taille)) + 2
        x0, y0 = max(x0, 0), max(y0, 0)
        x1, y1 = min(x1, taille), min(y1, int(M.HAUT_ATLAS * taille))
        gx, gy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
        t = np.clip(((gx + .5) / taille - u0) / (u1 - u0), 0, 1)
        a = np.clip((((gy + .5) / taille - (v0 + v1) / 2) / ((v1 - v0) / 2)) / .92, -1.05, 1.05)
        res = peintre.atlas(t.ravel(), a.ravel(), k)
        if res is None:
            continue
        rgb, rug, h = res
        forme = t.shape
        alb[y0:y1, x0:x1] = np.clip(rgb, 0, 1).reshape(*forme, 3)
        orm[y0:y1, x0:x1, 1] = np.clip(rug, 0, 1).reshape(forme)
        h = h.reshape(forme)
        dy, dx = np.gradient(h)
        nt = C.unite(np.stack([-dx * peintre.force_atlas, -dy * peintre.force_atlas, np.ones_like(h)], -1))
        nor[y0:y1, x0:x1] = nt * .5 + .5
    return alb, nor, orm


def image(nom, a, dossier, donnees=False):
    h, w = a.shape[:2]
    im = bpy.data.images.new(nom, w, h, alpha=False)
    if donnees:
        im.colorspace_settings.name = "Non-Color"
    plat = np.ones((h, w, 4), np.float32)
    plat[..., :3] = a
    im.pixels.foreach_set(plat.ravel())
    dossier.mkdir(parents=True, exist_ok=True)
    im.filepath_raw = str(dossier / f"{nom}.png")
    im.file_format = "PNG"
    im.save()
    im.source = "FILE"
    return im


def matiere(nom, alb, nor, orm, brillant=0.):
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes["Principled BSDF"]
    ta, tn, to = (t.nodes.new("ShaderNodeTexImage") for _ in range(3))
    ta.image, tn.image, to.image = alb, nor, orm
    t.links.new(ta.outputs["Color"], b.inputs["Base Color"])
    nm = t.nodes.new("ShaderNodeNormalMap")
    t.links.new(tn.outputs["Color"], nm.inputs["Color"])
    t.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    sc = t.nodes.new("ShaderNodeSeparateColor")
    t.links.new(to.outputs["Color"], sc.inputs["Color"])
    t.links.new(sc.outputs["Green"], b.inputs["Roughness"])
    t.links.new(sc.outputs["Blue"], b.inputs["Metallic"])
    b.inputs["Specular IOR Level"].default_value = .35
    m.use_backface_culling = False
    return m


# ------------------------------------------------------------------ animations
def pose_vers_blender(ao, pose):
    for k, n in enumerate(pose.sq.noms):
        pb = ao.pose.bones[n]
        pb.rotation_quaternion = Quaternion(C.quat(pose.L[k]))
        pb.location = Vector(pose.t[k])


def action(ao, anim):
    """Une action (avec son slot) par animation, une piste NLA du même nom."""
    images = [anim.f(i / anim.images) for i in range(anim.images + 1)]
    sq = images[0].sq
    act = bpy.data.actions.new(anim.nom)
    slot = act.slots.new(id_type="OBJECT", name=ao.name)
    bande = act.layers.new("l").strips.new(type="KEYFRAME")
    sac = bande.channelbag(slot, ensure=True)
    n = len(images)
    for k, nom in enumerate(sq.noms):
        Q = np.array([C.quat(p.L[k]) for p in images])
        for i in range(1, n):
            if Q[i] @ Q[i - 1] < 0:
                Q[i] = -Q[i]
        T = np.array([p.t[k] for p in images])
        pistes = [("rotation_quaternion", Q)]
        if np.abs(T).max() > 1e-6 or nom == sq.noms[0]:
            pistes.append(("location", T))
        for chemin, val in pistes:
            for c in range(val.shape[1]):
                fc = sac.fcurves.new(f'pose.bones["{nom}"].{chemin}', index=c)
                fc.keyframe_points.add(n)
                fc.keyframe_points.foreach_set("co", [x for i, v in enumerate(val[:, c]) for x in (float(i), float(v))])
                fc.keyframe_points.foreach_set("interpolation", [1] * n)
                fc.update()
    ad = ao.animation_data_create()
    piste = ad.nla_tracks.new()
    piste.name = anim.nom
    st = piste.strips.new(anim.nom, 0, act)
    st.action_slot = slot
    piste.mute = True
    return act


def joue(ao, nom, image_):
    """Affiche l'image d'une action (contrôle)."""
    act = bpy.data.actions[nom]
    ad = ao.animation_data
    ad.action = act
    ad.action_slot = act.slots[0]
    bpy.context.scene.frame_set(int(image_))


def repos(ao):
    ad = ao.animation_data
    if ad:
        ad.action = None
    for pb in ao.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
    bpy.context.view_layer.update()


# ------------------------------------------------------------------ niveaux de détail et export
def triangles(o):
    o.data.calc_loop_triangles()
    return len(o.data.loop_triangles)


def reduit(o, ao, cible, nom):
    """Copie décimée (poids et UV conservés)."""
    me = o.data.copy()
    c = lie(bpy.data.objects.new(nom, me))
    for g in o.vertex_groups:
        c.vertex_groups.new(name=g.name)
    c.parent = ao
    m = c.modifiers.new("d", "DECIMATE")
    m.ratio = min(1., cible / max(1, triangles(o)))
    m.use_collapse_triangulate = True
    seul(c)
    bpy.ops.object.modifier_apply(modifier="d")
    mod = c.modifiers.new("squelette", "ARMATURE")
    mod.object = ao
    return c


def exporte(chemin, ao, o, animations=True):
    Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    repos(ao)
    if ao.animation_data:
        for p in ao.animation_data.nla_tracks:
            p.mute = not animations
    seul(ao, o)
    bpy.ops.export_scene.gltf(filepath=str(chemin), export_format="GLB", use_selection=True, export_yup=True, export_image_format="AUTO",
                              export_tangents=True, export_skins=True, export_animations=animations, export_animation_mode="NLA_TRACKS",
                              export_force_sampling=True, export_optimize_animation_size=True, export_def_bones=False,
                              export_leaf_bone=False, export_apply=False)
    if ao.animation_data:
        for p in ao.animation_data.nla_tracks:
            p.mute = True
