"""Pose des pieds du joueur sur le sol : bordures de trottoir, marches, pentes (chantier M5 de docs/TODO.md ; voir docs/UNREAL.md, « Bordures,
marches et pentes (chantier M5) »).

Le joueur copie la pose du mannequin masqué (`ABP_Camille`, `RetargetPoseFromMesh`), qui marche sur un sol plat : sur une marche, un pied
traverse la pierre ou flotte. Ce script ajoute à `ABP_Camille`, sans toucher `ABP_Moteur` ni le retargeter :
  - fonction `MajPieds` (appelée par l'évènement de mise à jour de heros.py, `heros.dsl_abp_update`, à chaque image, après le tick du mannequin) :
    pour chaque pied, deux rayons vers le bas (canal Visibility, le joueur et le promeneur ignorés), à l'aplomb de la cheville et de la pointe
    (os `foot` et `ball` du mannequin, écart latéral ramené comme le fait le retargeter, x `RAPPROCHE`) ; le sol retenu est le plus haut des deux
    (pied posé sur l'arête : il porte sur la marche), gardé tant que le pied reste posé ; écart au plan du maillage (sol de l'animation, à `SOL`
    cm près), borné à ±45 cm, lissé ;
    bassin = le plus bas des deux écarts (la jambe la plus basse doit pouvoir atteindre son sol), hauteur lissée dans le monde (`LISSE_BASSIN`) ; but de chaque pied en espace composant =
    position animée + écart ; force de l'IK = écart du pied à celui du bassin / 2 cm (sur sol plat, rien ne change : pose de M1 intacte) ;
  - graphe : copie de pose -> espace composant -> `ModifyBone` du bassin (translation) -> `TwoBoneIK` gauche et droite (pied sur son but,
    genou dans le plan de la jambe animée) -> chaîne du regard M3 (buste, cou, tête) -> espace local -> sortie. Le graphe est écrit par
    `regard.dsl_graphe` (qui insère `chaine()` quand l'étiquette `VC_pieds` est posée) : rejouer `regard.py abp` garde les pieds.

Sous-étapes (`VC_PIEDS=a,b`, défaut `abp`) :
  explorer  ne modifie rien : journal du graphe, des fonctions, du texte prévu.
  abp       variables, fonction `MajPieds`, évènement de mise à jour, graphe ; étiquette `VC_pieds`.
  retirer   graphe du regard sans les pieds, mise à jour sans appel ; les fonctions restent (sans effet), étiquette effacée.
Ordre après `heros.py abp` (qui réécrit graphe et mise à jour) : `regard.py abp` (garde les pieds si l'étiquette est là), `posture.py tick,regler`.

Sans interface (verrou `verrou_ue`, quelques secondes) :
    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript
        -script=E:/Cities/CityGame/unreal/scripts/pieds.py -nullrhi -unattended -nosplash -stdout -DisablePlugins=VCReglages
Contrôle en jeu : `jeu_m5.py`.
"""
import os
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
ENV = os.environ
ETAPES = [e for e in (ENV.get("VC_PIEDS") or "abp").split(",") if e]
VERSION = "1"
RAPPROCHE = float(ENV.get("VC_POSTURE_RAPPROCHE") or 0.6)       # écart latéral des pieds du joueur / celui du mannequin (posture.py, M1)
# Le joueur par rapport au mannequin (mesuré sur m2_trace_apres.json : 2 075 images, os foot) : 0,5 cm plus en avant, 1,3 cm plus bas
CORR_AV = float(ENV.get("VC_PIEDS_AVANT") or 0.5)
CORR_Z = float(ENV.get("VC_PIEDS_Z") or -1.3)
PORTEE = 60.0              # rayons de +60 à -60 cm autour du sol de l'animation
# Sur sol plat, le plan du maillage (sol de l'animation) est 3,15 cm au-dessus du sol réel (capsule posée à ~2 cm du sol par le mouvement du
# personnage, maillage 89 cm sous son centre ; mesuré au repos, m5_trace_avant.json) : sans ce décalage, la pose des pieds abaisserait le joueur de 3 cm
# partout. Sur sol plat, l'écart retenu est donc nul et la pose de M1 inchangée.
SOL = float(ENV.get("VC_PIEDS_SOL") or 3.15)
BORNE = 45.0               # écart au sol retenu, cm
LISSE_PIED = 18.0          # vitesse de FInterpTo des écarts des pieds (1/s)
# Bassin : sa hauteur dans le monde (plan du maillage + le plus bas des deux écarts des pieds) est lissée (FInterpTo, 1/s) sans jamais dépasser
# de plus de BASSIN_JEU cm la hauteur qui laisse le pied le plus bas atteindre son sol ; les sauts de la capsule à chaque marche (le maillage
# suit la capsule) sont ainsi étalés eux aussi. Réglé le 21/12 : une poursuite à vitesse bornée (60 cm/s) dans l'espace du maillage ajoutait
# sa vitesse à celle de la capsule (bassin à 140 cm/s dans les marches, 90 sans la pose des pieds).
LISSE_BASSIN = float(ENV.get("VC_PIEDS_BASSIN") or 5.0)
BASSIN_JEU = 2.0
PLEIN = 2.0                # cm d'écart pied / bassin pour une IK à pleine force
# Pied posé (pointe du mannequin à moins de SEUIL_POSE cm de son sol plat ; au repos : 2,5 cm) : le sol de ce pied est gardé tel qu'il était au
# moment de poser le pied. Sans cela, un pied qui glisse un peu en arrière pendant l'appui (défaut connu du motion matching, accentué dans les
# marches où la capsule ralentit) passe l'arête : son sol tombe d'une marche et le pied avec (vu le 21/12 : 15 cm d'un coup en haut du portail).
SEUIL_POSE = float(ENV.get("VC_PIEDS_POSE") or 5.0)
SAUT_MAX = 50.0            # cm : un sol gardé plus loin que cela du sol tracé (chute) est oublié,
GLISSE_MAX = 25.0          # ainsi que celui d'un pied qui s'est éloigné de plus de 25 cm de l'endroit où il a été posé (téléportation, glissement)
VIT_POSE = 40.0            # cm/s : au-delà, la pointe du pied du mannequin n'est plus posée, même près du sol (début du pas, vu le 21/12)

VARS = {"double": ["PiedG", "PiedD", "Bassin", "AlphaG", "AlphaD", "SolG", "SolD", "ZBassin"], "vector": ["TBassin", "EffG", "EffD", "PoseG", "PoseD", "PrecG", "PrecD"], "bool": ["bM5Coupe"]}
FONCTIONS = ("MajPieds",)


def log(*a):
    t = "[pieds] " + " ".join(str(x) for x in a)
    try:
        import unreal
        unreal.log_warning(t)
    except ImportError:
        print(t)


# ------------------------------------------------------------------ texte (dialecte des outils de graphes du moteur)
def chaine(src):
    """Noeuds du graphe d'animation, de la pose en espace composant `src` au dernier noeud ; rend (texte, nom du dernier)."""
    def jambe(nom, entree, c, alpha, eff):
        return (f"  (bind {nom} (`TwoBoneIK` :`ComponentPose` {entree} :`IKBone` (struct :`BoneName` foot_{c}) :`EffectorLocationSpace` BCS_ComponentSpace "
                f":`EffectorLocation` (`self.{eff}`) :`JointTargetLocationSpace` BCS_BoneSpace :`JointTarget` (struct :`BoneReference` (struct :`BoneName` calf_{c})) "
                f":`Alpha` (`self.{alpha}`)))\n")
    t = (f"  (bind M5Bassin (`ModifyBone` :`ComponentPose` {src} :`BoneToModify` (struct :`BoneName` pelvis) :`TranslationMode` BMM_Additive "
         f":`TranslationSpace` BCS_ComponentSpace :`RotationMode` BMM_Ignore :`ScaleMode` BMM_Ignore :`Translation` (`self.TBassin`)))\n"
         + jambe("M5JambeG", "M5Bassin", "l", "AlphaG", "EffG")
         + jambe("M5JambeD", "M5JambeG", "r", "AlphaD", "EffD"))
    return t, "M5JambeD"


def dsl_maj_pieds():
    """Fonction `MajPieds` SANS paramètres (le dialecte refuse de changer la signature d'une fonction d'un Blueprint d'animation) : durée de
    l'image lue par GetWorldDeltaSeconds, calculs écrits en ligne pour les deux pieds."""
    def point(n, os_):
        # point du mannequin ramené sous le pied du joueur : écart latéral (axe X de l'os racine du mannequin) x RAPPROCHE
        return (f"    (bind l{n} (`KismetMathLibrary.InverseTransformLocation` rt (`SceneComponent.GetSocketLocation` src \"{os_}\")))\n"
                f"    (bind p{n} (`KismetMathLibrary.TransformLocation` rt (`KismetMathLibrary.MakeVector` (* (.x l{n}) {RAPPROCHE}) (.y l{n}) (.z l{n}))))\n")

    def sol(n):
        # hauteur du sol sous le point (rayon de z0 + PORTEE à z0 - PORTEE, canal Visibility, le joueur et le promeneur ignorés) ; z0 si rien
        return (f"    (bind (h{n} t{n}) (`KismetSystemLibrary.LineTraceSingle` :`Start` (`KismetMathLibrary.MakeVector` (.x p{n}) (.y p{n}) (+ z0 {PORTEE})) "
                f":`End` (`KismetMathLibrary.MakeVector` (.x p{n}) (.y p{n}) (- z0 {PORTEE})) :`bTraceComplex` true :`ActorsToIgnore` ign))\n"
                f"    (bind (_a{n} _b{n} _c{n} _d{n} _e{n} i{n}) (`GameplayStatics.BreakHitResult` h{n}))\n"
                f"    (bind z{n} (`KismetMathLibrary.SelectFloat` (.z i{n}) (- z0 {SOL}) t{n}))\n")

    def interp(var, cible, v):
        return f"    (set `self.{var}` (`KismetMathLibrary.FInterpTo` (`self.{var}`) {cible} dt {v}))\n"

    def but(n, var):
        return (f"(`KismetMathLibrary.InverseTransformLocation` ct (`KismetMathLibrary.MakeVector` (+ (.x p{n}) (* (.x av) {CORR_AV})) "
                f"(+ (.y p{n}) (* (.y av) {CORR_AV})) (+ (.z p{n}) (`self.{var}`) {CORR_Z})))")

    def alpha(var):
        return f"(`KismetMathLibrary.FClamp` (/ (`KismetMathLibrary.Abs` (- (`self.{var}`) (`self.Bassin`))) {PLEIN}) 0.0 1.0)"

    def garde(c, a, b, var):
        # sol du pied : tracé tant que le pied est levé, gardé tant qu'il est posé
        return (f"    (bind trace{c} (`KismetMathLibrary.FMax` z{a} z{b}))\n"
                f"    (bind vit{c} (/ (`KismetMathLibrary.VSizeXY` (`KismetMathLibrary.Subtract_VectorVector` p{b} (`self.Prec{c}`))) (`KismetMathLibrary.FMax` dt 0.001)))\n"
                f"    (if (or (or (> (- (.z p{b}) z0) {SEUIL_POSE}) (> vit{c} {VIT_POSE}))\n"
                f"            (or (> (`KismetMathLibrary.Abs` (- trace{c} (`self.{var}`))) {SAUT_MAX})\n"
                f"                (> (`KismetMathLibrary.VSizeXY` (`KismetMathLibrary.Subtract_VectorVector` p{b} (`self.Pose{c}`))) {GLISSE_MAX})))\n"
                f"      (set `self.{var}` trace{c})\n"
                f"      (set `self.Pose{c}` p{b}))\n"
                # après le test : les nœuds purs du graphe sont évalués à l'usage, `vit` lirait sinon la position déjà remplacée
                f"    (set `self.Prec{c}` p{b})\n")

    def ecart(var):
        return f"(`KismetMathLibrary.SelectFloat` (`KismetMathLibrary.FClamp` (- (+ (`self.{var}`) {SOL}) z0) {-BORNE} {BORNE}) 0.0 auSol)"
    return ("(fn `MajPieds`\n"
            "  (bind src (`self.SourceMesh`))\n"
            "  (if (`KismetSystemLibrary.IsValid` src)\n"
            "    (bind perso (cast `Character` (`Actor.GetAttachParentActor` (`self.GetOwningActor`))))\n"
            "    (bind dt (`GameplayStatics.GetWorldDeltaSeconds`))\n"
            "    (bind moi (`self.GetOwningActor`))\n"
            "    (bind ign (`|MakeArray` moi perso))\n"
            "    (bind comp (`self.GetOwningComponent`))\n"
            "    (bind ct (`SceneComponent.K2_GetComponentToWorld` comp))\n"
            "    (bind z0 (.z (`SceneComponent.K2_GetComponentLocation` comp)))\n"
            "    (bind av (`Actor.GetActorForwardVector` perso))\n"
            "    (bind rt (`SceneComponent.GetSocketTransform` src \"root\" \"RTS_World\"))\n"
            + point("fl", "foot_l") + point("bl", "ball_l") + point("fr", "foot_r") + point("br", "ball_r")
            + sol("fl") + sol("bl") + sol("fr") + sol("br")
            # bM5Coupe (réglable en jeu, `jeu_m5.py`) : écarts ramenés à zéro, pose de la copie inchangée (comparaison avant / après dans une même session)
            + "    (bind auSol (and (`CharacterMovementComponent.IsMovingOnGround` (`Character.CharacterMovement` perso)) (not (`self.bM5Coupe`))))\n"
            + garde("G", "fl", "bl", "SolG") + garde("D", "fr", "br", "SolD")
            + interp("PiedG", ecart("SolG"), LISSE_PIED)
            + interp("PiedD", ecart("SolD"), LISSE_PIED)
            # bassin : hauteur dans le monde lissée, bornée par le pied le plus bas (voir LISSE_BASSIN) ; recalée si elle s'écarte de plus de 60 cm
            + ("    (bind cibleB (+ z0 (`KismetMathLibrary.FMin` (`self.PiedG`) (`self.PiedD`))))\n"
               "    (if (> (`KismetMathLibrary.Abs` (- (`self.ZBassin`) cibleB)) 60.0) (set `self.ZBassin` cibleB))\n"
               f"    (set `self.ZBassin` (`KismetMathLibrary.FMin` (`KismetMathLibrary.FInterpTo` (`self.ZBassin`) cibleB dt {LISSE_BASSIN}) (+ cibleB {BASSIN_JEU})))\n"
               "    (set `self.Bassin` (- (`self.ZBassin`) z0))\n")
            + "    (set `self.TBassin` (`KismetMathLibrary.MakeVector` 0.0 0.0 (`self.Bassin`)))\n"
            + f"    (set `self.EffG` {but('fl', 'PiedG')})\n"
            + f"    (set `self.EffD` {but('fr', 'PiedD')})\n"
            + f"    (set `self.AlphaG` {alpha('PiedG')})\n"
            + f"    (set `self.AlphaD` {alpha('PiedD')})))\n")


# ------------------------------------------------------------------ Unreal
def _modules():
    sys.path.insert(0, str(ICI))
    import heros
    avant = ENV.get("VC_REGARD")
    ENV["VC_REGARD"] = "aucune"                 # regard.py joue ses étapes à l'import dans Unreal : aucune ici
    try:
        import regard
    finally:
        if avant is None:
            ENV.pop("VC_REGARD", None)
        else:
            ENV["VC_REGARD"] = avant
    return heros, regard


def type_vecteur(L, unreal):
    for f, arg in (("get_struct_type", unreal.Vector.static_struct()), ("get_basic_type_by_name", "vector")):
        fn = getattr(L, f, None)
        if fn is None:
            continue
        try:
            t = fn(arg)
            if t is not None:
                return t
        except Exception:
            pass
    return None


def type_reel(L):
    for essai in ("double", "real", "float"):
        try:
            return L.get_basic_type_by_name(essai)
        except Exception:
            continue
    return None


def lire(h, ref, scope):
    ok, v = h.dsl(h.ABT if scope else h.BPT, "Read", AssetPath=ref, Scope=scope, bIncludePositions=False)
    return str(v) if ok else "ÉCHEC " + str(v)


def explorer():
    h, r = _modules()
    ref = f"{h.ABP}.ABP_{h.NOM}"
    log("AnimGraph :", lire(h, ref, "AnimGraph")[:4000].replace("\n", " "))
    log("EventGraph :", lire(h, ref, "")[:6000].replace("\n", " "))
    log("graphe prévu :", r.dsl_graphe(h, pieds=True).replace("\n", " "))
    log("MajPieds prévu :", dsl_maj_pieds().replace("\n", " "))


def abp():
    import unreal
    h, r = _modules()
    L, EAL = h.L, h.EAL
    a = unreal.load_asset(h.ABP)
    deja = {str(n) for n in L.list_member_variable_names(a)}
    types = {"double": type_reel(L), "vector": type_vecteur(L, unreal), "bool": L.get_basic_type_by_name("bool")}
    for typ, noms in VARS.items():
        for n in noms:
            if n not in deja and (types[typ] is None or not L.add_member_variable(a, n, types[typ])):
                log("ÉCHEC : variable non créée :", n)
                return False
    for noms in VARS.values():                          # modifiables depuis Python (jeu_m5.py règle bM5Coupe, lit les écarts)
        for n in noms:
            try:
                L.set_blueprint_variable_instance_editable(a, n, True)
            except Exception as e:
                log("variable non modifiable :", n, str(e)[:100])
    graphes = {str(n) for n in L.list_graph_names(a)}
    for f in FONCTIONS:
        if f not in graphes:
            L.add_function_graph(a, f)
    L.compile_blueprint(a)
    ref = f"{h.ABP}.ABP_{h.NOM}"
    ok = True
    ok = h.ecrit(h.BPT, ref, dsl_maj_pieds(), "ABP_Camille.MajPieds") and ok
    ok = h.ecrit(h.BPT, ref, h.dsl_abp_update(pieds=True), "ABP_Camille.update (avec MajPieds)") and ok
    ok = h.ecrit(h.ABT, ref, r.dsl_graphe(h, pieds=True), "ABP_Camille.AnimGraph (pieds M5 + regard M3)", scope="AnimGraph") and ok
    a = unreal.load_asset(h.ABP)
    L.compile_blueprint(a)
    EAL.set_metadata_tag(a, "VC_pieds", VERSION if ok else "")
    if ok:
        EAL.save_asset(h.ABP)
    else:
        log("ÉCHEC : rien n'est enregistré")
    log("relu AnimGraph :", lire(h, ref, "AnimGraph")[:4000].replace("\n", " "))
    log("relu EventGraph :", lire(h, ref, "")[:8000].replace("\n", " "))
    return ok


def retirer():
    import unreal
    h, r = _modules()
    ref = f"{h.ABP}.ABP_{h.NOM}"
    ok = h.ecrit(h.ABT, ref, r.dsl_graphe(h, pieds=False), "ABP_Camille.AnimGraph (regard sans pieds)", scope="AnimGraph")
    ok = h.ecrit(h.BPT, ref, h.dsl_abp_update(pieds=False), "ABP_Camille.update (sans MajPieds)") and ok
    a = unreal.load_asset(h.ABP)
    h.L.compile_blueprint(a)
    h.EAL.set_metadata_tag(a, "VC_pieds", "")
    h.EAL.save_asset(h.ABP)
    log("pose des pieds retirée :", ok)


def main():
    try:
        import unreal  # noqa: F401
    except ImportError:
        print(dsl_maj_pieds())
        return
    if "explorer" in ETAPES:
        explorer()
    if "retirer" in ETAPES:
        retirer()
    if "abp" in ETAPES:
        abp()
    log("terminé")


if not ENV.get("VC_PIEDS_IMPORT"):            # regard.py l'importe pour `chaine()` : ne rien jouer alors
    main()
