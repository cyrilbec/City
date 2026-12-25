import json, collections
def U(x, y, z=20): return [int(round(x*100)), int(round(-y*100)), z]
def L(qui, texte, emotion="neutre", jeu="", geste=""):
    d = collections.OrderedDict(qui=qui, texte=texte, emotion=emotion, jeu=jeu)
    if geste: d["geste"] = geste
    return d
def N(lignes, choix=None, vers=None, retenir=None):
    d = {"lignes": lignes}
    if choix: d["choix"] = [dict(texte=t, vers=v, **(x[0] if x else {})) for t, v, *x in choix]
    if vers: d["vers"] = vers
    if retenir: d["retenir"] = retenir
    return d
def Dit(t, texte, duree, qui="narrateur", jeu="", **k):
    d = dict(t=t, dit=texte, duree=duree, jeu=jeu, **k)
    if qui: d["qui"] = qui
    return d
def A(t, qui, **k): return dict(t=t, qui=qui, **k)

acteurs = {
 "pistache": {"genre": "bete", "espece": "shiba", "robe": "roux", "nom": "Pistache"},
 "zephyrin": {"genre": "personne", "corps": "Male_Adult_08", "sexe": "M", "nom": "Zéphyrin",
    "voix": "Vieux musicien créole : grave, chaude, un peu râpeuse ; traîne sur la fin des phrases, rit dans sa gorge. Dit « {ma petite|mon petit} » et « écoute-moi ça »."},
 "trosclair": {"genre": "personne", "corps": "Male_Adult_14", "sexe": "M", "nom": "M. Trosclair",
    "voix": "Prêteur sur gages âgé : lente, nasale, très articulée, légèrement chevrotante ; appuie sur les chiffres. Dit « voyez-vous »."},
 "gaston": {"genre": "personne", "corps": "Delivery_Male_01", "sexe": "M", "nom": "Dédé Guidry", "taille": 0.95,
    "voix": "Garçon de courses cadien : claire, rapide, qui grimpe dans l'aigu quand il se défend ; « sur la tête de ma tante », « mais là »."},
 "anatole": {"genre": "personne", "corps": "Male_Adult_17", "sexe": "M", "nom": "Anatole Rousselle",
    "voix": "Trompettiste créole : douce, voilée, basse ; phrases courtes, longs silences, ne monte jamais. « Asteur » pour « maintenant »."},
 "marie_louise": {"genre": "personne", "corps": "Female_Adult_08", "sexe": "F", "nom": "Marie-Louise",
    "voix": "Jeune femme vive, directe, voix claire ; se raidit puis se brise."},
 "trompette_vitrine": {"genre": "decor", "pieces": [
    {"forme": "Cube", "taille": [50, 140, 86], "p": [0, 0, 43], "couleur": [0.055, 0.028, 0.012]},
    {"forme": "Cube", "taille": [56, 148, 6], "p": [0, 0, 89], "couleur": [0.09, 0.05, 0.02]},
    {"forme": "Cube", "taille": [46, 132, 2], "p": [0, 0, 93], "couleur": [0.012, 0.075, 0.045]},
    {"forme": "Cube", "taille": [4, 148, 96], "p": [-27, 0, 140], "couleur": [0.055, 0.028, 0.012]},
    {"forme": "Cube", "taille": [2, 136, 84], "p": [-24, 0, 140], "couleur": [0.012, 0.06, 0.04]},
    {"forme": "Cylinder", "taille": [5, 5, 100], "p": [24, -72, 140], "couleur": [0.3, 0.2, 0.06]},
    {"forme": "Cylinder", "taille": [5, 5, 100], "p": [24, 72, 140], "couleur": [0.3, 0.2, 0.06]},
    {"forme": "Cube", "taille": [58, 152, 6], "p": [0, 0, 193], "couleur": [0.09, 0.05, 0.02]},
    {"mesh": "/Game/Passants/Accessoires/SM_trompette", "pose": "a_plat", "rot": [0, 90, 0], "p": [6, 0, 101], "echelle": 1.15},
    {"forme": "Cube", "taille": [1, 16, 9], "p": [22, 48, 99], "couleur": [0.6, 0.55, 0.4]},
    {"texte": "n° 47", "corps_lettres": 6, "p": [23, 48, 99], "couleur": [0.02, 0.02, 0.02]},
    {"genre_piece": "lampe", "p": [8, 0, 172], "candelas": 5, "rayon": 260}]},
 "enseigne": {"genre": "decor", "pieces": [
    {"forme": "Cube", "taille": [6, 240, 62], "p": [-44, 0, 265], "couleur": [0.01, 0.025, 0.018]},
    {"forme": "Cube", "taille": [7, 248, 4], "p": [-44, 0, 298], "couleur": [0.3, 0.2, 0.06]},
    {"forme": "Cube", "taille": [7, 248, 4], "p": [-44, 0, 232], "couleur": [0.3, 0.2, 0.06]},
    {"texte": "TROSCLAIR", "corps_lettres": 30, "p": [-40, 0, 275], "couleur": [1.0, 0.72, 0.3]},
    {"texte": "PRÊTS SUR GAGES", "corps_lettres": 14, "p": [-40, 0, 247], "couleur": [0.85, 0.8, 0.65]}]},
 "trompette_main": {"genre": "decor", "mesh": "/Game/Passants/Accessoires/SM_trompette"},
}

# lieux (mètres du plan : x est, y nord)
CHIEN = U(-8, -226.2); ZEPH = U(-10.6, -225.6)
VITRINE = U(-35.0, -106.85)
BANC = [-444, 38196, 440]
PORTE = U(81.6, -213.4)

present0 = {
 "pistache": {"a": CHIEN, "cap": -75, "anim": "assis"},
 "zephyrin": {"a": ZEPH, "cap": -55, "anim": "idle_neutral_02"},
 "trompette_vitrine": {"a": VITRINE, "cap": 90}, "enseigne": {"a": VITRINE, "cap": 90},
}
boutique = {"trompette_vitrine": {"a": VITRINE, "cap": 90}, "enseigne": {"a": VITRINE, "cap": 90},
            "trosclair": {"a": U(-33.4, -106.95), "cap": 100, "anim": "idle_waiting_01"}}

route_chien = [U(-8,-226.2), U(-11,-220.5), U(-20,-219), U(-34,-218.5), U(-43,-215), U(-46.8,-208), U(-47,-170), U(-47,-130), U(-46.5,-116), U(-43,-111), U(-40,-109), U(-36.6,-107.9)]
route_gaston = [U(-24,-111), U(-10,-111.3), U(0,-111.5), U(30,-111.5), U(52,-112), U(57.3,-121), U(57.3,-160), U(57.3,-200), U(57,-214), U(53,-219.5), U(46,-223)]
route_anatole = [U(60,-219.2), U(66,-219), U(72,-218.6), U(77,-218), U(80,-217.5), U(81.6,-215.3), U(81.6,-213.9)]

etapes = collections.OrderedDict()
def E(n, **k): etapes[n] = k

# ---------------------------------------------------------------- 1. la place
E("ouverture", type="cinema", nom="ouverture", titre="Le chien qui attend", sous_titre="Une histoire du Vieux Carré", duree_titre=5.5,
  joueur=U(-6, -214.5), cap=110, presents=present0,
  plans=[
   {"duree": 9, "de": [900, 25600, 1500], "vers": [350, 24400, 820], "regarde": [350, 20900, 1500], "regarde_fin": [-500, 22200, 260], "champ": 55, "champ_fin": 46,
    "actions": [Dit(2.0, "La Nouvelle-Orléans. Ici, le fleuve rend presque tout ce qu'on lui donne. Il prend son temps.", 6.0, jeu="voix basse de conteur, posée")]},
   {"duree": 8, "de": ["pistache", 520, -240, 120], "vers": ["pistache", 280, -110, 70], "regarde": ["pistache", 0, 0, 42], "champ": 36, "champ_fin": 32, "fondu": True,
    "actions": [Dit(0.8, "Depuis trois soirs, une chienne attend devant la grille. Depuis deux jours, la police repêche un homme.", 5.5, jeu="tendresse retenue")]},
   {"duree": 6, "de": ["pistache", 150, 70, 55], "vers": ["pistache", 115, 40, 55], "regarde": ["pistache", 0, 0, 48], "champ": 30, "flou": 2.2,
    "actions": [A(0.2, "pistache", regarde="joueur"), Dit(1.4, "Elle attend quelqu'un qui se cache. Ou pire.", 3.8, jeu="peine retenue")]},
   {"duree": 8, "de": ["zephyrin", 360, -90, 165], "vers": ["zephyrin", 270, -55, 160], "regarde": ["zephyrin", 0, 0, 135], "champ": 34,
    "actions": [A(0.5, "zephyrin", anim="wave_01", duree=2.6), A(0.5, "zephyrin", regarde="joueur"), Dit(1.0, "Hé, {nom} ! Toi qui retrouves les choses perdues... viens donc voir ça.", 5.0, qui="zephyrin", jeu="appel chaleureux, traînant")]},
  ], suite="zeph")

E("zeph", type="parler", base="ouverture", objectif="Parlez à Zéphyrin", qui="zephyrin", dialogue="zeph", suite="medaille",
  presents={"pistache": {"a": CHIEN, "cap": -75, "anim": "assis", "regarde": "joueur"}, "zephyrin": {"a": ZEPH, "cap": -55, "anim": "idle_neutral_02", "regarde": "joueur"}})

E("medaille", type="examiner", base="zeph", objectif="Regardez la médaille de la chienne",
  objets=[{"a": "pistache", "invite": "F  Regarder la médaille", "distance": 210, "image": "medaille.png", "titre": "Une médaille de laiton",
           "texte": "« PISTACHE. Si je suis seule, c'est qu'il ne va pas bien. » Au dos, gravé à la pointe : A. Rousselle.", "retenir": "chien_qui_attend.medaille"}], suite="depart")

E("depart", type="cinema", nom="depart", base="medaille",
  plans=[
   {"duree": 7, "de": ["pistache", 210, 120, 45], "vers": ["pistache", 260, 150, 75], "regarde": ["pistache", 0, 0, 45], "champ": 34,
    "actions": [A(0.3, "pistache", anim="assis_debout", duree=1.3), A(1.5, "pistache", anim="debout"), A(1.8, "pistache", regarde="joueur"),
                Dit(1.2, "Anatole Rousselle. La trompette du coin de la rue Royale.", 4.5, jeu="souvenir qui revient")]},
   {"duree": 8, "de": [-700, 22450, 210], "vers": [-1100, 22250, 240], "regarde": ["pistache", 0, 0, 40], "champ": 42,
    "actions": [A(0.3, "pistache", va=[U(-9.5,-223), U(-11,-220.5)], vitesse=105), Dit(1.0, "Pistache se lève. Elle, au moins, sait par où chercher.", 4.5, jeu="élan, curiosité")]},
  ], suite="suivre")

E("suivre", type="suivre", base="medaille", objectif="Suivez Pistache", qui="pistache", chemin=route_chien[1:], vitesse=128, attendre=900, perdu=3800,
  presents={"pistache": {"a": route_chien[1], "garder": True, "anim": "debout"}, "zephyrin": {"a": ZEPH, "cap": -55, "anim": "idle_neutral_02", "regarde": "pistache"}},
  appel={"dit": "Pistache aboie et attend.", "duree": 2.5, "qui": "narrateur", "jeu": "léger"},
  pauses=[{"i": 4, "duree": 3.0, "anim": "flaire", "actions": [Dit(0, "Ici, il s'est arrêté longtemps. Elle le sent encore.", 3.2, jeu="douceur, intrigué")]},
          {"i": 7, "duree": 2.4, "tourne": "joueur", "actions": [Dit(0, "Elle se retourne : vous venez, oui ou non ?", 2.8, jeu="complice, amusé")]}],
  suite="boutique")

E("boutique", type="examiner", objectif="Regardez la vitrine", moment="jour",
  presents=dict(boutique, pistache={"a": route_chien[-1], "garder": True, "anim": "assis", "regarde": "joueur"}),
  entree=[A(0.4, "pistache", tourne="trompette_vitrine"), Dit(0.3, "La chienne s'assoit devant une vitrine et gémit.", 3.5, jeu="inquiétude sourde")],
  objets=[{"a": "trompette_vitrine", "invite": "F  Regarder la trompette", "distance": 240, "image": "gage.png", "titre": "La trompette de la vitrine",
           "texte": "Une bosse sur le pavillon, un ruban passé autour d'un piston. Sous l'instrument, un reçu : déposé ce matin, 45 dollars.", "retenir": "chien_qui_attend.trompette"}],
  suite="trosclair")

E("trosclair", type="parler", base="boutique", objectif="Interrogez M. Trosclair", qui="trosclair", dialogue="trosclair", entree=[], suite="fuite")

E("fuite", type="cinema", nom="fuite", base="boutique", joueur=U(-35.6,-108.6), cap=10,
  presents={"gaston": {"a": U(-27.5,-110.6), "cap": 170, "anim": "idle_waiting_01"}},
  plans=[
   {"duree": 5, "de": ["gaston", 260, 90, 165], "vers": ["gaston", 190, 70, 165], "regarde": ["gaston", 0, 0, 155], "champ": 30, "flou": 2.5,
    "actions": [A(0.2, "gaston", va=[U(-29,-110)], vitesse=130), Dit(0.4, "Monsieur Trosclair ? Je viens pour le reçu du...", 3.0, qui="gaston", jeu="essoufflé, pressé"),
                A(2.6, "gaston", regarde="joueur"), A(3.2, "gaston", anim="idle_look_around_02")]},
   {"duree": 4.5, "de": ["gaston", -300, -140, 190], "vers": ["gaston", -420, -170, 200], "regarde": ["gaston", 0, 0, 120], "champ": 48,
    "actions": [Dit(0.0, "...rien du tout ! Je viens pour rien du tout !", 2.6, qui="gaston", jeu="panique, voix qui grimpe"), A(0.8, "gaston", va=route_gaston[:4], vitesse=430)]},
  ], suite="course")

E("course", type="poursuivre", objectif="Rattrapez le coursier !", qui="gaston", chemin=route_gaston, vitesse=445, rattraper=230, perdu=4200, au_moins=11000,
  echec_texte="Il a filé entre les voitures.", echec="course",
  presents=dict(boutique, gaston={"a": U(-24,-111), "garder": True}, pistache={"a": route_chien[-1], "garder": True, "anim": "debout"}),
  entree=[Dit(4, "Laissez-moi ! J'ai rien volé, moi !", 3, qui="gaston", jeu="cri en courant"), Dit(14, "Mais là... vous allez pas me lâcher ?", 3, qui="gaston", jeu="à bout de souffle")],
  suite="gaston")

E("gaston", type="parler", objectif="Faites parler Dédé", qui="gaston", dialogue="gaston",
  presents={"gaston": {"a": route_gaston[-1], "garder": True, "anim": "essuie_front", "regarde": "joueur"}}, suite="rendezvous")

E("rendezvous", type="cinema", nom="rendezvous", cacher_joueur=True, joueur=[4800, 22200, 20], cap=0,
  presents={"anatole": {"a": route_anatole[0], "cap": 180, "anim": "idle_neutral_02"}, "gaston": {"a": U(57.4,-219.6), "cap": 0, "anim": "idle_neutral_01"}},
  plans=[
   {"duree": 7, "de": ["anatole", 330, 260, 175], "vers": ["anatole", 260, 190, 170], "regarde": ["anatole", 60, 0, 135], "champ": 34,
    "actions": [A(0.6, "gaston", va=[U(58.9,-219.3)], vitesse=80), A(1.0, "anatole", regarde="gaston"),
                Dit(1.2, "Les quarante-cinq dollars, monsieur Anatole. Comme vous avez dit.", 4.0, qui="gaston", jeu="gêné, à voix basse")]},
   {"duree": 8, "de": ["anatole", 150, -55, 168], "vers": ["anatole", 120, -40, 166], "regarde": ["anatole", 0, 0, 158], "champ": 28, "flou": 2.0,
    "actions": [A(0.3, "anatole", anim="idle_neutral_01"), Dit(0.8, "Merci, Dédé. Tu n'as vu personne. Surtout pas les hommes de Broussard.", 3.4, qui="anatole", jeu="lassitude, honte"),
                Dit(5.6, "Suivez-le. Sans vous montrer.", 3.0, jeu="à voix basse")]},
  ], suite="filature")

E("filature", type="filer", objectif="Suivez Anatole sans vous faire voir", qui="anatole", chemin=route_anatole, vitesse=92, trop_pres=420, trop_loin=2800, portee=1400, essai_ecart=1150,
  vu_texte="Il a croisé votre regard. Recommencez.", echec="filature", reprise=U(48,-222)+[0],
  presents={"anatole": {"a": route_anatole[0], "cap": 0, "anim": "idle_neutral_01"}},
  pauses=[{"i": 1, "duree": 3.2, "regard": True, "actions": [Dit(0, "Il s'arrête. Il va se retourner.", 2.6, jeu="tension, chuchoté")]},
          {"i": 3, "duree": 3.2, "regard": True}],
  suite="enveloppe")

E("enveloppe", type="cinema", nom="enveloppe", cacher_joueur=True,
  presents={"anatole": {"a": route_anatole[-1], "cap": -90, "anim": "idle_neutral_01"}},
  plans=[
   {"duree": 7, "de": ["anatole", -40, 250, 150], "vers": ["anatole", -10, 190, 130], "regarde": ["anatole", 20, 0, 110], "champ": 36,
    "actions": [A(0.8, "anatole", penche=42, descente=38), A(4.6, "anatole", penche=0, descente=0), Dit(2.0, "De l'argent liquide, sous une porte. Il ne frappe pas.", 4.2, jeu="lent, ému")]},
   {"duree": 7.5, "de": ["anatole", 40, -150, 165], "vers": ["anatole", 90, -190, 170], "regarde": ["anatole", 0, 0, 155], "champ": 32, "flou": 2.4,
    "actions": [Dit(0.6, "Pars ce soir, ma grande. Et ne me cherche pas.", 4.0, qui="anatole", jeu="murmure, voix qui casse"),
                A(4.8, "anatole", va=[U(79.5,-216.5), U(74,-219)], vitesse=85)]},
  ], suite="fleuve")

E("fleuve", type="aller", objectif="Il est parti vers le fleuve. Retrouvez-le sur la berge.", ou=BANC, rayon=420,
  essai_chemin=[U(81,-216.5), U(66,-219.5), U(58,-224), U(58,-300), U(52,-330), U(12,-337.5), U(4,-345), [400, 37200, 440], [-200, 37900, 440]],
  presents={"anatole": {"a": BANC, "cap": 90, "anim": "assis"}, "pistache": {"a": [-330, 38230, 440], "cap": 90, "anim": "assis"}},
  suite="soir")

E("soir", type="cinema", nom="soir", base="fleuve", moment="soir",
  plans=[
   {"duree": 8, "de": [900, 37300, 620], "vers": [300, 37500, 600], "regarde": [-444, 38300, 500], "champ": 46,
    "actions": [Dit(1.5, "Le soir tombe sur le Mississippi. Il regarde l'eau comme on regarde quelqu'un qu'on y a laissé.", 6.0, jeu="ample, grave")]},
   {"duree": 6, "de": ["anatole", 190, 100, 158], "vers": ["anatole", 150, 70, 156], "regarde": ["anatole", 0, 0, 142], "champ": 30, "flou": 2.0, "fondu": True,
    "actions": [A(1.0, "anatole", regarde="pistache"), Dit(2.0, "Toi... tu m'as vendu, hein ?", 3.0, qui="anatole", jeu="tendresse amusée, très bas")]},
  ], suite="anatole")

E("anatole", type="parler", base="fleuve", objectif="Parlez à Anatole", qui="anatole", dialogue="anatole", lumiere=7,
  suite=[{"si": ["chien_qui_attend.dire"], "vers": "porte"}, {"vers": "secret"}])

E("porte", type="aller", objectif="Allez chez Marie-Louise, rue de Chartres", ou=U(81.6,-215), rayon=260,
  essai_chemin=[[400, 37200, 440], U(4,-345), U(12,-337.5), U(52,-330), U(58,-300), U(58,-224), U(66,-219.5)],
  presents={"anatole": {"a": BANC, "cap": 90, "anim": "assis"}, "pistache": {"a": [-330, 38230, 440], "cap": 90, "anim": "assis"},
            "marie_louise": {"a": U(81.6,-214), "cap": 90, "anim": "idle_neutral_02"}},
  suite="fille")

E("fille", type="parler", base="porte", objectif="Parlez à Marie-Louise", qui="marie_louise", dialogue="fille", suite="fin_a")

E("fin_a", type="cinema", nom="fin_a", cacher_joueur=True, moment="soir",
  presents={"anatole": {"a": BANC, "cap": 90, "anim": "assis"}, "pistache": {"a": [-330, 38230, 440], "cap": 90, "anim": "assis"},
            "marie_louise": {"a": [60, 37850, 440], "cap": 150, "anim": "idle_neutral_01"}, "trompette_main": {"main": "anatole", "os": "Bip01-Spine2", "cache": True}},
  plans=[
   {"duree": 8, "de": [-1100, 37600, 590], "vers": [-850, 37750, 570], "regarde": [-250, 38200, 520], "champ": 40,
    "actions": [A(0.5, "marie_louise", va=[[-60, 38050, 440], [-300, 38140, 440]], vitesse=85), Dit(2.5, "Papa.", 2.0, qui="marie_louise", jeu="un seul mot, la gorge serrée")]},
   {"duree": 8, "de": ["anatole", 230, -130, 135], "vers": ["anatole", 190, -90, 130], "regarde": ["anatole", 0, -40, 105], "champ": 36, "flou": 2.4, "fondu": True, "lumiere": 8,
    "actions": [A(0.0, "marie_louise", place=[-362, 38196, 440], cap=90), A(0.0, "marie_louise", anim="assis"),
                A(0.2, "anatole", regarde="marie_louise"), A(0.2, "marie_louise", regarde="anatole"),
                Dit(0.8, "Je ne pars pas. J'ai repris ta trompette avec ton argent, gros bêta.", 4.0, qui="marie_louise", jeu="rire mêlé de larmes"),
                Dit(5.0, "...Malheureuse. Ils vont venir.", 2.6, qui="anatole", jeu="désarmé")]},
   {"duree": 10, "de": [-900, 37900, 560], "vers": [-1250, 37450, 760], "regarde": [-380, 38220, 530], "regarde_fin": [-330, 38600, 540], "champ": 42, "fondu": True,
    "actions": [A(0.0, "anatole", place=[-475, 38262, 440], cap=50), A(0.0, "anatole", anim="joue_trompette"), A(0.3, "marie_louise", regarde="anatole"),
                A(0.4, "trompette_main", montre=True),
                A(0.8, "anatole", son="/Game/Sons/fanfare_trompette_0", a="anatole", volume=0.8, portee=4000),
                Dit(3.0, "« Qu'ils viennent. » Il joua quand même. Deux hommes s'étaient arrêtés, là-haut, sur la digue.", 6.0, jeu="apaisé, un sourire dans la voix")]},
  ], suite="fini_a")

E("fini_a", type="fin", titre="Deux sur le banc", texte="Marie-Louise sait ce que son père a fait pour elle. Ils sont deux, maintenant, à attendre les amis de Broussard.", fin="retrouvailles")

E("secret", type="cinema", nom="secret", cacher_joueur=True, moment="soir",
  presents={"anatole": {"a": CHIEN, "cap": -75, "anim": "idle_neutral_01"}, "pistache": {"a": U(-6.9,-226.0), "cap": -75, "anim": "assis"},
            "zephyrin": {"a": U(-12.4,-226), "cap": -40, "anim": "tape_du_pied", "regarde": "anatole"}, "trompette_main": {"main": "anatole", "os": "Bip01-Spine2"},
            "marie_louise": {"a": U(1.5,-219), "cap": 170, "anim": "idle_neutral_01"}},
  plans=[
   {"duree": 9, "de": ["anatole", 560, 180, 210], "vers": ["anatole", 340, 90, 170], "regarde": ["anatole", 0, 0, 130], "champ": 40,
    "actions": [A(0.0, "anatole", anim="joue_trompette"), A(0.3, "anatole", son="/Game/Sons/fanfare_trompette_0", a="anatole", volume=0.9, portee=4000),
                Dit(2.5, "Zéphyrin a laissé sa montre chez Trosclair, pour que la trompette sorte un dernier soir.", 6.0, jeu="complice")]},
   {"duree": 8, "de": ["marie_louise", 200, -110, 170], "vers": ["marie_louise", 160, -80, 166], "regarde": ["marie_louise", 0, 0, 150], "champ": 30, "flou": 2.0, "fondu": True,
    "actions": [A(0.0, "marie_louise", va=[U(-1.6,-221.6)], vitesse=75), A(3.2, "marie_louise", regarde="anatole"), A(3.2, "marie_louise", tourne="anatole"),
                Dit(4.0, "Le car part à neuf heures. Il joue bien, ce monsieur. Il me rappelle quelqu'un.", 3.6, qui="marie_louise", jeu="rêveuse, sans savoir")]},
   {"duree": 9, "de": ["anatole", -260, 300, 300], "vers": ["anatole", -420, 520, 640], "regarde": ["anatole", 150, 0, 120], "champ": 46, "fondu": True,
    "actions": [Dit(1.5, "Elle est montée dans le car sans savoir. Il a joué les yeux fermés, jusqu'à ce que deux hommes s'arrêtent à côté de lui.", 6.5, jeu="douceur amère")]},
  ], suite="fini_b")

E("fini_b", type="fin", titre="La dernière note", texte="Marie-Louise est loin, et croit que son père l'a chassée. Place Jackson, la trompette n'a plus joué qu'un soir.", fin="secret")

dialogues = {
 "zeph": {"debut": "a", "noeuds": {
   "a": N([L("zephyrin", "Écoute-moi ça : trois soirs que cette petite bête fait le pied de grue. Elle a refusé mon boudin. Mon boudin !", "amuse", "indignation comique", "sourit")],
          choix=[("Elle attend qui ?", "qui"), ("Et toi, tu sais à qui elle est ?", "qui"), ("Pauvre petite...", "pauvre")]),
   "pauvre": N([L("zephyrin", "Pauvre, pauvre... {Ma petite|Mon petit}, ici les chiens sont mieux nourris que les trompettistes.", "chaleureux", "tendresse bourrue", "rit")], vers="qui"),
   "qui": N([L("zephyrin", "À Anatole Rousselle. Une trompette douce comme du sirop de canne. Trois jours qu'on ne l'entend plus.", "trouble", "la plaisanterie retombe, inquiet", "detourne_le_regard"),
             L("zephyrin", "Lundi soir, il suivait Nestor Broussard vers la digue. La police ne le sait pas. Elle n'a pas à le savoir.", "mefiant", "grave, lent", "secoue_la_tete")],
            choix=[("Vous vous êtes disputés ?", "dispute"), ("Elle porte une médaille. Je regarde.", "medaille")]),
   "dispute": N([L("zephyrin", "Avec Anatole ? On ne se dispute pas avec quelqu'un qui baisse les yeux quand on hausse la voix.", "chaleureux", "souvenir affectueux")], vers="medaille"),
   "medaille": N([L("zephyrin", "Regarde donc à son cou. Moi, mes genoux ne descendent plus si bas.", "amuse", "autodérision", "hausse_les_epaules")])}},
 "trosclair": {"debut": "a", "noeuds": {
   "a": N([L("trosclair", "Vous admirez l'article quarante-sept. Quarante-cinq dollars au dépôt, soixante au rachat, voyez-vous.", "neutre", "débit de comptable satisfait")],
          choix=[("Qui vous l'a apportée ?", "qui"), ("C'est la trompette d'Anatole Rousselle.", "nom")]),
   "nom": N([L("trosclair", "Je ne prête pas sur les noms. Surtout pas sur ceux que les hommes de Nestor Broussard sont venus me demander.", "bougon", "sec", "croise_les_bras")], vers="qui"),
   "qui": N([L("trosclair", "Un coursier, ce matin. Il tremblait comme une feuille et il n'a même pas discuté le prix. Personne ne discute jamais assez.", "mefiant", "méfiance, presque déçu"),
             L("trosclair", "Nestor Broussard, vous savez ? Qu'on a repêché mardi, le crâne ouvert. ... Tiens, voilà mon garçon qui revient pour son reçu.", "neutre", "petit coup de théâtre, lent", "montre_du_doigt")])}},
 "gaston": {"debut": "a", "noeuds": {
   "a": N([L("gaston", "Sur la tête de ma tante, je l'ai pas volée ! Mes jambes... attendez... mes jambes parlent plus.", "trouble", "hors d'haleine, sincère", "soupire")],
          choix=[("Personne ne dit que tu l'as volée. Raconte.", "doux"), ("Alors pourquoi courir ?", "dur")]),
   "dur": N([L("gaston", "Parce que j'ai promis ! Quand on promet à quelqu'un comme lui, mais là, on court.", "agace", "vexé, défensif")], vers="raconte"),
   "doux": N([L("gaston", "... D'accord. Mais vous l'avez pas su par moi.", "emu", "la voix redescend", "hoche_la_tete")], vers="raconte"),
   "raconte": N([L("gaston", "C'est monsieur Anatole. Vingt dollars pour vider sa chambre chez Trosclair, et pour me taire.", "neutre", "confidence, vite"),
                 L("gaston", "Sa montre est partie lundi. Ses disques mardi. La trompette, c'était la dernière chose.", "trouble", "il comprend en le disant", "detourne_le_regard"),
                 L("gaston", "Il m'attend au coin, là-bas. Lundi soir, il avait la manche déchirée et du sang dessus. Moi, j'ai rien vu.", "emu", "suppliant")], retenir=["chien_qui_attend.gaston"])}},
 "anatole": {"debut": "a", "noeuds": {
   "a": N([L("anatole", "Elle vous a {menée|mené} jusqu'ici. Je l'avais laissée près de Zéphyrin. Il lui aurait donné du boudin.", "chaleureux", "petit sourire fatigué", "sourit")],
          choix=[("J'ai vu l'enveloppe, rue de Chartres.", "env"), ("Zéphyrin s'inquiète pour vous.", "zeph")]),
   "zeph": N([L("anatole", "Dites à Zéphyrin qu'il ne m'a pas vu. Pour son bien.", "neutre", "il élude")], 
             choix=[("Vous avez tout vendu. J'ai vu l'enveloppe.", "env")]),
   "env": N([L("anatole", "…", "trouble", "long silence", "detourne_le_regard"),
             L("anatole", "Ma fille devait à Broussard. Ses cachets, depuis l'hiver. Lundi il est venu réclamer. Pas l'argent. Elle.", "emu", "aveu, voix basse"),
             L("anatole", "On s'est empoignés sur la digue. Sa tête a sonné sur la pierre. J'aurais pu appeler. J'ai attendu qu'il ne bouge plus.", "triste", "peine retenue")],
            choix=[("Elle a le droit de savoir.", "savoir"), ("Et vous, sans votre trompette ?", "sans")]),
   "sans": N([L("anatole", "Moi ? Asteur, je suis un homme avec une chienne. Il y a pire métier.", "triste", "plaisanterie qui ne prend pas", "hausse_les_epaules")],
             choix=[("Elle a le droit de savoir.", "savoir"), ("Très bien. Je ne dirai rien.", "secret")]),
   "savoir": N([L("anatole", "Et vous lui diriez quoi ? Que son père a regardé un homme mourir ? Pour elle ?", "trouble", "blessé, puis fléchit"),
                L("anatole", "... Je ne vous en empêcherai pas. Je n'en ai pas le courage, c'est tout.", "emu", "abandon")],
              choix=[("Je vais la voir.", "dire"), ("Non. C'est à vous de choisir. Je me tairai.", "secret")]),
   "dire": N([L("anatole", "Alors dites-le-lui doucement. Elle a le caractère de sa mère.", "emu", "gratitude craintive", "hoche_la_tete")], retenir=["chien_qui_attend.dire"]),
   "secret": N([L("anatole", "Merci. Qu'elle parte fâchée. Fâchée, on ne revient pas.", "emu", "soulagement mêlé de tristesse", "hoche_la_tete")], retenir=["chien_qui_attend.secret"])}},
 "fille": {"debut": "a", "noeuds": {
   "a": N([L("marie_louise", "Six cents dollars sous ma porte, sans un mot. Si c'est Broussard qui recommence...", "mefiant", "méfiante, directe", "croise_les_bras")],
          choix=[("Broussard est mort. C'est votre père.", "pere"), ("Regardez l'écriture, sur l'enveloppe.", "pere")]),
   "pere": N([L("marie_louise", "Mort... Lundi soir ? Papa est passé chez moi à minuit. Il s'est lavé les mains pendant un quart d'heure.", "trouble", "la colère monte", "detourne_le_regard"),
              L("marie_louise", "Qu'est-ce qu'il a fait ? Non. D'abord : dites-moi qu'il n'a pas vendu sa trompette.", "emu", "angoisse")],
             choix=[("Sa montre, ses disques, et sa trompette ce matin.", "tout")]),
   "tout": N([L("marie_louise", "C'était à moi de payer. Le vieil idiot. Le vieil idiot magnifique.", "emu", "colère qui fond en larmes", "soupire"),
              L("marie_louise", "Où est-il ? ... Au bord de l'eau. Il y retourne, évidemment. Donnez-moi le reçu.", "presse", "décidée, pressée")])}},
}

h = collections.OrderedDict(
 titre="Le chien qui attend", ordre=1,
 resume="Une chienne attend place Jackson un trompettiste disparu depuis trois soirs. La veille, on a repêché un usurier dans le fleuve.",
 niveau="ville", duree="10 à 12 minutes", genres=["roman noir", "poursuite", "filature"], debut="ouverture",
 depart={"a": U(-3.5,-213), "cap": 115},
 decouverte={"a": CHIEN, "rayon": 650, "invite": "F  Une chienne attend là, toute seule",
             "presents": {"pistache": {"a": CHIEN, "cap": -75, "anim": "assis"}, "zephyrin": {"a": ZEPH, "cap": -55, "anim": "idle_neutral_02"}}},
 compagnon={"genre": "bete", "espece": "labrador", "robe": "chocolat", "nom": "Gumbo"},
 masquer_rencontres=["chien", "danse"],
 noms={"zephyrin": "Zéphyrin", "trosclair": "M. Gaston Trosclair", "gaston": "Dédé", "anatole": "Anatole", "marie_louise": "Marie-Louise", "narrateur": ""},
 acteurs=acteurs, etapes=etapes, dialogues=dialogues)

import sys; sys.path.insert(0, r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h")
import voix_pilote; voix_pilote.applique(h)
json.dump(h, open(r"E:/Cities/CityGame/unreal/VieuxCarre/Data/histoires/chien_qui_attend/histoire.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(etapes), "étapes", sum(len(n["lignes"]) for d in dialogues.values() for n in d["noeuds"].values()), "répliques de dialogue")
