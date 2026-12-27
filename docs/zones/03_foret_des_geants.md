# 3. Forêt des géants

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Forêt des géants](cartes/03_foret_des_geants.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m.

## Fiche

| | |
|---|---|
| Rectangle | blocs A9 à L11, soit 6 x 1,5 km ; x de -8500 à -2500, y de 2000 à 3500 (mètres de la carte) |
| Surface | 9,0 km², dont 7,0 de terre |
| Altitude | de 0 à 1058 m |
| Milieux naturels (sur terre) | geants 64 %, alpin 13 %, sec 9 %, mouille 7 %, campagne 7 % |
| Chemins | sentier 16,8 km, chemin de terre 2,3 km, rue de village 0,2 km |
| Habitat | 1 hameau, 1 ferme |
| Points d'intérêt | 28 |
| Contenu dans Unreal | relief et formes provisoires |
| Migration | à faire |
| Fiche | `monde/zones/03_foret_des_geants/zone.json` |

## Voisines

| Zone | Limite commune | Fondu (m) | Ce qui change |
|---|---|---|---|
| [Hautes montagnes](01_hautes_montagnes.md) | 6,0 km | 700 | sapins, pins tordus, alpages ; la pluie devient neige |
| [Terres rouges](06_terres_rouges.md) | 6,0 km | 700 | pins clairsemés, sauge, herbe jaune, roche rouge ; l'humidité tombe, vent sec |
| [Îles du large](18_iles_du_large.md) | 1,5 km |  |  |
| [Gorges](05_gorges.md) | 1,5 km | 600 | lisière, garrigue sèche, bord du canyon |

## Ambiance

- **Saison** : été
- **Plus beau moment** : le matin : rayons de lumière dans la brume
- **Haut lieu** : L'arbre creux que l'on traverse à pied
- **Flore** : séquoias, fougères hautes comme un homme, trilles blancs
- **Faune** : wapitis, ours noirs, chouettes, écureuils volants, grand polatouche, limace banane, grand pic, cerf à queue noire, puma, martre d'Amérique, pékan, tamia, castor de montagne, guillemot marbré, geai de Steller, roitelets et troglodytes des forêts, grive à collier et grive solitaire, gélinotte huppée, couleuvres (rayée, verte, roi), triton rugueux, salamandres de montagne, grenouille à queue, rainettes, truite fardée et arc-en-ciel, saumon kéta et coho, escargots, fourmis, moustiques, papillons de jour, araignées tisseuses, sauterelles, criquets et grillons, mules, chiens de chasse
- **État de la fiche** : ébauche

### Sol

- **relief** : racines saillantes de 20 à 60 cm, buttes d'anciennes souches, ornières
- **mouillure** : sol spongieux ; flaques rares, rosée et brume le matin
- **transitions** : vers les terres rouges : l'humus pâlit, herbe jaune, sauge et roche rouge sur 700 m

*matières*

| Matière | Part (%) | Couleur | Texture | Où |
|---|---|---|---|---|
| humus roux d'aiguilles | 50 | #6A3E28 | montagne:forest_leaves_04 (teinte rousse) | partout sous les géants |
| mousse | 20 | #4E6E32 | montagne:mossy_rock | souches, troncs, pierres |
| terre noire humide | 15 | #3A2C22 | montagne:forrest_ground_01 | fonds de vallon |
| sentier de terre tassée | 5 | #8A6A4A | montagne:rocky_trail_02 | chemins |
| trèfle-oseille en nappes | 10 | #5C8A3A | M:nappe d'oxalis | ombre dense |

### Arbres

| Espèce | Nom latin | Hauteur (m) | Tronc (cm) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| séquoia à feuilles d'if | Sequoia sempervirens | 50 à 90 | 150 à 500 | 30 à 80 | #8E4A32, #234C28, #3A642E | carte:sequoia ; M:séquoia de près (écorce fibreuse, contreforts, nœuds) | toute la zone ; géants isolés de 6 m de tronc près de l'arbre creux |
| jeune séquoia et cépées | Sequoia sempervirens | 5 à 30 | 10 à 80 | 80 à 200 | #3E6A30 | montagne:mt_sapin_c (écorce rousse) ; M:cépée de séquoia | anneaux autour des vieilles souches |
| douglas | Pseudotsuga menziesii | 30 à 70 | 80 à 220 | 15 à 50 | #2C4C34, #5C4434 | montagne:fir_tree_01 (mt_sapin_a/b agrandis) | pentes plus sèches |
| érable à grandes feuilles moussu | Acer macrophyllum | 10 à 22 | 30 à 90 | 10 à 40 | #6E9A3A, #5A6E30 | montagne:mt_feuillu_a (vert, avec mousse et fougères sur les branches) | trouées et bords d'eau |

### Arbustes

| Espèce | Nom latin | Hauteur (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|
| rhododendron du Pacifique | Rhododendron macrophyllum | 1,5 à 4 | 100 à 400 | #3A5A2E, #D88AB0 | M:rhododendron en fleurs | trouées, en bosquets |
| myrtillier rouge | Vaccinium parvifolium | 0,5 à 2 | 300 à 1000 | #6A9A44, #C8362C | bayou:shrub_03 ; M:myrtillier à baies | sur les souches |

### Herbes et fleurs

| Espèce | Nom latin | Hauteur (m) | Touffes (m)2 | Couvert (%) | Couleurs | Modèle | Où | A verifier |
|---|---|---|---|---|---|---|---|---|
| fougère épée géante | Polystichum munitum | 0,8 à 1,6 | 0,7 | 45 | #3F6E30, #6A8A3A | montagne:mt_fougere_a/b (échelle 1,4) | tapis continu |  |
| trille blanc | Trillium ovatum | 0,15 à 0,4 | 0,5 | 3 | #F4F2EA, #4E7A34 | M:trille | petites troupes à l'ombre (floraison de printemps : quelques attardés) | en été le trille est presque toujours fané |
| oxalis | Oxalis oregana | 0,05 à 0,15 | 20 | 25 | #5E9040 | M:nappe d'oxalis | ombre dense |  |

### Litière et bois mort

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| troncs géants couchés (on passe dessus ou dessous) | 8 à 40 | 4 à 12 | #6A3A26 | M:tronc couché de séquoia, fougères dessus | un tous les 30 à 60 m |
| souches creuses | 1 à 4 | 3 à 10 | #5A3424 | bayou:tree_stump_01/02 (agrandies) ; M:souche géante creuse | anciennes coupes |
| branches et écorces | 0,2 à 2 | 300 à 900 | #7A4A30 | montagne:mt_branches ; polyhaven:bark_debris_01 | pied des troncs |
| cônes et aiguilles | 0,02 à 0,1 | 3000 à 9000 | #8A5A38 | montagne:mt_feuilles_mortes (teinte rousse) | partout |
| champignons en consoles | 0,1 à 0,5 | 10 à 40 | #C8903C | bayou:polypore ; montagne:mt_champignon_a | bois mort |

### Rochers

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| rochers moussus | 0,5 à 3 | 10 à 40 | #5A6A48 | montagne:mt_roc_a/b/c, mt_bloc | vallons et ruisseaux |

### Eau

| Type | Couleur | Voit jusqu a (m) | Profondeur (m) | Mouvement | Rives |
|---|---|---|---|---|---|
| ruisseaux clairs | #4A6A5A sur galets roux | 1,2 | 0,1 à 0,6 | 0,3 à 1 m/s, petits barrages de branches | fougères, mousse, racines nues |
| rivière des Géants | #2E6A68 | 2,5 | 0,5 à 2,5 | 0,4 à 1,2 m/s | bancs de galets, troncs en travers |

### Vent

- **direction** : ouest, très atténué sous le couvert
- **moyenne (m)s** : 0,5 à 2
- **rafales (m)s** : 3 à 6
- **selon l heure** : quasi calme au sol ; les cimes bougent l'après-midi
- **effets** : fougères qui frémissent, mousses, rares aiguilles qui tombent

### Météo

- **température (°C)** : aube : 9 à 13 ; après-midi : 17 à 24
- **temps (%)** : dégagé : 45 ; nuageux : 20 ; couvert : 15 ; bruine : 5 ; pluie : 5 ; brume : 10
- **brume** : nappes entre les fûts de 5 h à 10 h, rayons obliques ; visibilité 60 à 300 m
- **pluie neige** : égouttement sous le couvert 1 h après la pluie
- **particules** : pollen et poussières dans les rayons, moucherons
- **lumière** : pénombre verte, taches de soleil ; rayons dorés du matin (haut lieu)

### Sons

| Son | Genre | Heures | Portée (m) | Cadence | Fichier |
|---|---|---|---|---|---|
| forêt profonde : souffle haut des cimes, silence | fond | 0-24 |  | boucle | M:fond de forêt ancienne |
| ruisseau | localisé | 0-24 | 40 | boucle | montagne:mt_torrent (adouci) |
| grincement de troncs | ponctuel | 0-24 | 60 | toutes les 1 à 4 min | M:grincements de bois |
| grand pic qui tambourine | ponctuel | 6-18 | 200 | toutes les 1 à 5 min | bayou:bayou_pic_0 |
| brame ou appel de wapiti | ponctuel | 17-8 | 500 | rare (brame à partir de septembre) | M:wapiti |
| chouette tachetée | ponctuel | 20-5 | 300 | toutes les 1 à 3 min | bayou:bayou_chouette_0 ; M:chouette tachetée |
| passereaux de futaie | ponctuel | 5-10 et 17-20 | 80 | toutes les 10 à 40 s | M:grive et roitelet |
| pas sur l'humus | ponctuel | 0-24 | 10 | à chaque pas | synthese:pas_herbe ; pas_tinyworlds (feuilles) |

### Comportement des bêtes

| Espèce | Nom latin | Classe | Domestique | Effectif | Groupe | Heures | Saison | Habitat | Comportement | Reaction joueur | Sons | Chasse | Dangerosite | Modèle |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| wapiti | Cervus canadensis roosevelti | mammifère | non | 5 à 15 par km2 | hardes de 4 à 15 | aube et soir, couchés à midi | été : bois en velours, faons ; brame à venir en septembre | clairières et ruisseaux | broutent, boivent ; bois en velours l'été | distance (m) : 50 ; type : fuit ; action : tous lèvent la tête, puis s'en vont au pas ; au trot à 25 m ; si provoque : blessé ou acculé : fait face et peut frapper | jappements ; brame à partir de septembre | viande, peau, bois, dents | moyenne | carte:wapitis (silhouette) ; M:wapiti animé (dériver de bayou:cerf) |
| ours noir | Ursus americanus | mammifère | non | 0,3 à 1 par km2 | seul, ou mère et deux petits | 6-10 et 16-21 | été : aux baies et aux troncs pourris | baies et troncs pourris | fouille, retourne le bois, grimpe | distance (m) : 60 ; type : menace ; action : se dresse, puis s'éloigne ; si provoque : blessé, acculé ou serré de trop près : attaque | souffle, claquements de mâchoire | viande, graisse, peau | forte | bayou:ours_noir |
| chouette tachetée | Strix occidentalis | oiseau | non | 0,5 couple par km2 | seule | crépuscule et nuit | été : présent | branches basses | guette, tourne la tête | distance (m) : 12 ; type : ignore ; action : cligne, s'envole sans bruit à 6 m | hou hou-hou hou | rien | nulle | bayou:chouette (teintes) |
| grand polatouche | Glaucomys sabrinus | mammifère | non | 2 à 6 par ha | seul | nuit | été : présent | de tronc en tronc | plane sur 10 à 30 m | distance (m) : 8 ; type : fuit ; action : remonte en spirale derrière le tronc | petits cris | rien | nulle | M:écureuil volant |
| écureuil | Tamiasciurus douglasii | mammifère | non | 1 à 2 par ha | seul | 6-19 | été : présent | troncs | court, décortique des cônes, proteste | distance (m) : 8 ; type : fuit ; action : grimpe côté opposé | long cri roulé | rien | nulle | bayou:ecureuil |
| limace banane | Ariolimax columbianus | autre | non | 5 à 30 par ha | seule | temps humide | été : présent | litière et troncs | rampe | distance (m) : 0 ; type : ignore ; action : aucune | muette | rien | nulle | bayou:escargot (sans coquille : M:limace) |
| grand pic | Dryocopus pileatus | oiseau | non | 1 à 2 en vue | seul | 6-18 | été : présent | chicots | frappe, vol onduleux | distance (m) : 20 ; type : fuit ; action : change de tronc | tambour puissant, ricanement | rien | nulle | bayou:pic |
| cerf à queue noire | Odocoileus hemionus columbianus | mammifère | non | 5 à 12 par km2 | 1 à 5 | aube et soir | été : présent | clairières | broute en lisière | distance (m) : 30 ; type : fuit ; action : bonds | souffle | viande, peau, bois | faible | bayou:cerf (teintes) |
| puma | Puma concolor | mammifère | non | 1 pour 50 km2 | seul | aube, soir, nuit | été : présent | chaos rocheux | guette d'une corniche, traces et proies cachées | distance (m) : 60 ; type : fuit ; action : observe puis se retire ; si provoque : blessé, acculé ou serré de trop près : attaque | feulement, cri la nuit | peau, prime | forte | M:puma |
| martre d'Amérique | Martes americana | mammifère | non | 0,5 par km2 | seule | aube, soir, nuit | été : présent | troncs tombés | court dans les branches après les écureuils | distance (m) : 15 ; type : fuit ; action : grimpe et observe d'en haut | grognements | fourrure de prix | nulle | bayou:vison (grossi) |
| pékan | Pekania pennanti | mammifère | non | 0,2 par km2 | seul | crépuscule et nuit | été : présent | fourrés | chasse au sol et dans les troncs | distance (m) : 30 ; type : fuit ; action : disparaît | feulement | fourrure de prix | faible | bayou:vison (grossi) |
| tamia | Tamias striatus, Neotamias | mammifère | non | 3 à 10 par ha | seul | 7-18 | été : présent | souches | joues pleines, queue dressée | distance (m) : 4 ; type : approche ; action : vient près des sacs, file au geste | tchip répété | rien | nulle | bayou:ecureuil (petit, rayé) |
| castor de montagne | Aplodontia rufa | mammifère | non | colonies dans les ravins | seul | nuit | été : présent | bords de ruisseau | petit rongeur à terriers dans les ravins humides | distance (m) : 6 ; type : fuit ; action : rentre au terrier | sifflet bas | rien | nulle | M:petit rongeur |
| guillemot marbré | Brachyramphus marmoratus | oiseau | non | quelques couples | par deux | aube | été : présent | hautes branches moussues, vol à l'aube | niche sur les mousses des géants, file vers la mer au petit jour | distance (m) : 0 ; type : ignore ; action : indifférent | kîr-kîr haut dans la brume | rien | nulle | bayou:cormoran (petit) |
| geai de Steller | Cyanocitta stelleri | oiseau | non | 1 à 3 par ha | couples | 6-19 | été : présent | partout | huppe sombre, imite les rapaces | distance (m) : 8 ; type : fuit ; action : sautille de branche en branche | shaack rauque | rien | nulle | bayou:geai (teintes) |
| roitelets et troglodytes des forêts | Regulus, Troglodytes pacificus | oiseau | non | 3 à 10 par ha | seuls ou couples | 6-19 | été : présent | fougères | très petits, chant interminable | distance (m) : 5 ; type : fuit ; action : disparaît sous les fougères | cascade de notes | rien | nulle | M:passereau |
| grive à collier et grive solitaire | Ixoreus naevius, Catharus guttatus | oiseau | non | 2 à 6 par ha | seules | aube et soir | été : présent | sous-bois sombre | chantent invisibles sous la voûte | distance (m) : 10 ; type : fuit ; action : vol bas | flûte à une note, trille | rien | nulle | M:passereau |
| gélinotte huppée | Bonasa umbellus | oiseau | non | 3 à 8 par km2 | seule | 6-19 | été : présent | lisières | tambourine des ailes sur un tronc | distance (m) : 10 ; type : fuit ; action : explose des feuilles | tambourinement sourd | viande, plumes | nulle | M:gallinacé sauvage |
| couleuvres (rayée, verte, roi) | Thamnophis, Opheodrys, Lampropeltis | reptile | non | 1 à 3 par ha | seules | 8-18 | été : présent | clairières | traversent les chemins | distance (m) : 3 ; type : fuit ; action : filent dans l'herbe | froissement | rien | nulle | bayou:couleuvre |
| triton rugueux | Taricha granulosa | amphibien | non | 10 à 50 par ha | seul | temps humide | été : présent | litière et sentiers | marche à découvert, ventre orange | distance (m) : 1 ; type : ignore ; action : se cambre et montre son ventre | muet | rien (toxique) | faible | bayou:salamandre (brune, ventre orange) |
| salamandres de montagne | Plethodon, Desmognathus, Dicamptodon | amphibien | non | 20 à 100 par ha | seules | nuit et pluie | été : présent | ruisseaux et bois pourri | sous les souches et les pierres du ruisseau | distance (m) : 1 ; type : fuit ; action : se glisse sous la pierre | muettes | rien | nulle | bayou:salamandre |
| grenouille à queue | Ascaphus truei | amphibien | non | quelques-unes | seule | nuit | été : présent | torrent froid | dans les torrents froids | distance (m) : 2 ; type : fuit ; action : se laisse emporter | muette | rien | nulle | bayou:rainette (brune) |
| rainettes | Hyla, Pseudacris | amphibien | non | chœurs | chœurs | soir et nuit | été : présent | mares de chablis | collées aux feuilles, chantent après la pluie | distance (m) : 2 ; type : ignore ; action : se taisent dans un rayon de 5 m | chœur strident | rien (appâts) | nulle | bayou:rainette |
| truite fardée et arc-en-ciel | Oncorhynchus clarkii, O. mykiss | poisson | non | quelques-unes par vasque | bancs lâches | 6-20 | été : présent | ruisseau | face au courant, gobages | distance (m) : 4 ; type : fuit ; action : s'écartent | gobages | pêche : chair | nulle | bayou:poisson (truite) |
| saumon kéta et coho | Oncorhynchus keta, O. kisutch | poisson | non | rares | bancs | 0-24 | été : quelques saumons en avance | ruisseau (montaison d'automne à venir) | remontent et sautent dans les ruisseaux | distance (m) : 3 ; type : fuit ; action : se dispersent | sauts, éclaboussures | pêche : chair, œufs | nulle | bayou:poisson (saumon) |
| escargots | Polygyra, Neohelix | autre | non | 1 à 5 par m2 humide | nombreux après la pluie | temps humide | été : présent | troncs | sur les troncs et les murs | distance (m) : 0 ; type : ignore ; action : rentre | muets | rien | nulle | bayou:escargot |
| fourmis | Camponotus, Atta, Pogonomyrmex | insecte | non | nids dans les troncs | colonnes | 6-19 | été : présent | troncs morts | longues files et fourmilières | distance (m) : 0 ; type : ignore ; action : mordent si on s'y tient | muettes | rien | faible | bayou:fourmi |
| moustiques | Aedes, Anopheles, Culex | insecte | non | nuées près de l'eau | nuages | soir et aube surtout | été : présent | sous-bois humide | tournent autour de la tête et des lampes | distance (m) : 0 ; type : attaque ; action : piquent ; la moustiquaire et la fumée les éloignent | zonzon aigu | rien | faible | bayou:moustique (particules) |
| papillons de jour | Papilio, Colias, Vanessa | insecte | non | quelques-uns | seuls ou nuages aux flaques | 9-18 | été : présent | trouées de lumière | volettent sur les fleurs | distance (m) : 2 ; type : fuit ; action : s'écartent | muets | rien | nulle | bayou:papillon_tigre |
| araignées tisseuses | Trichonephila clavipes, Argiope, Araneus | autre | non | 1 par 100 m2 | seules | 0-24 | été : présent | entre les fougères | grandes toiles en travers des passages | distance (m) : 0,5 ; type : fuit ; action : monte au bord de la toile | muettes | rien | faible | bayou:araignee |
| sauterelles, criquets et grillons | Acrididae, Gryllidae | insecte | non | quelques-uns | innombrables | 0-24 | été : présent | clairières | jaillissent devant les pas | distance (m) : 1 ; type : fuit ; action : sautent | stridulations | appât de pêche | nulle | bayou:criquet, sauterelle |
| mules | Equus asinus x caballus | mammifère | oui | 4 à 8 | seules ou par paires | 6-23 | été : présent | camp de trappeurs | tirent charrettes et charrues, attendent tête basse | distance (m) : 3 ; type : ignore ; action : s'ébrouent, tournent la tête | grelots, sabots, braiment | bête d'un habitant | faible | ville:mule |
| chiens de chasse | Canis familiaris | mammifère | oui | 3 à 6 | 1 à 4 | 0-24 | été : présent | camp de trappeurs | attachés au camp, donnent de la voix | distance (m) : 10 ; type : approche ; action : aboient, tirent sur la chaîne | aboiements | rien (animal de compagnie) | faible | bayou:chien |

### Chemins

- **chemin de terre** : matière : terre rouge sombre et aiguilles, piste de débardage ; couleur : #8A6044 ; largeur (m) : 3,5 ; bords : ornières profondes, rondins de calage
- **sentier** : matière : tapis d'aiguilles et d'écorces, très souple ; couleur : #8A6044 ; largeur (m) : 1 ; bords : oxalis, fougères-épées
- **sente** : matière : passage entre les troncs, à peine tassé ; couleur : #946C4E ; largeur (m) : 0,35 ; bords : aucun
- **ouvrages** : passerelle taillée dans un tronc abattu, trouée sciée à travers un géant couché, pont de rondins
- **reperes** : blazes à la hache sur les troncs (entaille claire à 1,5 m)

## Villages et fermes

| N° | Nom | Rang | Bloc | X, y | Maisons | Type | Activité |
|---|---|---|---|---|---|---|---|
| V1 | Shingle Ring | hameau | L11 | -2720, 2330 | 10 | camp de fendeurs de bardeaux sous les géants | fente des bardeaux, débardage au treuil |
| V2 | Two Axes Clearing | ferme | J11 | -3861, 2490 | 1 |  |  |

<details><summary>V1 Shingle Ring</summary>

- **id** : h_bardeaux
- **emprise** : 140
- **maisons** : 10
- **forme** : cercle
- **type** : camp de fendeurs de bardeaux sous les géants
- **style** : cabanes en cercle autour d'une souche géante devenue plancher de danse, abris adossés aux troncs
- **matériaux** : bardeaux fendus, écorce, rondins
- **couleurs** : #7A3E28, #A5673F, #5C6B46
- **repère** : nom : le grand mât d'abattage et son câble ; hauteur (m) : 35
- **activité** : fente des bardeaux, débardage au treuil
- **publics** : comptoir de fourrures, forge, cantine, puits
- **métiers** : fendeurs de bardeaux, bûcherons, trappeurs, cuisinier
- **champs** : potager, pommes de terre
- **bêtes** : mules, porcs, chiens
- **communauté** : bûcherons blancs, noirs et scandinaves
- **habitudes** : cuisine : galettes, lard et café noir ; musique : harmonica, scie musicale ; fete : le concours de hache du 4 juillet ; marche : le muletier du samedi
- **odeurs** : bois rouge frais, résine, fumée
- **sons** : coins et maillets, treuil à vapeur, chute d'un arbre
- **habitants** : Payés à la pièce, en bons de la compagnie.
- **eau** : source
- **poi** : h_bardeaux

</details>

<details><summary>V2 Two Axes Clearing</summary>

- **id** : f03_02
- **emprise** : 70
- **maisons** : 1
- **forme** : cour
- **style** : maison de bardeaux fendus, clôtures de souches
- **matériaux** : bardeaux, écorce
- **couleurs** : #7A3E28, #5C6B46
- **publics** : puits
- **métiers** : bûcherons, fermiers
- **champs** : potager, pommes de terre
- **bêtes** : porcs, chiens, mules
- **habitants** : Famille de bûcherons sur un lopin défriché à la main.
- **statut** : propriétaire
- **eau** : puits

</details>

## Haut lieu

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| H1 | The Hollow Giant | I10 | -4484, 2904 | 60 | Séquoia vivant de 7 m de diamètre, ouvert de part en part à la base par d'anciens feux de foudre : passage de 2,5 m de haut aux parois noircies et luisantes, contreforts moussus, cime à 80 m. On le traverse à pied. | Rayons dans la brume de 6 h à 9 h ; écureuils sur l'écorce, chauves-souris dans la voûte le soir ; craquements du tronc quand le vent souffle en haut. | précisé |

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | Big Stump Camp | K11 | -3321, 2399 | 45 | Dortoir de planches brutes sur patins, cantine à longue table, forge, treuil à vapeur sur poutres, piles de scies à deux poignées et route de rondins vers la rivière. Le bois part par l'eau, le camp se tient au bord. | Quinze bûcherons : gong à 5 h 30, scies et cris de 7 h à 17 h, soupe, puis accordéon et linge qui sèche près du poêle ; mules à l'attache. | précisé |
| L2 | Fire Lookout Perch | F10 | -5842, 2822 | 45 | Cabine vitrée perchée sur quatre poteaux de 15 m haubanés, échelle à paliers, fil téléphonique sur isolateurs, cabane et citerne au pied. Sur la crête d'où l'on voit toutes les fumées de la vallée. | Un guetteur de juin à octobre : tour d'horizon aux jumelles toutes les heures, sonnerie du téléphone, lampe jusqu'à 22 h. | précisé |
| L3 | Mossback Trappers' Camp | H9 | -4550, 3470 | 60 | Cinq cabanes de rondins calfatées de mousse autour d'un foyer, peaux tendues sur des cadres, toboggans et traîneau, cache à vivres perchée sur quatre pieux. Installé près de l'eau et des pistes, sous les géants qui coupent le vent. | Trois ou quatre trappeurs : départ à l'aube, camp presque vide à midi, écorçage et réparation des pièges le soir autour du feu ; harmonica, geais chapardeurs. En été ils fendent du bardeau. | précisé |
| L4 | Shingle Ring | L11 | -2720, 2330 | 140 | Hameau de 10 maisons : camp de fendeurs de bardeaux sous les géants. Repère : le grand mât d'abattage et son câble. Activité : fente des bardeaux, débardage au treuil. Style : cabanes en cercle autour d'une souche géante devenue plancher de danse, abris adossés aux troncs. Bâtiments : comptoir de fourrures, forge, cantine et puits. Payés à la pièce, en bons de la compagnie. | Coins et maillets, treuil à vapeur, chute d'un arbre ; odeurs : bois rouge frais, résine, fumée. Cuisine : galettes, lard et café noir ; musique : harmonica, scie musicale ; fête : le concours de hache du 4 juillet ; marché : le muletier du samedi. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Botanist's Stair | I10 | -4172, 2815 | 15 | Chevilles de fer en spirale autour d'un tronc et plate-forme de planches à 30 m, corde et poulie, abri à instruments au pied. Un naturaliste y étudie la cime ; la poulie claire se voit d'en bas. | De jour, carnet et panier qui montent ; la nuit, écureuils volants autour de la plate-forme. | précisé |
| 2 | Clawed Snag | J10 | -3570, 2924 | 15 | Chicot rouge éventré, lambeaux d'écorce, griffures parallèles jusqu'à 2 m, baies à côté. Un ours y cherche des fourmis. | Un ours noir de 6 h à 10 h ou au soir, grognements et bois qui éclate. | précisé |
| 3 | Eagle Eyrie | E9 | -6002, 3340 | 15 | Amas de branches de 1,5 m sur une saillie, coulures blanches qui la désignent de loin. Une paroi face au vent, avec vue sur tout le cirque. | Le couple plane de 9 h à 16 h, cri aigu toutes les quelques minutes. | précisé |
| 4 | Elk Wallow | K10 | -3462, 2713 | 15 | Creux de boue piétinée de 8 m, jeunes arbres écorcés par les bois, empreintes larges comme la main. Fond de vallon où l'eau stagne. | Une harde à l'aube et au crépuscule, appels aigus, bruit de vase. | précisé |
| 5 | Giant Burl | J11 | -3762, 2342 | 15 | Excroissance bosselée de 2,5 m sur un tronc, à moitié sciée : traces de passe-partout et échafaudage pourri. Ce bois veiné se vend cher pour les meubles. | Frelons et écureuils ; on entend la forêt craquer. | précisé |
| 6 | Goat Ledge | F9 | -5996, 3174 | 15 | Corniche étroite en écharpe sur une paroi grise, poils blancs accrochés aux saillies, crottes et lit de poussière. Refuge hors de portée des prédateurs. | Une chèvre des neiges et son petit immobiles de longs moments, surtout le matin. | précisé |
| 7 | Humming Tree | L10 | -2777, 2764 | 15 | Fente étroite à 3 m dans un tronc, coulées de cire sombre, traces d'échelle. Un essaim sauvage occupe une cheminée du bois. | Bourdonnement audible à 10 m de 9 h à 18 h ; parfois un homme avec un enfumoir. | précisé |
| 8 | Nine Sisters Ring | H10 | -4934, 2802 | 15 | Neuf jeunes séquoias en cercle parfait de 12 m autour d'un creux moussu, seul pilier de lumière dans l'ombre. Ce sont les rejets d'une mère disparue. | Silence, rayons le matin, grive au chant flûté à l'aube et au soir. | précisé |
| 9 | Orange Boulders | D9 | -6502, 3193 | 15 | Groupe de blocs entièrement vêtus de lichen orange vif, seule couleur dans le gris et le blanc, visibles du bas de la pente. Des oiseaux perchés là les engraissent. | Bruants des neiges et un faucon de passage vers midi. | précisé |
| 10 | Root Wall | G11 | -5023, 2380 | 15 | Galette de racines et de terre rouge dressée à 7 m par un géant tombé, mare dans le trou, fougères sur la crête ; la clairière claire la signale. Des racines larges mais peu profondes, un sol détrempé, une tempête. | Grenouilles le soir, roitelets dans les radicelles. | précisé |
| 11 | Rosebay Gap | K10 | -3001, 2892 | 15 | Trouée ouverte par une chute d'arbres, rhododendrons en fleurs de 4 m, lumière franche au sol. La forêt se refait là où le ciel s'ouvre. | Colibris et bourdons de 9 h à 17 h. | précisé |
| 12 | Scratched Ledges | E9 | -6258, 3231 | 15 | Dalles arrondies, lisses comme du savon, striées de sillons parallèles, sur une trentaine de mètres ; elles brillent de loin au soleil bas. La trace du passage d'un ancien glacier. | Lagopèdes et bruants des neiges qui courent sur la roche ; personne. | précisé |
| 13 | Shake Stacks | J10 | -3980, 2585 | 15 | Cordes de bardeaux roux fendus, liés par bottes, billot, maillet et lame à fendre, tapis de copeaux odorants. Le bois de séquoia se fend droit et ne pourrit pas. | Coups de maillet réguliers de 8 h à 16 h, un homme et un enfant qui empile. | précisé |
| 14 | Skid Road | I10 | -4185, 2591 | 15 | Traverses de troncs à demi enterrées sur 60 m, luisantes de vieille graisse, creusées d'une gouttière par les câbles, oxalis entre elles. Ancienne voie de traîne des grumes. | Limaces bananes, geais ; personne. | précisé |
| 15 | Stump House | K11 | -3218, 2220 | 15 | Souche creuse de 4,5 m de large coiffée d'un toit de bardeaux, porte de planches, fenêtre à un carreau, tuyau de poêle. Un fendeur de bardeaux s'est logé dans ce qu'avait laissé la coupe. | Fumée matin et soir, un chat ; l'homme rentre vers 18 h. | précisé |
| 16 | Summer Herders' Hut | F9 | -5753, 3199 | 15 | Abri de pierre sèche à moitié enterré (3 x 2 m), toit de grandes dalles, seuil noirci de suie, enclos rond à côté. Sert l'été quand les moutons montent sur les replats. | Vide en cette saison ; chocards et corbeau sur le muret. | précisé |
| 17 | The Half-Felled Giant | H10 | -4620, 2790 | 15 | Séquoia vivant à l'entaille d'abattage large comme une porte, planches d'échafaud encore plantées, coin de fer rouillé, bourrelets d'écorce qui referment la plaie. Abattre aurait brisé ce bois trop creux : on a renoncé. | Écureuils qui protestent, résine qui perle aux heures chaudes. | précisé |
| 18 | Thousand-Ring Slab | K11 | -3462, 2489 | 15 | Disque de tronc de 4 m dressé sur des cales sous un auvent, cernes comptés à la craie et petites fiches clouées. Des forestiers l'ont gardée pour montrer l'âge de ces arbres. | Un garde y explique parfois à un visiteur ; mésanges, odeur de bois. | précisé |
| 19 | Three-Bed Hollow | G11 | -5177, 2463 | 15 | Base évidée par le feu, assez haute pour s'y tenir debout : litières de fougères, foyer de pierres, bidon pendu à un clou. Les gens de passage y dorment au sec. | Braises tièdes le matin ; geai gris qui fouille, personne à midi. | précisé |
| 20 | Toadstool Rocks | H11 | -4876, 2252 | 15 | Peuple de petites roches en champignons de 1 à 3 m sur un replat pâle à la lisière de l'herbe. Deux couches de dureté différente. | Lézards à collier, sauterelles. | précisé |
| 21 | Trestle Flume | L10 | -2930, 2598 | 15 | Canal de planches en V sur chevalets de 6 m qui traverse un vallon, barbes de mousse, fuites en rideau. Il flottait le bois fendu jusqu'à la rivière. | L'eau chante dedans toute la journée ; merles, gouttes au soleil. | précisé |
| 22 | Trout Jam | J9 | -3622, 3154 | 15 | Fouillis de troncs énormes en travers de la rivière, vasque verte profonde en amont, gravier roux en aval ; on traverse sur le plus gros tronc. Les crues ont entassé là ce que la forêt lâche. | Truites visibles, loutre parfois, grondement d'eau filtrée. | précisé |
| 23 | Woods Locomotive | K9 | -3103, 3084 | 15 | Petite locomotive à engrenages verticaux, rouillée, arrêtée sur un bout de voie mangée de fougères, deux wagons plats à traverses. La ligne a été déposée, la machine ne valait pas le transport. | Un nid dans la cheminée ; écureuils sur la cabine. | précisé |

## Blocs

<details><summary>30 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux | Eaux |
|---|---|---|---|---|---|
| C9 | décor | -27 à 1057 | 0 % | campagne 76 %, alpin 24 % | mer 66 % |
| D9 | jouable | 165 à 1058 | 29 % | campagne 12 %, alpin 86 % |  |
| E9 | jouable | 665 à 1006 | 47 % | alpin 96 % |  |
| F9 | jouable | 495 à 868 | 42 % | alpin 49 %, geants 51 % |  |
| G9 | jouable | 305 à 877 | 23 % | geants 97 % |  |
| H9 | jouable | 253 à 738 | 24 % | geants 100 % |  |
| I9 | jouable | 244 à 666 | 35 % | geants 100 % |  |
| J9 | jouable | 225 à 494 | 52 % | geants 100 % | rivière 6 % |
| K9 | jouable | 215 à 731 | 30 % | geants 100 % |  |
| L9 | jouable | 262 à 891 | 11 % | alpin 22 %, geants 74 % |  |
| C10 | jouable | -12 à 1005 | 10 % | campagne 80 %, alpin 20 % | mer 17 % |
| D10 | jouable | 411 à 1002 | 21 % | campagne 25 %, alpin 55 %, geants 20 % |  |
| E10 | jouable | 323 à 797 | 27 % | alpin 12 %, geants 88 % |  |
| F10 | jouable | 305 à 767 | 29 % | geants 95 % |  |
| G10 | jouable | 219 à 524 | 36 % | geants 100 % |  |
| H10 | jouable | 210 à 446 | 64 % | geants 100 % |  |
| I10 | jouable | 216 à 403 | 68 % | geants 100 % |  |
| J10 | jouable | 218 à 383 | 75 % | geants 100 % | rivière 1 % |
| K10 | jouable | 197 à 487 | 69 % | geants 100 % | rivière 6 % |
| L10 | jouable | 232 à 478 | 55 % | geants 100 % |  |
| C11 | décor | -19 à 567 | 1 % | campagne 47 %, mouille 53 % | mer 71 % |
| D11 | jouable | -6 à 560 | 19 % | campagne 16 %, mouille 81 % | mer 3 % |
| E11 | jouable | -4 à 521 | 17 % | geants 23 %, mouille 77 % | mer 7 % |
| F11 | jouable | -4 à 454 | 26 % | geants 59 %, mouille 41 % | mer 2 % |
| G11 | jouable | 143 à 454 | 57 % | geants 59 %, sec 41 % |  |
| H11 | jouable | 145 à 338 | 65 % | geants 22 %, sec 78 % |  |
| I11 | jouable | 213 à 344 | 86 % | geants 44 %, sec 56 % |  |
| J11 | jouable | 174 à 327 | 80 % | geants 48 %, sec 52 % |  |
| K11 | jouable | 159 à 295 | 81 % | geants 62 %, sec 38 % | rivière 9 % |
| L11 | jouable | 179 à 294 | 92 % | campagne 36 %, geants 62 % |  |

</details>
