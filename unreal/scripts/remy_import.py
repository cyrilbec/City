"""Deuxième étape de remy.py (VC_REMY=importer) : corps habillé, matériaux, mèches liées à la tête, Blueprint BP_MHC_Remy, retarget et ABP_Remy.

Même forme que BP_MHC_Camille pour tout ce que le C++ cherche : un composant « Body » (squelette MetaHuman, animé par ABP_Remy) et un composant « Face »
(tête du MetaHuman, pose du corps reprise par VCPersonnage.cpp). Cheveux, sourcils, cils et barbe de trois jours : GroomComponent sur « Face ».
"""
import os
import re
from pathlib import Path

import unreal

from remy import AR, ASSEMBLE, AT, EAL, ENV, MEL, MH, MODELE, OPT, SORTIE, log

MELANINE = float(ENV.get("VC_REMY_MELANINE") or 0.72)          # brun foncé, comme Camille
ROUGEUR = float(ENV.get("VC_REMY_ROUGEUR") or 0.22)
MECHES = {"Cheveux": ("Hair", ENV.get("VC_REMY_COIFFURE") or "Hair_S_SideSweptFringe"), "Sourcils": ("Eyebrows", ENV.get("VC_REMY_SOURCILS") or "Eyebrows_M_Thick"),
          "Cils": ("Eyelashes", "Eyelashes_S_Thin"), "Barbe": ("Beards", ENV.get("VC_REMY_BARBE") or "Beard_M_Stubble")}


def actifs(dossier, classe=None):
    res = []
    for a in AR.get_assets_by_path(dossier, recursive=True):
        if classe is None or str(a.asset_class_path.asset_name) == classe:
            res.append(a)
    return res


def texture(fichier, dossier, normale=False):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.automated, t.save, t.replace_existing = str(fichier), dossier, True, True, True
    AT.import_asset_tasks([t])
    o = unreal.load_asset(f"{dossier}/{fichier.stem}")
    if normale:
        o.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        o.set_editor_property("srgb", False)
    EAL.save_loaded_asset(o)
    return o


def matiere_habits():
    d = f"{MH}/Habits"
    couleur = texture(SORTIE / "habits_couleur.png", d)
    normale = texture(SORTIE / "habits_normale.png", d, True)
    nom = "M_RemyHabits"
    m = unreal.load_asset(f"{d}/{nom}") if EAL.does_asset_exist(f"{d}/{nom}") else AT.create_asset(nom, d, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    for tex, prop, y, normal in ((couleur, unreal.MaterialProperty.MP_BASE_COLOR, -200, False), (normale, unreal.MaterialProperty.MP_NORMAL, 200, True)):
        e = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -500, y)
        e.set_editor_property("texture", tex)
        if normal:
            e.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        MEL.connect_material_property(e, "RGB", prop)
    r = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 50)
    r.set_editor_property("r", 0.86)
    MEL.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    m.set_editor_property("used_with_skeletal_mesh", True)
    m.set_editor_property("two_sided", True)                                      # col et poignets : envers visible, pas de trou noir
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def maillage(motif):
    for a in actifs(MODELE, "SkeletalMesh"):
        if re.search(motif, str(a.asset_name), re.I):
            return a.get_asset()
    raise RuntimeError("maillage du modèle introuvable : " + motif)


def matiere_modele(emplacement, instances):
    """Instance exportée par le moteur qui convient à un emplacement du maillage (head_shader_shader, eyeLeft_..., body_...)."""
    e = emplacement.lower()
    lod = re.search(r"lod(\d+)", e)
    regles = (("eyeleft", r"eye.*(_l$|left)"), ("eyeright", r"eye.*(_r$|right)"), ("teeth", r"teeth"), ("eyelashes", r"lash"), ("saliva", r"saliva|lacrimal"),
              ("eyeshell", r"occlusion|shell"), ("eyeedge", r"lacrimal|edge"), ("cartilage", r"cartilage"),
              ("head", r"skin.*lod%s(?!\d)" % (lod.group(1) if lod else "0")), ("body", r"body|skin"))
    for cle, motif in regles:
        if e.startswith(cle):
            for n, mi in instances:
                if re.search(motif, n, re.I):
                    return mi
            if cle == "head":
                for n, mi in instances:
                    if re.search(r"skin", n, re.I):
                        return mi
    return None


def habille_materiaux(mesh, sous_dossier, habits=None):
    inst = [(str(a.asset_name), a.get_asset()) for a in actifs(f"{MODELE}", "MaterialInstanceConstant") if sous_dossier in str(a.package_name)]
    log("instances", sous_dossier, [n for n, _ in inst])
    mats = mesh.get_editor_property("materials")
    nouveaux = []
    for s in mats:
        nom = str(s.material_slot_name)
        if habits and nom.startswith("habits"):
            mi = habits
        else:
            mi = matiere_modele("body" if nom == "peau" else nom, inst)
        if mi is None:
            mi = unreal.load_asset("/MetaHumanCharacter/Materials/M_Hide")
            log("emplacement sans matériau, caché :", nom)
        else:
            pass  # les instances exportées servent telles quelles
        s.set_editor_property("material_interface", mi)
        nouveaux.append(s)
        log("matériau", nom, "->", mi.get_name())
    mesh.set_editor_property("materials", nouveaux)
    EAL.save_loaded_asset(mesh)


def importe_corps():
    dossier = f"{MH}/Body"
    base = maillage(r"body")
    squelette = base.get_editor_property("skeleton")
    if EAL.does_asset_exist(f"{dossier}/SK_Remy_Body"):
        EAL.delete_asset(f"{dossier}/SK_Remy_Body")              # un réimport par-dessus donne parfois une taille fausse (foule.py)
    ui = unreal.FbxImportUI()
    for k, v in (("import_mesh", True), ("import_textures", False), ("import_materials", False), ("import_as_skeletal", True), ("import_animations", False),
                 ("create_physics_asset", False), ("automated_import_should_detect_type", False),
                 ("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH), ("skeleton", squelette)):
        ui.set_editor_property(k, v)
    d = ui.skeletal_mesh_import_data
    d.set_editor_property("convert_scene", True)
    d.set_editor_property("convert_scene_unit", True)
    d.set_editor_property("import_uniform_scale", 1.0)
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = str(SORTIE / "SK_Remy_Body.fbx"), dossier, "SK_Remy_Body"
    t.automated, t.save, t.replace_existing, t.options, t.factory = True, False, True, ui, unreal.FbxFactory()
    AT.import_asset_tasks([t])
    m = unreal.load_asset(f"{dossier}/SK_Remy_Body")
    b = m.get_bounds()
    log("corps importé : demi-hauteur", round(b.box_extent.z, 1), "centre z", round(b.origin.z, 1), "référence", round(base.get_bounds().box_extent.z, 1))
    if not 50 < b.box_extent.z < 120:
        raise RuntimeError("taille du corps fausse")
    return m


def meches(tete):
    res = {}
    d = f"{MH}/Grooms"
    for nom, (slot, groom) in MECHES.items():
        g = unreal.load_asset(f"{OPT}/Grooms/GroomAssets/{slot}/{groom}/{groom}")
        if g is None:
            cand = [a for a in actifs(f"{OPT}/Grooms/GroomAssets/{slot}/{groom}", "GroomAsset")]
            g = cand[0].get_asset() if cand else None
        if g is None:
            log("mèches introuvables :", slot, groom)
            continue
        ref = unreal.load_asset(f"{OPT}/Grooms/Bindings/{slot}/{groom}_Binding")
        source = ref.get_editor_property("source_skeletal_mesh") if ref else None
        chemin = f"{d}/B_{nom}"
        if EAL.does_asset_exist(chemin):
            EAL.delete_asset(chemin)
        b = unreal.GroomLibrary.create_new_groom_binding_asset_with_path(chemin, g, tete, 100, source, -1)
        if b is None:
            log("liaison impossible :", nom)
            continue
        EAL.save_loaded_asset(b)
        mats = []
        for k, gm in enumerate(g.get_editor_property("hair_groups_materials")):
            mat = gm.get_editor_property("material")
            if mat is None:
                continue
            mi_nom = f"MI_Remy_{nom}_{k}"
            mi = unreal.load_asset(f"{d}/{mi_nom}") if EAL.does_asset_exist(f"{d}/{mi_nom}") else AT.create_asset(
                mi_nom, d, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
            MEL.set_material_instance_parent(mi, mat)
            plus = {"Eyebrows": 0.28, "Eyelashes": 0.25}.get(slot, 0.0)
            for p in MEL.get_scalar_parameter_names(mi):
                if str(p).lower() == "hairmelanin":
                    MEL.set_material_instance_scalar_parameter_value(mi, p, min(1.0, MELANINE + plus))
                elif str(p).lower() == "hairredness":
                    MEL.set_material_instance_scalar_parameter_value(mi, p, 0.05 if slot == "Eyebrows" else ROUGEUR)      # sourcils : roux et clairs au soleil sinon
            if slot == "Eyebrows":                                   # sourcils mats : les reflets du poil les rendaient gris (24/12)
                for p, v in (("Intensity", 0.0), ("RIntensity", 0.03), ("TRTIntensity", 0.0), ("Spec0", 0.05), ("Spec1", 0.05), ("SpecEdge", 0.05),
                             ("SpecFront", 0.05), ("LightAmount", 0.0), ("RoughnessOverall", 0.9), ("Roughness", 0.9)):
                    if p in [str(q) for q in MEL.get_scalar_parameter_names(mi)]:
                        MEL.set_material_instance_scalar_parameter_value(mi, p, v)
            MEL.update_material_instance(mi)
            EAL.save_loaded_asset(mi)
            mats.append((str(gm.get_editor_property("slot_name")), mi))
        res[nom] = (g, b, mats)
        log("mèches", nom, groom, [s for s, _ in mats])
    return res


def assemblee():
    """Tête riggée (DNA) et Blueprint d'animation du visage, tirés de l'assemblage de MHC_Remy (remy.py, VC_REMY=assembler) ; (None, None) sans lui."""
    tete = abp = None
    for a in actifs(ASSEMBLE, "SkeletalMesh"):
        if str(a.asset_name).endswith("FaceMesh"):
            tete = a.get_asset()
    if tete is not None:
        abp = unreal.load_class(None, f"{ASSEMBLE}/Common/Face/ABP_Face.ABP_Face_C")
        if abp is None:
            raise RuntimeError("ABP_Face absent de " + ASSEMBLE)
    return tete, abp


def blueprint(corps, tete, grooms, abp_face):
    nom = "BP_" + MH.rsplit("/", 1)[1]                                          # BP_MHC_Remy ; un autre nom par personnage_mh.py
    chemin = f"{MH}/{nom}"
    if EAL.does_asset_exist(chemin):
        bp = unreal.load_asset(chemin)
    else:
        f = unreal.BlueprintFactory()
        f.set_editor_property("parent_class", unreal.Actor)
        bp = AT.create_asset(nom, MH, unreal.Blueprint, f)
    ss = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    lib = unreal.SubobjectDataBlueprintFunctionLibrary

    def liste():
        res = {}
        for h in ss.k2_gather_subobject_data_for_blueprint(bp):
            d = lib.get_data(h)
            res[str(lib.get_variable_name(d))] = (h, lib.get_object_for_blueprint(d, bp))
        return res

    def ajoute(nom_, classe, parent):
        c = liste()
        if nom_ not in c:
            h, raison = ss.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=parent, new_class=classe, blueprint_context=bp))
            ss.rename_subobject(h, nom_)
        return liste()[nom_]

    racine = ss.k2_gather_subobject_data_for_blueprint(bp)[0]
    hb, ob = ajoute("Body", unreal.SkeletalMeshComponent, racine)
    hf, of = ajoute("Face", unreal.SkeletalMeshComponent, hb)
    ob.set_skinned_asset_and_update(corps) if hasattr(ob, "set_skinned_asset_and_update") else ob.set_editor_property("skeletal_mesh_asset", corps)
    of.set_skinned_asset_and_update(tete) if hasattr(of, "set_skinned_asset_and_update") else of.set_editor_property("skeletal_mesh_asset", tete)
    if abp_face is not None:                                                   # comme BP_MHC_Camille : le visage recopie pose et courbes du corps
        of.set_editor_property("override_materials", [])
        of.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_BLUEPRINT)
        of.set_editor_property("anim_class", abp_face)
    b = corps.get_bounds()                                                     # semelles sous le zéro du squelette : on remonte le corps d'autant
    ob.set_editor_property("relative_location", unreal.Vector(0, 0, max(0.0, b.box_extent.z - b.origin.z)))
    for o in (ob, of):
        o.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        o.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    for nom_, (g, b, mats) in grooms.items():
        h, o = ajoute(nom_, unreal.GroomComponent, hf)
        o.set_editor_property("groom_asset", g)
        o.set_editor_property("binding_asset", b)
        for emplacement, mi in mats:
            i = o.get_material_index(emplacement)
            if i >= 0:
                o.set_material(i, mi)
            else:
                log("emplacement de mèches inconnu :", nom_, emplacement)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    log("Blueprint écrit :", chemin, sorted(liste()))
    return bp


def importer():
    corps = importe_corps()
    habille_materiaux(corps, "/Body/", matiere_habits())
    tete, abp_face = assemblee()
    if tete is None:                                            # pas de rig : tête exportée telle quelle, sans expressions
        tete = maillage(r"head")
        habille_materiaux(tete, "/Face/")
    bp = blueprint(corps, tete, meches(tete), abp_face)
    os.environ["VC_HEROS_NOM"] = "Remy"
    import heros
    cibles = [f"{heros.DOSSIER}/{n}" for n in ("RTG_Manny_Remy", "IK_Remy", "IK_Manny_Remy")]
    for c in cibles:                                            # le corps vient d'être réimporté : refaire
        if EAL.does_asset_exist(c):
            EAL.delete_asset(c)
    heros.retarget(corps)
    for c in cibles:
        EAL.save_asset(c, False)
    abp = heros.fait_abp(corps)
    heros.anime_corps_de_bp_camille(bp, abp)
    EAL.save_directory(MH, True, True)
    EAL.save_directory("/Game/Remy", True, True)
