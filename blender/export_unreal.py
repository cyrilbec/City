"""Export de la ville vers Unreal Engine : FBX par module et par maillage unique, copies, matériaux, caméras.

blender -b --factory-startup --python-exit-code 1 -P blender/export_unreal.py -- out/vieux_carre
        [--blend ville.blend] [--out out/vieux_carre/unreal] [--zone x0,y0,x1,y1]
        [--interieur] [--manifeste-seul] [--seulement mod1,mod2]
        [--complet] [--partie k/n] [--a-blanc]

Incrémental : chaque module et chaque maillage unique reçoit une empreinte calculée d'après les données de Blender (sommets, faces, UV,
couleurs `Col`, emplacements de matériaux), pas d'après les octets du FBX (qui contiennent une date). Les empreintes sont écrites dans
`manifest.json` (clé `empreinte`) ; un FBX n'est réécrit que si son empreinte a changé ou si le fichier manque. `--complet` réécrit tout.
`--partie k/n` : ne réécrit que la part k (de 0 à n-1) des FBX ; n processus Blender en parallèle se partagent le travail (la partie 0
écrit aussi manifest.json.part, instances.bin et cameras.json ; generate.py renomme le manifeste quand toutes les parties ont réussi).
`--a-blanc` : compte ce qui serait réécrit, n'écrit rien.

Ouvre `ville.blend` (jamais enregistré) et écrit dans `<dossier>/unreal/` :
    modules/<nom>.fbx     un fichier par module fin (collection Modules, sans les `*_leger`) ayant des copies
    meshes/<nom>.fbx      un fichier par maillage unique (Sol, Batiments, Monuments), transformation appliquée (repère de la ville)
    instances.bin         les copies de tous les modules (format : docs/UNREAL.md)
    manifest.json         modules, fichiers, matériaux de chaque maillage, nombre de copies, tous les matériaux Blender
    cameras.json          points de vue (`shots` de build_city.py) : position, visée, focale, soleil, exposition

--zone x0,y0,x1,y1 (mètres, repère de la ville) : n'exporte que les copies dont la position est dans le rectangle,
les modules qui en ont, et les faces des maillages uniques dont le centre y est.
Les FBX sont en repère Blender (z haut, -y avant), mètres : Unreal les lit à l'échelle 100 (voir docs/UNREAL.md).
Les noms sont nettoyés (`[^A-Za-z0-9_]` -> `_`, doublons numérotés) ; le manifeste garde le nom d'origine.
"""
import argparse
import hashlib
import json
import math
import re
import struct
import sys
import time
import zlib
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

T0 = time.time()
HERE = Path(__file__).resolve().parent
MAGIC = b"CFINST01"
CHAMPS = ["x", "y", "z", "rot_x", "rot_y", "rot_z", "scl_x", "scl_y", "scl_z",
          "tint_r", "tint_g", "tint_b", "tint2_r", "tint2_g", "tint2_b", "rnd"]


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def args():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", help="dossier de la ville (out/vieux_carre)")
    ap.add_argument("--blend", default="ville.blend", help="scène à lire (relative au dossier, ou absolue)")
    ap.add_argument("--out", help="dossier d'écriture (défaut : <dir>/unreal)")
    ap.add_argument("--zone", help="x0,y0,x1,y1 en mètres : région d'essai")
    ap.add_argument("--interieur", action="store_true", help="inclut la collection Interieur_cathedrale (ignorée par défaut)")
    ap.add_argument("--manifeste-seul", action="store_true", help="n'écrit ni FBX ni instances.bin (manifeste, caméras seulement)")
    ap.add_argument("--seulement", default="", help="noms de modules séparés par des virgules (débogage)")
    ap.add_argument("--sans-uniques", action="store_true", help="n'exporte aucun maillage unique (avec --seulement : réexport de quelques modules dans un autre dossier --out)")
    ap.add_argument("--complet", action="store_true", help="réécrit tous les FBX, même si l'empreinte n'a pas changé")
    ap.add_argument("--partie", default="", help="k/n : ne réécrit que la part k sur n des FBX (n processus en parallèle) ; la partie 0 écrit manifest.json.part, instances.bin, cameras.json")
    ap.add_argument("--a-blanc", action="store_true", help="n'écrit rien : dit seulement combien de FBX seraient réécrits")
    ap.add_argument("--interieur-napoleon-seul", action="store_true", help="n'exporte que la collection Interieur_napoleon (blender/napoleon_int.py : cinq FBX réunis, lampes, images), dans <dir>/unreal_interieur_napoleon par défaut")
    ap.add_argument("--interieur-seul", action="store_true", help="n'exporte que la collection Interieur_cathedrale (quatre FBX réunis, lampes, vues), dans <dir>/unreal_interieur par défaut")
    return ap.parse_args(sys.argv[sys.argv.index("--") + 1:])


# ---------------------------------------------------------------- noms

class Noms:
    """Noms sûrs pour Unreal : lettres, chiffres et `_`. Les doublons reçoivent un suffixe."""

    def __init__(self):
        self.pris = {}

    def sur(self, nom, prefixe=""):
        s = prefixe + re.sub(r"[^A-Za-z0-9_]", "_", nom)
        if s[:1].isdigit():
            s = "_" + s
        base, k = s, 1
        while self.pris.get(s.lower(), nom) != nom:
            k += 1
            s = f"{base}_{k}"
        self.pris[s.lower()] = nom
        return s


# ---------------------------------------------------------------- matériaux

def image_moyenne(img, cache):
    """Couleur moyenne linéaire d'une image (échantillonnée), ou None si elle est illisible."""
    if img.name in cache:
        return cache[img.name]
    res = None
    try:
        w, h = img.size
        if w and h and img.channels >= 3:
            a = np.empty(w * h * img.channels, np.float32)
            img.pixels.foreach_get(a)
            a = a.reshape(-1, img.channels)
            a = a[:: max(1, len(a) // 40000)]
            res = tuple(float(x) for x in a[:, :3].mean(axis=0))
    except Exception:
        res = None
    cache[img.name] = res
    return res


def rampe(node, t):
    cr = node.color_ramp
    return tuple(cr.evaluate(t))[:3]


class Estime:
    """Couleur approchée d'un matériau : parcourt le graphe en amont de « Base Color »."""

    def __init__(self, cache):
        self.cache = cache
        self.profondeur = 0

    def val(self, sock, defaut=None):
        """-> (rgb, utilise_Col). Un socket libre rend sa valeur par défaut."""
        if not sock.is_linked:
            v = getattr(sock, "default_value", defaut)
            try:
                v = tuple(float(x) for x in v)[:3]
            except TypeError:
                v = (float(v),) * 3 if v is not None else (0.5, 0.5, 0.5)
            return v, False
        if self.profondeur > 40:
            return (0.5, 0.5, 0.5), False
        lk = sock.links[0]
        self.profondeur += 1
        try:
            return self.noeud(lk.from_node, lk.from_socket)
        finally:
            self.profondeur -= 1

    def noeud(self, n, out):
        t = n.bl_idname
        if t == "ShaderNodeAttribute":
            return (1., 1., 1.), n.attribute_name in ("Col", "Color")
        if t == "ShaderNodeVertexColor":
            return (1., 1., 1.), True
        if t == "ShaderNodeRGB":
            return tuple(out.default_value)[:3], False
        if t == "ShaderNodeTexImage":
            m = image_moyenne(n.image, self.cache) if n.image else None
            return (m or (.5, .5, .5)), False
        if t in ("ShaderNodeMix", "ShaderNodeMixRGB"):
            if t == "ShaderNodeMix":
                if n.data_type != "RGBA":
                    return (.5, .5, .5), False
                f, a, b = n.inputs[0], n.inputs[6], n.inputs[7]
                bl = n.blend_type
            else:
                f, a, b = n.inputs[0], n.inputs[1], n.inputs[2]
                bl = n.blend_type
            (ca, ua), (cb, ub) = self.val(a), self.val(b)
            fv = 0.5 if f.is_linked else float(f.default_value)
            if bl == "MULTIPLY":
                k = 1 if f.is_linked else fv
                c = tuple(x * (1 - k) + x * y * k for x, y in zip(ca, cb))
            elif ua != ub:              # un côté porte Col : il domine, l'autre ne sert qu'en nuance
                c = ca if ua else cb
            else:
                c = tuple(x * (1 - fv) + y * fv for x, y in zip(ca, cb))
            return c, ua or ub
        if t == "ShaderNodeValToRGB":
            return rampe(n, .5), False
        if t in ("ShaderNodeHueSaturation",):
            return self.val(n.inputs["Color"])
        if t in ("ShaderNodeGamma", "ShaderNodeBrightContrast", "ShaderNodeInvert"):
            return self.val(n.inputs["Color"])
        if t == "ShaderNodeVectorMath" or t == "ShaderNodeMath":
            return (.5, .5, .5), False
        return (.5, .5, .5), False


def cherche_principled(mat):
    """Principled BSDF principal : celui que lit la sortie de matériau (en suivant les Mix Shader), sinon le premier."""
    nt = mat.node_tree
    if not nt:
        return None, set()
    types = set()

    def amont(sock, vu):
        if not sock.is_linked:
            return None
        n = sock.links[0].from_node
        if n.name in vu:
            return None
        vu.add(n.name)
        types.add(n.bl_idname)
        if n.bl_idname == "ShaderNodeBsdfPrincipled":
            return n
        for s in n.inputs:
            if s.type == "SHADER":
                r = amont(s, vu)
                if r:
                    return r
        return None

    out = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial" and n.is_active_output), None) \
        or next((n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"), None)
    p = amont(out.inputs["Surface"], set()) if out else None
    if not p:
        p = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    return p, types


def parcourt(nt, rep, vus=None):
    """Tous les nœuds d'un arbre, groupes compris."""
    vus = vus if vus is not None else set()
    for n in nt.nodes:
        yield n, nt
        if n.bl_idname == "ShaderNodeGroup" and n.node_tree and n.node_tree.name not in vus:
            vus.add(n.node_tree.name)
            yield from parcourt(n.node_tree, rep, vus)


def role_image(n, nt):
    """Prise du Principled à laquelle mène une image (BaseColor, Roughness, Normal...), en descendant les liens."""
    vus, fil = set(), [n]
    while fil:
        c = fil.pop(0)
        for o in c.outputs:
            for lk in o.links:
                d = lk.to_node
                if d.bl_idname == "ShaderNodeBsdfPrincipled":
                    return lk.to_socket.name.replace(" ", "")
                if d.name not in vus:
                    vus.add(d.name)
                    fil.append(d)
    return "?"


def decrit_materiaux(mats, noms, cache):
    res = {}
    for m in mats:
        d = {"slot": noms.sur(m.name)}              # nom de l'emplacement de matériau dans les FBX
        d["instance"] = "MI_" + d["slot"]           # nom de l'instance de matériau créée par l'importeur
        if not m.node_tree:
            d.update(lit=[], approx_color=[.5, .5, .5])
            res[m.name] = d
            continue
        attrs, images, flags = set(), [], set()
        for n, nt in parcourt(m.node_tree, res):
            t = n.bl_idname
            if t == "ShaderNodeAttribute":
                attrs.add((n.attribute_name, n.attribute_type))
            elif t == "ShaderNodeVertexColor":
                attrs.add((n.layer_name or "Col", "GEOMETRY"))
            elif t == "ShaderNodeTexImage" and n.image:
                p = bpy.path.abspath(n.image.filepath, library=n.image.library) if n.image.filepath else ""
                images.append({"image": n.image.name, "fichier": str(Path(p)) if p else "", "taille": list(n.image.size),
                               "espace": n.image.colorspace_settings.name, "role": role_image(n, nt) if nt is m.node_tree else "?",
                               "empaquetee": n.image.packed_file is not None})
            elif t == "ShaderNodeTexCoord":
                if any(o.is_linked for o in n.outputs):
                    flags.update("coord_" + o.name.lower() for o in n.outputs if o.is_linked)
            elif t == "ShaderNodeNewGeometry":
                flags.update("geometrie_" + o.name.lower().replace(" ", "_") for o in n.outputs if o.is_linked)
            elif t == "ShaderNodeUVMap":
                flags.add("uvmap")
            elif t == "ShaderNodeObjectInfo":
                flags.update("objet_" + o.name.lower().replace(" ", "_") for o in n.outputs if o.is_linked)
            elif t == "ShaderNodeBsdfTransparent":
                flags.add("transparent")
            elif t == "ShaderNodeBsdfTranslucent":
                flags.add("translucide")
            elif t == "ShaderNodeEmission":
                flags.add("emission")
            elif t == "ShaderNodeMapRange" and False:
                pass
        # attributs lus : nom -> types de source (GEOMETRY = sommet/face, INSTANCER = copie, OBJECT)
        lit = {}
        for a, k in attrs:
            lit.setdefault(a, set()).add(k)
        d["lit"] = {a: sorted(k) for a, k in sorted(lit.items())}
        d["images"] = images
        d["indices"] = sorted(flags)
        p, shader_types = cherche_principled(m)
        d["shaders"] = sorted(shader_types)
        if p:
            es = Estime(cache)
            col, ucol = es.val(p.inputs["Base Color"])
            rug, _ = es.val(p.inputs["Roughness"])
            met, _ = es.val(p.inputs["Metallic"])
            alpha, _ = es.val(p.inputs["Alpha"])
            em, _ = es.val(p.inputs["Emission Color"])
            ems = p.inputs["Emission Strength"].default_value if not p.inputs["Emission Strength"].is_linked else 1.
            tr = p.inputs["Transmission Weight"].default_value if "Transmission Weight" in p.inputs else 0.
            d["approx_color"] = [round(c, 4) for c in col]
            d["color_depend_de_Col"] = ucol
            d["approx_roughness"] = round(float(np.clip(rug[0], 0, 1)), 3)
            d["approx_metallic"] = round(float(np.clip(met[0], 0, 1)), 3)
            d["approx_alpha"] = round(float(np.clip(alpha[0], 0, 1)), 3)
            d["transmission"] = round(float(tr), 3)
            d["approx_emission"] = [round(c * ems, 4) for c in em] if (ems > 0 and max(em) > 0.01 and (p.inputs["Emission Color"].is_linked or max(em) > 0.01)) else [0, 0, 0]
        else:
            d["approx_color"] = [.5, .5, .5]
            d["color_depend_de_Col"] = False
        d["double_face"] = not m.use_backface_culling
        res[m.name] = d
    return res


# ---------------------------------------------------------------- FBX

OPTIONS_FBX = dict(
    use_selection=True, use_visible=False, use_active_collection=False, global_scale=1.0, apply_unit_scale=True,
    apply_scale_options="FBX_SCALE_NONE", object_types={"MESH"}, use_mesh_modifiers=True, mesh_smooth_type="OFF",
    use_mesh_edges=False, use_triangles=False, use_tspace=False, colors_type="LINEAR", prioritize_active_color=False,
    add_leaf_bones=False, bake_anim=False, axis_forward="-Y", axis_up="Z", path_mode="STRIP", embed_textures=False,
    use_custom_props=False, bake_space_transform=False,
)


VITRAGES = ("pane", "boutique")     # matériaux dont `Col` porte des dimensions en mètres (voir echelle_col_vitrages)


def echelle_col_vitrages(me):
    """`Col` des vitrages (pane : largeur, hauteur, sol sous la vitre ; boutique : idem, genre + couleur du mur) est en mètres, donc au-delà de 1 :
    Unreal garde les couleurs de sommet sur 8 bits entre 0 et 1. On les divise par 10 ; le matériau d'Unreal les remultiplie (docs/UNREAL.md)."""
    n = len(me.polygons)
    mi = np.empty(n, np.int32)
    me.polygons.foreach_get("material_index", mi)
    idx = [i for i, m in enumerate(me.materials) if m and m.name in VITRAGES]
    sel = np.isin(mi, idx)
    if not sel.any():
        return
    start, tot = np.empty(n, np.int32), np.empty(n, np.int32)
    me.polygons.foreach_get("loop_start", start)
    me.polygons.foreach_get("loop_total", tot)
    boucles = np.concatenate([np.arange(s, s + t) for s, t in zip(start[sel], tot[sel])])
    ca = me.color_attributes["Col"]
    c = np.empty(len(me.loops) * 4, np.float32)
    ca.data.foreach_get("color", c)
    c = c.reshape(-1, 4)
    c[boucles, :3] /= 10.0
    ca.data.foreach_set("color", c.ravel())


CELLULE = 128.0          # taille (m) des cases de World Partition : copies et grands maillages sont découpés selon cette grille
GRAND = 300.0            # un maillage unique plus large que cela (sol, fils, cours) est découpé en cases


def cellule(x, y):
    return int(math.floor(x / CELLULE)), int(math.floor(y / CELLULE))


def nom_cellule(i, j):
    return f"{'m' if i < 0 else 'p'}{abs(i)}_{'m' if j < 0 else 'p'}{abs(j)}"


def convexe(f):
    P = np.array([v.co[:] for v in f.verts])
    n = np.zeros(3)
    for i in range(len(P)):
        n += np.cross(P[i], P[(i + 1) % len(P)])
    L = np.linalg.norm(n)
    if L < 1e-12:
        return False
    n /= L
    c = np.array([np.cross(P[(i + 1) % len(P)] - P[i], P[(i + 2) % len(P)] - P[(i + 1) % len(P)]) @ n for i in range(len(P))])
    return bool((c > -1e-7).all() or (c < 1e-7).all())


def eventail(bmesh, bm, f):
    """Découpe un polygone à plus de 4 côtés en triangles. Polygone convexe (cas de tous ceux de la ville) : en éventail depuis le
    premier sommet, ce qui garde UV et couleurs. Les triangulations de bmesh (BEAUTY, EAR_CLIP) bloquent sur certains grands polygones."""
    if convexe(f):
        vs = list(f.verts)
        cur = f
        for k in range(2, len(vs) - 1):
            nf, _ = bmesh.utils.face_split(cur, vs[0], vs[k])
            cur = nf if vs[-1] in nf.verts else cur
    else:
        concave(bm, f)


def concave(bm, f):
    """Polygone non convexe : découpe de `mathutils.geometry.tessellate_polygon` (rapide, robuste) ; UV et couleurs sont recopiés
    depuis les coins d'origine. (`bmesh.ops.triangulate` boucle sans fin sur certains de ces polygones, jusqu'à plus de 15 Go.)"""
    from mathutils import geometry
    vs = list(f.verts)
    ls = list(f.loops)
    tris = geometry.tessellate_polygon([[v.co.copy() for v in vs]])
    nouvelles = []
    for t in tris:
        try:
            nf = bm.faces.new([vs[i] for i in t], f)
        except ValueError:                                  # triangle déjà présent ou dégénéré
            continue
        for ln, i in zip(nf.loops, t):
            ln.copy_from(ls[i])
        nouvelles.append(nf)
    if nouvelles:
        bm.faces.remove(f)


class Scene:
    """Prépare les objets pour l'export (tout visible et sélectionnable) et écrit un FBX par objet."""

    def __init__(self):
        self.sc = bpy.context.scene
        self.vl = self.sc.view_layers[0]
        self.tmp = bpy.data.collections.new("_export_tmp")
        self.sc.collection.children.link(self.tmp)

        def decouvre(lc):
            lc.exclude = False
            lc.hide_viewport = False
            for c in lc.children:
                decouvre(c)

        decouvre(self.vl.layer_collection)

    def fbx(self, ob, chemin):
        for o in self.vl.objects:
            if o.select_get():
                o.select_set(False)
        ob.hide_viewport = False
        ob.hide_set(False)
        ob.select_set(True)
        self.vl.objects.active = ob
        chemin.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.export_scene.fbx(filepath=str(chemin), **OPTIONS_FBX)
        ob.select_set(False)

    def copie(self, ob, nom, zone=None, monde=True):
        """Copie temporaire d'un objet : transformation appliquée (monde), faces hors zone supprimées, tout en triangles : polygones à plus de
        4 côtés en éventail (voir `eventail`), quadrilatères par une diagonale (bmesh.ops.triangulate bloque sur les maillages dégénérés).
        Rend None si l'objet n'a besoin de rien (le fichier peut être écrit d'après l'original)."""
        me = ob.data
        n = len(me.polygons)
        tot = np.empty(n, np.int32)
        me.polygons.foreach_get("loop_total", tot)
        vitrage = any(m and m.name in VITRAGES for m in me.materials) and "Col" in me.color_attributes
        if not zone and not monde and tot.max(initial=0) <= 3 and not vitrage:
            return None                                  # déjà en triangles
        me = me.copy()
        if vitrage:
            echelle_col_vitrages(me)
        if monde:
            me.transform(ob.matrix_world)
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        if zone:
            c = np.empty(n * 3, np.float32)
            me.polygons.foreach_get("center", c)
            c = c.reshape(-1, 3)
            dehors = (c[:, 0] < zone[0]) | (c[:, 0] > zone[2]) | (c[:, 1] < zone[1]) | (c[:, 1] > zone[3])
            if dehors.any():
                bm.faces.ensure_lookup_table()
                bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(dehors)[0]], context="FACES")
        # tout en triangles : l'importeur FBX d'Unreal refuse (« unable to triangulate ») certains maillages dégénérés
        for f in [f for f in bm.faces if len(f.verts) > 4]:
            eventail(bmesh, bm, f)
        for f in [f for f in bm.faces if len(f.verts) == 4]:       # quadrilatères : coupés par la diagonale la plus courte
            v = list(f.verts)
            a, b = ((v[0], v[2]), (v[1], v[3])) if (v[0].co - v[2].co).length_squared <= (v[1].co - v[3].co).length_squared else ((v[1], v[3]), (v[0], v[2]))
            try:
                bmesh.utils.face_split(f, *a)
            except ValueError:
                try:
                    bmesh.utils.face_split(f, *b)
                except ValueError:                                # quadrilatère dégénéré (sommet répété) : sans surface, on le retire
                    bmesh.ops.delete(bm, geom=[f], context="FACES")
        bm.to_mesh(me)
        bm.free()
        o2 = bpy.data.objects.new(nom, me)
        self.tmp.objects.link(o2)
        return o2

    def decoupe(self, o2):
        """Coupe un objet temporaire en un objet par case de CELLULE mètres (d'après le centre des faces). -> [(case, objet)]
        Découpe en dichotomie (un axe à la fois) : chaque face est copiée log2(nombre de cases) fois, pas autant que de cases."""
        import bmesh
        me0 = o2.data
        n = len(me0.polygons)
        c = np.empty(n * 3, np.float32)
        me0.polygons.foreach_get("center", c)
        ij = np.floor(c.reshape(-1, 3)[:, :2] / CELLULE).astype(np.int64)
        res = []

        def garde(me, masque):
            m2 = me.copy()
            bm = bmesh.new()
            bm.from_mesh(m2)
            bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[bm.faces[q] for q in np.nonzero(~masque)[0]], context="FACES")
            bm.to_mesh(m2)
            bm.free()
            return m2

        def rec(me, cases, possede):
            cles = np.unique(cases, axis=0)
            if len(cles) == 1:
                ob2 = bpy.data.objects.new(f"{o2.name}_{len(res)}", me)
                self.tmp.objects.link(ob2)
                res.append(((int(cles[0][0]), int(cles[0][1])), ob2))
                return
            ax = 0 if len(np.unique(cles[:, 0])) >= len(np.unique(cles[:, 1])) else 1
            vals = np.unique(cles[:, ax])
            seuil = vals[len(vals) // 2]
            bas = cases[:, ax] < seuil
            for masque in (bas, ~bas):
                rec(garde(me, masque), cases[masque], True)
            if possede:
                bpy.data.meshes.remove(me)

        rec(me0, ij, False)
        if len(res) > 1:
            self.jette(o2)
        return res

    def jette(self, o2):
        me = o2.data
        bpy.data.objects.remove(o2)
        bpy.data.meshes.remove(me)


def infos_maillage(me, noms_mat):
    """Triangles, matériaux réellement utilisés, boîte englobante (mètres, repère Blender)."""
    n = len(me.polygons)
    if not n:
        return None
    mi = np.empty(n, np.int32)
    me.polygons.foreach_get("material_index", mi)
    nv = len(me.vertices)
    co = np.empty(nv * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    tri = np.empty(n, np.int32)
    me.polygons.foreach_get("loop_total", tri)
    used = sorted(set(int(i) for i in np.unique(mi)))
    mats = [me.materials[i].name if i < len(me.materials) and me.materials[i] else "" for i in used]
    return {"triangles": int((tri - 2).sum()), "materiaux": mats,
            "boite": [[round(float(x), 3) for x in co.min(axis=0)], [round(float(x), 3) for x in co.max(axis=0)]],
            "uv": len(me.uv_layers) > 0, "Col": "Col" in me.color_attributes,
            "attributs": {a.name: f"{a.domain}/{a.data_type}" for a in me.attributes if not a.name.startswith(".")
                          and a.name not in ("position", "material_index", "sharp_face", "UVMap", "Col")}}


# ---------------------------------------------------------------- copies

def lit_copies(ob):
    me = ob.data
    n = len(me.vertices)
    out = np.zeros((n, 16), np.float32)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    out[:, 0:3] = co.reshape(-1, 3)
    for nom, col in (("rot", 3), ("scl", 6), ("tint", 9), ("tint2", 12)):
        a = me.attributes.get(nom)
        if a is None:
            out[:, col:col + 3] = 1.0 if nom != "rot" else 0.0
            continue
        v = np.empty(n * 3, np.float32)
        a.data.foreach_get("vector", v)
        out[:, col:col + 3] = v.reshape(-1, 3)
    a = me.attributes.get("rnd")
    if a is not None:
        v = np.empty(n, np.float32)
        a.data.foreach_get("value", v)
        out[:, 15] = v
    return out


def module_de(ob, mods):
    """Module copié par un objet inst_* : nœud Object Info non-léger du modificateur, sinon déduit du nom."""
    for m in ob.modifiers:
        if m.type == "NODES" and m.node_group:
            for n in m.node_group.nodes:
                if n.bl_idname == "GeometryNodeObjectInfo":
                    o = n.inputs["Object"].default_value
                    if o is not None and o.name in mods:
                        return o.name
    nom = ob.name[5:] if ob.name.startswith("inst_") else ob.name
    return nom if nom in mods else None


# ---------------------------------------------------------------- caméras

def lit_shots():
    """Exécute la table `shots` de build_city.py (sans lancer la construction) : soleil, exposition, tailles d'image."""
    src = (HERE / "build_city.py").read_text(encoding="utf-8")
    a, b = src.index("HDR = "), src.index("def main():")
    ns = {"math": math, "Vector": Vector}
    sys.path.insert(0, str(HERE))
    from meshbuf import Frame
    ns["Frame"] = Frame
    exec(compile(src[a:b], "build_city(shots)", "exec"), ns)
    return ns


def ue_pose(pos, avant, haut=(0, 0, 1)):
    """Position (m) et direction de visée en repère Blender -> repère Unreal (cm, degrés)."""
    f = Vector(avant).normalized()
    fu = Vector((f.x, -f.y, f.z))
    yaw = math.degrees(math.atan2(fu.y, fu.x))
    pitch = math.degrees(math.asin(max(-1, min(1, fu.z))))
    return {"lieu_cm": [round(100 * pos[0], 2), round(-100 * pos[1], 2), round(100 * pos[2], 2)],
            "rotation_deg": {"pitch": round(pitch, 3), "yaw": round(yaw, 3), "roll": 0.0}}


def cameras(city_json, interieur):
    try:
        ns = lit_shots()
        city = json.loads(city_json.read_text(encoding="utf-8"))
        city["subtropical"] = True
        table = ns["shots"](city)
        sizes, shifts, inter = ns["SIZE"], ns["SHIFT"], ns["INTERIEUR"]
    except Exception as e:                       # repli : seulement les caméras de la scène
        log("shots illisible (", e, ") : caméras de la scène seules")
        table, sizes, shifts, inter = {}, {}, {}, set()
    res = {}
    for o in bpy.data.objects:
        if o.type != "CAMERA" or not o.name.startswith("cam_"):
            continue
        nom = o.name[4:]
        if nom in inter and not interieur:
            continue
        cd = o.data
        pos = o.matrix_world.translation
        avant = -(o.matrix_world.to_3x3() @ Vector((0, 0, 1)))
        w, h = sizes.get(nom, (1920, 1080))
        lens, sensor = cd.lens, cd.sensor_width
        if w >= h:                               # sensor_fit AUTO : la largeur de capteur couvre le grand côté
            hfov = 2 * math.atan(sensor / 2 / lens)
        else:
            vfov = 2 * math.atan(sensor / 2 / lens)
            hfov = 2 * math.atan(math.tan(vfov / 2) * w / h)
        d = {"lieu_m": [round(x, 3) for x in pos], "visee": [round(x, 5) for x in avant.normalized()],
             "cible_m": [round(x, 3) for x in table[nom][1]] if nom in table else None,
             "focale_mm": lens, "capteur_mm": sensor, "shift_y": shifts.get(nom, cd.shift_y),
             "resolution": [w, h], "fov_horizontal_deg": round(math.degrees(hfov), 3),
             "unreal": ue_pose(pos, avant)}
        if nom in table:
            _p, _t, _l, el, az, ngt, expo = table[nom]
            d.update(soleil_elevation_deg=el, soleil_azimut_deg=az, nuit=bool(ngt), ambiance=ngt if isinstance(ngt, str) else None,
                     exposition_blender=expo, exposition_ciel_hdr=ns["HDR"])
        res[nom] = d
    return res


# ---------------------------------------------------------------- intérieur de la cathédrale

LOURD = 20000          # un objet de l'intérieur de plus de faces est une statue ou un retable : groupe sans collision fine
GROUPES_INTERIEUR = {   # nom du FBX réuni -> (collision, % de triangles gardés pour la collision complexe de Nanite)
    "interieur_structure": ("complexe", 1.0),     # murs, sol, colonnes, voûte, galeries, orgue, chaire, vitraux : le promeneur y bute
    "interieur_bancs": ("complexe", 1.0),
    "interieur_lustres": ("aucune", 0.0),
    "interieur_statues": ("complexe", 0.03),      # statues, retables : une enveloppe grossière suffit
}


def groupe_interieur(ob):
    n = ob.name
    if n.startswith("COQ_banc"):
        return "interieur_bancs"
    if n.startswith("COQ_lustre"):
        return "interieur_lustres"
    if len(ob.data.polygons) > LOURD:
        return "interieur_statues"
    return "interieur_structure"


def fusionne(sc, objs, nom):
    """Réunit des objets temporaires (déjà en repère du monde) en un seul maillage, matériaux compris."""
    bpy.context.view_layer.update()
    for o in sc.vl.objects:
        if o.select_get():
            o.select_set(False)
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    sc.vl.objects.active = objs[0]
    bpy.ops.object.join()
    r = sc.vl.objects.active
    r.name = nom
    r.data.name = nom
    return r


def export_interieur(a, d, out, blend):
    """Collection Interieur_cathedrale : un FBX par groupe (structure, bancs, lustres, statues) en coordonnées de la ville, les lampes et les vues
    de la scène, le manifeste des matériaux utilisés. Écrit dans `out` (défaut <dir>/unreal_interieur)."""
    C = bpy.data.collections
    if "Interieur_cathedrale" not in C:
        sys.exit("pas de collection Interieur_cathedrale dans " + str(blend))
    ci = C["Interieur_cathedrale"]
    sc = Scene()
    noms_mat = Noms()
    defaut = bpy.data.materials.new("M_defaut_interieur")            # emplacements sans matériau (statues, lustres...) : un gris neutre
    groupes = {k: [] for k in GROUPES_INTERIEUR}
    vides = []
    for ob in sorted(ci.all_objects, key=lambda o: o.name):
        if ob.type != "MESH" or not len(ob.data.polygons):
            continue
        o2 = sc.copie(ob, ob.name, monde=True)
        for i, m in enumerate(o2.data.materials):
            if m is None:
                o2.data.materials[i] = defaut
                vides.append(ob.name)
        if not o2.data.materials:
            o2.data.materials.append(defaut)
            vides.append(ob.name)
        uvs = o2.data.uv_layers                      # une seule couche, toujours « UVMap » : sinon la fusion garde « Float2 » et « UVMap » côte à côte (damier, voûte, drapeaux sur le 2e canal)
        if uvs:
            uvs[0].name = "UVMap"
        else:
            uvs.new(name="UVMap")
        groupes[groupe_interieur(ob)].append(o2)
    log("objets par groupe :", {k: len(v) for k, v in groupes.items()}, "; emplacements sans matériau :", sorted(set(vides))[:12])
    info = {}
    utilises = set()
    for nom, objs in groupes.items():
        if not objs:
            continue
        r = fusionne(sc, objs, nom)
        im = infos_maillage(r.data, {})
        sc.fbx(r, out / "meshes" / f"{nom}.fbx")
        collision, pct = GROUPES_INTERIEUR[nom]
        im.update(safe=nom, fbx=f"meshes/{nom}.fbx", collision=collision, repli_nanite=pct, objets=len(objs))
        info[nom] = im
        utilises.update(m.name for m in r.data.materials if m)
        log("  ", nom, im["triangles"], "triangles,", len(objs), "objets,", len(im["materiaux"]), "matériaux")
    cache = {}
    mats = decrit_materiaux([m for m in bpy.data.materials if m.name in utilises], noms_mat, cache)
    for m, v in mats.items():
        v["utilise_par"] = sum(1 for g in info.values() if m in g["materiaux"])
    # lampes (repère Unreal : x, -y, z en cm ; visée = axe -Z de la lampe)
    lumieres = []
    for o in sorted(ci.all_objects, key=lambda o: o.name):
        if o.type != "LIGHT":
            continue
        ld = o.data
        w = o.matrix_world
        av = -(w.to_3x3() @ Vector((0, 0, 1)))
        av = av.normalized()
        L = {"nom": o.name, "type": ld.type, "watts": round(ld.energy, 3), "couleur": [round(c, 4) for c in ld.color],
             "lieu_cm": [round(100 * w.translation.x, 2), round(-100 * w.translation.y, 2), round(100 * w.translation.z, 2)],
             "visee_deg": {"pitch": round(math.degrees(math.asin(max(-1, min(1, av.z)))), 3), "yaw": round(math.degrees(math.atan2(-av.y, av.x)), 3)},
             "rayon_cm": round(100 * getattr(ld, "shadow_soft_size", 0.0), 2)}
        if ld.type == "SPOT":
            L.update(angle_deg=round(math.degrees(ld.spot_size), 2), fondu=round(ld.spot_blend, 3))
        if ld.type == "AREA":
            L.update(taille_cm=[round(100 * ld.size, 1), round(100 * (ld.size_y if ld.shape == "RECTANGLE" else ld.size), 1)])
        lumieres.append(L)
    # vues intérieures de la scène (cam_entree, cam_orgue...)
    vues = {}
    for o in bpy.data.objects:
        if o.type == "CAMERA" and o.name in ("cam_entree", "cam_orgue"):
            pos = o.matrix_world.translation
            avant = -(o.matrix_world.to_3x3() @ Vector((0, 0, 1)))
            cd = o.data
            vues[o.name[4:]] = {"lieu_m": [round(x, 3) for x in pos], "unreal": ue_pose(pos, avant), "focale_mm": cd.lens, "capteur_mm": cd.sensor_width}
    sol = next((o for o in ci.all_objects if o.name == "COQ_sol_damier"), None)
    zsol = max((o.matrix_world @ Vector(v.co)).z for o in [sol] for v in o.data.vertices) if sol else 0.5
    mn = [min(i["boite"][0][k] for i in info.values()) for k in range(3)]
    mx = [max(i["boite"][1][k] for i in info.values()) for k in range(3)]
    lx = [L["lieu_cm"][0] for L in lumieres if L["nom"].startswith("lampe_lustre_0")]
    man = {"format": "cityforge-unreal-interieur/1", "source": str(blend), "unites": "FBX en mètres, repère Blender (comme meshes/ de la ville) ; lumières et vues en cm Unreal",
           "meshes": info, "materiaux": mats, "lumieres": lumieres, "vues": vues, "sol_z_m": round(zsol, 3), "boite_m": [mn, mx],
           "axe_nef_x_cm": round(sum(lx) / len(lx), 1) if lx else None}
    (out / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    log("manifest.json écrit :", len(lumieres), "lampes,", len(mats), "matériaux, sol à z =", man["sol_z_m"], "m")


# ---------------------------------------------------------------- intérieur du Napoléon

GROUPES_NAPOLEON = {    # nom du FBX réuni -> (collision, % de triangles gardés pour la collision complexe de Nanite)
    "napoleon_structure": ("complexe", 1.0),      # murs, sol, plafond, solives, fenêtres, arrière-bar, comptoir : le promeneur y bute
    "napoleon_tables": ("complexe", 1.0),
    "napoleon_chaises": ("aucune", 0.0),          # chaises et tabourets (pieds de 2,5 cm) : sans collision, le promeneur les traverse plutôt que d'être bloqué
    "napoleon_decor": ("aucune", 0.0),            # bouteilles, cadres et tableaux, buste, verres, plantes
    "napoleon_lustres": ("aucune", 0.0),          # lanternes, chaînes, appliques, ventilateurs (Nanite coupé : bras de laiton de 8 mm)
}
STRUCTURE_NAP = {"murs", "sol", "plafond", "solives", "pilier_griffonne", "fenetres_bois", "fenetres_verre", "grilles", "persiennes", "arriere_bar",
                 "comptoir", "caisse", "conduits", "conduits2", "courette"}
UV_NAP = {                                      # mètres par répétition de la texture, pour les faces sans UV (projection « boîte » dans le repère du plan)
    "NAP_M_enduit": 2.4, "NAP_M_carreaux": 1.28, "NAP_M_planches": 1.0, "NAP_M_solive": 1.0, "NAP_M_graf_bois": 1.6,
}


ETIQUETTES_NAP = [(0.0, (0.88, 0.82, 0.66)), (0.12, (0.58, 0.07, 0.05)), (0.25, (0.07, 0.07, 0.09)), (0.38, (0.80, 0.64, 0.22)),
                  (0.50, (0.10, 0.25, 0.14)), (0.63, (0.20, 0.30, 0.55)), (0.76, (0.72, 0.38, 0.12)), (0.88, (0.78, 0.76, 0.72))]
BOUCHONS_NAP = [(0.0, (0.03, 0.025, 0.02)), (0.35, (0.65, 0.48, 0.15)), (0.6, (0.45, 0.05, 0.04)), (0.85, (0.55, 0.55, 0.52))]


def couleur_nap(ob, mat):
    """Couleur de sommet qui remplace ce que les matériaux de Blender lisent sur l'objet (`Color`, `Random`) : après la fusion en cinq maillages,
    l'objet n'existe plus. Cadres et verre des bouteilles : la couleur de l'objet ; étiquettes et bouchons : la rampe du matériau au « hasard » de l'objet
    (graine : nom de l'objet, mêmes rampes que mat_salles.py, sans la bande sombre de l'étiquette). Rend None si le matériau n'en lit pas."""
    if mat in ("NAP_M_cadre", "NAP_M_verre_bouteille"):
        return tuple(ob.color[:3])
    rampe = ETIQUETTES_NAP if mat == "NAP_M_etiquette" else BOUCHONS_NAP if mat == "NAP_M_bouchon" else None
    if rampe is None:
        return None
    r = (zlib.crc32(ob.name.encode("utf-8")) % 100000) / 100000.0
    return [c for t, c in rampe if t <= r][-1]


def prepare_objet_nap(ob, o2, dore):
    """Emplacements de matériau portés par l'objet (images des cadres) mis dans le maillage ; couleur de sommet `Col` ; cadres dorés = autre matériau."""
    me = o2.data
    for i, sl in enumerate(ob.material_slots):
        if sl.material and i < len(me.materials):
            me.materials[i] = sl.material
    n = len(me.polygons)
    nl = len(me.loops)
    if "Col" in me.color_attributes:
        me.color_attributes.remove(me.color_attributes["Col"])
    ca = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    col = np.ones((nl, 4), np.float32)
    mi, tot = np.empty(n, np.int32), np.empty(n, np.int32)
    me.polygons.foreach_get("material_index", mi)
    me.polygons.foreach_get("loop_total", tot)
    mi_l = np.repeat(mi, tot)
    for i, m in enumerate(me.materials):
        nom = m.name if m else ""
        c = couleur_nap(ob, nom)
        if c is not None:
            col[mi_l == i, :3] = c
        if nom == "NAP_M_cadre" and ob.color[3] > 0.5:
            me.materials[i] = dore
    ca.data.foreach_set("color", col.ravel())


def groupe_napoleon(ob):
    n = ob.name[4:] if ob.name.startswith("NAP_") else ob.name
    n = n.split(".")[0]
    if n in STRUCTURE_NAP:
        return "napoleon_structure"
    if n == "table":
        return "napoleon_tables"
    if n in ("chaise", "tabouret"):
        return "napoleon_chaises"
    if n in ("lanterne", "chaine", "applique", "applique_arc", "ventilateur", "detecteur", "enceinte"):
        return "napoleon_lustres"
    return "napoleon_decor"


def uv_boite_napoleon(o2, inv):
    """Faces sans UV (tous les coins à (0, 0) : le plan du Napoléon n'en donne pas, ses matériaux lisent les coordonnées d'objet) : projection
    « boîte » sur l'axe dominant de la normale, en mètres dans le repère du plan (`inv` : monde -> plan) divisés par l'échelle du matériau."""
    me = o2.data
    n = len(me.polygons)
    if not n:
        return 0
    uvl = me.uv_layers[0] if me.uv_layers else me.uv_layers.new(name="UVMap")
    nl = len(me.loops)
    uv = np.empty(nl * 2, np.float32)
    uvl.uv.foreach_get("vector", uv)
    uv = uv.reshape(-1, 2)
    deb, tot = np.empty(n, np.int32), np.empty(n, np.int32)
    me.polygons.foreach_get("loop_start", deb)
    me.polygons.foreach_get("loop_total", tot)
    poly = np.repeat(np.arange(n), tot)
    ordre = np.concatenate([np.arange(s, s + t) for s, t in zip(deb, tot)])
    sans = np.ones(n, bool)
    np.logical_and.at(sans, poly, (np.abs(uv[ordre]).max(axis=1) < 1e-9))
    if not sans.any():
        return 0
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3).astype(np.float64)
    vi = np.empty(nl, np.int32)
    me.loops.foreach_get("vertex_index", vi)
    R = np.array([list(r)[:3] for r in inv.to_3x3()])
    t = np.array(inv.translation)
    P = (co[vi] @ R.T) + t
    nm = np.empty(n * 3, np.float32)
    me.polygons.foreach_get("normal", nm)
    nm = np.abs(nm.reshape(-1, 3) @ R.T)
    ax = nm.argmax(axis=1)
    mi = np.empty(n, np.int32)
    me.polygons.foreach_get("material_index", mi)
    ech = np.array([UV_NAP.get(me.materials[i].name if i < len(me.materials) and me.materials[i] else "", 1.0) for i in range(max(1, len(me.materials)))])
    e = ech[np.minimum(mi, len(ech) - 1)]
    a = ax[poly]
    u = np.where(a == 0, P[:, 1], P[:, 0])
    v = np.where(a == 2, P[:, 1], P[:, 2])
    nouveau = np.stack([u, v], axis=1) / e[poly][:, None]
    cas = sans[poly]
    uv[ordre[cas[ordre]]] = nouveau[ordre[cas[ordre]]]
    uvl.uv.foreach_set("vector", uv.astype(np.float32).ravel())
    return int(sans.sum())


def export_napoleon(a, d, out, blend):
    """Collection Interieur_napoleon (blender/napoleon_int.py) : un FBX par groupe en coordonnées de la ville (plan en miroir : faces retournées),
    UV « boîte » aux faces sans UV, images générées (cadres, griffonnages) écrites en PNG, lampes, manifeste des matériaux. Dans `out`
    (défaut <dir>/unreal_interieur_napoleon)."""
    import bmesh
    C = bpy.data.collections
    if "Interieur_napoleon" not in C:
        sys.exit("pas de collection Interieur_napoleon dans " + str(blend) + " (references/napoleon_house absent à la construction ?)")
    ci = C["Interieur_napoleon"]
    rep = bpy.data.objects["NAP_repere"]
    M, inv = rep.matrix_world.copy(), rep.matrix_world.inverted()
    miroir = rep.matrix_world.determinant() < 0
    sc = Scene()
    noms_mat = Noms()
    defaut = bpy.data.materials.new("M_defaut_interieur")
    dore = bpy.data.materials.new("NAP_M_cadre_dore")
    groupes = {k: [] for k in GROUPES_NAPOLEON}
    vides, sans_uv = [], 0
    for ob in sorted(ci.all_objects, key=lambda o: o.name):
        if ob.type != "MESH" or not len(ob.data.polygons):
            continue
        o2 = sc.copie(ob, ob.name, monde=True)
        if miroir:                                    # matrice négative : Mesh.transform ne retourne pas les faces
            bm = bmesh.new()
            bm.from_mesh(o2.data)
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
            bm.to_mesh(o2.data)
            bm.free()
        prepare_objet_nap(ob, o2, dore)
        for i, m in enumerate(o2.data.materials):
            if m is None:
                o2.data.materials[i] = defaut
                vides.append(ob.name)
        if not o2.data.materials:
            o2.data.materials.append(defaut)
            vides.append(ob.name)
        uvs = o2.data.uv_layers
        if uvs:
            uvs[0].name = "UVMap"
        else:
            uvs.new(name="UVMap")
        sans_uv += uv_boite_napoleon(o2, inv)
        groupes[groupe_napoleon(ob)].append(o2)
    log("objets par groupe :", {k: len(v) for k, v in groupes.items()}, "; faces sans UV (projection boîte) :", sans_uv, "; emplacements sans matériau :", sorted(set(vides))[:12])
    info, utilises = {}, set()
    for nom, objs in groupes.items():
        if not objs:
            continue
        r = fusionne(sc, objs, nom)
        im = infos_maillage(r.data, {})
        sc.fbx(r, out / "meshes" / f"{nom}.fbx")
        collision, pct = GROUPES_NAPOLEON[nom]
        im.update(safe=nom, fbx=f"meshes/{nom}.fbx", collision=collision, repli_nanite=pct, objets=len(objs))
        info[nom] = im
        utilises.update(m.name for m in r.data.materials if m)
        log("  ", nom, im["triangles"], "triangles,", len(objs), "objets,", len(im["materiaux"]), "matériaux")
    (out / "textures").mkdir(exist_ok=True)
    for m in bpy.data.materials:                      # images générées en mémoire (cadres, griffonnages) : écrites en PNG pour Unreal
        if m.name not in utilises or not m.node_tree:
            continue
        for n in m.node_tree.nodes:
            if n.bl_idname == "ShaderNodeTexImage" and n.image and (n.image.packed_file or not n.image.filepath):
                img = n.image
                img.filepath_raw = str(out / "textures" / (re.sub(r"[^A-Za-z0-9_]", "_", img.name) + ".png"))
                img.file_format = "PNG"
                img.save()
    cache = {}
    mats = decrit_materiaux([m for m in bpy.data.materials if m.name in utilises], noms_mat, cache)
    for m, v in mats.items():
        v["utilise_par"] = sum(1 for g in info.values() if m in g["materiaux"])
    lumieres = []
    for o in sorted(ci.all_objects, key=lambda o: o.name):
        if o.type != "LIGHT":
            continue
        ld = o.data
        w = o.matrix_world
        av = -(w.to_3x3() @ Vector((0, 0, 1)))
        av = av.normalized()
        L = {"nom": o.name, "type": ld.type, "watts": round(ld.energy, 3), "couleur": [round(c, 4) for c in ld.color],
             "lieu_cm": [round(100 * w.translation.x, 2), round(-100 * w.translation.y, 2), round(100 * w.translation.z, 2)],
             "visee_deg": {"pitch": round(math.degrees(math.asin(max(-1, min(1, av.z)))), 3), "yaw": round(math.degrees(math.atan2(-av.y, av.x)), 3)},
             "rayon_cm": round(100 * getattr(ld, "shadow_soft_size", 0.0), 2)}
        if ld.type == "SPOT":
            L.update(angle_deg=round(math.degrees(ld.spot_size), 2), fondu=round(ld.spot_blend, 3))
        lumieres.append(L)
    mn = [min(i["boite"][0][k] for i in info.values()) for k in range(3)]
    mx = [max(i["boite"][1][k] for i in info.values()) for k in range(3)]
    plan = json.loads((HERE.parent / "references" / "napoleon_house" / "modele" / "plan_salles.json").read_text(encoding="utf-8"))
    man = {"format": "cityforge-unreal-interieur-napoleon/1", "source": str(blend),
           "unites": "FBX en mètres, repère Blender (comme meshes/ de la ville) ; lumières en cm Unreal ; `repere_monde` : plan (x, y, z) -> ville (mètres, repère Blender)",
           "meshes": info, "materiaux": mats, "lumieres": lumieres, "boite_m": [mn, mx], "miroir": miroir,
           "repere_monde": [list(r) for r in M], "ville": plan["ville"], "salle": plan["salle"],
           "portes_ouvertes": plan["portes_fenetres_rue"]["portes_ouvertes"], "baies_rue": plan["portes_fenetres_rue"]["centres_y"]}
    (out / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    log("manifest.json écrit :", len(lumieres), "lampes,", len(mats), "matériaux,", len(info), "FBX")



# ---------------------------------------------------------------- empreintes (export incrémental)

def code_fbx():
    """Empreinte du code qui fabrique les FBX (options, mise à l'échelle des vitrages, triangulation, découpe) : si on le modifie, tout est réécrit."""
    src = Path(__file__).read_text(encoding="utf-8") if "__file__" in globals() else (HERE / "export_unreal.py").read_text(encoding="utf-8")
    a = src.index("# ---------------------------------------------------------------- FBX")
    b = src.index("# ---------------------------------------------------------------- copies")
    return hashlib.blake2b(src[a:b].encode("utf-8"), digest_size=6).hexdigest()


CODE_FBX = code_fbx()


def _lit(coll, attr, dtype, n=1):
    a = np.empty(len(coll) * n, dtype)
    if len(coll):
        coll.foreach_get(attr, a)
    return a


def empreinte_mesh(me, matrice=None, zone=None):
    """Empreinte d'un maillage d'après les données de Blender : positions (arrondies au 1/100 mm), faces, indices de sommets, matériaux par face,
    couches d'UV, couleurs (`Col`...), noms des emplacements de matériaux ; avec la matrice du monde si le FBX est écrit en repère de la ville.
    Ne dépend ni du nom de l'objet ni de la date : même maillage, même empreinte."""
    h = hashlib.blake2b(digest_size=12)
    h.update(f"{CODE_FBX}|{zone}|{len(me.vertices)}|{len(me.polygons)}|{len(me.loops)}".encode())
    h.update(np.round(_lit(me.vertices, "co", np.float32, 3), 5).tobytes())
    h.update(_lit(me.polygons, "loop_total", np.int32).tobytes())
    h.update(_lit(me.polygons, "material_index", np.int32).tobytes())
    h.update(_lit(me.loops, "vertex_index", np.int32).tobytes())
    for uv in me.uv_layers:
        h.update(b"uv:" + uv.name.encode())
        h.update(np.round(_lit(uv.uv, "vector", np.float32, 2), 5).tobytes())
    for ca in me.color_attributes:
        h.update(b"col:" + ca.name.encode())
        h.update(np.round(_lit(ca.data, "color", np.float32, 4), 5).tobytes())
    h.update("|".join(m.name if m else "" for m in me.materials).encode())
    if matrice is not None:
        h.update(np.round(np.array([list(r) for r in matrice], np.float64), 5).tobytes())
    return h.hexdigest()


def empreinte_materiaux(mat):
    """Empreinte de la description des matériaux (sans `utilise_par`, qui varie avec les copies) et de la taille de leurs images."""
    h = hashlib.blake2b(digest_size=12)
    for nom in sorted(mat):
        d = {k: v for k, v in mat[nom].items() if k != "utilise_par"}
        h.update(json.dumps([nom, d], sort_keys=True, default=str).encode())
        for im in mat[nom].get("images", ()):
            p = Path(im["fichier"]) if im.get("fichier") else None
            h.update(str(p.stat().st_size if p and p.exists() else -1).encode())
    return h.hexdigest()


def ancien_manifeste(out):
    f = out / "manifest.json"
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


# ---------------------------------------------------------------- vantaux ouvrables
# (hors de la partie « FBX » : la modifier changerait l'empreinte de tous les FBX, voir code_fbx)
NOM_PORTES = "Portes"     # collection des vantaux ouvrables (blender/portes.py) : exportés à part (export_portes), jamais avec les maillages uniques

def export_portes(sc, out, mat, a_blanc=False):
    """Collection `Portes` (blender/portes.py) : un FBX par vantail dans son repère local (origine sur l'axe de la charnière, au bas du vantail),
    `portes/manifest.json` : position fermée (m, repère de Blender, et cm / degrés d'Unreal), sens et angle d'ouverture, état par défaut,
    poignées (repère local), empreinte. Un FBX n'est réécrit que si son empreinte change. Rien si la collection n'existe pas (pas d'intérieur)."""
    C = bpy.data.collections
    dos = out / "portes"
    vieux = ancien_manifeste(dos).get("vantaux", {})
    obs = sorted((o for o in C[NOM_PORTES].all_objects if o.type == "MESH"), key=lambda o: o.name) if NOM_PORTES in C else []
    if not obs:
        if (dos / "manifest.json").exists() and not a_blanc:
            (dos / "manifest.json").write_text(json.dumps({"format": "cityforge-portes/1", "vantaux": {}}, indent=1), encoding="utf-8")
        log("portes : aucun vantail ouvrable")
        return
    noms = Noms()
    man, n_ecrits = {}, 0
    for ob in obs:
        safe = noms.sur(ob.name)
        p = {k[len("vc_porte_"):]: (list(v) if hasattr(v, "__len__") and not isinstance(v, str) else v) for k, v in ob.items() if k.startswith("vc_porte_")}
        x, y, z = p["charniere"]
        info = infos_maillage(ob.data, mat)
        fp = empreinte_mesh(ob.data)
        sens, angle = int(p["sens"]), float(p["angle"])
        lacet = math.degrees(p["lacet"])
        info.update(safe=safe, fbx=f"portes/{safe}.fbx", empreinte=fp, batiment=p["batiment"], sens=sens, angle=angle, ouverte=bool(p["ouverte"]),
                    largeur=p["largeur"], hauteur=p["hauteur"], epaisseur=p["epaisseur"], charniere_m=[round(x, 4), round(y, 4), round(z, 4)],
                    lacet_deg=round(lacet, 4), poignee_m=[round(v, 4) for v in p["poignee"]], poignee_int_m=[round(v, 4) for v in p["poignee_int"]],
                    unreal={"lieu_cm": [round(100 * x, 2), round(-100 * y, 2), round(100 * z, 2)], "lacet_ferme": round(-lacet, 3),
                            "lacet_ouvert": round(-(lacet + sens * angle), 3)})
        if vieux.get(ob.name, {}).get("empreinte") == fp and (out / info["fbx"]).exists():
            pass
        elif not a_blanc:
            o2 = sc.copie(ob, safe, monde=False)
            if o2 is None:                                    # (déjà en triangles) : copie à l'origine
                o2 = bpy.data.objects.new(safe, ob.data.copy())
                sc.tmp.objects.link(o2)
            sc.fbx(o2, out / info["fbx"])
            sc.jette(o2)
            n_ecrits += 1
        man[ob.name] = info
    if not a_blanc:
        dos.mkdir(parents=True, exist_ok=True)
        (dos / "manifest.json").write_text(json.dumps({"format": "cityforge-portes/1", "unites": "m (Blender) ; unreal : cm, lacet en degrés (lacet_ue = -lacet)",
                                                       "repere_vantail": "X : de la charnière vers le battant (fermé) ; Y : X tourné de +90 degrés ; Z haut ; "
                                                                         "ouverture : rotation de sens x angle autour de Z (Blender)", "vantaux": man},
                                                      ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"portes : {len(man)} vantaux, {n_ecrits} FBX écrits")


# ---------------------------------------------------------------- principal

# ---------------------------------------------------------------- vitres à part
# Nanite n'affiche pas les matériaux translucides : un module qui en contient un seul est dessiné tout entier avec son maillage de repli, très grossier (roues à huit
# côtés, montants troués des voitures ; constaté le 22/12). Ses vitres deviennent donc un second module `<nom>__verre`, aux mêmes places ; le reste garde Nanite.
TRANSLUCIDES = {"vitre", "vitrefume", "verre_feu", "verre_phare", "shopglass"}
VERRE = "__verre"
SEUIL_VERRE = 1000            # triangles : en dessous, le repli n'enlève presque rien


def separe_vitres(mods, copies):
    for nom in sorted(copies):
        me = mods[nom].data
        idx = _lit(me.polygons, "material_index", np.int32)
        clairs = [i for i, m in enumerate(me.materials) if m and m.name in TRANSLUCIDES]
        verre = np.isin(idx, clairs)
        if not verre.any() or verre.all() or int((_lit(me.polygons, "loop_total", np.int32) - 2).sum()) < SEUIL_VERRE:
            continue
        import bmesh
        for suffixe, otes in (("", verre), (VERRE, ~verre)):
            m2 = me.copy()
            bm = bmesh.new()
            bm.from_mesh(m2)
            bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(otes)[0]], context="FACES")
            bm.to_mesh(m2)
            bm.free()
            mods[nom + suffixe] = bpy.data.objects.new(nom + suffixe, m2)
            bpy.data.collections["Modules"].objects.link(mods[nom + suffixe])
        copies[nom + VERRE] = copies[nom]


def main():
    a = args()
    d = Path(a.dir).resolve()
    out = Path(a.out).resolve() if a.out else d / ("unreal_interieur" if a.interieur_seul else "unreal_interieur_napoleon" if a.interieur_napoleon_seul else "unreal")
    blend = Path(a.blend) if Path(a.blend).is_absolute() else d / a.blend
    zone = [float(x) for x in a.zone.split(",")] if a.zone else None
    if zone and (len(zone) != 4 or zone[0] >= zone[2] or zone[1] >= zone[3]):
        sys.exit("--zone attend x0,y0,x1,y1 avec x0<x1 et y0<y1")
    only = {x for x in a.seulement.split(",") if x}
    k_part, n_part = (int(x) for x in a.partie.split("/")) if a.partie else (0, 1)
    ecrit_tout = n_part == 1 or k_part == 0              # la partie 0 (ou l'unique processus) écrit manifeste, copies et caméras

    def a_moi(cle):
        return n_part == 1 or zlib.crc32(cle.encode("utf-8")) % n_part == k_part
    bpy.ops.wm.open_mainfile(filepath=str(blend), load_ui=False)
    log("ouvert", blend.name, "- jamais enregistré")
    out.mkdir(parents=True, exist_ok=True)
    vieux = {} if a.complet else ancien_manifeste(out)
    vieux_mod, vieux_mesh = vieux.get("modules", {}), vieux.get("meshes", {})
    if vieux and vieux.get("zone") != zone:
        vieux_mod, vieux_mesh = {}, {}                   # autre région : tout est à refaire
    stat = {"modules_ecrits": 0, "modules_inchanges": 0, "meshes_ecrits": 0, "meshes_inchanges": 0}
    if a.interieur_seul:
        export_interieur(a, d, out, blend)
        return
    if a.interieur_napoleon_seul:
        export_napoleon(a, d, out, blend)
        return
    noms_mod, noms_mesh, noms_mat = Noms(), Noms(), Noms()
    C = bpy.data.collections
    interieur = {o.name for o in C["Interieur_cathedrale"].all_objects} if "Interieur_cathedrale" in C and not a.interieur else set()
    if "Interieur_napoleon" in C:                      # l'intérieur du Napoléon a son propre export (--interieur-napoleon-seul), jamais avec la ville
        interieur |= {o.name for o in C["Interieur_napoleon"].all_objects}

    # modules fins
    mods = {o.name: o for o in C["Modules"].objects if not o.name.endswith("_leger") and o.type == "MESH"}
    # copies
    copies = {}
    rot_xy = 0.0
    for ob in C["Instances"].objects:
        m = module_de(ob, mods)
        if m is None:
            log("copies sans module :", ob.name)
            continue
        if only and m not in only:
            continue
        rec = lit_copies(ob)
        if zone:
            k = (rec[:, 0] >= zone[0]) & (rec[:, 0] <= zone[2]) & (rec[:, 1] >= zone[1]) & (rec[:, 1] <= zone[3])
            rec = rec[k]
        if len(rec):
            copies[m] = rec
            rot_xy = max(rot_xy, float(np.abs(rec[:, 3:5]).max()))
    log(len(copies), "modules avec copies,", sum(len(v) for v in copies.values()), "copies" + (f" dans la zone {zone}" if zone else ""))
    separe_vitres(mods, copies)
    if rot_xy > 1e-5:
        log("ATTENTION : rotation en x ou y non nulle (%.4f rad) : l'importeur ne gère que le lacet" % rot_xy)

    # maillages uniques
    uniques = []
    for cn in (() if a.sans_uniques else ("Sol", "Batiments", "Monuments")):
        for o in C[cn].objects:
            if o.type == "MESH" and o.name not in interieur and not o.name.endswith("_leger"):
                uniques.append(o)

    # matériaux (tous)
    cache = {}
    tous = [m for m in bpy.data.materials]
    log("estimation des", len(tous), "matériaux")
    mat = decrit_materiaux(tous, noms_mat, cache)
    log("matériaux décrits")

    man = {"format": "cityforge-unreal/1", "source": str(blend), "zone": zone,
           "unites": {"blender": "mètres, z haut", "unreal": "X=100x, Y=-100y, Z=100z (cm), lacet=-lacet", "fbx": "mètres, axes Blender (avant -Y, haut Z)"},
           "cellule_m": CELLULE, "modules": {}, "meshes": {}, "materiaux": mat, "instances": None}
    sc = Scene()
    nf = 0
    # --- modules
    for nom in sorted(copies):
        ob = mods[nom]
        safe = noms_mod.sur(nom)
        info = infos_maillage(ob.data, mat)
        if info is None:
            log("module vide :", nom)
            continue
        fp = empreinte_mesh(ob.data, zone=None)
        info.update(safe=safe, fbx=f"modules/{safe}.fbx", copies=int(len(copies[nom])),
                    echelle_non_uniforme=bool(np.ptp(copies[nom][:, 6:9], axis=1).max() > 1e-4), empreinte=fp)
        inchange = vieux_mod.get(nom, {}).get("empreinte") == fp and (out / info["fbx"]).exists()
        if not a.manifeste_seul:
            if inchange:
                stat["modules_inchanges"] += 1
            else:
                stat["modules_ecrits"] += 1
                if not a.a_blanc and a_moi(nom):
                    o2 = sc.copie(ob, nom, monde=False)
                    sc.fbx(o2 or ob, out / info["fbx"])
                    if o2:
                        sc.jette(o2)
                    nf += 1
        man["modules"][nom] = info
    log(nf, "FBX de modules écrits par ce processus ;", stat["modules_ecrits"], "à écrire en tout,", stat["modules_inchanges"], "inchangés")
    # --- maillages uniques
    nu = 0
    for ob in uniques:
        fpo = empreinte_mesh(ob.data, ob.matrix_world, zone)
        anciens = {c: e for c, e in vieux_mesh.items() if e.get("source") == ob.name}
        if anciens and all(e.get("empreinte_objet") == fpo and (out / e["fbx"]).exists() for e in anciens.values()):
            if all(noms_mesh.sur(c) == e["safe"] for c, e in anciens.items()):      # objet inchangé : on reprend ses entrées, sans copie ni découpe
                for c, e in anciens.items():
                    man["meshes"][c] = e
                stat["meshes_inchanges"] += len(anciens)
                continue
        o2 = sc.copie(ob, ob.name, zone)
        if o2 is None or not len(o2.data.polygons):
            if o2:
                sc.jette(o2)
            continue
        xy = np.empty(len(o2.data.vertices) * 3, np.float32)
        o2.data.vertices.foreach_get("co", xy)
        xy = xy.reshape(-1, 3)[:, :2]
        grand = len(xy) and max(np.ptp(xy[:, 0]), np.ptp(xy[:, 1])) > GRAND
        pieces = sc.decoupe(o2) if grand else [(None, o2)]
        for cel, p2 in pieces:
            cle = ob.name if cel is None else f"{ob.name}__{nom_cellule(*cel)}"
            safe = noms_mesh.sur(cle)
            info = infos_maillage(p2.data, mat)
            fp = empreinte_mesh(p2.data, zone=zone)
            info.update(safe=safe, fbx=f"meshes/{safe}.fbx", collection=ob.users_collection[0].name, source=ob.name,
                        cellule=list(cel) if cel else None, empreinte=fp, empreinte_objet=fpo)
            if not a.manifeste_seul:
                if vieux_mesh.get(cle, {}).get("empreinte") == fp and (out / info["fbx"]).exists():
                    stat["meshes_inchanges"] += 1
                else:
                    stat["meshes_ecrits"] += 1
                    if not a.a_blanc and a_moi(cle):
                        sc.fbx(p2, out / info["fbx"])
                        nu += 1
            man["meshes"][cle] = info
            sc.jette(p2)
    log(nu, "FBX de maillages uniques écrits par ce processus ;", stat["meshes_ecrits"], "à écrire en tout,", stat["meshes_inchanges"], "inchangés")
    log("export :", stat)
    if ecrit_tout and not a.manifeste_seul and not zone:
        export_portes(sc, out, mat, a.a_blanc)
    if a.a_blanc:
        return
    if not ecrit_tout:                                    # partie k > 0 : les FBX seuls
        return
    # --- copies
    if not a.manifeste_seul:
        header = {"format": "cityforge-instances/1", "ordre": "little-endian", "enregistrement": "float32 x 16", "champs": CHAMPS,
                  "unites": "x,y,z en mètres (repère Blender) ; rot en radians (seul rot_z est utilisé) ; scl sans unité ; tint, tint2 linéaires",
                  "modules": []}
        pos = 0
        for nom in sorted(copies):
            if nom not in man["modules"]:
                continue
            header["modules"].append({"nom": nom, "safe": man["modules"][nom]["safe"], "nombre": int(len(copies[nom])), "decalage_octets": pos})
            pos += len(copies[nom]) * 64
        hj = json.dumps(header, ensure_ascii=False).encode("utf-8")
        hj += b" " * (-(len(hj) + 12) % 16)                  # les données commencent sur un multiple de 16 octets
        with open(out / "instances.bin", "wb") as f:
            f.write(MAGIC + struct.pack("<I", len(hj)) + hj)
            for h in header["modules"]:
                f.write(np.ascontiguousarray(copies[h["nom"]], dtype="<f4").tobytes())
        man["instances"] = {"fichier": "instances.bin", "copies": sum(h["nombre"] for h in header["modules"]), "octets": 12 + len(hj) + pos}
        log("instances.bin :", man["instances"]["copies"], "copies,", man["instances"]["octets"] // 1024, "ko")
    # --- matériaux utilisés
    utilises = {}
    for k, v in list(man["modules"].items()) + list(man["meshes"].items()):
        for m in v["materiaux"]:
            utilises.setdefault(m, []).append(k)
    for m, v in mat.items():
        v["utilise_par"] = len(utilises.get(m, ()))
    man["materiaux_utilises"] = sorted(utilises)
    man["stats"] = {"modules": len(man["modules"]), "meshes": len(man["meshes"]),
                    "triangles_modules": sum(v["triangles"] for v in man["modules"].values()),
                    "triangles_meshes": sum(v["triangles"] for v in man["meshes"].values()),
                    "copies": sum(v["copies"] for v in man["modules"].values()),
                    "triangles_affiches": sum(v["triangles"] * v["copies"] for v in man["modules"].values())}
    man["empreinte_materiaux"] = empreinte_materiaux(mat)
    man["export"] = stat
    (out / ("manifest.json.part" if n_part > 1 else "manifest.json")).write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "cameras.json").write_text(json.dumps(cameras(d / "city.json", a.interieur), ensure_ascii=False, indent=1), encoding="utf-8")
    log("manifest.json, cameras.json écrits :", man["stats"])


main()
