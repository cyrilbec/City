"""Pose une zone naturelle dans la grande carte L_Monde (Unreal). Python ordinaire.

    python tools/nature/poser.py 09 --a-blanc     # dit ce qui sera fait
    python tools/nature/poser.py 09               # sauvegarde, socle (blocs touchés), puis plantes et ouvrages de la zone

Avant : tools/nature/pour_unreal.py et l'import de la carte d'essai (unreal/scripts/nature.py : materiaux, maillages).
La fiche monde/zones/<nn>_*/nature/unreal.json (« monde ») dit ce que la zone remplace. Relançable : les anciens acteurs de la zone sont retirés.
La sauvegarde va dans C:/Sauvegardes/CityGame ; retour : python tools/import_monde.py --retour "<dossier>" --oui."""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import import_monde as I  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("zone")
    ap.add_argument("--a-blanc", action="store_true")
    ap.add_argument("--sans-sauvegarde", action="store_true", help="la dernière sauvegarde est encore l'état d'avant")
    ap.add_argument("--sans-socle", action="store_true", help="seulement les plantes et les ouvrages")
    ap.add_argument("--attente", type=float, default=30, help="minutes d'attente des verrous")
    o = ap.parse_args()
    num = f"{int(o.zone):02d}"
    fiche = next((I.RACINE / "monde/zones").glob(num + "_*/nature/unreal.json"))
    m, pose = I.lire(fiche).get("monde", {}), I.lire(I.RACINE / "out/zones" / num / "ue/pose/pose.json")
    if not m.get("actif") or not pose:
        raise SystemExit("zone %s : « monde » n'est pas actif dans sa fiche, ou pose.json absent" % num)
    E = pose["emprise_sol"]
    blocs = [i for i, b in I.lire(I.SOCLE / "manifeste.json")["blocs"].items()
             if b["boite"][2] > E[0] and b["boite"][0] < E[2] and b["boite"][3] > E[1] and b["boite"][1] < E[3]]
    print("zone", num, ": blocs du socle touchés :", ", ".join(blocs), "; modèles remplacés :", ", ".join(m["remplace"]), "; copies :", pose["copies"])
    if o.a_blanc:
        return
    with I.verrous(("verrou_ue", "verrou"), o.attente):
        if not o.sans_sauvegarde:
            cible = I.SAUVEGARDES / ("avant_nature_%s_%s" % (num, time.strftime("%Y%m%d_%H%M")))
            I.sauvegarder([I.CONTENU / "Monde/L_Monde.umap", I.CONTENU / "__ExternalActors__/Monde", I.CONTENU / "__ExternalObjects__/Monde",
                           I.DATA / "monde", I.SOCLE / "ue_etat.json"], cible, I.RACINE)
            print("sauvegarde :", cible, flush=True)
        if not o.sans_socle:
            I.unreal("socle_niveau", "socle.py", ["[socle] fini, 0 échecs"], VC_SOCLE="niveau,controles", VC_SOCLE_BLOCS=",".join(blocs))      # ces blocs seuls : d'autres, exportés depuis, n'ont pas encore leur maillage
            print("socle posé", flush=True)
        I.unreal("nature_" + num, "nature.py", ["[nature] étape finie : monde", "[nature] fini, 0 échecs"], VC_NATURE="monde", VC_NATURE_ZONE=num)
    print("zone posée")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
