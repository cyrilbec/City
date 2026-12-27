# 1. Hautes montagnes

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Hautes montagnes](cartes/01_hautes_montagnes.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m.

## Fiche

| | |
|---|---|
| Rectangle | blocs A1 à X8, soit 12 x 4 km ; x de -8500 à 3500, y de 3500 à 7500 (mètres de la carte) |
| Surface | 48,0 km², dont 27,6 de terre |
| Altitude | de 0 à 2937 m |
| Milieux naturels (sur terre) | alpin 89 %, campagne 8 %, geants 3 % |
| Chemins | sentier 12,0 km, chemin de terre 0,3 km |
| Habitat | 1 ferme |
| Points d'intérêt | 20 |
| Contenu dans Unreal | relief et formes provisoires |
| Migration | à faire |
| Fiche | `monde/zones/01_hautes_montagnes/zone.json` |

## Voisines

| Zone | Limite commune | Fondu (m) | Ce qui change |
|---|---|---|---|
| [Forêt des géants](03_foret_des_geants.md) | 6,0 km | 700 | alpages, pins tordus, sapins, puis séquoias ; neige puis pluie, brume sous les grands arbres |
| [Monts de la Brume](04_monts_de_la_brume.md) | 4,5 km | 700 | éboulis, alpages, sapins, puis érables ; neige puis pluie froide, brume en vallée |
| [Îles du large](18_iles_du_large.md) | 4,0 km |  |  |
| [Fjords](02_fjords.md) | 4,0 km | 600 | éboulis puis sapins accrochés aux parois ; neige en pluie fine et brouillard de mer |
| [Gorges](05_gorges.md) | 1,5 km |  |  |

## Ambiance

- **Saison** : hiver
- **Plus beau moment** : l'aube : les sommets virent au rose
- **Haut lieu** : La grotte de glace bleue au bord du lac gelé
- **Flore** : pins tordus par le vent, lupins alpins, lichens orange
- **Faune** : mouflons, chèvres des neiges, marmottes, aigle royal, renard, lagopède, lynx du Canada, grand corbeau, pika, lièvre d'Amérique, hermine, martre d'Amérique, carcajou, loup gris, grizzly, cassenoix d'Amérique, mésangeai du Canada, mésanges, tétras sombre, cincle d'Amérique, touladi et omble de lac, lotte, puces des neiges, mules, chiens de traîneau et de secours
- **État de la fiche** : ébauche

### Sol

- **relief** : bosses et congères de 20 à 150 cm, rides de vent de 2 à 8 cm ; traces de pas qui restent environ 5 min
- **mouillure** : pas de flaques ; givre à l'aube, suintements gelés en stalactites sur les parois sud
- **transitions** : vers le bas : neige en plaques de plus en plus rares de 950 à 700 m, pelouse jaune puis sapins

*matières*

| Matière | Part (%) | Couleur | Texture | Où |
|---|---|---|---|---|
| neige tassée et soufflée | 45 | #E8EEF6 | M:neige (poudreuse et croûtée, normale et brillance) | au-dessus de 900 m, plus bas sur les versants nord |
| roche grise à lichens | 25 | #77726C | montagne:rock_face_03 | pentes de plus de 40°, arêtes balayées |
| éboulis | 15 | #928A7E | montagne:gray_rocks | pied des parois, couloirs, 800 à 950 m |
| pelouse alpine rase gelée | 10 | #8A8456 | montagne:aerial_grass_rock | replats de 650 à 850 m, givre blanc le matin |
| glace vive | 5 | #9CCBE0 | M:glace bleue (translucide, fissures) | lac gelé, cascades prises, grotte |

### Arbres

| Espèce | Nom latin | Hauteur (m) | Tronc (cm) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| pin tordu (limite des arbres) | Pinus albicaulis | 1,5 à 6 | 10 à 50 | 10 à 80 | #3C5638, #7A6A52 | carte:pin_vent ; M:pin tordu à tronc couché et bois mort argenté | 650 à 850 m, couché dans le sens du vent |
| épicéa nain | Picea engelmannii | 1 à 8 | 5 à 30 | 0 à 150 | #2E4A36, #DDE6EE | montagne:mt_jeune_sapin, mt_sapin_c (réduits, neige à ajouter) | bouquets abrités sous 750 m, jupes au ras du sol |
| chicot argenté | arbre mort sur pied | 2 à 7 | 15 à 60 | 1 à 5 | #A8A298 | montagne:mt_chandelle | crêtes et bord du lac |

### Arbustes

| Espèce | Nom latin | Hauteur (m) | Par hectare | Couleurs | Modèle | Où | Envergure (m) |
|---|---|---|---|---|---|---|---|
| saule arctique rampant | Salix arctica | 0,05 à 0,3 | 200 à 800 | #8A6A3A, #5E6B45 | M:saule rampant (rameaux au sol) | creux humides près du lac |  |
| genévrier couché | Juniperus communis | 0,2 à 0,8 | 30 à 150 | #4A5E46 | carte:genevrier ; M:genévrier rampant | rochers exposés au sud | 1 à 3 |

### Herbes et fleurs

| Espèce | Nom latin | Hauteur (m) | Touffes (m)2 | Couvert (%) | Couleurs | Modèle | Où | A verifier |
|---|---|---|---|---|---|---|---|---|
| laîche alpine sèche | Carex spp. | 0,05 à 0,2 | 14 | 40 | #A89458, #7E7A4C | montagne:mt_touffe (réduite, givre) | replats hors neige |  |
| lupin alpin (tiges sèches, quelques touffes tardives) | Lupinus lepidus | 0,1 à 0,3 | 0,4 | 4 | #7A68AE, #8C7A5A | carte:lupin_alpin ; M:touffe de lupin alpin détaillée | combes abritées ; fleurs seulement sous 700 m (licence : la zone est en hiver) | fleurs en hiver : choix de la carte, pas réaliste |
| lichen orange et gris | Xanthoria, Rhizocarpon | 0 à 0,01 | 0 | 25 | #D2771E, #9AA08C | M:décalque de lichen sur roche | faces sud et perchoirs d'oiseaux |  |

### Litière et bois mort

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| bois mort blanchi et vrillé | 0,5 à 4 | 5 à 25 | #A9A49A | montagne:mt_branches, mt_tronc (teinte argentée) | sous les pins tordus |
| aiguilles et cônes sur la neige | 0,02 à 0,08 | 2000 à 6000 | #6E5A3C | M:plaque d'aiguilles et cônes | rayon de 3 m autour des conifères |
| os et bois de mouflon blanchis | 0,2 à 0,8 | 0,2 à 0,5 | #D9D2C0 | M:crâne et cornes de mouflon | éboulis, rare |

### Rochers

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| blocs d'éboulis anguleux | 0,3 à 2 | 300 à 900 | #8E867A | montagne:mt_roc_a/b/c, mt_caillou_a/b | couloirs et pieds de paroi, alignés par la pente |
| gros blocs erratiques | 2 à 7 | 2 à 8 | #76716B | montagne:mt_bloc, mt_parm_d | replats et rives du lac |
| parois et aiguilles | 10 à 120 | 1 à 3 | #6C6760 | montagne:mt_paroi_a/b/c ; falaises procédurales | murs du cirque |
| stalactites et cascade de glace | 0,3 à 12 | 5 à 30 | #B8DCEC | M:stalactites et drapés de glace | surplombs, entrée de la grotte |

### Eau

| Type | Couleur | Voit jusqu a (m) | Profondeur (m) | Mouvement | Rives |
|---|---|---|---|---|---|
| lac gelé | #A6D2E6 en surface, failles #3E8AB0, fonds noirs | 1,5 | 2 à 25 | immobile ; glace qui craque ; on marche dessus sur 30 m le long des rives | galets pris dans la glace, congères |
| torrent naissant sous la glace | #2A5E6C | 2 | 0,2 à 0,8 | 0,6 à 1,5 m/s, entre ponts de neige | lèvres de glace et de neige en surplomb |

### Vent

- **direction** : ouest
- **moyenne (m)s** : 4 à 9
- **rafales (m)s** : 12 à 22
- **selon l heure** : calme à l'aube, fort de 11 h à 17 h
- **effets** : poudre de neige arrachée aux crêtes (panaches de 10 à 80 m), aiguilles des pins qui frémissent, souffle sur le micro

### Météo

- **température (°C)** : aube : -18 à -6 ; après-midi : -8 à 2
- **temps (%)** : dégagé : 40 ; nuageux : 25 ; couvert : 10 ; neige : 20 ; tempete de neige : 5
- **brume** : nappes sous les sommets ; dans la tempête, visibilité 15 à 60 m
- **pluie neige** : neige fine ou gros flocons ; jamais de pluie au-dessus de 800 m
- **particules** : cristaux scintillants au soleil bas ; buée du personnage
- **lumière** : aube rose sur les sommets (haut lieu), neige bleutée à l'ombre, ciel bleu profond

### Sons

| Son | Genre | Heures | Portée (m) | Cadence | Fichier |
|---|---|---|---|---|---|
| vent d'altitude, souffle et sifflement | fond | 0-24 |  | boucle, volume selon le vent | synthese:vent ; montagne:mt_vent |
| craquements et chants de la glace du lac | ponctuel | 0-24, surtout aube et soir | 200 | toutes les 20 à 90 s | M:glace qui chante et craque |
| pas dans la neige (poudreuse, croûtée) | ponctuel | 0-24 | 15 | à chaque pas | M:pas neige, 6 variantes |
| sifflet d'alarme de marmotte | ponctuel | 8-17 | 150 | à l'approche | M:marmotte |
| cri d'aigle | ponctuel | 9-16 | 400 | toutes les 3 à 8 min | M:aigle royal |
| chutes de pierres et petites avalanches lointaines | ponctuel | 11-16 | 800 | toutes les 4 à 12 min | M:éboulement et coulée lointaine |

### Comportement des bêtes

| Espèce | Nom latin | Classe | Domestique | Effectif | Groupe | Heures | Saison | Habitat | Comportement | Reaction joueur | Sons | Chasse | Dangerosite | Modèle | Liberte de jeu | Espece locale | A verifier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mouflon | Ovis canadensis | mammifère | non | 4 à 10 par km2 | bandes de 3 à 12 | 6-19 | hiver : présent | corniches et pentes rocheuses | broutent, montent sur les vires, béliers qui se heurtent (rare) | distance (m) : 40 ; type : fuit ; action : tête levée, puis montée lente dans la paroi ; fuite à 20 m | chocs de cornes, bêlement rauque | viande, peau, trophée (cornes) | faible | M:mouflon animé (la carte n'a qu'une silhouette) |  |  |  |
| chèvre des neiges | Oreamnos americanus | mammifère | non | 1 à 3 par km2 | seule ou mère et petit | 6-19 | hiver : présent | parois très raides près des glaces | immobile de longs moments sur une vire | distance (m) : 60 ; type : ignore ; action : regarde sans bouger ; s'éloigne par le haut | presque muette | viande, peau (laine) | faible | M:chèvre des neiges |  |  |  |
| marmotte | Marmota caligata | mammifère | non | 3 à 8 par ha d'éboulis | colonies | 8-17, rentrées en tempête | hiver : présent | éboulis et pelouse | au soleil sur un bloc, guette debout (en hiver réel elle hiberne : licence) | distance (m) : 25 ; type : fuit ; action : siffle et plonge sous les blocs ; ressort après 60 s | sifflet perçant | viande, fourrure | nulle | M:marmotte | éveillée en plein hiver (elle hiberne d'octobre à mai) | pika ou lagopède, actifs l'hiver |  |
| aigle royal | Aquila chrysaetos | oiseau | non | 1 couple pour 30 km2 | seul ou couple | 9-17 | hiver : présent | au-dessus du cirque | plane en cercles de 100 à 200 m de rayon à 50-300 m de haut | type : ignore ; action : indifférent | cri aigu rare | plumes | faible | carte:aigle ; M:rapace animé de près (dériver de bayou:pygargue) |  |  |  |
| renard | Vulpes vulpes | mammifère | non | 0,2 à 0,5 par km2 | seul | aube et soir | hiver : présent | lisière et neige | trotte, saute le museau dans la neige sur les campagnols | distance (m) : 30 ; type : fuit ; action : s'arrête, fixe, file | glapissement | fourrure | nulle | bayou:renard (robe d'hiver à ajouter) |  |  |  |
| lagopède | Lagopus leucura | oiseau | non | 5 à 15 par km2 | compagnies de 4 à 10 | 7-18 | hiver : présent | neige et pelouse | blanc sur blanc, picore | distance (m) : 6 ; type : fuit ; action : court puis vole au ras sur 30 m | gloussements doux | viande | nulle | M:lagopède |  |  |  |
| lynx du Canada | Lynx canadensis | mammifère | non | 1 pour 50 km2 | seul | aube, soir, nuit | hiver : présent | pins tordus, traces dans la neige | suit les lièvres sur la neige | distance (m) : 35 ; type : fuit ; action : s'assied, fixe, s'en va | miaulement rauque | fourrure de prix | faible | bayou:lynx_roux (gris, grandes pattes) |  |  |  |
| grand corbeau | Corvus corax | oiseau | non | 2 à 6 en vue | couples | 7-18 | hiver : présent | parois et refuge | acrobaties dans le vent, se pose près du refuge | distance (m) : 15 ; type : fuit ; action : s'envole en croassant | croassement grave | rien | nulle | M:corbeau et corneille |  |  |  |
| pika | Ochotona princeps | mammifère | non | 5 à 20 par ha d'éboulis | colonie lâche | 8-17 | hiver : présent | éboulis dégagés par le vent | fait des meules de foin entre les blocs | distance (m) : 10 ; type : fuit ; action : crie puis disparaît | cri nasillard répété | rien | nulle | M:petit rongeur |  |  |  |
| lièvre d'Amérique | Lepus americanus | mammifère | non | 5 à 15 par km2 | seul | aube, soir, nuit | hiver : présent | pins tordus | pelage blanc en hiver, immobile puis détale | distance (m) : 10 ; type : fuit ; action : reste figé puis bondit | tambourine des pattes | viande, fourrure | nulle | bayou:lapin (lièvre : grandes pattes et oreilles) |  |  |  |
| hermine | Mustela richardsonii | mammifère | non | 1 à 3 par km2 | seule | 0-24 | hiver : présent | éboulis et neige | file entre les pierres, se dresse pour regarder | distance (m) : 8 ; type : approche ; action : curieuse, se montre puis disparaît | trille aigu | fourrure | nulle | bayou:vison (robe blanche) |  |  |  |
| martre d'Amérique | Martes americana | mammifère | non | 0,5 par km2 | seule | aube, soir, nuit | hiver : présent | derniers bosquets | court dans les branches après les écureuils | distance (m) : 15 ; type : fuit ; action : grimpe et observe d'en haut | grognements | fourrure de prix | nulle | bayou:vison (grossi) |  |  |  |
| carcajou | Gulo gulo | mammifère | non | 1 sur toute la zone | seul | 0-24 | hiver : présent | combes reculées | traverse la neige en grands cercles, vole aux pièges | distance (m) : 40 ; type : menace ; action : fait face, gronde, puis s'en va ; si provoque : blessé ou acculé : fait face et peut frapper | grondement | fourrure | moyenne | M:carcajou |  |  | très rare dans les Rocheuses du Sud vers 1920 |
| loup gris | Canis lupus | mammifère | non | 1 meute, rarement vue | meute de 3 à 6 | aube, soir, nuit | hiver : présent | vallée sous le lac gelé | file indienne sur la neige, hurle | distance (m) : 120 ; type : fuit ; action : s'arrête, regarde, s'efface ; si provoque : blessé ou acculé : fait face et peut frapper | hurlements en chœur | fourrure, prime de l'époque | moyenne | bayou:coyote (grossi, robe grise) |  |  | presque exterminé dans l'Ouest des États-Unis en 1926 |
| grizzly | Ursus arctos horribilis | mammifère | non | 1 sur la zone | seul | 0-24 | hiver : en tanière : souffle et fumée d'haleine à l'entrée ; sort si on le réveille | tanière sous un surplomb | dort dans sa tanière l'hiver ; sorti par redoux | distance (m) : 8 ; type : menace ; action : se dresse, charge d'intimidation ; si provoque : blessé, acculé ou serré de trop près : attaque | grondement profond | viande, peau, griffes | forte | M:grizzly |  |  |  |
| cassenoix d'Amérique | Nucifraga columbiana | oiseau | non | 10 à 30 | petits groupes | 7-17 | hiver : présent | derniers pins | cache des graines sous la neige | distance (m) : 8 ; type : approche ; action : s'approche pour chaparder | krâ râpeux | rien | nulle | M:passereau |  |  |  |
| mésangeai du Canada | Perisoreus canadensis | oiseau | non | 2 à 4 au refuge | 2 à 4 | 7-17 | hiver : présent | refuge | vient au camp chiper la nourriture | distance (m) : 3 ; type : approche ; action : se pose tout près | sifflets doux | rien | nulle | M:passereau |  |  |  |
| mésanges | Poecile | oiseau | non | 5 à 20 par ha de bosquet | bandes mêlées | 7-17 | hiver : présent | pins tordus | inspectent les branches | distance (m) : 3 ; type : ignore ; action : continuent à un pas | tsi-dî-dî | rien | nulle | M:passereau |  |  |  |
| tétras sombre | Dendragapus obscurus | oiseau | non | 2 à 6 par km2 | seul | 6-18 | hiver : présent | lisière haute | perché dans un sapin, se laisse voir de près | distance (m) : 8 ; type : fuit ; action : s'envole en claquant | hou-hou sourd | viande | nulle | M:gallinacé sauvage |  |  |  |
| cincle d'Amérique | Cinclus mexicanus | oiseau | non | 2 à 4 | seul ou couple | 7-18 | hiver : présent | torrent libre de glace | hoche la tête, marche sous l'eau du torrent | distance (m) : 10 ; type : fuit ; action : suit le torrent au ras | chant clair par-dessus le bruit de l'eau | rien | nulle | M:passereau |  |  |  |
| touladi et omble de lac | Salvelinus namaycush | poisson | non | quelques-uns | seuls | 0-24 | hiver : présent | lac gelé, au trou | sous la glace, prise au trou | distance (m) : 0 ; type : ignore ; action : invisible sans ligne | aucun | pêche sous la glace : chair | nulle | bayou:poisson (gris) |  |  |  |
| lotte | Lota lota | poisson | non | quelques-unes | seule | nuit | hiver : présent | lac gelé, au trou | mord la nuit sous la glace | distance (m) : 0 ; type : ignore ; action : invisible sans ligne | aucun | pêche sous la glace : chair, huile de foie | nulle | bayou:poisson_chat (teintes) |  |  |  |
| puces des neiges | Hypogastrura | insecte | non | nappes par redoux | nuées | 0-24 | hiver : présent | neige | nuées par temps doux, points noirs sur la neige | distance (m) : 0 ; type : ignore ; action : aucune | muets | rien | nulle | bayou:moustique (particules) |  |  |  |
| mules | Equus asinus x caballus | mammifère | oui | 3 à 6 | caravane de bât | 6-23 | hiver : présent | refuge et sentier de bât | portent le ravitaillement, attendent couvertes devant le refuge | distance (m) : 3 ; type : ignore ; action : s'ébrouent, tournent la tête | grelots, sabots, braiment | bête d'un habitant | faible | ville:mule |  |  |  |
| chiens de traîneau et de secours | Canis familiaris | mammifère | oui | 1 attelage | attelage de 4 à 8 | 0-24 | hiver : présent | refuge | enfouis en boule dans la neige | distance (m) : 5 ; type : approche ; action : se lèvent, hurlent, réclament | hurlements, jappements | rien (animal de compagnie) | faible | animaux:labrador (teintes) ; M:chien de traîneau |  |  |  |

### Chemins

- **chemin de terre** : matière : aucun : pas de charroi au-dessus de la limite des arbres ; couleur : - ; largeur (m) : 0 ; bords : -
- **sentier** : matière : éboulis tassés et dalles nues ; neige damée aux passages à l'ombre ; couleur : #A49888 ; largeur (m) : 0,8 ; bords : pierres repoussées sur le côté, herbe rase
- **sente** : matière : trace dans la neige ou l'éboulis, souvent celle des chèvres sauvages ; couleur : #B4ACA2 ; largeur (m) : 0,35 ; bords : aucun
- **ouvrages** : lacets serrés (tous les 12 à 20 m de dénivelé), marches de pierre aux ressauts, passages sur la glace des lacs gelés
- **reperes** : cairns de 0,4 à 1,2 m tous les 40 à 80 m, perches plantées au col (1 à 2 m)

## Villages et fermes

| N° | Nom | Rang | Bloc | X, y | Maisons |
|---|---|---|---|---|---|
| V1 | Big Root Farm | ferme | J8 | -3961, 3730 | 1 |

<details><summary>V1 Big Root Farm</summary>

- **id** : f03_01
- **emprise** : 70
- **maisons** : 1
- **forme** : cour
- **style** : maison de bardeaux fendus, clôtures de souches
- **matériaux** : bardeaux, écorce
- **couleurs** : #7A3E28, #5C6B46
- **publics** : abreuvoir sur l'eau
- **métiers** : bûcherons, fermiers
- **champs** : pommes de terre, potager
- **bêtes** : chiens, mules
- **habitants** : Famille de bûcherons sur un lopin défriché à la main.
- **statut** : propriétaire
- **eau** : eau courante voisine

</details>

## Haut lieu

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| H1 | Blue Ice Cave | O8 | -1110, 3900 | 60 | Porche de glace de 12 m de large au pied d'un front gelé, au bord du lac ; dedans, une galerie de 50 m aux parois bleues translucides, sol de glace gravillonnée, stalactites et une fenêtre naturelle vers le ciel. La glace vient des eaux de fonte qui regèlent contre la paroi nord, jamais au soleil. | Craquements et gouttes toute la journée ; à l'aube la lumière rose entre par le porche, à midi le bleu est le plus vif. Un guide du refuge y passe vers 10 h avec une lanterne. | précisé |

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | Graystone Refuge | P8 | -940, 3620 | 60 | Refuge de pierres grises à toit de tôle arrimé par des câbles, 8 x 5 m, avec appentis à bois, perches à neige, banc contre le mur sud et cheminée fumante. Dernier abri avant le lac gelé, ravitaillé à dos de mule à la belle saison. | Un gardien et son chien : bois fendu à 7 h, lampe à la fenêtre dès 17 h, poêle qui ronfle la nuit ; corbeaux autour du tas de déchets, buée et odeur de soupe. | précisé |
| L2 | Ore Tramway | X8 | 3054, 3538 | 45 | Cinq pylônes de bois en A de 8 à 14 m qui descendent le versant, câbles détendus, trois bennes de fer rouillé dont une pend encore, station haute avec grande poulie horizontale sous un toit crevé. Il descendait le minerai d'une petite exploitation trop haute pour les mules. | Personne. La benne pendue grince dès que le vent se lève vers 11 h ; marmottes sous le plancher de la station. | précisé |
| L3 | Snow Station | M8 | -2002, 3513 | 45 | Cabane de pierre et de planches goudronnées (6 x 4 m), mât à anémomètre à coupelles, abri à thermomètres à persiennes blanches sur pieds et pluviomètre ; fils de hauban givrés. On mesure ici la neige et le vent pour annoncer l'eau du printemps aux gens des plaines. | Un observateur en peau de mouton relève ses instruments à 7 h et 19 h ; le reste du temps, cliquetis de l'anémomètre et corbeau perché sur le mât. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Bighorn Lick | O8 | -1407, 3961 | 15 | Affleurement blanchâtre creusé de coups de langue, sol piétiné brun au milieu de la neige, touffes de laine dans les buissons. Les bêtes viennent y chercher le sel de la roche. | Une bande de 3 à 8 mouflons à l'aube et au soir ; chocs de cornes rares. | précisé |
| 2 | Caved-In Cabin | R8 | 1, 3641 | 15 | Murs de rondins gris sur trois rangs, toit effondré sous la neige, tuyau de poêle coudé qui dépasse, sommier de fil de fer. Cabane d'estive ou de chantier que personne n'a déneigée. | Une hermine dans les débris ; la tôle claque dans les rafales. | précisé |
| 3 | Frost Feather Nook | O7 | -1318, 4102 | 15 | Petite cavité de 4 m dont le plafond porte des cristaux de givre en feuilles de 20 cm ; l'entrée se repère à son halo blanc sur la roche noire. L'air humide de la montagne y gèle sans bouger. | Silence ; le souffle du joueur fait buée et les cristaux scintillent au soleil rasant. | précisé |
| 4 | Frozen Falls | S8 | 961, 3916 | 15 | Rideau de glace bleutée de 18 m figé sur un ressaut, colonnes et draperies, visible de très loin quand le soleil le frappe. Un suintement de printemps gèle là à mesure qu'il coule. | Craquements secs en fin de matinée ; des glaçons tombent vers 13 h. | précisé |
| 5 | Krummholz Den | O8 | -1298, 3826 | 15 | Massif de pins tordus de 1,5 m serrés par le vent en une voûte, litière d'aiguilles au centre, écorces argentées. La limite des arbres : ils ne poussent plus qu'à l'abri les uns des autres. | Lièvre blanc ou renard couché dedans ; sifflement aigu dans les branches l'après-midi. | précisé |
| 6 | Lake Ice Cut | R8 | 78, 3871 | 15 | Rectangle d'eau noire découpé dans la glace, scie à longues dents, pinces, traîneau chargé de blocs et tas de sciure pour les isoler. Le refuge et les maisons d'en bas font là leur glace. | Le matin de 8 à 11 h, deux hommes scient et halent ; grincement de la scie porté loin sur le lac. | précisé |
| 7 | Logbook Cairn | O8 | -1100, 3666 | 15 | Cairn de 2 m en pierres plates, coiffé d'une dalle dressée ; dans une niche, une boîte de fer-blanc avec un cahier gondolé et un crayon. Il marque l'endroit où le sentier quitte les pins pour la neige. | Des marcheurs rares ; un renard marque la base à l'aube. | précisé |
| 8 | Marmot Town | M7 | -2412, 4018 | 15 | Chaos de blocs moutarde et gris percé de terriers, sentes tassées entre les entrées, herbe rase tout autour. Des abris profonds et de la pelouse à côté. | Sifflets d'alerte à l'approche, guetteurs dressés de 8 h à 17 h. | précisé |
| 9 | Old Silver Pine | M7 | -2258, 4210 | 15 | Pin à demi mort au tronc torse de 80 cm, bois nu argenté d'un côté, une seule branche verte de l'autre, racines accrochées à une fissure. Il a des siècles de vent derrière lui. | Cassenoix au matin ; le bois gémit sous les rafales. | précisé |
| 10 | Perched Rock | O8 | -1401, 3679 | 15 | Bloc clair de 5 m posé en équilibre sur trois pierres au milieu d'un replat lisse, seul de sa couleur. La glace l'a apporté de loin et l'a laissé là en fondant. | Des marmottes au soleil sur le dessus, de 10 h à 15 h. | précisé |
| 11 | Picture Man's Terrace | S8 | 756, 3826 | 15 | Terrasse de pierres ajustées avec trois trous pour un trépied, débris d'une plaque de verre, boîte de produits vide. Le meilleur angle sur le lac gelé, choisi par ceux qui en font des cartes postales. | Personne la plupart des jours ; lumière parfaite à l'aube. | précisé |
| 12 | Prospector's Drift | T8 | 1121, 3846 | 15 | Bouche de 1,6 m étayée de trois cadres de bois, rails courts, brouette de fer et tas de roche claire en éventail sous l'entrée, visible sur la paroi sombre. Un chercheur a suivi un filon de quartz puis a renoncé. | Personne ; gouttes et stalactites à l'intérieur, un lagopède s'abrite à l'entrée par mauvais temps. | précisé |
| 13 | Slide Alley | X8 | 3220, 3538 | 15 | Tranchée de 40 m dans les pins : troncs cassés à la même hauteur, tous couchés vers l'aval, amas de neige sale mêlée de pierres et de branches en bas. La pente reçoit chaque printemps la neige de la combe au-dessus. | Des coulées lointaines vers midi ; cassenoix qui fouillent les pommes de pin. | précisé |
| 14 | Smoking Spring | R8 | 474, 3737 | 15 | Vasque de 2 m qui fume dans la neige, couronne de mousse vert vif et de laîche, filet d'eau qui disparaît sous une croûte dix mètres plus bas. L'eau sort tiède d'une fissure profonde. | Traces de toutes les bêtes autour ; buée épaisse à l'aube, merle d'eau à midi. | précisé |
| 15 | Snowmelt Tunnel | S8 | 942, 3679 | 15 | Névé épais percé par l'eau de fonte d'un tunnel de 10 m à la voûte en alvéoles bleutées, gueule visible en contrebas. La vieille neige d'avalanche résiste dans le creux. | Goutte-à-goutte et courant d'air froid ; effondrements sourds rares. | précisé |
| 16 | Windbreak Wall | S8 | 622, 3967 | 15 | Mur de pierre sèche de 25 m et 1,2 m de haut en travers du col, congère allongée derrière, perche au milieu. Il abrite les bêtes de bât à la montée. | Vent violent l'après-midi, panaches de neige par-dessus le mur. | précisé |

## Blocs

<details><summary>128 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux | Eaux |
|---|---|---|---|---|---|
| K2 | décor | -26 à 1017 | 1 % | campagne 86 %, alpin 14 % | mer 88 % |
| L2 | décor | -24 à 1137 | 0 % | campagne 81 %, alpin 19 % | mer 82 % |
| M2 | décor | -27 à 503 | 0 % | campagne 100 % | mer 92 % |
| N2 | décor | -26 à 855 | 0 % | campagne 98 % | mer 83 % |
| O2 | décor | -17 à 1200 | 0 % | campagne 74 %, alpin 26 % | mer 54 % |
| P2 | décor | -17 à 1721 | 0 % | campagne 45 %, alpin 55 % | mer 43 % |
| Q2 | décor | -14 à 1717 | 1 % | campagne 33 %, alpin 67 % | mer 41 % |
| R2 | décor | -17 à 1616 | 1 % | campagne 36 %, alpin 64 % | mer 53 % |
| S2 | décor | -18 à 1678 | 0 % | campagne 39 %, alpin 61 % | mer 57 % |
| T2 | décor | -17 à 1454 | 0 % | campagne 50 %, alpin 50 % | mer 47 % |
| U2 | décor | -15 à 1359 | 0 % | campagne 59 %, alpin 41 % | mer 42 % |
| V2 | décor | -16 à 1371 | 0 % | campagne 63 %, alpin 37 % | mer 51 % |
| W2 | décor | -32 à 905 | 0 % | campagne 93 %, alpin 7 % | mer 87 % |
| I3 | décor | -33 à 796 | 0 % | campagne 99 % | mer 93 % |
| J3 | décor | -20 à 1393 | 0 % | campagne 56 %, alpin 44 % | mer 58 % |
| K3 | décor | -9 à 1903 | 0 % | campagne 14 %, alpin 86 % | mer 7 % |
| L3 | décor | 608 à 2066 | 0 % | alpin 100 % |  |
| M3 | décor | 1 à 2037 | 0 % | campagne 15 %, alpin 85 % |  |
| N3 | décor | 92 à 2035 | 0 % | campagne 15 %, alpin 85 % |  |
| O3 | décor | 846 à 2227 | 0 % | alpin 100 % |  |
| P3 | décor | 1004 à 2084 | 0 % | alpin 100 % |  |
| Q3 | décor | 1432 à 2122 | 0 % | alpin 100 % |  |
| R3 | décor | 1294 à 2299 | 0 % | alpin 100 % |  |
| S3 | décor | 1249 à 2212 | 0 % | alpin 100 % |  |
| T3 | décor | 923 à 2093 | 0 % | alpin 100 % |  |
| U3 | décor | 980 à 1715 | 0 % | alpin 100 % |  |
| V3 | décor | 870 à 1922 | 0 % | alpin 100 % |  |
| W3 | décor | -6 à 2029 | 0 % | campagne 12 %, alpin 88 % | mer 3 % |
| X3 | décor | -15 à 1649 | 0 % | campagne 37 %, alpin 63 % | mer 48 % |
| G4 | décor | -26 à 576 | 0 % | campagne 100 % | mer 85 % |
| H4 | décor | -22 à 1347 | 0 % | campagne 82 %, alpin 18 % | mer 58 % |
| I4 | décor | -9 à 1397 | 0 % | campagne 30 %, alpin 70 % | mer 10 % |
| J4 | décor | 860 à 1660 | 0 % | alpin 100 % |  |
| K4 | décor | 1385 à 2210 | 0 % | alpin 100 % |  |
| L4 | décor | 1753 à 2171 | 0 % | alpin 100 % |  |
| M4 | décor | 1504 à 2139 | 0 % | alpin 100 % |  |
| N4 | décor | 1532 à 2066 | 0 % | alpin 100 % |  |
| O4 | décor | 1863 à 2839 | 0 % | alpin 100 % |  |
| P4 | décor | 1833 à 2805 | 0 % | alpin 100 % |  |
| Q4 | décor | 1691 à 2322 | 0 % | alpin 100 % |  |
| R4 | décor | 1764 à 2767 | 0 % | alpin 100 % |  |
| S4 | décor | 2024 à 2937 | 0 % | alpin 100 % |  |
| T4 | décor | 1575 à 2539 | 0 % | alpin 100 % |  |
| U4 | décor | 1475 à 1901 | 0 % | alpin 100 % |  |
| V4 | décor | 1465 à 2016 | 0 % | alpin 100 % |  |
| W4 | décor | 1586 à 2185 | 0 % | alpin 100 % |  |
| X4 | décor | 1034 à 1956 | 0 % | alpin 100 % |  |
| F5 | décor | -27 à 1328 | 0 % | campagne 59 %, alpin 41 % | mer 61 % |
| G5 | décor | -2 à 1874 | 0 % | campagne 14 %, alpin 86 % |  |
| H5 | décor | 492 à 2019 | 0 % | alpin 98 % |  |
| I5 | décor | 1116 à 1915 | 0 % | alpin 100 % |  |
| J5 | décor | 1333 à 1968 | 0 % | alpin 100 % |  |
| K5 | décor | 1167 à 2021 | 0 % | alpin 100 % |  |
| L5 | décor | 1111 à 2063 | 0 % | alpin 100 % |  |
| M5 | décor | 1362 à 2146 | 0 % | alpin 100 % |  |
| N5 | décor | 1286 à 2058 | 0 % | alpin 100 % |  |
| O5 | décor | 1750 à 2627 | 0 % | alpin 100 % |  |
| P5 | décor | 1473 à 2545 | 0 % | alpin 100 % |  |
| Q5 | décor | 1228 à 1933 | 0 % | alpin 100 % |  |
| R5 | décor | 1316 à 2451 | 0 % | alpin 100 % |  |
| S5 | décor | 1558 à 2787 | 0 % | alpin 100 % |  |
| T5 | décor | 1377 à 2611 | 0 % | alpin 100 % |  |
| U5 | décor | 1380 à 1826 | 0 % | alpin 100 % |  |
| V5 | décor | 1469 à 2081 | 0 % | alpin 100 % |  |
| W5 | décor | 1140 à 1883 | 0 % | alpin 100 % |  |
| X5 | décor | 1036 à 1576 | 0 % | alpin 100 % |  |
| E6 | décor | -23 à 1684 | 0 % | campagne 43 %, alpin 57 % | mer 62 % |
| F6 | décor | -3 à 1623 | 0 % | campagne 5 %, alpin 95 % | mer 1 % |
| G6 | décor | 1053 à 1909 | 0 % | alpin 100 % |  |
| H6 | décor | 1041 à 2170 | 0 % | alpin 100 % |  |
| I6 | décor | 1352 à 1986 | 0 % | alpin 100 % |  |
| J6 | décor | 1076 à 1773 | 0 % | alpin 100 % |  |
| K6 | décor | 906 à 1429 | 0 % | alpin 100 % |  |
| L6 | décor | 951 à 1480 | 0 % | alpin 100 % |  |
| M6 | décor | 923 à 1596 | 0 % | alpin 100 % |  |
| N6 | décor | 816 à 1733 | 0 % | alpin 100 % |  |
| O6 | décor | 1065 à 1898 | 0 % | alpin 100 % |  |
| P6 | décor | 834 à 1819 | 0 % | alpin 100 % | gelé 1 % |
| Q6 | jouable | 821 à 1460 | 0 % | alpin 100 % | gelé 26 % |
| R6 | décor | 830 à 1604 | 1 % | alpin 100 % | gelé 2 % |
| S6 | décor | 893 à 1804 | 0 % | alpin 100 % |  |
| T6 | décor | 939 à 1806 | 0 % | alpin 100 % |  |
| U6 | décor | 894 à 1526 | 0 % | alpin 100 % |  |
| V6 | décor | 934 à 1809 | 0 % | alpin 100 % |  |
| W6 | décor | 748 à 1661 | 0 % | alpin 100 % |  |
| X6 | jouable | 583 à 1225 | 49 % | campagne 23 %, alpin 77 % | rivière 1 % |
| D7 | décor | -30 à 944 | 0 % | campagne 91 %, alpin 9 % | mer 87 % |
| E7 | décor | -7 à 1690 | 0 % | campagne 11 %, alpin 89 % | mer 5 % |
| F7 | décor | 1002 à 1660 | 0 % | alpin 100 % |  |
| G7 | décor | 787 à 1350 | 0 % | alpin 100 % |  |
| H7 | décor | 661 à 1524 | 4 % | alpin 94 %, geants 6 % |  |
| I7 | jouable | 682 à 1489 | 7 % | alpin 100 % |  |
| J7 | jouable | 660 à 1493 | 8 % | alpin 97 % |  |
| K7 | jouable | 783 à 1195 | 5 % | alpin 100 % |  |
| L7 | jouable | 706 à 1145 | 7 % | campagne 5 %, alpin 95 % |  |
| M7 | jouable | 683 à 1087 | 16 % | alpin 96 % |  |
| N7 | jouable | 671 à 1047 | 23 % | campagne 12 %, alpin 88 % |  |
| O7 | jouable | 755 à 1353 | 21 % | alpin 100 % |  |
| P7 | jouable | 793 à 1149 | 1 % | alpin 100 % | gelé 75 % |
| Q7 | jouable | 793 à 833 | 0 % |  | gelé 100 % |
| R7 | jouable | 817 à 1059 | 50 % | alpin 100 % | gelé 29 % |
| S7 | jouable | 715 à 1191 | 19 % | alpin 100 % |  |
| T7 | jouable | 710 à 1252 | 16 % | alpin 100 % |  |
| U7 | jouable | 711 à 1205 | 32 % | alpin 100 % |  |
| V7 | jouable | 734 à 1118 | 37 % | alpin 100 % |  |
| W7 | jouable | 631 à 1146 | 25 % | campagne 17 %, alpin 83 % |  |
| X7 | jouable | 533 à 944 | 46 % | campagne 41 %, alpin 59 % | rivière 2 % |
| D8 | décor | -10 à 1106 | 3 % | campagne 55 %, alpin 45 % | mer 12 % |
| E8 | décor | 716 à 1335 | 4 % | alpin 100 % |  |
| F8 | jouable | 659 à 1175 | 8 % | alpin 90 %, geants 10 % |  |
| G8 | jouable | 602 à 1168 | 12 % | alpin 81 %, geants 19 % |  |
| H8 | jouable | 475 à 924 | 19 % | alpin 18 %, geants 82 % |  |
| I8 | jouable | 385 à 924 | 23 % | alpin 26 %, geants 74 % |  |
| J8 | jouable | 400 à 874 | 56 % | alpin 12 %, geants 88 % | rivière 2 % |
| K8 | jouable | 413 à 1020 | 10 % | alpin 47 %, geants 53 % |  |
| L8 | jouable | 564 à 974 | 25 % | campagne 21 %, alpin 79 % |  |
| M8 | jouable | 575 à 904 | 38 % | campagne 40 %, alpin 60 % |  |
| N8 | jouable | 640 à 948 | 35 % | campagne 22 %, alpin 78 % |  |
| O8 | jouable | 769 à 886 | 86 % | alpin 100 % | gelé 4 % |
| P8 | jouable | 804 à 940 | 20 % | alpin 100 % | gelé 58 % |
| Q8 | jouable | 803 à 862 | 49 % | alpin 100 % | rivière 4 %, gelé 46 % |
| R8 | jouable | 773 à 883 | 86 % | alpin 100 % | gelé 8 % |
| S8 | jouable | 642 à 849 | 73 % | alpin 96 % |  |
| T8 | jouable | 498 à 900 | 35 % | campagne 35 %, alpin 65 % |  |
| U8 | jouable | 624 à 888 | 46 % | campagne 10 %, alpin 90 % |  |
| V8 | jouable | 590 à 878 | 45 % | campagne 46 %, alpin 54 % |  |
| W8 | jouable | 628 à 884 | 39 % | campagne 47 %, alpin 53 % |  |
| X8 | jouable | 573 à 917 | 41 % | campagne 8 %, alpin 92 % |  |

</details>
