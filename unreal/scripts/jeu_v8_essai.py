"""Essai de V8 : règle des paramètres d'une instance de matériau dans l'éditeur (en mémoire, rien n'est enregistré) puis lance jeu_v3b.py (captures en jeu).
Variables : VC_MI_ASSET (défaut /Game/Ville/Materiaux/MI_paint), VC_MI="Param=valeur,..." (scalaires), et celles de jeu_v3b.py (VC_VUES_JSON, VC_ETIQ, VC_SORTIE...)."""
import os
import runpy
from pathlib import Path

import unreal

mi = unreal.load_asset(os.environ.get("VC_MI_ASSET") or "/Game/Ville/Materiaux/MI_paint")
for kv in (os.environ.get("VC_MI") or "").split(","):
    if "=" in kv:
        k, v = kv.split("=")
        unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi, k.strip(), float(v))
        unreal.log_warning(f"[jeu_v8_essai] {k.strip()} = {v}")
runpy.run_path(str(Path(__file__).with_name("jeu_v3b.py")), run_name="__main__")
