"""Déplacement du promeneur, dans l'esprit d'un jeu de rôle western à la troisième personne (étape `deplacement`, appelée aussi par `balade`).

Rejouable (une trentaine de secondes, sans carte graphique) :
    UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=E:/Cities/CityGame/unreal/scripts/deplacement.py -nullrhi -unattended
ou `VC_ETAPES=deplacement` avec l'importeur. Ne refait ni le niveau ni les maillages. Écrit le graphe de BP_Promeneur, un Blueprint d'animation
`/Game/Promeneur/ABP_Promeneur` et règle le mouvement du personnage et la caméra. Tout passe par les outils de graphes en texte du moteur (registre d'outils
`BlueprintToolsets.BlueprintDslToolset` et `AnimBlueprintToolset.AnimBlueprintDslToolset`, voir `dsl()`), donc le graphe se relit et se corrige dans l'éditeur.

Ce que l'on obtient (réglages en tête de fichier) :
  - allures : marche lente (Ctrl ou Alt maintenu) 0,9 m/s, marche 1,4 m/s (défaut), petite course 3 m/s (Maj maintenu), course 5,2 m/s (Maj maintenu 1,6 s ou
    double appui sur Maj) ; manette : vitesse proportionnelle à l'inclinaison du stick, clic du stick gauche = course ;
  - inertie : accélération progressive après un petit temps de réaction, freinage proportionnel à la vitesse, frottement au sol faible (le virage se fait en arc
    d'autant plus large que l'on va vite), rotation du corps plus lente à grande vitesse ; ralentissement dans les escaliers et les montées ;
  - corps : inclinaison dans les virages (roulis) et en avant à l'accélération (tangage) par les os de la colonne, marche sur place quand on pivote à l'arrêt ;
  - marches : le maillage est lissé sur les marches (la capsule monte d'un coup, le corps la rattrape en 0,1 s) ; la caméra aussi, plus lentement
    (chantier M5, `CAM_LISSE` : environ 0,2 s ; les pieds de Camille sont posés sur la marche par `pieds.py`) ;
  - caméra : à l'épaule, retard en position et en rotation, recentrage lent derrière le personnage, balancement accordé aux pas, champ plus large en course.
"""
import json
import os
import sys
import time
from pathlib import Path

import unreal

ENV = os.environ
RACINE = Path(unreal.Paths.project_dir()).parent.parent
JEU = "/Game/Ville"
ANIM = "/Game/Promeneur"
ABP_SRC = "/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed"
BPT = "BlueprintToolsets.BlueprintDslToolset"
ABT = "AnimBlueprintToolset.AnimBlueprintDslToolset"
L = unreal.BlueprintEditorLibrary
EAL = unreal.EditorAssetLibrary
VERSION = "7"

# ------------------------------------------------------------------ réglages (cm, cm/s)
V_LENT = float(ENV.get("VC_V_LENT") or 90)
V_MARCHE = float(ENV.get("VC_MARCHE") or 140)
V_TROT = float(ENV.get("VC_TROT") or 300)
V_COURSE = float(ENV.get("VC_COURSE") or 520)
ACCEL = float(ENV.get("VC_ACCEL") or 250)             # cm/s2 : 1,4 m/s en 0,6 s environ
ACCEL_COURSE = float(ENV.get("VC_ACCEL_COURSE") or 210)
FROTT_LENT, FROTT_VITE = 3.4, 1.5                     # frottement au sol (marche, course) : rayon de virage ~ vitesse / frottement
ROT_LENT, ROT_VITE = 250.0, 120.0                     # degrés par seconde du corps (à l'arrêt, en course)
ROT_SURPLACE = float(ENV.get("VC_ROT_SURPLACE") or 180)   # virage sur place (chantier M2) : degrés par seconde, capsule tenue immobile
SURPLACE_COS, SURPLACE_FIN = 0.5, 0.8                # au départ de l'arrêt, plus de 60 degrés entre le corps et l'entrée : tourner sur place jusqu'à 37 degrés
SURPLACE_COS_MIN = -0.5                              # au-delà de 120 degrés, pas de virage sur place : le départ avec reprise d'axe à 180 degrés du motion matching s'en charge
CAM_LISSE = float(ENV.get("VC_CAM_MARCHE") or 4.5)    # chantier M5 : la caméra rattrape une marche ou une bordure en ~1/4,5 s (1/s, FInterpTo)
STRIDE_MIN = 0.5                                     # échelle du pas à 0,9 m/s (la marche du mannequin fait des pas de 2,2 m à 3 m/s)
RACE_ANIM = 300.0                                     # vitesse naturelle des animations de marche du mannequin (cm/s) ; la course est à 600


def log(*a):
    unreal.log_warning("[deplacement] " + " ".join(str(x) for x in a))


# ------------------------------------------------------------------ outils DSL
def dsl(toolset, outil, **args):
    """Appelle un outil du registre d'outils ; rend (ok, valeur JSON décodée ou texte d'erreur)."""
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


def ecrit(toolset, asset, texte, nom, scope=""):
    ok, v = dsl(toolset, "Write", AssetPath=asset, Dsl=texte, Scope=scope)
    if not ok:
        log("ÉCHEC", nom, ":", v[:1800])
        return False
    log("écrit", nom, "(" + str(v)[:200].replace("\n", " ") + ")" if not isinstance(v, dict) else "écrit " + nom + " " + str({k: (str(x)[:160]) for k, x in v.items() if k != "dsl"}))
    return True


def lit(toolset, asset, scope=""):
    ok, v = dsl(toolset, "Read", AssetPath=asset, Scope=scope, bIncludePositions=False)
    return v.get("dsl") if ok and isinstance(v, dict) else None


# ------------------------------------------------------------------ petites fabriques de texte DSL
def S(n):                          # variable du Blueprint
    return f"(`self.{n}`)"


def setS(n, e):
    return f"(set `self.{n}` {e})"


def add(*a):
    return "(+ " + " ".join(str(x) for x in a) + ")"


def sub(a, b):
    return f"(- {a} {b})"


def mul(*a):
    return "(* " + " ".join(str(x) for x in a) + ")"


def div(a, b):
    return f"(/ {a} {b})"


def fclamp(v, lo, hi):
    return f"(`KismetMathLibrary.FClamp` {v} {lo} {hi})"


def fmax(a, b):
    return f"(`KismetMathLibrary.FMax` {a} {b})"


def fmin(a, b):
    return f"(`KismetMathLibrary.FMin` {a} {b})"


def absf(a):
    return f"(`KismetMathLibrary.Abs` {a})"


def lerp(a, b, t):
    return f"(`KismetMathLibrary.Lerp` {a} {b} {t})"


def finterp(cur, tgt, dt, v):
    return f"(`KismetMathLibrary.FInterpTo` {cur} {tgt} {dt} {v})"


def normax(a):
    return f"(`KismetMathLibrary.NormalizeAxis` {a})"


# ------------------------------------------------------------------ BP_Promeneur : variables, fonctions, événements
VARS_BP = {
    "double": ["VCons", "VCible", "TInput", "AccMax", "ZPrec", "MeshDZ", "MeshZ0", "Climb", "EscHaut", "EscBas", "Phase", "TLook", "CtrlYawPrec",
               "CtrlPitchPrec", "TShift", "DernierShift", "FactPente", "TSurPlace", "CamDZ", "BoomZ0"],
    "bool": ["bLent", "bCourse", "bSprint", "bPad", "bInit", "bSurPlace", "bM5Coupe"],
}
FONCTIONS_BP = {"MajAllure": "Dt", "MajSol": "Dt", "MajCamera": "Dt"}


def type_var(nom):
    for essai in ({"double": ("double", "real", "float"), "bool": ("bool",), "int": ("int",)}[nom]):
        try:
            return L.get_basic_type_by_name(essai)
        except Exception:
            continue
    raise RuntimeError("type inconnu " + nom)


def ajoute_variables(bp, defs):
    deja = {str(n) for n in L.list_member_variable_names(bp)}
    for typ, noms in defs.items():
        t = type_var(typ)
        for n in noms:
            if n in deja:
                continue
            if not L.add_member_variable(bp, n, t):
                log("variable non créée :", n)
    for noms in defs.values():                              # modifiables depuis Python (jeu de vérification) et dans l'éditeur
        for n in noms:
            try:
                L.set_blueprint_variable_instance_editable(bp, n, True)
            except Exception as e:
                log("variable non modifiable :", n, str(e)[:100])


def ajoute_fonctions(bp, noms):
    existantes = {str(n) for n in L.list_graph_names(bp)}
    for n in noms:
        if n not in existantes:
            L.add_function_graph(bp, n)


def dsl_allure():
    cmc = "(`self.CharacterMovement`)"
    vit = "(`KismetMathLibrary.VSizeXY` (`self.GetVelocity`))"
    return f"""(fn `MajAllure`
  (params (Dt :type "Float (double-precision)"))
  (bind cmc {cmc})
  (bind vit {vit})
  (bind acc (`KismetMathLibrary.VSizeXY` (`CharacterMovementComponent.GetCurrentAcceleration` cmc)))
  (bind tilt {fclamp(div('acc', fmax(S('AccMax'), '1.0')), '0.0', '1.0')})
  (if (> tilt 0.08)
    {setS('TInput', add(S('TInput'), 'Dt'))}
    (else {setS('TInput', '0.0')}))
  (if (and (> tilt 0.08) (< tilt 0.96)) {setS('bPad', 'true')})
  (if (and (< tilt 0.05) (< vit 15.0)) {setS('bPad', 'false')})
  (if {S('bCourse')} {setS('TShift', add(S('TShift'), 'Dt'))})
  (if (and {S('bCourse')} (> {S('TShift')} 1.6) (> vit 200.0)) {setS('bSprint', 'true')})
  (if (and (not {S('bCourse')}) (< vit 20.0) (< tilt 0.05)) {setS('bSprint', 'false')})
  (if {S('bLent')} {setS('VCible', V_LENT)}
    (elif {S('bSprint')} {setS('VCible', V_COURSE)}
      (elif {S('bCourse')} {setS('VCible', V_TROT)}
        (elif {S('bPad')} {setS('VCible', V_TROT)}
          (else {setS('VCible', V_MARCHE)})))))
  {setS('VCons', finterp(S('VCons'), mul(S('VCible'), S('FactPente')), 'Dt', '1.7'))}
  (set `CharacterMovementComponent.MaxWalkSpeed` cmc {S('VCons')})
  (bind rampe {fclamp(div(sub(S('TInput'), '0.05'), '0.45'), '0.0', '1.0')})
  (bind base (select `bool` {S('bSprint')} :`true` {ACCEL_COURSE} :`false` {ACCEL}))
  {setS('AccMax', fmax('40.0', mul('base', add('0.2', mul('0.8', 'rampe'))))) }
  (set `CharacterMovementComponent.MaxAcceleration` cmc {S('AccMax')})
  (bind fv {fclamp(div('vit', V_COURSE), '0.0', '1.0')})
  (set `CharacterMovementComponent.BrakingDecelerationWalking` cmc {add('260.0', mul('0.5', 'vit'))})
  (set `CharacterMovementComponent.GroundFriction` cmc {lerp(FROTT_LENT, FROTT_VITE, 'fv')})
  (set `CharacterMovementComponent.RotationRate` cmc (`KismetMathLibrary.MakeRotator` 0.0 0.0 {lerp(ROT_LENT, ROT_VITE, 'fv')}))
  ; virage sur place (M2) : au premier instant d'une entrée, à l'arrêt, si elle fait de 60 à 120 degrés avec le corps, la capsule tourne sans avancer
  ; (animations de virage sur place du motion matching), puis part quand l'écart tombe sous 37 degrés (départ avec reprise d'axe)
  (bind fwd (`self.GetActorForwardVector`))
  (bind accv (`CharacterMovementComponent.GetCurrentAcceleration` cmc))
  (bind cosang (/ (+ (* (.x fwd) (.x accv)) (* (.y fwd) (.y accv))) {fmax('acc', '1.0')}))
  (if (and (not {S('bSurPlace')}) (> tilt 0.08) (<= {S('TInput')} (* Dt 1.5)) (< vit 15.0) (< cosang {SURPLACE_COS}) (> cosang {SURPLACE_COS_MIN}))
    {setS('bSurPlace', 'true')}
    {setS('TSurPlace', '0.0')})
  (if {S('bSurPlace')}
    {setS('TSurPlace', add(S('TSurPlace'), 'Dt'))}
    (set `CharacterMovementComponent.MaxWalkSpeed` cmc 0.0)
    (set `CharacterMovementComponent.RotationRate` cmc (`KismetMathLibrary.MakeRotator` 0.0 0.0 {ROT_SURPLACE}))
    (if (or (> cosang {SURPLACE_FIN}) (> {S('TSurPlace')} 1.4) (< tilt 0.05)) {setS('bSurPlace', 'false')})))
"""


def dsl_sol():
    return f"""(fn `MajSol`
  (params (Dt :type "Float (double-precision)"))
  (bind cmc (`self.CharacterMovement`))
  (bind mesh (`self.Mesh`))
  (bind boom (`self.CameraBoom`))
  (bind vit (`KismetMathLibrary.VSizeXY` (`self.GetVelocity`)))
  (bind z (.z (`self.K2_GetActorLocation`)))
  (if (not {S('bInit')})
    {setS('MeshZ0', '(.z (`SceneComponent.RelativeLocation` mesh))')}
    {setS('BoomZ0', '(.z (`SceneComponent.RelativeLocation` boom))')}
    {setS('ZPrec', 'z')}
    {setS('bInit', 'true')})
  (bind dz {sub('z', S('ZPrec'))})
  (bind marche (`CharacterMovementComponent.IsMovingOnGround` cmc))
  (bind marche_pas (and marche (> {absf('dz')} {add('4.0', mul('0.4', 'vit', fmin('Dt', '0.033')))}) (< {absf('dz')} 60.0)))
  (if marche_pas
    {setS('MeshDZ', sub(S('MeshDZ'), 'dz'))}
    (if (not {S('bM5Coupe')}) {setS('CamDZ', fclamp(sub(S('CamDZ'), 'dz'), '-60.0', '60.0'))})
    (if (> dz 0.0) {setS('EscHaut', '1.0')} (else {setS('EscBas', '1.0')}))
    (else {setS('Climb', finterp(S('Climb'), div('dz', fmax('Dt', '0.001')), 'Dt', '4.0'))}))
  {setS('EscHaut', finterp(S('EscHaut'), '0.0', 'Dt', '1.2'))}
  {setS('EscBas', finterp(S('EscBas'), '0.0', 'Dt', '1.2'))}
  {setS('MeshDZ', finterp(S('MeshDZ'), '0.0', 'Dt', '10.0'))}
  ; M5 : le bras de la caméra est abaissé (ou levé) de la marche franchie par la capsule, puis revient plus lentement que le maillage
  {setS('CamDZ', finterp(S('CamDZ'), '0.0', 'Dt', str(CAM_LISSE)))}
  (bind rb (`SceneComponent.RelativeLocation` boom))
  (`SceneComponent.K2_SetRelativeLocation` boom (`KismetMathLibrary.MakeVector` (.x rb) (.y rb) {add(S('BoomZ0'), S('CamDZ'))}) false false)
  {setS('FactPente', mul(fclamp(sub('1.0', div(fmax(S('Climb'), '0.0'), '250.0')), '0.6', '1.0'), sub('1.0', mul('0.38', S('EscHaut'))), sub('1.0', mul('0.18', S('EscBas'))), fclamp(add('1.0', div(fmin(S('Climb'), '0.0'), '900.0')), '0.85', '1.0')))}
  {setS('ZPrec', 'z')}
  (`SceneComponent.K2_SetRelativeLocation` mesh (`KismetMathLibrary.MakeVector` 0.0 0.0 {add(S('MeshZ0'), S('MeshDZ'))}) false false))
"""


def dsl_camera():
    cam_dt = "Dt"
    return f"""(fn `MajCamera`
  (params (Dt :type "Float (double-precision)"))
  (bind vit (`KismetMathLibrary.VSizeXY` (`self.GetVelocity`)))
  (bind boom (`self.CameraBoom`))
  (bind cam (`self.FollowCamera`))
  (bind fv {fclamp(div('vit', V_COURSE), '0.0', '1.0')})
  ; balancement : un pas = 180 degrés de phase ; cadence des pas 1,3 + v/280 par seconde
  {setS('Phase', add(S('Phase'), mul('360.0', add('1.3', div('vit', '280.0')), 'Dt')))}
  (bind fois {fclamp(div('vit', '60.0'), '0.0', '1.0')})
  (bind az {mul(add('0.4', mul('1.7', 'fv')), 'fois')})
  (bind ay {mul(add('0.6', mul('1.2', 'fv')), 'fois')})
  (set `SpringArmComponent.SocketOffset` boom (`KismetMathLibrary.MakeVector` 0.0 {add('40.0', mul('ay', '(`KismetMathLibrary.DegSin` ' + div(S('Phase'), '2.0') + ')'))} {add('40.0', mul('az', '(`KismetMathLibrary.DegSin` ' + S('Phase') + ')'))}))
  (set `CameraComponent.FieldOfView` cam {finterp('(`CameraComponent.FieldOfView` cam)', add('90.0', mul('13.0', fclamp(div(sub('vit', V_MARCHE), V_COURSE - V_MARCHE), '0.0', '1.0'))), 'Dt', '2.5')})
  ; recentrage lent derrière le personnage quand il avance et que le joueur ne touche pas la caméra
  (bind ctrl (`self.GetControlRotation`))
  (bind yawc (.yaw ctrl))
  (bind pitchc (.pitch ctrl))
  (bind dyc {absf(normax(sub('yawc', S('CtrlYawPrec'))))})
  (bind dpc {absf(normax(sub('pitchc', S('CtrlPitchPrec'))))})
  (if (or (> dyc 0.05) (> dpc 0.05))
    {setS('TLook', '0.0')}
    (else {setS('TLook', add(S('TLook'), 'Dt'))}))
  (bind yawa (.yaw (`self.K2_GetActorRotation`)))
  (bind ecart {normax(sub('yawa', 'yawc'))})
  (if (and (> {S('TLook')} 1.8) (> vit 90.0) (< {absf('ecart')} 100.0))
    (set `self.CtrlYawPrec` (+ yawc (* ecart (`KismetMathLibrary.FClamp` (* Dt 0.7) 0.0 1.0))))
    (`Controller.SetControlRotation` (`self.GetController`) (`KismetMathLibrary.MakeRotator` 0.0 pitchc {S('CtrlYawPrec')}))
    (else {setS('CtrlYawPrec', 'yawc')}))
  {setS('CtrlPitchPrec', 'pitchc')})
"""


def dsl_tick():
    return """(event `self.ReceiveTick`
  (params (DeltaSeconds :type "Float (single-precision)"))
  (`self.MajAllure` DeltaSeconds)
  (`self.MajSol` DeltaSeconds)
  (`self.MajCamera` DeltaSeconds))
"""


def dsl_touches():
    def touche(nom, press, release):
        return f"""(event `Key|{nom}` :consume false
  (params (Key :type "Key Structure"))
  (:`Pressed` {press})
  (:`Released` {release}))
"""
    nl = "\n"
    return nl.join([
        touche("LeftShift",
               f"(if (< (- (`GameplayStatics.GetTimeSeconds`) {S('DernierShift')}) 0.4) {setS('bSprint', 'true')}) {setS('DernierShift', '(`GameplayStatics.GetTimeSeconds`)')} {setS('bCourse', 'true')} {setS('TShift', '0.0')} {setS('bPad', 'false')}",
               f"{setS('bCourse', 'false')} {setS('bSprint', 'false')}"),
        touche("LeftControl", f"{setS('bLent', 'true')} {setS('bPad', 'false')}", setS('bLent', 'false')),
        touche("LeftAlt", f"{setS('bLent', 'true')} {setS('bPad', 'false')}", setS('bLent', 'false')),
        touche("Gamepad_LeftShoulder", setS('bLent', 'true'), setS('bLent', 'false')),
        touche("Gamepad_LeftThumbstick", f"{setS('bSprint', '(not ' + S('bSprint') + ')')} {setS('bPad', 'true')}", "_"),
    ])


# ------------------------------------------------------------------ BP_Promeneur
def regle_composants(bp):
    """Caméra (retard, bras), maillage (Blueprint d'animation), mouvement du personnage (valeurs de départ)."""
    cdo = unreal.get_default_object(bp.generated_class())
    cm = cdo.get_editor_property("character_movement")
    cm.set_editor_property("max_walk_speed", V_MARCHE)
    cm.set_editor_property("max_acceleration", ACCEL)
    cm.set_editor_property("braking_deceleration_walking", 320.0)
    cm.set_editor_property("ground_friction", FROTT_LENT)
    cm.set_editor_property("braking_friction", 0.0)
    cm.set_editor_property("use_separate_braking_friction", True)
    cm.set_editor_property("rotation_rate", unreal.Rotator(0.0, 0.0, ROT_LENT))
    cm.set_editor_property("min_analog_walk_speed", 30.0)
    ss = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    # motion matching branché (`mouvement.py`) : le maillage `Mesh` porte alors le mannequin UEFN masqué et le composant `Corps` le mannequin visible, leur animation n'est pas à refaire ici
    mm = any(str(lib.get_variable_name(lib.get_data(h))) == "Corps" for h in ss.k2_gather_subobject_data_for_blueprint(bp))
    for h in ss.k2_gather_subobject_data_for_blueprint(bp):
        d = lib.get_data(h)
        nom = lib.get_variable_name(d)
        if nom == "CameraBoom":
            arm = lib.get_object_for_blueprint(d, bp)
            arm.set_editor_property("enable_camera_lag", True)
            arm.set_editor_property("camera_lag_speed", 9.0)
            arm.set_editor_property("camera_lag_max_distance", 70.0)
            arm.set_editor_property("enable_camera_rotation_lag", True)
            arm.set_editor_property("camera_rotation_lag_speed", 14.0)
            arm.set_editor_property("camera_lag_max_time_step", 0.05)
        elif nom == "Mesh" and not mm:
            mesh = lib.get_object_for_blueprint(d, bp)
            abp = unreal.load_asset(f"{ANIM}/ABP_Promeneur")
            if abp:
                mesh.set_editor_property("anim_class", abp.generated_class())
            else:
                log("ABP_Promeneur absent : le maillage garde son animation")


def efface_touches_maj(bp):
    """Les anciens événements Maj (importer.graphe_promeneur : vitesse fixe 350/140) sont remplacés par les touches de `dsl_touches`."""
    ok, v = dsl(BPT, "Write", AssetPath=bp, Dsl="(event `Key|LeftShift` :!delete)", Scope="")
    log("suppression des anciens événements Maj :", ok, str(v)[:200])


def etape_bp():
    chemin = f"{JEU}/BP_Promeneur"
    bp = unreal.load_asset(chemin)
    ajoute_variables(bp, VARS_BP)
    ajoute_fonctions(bp, FONCTIONS_BP)
    L.compile_blueprint(bp)
    ref = chemin + ".BP_Promeneur"
    if EAL.get_metadata_tag(bp, "VC_deplacement") != VERSION or ENV.get("VC_FORCE") == "1":
        txt = lit(BPT, ref) or ""
        if "`Key|LeftShift`" in txt and "350.0" in txt:
            efface_touches_maj(ref)
        ok = True
        for nom, t in (("MajAllure", dsl_allure()), ("MajSol", dsl_sol()), ("MajCamera", dsl_camera()), ("Tick", dsl_tick()), ("touches", dsl_touches())):
            ok = ecrit(BPT, ref, t, "BP_Promeneur." + nom) and ok
        if ok:
            EAL.set_metadata_tag(bp, "VC_deplacement", VERSION)
    return bp


# ------------------------------------------------------------------ Blueprint d'animation
VARS_ABP = {"double": ["AnimSpeed", "AnimY", "AnimRate", "StrideScale", "YawPrec", "YawRate", "HdgPrec", "LatAcc", "VitPrec", "LongAcc", "Roulis", "Tangage", "FauxPas"],
            "bool": ["bStride"]}


def dsl_abp_update():
    return f"""(event `self.BlueprintUpdateAnimation`
  (params (DeltaTimeX :type "Float (single-precision)"))
  (if (`KismetSystemLibrary.IsValid` {S('Character')})
    (bind mc {S('MovementComponent')})
    (bind dt {fmax('DeltaTimeX', '0.001')})
    {setS('Velocity', '(`MovementComponent.Velocity` mc)')}
    (bind vit (`KismetMathLibrary.VSizeXY` {S('Velocity')}))
    {setS('GroundSpeed', 'vit')}
    (bind rot (`Actor.K2_GetActorRotation` {S('Character')}))
    {setS('Direction', fclamp('(`self.CalculateDirection` ' + S('Velocity') + ' rot)', '-45.0', '45.0'))}
    (bind accn (`KismetMathLibrary.VSizeXY` (`CharacterMovementComponent.GetCurrentAcceleration` mc)))
    {setS('IsFalling', '(`NavMovementComponent.IsFalling` mc)')}
    (bind yaw (.yaw rot))
    (bind dyaw {div(normax(sub('yaw', S('YawPrec'))), 'dt')})
    {setS('YawRate', finterp(S('YawRate'), 'dyaw', 'dt', '10.0'))}
    {setS('YawPrec', 'yaw')}
    (if (and (< vit 60.0) (> accn 1.0))
      {setS('AnimSpeed', fmax('vit', fclamp(div(absf(S('YawRate')), '3.0'), '0.0', '100.0')))}
      (else {setS('AnimSpeed', 'vit')}))
    {setS('ShouldMove', '(and (> ' + S('AnimSpeed') + ' 12.0) (or (> accn 1.0) (> vit 20.0)))')}
    ; StrideScale = poids de la marche dans le mélange Repos/Marche : à vitesse lente, des pas plus courts (mélange avec le repos), cadence calée sur la vitesse réelle
    (if (<= {S('AnimSpeed')} {RACE_ANIM})
      {setS('StrideScale', lerp(STRIDE_MIN, '1.0', fclamp(div(sub(S('AnimSpeed'), '90.0'), '210.0'), '0.0', '1.0')))}
      {setS('AnimRate', fclamp(div(S('AnimSpeed'), mul(RACE_ANIM, S('StrideScale'))), '0.6', '1.0'))}
      {setS('StrideScale', fclamp(div(S('AnimSpeed'), mul(RACE_ANIM, S('AnimRate'))), '0.12', '1.0'))}
      (else {setS('AnimRate', '1.0')} {setS('StrideScale', '1.0')}))
    (if (> {S('FauxPas')} 0.5)
      {setS('StrideScale', '1.0')}
      {setS('AnimRate', fclamp(div(S('AnimSpeed'), RACE_ANIM), '0.3', '1.0'))})
    (if (<= {S('AnimSpeed')} {RACE_ANIM})
      {setS('AnimY', mul(RACE_ANIM, S('StrideScale')))}
      (else {setS('AnimY', S('AnimSpeed'))}))
    (bind hdg (`KismetMathLibrary.DegAtan2` (.y {S('Velocity')}) (.x {S('Velocity')})))
    (if (> vit 40.0)
      {setS('LatAcc', finterp(S('LatAcc'), mul('vit', div(normax(sub('hdg', S('HdgPrec'))), 'dt'), '0.0174533'), 'dt', '8.0'))}
      (else {setS('LatAcc', finterp(S('LatAcc'), '0.0', 'dt', '6.0'))}))
    {setS('HdgPrec', 'hdg')}
    {setS('LongAcc', finterp(S('LongAcc'), div(sub('vit', S('VitPrec')), 'dt'), 'dt', '6.0'))}
    {setS('VitPrec', 'vit')}
    {setS('Roulis', finterp(S('Roulis'), fclamp(mul(S('LatAcc'), '0.0095'), '-11.0', '11.0'), 'dt', '5.0'))}
    {setS('Tangage', finterp(S('Tangage'), fclamp(add(mul('vit', '0.012'), mul(S('LongAcc'), '0.010')), '-5.0', '11.0'), 'dt', '5.0'))}))

(event `self.BlueprintInitializeAnimation`
  (bind _ascharacter (cast `Character` (`self.GetOwningActor`)))
  (bind _output_get (set `self.Character` _ascharacter))
  (set `self.MovementComponent` (`Character.CharacterMovement` _output_get)))
"""


PIEDS = (("l", "ik_foot_l", "foot_l", "thigh_l"), ("r", "ik_foot_r", "foot_r", "thigh_r"))


def legik_dsl():
    return " ".join(f"(struct :`IKFootBone` (struct :`BoneName` {ik}) :`FKFootBone` (struct :`BoneName` {fk}) :`NumBonesInLimb` 2 :`bEnableRotationLimit` true)" for _, ik, fk, th in PIEDS)


def pieds_dsl(variante):
    """Tableau FootDefinitions du StrideWarping ; la syntaxe de tableau du dialecte n'est pas documentée : plusieurs essais."""
    el = [f"(struct :`IKFootBone` (struct :`BoneName` {ik}) :`FKFootBone` (struct :`BoneName` {fk}) :`ThighBone` (struct :`BoneName` {th}))" for _, ik, fk, th in PIEDS]
    if variante == 0:
        return "[" + " ".join(el) + "]"
    if variante == 1:
        return "(array " + " ".join(el) + ")"
    return "(`|MakeArray` " + " ".join(el) + ")"


def dsl_abp_graphe(pose_lean=True, stride=None):
    """AnimGraph : machine à états -> (pas raccourcis) -> colonne inclinée (roulis, tangage) -> pieds au sol (Control Rig du gabarit) -> résultat."""
    lean = ""
    src = "Slot_0"
    if pose_lean:
        amont = "ToComp"
        pas = ""
        if stride is not None:
            pas = f"""
  (bind Stride (`StrideWarping` :`ComponentPose` ToComp :`Mode` Manual
    :`StrideDirection` (`KismetMathLibrary.MakeVector` (`KismetMathLibrary.DegCos` {S('Direction')}) (`KismetMathLibrary.DegSin` {S('Direction')}) 0.0)
    :`StrideScale` {S('StrideScale')} :`PelvisBone` (struct :`BoneName` pelvis) :`IKFootRootBone` (struct :`BoneName` ik_foot_root)
    :`FootDefinitions` {pieds_dsl(stride)}))"""
            pas += f"""
  (bind LegIK_0 (`LegIK` :`ComponentPose` Stride :`LegsDefinition` [{legik_dsl()}]))"""
            amont = "LegIK_0"
        lean = f"""
  (bind ToComp (`LocalToComponentSpace` :`LocalPose` Slot_0)){pas}
  (bind Lean1 (`ModifyBone` :`ComponentPose` {amont} :`BoneToModify` (struct :`BoneName` spine_01) :`RotationMode` BMM_Additive :`RotationSpace` BCS_ComponentSpace
    :`Rotation` (`KismetMathLibrary.MakeRotator` {mul(S('Tangage'), '0.30')} {mul(S('Roulis'), '0.30')} 0.0)))
  (bind Lean2 (`ModifyBone` :`ComponentPose` Lean1 :`BoneToModify` (struct :`BoneName` spine_03) :`RotationMode` BMM_Additive :`RotationSpace` BCS_ComponentSpace
    :`Rotation` (`KismetMathLibrary.MakeRotator` {mul(S('Tangage'), '0.45')} {mul(S('Roulis'), '0.45')} 0.0)))
  (bind ToLocal (`ComponentToLocalSpace` :`ComponentPose` Lean2))"""
        src = "ToLocal"
    return f"""(animgraph `AnimGraph`
  (bind StateMachine_1 (`StateMachine` :`Machine` `Main States`))
  (bind Slot_0 (`Slot` :`Source` StateMachine_1)){lean}
  (bind ControlRig_0 (`ControlRig` :`Source` {src} :`ShouldDoIKTrace` (not (`self.IsFalling`)) :`ControlRigAssetReference` (struct :`BlueprintRigClass` /Game/Characters/Mannequins/Rigs/CR_Mannequin_FootIK.CR_Mannequin_FootIK_C) :`AlphaBoolBlend` (struct :`BlendOption` Linear)))
  (bind Root_0 (`Root` :`Result` ControlRig_0))
  (bind StateMachine_0 (`StateMachine` :`Machine` `Locomotion`))
  (bind SaveCachedPose_0 (`SaveCachedPose` :`CacheName` "Locomotion" :`Pose` StateMachine_0)))
"""


def dsl_abp_locomotion(stride=False):
    bs = "/Game/Characters/Mannequins/Anims/Unarmed/BS_Idle_Walk_Run.BS_Idle_Walk_Run"
    walk = f"""  (state `Walk / Run`
    (bind BlendSpacePlayer_0 (`BlendSpacePlayer` :`X` {S('Direction')} :`Y` {S('AnimY')} :`PlayRate` {S('AnimRate')} :`GroupName` Locomotion :`Method` SyncGroup :`BlendSpace` {bs}))
    (bind StateResult_0 (`StateResult` :`Result` BlendSpacePlayer_0)))"""
    return f"""(statemachine `Locomotion`
  (entry `Idle`)
  (state `Idle`
    (bind SequencePlayer_1 (`SequencePlayer` :`Sequence` /Game/Characters/Mannequins/Anims/Unarmed/MM_Idle.MM_Idle))
    (bind StateResult_0 (`StateResult` :`Result` SequencePlayer_1)))
{walk}
  (transition `Idle` `Walk / Run` :`CrossfadeDuration` 0.3 :`BlendMode` Cubic (rule {S('ShouldMove')}))
  (transition `Walk / Run` `Idle` :`CrossfadeDuration` 0.45 :`BlendMode` Cubic (rule (not {S('ShouldMove')}))))
"""


def etape_abp():
    src = f"{ABP_SRC}"
    cible = f"{ANIM}/ABP_Promeneur"
    if not EAL.does_asset_exist(cible):
        if not EAL.does_directory_exist(ANIM):
            EAL.make_directory(ANIM)
        EAL.duplicate_asset(src, cible)
        log("ABP_Promeneur copié depuis ABP_Unarmed")
    abp = unreal.load_asset(cible)
    ref = cible + ".ABP_Promeneur"
    if EAL.get_metadata_tag(abp, "VC_deplacement") == VERSION and ENV.get("VC_FORCE") != "1":
        return abp
    ajoute_variables(abp, VARS_ABP)
    L.compile_blueprint(abp)
    ok = ecrit(BPT, ref, dsl_abp_update(), "ABP.update")
    ok = ecrit(ABT, ref, dsl_abp_locomotion(), "ABP.Locomotion", scope="Locomotion") and ok
    # StrideWarping + LegIK (dsl_abp_graphe(True, v)) ont été essayés : écrits sans erreur mais sans effet mesuré sur le glissement des pieds ;
    # les pas courts viennent du mélange Repos/Marche de l'espace de mélange (voir dsl_abp_update)
    if not ecrit(ABT, ref, dsl_abp_graphe(True), "ABP.AnimGraph (colonne inclinée)", scope="AnimGraph"):
        ok = ecrit(ABT, ref, dsl_abp_graphe(False), "ABP.AnimGraph (sans inclinaison)", scope="AnimGraph") and ok
    t = lit(ABT, ref, "AnimGraph") or ""
    L.compile_blueprint(abp)
    if ok:
        EAL.set_metadata_tag(abp, "VC_deplacement", VERSION)
    EAL.save_loaded_asset(abp)
    return abp


def main():
    t0 = time.time()
    etape_abp()
    bp = etape_bp()
    regle_composants(bp)
    L.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    log("terminé en", round(time.time() - t0, 1), "s")


if __name__ == "__main__" or ENV.get("VC_DEPLACEMENT_MAIN") == "1":
    main()
