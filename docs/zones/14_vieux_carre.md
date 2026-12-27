# 14. Vieux Carré

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Vieux Carré](cartes/14_vieux_carre.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m. Cadre doré : partie détaillée et posée.

## Fiche

| | |
|---|---|
| Rectangle | blocs U23 à X24, soit 2 x 1 km ; x de 1500 à 3500, y de -4500 à -3500 (mètres de la carte) |
| Surface | 2,0 km², dont 1,4 de terre |
| Altitude | de 1 à 8 m |
| Milieux naturels (sur terre) | ville 46 %, campagne 22 %, faubourgs 19 %, plage 9 %, industrie 4 % |
| Chemins | voie ferrée 1,2 km, sentier 0,5 km, route 0,5 km |
| Habitat | aucun village |
| Points d'intérêt | 25 |
| Contenu dans Unreal | ville détaillée |
| Migration | à faire |
| Fiche | `monde/zones/14_vieux_carre/zone.json` |

## Voisines

| Zone | Limite commune | Fondu (m) | Ce qui change |
|---|---|---|---|
| [Faubourgs](17_faubourgs.md) | 2,0 km | 300 | brique serrée puis maisons de bois avec jardins |
| [Rive sud](19_rive_sud.md) | 2,0 km |  |  |
| [Garden District](13_garden_district.md) | 1,0 km | 500 | avenue St. Charles : commerces puis jardins |
| [Zone industrielle](16_zone_industrielle.md) | 1,0 km | 400 | façades qui deviennent entrepôts de brique, rails dans la chaussée, odeur de mélasse et de charbon |

Transitions prévues avec des zones qui ne touchent pas ce rectangle : Bayou (500 m), Esplanade sous les chênes jusqu'au bayou.

## Parties détaillées

### Vieux Carré et cathédrale

- État : posé dans la grande carte
- Emprise : 1430 x 749 m, cap 0°, centre à (2473, -4032) sur la carte
- Carte d'essai : `/Game/Ville/L_VieuxCarre`
- Fabriqué par : `generate.py`, `presets/vieux_carre.json`, `cityforge`, `blender/build_city.py`, `blender/export_unreal.py`
- Données : `unreal/VieuxCarre/Data/portes.json`, `unreal/VieuxCarre/Data/commerces.json`, `unreal/VieuxCarre/Data/trafic.json`, `unreal/VieuxCarre/Data/sons.json`
- Importé par : `unreal/scripts/importer.py`, `unreal/scripts/socle.py`
- Greffons : `VCCommerces`, `VCFoule`, `VCAmbiance`
- Documentation : `docs/UNREAL.md`

## Ambiance

- **Saison** : été
- **Plus beau moment** : l'heure bleue et les réverbères
- **Haut lieu** : La place devant la cathédrale, à la nuit tombante
- **Flore** : bougainvillées, fougères aux balcons, bananiers des patios
- **Faune** : mules, chiens, pigeons, moineaux, chauves-souris, chat, mouette atricille, pélican brun, rat surmulot, rat noir, souris grise, blattes américaines, mouches, moustiques, termites, martinet ramoneur, engoulevent d'Amérique, hirondelle noire (maisons à martinets), moqueur polyglotte, cardinal rouge, anole vert, crapauds, lucioles, papillons de jour, araignées tisseuses, poules et coq, oiseaux en cage (serin, perroquet), chevaux de police et d'attelage, crabe bleu, écrevisses, barbue et poisson-chat
- **État de la fiche** : ébauche

### Sol

- **relief** : caniveaux, bordures de granit, affaissements
- **mouillure** : trottoirs lavés le matin, flaques et crottin ; luisant après l'orage
- **transitions** : zone construite (docs/REALISME.md, docs/EPOQUE_1920.md) ; vers l'est : entrepôts puis zone industrielle ; vers le nord : faubourgs puis bayou

*matières*

| Matière | Part (%) | Couleur | Texture | Où |
|---|---|---|---|---|
| chaussée d'asphalte et pavés, sans marquage | 45 | #706460 | ville:asphalt_02, cobblestone_floor_08 | rues |
| trottoirs de brique et dalles | 30 | #9A7A6A | ville:herringbone_brick, concrete_pavement, stone_pavers | des deux côtés |
| cours pavées | 15 | #8A7A68 | ville:large_grey_tiles, stone_pavers | coeurs d'îlots |
| pelouses et massifs de la place | 8 | #569244 | ville:leafy_grass | Jackson Square |
| bois des quais | 2 | #7A6A54 | ville:weathered_planks | berge de 1926 |

### Arbres

| Espèce | Nom latin | Hauteur (m) | Tronc (cm) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| chêne de la place | Quercus virginiana | 8 à 15 | 50 à 120 | 10 à 25 | #32582A | ville:chene, chene2 (cours.py) | Jackson Square et cours |
| magnolia de la place | Magnolia grandiflora | 6 à 12 |  | 5 à 20 | #2E5A2A, #FAF2E8 | ville:magnolia (tree_small) | square et cours |
| lilas des Indes, tilleul | Lagerstroemia, Tilia | 3 à 9 |  | 5 à 30 | #5A8A3A, #E85C98 | ville:myrte, tilleul | cours |
| palmier | Sabal, Washingtonia | 3 à 10 |  | 2 à 10 | #4A7A34 | ville:palmiers | cours et square |

### Arbustes

| Espèce | Nom latin | Hauteur (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|
| bananier | Musa x paradisiaca | 2 à 4 | 20 à 120 | #70A036 | ville:banana0-2 | cours, près des murs |
| laurier-rose et plantes en pots | Nerium, divers | 0,5 à 2,5 | 30 à 200 | #4A7A3A, #E86A8A | ville:potted_plant_01/02, planter_pot_clay | cours, galeries |

### Herbes et fleurs

| Espèce | Nom latin | Hauteur (m) | Touffes (m)2 | Couvert (%) | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| fougères en corbeilles aux balcons | Nephrolepis | 0,3 à 0,8 | 0,3 | 3 | #4E8A36 | ville:fern0, fern_02 | galeries de fer |
| bougainvillée | Bougainvillea | 1 à 6 | 0,05 | 3 | #D02A7A | ville:vegetal_mur ; M:bougainvillée à bractées | façades au soleil |
| figuier rampant, lierre, mousse des toits | Ficus pumila, Hedera | 0,1 à 4 | 0 | 8 | #4A6A30 | ville:vegetal_mur | murs de brique des cours |
| herbes des joints | Poa, Cynodon | 0,02 à 0,15 | 2 | 3 | #7A9A48 | ville:weed_plant_02 | pieds de murs |

### Litière et bois mort

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| papiers, journaux, mégots, bouteilles de verre | 0,02 à 0,4 | 200 à 1000 | #D0C8B0 | ville:nature (sans plastique, voir EPOQUE_1920) | caniveaux |
| feuilles et pétales | 0,02 à 0,1 | 500 à 3000 | #7A7A34 | montagne:mt_feuilles_mortes (vert-brun) | cours et square |
| tonneaux, caisses de bois, sacs | 0,5 à 1,2 | 20 à 80 | #8A6A44 | ville:wine_barrel_01 ; procédural | devant les commerces et sur les quais |
| crottin et paille | 0,1 à 0,5 | 20 à 100 | #7A6A34 | M:crottin et paille | stationnement des attelages |

### Rochers

aucun : ville

### Eau

| Type | Couleur | Voit jusqu a (m) | Profondeur (m) | Mouvement | Rives |
|---|---|---|---|---|---|
| Mississippi devant la ville | brun doré #867A58 | 0,1 | 15 à 40 | 1 à 1,5 m/s, sillages des vapeurs et remorqueurs | levée, quais de bois, pieux |
| fontaines du square et des cours | #3A5A60 | 0,5 | 0,2 à 0,6 | jets | margelles de pierre |

### Vent

- **direction** : sud-est
- **moyenne (m)s** : 1 à 3
- **rafales (m)s** : 6 à 12
- **selon l heure** : air lourd à midi, brise de fleuve le soir
- **effets** : linge aux balcons, enseignes pendues, fougères qui tournent, papiers

### Météo

- **température (°C)** : aube : 24 à 27 ; après-midi : 32 à 35
- **temps (%)** : dégagé : 35 ; nuageux : 30 ; couvert : 10 ; pluie : 5 ; orage : 15 ; brume : 5
- **brume** : brume du fleuve à l'aube ; air lourd et laiteux à midi
- **pluie neige** : déluge d'orage de 15 à 40 min, gouttières qui débordent
- **particules** : insectes autour des lampes, vapeur du pavé après la pluie
- **lumière** : heure bleue et réverbères (haut lieu)

### Sons

| Son | Genre | Heures | Portée (m) | Cadence | Fichier |
|---|---|---|---|---|---|
| rumeur de rue : voix, roues ferrées, sabots, rares autos | fond | 6-24 |  | boucle | M:fond de rue 1926 (synthese:fond_rues contient autos modernes et climatiseurs) |
| cloches de la cathédrale | localisé | 6-22 | 1500 | quarts, heures, angélus | synthese:cloches_quart, cloches_heure, cloches_angelus |
| jazz derrière les portes et dans la rue | localisé | 17-2 | 60 | morceaux de 3 min | synthese:musique_bar_jazz, fanfare_* |
| marchands ambulants (glace, pralines, fruits) | ponctuel | 7-19 | 60 | toutes les 1 à 3 min | M:cris de marchands en 1926 |
| tramway Desire | localisé | 5-1 | 150 | toutes les 6 à 10 min | synthese:tramway_passage, tramway_cloche |
| pigeons et moineaux | ponctuel | 6-20 | 25 | continu sur la place | synthese:pigeons_roucoulement, moineau |
| sirènes de vapeurs | ponctuel | 0-24 | 2000 | toutes les 5 à 15 min | synthese:corne_bateau, natchez_orgue |
| insectes de nuit des cours | fond | 20-5 |  | boucle | synthese:fond_insectes_nuit |

### Comportement des bêtes

| Espèce | Nom latin | Classe | Domestique | Effectif | Groupe | Heures | Saison | Habitat | Comportement | Reaction joueur | Sons | Chasse | Dangerosite | Modèle | A verifier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mule | Equus asinus x caballus | mammifère | oui | 10 à 25 attelages | seules ou paires | 6-23 | été : présent | rues | tirent charrettes et calèches, attendent tête basse | distance (m) : 3 ; type : ignore ; action : s'ébroue, tourne la tête | grelots, sabots, braiment | bête d'un habitant | faible | ville:mule |  |
| chien | Canis familiaris | mammifère | oui | 20 à 40 | seuls ou avec quelqu'un | 7-23 | été : présent | trottoirs et cours | trottent, dorment à l'ombre | distance (m) : 3 ; type : approche ; action : viennent flairer | aboiements | rien (animal de compagnie) | faible | animaux:shiba, labrador |  |
| chat | Felis catus | mammifère | oui | 30 à 60 | seuls | 0-24, surtout nuit | été : présent | cours et rebords | rôde, dort | distance (m) : 3 ; type : fuit ; action : s'éloigne ou se laisse caresser | miaulements, ronronnement | rien (animal de compagnie) | nulle | animaux:chat |  |
| pigeon | Columba livia | oiseau | non | 200 à 500 sur la place | bandes | 6-19 | été : présent | place et toits | picorent | distance (m) : 2 ; type : fuit ; action : envol en groupe | roucoulements, claquements d'ailes | viande (pigeonneaux) | nulle | animaux:pigeon |  |
| moineau | Passer domesticus | oiseau | non | 100 à 300 | bandes | 6-19 | été : présent | crottin et terrasses | sautillent | distance (m) : 2 ; type : fuit ; action : volettent | pépiements | rien | nulle | M:moineau et tourterelle |  |
| chauve-souris | Tadarida brasiliensis | mammifère | non | nuées au soir | colonies sous les toits | 19-5 | été : présent | réverbères | zigzags | type : ignore ; action : indifférentes | petits cris au gîte | rien | nulle | bayou:chauve_souris |  |
| mouette atricille | Leucophaeus atricilla | oiseau | non | 10 à 40 | - | 6-19 | été : présent | quais | planent, se posent sur les pieux | distance (m) : 6 ; type : fuit ; action : s'envolent | rire strident | rien | nulle | animaux:mouette |  |
| pélican brun | Pelecanus occidentalis | oiseau | non | 2 à 6 | files de 5 à 30 | 6-19 | été : présent | pieux du fleuve | planent au ras des vagues, piqués | distance (m) : 15 ; type : fuit ; action : se lève lourdement | claquements de bec, plongeon | rien | nulle | bayou:pelican (brun) |  |
| rat surmulot | Rattus norvegicus | mammifère | non | nombreux la nuit | seuls ou petits groupes | 19-5 | été : présent | quais et cours | longent les murs, fouillent les sacs | distance (m) : 6 ; type : fuit ; action : filent dans un trou | couinements, grattements | rien (prime de la campagne anti-peste) | faible | M:rat | campagne contre la peste à La Nouvelle-Orléans en 1914 |
| rat noir | Rattus rattus | mammifère | non | cachés | petits groupes | nuit | été : présent | greniers et fils | court sur les fils et les poutres | distance (m) : 5 ; type : fuit ; action : grimpe aux poutres | couinements | rien | faible | M:rat |  |
| souris grise | Mus musculus | mammifère | non | cachées | famille | nuit | été : présent | cuisines | trottine le long des plinthes | distance (m) : 2 ; type : fuit ; action : file sous les caisses | couinements | rien | nulle | M:petit rongeur |  |
| blattes américaines | Periplaneta americana | insecte | non | nombreuses | nombreuses | nuit | été : présent | caniveaux et cuisines | sortent des égouts, parfois volent | distance (m) : 1 ; type : fuit ; action : filent sous les planches | froissement | rien | nulle | M:blatte |  |
| mouches | Musca, Lucilia | insecte | non | nuages | nuages | 6-20 | été : présent | marché français | crottin, étals, poissons | distance (m) : 0 ; type : ignore ; action : s'envolent et reviennent | bourdonnement | rien | nulle | bayou:moustique (particules) |  |
| moustiques | Aedes, Anopheles, Culex | insecte | non | soir et nuit | nuages | soir et aube surtout | été : présent | cours et citernes | tournent autour de la tête et des lampes | distance (m) : 0 ; type : attaque ; action : piquent ; la moustiquaire et la fumée les éloignent | zonzon aigu | rien | faible | bayou:moustique (particules) |  |
| termites | Reticulitermes | insecte | non | essaim de printemps | essaims de printemps | soir | été : présent | réverbères | ailes partout autour des réverbères | distance (m) : 0 ; type : ignore ; action : aucune | crépitement dans le bois | rien | nulle | bayou:ephemere (particules) |  |
| martinet ramoneur | Chaetura pelagica | oiseau | non | 100 à 500 | centaines au soir | 6-20 | été : présent | cheminées | tourbillonnent puis plongent dans une cheminée | distance (m) : 0 ; type : ignore ; action : indifférents | crépitement aigu | rien | nulle | bayou:hirondelle |  |
| engoulevent d'Amérique | Chordeiles minor | oiseau | non | 5 à 20 au soir | bandes au soir | 17-21 | été : présent | au-dessus des toits | chasse au-dessus des toits, barres blanches sous l'aile | distance (m) : 0 ; type : ignore ; action : indifférent | pîînt nasillard, vrombissement des plongeons | rien | nulle | bayou:hirondelle (grande) |  |
| hirondelle noire (maisons à martinets) | Progne subis | oiseau | non | rassemblement du soir | colonie de 10 à 60 | 6-20 | été : présent | arbres de la place | vont et viennent aux nichoirs en calebasse | distance (m) : 8 ; type : ignore ; action : continuent | gargouillis sonores | rien | nulle | bayou:hirondelle (noire) |  |
| moqueur polyglotte | Mimus polyglottos | oiseau | non | quelques couples | couples | 0-24 au printemps | été : présent | cours et place | chante tout un répertoire, attaque les chats | distance (m) : 5 ; type : menace ; action : houspille près du nid | imitations en série | rien (protégé) | nulle | M:passereau |  |
| cardinal rouge | Cardinalis cardinalis | oiseau | non | rares | couples | 5-20 | été : présent | cours plantées | sautille dans les haies | distance (m) : 6 ; type : fuit ; action : vole à l'arbre suivant | sifflets clairs | rien (protégé) | nulle | bayou:cardinal |  |
| anole vert | Anolis carolinensis | reptile | non | quelques-uns par cour | seuls | 8-18 | été : présent | murs et bananiers | gonfle sa gorge rose sur les grilles | distance (m) : 2 ; type : fuit ; action : change de côté du poteau | muet | rien | nulle | bayou:anole |  |
| crapauds | Anaxyrus | amphibien | non | quelques-uns | seuls, chœurs au printemps | soir et nuit | été : présent | cours | sous les lampes, gobent les insectes | distance (m) : 1 ; type : ignore ; action : se gonfle, urine si saisi | trille continu | rien | nulle | bayou:crapaud |  |
| lucioles | Photinus, Photuris | insecte | non | quelques-unes | essaims | 20-23 | été : présent | cours | clignotent au-dessus des fossés | distance (m) : 1 ; type : fuit ; action : s'écartent | muettes | rien | nulle | bayou:lucioles |  |
| papillons de jour | Papilio, Colias, Vanessa | insecte | non | quelques-uns | seuls ou nuages aux flaques | 9-18 | été : présent | jardinières | volettent sur les fleurs | distance (m) : 2 ; type : fuit ; action : s'écartent | muets | rien | nulle | bayou:papillon_tigre |  |
| araignées tisseuses | Trichonephila clavipes, Argiope, Araneus | autre | non | toiles | seules | 0-24 | été : présent | coins de galeries | grandes toiles en travers des passages | distance (m) : 0,5 ; type : fuit ; action : monte au bord de la toile | muettes | rien | faible | bayou:araignee |  |
| poules et coq | Gallus gallus | oiseau | oui | 2 à 8 par cour sur cinq | basse-cour | 6-19, rentrées la nuit | été : présent | arrière-cours | grattent, picorent ; le coq chante à l'aube | distance (m) : 2 ; type : fuit ; action : trottent en caquetant | caquets, cocorico | bête d'un habitant (vol) | nulle | M:poule et coq |  |
| oiseaux en cage (serin, perroquet) | Serinus, Amazona | oiseau | oui | nombreux | seuls | 6-21 | été : présent | balcons et boutiques | aux fenêtres et aux galeries | distance (m) : 1 ; type : ignore ; action : chantent, le perroquet parle | trilles, cris | rien (animal de compagnie) | nulle | M:passereau (cage) |  |
| chevaux de police et d'attelage | Equus caballus | mammifère | oui | 10 à 20 | seuls ou attelés | 6-21 | été : présent | police montée et voitures | au pré, à la barre, au travail | distance (m) : 3 ; type : ignore ; action : tournent les oreilles, s'ébrouent | hennissements, sabots | bête d'un habitant (vol de cheval) | faible | models:cheval_ogarigged |  |
| crabe bleu | Callinectes sapidus | autre | non | en paniers | seuls | 0-24 | été : présent | étals du marché | grouillent dans les paniers | distance (m) : 0 ; type : ignore ; action : pincent si on met la main | cliquetis | pêche : chair | faible | bayou:crabe |  |
| écrevisses | Procambarus, Cambarus, Pacifastacus | autre | non | en sacs | colonies | soir et nuit | été : présent | étals du marché | cheminées de boue dans les fossés | distance (m) : 0 ; type : ignore ; action : aucune | clapotis | pêche : chair (cuisses d'un repas louisianais) | nulle | bayou:ecrevisse |  |
| barbue et poisson-chat | Ictalurus, Ameiurus, Pylodictis | poisson | non | à l'étal | seuls | nuit | été : présent | marché aux poissons | au fond, parfois énorme dans le fleuve | distance (m) : 0 ; type : ignore ; action : aucune | clapot | pêche : chair | faible | bayou:poisson_chat |  |

### Chemins

- **chemin de terre** : matière : rue pavée (pierres de lest, briques) : tient lieu de chemin ; couleur : #8A807A ; largeur (m) : 7 ; bords : banquettes, galeries
- **sentier** : matière : passage couvert vers une cour ; couleur : #9A7A66 ; largeur (m) : 1,5 ; bords : portes cochères
- **sente** : matière : allée de service ; couleur : #7E7068 ; largeur (m) : 0,8 ; bords : tonneaux
- **ouvrages** : planches sur les caniveaux, promenade au sommet de la levée
- **reperes** : plaques de rue, bornes d'angle de fonte

### Habitants et passants

quartier populaire et serré : dockers, lavandières, marchandes des rues, domestiques, barbiers, musiciens, artisans (ferronniers, plâtriers), familles italiennes, créoles, noires et blanches ; les métiers les plus durs et les moins payés sont surtout tenus par des Noirs ; touristes et bohèmes rares ; aucun signe de ségrégation, aucune arme ; habits de 1926

## Haut lieu

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| H1 | St. Louis Cathedral | W24 | 2543, -4191 | 60 | St. Louis Cathedral, ses trois flèches entre le Cabildo et le Presbytère, parvis pavé face à la place ; nef et vitraux visitables. C'est le repère de toute la ville, visible du fleuve (déjà construite). | Cloches aux quarts de 6 h à 22 h, marchandes et peintres sur le parvis, messes le matin ; à la nuit tombante, réverbères, pigeons qui se rangent, un cornet au loin. | précisé |

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | Jackson Square | W24 | 2580, -4260 | 45 | Grilles, allées, bananiers et la statue équestre face à la cathédrale, artistes le long des grilles. Déjà construite : la vieille place d'armes, cœur de la ville. | Peintres et diseuses de bonne aventure de 9 h à 18 h, pigeons, cloches aux quarts ; réverbères et pas lents à l'heure bleue. | précisé |
| L2 | Napoleon House | V24 | 2415, -4205 | 30 | La vieille maison d'angle au belvédère, enduit usé, cour intérieure ; en 1926, on y sert café et boissons sans alcool. Déjà construite. | Ventilateurs, phonographe d'opéra, tasses de 8 h à minuit ; une porte du fond ne s'ouvre qu'aux habitués. | précisé |
| L3 | Truck Farmers' Shed | W24 | 2905, -4130 | 45 | Longue halle à colonnes, étals de gombos, pastèques, crabes et poissons sur glace, charrettes à cul contre le trottoir. Les fermes et le fleuve y déversent la ville à manger. | Plein de 4 h à 11 h : cris en trois langues, mules, odeur de café ; lavée à grande eau à midi, chats le soir. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Back Court Band Room | W23 | 2580, -4000 | 10 | Des volets entrouverts sur un piano droit, des chaises en rond et des étuis. Les musiciens répètent là où les voisins tolèrent le bruit. | Gammes l'après-midi, morceaux entiers de 20 h à 1 h ; voisins à la fenêtre. | précisé |
| 2 | Back Door Soda Parlor | W23 | 2505, -4000 | 10 | Un comptoir de sodas très sage sur la rue Bourbon, et derrière un rideau un piano et des tasses à café qui ne sentent pas le café. La Prohibition a fermé les saloons. | Calme de jour ; de 21 h à 2 h, jazz étouffé, un portier sur une chaise qui toque deux fois. | précisé |
| 3 | Carnival Den | W23 | 2675, -3970 | 12 | Grandes portes ouvertes sur des têtes en papier mâché, des cerceaux et des pots de colle : on prépare les défilés plusieurs mois à l'avance. | Deux artisans de 9 h à 18 h, odeur de colle, chansonnette ; les têtes guettent dans l'ombre la nuit. | précisé |
| 4 | Cobbler's Stall | W23 | 2945, -3790 | 8 | Une porte-fenêtre ouverte sur un établi, des formes au mur et une botte de fer en enseigne. Les petits métiers logent au rez-de-chaussée des maisons créoles. | Marteau et chansonnette de 7 h à 19 h, chaise sortie au frais le soir. | précisé |
| 5 | Convent Wall | W23 | 2945, -3950 | 20 | Un haut mur d'enduit, un porche, un jardin ordonné derrière la grille et un grand toit à lucarnes. C'est la plus vieille bâtisse du quartier, liée aux religieuses et à leurs écoles. | Cloche à 6 h, midi et 18 h ; silence, moineaux, une sœur qui ferme le volet. | précisé |
| 6 | Corner Brass Band | V24 | 2380, -4110 | 12 | Cuivres, grosse caisse à la peau peinte, casquettes blanches, à l'angle de deux rues. Les musiciens sont maçons, cigariers ou dockers le jour ; les sociétés d'entraide les font jouer pour leurs sorties et leurs deuils. | Répétition vers 17 h, défilé le dimanche ; lente à l'aller d'un enterrement, vive au retour, les passants suivent. | précisé |
| 7 | Cotton Wharf | W24 | 2615, -4355 | 35 | Balles de coton, sacs de café et barils sous des bâches, quais de bois à la place de la promenade d'aujourd'hui. Des dockers noirs et blancs les roulent à la journée ; depuis la grève perdue de 1923, rien ne leur garantit le lendemain. | Embauche à 6 h, travail jusqu'à 17 h, chants d'équipe, crochets et sirènes ; la nuit, un veilleur à lanterne. | précisé |
| 8 | Delery's Antiques | W24 | 2510, -4110 | 10 | Antiquités de la rue Royale : lustres, malles, miroirs débordant sur la banquette. Déjà construite ; les vieilles familles y vendent leurs meubles. | De 10 h à 18 h, tintement de la clochette, marchand qui époussette. | précisé |
| 9 | Desire Car Stop | W23 | 2790, -3965 | 10 | Rails dans la rue Royale, fil aérien, poteau d'arrêt et tramway de bois vert. La ligne monte par Bourbon et revient par Royal depuis 1920. | Cloche et roues de 5 h à 1 h ; ouvrières, employés, crieur de journaux aux heures de pointe. | précisé |
| 10 | Dry Fountain Patio | V24 | 2470, -4115 | 12 | Sous la voûte d'une porte cochère, une cour à bananiers, escalier tournant, linge à toutes les galeries et fontaine pleine de fougères. L'ancien hôtel particulier est découpé en chambres : familles italiennes, noires et créoles y partagent un robinet. | Lessive le matin, mandoline et odeur d'ail à 19 h, enfants pieds nus, matelas sortis sur la galerie les nuits chaudes. | précisé |
| 11 | Ice Wagon | V24 | 2300, -4165 | 8 | Une charrette à mule bâchée, pains de glace dans la sciure, pinces et crochet, filet d'eau sur les pavés. Les glacières des maisons en dépendent. | Tournée de 6 h à 13 h : « La glace ! », enfants qui chipent les éclats. | précisé |
| 12 | Ironworker's Forge | X24 | 3095, -4020 | 12 | Une porte cochère ouverte sur un brasier, des volutes de balcon posées au sol sur leur gabarit dessiné à la craie. Le maître forgeron, créole de couleur, répare les galeries de tout le quartier comme son père avant lui. | Marteau clair de 7 h à 17 h, soufflet tiré par un apprenti, propriétaires venus marchander. | précisé |
| 13 | Job Printer's Shop | W24 | 2695, -4120 | 10 | Une boutique étroite, presse à platine, casses de plomb et affiches qui sèchent sur des ficelles. Elle imprime les programmes de théâtre et les faire-part qu'on cloue aux poteaux. | Claquement régulier de 8 h à 18 h, odeur d'encre ; apprenti en visière. | précisé |
| 14 | Neutral Ground Rehearsal | W23 | 2830, -3520 | 15 | Entre deux rues, une bande d'herbe et un chêne, caisse claire oubliée, pupitres de fortune. La clique des jeunes s'y exerce loin des dormeurs. | De 17 h à 19 h, fausses notes et reprises ; les petits marchent au pas derrière. | précisé |
| 15 | Nickel Picture House | V24 | 2240, -4035 | 15 | Façade à ampoules, affiches peintes de films inventés, guichet de bois. Le cinéma muet coûte quelques sous. | Séances de 14 h à 23 h : piano derrière la porte, queue d'enfants le samedi. | précisé |
| 16 | Pirate's Alley Books | W24 | 2525, -4165 | 10 | Des livres du sol au plafond et une petite cour derrière, dans l'allée le long de la cathédrale. Déjà construite ; les écrivains pauvres logent au-dessus. | Ouverte de 9 h à 19 h, machine à écrire à l'étage jusque tard, chat sur les piles. | précisé |
| 17 | Praline Woman's Corner | W24 | 2615, -4190 | 8 | Un pliant, une ombrelle et un plateau de pralines sous un linge blanc, au coin de la place. La marchande, une femme noire en chapeau et tablier amidonné, les cuit la nuit et fait vivre sa maison de ce coin qu'elle tient depuis vingt ans. | De 10 h à 18 h, cri chanté, odeur de sucre, clientes fidèles qui s'arrêtent pour les nouvelles. | précisé |
| 18 | Rampart Candle Corner | W23 | 2550, -3670 | 8 | Au pied d'un mur, des bougies, de petites croix tracées à la craie et des pièces dans une assiette. Des pratiques vaudou et catholiques se côtoient discrètement ; on passe sans toucher. | Une femme vient à l'aube rallumer les mèches ; la nuit, les flammes seules. | précisé |
| 19 | River Road Truck | W24 | 2540, -4335 | 10 | Un camion à plateau vert d'eau à capote de toile, garé côté berge, bidons et sacs à l'arrière. Déjà dans le jeu : il emmène vers la route du fleuve. | Le chauffeur somnole à midi ; moteur à manivelle vers 7 h et 17 h. | précisé |
| 20 | Scissors Grinder | W24 | 2910, -4040 | 8 | Une brouette à grande meule et pédale, burette d'eau, couteaux et ciseaux sur un linge. Le rémouleur fait sa tournée de porte en porte. | Sa cloche à main de 9 h à 16 h, crissement de la meule, ménagères qui descendent des galeries. | précisé |
| 21 | Shine Chair and Newsboy | V24 | 2120, -4110 | 8 | Un fauteuil haut à repose-pieds de laiton sous un store, pile de journaux à côté. Le cireur et le petit crieur gagnent leur journée pièce par pièce auprès des employés de Canal Street. | De 7 h à 19 h : brosses qui claquent, « Édition du soir ! » vers 16 h. | précisé |

## Blocs

<details><summary>8 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux | Eaux |
|---|---|---|---|---|---|
| U23 | jouable | -9 à 8 | 96 % | campagne 83 %, plage 17 % | fleuve 4 % |
| V23 | jouable | 4 à 8 | 100 % | campagne 35 %, ville 47 %, faubourgs 18 % |  |
| W23 | jouable | 4 à 8 | 100 % | ville 75 %, faubourgs 24 % |  |
| X23 | jouable | -10 à 7 | 96 % | industrie 22 %, faubourgs 70 % | fleuve 4 % |
| U24 | jouable | -17 à 5 | 21 % | campagne 22 %, plage 70 %, ville 8 % | fleuve 79 % |
| V24 | jouable | -16 à 5 | 76 % | plage 10 %, ville 88 % | fleuve 24 % |
| W24 | jouable | -17 à 4 | 65 % | plage 7 %, ville 93 % | fleuve 35 % |
| X24 | jouable | -17 à 4 | 13 % | plage 52 %, ville 47 % | fleuve 87 % |

</details>
