"""Règle la précision de position Nanite des maillages uniques de /Game/Ville/Meshes (VC_REGEX : noms SM_..., VC_PREC : entier, défaut 6 = 1/64 cm).
Pourquoi : les couches de sol (usure, salissures) sont à 1 à 4 mm au-dessus de la chaussée ; avec la précision « auto », Nanite arrondit
les sommets de ces grands maillages au centimètre et les couches se confondent (mosaïque de couleurs au sol)."""
import os
import re
import unreal

EAL = unreal.EditorAssetLibrary
rx = re.compile(os.environ.get("VC_REGEX") or r".")
prec = int(os.environ.get("VC_PREC") or 6)
n = 0
for chemin in EAL.list_assets("/Game/Ville/Meshes", recursive=True, include_folder=False):
    nom = chemin.rsplit("/", 1)[-1].split(".")[0]
    if not rx.search(nom):
        continue
    m = unreal.load_asset(chemin)
    if not isinstance(m, unreal.StaticMesh):
        continue
    ns = m.get_editor_property("nanite_settings")
    avant = ns.get_editor_property("position_precision")
    if avant == prec:
        continue
    ns.set_editor_property("position_precision", prec)
    m.set_editor_property("nanite_settings", ns)
    EAL.save_loaded_asset(m)
    n += 1
    if n <= 3:
        print("[precision]", nom, avant, "->", prec, flush=True)
print("[precision]", n, "maillages", flush=True)
