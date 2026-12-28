"""Images et mesures d'une carte naturelle aux points de vue de sa zone. Python ordinaire : lance unreal/scripts/perf.py
(jeu hors écran, verrous pris et rendus par lui), avec la promeneuse cachée au sol, derrière la caméra.

    python unreal/scripts/nature_vues.py passe_1                       # toutes les vues, 1600x900, images dans out/zones/09/unreal/passe_1/
    python unreal/scripts/nature_vues.py passe_1 --vues arrivee,sol
    python unreal/scripts/nature_vues.py mesure_1 --mesure             # 3440x1440, images/s et GPU
Options : --zone 09, --carte /Game/Nature/L_Prairies, --cvar "r.X 1" (répétable), --preset.
"""
import argparse
import json
import math
import shutil
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
import perf  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nom")
    ap.add_argument("--zone", default="09")
    ap.add_argument("--vues")
    ap.add_argument("--carte")
    ap.add_argument("--mesure", action="store_true")
    ap.add_argument("--cvar", action="append", default=[])
    ap.add_argument("--preset", type=int, default=1)
    ap.add_argument("--variantes")
    a = ap.parse_args()
    d = RACINE / "out" / "zones" / a.zone
    carte = a.carte or "/Game/Nature/L_" + next((RACINE / "monde" / "zones").glob(a.zone + "_*")).name.split("_")[1].capitalize()
    vues = json.loads((d / "ue" / "pose" / "pose.json").read_text(encoding="utf-8"))["vues"]
    noms = a.vues.split(",") if a.vues else list(vues)
    for n in noms:
        v = vues[n]
        x, y, z = v["lieu_cm"]
        c, s = math.cos(math.radians(v["lacet"])), math.sin(math.radians(v["lacet"]))
        perf.LIEUX[n] = dict(lieu=(x - 350 * c, y - 350 * s, v["sol_cm"] + 130, v["lacet"]), camera=[x, y, z, v["lacet"], v["tangage"], v["champ"]],
                             tangage=v["tangage"], tour=0)
    perf.PERF = d / "unreal" / "perf"
    args = argparse.Namespace(variantes=a.variantes, lieu=[], lieux=",".join(noms), preset=a.preset, cvar=a.cvar, regle=[], fin=[], duree=10 if a.mesure else 1.5,
                              pose=8 if a.mesure else 10, capture=True, csv=False, trace=False, exe=False, carte=carte, fenetre=False,
                              res="3440x1440" if a.mesure else "1600x900", arg=["-VCSansMenu"], limite=900)
    perf.lance(a.nom, args)
    dossier = d / "unreal" / a.nom
    dossier.mkdir(parents=True, exist_ok=True)
    for f in (perf.PERF / a.nom).glob("*.png"):
        shutil.copy2(f, dossier / f.name)
    shutil.copy2(perf.PERF / a.nom / "mesures.json", dossier / "mesures.json")
    print("images :", dossier)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
