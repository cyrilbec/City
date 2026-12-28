"""Motion matching du promeneur à partir du « Game Animation Sample » d'Epic (chantier 6, phase 2). Étape à part, jamais dans le plan incrémental.

Les animations migrées sont dans `/Game/Characters/UEFN_Mannequin` (marche, course, sprint, repos : 204 Mo, voir `docs/UNREAL.md`).
Elles sont faites pour le mannequin UEFN (`SK_UEFN_Mannequin`) : ce mannequin, invisible, joue le motion matching ; les corps visibles (le mannequin
actuel, puis le joueur) recopient sa pose par un retarget (`RetargetPoseFromMesh`, comme `BP_Kellan` dans l'exemple d'Epic).

Sous-étapes, `VC_MM=a,b,c` (défaut `explorer`) :
  explorer   : ne modifie rien ; écrit dans le journal les bases migrées, leurs schémas et les propriétés des nœuds d'animation utiles (outil `Schema`)
  normes     : crée `/Game/Promeneur/PSN_Promeneur` (jeu de normalisation des bases migrées)
  abp        : crée `/Game/Promeneur/ABP_Moteur` (Blueprint d'animation du mannequin UEFN, motion matching) et le compile
  retarget   : crée `/Game/Promeneur/RTG_UEFN_Manny` (IK Retargeter UEFN -> mannequin du projet)
  brancher   : ajoute à `BP_Promeneur` le composant invisible « Moteur » et fait jouer au mannequin visible `ABP_Promeneur_MM` (retarget) ;
               `VC_MM_RETIRER=1` remet l'ancien Blueprint d'animation `ABP_Promeneur`
  normes     : (chantier M2) crée `/Game/Promeneur/PSN_Promeneur`, jeu de normalisation commun aux bases utilisées, et le pose sur chacune
  m2         : (chantier M2) réécrit `ABP_Moteur` : motion matching -> historique -> racine décalée (`OffsetRootBone`) ; à chaque image un jeu de
               bases (départs, boucles, pivots, virages, virage sur place, repos en mouvement ; arrêts, repos, virage sur place à l'arrêt) donné
               au nœud par `SetDatabasesToSearch` en mode `InterruptOnDatabaseChange` ; diagnostics `EtatMM`, `AnimChoisie` ; voir docs/UNREAL.md
  explorer_m2 : ne modifie rien ; journal du texte de `ABP_Moteur` et du schéma de `OffsetRootBone`

Lancement (éditeur avec fenêtre ; verrous `verrou_ue` et `verrou` du dossier de travail des agents) :
    UnrealEditor.exe VieuxCarre.uproject -ExecCmds="py E:/Cities/CityGame/unreal/scripts/mouvement.py" ...
Les étapes `normes` et `m2` marchent sans fenêtre (verrou `verrou_ue`) :
    UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=E:/Cities/CityGame/unreal/scripts/mouvement.py -nullrhi -unattended -nosplash
        -stdout -DisablePlugins=VCReglages        (avec VC_MM=normes,m2)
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


# ------------------------------------------------------------------ allures (cm/s), comme `deplacement.py`
V_MARCHE_MAX = 220.0      # en dessous : bases de marche ; au-dessus : course ; au-dessus de V_COURSE_MAX : sprint
V_COURSE_MAX = 420.0

# variables d'objet du Blueprint d'animation : nom -> base migrée (`PSD_Relaxed_<fin>`)
BASES_VAR = {
    "DbRepos": "Stand_Idles", "DbMarche": "Stand_Walk_Loops", "DbMarcheDepart": "Stand_Walk_Starts", "DbMarcheArret": "Stand_Walk_Stops",
    "DbCourse": "Stand_Run_Loops", "DbCourseDepart": "Stand_Run_Starts", "DbCourseArret": "Stand_Run_Stops",
    "DbSprint": "Stand_Sprint_Loops", "DbSprintDepart": "Stand_Sprint_Starts", "DbSprintArret": "Stand_Sprint_Stops",
    "DbActive": "Stand_Walk_Loops",
}


def S(n):
    return f"(`self.{n}`)"


def setS(n, e):
    return f"(set `self.{n}` {e})"


def type_objet(classe):
    """Type d'une variable qui référence un objet (essais : les noms de la bibliothèque varient selon la version)."""
    for nom in ("get_object_reference_type", "get_class_reference_type", "get_object_type", "get_basic_type_by_name"):
        f = getattr(L, nom, None)
        if f is None:
            continue
        for arg in (classe, classe.__name__ if hasattr(classe, "__name__") else str(classe)):
            try:
                t = f(arg)
                if t is not None:
                    return t
            except Exception:
                continue
    return None


def explorer4():
    log("BlueprintEditorLibrary :", [x for x in dir(L) if "type" in x.lower() or "variable" in x.lower()])
    t = type_objet(unreal.PoseSearchDatabase)
    log("type objet PoseSearchDatabase :", t)


def dsl_moteur_update():
    """Choix de la base de motion matching selon l'allure visée (vitesse maximale du mouvement du personnage) et la vitesse réelle."""
    return f"""(event `self.BlueprintUpdateAnimation`
  (params (DeltaTimeX :type "Float (single-precision)"))
  (bind c (cast `Character` (`self.GetOwningActor`)))
  (if (`KismetSystemLibrary.IsValid` c)
    (bind mc (`Character.CharacterMovement` c))
    (bind vit (`KismetMathLibrary.VSizeXY` (`MovementComponent.Velocity` mc)))
    (bind acc (`KismetMathLibrary.VSizeXY` (`CharacterMovementComponent.GetCurrentAcceleration` mc)))
    (bind cible (`CharacterMovementComponent.MaxWalkSpeed` mc))
    (if (and (< vit 8.0) (< acc 1.0))
      {setS('DbActive', S('DbRepos'))}
      (elif (and (> acc 1.0) (< vit (`KismetMathLibrary.FMin` 150.0 (* cible 0.55))))
        (if (< cible {V_MARCHE_MAX}) {setS('DbActive', S('DbMarcheDepart'))}
          (elif (< cible {V_COURSE_MAX}) {setS('DbActive', S('DbCourseDepart'))}
            (else {setS('DbActive', S('DbSprintDepart'))})))
        (elif (and (< acc 1.0) (> vit 8.0))
          (if (< vit {V_MARCHE_MAX}) {setS('DbActive', S('DbMarcheArret'))}
            (elif (< vit {V_COURSE_MAX}) {setS('DbActive', S('DbCourseArret'))}
              (else {setS('DbActive', S('DbSprintArret'))})))
          (else
            (if (< vit {V_MARCHE_MAX}) {setS('DbActive', S('DbMarche'))}
              (elif (< vit {V_COURSE_MAX}) {setS('DbActive', S('DbCourse'))}
                (else {setS('DbActive', S('DbSprint'))})))))))))
"""


def dsl_moteur_graphe():
    return f"""(animgraph `AnimGraph`
  (bind MM (`MotionMatching` :`Database` {S('DbActive')} :`BlendTime` 0.25 :`bUseInertialBlend` true :`PlayRate` (struct :`Min` 0.85 :`Max` 1.15)))
  (bind Hist (`PoseSearchHistoryCollector` :`Source` MM :`PoseCount` 40 :`SamplingInterval` 0.04 :`bGenerateTrajectory` true :`TrajectoryHistoryCount` 10 :`TrajectoryPredictionCount` 8 :`PredictionSamplingInterval` 0.2
    :`CollectedBones` [(struct :`BoneName` pelvis) (struct :`BoneName` spine_01) (struct :`BoneName` spine_02) (struct :`BoneName` spine_03) (struct :`BoneName` spine_04) (struct :`BoneName` spine_05) (struct :`BoneName` neck_01) (struct :`BoneName` head) (struct :`BoneName` thigh_l) (struct :`BoneName` calf_l) (struct :`BoneName` foot_l) (struct :`BoneName` ball_l) (struct :`BoneName` thigh_r) (struct :`BoneName` calf_r) (struct :`BoneName` foot_r) (struct :`BoneName` ball_r) (struct :`BoneName` clavicle_l) (struct :`BoneName` upperarm_l) (struct :`BoneName` lowerarm_l) (struct :`BoneName` hand_l) (struct :`BoneName` clavicle_r) (struct :`BoneName` upperarm_r) (struct :`BoneName` lowerarm_r) (struct :`BoneName` hand_r)] :`CollectedCurves` [Phase]))
  (bind Root_0 (`Root` :`Result` Hist)))
"""


def etape_abp():
    """`ABP_Moteur` : variables de bases (valeurs par défaut posées sur l'objet par défaut de la classe), mise à jour, graphe motion matching."""
    nom = "ABP_Moteur"
    cible = f"{ANIM}/{nom}"
    if not EAL.does_asset_exist(cible):
        abp_essai()
    abp = unreal.load_asset(cible)
    ref = f"{cible}.{nom}"
    t = type_objet(unreal.PoseSearchDatabase)
    if t is None:
        log("ECHEC : type d'objet introuvable (voir explorer4)")
        return None
    deja = {str(n) for n in L.list_member_variable_names(abp)}
    for v in BASES_VAR:
        if v not in deja:
            if not L.add_member_variable(abp, v, t):
                log("variable non créée :", v)
    L.compile_blueprint(abp)
    cdo = unreal.get_default_object(abp.generated_class())
    for v, fin in BASES_VAR.items():
        d = unreal.load_asset(f"{BASES}/PSD_Relaxed_{fin}")
        try:
            cdo.set_editor_property(v, d)
        except Exception as e:
            log("valeur par défaut non posée :", v, str(e)[:120])
    ok = dsl(BPT, "Write", AssetPath=ref, Dsl=dsl_moteur_update(), Scope="")
    log("update :", ok[0], str(ok[1])[:900])
    ok2 = dsl(ABT, "Write", AssetPath=ref, Dsl=dsl_moteur_graphe(), Scope="AnimGraph")
    log("graphe :", ok2[0], str(ok2[1])[:900])
    L.compile_blueprint(abp)
    EAL.save_loaded_asset(abp)
    return abp


def cree(nom, classe, factory):
    p = f"{ANIM}/{nom}"
    if EAL.does_asset_exist(p):
        return unreal.load_asset(p)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(nom, ANIM, classe, factory)


def etape_retarget():
    """IK Rigs (UEFN, mannequin du projet) et retargeter générés par le moteur."""
    src = unreal.load_asset(SKM_UEFN)
    dst = unreal.load_asset(MANNY)
    a = cree("IK_UEFN_Auto", unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    b = cree("IK_Manny_Auto", unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    r = cree("RTG_UEFN_Manny", unreal.IKRetargeter, unreal.IKRetargetFactory())
    res = unreal.IKRetargetEvaluationToolset.auto_generate_retarget_assets(src, dst, a, b, r)
    log("retargeter UEFN -> mannequin :", res)
    for x in (a, b, r):
        EAL.save_loaded_asset(x)


def dsl_corps_graphe():
    return f"""(animgraph `AnimGraph`
  (bind Retarget (`RetargetPoseFromMesh` :`RetargetFrom` ParentSkeletalMeshComponent :`IKRetargeterAsset` {ANIM}/RTG_UEFN_Manny.RTG_UEFN_Manny))
  (bind ControlRig_0 (`ControlRig` :`Source` Retarget :`ControlRigAssetReference` (struct :`BlueprintRigClass` /Game/Characters/Mannequins/Rigs/CR_Mannequin_FootIK.CR_Mannequin_FootIK_C) :`AlphaBoolBlend` (struct :`BlendOption` Linear)))
  (bind Root_0 (`Root` :`Result` ControlRig_0)))
"""


def etape_corps():
    """`ABP_Corps_MM` (squelette du mannequin du projet) : recopie la pose du maillage parent par le retargeter, pieds recalés par le Control Rig du gabarit."""
    nom = "ABP_Corps_MM"
    cible = f"{ANIM}/{nom}"
    if not EAL.does_asset_exist(cible):
        f = unreal.AnimBlueprintFactory()
        f.set_editor_property("target_skeleton", unreal.load_asset(MANNY).get_editor_property("skeleton"))
        f.set_editor_property("parent_class", unreal.AnimInstance)
        unreal.AssetToolsHelpers.get_asset_tools().create_asset(nom, ANIM, unreal.AnimBlueprint, f)
    abp = unreal.load_asset(cible)
    ok = dsl(ABT, "Write", AssetPath=f"{cible}.{nom}", Dsl=dsl_corps_graphe(), Scope="AnimGraph")
    log("graphe du corps :", ok[0], str(ok[1])[:900])
    L.compile_blueprint(abp)
    EAL.save_loaded_asset(abp)


def composants(bp):
    ss = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    res = {}
    for h in ss.k2_gather_subobject_data_for_blueprint(bp):
        d = lib.get_data(h)
        res[str(lib.get_variable_name(d))] = (h, lib.get_object_for_blueprint(d, bp))
    return res, ss, lib


def etape_brancher():
    bp = unreal.load_asset(f"/Game/Ville/BP_Promeneur")
    comp, ss, lib = composants(bp)
    mesh = comp["Mesh"][1]
    if ENV.get("VC_MM_RETIRER") == "1":
        if "Corps" in comp:
            ss.delete_subobject(comp["Mesh"][0], comp["Corps"][0], bp) if hasattr(ss, "delete_subobject") else log("suppression de Corps à faire à la main")
        mesh.set_editor_property("skeletal_mesh_asset", unreal.load_asset(MANNY))
        mesh.set_editor_property("anim_class", unreal.load_asset("/Game/Promeneur/ABP_Promeneur").generated_class())
        mesh.set_editor_property("hidden_in_game", False)
        mesh.set_editor_property("cast_shadow", True)
        L.compile_blueprint(bp)
        EAL.save_loaded_asset(bp)
        log("ancien mannequin rétabli")
        return
    if "Corps" not in comp:
        mats = list(mesh.get_materials())
        params = unreal.AddNewSubobjectParams(parent_handle=comp["Mesh"][0], new_class=unreal.SkeletalMeshComponent, blueprint_context=bp)
        h, raison = ss.add_new_subobject(params)
        ss.rename_subobject(h, "Corps")
        comp, ss, lib = composants(bp)
        corps = comp["Corps"][1]
        corps.set_editor_property("skeletal_mesh_asset", mesh.get_editor_property("skeletal_mesh_asset"))
        for i, m in enumerate(mats):
            corps.set_material(i, m)
    else:
        corps = comp["Corps"][1]
    corps.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_BLUEPRINT)
    corps.set_editor_property("anim_class", unreal.load_asset(f"{ANIM}/ABP_Corps_MM").generated_class())
    corps.set_editor_property("relative_location", unreal.Vector(0, 0, 0))
    corps.set_editor_property("relative_rotation", unreal.Rotator(0, 0, 0))
    try:
        corps.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    except Exception as e:
        log("collision du corps non réglée :", str(e)[:100])
    corps.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    mesh.set_editor_property("skeletal_mesh_asset", unreal.load_asset(SKM_UEFN))
    mesh.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_BLUEPRINT)
    mesh.set_editor_property("anim_class", unreal.load_asset(f"{ANIM}/ABP_Moteur").generated_class())
    mesh.set_editor_property("hidden_in_game", True)
    mesh.set_editor_property("cast_shadow", False)
    mesh.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    L.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    log("BP_Promeneur : Mesh = mannequin UEFN masqué (motion matching), Corps = mannequin visible (retarget)")


# ------------------------------------------------------------------ chantier M2 : départs, arrêts, virages sur place, demi-tours
# Le nœud MotionMatching ne cherche plus dans la seule base liée à son pin `Database` : `ABP_Moteur` lui donne à chaque image, par
# `MotionMatchingAnimNodeLibrary.SetDatabasesToSearch`, un JEU de bases (comme la table de choix `CHT_PoseSearchDatabases_Relaxed` du Game
# Animation Sample) et le mode `InterruptOnDatabaseChange`. Cause du piétinement après un arrêt : avec le pin `Database`, le nœud garde le mode
# `DoNotInterrupt` ; la pose continue d'une boucle de marche (qui boucle, donc toujours « avançable ») restait candidate quand la base passait aux
# arrêts puis au repos, et elle gagnait, son coût étant calculé avec la normalisation de SA base (le jeu de normalisation `PSN_Relaxed_All` n'avait
# pas été migré : chaque base normalisée seule, coûts incomparables). D'où : jeu de normalisation commun `PSN_Promeneur`, jeux de bases par état
# (en mouvement / à l'arrêt) et par allure, interruption quand la base de la pose continue n'est plus dans le jeu.
VERSION_M2 = "2"
PSN = f"{ANIM}/PSN_Promeneur"
BASES_M2 = {
    "DbRepos": "Stand_Idles", "DbSurPlace": "Stand_TurnInPlace",
    "DbMarcheDepart": "Stand_Walk_F_Starts", "DbMarcheF": "Stand_Walk_F_Loops", "DbMarchePivot": "Stand_Walk_F_Pivots",
    "DbMarcheVirage": "Stand_Walk_F_Turns", "DbMarcheArret": "Stand_Walk_Stops",
    "DbCourseDepart": "Stand_Run_F_Starts", "DbCourseF": "Stand_Run_F_Loops", "DbCoursePivot": "Stand_Run_F_Pivots",
    "DbCourseVirage": "Stand_Run_F_Turns", "DbCourseArret": "Stand_Run_Stops", "DbCourseTrans": "Stand_Run_F_GaitTransitions",
    "DbSprintDepart": "Stand_Sprint_Starts", "DbSprint": "Stand_Sprint_Loops", "DbSprintVirage": "Stand_Sprint_Turns", "DbSprintArret": "Stand_Sprint_Stops",
    "DbActive": "Stand_Idles",
}
# jeux de bases : en mouvement (entrée du joueur) selon l'allure visée, à l'arrêt selon la vitesse au moment où l'entrée cesse
JEUX_M2 = {
    "marche": ["DbMarcheDepart", "DbMarcheF", "DbMarchePivot", "DbMarcheVirage", "DbSurPlace", "DbRepos"],
    "course": ["DbCourseDepart", "DbCourseF", "DbCoursePivot", "DbCourseVirage", "DbCourseTrans"],
    "sprint": ["DbSprintDepart", "DbSprint", "DbSprintVirage"],
    "arret_marche": ["DbMarcheArret", "DbRepos", "DbSurPlace"],
    "arret_course": ["DbCourseArret", "DbRepos", "DbSurPlace"],
    "arret_sprint": ["DbSprintArret", "DbRepos", "DbSurPlace"],
}
# racine décalée (`OffsetRootBone`, comme le Game Animation Sample) : le maillage suit le mouvement propre de l'animation (pas posés, rotation
# d'un virage sur place) et revient vers la capsule ; écarts bornés. Rotation NON bornée à la vitesse de rotation de l'animation : bornée, l'écart
# de lacet restait à l'arrêt (animation de repos sans rotation : rien ne le résorbait ; vu après un virage, 45 degrés entre le joueur et la capsule)
OFFSET = {"TranslationHalflife": float(ENV.get("VC_MM_DEMI_T") or 0.2), "RotationHalfLife": float(ENV.get("VC_MM_DEMI_R") or 0.25),
          "MaxTranslationError": float(ENV.get("VC_MM_ERR_T") or 30.0), "MaxRotationError": float(ENV.get("VC_MM_ERR_R") or 60.0)}
TAG_MM = "MM"


def etape_normes():
    """`PSN_Promeneur` : jeu de normalisation commun aux bases des jeux, posé sur chacune (remplace `PSN_Relaxed_All`, non migré)."""
    if not EAL.does_asset_exist(PSN):
        n = unreal.AssetToolsHelpers.get_asset_tools().create_asset("PSN_Promeneur", ANIM, unreal.PoseSearchNormalizationSet, unreal.PoseSearchNormalizationSetFactory())
    n = unreal.load_asset(PSN)
    dbs = []
    for var, fin in BASES_M2.items():
        d = unreal.load_asset(f"{BASES}/PSD_Relaxed_{fin}")
        if d is None:
            log("base absente :", fin)
            continue
        if d not in dbs:
            dbs.append(d)
    n.set_editor_property("databases", dbs)
    EAL.save_loaded_asset(n)
    for d in dbs:
        if d.get_editor_property("normalization_set") != n:
            d.set_editor_property("normalization_set", n)
            EAL.save_loaded_asset(d)
    log("normalisation commune :", len(dbs), "bases ->", PSN)


def jeu_dsl(nom):
    els = " ".join(S(v) for v in JEUX_M2[nom])
    return f"""(`MotionMatchingAnimNodeLibrary.SetDatabasesToSearch` mmn (`|MakeArray` {els}) "InterruptOnDatabaseChange")
      {setS('DbActive', S(JEUX_M2[nom][0]))}
      {setS('EtatMM', '"' + nom + '"')}"""


def dsl_moteur_update_m2():
    """Choix du jeu de bases : en mouvement selon l'allure visée (`MaxWalkSpeed`), à l'arrêt selon la vitesse au moment où l'entrée a cessé
    (`VitArret`) ; l'arrêt garde son jeu tant que le joueur ne repart pas, le pas d'arrêt va donc à son terme. Diagnostic : `AnimChoisie`."""
    return f"""(event `self.BlueprintUpdateAnimation`
  (params (DeltaTimeX :type "Float (single-precision)"))
  (bind c (cast `Character` (`self.GetOwningActor`)))
  (bind mc (`Character.CharacterMovement` c))
  (bind vit (`KismetMathLibrary.VSizeXY` (`MovementComponent.Velocity` mc)))
  (bind acc (`KismetMathLibrary.VSizeXY` (`CharacterMovementComponent.GetCurrentAcceleration` mc)))
  (bind cible (`CharacterMovementComponent.MaxWalkSpeed` mc))
  (bind (mmn ok) (`MotionMatchingAnimNodeLibrary.ConvertToMotionMatchingNodePure` (`AnimNodeReference|{TAG_MM}`)))
  (if ok
    (if (> acc 1.0)
      {setS('VitArret', 'vit')}
      (if (< cible {V_MARCHE_MAX}) {jeu_dsl('marche')}
        (elif (< cible {V_COURSE_MAX}) {jeu_dsl('course')}
          (else {jeu_dsl('sprint')})))
      (else
        (if (< {S('VitArret')} {V_MARCHE_MAX}) {jeu_dsl('arret_marche')}
          (elif (< {S('VitArret')} {V_COURSE_MAX}) {jeu_dsl('arret_course')}
            (else {jeu_dsl('arret_sprint')})))))
    (bind (res valide) (`MotionMatchingAnimNodeLibrary.GetMotionMatchingSearchResult` mmn))
    (if valide
      {setS('AnimChoisie', '(`KismetSystemLibrary.GetObjectName` (`.SelectedAnim` (break `PoseSearchBlueprintResult` res)))')})))
"""


def dsl_moteur_graphe_m2():
    o = " ".join(f":`{k}` {v}" for k, v in OFFSET.items())
    return f"""(animgraph `AnimGraph`
  (bind MM (`MotionMatching` :`Database` {BASES}/PSD_Relaxed_Stand_Idles.PSD_Relaxed_Stand_Idles :`BlendTime` 0.25 :`bUseInertialBlend` true :`PlayRate` (struct :`Min` 0.85 :`Max` 1.15)))
  (bind Hist (`PoseSearchHistoryCollector` :`Source` MM :`PoseCount` 40 :`SamplingInterval` 0.04 :`bGenerateTrajectory` true :`TrajectoryHistoryCount` 10 :`TrajectoryPredictionCount` 8 :`PredictionSamplingInterval` 0.2
    :`CollectedBones` [(struct :`BoneName` pelvis) (struct :`BoneName` spine_01) (struct :`BoneName` spine_02) (struct :`BoneName` spine_03) (struct :`BoneName` spine_04) (struct :`BoneName` spine_05) (struct :`BoneName` neck_01) (struct :`BoneName` head) (struct :`BoneName` thigh_l) (struct :`BoneName` calf_l) (struct :`BoneName` foot_l) (struct :`BoneName` ball_l) (struct :`BoneName` thigh_r) (struct :`BoneName` calf_r) (struct :`BoneName` foot_r) (struct :`BoneName` ball_r) (struct :`BoneName` clavicle_l) (struct :`BoneName` upperarm_l) (struct :`BoneName` lowerarm_l) (struct :`BoneName` hand_l) (struct :`BoneName` clavicle_r) (struct :`BoneName` upperarm_r) (struct :`BoneName` lowerarm_r) (struct :`BoneName` hand_r)] :`CollectedCurves` [Phase]))
  (bind Racine (`OffsetRootBone` :`Source` Hist :`TranslationMode` Interpolate :`RotationMode` Interpolate {o} :`bClampToTranslationVelocity` true :`bClampToRotationVelocity` false :`bResetOnTeleport` true))
  (bind Root_0 (`Root` :`Result` Racine)))
"""


def noeud_mm(abp):
    """Le nœud MotionMatching (graphe) de l'ABP, pour lui donner l'étiquette lue par `AnimNodeReference|MM`."""
    chemin = abp.get_path_name().split(".")[0]
    for n in unreal.ObjectIterator(unreal.AnimGraphNode_MotionMatching):
        if n.get_path_name().startswith(chemin + "." + chemin.split("/")[-1] + ":AnimGraph."):     # pas les copies de compilation (ExecuteUbergraph_...)
            return n
    return None


def etape_m2():
    """`ABP_Moteur` : variables des bases, graphe (motion matching -> historique -> racine décalée), étiquette du nœud, mise à jour par jeux."""
    nom = "ABP_Moteur"
    cible = f"{ANIM}/{nom}"
    abp = unreal.load_asset(cible)
    ref = f"{cible}.{nom}"
    ok, avant = dsl(ABT, "Read", AssetPath=ref, Scope="AnimGraph", bIncludePositions=False)
    texte = str(avant.get("dsl") if isinstance(avant, dict) else avant)
    if "`Slot`" in texte or "LayeredBoneBlend" in texte:
        log("ÉCHEC : AnimGraph de ABP_Moteur modifié par une autre étape (slot de gestes ?) ; non réécrit :", texte[:1500].replace("\n", " "))
        return None
    t = type_objet(unreal.PoseSearchDatabase)
    deja = {str(n) for n in L.list_member_variable_names(abp)}
    for v in BASES_M2:
        if v not in deja and not L.add_member_variable(abp, v, t):
            log("variable non créée :", v)
    for v, typ in (("VitArret", "real"), ("AnimChoisie", "string"), ("EtatMM", "string")):
        if v not in deja:
            tv = None
            for essai in ((typ, "double", "float") if typ == "real" else (typ,)):
                try:
                    tv = L.get_basic_type_by_name(essai)
                    break
                except Exception:
                    continue
            if tv is None or not L.add_member_variable(abp, v, tv):
                log("variable non créée :", v)
    L.compile_blueprint(abp)
    cdo = unreal.get_default_object(abp.generated_class())
    for v, fin in BASES_M2.items():
        try:
            cdo.set_editor_property(v, unreal.load_asset(f"{BASES}/PSD_Relaxed_{fin}"))
        except Exception as e:
            log("valeur par défaut non posée :", v, str(e)[:120])
    ok2 = dsl(ABT, "Write", AssetPath=ref, Dsl=dsl_moteur_graphe_m2(), Scope="AnimGraph")
    log("graphe M2 :", ok2[0], str(ok2[1])[:1500])
    n = noeud_mm(abp)
    if n is None:
        log("ÉCHEC : nœud MotionMatching introuvable")
        return None
    n.set_editor_property("tag", TAG_MM)
    log("étiquette du nœud :", n.get_path_name(), n.get_editor_property("tag"))
    L.compile_blueprint(abp)
    ok1 = dsl(BPT, "Write", AssetPath=ref, Dsl=dsl_moteur_update_m2(), Scope="")
    log("mise à jour M2 :", ok1[0], str(ok1[1])[:2500])
    L.compile_blueprint(abp)
    if ok1[0] and ok2[0]:
        EAL.set_metadata_tag(abp, "VC_mouvement_m2", VERSION_M2)
    EAL.save_loaded_asset(abp)
    for sc in ("AnimGraph", ""):
        ok, v = dsl(ABT if sc else BPT, "Read", AssetPath=ref, Scope=sc, bIncludePositions=False)
        log("relu", sc or "évènements", ":", str(v.get("dsl") if isinstance(v, dict) else v)[:4000].replace("\n", " "))
    return abp


def explorer_m2():
    ref = f"{ANIM}/ABP_Moteur.ABP_Moteur"
    for sc, ts in (("AnimGraph", ABT), ("", BPT)):
        ok, v = dsl(ts, "Read", AssetPath=ref, Scope=sc, bIncludePositions=False)
        log("ABP_Moteur", sc or "évènements", ":", str(v.get("dsl") if isinstance(v, dict) else v)[:4000].replace("\n", " "))
    for nd in ("OffsetRootBone",):
        ok, v = dsl(ABT, "Schema", AssetPath=ref, NodeType=nd)
        log("Schema", nd, ":", (str(v) if ok else "ÉCHEC " + str(v))[:2500].replace("\n", " "))
    log("PoseSearchNormalizationSetFactory :", bool(getattr(unreal, "PoseSearchNormalizationSetFactory", None)), "AnimGraphNode_MotionMatching :",
        bool(getattr(unreal, "AnimGraphNode_MotionMatching", None)), "ObjectIterator :", bool(getattr(unreal, "ObjectIterator", None)))


ETAPES = {"normes": etape_normes, "m2": etape_m2, "explorer_m2": explorer_m2, "explorer": explorer, "explorer2": explorer2, "explorer3": explorer3, "explorer4": explorer4, "abp_essai": abp_essai, "abp": etape_abp, "retarget": etape_retarget, "corps": etape_corps, "brancher": etape_brancher}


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
