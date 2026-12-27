"""Catalogue des modèles de la grande carte -> fiches de monde/catalogue/ et monde/catalogue/comptes_carte.json

    python tools/catalogue_modeles.py            écrit les fiches et les comptes
    python tools/catalogue_modeles.py --a-blanc  montre ce qui changerait

Chaque objet posé porte un nom logique, rangé dans la section « carte » de sa fiche. Faute de modèle fini, le socle en fabrique
une forme simple à la bonne taille (tools/socle_maillages.py). Remplacer un modèle (etat, fichiers.fbx, dim) le change partout.
Lecture : tools/commun/catalogue.py.

Sources : villages et points d'intérêt (monde/zones/*/lieux.json), monde/commun/modeles_manquants.json, et les comptes de out/carte/monde.npz.

Une fiche corrigée à la main (empreinte « genere » ou « carte.empreinte » qui ne correspond plus) n'est jamais récrite. Pour remplacer une
forme provisoire : etat = final (ou carte.etat = 3d_builds), fichiers.fbx = chemin FBX relatif au projet (mètres, z en haut, pivot au centre
au sol, x = longueur), dim = taille réelle. Une fiche déjà là pour le même objet (même nom, ancien nom ou FBX) reçoit seulement sa section « carte ».
Le script ne supprime aucune fiche : celles qui ne servent plus à la carte sont signalées.

Cassable (décision de l'utilisateur) : seulement certains petits objets et les véhicules. Le bâti, les murs, les ponts,
la végétation et le relief ne se cassent pas. Réglages par matière et réparation : monde/commun/destruction.json.
"""
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

from commun import catalogue, donnees

RACINE = Path(__file__).resolve().parent.parent
MOI = "tools/catalogue_modeles.py"
ETATS = ("provisoire", "atelier", "3d_builds", "final")
RELUS = ("provisoire", "atelier")                       # à ces états, les valeurs viennent du code ; au-delà, de la fiche
GARDES = ("etat", "fichier", "dim", "pivot", "collision", "parties", "variantes", "note")
COMPTES = ("emplois", "priorite", "sources", "zones")   # recalculés à chaque fois : dans comptes_carte.json, pas dans les fiches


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

# ------------------------------------------------------------------ famille de la fiche, d'après la catégorie
FAMILLE = {"bati": "bati", "public": "bati", "vegetation": "vegetation", "ouvrage": "ouvrage", "objet": "objet", "vehicule": "vehicule", "decor": "decor"}
FAMILLE_A_PART = {"rocher": "decor", "cloture_planches": "ouvrage", "petit_meuble": "mobilier", "puits": "ouvrage"}
# « à classer » (manquant_*) : végétation, sauf ces noms (classés d'après leur libellé)
A_CLASSER = {
    "vehicule": "bac_a_cable bac_a_la_perche bac_a_vapeur_1920 barque_a_clins barque_de_peche charrette_a_mule coque_sur_cale_et_madriers epave_de_bois",
    "ouvrage": ("caillebotis_de_planches passerelle_de_planches_sur_pieux_elements_repetables passerelle_suspendue ruines_detaillees_colonnes_marches_voute "
                "poulailler_citerne_de_bois_baquet_a_lessive"),
    "decor": ("arche_detaillee cairn_3_tailles cheminee_de_gres cheminees_de_gres stalactites_et_drapes_de_glace coquillages_5_formes bouse crottin_et_paille "
              "crane_et_cornes_de_mouflon os_et_crane nid_detaille_avec_oeufs trace_et_nid decalque_de_lichen_sur_roche laisse_de_roseaux_et_coquilles "
              "paille_de_canne petales_au_sol plaque_d_aiguilles_et_cones pommes_de_pin_longues_et_aiguilles tas_de_charbon_et_ferraille"),
    "objet": "balle_de_coton_cerclee_sacs_regimes_de_bananes jouets_de_1920 linge_etendu_vent",
    "mobilier": "poteau_indicateur_a_planchettes",
}
ACCENTS = dict(p.split(":") for p in ("chene:chêne dore:doré epicea:épicéa erable:érable sequoia:séquoia genevrier:genévrier fougere:fougère cypres:cyprès "
                                      "azalee:azalée nenuphar:nénuphar eglise:église ecole:école entrepot:entrepôt cheminee:cheminée chateau:château "
                                      "cloture:clôture caleche:calèche sechoir:séchoir sechoirs:séchoirs debarcadere:débarcadère epave:épave "
                                      "chaudieres:chaudières glaciere:glacière fumoir:fumoir ecaillage:écaillage a:à ferree:ferrée").split())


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
    villages = villages if villages is not None else donnees.villages()
    pois = pois if pois is not None else donnees.points_interet()
    manquants = donnees.modeles_manquants()
    matieres = donnees.destruction()["matieres"]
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
    garde_les_fiches(C)
    for nom, liste in modeles_de_l_atelier().items():
        e = C.get(nom)
        if e is None or e["etat"] != "provisoire":
            continue
        e.update(etat="atelier", fichier=liste[0][1], dim=liste[0][2]["dims"], variantes=[t[1] for t in liste])
    return {k: C[k] for k in sorted(C)}


def a_la_main(a):
    """La partie générale de la fiche n'est plus telle qu'un script l'a écrite."""
    return "genere" not in a or a["genere"].get("empreinte") != catalogue.empreinte(a)


def carte_a_la_main(a):
    return "carte" in a and a["carte"].get("empreinte") != catalogue.empreinte(a["carte"])


def rattache(fbx, F):
    """{nom logique: chemin de sa fiche} : section « carte » à ce nom, sinon fiche à ce nom (id ou ancien nom), sinon fiche de ce FBX.
    « fbx » : {nom logique: fichier du modèle ou None}."""
    par_carte = {a["carte"]["nom"]: f for f, a in F.items() if "carte" in a}
    libres = {f: a for f, a in F.items() if "carte" not in a}
    par_nom = {n: f for f, a in libres.items() for n in catalogue.noms(a)}
    par_fbx = {a["fichiers"]["fbx"]: f for f, a in libres.items() if "fbx" in a.get("fichiers", {})}
    res = {}
    for nom, fichier in fbx.items():
        f = par_carte.get(nom) or par_nom.get(nom) or par_fbx.get(fichier)
        if f:
            res[nom] = f
    return res


def garde_les_fiches(C):
    """Reprend des fiches ce qui ne se recalcule pas : modèles finis, notes, fiches faites à la main."""
    F = catalogue.fichiers_fiches()
    comptes = catalogue.comptes() if catalogue.COMPTES.exists() else {}
    # une fiche faite ou corrigée à la main reste un modèle de la carte, même si le calcul ne la demande plus
    a_garder = [a["carte"]["nom"] for a in F.values() if "carte" in a and (carte_a_la_main(a) or a_la_main(a)) and a["carte"]["nom"] not in C]
    for nom, f in rattache(dict.fromkeys([*C, *a_garder]), F).items():
        a = F[f]
        v = catalogue.effectif(a)
        if nom not in C:
            C[nom] = catalogue.entree(a, comptes.get(nom, {"emplois": 0, "priorite": 0, "sources": []}))
        if v.get("etat", "provisoire") in RELUS:                    # « atelier » est relu à chaque fois
            if "note" in v:
                C[nom]["note"] = v["note"]
            # sauf sur une machine sans les sorties de l'atelier : le modèle déjà relevé est gardé
            if "carte" in a and v.get("etat") == "atelier" and v.get("fichier") and not (RACINE / v["fichier"]).parent.exists():
                C[nom].update({k: v[k] for k in ("etat", "fichier", "dim", "variantes") if k in v})
            continue
        C[nom].update({k: v[k] for k in GARDES if k in v})


# ------------------------------------------------------------------ fiches
def titre(nom, e):
    if "libelle" in e:
        return e["libelle"][0].upper() + e["libelle"][1:]
    mots = [ACCENTS.get(m, m) for m in nom.removeprefix("public_").split("_")]
    t = " ".join(mots).replace(" d ", " d'")
    return t[0].upper() + t[1:]


def famille(nom, e):
    if e["categorie"] != "a_classer":
        return FAMILLE_A_PART.get(nom, FAMILLE.get(e["categorie"], "decor"))
    court = nom.removeprefix("manquant_")
    return next((fam for fam, l in A_CLASSER.items() if court in l.split()), "vegetation")


def source_de(e):
    f = e["fichier"]
    if f:
        i = Path(f).parent.name
        for d in ("fiches", "exemples"):
            if (RACINE / "data" / "modeles" / d / (i + ".json")).exists():
                return {"genre": "fabriqué", "fabrique": "data/modeles/%s/%s.json" % (d, i)}
    return {"genre": "calculé", "fabrique": MOI if e["categorie"] == "a_classer" else "tools/socle_maillages.py"}


def section(nom, e, a):
    """Section « carte » : ce qui est propre à la carte, et les valeurs que la fiche dit autrement."""
    h = catalogue.herite(a)
    s = {"nom": nom}
    for k in catalogue.CLES:
        if k in COMPTES:
            continue
        if k in catalogue.HERITES or k == "fichier":
            if e.get(k) != h.get(k):
                s[k] = e.get(k)
        elif k in e:
            s[k] = e[k]
    s["empreinte"] = catalogue.empreinte(s)
    return s


def fiche_neuve(nom, e, fam):
    a = {"format": 1, "id": nom, "nom": titre(nom, e), "famille": fam, "etat": "atelier" if e["etat"] == "3d_builds" else e["etat"],
         "dim": e["dim"], "pivot": e["pivot"], "matiere": e["matiere"], "collision": e["collision"], "cassable": e["cassable"], "alias": [nom],
         "source": source_de(e)}
    for k in ("solidite", "parties"):
        if e.get(k) is not None:
            a[k] = e[k]
    if e["fichier"]:
        a["fichiers"] = {"fbx": e["fichier"]}
    if e["categorie"] == "a_classer" and not e["fichier"]:
        a["note"] = ("Demandé par les profils de zone (monde/commun/modeles_manquants.json), sans modèle : dim et matière sont des valeurs par défaut, "
                     "non mesurées ; famille attribuée d'après le libellé.")
    a["carte"] = section(nom, e, a)
    a["genere"] = {"par": MOI, "empreinte": catalogue.empreinte(a)}
    return {k: a[k] for k in catalogue.ORDRE if k in a}


def texte_des_comptes(M):
    lignes = ",\n".join("  %s: %s" % (json.dumps(n, ensure_ascii=False), json.dumps({k: e[k] for k in COMPTES if k in e}, ensure_ascii=False))
                        for n, e in M.items())
    note = "Engendré par tools/catalogue_modeles.py : les modèles de la grande carte et leurs comptes. Ne pas corriger à la main."
    return '{\n "note": %s,\n "modeles": {\n%s\n }\n}\n' % (json.dumps(note, ensure_ascii=False), lignes)


def range_au_catalogue(M, blanc):
    """Écrit les fiches et les comptes (rien si « blanc ») ; rend le bilan."""
    F = catalogue.fichiers_fiches()
    cible = rattache({n: e["fichier"] for n, e in M.items()}, F)
    bilan = {"creees": [], "recrites": [], "inchangees": 0, "a_la_main": [], "orphelines": [], "comptes": False}
    for nom, e in M.items():
        f = cible.get(nom)
        if f is None:
            fam = famille(nom, e)
            f = catalogue.CATALOGUE / fam / (nom + ".json")
            a, neuf = None, fiche_neuve(nom, e, fam)
        else:
            a = F[f]
            moi = a.get("genere", {}).get("par") == MOI
            if carte_a_la_main(a) or moi and a_la_main(a):
                ecarts = [k for k, v in catalogue.entree(a, {}).items() if k not in COMPTES and v != e.get(k)]
                bilan["a_la_main"].append((f, ecarts))
                continue
            if moi:
                neuf = fiche_neuve(nom, e, a["famille"])
            else:                                    # fiche d'un autre : seule la section « carte » est à nous
                neuf = dict(a)
                genere = neuf.pop("genere", None)
                neuf["carte"] = section(nom, e, a)
                if genere:
                    neuf["genere"] = genere
        if neuf == a:
            bilan["inchangees"] += 1
            continue
        bilan["recrites" if a else "creees"].append(f)
        if not blanc:
            catalogue.ecrire(f, neuf)
    bilan["orphelines"] = [f for f, a in F.items() if "carte" in a and a["carte"]["nom"] not in M]
    texte = texte_des_comptes(M)
    bilan["comptes"] = not catalogue.COMPTES.exists() or catalogue.COMPTES.read_text(encoding="utf-8") != texte
    if bilan["comptes"] and not blanc:
        catalogue.COMPTES.write_text(texte, encoding="utf-8", newline="\n")
    return bilan


def main():
    blanc = "--a-blanc" in sys.argv
    M = construire()
    par = Counter(e["categorie"] for e in M.values())
    print("modèles : %d (%s)" % (len(M), ", ".join("%s %d" % kv for kv in sorted(par.items()))))
    print("cassables : %d ; emplois posés : %d" % (sum(e["cassable"] for e in M.values()), sum(e["emplois"] for e in M.values() if e["categorie"] != "a_classer")))
    tete = sorted((e["priorite"], n, e["emplois"]) for n, e in M.items() if e["priorite"])[:15]
    print("priorités : " + ", ".join("%s (%d)" % (n, k) for _, n, k in tete))
    b = range_au_catalogue(M, blanc)
    print("%sfiches : %d créées, %d récrites, %d inchangées, %d gardées (corrigées à la main), %d orphelines ; comptes %s"
          % ("À blanc : " if blanc else "", len(b["creees"]), len(b["recrites"]), b["inchangees"], len(b["a_la_main"]), len(b["orphelines"]),
             ("changeraient" if blanc else "écrits") if b["comptes"] else "inchangés"))
    for f, ecarts in b["a_la_main"]:
        print("  à la main :", f.relative_to(catalogue.CATALOGUE).as_posix(), "(le calcul diffère : %s)" % ", ".join(ecarts) if ecarts else "")
    for f in b["orphelines"]:
        print("  orpheline :", f.relative_to(catalogue.CATALOGUE).as_posix())
    if not (b["creees"] or b["recrites"] or b["comptes"]):
        print("catalogue inchangé")
    elif blanc:
        print("catalogue : changerait (à blanc, rien n'est écrit)")


if __name__ == "__main__":
    main()
