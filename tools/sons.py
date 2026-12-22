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
"""
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "blender")]

FORMAT = "sons/1"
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
}
# volume en jeu de chaque son (les WAV ont déjà des niveaux cohérents, tools/synthese_sons.py) ; absent : 1
VOLUMES = {"fond_place_jour": .8, "fond_place_nuit": .8, "fond_insectes_jour": .65, "fond_insectes_nuit": .7, "fond_feuillage": .6, "fond_nef": 1., "fond_rues": .6,
           "fond_berge": .75, "fond_bourbon_nuit": .85, "cloches_quart": .8, "cloches_heure": 1., "cloches_angelus": .85, "fontaine": .85,
           "pigeons_roucoulement": .6, "pigeons_envol": .8, "mouette": .55, "caleche_pas": 1., "caleche_roues": .8, "voiture_moteur": .7, "voiture_roulement": .7,
           "circulation_lointaine": .5, "sirene_lointaine": .35, "climatiseur": .5, "climatiseur_goutte": .5, "neon": .4, "drapeau_vent": .5, "terrasse": .65,
           "discussion_groupe": .55, "applaudissements": .6, "ventilateur": .5, "natchez_orgue": .7, "corne_bateau": .8, "carnet": .7,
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
                      "demi_largeur": r2(st["width"] / 2), "fondu": 6., "heures": [6., 24.], "volume": .7, "rue": cl["street"],
                      "variante": rng.randrange(CATALOGUE["fond_rues"][2])})
        acoustique.append({"id": rid, "type": "rue_etroite", "forme": "bande", "points": [[r2(x), r2(y)] for x, y in cl["pts"]], "demi_largeur": r2(st["width"] / 2), "rue": cl["street"]})
        if cl["street"] == "Bourbon St":
            fonds.append({"id": "bourbon_" + rid, "son": "fond_bourbon_nuit", "forme": "bande", "points": [[r2(x), r2(y)] for x, y in cl["pts"]],
                          "demi_largeur": r2(st["width"] / 2 + 2), "fondu": 10., "heures": [18.5, 2.5], "volume": 1., "profil": "nocturne"})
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
    sources.append({"id": "sirene", "son": "sirene_lointaine", "x": r2(xs[0] - 200), "y": r2(ys[1] + 200), "z": 2., "portee": 3000.,
                    "declenchement": {"type": "hasard", "intervalle_s": [600, 2400]}})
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
    if idx.exists():
        for son, f in json.loads(idx.read_text(encoding="utf-8")).items():
            ok = [x for x in f if (base / x).exists()]
            if ok:
                out[son] = ok + out.get(son, [])
    return out


def build(city, vie, pts=None):
    fonds, sources, groupes, attaches, acoustique = depuis_plan(city, vie)
    if pts:
        depuis_scene(pts, sources, groupes, attaches)
    pres = fichiers_presents()
    cat = {}
    for son, (genre, prio, nvar, boucle) in CATALOGUE.items():
        f = pres.get(son, [])
        cat[son] = {"genre": genre, "priorite": prio, "variantes_voulues": nvar, "boucle": boucle, "fichiers": f,
                    "volume": VOLUMES.get(son, 1.), "etat": "absent" if not f else "complet" if len(f) >= nvar else f"partiel ({len(f)}/{nvar})"}
    return {"format": FORMAT, "ville": city["name"], "graine": city["seed"], "scene": bool(pts),
            "unites": {"longueur": "m", "axes": "repère de city.json (x est du plan, y haut du plan, z haut)", "unreal": "X = 100 x, Y = -100 y, Z = 100 z",
                       "heures": "[début, fin] en heures décimales ; la fin peut passer minuit", "portee": "distance où le son s'éteint (m)"},
            "catalogue": cat, "acteurs": ACTEURS, "fonds": fonds, "sources": sources, "groupes": groupes, "attaches": attaches,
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
    return errs


def resume(s):
    from collections import Counter
    c = Counter(e["son"] for e in s["sources"])
    pts = sum(len(g["points"]) for g in s["groupes"])
    absents = sum(1 for v in s["catalogue"].values() if v["etat"] == "absent")
    return (f"{len(s['fonds'])} fonds, {len(s['sources'])} sources ({', '.join(f'{k} {n}' for k, n in c.most_common(6))}), "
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
    s = build(city, vie, pts)
    ancien = d / "sons.json"
    if pts is None and ancien.exists():                       # plan seul : on garde ce que la scène avait apporté (climatiseurs, pigeons, mules...)
        a = json.loads(ancien.read_text(encoding="utf-8"))
        if a.get("scene") and a.get("graine") == city["seed"] and a.get("ville") == city["name"]:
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
