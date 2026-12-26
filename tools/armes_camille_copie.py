"""Copie dans le projet isolé du pilote ce qu'il faut pour animer Camille (lecture seule du jeu), en suivant les références /Game des fichiers.

    python tools/armes_camille_copie.py [--blanc]"""
import json
import re
import shutil
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
JEU = RACINE / "unreal" / "VieuxCarre"
ISOLE = RACINE / "out" / "pilote_carabine" / "Export"
DEPART = ["/Game/Camille/RTG_Manny_Camille", "/Game/Camille/IK_Camille", "/Game/Camille/IK_Manny",
          "/Game/MetaHumans/MHC_Camille/BP_MHC_Camille", "/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin"]
# personnage source (150 Mo, inutile à l'exécution), graphe d'animation du jeu (il tirerait le promeneur et la ville) et la ville elle-même
EXCLUS = ("/Game/Camille/MHC_", "/Game/Camille/ABP_", "/Game/Ville", "/Game/Promeneur", "/Game/Histoires", "/Game/Leontine")
REF = re.compile(rb"/Game/[A-Za-z0-9_\-/]+")


def fichier(paquet):
    base = JEU / "Content" / paquet[len("/Game/"):]
    return next((f for f in (base.with_name(base.name + ".uasset"), base.with_name(base.name + ".umap")) if f.is_file()), None)


def main():
    a_voir, vus, fichiers = list(DEPART), set(), []
    while a_voir:
        p = a_voir.pop()
        if p in vus or p.startswith(EXCLUS):
            continue
        vus.add(p)
        f = fichier(p)
        if not f:
            continue
        fichiers.append(f)
        a_voir += [m.decode() for m in set(REF.findall(f.read_bytes()))]
    total = sum(f.stat().st_size for f in fichiers)
    print(len(fichiers), "fichiers,", round(total / 1e6), "Mo")
    if "--blanc" in sys.argv:
        return
    for f in fichiers:
        for x in [f, *(f.with_suffix(s) for s in (".ubulk", ".uexp", ".uptnl"))]:
            if x.is_file():
                cible = ISOLE / x.relative_to(JEU)
                if not cible.exists() or cible.stat().st_size != x.stat().st_size:
                    cible.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(x, cible)
    plugins = [p["Name"] for p in json.loads((JEU / "VieuxCarre.uproject").read_text(encoding="utf-8"))["Plugins"]
               if not p["Name"].startswith(("Streamline", "DLSS"))]
    (ISOLE / "Export.uproject").write_text(json.dumps(
        {"FileVersion": 3, "EngineAssociation": "5.9", "Plugins": [{"Name": n, "Enabled": True} for n in plugins]}, indent=1), encoding="utf-8")
    print("copié dans", ISOLE)


if __name__ == "__main__":
    main()
