"""Camille habillée qui rejoue les gestes d'arme de `blender/armes_base.py` : contrôle des os et images dans le moteur.

Se lance dans la copie d'essai `out/pilote_carabine/Export/Export.uproject` (jamais le projet du jeu), après `armes_base.py --perso camille
--fbx` ; la copie doit avoir reçu `os_ik.py` comme le jeu (sinon `ik_hand_gun` reste à l'origine et l'arme aux pieds).

1. Import et contrôle (sans fenêtre), écrit out/pilote_carabine/camille/rapport.json :
    UnrealEditor-Cmd.exe <copie> -run=pythonscript -script=E:/Cities/CityGame/unreal/scripts/camille_vues.py -nullrhi -unattended -nosplash -stdout
2. Images (avec fenêtre : verrous out/verrous/verrou_ue et verrou), dans out/pilote_carabine/camille/captures/ :
    UnrealEditor.exe <copie> -windowed -ResX=900 -ResY=600 -unattended -nosplash "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/camille_vues.py"
   VC_FILM=1 : une image sur deux de tirer, recharger et marche, deux angles, dans film_ue/ ; VC_CLIPS=marche n'en filme qu'une partie.

Pièges de l'éditeur (le jeu ne les a pas) :
- poser l'animation par `override_animation_data` puis basculer le mode d'animation, et le faire deux fois : la pose lue et affichée a
  sinon une étape de retard ; `set_editor_property` sur un composant de Blueprint le reconstruit et l'animation est perdue ;
- le BeginPlay ne tourne pas : accrocher `Haut` et `Robe` au corps et les sandales aux pieds ;
- le visage (ABP qui recopie le corps) ne se rafraîchit pas : sans l'accrocher au corps, son décolleté traverse le col (gris aux épaules) ;
- le tissu de la jupe n'est pas simulé et des mèches se décrochent : ne pas juger la jupe ni les cheveux sur ces images."""
import json
import os
import sys
import traceback
from pathlib import Path

import unreal

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = RACINE / "out" / "pilote_carabine" / "camille"
SORTIE = DOSSIER / "captures"
EAL = unreal.EditorAssetLibrary
APE = unreal.AnimPoseExtensions
ARME = "carabine_levier"
REF = json.loads((RACINE / "data" / "armes" / "referentiel.json").read_text(encoding="utf-8"))["armes"][ARME]
CLIPS = ("visee", "tirer", "recharger", "marche")
CORPS = "/Game/MetaHumans/MHC_Camille/Body/SKM_MHC_Camille_BodyMesh"


def log(*a):
    unreal.log_warning("PILOTE " + " ".join(str(x) for x in a))


def tache(fichier, dossier, nom, ui=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = str(fichier), dossier, nom
    t.automated, t.save, t.replace_existing = True, True, True
    if ui:
        t.factory, t.options = unreal.FbxFactory(), ui
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])


def assets(dossier, classe):
    r = []
    for c in EAL.list_assets(dossier, recursive=True):
        o = unreal.load_asset(c.split(".")[0])
        if isinstance(o, classe):
            r.append(o)
    return r


def importe():
    squelette = unreal.load_asset(CORPS).get_editor_property("skeleton")
    for clip in CLIPS:
        ui = unreal.FbxImportUI()
        for k, v in (("import_mesh", False), ("import_textures", False), ("import_materials", False), ("import_as_skeletal", False),
                     ("import_animations", True), ("create_physics_asset", False), ("automated_import_should_detect_type", False),
                     ("mesh_type_to_import", unreal.FBXImportType.FBXIT_ANIMATION), ("skeleton", squelette)):
            ui.set_editor_property(k, v)
        ui.anim_sequence_import_data.set_editor_property("convert_scene", True)
        ui.anim_sequence_import_data.set_editor_property("convert_scene_unit", True)
        nom = f"A_{ARME}_{clip}"
        tache(DOSSIER / "unreal" / f"{nom}.fbx", "/Game/Pilote/Camille", nom, ui)
        anim = unreal.load_asset(f"/Game/Pilote/Camille/{nom}")
        anim.set_editor_property("retarget_source_asset", unreal.load_asset(CORPS))      # sinon Unreal ré-étire les os
        EAL.save_loaded_asset(anim)
    if not assets("/Game/Pilote/Arme", unreal.SkeletalMesh):
        tache(RACINE / REF["fichiers"]["glb"], "/Game/Pilote/Arme", "carabine_levier")


def controle():
    corps = unreal.load_asset(CORPS)
    opt = unreal.AnimPoseEvaluationOptions()
    opt.set_editor_property("optional_skeletal_mesh", corps)
    rapport = {}
    for clip in CLIPS:
        nom = f"A_{ARME}_{clip}"
        anim = unreal.load_asset(f"/Game/Pilote/Camille/{nom}")
        attendu = json.loads((DOSSIER / "unreal" / f"{nom}.json").read_text(encoding="utf-8"))
        if not anim:
            rapport[clip] = {"erreur": "non importé"}
            continue
        ecarts = []
        for i, mains in enumerate(attendu["mains"]):
            t = i * 10 / attendu["ips"]
            p = APE.get_anim_pose_at_time(anim, min(t, anim.get_play_length()), opt)
            for os_, m in zip(("hand_r", "hand_l", "ik_hand_gun"), mains):
                u = APE.get_bone_pose(p, os_, unreal.AnimPoseSpaces.WORLD).translation
                ecarts.append(((u.x - 100 * m[0]) ** 2 + (u.y + 100 * m[1]) ** 2 + (u.z - 100 * m[2]) ** 2) ** .5)
        pieds = 0.0
        for i in range(0, int(anim.get_play_length() * attendu["ips"]) + 1, 3):
            p = APE.get_anim_pose_at_time(anim, min(i / attendu["ips"], anim.get_play_length()), opt)
            for c_ in ("l", "r"):
                a_ = APE.get_bone_pose(p, "ik_foot_" + c_, unreal.AnimPoseSpaces.WORLD).translation
                b_ = APE.get_bone_pose(p, "foot_" + c_, unreal.AnimPoseSpaces.WORLD).translation
                pieds = max(pieds, ((a_.x - b_.x) ** 2 + (a_.y - b_.y) ** 2 + (a_.z - b_.z) ** 2) ** .5)
        rapport[clip] = {"ik_pieds_cm": round(pieds, 2), "ecart_max_cm": round(max(ecarts), 2), "duree_s": round(anim.get_play_length(), 2)}
        log(clip, rapport[clip])
    (DOSSIER / "rapport.json").write_text(json.dumps(rapport, ensure_ascii=False, indent=1), encoding="utf-8")


PLAN = [("visee", [0, 20]), ("tirer", [0, 4, 20, 27, 34]), ("recharger", [14, 40, 70, 100, 135]), ("marche", [0, 12, 24, 36])]
# "mains" suit les deux mains de près, pour juger les poignets
VUES = {"profil": (-300, 40, 120), "trois_quarts": (-190, 250, 160), "gros_plan": (-120, 110, 175), "droite": (-60, -260, 150),
        "mains": (-90, 85, 35)}


def acteur(cls, lieu=(0, 0, 0), rot=None):
    s = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    return s.spawn_actor_from_class(cls, unreal.Vector(*lieu), rot or unreal.Rotator())


def joue(composant, anim, t):
    # surtout pas set_editor_property : il reconstruit le Blueprint et l'animation est perdue
    composant.set_update_animation_in_editor(True)
    composant.override_animation_data(anim, False, False, t, 0.0)
    composant.set_animation_mode(unreal.AnimationMode.ANIMATION_BLUEPRINT)       # réinitialiser APRÈS, sinon on lit la pose d'avant
    composant.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)


def ecart_os(corps, k, info):
    """Écart (cm) entre les os affichés et ceux attendus ; None entre deux relevés du .json (un toutes les 10 images)."""
    if k % 10:
        return None
    pire = 0.0
    for os_, m in zip(("hand_r", "hand_l", "ik_hand_gun"), info["mains"][k // 10]):
        t = corps.get_socket_transform(os_, unreal.RelativeTransformSpace.RTS_COMPONENT).translation
        pire = max(pire, ((t.x - 100 * m[0]) ** 2 + (t.y + 100 * m[1]) ** 2 + (t.z - 100 * m[2]) ** 2) ** .5)
    return pire


def sol_uni():
    """Gris uni : le matériau par défaut porte une grille fixe dans le monde, qui brouille le tapis roulant."""
    chemin = "/Game/Pilote/M_SolUni"
    if not EAL.does_asset_exist(chemin):
        m = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_SolUni", "/Game/Pilote", unreal.Material, unreal.MaterialFactoryNew())
        mel = unreal.MaterialEditingLibrary
        e = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector)
        e.set_editor_property("constant", unreal.LinearColor(.22, .22, .22, 1))
        mel.connect_material_property(e, "", unreal.MaterialProperty.MP_BASE_COLOR)
        mel.recompile_material(m)
        EAL.save_loaded_asset(m)
    return unreal.load_asset(chemin)


def images():
    film = bool(os.environ.get("VC_FILM"))      # une image sur deux, deux angles, attentes courtes
    global SORTIE, PLAN, VUES
    if film:
        SORTIE = DOSSIER / "film_ue"
        PLAN = [(c, list(range(0, json.loads((DOSSIER / "unreal" / f"A_{ARME}_{c}.json").read_text(encoding="utf-8"))["images"], 2)))
                for c in os.environ.get("VC_CLIPS", "tirer,recharger,marche").split(",")]
        VUES = {v: VUES[v] for v in os.environ.get("VC_VUES", "trois_quarts,gros_plan").split(",")}
    attente, essais = (3, 2) if film else (30, 4)
    SORTIE.mkdir(parents=True, exist_ok=True)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).new_level("/Game/Pilote/VuesCamille")
    monde = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    for commande in ("r.TextureStreaming 0", "r.DynamicGlobalIlluminationMethod 0", "r.EyeAdaptationQuality 0"):
        unreal.SystemLibrary.execute_console_command(monde, commande)
    sol = acteur(unreal.StaticMeshActor, (0, 0, -1))
    sol.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    sol.set_actor_scale3d(unreal.Vector(8, 8, 1))
    bandes = []
    if film:      # un tapis roulant : sol uni et une bande sombre tous les 50 cm
        sol.static_mesh_component.set_material(0, sol_uni())
        for i in range(14):
            bande = acteur(unreal.StaticMeshActor, (0, 0, -.4))
            bande.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
            bande.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube"))
            bande.static_mesh_component.set_material(0, unreal.load_asset("/Engine/EngineMaterials/BlackUnlitMaterial"))
            bande.set_actor_scale3d(unreal.Vector(5, .04, .01))
            bandes.append(bande)
    for (tangage, lacet), force in (((-40, -60), 6.0), ((-25, 40), 3.0), ((-20, -150), 2.5)):
        lum = acteur(unreal.DirectionalLight, (0, 0, 300), unreal.Rotator(roll=0, pitch=tangage, yaw=lacet))
        lum.light_component.set_editor_property("intensity", force)
        lum.light_component.set_editor_property("cast_shadows", force > 5)
    bp = unreal.EditorAssetLibrary.load_blueprint_class("/Game/MetaHumans/MHC_Camille/BP_MHC_Camille")
    perso = acteur(bp)
    pieces_perso = perso.get_components_by_class(unreal.SkeletalMeshComponent)
    corps = next((c for c in pieces_perso if c.get_name() == "Body"), None)
    for c in pieces_perso:
        c.set_update_animation_in_editor(True)
    log("composants", [c.get_name() for c in pieces_perso])
    arme = acteur(unreal.SkeletalMeshActor)
    ac = arme.skeletal_mesh_component
    ac.set_skeletal_mesh_asset(assets("/Game/Pilote/Arme", unreal.SkeletalMesh)[0])
    pieces = {a.get_name(): a for a in assets("/Game/Pilote/Arme", unreal.AnimSequence)}
    yield 1500
    k_ = unreal.AttachmentRule.KEEP_RELATIVE
    for c in perso.get_components_by_class(unreal.StaticMeshComponent):     # le jeu les chausse au départ (robe.py)
        for nom_, os_pied in (("SandaleG", "foot_l"), ("SandaleD", "foot_r")):
            if c.get_name() == nom_:
                c.attach_to_component(corps, os_pied, k_, k_, k_, False)
    for c in perso.get_components_by_class(unreal.SkinnedMeshComponent):     # BeginPlay du jeu (robe.py) : pose maîtresse
        if c.get_name() in ("Haut", "Robe", "Face"):      # Face : dans le jeu son ABP recopie le corps, pas rafraîchi ici
            c.set_leader_pose_component(corps, True)
            log("MENEUR", c.get_name())

    cam = acteur(unreal.SceneCapture2D)
    cc = cam.capture_component2d
    cible = unreal.RenderingLibrary.create_render_target2d(monde, 700, 700, unreal.TextureRenderTargetFormat.RTF_RGBA8)
    cc.set_editor_property("texture_target", cible)
    cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cc.set_editor_property("projection_type", unreal.CameraProjectionMode.ORTHOGRAPHIC)
    cc.set_editor_property("capture_every_frame", False)
    cc.set_editor_property("capture_on_movement", False)
    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    cc.set_editor_property("post_process_settings", pp)

    for clip, instants in PLAN:
        nom = f"A_{ARME}_{clip}"
        anim = unreal.load_asset(f"/Game/Pilote/Camille/{nom}")
        info = json.loads((DOSSIER / "unreal" / f"{nom}.json").read_text(encoding="utf-8"))
        for k in instants:
            # marche filmée : le sol défile à la vitesse du clip (déplacer le personnage laisse ses cheveux sur place), un pied qui glisse se voit
            for i, bande in enumerate(bandes):
                y = (i * 50 - info.get("vitesse_cm_s", 0) * k / info["ips"] + 300) % 700 - 300
                bande.set_actor_location(unreal.Vector(0, y, -.4), False, False)
            joue(corps, anim, k / info["ips"])
            yield 6
            joue(corps, anim, k / info["ips"])      # le moteur ne publie la pose qu'à l'application suivante
            e = ecart_os(corps, k, info)
            if e is not None and e > .5:
                log("ATTENTION", clip, k, "os à", round(e, 1), "cm de l'attendu")
            os_ = corps.get_socket_transform("ik_hand_gun", unreal.RelativeTransformSpace.RTS_WORLD)
            arme.set_actor_location_and_rotation(os_.translation, os_.rotation.rotator(), False, False)
            for a in info.get("animations_arme", []):
                piece = next((p for n, p in pieces.items() if n.endswith(a["nom"])), None)
                if piece and k >= a["image"]:
                    t_ = min((k - a["image"]) / info["ips"], piece.get_play_length())
                    joue(ac, piece, t_)
                    joue(ac, piece, t_)
            yield attente
            for vue, lieu in VUES.items():
                l = unreal.Vector(*lieu)
                centre = unreal.Vector(0, 25, 135) if vue == "gros_plan" else unreal.Vector(0, 25, 92)
                cc.set_editor_property("ortho_width", 100.0 if vue == "gros_plan" else 210.0)
                if vue == "mains":
                    d_, g_ = (corps.get_socket_transform(n, unreal.RelativeTransformSpace.RTS_WORLD).translation for n in ("hand_r", "hand_l"))
                    centre = (d_ + g_) * .5
                    l = centre + unreal.Vector(*lieu)
                    cc.set_editor_property("ortho_width", 62.0)
                cam.set_actor_location_and_rotation(l, unreal.MathLibrary.find_look_at_rotation(l, centre), False, False)
                for _ in range(essais):
                    cc.capture_scene()
                    yield essais
                unreal.RenderingLibrary.export_render_target(monde, cible, str(SORTIE), f"{clip}__{vue}__{k:03d}.png")
        log("images", clip)


etat = {"attente": 0, "travail": None}


def tick(_):
    if etat["attente"] > 0:
        etat["attente"] -= 1
        return
    try:
        etat["attente"] = next(etat["travail"])
        return
    except StopIteration:
        log("fini")
    except Exception:
        log("ERREUR", traceback.format_exc()[-900:])
    unreal.unregister_slate_post_tick_callback(etat["rappel"])
    unreal.SystemLibrary.quit_editor()


unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game"], True)
if "-run=" in unreal.SystemLibrary.get_command_line():
    importe()
    controle()
else:
    etat["travail"] = images()
    etat["rappel"] = unreal.register_slate_post_tick_callback(tick)
