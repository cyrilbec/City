"""Banc d'essai des poses, des accessoires et des matériaux des passants dans l'éditeur (sans jeu) : une rangée de personnages de face, une image par essai.

Verrous (voir docs/UNREAL.md), puis, depuis Git Bash (MSYS_NO_PATHCONV=1) :
    VC_SPEC=<fichier JSON> UnrealEditor.exe .../VieuxCarre.uproject /Engine/Maps/Templates/Template_Default -windowed -ResX=1600 -ResY=900 -nosplash
        -NoLoadingScreen "-ExecCmds=py .../foule_poses.py"
Le fichier JSON : {"nom": "essai", "camera": {"dist": 330, "z": 120, "fov": 55, "pitch": -2, "x": 0, "ecart": 110},
  "items": [{"perso": "Female_Adult_01", "v": 0, "anim": "marche", "t": 0.4, "yaw": 0, "cpd": [9 valeurs],
             "fab": {"nom": "essai1", "base": "idle_neutral_01", "copies": [["drink_drinking", 4.0, "R"]], "mods": [{"os": "Bip01 R UpperArm", "axe": [1, 0, 0], "deg": 30}]},
             "acc": [{"nom": "trompette", "os": "Bip01 R Hand", "loc": [0, 0, 0], "rot": [0, 0, 0], "ech": 1.0}]}]}
`anim` : nom d'un clip de /Game/Passants/Animations/<F|M> (sans A_<sexe>_) ; `fab` : animation fabriquée à la volée (foule.fabrique_anim, rangée dans /Game/Tmp/PosesTest) ;
`copies` : [clip, instant, "R"|"L"] (tout le bras de ce côté). Image : out/vieux_carre/unreal/captures/poses_<nom>.png ; journal : poses_journal.txt.
"""
import json
import math
import os
import sys
import time
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("VC_FOULE", "")
import foule  # noqa: E402

ENV = os.environ
_S = json.loads(Path(ENV["VC_SPEC"]).read_text(encoding="utf-8"))
ESSAIS = _S["essais"] if isinstance(_S, dict) and "essais" in _S else [_S]          # un fichier peut contenir {"essais": [spec, ...]} : une image par essai, dans la même session
SPEC = ESSAIS[0]
CREES = []
SORTIE = Path(foule.PROJET).parent.parent / "out" / "vieux_carre" / "unreal" / "captures"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
etat = {"phase": "debut", "t": time.time()}
PREMIER = float(ENV.get("VC_PREMIER") or 25)


def log(*a):
    ligne = "[poses] " + " ".join(str(x) for x in a)
    unreal.log(ligne)
    with open(SORTIE / "poses_journal.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + ligne + "\n")


def monte():
    global SPEC
    SPEC = ESSAIS[etat.get("k", 0)]
    cam = SPEC.get("camera", {})
    ecart = cam.get("ecart", 110)
    items = SPEC["items"]
    x0 = cam.get("x", 0.0) - ecart * (len(items) - 1) / 2
    ACT = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for i, it in enumerate(items):
        who, v = it.get("perso", "Female_Adult_01"), it.get("v", 0)
        sexe = "F" if "Female" in who else "M"
        sk = unreal.load_asset(f"/Game/Passants/Personnages/{who}/SKM_{who}_v{v}")
        loc = unreal.Vector(x0 + ecart * i, 0.0, 0.0)
        a = ACT.spawn_actor_from_class(unreal.SkeletalMeshActor, loc, unreal.Rotator(0, 0, 0))
        CREES.append(a)
        c = a.skeletal_mesh_component
        c.set_skeletal_mesh_asset(sk)
        c.set_world_rotation(unreal.Rotator(0, 0, 180 + it.get("yaw", 0)), False, False)
        if "fab" in it:
            f = it["fab"]
            nom = f"A_{sexe}_{f['nom']}"
            anim = foule.fabrique_anim(sexe, f["nom"], f["base"], [(cl, t, foule.bras(co)) for cl, t, co in f.get("copies", [])], f.get("mods", []), nom_complet=f"/Game/Tmp/PosesTest/{nom}")
        else:
            anim = unreal.load_asset(f"/Game/Passants/Animations/{sexe}/A_{sexe}_{it['anim']}")
        c.override_animation_data(anim, True, False, it.get("t", 0.0), 0.0)
        cpd = it.get("cpd") or [1, 1, 1, 1, 1, 1] + list(foule.lit_json(foule.PASS / "passants.json")["personnages"][0]["teint"])
        for k, val in enumerate(cpd):
            c.set_custom_primitive_data_float(k, float(val))
        for ac in it.get("acc", []):
            s = foule.attache(a, ac["nom"], ac.get("os"), tuple(ac["loc"]) if "loc" in ac else None, tuple(ac["rot"]) if "rot" in ac else None, ac.get("ech"), comp=c, dossier=None)
            if s:
                CREES.append(s)
                log(it.get("perso"), ac["nom"], "échelle monde", s.static_mesh_component.get_world_scale(), "relative", s.static_mesh_component.relative_scale3d, "pos", s.static_mesh_component.get_world_location(), "main", c.get_socket_location(ac.get("os") or "Bip01 R Hand"))
    if SPEC.get("diag"):
        c0 = CREES[0].skeletal_mesh_component
        noms = [str(c0.get_bone_name(i)) for i in range(c0.get_num_bones())]
        log("DIAG os :", len(noms), noms[:6], [n for n in noms if "Hand" in n])
        log("DIAG sockets :", [str(x) for x in c0.get_all_socket_names()][:10])
        for nm in ("Bip01 R Hand", "Bip01_R_Hand", "Bip01 R Forearm"):
            log("DIAG", nm, "existe :", c0.does_socket_exist(nm), "os index :", c0.get_bone_index(nm), "pos :", c0.get_socket_location(nm), "origine :", c0.get_world_location())
    log("monté :", len(items), "personnages")
    return x0, ecart


def tick(dt):
    e, now = etat, time.time()
    if e["phase"] == "debut":
        SORTIE.mkdir(parents=True, exist_ok=True)
        LES.editor_set_game_view(True)
        e.update(phase="attente", t=now)
    elif e["phase"] == "attente":
        if now - e["t"] > PREMIER:
            monte()
            e.update(phase="vise", t=now)
    elif e["phase"] == "vise":
        cam = SPEC.get("camera", {})
        UES.set_level_viewport_camera_info(unreal.Vector(cam.get("x", 0.0), -cam.get("dist", 330), cam.get("z", 120)), unreal.Rotator(0, cam.get("pitch", -2), 90))
        LES.set_level_viewport_fov(cam.get("fov", 55), LES.get_active_viewport_config_key())
        if now - e["t"] > float(ENV.get("VC_ATTENTE") or 14) / (3 if e.get("k", 0) else 1):
            f = SORTIE / f"poses_{SPEC.get('nom', 'essai')}.png"
            if f.exists():
                f.unlink()
            unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), f'HighResShot 1600x900 filename="{f.as_posix()}"')
            e.update(phase="ecriture", t=now, f=f)
    elif e["phase"] == "ecriture":
        if (e["f"].exists() and now - e["t"] > 4) or now - e["t"] > 60:
            log("capture", e["f"].exists(), e["f"])
            e["k"] = e.get("k", 0) + 1
            if e["k"] < len(ESSAIS):
                ACT = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
                for x in CREES:
                    ACT.destroy_actor(x)
                CREES.clear()
                monte()
                e.update(phase="vise", t=now)
                return
            unreal.unregister_slate_post_tick_callback(handle)
            unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


def sur(dt):
    try:
        tick(dt)
    except Exception:
        import traceback
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(sur)
