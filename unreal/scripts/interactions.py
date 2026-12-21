"""Interactions de Camille : s'asseoir sur un banc ou une chaise libre, s'accouder à une rambarde (chantier M6 de docs/TODO.md ; voir
docs/UNREAL.md, « Interactions de Camille (chantier M6) »).

La conduite (touche F, choix du point, approche, demi-tour, assise, relevé, accoudoir) est en C++ dans le greffon `VCInteractions`
(`UVCInteractionSousSysteme`). Ce script fait les données et les assets :

Sous-étapes (`VC_INTER=a,b`, défaut `points,anims,abp`) :
  points    `unreal/VieuxCarre/Data/interactions.json` d'après `out/vieux_carre/vie.json` : places des bancs (bassin sur le siège, face au cap),
            chaises (idem), garde-corps de la berge (point où l'on se tient, face au fleuve) ; cm et degrés, repère d'Unreal. Python seul :
            `python unreal/scripts/interactions.py points` marche aussi hors d'Unreal.
  anims     animations de banc du Game Animation Sample (copiées dans `Content/Characters/UEFN_Mannequin/Animations/Interactions/Bench`,
            même chemin que dans le GASP : voir docs/UNREAL.md) : racine verrouillée (`force_root_lock`, la racine est rejouée par le C++
            sur la capsule), mouvement de racine permis ; journal de la trajectoire de la racine et de la hauteur du bassin.
  explorer  ne modifie rien : graphe prévu, schémas.
  abp       `ABP_Camille` : variables écrites par le C++ (`SourceInter`, `InterAlpha`, `AccAlpha`, `AccBuste1/2`, `AccMainG/D`, `AccCoudeG/D`,
            `AccPoignetG/D`) et graphe : copie de pose du mannequin du motion matching (`Retarget`) mélangée (`TwoWayBlend`, `InterAlpha`) à
            la copie de pose d'un second mannequin masqué (`SourceInter`, créé par le C++, qui joue les animations de banc) -> espace
            composant -> pieds M5 -> accoudoir (buste penché, `TwoBoneIK` des bras, poignets) -> regard M3 -> espace local. Étiquette `VC_m6` :
            `regard.dsl_graphe` insère ces nœuds quand elle est posée (rejouer `regard.py abp` ou `pieds.py` les garde).
  retirer   graphe sans les nœuds M6 (les variables restent, sans effet), étiquette effacée.
Ordre après `heros.py abp` (qui réécrit graphe et mise à jour) : `pieds.py`, `regard.py abp` (gardent M6 si l'étiquette est là), puis
`posture.py tick,regler` ; si l'étiquette a été perdue : `interactions.py abp`.

Sans interface (verrou `verrou_ue`, quelques secondes) :
    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript
        -script=E:/Cities/CityGame/unreal/scripts/interactions.py -nullrhi -unattended -nosplash -stdout -DisablePlugins=VCReglages
Contrôle en jeu : `jeu_m6.py`.
"""
import json
import math
import os
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
ENV = os.environ
VIE = RACINE / "out" / "vieux_carre" / "vie.json"
DATA = RACINE / "unreal" / "VieuxCarre" / "Data" / "interactions.json"
ETAPES = [e for e in (ENV.get("VC_INTER") or "points,anims,abp").split(",") if e]
VERSION = "1"
BANC = "/Game/Characters/UEFN_Mannequin/Animations/Interactions/Bench/"
ANIMS = ["M_interaction_bench_idle_loop", "M_interaction_bench_into_F_Lfoot", "M_interaction_bench_into_F_Rfoot", "M_interaction_bench_out_to_stand",
         "M_interaction_bench_out_to_walk", "M_interaction_bench_into_L_090_Lfoot", "M_interaction_bench_into_L_090_Rfoot",
         "M_interaction_bench_into_R_090_Lfoot", "M_interaction_bench_into_R_090_Rfoot"]
VARS = {"objet": ["SourceInter"], "double": ["InterAlpha", "AccAlpha"], "vector": ["AccMainG", "AccMainD", "AccCoudeG", "AccCoudeD"],
        "rotator": ["AccBuste1", "AccBuste2", "AccPoignetG", "AccPoignetD"]}


def log(*a):
    t = "[interactions] " + " ".join(str(x) for x in a)
    try:
        import unreal
        unreal.log_warning(t)
    except ImportError:
        print(t)


# ------------------------------------------------------------------ points d'interaction (Python seul)
def ue(x, y, z):
    return [round(100 * x, 1), round(-100 * y, 1), round(100 * z, 1)]


def points():
    """Bancs : une entrée par place (bassin sur le siège : `places`, à la hauteur du banc `z`, siège à `hauteur_assise`), cap = sens où regarde
    la personne assise ; chaises : le point de la chaise ; garde-corps : le point où l'on se tient (0,7 m en retrait de la lisse), face au
    fleuve. Cap de city.json (degrés, x vers l'est, y vers le nord) -> lacet d'Unreal = -cap (Y d'Unreal = -y)."""
    vie = json.loads(VIE.read_text(encoding="utf-8"))
    res = []
    for a in vie["activites"]:
        t = a.get("type")
        if t == "banc":
            for i, (x, y) in enumerate(a.get("places") or [[a["x"], a["y"]]]):
                res.append({"genre": "banc", "pos": ue(x, y, a["z"]), "lacet": round(-a["cap"], 2), "siege": round(100 * a.get("hauteur_assise", 0.45), 1),
                            "banc": [round(100 * a["x"], 1), round(-100 * a["y"], 1)], "place": i})
        elif t == "chaise":
            res.append({"genre": "chaise", "pos": ue(a["x"], a["y"], a["z"]), "lacet": round(-a["cap"], 2), "siege": round(100 * a.get("hauteur_assise", 0.45), 1),
                        "table": bool(a.get("table")), "lieu": a.get("lieu")})
        elif t == "garde_corps":
            res.append({"genre": "rambarde", "pos": ue(a["x"], a["y"], a["z"]), "lacet": round(-a["cap"], 2), "places": a.get("places", 1), "lieu": a.get("lieu")})
    DATA.parent.mkdir(parents=True, exist_ok=True)
    compte = {g: sum(1 for p in res if p["genre"] == g) for g in ("banc", "chaise", "rambarde")}
    texte = json.dumps({"source": "out/vieux_carre/vie.json (activites banc, chaise, garde_corps) ; unreal/scripts/interactions.py points",
                        "unites": "cm et degrés, repère d'Unreal ; lacet = sens où regarde Camille une fois assise ou accoudée ; siege = hauteur de l'assise au-dessus de pos",
                        "compte": compte, "points": res}, ensure_ascii=False, separators=(",", ":"))
    with open(DATA, "w", encoding="utf-8", newline="") as f:
        f.write(texte + "\n")
    log(compte, "points écrits dans", DATA)


# ------------------------------------------------------------------ texte du graphe (appelé par regard.dsl_graphe quand l'étiquette VC_m6 est posée)
def melange(retarget, rtg):
    """Seconde copie de pose (mannequin masqué des interactions, `SourceInter`) et mélange avec la première ; rend (texte, nom du dernier)."""
    t = (f"  (bind M6Inter (`RetargetPoseFromMesh` :`RetargetFrom` CustomSkeletalMeshComponent :`SourceMeshComponent` (`self.SourceInter`) "
         f":`IKRetargeterAsset` {rtg} :`bSuppressWarnings` true))\n"
         f"  (bind M6Melange (`TwoWayBlend` :`A` {retarget} :`B` M6Inter :`Alpha` (`self.InterAlpha`)))\n")
    return t, "M6Melange"


def accoude(src):
    """Accoudoir, en espace composant après les pieds M5 : buste penché (spine_01, spine_03), bras par TwoBoneIK (main et coude visés dans le
    monde : coude sur la lisse, avant-bras vers l'avant et vers le milieu), poignet dans le prolongement de l'avant-bras (rotation locale de la
    pose de référence). Variables à zéro (AccAlpha 0) : pose inchangée. Rend (texte, nom du dernier)."""
    def mb(nom, entree, os_, var):
        return (f"  (bind {nom} (`ModifyBone` :`ComponentPose` {entree} :`BoneToModify` (struct :`BoneName` {os_}) :`RotationMode` BMM_Additive "
                f":`RotationSpace` BCS_ComponentSpace :`TranslationMode` BMM_Ignore :`ScaleMode` BMM_Ignore :`Rotation` (`self.{var}`)))\n")

    def bras(nom, entree, c):
        return (f"  (bind {nom} (`TwoBoneIK` :`ComponentPose` {entree} :`IKBone` (struct :`BoneName` hand_{c}) :`EffectorLocationSpace` BCS_WorldSpace "
                f":`EffectorLocation` (`self.AccMain{c.upper().replace('L', 'G').replace('R', 'D')}`) :`JointTargetLocationSpace` BCS_WorldSpace "
                f":`JointTargetLocation` (`self.AccCoude{c.upper().replace('L', 'G').replace('R', 'D')}`) :`bAllowTwist` true :`Alpha` (`self.AccAlpha`)))\n")

    def poignet(nom, entree, c):
        v = "AccPoignetG" if c == "l" else "AccPoignetD"
        return (f"  (bind {nom} (`ModifyBone` :`ComponentPose` {entree} :`BoneToModify` (struct :`BoneName` hand_{c}) :`RotationMode` BMM_Replace "
                f":`RotationSpace` BCS_ParentBoneSpace :`TranslationMode` BMM_Ignore :`ScaleMode` BMM_Ignore :`Rotation` (`self.{v}`) :`Alpha` (`self.AccAlpha`)))\n")
    t = (mb("M6Buste1", src, "spine_01", "AccBuste1") + mb("M6Buste2", "M6Buste1", "spine_03", "AccBuste2")
         + bras("M6BrasG", "M6Buste2", "l") + bras("M6BrasD", "M6BrasG", "r")
         + poignet("M6PoignetG", "M6BrasD", "l") + poignet("M6PoignetD", "M6PoignetG", "r"))
    return t, "M6PoignetD"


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
    ENV["VC_PIEDS_IMPORT"] = "1"
    import pieds
    return heros, regard, pieds


def anims():
    import unreal
    EAL = unreal.EditorAssetLibrary
    for n in ANIMS:
        ref = BANC + n
        if not EAL.does_asset_exist(ref):
            log("ABSENT :", ref, "(copier les animations de banc du GASP, voir docs/UNREAL.md)")
            continue
        a = unreal.load_asset(ref)
        avant = (a.get_editor_property("enable_root_motion"), a.get_editor_property("force_root_lock"))
        a.set_editor_property("enable_root_motion", True)
        a.set_editor_property("force_root_lock", True)
        if avant != (True, True):
            EAL.save_loaded_asset(a)
        L = a.get_play_length()
        traj = []
        for i in range(0, int(L * 4) + 1):
            t = min(L, i * 0.25)
            r = unreal.AnimationLibrary.get_bone_pose_for_time(a, "root", t, False)
            p = unreal.AnimationLibrary.get_bone_pose_for_time(a, "pelvis", t, False)
            traj.append([round(t, 2), round(r.translation.x, 1), round(r.translation.y, 1), round(r.rotation.rotator().yaw, 1), round(p.translation.z, 1)])
        log("anim", n, "durée", round(L, 2), "racine verrouillée (avant :", avant, ") ; t, x, y, lacet, bassin z :", json.dumps(traj[::2]))


def explorer():
    h, r, _ = _modules()
    log("graphe prévu :", r.dsl_graphe(h, m6=True).replace("\n", " "))
    ref = f"{h.ABP}.ABP_{h.NOM}"
    for nd in ("TwoWayBlend", "ModifyBone"):
        ok, v = h.dsl(h.ABT, "Schema", AssetPath=ref, NodeType=nd)
        log("Schema", nd, ":", (str(v) if ok else "ÉCHEC " + str(v))[:1500].replace("\n", " "))


def abp():
    import unreal
    h, r, pd = _modules()
    L, EAL = h.L, h.EAL
    a = unreal.load_asset(h.ABP)
    deja = {str(n) for n in L.list_member_variable_names(a)}
    types = {"objet": L.get_object_reference_type(unreal.SkeletalMeshComponent), "double": pd.type_reel(L), "vector": pd.type_vecteur(L, unreal),
             "rotator": r.type_rotateur(L, unreal)}
    for typ, noms in VARS.items():
        for n in noms:
            if n not in deja and (types[typ] is None or not L.add_member_variable(a, n, types[typ])):
                log("ÉCHEC : variable non créée :", n)
                return False
    for noms in VARS.values():
        for n in noms:
            try:
                L.set_blueprint_variable_instance_editable(a, n, True)
            except Exception as e:
                log("variable non modifiable :", n, str(e)[:100])
    L.compile_blueprint(a)
    ref = f"{h.ABP}.ABP_{h.NOM}"
    ok = h.ecrit(h.ABT, ref, r.dsl_graphe(h, m6=True), "ABP_Camille.AnimGraph (M6 + pieds M5 + regard M3)", scope="AnimGraph")
    a = unreal.load_asset(h.ABP)
    L.compile_blueprint(a)
    EAL.set_metadata_tag(a, "VC_m6", VERSION if ok else "")
    if ok:
        EAL.save_asset(h.ABP)
    else:
        log("ÉCHEC : rien n'est enregistré")
    ok2, v = h.dsl(h.ABT, "Read", AssetPath=ref, Scope="AnimGraph", bIncludePositions=False)
    log("relu AnimGraph :", str(v)[:6000].replace("\n", " "))
    return ok


def retirer():
    import unreal
    h, r, _ = _modules()
    ref = f"{h.ABP}.ABP_{h.NOM}"
    ok = h.ecrit(h.ABT, ref, r.dsl_graphe(h, m6=False), "ABP_Camille.AnimGraph (sans M6)", scope="AnimGraph")
    a = unreal.load_asset(h.ABP)
    h.L.compile_blueprint(a)
    h.EAL.set_metadata_tag(a, "VC_m6", "")
    h.EAL.save_asset(h.ABP)
    log("nœuds M6 retirés :", ok)


def main():
    if "points" in ETAPES:
        points()
    try:
        import unreal  # noqa: F401
    except ImportError:
        if any(e != "points" for e in ETAPES):
            log("hors d'Unreal : seule l'étape points est jouée")
        return
    if "anims" in ETAPES:
        anims()
    if "explorer" in ETAPES:
        explorer()
    if "retirer" in ETAPES:
        retirer()
    if "abp" in ETAPES:
        abp()
    log("terminé")


if not ENV.get("VC_INTER_IMPORT"):            # regard.py l'importe pour `melange()` et `accoude()` : ne rien jouer alors
    if len(sys.argv) > 1 and not ENV.get("VC_INTER"):
        ETAPES = [e for e in sys.argv[1].split(",") if e]
    main()
