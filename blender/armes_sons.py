"""Descriptions des sons des armes, pour le générateur local MOSS-SoundEffect (`tools/armes_sons_ia.py`). Python pur.

Deux variantes qui sonnent pareil partagent le même identifiant : on ne génère chaque son qu'une fois."""

SUFFIXE = ", close microphone, natural field recording, high fidelity, no voices, no music"
NEGATIF = "human voice, speech, talking, singing, music, melody, hiss, static, white noise, distortion, clipping, low quality, synthetic, electronic, video game, sci-fi"

# nom en clair de chaque arme, tel que le modèle sonore le comprend
NOMS = {
    "revolver": ("a .38 calibre six-shot service revolver", "revolver .38"),
    "pistolet": ("a heavy .45 calibre semi-automatic pistol", "pistolet .45"),
    "derringer": ("a tiny two-barrel pocket derringer", "petit pistolet de poche"),
    "carabine_levier": ("a .30-30 lever-action hunting carbine", "carabine à levier .30-30"),
    "fusil_verrou": ("a .30-06 bolt-action rifle", "fusil à verrou .30-06"),
    "fusil_deux_coups": ("a 12 gauge side-by-side double-barrel shotgun", "fusil de chasse calibre 12"),
    "fusil_pompe": ("a 12 gauge pump-action shotgun", "fusil à pompe calibre 12"),
    "mitraillette": ("a .45 calibre drum-fed 1920s submachine gun", "mitraillette à tambour"),
    "fusil_enfield": ("a military surplus .30-06 bolt-action rifle", "fusil de guerre"),
    "fusil_lunette": ("a .30-06 scoped marksman rifle", "fusil à lunette"),
    "fusil_tranchee": ("a 12 gauge military trench shotgun", "fusil de tranchée"),
    "fusil_mitrailleur": ("a heavy .30-06 automatic rifle of the First World War", "fusil-mitrailleur"),
    "couteau_chasse": ("a fixed-blade hunting knife with a leather grip", "couteau de chasse"),
    "canif": ("a small folding pocket knife", "canif"),
    "rasoir": ("a straight razor", "rasoir coupe-chou"),
    "couteau_tranchee": ("a trench knife with a brass knuckle grip", "couteau de tranchée"),
    "coupe_canne": ("a long heavy sugar cane knife", "coupe-coupe"),
    "baionnette": ("a long sword bayonet", "baïonnette"),
    "hachette": ("a small wood-handled hatchet", "hachette"),
    "matraque": ("a turned wooden police club", "matraque"),
    "grenade": ("a cast-iron hand grenade", "grenade"),
    "mitrailleuse": ("a water-cooled .30-06 heavy machine gun on a tripod", "mitrailleuse sur trépied"),
    "mortier": ("a small trench mortar", "mortier de tranchée"),
    "canon_campagne": ("a 75 millimetre field gun", "canon de 75"),
}

# événement : (durée, texte anglais, description française)
TIRS = {
    "revolver": (2.5, "one single gunshot, short sharp crack with a tight punchy body and a brief outdoor echo", "un coup sec et claquant"),
    "pistolet": (2.5, "one single gunshot, loud flat bang with a deep punch, followed by the slide snapping back and forth", "détonation grave et pleine, culasse qui claque"),
    "derringer": (2.0, "one single small gunshot, thin snappy pop with very little bass", "petit claquement mince"),
    "carabine_levier": (3.5, "one single rifle shot, hard crack with a rounded boom rolling across a wetland", "claquement puis grondement qui roule"),
    "fusil_verrou": (4.0, "one single high-powered rifle shot, violent supersonic crack and a long rolling echo from distant hills", "claquement violent, long écho"),
    "fusil_enfield": (4.0, "one single military rifle shot, hard metallic crack and a long rolling echo", "claquement métallique, long écho"),
    "fusil_lunette": (4.5, "one single marksman rifle shot, very sharp crack followed by a very long distant echo", "claquement net, très long écho"),
    "fusil_deux_coups": (3.5, "one single shotgun blast, huge deep booming bang with heavy bass and a short echo", "énorme détonation grave"),
    "fusil_pompe": (3.0, "one single shotgun blast, thick powerful boom with a hard attack", "détonation épaisse et brutale"),
    "fusil_tranchee": (3.0, "one single shotgun blast in an open field, thick aggressive boom", "détonation épaisse et agressive"),
    "mitraillette": (3.0, "one short burst of automatic fire, about eight rapid heavy thudding shots at ten shots per second", "courte rafale sourde et rapide"),
    "fusil_mitrailleur": (3.0, "one short burst of automatic rifle fire, six loud cracking shots at nine shots per second", "courte rafale de fusil"),
    "mitrailleuse": (5.0, "a sustained burst of heavy machine gun fire, steady mechanical hammering at seven and a half shots per second", "longue rafale régulière et martelée"),
    "mortier": (3.0, "one mortar round being fired, hollow metallic thump from a steel tube", "coup sourd et creux sortant du tube"),
    "canon_campagne": (6.0, "one single artillery shot, enormous concussive boom shaking the ground, long rumbling echo and settling debris", "énorme coup de canon qui fait trembler le sol"),
}
MECANIQUES = {
    "barillet_ouvre": (1.5, "a revolver cylinder swinging open with a small metallic latch click", "le barillet bascule"),
    "barillet_ferme": (1.5, "a revolver cylinder snapping shut with a firm metallic click", "le barillet se referme"),
    "douilles_sol": (2.0, "several empty brass cartridge cases dropping and bouncing on a wooden floor", "des douilles de laiton tombent sur le plancher"),
    "douille_sol": (1.5, "one empty brass cartridge case pinging onto a hard floor", "une douille tinte au sol"),
    "cartouches": (2.5, "cartridges being pushed one after another into metal chambers, small clicks", "on glisse les cartouches"),
    "chargeur_sort": (1.2, "a metal magazine released and sliding out of a firearm, latch click and scrape", "le chargeur se libère et sort"),
    "chargeur_entre": (1.2, "a metal magazine pushed into a firearm and locking with a solid click", "le chargeur entre et se verrouille"),
    "culasse": (1.2, "a metal slide or charging handle pulled back and released, sharp spring clack", "la culasse claque"),
    "bascule_ouvre": (1.5, "a break-action gun opening, solid lever click then hinge clunk", "l'arme se casse en deux"),
    "bascule_ferme": (1.5, "a break-action gun snapping closed, heavy solid clack", "l'arme se referme d'un coup sec"),
    "levier_ouvre": (1.0, "a rifle lever action pulled down, crisp metallic sliding clack", "le levier descend"),
    "levier_ferme": (1.0, "a rifle lever action slammed back up, locking with a crisp clack", "le levier remonte et verrouille"),
    "verrou_ouvre": (1.5, "a rifle bolt lifted and pulled back, metal sliding and a click", "le verrou se lève et recule"),
    "verrou_ferme": (1.5, "a rifle bolt pushed forward and turned down, metal sliding then a solid lock", "le verrou pousse et se ferme"),
    "pompe_arriere": (1.0, "a shotgun pump racked backwards, loud sliding metallic chunk", "la pompe recule"),
    "pompe_avant": (1.0, "a shotgun pump pushed forward, loud sliding metallic clack", "la pompe avance"),
    "bipied": (1.2, "a folding metal bipod being unfolded and clicking into place", "le bipied se déplie"),
    "goupille": (1.0, "a small metal safety pin pulled out of a grenade with a tiny ring jingle", "la goupille sort"),
    "cuillere": (1.0, "a small spring metal lever flying off with a sharp ping", "la cuillère saute"),
    "obus_entre": (1.5, "a heavy brass artillery shell slid into a breech with a deep metallic ram", "l'obus lourd entre dans la chambre"),
    "culasse_canon_ouvre": (2.0, "a heavy artillery breech block rotating open, deep metal grinding and clunk", "la culasse du canon s'ouvre"),
    "culasse_canon_ferme": (2.0, "a heavy artillery breech block slamming shut and locking", "la culasse du canon claque"),
    "obus_tube": (1.5, "a finned bomb dropped down a steel tube, sliding metallic rattle ending in a thud", "l'obus glisse dans le tube"),
    "clic_lame": (.8, "a folding blade snapping into position with a small dry click", "la lame claque en place"),
}
# textes propres à une arme pour le son « cartouches » ; sans animation « recharger » qui le cite, il est ajouté d'office
_TUBE = (2.5, "shotgun shells pushed one after another into the tube magazine under the barrel, hollow clicks and a spring catch", "les cartouches entrent une à une dans le magasin tubulaire")
_UNE_A_UNE = (2.5, "rifle cartridges pressed one by one down into an internal box magazine, small brass clicks against a spring", "les cartouches s'enfoncent une à une dans le magasin")
_LAME = (2.0, "a stripper clip of five rifle cartridges pushed down into the magazine in one stroke, metal scrape and clicks, the empty steel clip flicked away", "la lame-chargeur pousse cinq cartouches d'un coup, puis saute")
REMPLISSAGE = {
    "carabine_levier": (2.5, "rifle cartridges pushed one by one through the side loading gate of a lever-action rifle, short metallic clicks against a spring", "les cartouches passent une à une par la portière latérale"),
    "fusil_verrou": _UNE_A_UNE,
    "fusil_lunette": _UNE_A_UNE,
    "fusil_enfield": _LAME,
    "mousqueton": _LAME,
    "fusil_pompe": _TUBE,
    "fusil_tranchee": _TUBE,
    "carabine_22": (1.0, "one single tiny cartridge slipped by hand into the chamber, a light brass click", "on glisse une petite cartouche dans la chambre"),
    "fusil_antichar": (1.5, "one huge heavy brass cartridge slid by hand into the chamber, deep metallic clunk", "on pousse une énorme cartouche dans la chambre"),
    "canardiere": (1.5, "one enormous brass shotgun shell pushed by hand into a single wide breech, hollow metallic clunk", "on pousse un obus de chasse dans la culasse"),
    "lance_fusee": (1.2, "one fat flare cartridge dropped into the breech of a flare pistol, hollow brass click", "on glisse la fusée dans le canon"),
    "fusil_poudre_noire": (3.0, "black powder trickling from a flask down a long gun barrel, then a lead ball and cloth patch pushed into the muzzle", "on verse la poudre puis on engage la balle dans le canon"),
    "pistolet_percussion": (3.0, "black powder trickling from a flask into a short pistol barrel, then a lead ball and cloth patch pushed into the muzzle", "on verse la poudre puis on engage la balle dans le canon"),
}
# clic à vide des armes sans chambre à cartouche
VIDE = {
    "lance_flammes": ("The trigger of an empty military flamethrower clicking, followed by a short weak hiss of leftover pressure", "la détente claque, un reste de pression siffle"),
    "fusil_poudre_noire": ("A gun hammer snapping down on a bare metal percussion nipple, one dry click", "le chien frappe la cheminée nue"),
    "pistolet_percussion": ("A pistol hammer snapping down on a bare metal percussion nipple, one small dry click", "le chien frappe la cheminée nue"),
}

# sortir, ranger et laisser tomber les objets que le texte de leur catégorie décrirait mal : (anglais, français) pour chacun
MANIPULATIONS = {
    "outil_long": (("Taking a long wooden-handled tool with an iron head off the shoulder, wood rubbing on cloth", "On sort un outil à long manche."),
                   ("Resting a long wooden-handled tool with an iron head back on the shoulder, wood rubbing on cloth and a light tap", "On range un outil à long manche."),
                   ("A long wooden pole with an iron head falling on a wooden floor, hollow knock and metal clank", "Un outil à long manche tombe sur le plancher.")),
    "arc": (("Unslinging a wooden longbow from the back, soft wood creak and string brushing cloth", "On décroche l'arc de son dos."),
            ("Slinging a wooden longbow on the back, string brushing cloth and a soft wooden tap", "On passe l'arc dans le dos."),
            ("A wooden longbow falling on a wooden floor, light wooden clatter and string twang", "L'arc tombe sur le plancher.")),
    "arbalete": (("Lifting a heavy homemade wooden crossbow off a strap, wood creak and leather rustle", "On sort l'arbalète."),
                 ("Putting a heavy homemade wooden crossbow back on its strap, wood knock and leather rustle", "On range l'arbalète."),
                 ("A heavy wooden crossbow falling on a wooden floor, solid wooden thud and string rattle", "L'arbalète tombe sur le plancher.")),
    "lance_pierre": (("Pulling a small wooden slingshot out of a trouser pocket, cloth rustle and a soft rubber flap", "On sort le lance-pierre de sa poche."),
                     ("Stuffing a small wooden slingshot into a trouser pocket, cloth rustle", "On remet le lance-pierre dans sa poche."),
                     ("A small wooden slingshot falling on a wooden floor, one light wooden tap", "Le lance-pierre tombe sur le plancher.")),
    "fleche": (("Drawing a wooden arrow out of a leather quiver, dry sliding and feathers brushing", "On tire une flèche du carquois."),
               ("Sliding a wooden arrow back into a leather quiver, dry rattle", "On remet la flèche au carquois."),
               ("A single wooden arrow falling on a wooden floor, light clatter with a small steel tick", "La flèche tombe sur le plancher.")),
    "lance_flammes": (("Hoisting two heavy metal fuel tanks on the back, buckles and straps creaking, a hose dragging", "On endosse les réservoirs."),
                      ("Taking two heavy metal fuel tanks off the back and setting them down, buckles and a dull metal thud", "On pose les réservoirs."),
                      ("Heavy metal fuel tanks and a hose dropping on a wooden floor, loud hollow clang", "Les réservoirs tombent sur le plancher.")),
    "piece_lourde": (("A very heavy steel weapon being hauled into position by hand, metal creaking and boots shuffling", "On met la pièce en place."),
                     ("A very heavy steel weapon being dragged away, metal scraping and clanking", "On replie la pièce."), None),
    "dynamite": (("Pulling a bundle of paper-wrapped dynamite sticks out of a canvas bag, paper and cloth rustle", "On sort la dynamite de la sacoche."),
                 ("Putting a bundle of paper-wrapped dynamite sticks back into a canvas bag, paper and cloth rustle", "On range la dynamite."),
                 ("A bundle of paper-wrapped sticks falling on a wooden floor, dull soft knock and paper rustle", "La dynamite tombe sur le plancher.")),
    "bouteille": (("Pulling a full glass bottle out of a canvas bag, liquid sloshing and cloth rustle", "On sort la bouteille de la sacoche."),
                  ("Sliding a full glass bottle back into a canvas bag, liquid sloshing and cloth rustle", "On range la bouteille."),
                  ("A full glass bottle dropping on a wooden floor without breaking, heavy clunk and slosh", "La bouteille tombe sans casser.")),
    "poing_americain": (("Slipping heavy brass knuckles out of a coat pocket, cloth rustle and a small brass clink", "On enfile le coup-de-poing."),
                        ("Dropping heavy brass knuckles back into a coat pocket, small brass clink and cloth rustle", "On remet le coup-de-poing en poche."),
                        ("Brass knuckles falling on a wooden floor, bright metal clink and short rattle", "Le coup-de-poing tombe sur le plancher.")),
    "assommoir": (("Pulling a small leather sap filled with lead out of a back pocket, leather creak and cloth rustle", "On sort l'assommoir."),
                  ("Sliding a small leather sap filled with lead into a back pocket, leather creak", "On range l'assommoir."),
                  ("A leather bag filled with lead falling on a wooden floor, one heavy dead thud", "L'assommoir tombe sur le plancher.")),
    "bouteille_cassee": (("Picking up a broken glass bottle by the neck, small glass shards tinkling", "On empoigne le tesson."),
                         ("Setting a broken glass bottle down, glass scraping lightly on wood", "On repose le tesson."),
                         ("A broken glass bottle falling on a wooden floor, glass clattering and splintering", "Le tesson tombe et s'ébrèche.")),
    "poele": (("Lifting a heavy cast iron skillet off a hook, dull iron clank", "On décroche la poêle."),
              ("Hanging a heavy cast iron skillet back on a hook, dull iron clank", "On raccroche la poêle."),
              ("A heavy cast iron skillet falling on a wooden floor, loud ringing clang", "La poêle tombe sur le plancher.")),
    "outil_fer": (("Pulling a heavy solid iron hand tool out of a canvas tool bag, iron scraping on iron", "On sort l'outil de fer."),
                  ("Putting a heavy solid iron hand tool back into a canvas tool bag, dull iron clink", "On range l'outil de fer."),
                  ("A heavy solid iron bar falling on a wooden floor, ringing clank and bounce", "L'outil de fer tombe sur le plancher.")),
    "chaine": (("A heavy iron chain being uncoiled and picked up, links clinking and dragging", "On déroule la chaîne."),
               ("A heavy iron chain being coiled up, links clinking and piling", "On enroule la chaîne."),
               ("A heavy iron chain dropping in a heap on a wooden floor, long metallic rattle", "La chaîne s'écroule sur le plancher.")),
    "fouet": (("Uncoiling a long plaited leather whip, leather creaking and sliding on the floor", "On déroule le fouet."),
              ("Coiling up a long plaited leather whip, leather creaking and rubbing", "On enroule le fouet."),
              ("A coiled leather whip falling on a wooden floor, soft flat slap", "Le fouet tombe sur le plancher.")),
}
ARME_MANIPULATION = {
    **{n: "outil_long" for n in ("faux", "fourche", "lance", "harpon", "foene", "hache_abattage", "gaffe")},
    **{n: "piece_lourde" for n in ("mitrailleuse", "mortier", "canon_campagne", "canardiere")},
    "arc": "arc", "arbalete": "arbalete", "lance_pierre": "lance_pierre", "fleche": "fleche", "lance_flammes": "lance_flammes",
    "dynamite": "dynamite", "paquet_dynamite": "dynamite", "bouteille_incendiaire": "bouteille",
    "poing_americain": "poing_americain", "assommoir": "assommoir", "bouteille_cassee": "bouteille_cassee", "poele": "poele",
    "cle_a_molette": "outil_fer", "pied_de_biche": "outil_fer", "chaine": "chaine", "fouet": "fouet",
}
# autres sons décrits à tort par la catégorie : {arme: {rôle: (identifiant, durée, anglais, français)}}
_REBOND = ("rebond_dynamite", 1.0, "A light bundle of paper-wrapped sticks landing on hard ground, two dull soft knocks and a short roll", "La dynamite retombe et roule.")
AUTRES = {
    "dynamite": {"rebond": _REBOND},
    "paquet_dynamite": {"rebond": _REBOND},
    "fouet": {"coup_dans_le_vide": ("coup_dans_le_vide_fouet", 1.0, "A long leather whip lashed through the air without cracking, rising swish", "La lanière siffle."),
              "impact_bois": ("impact_bois_fouet", 1.0, "A leather whip lash slapping against a wooden plank, sharp stinging smack", "La lanière cingle le bois.")},
}
COUPS = {
    "arme_blanche": {"coup_dans_le_vide": (1.0, "a blade swung fast through the air, quick thin whoosh", "la lame siffle"),
                     "impact_bois": (1.0, "a blade striking and biting into a wooden plank, sharp chop", "la lame entame le bois"),
                     "impact_corps": (1.0, "a muffled soft thud on heavy cloth and leather, restrained, no scream", "choc sourd et retenu")},
    "arme_contondante": {"coup_dans_le_vide": (1.0, "a heavy stick swung through the air, deep whoosh", "l'arme fend l'air"),
                         "impact_bois": (1.0, "a heavy blow hitting a wooden crate, solid crack", "le bois résonne et craque"),
                         "impact_corps": (1.0, "a dull muffled thud on a padded body, restrained, no scream", "choc mat et retenu")},
}


def _etat(traits):
    u = traits.get("usure", .45)
    if u < .25:
        return "neuf", ", brand new well-oiled mechanism, crisp and clean", ", mécanique neuve et huilée"
    if u < .65:
        return "", "", ""
    if u < .85:
        return "use", ", old worn mechanism with a slight looseness and rattle", ", mécanique usée qui a du jeu"
    return "rouille", ", rusty neglected mechanism, gritty scraping and stiff movement", ", mécanique rouillée qui accroche"


def _canon(traits):
    if traits.get("scie"):
        return "scie", ", sawn-off barrels, wider rougher deeper blast that spreads and booms", ", canons sciés, plus large et plus rauque"
    k = traits.get("avant", (0, 1.0))[1]
    if k < .86:
        return "court", ", short barrel, louder harsher and brighter report", ", canon court, plus agressif"
    if k > 1.1:
        return "long", ", long barrel, slightly deeper and smoother report", ", canon long, plus grave"
    return "", "", ""


def _son(ident, duree, texte, fr, boucle=False):
    return {"id": ident, "duree_s": duree, "boucle": boucle, "prompt": texte + SUFFIXE, "negatif": NEGATIF, "description_fr": fr}


def _majuscule(t):
    return t[0].upper() + t[1:]


def sons_arme(nom, categorie, traits, evenements):
    """{nom du son dans les animations et le jeu : description à générer}. `evenements` : sons cités par les animations."""
    en, fr_nom = NOMS[nom]
    etat, etat_en, etat_fr = _etat(traits)
    canon, canon_en, canon_fr = _canon(traits)
    sons = {}

    def ident(*morceaux):
        return "_".join(m for m in morceaux if m)

    for e in sorted(evenements):
        if e.startswith("tir_"):
            d, t, f = TIRS[nom]
            sons[e] = _son(ident("tir", nom, canon), d, f"{_majuscule(t)}, fired from {en}{canon_en}", f"Tir de {fr_nom} : {f}{canon_fr}.", nom in ("mitraillette", "fusil_mitrailleur", "mitrailleuse"))
        else:
            d, t, f = MECANIQUES[e]
            sons[e] = _son(ident(e, nom, etat), d, f"{_majuscule(t)}, on {en}{etat_en}", f"{_majuscule(fr_nom)} : {f}{etat_fr}.")

    if nom in TIRS:
        d, t, f = TIRS[nom]
        sons["tir_lointain"] = _son(ident("tir_lointain", nom, canon), d + 2, f"{_majuscule(t)}, fired from {en}{canon_en}, heard from 400 metres away across a swamp, muffled and soft with a long natural echo",
                                    f"Tir de {fr_nom} entendu de loin, étouffé, avec écho{canon_fr}.")
    if categorie in ("arme_de_poing", "arme_d_epaule"):
        t, f = VIDE.get(nom, (f"A dry fire click of {en}, hammer falling on an empty chamber", ""))
        sons["percussion_a_vide"] = _son(ident("vide", nom, etat), .8, f"{t}{etat_en}", f"{_majuscule(fr_nom)} : {f or 'clic à vide'}{etat_fr}.")
    if nom in REMPLISSAGE:
        d, t, f = REMPLISSAGE[nom]
        sons["cartouches"] = _son(ident("cartouches", nom, etat), d, f"{_majuscule(t)}, on {en}{etat_en}", f"{_majuscule(fr_nom)} : {f}{etat_fr}.")
    if categorie in COUPS:
        matiere_en = ", rusty dull blade" if categorie == "arme_blanche" and traits.get("usure", .45) > .8 else ""
        for e, (d, t, f) in COUPS[categorie].items():
            sons[e] = _son(ident(e, nom, "rouille" if matiere_en else ""), d, f"{_majuscule(t)}, made by {en}{matiere_en}", f"{_majuscule(fr_nom)} : {f}.")
    if categorie == "explosif":
        sons["explosion"] = _son("explosion_grenade", 4.0, "One hand grenade exploding outdoors, sharp violent blast, dirt and debris falling afterwards", "Explosion de grenade, terre qui retombe.")
        sons["rebond"] = _son("rebond_grenade", 1.0, "A small heavy cast-iron object bouncing twice on hard ground and rolling", "La grenade rebondit et roule.")
    if nom in ("mortier", "canon_campagne"):
        sons["explosion"] = _son("explosion_" + nom, 6.0, "One artillery shell exploding in the distance, deep booming blast, debris raining down", "Obus qui éclate au loin.")
        sons["sifflement"] = _son("sifflement_" + nom, 2.5, "An incoming artillery shell whistling down through the air, falling pitch", "Sifflement de l'obus qui tombe.")
    # manipulation, commune à la famille
    poids = {"arme_de_poing": ("a heavy metal handgun", "une arme de poing"), "arme_d_epaule": ("a long wooden-stocked gun with a metal sling ring", "une arme longue"),
             "arme_blanche": ("a knife with a leather sheath", "une lame et son fourreau"), "arme_contondante": ("a wooden handled tool", "un outil à manche de bois"),
             "explosif": ("a small iron object in a canvas bag", "un objet de fonte dans une sacoche"), "arme_de_position": ("heavy steel equipment", "un matériel d'acier très lourd")}[categorie]
    bretelle = "bretelle" in traits.get("accessoires", [])
    sons["sortir"] = _son(ident("sortir", categorie, "bretelle" if bretelle else ""), 1.0, f"Drawing {poids[0]} from a belt or shoulder, leather and cloth rustle{', creaking leather sling' if bretelle else ''}", f"On sort {poids[1]}.")
    sons["ranger"] = _son(ident("ranger", categorie, "bretelle" if bretelle else ""), 1.0, f"Putting {poids[0]} away, leather sliding and a soft thump{', creaking leather sling' if bretelle else ''}", f"On range {poids[1]}.")
    sons["chute"] = _son(ident("chute", categorie), 1.2, f"Dropping {poids[0]} on a wooden floor, one solid impact and a short rattle", f"{_majuscule(poids[1])} tombe sur le plancher.")
    famille = ARME_MANIPULATION.get(nom)
    if famille:
        for role, duree, texte in zip(("sortir", "ranger", "chute"), (1.0, 1.0, 1.2), MANIPULATIONS[famille]):
            if texte:
                sons[role] = _son(ident(role, famille), duree, *texte)
    for role, (i, d, t, f) in AUTRES.get(nom, {}).items():
        if role in sons:
            sons[role] = _son(i, d, t, f)
    return sons
