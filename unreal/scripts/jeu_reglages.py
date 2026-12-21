"""Essai EN JEU (dans l'éditeur) du menu de réglages (greffon VCReglages) : images/s et captures par lieu et par réglage, puis le menu à l'écran.
Deux verrous (voir docs/UNREAL.md, « Pour les agents suivants »). Lancement :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900 -nosplash -NoLoadingScreen
        "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_reglages.py"
Variables : VC_PREMIER (s avant le jeu, 60), VC_POSE (s de repos après un changement, 8), VC_MESURE (s de mesure, 8), VC_LIEUX (F5,F6,F12),
VC_SORTIE (défaut out/vieux_carre/unreal/captures/reglages). Écrit mesures.json et une capture par lieu et réglage ; quitte l'éditeur à la fin.
Le fichier Saved/VCReglages.json du joueur est mis de côté pendant l'essai puis remis.
"""
import json
import os
import shutil
import statistics
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
SORTIE = Path(ENV.get("VC_SORTIE") or PROJET.parent.parent / "out" / "vieux_carre" / "unreal" / "captures" / "reglages")
SORTIE.mkdir(parents=True, exist_ok=True)
PREMIER = float(ENV.get("VC_PREMIER") or 60)
POSE = float(ENV.get("VC_POSE") or 8)
MESURE = float(ENV.get("VC_MESURE") or 8)
LIEUX = (ENV.get("VC_LIEUX") or "F5,F6,F12").split(",")
NOMS_LIEUX = {"F5": "bourbon", "F6": "jackson", "F7": "nef", "F12": "portail"}
SAUVE = PROJET / "Saved" / "VCReglages.json"
MIS_DE_COTE = PROJET / "Saved" / "VCReglages.json.essai"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)

# Réglages essayés : (nom, préréglage, réglages en plus)
OBJETS_BALADE = {"obj_detritus": 2500, "obj_petits": 5000, "obj_plantes": 6000, "obj_figurants": 8000, "obj_mobilier": 15000,
                 "ombre_petits": 0, "ombre_plantes": 0, "lampe_distance": 15000, "lampe_ombres": 3000}
CONFIGS_JOUR = [("qualite", 1, {}), ("qualite_objets", 1, OBJETS_BALADE), ("balade", 0, {}), ("balade_logiciel", 0, {"hwrt": 0}), ("photo", 2, {})]
CONFIGS_NUIT = [("nuit_qualite", 1, {}), ("nuit_qualite_lampes", 1, {"lampe_distance": 15000, "lampe_ombres": 3000}), ("nuit_balade", 0, {})]

etat = {"phase": "debut", "t": time.time()}
J = {"debut": time.strftime("%Y-%m-%d %H:%M:%S"), "mesures": [], "bilan": None, "menu": {}}


def log(*a):
    unreal.log_warning("[jeu_reglages] " + " ".join(str(x) for x in a))


def ss():
    return unreal.VCReglagesSousSysteme.obtenir(UES.get_game_world())


def suite(p, **k):
    etat.update(phase=p, t=time.time(), **k)


def appliquer(preset, extra):
    s = ss()
    s.preset(preset)
    for k, v in extra.items():
        if not s.regler(k, float(v)):
            log("réglage inconnu", k)


def plan():
    """Liste des étapes : (lieu, touche N avant, configuration)."""
    p = []
    for lieu in LIEUX:
        for c in CONFIGS_JOUR:
            p.append((lieu, False, c))
    p.append((LIEUX[0], True, CONFIGS_NUIT[0]))
    for c in CONFIGS_NUIT[1:]:
        p.append((LIEUX[0], False, c))
    return p


def tick(dt):
    try:
        tick_interne(dt)
    except Exception:
        import traceback
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        etat["phase"] = "fin"


def tick_interne(dt):
    e, now = etat, time.time()
    ph = e["phase"]
    if ph == "debut":
        if SAUVE.exists():
            shutil.move(str(SAUVE), str(MIS_DE_COTE))
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if UES.get_game_world() is not None and now - e["t"] > 30:
            if ss() is None:
                log("ÉCHEC : sous-système VCReglages absent (greffon non chargé ?)")
                suite("fin")
                return
            suite("etape", i=0, etapes=plan(), lieu=None)
    elif ph == "etape":
        if e["i"] >= len(e["etapes"]):
            suite("menu")
            return
        lieu, nuit, (nom, preset, extra) = e["etapes"][e["i"]]
        attente = POSE
        if lieu != e["lieu"]:
            ss().simuler_touche(lieu)         # téléportation (graphe de BP_Promeneur), vol de 8 s le temps du chargement
            e["lieu"] = lieu
            attente = POSE + 14
        if nuit:
            ss().simuler_touche("N")
            attente = max(attente, POSE + 6)
        appliquer(preset, extra)
        log("étape", e["i"], NOMS_LIEUX.get(lieu, lieu), nom)
        suite("pose", attente=attente)
    elif ph == "pose":
        if now - e["t"] > e["attente"]:
            suite("mesure", dts=[], gpus=[])
    elif ph == "mesure":
        e["dts"].append(dt * 1000.0)
        e["gpus"].append(ss().gpu_ms())
        if now - e["t"] > MESURE:
            lieu, nuit, (nom, preset, extra) = e["etapes"][e["i"]]
            d = sorted(e["dts"])
            m = {"lieu": NOMS_LIEUX.get(lieu, lieu), "config": nom, "images": len(d),
                 "mediane_ms": round(statistics.median(d), 2), "p95_ms": round(d[int(0.95 * (len(d) - 1))], 2),
                 "ips": round(1000.0 / statistics.median(d), 1), "gpu_ms": round(statistics.median(e["gpus"]), 2),
                 "etat": json.loads(ss().etat_json())}
            J["mesures"].append(m)
            if e["i"] == 0:
                J["bilan"] = ss().bilan()                  # après l'installation du sous-système et le chargement des cases
                log("bilan", J["bilan"])
            log("mesure", m["lieu"], nom, m["ips"], "i/s, médiane", m["mediane_ms"], "ms, p95", m["p95_ms"], "ms, carte", m["gpu_ms"], "ms")
            f = SORTIE / f"{m['lieu']}_{nom}.png"
            log("capture", f.name, ss().capture_ecran(str(f)))
            e["i"] += 1
            suite("etape")
    elif ph == "menu":
        # le menu par la vraie touche O, une ligne plus bas, un cran à droite (préréglage -> ...), capture, puis fermeture par O
        s = ss()
        s.preset(1)
        s.simuler_touche("O")
        suite("menu1")
    elif ph == "menu1":
        if now - e["t"] > 2:
            s = ss()
            J["menu"]["capture_ouvert"] = bool(s.capture_ecran(str(SORTIE / "menu_ouvert.png")))
            for _ in range(3):
                s.simuler_touche("Down")
            s.simuler_touche("Left")              # échelle de rendu : 67 % -> 58 %
            suite("menu2")
    elif ph == "menu2":
        if now - e["t"] > 2:
            s = ss()
            J["menu"]["apres_gauche"] = json.loads(s.etat_json())
            J["menu"]["capture_change"] = bool(s.capture_ecran(str(SORTIE / "menu_change.png")))
            for _ in range(30):
                s.simuler_touche("Down")
            J["menu"]["capture_bas"] = bool(s.capture_ecran(str(SORTIE / "menu_bas.png")))
            s.simuler_touche("O")
            suite("menu3")
    elif ph == "menu3":
        if now - e["t"] > 2:
            J["menu"]["fichier_ecrit"] = SAUVE.exists()
            J["menu"]["capture_ferme"] = bool(ss().capture_ecran(str(SORTIE / "menu_ferme.png")))
            log("menu", json.dumps({k: v for k, v in J["menu"].items() if k != "apres_gauche"}), "échelle après Gauche :",
                J["menu"]["apres_gauche"].get("echelle"))
            suite("fin")
    elif ph == "fin":
        J["fin"] = time.strftime("%Y-%m-%d %H:%M:%S")
        (SORTIE / "mesures.json").write_text(json.dumps(J, ensure_ascii=False, indent=1), encoding="utf-8")
        if SAUVE.exists():
            SAUVE.unlink()
        if MIS_DE_COTE.exists():
            shutil.move(str(MIS_DE_COTE), str(SAUVE))
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(tick)
