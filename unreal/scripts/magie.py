"""Scènes animées : matières et maillages de /Game/Magie (maillages de tools/magie_mesh.py, sons de tools/magie_sons.py).

    UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/magie.py -AllowCommandletRendering
Léger et rejouable : quelques secondes d'import.
"""
import sys
from pathlib import Path

import unreal

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
from graphe_mat import ECHECS, Graphe  # noqa: E402

JEU = "/Game/Magie"
EAL, MEL, AT = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools()


def log(*a):
    unreal.log_warning("[magie] " + " ".join(map(str, a)))


def matiere(nom, lueur):
    ch = f"{JEU}/{nom}"
    m = unreal.load_asset(ch) if EAL.does_asset_exist(ch) else AT.create_asset(nom, JEU, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    g = Graphe(m)
    vc = g.n("VertexColor")
    from graphe_mat import X
    c = X(g, vc)
    if lueur:
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        g.sortie("emis", c.rgb * g.sp("Force", 14.0))
    else:
        g.sortie("base", c.rgb)
        g.sortie("rug", g.sp("Rugosite", .75))
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def instance(nom, parent, **q):
    ch = f"{JEU}/{nom}"
    mi = unreal.load_asset(ch) if EAL.does_asset_exist(ch) else AT.create_asset(nom, JEU, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    for k, v in q.items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    return mi


def main():
    lueur, peint = matiere("M_Lueur", True), matiere("M_Peint", False)
    ampoule = instance("MI_Ampoule", lueur, Force=95.)
    src = (RACINE / "unreal" / "scripts" / "importer.py").read_text(encoding="utf-8")
    esp = {"unreal": unreal}
    exec(src[src.index("def options_fbx"):src.index("def import_fbx_propre")], esp)
    for f in sorted((RACINE / "out" / "magie" / "fbx").glob("*.fbx")):
        o = esp["options_fbx"]()
        o.static_mesh_import_data.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
        t = unreal.AssetImportTask()
        for k, v in dict(filename=str(f), destination_path=JEU, destination_name="SM_" + f.stem, automated=True, save=False, replace_existing=True, replace_existing_settings=True, factory=unreal.FbxFactory(), options=o).items():
            setattr(t, k, v)
        AT.import_asset_tasks([t])
        m = unreal.load_asset(f"{JEU}/SM_{f.stem}")
        neufs = []
        for s in m.get_editor_property("static_materials"):
            k = str(s.get_editor_property("imported_material_slot_name"))
            s.set_editor_property("material_interface", (ampoule if f.stem == "ampoule" else lueur) if "lueur" in k else peint)
            neufs.append(s)
        m.set_editor_property("static_materials", neufs)
        ns = m.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        m.set_editor_property("nanite_settings", ns)
        EAL.save_loaded_asset(m)
        log(f.stem, m.get_num_triangles(0), "triangles", [str(s.get_editor_property("imported_material_slot_name")) for s in neufs])
    for f in sorted((RACINE / "assets" / "sons" / "magie").glob("*.wav")):
        t = unreal.AssetImportTask()
        for k, v in dict(filename=str(f), destination_path="/Game/Sons", destination_name=f.stem, automated=True, save=False, replace_existing=True).items():
            setattr(t, k, v)
        AT.import_asset_tasks([t])
        a = unreal.load_asset(f"/Game/Sons/{f.stem}")
        a.set_editor_property("looping", True)
        EAL.save_loaded_asset(a)
        log("son", f.stem)
    if ECHECS:
        log("échecs :", ECHECS[:5])


main()
