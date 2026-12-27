"""Liste à relire avant génération : tous les sons des armes et des objets.

    python tools/liste_sons.py

Écrit docs/SONS_A_GENERER.md (lecture) et docs/SONS_A_GENERER.csv (tableur : un son par ligne, avec le texte donné au modèle)."""
import collections
import csv
import json
import re
from pathlib import Path

from commun import donnees

ROOT = Path(__file__).resolve().parent.parent
CATEGORIES = {"arme_de_poing": "Armes de poing", "arme_d_epaule": "Armes d'épaule", "arme_blanche": "Armes blanches", "arme_contondante": "Armes contondantes",
              "arme_d_hast": "Armes d'hast et outils longs", "arme_de_trait": "Armes de trait", "explosif": "Explosifs", "arme_de_position": "Armes de position"}
VARIANTES = {"neuf": "neuf", "use": "usé", "rouille": "rouillé", "court": "canon court", "long": "canon long", "scie": "canon scié"}


def lire(chemin):
    return json.loads((ROOT / chemin).read_text(encoding="utf-8"))


def pris(dossier):
    """Identifiants qui ont déjà au moins une prise (assets/, absent du dépôt)."""
    return {re.sub(r"_(\d+|jeu)$", "", f.stem) for f in (ROOT / "assets" / "sons" / dossier).glob("*.wav")}


def racine(ident):
    m = re.match(r"(.*)_(%s)$" % "|".join(VARIANTES), ident)
    return (m.group(1), m.group(2)) if m else (ident, "")


def armes():
    sons = lire("data/armes/sons.json")["sons"]
    base = lire("data/armes/referentiel.json")["armes"]
    variantes = ROOT / "out" / "armes" / "referentiel_variantes.json"
    fiches = [(k, v) for k, v in base.items()]
    if variantes.exists():
        fiches += [(v["variante_de"], v) for v in json.loads(variantes.read_text(encoding="utf-8"))["armes"].values()]
    usage = collections.defaultdict(set)          # son -> {(arme, rôle)}
    for arme, fiche in fiches:
        for role, s in fiche["sons"].items():
            usage[s["id"]].add((arme, role))
    lignes = []
    for ident, s in sons.items():
        u = usage.get(ident, set())
        noms = sorted({a for a, _ in u})
        arme = noms[0] if len(noms) == 1 else ""
        r, v = racine(ident)
        lignes.append({"id": ident, "groupe": "arme", "categorie": CATEGORIES[base[arme]["categorie"]] if arme else "Communs à plusieurs armes",
                       "objet": base[arme]["nom"]["fr"] if arme else "commun", "role": sorted({x for _, x in u})[0] if u else "", "racine": r,
                       "variante": VARIANTES.get(v, ""), "duree_s": s["duree_s"], "boucle": "oui" if s["boucle"] else "",
                       "description_fr": s["description_fr"], "prompt": s["prompt"]})
    return lignes


def objets():
    lignes = []
    textes = lire("data/modeles/sons_objets.json")["sons"]
    noms = collections.defaultdict(list)
    for objet, o in lire("data/modeles/secteur_bayou.json")["objets"].items():
        for son in o.get("sons", {}):
            noms[son].append(objet.replace("secteur_", ""))
    for son, qui in noms.items():
        lignes.append({"id": son, "groupe": "objet", "categorie": "Objets du secteur d'essai", "objet": ", ".join(qui)})
    matieres = collections.defaultdict(list)
    for matiere, m in donnees.destruction()["matieres"].items():
        matieres[m["son"]].append(matiere)
    for son, qui in matieres.items():
        lignes.append({"id": son, "groupe": "objet", "categorie": "Casse des objets (par matière)", "objet": ", ".join(qui)})
    for x in lignes:
        s = textes.get(x["id"], {})
        x.update(duree_s=s.get("duree_s", ""), boucle="oui" if s.get("boucle") else "", description_fr=s.get("description_fr", ""), prompt=s.get("prompt", ""))
    return lignes


def main():
    a, o = armes(), objets()
    for lignes, dossier in ((a, "armes"), (o, "objets")):
        faits = pris(dossier)
        for x in lignes:
            x["prise"] = "oui" if x["id"] in faits else ""
    champs = ["groupe", "categorie", "objet", "role", "id", "variante", "duree_s", "boucle", "prise", "description_fr", "prompt"]
    with open(ROOT / "docs" / "SONS_A_GENERER.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, champs, delimiter=";", extrasaction="ignore")
        w.writeheader()
        w.writerows(a + o)

    groupes = collections.defaultdict(list)       # (catégorie, arme) -> sons regroupés par racine
    for x in a:
        groupes[(x["categorie"], x["objet"])].append(x)
    racines = {x["racine"] for x in a}
    t = ["# Sons à générer : armes et objets", "",
         "Fichier produit par `python tools/liste_sons.py` (ne pas corriger à la main). Texte complet donné au modèle, en anglais : "
         "[SONS_A_GENERER.csv](SONS_A_GENERER.csv).", "",
         "| Groupe | Sons | Sons de base | Avec description | Avec prise audio |", "|---|---|---|---|---|",
         f"| Armes | {len(a)} | {len(racines)} | {len(a)} | {sum(x['prise'] == 'oui' for x in a)} |",
         f"| Objets | {len(o)} | {len(o)} | {sum(bool(x['prompt']) for x in o)} | {sum(x['prise'] == 'oui' for x in o)} |", "",
         "Les « sons de base » ne comptent pas les variantes (neuf, usé, rouillé, canon court, long ou scié).", "",
         "## Objets", "", "Textes dans `tools/objets_sons.py`."]
    for categorie in dict.fromkeys(x["categorie"] for x in o):
        t += ["", f"### {categorie}", "", "| Son | Objets ou matières | Durée | Description |", "|---|---|---|---|"]
        t += [f"| `{x['id']}` | {x['objet']} | {x['duree_s']} s{', en boucle' if x['boucle'] else ''} | {x['description_fr']} |" for x in o if x["categorie"] == categorie]
    t += ["", "## Armes"]
    for categorie in list(CATEGORIES.values()) + ["Communs à plusieurs armes"]:
        cles = [k for k in groupes if k[0] == categorie]
        if not cles:
            continue
        t += ["", f"### {categorie}"]
        for cle in cles:
            t += ["", f"#### {cle[1].capitalize()}", "", "| Son | Durée | Description | Variantes |", "|---|---|---|---|"]
            par_racine = collections.defaultdict(list)
            for x in groupes[cle]:
                par_racine[x["racine"]].append(x)
            for r, l in par_racine.items():
                principal = min(l, key=lambda x: (x["variante"] != "", x["id"]))
                autres = [x["variante"] for x in l if x is not principal]
                seul = f" ({principal['variante']})" if principal["variante"] else ""
                t.append(f"| `{principal['id']}`{seul} | {principal['duree_s']} s | {principal['description_fr']} | {', '.join(autres)} |")
    (ROOT / "docs" / "SONS_A_GENERER.md").write_text("\n".join(t) + "\n", encoding="utf-8", newline="\n")
    print(f"armes : {len(a)} sons, {len(racines)} de base ; objets : {len(o)} sons")


if __name__ == "__main__":
    main()
