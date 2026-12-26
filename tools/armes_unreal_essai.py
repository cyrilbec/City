"""Essai d'import des armes et des gestes dans Unreal, sur un projet jetable (out/essai_unreal/ArmesEssai), sans toucher au jeu.

    UnrealEditor-Cmd.exe out/essai_unreal/ArmesEssai/ArmesEssai.uproject -run=pythonscript -script=tools/armes_unreal_essai.py -nullrhi -unattended

Importe les GLB, puis compare à ce qui est attendu : dimensions, os, durées, mouvement des pièces, main droite tenant l'arme. Écrit
out/essai_unreal/rapport.json."""
import json
import os
import traceback
from pathlib import Path

import unreal

RACINE = Path(__file__).resolve().parent.parent
ESSAI = RACINE / "out" / "essai_unreal"
EAL = unreal.EditorAssetLibrary
APE = unreal.AnimPoseExtensions
REF = json.loads((RACINE / "data" / "armes" / "referentiel.json").read_text(encoding="utf-8"))["armes"]


def log(*a):
    unreal.log_warning("ESSAI " + " ".join(str(x) for x in a))


def importe(fichier, dossier):
    if not EAL.does_directory_exist(dossier) or not EAL.list_assets(dossier):
        t = unreal.AssetImportTask()
        t.filename, t.destination_path = str(fichier), dossier
        t.automated, t.save, t.replace_existing = True, True, True
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    objets = {}
    for chemin in EAL.list_assets(dossier, recursive=True):
        o = unreal.load_asset(chemin.split(".")[0])
        objets.setdefault(type(o).__name__, []).append(o)
    return objets


def pose(anim, t):
    return APE.get_anim_pose_at_time(anim, t, unreal.AnimPoseEvaluationOptions())


def place(p, os_):
    return APE.get_bone_pose(p, os_, unreal.AnimPoseSpaces.WORLD).translation


def tache(fichier, dossier, nom, ui):
    """Import FBX avec les réglages du jeu (unreal/scripts/foule.py)."""
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = str(fichier), dossier, nom
    t.automated, t.save, t.replace_existing = True, True, True
    t.factory, t.options = unreal.FbxFactory(), ui
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return t.get_objects()


def options(squelette=None):
    ui = unreal.FbxImportUI()
    anim = squelette is not None
    for k, v in (("import_mesh", not anim), ("import_textures", False), ("import_materials", False), ("import_as_skeletal", not anim),
                 ("import_animations", anim), ("create_physics_asset", False), ("automated_import_should_detect_type", False)):
        ui.set_editor_property(k, v)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_ANIMATION if anim else unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    if anim:
        ui.set_editor_property("skeleton", squelette)
    d = ui.anim_sequence_import_data if anim else ui.skeletal_mesh_import_data
    d.set_editor_property("convert_scene", True)
    d.set_editor_property("convert_scene_unit", True)
    d.set_editor_property("import_uniform_scale", 1.0)
    return ui


def corrige_racine(a):
    """L'os « root » du squelette porte l'échelle 100 ; les pistes des clips la remettent à 1 (personnage de 1,7 cm). Comme foule.py."""
    al = unreal.AnimationLibrary
    n = al.get_num_keys(a)
    fin = a.get_editor_property("sequence_length")
    poses = [al.get_bone_pose_for_time(a, "root", fin * i / max(n - 1, 1), False) for i in range(n)]
    if abs(poses[0].scale3d.x - 100.0) < 1.0:
        return
    a.controller.open_bracket("racine", False)
    a.controller.set_bone_track_keys("root", [t.translation for t in poses], [t.rotation for t in poses], [unreal.Vector(100, 100, 100)] * len(poses), False)
    a.controller.close_bracket(False)
    EAL.save_loaded_asset(a)


def personnage():
    f = next((ESSAI / "sources" / "unreal").glob("SK_*.fbx"))
    mesh = next(o for o in tache(f, "/Game/Perso", f.stem, options()) if isinstance(o, unreal.SkeletalMesh))
    return mesh, mesh.skeleton


def gestes_fbx(nom, mesh):
    anims = {}
    ref = APE.get_reference_pose(mesh.skeleton)
    for f in sorted((ESSAI / "sources" / "unreal" / nom).glob("*.fbx")):
        objets = tache(f, f"/Game/Perso/{nom}", f"A_{nom}_{f.stem}", options(mesh.skeleton))
        a = next(o for o in objets if isinstance(o, unreal.AnimSequence))
        corrige_racine(a)
        duree = a.get_play_length()
        d = []
        for k in range(5):
            p = pose(a, duree * k / 4)
            u = place(p, "Bip01-R-Hand") - place(p, "objet")
            d.append(round((u.x ** 2 + u.y ** 2 + u.z ** 2) ** .5, 1))
        milieu = pose(a, duree * .5)
        v = lambda n: [round(x, 1) for x in (lambda t: (t.x, t.y, t.z))(place(milieu, n))]
        anims[f.stem] = {"duree_s": round(duree, 2), "main_objet_cm": d, "main_cm": v("Bip01-R-Hand"), "objet_cm": v("objet"), "tete_cm": v("Bip01-Head")}
    return anims


def arme(nom, fiche):
    o = importe(RACINE / fiche["fichiers"]["glb"], f"/Game/Armes/{nom}")
    r = {"classes": {k: len(v) for k, v in o.items()}}
    mesh = o["SkeletalMesh"][0]
    e = mesh.get_bounds().box_extent
    c = mesh.get_bounds().origin
    r["dimensions_cm"] = [round(2 * v, 1) for v in (e.x, e.y, e.z)]
    r["attendu_cm"] = [round(100 * v, 1) for v in fiche["maillage"]["dimensions_m"]]
    r["centre_cm"] = [round(v, 1) for v in (c.x, c.y, c.z)]
    mini, maxi = fiche["maillage"]["boite_min"]["m"], fiche["maillage"]["boite_max"]["m"]
    r["centre_attendu_cm"] = [round(100 * s * (a + b) / 2, 1) for s, a, b in zip((1, -1, 1), mini, maxi)]
    repos = APE.get_reference_pose(mesh.skeleton)
    os_ = [str(n) for n in APE.get_bone_names(repos)]
    r["os"] = os_
    r["os_manquants"] = [x["nom"] for x in fiche["os"] if x["nom"] not in os_]
    for x in fiche["os"]:
        if x["nom"] == "bouche":
            p = APE.get_bone_pose(repos, "bouche", unreal.AnimPoseSpaces.WORLD).translation
            r["bouche_cm"] = [round(v, 1) for v in (p.x, p.y, p.z)]
            r["bouche_attendue_cm"] = x["pivot"]["unreal_cm"]
    anims = {}
    for a in o.get("AnimSequence", []):
        duree = a.get_play_length()
        base = pose(a, 0)
        bouge = 0.0
        for k in range(1, 9):
            p = pose(a, duree * k / 8)
            for n in os_:
                u, v = APE.get_bone_pose(base, n, unreal.AnimPoseSpaces.WORLD), APE.get_bone_pose(p, n, unreal.AnimPoseSpaces.WORLD)
                d = u.translation - v.translation
                q, q2 = u.rotation, v.rotation
                bouge = max(bouge, abs(d.x) + abs(d.y) + abs(d.z), 57.3 * 2 * (1 - min(1.0, abs(q.x * q2.x + q.y * q2.y + q.z * q2.z + q.w * q2.w))) ** .5)
        anims[a.get_name()] = [round(duree, 2), round(bouge, 1)]
    r["animations"] = anims
    r["animations_attendues"] = {k: v["duree_s"] for k, v in fiche["animations"].items()}
    return r


def gestes(fichier):
    nom = fichier.stem[2:]
    o = importe(fichier, f"/Game/Gestes/{nom}")
    r = {"classes": {k: len(v) for k, v in o.items()}}
    if "SkeletalMesh" not in o:
        return r
    mesh = o["SkeletalMesh"][0]
    e = mesh.get_bounds().box_extent
    r["taille_perso_cm"] = [round(2 * v, 1) for v in (e.x, e.y, e.z)]
    os_ = [str(n) for n in APE.get_bone_names(APE.get_reference_pose(mesh.skeleton))]
    r["nombre_os"] = len(os_)
    main = next((n for n in os_ if "".join(c for c in n.lower() if c.isalnum()).endswith("rhand")), None)
    r["os"], r["os_main_droite"], r["os_objet"] = os_, main, "objet" in os_
    if not main or "objet" not in os_:
        return r
    anims = {}
    for a in o.get("AnimSequence", []):
        duree = a.get_play_length()
        d = []
        for k in range(5):
            p = pose(a, duree * k / 4)
            u = place(p, main) - place(p, "objet")
            d.append(round((u.x ** 2 + u.y ** 2 + u.z ** 2) ** .5, 1))
        milieu = pose(a, duree * .5)
        anims[a.get_name()] = {"duree_s": round(duree, 2), "main_objet_cm": d,
                               "main_cm": [round(v, 1) for v in (lambda t: (t.x, t.y, t.z))(place(milieu, main))],
                               "objet_cm": [round(v, 1) for v in (lambda t: (t.x, t.y, t.z))(place(milieu, "objet"))]}
    r["animations"] = anims
    return r


def main():
    rapport = {"armes": {}, "gestes": {}, "erreurs": {}}
    for nom, fiche in REF.items():
        try:
            rapport["armes"][nom] = arme(nom, fiche)
            log("arme", nom, rapport["armes"][nom]["classes"])
        except Exception:
            rapport["erreurs"][nom] = traceback.format_exc()
            log("ERREUR", nom, rapport["erreurs"][nom][-300:])
    for f in sorted((ESSAI / "sources").glob("A_*.glb")):
        try:
            rapport["gestes"][f.stem] = gestes(f)
            log("gestes", f.stem, rapport["gestes"][f.stem]["classes"])
        except Exception:
            rapport["erreurs"][f.stem] = traceback.format_exc()
            log("ERREUR", f.stem, rapport["erreurs"][f.stem][-300:])
    try:
        mesh, sq = personnage()
        e = mesh.get_bounds().box_extent
        ref = APE.get_reference_pose(sq)
        os_ = [str(n) for n in APE.get_bone_names(ref)]
        rapport["personnage"] = {"taille_cm": [round(2 * v, 1) for v in (e.x, e.y, e.z)], "nombre_os": len(os_), "os": os_}
        for d in sorted((ESSAI / "sources" / "unreal").iterdir()):
            if d.is_dir():
                rapport["gestes"]["fbx_" + d.name] = {"animations": gestes_fbx(d.name, mesh)}
                log("fbx", d.name, len(rapport["gestes"]["fbx_" + d.name]["animations"]))
        EAL.save_directory("/Game/Perso", only_if_is_dirty=False, recursive=True)     # le squelette n'est pas enregistré par l'import
    except Exception:
        rapport["erreurs"]["fbx"] = traceback.format_exc()
        log("ERREUR fbx", rapport["erreurs"]["fbx"][-600:])
    (ESSAI / "rapport.json").write_text(json.dumps(rapport, ensure_ascii=False, indent=1), encoding="utf-8")
    log("fini", len(rapport["armes"]), "armes", len(rapport["gestes"]), "fichiers de gestes", len(rapport["erreurs"]), "erreurs")


main()
