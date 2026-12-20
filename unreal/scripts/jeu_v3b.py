"""Captures en jeu de V3b (lanternes au vent, flaques de nuit, sol mouille, caniveaux) : jeu dans l'editeur, vues libres, regimes jour / humide / nuit / nuit humide (voir docs/UNREAL.md).
Prendre les verrous (verrou_ue puis verrou, voir docs/UNREAL.md), puis (sous Git Bash : MSYS_NO_PATHCONV=1 ; l'editeur doit rester au premier plan) :
    VC_EXPORT=E:/Cities/CityGame/out/vieux_carre/unreal VC_VUES_JSON=E:/Cities/CityGame/unreal/scripts/jeu_v3b_vues.json VC_ETIQ=apres
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900 -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_v3b.py"
VC_VUES_JSON : liste de [nom, pos_m, cible_m, fov, regime, repetitions, (pion_m)] (repere Blender, metres) ; regimes : jour, humide (MPC_Ville.Humide = 1), nuit (bascule de nuit de ciel.py),
nuithumide, dans l'ordre du fichier (la bascule de nuit se fait une fois, on ne revient pas au jour). `pion_m` : position du promeneur invisible (defaut : la camera) ; le poser hors
de la chaussee, sinon la circulation s'arrete devant la camera. Prises repetees (n > 1) : n images espacees de quelques secondes, suffixes a, b, c (lanternes : comparer deux instants).
Variables : VC_SORTIE (defaut <export>/captures/v3b), VC_ETIQ (prefixe de fichier), VC_PREMIER (s de shaders avant le jeu, 60), VC_ATTENTE (s avant la premiere capture d'un regime, 25).
Ecrit <sortie>/<etiq>_<nom>[suffixe].png puis quitte l'editeur."""
import json
import math
import os
import shutil
import sys
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "v3b")
PREMIER = float(ENV.get("VC_PREMIER") or 60)
ATTENTE = float(ENV.get("VC_ATTENTE") or 25)
ETIQ = ENV.get("VC_ETIQ") or "v"
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SORTIE.mkdir(parents=True, exist_ok=True)
etat = {"phase": "debut", "t": time.time(), "i": 0, "r": 0, "n": 0, "regime": None}


def vers(pos_b, cible_b):
    dx, dy, dz = (cible_b[0] - pos_b[0]), -(cible_b[1] - pos_b[1]), (cible_b[2] - pos_b[2])
    return ([100 * pos_b[0], -100 * pos_b[1], 100 * pos_b[2]], math.degrees(math.atan2(dz, math.hypot(dx, dy))), math.degrees(math.atan2(dy, dx)))


VUES = {}
ORDRE = []
for ligne in json.loads(Path(ENV["VC_VUES_JSON"]).read_text(encoding="utf-8")):
    nom, pos, cible, fv, regime, rep = ligne[:6]
    l, p, y = vers(pos, cible)
    pion_m = ligne[6] if len(ligne) > 6 else pos                  # position du promeneur (invisible) : hors de la chaussee pour ne pas arreter la circulation devant la camera
    VUES[nom] = (l, p, y, fv, regime, int(rep), [100 * pion_m[0], -100 * pion_m[1], 100 * pion_m[2]])
    ORDRE.append(nom)
DEPART = (VUES[ORDRE[0]][6][0], VUES[ORDRE[0]][6][1], 170.0)


def log(*a):
    unreal.log_warning("[jeu_v3b] " + " ".join(str(x) for x in a))


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    if not w:
        return None
    p = unreal.GameplayStatics.get_player_pawn(w, 0)
    if p is None:
        pc = unreal.GameplayStatics.get_player_controller(w, 0)
        p = pc.get_controlled_pawn() if pc else None
    return p


def place(loc, yaw):
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(*loc), unreal.Rotator(0, 0, yaw), False, True)
    p.set_actor_hidden_in_game(True)


def suite(phase):
    etat.update(phase=phase, t=time.time())


def regle_regime(regime):
    """jour : sec ; humide : MPC_Ville.Humide = 1 ; nuit : bascule de nuit, Humide 0 ; nuithumide : nuit et Humide = 1."""
    w = monde()
    mpc = unreal.load_asset("/Game/Ville/Materiaux/MPC_Ville")
    if regime in ("nuit", "nuithumide") and etat["regime"] not in ("nuit", "nuithumide"):
        import ciel
        ciel.bascule(True, w)
    unreal.MaterialLibrary.set_scalar_parameter_value(w, mpc, "Humide", 1.0 if regime in ("humide", "nuithumide") else 0.0)
    etat["regime"] = regime
    log("regime", regime)


def capture(nom, suffixe):
    n = f"{ETIQ}_{nom}{suffixe}.png"
    f = SHOTS / n
    if f.exists():
        f.unlink()
    unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, n)
    etat.update(fichier=f, nom=n)
    suite("ecriture")


def tick(dt):
    try:
        tick_interne(dt)
    except Exception:
        import traceback
        etat["n"] += 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if etat["n"] >= 3:
            etat["phase"] = "fin"


def tick_interne(dt):
    e, now = etat, time.time()
    ph = e["phase"]
    if ph == "debut":
        for nom in VUES:
            loc, pitch, yaw, fv, _r, _n, _p = VUES[nom]
            a = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*loc), unreal.Rotator(0, pitch, yaw))
            a.set_actor_label("VCCam_" + nom)
            try:
                a.set_editor_property("is_spatially_loaded", False)
            except Exception as ex:
                log("spatially", ex)
            a.set_editor_property("tags", [unreal.Name("VCCam_" + nom)])
            c = a.get_component_by_class(unreal.CameraComponent)
            c.set_editor_property("field_of_view", fv)
            c.set_editor_property("aspect_ratio", 16 / 9)
            c.set_editor_property("constrain_aspect_ratio", True)
        LES.editor_set_game_view(True)
        log("cameras creees ; attente", PREMIER, "s (shaders)")
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 20:
            place(DEPART, -90.0)
            log("jeu demarre")
            suite("chargement")
    elif ph == "chargement":
        if now - e["t"] > 40:
            suite("vues")
    elif ph == "vues":
        if e["i"] >= len(ORDRE):
            suite("fin")
            return
        nom = ORDRE[e["i"]]
        loc, pitch, yaw, fv, regime, rep, pl = VUES[nom]
        if regime != e["regime"]:
            regle_regime(regime)
            e["premiere"] = True
        place(pl, yaw)
        pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
        cams = unreal.GameplayStatics.get_all_actors_with_tag(monde(), "VCCam_" + nom)
        if cams:
            pc.set_view_target_with_blend(cams[0], 0.0)
        e.update(vue=nom, r=0)
        suite("calme")
    elif ph == "calme":
        loc, pitch, yaw, fv, regime, rep, pl = VUES[e["vue"]]
        place(pl, yaw)
        delai = ATTENTE if e.pop("premiere", False) or (e["i"] == 0) else 10
        if e["r"] > 0:
            delai = 1.0
        if now - e["t"] > delai:
            capture(e["vue"], "" if rep == 1 else "abcdef"[e["r"]])
    elif ph == "ecriture":
        f = e["fichier"]
        if (f.exists() and f.stat().st_size > 0 and now - e["t"] > 3) or now - e["t"] > 90:
            if f.exists():
                shutil.copyfile(f, SORTIE / e["nom"])
            log("capture", "ok" if f.exists() else "ABSENTE", e["nom"])
            loc, pitch, yaw, fv, regime, rep, pl = VUES[e["vue"]]
            e["r"] += 1
            if e["r"] < rep:
                suite("calme")
            else:
                e["i"] += 1
                suite("vues")
    elif ph == "fin":
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")
        log("termine")


handle = unreal.register_slate_post_tick_callback(tick)
