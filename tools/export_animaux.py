"""Exporte les animaux animés (chantier M10) pour Unreal : squelettes, clips, robes.

blender -b --factory-startup --python-exit-code 1 -P tools/export_animaux.py -- <dossier de sortie> [--especes chat,pigeon] [--planches DOSSIER]
        [--clips marche,assis] [--sans-fbx] [--robes noir,tigre] [--images 8] [--azimut 60] [--gros-plan]

Écrit dans <dossier> (défaut conseillé : out/vieux_carre/animaux) :
  <espece>/SK_<espece>.fbx          maillage et squelette, en centimètres, échelle 1 partout, l'animal regarde -y (donc +Y dans Unreal)
  <espece>/<clip>.fbx               un clip par fichier, 30 images par seconde, sur place
  <espece>/T_<espece>_<robe>.jpg    couleur de chaque robe ; _plumes_<robe>.jpg pour les plumes ajoutées ; relief du labrador ; moustaches du chat
  animaux.json                      inventaire lu par unreal/scripts/animaux.py et, recopié dans Data/, par le greffon VCAnimaux
Sans les modèles de assets/animaux : ne fait rien et rend 0 (la ville garde ses oiseaux, sans chiens ni chats).
--planches : images de contrôle (EEVEE), une ligne par clip.
"""
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path += [str(ROOT / "blender"), str(ROOT)]

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

import animaux as A  # noqa: E402
import animaux_robes as Rb  # noqa: E402

TAILLE = {"labrador": 2048, "shiba": 2048, "chat": 2048, "pigeon": 1024, "mouette": 1024}


def options():
    a = sys.argv[sys.argv.index("--") + 1:]
    o = {"dir": Path(a[0]).resolve(), "especes": list(A.FICHIERS), "planches": None, "clips": None, "fbx": True, "robes": None, "images": 8, "azimut": None, "gros": False}
    i = 1
    while i < len(a):
        t = a[i]
        if t == "--sans-fbx":
            o["fbx"] = False
        elif t == "--gros-plan":
            o["gros"] = True
        else:
            v = a[i + 1]
            i += 1
            k = t[2:].replace("-", "_")
            o[k] = v.split(",") if k in ("especes", "clips", "robes") else Path(v).resolve() if k == "planches" else int(v) if k == "images" else float(v)
        i += 1
    return o


def vide():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def fbx(chemin, objs, anim=False):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    chemin.parent.mkdir(parents=True, exist_ok=True)
    # scène en centimètres (scale_length 0,01) : le fichier et les os sont à l'échelle 1, sans le facteur 100 sur la racine des passants
    bpy.ops.export_scene.fbx(filepath=str(chemin), use_selection=True, object_types={"ARMATURE", "MESH"}, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                             add_leaf_bones=False, use_armature_deform_only=False, mesh_smooth_type="FACE", use_tspace=False, use_mesh_modifiers=False,
                             bake_anim=anim, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
                             bake_anim_force_startend_keying=True, bake_anim_step=1., bake_anim_simplify_factor=0., path_mode="RELATIVE", embed_textures=False)


def images_glb(espece):
    """Images du modèle, écrites en PNG dans un dossier de travail -> {rôle: chemin}."""
    d = SORTIE / espece / "_source"
    d.mkdir(parents=True, exist_ok=True)
    bpy.ops.import_scene.gltf(filepath=str(A.ASSETS / A.FICHIERS[espece]))
    res = {}
    for m in bpy.data.materials:
        if not m.node_tree:
            continue
        for l in m.node_tree.links:
            im = getattr(l.from_node, "image", None)
            if im is None:
                continue
            role = "relief" if l.to_node.type == "NORMAL_MAP" else "alpha" if l.to_socket.name == "Alpha" else "couleur" if l.to_socket.name == "Base Color" else None
            if role:
                res.setdefault((A.MATIERES.get(espece, {}).get(m.name, "corps"), role), im)
    out = {}
    for (mat, role), im in res.items():
        f = d / f"{mat}_{role}.png"
        im.filepath_raw = str(f)
        im.file_format = "PNG"
        im.save()
        out[(mat, role)] = f
    return out


def textures(M, robes):
    """Écrit les textures de l'espèce ; rend {robe: {"corps": fichier, "plumes": fichier}}, communes."""
    e = M.espece
    d = SORTIE / e
    vide()
    src = images_glb(e)
    n = TAILLE[e]
    base = Rb.lit_image(src[("corps", "couleur")], n)
    pos, fait = Rb.carte(M, n)
    res, commun = {}, {}
    plum = any(f[2] == "plumes" for f in M.F)
    for r in Rb.ROBES[e]:
        f = d / f"T_{e}_{r}.jpg"
        res[r] = {"corps": f.name}
        if plum:
            res[r]["plumes"] = f"T_{e}_plumes_{r}.jpg"
        if robes and r not in robes:
            continue
        Rb.ecrit_image(Rb.etend(Rb.FAIT[e](M, base, pos, fait, r).astype("f"), fait), f)
        if plum:
            Rb.ecrit_image(Rb.plumes(e, r), d / res[r]["plumes"])
    if ("corps", "relief") in src:
        f = d / f"T_{e}_relief.png"
        Rb.ecrit_image(Rb.lit_image(src[("corps", "relief")], n), f)
        commun["relief"] = f.name
    if ("moustaches", "alpha") in src:
        f = d / f"T_{e}_moustaches.png"
        f.write_bytes(src[("moustaches", "alpha")].read_bytes())
        commun["moustaches"] = f.name
    vide()
    return res, commun


# ------------------------------------------------------------------ planches de contrôle
def matiere(nom, fichier, relief=None, alpha=False):
    m = bpy.data.materials.get(nom)
    nt = m.node_tree
    nt.nodes.clear()
    out, b, t = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeBsdfPrincipled"), nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(fichier), check_existing=True)
    nt.links.new(t.outputs[0], b.inputs["Base Color"])
    nt.links.new(b.outputs[0], out.inputs[0])
    b.inputs["Roughness"].default_value = .62
    b.inputs["Specular IOR Level"].default_value = .25
    if alpha:
        nt.links.new(t.outputs[1], b.inputs["Alpha"])
    if relief:
        r, k = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeNormalMap")
        r.image = bpy.data.images.load(str(relief), check_existing=True)
        r.image.colorspace_settings.name = "Non-Color"
        nt.links.new(r.outputs[0], k.inputs[1])
        nt.links.new(k.outputs[0], b.inputs["Normal"])


def habille(e, ob, inv, robe):
    r, c = inv["robes"][robe], inv["communes"]
    for m in ob.data.materials:
        k = m.name.split("_")[-1]
        if k == "collier":
            b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            b.inputs["Base Color"].default_value = (.30, .03, .025, 1)
            continue
        f = SORTIE / e / (r["corps"] if k == "corps" else r["plumes"] if k == "plumes" else c["moustaches"])
        matiere(m.name, f, SORTIE / e / c["relief"] if "relief" in c and k == "corps" else None, k == "moustaches")


def decor():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.node_tree.nodes["Background"].inputs[0].default_value = (.62, .72, .88, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = .75
    l = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
    l.data.energy, l.data.angle, l.data.color = 3.6, .02, (1, .95, .86)
    l.rotation_euler = (.75, .25, .7)
    sc.collection.objects.link(l)
    me = bpy.data.meshes.new("sol")
    me.from_pydata([(-4, -4, 0), (4, -4, 0), (4, 4, 0), (-4, 4, 0)], [], [(0, 1, 2, 3)])
    s = bpy.data.objects.new("sol", me)
    m = bpy.data.materials.new("sol")
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    c = nt.nodes.new("ShaderNodeTexChecker")
    g = nt.nodes.new("ShaderNodeTexCoord")
    c.inputs["Scale"].default_value = 10.
    c.inputs[1].default_value, c.inputs[2].default_value = (.30, .28, .26, 1), (.36, .34, .32, 1)
    nt.links.new(g.outputs["Object"], c.inputs[0])
    nt.links.new(c.outputs[0], b.inputs["Base Color"])
    me.materials.append(m)
    sc.collection.objects.link(s)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.clip_start = .01
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 16
    sc.render.resolution_x, sc.render.resolution_y = 400, 330
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    return cam, s


def planche(e, M, clips, inv, opt):
    d = opt["planches"]
    d.mkdir(parents=True, exist_ok=True)
    vide()
    ao, ob = A.construit(M)
    cam, sol = decor()
    robes = list(inv["robes"])
    L = float(np.ptp(M.V[:, 1]))
    sc = bpy.context.scene
    lignes = []
    for ic, c in enumerate(clips):
        habille(e, ob, inv, (opt["robes"] or robes)[ic % len(opt["robes"] or robes)])
        a, fin = A.anime(ao, M, c)
        vole = c.nom in ("envol", "vol", "pose", "plane", "battement")
        sol.hide_render = vole
        az = math.radians(opt["azimut"] if opt["azimut"] is not None else (90 if c.vitesse and not vole else 55))
        ligne = []
        for i in range(opt["images"]):
            f = int(round(fin * i / (opt["images"] if c.boucle else opt["images"] - 1)))
            sc.frame_set(f)
            q = c.poses[min(f, len(c.poses) - 1)]
            ce = Vector(q["P"]["tete"] * .72 + q["P"]["corps"] * .28) if opt["gros"] else Vector((0, float(M.V[:, 1].min() + M.V[:, 1].max()) / 2, max(.4 * M.J["tete"][2], q["P"]["corps"][2] * .8)))
            r = L * (.95 if opt["gros"] else (2.3 if vole and e != 'mouette' else 1.7))
            di = Vector((math.sin(az), -math.cos(az), .22)).normalized()
            cam.location = ce + di * r
            cam.rotation_euler = di.to_track_quat("Z", "Y").to_euler()
            cam.data.lens = 50
            sc.render.filepath = str(d / f"_{i}.png")
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(sc.render.filepath, check_existing=False)
            x = np.empty(im.size[0] * im.size[1] * 4, "f")
            im.pixels.foreach_get(x)
            ligne.append(x.reshape(im.size[1], im.size[0], 4)[::-1, :, :3])
            bpy.data.images.remove(im)
            Path(sc.render.filepath).unlink()
        lignes.append(np.concatenate(ligne, 1))
        bpy.data.actions.remove(a)
    Rb.ecrit_image(np.concatenate(lignes, 0), d / f"planche_{e}{'_gros' if opt['gros'] else ''}{'' if not opt['clips'] else '_' + '_'.join(opt['clips'])}.png")
    print("planche", e, [c.nom for c in clips])


def controle(M, clips):
    """Mesures : pieds sous le sol, glissement à l'appui, raccord des boucles."""
    pieds = [i for i, o in enumerate(M.os) if o.startswith("doigts")]
    for c in clips:
        zmin, saut = 9., 0.
        pas = max(1, len(c.poses) // 24)
        for p in c.poses[::pas]:
            zmin = min(zmin, float(M.points(p)[:, 2].min()))
        if c.boucle:
            a, b, z = c.poses[-1], c.poses[0], c.poses[-2]
            saut = max(float(np.linalg.norm(a["P"][o] - b["P"][o]) - max(c.vitesse / A.IPS, np.linalg.norm(a["P"][o] - z["P"][o]))) for o in M.os)
        print(f"  {M.espece:9s} {c.nom:15s} {c.duree:6.2f} s  v {c.vitesse:4.2f}  z min {zmin * 100:6.2f} cm  raccord {saut * 1000:5.1f} mm")
    return pieds


def main():
    global SORTIE
    opt = options()
    SORTIE = opt["dir"]
    if not A.disponible():
        print("animaux : modèles absents de assets/animaux, rien à exporter")
        return
    SORTIE.mkdir(parents=True, exist_ok=True)
    fj = SORTIE / "animaux.json"
    inv = json.loads(fj.read_text(encoding="utf-8")) if fj.is_file() else {"format": 1, "ips": A.IPS, "especes": {}}
    for e in opt["especes"]:
        t0 = time.time()
        vide()
        M, clips = A.prepare(e)
        print(f"{e} : {len(M.V)} sommets, {sum(len(f[0]) - 2 for f in M.F)} triangles, {len(M.os)} os, {len(clips)} clips ({time.time() - t0:.0f} s)")
        controle(M, clips)
        robes, commun = textures(M, opt["robes"])
        fic = {**A.fiche(M, clips), "robes": robes, "communes": commun, "matieres": sorted({f[2] for f in M.F})}
        if opt["fbx"]:
            vide()
            bpy.context.scene.unit_settings.scale_length = .01
            bpy.context.scene.render.fps = A.IPS
            ao, ob = A.construit(M, 100.)
            fic["triangles"] = sum(len(p.vertices) - 2 for p in ob.data.polygons)
            fbx(SORTIE / e / f"SK_{e}.fbx", [ao, ob])
            bpy.data.objects.remove(ob)
            for c in clips:
                a, _ = A.anime(ao, M, c, 100.)
                fbx(SORTIE / e / f"{c.nom}.fbx", [ao], True)
                bpy.data.actions.remove(a)
        inv["especes"][e] = {**inv["especes"].get(e, {}), **fic}
        fj.write_text(json.dumps(inv, ensure_ascii=False, indent=1), encoding="utf-8")
        if opt["planches"]:
            planche(e, M, [c for c in clips if not opt["clips"] or c.nom in opt["clips"]], fic, opt)
        print(f"{e} : fini en {time.time() - t0:.0f} s", flush=True)


main()
