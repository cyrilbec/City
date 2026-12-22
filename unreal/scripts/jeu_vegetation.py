"""Jeu dans l'éditeur (PIE) : captures de la végétation au vent, par paires d'images (voir docs/UNREAL.md, « Vent dans la végétation »).

Prendre les verrous (projet, carte graphique : voir docs/UNREAL.md), puis :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_vegetation.py"
    (sous Git Bash : MSYS_NO_PATHCONV=1 ; l'éditeur doit rester au premier plan)
Variables : VC_EXPORT, VC_SORTIE (défaut <export>/captures/vent), VC_PREMIER (s avant le jeu, défaut 45), VC_ATTENTE (s de chargement avant chaque sujet, défaut 8),
VC_PRISES (liste de prises, voir PRISES), VC_VENT="force,direction" (écrit dans MPC_Vent, défaut « 1,135 »), VC_PAIRE (s entre les deux images, défaut 0,7), VC_PREFIXE (défaut « veg »).
Principe : pour chaque prise, la copie du module la plus proche d'un point donné est lue dans instances.bin ; la caméra temporaire est placée en décalage MONDE (cm) de son origine ;
le promeneur, invisible, est posé au même endroit pour que le monde partitionné charge les cases. Deux images : t et t + VC_PAIRE.
Écrit <sortie>/<préfixe>_<prise>_a.png et _b.png, et <préfixe>_journal.txt.
"""
import json
import math
import os
import shutil
import struct
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
EXPORT = Path(ENV.get("VC_EXPORT") or PROJET.parent.parent / "out" / "vieux_carre" / "unreal")
SORTIE = Path(ENV.get("VC_SORTIE") or EXPORT / "captures" / "vent")
PREMIER = float(ENV.get("VC_PREMIER") or 45)
ATTENTE = float(ENV.get("VC_ATTENTE") or 8)
PAIRE = float(ENV.get("VC_PAIRE") or 0.7)
PREFIXE = ENV.get("VC_PREFIXE") or "veg"
VENT = [float(v) for v in (ENV.get("VC_VENT") or "1,135").split(",")]
SORTIE.mkdir(parents=True, exist_ok=True)
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

# prise : (module, point voisin en mètres Blender, décalage de la caméra, décalage du point visé, champ horizontal en degrés) ; décalages (x, y, z) en cm du monde d'Unreal
# par rapport à l'origine (au sol) de la copie
PRISES = {
    "chene": ("tree0", (-34.0, -344.2), (1500, 1500, 500), (0, 0, 850), 50),
    "chene_cime": ("tree0", (-34.0, -344.2), (900, 900, 900), (0, 0, 1050), 55),
    "palmier": ("palm0", (-25.4, -340.7), (1200, 1200, 450), (0, 0, 800), 50),
    "bananier": ("banana0", (-11.5, -311.1), (480, 480, 150), (0, 0, 200), 55),
    "fougere": ("railpot0", (-52.2, -290.7), (200, 200, 20), (0, 0, 20), 60),
    "lierre": ("lierre_mur0", (-171.4, -224.8), (500, 500, 250), (0, 0, 250), 55),
    "herbe": ("grass0", (-37.6, -289.9), (60, 60, 30), (0, 0, 5), 70),
    "oak": ("oak", (-30.0, -307.0), (1400, 1400, 300), (0, 0, 500), 55),                             # chêne de Jackson Square (Poly Haven)
    "palme": ("palm0", (-25.4, -340.7), (-800, 800, 450), (0, 0, 420), 50),
    "touffe": ("palmclump0", (-3.4, -292.75), (750, 750, 350), (0, 0, 300), 60),
    "banane2": ("banana0", (-11.5, -311.1), (-420, -420, 320), (0, 0, 220), 60),
    "panier": ("basket0", (-52.0, -290.0), (0, -300, -60), (0, 0, -90), 55),                          # fougère suspendue (origine : le crochet)
    "haie": ("hedge", (-9.0, -294.4), (180, 180, 120), (0, 0, 40), 60),
    "rue": ("tree1", (-78.0, -274.3), (1400, -1400, 300), (0, 0, 600), 70),
    "pendu_n": ("pendu:7:8", (63.0, -230.8), (0, -330, -50), (0, 0, -70), 40),                       # enseignes : quatre côtés (le repère des copies est tourné de 0 à 90 degrés)
    "pendu_s": ("pendu:7:8", (63.0, -230.8), (0, 330, -50), (0, 0, -70), 40),
    "pendu_e": ("pendu:7:8", (63.0, -230.8), (330, 0, -50), (0, 0, -70), 40),
    "pendu_o": ("pendu:7:8", (63.0, -230.8), (-330, 0, -50), (0, 0, -70), 40),
}
ORDRE = [p for p in (ENV.get("VC_PRISES") or "chene,chene_cime,palmier,bananier,fougere,lierre,herbe,rue").split(",") if p]
etat = {"phase": "debut", "t": time.time(), "i": 0, "n": 0}


def log(*a):
    ligne = "[jeu_vegetation] " + " ".join(str(x) for x in a)
    unreal.log_warning(ligne)
    with open(SORTIE / f"{PREFIXE}_journal.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + ligne + "\n")


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def instances(nom):
    """Copies d'un module : [(x, y, z) en mètres Blender, rot_z, (sx, sy, sz)] lues dans instances.bin."""
    with open(EXPORT / "instances.bin", "rb") as f:
        f.read(8)
        (n,) = struct.unpack("<I", f.read(4))
        tete = json.loads(f.read(n).decode("utf-8"))
        d0 = f.tell()
        for m in tete["modules"]:
            if m["nom"] == nom:
                f.seek(d0 + m["decalage_octets"])
                a = struct.unpack("<%df" % (16 * m["nombre"]), f.read(64 * m["nombre"]))
                return [a[16 * i:16 * i + 16] for i in range(m["nombre"])]
    return []


def repere(prise):
    """Origine (cm Unreal) de la copie la plus proche du point de la prise."""
    mod, (bx, by), cam, vis, fov = PRISES[prise]
    a = min(instances(mod), key=lambda r: (r[0] - bx) ** 2 + (r[1] - by) ** 2)
    return unreal.Vector(100.0 * a[0], -100.0 * a[1], 100.0 * a[2])


def place(prise):
    e = etat
    mod, _pt, cam, vis, fov = PRISES[prise]
    o = repere(prise)
    pc, pv = o + unreal.Vector(*cam), o + unreal.Vector(*vis)
    rot = unreal.MathLibrary.find_look_at_rotation(pc, pv)
    e["camera"].set_actor_location_and_rotation(pc, rot, False, True)
    e["camera"].get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view", float(fov))
    p = pion()
    if p:
        p.set_actor_location_and_rotation(unreal.Vector(o.x, o.y, o.z + 150.0), unreal.Rotator(0, 0, 0), False, True)
        p.set_actor_hidden_in_game(True)
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_view_target_with_blend(e["camera"], 0.0)


def capture(nom):
    f = SHOTS / nom
    if f.exists():
        f.unlink()
    unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, nom)
    return f


def copie(f):
    if f.exists() and f.stat().st_size > 0:
        shutil.copyfile(f, SORTIE / f.name)
        return True
    return False


def regle_vent():
    try:
        coll = unreal.load_asset("/Game/Ville/Materiaux/MPC_Vent")
        unreal.MaterialLibrary.set_scalar_parameter_value(monde(), coll, "Force", VENT[0])
        unreal.MaterialLibrary.set_scalar_parameter_value(monde(), coll, "Direction", VENT[1])
        log("vent : force", VENT[0], "direction", VENT[1], "degrés")
    except Exception as ex:
        log("vent non réglé :", str(ex)[:100])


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
        a = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
        a.set_actor_label("VCCam_veg")
        a.set_editor_property("tags", [unreal.Name("VCCam_veg")])
        c = a.get_component_by_class(unreal.CameraComponent)
        c.set_editor_property("aspect_ratio", 16.0 / 9.0)
        c.set_editor_property("constrain_aspect_ratio", True)
        e["camera"] = a
        LES.editor_set_game_view(True)
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 15:
            regle_vent()
            cams = unreal.GameplayStatics.get_all_actors_with_tag(monde(), "VCCam_veg")
            if cams:
                e["camera"] = cams[0]
            e["prise"] = ORDRE[0]
            suite("prise")
    elif ph == "prise":
        place(e["prise"])
        if now - e["t"] > ATTENTE + (14 if e["i"] == 0 else 0):
            e["f_a"] = capture(f"{PREFIXE}_{e['prise']}_a.png")
            suite("deux")
    elif ph == "deux":
        place(e["prise"])
        if now - e["t"] > PAIRE:
            e["f_b"] = capture(f"{PREFIXE}_{e['prise']}_b.png")
            log("paire", e["prise"], "à t_jeu", round(unreal.GameplayStatics.get_time_seconds(monde()), 2))
            suite("ecr")
    elif ph == "ecr":
        place(e["prise"])
        ok = all(e[k].exists() and e[k].stat().st_size > 0 for k in ("f_a", "f_b")) and now - e["t"] > 3
        if ok or now - e["t"] > 40:
            for k in ("f_a", "f_b"):
                log("capture", e[k].name, "ok" if copie(e[k]) else "ABSENTE")
            e["i"] += 1
            if e["i"] >= len(ORDRE):
                suite("fin")
            else:
                e["prise"] = ORDRE[e["i"]]
                suite("prise")
    elif ph == "fin":
        unreal.unregister_slate_post_tick_callback(handle)
        log("terminé")
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(tick)
