"""Essai dans Unreal des gestes de `blender/armes_base.py`, sur la copie isolée du mannequin (jamais sur le jeu).

    # import et contrôle des positions (sans fenêtre)
    UnrealEditor-Cmd.exe out/pilote_carabine/Export/Export.uproject -run=pythonscript -script=tools/armes_base_essai.py -nullrhi -unattended
    # images dans le moteur (éditeur avec fenêtre, se ferme seul)
    UnrealEditor.exe out/pilote_carabine/Export/Export.uproject -windowed -ResX=900 -ResY=600 -unattended -nosplash "-ExecCmds=py tools/armes_base_essai.py"

Écrit out/pilote_carabine/rapport.json et captures/."""
import json
import traceback
from pathlib import Path

import unreal

RACINE = Path(__file__).resolve().parent.parent
DOSSIER = RACINE / "out" / "pilote_carabine"
SORTIE = DOSSIER / "captures"
EAL = unreal.EditorAssetLibrary
APE = unreal.AnimPoseExtensions
ARME = "carabine_levier"
REF = json.loads((RACINE / "data" / "armes" / "referentiel.json").read_text(encoding="utf-8"))["armes"][ARME]
CLIPS = ("visee", "tirer", "recharger", "marche")


def log(*a):
    unreal.log_warning("PILOTE " + " ".join(str(x) for x in a))


def tache(fichier, dossier, nom=None, ui=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path = str(fichier), dossier
    if nom:
        t.destination_name = nom
    t.automated, t.save, t.replace_existing = True, True, True
    if ui:
        t.factory, t.options = unreal.FbxFactory(), ui
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])


def assets(dossier, classe):
    trouves = []
    for c in EAL.list_assets(dossier, recursive=True):
        o = unreal.load_asset(c.split(".")[0])
        if isinstance(o, classe):
            trouves.append(o)
    return trouves


def importe():
    squelette = unreal.load_asset("/Game/Characters/Mannequins/Meshes/SK_Mannequin")
    for clip in CLIPS:
        ui = unreal.FbxImportUI()
        for k, v in (("import_mesh", False), ("import_textures", False), ("import_materials", False), ("import_as_skeletal", False),
                     ("import_animations", True), ("create_physics_asset", False), ("automated_import_should_detect_type", False),
                     ("mesh_type_to_import", unreal.FBXImportType.FBXIT_ANIMATION), ("skeleton", squelette)):
            ui.set_editor_property(k, v)
        ui.anim_sequence_import_data.set_editor_property("convert_scene", True)
        ui.anim_sequence_import_data.set_editor_property("convert_scene_unit", True)
        nom = f"A_{ARME}_{clip}"
        tache(DOSSIER / "unreal" / f"{nom}.fbx", "/Game/Pilote", nom, ui)
    if not assets("/Game/Pilote/Arme", unreal.SkeletalMesh):
        tache(RACINE / REF["fichiers"]["glb"], "/Game/Pilote/Arme")


def controle():
    """Positions des mains et de l'os de l'arme dans Unreal, comparées à celles calculées dans Blender."""
    rapport = {}
    for clip in CLIPS:
        nom = f"A_{ARME}_{clip}"
        anim = unreal.load_asset(f"/Game/Pilote/{nom}")
        attendu = json.loads((DOSSIER / "unreal" / f"{nom}.json").read_text(encoding="utf-8"))
        if not anim:
            rapport[clip] = {"erreur": "non importé"}
            continue
        ecarts, tailles, echelles = [], [], []
        for i, mains in enumerate(attendu["mains"]):
            t = i * 10 / attendu["ips"]
            p = APE.get_anim_pose_at_time(anim, min(t, anim.get_play_length()), unreal.AnimPoseEvaluationOptions())
            par_os = rapport.setdefault("par_os_" + clip, {})
            for os_, m in zip(("hand_r", "hand_l", "ik_hand_gun"), mains):
                u = APE.get_bone_pose(p, os_, unreal.AnimPoseSpaces.WORLD).translation
                ecarts.append(((u.x - 100 * m[0]) ** 2 + (u.y + 100 * m[1]) ** 2 + (u.z - 100 * m[2]) ** 2) ** .5)
                if ecarts[-1] > par_os.get(os_, [0])[0]:
                    par_os[os_] = [round(ecarts[-1], 2), i * 10, [round(u.x, 1), round(u.y, 1), round(u.z, 1)], [round(100 * m[0], 1), round(-100 * m[1], 1), round(100 * m[2], 1)]]
            tete = APE.get_bone_pose(p, "head", unreal.AnimPoseSpaces.WORLD)
            tailles.append(tete.translation.z)
            echelles.append(tete.scale3d.x)
        rapport[clip] = {"duree_s": round(anim.get_play_length(), 2), "duree_attendue_s": round((attendu["images"] - 1) / attendu["ips"], 2),
                         "ecart_max_cm": round(max(ecarts), 2), "echelle_os": round(max(echelles), 2), "tete_cm": [round(min(tailles)), round(max(tailles))]}
        log(clip, rapport[clip])
    (DOSSIER / "rapport.json").write_text(json.dumps(rapport, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------------------------------------------------------------- images (éditeur avec fenêtre)

PLAN = [("visee", [20]), ("tirer", [0, 4, 20, 27, 34]), ("recharger", [14, 40, 41, 70, 135]), ("marche", [0, 12])]
VUES = {"profil": (-300, 40, 120), "trois_quarts": (-190, 250, 160), "gros_plan": (-120, 110, 175)}


def acteur(cls, lieu=(0, 0, 0), rot=None):
    s = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    return s.spawn_actor_from_class(cls, unreal.Vector(*lieu), rot or unreal.Rotator())


def joue(composant, anim, t):
    composant.set_update_animation_in_editor(True)
    composant.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    d = unreal.SingleAnimationPlayData()
    d.set_editor_property("anim_to_play", anim)
    d.set_editor_property("saved_position", t)
    d.set_editor_property("saved_playing", False)
    d.set_editor_property("saved_looping", False)
    composant.set_editor_property("animation_data", d)


def images():
    SORTIE.mkdir(parents=True, exist_ok=True)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).new_level("/Game/Pilote/Vues")
    monde = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    for commande in ("r.TextureStreaming 0", "r.DynamicGlobalIlluminationMethod 0", "r.EyeAdaptationQuality 0"):
        unreal.SystemLibrary.execute_console_command(monde, commande)
    sol = acteur(unreal.StaticMeshActor, (0, 0, -1))
    sol.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    sol.set_actor_scale3d(unreal.Vector(8, 8, 1))
    for (tangage, lacet), force in (((-40, -60), 6.0), ((-25, 40), 3.0), ((-20, -150), 2.5)):
        lum = acteur(unreal.DirectionalLight, (0, 0, 300), unreal.Rotator(roll=0, pitch=tangage, yaw=lacet))
        lum.light_component.set_editor_property("intensity", force)
        lum.light_component.set_editor_property("cast_shadows", force > 5)
    perso = acteur(unreal.SkeletalMeshActor)
    pc = perso.skeletal_mesh_component
    pc.set_skeletal_mesh_asset(unreal.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"))
    arme = acteur(unreal.SkeletalMeshActor)
    ac = arme.skeletal_mesh_component
    ac.set_skeletal_mesh_asset(assets("/Game/Pilote/Arme", unreal.SkeletalMesh)[0])
    pieces = {a.get_name(): a for a in assets("/Game/Pilote/Arme", unreal.AnimSequence)}
    yield 900                                                   # compilation des matières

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
        anim = unreal.load_asset(f"/Game/Pilote/{nom}")
        info = json.loads((DOSSIER / "unreal" / f"{nom}.json").read_text(encoding="utf-8"))
        for k in instants:
            joue(pc, anim, k / info["ips"])
            yield 20
            os_ = pc.get_socket_transform("ik_hand_gun", unreal.RelativeTransformSpace.RTS_WORLD)
            arme.set_actor_location_and_rotation(os_.translation, os_.rotation.rotator(), False, False)
            for a in info.get("animations_arme", []):
                piece = next((p for n, p in pieces.items() if n.endswith(a["nom"])), None)
                if piece and k >= a["image"]:
                    joue(ac, piece, min((k - a["image"]) / info["ips"], piece.get_play_length()))
            yield 20
            for vue, lieu in VUES.items():
                l = unreal.Vector(*lieu)
                centre = unreal.Vector(0, 30, 130) if vue == "gros_plan" else unreal.Vector(0, 30, 95)
                cc.set_editor_property("ortho_width", 110.0 if vue == "gros_plan" else 220.0)
                cam.set_actor_location_and_rotation(l, unreal.MathLibrary.find_look_at_rotation(l, centre), False, False)
                for _ in range(3):
                    cc.capture_scene()
                    yield 4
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
