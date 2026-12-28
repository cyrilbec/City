"""Catalogue des assets (monde/catalogue/) : la seule porte de lecture. Pur Python, sert aussi au Python d'Unreal ; aucun effet à l'import.

    from commun import catalogue
    catalogue.fiches()          {id: fiche}
    catalogue.par_nom()         {nom: fiche} : par id, ancien nom (« alias ») ou nom logique de la grande carte
    catalogue.modeles()         {nom logique: modèle} des objets posés sur la grande carte
    catalogue.maillages()       {nom: chemin Unreal} des fiches qui ont « fichiers.unreal » : par id, ancien nom ou nom du maillage

    monde/catalogue/<famille>/<id>.json   une fiche par asset ; sa section « carte » porte ce qui est propre à la grande carte
    monde/catalogue/comptes_carte.json    engendré : liste des modèles de la carte et leurs comptes (emplois, priorité, sources, zones)

Dans « carte », dim, matiere, collision, cassable, solidite, etat, pivot, parties et fichier (sinon fichiers.fbx) ne figurent que si la
carte diffère de la fiche ; ils l'emportent alors. Les fiches et les comptes sont écrits par tools/catalogue_modeles.py.
Les fiches des maillages des quartiers sont écrites par tools/catalogue_quartiers.py.
"""
import hashlib
import json
from pathlib import Path

CATALOGUE = Path(__file__).resolve().parents[2] / "monde" / "catalogue"
COMPTES = CATALOGUE / "comptes_carte.json"
ORDRE = ["format", "id", "nom", "famille", "etat", "dim", "pivot", "matiere", "collision", "cassable", "solidite", "parties", "variantes", "epoque", "alias",
         "fichiers", "source", "note", "carte", "genere"]                    # ordre des clés d'une fiche
QUARTIERS = "tools/catalogue_quartiers.py"
VILLE = "tools/catalogue_ville.py"
HERITES = ("dim", "matiere", "collision", "cassable", "solidite", "etat", "pivot", "parties")
# ordre des clés d'un modèle ; les dernières sont omises quand elles sont vides
CLES = ("categorie", "dim", "matiere", "collision", "forme", "cassable", "classe_destruction", "solidite", "etat", "fichier", "pivot", "emplois",
        "priorite", "sources", "parties", "libelle", "zones", "repli", "variantes", "note")
FACULTATIVES = ("parties", "libelle", "zones", "repli", "variantes", "note")


def empreinte(d):
    """Empreinte d'une fiche (hors « genere » et « carte ») ou d'une section « carte » (hors « empreinte »)."""
    corps = {k: v for k, v in d.items() if k not in ("genere", "carte", "empreinte")}
    # « fichiers.unreal » ajouté par catalogue_quartiers.py à la fiche d'un autre script : hors empreinte, comme « carte »
    if "unreal" in corps.get("fichiers", {}) and d.get("genere", {}).get("par") not in (QUARTIERS, VILLE):
        reste = {k: v for k, v in corps.pop("fichiers").items() if k != "unreal"}
        if reste:
            corps["fichiers"] = reste
    return hashlib.sha1(json.dumps(corps, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def ecrire(f, donnees):
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(donnees, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def fichiers_fiches():
    """{chemin: fiche}, dans l'ordre des chemins."""
    return {f: json.loads(f.read_text(encoding="utf-8")) for f in sorted(CATALOGUE.glob("*/*.json"))}


def fiches():
    return {a["id"]: a for a in fichiers_fiches().values()}


def noms(a):
    """Tous les noms d'une fiche."""
    return {a["id"], *a.get("alias", []), *([a["carte"]["nom"]] if "carte" in a else [])}


def par_nom():
    return {n: a for a in fiches().values() for n in noms(a)}


def maillages():
    """{nom: chemin Unreal}. Le nom du maillage (SM_xxx -> xxx) passe devant : c'est celui que les données des quartiers emploient, même
    quand la fiche a dû prendre un autre id parce que ce nom désigne aussi un autre objet."""
    avec = [a for a in fiches().values() if a.get("fichiers", {}).get("unreal")]
    res = {n: a["fichiers"]["unreal"] for a in avec for n in (a["id"], *a.get("alias", []))}
    res.update({a["fichiers"]["unreal"].rsplit("/", 1)[1].removeprefix("SM_"): a["fichiers"]["unreal"] for a in avec})
    return res


def herite(a):
    """Ce que la partie générale d'une fiche dit d'un modèle."""
    v = {k: a[k] for k in HERITES if k in a}
    if "fbx" in a.get("fichiers", {}):
        v["fichier"] = a["fichiers"]["fbx"]
    return v


def effectif(a):
    """Les mêmes, complétés par la section « carte »."""
    return herite(a) | {k: v for k, v in a.get("carte", {}).items() if k not in ("nom", "empreinte")}


def entree(a, comptes):
    v = effectif(a) | comptes
    return {k: v.get(k) for k in CLES if k not in FACULTATIVES or v.get(k) is not None}


def comptes():
    return json.loads(COMPTES.read_text(encoding="utf-8"))["modeles"]


def modeles():
    par = {}
    for a in fiches().values():
        if "carte" in a:
            n = a["carte"]["nom"]
            if n in par:
                raise ValueError("catalogue : « %s » a deux fiches, %s et %s" % (n, par[n]["id"], a["id"]))
            par[n] = a
    C = comptes()
    manque = [n for n in C if n not in par]
    if manque:
        raise ValueError("catalogue : sans fiche, %s (python tools/catalogue_modeles.py)" % ", ".join(manque[:8]))
    return {n: entree(par[n], c) for n, c in C.items()}
