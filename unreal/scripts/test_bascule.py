"""Essai de la bascule jour / nuit en jeu : lance le jeu dans l'éditeur, exécute la commande de la touche N deux fois (nuit puis jour), relève MPC_Ville.Nuit
et le nombre de lampes allumées dans le monde du jeu (lignes « [test_bascule] » du journal), puis quitte. Lancer comme capture.py (-ExecCmds="py ...")."""
import time

import unreal

UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
etat = {"phase": 0, "t": time.time(), "h": None}
CMD = "py E:/Cities/CityGame/unreal/scripts/bascule_nuit.py"


def log(*a):
    unreal.log("[test_bascule] " + " ".join(str(x) for x in a))


def releve(m):
    mpc = unreal.load_asset("/Game/Ville/Materiaux/MPC_Ville")
    nuit = unreal.MaterialLibrary.get_scalar_parameter_value(m, mpc, "Nuit")
    on = sum(1 for a in unreal.GameplayStatics.get_all_actors_with_tag(m, "LampeNuit") if a.get_component_by_class(unreal.PointLightComponent).is_visible())
    return nuit, on


def tick(dt):
    dtm = time.time() - etat["t"]
    m = UES.get_game_world()
    if etat["phase"] == 0 and dtm > 60:
        LES.editor_request_begin_play()
        etat.update(phase=1, t=time.time())
    elif etat["phase"] == 1 and m is not None and dtm > 40:
        log("jeu démarré ; départ :", releve(m))
        unreal.SystemLibrary.execute_console_command(m, CMD)
        etat.update(phase=2, t=time.time())
    elif etat["phase"] == 2 and dtm > 10:
        log("après la commande 1 (nuit attendue) :", releve(m))
        unreal.SystemLibrary.execute_console_command(m, CMD)
        etat.update(phase=3, t=time.time())
    elif etat["phase"] == 3 and dtm > 10:
        log("après la commande 2 (jour attendu) :", releve(m))
        etat.update(phase=4)
        unreal.SystemLibrary.execute_console_command(m, "quit")
        unreal.unregister_slate_post_tick_callback(h)


h = unreal.register_slate_post_tick_callback(tick)
