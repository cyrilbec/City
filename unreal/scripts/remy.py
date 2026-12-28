"""Héros masculin jouable : Rémy Arceneaux (chantier M39 de docs/TODO.md, docs/UNREAL.md « Personnage masculin »).

Aucun téléchargement. Seul service en ligne : le rig du visage par le service MetaHuman d'Epic (étape rig, accord de l'utilisateur). Visage = mélange de préréglages inventés
d'Epic (Core Data) posé sur la copie de l'un d'eux dont les textures sont déjà là (/Game/Passants/MH/MHC_Victor) ; corps et tête exportés par le moteur,
habillés par `blender/remy_habits.py`, cheveux, barbe, sourcils et cils en mèches du Core Data liés à la tête exportée.

VC_REMY : sous-étapes.
  modele   (éditeur avec rendu, deux verrous) /Game/Remy/MHC_Remy -> maillages et matériaux dans /Game/Remy/Modele, FBX et textures dans out/vieux_carre/remy
  rig      (éditeur avec rendu) rig du visage de /Game/Remy/MHC_Remy par le service d'Epic (envoi du visage, rien d'autre)
  assembler (éditeur avec rendu) tête riggée et ABP_Face dans /Game/Remy/Assemble
  importer (éditeur avec rendu, deux verrous) corps habillé, matériaux, liaisons des mèches, /Game/MetaHumans/MHC_Remy/BP_MHC_Remy
Ensuite, comme pour le premier corps (VC_HEROS_NOM=Remy) : heros.py (VC_HEROS=retarget,abp), regard.py abp, pieds.py abp. Aucun changement de BP_Promeneur :
le greffon VCReglages (VCPersonnage.cpp) échange la classe de l'acteur enfant selon le réglage « Personnage ».

    UnrealEditor.exe <projet> -RenderOffScreen -unattended -nosplash "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/remy.py"
"""
import json
import os
import sys
import time
import traceback
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
RACINE = PROJET.parent.parent
SORTIE = RACINE / "out" / "vieux_carre" / "remy"
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
AR = unreal.AssetRegistryHelpers.get_asset_registry()
MEL = unreal.MaterialEditingLibrary
OPT = "/MetaHumanCharacter/Optional"
BASE = "/Game/Passants/MH/MHC_Victor"                       # textures haute définition déjà reçues (mh_foule.py, 22/12)
PERSO = "/Game/Remy/MHC_Remy"
MODELE = "/Game/Remy/Modele"
MH = "/Game/MetaHumans/MHC_Remy"
ASSEMBLE = "/Game/Remy/Assemble"                              # assemblage à part (dossier commun compris) : rien du premier personnage n'est touché
ETAPES = [e for e in (ENV.get("VC_REMY") or "modele").split(",") if e]
# visage : Victor (35 ans) adouci par deux autres préréglages, pour ne pas le confondre avec le passant qui a le visage de Victor
VISAGE = ENV.get("VC_REMY_VISAGE") or "Victor:0.6,Mikel:0.25,Lorenzo:0.15"
TAILLE = float(ENV.get("VC_REMY_TAILLE") or 181.0)


def log(*a):
    unreal.log_warning("[remy] " + " ".join(str(x) for x in a))


def ecrit(asset, fichier):
    """FBX d'un maillage ou PNG d'une texture."""
    fichier.parent.mkdir(parents=True, exist_ok=True)
    t = unreal.AssetExportTask()
    t.object, t.filename, t.automated, t.prompt, t.replace_identical = asset, str(fichier), True, False, True
    if isinstance(asset, unreal.Texture):
        t.exporter = unreal.TextureExporterPNG()
    else:
        o = unreal.FbxExportOption()
        o.ascii, o.level_of_detail, o.collision, o.vertex_color = False, False, False, True
        t.options = o
    return unreal.Exporter.run_asset_export_task(t)


# ------------------------------------------------------------------ modèle
def melange(sub, c):
    poids = [(p.split(":")[0], float(p.split(":")[1])) for p in VISAGE.split(",")]
    total = sum(w for _, w in poids)
    somme = None
    for nom, w in poids:
        pre = unreal.load_asset(f"{OPT}/Presets/{nom}")
        if not sub.try_add_object_to_edit(pre):
            raise RuntimeError("préréglage non ouvrable : " + nom)
        try:
            co = list(sub.get_face_model_coefficients(pre))
        finally:
            sub.remove_object_to_edit(pre)
        somme = somme or [0.0] * len(co)
        somme = [s + v * w / total for s, v in zip(somme, co)]
    sub.set_face_model_coefficients(c, somme)
    sub.commit_face_state(c)
    log("visage :", VISAGE)


def corps(sub, c):
    cons = list(sub.get_body_constraints(c, False))
    par_nom = {str(k.name): k for k in cons}
    log("corps (avant) :", {n: round(k.target_measurement, 1) for n, k in par_nom.items()})
    for n, v in (("Masculine/Feminine", 0.12), ("Fat", 0.36), ("Muscularity", 0.55)):
        k = par_nom.get(n)
        if k is not None:
            k.is_active = True
            k.target_measurement = k.min_measurement + (k.max_measurement - k.min_measurement) * v
    h = par_nom.get("Height")
    if h is not None:
        h.is_active = True
        h.target_measurement = max(h.min_measurement, min(h.max_measurement, TAILLE))
    sub.set_body_constraints(c, cons)
    sub.commit_body_state(c)
    w = getattr(unreal, "MetaHumanGeneratorSubsystemWrapper", None)
    if w is not None:
        try:
            w.reset_neck_to_body(c)
        except Exception as e:
            log("cou non recalé :", str(e)[:120])
    log("corps (après) :", {str(k.name): round(k.target_measurement, 1) for k in sub.get_body_constraints(c, False)})


def modele():
    if EAL.does_asset_exist(PERSO) and ENV.get("VC_REMY_REFAIRE") != "1":
        sub_, c_ = ouvre()
        riggé = sub_.can_build_meta_human(c_)
        sub_.remove_object_to_edit(c_)
        if riggé:
            raise RuntimeError("MHC_Remy est riggé : « modele » remélangerait le visage (VC_REMY_REFAIRE=1 pour le vouloir)")
    sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
    c = unreal.load_asset(PERSO) if EAL.does_asset_exist(PERSO) else EAL.duplicate_asset(BASE, PERSO)
    if not sub.try_add_object_to_edit(c):
        raise RuntimeError("ouverture de MHC_Remy impossible")
    try:
        melange(sub, c)
        corps(sub, c)
        g = unreal.MetaHumanGeometryExportParams()
        g.project_path, g.head_skeletal_mesh, g.body_skeletal_mesh, g.full_body_skeletal_mesh = MODELE, True, True, False
        unreal.MetaHumanCharacterExportBlueprintLibrary.export_geometry(c, g)
        m = unreal.MetaHumanMaterialsExportParams()
        m.project_path = MODELE
        unreal.MetaHumanCharacterExportBlueprintLibrary.export_materials(c, m)
    finally:
        sub.remove_object_to_edit(c)
    EAL.save_loaded_asset(c)
    EAL.save_directory("/Game/Remy", True, True)
    inventaire = {}
    for a in AR.get_assets_by_path(MODELE, recursive=True):
        k, o = str(a.asset_class_path.asset_name), a.get_asset()
        inventaire[str(a.package_name)] = k
        if k == "SkeletalMesh":
            ecrit(o, SORTIE / f"{a.asset_name}.fbx")
        if k == "Texture2D" and "Body_" in str(a.asset_name) or k == "Texture2D" and "Chest_" in str(a.asset_name) or k == "Texture2D" and "T_Face_Basecolor" == str(a.asset_name):
            ecrit(o, SORTIE / f"{a.asset_name}.png")
    SORTIE.mkdir(parents=True, exist_ok=True)
    (SORTIE / "inventaire.json").write_text(json.dumps(inventaire, indent=1), encoding="utf-8")
    log("modèle écrit :", len(inventaire), "assets")


# ------------------------------------------------------------------ rig du visage (service en ligne) et assemblage

def ouvre():
    sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
    c = unreal.load_asset(PERSO)
    if not sub.try_add_object_to_edit(c):
        raise RuntimeError("personnage déjà ouvert en édition : " + PERSO)
    return sub, c


def rig():
    """Envoie le visage au service MetaHuman d'Epic (accord de l'utilisateur du 24/12) : rig seul, pas de textures. Jeton Epic déjà conservé ;
    si une page de connexion ou des conditions apparaissent, c'est à l'utilisateur d'agir."""
    sub, c = ouvre()
    try:
        if sub.can_build_meta_human(c):
            log("visage déjà riggé")
            return
        r = unreal.MetaHumanCharacterAutoRiggingRequestParams()
        r.blocking, r.report_progress = False, True
        r.rig_type = unreal.MetaHumanRigType.JOINTS_AND_BLEND_SHAPES
        sub.request_auto_rigging(c, r)
        t0 = time.time()
        while not sub.can_build_meta_human(c):
            if time.time() - t0 > 600:
                raise TimeoutError("rig non reçu (connexion Epic ? voir le journal)")
            yield
        EAL.save_loaded_asset(c, False)
        log("visage riggé")
    finally:
        if sub.is_object_added_for_editing(c):
            sub.remove_object_to_edit(c)


def assembler():
    """Assemblage de MHC_Remy dans ASSEMBLE : remy_import.py n'en prend que la tête (DNA) et ABP_Face."""
    os.environ["VC_HEROS_NOM"] = "Remy"
    sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
    import heros
    heros.CIBLE_BUILD = ASSEMBLE
    sub, c = ouvre()
    try:
        heros.construit(sub, c)
        t0, vu, t1 = time.time(), None, 0.0
        while time.time() - t0 < 1500:                      # l'assemblage peut finir en différé
            n = len(AR.get_assets_by_path(ASSEMBLE, recursive=True))
            if n != vu:
                vu, t1 = n, time.time()
            elif n and time.time() - t1 > 40:
                break
            yield
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        log("assemblé :", vu, "assets dans", ASSEMBLE)
    finally:
        if sub.is_object_added_for_editing(c):
            sub.remove_object_to_edit(c)


def etapes():
    AR.search_all_assets(True)
    if "modele" in ETAPES:
        modele()
    if "rig" in ETAPES:
        yield from rig()
    if "assembler" in ETAPES:
        yield from assembler()
    if "importer" in ETAPES:
        sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
        import remy_import
        remy_import.importer()


def main():
    etat = {"h": None, "n": 0}
    flux = etapes()

    def tick(dt):
        etat["n"] += 1
        if etat["n"] < 30:
            return
        try:
            next(flux)
            return
        except StopIteration:
            log("terminé")
        except Exception:
            log("ERREUR", traceback.format_exc().replace("\n", " | "))
        unreal.unregister_slate_post_tick_callback(etat["h"])
        unreal.SystemLibrary.execute_console_command(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), "QUIT_EDITOR")

    etat["h"] = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
