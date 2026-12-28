"""Import des maillages FBX : les réglages, communs à tous les scripts d'import (ville, intérieurs, quartiers, socle, modèles).

    import import_maillage as IM
    IM.importe([(fichier.fbx, "/Game/Fleuve/Maillages", "SM_banc"), ...], propre=lambda chemin: True)

Ce module ne fait rien à l'import : il peut servir partout.
"""
import unreal

EAL, AT = unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()


def options_fbx(un_seul=True):
    """Une instance par tâche : un réimport remplace les options de l'instance par celles de l'asset (V12). un_seul : tout le fichier en un maillage."""
    ui = unreal.FbxImportUI()
    for k, v in (("import_mesh", True), ("import_textures", False), ("import_materials", False), ("import_as_skeletal", False), ("import_animations", False),
                 ("automated_import_should_detect_type", False), ("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)):
        ui.set_editor_property(k, v)
    regle_import_statique(ui.static_mesh_import_data, un_seul)
    return ui


def regle_import_statique(sm, un_seul=True):
    for k, v in (("build_nanite", True), ("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE), ("generate_lightmap_u_vs", False),
                 ("auto_generate_collision", False), ("combine_meshes", un_seul), ("convert_scene", True), ("convert_scene_unit", True), ("force_front_x_axis", False),
                 ("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS), ("remove_degenerates", True),
                 ("build_reversed_index_buffer", False), ("import_uniform_scale", 1.0)):
        sm.set_editor_property(k, v)


def import_fbx_propre(chemin):
    """Avant de réimporter un maillage en place (V12) : lui remet des options d'import FBX « couleurs de sommet : Replace ».
    Sur un asset existant, Unreal 5.9 ne lit pas `AssetImportTask.options` mais les options mémorisées dans l'asset (`asset_import_data`) :
    le premier réimport passe par Interchange (qui convertit ces options, couleurs lues) et laisse un `InterchangeAssetImportData` ; les suivants
    n'y trouvent pas d'options FBX, en recréent par défaut (couleurs : Ignore, celles du fichier ne sont plus lues, les anciennes restent) et les
    mémorisent. Rend vrai si l'asset a été corrigé."""
    mesh = unreal.load_asset(chemin)
    if mesh is None:
        return False
    ai = mesh.get_editor_property("asset_import_data")
    if isinstance(ai, unreal.FbxStaticMeshImportData) and ai.get_editor_property("vertex_color_import_option") == unreal.VertexColorImportOption.REPLACE:
        return False
    neuf = unreal.new_object(unreal.FbxStaticMeshImportData, outer=mesh)
    regle_import_statique(neuf)
    for i, fichier in enumerate(ai.extract_filenames() if ai else []):   # le fichier source : sans lui le réimport attend qu'on lui désigne un fichier
        neuf.scripted_add_filename(fichier, i, "")
    mesh.set_editor_property("asset_import_data", neuf)
    return True


def tache(fichier, dossier, nom, options=None):
    t = unreal.AssetImportTask()
    for k, v in dict(filename=str(fichier), destination_path=dossier, destination_name=nom, automated=True, save=False, replace_existing=True,
                     replace_existing_settings=True, factory=unreal.FbxFactory(), options=options or options_fbx()).items():
        t.set_editor_property(k, v)
    return t


def importe(liste, propre=None):
    """Importe un lot de (fichier, dossier, nom). Un maillage déjà là : `propre(nom)` vrai, réimporté en place, sinon effacé et refait ;
    sans `propre`, réimporté tel quel."""
    for _, dossier, nom in liste:
        ch = f"{dossier}/{nom}"
        if propre and EAL.does_asset_exist(ch):
            if propre(nom):
                import_fbx_propre(ch)
            else:
                EAL.delete_asset(ch)
    AT.import_asset_tasks([tache(*q) for q in liste])
