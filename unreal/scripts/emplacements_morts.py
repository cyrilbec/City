"""Passe unique (22/12) : maillages déjà importés dont un emplacement de matériau sans triangle porte une vitre translucide, et vantaux vitrés sans Nanite.
UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/emplacements_morts.py -nullrhi -unattended"""
import os
import sys
from pathlib import Path

import unreal

os.environ.setdefault("VC_ETAPES", "rien")
EAL, AR = unreal.EditorAssetLibrary, unreal.AssetRegistryHelpers.get_asset_registry()
AR.search_all_assets(True)
S = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.get_default_object(unreal.StaticMeshEditorSubsystem)      # None en ligne de commande
n = {"libérés": 0, "sans Nanite": 0}
for dossier in ("/Game/Ville/Modules", "/Game/Ville/Portes"):
    for a in AR.get_assets_by_path(dossier, recursive=True):
        nom = str(a.asset_name)
        if str(a.asset_class_path.asset_name) != "StaticMesh":
            continue
        porte = "porte" in nom
        if not porte and not EAL.does_asset_exist(f"{a.package_name}__verre"):
            continue
        m = a.get_asset()
        utiles = {S.get_lod_material_slot(m, 0, k) for k in range(m.get_num_sections(0))}
        noms = [str(s.material_slot_name) for s in m.get_editor_property("static_materials")]
        morts = [i for i in range(len(noms)) if i not in utiles]
        change = False
        if utiles and morts:
            for i in morts:
                m.set_material(i, m.get_material(min(utiles)))
            n["libérés"] += 1
            change = True
        ns = m.get_editor_property("nanite_settings")
        if porte and ns.get_editor_property("enabled") and any("glass" in noms[i] or "verre" in noms[i] for i in utiles):
            ns.set_editor_property("enabled", False)
            S.set_nanite_settings(m, ns, True)
            n["sans Nanite"] += 1
            change = True
        if change:
            EAL.save_loaded_asset(m)
unreal.log_warning(f"VC emplacements : {n}")
