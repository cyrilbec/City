"""Seconde série d'armes : textes, réglages, moments, sons et traits des variantes. Python pur.

Importer ce module complète `armes_fiches`, `armes_sons` et `armes_variantes` ; les formes sont dans `armes_plus.py`."""
import random

import armes_fiches as fiches
import armes_sons as sons
import armes_variantes as variantes

# ------------------------------------------------------------------ deux familles de plus
CATEGORIES = {
    "arme_d_hast": {
        "fr": "Outils à deux mains et armes d'hast", "en": "Two-handed tools and pole weapons", "mains": 2, "emplacement_roue": "epaule", "rangement": "en bandoulière dans le dos",
        "posture": "De trois quarts, pied gauche en avant, manche en travers du corps.",
        "poignee": "main droite près du bas du manche (origine), main gauche plus haut (os main_gauche)",
        "axe_poignee": [1, 0, 0],
        "animations_personnage": ["repos", "porter", "sortir", "ranger", "frappe_haute", "frappe_de_cote", "estoc", "parer", "travailler"]},
    "arme_de_trait": {
        "fr": "Arcs, arbalètes et frondes", "en": "Bows and slings", "mains": 2, "emplacement_roue": "epaule", "rangement": "dans le dos",
        "posture": "De profil, bras gauche tendu vers la cible, main droite à la joue.",
        "poignee": "main droite à la corde (origine), main gauche à la poignée (os main_gauche)",
        "axe_poignee": [1, 0, 0],
        "animations_personnage": ["repos", "porter", "sortir", "ranger", "encocher", "bander", "viser", "decocher"]},
}


def _f(cat, poids, usage, jeu, en, desc_en, fr, **plus):
    return dict(cat=cat, poids=poids, usage=usage, jeu=jeu, en=(en, desc_en), fr=fr, **plus)


# nom : (titre français, fiche)
# jeu : (dégâts 0-100, portée utile m, coups/min, capacité, munition, rayon du bruit m, prix en dollars de 1926)
ARMES = {
    # armes de poing
    "revolver_western": ("Revolver à simple action", _f("arme_de_poing", 1.1, "héritage de l'Ouest", (42, 25, 30, 6, ".45 long", 320, 18), "Single-action revolver",
                         "Grandfather's gun. Thumb the hammer back for every shot.", "Le revolver du grand-père. On arme le chien à chaque coup.", visee=((.022, 0, .066), (.228, 0, .066)))),
    "revolver_court": ("Revolver à canon court", _f("arme_de_poing", .7, "arme cachée", (30, 12, 60, 6, ".38", 300, 22), "Snub-nose revolver",
                       "Fits in a coat pocket. Detectives like it that way.", "Tient dans une poche de manteau. Les détectives l'aiment ainsi.", visee=((.019, 0, .062), (.11, 0, .0615)))),
    "revolver_lourd": ("Revolver d'ordonnance .45", _f("arme_de_poing", 1.2, "surplus de guerre", (48, 30, 45, 6, ".45", 330, 24), "Heavy service revolver",
                       "Army weight, with a ring for the lanyard.", "Le poids de l'armée, avec son anneau de dragonne.", visee=((.022, 0, .071), (.186, 0, .070)))),
    "pistolet_poche": ("Pistolet de gilet", _f("arme_de_poing", .4, "arme cachée", (22, 8, 90, 7, ".25", 220, 12), "Vest pocket pistol",
                       "No bigger than a cigarette case.", "Pas plus gros qu'un étui à cigarettes.", visee=((-.026, 0, .052), (.072, 0, .052)))),
    "pistolet_long": ("Pistolet à crosse-étui", _f("arme_de_poing", 1.5, "importé, rare", (46, 80, 100, 10, "7,63 mm", 350, 55), "Long pistol with holster stock",
                      "The wooden holster clips on and becomes a stock.", "L'étui de bois s'accroche et devient une crosse.", visee=((-.01, 0, .078), (.20, 0, .072)))),
    "lance_fusee": ("Pistolet lance-fusées", _f("arme_de_poing", .9, "surplus de guerre, marins", (25, 60, 8, 1, "fusée", 250, 6), "Flare pistol",
                    "Calls a boat at night on the river, or lights up a marsh.", "Appelle un bateau la nuit sur le fleuve, ou éclaire un marais.", visee=((-.01, 0, .066), (.11, 0, .066)))),
    "pistolet_percussion": ("Pistolet à percussion ancien", _f("arme_de_poing", 1.1, "relique de famille", (50, 12, 4, 1, "balle et poudre", 300, 30), "Old percussion pistol",
                            "A duelling relic from before the war between the states.", "Une relique de duel d'avant la guerre de Sécession.", visee=((.02, 0, .056), (.27, 0, .052)))),
    # armes d'épaule
    "carabine_22": ("Carabine de petite chasse .22", _f("arme_d_epaule", 2.1, "petit gibier", (22, 60, 20, 1, ".22", 250, 7), "Small-game .22 rifle",
                    "For squirrels and turtles. Quiet enough for a quiet man.", "Pour les écureuils et les tortues. Assez discrète.", visee=((.23, 0, .057), (.62, 0, .056)))),
    "fusil_poudre_noire": ("Long fusil à poudre noire", _f("arme_d_epaule", 4.0, "trappeurs, anciens", (80, 120, 3, 1, "balle et poudre", 600, 15), "Black powder long rifle",
                           "One ball, a cloud of smoke, then a long minute with the ramrod.", "Une balle, un nuage de fumée, puis une longue minute à la baguette.", visee=((.25, 0, .055), (.98, 0, .054)))),
    "fusil_un_coup": ("Fusil à un coup", _f("arme_d_epaule", 2.7, "fermes", (80, 30, 12, 1, "calibre 12", 600, 8), "Single-shot shotgun",
                      "The cheapest gun behind any farmhouse door.", "Le fusil le moins cher derrière la porte d'une ferme.", visee=((.10, 0, .050), (.80, 0, .047)))),
    "mousqueton": ("Mousqueton de cavalerie", _f("arme_d_epaule", 3.3, "surplus de guerre", (72, 200, 22, 5, ".30-06", 700, 26), "Cavalry carbine",
                   "The army rifle cut short for men on horseback.", "Le fusil de l'armée raccourci pour les cavaliers.", visee=((.03, 0, .068), (.52, 0, .065)))),
    "fusil_semi_auto": ("Fusil semi-automatique à dos bossu", _f("arme_d_epaule", 3.9, "chasse, contrebande", (82, 35, 110, 5, "calibre 12", 600, 55), "Humpback autoloading shotgun",
                        "Five shells as fast as your finger moves.", "Cinq cartouches aussi vite que le doigt.", visee=((.0, 0, .074), (.72, 0, .056)))),
    "carabine_semi_auto": ("Carabine de chasse semi-automatique", _f("arme_d_epaule", 3.4, "chasse", (58, 150, 100, 5, ".35", 550, 48), "Autoloading hunting rifle",
                           "A modern deer rifle for men in a hurry.", "La carabine moderne des chasseurs pressés.", visee=((.20, 0, .066), (.62, 0, .060)))),
    "fusil_antichar": ("Fusil antichar", _f("arme_d_epaule", 17.0, "trophée de guerre", (100, 500, 8, 1, "13 mm", 1200, 250), "Anti-tank rifle",
                       "Taken in the Argonne. Kicks like a mule and stops a truck.", "Pris en Argonne. Rue comme une mule et arrête un camion.", visee=((.20, 0, .116), (1.20, 0, .098)))),
    "fusil_mitrailleur_leger": ("Mitrailleuse légère à disque", _f("arme_d_epaule", 12.0, "guerre", (72, 300, 550, 47, ".30-06", 900, 300), "Pan-fed light machine gun",
                                "A fat barrel jacket and a disc on top.", "Un gros manchon et un disque sur le dessus.", visee=((-.02, 0, .150), (.80, 0, .140)))),
    "lance_flammes": ("Lance-flammes", _f("arme_d_epaule", 23.0, "guerre", (100, 25, 30, 8, "carburant", 120, 400), "Flamethrower",
                      "Two tanks on the back and a hose. Nobody comes near.", "Deux réservoirs dans le dos et un tuyau. Personne n'approche.", visee=((.0, 0, .07), (.55, 0, .06)))),
    "canardiere": ("Canardière de chasse au marché", _f("arme_de_position", 45.0, "chasse professionnelle, interdite depuis 1918", (100, 60, 2, 1, "grenaille en vrac", 2000, 120), "Punt gun",
                   "Lies along the bow of a pirogue and takes a whole raft of ducks.", "Couché à la proue d'une pirogue, il fauche tout un vol de canards.",
                   visee=((-.20, 0, .10), (1.90, 0, .09)), servants=1)),
    # lames
    "machette": ("Machette", _f("arme_blanche", .6, "débroussaillage", (45, 1.4, 65, None, None, 4, 2), "Machete", "Clears cane, vines and worse.", "Ouvre un passage dans la canne et les lianes.", tranchant=((.08, 0, -.02), (.52, 0, -.02)))),
    "couteau_boucher": ("Couteau de boucher", _f("arme_blanche", .3, "cuisine", (38, 1.0, 85, None, None, 3, 1), "Butcher knife", "Straight from the French Market.", "Tout droit du marché français.", tranchant=((.06, 0, -.03), (.28, 0, -.005)))),
    "couteau_depecer": ("Couteau à dépecer", _f("arme_blanche", .2, "trappeurs", (28, .9, 95, None, None, 2, 2), "Skinning knife", "A curved belly for hides and pelts.", "Un ventre courbe pour les peaux et les fourrures.", tranchant=((.055, 0, -.015), (.15, 0, .012)))),
    "couperet": ("Couperet", _f("arme_blanche", .8, "cuisine", (50, .9, 55, None, None, 4, 2), "Meat cleaver", "Goes through bone.", "Passe à travers l'os.", tranchant=((.07, 0, -.07), (.24, 0, -.065)))),
    "pic_a_glace": ("Pic à glace", _f("arme_blanche", .15, "quotidien", (30, .8, 120, None, None, 1, 1), "Ice pick", "Every icebox has one.", "Il y en a un près de chaque glacière.", tranchant=((.06, 0, 0), (.20, 0, 0)))),
    "canne_epee": ("Canne-épée", _f("arme_blanche", .7, "gentlemen", (48, 1.5, 70, None, None, 2, 18), "Sword cane", "A walking stick until it is not.", "Une canne, jusqu'au moment où elle n'en est plus une.", tranchant=((.10, 0, 0), (.74, 0, 0)))),
    "sabre_cavalerie": ("Sabre de cavalerie", _f("arme_blanche", 1.2, "relique militaire", (60, 1.7, 55, None, None, 4, 12), "Cavalry sabre", "Hung over a mantelpiece since the old war.", "Accroché au-dessus d'une cheminée depuis l'ancienne guerre.", tranchant=((.20, 0, -.02), (.90, 0, .045)))),
    "couteau_lancer": ("Couteau de lancer", _f("arme_blanche", .25, "forains", (35, 12, 40, None, None, 1, 2), "Throwing knife", "From a carnival act on the river.", "Sorti d'un numéro de foire sur le fleuve.", tranchant=((.06, 0, 0), (.17, 0, 0)))),
    "couteau_cran_arret": ("Couteau à cran d'arrêt", _f("arme_blanche", .15, "quartiers mal famés", (30, .8, 100, None, None, 2, 3), "Switchblade", "A click in a dark doorway.", "Un déclic sous un porche obscur.", tranchant=((.055, 0, -.006), (.135, 0, 0)))),
    "serpe": ("Serpe", _f("arme_blanche", .7, "travaux des champs", (44, 1.1, 60, None, None, 4, 1), "Billhook", "A hooked blade for pruning and cutting.", "Une lame crochue pour tailler et couper.", tranchant=((.14, 0, -.02), (.33, 0, .0)))),
    "tomahawk": ("Tomahawk de chasse", _f("arme_blanche", .7, "chasse", (50, 15, 45, None, None, 3, 4), "Hunting tomahawk", "Light enough to throw, heavy enough to matter.", "Assez léger pour être lancé, assez lourd pour compter.", tranchant=((.27, 0, -.085), (.34, 0, -.085)))),
    # outils et contondants
    "poing_americain": ("Coup-de-poing américain", _f("arme_contondante", .3, "bagarres", (25, .8, 100, None, None, 2, 2), "Brass knuckles", "Illegal in most parishes.", "Interdit dans la plupart des paroisses.", tranchant=((.02, 0, -.03), (.02, 0, .05)))),
    "assommoir": ("Assommoir en cuir plombé", _f("arme_contondante", .35, "police, voyous", (20, .9, 90, None, None, 1, 2), "Leather sap", "Quiet. That is the point.", "Silencieux. C'est tout l'intérêt.", tranchant=((.08, 0, 0), (.19, 0, 0)))),
    "batte_baseball": ("Batte de baseball", _f("arme_contondante", 1.0, "loisir", (38, 1.5, 55, None, None, 4, 2), "Baseball bat", "Sunday afternoons, mostly.", "Surtout les dimanches après-midi.", tranchant=((.35, 0, 0), (.74, 0, 0)))),
    "canne": ("Canne de marche", _f("arme_contondante", .6, "quotidien", (20, 1.5, 70, None, None, 2, 3), "Walking cane", "Respectable and solid.", "Respectable et solide.", tranchant=((.50, 0, 0), (.84, 0, 0)))),
    "bouteille_cassee": ("Bouteille cassée", _f("arme_contondante", .3, "bars clandestins", (25, .9, 90, None, None, 5, 0), "Broken bottle", "Last call at a speakeasy.", "La dernière tournée d'un bar clandestin.", tranchant=((.11, 0, -.02), (.19, 0, .02)))),
    "poele": ("Poêle en fonte", _f("arme_contondante", 2.2, "cuisine", (32, 1.0, 45, None, None, 8, 1), "Cast iron skillet", "Cornbread today, a headache tomorrow.", "Du pain de maïs aujourd'hui, une migraine demain.", tranchant=((.16, 0, 0), (.40, 0, 0)))),
    "marteau": ("Marteau de charpentier", _f("arme_contondante", .7, "chantiers", (35, 1.0, 70, None, None, 4, 1), "Claw hammer", "Drives nails and pulls them.", "Enfonce les clous et les arrache.", tranchant=((.24, 0, -.07), (.24, 0, .05)))),
    "cle_a_molette": ("Clé à molette", _f("arme_contondante", 1.4, "mécaniciens", (33, 1.1, 60, None, None, 4, 2), "Monkey wrench", "Every garage has a heavy one.", "Chaque garage en a une bien lourde.", tranchant=((.24, 0, 0), (.38, 0, 0)))),
    "pied_de_biche": ("Pied-de-biche", _f("arme_contondante", 1.8, "docks, cambrioleurs", (42, 1.3, 55, None, None, 5, 2), "Crowbar", "Opens crates and back doors.", "Ouvre les caisses et les portes de service.", tranchant=((.40, 0, 0), (.66, 0, .06)))),
    "masse_tranchee": ("Masse de tranchée", _f("arme_contondante", 1.1, "guerre", (52, 1.2, 55, None, None, 3, 4), "Trench mace", "A studded head on a short shaft, made in a dugout.", "Une tête cloutée sur un manche court, faite dans un abri.", tranchant=((.30, 0, 0), (.42, 0, 0)))),
    "chaine": ("Chaîne lourde", _f("arme_contondante", 2.0, "docks", (38, 1.6, 45, None, None, 6, 1), "Heavy chain", "Off a dock or a gate.", "Arrachée à un quai ou à un portail.", tranchant=((.45, 0, 0), (.85, 0, 0)))),
    "fouet": ("Fouet de charretier", _f("arme_contondante", .8, "charretiers", (18, 3.0, 40, None, None, 40, 3), "Teamster's whip", "Cracks over the mules along the levee.", "Claque au-dessus des mules le long de la levée.", tranchant=((1.3, 0, 0), (2.0, 0, 0)))),
    "pelle_tranchee": ("Pelle-bêche de tranchée", _f("arme_contondante", .8, "surplus de guerre", (46, 1.1, 60, None, None, 4, 2), "Entrenching spade", "Digs a foxhole, or ends a fight.", "Creuse un abri, ou met fin à une bagarre.", tranchant=((.30, 0, 0), (.46, 0, 0)))),
    # à deux mains
    "hache_abattage": ("Hache d'abattage", _f("arme_d_hast", 2.2, "bûcherons de cyprès", (75, 1.6, 32, None, None, 8, 3), "Felling axe", "Made for cypress trunks.", "Faite pour les troncs de cyprès.", tranchant=((.66, 0, -.16), (.76, 0, -.16)))),
    "pioche": ("Pioche", _f("arme_d_hast", 3.0, "terrassiers", (72, 1.5, 28, None, None, 8, 3), "Pickaxe", "Breaks levee clay and cobbles.", "Brise la glaise de la levée et les pavés.", tranchant=((.72, 0, -.28), (.72, 0, .24)))),
    "pelle": ("Pelle", _f("arme_d_hast", 2.0, "chantiers", (40, 1.6, 40, None, None, 8, 2), "Shovel", "Honest work, mostly.", "Un travail honnête, en général.", tranchant=((.80, 0, 0), (1.05, 0, 0)))),
    "fourche": ("Fourche à foin", _f("arme_d_hast", 1.8, "fermes", (55, 1.9, 40, None, None, 4, 2), "Pitchfork", "Three tines and a long reach.", "Trois dents et une longue allonge.", tranchant=((.95, 0, 0), (1.28, 0, 0)))),
    "faux": ("Faux", _f("arme_d_hast", 2.4, "fauchage", (70, 1.9, 25, None, None, 4, 3), "Scythe", "Older than the farm itself.", "Plus vieille que la ferme.", tranchant=((1.48, 0, -.05), (1.34, 0, -.55)))),
    "masse": ("Masse", _f("arme_d_hast", 5.0, "chemins de fer", (80, 1.4, 24, None, None, 10, 3), "Sledgehammer", "Drives spikes into the line.", "Enfonce les crampons sur la voie.", tranchant=((.66, 0, -.09), (.66, 0, .09)))),
    "rame": ("Rame de pirogue", _f("arme_d_hast", 1.6, "bayou", (35, 1.8, 35, None, None, 5, 2), "Pirogue paddle", "Cypress, worn smooth by the hands.", "En cyprès, poli par les mains.", tranchant=((.85, 0, 0), (1.25, 0, 0)))),
    "gaffe": ("Gaffe de batelier", _f("arme_d_hast", 2.1, "docks et fleuve", (45, 2.2, 35, None, None, 4, 2), "Boat hook", "Pulls in lines, logs and whatever floats by.", "Ramène les amarres, les troncs et tout ce qui dérive.", tranchant=((1.40, 0, 0), (1.55, 0, -.09)))),
    "lance": ("Épieu de chasse", _f("arme_d_hast", 1.5, "sanglier", (60, 2.1, 40, None, None, 3, 3), "Boar spear", "Keeps a wild hog at arm's length, and further.", "Tient un sanglier à distance.", tranchant=((1.25, 0, 0), (1.50, 0, 0)))),
    "harpon": ("Harpon à alligator", _f("arme_d_hast", 2.3, "chasseurs d'alligators", (65, 6.0, 20, None, None, 3, 5), "Alligator harpoon", "Barbed iron and a coil of line.", "Un fer barbelé et une glène de ligne.", tranchant=((1.35, 0, 0), (1.62, 0, 0)))),
    "foene": ("Foëne à grenouilles", _f("arme_d_hast", .9, "pêche de nuit", (25, 1.9, 60, None, None, 2, 1), "Frog gig", "A lantern, a quiet step and supper.", "Une lanterne, un pas léger et le dîner.", tranchant=((1.33, 0, 0), (1.45, 0, 0)))),
    # trait
    "arc": ("Arc de chasse en if", _f("arme_de_trait", .7, "chasse silencieuse", (45, 35, 10, 1, "flèche", 8, 6), "Hunting longbow", "No bang, no game warden.", "Ni détonation, ni garde-chasse.")),
    "fleche": ("Flèche de chasse", _f("arme_de_trait", .05, "munition de l'arc", (45, 35, 10, None, None, 4, 0), "Hunting arrow", "Feathered, with a steel head.", "Empennée, à pointe d'acier.", tranchant=((.66, 0, 0), (.72, 0, 0)))),
    "arbalete": ("Arbalète artisanale", _f("arme_de_trait", 3.2, "braconnage", (60, 40, 4, 1, "carreau", 15, 14), "Homemade crossbow", "Built in a shed from a truck spring.", "Bricolée dans un hangar avec un ressort de camion.")),
    "lance_pierre": ("Lance-pierre", _f("arme_de_trait", .2, "petit gibier", (10, 15, 30, 1, "caillou", 10, 0), "Slingshot", "A forked branch and a strip of inner tube.", "Une fourche de bois et une lanière de chambre à air.")),
    # explosifs
    "dynamite": ("Bâton de dynamite", _f("explosif", .2, "carrières", (90, 15, 8, 1, "bâton", 900, 1), "Stick of dynamite", "From the quarry, or from the levee crew.", "De la carrière, ou des ouvriers de la levée.", meche_s=5.0)),
    "paquet_dynamite": ("Paquet de dynamite", _f("explosif", 1.2, "carrières, sabotage", (100, 8, 4, 1, "paquet", 1500, 6), "Dynamite bundle", "Seven sticks tied with cord.", "Sept bâtons liés d'une corde.", meche_s=6.0)),
    "bouteille_incendiaire": ("Bouteille incendiaire", _f("explosif", .9, "émeutes, contrebande", (60, 15, 8, 1, "bouteille", 60, 0), "Fire bottle", "A rag in a bottle of bad liquor.", "Un chiffon dans une bouteille de mauvais alcool.", meche_s=0.0)),
}

# ------------------------------------------------------------------ moments utiles des animations (images à 30/s)
_DEPLOYER = (False, [(14, "bipied_ouvert", "bipied")], [("gauche", "bipied", 0, 14)])
_RECHARGE_BARILLET = (False, [(8, "barillet_sorti", "barillet_ouvre"), (14, "douilles_ejectees", "douilles_sol"), (30, "cartouches_en_place", "cartouches"), (54, "pret", "barillet_ferme")],
                      [("gauche", "bascule", 0, 8), ("gauche", "barillet", 12, 40), ("gauche", "bascule", 44, 54)])
_BASCULE = (False, [(10, "canon_ouvert", "bascule_ouvre"), (21, "cartouche_en_place", "cartouches"), (42, "pret", "bascule_ferme")], [("gauche", "canons", 0, 42)])
_LAME_PLIANTE = {"ouvrir": (False, [(8, "lame_ouverte", "clic_lame")], [("droite", "lame", 0, 8)]), "fermer": (False, [(14, "lame_fermee", "clic_lame")], [("gauche", "lame", 0, 14)])}


def _tir(son, image=3, boucle=False):
    return (boucle, [(image, "coup", son)], [])


def _verrou(son):
    return {"tir": _tir(son, 2), "rearmer": fiches._VERROU["rearmer"]}


MOMENTS = {
    "revolver_western": {"tir": _tir("tir_revolver_western", 4), "armer": (False, [(8, "chien_arme", "chien_arme")], [("droite", "chien", 0, 8)]),
                         "recharger": (False, [(8, "portiere_ouverte", "barillet_ouvre"), (30, "douilles_ejectees", "douilles_sol"), (60, "cartouches_en_place", "cartouches"), (72, "pret", "barillet_ferme")],
                                       [("gauche", "porte", 0, 8), ("gauche", "barillet", 10, 62), ("gauche", "porte", 64, 72)])},
    "revolver_court": {"tir": _tir("tir_revolver_court", 4), "recharger": _RECHARGE_BARILLET},
    "revolver_lourd": {"tir": _tir("tir_revolver_lourd", 4), "recharger": _RECHARGE_BARILLET},
    "pistolet_poche": {"tir": _tir("tir_pistolet_poche", 1), "recharger": (False, [(8, "chargeur_sorti", "chargeur_sort"), (36, "chargeur_en_place", "chargeur_entre"), (43, "culasse_arriere", "culasse"), (48, "pret", None)],
                                                                             [("gauche", "chargeur", 0, 36), ("gauche", "culasse", 38, 48)])},
    "pistolet_long": {"tir": _tir("tir_pistolet_long", 1), "recharger": (False, [(8, "culasse_ouverte", "culasse"), (30, "cartouches_en_place", "cartouches"), (44, "pret", "culasse")],
                                                                           [("gauche", "culasse", 0, 8), ("gauche", "culasse", 36, 44)])},
    "lance_fusee": {"tir": _tir("tir_lance_fusee", 3), "recharger": _BASCULE},
    "pistolet_percussion": {"tir": _tir("tir_pistolet_percussion", 4), "armer": (False, [(8, "chien_arme", "chien_arme")], [("droite", "chien", 0, 8)]),
                            "recharger": (False, [(20, "poudre_et_balle", "cartouches"), (60, "bourrage", "baguette"), (90, "pret", "amorce")], [("gauche", "baguette", 30, 75)])},
    "carabine_22": _verrou("tir_carabine_22"),
    "mousqueton": _verrou("tir_mousqueton"),
    "fusil_poudre_noire": {"tir": _tir("tir_fusil_poudre_noire", 4), "armer": (False, [(8, "chien_arme", "chien_arme")], [("droite", "chien", 0, 8)]),
                           "recharger": (False, [(30, "poudre_et_balle", "cartouches"), (100, "bourrage", "baguette"), (140, "pret", "amorce")], [("droite", "baguette", 40, 120)])},
    "fusil_un_coup": {"tir": _tir("tir_fusil_un_coup", 2), "recharger": _BASCULE},
    "fusil_semi_auto": {"tir": _tir("tir_fusil_semi_auto", 1), "recharger": (False, [(12, "cartouche_1", "cartouches"), (36, "cartouche_3", "cartouches"), (60, "culasse_fermee", "culasse")], [("gauche", "culasse", 50, 60)])},
    "carabine_semi_auto": {"tir": _tir("tir_carabine_semi_auto", 1), "recharger": (False, [(8, "chargeur_sorti", "chargeur_sort"), (32, "chargeur_en_place", "chargeur_entre"), (42, "arme_armee", "culasse")],
                                                                                   [("gauche", "chargeur", 0, 32), ("gauche", "culasse", 34, 42)])},
    "fusil_antichar": {"tir": _tir("tir_fusil_antichar", 2), "rearmer": fiches._VERROU["rearmer"], "deployer": _DEPLOYER},
    "fusil_mitrailleur_leger": {"tir": _tir("tir_fusil_mitrailleur_leger", 1, True), "deployer": _DEPLOYER,
                                "recharger": (False, [(14, "disque_retire", "chargeur_sort"), (44, "disque_pose", "chargeur_entre"), (56, "arme_armee", "culasse")],
                                              [("gauche", "chargeur", 0, 44), ("droite", "armement", 46, 56)])},
    "lance_flammes": {"tir": (True, [(1, "jet", "tir_lance_flammes")], [("droite", "detente", 0, 30)])},
    "canardiere": {"tir": (False, [(1, "coup", "tir_canardiere"), (30, "recul_fini", None)], []),
                   "recharger": (False, [(10, "culasse_ouverte", "verrou_ouvre"), (40, "charge_en_place", "cartouches"), (60, "pret", "verrou_ferme")], [("droite", "culasse", 0, 60)])},
    "canne_epee": {"degainer": (False, [(6, "lame_sortie", "lame_glisse")], [("gauche", "fourreau", 0, 16)]), "rengainer": (False, [(16, "lame_rentree", "lame_glisse")], [("gauche", "fourreau", 0, 16)])},
    "couteau_cran_arret": _LAME_PLIANTE,
    "chaine": {"balancer": (True, [(1, "sifflement", "chaine_balance")], [])},
    "fouet": {"claquer": (False, [(14, "claquement", "claquement_fouet")], []), "lover": (False, [], [("gauche", "laniere_6", 0, 18)])},
    "arc": {"bander": (False, [(1, "corde_tendue", "corde_tendue")], [("droite", "encoche", 0, 24)]), "tirer": (False, [(1, "decoche", "tir_arc")], []),
            "detendre": (False, [], [("droite", "encoche", 0, 24)])},
    "arbalete": {"armer": (False, [(30, "corde_accrochee", "corde_arbalete")], [("droite", "encoche", 0, 30)]), "tirer": (False, [(1, "decoche", "tir_arbalete")], []),
                 "encocher": (False, [(12, "carreau_pose", None)], [("droite", "carreau", 0, 14)])},
    "lance_pierre": {"bander": (False, [(1, "elastique_tendu", "elastique_tendu")], [("droite", "poche", 0, 20)]), "tirer": (False, [(1, "lache", "tir_lance_pierre")], []),
                     "detendre": (False, [], [("droite", "poche", 0, 20)])},
    "dynamite": {"bruler": (False, [(1, "meche_allumee", "meche")], [])},
    "paquet_dynamite": {"bruler": (False, [(1, "meche_allumee", "meche")], [])},
}

ROLES = {
    "porte": ("portière de chargement", "loading gate"), "baguette": ("baguette", "ramrod"), "fourreau": ("fût de canne, fourreau de la lame", "cane shaft scabbard"),
    "disque": ("disque", "pan magazine"), "reservoir": ("réservoirs dorsaux (à suivre avec le dos)", "back tanks"), "encoche": ("point de la corde tiré par la main", "nocking point"),
    "branche_haute": ("branche haute", "upper limb"), "branche_basse": ("branche basse", "lower limb"), "corde_haute": ("moitié haute de la corde", "upper string"),
    "corde_basse": ("moitié basse de la corde", "lower string"), "branche_g": ("branche gauche", "left limb"), "branche_d": ("branche droite", "right limb"),
    "corde_g": ("corde gauche", "left string"), "corde_d": ("corde droite", "right string"), "poche": ("poche à projectile", "pouch"),
    "elastique_g": ("élastique gauche", "left band"), "elastique_d": ("élastique droit", "right band"), "meche": ("mèche", "fuse"), "carreau": ("carreau (disparaît au tir : le jeu lance le projectile)", "bolt (hidden on release: spawn the projectile)"),
    **{f"maillon_{i}": (f"tronçon de chaîne {i}", f"chain section {i}") for i in range(1, 9)},
    **{f"laniere_{i}": (f"tronçon de lanière {i}", f"thong section {i}") for i in range(1, 13)},
}

# ------------------------------------------------------------------ sons
NOMS = {
    "revolver_western": ("an old .45 single-action frontier revolver", "vieux revolver .45"), "revolver_court": ("a short-barrelled .38 pocket revolver", "revolver à canon court"),
    "revolver_lourd": ("a heavy .45 army revolver", "gros revolver .45"), "pistolet_poche": ("a tiny .25 calibre vest pocket pistol", "petit pistolet .25"),
    "pistolet_long": ("a long-barrelled 7.63 mm self-loading pistol", "pistolet long 7,63"), "lance_fusee": ("a brass flare pistol", "pistolet lance-fusées"),
    "pistolet_percussion": ("an antique black powder percussion pistol", "pistolet à percussion"), "carabine_22": ("a light .22 small-game rifle", "carabine .22"),
    "fusil_poudre_noire": ("a long black powder muzzle-loading rifle", "long fusil à poudre noire"), "fusil_un_coup": ("a cheap single-shot break-action shotgun", "fusil à un coup"),
    "mousqueton": ("a short .30-06 cavalry carbine", "mousqueton"), "fusil_semi_auto": ("a 12 gauge recoil-operated autoloading shotgun", "fusil semi-automatique"),
    "carabine_semi_auto": ("a .35 calibre autoloading hunting rifle", "carabine semi-automatique"), "fusil_antichar": ("a huge 13 mm anti-tank rifle", "fusil antichar"),
    "fusil_mitrailleur_leger": ("a pan-fed .30-06 light machine gun", "mitrailleuse légère à disque"), "lance_flammes": ("a military flamethrower", "lance-flammes"),
    "canardiere": ("an enormous market-hunting punt gun", "canardière"),
    "machette": ("a long thin machete", "machette"), "couteau_boucher": ("a large butcher knife", "couteau de boucher"), "couteau_depecer": ("a small curved skinning knife", "couteau à dépecer"),
    "couperet": ("a heavy meat cleaver", "couperet"), "pic_a_glace": ("a steel ice pick", "pic à glace"), "canne_epee": ("a thin sword drawn from a walking cane", "canne-épée"),
    "sabre_cavalerie": ("a long cavalry sabre", "sabre de cavalerie"), "couteau_lancer": ("a balanced all-steel throwing knife", "couteau de lancer"),
    "couteau_cran_arret": ("a spring switchblade knife", "couteau à cran d'arrêt"), "serpe": ("a hooked billhook", "serpe"), "tomahawk": ("a light hunting tomahawk", "tomahawk"),
    "poing_americain": ("a set of brass knuckles", "coup-de-poing américain"), "assommoir": ("a lead-filled leather sap", "assommoir"), "batte_baseball": ("a wooden baseball bat", "batte de baseball"),
    "canne": ("a hardwood walking cane", "canne"), "bouteille_cassee": ("a broken glass bottle", "bouteille cassée"), "poele": ("a heavy cast iron skillet", "poêle en fonte"),
    "marteau": ("a claw hammer", "marteau"), "cle_a_molette": ("a heavy iron wrench", "clé à molette"), "pied_de_biche": ("a long steel crowbar", "pied-de-biche"),
    "masse_tranchee": ("a studded trench mace", "masse de tranchée"), "chaine": ("a heavy iron chain", "chaîne"), "fouet": ("a long plaited leather whip", "fouet"),
    "pelle_tranchee": ("a short steel entrenching spade", "pelle-bêche"), "hache_abattage": ("a heavy felling axe", "hache d'abattage"), "pioche": ("an iron pickaxe", "pioche"),
    "pelle": ("a long-handled steel shovel", "pelle"), "fourche": ("a three-tine pitchfork", "fourche"), "faux": ("a long scythe", "faux"), "masse": ("a sledgehammer", "masse"),
    "rame": ("a wooden paddle", "rame"), "gaffe": ("an iron-tipped boat hook", "gaffe"), "lance": ("a boar spear", "épieu"), "harpon": ("a barbed harpoon with rope", "harpon"),
    "foene": ("a light frog gig on a cane pole", "foëne"), "arc": ("a wooden longbow", "arc"), "fleche": ("a wooden hunting arrow", "flèche"), "arbalete": ("a heavy homemade crossbow", "arbalète"),
    "lance_pierre": ("a wooden slingshot with rubber bands", "lance-pierre"), "dynamite": ("a stick of dynamite with a fuse", "bâton de dynamite"),
    "paquet_dynamite": ("a tied bundle of dynamite sticks", "paquet de dynamite"), "bouteille_incendiaire": ("a glass bottle full of liquid with a cloth rag", "bouteille incendiaire"),
}
TIRS = {
    "revolver_western": (3.0, "one single old-fashioned heavy revolver shot, deep hollow boom with smoke and echo", "détonation grave à l'ancienne"),
    "revolver_court": (2.5, "one single short revolver shot, very sharp loud pop with a harsh edge", "claquement sec et agressif"),
    "revolver_lourd": (3.0, "one single heavy revolver shot, deep powerful bang with a short echo", "grosse détonation grave"),
    "pistolet_poche": (2.0, "one single tiny pistol shot, small dry snap", "petit claquement sec"),
    "pistolet_long": (3.0, "one single fast high-velocity pistol shot, piercing crack with a quick echo", "claquement perçant"),
    "lance_fusee": (3.5, "a flare pistol firing, hollow thump followed by a long burning hiss rising into the sky", "coup creux puis sifflement de la fusée"),
    "pistolet_percussion": (3.0, "one black powder pistol shot, percussion cap snap then a soft heavy boom and hiss of smoke", "amorce puis détonation sourde"),
    "carabine_22": (2.5, "one single .22 rifle shot, light thin crack with a short outdoor echo", "petit claquement léger"),
    "fusil_poudre_noire": (4.0, "one black powder rifle shot, percussion snap then a deep rolling boom and long echo", "amorce puis grondement profond"),
    "fusil_un_coup": (3.5, "one single shotgun blast, loud rough boom with echo", "détonation brute"),
    "mousqueton": (4.0, "one single short military rifle shot, very loud sharp crack and long echo", "claquement très fort, long écho"),
    "fusil_semi_auto": (3.0, "one single shotgun blast followed by the heavy clank of the action cycling", "détonation puis claquement de la culasse"),
    "carabine_semi_auto": (3.5, "one single hunting rifle shot with a quick metallic action cycling and echo", "claquement et mécanisme"),
    "fusil_antichar": (5.0, "one single enormous anti-materiel rifle shot, tremendous concussive crack with deep boom and very long echo", "détonation énorme, très long écho"),
    "fusil_mitrailleur_leger": (4.0, "a burst of light machine gun fire, about twenty rapid hard shots at nine shots per second", "rafale dense et régulière"),
    "lance_flammes": (5.0, "a flamethrower spraying, pressurised liquid jet igniting into a continuous roaring fire", "jet qui rugit et s'embrase"),
    "canardiere": (5.0, "one single gigantic shotgun blast over open water, cannon-like boom with a huge echo and birds taking flight", "coup de canon sur l'eau, les oiseaux s'envolent"),
    "arc": (1.5, "a longbow releasing an arrow, deep string twang and a fast whoosh", "la corde claque, la flèche siffle"),
    "arbalete": (1.5, "a heavy crossbow firing, hard wooden thwack of the string and a bolt whoosh", "claquement lourd de la corde"),
    "lance_pierre": (1.0, "a slingshot releasing, rubber snap and a small stone whizzing away", "claquement d'élastique"),
}
NON_FEU = {"arc", "arbalete", "lance_pierre"}
EN_RAFALE = {"fusil_mitrailleur_leger", "lance_flammes"}
MECANIQUES = {
    "chien_arme": (.8, "a gun hammer being thumbed back with two distinct metal clicks", "le chien s'arme en deux déclics"),
    "baguette": (2.5, "a steel ramrod sliding down a long gun barrel and tamping twice", "la baguette bourre le canon"),
    "amorce": (1.0, "a tiny percussion cap pressed onto a metal nipple, small fingers on metal clicks", "on pose l'amorce"),
    "lame_glisse": (1.2, "a thin steel blade sliding smoothly out of a wooden tube with a soft metallic ring", "la lame glisse hors du fût"),
    "chaine_balance": (2.0, "a heavy iron chain swung in circles, links clinking and whooshing", "la chaîne tournoie et tinte"),
    "claquement_fouet": (1.5, "one loud bullwhip crack after a short swish", "le fouet claque"),
    "corde_tendue": (1.5, "a wooden bow being drawn slowly, creaking wood and stretching string", "le bois grince, la corde se tend"),
    "corde_arbalete": (2.0, "a crossbow string dragged back and latched, creaking wood and a solid click", "la corde s'accroche"),
    "elastique_tendu": (1.0, "rubber bands being stretched, soft creak", "l'élastique s'étire"),
    "meche": (5.0, "a burning fuse hissing and spitting sparks, steady sizzle", "la mèche grésille"),
}
# sons propres à une arme : remplacent ceux de sa famille
PROPRES = {
    "chaine": {"coup_dans_le_vide": (1.2, "a heavy chain lashing through the air, rattling whoosh", "la chaîne fend l'air"), "impact_bois": (1.2, "a heavy chain slamming onto a wooden crate, rattling crack", "la chaîne claque sur le bois")},
    "bouteille_cassee": {"impact_bois": (1.0, "broken glass striking wood, sharp clink and crunch", "le verre crisse"), "brise": (1.5, "a glass bottle smashing on a bar counter, shards falling", "la bouteille se brise")},
    "poele": {"impact_bois": (1.5, "a cast iron pan hitting wood, loud dull clang with short ring", "la poêle sonne"), "impact_metal": (1.5, "a cast iron pan hitting metal, loud ringing clang", "gros coup de gong")},
    "pelle": {"creuser": (2.0, "a shovel digging into wet soil, scrape and thud", "la pelle mord la terre"), "impact_metal": (1.5, "a shovel blade hitting stone, ringing scrape", "la lame sonne sur la pierre")},
    "pioche": {"creuser": (2.0, "a pickaxe striking hard stony earth, sharp clink and crumbling", "la pioche attaque la terre dure")},
    "hache_abattage": {"abattre": (1.5, "a heavy axe biting deep into a tree trunk, resonant chop", "la hache entame le tronc")},
    "faux": {"faucher": (1.5, "a scythe sweeping through tall grass, long silky swish", "la faux couche l'herbe")},
    "rame": {"pagayer": (2.0, "a wooden paddle pulling through calm swamp water, soft splash and drips", "la rame fend l'eau")},
    "harpon": {"impact_eau": (1.5, "a harpoon plunging into water with a heavy splash and rope running out", "le harpon plonge, la ligne file")},
    "foene": {"impact_eau": (1.0, "a light spear stabbing shallow water, quick small splash", "petit plouf vif")},
    "fleche": {"sifflement": (1.0, "an arrow flying past, short hissing whoosh", "la flèche siffle"), "impact_bois": (.8, "an arrow thunking into a wooden post and quivering", "la flèche se plante et vibre")},
    "couteau_lancer": {"sifflement": (1.0, "a thrown knife spinning through the air, rapid fluttering whoosh", "le couteau tournoie"), "impact_bois": (.8, "a thrown knife sticking into a plank, solid thunk", "le couteau se plante")},
    "tomahawk": {"sifflement": (1.0, "a thrown hatchet spinning through the air, heavy fluttering whoosh", "la hachette tournoie")},
    "dynamite": {"explosion": (5.0, "one stick of dynamite exploding, violent deep blast, rocks and dirt raining down", "forte explosion, pierres qui retombent")},
    "paquet_dynamite": {"explosion": (7.0, "a large dynamite charge exploding, enormous ground-shaking blast and falling debris", "explosion énorme")},
    "bouteille_incendiaire": {"explosion": (4.0, "a glass bottle smashing and liquid bursting into flames with a loud whoosh", "le verre casse, tout s'enflamme"), "meche": (3.0, "a burning cloth rag flickering and crackling", "le chiffon brûle")},
    "arbalete": {}, "arc": {},
}

# ------------------------------------------------------------------ variantes
AVANT = {"revolver_western": (.072, .75, 1.20), "revolver_court": (.072, .9, 1.1), "revolver_lourd": (.082, .8, 1.25), "pistolet_percussion": (.10, .8, 1.15),
         "carabine_22": (.45, .85, 1.1), "fusil_poudre_noire": (.55, .85, 1.1), "fusil_un_coup": (.40, .8, 1.08), "carabine_semi_auto": (.45, .85, 1.1),
         "machette": (.08, .8, 1.15), "couteau_boucher": (.06, .8, 1.25), "couteau_depecer": (.055, .85, 1.25), "couperet": (.07, .9, 1.15), "pic_a_glace": (.06, .8, 1.25),
         "sabre_cavalerie": (.09, .9, 1.08), "serpe": (.08, .85, 1.15), "couteau_lancer": (.05, .9, 1.15), "tomahawk": (.05, .85, 1.2), "batte_baseball": (.15, .85, 1.08),
         "canne": (.20, .92, 1.08), "pied_de_biche": (.20, .75, 1.3), "marteau": (.05, .85, 1.25), "masse_tranchee": (.05, .85, 1.2), "pelle_tranchee": (.05, .85, 1.2),
         "hache_abattage": (.50, .85, 1.12), "pioche": (.50, .9, 1.1), "pelle": (.55, .85, 1.12), "fourche": (.55, .85, 1.1), "masse": (.45, .85, 1.15), "rame": (.60, .85, 1.12),
         "gaffe": (.60, .85, 1.2), "lance": (.65, .85, 1.15), "harpon": (.65, .85, 1.15), "foene": (.65, .9, 1.2)}
BRETELLES = {"carabine_22": ((-.20, -.085), (.34, -.004)), "fusil_poudre_noire": ((-.24, -.12), (.60, -.006)), "fusil_un_coup": ((-.24, -.115), (.38, .0)),
             "mousqueton": ((-.22, -.110), (.40, -.022)), "fusil_semi_auto": ((-.24, -.115), (.42, -.01)), "carabine_semi_auto": ((-.23, -.11), (.40, -.01))}
SANS_CROSSE = {"lance_flammes", "fusil_mitrailleur_leger", "fusil_antichar"}
MANCHES = {"machette", "couteau_boucher", "couteau_depecer", "couperet", "serpe", "tomahawk"}
# manches qu'on peut entourer de cuir : (de, à) en x
LIGATURES = {"machette": (-.050, .040), "tomahawk": (-.055, .010), "marteau": (-.050, .030), "batte_baseball": (-.060, .060), "hache_abattage": (-.060, .020),
             "pioche": (-.060, .010), "masse": (-.060, .010), "lance": (-.040, .060), "pied_de_biche": (-.040, .070), "masse_tranchee": (-.060, .010)}


def _traits(nom, cat, graine, _origine=variantes.traits):
    t = _origine(nom, cat, graine)
    if not graine or nom not in ARMES:
        return t
    g = random.Random(f"plus:{nom}:{graine}")
    if nom in SANS_CROSSE:
        t["accessoires"] = [a for a in t["accessoires"] if a == "bretelle"]
    if nom in MANCHES:
        t["manche"] = g.choice(["origine", "os", "corne", "bois"])
    if nom in LIGATURES and g.random() < .30:
        t["accessoires"].append("ligature_manche")
    return t


def _sons_arme(nom, categorie, traits, evenements, _origine=sons.sons_arme):
    if nom not in ARMES:
        return _origine(nom, categorie, traits, evenements)
    base = {"arme_d_hast": "arme_blanche" if nom in ("faux", "fourche", "lance", "harpon", "foene", "hache_abattage", "gaffe") else "arme_contondante",
            "arme_de_trait": "arme_blanche" if nom == "fleche" else "arme_d_epaule"}.get(categorie, categorie)
    r = _origine(nom, base, traits, evenements)
    if nom in NON_FEU:
        r.pop("tir_lointain", None)
        r.pop("percussion_a_vide", None)
    for e in r.values():
        if nom in EN_RAFALE and e["id"].startswith("tir_") and not e["id"].startswith("tir_lointain"):
            e["boucle"] = True
    en, fr_nom = NOMS[nom]
    for e, (d, t, f) in PROPRES.get(nom, {}).items():
        r[e] = sons._son(f"{e}_{nom}", d, f"{sons._majuscule(t)}, made by {en}", f"{sons._majuscule(fr_nom)} : {f}.")
    if categorie == "explosif":
        r.pop("rebond", None) if nom == "bouteille_incendiaire" else None
    return r


def installer():
    if "machette" in fiches.FICHES:
        return
    fiches.CATEGORIES.update(CATEGORIES)
    fiches.FICHES.update({n: f for n, (_, f) in ARMES.items()})
    fiches.MOMENTS.update(MOMENTS)
    fiches.ROLES.update(ROLES)
    sons.NOMS.update(NOMS)
    sons.TIRS.update(TIRS)
    sons.MECANIQUES.update(MECANIQUES)
    sons.sons_arme = _sons_arme
    variantes.AVANT.update(AVANT)
    variantes.BRETELLES.update(BRETELLES)
    variantes.LAMES.update({"machette": -.015, "couteau_boucher": -.010, "couteau_depecer": .0, "serpe": .0, "couteau_lancer": .0})
    variantes.traits = _traits


installer()
