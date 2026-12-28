# 12. Route du fleuve

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Route du fleuve](cartes/12_route_du_fleuve.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m. Cadre doré : partie détaillée et posée.

## Fiche

| | |
|---|---|
| Rectangle | blocs K21 à Q24, soit 3,5 x 2 km ; x de -3500 à 0, y de -4500 à -2500 (mètres de la carte) |
| Surface | 7,0 km², dont 5,2 de terre |
| Altitude | de 0 à 30 m |
| Milieux naturels (sur terre) | champs 50 %, campagne 34 %, prairies 9 %, plage 7 % |
| Chemins | sentier 9,5 km, chemin de terre 5,5 km, route 3,5 km, rue de village 1,6 km |
| Habitat | 1 bourg, 2 hameaux, 11 fermes |
| Points d'intérêt | 39 |
| Contenu dans Unreal | une partie détaillée, le reste provisoire |
| Migration | faite |
| Fiche | `monde/zones/12_route_du_fleuve/zone.json` |

## Voisines

| Zone | Limite commune | Fondu (m) | Ce qui change |
|---|---|---|---|
| [Rive sud](19_rive_sud.md) | 3,5 km |  |  |
| [Prairies fleuries](09_prairies_fleuries.md) | 2,5 km | 700 | champs qui s'éclaircissent parcelle par parcelle, haies, puis prairie en fleurs |
| [Delta](11_delta.md) | 2,0 km | 700 | levée, roseaux, fin des champs |
| [Garden District](13_garden_district.md) | 2,0 km | 500 | village de la levée (maisons shotgun, entrepôts) puis avenue et jardins |
| [Terres rouges](06_terres_rouges.md) | 1,0 km |  |  |

## Parties détaillées

### Route, digue et maisons de plantation

- État : posé dans la grande carte
- Emprise : 2600 x 1280 m, cap 158,173°, centre à (-2200, -4002) sur la carte
- Carte d'essai : `/Game/Fleuve/L_RouteFleuve`
- Fabriqué par : `tools/fleuve_plan.py`, `tools/fleuve_export.py`, `tools/fleuve_salon.py`, `tools/fleuve_portraits.py`
- Données : `unreal/VieuxCarre/Data/fleuve/vues.json`
- Importé par : `unreal/scripts/fleuve.py`
- Greffons : `VCFleuve`
- Documentation : `docs/FLEUVE.md`

## Ambiance

- **Saison** : été
- **Plus beau moment** : la fin du jour sur la levée
- **Haut lieu** : L'allée de chênes centenaires jusqu'à la maison
- **Flore** : chênes verts, canne à sucre, magnolias
- **Faune** : aigrettes, cardinaux, mules, faucons, grande aigrette et aigrette neigeuse, cardinal rouge, geai bleu, buse à épaulettes, lapin des marais, chien de ferme, lucioles, raton laveur, opossum, mouffette rayée, renard gris, écureuil fauve, rat surmulot, chauve-souris du Brésil, colin de Virginie, tourterelle triste, moqueur polyglotte, carouge à épaulettes et quiscale, corneille d'Amérique, milan du Mississippi, urubu à tête rouge, urubu noir, effraie, petit-duc maculé, engoulevent de Caroline, héron vert, martin-pêcheur d'Amérique, hirondelle noire (maisons à martinets), colibri à gorge rubis, serpent-ratier et taureau, mocassin d'eau, couleuvre roi et rayée, tortue-boîte, alligator d'Amérique, crapauds, ouaouaron, rainettes, écrevisses, barbue et poisson-chat, esturgeon, spatulaire, lépisosté alligator, moustiques, mouches, charançon du coton, cigales, sauterelles, criquets et grillons, guêpes et frelons, papillons de jour, vaches et veaux, bœufs de trait et de débardage, chevaux de selle et de trait, cochons, poules et coq, dindes de ferme, pintades, chèvres, chats, pigeons de colombier et lapins de clapier
- **État de la fiche** : ébauche

### Sol

- **relief** : plat ; levée de 4 à 6 m, fossés de 1 m tous les 64 m, ornières
- **mouillure** : fossés en eau, boue après pluie, poussière par temps sec
- **transitions** : zone construite (docs/FLEUVE.md) ; à passer en 1926 (docs/EPOQUE_1920.md) ; vers la ville : village de la levée, puis Garden District

*matières*

| Matière | Part (%) | Couleur | Texture | Où |
|---|---|---|---|---|
| terre limoneuse labourée | 30 | #8E6A40 | bayou:park_dirt (sillons) | inter-rangs de canne |
| herbe de la levée et des bas-côtés | 30 | #7A9640 | bayou:grass_bermuda_01 | levée, pâtures, cours |
| route de terre et de coquilles broyées | 8 | #D8C49A | M:coquilles broyées | route du fleuve ; aucune chaussée noire en campagne |
| litière de chêne | 10 | #6A5236 | bayou:forest_leaves_03 | allée de chênes et jardins |
| vase de la berge | 12 | #6E5C42 | bayou:brown_mud_03 | entre la levée et le fleuve |
| cours de terre battue | 10 | #A8865E | ville:cobblestone_floor_08 (non) ; bayou:park_dirt | cases, épicerie, sucrerie |

### Arbres

| Espèce | Nom latin | Hauteur (m) | Tronc (cm) | Envergure (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|---|
| chêne de Virginie de l'allée | Quercus virginiana | 15 à 20 | 150 à 220 | 28 à 36 | 30 à 40 | #32582A, #4A7032, #A4AC8C | fleuve:fv_chene0-2 | deux rangs à 33 m de pas, 76 m d'écart |
| magnolia à grandes fleurs | Magnolia grandiflora | 8 à 18 | 40 à 90 |  | 3 à 20 | #2E5A2A, #FAF2E8 | carte:magnolia ; gd:magnolia ; M:magnolia détaillé | jardins de l'habitation |
| pacanier | Carya illinoinensis | 15 à 25 | 40 à 100 |  | 3 à 15 | #5A7E34 | M:pacanier | cours des cases et de l'épicerie |
| saule et peuplier de batture | Salix, Populus | 6 à 20 | 15 à 60 |  | 100 à 500 | #8EA84A | fleuve:saules | entre levée et fleuve |
| micocoulier et cyprès de fond de champ | Celtis, Taxodium | 8 à 22 |  |  | 20 à 150 | #4E7030 | bayou:chene5, cypres3 ; fleuve:rideaux d'arbres | au bout des parcelles |

### Arbustes

| Espèce | Nom latin | Hauteur (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|
| azalée et camélia | Rhododendron indicum, Camellia japonica | 0,8 à 2,5 | 50 à 400 | #3E6A30, #D84E86 | carte:azalee ; gd:camelia | jardins (fleurs passées en été) |
| figuier et bananier | Ficus carica, Musa | 2 à 4 | 2 à 20 | #6A9A3A | ville:SM_banana0-2 ; M:figuier | arrière des cuisines |

### Herbes et fleurs

| Espèce | Nom latin | Hauteur (m) | Touffes (m)2 | Couvert (%) | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| canne à sucre | Saccharum officinarum | 1,8 à 3,5 | 3 | 90 | #80A634, #B2B04A, #8A5A6A | fleuve:canne | parcelles de 64 m de large, rangs tous les 1,8 m ; certaines coupées ou en labour |
| maïs | Zea mays | 1,5 à 2,2 | 3 | 70 | #9A9A44 | M:maïs sec d'août | petits champs des métayers |
| herbes des fossés | Sorghum halepense, Juncus | 0,4 à 1,5 | 5 | 60 | #8A9A48 | montagne:mt_jonc, mt_herbe_seche | fossés et talus |

### Litière et bois mort

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| bagasse et feuilles de canne sèches | 0,3 à 1,5 | 1000 à 5000 | #C0A060 | M:paille de canne | chemins de champ, sucrerie |
| feuilles de chêne et mousse tombée | 0,02 à 0,4 | 3000 à 10000 | #6A5A38 | montagne:mt_feuilles_mortes | allée |
| poteaux télégraphiques, clôtures blanches | 1 à 9 |  | #8A7A62 | fleuve (existant) | route |
| bois flotté | 1 à 6 | 10 à 50 | #9A8A72 | bayou:dead_tree_trunk | batture |

### Rochers

aucun : plaine alluviale ; seules les briques en tas à la sucrerie (ville:red_brick_03) et les coquilles des chemins

### Eau

| Type | Couleur | Voit jusqu a (m) | Profondeur (m) | Mouvement | Rives |
|---|---|---|---|---|---|
| Mississippi | brun doré #867A58, limoneux | 0,1 | 10 à 40 | 1 à 1,5 m/s vers l'est, tourbillons, sillage des vapeurs | batture de saules, levée, pontons |
| fossés et coulées | #4A5230 | 0,3 | 0,1 à 0,8 | quasi immobile | herbes, grenouilles |

### Vent

- **direction** : sud et ouest
- **moyenne (m)s** : 1,5 à 4
- **rafales (m)s** : 8 à 15
- **selon l heure** : brise de fleuve matin et soir
- **effets** : vagues dans la canne (froissement), mousse des chênes, drapeaux du vapeur

### Météo

- **température (°C)** : aube : 23 à 26 ; après-midi : 31 à 35
- **temps (%)** : dégagé : 35 ; nuageux : 30 ; couvert : 10 ; pluie : 5 ; orage : 15 ; brume : 5
- **brume** : brume du fleuve de 5 h à 8 h
- **pluie neige** : orages d'été, rideaux de pluie sur les champs
- **particules** : poussière derrière les charrettes, lucioles
- **lumière** : soleil bas dans l'allée de chênes (haut lieu)

### Sons

| Son | Genre | Heures | Portée (m) | Cadence | Fichier |
|---|---|---|---|---|---|
| canne au vent | fond | 0-24 |  | boucle | M:froissement de canne |
| cigales et grillons | fond | 0-24 |  | boucle | synthese:fond_insectes_jour, fond_insectes_nuit |
| vapeur à aubes : sirène, roue, orgue | localisé | 9-22 | 1500 | un passage toutes les 20 min | synthese:corne_bateau, natchez_orgue |
| mules, charrettes et harnais | ponctuel | 6-19 | 80 | à chaque passage | synthese:caleche_pas, caleche_roues, mule_ebrouement |
| Ford T et camion | ponctuel | 6-21 | 300 | rare : quelques-uns par heure | M:moteur Ford T et klaxon |
| cardinal, moqueur | ponctuel | 5-20 | 80 | toutes les 10 à 40 s | bayou:bayou_cardinal_*, bayou_moqueur_* |
| cloche de l'habitation et chant de travail lointain | ponctuel | 6, 12, 18 | 600 | 3 fois par jour | synthese:cloches_heure ; M:voix au loin |

### Comportement des bêtes

| Espèce | Nom latin | Classe | Domestique | Effectif | Groupe | Heures | Saison | Habitat | Comportement | Reaction joueur | Sons | Chasse | Dangerosite | Modèle | A verifier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mule | Equus asinus x caballus | mammifère | oui | attelages et 10 à 30 au pré | paires | 6-19 | été : présent | champs et cours | tirent, broutent, secouent la tête | distance (m) : 3 ; type : ignore ; action : tourne les oreilles, s'ébroue | grelots, sabots, braiment | bête d'un habitant | faible | ville:mule (tools/mule_vraie.py) |  |
| grande aigrette et aigrette neigeuse | Ardea alba, Egretta thula | oiseau | non | 5 à 20 | petits groupes | 6-19 | été : présent | fossés | pêchent | distance (m) : 15 ; type : fuit ; action : envol | croassements | rien (protégée depuis 1918 ; plumes braconnées) | nulle | bayou:aigrette_guet | le héron garde-bœufs n'arrive qu'après 1950 : ne pas l'employer |
| cardinal rouge | Cardinalis cardinalis | oiseau | non | 20 à 60 par km2 | couples | 5-20 | été : présent | haies et chênes | sautillent | distance (m) : 6 ; type : fuit ; action : volent à l'arbre suivant | sifflets clairs | rien (protégé) | nulle | M:passereau rouge animé |  |
| geai bleu | Cyanocitta cristata | oiseau | non | 10 à 30 par km2 | couples | 5-20 | été : présent | chênes de l'allée | chante, houspille les chats | distance (m) : 6 ; type : fuit ; action : change de perchoir | djé djé criard | rien | nulle | bayou:geai |  |
| buse à épaulettes | Buteo lineatus | oiseau | non | 2 à 4 en vue | seuls | 9-17 | été : présent | poteaux | guette | distance (m) : 20 ; type : fuit ; action : plane | kî-ah répété | plumes | nulle | bayou:buse |  |
| lapin des marais | Sylvilagus aquaticus | mammifère | non | 20 à 60 par km2 | seuls | aube et soir | été : présent | bords de champs | broute | distance (m) : 6 ; type : fuit ; action : file dans la canne | tapements | viande, peau | nulle | bayou:lapin |  |
| chien de ferme | Canis familiaris | mammifère | oui | 2 à 4 | - | 6-22 | été : présent | cours | dort à l'ombre, aboie une fois | distance (m) : 8 ; type : approche ; action : vient flairer | aboiements | rien (animal de compagnie) | faible | animaux:shiba, labrador |  |
| lucioles | Photinus | insecte | non | centaines par ha au soir | essaims | 20-23 | été : présent | fossés et jardins | clignotent | distance (m) : 1 ; type : fuit ; action : s'écartent | muettes | rien | nulle | carte:luciole ; bayou:lucioles |  |
| raton laveur | Procyon lotor | mammifère | non | 5 à 10 par km2 | seul ou mère et jeunes | soir et nuit | été : présent | fossés et poulaillers | fouille l'eau et les déchets | distance (m) : 8 ; type : fuit ; action : grimpe ou file | chuintements, cris de dispute | viande, fourrure | faible | bayou:raton |  |
| opossum | Didelphis virginiana | mammifère | non | 5 à 10 par km2 | seul | nuit | été : présent | granges | trottine, grimpe, fait le mort | distance (m) : 5 ; type : fuit ; action : siffle, puis fait le mort si touché | sifflement | viande (plat du Sud), peau | nulle | bayou:opossum |  |
| mouffette rayée | Mephitis mephitis | mammifère | non | 2 à 4 par km2 | seule | crépuscule et nuit | été : présent | champs | marche sans hâte, queue en panache | distance (m) : 6 ; type : menace ; action : tape des pattes, lève la queue, asperge | tapements de pattes | fourrure (bas prix) | faible | bayou:mouffette |  |
| renard gris | Urocyon cinereoargenteus | mammifère | non | 0,3 par km2 | seul | crépuscule et nuit | été : présent | haies | grimpe aux arbres penchés | distance (m) : 25 ; type : fuit ; action : file sous les ronces | aboiement rauque | fourrure | nulle | bayou:renard |  |
| écureuil fauve | Sciurus niger | mammifère | non | 1 par ha boisé | seul | 7-18 | été : présent | chênes | fouille au sol sous les pins et les chênes | distance (m) : 10 ; type : fuit ; action : grimpe | claquements de gorge | viande, peau | nulle | bayou:ecureuil (roux) |  |
| rat surmulot | Rattus norvegicus | mammifère | non | nombreux | seuls ou petits groupes | 19-5 | été : présent | sucrerie et canne | longent les murs, fouillent les sacs | distance (m) : 6 ; type : fuit ; action : filent dans un trou | couinements, grattements | rien (prime de la campagne anti-peste) | faible | M:rat |  |
| chauve-souris du Brésil | Tadarida brasiliensis | mammifère | non | colonies | colonies sous les toits | 19-5 | été : présent | combles de la sucrerie | zigzags autour des lampes | distance (m) : 0 ; type : ignore ; action : indifférentes | petits cris au gîte | rien | nulle | bayou:chauve_souris |  |
| colin de Virginie | Colinus virginianus | oiseau | non | 2 compagnies par km2 | compagnie de 8 à 20 | 6-19 | été : présent | bords de champs | court en file, se rassemble en appelant | distance (m) : 7 ; type : fuit ; action : envol en éventail | bob-white sifflé | viande | nulle | M:gallinacé sauvage |  |
| tourterelle triste | Zenaida macroura | oiseau | non | 50 à 100 par km2 | couples et bandes | 6-19 | été : présent | champs moissonnés | picorent au sol, sifflement des ailes | distance (m) : 6 ; type : fuit ; action : envol sifflant | hou-ou plaintif | viande | nulle | M:moineau et tourterelle |  |
| moqueur polyglotte | Mimus polyglottos | oiseau | non | couples | couples | 0-24 au printemps | été : présent | jardins | chante tout un répertoire, attaque les chats | distance (m) : 5 ; type : menace ; action : houspille près du nid | imitations en série | rien (protégé) | nulle | M:passereau |  |
| carouge à épaulettes et quiscale | Agelaius phoeniceus, Quiscalus | oiseau | non | nuées | nuées | 6-19 | été : présent | champs et fossés | chantent sur les massettes, nuées au soir | distance (m) : 10 ; type : fuit ; action : nuée qui se lève et se repose | conk-la-rî, grincements | rien (ennemi du riz) | nulle | bayou:carouge |  |
| corneille d'Amérique | Corvus brachyrhynchos | oiseau | non | 20 à 60 | bandes de 5 à 50 | 6-19 | été : présent | champs | glane dans les champs, houspille les rapaces | distance (m) : 30 ; type : fuit ; action : envol bruyant | croâ répétés | rien (nuisible) | nulle | M:corbeau et corneille |  |
| milan du Mississippi | Ictinia mississippiensis | oiseau | non | 3 à 8 | petits groupes | 9-18 | été : présent | au-dessus de la levée | attrape les insectes en vol | distance (m) : 20 ; type : ignore ; action : indifférent | sifflet grêle | rien | nulle | bayou:buse (grise) |  |
| urubu à tête rouge | Cathartes aura | oiseau | non | 3 à 10 | 3 à 10 en ronde | 10-18 | été : présent | ciel | cercles lents, ailes en V | distance (m) : 10 ; type : fuit ; action : s'envole de la charogne | souffle, grognements | rien | nulle | bayou:vautour |  |
| urubu noir | Coragyps atratus | oiseau | non | 10 à 30 | bandes | 9-18 | été : présent | abattage et rebuts | fouille les rebuts, sèche ses ailes | distance (m) : 12 ; type : fuit ; action : sautille puis vole | grognements, battements | rien | nulle | bayou:vautour (tête noire) |  |
| effraie | Tyto alba | oiseau | non | 1 à 2 couples | couple | nuit | été : présent | sucrerie | chasse le long des granges | distance (m) : 15 ; type : fuit ; action : fuit en chuintant | chuintement brusque | rien | nulle | bayou:chouette (blanche) |  |
| petit-duc maculé | Megascops asio | oiseau | non | quelques couples | seul | nuit | été : présent | chênes | dans un trou de tronc | distance (m) : 6 ; type : ignore ; action : se fige | trille descendant | rien | nulle | bayou:chouette (petite) |  |
| engoulevent de Caroline | Antrostomus carolinensis | oiseau | non | quelques-uns | seul | crépuscule et nuit | été : présent | chemins la nuit | posé sur les pistes, yeux rouges à la lanterne | distance (m) : 5 ; type : fuit ; action : s'envole au dernier moment | son nom chanté en boucle | rien | nulle | M:engoulevent |  |
| héron vert | Butorides virescens | oiseau | non | 2 à 6 | seul | 6-19 | été : présent | fossés | tapi au bord, appâte avec une plume | distance (m) : 10 ; type : fuit ; action : skiou et vol bas | skiou sec | rien | nulle | bayou:heron_vert |  |
| martin-pêcheur d'Amérique | Megaceryle alcyon | oiseau | non | 2 à 4 | seul | 6-19 | été : présent | fleuve | vol sur place puis plongeon | distance (m) : 15 ; type : fuit ; action : file en crécelle | longue crécelle | rien | nulle | bayou:martin_pecheur |  |
| hirondelle noire (maisons à martinets) | Progne subis | oiseau | non | 10 à 40 | colonie de 10 à 60 | 6-20 | été : présent | calebasses des cases | vont et viennent aux nichoirs en calebasse | distance (m) : 8 ; type : ignore ; action : continuent | gargouillis sonores | rien | nulle | bayou:hirondelle (noire) |  |
| colibri à gorge rubis | Archilochus colubris | oiseau | non | quelques-uns | seuls | 7-19 | été : présent | jardins | vol sur place devant les fleurs | distance (m) : 3 ; type : fuit ; action : s'élance ailleurs | bourdonnement, tchip | rien | nulle | M:colibri |  |
| serpent-ratier et taureau | Pantherophis, Pituophis | reptile | non | rare | seul | 7-20 | été : présent | granges | grimpe aux granges, souffle fort | distance (m) : 3 ; type : menace ; action : souffle, vibre de la queue | souffle | peau | faible | bayou:couleuvre (grosse) |  |
| mocassin d'eau | Agkistrodon piscivorus | reptile | non | rare | seul | 9-20 | été : présent | fossés | lové sur une souche, nage haut | distance (m) : 4 ; type : menace ; action : gueule blanche ouverte ; si provoque : blessé, acculé ou serré de trop près : attaque | souffle | peau | forte | bayou:mocassin |  |
| couleuvre roi et rayée | Thamnophis, Opheodrys, Lampropeltis | reptile | non | 1 à 2 par ha | seules | 8-18 | été : présent | champs | traversent les chemins | distance (m) : 3 ; type : fuit ; action : filent dans l'herbe | froissement | rien | nulle | bayou:couleuvre |  |
| tortue-boîte | Terrapene | reptile | non | rare | seule | 7-11 et après la pluie | été : présent | chemins | traverse les chemins | distance (m) : 2 ; type : ignore ; action : se referme | froissement | rien | nulle | M:tortue terrestre |  |
| alligator d'Amérique | Alligator mississippiensis | reptile | non | rare | seul ; jeunes en groupe | nage 0-24, au soleil 9-16 | été : nids de végétation gardés par la femelle : elle souffle et charge à moins de 5 m | trous d'emprunt de la levée | flotte yeux et narines dehors ; yeux rouges à la lanterne | distance (m) : 8 ; type : fuit ; action : glisse dans l'eau et disparaît ; si provoque : blessé, acculé ou serré de trop près : attaque | mugissement au printemps, souffle | peau (tannerie), viande | forte | bayou:alligator |  |
| crapauds | Anaxyrus | amphibien | non | communs | seuls, chœurs au printemps | soir et nuit | été : présent | jardins | sous les lampes, gobent les insectes | distance (m) : 1 ; type : ignore ; action : se gonfle, urine si saisi | trille continu | rien | nulle | bayou:crapaud |  |
| ouaouaron | Lithobates catesbeianus | amphibien | non | fossés | seuls | soir et nuit | été : présent | fossés | gonfle la gorge, saute | distance (m) : 3 ; type : fuit ; action : plouf avec un cri | jug-o-rum grave | cuisses (vendues au marché) | nulle | bayou:ouaouaron |  |
| rainettes | Hyla, Pseudacris | amphibien | non | chœurs | chœurs | soir et nuit | été : présent | fossés | collées aux feuilles, chantent après la pluie | distance (m) : 2 ; type : ignore ; action : se taisent dans un rayon de 5 m | chœur strident | rien (appâts) | nulle | bayou:rainette |  |
| écrevisses | Procambarus, Cambarus, Pacifastacus | autre | non | cheminées par dizaines | colonies | soir et nuit | été : présent | fossés (pêche à la balance) | cheminées de boue dans les fossés | distance (m) : 1 ; type : menace ; action : pinces levées puis recul | clapotis | pêche : chair (cuisses d'un repas louisianais) | nulle | bayou:ecrevisse |  |
| barbue et poisson-chat | Ictalurus, Ameiurus, Pylodictis | poisson | non | commune, parfois énorme | seuls | nuit | été : présent | fleuve | au fond, parfois énorme dans le fleuve | distance (m) : 2 ; type : fuit ; action : se renvasent | clapot | pêche : chair | faible | bayou:poisson_chat |  |
| esturgeon | Acipenser | poisson | non | rare | seul | 0-24 | été : présent | fleuve | rare, saute hors de l'eau | distance (m) : 10 ; type : fuit ; action : disparaît | claque énorme à la retombée | pêche : chair, caviar | faible | M:esturgeon |  |
| spatulaire | Polyodon spathula | poisson | non | rare | seul | 0-24 | été : présent | fleuve | long museau en rame | distance (m) : 5 ; type : fuit ; action : sonde | remous | pêche : caviar | nulle | M:esturgeon (spatule) |  |
| lépisosté alligator | Atractosteus spatula | poisson | non | commun | seul | 9-18 | été : présent | fleuve et bras morts | flotte comme une bûche, vient gober l'air | distance (m) : 4 ; type : fuit ; action : coup de queue ; si provoque : blessé ou acculé : fait face et peut frapper | gobage | pêche : écailles, chair | moyenne | bayou:lepisoste |  |
| moustiques | Aedes, Anopheles, Culex | insecte | non | nuages | nuages | soir et aube surtout | été : présent | soir | tournent autour de la tête et des lampes | distance (m) : 0 ; type : attaque ; action : piquent ; la moustiquaire et la fumée les éloignent | zonzon aigu | rien | faible | bayou:moustique (particules) |  |
| mouches | Musca, Lucilia | insecte | non | nuages | nuages | 6-20 | été : présent | étables | crottin, étals, poissons | distance (m) : 0 ; type : ignore ; action : s'envolent et reviennent | bourdonnement | rien | nulle | bayou:moustique (particules) |  |
| charançon du coton | Anthonomus grandis | insecte | non | dans les champs | dans les capsules | 6-19 | été : présent | cotonniers | ravage les cotonniers (arrivé vers 1905) | distance (m) : 0 ; type : ignore ; action : aucune | muet | rien (fléau des métayers) | nulle | M:petites bêtes des champs |  |
| cigales | Neotibicen, Magicicada | insecte | non | chœurs | chœurs | 10-19 | été : présent | chênes | invisibles dans les arbres | distance (m) : 3 ; type : fuit ; action : se taisent puis s'envolent | crissement qui enfle | rien | nulle | bayou:cigale |  |
| sauterelles, criquets et grillons | Acrididae, Gryllidae | insecte | non | innombrables | innombrables | 0-24 | été : présent | champs | jaillissent devant les pas | distance (m) : 1 ; type : fuit ; action : sautent | stridulations | appât de pêche | nulle | bayou:criquet, sauterelle |  |
| guêpes et frelons | Polistes, Vespula | insecte | non | nids | nids | 9-18 | été : présent | galeries | nids de papier sous les toits | distance (m) : 1 ; type : menace ; action : attaquent si on touche le nid ; si provoque : blessé ou acculé : fait face et peut frapper | vrombissement | rien | moyenne | bayou:guepe |  |
| papillons de jour | Papilio, Colias, Vanessa | insecte | non | communs | seuls ou nuages aux flaques | 9-18 | été : présent | jardins | volettent sur les fleurs | distance (m) : 2 ; type : fuit ; action : s'écartent | muets | rien | nulle | bayou:papillon_tigre |  |
| vaches et veaux | Bos taurus | mammifère | oui | 10 à 40 | troupeaux de 3 à 40 | 6-20 | été : présent | prés de levée | paissent, ruminent couchées | distance (m) : 4 ; type : ignore ; action : regardent passer | meuglements, sonnailles | bête d'un habitant (délit) | faible | M:vache |  |
| bœufs de trait et de débardage | Bos taurus | mammifère | oui | 2 à 4 paires | paires à huit | 6-18 | été : présent | champs de canne | tirent les grumes et les chariots | distance (m) : 3 ; type : ignore ; action : avancent lourdement | souffle, jougs | bête d'un habitant | faible | M:vache (bœuf sous joug) |  |
| chevaux de selle et de trait | Equus caballus | mammifère | oui | 10 à 20 | seuls ou attelés | 6-21 | été : présent | écuries de la plantation | au pré, à la barre, au travail | distance (m) : 3 ; type : ignore ; action : tournent les oreilles, s'ébrouent | hennissements, sabots | bête d'un habitant (vol de cheval) | faible | models:cheval_ogarigged |  |
| cochons | Sus domesticus | mammifère | oui | 10 à 30 | 2 à 20 | 0-24 | été : présent | cours des cases | se vautrent ; en liberté au bois avec l'oreille marquée | distance (m) : 4 ; type : ignore ; action : grognent, se poussent | grognements, cris | bête d'un habitant (marque à l'oreille) | faible | M:cochon (dériver de bayou:sanglier) |  |
| poules et coq | Gallus gallus | oiseau | oui | 3 à 15 par case | basse-cour | 6-19, rentrées la nuit | été : présent | cours | grattent, picorent ; le coq chante à l'aube | distance (m) : 2 ; type : fuit ; action : trottent en caquetant | caquets, cocorico | bête d'un habitant (vol) | nulle | M:poule et coq |  |
| dindes de ferme | Meleagris gallopavo domestique | oiseau | oui | 10 à 30 | troupes de 5 à 30 | 6-19 | été : présent | basse-cour | avancent en glougloutant | distance (m) : 4 ; type : menace ; action : le mâle fait la roue | glouglou | bête d'un habitant | nulle | bayou:dindon (teintes) |  |
| pintades | Numida meleagris | oiseau | oui | 10 à 20 | bandes | 6-19 | été : présent | basse-cour | sentinelles bruyantes des cours | distance (m) : 8 ; type : fuit ; action : crient et courent | cris métalliques | bête d'un habitant | nulle | M:poule et coq (pintade) |  |
| chèvres | Capra hircus | mammifère | oui | quelques-unes | seules ou avec chevreau | 7-19 | été : présent | cases | broutent, grimpent sur les caisses | distance (m) : 3 ; type : approche ; action : bêlent, s'approchent | bêlements | bête d'un habitant | nulle | M:chèvre |  |
| chats | Felis catus | mammifère | oui | 1 pour 3 maisons | seuls | 0-24 | été : présent | cases et magasin | dorment, se toilettent, chassent les rats | distance (m) : 3 ; type : fuit ; action : s'éloignent ou se laissent caresser | miaulements, ronronnement | rien (animal de compagnie) | nulle | animaux:chat |  |
| pigeons de colombier et lapins de clapier | Columba livia, Oryctolagus | oiseau | oui | 100 à 300 | par dizaines | 6-19 | été : présent | pigeonniers de la plantation | élevés pour la table | distance (m) : 2 ; type : fuit ; action : volettent au grillage | roucoulements | bête d'un habitant | nulle | animaux:pigeon |  |

### Chemins

- **chemin de terre** : matière : route de levée et chemins de parcelle en terre brune ; couleur : #96744C ; largeur (m) : 3,5 ; bords : fossés d'irrigation, rangs de canne
- **sentier** : matière : tournière entre deux parcelles ; couleur : #A08058 ; largeur (m) : 1 ; bords : canne de 2 à 4 m, clôtures
- **sente** : matière : passage le long du fossé ; couleur : #8C7048 ; largeur (m) : 0,35 ; bords : herbes
- **ouvrages** : ponceaux de planches sur les fossés, rampes de levée, bac du Mississippi (M: bac à vapeur 1920)
- **reperes** : poteaux télégraphiques, clôtures blanches devant les maisons, chênes d'alignement

### Habitants et passants

surtout des familles noires de coupeurs de canne et de métayers, libres mais pauvres et endettées au magasin, dans d'anciennes cases ; ouvriers de la sucrerie (noirs, italiens, cadiens), contremaîtres et propriétaires dans les grandes maisons ; habits de travail usés, pieds nus pour beaucoup d'enfants ; aucun signe de ségrégation, aucune arme ; montrer avec gravité, sans misère décorative

## Villages et fermes

| N° | Nom | Rang | Bloc | X, y | Maisons | Type | Activité |
|---|---|---|---|---|---|---|---|
| V1 | Roustabout Landing | bourg | Q22 | -43, -3473 | 42 | bourg de dockers au pied de la levée | déchargement des bateaux et coupe de la canne |
| V2 | Cold Chimney Quarters | hameau | L21 | -2750, -2900 | 9 | ancien quartier de la sucrerie, deux rangs de cases | journées aux champs, jardins |
| V3 | Long Lot Gardens | hameau | L23 | -3000, -3550 | 12 | hameau maraîcher de la côte des Allemands | choux, oignons et patates douces pour la ville |
| V4 | Back Row Place | ferme | M21 | -2213, -2859 | 1 |  |  |
| V5 | Levee Toe Farm | ferme | O22 | -1006, -3141 | 1 |  |  |
| V6 | Narrow Arpent Farm | ferme | N23 | -1772, -3710 | 1 |  |  |
| V7 | One-Eyed Mule Place | ferme | P23 | -824, -3900 | 1 |  |  |
| V8 | Shell Lane Place | ferme | K22 | -3486, -3111 | 1 |  |  |
| V9 | Straight Ditch Place | ferme | N22 | -1870, -3227 | 1 |  |  |
| V10 | Sweet Bay Place | ferme | M22 | -2346, -3336 | 1 |  |  |
| V11 | Tall Cane Place | ferme | O23 | -1334, -3883 | 1 |  |  |
| V12 | The Okra Patch | ferme | O21 | -1459, -2981 | 1 |  |  |
| V13 | The Washerwoman's Place | ferme | P21 | -599, -2850 | 1 |  |  |
| V14 | Three Chimneys Place | ferme | M23 | -2250, -3894 | 1 |  |  |

<details><summary>V1 Roustabout Landing</summary>

- **id** : hameau_levee
- **emprise** : 430
- **maisons** : 42
- **forme** : rive
- **type** : bourg de dockers au pied de la levée
- **style** : maisons shotgun en rangs parallèles à la levée, vérandas à trois poteaux, rues de coquilles et fossés
- **matériaux** : planches de cyprès, tôle ondulée, coquilles d'huîtres
- **couleurs** : #4F8F86, #E3A857, #C96F6F, #F0E9D8
- **repère** : nom : le mât de charge du débarcadère, au-dessus de la levée ; hauteur (m) : 18
- **activité** : déchargement des bateaux et coupe de la canne
- **publics** : église, école, magasin général, buvette à limonade, forge, halle du marché, salle de la société d'entraide, cimetière, pompe
- **métiers** : dockers, journaliers, pêcheurs, lavandières, charpentiers, épicier
- **champs** : potager, canne, maïs
- **bêtes** : mules, porcs, poules, chèvres
- **communauté** : dockers et journaliers noirs et blancs, sociétés d'entraide et d'enterrement
- **habitudes** : cuisine : gombo, poisson-chat frit, pain de maïs ; musique : fanfare de cuivres aux enterrements, blues sur les vérandas ; fete : le défilé de la société d'entraide ; marche : samedi matin, sous la halle
- **odeurs** : vase du fleuve, mélasse, friture
- **sons** : sirènes des vapeurs, cuivres, cris des vendeurs, enfants
- **habitants** : Surtout pauvres, loyers à la semaine ; les hommes noirs prennent les journées les plus dures au port et dans la canne, les femmes blanchissent le linge de la ville.
- **eau** : pompe
- **poi** : hameau_levee

</details>

<details><summary>V2 Cold Chimney Quarters</summary>

- **id** : sucrerie
- **emprise** : 170
- **maisons** : 9
- **forme** : rangees
- **type** : ancien quartier de la sucrerie, deux rangs de cases
- **style** : deux rangées de cases identiques face à face sous une halle de brique crevée
- **matériaux** : planches usées, brique, bardeaux
- **couleurs** : #8A7D6B, #A4533C, #C9C0AE
- **repère** : nom : la cheminée de la sucrerie ; hauteur (m) : 28
- **activité** : journées aux champs, jardins
- **publics** : magasin de la plantation, chapelle, cloche, pompe
- **métiers** : journaliers, ouvriers sans moulin, lavandières
- **champs** : maïs, potager, patates douces
- **bêtes** : mules, porcs, poules
- **communauté** : familles d'anciens ouvriers du moulin
- **habitudes** : cuisine : haricots, riz, légumes du jardin ; musique : cantiques et chants de travail ; fete : le réveil religieux d'été ; marche : le magasin de la plantation
- **odeurs** : feu de bois, lessive, mélasse ancienne
- **sons** : cloche des champs, cantiques, poules
- **habitants** : Logées dans les anciennes cases et endettées au magasin de la plantation ; montré avec gravité.
- **eau** : citerne
- **poi** : sucrerie

</details>

<details><summary>V3 Long Lot Gardens</summary>

- **id** : h_longs_jardins
- **emprise** : 170
- **maisons** : 12
- **forme** : longs_lots
- **type** : hameau maraîcher de la côte des Allemands
- **style** : maisons blanches en ligne sur le chemin du fleuve, derrière chacune une bande étroite de légumes jusqu'au marais, fumoirs
- **matériaux** : planches blanchies, piliers de brique, bardeaux
- **couleurs** : #F5F1E6, #3F5F3F, #8C3B2E
- **repère** : nom : le clocher pointu de la chapelle et les rangs au cordeau ; hauteur (m) : 16
- **activité** : choux, oignons et patates douces pour la ville
- **publics** : chapelle, école, forge, fumoir commun, puits
- **métiers** : maraîchers, charcutier, tonnelier, charretiers
- **champs** : choux, oignons, potager, patates douces
- **bêtes** : mules, vaches laitières, porcs, oies
- **communauté** : descendants francisés des colons allemands
- **habitudes** : cuisine : choucroute, andouille et saucisse fumée, gâteau au beurre ; musique : accordéon et cuivres, valses ; fete : la fête des saucisses à la fin de l'hiver ; marche : charrettes vers la ville le vendredi
- **odeurs** : chou, fumoir, terre du fleuve
- **sons** : clochette des vaches, tonnelier, oies
- **habitants** : Petits propriétaires ; des journaliers noirs, logés au bout du chemin, sont payés à la journée.
- **eau** : puits
- **poi** : h_longs_jardins

</details>

<details><summary>V4 Back Row Place</summary>

- **id** : f12_11
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : case ou maison créole de planches sur piliers, remise, pirogue retournée
- **matériaux** : cyprès, brique, tôle
- **couleurs** : #9C8F7A, #B8674A, #D8CDB0
- **publics** : puits
- **métiers** : métayers
- **champs** : maïs, canne, potager
- **bêtes** : poules, mules
- **habitants** : Famille noire propriétaire d'un étroit arpent entre deux grandes plantations.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V5 Levee Toe Farm</summary>

- **id** : f12_04
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : case ou maison créole de planches sur piliers, remise, pirogue retournée
- **matériaux** : cyprès, brique, tôle
- **couleurs** : #9C8F7A, #B8674A, #D8CDB0
- **publics** : puits
- **métiers** : métayers
- **champs** : canne, patates douces, potager
- **bêtes** : poules, mules
- **habitants** : Famille noire de métayers coupeurs de canne. Métayer : la moitié de la récolte au propriétaire, les semences et le reste à crédit au magasin.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V6 Narrow Arpent Farm</summary>

- **id** : f12_08
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : case ou maison créole de planches sur piliers, remise, pirogue retournée
- **matériaux** : cyprès, brique, tôle
- **couleurs** : #9C8F7A, #B8674A, #D8CDB0
- **publics** : puits
- **métiers** : métayers
- **champs** : canne, patates douces, potager
- **bêtes** : mules, porcs, poules
- **habitants** : Famille cadienne de métayers.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V7 One-Eyed Mule Place</summary>

- **id** : f12_05
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : case ou maison créole de planches sur piliers, remise, pirogue retournée
- **matériaux** : cyprès, brique, tôle
- **couleurs** : #9C8F7A, #B8674A, #D8CDB0
- **publics** : abreuvoir sur l'eau
- **métiers** : métayers
- **champs** : maïs, patates douces, potager
- **bêtes** : porcs, mules, poules
- **habitants** : Famille noire de métayers coupeurs de canne. Métayer : la moitié de la récolte au propriétaire, les semences et le reste à crédit au magasin.
- **statut** : métayer
- **eau** : eau courante voisine

</details>

<details><summary>V8 Shell Lane Place</summary>

- **id** : f12_06
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : case ou maison créole de planches sur piliers, remise, pirogue retournée
- **matériaux** : cyprès, brique, tôle
- **couleurs** : #9C8F7A, #B8674A, #D8CDB0
- **publics** : puits
- **métiers** : métayers
- **champs** : potager, maïs, canne
- **bêtes** : mules, porcs, poules
- **habitants** : Famille noire de métayers coupeurs de canne. Métayer : la moitié de la récolte au propriétaire, les semences et le reste à crédit au magasin.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V9 Straight Ditch Place</summary>

- **id** : f12_02
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : case ou maison créole de planches sur piliers, remise, pirogue retournée
- **matériaux** : cyprès, brique, tôle
- **couleurs** : #9C8F7A, #B8674A, #D8CDB0
- **publics** : puits
- **métiers** : métayers
- **champs** : potager, maïs, patates douces
- **bêtes** : porcs, poules, mules
- **habitants** : Famille noire de métayers coupeurs de canne. Métayer : la moitié de la récolte au propriétaire, les semences et le reste à crédit au magasin.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V10 Sweet Bay Place</summary>

- **id** : f12_07
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : case ou maison créole de planches sur piliers, remise, pirogue retournée
- **matériaux** : cyprès, brique, tôle
- **couleurs** : #9C8F7A, #B8674A, #D8CDB0
- **publics** : puits
- **métiers** : métayers
- **champs** : canne, patates douces, potager
- **bêtes** : mules, poules
- **habitants** : Famille noire de métayers coupeurs de canne. Métayer : la moitié de la récolte au propriétaire, les semences et le reste à crédit au magasin.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V11 Tall Cane Place</summary>

- **id** : f12_01
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : case ou maison créole de planches sur piliers, remise, pirogue retournée
- **matériaux** : cyprès, brique, tôle
- **couleurs** : #9C8F7A, #B8674A, #D8CDB0
- **publics** : puits
- **métiers** : métayers
- **champs** : potager, maïs, patates douces
- **bêtes** : poules, mules, porcs
- **habitants** : Famille noire de métayers coupeurs de canne. Métayer : la moitié de la récolte au propriétaire, les semences et le reste à crédit au magasin.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V12 The Okra Patch</summary>

- **id** : f12_09
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : case ou maison créole de planches sur piliers, remise, pirogue retournée
- **matériaux** : cyprès, brique, tôle
- **couleurs** : #9C8F7A, #B8674A, #D8CDB0
- **publics** : puits
- **métiers** : métayers
- **champs** : canne, potager, maïs
- **bêtes** : poules, mules, porcs
- **habitants** : Famille cadienne de métayers.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V13 The Washerwoman's Place</summary>

- **id** : f12_10
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : case ou maison créole de planches sur piliers, remise, pirogue retournée
- **matériaux** : cyprès, brique, tôle
- **couleurs** : #9C8F7A, #B8674A, #D8CDB0
- **publics** : puits
- **métiers** : métayers
- **champs** : maïs, canne, potager
- **bêtes** : poules, porcs, mules
- **habitants** : Famille italienne maraîchère, bail à l'année.
- **statut** : fermier
- **eau** : puits

</details>

<details><summary>V14 Three Chimneys Place</summary>

- **id** : f12_03
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : case ou maison créole de planches sur piliers, remise, pirogue retournée
- **matériaux** : cyprès, brique, tôle
- **couleurs** : #9C8F7A, #B8674A, #D8CDB0
- **publics** : abreuvoir sur l'eau
- **métiers** : métayers
- **champs** : maïs, patates douces, potager
- **bêtes** : poules, porcs, mules
- **habitants** : Famille noire de métayers coupeurs de canne. Métayer : la moitié de la récolte au propriétaire, les semences et le reste à crédit au magasin.
- **statut** : métayer
- **eau** : eau courante voisine

</details>

## Haut lieu

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| H1 | The Long Oak Walk | O22 | -1328, -3426 | 60 | Vingt-deux chênes verts centenaires en deux rangs, voûte et mousse espagnole, de la levée jusqu'à la maison. Plantés pour mener le visiteur du fleuve à la porte, à l'époque où tout ce travail était celui de gens réduits en esclavage (l'allée Bellerose, déjà construite). | Cardinaux à l'aube, brume au pied des troncs, roulement d'une charrette à midi ; vers 19 h le soleil couchant enfile l'allée, puis les lucioles. | précisé |

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | Bellefontaine Manor | O22 | -1328, -3426 | 60 | La grande maison à galeries et colonnes, peinture écaillée, volets clos à l'étage, garçonnière et dépendances. La richesse venait du sucre et du travail forcé ; en 1926 la famille vit de peu au rez-de-chaussée et la terre est encore travaillée par les descendants de ceux qui l'ont bâtie (habitation Bellerose, déjà construite, rez-de-chaussée visitable). | Une cuisinière noire arrive à 6 h, un vieux jardinier ratisse ; cigales, rocking-chair vide qui grince, une seule lampe le soir. | précisé |
| L2 | Cold Chimney Quarters | L21 | -2750, -2900 | 170 | Une halle de brique au toit crevé, haute cheminée, rouleaux de fonte et file de chaudières, cases et remises autour. Le moulin s'est tu quand la mosaïque a ruiné la canne ; des ouvriers sans moulin logent encore à côté (la sucrerie Bellerose, déjà construite). Repère : la cheminée de la sucrerie. Activité : journées aux champs, jardins. Style : deux rangées de cases identiques face à face sous une halle de brique crevée. | Vautours en ronde l'après-midi, chauves-souris au soir ; poules et lessive devant les maisons habitées. Cuisine : haricots, riz, légumes du jardin ; musique : cantiques et chants de travail ; fête : le réveil religieux d'été ; marché : le magasin de la plantation. | précisé |
| L3 | Long Lot Gardens | L23 | -3000, -3550 | 170 | Hameau de 12 maisons : hameau maraîcher de la côte des Allemands. Repère : le clocher pointu de la chapelle et les rangs au cordeau. Activité : choux, oignons et patates douces pour la ville. Style : maisons blanches en ligne sur le chemin du fleuve, derrière chacune une bande étroite de légumes jusqu'au marais, fumoirs. Bâtiments : chapelle, école, forge, fumoir commun et puits. Petits propriétaires ; des journaliers noirs, logés au bout du chemin, sont payés à la journée. Au bout du chemin, un chêne aux branches traînantes porte une balançoire : c'est le terrain de jeu des enfants. | Clochette des vaches, tonnelier, oies ; odeurs : chou, fumoir, terre du fleuve. Cuisine : choucroute, andouille et saucisse fumée, gâteau au beurre ; musique : accordéon et cuivres, valses ; fête : la fête des saucisses à la fin de l'hiver ; marché : charrettes vers la ville le vendredi. | précisé |
| L4 | Roustabout Landing | Q22 | -43, -3473 | 430 | Un village serré de maisons shotgun en bois au pied de la levée, entrepôts, épicerie et buvette, rues de coquilles et fossés. Dockers, journaliers et pêcheurs, noirs et blancs, y louent à petit prix entre la ville et la canne. Repère : le mât de charge du débarcadère, au-dessus de la levée. Activité : déchargement des bateaux et coupe de la canne. Style : maisons shotgun en rangs parallèles à la levée, vérandas à trois poteaux, rues de coquilles et fossés. | Départs à 5 h vers le port et les champs, enfants et vendeurs le jour, vérandas pleines de 18 h à 22 h ; sirènes des vapeurs toute la nuit. Cuisine : gombo, poisson-chat frit, pain de maïs ; musique : fanfare de cuivres aux enterrements, blues sur les vérandas ; fête : le défilé de la société d'entraide ; marché : samedi matin, sous la halle. | précisé |
| L5 | Sour Gas Derricks | K21 | -3487, -2612 | 70 | Trois derricks de bois de 22 m, balancier qui hoche, réservoirs cerclés, bourbier irisé, baraques de tôle. Une odeur d'oeuf pourri et des bulles dans les mares ont fait forer sous une butte basse. | Grincement régulier du balancier à toute heure ; de 6 h à 18 h, foreurs couverts de boue ; la nuit, lampes en haut des tours. | précisé |
| L6 | The Old Quarters | O22 | -1190, -3330 | 45 | Deux rangées de cases de bois à une cheminée, certaines effondrées, et une stèle. Des femmes et des hommes réduits en esclavage ont vécu ici ; soixante ans après, des familles de coupeurs de canne, presque toutes noires, logent encore dans celles qui tiennent, sans eau à l'intérieur, sur un sol qui appartient à l'habitation. Déjà construit sur la route du fleuve. | Départ aux champs à 5 h, retour à la nuit ; linge, poules, petits jardins de patates douces soignés, une grand-mère qui garde les enfants. Une bougie au pied de la stèle au soir. | précisé |
| L7 | Thibodeaux's Grocery | M22 | -2105, -3065 | 30 | Magasin de planches à galerie, pompe à essence à bras, réclame peinte pour une limonade, rocking-chairs et un cahier de crédit sous le comptoir. Déjà construite sur la route du fleuve : le seul commerce libre entre la ville et les habitations. | Charrettes et rares autos de 6 h à 20 h ; des vieux jouent aux dominos sous la galerie ; le samedi soir, les coupeurs de canne viennent avec leur paie ; lampe du porche la nuit. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Batture Shack | K23 | -3335, -3700 | 20 | Une maisonnette de planches de récupération sur pilotis, côté fleuve, filet rond et nasses. Une famille blanche pauvre vit sur la batture, sur une terre qui n'est à personne, à la merci des crues. | Pêche aux poissons-chats à l'aube, odeur de friture à midi, lampe la nuit. | précisé |
| 2 | Bend Sandbar | N23 | -1650, -3975 | 18 | Croissant de sable du fleuve dans un coude, saules, traces de hérons, vieille yole à demi ensablée, vue sur les navires passant à moins de cent mètres. | Sillage des vapeurs qui vient claquer deux ou trois fois par heure ; des garçons pêchent à la ligne l'après-midi. | précisé |
| 3 | Broke-Down Sedan | M21 | -2095, -2910 | 12 | Une haute auto noire, capot levé, bidon d'eau et manivelle dans l'herbe, fumée légère. Les premières autos partagent la route avec les mules. | Le conducteur en bretelles souffle et s'évente l'après-midi ; un mulet le dépasse. | précisé |
| 4 | Cane Cutters' Chapel | O22 | -1455, -3125 | 25 | Une chapelle de bois blanc à petit clocher, bancs visibles par la porte ouverte, tables dressées sous un chêne. Les familles des champs l'ont bâtie de leurs mains et y tiennent aussi la caisse qui paie le médecin et le cercueil. | Cantiques le dimanche de 10 h à 13 h puis repas partagé, habits soigneusement repassés ; en semaine, une femme balaie à 8 h. | précisé |
| 5 | Cane Turnrow | M22 | -2385, -3415 | 20 | Un passage étroit entre deux murs de canne plus hauts qu'un homme, une houe et une cruche à l'ombre, des taches de tiges jaunies et rabougries. La mosaïque, une maladie de la canne, ruine les récoltes de ces années. | Hommes et femmes qui sarclent à la journée de 6 h à 18 h, pour un salaire de misère ; chants qui se répondent, froissement continu, faucons au-dessus. | précisé |
| 6 | Coulee Washhouse | M22 | -2270, -3095 | 15 | Des chaudrons noirs sur trois pierres, planches à laver, draps blancs sur des cordes entre deux chênes. Des femmes des cases lavent le linge de la grande maison et le leur, à l'eau de pluie et de coulée. | Le lundi de 6 h à la nuit : battoirs, chansons, vapeur de savon, petits qui jouent entre les draps. | précisé |
| 7 | Cypress Flume | K21 | -3180, -2586 | 20 | Auge de planches sur chevalets franchissant un creux, fuites en rideau, mousse verte et abreuvoir improvisé dessous. L'eau du canal doit rester à niveau jusqu'aux champs. | Ruissellement continu ; libellules ; des enfants se douchent sous les fuites l'après-midi. | précisé |
| 8 | Elixir Man's Wagon | M21 | -2495, -2548 | 12 | Roulotte peinte en rouge et or à estrade rabattable, rangées de fioles, banjo accroché, mule qui broute. Les vendeurs de remèdes font la tournée des carrefours. | De 16 h à 20 h, boniment et banjo devant quelques curieux ; le matin, l'homme remplit ses fioles à un tonneau. | précisé |
| 9 | Field Bell | N22 | -1530, -3300 | 10 | Une cloche sur un haut poteau à côté d'un chemin, corde coupée court. Elle réglait autrefois les journées de gens asservis ; les métayers l'ont laissée muette. | Aucun son ; un moqueur perché dessus, ombre longue au soir. | précisé |
| 10 | Fig and Melon Stand | Q22 | -485, -3285 | 12 | Une planche sur deux barils sous une toile : pastèques, figues, bocaux, boîte à pièces sans personne. Les familles vendent aux passants de la route. | Un enfant garde l'étal de 9 h à 17 h ; guêpes, roues de charrette. | précisé |
| 11 | Giant Drift Tree | Q24 | -262, -4442 | 18 | Arbre entier venu de très loin, racines dressées à 5 m, échoué sur le sable du fleuve parmi des planches et une porte peinte. Chaque crue apporte son lot. | Des enfants y grimpent ; un glaneur scie du bois de chauffe le matin ; tortues au soleil. | précisé |
| 12 | High Water Watch Box | Q23 | -418, -3788 | 12 | Une guérite de planches, une échelle graduée plantée dans l'eau, une lanterne et un registre. En saison de crue, on veille la digue nuit et jour. | En été, un seul homme relève la cote à 8 h ; le reste du temps, hirondelles sous le toit. | précisé |
| 13 | Levee Camp | Q23 | -450, -3695 | 30 | Des rangs de tentes rapiécées, mules au piquet, pelles à traîneau et terre fraîche sur la levée. Des terrassiers, des Noirs pour la plupart, la rehaussent pour le compte d'un entrepreneur, à la journée, et vivent sur place avec peu. | Attelages de l'aube à la nuit, contremaître à cheval, chant de travail qui règle les gestes ; le soir, marmite, harmonica et des femmes qui lavent les chemises. | précisé |
| 14 | Levee Crown View | O23 | -1030, -3965 | 25 | Au sommet de la digue : d'un côté la canne, de l'autre le Mississippi et ses vapeurs. Déjà construit ; la levée protège toute la côte des crues. | Vent constant, sirène d'un vapeur, vaches sur le talus ; couchant rouge vers 19 h. | précisé |
| 15 | Martin Gourds | M23 | -2400, -3575 | 12 | Un mât portant une grappe de calebasses percées, occupées par des hirondelles pourprées. On les loge contre les moustiques et pour protéger la volaille. | Gazouillis dès l'aube, ballet au couchant. | précisé |
| 16 | Mule Lot | N22 | -2000, -3200 | 30 | Une pâture close de clôtures blanches, une dizaine de mules, abri de planches et tas de fourrage. Elles font tout le travail des champs. | Elles rentrent vers 18 h en secouant leurs chaînes ; hérons à leurs pieds, braiments à l'aube. | précisé |
| 17 | Octagon Pigeonnier | O23 | -1190, -3505 | 15 | Une tour de bois blanc à huit pans et toit pointu, lucarnes pleines de pigeons, près de la grande maison. Les habitations en tiraient leur table. | Roucoulements à l'aube et au soir, envols quand la cloche sonne. | précisé |
| 18 | Parish Schoolhouse | N22 | -1925, -3060 | 25 | Une seule salle de planches sur piles, bancs sans pupitres, pompe à eau et balançoire à une corde. Les enfants des environs s'y serrent quelques mois par an ; à la saison de la coupe, les plus grands sont aux champs. | Vacances d'été : deux enfants sur la balançoire l'après-midi, l'institutrice qui aère et donne une leçon de lecture à des adultes le soir. | précisé |
| 19 | Pecan Rows | P22 | -810, -3210 | 30 | Des pacaniers en lignes, herbe haute, échelles et gaules appuyées, noix encore vertes. Le verger double le revenu de la canne. | Geais et écureuils tout le jour, mule qui broute à l'ombre ; la récolte attend l'automne. | précisé |
| 20 | Plantation Store | N22 | -1770, -3070 | 15 | Une boutique de planches près de la route : farine, lard, mélasse, chaussures, et sur le comptoir le gros registre des dettes. Les ouvriers des champs y sont payés en partie à crédit et repartent souvent devant encore quelque chose. | Ouvert à l'aube et à la nuit ; le samedi, longue file silencieuse, un commis qui lit les comptes à voix haute, des enfants qui attendent dehors. | précisé |
| 21 | Railroad Tank | Q21 | -205, -2620 | 20 | Un réservoir de bois sur pieds près d'un sentier, bec relevé, gouttes et mousse. Les trains de la boucle y refont de l'eau. | Halte d'un train deux ou trois fois par jour, sifflet ; hirondelles le reste du temps. | précisé |
| 22 | River Road Cemetery | P22 | -975, -3225 | 25 | Des caveaux blancs serrés derrière une grille, pots de fleurs et couronnes de perles. Déjà construit ; les morts reposent au-dessus du sol, hors de l'eau. | Une famille vient blanchir un caveau le samedi matin ; cigales, silence, on se découvre en passant. | précisé |
| 23 | Riverside Brick Kiln | K23 | -3020, -3910 | 30 | Un four de brique en meule, moules de bois, rangées de briques crues sous des abris de palmes. Le limon de la batture donne la terre. | Mouleurs de 6 h à 11 h, fumée du four jour et nuit, mule au malaxeur. | précisé |
| 24 | Shearing Shed | M21 | -2118, -2721 | 22 | Long hangar ouvert à claires-voies, balles de laine cousues, parcs à moutons, forces pendues. Au printemps une équipe ambulante tond les troupeaux. | De 7 h à 16 h, bêlements, claquement des forces, chiens ; le soir, toisons au frais et personne. | précisé |
| 25 | Skiff Ferry Stage | N23 | -1505, -3915 | 20 | Un ponton de madriers sur pieux, lanterne, chaîne et banc, le bac qui accoste en biais. Déjà construit ; aucun pont ne franchit le fleuve. | Traversées de 6 h à 21 h, cloche à chaque départ ; chalands, mouettes, eau brune qui tourbillonne. | précisé |
| 26 | Sternwheeler Landing | M23 | -2470, -3895 | 30 | Un appontement de bois, des barils de mélasse, une boîte à fret et une perche à fanion que l'on hisse pour arrêter le bateau. Le fleuve reste la grande route des habitations. | Le vapeur passe deux fois par jour avec son orgue ; des rouleurs chargent les barils au pas de course en chantant, payés à l'escale, puis tout retombe. | précisé |
| 27 | Sugar Kettle Trough | L22 | -2612, -3065 | 12 | Une immense cuve de fonte ronde posée dans l'herbe, pleine d'eau verte, où boivent les mules. Elle vient d'une vieille sucrerie. | Mules à midi et au soir, rainettes dedans la nuit. | précisé |
| 28 | Syrup Mill | M22 | -2385, -3250 | 20 | Trois rouleaux de fer au bout d'une longue perche à mule, bac de bois et longue cuve sur foyer de brique, sous un toit. Chaque famille fait son sirop à la saison de la coupe. | Au repos en été : poules dans la cendre, mule au pré ; on y repeint la perche le matin. | précisé |
| 29 | Tick Dip | L22 | -2885, -3100 | 20 | Une fosse de béton étroite entre deux couloirs de barrières, sol blanchi et seaux de produit. Les bêtes doivent y passer : la fièvre du bétail l'exige. | Meuglements le matin des jours de bain, vacher qui compte ; vide et sec le reste du temps. | précisé |
| 30 | Wheelwright's Forge | L22 | -2910, -3290 | 20 | Hangar ouvert, soufflet, enclume, roues de charrette appuyées et fers à mule accrochés. Le charron, un homme noir dont le père forgeait déjà sur l'habitation, est à son compte et toute la côte vient à lui. | Coups de marteau de 7 h à 12 h et de 15 h à 18 h, mules qui attendent, étincelles. | précisé |
| 31 | Willow Batture | K23 | -3200, -3780 | 30 | Entre la levée et l'eau, un bois de saules les pieds dans le limon, bois flotté amassé et un feu éteint. Le fleuve y dépose tout ce qu'il charrie. | Hérons à l'aube, gamins qui ramassent le bois le matin, grenouilles la nuit. | précisé |

## Blocs

<details><summary>28 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux | Eaux |
|---|---|---|---|---|---|
| K21 | jouable | 13 à 17 | 100 % | campagne 71 %, prairies 27 % |  |
| L21 | jouable | 12 à 22 | 100 % | campagne 40 %, prairies 53 %, champs 7 % |  |
| M21 | jouable | 12 à 30 | 100 % | campagne 16 %, prairies 60 %, champs 24 % |  |
| N21 | jouable | 13 à 30 | 100 % | campagne 38 %, prairies 42 %, champs 20 % |  |
| O21 | jouable | 12 à 20 | 100 % | campagne 90 %, champs 7 % |  |
| P21 | jouable | 11 à 20 | 100 % | campagne 59 %, champs 41 % |  |
| Q21 | jouable | 11 à 18 | 100 % | campagne 92 %, champs 8 % |  |
| K22 | jouable | 8 à 15 | 100 % | campagne 78 %, champs 22 % |  |
| L22 | jouable | 11 à 13 | 100 % | campagne 19 %, champs 81 % |  |
| M22 | jouable | 10 à 13 | 100 % | champs 97 % |  |
| N22 | jouable | 10 à 14 | 100 % | champs 97 % |  |
| O22 | jouable | 9 à 13 | 100 % | campagne 36 %, champs 64 % |  |
| P22 | jouable | 7 à 12 | 100 % | campagne 25 %, champs 75 % |  |
| Q22 | jouable | 3 à 12 | 100 % | campagne 58 %, champs 42 % |  |
| K23 | jouable | -5 à 11 | 88 % | campagne 40 %, plage 27 %, champs 31 % | mer 12 % |
| L23 | jouable | 1 à 12 | 100 % | plage 6 %, champs 94 % |  |
| M23 | jouable | -6 à 11 | 96 % | plage 16 %, champs 84 % | fleuve 4 % |
| N23 | jouable | -6 à 11 | 96 % | plage 16 %, champs 84 % | fleuve 4 % |
| O23 | jouable | 1 à 10 | 100 % | campagne 24 %, champs 71 % |  |
| P23 | jouable | -11 à 9 | 92 % | plage 12 %, champs 85 % | fleuve 8 % |
| Q23 | jouable | -17 à 7 | 44 % | campagne 28 %, plage 47 %, champs 25 % | fleuve 56 % |
| K24 | jouable | -17 à 1 | 5 % | delta 34 %, plage 56 %, champs 10 % | fleuve 95 % |
| L24 | jouable | -17 à 2 | 7 % | plage 99 % | fleuve 93 % |
| M24 | jouable | -17 à 1 | 0 % | plage 100 % | fleuve 100 % |
| N24 | jouable | -17 à 1 | 1 % | plage 100 % | fleuve 99 % |
| O24 | jouable | -17 à 2 | 13 % | plage 99 % | fleuve 87 % |
| P24 | jouable | -17 à 2 | 4 % | plage 100 % | fleuve 96 % |
| Q24 | jouable | -17 à 5 | 23 % | campagne 16 %, plage 84 % | fleuve 77 % |

</details>
