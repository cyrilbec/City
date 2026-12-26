"""Exporte en FBX le mannequin d'Unreal (Manny) et ses animations « Rifle », base des gestes recalés par `blender/armes_base.py`.

Se lance sur une copie isolée du dossier `Content/Characters/Mannequins` (jamais sur le projet du jeu) :

    UnrealEditor-Cmd.exe out/pilote_carabine/Export/Export.uproject -run=pythonscript -script=tools/armes_base_unreal.py -nullrhi -unattended

Écrit out/pilote_carabine/base/*.fbx. Contenu d'Epic : à n'utiliser que dans un jeu Unreal."""
from pathlib import Path

import unreal

SORTIE = Path(__file__).resolve().parent.parent / "out" / "pilote_carabine" / "base"
ANIMS = "/Game/Characters/Mannequins/Anims/Rifle/"
CLIPS = ["../Unarmed/Walk/MF_Unarmed_Walk_Fwd", "MF_Rifle_Idle_ADS", "MM_Rifle_Fire", "MM_Rifle_Reload", "MM_Rifle_Equip", "Walk/MF_Rifle_Walk_Fwd"]


def exporte(objet, fichier, exporteur):
    options = unreal.FbxExportOption()
    options.set_editor_property("export_preview_mesh", False)
    options.set_editor_property("level_of_detail", False)
    options.set_editor_property("collision", False)
    t = unreal.AssetExportTask()
    t.set_editor_property("object", objet)
    t.set_editor_property("filename", str(fichier))
    t.set_editor_property("automated", True)
    t.set_editor_property("prompt", False)
    t.set_editor_property("replace_identical", True)
    t.set_editor_property("options", options)
    t.set_editor_property("exporter", exporteur)
    ok = unreal.Exporter.run_asset_export_task(t)
    unreal.log_warning(f"BASE {'ecrit' if ok else 'ECHEC'} {fichier.name}")


SORTIE.mkdir(parents=True, exist_ok=True)
unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game"], True)
exporte(unreal.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"), SORTIE / "SKM_Manny.fbx", unreal.SkeletalMeshExporterFBX())
for clip in CLIPS:
    anim = unreal.load_asset("/Game/Characters/Mannequins/Anims/Unarmed/Walk/" + clip.split("/")[-1] if clip.startswith("..") else ANIMS + clip)
    if not anim:
        unreal.log_warning(f"BASE absent {clip}")
        continue
    exporte(anim, SORTIE / (clip.split("/")[-1] + ".fbx"), unreal.AnimSequenceExporterFBX())
