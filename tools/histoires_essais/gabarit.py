import json, collections
def U(x, y, z=20): return [int(round(x*100)), int(round(-y*100)), z]
h = collections.OrderedDict()
h["//"] = "Gabarit : copier ce dossier sous un nouveau nom (sans « _ ») et tout remplacer. Les clés « // » sont des commentaires. Voir docs/HISTOIRES.md."
h.update(
 titre="Le paquet de Mme Fontenot", ordre=99, resume="Un paquet oublié sur le trottoir, à rendre avant le soir.",
 niveau="ville", duree="3 minutes", genres=["exemple"], debut="arrivee",
 depart={"a": U(-4, -216), "cap": 180},
 decouverte={"a": U(-8, -217), "rayon": 300, "invite": "F  Un paquet oublié", "presents": {"paquet": {"a": U(-8, -217)}}},
 noms={"dame": "Mme Fontenot"},
 acteurs={
  "dame": {"genre": "personne", "corps": "Female_Adult_02", "sexe": "F", "nom": "Mme Fontenot", "voix": "Dame âgée, voix haute et vive, parle vite et ne finit pas ses phrases ; « cher »."},
  "gamin": {"genre": "personne", "corps": "Male_Adult_01", "sexe": "M", "nom": "Clovis"},
  "paquet": {"genre": "decor", "pieces": [{"forme": "Cube", "taille": [26, 34, 18], "p": [0, 0, 9], "couleur": [0.22, 0.12, 0.05]},
                                           {"forme": "Cube", "taille": [27, 4, 19], "p": [0, 0, 9], "couleur": [0.4, 0.03, 0.02]}]}},
 etapes=collections.OrderedDict([
  ("arrivee", {"//": "cinéma : deux plans, une voix off", "type": "cinema", "nom": "gabarit",
     "presents": {"paquet": {"a": U(-8, -217)}, "dame": {"a": U(-20, -218), "cap": 0, "anim": "idle_waiting_01"}},
     "plans": [
       {"duree": 5, "de": ["paquet", 260, 180, 130], "vers": ["paquet", 190, 130, 100], "regarde": ["paquet", 0, 0, 10], "champ": 38,
        "actions": [{"t": 0.8, "qui": "narrateur", "dit": "Quelqu'un a oublié un paquet.", "duree": 3.5, "jeu": "posé"}]},
       {"duree": 5, "de": ["dame", 260, -90, 170], "regarde": ["dame", 0, 0, 140], "champ": 32, "fondu": True,
        "actions": [{"t": 1.0, "qui": "dame", "anim": "gestic_talk_nervous_01", "duree": 3}]}],
     "suite": "prendre"}),
  ("prendre", {"type": "prendre", "base": "arrivee", "objectif": "Ramassez le paquet", "objet": "paquet", "suite": "porter"}),
  ("porter", {"type": "porter", "base": "arrivee", "objectif": "Portez-le à la dame qui cherche", "vers": "dame", "rayon": 260,
              "//": "« presents » hérite de « base » ; le paquet reste en main",
              "presents": {"paquet": {"main": "joueur", "os": "hand_r", "decale": [8, 0, 0]}}, "suite": "donner"}),
  ("donner", {"type": "donner", "base": "porter", "objectif": "Donnez le paquet à Mme Fontenot", "qui": "dame", "objet": "paquet", "suite": "merci"}),
  ("merci", {"type": "scene", "duree": 6, "presents": {"dame": {"a": U(-20, -218), "regarde": "joueur"}, "paquet": {"main": "dame"}},
             "actions": [{"t": 0.3, "qui": "dame", "dit": "Oh, cher ! Mes pralines ! Je les avais... et puis le tramway... enfin !", "duree": 4.5, "jeu": "débit précipité, soulagée"},
                         {"t": 0.3, "qui": "dame", "anim": "gestic_talk_excited_01", "duree": 4.0}],
             "suite": "danse"}),
  ("danse", {"//": "une rencontre existante (Data/rencontres.json)", "type": "rencontre", "objectif": "Allez danser avec Zéphyrin, près de la grille",
             "rencontre": "danse", "ou": [-1100, 29700, 100], "suite": "soir"}),
  ("soir", {"type": "attendre", "objectif": "Attendez le soir", "moment": "soir", "invite": "F  Attendre le soir", "suite": "fuite"}),
  ("fuite", {"type": "fuir", "objectif": "Clovis veut les pralines : sauvez-vous jusqu'à la grille !", "qui": "gamin", "vers": U(4, -227), "vitesse": 300,
             "rayon": 350, "avance": 2.5, "moment": "soir", "presents": {"gamin": {"a": U(-16, -219), "cap": 0}}, "suite": "fin"}),
  ("fin", {"type": "fin", "titre": "Les pralines", "texte": "Elles ont survécu à tout, sauf au goûter.", "fin": "rendu"}),
 ]))
json.dump(h, open(r"E:/Cities/CityGame/unreal/VieuxCarre/Data/histoires/_gabarit/histoire.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
