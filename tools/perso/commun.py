"""Outils Blender communs à la finition et à l'assemblage d'un personnage : fiche, import, nettoyage, export, rendus."""
import json
import math
import shutil
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

FICHES = Path(__file__).resolve().parents[2] / "data" / "personnages"
BASE = None                                             # dossier du personnage, fixé par charge()
CFG = {}                                                # sa fiche, data/personnages/<nom>.json
# rôles faits de brins : les petits îlots y sont gardés
FINS = {"cheveux", "barbe", "sourcils", "cils", "raquette", "cordon", "collier_front", "bretelles", "lettres", "claie"}


def charge(nom):
    """Lit la fiche d'un personnage (nom ou chemin)."""
    global BASE
    f = Path(nom) if nom.endswith(".json") else FICHES / f"{nom}.json"
    CFG.clear()
    CFG.update(json.loads(f.read_text(encoding="utf-8")))
    BASE = Path(CFG["dossier"])
    return CFG


def arguments():
    """(personnage, ids ou None, options) après « -- »."""
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    passe = a[a.index("--passe") + 1] if "--passe" in a else ""
    libres = [x for x in a if not x.startswith("--") and x != passe]
    if not libres:
        sys.exit("usage : -- <personnage> [id,id] [--passe N] [--refaire]")
    return libres[0], libres[1].split(",") if len(libres) > 1 else None, dict(passe=passe, refaire="--refaire" in a)


def vide():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def sommets(obj):
    co = np.empty(len(obj.data.vertices) * 3, np.float32)
    obj.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3).astype(np.float64)


def actif(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def importe(f):
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(f))
    neufs = [o for o in bpy.data.objects if o not in avant]
    maillages = [o for o in neufs if o.type == "MESH"]
    for o in maillages:                                  # transformations appliquées, parents retirés
        m = o.matrix_world.copy()
        o.parent = None
        o.data.transform(m)
        o.matrix_world.identity()
    for o in neufs:
        if o.type != "MESH":
            bpy.data.objects.remove(o)
    actif(maillages[0])
    if len(maillages) > 1:
        for o in maillages:
            o.select_set(True)
        bpy.ops.object.join()
    return bpy.context.view_layer.objects.active


def nettoie(obj, pid):
    """Sommets soudés (les UV restent, elles sont par coin), normales figées retirées, miettes flottantes ôtées."""
    me = obj.data
    actif(obj)
    if me.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.verts.ensure_lookup_table()
    vu, ilots = bytearray(len(bm.verts)), []
    bm.verts.index_update()
    for v0 in bm.verts:
        if vu[v0.index]:
            continue
        pile, ilot = [v0], []
        vu[v0.index] = 1
        while pile:
            v = pile.pop()
            ilot.append(v)
            for e in v.link_edges:
                w = e.other_vert(v)
                if not vu[w.index]:
                    vu[w.index] = 1
                    pile.append(w)
        ilots.append(ilot)
    gros = max(map(len, ilots))
    seuil = gros * (.0005 if pid in FINS else .01)
    morts = [v for i in ilots if len(i) < seuil for v in i]
    bmesh.ops.delete(bm, geom=morts, context="VERTS")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.update()


def exporte(obj, f, materiau=None, objets=None):
    """GLB d'un objet (ou de plusieurs). Avec `materiau`, exporte une version unie sans toucher aux matériaux d'origine."""
    f = Path(f)
    f.parent.mkdir(parents=True, exist_ok=True)
    objets = objets or [obj]
    anciens = []
    if materiau:
        for o in objets:
            anciens.append((list(o.data.materials), np.array([p.material_index for p in o.data.polygons], np.int32)))
            o.data.materials.clear()
            o.data.materials.append(materiau)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objets:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(f), export_format="GLB", use_selection=True, export_yup=True,
                              export_texcoords=not materiau, export_image_format="AUTO")
    for o, (mats, idx) in zip(objets, anciens):
        o.data.materials.clear()
        for m in mats:
            o.data.materials.append(m)
        o.data.polygons.foreach_set("material_index", idx)


def boite(objets):
    pts = [o.matrix_world @ Vector(c) for o in objets for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return lo, hi


def studio():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 24
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    if not sc.world:
        sc.world = bpy.data.worlds.new("monde")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (.23, .23, .24, 1)
    bg.inputs[1].default_value = 1.0
    cam = sc.camera
    if not cam:
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        sc.collection.objects.link(cam)
        sc.camera = cam
        for nom, e, rx, rz in (("cle", 2.0, 50, -35), ("douce", .8, 65, 55), ("contre", 1.0, 50, 170)):
            l = bpy.data.lights.new(nom, "SUN")
            l.energy, l.angle = e, math.radians(25)
            o = bpy.data.objects.new(nom, l)
            o.parent = cam                               # la lumière suit la caméra
            o.rotation_euler = (math.radians(rx - 90), math.radians(rz if nom != "contre" else 150), 0)
            sc.collection.objects.link(o)
    cam.data.type = "ORTHO"
    return sc, cam


def rend(objets, f, azimut=0, hauteur=6, taille=(640, 640), zoom=1.0, vise=None, marge=1.08):
    sc, cam = studio()
    lo, hi = boite(objets)
    c = Vector(vise) if vise else (lo + hi) / 2
    d = hi - lo
    a, e = math.radians(azimut), math.radians(hauteur)
    direc = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    large = abs(math.cos(a)) * d.x + abs(math.sin(a)) * d.y
    haut = d.z * math.cos(e) + (abs(math.sin(a)) * d.x + abs(math.cos(a)) * d.y) * abs(math.sin(e))
    r = taille[0] / taille[1]
    cam.data.ortho_scale = max(large / min(1, r), haut * max(1, r), 1e-3) * marge / zoom
    cam.data.ortho_scale = max(large, haut * r, 1e-3) * marge / zoom if r >= 1 else max(large / r, haut, 1e-3) * marge / zoom
    cam.location = c + direc * 20
    cam.rotation_euler = (-direc).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_start, cam.data.clip_end = .1, 100
    sc.render.resolution_x, sc.render.resolution_y = taille
    sc.render.filepath = str(f)
    bpy.ops.render.render(write_still=True)


def vues(objets, f, argile=None):
    """Face, trois quarts, profil, dos et un gros plan côte à côte."""
    anciens = []
    if argile:
        for o in objets:
            anciens.append((list(o.data.materials), np.array([p.material_index for p in o.data.polygons], np.int32)))
            o.data.materials.clear()
            o.data.materials.append(argile)
    tmp = []
    lo, hi = boite(objets)
    for i, (az, el, z) in enumerate(((0, 6, 1), (35, 15, 1), (90, 6, 1), (180, 6, 1), (20, 12, 2.6))):
        g = Path(f).with_name(f"_v{i}.png")
        rend(objets, g, az, el, zoom=z, vise=None if z == 1 else tuple((lo + hi) / 2 + Vector((0, 0, (hi.z - lo.z) * .18))))
        tmp.append(g)
    planche(tmp, f, colonnes=True)
    for g in tmp:
        g.unlink()
    for o, (mats, idx) in zip(objets, anciens):
        o.data.materials.clear()
        for m in mats:
            o.data.materials.append(m)
        o.data.polygons.foreach_set("material_index", idx)


def pixels(f):
    im = bpy.data.images.load(str(f))
    w, h = im.size
    a = np.array(im.pixels[:], np.float32).reshape(h, w, 4)
    bpy.data.images.remove(im)
    return a


def planche(fichiers, sortie, colonnes=False):
    """Côte à côte (colonnes) ou empilées."""
    t = [pixels(f) for f in fichiers]
    a = np.concatenate(t, 1) if colonnes else np.concatenate(t[::-1], 0)
    im = bpy.data.images.new("p", a.shape[1], a.shape[0], alpha=True)
    im.pixels.foreach_set(np.ascontiguousarray(a, np.float32).ravel())
    im.filepath_raw, im.file_format = str(sortie), "PNG"
    im.save()
    bpy.data.images.remove(im)


def copie(a, b):
    shutil.copyfile(a, b)
