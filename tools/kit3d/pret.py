"""Objets « prêts pour le jeu » : matières cuites en textures (couleur, normale, occlusion/rugosité/métal), GLB articulé,
FBX de maillages fixes avec collisions, points de prise et animations de l'objet.

    blender -b --factory-startup --python-exit-code 1 -P tools/kit3d/pret.py -- [chaise,porte,...] [--sans-images]

Les objets et leurs prises sont décrits dans secteur.py. Sorties : out/modeles/secteur_<objet>/pret/ (jamais versionnées),
data/modeles/secteur_bayou.json (résumé lu par blender/objets_gestes.py et unreal/scripts/modeles.py) et l'entrée de
data/modeles/interactions.json.
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import atelier as A                    # noqa: E402
import gabarits                        # noqa: E402
import secteur                         # noqa: E402

RACINE = A.RACINE
DATA = RACINE / "data" / "modeles"
AXES = {"x": Vector((1, 0, 0)), "y": Vector((0, 1, 0)), "z": Vector((0, 0, 1))}
r3 = lambda v: [round(float(x), 4) for x in v]


def unreal_cm(v):
    return [round(100 * float(v[0]), 2), round(-100 * float(v[1]), 2), round(100 * float(v[2]), 2)]


# ------------------------------------------------------------------ modèle
def modele(nom):
    fiche = json.loads((DATA / "fiches" / f"secteur_{nom}.json").read_text(encoding="utf-8"))
    gab = gabarits.GABARITS[fiche["famille"]]
    m = A.Modele(fiche["id"], fiche.get("graine", 1))
    m.salissure = gab.salissure
    v = gab.valeurs(fiche)
    gab.construire(m, v)
    return fiche, gab, v, m


def maillage(pieces_decalees, nom):
    """Un objet Blender des pièces données ; rend (objet, {partie: indices de sommets})."""
    mm, plages = A.Maillage(), {}
    for partie, p, Vs, Fs, decale in pieces_decalees:
        a = len(mm.V)
        mm.ajoute(p, Vs, Fs, decale)
        plages.setdefault(partie, []).extend(range(a, len(mm.V)))
    return mm.objet(nom), plages


# ------------------------------------------------------------------ cuisson
def deplie(ob):
    me = ob.data
    cuit = me.uv_layers.new(name="cuit")
    me.uv_layers["UVMap"].active_render = True
    me.uv_layers.active = cuit
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=0.003, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(margin=0.003, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    me.uv_layers.active = me.uv_layers["cuit"]


def image(nom, taille, donnees):
    im = bpy.data.images.new(nom, taille, taille, alpha=False)
    if donnees:
        im.colorspace_settings.name = "Non-Color"
    return im


def _source(nt, bsdf, nom, vers):
    """Branche dans `vers` ce qui alimente l'entrée `nom` de la matière."""
    e = bsdf.inputs[nom]
    if e.is_linked:
        nt.links.new(e.links[0].from_socket, vers)
    else:
        vers.default_value = e.default_value


def cuit(ob, nom, taille):
    """Cuit couleur, ORM (occlusion, rugosité, métal) et normale tangente sur la couche « cuit »."""
    sc = bpy.context.scene
    sc.render.bake.margin = 6
    sc.render.bake.use_clear = True
    ims = {"BC": image(f"T_{nom}_BC", taille, False), "ORM": image(f"T_{nom}_ORM", taille, True), "N": image(f"T_{nom}_N", taille, True)}
    mats = [s.material for s in ob.material_slots]
    cibles, sorties = {}, {}
    for m in mats:
        nt = m.node_tree
        c = nt.nodes.new("ShaderNodeTexImage")
        nt.nodes.active = c
        cibles[m] = c
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        sorties[m] = (out, out.inputs["Surface"].links[0].from_socket)

    def passe(cle, genre, echantillons):
        sc.cycles.samples = echantillons
        for m in mats:
            cibles[m].image = ims[cle]
            m.node_tree.nodes.active = cibles[m]
        bpy.ops.object.bake(type=genre)

    for cle, echantillons in (("BC", 6), ("ORM", 48)):
        for m in mats:
            nt = m.node_tree
            bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            em = nt.nodes.new("ShaderNodeEmission")
            if cle == "BC":
                _source(nt, bsdf, "Base Color", em.inputs["Color"])
            else:
                orm = nt.nodes.new("ShaderNodeCombineColor")
                ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
                ao.inputs["Distance"].default_value = 0.12
                ao.samples = 8
                nt.links.new(ao.outputs["AO"], orm.inputs[0])
                _source(nt, bsdf, "Roughness", orm.inputs[1])
                _source(nt, bsdf, "Metallic", orm.inputs[2])
                nt.links.new(orm.outputs[0], em.inputs["Color"])
            nt.links.new(em.outputs[0], sorties[m][0].inputs["Surface"])
        passe(cle, "EMIT", echantillons)
        for m in mats:
            m.node_tree.links.new(sorties[m][1], sorties[m][0].inputs["Surface"])
    passe("N", "NORMAL", 8)
    return ims


def matiere_cuite(nom, ims):
    m = bpy.data.materials.new(f"MI_{nom}")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def tex(cle):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = ims[cle]
        return t.outputs["Color"]
    nt.links.new(tex("BC"), bsdf.inputs["Base Color"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex("ORM"), sep.inputs[0])
    nt.links.new(sep.outputs[1], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs[2], bsdf.inputs["Metallic"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex("N"), nm.inputs["Color"])
    nt.links.new(nm.outputs[0], bsdf.inputs["Normal"])
    g = bpy.data.node_groups.get("glTF Material Output")              # occlusion : convention de l'export glTF
    if not g:
        g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        g.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    n = nt.nodes.new("ShaderNodeGroup")
    n.node_tree = g
    nt.links.new(sep.outputs[0], n.inputs["Occlusion"])
    return m


def matiere_verre():
    m = bpy.data.materials.new("MI_verre")
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0.55, 0.6, 0.57, 1)
    b.inputs["Roughness"].default_value = 0.06
    b.inputs["Alpha"].default_value = 0.22
    m.surface_render_method = "BLENDED"
    return m


# ------------------------------------------------------------------ armature et animations
def armature(nom, parties, pivots, parents):
    a = bpy.data.armatures.new("SK_" + nom)
    ob = bpy.data.objects.new("SK_" + nom, a)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for p in ["corps"] + parties:
        b = a.edit_bones.new(p)
        b.head = Vector(pivots.get(p, (0, 0, 0)))
        b.tail = b.head + Vector((0, 0.06, 0))                       # os le long de +y, sans roulis : axes du monde
        b.roll = 0.0
        if p != "corps":
            b.parent = a.edit_bones[parents.get(p, "corps")]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in ob.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return ob


def valeur(cles, image_):
    if image_ <= cles[0][0]:
        return cles[0][1]
    for (i0, v0), (i1, v1) in zip(cles, cles[1:]):
        if image_ <= i1:
            u = (image_ - i0) / max(i1 - i0, 1e-6)
            return v0 + (v1 - v0) * u * u * (3 - 2 * u)
    return cles[-1][1]


def anime(arm, animations):
    arm.animation_data_create()
    for nom, a in animations.items():
        act = bpy.data.actions.new(nom)
        arm.animation_data.action = act
        for k in range(a["images"] + 1):
            etats = {}
            for piste in a["pistes"]:
                q, t = etats.get(piste["os"], (Quaternion(), Vector((0, 0, 0))))
                v = valeur(piste["cles"], k)
                if piste["type"] == "rotation":
                    q = Quaternion(AXES[piste["axe"]], math.radians(v)) @ q
                else:
                    t = t + AXES[piste["axe"]] * v
                etats[piste["os"]] = (q, t)
            for os_, (q, t) in etats.items():
                pb = arm.pose.bones[os_]
                pb.rotation_quaternion, pb.location = q, t
                pb.keyframe_insert("rotation_quaternion", frame=k)
                pb.keyframe_insert("location", frame=k)
        slot = arm.animation_data.action_slot
        arm.animation_data.action = None
        piste_ = arm.animation_data.nla_tracks.new()
        piste_.name = nom
        bande = piste_.strips.new(nom, 0, act)
        bande.action_slot = slot
        piste_.mute = True
        for pb in arm.pose.bones:
            pb.rotation_quaternion, pb.location = Quaternion(), Vector((0, 0, 0))
    for p in arm.animation_data.nla_tracks:
        p.mute = False


# ------------------------------------------------------------------ fabrication d'un objet
def fabrique(nom, images=True):
    A.scene_vide()
    for x in list(bpy.data.actions) + list(bpy.data.images):
        bpy.data.batch_remove([x])
    d = secteur.OBJETS[nom]
    fiche, gab, v, m = modele(nom)
    ident = f"secteur_{nom}"
    sortie = RACINE / "out" / "modeles" / ident / "pret"
    sortie.mkdir(parents=True, exist_ok=True)

    D = Vector(getattr(m, "decalage", (0, 0, 0)))
    yaw = Matrix.Rotation(math.radians(d["cap"]), 4, "Z")
    gabarits.place(m, 0, 0, yaw)
    P = lambda x, y, z: yaw @ (Vector((x, y, z)) + D)                # point du modèle -> repère de l'objet (origine au sol)
    info = d["fiche"](P, v, m)

    origine = Vector(info.get("origine", (0, 0, 0)))                  # origine du GLB (main droite pour un objet porté)
    parties = info.get("parties", [])
    pivots = {k: Vector(p) for k, p in info.get("pivots", {}).items()}
    parents = info.get("parents", {})

    r = random.Random(97)
    pieces, verre = [], []
    for p in m.pieces:
        Vs, Fs, vol, defauts = A._taille(p)
        if defauts:
            raise SystemExit(f"{nom} : solide défectueux ({p.mat}) : {defauts}")
        decale = (r.uniform(0, 7), r.uniform(0, 7))
        partie = getattr(p, "partie", "corps")
        if partie in info.get("detaches", []) or not p.intact:
            continue
        (verre if p.mat.startswith("verre") else pieces).append((partie if partie in parties else "corps", p, Vs, Fs, decale))

    # --- maillage opaque : dépliage et cuisson
    ob, plages = maillage(pieces, ident)
    A.reglages(8, (640, 480), ciel=False)
    deplie(ob)
    ims = cuit(ob, nom, d.get("taille", 1024))
    for cle, im in ims.items():
        im.filepath_raw, im.file_format = str(sortie / f"T_{nom}_{cle}.png"), "PNG"
        im.save()
    me = ob.data
    me.uv_layers.remove(me.uv_layers["UVMap"])
    me.uv_layers["cuit"].name = "UVMap"
    me.color_attributes.remove(me.color_attributes["Col"])
    mat = matiere_cuite(nom, ims)
    me.materials.clear()
    me.materials.append(mat)
    me.polygons.foreach_set("material_index", np.zeros(len(me.polygons), np.int32))
    for part, idx in plages.items():
        ob.vertex_groups.new(name=part).add(idx, 1.0, "REPLACE")
    if verre:                                                        # le verre garde sa matière du moteur
        ov, pv = maillage(verre, ident + "_verre")
        ov.data.color_attributes.remove(ov.data.color_attributes["Col"])
        ov.data.materials.clear()
        ov.data.materials.append(matiere_verre())
        ov.data.polygons.foreach_set("material_index", np.zeros(len(ov.data.polygons), np.int32))
        for part, idx in pv.items():
            ov.vertex_groups.new(name=part).add(idx, 1.0, "REPLACE")
        for o in bpy.context.selected_objects:
            o.select_set(False)
        ov.select_set(True)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.join()
    triangles = A.triangles(ob)

    # --- FBX : un maillage fixe par partie (origine au pivot), collisions avec le corps
    fbx = {}
    cols = A.objets_collision(m, "SM_" + ident) if m.colliders else []
    parties_col = info.get("collisions_parties", {})                  # {indice de boîte : partie}
    for part in ["corps"] + parties:
        copie = ob.copy()
        copie.data = ob.data.copy()
        bpy.context.scene.collection.objects.link(copie)
        garde = ob.vertex_groups[part].index if part in ob.vertex_groups else None
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(copie.data)
        dl = bm.verts.layers.deform.verify()
        bmesh.ops.delete(bm, geom=[v_ for v_ in bm.verts if garde is None or garde not in v_[dl]], context="VERTS")
        piv = pivots.get(part, Vector((0, 0, 0)))
        bmesh.ops.translate(bm, verts=bm.verts[:], vec=-piv)
        bm.to_mesh(copie.data)
        bm.free()
        copie.vertex_groups.clear()
        fichier = f"SM_{ident}" + ("" if part == "corps" else f"_{part}") + ".fbx"
        copie.name = fichier[:-4]
        miens = []
        for i, c in enumerate(cols):
            if parties_col.get(i, parties_col.get(i - len(cols), "corps")) == part:
                c.data.transform(Matrix.Translation(-piv))
                c.name = f"UCX_{copie.name}_{len(miens):02d}"
                miens.append(c)
        if len(copie.data.vertices):
            A.fbx(sortie / fichier, [copie] + miens)
            fbx[part] = dict(fichier=fichier, position_m=r3(piv), position_unreal_cm=unreal_cm(piv), triangles=A.triangles(copie), collisions=len(miens))
        bpy.data.objects.remove(copie)
    for c in cols:
        bpy.data.objects.remove(c)

    # --- GLB : repère de l'objet tenu (origine donnée), articulé s'il a des parties mobiles
    me = ob.data
    me.transform(Matrix.Translation(-origine))
    piv_glb = {k: p - origine for k, p in pivots.items()}
    animations = info.get("animations", {})
    export = [ob]
    ob.name = "SM_" + ident
    if parties:
        arm = armature(ident, parties, piv_glb, parents)
        ob.parent = arm
        mod = ob.modifiers.new("os", "ARMATURE")
        mod.object = arm
        anime(arm, animations)
        export.append(arm)
    else:
        ob.vertex_groups.clear()
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in export:
        o.select_set(True)
    bpy.context.view_layer.objects.active = export[-1]
    glb = sortie / f"{ident}.glb"
    bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", use_selection=True, export_animations=bool(animations), export_animation_mode="NLA_TRACKS",
                              export_force_sampling=True, export_apply=False)
    co = np.array([tuple(v_.co) for v_ in me.vertices])
    lo, hi = co.min(0), co.max(0)
    de_partie = {i: k for k, idx in plages.items() for i in idx}       # sommets témoins pour le contrôle des gestes
    pas = max(1, len(co) // 700)
    (sortie / "points.json").write_text(json.dumps([[de_partie.get(i, "corps"), r3(co[i])] for i in range(0, len(co), pas)]), encoding="utf-8")

    # --- résumé
    point = lambda p: dict(m=r3(Vector(p) - origine), unreal_cm=unreal_cm(Vector(p) - origine))
    os_ = [dict(nom="corps", parent=None, pivot=point(origine), mobile=False)]
    for k, p in info.get("os", {}).items():
        e = dict(nom=k, parent=p.get("parent", "corps"), pivot=point(p["pivot"]), mobile=p.get("mobile", False))
        if p.get("centre") is not None:
            e["piece"] = dict(centre=point(p["centre"]))
        os_.append(e)
    prises = {k: point(p) for k, p in info.get("prises", {}).items()}
    if "main_droite" in info.get("prises", {}) and not any(o["nom"] == "main_droite" for o in os_):
        os_.append(dict(nom="main_droite", parent="corps", pivot=prises["main_droite"], mobile=False))
    resume = dict(id=ident, objet=nom, fiche=f"data/modeles/fiches/{ident}.json", categorie=info["categorie"],
                  glb=glb.relative_to(RACINE).as_posix(), dossier=sortie.relative_to(RACINE).as_posix(), fbx=fbx,
                  textures={k: f"T_{nom}_{k}.png" for k in ims}, normale="OpenGL (+Y) : inverser le vert dans Unreal", verre=bool(verre),
                  origine=info.get("origine_texte", "au sol, au milieu"), origine_glb_dans_sm_m=r3(origine), repere="x devant le personnage, y à sa gauche, z en haut (objet tenu ou utilisé)",
                  maillage=dict(boite_min=dict(m=r3(lo)), boite_max=dict(m=r3(hi))), dimensions_m=r3(hi - lo), triangles=triangles,
                  os=os_, tir_et_effets={}, fichiers=dict(glb=str(glb.relative_to(RACINE).as_posix())),
                  tenue=dict(mains=info.get("mains", 2), posture=info.get("posture", "debout"), prises=prises, rangement=info.get("rangement", "pose_au_sol"), note=info.get("note", "")),
                  animations=animations, sons={s: dict(etat="à créer") for s in info.get("sons", [])})
    f = DATA / "secteur_bayou.json"
    tout = json.loads(f.read_text(encoding="utf-8")) if f.exists() else dict(note="Écrit par tools/kit3d/pret.py. Ne pas corriger à la main.", objets={})
    tout["objets"][ident] = resume
    f.write_text(json.dumps(tout, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if images:
        montre(ident, d, sortie, animations)
    print(f"PRET {ident} : {triangles} triangles, textures {d.get('taille', 1024)}, parties {parties}, animations {list(animations)}", flush=True)


# ------------------------------------------------------------------ images de contrôle (le GLB relu)
def _assemble(chemins, sortie, colonnes):
    tuiles = []
    for c in chemins:
        im = bpy.data.images.load(str(c))
        w, h = im.size
        tuiles.append(np.array(im.pixels[:], np.float32).reshape(h, w, 4))
        bpy.data.images.remove(im)
    h, w = tuiles[0].shape[:2]
    n = len(tuiles)
    lignes = (n + colonnes - 1) // colonnes
    grand = np.ones((lignes * h, colonnes * w, 4), np.float32)
    for i, t in enumerate(tuiles):
        li, co = divmod(i, colonnes)
        grand[(lignes - 1 - li) * h:(lignes - li) * h, co * w:(co + 1) * w] = t
    out = bpy.data.images.new("planche", colonnes * w, lignes * h, alpha=True)
    out.pixels = grand.ravel()
    out.filepath_raw, out.file_format = str(sortie), "PNG"
    out.save()
    bpy.data.images.remove(out)
    for c in chemins:
        Path(c).unlink(missing_ok=True)


def montre(ident, d, sortie, animations):
    A.scene_vide()
    for g_ in list(bpy.data.node_groups):                             # l'importateur attend son propre groupe glTF
        bpy.data.node_groups.remove(g_)
    bpy.ops.import_scene.gltf(filepath=str(sortie / f"{ident}.glb"))
    arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
    maillages = [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() is arm or o.type == "MESH" and arm is None]
    for o in [o for o in bpy.data.objects if o.type == "MESH" and o not in maillages]:
        bpy.data.objects.remove(o)                                    # forme d'affichage des os
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in maillages for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    A.sol(40.0, float(lo[2]) - 0.001)
    A.reglages(32, (560, 460))
    az = d.get("az", -35)
    if arm:
        arm.animation_data_create()
        arm.animation_data.action = None
        for p in arm.animation_data.nla_tracks:
            p.mute = True
        for pb in arm.pose.bones:                                     # l'import laisse la pose d'une image animée
            pb.rotation_quaternion, pb.location = Quaternion(), Vector((0, 0, 0))
    chemins = []

    def vue(nom, a_, h_, lo_, hi_, marge=1.1):
        A.cadre_objet(lo_, hi_, azimut=a_, hauteur=h_, marge=marge, aspect=560 / 460)
        c = sortie / f"_{nom}.png"
        A.rend(c)
        chemins.append(c)
    vue("face", az, 20, lo, hi)
    vue("dos", az + 180, 30, lo, hi)
    vue("dessus", az + 80, 62, lo, hi)
    c = Vector(d.get("detail", (0, 0, 0)))
    c = lo + Vector([(hi[i] - lo[i]) * (0.5 + c[i]) for i in range(3)])
    demi = Vector((d.get("demi", 0.18),) * 3)
    vue("detail", az + 15, 28, c - demi, c + demi, 0.9)
    _assemble(chemins, sortie / "vues.png", 4)
    if arm and animations:
        chemins = []
        for nom, a in animations.items():
            act = next((x for x in bpy.data.actions if x.name.startswith(nom)), None)
            if not act:
                raise SystemExit(f"{ident} : animation « {nom} » absente du GLB relu")
            arm.animation_data.action = act
            if act.slots:
                arm.animation_data.action_slot = act.slots[0]
            for a_, h_ in ((az, 22), (az + 75, 40)):
                for k in range(8):
                    bpy.context.scene.frame_set(round(a["images"] * k / 7))
                    A.cadre_objet(lo - Vector((.12, .12, 0)), hi + Vector((.12, .12, .12)), azimut=a_, hauteur=h_, marge=d.get("marge_anim", 0.72), aspect=560 / 460)
                    c_ = sortie / f"_{nom}_{a_}_{k}.png"
                    A.rend(c_)
                    chemins.append(c_)
            arm.animation_data.action = None
            for pb in arm.pose.bones:
                pb.rotation_quaternion, pb.location = Quaternion(), Vector((0, 0, 0))
        _assemble(chemins, sortie / "anims.png", 8)


def main():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    noms = [n for x in a if not x.startswith("--") for n in x.split(",") if n] or list(secteur.OBJETS)
    for n in noms:
        fabrique(n, "--sans-images" not in a)


if __name__ == "__main__":
    main()
