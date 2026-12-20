"""Captures du relief réel (V13) : comme jeu_v3b.py, avec des variables de console posées avant le jeu.
    VC_CVARS="r.Nanite.Tessellation 0;..." : sert à refaire une image « sans relief » avec le même matériau (équivalent de l'avant) ;
    VC_MIS (voir plus bas), VC_ETIQ, VC_VUES_JSON, VC_SORTIE comme jeu_v3b.py (vues de départ : jeu_relief_vues.json). Deux verrous (voir docs/UNREAL.md)."""
import os
import runpy
from pathlib import Path

import unreal

for c in (os.environ.get("VC_CVARS") or "").split(";"):
    if c.strip():
        unreal.SystemLibrary.execute_console_command(None, c.strip())
        unreal.log_warning("[jeu_relief] " + c.strip())
for bloc in (os.environ.get("VC_MIS") or "").split(";"):          # VC_MIS="MI_brick:Profondeur=24,DispHaut=0.9;MI_roof:Profondeur=24" : réglages d'instances en mémoire (essais d'amplitude), rien n'est enregistré
    if ":" in bloc:
        nom, kvs = bloc.split(":", 1)
        mi = unreal.load_asset("/Game/Ville/Materiaux/" + nom.strip())
        for kv in kvs.split(","):
            k, v = kv.split("=")
            unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi, k.strip(), float(v))
            unreal.log_warning(f"[jeu_relief] {nom} {k.strip()} = {v}")
for bloc in (os.environ.get("VC_MIO") or "").split(";"):          # VC_MIO="MI_brick:35,1" : surcharge en mémoire de DisplacementScaling (magnitude cm, centre) d'une instance (essai d'amplitude)
    if ":" in bloc:
        nom, mc = bloc.split(":", 1)
        mi = unreal.load_asset("/Game/Ville/Materiaux/" + nom.strip())
        mag, cen = (float(x) for x in mc.split(","))
        bpo = mi.get_editor_property("base_property_overrides")
        bpo.set_editor_property("override_displacement_scaling", True)
        ds = bpo.get_editor_property("displacement_scaling")
        ds.set_editor_property("magnitude", mag)
        ds.set_editor_property("center", cen)
        bpo.set_editor_property("displacement_scaling", ds)
        mi.set_editor_property("base_property_overrides", bpo)
        unreal.log_warning(f"[jeu_relief] {nom} displacement_scaling {mag} {cen}")
runpy.run_path(str(Path(__file__).with_name("jeu_v3b.py")), run_name="__main__")
