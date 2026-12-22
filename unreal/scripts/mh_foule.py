"""Têtes MetaHuman pour les passants (demande du 22/12 : « je veux des personnes réelles »).

Les 29 préréglages de « MetaHuman Creator Core Data » (personnages inventés par Epic) sont copiés dans /Game/Passants/MH, leurs textures sources demandées au service
d'Epic (connexion gardée par le moteur, sinon page de connexion : c'est l'utilisateur qui se connecte), puis tête, corps, peau et coiffures en cartes sont écrits dans
`out/vieux_carre/mh/` pour `blender/tetes_mh.py`, qui les pose sur les corps habillés de la foule. Éditeur avec fenêtre, deux verrous (comme heros.py) :

    UnrealEditor.exe <projet> -windowed -ResX=1280 -ResY=720 -nosplash "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/mh_foule.py"

VC_MH : sous-étapes (défaut `personnes,communs,coiffures`) ; VC_MH_NOMS : préréglages voulus (défaut : tous) ; rien n'est refait si le dossier de sortie existe (VC_MH_FORCE=1).
"""
import json
import os
import re
import time
import traceback
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
SORTIE = PROJET.parent.parent.resolve() / "out" / "vieux_carre" / "mh"
EAL = unreal.EditorAssetLibrary
AR = unreal.AssetRegistryHelpers.get_asset_registry()
OPT = "/MetaHumanCharacter/Optional"
DEST = "/Game/Passants/MH"
ETAPES = (ENV.get("VC_MH") or "personnes,communs,coiffures").split(",")
NOMS = [n for n in (ENV.get("VC_MH_NOMS") or "").split(",") if n]
FORCE = ENV.get("VC_MH_FORCE") == "1"
LODS = (1, 2, 3)                      # niveaux de détail des cartes de cheveux écrits (0 : 20 à 60 000 triangles)


def log(*a):
    unreal.log_warning("VC mh " + " ".join(str(x) for x in a))


def ecrit(asset, fichier):
    """FBX d'un maillage ou PNG d'une texture."""
    fichier.parent.mkdir(parents=True, exist_ok=True)
    t = unreal.AssetExportTask()
    t.object, t.filename, t.automated, t.prompt, t.replace_identical = asset, str(fichier), True, False, True
    if isinstance(asset, unreal.Texture):
        t.exporter = unreal.TextureExporterPNG()
    else:
        o = unreal.FbxExportOption()
        o.ascii, o.level_of_detail, o.collision, o.vertex_color = False, True, False, True
        t.options = o
    return unreal.Exporter.run_asset_export_task(t)


def presets():
    res = {}
    for a in AR.get_assets_by_path(OPT, recursive=True):
        if str(a.asset_class_path.asset_name) == "MetaHumanCharacter":
            res[str(a.asset_name)] = str(a.package_name)
    return res


def textures_de(mat, vus):
    """Textures d'une instance de matériau : {paramètre: texture}."""
    res = {}
    for n in unreal.MaterialEditingLibrary.get_texture_parameter_names(mat):
        t = unreal.MaterialEditingLibrary.get_material_instance_texture_parameter_value(mat, n) if isinstance(mat, unreal.MaterialInstanceConstant) else None
        if t:
            res[str(n)] = t
    return res


def personne(sub, nom, source):
    d = SORTIE / nom
    if (d / "fiche.json").exists() and not FORCE:
        log(nom, "déjà écrit")
        return
    chemin = f"{DEST}/MHC_{nom}"
    c = unreal.load_asset(chemin) if EAL.does_asset_exist(chemin) else EAL.duplicate_asset(source, chemin)
    if not sub.try_add_object_to_edit(c):
        raise RuntimeError(nom + " : ouverture impossible")
    try:
        t0 = time.time()
        if not c.get_editor_property("has_high_resolution_textures"):
            p = unreal.MetaHumanCharacterTextureRequestParams()
            p.blocking, p.report_progress = True, False
            sub.request_texture_sources(c, p)
        hr = c.get_editor_property("has_high_resolution_textures")
        log(nom, "textures sources :", hr, round(time.time() - t0), "s")
        g = unreal.MetaHumanGeometryExportParams()
        g.project_path, g.head_skeletal_mesh, g.body_skeletal_mesh, g.full_body_skeletal_mesh = f"{DEST}/{nom}", True, True, False
        unreal.MetaHumanCharacterExportBlueprintLibrary.export_geometry(c, g)
        if hr:
            m = unreal.MetaHumanMaterialsExportParams()
            m.project_path = f"{DEST}/{nom}"
            unreal.MetaHumanCharacterExportBlueprintLibrary.export_materials(c, m)
        fiche = {"nom": nom, "textures": {}, "maillages": {}, "hr": bool(hr)}
        for prop in ("skin_settings", "eyes_settings", "head_model_settings"):
            fiche[prop] = c.get_editor_property(prop).export_text()
        for a in AR.get_assets_by_path(f"{DEST}/{nom}", recursive=True):
            o, k = a.get_asset(), str(a.asset_class_path.asset_name)
            log("  ", k, a.package_name)
            if k == "Texture2D" and re.search(r"T_Face_(Basecolor|Normal|Cavity)$|T_Body_(Body|Chest)_(Basecolor|Normal)$", str(a.asset_name)):
                ecrit(o, d / f"{a.asset_name}.png")
            if k == "MaterialInstanceConstant" and re.search(r"Eye_Left|Teeth|Skin_LOD0|Eyelashes$", str(a.asset_name)):
                L = unreal.MaterialEditingLibrary
                fiche["textures"][str(a.asset_name)] = {q: t.get_path_name() for q, t in textures_de(o, None).items()}
                fiche.setdefault("reglages", {})[str(a.asset_name)] = {
                    **{str(q): L.get_material_instance_scalar_parameter_value(o, q) for q in L.get_scalar_parameter_names(o)},
                    **{str(q): list(L.get_material_instance_vector_parameter_value(o, q).to_tuple()) for q in L.get_vector_parameter_names(o)}}
            if k == "SkeletalMesh":
                f = d / f"{a.asset_name}.fbx"
                fiche["maillages"][str(a.asset_name)] = bool(ecrit(o, f))
                fiche.setdefault("emplacements", {})[str(a.asset_name)] = {str(s.material_slot_name): s.material_interface.get_path_name() if s.material_interface else ""
                                                                           for s in o.get_editor_property("materials")}
        d.mkdir(parents=True, exist_ok=True)
        (d / "fiche.json").write_text(json.dumps(fiche, ensure_ascii=False, indent=1), encoding="utf-8")
        EAL.save_directory(DEST, True, True)
    finally:
        sub.remove_object_to_edit(c)
        del c
        unreal.SystemLibrary.collect_garbage()


def coiffures():
    """Cartes de cheveux, barbes, sourcils et cils : tous les niveaux de détail en cartes, avec leurs textures."""
    ff = SORTIE / "coiffures" / "fiche.json"
    fiche = json.loads(ff.read_text(encoding="utf-8")) if ff.exists() else {}
    for a in AR.get_assets_by_path(f"{OPT}/Grooms", recursive=True):
        if str(a.asset_class_path.asset_name) != "GroomAsset" or not re.search(ENV.get("VC_MH_COIFFURES") or r"^Hair_", str(a.asset_name)) or str(a.asset_name) in fiche:
            continue
        nom = str(a.asset_name)
        o = a.get_asset()
        L = []
        for c in o.get_editor_property("hair_groups_cards"):
            m = c.get_editor_property("imported_mesh")
            tx = c.get_editor_property("textures")
            e = {"groupe": c.get_editor_property("group_index"), "lod": c.get_editor_property("lod_index"), "maillage": str(m.get_name()) if m else None, "textures": {}}
            if m and e["lod"] in LODS and not (SORTIE / "coiffures" / nom / f"{m.get_name()}.fbx").exists():
                ecrit(m, SORTIE / "coiffures" / nom / f"{m.get_name()}.fbx")
            for i, t in enumerate(tx.get_editor_property("textures")):
                if t:
                    e["textures"][i] = str(t.get_name())
                    f = SORTIE / "coiffures" / nom / f"{t.get_name()}.png"
                    if not f.exists():
                        ecrit(t, f)
            e["disposition"] = str(tx.get_editor_property("layout"))
            L.append(e)
        fiche[nom] = L
        SORTIE.joinpath("coiffures").mkdir(parents=True, exist_ok=True)
        ff.write_text(json.dumps(fiche, ensure_ascii=False, indent=1), encoding="utf-8")
        log("coiffure", nom)
        yield
    log("coiffures :", len(fiche))


def communs():
    """Tête de référence des coiffures (mêmes sommets que toutes les têtes), dents, yeux et cils."""
    d = SORTIE / "communs"
    M = "/MetaHumanCharacter"
    ecrit(unreal.load_asset(f"{M}/Face/SKM_Face"), d / "SKM_Face.fbx")
    U = f"{M}/Lookdev_UHM"
    for t in [f"{U}/Eye/Textures/T_EyeSclera_D", f"{U}/Eye/Textures/T_Iris001_01_D", f"{U}/Teeth/Textures/T_Teeth_BaseColor", f"{U}/Teeth/Textures/T_Teeth_Normal"] + [
            f"{U}/Eye/Textures/Iris/T_Iris_{c}_M" for c in "ABC"]:
        ecrit(unreal.load_asset(t), d / (t.rsplit("/", 1)[1] + ".png"))
    for q in ("MI_Eyelashes_HigherLODs", "MI_Eyelashes_LowerLODs"):
        for k, t in textures_de(unreal.load_asset(f"{M}/Materials/{q}"), None).items():
            log("cils", q, k, t.get_path_name())
            ecrit(t, d / f"{t.get_name()}.png")
    for k in AR.get_assets_by_path(f"{OPT}/Grooms", recursive=True):
        if str(k.asset_class_path.asset_name) == "GroomBindingAsset":
            b = k.get_asset()
            for prop in ("source_skeletal_mesh", "target_skeletal_mesh"):
                try:
                    v = b.get_editor_property(prop)
                    log("liaison", k.asset_name, prop, v.get_path_name() if v else None)
                except Exception as e:
                    log("liaison", str(e)[:80])
            break


def flux():
    AR.search_all_assets(True)
    P = presets()
    log("préréglages :", len(P), sorted(P))
    if "personnes" in ETAPES:
        sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
        for n in sorted(P):
            if NOMS and n not in NOMS:
                continue
            yield
            try:
                personne(sub, n, P[n])
            except Exception:
                log("ERREUR", n, traceback.format_exc().replace("\n", " | "))
    yield
    if "communs" in ETAPES:
        communs()
    if "coiffures" in ETAPES:
        yield from coiffures()
    log("terminé")


def main():
    gen, etat = flux(), {}

    def tick(dt):
        try:
            next(gen)
            return
        except StopIteration:
            pass
        except Exception:
            log("ERREUR", traceback.format_exc().replace("\n", " | "))
        unreal.unregister_slate_post_tick_callback(etat["h"])
        unreal.SystemLibrary.execute_console_command(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), "QUIT_EDITOR")
    etat["h"] = unreal.register_slate_post_tick_callback(tick)


main()
