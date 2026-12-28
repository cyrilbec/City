"""Importe dans Unreal les bêtes de tools/faune (out/faune/<id>/*.glb) sous /Game/Faune (essayé le 26/12/2026 sur la poule d'abord, VC_FAUNE=poule).
Résultat : /Game/Faune/<id>/SK_<id>/SkeletalMeshes/SK_<id> (et un clip SK_<id><clip> par piste), Materials/MI_<id>, Textures ; robes MI_<id>_<robe> à la racine.

    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript -script=E:/Cities/CityGame/unreal/scripts/faune_import.py
        -unattended -nosplash -stdout
    python unreal/scripts/faune_import.py --liste          # sans Unreal : ce qui serait importé

Modèles repris de fichiers CC BY (tools/faune/adapte_modele.py) : pris dans out/faune/<id>/photo/ quand ce dossier et le fichier source
d'assets/ sont là, sinon la bête procédurale de out/faune/<id>/. Une bête déjà importée depuis l'autre origine est refaite.
Variables : VC_FAUNE=id[,id] (défaut : toutes les bêtes du référentiel ; « aucune » : les sons seuls), VC_FORCE=1 (réimporter),
VC_FAUNE_PROCEDURALE=1 (les bêtes procédurales même si les modèles sont là).
Distinct de animaux.py (chiens, chats, pigeons et mouettes du Vieux Carré, greffon VCAnimaux), qui n'est pas touché et n'est pas dans la même arborescence.
En jeu : VCFaune (greffon VCBayou) les place au village d'après « vie.faune » de la fiche du bayou ; rien n'est posé dans le niveau.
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
EXTERNES = RACINE / "data" / "faune" / "modeles_externes.json"
SRC = RACINE / "out" / "faune"
BASE = "/Game/Faune"
FORCE = os.environ.get("VC_FORCE") == "1"


def log(*a):
    print("[faune]", *a, flush=True)
    if unreal:
        unreal.log_warning("[faune] " + " ".join(str(x) for x in a))


def fichiers(ident):
    d, origine = SRC / ident, "procedurale"
    cfg = json.loads(EXTERNES.read_text(encoding="utf-8")).get(ident) if EXTERNES.exists() else None
    if (cfg and os.environ.get("VC_FAUNE_PROCEDURALE") != "1" and (RACINE / cfg["fichier"]).exists()
            and all((d / "photo" / n).exists() for n in (f"SK_{ident}.glb", f"SK_{ident}_LOD1.glb", f"SK_{ident}_LOD2.glb", "textures"))):
        d, origine = d / "photo", "photo"
    return dict(origine=origine, maillage=d / f"SK_{ident}.glb", lods=[d / f"SK_{ident}_LOD{k}.glb" for k in (1, 2)],
                textures=sorted((d / "textures").glob("*.png")))


def origine_importee(ident):
    """D'où vient la bête déjà dans le projet (étiquette posée à l'import ; les imports d'avant les modèles : procédurale)."""
    m = f"{BASE}/{ident}/SK_{ident}/SkeletalMeshes/SK_{ident}"
    if not unreal.EditorAssetLibrary.does_asset_exist(m):
        return None
    return str(unreal.EditorAssetLibrary.get_metadata_tag(unreal.load_asset(m), "faune_origine")) or "procedurale"


def importe(fichier, dossier):
    t = unreal.AssetImportTask()
    for k, v in dict(filename=str(fichier), destination_path=dossier, automated=True, replace_existing=True, save=True).items():
        t.set_editor_property(k, v)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return [str(p) for p in t.get_editor_property("imported_object_paths")]


def deux_faces(ident, maillage):
    """Matériaux à deux faces, comme dans Blender : les plumes sont des lames et la crête une bande, visibles des deux côtés."""
    EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
    for s in maillage.get_editor_property("materials"):
        mi = s.get_editor_property("material_interface")
        if not isinstance(mi, unreal.MaterialInstanceConstant):
            log(ident, "matériau non réglable :", mi and mi.get_name())
            continue
        o = mi.get_editor_property("base_property_overrides")
        avant = (o.get_editor_property("override_two_sided"), o.get_editor_property("two_sided"))
        o.set_editor_property("override_two_sided", True)
        o.set_editor_property("two_sided", True)
        mi.set_editor_property("base_property_overrides", o)
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
        log(ident, mi.get_name(), "deux faces (avant :", avant, ")")


def reimporte(fichier, chemin):
    """Réimporte une texture par-dessus celle du GLB en gardant ses réglages (sRGB, compression, vert des normales retourné)."""
    noms = ("srgb", "compression_settings", "flip_green_channel", "lod_group")
    reglages = {k: unreal.load_asset(chemin).get_editor_property(k) for k in noms}
    importe(fichier, chemin.rsplit("/", 1)[0])
    t = unreal.load_asset(chemin)
    for k, v in reglages.items():
        t.set_editor_property(k, v)
    unreal.EditorAssetLibrary.save_loaded_asset(t)
    log("texture refaite", t.get_name(), {k: str(v) for k, v in reglages.items()})


def robes(ident, dossier, textures, maillage):
    """Robes : la texture de chaque variante à côté (les textures de base sont déjà dans SK_<id>/Textures), et une instance MI_<id>_<robe>."""
    EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
    base = next((s.get_editor_property("material_interface") for s in maillage.get_editor_property("materials")
                 if s.get_editor_property("material_interface") and s.get_editor_property("material_interface").get_name() == f"MI_{ident}"), None)
    for p in textures:
        if EAL.does_asset_exist(f"{dossier}/SK_{ident}/Textures/{p.stem}"):
            if EAL.does_asset_exist(f"{dossier}/{p.stem}"):          # doublon d'un ancien import
                EAL.delete_asset(f"{dossier}/{p.stem}")
            if FORCE:                       # le réimport du GLB ne remplace pas ses textures (normales et ORM comprises : les UV changent)
                reimporte(p, f"{dossier}/SK_{ident}/Textures/{p.stem}")
            continue
        if not EAL.does_asset_exist(f"{dossier}/{p.stem}") or FORCE:
            importe(p, dossier)
        debut = f"T_{ident}_couleur_"
        if not (p.stem.startswith(debut) and base):
            continue
        nom = f"MI_{ident}_{p.stem[len(debut):]}"
        if not EAL.does_asset_exist(f"{dossier}/{nom}"):
            EAL.duplicate_asset(base.get_path_name().split(".")[0], f"{dossier}/{nom}")
        mi = unreal.load_asset(f"{dossier}/{nom}")
        mi.set_editor_property("base_property_overrides", base.get_editor_property("base_property_overrides"))
        MEL.set_material_instance_texture_parameter_value(mi, "BaseColorTexture", unreal.load_asset(f"{dossier}/{p.stem}"))
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
        log(ident, "robe", nom)


def une_bete(ident, a):
    EAL = unreal.EditorAssetLibrary
    dossier = f"{BASE}/{ident}"
    f = fichiers(ident)
    avant = origine_importee(ident)
    if avant == f["origine"] and not FORCE:
        log(ident, "déjà importé, modèle", avant, "(VC_FORCE=1 pour refaire)")
        return
    if EAL.does_directory_exist(dossier):          # un réimport par-dessus garde d'anciennes textures et réglages
        log(ident, "ancien import retiré (", avant, ") ->", f["origine"], "suppression :", EAL.delete_directory(dossier))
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
    EAL.set_metadata_tag(maillage, "faune_origine", f["origine"])
    mats = [s.get_editor_property("material_interface") for s in maillage.get_editor_property("materials")]
    log(ident, "origine", f["origine"], "- matériaux", [m and m.get_name() for m in mats], "- niveaux de détail", sme.get_lod_count(maillage),
        "sommets", [sme.get_num_verts(maillage, k) for k in range(sme.get_lod_count(maillage))])
    deux_faces(ident, maillage)            # avant les robes, qui copient le matériau de base
    robes(ident, dossier, f["textures"], maillage)
    # événements datés des clips : marqueurs (noms = événements des sons) et copie en métadonnée
    bib = unreal.AnimationLibrary
    clips, prefixe = {}, f"SK_{ident}"                   # Interchange nomme un clip SK_<id><clip>, sans tiret bas
    for p in EAL.list_assets(dossier, recursive=True):
        nom_asset = p.split(".")[-1]
        reste = nom_asset[len(prefixe):].lstrip("_") if nom_asset.startswith(prefixe) else nom_asset
        if reste in a["animations"] and isinstance(unreal.load_asset(p), unreal.AnimSequence):
            clips[nom_asset] = reste
    for nom_asset, nom in clips.items():
        seq = next(unreal.load_asset(p) for p in EAL.list_assets(dossier, recursive=True) if p.split(".")[-1] == nom_asset)
        c = a["animations"][nom]
        ev = c["evenements"]
        EAL.set_metadata_tag(seq, "faune_evenements", json.dumps(ev, ensure_ascii=False))
        EAL.set_metadata_tag(seq, "faune_vitesse_m_s", str(c["vitesse_m_s"]))
        if "faune" in [str(x) for x in bib.get_animation_notify_track_names(seq)]:          # réimport : pas de marqueurs en double
            bib.remove_animation_notify_track(seq, "faune")
        if ev:
            bib.add_animation_notify_track(seq, "faune")
            for e in ev:
                bib.add_animation_sync_marker(seq, e["nom"], min(e["temps_s"], c["duree_s"] - .001), "faune")
        EAL.save_loaded_asset(seq)
    manquent = sorted(set(a["animations"]) - set(clips.values()))
    log(ident, len(clips), "clips reconnus sur", len(a["animations"]), ("manquent : " + " ".join(manquent)) if manquent else "")
    EAL.save_directory(dossier)


def sons():
    """Les prises déjà générées (assets/sons/faune/*.wav, tools/faune/sons_ia.py) sous /Game/Faune/Sons ; rien n'est refait sans VC_FORCE=1."""
    wavs = sorted((RACINE / "assets" / "sons" / "faune").glob("*.wav"))
    neufs = [f for f in wavs if FORCE or not unreal.EditorAssetLibrary.does_asset_exist(f"{BASE}/Sons/{f.stem}")]
    for f in neufs:
        importe(f, f"{BASE}/Sons")
    log("sons :", len(neufs), "importés,", len(wavs), "disponibles")


def donnees():
    """Copie du référentiel et du catalogue des sons à côté des données du bayou : le jeu lit ceux de data/faune, ceux-ci pour un jeu empaqueté."""
    d = Path(unreal.Paths.project_dir()) / "Data" / "bayou" / "faune"
    d.mkdir(parents=True, exist_ok=True)
    for nom in ("referentiel.json", "sons.json"):
        (d / nom).write_bytes((RACINE / "data" / "faune" / nom).read_bytes())


def main():
    ref = json.loads(REF.read_text(encoding="utf-8"))["animaux"]
    ids = [i for i in (os.environ.get("VC_FAUNE") or ",".join(ref)).split(",") if i and i != "aucune"]
    if unreal is None or "--liste" in sys.argv:
        for i in ids:
            f = fichiers(i)
            log(i, f["origine"], f["maillage"], "présent" if f["maillage"].exists() else "ABSENT", "-", len(f["textures"]), "textures,", len(ref[i]["animations"]), "clips ->", f"{BASE}/{i}")
        return
    for i in ids:
        une_bete(i, ref[i])
    sons()
    donnees()


if __name__ == "__main__":
    main()
