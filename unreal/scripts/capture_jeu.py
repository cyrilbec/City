"""Captures de jour EN JEU (PIE) : comme jeu_oiseaux.py, pour les vues de cameras.json.
Pourquoi : dans la vue de l'éditeur (capture.py), les houppiers des chênes et de tree_small de la place Jackson restent absents, même après des minutes ;
en jeu (diffusion des cases par le monde partitionné autour du promeneur) ils sont là. Les images pour la planche viennent donc d'ici (jour) ; la nuit reste
sur capture.py (lampes et état de nuit posés dans le monde de l'éditeur).
Prendre les verrous (voir docs/UNREAL.md), puis :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/capture_jeu.py"
Variables : VC_EXPORT, VC_SORTIE (défaut <export>/captures), VC_VUES (défaut square,rue,angle,aerien), VC_PREMIER (s avant le jeu, défaut 60),
VC_ATTENTE (s avant chaque capture, défaut 25), VC_ETIQ (suffixe, défaut « jeu »), VC_CAM="x,y,z,pitch,yaw,fov" (vue `libre`, cm Unreal). Écrit <sortie>/ue_<vue>_<étiquette>.png puis quitte l'éditeur.
Le réglage du jour est celui du niveau (étape `lumiere`). Les caméras sont des acteurs temporaires (jamais enregistrés).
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
SORTIE = Path(ENV.get("VC_SORTIE") or EXPORT / "captures")
PREMIER = float(ENV.get("VC_PREMIER") or 60)
ATTENTE = float(ENV.get("VC_ATTENTE") or 25)
ETIQ = ENV.get("VC_ETIQ") or "jeu"
CAMS = json.loads((EXPORT / "cameras.json").read_text(encoding="utf-8"))
if ENV.get("VC_CAM"):                                  # vue « libre » : VC_CAM="x,y,z,pitch,yaw,fov" (cm Unreal, degrés), image 1600x900
    _x, _y, _z, _p, _w, _f = (float(v) for v in ENV["VC_CAM"].split(","))
    CAMS["libre"] = {"unreal": {"lieu_cm": [_x, _y, _z], "rotation_deg": {"pitch": _p, "yaw": _w, "roll": 0.0}}, "fov_horizontal_deg": _f, "resolution": [1600, 900]}
VUES = [v for v in (ENV.get("VC_VUES") or "square,rue,angle,aerien").split(",") if v in CAMS]
SORTIE.mkdir(parents=True, exist_ok=True)
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
etat = {"phase": "debut", "t": time.time(), "i": 0, "n": 0}


def log(*a):
    unreal.log_warning("[capture_jeu] " + " ".join(str(x) for x in a))


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def vers(vue):
    """Le promeneur (qui charge les cases autour de lui) à la place de la caméra, invisible ; la vue est celle de la caméra temporaire."""
    u = CAMS[vue]["unreal"]
    x, y, z = u["lieu_cm"]
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(0, 0, u["rotation_deg"]["yaw"]), False, True)
    p.set_actor_hidden_in_game(True)
    pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
    cams = unreal.GameplayStatics.get_all_actors_with_tag(monde(), "VCCam_" + vue)
    if cams:
        pc.set_view_target_with_blend(cams[0], 0.0)


def tick(dt):
    try:
        tick_interne()
    except Exception:
        import traceback
        etat["n"] += 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if etat["n"] >= 3:
            etat["phase"] = "fin"


def suite(phase):
    etat.update(phase=phase, t=time.time())


def tick_interne():
    e, now = etat, time.time()
    ph = e["phase"]
    if ph == "debut":
        for vue in VUES:
            u = CAMS[vue]["unreal"]
            a = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*u["lieu_cm"]), unreal.Rotator(0, u["rotation_deg"]["pitch"], u["rotation_deg"]["yaw"]))
            a.set_actor_label("VCCam_" + vue)
            a.set_editor_property("tags", [unreal.Name("VCCam_" + vue)])
            c = a.get_component_by_class(unreal.CameraComponent)
            c.set_editor_property("field_of_view", CAMS[vue]["fov_horizontal_deg"])
            c.set_editor_property("aspect_ratio", CAMS[vue]["resolution"][0] / CAMS[vue]["resolution"][1])
            c.set_editor_property("constrain_aspect_ratio", True)
        LES.editor_set_game_view(True)
        log("caméras :", VUES, "; attente", PREMIER, "s")
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 20:
            log("jeu démarré")
            vers(VUES[0])
            e["delai"] = ATTENTE * 2
            suite("calme")
    elif ph == "calme":
        vers(VUES[e["i"]])
        if now - e["t"] > e["delai"]:
            vue = VUES[e["i"]]
            w, h = CAMS[vue]["resolution"]
            nom = f"ue_{vue}_{ETIQ}.png"
            f = SHOTS / nom
            if f.exists():
                f.unlink()
            unreal.AutomationLibrary.take_high_res_screenshot(w, h, nom)
            e.update(fichier=f, nom=nom)
            suite("ecriture")
    elif ph == "ecriture":
        f = e["fichier"]
        if (f.exists() and f.stat().st_size > 0 and now - e["t"] > 3) or now - e["t"] > 90:
            if f.exists():
                shutil.copyfile(f, SORTIE / e["nom"])
            log("capture", "ok" if f.exists() else "ABSENTE", e["nom"])
            e["i"] += 1
            e["delai"] = ATTENTE
            suite("calme" if e["i"] < len(VUES) else "fin")
    elif ph == "fin":
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")
        log("terminé")


handle = unreal.register_slate_post_tick_callback(tick)
