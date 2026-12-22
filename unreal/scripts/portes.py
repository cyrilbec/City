"""Vantaux ouvrables (chantier M6, portes des bâtiments qui ont un intérieur) dans Unreal : maillages, acteurs mobiles, données du greffon.

Étape `portes` de importer.py (après `interieur_nap`, rejouable, environ 30 s) ; seule :
    VC_ETAPES=portes  ou  UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/portes.py -nullrhi -unattended
Entrée : out/vieux_carre/unreal/portes/ (écrit par blender/export_unreal.py avec la ville : un FBX par vantail, repère local, origine sur l'axe de
la charnière ; manifest.json). Voir blender/portes.py (modèle) et docs/UNREAL.md, « Interactions de Camille (chantier M6) ».
Sous-étapes VC_PORTES=meshes,placer (défaut : les deux) ; VC_FORCE=1 réimporte les maillages.

  - maillages `/Game/Ville/Portes/SM_<vantail>` : matériaux de la ville par nom d'emplacement (`Data/correspondance_materiaux.json`, lu seulement),
    Nanite, collision simple : une boîte à la taille du vantail (`CTF_USE_SIMPLE_AS_COMPLEX`), qui suit le vantail quand il tourne ;
  - niveau : un `StaticMeshActor` MOBILE par vantail (dossier `Portes`, étiquettes `VC_porte` et `vc_porte=<nom>`, hors HLOD), posé dans son état par
    défaut (ouvert ou fermé) ; les anciens acteurs du dossier sont retirés d'abord ;
  - `Data/portes.json` pour le greffon VCInteractions (touche F) : charnière (cm), lacets fermé et ouvert (degrés), dimensions, poignées (repère local,
    cm), état par défaut, bâtiment.
"""
import json
import os
import sys
import time
from pathlib import Path

import unreal

T0 = time.time()
ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
import interieur as INT                     # options d'import FBX, protection du réimport en place, acteurs

EXPORT = Path(ENV.get("VC_EXPORT") or RACINE / "out" / "vieux_carre" / "unreal") / "portes"
SOUS = [e for e in (ENV.get("VC_PORTES") or "meshes,placer").split(",") if e]
FORCE = ENV.get("VC_FORCE") == "1"
JEU = "/Game/Ville"
DOSSIER = f"{JEU}/Portes"
DOSSIER_NIVEAU = "Portes"
DATA = PROJET / "Data" / "portes.json"

AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(*a):
    print(f"[portes {time.time() - T0:6.1f}s]", *a, flush=True)
    unreal.log("[portes] " + " ".join(str(x) for x in a))


def boite(mesh):
    """Collision simple : une boîte à la taille du vantail (poignées comprises), dans le repère du maillage."""
    bs = mesh.get_editor_property("body_setup")
    if bs is None:
        return
    bb = mesh.get_bounds()
    o, e = bb.origin, bb.box_extent
    agg = bs.get_editor_property("agg_geom")
    agg.set_editor_property("sphyl_elems", [])
    k = unreal.KBoxElem()
    k.set_editor_property("center", unreal.Vector(o.x, o.y, o.z))
    k.set_editor_property("x", 2 * e.x)
    k.set_editor_property("y", 2 * e.y)
    k.set_editor_property("z", 2 * e.z)
    agg.set_editor_property("box_elems", [k])
    bs.set_editor_property("agg_geom", agg)
    bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    try:
        bs.invalidate_physics_data()
    except Exception:
        pass


def etape_meshes(man):
    corr = INT.lit_json(PROJET / "Data" / "correspondance_materiaux.json")
    par_slot = {}
    for nom, f in corr.items():
        par_slot[f["slot"]] = f["asset"]
        par_slot[INT.norm(f["slot"])] = f["asset"]
    EAL.make_directory(DOSSIER)
    for nom, info in man["vantaux"].items():
        chemin = f"{DOSSIER}/SM_{info['safe']}"
        existe = EAL.does_asset_exist(chemin)
        if existe and not FORCE and EAL.get_metadata_tag(unreal.load_asset(chemin), "vc_empreinte") == info["empreinte"]:
            continue
        if existe and INT.import_fbx_propre(chemin):
            log("  options d'import remises à FBX/Replace :", nom)
        t = unreal.AssetImportTask()
        t.filename = str(EXPORT.parent / info["fbx"])
        t.destination_path = DOSSIER
        t.destination_name = "SM_" + info["safe"]
        t.automated, t.save, t.replace_existing, t.replace_existing_settings = True, False, True, True
        t.factory = unreal.FbxFactory()
        t.options = INT.options_fbx()
        AT.import_asset_tasks([t])
        mesh = unreal.load_asset(chemin)
        if not isinstance(mesh, unreal.StaticMesh):
            log("ÉCHEC d'import :", nom)
            continue
        ns = mesh.get_editor_property("nanite_settings")
        vitre = any("glass" in str(st.material_slot_name) or "verre" in str(st.material_slot_name) for st in mesh.get_editor_property("static_materials"))
        ns.set_editor_property("enabled", not vitre)               # Nanite n'affiche pas une vitre translucide : le vantail entier serait en version grossière
        ns.set_editor_property("position_precision", 6)            # moulures de 4 mm, petits bois de 2,6 cm
        mesh.set_editor_property("nanite_settings", ns)
        boite(mesh)
        manque = []
        for i, st in enumerate(mesh.get_editor_property("static_materials")):
            slot = str(st.material_slot_name)
            a = par_slot.get(slot) or par_slot.get(INT.norm(slot))
            mi = unreal.load_asset(a) if a else None
            if mi:
                mesh.set_material(i, mi)
            else:
                manque.append(slot)
        EAL.set_metadata_tag(mesh, "vc_empreinte", info["empreinte"])
        EAL.save_loaded_asset(mesh)
        log("  importé", nom, ":", len(mesh.get_editor_property("static_materials")), "emplacements ; sans matériau :", manque)


def supprime_ancien():
    lb = unreal.WorldPartitionBlueprintLibrary
    cibles = [d.guid for d in lb.get_actor_descs() if str(d.folder_path).startswith(DOSSIER_NIVEAU)]
    if cibles:
        lb.load_actors(cibles)
    n = 0
    for a in EAS.get_all_level_actors():
        if str(a.get_folder_path()).startswith(DOSSIER_NIVEAU) and a.actor_has_tag("VC_porte"):
            EAS.destroy_actor(a)
            n += 1
    return n


def cm_local(p):
    """Point du repère local du vantail (m, Blender) -> repère local de l'acteur (cm, Y inversé)."""
    return [round(100 * p[0], 2), round(-100 * p[1], 2), round(100 * p[2], 2)]


def etape_placer(man):
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.load_level(f"{JEU}/L_VieuxCarre"):
        raise RuntimeError("niveau introuvable : lancer d'abord l'étape niveau de importer.py")
    log("anciens vantaux retirés :", supprime_ancien())
    donnees = []
    for nom, info in sorted(man["vantaux"].items()):
        mesh = unreal.load_asset(f"{DOSSIER}/SM_{info['safe']}")
        if not mesh:
            log("maillage absent :", nom)
            continue
        u = info["unreal"]
        lacet = u["lacet_ouvert"] if info["ouverte"] else u["lacet_ferme"]
        label = "Porte_" + info["safe"]
        a = INT.spawn(unreal.StaticMeshActor, unreal.Vector(*u["lieu_cm"]), unreal.Rotator(0, 0, lacet), label, DOSSIER_NIVEAU)
        comp = a.get_component_by_class(unreal.StaticMeshComponent)
        comp.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        comp.set_static_mesh(mesh)
        comp.set_collision_profile_name("BlockAll")
        a.set_editor_property("tags", ["VC_porte", f"vc_porte={nom}"])
        try:
            a.set_editor_property("hlod_layer", None)
            a.set_editor_property("enable_auto_lod_generation", False)
        except Exception as e:
            log("HLOD non réglé :", str(e)[:60])
        donnees.append({"nom": nom, "acteur": label, "batiment": info["batiment"], "charniere": u["lieu_cm"], "lacet_ferme": u["lacet_ferme"],
                        "lacet_ouvert": u["lacet_ouvert"], "ouverte": info["ouverte"], "largeur": round(100 * info["largeur"], 1),
                        "hauteur": round(100 * info["hauteur"], 1), "epaisseur": round(100 * info["epaisseur"], 1),
                        "poignee": cm_local(info["poignee_m"]), "poignee_int": cm_local(info["poignee_int_m"])})
    DATA.parent.mkdir(exist_ok=True)
    DATA.write_text(json.dumps({"source": str(EXPORT / "manifest.json"), "unites": "cm, degrés ; poignées dans le repère local de l'acteur",
                                "vantaux": donnees}, ensure_ascii=False, indent=1), encoding="utf-8")
    les.save_current_level()
    log(len(donnees), "vantaux posés ; Data/portes.json écrit ; niveau enregistré")


def main():
    log("export :", EXPORT, "; sous-étapes :", SOUS)
    man = INT.lit_json(EXPORT / "manifest.json") if (EXPORT / "manifest.json").exists() else None
    if not man or not man.get("vantaux"):
        log("pas de vantaux ouvrables dans l'export : on retire les anciens")
        if "placer" in SOUS:
            les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
            if les.load_level(f"{JEU}/L_VieuxCarre"):
                log("retirés :", supprime_ancien())
                DATA.write_text(json.dumps({"vantaux": []}), encoding="utf-8")
                les.save_current_level()
        return
    if "meshes" in SOUS:
        etape_meshes(man)
    if "placer" in SOUS:
        etape_placer(man)
    log("terminé")


if __name__ == "__main__":
    main()
