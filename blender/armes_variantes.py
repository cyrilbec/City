"""Générateur de variantes : une arme et une graine donnent toujours le même objet. La graine 0 est le modèle de base.

Une variante garde le squelette, les noms d'os et les animations du modèle : elle change la finition, le bois, les garnitures, l'usure,
les proportions (canon, crosse, lame) et ajoute des accessoires."""
import random

BOIS = {"noyer": (1.0, 1.0, 1.0), "noyer foncé": (.55, .50, .48), "acajou": (1.25, .72, .62), "merisier": (1.55, 1.05, .78),
        "chêne clair": (2.1, 1.85, 1.40), "érable miel": (2.3, 1.55, .80), "bois noirci": (.28, .27, .27)}
BOIS_EN = {"noyer": "walnut", "noyer foncé": "dark walnut", "acajou": "mahogany", "merisier": "cherry", "chêne clair": "pale oak", "érable miel": "honey maple",
           "bois noirci": "ebonised wood"}
FINITIONS = {"bronzee": ("bronzée", "blued"), "parkerisee": ("phosphatée", "parkerised"), "brunie": ("brunie", "browned"), "nickelee": ("nickelée", "nickel-plated"),
             "noire_mate": ("noire mate", "matte black"), "polie": ("polie", "polished")}
PLAQUETTES = {"bois": (None, "bois", "wood"), "os": ("os", "os", "bone"), "corne": ("corne", "corne", "horn"), "caoutchouc": ("caoutchouc", "caoutchouc noir", "black hard rubber")}
PEINTURES = {"olive": ("vert olive", "olive drab"), "gris": ("gris", "grey"), "sable": ("sable", "sand"), "noire": ("noire", "black"), "brune": ("brune", "brown"),
             "verte": ("vert sombre", "dark green"), "camouflage": ("camouflage de 1918", "1918 camouflage")}

# à partir de quel x le canon ou la lame s'allonge ; bornes du facteur
AVANT = {"revolver": (.072, .62, 1.55), "derringer": (.020, .85, 1.30), "carabine_levier": (.45, .80, 1.20), "fusil_verrou": (.45, .84, 1.12),
         "fusil_enfield": (.45, .90, 1.10), "fusil_lunette": (.45, .90, 1.10), "fusil_deux_coups": (.40, .80, 1.08), "fusil_pompe": (.46, .80, 1.15),
         "fusil_tranchee": (.61, .95, 1.05), "mitraillette": (.40, .70, 1.20), "fusil_mitrailleur": (.57, .90, 1.10), "couteau_chasse": (.060, .75, 1.35),
         "canif": (.048, .80, 1.20), "coupe_canne": (.092, .80, 1.20), "couteau_tranchee": (.066, .85, 1.20), "baionnette": (.066, .60, 1.10),
         "hachette": (.050, .80, 1.35), "matraque": (.060, .80, 1.20)}
LAMES = {"couteau_chasse": .001, "coupe_canne": -.004, "couteau_tranchee": 0.0, "baionnette": 0.0, "canif": -.0005}
SCIABLES = {"fusil_deux_coups": .26, "fusil_pompe": .42}
# anneaux de bretelle (x, z)
BRETELLES = {"carabine_levier": ((-.230, -.120), (.405, -.022)), "fusil_verrou": ((-.220, -.110), (.434, -.022)), "fusil_enfield": ((-.220, -.110), (.434, -.022)),
             "fusil_lunette": ((-.220, -.110), (.434, -.022)), "fusil_deux_coups": ((-.260, -.125), (.420, -.006)), "fusil_pompe": ((-.240, -.123), (.625, -.024)),
             "fusil_tranchee": ((-.240, -.123), (.625, -.024)), "mitraillette": ((-.230, -.092), (.318, -.080)), "fusil_mitrailleur": ((-.290, -.086), (.648, .024))}
DRAGONNES = {"revolver": (-.040, -.064), "pistolet": (-.040, -.068), "couteau_chasse": (-.066, -.012), "hachette": (-.078, -.018), "coupe_canne": None}


def traits(nom, cat, graine):
    """Tire les caractères d'une variante. Graine 0 : le modèle de base."""
    if not graine:
        return {"graine": 0, "usure": .45}
    g = random.Random(f"{nom}:{graine}")
    t = {"graine": graine, "usure": round(min(1.0, max(.03, g.betavariate(1.6, 1.7))), 2)}
    feu = cat in ("arme_de_poing", "arme_d_epaule")
    bois = g.choice(list(BOIS))
    t["bois"], t["teinte_bois"] = bois, BOIS[bois]
    if cat == "arme_de_position":
        t["peinture"] = g.choice(list(PEINTURES))
    if feu:
        t["finition"] = g.choices(["bronzee", "parkerisee", "brunie", "nickelee", "noire_mate"], [45, 15, 18, 12 if cat == "arme_de_poing" else 4, 8])[0]
    elif cat == "arme_blanche":
        t["finition"] = g.choices(["bronzee", "brunie", "polie", "noire_mate"], [30, 20, 35, 15])[0]
    if cat == "arme_de_poing":
        t["plaquettes"] = g.choices(list(PLAQUETTES), [40, 25, 15, 20])[0]
    if nom in ("couteau_chasse", "canif", "rasoir", "coupe_canne"):
        t["manche"] = g.choice(["origine", "os", "corne", "bois"])
    if cat in ("arme_blanche", "arme_de_poing"):
        t["garnitures"] = g.choices(["laiton", "nickel", "acier"], [55, 25, 20])[0]
    if nom == "grenade":
        t["peinture"] = g.choice(["olive", "gris", "noire", "brune", "verte"])
    if nom in AVANT:
        x, mini, maxi = AVANT[nom]
        t["avant"] = (x, round(g.uniform(mini, maxi), 3))
        if nom in SCIABLES and g.random() < .16:
            t["avant"], t["scie"] = (x, SCIABLES[nom]), True
    if cat == "arme_d_epaule":
        t["arriere"] = (-.070, round(g.uniform(.92, 1.06), 3))
    if nom in LAMES:
        t["largeur_lame"] = (AVANT[nom][0], LAMES[nom], round(g.uniform(.82, 1.25), 3))
    acc = []
    if nom in BRETELLES and g.random() < .55:
        acc.append("bretelle")
    if cat == "arme_d_epaule" and nom not in ("mitraillette", "fusil_mitrailleur"):
        for a, p in (("clous", .18), ("fourreau_crosse", .16), ("ligature", .20), ("encoches", .14)):
            if g.random() < p:
                acc.append(a)
    if nom in ("carabine_levier", "fusil_verrou") and g.random() < .18:
        acc.append("lunette")
    if DRAGONNES.get(nom) and g.random() < .22:
        acc.append("dragonne")
    if nom in ("hachette", "matraque", "coupe_canne", "couteau_chasse") and g.random() < .30:
        acc.append("ligature_manche")
    t["accessoires"] = acc
    t["sens"] = g.random()
    return t


def deformer(t, p):
    """Même déformation pour les sommets, les pivots et les points de visée."""
    x, y, z = p[0], p[1], p[2]
    if "largeur_lame" in t:
        x0, zc, k = t["largeur_lame"]
        if x > x0:
            z = zc + (z - zc) * (1 + (k - 1) * min(1.0, (x - x0) / .012))
    if "avant" in t:
        x0, k = t["avant"]
        if x > x0:
            x = x0 + (x - x0) * k
    if "arriere" in t:
        x0, k = t["arriere"]
        if x < x0:
            x = x0 + (x - x0) * k
    return (x, y, z)


def usure_mot(u):
    for seuil, fr, en in ((.18, "comme neuve", "like new"), (.40, "entretenue", "well kept"), (.62, "patinée", "worn"), (.82, "très usée", "hard used"), (9, "rouillée", "rusty")):
        if u < seuil:
            return fr, en


def decrire(t):
    """Textes courts pour le joueur et le référentiel."""
    fr, en = [], []
    fr.append(usure_mot(t["usure"])[0])
    en.append(usure_mot(t["usure"])[1])
    if t.get("finition"):
        fr.append("finition " + FINITIONS[t["finition"]][0])
        en.append(FINITIONS[t["finition"]][1] + " finish")
    if t.get("peinture"):
        fr.append("peinture " + PEINTURES[t["peinture"]][0])
        en.append(PEINTURES[t["peinture"]][1] + " paint")
    if t.get("bois"):
        fr.append(t["bois"])
        en.append(BOIS_EN[t["bois"]])
    if t.get("plaquettes", "bois") != "bois":
        fr.append("plaquettes en " + PLAQUETTES[t["plaquettes"]][1])
        en.append(PLAQUETTES[t["plaquettes"]][2] + " grips")
    if t.get("scie"):
        fr.append("canons sciés")
        en.append("sawn-off")
    elif t.get("avant") and abs(t["avant"][1] - 1) > .07:
        long_ = t["avant"][1] > 1
        fr.append("modèle long" if long_ else "modèle court")
        en.append("long pattern" if long_ else "short pattern")
    noms = {"bretelle": ("bretelle de cuir", "leather sling"), "clous": ("clous de laiton sur la crosse", "brass tacks on the stock"),
            "fourreau_crosse": ("crosse gainée de cuir lacé", "laced leather stock wrap"), "ligature": ("poignée ligaturée de fil", "wire-wrapped wrist"),
            "encoches": ("encoches sur la crosse", "notched stock"), "lunette": ("lunette", "scope"), "dragonne": ("dragonne", "lanyard"),
            "ligature_manche": ("manche entouré de cuir", "leather-wrapped handle")}
    for a in t.get("accessoires", []):
        fr.append(noms[a][0])
        en.append(noms[a][1])
    return {"fr": ", ".join(fr), "en": ", ".join(en)}


def ajuster_jeu(jeu, t):
    """Les réglages de jeu suivent les caractères de la variante."""
    j = dict(jeu)
    k = t.get("avant", (0, 1.0))[1]
    if j.get("a_feu") and j.get("portee_utile_m"):
        j["portee_utile_m"] = round(j["portee_utile_m"] * (k ** .5 if not t.get("scie") else .45), 1)
    if t.get("scie"):
        j["dispersion_multiplicateur"] = 1.8
        j["emplacement_roue"] = "poing"
    j["fiabilite_0_100"] = round(100 - 45 * max(0.0, t["usure"] - .2))
    prix = j["prix_dollars_1926"] * (1.35 - .75 * t["usure"]) * (1.25 if t.get("finition") == "nickelee" else 1)
    prix += {"lunette": 18, "bretelle": 1}.get("lunette", 0) if "lunette" in t.get("accessoires", []) else 0
    j["prix_dollars_1926"] = max(1, round(prix))
    return j
