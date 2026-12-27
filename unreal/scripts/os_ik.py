"""Os d'IK d'Unreal (`ik_hand_root` > `ik_hand_gun` > `ik_hand_l`, `ik_hand_r` ; `ik_foot_root` > `ik_foot_l`, `ik_foot_r`) pour les
personnages qui ne les ont pas (MetaHumans, passants Rocketbox). L'arme s'attache à `ik_hand_gun`, l'IK de la main gauche vise `ik_hand_l`.

De vrais os, sans poids de peau : le maillage ne change pas d'aspect. Rejouable (un personnage qui les a est laissé tel quel) : à relancer
après une reconstruction MetaHuman, qui recrée le corps sans eux.

    UnrealEditor-Cmd.exe <projet> -run=pythonscript -script=E:/Cities/CityGame/unreal/scripts/os_ik.py -nullrhi -unattended -nosplash
        -stdout -EnablePlugins=MeshModelingToolset

VC_OSIK : `inventaire` (défaut, ne modifie rien), `ajouter`. VC_OSIK_DOSSIERS : dossiers parcourus (défaut /Game).
`Content/` n'est pas versionné : avant `ajouter`, chaque fichier modifié est copié dans `Saved/avant_os_ik/`."""
import json
import os
import shutil
from pathlib import Path

import unreal

EAL = unreal.EditorAssetLibrary
AR = unreal.AssetRegistryHelpers.get_asset_registry()
ETAPES = (os.environ.get("VC_OSIK") or "inventaire").split(",")
DOSSIERS = (os.environ.get("VC_OSIK_DOSSIERS") or "/Game").split(",")
PROJET = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
# mains et pieds selon la famille de squelette : (main droite, main gauche, pied droit, pied gauche)
FAMILLES = (("hand_r", "hand_l", "foot_r", "foot_l"),
            ("Bip01 R Hand", "Bip01 L Hand", "Bip01 R Foot", "Bip01 L Foot"),
            ("Bip01_R_Hand", "Bip01_L_Hand", "Bip01_R_Foot", "Bip01_L_Foot"),
            ("Bip01-R-Hand", "Bip01-L-Hand", "Bip01-R-Foot", "Bip01-L-Foot"))     # passants Rocketbox importés
NEUFS = ("ik_foot_root", "ik_foot_l", "ik_foot_r", "ik_hand_root", "ik_hand_gun", "ik_hand_l", "ik_hand_r")


def log(*a):
    unreal.log_warning("OSIK " + " ".join(str(x) for x in a))


def maillages():
    AR.search_all_assets(True)
    for d in DOSSIERS:
        for a in AR.get_assets_by_path(d, recursive=True):
            if str(a.asset_class_path.asset_name) == "SkeletalMesh":
                yield str(a.package_name)


def lecteur(chemin):
    m = unreal.load_asset(chemin)
    s = unreal.SkeletonModifier()
    if not s.set_skeletal_mesh(m):
        return m, None
    return m, s


def famille(noms):
    return next((f for f in FAMILLES if f[0] in noms and f[1] in noms), None)


def releve(m, s):
    """Ce qui ne doit pas changer quand on ajoute des os."""
    bib = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    lods = bib.get_lod_count(m)
    return {"os": len(s.get_all_bone_names()), "lods": lods, "sommets": [bib.get_num_verts(m, i) for i in range(lods)],
            "morphs": len(m.get_editor_property("morph_targets")), "materiaux": len(m.get_editor_property("materials")),
            "physique": str(m.get_editor_property("physics_asset").get_path_name() if m.get_editor_property("physics_asset") else None),
            "apres": str(m.get_editor_property("post_process_anim_blueprint").get_path_name()
                         if m.get_editor_property("post_process_anim_blueprint") else None),
            "donnees": sorted(d.get_class().get_name() for d in m.get_editor_property("asset_user_data") if d)}


def sauve_avant(chemin):
    source = PROJET / "Content" / (chemin[len("/Game/"):] + ".uasset")
    copie = PROJET / "Saved" / "avant_os_ik" / source.relative_to(PROJET / "Content")
    if source.exists() and not copie.exists():
        copie.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, copie)


def ajoute(chemin, m, s, fam):
    noms = [str(n) for n in s.get_all_bone_names()]
    racine = noms[0]
    main_d, main_g, pied_d, pied_g = fam
    g = lambda n: s.get_bone_transform(n, True)
    identite = unreal.Transform()
    local = lambda monde, parent: unreal.MathLibrary.make_relative_transform(monde, parent)
    plan = [("ik_foot_root", racine, identite)]
    if pied_d in noms and pied_g in noms:
        plan += [("ik_foot_l", "ik_foot_root", local(g(pied_g), g(racine))), ("ik_foot_r", "ik_foot_root", local(g(pied_d), g(racine)))]
    plan += [("ik_hand_root", racine, identite), ("ik_hand_gun", "ik_hand_root", local(g(main_d), g(racine))),
             ("ik_hand_l", "ik_hand_gun", local(g(main_g), g(main_d))), ("ik_hand_r", "ik_hand_gun", identite)]
    avant = releve(m, s)
    squelette = m.get_editor_property("skeleton")
    for f in (chemin, squelette.get_path_name().split(".")[0]):
        sauve_avant(f)
    for nom, parent, t in plan:
        if nom not in noms and not s.add_bone(nom, parent, t):
            raise RuntimeError(f"{chemin} : os {nom} refusé")
    if not s.commit_skeleton_to_skeletal_mesh():
        raise RuntimeError(f"{chemin} : écriture des os refusée")
    EAL.save_loaded_asset(m, False)
    EAL.save_loaded_asset(m.get_editor_property("skeleton"), False)
    _, s2 = lecteur(chemin)
    apres = releve(m, s2)
    ecarts = {k: (avant[k], apres[k]) for k in avant if k != "os" and avant[k] != apres[k]}
    log("ajouté", chemin, "os", avant["os"], "->", apres["os"], "ÉCARTS" if ecarts else "rien d'autre n'a changé", ecarts or "")
    return {"os_avant": avant["os"], "os_apres": apres["os"], "ecarts": ecarts}


def main():
    bilan = {}
    for chemin in sorted(maillages()):
        try:
            m, s = lecteur(chemin)
            if s is None:
                log("illisible", chemin)
                continue
            noms = [str(n) for n in s.get_all_bone_names()]
            fam = famille(noms)
            if fam is None:
                continue                                        # animal, objet, visage, vêtement sans mains
            squelette = m.get_editor_property("skeleton").get_path_name().split(".")[0]
            manque = [n for n in NEUFS if n not in noms]
            log("personnage", chemin, "| squelette", squelette, "| manque", len(manque), "os" if manque else "")
            bilan[chemin] = {"squelette": squelette, "manque": manque}
            if "ajouter" in ETAPES and "ik_hand_gun" in manque:
                bilan[chemin].update(ajoute(chemin, m, s, fam))
        except Exception as e:                                   # un maillage en échec ne doit pas arrêter les autres
            log("ÉCHEC", chemin, str(e)[:200])
            bilan[chemin] = {"echec": str(e)[:300]}
    sortie = PROJET / "Saved" / "os_ik.json"
    sortie.write_text(json.dumps(bilan, indent=1, ensure_ascii=False), encoding="utf-8")
    log(len(bilan), "personnages ;", sum(1 for v in bilan.values() if v.get("manque")), "sans les os au départ ; bilan", sortie)


main()
