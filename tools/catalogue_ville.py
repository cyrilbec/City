"""Catalogue des modules du Vieux Carré (unreal/VieuxCarre/Content/Ville/Modules) au format commun (lot M7 de docs/STRUCTURE.md) : une fiche
(monde/catalogue/<famille>/<id>.json) par objet que l'on peut poser seul ; les pièces de bâtiment et les poses de personnages, faites en série,
sont notées par série dans monde/catalogue/series_ville.json.

    python tools/catalogue_ville.py                      écrit les fiches et la liste des séries
    python tools/catalogue_ville.py --blanc              dit ce qui changerait, sans rien écrire
    python tools/catalogue_ville.py --verifier           chaque .uasset de Modules a une fiche ou une série et une seule ; code 1 sinon
    python tools/catalogue_ville.py --reprendre <json>   range un nouveau relevé dans monde/catalogue/mesures_ville.json, puis écrit les fiches

Le relevé est le manifest de l'export de la ville (out/vieux_carre/unreal/manifest.json) ; sa copie, monde/catalogue/mesures_ville.json, suffit
à tout régénérer. Mêmes règles que tools/catalogue_quartiers.py : une fiche (ou la liste des séries) sans « genere » ou dont l'empreinte ne
correspond plus (corrigée à la main) n'est jamais récrite. Un module qui a déjà sa fiche à ce chemin (bananiers, mule…) est laissé tel quel.
Un nom déjà pris par une autre fiche (modèle d'origine, forme provisoire de la carte) est préfixé « ville_ » : la fiche n'a alors pas l'ancien
nom en « alias », catalogue.maillages() le retrouve par le nom du maillage. Aucune fiche d'un autre script n'est modifiée.
"""
import ast
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
from commun import catalogue                                      # noqa: E402
from commun.catalogue import ORDRE, ecrire, empreinte             # noqa: E402

MOI = catalogue.VILLE
CATALOGUE = catalogue.CATALOGUE
MESURES = CATALOGUE / "mesures_ville.json"
SERIES_JSON = CATALOGUE / "series_ville.json"
PROJET = RACINE / "unreal" / "VieuxCarre"
MODULES = PROJET / "Content" / "Ville" / "Modules"
JEU = "/Game/Ville/Modules/SM_"

# ------------------------------------------------------------------ séries : (id, motif, script, raison) ; ce ne sont pas des objets à poser seuls
VITRAGE = "vitrages d'un autre module, séparés pour que le reste garde Nanite ; posés aux mêmes places que lui"
POSE = "pose figée d'un passant : un personnage, pas un objet ; tirée au sort par la vie de rue"
BAIE = "pièce de façade à la mesure d'une baie (largeur, hauteur, état des volets), posée par l'assemblage des bâtiments"
SERIES = [
    ("vitrages", r".+__verre", "blender/export_unreal.py", VITRAGE),
    ("passants_en_marche", r"marche_\d+_\d+", "blender/people.py", POSE),
    ("passants_debout", r"debout_\d+_\d+", "blender/people.py", POSE),
    ("passants_assis", r"assis_\d+_\d+", "blender/people.py", POSE),
    ("personnes_de_metier", r"pro_[a-z_]+_\d+", "blender/people.py", "pose figée d'une personne de métier, mise en scène par la vie de rue"),
    ("fenetres_a_la_francaise", r"win_french_[0-9_]+_(closed|none|open\d*)", "blender/modules.py", BAIE),
    ("fenetres_a_guillotine", r"win_sash_[0-9_]+_(closed|none|open\d*)", "blender/modules.py", BAIE),
    ("fenetres_a_battants", r"win_casement_[0-9_]+_(closed|none|open\d*)", "blender/modules.py", BAIE),
    ("portes_fenetres_de_galerie", r"porte_fenetre_[0-9_]+_open\d*", "blender/ouvertures.py", BAIE),
    ("portes", r"(door|arch_door)(_ouverte|_panneaux|_persiennes|_vitree)?|carriageway", "blender/modules.py",
     "porte ou passage cocher à la mesure d'une baie (variantes de blender/ouvertures.py comprises)"),
    ("devantures_droites", r"shop_\d+[bc]?", "blender/modules.py", "devanture à la mesure d'une baie, un étalage par genre de commerce"),
    ("devantures_cintrees", r"arch_shop\d+[bc]?", "blender/modules.py", "devanture cintrée à la mesure d'une baie, un étalage par genre de commerce"),
    ("pieces_napoleon_house", r"nap_(baie|lucarne|porte)[0-9_]*|win_nap_vitrine_[0-9_]+", "blender/napoleon.py", "pièce propre aux façades de la Napoleon House"),
    ("colonnes_de_galerie", r"column(_{1,2}\d+_{1,2}\d+)?", "blender/quotidien.py",
     "colonne de galerie, droite (blender/modules.py) ou penchée (les nombres donnent le décalage du sommet)"),
    ("poteaux_de_galerie", r"post(_{1,2}\d+_{1,2}\d+)?", "blender/quotidien.py",
     "poteau de fonte de galerie, droit (blender/modules.py) ou penché (les nombres donnent le décalage du sommet)"),
    ("garde_corps", r"rail|rail_plain", "blender/modules.py", "travée de garde-corps d'un mètre, répétée le long des balcons"),
    ("clotures_et_portails", r"fence|low_fence|gate_leaf|gate_post", "blender/modules.py", "travée de grille, vantail ou pilier, répétés pour fermer un square"),
    ("elements_de_batiment", r"chimney|dormer|dormer_arch|joist|bracket|console|frieze|store", "blender/modules.py",
     "élément d'architecture (cheminée, lucarne, solive, support, frise, store de devanture de blender/commerce.py), à l'échelle du bâtiment"),
    ("numeros_de_rue", r"numero_\d+", "blender/nature.py", "plaque de numéro, une par adresse"),
    ("noms_de_rue_plaques", r"plaque_[A-Z]\w+", "blender/signs.py", "plaque de nom de rue, une par rue du plan"),
    ("noms_de_rue_carreaux", r"carreaux_[A-Z]\w+", "blender/signs.py", "nom de rue en carreaux dans le trottoir, un par rue du plan"),
    ("enseignes_pendues", r"pendu_\d+_\d+", "blender/quotidien.py",
     "enseigne sous galerie (commerce, longueur des chaînes) accrochée au plafond d'une galerie donnée"),
    ("climatiseurs_de_fenetre", r"clim\d+_\d+", "blender/quotidien.py", "climatiseur ajusté à une fenêtre (modèle, largeur des joues)"),
    ("paraboles_murales", r"parabole_?\d+", "blender/quotidien.py", "même parabole, une variante par orientation, posée sur un trumeau"),
]

# ------------------------------------------------------------------ objets : « motif du nom | famille | matière | nom » ; \1 : groupe du motif
TABLE = r"""
# ---- mobilier de rue et réseaux
bench|mobilier|bois|Banc de la ville
street_lantern|mobilier|metal|Lampadaire à lanterne
gas_lamp|mobilier|metal|Lanterne à gaz de façade
bollard|mobilier|metal|Borne de fonte à tête ronde
borne_fonte|mobilier|metal|Grosse borne de fonte de Bourbon Street
corbeille|mobilier|metal|Corbeille de fonte à lattes
bike_rack|mobilier|metal|Arceau à vélos
poteau_bois|mobilier|bois|Poteau électrique en bois
poteau_tr(\d)|mobilier|bois|Poteau électrique en bois à transformateur \1
hydrant|mobilier|metal|Borne d'incendie de la ville
utility_box|mobilier|metal|Coffret électrique de rue
manhole|ouvrage|metal|Plaque d'égout de la ville
avaloir|ouvrage|metal|Avaloir de caniveau
stop_sign|mobilier|metal|Panneau « Stop »
stop_post|mobilier|metal|Poteau nu de petit panneau
oneway_sign|mobilier|metal|Panneau de sens unique
parking_sign|mobilier|metal|Panneau de stationnement
journaux(\d)|mobilier|metal|Distributeur de journaux gratuits \1
boite_lettres|mobilier|metal|Boîte aux lettres en fonte
boite_lettres1|mobilier|metal|Boîte aux lettres à fente et courrier
boite_lettres2|mobilier|metal|Boîtes aux lettres d'immeuble
compteur|objet|metal|Compteur électrique de façade
compteur_gaz|objet|metal|Compteur à gaz
interphone|objet|metal|Interphone de porte
camera_mur|objet|metal|Caméra de surveillance murale
# ---- enseignes, pancartes, affiches
enseigne_(\d+)|objet|bois|Enseigne en drapeau \1
neon_(\d+)|objet|metal|Enseigne au néon \1
chalkboard|mobilier|bois|Ardoise de trottoir de la ville
menu|mobilier|metal|Porte-menu de restaurant
menu_ardoise(\d)|mobilier|bois|Chevalet à ardoises écrites \1
chevalet_mouille|objet|plastique|Chevalet « sol mouillé »
panneau_rail0|objet|carton|Pancarte de balcon « à louer »
panneau_rail1|objet|carton|Pancarte de balcon de concert
panneau_rail2|objet|carton|Pancarte de balcon d'appartement
affiches_mur(\d)|decor|papier|Affichettes collées au mur \1
affiches_poteau(\d)|decor|papier|Affichettes agrafées à un poteau \1
autocollants(\d)|decor|papier|Grappe d'autocollants \1
plaque_histo(\d)|objet|metal|Plaque historique en bronze \1
plaquette(\d)|objet|metal|Petite plaque de façade \1
# ---- étals et commerces
etal_fleurs|mobilier|bois|Étal de fleuriste
etal_fruits|mobilier|bois|Étal de fruits
seaux_fleurs|objet|vegetal|Seaux de fleurs coupées
portant|mobilier|metal|Portant de vêtements
cartes|mobilier|metal|Tourniquet de cartes postales
bac_livres|mobilier|bois|Bac de bouquiniste
bac_disques|mobilier|bois|Bac de disques d'occasion
tonneau|objet|bois|Tonneau de la ville
cageot|objet|plastique|Caisse en plastique de la ville
carton|objet|carton|Carton de la ville
diable|objet|metal|Diable de livraison de la ville
livraison0|objet|bois|Livraison : casiers de bouteilles
livraison1|objet|carton|Livraison : cartons et cageots de légumes
livraison2|objet|metal|Livraison : fûts de bière et bidon
livraison3|objet|tissu|Livraison : sacs de linge de restaurant
livraison4|objet|carton|Cartons repliés contre le mur
# ---- terrasses, galeries, balcons
parasol|mobilier|tissu|Parasol
gueridon|mobilier|metal|Guéridon de bistrot
chaise|mobilier|bois|Chaise pliante
table_nappe|mobilier|tissu|Table pliante nappée
couvert(\d)|objet|ceramique|Couvert de guéridon \1
gal_chaise|mobilier|metal|Fauteuil de galerie en fer
gal_berceuse(\d)|mobilier|bois|Fauteuil à bascule de galerie \1
gal_table(\d)|mobilier|metal|Petite table de galerie \1
store_bambou|decor|bois|Store de bambou à demi déroulé
rideau_galerie|decor|tissu|Rideau de galerie noué
paillasson(\d)|decor|tissu|Paillasson \1
carillon|objet|metal|Carillon à vent
tapis_rail0|decor|tissu|Tapis rouge sur un garde-corps
tapis_rail1|decor|tissu|Tapis rayé sur un garde-corps
tapis_rail2|decor|tissu|Serviettes de plage sur un garde-corps
colliers_rail(\d)|decor|plastique|Colliers de perles sur un garde-corps \1
pennant|decor|tissu|Fanion de carnaval
garland|decor|vegetal|Guirlande de carnaval
guirlande_led|objet|plastique|Guirlande lumineuse de garde-corps
ampoule|objet|verre|Ampoule de galerie
flag_mg|objet|tissu|Drapeau du Mardi gras
flag_us|objet|tissu|Drapeau des États-Unis
flag_la|objet|tissu|Drapeau de la Louisiane
flag_fdl|objet|tissu|Drapeau à fleur de lys
flag_saints|objet|tissu|Drapeau des Saints
flag_fr|objet|tissu|Drapeau français
flag_rainbow|objet|tissu|Drapeau arc-en-ciel
flag_vat|objet|tissu|Drapeau du Vatican
# ---- place Jackson : peintres et voyantes
toiles(\d)|decor|tissu|Toiles accrochées à la grille \1
chevalet(\d)|mobilier|bois|Chevalet d'artiste et sa toile \1
peintre0|objet|bois|Bac d'estampes d'un peintre
peintre1|objet|plastique|Glacière et sac d'un peintre
peintre2|objet|bois|Table à couleurs d'un peintre
voyante0|objet|verre|Voyante : boule de cristal et pancarte
voyante1|objet|cire|Voyante : crâne, bougies et pancarte
voyante2|objet|verre|Voyante : pierres, flacons et pancarte
# ---- plantes
oak|vegetation|bois|Jacaranda de la ville
tree(\d)|vegetation|bois|Chêne de la ville \1
tree_small|vegetation|bois|Petit arbre de la ville
palmclump(\d)|vegetation|vegetal|Bouquet de palmiers nains \1
hedge|vegetation|vegetal|Buis taillé 0
hedge(\d)|vegetation|vegetal|Buis taillé \1
rosebush|vegetation|vegetal|Rosier
flowerbed|vegetation|vegetal|Plate-bande de fleurs
grass(\d)|vegetation|vegetal|Touffe d'herbe rase \1
urn|objet|metal|Vasque de fonte fleurie
plant|vegetation|vegetal|Fougère en pot
basket(\d)|vegetation|vegetal|Grosse fougère suspendue \1
suspension0|vegetation|vegetal|Pothos retombant en corbeille suspendue
suspension1|vegetation|vegetal|Boule de pétunias suspendue
suspension2|vegetation|vegetal|Petite fougère suspendue
railpot(\d)|vegetation|vegetal|Pot retombant accroché au garde-corps \1
jardin_rail(\d)|vegetation|vegetal|Bac fleuri de garde-corps \1
jardiniere(\d)|vegetation|vegetal|Jardinière de fenêtre \1
bac_oranger|vegetation|vegetal|Grand bac d'oranger
bac_fleuri|vegetation|vegetal|Grand bac fleuri
lierre(\d)|vegetation|vegetal|Plante grimpante sans fleurs \1
bougainvillier|vegetation|vegetal|Bougainvillier grimpant
lierre_mur(\d)|vegetation|vegetal|Lierre couvrant un mur \1
lierre_haut(\d)|vegetation|vegetal|Lierre retombant du haut d'un mur \1
figuier(\d)|vegetation|vegetal|Figuier rampant sur un mur \1
figuier_haut(\d)|vegetation|vegetal|Figuier rampant retombant \1
fougere_resu(\d)|vegetation|vegetal|Fougère résurrection \1
fougere_petite(\d)|vegetation|vegetal|Petite fougère de fissure \1
herbe_fente(\d)|vegetation|vegetal|Herbes folles de joint \1
mousse_coussin|vegetation|vegetal|Coussinets de mousse
weed_a|vegetation|vegetal|Mauvaise herbe de trottoir A
weed_b|vegetation|vegetal|Mauvaise herbe de trottoir B
fernbed|vegetation|vegetal|Parterre de fougères
pot_a|vegetation|vegetal|Grande plante en pot A
pot_b|vegetation|vegetal|Grande plante en pot B
calathea|vegetation|vegetal|Calathéa de la ville
anthurium|vegetation|vegetal|Anthurium de la ville
heliophila|vegetation|vegetal|Fleurs bleues en touffe
shrub|vegetation|vegetal|Petit arbuste de la ville
clay_pot|objet|ceramique|Pot en terre cuite de la ville
planter_box|objet|bois|Jardinière vide de la ville
# ---- ménage, ordures et détritus
trash_can|objet|metal|Poubelle en métal de la ville
trash_bag|objet|plastique|Sac-poubelle de la ville
bac_roulant0|objet|plastique|Bac roulant d'ordures
bac_roulant1|objet|plastique|Bac roulant de recyclage
trop_plein|decor|carton|Trop-plein de poubelle
tuyau_lavage|objet|plastique|Tuyau de lavage, seau et balai-brosse
seau_essoreur|objet|plastique|Seau essoreur et balai à franges
gobelet(\d)|objet|carton|Gobelet couché \1
canette(\d)|objet|metal|Canette écrasée \1
bouteille|objet|verre|Bouteille couchée
papier(\d)|decor|papier|Papier froissé \1
serviette|decor|papier|Serviette en papier
journal|decor|papier|Journal abandonné
sachet|decor|plastique|Sachet vide
boulette(\d)|decor|papier|Boulette de papier \1
perles|decor|plastique|Colliers de Mardi gras tombés
megots|decor|papier|Mégots et capsules
gommes|decor|caoutchouc|Taches de chewing-gum
feuilles(\d)|decor|vegetal|Feuilles mortes de caniveau \1
# ---- sol
zebra|decor|aucune|Bande de passage piéton
marque_sol(\d)|decor|aucune|Marques à la bombe au sol \1
trottoir_mouille(\d)|decor|eau|Trottoir encore mouillé \1
# ---- toits
toit_vent|objet|metal|Colonne de ventilation de toit
toit_turbine|objet|metal|Ventilateur éolien de toit
toit_ac0|objet|metal|Groupe de climatisation de toit, un ventilateur
toit_ac1|objet|metal|Groupe de climatisation de toit, deux ventilateurs
toit_hatch|ouvrage|brique|Trappe d'accès au toit
toit_dish|objet|metal|Parabole de toit sur mât
toit_pipes|objet|metal|Tuyaux de toiture
clim|objet|metal|Climatiseur posé au sol
# ---- véhicules
bike(\d)|vehicule|metal|Bicyclette de la ville \1
caleche_bleue|vehicule|bois|Calèche bleue
caleche_noire|vehicule|bois|Calèche noire
caleche_rouge|vehicule|bois|Calèche rouge
car|vehicule|tissu|Voiture bâchée de la ville
car_sedan|vehicule|metal|Berline Camry de la ville
car_sedan_b|vehicule|metal|Berline Crown Victoria de la ville
car_sedan_c|vehicule|metal|Décapotable Mustang de la ville
car_suv|vehicule|metal|4x4 Tahoe de la ville
car_suv_b|vehicule|metal|4x4 XT6 de la ville
car_taxi|vehicule|metal|Taxi Crown Victoria de la ville
car_van|vehicule|metal|Fourgonnette
# ---- bêtes
pigeon0|animal|chair|Pigeon debout
pigeon1|animal|chair|Pigeon qui picore
pigeon2|animal|chair|Pigeon qui marche
vol0|animal|chair|Pigeon en vol, ailes levées
vol1|animal|chair|Pigeon en vol, ailes baissées
mouette0|animal|chair|Mouette en vol, ailes levées
mouette1|animal|chair|Mouette en vol, ailes baissées
# ---- décor lointain
loin_maison(\d)|bati|brique|Maison lointaine de faubourg \1
loin_maison(\d)v|bati|brique|Maison lointaine de faubourg vieillie \1
loin_clocher|bati|brique|Clocher lointain
loin_eau|ouvrage|beton|Château d'eau lointain
"""

# ------------------------------------------------------------------ atelier : (motif, script) ; le premier qui convient
ATELIERS = [
    (r"bench|street_lantern|gas_lamp|bollard|flag_\w+|tree\d|palmclump\d|hedge\d?|grass\d|plant|basket\d|railpot\d|pennant|garland|rosebush|flowerbed|urn",
     "blender/modules.py"),
    (r"etal_\w+|seaux_fleurs|portant|cartes|bac_(livres|disques|oranger|fleuri)|menu|jardiniere\d|lierre\d|bougainvillier", "blender/commerce.py"),
    (r"ampoule|guirlande_led|borne_fonte|corbeille|neon_\d+", "blender/night.py"),
    (r"poteau_\w+|parasol|gueridon|table_nappe|chaise|zebra|avaloir|toiles\d|chevalet\d", "blender/streetlife.py"),
    (r"toit_\w+", "blender/toits.py"),
    (r"loin_\w+", "blender/alentours.py"),
    (r"enseigne_\d+|stop_\w+|oneway_sign|parking_sign", "blender/signs.py"),
    (r"bike\d", "blender/objets_vie.py"),
    (r"caleche_\w+|bike_rack|car_van", "blender/vehicles.py"),
    (r"car_\w+", "blender/autos.py"),
    (r"oak|tree_small|trash_can|trash_bag|hydrant|manhole|chalkboard|utility_box|car|pot_[ab]|fernbed|weed_[ab]|calathea|anthurium|heliophila|shrub|"
     r"clay_pot|planter_box|tonneau|cageot|carton|diable|clim", "blender/photo.py"),
    (r"jardin_rail\d|suspension\d|gal_\w+|tapis_rail\d|colliers_rail\d|carillon|store_bambou|rideau_galerie|panneau_rail\d|couvert\d|menu_ardoise\d|"
     r"paillasson\d|livraison\d|bac_roulant\d|tuyau_lavage|seau_essoreur|chevalet_mouille|trottoir_mouille\d|journaux\d|affiches_\w+|autocollants\d|"
     r"plaque_histo\d|plaquette\d|interphone|camera_mur|compteur_gaz|boite_lettres\d|marque_sol\d|voyante\d|peintre\d", "blender/objets_vie.py"),
    (r"pigeon\d|vol\d|mouette\d|gobelet\d|canette\d|bouteille|papier\d|serviette|journal|sachet|boulette\d|megots|perles|gommes|feuilles\d|trop_plein|"
     r"compteur|boite_lettres|fougere_\w+|herbe_fente\d|mousse_coussin|figuier\w*|lierre_\w+", "blender/nature.py"),
]
# ------------------------------------------------------------------ tiré d'un modèle externe déjà au catalogue : module -> ancien nom de sa fiche
TIRES = dict(oak="jacaranda_tree", tree_small="tree_small_02", trash_can="metal_trash_can", trash_bag="trashbag", hydrant="fire_hydrant",
             manhole="water_manhole_cover", chalkboard="standing_chalkboard_01", utility_box="utility_box_01", car="covered_car",
             pot_a="potted_plant_01", pot_b="potted_plant_02", fernbed="fern_02", weed_a="weed_plant_02", weed_b="weed_plant_02",
             calathea="calathea_orbifolia_01", anthurium="anthurium_botany_01", heliophila="flower_heliophila", shrub="shrub_04",
             clay_pot="planter_pot_clay", planter_box="planter_box_01", tonneau="wine_barrel_01", cageot="plastic_crate_01",
             carton="cardboard_box_01", diable="hand_truck", clim="exterior_aircon_unit", car_sedan="camry", car_sedan_b="crownvic",
             car_sedan_c="mustang65", car_suv="tahoe", car_suv_b="xt6", car_taxi="crownvic")


def lire(f):
    return json.loads(Path(f).read_text(encoding="utf-8"))


def constante(script, nom):
    """Valeur d'une liste littérale d'un script de blender/, sans l'exécuter (il importe bpy)."""
    for n in ast.parse((RACINE / script).read_text(encoding="utf-8")).body:
        if isinstance(n, ast.Assign) and any(getattr(t, "id", None) == nom for t in n.targets):
            return ast.literal_eval(n.value)
    sys.exit("%s : « %s » introuvable" % (script, nom))


def libelles():
    """Texte écrit sur les enseignes et les néons, pour les nommer."""
    res = {"enseigne_%d" % k: "Enseigne « %s »" % s[0] for k, s in enumerate(constante("blender/signs.py", "SHOPS"))}
    res.update({"neon_%d" % k: "Néon « %s »" % s[0] for k, s in enumerate(constante("blender/night.py", "NEONS"))})
    return res


def series_de(n):
    return [s for s in SERIES if re.fullmatch(s[1], n)]


def decrire(n, R, L):
    """(famille, matière, nom français) d'un module qui est un objet."""
    for motif, famille, matiere, nom in R:
        m = re.fullmatch(motif, n)
        if m:
            return famille, matiere, L.get(n) or re.sub(r"\\(\d)", lambda x: m[int(x[1])], nom)
    sys.exit("module sans série ni règle de nom : %s (compléter SERIES ou TABLE dans %s)" % (n, MOI))


# ------------------------------------------------------------------ fiches et séries
def range_cles(a):
    return {k: a[k] for k in ORDRE if k in a}


def a_la_main(a):
    return "genere" not in a or a["genere"].get("empreinte") != empreinte(a)


def mien(a):
    return a.get("genere", {}).get("par") == MOI


def signer(d):
    d["genere"] = {"par": MOI}
    d["genere"]["empreinte"] = empreinte(d)
    return d


def engendrer(blanc):
    M = lire(MESURES)["maillages"]
    avant = catalogue.fichiers_fiches()
    autres = {f: a for f, a in avant.items() if not mien(a)}
    pris = {n: f for f, a in autres.items() for n in catalogue.noms(a)}
    couverts = {a["fichiers"]["unreal"]: f for f, a in avant.items() if a.get("fichiers", {}).get("unreal") and (not mien(a) or a_la_main(a))}
    R = [l.rsplit("|", 3) for l in TABLE.strip().splitlines() if not l.startswith("#")]
    L = libelles()
    bilan = dict(creees=[], recrites=[], inchangees=0, deja=[], gardees_main=[], prefixees=[], orphelines=[], series="inchangée",
                 comptes={s[0]: 0 for s in SERIES})
    voulus = set()
    for chemin in sorted(M):
        n, mes = chemin.rsplit("/SM_", 1)[1], M[chemin]
        if chemin in couverts:
            f = couverts[chemin]
            voulus.add(f)
            bilan["gardees_main" if mien(avant[f]) else "deja"].append(f)
            continue
        s = series_de(n)
        if s:
            if len(s) > 1 or any(re.fullmatch(r[0], n) for r in R):
                sys.exit("%s : à la fois plusieurs séries ou une série et un objet (%s)" % (n, ", ".join(x[0] for x in s)))
            bilan["comptes"][s[0][0]] += 1
            continue
        famille, matiere, nom = decrire(n, R, L)
        id_, notes = n.lower(), []
        source = {"genre": "fabriqué", "fabrique": next((s for motif, s in ATELIERS if re.fullmatch(motif, n)), None)}
        if not source["fabrique"]:
            sys.exit("%s : aucun atelier (compléter ATELIERS dans %s)" % (n, MOI))
        assert (RACINE / source["fabrique"]).is_file(), source["fabrique"]
        if n in TIRES:
            if TIRES[n] not in pris:
                sys.exit("%s : aucune fiche « %s » (python tools/catalogue_fiches.py)" % (n, TIRES[n]))
            parent = autres[pris[TIRES[n]]]
            source["derive_de"] = [parent["id"]]
            for k in ("licence", "mention"):
                if k in parent["source"]:
                    source[k] = parent["source"][k]
        if id_ in pris:
            autre = pris[id_]
            id_ = "ville_" + id_
            bilan["prefixees"].append((n, id_, autre.relative_to(CATALOGUE).as_posix()))
            notes.append("Maillage SM_%s : le nom « %s » est porté par la fiche « %s »%s."
                         % (n, n, autres[autre]["id"], ", modèle d'origine" if autres[autre]["id"] in source.get("derive_de", []) else ", autre objet"))
        if min(mes["dim"]) == 0:
            notes.append("Maillage plat : une dimension nulle.")
        a = dict(format=1, id=id_, nom=nom, famille=famille, etat="atelier", dim=mes["dim"], matiere=matiere, fichiers={"unreal": chemin}, source=source)
        if notes:
            a["note"] = " ".join(notes)
        signer(a)
        f = CATALOGUE / famille / (id_ + ".json")
        voulus.add(f)
        if f in avant:
            if not mien(avant[f]) or a_la_main(avant[f]):
                bilan["gardees_main"].append(f)
                continue
            if "carte" in avant[f]:
                a["carte"] = avant[f]["carte"]
        a = range_cles(a)
        if avant.get(f) == a:
            bilan["inchangees"] += 1
            continue
        bilan["recrites" if f in avant else "creees"].append(f)
        if not blanc:
            ecrire(f, a)
    bilan["orphelines"] = [f for f, a in avant.items() if mien(a) and f not in voulus]
    d = {"note": "Modules du Vieux Carré qui n'ont pas de fiche : pièces de bâtiment en série et poses de personnages. « motif » : expression "
                 "régulière sur le nom du maillage /Game/Ville/Modules/SM_<nom>.",
         "series": [dict(id=i, motif=m, nombre=bilan["comptes"][i], raison=r, fabrique=s) for i, m, s, r in SERIES if bilan["comptes"][i]]}
    signer(d)
    ancien = lire(SERIES_JSON) if SERIES_JSON.is_file() else None
    if ancien != d:
        if ancien and a_la_main(ancien):
            bilan["series"] = "gardée (corrigée à la main)"
        else:
            bilan["series"] = "récrite" if ancien else "créée"
            if not blanc:
                ecrire(SERIES_JSON, d)
    return bilan


def reprendre(source):
    """Copie ce qu'il faut du manifest de l'export dans monde/catalogue/mesures_ville.json, une ligne par maillage."""
    mods = lire(source)["modules"]
    M = {JEU + m["safe"]: dict(dim=[round(b - a, 3) for a, b in zip(*m["boite"])], matieres=m["materiaux"], triangles=m["triangles"])
         for m in mods.values()}
    lignes = ",\n".join("  %s: %s" % (json.dumps(c), json.dumps(e, ensure_ascii=False, sort_keys=True)) for c, e in sorted(M.items()))
    note = ("Relevé des modules du Vieux Carré (manifest de blender/export_unreal.py) : dim = boîte en mètres (x, y, z, axes Blender), "
            "matières et triangles du module. Lu par tools/catalogue_ville.py.")
    MESURES.write_text('{\n "note": %s,\n "maillages": {\n%s\n }\n}\n' % (json.dumps(note, ensure_ascii=False), lignes), encoding="utf-8", newline="\n")
    print("relevé repris : %d modules" % len(M))


def verifier():
    err = []
    F = catalogue.fichiers_fiches()
    M = lire(MESURES)["maillages"]
    T = catalogue.maillages()
    try:
        import jsonschema
        v = jsonschema.Draft7Validator(lire(RACINE / "monde" / "formats" / "asset.schema.json"))
        err += ["%s : %s" % (f.name, e.message[:160]) for f, a in F.items() for e in v.iter_errors(a)]
    except ImportError:
        err.append("jsonschema absent : schéma non contrôlé")
    vus, noms, courts = {}, {}, {}
    for a in F.values():
        for n in catalogue.noms(a):
            if n in noms:
                err.append("nom « %s » en double : %s et %s" % (n, noms[n], a["id"]))
            noms[n] = a["id"]
        u = a.get("fichiers", {}).get("unreal")
        if u:
            if u in vus:
                err.append("%s a deux fiches : %s et %s" % (u, vus[u], a["id"]))
            vus[u] = a["id"]
            c = u.rsplit("/", 1)[1]
            if courts.setdefault(c, u) != u:
                err.append("deux maillages de même nom, catalogue.maillages() n'en rend qu'un : %s et %s" % (courts[c], u))
    contenu = sorted(f.stem for f in MODULES.glob("*.uasset"))
    S = lire(SERIES_JSON)["series"] if SERIES_JSON.is_file() else []
    fiches, comptes = 0, {s["id"]: 0 for s in S}
    for stem in contenu:
        n, chemin = stem.removeprefix("SM_"), "/Game/Ville/Modules/" + stem
        s = [s["id"] for s in S if re.fullmatch(s["motif"], n)]
        if chemin in vus:
            fiches += 1
            if T.get(n) != chemin:
                err.append("%s : catalogue.maillages() ne le retrouve pas sous « %s »" % (vus[chemin], n))
        elif len(s) == 1:
            comptes[s[0]] += 1
        else:
            err.append("%s : %s" % (stem, "dans plusieurs séries, " + ", ".join(s) if s else "ni fiche ni série"))
        if chemin not in M:
            err.append("%s absent du relevé (refaire --reprendre)" % stem)
    err += ["relevé ou fiche sans .uasset : %s" % c for c in sorted(({*M, *(u for u in vus if u.startswith("/Game/Ville/Modules/"))}
                                                                  - {"/Game/Ville/Modules/" + s for s in contenu}))]
    for s in S:
        if s["nombre"] != comptes[s["id"]]:
            err.append("série %s : %d annoncés, %d dans Modules" % (s["id"], s["nombre"], comptes[s["id"]]))
        if not (RACINE / s["fabrique"]).is_file():
            err.append("série %s : script absent, %s" % (s["id"], s["fabrique"]))
    b = engendrer(True)
    for k in ("creees", "recrites", "orphelines"):
        err += ["pas à jour (%s) : %s" % (k, f.relative_to(CATALOGUE).as_posix()) for f in b[k]]
    if b["series"] in ("créée", "récrite"):
        err.append("pas à jour : %s" % SERIES_JSON.name)
    for e in err[:60]:
        print("  ERREUR", e)
    print("Content/Ville/Modules : %d maillages = %d avec une fiche + %d dans %d séries ; relevé : %d"
          % (len(contenu), fiches, sum(comptes.values()), len(S), len(M)))
    print("catalogue de la ville : %s" % ("%d erreurs" % len(err) if err else "tout est bon"))
    return 1 if err else 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    if args == ["--verifier"]:
        sys.exit(verifier())
    if len(args) == 2 and args[0] == "--reprendre":
        reprendre(args[1])
    elif args not in ([], ["--blanc"]):
        sys.exit(__doc__)
    blanc = args == ["--blanc"]
    b = engendrer(blanc)
    print("%s%d créées, %d récrites, %d inchangées, %d modules déjà au catalogue, %d gardées (corrigées à la main), %d noms préfixés, %d orphelines"
          % ("À blanc : " if blanc else "", len(b["creees"]), len(b["recrites"]), b["inchangees"], len(b["deja"]), len(b["gardees_main"]),
             len(b["prefixees"]), len(b["orphelines"])))
    print("séries : %d modules dans %d séries, liste %s" % (sum(b["comptes"].values()), sum(map(bool, b["comptes"].values())), b["series"]))
    for n, i, autre in b["prefixees"]:
        print("  préfixée  : SM_%s -> %s (« %s » est %s)" % (n, i, n, autre))
    for f in b["gardees_main"]:
        print("  à la main :", f.relative_to(CATALOGUE).as_posix())
    for f in b["orphelines"]:
        print("  orpheline :", f.relative_to(CATALOGUE).as_posix())


if __name__ == "__main__":
    main()
