"""Importe dans Unreal les modèles des gabarits (out/modeles/<id>/) et le kit de maison. Objets du secteur d'essai essayés le 27/12 ; les gabarits et le kit, seulement les pièces de la remise.

Préparer les fichiers : python tools/modele.py --tout
Lancer (une seule session Unreal à la fois) :
    UnrealEditor-Cmd.exe unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/modeles.py -AllowCommandletRendering
Variables : VC_SEULEMENT (expression régulière sur le nom du modèle), VC_FORCE=1 (réimporter même si à jour), VC_EXEMPLE=1 (niveau
/Game/Modeles/Essai avec la maison d'exemple du kit).

Objets du secteur d'essai (village sur pilotis du bayou), textures cuites : python tools/modele.py n'est pas nécessaire,
préparer avec « blender -b --factory-startup -P tools/kit3d/pret.py » puis « blender ... -P blender/objets_gestes_animer.py -- --fbx --avec-maillage ».
Variables propres : VC_SECTEUR=1 (n'importer que ces objets), VC_SQUELETTE=/Game/.../SK_..._Skeleton (squelette du personnage
pour les animations de gestes ; sans lui l'import prend celui du SK_<personnage>.fbx des gestes, à retargeter).

Ne touche que /Game/Modeles. Un modèle n'est réimporté que si son manifeste a changé (empreintes dans Data/etat_modeles.json).
"""
import hashlib
import json
import math
import os
import re
from pathlib import Path

import unreal

PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
SOURCES = RACINE / "out" / "modeles"
JEU = "/Game/Modeles"
ETAT = PROJET / "Data" / "etat_modeles.json"
ENV = os.environ

AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary

# part d'usure aux arêtes (alpha des couleurs de sommet) et couleur qui apparaît, par genre
USURE = {"email": (0.55, (0.10, 0.045, 0.018)), "peint": (0.45, (0.20, 0.17, 0.13)), "metal": (0.25, (0.14, 0.11, 0.08)), "tole": (0.3, (0.12, 0.05, 0.02))}


def log(*a):
    unreal.log("[modeles] " + " ".join(str(x) for x in a))


def manifestes():
    """(nom, dossier, manifeste) de chaque modèle construit ; les pièces du kit sont préfixées « kit_ »."""
    filtre = ENV.get("VC_SEULEMENT")
    for f in sorted(SOURCES.glob("*/*.json")):
        if f.name in ("rapport.json", "kit.json", "maison_exemple.json"):
            continue
        if f.parent.name.startswith("secteur_"):                        # importés par secteur(), avec leurs textures cuites
            continue
        man = json.loads(f.read_text(encoding="utf-8"))
        kit = f.parent.name.startswith("kit_")
        nom = ("kit_" if kit else "") + man["nom"]
        if not kit:
            r = f.parent / "rapport.json"
            if not r.exists() or not json.loads(r.read_text(encoding="utf-8"))["ok"]:
                log("ignoré (vérification échouée) :", nom)
                continue
        if not filtre or re.search(filtre, nom):
            yield nom, f.parent, man


# ------------------------------------------------------------------ matières

def texture(chemin_rel, usage):
    """Importe assets/... une fois dans /Game/Modeles/Textures."""
    nom = "T_" + re.sub(r"\W+", "_", "_".join(Path(chemin_rel).parts[-2:]).rsplit(".", 1)[0])
    cible = f"{JEU}/Textures/{nom}"
    if not EAL.does_asset_exist(cible):
        t = unreal.AssetImportTask()
        t.filename = str(RACINE / chemin_rel)
        t.destination_path, t.destination_name = f"{JEU}/Textures", nom
        t.automated, t.save = True, False
        AT.import_asset_tasks([t])
        tex = unreal.load_asset(cible)
        if tex is None:
            return None
        if usage != "couleur":
            tex.set_editor_property("srgb", False)
        if usage.startswith("normale"):
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property("flip_green_channel", usage == "normale_gl")
        EAL.save_loaded_asset(tex)
    return unreal.load_asset(cible)


def _noeud(m, cls, x, y, **props):
    e = MEL.create_material_expression(m, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def _lie(a, b, entree, sortie=""):
    MEL.connect_material_expressions(a, sortie, b, entree)


def maitre():
    """M_Modele : (texture ou teinte) x couleur de sommet, usure sur les arêtes (alpha), boue au pied, normale facultative."""
    cible = f"{JEU}/M_Modele"
    if EAL.does_asset_exist(cible):
        return unreal.load_asset(cible)
    m = AT.create_asset("M_Modele", JEU, unreal.Material, unreal.MaterialFactoryNew())
    uv = _noeud(m, unreal.MaterialExpressionTextureCoordinate, -1500, 0)
    tuile = _noeud(m, unreal.MaterialExpressionScalarParameter, -1500, 120, parameter_name="Tuile", default_value=1.0)
    d = _noeud(m, unreal.MaterialExpressionDivide, -1300, 0)
    _lie(uv, d, "A"), _lie(tuile, d, "B")
    tex = _noeud(m, unreal.MaterialExpressionTextureSampleParameter2D, -1100, -200, parameter_name="Couleur",
                 texture=unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    _lie(d, tex, "UVs")
    teinte = _noeud(m, unreal.MaterialExpressionVectorParameter, -1100, 80, parameter_name="Teinte", default_value=unreal.LinearColor(1, 1, 1, 1))
    mt = _noeud(m, unreal.MaterialExpressionMultiply, -850, -120)
    _lie(tex, mt, "A", "RGB"), _lie(teinte, mt, "B")
    vc = _noeud(m, unreal.MaterialExpressionVertexColor, -1100, 280)
    mv = _noeud(m, unreal.MaterialExpressionMultiply, -650, -60)
    _lie(mt, mv, "A"), _lie(vc, mv, "B")
    # usure des arêtes
    part = _noeud(m, unreal.MaterialExpressionScalarParameter, -850, 300, parameter_name="Usure", default_value=0.0)
    fa = _noeud(m, unreal.MaterialExpressionMultiply, -650, 260)
    _lie(vc, fa, "A", "A"), _lie(part, fa, "B")
    cu = _noeud(m, unreal.MaterialExpressionVectorParameter, -650, 400, parameter_name="CouleurUsure", default_value=unreal.LinearColor(.12, .06, .03, 1))
    lu = _noeud(m, unreal.MaterialExpressionLinearInterpolate, -450, 0)
    _lie(mv, lu, "A"), _lie(cu, lu, "B"), _lie(fa, lu, "Alpha")
    # boue au pied : hauteur au-dessus du pivot du modèle
    wp = _noeud(m, unreal.MaterialExpressionWorldPosition, -1100, 560)
    ap = _noeud(m, unreal.MaterialExpressionObjectPositionWS, -1100, 700)
    diff = _noeud(m, unreal.MaterialExpressionSubtract, -900, 600)
    _lie(wp, diff, "A"), _lie(ap, diff, "B")
    boue = _noeud(m, unreal.MaterialExpressionScalarParameter, -900, 760, parameter_name="Boue", default_value=0.0)
    code = _noeud(m, unreal.MaterialExpressionCustom, -650, 600, code="return saturate((-30.0 - P.z) / 60.0 + 0.0) * B;",
                  output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    a, b = unreal.CustomInput(), unreal.CustomInput()
    a.set_editor_property("input_name", "P")
    b.set_editor_property("input_name", "B")
    code.set_editor_property("inputs", [a, b])
    _lie(diff, code, "P"), _lie(boue, code, "B")
    cb = _noeud(m, unreal.MaterialExpressionConstant3Vector, -650, 760, constant=unreal.LinearColor(.10, .072, .042, 1))
    lb = _noeud(m, unreal.MaterialExpressionLinearInterpolate, -250, 0)
    _lie(lu, lb, "A"), _lie(cb, lb, "B"), _lie(code, lb, "Alpha")
    MEL.connect_material_property(lb, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rug = _noeud(m, unreal.MaterialExpressionScalarParameter, -450, 320, parameter_name="Rugosite", default_value=.7)
    MEL.connect_material_property(rug, "", unreal.MaterialProperty.MP_ROUGHNESS)
    metal = _noeud(m, unreal.MaterialExpressionScalarParameter, -450, 420, parameter_name="Metal", default_value=0.0)
    MEL.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)
    nor = _noeud(m, unreal.MaterialExpressionTextureSampleParameter2D, -450, 520, parameter_name="Normale",
                 sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, texture=unreal.load_asset("/Engine/EngineMaterials/DefaultNormal"))
    _lie(d, nor, "UVs")
    MEL.connect_material_property(nor, "RGB", unreal.MaterialProperty.MP_NORMAL)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def maitre_verre():
    cible = f"{JEU}/M_ModeleVerre"
    if EAL.does_asset_exist(cible):
        return unreal.load_asset(cible)
    m = AT.create_asset("M_ModeleVerre", JEU, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE)
    for prop, val, y in ((unreal.MaterialProperty.MP_OPACITY, .12, 0), (unreal.MaterialProperty.MP_ROUGHNESS, .05, 100), (unreal.MaterialProperty.MP_SPECULAR, .7, 200)):
        MEL.connect_material_property(_noeud(m, unreal.MaterialExpressionConstant, -300, y, r=val), "", prop)
    c = _noeud(m, unreal.MaterialExpressionConstant3Vector, -300, -120, constant=unreal.LinearColor(.25, .27, .24, 1))
    MEL.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def instance(nom, q):
    """MI_<nom> à partir d'une entrée « matieres » d'un manifeste."""
    cible = f"{JEU}/Matieres/MI_{nom}"
    if EAL.does_asset_exist(cible) and ENV.get("VC_FORCE") != "1":
        return unreal.load_asset(cible)
    if q["genre"] == "verre":
        parent = maitre_verre()
    else:
        parent = maitre()
    mi = unreal.load_asset(cible) or AT.create_asset("MI_" + nom, f"{JEU}/Matieres", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    if q["genre"] != "verre":
        t = q.get("textures", {})
        peint = q.get("peinture")
        scalaire = lambda k, v: MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
        vecteur = lambda k, v: MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(v[0], v[1], v[2], 1))
        if "couleur" in t and not peint:
            tex = texture(t["couleur"], "couleur")
            if tex:
                MEL.set_material_instance_texture_parameter_value(mi, "Couleur", tex)
            # la texture est ramenée à la teinte de la matière (moyenne des textures du projet proche de 0,3)
            vecteur("Teinte", [min(3.0, c / 0.3) for c in q["teinte"]])
        else:
            vecteur("Teinte", peint or q["teinte"])
        for usage in ("normale_dx", "normale_gl"):
            if usage in t:
                tex = texture(t[usage], usage)
                if tex:
                    MEL.set_material_instance_texture_parameter_value(mi, "Normale", tex)
                break
        scalaire("Tuile", q["tuile_m"])
        scalaire("Rugosite", .5 if q["genre"] == "email" else q["rugosite"])
        scalaire("Metal", q["metal"])
        part, couleur = USURE.get(q["genre"], (0.0, (0, 0, 0)))
        scalaire("Usure", part)
        vecteur("CouleurUsure", couleur)
        scalaire("Boue", {"route": .85, "eau": .7}.get(q.get("salissure"), 0.0))
    EAL.save_loaded_asset(mi)
    return mi


# ------------------------------------------------------------------ maillages

def options(un_seul):
    """Mêmes règles que `importer.options_fbx` (recopiées : importer.py lance toute la ville dès qu'on l'importe)."""
    ui = unreal.FbxImportUI()
    for k, v in (("import_mesh", True), ("import_textures", False), ("import_materials", False), ("import_as_skeletal", False), ("import_animations", False),
                 ("automated_import_should_detect_type", False), ("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)):
        ui.set_editor_property(k, v)
    for k, v in (("build_nanite", True), ("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE), ("generate_lightmap_u_vs", False),
                 ("auto_generate_collision", False), ("combine_meshes", un_seul), ("convert_scene", True), ("convert_scene_unit", True), ("force_front_x_axis", False),
                 ("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS), ("remove_degenerates", True),
                 ("build_reversed_index_buffer", False), ("import_uniform_scale", 1.0)):
        ui.static_mesh_import_data.set_editor_property(k, v)
    return ui


def importe(fbx, dossier, nom=None):
    t = unreal.AssetImportTask()
    t.filename = str(fbx)
    t.destination_path = dossier
    if nom:
        t.destination_name = nom
    t.automated, t.save = True, False
    t.replace_existing = t.replace_existing_settings = True
    t.factory = unreal.FbxFactory()
    t.options = options(nom is not None)
    AT.import_asset_tasks([t])
    return [o for o in t.get_objects() if isinstance(o, unreal.StaticMesh)]


def habille(mesh, matieres):
    verre = False
    for i, st in enumerate(mesh.get_editor_property("static_materials")):
        slot = str(st.material_slot_name)
        q = matieres.get(slot)
        if q is None:
            log("emplacement sans matière :", mesh.get_name(), slot)
            continue
        verre |= q["genre"] == "verre"
        mesh.set_material(i, instance(slot, q))
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", not verre)                # le verre translucide prive le maillage de Nanite
    mesh.set_editor_property("nanite_settings", ns)
    EAL.save_loaded_asset(mesh)


def maison_exemple(maillages):
    """Niveau d'essai : la maison assemblée avec les pièces du kit."""
    fichier = next(iter(SOURCES.glob("kit_*/maison_exemple.json")), None)
    if not fichier:
        return
    pieces = json.loads(fichier.read_text(encoding="utf-8"))
    pieces = pieces if isinstance(pieces, list) else pieces["pieces"]
    niveaux = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    acteurs = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    niveaux.new_level(f"{JEU}/Essai")
    for p in pieces:
        M = p["matrice"]
        mesh = maillages.get("kit_" + p["module"])
        if not mesh:
            continue
        col = [[M[r][c] for r in range(3)] for c in range(3)]
        ech = [math.sqrt(sum(v * v for v in c)) for c in col]
        axe = lambda k, s: unreal.Vector(s * col[k][0] / ech[k], -s * col[k][1] / ech[k], s * col[k][2] / ech[k])
        rot = unreal.MathLibrary.make_rot_from_xy(axe(0, 1), axe(1, -1))   # repère miroir en Y
        a = acteurs.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(100 * M[0][3], -100 * M[1][3], 100 * M[2][3]), rot)
        a.static_mesh_component.set_static_mesh(mesh)
        a.set_actor_scale3d(unreal.Vector(*ech))
    niveaux.save_current_level()


# ------------------------------------------------------------------ objets du secteur d'essai (textures cuites)

def maitre_cuit():
    """M_Cuit : couleur, normale et ORM (occlusion, rugosité, métal) cuites par tools/kit3d/pret.py."""
    cible = f"{JEU}/M_Cuit"
    if EAL.does_asset_exist(cible):
        return unreal.load_asset(cible)
    m = AT.create_asset("M_Cuit", JEU, unreal.Material, unreal.MaterialFactoryNew())
    blanc = unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture")
    bc = _noeud(m, unreal.MaterialExpressionTextureSampleParameter2D, -700, -250, parameter_name="Couleur", texture=blanc)
    nor = _noeud(m, unreal.MaterialExpressionTextureSampleParameter2D, -700, 50, parameter_name="Normale",
                 sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, texture=unreal.load_asset("/Engine/EngineMaterials/DefaultNormal"))
    orm = _noeud(m, unreal.MaterialExpressionTextureSampleParameter2D, -700, 350, parameter_name="ORM",
                 sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, texture=blanc)
    MEL.connect_material_property(bc, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(nor, "RGB", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(orm, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(orm, "G", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(orm, "B", unreal.MaterialProperty.MP_METALLIC)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def texture_cuite(chemin, dossier, genre):
    nom = chemin.stem
    cible = f"{dossier}/{nom}"
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = str(chemin), dossier, nom
    t.automated, t.save, t.replace_existing = True, False, True
    AT.import_asset_tasks([t])
    tex = unreal.load_asset(cible)
    if tex is None:
        return None
    if genre == "N":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("flip_green_channel", True)          # cuite en OpenGL (+Y)
    elif genre == "ORM":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
    EAL.save_loaded_asset(tex)
    return tex


def importe_glb(chemin, dossier):
    """GLB articulé (objet à parties mobiles et ses animations), par Interchange."""
    t = unreal.AssetImportTask()
    t.filename, t.destination_path = str(chemin), dossier
    t.automated, t.save, t.replace_existing = True, True, True
    AT.import_asset_tasks([t])
    return list(t.get_objects())


def importe_fbx_perso(chemin, dossier, squelette=None, animation=False):
    """Personnage (SK_<nom>.fbx, avec l'os « objet ») ou animation d'un geste (un FBX par geste) : mêmes réglages que la foule."""
    ui = unreal.FbxImportUI()
    for cle, val in (("import_mesh", not animation), ("import_textures", False), ("import_materials", False), ("import_as_skeletal", not animation),
                     ("import_animations", animation), ("automated_import_should_detect_type", False),
                     ("mesh_type_to_import", unreal.FBXImportType.FBXIT_ANIMATION if animation else unreal.FBXImportType.FBXIT_SKELETAL_MESH)):
        ui.set_editor_property(cle, val)
    if not animation:
        ui.set_editor_property("create_physics_asset", False)
    if squelette:
        ui.set_editor_property("skeleton", squelette)
    d = ui.anim_sequence_import_data if animation else ui.skeletal_mesh_import_data
    d.set_editor_property("convert_scene", True)
    d.set_editor_property("convert_scene_unit", True)
    d.set_editor_property("import_uniform_scale", 1.0)
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = str(chemin), dossier, chemin.stem
    t.automated, t.save, t.replace_existing = True, True, True
    t.options, t.factory = ui, unreal.FbxFactory()
    AT.import_asset_tasks([t])
    return list(t.get_objects())


def personnage_gestes():
    """Squelette des animations de gestes : VC_SQUELETTE, sinon celui du personnage exporté avec les gestes (os « objet » compris)."""
    if ENV.get("VC_SQUELETTE"):
        return unreal.load_asset(ENV["VC_SQUELETTE"])
    for f in sorted((RACINE / "out" / "modeles" / "gestes" / "unreal").glob("SK_*.fbx")):
        cible = f"{JEU}/Secteur/Personnage"
        mesh = unreal.load_asset(f"{cible}/{f.stem}")
        # jamais de réimport sur place (la pose de référence y perd son échelle : personnage envoyé à 80 m en jeu) : on efface et on
        # recrée, seulement quand tous les objets sont repris (leurs gestes pointent vers ce squelette)
        if mesh is not None and ENV.get("VC_FORCE") == "1" and not ENV.get("VC_SEULEMENT"):
            mesh = None
            EAL.delete_asset(f"{cible}/{f.stem}")
            EAL.delete_asset(f"{cible}/{f.stem}_Skeleton")
        if mesh is None:
            mesh = next((o for o in importe_fbx_perso(f, cible) if isinstance(o, unreal.SkeletalMesh)), None)
        if mesh is not None:
            squelette = mesh.get_editor_property("skeleton")
            EAL.save_loaded_asset(squelette, only_if_is_dirty=False)          # sinon les gestes pointent vers un squelette non enregistré
            return squelette
        log("ÉCHEC d'import du personnage des gestes :", f.name)
    return None


def corrige_racine(a):
    """Comme foule.py : l'os `root` du squelette porte l'échelle 100 et la piste des clips la remet à 1 (personnage de 1,7 cm)."""
    AL = unreal.AnimationLibrary
    n = max(2, AL.get_num_frames(a) + 1)
    t_fin = a.get_editor_property("sequence_length")
    poses = [AL.get_bone_pose_for_time(a, "root", t_fin * i / (n - 1), False) for i in range(n)]
    if abs(poses[0].scale3d.x - 100.0) < 1.0:
        return False
    a.controller.set_bone_track_keys("root", [p.translation for p in poses], [p.rotation for p in poses], [unreal.Vector(100.0, 100.0, 100.0)] * n, False)
    return True


def secteur(etat):
    f = RACINE / "data" / "modeles" / "secteur_bayou.json"
    if not f.exists():
        return 0
    n = 0
    squelette = personnage_gestes()
    nom_squelette = squelette.get_name() if squelette else "aucun"
    log("squelette des gestes :", nom_squelette)
    for nom, obj in json.loads(f.read_text(encoding="utf-8"))["objets"].items():
        if ENV.get("VC_SEULEMENT") and not re.search(ENV["VC_SEULEMENT"], nom):
            continue
        src = RACINE / obj["dossier"]
        gestes = sorted((RACINE / "out" / "modeles" / "gestes" / "unreal" / nom).glob("*.fbx"))
        fichiers = [src / x["fichier"] for x in obj["fbx"].values()] + [src / x for x in obj["textures"].values()] + [RACINE / obj["glb"]]
        manque = [x.name for x in fichiers if not x.exists()]
        if manque:
            log("secteur, fichiers absents (lancer pret.py) :", nom, manque[:3])
            continue
        empreinte = hashlib.sha1(json.dumps(obj, sort_keys=True).encode() + "".join(str(x.stat().st_size) for x in fichiers + gestes if x.exists()).encode()).hexdigest()
        cible = f"{JEU}/Secteur/{nom}"
        if etat.get(nom) == empreinte and EAL.does_asset_exist(f"{cible}/SM_{nom}") and ENV.get("VC_FORCE") != "1":
            continue
        tex = {k: texture_cuite(src / v, cible, k) for k, v in obj["textures"].items()}
        mi_chemin = f"{cible}/MI_{obj['objet']}"
        mi = unreal.load_asset(mi_chemin) or AT.create_asset(f"MI_{obj['objet']}", cible, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, maitre_cuit())
        for cle, param in (("BC", "Couleur"), ("N", "Normale"), ("ORM", "ORM")):
            if tex.get(cle):
                MEL.set_material_instance_texture_parameter_value(mi, param, tex[cle])
        EAL.save_loaded_asset(mi)
        verre = instance("secteur_verre", dict(genre="verre")) if obj["verre"] else None
        for partie, x in obj["fbx"].items():                              # un maillage fixe par partie, pivot à l'origine
            nom_sm = Path(x["fichier"]).stem
            objs = importe(src / x["fichier"], cible, nom_sm)
            if not objs:
                log("ÉCHEC d'import :", x["fichier"])
                continue
            mesh = objs[0]
            a_verre = False
            for i, st in enumerate(mesh.get_editor_property("static_materials")):
                est_verre = "verre" in str(st.material_slot_name)
                a_verre |= est_verre
                mesh.set_material(i, verre if est_verre and verre else mi)
            ns = mesh.get_editor_property("nanite_settings")
            ns.set_editor_property("enabled", not a_verre)
            mesh.set_editor_property("nanite_settings", ns)
            EAL.save_loaded_asset(mesh)
        if obj["animations"]:                                             # version articulée (os = parties mobiles)
            importe_glb(RACINE / obj["glb"], f"{cible}/SK")
        if gestes and squelette:
            for g in gestes:
                if EAL.does_asset_exist(f"{cible}/Gestes/{g.stem}"):      # un réimport sur place casse l'échelle de la piste « root »
                    EAL.delete_asset(f"{cible}/Gestes/{g.stem}")
                clips = [o for o in importe_fbx_perso(g, f"{cible}/Gestes", squelette, animation=True) if isinstance(o, unreal.AnimSequence)]
                if not clips:
                    log("ÉCHEC d'import du geste :", nom, g.name)
                for a in clips:
                    if corrige_racine(a):
                        EAL.save_loaded_asset(a)
        etat[nom] = empreinte
        ETAT.parent.mkdir(parents=True, exist_ok=True)
        ETAT.write_text(json.dumps(etat, sort_keys=True, indent=1), encoding="utf-8")
        n += 1
        unreal.SystemLibrary.collect_garbage()
    # lus par le jeu (VCObjets) : prises, pivots, événements. Jamais à la racine de Data/ : Data/interactions.json y est celui de la ville.
    dest = PROJET / "Data" / "bayou" / "objets"
    for f in ("secteur_bayou.json", "gestes_secteur.json"):
        s = RACINE / "data" / "modeles" / f
        if s.exists():
            dest.mkdir(parents=True, exist_ok=True)
            (dest / f).write_bytes(s.read_bytes())
    return n


def main():
    etat = json.loads(ETAT.read_text(encoding="utf-8")) if ETAT.exists() else {}
    log("objets du secteur importés :", secteur(etat))
    if ENV.get("VC_SECTEUR") == "1":
        return
    maillages, n = {}, 0
    for nom, dossier, man in manifestes():
        cible = f"{JEU}/{nom}"
        empreinte = hashlib.sha1(json.dumps(man, sort_keys=True).encode() + str((dossier / man["fbx"]).stat().st_size).encode()).hexdigest()
        if etat.get(nom) == empreinte and EAL.does_asset_exist(f"{cible}/SM_{nom}") and ENV.get("VC_FORCE") != "1":
            maillages[nom] = unreal.load_asset(f"{cible}/SM_{nom}")
            continue
        objs = importe(dossier / man["fbx"], cible, "SM_" + nom)          # les volumes UCX_ du fichier deviennent la collision
        if not objs:
            log("ÉCHEC d'import :", nom)
            continue
        habille(objs[0], man["matieres"])
        maillages[nom] = objs[0]
        if man.get("fbx_morceaux"):                                        # un maillage par morceau, pour la casse
            for m in importe(dossier / man["fbx_morceaux"], f"{cible}/Morceaux"):
                habille(m, man["matieres"])
        etat[nom] = empreinte
        ETAT.parent.mkdir(parents=True, exist_ok=True)
        ETAT.write_text(json.dumps(etat, sort_keys=True, indent=1), encoding="utf-8")
        n += 1
        unreal.SystemLibrary.collect_garbage()
    if ENV.get("VC_EXEMPLE") == "1":
        maison_exemple(maillages)
    log("modèles importés :", n, "sur", len(maillages))


main()
