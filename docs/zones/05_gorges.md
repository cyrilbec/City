# 5. Gorges

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Gorges](cartes/05_gorges.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m.

## Fiche

| | |
|---|---|
| Rectangle | blocs M9 à O16, soit 1,5 x 4 km ; x de -2500 à -1000, y de -500 à 3500 (mètres de la carte) |
| Surface | 6,0 km², dont 5,2 de terre |
| Altitude | de 48 à 965 m |
| Milieux naturels (sur terre) | gorges 27 %, sec 27 %, campagne 17 %, alpin 13 %, monts 9 %, lac 5 %, prairies 2 % |
| Chemins | sentier 9,1 km, route 4,3 km, chemin de terre 1,0 km, rue de village 0,6 km |
| Habitat | 1 bourg, 2 fermes |
| Points d'intérêt | 20 |
| Contenu dans Unreal | relief et formes provisoires |
| Migration | à faire |
| Fiche | `monde/zones/05_gorges/zone.json` |

## Voisines

| Zone | Limite commune | Fondu (m) | Ce qui change |
|---|---|---|---|
| [Terres rouges](06_terres_rouges.md) | 2,5 km | 700 | plateau à genévriers, mêmes bancs de roche ; chaleur et poussière |
| [Monts de la Brume](04_monts_de_la_brume.md) | 2,0 km | 500 | érables puis genévriers ; moins de brume |
| [Grand lac](07_grand_lac.md) | 2,0 km | 500 | saules au bord de l'eau ; l'air redevient doux |
| [Hautes montagnes](01_hautes_montagnes.md) | 1,5 km |  |  |
| [Forêt des géants](03_foret_des_geants.md) | 1,5 km | 600 | lisière et garrigue sèche avant la forêt |
| [Prairies fleuries](09_prairies_fleuries.md) | 1,5 km |  |  |

## Ambiance

- **Saison** : été
- **Plus beau moment** : midi : le soleil touche l'eau émeraude
- **Haut lieu** : La cascade derrière laquelle on passe, puis les sources chaudes
- **Flore** : genévriers, capillaires des parois, saules
- **Faune** : loutres, truites, faucons pèlerins, chauves-souris, mouflon du désert, lézard à collier et lézard des palissades, grand héron, castor, bassaris (chat à queue annelée), puma, lynx roux, mouffette tachetée, raton laveur, écureuil des rochers, tamia, cerf mulet, aigle royal, urubu à tête rouge, troglodyte des canyons et des cactus, cincle d'Amérique, martinet à gorge blanche, hirondelles, grand-duc d'Amérique, rainette des canyons, crapauds, crotale de l'Ouest, serpent-ratier et taureau, saumon du Colorado et chevesne bossu, libellules et demoiselles, papillons de jour, moustiques, scorpion, tarentule, âne marron des mines, mules
- **État de la fiche** : ébauche

### Sol

- **relief** : marches rocheuses de 0,3 à 2 m, vires, blocs tombés
- **mouillure** : sec en haut ; suintements noirs sur les parois, sol trempé derrière la cascade
- **transitions** : plateau : herbe jaune et genévriers vers les terres rouges ; vers le lac : saules et herbe verte sur 500 m

*matières*

| Matière | Part (%) | Couleur | Texture | Où |
|---|---|---|---|---|
| grès ocre et beige en bancs | 40 | #B48A5A | montagne:rock_face_03 (teinte ocre) | parois et vires, mêmes bancs que les terres rouges |
| sable et graviers | 20 | #C8A878 | montagne:dry_river_pebbles | fond du canyon |
| terre sèche caillouteuse | 25 | #A07850 | montagne:rocky_trail_02 | plateau |
| travertin des sources | 5 | #D8CCA8 | M:travertin (vasques, concrétions) | sources chaudes |
| mousse et limon humides | 10 | #5A7240 | montagne:mossy_rock | au bord de l'eau et sous les suintements |

### Arbres

| Espèce | Nom latin | Hauteur (m) | Tronc (cm) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| genévrier des plateaux | Juniperus osteosperma | 2 à 6 | 20 à 60 | 80 à 300 | #4E6240, #8A7A64 | carte:genevrier ; M:genévrier à tronc torse et écorce filandreuse | plateau et vires |
| pin pignon | Pinus edulis | 3 à 9 | 20 à 50 | 30 à 120 | #46603C | montagne:mt_pin (réduit, plus dense) | plateau |
| peuplier de Fremont | Populus fremontii | 10 à 22 | 40 à 120 | 10 à 60 | #7E9A40, #B8B096 | M:peuplier (feuillage clair et mobile) | fond du canyon |
| saule | Salix exigua, S. gooddingii | 2 à 9 |  | 100 à 600 | #8EA860 | carte:saule ; M:saule de rivière détaillé | rives, en fourrés |

### Arbustes

| Espèce | Nom latin | Hauteur (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|
| sauge et rabbitbrush | Artemisia tridentata, Ericameria | 0,4 à 1,5 | 800 à 2500 | #8E9C7E, #C8A828 | carte:sauge ; M:armoise détaillée | plateau et talus |
| chêne arbustif | Quercus gambelii | 1 à 4 | 100 à 500 | #5A7034 | bayou:shrub_02 ; M:chêne nain | ravins frais |

### Herbes et fleurs

| Espèce | Nom latin | Hauteur (m) | Touffes (m)2 | Couvert (%) | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| capillaire des suintements | Adiantum capillus-veneris | 0,1 à 0,4 | 6 | 60 | #6A9A48 | M:capillaire (jardins suspendus) | parois humides, derrière la cascade |
| herbe sèche | Bouteloua, Achnatherum | 0,2 à 0,6 | 4 | 20 | #C0A060 | montagne:mt_herbe_seche | plateau |
| prêle et jonc | Equisetum, Juncus | 0,3 à 1 | 3 | 30 | #5E8A4A | montagne:mt_jonc ; M:prêle | sources |

### Litière et bois mort

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| bois flotté coincé | 0,5 à 5 | 10 à 60 | #A89878 | montagne:mt_tronc, mt_branches (teinte pâle) | au-dessus de l'eau, amas sur les blocs |
| genévriers morts tordus | 1 à 4 | 3 à 15 | #9A8A74 | M:genévrier mort | plateau |
| feuilles de peuplier et brindilles | 0,03 à 0,1 | 2000 à 8000 | #B89A48 | montagne:mt_feuilles_mortes | sous les peupliers |

### Rochers

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| blocs éboulés anguleux | 1 à 8 | 20 à 100 | #A88058 | montagne:mt_bloc, mt_parm_d (teinte ocre) | pied des parois |
| galets polis | 0,1 à 0,6 | 2000 à 8000 | #B8A488 | montagne:mt_galet | lit et grèves |
| parois stratifiées de 30 à 190 m | 30 à 190 | 1 à 2 | #B07A50 | montagne:mt_paroi_* (teinte) ; falaises procédurales à strates | les deux rives |
| cheminées de fée | 3 à 15 | 0,5 à 3 | #BE8A5E | M:cheminée de grès | rebords du plateau |

### Eau

| Type | Couleur | Voit jusqu a (m) | Profondeur (m) | Mouvement | Rives |
|---|---|---|---|---|---|
| rivière de gorge | émeraude #14A086 | 3 | 0,5 à 6 | vasques calmes et rapides à 2-4 m/s | plages de sable, saules, blocs |
| sources chaudes (38 à 42 °C) | turquoise laiteux #6AC8BC | 1 | 0,3 à 1,2 | bulles, débordements en nappe | travertin blanc et ocre, vapeur |
| cascade que l'on traverse par derrière | blanc | 0,5 | 1 à 4 | rideau de 20 à 40 m, embruns | vire glissante, capillaires |

### Vent

- **direction** : dans l'axe du canyon
- **moyenne (m)s** : 1 à 4
- **rafales (m)s** : 8 à 15
- **selon l heure** : montant le jour, descendant la nuit ; fort sur le plateau
- **effets** : poussière sur le plateau, embruns déviés, vapeur des sources couchée

### Météo

- **température (°C)** : aube : 12 à 16 ; après-midi : 28 à 34
- **temps (%)** : dégagé : 65 ; nuageux : 20 ; couvert : 5 ; orage : 10
- **brume** : vapeur des sources à l'aube ; air clair sinon (visibilité de plus de 5 km)
- **pluie neige** : orages brefs de fin d'après-midi en juillet-août
- **particules** : poussière du plateau, vapeur, moucherons sur l'eau
- **lumière** : midi : soleil jusqu'à l'eau émeraude ; reflets orange d'une paroi sur l'autre

### Sons

| Son | Genre | Heures | Portée (m) | Cadence | Fichier |
|---|---|---|---|---|---|
| rivière dans le canyon, avec écho | localisé | 0-24 | 150 | boucle | montagne:mt_torrent ; M:réverbération de canyon |
| cascade | localisé | 0-24 | 250 | boucle | montagne:mt_chute |
| sources chaudes : bulles et ruissellement | localisé | 0-24 | 30 | boucle | M:sources chaudes |
| troglodyte des canyons (cascade de notes) | ponctuel | 5-11 | 200 | toutes les 20 à 90 s | M:troglodyte des canyons |
| cri de faucon renvoyé par les parois | ponctuel | 8-18 | 300 | toutes les 2 à 5 min | M:faucon |
| cigales du plateau | fond | 11-18 |  | boucle | synthese:fond_insectes_jour ; bayou:bayou_cigale_0 |
| chauves-souris et grenouilles de canyon | ponctuel | 20-5 | 60 | fréquent | M:rainette des canyons |
| vent dans la gorge | fond | 0-24 |  | boucle | synthese:vent |

### Comportement des bêtes

| Espèce | Nom latin | Classe | Domestique | Effectif | Groupe | Heures | Saison | Habitat | Comportement | Reaction joueur | Sons | Chasse | Dangerosite | Modèle |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| loutre de rivière | Lontra canadensis | mammifère | non | 2 à 4 | famille | aube et soir | été : présent | vasques | glissades, plongeons, poisson mangé sur un rocher | distance (m) : 20 ; type : fuit ; action : têtes dressées, puis plongent | sifflements, gazouillis | fourrure de prix | faible | bayou:loutre |
| faucon pèlerin | Falco peregrinus | oiseau | non | 1 couple par 3 km de gorge | couple | 7-18 | été : présent | corniches | piqués, cris près de l'aire | type : menace ; action : crie si on approche à 30 m de l'aire | cris saccadés | plumes | faible | bayou:buse ; bayou:buse (faucon, teintes) |
| chauve-souris | Antrozous pallidus, Myotis | mammifère | non | nuées de 50 à 300 | colonie | crépuscule et nuit | été : présent | grotte derrière la cascade | sortent en ruban, chassent au ras de l'eau | distance (m) : 3 ; type : ignore ; action : évitent | froissement, clics | rien | nulle | bayou:chauve_souris |
| mouflon du désert | Ovis canadensis nelsoni | mammifère | non | 1 harde de 4 à 8 | harde | 6-10 et 16-19 | été : présent | vires | descendent boire | distance (m) : 45 ; type : fuit ; action : remontent la paroi | bêlement, pierres qui roulent | viande, peau, trophée | faible | M:mouflon animé |
| lézard à collier et lézard des palissades | Crotaphytus, Sceloporus | reptile | non | 20 à 60 par ha au soleil | seuls | 9-18 | été : présent | blocs chauds | pompes sur les rochers | distance (m) : 3 ; type : fuit ; action : filent dans une fente | grattement | rien | nulle | bayou:salamandre (forme) ; M:lézard |
| truite | Oncorhynchus clarkii | poisson | non | bancs visibles en eau claire | bancs | 6-20 | été : présent | vasques | face au courant, gobages | distance (m) : 4 ; type : fuit ; action : s'écartent | gobages | pêche : chair | nulle | bayou:poisson |
| grand héron | Ardea herodias | oiseau | non | 1 à 2 | seul | 6-19 | été : présent | grèves | pêche | distance (m) : 18 ; type : fuit ; action : remonte la gorge en vol | frahnk rauque | rien | nulle | bayou:heron_guet |
| castor | Castor canadensis | mammifère | non | 1 à 2 familles | famille | soir, nuit, aube | été : présent | saules du fond | nage, tire des branches, bâtit | distance (m) : 25 ; type : fuit ; action : claque la queue et plonge | claquement de queue, grignotement | fourrure, viande | nulle | M:castor |
| bassaris (chat à queue annelée) | Bassariscus astutus | mammifère | non | 0,5 par km2 | seul | nuit | été : présent | parois et camp | grimpe les parois, visite les camps | distance (m) : 8 ; type : approche ; action : curieux, reste hors de portée | petits aboiements | fourrure | nulle | M:bassaris |
| puma | Puma concolor | mammifère | non | 1 pour 100 km2 | seul | aube, soir, nuit | été : présent | corniches | guette d'une corniche, traces et proies cachées | distance (m) : 60 ; type : fuit ; action : observe puis se retire ; si provoque : blessé, acculé ou serré de trop près : attaque | feulement, cri la nuit | peau, prime | forte | M:puma |
| lynx roux | Lynx rufus | mammifère | non | 0,2 par km2 | seul | aube, soir, nuit | été : présent | talus | traverse un chemin, guette | distance (m) : 30 ; type : fuit ; action : disparaît sans bruit | feulement, cri la nuit | fourrure | faible | bayou:lynx_roux |
| mouffette tachetée | Spilogale gracilis | mammifère | non | rare | seule | nuit | été : présent | éboulis | se dresse sur les pattes avant | distance (m) : 5 ; type : menace ; action : fait le poirier puis asperge | sifflements | fourrure | faible | bayou:mouffette (taches) |
| raton laveur | Procyon lotor | mammifère | non | 2 à 5 par km de rivière | seul ou mère et jeunes | soir et nuit | été : présent | grèves | fouille l'eau et les déchets | distance (m) : 8 ; type : fuit ; action : grimpe ou file | chuintements, cris de dispute | viande, fourrure | faible | bayou:raton |
| écureuil des rochers | Otospermophilus variegatus | mammifère | non | 3 à 8 par ha | petites colonies | 7-18 | été : présent | blocs | guette sur un bloc | distance (m) : 10 ; type : fuit ; action : file dans une fente | sifflet aigu | rien | nulle | bayou:ecureuil (gris moucheté) |
| tamia | Tamias striatus, Neotamias | mammifère | non | 3 à 10 par ha | seul | 7-18 | été : présent | genévriers | joues pleines, queue dressée | distance (m) : 4 ; type : approche ; action : vient près des sacs, file au geste | tchip répété | rien | nulle | bayou:ecureuil (petit, rayé) |
| cerf mulet | Odocoileus hemionus | mammifère | non | 3 à 8 par km2 | 1 à 6 | aube et soir | été : présent | replats | grandes oreilles, bonds à quatre pattes | distance (m) : 40 ; type : fuit ; action : s'arrête pour regarder puis rebondit | souffle | viande, peau, bois | faible | bayou:cerf (grandes oreilles) |
| aigle royal | Aquila chrysaetos | oiseau | non | 1 couple | seul ou couple | 9-17 | été : présent | au-dessus du canyon | plane en grands cercles, pique sur les lièvres | distance (m) : 0 ; type : ignore ; action : indifférent | cri aigu rare | plumes | faible | M:rapace planeur |
| urubu à tête rouge | Cathartes aura | oiseau | non | 3 à 8 | 3 à 10 en ronde | 10-18 | été : présent | ascendances | cercles lents, ailes en V | distance (m) : 10 ; type : fuit ; action : s'envole de la charogne | souffle, grognements | rien | nulle | bayou:vautour |
| troglodyte des canyons et des cactus | Catherpes mexicanus, Campylorhynchus | oiseau | non | 1 couple par 200 m de paroi | seul ou couple | 5-11 | été : présent | parois | court sur la paroi | distance (m) : 8 ; type : fuit ; action : passe de l'autre côté du rocher | cascade descendante de notes | rien | nulle | M:passereau |
| cincle d'Amérique | Cinclus mexicanus | oiseau | non | 2 à 6 | seul ou couple | 7-18 | été : présent | rapides | hoche la tête, marche sous l'eau du torrent | distance (m) : 10 ; type : fuit ; action : suit le torrent au ras | chant clair par-dessus le bruit de l'eau | rien | nulle | M:passereau |
| martinet à gorge blanche | Aeronautes saxatalis | oiseau | non | 20 à 60 | vols de 10 à 50 | 8-19 | été : présent | entre les parois | fusent entre les parois | distance (m) : 0 ; type : ignore ; action : indifférents | trilles aigus, sifflement d'ailes | rien | nulle | bayou:hirondelle |
| hirondelles | Hirundo, Petrochelidon, Tachycineta | oiseau | non | colonie de 100 nids | vols de 10 à 100 | 6-19 | été : présent | surplombs | rasent l'eau et l'herbe, nids de boue | distance (m) : 3 ; type : ignore ; action : passent à frôler | gazouillis | rien | nulle | bayou:hirondelle |
| grand-duc d'Amérique | Bubo virginianus | oiseau | non | 1 à 2 couples | seul | crépuscule et nuit | été : présent | niches de la paroi | perché en silhouette à aigrettes | distance (m) : 20 ; type : fuit ; action : s'envole bas | hou grave | plumes | faible | bayou:chouette (aigrettes) |
| rainette des canyons | Hyla arenicolor | amphibien | non | chœurs | chœurs | soir et nuit | été : présent | vasques | collées aux feuilles, chantent après la pluie | distance (m) : 2 ; type : ignore ; action : se taisent dans un rayon de 5 m | chœur strident | rien (appâts) | nulle | bayou:rainette |
| crapauds | Anaxyrus | amphibien | non | quelques-uns | seuls, chœurs au printemps | soir et nuit | été : présent | grèves | sous les lampes, gobent les insectes | distance (m) : 1 ; type : ignore ; action : se gonfle, urine si saisi | trille continu | rien | nulle | bayou:crapaud |
| crotale de l'Ouest | Crotalus oreganus | reptile | non | 1 par ha rocheux | seul | 8-11 et 17-22 | été : présent | sentier du bas | se chauffe lové sous les dalles | distance (m) : 4 ; type : menace ; action : sonne et se retire ; si provoque : blessé, acculé ou serré de trop près : attaque | crécelle | peau, sonnette, prime | forte | M:serpent venimeux (dériver de bayou:serpent) |
| serpent-ratier et taureau | Pantherophis, Pituophis | reptile | non | rare | seul | 7-20 | été : présent | replats | grimpe aux granges, souffle fort | distance (m) : 3 ; type : menace ; action : souffle, vibre de la queue | souffle | peau | faible | bayou:couleuvre (grosse) |
| saumon du Colorado et chevesne bossu | Ptychocheilus lucius, Gila cypha | poisson | non | quelques gros | seuls | 0-24 | été : présent | eaux profondes | dans l'eau trouble du canyon | distance (m) : 3 ; type : fuit ; action : file | sauts | pêche : chair | nulle | bayou:poisson (grand) |
| libellules et demoiselles | Anax, Libellula, Calopteryx | insecte | non | 10 à 40 en vue | seules ou en tandem | 9-18 | été : présent | vasques | vol saccadé, se posent sur la barque | distance (m) : 1 ; type : fuit ; action : s'écartent | cliquetis d'ailes | rien | nulle | bayou:libellule, demoiselle |
| papillons de jour | Papilio, Colias, Vanessa | insecte | non | nuages aux flaques | seuls ou nuages aux flaques | 9-18 | été : présent | sable humide | volettent sur les fleurs | distance (m) : 2 ; type : fuit ; action : s'écartent | muets | rien | nulle | bayou:papillon_tigre |
| moustiques | Aedes, Anopheles, Culex | insecte | non | peu | nuages | soir et aube surtout | été : présent | bords d'eau calme | tournent autour de la tête et des lampes | distance (m) : 0 ; type : attaque ; action : piquent ; la moustiquaire et la fumée les éloignent | zonzon aigu | rien | faible | bayou:moustique (particules) |
| scorpion | Centruroides | autre | non | rare | seuls | nuit | été : présent | sous les pierres | sous les pierres et les bottes | distance (m) : 1 ; type : menace ; action : queue levée ; si provoque : blessé ou acculé : fait face et peut frapper | grattement | rien | moyenne | M:scorpion |
| tarentule | Aphonopelma | autre | non | rare | seules | nuit (mâles au soir en fin d'été) | été : présent | replats | traverse lentement la piste | distance (m) : 1 ; type : ignore ; action : lève les pattes | muette | rien | faible | bayou:araignee (velue) |
| âne marron des mines | Equus asinus | mammifère | oui | 3 à 6 | petits groupes | 6-20 | été : présent | sentier du canyon | errent autour des mines, braient | distance (m) : 10 ; type : approche ; action : s'approchent pour quémander | braiment | rien | faible | M:âne (dériver de la mule) |
| mules | Equus asinus x caballus | mammifère | oui | 4 à 8 | seules ou par paires | 6-23 | été : présent | caravanes des ponts suspendus | tirent charrettes et charrues, attendent tête basse | distance (m) : 3 ; type : ignore ; action : s'ébrouent, tournent la tête | grelots, sabots, braiment | bête d'un habitant | faible | ville:mule |

### Chemins

- **chemin de terre** : matière : aucun : les gorges ne passent pas en charrette hors de la route ; couleur : - ; largeur (m) : 0 ; bords : -
- **sentier** : matière : vire taillée dans le calcaire, sable au fond ; couleur : #B68E64 ; largeur (m) : 0,8 ; bords : buis, genévriers, parfois le vide
- **sente** : matière : lit de galets sec ; couleur : #C0A074 ; largeur (m) : 0,4 ; bords : galets roulés
- **ouvrages** : échelles et mains courantes de fer scellées, gués quand l'eau est basse, passerelle suspendue de planches (M: passerelle suspendue)
- **reperes** : traces de peinture ocre sur la roche, cairns à chaque sortie de ravine

## Villages et fermes

| N° | Nom | Rang | Bloc | X, y | Maisons | Type | Activité |
|---|---|---|---|---|---|---|---|
| V1 | Redjack Diggings | bourg | M15 | -2450, 150 | 32 | bourg minier des terres rouges | extraction du cuivre et bocard qui broie le minerai |
| V2 | Rusty Share Farm | ferme | O16 | -1354, -335 | 1 |  |  |
| V3 | The Ledbetter Smokehouse | ferme | O11 | -1187, 2115 | 1 |  |  |

<details><summary>V1 Redjack Diggings</summary>

- **id** : b_pierrerousse
- **emprise** : 270
- **maisons** : 32
- **forme** : peigne
- **type** : bourg minier des terres rouges
- **style** : grande rue à fausses façades, rangées courtes de logements identiques montant vers le chevalement, adobe et planches rougies de poussière
- **matériaux** : briques crues, grès rouge, planches, tôle
- **couleurs** : #B0563A, #D9A066, #6E6A66
- **repère** : nom : le chevalement du puits et sa cheminée ; hauteur (m) : 24
- **activité** : extraction du cuivre et bocard qui broie le minerai
- **publics** : église, école, magasin de la compagnie, armurier, forge, relais, halle du marché, chevalement, bocard, château d'eau, parcs à bétail, cimetière, puits
- **métiers** : mineurs, boiseurs, forgeron, armurier, muletiers, briquetiers, blanchisseuses
- **champs** : potager, piments, pâturage
- **bêtes** : mules, ânes, chèvres, poules
- **communauté** : mineurs mexicains, italiens, noirs et anglophones
- **habitudes** : cuisine : galettes de maïs, ragoût de chèvre aux piments, pâtes du dimanche ; musique : guitares et cuivres de la mine ; fete : la Sainte-Barbe des mineurs ; marche : le soir de paie, étals devant le magasin
- **odeurs** : poussière, graisse, fumée de charbon
- **sons** : pilons du bocard jour et nuit, sirène du puits, wagonnets
- **habitants** : Logés par la compagnie et payés en partie en bons ; les postes les plus dangereux et les moins payés vont aux Mexicains et aux Noirs.
- **eau** : puits et citerne
- **poi** : b_pierrerousse

</details>

<details><summary>V2 Rusty Share Farm</summary>

- **id** : f09_09
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches à galerie, grange à fenil, éolienne
- **matériaux** : planches, tôle
- **couleurs** : #EDE6D2, #8E3B2C, #8C8C86
- **publics** : abreuvoir sur l'eau
- **métiers** : fermiers
- **champs** : maïs, potager, foin
- **bêtes** : canards, chevaux, poules
- **habitants** : Famille venue du Nord, hypothèque à la banque du bourg.
- **statut** : propriétaire
- **eau** : eau courante voisine

</details>

<details><summary>V3 The Ledbetter Smokehouse</summary>

- **id** : f04_03
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : cabane de rondins à cheminée de pierre, grange à claire-voie, fumoir
- **matériaux** : rondins, pierre, bardeaux
- **couleurs** : #6B4A32, #A9A49A
- **publics** : puits
- **métiers** : fermiers, chasseurs
- **champs** : verger, sorgho, potager
- **bêtes** : abeilles, porcs en liberté
- **habitants** : Petits propriétaires blancs, pauvres en argent.
- **statut** : propriétaire
- **eau** : puits

</details>

## Haut lieu

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| H1 | Curtain Falls and Hot Springs | O13 | -1130, 1272 | 60 | Rideau d'eau de 25 m derrière lequel une vire permet de passer, puis, en aval, cinq vasques de travertin blanc et ocre étagées où l'eau sort à 40 °C et fume. L'eau chauffée en profondeur remonte par la faille que suit la gorge. | Vapeur épaisse à l'aube, soleil sur l'eau émeraude vers midi ; chauves-souris au crépuscule. Vers 17 h deux baigneurs en maillot de laine, linge posé sur les pierres. | précisé |

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | Damsite Survey Camp | O12 | -1497, 1900 | 45 | Quatre tentes de toile à double toit, table à dessin sous une bâche, lunette d'arpenteur sur trépied, mires rayées, caisses d'échantillons, marques de peinture blanche sur les parois d'en face. On étudie la gorge pour un barrage qui n'est encore qu'un projet. | Cinq hommes et une cuisinière : départ à 6 h avec les mules, retour à 17 h, lampes et gramophone le soir. | précisé |
| L2 | Redjack Diggings | M15 | -2450, 150 | 270 | Bourg de 32 maisons : bourg minier des terres rouges. Repère : le chevalement du puits et sa cheminée. Activité : extraction du cuivre et bocard qui broie le minerai. Style : grande rue à fausses façades, rangées courtes de logements identiques montant vers le chevalement, adobe et planches rougies de poussière. Bâtiments : église, école, magasin de la compagnie, armurier, forge, relais, halle du marché, chevalement, bocard, château d'eau, parcs à bétail, cimetière et puits. Logés par la compagnie et payés en partie en bons ; les postes les plus dangereux et les moins payés vont aux Mexicains et aux Noirs. | Pilons du bocard jour et nuit, sirène du puits, wagonnets ; odeurs : poussière, graisse, fumée de charbon. Cuisine : galettes de maïs, ragoût de chèvre aux piments, pâtes du dimanche ; musique : guitares et cuivres de la mine ; fête : la Sainte-Barbe des mineurs ; marché : le soir de paie, étals devant le magasin. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Bat Crevice | N12 | -1727, 1823 | 15 | Fente verticale de 10 m bordée de coulures sombres, odeur âcre, rebord qui sert de siège ; une traînée noire la signale de loin. Une cavité profonde et tiède. | Au crépuscule un ruban de centaines de chauves-souris pendant vingt minutes. | précisé |
| 2 | Caterpillar Nursery | N16 | -1842, -449 | 18 | Grosse touffe d'asclépiades à ombelles roses et oranges, feuilles trouées, chenilles rayées, chrysalides vertes à points d'or. Étape de la remontée printanière des monarques vers le nord. | De 9 h à 17 h, papillons orange en va-et-vient ; matin frais, ailes ouvertes immobiles sur les tiges. | précisé |
| 3 | Fishermen's Overhang | O12 | -1132, 1721 | 15 | Foyer noirci sous un surplomb, gaules de saule, nasses, poêle pendue, matelas de joncs. Abri frais à deux pas des vasques à truites. | Deux pêcheurs à l'aube et au soir ; odeur de friture, loutres curieuses. | précisé |
| 4 | Flood Drift | O13 | -1279, 1196 | 15 | Enchevêtrement de troncs blanchis coincé 6 m au-dessus de l'eau dans une encoche, traits de vase sur la paroi. La hauteur des plus fortes crues se lit là. | Lézards sur le bois chaud ; personne. | précisé |
| 5 | Gauging Cable | O13 | -1151, 1465 | 15 | Câble tendu d'une rive à l'autre entre deux cadres de bois, nacelle en planches pendue à deux poulies, puits de mesure en tôle et cabanon. On y mesure le débit de la rivière. | Un hydrographe passe en nacelle vers 9 h, grincement des poulies ; hirondelles. | précisé |
| 6 | Glass Plate Blind | O14 | -1452, 812 | 12 | Hutte de branchages basse face à l'eau, trépied de bois avec chambre à soufflet sous un voile noir, caisses de plaques et gamelle. Un photographe de magazine attend les huards depuis des semaines. | De l'aube à 10 h, un homme immobile qui fait signe de se taire ; l'après-midi il dort à côté ; la nuit, lanterne sourde. | précisé |
| 7 | Initials Rock | O14 | -1164, 927 | 12 | Gros bloc plat en surplomb, banc fait d'un demi-tronc, dizaines d'initiales gravées et cercle de feu ancien. Le meilleur endroit pour voir Island of Ruins sortir de la brume. | À l'aube, parfois un couple enveloppé d'une couverture ; cri du huard portant sur tout le lac ; l'après-midi, lézards au soleil. | précisé |
| 8 | Lost Rail Fence | O12 | -1023, 1983 | 15 | Clôture de lisses fendues en zigzag qui s'enfonce dans la forêt sur 80 m, moussue, rompue par les arbres qui ont repoussé. Un ancien pâturage abandonné. | Écureuils qui la suivent comme une route, froissements de feuilles. | précisé |
| 9 | Ochre Hands | O12 | -1414, 1676 | 15 | Panneau de mains et de silhouettes ocre et blanches sous un surplomb, hors de portée, au-dessus d'une ancienne vire ; la tache claire se voit d'en face. Œuvre des premiers habitants de la gorge, à regarder de loin sans toucher. | Silence ; le cri du troglodyte descend la paroi. | précisé |
| 10 | Red Block Quarry | M14 | -2258, 786 | 15 | Front de grès rouge en gradins nets, blocs équarris numérotés, coins de fer, chèvre de levage en perches. La pierre part en chariot bâtir la ville. | Deux carriers de 6 h à 15 h, coups de masse répétés par l'écho. | précisé |
| 11 | Red Dust Branding Pen | M15 | -2165, 17 | 15 | Corral de lisses grises, poteau central poli, foyer à fers, barrière haute portant la marque du ranch peinte. Au bord des pâtures de la rivière. | Au printemps et à l'automne, veaux, poussière, rires ; sinon un cheval qui sommeille. | précisé |
| 12 | Round Potholes | O12 | -1279, 1574 | 15 | Dalle de grès creusée de dizaines de trous ronds de 0,3 à 2 m, certains pleins d'eau et de galets polis. Les tourbillons des crues les ont forés avec leurs propres cailloux. | Têtards et insectes d'eau ; mouflons qui viennent boire à 7 h. | précisé |
| 13 | Sheep Dip Trench | M15 | -2194, 370 | 15 | Tranchée de béton de 10 m en couloir, rampe cannelée de sortie, parcs de lisses, chaudière à mélange rouillée. On y baigne les troupeaux contre la tique. | Les jours de bain, meuglements et cris de 7 h à 11 h ; sinon mouches et odeur forte. | précisé |
| 14 | Stove-In Boat Rock | N14 | -1574, 966 | 15 | Barque de bois à bouts pointus éventrée et perchée sur un bloc, nom effacé, aviron coincé. Les rapides ont eu raison d'une reconnaissance de la gorge ; l'équipage est reparti à pied. | L'eau gronde ; un cincle se pose sur la proue. | précisé |
| 15 | Surveyors' Signal | O9 | -1292, 3449 | 15 | Trépied de madriers de 5 m surmonté d'une cible noire et blanche, au-dessus d'un disque de bronze scellé dans la dalle ; on le voit sur la crête à des kilomètres. Point de triangulation des cartographes. | Vent continu ; un aigle s'y pose parfois le matin. | précisé |
| 16 | The Hatted Ladies | N11 | -1906, 2143 | 15 | Cinq colonnes de grès tendre de 4 à 12 m, chacune sous un bloc plus dur, ombres longues. La pluie ronge tout ce que le chapeau ne protège pas. | Faucon au sommet à midi ; vent sifflant l'après-midi. | précisé |
| 17 | Weeping Garden Alcove | N13 | -1503, 1151 | 15 | Alcôve de grès en voûte d'où l'eau suinte en perles, tapis de capillaires et de fleurs rouges, petite vasque claire. L'eau tombée sur le plateau ressort au contact d'un banc imperméable. | Gouttes, rainettes le soir, troglodyte au matin. | précisé |

## Blocs

<details><summary>24 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux | Eaux |
|---|---|---|---|---|---|
| M9 | jouable | 424 à 918 | 22 % | campagne 23 %, alpin 72 %, geants 5 % |  |
| N9 | jouable | 564 à 966 | 27 % | campagne 9 %, alpin 91 % |  |
| O9 | jouable | 667 à 952 | 42 % | alpin 100 % |  |
| M10 | jouable | 251 à 635 | 49 % | campagne 89 %, geants 11 % |  |
| N10 | jouable | 287 à 809 | 33 % | campagne 87 %, alpin 6 %, monts 6 % |  |
| O10 | jouable | 336 à 739 | 40 % | campagne 15 %, alpin 5 %, monts 80 % |  |
| M11 | jouable | 226 à 318 | 94 % | campagne 80 %, gorges 20 % |  |
| N11 | jouable | 233 à 361 | 81 % | campagne 42 %, monts 10 %, gorges 48 % |  |
| O11 | jouable | 275 à 507 | 75 % | monts 81 %, gorges 19 % |  |
| M12 | jouable | 207 à 273 | 98 % | campagne 7 %, gorges 87 %, sec 6 % |  |
| N12 | jouable | 252 à 349 | 99 % | gorges 100 % |  |
| O12 | jouable | 143 à 364 | 59 % | gorges 99 % | rivière 13 % |
| M13 | jouable | 135 à 296 | 80 % | gorges 14 %, sec 86 % |  |
| N13 | jouable | 91 à 347 | 84 % | gorges 95 %, sec 5 % | rivière 2 % |
| O13 | jouable | 55 à 350 | 35 % | gorges 93 %, lac 7 % | lac 2 %, rivière 21 % |
| M14 | jouable | 103 à 243 | 91 % | sec 100 % |  |
| N14 | jouable | 52 à 285 | 71 % | gorges 10 %, lac 25 %, sec 63 % | lac 3 %, rivière 10 % |
| O14 | jouable | 15 à 307 | 13 % | gorges 35 %, lac 65 % | lac 74 %, rivière 2 % |
| M15 | jouable | 83 à 115 | 100 % | sec 100 % |  |
| N15 | jouable | 38 à 129 | 70 % | lac 9 %, sec 91 % | lac 28 % |
| O15 | jouable | 15 à 94 | 1 % | lac 100 % | lac 99 % |
| M16 | jouable | 49 à 109 | 99 % | sec 100 % |  |
| N16 | jouable | 42 à 115 | 66 % | lac 22 %, prairies 34 %, sec 43 % | lac 32 % |
| O16 | jouable | 26 à 103 | 52 % | lac 52 %, prairies 48 % | lac 46 % |

</details>
