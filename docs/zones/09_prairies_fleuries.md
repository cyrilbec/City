# 9. Prairies fleuries

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Prairies fleuries](cartes/09_prairies_fleuries.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m.

## Fiche

| | |
|---|---|
| Rectangle | blocs M17 à Q20, soit 2,5 x 2 km ; x de -2500 à 0, y de -2500 à -500 (mètres de la carte) |
| Surface | 5,0 km², dont 5,0 de terre |
| Altitude | de 16 à 97 m |
| Milieux naturels (sur terre) | prairies 76 %, campagne 15 %, sec 6 %, lac 3 % |
| Chemins | sentier 11,4 km, chemin de terre 6,2 km, route 3,8 km, voie ferrée 3,2 km, rue de village 1,8 km |
| Habitat | 1 bourg, 1 hameau, 9 fermes |
| Points d'intérêt | 33 |
| Contenu dans Unreal | relief et formes provisoires |
| Migration | à faire |
| Fiche | `monde/zones/09_prairies_fleuries/zone.json` |

## Voisines

| Zone | Limite commune | Fondu (m) | Ce qui change |
|---|---|---|---|
| [Route du fleuve](12_route_du_fleuve.md) | 2,5 km | 700 | haies puis champs d'arpents ; ciel plus lourd, orages d'été (le printemps ne doit pas toucher d'automne) |
| [Terres rouges](06_terres_rouges.md) | 2,0 km | 800 | herbe jaune et sauge puis herbe verte et fleurs |
| [Bayou](10_bayou.md) | 2,0 km |  |  |
| [Gorges](05_gorges.md) | 1,5 km |  |  |
| [Grand lac](07_grand_lac.md) | 1,0 km | 600 | rives boisées puis herbages ; brume d'aube |

Transitions prévues avec des zones qui ne touchent pas ce rectangle : Delta (700 m), herbages qui deviennent roseaux dorés ; air salé.

## Ambiance

- **Saison** : printemps
- **Plus beau moment** : le printemps, sous de grands nuages
- **Haut lieu** : Le chêne aux papillons monarques
- **Flore** : lupins bleus, coréopsis, rudbeckies, grandes herbes
- **Faune** : bisons, chevaux libres, chiens de prairie, alouettes, cheval en liberté, sturnelle, monarque, cerf de Virginie, faucon crécerelle, lapin à queue blanche, lièvre à queue noire, gaufre (rat à poches), campagnol, coyote, renard roux, blaireau d'Amérique, mouffette rayée, tétras des prairies, colin de Virginie, tourterelle triste, tyran à longue queue, merle-bleu de l'Est, pie-grièche, hirondelles, busard, buse à queue rousse, maubèche des champs, bécassine et bécasse, corneille d'Amérique, carouge à épaulettes et quiscale, effraie, tortue-boîte, couleuvres (rayée, verte, roi), crotale des prairies, grenouilles vertes et léopard, rainettes, crapauds, perchaude et crapets, abeilles et bourdons, papillons de jour, coccinelles et scarabées, sauterelles, criquets et grillons, lucioles, bovins du ranch, chevaux de selle et de trait, mules, chiens de berger et de ferme, poules et coq, dindes de ferme, oies, cochons, moutons, chats
- **État de la fiche** : ébauche

### Sol

- **relief** : ondulations de 1 à 8 m sur 100 m, pas de rochers
- **mouillure** : rosée lourde le matin, flaques dans les ornières après pluie
- **transitions** : vers les terres rouges : herbe jaune et sauge ; vers le delta : roseaux dorés ; vers la route du fleuve : haies puis champs

*matières*

| Matière | Part (%) | Couleur | Texture | Où |
|---|---|---|---|---|
| herbe haute verte | 55 | #84A43A | montagne:aerial_grass_rock (vert tendre) | partout |
| coulées de fleurs | 20 | #8A7AC0 | M:sol de fleurs basses | grandes taches de 50 à 300 m, une couleur dominante chacune |
| terre brune des pistes | 8 | #A8845A | montagne:rocky_trail_02 | chemins, abords du ranch et du bourg |
| terre nue des villes de chiens de prairie | 5 | #B8966A | bayou:park_dirt | buttes rondes de 1 à 2 m |
| herbe rase pâturée | 12 | #9AAC4A | montagne:aerial_grass_rock | près du ranch et des troupeaux |

### Arbres

| Espèce | Nom latin | Hauteur (m) | Tronc (cm) | Envergure (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|---|
| chêne de prairie isolé | Quercus macrocarpa | 10 à 18 | 50 à 140 | 12 à 24 | 0,3 à 3 | #6A9438, #86AC44 | montagne:mt_feuillu_c (élargi, vert tendre) | isolés ou par bouquets de 3 à 5 |
| chêne aux monarques | Quercus | 18 à 22 | 200 à 250 | 30 à 36 |  | #B0BE42, #E8862A | carte:chene_monarques ; M:grand chêne détaillé couvert de papillons | haut lieu |
| peuplier deltoïde le long des ruisseaux | Populus deltoides | 12 à 25 | 40 à 120 |  | 5 à 40 | #8CAA48 | M:peuplier | fonds de vallon |
| aubépine et pommier sauvage en fleurs | Crataegus, Malus | 3 à 7 |  |  | 1 à 10 | #F6F2EE, #E8A8C0 | M:arbre en fleurs blanches et roses | haies et clôtures |

### Arbustes

| Espèce | Nom latin | Hauteur (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|
| rosier sauvage | Rosa carolina | 0,4 à 1,2 | 20 à 200 | #E86092, #4A7A34 | carte:rose ; M:églantier | talus |
| sumac et prunier sauvage | Rhus, Prunus angustifolia | 1 à 3 | 10 à 100 | #5A8A3A, #FAF6EE | bayou:shrub_02 ; M:prunier en fleurs | haies |

### Herbes et fleurs

| Espèce | Nom latin | Hauteur (m) | Touffes (m)2 | Couvert (%) | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| grandes herbes | Andropogon gerardii, Sorghastrum | 0,3 à 1 | 10 | 80 | #96B046, #B2B648 | montagne:mt_herbe_pre ; M:herbe haute qui ondule | partout ; plus courte au printemps |
| lupin bleu | Lupinus texensis | 0,2 à 0,5 | 5 | 30 | #5C64CE, #F2F2F8 | carte:lupin ; M:lupin détaillé | coulées |
| coréopsis | Coreopsis | 0,3 à 0,7 | 5 | 30 | #FAC828 | carte:coreopsis ; M:coréopsis détaillé | coulées |
| rudbeckie et gaillarde | Rudbeckia, Gaillardia | 0,3 à 0,8 | 4 | 25 | #E87E22, #8A2A20 | carte:rudbeckie ; M:détaillée | coulées |
| marguerite et onagre rose | Erigeron, Oenothera | 0,2 à 0,6 | 4 | 20 | #F0F0E4, #D66294 | carte:marguerite ; montagne:mt_fleurs | coulées |
| asclépiade | Asclepias | 0,4 à 1 | 0,3 | 3 | #D88A9A, #E87A20 | M:asclépiade (plante des monarques) | autour du chêne |

### Litière et bois mort

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| herbe sèche de l'an passé couchée | 0,3 à 1 | 500 à 2000 | #B8A46A | montagne:mt_herbe_seche (aplatie) | sous l'herbe neuve |
| piquets et clôtures de bois | 1 à 1,4 |  | #8A7658 | procédural (bois gris) | le long des pistes, autour du ranch |
| branche morte sous les chênes | 1 à 5 | 1 à 6 | #7A6A52 | montagne:mt_branches | pied des arbres |
| bouses et crottes | 0,1 à 0,4 | 20 à 100 | #5A4A32 | M:bouse | pâtures |

### Rochers

aucun : prairie profonde sans affleurement ; quelques blocs de moins de 1 m, au plus 0,5 à l'hectare (montagne:mt_caillou_b)

### Eau

| Type | Couleur | Voit jusqu a (m) | Profondeur (m) | Mouvement | Rives |
|---|---|---|---|---|---|
| ruisseaux de prairie | #4A6A50 | 0,6 | 0,2 à 0,8 | 0,2 à 0,6 m/s, méandres | herbe qui trempe, peupliers |
| mares à bétail | #5A5A40 trouble | 0,3 | 0,3 à 1 | immobile | boue piétinée, éolienne |

### Vent

- **direction** : ouest
- **moyenne (m)s** : 2 à 6
- **rafales (m)s** : 10 à 16
- **selon l heure** : léger le matin, soutenu l'après-midi
- **effets** : grandes vagues dans l'herbe (longueur 8 à 20 m), pétales et pollen, éoliennes qui tournent

### Météo

- **température (°C)** : aube : 11 à 15 ; après-midi : 21 à 26
- **temps (%)** : dégagé : 35 ; nuageux : 40 ; couvert : 8 ; pluie : 7 ; orage : 5 ; brume : 5
- **brume** : brume d'aube dans les fonds, jusqu'à 8 h
- **pluie neige** : averses de printemps avec arc-en-ciel
- **particules** : pétales, pollen, monarques, graines de peuplier
- **lumière** : grands cumulus, ombres qui courent sur l'herbe

### Sons

| Son | Genre | Heures | Portée (m) | Cadence | Fichier |
|---|---|---|---|---|---|
| herbes et vent | fond | 0-24 |  | boucle | synthese:vent ; M:bruissement d'herbe haute |
| alouette des prés | ponctuel | 5-19 | 150 | toutes les 5 à 20 s | M:sturnelle |
| abeilles et insectes sur les fleurs | localisé | 9-19 | 8 | boucle | M:butineurs |
| grillons | fond | 19-5 |  | boucle | synthese:fond_insectes_nuit |
| bisons : souffles et grognements | localisé | 6-21 | 150 | toutes les 10 à 40 s | M:bison |
| sifflets des chiens de prairie | ponctuel | 8-18 | 100 | à l'approche | M:chien de prairie |
| cloche et sifflet du train au bourg | ponctuel | 7, 12, 18, 22 | 3000 | 4 passages par jour | M:sifflet de locomotive à vapeur |
| éolienne | localisé | 0-24 | 60 | boucle | M:éolienne de ranch |

### Comportement des bêtes

| Espèce | Nom latin | Classe | Domestique | Effectif | Groupe | Heures | Saison | Habitat | Comportement | Reaction joueur | Sons | Chasse | Dangerosite | Modèle | Liberte de jeu | Espece locale | A verifier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| bison | Bison bison | mammifère | non | 1 troupeau de 15 à 40 | troupeau, veaux roux au printemps | 6-20 | printemps : veaux roux, mue en lambeaux | plaine au sud du chêne | broutent en avançant, se roulent | distance (m) : 60 ; type : menace ; action : les mâles font face et soufflent à 30 m ; le troupeau s'écarte sans charger ; si provoque : blessé, acculé ou serré de trop près : attaque | souffles, grognements | viande, peau, cornes | forte | carte:bisons (silhouettes) ; M:bison animé | plus aucun bison libre dans la région en 1926 (quelques réserves seulement) | bœufs de ranch ; comme grande bête sauvage, le cerf de Virginie |  |
| cheval en liberté | Equus caballus | mammifère | oui | 6 à 12 | petit groupe | 6-20 | printemps : présent | près du ranch | broutent, poulains qui jouent | distance (m) : 25 ; type : approche ; action : curieux à 10 m puis s'éloignent au trot | hennissements, sabots | bête d'un habitant (vol de cheval) | faible | models:cheval_ogarigged |  |  |  |
| chien de prairie | Cynomys ludovicianus | mammifère | non | 1 ou 2 bourgs de 50 à 150 | colonie | 8-18 | printemps : présent | terre rase | debout sur les buttes, jappent | distance (m) : 25 ; type : fuit ; action : alerte puis plongent | jappements d'alarme | viande (rare) | nulle | M:chien de prairie | bête des Grandes Plaines, absente de Louisiane | gaufre (rat à poches) et lapin à queue blanche |  |
| sturnelle | Sturnella magna, S. neglecta | oiseau | non | 20 à 60 par km2 | seules | 5-19 | printemps : présent | herbe et piquets | chantent perchées | distance (m) : 10 ; type : fuit ; action : vol bas | flûte mélodieuse | rien (protégé depuis 1918) | nulle | M:petit oiseau animé |  |  |  |
| alouette hausse-col | Eremophila alpestris | oiseau | non | 10 à 30 par km2 | petites bandes | 6-19 | printemps : présent | herbe rase | court dans l'herbe rase | distance (m) : 10 ; type : fuit ; action : vol bas | tintements | rien | nulle | M:passereau |  |  |  |
| monarque | Danaus plexippus | insecte | non | milliers au haut lieu, 2 à 10 ailleurs en vue | essaims | 9-18 | printemps : de passage vers le nord | chêne et asclépiades | tourbillonnent, couvrent l'écorce | distance (m) : 3 ; type : fuit ; action : s'envolent en nuage | froissement de milliers d'ailes | rien | nulle | carte:papillons ; bayou:papillon (orange) | les grands rassemblements sur un arbre sont ceux de l'hiver au Mexique et en Californie ; au printemps les monarques passent dispersés | passage de monarques isolés, porte-queues et abeilles sur les asclépiades |  |
| cerf de Virginie | Odocoileus virginianus | mammifère | non | 3 à 8 par km2 | 1 à 5 | aube et soir | printemps : biches pleines, mâles sans bois | haies | broutent | distance (m) : 30 ; type : fuit ; action : bonds | souffle d'alarme | viande, peau, bois | faible | bayou:cerf |  |  |  |
| faucon crécerelle | Falco sparverius | oiseau | non | 2 à 5 en vue | seul | 8-18 | printemps : présent | piquets | vol sur place | distance (m) : 12 ; type : fuit ; action : change de piquet | kli-kli-kli | rien | nulle | bayou:buse (réduite) |  |  |  |
| lapin à queue blanche | Sylvilagus floridanus | mammifère | non | 20 à 50 par km2 | seul | aube et soir | printemps : présent | haies | broute en lisière | distance (m) : 8 ; type : fuit ; action : zigzags, touffe blanche | cri si pris | viande, peau | nulle | bayou:lapin |  |  |  |
| lièvre à queue noire | Lepus californicus | mammifère | non | rare | seul | soir et matin | printemps : présent | herbe rase | assis, immenses oreilles dressées | distance (m) : 10 ; type : fuit ; action : grands bonds en zigzag | cri si pris | viande | nulle | bayou:lapin (lièvre : grandes pattes et oreilles) |  |  | plutôt à l'ouest ; transition avec les terres rouges |
| gaufre (rat à poches) | Geomys breviceps | mammifère | non | buttes partout | seul, buttes en chapelet | 0-24 | printemps : présent | prairie | pousse la terre hors de son trou | distance (m) : 3 ; type : fuit ; action : rebouche le trou | grattements | rien (prime de fermier) | nulle | M:petit rongeur |  |  |  |
| campagnol | Microtus ochrogaster | mammifère | non | 50 à 200 par ha | colonies | 0-24 | printemps : présent | herbe | court dans des coulées sous l'herbe | distance (m) : 2 ; type : fuit ; action : disparaît dans l'herbe | couinements | rien | nulle | M:petit rongeur |  |  |  |
| coyote | Canis latrans | mammifère | non | 0,3 par km2 | seul ou couple | aube, soir, nuit | printemps : présent | ravines | trotte, mulote | distance (m) : 35 ; type : fuit ; action : s'arrête, regarde, s'éclipse | jappements et hurlements | fourrure | faible | bayou:coyote |  |  | hors de Louisiane ; admis dans l'arrière-pays de fiction |
| renard roux | Vulpes vulpes | mammifère | non | 0,3 par km2 | seul | aube et soir | printemps : présent | haies | trotte, saute le museau sur les campagnols | distance (m) : 30 ; type : fuit ; action : s'arrête, fixe, file | glapissement | fourrure | nulle | bayou:renard (robe rousse) |  |  |  |
| blaireau d'Amérique | Taxidea taxus | mammifère | non | 0,2 par km2 | seul | soir et nuit, parfois le jour | printemps : présent | terriers | creuse, jette la terre derrière lui | distance (m) : 12 ; type : menace ; action : souffle, recule au terrier ; si provoque : blessé ou acculé : fait face et peut frapper | grondement, sifflement | fourrure (blaireaux à barbe) | moyenne | M:blaireau |  |  |  |
| mouffette rayée | Mephitis mephitis | mammifère | non | 2 à 5 par km2 | seule | crépuscule et nuit | printemps : présent | ranch | marche sans hâte, queue en panache | distance (m) : 6 ; type : menace ; action : tape des pattes, lève la queue, asperge | tapements de pattes | fourrure (bas prix) | faible | bayou:mouffette |  |  |  |
| tétras des prairies | Tympanuchus cupido | oiseau | non | 1 arène de 10 à 25 mâles | arène de 8 à 30 mâles au printemps | aube | printemps : présent | butte rase | les mâles dansent et gonflent leurs sacs orange | distance (m) : 25 ; type : fuit ; action : vol ras et long | roucoulement grave qui porte à 1 km | viande | nulle | M:gallinacé sauvage |  |  | presque disparu de la prairie cadienne vers 1919 : garder une seule arène, merveille rare |
| colin de Virginie | Colinus virginianus | oiseau | non | 3 compagnies par km2 | compagnie de 8 à 20 | 6-19 | printemps : présent | haies | court en file, se rassemble en appelant | distance (m) : 7 ; type : fuit ; action : envol en éventail | bob-white sifflé | viande | nulle | M:gallinacé sauvage |  |  |  |
| tourterelle triste | Zenaida macroura | oiseau | non | 50 à 100 par km2 | couples et bandes | 6-19 | printemps : présent | pistes | picorent au sol, sifflement des ailes | distance (m) : 6 ; type : fuit ; action : envol sifflant | hou-ou plaintif | viande | nulle | M:moineau et tourterelle |  |  |  |
| tyran à longue queue | Tyrannus forficatus | oiseau | non | 2 à 6 par km2 | couples | 6-19 | printemps : présent | clôtures | acrobaties, longue queue en ciseaux | distance (m) : 12 ; type : fuit ; action : poursuit les rapaces | pik sec | rien | nulle | M:passereau (longue queue) |  |  |  |
| merle-bleu de l'Est | Sialia sialis | oiseau | non | 2 à 5 par km2 | couples et familles | 6-19 | printemps : présent | piquets | guette du piquet, pique au sol | distance (m) : 10 ; type : fuit ; action : piquet suivant | gazouillis doux | rien | nulle | M:passereau |  |  |  |
| pie-grièche | Lanius ludovicianus | oiseau | non | 1 à 2 par km2 | seule | 7-18 | printemps : présent | barbelés | empale des sauterelles sur les barbelés | distance (m) : 12 ; type : fuit ; action : vol ras | cris râpeux | rien | nulle | M:passereau |  |  |  |
| hirondelles | Hirundo, Petrochelidon, Tachycineta | oiseau | non | 20 à 60 | vols de 10 à 100 | 6-19 | printemps : présent | granges | rasent l'eau et l'herbe, nids de boue | distance (m) : 3 ; type : ignore ; action : passent à frôler | gazouillis | rien | nulle | bayou:hirondelle |  |  |  |
| busard | Circus hudsonius | oiseau | non | 2 à 4 en vue | seul | 7-18 | printemps : présent | herbe | vole bas en se balançant, croupion blanc | distance (m) : 25 ; type : fuit ; action : dérive plus loin | presque muet | rien | nulle | bayou:buse (mince) |  |  |  |
| buse à queue rousse | Buteo jamaicensis | oiseau | non | 2 à 3 en vue | seule | 9-17 | printemps : présent | poteaux | plane, guette d'un poteau | distance (m) : 20 ; type : fuit ; action : plane plus loin | cri descendant | plumes | nulle | bayou:buse |  |  |  |
| maubèche des champs | Bartramia longicauda | oiseau | non | quelques couples | couples | 6-19 | printemps : présent | prairie | debout sur les piquets, ailes relevées en se posant | distance (m) : 20 ; type : fuit ; action : vol raide | long sifflet montant | rien (protégé) | nulle | M:limicole (grand) |  |  |  |
| bécassine et bécasse | Gallinago delicata, Scolopax minor | oiseau | non | rare | seules | aube et soir | printemps : présent | fonds mouillés | immobiles dans l'herbe mouillée ; parade sifflante au printemps | distance (m) : 5 ; type : fuit ; action : zigzag explosif | chevrotement d'ailes, pînt nasal | viande | nulle | M:limicole |  |  |  |
| corneille d'Amérique | Corvus brachyrhynchos | oiseau | non | 20 à 60 | bandes de 5 à 50 | 6-19 | printemps : présent | labours | glane dans les champs, houspille les rapaces | distance (m) : 30 ; type : fuit ; action : envol bruyant | croâ répétés | rien (nuisible) | nulle | M:corbeau et corneille |  |  |  |
| carouge à épaulettes et quiscale | Agelaius phoeniceus, Quiscalus | oiseau | non | 100 et plus | nuées | 6-19 | printemps : présent | fossés | chantent sur les massettes, nuées au soir | distance (m) : 10 ; type : fuit ; action : nuée qui se lève et se repose | conk-la-rî, grincements | rien (ennemi du riz) | nulle | bayou:carouge |  |  |  |
| effraie | Tyto alba | oiseau | non | 1 à 2 couples | couple | nuit | printemps : présent | grange | chasse le long des granges | distance (m) : 15 ; type : fuit ; action : fuit en chuintant | chuintement brusque | rien | nulle | bayou:chouette (blanche) |  |  |  |
| tortue-boîte | Terrapene | reptile | non | rare | seule | 7-11 et après la pluie | printemps : présent | pistes | traverse les chemins | distance (m) : 2 ; type : ignore ; action : se referme | froissement | rien | nulle | M:tortue terrestre |  |  |  |
| couleuvres (rayée, verte, roi) | Thamnophis, Opheodrys, Lampropeltis | reptile | non | 1 à 3 par ha | seules | 8-18 | printemps : présent | herbe | traversent les chemins | distance (m) : 3 ; type : fuit ; action : filent dans l'herbe | froissement | rien | nulle | bayou:couleuvre |  |  |  |
| crotale des prairies | Crotalus viridis | reptile | non | rare | seul | 8-19 | printemps : présent | terriers | lové dans l'herbe ou un terrier | distance (m) : 4 ; type : menace ; action : sonne, se dresse ; si provoque : blessé, acculé ou serré de trop près : attaque | crécelle | peau, sonnette | forte | M:serpent venimeux (dériver de bayou:serpent) |  |  | hors de Louisiane ; arrière-pays de fiction |
| grenouilles vertes et léopard | Lithobates clamitans, L. sphenocephalus | amphibien | non | chœurs | chœurs | soir et nuit | printemps : présent | mares à bétail | au bord de l'eau | distance (m) : 2 ; type : fuit ; action : plouf | claquements de banjo | cuisses | nulle | bayou:ouaouaron (petit) |  |  |  |
| rainettes | Hyla, Pseudacris | amphibien | non | chœurs | chœurs | soir et nuit | printemps : chœurs au plus fort | mares | collées aux feuilles, chantent après la pluie | distance (m) : 2 ; type : ignore ; action : se taisent dans un rayon de 5 m | chœur strident | rien (appâts) | nulle | bayou:rainette |  |  |  |
| crapauds | Anaxyrus | amphibien | non | quelques-uns | seuls, chœurs au printemps | soir et nuit | printemps : présent | ranch | sous les lampes, gobent les insectes | distance (m) : 1 ; type : ignore ; action : se gonfle, urine si saisi | trille continu | rien | nulle | bayou:crapaud |  |  |  |
| perchaude et crapets | Perca, Lepomis, Pomoxis | poisson | non | bancs | bancs | 6-20 | printemps : présent | mares | autour des pontons et des troncs | distance (m) : 2 ; type : fuit ; action : s'écartent | petits sauts | pêche : friture | nulle | bayou:crapet |  |  |  |
| abeilles et bourdons | Apis, Bombus | insecte | non | milliers | essaims et ruches | 9-18 | printemps : présent | fleurs ; ruches du ranch | butinent, ruches des fermes | distance (m) : 1 ; type : ignore ; action : piquent si on renverse la ruche | bourdonnement | miel, cire | faible | bayou:abeille |  |  |  |
| papillons de jour | Papilio, Colias, Vanessa | insecte | non | dizaines en vue | seuls ou nuages aux flaques | 9-18 | printemps : présent | fleurs | volettent sur les fleurs | distance (m) : 2 ; type : fuit ; action : s'écartent | muets | rien | nulle | bayou:papillon_tigre |  |  |  |
| coccinelles et scarabées | Coccinellidae, Dynastes, Dendroctonus | insecte | non | nombreux | nombreux | 6-19 | printemps : présent | tiges | sur les tiges et sous l'écorce | distance (m) : 0 ; type : ignore ; action : aucune | petits grignotements | rien | nulle | bayou:coccinelle, dynaste |  |  |  |
| sauterelles, criquets et grillons | Acrididae, Gryllidae | insecte | non | innombrables | innombrables | 0-24 | printemps : présent | herbe | jaillissent devant les pas | distance (m) : 1 ; type : fuit ; action : sautent | stridulations | appât de pêche | nulle | bayou:criquet, sauterelle |  |  |  |
| lucioles | Photinus, Photuris | insecte | non | centaines | essaims | 20-23 | printemps : présent | fonds le soir | clignotent au-dessus des fossés | distance (m) : 1 ; type : fuit ; action : s'écartent | muettes | rien | nulle | bayou:lucioles |  |  |  |
| bovins du ranch | Bos taurus | mammifère | oui | 40 à 100 | troupeaux de 30 à 200 | 6-20 | printemps : présent | pâtures du ranch | paissent loin du ranch, marqués au fer | distance (m) : 15 ; type : menace ; action : le taureau fait face | meuglements | bête d'un habitant (vol de bétail) | moyenne | M:vache (longues cornes) |  |  |  |
| chevaux de selle et de trait | Equus caballus | mammifère | oui | 8 à 15 | seuls ou attelés | 6-21 | printemps : présent | corral | au pré, à la barre, au travail | distance (m) : 3 ; type : ignore ; action : tournent les oreilles, s'ébrouent | hennissements, sabots | bête d'un habitant (vol de cheval) | faible | models:cheval_ogarigged |  |  |  |
| mules | Equus asinus x caballus | mammifère | oui | 4 à 8 | seules ou par paires | 6-23 | printemps : présent | bourg de la gare | tirent charrettes et charrues, attendent tête basse | distance (m) : 3 ; type : ignore ; action : s'ébrouent, tournent la tête | grelots, sabots, braiment | bête d'un habitant | faible | ville:mule |  |  |  |
| chiens de berger et de ferme | Canis familiaris | mammifère | oui | 3 à 5 | 1 à 4 | 0-24 | printemps : présent | ranch | rassemblent le troupeau, gardent la cour | distance (m) : 10 ; type : menace ; action : gardent leur troupeau, grondent | aboiements | rien (animal de compagnie) | faible | bayou:chien |  |  |  |
| poules et coq | Gallus gallus | oiseau | oui | 30 à 60 | basse-cour | 6-19, rentrées la nuit | printemps : présent | ranch et bourg | grattent, picorent ; le coq chante à l'aube | distance (m) : 2 ; type : fuit ; action : trottent en caquetant | caquets, cocorico | bête d'un habitant (vol) | nulle | M:poule et coq |  |  |  |
| dindes de ferme | Meleagris gallopavo domestique | oiseau | oui | 10 à 20 | troupes de 5 à 30 | 6-19 | printemps : présent | ferme | avancent en glougloutant | distance (m) : 4 ; type : menace ; action : le mâle fait la roue | glouglou | bête d'un habitant | nulle | bayou:dindon (teintes) |  |  |  |
| oies | Anser domesticus | oiseau | oui | 5 à 10 | 3 à 10 | 6-19 | printemps : présent | ferme | gardent la cour | distance (m) : 6 ; type : attaque ; action : chargent le cou tendu | cacardements, sifflement | bête d'un habitant | faible | M:oie |  |  |  |
| cochons | Sus domesticus | mammifère | oui | 8 à 20 | 2 à 20 | 0-24 | printemps : présent | ferme | se vautrent ; en liberté au bois avec l'oreille marquée | distance (m) : 4 ; type : ignore ; action : grognent, se poussent | grognements, cris | bête d'un habitant (marque à l'oreille) | faible | M:cochon (dériver de bayou:sanglier) |  |  |  |
| moutons | Ovis aries | mammifère | oui | 20 à 60 | troupeau de 30 à 300 | 6-20 | printemps : présent | ferme | paissent serrés, chien et berger | distance (m) : 8 ; type : fuit ; action : le troupeau s'écarte | bêlements, sonnailles | bête d'un habitant | nulle | M:mouton |  |  |  |
| chats | Felis catus | mammifère | oui | 5 à 10 | seuls | 0-24 | printemps : présent | granges et gare | dorment, se toilettent, chassent les rats | distance (m) : 3 ; type : fuit ; action : s'éloignent ou se laissent caresser | miaulements, ronronnement | rien (animal de compagnie) | nulle | animaux:chat |  |  |  |

### Chemins

- **chemin de terre** : matière : terre claire, deux ornières profondes et bande d'herbe ; couleur : #BEA06C ; largeur (m) : 2,8 ; bords : herbes hautes et fleurs qui se referment
- **sentier** : matière : herbe couchée puis terre nue ; couleur : #BEA06C ; largeur (m) : 0,7 ; bords : herbes de 0,5 à 1,5 m
- **sente** : matière : traînée d'herbe couchée, comme un passage de bête ; couleur : #AE9A68 ; largeur (m) : 0,35 ; bords : herbes hautes
- **ouvrages** : barrières de ranch à ouvrir, gués empierrés, petits ponts de planches
- **reperes** : clôtures de piquets et fil lisse, boîte aux lettres au carrefour, arbre isolé servant de repère

## Villages et fermes

| N° | Nom | Rang | Bloc | X, y | Maisons | Type | Activité |
|---|---|---|---|---|---|---|---|
| V1 | Hatcher's Switch | bourg | P19 | -750, -1850 | 44 | bourg de la prairie né du chemin de fer | embarquement du bétail et usinage du riz |
| V2 | Two-Step Crossing | hameau | O20 | -1318, -2394 | 11 | village cadien à galeries et grenier à escalier extérieur | riz, chevaux, bal du samedi |
| V3 | Four Winds Farm | ferme | O18 | -1156, -1102 | 1 |  |  |
| V4 | Goldrice Farm | ferme | N17 | -1724, -758 | 1 |  |  |
| V5 | Lazy Spur Ranch | ferme | M18 | -2450, -1500 | 3 |  |  |
| V6 | Lone Willow Farm | ferme | P18 | -573, -1075 | 1 |  |  |
| V7 | Meadowlark Farm | ferme | M20 | -2170, -2289 | 1 |  |  |
| V8 | Rooster Well Farm | ferme | P20 | -575, -2350 | 1 |  |  |
| V9 | Round Pond Farm | ferme | N19 | -1645, -1513 | 1 |  |  |
| V10 | The Paint Mare Place | ferme | N19 | -1786, -1986 | 1 |  |  |
| V11 | Windpump Place | ferme | P17 | -819, -554 | 1 |  |  |

<details><summary>V1 Hatcher's Switch</summary>

- **id** : gare
- **emprise** : 300
- **maisons** : 44
- **forme** : gare
- **type** : bourg de la prairie né du chemin de fer
- **style** : une grande rue face à la voie, façades à fronton plat et auvents continus, trottoirs de planches
- **matériaux** : planches peintes, brique pour la banque, tôle
- **couleurs** : #D9B44A, #8E3B2C, #EDE6D2
- **repère** : nom : le château d'eau sur pilotis et la tour du magasin à riz ; hauteur (m) : 22
- **activité** : embarquement du bétail et usinage du riz
- **publics** : gare, château d'eau, magasin général, armurier, banque, église, école, forge, halle du marché, bureau de poste, relais et écurie de louage, parcs à bétail, cimetière, puits
- **métiers** : cheminots, marchands, éleveurs, riziculteurs, forgeron, armurier, barbier, portefaix
- **champs** : riz, maïs, foin, potager
- **bêtes** : bœufs en parcs, mules, chevaux, porcs, poules
- **communauté** : familles blanches, noires et immigrées
- **habitudes** : cuisine : riz aux haricots rouges, saucisse fumée, café à la chicorée ; musique : fanfare du samedi devant la gare, piano mécanique à l'hôtel ; fete : la foire aux bêtes d'automne ; marche : samedi, devant le quai
- **odeurs** : charbon, bétail, balle de riz
- **sons** : cloche et sifflet du train, meuglements, télégraphe, marteau de forge
- **habitants** : Les portefaix, terrassiers et manœuvres du magasin à riz, noirs pour la plupart, louent de petites maisons au bout des rues de terre et achètent à crédit ; un barbier et un maçon noirs sont établis dans la grande rue, quelques familles possèdent leur lopin.
- **eau** : puits
- **poi** : gare

</details>

<details><summary>V2 Two-Step Crossing</summary>

- **id** : z09_carrefour_bal
- **emprise** : 170
- **maisons** : 11
- **forme** : carrefour
- **type** : village cadien à galeries et grenier à escalier extérieur
- **style** : maisons à toit débordant sur galerie, escalier extérieur vers la garçonnière, magasin et salle de bal au carrefour
- **matériaux** : cyprès non peint ou blanchi, bousillage, bardeaux
- **couleurs** : #E9E2CF, #4C6E8A, #8B6F4E
- **repère** : nom : les volets relevables et le toit haut de la salle de bal ; hauteur (m) : 11
- **activité** : riz, chevaux, bal du samedi
- **publics** : magasin général, salle de bal, forge, chapelle, puits
- **métiers** : forgeron, épicier, fermiers, musiciens du samedi
- **champs** : maïs, riz, foin, potager
- **bêtes** : chevaux, mules, vaches, poules
- **communauté** : cadiens et créoles noirs de langue française
- **habitudes** : cuisine : boudin, riz sale, boucherie partagée ; musique : accordéon, violon, triangle ; fete : le fais-do-do du samedi et la course du mardi gras à cheval ; marche : la boucherie du samedi matin
- **odeurs** : boudin, café, foin
- **sons** : accordéon, chevaux, enclume
- **habitants** : Les fermes voisines achètent à crédit jusqu'à la récolte.
- **eau** : puits
- **poi** : z09_carrefour_bal

</details>

<details><summary>V3 Four Winds Farm</summary>

- **id** : f09_08
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches à galerie, grange à fenil, éolienne
- **matériaux** : planches, tôle
- **couleurs** : #EDE6D2, #8E3B2C, #8C8C86
- **publics** : puits
- **métiers** : fermiers
- **champs** : potager, riz, maïs
- **bêtes** : canards, vaches, poules
- **habitants** : Famille venue du Nord, hypothèque à la banque du bourg.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V4 Goldrice Farm</summary>

- **id** : f09_03
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches à galerie, grange à fenil, éolienne
- **matériaux** : planches, tôle
- **couleurs** : #EDE6D2, #8E3B2C, #8C8C86
- **publics** : puits
- **métiers** : fermiers
- **champs** : foin, riz, potager
- **bêtes** : chevaux, vaches, canards
- **habitants** : Famille cadienne propriétaire.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V5 Lazy Spur Ranch</summary>

- **id** : ranch
- **emprise** : 160
- **maisons** : 3
- **forme** : cour
- **style** : maison basse à longue galerie, grange à fenil, corrals
- **matériaux** : planches, madriers, pierre
- **couleurs** : #8E4A32, #D8CBA8
- **publics** : puits, forge, corrals
- **métiers** : éleveurs, vachers
- **champs** : foin, pâturage, potager
- **bêtes** : bœufs, chevaux, poules
- **habitants** : Une famille propriétaire blanche ; vachers noirs et mexicains logés dans le bâtiment long, payés au mois.
- **statut** : propriétaire
- **eau** : puits
- **poi** : ranch

</details>

<details><summary>V6 Lone Willow Farm</summary>

- **id** : f09_11
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches à galerie, grange à fenil, éolienne
- **matériaux** : planches, tôle
- **couleurs** : #EDE6D2, #8E3B2C, #8C8C86
- **publics** : puits
- **métiers** : fermiers
- **champs** : maïs, potager, pâturage
- **bêtes** : poules, canards, vaches
- **habitants** : Famille noire de fermiers, loyer en sacs de riz.
- **statut** : fermier
- **eau** : puits

</details>

<details><summary>V7 Meadowlark Farm</summary>

- **id** : f09_06
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches à galerie, grange à fenil, éolienne
- **matériaux** : planches, tôle
- **couleurs** : #EDE6D2, #8E3B2C, #8C8C86
- **publics** : puits
- **métiers** : fermiers
- **champs** : maïs, riz, potager
- **bêtes** : vaches, canards, mules
- **habitants** : Famille noire de métayers. Métayer : la moitié de la récolte au propriétaire, les semences et le reste à crédit au magasin.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V8 Rooster Well Farm</summary>

- **id** : z00_ferme_coqs
- **emprise** : 80
- **maisons** : 1
- **forme** : cour
- **style** : maison basse, puits à toit
- **matériaux** : planches, tôle
- **couleurs** : #C9BEA8, #8C5A3C
- **publics** : puits
- **métiers** : fermiers
- **champs** : maïs, potager
- **bêtes** : poules, coqs, mule
- **habitants** : Une famille noire sur quelques arpents qu'elle a fini de payer.
- **statut** : propriétaire
- **eau** : puits
- **poi** : z00_ferme_coqs

</details>

<details><summary>V9 Round Pond Farm</summary>

- **id** : f09_05
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches à galerie, grange à fenil, éolienne
- **matériaux** : planches, tôle
- **couleurs** : #EDE6D2, #8E3B2C, #8C8C86
- **publics** : puits
- **métiers** : fermiers
- **champs** : maïs, foin, potager
- **bêtes** : mules, poules
- **habitants** : Famille noire de métayers. Métayer : la moitié de la récolte au propriétaire, les semences et le reste à crédit au magasin.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V10 The Paint Mare Place</summary>

- **id** : f09_13
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches à galerie, grange à fenil, éolienne
- **matériaux** : planches, tôle
- **couleurs** : #EDE6D2, #8E3B2C, #8C8C86
- **publics** : puits
- **métiers** : fermiers
- **champs** : riz, maïs, potager
- **bêtes** : canards, chevaux, poules
- **habitants** : Famille blanche pauvre de métayers.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V11 Windpump Place</summary>

- **id** : f09_02
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches à galerie, grange à fenil, éolienne
- **matériaux** : planches, tôle
- **couleurs** : #EDE6D2, #8E3B2C, #8C8C86
- **publics** : puits
- **métiers** : fermiers
- **champs** : pâturage, potager, riz
- **bêtes** : poules, canards, chevaux
- **habitants** : Famille cadienne propriétaire.
- **statut** : propriétaire
- **eau** : puits

</details>

## Haut lieu

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| H1 | Monarch Oak | M17 | -2150, -950 | 60 | Chêne colossal de 20 m et de 32 m d'envergure, tronc de plus de 2 m, branches basses touchant terre, écorce et feuillage entièrement couverts de papillons orange, asclépiades en couronne. Halte de la grande migration de printemps sur le seul arbre abri de la prairie. | De 9 h à 18 h, nuages orange qui tourbillonnent et bruissent, s'envolent à l'approche ; matin frais, grappes immobiles qui font ployer les rameaux ; parfois une famille silencieuse chapeau à la main. | précisé |

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | Canvas Bird Field | P18 | -825, -1351 | 65 | Pré fauché avec un biplan jaune à ailes entoilées, manche à air sur un mât, bidons d'essence, tente et pancarte peinte proposant des baptêmes de l'air. Un aviateur ambulant s'est posé là où la prairie est la plus plate. | De 10 h à 18 h, moteur qui tousse, décollage toutes les heures, familles endimanchées qui regardent en se protégeant les yeux ; la nuit, l'homme dort sous l'aile. | précisé |
| L2 | Hatcher's Switch | P19 | -750, -1850 | 300 | Bourg de gare d'une rue : bâtiment de bois jaune à auvent, quai, château d'eau sur pilotis, magasin à riz sur cales, banque de briques, hôtel à étage, épicerie, barbier et parcs à bétail. Né là où le train s'arrête pour faire de l'eau. Repère : le château d'eau sur pilotis et la tour du magasin à riz. Activité : embarquement du bétail et usinage du riz. Style : une grande rue face à la voie, façades à fronton plat et auvents continus, trottoirs de planches. | Trains à 7 h, 12 h, 18 h et 22 h avec cloche et vapeur, portefaix et curieux sur le quai ; le samedi, chariots et autos dans la rue ; la nuit, lampe du chef de gare et télégraphe qui cliquette. Cuisine : riz aux haricots rouges, saucisse fumée, café à la chicorée ; musique : fanfare du samedi devant la gare, piano mécanique à l'hôtel ; fête : la foire aux bêtes d'automne ; marché : samedi, devant le quai. | précisé |
| L3 | Lazy Spur Ranch | M18 | -2450, -1500 | 60 | Ranch de prairie : maison basse à longue galerie, grange à fenil, corrals de madriers, éolienne et réservoir, sellerie, forge, potager et barrière d'entrée portant la marque. Placé au croisement de la voie et du chemin pour embarquer le bétail. | De 5 h à 19 h, cavaliers qui partent et rentrent, forge, poules, chiens ; à midi, cloche du repas ; le soir, chaises sur la galerie et accordéon. | précisé |
| L4 | Two-Step Crossing | O20 | -1318, -2394 | 170 | Magasin général à galerie, salle de bal de planches à volets relevables, forge, chapelle à clocheton et barre d'attache. Le seul point de rencontre des fermes de la prairie. Repère : les volets relevables et le toit haut de la salle de bal. Activité : riz, chevaux, bal du samedi. Style : maisons à toit débordant sur galerie, escalier extérieur vers la garçonnière, magasin et salle de bal au carrefour. | En semaine, forgeron de 7 h à 17 h et clients au magasin ; le samedi dès 19 h, accordéon et violon, chevaux et autos serrés devant, enfants endormis sur des bancs. Cuisine : boudin, riz sale, boucherie partagée ; musique : accordéon, violon, triangle ; fête : le fais-do-do du samedi et la course du mardi gras à cheval ; marché : la boucherie du samedi matin. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Big White Tent | P18 | -985, -1063 | 30 | Chapiteau de toile à mâts, rangées de bancs sur sciure, estrade à piano droit, lampes à essence, chariots dételés alentour. Un prédicateur de passage s'installe quelques semaines après les semailles. | De 19 h à 22 h, chants et éventails de carton, lueur chaude visible de très loin ; de jour, un homme répare la toile. | précisé |
| 2 | Blue Bee Yard | P20 | -972, -2114 | 18 | Trente ruches à cadres peintes en bleu et blanc en rangs au milieu des rudbeckies, miellerie de planches, fûts. La floraison de la prairie donne un miel clair. | De 9 h à 17 h, nuée d'abeilles, apiculteur voilé avec son enfumoir ; soir, extracteur à manivelle qui ronronne. | précisé |
| 3 | Blue Swell | O19 | -1375, -1934 | 40 | Crête douce d'où l'on voit une nappe continue de lupins bleus piquée d'onagres roses, ondulant jusqu'à l'horizon, avec une seule barrière grise au milieu. Le point de vue du printemps. | Par vent, vagues de couleur et ombres de cumulus ; le dimanche, une famille en automobile s'arrête, une femme en robe claire se fait photographier. | précisé |
| 4 | Buffalo Wallows | M18 | -2258, -1134 | 25 | Cinq ou six cuvettes de terre nue de 4 m, touffes de laine brune accrochées à un piquet poli, bouses, sol martelé. Ils s'y roulent pour se défaire de leur toison d'hiver. | De 8 h à 18 h, des bisons se roulent dans des nuages de poussière ; veaux roux au printemps ; ils font face et soufflent si on approche. | précisé |
| 5 | Chuck Wagon | M20 | -2252, -2100 | 15 | Chariot à bâche avec coffre-cuisine rabattu, marmites sur trépied, couvertures roulées, chevaux entravés. Le camp suit le troupeau pendant le rassemblement. | À 5 h et à 19 h, le cuisinier frappe une casserole et six cavaliers mangent assis dans l'herbe ; en journée, cuisinier seul ; la nuit, feu visible de loin. | précisé |
| 6 | Crane Dance Floor | Q18 | -249, -1249 | 25 | Fond humide à herbe couchée en rond, grandes plumes grises, empreintes à trois doigts. Les grues de passage y paradent avant de repartir. | À l'aube, une dizaine de grues sautent et lancent des brins en l'air, trompettes audibles à 1 km ; ensuite elles s'éparpillent. | précisé |
| 7 | Fieldlark Picket | Q19 | -486, -1628 | 10 | Ligne de vieux piquets penchés au fil détendu, l'un plus haut que les autres, blanchi, à la lisière d'une nappe de lupins bleus. Perchoir de chant au milieu de rien. | De 5 h à 10 h, sturnelles à gorge jaune se répondant ; à midi, un faucon crécerelle en sur-place. | précisé |
| 8 | Hawk Poles | P17 | -818, -782 | 15 | Alignement de poteaux à isolateurs de verre vert le long de la voie, un isolateur brisé au sol, nid dans une traverse. La ligne suit le chemin de fer à travers la prairie. | Le fil chante au vent ; crécerelle qui guette de poteau en poteau ; au passage du train, envols. | précisé |
| 9 | Hawthorn Picnic | M18 | -2412, -1153 | 12 | Nappe à carreaux, panier d'osier, ombrelle, bicyclettes couchées, phonographe à pavillon. Une promenade du dimanche loin de tout, au milieu des fleurs. | De 12 h à 17 h le dimanche, deux jeunes couples et une valse nasillarde ; en semaine, une bouteille oubliée et des fourmis. | précisé |
| 10 | Haycock Ladder | P20 | -754, -2318 | 20 | Cinq meules de 4 m autour de perches centrales, une à demi montée avec échelle et fourches, cruche enveloppée d'un sac mouillé. Le foin de prairie nourrit les mules de la ville. | De 7 h à 18 h, trois faneurs et un râteau à mule ; à midi ils dorment à l'ombre d'une meule ; grillons. | précisé |
| 11 | Honeysuckle Well | P20 | -810, -2190 | 10 | Margelle de briques coiffée d'un toit à deux pentes, poulie, seau, marches d'une maison disparue et poirier en fleurs. La ferme a été déplacée sur des rouleaux jusqu'au chemin neuf ; le puits est resté. | Personne ; bourdons dans le chèvrefeuille, moqueur dans le poirier, grincement de la poulie au vent. | précisé |
| 12 | Horseback School | O17 | -1458, -692 | 25 | École blanche d'une seule pièce, abri à chevaux pour les élèves, pompe, mât, marelle tracée dans la terre. Les enfants viennent à deux ou trois sur la même monture. | De 8 h à 15 h, chevaux attachés et récitation ; récréation criarde à midi ; au printemps, départs au galop. | précisé |
| 13 | Iron Cross Plot | Q17 | -338, -666 | 15 | Cimetière familial sur la seule butte, sept croix de fer forgé, clôture blanche, rosiers, un cèdre. On enterre sur les hauteurs à cause de l'eau qui affleure. | Parfois une femme désherbe le samedi ; cigales, ombre du cèdre ; au soir, le soleil passe à travers les croix. | précisé |
| 14 | Kite Knoll | O19 | -1330, -1665 | 20 | Butte nue où traînent bobines, queues de chiffons accrochées aux herbes et carcasse d'un cerf-volant de papier. Le vent d'ouest y est régulier. | L'après-midi après l'école, trois enfants courent et tirent leurs ficelles ; le matin, seuls les lambeaux claquent. | précisé |
| 15 | Milk Can Stand | Q19 | -300, -1582 | 10 | Estrade couverte au bord du chemin, grands bidons de lait, ardoise où l'on note les litres, une écrémeuse à manivelle sous un linge. La crème part au train pour la ville. | De 6 h à 8 h, des gens avec des brouettes, puis un camion brinquebalant ; ensuite des mouches et personne. | précisé |
| 16 | Mud Bake Oven | P20 | -908, -2324 | 10 | Four en dôme de terre et de mousse sur un socle de bois, pelle longue, miches sous un linge, fagots. Partagé entre trois maisons voisines. | Le mercredi et le samedi matin, fumée et odeur de pain, deux femmes causent ; sinon, un chat sur la sole tiède. | précisé |
| 17 | Outside Stair House | N20 | -1657, -2254 | 25 | Maison de planches de cyprès à galerie basse, escalier extérieur menant au grenier des garçons, four de terre sous un auvent, guirlandes d'oignons, jardin clos de piquets. Manière des familles de la prairie. | À 5 h, lampe et café ; matin, cuisson du pain dans le four ; soir, chaises sur la galerie, appel des poules. | précisé |
| 18 | Pimple Mounds | N19 | -1868, -1684 | 40 | Champ de dizaines de buttes rondes de 1 m de haut et 10 m de large, couvertes de fleurs différentes sur le dessus et dans les creux, bien visibles au soleil rasant. Relief naturel dont les anciens se disputent l'origine. | Alouettes perchées sur chaque butte à l'aube ; lapins au soir ; ombres allongées qui dessinent le damier. | précisé |
| 19 | Rooster Well Farm | P20 | -575, -2350 | 25 | Maison basse, puits à toit, maïs haut, poules et un épouvantail en redingote. Une famille noire y vit sur quelques arpents qu'elle a fini de payer, entre les champs et la prairie. | Coq à 5 h, seau qui grince, lampe à 20 h. | précisé |
| 20 | Round Duck Slough | N18 | -1618, -1121 | 20 | Cuvette parfaitement ronde de 40 m, eau claire sur argile, couronne d'iris et de joncs, traces rayonnant de tous côtés. L'argile retient la pluie : toutes les bêtes y viennent. | Le jour, échassiers et canards, bisons de passage ; au crépuscule, vacarme de rainettes. | précisé |
| 21 | Split Oak | P17 | -972, -775 | 18 | Chêne isolé fendu par la foudre : une moitié verte, l'autre noire et couchée dans les rudbeckies, rejets à la base. Seul point haut à des centaines de mètres, il attire les orages. | Buses sur la branche morte à midi ; bétail à son ombre ; chouette après 21 h. | précisé |
| 22 | Squeaking Twelve-Blade | M18 | -2002, -1313 | 18 | Roue de tôle sur pylône de bois de 10 m, gouvernail au nom peint, abreuvoir rond débordant, boue piétinée. La nappe est à quelques mètres et le vent ne manque jamais. | Grincement et jet d'eau par à-coups ; vaches et chevaux boivent à l'aube et au soir ; hirondelles au-dessus de l'auge. | précisé |
| 23 | Sunday Straightaway | O20 | -1104, -2413 | 35 | Deux couloirs de terre battue de 300 m entre des lisses blanches, portillon de départ de planches, estrade du juge, ardoise des mises lavée par la pluie. Les fermes de la prairie y font courir leurs chevaux. | Le dimanche de 14 h à 18 h, deux chevaux à la fois, cavaliers en chemise, foule debout sur les chariots et cris ; en semaine, un garçon entraîne sa jument. | précisé |
| 24 | Surveyor's Table | M17 | -2303, -986 | 8 | Borne de ciment à plaque de laiton, trépied portant une lunette, chaîne d'arpenteur, jalons à fanions rouges filant en ligne droite. On découpe la prairie libre en lots. | De 8 h à 16 h, deux arpenteurs crient des chiffres ; au soir, les fanions restent ; vaches curieuses. | précisé |
| 25 | Swallow Trestle | O18 | -1036, -1466 | 20 | Chevalet de bois goudronné de 60 m portant la voie au-dessus d'un creux inondable, barils d'eau contre le feu, centaines de nids de boue sous le tablier. Les crues de la rivière voisine passent dessous sans emporter la voie. | Hirondelles en tourbillon à l'aube et au soir ; grondement quatre fois par jour au passage du train ; gamin assis les jambes pendantes. | précisé |
| 26 | Vine-Choked Thresher | N19 | -1529, -1729 | 18 | Batteuse de bois et de fer à courroie pourrie et tracteur à vapeur à grandes roues, envahis de liseron, tas de paille grise. Tombée en panne à la dernière moisson, laissée faute de pièce. | Des poules sauvages nichent dans la trémie, mulots, une buse sur la cheminée ; personne. | précisé |
| 27 | Weather Sock and Gauge | P18 | -588, -1390 | 10 | Abri blanc à persiennes sur quatre pieds, pluviomètre de cuivre, girouette, carnet sous toile cirée. Un fermier observe le temps pour le bureau de la ville. | À 7 h, un homme en bretelles relève ses instruments et regarde le ciel ; sinon le claquement de la girouette. | précisé |
| 28 | White Hedgerow | Q17 | -294, -814 | 25 | Deux cents mètres d'aubépines et de pommiers sauvages en pleine floraison, échalier de bois pour passer, pétales jonchant l'ornière. Ancienne limite de propriété replantée par les oiseaux. | Bourdonnement à midi ; passereaux ; au vent, neige de pétales ; un couple s'y promène le dimanche. | précisé |

## Blocs

<details><summary>20 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux |
|---|---|---|---|---|
| M17 | jouable | 36 à 79 | 100 % | prairies 9 %, sec 91 % |
| N17 | jouable | 36 à 79 | 100 % | prairies 89 %, sec 11 % |
| O17 | jouable | 32 à 89 | 100 % | prairies 100 % |
| P17 | jouable | 26 à 92 | 100 % | lac 26 %, prairies 74 % |
| Q17 | jouable | 21 à 98 | 100 % | campagne 32 %, lac 35 %, prairies 33 % |
| M18 | jouable | 32 à 42 | 100 % | prairies 93 %, sec 7 % |
| N18 | jouable | 32 à 41 | 100 % | prairies 100 % |
| O18 | jouable | 25 à 38 | 100 % | prairies 100 % |
| P18 | jouable | 19 à 33 | 100 % | prairies 100 % |
| Q18 | jouable | 17 à 25 | 100 % | campagne 45 %, prairies 55 % |
| M19 | jouable | 30 à 38 | 100 % | prairies 100 % |
| N19 | jouable | 25 à 38 | 100 % | prairies 100 % |
| O19 | jouable | 20 à 34 | 100 % | prairies 100 % |
| P19 | jouable | 19 à 24 | 100 % | prairies 100 % |
| Q19 | jouable | 17 à 21 | 100 % | campagne 74 %, prairies 26 % |
| M20 | jouable | 22 à 38 | 100 % | prairies 100 % |
| N20 | jouable | 20 à 34 | 100 % | prairies 100 % |
| O20 | jouable | 19 à 24 | 100 % | campagne 11 %, prairies 89 % |
| P20 | jouable | 17 à 21 | 100 % | campagne 39 %, prairies 61 % |
| Q20 | jouable | 17 à 22 | 100 % | campagne 100 % |

</details>
