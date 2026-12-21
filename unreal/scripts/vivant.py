"""Quartier vivant (chantier M7, voir docs/UNREAL.md, « Quartier vivant (chantier M7) »).

Le comportement est en C++ (greffon VCFoule : VCVivant.cpp, VCRegard.cpp) ; ce script ne fait que préparer les animations qu'il joue.

    VC_M7=anims  UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/vivant.py -nullrhi -unattended -DisablePlugins=VCReglages

`anims` : importe dans /Game/Passants/Animations/<F|M> les clips Rocketbox de `passants.json` qui manquent encore (gestes de parole et
d'écoute `gestic_*`, signes de la main `wave_01`, `wave_02`...), avec la même conduite que foule.py (échelle de la piste root corrigée).
Rien du niveau n'est touché ; les clips déjà importés ne sont pas refaits. Écrit la liste des clips et leur durée dans
out/vieux_carre/unreal/captures/m7_vivant/m7_clips.json.

`metiers` (serveurs, livreurs, balayeurs ; avant l'étape `foule`, sous-étape `placer`) : importe les objets des métiers modelés par
tools/export_accessoires.py (plateau, verre, diable, cartons, balai, chariot) en `/Game/Passants/Metiers/SM_<nom>`, à l'échelle 1 (ils ne sont
pas attachés à un os : VCMetiers.cpp les place dans le monde), et les serveurs à tablier de tools/export_tabliers.py en
`/Game/Passants/Personnages/<qui>/SKM_<qui>_vtablier` (squelette commun, matériaux du personnage, tablier de couleur unie).
`VC_FORCE_METIERS=1` : les refait.
"""
import json
import os
import sys
from pathlib import Path

import unreal

PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
import foule  # noqa: E402  (ses étapes ne se lancent pas à l'import)

SOUS = [e for e in (os.environ.get("VC_M7") or "anims").split(",") if e]
SORTIE = RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "m7_vivant"
VOULUS = ("gestic_", "wave_", "discussion", "idle_")


def log(*a):
    unreal.log_warning("[vivant] " + " ".join(str(x) for x in a))


def etape_anims():
    inv = foule.lit_json(foule.PASS / "passants.json")
    avant = {s: sum(1 for n in inv["clips"][s] if unreal.EditorAssetLibrary.does_asset_exist(f"{foule.P}/Animations/{s}/A_{s}_{n}")) for s in "FM"}
    foule.importe_animations(inv)
    bilan = {"avant": avant, "clips": {}}
    for s in "FM":
        for n in sorted(inv["clips"][s]):
            if not n.startswith(VOULUS):
                continue
            chemin = f"{foule.P}/Animations/{s}/A_{s}_{n}"
            if not unreal.EditorAssetLibrary.does_asset_exist(chemin):
                bilan["clips"][f"{s}/{n}"] = None
                continue
            a = unreal.load_asset(chemin)
            bilan["clips"][f"{s}/{n}"] = round(a.get_play_length(), 2)
    bilan["apres"] = {s: sum(1 for n in inv["clips"][s] if unreal.EditorAssetLibrary.does_asset_exist(f"{foule.P}/Animations/{s}/A_{s}_{n}")) for s in "FM"}
    SORTIE.mkdir(parents=True, exist_ok=True)
    (SORTIE / "m7_clips.json").write_text(json.dumps(bilan, ensure_ascii=False, indent=1), encoding="utf-8")
    log("clips : avant", avant, "après", bilan["apres"])


METIERS_OBJETS = ("plateau", "verre", "diable", "cartons", "balai", "chariot")
SERVEURS = ("Male_Adult_14", "Male_Adult_16", "Female_Adult_01", "Female_Adult_15")


def etape_metiers():
    EAL = unreal.EditorAssetLibrary
    force = os.environ.get("VC_FORCE_METIERS") == "1"
    dossier = foule.PASS / "Accessoires"
    maitre = foule.maitre_accessoire()
    mats = {"clothc": foule.instance("MI_Acc_Tissu", maitre, {"Rugosite": .85, "Metal": 0.0}),
            "acc_mat": foule.instance("MI_Acc_Mat", maitre, {"Rugosite": .6, "Metal": 0.0}),
            "acc_laiton": foule.instance("MI_Acc_Laiton", maitre, {"Rugosite": .25, "Metal": 1.0}),
            "acc_cuir": foule.instance("MI_Acc_Cuir", maitre, {"Rugosite": .5, "Metal": 0.0})}
    ui = unreal.FbxImportUI()
    for k, v in (("import_mesh", True), ("import_textures", False), ("import_materials", False), ("import_as_skeletal", False),
                 ("import_animations", False), ("automated_import_should_detect_type", False)):
        ui.set_editor_property(k, v)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    d = ui.static_mesh_import_data
    for k, v in (("build_nanite", False), ("generate_lightmap_u_vs", False), ("auto_generate_collision", False), ("combine_meshes", True),
                 ("convert_scene", True), ("convert_scene_unit", True), ("import_uniform_scale", 1.0)):
        d.set_editor_property(k, v)
    d.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
    bilan = {"objets": {}, "tabliers": {}}
    for nom in METIERS_OBJETS:
        f = dossier / f"{nom}.fbx"
        chemin = f"{foule.P}/Metiers/SM_{nom}"
        if not f.exists():
            log("objet absent :", f, "(blender -b -P tools/export_accessoires.py)")
            continue
        if EAL.does_asset_exist(chemin) and force:
            EAL.delete_asset(chemin)
        if not EAL.does_asset_exist(chemin):
            t = foule.tache(f, f"{foule.P}/Metiers", f"SM_{nom}", ui, unreal.FbxFactory())
            foule.AT.import_asset_tasks([t])
        mesh = unreal.load_asset(chemin)
        if not isinstance(mesh, unreal.StaticMesh):
            log("ÉCHEC import", nom)
            continue
        for i, st in enumerate(mesh.get_editor_property("static_materials")):
            mi = mats.get(str(st.material_slot_name))
            if mi:
                mesh.set_material(i, mi)
        EAL.save_loaded_asset(mesh)
        b = mesh.get_bounding_box()
        bilan["objets"][nom] = [round(b.max.x - b.min.x), round(b.max.y - b.min.y), round(b.max.z - b.min.z)]
    inv = foule.lit_json(foule.PASS / "passants.json")
    maitres = {"peau": foule.maitre_passant("M_Passant"), "cheveux": foule.maitre_passant("M_Passant_Cheveux", masque=True),
               "uni": foule.maitre_passant("M_Passant_Uni", uni=True)}
    for who in SERVEURS:
        p = next((q for q in inv["personnages"] if q["personnage"] == who and q["variante"] == 0), None)
        f = foule.PASS / "Personnages" / who / f"SK_{who}_tablier.fbx"
        if p is None or not f.exists():
            log("tablier absent :", f, "(blender -b -P tools/export_tabliers.py)")
            continue
        chemin = f"{foule.P}/Personnages/{who}/SKM_{who}_vtablier"
        if EAL.does_asset_exist(chemin) and force:
            EAL.delete_asset(chemin)
        if not EAL.does_asset_exist(chemin):
            q = dict(p, variante="tablier", fichier=f"Personnages/{who}/SK_{who}_tablier.fbx")
            mesh = foule.importe_personnage(inv, q, False)
            if mesh is None:
                continue
            foule.affecte(mesh, foule.materiaux_personnage(who, foule.importe_textures(who), maitres), maitres)
            EAL.save_loaded_asset(mesh)
        mesh = unreal.load_asset(chemin)
        bilan["tabliers"][who] = mesh is not None and str(mesh.get_editor_property("skeleton").get_name())
    SORTIE_M = RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "m7_metiers"
    SORTIE_M.mkdir(parents=True, exist_ok=True)
    (SORTIE_M / "m7_metiers_assets.json").write_text(json.dumps(bilan, ensure_ascii=False, indent=1), encoding="utf-8")
    log("métiers :", bilan)


if "anims" in SOUS:
    etape_anims()
if "metiers" in SOUS:
    etape_metiers()
log("terminé")
