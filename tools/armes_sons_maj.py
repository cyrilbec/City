"""Reporte les textes de blender/armes_sons.py dans les fiches déjà fabriquées, sans Blender, puis refait les référentiels.

    python tools/armes_sons_maj.py [--essai]

À lancer après avoir corrigé une description. Refuse d'écrire si la liste des sons d'une arme gagne ou perd un rôle : dans ce cas,
refabriquer (tools/armes_generer.py). `--essai` compte les changements sans rien écrire."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "blender"))
sys.path.insert(0, str(ROOT / "tools"))
import armes_generer  # noqa: E402  (complète au passage les fiches, les sons et les variantes de la seconde série)
import armes_sons  # noqa: E402
import armes_variantes as variantes  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    base_f = ROOT / "data" / "armes" / "referentiel.json"
    base = json.loads(base_f.read_text(encoding="utf-8"))
    cites = {k: {e["son"] for a in v["animations"].values() for e in a["evenements"] if e["son"]} for k, v in base["armes"].items()}
    refus = []

    def maj(fiche, nom, traits):
        neuf = armes_sons.sons_arme(nom, fiche["categorie"], traits, cites[nom])
        if neuf == fiche["sons"]:
            return False
        if set(neuf) != set(fiche["sons"]):
            refus.append((fiche["id"], sorted(set(neuf) ^ set(fiche["sons"]))))
        fiche["sons"] = neuf
        return True

    modeles = sum([maj(v, k, variantes.traits(k, v["categorie"], 0)) for k, v in base["armes"].items()])
    fiches = []
    for f in sorted((ROOT / "out" / "armes" / "fiches").glob("*.json")):
        v = json.loads(f.read_text(encoding="utf-8"))
        if maj(v, v["variante_de"], v["traits"]):
            fiches.append((f, v))
    print(f"modifiés : {modeles} modèles, {len(fiches)} variantes")
    if refus:
        sys.exit(f"rôles différents, rien d'écrit : {len(refus)} fiches, ex. {refus[:3]}")
    if "--essai" in sys.argv:
        return
    base_f.write_text(json.dumps(base, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    for f, v in fiches:
        f.write_text(json.dumps(v, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    armes_generer.referentiels()


if __name__ == "__main__":
    main()
