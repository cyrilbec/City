"""Gestes de conversation Rocketbox (chantier M8) : import pour les passants, transfert sur le mannequin UEFN pour le joueur.

Les 109 clips de `assets/people/gestes/` sont d'abord recalés et exportés par Blender avec les autres clips des passants :
    blender -b --factory-startup -P tools/export_passants.py -- out/vieux_carre/passants --ajouter
(ils portent `"geste": true` dans passants.json). La table qui dit quel clip jouer est `unreal/VieuxCarre/Data/gestes.json`
(vérifiée par `python tools/verifie_gestes.py`).

Sous-étapes, `VC_GESTES=a,b,c` (défaut `explorer`, qui ne modifie rien) :
  explorer    écrit dans le journal ce qui manque : clips à importer, rig, retargeter, clips du joueur
  importer    importe dans /Game/Passants/Animations/<F|M>/A_<F|M>_<clip> les gestes absents (fonctions de foule.py, même réglages,
              piste `root` corrigée) ; rien d'autre de la foule n'est touché
  retarget    /Game/Camille/Gestes/IK_Rocketbox_F, IK_UEFN_Gestes et RTG_Rocketbox_UEFN, générés par le moteur
              (personnage Rocketbox de référence -> SKM_UEFN_Mannequin, qui porte le motion matching du joueur)
  transferer  copie transférée de chaque geste F vers /Game/Camille/Gestes/A_C_<clip> (IKRetargetBatchOperation)

Le joueur ne joue rien tant que le slot de gestes n'est pas ajouté à ABP_Moteur (haut du corps, voir docs/UNREAL.md, M8).

Lancement (sans interface ; verrou `verrou_ue` gardé pendant toute la commande, une seule session Unreal) :
    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript
        -script=E:/Cities/CityGame/unreal/scripts/gestes.py -nullrhi -unattended -nosplash -stdout
"""
import json
import os
import sys
import time
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import foule  # noqa: E402  (n'exécute rien à l'import : main() n'est appelé que lancé seul)

ENV = os.environ
T0 = time.time()
ETAPES = [e for e in (ENV.get("VC_GESTES") or "explorer").split(",") if e]
FORCE = ENV.get("VC_FORCE") == "1"
EAL = unreal.EditorAssetLibrary
DOSSIER = "/Game/Camille/Gestes"
SKM_UEFN = "/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin"
RTG = f"{DOSSIER}/RTG_Rocketbox_UEFN"
VERSION = "1"


def log(*a):
    print(f"[gestes {time.time() - T0:7.1f}s]", *a, flush=True)
    unreal.log_warning("[gestes] " + " ".join(str(x) for x in a))


def inventaire():
    """passants.json réduit aux gestes (clips marqués `geste`)."""
    inv = json.loads((foule.PASS / "passants.json").read_text(encoding="utf-8"))
    inv["clips"] = {g: {c: i for c, i in inv["clips"].get(g, {}).items() if i.get("geste")} for g in "FM"}
    return inv


def chemin_passant(g, c):
    return f"{foule.P}/Animations/{g}/A_{g}_{c}"


def chemin_joueur(c):
    return f"{DOSSIER}/A_C_{c}"


def maillage_reference(inv):
    """Maillage du personnage de référence F (celui sur lequel les clips sont recalés)."""
    ref = inv["squelettes"]["F"]["reference"]
    p = f"{foule.P}/Personnages/{ref}/SKM_{ref}_v0"
    return unreal.load_asset(p) if EAL.does_asset_exist(p) else None


def explorer(inv):
    for g in "FM":
        manque = [c for c in inv["clips"][g] if not EAL.does_asset_exist(chemin_passant(g, c))]
        log(f"passants {g} : {len(inv['clips'][g])} gestes exportés, {len(manque)} à importer", manque[:8])
    log("maillage de référence F :", bool(maillage_reference(inv)), "; mannequin UEFN :", EAL.does_asset_exist(SKM_UEFN))
    log("retargeter :", EAL.does_asset_exist(RTG))
    manque = [c for c in inv["clips"]["F"] if not EAL.does_asset_exist(chemin_joueur(c))]
    log(f"le joueur : {len(manque)} gestes à transférer")


def importer(inv):
    if not FORCE:
        for g in "FM":
            inv["clips"][g] = {c: i for c, i in inv["clips"][g].items() if not EAL.does_asset_exist(chemin_passant(g, c))}
    if not any(inv["clips"][g] for g in "FM"):
        log("rien à importer")
        return
    for g in "FM":
        if foule.squelette(g) is None:
            raise RuntimeError(f"squelette des passants {g} absent : lancer d'abord l'étape foule (assets)")
    foule.importe_animations(inv)


def cree(nom, classe, usine):
    p = f"{DOSSIER}/{nom}"
    if EAL.does_asset_exist(p):
        return unreal.load_asset(p)
    EAL.make_directory(DOSSIER)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(nom, DOSSIER, classe, usine)


def retarget(inv):
    if EAL.does_asset_exist(RTG) and not FORCE and EAL.get_metadata_tag(unreal.load_asset(RTG), "VC_gestes") == VERSION:
        log("retargeter déjà fait")
        return unreal.load_asset(RTG)
    src, dst = maillage_reference(inv), unreal.load_asset(SKM_UEFN)
    if src is None or dst is None:
        raise RuntimeError("maillage Rocketbox de référence ou mannequin UEFN absent")
    a = cree("IK_Rocketbox_F", unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    b = cree("IK_UEFN_Gestes", unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    r = cree("RTG_Rocketbox_UEFN", unreal.IKRetargeter, unreal.IKRetargetFactory())
    res = unreal.IKRetargetEvaluationToolset.auto_generate_retarget_assets(src, dst, a, b, r)
    log("retargeter Rocketbox F -> UEFN :", res)
    EAL.set_metadata_tag(r, "VC_gestes", VERSION)
    for x in (a, b, r):
        EAL.save_loaded_asset(x)
    return r


def transferer(inv):
    rtg = unreal.load_asset(RTG) if EAL.does_asset_exist(RTG) else None
    if rtg is None:
        raise RuntimeError("retargeter absent : lancer la sous-étape retarget")
    src, dst = maillage_reference(inv), unreal.load_asset(SKM_UEFN)
    a_faire = [c for c in inv["clips"]["F"] if FORCE or not EAL.does_asset_exist(chemin_joueur(c))]
    a_faire = [c for c in a_faire if EAL.does_asset_exist(chemin_passant("F", c))]
    if not a_faire:
        log("rien à transférer")
        return
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    donnees = [reg.get_asset_by_object_path(f"{chemin_passant('F', c)}.A_F_{c}") for c in a_faire]
    faits = unreal.IKRetargetBatchOperation.duplicate_and_retarget(donnees, src, dst, rtg, "A_F_", "A_C_", "", "", False)
    n = 0
    for d in faits:
        p = str(d.package_name)
        nom = p.rsplit("/", 1)[-1]
        cible = f"{DOSSIER}/{nom}"
        if p != cible:
            if EAL.does_asset_exist(cible):
                EAL.delete_asset(cible)
            EAL.rename_asset(p, cible)
        EAL.save_asset(cible)
        n += 1
    log(f"le joueur : {n} gestes transférés dans {DOSSIER}")


def main():
    log("étapes :", ETAPES)
    inv = inventaire()
    if "explorer" in ETAPES:
        explorer(inv)
    if "importer" in ETAPES:
        importer(inv)
    if "retarget" in ETAPES:
        retarget(inv)
    if "transferer" in ETAPES:
        transferer(inventaire())
    log("terminé")


if __name__ == "__main__":
    main()
