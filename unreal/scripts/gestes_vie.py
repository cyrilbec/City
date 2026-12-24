"""Gestes de la vie du quartier et objets tenus (chantier « quartier vivant »), voir docs/UNREAL.md.

    VC_GESTES_VIE=clips,objets  UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/gestes_vie.py -nullrhi -unattended -DisablePlugins=VCReglages

`clips`  : importe les FBX inscrits dans out/vieux_carre/passants/clips_vie.json (tools/pose_vie.py) en /Game/Passants/Animations/<F|M>/A_<F|M>_<clip>, avec les options de foule.py et
           la même correction de la piste `root` (échelle 100). Contrôle la durée et la place de l'os de la main contre la table.
`objets` : importe les FBX de out/vieux_carre/passants/Accessoires/Vie (tools/objets_tenus.py) en /Game/Passants/Vie/SM_<nom>, taille réelle (échelle 1), origine au point de prise.
Demande les squelettes SK_Passant_F et SK_Passant_M (foule.py, sous-étape assets) ; à jouer avant la sous-étape `placer`. Rien du niveau n'est touché.
Un clip ou un objet n'est refait que si son FBX a changé (étiquette VC_vie : empreinte du fichier) ; VC_FORCE_GESTES=1 refait tout.

Attacher un objet (greffon) : os de la main droite (`Bip01 R Hand`), `decalage` et `rotation` (roulis, tangage, lacet) de Data/clips_vie.json sont en vrais centimètres dans les axes de l'os. L'os `root` porte
l'échelle 100 : position relative = decalage / 100 et échelle relative = 0,01, ou bien position du monde = os x decalage avec échelle du monde 1.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

import unreal

PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
import foule  # noqa: E402  (ses étapes ne se lancent pas à l'import)

EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
SOUS = [e for e in (os.environ.get("VC_GESTES_VIE") or "clips,objets").split(",") if e]
FORCE = os.environ.get("VC_FORCE_GESTES") == "1"
OBJETS = ("gobelet", "telephone", "eventail", "beignet", "parapluie_guide", "appareil_photo", "chiffon")
CM = {"gobelet": 12.4, "telephone": 14.8, "eventail": 24.3, "beignet": 10.8, "parapluie_guide": 83.0, "appareil_photo": 19.1, "chiffon": 1.4}      # hauteurs attendues


def log(*a):
    unreal.log_warning("[gestes_vie] " + " ".join(str(x) for x in a))


def empreinte(f):
    return hashlib.sha1(Path(f).read_bytes()).hexdigest()[:16]


def a_refaire(chemin, marque):
    """Vrai s'il faut importer ; un import par-dessus un ancien donne des échelles fausses : l'ancien est supprimé d'abord."""
    if not EAL.does_asset_exist(chemin):
        return True
    if not FORCE and EAL.get_metadata_tag(unreal.load_asset(chemin), "VC_vie") == marque:
        return False
    EAL.delete_asset(chemin)
    return True


def etape_clips():
    f = foule.PASS / "clips_vie.json"
    if not f.exists():
        log("pas de clips :", f, "(blender -b -P tools/pose_vie.py -- --ecrit)")
        return
    inv, bilan = foule.lit_json(f), {"importes": [], "gardes": 0, "defauts": []}
    for sexe in "FM":
        sk = foule.squelette(sexe)
        if sk is None:
            log("squelette absent :", sexe, "(foule.py, sous-étape assets)")
            continue
        taches = []
        for nom, info in inv["clips"][sexe].items():
            src, dest = foule.PASS / info["fichier"], f"{foule.P}/Animations/{sexe}"
            if not src.exists():
                bilan["defauts"].append(f"{sexe}/{nom} : FBX absent")
                continue
            m = empreinte(src)
            if a_refaire(f"{dest}/A_{sexe}_{nom}", m):
                taches.append((nom, info, m, foule.tache(src, dest, f"A_{sexe}_{nom}", foule.options_animation(sk), unreal.FbxFactory())))
            else:
                bilan["gardes"] += 1
        if taches:
            foule.AT.import_asset_tasks([t[3] for t in taches])
        for nom, info, m, t in taches:
            a = next((o for o in t.get_objects() if isinstance(o, unreal.AnimSequence)), None)
            if a is None:
                bilan["defauts"].append(f"{sexe}/{nom} : import raté")
                continue
            foule.corrige_racine(a)
            if abs(a.get_play_length() - info["duree_s"]) > .05:
                bilan["defauts"].append(f"{sexe}/{nom} : {a.get_play_length():.2f} s au lieu de {info['duree_s']}")
            e = unreal.AnimationLibrary.get_bone_pose_for_time(a, "root", 0.0, False).scale3d.x
            if abs(e - 100.0) > 1.0:
                bilan["defauts"].append(f"{sexe}/{nom} : échelle de root {e:.2f}")
            EAL.set_metadata_tag(a, "VC_vie", m)
            EAL.save_loaded_asset(a)
            bilan["importes"].append(f"{sexe}/{nom}")
    log("clips :", len(bilan["importes"]), "importés,", bilan["gardes"], "gardés ; défauts :", bilan["defauts"] or "aucun")


def maitre_ecran():
    """`M_Vie_Ecran` : écran de téléphone allumé, la couleur de sommet est émise (paramètre Intensite) ; il éclaire un peu la main la nuit et reste discret le jour."""
    d, nom = f"{foule.P}/Accessoires", "M_Vie_Ecran"
    if EAL.does_asset_exist(f"{d}/{nom}"):
        return unreal.load_asset(f"{d}/{nom}")
    EAL.make_directory(d)
    m = foule.AT.create_asset(nom, d, unreal.Material, unreal.MaterialFactoryNew())
    vc = MEL.create_material_expression(m, unreal.MaterialExpressionVertexColor, -700, 0)
    i = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -700, 200)
    foule.regle(i, parameter_name="Intensite", default_value=1.6)
    x = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -400, 100)
    MEL.connect_material_expressions(vc, "", x, "A")
    MEL.connect_material_expressions(i, "", x, "B")
    MEL.connect_material_property(x, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    for val, prop, y in ((0.01, unreal.MaterialProperty.MP_BASE_COLOR, 350), (0.12, unreal.MaterialProperty.MP_ROUGHNESS, 450)):
        c = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -400, y)
        foule.regle(c, r=val)
        MEL.connect_material_property(c, "", prop)
    try:
        MEL.recompile_material(m)
    except RuntimeError as e:
        log("matériau non compilé (", str(e)[:60], ")")
    EAL.save_loaded_asset(m)
    return m


def etape_objets():
    maitre = foule.maitre_accessoire()
    mats = {"clothc": foule.instance("MI_Acc_Tissu", maitre, {"Rugosite": .85, "Metal": 0.0}), "acc_mat": foule.instance("MI_Acc_Mat", maitre, {"Rugosite": .6, "Metal": 0.0}),
            "acc_laiton": foule.instance("MI_Acc_Laiton", maitre, {"Rugosite": .25, "Metal": 1.0}), "acc_cuir": foule.instance("MI_Acc_Cuir", maitre, {"Rugosite": .5, "Metal": 0.0}),
            "vie_ecran": maitre_ecran()}
    ui = unreal.FbxImportUI()
    for k, v in (("import_mesh", True), ("import_textures", False), ("import_materials", False), ("import_as_skeletal", False), ("import_animations", False),
                 ("automated_import_should_detect_type", False)):
        ui.set_editor_property(k, v)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    d = ui.static_mesh_import_data
    for k, v in (("build_nanite", False), ("remove_degenerates", False), ("generate_lightmap_u_vs", False), ("auto_generate_collision", False), ("combine_meshes", True), ("convert_scene", True),
                 ("convert_scene_unit", True)):
        d.set_editor_property(k, v)
    d.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
    bilan = {}
    for nom in OBJETS:
        f, chemin = foule.PASS / "Accessoires" / "Vie" / f"{nom}.fbx", f"{foule.P}/Vie/SM_{nom}"
        if not f.exists():
            log("objet absent :", f, "(blender -b -P tools/objets_tenus.py)")
            continue
        m = empreinte(f)
        if a_refaire(chemin, m):
            ech = 1.0
            for _ in range(2):                                     # taille contrôlée : l'import FBX change parfois d'échelle en cours de session
                d.set_editor_property("import_uniform_scale", ech)
                foule.AT.import_asset_tasks([foule.tache(f, f"{foule.P}/Vie", f"SM_{nom}", ui, unreal.FbxFactory())])
                sm = unreal.load_asset(chemin)
                b = sm.get_bounding_box() if isinstance(sm, unreal.StaticMesh) else None
                h = b.max.z - b.min.z if b else 0.0
                if h <= 0 or .8 < h / CM[nom] < 1.25:
                    break
                ech *= 10 ** round(__import__("math").log10(CM[nom] / h))
                log("taille fausse", nom, round(h, 2), "cm : réimport, échelle", ech)
                del sm
                EAL.delete_asset(chemin)
        sm = unreal.load_asset(chemin)
        if not isinstance(sm, unreal.StaticMesh):
            log("ÉCHEC import", nom)
            continue
        for i, st in enumerate(sm.get_editor_property("static_materials")):
            mi = mats.get(str(st.material_slot_name))
            if mi:
                sm.set_material(i, mi)
            else:
                log("emplacement sans matériau :", nom, st.material_slot_name)
        EAL.set_metadata_tag(sm, "VC_vie", m)
        EAL.save_loaded_asset(sm)
        b = sm.get_bounding_box()
        bilan[nom] = [round(b.max.x - b.min.x, 1), round(b.max.y - b.min.y, 1), round(b.max.z - b.min.z, 1)]
    log("objets (cm) :", json.dumps(bilan))


def main():
    if "clips" in SOUS:
        etape_clips()
    if "objets" in SOUS:
        etape_objets()
    log("terminé")


if __name__ == "__main__":
    main()
