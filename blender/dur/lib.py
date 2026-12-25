"""Outils communs des « images dures » des histoires : maillages, bruits, peinture de textures en espace 3D, export vers Unreal.

Repère de construction : celui de Blender, mètres, z en haut, **l'avant vers -y** (comme les personnages Rocketbox).
À l'export, tout tourne de +90° autour de z : l'avant devient +x, c'est-à-dire +X de l'acteur dans Unreal.
Chaque asset sort dans out/dur/<nom>/ : <nom>.fbx, textures, fiche.json (un « genre » de matière par emplacement, lu par unreal/scripts/dur.py).
"""
import json
import math
import shutil
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
SORTIE = ROOT / "out" / "dur"
COMMUN = SORTIE / "_tex"                              # textures communes (bois, tissu, métal...)
HISTOIRES = ROOT / "unreal" / "VieuxCarre" / "Data" / "histoires"


def vider():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.actions, bpy.data.materials, bpy.data.images):
        for d in list(coll):
            coll.remove(d)
    MATIERES.clear()


# ------------------------------------------------------------------ bruits
def _hash(i, j, k, g):
    h = (i * 374761393 + j * 668265263 + k * 1274126177 + g * 1442695041) & 0xffffffff
    h = ((h ^ (h >> 13)) * 1103515245) & 0xffffffff
    return ((h ^ (h >> 16)) & 0xffffffff).astype(np.float64) / 4294967295.0


def bruit(P, f=1.0, graine=0):
    """Bruit de valeur 3D dans [0, 1] aux points P (n, 3), fréquence f (par mètre)."""
    Q = np.asarray(P, np.float64) * f
    I = np.floor(Q).astype(np.int64)
    F = Q - I
    F = F * F * (3 - 2 * F)
    r = 0.0
    for dx in (0, 1):
        wx = F[:, 0] if dx else 1 - F[:, 0]
        for dy in (0, 1):
            wy = F[:, 1] if dy else 1 - F[:, 1]
            for dz in (0, 1):
                wz = F[:, 2] if dz else 1 - F[:, 2]
                r = r + wx * wy * wz * _hash(I[:, 0] + dx, I[:, 1] + dy, I[:, 2] + dz, graine)
    return r


def fbm(P, f=1.0, graine=0, octaves=4, gain=0.55):
    r, a, t = 0.0, 1.0, 0.0
    for o in range(octaves):
        r = r + a * bruit(P, f * 2.03 ** o, graine + o * 17)
        t += a
        a *= gain
    return r / t


def craquelures(P, f, graine=0):
    """(bord, cellule) d'un pavage de Voronoï 3D : `bord` = écart à la fissure (0 sur la fissure, en unités de cellule)."""
    Q = np.asarray(P, np.float64) * f
    I = np.floor(Q).astype(np.int64)
    d1 = np.full(len(Q), 9.0)
    d2 = np.full(len(Q), 9.0)
    c = np.zeros(len(Q))
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                i, j, k = I[:, 0] + dx, I[:, 1] + dy, I[:, 2] + dz
                d = (Q[:, 0] - i - _hash(i, j, k, graine + 1)) ** 2
                d += (Q[:, 1] - j - _hash(i, j, k, graine + 2)) ** 2
                d += (Q[:, 2] - k - _hash(i, j, k, graine + 3)) ** 2
                m = d < d1
                d2 = np.where(m, d1, np.minimum(d2, d))
                c = np.where(m, _hash(i, j, k, graine + 4), c)
                d1 = np.where(m, d, d1)
    return np.sqrt(d2) - np.sqrt(d1), c


def lisse(x, a=0.0, b=1.0):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mel(C, couleur, k):
    """Mélange la couleur (3,) dans C (n, 3) avec le poids k (n,)."""
    k = np.clip(k, 0, 1)
    if np.ndim(k):
        k = k[:, None]
    return C * (1 - k) + np.asarray(couleur, np.float64) * k


# ------------------------------------------------------------------ images
def lire(path, taille=None):
    """Tableau (h, w, 4) de valeurs sRGB, ligne 0 en bas (v = 0)."""
    im = bpy.data.images.load(str(path), check_existing=False)
    if taille and max(im.size) != taille:
        im.scale(taille, taille)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4).copy()


def ecrire(path, a, qualite=92):
    """Écrit un tableau (h, w, 3 ou 4) de valeurs sRGB, ligne 0 en bas."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    h, w = a.shape[:2]
    if a.shape[2] == 3:
        a = np.dstack([a, np.ones((h, w))])
    im = bpy.data.images.new("_e", w, h, alpha=True)
    im.pixels.foreach_set(np.clip(a, 0, 1).astype(np.float32).ravel())
    im.filepath_raw = str(path)
    im.file_format = "JPEG" if path.suffix.lower() in (".jpg", ".jpeg") else "PNG"
    if im.file_format == "JPEG":
        im.save(quality=qualite)
    else:
        im.save()
    bpy.data.images.remove(im)
    return path


def texture(nom, taille, fonction, echelle=1.0, graine=0):
    """Texture commune périodique en apparence : fonction(P (n, 3) en mètres) -> couleurs sRGB (n, 3 ou 4). Une tuile = `echelle` mètre."""
    f = COMMUN / f"{nom}.png"
    u, v = np.meshgrid((np.arange(taille) + .5) / taille, (np.arange(taille) + .5) / taille)
    P = np.stack([u.ravel() * echelle, v.ravel() * echelle, np.full(taille * taille, graine * .37)], 1)
    c = fonction(P)
    return ecrire(f, c.reshape(taille, taille, -1))


# ------------------------------------------------------------------ rastérisation UV -> position 3D
def carte_uv(me, faces, taille, repos=None):
    """Pour chaque texel couvert par les `faces` (indices de polygones) : position (espace du maillage) et normale.

    Renvoie (indices plats des texels, positions (n, 3), normales (n, 3)). La marge est étendue de quelques pixels."""
    me.calc_loop_triangles()
    uvl = me.uv_layers.active.data
    choisi = set(faces)
    masque = np.zeros((taille, taille), bool)
    pos = np.zeros((taille, taille, 3))
    nor = np.zeros((taille, taille, 3))
    co = repos if repos is not None else np.array([v.co for v in me.vertices])
    vn = np.array([v.normal for v in me.vertices])
    for t in me.loop_triangles:
        if t.polygon_index not in choisi:
            continue
        uv = np.array([uvl[l].uv for l in t.loops], np.float64)
        uv -= np.floor(uv.min(0))
        p = uv * taille - 0.5
        x0, y0 = np.floor(p.min(0)).astype(int) - 2
        x1, y1 = np.ceil(p.max(0)).astype(int) + 2
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, taille - 1), min(y1, taille - 1)
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        (ax, ay), (bx, by), (cx, cy) = p
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-9:
            continue
        w0 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / d
        w1 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / d
        w2 = 1 - w0 - w1
        e = 1.8 / max(1.0, math.sqrt(abs(d)))         # marge d'environ deux texels
        dedans = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
        m = (w0 > -e) & (w1 > -e) & (w2 > -e) & (dedans | ~masque[ys, xs])
        if not m.any():
            continue
        W = np.stack([w0[m], w1[m], w2[m]], 1)
        W = np.clip(W, 0, 1)
        W /= W.sum(1, keepdims=True)
        v = list(t.vertices)
        pos[ys[m], xs[m]] = W @ co[v]
        nor[ys[m], xs[m]] = W @ vn[v]
        masque[ys[m], xs[m]] = True
    idx = np.flatnonzero(masque.ravel())
    N = nor.reshape(-1, 3)[idx]
    N /= np.linalg.norm(N, axis=1)[:, None] + 1e-9
    return idx, pos.reshape(-1, 3)[idx], N


# ------------------------------------------------------------------ matières
MATIERES = {}          # nom Blender -> description pour Unreal


def matiere(nom, couleur=None, teinte=(1, 1, 1), rug=0.6, normale=None, rugosite=None, genre="opaque", metal=0.0, alpha=1.0, emission=0.0, spec=0.5, **extra):
    """Matière Blender (rendus de contrôle et images d'examen) et sa fiche Unreal.

    couleur, normale, rugosite : chemins d'images. `teinte` en linéaire. genre : opaque, masque, verre, nappe, souffle, grouille."""
    m = bpy.data.materials.get(nom)
    if m:
        return m
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out, b = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs[0], out.inputs[0])
    b.inputs["Roughness"].default_value = rug
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = spec

    def image(p, couleur_=False):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(p), check_existing=True)
        if not couleur_:
            t.image.colorspace_settings.name = "Non-Color"
        return t
    if couleur:
        t = image(couleur, True)
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs["Factor"].default_value = 1.0
        nt.links.new(t.outputs[0], mx.inputs[6])
        mx.inputs[7].default_value = (*teinte, 1)
        nt.links.new(mx.outputs[2], b.inputs["Base Color"])
        if genre in ("masque", "nappe"):
            nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    else:
        b.inputs["Base Color"].default_value = (*teinte, 1)
    if rugosite:
        nt.links.new(image(rugosite).outputs[0], b.inputs["Roughness"])
    if normale:
        t, nm = image(normale), nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(t.outputs[0], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], b.inputs["Normal"])
    if genre == "verre":
        b.inputs["Transmission Weight"].default_value = 1.0 - alpha
        b.inputs["IOR"].default_value = 1.38
    elif not couleur and alpha < 1:
        b.inputs["Alpha"].default_value = alpha
    if emission:
        b.inputs["Emission Color"].default_value = (*teinte, 1)
        b.inputs["Emission Strength"].default_value = emission
    MATIERES[m.name] = dict(genre=genre, couleur=str(couleur) if couleur else None, normale=str(normale) if normale else None,
                            rugosite=str(rugosite) if rugosite else None, teinte=list(teinte), rug=rug, metal=metal, alpha=alpha, emission=emission, spec=spec, **extra)
    return m


# ------------------------------------------------------------------ maillages
def lier(nom, me):
    ob = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def objet(nom, verts, faces, mat=None, uvs=None, lisser=True):
    """Objet depuis des sommets et des faces. uvs : par sommet (n, 2) ; sinon projection en boîte (1 unité = 1 m)."""
    me = bpy.data.meshes.new(nom)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    ob = lier(nom, me)
    if mat:
        me.materials.append(mat)
    uv = me.uv_layers.new(name="UVMap")
    if uvs is not None:
        for p in me.polygons:
            for l in p.loop_indices:
                uv.data[l].uv = uvs[me.loops[l].vertex_index]
    else:
        boite(ob)
    if lisser:
        me.shade_smooth()
    return ob


def boite(ob, echelle=1.0):
    """UV par projection selon l'axe dominant de chaque face."""
    me = ob.data
    uv = me.uv_layers.active.data
    for p in me.polygons:
        n = p.normal
        a = max(range(3), key=lambda i: abs(n[i]))
        for l in p.loop_indices:
            c = me.vertices[me.loops[l].vertex_index].co
            q = (c.y, c.z) if a == 0 else (c.x, c.z) if a == 1 else (c.x, c.y)
            uv[l].uv = (q[0] * echelle, q[1] * echelle)


def appliquer(ob):
    """Applique les modificateurs."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    ob.modifiers.clear()
    ob.data = me
    return ob


def cube(nom, taille, pos=(0, 0, 0), mat=None, rot=(0, 0, 0), biseau=0.0, segments=2):
    sx, sy, sz = (t / 2 for t in taille)
    v = [(x, y, z) for x in (-sx, sx) for y in (-sy, sy) for z in (-sz, sz)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    ob = objet(nom, v, f, mat, lisser=False)
    if biseau:
        m = ob.modifiers.new("b", "BEVEL")
        m.width, m.segments = biseau, segments
        appliquer(ob)
        ob.data.shade_smooth()
    boite(ob)
    ob.location, ob.rotation_euler = pos, rot
    return ob


def tube(nom, points, rayons, mat, n=8, bouts=True, ferme=False):
    """Tube le long d'une polyligne ; rayons : nombre ou liste par point."""
    P = [Vector(p) for p in points]
    R = list(rayons) if isinstance(rayons, (list, tuple, np.ndarray)) else [rayons] * len(P)
    verts, faces, uvs = [], [], []
    prec = None
    long = 0.0
    for i, p in enumerate(P):
        if ferme:
            t = (P[(i + 1) % len(P)] - P[i - 1]).normalized()
        else:
            t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        a = prec - t * prec.dot(t) if prec is not None else t.orthogonal()
        a = a.normalized() if a.length > 1e-6 else t.orthogonal().normalized()
        prec = a
        b = t.cross(a)
        if i:
            long += (p - P[i - 1]).length
        for k in range(n + 1):
            an = 2 * math.pi * k / n
            verts.append(p + (a * math.cos(an) + b * math.sin(an)) * R[i])
            uvs.append((k / n * 2 * math.pi * R[i], long))
    m = len(P)
    for i in range(m if ferme else m - 1):
        j = (i + 1) % m
        for k in range(n):
            faces.append((i * (n + 1) + k, i * (n + 1) + k + 1, j * (n + 1) + k + 1, j * (n + 1) + k))
    if bouts and not ferme:
        faces.append(tuple(range(n - 1, -1, -1)))
        faces.append(tuple((m - 1) * (n + 1) + k for k in range(n)))
    return objet(nom, verts, faces, mat, uvs)


def courbe(points, n=24):
    """Lisse une polyligne (Catmull-Rom), n points en tout."""
    P = [Vector(p) for p in points]
    out = []
    for i in range(n):
        t = i / (n - 1) * (len(P) - 1)
        k = min(int(t), len(P) - 2)
        f = t - k
        p0, p1, p2, p3 = P[max(k - 1, 0)], P[k], P[k + 1], P[min(k + 2, len(P) - 1)]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f + (-p0 + 3 * p1 - 3 * p2 + p3) * f ** 3))
    return out


def revolution(nom, profil, mat, n=32, pos=(0, 0, 0)):
    """Solide de révolution : profil = [(rayon, z), ...]."""
    verts, faces, uvs = [], [], []
    long = [0.0]
    for i in range(1, len(profil)):
        long.append(long[-1] + math.dist(profil[i], profil[i - 1]))
    for i, (r, z) in enumerate(profil):
        for k in range(n + 1):
            a = 2 * math.pi * k / n
            verts.append((r * math.cos(a), r * math.sin(a), z))
            uvs.append((k / n, long[i] * 3))
    for i in range(len(profil) - 1):
        for k in range(n):
            a = i * (n + 1) + k
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    ob = objet(nom, verts, faces, mat, uvs)
    ob.location = pos
    return ob


def patate(nom, centre, demi, mat, graine=0, relief=0.25, f=2.0, niveau=4, rot=(0, 0, 0)):
    """Masse organique : icosphère bosselée, de demi-axes `demi`."""
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=niveau, radius=1.0)
    V = np.array([v.co for v in bm.verts])
    k = 1 + relief * (fbm(V, f, graine, 4) - 0.5) * 2
    for v, kk in zip(bm.verts, k):
        v.co = Vector((v.co.x * demi[0], v.co.y * demi[1], v.co.z * demi[2])) * float(kk)
    me = bpy.data.meshes.new(nom)
    bm.to_mesh(me)
    bm.free()
    ob = lier(nom, me)
    me.materials.append(mat)
    me.uv_layers.new(name="UVMap")
    boite(ob)
    me.shade_smooth()
    ob.location, ob.rotation_euler = centre, rot
    return ob


def deplacer(ob, f, amplitude, graine=0, octaves=4):
    """Déplace les sommets le long de leur normale par un bruit."""
    me = ob.data
    co = np.array([v.co for v in me.vertices])
    no = np.array([v.normal for v in me.vertices])
    d = (fbm(co, f, graine, octaves) - 0.5) * 2 * amplitude
    co = co + no * d[:, None]
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()


def subdiviser(ob, coupes):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=coupes, use_grid_fill=True)
    bm.to_mesh(ob.data)
    bm.free()


def transformer(obs, matrice):
    """Applique les transformations des objets à leurs maillages, puis `matrice`."""
    bpy.context.view_layer.update()
    for o in obs:
        if o.data.users > 1:
            o.data = o.data.copy()
        M = matrice @ o.matrix_world
        o.data.transform(M)
        if M.determinant() < 0:
            o.data.flip_normals()
        o.parent = None
        o.matrix_world = Matrix()
    bpy.context.view_layer.update()


def placer(obs, matrice):
    """Déplace un groupe d'objets (sans toucher aux maillages)."""
    bpy.context.view_layer.update()
    for o in obs:
        o.matrix_world = matrice @ o.matrix_world
    bpy.context.view_layer.update()


def joindre(obs, nom):
    bpy.context.view_layer.update()
    obs = [o for o in obs if o and o.type == "MESH"]
    transformer(obs, Matrix())
    for o in obs:
        if not o.data.uv_layers:
            o.data.uv_layers.new(name="UVMap")
        else:
            o.data.uv_layers[0].name = "UVMap"
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    o = obs[0]
    o.name = o.data.name = nom
    return o


# ------------------------------------------------------------------ export
def ue(p):
    """Point de construction (m, avant -y) -> coordonnées locales Unreal (cm, +X devant, +Y à droite)."""
    # rotation de +90° : (x, y) -> (-y, x) ; puis Unreal inverse y
    return [round(-p[1] * 100, 1), round(-p[0] * 100, 1), round(p[2] * 100, 1)]


def exporter(nom, obs, infos=None):
    """Joint les objets, tourne l'avant de -y vers +x, écrit le FBX, les textures et la fiche. L'objet joint reste dans le repère de construction."""
    d = SORTIE / nom
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    gris = None                                          # une face sans matière : le dire, ne pas planter
    for o in obs:
        if o and o.type == "MESH" and (not o.data.materials or any(m is None for m in o.data.materials)):
            print(f"[dur] {nom} : « {o.name} » a une case de matière vide")
            gris = gris or matiere("sans_matiere", teinte=(.2, .2, .2), rug=.6)
            if not o.data.materials:
                o.data.materials.append(gris)
            for k, m in enumerate(o.data.materials):
                if m is None:
                    o.data.materials[k] = gris
    ob = joindre(list(obs), nom)
    utiles = sorted({p.material_index for p in ob.data.polygons})
    mats = [ob.data.materials[i] for i in utiles]
    remap = {i: j for j, i in enumerate(utiles)}
    idx = [remap[p.material_index] for p in ob.data.polygons]
    ob.data.materials.clear()
    for m in mats:
        ob.data.materials.append(m)
    ob.data.polygons.foreach_set("material_index", idx)
    fiche = {"nom": nom, "emplacements": [], **(infos or {})}
    copies = {}

    def copie(p):
        if not p:
            return None
        p = Path(p)
        if str(p) not in copies:
            n = p.name
            while (d / n).exists():
                n = "x_" + n
            shutil.copy2(p, d / n)
            copies[str(p)] = n
        return copies[str(p)]
    for j, m in enumerate(mats):
        e = dict(MATIERES.get(m.name, {"genre": "opaque", "teinte": [0.3, 0.3, 0.3], "rug": 0.6}))
        for k in ("couleur", "normale", "rugosite"):
            e[k] = copie(e.get(k))
        e["materiau"] = m.name
        fiche["emplacements"].append(e)
    transformer([ob], Matrix.Rotation(math.pi / 2, 4, "Z"))
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=str(d / f"{nom}.fbx"), use_selection=True, object_types={"MESH"}, apply_scale_options="FBX_SCALE_ALL",
                             mesh_smooth_type="FACE", colors_type="LINEAR", path_mode="STRIP", bake_anim=False)
    co = np.array([v.co for v in ob.data.vertices])
    fiche["min"] = [round(float(x) * 100, 1) for x in (co[:, 0].min(), -co[:, 1].max(), co[:, 2].min())]
    fiche["max"] = [round(float(x) * 100, 1) for x in (co[:, 0].max(), -co[:, 1].min(), co[:, 2].max())]
    fiche["faces"] = len(ob.data.polygons)
    (d / "fiche.json").write_text(json.dumps(fiche, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[dur] {nom} : {fiche['faces']} faces, {len(mats)} matières, {fiche['min']} .. {fiche['max']}", flush=True)
    transformer([ob], Matrix.Rotation(-math.pi / 2, 4, "Z"))
    return ob


# ------------------------------------------------------------------ rendus (contrôle et images d'examen)
def studio(camera, vise, fichier, focale=55, taille=(900, 700), lumieres=None, fond=(0.008, 0.007, 0.006), sol=None, samples=40, exposition=0.0, flou=None):
    """Rend la scène courante. lumieres : [(position, watts, couleur, rayon)]."""
    sc = bpy.context.scene

    def net():
        for o in [o for o in bpy.data.objects if o.name.startswith("_studio")]:
            bpy.data.objects.remove(o)
    net()
    cam = bpy.data.cameras.new("_studio")
    cam.lens = focale
    cam.clip_start = 0.02
    co = lier("_studio_cam", cam)
    co.location = camera
    co.rotation_euler = (Vector(vise) - Vector(camera)).to_track_quat("-Z", "Y").to_euler()
    if flou:
        cam.dof.use_dof = True
        cam.dof.focus_distance = (Vector(vise) - Vector(camera)).length
        cam.dof.aperture_fstop = flou
    sc.camera = co
    for i, (p, w, c, r) in enumerate(lumieres or []):
        li = bpy.data.lights.new(f"_studio{i}", "AREA")
        li.energy, li.color, li.size = w, c, r
        lo = lier(f"_studio{i}", li)
        lo.location = p
        lo.rotation_euler = (Vector(vise) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
    if sol is not None:
        cube("_studio_sol", (8, 8, 0.02), (0, 0, sol - 0.011), matiere("_studio_bois", None, (0.035, 0.022, 0.014), 0.65))
    w = sc.world or bpy.data.worlds.new("W")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (*fond, 1)
    bg.inputs[1].default_value = 1.0
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.device = "CPU"
    sc.render.resolution_x, sc.render.resolution_y = taille
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.exposure = exposition
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = str(fichier)
    bpy.ops.render.render(write_still=True)
    net()


# ------------------------------------------------------------------ matières et objets déjà sur le disque (Poly Haven)
def tex_matiere(nom, dossier, teinte=(1, 1, 1), rug=.6, echelle=None):
    """Matière photographiée d'assets/textures/<dossier> (ou interieurs/textures)."""
    d = ROOT / "assets" / "textures" / dossier
    if not d.exists():
        d = ROOT / "assets" / "interieurs" / "textures" / dossier
    n = d / "nor.jpg"
    r = d / "rough.jpg"
    return matiere(nom, d / "diff.jpg", teinte, rug, normale=n if n.exists() else None, rugosite=r if r.exists() else None)


def modele(nom, teinte=(1, 1, 1), rug=.55, prefixe=""):
    """Meuble d'assets/interieurs/models (glTF) : objets à l'échelle, matières refaites avec leurs photos. Origine au sol."""
    d = ROOT / "assets" / "interieurs" / "models" / nom
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(d / f"{nom}.gltf"))
    neufs = [o for o in bpy.data.objects if o not in avant]
    obs = [o for o in neufs if o.type == "MESH"]
    for o in obs:
        for i, m in enumerate(o.data.materials):
            diff = nor = None
            for t in m.node_tree.nodes:
                if t.type == "TEX_IMAGE" and t.image:
                    p = Path(bpy.path.abspath(t.image.filepath))
                    if "diff" in p.name:
                        diff = p
                    elif "nor" in p.name:
                        nor = p
            o.data.materials[i] = matiere(f"{prefixe}{nom}_{i}_{len(MATIERES)}", diff, teinte, rug, normale=nor)
        o.data.uv_layers[0].name = "UVMap"
    transformer(obs, Matrix())
    for o in neufs:
        if o.type != "MESH":
            bpy.data.objects.remove(o)
    return obs
