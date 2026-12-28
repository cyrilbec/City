"""Fiches du catalogue (monde/catalogue/<famille>/<id>.json) des maillages que les quartiers posent en jeu : bayou, Garden District,
route du fleuve, Monts de la Brume, et les modules de la ville qu'ils empruntent.

    python tools/catalogue_quartiers.py                      écrit les fiches
    python tools/catalogue_quartiers.py --blanc              dit ce qui changerait, sans rien écrire
    python tools/catalogue_quartiers.py --verifier           contrôle fiches, couverture des maillages et des noms posés ; code 1 s'il manque quelque chose
    python tools/catalogue_quartiers.py --reprendre <json>   range un nouveau relevé dans monde/catalogue/mesures_quartiers.json, puis écrit les fiches

Le relevé (chemin, dimensions, triangles, matières de chaque maillage) vient d'Unreal (out/migration/quartiers/mesure_maillages.py) ; sa copie,
monde/catalogue/mesures_quartiers.json, suffit à tout régénérer. Chaque fiche porte « fichiers.unreal » : c'est le chemin que le jeu doit employer.
Mêmes règles que tools/catalogue_fiches.py : une fiche sans « genere » ou dont l'empreinte ne correspond plus (corrigée à la main) n'est jamais
récrite. Un maillage qui est l'objet d'une fiche déjà là (MEMES) la complète par « fichiers.unreal ». Un nom déjà pris par un autre objet est
préfixé (bayou_…, fleuve_…) : la fiche n'a alors pas l'ancien nom en « alias », catalogue.maillages() le retrouve par le nom du maillage.
"""
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
from commun import catalogue, secteur                             # noqa: E402
from commun.catalogue import ORDRE, ecrire, empreinte    # noqa: E402

MOI = catalogue.QUARTIERS
CATALOGUE = catalogue.CATALOGUE
MESURES = CATALOGUE / "mesures_quartiers.json"
PROJET = RACINE / "unreal" / "VieuxCarre"
DATA = PROJET / "Data"
DOSSIERS = ("Bayou", "Fleuve", "Montagne")
GREFFONS = ("VCGarden", "VCFleuve", "VCMontagne", "VCBayou")

# maillage -> ancien nom de la fiche qui décrit déjà ce même objet
MEMES = {n: n for n in ("dead_tree_trunk", "dead_tree_trunk_02", "tree_stump_01", "dry_branches_medium_01", "root_cluster_01", "car_pickup", "car_compact")}

# ------------------------------------------------------------------ noms français : « motif du nom | famille | matière | nom » ; \1, \2 : groupes du motif
MANOIRS = dict(arcades="aux arcades", azur="azur", beurre="beurre", brique="de brique", chaux="à la chaux", corail="corail", dentelle="à la dentelle",
               italien="italien", paon="au paon", perron="au perron", rotonde="à la rotonde", sauge="sauge")
MAISONS = dict(colonnes="à colonnes", fonte="à la fonte", tourelle="à la tourelle")
VILLAS = dict(shotgun="en enfilade", double="double", galerie="à galerie", creole="créole", neoclassique="néoclassique", gothique="gothique")
COTES = dict(n="nord", s="sud", o="ouest", e="est")


def _m(d):
    return "(" + "|".join(sorted(d, key=len, reverse=True)) + ")"


TABLE = r"""
# ---- bayou : bêtes
aigrette_dort|animal|chair|Aigrette endormie
aigrette_envol|animal|chair|Aigrette à l'envol
aigrette_guet|animal|chair|Aigrette à l'affût
aigrette_peche|animal|chair|Aigrette en pêche
aigrette_vol|animal|chair|Aigrette en vol
alligator|animal|chair|Alligator du bayou
anhinga|animal|chair|Anhinga perché
anhinga_nage|animal|chair|Anhinga à la nage
araignee|animal|chair|Araignée
biche|animal|chair|Biche qui broute
buse|animal|chair|Balbuzard
cardinal|animal|chair|Cardinal
carolin|animal|chair|Canard carolin
carouge|animal|chair|Carouge
cerf|animal|chair|Biche aux aguets
chat|animal|chair|Chat du village du bayou
chauve_souris|animal|chair|Chauve-souris
chien|animal|chair|Chien catahoula du bayou
chouette|animal|chair|Chouette rayée
cigale|animal|chair|Cigale
colvert|animal|chair|Canard colvert
cormoran|animal|chair|Cormoran
couleuvre|animal|chair|Couleuvre
crevasse|animal|chair|Écrevisse
criquet|animal|chair|Criquet
demoiselle|animal|chair|Demoiselle
ecureuil|animal|chair|Écureuil du bayou
faon|animal|chair|Faon
gallinule|animal|chair|Gallinule
geai|animal|chair|Geai bleu
heron_guet|animal|chair|Héron à l'affût
heron_vert|animal|chair|Héron vert
hirondelle|animal|chair|Hirondelle
ibis|animal|chair|Ibis
lapin|animal|chair|Lapin des marais
libellule|animal|chair|Libellule
loutre|animal|chair|Loutre
luciole|animal|chair|Luciole
lune|animal|chair|Papillon lune
martin_pecheur|animal|chair|Martin-pêcheur
monarque|animal|chair|Papillon monarque
opossum|animal|chair|Opossum
ouaouaron|animal|chair|Ouaouaron
papillon_tigre|animal|chair|Papillon tigré
paruline|animal|chair|Paruline orangée
pelican|animal|chair|Pélican
pic|animal|chair|Grand pic
poisson|animal|chair|Poisson
pygargue|animal|chair|Pygargue
ragondin|animal|chair|Ragondin
rainette|animal|chair|Rainette
raton|animal|chair|Raton laveur
renard|animal|chair|Renard gris
sanglier|animal|chair|Sanglier
serpent|animal|chair|Serpent
spatule|animal|chair|Spatule rosée
tatou|animal|chair|Tatou
tortue|animal|chair|Tortue
vautour|animal|chair|Vautour en vol
plume|objet|plume|Plume qui tombe
# ---- bayou : végétation
cypres(\d)|vegetation|bois|Cyprès chauve à mousse espagnole \1
chene(\d)|vegetation|bois|Chêne vert à mousse espagnole \1
fe(\d+)|vegetation|vegetal|Buisson du sous-bois \1
genou(\d)|vegetation|bois|Genou de cyprès \1
palmetto(\d)|vegetation|vegetal|Palmier nain \1
roseaux(\d)|vegetation|vegetal|Roseaux \1
iris(\d)|vegetation|vegetal|Iris d'eau \1
gazon(\d)|vegetation|vegetal|Touffe de gazon du bayou \1
nenuphar(\d)|vegetation|vegetal|Nénuphar \1
jacinthes(\d)|vegetation|vegetal|Jacinthes d'eau \1
fougere(\d)|vegetation|vegetal|Fougère du bayou \1
buisson(\d)|vegetation|vegetal|Buisson du bayou \1
celandine(\d)|vegetation|vegetal|Chélidoine du bayou \1
polypore|vegetation|vegetal|Polypore
champi(\d)|vegetation|vegetal|Champignons du bayou \1
litiere(\d)|decor|vegetal|Litière de feuilles mortes \1
racine(\d)|decor|bois|Racine affleurante \1
dead_tree_trunk|vegetation|bois|Tronc mort
dead_tree_trunk_02|vegetation|bois|Tronc mort 02
tree_stump_01|vegetation|bois|Souche 01
dry_branches_medium_01|vegetation|bois|Branches sèches 01
root_cluster_01|vegetation|bois|Amas de racines 01
# ---- bayou : sol, eau, ouvrages, village
sol_(\d+)_(\d+)|decor|terre|Sol du bayou, carreau \1-\2
sol_loin|decor|terre|Sol du bayou au loin
eau|decor|eau|Nappe d'eau du bayou
nappe_carte|decor|eau|Nappe d'eau du bayou arrêtée à son emprise (grande carte)
lampe_tempete|objet|verre|Lampe tempête du bayou
barque|vehicule|bois|Barque du bayou
cercueil|objet|bois|Cercueil
petales|decor|vegetal|Pétales sur l'eau
cabane|bati|bois|Cabane du bayou
chapelle|bati|bois|Chapelle du bayou
cloche|objet|metal|Cloche de la chapelle
tombes|decor|pierre|Tombes de la chapelle
sucrerie|bati|brique|Sucrerie en ruine du bayou
epave|vehicule|bois|Épave échouée
pont(\d)|ouvrage|bois|Pont du bayou \1
passerelle|ouvrage|bois|Passerelle du bayou
ponton_cabane|ouvrage|bois|Ponton de la cabane
ponton_chapelle|ouvrage|bois|Ponton de la chapelle
ponton_epave|ouvrage|bois|Ponton de l'épave
ponton_lotus|ouvrage|bois|Ponton des lotus
ponton_lucioles|ouvrage|bois|Ponton des lucioles
ponton_sucrerie|ouvrage|bois|Ponton de la sucrerie
village_bati(\d)|bati|bois|Maison du village du bayou \1
village_bati(\d)__verre|bati|verre|Maison du village du bayou \1, vitrages
village_decor(\d)|decor|bois|Meubles et décor de la maison du bayou \1
village_decor(\d)__verre|decor|verre|Meubles et décor de la maison du bayou \1, verreries
village_jardin(\d)|vegetation|vegetal|Jardin de la maison du bayou \1
village_filets|decor|tissu|Filets de pêche qui sèchent
# ---- bayou : rite de l'îlot des tambours
rite_asson|objet|vegetal|Rite des tambours, asson (hochet)
rite_autel|decor|bois|Rite des tambours, autel
rite_bancs|mobilier|bois|Rite des tambours, bancs
rite_bougie|objet|cire|Rite des tambours, bougie
rite_carte|decor|aucune|Rite des tambours, plan des voiles et de la fumée
rite_ceinture(\d)|objet|tissu|Rite des tambours, ceinture \1
rite_etincelle|decor|aucune|Rite des tambours, étincelle
rite_feu|decor|bois|Rite des tambours, feu
rite_flamme|decor|aucune|Rite des tambours, flamme de bougie
rite_foulard(\d)|objet|tissu|Rite des tambours, foulard \1
rite_guirlandes|decor|tissu|Rite des tambours, guirlandes
rite_jupe(\d)|objet|tissu|Rite des tambours, jupe \1
rite_lanterne(\d)|objet|papier|Rite des tambours, lanterne \1
rite_ponton|ouvrage|bois|Rite des tambours, ponton
rite_poteau|decor|bois|Rite des tambours, poteau-mitan
rite_racines|decor|bois|Rite des tambours, racines
rite_radeau|objet|bois|Rite des tambours, radeau de bougies
rite_sol|decor|terre|Rite des tambours, sol de l'îlot
rite_tambours|objet|bois|Rite des tambours, tambours
rite_veve|decor|aucune|Rite des tambours, vévé
rite_veve_jour|decor|aucune|Rite des tambours, vévé de jour
# ---- Garden District
gd_maison_MAISONS|bati|bois|Maison \1
gd_vitre_(colonnes|fonte|tourelle|cottage)|bati|verre|Vitres de la maison \1
gd_vitre_(colonnes|fonte|tourelle|cottage)__verre|bati|verre|Verres de la maison \1
gd_cottage|bati|bois|Cottage du Garden District
gd_porte|bati|bois|Vantail de porte du Garden District
gd_porte_cottage|bati|bois|Vantail de porte du cottage
gd_int_(colonnes|fonte|tourelle|cottage)|bati|platre|Intérieur de la maison \1
gd_int_manoir_MANOIRS|bati|platre|Intérieur du manoir \1
gd_meub_(colonnes|fonte|tourelle|cottage)|mobilier|bois|Aménagement de la maison \1
gd_meub_manoir_MANOIRS|mobilier|bois|Aménagement du manoir \1
gd_manoir_MANOIRS|bati|bois|Manoir \1
gd_vitrage_MANOIRS|bati|verre|Manoir \1, vitrages
gd_vitrage_MANOIRS__verre|bati|verre|Manoir \1, verres
gd_jardin_MANOIRS|decor|pierre|Jardin du manoir \1
gd_jardin_MANOIRS_vegetation|vegetation|vegetal|Jardin du manoir \1, végétation
gd_grimpe_MANOIRS_vegetation|vegetation|vegetal|Plantes grimpantes du manoir \1
gd_jardin(\d)|decor|pierre|Jardin de parcelle du Garden District \1
gd_jardin_square|decor|pierre|Square du Garden District
gd_jardin_square_vegetation|vegetation|vegetal|Square du Garden District, végétation
gd_villa_VILLAS_bati|bati|bois|Villa \1
gd_villa_VILLAS_vegetation|vegetation|vegetal|Villa \1, végétation
gd_cafe_bati|bati|brique|Café du Garden District
gd_cafe__verre|bati|verre|Café du Garden District, vitrages
gd_cafe_vegetation|vegetation|vegetal|Café du Garden District, végétation
gd_cim_bati|ouvrage|pierre|Cimetière du Garden District
gd_cim_vegetation|vegetation|vegetal|Cimetière du Garden District, végétation
gd_hotel_bati|bati|platre|Hôtel du Garden District
gd_hotel_hall|bati|platre|Hôtel du Garden District, hall
gd_hotel__verre|bati|verre|Hôtel du Garden District, vitrages
gd_hotel_piscine|ouvrage|ceramique|Hôtel du Garden District, piscine
gd_hotel_eau__verre|decor|eau|Hôtel du Garden District, eau de la piscine
gd_hotel_vegetation|vegetation|vegetal|Hôtel du Garden District, végétation
gd_rue|ouvrage|pierre|Rues et trottoirs du Garden District
gd_herbe_loin|decor|vegetal|Herbe du pourtour du Garden District
gd_monde_sols|ouvrage|terre|Bords du Garden District, sols
gd_monde_ferronnerie|ouvrage|metal|Bords du Garden District, ferronneries
gd_monde_jardins_([nsoe])|decor|vegetal|Bords du Garden District, jardins côté \1
gd_chene(\d)t|vegetation|bois|Chêne taillé de l'avenue \1
gd_ecureuil|animal|chair|Écureuil du Garden District
gd_tram|vehicule|tole|Tramway du Garden District
gd_tram_int|vehicule|bois|Tramway, intérieur
gd_tram_perche|vehicule|metal|Tramway, perche
gd_tram_vitres__verre|vehicule|verre|Tramway, vitres
# ---- route du fleuve
fv_sol_(\d+)_(\d+)|decor|terre|Sol de la route du fleuve, carreau \1-\2
fv_sol_loin|decor|terre|Sol de la route du fleuve au loin
fv_route_(\d+)|ouvrage|asphalte|Chaussée de la route du fleuve, tronçon \1
fv_route_bretelle_(\d+)|ouvrage|asphalte|Bretelle de la route du fleuve, tronçon \1
fv_eau|decor|eau|Nappe du fleuve
fv_allee_brique|ouvrage|brique|Allée de briques de l'habitation
fv_banc|mobilier|bois|Banc de la route du fleuve
fv_barbele|ouvrage|metal|Clôture de barbelés
fv_billon(\d)|decor|terre|Billon de champ de canne \1
fv_boite(\d)|mobilier|metal|Boîte aux lettres de la route \1
fv_borne|mobilier|pierre|Borne de la route
fv_bougie|objet|cire|Bougie de l'habitation
fv_cabanon|bati|bois|Cabanon du fleuve
fv_caisses|objet|bois|Caisses empilées
fv_canne(\d)|vegetation|vegetal|Canne à sucre \1
fv_canne_jeune|vegetation|vegetal|Jeune canne à sucre
fv_case(\d)|bati|bois|Case d'ouvriers \1
fv_caveaux|ouvrage|pierre|Caveaux du cimetière
fv_charrette|vehicule|bois|Charrette à canne
fv_chaudieres|objet|metal|Chaudières de la sucrerie
fv_chaudron|objet|metal|Chaudron à sucre
fv_chaume|vegetation|vegetal|Chaume de canne
fv_cheminee|bati|brique|Cheminée de la sucrerie
fv_chene(\d)|vegetation|bois|Grand chêne vert de l'habitation \1
fv_citerne|ouvrage|bois|Citerne
fv_cloture|ouvrage|bois|Clôture de bois
fv_cuves|objet|metal|Cuves de la sucrerie
fv_fil|ouvrage|metal|Fils télégraphiques d'une portée
fv_fil_h(\d)|ouvrage|metal|Fils télégraphiques montant de 0,\1 m
fv_fil_d(\d)|ouvrage|metal|Fils télégraphiques descendant de 0,\1 m
fv_fleurs(\d)|vegetation|vegetal|Fleurs des bas-côtés \1
fv_garconniere|bati|bois|Garçonnière de l'habitation
fv_gazon(\d)|vegetation|vegetal|Touffe de gazon du fleuve \1
fv_grille|ouvrage|metal|Grille de fer de l'habitation
fv_herbe(\d)|vegetation|vegetal|Herbes hautes du fleuve \1
fv_lentilles(\d)|vegetation|vegetal|Lentilles d'eau \1
fv_loin_maison|bati|tole|Maison lointaine du fleuve
fv_magasin|bati|bois|Magasin général de la route
fv_magasin_vitres__verre|bati|verre|Magasin général de la route, vitres
fv_maison|bati|bois|Maison de l'habitation
fv_maison_draps|decor|tissu|Maison de l'habitation, meubles sous draps
fv_maison_interieur|bati|platre|Maison de l'habitation, intérieur
fv_maison_tissus|decor|tissu|Maison de l'habitation, tissus
fv_maison_vitres__verre|bati|verre|Maison de l'habitation, vitres
fv_moulin|objet|metal|Moulin à canne
fv_panneau_ville|mobilier|bois|Panneau routier vers le Vieux Carré
fv_panneau_bayou|mobilier|bois|Panneau routier vers le bayou Saint-Jean
fv_panneau_habitation|mobilier|bois|Panneau de l'habitation Bellerose
fv_panneau_sucrerie|mobilier|bois|Panneau de la sucrerie Bellerose
fv_pigeonnier|bati|bois|Pigeonnier de l'habitation
fv_pompe|mobilier|metal|Pompe à essence du magasin
fv_ponton|ouvrage|bois|Ponton sur le fleuve
fv_poteau|mobilier|bois|Poteau télégraphique de la route
fv_saule(\d)|vegetation|bois|Saule du fleuve \1
fv_stele|decor|pierre|Stèle du cimetière
fv_sucrerie|bati|brique|Sucrerie Bellerose
fv_tonneau|objet|bois|Tonneau de la route
fv_vapeur|vehicule|bois|Bateau à vapeur du fleuve
fv_vapeur_roue|vehicule|bois|Roue à aubes du bateau à vapeur
# ---- Monts de la Brume
mt_sol_a_(\d+)|decor|terre|Sol des monts, carreau \1
mt_eau_barrage|decor|eau|Eau du barrage
mt_eau_bouillons_(\d+)|decor|eau|Bouillons d'eau \1
mt_eau_chute|decor|eau|Chute d'eau
mt_eau_lac|decor|eau|Eau du lac des monts
mt_eau_ruisseau_bas|decor|eau|Ruisseau, partie basse
mt_eau_ruisseau_haut|decor|eau|Ruisseau, partie haute
mt_eau_torrent_(\d+)|decor|eau|Torrent, tronçon \1
mt_eau_vasque|decor|eau|Vasque de la chute
mt_flume_eau|decor|eau|Eau du bief du moulin
mt_arbuste_([ab])|vegetation|vegetal|Arbuste des monts \1
mt_banc|mobilier|bois|Banc en demi-tronc
mt_barrage|ouvrage|pierre|Barrage de pierres
mt_bloc|decor|pierre|Bloc de roche des monts
mt_branches|vegetation|bois|Branches mortes au sol
mt_cabane|bati|bois|Cabane du trappeur
mt_cabane_([bc])|bati|bois|Cabane de rondins \1
mt_caillou_([abc])|decor|pierre|Caillou des monts \1
mt_champignon_a|vegetation|vegetal|Champignons roux
mt_champignon_b|vegetation|vegetal|Champignons pâles
mt_champignon_c|vegetation|vegetal|Champignons rouges
mt_chandelle|vegetation|bois|Chandelle (tronc mort debout)
mt_chapelle|bati|bois|Chapelle des monts
mt_cloture|ouvrage|bois|Clôture à lisses fendues
mt_feuille_vole|decor|vegetal|Feuille morte qui vole
mt_feuilles_flot|decor|vegetal|Feuilles mortes flottantes
mt_feuilles_mortes|decor|vegetal|Tapis de feuilles mortes des monts
mt_feuillu_a|vegetation|bois|Érable des monts
mt_feuillu_b|vegetation|bois|Bouleau des monts
mt_feuillu_c|vegetation|bois|Chêne des monts
mt_jeune_feuillu|vegetation|bois|Jeune érable des monts
mt_feuillu_nu|vegetation|bois|Bouleau sans feuilles
mt_feuillu_nu_b|vegetation|bois|Chêne sans feuilles
mt_flammes|decor|aucune|Flammes de la cabane
mt_fleurs|vegetation|vegetal|Fleurs des prés
mt_fougere_([ab])|vegetation|vegetal|Fougères des monts \1
mt_foyer|decor|pierre|Foyer de camp
mt_galet|decor|pierre|Galet moussu
mt_garde|ouvrage|bois|Garde-corps du belvédère
mt_herbe_pre|vegetation|vegetal|Herbe de pré
mt_herbe_seche|vegetation|vegetal|Herbe sèche
mt_jeune_pin|vegetation|bois|Jeune pin des monts
mt_jeune_sapin|vegetation|bois|Jeune sapin des monts
mt_jonc|vegetation|vegetal|Joncs
mt_litiere_fougere|vegetation|vegetal|Litière de fougères
mt_loin_feuillu_([ab])|vegetation|vegetal|Feuillu lointain \1
mt_loin_nu|vegetation|bois|Arbre nu lointain
mt_loin_sapin_([ab])|vegetation|vegetal|Sapin lointain \1
mt_meule|objet|vegetal|Meule de foin
mt_moulin|bati|bois|Moulin Varenne
mt_moulin_roue|ouvrage|bois|Roue du moulin Varenne
mt_palis|ouvrage|bois|Clôture à piquets blancs
mt_panneau_cascade|mobilier|bois|Panneau de la chute du Voile
mt_panneau_depart|mobilier|bois|Panneau du départ des sentiers
mt_panneau_guetteur|mobilier|bois|Panneau du rocher du Guetteur
mt_panneau_moulin|mobilier|bois|Panneau du moulin Varenne
mt_parm_([abcd])|decor|pierre|Pan de rocher des monts \1
mt_paroi_([abc])|decor|pierre|Paroi rocheuse des monts \1
mt_paroi_loin|decor|pierre|Paroi rocheuse lointaine
mt_pin|vegetation|bois|Pin des monts
mt_pont|ouvrage|bois|Pont de bois des monts
mt_ponton|ouvrage|bois|Ponton du lac des monts
mt_racine|decor|bois|Racine des monts
mt_roc_([abc])|decor|pierre|Bloc de torrent \1
mt_rocm_([abc])|decor|pierre|Bloc de torrent mouillé \1
mt_sapin_([abc])|vegetation|bois|Sapin des monts \1
mt_souche|vegetation|bois|Souche des monts
mt_souche_banc|objet|bois|Billot et bûches
mt_stele_([abc])|decor|pierre|Stèle des monts \1
mt_touffe|vegetation|vegetal|Touffe d'herbe des monts
mt_tronc|vegetation|bois|Tronc mort couché des monts
# ---- modules de la ville empruntés par les quartiers
banana(\d)|vegetation|vegetal|Bananier de la ville \1
palm(\d)|vegetation|bois|Palmier de la ville \1
pot_porte(\d)|objet|ceramique|Pot fleuri de pas de porte \1
caleche_verte|vehicule|bois|Calèche verte
mule|animal|chair|Mule d'attelage
bike|vehicule|metal|Bicyclette de la ville
car_pickup|vehicule|metal|Pick-up
car_compact|vehicule|metal|Berline compacte
"""

# ------------------------------------------------------------------ atelier : (motif, script) ; le premier qui convient
ATELIERS = [
    (r"(banana|palm)\d", "blender/modules.py"), (r"pot_porte\d", "blender/objets_vie.py"), (r"caleche_verte|bike|car_\w+", "blender/vehicles.py"),
    (r"mule", "tools/mule_vraie.py"), (r"rite_.*", "tools/bayou_rituel.py"), (r"nappe_carte", "tools/raccords_fbx.py"), (r"fv_.*", "tools/fleuve_export.py"),
    (r"mt_(barrage|eau_barrage|moulin|moulin_roue|flume_eau|chapelle|stele_[abc]|palis|pont|ponton|cloture|garde|banc|panneau_\w+|meule|foyer|souche_banc|"
     r"cabane(_[bc])?|flammes)", "tools/montagne_batis.py"), (r"mt_.*", "tools/montagne_export.py"),
    (r"gd_tram.*", "tools/gd_tram.py"), (r"gd_monde_.*", "tools/gd_bords.py"), (r"gd_(rue|herbe_loin|ecureuil|chene\dt|jardin\d)", "tools/gd_abords.py"),
    (r"gd_(int|meub|m)_.*", "tools/gd_interieur.py"), (r"gd_cim_.*", "tools/gd_lieux_cimetiere.py"), (r"gd_cafe_.*", "tools/gd_lieux_cafe.py"),
    (r"gd_hotel_.*", "tools/gd_lieux_hotel.py"), (r"gd_villa_.*", "tools/gd_lieux_maisons.py"), (r"gd_jardin_square.*", "tools/gd_salons.py"),
    (r"gd_(manoir|vitrage|jardin)_.*", "tools/gd_manoirs.py"), (r"gd_grimpe_.*", "tools/gd_extension.py"), (r"gd_.*", "tools/gd_export.py"),
    (r".*", "tools/bayou_export.py")]

# ------------------------------------------------------------------ tiré d'un modèle déjà au catalogue : (motif, anciens noms de ces modèles, remarque)
# modèles d'origine lus dans les noms des matières (motif à None dans TIRES) : les glTF Poly Haven gardent les leurs, sauf ceux-ci
MATIERES_AUTRES = {"basecolor_classic_chandelier_1": "Chandelier_01", "lamps_classic_chandelier_1": "Chandelier_01"}
TIRES = [
    (r"buisson\d", "shrub_02", "Origine lue dans le nom des maillages (Plane.041, .024 et .036 du glTF shrub_02)."),
    (r"celandine\d", "celandine_01", "Origine lue dans le nom du maillage et des maillages du glTF celandine_01."),
    (r"village_(bati|decor)\d(__verre)?|mt_(barrage|cabane|chapelle)", None, "Modèles d'origine lus dans les noms des matières du maillage."),
    (r"gd_chene5t", "chene5", None), (r"gd_chene6t", "chene6", None),
    (r"mt_sapin_[ab]", "fir_tree_01", None), (r"mt_pin", "pine_sapling_medium", None), (r"mt_(jeune_sapin|jeune_pin|sapin_c)", "fir_sapling_medium", None),
    (r"mt_(fougere_[ab]|litiere_fougere)", "fern_02", None), (r"mt_arbuste_[ab]", "shrub_02", None),
    (r"mt_rocm?_a|mt_bloc|mt_parm_d", "boulder_01", None), (r"mt_rocm?_[bc]|mt_galet", "rock_moss_set_02", None), (r"mt_caillou_[ab]", "rock_moss_set_01", None),
    (r"mt_parm_a|mt_paroi_a|mt_paroi_loin", "rock_face_01", None), (r"mt_parm_b|mt_paroi_b", "rock_face_02", None), (r"mt_parm_c", "rock_07", None),
    (r"mt_paroi_c", "mountainside", None), (r"mt_caillou_c", "rock_09", None), (r"mt_racine", "single_root", None), (r"mt_souche", "tree_stump_01", None),
    (r"mt_tronc", "dead_tree_trunk_02", None), (r"mt_branches", "dry_branches_medium_01", None),
    (r"mule", "riggedHorse", "Sans assets/, la mule est celle, calculée, de blender/vehicles.py."),
]


def regles():
    res = []
    for l in TABLE.strip().splitlines():
        if not l.startswith("#"):
            l = l.replace("MANOIRS", _m(MANOIRS)).replace("VILLAS", _m(VILLAS)).replace("MAISONS|", _m(MAISONS) + "|")
            res.append(l.rsplit("|", 3))
    return res


def decrire(n, R):
    """(famille, matière, nom français) d'un maillage."""
    for motif, famille, matiere, nom in R:
        m = re.fullmatch(motif, n)
        if m:
            mots = {**MANOIRS, **VILLAS, **MAISONS, **COTES, "cottage": "du cottage"}
            groupes = [mots.get(g, g) for g in m.groups()]
            return famille, matiere, re.sub(r"\\(\d)", lambda x: groupes[int(x[1]) - 1], nom).replace("maison du cottage", "maison-cottage")
    sys.exit("maillage sans règle de nom : %s (compléter TABLE dans %s)" % (n, MOI))


# ------------------------------------------------------------------ ce que les quartiers citent
def lire(f):
    return json.loads(Path(f).read_text(encoding="utf-8"))


def noms_poses():
    """(noms simples, chemins /Game) que les données et les greffons des quartiers emploient explicitement."""
    noms, chemins = set(), set()

    def valeur(v):
        if v.startswith("/Game/"):
            if "/Maillages/" in v or "/Modules/" in v:
                chemins.add(v.split(".")[0])
        elif v:
            noms.add(v)

    def parcours(j):
        if isinstance(j, dict):
            for k, v in j.items():
                if k in ("copies", "copies_monde"):
                    for n in v:
                        valeur(n)
                elif k in ("maille", "chaise", "mesh") and isinstance(v, str):
                    valeur(v)
                elif k == "betes" and isinstance(v, list):
                    for b in v:
                        valeur(b.get("m") or b.get("e") or "")
                parcours(v)
        elif isinstance(j, list):
            for v in j:
                parcours(v)
    for cle in ("garden", "fleuve", "montagne", "bayou"):          # ce que les ateliers posent (tools/secteurs.py)
        f = secteur.atelier(cle) / "plat.json"
        if f.is_file():
            parcours(lire(f))
    noms.update(f.stem for f in (secteur.atelier("montagne") / "inst").glob("*.bin"))
    noms.update(f.stem for f in (secteur.atelier("bayou") / "lots").rglob("*.bin") if f.stem != "obstacles")
    for g in GREFFONS:
        for f in (PROJET / "Plugins" / g / "Source").rglob("*.cpp"):
            t = f.read_text(encoding="utf-8", errors="replace")
            for v in re.findall(r'(?<![:\w])(?:Piece|Copies|Ressource)\s*\(\s*TEXT\("([^"%]+)"\)', t):
                valeur(v)
            chemins.update(re.findall(r'/Game/(?:%s)/Maillages/SM_\w+(?<!_)|/Game/Ville/Modules/SM_\w+' % "|".join(DOSSIERS), t))
    return noms, chemins


def cites(maillages):
    """Les maillages cités quelque part (données, greffons, scripts de niveau, fiches de zone), y compris par un nom composé à l'exécution."""
    noms, chemins = noms_poses()
    exacts, motifs = noms | {c.rsplit("/SM_", 1)[1] for c in chemins}, []
    sources = [f for g in GREFFONS for f in (PROJET / "Plugins" / g / "Source").rglob("*.cpp")]
    sources += [PROJET.parent / "scripts" / n for n in ("bayou.py", "fleuve.py", "montagne.py", "garden.py", "socle.py", "bayou_rituel.py")]
    sources += sorted(RACINE.glob("monde/zones/*/zone.json"))
    for f in sources:
        if f.exists():
            for v in re.findall(r'["\']([A-Za-z0-9_%*]{3,})["\']', f.read_text(encoding="utf-8", errors="replace")):
                v = v.removeprefix("SM_")
                if "%d" in v:
                    motifs.append(re.escape(v).replace("%d", r"\d+"))
                elif v.endswith(("_", "*")) and v.startswith(("sol_", "village_", "fv_", "mt_", "gd_", "rite_", "ponton_")):
                    motifs.append(re.escape(v.rstrip("*")) + ".*")
                else:
                    exacts.add(v)
    motifs.append("(sol_|eau|village_|pont|passerelle|chapelle|tombes|sucrerie|epave|cabane).*")    # niveau du bayou (bayou.py) : par préfixe
    return {n for n in maillages if n in exacts or n + "__verre" in exacts or n.removesuffix("__verre") in exacts
            or any(re.fullmatch(m, n) for m in motifs)}


# ------------------------------------------------------------------ fiches
def dans_matieres(matieres, externes):
    """Anciens noms des modèles externes du catalogue reconnus dans les noms des matières. « externes » : {nom en minuscules: nom}."""
    res = set()
    for m in matieres:
        m = re.sub(r"^(MI_)?(mt_(m_|sm_|ss_)?)?", "", m)
        m = MATIERES_AUTRES.get(m, m).lower()
        trouves = [n for n in externes if m == n or m.startswith(n + "_")]
        if trouves:
            res.add(externes[max(trouves, key=len)])
    return sorted(res)


def range_cles(a):
    return {k: a[k] for k in ORDRE if k in a}


def a_la_main(a):
    return "genere" not in a or a["genere"].get("empreinte") != empreinte(a)


def mien(a):
    return a.get("genere", {}).get("par") == MOI


def engendrer(blanc):
    M = lire(MESURES)["maillages"]
    avant = catalogue.fichiers_fiches()
    autres = {f: a for f, a in avant.items() if not mien(a)}
    pris = {n: f for f, a in autres.items() for n in catalogue.noms(a)}
    couverts = {a["fichiers"]["unreal"]: f for f, a in avant.items() if a.get("fichiers", {}).get("unreal") and (not mien(a) or a_la_main(a))}
    ids = {n: a["id"] for a in autres.values() for n in catalogue.noms(a)}
    R = regles()
    externes = {n.lower(): n for a in autres.values() if a["source"]["genre"] == "externe" and a["famille"] not in ("texture", "son", "animation")
                for n in sorted(catalogue.noms(a))}
    courts = {c: c.rsplit("/SM_", 1)[1] for c in M}
    cite = cites(set(courts.values()))
    bilan = dict(creees=[], recrites=[], completees=[], inchangees=0, gardees_main=[], prefixees=[], orphelines=[])
    voulus, faites = set(), {}
    for chemin in sorted(M):
        n, mes = courts[chemin], M[chemin]
        if chemin in couverts:
            f = couverts[chemin]
            voulus.add(f)
            faites[n] = avant[f]["id"]
            if mien(avant[f]):
                bilan["gardees_main"].append(f)
            else:
                bilan["inchangees"] += 1
            continue
        if n in MEMES:
            f = pris.get(MEMES[n])
            if f is None:
                sys.exit("aucune fiche « %s » à compléter pour %s (python tools/catalogue_fiches.py)" % (MEMES[n], chemin))
            a = dict(avant[f])
            if a.get("fichiers", {}).get("unreal"):
                sys.exit("%s porte déjà un autre chemin Unreal que %s" % (f.name, chemin))
            a["fichiers"] = a.get("fichiers", {}) | {"unreal": chemin}
            bilan["completees"].append(f)
            if not blanc:
                ecrire(f, range_cles(a))
            continue
        parents, remarque = next(((p, q) for motif, p, q in TIRES if re.fullmatch(motif, n)), ("", None))
        if parents is None:
            parents = dans_matieres(mes["matieres"], externes)
            remarque = remarque if parents else None
        else:
            parents = parents.split()
        if n.startswith("gd_m_"):                                             # copie d'un meuble Poly Haven pour le Garden District
            parents = [n[5:]]
            if n[5:] not in pris:
                sys.exit("%s : aucune fiche « %s »" % (n, n[5:]))
            parent = autres[pris[n[5:]]]
            famille, matiere, nom = parent["famille"], parent["matiere"], "%s (copie du Garden District)" % parent["nom"]
        else:
            famille, matiere, nom = decrire(n, R)
        id_ = n.lower()
        if id_ in pris or n in pris:
            autre = pris.get(id_) or pris[n]
            prefixe = {"Fleuve": "fleuve", "Montagne": "montagne", "Ville": "ville"}.get(chemin.split("/")[2], "bayou")
            id_ = "%s_%s" % (prefixe, id_)
            bilan["prefixees"].append((n, id_, autre.relative_to(CATALOGUE).as_posix()))
        source = {"genre": "fabriqué", "fabrique": next(s for motif, s in ATELIERS if re.fullmatch(motif, n))}
        assert (RACINE / source["fabrique"]).is_file(), source["fabrique"]
        notes = []
        if parents:
            absents = [p for p in parents if p not in ids and p not in faites]
            if absents:
                notes.append("Modèles d'origine sans fiche : %s." % ", ".join(absents))
            source["derive_de"] = sorted({ids.get(p) or faites[p] for p in parents if p not in absents})
            licences = {autres[pris[p]]["source"].get("licence") for p in parents if p in pris} - {None}
            if licences:
                source["licence"] = " ; ".join(sorted(licences))
        if remarque:
            notes.append(remarque)
        if id_ != n.lower():
            notes.append("Maillage SM_%s : le nom « %s » est celui d'un autre objet du catalogue (%s)." % (n, n, ids.get(n) or ids.get(n.lower())))
        if n not in cite:
            notes.append("Non posé : ni les données, ni les greffons, ni les scripts de niveau des quartiers ne citent ce maillage.")
        if min(mes["dim"]) == 0:
            notes.append("Maillage plat : une dimension nulle.")
        a = dict(format=1, id=id_, nom=nom, famille=famille, etat="atelier", dim=mes["dim"], matiere=matiere, fichiers={"unreal": chemin}, source=source)
        if n != id_ and n not in pris:
            a["alias"] = [n]
        if notes:
            a["note"] = " ".join(notes)
        a["genere"] = {"par": MOI}
        a["genere"]["empreinte"] = empreinte(a)
        faites[n] = id_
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
    return bilan


def reprendre(source):
    """Copie le relevé d'Unreal dans monde/catalogue/mesures_quartiers.json, une ligne par maillage."""
    r = lire(source)
    if r.get("absents") or r.get("autres"):
        print("  attention : chemins sans StaticMesh : %s" % ", ".join(r.get("absents", []) + r.get("autres", [])))
    lignes = ",\n".join("  %s: %s" % (json.dumps(c), json.dumps(e, ensure_ascii=False, sort_keys=True)) for c, e in sorted(r["maillages"].items()))
    note = ("Relevé des maillages des quartiers dans Unreal (out/migration/quartiers/mesure_maillages.py) : dim = boîte en mètres (x, y, z), triangles "
            "du niveau 0 (« nanite » : ceux du maillage de repli). Lu par tools/catalogue_quartiers.py.")
    MESURES.write_text('{\n "note": %s,\n "maillages": {\n%s\n }\n}\n' % (json.dumps(note, ensure_ascii=False), lignes), encoding="utf-8", newline="\n")
    print("relevé repris : %d maillages" % len(r["maillages"]))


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
    vus = {}
    for f, a in F.items():
        u = a.get("fichiers", {}).get("unreal")
        if u:
            if u in vus:
                err.append("%s a deux fiches : %s et %s" % (u, vus[u], a["id"]))
            vus[u] = a["id"]
            if not (PROJET / "Content" / (u.removeprefix("/Game/") + ".uasset")).is_file():
                err.append("%s : %s absent de Content/" % (a["id"], u))
    err += ["relevé sans fiche : %s" % c for c in M if c not in vus]
    contenu = {"/Game/%s/Maillages/%s" % (d, f.stem) for d in DOSSIERS for f in (PROJET / "Content" / d / "Maillages").glob("SM_*.uasset")}
    err += ["maillage de Content/ sans fiche (refaire le relevé) : %s" % c for c in sorted(contenu - set(vus))]
    noms, chemins = noms_poses()
    err += ["nom posé absent de catalogue.maillages() : %s" % n for n in sorted(noms - set(T))]
    err += ["chemin posé sans fiche : %s" % c for c in sorted(chemins - set(vus))]
    err += ["nom posé %s : %s n'a pas de fiche à ce chemin" % (n, T[n]) for n in sorted(noms & set(T)) if T[n] not in vus]
    b = engendrer(True)
    for k in ("creees", "recrites", "completees", "orphelines"):
        err += ["pas à jour (%s) : %s" % (k, f.relative_to(CATALOGUE).as_posix()) for f in b[k]]
    for e in err[:60]:
        print("  ERREUR", e)
    print("Content/ : %d maillages dans les dossiers des quartiers ; relevé : %d ; noms posés : %d, chemins posés : %d, tous cherchés dans maillages() (%d entrées)"
          % (len(contenu), len(M), len(noms), len(chemins), len(T)))
    print("%d fiches avec fichiers.unreal : %s" % (len(vus), "%d erreurs" % len(err) if err else "tout est bon"))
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
    print("%s%d créées, %d récrites, %d fiches existantes complétées, %d inchangées, %d gardées (corrigées à la main), %d noms préfixés, %d orphelines"
          % ("À blanc : " if blanc else "", len(b["creees"]), len(b["recrites"]), len(b["completees"]), b["inchangees"], len(b["gardees_main"]),
             len(b["prefixees"]), len(b["orphelines"])))
    for f in b["completees"]:
        print("  complétée :", f.relative_to(CATALOGUE).as_posix())
    for n, i, autre in b["prefixees"]:
        print("  préfixée  : SM_%s -> %s (« %s » est %s)" % (n, i, n, autre))
    for f in b["gardees_main"]:
        print("  à la main :", f.relative_to(CATALOGUE).as_posix())
    for f in b["orphelines"]:
        print("  orpheline :", f.relative_to(CATALOGUE).as_posix())


if __name__ == "__main__":
    main()
