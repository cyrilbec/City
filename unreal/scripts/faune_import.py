"""Importe dans Unreal les bêtes de tools/faune (out/faune/<id>/*.glb) sous /Game/Faune. ÉCRIT MAIS JAMAIS EXÉCUTÉ : à essayer d'abord sur
une seule bête (VC_FAUNE=poule), en vérifiant l'échelle, les axes, les clips et les textures avant de continuer.

    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript -script=E:/Cities/CityGame/unreal/scripts/faune_import.py
        -unattended -nosplash -stdout
    python unreal/scripts/faune_import.py --liste          # sans Unreal : ce qui serait importé

Variables : VC_FAUNE=id[,id] (défaut : toutes les bêtes du référentiel), VC_FORCE=1 (réimporter).
Distinct de animaux.py (chiens, chats, pigeons et mouettes du Vieux Carré, greffon VCAnimaux), qui n'est pas touché et n'est pas dans la même arborescence.
Ne fait PAS : placement dans le niveau, comportement, collisions fines (voir data/faune/referentiel.json, à faire lire par un greffon).
"""
import json
import os
import sys
from pathlib import Path

try:
    import unreal
    if not hasattr(unreal, "Paths"):
        raise ImportError
    RACINE = Path(unreal.Paths.project_dir()).parent.parent
except ImportError:
    unreal = None
    RACINE = Path(__file__).resolve().parents[2]

REF = RACINE / "data" / "faune" / "referentiel.json"
SRC = RACINE / "out" / "faune"
BASE = "/Game/Faune"
FORCE = os.environ.get("VC_FORCE") == "1"


def log(*a):
    print("[faune]", *a, flush=True)
    if unreal:
        unreal.log_warning("[faune] " + " ".join(str(x) for x in a))


def fichiers(ident):
    d = SRC / ident
    return dict(maillage=d / f"SK_{ident}.glb", lods=[d / f"SK_{ident}_LOD{k}.glb" for k in (1, 2)], textures=sorted((d / "textures").glob("*.png")))


def importe(fichier, dossier):
    t = unreal.AssetImportTask()
    for k, v in dict(filename=str(fichier), destination_path=dossier, automated=True, replace_existing=True, save=True).items():
        t.set_editor_property(k, v)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return [str(p) for p in t.get_editor_property("imported_object_paths")]


def une_bete(ident, a):
    EAL = unreal.EditorAssetLibrary
    dossier = f"{BASE}/{ident}"
    f = fichiers(ident)
    if EAL.does_directory_exist(dossier) and EAL.list_assets(dossier) and not FORCE:
        log(ident, "déjà importé (VC_FORCE=1 pour refaire)")
        return
    objets = [unreal.load_asset(p) for p in importe(f["maillage"], dossier)]            # Interchange : maillage, squelette, matériau, textures, clips
    maillage = next((o for o in objets if isinstance(o, unreal.SkeletalMesh)), None)
    if maillage is None:
        for p in EAL.list_assets(dossier, recursive=True):
            o = unreal.load_asset(p)
            if isinstance(o, unreal.SkeletalMesh):
                maillage = o
    if maillage is None:
        raise RuntimeError(f"{ident} : pas de maillage squelettique après l'import")
    boite = maillage.get_bounds().box_extent
    attendu = [100 * v for v in a["modele"]["dimensions_m"]]
    log(ident, "dimensions (cm)", [round(2 * boite.x), round(2 * boite.y), round(2 * boite.z)], "attendu environ", [round(v) for v in attendu])
    # niveaux de détail
    sme = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    for k, p in enumerate(f["lods"], 1):
        ok = False
        try:
            ok = sme.import_lod(maillage, k, str(p)) == k
        except Exception as x:
            log(ident, "LOD", k, "non importé :", str(x)[:120])
        if not ok:
            sme.regenerate_lod(maillage, 3, False, False)
            log(ident, "niveaux de détail recalculés par Unreal à la place de ceux des fichiers")
            break
    # variantes de robe : textures importées à côté
    for p in f["textures"]:
        if not EAL.does_asset_exist(f"{dossier}/{p.stem}"):
            importe(p, dossier)
    # événements datés des clips : marqueurs (noms = événements des sons) et copie en métadonnée
    bib = unreal.AnimationLibrary
    clips = {}
    for p in EAL.list_assets(dossier, recursive=True):
        o = unreal.load_asset(p)
        if isinstance(o, unreal.AnimSequence):
            for nom in a["animations"]:
                if o.get_name() == nom or o.get_name().endswith("_" + nom):
                    if len(nom) > len(clips.get(o.get_name(), "")):
                        clips[o.get_name()] = nom
    for nom_asset, nom in clips.items():
        seq = next(unreal.load_asset(p) for p in EAL.list_assets(dossier, recursive=True) if p.split(".")[-1] == nom_asset)
        c = a["animations"][nom]
        ev = c["evenements"]
        EAL.set_metadata_tag(seq, "faune_evenements", json.dumps(ev, ensure_ascii=False))
        EAL.set_metadata_tag(seq, "faune_vitesse_m_s", str(c["vitesse_m_s"]))
        if ev:
            bib.add_animation_notify_track(seq, "faune")
            for e in ev:
                bib.add_animation_sync_marker(seq, e["nom"], min(e["temps_s"], c["duree_s"] - .001), "faune")
        EAL.save_loaded_asset(seq)
    manquent = sorted(set(a["animations"]) - set(clips.values()))
    log(ident, len(clips), "clips reconnus sur", len(a["animations"]), ("manquent : " + " ".join(manquent)) if manquent else "")
    EAL.save_directory(dossier)


def main():
    ref = json.loads(REF.read_text(encoding="utf-8"))["animaux"]
    ids = [i for i in (os.environ.get("VC_FAUNE") or ",".join(ref)).split(",") if i]
    if unreal is None or "--liste" in sys.argv:
        for i in ids:
            f = fichiers(i)
            log(i, f["maillage"], "présent" if f["maillage"].exists() else "ABSENT", "-", len(f["textures"]), "textures,", len(ref[i]["animations"]), "clips ->", f"{BASE}/{i}")
        return
    for i in ids:
        une_bete(i, ref[i])


if __name__ == "__main__":
    main()
