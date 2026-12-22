"""Jeu dans l'éditeur (PIE) : un musicien vu de près, sous plusieurs angles, avec ses animations (l'éditeur seul montre les passants noirs, bras écartés, l'instrument à côté).

Deux verrous, éditeur au premier plan, Git Bash avec MSYS_NO_PATHCONV=1 :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_musicien.py"
Variables : VC_STYLE (styles de foule_temoins.json séparés par des virgules : fanfare, fanfare_trompette... solo6_trompette... ; défaut : tous), VC_PREMIER (s de shaders, 45),
VC_VUES (noms, voir VUES ; défaut : face, gauche, droite, et pour la fanfare entière groupe, groupe_g, groupe_d). Un chiffre à la fin (mains1, mains2...) : la même vue, prise plus tard.
Écrit out/vieux_carre/unreal/captures/musicien/<style>_<vue>.png et journal.txt, puis quitte l'éditeur.
"""
import json
import math
import os
import shutil
import time
import traceback
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
EXPORT = Path(ENV.get("VC_EXPORT") or PROJET.parent.parent / "out" / "vieux_carre" / "unreal")
SORTIE = EXPORT / "captures" / "musicien"
SORTIE.mkdir(parents=True, exist_ok=True)
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
PREMIER = float(ENV.get("VC_PREMIER") or 45)
# vue : (angle depuis l'avant du musicien, degrés, + vers sa gauche ; distance, hauteur de la caméra, hauteur visée, cm ; champ horizontal)
VUES = {"face": (0, 260, 160, 135, 75), "gauche": (50, 250, 160, 135, 75), "droite": (-50, 250, 160, 135, 75), "mains": (-20, 130, 150, 130, 60), "dos": (180, 300, 170, 135, 75),
        "loin": (25, 700, 190, 130, 50), "groupe": (0, 620, 165, 150, 70), "groupe_g": (38, 640, 175, 140, 65), "groupe_d": (-38, 640, 175, 140, 65), "cathedrale": (-8, 1000, 170, 330, 75)}
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
TEMOINS = {t["style"]: t for t in json.loads((EXPORT / "foule_temoins.json").read_text(encoding="utf-8")) if t["cas"] in ("musicien", "groupe") and "style" in t}
ORDRE = [(s, v) for s in (ENV.get("VC_STYLE") or ",".join(TEMOINS)).split(",") if s
         for v in (ENV.get("VC_VUES") or ("face,gauche,droite" if TEMOINS[s]["cas"] == "musicien" else "groupe,groupe_g,groupe_d,cathedrale")).split(",") if v]
e = {"phase": "debut", "t": time.time(), "i": 0, "n": 0}


def log(*a):
    unreal.log_warning("[jeu_musicien] " + " ".join(str(x) for x in a))
    with open(SORTIE / "journal.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a) + "\n")


def cherche(T):
    """Position et lacet réels du musicien : le contrôle des trajets (M4) a pu l'écarter de sa place de foule_temoins.json. On le reconnaît à son instrument."""
    o, cap = unreal.Vector(100 * T["x"], -100 * T["y"], 100 * T["z"]), -T["cap"]
    if "objet" not in T:
        return o, cap, None
    noms = {f"SM_{T['objet']}"}
    pres = []
    for a in unreal.GameplayStatics.get_all_actors_of_class(e["w"], unreal.StaticMeshActor):
        sm = a.static_mesh_component.static_mesh
        par = a.get_attach_parent_actor()
        if sm and par and sm.get_name() in noms:
            pres.append(((par.get_actor_location() - o).length(), par))
    if pres:
        d, par = min(pres, key=lambda p: p[0])
        if d < 1500:
            m = next(c for c in par.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name() == "Mesh")
            r, l = m.get_right_vector(), m.get_world_location()
            return l, math.degrees(math.atan2(r.y, r.x)), d
    return o, cap, None


def place(sv):
    style, vue = sv
    T = TEMOINS[style]
    O, CAP, ecart = cherche(T)                    # CAP : lacet Unreal du regard
    e["ecart"] = ecart
    ang, d, h, vise, fov = VUES[vue.rstrip("0123456789")]
    a = math.radians(CAP - ang)                   # y d'Unreal est retourné : la gauche du musicien est du côté des lacets décroissants
    pc = unreal.Vector(O.x + d * math.cos(a), O.y + d * math.sin(a), O.z + h)
    rot = unreal.MathLibrary.find_look_at_rotation(pc, unreal.Vector(O.x, O.y, O.z + vise))
    e["cam"].set_actor_location_and_rotation(pc, rot, False, True)
    e["cam"].get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view", float(fov))
    p = unreal.GameplayStatics.get_player_pawn(e["w"], 0)
    a = math.radians(CAP)
    p.set_actor_location_and_rotation(unreal.Vector(O.x + 900 * math.cos(a), O.y + 900 * math.sin(a), O.z + 150), unreal.Rotator(0, 0, 0), False, True)
    p.set_actor_hidden_in_game(True)
    unreal.GameplayStatics.get_player_controller(e["w"], 0).set_view_target_with_blend(e["cam"], 0.0)


def loin(i):
    """La vue i est-elle à plus de 60 m de la précédente ? Il faut alors laisser le temps de charger les cases."""
    a, b = TEMOINS[ORDRE[i][0]], TEMOINS[ORDRE[i - 1][0]]
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"]) > 60


def suite(ph):
    e.update(phase=ph, t=time.time())


def pas():
    dt, ph = time.time() - e["t"], e["phase"]
    if ph == "debut":
        a = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(unreal.CameraActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
        a.set_editor_property("tags", [unreal.Name("VCCam_mus")])
        a.set_editor_property("is_spatially_loaded", False)               # sinon la caméra est déchargée loin de l'origine
        LES.editor_set_game_view(True)
        suite("shaders")
    elif ph == "shaders" and dt > PREMIER:
        LES.editor_request_begin_play()
        suite("jeu")
    elif ph == "jeu" and dt > 12:
        e["w"] = UES.get_game_world()
        if e["w"] is not None and unreal.GameplayStatics.get_player_pawn(e["w"], 0) is not None:
            e["cam"] = unreal.GameplayStatics.get_all_actors_with_tag(e["w"], "VCCam_mus")[0]
            suite("vue")
    elif ph == "vue":
        place(ORDRE[e["i"]])
        if e["ecart"] is None and "objet" in TEMOINS[ORDRE[e["i"]][0]] and dt < 90:
            e["vu"] = time.time()                                          # musicien pas encore chargé
        elif dt > (22 if e["i"] == 0 else 12 if loin(e["i"]) else 2.5) and time.time() - e.get("vu", 0) > 15:       # nouveau lieu : le temps de charger les cases
            e["f"] = SHOTS / "{}_{}.png".format(*ORDRE[e["i"]])
            e["f"].unlink(missing_ok=True)
            unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, e["f"].name)
            suite("ecrit")
    elif ph == "ecrit":
        place(ORDRE[e["i"]])
        ok = e["f"].exists() and e["f"].stat().st_size > 0 and dt > 2
        if ok or dt > 30:
            if ok:
                shutil.copyfile(e["f"], SORTIE / e["f"].name)
            log("capture", e["f"].name, "ok" if ok else "ABSENTE", "; musicien à", "?" if e["ecart"] is None else round(e["ecart"]), "cm de son témoin")
            e["i"] += 1
            suite("vue" if e["i"] < len(ORDRE) else "fin")
    elif ph == "fin":
        unreal.unregister_slate_post_tick_callback(poignee)
        log("terminé")
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


def tick(_dt):
    try:
        pas()
    except Exception:
        e["n"] += 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if e["n"] >= 3:
            suite("fin")


poignee = unreal.register_slate_post_tick_callback(tick)
