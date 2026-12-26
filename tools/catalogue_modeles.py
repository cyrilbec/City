"""Catalogue des modèles de la grande carte -> data/carte/catalogue_modeles.json

    python tools/catalogue_modeles.py            écrit le catalogue
    python tools/catalogue_modeles.py --a-blanc  montre ce qui changerait

Chaque objet posé porte un nom logique. Faute de modèle fini, le socle en fabrique une forme simple à la bonne taille
(tools/socle_maillages.py). Remplacer un modèle (etat, fichier, dim) le change partout.

Sources : data/carte/villages.json, points_interet.json, modeles_manquants.json, et les comptes de out/carte/monde.npz.
Le fichier est engendré, mais ce qui est mis à la main ou par la chaîne 3D Builds est gardé pour toute entrée dont
« etat » n'est plus « provisoire » : etat, fichier, dim, pivot, collision, parties, variantes, note.

Cassable (décision de l'utilisateur) : seulement certains petits objets et les véhicules. Le bâti, les murs, les ponts,
la végétation et le relief ne se cassent pas. Réglages par matière et réparation : data/carte/destruction.json.
"""
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DONNEES = RACINE / "data" / "carte"
SORTIE = DONNEES / "catalogue_modeles.json"
ETATS = ("provisoire", "atelier", "3d_builds", "final")
GARDES = ("etat", "fichier", "dim", "pivot", "collision", "parties", "variantes", "note")


def slug(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return "_".join(re.sub(r"[^a-z0-9]+", " ", t).split())


# ------------------------------------------------------------------ bâti : (longueur, largeur, hauteur, matière, forme)
BATI = {
    "maison": (13, 9, 7.0, "bois", "maison"), "brique": (13, 10, 9.0, "brique", "maison"), "manoir": (27, 19, 12.0, "bois", "maison"),
    "entrepot": (30, 14, 9.0, "brique", "maison"), "cabane": (11, 8, 5.2, "bois", "maison"), "grange": (16, 11, 8.0, "bois", "maison"),
    "pilotis": (12, 9, 6.5, "bois", "pilotis"), "tente": (6, 5, 3.0, "tissu", "tente"), "shotgun": (17, 7, 5.8, "bois", "maison"),
    "flottante": (12, 8, 5.0, "bois", "bateau"), "commerce": (14, 10, 7.0, "bois", "maison"), "usine": (40, 20, 12.0, "brique", "maison"),
    "cheminee": (4, 4, 30.0, "brique", "cylindre"), "chateau_eau": (9, 9, 20.0, "metal", "chateau_eau"), "grue": (10, 10, 26.0, "metal", "pylone"),
    "eglise_bois": (20, 11, 14.0, "bois", "eglise"), "ecole": (21, 11, 9.0, "bois", "maison"), "hangar": (22, 11, 6.0, "bois", "maison"),
    "coque": (18, 6, 4.0, "bois", "bateau"), "phare": (7, 7, 22.0, "brique", "cylindre"), "ruine": (9, 7, 2.6, "pierre", "ruine"),
}
# ------------------------------------------------------------------ végétation : (diamètre, diamètre, hauteur, collision, forme)
VEGETAL = {
    "epicea": (6, 6, 18, True, "cone"), "pin_vent": (7, 7, 8, True, "cone"), "sequoia": (12, 12, 55, True, "arbre"),
    "erable": (10, 10, 14, True, "arbre"), "chene_dore": (12, 12, 14, True, "arbre"), "bouleau": (5, 5, 13, True, "arbre"),
    "chene": (12, 12, 14, True, "arbre"), "pin_haut": (7, 7, 22, True, "cone"), "cypres": (8, 8, 22, True, "cone"),
    "chene_vert": (18, 18, 14, True, "arbre"), "saule": (9, 9, 10, True, "arbre"), "genevrier": (3, 3, 4, True, "cone"),
    "yucca": (1.5, 1.5, 2.5, False, "touffe"), "cactus": (1.2, 1.2, 2.5, True, "cylindre"), "palmette": (2.5, 2.5, 1.8, False, "touffe"),
    "roseau": (1.5, 1.5, 2.2, False, "touffe"), "pin_parasol": (10, 10, 13, True, "arbre"), "lupin": (0.8, 0.8, 0.7, False, "touffe"),
    "coreopsis": (0.8, 0.8, 0.5, False, "touffe"), "rudbeckie": (0.8, 0.8, 0.6, False, "touffe"), "marguerite": (0.8, 0.8, 0.5, False, "touffe"),
    "rose": (1.2, 1.2, 1.0, False, "touffe"), "fougere": (1.6, 1.6, 0.9, False, "touffe"), "rocher": (3, 2.5, 1.8, True, "rocher"),
    "azalee": (1.8, 1.8, 1.4, False, "touffe"), "magnolia": (9, 9, 12, True, "arbre"), "bananier": (3, 3, 4, False, "touffe"),
    "arbre_mort": (4, 4, 12, True, "cylindre"), "sarracenie": (0.6, 0.6, 0.7, False, "touffe"), "nenuphar": (1.6, 1.6, 0.1, False, "plat"),
    "lupin_alpin": (0.7, 0.7, 0.5, False, "touffe"), "sauge": (1.2, 1.2, 0.8, False, "touffe"),
}
# ------------------------------------------------------------------ ouvrages : nom -> (dim, matière, collision, forme)
OUVRAGES = {
    "pont_route": ((8, 7, 0.5), "pierre", True, "tablier"), "pont_rail": ((8, 4, 0.5), "metal", True, "tablier"),
    "pont_sentier": ((8, 2.5, 0.3), "bois", True, "tablier"), "passerelle": ((8, 1.4, 0.2), "bois", True, "tablier"),
    "quai": ((8, 6, 1.0), "bois", True, "boite"), "ponton": ((6, 3, 0.8), "bois", True, "boite"),
    "voie_ferree": ((8, 2.4, 0.25), "metal", False, "voie"), "limite": ((1, 1, 1), "aucune", True, "boite"),
    "wagon": ((12, 3, 3.6), "bois", True, "boite"),
}
# ------------------------------------------------------------------ objets cassables
# nom -> (dim, matière, classe, collision, forme, mots reconnus dans les textes des points d'intérêt)
CASSABLES = {
    "vitre": ((1.0, 0.02, 1.4), "verre", "vitre", True, "plaque", r"\bvitres?\b|\bvitrines?\b|\bfen[eê]tres?\b"),
    "bouteille": ((0.09, 0.09, 0.3), "verre", "bouteille", False, "cylindre", r"\bbouteilles?\b|\bfioles?\b|\bdames?-jeannes?\b"),
    "vaisselle": ((0.3, 0.3, 0.08), "ceramique", "vaisselle", False, "cylindre", r"\bvaisselle\b|\bassiettes?\b|\btasses?\b|\bbols?\b|\bmarmites?\b"),
    "bocal": ((0.18, 0.18, 0.28), "verre", "bocal", False, "cylindre", r"\bbocaux\b|\bbocal\b|\bconserves\b|\bjarres? de verre\b"),
    "lanterne": ((0.25, 0.25, 0.4), "verre", "lanterne", False, "cylindre", r"\blanternes?\b|\blampes?\b|\bfalots?\b|\br[eé]verb[eè]res?\b"),
    "caisse": ((0.8, 0.6, 0.6), "bois", "caisse", True, "boite", r"\bcaisses?\b|\bcageots?\b|\bmalles?\b|\bcoffres?\b"),
    "tonneau": ((0.65, 0.65, 0.95), "bois", "tonneau", True, "cylindre", r"\btonneaux\b|\btonneau\b|\bbarils?\b|\bbarriques?\b|\bf[uû]ts?\b|\bcuves?\b|\bseaux?\b"),
    "pot": ((0.4, 0.4, 0.45), "ceramique", "pot", True, "cylindre", r"\bpots?\b|\bcruches?\b|\bjarres?\b"),
    "cloture_planches": ((2.4, 0.12, 1.2), "bois", "cloture_planches", True, "cloture", r"\bcl[oô]tures?\b|\bpalissades?\b|\benclos\b|\bparcs? [àa]\b|\bbarri[eè]res?\b"),
    "petit_meuble": ((0.9, 0.5, 0.9), "bois", "petit_meuble", True, "table", r"\btables?\b|\bchaises?\b|\btabourets?\b|\bbancs?\b|\b[eé]tals?\b|\bbuffets?\b"),
}
# ------------------------------------------------------------------ véhicules (cassables)
ROUES4 = ["pneu_avg", "pneu_avd", "pneu_arg", "pneu_ard", "roue_avg", "roue_avd", "roue_arg", "roue_ard"]
AUTO = ["vitres", "phares", "portiere_g", "portiere_d", "carrosserie", "moteur"] + ROUES4
ATTELE = ["roue_avg", "roue_avd", "roue_arg", "roue_ard", "caisse", "brancards"]
VEHICULES = {
    "voiture": ((3.9, 1.7, 1.8), "tole", AUTO, r"\bautomobiles?\b|\bautos?\b|\bvoitures? [àa] moteur\b|\bford\b|\btaxis?\b"),
    "camion": ((5.2, 2.0, 2.5), "tole", AUTO, r"\bcamions?\b|\bcamionnettes?\b"),
    "charrette": ((3.0, 1.6, 1.3), "bois", ["roue_g", "roue_d", "caisse", "brancards"], r"\bcharrettes?\b|\bchariots?\b|\btombereaux?\b|\bfardiers?\b"),
    "caleche": ((3.4, 1.7, 2.3), "bois", ATTELE + ["capote", "lanternes"], r"\bcal[eè]ches?\b|\bfiacres?\b|\bbuggy\b|\bboguets?\b|\bdiligences?\b"),
    "tramway": ((12.0, 2.6, 3.4), "tole", ["vitres", "phares", "portiere_av", "portiere_ar", "carrosserie", "moteur", "perche"], r"\btramways?\b|\btrams?\b"),
    "barque": ((5.0, 1.6, 0.8), "bois", ["bordage", "bancs", "gouvernail"], r"\bbarques?\b|\bpirogues?\b|\bcanots?\b|\bskiffs?\b|\bchaloupes?\b|\blugres?\b|\bbateaux?\b"),
}
# ------------------------------------------------------------------ autres objets (pas cassables) : mots -> (dim, matière, collision, forme)
DECOR = {
    "feu_de_camp": ((1.2, 1.2, 0.4), "pierre", False, "cylindre", r"\bfeu\b|\bbrasero\b|\bfoyer\b"),
    "puits": ((1.6, 1.6, 2.2), "pierre", True, "cylindre", r"\bpuits\b"),
    "tombe": ((0.8, 0.2, 1.0), "pierre", True, "boite", r"\btombes?\b|\bst[eè]les?\b|\bcroix\b"),
    "bois_empile": ((2.4, 1.0, 1.0), "bois", True, "boite", r"\btas de bois\b|\bbois empil[eé]\b|\bst[eè]res?\b|\bgrumes?\b|\brondins?\b|\bplanches empil"),
    "filet_sechoir": ((4.0, 0.2, 2.0), "vegetal", False, "cloture", r"\bfilets?\b|\bs[eé]choirs?\b"),
    "panneau": ((0.8, 0.1, 2.0), "bois", True, "boite", r"\bpanneaux?\b|\benseignes?\b|\bpoteaux? indicateurs?\b"),
    "sac": ((0.7, 0.45, 0.35), "tissu", False, "boite", r"\bsacs?\b|\bballes? de coton\b"),
    "outil": ((1.4, 0.2, 0.2), "bois", False, "boite", r"\boutils?\b|\bpelles?\b|\bpioches?\b|\bhaches?\b|\benclumes?\b|\br[aâ]teaux\b"),
}


# constructions qu'un point d'intérêt sans bâtiment à côté fait naître (mots du texte -> modèle)
STRUCTURES = [("ruine", r"\bruines?\b|\b[eé]croul|\beffondr"), ("cabane", r"\bcabanes?\b|\bhuttes?\b|\bcabanon\b|\bappentis\b"),
              ("tente", r"\btentes?\b|\bbivouac\b|\bcampement\b"), ("grange", r"\bgranges?\b|\bremises?\b"),
              ("public_chapelle", r"\bchapelles?\b|\boratoire\b"), ("maison", r"\bmaisons?\b|\bauberge\b"),
              ("ponton", r"\bpontons?\b|\bappontement\b|\bembarcad[eè]re\b|\bd[eé]barcad[eè]re\b")]


def structures_du_texte(texte):
    t = texte.lower()
    return [nom for nom, motif in STRUCTURES if re.search(motif, t)][:2]


def objets_du_texte(texte):
    """Objets reconnus dans un texte de point d'intérêt : {nom: nombre à poser}."""
    t = texte.lower()
    res = {}
    for table, rang in ((CASSABLES, 5), (VEHICULES, 3), (DECOR, 4)):
        for nom, d in table.items():
            if nom == "vitre":
                continue                    # les vitres appartiennent au bâti : elles viennent avec les modèles finis
            trouves = re.findall(d[rang], t)
            if trouves:
                pluriel = any(m.endswith("s") or m.endswith("x") for m in trouves)
                n = 1 if nom in VEHICULES and not pluriel else (3 if pluriel else 1)
                if nom in ("cloture_planches",):
                    n = 6
                res[nom] = n
    return res


def nom_public(nom):
    """Nom logique d'un bâtiment public de village (même découpage que tools/carte_villages.py)."""
    sys.path.insert(0, str(RACINE / "tools"))
    from carte_villages import PUBLICS
    for debut, modele in PUBLICS:
        if nom.startswith(debut):
            return "public_" + slug(debut), modele
    return "public_" + slug(nom), None


def modeles_de_l_atelier():
    """Modèles réussis de la chaîne à fiches (tools/modele.py) : {nom du catalogue: [(id, fbx, manifeste)]}."""
    res = {}
    for f in sorted((RACINE / "out" / "modeles").glob("*/rapport.json")):
        i = f.parent.name
        man = f.parent / (i + ".json")
        if not man.exists() or not json.loads(f.read_text(encoding="utf-8-sig")).get("ok"):
            continue
        m = json.loads(man.read_text(encoding="utf-8-sig"))
        if m.get("catalogue"):
            res.setdefault(m["catalogue"], []).append((i, "out/modeles/%s/%s" % (i, m["fbx"]), m))
    for l in res.values():                          # les modèles d'exemple ne passent qu'à défaut d'autres
        l.sort(key=lambda t: (t[0].startswith("ex_"), t[0]))
    return res


def entree(categorie, dim, matiere, collision, forme, cassable=False, classe=None, parties=None, sources=None):
    e = {"categorie": categorie, "dim": [round(float(v), 3) for v in dim], "matiere": matiere, "collision": bool(collision),
         "forme": forme, "cassable": cassable, "classe_destruction": classe, "solidite": None, "etat": "provisoire", "fichier": None,
         "pivot": "centre_au_sol", "emplois": 0, "priorite": 0, "sources": sorted(sources or [])}
    if parties:
        e["parties"] = parties
    return e


def construire(villages=None, pois=None, monde=None, bati=None, veg=None):
    lire = lambda n: json.loads((DONNEES / n).read_text(encoding="utf-8"))
    villages = villages if villages is not None else lire("villages.json")
    pois = pois if pois is not None else lire("points_interet.json")
    manquants = lire("modeles_manquants.json")
    matieres = json.loads((DONNEES / "destruction.json").read_text(encoding="utf-8"))["matieres"]
    if monde is None:
        import numpy as np
        monde = json.loads((RACINE / "out" / "carte" / "monde.json").read_text(encoding="utf-8"))
        npz = np.load(RACINE / "out" / "carte" / "monde.npz")
        bati, veg = npz["bati"], npz["veg"]
    C = {}
    for nom, (lx, ly, h, mat, forme) in BATI.items():
        C[nom] = entree("bati", (lx, ly, h), mat, True, forme, sources=["carte_monde"])
    for nom, (lx, ly, h, col, forme) in VEGETAL.items():
        C[nom] = entree("vegetation", (lx, ly, h), "pierre" if nom == "rocher" else "vegetal", col, forme, sources=["carte_monde"])
    for nom, (dim, mat, col, forme) in OUVRAGES.items():
        C[nom] = entree("ouvrage", dim, mat, col, forme, sources=["socle"])
    for nom, (dim, mat, classe, col, forme, _) in CASSABLES.items():
        C[nom] = entree("objet", dim, mat, col, forme, True, classe, sources=["destruction"])
    for nom, (dim, mat, parties, _) in VEHICULES.items():
        C[nom] = entree("vehicule", dim, mat, True, "bateau" if nom == "barque" else "vehicule", True, "vehicule", parties=parties, sources=["destruction"])
    C["bac"] = entree("vehicule", (14, 6, 2.5), "bois", True, "bateau", False, sources=["socle"])
    for nom, (dim, mat, col, forme, _) in DECOR.items():
        C[nom] = entree("decor", dim, mat, col, forme, sources=["points_interet"])

    emplois = Counter()
    types = {v: k for k, v in monde["bati_types"].items()}
    for k in bati[:, 0].astype(int):
        emplois[types[k]] += 1
    for k in veg[:, 0].astype(int):
        emplois[monde["especes"][k]] += 1
    # bâtiments publics : un nom logique chacun, à la taille du plan de village
    for v in villages:
        for p in v.get("publics", []):
            nom, modele = nom_public(p)
            if modele is None:
                continue
            genre, lx, ly, ht = modele
            if nom not in C:
                C[nom] = entree("public", (lx, ly, ht), BATI[genre][3], True, BATI[genre][4], sources=["villages"])
                C[nom]["repli"] = genre
            emplois[nom] += 1
            emplois[genre] -= 1 if emplois[genre] > 0 else 0
    emplois["wagon"] += len(monde.get("wagons", []))
    emplois["bac"] += sum(1 for o in monde.get("ouvrages", []) if o["type"] == "bac")
    for p in pois:
        for nom, n in objets_du_texte(p.get("contenu", "") + " " + p.get("vie", "")).items():
            emplois[nom] += n
            C[nom]["sources"] = sorted(set(C[nom]["sources"]) | {"points_interet"})
    # ce que les profils de zone réclament et qui n'existe pas encore (souvent de la végétation : pas 3D Builds)
    for m in manquants["modeles"]:
        nom = "manquant_" + slug(m["nom"])[:60]
        C[nom] = entree("a_classer", (1, 1, 1), "vegetal", False, "boite", sources=["modeles_manquants"])
        C[nom]["libelle"] = m["nom"]
        C[nom]["zones"] = m.get("zones", [])
        emplois[nom] += len(m.get("zones", []))

    for nom, e in C.items():
        e["emplois"] = int(max(emplois.get(nom, 0), 0))
        if e["matiere"] in matieres:
            e["solidite"] = matieres[e["matiere"]]["solidite"]
    ordre = sorted((n for n in C if C[n]["emplois"] and C[n]["categorie"] != "a_classer"), key=lambda n: (-C[n]["emplois"], n))
    for i, n in enumerate(ordre, 1):
        C[n]["priorite"] = i
    if SORTIE.exists():                                        # garder le travail fait à la main ou par la chaîne 3D Builds
        ancien = json.loads(SORTIE.read_text(encoding="utf-8"))["modeles"]
        for nom, a in ancien.items():
            if a.get("etat", "provisoire") in ("provisoire", "atelier"):          # « atelier » est relu à chaque fois
                if "note" in a and nom in C:
                    C[nom]["note"] = a["note"]
                continue
            e = C.setdefault(nom, a)
            for k in GARDES:
                if k in a:
                    e[k] = a[k]
    for nom, liste in modeles_de_l_atelier().items():
        e = C.get(nom)
        if e is None or e["etat"] != "provisoire":
            continue
        e.update(etat="atelier", fichier=liste[0][1], dim=liste[0][2]["dims"], variantes=[t[1] for t in liste])
    return {"note": "Engendré par tools/catalogue_modeles.py. Pour remplacer une forme provisoire : etat = 3d_builds ou final, "
                    "fichier = chemin FBX relatif au projet (mètres, z en haut, pivot au centre au sol, x = longueur), dim = taille réelle. "
                    "Ces champs sont gardés à la régénération.",
            "etats": list(ETATS), "modeles": {k: C[k] for k in sorted(C)}}


def main():
    cat = construire()
    texte = json.dumps(cat, ensure_ascii=False, indent=1) + "\n"
    avant = SORTIE.read_text(encoding="utf-8") if SORTIE.exists() else ""
    M = cat["modeles"]
    par = Counter(e["categorie"] for e in M.values())
    print("modèles : %d (%s)" % (len(M), ", ".join("%s %d" % kv for kv in sorted(par.items()))))
    print("cassables : %d ; emplois posés : %d" % (sum(e["cassable"] for e in M.values()), sum(e["emplois"] for e in M.values() if e["categorie"] != "a_classer")))
    tete = sorted((e["priorite"], n, e["emplois"]) for n, e in M.items() if e["priorite"])[:15]
    print("priorités : " + ", ".join("%s (%d)" % (n, k) for _, n, k in tete))
    if texte == avant:
        print("catalogue inchangé")
    elif "--a-blanc" in sys.argv:
        print("catalogue : changerait (à blanc, rien n'est écrit)")
    else:
        SORTIE.write_text(texte, encoding="utf-8")
        print("écrit :", SORTIE)


if __name__ == "__main__":
    main()
