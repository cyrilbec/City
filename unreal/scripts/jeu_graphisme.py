"""Vérification EN JEU (dans l'éditeur) de la touche N et des réglages de qualité : envoie vraiment la touche (keybd_event de Windows) au jeu, relève l'état des lumières avant/après
(lignes « [jeu_graphisme] » du journal) et enregistre des captures. Même lancement que jeu_interieur.py (deux verrous, voir docs/UNREAL.md) :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900 -nosplash -NoLoadingScreen
        "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_graphisme.py"
Variables : VC_PREMIER (s avant le jeu, 60), VC_ATTENTE (s entre les étapes, 15), VC_SORTIE (défaut out/vieux_carre/unreal/captures). Quitte l'éditeur à la fin.
"""
import ctypes
import os
import shutil
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
SORTIE = Path(ENV.get("VC_SORTIE") or PROJET.parent.parent / "out" / "vieux_carre" / "unreal" / "captures")
PREMIER = float(ENV.get("VC_PREMIER") or 60)
ATTENTE = float(ENV.get("VC_ATTENTE") or 15)
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
etat = {"phase": "debut", "t": time.time(), "i": 0}
user32 = ctypes.windll.user32
ETAPES = ["jour0", "nuit", "jour1"]


def log(*a):
    unreal.log_warning("[jeu_graphisme] " + " ".join(str(x) for x in a))


def fenetre():
    """La fenêtre principale de ce processus (l'éditeur) au premier plan."""
    pid = os.getpid()
    trouvees = []
    EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def cb(h, _):
        p = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(h) and user32.GetWindowTextLengthW(h) > 0:
            trouvees.append(h)
        return True
    user32.EnumWindows(EnumProc(cb), 0)
    return trouvees


def au_premier_plan():
    for h in fenetre():
        user32.keybd_event(0x12, 0, 0, 0)
        user32.keybd_event(0x12, 0, 2, 0)                    # touche Alt : autorise SetForegroundWindow
        user32.ShowWindow(h, 9)
        user32.SetForegroundWindow(h)
    time.sleep(1.0)


def touche(vk):
    user32.keybd_event(vk, 0, 0, 0)
    time.sleep(0.15)
    user32.keybd_event(vk, 0, 2, 0)


def releve(m, nom):
    def un(cls):
        l = unreal.GameplayStatics.get_all_actors_of_class(m, cls)
        return l[0] if l else None
    s, sk, at = un(unreal.DirectionalLight), un(unreal.SkyLight), un(unreal.SkyAtmosphere)
    mpc = unreal.MaterialLibrary.get_scalar_parameter_value(m, unreal.load_asset("/Game/Ville/Materiaux/MPC_Ville"), "Nuit")
    lampes = unreal.GameplayStatics.get_all_actors_with_tag(m, "LampeNuit")
    on = sum(1 for a in lampes if a.get_component_by_class(unreal.PointLightComponent).is_visible())
    sc = s.get_component_by_class(unreal.DirectionalLightComponent) if s else None
    kc = sk.get_component_by_class(unreal.SkyLightComponent) if sk else None
    ac = at.get_component_by_class(unreal.SkyAtmosphereComponent) if at else None
    log(nom, ": MPC.Nuit", round(mpc, 2), "; lampes", on, "/", len(lampes),
        "; soleil", s and s.get_actor_rotation(), sc and round(sc.get_editor_property("intensity"), 2),
        "; ciel", kc and round(kc.get_editor_property("intensity"), 2), "; atmosphère", ac and ac.get_editor_property("sky_luminance_factor"))
    for a in unreal.GameplayStatics.get_all_actors_of_class(m, unreal.Actor):
        if a.get_actor_label() == "PP_Nuit":
            c = a.get_component_by_class(unreal.PostProcessComponent)
            log(nom, ": PP_Nuit activé", c.get_editor_property("enabled"), "priorité", c.get_editor_property("priority"))


def tick(dt):
    try:
        tick_interne()
    except Exception:
        import traceback
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        etat["phase"] = "fin"


def suite(ph):
    etat.update(phase=ph, t=time.time())


def tick_interne():
    e, now = etat, time.time()
    ph = e["phase"]
    if ph == "debut":
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if UES.get_game_world() is not None and now - e["t"] > 30:
            au_premier_plan()
            log("jeu démarré, fenêtres :", len(fenetre()))
            suite("calme")
            e["delai"] = ATTENTE
    elif ph == "calme":
        if now - e["t"] > e["delai"]:
            nom = ETAPES[e["i"]]
            m = UES.get_game_world()
            releve(m, nom)
            f = SHOTS / f"gr_{nom}.png"
            if f.exists():
                f.unlink()
            unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, f"gr_{nom}.png")
            e["fichier"] = f
            suite("ecriture")
    elif ph == "ecriture":
        f = e["fichier"]
        if (f.exists() and f.stat().st_size > 0 and now - e["t"] > 3) or now - e["t"] > 60:
            if f.exists():
                shutil.copyfile(f, SORTIE / f.name)
            e["i"] += 1
            if e["i"] < len(ETAPES):
                au_premier_plan()
                touche(0x4E)                                     # N
                log("touche N envoyée")
                e["delai"] = ATTENTE
                suite("calme")
            else:
                suite("fin")
    elif ph == "fin":
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(tick)
