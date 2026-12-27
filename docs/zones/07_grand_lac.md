# 7. Grand lac

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Grand lac](cartes/07_grand_lac.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m.

## Fiche

| | |
|---|---|
| Rectangle | blocs P13 à T16, soit 2,5 x 2 km ; x de -1000 à 1500, y de -500 à 1500 (mètres de la carte) |
| Surface | 5,0 km², dont 2,5 de terre |
| Altitude | de 16 à 365 m |
| Milieux naturels (sur terre) | lac 57 %, campagne 17 %, monts 12 %, pins 11 %, gorges 3 % |
| Chemins | sentier 5,0 km, route 3,7 km, chemin de terre 2,8 km, voie ferrée 2,2 km |
| Habitat | 5 fermes |
| Points d'intérêt | 15 |
| Contenu dans Unreal | relief et formes provisoires |
| Migration | à faire |
| Fiche | `monde/zones/07_grand_lac/zone.json` |

## Voisines

| Zone | Limite commune | Fondu (m) | Ce qui change |
|---|---|---|---|
| [Monts de la Brume](04_monts_de_la_brume.md) | 2,5 km | 600 | collines boisées ; brume du matin |
| [Gorges](05_gorges.md) | 2,0 km | 500 | saules puis garrigue |
| [Pinèdes et tourbières](08_pinedes_et_tourbieres.md) | 2,0 km | 600 | rives boisées puis landes et pins |
| [Bayou](10_bayou.md) | 1,5 km | 700 | la terre s'abaisse, mares, premiers cyprès ; chaleur moite |
| [Prairies fleuries](09_prairies_fleuries.md) | 1,0 km | 600 | rives boisées puis herbages ; brume d'aube |

## Ambiance

- **Saison** : été
- **Plus beau moment** : l'aube : lac miroir et nappes de brume
- **Haut lieu** : L'île aux ruines, atteinte en barque
- **Flore** : saules pleureurs, bouleaux, nénuphars
- **Faune** : orignaux, huards, balbuzards, castors, orignal, tortue d'eau, libellule, canard colvert, canard carolin, grèbe à bec bigarré, cerf de Virginie, rat musqué, loutre de rivière, vison, raton laveur, pygargue à tête blanche, grand héron, butor d'Amérique, carouge à épaulettes et quiscale, martin-pêcheur d'Amérique, hirondelles, cormoran, foulque et gallinule, bernaches du Canada, sternes, chauve-souris brune et rousse, achigan (black-bass), brochet, perchaude et crapets, barbue et poisson-chat, carpe, esturgeon, ouaouaron, grenouilles vertes et léopard, couleuvres d'eau, tortue serpentine, écrevisses, éphémères, moustiques, lucioles, abeilles et bourdons, moutons, chats, chiens
- **État de la fiche** : ébauche

### Sol

- **relief** : berges de 0,2 à 1 m, petites falaises au nord, bosses de racines
- **mouillure** : rives trempées sur 2 m ; rosée abondante à l'aube
- **transitions** : vers le bayou : la terre s'abaisse, mares, premiers cyprès ; vers les gorges : saules puis roche sèche

*matières*

| Matière | Part (%) | Couleur | Texture | Où |
|---|---|---|---|---|
| herbe grasse de rive | 45 | #5C8A3E | montagne:aerial_grass_rock (vert) | berges et clairières |
| sous-bois de feuilles | 25 | #6A5436 | montagne:forest_leaves_02 | bois de rive |
| sable et graviers de grève | 15 | #B8A482 | montagne:dry_river_pebbles ; bayou:damp_sand | anses |
| vase et racines | 10 | #4A3E2C | bayou:brown_mud_leaves_01 | roselières |
| vieilles dalles des ruines | 5 | #9A9284 | montagne:rustic_stone_wall ; ville:stone_pavers | île aux ruines |

### Arbres

| Espèce | Nom latin | Hauteur (m) | Tronc (cm) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| saule pleureur ou noir | Salix nigra | 6 à 18 | 30 à 100 | 40 à 200 | #8EA84A, #A8B656 | carte:saule ; M:saule pleureur à rameaux tombants | à moins de 25 m de l'eau |
| bouleau | Betula nigra, B. papyrifera | 8 à 16 | 10 à 35 | 40 à 120 | #7AA040, #D8D2C4 | montagne:mt_feuillu_b (vert) | rives et lisières |
| chêne blanc et érable | Quercus alba, Acer saccharinum | 12 à 22 | 25 à 90 | 80 à 180 | #4E7A34, #6A903C | montagne:mt_feuillu_a/c (verts) | bois |
| aulne | Alnus serrulata | 3 à 7 |  | 100 à 400 | #4A6A34 | bayou:fe13 ; M:aulne | queues d'anse |
| grand pin isolé | Pinus strobus | 15 à 30 | 50 à 110 | 2 à 15 | #2E5038 | montagne:mt_pin (agrandi) | caps et île |

### Arbustes

| Espèce | Nom latin | Hauteur (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|
| céphalanthe (bois-bouton) | Cephalanthus occidentalis | 1 à 3 | 50 à 400 | #5A7A3A, #F2EEE0 | bayou:fe11 ; M:céphalanthe à boules blanches | pieds dans l'eau |
| cornouiller et sureau | Cornus sericea, Sambucus | 1 à 3 | 100 à 500 | #4C7234, #F0ECD8 | montagne:mt_arbuste_a/b | lisières |

### Herbes et fleurs

| Espèce | Nom latin | Hauteur (m) | Touffes (m)2 | Couvert (%) | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| quenouille et jonc | Typha, Schoenoplectus | 1 à 2,5 | 6 | 70 | #6E8A3C, #7A4A24 | bayou:roseaux0-2 | anses peu profondes |
| iris versicolore | Iris versicolor | 0,4 à 0,8 | 2 | 20 | #6A5CC0 | bayou:iris0-2 | bord de l'eau |
| prairie de rive | Calamagrostis, Carex | 0,2 à 0,6 | 10 | 70 | #7AA048 | montagne:mt_herbe_pre, mt_touffe | clairières |
| nénuphar jaune et blanc | Nuphar, Nymphaea | 0 à 0,1 | 3 | 40 | #4E8A40, #F4F0E0, #E8C828 | bayou:nenuphar0-6 ; M:nénuphar jaune | eau calme de moins de 2 m, jusqu'à 30 m des rives |
| potamot sous l'eau | Potamogeton | 0,5 à 1,5 | 2 | 15 | #5A6A30 | M:herbier immergé | hauts-fonds |

### Litière et bois mort

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| troncs tombés dans l'eau | 3 à 12 | 4 à 12 | #6A5A44 | montagne:mt_tronc ; bayou:dead_tree_trunk_02 | rives boisées, perchoirs de tortues |
| souches et racines lavées | 0,5 à 2,5 | 5 à 30 | #7A6A50 | montagne:mt_souche, mt_racine ; bayou:root_cluster_01 | grèves |
| feuilles et brindilles | 0,03 à 0,2 | 3000 à 10000 | #8A6A34 | montagne:mt_feuilles_mortes (peu) | sous-bois |
| colonnes et pierres tombées | 0,4 à 3 | 40 à 200 | #B0A690 | carte:temple ; M:ruines détaillées (colonnes, marches, voûte) | île aux ruines seulement |

### Rochers

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| blocs arrondis | 0,4 à 3 | 8 à 40 | #827C70 | montagne:mt_roc_*, mt_bloc | caps et grèves |
| galets | 0,05 à 0,25 | 3000 à 20000 | #968E7E | montagne:mt_galet | grèves |

### Eau

| Type | Couleur | Voit jusqu a (m) | Profondeur (m) | Mouvement | Rives |
|---|---|---|---|---|---|
| lac | #42968E près des bords, #0C3E5C au large | 3 | 1 à 40 | miroir à l'aube, clapot de 5 à 20 cm l'après-midi ; rames et sillage | roselières, saules, grèves ; reflets nets |

### Vent

- **direction** : ouest
- **moyenne (m)s** : 1 à 5
- **rafales (m)s** : 8 à 12
- **selon l heure** : calme complet de la nuit à 9 h, brise de lac l'après-midi
- **effets** : rides en plaques, saules qui ondulent, quenouilles qui frottent

### Météo

- **température (°C)** : aube : 17 à 20 ; après-midi : 27 à 32
- **temps (%)** : dégagé : 45 ; nuageux : 25 ; couvert : 5 ; pluie : 5 ; orage : 10 ; brume : 10
- **brume** : nappes sur l'eau de 5 h à 8 h (visibilité 50 à 300 m), dissipées par le soleil
- **pluie neige** : orages d'été brefs
- **particules** : éphémères en nuages au soir, pollen
- **lumière** : aube rose et lac miroir (haut lieu), soir doré

### Sons

| Son | Genre | Heures | Portée (m) | Cadence | Fichier |
|---|---|---|---|---|---|
| clapot de rive | localisé | 0-24 | 40 | boucle | bayou:bayou_clapotis_0 |
| plongeon huard | ponctuel | 18-8 | 1500 | toutes les 1 à 5 min | M:huard |
| grenouilles | fond | 19-5 |  | boucle | bayou:bayou_grenouilles_0 |
| insectes d'été | fond | 10-20 |  | boucle | synthese:fond_insectes_jour |
| balbuzard qui siffle | ponctuel | 8-19 | 300 | toutes les 2 à 6 min | M:balbuzard |
| saut de poisson | ponctuel | 0-24, surtout aube et soir | 50 | toutes les 5 à 30 s | bayou:bayou_plouf_0-2 |
| coups de rame | ponctuel | quand on rame | 20 | à chaque coup | bayou:bayou_rame_0-2 |
| oiseaux chanteurs de rive | ponctuel | 5-10 et 17-20 | 80 | toutes les 8 à 30 s | bayou:bayou_cardinal_0 ; M:carouge à épaulettes |

### Comportement des bêtes

| Espèce | Nom latin | Classe | Domestique | Effectif | Groupe | Heures | Saison | Habitat | Comportement | Reaction joueur | Sons | Chasse | Dangerosite | Modèle | Liberte de jeu | Espece locale | A verifier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| orignal | Alces alces | mammifère | non | 2 à 4 sur la zone | seul ou mère et petit | aube et soir | été : présent | anses à nénuphars | dans l'eau jusqu'au ventre, broute la tête sous l'eau | distance (m) : 40 ; type : menace ; action : relève la tête ruisselante, sort lentement ; si provoque : blessé ou acculé : fait face et peut frapper | grognements, éclaboussures | viande, peau, bois | moyenne | carte:orignaux (silhouette) ; M:orignal animé | très au sud de son aire | cerf de Virginie, qui vient brouter les nénuphars dans l'eau |  |
| huard | Gavia immer | oiseau | non | 2 à 4 couples | couple | 0-24 | été : présent | eau libre | plonge 30 à 60 s, ressurgit loin | distance (m) : 20 ; type : fuit ; action : plonge | long appel plaintif, rire | viande (peu) | nulle | M:huard | ne niche que dans le Nord : hiverne seulement dans le Sud | grèbe à bec bigarré |  |
| balbuzard | Pandion haliaetus | oiseau | non | 3 à 5 | seul | 7-19 | été : présent | cimes mortes, île | vol sur place puis plongeon | distance (m) : 25 ; type : fuit ; action : s'envole | sifflements | plumes | nulle | bayou:pygargue (teintes) ; bayou:buse (balbuzard) |  |  |  |
| castor | Castor canadensis | mammifère | non | 2 à 3 huttes | famille | soir à aube | été : présent | anses | tire des branches, claque la queue | distance (m) : 25 ; type : fuit ; action : claque et plonge | claquement de queue, grignotement | fourrure, viande | nulle | M:castor |  |  |  |
| tortue d'eau | Trachemys, Chrysemys | reptile | non | 10 à 40 par ha de rive | en file sur les troncs | 9-17 | été : présent | troncs échoués | se chauffe | distance (m) : 8 ; type : fuit ; action : plouf en chaîne | plouf | viande, carapace | nulle | bayou:tortue |  |  |  |
| libellule | Anax junius | insecte | non | 20 à 100 en vue | seules ou en tandem | 9-18 | été : présent | roselières | vol saccadé, se pose sur la barque | distance (m) : 1 ; type : fuit ; action : s'écarte | cliquetis d'ailes | rien | nulle | bayou:libellule |  |  |  |
| canard colvert | Anas platyrhynchos | oiseau | non | 30 à 80 | bandes de 3 à 15 | 6-19 | été : présent | anses | barbotent, basculent | distance (m) : 15 ; type : fuit ; action : envol bruyant à 8 m | coin-coin | viande, plumes | nulle | bayou:colvert, carolin |  |  |  |
| canard carolin | Aix sponsa | oiseau | non | 10 à 30 | couples | 6-19 | été : présent | anses boisées | nage entre les troncs, niche dans les creux | distance (m) : 15 ; type : fuit ; action : envol en criant | ouou-îk | viande, plumes | nulle | bayou:carolin |  |  |  |
| grèbe à bec bigarré | Podilymbus podiceps | oiseau | non | 10 à 20 | seul | 0-24 | été : présent | roselières | s'enfonce comme un sous-marin | distance (m) : 15 ; type : fuit ; action : coule sans bruit | hennissement roulé | rien | nulle | bayou:carolin (brun, petit) |  |  |  |
| cerf de Virginie | Odocoileus virginianus | mammifère | non | 5 à 12 par km2 | biches en groupe de 2 à 5, mâle seul | aube et soir | été : faons tachetés, bois en velours | anses et bois de rive | broute, boit, se couche à midi | distance (m) : 25 ; type : fuit ; action : queue blanche levée, bonds | souffle d'alarme | viande, peau, bois | faible | bayou:cerf, biche |  |  |  |
| rat musqué | Ondatra zibethicus | mammifère | non | 1 pour 3 ha de rive | seul ou famille en hutte | aube et soir | été : présent | massettes | nage en sillage, huttes d'herbes | distance (m) : 10 ; type : fuit ; action : plonge | petits cris, plouf | fourrure (première du commerce louisianais), viande | nulle | M:rat musqué |  |  |  |
| loutre de rivière | Lontra canadensis | mammifère | non | 1 à 3 familles | famille de 2 à 5 | aube et soir | été : présent | île et anses | glissades, plongeons, poisson mangé sur un rocher | distance (m) : 20 ; type : fuit ; action : têtes dressées, puis plongent | sifflements, gazouillis | fourrure de prix | faible | bayou:loutre |  |  |  |
| vison | Neogale vison | mammifère | non | 1 par 500 m de rive | seul | aube, soir, nuit | été : présent | berges | longe la berge, plonge | distance (m) : 10 ; type : fuit ; action : se glisse à l'eau | cris aigus | fourrure de prix | nulle | bayou:vison |  |  |  |
| raton laveur | Procyon lotor | mammifère | non | 3 à 8 par km2 | seul ou mère et jeunes | soir et nuit | été : présent | berges | fouille l'eau et les déchets | distance (m) : 8 ; type : fuit ; action : grimpe ou file | chuintements, cris de dispute | viande, fourrure | faible | bayou:raton |  |  |  |
| pygargue à tête blanche | Haliaeetus leucocephalus | oiseau | non | 1 couple | seul ou couple | 8-17 | été : présent | île aux ruines | perché sur une cime morte, pique sur les poissons | distance (m) : 25 ; type : fuit ; action : s'envole lourdement | ricanement grêle | plumes | nulle | bayou:pygargue |  |  |  |
| grand héron | Ardea herodias | oiseau | non | 5 à 12 | seul | 6-19 | été : présent | roselières | guette immobile, pique | distance (m) : 16 ; type : fuit ; action : s'envole au ras de l'eau | frahnk rauque | rien | nulle | bayou:heron_guet |  |  |  |
| butor d'Amérique | Botaurus lentiginosus | oiseau | non | 2 à 5 | seul | aube et soir | été : présent | massettes | bec au ciel, se confond avec les massettes | distance (m) : 8 ; type : fuit ; action : se fige puis s'envole | pompe sourde et caverneuse | viande | nulle | bayou:heron_guet (brun) |  |  |  |
| carouge à épaulettes et quiscale | Agelaius phoeniceus, Quiscalus | oiseau | non | 100 à 300 | nuées | 6-19 | été : présent | massettes | chantent sur les massettes, nuées au soir | distance (m) : 10 ; type : fuit ; action : nuée qui se lève et se repose | conk-la-rî, grincements | rien (ennemi du riz) | nulle | bayou:carouge |  |  |  |
| martin-pêcheur d'Amérique | Megaceryle alcyon | oiseau | non | 3 à 6 | seul | 6-19 | été : présent | rives | vol sur place puis plongeon | distance (m) : 15 ; type : fuit ; action : file en crécelle | longue crécelle | rien | nulle | bayou:martin_pecheur |  |  |  |
| hirondelles | Hirundo, Petrochelidon, Tachycineta | oiseau | non | 50 à 200 | vols de 10 à 100 | 6-19 | été : présent | ras de l'eau | rasent l'eau et l'herbe, nids de boue | distance (m) : 3 ; type : ignore ; action : passent à frôler | gazouillis | rien | nulle | bayou:hirondelle |  |  |  |
| cormoran | Nannopterum auritum, Urile pelagicus | oiseau | non | 10 à 40 | petits groupes | 6-19 | été : présent | bois mort | sèche ses ailes ouvertes sur un pieu | distance (m) : 15 ; type : fuit ; action : court sur l'eau puis vole | grognements | rien | nulle | bayou:cormoran |  |  |  |
| foulque et gallinule | Fulica americana, Gallinula | oiseau | non | 30 à 100 | bandes | 6-19 | été : présent | eau calme | hochent la tête en nageant | distance (m) : 12 ; type : fuit ; action : courent sur l'eau | klaxons brefs | viande (poule d'eau) | nulle | bayou:gallinule |  |  |  |
| bernaches du Canada | Branta canadensis | oiseau | non | vols de 30 | vols en V de 20 à 200 | 5-20 | été : quelques nicheurs restés | en passage | migrent très haut, se posent au crépuscule | distance (m) : 40 ; type : fuit ; action : envol collectif | cacardements au loin | viande, duvet | nulle | M:oie |  |  |  |
| sternes | Thalasseus, Sterna | oiseau | non | 10 à 30 | bandes de 10 à 200 | 6-19 | été : présent | île | plongent tête la première | distance (m) : 12 ; type : fuit ; action : se lèvent et se reposent plus loin | kîrr aigres | rien (œufs braconnés) | nulle | M:sterne et bec-en-ciseaux |  |  |  |
| chauve-souris brune et rousse | Eptesicus fuscus, Lasiurus borealis | mammifère | non | dizaines au crépuscule | seules ou petits groupes | crépuscule et nuit | été : présent | sur l'eau | chassent au-dessus de l'eau et des clairières | distance (m) : 0 ; type : ignore ; action : indifférentes | clics à peine audibles | rien | nulle | bayou:chauve_souris |  |  |  |
| achigan (black-bass) | Micropterus | poisson | non | commun | seuls | 6-20 | été : présent | herbiers | chasse sous les souches, saute | distance (m) : 3 ; type : fuit ; action : file | sauts | pêche : chair | nulle | bayou:crapet (allongé) |  |  |  |
| brochet | Esox | poisson | non | quelques-uns | seul | 6-19 | été : présent | herbiers | immobile dans les herbes | distance (m) : 3 ; type : fuit ; action : trait | remous | pêche : chair | faible | bayou:lepisoste (teintes) |  |  |  |
| perchaude et crapets | Perca, Lepomis, Pomoxis | poisson | non | bancs | bancs | 6-20 | été : présent | pontons | autour des pontons et des troncs | distance (m) : 2 ; type : fuit ; action : s'écartent | petits sauts | pêche : friture | nulle | bayou:crapet |  |  |  |
| barbue et poisson-chat | Ictalurus, Ameiurus, Pylodictis | poisson | non | commune | seuls | nuit | été : présent | fond | au fond, parfois énorme dans le fleuve | distance (m) : 2 ; type : fuit ; action : se renvasent | clapot | pêche : chair | faible | bayou:poisson_chat |  |  |  |
| carpe | Cyprinus carpio | poisson | non | bancs | petits bancs | 0-24 | été : présent | hauts-fonds | soulève la vase | distance (m) : 3 ; type : fuit ; action : remous | gros plouf | pêche : chair | nulle | bayou:poisson (doré) |  |  | introduite vers 1880 |
| esturgeon | Acipenser | poisson | non | très rare | seul | 0-24 | été : présent | fosses | rare, saute hors de l'eau | distance (m) : 10 ; type : fuit ; action : disparaît | claque énorme à la retombée | pêche : chair, caviar | faible | M:esturgeon |  |  |  |
| ouaouaron | Lithobates catesbeianus | amphibien | non | 10 à 40 par ha de rive | seuls | soir et nuit | été : présent | roseaux | gonfle la gorge, saute | distance (m) : 3 ; type : fuit ; action : plouf avec un cri | jug-o-rum grave | cuisses (vendues au marché) | nulle | bayou:ouaouaron |  |  |  |
| grenouilles vertes et léopard | Lithobates clamitans, L. sphenocephalus | amphibien | non | 50 à 100 par ha | chœurs | soir et nuit | été : présent | rives | au bord de l'eau | distance (m) : 2 ; type : fuit ; action : plouf | claquements de banjo | cuisses | nulle | bayou:ouaouaron (petit) |  |  |  |
| couleuvres d'eau | Nerodia | reptile | non | 1 à 2 par ha de berge | seules | 9-18 | été : présent | souches | nagent en S, au soleil sur les racines | distance (m) : 4 ; type : fuit ; action : plongent | clapotis | rien | faible | bayou:couleuvre |  |  |  |
| tortue serpentine | Chelydra serpentina | reptile | non | rare | seule | 0-24 | été : présent | vase | tapie dans la vase, traverse les chemins | distance (m) : 3 ; type : menace ; action : tend le cou et mord ; si provoque : blessé ou acculé : fait face et peut frapper | sifflement | viande (soupe) | moyenne | bayou:tortue (teintes) |  |  |  |
| écrevisses | Procambarus, Cambarus, Pacifastacus | autre | non | commune | colonies | soir et nuit | été : présent | berges | cheminées de boue dans les fossés | distance (m) : 1 ; type : menace ; action : pinces levées puis recul | clapotis | pêche : chair (cuisses d'un repas louisianais) | nulle | bayou:ecrevisse |  |  |  |
| éphémères | Hexagenia | insecte | non | nuées au soir | nuées d'éclosion | soir | été : présent | surface | neige d'insectes au-dessus de l'eau, les poissons gobent | distance (m) : 0 ; type : ignore ; action : aucune | friselis des gobages | appât de pêche | nulle | bayou:ephemere |  |  |  |
| moustiques | Aedes, Anopheles, Culex | insecte | non | nuées | nuages | soir et aube surtout | été : présent | rives | tournent autour de la tête et des lampes | distance (m) : 0 ; type : attaque ; action : piquent ; la moustiquaire et la fumée les éloignent | zonzon aigu | rien | faible | bayou:moustique (particules) |  |  |  |
| lucioles | Photinus, Photuris | insecte | non | centaines | essaims | 20-23 | été : présent | rives le soir | clignotent au-dessus des fossés | distance (m) : 1 ; type : fuit ; action : s'écartent | muettes | rien | nulle | bayou:lucioles |  |  |  |
| abeilles et bourdons | Apis, Bombus | insecte | non | quelques essaims | essaims et ruches | 9-18 | été : présent | ruines fleuries | butinent, ruches des fermes | distance (m) : 1 ; type : ignore ; action : piquent si on renverse la ruche | bourdonnement | miel, cire | faible | bayou:abeille |  |  |  |
| moutons | Ovis aries | mammifère | oui | 10 à 30 | troupeau de 30 à 300 | 6-20 | été : présent | pâturant les ruines du fort | paissent serrés, chien et berger | distance (m) : 8 ; type : fuit ; action : le troupeau s'écarte | bêlements, sonnailles | bête d'un habitant | nulle | M:mouton |  |  |  |
| chats | Felis catus | mammifère | oui | 1 à 3 | seuls | 0-24 | été : présent | cabanes de pêcheurs | dorment, se toilettent, chassent les rats | distance (m) : 3 ; type : fuit ; action : s'éloignent ou se laissent caresser | miaulements, ronronnement | rien (animal de compagnie) | nulle | animaux:chat |  |  |  |
| chiens | Canis familiaris | mammifère | oui | 1 à 3 | seuls ou avec quelqu'un | 0-24 | été : présent | cabanes de pêcheurs | trottent, dorment à l'ombre | distance (m) : 4 ; type : approche ; action : viennent flairer, aboient | aboiements | rien (animal de compagnie) | faible | animaux:shiba, labrador ; bayou:chien |  |  |  |

### Chemins

- **chemin de terre** : matière : terre et gravier, ombragé de saules ; couleur : #A08262 ; largeur (m) : 3 ; bords : herbe, talus vers la rive
- **sentier** : matière : sentier de berge en terre ferme, planches aux endroits noyés ; couleur : #B69870 ; largeur (m) : 0,9 ; bords : joncs, saules
- **sente** : matière : coulée de pêcheur entre les roseaux ; couleur : #8E7452 ; largeur (m) : 0,35 ; bords : roseaux de 2 m
- **ouvrages** : pontons de planches de 5 à 20 m, bac à câble ou barque vers l'île (M: bac à câble), petits ponts sur les ruisseaux
- **reperes** : piquets d'amarrage, barques retournées

## Villages et fermes

| N° | Nom | Rang | Bloc | X, y | Maisons |
|---|---|---|---|---|---|
| V1 | Blue Heron Place | ferme | S16 | 602, -45 | 1 |
| V2 | Hoopnet Place | ferme | R16 | 78, -377 | 1 |
| V3 | Rushbank Farm | ferme | S14 | 790, 991 | 1 |
| V4 | Stillwater Cove Farm | ferme | S15 | 859, 444 | 1 |
| V5 | Tar Kiln Place | ferme | T13 | 1468, 1011 | 1 |

<details><summary>V1 Blue Heron Place</summary>

- **id** : f07_02
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches blanchies, ponton et séchoir à filets
- **matériaux** : planches, bardeaux
- **couleurs** : #E8E6DC, #4C6E8A
- **publics** : abreuvoir sur l'eau
- **métiers** : fermiers, pêcheurs
- **champs** : maïs, foin, potager
- **bêtes** : mules, vaches
- **habitants** : Famille noire de pêcheurs et jardiniers.
- **statut** : propriétaire
- **eau** : eau courante voisine

</details>

<details><summary>V2 Hoopnet Place</summary>

- **id** : f07_03
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches blanchies, ponton et séchoir à filets
- **matériaux** : planches, bardeaux
- **couleurs** : #E8E6DC, #4C6E8A
- **publics** : abreuvoir sur l'eau
- **métiers** : fermiers, pêcheurs
- **champs** : maïs, potager, foin
- **bêtes** : poules, mules, vaches
- **habitants** : Famille blanche de petits fermiers.
- **statut** : propriétaire
- **eau** : eau courante voisine

</details>

<details><summary>V3 Rushbank Farm</summary>

- **id** : f07_01
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches blanchies, ponton et séchoir à filets
- **matériaux** : planches, bardeaux
- **couleurs** : #E8E6DC, #4C6E8A
- **publics** : abreuvoir sur l'eau
- **métiers** : fermiers, pêcheurs
- **champs** : maïs, potager, foin
- **bêtes** : vaches, poules
- **habitants** : Famille noire de pêcheurs et jardiniers.
- **statut** : propriétaire
- **eau** : eau courante voisine

</details>

<details><summary>V4 Stillwater Cove Farm</summary>

- **id** : f07_04
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches blanchies, ponton et séchoir à filets
- **matériaux** : planches, bardeaux
- **couleurs** : #E8E6DC, #4C6E8A
- **publics** : abreuvoir sur l'eau
- **métiers** : fermiers, pêcheurs
- **champs** : potager, foin, maïs
- **bêtes** : mules, poules, vaches
- **habitants** : Famille blanche de petits fermiers.
- **statut** : propriétaire
- **eau** : eau courante voisine

</details>

<details><summary>V5 Tar Kiln Place</summary>

- **id** : f08_06
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches brutes à couloir ouvert au milieu, toit de tôle, cour de sable balayé
- **matériaux** : planches brutes, tôle
- **couleurs** : #A88A62, #6E6660
- **publics** : abreuvoir sur l'eau
- **métiers** : fermiers, résiniers
- **champs** : potager, maïs, patates douces
- **bêtes** : mules, vaches, poules
- **habitants** : Famille blanche pauvre, porcs en liberté dans les pins.
- **statut** : propriétaire
- **eau** : eau courante voisine

</details>

## Haut lieu

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| H1 | Island of Ruins | Q15 | -180, 330 | 60 | Ruines d'un hôtel d'eaux incendié vers 1880 : colonnade de pierre de 8 m encore debout sur une douzaine de fûts, grand escalier vers une terrasse, voûtes des caves, bassin rempli de nénuphars, chapiteaux dans l'herbe et arbres poussés dans les salons. On venait en barque y prendre l'air quand la fièvre tenait la ville. | À l'aube, les colonnes sortent de la brume, huards au large ; de 10 h à 17 h, lézards, un pique-nique de canotiers certains dimanches ; la nuit, chouette et lucioles. | précisé |

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | Fort Desolation | T15 | 1070, 150 | 60 | Fort de briques en étoile à demi écroulé sur une pointe du lac : remparts de 6 m, casemates voûtées vides, pont de planches sur le fossé envahi, figuier dans la brèche, poudrière devenue bergerie. Bâti au siècle dernier pour garder la voie d'eau et jamais assiégé ; les fermiers y ont repris des briques. | Le jour, chèvres sur les talus, hirondelles sous les voûtes, un gardien de troupeau joue de l'harmonica ; au soir, chauves-souris en colonne. | précisé |
| L2 | Pale Moon Pavilion | S14 | 622, 812 | 55 | Salle de danse de bois peint en blanc et vert sur une soixantaine de pieux, galerie tout autour, guirlandes d'ampoules, barques de louage amarrées à un ponton de 20 m. Le chemin et la voie ferrée qui longent le lac y amenaient les gens de la ville chercher la fraîcheur les soirs d'été. | De midi à 18 h, un gardien balaie et deux familles pique-niquent ; de 19 h à minuit, un petit orchestre joue, des couples dansent et les lampes se doublent dans l'eau ; la nuit, huards et grenouilles. | précisé |
| L3 | Three Birches Landing | Q16 | -166, -372 | 50 | Appontement de madriers gris, abri à voyageurs à toit de bardeaux, petite chaloupe à vapeur à cheminée noire, tas de bois de chauffe et tableau des départs effacé. La chaloupe portait le courrier et les provisions d'une rive à l'autre avant que la route fasse le tour du lac. | De 7 h à 18 h, le mécanicien fend du bois et fait monter la pression ; à midi un coup de sifflet ; le soir, personne, seulement les balbuzards sur les pieux. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Beaver Works | R16 | 250, -327 | 18 | Barrage de branches et de boue long de 25 m en travers d'un ru, mare calme derrière, hutte ronde de 2 m de haut et troncs rongés en sifflet. Le seul ruisseau assez lent de cette rive pour qu'ils y tiennent. | De 18 h à 7 h, deux castors traînent des branches et claquent la queue si on approche ; le jour, des libellules et des tortues. | précisé |
| 2 | Chimney and Iris | S15 | 769, 498 | 12 | Cheminée de briques de 6 m seule dans l'herbe, seuil de pierre, marmite rouillée, allée d'iris violets et rosier redevenu sauvage. Une maison de bois a brûlé ; les fleurs plantées devant elle restent. | Personne ; des abeilles en journée, un moqueur chante au sommet de la cheminée le matin. | précisé |
| 3 | Drowned Steps | Q15 | -300, 441 | 15 | Large escalier de pierre qui descend sous l'eau, deux vasques brisées, anneaux d'amarrage de bronze verdi, balustre tombé. C'était l'arrivée des barques à l'hôtel de l'île, avant l'incendie. | Le jour, des couleuvres d'eau et des tortues sur les marches ; en fin d'après-midi, un canotier casse la croûte, ses rames posées en travers. | précisé |
| 4 | Lake Stage Gauge | R16 | 430, -7 | 10 | Pieux gradués peints en noir et blanc s'enfonçant dans le lac, guérite de tôle sur un puits de maçonnerie, registre derrière une vitre. On y relève le niveau qui commande la rivière et le bayou en aval. | À 8 h et à 17 h, un releveur à bicyclette note le chiffre et repart ; le reste du temps, un martin-pêcheur sur le toit. | précisé |
| 5 | Log Boom Trestle | Q13 | -198, 1164 | 20 | Chaîne de troncs flottants enfermant des centaines de billes, cabane de flotteur sur radeau, gaffes et chaînes rouillées. Les coupes de la rive nord descendent au lac et attendent le remorquage. | De 6 h à 17 h, un homme saute d'une bille à l'autre avec sa gaffe ; la nuit, les troncs cognent doucement et des hérons dorment dessus. | précisé |
| 6 | Moose Cove | S13 | 878, 1068 | 25 | Anse abritée couverte de nénuphars jaunes, troncs noyés, sentier de boue labouré de larges empreintes et bois de chute d'un orignal posé contre une souche. L'eau peu profonde et tiède attire les bêtes. | À l'aube (5 h à 7 h) et au soir, une femelle et son petit broutent la tête sous l'eau et sortent lentement si on approche ; en journée, colverts. | précisé |
| 7 | Net Racks | S14 | 526, 594 | 15 | Cabane de planches de 3 m sur 4, six perches fourchues où sèchent des filets bruns à flotteurs de liège, baquets renversés, barque à fond plat tirée au sec. Un pêcheur vend ses poissons-chats au hameau voisin. | De 5 h à 9 h et de 17 h à 19 h, un homme au chapeau de paille ravaude et vide ses nasses ; un chat attend ; le reste du jour, personne. | précisé |
| 8 | Osprey Snag | S13 | 615, 1286 | 15 | Pin mort blanchi de 18 m, nid de branches de 1,5 m à la fourche du sommet, fientes et arêtes au pied. Il domine une anse poissonneuse sans arbre plus haut alentour. | De 7 h à 19 h, un couple siffle, fait du sur-place puis plonge et remonte avec un poisson ; au crépuscule, immobiles sur la cime. | précisé |
| 9 | Paddlewheel in the Rushes | P16 | -620, -494 | 22 | Coque de vapeur d'excursion de 18 m couchée dans les joncs, roue à aubes à demi pourrie, pont crevé, lettres dorées illisibles. Drossée par un orage, jamais renflouée : le remorquage coûtait plus que le bateau. | Toute la journée, des tortues en file sur les aubes et des carouges dans les roseaux ; personne. | précisé |
| 10 | Rope Willow | S16 | 788, -244 | 12 | Grand saule penché sur l'eau, grosse corde nouée à 6 m, planches clouées en échelle sur le tronc, vêtements pliés sur une racine. L'eau y est profonde dès le bord : c'est le plongeoir des enfants. | De 14 h à 19 h en été, trois ou quatre enfants crient et sautent ; tôt le matin, la corde bouge seule au-dessus des nappes de brume. | précisé |
| 11 | Sawdust Icehouse | T16 | 1057, -148 | 15 | Bâtisse aveugle de planches à double paroi, porte épaisse entrouverte, monticule de sciure brune et rampe de bois vers l'eau. Abandonnée depuis que la glace arrive de l'usine de la ville. | Personne ; des hirondelles entrent et sortent le jour, des chauves-souris à la tombée de la nuit ; fraîcheur et odeur de bois humide. | précisé |

## Blocs

<details><summary>20 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux | Eaux |
|---|---|---|---|---|---|
| P13 | jouable | 41 à 366 | 42 % | gorges 48 %, lac 52 % | lac 36 % |
| Q13 | jouable | 39 à 310 | 52 % | monts 6 %, lac 94 % | lac 30 % |
| R13 | jouable | 28 à 238 | 33 % | monts 43 %, lac 57 % | lac 58 % |
| S13 | jouable | 38 à 279 | 60 % | monts 61 %, lac 39 % | lac 32 % |
| T13 | jouable | 71 à 357 | 68 % | campagne 18 %, monts 53 %, lac 10 %, pins 19 % |  |
| P14 | jouable | 15 à 54 | 0 % |  | lac 100 % |
| Q14 | jouable | 20 à 75 | 4 % | lac 100 % | lac 96 % |
| R14 | jouable | 22 à 94 | 2 % | lac 100 % | lac 98 % |
| S14 | jouable | 43 à 103 | 89 % | lac 100 % | lac 10 % |
| T14 | jouable | 63 à 91 | 100 % | lac 35 %, pins 61 % |  |
| P15 | jouable | 15 à 36 | 0 % |  | lac 100 % |
| Q15 | jouable | 21 à 81 | 19 % | lac 100 % | lac 81 % |
| R15 | jouable | 28 à 73 | 5 % | lac 100 % | lac 95 % |
| S15 | jouable | 38 à 86 | 28 % | lac 100 % | lac 70 % |
| T15 | jouable | 50 à 93 | 93 % | campagne 31 %, lac 41 %, pins 29 % | lac 7 % |
| P16 | jouable | 16 à 105 | 25 % | lac 93 %, prairies 7 % | lac 74 % |
| Q16 | jouable | 21 à 95 | 35 % | lac 100 % | lac 63 % |
| R16 | jouable | 31 à 92 | 70 % | lac 100 % | lac 22 %, rivière 7 % |
| S16 | jouable | 31 à 90 | 72 % | campagne 36 %, lac 64 % | lac 16 %, rivière 9 % |
| T16 | jouable | 16 à 101 | 93 % | campagne 97 % | lac 4 % |

</details>
