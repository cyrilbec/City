"""Ragdoll actif (chantier M29, voir docs/UNREAL.md, « Ragdoll actif ») : les assets du greffon VCPhysique.

Sous-étapes (`VC_PHYSIQUE=a,b`, défaut `asset,anims,passants`) :
  explorer  ne modifie rien : PhysicsAsset du mannequin, du corps MetaHuman, de PA_Camille ; corps, formes, contraintes ; composants de BP_Camille.
  asset     `/Game/Physique/PA_CamillePhysique` : copie de `PA_UEFN_Mannequin` (réglé par le Game Animation Sample pour le ragdoll), aperçu sur le
            corps de Camille. Les fichiers d'origine ne sont pas modifiés.
  passants  `PA_Passant_F` et `PA_Passant_M` (squelettes Biped des passants) : créés d'après un personnage de chaque sexe.
  anims     relevés (face et dos) : racine verrouillée, comme les autres animations jouées hors d'ABP_Moteur.

    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript
        -script=E:/Cities/CityGame/unreal/scripts/physique.py -nullrhi -unattended -nosplash -stdout
"""
import os

import unreal

EAL = unreal.EditorAssetLibrary
ETAPES = [e for e in (os.environ.get("VC_PHYSIQUE") or "asset,anims,passants").split(",") if e]
SOURCE = "/Game/Characters/UEFN_Mannequin/Rigs/PA_UEFN_Mannequin"
CIBLE = "/Game/Physique/PA_CamillePhysique"
RAGDOLL = "/Game/Characters/UEFN_Mannequin/Animations/Ragdoll/"


def log(*a):
    unreal.log_warning("[physique] " + " ".join(str(x) for x in a))


def corps_camille():
    """Maillage du composant Body du MetaHuman (dossier /Game/MetaHumans/MHC_Camille/Body)."""
    for a in unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_path("/Game/MetaHumans/MHC_Camille/Body", recursive=True):
        if str(a.asset_class_path.asset_name) == "SkeletalMesh":
            return a.get_asset()
    return None


def decrit(chemin):
    pa = unreal.load_asset(chemin)
    if pa is None:
        log("absent :", chemin)
        return
    res = []
    try:
        for bs in pa.get_editor_property("skeletal_body_setups"):
            g = bs.get_editor_property("agg_geom")
            f = []
            for e in g.get_editor_property("sphyl_elems"):
                f.append("capsule r%.1f l%.1f" % (e.get_editor_property("radius"), e.get_editor_property("length")))
            for n in ("sphere_elems", "box_elems", "convex_elems", "tapered_capsule_elems"):
                k = len(g.get_editor_property(n))
                if k:
                    f.append("%s x%d" % (n, k))
            res.append("%s(%s)" % (bs.get_editor_property("bone_name"), ", ".join(f)))
    except Exception as ex:
        res.append("corps illisibles : " + str(ex)[:200])
    log(chemin, len(res), "corps :", "; ".join(res))
    try:
        log("contraintes :", len(pa.get_editor_property("constraint_setup")))
    except Exception as ex:
        log("contraintes illisibles :", str(ex)[:150])


def explorer():
    decrit(SOURCE)
    decrit("/Game/Camille/PA_Camille")
    c = corps_camille()
    log("corps MetaHuman :", c.get_path_name() if c else None, "; PhysicsAsset :", c.get_editor_property("physics_asset") if c else None)
    if c:
        pa = c.get_editor_property("physics_asset")
        if pa:
            decrit(pa.get_path_name().split(".")[0])
    bp = unreal.load_asset("/Game/MetaHumans/MHC_Camille/BP_MHC_Camille")
    if bp:
        ss = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
        for h in ss.k2_gather_subobject_data_for_blueprint(bp):
            o = unreal.SubobjectDataBlueprintFunctionLibrary.get_associated_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h))
            if isinstance(o, unreal.SkinnedMeshComponent):
                m = None
                try:
                    m = o.get_editor_property("animation_mode"), o.get_editor_property("anim_class")
                except Exception:
                    pass
                log("composant", o.get_name(), type(o).__name__, m)
    for n in ("M_ragdoll_getup_stand_F", "M_ragdoll_getup_stand_B"):
        a = unreal.load_asset(RAGDOLL + n)
        if a:
            r = []
            for t in (0.0, a.get_play_length() * 0.5, a.get_play_length()):
                p, ro = (unreal.AnimationLibrary.get_bone_pose_for_time(a, b, t, False) for b in ("pelvis", "root"))
                r.append("t%.2f bassin z %.0f racine %.0f,%.0f" % (t, p.translation.z, ro.translation.x, ro.translation.y))
            log(n, "durée %.2f" % a.get_play_length(), r)


def asset():
    if not EAL.does_asset_exist(CIBLE):
        if EAL.duplicate_asset(SOURCE, CIBLE) is None:
            raise RuntimeError("copie de PA_UEFN_Mannequin impossible")
    pa = unreal.load_asset(CIBLE)
    c = corps_camille()
    if c:
        for n in ("preview_skeletal_mesh",):
            try:
                pa.set_editor_property(n, c)
            except Exception as ex:
                log("aperçu non posé :", str(ex)[:100])
    EAL.save_asset(CIBLE, only_if_is_dirty=False)
    decrit(CIBLE)


def passants():
    sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    faits = set()
    for a in reg.get_assets_by_path("/Game/Passants/Personnages", recursive=True):
        if str(a.asset_class_path.asset_name) != "SkeletalMesh":
            continue
        m = a.get_asset()
        sk = m.get_editor_property("skeleton")
        sexe = str(sk.get_name())[-1]
        if sexe not in "FM" or sexe in faits:
            continue
        chemin = f"/Game/Physique/PA_Passant_{sexe}"
        if not EAL.does_asset_exist(chemin):
            avant = m.get_editor_property("physics_asset")
            r = sub.create_physics_asset_at_path(m, chemin, False)
            log("PA_Passant", sexe, "d'après", m.get_name(), r, "; physique d'origine", avant)
            pa = unreal.load_asset(chemin)
            if pa is None:
                log("ÉCHEC :", chemin, "non créé")
                continue
            EAL.save_loaded_asset(pa)
        faits.add(sexe)
    log("physique des passants :", sorted(faits))


def anims():
    for n in ("M_ragdoll_getup_stand_F", "M_ragdoll_getup_stand_B"):
        a = unreal.load_asset(RAGDOLL + n)
        if not a:
            log("ABSENT :", n, "(copier depuis le Game Animation Sample, même chemin)")
            continue
        avant = (a.get_editor_property("enable_root_motion"), a.get_editor_property("force_root_lock"))
        if avant != (True, True):
            a.set_editor_property("enable_root_motion", True)
            a.set_editor_property("force_root_lock", True)
            EAL.save_loaded_asset(a)
        log(n, "racine verrouillée, avant :", avant)


for nom, f in (("asset", asset), ("anims", anims), ("passants", passants), ("explorer", explorer)):
    if nom in ETAPES:
        f()
log("terminé")
