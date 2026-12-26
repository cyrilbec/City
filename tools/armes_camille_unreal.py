"""Camille dans la copie isolée du pilote (jamais dans le jeu), à lancer sur out/pilote_carabine/Export/Export.uproject.

    UnrealEditor-Cmd.exe <copie> -run=pythonscript -script=tools/armes_camille_unreal.py -nullrhi -unattended

1. mesure nos clips passés par le retargeter de Camille (tel quel, puis avec l'opération « Weapon Goals ») : out/pilote_carabine/camille_retarget.json ;
2. sort son corps et les animations de base d'Epic retargetées sur elle (FBX) dans out/pilote_carabine/base_camille/, pour `blender/armes_base.py --perso camille`."""
import json
from pathlib import Path

import unreal

RACINE = Path(__file__).resolve().parent.parent
DOSSIER = RACINE / "out" / "pilote_carabine"
BASE = DOSSIER / "base_camille"
EAL = unreal.EditorAssetLibrary
APE = unreal.AnimPoseExtensions
MONDE = unreal.AnimPoseSpaces.WORLD
RTG = "/Game/Camille/RTG_Manny_Camille"
CORPS = "/Game/MetaHumans/MHC_Camille/Body/SKM_MHC_Camille_BodyMesh"
# le jeu passe par le mannequin UEFN (mêmes longueurs de jambes que Camille) : retargeter depuis Manny, plus grand, lui ferait des fentes
SOURCE = "/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin"
ANIMS = "/Game/Characters/Mannequins/Anims"
BASES = {"MF_Rifle_Idle_ADS": "Rifle/MF_Rifle_Idle_ADS", "MM_Rifle_Fire": "Rifle/MM_Rifle_Fire", "MM_Rifle_Reload": "Rifle/MM_Rifle_Reload",
         "MF_Unarmed_Walk_Fwd": "Unarmed/Walk/MF_Unarmed_Walk_Fwd"}
NOTRES = ("visee", "tirer", "recharger", "marche")
ARME = "carabine_levier"


def log(*a):
    unreal.log_warning("CAMILLE " + " ".join(str(x) for x in a))


def retargete(chemins, retargeter, dossier):
    """Copies retargetées sur Camille des animations `chemins` ; renvoie {nom d'origine : animation}."""
    EAL.delete_directory(dossier)
    donnees = [unreal.AssetRegistryHelpers.get_asset_registry().get_asset_by_object_path(f"{p}.{p.rsplit('/', 1)[-1]}") for p in chemins]
    faits = unreal.IKRetargetBatchOperation.duplicate_and_retarget(
        donnees, unreal.load_asset(SOURCE), unreal.load_asset(CORPS), retargeter, suffix="_C", include_referenced_assets=False,
        overwrite_existing_files=True)
    r = {}
    for d in faits:
        a = d.get_asset()
        nom = a.get_name()[:-2]
        neuf = f"{dossier}/{a.get_name()}"
        EAL.rename_asset(a.get_path_name().split(".")[0], neuf)
        r[nom] = unreal.load_asset(neuf)
    return r


def sur_place(chemins):
    """Copies sans avance de la racine : la pose des pieds du retargeter les laisse en arrière d'une racine qui marche (jambes disloquées).
    Dans le jeu, la racine est sortie de l'animation pour déplacer le personnage."""
    al = unreal.AnimationLibrary
    r = []
    for p in chemins:
        neuf = "/Game/Pilote/Source/" + p.rsplit("/", 1)[1]
        EAL.delete_asset(neuf)
        a = EAL.duplicate_asset(p, neuf)
        n, fin = al.get_num_keys(a), a.get_play_length()
        poses = [al.get_bone_pose_for_time(a, "root", fin * i / max(n - 1, 1), False) for i in range(n)]
        d = poses[-1].translation - poses[0].translation
        log(neuf, "avance de la racine", round((d.x ** 2 + d.y ** 2) ** .5, 1), "cm")
        a.controller.open_bracket("sur place", False)
        a.controller.set_bone_track_keys("root", [poses[0].translation] * n, [t.rotation for t in poses], [t.scale3d for t in poses], False)
        a.controller.close_bracket(False)
        EAL.save_loaded_asset(a)
        r.append(neuf)
    return r


def pose(anim, t, maillage=None):
    o = unreal.AnimPoseEvaluationOptions()
    if maillage:          # les proportions de Camille, pas celles du squelette MetaHuman générique
        o.set_editor_property("optional_skeletal_mesh", unreal.load_asset(maillage))
    return APE.get_anim_pose_at_time(anim, min(t, anim.get_play_length()), o)


def mesure(origine, sur_camille):
    """Ce qui compte en jeu (cm) : l'arme tenue par la main droite de Camille comme par celle du mannequin, à quelle distance tombent sa
    main gauche de sa prise et la crosse de son épaule (avec, en regard, la même distance sur le mannequin)."""
    ml = unreal.MathLibrary
    crosse = unreal.Vector(-33.07, -0.07, -6.3)                  # plaque de couche dans le repère de l'arme (referentiel.json, y inversé)
    r = {}
    for clip in NOTRES:
        a, b = origine[clip], sur_camille[f"A_{ARME}_{clip}"]
        gauche, ep, ep_m = [], [], []
        for k in range(21):
            t = a.get_play_length() * k / 20
            pa, pb = pose(a, t), pose(b, t, CORPS)
            os_ = lambda p, n: APE.get_bone_pose(p, n, MONDE)
            arme = os_(pa, "ik_hand_gun")
            arme_c = ml.compose_transforms(ml.make_relative_transform(arme, os_(pa, "hand_r")), os_(pb, "hand_r"))
            prise = ml.compose_transforms(ml.make_relative_transform(os_(pa, "hand_l"), arme), arme_c).translation
            gauche.append(ml.vector_distance(os_(pb, "hand_l").translation, prise))
            ep.append(ml.vector_distance(ml.transform_location(arme_c, crosse), os_(pb, "upperarm_r").translation))
            ep_m.append(ml.vector_distance(ml.transform_location(arme, crosse), os_(pa, "upperarm_r").translation))
        r[clip] = {"main_g_a_cote_cm": round(max(gauche), 1), "crosse_a_l_epaule_cm": round(sum(ep) / len(ep), 1),
                   "sur_le_mannequin_cm": round(sum(ep_m) / len(ep_m), 1)}
    return r


def epingle(c, nom, paires, de_la_source, avant_ik, **reglages):
    """Une opération « Pin Bones » : copie des os (source ou cible) sur les os d'IK de Camille, avant ou après le solveur."""
    i = c.add_retarget_op("/Script/IKRig.IKRetargetPinBoneOp")
    c.set_op_name(nom, i)
    if avant_ik:
        c.move_retarget_op_in_stack(c.get_index_of_op_by_name(nom), c.get_index_of_op_by_name("Run IK Rig"))
    oc = c.get_op_controller(c.get_index_of_op_by_name(nom))
    oc.clear_all_bone_pairs()
    for de, vers in paires:
        oc.set_bone_pair(de, vers)
    st = oc.get_settings()
    st.set_editor_property("skeleton_to_copy_from",
                           unreal.RetargetSourceOrTarget.SOURCE if de_la_source else unreal.RetargetSourceOrTarget.TARGET)
    st.set_editor_property("copy_scale", False)
    for k, v in reglages.items():
        st.set_editor_property(k, v)
    oc.set_settings(st)


def avec_weapon_goals():
    """Le retargeter des armes : celui du jeu (laissé tel quel pour la marche), plus les os d'IK suivis et « Weapon Goals »."""
    copie = "/Game/Pilote/RTG_Manny_Camille_Armes"
    EAL.delete_asset(copie)
    rtg = EAL.duplicate_asset(RTG, copie)
    c = unreal.IKRetargeterController.get_controller(rtg)
    # avant le solveur : l'arme dans la main droite, la main gauche à la même place sur l'arme que chez la source
    epingle(c, "VC IK arme", [("hand_r", "ik_hand_gun")], False, True, propagate_to_children=True)
    epingle(c, "VC IK main gauche", [("ik_hand_l", "ik_hand_l")], True, True,
            translation_mode=unreal.PinBoneTranslationMode.COPY_LOCAL_POSITION)
    # après le solveur : les os d'IK sur les mains et les pieds tels qu'ils sont finalement
    epingle(c, "VC IK fin", [("hand_r", "ik_hand_r"), ("foot_l", "ik_foot_l"), ("foot_r", "ik_foot_r")], False, False)
    # le retargeter du jeu coupe l'IK des bras (la marche garde la pose directe) : pour les armes, les mains suivent leurs buts
    run = next(k for k in range(c.get_num_retarget_ops()) if str(c.get_op_name(k)) == "Run IK Rig")
    oc = c.get_op_controller(run)
    st = oc.get_settings()
    chaines = list(st.get_editor_property("chains"))
    for x in chaines:
        if str(x.get_editor_property("target_chain_name")) in ("LeftArm", "RightArm"):
            x.set_editor_property("enable_ik", True)
    st.set_editor_property("chains", chaines)
    oc.set_settings(st)
    i = c.add_retarget_op("/Script/IKRig.IKRetargetWeaponGoalOp")
    nom = c.get_op_name(i)
    c.set_parent_op_by_name(nom, "Run IK Rig")
    log("pile :", [str(c.get_op_name(k)) for k in range(c.get_num_retarget_ops())])
    return rtg


def main():
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game"], True)
    origine = {clip: unreal.load_asset(f"/Game/Pilote/A_{ARME}_{clip}") for clip in NOTRES}
    chemins = [f"/Game/Pilote/A_{ARME}_{clip}" for clip in NOTRES]
    rapport = {"tel_quel": mesure(origine, retargete(chemins, unreal.load_asset(RTG), "/Game/Pilote/Camille"))}
    rapport["avec_weapon_goals"] = mesure(origine, retargete(chemins, avec_weapon_goals(), "/Game/Pilote/CamilleWG"))
    os_corps = [str(n) for n in APE.get_bone_names(APE.get_reference_pose(unreal.load_asset(CORPS).skeleton))]
    rapport["os_ik_de_camille"] = [n for n in os_corps if n.startswith("ik_")]
    for k, v in rapport.items():
        log(k, v)
    (DOSSIER / "camille_retarget.json").write_text(json.dumps(rapport, ensure_ascii=False, indent=1), encoding="utf-8")

    BASE.mkdir(parents=True, exist_ok=True)
    bases = retargete(sur_place([f"{ANIMS}/{p}" for p in BASES.values()]), unreal.load_asset(RTG), "/Game/Pilote/CamilleBase")
    for nom, a in [("corps", unreal.load_asset(CORPS)), *bases.items()]:
        t = unreal.AssetExportTask()
        t.object, t.filename = a, str(BASE / f"{nom}.fbx")
        t.automated, t.prompt, t.replace_identical = True, False, True
        t.exporter = unreal.SkeletalMeshExporterFBX() if nom == "corps" else unreal.AnimSequenceExporterFBX()
        o = unreal.FbxExportOption()
        o.set_editor_property("level_of_detail", False)
        o.set_editor_property("export_preview_mesh", False)
        t.options = o
        log("export", nom, unreal.Exporter.run_asset_export_task(t))
    # les yeux : les os du visage, dans le repère du personnage (le visage et le corps partagent la même origine)
    visage = "/Game/MetaHumans/MHC_Camille/Face/SKM_MHC_Camille_FaceMesh"
    t = unreal.AssetExportTask()
    t.object, t.filename = unreal.load_asset(visage), str(BASE / "visage.fbx")
    t.automated, t.prompt, t.replace_identical = True, False, True
    t.exporter = unreal.SkeletalMeshExporterFBX()
    o = unreal.FbxExportOption()
    o.set_editor_property("level_of_detail", False)
    o.set_editor_property("export_morph_targets", False)
    t.options = o
    log("export visage", unreal.Exporter.run_asset_export_task(t))
    for d in EAL.list_assets("/Game/MetaHumans/MHC_Camille/Face", recursive=True):
        m = unreal.load_asset(d.split(".")[0])
        if isinstance(m, unreal.SkeletalMesh):
            ref = APE.get_reference_pose(m.skeleton)
            noms = [str(n) for n in APE.get_bone_names(ref)]
            yeux = {n: [round(x, 2) for x in (lambda t: (t.x, t.y, t.z))(APE.get_bone_pose(ref, n, MONDE).translation)]
                    for n in noms if n in ("FACIAL_R_Eye", "FACIAL_L_Eye", "head")}
            if "FACIAL_R_Eye" in yeux:
                log("yeux", yeux)
                (BASE / "yeux.json").write_text(json.dumps(yeux), encoding="utf-8")
                break
    log("fini")


main()
