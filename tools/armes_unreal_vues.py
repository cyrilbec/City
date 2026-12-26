"""Images dans Unreal des gestes importés par armes_unreal_essai.py : personnage posé, arme attachée à l'os « objet ».

    UnrealEditor.exe out/essai_unreal/ArmesEssai/ArmesEssai.uproject -windowed -ResX=900 -ResY=600 -unattended -nosplash "-ExecCmds=py tools/armes_unreal_vues.py"

Il faut l'éditeur avec fenêtre : sans « tick », un personnage posé n'est pas redessiné. Le script se ferme seul.
Écrit out/essai_unreal/captures/<arme>__<geste>__<instant>__<vue>.png et mesures.json (main et os « objet » réellement posés)."""
import json
import traceback
from pathlib import Path

import unreal

RACINE = Path(__file__).resolve().parent.parent
ESSAI = RACINE / "out" / "essai_unreal"
SORTIE = ESSAI / "captures"
GESTES = json.loads((RACINE / "data" / "armes" / "gestes.json").read_text(encoding="utf-8"))["armes"]
REF = json.loads((RACINE / "data" / "armes" / "referentiel.json").read_text(encoding="utf-8"))["armes"]
EAL = unreal.EditorAssetLibrary

# arme, geste, instants (fraction de la durée)
PLAN = [("revolver", "visee", (.2,)), ("revolver", "recharger", (.3, .55)), ("revolver", "repos", (.1,)),
        ("fusil_verrou", "visee", (.2,)), ("fusil_verrou", "rearmer", (.2, .45, .7)), ("fusil_verrou", "visee_couche", (.2,)),
        ("fusil_verrou", "visee_genou", (.2,)), ("fusil_verrou", "viser", (.35, 1.0)),
        ("fusil_verrou", "rearmer_en_joue", (.45,)), ("couteau_chasse", "taille_droite", (.15, .45, .7)), ("mitrailleuse", "servir", (.2,))]
VUES = {"profil": ((-300, 30, 105), 0), "trois_quarts": ((-190, 250, 150), 0), "face": ((0, 330, 120), 0)}


def log(*a):
    unreal.log_warning("VUES " + " ".join(str(x) for x in a))


def acteur(cls, lieu=(0, 0, 0), rot=None):
    s = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    return s.spawn_actor_from_class(cls, unreal.Vector(*lieu), rot or unreal.Rotator())


def squelettique(mesh, materiau=None):
    a = acteur(unreal.SkeletalMeshActor)
    c = a.skeletal_mesh_component
    c.set_skeletal_mesh_asset(mesh)
    if materiau:
        for i in range(c.get_num_materials()):
            c.set_material(i, materiau)
    return a, c


def joue(composant, anim, t):
    composant.set_update_animation_in_editor(True)
    composant.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    d = unreal.SingleAnimationPlayData()
    d.set_editor_property("anim_to_play", anim)
    d.set_editor_property("saved_position", t)
    d.set_editor_property("saved_playing", False)
    d.set_editor_property("saved_looping", False)
    composant.set_editor_property("animation_data", d)


def anim_arme(nom, clip):
    for chemin in EAL.list_assets(f"/Game/Armes/{nom}", recursive=True):
        if chemin.split(".")[-1].endswith(clip) and "SK_arme" in chemin:
            o = unreal.load_asset(chemin.split(".")[0])
            if isinstance(o, unreal.AnimSequence):
                return o


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    for f in SORTIE.glob("*.png"):
        f.unlink()
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).new_level("/Game/Essai_vues")
    monde = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    for commande in ("r.TextureStreaming 0", "r.DynamicGlobalIlluminationMethod 0", "r.EyeAdaptationQuality 0"):
        unreal.SystemLibrary.execute_console_command(monde, commande)          # rendu stable d'une image à l'autre
    gris = unreal.load_asset("/Engine/BasicShapes/BasicShapeMaterial")

    sol = acteur(unreal.StaticMeshActor, (0, 0, -1))
    sol.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    sol.set_actor_scale3d(unreal.Vector(8, 8, 1))
    for rot, force in (((-40, -60), 6.0), ((-25, 40), 3.0), ((-20, -150), 2.5)):
        lum = acteur(unreal.DirectionalLight, (0, 0, 300), unreal.Rotator(roll=0, pitch=rot[0], yaw=rot[1]))
        lum.light_component.set_editor_property("intensity", force)
        lum.light_component.set_editor_property("cast_shadows", force > 5)

    mesh_perso = unreal.load_asset(next(c.split(".")[0] for c in EAL.list_assets("/Game/Perso", recursive=False)
                                        if isinstance(unreal.load_asset(c.split(".")[0]), unreal.SkeletalMesh)))
    _, perso = squelettique(mesh_perso, gris)
    yield 600                                   # laisser compiler les matières et charger

    cam = acteur(unreal.SceneCapture2D)
    cc = cam.capture_component2d
    cible = unreal.RenderingLibrary.create_render_target2d(monde, 700, 700, unreal.TextureRenderTargetFormat.RTF_RGBA8)
    cc.set_editor_property("texture_target", cible)
    cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cc.set_editor_property("projection_type", unreal.CameraProjectionMode.ORTHOGRAPHIC)
    cc.set_editor_property("ortho_width", 230.0)
    cc.set_editor_property("capture_every_frame", False)
    cc.set_editor_property("capture_on_movement", False)
    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    cc.set_editor_property("post_process_settings", pp)

    mesures = []
    armes = {}
    for nom, ident, instants in PLAN:
        try:
            g = next(x for x in GESTES[nom] if x["id"] == ident)
            anim = unreal.load_asset(f"/Game/Perso/{nom}/A_{nom}_{ident}")
            if nom not in armes:
                armes[nom] = squelettique(unreal.load_asset(next(c.split(".")[0] for c in EAL.list_assets(f"/Game/Armes/{nom}", recursive=True)
                                                                if isinstance(unreal.load_asset(c.split(".")[0]), unreal.SkeletalMesh))))
            for n, (a_, _) in armes.items():
                a_.set_actor_hidden_in_game(n != nom)
                a_.set_is_temporarily_hidden_in_editor(n != nom)
            arme_a, arme_c = armes[nom]
            arme_c.set_visibility(True)
            for u in instants:
                t = u * anim.get_play_length()
                joue(perso, anim, t)
                yield 20
                os_ = perso.get_socket_transform("objet", unreal.RelativeTransformSpace.RTS_WORLD)
                main_ = perso.get_socket_location("Bip01-R-Hand")
                arme_a.set_actor_location_and_rotation(os_.translation, os_.rotation.rotator(), False, False)
                clip = g.get("animation_objet")
                piece = anim_arme(nom, clip["nom"]) if clip else None
                if piece:
                    joue(arme_c, piece, min(max(t - clip["depart_s"], 0.0), piece.get_play_length()))
                for n, (a_, c_) in armes.items():
                    c_.set_visibility(n == nom)
                avant = arme_a.get_actor_forward_vector()
                haut = arme_a.get_actor_up_vector()
                mesures.append({"arme": nom, "geste": ident, "u": u,
                                "main_cm": [round(v, 1) for v in (main_.x, main_.y, main_.z)],
                                "objet_cm": [round(v, 1) for v in (os_.translation.x, os_.translation.y, os_.translation.z)],
                                "arme_avant": [round(v, 2) for v in (avant.x, avant.y, avant.z)],
                                "arme_haut": [round(v, 2) for v in (haut.x, haut.y, haut.z)],
                                "echelle_os": round(os_.scale3d.x, 2), "piece": bool(piece)})
                yield 20
                for vue, (lieu, _) in VUES.items():
                    if vue == "face" and ident not in ("visee", "servir"):
                        continue
                    centre = unreal.Vector(0, 35, 45 if "couche" in ident else 95)
                    l = unreal.Vector(*lieu)
                    cam.set_actor_location_and_rotation(l, unreal.MathLibrary.find_look_at_rotation(l, centre), False, False)
                    for _ in range(3):
                        cc.capture_scene()
                        yield 4
                    unreal.RenderingLibrary.export_render_target(monde, cible, str(SORTIE), f"{nom}__{ident}__{int(u * 100):02d}__{vue}.png")
                if ident.startswith(("visee", "recharger", "rearmer", "servir")):      # gros plan sur les mains, côté droit
                    centre = main_
                    l = centre + unreal.Vector(-110, 90, 45)
                    cam.set_actor_location_and_rotation(l, unreal.MathLibrary.find_look_at_rotation(l, centre), False, False)
                    cc.set_editor_property("ortho_width", 55.0)
                    for _ in range(3):
                        cc.capture_scene()
                        yield 4
                    unreal.RenderingLibrary.export_render_target(monde, cible, str(SORTIE), f"{nom}__{ident}__{int(u * 100):02d}__mains.png")
                    cc.set_editor_property("ortho_width", 230.0)
            log(nom, ident, "ok")
        except Exception:
            log("ERREUR", nom, ident, traceback.format_exc()[-500:])
    (SORTIE / "mesures.json").write_text(json.dumps(mesures, ensure_ascii=False, indent=1), encoding="utf-8")
    log("fini", len(list(SORTIE.glob("*.png"))), "images")


etat = {"attente": 0, "travail": main()}


def tick(_):
    if etat["attente"] > 0:
        etat["attente"] -= 1
        return
    try:
        etat["attente"] = next(etat["travail"])
    except StopIteration:
        unreal.unregister_slate_post_tick_callback(etat["rappel"])
        unreal.SystemLibrary.quit_editor()
    except Exception:
        log("ERREUR", traceback.format_exc()[-900:])
        unreal.unregister_slate_post_tick_callback(etat["rappel"])
        unreal.SystemLibrary.quit_editor()


etat["rappel"] = unreal.register_slate_post_tick_callback(tick)
