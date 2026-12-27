"""Essai des animations génériques : actifs de la voie « native » d'Unreal, pour la comparaison (docs/ANIMATIONS_GENERIQUES.md).

Ne modifie aucun actif du jeu : tout est copié ou créé dans `/Game/Essais/AnimGenerique`.
- `RTG_Manny_Camille_IK`, `RTG_Manny_Remy_IK` : copies des retargeters du jeu, IK des bras allumée aux deux endroits (opération des chaînes IK et
  « Run IK Rig ») ; l'IK Rig cible est copié aussi (`IK_Camille_Bras`, `IK_Remy_Bras`).
- `RTG_VC_<passant>` : corps de référence Rocketbox vers chaque passant de l'essai, IK des bras allumée, plus ses deux IK Rigs.

    UnrealEditor-Cmd.exe <projet> -run=pythonscript -script=E:/Cities/CityGame/unreal/scripts/generique_natif.py -nullrhi -unattended
"""
import json
from pathlib import Path

import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
D = "/Game/Essais/AnimGenerique"
DONNEES = Path(unreal.Paths.project_dir()).resolve().parent.parent / "data" / "anim_generique"
BRAS = ("LeftArm", "RightArm")


def log(*a):
    unreal.log_warning("[natif] " + " ".join(str(x) for x in a))


def lit(st, nom):
    try:
        return st.get_editor_property(nom)
    except Exception:
        return None


def regle(st, nom, v):
    st.set_editor_property(nom, v)


def bras_ik(rtg):
    """IK des bras dans toutes les opérations qui la coupent ; rend le nombre de chaînes allumées."""
    c = unreal.IKRetargeterController.get_controller(rtg)
    n = 0
    for i in range(c.get_num_retarget_ops()):
        oc = c.get_op_controller(i)
        if oc is None:
            continue
        st = oc.get_settings()
        for prop in ("chains_to_retarget", "chains"):
            ch = lit(st, prop)
            if ch is None:
                continue
            ch = list(ch)
            touche = False
            for x in ch:
                if str(x.get_editor_property("target_chain_name")) in BRAS and lit(x, "enable_ik") is not None:
                    regle(x, "enable_ik", True)
                    n += 1
                    touche = True
            if touche:
                regle(st, prop, ch)
                oc.set_settings(st)
                c.set_retarget_op_enabled(i, True)
                log("  IK des bras :", c.get_op_name(i))
    return n


def decrit(rig):
    c = unreal.IKRigController.get_controller(rig)
    maillage = c.get_skeletal_mesh()
    log(rig.get_name(), "maillage", maillage.get_path_name() if maillage else None)
    log("  buts", [(str(g.get_editor_property("goal_name")), str(g.get_editor_property("bone_name"))) for g in c.get_all_goals()])
    for i in range(c.get_num_solvers()):
        log("  solveur", i, c.get_solver_type(i), "début", c.get_start_bone(i), "actif", c.get_solver_enabled(i))
    log("  chaînes", [str(x.chain_name) for x in c.get_retarget_chains()])


def neuf(nom, classe, factory):
    p = f"{D}/{nom}"
    if EAL.does_asset_exist(p):
        EAL.delete_asset(p)
    return AT.create_asset(nom, D, classe, factory)


def copie(source, nom):
    p = f"{D}/{nom}"
    if EAL.does_asset_exist(p):
        EAL.delete_asset(p)
    a = EAL.duplicate_asset(source, p)
    if a is None:
        raise RuntimeError(f"copie impossible : {source}")
    return a


def heros(nom):
    rtg = copie(f"/Game/Camille/RTG_Manny_{nom}", f"RTG_Manny_{nom}_IK")
    c = unreal.IKRetargeterController.get_controller(rtg)
    cible = c.get_ik_rig(unreal.RetargetSourceOrTarget.TARGET)
    rig = copie(cible.get_path_name().split(".")[0], f"IK_{nom}_Bras")
    c.set_ik_rig(unreal.RetargetSourceOrTarget.TARGET, rig)
    n = bras_ik(rtg)
    decrit(rig)
    for x in (rtg, rig):
        EAL.save_loaded_asset(x)
    log(nom, ":", n, "chaînes de bras avec IK")


def rig_rocketbox(nom, sk):
    """IK Rig d'un Rocketbox, écrit à la main : la génération automatique d'Unreal 5.9 ne reconnaît pas ce squelette (« No characterization
    template fits »). Mêmes noms de chaînes et de buts que IK_UEFN_Mannequin, pour que l'association soit exacte."""
    rig = neuf(nom, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    c = unreal.IKRigController.get_controller(rig)
    c.set_skeletal_mesh(sk)
    os_ = lambda n: unreal.Name("Bip01-" + n.replace(" ", "-"))
    chaine = lambda n, a, b, but="": c.add_retarget_chain(n, a, b, but or "None")
    c.set_retarget_root(os_("Pelvis"))
    buts = []
    for cote, k in (("Left", "L"), ("Right", "R")):
        for but, bout in ((cote + "FootIK", k + " Foot"), (cote + "HandIK", k + " Hand")):
            c.add_new_goal(but, os_(bout))
            buts.append(but)
    chaine("Root", "root", "root")
    chaine("Spine", os_("Spine"), os_("Spine2"))
    chaine("Neck", os_("Neck"), os_("Neck"))
    chaine("Head", os_("Head"), os_("Head"))
    for cote, k in (("Left", "L"), ("Right", "R")):
        chaine(cote + "Leg", os_(k + " Thigh"), os_(k + " Foot"), cote + "FootIK")
        chaine(cote + "Toe", os_(k + " Toe0"), os_(k + " Toe0"))
        chaine(cote + "Clavicle", os_(k + " Clavicle"), os_(k + " Clavicle"))
        chaine(cote + "Arm", os_(k + " UpperArm"), os_(k + " Hand"), cote + "HandIK")
        for i, doigt in enumerate(("Thumb", "Index", "Middle", "Ring", "Pinky")):
            chaine(cote + doigt, os_(f"{k} Finger{i}"), os_(f"{k} Finger{i}2"))
    n = c.add_solver("/Script/IKRig.IKRigFullBodyIKSolver")
    c.set_start_bone(os_("Pelvis"), n)
    for but in buts:
        c.connect_goal_to_solver(but, n)
    # bassin tenu à la pose reçue, comme pour IK_Camille (posture.py) : seuls les membres vont aux buts
    sc = c.get_solver_controller(n)
    st = sc.get_solver_settings()
    st.set_editor_property("root_behavior", unreal.PBIKRootBehavior.PIN_TO_INPUT)
    sc.set_solver_settings(st)
    return rig


def reciblage(nom, a, b, src, tgt):
    r = neuf(f"RTG_VC_{nom}", unreal.IKRetargeter, unreal.IKRetargetFactory())
    c = unreal.IKRetargeterController.get_controller(r)
    s, t = unreal.RetargetSourceOrTarget.SOURCE, unreal.RetargetSourceOrTarget.TARGET
    c.set_ik_rig(s, a)
    c.set_ik_rig(t, b)
    c.set_preview_mesh(s, src)
    c.set_preview_mesh(t, tgt)
    c.add_default_ops()
    for cote, rig in ((s, a), (t, b)):
        c.assign_ik_rig_to_all_ops(cote, rig)
    c.auto_map_chains(unreal.AutoMapChainType.EXACT, True)
    c.auto_align_all_bones(t)
    # la racine ne bouge pas (c'est le personnage qui se déplace) ; sur le mannequin, cette opération prend le bassin pour racine et l'envoie au sol
    for i in range(c.get_num_retarget_ops()):
        if str(c.get_op_name(i)) == "Root Motion":
            c.set_retarget_op_enabled(i, False)
    log(nom, "opérations", [str(c.get_op_name(i)) for i in range(c.get_num_retarget_ops())])
    return r


def passant(nom, maillage, ref):
    src, tgt = unreal.load_asset(ref), unreal.load_asset(maillage)
    a = rig_rocketbox(f"IK_VC_ref_{nom}", src)
    if nom == "mannequin":
        b = copie("/Game/Characters/UEFN_Mannequin/Rigs/IK_UEFN_Mannequin", f"IK_VC_{nom}")
    else:
        b = rig_rocketbox(f"IK_VC_{nom}", tgt)
    r = reciblage(nom, a, b, src, tgt)
    n = bras_ik(r)
    decrit(b)
    for x in (a, b, r):
        EAL.save_loaded_asset(x)
    log(nom, ":", n, "chaînes de bras avec IK")


def main():
    familles = json.loads((DONNEES / "familles.json").read_text(encoding="utf-8"))
    essai = json.loads((DONNEES / "essai.json").read_text(encoding="utf-8"))
    for nom in ("Camille", "Remy"):
        if EAL.does_asset_exist(f"{D}/RTG_Manny_{nom}_IK") and EAL.does_asset_exist(f"{D}/IK_{nom}_Bras"):
            log(nom, ": copies déjà là (supprimer /Game/Essais/AnimGenerique pour les refaire)")
        else:
            heros(nom)
    for nom, x in essai["passants"].items():
        passant(nom, x["maillage"], familles["reference"]["corps"])
    # premier report du joueur : corps de référence vers le mannequin du promeneur, IK des bras allumée lui aussi
    passant("mannequin", "/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin", familles["reference"]["corps"])
    log("fini")


main()
