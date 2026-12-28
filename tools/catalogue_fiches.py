"""Fiches du catalogue (monde/catalogue/<famille>/<id>.json) engendrées depuis les sources existantes, et crédits (monde/CREDITS.md).

    python tools/catalogue_fiches.py              écrit les fiches et monde/CREDITS.md
    python tools/catalogue_fiches.py --blanc      dit ce qui changerait, sans rien écrire
    python tools/catalogue_fiches.py --verifier   contrôle les fiches, la couverture d'assets/ et des crédits ; code 1 s'il manque quelque chose
    blender -b --factory-startup --python-exit-code 1 -P tools/catalogue_fiches.py -- --mesurer
                                                  mesure les animaux et les passants, dans monde/catalogue/mesures.json

Une fiche engendrée porte « genere » : l'empreinte du reste de la fiche. Le script ne récrit une fiche que si cette empreinte correspond encore.
Sans « genere » (fiche écrite à la main) ou avec une empreinte qui ne correspond plus (fiche corrigée), il n'y touche jamais ; il ne crée pas non plus
de seconde fiche pour un ancien nom déjà pris dans « alias » par une telle fiche. Il ne supprime rien : les fiches orphelines sont signalées.
La section « carte » d'une fiche appartient à tools/catalogue_modeles.py : elle est conservée telle quelle et ne compte pas dans l'empreinte.
De même « fichiers.unreal », ajouté par tools/catalogue_quartiers.py.
Quand un fichier à mesurer est absent de ce disque (assets/, out/), la fiche existante est gardée telle quelle.

Licences, auteurs et adresses : assets/CREDITS.md (lu et vérifié) et les scripts de téléchargement. Une chaîne attendue qui n'y est plus arrête le script.
"""
import json
import re
import struct
import sys
import unicodedata
from pathlib import Path

sys.dont_write_bytecode = True
RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
import assets as PH                 # noqa: E402  (listes Poly Haven et Rocketbox, sans réseau à l'import)
import bayou_assets as BA           # noqa: E402
import montagne_assets as MA        # noqa: E402
from commun import catalogue            # noqa: E402
from commun.catalogue import ORDRE, ecrire, empreinte  # noqa: E402

CATALOGUE = RACINE / "monde" / "catalogue"
MESURES = CATALOGUE / "mesures.json"
HORS = CATALOGUE / "hors_catalogue.json"
CREDITS_SOURCE = RACINE / "assets" / "CREDITS.md"
CREDITS = RACINE / "monde" / "CREDITS.md"
SCHEMA = RACINE / "monde" / "formats" / "asset.schema.json"
MOI = "tools/catalogue_fiches.py"

# ------------------------------------------------------------------ noms français : « ancien nom | famille | matière | nom » ; l'id est tiré du nom
TEXTURES_NOMS = """
painted_plaster_wall|platre|Enduit peint
peeling_painted_wall|platre|Mur peint qui s'écaille
rough_plaster_brick_04|brique|Brique sous enduit grossier 04
red_brick_03|brique|Brique rouge 03
factory_brick|brique|Brique d'usine
asphalt_02|asphalte|Asphalte 02
aerial_asphalt_01|asphalte|Asphalte vu de haut 01
concrete_pavement|beton|Trottoir de béton
stone_pavers|pierre|Pavés de pierre
herringbone_brick|brique|Brique en chevrons
concrete_floor_worn_001|beton|Sol de béton usé 001
roof_slates_03|pierre|Ardoises de toit 03
white_planks_clean|bois|Planches blanches propres
weathered_planks|bois|Planches patinées
jolcham_oak_bark_01|vegetal|Écorce de chêne 01
palm_tree_bark|vegetal|Écorce de palmier
leafy_grass|vegetal|Herbe feuillue
dark_wood|bois|Bois sombre
lacquered_cherry_wood|bois|Merisier laqué
checkered_pavement_tiles|pierre|Dallage en damier
floor_tiles_02|ceramique|Carreaux de sol 02
beige_wall_001|platre|Mur beige 001
damaged_plaster|platre|Enduit abîmé
worn_plaster_wall|platre|Mur d'enduit usé
concrete_wall_003|beton|Mur de béton 003
white_stucco|platre|Stuc blanc
brick_wall_09|brique|Mur de brique 09
brick_wall_02|brique|Mur de brique 02
large_red_bricks|brique|Grandes briques rouges
cobblestone_floor_08|pierre|Pavage de galets 08
large_grey_tiles|ceramique|Grands carreaux gris
patterned_slate_tiles|pierre|Ardoises à motif
distressed_painted_planks|bois|Planches peintes abîmées
wood_peeling_paint_weathered|bois|Bois à peinture écaillée
green_metal_rust|metal|Métal vert rouillé
metal_plate_02|metal|Tôle plane 02
grey_roof_tiles_02|ceramique|Tuiles grises 02
quatrefoil_jacquard_fabric|tissu|Tissu jacquard à quadrilobes
velour_velvet|tissu|Velours ras
patterned_plaster_wall|platre|Enduit à motif
herringbone_parquet|bois|Parquet en chevrons
wood_floor_worn|bois|Plancher usé
marble_tiles|pierre|Carreaux de marbre
brown_leather|cuir|Cuir brun
metasequoia_bark|vegetal|Écorce de métaséquoia
japanese_cedar_bark|vegetal|Écorce de cèdre du Japon
bark_willow|vegetal|Écorce de saule
mud_forest|terre|Boue de forêt
brown_mud_leaves_01|terre|Boue brune et feuilles 01
brown_mud_03|terre|Boue brune 03
forest_leaves_03|vegetal|Feuilles mortes de forêt 03
moss_wood|vegetal|Bois moussu
park_dirt|terre|Terre de parc
damp_sand|terre|Sable humide
forest_leaves_02|vegetal|Feuilles mortes de forêt 02
forest_leaves_04|vegetal|Feuilles mortes de forêt 04
forrest_ground_01|terre|Sol de forêt 01
mossy_rock|pierre|Roche moussue
aerial_grass_rock|pierre|Herbe et roche vues de haut
cliff_side|pierre|Paroi de falaise
rock_face_03|pierre|Paroi rocheuse 03
gray_rocks|pierre|Roches grises
rocky_trail_02|pierre|Sentier rocailleux 02
dry_river_pebbles|pierre|Galets de rivière à sec
weathered_brown_planks|bois|Planches brunes patinées
wood_planks_grey|bois|Planches grises
rustic_stone_wall|pierre|Mur de pierre rustique
rusty_corrugated_iron|tole|Tôle ondulée rouillée
pine_bark|vegetal|Écorce de pin
bark_brown_02|vegetal|Écorce brune 02
rough_wood|bois|Bois brut
rock_boulder_dry|pierre|Bloc de roche sèche
lichen_rock|pierre|Roche à lichen
hessian_230|tissu|Toile de jute 230
river_small_rocks|pierre|Petits cailloux de rivière
"""
MODELES_NOMS = """
jacaranda_tree|vegetation|vegetal|Jacaranda
tree_small_02|vegetation|vegetal|Petit arbre 02
fern_02|vegetation|vegetal|Fougère 02
potted_plant_01|vegetation|vegetal|Plante en pot 01
potted_plant_02|vegetation|vegetal|Plante en pot 02
metal_trash_can|objet|metal|Poubelle en métal
trashbag|objet|plastique|Sac poubelle
fire_hydrant|mobilier|metal|Borne d'incendie numérisée
water_manhole_cover|decor|metal|Plaque d'égout
outdoor_table_chair_set_01|mobilier|metal|Table et chaises de terrasse 01
standing_chalkboard_01|mobilier|bois|Ardoise de trottoir 01
utility_box_01|mobilier|metal|Coffret électrique 01
covered_car|vehicule|tissu|Voiture bâchée
grass_medium_01|vegetation|vegetal|Touffes d'herbe moyenne 01
island_tree_01|vegetation|vegetal|Arbre des îles 01
shrub_01|vegetation|vegetal|Arbuste 01
shrub_04|vegetation|vegetal|Arbuste 04
periwinkle_plant|vegetation|vegetal|Pervenche
weed_plant_02|vegetation|vegetal|Mauvaise herbe 02
flower_heliophila|vegetation|vegetal|Fleurs héliophila
anthurium_botany_01|vegetation|vegetal|Anthurium 01
calathea_orbifolia_01|vegetation|vegetal|Calathéa 01
utility_box_02|mobilier|metal|Coffret électrique 02
security_camera_01|objet|metal|Caméra de surveillance 01
modular_metal_gutter|bati|metal|Gouttière modulaire en métal
exterior_aircon_unit|objet|metal|Climatiseur extérieur
planter_box_01|objet|bois|Jardinière 01
planter_pot_clay|objet|ceramique|Pot de terre cuite
wine_barrel_01|objet|bois|Tonneau de vin 01
plastic_crate_01|objet|plastique|Caisse en plastique 01
cardboard_box_01|objet|carton|Carton 01
hand_truck|objet|metal|Diable
garden_hose_wall_mounted_01|objet|caoutchouc|Tuyau d'arrosage mural
bark_debris_01|decor|vegetal|Débris d'écorce 01
ArmChair_01|mobilier|tissu|Fauteuil 01
Sofa_01|mobilier|tissu|Canapé 01
sofa_02|mobilier|tissu|Canapé 02
sofa_03|mobilier|cuir|Canapé 03
GothicBed_01|mobilier|bois|Lit gothique 01
GothicCabinet_01|mobilier|bois|Armoire gothique 01
GothicCommode_01|mobilier|bois|Commode gothique 01
ClassicConsole_01|mobilier|bois|Console classique 01
ClassicNightstand_01|mobilier|bois|Table de chevet classique 01
CoffeeTable_01|mobilier|bois|Table basse 01
Ottoman_01|mobilier|tissu|Pouf ottomane 01
Rockingchair_01|mobilier|bois|Fauteuil à bascule 01
WoodenChair_01|mobilier|bois|Chaise en bois 01
WoodenTable_01|mobilier|bois|Table en bois 01
dining_table|mobilier|bois|Table de salle à manger
dining_chair_02|mobilier|bois|Chaise de salle à manger 02
bar_chair_round_01|mobilier|bois|Tabouret de bar rond 01
chinese_cabinet|mobilier|bois|Cabinet chinois
chinese_commode|mobilier|bois|Commode chinoise
drawer_cabinet|mobilier|bois|Meuble à tiroirs
gallinera_table|mobilier|bois|Table gallinera
gallinera_chair|mobilier|bois|Chaise gallinera
mid_century_lounge_chair|mobilier|bois|Fauteuil moderniste
old_bed_frame|mobilier|metal|Vieux cadre de lit
ornate_mirror_01|decor|verre|Miroir ouvragé 01
painted_wooden_cabinet|mobilier|bois|Armoire en bois peint
painted_wooden_shelves|mobilier|bois|Étagères en bois peint
round_wooden_table_01|mobilier|bois|Table ronde en bois 01
side_table_01|mobilier|bois|Table d'appoint 01
vintage_cabinet_01|mobilier|bois|Buffet ancien 01
vintage_day_bed|mobilier|bois|Lit de repos ancien
wooden_bookshelf_worn|mobilier|bois|Bibliothèque en bois usée
wooden_display_shelves_01|mobilier|bois|Présentoir en bois 01
wooden_stool_01|mobilier|bois|Tabouret en bois 01
CashRegister_01|objet|metal|Caisse enregistreuse numérisée 01
ceiling_fan|objet|metal|Ventilateur de plafond
electric_stove|objet|metal|Cuisinière électrique
Chandelier_01|decor|metal|Lustre 01
Chandelier_02|decor|metal|Lustre 02
Chandelier_03|decor|metal|Lustre 03
brass_candleholders|objet|metal|Chandeliers en laiton
lantern_chandelier_01|decor|metal|Lustre lanterne 01
desk_lamp_arm_01|objet|metal|Lampe de bureau à bras 01
vintage_oil_lamp|objet|verre|Lampe à huile ancienne
wooden_candlestick|objet|bois|Chandelier en bois
wine_bottles_01|objet|verre|Bouteilles de vin 01
brass_vase_01|objet|metal|Vase en laiton 01
brass_vase_02|objet|metal|Vase en laiton 02
brass_vase_03|objet|metal|Vase en laiton 03
antique_ceramic_vase_01|objet|ceramique|Vase ancien en céramique 01
ceramic_vase_01|objet|ceramique|Vase en céramique 01
ceramic_vase_02|objet|ceramique|Vase en céramique 02
ceramic_vase_03|objet|ceramique|Vase en céramique 03
book_encyclopedia_set_01|objet|papier|Encyclopédie en volumes 01
fancy_picture_frame_01|decor|bois|Cadre ouvragé 01
fancy_picture_frame_02|decor|bois|Cadre ouvragé 02
hanging_picture_frame_01|decor|bois|Cadre suspendu 01
hanging_picture_frame_02|decor|bois|Cadre suspendu 02
mantel_clock_01|objet|bois|Pendulette de cheminée 01
marble_bust_01|decor|pierre|Buste en marbre 01
vintage_grandfather_clock_01|mobilier|bois|Horloge comtoise ancienne 01
vintage_suitcase|objet|cuir|Valise ancienne
treasure_chest|objet|bois|Coffre au trésor
throw_pillows_01|decor|tissu|Coussins 01
potted_plant_04|vegetation|vegetal|Plante en pot 04
wall_clock|objet|bois|Pendule murale
wicker_basket_01|objet|vegetal|Corbeille en osier 01
croissant|objet|aliment|Croissant
carrot_cake|objet|aliment|Gâteau aux carottes
strawberry_chocolate_cake|objet|aliment|Gâteau fraise et chocolat
boombox|objet|plastique|Radiocassette
chess_set|objet|bois|Jeu d'échecs
brass_goblets|objet|metal|Gobelets en laiton
root_cluster_01|vegetation|bois|Amas de racines 01
root_cluster_02|vegetation|bois|Amas de racines 02
single_root|vegetation|bois|Racine isolée
pine_roots|vegetation|bois|Racines de pin
dead_tree_trunk|vegetation|bois|Tronc mort
dead_tree_trunk_02|vegetation|bois|Tronc mort 02
tree_stump_01|vegetation|bois|Souche 01
tree_stump_02|vegetation|bois|Souche 02
dry_branches_medium_01|vegetation|bois|Branches sèches 01
moss_01|vegetation|vegetal|Mousse 01
rock_moss_set_01|decor|pierre|Rochers moussus 01
modular_wooden_pier|ouvrage|bois|Ponton modulaire en bois
pachira_aquatica_01|vegetation|vegetal|Pachira aquatique 01
grass_medium_02|vegetation|vegetal|Touffes d'herbe moyenne 02
grass_bermuda_01|vegetation|vegetal|Chiendent des Bermudes 01
shrub_02|vegetation|vegetal|Arbuste 02
shrub_03|vegetation|vegetal|Arbuste 03
nettle_plant|vegetation|vegetal|Ortie
shrub_sorrel_01|vegetation|vegetal|Buisson d'oseille 01
searsia_lucida|vegetation|vegetal|Sumac luisant
celandine_01|vegetation|vegetal|Chélidoine 01
fir_tree_01|vegetation|vegetal|Sapin 01
fir_sapling|vegetation|vegetal|Jeune sapin
fir_sapling_medium|vegetation|vegetal|Jeune sapin moyen
pine_sapling_medium|vegetation|vegetal|Jeune pin moyen
island_tree_02|vegetation|vegetal|Arbre des îles 02
island_tree_03|vegetation|vegetal|Arbre des îles 03
rock_moss_set_02|decor|pierre|Rochers moussus 02
boulder_01|decor|pierre|Gros rocher 01
rock_face_01|decor|pierre|Pan de rocher 01
rock_face_02|decor|pierre|Pan de rocher 02
mountainside|decor|pierre|Flanc de montagne
rock_07|decor|pierre|Pierre 07
rock_09|decor|pierre|Pierre 09
"""
FABRIQUES_NOMS = """
essai01_maison_pecheur|Maison de pêcheur
essai02_remise_rouge|Remise rouge
essai03_cloture_blanche|Clôture blanche à pieux
essai04_cageot|Cageot à légumes
essai05_baril_melasse|Baril de mélasse
essai06_banc|Banc de galerie
essai07_forgeron|Enseigne du forgeron
essai08_puits_pierre|Puits en pierre
essai09_esquif|Esquif bleu
essai10_berline|Berline noire 1920
hc_abreuvoir|Abreuvoir
hc_ancre|Ancre rouillée
hc_balai|Balai de paille
hc_balance|Balance de comptoir
hc_banc_public|Banc public
hc_baratte|Baratte à beurre
hc_barre_attache|Barre d'attache
hc_bicyclette|Bicyclette 1920
hc_bidon_lait|Bidon à lait
hc_boite_aux_lettres|Boîte aux lettres de campagne
hc_borne_incendie|Borne d'incendie en fonte
hc_botte_foin|Botte de foin
hc_bouee|Bouée de chenal
hc_bouilloire|Bouilloire en zinc
hc_cafetiere|Cafetière émaillée
hc_caisse_enregistreuse|Caisse enregistreuse en laiton
hc_chaise|Chaise paillée en pin
hc_chaise_bascule|Chaise à bascule paillée
hc_charrette_a_bras|Charrette à bras
hc_charrue|Charrue
hc_cloche|Cloche de ferme
hc_etal|Étal de marché
hc_fut_metal|Fût en métal
hc_glaciere|Glacière de ménage
hc_horloge|Pendule de cheminée en chêne
hc_lampe|Lampe à pétrole
hc_lit|Lit en bois
hc_machine_a_coudre|Machine à coudre à pédale
hc_machine_a_ecrire|Machine à écrire
hc_malle|Malle de voyage
hc_nasse|Casier à crabes
hc_panier|Panier d'osier
hc_phonographe|Phonographe à pavillon
hc_piano|Piano droit
hc_poele|Cuisinière à bois en fonte
hc_poele_a_frire|Poêle à frire
hc_pompe|Pompe à bras
hc_pompe_essence|Pompe à essence
hc_poteau_telegraphique|Poteau télégraphique
hc_radio|Poste de TSF
hc_reverbere|Réverbère en fonte
hc_ruche|Ruche blanche
hc_tabouret|Tabouret en chêne
hc_telephone|Téléphone mural
hc_valise|Valise en cuir
jouet_cerceau|Cerceau et baguette
jouet_cerf_volant|Cerf-volant
jouet_cheval_bascule|Cheval à bascule
jouet_cubes|Cubes à lettres
jouet_toupie|Toupie
jouet_train_bois|Train en bois
secteur_banc|Banc de cyprès du bayou
secteur_caisse|Caisse de pin du bayou
secteur_chaise|Chaise paillée du bayou
secteur_lanterne|Lanterne tempête
secteur_nasse|Nasse à écrevisses
secteur_pagaie|Pagaie de pirogue
secteur_pirogue|Pirogue de cyprès
secteur_porte|Porte de cabane
secteur_seau|Seau de cyprès
secteur_table|Table rustique de cuisine
secteur_tonneau|Tonneau de chêne
"""
# famille des modèles fabriqués : d'après la famille de leur fiche, puis le genre
FAMILLES_FICHE = {"maison": "bati", "grange": "bati", "cloture": "ouvrage", "puits": "ouvrage", "caisse": "objet", "tonneau": "objet", "meuble": "mobilier",
                  "enseigne": "decor", "barque": "vehicule", "vehicule": "vehicule", "rue": "mobilier", "menage": "objet", "recipient": "objet", "outil": "objet"}
MEUBLES = {"chaise", "chaise_bascule", "lit", "piano", "poele", "tabouret", "glaciere", "table", "banc"}
GENRES_MATIERE = {"bois": "bois", "peint": "bois", "metal": "metal", "onde": "tole", "email": "metal", "textile": "tissu", "cuir": "cuir", "verre": "verre",
                  "ceramique": "ceramique", "pierre": "pierre", "brique": "brique", "caoutchouc": "caoutchouc"}
MATIERE_FABRIQUE = {"hc_balai": "vegetal", "hc_botte_foin": "vegetal", "hc_panier": "vegetal"}         # le genre « textile » y tient lieu de fibres végétales
VOITURES_NOMS = {
    "f150": ("Pick-up Ford F-150 King Ranch 2015", "moderne"), "silverado": ("Pick-up Chevrolet Silverado 2018", "moderne"), "ram3500": ("Pick-up Dodge Ram 3500", "moderne"),
    "tahoe": ("4x4 Chevrolet Tahoe 2007", "moderne"), "xt6": ("4x4 Cadillac XT6 2023", "moderne"), "camry": ("Berline Toyota Camry", "moderne"),
    "crownvic": ("Berline Ford Crown Victoria 2005", "moderne"), "taxi": ("Taxi Ford Crown Victoria", "moderne"), "tesla": ("Berline Tesla Model 3", "moderne"),
    "mustang65": ("Décapotable Ford Mustang 1965", "moderne"), "generiques": ("Lot de voitures génériques", None), "ford_t_torpedo": ("Ford T torpédo", "1920"),
    "ford_t_berline": ("Ford T berline", "1920"), "ford_t_roadster": ("Ford T roadster", "1920"), "camion_1917": ("Camion 1917", "1920")}
ANIMAUX_NOMS = {"chat": ("chat", "Chat animé"), "shiba": ("chien_shiba", "Chien shiba"), "labrador": ("chien_labrador", "Chien labrador"),
                "pigeon": ("pigeon", "Pigeon"), "mouette": ("mouette", "Mouette")}
BETES_SOURCES = {"poule": ("poule_maxdesign", "Poule animée (modèle téléchargé)"), "grand_heron": ("heron_gris", "Héron cendré (modèle téléchargé)"),
                 "alligator": ("alligator", "Alligator du Mississippi (modèle téléchargé)")}
PASSANTS = {"Female_Adult": "Passante", "Male_Adult": "Passant", "Police_Male": "Policier", "Police_Female": "Policière", "Delivery_Male": "Livreur",
            "Chef_Female": "Cuisinière de métier", "Construction_Male": "Ouvrier", "Female_Party": "Femme en tenue de soirée", "Sports_Female": "Sportive",
            "Sports_Male": "Sportif", "Business_Female": "Femme d'affaires", "Business_Male": "Homme d'affaires", "Gardener_Male": "Jardinier",
            "Security_Male": "Vigile"}


def table(texte):
    return [l.split("|") for l in texte.strip().splitlines()]


def slug(s):
    s = unicodedata.normalize("NFKD", s.replace("œ", "oe")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def lire(f):
    return json.loads((RACINE / f).read_text(encoding="utf-8"))


# ------------------------------------------------------------------ assets/CREDITS.md
class Credits:
    def __init__(self):
        if not CREDITS_SOURCE.is_file():
            sys.exit("assets/CREDITS.md absent : les fiches existantes font foi, rien n'est engendré.")
        self.lignes = [l.rstrip() for l in CREDITS_SOURCE.read_text(encoding="utf-8").splitlines()]

    def ligne(self, marque, *attendus):
        """La ligne qui contient `marque` ; chaque chaîne attendue doit s'y trouver (traçabilité de ce que le script affirme)."""
        for l in self.lignes:
            if marque in l:
                manque = [a for a in attendus if a not in l]
                if manque:
                    sys.exit("CREDITS.md, ligne « %s » : introuvable %s" % (marque, manque))
                return l
        sys.exit("CREDITS.md : aucune ligne ne contient « %s »" % marque)

    @staticmethod
    def url(ligne, motif="http"):
        return next(u for u in re.findall(r"https?://[^\s)\]|<>]+", ligne) if motif in u).rstrip(".,;:")

    def voitures(self):
        """{dossier: (titre, auteur, url, licence, mention, ligne)}"""
        res = {}
        for l in self.lignes:
            m = re.match(r"\| (?:Voiture|Camion)[^|]*?\(`voitures/(\w+)/`[^|]*\| « (.+?) », (.+?), \[Sketchfab\]\((\S+?)\) \| (CC BY 4\.0)(?: \((.+?)\))? \|", l)
            if m:
                res[m[1]] = (m[2], m[3], m[4], m[5], m[6], l)
        return res

    def animaux(self):
        res = {}
        for l in self.lignes:
            m = re.match(r"\| [^|]*\(`animaux/(\w+)/`[^|]*\| « (.+?) », (.+?), \[Sketchfab\]\((\S+?)\) \| (CC BY 4\.0) \|", l)
            if m:
                res[m[1]] = (m[2], m[3], m[4], m[5], l)
        return res


# ------------------------------------------------------------------ mesures
def gltf(chemin):
    """Bornes d'un glTF / GLB : (dimensions [x, z, y] dans le repère z en haut, nombre de maillages posés) ; None si le fichier manque."""
    if not chemin.is_file():
        return None
    b = chemin.read_bytes()
    g = json.loads(b[20:20 + struct.unpack("<I", b[12:16])[0]] if b[:4] == b"glTF" else b)

    def produit(a, c):
        return [[sum(a[i][k] * c[k][j] for k in range(4)) for j in range(4)] for i in range(4)]

    def matrice(n):
        if "matrix" in n:
            return [[n["matrix"][4 * j + i] for j in range(4)] for i in range(4)]
        x, y, z, w = n.get("rotation", [0, 0, 0, 1])
        s, t = n.get("scale", [1, 1, 1]), n.get("translation", [0, 0, 0])
        r = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
             [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
        return [[r[i][j] * s[j] for j in range(3)] + [t[i]] for i in range(3)] + [[0, 0, 0, 1]]

    lo, hi, nb = [1e30] * 3, [-1e30] * 3, [0]

    def visite(i, parent):
        n = g["nodes"][i]
        m = produit(parent, matrice(n))
        if "mesh" in n:
            nb[0] += 1
            for p in g["meshes"][n["mesh"]]["primitives"]:
                a = g["accessors"][p["attributes"]["POSITION"]]
                for k in range(8):
                    c = [a["max" if k >> j & 1 else "min"][j] for j in range(3)] + [1]
                    q = c if "skin" in n else [sum(m[r][j] * c[j] for j in range(4)) for r in range(4)]
                    for j in range(3):
                        lo[j], hi[j] = min(lo[j], q[j]), max(hi[j], q[j])
        for e in n.get("children", []):
            visite(e, m)

    for r in g["scenes"][g.get("scene", 0)]["nodes"]:
        visite(r, [[float(i == j) for j in range(4)] for i in range(4)])
    x, y, z = (round(hi[j] - lo[j], 3) for j in range(3))
    return [x, z, y], nb[0]


def mesurer():
    """Sous Blender : bornes des animaux (échelle finale de blender/animaux.py) et des passants, en [longueur, largeur, hauteur]."""
    import bpy
    import numpy as np
    sys.path.insert(0, str(RACINE / "blender"))
    import animaux
    res = json.loads(MESURES.read_text(encoding="utf-8")) if MESURES.is_file() else {"note": "", "animaux": {}, "passants": {}}
    res["note"] = "Écrit par tools/catalogue_fiches.py --mesurer : [longueur (avant-arrière), largeur, hauteur] en mètres, au repos."

    def vide():
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def dims(p):
        d = p.max(0) - p.min(0)
        return [round(float(d[1]), 3), round(float(d[0]), 3), round(float(d[2]), 3)]

    for e in animaux.FICHIERS:
        if animaux.disponible(e):
            vide()
            res["animaux"][e] = dims(animaux.charge(e).V)
    for nom in PH.PEOPLE:
        f = RACINE / "assets" / "people" / nom / (nom + ".fbx")
        if f.is_file():
            vide()
            bpy.ops.import_scene.fbx(filepath=str(f))
            bpy.context.view_layer.update()
            obs = [o for o in bpy.data.objects if o.type == "MESH"]
            p = np.concatenate([np.array([o.matrix_world @ v.co for v in o.data.vertices]) for o in obs])
            res["passants"][nom] = dims(p)
    ecrire(MESURES, res)
    print("mesures :", len(res["animaux"]), "animaux,", len(res["passants"]), "passants")


# ------------------------------------------------------------------ fiches
class Fiches:
    def __init__(self):
        self.liste = []                     # (fiche, fichiers à mesurer qui manquent)
        self.cr = Credits()
        self.mesures = json.loads(MESURES.read_text(encoding="utf-8")) if MESURES.is_file() else {"animaux": {}, "passants": {}}

    def ajoute(self, nom, famille, alias, source, id=None, etat="atelier", dim=None, matiere=None, note=None, manque=False, **autres):
        a = dict(format=1, id=id or slug(nom), nom=nom, famille=famille, etat=etat, **{k: v for k, v in autres.items() if v})
        if dim:
            a["dim"] = [round(float(v), 3) for v in dim]
        if matiere:
            a["matiere"] = matiere
        a["alias"] = list(dict.fromkeys(alias))
        a["source"] = {k: v for k, v in source.items() if v}
        if note:
            a["note"] = " ".join(note) if isinstance(note, list) else note
        self.liste.append((a, manque))

    def mesure_gltf(self, dossier, fichier, notes):
        r = gltf(RACINE / dossier / fichier)
        if r is None:
            notes.append("Non mesuré : fichier absent du disque.")
            return None
        if r[1] > 1:
            notes.append("Le fichier contient %d maillages : dim est l'encombrement de l'ensemble." % r[1])
        return r[0]

    # -------------------------------------------------- Poly Haven
    def poly_haven(self):
        ligne = self.cr.ligne("Textures, ciels, objets et plantes", "Poly Haven", "CC0", "https://polyhaven.com")
        self.cr.ligne("Intérieurs des commerces", "Poly Haven", "CC0", "https://polyhaven.com/a/<nom>")
        self.cr.ligne("Zone montagneuse (`assets/montagne/`", "Poly Haven", "CC0", "https://polyhaven.com/a/<nom>")
        self.cr.ligne("Nature du bayou", "Poly Haven", "CC0")
        assert ligne

        def src(nom, script, dossier, modifs=None):
            assert (RACINE / script).is_file()
            return dict(genre="externe", auteur="Poly Haven", url="https://polyhaven.com/a/" + nom, licence="CC0", dossier=dossier, reprise="script",
                        modifications=modifs)

        interieurs = ("Pièces assemblées, mises à l'échelle, certaines décimées ou retouchées (tools/commerces_meubles.py) : dim est celle du fichier d'origine.")
        noms = {o: (m, n) for o, m, n in table(TEXTURES_NOMS)}
        for liste, racine, script, sous in ((PH.TEXTURES, "assets/textures", "tools/assets.py", ""), (PH.INT_TEXTURES, "assets/interieurs/textures", "tools/assets.py", ""),
                                            (BA.MATIERES, "assets/bayou/textures", "tools/bayou_assets.py", ""),
                                            (MA.MATIERES, "assets/montagne/textures", "tools/montagne_assets.py", "")):
            for o in liste:
                m, n = noms[o]
                self.ajoute("Matière " + n[0].lower() + n[1:], "texture", [o], src(o, script, racine + "/" + o), id=slug(n), matiere=m)
        noms = {o: (f, m, n) for o, f, m, n in table(MODELES_NOMS)}
        for liste, racine, script, modifs in ((PH.MODELS, "assets/models", "tools/assets.py", None),
                                              (PH.INT_MODELS, "assets/interieurs/models", "tools/assets.py", interieurs),
                                              (BA.MODELES, "assets/bayou/models", "tools/bayou_assets.py", None),
                                              (list(MA.MODELES), "assets/montagne/models", "tools/montagne_assets.py",
                                               "Conifères éclaircis et décimés, rochers et bois mort mis à l'échelle (tools/montagne_export.py).")):
            for o in liste:
                f, m, n = noms[o]
                notes = []
                dim = self.mesure_gltf(racine + "/" + o, o + ".gltf", notes)
                self.ajoute(n, f, [o], src(o, script, racine + "/" + o, modifs), dim=dim, matiere=m, note=notes, manque=dim is None)
        n = PH.SKIES[0]
        self.ajoute("Ciel dégagé à nuages épars (Kloofendal)", "texture", [n], src(n, "tools/assets.py", "assets/skies"), id="ciel_kloofendal", matiere="aucune")

    # -------------------------------------------------- autres ressources d'autrui
    def autres_externes(self):
        cr = self.cr
        l = cr.ligne("Statue d'Andrew Jackson", "Clark Mills", "Smithsonian", "CC0", "https://3d.si.edu")
        self.ajoute("Statue d'Andrew Jackson", "decor", ["statue", "andrew-jackson"], dict(
            genre="externe", auteur="Smithsonian, National Portrait Gallery (d'après Clark Mills)", url=cr.url(l, "si.edu"), licence="CC0", titre="NPG.85.8",
            dossier="assets/statue", reprise="script", provenance=l), matiere="metal",
            note="Dimensions omises : l'unité du fichier n'est pas le mètre, la taille est fixée par blender/statue.py.")
        l = cr.ligne("Cheval avec squelette", "Lyndon Daniels", "ChadM", "CC0", "Rigged Horse")
        self.ajoute("Cheval avec squelette", "animal", ["cheval_ogarigged", "riggedHorse"], dict(
            genre="externe", auteur="Lyndon Daniels (squelette ajouté par ChadM)", url=cr.url(l, "opengameart"), licence="CC0", titre="Rigged Horse",
            dossier="assets/models/cheval_ogarigged", reprise="à la main", provenance=l, modifications="Base de la mule, déformé en mule par tools/mule_vraie.py."),
            matiere="chair", note="Dimensions omises : fichier .blend, non mesuré.")
        for o, n, fichier in (("megascans_white_marble", "Marbre blanc scanné", "white_marble_qkrl1kp0_4k.zip"),
                              ("megascans_ziarat_white_marble", "Marbre blanc de Ziarat scanné", "ziarat_white_marble_tgzkdehv_8k.zip")):
            l = cr.ligne("Marbres scannés", "Quixel Megascans", "Fab, licence standard", fichier, o)
            self.ajoute("Matière " + n[0].lower() + n[1:], "texture", [o], dict(
                genre="externe", auteur="Quixel Megascans", url=cr.url(l, "fab.com"), licence="Fab, licence standard", dossier="assets/textures/" + o, reprise="à la main",
                mention="À ne pas redistribuer hors d'un projet Unreal.", provenance=l), id=slug(n), matiere="pierre")
        l = cr.ligne("Scans de plumes", "Feather Atlas", "domaine public", "plumes_heron_fws")
        self.ajoute("Plumes de grand héron bleu", "texture", ["plumes_heron_fws"], dict(
            genre="externe", auteur="The Feather Atlas, U.S. Fish and Wildlife Service", url=cr.url(l, "fws.gov"), licence="domaine public",
            dossier="assets/textures/plumes_heron_fws", reprise="à la main", provenance=l.lstrip("- ")), matiere="plume")
        cr.ligne("les photos des vitraux", "source non précisée")
        self.ajoute("Vitraux de la cathédrale (photos)", "texture", ["cathedrale_st_louis/vitraux"], dict(
            genre="externe", auteur="photos fournies par l'utilisateur", url="inconnu", licence="inconnu", dossier="references/cathedrale_st_louis/vitraux",
            reprise="à la main", modifications="Redressées pour servir de textures aux vitraux."), id="vitraux_cathedrale", matiere="verre",
            note="CREDITS.md : « source non précisée ». Licence et adresse à demander à l'utilisateur avant toute diffusion.")
        # voitures
        autos = (RACINE / "blender" / "autos.py").read_text(encoding="utf-8")
        cles = re.findall(r'"(car_\w+)": dict\(dossier="(\w+)", long=([\d.]+)', autos)
        for d, (titre, auteur, url, licence, mention, ligne) in cr.voitures().items():
            nom, epoque = VOITURES_NOMS[d]
            alias = [d] + [k for k, x, _ in cles if x == d]
            longueur = next((float(v) for _, x, v in cles if x == d), None)
            f = sorted((RACINE / "assets" / "voitures" / d).glob("*.glb"))
            dim, notes, manque = None, [], False
            if longueur:
                r = gltf(f[0]) if f else None
                if r:
                    ex, ey, ez = r[0]
                    k = longueur / ey                                   # longueur imposée par blender/autos.py
                    dim = [longueur, ex * k, ez * k]
                else:
                    notes.append("Non mesuré : fichier absent du disque.")
                    manque = True
            else:
                notes.append("Dimensions omises : pas encore branchée dans le jeu, échelle du fichier arbitraire et longueur finale non fixée.")
            self.ajoute(nom, "vehicule", alias, dict(genre="externe", auteur=auteur, url=url, licence=licence, titre=titre, mention=mention,
                                                     dossier="assets/voitures/" + d, reprise="à la main", provenance=ligne), dim=dim, matiere="metal",
                        note=notes, manque=manque, epoque=epoque)
        # animaux de la ville
        l_modif = cr.ligne("Animaux, modifications", "Mis à l'échelle", "CC BY 4.0")
        for d, (titre, auteur, url, licence, ligne) in cr.animaux().items():
            id, nom = ANIMAUX_NOMS[d]
            dim = self.mesures["animaux"].get(d)
            self.ajoute(nom, "animal", [d, "animaux/" + d], dict(genre="externe", auteur=auteur, url=url, licence=licence, titre=titre, dossier="assets/animaux/" + d,
                                                                 reprise="à la main", provenance=ligne, modifications=l_modif.split("CC BY 4.0", 1)[1].split(". ", 1)[1]),
                        id=id, dim=dim, matiere="chair", note="Mesuré au repos à l'échelle de blender/animaux.py, avant les ajouts (ailes, collier)." if dim else
                        "Dimensions omises : non mesuré (--mesurer sous Blender).", manque=not dim)
        # modèles téléchargés des bêtes du village
        externes = lire("data/faune/modeles_externes.json")
        modeles = {k: dict(v) for k, v in externes.items() if k != "_"}
        modeles["poule_ga"] = None
        for k, v in modeles.items():
            if k == "poule_ga":
                l = cr.ligne("Poule mouchetée", "Galaxy Abundant", "CC BY 4.0", "poule_ga")
                ref, nom, dossier, url, auteur = "poule_mouchetee", "Poule mouchetée (modèle téléchargé)", "poule_ga", cr.url(l, "3d-models"), "Galaxy Abundant"
            else:
                dossier = v["fichier"].split("/")[-2]
                l = cr.ligne("models/faune/" + dossier + "/", v["url"], v["auteur"].split()[0], v["licence"])
                nom, url, auteur, ref = BETES_SOURCES[k][1], v["url"], v["auteur"], slug(BETES_SOURCES[k][0]) + "_telecharge"
            titre = re.search(r"« (.+?) »", l)[1]
            self.ajoute(nom, "animal", ["faune/" + dossier], dict(genre="externe", auteur=auteur, url=url, licence="CC BY 4.0", titre=titre,
                                                                  dossier="assets/models/faune/" + dossier, reprise="à la main", provenance=l.lstrip("- ")),
                        id=ref, matiere="chair", note="Dimensions omises : échelle du fichier d'origine arbitraire ; la taille finale est celle de notre squelette.")
        # robes
        l = cr.ligne("« Dress »", "Andrew Lebedev", "CC BY 4.0", "assets/dress/dress.glb")
        notes = []
        dim = self.mesure_gltf("assets/dress", "dress.glb", notes)
        self.ajoute("Robe portefeuille de Camille", "personnage", ["dress/dress.glb"], dict(
            genre="externe", auteur="Andrew Lebedev", url=cr.url(l, "3d-models"), licence="CC BY 4.0", titre="Dress", dossier="assets/dress", reprise="à la main",
            modifications="Ajustée et simulée en tissu ; couleur et émission d'origine modifiées.", provenance=l), dim=dim, matiere="tissu", note=notes, manque=dim is None)
        for f, nom in (("black_dress", "Robe noire (essai)"), ("long_evening_dress", "Robe de soirée longue (essai)"),
                       ("hight-poly_summer_formal_dress", "Robe d'été habillée (essai)")):
            notes = ["Absent de CREDITS.md et cité par aucun script : auteur, licence et adresse à retrouver (ou fichier à écarter)."]
            dim = self.mesure_gltf("assets/dress", f + ".glb", []) if f == "long_evening_dress" else None
            if dim is None:
                notes.append("Dimensions omises : unité du fichier non métrique ou non mesurée.")
            self.ajoute(nom, "personnage", ["dress/%s.glb" % f], dict(genre="externe", auteur="inconnu", url="inconnu", licence="inconnu", dossier="assets/dress",
                                                                      reprise="à la main"), dim=dim, matiere="tissu", note=notes, etat="provisoire",
                        manque=not (RACINE / "assets" / "dress" / (f + ".glb")).is_file() or (f == "long_evening_dress" and dim is None))

    # -------------------------------------------------- personnages et animations
    def personnages(self):
        cr = self.cr
        l = cr.ligne("Passants et animations", "Microsoft Rocketbox", "MIT", "mention du copyright Microsoft à conserver")
        url = cr.url(l, "github.com")

        def rb(dossier, mention="Mention du copyright Microsoft à conserver.", **k):
            return dict(genre="externe", auteur="Microsoft (Rocketbox)", url=url, licence="MIT", mention=mention, dossier=dossier, reprise="script", **k)

        for d in PH.PEOPLE:
            genre, num = d.rsplit("_", 1)
            nom = "%s %s" % (PASSANTS[genre], num)
            dim = self.mesures["passants"].get(d)
            self.ajoute(nom, "personnage", [d], rb("assets/people/" + d), dim=dim, matiere="chair",
                        note="Pose en T : la largeur est l'envergure des bras." if dim else "Dimensions omises : FBX non mesuré (--mesurer sous Blender).", manque=not dim)
        self.ajoute("Mouvements des passants (%d)" % len(PH.MOVES), "animation", ["people/moves"], rb("assets/people/moves"), id="mouvements_passants")
        self.ajoute("Gestes de conversation (%d)" % len(PH.GESTES), "animation", ["people/gestes"], rb("assets/people/gestes"), id="gestes_conversation")
        cr.ligne("Clips de `tools/pose_vie.py`", "Rocketbox")
        self.ajoute("Clips de vie de rue et objets tenus", "animation", ["pose_vie"], dict(
            genre="calculé", fabrique="tools/pose_vie.py", derive_de=["mouvements_passants"], licence="MIT", auteur="projet, d'après Microsoft Rocketbox"),
            id="clips_vie_de_rue")
        # MetaHuman
        l = cr.ligne("la plupart des passants portent une tête MetaHuman", "27 des 29", "Epic Games")
        note = "CREDITS.md ne donne pas d'adresse pour ce contenu d'Epic."
        self.ajoute("Têtes MetaHuman des passants (27 préréglages)", "personnage", ["out/vieux_carre/mh"], dict(
            genre="externe", auteur="Epic Games", url="inconnu", licence="Licence d'Epic Games pour les MetaHumans", dossier="out/vieux_carre/mh", reprise="à la main",
            mention="À relire avant toute diffusion ; fichiers sources à ne pas redistribuer.", provenance=l), id="tetes_metahuman", matiere="chair",
            note=[note, "Dimensions omises : têtes assemblées dans Unreal."])
        l = cr.ligne("MetaHuman Creator Core Data » d'Epic Games (contenu facultatif", "Licence MetaHuman d'Epic Games", "le personnage joué")
        self.ajoute("MetaHuman Creator Core Data", "personnage", ["MetaHumanCharacter/Content/Optional"], dict(
            genre="externe", auteur="Epic Games", url="inconnu", licence="Licence MetaHuman d'Epic Games", reprise="à la main",
            mention="Contenu réservé à Unreal Engine.", provenance=l), id="metahuman_core_data", matiere="chair",
            note=[note, "Dimensions omises : lot de vêtements, cheveux, textures et préréglages."])
        # Game Animation Sample
        note = "CREDITS.md ne donne pas l'adresse Fab."
        for id, nom, marque, dossier, attendus in (
                ("deplacements_uefn", "Déplacements du mannequin UEFN (motion matching)", "Animations migrées du « Game Animation Sample »",
                 "unreal/VieuxCarre/Content/Characters/UEFN_Mannequin", ("170 fichiers", "Fab")),
                ("animations_banc", "S'asseoir sur les bancs et les chaises (14 séquences)", "Animations de banc du « Game Animation Sample »",
                 "unreal/VieuxCarre/Content/Characters/UEFN_Mannequin/Animations/Interactions/Bench", ("14 séquences", "Fab")),
                ("releve_sur_le_dos", "Se relever du dos", "Animation de relevé sur le dos", None, ("M_ragdoll_getup_stand_B", "PA_CamillePhysique"))):
            l = cr.ligne(marque, *attendus)
            alias = ["M_ragdoll_getup_stand_B", "PA_CamillePhysique"] if id == "releve_sur_le_dos" else [dossier.split("Content/")[1]]
            self.ajoute(nom, "animation", alias, dict(genre="externe", auteur="Epic Games (Game Animation Sample)", url="inconnu",
                                                      licence="Fab, licence standard", dossier=dossier, reprise="à la main",
                                                      mention="Contenu réservé à Unreal Engine.", provenance=l), id=id, note=note)

    # -------------------------------------------------- sons
    def sons(self):
        cr = self.cr
        moss = cr.ligne("Générateur de sons", "MOSS-SoundEffect v2.0", "OpenMOSS", "Apache 2.0", "`sons/ia/`", "sons/bayou/", "`sons/faune/`")
        cr.ligne("`assets/sons/synthese/`", "aucune licence tierce", "tools/synthese_sons.py")
        cr.ligne("`assets/sons/magie/`", "tools/magie_sons.py", "aucun enregistrement")
        voix = cr.ligne("Générateur de voix", "Qwen", "Apache 2.0", "`voix/`")
        ia = dict(auteur="généré localement par MOSS-SoundEffect v2.0 (OpenMOSS)", licence="Apache 2.0")
        projet = dict(auteur="projet (synthèse originale)", licence="aucune licence tierce")

        def son(id, nom, dossier, fabrique, qui, note=None):
            self.ajoute(nom, "son", [dossier], dict(genre="calculé", fabrique=fabrique, dossier="assets/" + dossier, **qui), id=id, note=note)

        son("sons_ambiance_synthese", "Sons et airs d'ambiance synthétisés", "sons/synthese", "tools/synthese_sons.py", projet)
        son("sons_magie", "Two-step cadien du fais-do-do", "sons/magie", "tools/magie_sons.py", projet)
        son("sons_ia_ville", "Sons de ville générés", "sons/ia", "tools/generer_sons.py", ia)
        son("sons_bayou", "Sons du bayou", "sons/bayou", "tools/bayou_sons_ia.py", ia,
            "Lot mêlé : synthèse originale (tools/bayou_sons.py, rite de tools/bayou_rituel_sons.py) ; sous-dossiers avant/ et synthese_douce/ : anciennes versions gardées.")
        son("sons_betes_village", "Voix des bêtes du village", "sons/faune", "tools/faune/sons_ia.py", ia)
        son("sons_armes", "Sons des armes", "sons/armes", "tools/armes_sons_ia.py", ia,
            "sons/armes n'est pas nommé dans CREDITS.md : générateur d'après tools/armes_sons_ia.py et data/armes/sons.json. Les fichiers *_jeu.wav "
            "sont des versions retouchées dont le script n'a pas été trouvé.")
        son("voix_personnages", "Voix synthétiques des personnages", "voix", "tools/generer_voix.py",
            dict(auteur="généré localement par Qwen3-TTS (Qwen)", licence="Apache 2.0", url=cr.url(voix, "huggingface")))
        assert moss
        l = cr.ligne("`sons/pas_tinyworlds/`", "TinyWorlds", "CC0", "[kdd]DifferentSteps.zip")
        self.ajoute("Pas sur bois, pierre, gravier, feuilles et boue", "son", ["sons/pas_tinyworlds"], dict(
            genre="externe", auteur="TinyWorlds", url=cr.url(l, "opengameart"), licence="CC0", titre="Different steps on wood, stone, leaves, gravel and mud",
            dossier="assets/sons/pas_tinyworlds", reprise="à la main", provenance=l), id="sons_pas_tinyworlds")

    # -------------------------------------------------- modèles fabriqués, armes, bêtes
    def fabriques(self):
        noms = dict(table(FABRIQUES_NOMS))
        for f in sorted((RACINE / "data" / "modeles" / "fiches").glob("*.json")):
            d = json.loads(f.read_text(encoding="utf-8"))
            i, genre = d["id"], d.get("parametres", {}).get("genre")
            rapport = RACINE / "out" / "modeles" / i / "rapport.json"
            r = json.loads(rapport.read_text(encoding="utf-8")) if rapport.is_file() else {}
            modele = rapport.parent / (i + ".json")
            matiere, notes = MATIERE_FABRIQUE.get(i), []
            if not matiere and modele.is_file():
                compte = {}
                for m in json.loads(modele.read_text(encoding="utf-8")).get("matieres", {}).values():
                    k = GENRES_MATIERE.get(m.get("genre"))
                    if k:
                        compte[k] = compte.get(k, 0) + 1
                matiere = max(compte, key=compte.get) if compte else None
            manque = not r or not matiere
            if not r:
                notes.append("out/modeles/%s absent : dimensions non lues." % i)
            famille = "mobilier" if genre in MEUBLES else FAMILLES_FICHE[d["famille"]]
            autres = {}
            if i.startswith(("hc_", "jouet_")) or i == "essai10_berline":
                autres["epoque"] = "1920"
            if (rapport.parent / (i + ".fbx")).is_file():
                autres["fichiers"] = {"fbx": "out/modeles/%s/%s.fbx" % (i, i)}
            self.ajoute(noms.get(i, i), famille, [i], dict(genre="fabriqué", fabrique="data/modeles/fiches/" + f.name), dim=r.get("dims"),
                        matiere=matiere or "inconnu", note=notes, manque=manque, **autres)

    def armes(self):
        for k, x in lire("data/armes/referentiel.json")["armes"].items():
            mats = x["maillage"].get("matieres_d_origine", [])
            if any(m.startswith(("acier", "peinture")) for m in mats):
                matiere = "metal"
            else:
                premier = (mats or ["acier"])[0].split("_")[0]
                matiere = {"hickory": "bois", "noyer": "bois", "if": "bois", "verre": "verre", "papier": "papier", "cuir": "cuir"}.get(premier, "metal")
            autres = {"epoque": "1920"}
            glb = x["fichiers"].get("glb")
            if glb:
                autres["fichiers"] = {"glb": glb}
            self.ajoute(x["nom"]["fr"], "arme", [k, x["fichiers"]["maillage"]], dict(genre="fabriqué", fabrique="blender/armes.py"), id=k,
                        dim=x["maillage"]["dimensions_m"], matiere=matiere, **autres)

    def betes(self):
        externes = lire("data/faune/modeles_externes.json")
        for k, x in lire("data/faune/referentiel.json")["animaux"].items():
            m = x["modele"]
            derive, qui, notes = [], {}, ["dim : encombrement au repos (data/faune/referentiel.json), x vers l'avant."]
            if k == "chien_catahoula":
                texte = (RACINE / "tools" / "faune" / "chien.py").read_text(encoding="utf-8")
                assert "« Labrador Dog » de kenchoo, CC BY 4.0" in texte
                derive, qui = ["chien_labrador"], dict(licence="CC BY 4.0", mention="Modèle d'origine « Labrador Dog » de kenchoo : la mention reste obligatoire.")
            elif k in externes:
                derive = [slug(BETES_SOURCES[k][0]) + "_telecharge"]
                qui = dict(licence="CC BY 4.0", mention="La variante photo adapte le modèle de %s (tools/faune/adapte_modele.py)." % externes[k]["auteur"])
                notes.append("Sans le fichier source, la bête procédurale sert de repli.")
            assert (RACINE / "tools" / "faune" / "construire.py").is_file()
            self.ajoute(x["nom"][0].upper() + x["nom"][1:] + " du village", "animal", [k], dict(
                genre="fabriqué", fabrique="tools/faune/construire.py", derive_de=derive, **qui), id=k, dim=m["dimensions_m"], matiere="chair",
                note=notes, fichiers={"glb": m["glb"][0]})

    def tout(self):
        self.fabriques()
        self.armes()
        self.betes()
        self.poly_haven()
        self.autres_externes()
        self.personnages()
        self.sons()
        # deux ids identiques : la seconde fiche prend sa famille en suffixe
        pris = {}
        for a, _ in self.liste:
            if a["id"] in pris:
                a["id"] += "_" + a["famille"]
            pris[a["id"]] = a
        noms = {}
        for a, _ in self.liste:
            for n in {a["id"], *a["alias"]}:
                if n in noms:
                    sys.exit("nom « %s » pris deux fois : %s et %s" % (n, noms[n], a["id"]))
                noms[n] = a["id"]
        return self.liste


def existantes():
    return {f: json.loads(f.read_text(encoding="utf-8")) for f in sorted(CATALOGUE.glob("*/*.json"))}


def a_la_main(a):
    return "genere" not in a or a["genere"].get("empreinte") != empreinte(a)


def d_un_autre(a):
    """Corrigée à la main, ou engendrée par un autre script (tools/catalogue_modeles.py) : ce script n'y touche pas."""
    return a_la_main(a) or a["genere"]["par"] != MOI


def range_cles(a):
    return {k: a[k] for k in ORDRE if k in a}


def engendrer(blanc):
    avant = existantes()
    couverts = {n: f for f, a in avant.items() if d_un_autre(a) for n in {a["id"], *a.get("alias", [])}}
    bilan = dict(creees=[], recrites=[], inchangees=0, gardees_main=[], couvertes=[], gardees_absent=[], orphelines=[])
    voulus = set()
    for a, manque in Fiches().tout():
        f = CATALOGUE / a["famille"] / (a["id"] + ".json")
        deja = {couverts[n] for n in {a["id"], *a["alias"]} if n in couverts}
        if f in avant and d_un_autre(avant[f]):
            voulus.add(f)
            bilan["gardees_main"].append(f)
            continue
        if deja:
            bilan["couvertes"].append((a["id"], sorted(deja)[0]))
            continue
        voulus.add(f)
        a = range_cles(a)
        a["genere"] = {"par": MOI, "empreinte": empreinte(a)}
        if "carte" in avant.get(f, {}):
            a = range_cles(a | {"carte": avant[f]["carte"]})
        chemin = avant.get(f, {}).get("fichiers", {}).get("unreal")          # posé par tools/catalogue_quartiers.py
        if chemin:
            a = range_cles(a | {"fichiers": a.get("fichiers", {}) | {"unreal": chemin}})
        if f in avant:
            if manque:
                bilan["gardees_absent"].append(f)
                continue
            if avant[f] == a:
                bilan["inchangees"] += 1
                continue
            bilan["recrites"].append(f)
        else:
            bilan["creees"].append(f)
        if not blanc:
            ecrire(f, a)
    bilan["orphelines"] = [f for f, a in avant.items() if f not in voulus and not d_un_autre(a)]
    bilan["gardees_main"] += [f for f, a in avant.items() if a_la_main(a) and f not in voulus]
    return bilan


# ------------------------------------------------------------------ hors catalogue et crédits
HORS_MARQUES = ["Générateur de voix", "Générateur de sons", "Textures, ciels, objets et plantes", "Passants et animations", "Nature du bayou",
                "Les visages des passants", "Depuis le 22/12/2026", "Les enseignes, néons", "Outils téléchargés hors du dépôt",
                "« Game Animation Sample » d'Epic Games (Fab", "Bibliothèques Rust", "Dialogues hors ligne", "- llama.cpp", "- Modèle Qwen", "- Modèle Mistral",
                "- Modèle Gemma", "Outils de modélisation", "- Node.js", "`assets/sons/synthese/`", "Animaux, modifications", "Intérieurs des commerces",
                "- Modèles, textures en 1k", "- Matières en 2k (7)", "- Modifications : pièces assemblées", "Héros masculin", "`assets/sons/magie/`",
                "Zone montagneuse", "- Modèles, textures en 2k (13)", "- Matières en 2k (16)", "- Ajout du 26/12", "- Modifications : conifères",
                "Skills Blender", "Bêtes du village du bayou", "- Photos de comparaison des bêtes", "  - "]


def hors_catalogue(blanc):
    """Paragraphes de CREDITS.md qui ne décrivent pas un asset précis (outils, lots, références), recopiés mot pour mot."""
    cr = Credits()
    paras = [l for l in cr.lignes if any((l.startswith(m) if m.startswith(("- ", "  - ")) else m in l[:200]) for m in HORS_MARQUES)]
    for l in cr.lignes:                                   # les lignes de tableau de ces paragraphes n'ont pas de fiche propre
        if l.startswith(("| Générateur", "| Textures", "| Passants", "| Nature")) and l not in paras:
            paras.append(l)
    d = {"note": "Lignes de crédits qui ne tiennent pas dans une fiche d'asset : outils, logiciels, lots et références.", "lignes": paras}
    d["genere"] = {"par": MOI, "empreinte": empreinte(d)}
    if HORS.is_file() and a_la_main(json.loads(HORS.read_text(encoding="utf-8"))):
        return json.loads(HORS.read_text(encoding="utf-8"))
    if not blanc:
        ecrire(HORS, d)
    return d


def credits_md(fiches, hors):
    formes = [a for a in fiches if a["etat"] == "provisoire" and a.get("genere", {}).get("par", MOI) != MOI]     # rien n'est fait : rien à créditer
    fiches = sorted((a for a in fiches if a not in formes), key=lambda a: (a["famille"], a["id"]))
    L = ["# Crédits des ressources", "",
         "Engendré par `tools/catalogue_fiches.py` depuis `monde/catalogue/` : ne pas corriger ce fichier, corriger la fiche.", ""]

    def cellule(s):
        return str(s or "").replace("|", "/")

    def anciens(a):
        return ", ".join("`%s`" % n for n in a.get("alias", []))

    externes = [a for a in fiches if a["source"]["genre"] == "externe"]
    groupes = {}
    for a in externes:
        s = a["source"]
        groupes.setdefault((s.get("auteur", "inconnu"), s["licence"]), []).append(a)
    for (auteur, licence), g in sorted(groupes.items(), key=lambda k: -len(k[1])):
        titre = "Auteur et licence inconnus" if (auteur, licence) == ("inconnu", "inconnu") else "%s : %s" % (auteur, licence)
        L += ["## %s (%d)" % (titre, len(g)), ""]
        mentions = list(dict.fromkeys(a["source"]["mention"] for a in g if a["source"].get("mention")))
        L += ["Obligation ou réserve : " + m for m in mentions] + ([""] if mentions else [])
        if len(g) > 4 and auteur == "Poly Haven":
            L += ["Page de chaque élément : <https://polyhaven.com/a/<nom>> ([Poly Haven](https://polyhaven.com)).", ""]
            for fam in sorted({a["famille"] for a in g}):
                L += ["- %s : %s." % (fam, ", ".join("%s (`%s`)" % (a["nom"], a["alias"][0]) for a in g if a["famille"] == fam))]
        elif len({a["source"]["url"] for a in g}) == 1 and len(g) > 4:
            L += ["Source : %s" % g[0]["source"]["url"], ""]
            L += ["- %s : %s." % (fam, ", ".join("%s (%s)" % (a["nom"], anciens(a)) for a in g if a["famille"] == fam)) for fam in sorted({a["famille"] for a in g})]
        else:
            L += ["| Ressource | Ancien nom | Titre | Adresse | Licence | Dossier |", "|---|---|---|---|---|---|"]
            for a in g:
                s = a["source"]
                L.append("| %s | %s | %s | %s | %s | %s |" % (cellule(a["nom"]), cellule(anciens(a)), "« %s »" % cellule(s["titre"]) if s.get("titre") else "",
                                                             s["url"], cellule(s["licence"]), "`%s`" % s["dossier"] if s.get("dossier") else ""))
        L.append("")
        modifs = {}
        for a in g:
            if a["source"].get("modifications"):
                modifs.setdefault(a["source"]["modifications"], []).append(a["nom"])
        if modifs:
            L += ["Modifications :"] + ["- %s : %s" % (", ".join(n), m) for m, n in modifs.items()] + [""]
        prov = list(dict.fromkeys(a["source"]["provenance"] for a in g if a["source"].get("provenance")))
        if prov:
            L += ["Provenance détaillée :", ""] + prov + [""]
    L += ["## Fabriqué et calculé par le projet", ""]
    par_script = {}
    for a in fiches:
        s = a["source"]
        if s["genre"] != "externe":
            cle = "data/modeles/fiches/" if s["fabrique"].startswith("data/modeles/fiches/") else s["fabrique"]
            par_script.setdefault((cle, s.get("auteur", ""), s.get("licence", "")), []).append(a)
    for (script, auteur, licence), g in sorted(par_script.items()):
        tete = " ; ".join(x for x in ("`%s`" % script, auteur, licence) if x)
        L.append("- %s (%d) : %s." % (tete, len(g), ", ".join(a["nom"] for a in g)))
        for a in g:
            s = a["source"]
            if s.get("derive_de") or s.get("mention"):
                L.append("  - %s : tiré de %s.%s" % (a["nom"], ", ".join("`%s`" % n for n in s.get("derive_de", [])) or "rien",
                                                  " " + s["mention"] if s.get("mention") else ""))
            if s.get("url"):
                L.append("  - %s : %s" % (a["nom"], s["url"]))
            if s.get("provenance"):
                L.append("  - " + s["provenance"])
    a_verifier = [a for a in fiches if "inconnu" in (a["source"].get("licence"), a["source"].get("url"))]
    if formes:
        L += ["", "%d modèles de la grande carte sont encore des formes provisoires ou des demandes sans modèle (`monde/catalogue/`) : rien à créditer." % len(formes)]
    L += ["", "## À vérifier avant toute diffusion", ""]
    L += ["- %s (`%s`) : %s" % (a["nom"], a["id"], a.get("note", "")) for a in a_verifier]
    L += ["", "## Outils, lots et références (hors fiches)", ""] + hors["lignes"]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------ contrôle
def verifier():
    err = []
    fiches = existantes()
    try:
        import jsonschema
        v = jsonschema.Draft7Validator(json.loads(SCHEMA.read_text(encoding="utf-8")))
        for f, a in fiches.items():
            err += ["%s : %s" % (f.relative_to(RACINE).as_posix(), e.message[:160]) for e in v.iter_errors(a)]
    except ImportError:
        err.append("jsonschema absent : schéma non contrôlé")
    noms, ids = {}, {a["id"] for a in fiches.values()}
    for f, a in fiches.items():
        for n in catalogue.noms(a):
            if n in noms:
                err.append("nom « %s » en double : %s et %s" % (n, noms[n], a["id"]))
            noms[n] = a["id"]
        err += ["%s : derive_de inconnu, %s" % (a["id"], d) for d in a["source"].get("derive_de", []) if d not in ids]
    # chaque fichier d'assets/ est sous le dossier d'une fiche
    dossiers = [a["source"]["dossier"] + "/" for a in fiches.values() if a["source"].get("dossier")]
    hors = ("assets/generateur_sons/", "assets/generateur_voix/", "assets/references/", "assets/modeles.blend", "assets/passants_v2.blend", "assets/CREDITS.md",
            "assets/people/jpg/")
    reste = [p.relative_to(RACINE).as_posix() for p in (RACINE / "assets").rglob("*") if p.is_file()]
    reste = [p for p in reste if not p.startswith(hors) and not any(p.startswith(d) for d in dossiers)]
    err += ["sans fiche : %s" % p for p in reste]
    print("assets/ : %d fichiers hors fiches (caches, générateurs et photos de référence exclus)" % len(reste))
    # crédits
    if CREDITS_SOURCE.is_file():
        md = CREDITS.read_text(encoding="utf-8") if CREDITS.is_file() else ""
        lignes = [l for l in Credits().lignes if l.strip() and not l.startswith(("#", "|---", "| Ressource"))]
        urls_fiches = {a["source"].get("url") for a in fiches.values()}
        urls = list(dict.fromkeys(u.rstrip(".,;:") for l in lignes for u in re.findall(r"https?://[^\s)\]|]+", l)))
        par_fiche = [u for u in urls if u in urls_fiches]
        for genre, motif in (("adresse", r"https?://[^\s)\]|]+"), ("nom entre accents graves", r"`[^`]+`"), ("titre", r"« [^»]+ »"),
                             ("licence", r"CC0|CC BY(?: \d\.\d)?|MIT|Apache[ -]2\.0|domaine public|[Ll]icence [Ss]tandard|LLVM|OFL")):
            voulus = list(dict.fromkeys(x.rstrip(".,;:") for l in lignes for x in re.findall(motif, l)))
            manque = [x for x in voulus if x not in md]
            print("crédits, %s : %d dans CREDITS.md, %d absents de monde/CREDITS.md" % (genre, len(voulus), len(manque)))
            err += ["crédits : %s absent, %s" % (genre, x) for x in manque]
        print("crédits : %d adresses sur %d portées par le champ url d'une fiche ; les autres sont des outils, références ou pages d'auteur" % (len(par_fiche), len(urls)))
        sources = [l for l in lignes if "sketchfab.com/3d-models" in l or "opengameart.org" in l]
        sans = [l[:90] for l in sources if not any(u.rstrip(".,;:") in urls_fiches for u in re.findall(r"https?://[^\s)\]|]+", l))]
        print("crédits : %d lignes Sketchfab / OpenGameArt, %d sans fiche" % (len(sources), len(sans)))
        err += ["crédits : source sans fiche, " + l for l in sans]
        perdues = [l for l in lignes if l not in md]
        print("crédits : %d lignes non vides, %d non reprises mot pour mot (leur contenu est dans les champs des fiches)" % (len(lignes), len(perdues)))
    compte = {}
    for a in fiches.values():
        compte[a["famille"]] = compte.get(a["famille"], 0) + 1
    for e in err:
        print("  ERREUR", e)
    print("%d fiches (%s) : %s" % (len(fiches), ", ".join("%s %d" % k for k in sorted(compte.items())), "%d erreurs" % len(err) if err else "tout est bon"))
    return 1 if err else 0


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if args == ["--mesurer"]:
        return mesurer()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if args == ["--verifier"]:
        sys.exit(verifier())
    if args not in ([], ["--blanc"]):
        sys.exit(__doc__)
    blanc = bool(args)
    b = engendrer(blanc)
    hors = hors_catalogue(blanc)
    if not blanc:
        CREDITS.write_text(credits_md(list(existantes().values()), hors), encoding="utf-8", newline="\n")
    print("%s%d créées, %d récrites, %d inchangées, %d gardées (corrigées à la main), %d déjà couvertes par une fiche à la main, %d gardées (fichier absent), %d orphelines"
          % ("À blanc : " if blanc else "", len(b["creees"]), len(b["recrites"]), b["inchangees"], len(b["gardees_main"]), len(b["couvertes"]),
             len(b["gardees_absent"]), len(b["orphelines"])))
    for f in b["gardees_main"]:
        print("  à la main :", f.relative_to(RACINE).as_posix())
    for i, f in b["couvertes"]:
        print("  couverte  : %s par %s" % (i, f.relative_to(RACINE).as_posix()))
    for f in b["orphelines"]:
        print("  orpheline :", f.relative_to(RACINE).as_posix())


if __name__ == "__main__":
    main()
