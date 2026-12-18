"""Vues fixes de la foule dans l'éditeur (sans jeu) : un figurant, un passant et une voiture pris de près, puis la rue Bourbon.

Verrous (voir docs/UNREAL.md), puis :
    UnrealEditor.exe .../VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900 -nosplash -NoLoadingScreen "-ExecCmds=py .../foule_vue.py"
Écrit out/<ville>/unreal/captures/foulevue_<nom>.png puis quitte. Sert à vérifier visibilité, orientation, matériaux des personnages.
Seuls les agents à moins de VC_RAYON cm (3000) de la vue « nuit » (rue Bourbon) sont chargés (au-delà, D3D12 manque de descripteurs).
"""
import json
import math
import os
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
EXPORT = Path(ENV.get("VC_EXPORT") or PROJET.parent.parent / "out" / "vieux_carre" / "unreal")
SORTIE = EXPORT / "captures"
RAYON = float(ENV.get("VC_RAYON") or 3000)
PREMIER = float(ENV.get("VC_PREMIER") or 40)
CAMS = json.loads((EXPORT / "cameras.json").read_text(encoding="utf-8"))
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
etat = {"phase": "debut", "t": time.time(), "i": 0, "cibles": []}


def log(*a):
    ligne = "[foule_vue] " + " ".join(str(x) for x in a)
    unreal.log(ligne)
    with open(SORTIE / "foulevue_journal.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + ligne + "\n")


def tous():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()


def cible(nom_classe, ref, dmin=300):
    """Acteur de la classe donnée le plus proche de ref (à plus de dmin)."""
    lst = [a for a in tous() if a.get_class().get_name().startswith(nom_classe) and a.get_actor_location().distance(ref) > dmin]
    return min(lst, key=lambda a: a.get_actor_location().distance(ref)) if lst else None


def tick(dt):
    e = etat
    now = time.time()
    if e["phase"] == "debut":
        SORTIE.mkdir(parents=True, exist_ok=True)
        c = CAMS["nuit"]["unreal"]["lieu_cm"]
        ref = unreal.Vector(*c)
        e["ref"] = ref
        lb = unreal.WorldPartitionBlueprintLibrary
        guids = []
        for d in lb.get_actor_descs():
            fp = str(d.folder_path)
            if fp.startswith("HLOD"):
                continue
            if fp.startswith("Foule"):
                b = d.bounds
                cx, cy = (b.min.x + b.max.x) / 2, (b.min.y + b.max.y) / 2
                if math.hypot(cx - ref.x, cy - ref.y) > RAYON:
                    continue
            guids.append(d.guid)
        lb.load_actors(guids)
        LES.editor_set_game_view(True)
        log("acteurs chargés :", len(guids))
        e.update(phase="attente", t=now)
    elif e["phase"] == "attente":
        if now - e["t"] > PREMIER:
            ref = e["ref"]
            fig, pas, voi = cible("BP_Figurant", ref), cible("BP_Passant", ref), cible("BP_Voiture", ref, 800)
            log("cibles :", [a.get_name() if a else None for a in (fig, pas, voi)])
            for nom, a, d in (("figurant", fig, 260), ("passant", pas, 260), ("voiture", voi, 900)):
                if a is None:
                    continue
                corps = next((c for c in a.get_components_by_class(unreal.SceneComponent) if c.get_name() in ("Corps",)), a.root_component)
                loc = corps.get_world_location()
                fwd = a.get_actor_forward_vector()
                for suffixe, ang in (("face", 0), ("trois_quarts", 40)):
                    r = math.radians(ang)
                    dx = fwd.x * math.cos(r) - fwd.y * math.sin(r)
                    dy = fwd.x * math.sin(r) + fwd.y * math.cos(r)
                    cam = unreal.Vector(loc.x + dx * d, loc.y + dy * d, loc.z + (150 if nom != "voiture" else 160))
                    yaw = math.degrees(math.atan2(loc.y - cam.y, loc.x - cam.x))
                    e["cibles"].append((f"{nom}_{suffixe}", cam, unreal.Rotator(0, -6, yaw)))
            e["cibles"].append(("rue", ref, unreal.Rotator(0, *(CAMS["nuit"]["unreal"]["rotation_deg"][k] for k in ("pitch", "yaw")))))
            e.update(phase="vise", t=now, i=0)
    elif e["phase"] == "vise":
        nom, cam, rot = e["cibles"][e["i"]]
        UES.set_level_viewport_camera_info(cam, rot)
        LES.set_level_viewport_fov(70, LES.get_active_viewport_config_key())
        if now - e["t"] > 6:
            f = SORTIE / f"foulevue_{nom}.png"
            if f.exists():
                f.unlink()
            unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), f'HighResShot 1280x720 filename="{f.as_posix()}"')
            e.update(phase="ecriture", t=now, fichier=f)
    elif e["phase"] == "ecriture":
        f = e["fichier"]
        if (f.exists() and f.stat().st_size > 0 and now - e["t"] > 3) or now - e["t"] > 90:
            log("capture", "ok" if f.exists() else "ABSENTE", f.name)
            e["i"] += 1
            e.update(phase="fin" if e["i"] >= len(e["cibles"]) else "vise", t=now)
    elif e["phase"] == "fin":
        unreal.unregister_slate_post_tick_callback(handle)
        log("terminé")
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


def tick_sur(dt):
    try:
        tick(dt)
    except Exception:
        import traceback
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(tick_sur)
