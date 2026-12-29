"""Cale un MetaHuman (tête seule) sur une tête TRELLIS préparée par tools/perso/portrait_mh.py. Calcul local : rien n'est envoyé
au service d'Epic (le rig, lui, le sera, avec l'accord de l'utilisateur).

    VC_TETE_DOSSIER=<dossier> VC_TETE_NOM=Abel UnrealEditor.exe <projet> -RenderOffScreen -unattended -nosplash "-ExecCmds=py .../tete_mh.py"

Écrit /Game/<Nom>/Tete/SM_Tete, /Game/<Nom>/MHC_<Nom>, et exporte la tête calée en FBX dans le dossier (pour comparer)."""
import json
import os
import sys
import traceback
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
DOSSIER = Path(os.environ["VC_TETE_DOSSIER"])
NOM = os.environ.get("VC_TETE_NOM") or "Abel"
RACINE_UE = f"/Game/{NOM}"
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
AR = unreal.AssetRegistryHelpers.get_asset_registry()


def log(*a):
    unreal.log_warning("[tete_mh] " + " ".join(str(x) for x in a))


def importe(fichier, nom="SM_Tete"):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = str(DOSSIER / fichier), RACINE_UE + "/Tete", nom
    t.automated, t.replace_existing, t.save = True, True, True
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_as_skeletal, o.import_materials, o.import_textures = True, False, False, False
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    o.static_mesh_import_data.combine_meshes = True
    o.static_mesh_import_data.build_nanite = False
    t.options = o
    AT.import_asset_tasks([t])
    m = unreal.load_asset(RACINE_UE + "/Tete/" + nom)
    b = m.get_bounding_box()
    log("maillage importé, boîte :", b.min, b.max)
    return m


def cale(maillage):
    cam = json.loads((DOSSIER / "camera.json").read_text(encoding="utf-8"))
    sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
    taille, pixels = unreal.PromotedFrameUtils.get_promoted_frame_as_pixel_array_from_disk(str(DOSSIER / "portrait.png"))
    r = sub.track_face_landmarks_from_image(pixels, taille.x, taille.y)
    if isinstance(r, tuple) and len(r) == 1:
        r = r[0]
    if not r or not hasattr(r, "items"):
        raise RuntimeError("aucun repère de visage détecté (yeux ouverts ? visage de face ?)")
    log("repères :", len(r), "courbes")
    sommets, indices, *_ = sub.get_mesh_data_for_conforming(maillage)
    log("cible :", len(sommets), "sommets", len(indices) // 3, "triangles")

    nom = f"MHC_{NOM}"
    chemin = f"{RACINE_UE}/{nom}"
    if EAL.does_asset_exist(chemin):
        EAL.delete_asset(chemin)                          # personnage non riggé, refait à chaque essai
    c = AT.create_asset(nom, RACINE_UE, unreal.MetaHumanCharacter, unreal.new_object(type=unreal.MetaHumanCharacterFactoryNew))
    if not sub.try_add_object_to_edit(c):
        raise RuntimeError("personnage impossible à ouvrir")
    try:
        p = unreal.ConformTargetParams()
        cible = p.conform_target_mesh
        cible.target_parts_type = unreal.TargetPartsType.HEAD_ONLY
        cible.head_vertices, cible.head_vertex_indices = sommets, indices
        p.conform_target_mesh = cible
        p.auto_solve = True
        reglages = p.body_conform_solve_settings
        reglages.pipeline_name = "head_only"              # sans ce nom : « Failed to find pipeline »
        p.body_conform_solve_settings = reglages
        vue = unreal.MinimalViewInfo()
        x, y, z = cam["position_cm"]
        vue.location = unreal.Vector(x, y, z)
        vue.rotation = unreal.Rotator(pitch=0.0, yaw=cam["lacet_deg"], roll=0.0)
        vue.fov = cam["fov_deg"]
        vue.aspect_ratio = 1.0
        vue.projection_mode = unreal.CameraProjectionMode.PERSPECTIVE
        p.curve_tracking_points, p.camera_view_info, p.image_size = r, vue, taille   # sans eux : visage informe
        cle = unreal.MetaHumanCharacterTargetMeshKey()
        cle.head_mesh = maillage
        if not sub.conform_to_target_meshes(c, cle, p):
            raise RuntimeError("conform_to_target_meshes a échoué")
        g = unreal.MetaHumanGeometryExportParams()
        g.project_path, g.head_skeletal_mesh, g.body_skeletal_mesh, g.full_body_skeletal_mesh = RACINE_UE + "/Modele", True, False, False
        unreal.MetaHumanCharacterExportBlueprintLibrary.export_geometry(c, g)
    finally:
        sub.remove_object_to_edit(c)
    EAL.save_loaded_asset(c)
    EAL.save_directory(RACINE_UE, True, True)
    for a in AR.get_assets_by_path(RACINE_UE + "/Modele", recursive=True):
        o = a.get_asset()
        if isinstance(o, unreal.SkeletalMesh):
            t = unreal.AssetExportTask()
            t.object, t.filename, t.automated, t.prompt, t.replace_identical = o, str(DOSSIER / f"{a.asset_name}.fbx"), True, False, True
            unreal.Exporter.run_asset_export_task(t)
            log("exporté :", a.asset_name)


def main():
    etat = {"h": None, "n": 0}

    def tick(dt):
        etat["n"] += 1
        if etat["n"] != 30:
            return
        try:
            AR.search_all_assets(True)
            for d in ("Modele", "Modele_B", "Modele_C", "Modele_D", "Modele_E", "Modele_F", "Modele_G", "Modele_H"):
                if EAL.does_directory_exist(f"{RACINE_UE}/{d}"):
                    EAL.delete_directory(f"{RACINE_UE}/{d}")          # essais du 29/12 et calage précédent
            for x in [f"MHC_{NOM}_{v}" for v in "BCDEFGH"] + ["Tete/SM_TeteLegere"]:
                if EAL.does_asset_exist(f"{RACINE_UE}/{x}"):
                    EAL.delete_asset(f"{RACINE_UE}/{x}")
            cale(importe("tete_calage.fbx"))
            log("terminé")
        except Exception:
            log("ERREUR", traceback.format_exc().replace("\n", " | "))
        unreal.unregister_slate_post_tick_callback(etat["h"])
        unreal.SystemLibrary.execute_console_command(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), "QUIT_EDITOR")

    etat["h"] = unreal.register_slate_post_tick_callback(tick)


main()
