"""Fabrique les armes et leurs variantes en série, puis les référentiels. Reprend là où il s'est arrêté.

    python tools/armes_generer.py [--variantes 60] [--ouvriers 3] [--seules revolver,canif] [--referentiel]

`--variantes N` : environ N variantes différentes par arme à feu (moins pour les lames, les outils et les pièces lourdes, qui ont moins de
caractères à faire varier). `--referentiel` : ne refait que les fichiers JSON à partir de ce qui est déjà fabriqué.

Sorties : out/armes/*.glb et vignettes/, out/armes/referentiel_variantes.json, out/armes/catalogue.csv, data/armes/sons.json."""
import argparse
import csv
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "blender"))
import armes_fiches as fiches  # noqa: E402
import armes_variantes as variantes  # noqa: E402
import armes_plus_donnees as plus  # noqa: E402  (seconde série : complète fiches, sons et variantes)

BLENDER = os.environ.get("BLENDER", "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe")
SORTIE = ROOT / "out" / "armes"
PART = {"arme_de_poing": 1.3, "arme_d_epaule": 1.0, "arme_blanche": .65, "arme_contondante": .5, "explosif": .25, "arme_de_position": .3, "arme_d_hast": .45, "arme_de_trait": .4}


def graines(nom, voulu):
    """Les premières graines qui donnent des armes visiblement différentes."""
    cat = fiches.FICHES[nom]["cat"]
    voulu = round(voulu * PART[cat])
    vues, choisies = set(), []
    for g in range(1, voulu * 30 + 1):
        t = variantes.traits(nom, cat, g)
        signature = (t.get("finition"), t.get("bois"), t.get("plaquettes"), t.get("manche"), t.get("garnitures"), t.get("peinture"), t.get("scie"),
                     tuple(sorted(t.get("accessoires", []))), round(t.get("avant", (0, 1))[1], 1), variantes.usure_mot(t["usure"])[0])
        if signature not in vues:
            vues.add(signature)
            choisies.append(g)
        if len(choisies) >= voulu:
            break
    return choisies


def fabriquer(nom, liste):
    faire = [g for g in liste if not (SORTIE / "fiches" / f"{nom}_g{g}.json").exists()]
    if not faire:
        return nom, 0, ""
    journal = SORTIE / "journaux" / f"{nom}.log"
    journal.parent.mkdir(parents=True, exist_ok=True)
    script = "armes_plus.py" if nom in plus.ARMES else "armes.py"
    with open(journal, "w", encoding="utf-8") as sortie:
        r = subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(ROOT / "blender" / script), "--",
                            "--out", "out/armes", "--seules", nom, "--graines", ",".join(map(str, faire)), "--sans-referentiel"],
                           cwd=ROOT, stdout=sortie, stderr=subprocess.STDOUT)
    return nom, len(faire), "" if r.returncode == 0 else f"ÉCHEC, voir {journal}"


def referentiels():
    base = json.loads((ROOT / "data" / "armes" / "referentiel.json").read_text(encoding="utf-8"))
    armes = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted((SORTIE / "fiches").glob("*.json"))}
    armes = {k: v for k, v in armes.items() if (ROOT / v["fichiers"]["glb"]).exists()}
    entete = {k: base[k] for k in ("version", "epoque", "genere_par", "regles", "reperes", "categories")}
    entete["heritage"] = ("chaque variante reprend le squelette (noms, parents), les animations, les événements et la tenue de `variante_de` dans "
                          "data/armes/referentiel.json ; ne sont répétés ici que ce qui change")
    (SORTIE / "referentiel_variantes.json").write_text(json.dumps({**entete, "nombre": len(armes), "armes": armes}, ensure_ascii=False, separators=(",", ":")),
                                                       encoding="utf-8", newline="\n")
    sons = {}
    for fiche in list(base["armes"].values()) + list(armes.values()):
        for role, s in fiche["sons"].items():
            x = sons.setdefault(s["id"], {**{k: v for k, v in s.items() if k != "id"}, "armes": 0})
            x["armes"] += 1
    (ROOT / "data" / "armes" / "sons.json").write_text(json.dumps({"modele": "MOSS-SoundEffect v2.0 (tools/armes_sons_ia.py)", "nombre": len(sons),
                                                                   "sons": dict(sorted(sons.items()))}, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    with open(SORTIE / "catalogue.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["id", "arme", "graine", "categorie", "apparence", "usure", "degats", "portee_m", "prix_$1926", "fiabilite", "glb", "vignette"])
        for k, a in list(base["armes"].items()) + list(armes.items()):
            j = a["jeu"]
            w.writerow([k, a["nom"]["fr"], a.get("graine", 0), a["categorie"], a.get("apparence", {}).get("fr", "modèle de base"), a.get("traits", {}).get("usure", .45),
                        j["degats_0_100"], j["portee_utile_m"], j["prix_dollars_1926"], j.get("fiabilite_0_100", 89), a["fichiers"]["glb"], a["fichiers"]["vignette"]])
    print(f"référentiels : {len(base['armes'])} modèles, {len(armes)} variantes, {len(sons)} sons à générer")
    import armes_gestes  # noqa: E402  (le référentiel vient d'être relu ou réécrit : y remettre la section « gestes »)
    armes_gestes.ecrire()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variantes", type=int, default=60)
    ap.add_argument("--ouvriers", type=int, default=3)
    ap.add_argument("--seules", default="")
    ap.add_argument("--referentiel", action="store_true")
    o = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if not o.referentiel:
        noms = [n for n in o.seules.split(",") if n] or list(fiches.FICHES)
        plan = {n: graines(n, o.variantes) for n in noms}
        print(sum(map(len, plan.values())), "variantes prévues", flush=True)
        t0, faits = time.time(), 0
        with ThreadPoolExecutor(o.ouvriers) as pool:
            for tache in as_completed([pool.submit(fabriquer, n, l) for n, l in plan.items()]):
                nom, n, erreur = tache.result()
                faits += n
                print(f"{nom} : {n} fabriquées ({faits} en {(time.time() - t0) / 60:.0f} min) {erreur}", flush=True)
    referentiels()


if __name__ == "__main__":
    main()
