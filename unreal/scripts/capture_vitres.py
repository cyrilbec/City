"""Captures en jeu (PIE) pour juger les vitres, les façades et le gravillon : comme capture_jeu.py, avec plusieurs vues libres et la nuit.
Prendre les verrous (voir docs/UNREAL.md), puis (sous Git Bash : MSYS_NO_PATHCONV=1) :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/capture_vitres.py"
Variables : VC_ETIQ (suffixe, défaut « vitres »), VC_SORTIE (défaut <export>/captures), VC_PREMIER (s avant le jeu, 60), VC_ATTENTE (s avant chaque capture, 20),
VC_VUES (vues de cameras.json, séparées par des virgules ; défaut aucune), VC_LIBRES="nom:x,y,z,pitch,yaw,fov[,n];..." (cm Unreal, degrés ; `n` à la fin : de nuit),
VC_SONDE=1 (écrit au journal la distance des façades à gauche et à droite du premier point, pour placer les vues).
Les vues de jour passent d'abord, puis la bascule de nuit (ciel.bascule) et les vues de nuit. Écrit <sortie>/ue_<nom>_<étiquette>.png et vitres_journal.txt.
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
sys.path.insert(0, str(PROJET.parent / "scripts"))
EXPORT = Path(ENV.get("VC_EXPORT") or PROJET.parent.parent / "out" / "vieux_carre" / "unreal")
SORTIE = Path(ENV.get("VC_SORTIE") or EXPORT / "captures")
PREMIER = float(ENV.get("VC_PREMIER") or 60)
ATTENTE = float(ENV.get("VC_ATTENTE") or 20)
ETIQ = ENV.get("VC_ETIQ") or "vitres"
CAMS = json.loads((EXPORT / "cameras.json").read_text(encoding="utf-8"))
VUES = {}
for v in (ENV.get("VC_VUES") or "").split(","):
    if v in CAMS:
        u = CAMS[v]["unreal"]
        VUES[v] = (u["lieu_cm"], u["rotation_deg"]["pitch"], u["rotation_deg"]["yaw"], CAMS[v]["fov_horizontal_deg"], bool(CAMS[v].get("nuit")))
for item in filter(None, (ENV.get("VC_LIBRES") or "").split(";")):
    nom, vals = item.split(":")
    t = vals.split(",")
    VUES[nom] = ([float(t[0]), float(t[1]), float(t[2])], float(t[3]), float(t[4]), float(t[5]), len(t) > 6 and t[6] == "n")
NOMS = [n for n in VUES if not VUES[n][4]] + [n for n in VUES if VUES[n][4]]
SORTIE.mkdir(parents=True, exist_ok=True)
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
etat = {"phase": "debut", "t": time.time(), "i": 0, "n": 0}
JOURNAL = SORTIE / "vitres_journal.txt"


def log(*a):
    m = "[capture_vitres] " + " ".join(str(x) for x in a)
    unreal.log_warning(m)
    with open(JOURNAL, "a", encoding="utf-8") as f:
        f.write(m + "\n")


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def vers(nom):
    (x, y, z), pitch, yaw, fov, nuit = VUES[nom]
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(0, 0, yaw), False, True)
    p.set_actor_hidden_in_game(True)
    pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
    cams = unreal.GameplayStatics.get_all_actors_with_tag(monde(), "VCV_" + nom)
    if cams:
        pc.set_view_target_with_blend(cams[0], 0.0)


def sonde():
    """Distance aux façades à gauche et à droite (traces vers +Y et -Y) autour du premier point."""
    (x, y, z), pitch, yaw, fov, nuit = VUES[NOMS[0]]
    w = monde()
    for dx in (0, 1500, -1500):
        for sens in (1, -1):
            d, hit = None, None
            try:
                r = unreal.SystemLibrary.line_trace_single(w, unreal.Vector(x + dx, y, 200), unreal.Vector(x + dx, y + sens * 3000, 200),
                                                           unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
                hit = r
            except Exception as e:
                log("sonde : trace impossible", str(e)[:100])
                return
            try:
                t = hit.to_tuple()
                log("sonde dx", dx, "sens", sens, "->", t)
            except Exception as e:
                log("sonde", hit, e)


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
        for nom in NOMS:
            (x, y, z), pitch, yaw, fov, nuit = VUES[nom]
            a = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(x, y, z), unreal.Rotator(0, pitch, yaw))
            a.set_actor_label("VCV_" + nom)
            a.set_editor_property("tags", [unreal.Name("VCV_" + nom)])
            c = a.get_component_by_class(unreal.CameraComponent)
            c.set_editor_property("field_of_view", fov)
            c.set_editor_property("aspect_ratio", 16.0 / 9.0)
            c.set_editor_property("constrain_aspect_ratio", True)
        LES.editor_set_game_view(True)
        log("vues :", NOMS, "; attente", PREMIER, "s")
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 20:
            log("jeu démarré")
            vers(NOMS[0])
            if ENV.get("VC_SONDE"):
                sonde()
            e["delai"] = ATTENTE * 2
            suite("calme")
    elif ph == "calme":
        nom = NOMS[e["i"]]
        vers(nom)
        if VUES[nom][4] and not e.get("nuit"):
            import ciel
            ciel.bascule(True, monde())
            e["nuit"] = True
            e["t"] = now
            return
        if now - e["t"] > e["delai"]:
            f = SHOTS / f"ue_{nom}_{ETIQ}.png"
            if f.exists():
                f.unlink()
            unreal.AutomationLibrary.take_high_res_screenshot(1920, 1080, f.name)
            e.update(fichier=f, nom=f.name)
            suite("ecriture")
    elif ph == "ecriture":
        f = e["fichier"]
        if (f.exists() and f.stat().st_size > 0 and now - e["t"] > 3) or now - e["t"] > 90:
            if f.exists():
                shutil.copyfile(f, SORTIE / e["nom"])
            log("capture", "ok" if f.exists() else "ABSENTE", e["nom"])
            e["i"] += 1
            e["delai"] = ATTENTE
            suite("calme" if e["i"] < len(NOMS) else "fin")
    elif ph == "fin":
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")
        log("terminé")


handle = unreal.register_slate_post_tick_callback(tick)
