"""Jeu dans l'éditeur (PIE) : captures de la foule et mesure des images par seconde, sans rien optimiser.

Prendre les verrous (projet, carte graphique : voir docs/UNREAL.md), puis :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_foule.py"
    (sous Git Bash : MSYS_NO_PATHCONV=1 ; l'éditeur doit rester au premier plan)

Variables d'environnement : VC_EXPORT (dossier de l'export, défaut out/vieux_carre/unreal), VC_SORTIE (images, défaut <export>/captures),
VC_LIEUX (liste « nom,nom », défaut bourbon,bourbon_est,jackson,jackson_nord), VC_ATTENTE (s de calme avant chaque capture, défaut 12),
VC_MESURE (s de mesure des images par seconde, défaut 10), VC_PREMIER (s avant de lancer le jeu, shaders, défaut 45), VC_RES (défaut 1600x900).
Écrit <sortie>/foule_<lieu>.png et <sortie>/foule_mesures.json, puis quitte l'éditeur.
Contrôle du comportement : au premier lieu, relève les positions de quelques passants et voitures à deux instants, puis place le promeneur
devant un passant et vérifie qu'il s'arrête (écrit dans le journal, lignes « [jeu_foule] »).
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
SORTIE = Path(ENV.get("VC_SORTIE") or EXPORT / "captures")
ATTENTE = float(ENV.get("VC_ATTENTE") or 12)
MESURE = float(ENV.get("VC_MESURE") or 10)
PREMIER = float(ENV.get("VC_PREMIER") or 45)
RES = ENV.get("VC_RES") or "1600x900"
CAMS = json.loads((EXPORT / "cameras.json").read_text(encoding="utf-8"))
SORTIE.mkdir(parents=True, exist_ok=True)
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"            # où le moteur écrit les images demandées par nom simple
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def lieu(nom):
    """(x, y, z cm du promeneur, lacet) d'après les points de vue de cameras.json."""
    c = CAMS[{"bourbon": "nuit", "bourbon_est": "nuit", "jackson": "square", "jackson_nord": "square", "cathedrale": "cathedrale"}[nom]]["unreal"]
    x, y, z = c["lieu_cm"]
    yaw = c["rotation_deg"]["yaw"]
    if nom in ("bourbon_est", "jackson_nord"):
        yaw += 180.0 if nom == "bourbon_est" else 0.0
    return x, y, 120.0, yaw


LIEUX = [v for v in (ENV.get("VC_LIEUX") or "bourbon,bourbon_est,jackson").split(",") if v]
etat = {"i": -1, "phase": "debut", "t": time.time(), "dts": [], "mesures": {}, "controle": False}


def log(*a):
    ligne = "[jeu_foule] " + " ".join(str(x) for x in a)
    unreal.log(ligne)
    with open(SORTIE / "foule_journal.txt", "a", encoding="utf-8") as f:                   # le journal de l'éditeur est écrasé par la session suivante
        f.write(time.strftime("%H:%M:%S ") + ligne + "\n")


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def teleporte(nom):
    x, y, z, yaw = lieu(nom)
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(0, 0, yaw), False, True)
    pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
    pc.set_control_rotation(unreal.Rotator(0, -4, yaw))


def agents(nom_bp):
    cls = unreal.load_asset(f"/Game/Foule/{nom_bp}").generated_class()
    return list(unreal.GameplayStatics.get_all_actors_of_class(monde(), cls))


def releve(liste):
    return {a.get_name(): a.get_actor_location() for a in liste}


def controle_debut():
    """Positions de passants et de voitures à t0 (la comparaison se fait 3 s plus tard)."""
    p = pion()
    pl = p.get_actor_location()
    pas = sorted(agents("BP_Passant"), key=lambda a: a.get_actor_location().distance(pl))[:6]
    voi = sorted(agents("BP_Voiture"), key=lambda a: a.get_actor_location().distance(pl))[:4]
    # la position de l'acteur reste à son point de départ : on lit celle du composant Corps
    def corps(a):
        return next(c for c in a.get_components_by_class(unreal.SceneComponent) if c.get_name() == "Corps")
    etat["ctl"] = [(a, corps(a), corps(a).get_world_location(), a.get_editor_property("Dist")) for a in pas + voi]
    etat["tjeu0"] = unreal.GameplayStatics.get_time_seconds(monde())
    log("tick actif :", [a.is_actor_tick_enabled() for a in pas + voi])
    log("agents chargés autour du promeneur : passants", len(agents("BP_Passant")), "voitures", len(agents("BP_Voiture")), "figurants", len(agents("BP_Figurant")))


def controle_fin():
    log("temps de jeu écoulé :", round(unreal.GameplayStatics.get_time_seconds(monde()) - etat["tjeu0"], 2), "s pour 3 s réelles ; dilatation", unreal.GameplayStatics.get_global_time_dilation(monde()))
    for a, c, l0, d0 in etat["ctl"]:
        l1 = c.get_world_location()
        log("mouvement 3 s de", a.get_name()[:14], ":", round(l0.distance(l1)), "cm ; distance sur le chemin", round(d0), "->", round(a.get_editor_property("Dist")), "; vitesse", round(a.get_editor_property("Vitesse")), "; longueur spline", round(a.get_component_by_class(unreal.SplineComponent).get_spline_length()), "; distance au promeneur", round(pion().get_actor_location().distance(l1)))
    # blocage : le promeneur se place 1,2 m devant le premier passant
    a, c, _, _ = etat["ctl"][0]
    f = c.get_forward_vector()
    p = pion()
    cible = c.get_world_location() + f * 120.0
    p.set_actor_location(unreal.Vector(cible.x, cible.y, cible.z + 100.0), False, True)
    etat["bloc"] = (a, c, c.get_world_location())


def diag_figurant():
    """Le promeneur est déjà devant le premier passant (controle_fin) : on tourne la caméra vers lui pour une vue rapprochée."""
    a, c, _ = etat["bloc"]
    f = c.get_forward_vector()                              # avant du composant Corps (= avant de l'acteur)
    f = a.get_actor_forward_vector()
    return None, math.degrees(math.atan2(-f.y, -f.x))


def controle_blocage():
    a, c, l0 = etat["bloc"]
    log("passant devant le promeneur : déplacement en 2 s =", round(l0.distance(c.get_world_location())), "cm (proche de 0 s'il s'arrête)")


def tick(dt):
    try:
        tick_interne(dt)
    except Exception:
        import traceback
        etat["erreurs"] = etat.get("erreurs", 0) + 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if etat["erreurs"] >= 3:
            etat["phase"] = "fin"


def tick_interne(dt):
    e = etat
    now = time.time()
    if e["phase"] == "debut":
        LES.editor_set_game_view(True)
        e.update(phase="shaders", t=now)
        log("attente des shaders", PREMIER, "s")
    elif e["phase"] == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            e.update(phase="jeu", t=now)
            log("jeu demandé")
    elif e["phase"] == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 20:
            e.update(i=0, phase="place", t=now)
            teleporte(LIEUX[0])
            log("jeu démarré ;", LIEUX[0])
    elif e["phase"] == "place":
        teleporte(LIEUX[e["i"]])
        if now - e["t"] > ATTENTE:
            if not e["controle"]:
                controle_debut()
                e.update(phase="controle", t=now)
            else:
                e.update(phase="mesure", t=now, dts=[])
    elif e["phase"] == "controle":
        if now - e["t"] > 3:
            controle_fin()
            e.update(phase="controle2", t=now)
    elif e["phase"] == "controle2":
        if now - e["t"] > 2:
            controle_blocage()
            e.update(controle=True, phase="diag" if ENV.get("VC_DIAG") else "place", t=now)
    elif e["phase"] == "diag":
        if "diag" not in e:
            e["diag"] = diag_figurant()
        if e["diag"]:
            yaw = e["diag"][1]
            unreal.GameplayStatics.get_player_controller(monde(), 0).set_control_rotation(unreal.Rotator(0, -3, yaw))
            if now - e["t"] > 8:
                e["fichier"] = SHOTS / "foule_proche.png"
                if e["fichier"].exists():
                    e["fichier"].unlink()
                unreal.AutomationLibrary.take_high_res_screenshot(1280, 720, "foule_proche.png")
                e.update(phase="ecriture_diag", t=now)
        else:
            e.update(phase="place", t=now)
    elif e["phase"] == "ecriture_diag":
        f = e["fichier"]
        if (f.exists() and f.stat().st_size > 0 and now - e["t"] > 3) or now - e["t"] > 60:
            import shutil
            if f.exists():
                shutil.copyfile(f, SORTIE / f.name)
            log("capture diag", "ok" if f.exists() else "ABSENTE")
            pion().set_actor_hidden_in_game(False)
            e.update(phase="place", t=now)
    elif e["phase"] == "mesure":
        teleporte(LIEUX[e["i"]]) if len(e["dts"]) < 2 else None
        e["dts"].append(dt)
        if now - e["t"] > MESURE:
            d = sorted(e["dts"])
            r = {"images_par_s": round(len(d) / sum(d), 1), "mediane_ms": round(1000 * d[len(d) // 2], 1), "p95_ms": round(1000 * d[int(len(d) * .95)], 1), "images": len(d)}
            e["mesures"][LIEUX[e["i"]]] = r
            log("mesure", LIEUX[e["i"]], r)
            f = SHOTS / f"foule_{LIEUX[e['i']]}.png"
            if f.exists():
                f.unlink()
            w, h = RES.lower().split("x")
            unreal.AutomationLibrary.take_high_res_screenshot(int(w), int(h), f"foule_{LIEUX[e['i']]}.png")
            e.update(phase="ecriture", t=now, fichier=f)
    elif e["phase"] == "ecriture":
        f = e["fichier"]
        if (f.exists() and f.stat().st_size > 0 and now - e["t"] > 3) or now - e["t"] > 60:
            if f.exists():
                import shutil
                shutil.copyfile(f, SORTIE / f.name)
            log("capture", "ok" if f.exists() else "ABSENTE", f)
            e["i"] += 1
            if e["i"] >= len(LIEUX):
                e["phase"] = "fin"
            else:
                e.update(phase="place", t=now)
    elif e["phase"] == "fin":
        unreal.unregister_slate_post_tick_callback(handle)
        (SORTIE / "foule_mesures.json").write_text(json.dumps(e["mesures"], indent=1), encoding="utf-8")
        log("terminé", e["mesures"])
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(tick)
