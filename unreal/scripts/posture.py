"""Posture du joueur (chantier M1 de docs/TODO.md) : pieds rapprochés, genoux un peu rentrés, bassin un peu plus mobile, pieds calés au sol.

Le joueur copie la pose du mannequin UEFN masqué (motion matching du Game Animation Sample, animations masculines) par le retargeter
`/Game/Camille/RTG_Manny_Camille` (noeud `RetargetPoseFromMesh` de `ABP_Camille`, voir `heros.py`). Ce script règle la pile d'opérations de ce
retargeter ; il ne touche ni `ABP_Moteur` (motion matching, futur slot de gestes M8), ni `ABP_Camille`, ni le visage, la robe ou la taille.

Sous-étapes (`VC_POSTURE=a,b`, défaut `explorer`) :
  tick       ABP_Camille : le corps tique après le mannequin masqué (évènement de mise à jour de heros.py, réécrit ; graphe d'animation inchangé)
  explorer   ne modifie rien : journal de la pile d'opérations du retargeter, chaînes, buts et solveurs des deux IK Rigs, os de référence des jambes
  regler     applique les réglages ci-dessous (rejouable : chaque réglage est écrit, pas ajouté) ; écrit l'étiquette `VC_posture` = VERSION
  retirer    remet les valeurs d'origine (celles lues au premier `regler`, gardées dans `Data/posture_origine.json`)

Sans interface (verrou `verrou_ue` du dossier des agents ; `-DisablePlugins=VCReglages` tant que ce greffon n'est pas compilé) :
    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript
        -script=E:/Cities/CityGame/unreal/scripts/posture.py -nullrhi -unattended -nosplash -stdout -DisablePlugins=VCReglages
Contrôle en jeu : `jeu_heros.py` avec `VC_PLANCHE=m1` (repos et marche, de face et de profil ; écart des chevilles dans `heros_mesures<ETIQ>.json`).

Réglages (variables d'environnement) :
  VC_POSTURE_RAPPROCHE  échelle de l'écart latéral des buts des pieds autour de la racine (op « Stride Warp », WarpSplay ; WarpForwards = 1 / échelle
                        pour garder la longueur du pas), 0,6
  VC_POSTURE_DECALAGE   cm ajoutés de chaque côté avant l'échelle (SidewaysOffset ; < 0 : vers l'axe), 0
  VC_POSTURE_GENOUX     degrés : genoux tournés vers l'axe (op « Align Pole Vector », avant le solveur ; mesuré : +6 sur la gauche écarte les genoux), 8
  VC_POSTURE_BASSIN     échelle du déplacement horizontal du bassin (op « Pelvis Motion », 1 = source), 1,15
  VC_POSTURE_POINTES_G / _D  degrés de lacet ajoutés aux pieds (> 0 : pointe vers l'extérieur ; op « Offset Goals »), 0 et -14
Les pieds suivent horizontalement ceux du mannequin (op « IK Chains », BlendToSource 1 en X et Y : jambes de même longueur, 81 et 82 cm), d'où
des pieds posés qui ne glissent pas plus que les siens ; hauteur et rotation restent retargetées. Le solveur FBIK de `IK_Camille` est tenu au bassin.
"""
import json
import os
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
EAL = unreal.EditorAssetLibrary
RTG = "/Game/Camille/RTG_Manny_Camille"
VERSION = "1"
ETAPES = [e for e in (ENV.get("VC_POSTURE") or "explorer").split(",") if e]
ORIGINE = PROJET / "Data" / "posture_origine.json"


def log(*a):
    unreal.log_warning("[posture] " + " ".join(str(x) for x in a))


def txt(s):
    try:
        return s.export_text()
    except Exception:
        return str(s)


def rig_infos(rig, nom):
    c = unreal.IKRigController.get_controller(rig)
    log(nom, ":", rig.get_path_name(), "maillage", c.get_skeletal_mesh().get_path_name() if c.get_skeletal_mesh() else None, "racine", c.get_retarget_root())
    for ch in c.get_retarget_chains():
        if "Leg" in str(ch.chain_name) or "Foot" in str(ch.chain_name) or str(ch.chain_name) in ("Spine", "Head"):
            log("  chaîne", txt(ch))
    for g in c.get_all_goals():
        log("  but", g.get_editor_property("goal_name"), "os", g.get_editor_property("bone_name"))
    for i in range(c.get_num_solvers()):
        log("  solveur", i, c.get_solver_type(i), "début", c.get_start_bone(i), "actif", c.get_solver_enabled(i))
    for os_ in ("pelvis", "thigh_l", "thigh_r", "calf_l", "calf_r", "foot_l", "foot_r", "ball_l", "ball_r"):
        try:
            t = c.get_ref_pose_transform_of_bone(os_)
            log("  réf", os_, t.translation, t.rotation.rotator())
        except Exception as e:
            log("  réf", os_, "?", str(e)[:80])


def explorer():
    r = unreal.load_asset(RTG)
    c = unreal.IKRetargeterController.get_controller(r)
    log("étiquette VC_posture :", EAL.get_metadata_tag(r, "VC_posture"))
    for cote in (unreal.RetargetSourceOrTarget.SOURCE, unreal.RetargetSourceOrTarget.TARGET):
        rig = c.get_ik_rig(cote)
        if rig:
            rig_infos(rig, str(cote))
    for i in range(c.get_num_retarget_ops()):
        oc = c.get_op_controller(i)
        log("op", i, c.get_op_name(i), type(oc).__name__ if oc else None, "actif", c.get_retarget_op_enabled(i))
        if oc is not None:
            try:
                log("   ", txt(oc.get_settings()))
            except Exception as e:
                log("    réglages illisibles", str(e)[:120])


# ------------------------------------------------------------------ réglages
RAPPROCHE = float(ENV.get("VC_POSTURE_RAPPROCHE") or 0.6)       # échelle de l'écart latéral des pieds autour de la racine (1 = source)
DECALAGE = float(ENV.get("VC_POSTURE_DECALAGE") or 0.0)         # cm, décalage latéral de chaque pied avant l'échelle (< 0 : vers l'axe)
BASSIN = float(ENV.get("VC_POSTURE_BASSIN") or 1.15)            # échelle du déplacement horizontal du bassin
GENOUX = float(ENV.get("VC_POSTURE_GENOUX") or 8.0)             # degrés : rotation des genoux vers l'axe (op « Align Pole Vector », avant le solveur)
POINTES_G = float(ENV.get("VC_POSTURE_POINTES_G") or 0.0)       # degrés de lacet ajoutés au pied gauche (> 0 : pointe vers l'extérieur)
POINTES_D = float(ENV.get("VC_POSTURE_POINTES_D") or -14.0)     # idem pied droit (le pied droit retargeté s'ouvre de 26° au repos, 36 à 46° en marche ; le gauche 15°)
JAMBES = ("LeftLeg", "RightLeg")
OP_IK, OP_ECART, OP_POINTES, OP_GENOUX = "M1 Pieds IK", "M1 Ecart des pieds", "M1 Pointes", "M1 Genoux"


def regle(st, nom, v):
    """Écrit une propriété d'une structure (nom en snake_case, essaie aussi sans le « b » des booléens)."""
    for n in (nom, nom[2:] if nom.startswith("b_") else "b_" + nom):
        try:
            st.set_editor_property(n, v)
            return
        except Exception:
            pass
    raise RuntimeError(f"propriété introuvable : {nom} sur {type(st).__name__}")


def lit(st, nom):
    for n in (nom, nom[2:] if nom.startswith("b_") else "b_" + nom):
        try:
            return st.get_editor_property(n)
        except Exception:
            pass
    raise RuntimeError(f"propriété introuvable : {nom} sur {type(st).__name__}")


def index_op(c, nom):
    i = c.get_index_of_op_by_name(nom)
    return i if i is not None and i >= 0 else -1


def index_type(c, type_):
    for i in range(c.get_num_retarget_ops()):
        if c.get_op_type_by_name(c.get_op_name(i)).endswith(type_):
            return i
    return -1


def ajoute_op(c, type_, nom):
    """Op enfant de « Run IK Rig » (parent trouvé par le moteur), renommée ; rejouable : réutilise l'op du même nom."""
    i = index_op(c, nom)
    if i < 0:
        i = c.add_retarget_op(f"/Script/IKRig.{type_}")
        if i < 0:
            raise RuntimeError(f"op {type_} non ajoutée")
        c.run_op_initial_setup(i)
        c.set_op_name(nom, i)
        i = index_op(c, nom)
    log("op", nom, "à l'index", i, "parent", c.get_parent_op_by_name(nom))
    return i


def solveur_jambes(rig):
    """FBIK de IK_Camille : bassin tenu à la pose d'entrée (seules les jambes se plient vers les buts des pieds ; les bras gardent la pose FK)."""
    rc = unreal.IKRigController.get_controller(rig)
    sc = rc.get_solver_controller(0)
    st = sc.get_solver_settings()
    avant = str(lit(st, "root_behavior"))
    regle(st, "root_behavior", unreal.PBIKRootBehavior.PIN_TO_INPUT)
    sc.set_solver_settings(st)
    EAL.save_loaded_asset(rig)
    return avant


def regler():
    r = unreal.load_asset(RTG)
    c = unreal.IKRetargeterController.get_controller(r)
    origine = {}
    # 1. Run IK Rig : allumé, jambes seules
    i_run = index_type(c, "IKRetargetRunIKRigOp")
    origine["run_ik_actif"] = c.get_retarget_op_enabled(i_run)
    oc = c.get_op_controller(i_run)
    st = oc.get_settings()
    ch = list(lit(st, "chains"))
    for x in ch:
        regle(x, "enable_ik", str(x.get_editor_property("target_chain_name")) in JAMBES)
    regle(st, "chains", ch)
    oc.set_settings(st)
    c.set_retarget_op_enabled(i_run, True)
    origine["fbik_root_behavior"] = solveur_jambes(c.get_ik_rig(unreal.RetargetSourceOrTarget.TARGET))
    # 2. buts des pieds : position horizontale du pied du mannequin (jambes de même longueur : 81 et 82 cm), hauteur et rotation retargetées
    i = ajoute_op(c, "IKRetargetIKChainsOp", OP_IK)
    oc = c.get_op_controller(i)
    st = oc.get_settings()
    ch = list(lit(st, "chains_to_retarget"))
    for x in ch:
        jambe = str(x.get_editor_property("target_chain_name")) in JAMBES
        regle(x, "enable_ik", jambe)
        regle(x, "blend_to_source", 1.0 if jambe else 0.0)
        regle(x, "blend_to_source_translation", 1.0)
        regle(x, "blend_to_source_rotation", 0.0)
        regle(x, "blend_to_source_weights", unreal.Vector(1.0, 1.0, 0.0))
    regle(st, "chains_to_retarget", ch)
    oc.set_settings(st)
    # 3. écart des pieds : échelle latérale autour de la racine (l'échelle avant compense celle de l'écartement : la longueur du pas ne change pas)
    i = ajoute_op(c, "IKRetargetStrideWarpingOp", OP_ECART)
    oc = c.get_op_controller(i)
    st = oc.get_settings()
    ch = list(lit(st, "chain_settings"))
    for x in ch:
        regle(x, "enable_stride_warping", str(x.get_editor_property("target_chain_name")) in JAMBES)
    regle(st, "chain_settings", ch)
    regle(st, "direction_source", unreal.WarpingDirectionSource.ROOT_BONE)
    regle(st, "forward_direction", unreal.BasicAxis.Y)
    regle(st, "warp_splay", RAPPROCHE)
    regle(st, "warp_forwards", 1.0 / max(RAPPROCHE, 0.05))
    regle(st, "sideways_offset", DECALAGE)
    regle(st, "alpha", 1.0)
    oc.set_settings(st)
    log("écart :", txt(oc.get_settings()))
    # 4. ouverture des pointes (lacet dans le repère du composant), seulement si demandée
    if POINTES_G or POINTES_D:
        i = ajoute_op(c, "IKRetargetOffsetGoalsOp", OP_POINTES)
        oc = c.get_op_controller(i)
        st = oc.get_settings()
        ch = list(lit(st, "chains"))
        for x in ch:
            n = str(x.get_editor_property("target_chain_name"))
            regle(x, "alpha", 1.0 if n in JAMBES else 0.0)
            yaw = {"LeftLeg": -POINTES_G, "RightLeg": POINTES_D}.get(n, 0.0)     # avant = +Y du composant, gauche = +X : un lacet > 0 tourne la pointe vers la droite
            regle(x, "global_rotation_offset", unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
        regle(st, "chains", ch)
        oc.set_settings(st)
        log("pointes :", txt(oc.get_settings()))
    elif index_op(c, OP_POINTES) >= 0:
        c.remove_retarget_op(index_op(c, OP_POINTES))
    # 5. genoux : axe du genou tourné vers l'intérieur dans la pose FK (le solveur part de cette pose), op placée juste après « FK Chains »
    if GENOUX:
        i = index_op(c, OP_GENOUX)
        if i < 0:
            i = c.add_retarget_op("/Script/IKRig.IKRetargetAlignPoleVectorOp")
            c.run_op_initial_setup(i)
            c.set_op_name(OP_GENOUX, i)
            i = index_op(c, OP_GENOUX)
        c.move_retarget_op_in_stack(i, index_type(c, "IKRetargetFKChainsOp") + 1)
        i = index_op(c, OP_GENOUX)
        oc = c.get_op_controller(i)
        st = oc.get_settings()
        ch = list(lit(st, "chains_to_align"))
        for x in ch:
            n = str(x.get_editor_property("target_chain_name"))
            regle(x, "enabled", n in JAMBES)
            regle(x, "align_alpha", 0.0)                       # garde l'axe du genou retargeté, n'ajoute que le décalage
            regle(x, "static_angular_offset", {"LeftLeg": -GENOUX, "RightLeg": GENOUX}.get(n, 0.0))
        regle(st, "chains_to_align", ch)
        oc.set_settings(st)
        log("genoux : index", i, txt(oc.get_settings()))
    elif index_op(c, OP_GENOUX) >= 0:
        c.remove_retarget_op(index_op(c, OP_GENOUX))
    # 6. bassin
    i_p = index_type(c, "IKRetargetPelvisMotionOp")
    oc = c.get_op_controller(i_p)
    st = oc.get_settings()
    origine["bassin_scale_horizontal"] = lit(st, "scale_horizontal")
    regle(st, "scale_horizontal", BASSIN)
    oc.set_settings(st)
    if not ORIGINE.exists():
        ORIGINE.write_text(json.dumps(origine, indent=1), encoding="utf-8")
    EAL.set_metadata_tag(r, "VC_posture", VERSION)
    EAL.save_loaded_asset(r)
    log("réglé : rapprochement", RAPPROCHE, "décalage", DECALAGE, "bassin", BASSIN, "pointes", POINTES_G, POINTES_D)


def retirer():
    r = unreal.load_asset(RTG)
    c = unreal.IKRetargeterController.get_controller(r)
    o = json.loads(ORIGINE.read_text(encoding="utf-8")) if ORIGINE.exists() else {"run_ik_actif": False, "bassin_scale_horizontal": 1.0}
    for nom in (OP_GENOUX, OP_POINTES, OP_ECART, OP_IK):
        if index_op(c, nom) >= 0:
            c.remove_retarget_op(index_op(c, nom))
    c.set_retarget_op_enabled(index_type(c, "IKRetargetRunIKRigOp"), bool(o.get("run_ik_actif")))
    oc = c.get_op_controller(index_type(c, "IKRetargetPelvisMotionOp"))
    st = oc.get_settings()
    regle(st, "scale_horizontal", float(o.get("bassin_scale_horizontal", 1.0)))
    oc.set_settings(st)
    EAL.set_metadata_tag(r, "VC_posture", "")
    EAL.save_loaded_asset(r)
    log("réglages M1 retirés (le solveur de IK_Camille reste tenu au bassin : sans effet tant que Run IK Rig est éteint)")


def tick():
    """ABP_Camille : réécrit l'évènement de mise à jour de heros.py (tick du corps après celui du mannequin masqué) ; graphe d'animation inchangé."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import heros
    abp = unreal.load_asset(heros.ABP)
    if "bTickApresSource" not in {str(n) for n in heros.L.list_member_variable_names(abp)}:
        heros.L.add_member_variable(abp, "bTickApresSource", heros.L.get_basic_type_by_name("bool"))
        heros.L.compile_blueprint(abp)
    ok = heros.ecrit(heros.BPT, f"{heros.ABP}.ABP_{heros.NOM}", heros.dsl_abp_update(), "ABP_Camille.update")
    abp = unreal.load_asset(heros.ABP)
    heros.L.compile_blueprint(abp)
    EAL.save_asset(heros.ABP)
    log("ABP_Camille : mise à jour", "écrite" if ok else "NON écrite")


def main():
    if "tick" in ETAPES:
        tick()
    if "explorer" in ETAPES:
        explorer()
    if "retirer" in ETAPES:
        retirer()
    if "regler" in ETAPES:
        regler()
        explorer()
    log("terminé")


main()
