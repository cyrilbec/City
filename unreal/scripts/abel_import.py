"""Importe Abel (blender/abel, --export) dans Unreal et le photographie : textures, matières, 15 composants à 8 LOD, attaches, carte de validation.

    UnrealEditor.exe E:/Cities/personnages/Abel/unreal/AbelEssai/AbelEssai.uproject -RenderOffScreen -unattended -nosplash
        "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/abel_import.py"

Projet d'essai séparé : ne touche pas à VieuxCarre, donc sans verrou de projet. VC_ABEL=<dossier modele> ; VC_ABEL_ETAPES=import,carte,vues,simule (bp : Blueprints seuls).
Écrit unreal_mesures.json et controle/ue_*.png dans le dossier du modèle, puis quitte."""
import json
import os
import time
import traceback
from pathlib import Path

import unreal

D = Path(os.environ.get("VC_ABEL") or "E:/Cities/personnages/Abel/modele")
ETAPES = (os.environ.get("VC_ABEL_ETAPES") or "import,carte,vues,simule").split(",")
R = "/Game/Characters/Abel"
CARTE = R + "/Maps/L_Abel_Validation"
DEMO = R + "/Maps/L_Abel_Demo"
M = json.loads((D / "Abel_manifeste.json").read_text(encoding="utf8"))
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
SME = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
res = {"version": unreal.SystemLibrary.get_engine_version(), "composants": {}, "ecarts": []}


def log(*a):
    unreal.log_warning("[abel] " + " ".join(str(x) for x in a))


def ecart(*a):
    res["ecarts"].append(" ".join(str(x) for x in a))
    log("ECART", *a)


# ------------------------------------------------------------------ textures et matières
def textures():
    noms = sorted({m[k] for m in M["matieres"] for k in ("T_couleur", "T_normale", "T_rugosite") if m.get(k)})
    taches = []
    for n in noms:
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = str(D / "textures" / n), R + "/Textures", Path(n).stem
        t.automated, t.replace_existing, t.save = True, True, False
        taches.append(t)
    AT.import_asset_tasks(taches)
    for n in noms:
        t = unreal.load_asset(f"{R}/Textures/{Path(n).stem}")
        if not t:
            ecart("texture absente", n)
            continue
        if "Normal" in n:
            t.set_editor_property("srgb", False)
            t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            t.set_editor_property("flip_green_channel", True)                  # cartes en +Y, Unreal lit en -Y
        elif "Roughness" in n:
            t.set_editor_property("srgb", False)
            t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        EAL.save_loaded_asset(t)


def maitre(nom, genre):
    m = AT.create_asset(nom, R + "/Materials", unreal.Material, unreal.MaterialFactoryNew())
    N = lambda c, x, y: MEL.create_material_expression(m, c, x, y)
    P = unreal.MaterialProperty
    m.set_editor_property("used_with_skeletal_mesh", True)
    if genre == "cornee":
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        for v, prop in ((.05, P.MP_OPACITY), (.04, P.MP_ROUGHNESS), (1., P.MP_SPECULAR)):
            c = N(unreal.MaterialExpressionConstant, -300, 0)
            c.set_editor_property("r", v)
            MEL.connect_material_property(c, "", prop)
        MEL.recompile_material(m)
        EAL.save_loaded_asset(m)
        return m
    blanc = unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture")
    tc = N(unreal.MaterialExpressionTextureSampleParameter2D, -900, 0)
    tc.set_editor_property("parameter_name", "Couleur")
    tc.set_editor_property("texture", blanc)
    te = N(unreal.MaterialExpressionVectorParameter, -900, 250)
    te.set_editor_property("parameter_name", "Teinte")
    te.set_editor_property("default_value", unreal.LinearColor(1, 1, 1, 1))
    mu = N(unreal.MaterialExpressionMultiply, -600, 0)
    MEL.connect_material_expressions(tc, "RGB", mu, "A")
    MEL.connect_material_expressions(te, "", mu, "B")
    fin = mu
    if genre == "tissu":                                                         # usure et nuances peintes par sommet
        vc = N(unreal.MaterialExpressionVertexColor, -900, 450)
        fin = N(unreal.MaterialExpressionMultiply, -400, 0)
        MEL.connect_material_expressions(mu, "", fin, "A")
        MEL.connect_material_expressions(vc, "", fin, "B")
    MEL.connect_material_property(fin, "", P.MP_BASE_COLOR)
    r = N(unreal.MaterialExpressionScalarParameter, -900, 650)
    r.set_editor_property("parameter_name", "Rugosite")
    r.set_editor_property("default_value", .5)
    me = N(unreal.MaterialExpressionScalarParameter, -900, 750)
    me.set_editor_property("parameter_name", "Metal")
    MEL.connect_material_property(me, "", P.MP_METALLIC)
    if genre in ("tissu", "peau", "tex"):
        tn = N(unreal.MaterialExpressionTextureSampleParameter2D, -900, 900)
        tn.set_editor_property("parameter_name", "Normale")
        tn.set_editor_property("texture", unreal.load_asset("/Engine/EngineMaterials/DefaultNormal"))
        tn.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        if genre == "peau":                                                      # rides adoucies : la lumière d'Unreal les creuse plus que Blender
            c3 = N(unreal.MaterialExpressionConstant3Vector, -900, 1300)
            c3.set_editor_property("constant", unreal.LinearColor(.72, .72, 1, 1))
            mn = N(unreal.MaterialExpressionMultiply, -600, 950)
            MEL.connect_material_expressions(tn, "RGB", mn, "A")
            MEL.connect_material_expressions(c3, "", mn, "B")
            MEL.connect_material_property(mn, "", P.MP_NORMAL)
        else:
            MEL.connect_material_property(tn, "RGB", P.MP_NORMAL)
    if genre in ("tissu", "tex"):
        tr = N(unreal.MaterialExpressionTextureSampleParameter2D, -900, 1150)
        tr.set_editor_property("parameter_name", "RugositeCarte")
        tr.set_editor_property("texture", unreal.load_asset(f"{R}/Textures/T_PBR_03_Drap_Gris_Roughness"))
        tr.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        MEL.connect_material_property(tr, "R", P.MP_ROUGHNESS)
    else:
        MEL.connect_material_property(r, "", P.MP_ROUGHNESS)
    if genre == "peau":
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_SUBSURFACE_PROFILE)
        o = N(unreal.MaterialExpressionConstant, -600, 1400)
        o.set_editor_property("r", .55)
        MEL.connect_material_property(o, "", P.MP_OPACITY)
    if genre == "cartes":
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("opacity_mask_clip_value", .33)
        MEL.connect_material_property(tc, "A", P.MP_OPACITY_MASK)
        m.set_editor_property("dither_opacity_mask", True)
        z = N(unreal.MaterialExpressionTwoSidedSign, -900, 950)                   # annule le retournement au dos : la carte garde la normale de la peau
        x = N(unreal.MaterialExpressionConstant2Vector, -900, 1050)
        ap = N(unreal.MaterialExpressionAppendVector, -600, 950)
        MEL.connect_material_expressions(x, "", ap, "A")
        MEL.connect_material_expressions(z, "", ap, "B")
        MEL.connect_material_property(ap, "", P.MP_NORMAL)
        s = N(unreal.MaterialExpressionConstant, -600, 1400)
        s.set_editor_property("r", .25)
        MEL.connect_material_property(s, "", P.MP_SPECULAR)
    if genre in ("tissu", "tex", "uni"):
        m.set_editor_property("two_sided", genre != "tex")
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def matieres():
    if EAL.does_directory_exist(R + "/Materials"):
        EAL.delete_directory(R + "/Materials")
    ms = {g: maitre("M_Abel_Maitre_" + g, g) for g in ("tissu", "tex", "peau", "cartes", "uni", "cornee")}
    for f in M["matieres"]:
        n = f["nom"]
        g = "cornee" if f.get("transmission", 0) > .5 else "cartes" if f.get("alpha") else "peau" if "Peau" in n else "tissu" if f.get("usure") else "tex" if f.get("T_rugosite") else "uni"
        i = AT.create_asset("MI_" + n.replace("M_", "", 1), R + "/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(i, ms[g])
        if g != "cornee":
            for p, k in (("Couleur", "T_couleur"), ("Normale", "T_normale"), ("RugositeCarte", "T_rugosite")):
                if f.get(k) and (p == "Couleur" or g in ("tissu", "tex") or (p == "Normale" and g == "peau")):
                    MEL.set_material_instance_texture_parameter_value(i, p, unreal.load_asset(f"{R}/Textures/{Path(f[k]).stem}"))
            t = f.get("teinte") or ([1, 1, 1] if f.get("T_couleur") else f["couleur"])
            if g == "cartes" and "Cartes" in n:                                  # poils gris et non blancs sous le soleil d'Unreal
                t = [x * (.60 if n.endswith("Cartes") else .78) for x in t]
            MEL.set_material_instance_vector_parameter_value(i, "Teinte", unreal.LinearColor(*t, 1))
            MEL.set_material_instance_scalar_parameter_value(i, "Rugosite", f["rugosite"])
            MEL.set_material_instance_scalar_parameter_value(i, "Metal", f["metal"])
        MEL.update_material_instance(i)
        EAL.save_loaded_asset(i)
    log("matières", len(M["matieres"]))


# ------------------------------------------------------------------ maillages
def importe(piece, sq):
    ui = unreal.FbxImportUI()
    for k, v in dict(import_mesh=True, import_textures=False, import_materials=False, import_as_skeletal=True, import_animations=False, create_physics_asset=False,
                     automated_import_should_detect_type=False, mesh_type_to_import=unreal.FBXImportType.FBXIT_SKELETAL_MESH).items():
        ui.set_editor_property(k, v)
    if sq:
        ui.set_editor_property("skeleton", sq)
    d = ui.skeletal_mesh_import_data
    d.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
    d.set_editor_property("convert_scene", True)
    d.set_editor_property("convert_scene_unit", True)
    d.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = str(D / "fbx" / f"SK_Abel_{piece}_LOD0.fbx"), R + "/Meshes", f"SK_Abel_{piece}"
    t.automated, t.replace_existing, t.save, t.options = True, True, False, ui
    t.factory = unreal.FbxFactory()                                      # importeur historique (docs/UNREAL.md)
    AT.import_asset_tasks([t])
    m = unreal.load_asset(f"{R}/Meshes/SK_Abel_{piece}")
    if not isinstance(m, unreal.SkeletalMesh):
        raise RuntimeError(f"{piece} : pas de maillage squelettique")
    return m


def maillages():
    if EAL.does_directory_exist(R + "/Meshes"):
        EAL.delete_directory(R + "/Meshes")
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    sq = None
    for piece, mes in M["composants"].items():
        m = importe(piece, sq)
        sq = sq or m.get_editor_property("skeleton")
        if m.get_editor_property("skeleton") != sq:
            ecart(piece, "squelette différent")
        for k in range(1, 8):
            f = D / "fbx" / f"SK_Abel_{piece}_LOD{k}.fbx"
            if SME.import_lod(m, k, str(f)) != k:
                ecart(piece, "LOD", k, "non importé")
        L = []
        for s in m.get_editor_property("materials"):
            n = str(s.get_editor_property("imported_material_slot_name"))
            i = unreal.load_asset(f"{R}/Materials/MI_{n.replace('M_', '', 1)}")
            if not i:
                ecart(piece, "matière absente", n)
            s.set_editor_property("material_interface", i)
            L.append(s)
        m.set_editor_property("materials", L)
        for k in range(SME.get_lod_count(m)):
            SME.set_lod_properties(m, k, {"ScreenSize": f"(Default={M['seuils_ecran'][k]:.6f})"})
        res["seuils"] = [SME.get_lod_properties(m, k).get("ScreenSize") for k in range(SME.get_lod_count(m))]
        b = m.get_bounds()
        res["composants"][piece] = {"lods": SME.get_lod_count(m), "sommets": [SME.get_num_verts(m, k) for k in range(SME.get_lod_count(m))], "sections": [SME.get_num_sections(m, k) for k in range(SME.get_lod_count(m))],
                                    "centre_cm": [round(v, 1) for v in (b.origin.x, b.origin.y, b.origin.z)], "demi_cm": [round(v, 1) for v in (b.box_extent.x, b.box_extent.y, b.box_extent.z)],
                                    "triangles_source": [x["triangles"] for x in mes]}
        if SME.get_lod_count(m) != 8:
            ecart(piece, "nombre de LOD", SME.get_lod_count(m))
        EAL.save_loaded_asset(m)
    EAL.save_loaded_asset(sq)
    # attaches
    corps = unreal.load_asset(R + "/Meshes/SK_Abel_Corps")
    res["attaches"] = {}
    APE = unreal.AnimPoseExtensions
    ref = APE.get_reference_pose(sq)
    for n, (os_, p) in M["attaches"].items():                                  # Blender (x, y, z) en m, avant -y : Unreal (x, -y, z) en cm, avant +y ; axes du personnage, pas de l'os
        b = APE.get_bone_pose(ref, os_, unreal.AnimPoseSpaces.WORLD)
        w = unreal.Transform(unreal.Vector(p[0] * 100, -p[1] * 100, p[2] * 100), unreal.Rotator(0, 0, 0), unreal.Vector(1, 1, 1))
        try:
            SME.add_socket(corps, n.replace("SOCKET_", ""), os_, unreal.MathLibrary.make_relative_transform(w, b), True)
            res["attaches"][n] = [os_, [round(v, 1) for v in (b.translation.x, b.translation.y, b.translation.z)]]
        except Exception as x:
            ecart("attache", n, str(x)[:200])
    res["attaches_relues"] = len(SME.list_sockets(corps))
    EAL.save_loaded_asset(corps)
    EAL.save_loaded_asset(sq)
    log("maillages", len(res["composants"]))
    (D / "unreal_mesures.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf8")


def animation():
    corps = unreal.load_asset(R + "/Meshes/SK_Abel_Corps")
    ui = unreal.FbxImportUI()
    for k, v in dict(import_mesh=False, import_textures=False, import_materials=False, import_as_skeletal=True, import_animations=True, automated_import_should_detect_type=False,
                     mesh_type_to_import=unreal.FBXImportType.FBXIT_ANIMATION, skeleton=corps.get_editor_property("skeleton")).items():
        ui.set_editor_property(k, v)
    ui.anim_sequence_import_data.set_editor_property("convert_scene", True)
    ui.anim_sequence_import_data.set_editor_property("convert_scene_unit", True)
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = str(D / "fbx" / "A_Abel_Amplitude.fbx"), R + "/Animations", "A_Abel_Amplitude"
    t.automated, t.replace_existing, t.save, t.options = True, True, True, ui
    t.factory = unreal.FbxFactory()
    AT.import_asset_tasks([t])
    a = unreal.load_asset(R + "/Animations/A_Abel_Amplitude")
    if not a:
        ecart("animation non importée")
        return
    if not a.get_editor_property("skeleton"):
        ecart("animation sans squelette : Abel resterait figé")
    res["animation_s"] = round(a.get_play_length(), 2)


def nettoie():
    """Du plus dépendant au moins dépendant : un Blueprint encore posé dans la carte refuse d'être supprimé."""
    # l'animation s'efface sur le disque, avant tout chargement : réimportée par-dessus, elle perdait son squelette (Abel figé, et suppression de la carte refusée)
    (Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())) / "Characters/Abel/Animations/A_Abel_Amplitude.uasset").unlink(missing_ok=True)
    unreal.AssetRegistryHelpers.get_asset_registry().search_all_assets(True)
    for a in (CARTE, DEMO, R + "/Sequences/LS_Abel_Amplitude", R + "/BP_Abel", R + "/BP_Abel_Equipe"):
        if EAL.does_asset_exist(a) and not EAL.delete_asset(a):
            ecart("suppression refusée", a)
    unreal.SystemLibrary.collect_garbage()


def blueprint(equipe):
    """BP_Abel / BP_Abel_Equipe : un composant par pièce, enfants du corps, et LODSync piloté par la tenue (la tête, trop petite à l'écran, donnait LOD4 à 2,5 m ; toutes les pièces ont 8 niveaux : pas de mappage à faire)."""
    nom = "BP_Abel_Equipe" if equipe else "BP_Abel"
    f = unreal.BlueprintFactory()
    f.set_editor_property("parent_class", unreal.Actor)
    bp = AT.create_asset(nom, R, unreal.Blueprint, f)
    ss, lib = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem), unreal.SubobjectDataBlueprintFunctionLibrary
    anim = unreal.load_asset(R + "/Animations/A_Abel_Amplitude")

    def ajoute(cls, n, parent):
        h, err = ss.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=parent, new_class=cls, blueprint_context=bp))
        ss.rename_subobject(h, unreal.Text(n))
        return h, lib.get_object(lib.get_data(h))
    if not bp:
        raise RuntimeError(nom + " : création refusée")
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    racine = ss.k2_gather_subobject_data_for_blueprint(bp)[0]
    pieces = ["Corps"] + [p for p in M["composants"] if p not in ("Corps", "ToileCiree") and not (p in M["amovibles"] and not equipe) and not (equipe and p == "Cheveux")]
    parent = racine
    for p in pieces:
        h, c = ajoute(unreal.SkeletalMeshComponent, p, parent)
        c.set_editor_property("skeletal_mesh_asset", unreal.load_asset(f"{R}/Meshes/SK_Abel_{p}"))
        if anim:
            c.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
            d = c.get_editor_property("animation_data")
            d.set_editor_property("anim_to_play", anim)
            c.set_editor_property("animation_data", d)
        if p == "Corps":
            parent = h
    _, s = ajoute(unreal.LODSyncComponent, "LODSync", racine)
    s.set_editor_property("num_lo_ds", 8)
    L = []
    for p in pieces:
        x = unreal.ComponentSync()
        x.set_editor_property("name", p)
        x.set_editor_property("sync_option", unreal.SyncOption.DRIVE if p == "Tenue" else unreal.SyncOption.PASSIVE)
        L.append(x)
    s.set_editor_property("components_to_sync", L)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    res[nom] = {"composants": len(pieces), "lodsync": len(s.get_editor_property("components_to_sync"))}


def sequence(acteur):
    """LS_Abel_Amplitude : les composants jouent la même animation, rejouable dans Sequencer."""
    n = R + "/Sequences/LS_Abel_Amplitude"
    if EAL.does_asset_exist(n):
        EAL.delete_asset(n)
    ls = AT.create_asset("LS_Abel_Amplitude", R + "/Sequences", unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    ls.set_display_rate(unreal.FrameRate(30, 1))
    a = unreal.load_asset(R + "/Animations/A_Abel_Amplitude")
    fin_ = int(round(a.get_play_length() * 30))
    ls.set_playback_start(0)
    ls.set_playback_end(fin_)
    ls.add_possessable(acteur)
    for c in acteur.get_components_by_class(unreal.SkeletalMeshComponent):
        t = ls.add_possessable(c).add_track(unreal.MovieSceneSkeletalAnimationTrack)
        s = t.add_section()
        s.set_range(0, fin_)
        q = s.get_editor_property("params")
        q.set_editor_property("animation", a)
        s.set_editor_property("params", q)
    EAL.save_loaded_asset(ls)


# ------------------------------------------------------------------ carte
def pose_abel(x, equipe, lod=0, yaw=0.0):
    for p in M["composants"]:
        if p == "ToileCiree" or (p in M["amovibles"] and not equipe) or (equipe and p == "Cheveux"):
            continue
        a = EAS.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(x, 0, 0), unreal.Rotator(0, 0, yaw))
        a.set_actor_label(f"Abel_{'equipe' if equipe else 'base'}_{lod}_{p}")
        c = a.skeletal_mesh_component
        c.set_skinned_asset_and_update(unreal.load_asset(f"{R}/Meshes/SK_Abel_{p}")) if hasattr(c, "set_skinned_asset_and_update") else c.set_skeletal_mesh_asset(unreal.load_asset(f"{R}/Meshes/SK_Abel_{p}"))
        c.set_editor_property("forced_lod_model", lod + 1)


def decor(carte_, sol_m=20000):
    if EAL.does_asset_exist(carte_):
        EAL.delete_asset(carte_)
    LES.new_level(carte_)
    sol = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0))
    sol.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    sol.set_actor_scale3d(unreal.Vector(sol_m, sol_m, 1))
    sol.static_mesh_component.set_material(0, unreal.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
    s = EAS.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 500), unreal.Rotator(0, -38, -125))
    s.light_component.set_editor_property("intensity", 4.4)
    s.light_component.set_editor_property("light_source_angle", 4.0)                # bord des ombres adouci, comme sous un voile de nuages
    s.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    for yaw, i in ((70, 1.6), (200, .9)):                                           # appoints sans ombre : déboucher le dos et le côté sombre
        s = EAS.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 500), unreal.Rotator(0, -25, yaw))
        s.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        s.light_component.set_editor_property("intensity", i)
        s.light_component.set_editor_property("cast_shadows", False)
        s.light_component.set_editor_property("atmosphere_sun_light", False)
    EAS.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0))
    c = EAS.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 300))
    c.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    c.light_component.set_editor_property("real_time_capture", True)
    c.light_component.set_editor_property("intensity", 2.5)
    v = EAS.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
    v.set_editor_property("unbound", True)
    q = v.get_editor_property("settings")
    for k, x in (("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL), ("auto_exposure_bias", float(os.environ.get("VC_EXPO") or 0)), ("auto_exposure_apply_physical_camera_exposure", False)):
        q.set_editor_property("override_" + k, True)
        q.set_editor_property(k, x)
    v.set_editor_property("settings", q)


def demo():
    """L_Abel_Demo : tête nue, équipé, et équipé animé ; à ouvrir avec -game, départ à hauteur d'homme devant eux."""
    decor(DEMO)
    pose_abel(-170, False)
    pose_abel(0, True)
    a = EAS.spawn_actor_from_object(unreal.load_asset(f"{R}/BP_Abel_Equipe"), unreal.Vector(230, 0, 0))
    a.set_actor_label("Abel_anime")
    EAS.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(30, 250, 160), unreal.Rotator(0, 0, -90))
    LES.save_current_level()


def carte():
    decor(CARTE)
    pose_abel(0, False)
    pose_abel(260, True)
    for k in range(8):
        pose_abel(-1600 + 150 * k, True, k)
    for nom, x in (("BP_Abel", 700), ("BP_Abel_Equipe", 1100)):
        a = EAS.spawn_actor_from_object(unreal.load_asset(f"{R}/{nom}"), unreal.Vector(x, 0, 0))
        a.set_actor_label(nom)
        if nom == "BP_Abel":
            sequence(a)
    LES.save_current_level()


# caméra : (cible, distance, lacet autour de la cible ; 0 = de face, le personnage regarde +Y), champ, taille
VUES = {"base_face": ((0, 0, 95), 520, 0, 24, (900, 1300)), "base_tq": ((0, 0, 95), 520, 38, 24, (900, 1300)), "base_dos": ((0, 0, 95), 520, 180, 24, (900, 1300)),
        "visage_face": ((0, 5, 174), 150, 0, 15, (1100, 1100)), "visage_tq": ((0, 5, 174), 150, 40, 15, (1100, 1100)), "visage_profil": ((0, 3, 174), 150, 90, 15, (1100, 1100)),
        "mains": ((41, 3, 91), 120, 30, 13, (1100, 900)), "bottes": ((0, 5, 20), 200, 35, 18, (1100, 900)),
        "equipe_face": ((260, 0, 100), 560, 0, 24, (900, 1300)), "equipe_tq": ((260, 0, 100), 560, 38, 24, (900, 1300)), "equipe_dos": ((260, 0, 100), 560, 205, 24, (900, 1300)), "equipe_visage": ((260, 5, 170), 190, 30, 18, (1100, 1100)),
        "bras_leves": ((700, 0, 95), 560, 38, 24, (900, 1300), 35), "coudes": ((700, 0, 95), 560, 38, 24, (900, 1300), 105), "accroupi": ((700, 0, 95), 560, 38, 24, (900, 1300), 175), "grand_pas": ((700, 0, 95), 560, 38, 24, (900, 1300), 245),
        "grand_pas_dos": ((700, 0, 95), 560, 205, 24, (900, 1300), 245), "bras_leves_dos": ((700, 0, 95), 560, 205, 24, (900, 1300), 35),
        **{f"recul_{d}": ((1100, 0, 100), d * 100, 20, 30, (1000, 1000)) for d in (3, 6, 12, 25, 50)},
        "lods": ((-1075, 0, 100), 2700, 0, 27, (2400, 520))}
if os.environ.get("VC_ABEL_VUES"):
    VUES = {k: v for k, v in VUES.items() if k in os.environ["VC_ABEL_VUES"].split(",")}


def vues():
    import math
    cam = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(0, 0, 0))
    etat = {"i": -1, "t": time.time() + float(os.environ.get("VC_PREMIER") or 30), "tache": None, "h": None}
    noms = list(VUES)

    def tick(dt):
        try:
            if etat["tache"] and not etat["tache"].is_task_done() and time.time() - etat["t"] < 60:
                return
            if time.time() < etat["t"]:
                return
            if etat["tache"] is None and etat["i"] >= 0 and not etat.get("pris"):
                n = noms[etat["i"]]
                etat["tache"] = unreal.AutomationLibrary.take_high_res_screenshot(*VUES[n][4], str(D / "controle" / f"ue_{n}.png"), cam)
                etat["pris"], etat["t"] = True, time.time()
                return
            etat["i"] += 1
            if etat["i"] >= len(noms):
                unreal.unregister_slate_post_tick_callback(etat["h"])
                LES.eject_pilot_level_actor()
                simule() if "simule" in ETAPES else fin()
                return
            c, d, az, f, _, *temps = VUES[noms[etat["i"]]]
            if temps:
                LSE = unreal.LevelSequenceEditorBlueprintLibrary
                if not etat.get("seq"):
                    LSE.open_level_sequence(unreal.load_asset(R + "/Sequences/LS_Abel_Amplitude"))
                    etat["seq"] = True
                q = unreal.MovieSceneSequencePlaybackParams()
                q.set_editor_property("position_type", unreal.MovieScenePositionType.FRAME)
                q.set_editor_property("frame", unreal.FrameTime(unreal.FrameNumber(temps[0])))
                LSE.set_global_position(q)
                LSE.force_update()
            a = math.radians(az)
            p = unreal.Vector(c[0] + math.sin(a) * d, c[1] + math.cos(a) * d, c[2])
            cam.set_actor_location_and_rotation(p, unreal.MathLibrary.find_look_at_rotation(p, unreal.Vector(*c)), False, False)
            cam.camera_component.set_editor_property("field_of_view", f * VUES[noms[etat["i"]]][4][0] / 1000)
            cam.camera_component.set_editor_property("constrain_aspect_ratio", False)
            LES.pilot_level_actor(cam)
            etat.update(tache=None, pris=False, t=time.time() + 3)
        except Exception:
            log(traceback.format_exc())
            unreal.unregister_slate_post_tick_callback(etat["h"])
            fin()
    etat["h"] = unreal.register_slate_post_tick_callback(tick)


def simule():
    """A08 : LOD choisis par le moteur en simulation (LODSync ne tourne pas dans l'éditeur à l'arrêt)."""
    LES.editor_play_simulate()
    D_ = (1.2, 2.5, 5, 10, 20, 40, 80, 160, 80, 40, 20, 10, 5, 2.5, 1.2)
    e = {"i": -1, "t": time.time() + 6, "h": None, "r": []}

    def tick(dt):
        if time.time() < e["t"]:
            return
        try:
            w = UES.get_game_world()
            a = next(x for x in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.Actor) if x.get_class().get_name().startswith("BP_Abel_Equipe"))
            if e["i"] >= 0 and e["n"] < 3:                                     # trois images : le LOD suit avec une image de retard
                e["n"] += 1
                unreal.AutomationLibrary.take_high_res_screenshot(800, 800, str(D / "controle" / "dolly" / f"{e['i']:02d}_{D_[e['i']]}m.png"))
                e["t"] = time.time() + .7
                return
            if e["i"] >= 0:
                L = {c.get_name(): c.get_predicted_lod_level() for c in a.get_components_by_class(unreal.SkeletalMeshComponent)}
                e["r"].append({"distance_m": D_[e["i"]], "lods": sorted(set(L.values())), "tete": L.get("Tete"), "sync": a.get_component_by_class(unreal.LODSyncComponent).get_lod_sync_debug_text(),
                               "vu": a.was_recently_rendered(.5)})
            e["i"] += 1
            if e["i"] < len(D_):
                y = 1100
                UES.set_level_viewport_camera_info(unreal.Vector(y, D_[e["i"]] * 100, 172), unreal.Rotator(0, 0, -90))
                (D / "controle" / "dolly").mkdir(exist_ok=True)               # hors écran, la vue n'est dessinée que si on la photographie
                e["n"] = 0
                e["t"] = time.time() + .4
                return
        except Exception:
            e["r"].append(traceback.format_exc()[-400:])
        unreal.unregister_slate_post_tick_callback(e["h"])
        res["lod_auto"] = e["r"]
        (D / "unreal_lod_auto.json").write_text(json.dumps(e["r"], indent=1, ensure_ascii=False), encoding="utf8")
        LES.editor_request_end_play()
        fin()
    e["h"] = unreal.register_slate_post_tick_callback(tick)


def fin():
    if "import" in ETAPES:
        (D / "unreal_mesures.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf8")
    log("FIN", len(res["ecarts"]), "écart(s)")
    unreal.SystemLibrary.quit_editor()


try:
    if "import" in ETAPES:
        nettoie()
        textures()
        matieres()
        maillages()
        animation()
        blueprint(False)
        blueprint(True)
    if "cornee" in ETAPES:                                                       # répare la seule matière de la cornée
        n = R + "/Materials/M_Abel_Maitre_cornee"
        i = unreal.load_asset(R + "/Materials/MI_Abel_Cornee")
        MEL.set_material_instance_parent(i, unreal.load_asset(n) if EAL.does_asset_exist(n) else maitre("M_Abel_Maitre_cornee", "cornee"))
        MEL.update_material_instance(i)
        EAL.save_loaded_asset(i, False)
    if "bp" in ETAPES:
        nettoie()
        animation()
        blueprint(False)
        blueprint(True)
    if "carte" in ETAPES or "demo" in ETAPES:
        demo()
    if "carte" in ETAPES:
        carte()
    else:
        LES.load_level(CARTE)
    vues() if "vues" in ETAPES else simule() if "simule" in ETAPES else fin()
except Exception:
    ecart(traceback.format_exc())
    fin()
