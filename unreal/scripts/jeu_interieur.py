"""Vérification EN JEU de l'intérieur de la cathédrale (jeu dans l'éditeur, comme capture_jeu.py) :
  1. le promeneur part de la place, face au portail central, et marche (add_movement_input) : on note sa position chaque seconde
     (`entre` vaut vrai s'il a franchi le portail et avancé dans la nef) ; capture `interieur_promeneur.png` (caméra de jeu) ;
  2. captures de la nef vers l'autel (cam_entree de Blender), vers l'orgue (cam_orgue) et des vitraux : `interieur_<vue>.png`.
Prendre les verrous (voir docs/UNREAL.md), puis :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_interieur.py"
Variables : VC_INTERIEUR (export), VC_SORTIE (défaut out/vieux_carre/unreal/captures), VC_PREMIER (s avant le jeu, 60), VC_ATTENTE (s avant chaque capture, 30),
VC_VUES (défaut promeneur,entree,orgue,vitraux), VC_ETIQ (suffixe), VC_DECALAGE_X (cm à droite de l axe au départ, 50 ; 0 = dans l axe). Écrit aussi interieur_mesures.json (marche) et quitte l'éditeur.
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
RACINE = PROJET.parent.parent
EXPORT = Path(ENV.get("VC_INTERIEUR") or RACINE / "out" / "vieux_carre" / "unreal_interieur")
SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures")
PREMIER = float(ENV.get("VC_PREMIER") or 60)
ATTENTE = float(ENV.get("VC_ATTENTE") or 30)
ETIQ = ENV.get("VC_ETIQ") or ""
MAN = json.loads((EXPORT / "manifest.json").read_text(encoding="utf-8"))
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SORTIE.mkdir(parents=True, exist_ok=True)
etat = {"phase": "debut", "t": time.time(), "i": 0, "n": 0, "marche": [], "t_marche": 0.0}

# vues : nom -> (lieu cm, pitch, yaw, fov horizontal)
VE = MAN["vues"]
ZSOL = MAN["sol_z_m"]
AXE = MAN["axe_nef_x_cm"]


def fov(v):
    return math.degrees(2 * math.atan(v["capteur_mm"] / 2 / v["focale_mm"]))


VUES = {}
for nom, v in VE.items():
    u = v["unreal"]
    VUES[nom] = (u["lieu_cm"], u["rotation_deg"]["pitch"], u["rotation_deg"]["yaw"], fov(v))
VUES["vitraux"] = ([AXE, 18500.0, 100 * (ZSOL + 1.65)], 8.0, 0.0, 72.0)
ORDRE = [v for v in (ENV.get("VC_VUES") or "promeneur,entree,orgue,vitraux").split(",")]
DECALAGE_X = float(ENV.get("VC_DECALAGE_X") or 50.0)                         # cm à droite de l'axe du portail (0 : exactement dans l'axe, depuis que le poteau n'y est plus)
DEPART = (VUES["entree"][0][0] + DECALAGE_X, VUES["entree"][0][1] + 800.0, 170.0)       # sur la place, 8 m devant le portail ; la caméra d'entrée est devant la porte
YAW_MARCHE = -90.0                                                           # vers -Y d'Unreal = vers +y de Blender (l'autel)
PORTAIL_Y = VUES["entree"][0][1] - 60.0


def log(*a):
    unreal.log_warning("[jeu_interieur] " + " ".join(str(x) for x in a))


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    if not w:
        return None
    p = unreal.GameplayStatics.get_player_pawn(w, 0)
    if p is None:                                               # (le contrôleur garde son pion même si la recherche par joueur échoue)
        pc = unreal.GameplayStatics.get_player_controller(w, 0)
        p = pc.get_controlled_pawn() if pc else None
    return p


def place(loc, pitch, yaw, cacher=True):
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(*loc), unreal.Rotator(0, 0, yaw), False, True)
    p.set_actor_hidden_in_game(cacher)


def suite(phase):
    etat.update(phase=phase, t=time.time())


def tick(dt):
    try:
        tick_interne(dt)
    except Exception:
        import traceback
        etat["n"] += 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if etat["n"] >= 3:
            etat["phase"] = "fin"


def capture(nom):
    w, h = 1600, 900
    n = f"interieur_{nom}{ETIQ}.png"
    f = SHOTS / n
    if f.exists():
        f.unlink()
    unreal.AutomationLibrary.take_high_res_screenshot(w, h, n)
    etat.update(fichier=f, nom=n)
    suite("ecriture")


def tick_interne(dt):
    e, now = etat, time.time()
    ph = e["phase"]
    if ph == "debut":
        for nom in ("entree", "orgue", "vitraux"):
            loc, pitch, yaw, fv = VUES[nom]
            a = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*loc), unreal.Rotator(0, pitch, yaw))
            a.set_actor_label("VCCam_" + nom)
            a.set_editor_property("tags", [unreal.Name("VCCam_" + nom)])
            c = a.get_component_by_class(unreal.CameraComponent)
            c.set_editor_property("field_of_view", fv)
            c.set_editor_property("aspect_ratio", 16 / 9)
            c.set_editor_property("constrain_aspect_ratio", True)
        LES.editor_set_game_view(True)
        log("caméras créées ; attente", PREMIER, "s (shaders)")
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 20:
            place(DEPART, 0, YAW_MARCHE, cacher=False)
            pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
            pc.set_control_rotation(unreal.Rotator(0, -15, YAW_MARCHE))
            log("jeu démarré ; promeneur sur la place :", DEPART)
            suite("chargement")
    elif ph == "chargement":
        if int(now - e["t"]) % 10 == 0 and e.get("dernier") != int(now - e["t"]):
            e["dernier"] = int(now - e["t"])
            l = pion().get_actor_location()
            log("chargement", e["dernier"], "s : pion", pion().get_name(), round(l.x), round(l.y), round(l.z))
        if now - e["t"] > 45:                                   # cases de la place et de la cathédrale chargées
            e["t_marche"] = now
            suite("marche")
    elif ph == "marche":
        p = pion()
        p.add_movement_input(unreal.Vector(0, -1, 0), 1.0, False)
        t = now - e["t_marche"]
        if int(t) > len(e["marche"]):
            l = p.get_actor_location()
            e["marche"].append([round(t, 1), round(l.x, 1), round(l.y, 1), round(l.z, 1)])
        if t > 24:
            l = p.get_actor_location()
            e["fin_marche"] = [round(l.x, 1), round(l.y, 1), round(l.z, 1)]
            log("fin de marche :", e["fin_marche"], "; trace :", e["marche"])
            suite("promeneur")
    elif ph == "promeneur":
        if now - e["t"] > 3:
            if "promeneur" in ORDRE:
                capture("promeneur")
            else:
                suite("vues")
    elif ph == "vues":
        vues = [v for v in ORDRE if v != "promeneur"]
        if e["i"] >= len(vues):
            suite("fin")
            return
        nom = vues[e["i"]]
        loc, pitch, yaw, fv = VUES[nom]
        place(loc, pitch, yaw)
        pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
        cams = unreal.GameplayStatics.get_all_actors_with_tag(monde(), "VCCam_" + nom)
        if cams:
            pc.set_view_target_with_blend(cams[0], 0.0)
        e["vue"] = nom
        e["t"] = now
        suite("calme")
    elif ph == "calme":
        nom = e["vue"]
        loc, pitch, yaw, fv = VUES[nom]
        place(loc, pitch, yaw)
        if now - e["t"] > ATTENTE:
            capture(nom)
    elif ph == "ecriture":
        f = e["fichier"]
        if (f.exists() and f.stat().st_size > 0 and now - e["t"] > 3) or now - e["t"] > 90:
            if f.exists():
                shutil.copyfile(f, SORTIE / e["nom"])
            log("capture", "ok" if f.exists() else "ABSENTE", e["nom"])
            if e["nom"].startswith("interieur_promeneur"):
                suite("vues")
            else:
                e["i"] += 1
                suite("vues")
    elif ph == "fin":
        y0 = DEPART[1]
        fin = e.get("fin_marche")
        mes = {"depart_cm": list(DEPART), "portail_y_cm": PORTAIL_Y, "trace": e["marche"], "fin": fin,
               "entre": bool(fin and fin[1] < PORTAIL_Y - 300.0),
               "z_sol_nef_cm": 100 * ZSOL}
        (SORTIE / "interieur_mesures.json").write_text(json.dumps(mes, indent=1), encoding="utf-8")
        log("mesures :", mes)
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")
        log("terminé")


handle = unreal.register_slate_post_tick_callback(tick)
