"""Sons d'ambiance dans Unreal (chantier S1, docs/SONS.md) : étape « sons ».

    importe assets/sons/synthese/*.wav (tools/synthese_sons.py) en /Game/Sons et copie out/<ville>/sons.json en Data/sons.json.

Rien n'est posé ni modifié dans le niveau : le greffon VCSons crée les voix et leurs atténuations au lancement du jeu d'après Data/sons.json.
Rejouable : un WAV dont l'empreinte n'a pas changé n'est pas réimporté (VC_FORCE=1 : tout refaire).

    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript -script=E:/Cities/CityGame/unreal/scripts/sons.py -nullrhi -unattended -nosplash -stdout

Sans assets/sons/synthese (ou sans sons.json) : message, et le jeu reste simplement silencieux pour les sons manquants.
"""
import hashlib
import json
import os
import shutil
from pathlib import Path

import unreal

PROJET = Path(unreal.Paths.project_dir()).resolve()
RACINE = PROJET.parent.parent
EXPORT = Path(os.environ.get("VC_EXPORT") or RACINE / "out" / "vieux_carre" / "unreal")
WAV = RACINE / "assets" / "sons" / "synthese"
DEST = "/Game/Sons"
FORCE = os.environ.get("VC_FORCE") == "1"
EAL = unreal.EditorAssetLibrary


def log(*a):
    unreal.log("[sons] " + " ".join(str(x) for x in a))


def empreinte(f):
    return hashlib.sha1(f.read_bytes()).hexdigest()[:16]


def importe():
    fichiers = sorted(WAV.glob("*.wav"))
    if not fichiers:
        log("aucun WAV dans", WAV, ": lancer d'abord python tools/synthese_sons.py")
        return 0, 0
    a_faire = []
    for f in fichiers:
        dest = f"{DEST}/{f.stem}"
        marque = empreinte(f)
        if not FORCE and EAL.does_asset_exist(dest) and EAL.get_metadata_tag(unreal.load_asset(dest), "VC_wav") == marque:
            continue
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", str(f))
        t.set_editor_property("destination_path", DEST)
        t.set_editor_property("destination_name", f.stem)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("automated", True)
        t.set_editor_property("save", False)
        a_faire.append((f, t, marque))
    if a_faire:
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t for _, t, _ in a_faire])
    index = json.loads((WAV / "index.json").read_text(encoding="utf-8")) if (WAV / "index.json").exists() else {}
    boucles = set()
    cat = json.loads((PROJET / "Data" / "sons.json").read_text(encoding="utf-8")).get("catalogue", {}) if (PROJET / "Data" / "sons.json").exists() else {}
    for son, c in cat.items():
        if c.get("boucle"):
            boucles.update(Path(x).stem for x in list(index.get(son, ())) + list(c.get("fichiers", ())))
    echecs = 0
    for f, _, marque in a_faire:
        a = unreal.load_asset(f"{DEST}/{f.stem}")
        if not a:
            echecs += 1
            log("échec d'import :", f.name)
            continue
        a.set_editor_property("looping", f.stem in boucles)
        # mémoire : les sons longs (fonds, musiques) sont lus au fil de l'eau, les brefs gardent leur début prêt à partir
        try:
            long = a.get_editor_property("duration") > 8
            a.set_editor_property("loading_behavior", unreal.SoundWaveLoadingBehavior.LOAD_ON_DEMAND if long else unreal.SoundWaveLoadingBehavior.PRIME_ON_LOAD)
        except Exception as e:                                # réglage de confort : l'import reste bon sans lui
            log("chargement par défaut pour", f.stem, ":", e)
        EAL.set_metadata_tag(a, "VC_wav", marque)
        EAL.save_loaded_asset(a, False)
    log(len(a_faire) - echecs, "sons importés,", len(fichiers) - len(a_faire), "inchangés,", echecs, "échecs")
    return len(a_faire) - echecs, echecs


def main():
    src = EXPORT.parent / "sons.json"
    if src.exists():
        (PROJET / "Data").mkdir(exist_ok=True)
        shutil.copyfile(src, PROJET / "Data" / "sons.json")
        log("Data/sons.json copié depuis", src)
    else:
        log("pas de", src, ": python generate.py presets/vieux_carre.json --sons")
    _, echecs = importe()
    if echecs:
        raise RuntimeError(f"{echecs} sons non importés")
    log("étape sons terminée")


if __name__ == "__main__":
    main()
