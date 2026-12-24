"""Sons d'ambiance : `sons.json`, emplacements des sons tirés de la ville (voir docs/SONS.md).

    python tools/sons.py out/vieux_carre
        plan seul : city.json et vie.json (fonds par zone, cloches, fontaine, fanfare, musiciens, fleuve, circulation)
    blender -b --factory-startup -P tools/sons.py -- out/vieux_carre [--blend out/vieux_carre/ville.blend]
        ajoute ce que seule la scène connaît : climatiseurs, pigeons, néons, mules, drapeaux (nuages de points `pts_*`)
    python generate.py presets/vieux_carre.json --sons
        les deux à la suite (le second seulement si ville.blend existe)

Rien ici ne touche Unreal ni ville.blend : le fichier est à côté de vie.json, et la future étape `sons` de l'import le lira.
Le script vit dans tools/ (et non blender/ ni cityforge/) pour ne pas changer l'empreinte qui déclenche la reconstruction
de ville.blend. Il marche sans le dossier assets/ : les fichiers de son trouvés sont seulement listés.

Repère : celui de city.json et de vie.json (mètres, x est du plan, y haut du plan, z haut) ; Unreal : X = 100 x, Y = -100 y.
Heures : [début, fin] en heures décimales, la fin peut passer minuit ([20, 1] = de 20 h à 1 h).

Format 7 (« partition » : ce qu'on entend, où, quand, à quelle fréquence), en plus des clés du format 6 :
  espaces    lieux acoustiques (le moteur prend le plus petit qui contient l'auditeur) avec rt60 calculé (voir rt60_rue) ;
  densite    gain en dB heure par heure, par son de fond (interpolé, la journée boucle) ;
  evenements détails rares tirés par le moteur autour de l'auditeur ou le long d'un trajet ; heures = [début, fin, poids] ;
  sorties    bars et restaurants d'où sortent musique ou voix, aux bonnes heures, jamais deux musiques au même endroit.
"""
import array
import json
import math
import random
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "blender")]

FORMAT = "sons/7"
GRAINE = 41
NEF = 63.1                       # blender/cathedral.py : fond de la nef depuis le portail
CATH_D0, CLOCHER_D = 4.0, 3.45    # cathedral() : façade 4 m derrière l'origine du monument ; bell_tower : 3,45 m derrière la façade
CLOCHER_Z = 23.5                  # milieu des abat-sons (19,6 à 27,5 m), plus les deux socles de 0,16 m
FONTAINE_FY = 31.5                # blender/square.py, FY : centre du jardin + 31,5 m vers la cathédrale

# --------------------------------------------------------------------------- catalogue
# id -> genre (fond, source, pas, meteo), priorité de docs/SONS.md, variantes voulues, boucle, dossier attendu sous assets/sons/
CATALOGUE = {
    "fond_place_jour": ("fond", "P1", 1, True), "fond_place_nuit": ("fond", "P1", 1, True),
    "fond_insectes_jour": ("fond", "P1", 1, True), "fond_insectes_nuit": ("fond", "P1", 1, True),
    "fond_nef": ("fond", "P1", 1, True), "fond_rues": ("fond", "P2", 2, True), "fond_berge": ("fond", "P2", 1, True),
    "fond_bourbon_nuit": ("fond", "P3", 1, True), "fond_cours": ("fond", "P3", 1, True),
    "cloches_quart": ("source", "P1", 1, False), "cloches_heure": ("source", "P1", 1, False), "cloches_angelus": ("source", "P1", 1, False),
    "fontaine": ("source", "P1", 1, True), "pigeons_roucoulement": ("source", "P1", 5, False), "pigeons_envol": ("source", "P1", 4, False),
    "caleche_pas": ("source", "P1", 1, True), "caleche_roues": ("source", "P1", 1, True), "mule_ebrouement": ("source", "P1", 3, False),
    "mule_braiement": ("source", "P1", 2, False), "fanfare": ("source", "P1", 3, False),
    "musicien_trompette": ("source", "P2", 2, True), "musicien_saxophone": ("source", "P2", 2, True), "musicien_fanfare": ("source", "P2", 2, True),
    "musicien_guitare": ("source", "P2", 2, True), "musicien_tambour": ("source", "P2", 2, True), "musicien_chanteur": ("source", "P2", 2, True),
    "climatiseur": ("source", "P2", 3, True), "climatiseur_goutte": ("source", "P2", 2, False), "neon": ("source", "P3", 1, True),
    "natchez_orgue": ("source", "P2", 1, False), "corne_bateau": ("source", "P2", 3, False),
    "circulation_lointaine": ("source", "P2", 2, True), "sirene_lointaine": ("source", "P2", 2, False), "tramway_cloche": ("source", "P2", 1, False),
    "voix_passants": ("source", "P2", 10, False), "echafaudage": ("source", "P2", 4, False), "trousseau": ("source", "P2", 3, False),
    "porte_bois": ("source", "P2", 2, False), "chien_lointain": ("source", "P3", 3, False), "orgue_cathedrale": ("source", "P3", 1, False),
    "drapeau_vent": ("source", "P3", 2, True),
    "pas_brique": ("pas", "P1", 10, False), "pas_dalle": ("pas", "P1", 8, False), "pas_marbre": ("pas", "P1", 8, False),
    "pas_gravillon": ("pas", "P1", 8, False), "pas_bois": ("pas", "P1", 8, False), "pas_herbe": ("pas", "P2", 8, False),
    "pas_bitume": ("pas", "P2", 8, False), "pas_mouille": ("pas", "P2", 8, False), "carnet": ("source", "P2", 4, False),
    "pluie_legere": ("meteo", "P2", 1, True), "pluie_forte": ("meteo", "P2", 1, True), "pluie_galerie": ("meteo", "P2", 3, True),
    "tonnerre": ("meteo", "P2", 6, False), "vent": ("meteo", "P3", 2, True), "rafale": ("meteo", "P3", 4, False),
    "fond_feuillage": ("fond", "P2", 1, True), "mouette": ("source", "P2", 3, False), "voiture_moteur": ("source", "P1", 1, True),
    "voiture_roulement": ("source", "P1", 1, True), "terrasse": ("source", "P1", 2, True), "discussion_groupe": ("source", "P1", 4, True),
    "applaudissements": ("source", "P2", 2, False), "ventilateur": ("source", "P3", 1, True),
    "fanfare_trompette": ("source", "P1", 2, True), "fanfare_trombone": ("source", "P1", 2, True), "fanfare_saxophone": ("source", "P1", 2, True),
    "fanfare_souba": ("source", "P1", 2, True), "fanfare_caisse": ("source", "P1", 2, True), "fanfare_grosse_caisse": ("source", "P1", 2, True),
    "solo_trompette": ("source", "P1", 2, True), "solo_saxophone": ("source", "P1", 2, True), "solo_guitare": ("source", "P1", 2, True),
    # sorties des bars et restaurants (tools/synthese_sons.py, demandés par la partition)
    "musique_bar_jazz": ("source", "P1", 2, True), "musique_bar_blues": ("source", "P1", 2, True), "musique_bar_funk": ("source", "P1", 1, True),
    "musique_piano_bar": ("source", "P1", 1, True), "musique_napoleon": ("source", "P1", 1, True), "salle_bar": ("source", "P1", 2, True),
    "salle_restaurant": ("source", "P1", 2, True),
    # détails ponctuels (evenements)
    "velo_sonnette": ("source", "P2", 3, False), "velo_passage": ("source", "P2", 2, False), "diable_livraison": ("source", "P2", 3, False),
    "caisses_posees": ("source", "P2", 4, False), "rideau_metal": ("source", "P2", 3, False), "volet_bois": ("source", "P2", 4, False),
    "porte_clochette": ("source", "P2", 2, False), "conversation_balcon": ("source", "P2", 6, False), "rire": ("source", "P2", 5, False),
    "appel_voix": ("source", "P2", 4, False), "verre_pose": ("source", "P2", 4, False), "verres_trinquent": ("source", "P2", 3, False),
    "vaisselle_cuisine": ("source", "P2", 4, False), "balai_trottoir": ("source", "P2", 3, False), "jet_eau": ("source", "P2", 2, False),
    "chat_miaule": ("source", "P2", 2, False), "moineau": ("source", "P2", 6, False), "moqueur": ("source", "P2", 6, False),
    "tourterelle": ("source", "P2", 3, False), "cigale_seule": ("source", "P2", 3, False), "carillon_vent": ("source", "P2", 3, False),
    "camion_livraison": ("source", "P2", 2, False), "klaxon_lointain": ("source", "P2", 3, False), "moto_lointaine": ("source", "P2", 2, False),
    "tramway_passage": ("source", "P2", 2, False),
    "fond_ville": ("fond", "P3", 1, True), "fontaine_cour": ("source", "P3", 1, True),
}
# volume en jeu de chaque son (les WAV ont déjà des niveaux cohérents, tools/synthese_sons.py) ; absent : 1
VOLUMES = {"fond_place_jour": .8, "fond_place_nuit": .8, "fond_insectes_jour": .65, "fond_insectes_nuit": .7, "fond_feuillage": .6, "fond_nef": 1., "fond_rues": .6,
           "fond_berge": .75, "fond_bourbon_nuit": .6, "cloches_quart": .8, "cloches_heure": 1., "cloches_angelus": .85, "fontaine": .85,
           "pigeons_roucoulement": .6, "pigeons_envol": .8, "mouette": .55, "caleche_pas": 1., "caleche_roues": .8, "voiture_moteur": .7, "voiture_roulement": .7,
           "circulation_lointaine": .5, "sirene_lointaine": .35, "climatiseur": .5, "climatiseur_goutte": .5, "neon": .4, "drapeau_vent": .5, "terrasse": .65,
           "discussion_groupe": .55, "applaudissements": .6, "ventilateur": .5, "natchez_orgue": .7, "corne_bateau": .8, "carnet": .7,
           "musique_bar_jazz": 1.15, "musique_bar_blues": 1.05, "musique_bar_funk": 1.2, "musique_piano_bar": 1., "musique_napoleon": .7,
           "salle_bar": .65, "salle_restaurant": .55, "fond_ville": .3, "fontaine_cour": .5,
           "velo_sonnette": .5, "velo_passage": .5, "diable_livraison": .6, "caisses_posees": .55, "rideau_metal": .55, "volet_bois": .45,
           "porte_bois": .45, "porte_clochette": .4, "conversation_balcon": .5, "rire": .5, "appel_voix": .45, "verre_pose": .35,
           "verres_trinquent": .4, "vaisselle_cuisine": .4, "balai_trottoir": .45, "jet_eau": .5, "chien_lointain": .4, "chat_miaule": .3,
           "moineau": .35, "moqueur": .45, "tourterelle": .4, "cigale_seule": .4, "carillon_vent": .3, "camion_livraison": .55,
           "klaxon_lointain": .3, "moto_lointaine": .35, "tramway_passage": .7, "tramway_cloche": .55,
           "pas_brique": .8, "pas_dalle": .8, "pas_marbre": .85, "pas_gravillon": .8, "pas_bois": .8, "pas_herbe": .8, "pas_bitume": .75, "pas_mouille": .8}
# sons portés par les acteurs de la foule, trouvés en jeu par le greffon VCSons (musiciens : d'après le clip joué, « A_M_joue_trompette » -> joue_trompette) ;
# les chanteurs restent muets : une voix de synthèse sonnait faux
ACTEURS = {"musiciens": {"joue_trompette": {"solo": "solo_trompette", "fanfare": "fanfare_trompette"}, "joue_cuivre": {"solo": "solo_trompette", "fanfare": "fanfare_trompette"},
                         "joue_saxophone": {"solo": "solo_saxophone", "fanfare": "fanfare_saxophone"}, "joue_guitare": {"solo": "solo_guitare", "fanfare": "solo_guitare"},
                         "joue_trombone": {"fanfare": "fanfare_trombone"}, "joue_souba": {"fanfare": "fanfare_souba"}, "joue_tambour": {"fanfare": "fanfare_caisse"},
                         "joue_grosse_caisse": {"fanfare": "fanfare_grosse_caisse"}},
           "tempo_noire_s": 11.6666667 / 24, "boucle_temps": 96,
           "vehicules": ["caleche_pas", "caleche_roues", "voiture_moteur", "voiture_roulement"],
           "figurants": {"vc_activite=table": "terrasse", "vc_activite=discussion": "discussion_groupe"}}
# fichiers déjà téléchargés : id -> motifs sous assets/sons/ (docs/SONS.md, assets/CREDITS.md)
FICHIERS = {"pas_bois": ["pas_tinyworlds/wood*.ogg"], "pas_dalle": ["pas_tinyworlds/stone*.ogg"], "pas_gravillon": ["pas_tinyworlds/gravel*.ogg"],
            "pas_herbe": ["pas_tinyworlds/leaves*.ogg"], "pas_mouille": ["pas_tinyworlds/mud*.ogg"]}

# matériau du sol (nom Blender, ou préfixe d'un matériau d'Unreal) -> jeu de pas de Camille
SOLS = {"sidewalk": "pas_brique", "brickpave": "pas_brique", "brick": "pas_brique", "flagstone": "pas_dalle", "curb": "pas_dalle",
        "concrete_pavement": "pas_dalle", "aggregate": "pas_gravillon", "grass": "pas_herbe", "asphalt": "pas_bitume",
        "planks": "pas_bois", "wood": "pas_bois", "woods": "pas_bois", "M_marbre_": "pas_marbre", "M_sol_damier": "pas_marbre",
        "M_bois_": "pas_bois"}

ACOUSTIQUE = {"nef": {"reverberation_s": 5.5, "pre_delai_ms": 60, "etouffe_exterieur_hz": 700, "note": "grande nef en plâtre et marbre"},
              "rue_etroite": {"reverberation_s": .9, "pre_delai_ms": 12, "note": "rue bordée de façades de 2 à 4 étages"},
              "place": {"reverberation_s": .5, "pre_delai_ms": 25, "note": "lieu ouvert, façades lointaines (Cabildo, Pontalba)"},
              "berge": {"reverberation_s": .2, "pre_delai_ms": 0, "note": "plein air, eau"}}


# priorité (0..10) quand les voix manquent ; 5 par défaut
PRIORITES = {10: ("cloches_quart", "cloches_heure", "cloches_angelus", "pas_brique", "pas_dalle", "pas_marbre", "pas_gravillon", "pas_bois", "pas_herbe", "pas_bitume", "pas_mouille"),
             9: ("fanfare_trompette", "fanfare_trombone", "fanfare_saxophone", "fanfare_souba", "fanfare_caisse", "fanfare_grosse_caisse", "solo_trompette", "solo_saxophone", "solo_guitare"),
             8: ("fond_place_jour", "fond_place_nuit", "fond_rues", "fond_nef", "fond_berge", "fond_bourbon_nuit", "fond_ville", "caleche_pas", "pluie_legere", "pluie_forte", "tonnerre"),
             7: ("musique_bar_jazz", "musique_bar_blues", "musique_bar_funk", "musique_piano_bar", "musique_napoleon", "voiture_moteur", "natchez_orgue", "tramway_passage"),
             6: ("salle_bar", "salle_restaurant", "terrasse", "discussion_groupe", "fontaine", "fond_insectes_jour", "fond_insectes_nuit", "corne_bateau", "conversation_balcon"),
             3: ("climatiseur", "circulation_lointaine", "verre_pose", "verres_trinquent", "moineau", "carillon_vent", "chat_miaule", "fontaine_cour"),
             2: ("climatiseur_goutte", "neon", "drapeau_vent")}
# sons qui portent loin : l'air leur retire les aigus
AIR = {"cloches_quart", "cloches_heure", "cloches_angelus", "corne_bateau", "natchez_orgue", "sirene_lointaine", "chien_lointain", "klaxon_lointain",
       "moto_lointaine", "tramway_passage", "tramway_cloche", "appel_voix", "moqueur", "camion_livraison", "musique_bar_jazz", "musique_bar_blues",
       "musique_bar_funk", "musique_piano_bar", "fanfare_trompette", "fanfare_grosse_caisse", "solo_trompette"}


def r2(v):
    return round(float(v), 2)


class Frame:
    """Même repère que blender/meshbuf.py : s le long, d vers l'intérieur."""

    def __init__(self, o, a):
        self.o, self.u = o, (math.cos(a), math.sin(a))

    def p(self, s, d):
        return self.o[0] + self.u[0] * s - self.u[1] * d, self.o[1] + self.u[1] * s + self.u[0] * d


# --------------------------------------------------------------------------- plan seul
def depuis_plan(city, vie):
    lm = {l["type"]: l for l in city["landmarks"]}
    fonds, sources, groupes, attaches, acoustique = [], [], [], [], []
    rng = random.Random(city["seed"] * 13 + GRAINE)
    zones = {z["id"]: z for z in vie["densites"]["zones"]}
    if "jackson_square" in zones:
        z = zones["jackson_square"]
        for son, h in (("fond_place_jour", [8.5, 19.5]), ("fond_place_nuit", [19.5, 1.5])):
            fonds.append({"id": son, "son": son, "forme": "cercle", "centre": z["centre"], "rayon": z["rayon"], "fondu": 18., "heures": h,
                          "volume": 1., "profil": "standard"})
        fonds.append({"id": "feuillage_place", "son": "fond_feuillage", "forme": "cercle", "centre": z["centre"], "rayon": z["rayon"], "fondu": 25., "heures": [0., 24.],
                      "volume": .8, "note": "chênes et palmiers du square"})
        acoustique.append({"id": "place_jackson", "type": "place", "forme": "cercle", "centre": z["centre"], "rayon": z["rayon"]})
    xs, ys = city["bounds"][0::2], city["bounds"][1::2]
    tout = {"forme": "partout", "exterieur": True}
    fonds.append({"id": "rumeur", "son": "fond_ville", **tout, "heures": [0., 24.], "volume": .8, "note": "le calme de la ville, sous tout le reste"})
    if any(b["style"].startswith("creole") for b in city["buildings"][:50]):      # fin août en Louisiane (même test que cityforge/vie.py)
        fonds.append({"id": "insectes_jour", "son": "fond_insectes_jour", **tout, "heures": [11., 19.5], "volume": .55, "note": "cigales, plus fortes de 13 h à 17 h"})
        fonds.append({"id": "insectes_nuit", "son": "fond_insectes_nuit", **tout, "heures": [20., 6.], "volume": .6, "note": "criquets et sauterelles"})
    S = city["streets"]
    for cl in city["centerlines"]:                       # rues étroites : bande le long de l'axe, largeur de la rue
        st = S.get(cl["street"])
        if not st or st["class"] == "main" or st["width"] > 16:
            continue
        rid = f"rue_{len([f for f in fonds if f['son'] == 'fond_rues'])}"
        fonds.append({"id": rid, "son": "fond_rues", "forme": "bande", "points": [[r2(x), r2(y)] for x, y in cl["pts"]],
                      "demi_largeur": r2(st["width"] / 2), "fondu": 6., "heures": [0., 24.], "volume": .7, "rue": cl["street"],
                      "variante": rng.randrange(CATALOGUE["fond_rues"][2])})
        acoustique.append({"id": rid, "type": "rue_etroite", "forme": "bande", "points": [[r2(x), r2(y)] for x, y in cl["pts"]], "demi_largeur": r2(st["width"] / 2), "rue": cl["street"]})
        if cl["street"] == "Bourbon St":
            fonds.append({"id": "bourbon_" + rid, "son": "fond_bourbon_nuit", "forme": "bande", "points": [[r2(x), r2(y)] for x, y in cl["pts"]],
                          "demi_largeur": r2(st["width"] / 2 + 2), "fondu": 10., "heures": [11., 3.], "volume": 1., "profil": "nocturne"})
    jb = vie.get("berge")
    if jb:
        x0, x1 = jb["zone"]
        y_haut = jb["ys"] + 2.
        fonds.append({"id": "berge", "son": "fond_berge", "forme": "rectangle", "x": [r2(x0), r2(x1)], "y": [r2(jb["ys"] - jb["D"]["wharf"]), r2(y_haut)],
                      "fondu": 20., "heures": [0., 24.], "volume": .9})
        acoustique.append({"id": "berge", "type": "berge", "forme": "rectangle", "x": [r2(x0), r2(x1)], "y": [r2(jb["ys"] - jb["D"]["wharf"]), r2(y_haut)]})
        yf = jb["ys"] - jb["D"]["wharf"] - 60.             # le chenal, au-delà du quai
        sources.append({"id": "natchez", "son": "natchez_orgue", "x": r2(jb["xc"] - 150), "y": r2(yf), "z": 6., "portee": 900., "heures": [11., 11.5],
                        "declenchement": {"type": "horaire", "a": [11.0, 14.5]}, "note": "orgue à vapeur, une fois vers 11 h, une fois l'après-midi"})
        for k in range(6):
            sources.append({"id": f"mouette_{k}", "son": "mouette", "x": r2(x0 + (x1 - x0) * (k + .5) / 6), "y": r2(jb["ys"] - jb["D"]["wharf"] * rng.uniform(.3, 1.1)),
                            "z": r2(rng.uniform(5, 14)), "portee": 120., "heures": [6.5, 19.5], "declenchement": {"type": "hasard", "intervalle_s": [8, 45]}})
        for k in range(3):
            sources.append({"id": f"bateau_{k}", "son": "corne_bateau", "x": r2(jb["xc"] + rng.uniform(-500, 500)), "y": r2(yf - rng.uniform(0, 200)), "z": 5.,
                            "portee": 1500., "declenchement": {"type": "hasard", "intervalle_s": [240, 900]}})
    c = lm.get("st_louis_cathedral")
    if c:
        F = Frame(c["origin"], c["angle"])
        bx, by = F.p(0, CATH_D0 + CLOCHER_D)
        sources.append({"id": "cloches", "son": "cloches_heure", "x": r2(bx), "y": r2(by), "z": CLOCHER_Z + .32, "portee": 1200.,
                        "declenchement": {"type": "cloches", "quarts": "cloches_quart", "heures": "cloches_heure", "angelus": "cloches_angelus",
                                          "angelus_a": [6, 12, 18], "coups": "un par heure (1 à 12) après le carillon de l'heure", "silence": [22, 7]},
                        "note": "carillon fin à chaque quart d'heure ; coups d'heure de 7 h à 22 h"})
        nef = [list(map(r2, F.p(s, d))) for s, d in ((-12.5, CATH_D0 + .5), (12.5, CATH_D0 + .5), (12.5, CATH_D0 + NEF), (-12.5, CATH_D0 + NEF))]
        fonds.append({"id": "nef", "son": "fond_nef", "forme": "polygone", "points": nef, "fondu": 1.5, "heures": [0., 24.], "volume": 1., "interieur": True,
                      "exterieur_etouffe": True, "note": "dans la nef, les fonds du dehors passent par le filtre de `acoustique` (ville étouffée)"})
        acoustique.append({"id": "nef", "type": "nef", "forme": "polygone", "points": nef})
        ex, ey = F.p(0, CATH_D0 + .3)
        attaches.append({"son": "porte_bois", "objet": "portail de la cathédrale", "x": r2(ex), "y": r2(ey), "z": 1.5, "portee": 30.})
        attaches.append({"son": "orgue_cathedrale", "objet": "tribune de l'orgue (nef, au-dessus du portail)", "x": r2(ex), "y": r2(ey + 4), "z": 8.,
                         "portee": 120., "jours": ["dimanche"], "heures": [9.5, 11.], "note": "droits de la musique jouée à régler (docs/SONS.md)"})
    nap = lm.get("napoleon_house")
    if nap:
        F = Frame(nap["origin"], nap["angle"])
        vx, vy = F.p(0, nap["depth"] / 2)
        sources.append({"id": "ventilateur_napoleon", "son": "ventilateur", "x": r2(vx), "y": r2(vy), "z": 3.6, "portee": 9., "heures": [0., 24.],
                        "note": "ventilateurs de plafond de la salle"})
    sq = lm.get("jackson_square")
    if sq:
        F = Frame(sq["origin"], sq["angle"])
        fx, fy = F.p(0, sq["depth"] / 2 + FONTAINE_FY)
        sources.append({"id": "fontaine_jackson", "son": "fontaine", "x": r2(fx), "y": r2(fy), "z": .9, "portee": 28., "heures": [0., 24.],
                        "note": "même centre que unreal/scripts/fontaine.py"})
        # fanfare de Wendell : devant la grille côté cathédrale (docs/HISTOIRE.md, lundi 21 h)
        P, N = vie["pietons"], vie["pietons"]["noeuds"]
        grille = {i for e in P["aretes"] if e["type"] == "grille" for i in (e["a"], e["b"])}
        gx, gy = F.p(0, sq["depth"])
        if grille:
            n = min(grille, key=lambda i: math.hypot(N[i]["x"] - gx, N[i]["y"] - gy))
            gx, gy = N[n]["x"], N[n]["y"] + 3.
        sources.append({"id": "fanfare_wendell", "son": "fanfare", "x": r2(gx), "y": r2(gy), "z": 1.4, "portee": 160., "heures": [20.75, 23.],
                        "personnage": "wendell", "note": "droits à régler : enregistrement libre de l'interprète, ou musique jouée pour le jeu"})
    for a in vie["activites"]:
        if a["type"] == "musicien":
            h = [11., 15.] if a.get("rue") != "Quai" else [10., 18.]
            sources.append({"id": f"musicien_{len([s for s in sources if s['son'].startswith('musicien_')])}", "son": "musicien_" + a["style"],
                            "x": a["x"], "y": a["y"], "z": 1.3, "portee": 45., "heures": h, "rue": a.get("rue"), "variante": rng.randrange(2)})
    # circulation lointaine : le long des grands axes (Canal, Rampart, Esplanade...), un point tous les 90 m
    for cl in city["centerlines"]:
        st = S.get(cl["street"])
        if not st or st["class"] != "main":
            continue
        for p, q in zip(cl["pts"], cl["pts"][1:]):
            L = math.dist(p, q)
            for k in range(int(L // 90) + 1):
                t = (k + .5) / (int(L // 90) + 1)
                sources.append({"id": f"circulation_{len([s for s in sources if s['son'] == 'circulation_lointaine'])}", "son": "circulation_lointaine",
                                "x": r2(p[0] + (q[0] - p[0]) * t), "y": r2(p[1] + (q[1] - p[1]) * t), "z": 1., "portee": 220., "heures": [6., 24.],
                                "rue": cl["street"], "profil": "standard", "variante": rng.randrange(2)})
    attaches += [
        {"son": "caleche_pas", "objet": "calèches en marche (unreal/scripts/foule.py, BP_Caleche)", "portee": 40., "note": "vitesse de lecture selon la vitesse"},
        {"son": "caleche_roues", "objet": "calèches en marche", "portee": 30.},
        {"son": "voix_passants", "objet": "passants (BP_Passant)", "portee": 12., "declenchement": {"type": "hasard", "intervalle_s": [20, 90]},
         "note": "rires, appels, sans paroles nettes ; plus souvent dans les groupes (`vc_groupe`)"},
        {"son": "echafaudage", "objet": "échafaudage du bas-côté ouest (intérieur)", "portee": 25., "heures": [8., 17.]},
        {"son": "trousseau", "objet": "Hippolyte (personnage)", "portee": 8., "declenchement": {"type": "geste", "geste": "ouvrir"}},
        {"son": "carnet", "objet": "Camille (carnet)", "declenchement": {"type": "jeu", "quand": "ouverture du carnet, indice noté"}},
    ]
    return fonds, sources, groupes, attaches, acoustique


# --------------------------------------------------------------------------- scène
def grappes(pts, maille):
    """Regroupe des points par mailles carrées : [(x, y, z, nombre)]."""
    g = {}
    for x, y, z, *_ in pts:
        k = (int(x // maille), int(y // maille))
        a = g.setdefault(k, [0., 0., 0., 0])
        a[0] += x
        a[1] += y
        a[2] += z
        a[3] += 1
    return [(a[0] / a[3], a[1] / a[3], a[2] / a[3], a[3]) for _, a in sorted(g.items())]


def depuis_scene(pts, sources, groupes, attaches):
    """`pts` : module -> liste de (x, y, z, rot), lus dans ville.blend (blender/vie.py, lire_points)."""
    clim = [p for k, a in pts.items() if k.startswith("clim") or k.startswith("toit_ac") for p in a]
    if clim:
        groupes.append({"id": "climatiseurs", "son": "climatiseur", "points": [[r2(x), r2(y), r2(z)] for x, y, z, *_ in clim], "portee": 14.,
                        "voix_max": 6, "heures": [0., 24.], "volume_selon_heure": {"0": .5, "10": .8, "14": 1., "19": .8, "23": .6},
                        "variantes": "tirée par point (graine fixe)", "goutte": {"son": "climatiseur_goutte", "part": .15}})
    pig = [p for k, a in pts.items() if k.startswith("pigeon") for p in a]
    for i, (x, y, z, n) in enumerate(grappes(pig, 20.)):
        if n >= 4:
            sources.append({"id": f"pigeons_{i}", "son": "pigeons_roucoulement", "x": r2(x), "y": r2(y), "z": r2(z), "portee": 18., "nombre": n, "heures": [6., 20.5],
                            "declenchement": {"type": "hasard", "intervalle_s": [6, 25]},
                            "envol": {"son": "pigeons_envol", "si_camille_a_moins_de": 2.5, "note": "avec l'envol d'oiseaux.py quand il existe"}})
    neons = [p for k, a in pts.items() if k.startswith("neon:") for p in a]
    if neons:
        groupes.append({"id": "neons", "son": "neon", "points": [[r2(x), r2(y), r2(z)] for x, y, z, *_ in neons], "portee": 4., "voix_max": 3, "heures": [19., 3.]})
    for i, (x, y, z, *_r) in enumerate(pts.get("mule", ())):
        sources.append({"id": f"mule_{i}", "son": "mule_ebrouement", "x": r2(x), "y": r2(y), "z": r2(z) + 1.2, "portee": 25., "heures": [8., 23.],
                        "declenchement": {"type": "hasard", "intervalle_s": [25, 90]}, "rare": {"son": "mule_braiement", "part": .08}})
    flags = [p for k, a in pts.items() if k.startswith("flag_") or k == "pennant" for p in a]
    if flags:
        groupes.append({"id": "drapeaux", "son": "drapeau_vent", "points": [[r2(x), r2(y), r2(z)] for x, y, z, *_ in flags], "portee": 6., "voix_max": 3,
                        "volume_selon_vent": True, "note": "suit MPC_Vent (tissus.py)"})


# --------------------------------------------------------------------------- partition (format 7)
def rues(city):
    """Tronçons de rue avec leur largeur (façade à façade) et la hauteur moyenne des façades qui les bordent."""
    S = city["streets"]
    fac = {}                                                       # rue -> [(milieu, longueur, hauteur)]
    for b in city["buildings"]:
        for v in b["volumes"]:
            pts, aretes = v["poly"]["pts"], v["poly"]["edges"]
            for i, nom in enumerate(aretes):
                if nom:
                    a, c = pts[i], pts[(i + 1) % len(pts)]
                    fac.setdefault(nom, []).append((((a[0] + c[0]) / 2, (a[1] + c[1]) / 2), math.dist(a, c), v["height"]))
    out = []
    for cl in city["centerlines"]:
        st = S.get(cl["street"])
        if not st:
            continue
        for p, q in zip(cl["pts"], cl["pts"][1:]):
            L = math.dist(p, q)
            if L < 8:
                continue
            u = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
            tot = poids = 0.
            for m, l, h in fac.get(cl["street"], ()):
                t = (m[0] - p[0]) * u[0] + (m[1] - p[1]) * u[1]
                d = abs((m[0] - p[0]) * u[1] - (m[1] - p[1]) * u[0])
                if 0 <= t <= L and d <= st["width"] / 2 + 3:
                    tot, poids = tot + h * l, poids + l
            out.append({"rue": cl["street"], "p": p, "q": q, "u": u, "W": st["width"], "H": tot / poids if poids else 0.})
    return out


def rt60_rue(w, h):
    """Sabine par mètre de rue : V = W.H ; surface absorbante = 2 façades (0,15 : enduit, volets, baies) + chaussée (0,03) + ciel (1)."""
    return 0.161 * w * h / (2 * h * .15 + w * .03 + w)


def bande_poly(p, q, demi):
    L = math.dist(p, q)
    n = (-(q[1] - p[1]) / L * demi, (q[0] - p[0]) / L * demi)
    return [[r2(p[0] + n[0]), r2(p[1] + n[1])], [r2(q[0] + n[0]), r2(q[1] + n[1])], [r2(q[0] - n[0]), r2(q[1] - n[1])], [r2(p[0] - n[0]), r2(p[1] - n[1])]]


def espace(liste, ident, kind, poly, z, rt60, humide, dehors=20000, porte=()):
    liste.append({"id": ident, "type": kind, "polygone": poly, "z": [r2(z[0]), r2(z[1])], "rt60": r2(rt60), "humide": r2(humide),
                  "passe_bas_dehors": int(dehors), "porte": [[r2(v) for v in p] for p in porte]})


def galeries_plan(city, E):
    """Sous les galeries : la bande du trottoir devant les façades qui portent une galerie, façades voisines réunies."""
    lignes = {}
    for b in city["buildings"]:
        if b["look"].get("gallery") != "gallery":
            continue
        for v in b["volumes"]:
            pts, aretes = v["poly"]["pts"], v["poly"]["edges"]
            sens = 1 if sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(pts, pts[1:] + pts[:1])) > 0 else -1
            for i, nom in enumerate(aretes):
                a, c = pts[i], pts[(i + 1) % len(pts)]
                L = math.dist(a, c)
                if not nom or L < 2:
                    continue
                n = (sens * (c[1] - a[1]) / L, -sens * (c[0] - a[0]) / L)            # vers la rue
                axe = 0 if abs(n[0]) < abs(n[1]) else 1                               # 0 : façade le long de x
                cle = (nom, axe, 1 if n[1 - axe] > 0 else -1, round((a[1 - axe] + c[1 - axe]) / 2 / 1.5))
                lignes.setdefault(cle, []).append((min(a[axe], c[axe]), max(a[axe], c[axe]), (a[1 - axe] + c[1 - axe]) / 2, v["ground_h"]))
    k = 0
    for (nom, axe, sens, _), seg in sorted(lignes.items()):
        seg.sort()
        runs = [list(seg[0])]
        for a, c, o, h in seg[1:]:
            if a <= runs[-1][1] + 1.:
                runs[-1][1] = max(runs[-1][1], c)
            else:
                runs.append([a, c, o, h])
        for a, c, o, h in runs:
            if c - a < 8:
                continue
            coins = [(a, o), (c, o), (c, o + sens * 2.5), (a, o + sens * 2.5)]
            poly = [[r2(x), r2(y)] if axe == 0 else [r2(y), r2(x)] for x, y in coins]
            # V = 2,5 x h par mètre ; A = plafond de bois, mur, sol et la face ouverte sur la rue
            T = .161 * 2.5 * h / (2.5 * (.1 + .03) + h * .12 + h * 1.0)
            espace(E, f"galerie_{k}", "galerie", poly, (0, h), T, .45, 9000)
            k += 1


def cours_plan(city):
    """Cœurs d'îlots : (identifiant, polygone, centre, arbre le plus proche du centre)."""
    pris = {l.get("block") for l in city["landmarks"]}
    arbres = sorted(tuple(p["pos"]) for p in city["props"] if p["type"] == "courtyard_tree")
    out = []
    for bl in city["blocks"]:
        if bl["kind"] != "built" or bl["id"] in pris:
            continue
        pts = bl["land"]["pts"]
        cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        demi = [(max(p[k] for p in pts) - min(p[k] for p in pts)) / 2 for k in (0, 1)]
        if min(demi) < 20:
            continue
        f = [(d - 15.) / d for d in demi]                          # les maisons sur rue font une quinzaine de mètres
        poly = [[r2(cx + (x - cx) * f[0]), r2(cy + (y - cy) * f[1])] for x, y in pts]
        a = min(arbres, key=lambda t: math.dist(t, (cx, cy)), default=None)
        out.append((f"cour_{len(out)}", poly, (cx, cy), a if a and math.dist(a, (cx, cy)) < 25 else None))
    return out


def espaces_plan(city, vie):
    E = []
    lm = {l["type"]: l for l in city["landmarks"]}
    for k, r in enumerate(rues(city)):
        W, H = r["W"], r["H"]
        if H < 2:
            continue
        kind = "rue_etroite" if W <= 14 and H / W >= .5 else "rue_large"
        espace(E, f"rue_{k}", kind, bande_poly(r["p"], r["q"], W / 2), (0, H + 1), rt60_rue(W, H), .55 * H / (H + W))
    galeries_plan(city, E)
    for ident, poly, *_ in cours_plan(city):
        # cour : quatre murs d'environ 7 m, ciel ouvert, feuillages ; V / A d'une cour type de 10 x 14 m
        espace(E, ident, "cour", poly, (0, 9), .161 * 140 * 7 / (48 * 7 * .1 + 140 * .06 + 140), .4, 2500)
    sq = lm.get("jackson_square")
    if sq:
        F = Frame(sq["origin"], sq["angle"])
        w, D = sq["width"] / 2, sq["depth"]
        # Sabine ne vaut pas pour un lieu si ouvert : durée d'un écho lointain (façades à 50 m, 0,3 s d'aller-retour), presque sec
        espace(E, "place_jackson", "place", [list(map(r2, F.p(s, d))) for s, d in ((-w, 0), (w, 0), (w, D), (-w, D))], (0, 25), .9, .1)
    jb = vie.get("berge")
    if jb:
        x0, x1 = jb["zone"]
        y0, y1 = jb["ys"] - jb["D"]["wharf"], jb["ys"] + 2.
        espace(E, "berge", "berge", [[r2(x0), r2(y0)], [r2(x1), r2(y0)], [r2(x1), r2(y1)], [r2(x0), r2(y1)]], (0, 20), .2, .05)
    c = lm.get("st_louis_cathedral")
    if c:
        F = Frame(c["origin"], c["angle"])
        poly = [list(map(r2, F.p(s, d))) for s, d in ((-12.5, CATH_D0 + .5), (12.5, CATH_D0 + .5), (12.5, CATH_D0 + NEF), (-12.5, CATH_D0 + NEF))]
        # nef : V = 25 x 59 x 20 = 29 500 m3 ; A = environ 850 m2 (marbre, plâtre, bancs, galeries) : 0,161 V / A = 5,6 s
        espace(E, "nef", "nef", poly, (0, 22), .161 * 29500 / 850, .75, 700, [(*F.p(0, CATH_D0), 1.6)])
        w = c["width"] / 2
        for nom, s0, s1 in (("cabildo", -w + 1, -19.2), ("presbytere", 19.2, w - 1)):
            poly = [list(map(r2, F.p(s, d))) for s, d in ((s0, 1.2), (s1, 1.2), (s1, 4.8), (s0, 4.8))]
            # loggia des arcades : 3,6 x 5,6 m, mur et voûte d'enduit, arches ouvertes (0,6 de la façade)
            espace(E, "porche_" + nom, "porche", poly, (0, 5.8), .161 * 20 / (5.6 * .1 + 7.2 * .05 + 5.6 * .6), .5, 6000,
                   [(*F.p(s0 + (s1 - s0) * k / 4, 1.2), 2.) for k in (1, 2, 3)])
    n = lm.get("napoleon_house")
    if n:
        F = Frame(n["origin"], n["angle"])
        w, D = n["width"] / 2, n["depth"]
        xs = [F.p(s, d) for s, d in ((-w, 0), (w, 0), (w, D * .62), (-w, D * .62))]
        # salle : 12,6 x 18 x 4,5 m ; A = sol, plafond de bois, murs anciens, tables et clients, environ 190 m2
        espace(E, "napoleon_salle", "interieur", [list(map(r2, p)) for p in xs], (0, 4.6), .161 * 12.6 * 18 * 4.5 / 190, .5, 1200,
               [(*F.p(0, 0), 1.5)])
    return E


def densite():
    """Gain en dB heure par heure (interpolé, la journée boucle), en plus du volume du catalogue."""
    return {
        "fond_ville": [[0, -6], [4, -9], [7, -2], [12, 0], [18, 0], [23, -3]],
        "fond_rues": [[0, -11], [3, -16], [5, -13], [6, -9], [8, -4], [10, -2], [13, -5], [15, -4], [17, -2], [19, -3], [22, -7]],
        "fond_place_jour": [[6, -14], [8.5, -7], [10, -2], [12, -3], [13.5, -6], [15, -3], [17, -1], [19.5, -3]],
        "fond_place_nuit": [[19.5, -3], [21, 0], [23, -5], [1.5, -14]],
        "fond_bourbon_nuit": [[11, -17], [14, -13], [17, -10], [18.5, -8], [20, -4], [22, 0], [0, 0], [1.5, -4], [3, -14]],
        "fond_insectes_jour": [[11, -10], [13, -1], [15, 0], [17, -3], [19.5, -12]],
        "fond_insectes_nuit": [[20, -8], [22, -1], [2, 0], [5, -5], [6, -12]],
        "fond_feuillage": [[0, -3], [6, -3], [12, 0], [16, 1], [20, -2]],
        "fond_berge": [[0, -6], [5, -8], [8, -1], [18, 0], [23, -4]],
        "fond_nef": [[0, -6], [7, -3], [10, 0], [17, -1], [20, -5]],
        "circulation_lointaine": [[0, -10], [6, -4], [8, 0], [18, 0], [22, -5]],
        "climatiseur": [[0, -7], [9, -3], [14, 0], [18, -1], [23, -5]],
    }


# enseigne au néon (blender/night.py, NEONS ; toutes rue Bourbon) -> (son, heures)
NEON_SORTIES = {0: ("musique_bar_jazz", [17., 2.]), 1: ("musique_bar_blues", [19., 2.5]), 2: ("musique_bar_funk", [12., 3.]), 3: ("salle_restaurant", [11., 23.]),
                4: ("musique_piano_bar", [18., 2.]), 6: ("salle_restaurant", [11., 22.5]), 7: ("salle_bar", [11., 4.])}
# enseigne peinte (blender/signs.py, SHOPS) -> (son, heures, nombre au plus dans le quartier)
ENSEIGNE_SORTIES = {4: ("musique_bar_jazz", [15., 1.], 3), 13: ("salle_bar", [15., 1.], 4), 9: ("salle_restaurant", [11., 23.], 4),
                    6: ("salle_restaurant", [11., 22.], 3), 2: ("salle_restaurant", [7., 17.], 4), 12: ("salle_restaurant", [7., 14.], 3),
                    16: ("musique_piano_bar", [18., 0.], 2), 15: ("musique_bar_blues", [10., 18.], 1)}
ECART_MUSIQUE, ECART_VOIX, ECART_MUSICIEN = 46., 18., 40.
PORTEE_SORTIE = {"musique": 26., "salle": 16.}


def chevauche(a, b):
    """Deux plages [début, fin] (la fin peut passer minuit) ont-elles une heure commune ?"""
    def q(h):
        return {k % 96 for k in range(int(h[0] * 4), int((h[1] if h[1] > h[0] else h[1] + 24) * 4))}
    return bool(q(a) & q(b))


def candidats_plan(city, graine):
    """Sans la scène : des devantures tirées du plan (boutiques sur rue), à défaut des enseignes."""
    rng = random.Random(graine)
    out = []
    creole = any(b["style"].startswith("creole") for b in city["buildings"][:50])
    for b in city["buildings"]:
        v = b["volumes"][0]
        pts, aretes = v["poly"]["pts"], v["poly"]["edges"]
        if not b["look"].get("shop") or b.get("street") not in aretes or rng.random() > .3:
            continue
        i = aretes.index(b["street"])
        a, c = pts[i], pts[(i + 1) % len(pts)]
        if math.dist(a, c) < 4:
            continue
        if creole and b["street"] == "Bourbon St":
            son, h = NEON_SORTIES[rng.choice((0, 1, 2, 3, 4, 7))]
        else:
            son, h = rng.choice((("salle_restaurant", [11., 22.5]), ("salle_bar", [16., 1.]), ("salle_restaurant", [7., 17.]),
                                 *((("musique_bar_jazz", [17., 1.]),) if creole else (("musique_piano_bar", [18., 0.]),))))
        out.append((son, h, ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2), b["street"]))
    rng.shuffle(out)
    return out


def sorties_de(city, vie, scene):
    """Bars et restaurants : sur les vraies enseignes de la scène, sinon sur des devantures du plan.
    Deux musiques d'heures communes sont à 46 m au moins (portée 26 m) et à 40 m d'un musicien de rue."""
    lignes = rues(city)

    def pied(x, y):
        best = None
        for r in lignes:
            p, u = r["p"], r["u"]
            t = min(max((x - p[0]) * u[0] + (y - p[1]) * u[1], 0.), math.dist(p, r["q"]))
            c = (p[0] + u[0] * t, p[1] + u[1] * t)
            d = math.dist((x, y), c)
            if best is None or d < best[0]:
                best = (d, c, r)
        return best

    cand = []
    for cle, liste in sorted(scene.items()):
        kind, k = cle.split(":")
        k = int(k)
        table = NEON_SORTIES if kind == "neon" else ENSEIGNE_SORTIES
        if k not in table:
            continue
        for p in sorted(liste):
            cand.append((0 if kind == "neon" else 1, cle, table[k][0], table[k][1], (p[0], p[1]), None if kind == "neon" else (k, table[k][2])))
    # les néons d'abord (rue Bourbon), puis les enseignes du centre vers les bords
    c0 = (4.6, -200.)
    cand.sort(key=lambda c: (c[0], math.dist(c[4], c0) if c[0] else c[4][0]))
    if not cand:
        cand = [(0, "plan", son, h, p, None) for son, h, p, _ in candidats_plan(city, city["seed"] * 7 + GRAINE)]
    musiciens = [(a["x"], a["y"]) for a in vie["activites"] if a["type"] == "musicien"]
    out, compte, rng = [], {}, random.Random(city["seed"] * 31 + GRAINE)

    def pose_sortie(ident, son, h, x, y, z, nx, ny, ouverture):
        out.append({"id": ident, "point": [r2(x), r2(y), r2(z)], "normale": [r2(nx), r2(ny)], "son": son, "heures": h, "ouverture": r2(ouverture),
                    "portee": PORTEE_SORTIE["musique" if son.startswith("musique") else "salle"], "variante": len([o for o in out if o["son"] == son])})

    nap = next((l for l in city["landmarks"] if l["type"] == "napoleon_house"), None)
    if nap:
        F = Frame(nap["origin"], nap["angle"])
        n = (F.u[1], -F.u[0])                                      # vers la rue de Chartres
        # au fond de la salle, tournées vers la porte : claires à l'intérieur comme devant l'entrée
        pose_sortie("napoleon_musique", "musique_napoleon", [11., 0.], *F.p(2.4, 11.), 1.8, *n, .9)
        pose_sortie("napoleon_salle", "salle_restaurant", [11., 0.], *F.p(-1.5, 6.), 1.4, *n, 1.)
    for _, cle, son, h, (x, y), quota in cand:
        if len(out) >= 46:
            break
        if quota and compte.get(quota[0], 0) >= quota[1]:
            continue
        musique = son.startswith("musique")
        d, pc, r = pied(x, y)
        if d < 1 or d > r["W"] / 2 + 8:
            continue
        if any(math.dist((x, y), o["point"][:2]) < (ECART_MUSIQUE if musique and o["son"].startswith("musique") and chevauche(h, o["heures"]) else ECART_VOIX) for o in out):
            continue
        if musique and any(math.dist((x, y), m) < ECART_MUSICIEN for m in musiciens):
            continue
        if quota:
            compte[quota[0]] = compte.get(quota[0], 0) + 1
        nx, ny = (pc[0] - x) / d, (pc[1] - y) / d
        pose_sortie(f"sortie_{len(out)}", son, h, x + nx * .2, y + ny * .2, 1.7, nx, ny, rng.uniform(.65, 1.) if musique else rng.uniform(.55, .9))
    return out


def grappes_tables(vie, rayon=18.):
    """Terrasses : centres des paquets de tables de vie.json (scène seulement)."""
    out = []
    for a in vie["activites"]:
        if a["type"] != "table":
            continue
        for g in out:
            if math.dist((a["x"], a["y"]), g[0]) < rayon:
                g[1] += 1
                break
        else:
            out.append([(a["x"], a["y"]), 1])
    return [g[0] for g in out if g[1] >= 3]


def evenements_de(city, vie, scene):
    """Détails rares. intervalle_s : entre deux, au poids 1 ; le poids d'une plage divise la fréquence."""
    x0, y0, x1, y1 = city["bounds"]
    partout = {"point": [r2((x0 + x1) / 2), r2((y0 + y1) / 2)], "rayon": r2(math.hypot(x1 - x0, y1 - y0) / 2 + 100)}
    creole = any(b["style"].startswith("creole") for b in city["buildings"][:50])
    E = []

    def ev(ident, sons, heures, intervalle, distance, hauteur, zone=partout, **kw):
        E.append({"id": ident, "sons": [[s, p] for s, p in sons], "son": [s for s, _ in sons], "zone": zone, "heures": heures, "intervalle_s": intervalle,
                  "distance_m": distance, "hauteur_m": hauteur, **kw})

    # oiseaux : le choeur de l'aube, puis quelques-uns le soir
    ev("moineaux", [("moineau", 1.)], [[5.7, 8., 1.], [8., 11., .45], [11., 17., .15], [17.5, 20., .6]], [15, 42], [4, 25], 3.)
    ev("aube_chanteurs", [("moqueur", .65), ("tourterelle", .35)] if creole else [("tourterelle", 1.)], [[5.5, 8., 1.], [8., 11., .4], [17., 20., .3]], [35, 95], [12, 45], 8.)
    if creole:
        ev("moqueur_nuit", [("moqueur", 1.)], [[1., 5.5, 1.]], [110, 300], [25, 60], 9., meteo="sec")
        ev("cigale_arbre", [("cigale_seule", 1.)], [[11., 13., .5], [13., 17., 1.], [17., 19.5, .6]], [35, 100], [8, 30], 6., meteo="sec")
    # réveil et livraisons
    ev("livraison", [("diable_livraison", .5), ("caisses_posees", .5)], [[6., 10., 1.], [10., 12., .5], [14., 16., .25]], [80, 200], [8, 35], .4, meteo="sec")
    ev("camion", [("camion_livraison", 1.)], [[5.5, 9., 1.], [9., 11., .4]], [200, 500], [30, 90], 1.2)
    ev("ouverture_boutiques", [("rideau_metal", .5), ("volet_bois", .5)], [[7., 10., 1.], [17.5, 19., .35], [22., 0.5, .35]], [110, 300], [8, 30], 1.8)
    ev("lavage_trottoir", [("balai_trottoir", .65), ("jet_eau", .35)], [[6., 9., 1.], [9., 10.5, .3]], [130, 340], [7, 28], .2, meteo="sec")
    ev("porte_boutique", [("porte_clochette", 1.)], [[9., 12., .8], [12., 14., .5], [14., 19., 1.]], [90, 230], [5, 18], 1.6)
    ev("porte_maison", [("porte_bois", 1.)], [[6.5, 9., .8], [9., 17., .4], [17., 20., .8], [20., 0., .4]], [110, 280], [6, 25], 1.4)
    ev("velo", [("velo_passage", .7), ("velo_sonnette", .3)], [[6.5, 9., .8], [9., 12., .8], [12., 15., .4], [15., 19., 1.], [19., 23., .5]], [90, 240], [5, 25], 1., meteo="sec", vitesse_ms=4.)
    # la vie aux galeries et dans la rue
    ev("balcon", [("conversation_balcon", 1.)], [[8., 11., .4], [11., 16., .15], [17., 23., 1.], [23., 1.5, .35]], [70, 170], [8, 22], 4.6, meteo="sec")
    ev("rire_loin", [("rire", 1.)], [[11., 17., .35], [17., 1., 1.], [1., 3., .3]], [70, 180], [15, 45], 1.7)
    ev("appel", [("appel_voix", 1.)], [[8., 12., .7], [12., 16., .35], [16., 20., 1.]], [180, 450], [25, 70], 1.7)
    ev("chien", [("chien_lointain", 1.)], [[6., 9., 1.], [9., 17., .4], [17., 23., .8], [23., 6., .2]], [180, 450], [45, 130], 1.)
    # la ville au loin
    ev("klaxon", [("klaxon_lointain", 1.)], [[7., 19., 1.], [19., 1., .5]], [180, 500], [80, 220], 1.5)
    ev("moto", [("moto_lointaine", 1.)], [[8., 18., .5], [18., 2., 1.]], [240, 600], [60, 160], 1.)
    ev("sirene", [("sirene_lointaine", 1.)], [[7., 19., .5], [19., 3., 1.], [3., 7., .25]], [420, 1300], [250, 600], 3.)
    # Bourbon, le soir : des cercles le long de la rue (rayon 52 m tous les 100 m)
    k = 0
    for cl in city["centerlines"]:
        if cl["street"] != "Bourbon St":
            continue
        for p, q in zip(cl["pts"], cl["pts"][1:]):
            L = math.dist(p, q)
            n = max(int(round(L / 100.)), 1)
            for i in range(n):
                t = (i + .5) / n
                z = {"point": [r2(p[0] + (q[0] - p[0]) * t), r2(p[1] + (q[1] - p[1]) * t)], "rayon": 52}
                ev(f"bourbon_eclats_{k}", [("rire", .6), ("appel_voix", .25), ("verres_trinquent", .15)], [[18., 21., .4], [21., 2., 1.], [2., 3.5, .3]], [11, 30], [6, 28], 1.8, z)
                ev(f"bourbon_balcon_{k}", [("conversation_balcon", .7), ("rire", .3)], [[19., 2., 1.]], [40, 100], [7, 20], 4.8, z, meteo="sec")
                k += 1
    # terrasses : verres et cuisine, seulement près des tables
    for i, c in enumerate(grappes_tables(vie)):
        z = {"point": [r2(c[0]), r2(c[1])], "rayon": 14}
        ev(f"terrasse_verres_{i}", [("verre_pose", .75), ("verres_trinquent", .25)], [[8., 11., .5], [11., 14.5, 1.], [14.5, 17., .5], [17., 23., 1.]], [12, 35], [2, 11], .8, z, meteo="sec")
        ev(f"terrasse_cuisine_{i}", [("vaisselle_cuisine", 1.)], [[7., 10., .7], [11., 14.5, 1.], [18., 22.5, 1.]], [60, 150], [6, 14], 1.4, z)
    # cours : le calme, un carillon à vent, parfois un chat (zone = tous les espaces de ce type)
    ev("cour_carillon", [("carillon_vent", .8), ("chat_miaule", .2)], [[0., 24., 1.]], [90, 260], [4, 14], 2.4, "cour")
    # place Jackson : envols, et un appel de vendeur de temps en temps
    sq = next((l for l in city["landmarks"] if l["type"] == "jackson_square"), None)
    if sq:
        F = Frame(sq["origin"], sq["angle"])
        z = {"point": [r2(v) for v in F.p(0, sq["depth"] / 2)], "rayon": r2(sq["width"] / 2)}
        ev("place_envol", [("pigeons_envol", 1.)], [[7., 11., 1.], [11., 19., .6]], [50, 160], [8, 25], .5, z)
        ev("place_cigales", [("cigale_seule", 1.)], [[12., 18.5, 1.]], [25, 60], [8, 30], 7., z, meteo="sec")
        ev("place_velo", [("velo_sonnette", 1.)], [[9., 19., 1.]], [90, 240], [10, 35], 1., z, meteo="sec")
    # tramway ancien de la berge : il longe la promenade, côté fleuve des gradins
    jb = vie.get("berge")
    if jb:
        y = jb["ys"] - jb["D"]["rail"]
        a, b = jb["zone"]
        for ident, pts in (("tramway_aval", [[a, y], [b, y]]), ("tramway_amont", [[b, y - 3], [a, y - 3]])):
            ev(ident, [("tramway_passage", .8), ("tramway_cloche", .2)], [[6., 9., 1.], [9., 22., .8], [22., 0., .4]], [500, 900], [0, 400], 1.6,
               {"point": [r2(jb["xc"]), r2(y)], "rayon": r2((b - a) / 2 + 150)}, trajet=[[r2(u), r2(v)] for u, v in pts], vitesse_ms=6.)
    return E


def sources_en_plus(city, vie, sources, cours):
    """Sources placées propres au format 7 : fontaines de certaines cours, départs du bateau."""
    rng = random.Random(city["seed"] * 17 + GRAINE)
    for ident, _, centre, a in cours:
        if a and rng.random() < .3:
            sources.append({"id": "fontaine_" + ident, "son": "fontaine_cour", "x": r2(a[0] + 1.5), "y": r2(a[1]), "z": .6, "portee": 14., "heures": [0., 24.]})
    jb = vie.get("berge")
    if jb:
        sources.append({"id": "depart_bateau", "son": "corne_bateau", "x": r2(jb["xc"] - 150), "y": r2(jb["ys"] - jb["D"]["wharf"] - 40.), "z": 8., "portee": 1200.,
                        "declenchement": {"type": "horaire", "a": [11.5, 14.5]}, "note": "le bateau à vapeur quitte le quai"})


def scene_utile(pts):
    """Points de la scène gardés dans sons.json (les sorties restent les mêmes sans Blender)."""
    return {k: sorted([r2(p[0]), r2(p[1]), r2(p[2])] for p in a) for k, a in sorted(pts.items()) if k.startswith(("neon:", "enseigne:"))}


# --------------------------------------------------------------------------- assemblage
def fichiers_presents():
    base = ROOT / "assets" / "sons"
    out = {}
    for son, motifs in FICHIERS.items():
        f = sorted(p.relative_to(base).as_posix() for m in motifs for p in base.glob(m)) if base.is_dir() else []
        if f:
            out[son] = f
    # sons fabriqués (tools/synthese_sons.py) : ils passent devant les fichiers téléchargés, seuls importés dans Unreal
    idx = base / "synthese" / "index.json"
    liste = json.loads(idx.read_text(encoding="utf-8")) if idx.exists() else {}
    for son in CATALOGUE:                                     # un son fabriqué mais pas encore à l'index compte aussi
        f = sorted(p.relative_to(base).as_posix() for p in (base / "synthese").glob(son + "_[0-9]*.wav") if p.stem[len(son) + 1:].isdigit())
        if f:
            liste.setdefault(son, f)
    if liste:
        for son, f in liste.items():
            ok = [x for x in f if (base / x).exists()]
            if ok:
                out[son] = ok + out.get(son, [])
    return out


# niveau efficace voulu à la source (dBFS) des nouvelles boucles : leur volume est calculé d'après le fichier fabriqué (VOLUMES sert sans fichier)
NIVEAUX = {"musique_bar_jazz": -18., "musique_bar_blues": -19., "musique_bar_funk": -17., "musique_piano_bar": -19., "musique_napoleon": -25.,
           "salle_bar": -28., "salle_restaurant": -30., "fond_ville": -39., "fontaine_cour": -30.}


def volume_de(son, fichiers):
    f = ROOT / "assets" / "sons" / fichiers[0] if fichiers else None
    if son not in NIVEAUX or not f or f.suffix != ".wav" or not f.exists():
        return VOLUMES.get(son, 1.)
    with wave.open(str(f)) as w:
        x = array.array("h", w.readframes(w.getnframes()))
    if sys.byteorder == "big":
        x.byteswap()
    rms = math.sqrt(sum(v * v for v in x[::7]) / max(len(x[::7]), 1)) / 32768.
    return r2(min(max(10 ** (NIVEAUX[son] / 20) / max(rms, 1e-4), .1), 2.5))


def build(city, vie, pts=None, scene=None):
    fonds, sources, groupes, attaches, acoustique = depuis_plan(city, vie)
    scene = scene_utile(pts) if pts else (scene or {})
    cours = cours_plan(city)
    sources_en_plus(city, vie, sources, cours)
    priorite = {s: p for p, l in PRIORITES.items() for s in l}
    if pts:
        depuis_scene(pts, sources, groupes, attaches)
    pres = fichiers_presents()
    cat = {}
    for son, (genre, prio, nvar, boucle) in CATALOGUE.items():
        f = pres.get(son, [])
        cat[son] = {"genre": genre, "lot": prio, "priorite": priorite.get(son, 5), "variantes_voulues": nvar, "boucle": boucle, "fichiers": f,
                    "volume": volume_de(son, f), "etat": "absent" if not f else "complet" if len(f) >= nvar else f"partiel ({len(f)}/{nvar})"}
        if son in AIR:
            cat[son]["air"] = True
        if not boucle and genre == "source" and not son.startswith("cloches"):     # jamais deux fois tout à fait le même coup
            cat[son]["hauteur"], cat[son]["volume_db"] = [.95, 1.05], [-3., 1.]
    return {"format": FORMAT, "ville": city["name"], "graine": city["seed"], "scene": bool(pts),
            "unites": {"longueur": "m", "axes": "repère de city.json (x est du plan, y haut du plan, z haut)", "unreal": "X = 100 x, Y = -100 y, Z = 100 z",
                       "heures": "[début, fin] en heures décimales ; la fin peut passer minuit", "portee": "distance où le son s'éteint (m)"},
            "catalogue": cat, "acteurs": ACTEURS, "fonds": fonds, "sources": sources, "groupes": groupes, "attaches": attaches, "espaces": espaces_plan(city, vie), "densite": densite(), "evenements": evenements_de(city, vie, scene),
            "sorties": sorties_de(city, vie, scene), "points_scene": scene,
            "sols": {"materiaux": SOLS, "par_defaut": "pas_brique", "pluie": "pas_mouille",
                     "note": "matériau sous les pieds de Camille (nom Blender, ou préfixe d'un matériau de l'intérieur) -> jeu de pas"},
            "acoustique": {"types": ACOUSTIQUE, "zones": acoustique},
            "profils_horaires": vie["densites"]["profils_horaires"],
            "meteo": {"pluie": ["pluie_legere", "pluie_forte", "pluie_galerie"], "orage": ["tonnerre", "vent", "rafale"],
                      "note": "montés par --meteo ou par l'horloge du jeu (orage du jeudi) ; les fonds de rue baissent de moitié sous la pluie"}}


def check(s, city):
    """Défauts : son hors catalogue, identifiant en double, point hors de la ville (marge 2 km), heures hors 0..24."""
    errs = []
    cat = s["catalogue"]
    x0, y0, x1, y1 = city["bounds"]
    ids = set()
    for liste in ("fonds", "sources", "groupes"):
        for e in s[liste]:
            if e["son"] not in cat:
                errs.append(f"{liste} {e['id']} : son inconnu {e['son']}")
            if e["id"] in ids:
                errs.append(f"identifiant en double {e['id']}")
            ids.add(e["id"])
            h = e.get("heures")
            if h and not all(0 <= v <= 24 for v in h):
                errs.append(f"{e['id']} : heures {h}")
            pts = [(e["x"], e["y"])] if "x" in e and not isinstance(e["x"], list) else [p[:2] for p in e.get("points", [])]
            for x, y in pts:
                if not (x0 - 2000 < x < x1 + 2000 and y0 - 2000 < y < y1 + 2000):
                    errs.append(f"{e['id']} : point hors de la ville ({x}, {y})")
                    break
    for a in s["attaches"]:
        if a["son"] not in cat:
            errs.append(f"attache {a['objet']} : son inconnu {a['son']}")
    for v in s["sols"]["materiaux"].values():
        if v not in cat:
            errs.append(f"sol : son inconnu {v}")
    return errs + check7(s, city)


def check7(s, city):
    """Format 7 : sons connus, identifiants uniques, polygones et plages valides, pas deux musiques au même endroit à la même heure."""
    errs = []
    cat = s["catalogue"]
    x0, y0, x1, y1 = city["bounds"]
    dedans = lambda x, y: x0 - 2000 < x < x1 + 2000 and y0 - 2000 < y < y1 + 2000
    heure = lambda v: 0 <= v <= 24
    for liste in ("espaces", "evenements", "sorties"):
        ids = [e["id"] for e in s[liste]]
        if len(ids) != len(set(ids)):
            errs.append(f"{liste} : identifiants en double")
    idesp = {e["id"] for e in s["espaces"]}
    types = {"rue_etroite", "rue_large", "place", "cour", "porche", "galerie", "nef", "interieur", "berge"}
    for e in s["espaces"]:
        P = e["polygone"]
        aire = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(P, P[1:] + P[:1])) / 2
        if e["type"] not in types or len(P) < 3 or abs(aire) < 4 or not e["z"][0] < e["z"][1] or not .05 <= e["rt60"] <= 8 or not 0 <= e["humide"] <= 1:
            errs.append(f"espace {e['id']} invalide")
    for e in s["evenements"]:
        bad = [n for n, p in e["sons"] if n not in cat or p <= 0]
        z = e["zone"]
        if bad:
            errs.append(f"evenement {e['id']} : sons {bad}")
        if (z not in idesp | types) if isinstance(z, str) else not (dedans(*z["point"]) and z["rayon"] > 0):
            errs.append(f"evenement {e['id']} : zone {z}")
        if not all(heure(a) and heure(b) and 0 < p <= 1 for a, b, p in e["heures"]):
            errs.append(f"evenement {e['id']} : heures")
        if not (5 <= e["intervalle_s"][0] < e["intervalle_s"][1]) or not (0 <= e["distance_m"][0] < e["distance_m"][1]):
            errs.append(f"evenement {e['id']} : intervalle ou distance")
        if "trajet" in e and (len(e["trajet"]) < 2 or e.get("vitesse_ms", 0) <= 0):
            errs.append(f"evenement {e['id']} : trajet")
    for o in s["sorties"]:
        if o["son"] not in cat or not all(map(heure, o["heures"])) or not 0 <= o["ouverture"] <= 1 or not dedans(*o["point"][:2]) or abs(math.hypot(*o["normale"]) - 1) > .02:
            errs.append(f"sortie {o['id']} invalide")
    m = [o for o in s["sorties"] if o["son"].startswith("musique")]
    for i, a in enumerate(m):
        for b in m[i + 1:]:
            if math.dist(a["point"][:2], b["point"][:2]) < ECART_MUSIQUE - 1 and chevauche(a["heures"], b["heures"]):
                errs.append(f"deux musiques au même endroit : {a['id']} et {b['id']}")
    for son, c in s["densite"].items():
        if son not in cat or any(not heure(h) or not -40 <= g <= 6 for h, g in c):
            errs.append(f"densite {son}")
    for son, c in cat.items():
        if not 0 <= c["priorite"] <= 10:
            errs.append(f"priorite {son}")
    return errs


def resume(s):
    from collections import Counter
    c = Counter(e["son"] for e in s["sources"])
    pts = sum(len(g["points"]) for g in s["groupes"])
    absents = sum(1 for v in s["catalogue"].values() if v["etat"] == "absent")
    return (f"{len(s['fonds'])} fonds, {len(s['sources'])} sources ({', '.join(f'{k} {n}' for k, n in c.most_common(6))}), "
            f"{len(s['espaces'])} espaces, {len(s['evenements'])} evenements, {len(s['sorties'])} sorties ({sum(o['son'].startswith('musique') for o in s['sorties'])} musiques), "
            f"{len(s['groupes'])} groupes ({pts} points), {len(s['attaches'])} sons attachés ; catalogue : {len(s['catalogue'])} sons, {absents} sans fichier")


def main(d, blend=None):
    city = json.loads((d / "city.json").read_text(encoding="utf-8"))
    f = d / "vie.json"
    if f.exists():
        vie = json.loads(f.read_text(encoding="utf-8"))
    else:
        from cityforge import vie as plan
        vie = plan.build(city)
    pts = None
    if blend is not None:
        import vie as vie_blender                      # blender/vie.py : ne charge que les nuages de points
        pts = {k: a.tolist() for k, a in vie_blender.lire_points(blend.resolve()).items()}
    ancien = d / "sons.json"
    a = {}
    if pts is None and ancien.exists():                       # plan seul : on garde ce que la scène avait apporté (climatiseurs, pigeons, mules...)
        a = json.loads(ancien.read_text(encoding="utf-8"))
        if not (a.get("scene") and a.get("graine") == city["seed"] and a.get("ville") == city["name"]):
            a = {}
    s = build(city, vie, pts, a.get("points_scene"))
    if pts is None:
        if a:
            s["groupes"] = a["groupes"]
            s["sources"] += [e for e in a["sources"] if e["son"] in ("pigeons_roucoulement", "mule_ebrouement")]
            s["scene"] = True
    errs = check(s, city)
    (d / "sons.json").write_text(json.dumps(s, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"[sons] {resume(s)} ; {(d / 'sons.json').stat().st_size // 1024} Ko ; {'aucun défaut' if not errs else str(len(errs)) + ' défauts'}")
    for e in errs[:10]:
        print("[sons]  -", e)
    return 1 if errs else 0


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    d = Path(args[0])
    blend = None
    if "bpy" in sys.modules or "--blend" in args:
        blend = Path(args[args.index("--blend") + 1]) if "--blend" in args else d / "ville.blend"
    sys.exit(main(d, blend))
