# 8. Pinèdes et tourbières

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Pinèdes et tourbières](cartes/08_pinedes_et_tourbieres.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m.

## Fiche

| | |
|---|---|
| Rectangle | blocs U13 à AB16, soit 4 x 2 km ; x de 1500 à 5500, y de -500 à 1500 (mètres de la carte) |
| Surface | 8,0 km², dont 7,8 de terre |
| Altitude | de 1 à 272 m |
| Milieux naturels (sur terre) | pins 82 %, campagne 13 %, fjords 3 %, plage 2 % |
| Chemins | sentier 20,8 km, route 7,5 km, voie ferrée 5,1 km, chemin de terre 4,7 km, rue de village 0,5 km |
| Habitat | 1 bourg, 2 hameaux, 5 fermes |
| Points d'intérêt | 48 |
| Contenu dans Unreal | relief et formes provisoires |
| Migration | à faire |
| Fiche | `monde/zones/08_pinedes_et_tourbieres/zone.json` |

## Voisines

| Zone | Limite commune | Fondu (m) | Ce qui change |
|---|---|---|---|
| [Bayou](10_bayou.md) | 4,0 km | 700 | la terre s'abaisse, mares, premiers cyprès |
| [Monts de la Brume](04_monts_de_la_brume.md) | 2,0 km | 600 | érables et bouleaux puis pins et tourbe |
| [Grand lac](07_grand_lac.md) | 2,0 km |  |  |
| [Fjords](02_fjords.md) | 2,0 km | 700 | la forêt d'épicéas devient pinède ; la bruine cesse |
| [Plages](15_plages.md) | 2,0 km | 700 | pins, pins parasols, dunes ; le vent de mer chasse la brume |

## Ambiance

- **Saison** : été
- **Plus beau moment** : le petit matin voilé
- **Haut lieu** : Le tapis de plantes carnivores sous les pins
- **Flore** : grands pins, sphaignes rouges, sarracénies, linaigrettes
- **Faune** : grues, lynx roux, grands pics, cerfs, pic à face blanche, tortue gaufrée, dindon sauvage, crotale diamantin, porc marron (razorback), ours noir de Louisiane, renard gris, raton laveur, opossum, tatou à neuf bandes, écureuil fauve, lapin à queue blanche, colin de Virginie, engoulevent de Caroline, sittelle à tête brune, paruline des pins, grand-duc d'Amérique, corneille d'Amérique, urubu à tête rouge, serpent indigo, serpent des pins, serpent corail, serpent à tête cuivrée, salamandre-tigre et amphiume, rainettes, grenouilles vertes et léopard, crapauds, brochet, perchaude et crapets, moustiques, taons et simulies, tiques et aoûtats, coccinelles et scarabées, fourmis, lucioles, cigales, papillons de jour, libellules et demoiselles, bœufs de trait et de débardage, mules, cochons, chiens de berger et de ferme, poules et coq
- **État de la fiche** : ébauche

### Sol

- **relief** : plat, coussins de sphaigne de 10 à 40 cm, touradons
- **mouillure** : sol gorgé : empreintes qui se remplissent, gouilles, caillebotis
- **transitions** : vers les fjords : épicéas et mousse ; vers les plages : pins parasols et sable ; vers le bayou : mares puis cyprès

*matières*

| Matière | Part (%) | Couleur | Texture | Où |
|---|---|---|---|---|
| tapis d'aiguilles de pin | 40 | #9A7040 | montagne:forrest_ground_01 (teinte rousse) | sous les pins |
| sphaigne rouge et vert-jaune | 25 | #96503A | bayou:moss_01 ; M:sphaigne en coussins (rouge, ocre, vert) | tourbières |
| tourbe noire | 15 | #342A22 | bayou:mud_forest (assombrie) | gouilles et ornières |
| sable clair | 10 | #C8B48A | bayou:damp_sand | chemins et buttes |
| herbe fine | 10 | #7A7A42 | montagne:aerial_grass_rock | clairières |

### Arbres

| Espèce | Nom latin | Hauteur (m) | Tronc (cm) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| pin à longues aiguilles | Pinus palustris | 15 à 30 | 30 à 80 | 80 à 220 | #4A6A34, #9A6440 | carte:pin_haut ; M:pin des marais (fût nu, houppier en pompons) | toute la zone, fûts espacés, on voit à 150 m |
| jeune pin au stade herbe | Pinus palustris | 0,3 à 2 |  | 50 à 300 | #7A9A48 | M:touffe de longues aiguilles | clairières |
| chandelle noircie | pin mort | 3 à 15 |  | 2 à 8 | #4A4038 | montagne:mt_chandelle (teinte brûlée) | anciens feux |
| cyrille et magnolia de Virginie | Cyrilla, Magnolia virginiana | 3 à 9 |  | 20 à 150 | #3E6A34, #F2EEE0 | bayou:fe14, fe15 | bords de ruisseaux et tourbières |

### Arbustes

| Espèce | Nom latin | Hauteur (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|
| cirier | Morella cerifera | 1 à 3 | 100 à 600 | #4A6A30 | bayou:shrub_02 ; fe16 | lisières |
| palmier nain | Sabal minor | 0,6 à 1,8 | 100 à 500 | #5A8A3E | bayou:palmetto0-2 | fonds humides |
| myrtillier | Vaccinium | 0,3 à 1 | 500 à 2000 | #5A7A34, #3A4A7A | bayou:shrub_03 | sous les pins |

### Herbes et fleurs

| Espèce | Nom latin | Hauteur (m) | Touffes (m)2 | Couvert (%) | Couleurs | Modèle | Où | A verifier |
|---|---|---|---|---|---|---|---|---|
| sarracénie (trompettes) | Sarracenia leucophylla, S. alata | 0,3 à 0,9 | 3 | 30 | #BC2E30, #C2B43E, #F6F2E8 | carte:sarracenie (détaillée) | tourbières ; tapis serré au haut lieu (8 touffes au m2) |  |
| drosera et dionée | Drosera, Dionaea | 0,02 à 0,1 | 8 | 5 | #C0342E, #8AAA3A | M:drosera (perles) et dionée | bords de gouilles, vus de près | la dionée ne pousse à l'état naturel qu'en Caroline |
| linaigrette et herbe à fil | Eriophorum, Aristida | 0,3 à 0,8 | 6 | 50 | #B8A058, #F4F0E4 | montagne:mt_herbe_seche ; M:linaigrette | partout |  |
| fougère aigle | Pteridium | 0,5 à 1,2 | 0,8 | 20 | #6A8A34, #A07030 | montagne:mt_fougere_a/b | sous les pins secs |  |

### Litière et bois mort

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| aiguilles longues en tapis et pommes de pin | 0,02 à 0,25 | 5000 à 20000 | #A87840 | M:pommes de pin longues et aiguilles | sous les pins |
| troncs brûlés à terre | 3 à 14 | 5 à 20 | #3A302A | montagne:mt_tronc (noirci) | clairières |
| souches résineuses | 0,4 à 1,2 | 15 à 60 | #8A5A34 | montagne:mt_souche | anciennes coupes |
| caillebotis et planches | 2 à 4 |  | #8A7A60 | montagne:wood_planks_grey (procédural) | traversées des tourbières |

### Rochers

aucun : plaine sableuse et tourbeuse ; quelques affleurements de grès ferrugineux au nord (montagne:mt_caillou_a, moins de 1 à l'hectare)

### Eau

| Type | Couleur | Voit jusqu a (m) | Profondeur (m) | Mouvement | Rives |
|---|---|---|---|---|---|
| gouilles de tourbière | brun thé #3A2A1E, reflet noir | 0,4 | 0,1 à 1,2 | immobile | sphaigne qui avance sur l'eau |
| ru des Tourbières | #4A3420 clair | 0,8 | 0,2 à 1 | 0,2 à 0,5 m/s | cirier et fougères |

### Vent

- **direction** : ouest à sud
- **moyenne (m)s** : 1 à 4
- **rafales (m)s** : 8 à 15
- **selon l heure** : calme à l'aube, brise de mer arrivant vers midi
- **effets** : chant grave des pins, linaigrettes qui tremblent, odeur de résine

### Météo

- **température (°C)** : aube : 19 à 22 ; après-midi : 29 à 34
- **temps (%)** : dégagé : 35 ; nuageux : 25 ; couvert : 10 ; bruine : 5 ; pluie : 10 ; orage : 5 ; brume : 10
- **brume** : petit matin voilé (visibilité 100 à 500 m), fumerolles sur les gouilles
- **pluie neige** : pluie fine venue des monts, orages l'après-midi
- **particules** : moucherons, pollen
- **lumière** : soleil bas entre les fûts, rougeoiement des sphaignes

### Sons

| Son | Genre | Heures | Portée (m) | Cadence | Fichier |
|---|---|---|---|---|---|
| vent dans les pins | fond | 0-24 |  | boucle | M:souffle des longues aiguilles |
| grues | ponctuel | 6-10 et 16-19 | 1500 | toutes les 1 à 5 min | M:grues du Canada |
| grand pic | ponctuel | 6-18 | 200 | toutes les 1 à 4 min | bayou:bayou_pic_0 |
| grenouilles des tourbières | fond | 19-5 |  | boucle | bayou:bayou_grenouilles_0 |
| cigales | fond | 11-19 |  | boucle | bayou:bayou_cigale_0 |
| scierie : lame à vapeur et planches | localisé | 7-17 | 400 | par à-coups | M:scierie à vapeur |
| pas dans la sphaigne et la boue | ponctuel | 0-24 | 10 | à chaque pas | synthese:pas_mouille |

### Comportement des bêtes

| Espèce | Nom latin | Classe | Domestique | Effectif | Groupe | Heures | Saison | Habitat | Comportement | Reaction joueur | Sons | Chasse | Dangerosite | Modèle | A verifier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| grue du Canada | Antigone canadensis pulla | oiseau | non | 4 à 8 couples | couples et familles | 6-19 | été : présent | tourbières ouvertes | marchent, piquent le sol, danse rare | distance (m) : 40 ; type : fuit ; action : cessent de manger, s'éloignent au pas puis s'envolent | trompette roulée qui porte à 2 km | viande | nulle | bayou:heron_guet (à modifier) ; M:grue animée | la sous-espèce pulla est celle des savanes humides du Mississippi et de la Louisiane |
| lynx roux | Lynx rufus | mammifère | non | 0,2 à 0,4 par km2 | seul | aube, soir, nuit | été : présent | lisières | traverse un chemin, guette | distance (m) : 30 ; type : fuit ; action : disparaît sans bruit | feulement, cri la nuit | fourrure | faible | bayou:lynx_roux |  |
| pic à face blanche | Dryobates borealis | oiseau | non | 1 groupe par 80 ha | famille de 3 à 5 | 6-18 | été : présent | vieux pins | frappe, coulées de résine blanche sur le tronc | distance (m) : 10 ; type : fuit ; action : tourne derrière le tronc | tchourp, petits coups | rien | nulle | M:petit pic |  |
| cerf de Virginie | Odocoileus virginianus | mammifère | non | 5 à 10 par km2 | 1 à 4 | aube et soir | été : faons tachetés, bois en velours | sous les pins | broute | distance (m) : 25 ; type : fuit ; action : bonds, queue levée | souffle d'alarme | viande, peau, bois | faible | bayou:cerf, biche |  |
| tortue gaufrée | Gopherus polyphemus | reptile | non | 1 à 4 par ha sableux | seule, terriers | 9-17 | été : présent | buttes de sable | broute lentement, rentre au terrier | distance (m) : 6 ; type : fuit ; action : rentre | raclement | viande (mangée alors) | nulle | M:tortue terrestre |  |
| dindon sauvage | Meleagris gallopavo | oiseau | non | 3 à 10 par km2 | bandes | 6-18 | été : présent | clairières | grattent | distance (m) : 20 ; type : fuit ; action : courent | glouglou, appels | viande, plumes | nulle | bayou:dindon |  |
| crotale diamantin | Crotalus adamanteus | reptile | non | rare | seul | 9-12 et 17-20 | été : présent | souches | lové | distance (m) : 4 ; type : menace ; action : sonne et recule ; si provoque : blessé, acculé ou serré de trop près : attaque | crécelle forte | peau, viande | forte | M:serpent venimeux (dériver de bayou:serpent) |  |
| grand pic | Dryocopus pileatus | oiseau | non | 1 à 2 en vue | seul ou couple | 6-18 | été : présent | vieux pins et cyprès | frappe les chicots, vol onduleux | distance (m) : 20 ; type : fuit ; action : change de tronc | tambour puissant, ricanement | rien | nulle | bayou:pic |  |
| porc marron (razorback) | Sus scrofa | mammifère | non | 2 à 6 par km2 | laie et jeunes, verrat seul | aube, soir, nuit | été : présent | fonds humides | fouissent, se vautrent dans la boue | distance (m) : 25 ; type : fuit ; action : fuite bruyante ; la laie fait face ; si provoque : blessé ou acculé : fait face et peut frapper | grognements, cris | viande, peau, défenses | moyenne | bayou:sanglier |  |
| ours noir de Louisiane | Ursus americanus luteolus | mammifère | non | rare | seul | aube et soir | été : présent | fourrés de tourbière | fouille les bois inondés, pille les ruches | distance (m) : 40 ; type : fuit ; action : disparaît dans les palmettos ; si provoque : blessé ou acculé : fait face et peut frapper | souffle, bois cassé | viande, graisse, peau | moyenne | bayou:ours_noir |  |
| renard gris | Urocyon cinereoargenteus | mammifère | non | 0,5 par km2 | seul | crépuscule et nuit | été : présent | lisières | grimpe aux arbres penchés | distance (m) : 25 ; type : fuit ; action : file sous les ronces | aboiement rauque | fourrure | nulle | bayou:renard |  |
| raton laveur | Procyon lotor | mammifère | non | 3 à 8 par km2 | seul ou mère et jeunes | soir et nuit | été : présent | ruisseaux | fouille l'eau et les déchets | distance (m) : 8 ; type : fuit ; action : grimpe ou file | chuintements, cris de dispute | viande, fourrure | faible | bayou:raton |  |
| opossum | Didelphis virginiana | mammifère | non | 3 à 8 par km2 | seul | nuit | été : présent | bois | trottine, grimpe, fait le mort | distance (m) : 5 ; type : fuit ; action : siffle, puis fait le mort si touché | sifflement | viande (plat du Sud), peau | nulle | bayou:opossum |  |
| tatou à neuf bandes | Dasypus novemcinctus | mammifère | non | très rare | seul | soir et nuit | été : présent | sable | gratte la terre, saute quand on le surprend | distance (m) : 6 ; type : fuit ; action : bondit puis file | grognotements | viande | nulle | bayou:tatou | commence juste à entrer en Louisiane par l'ouest dans les années 1920 |
| écureuil fauve | Sciurus niger | mammifère | non | 1 à 2 par ha | seul | 7-18 | été : présent | pinède claire | fouille au sol sous les pins et les chênes | distance (m) : 10 ; type : fuit ; action : grimpe | claquements de gorge | viande, peau | nulle | bayou:ecureuil (roux) |  |
| lapin à queue blanche | Sylvilagus floridanus | mammifère | non | 10 à 30 par km2 | seul | aube et soir | été : présent | herbes à long brin | broute en lisière | distance (m) : 8 ; type : fuit ; action : zigzags, touffe blanche | cri si pris | viande, peau | nulle | bayou:lapin |  |
| colin de Virginie | Colinus virginianus | oiseau | non | 2 à 4 compagnies par km2 | compagnie de 8 à 20 | 6-19 | été : présent | pinède ouverte | court en file, se rassemble en appelant | distance (m) : 7 ; type : fuit ; action : envol en éventail | bob-white sifflé | viande | nulle | M:gallinacé sauvage |  |
| engoulevent de Caroline | Antrostomus carolinensis | oiseau | non | quelques-uns | seul | crépuscule et nuit | été : présent | pistes la nuit | posé sur les pistes, yeux rouges à la lanterne | distance (m) : 5 ; type : fuit ; action : s'envole au dernier moment | son nom chanté en boucle | rien | nulle | M:engoulevent |  |
| sittelle à tête brune | Sitta pusilla | oiseau | non | 2 à 5 par ha | bandes familiales | 6-18 | été : présent | pins | descend les troncs la tête en bas | distance (m) : 5 ; type : ignore ; action : continue | couinement de jouet | rien | nulle | M:passereau |  |
| paruline des pins | Setophaga pinus | oiseau | non | 2 à 4 par ha | couples | 6-18 | été : présent | pins | fouillent les branches au-dessus de l'eau | distance (m) : 6 ; type : fuit ; action : branche suivante | tsouit répétés | rien | nulle | bayou:paruline |  |
| grand-duc d'Amérique | Bubo virginianus | oiseau | non | quelques couples | seul | crépuscule et nuit | été : présent | pins | perché en silhouette à aigrettes | distance (m) : 20 ; type : fuit ; action : s'envole bas | hou grave | plumes | faible | bayou:chouette (aigrettes) |  |
| corneille d'Amérique | Corvus brachyrhynchos | oiseau | non | 10 à 30 | bandes de 5 à 50 | 6-19 | été : présent | scierie | glane dans les champs, houspille les rapaces | distance (m) : 30 ; type : fuit ; action : envol bruyant | croâ répétés | rien (nuisible) | nulle | M:corbeau et corneille |  |
| urubu à tête rouge | Cathartes aura | oiseau | non | 3 à 8 | 3 à 10 en ronde | 10-18 | été : présent | ciel | cercles lents, ailes en V | distance (m) : 10 ; type : fuit ; action : s'envole de la charogne | souffle, grognements | rien | nulle | bayou:vautour |  |
| serpent indigo | Drymarchon couperi | reptile | non | très rare | seul | 9-17 | été : présent | terriers de tortues | noir bleuté, près des terriers de tortues | distance (m) : 4 ; type : fuit ; action : file | souffle | rien | nulle | bayou:couleuvre (noire) | aire historique surtout Floride, Géorgie, Alabama |
| serpent des pins | Pituophis ruthveni | reptile | non | rare | seul | 7-20 | été : présent | souches | grimpe aux granges, souffle fort | distance (m) : 3 ; type : menace ; action : souffle, vibre de la queue | souffle | peau | faible | bayou:couleuvre (grosse) |  |
| serpent corail | Micrurus fulvius | reptile | non | très rare | seul | matin | été : présent | litière | sous la litière, anneaux rouges jaunes noirs | distance (m) : 2 ; type : fuit ; action : s'enfouit ; si provoque : blessé, acculé ou serré de trop près : attaque | muet | rien | forte | bayou:couleuvre (anneaux) |  |
| serpent à tête cuivrée | Agkistrodon contortrix | reptile | non | rare | seul | soir | été : présent | fonds humides | invisible dans les feuilles mortes | distance (m) : 2 ; type : menace ; action : se fige, mord si on marche dessus ; si provoque : blessé ou acculé : fait face et peut frapper | queue qui vibre dans les feuilles | peau | moyenne | bayou:serpent (cuivré) |  |
| salamandre-tigre et amphiume | Ambystoma tigrinum, Amphiuma | amphibien | non | quelques-unes | seules | nuit pluvieuse | été : présent | mares de pluie | sortent après les grosses pluies | distance (m) : 2 ; type : fuit ; action : s'enfouit | muettes | rien (appâts) | nulle | bayou:salamandre (grosse) |  |
| rainettes | Hyla, Pseudacris | amphibien | non | chœurs | chœurs | soir et nuit | été : présent | tourbière | collées aux feuilles, chantent après la pluie | distance (m) : 2 ; type : ignore ; action : se taisent dans un rayon de 5 m | chœur strident | rien (appâts) | nulle | bayou:rainette |  |
| grenouilles vertes et léopard | Lithobates clamitans, L. sphenocephalus | amphibien | non | chœurs | chœurs | soir et nuit | été : présent | mares | au bord de l'eau | distance (m) : 2 ; type : fuit ; action : plouf | claquements de banjo | cuisses | nulle | bayou:ouaouaron (petit) |  |
| crapauds | Anaxyrus | amphibien | non | quelques-uns | seuls, chœurs au printemps | soir et nuit | été : présent | pistes | sous les lampes, gobent les insectes | distance (m) : 1 ; type : ignore ; action : se gonfle, urine si saisi | trille continu | rien | nulle | bayou:crapaud |  |
| brochet | Esox | poisson | non | quelques-uns | seul | 6-19 | été : présent | ruisseaux noirs | immobile dans les herbes | distance (m) : 3 ; type : fuit ; action : trait | remous | pêche : chair | faible | bayou:lepisoste (teintes) |  |
| perchaude et crapets | Perca, Lepomis, Pomoxis | poisson | non | bancs | bancs | 6-20 | été : présent | ruisseaux | autour des pontons et des troncs | distance (m) : 2 ; type : fuit ; action : s'écartent | petits sauts | pêche : friture | nulle | bayou:crapet |  |
| moustiques | Aedes, Anopheles, Culex | insecte | non | nuées | nuages | soir et aube surtout | été : présent | tourbière | tournent autour de la tête et des lampes | distance (m) : 0 ; type : attaque ; action : piquent ; la moustiquaire et la fumée les éloignent | zonzon aigu | rien | faible | bayou:moustique (particules) |  |
| taons et simulies | Tabanus, Chrysops, Simulium | insecte | non | nombreux | quelques-uns | jour d'été | été : présent | sentiers d'été | harcèlent hommes et bêtes | distance (m) : 0 ; type : attaque ; action : piquent | bourdonnement | rien | faible | bayou:moustique (particules, gros) |  |
| tiques et aoûtats | Amblyomma, Trombicula | insecte | non | hautes herbes | invisibles | 9-18 | été : présent | sous les pins | dans les hautes herbes | distance (m) : 0 ; type : attaque ; action : s'accrochent (retour de chasse) | muettes | rien | faible | M:aucun (effet à l'écran) |  |
| coccinelles et scarabées | Coccinellidae, Dynastes, Dendroctonus | insecte | non | sous les écorces | nombreux | 6-19 | été : présent | pins malades | sur les tiges et sous l'écorce | distance (m) : 0 ; type : ignore ; action : aucune | petits grignotements | rien | nulle | bayou:coccinelle, dynaste |  |
| fourmis | Camponotus, Atta, Pogonomyrmex | insecte | non | buttes | colonnes | 6-19 | été : présent | sable | longues files et fourmilières | distance (m) : 0 ; type : ignore ; action : mordent si on s'y tient | muettes | rien | faible | bayou:fourmi |  |
| lucioles | Photinus, Photuris | insecte | non | essaims | essaims | 20-23 | été : présent | clairières | clignotent au-dessus des fossés | distance (m) : 1 ; type : fuit ; action : s'écartent | muettes | rien | nulle | bayou:lucioles |  |
| cigales | Neotibicen, Magicicada | insecte | non | chœurs | chœurs | 10-19 | été : présent | pins | invisibles dans les arbres | distance (m) : 3 ; type : fuit ; action : se taisent puis s'envolent | crissement qui enfle | rien | nulle | bayou:cigale |  |
| papillons de jour | Papilio, Colias, Vanessa | insecte | non | quelques-uns | seuls ou nuages aux flaques | 9-18 | été : présent | fleurs de tourbière | volettent sur les fleurs | distance (m) : 2 ; type : fuit ; action : s'écartent | muets | rien | nulle | bayou:papillon_tigre |  |
| libellules et demoiselles | Anax, Libellula, Calopteryx | insecte | non | 10 à 30 en vue | seules ou en tandem | 9-18 | été : présent | mares | vol saccadé, se posent sur la barque | distance (m) : 1 ; type : fuit ; action : s'écartent | cliquetis d'ailes | rien | nulle | bayou:libellule, demoiselle |  |
| bœufs de trait et de débardage | Bos taurus | mammifère | oui | 2 à 3 attelages | paires à huit | 6-18 | été : présent | débardage de la scierie | tirent les grumes et les chariots | distance (m) : 3 ; type : ignore ; action : avancent lourdement | souffle, jougs | bête d'un habitant | faible | M:vache (bœuf sous joug) |  |
| mules | Equus asinus x caballus | mammifère | oui | 6 à 12 | seules ou par paires | 6-23 | été : présent | scierie et chariots | tirent charrettes et charrues, attendent tête basse | distance (m) : 3 ; type : ignore ; action : s'ébrouent, tournent la tête | grelots, sabots, braiment | bête d'un habitant | faible | ville:mule |  |
| cochons | Sus domesticus | mammifère | oui | 20 à 40 | 2 à 20 | 0-24 | été : présent | en liberté dans la pinède | se vautrent ; en liberté au bois avec l'oreille marquée | distance (m) : 4 ; type : ignore ; action : grognent, se poussent | grognements, cris | bête d'un habitant (marque à l'oreille) | faible | M:cochon (dériver de bayou:sanglier) |  |
| chiens de berger et de ferme | Canis familiaris | mammifère | oui | 3 à 6 | 1 à 4 | 0-24 | été : présent | scierie | rassemblent le troupeau, gardent la cour | distance (m) : 10 ; type : menace ; action : gardent leur troupeau, grondent | aboiements | rien (animal de compagnie) | faible | bayou:chien |  |
| poules et coq | Gallus gallus | oiseau | oui | 20 à 40 | basse-cour | 6-19, rentrées la nuit | été : présent | cabanes d'ouvriers | grattent, picorent ; le coq chante à l'aube | distance (m) : 2 ; type : fuit ; action : trottent en caquetant | caquets, cocorico | bête d'un habitant (vol) | nulle | M:poule et coq |  |

### Chemins

- **chemin de terre** : matière : sable gris et aiguilles, ornières d'eau dans les creux ; couleur : #B08C62 ; largeur (m) : 3 ; bords : fossé d'eau brune, molinie
- **sentier** : matière : aiguilles sèches ; caillebotis dans la tourbière ; couleur : #B08C62 ; largeur (m) : 0,8 ; bords : bruyères, myrtilles
- **sente** : matière : coulée dans la molinie ou la sphaigne ; couleur : #96805A ; largeur (m) : 0,3 ; bords : sphaignes, linaigrettes
- **ouvrages** : caillebotis de planches de 0,6 m sur la tourbe, chemin de rondins (corduroy road) aux fondrières, ponceaux
- **reperes** : pots de résine sur les pins en bordure, perches blanches au bord des tourbières

## Villages et fermes

| N° | Nom | Rang | Bloc | X, y | Maisons | Type | Activité |
|---|---|---|---|---|---|---|---|
| V1 | Mullet Harbor | bourg | AB14 | 5450, 500 | 32 | port de pêche en amphithéâtre autour de sa crique | pêche, criée et fabrique de glace |
| V2 | The Bell Fold | hameau | U15 | 1550, 300 | 9 | station de bergers des pâturages | moutons, tonte et laine |
| V3 | Yellow Row | hameau | Y14 | 3900, 550 | 14 | camp devenu village de scierie | sciage du pin |
| V4 | Coffee Branch Farm | ferme | Z13 | 4044, 1421 | 1 |  |  |
| V5 | Huckleberry Place | ferme | Z16 | 4396, -262 | 1 |  |  |
| V6 | Stumpfield Farm | ferme | V16 | 2088, -434 | 1 |  |  |
| V7 | The Graysand Place | ferme | W14 | 2776, 690 | 1 |  |  |
| V8 | The Notch-Ear Place | ferme | Y16 | 3710, -311 | 1 |  |  |

<details><summary>V1 Mullet Harbor</summary>

- **id** : port
- **emprise** : 300
- **maisons** : 32
- **forme** : amphitheatre
- **type** : port de pêche en amphithéâtre autour de sa crique
- **style** : maisons de planches à bardeaux argentés étagées en arcs, hangars à filets sur pieux, môle de pierre
- **matériaux** : bardeaux argentés par le sel, pierre du môle, tôle rouillée
- **couleurs** : #8F9AA0, #2E5E8C, #E8E4DA
- **repère** : nom : la cheminée de la glacière et la cloche du môle ; hauteur (m) : 20
- **activité** : pêche, criée et fabrique de glace
- **publics** : église, école, magasin général, armurier, forge de marine, halle à la criée, glacière, bureau de poste, cimetière, puits
- **métiers** : pêcheurs, mareyeurs, charpentiers de marine, saleuses, cordier, armurier
- **champs** : potager, pommes de terre
- **bêtes** : mules, chèvres, poules
- **communauté** : équipages de toutes origines, payés à la part
- **habitudes** : cuisine : soupe de poisson au piment, crabes bouillis ; musique : accordéon à bord, chants de halage ; fete : la bénédiction des bateaux ; marche : la criée, chaque après-midi
- **odeurs** : saumure, goudron, poisson
- **sons** : moteurs à pétrole, mouettes, criée, cloche de brume
- **habitants** : Les plus pauvres, noirs ou immigrés, écaillent et salent à la tâche et doivent leurs filets au mareyeur.
- **eau** : source
- **poi** : port

</details>

<details><summary>V2 The Bell Fold</summary>

- **id** : h_bergers
- **emprise** : 140
- **maisons** : 9
- **forme** : bergerie
- **type** : station de bergers des pâturages
- **style** : maisons basses de pierre en U autour d'un grand parc à moutons, roulottes de berger
- **matériaux** : pierre sèche, rondins, toile
- **couleurs** : #9A948A, #E7E0CC, #6E4B34
- **repère** : nom : le mât à cloche du parc et les longues meules ; hauteur (m) : 8
- **activité** : moutons, tonte et laine
- **publics** : parc à moutons, abri de tonte, forge, puits
- **métiers** : bergers, tondeurs, fileuses, maréchal-ferrant
- **champs** : pâturage, pâturage, foin, potager
- **bêtes** : moutons, chiens de berger, chevaux, chèvres
- **communauté** : bergers basques et leurs voisins
- **habitudes** : cuisine : ragoût de mouton, fromage de brebis ; musique : chants à pleine voix d'une crête à l'autre ; fete : la tonte, avec jeux de force ; marche : le marchand de laine, au printemps
- **odeurs** : suint, foin, fromage
- **sons** : sonnailles, chiens, bêlements
- **habitants** : Bergers payés en bêtes et en laine, peu d'argent.
- **eau** : puits
- **poi** : h_bergers

</details>

<details><summary>V3 Yellow Row</summary>

- **id** : scierie
- **emprise** : 200
- **maisons** : 14
- **forme** : compagnie
- **type** : camp devenu village de scierie
- **style** : maisons de compagnie toutes identiques en rangs droits, toutes peintes du même ocre, hangar de sciage et brûleur
- **matériaux** : planches sciées, tôle, sciure
- **couleurs** : #C8953F, #5B554E, #9C3D2E
- **repère** : nom : la cheminée de la scierie et son sifflet ; hauteur (m) : 30
- **activité** : sciage du pin
- **publics** : scierie, magasin de la compagnie, église, château d'eau, halte du train
- **métiers** : scieurs, affûteur, bouviers, charretiers
- **champs** : potager, maïs
- **bêtes** : bœufs, mules, porcs, poules
- **communauté** : ouvriers noirs et blancs de la compagnie
- **habitudes** : cuisine : porc salé, patates douces ; musique : guitare à la goupille, cantiques ; fete : le jour de paie ; marche : le magasin de la compagnie
- **odeurs** : sciure, pin chaud, fumée du brûleur
- **sons** : sifflet de six heures, scie à ruban, wagonnet
- **habitants** : Logées et payées par la compagnie ; les tâches les plus dures sont aux Noirs.
- **eau** : puits
- **poi** : scierie

</details>

<details><summary>V4 Coffee Branch Farm</summary>

- **id** : f08_05
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches brutes à couloir ouvert au milieu, toit de tôle, cour de sable balayé
- **matériaux** : planches brutes, tôle
- **couleurs** : #A88A62, #6E6660
- **publics** : puits
- **métiers** : fermiers, résiniers
- **champs** : maïs, pâturage, potager
- **bêtes** : vaches, mules, porcs en liberté
- **habitants** : Famille blanche pauvre, porcs en liberté dans les pins.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V5 Huckleberry Place</summary>

- **id** : f08_03
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches brutes à couloir ouvert au milieu, toit de tôle, cour de sable balayé
- **matériaux** : planches brutes, tôle
- **couleurs** : #A88A62, #6E6660
- **publics** : puits
- **métiers** : fermiers, résiniers
- **champs** : pâturage, potager, maïs
- **bêtes** : vaches, poules, porcs en liberté
- **habitants** : Famille noire : gemmage des pins et un champ en métayage.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V6 Stumpfield Farm</summary>

- **id** : f08_04
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches brutes à couloir ouvert au milieu, toit de tôle, cour de sable balayé
- **matériaux** : planches brutes, tôle
- **couleurs** : #A88A62, #6E6660
- **publics** : puits
- **métiers** : fermiers, résiniers
- **champs** : potager, patates douces, pâturage
- **bêtes** : vaches, porcs en liberté, poules
- **habitants** : Famille blanche pauvre, porcs en liberté dans les pins.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V7 The Graysand Place</summary>

- **id** : f08_02
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches brutes à couloir ouvert au milieu, toit de tôle, cour de sable balayé
- **matériaux** : planches brutes, tôle
- **couleurs** : #A88A62, #6E6660
- **publics** : puits
- **métiers** : fermiers, résiniers
- **champs** : potager, maïs, patates douces
- **bêtes** : porcs en liberté, mules, poules
- **habitants** : Famille noire : gemmage des pins et un champ en métayage.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V8 The Notch-Ear Place</summary>

- **id** : f08_07
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches brutes à couloir ouvert au milieu, toit de tôle, cour de sable balayé
- **matériaux** : planches brutes, tôle
- **couleurs** : #A88A62, #6E6660
- **publics** : abreuvoir sur l'eau
- **métiers** : fermiers, résiniers
- **champs** : maïs, potager, pâturage
- **bêtes** : porcs en liberté, mules, poules
- **habitants** : Famille noire propriétaire, le père est charpentier à la journée.
- **statut** : propriétaire
- **eau** : eau courante voisine

</details>

## Haut lieu

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| H1 | Pitcher Plant Savanna | X13 | 3450, 1250 | 60 | Clairière de plusieurs hectares sous de grands pins espacés, tapis serré de trompettes blanches veinées de rouge, jaunes et pourpres jusqu'à 90 cm, droséras perlées au ras de la sphaigne, caillebotis en boucle et petite plate-forme. Un sol acide et pauvre, que le feu garde ouvert. | Au petit matin voilé, les trompettes à contre-jour, bourdonnement d'insectes qui y tombent, grues au loin ; parfois une botaniste à chevalet ; le soir, lucioles par centaines. | précisé |

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | Blond Rosin Still | V15 | 2350, 447 | 70 | Alambic de cuivre sur fourneau de briques sous un hangar à étage, rangées de barils de colophane, charrette-citerne à mule, épicerie de la compagnie et douze cases de planches sur plots avec potagers. La gomme des pins alentour y devient térébenthine et colophane. | De 5 h à 17 h, des ouvriers vident les fûts de gomme, chauffent et coulent la colophane, odeur âcre et fumée blanche ; le soir, des familles sur les galeries, une guitare, des enfants et des poules. | précisé |
| L2 | Clear Branch Chapel | V16 | 2401, -250 | 55 | Chapelle de rondins blanchis à la chaux, cloche sur un chevalet, longues tables de planches sous les pins, petit cimetière clos aux croix de bois et coquillages, source maçonnée. Seul bâtiment commun à des fermes dispersées sur des kilomètres. | Le dimanche de 10 h à 15 h, chants à pleine voix puis repas sur les tables, mules à l'ombre ; en semaine, personne, des sittelles et le bruit de la source. | précisé |
| L3 | Mullet Harbor | AB14 | 5450, 500 | 300 | Port de pêche dans une crique rocheuse : quais de bois, une douzaine de bateaux à voile et à moteur à pétrole, glacière, hangar à filets, écaillerie et maisons de planches étagées. Premier abri profond entre la côte à pins et les fjords, relié par le rail. Repère : la cheminée de la glacière et la cloche du môle. Activité : pêche, criée et fabrique de glace. Style : maisons de planches à bardeaux argentés étagées en arcs, hangars à filets sur pieux, môle de pierre. | De 4 h à 7 h, départs au bruit des moteurs ; de 15 h à 18 h, débarquement, criée, mouettes ; le soir, lampes aux fenêtres et cloche du môle. Cuisine : soupe de poisson au piment, crabes bouillis ; musique : accordéon à bord, chants de halage ; fête : la bénédiction des bateaux ; marché : la criée, chaque après-midi. | précisé |
| L4 | Sawdust City Chimneys | AA16 | 4724, -129 | 80 | Bourg de scierie vidé : deux cheminées de briques, massifs de chaudières, tertre de sciure noircie, trente dés de pierre où posaient les maisons, coffre-fort ouvert du comptoir, trottoirs de planches mangés d'herbe. La compagnie a tout emporté quand la forêt d'alentour fut rasée. | Personne ; porcs marrons qui fouillent, engoulevents au crépuscule, une tôle qui bat au vent. | précisé |
| L5 | The Bell Fold | U15 | 1550, 300 | 140 | Hameau de 9 maisons : station de bergers des pâturages. Repère : le mât à cloche du parc et les longues meules. Activité : moutons, tonte et laine. Style : maisons basses de pierre en U autour d'un grand parc à moutons, roulottes de berger. Bâtiments : parc à moutons, abri de tonte, forge et puits. Bergers payés en bêtes et en laine, peu d'argent. | Sonnailles, chiens, bêlements ; odeurs : suint, foin, fromage. Cuisine : ragoût de mouton, fromage de brebis ; musique : chants à pleine voix d'une crête à l'autre ; fête : la tonte, avec jeux de force ; marché : le marchand de laine, au printemps. | précisé |
| L6 | Yellow Row | Y14 | 3900, 550 | 200 | Scierie à vapeur : long hangar ouvert à scie à ruban, bassin à grumes, wagonnet sur rampe, haute cheminée de tôle, brûleur à sciure en cône, piles de planches sur cales, bureau et magasin de la compagnie. Posée à la jonction de la voie et du chemin, au milieu de ce qui reste à couper. Repère : la cheminée de la scierie et son sifflet. Activité : sciage du pin. Style : maisons de compagnie toutes identiques en rangs droits, toutes peintes du même ocre, hangar de sciage et brûleur. | De 7 h à 17 h, sifflet, hurlement de la lame, ouvriers sur le bassin avec leurs gaffes, mules et wagons ; la nuit, lueur rouge du brûleur et un veilleur. Cuisine : porc salé, patates douces ; musique : guitare à la goupille, cantiques ; fête : le jour de paie ; marché : le magasin de la compagnie. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Bee Tree | AB14 | 5050, 953 | 10 | Vieux chêne creux entaillé d'une croix pour en marquer la découverte, essaim bruissant à 5 m, bassine oubliée et échelle de fortune. Selon l'usage, la marque réserve le miel au premier qui l'a trouvé. | Aux heures chaudes, va-et-vient d'abeilles ; tôt le matin, silence ; personne. | précisé |
| 2 | Blue Glass Grave | AA14 | 4750, 799 | 8 | Une tombe isolée sous un houx, stèle de grès sans date, bordure de culots de bouteilles bleues, bouquet frais dans un bocal. Quelqu'un de passage, enterré là où la route s'arrêtait, et que les voisins n'oublient pas. | Personne ; parfois des fleurs nouvelles le dimanche ; une grive chante au soir. | précisé |
| 3 | Blue Pails Thicket | W15 | 2503, 460 | 20 | Fourré de myrtilliers hauts comme des enfants, seaux de fer-blanc pleins, chapeau accroché à une branche, petite charrette à bras à claies. Les feux passés ont rendu ce coin très fertile, et la cueillette part au marché. | En juin, de 6 h à 11 h, une famille cueille et bavarde ; geais et moqueurs ; l'après-midi, personne, un ours a parfois couché les tiges. | précisé |
| 4 | Bog Branch Washhole | X15 | 3284, 364 | 15 | Coude du ruisseau à fond de sable clair, eau couleur d'ambre, haie de ciriers et fougères, souche où pendent des serviettes. Le seul endroit assez profond pour se baigner sans vase. | De 13 h à 18 h, des enfants et une mère ; le matin, des femmes font bouillir les baies de cirier pour la cire des bougies ; la nuit, grenouilles. | précisé |
| 5 | Bogged Moss Sled | X15 | 3374, 185 | 12 | Traîneau de coupeur de mousse enlisé, deux longues bottes debout dans la vase, fourche à foin et ballots de sphaigne à demi pourris. La mousse servait à emballer les plants des pépiniéristes ; le sol a gagné. | Personne ; grenouilles-taureaux au crépuscule, bulles qui crèvent dans la vase. | précisé |
| 6 | Branch Gristmill | W13 | 2599, 1458 | 25 | Petit moulin de planches sur pilotis, roue de bois moussue, vanne et bief de 30 m, sacs sous l'appentis et chariots en attente. La pente est faible mais le ru ne tarit pas : on y moud le maïs. | Le samedi surtout, de 8 h à 16 h, la meule gronde, des fermiers bavardent ; sinon l'eau qui goutte de la roue et des hirondelles. | précisé |
| 7 | Camp Cars | Z13 | 4385, 1010 | 18 | Deux maisonnettes montées sur des wagons plats, sciées à passe-partout pendues, meule à aiguiser, table longue et marmite de fonte. Les équipes déplaçaient leur village avec la coupe. | À 6 h et 18 h, cinq ou six hommes mangent et se lavent dans des bassines ; le jour, un cuisinier seul et un chien ; harmonica après le souper. | précisé |
| 8 | Catface Pines | U15 | 1998, 249 | 20 | Une quarantaine de pins entaillés en chevrons blancs, gouttières de fer-blanc et godets de terre cuite pleins de gomme, sentier tassé d'un arbre à l'autre. Première étape de la térébenthine. | De 6 h à 15 h, un ouvrier entaille avec sa rainette en chantant pour signaler sa place ; l'après-midi, abeilles et odeur forte de résine au soleil. | précisé |
| 9 | Cattle Dipping Vat | W16 | 2708, -58 | 18 | Tranchée de béton longue de 8 m pleine d'un liquide brunâtre, couloir de rondins, aire d'égouttage en pente, baril de produit et affiche officielle. La campagne contre la fièvre des bovins oblige à y faire passer chaque bête. | Un matin sur deux, de 7 h à 11 h, trois hommes poussent des vaches maigres qui meuglent et s'ébrouent ; sinon, odeur de goudron et personne. | précisé |
| 10 | Coaling Ground | V13 | 2177, 1286 | 18 | Trois ronds de terre noire de 6 m, une meule intacte coiffée de mottes, sacs de toile empilés, hutte d'écorce. Charbon de bois pour les fers à repasser et les cuisines de la ville. | De 7 h à 18 h, un couple met en sacs, noir jusqu'aux yeux, mule à la charrette ; la nuit, fumée bleue et grillons. | précisé |
| 11 | Corduroy Road | U15 | 1502, 479 | 18 | Cent mètres de troncs jointifs en travers d'une fondrière, certains enfoncés, une roue de chariot cassée appuyée sur le bord. Les attelages ne passent ici que grâce à ce bois. | Deux ou trois fois par jour, un chariot à mules cahote bruyamment, le charretier jure ; sinon, papillons jaunes qui boivent dans la boue. | précisé |
| 12 | Cotton Grass Bottom | W16 | 2529, -84 | 30 | Dépression marécageuse piquetée de centaines de houppes blanches et de touradons, chenaux de tourbe noire, quelques pins chétifs morts debout. L'eau n'a aucune issue dans cette plaine. | Au moindre vent, la nappe blanche ondule ; grenouilles en choeur de 19 h à 5 h, lucioles les soirs d'été. | précisé |
| 13 | Crane Boardwalk | W14 | 2868, 998 | 20 | Passerelle de planches grises de 60 m sur sphaignes rouges, avec un élargissement et un banc, linaigrettes blanches jusqu'à l'horizon des pins. Seul moyen de traverser la tourbière à pied sec. | De 6 h à 10 h et de 16 h à 19 h, des grues piquent le sol, trompettent et dansent parfois ; à midi, libellules et chaleur tremblante. | précisé |
| 14 | Deer Lick Pond | U14 | 1710, 633 | 15 | Petite mare piétinée, pierre à sel posée sur une souche, traces fourchues superposées, poils accrochés à l'écorce. Seule eau claire des environs au gros de l'été. | Entre 5 h et 7 h puis 18 h et 20 h, deux à quatre cerfs boivent et s'enfuient en bonds, queue blanche levée ; la nuit, yeux d'un raton. | précisé |
| 15 | Gobbler Roost Pine | U16 | 1857, -186 | 18 | Grand pin à branches horizontales au-dessus d'un sol gratté en larges plaques, grandes plumes bronze partout. Une bande y dort chaque nuit hors d'atteinte. | Vers 19 h, des dindons montent un à un à grand bruit d'ailes ; à l'aube ils gloussent puis se laissent tomber et courent. | précisé |
| 16 | Gum Barrel Dock | Y14 | 3630, 697 | 15 | Plate-forme de traverses au bord de la voie, barils de bois poisseux debout et couchés, chèvre de levage, flaques ambrées durcies. Le train de marchandises charge la colophane pour le port. | Vers 9 h et 16 h, deux hommes roulent les barils ; au passage du train, sifflet et vapeur ; entre-temps des mouches et des lézards. | précisé |
| 17 | Gushing Pipe | X16 | 3329, -270 | 10 | Tube de fer rouillé sortant du sable à hauteur d'homme, jet continu retombant dans un bac de cyprès verdi, trop-plein filant en rigole bordée de fougères. Un forage d'essai a trouvé l'eau sous pression et personne n'a pu la refermer. | Eau qui chante jour et nuit ; le matin, femmes aux seaux et mules qui boivent ; à midi, guêpes et libellules. | précisé |
| 18 | Hammock Pines | AB16 | 5198, -340 | 20 | Bouquet de pins parasols au-dessus de la plage, deux hamacs, table de planches, réchaud et toiles de tente. Campeurs venus en automobile. | L'été, une famille en campement, linge et casseroles ; sieste à midi, lampe et chansons le soir. | précisé |
| 19 | Hen-Roost Flivver | U13 | 1798, 1489 | 15 | Automobile haute sans roues ni capot, posée sur des billots dans une cour, paille sur les banquettes, nichoirs dans le coffre. Trop chère à réparer, elle sert encore. | Poules dedans et dessus, coq sur le volant à 6 h. | précisé |
| 20 | Otter Slide | X14 | 3041, 729 | 12 | Rampe lisse et luisante sur la berge argileuse, empreintes palmées, écailles et restes d'écrevisses sur une racine plate. Les loutres ont leurs habitudes à ce méandre. | À l'aube et au crépuscule, deux loutres glissent et replongent ; le jour, des traces fraîches et un martin-pêcheur. | précisé |
| 21 | Pine Seedling Beds | X16 | 3150, -148 | 22 | Rangées de semis sous des claies de lattes, réservoir sur pieds, arrosoirs, pancarte peinte comptant les plants. Une compagnie prudente commence à replanter ce qu'elle a coupé. | De 6 h à 11 h, trois femmes repiquent et arrosent ; l'après-midi, ombre rayée, moqueurs et personne. | précisé |
| 22 | Piney Camp School | AB13 | 5012, 1106 | 22 | Maisonnette blanche sur plots, huit fenêtres, poêle dont le tuyau sort du mur, pompe, balançoire de corde et cloche à main sur le rebord. Les enfants des camps et des fermes viennent à pied par les layons. | En journée, récitations en choeur ; à la récréation, rondes et billes ; l'été, fenêtres closes et un nid de guêpes sous l'auvent. | précisé |
| 23 | Red Pump Store | Y16 | 3924, -442 | 20 | Épicerie de planches à fausse façade, pompe à essence à manivelle à globe de verre, enseignes émaillées, tonneau de clous et deux joueurs de dames sur des caisses. Au croisement où passent résiniers et charretiers. | De 7 h à 19 h, clients, une automobile de temps en temps, parties de dames ; le soir, les vieux sur le banc et un phonographe. | précisé |
| 24 | Smoking Tar Kiln | U13 | 1626, 1151 | 18 | Meule de bois résineux de 8 m couverte de terre et de mottes, filets de fumée, rigole où coule le goudron noir dans une fosse, cabane de veille. On tire la poix des vieilles souches pour calfater les bateaux. | Jour et nuit pendant la cuisson, un veilleur bouche les trous à la pelle ; lueurs rouges après 20 h ; odeur de fumée à 300 m. | précisé |
| 25 | Snake Fence | AA15 | 4839, 153 | 25 | Longue clôture de lisses fendues posées en zigzag sans un clou, carré de maïs et de patates douces protégé à l'intérieur, épouvantail de chiffons. On clôture les champs, pas le bétail. | De 6 h à 10 h, un homme bine derrière sa mule ; corneilles sur les lisses ; le soir, une femme ramasse des haricots. | précisé |
| 26 | Sour Mash Thicket | U13 | 1518, 1337 | 14 | Sous un fourré de magnolias : chaudron de cuivre sur foyer de pierres, serpentin, tonneaux de moût, bocaux et sacs de sucre, foyer encore tiède. La prohibition a rendu ces fourrés écartés très fréquentés. | De nuit, lueur et voix basses ; le jour, personne, des guêpes ivres sur les cuves ; un filet de fumée se voit du chemin à l'aube. | précisé |
| 27 | Spiral-Split Pine | U14 | 1556, 684 | 10 | Pin géant ouvert de la cime au sol par une cicatrice en spirale, esquilles de 3 m plantées autour, pied noirci. La foudre choisit les arbres qui dépassent ; c'est elle qui allume les feux de la lande. | Personne ; après l'orage, odeur de résine brûlée et parfois une braise qui fume jusqu'au soir. | précisé |
| 28 | Split-Ear Hog Pen | U16 | 1562, -90 | 16 | Enclos de perches entrecroisées, auge creusée dans un tronc, panneau montrant les marques d'oreille de chaque famille. Les porcs vivent libres en forêt et sont rassemblés pour être marqués. | Au matin, un appel chanté et des grains de maïs : les porcs accourent ; à midi, truies et porcelets vautrés à l'ombre. | précisé |
| 29 | Steam Skidder | Z15 | 4353, 441 | 15 | Débusqueur sur patins de grumes : chaudière rouillée, deux tambours, câbles d'acier lovés dans les fougères, sillons rayonnant dans le sol. Il traînait les troncs jusqu'à la voie et labourait tout sur son passage. | Personne ; le métal claque en refroidissant au soir, un pic martèle la cheminée, des enfants y grimpent parfois l'après-midi. | précisé |
| 30 | Stump Sea | AA14 | 4564, 684 | 30 | Grande coupe rase : centaines de souches grises à hauteur de genou, quelques porte-graines isolés, jeunes pins en touffes d'herbe et vue jusqu'aux montagnes. Ce qui reste d'une forêt après la scierie. | Le matin, dindons qui grattent et alouettes ; l'après-midi, buses qui tournent ; personne. | précisé |
| 31 | Sundew Bank | Y13 | 3655, 1446 | 10 | Berge de tourbe nue couverte de milliers de petites rosettes rouges perlées, scintillantes à contre-jour, et une planche posée pour s'agenouiller. Ce sol trop pauvre oblige les plantes à manger des insectes. | Le matin, les perles accrochent le soleil ; moucherons englués ; parfois un instituteur à loupe et deux élèves penchés. | précisé |
| 32 | Tea Water Eye | Z15 | 4161, 441 | 18 | Gouille ronde de 15 m d'eau brun-noir en miroir parfait, bourrelet de sphaigne rouge et jaune, sarracénies penchées, tronc pâle affleurant. La tourbe teinte l'eau comme une infusion. | Le matin, fumerolles et reflet des pins ; à midi, ronds de gerris et grenouilles ; le soir, un héron immobile. | précisé |
| 33 | The Burnoff | AA13 | 4596, 1100 | 35 | Sol charbonneux de la saison, troncs noircis jusqu'à 2 m mais houppiers verts, fougères et herbes neuves d'un vert vif, gopher et cerfs bien visibles. Les éleveurs brûlent les broussailles pour faire revenir l'herbe. | Aube et soir, cerfs et dindons sur les pousses neuves ; buses à queue rousse à midi ; par endroits, une souche fume encore. | précisé |
| 34 | Tin Cup Spring | Z16 | 4007, -276 | 8 | Source dans un fût de cyprès enfoncé dans le sable, gobelet de fer-blanc pendu à un clou, petite planche gravée d'un merci, sentier usé. Une halte sûre sur une longue traversée sans eau potable. | Des passants à toute heure du jour boivent et repartent ; grenouille au fond du fût ; fraîcheur et fougères. | précisé |
| 35 | Tupelo Bee Gums | U14 | 1786, 876 | 12 | Douze sections de tupelo creux coiffées de planches et de pierres, sur une estrade entourée d'un fossé contre les fourmis, chaise et enfumoir. Le miel de la lande se vend en bocaux au bord du chemin. | De 9 h à 17 h, bourdonnement continu ; certains matins, une vieille femme voilée d'une moustiquaire ; la nuit, un ours a laissé des griffures. | précisé |
| 36 | Two-Cart Seine | AB16 | 5409, -282 | 20 | Grand filet à flotteurs étalé en demi-cercle, deux mules, cordages, paniers pleins d'algues et de poissons argentés. La pente douce permet de pêcher depuis le bord. | De 6 h à 9 h, huit personnes halent en cadence, mouettes criardes ; ensuite le filet sèche et un homme dort dessous la charrette. | précisé |
| 37 | White Bog Stakes | X13 | 3130, 1228 | 25 | Ligne de hautes perches badigeonnées de chaux, l'une coiffée d'une lanterne, traversant la tourbière au plus ferme. Sans elles, on s'enlise par temps de brume. | Les matins voilés, elles émergent une à une ; un colporteur les suit, sac au dos ; au crépuscule, engoulevents. | précisé |
| 38 | White Sand Baptizing | W14 | 2983, 876 | 18 | Plage de sable sur le ruisseau, deux perches plantées dans l'eau jusqu'à la taille, bancs de rondins, tente de toile pour se changer. Les assemblées des environs s'y retrouvent l'été. | Certains dimanches de 11 h à 13 h, assistance en blanc, cantiques lents portant loin ; les autres jours, des tortues et le courant. | précisé |
| 39 | White Tears Pines | Y16 | 3700, -398 | 25 | Bosquet de très vieux pins épargnés, troncs de 80 cm luisants de coulées de résine blanche autour de petits trous ronds. Trop creux au coeur pour intéresser la scierie, parfaits pour les petits pics. | De 6 h à 8 h et vers 18 h, une famille de petits pics piaille d'un tronc à l'autre ; lumière dorée entre les fûts. | précisé |
| 40 | Woodpecker Snag | X13 | 3118, 1074 | 12 | Grand pin mort de 15 m criblé de trous rectangulaires frais, copeaux larges comme la main au pied, écorce en lambeaux. Un arbre tué par la foudre devenu garde-manger. | De 6 h à 11 h et de 16 h à 18 h, deux grands pics à huppe rouge tambourinent, audibles à 300 m ; la nuit, une chouette dans la cavité du haut. | précisé |
| 41 | Yarb Woman's Shed | AA16 | 4833, -14 | 16 | Cabane sous un auvent couvert de bouquets de racines et de feuilles pendus, jarres, jardinet de simples borné de tessons bleus. Une femme fournit remèdes et teintures aux fermes sans médecin. | Le matin, elle cueille avec son panier ; l'après-midi, une visiteuse attend sur le banc ; chèvre et poules. | précisé |

## Blocs

<details><summary>32 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux | Eaux |
|---|---|---|---|---|---|
| U13 | jouable | 72 à 248 | 76 % | monts 26 %, pins 74 % |  |
| V13 | jouable | 90 à 191 | 99 % | pins 96 % |  |
| W13 | jouable | 65 à 149 | 94 % | pins 100 % | rivière 6 % |
| X13 | jouable | 53 à 97 | 98 % | pins 100 % | bayou 2 % |
| Y13 | jouable | 53 à 82 | 94 % | pins 100 % | bayou 6 % |
| Z13 | jouable | 55 à 244 | 95 % | pins 100 % | bayou 2 % |
| AA13 | jouable | -2 à 248 | 69 % | fjords 18 %, pins 82 % | mer 1 % |
| AB13 | jouable | -2 à 273 | 38 % | fjords 83 %, pins 15 % | mer 22 % |
| U14 | jouable | 52 à 120 | 95 % | pins 100 % | bayou 3 % |
| V14 | jouable | 43 à 137 | 97 % | pins 100 % |  |
| W14 | jouable | 44 à 94 | 98 % | pins 100 % | rivière 2 % |
| X14 | jouable | 33 à 64 | 95 % | pins 100 % | rivière 5 %, bayou 1 % |
| Y14 | jouable | 40 à 65 | 97 % | pins 100 % | bayou 3 % |
| Z14 | jouable | 38 à 66 | 98 % | pins 100 % | bayou 2 % |
| AA14 | jouable | 42 à 149 | 99 % | pins 100 % |  |
| AB14 | jouable | 49 à 192 | 89 % | campagne 51 %, pins 46 % |  |
| U15 | jouable | 53 à 93 | 100 % | pins 100 % |  |
| V15 | jouable | 40 à 70 | 97 % | pins 100 % | bayou 3 % |
| W15 | jouable | 40 à 57 | 100 % | pins 100 % |  |
| X15 | jouable | 17 à 59 | 94 % | pins 100 % | rivière 6 % |
| Y15 | jouable | 30 à 51 | 96 % | pins 100 % | bayou 4 % |
| Z15 | jouable | 32 à 50 | 98 % | pins 100 % | bayou 2 % |
| AA15 | jouable | 36 à 54 | 98 % | pins 98 % | bayou 2 % |
| AB15 | jouable | 13 à 92 | 99 % | campagne 93 %, pins 6 % |  |
| U16 | jouable | 11 à 92 | 100 % | campagne 69 %, pins 31 % |  |
| V16 | jouable | 11 à 53 | 97 % | campagne 6 %, pins 94 % | bayou 3 % |
| W16 | jouable | 20 à 52 | 99 % | pins 100 % | bayou 1 % |
| X16 | jouable | 15 à 51 | 97 % | pins 100 % | rivière 1 %, bayou 2 % |
| Y16 | jouable | 6 à 49 | 93 % | campagne 6 %, pins 94 % | rivière 6 %, bayou 1 % |
| Z16 | jouable | 12 à 52 | 100 % | campagne 40 %, pins 60 % |  |
| AA16 | jouable | 9 à 54 | 100 % | campagne 79 %, pins 21 % |  |
| AB16 | jouable | -6 à 36 | 93 % | campagne 45 %, plage 55 % | mer 6 % |

</details>
