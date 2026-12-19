"""Motion matching du promeneur à partir du « Game Animation Sample » d'Epic (chantier 6, phase 2). Étape à part, jamais dans le plan incrémental.

Les animations migrées sont dans `/Game/Characters/UEFN_Mannequin` (marche, course, sprint, repos : 204 Mo, voir `docs/UNREAL.md`).
Elles sont faites pour le mannequin UEFN (`SK_UEFN_Mannequin`) : ce mannequin, invisible, joue le motion matching ; les corps visibles (le mannequin
actuel, puis Camille) recopient sa pose par un retarget (`RetargetPoseFromMesh`, comme `BP_Kellan` dans l'exemple d'Epic).

Sous-étapes, `VC_MM=a,b,c` (défaut `explorer`) :
  explorer   : ne modifie rien ; écrit dans le journal les bases migrées, leurs schémas et les propriétés des nœuds d'animation utiles (outil `Schema`)
  normes     : crée `/Game/Promeneur/PSN_Promeneur` (jeu de normalisation des bases migrées)
  abp        : crée `/Game/Promeneur/ABP_Moteur` (Blueprint d'animation du mannequin UEFN, motion matching) et le compile
  retarget   : crée `/Game/Promeneur/RTG_UEFN_Manny` (IK Retargeter UEFN -> mannequin du projet)
  brancher   : ajoute à `BP_Promeneur` le composant invisible « Moteur » et fait jouer au mannequin visible `ABP_Promeneur_MM` (retarget) ;
               `VC_MM_RETIRER=1` remet l'ancien Blueprint d'animation `ABP_Promeneur`

Lancement (éditeur avec fenêtre ; verrous `verrou_ue` et `verrou` du dossier de travail des agents) :
    UnrealEditor.exe VieuxCarre.uproject -ExecCmds="py E:/Cities/CityGame/unreal/scripts/mouvement.py" ...
"""
import json
import os
import re
import time

import unreal

ENV = os.environ
ANIM = "/Game/Promeneur"
UEFN = "/Game/Characters/UEFN_Mannequin"
BASES = UEFN + "/Animations/MotionMatchingData/Databases/Relaxed"
SCHEMAS = UEFN + "/Animations/MotionMatchingData/Schemas"
SKM_UEFN = UEFN + "/Meshes/SKM_UEFN_Mannequin"
MANNY = "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"
BPT = "BlueprintToolsets.BlueprintDslToolset"
ABT = "AnimBlueprintToolset.AnimBlueprintDslToolset"
L = unreal.BlueprintEditorLibrary
EAL = unreal.EditorAssetLibrary

# bases utiles à une promenade : repos, demi-tour sur place, marche (boucles, départs, arrêts, pivots, virages), petite course, course, sprint
BASES_UTILES = [
    "Stand_Idles", "Stand_TurnInPlace",
    "Stand_Walk_Loops", "Stand_Walk_Starts", "Stand_Walk_Stops", "Stand_Walk_Pivots", "Stand_Walk_F_Turns",
    "Stand_Run_Loops", "Stand_Run_Starts", "Stand_Run_Stops", "Stand_Run_Pivots", "Stand_Run_F_Turns", "Stand_Run_F_GaitTransitions",
    "Stand_Sprint_Loops", "Stand_Sprint_Starts", "Stand_Sprint_Stops", "Stand_Sprint_Pivots", "Stand_Sprint_Turns",
]


def log(*a):
    unreal.log_warning("[mouvement] " + " ".join(str(x) for x in a))


def dsl(toolset, outil, **args):
    r = unreal.ToolsetRegistry.execute_tool(toolset, outil, json.dumps(args), None)
    for _ in range(6000):
        if r.is_complete:
            break
        time.sleep(0.01)
    err = str(r.error or "")
    if err:
        return False, err
    try:
        return True, json.loads(r.value).get("returnValue")
    except Exception:
        return True, str(r.value)


def bases():
    """Les bases migrées qui existent."""
    out = []
    for n in BASES_UTILES:
        p = f"{BASES}/PSD_Relaxed_{n}"
        if EAL.does_asset_exist(p):
            out.append(p)
        else:
            log("base absente :", n)
    return out


def explorer():
    for p in bases():
        d = unreal.load_asset(p)
        if not d:
            log("illisible :", p)
            continue
        schema = d.get_editor_property("schema")
        try:
            nb = len(d.get_editor_property("animation_assets"))
        except Exception as e:
            nb = "?" + str(e)[:60]
        log(p.split("/")[-1], "schéma", schema.get_name() if schema else None, "animations", nb)
    for nd in ("MotionMatching", "PoseSearchHistoryCollector", "BlendStack", "RetargetPoseFromMesh"):
        ok, v = dsl(ABT, "Schema", AssetPath="/Game/Promeneur/ABP_Promeneur.ABP_Promeneur", NodeType=nd)
        log("Schema", nd, ":", (str(v) if ok else "ÉCHEC " + str(v))[:3500].replace("\n", " "))
    for cls in ("PoseSearchNormalizationSet", "PoseSearchTrajectoryData", "TransformTrajectory"):
        log("classe", cls, bool(getattr(unreal, cls, None)))


def explorer2():
    d = unreal.load_asset(f"{BASES}/PSD_Relaxed_Stand_Walk_Starts")
    log("dir db", [x for x in dir(d) if not x.startswith("_")][:80])
    for n in ("animation_assets", "database_animation_assets", "assets", "animations"):
        try:
            v = d.get_editor_property(n)
            log("propriété", n, len(v), type(v[0]).__name__ if v else None)
            if v:
                log("entrée", [x for x in dir(v[0]) if not x.startswith("_")][:60])
                log("entrée0", str(v[0])[:600])
        except Exception as e:
            log("pas", n, str(e)[:80])
    for k in ("PSS_Default", "PSS_Relaxed_Loops"):
        sc = unreal.load_asset(f"{SCHEMAS}/{k}")
        log("schéma", k, bool(sc), [x for x in dir(sc) if not x.startswith("_")][:60] if sc else "")
    for c in ("PoseSearchDatabase", "PoseSearchSchema", "PoseSearchNormalizationSet", "PoseSearchDatabaseFactory", "PoseSearchNormalizationSetFactory", "PoseSearchSchemaFactory", "MotionMatchingAnimNodeLibrary", "PoseSearchLibrary"):
        k = getattr(unreal, c, None)
        log("unreal." + c, bool(k), [x for x in dir(k) if not x.startswith("_")][:40] if k else "")


def os_bones():
    sk = unreal.load_asset(UEFN + "/Meshes/SK_UEFN_Mannequin")
    try:
        n = [str(b) for b in unreal.AnimationLibrary.get_skeleton_bone_names(sk)] if hasattr(unreal.AnimationLibrary, "get_skeleton_bone_names") else []
    except Exception as e:
        n = ["err " + str(e)[:80]]
    return n


def explorer3():
    n = os_bones()
    log("os", len(n), n[:200])
    sc = unreal.load_asset(f"{SCHEMAS}/PSS_Relaxed_Loops")
    for pr in ("channels", "sample_rate", "skeleton", "schema_cardinality", "bone_references"):
        try:
            v = sc.get_editor_property(pr)
            log("schéma", pr, str(v)[:700])
        except Exception as e:
            log("schéma sans", pr, str(e)[:60])
    d = unreal.load_asset(f"{BASES}/PSD_Relaxed_Stand_Walk_Starts")
    a = d.get_animation_asset(0)
    log("anim0", str(a)[:600], d.get_num_animation_assets())
    log("anim0 props", [x for x in dir(a) if not x.startswith("_")][:60] if a else "")


def abp_essai():
    nom = ENV.get("VC_MM_ABP") or "ABP_Moteur"
    cible = f"{ANIM}/{nom}"
    if not EAL.does_asset_exist(cible):
        f = unreal.AnimBlueprintFactory()
        f.set_editor_property("target_skeleton", unreal.load_asset(UEFN + "/Meshes/SK_UEFN_Mannequin").skeleton if hasattr(unreal.load_asset(UEFN + "/Meshes/SK_UEFN_Mannequin"), "skeleton") else unreal.load_asset(UEFN + "/Meshes/SK_UEFN_Mannequin"))
        f.set_editor_property("parent_class", unreal.AnimInstance)
        abp = unreal.AssetToolsHelpers.get_asset_tools().create_asset(nom, ANIM, unreal.AnimBlueprint, f)
        log("créé", abp)
    abp = unreal.load_asset(cible)
    ref = f"{cible}.{nom}"
    db = f"{BASES}/PSD_Relaxed_Stand_Walk_Loops.PSD_Relaxed_Stand_Walk_Loops"
    texte = f"""(animgraph `AnimGraph`
  (bind MM (`MotionMatching` :`Database` {db} :`BlendTime` 0.2 :`bUseInertialBlend` true))
  (bind Hist (`PoseSearchHistoryCollector` :`Source` MM :`PoseCount` 40 :`SamplingInterval` 0.04 :`bGenerateTrajectory` true :`TrajectoryHistoryCount` 10 :`TrajectoryPredictionCount` 8 :`PredictionSamplingInterval` 0.2
    :`CollectedBones` [(struct :`BoneName` pelvis) (struct :`BoneName` foot_l) (struct :`BoneName` foot_r) (struct :`BoneName` hand_l) (struct :`BoneName` hand_r) (struct :`BoneName` head)]))
  (bind Root_0 (`Root` :`Result` Hist)))
"""
    ok, v = dsl(ABT, "Write", AssetPath=ref, Dsl=texte, Scope="AnimGraph")
    log("Write AnimGraph", ok, str(v)[:1500])
    L.compile_blueprint(abp)
    ok, v = dsl(ABT, "Read", AssetPath=ref, Scope="AnimGraph", bIncludePositions=False)
    log("Read", str(v)[:1500].replace("\n", " "))
    EAL.save_loaded_asset(abp)


ETAPES = {"explorer": explorer, "explorer2": explorer2, "explorer3": explorer3, "abp_essai": abp_essai}


def main():
    t0 = time.time()
    for e in (ENV.get("VC_MM") or "explorer").split(","):
        e = e.strip()
        if e in ETAPES:
            log("étape", e)
            ETAPES[e]()
        else:
            log("étape inconnue :", e)
    log("terminé en", round(time.time() - t0, 1), "s")


if __name__ == "__main__" or ENV.get("VC_MM_MAIN") == "1":
    main()
