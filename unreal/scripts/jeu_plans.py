"""Chantier V10 : diagnostic en jeu (PIE) des grands plans colorés étrangers (vert, ocre, crème) qui masquent la place Jackson.

Prendre les verrous (voir docs/UNREAL.md), puis :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_plans.py"
    (sous Git Bash : MSYS_NO_PATHCONV=1 ; l'éditeur doit rester au premier plan)

Variables : VC_VUES (défaut jackson ; mêmes noms que jeu_foule.py : jackson, fontaine_dessus, fontaine_marche_c, bourbon...), VC_SORTIE (défaut <export>/captures/plans),
VC_ETIQ (suffixe des images, défaut base), VC_PREMIER (s de shaders, défaut 45), VC_ATTENTE (s de calme avant chaque capture, défaut 14),
VC_SCAN (1 : relève les composants proches de la caméra dans plans_scan_<vue>.json, défaut 1), VC_RAYON (rayon du relevé, cm, défaut 30000),
VC_EXPERIENCES : « nom|genre|argument ; ... » ; une capture par expérience, avec ce qui correspond caché (genres : mesh = expression régulière sur le nom du maillage,
actor = sur l'étiquette de l'acteur, classe = sur la classe de l'acteur, cmd = commande de console « on/off »).
"""
import json
import math
import os
import re
import shutil
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
EXPORT = Path(ENV.get("VC_EXPORT") or PROJET.parent.parent / "out" / "vieux_carre" / "unreal")
SORTIE = Path(ENV.get("VC_SORTIE") or EXPORT / "captures" / "plans")
PREMIER = float(ENV.get("VC_PREMIER") or 45)
ATTENTE = float(ENV.get("VC_ATTENTE") or 14)
ETIQ = ENV.get("VC_ETIQ") or "base"
SCAN = (ENV.get("VC_SCAN") or "1") == "1"
RAYON = float(ENV.get("VC_RAYON") or 30000)
RES = ENV.get("VC_RES") or "1600x900"
CAMS = json.loads((EXPORT / "cameras.json").read_text(encoding="utf-8"))
SORTIE.mkdir(parents=True, exist_ok=True)
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)

LIBRES = {"fontaine": (1450.0, 24950.0, 120.0, -148.0, -4.0), "fontaine_dessus": (471.0, 25400.0, 1100.0, -90.0, -52.0),
          "fontaine_cote": (-900.0, 23700.0, 120.0, 12.0, -4.0), "fontaine_nord": (471.0, 22700.0, 120.0, 90.0, -4.0),
          "fontaine_s": (-100.0, 24400.0, 120.0, -30.0, -3.0), "fontaine_e": (1150.0, 24070.0, 120.0, 180.0, -3.0),
          "fontaine_marche_c": (-450.0, 24600.0, 120.0, -28.0, -3.0)}
VUES = [v for v in (ENV.get("VC_VUES") or "jackson").split(",") if v]
EXPERIENCES = []
for e in (ENV.get("VC_EXPERIENCES") or "").split(";"):
    if e.strip():
        nom, genre, arg = (x.strip() for x in e.split("|", 2))
        EXPERIENCES.append((nom, genre, arg))


def log(*a):
    ligne = "[jeu_plans] " + " ".join(str(x) for x in a)
    unreal.log_warning(ligne)
    with open(SORTIE / "plans_journal.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + ligne + "\n")


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def lieu(nom):
    if nom in LIBRES:
        return LIBRES[nom]
    c = CAMS[{"bourbon": "nuit", "jackson": "square", "cathedrale": "cathedrale"}.get(nom, nom)]["unreal"]
    x, y, z = c["lieu_cm"]
    return x, y, 120.0, c["rotation_deg"]["yaw"], -4.0


def place(nom):
    x, y, z, yaw, pitch = lieu(nom)
    p = pion()
    if p is None:
        return
    p.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(0, 0, yaw), False, True)
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_control_rotation(unreal.Rotator(0, pitch, yaw))


def tous_acteurs():
    return list(unreal.GameplayStatics.get_all_actors_of_class(monde(), unreal.Actor))


def releve(nom):
    """Composants de maillage dans le rayon de la caméra : étiquette, classe, maillage, boîte, nombre de copies, échelle maximale des copies."""
    x, y, z, _, _ = lieu(nom)
    cam = unreal.Vector(x, y, z)
    acteurs = tous_acteurs()
    log("acteurs dans le monde de jeu :", len(acteurs))
    classes = {}
    for a in acteurs:
        classes[a.get_class().get_name()] = classes.get(a.get_class().get_name(), 0) + 1
    log("classes (les plus nombreuses) :", sorted(classes.items(), key=lambda t: -t[1])[:14])
    log("classes contenant HLOD :", {k: v for k, v in classes.items() if "HLOD" in k.upper()})
    lignes = []
    meshes = {}
    for a in acteurs:
        try:
            o, ext = a.get_actor_bounds(False)
        except Exception:
            continue
        d = math.sqrt(max(0.0, abs(o.x - cam.x) - ext.x) ** 2 + max(0.0, abs(o.y - cam.y) - ext.y) ** 2)
        if d > RAYON:
            continue
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            sm = c.static_mesh
            n = sm.get_name() if sm else None
            info = {"acteur": a.get_actor_label(), "classe": a.get_class().get_name(), "maillage": n, "visible": c.is_visible(),
                    "chemin": a.get_path_name()[-70:]}
            try:
                b = c.get_editor_property("bounds")
                info["centre"] = [round(b.origin.x), round(b.origin.y), round(b.origin.z)]
                info["ext"] = [round(b.box_extent.x), round(b.box_extent.y), round(b.box_extent.z)]
                info["rayon"] = round(b.sphere_radius)
            except Exception:
                info["centre"] = [round(o.x), round(o.y), round(o.z)]
                info["ext"] = [round(ext.x), round(ext.y), round(ext.z)]
            if isinstance(c, unreal.InstancedStaticMeshComponent):
                n_i = c.get_instance_count()
                info["copies"] = n_i
                smax = 0.0
                grosse = None
                for i in range(min(n_i, 400)):
                    t = c.get_instance_transform(i, True)
                    s = max(abs(t.scale3d.x), abs(t.scale3d.y), abs(t.scale3d.z))
                    if s > smax:
                        smax, grosse = s, [round(t.translation.x), round(t.translation.y), round(t.translation.z)]
                info["echelle_max"] = round(smax, 3)
                info["grosse_copie"] = grosse
            lignes.append(info)
            if n:
                m = meshes.setdefault(n, [0, 0])
                m[0] += 1
                m[1] += info.get("copies", 1)
    n_acc = 0
    for a in acteurs:                                           # accessoires tenus en main : échelle relative et échelle du monde
        et = a.get_actor_label()
        if et.startswith(("Sac_", "Instrument_", "Palette_", "Pinceau_")) and n_acc < 12:
            c = a.static_mesh_component
            log("  accessoire", et, "relative", c.get_editor_property("relative_scale3d"), "monde", c.get_world_scale(), "parent", c.get_attach_parent().get_name() if c.get_attach_parent() else None,
                "socket", c.get_attach_socket_name())
            n_acc += 1
    statiques = []
    for a in acteurs:
        if a.get_class().get_name() == "StaticMeshActor":
            o, ext = a.get_actor_bounds(False)
            statiques.append((round(2 * max(ext.x, ext.y, ext.z)), a.get_actor_label(), [round(o.x), round(o.y), round(o.z)], [round(ext.x), round(ext.y), round(ext.z)]))
    statiques.sort(reverse=True)
    (SORTIE / f"plans_statiques_{nom}.json").write_text(json.dumps(statiques, ensure_ascii=False), encoding="utf-8")
    lignes.sort(key=lambda i: -i.get("rayon", 0))
    (SORTIE / f"plans_scan_{nom}.json").write_text(json.dumps({"camera": [x, y, z], "composants": len(lignes), "maillages": meshes, "plus_grands": lignes[:150]}, indent=1, ensure_ascii=False), encoding="utf-8")
    log("scan", nom, ":", len(lignes), "composants ;", len(meshes), "maillages distincts")
    for i in lignes[:12]:
        log("  grand :", i["acteur"], i["maillage"], "rayon", i.get("rayon"), "ext", i.get("ext"), "echelle", i.get("echelle_max"))


def cache(genre, arg):
    """Cache ce qui correspond ; rend la liste à rétablir."""
    rx = re.compile(arg if genre != "boite" else ".")
    rest = []
    if genre == "cmd":
        on = arg.split("/")[0]
        unreal.SystemLibrary.execute_console_command(monde(), on)
        return [("cmd", arg.split("/")[1] if "/" in arg else None)]
    n = 0
    for a in tous_acteurs():
        cl = a.get_class().get_name()
        if genre == "classe":
            if rx.search(cl):
                a.set_actor_hidden_in_game(True)
                rest.append(("acteur", a))
                n += 1
        elif genre == "actor":
            if rx.search(a.get_actor_label()):
                a.set_actor_hidden_in_game(True)
                rest.append(("acteur", a))
                n += 1
        elif genre == "boite":                                    # acteurs dont la boîte englobante a une dimension dans [min,max] cm (maillages uniques géants)
            lo, hi = (float(v) for v in arg.split(","))
            o, ext = a.get_actor_bounds(False)
            if cl != "BP_Modules_C" and lo <= 2 * max(ext.x, ext.y, ext.z) < hi and cl not in ("WorldPartitionHLOD",):
                a.set_actor_hidden_in_game(True)
                rest.append(("acteur", a))
                n += 1
        elif genre == "mesh":
            for c in a.get_components_by_class(unreal.StaticMeshComponent):
                sm = c.static_mesh
                if sm and rx.search(sm.get_name()):
                    c.set_visibility(False, False)
                    rest.append(("comp", c))
                    n += 1
    log("  caché :", genre, arg, n)
    return rest


def retablit(rest):
    for k, o in rest:
        if k == "acteur":
            o.set_actor_hidden_in_game(False)
        elif k == "comp":
            o.set_visibility(True, False)
        elif k == "cmd" and o:
            unreal.SystemLibrary.execute_console_command(monde(), o)


def scenario():
    yield 1.0
    LES.editor_set_game_view(True)
    log("attente des shaders", PREMIER, "s")
    yield PREMIER
    LES.editor_request_begin_play()
    yield 20.0
    while monde() is None or pion() is None:
        yield 2.0
    for nom in VUES:
        place(nom)
        log("vue", nom, lieu(nom))
        t0 = time.time()
        while time.time() - t0 < ATTENTE:
            place(nom)
            yield 0.2
        if SCAN and not ENV.get("VC_SANS_SCAN"):
            releve(nom)
        for expe in [("", None, None)] + EXPERIENCES:
            etiq, genre, arg = expe
            if genre is None:
                fichier = f"plans_{nom}_{ETIQ}.png"
                rest = []
            else:
                log("expérience", etiq, genre, arg)
                rest = cache(genre, arg)
                fichier = f"plans_{nom}_{etiq}.png"
                t0 = time.time()
                while time.time() - t0 < 6:
                    place(nom)
                    yield 0.2
            f = SHOTS / fichier
            if f.exists():
                f.unlink()
            w, h = RES.lower().split("x")
            unreal.AutomationLibrary.take_high_res_screenshot(int(w), int(h), fichier)
            t0 = time.time()
            while time.time() - t0 < 60 and not (f.exists() and f.stat().st_size > 0 and time.time() - t0 > 3):
                place(nom)
                yield 0.5
            if f.exists():
                shutil.copyfile(f, SORTIE / fichier)
            log("capture", fichier, "ok" if f.exists() else "ABSENTE")
            retablit(rest)
    log("terminé")
    LES.editor_request_end_play()
    unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


etat = {"gen": scenario(), "reveil": 0.0, "erreurs": 0}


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
        etat["erreurs"] += 1
        etat["fini"] = True
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(tick)
