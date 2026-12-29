"""Maillages du socle, dans Blender sans interface : terrain et eau de chaque bloc changé, formes provisoires du catalogue.

    blender -b --factory-startup --python-exit-code 1 -P tools/socle_maillages.py -- [--socle out/carte/socle] [--blocs A1,B2] [--tous] [--formes]

Ne refait que les blocs dont l'empreinte du terrain ou de l'eau a changé (maillages.json). Lancé par tools/socle.py.

Terrain : un sommet par point exporté, repère du bloc (origine au coin sud-ouest, mètres, z en haut), jupe au pourtour.
UV0 : position dans le bloc (0..1). UV1..UV4 : poids du sol par paires (litière, terre), (roche, sable), (vase, neige),
(culture, pavé) ; le V est retourné ici pour être lu tel quel dans Unreal ; herbe = 1 - somme. Couleur de sommet : teinte.
Les formes provisoires ont la taille du catalogue, pivot au centre au sol, x = longueur.
"""
import json
import math
import random
import sys
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

RACINE = Path(__file__).resolve().parent.parent
sys.path.append(str(RACINE / "tools"))
from commun import catalogue as fiches_catalogue  # noqa: E402
OPTIONS_FBX = dict(use_selection=True, use_visible=False, use_active_collection=False, global_scale=1.0, apply_unit_scale=True,
                   apply_scale_options="FBX_SCALE_NONE", object_types={"MESH"}, use_mesh_modifiers=True, mesh_smooth_type="FACE",
                   use_mesh_edges=False, use_triangles=False, use_tspace=False, colors_type="LINEAR", prioritize_active_color=False,
                   add_leaf_bones=False, bake_anim=False, axis_forward="-Y", axis_up="Z", path_mode="STRIP", embed_textures=False,
                   use_custom_props=False, bake_space_transform=False)
EAUX = {1: "mer", 2: "fleuve", 3: "lac", 4: "riviere", 5: "bayou", 6: "gele"}
COULEURS = {"bois": (0.28, 0.17, 0.08), "brique": (0.32, 0.09, 0.05), "pierre": (0.3, 0.29, 0.27), "metal": (0.16, 0.17, 0.18),
            "tole": (0.05, 0.06, 0.08), "verre": (0.45, 0.6, 0.62), "ceramique": (0.55, 0.3, 0.16), "tissu": (0.55, 0.5, 0.38),
            "vegetal": (0.07, 0.17, 0.04), "caoutchouc": (0.02, 0.02, 0.02), "aucune": (1.0, 0.0, 1.0)}


def vider():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def matiere(nom, couleur):
    m = bpy.data.materials.get(nom)
    if m is None:
        m = bpy.data.materials.new(nom)
        m.diffuse_color = (*couleur, 1)
    return m


def objet(nom, verts, faces, mats, idx=None):
    """Objet à partir de tableaux numpy : verts (n, 3), faces (m, k) toutes de même taille."""
    me = bpy.data.meshes.new(nom)
    n, m, k = len(verts), len(faces), faces.shape[1]
    me.vertices.add(n)
    me.vertices.foreach_set("co", np.asarray(verts, np.float32).ravel())
    me.loops.add(m * k)
    me.loops.foreach_set("vertex_index", np.asarray(faces, np.int32).ravel())
    me.polygons.add(m)
    me.polygons.foreach_set("loop_start", np.arange(0, m * k, k, dtype=np.int32))
    for mat in mats:
        me.materials.append(mat)
    if idx is not None:
        me.polygons.foreach_set("material_index", np.asarray(idx, np.int32))
    me.update(calc_edges=True)
    ob = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def exporter(objets, chemin):
    for o in bpy.context.scene.collection.objects:
        o.select_set(o in objets)
    bpy.context.view_layer.objects.active = objets[0]
    chemin.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=str(chemin), **OPTIONS_FBX)


def terrain(dossier, jupe, chemin, nom):
    d = np.load(dossier / "terrain.npz")
    z, poids, teinte, pas = d["z_cm"] / 100.0, d["poids"] / 255.0, d["teinte"] / 255.0, float(d["pas"])
    n = z.shape[0]
    X, Y = np.meshgrid(np.arange(n) * pas, np.arange(n) * pas)
    V = np.column_stack([X.ravel(), Y.ravel(), z.ravel()])
    base = np.arange(n * n).reshape(n, n)
    F = np.stack([base[:-1, :-1], base[:-1, 1:], base[1:, 1:], base[1:, :-1]], -1).reshape(-1, 4)
    if "trou" in d:                                # bouches de tunnel : la maçonnerie du portail cache le bord
        F = F[~d["trou"].ravel()]
    dessus = len(F)
    # jupe : le tour, recopié plus bas, face tournée vers l'extérieur
    tour = np.concatenate([base[0, :], base[1:, -1], base[-1, -2::-1], base[-2:0:-1, 0]])
    bas = V[tour].copy()
    bas[:, 2] -= jupe
    i0 = len(V)
    V = np.vstack([V, bas])
    a, b = tour, np.roll(tour, -1)
    c = i0 + np.arange(len(tour))
    F = np.vstack([F, np.column_stack([b, a, c, np.roll(c, -1)])])
    ob = objet(nom, V, F, [matiere("socle_sol", (0.15, 0.2, 0.07))])
    me = ob.data
    source = np.concatenate([np.arange(n * n), tour])                     # point d'origine de chaque sommet
    boucle = F.ravel()
    P = poids.reshape(n * n, -1)[source][boucle]
    # quatre jeux d'UV, pas un de plus : Nanite s'arrête là (NANITE_MAX_UVS) ; la matière lit la position du monde, pas des UV
    couches = [np.column_stack([P[:, 1 + 2 * k], 1.0 - P[:, 2 + 2 * k]]) for k in range(4)]
    for k, uv in enumerate(couches):
        me.uv_layers.new(name="UV%d" % k).data.foreach_set("uv", np.asarray(uv, np.float32).ravel())
    col = np.ones((len(V), 4), np.float32)
    col[:, :3] = teinte.reshape(n * n, 3)[source]
    me.color_attributes.new("Col", "FLOAT_COLOR", "POINT").data.foreach_set("color", col.ravel())
    lisse = np.ones(len(F), bool)
    lisse[dessus:] = False              # jupe à plat : lissée avec le dessus, elle penchait les normales du bord (un trait droit à chaque limite de bloc)
    me.polygons.foreach_set("use_smooth", lisse)
    exporter([ob], chemin)
    return int(len(F) * 2)


def eau(dossier, pas, chemin, nom, glace=False):
    """glace : la seule nappe gelée, maillage de collision invisible (on marche sur la glace, pas sur l'eau)."""
    d = np.load(dossier / "eau.npz")
    z, genre = d["z_cm"] / 100.0, d["genre"]
    n = z.shape[0]
    base = np.arange(n * n).reshape(n, n)
    i, j = np.nonzero(genre == 6 if glace else genre)
    if not len(i):
        return 0
    F = np.column_stack([base[i, j], base[i, j + 1], base[i + 1, j + 1], base[i + 1, j]])
    utiles, F = np.unique(F, return_inverse=True)
    F = F.reshape(-1, 4)
    X, Y = np.meshgrid(np.arange(n) * pas, np.arange(n) * pas)
    V = np.column_stack([X.ravel(), Y.ravel(), z.ravel()])[utiles]
    genres = sorted({int(g) for g in genre[i, j]})
    mats = [matiere("socle_eau_" + EAUX.get(g, str(g)), (0.03, 0.12, 0.18)) for g in genres]
    ob = objet(nom, V, F, mats, [genres.index(int(g)) for g in genre[i, j]])
    uv = V[F.ravel(), :2] / 10.0
    ob.data.uv_layers.new(name="UV0").data.foreach_set("uv", np.asarray(uv, np.float32).ravel())
    exporter([ob], chemin)
    return int(len(F) * 2)


# ------------------------------------------------------------------ formes provisoires
def boite(bm, cx, cy, z0, lx, ly, h):
    r = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(lx, ly, h), verts=r["verts"])
    bmesh.ops.translate(bm, vec=(cx, cy, z0 + h / 2), verts=r["verts"])


def cylindre(bm, cx, cy, z0, r1, r2, h, n=10, couche=None):
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r1, radius2=r2, depth=h)
    if couche == "y":
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, "X"), verts=res["verts"])
        bmesh.ops.translate(bm, vec=(cx, cy, z0), verts=res["verts"])
    else:
        bmesh.ops.translate(bm, vec=(cx, cy, z0 + h / 2), verts=res["verts"])


def toit(bm, lx, ly, z0, h):
    p = [bm.verts.new(v) for v in ((-lx / 2, -ly / 2, z0), (lx / 2, -ly / 2, z0), (lx / 2, ly / 2, z0), (-lx / 2, ly / 2, z0), (-lx / 2, 0, z0 + h), (lx / 2, 0, z0 + h))]
    for f in ((0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4), (0, 3, 2, 1)):
        bm.faces.new([p[i] for i in f])


def boule(bm, cx, cy, cz, rx, ry, rz, bruit=0.0, graine=1, sub=1):
    r = bmesh.ops.create_icosphere(bm, subdivisions=sub + 1, radius=1.0)
    rng = random.Random(graine)
    for v in r["verts"]:
        k = 1 + rng.uniform(-bruit, bruit)
        v.co = Vector((v.co.x * rx * k + cx, v.co.y * ry * k + cy, v.co.z * rz * k + cz))


def forme(bm, genre, lx, ly, h):
    """Dessine la forme ; rend les boîtes de collision [(cx, cy, z0, lx, ly, h)]."""
    tout = [(0, 0, 0, lx, ly, h)]
    if genre in ("maison", "eglise", "pilotis"):
        z0 = h * 0.28 if genre == "pilotis" else 0.0
        if genre == "pilotis":
            for x in (-0.42, 0.0, 0.42):
                for y in (-0.4, 0.4):
                    cylindre(bm, x * lx, y * ly, 0, 0.18, 0.18, z0, 6)
        mur = (h - z0) * (0.55 if genre == "eglise" else 0.68)
        corps = lx * (0.8 if genre == "eglise" else 1.0)
        boite(bm, (lx - corps) / 2, 0, z0, corps, ly, mur)
        toit(bm, corps, ly * 1.06, z0 + mur, (h - z0) * (0.22 if genre == "eglise" else 0.32))
        if genre == "eglise":
            t = min(lx * 0.2, ly * 0.45)
            boite(bm, -lx / 2 + t / 2, 0, 0, t, t, h * 0.8)
            cylindre(bm, -lx / 2 + t / 2, 0, h * 0.8, t * 0.6, 0.02, h * 0.2, 4)
        return [(0, 0, z0, lx, ly, mur)]
    if genre == "ruine":                                      # pans de murs de hauteurs inégales
        for cx, cy, a, b, k in ((0, ly / 2, lx, 0.45, 1.0), (-lx / 2, 0, 0.45, ly, 0.7), (lx * 0.3, -ly / 2, lx * 0.4, 0.45, 0.45), (lx / 2, ly * 0.2, 0.45, ly * 0.5, 0.3)):
            boite(bm, cx, cy, 0, a, b, h * k)
        return [(0, ly / 2, 0, lx, 0.45, h), (-lx / 2, 0, 0, 0.45, ly, h * 0.7)]
    if genre == "tente":
        toit(bm, lx, ly, 0.0, h)
    elif genre == "cylindre":
        cylindre(bm, 0, 0, 0, min(lx, ly) / 2, min(lx, ly) / 2 * 0.9, h, 10)
    elif genre == "cone":
        cylindre(bm, 0, 0, 0, lx * 0.05, lx * 0.04, h * 0.3, 6)
        for k, (z, r, hh) in enumerate(((0.18, 0.5, 0.45), (0.42, 0.38, 0.4), (0.66, 0.26, 0.34))):
            cylindre(bm, 0, 0, z * h, r * lx, 0.02, hh * h, 8)
        return [(0, 0, 0, lx * 0.1, ly * 0.1, h * 0.5)]
    elif genre == "arbre":
        cylindre(bm, 0, 0, 0, lx * 0.05, lx * 0.035, h * 0.5, 7)
        boule(bm, 0, 0, h * 0.68, lx / 2, ly / 2, h * 0.32, 0.25, 3, 1)
        return [(0, 0, 0, lx * 0.1, ly * 0.1, h * 0.5)]
    elif genre == "touffe":
        rng = random.Random(5)
        for k in range(5):
            x, y = rng.uniform(-0.28, 0.28) * lx, rng.uniform(-0.28, 0.28) * ly
            cylindre(bm, x, y, 0, lx * 0.2, 0.01, h * rng.uniform(0.6, 1.0), 4)
        return []
    elif genre == "rocher":
        boule(bm, 0, 0, h * 0.3, lx / 2, ly / 2, h * 0.7, 0.3, 11, 1)
        return [(0, 0, 0, lx * 0.8, ly * 0.8, h * 0.8)]
    elif genre == "plat":
        cylindre(bm, 0, 0, 0, lx / 2, lx / 2, h, 10)
        return []
    elif genre == "cloture":
        for x in (-0.47, -0.16, 0.16, 0.47):
            boite(bm, x * lx, 0, 0, 0.1, ly, h)
        for z in (0.35, 0.75):
            boite(bm, 0, 0, z * h, lx, ly * 0.6, 0.12)
    elif genre == "table":
        boite(bm, 0, 0, h - 0.08, lx, ly, 0.08)
        for x in (-0.42, 0.42):
            for y in (-0.38, 0.38):
                boite(bm, x * lx, y * ly, 0, 0.07, 0.07, h - 0.08)
    elif genre == "vehicule":
        r = min(h * 0.22, 0.45)
        for x in (-0.33, 0.33):
            for y in (-0.5, 0.5):
                cylindre(bm, x * lx, y * (ly - 0.2), r, r, r, 0.16, 10, "y")
        boite(bm, 0, 0, r, lx, ly * 0.8, h * 0.35)
        boite(bm, -lx * 0.08, 0, r + h * 0.35, lx * 0.45, ly * 0.78, h - r - h * 0.35)
    elif genre == "bateau":
        p = [bm.verts.new((x * lx, y * ly, z * h)) for x, y, z in ((-0.5, -0.35, 1), (0.2, -0.5, 1), (0.5, 0, 1), (0.2, 0.5, 1), (-0.5, 0.35, 1),
                                                                  (-0.45, -0.2, 0), (0.18, -0.3, 0), (0.4, 0, 0), (0.18, 0.3, 0), (-0.45, 0.2, 0))]
        bm.faces.new(p[:5])
        bm.faces.new(p[:4:-1])
        for i in range(5):
            bm.faces.new((p[i], p[i + 5], p[(i + 1) % 5 + 5], p[(i + 1) % 5]))
    elif genre == "voie":
        for y in (-0.3, 0.3):
            boite(bm, 0, y * ly, h * 0.5, lx, 0.07, h * 0.5)
        for k in range(12):
            boite(bm, -lx / 2 + (k + 0.5) * lx / 12, 0, 0, 0.25, ly, h * 0.5)
        return []
    elif genre in ("chateau_eau", "pylone"):
        for x in (-0.35, 0.35):
            for y in (-0.35, 0.35):
                boite(bm, x * lx, y * ly, 0, 0.3, 0.3, h * 0.65)
        if genre == "chateau_eau":
            cylindre(bm, 0, 0, h * 0.65, lx / 2, lx / 2, h * 0.28, 12)
            cylindre(bm, 0, 0, h * 0.93, lx / 2, 0.1, h * 0.07, 12)
        else:
            boite(bm, 0, 0, h * 0.65, lx, ly * 0.3, h * 0.06)
            boite(bm, 0, 0, h * 0.71, lx * 0.3, ly * 0.3, h * 0.29)
        return [(0, 0, 0, lx * 0.8, ly * 0.8, h)]
    else:                                                     # boite, plaque, tablier
        boite(bm, 0, 0, 0, lx, ly, h)
    return tout


def formes(catalogue, sortie, refaire):
    fait, empreintes = [], {}
    memoire = sortie / "formes.json"
    avant = json.loads(memoire.read_text(encoding="utf-8")) if memoire.exists() else {}
    for nom, e in sorted(catalogue.items()):
        if e["categorie"] == "a_classer" or e.get("fichier"):
            continue
        cle = json.dumps([e["forme"], e["dim"], e["matiere"], e["collision"]])
        empreintes[nom] = cle
        f = sortie / "formes" / ("SM_prov_%s.fbx" % nom)
        if not refaire and avant.get(nom) == cle and f.exists():
            continue
        vider()
        me = bpy.data.meshes.new(nom)
        bm = bmesh.new()
        collisions = forme(bm, e["forme"], *e["dim"])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(matiere("prov_" + e["matiere"], COULEURS.get(e["matiere"], (1, 0, 1))))
        ob = bpy.data.objects.new("SM_prov_" + nom, me)
        bpy.context.scene.collection.objects.link(ob)
        objs = [ob]
        if e["collision"]:
            for i, c in enumerate(collisions, 1):
                bm = bmesh.new()
                boite(bm, *c)
                mc = bpy.data.meshes.new("ucx")
                bm.to_mesh(mc)
                bm.free()
                o = bpy.data.objects.new("UCX_SM_prov_%s_%02d" % (nom, i), mc)
                bpy.context.scene.collection.objects.link(o)
                objs.append(o)
        exporter(objs, f)
        fait.append(nom)
    sortie.mkdir(parents=True, exist_ok=True)
    memoire.write_text(json.dumps(empreintes, indent=1), encoding="utf-8")
    return fait


def main():
    import argparse
    a = argparse.ArgumentParser()
    a.add_argument("--socle", default=str(RACINE / "out" / "carte" / "socle"))
    a.add_argument("--blocs", default="")
    a.add_argument("--tous", action="store_true")
    a.add_argument("--formes", action="store_true")
    a.add_argument("--refaire", action="store_true")
    o = a.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    socle = Path(o.socle)
    man = json.loads((socle / "manifeste.json").read_text(encoding="utf-8"))
    t0 = time.time()
    if o.formes:
        cat = fiches_catalogue.modeles()
        print("formes provisoires faites : %d (%.1f s)" % (len(formes(cat, socle, o.refaire)), time.time() - t0))
    ids = [b for b in o.blocs.split(",") if b] if o.blocs else (sorted(man["blocs"]) if o.tous else [])
    memoire = socle / "maillages.json"
    fait = json.loads(memoire.read_text(encoding="utf-8")) if memoire.exists() else {}
    refaits, t0 = 0, time.time()
    for n, ident in enumerate(ids, 1):
        b = man["blocs"][ident]
        for partie in ("terrain", "eau", "glace"):
            e = b["empreintes"].get("eau" if partie == "glace" else partie)
            if partie == "glace" and e is not None and not (np.load(socle / "blocs" / ident / "eau.npz")["genre"] == 6).any():
                e = None
            cle = "%s/%s" % (ident, partie)
            f = socle / "fbx" / ("SM_%s_%s.fbx" % (partie, ident.replace("-", "m")))
            if e is None:
                f.unlink(missing_ok=True)
                fait.pop(cle, None)
                continue
            if not o.refaire and fait.get(cle, {}).get("empreinte") == e and f.exists():
                continue
            vider()
            d = socle / "blocs" / ident
            tri = (terrain(d, man["jupe_m"], f, f.stem) if partie == "terrain" else eau(d, 10.0, f, f.stem, partie == "glace"))
            fait[cle] = {"empreinte": e, "triangles": tri, "octets": f.stat().st_size if f.exists() else 0}
            refaits += 1
        if n % 50 == 0:
            memoire.write_text(json.dumps(fait), encoding="utf-8")
            print("maillages : %d blocs sur %d (%.0f s)" % (n, len(ids), time.time() - t0), flush=True)
    for cle in [c for c in fait if c.split("/")[0] not in man["blocs"]]:
        ident, partie = cle.split("/")
        (socle / "fbx" / ("SM_%s_%s.fbx" % (partie, ident.replace("-", "m")))).unlink(missing_ok=True)
        del fait[cle]
    socle.mkdir(parents=True, exist_ok=True)
    memoire.write_text(json.dumps(fait), encoding="utf-8")
    print("maillages refaits : %d sur %d blocs demandés (%.0f s)" % (refaits, len(ids), time.time() - t0))


if __name__ == "__main__":
    main()
