"""Jeu dans l'éditeur (PIE) : relief Nanite (briques, pavés) et sol humide, vus de près (voir docs/UNREAL.md, « Relief et sol humide »).

Prendre les verrous (projet, carte graphique : voir docs/UNREAL.md), puis :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_sol.py"
    (sous Git Bash : MSYS_NO_PATHCONV=1 ; l'éditeur doit rester au premier plan)
Variables : VC_EXPORT, VC_SORTIE (défaut <export>/captures/sol), VC_PREMIER (s de shaders avant le jeu, défaut 60), VC_ATTENTE (s de calme avant chaque capture, défaut 12),
VC_VUES : « nom=cam:tangage:avance_cm:lateral_cm:hauteur_cm:humide:virage:champ ; ... » où `cam` est une caméra de cameras.json (lieu et lacet), `tangage` en degrés (négatif : vers
le bas), `avance_cm` un déplacement vers l'avant, `lateral_cm` vers la droite, `hauteur_cm` la hauteur de l'oeil, `humide` la valeur de MPC_Ville.Humide (0 à 1), `virage` un lacet ajouté
(degrés), `champ` le champ horizontal (degrés). Une caméra temporaire est utilisée (le promeneur, invisible, est posé au même endroit pour que le monde partitionné charge les cases).
VC_PREFIXE (défaut « sol »).
Écrit <sortie>/<préfixe>_<nom>.png et <préfixe>_journal.txt, puis quitte l'éditeur.
"""
import json
import math
import os
import shutil
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
EXPORT = Path(ENV.get("VC_EXPORT") or PROJET.parent.parent / "out" / "vieux_carre" / "unreal")
SORTIE = Path(ENV.get("VC_SORTIE") or EXPORT / "captures" / "sol")
PREMIER = float(ENV.get("VC_PREMIER") or 60)
ATTENTE = float(ENV.get("VC_ATTENTE") or 12)
PREFIXE = ENV.get("VC_PREFIXE") or "sol"
CAMS = json.loads((EXPORT / "cameras.json").read_text(encoding="utf-8"))
SORTIE.mkdir(parents=True, exist_ok=True)
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
DEFAUT = ("brique=rue:-3:2500:350:150:0:90:32;brique_humide=rue:-3:2500:350:150:1:90:32;rue_sol=rue:-30:2500:0:170:0:0:70;rue_flaques=rue:-30:2500:0:170:1:0:70;"
          "paves=photo:-38:0:0:170:0:0:50;paves_humides=photo:-38:0:0:170:1:0:50")
VUES = []
for v in (ENV.get("VC_VUES") or DEFAUT).split(";"):
    if v.strip():
        nom, reste = v.split("=")
        cam, tang, avance, lat, haut, hum, virage, champ = reste.split(":")
        VUES.append((nom.strip(), cam.strip(), float(tang), float(avance), float(lat), float(haut), float(hum), float(virage), float(champ)))


def log(*a):
    ligne = "[jeu_sol] " + " ".join(str(x) for x in a)
    unreal.log_warning(ligne)
    with open(SORTIE / f"{PREFIXE}_journal.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + ligne + "\n")


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def place(vue):
    nom, cam, tang, avance, lat, haut, _hum, virage, champ = vue
    c = CAMS[cam]["unreal"]
    x, y, _z = c["lieu_cm"]
    yaw = c["rotation_deg"]["yaw"]
    r = math.radians(yaw)
    x += avance * math.cos(r) - lat * math.sin(r)
    y += avance * math.sin(r) + lat * math.cos(r)
    yaw += virage
    p = pion()
    if p is not None:
        p.set_actor_location_and_rotation(unreal.Vector(x, y, haut), unreal.Rotator(0, 0, yaw), False, True)
        p.set_actor_hidden_in_game(True)
    cam_a = etat["camera"]
    cam_a.set_actor_location_and_rotation(unreal.Vector(x, y, haut), unreal.Rotator(0, tang, yaw), False, True)
    cam_a.get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view", champ)
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_view_target_with_blend(cam_a, 0.0)


def humide(v):
    coll = unreal.load_asset("/Game/Ville/Materiaux/MPC_Ville")
    unreal.MaterialLibrary.set_scalar_parameter_value(monde(), coll, "Humide", float(v))


def scenario():
    yield 1.0
    a = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(unreal.CameraActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    a.set_actor_label("VCCam_sol")
    a.set_editor_property("tags", [unreal.Name("VCCam_sol")])
    c = a.get_component_by_class(unreal.CameraComponent)
    c.set_editor_property("aspect_ratio", 16.0 / 9.0)
    c.set_editor_property("constrain_aspect_ratio", True)
    LES.editor_set_game_view(True)
    log("attente des shaders", PREMIER, "s")
    yield PREMIER
    LES.editor_request_begin_play()
    yield 20.0
    while monde() is None or pion() is None:
        yield 2.0
    etat["camera"] = unreal.GameplayStatics.get_all_actors_with_tag(monde(), "VCCam_sol")[0]
    for vue in VUES:
        nom = vue[0]
        humide(vue[6])
        place(vue)
        log("vue", nom, vue[1:])
        t0 = time.time()
        while time.time() - t0 < ATTENTE:
            place(vue)
            yield 0.2
        fichier = f"{PREFIXE}_{nom}.png"
        f = SHOTS / fichier
        if f.exists():
            f.unlink()
        unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, fichier)
        t0 = time.time()
        while time.time() - t0 < 60 and not (f.exists() and f.stat().st_size > 0 and time.time() - t0 > 3):
            place(vue)
            yield 0.5
        if f.exists():
            shutil.copyfile(f, SORTIE / fichier)
        log("capture", fichier, "ok" if f.exists() else "ABSENTE")
    log("terminé")
    LES.editor_request_end_play()
    unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


etat = {"gen": scenario(), "reveil": 0.0, "camera": None}


def tick(dt):
    if time.time() < etat["reveil"] or etat.get("fini"):
        return
    try:
        etat["reveil"] = time.time() + next(etat["gen"])
    except StopIteration:
        etat["fini"] = True
        unreal.unregister_slate_post_tick_callback(handle)
    except Exception:
        import traceback
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        etat["fini"] = True
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(tick)
