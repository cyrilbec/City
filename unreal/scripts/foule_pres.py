"""Vues de près des passants dans l'éditeur (sans jeu), de jour puis de nuit : visage, tissus, mains, sac de courses, téléphone, musicien et son public, peintre.

Verrous (voir docs/UNREAL.md), puis :
    UnrealEditor.exe .../VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900 -nosplash -NoLoadingScreen "-ExecCmds=py .../foule_pres.py"
Lit out/<ville>/unreal/foule_temoins.json (écrit par l'étape `placer` de foule.py : un exemple de chaque cas), charge les acteurs de la foule à moins de VC_RAYON cm
(3500) de chacun, photographie : out/<ville>/unreal/captures/pres_<jour|nuit>_<cas>_<n>.png ; journal pres_journal.txt. VC_MOMENTS=jour,nuit ; VC_CAS=sac,tel,musicien,peintre,passant.
"""
import json
import math
import os
import sys
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
EXPORT = Path(ENV.get("VC_EXPORT") or PROJET.parent.parent / "out" / "vieux_carre" / "unreal")
SORTIE = EXPORT / "captures"
RAYON = float(ENV.get("VC_RAYON") or 3500)
PREMIER = float(ENV.get("VC_PREMIER") or 45)
MOMENTS = [m for m in (ENV.get("VC_MOMENTS") or "jour,nuit").split(",") if m]
CAS = [c for c in (ENV.get("VC_CAS") or "sac,tel,musicien,peintre,passant").split(",") if c]
CAMS = json.loads((EXPORT / "cameras.json").read_text(encoding="utf-8"))
TEMOINS = json.loads((EXPORT / "foule_temoins.json").read_text(encoding="utf-8"))
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
etat = {"phase": "debut", "t": time.time(), "i": 0, "cibles": [], "moment": 0}


def log(*a):
    ligne = "[pres] " + " ".join(str(x) for x in a)
    unreal.log_warning(ligne)
    with open(SORTIE / "pres_journal.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + ligne + "\n")


def tous():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()


def ue(x, y, z):
    return unreal.Vector(x * 100.0, -y * 100.0, z * 100.0)


def monte_vues():
    """Liste (nom, caméra, rotation) d'après les témoins ; les acteurs sont retrouvés par leur étiquette."""
    par_nom = {a.get_actor_label(): a for a in tous()}
    vues = []
    for t in TEMOINS:
        if t["cas"] not in CAS:
            continue
        a = par_nom.get(t["nom"])
        if a is None:
            log("acteur absent :", t["nom"])
            continue
        m = next((c for c in a.get_components_by_class(unreal.SceneComponent) if c.get_name() == "Mesh"), a.root_component)
        loc = m.get_world_location()
        fwd = m.get_right_vector()
        # le mesh regarde +Y en repère local, le composant est tourné de -90 degrés : l'avant du composant est la direction du regard
        cap = math.degrees(math.atan2(fwd.y, fwd.x))
        n = sum(1 for v in vues if v[0].startswith(t["cas"]))
        cas = t["cas"] + (("_" + t["style"]) if t.get("style") else "")
        base = unreal.Vector(loc.x, loc.y, loc.z)
        if t["cas"] in ("sac", "tel", "passant"):
            for suf, d, h, dz, ang in (("trois_quarts", 280, 140, 105, 35), ("visage", 120, 165, 160, 20)):
                r = math.radians(cap + ang)
                cam = unreal.Vector(base.x + 0 + d * math.cos(r), base.y + d * math.sin(r), base.z + h)
                vues.append((f"{cas}_{n}_{suf}", cam, base.z + dz, base))
        elif t["cas"] == "musicien":
            for suf, d, h, dz, ang in (("public", 420, 160, 90, 25), ("proche", 230, 150, 120, -25)):
                r = math.radians(cap + ang)
                cam = unreal.Vector(base.x + d * math.cos(r), base.y + d * math.sin(r), base.z + h)
                vues.append((f"{cas}_{n}_{suf}", cam, base.z + dz, base))
        elif t["cas"] == "peintre":
            for suf, d, h, dz, ang in (("trois_quarts", 330, 160, 100, 150), ("proche", 210, 150, 120, 120)):
                r = math.radians(cap + ang)
                cam = unreal.Vector(base.x + d * math.cos(r), base.y + d * math.sin(r), base.z + h)
                vues.append((f"{cas}_{n}_{suf}", cam, base.z + dz, base))
    return vues


def tick(dt):
    e = etat
    now = time.time()
    if e["phase"] == "debut":
        SORTIE.mkdir(parents=True, exist_ok=True)
        lb = unreal.WorldPartitionBlueprintLibrary
        pts = [ue(t["x"], t["y"], 0) for t in TEMOINS if t["cas"] in CAS]
        guids = []
        for d in lb.get_actor_descs():
            fp = str(d.folder_path)
            if fp.startswith("HLOD"):
                continue
            if fp.startswith("Foule"):
                b = d.bounds
                cx, cy = (b.min.x + b.max.x) / 2, (b.min.y + b.max.y) / 2
                if not any(math.hypot(cx - p.x, cy - p.y) < RAYON for p in pts):
                    continue
            guids.append(d.guid)
        lb.load_actors(guids)
        LES.editor_set_game_view(True)
        log("acteurs chargés :", len(guids), "; témoins :", len(pts))
        e.update(phase="attente", t=now)
    elif e["phase"] == "attente":
        if now - e["t"] > PREMIER:
            e["cibles"] = monte_vues()
            log("vues :", [c[0] for c in e["cibles"]])
            e.update(phase="vise" if e["cibles"] else "fin", t=now, i=0)
    elif e["phase"] == "vise":
        nom, cam, zc, base = e["cibles"][e["i"]]
        yaw = math.degrees(math.atan2(base.y - cam.y, base.x - cam.x))
        pitch = math.degrees(math.atan2(zc - cam.z, math.hypot(base.x - cam.x, base.y - cam.y)))
        UES.set_level_viewport_camera_info(cam, unreal.Rotator(0, pitch, yaw))
        LES.set_level_viewport_fov(45 if nom.endswith("visage") else 60, LES.get_active_viewport_config_key())
        if now - e["t"] > 5:
            f = SORTIE / f"pres_{MOMENTS[e['moment']]}_{nom}.png"
            if f.exists():
                f.unlink()
            unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), f'HighResShot 1600x900 filename="{f.as_posix()}"')
            e.update(phase="ecriture", t=now, fichier=f)
    elif e["phase"] == "ecriture":
        f = e["fichier"]
        if (f.exists() and f.stat().st_size > 0 and now - e["t"] > 3) or now - e["t"] > 90:
            log("capture", "ok" if f.exists() else "ABSENTE", f.name)
            e["i"] += 1
            e.update(phase="vise" if e["i"] < len(e["cibles"]) else "suite", t=now)
    elif e["phase"] == "suite":
        e["moment"] += 1
        if e["moment"] >= len(MOMENTS):
            e["phase"] = "fin"
            return
        sys.path.insert(0, str(Path("E:/Cities/CityGame/unreal/scripts")))
        import ciel
        if MOMENTS[e["moment"]] == "nuit":
            ciel.applique_nuit(CAMS, export=EXPORT)
        else:
            ciel.applique_mode_jour()
        log("moment :", MOMENTS[e["moment"]])
        e.update(phase="vise", i=0, t=now + 25)             # le temps que lumières et ciel se stabilisent
    elif e["phase"] == "fin":
        unreal.unregister_slate_post_tick_callback(handle)
        if "nuit" in MOMENTS:
            sys.path.insert(0, str(Path("E:/Cities/CityGame/unreal/scripts")))
            import ciel
            ciel.regle_nuit(0.0)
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
