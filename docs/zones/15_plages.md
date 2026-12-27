# 15. Plages

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Plages](cartes/15_plages.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m.

## Fiche

| | |
|---|---|
| Rectangle | blocs AC13 à AH24, soit 3 x 6 km ; x de 5500 à 8500, y de -4500 à 1500 (mètres de la carte) |
| Surface | 18,0 km², dont 5,0 de terre |
| Altitude | de 0 à 295 m |
| Milieux naturels (sur terre) | campagne 60 %, plage 34 %, fjords 6 % |
| Chemins | sentier 10,7 km, chemin de terre 3,9 km, route 2,0 km, rue de village 1,2 km |
| Habitat | 1 hameau, 2 fermes |
| Points d'intérêt | 26 |
| Contenu dans Unreal | relief et formes provisoires |
| Migration | à faire |
| Fiche | `monde/zones/15_plages/zone.json` |

## Voisines

| Zone | Limite commune | Fondu (m) | Ce qui change |
|---|---|---|---|
| [Îles du large](18_iles_du_large.md) | 6,0 km |  |  |
| [Fjords](02_fjords.md) | 3,0 km | 600 | cap rocheux et port ; on quitte la brume pour le soleil |
| [Rive sud](19_rive_sud.md) | 3,0 km |  |  |
| [Pinèdes et tourbières](08_pinedes_et_tourbieres.md) | 2,0 km | 700 | pins, pins parasols, dunes ; le vent de mer chasse la brume |
| [Bayou](10_bayou.md) | 2,0 km |  |  |
| [Zone industrielle](16_zone_industrielle.md) | 2,0 km |  |  |

## Ambiance

- **Saison** : été
- **Plus beau moment** : le lever du soleil sur la mer
- **Haut lieu** : Le phare et la ponte des tortues au clair de lune
- **Flore** : oyats, dunes à liserons, pins parasols du bord de mer
- **Faune** : tortues marines, dauphins, sternes, crabes, tortue caouanne, grand dauphin, pluviers et bécasseaux, pélican brun, lapin à queue blanche, raton laveur, tortue de Kemp, bec-en-ciseaux, mouette atricille, huîtrier d'Amérique, grande aigrette et aigrette neigeuse, balbuzard, frégate, grand héron, hirondelles, quiscale des marais, merle-bleu de l'Est, tambour rouge et truite de mer, tarpon, pompano et poissons de rouleau, mulet, requin bouledogue, raie pastenague, crevettes, bernard-l'ermite, donax et limule, méduses et physalie, huîtres et moules, anole vert, couleuvres (rayée, verte, roi), tortue à dos diamanté, moustiques, brûlots et taons, sauterelles, criquets et grillons, vaches et veaux, cochons, chiens, chats, poules et coq
- **État de la fiche** : ébauche

### Sol

- **relief** : dunes de 2 à 8 m, rides de 3 cm, empreintes qui restent
- **mouillure** : estran luisant ; sable sec ailleurs
- **transitions** : cap rocheux vers les fjords (roche, herbe sèche) ; vers les pinèdes : pins et sable gris sur 700 m

*matières*

| Matière | Part (%) | Couleur | Texture | Où |
|---|---|---|---|---|
| sable blanc-crème sec | 45 | #ECD69E | M:sable de plage sec ridé | haut de plage et dunes |
| sable mouillé | 15 | #C8B07A | bayou:damp_sand | estran |
| herbe de dune sur sable | 20 | #969C58 | montagne:aerial_grass_rock (pâle) | crête et arrière des dunes |
| aiguilles et sable sous les pins | 12 | #A88A5A | montagne:forrest_ground_01 (clair) | arrière-dune |
| laisse de mer | 8 | #B8A482 | M:coquillages et varech sec | ligne de haute mer |

### Arbres

| Espèce | Nom latin | Hauteur (m) | Tronc (cm) | Par hectare | Couleurs | Modèle | Où | A verifier | Envergure (m) |
|---|---|---|---|---|---|---|---|---|---|
| pin parasol | Pinus pinea | 6 à 14 | 30 à 70 | 20 à 150 | #426A36, #965C3C | carte:pin_parasol ; M:pin parasol détaillé | arrière des dunes | méditerranéen : choix de la carte validée ; l'équivalent local serait Pinus elliottii |  |
| chêne couché par le vent | Quercus virginiana | 2 à 6 |  | 2 à 30 | #3E5E30 | bayou:chene9 (couché) | arrière-pays |  | 4 à 10 |
| palmier sabal | Sabal palmetto | 3 à 8 |  | 1 à 15 | #4A7A3A | ville:palmiers | bouquets près du phare |  |  |

### Arbustes

| Espèce | Nom latin | Hauteur (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|
| palmier nain de Floride | Serenoa repens | 0,6 à 1,5 | 100 à 800 | #7A9460 | bayou:palmetto0-2 (glauque) | arrière-dune |
| cirier et houx yaupon | Morella, Ilex vomitoria | 0,5 à 2,5 | 50 à 400 | #3E5A30 | bayou:shrub_02, shrub_03 | creux abrités |

### Herbes et fleurs

| Espèce | Nom latin | Hauteur (m) | Touffes (m)2 | Couvert (%) | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| oyat d'Amérique | Uniola paniculata | 0,8 à 1,7 | 1,5 | 35 | #BCB068, #8C965A | carte:oyat ; M:oyat à panicules | crêtes des dunes |
| liseron des dunes | Ipomoea imperati | 0,02 à 0,1 | 2 | 15 | #5A8A40, #F6F2E8 | M:liseron rampant | pied des dunes |
| herbe rase | Spartina patens | 0,2 à 0,6 | 8 | 40 | #9AA060 | montagne:mt_herbe_seche | arrière-dune |

### Litière et bois mort

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| bois flotté | 0,4 à 6 | 10 à 60 | #B8AE9C | bayou:dead_tree_trunk, dry_branches_medium_01 (pâli) | laisse de mer |
| coquillages | 0,02 à 0,15 | 1000 à 8000 | #E8D8C4 | M:coquillages (5 formes) | estran |
| épave et membrures | 3 à 15 |  | #6A5A48 | M:épave de bois | une ou deux, à découvrir |
| traces et nids de tortues | 0,8 à 1,5 | 1 à 6 | #D8C490 | M:trace et nid | haut de plage, nuit |

### Rochers

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| rochers du cap et enrochements du phare | 0,5 à 4 | 50 à 200 | #7A746A | montagne:mt_rocm_a/b/c | cap et pied du phare seulement |

### Eau

| Type | Couleur | Voit jusqu a (m) | Profondeur (m) | Mouvement | Rives |
|---|---|---|---|---|---|
| mer chaude | turquoise #5CBEB6 puis bleu #16769E | 6 | 0 à 30 | rouleaux de 0,2 à 0,8 m toutes les 6 à 10 s, écume sur l'estran | sable lisse, bancs, îlots |
| mares de marée | #7AB8A8 | 1 | 0,05 à 0,4 | immobile | coquillages, petits crabes |

### Vent

- **direction** : sud-est, brise de mer
- **moyenne (m)s** : 3 à 7
- **rafales (m)s** : 10 à 18
- **selon l heure** : brise de terre faible à l'aube, brise de mer l'après-midi
- **effets** : oyats couchés, sable qui file à plus de 6 m/s, drapeau du phare

### Météo

- **température (°C)** : aube : 23 à 25 ; après-midi : 29 à 32
- **temps (%)** : dégagé : 60 ; nuageux : 25 ; couvert : 5 ; pluie : 3 ; orage : 7
- **brume** : rare ; voile d'embruns au loin
- **pluie neige** : grains sur la mer visibles de loin
- **particules** : embruns, sable rasant
- **lumière** : lever de soleil sur la mer ; clair de lune et ponte des tortues

### Sons

| Son | Genre | Heures | Portée (m) | Cadence | Fichier |
|---|---|---|---|---|---|
| ressac | localisé | 0-24 | 200 | boucle, rythme des rouleaux | M:ressac sur sable |
| sternes et mouettes | ponctuel | 5-20 | 200 | toutes les 4 à 20 s | synthese:mouette ; M:sternes |
| vent dans les pins et les oyats | fond | 0-24 |  | boucle | synthese:vent |
| corne de brume du phare | ponctuel | par brouillard | 3000 | toutes les 30 s | M:corne du phare |
| pas dans le sable sec et mouillé | ponctuel | 0-24 | 10 | à chaque pas | M:pas sable ; synthese:pas_mouille |
| grillons d'arrière-dune | fond | 20-5 |  | boucle | synthese:fond_insectes_nuit |

### Comportement des bêtes

| Espèce | Nom latin | Classe | Domestique | Effectif | Groupe | Heures | Saison | Habitat | Comportement | Reaction joueur | Sons | Chasse | Dangerosite | Modèle | A verifier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| tortue caouanne | Caretta caretta | reptile | non | 1 à 4 pontes par nuit de pleine lune | seules | 22-4 | été : présent | haut de plage | rampe, creuse, pond, repart (20 à 40 min) | distance (m) : 8 ; type : ignore ; action : continue si on reste derrière ; rentre à la mer si on s'approche de la tête | souffle, sable projeté | œufs, viande (commerce de l'époque) | nulle | carte:tortues ; M:tortue marine animée | pontes rares aux îles de Louisiane |
| grand dauphin | Tursiops truncatus | mammifère | non | 4 à 12 | groupe | 6-20 | été : présent | au large de 80 à 300 m | sauts | type : approche ; action : indifférents | souffle, sifflements | rien | nulle | M:dauphin |  |
| sternes | Thalasseus, Sterna | oiseau | non | 20 à 200 | bandes | 6-19 | été : présent | estran | les bécasseaux courent avec la vague | distance (m) : 10 ; type : fuit ; action : vol ras groupé puis se reposent plus loin | kîrr aigres | rien (œufs braconnés) | nulle | carte:sternes ; M:limicole |  |
| pluviers et bécasseaux | Charadrius, Calidris | oiseau | non | 20 à 200 | bandes de 10 à 100 | 6-19 | été : présent | estran | courent avec la vague | distance (m) : 10 ; type : fuit ; action : vol ras groupé puis se reposent | pîp flûtés | viande (chasse restreinte depuis 1918) | nulle | M:limicole |  |
| crabe fantôme | Ocypode quadrata | autre | non | 1 à 5 pour 10 m2 la nuit | seuls | 18-6 | été : présent | sable | courent de côté, rentrent au terrier | distance (m) : 3 ; type : fuit ; action : filent au trou | grattements | rien | nulle | bayou:crabe (pâle) |  |
| pélican brun | Pelecanus occidentalis | oiseau | non | 5 à 30 | file | 6-19 | été : présent | ligne des rouleaux | planent au ras des vagues | type : fuit ; action : indifférents | claquements de bec, plongeon | rien | nulle | carte:pelicans |  |
| lapin à queue blanche | Sylvilagus floridanus | mammifère | non | rares | seuls | aube et nuit | été : présent | dunes | fouillent | distance (m) : 8 ; type : fuit ; action : filent | cri si pris | viande, peau | nulle | bayou:lapin |  |
| raton laveur | Procyon lotor | mammifère | non | rares | seul ou mère et jeunes | soir et nuit | été : présent | dunes et cheniers | fouille l'eau et les déchets | distance (m) : 8 ; type : fuit ; action : grimpe ou file | chuintements, cris de dispute | viande, fourrure | faible | bayou:raton |  |
| tortue de Kemp | Lepidochelys kempii | reptile | non | rare | seules | au large, pontes rares de jour | été : présent | au large | broute les fonds, respire en surface | distance (m) : 15 ; type : fuit ; action : sonde | souffle | viande | nulle | M:tortue marine (petite) |  |
| bec-en-ciseaux | Rynchops niger | oiseau | non | 20 à 100 | bandes de 10 à 60 | aube, soir, nuit | été : présent | lagune d'arrière-plage | laboure l'eau avec le bec inférieur | distance (m) : 15 ; type : fuit ; action : vol groupé | aboiements nasillards | rien | nulle | M:sterne et bec-en-ciseaux |  |
| mouette atricille | Leucophaeus atricilla | oiseau | non | 50 à 200 | bandes | 5-20 | été : présent | ponton et phare | plane, se dispute le poisson | distance (m) : 5 ; type : fuit ; action : envol court | rire strident | rien | nulle | animaux:mouette |  |
| huîtrier d'Amérique | Haematopus palliatus | oiseau | non | quelques couples | couples | 6-19 | été : présent | bancs | bec rouge, ouvre les huîtres | distance (m) : 20 ; type : fuit ; action : vole en criant | sifflet perçant | rien | nulle | M:limicole (grand) |  |
| grande aigrette et aigrette neigeuse | Ardea alba, Egretta thula | oiseau | non | 5 à 20 | seules ou petits groupes | 6-19 | été : présent | bâches de marée | pêchent, volent en ligne au soir | distance (m) : 15 ; type : fuit ; action : envol ; la colonie part en alarme à 34 m | croassements | rien (protégée depuis 1918 ; plumes braconnées) | nulle | bayou:aigrette_guet, aigrette_peche, aigrette_vol |  |
| balbuzard | Pandion haliaetus | oiseau | non | 2 à 4 | seul ou couple au nid | 7-19 | été : présent | phare et pieux | vol sur place puis plongeon | distance (m) : 25 ; type : fuit ; action : s'envole en sifflant ; alarme au nid | sifflements | plumes | nulle | bayou:buse (balbuzard) |  |
| frégate | Fregata magnificens | oiseau | non | 2 à 8 | 3 à 15 | 8-18 | été : présent | haut au-dessus | plane sans un battement, vole les poissons | distance (m) : 0 ; type : ignore ; action : indifférente | muette en vol | rien | nulle | M:frégate |  |
| grand héron | Ardea herodias | oiseau | non | 2 à 5 | seul | 6-19 | été : présent | lagune | guette immobile, pique | distance (m) : 16 ; type : fuit ; action : s'envole au ras de l'eau | frahnk rauque | rien | nulle | bayou:heron_guet |  |
| hirondelles | Hirundo, Petrochelidon, Tachycineta | oiseau | non | passages | vols de 10 à 100 | 6-19 | été : présent | dunes | rasent l'eau et l'herbe, nids de boue | distance (m) : 3 ; type : ignore ; action : passent à frôler | gazouillis | rien | nulle | bayou:hirondelle |  |
| quiscale des marais | Quiscalus major | oiseau | non | nuées | nuées | 6-19 | été : présent | oyats et roseaux | chantent sur les massettes, nuées au soir | distance (m) : 10 ; type : fuit ; action : nuée qui se lève et se repose | conk-la-rî, grincements | rien (ennemi du riz) | nulle | bayou:carouge |  |
| merle-bleu de l'Est | Sialia sialis | oiseau | non | rares | couples et familles | 6-19 | été : présent | pins | guette du piquet, pique au sol | distance (m) : 10 ; type : fuit ; action : piquet suivant | gazouillis doux | rien | nulle | M:passereau |  |
| tambour rouge et truite de mer | Sciaenops ocellatus, Cynoscion nebulosus | poisson | non | bancs | bancs | aube et soir | été : présent | rouleaux et passes | queues hors de l'eau sur les hauts-fonds | distance (m) : 8 ; type : fuit ; action : sillages | grognements de tambour | pêche : chair | nulle | bayou:poisson (cuivré) |  |
| tarpon | Megalops atlanticus | poisson | non | quelques-uns | seul ou petit banc | aube et soir | été : présent | passes | roule en surface, bonds d'argent | distance (m) : 15 ; type : fuit ; action : sonde | fracas des bonds | pêche sportive : écailles en trophée | faible | M:grand poisson marin | pêche au tarpon célèbre à Grand Isle à l'époque |
| pompano et poissons de rouleau | Trachinotus carolinus | poisson | non | bancs | bancs | 6-19 | été : présent | rouleaux | dans les vagues | distance (m) : 5 ; type : fuit ; action : s'écartent | aucun | pêche : chair | nulle | bayou:poisson (argenté) |  |
| mulet | Mugil cephalus | poisson | non | bancs | bancs | 6-20 | été : présent | lagune | sauts répétés | distance (m) : 6 ; type : fuit ; action : s'éloignent | claques sur l'eau | pêche : chair, œufs | nulle | bayou:poisson |  |
| requin bouledogue | Carcharhinus leucas | poisson | non | 1 à 2 | seul | 0-24 | été : présent | au-delà des bancs | aileron dans les passes, remonte le fleuve | distance (m) : 20 ; type : ignore ; action : tourne autour de la barque ; danger pour le nageur ; si provoque : blessé, acculé ou serré de trop près : attaque | remous | pêche : huile, mâchoire | forte | M:requin |  |
| raie pastenague | Hypanus | poisson | non | quelques-unes | seule | 0-24 | été : présent | hauts-fonds | enfouie dans le sable des hauts-fonds | distance (m) : 2 ; type : fuit ; action : s'envole du sable ; pique si on marche dessus ; si provoque : blessé ou acculé : fait face et peut frapper | nuage de sable | pêche : ailes | moyenne | M:raie |  |
| crabe bleu | Callinectes sapidus | autre | non | commun | seuls | 0-24 | été : présent | lagune | marchent de côté, pinces levées | distance (m) : 1,5 ; type : menace ; action : recule pinces ouvertes | cliquetis | pêche : chair | faible | bayou:crabe |  |
| crevettes | Litopenaeus, Macrobrachium | autre | non | nuées | nuées | 0-24 | été : présent | passes | sautent devant l'étrave ; au filet | distance (m) : 2 ; type : fuit ; action : bondissent | grésillement | pêche : chair | nulle | bayou:ecrevisse (grise, petite) |  |
| bernard-l'ermite, donax et limule | Pagurus, Donax, Limulus | autre | non | innombrables | nombreux | 0-24 | été : présent | estran | sur l'estran, suivent la vague | distance (m) : 1 ; type : ignore ; action : rentrent ou s'enfouissent | cliquetis | récolte : coquillages (soupe) | nulle | M:petites bêtes de grève |  |
| méduses et physalie | Chrysaora, Physalia | autre | non | échouages | échouées ou dérivantes | 0-24 | été : présent | laisse de mer | voile bleue de la physalie sur le sable | distance (m) : 0 ; type : ignore ; action : brûlent au toucher ; si provoque : blessé ou acculé : fait face et peut frapper | aucun | rien | moyenne | M:méduse |  |
| huîtres et moules | Crassostrea virginica, Mytilus | autre | non | bancs | bancs | 0-24 | été : présent | lagune | à découvert à marée basse | distance (m) : 0 ; type : ignore ; action : se ferment | petits claquements | récolte : chair, coquilles | nulle | M:bancs de coquillages |  |
| anole vert | Anolis carolinensis | reptile | non | quelques-uns | seuls | 8-18 | été : présent | pins et cabanes | gonfle sa gorge rose sur les grilles | distance (m) : 2 ; type : fuit ; action : change de côté du poteau | muet | rien | nulle | bayou:anole |  |
| couleuvres (rayée, verte, roi) | Thamnophis, Opheodrys, Lampropeltis | reptile | non | rare | seules | 8-18 | été : présent | dunes | traversent les chemins | distance (m) : 3 ; type : fuit ; action : filent dans l'herbe | froissement | rien | nulle | bayou:couleuvre |  |
| tortue à dos diamanté | Malaclemys terrapin | reptile | non | rare | petits groupes | 8-18 | été : présent | marais d'arrière-plage | marais salés, tête tachetée | distance (m) : 8 ; type : fuit ; action : plonge | plouf | viande de luxe (restaurants) | nulle | bayou:tortue (teintes) |  |
| moustiques | Aedes, Anopheles, Culex | insecte | non | soir | nuages | soir et aube surtout | été : présent | arrière-dune | tournent autour de la tête et des lampes | distance (m) : 0 ; type : attaque ; action : piquent ; la moustiquaire et la fumée les éloignent | zonzon aigu | rien | faible | bayou:moustique (particules) |  |
| brûlots et taons | Culicoides, Tabanus | insecte | non | été | quelques-uns | jour d'été | été : présent | dunes | harcèlent hommes et bêtes | distance (m) : 0 ; type : attaque ; action : piquent | bourdonnement | rien | faible | bayou:moustique (particules, gros) |  |
| sauterelles, criquets et grillons | Acrididae, Gryllidae | insecte | non | chœurs | innombrables | 0-24 | été : présent | oyats | jaillissent devant les pas | distance (m) : 1 ; type : fuit ; action : sautent | stridulations | appât de pêche | nulle | bayou:criquet, sauterelle |  |
| vaches et veaux | Bos taurus | mammifère | oui | 5 à 15 | troupeaux de 3 à 40 | 6-20 | été : présent | cheniers | paissent, ruminent couchées | distance (m) : 4 ; type : ignore ; action : regardent passer | meuglements, sonnailles | bête d'un habitant (délit) | faible | M:vache |  |
| cochons | Sus domesticus | mammifère | oui | quelques-uns | 2 à 20 | 0-24 | été : présent | arrière-dune | se vautrent ; en liberté au bois avec l'oreille marquée | distance (m) : 4 ; type : ignore ; action : grognent, se poussent | grognements, cris | bête d'un habitant (marque à l'oreille) | faible | M:cochon (dériver de bayou:sanglier) |  |
| chiens | Canis familiaris | mammifère | oui | 1 à 3 | seuls ou avec quelqu'un | 0-24 | été : présent | phare et pêcheurs | trottent, dorment à l'ombre | distance (m) : 4 ; type : approche ; action : viennent flairer, aboient | aboiements | rien (animal de compagnie) | faible | animaux:shiba, labrador ; bayou:chien |  |
| chats | Felis catus | mammifère | oui | 2 à 5 | seuls | 0-24 | été : présent | port | dorment, se toilettent, chassent les rats | distance (m) : 3 ; type : fuit ; action : s'éloignent ou se laissent caresser | miaulements, ronronnement | rien (animal de compagnie) | nulle | animaux:chat |  |
| poules et coq | Gallus gallus | oiseau | oui | 10 à 20 | basse-cour | 6-19, rentrées la nuit | été : présent | maison du gardien | grattent, picorent ; le coq chante à l'aube | distance (m) : 2 ; type : fuit ; action : trottent en caquetant | caquets, cocorico | bête d'un habitant (vol) | nulle | M:poule et coq |  |

### Chemins

- **chemin de terre** : matière : chemin de coquilles et de sable tassé derrière la dune ; couleur : #C8B088 ; largeur (m) : 2,8 ; bords : oyats, palmettos
- **sentier** : matière : sentier de sable entre les buttes ; couleur : #D6BE8E ; largeur (m) : 0,8 ; bords : herbes de dune, pins tordus
- **sente** : matière : trace dans le sable, effacée par le vent ; couleur : #D8C69C ; largeur (m) : 0,35 ; bords : aucun
- **ouvrages** : caillebotis sur les dunes, passerelles sur les lagunes, cale de barques
- **reperes** : bois flotté dressé en repère, perches à filets, le phare comme amer

## Villages et fermes

| N° | Nom | Rang | Bloc | X, y | Maisons | Type | Activité |
|---|---|---|---|---|---|---|---|
| V1 | Decima Point | hameau | AD17 | 6182, -926 | 11 | village de pêcheurs et trappeurs isleños | crevettes et poisson l'été, rat musqué l'hiver |
| V2 | The Old Plow Farm | ferme | AC19 | 5545, -1707 | 1 |  |  |
| V3 | Turkey Yard Place | ferme | AG15 | 7805, 448 | 1 |  |  |

<details><summary>V1 Decima Point</summary>

- **id** : h_pointe_decima
- **emprise** : 150
- **maisons** : 11
- **forme** : anse
- **type** : village de pêcheurs et trappeurs isleños
- **style** : maisons basses de planches le long de la grève, filets sur perches, pirogues et peaux sur cadres
- **matériaux** : planches, palmettes, coquilles
- **couleurs** : #4A7FB0, #F2D16B, #E8E2D0
- **repère** : nom : le mât de guet à échelle et ses fanions ; hauteur (m) : 12
- **activité** : crevettes et poisson l'été, rat musqué l'hiver
- **publics** : salle commune, chapelle, magasin, puits
- **métiers** : pêcheurs, trappeurs, chasseurs de canards
- **champs** : potager, patates douces
- **bêtes** : chèvres, poules, chiens
- **communauté** : familles venues des Canaries, de langue espagnole
- **habitudes** : cuisine : caldo de légumes et de poisson, canard au riz ; musique : décimas chantées a cappella par les anciens ; fete : la veillée aux décimas avant la saison de piégeage ; marche : l'acheteur de peaux en bateau
- **odeurs** : peaux, sel, bouillon
- **sons** : chant seul, ressac, espagnol sur les galeries
- **habitants** : Très pauvres hors saison, ils doivent leur barque au marchand.
- **eau** : pluie en citerne
- **poi** : h_pointe_decima

</details>

<details><summary>V2 The Old Plow Farm</summary>

- **id** : f00_13
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : puits
- **métiers** : fermiers
- **champs** : patates douces, coton, potager
- **bêtes** : dindes, vaches
- **habitants** : Famille blanche pauvre de métayers, endettée au magasin elle aussi.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V3 Turkey Yard Place</summary>

- **id** : f00_14
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : puits
- **métiers** : fermiers
- **champs** : patates douces, pâturage, potager
- **bêtes** : dindes, poules
- **habitants** : Petite famille cadienne propriétaire, peu d'argent, beaucoup de bras.
- **statut** : propriétaire
- **eau** : puits

</details>

## Haut lieu

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| H1 | The Great Light | AF19 | 7450, -1800 | 60 | Grand phare de 45 m en briques à bandes noires et blanches, lanterne à lentille taillée, escalier à vis, maison des gardiens à vérandas, citerne, magasin à pétrole et corne de brume, enrochements au pied. À la pointe la plus avancée, devant les hauts-fonds. | Feu tournant du crépuscule à l'aube ; gardien qui astique la lentille le matin ; pélicans en file, dauphins au large ; corne toutes les 30 s par brume ; tortues à la pleine lune. | précisé |

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | Decima Point | AD17 | 6182, -926 | 150 | Hameau de 11 maisons : village de pêcheurs et trappeurs isleños. Repère : le mât de guet à échelle et ses fanions. Activité : crevettes et poisson l'été, rat musqué l'hiver. Style : maisons basses de planches le long de la grève, filets sur perches, pirogues et peaux sur cadres. Bâtiments : salle commune, chapelle, magasin et puits. Très pauvres hors saison, ils doivent leur barque au marchand. | Chant seul, ressac, espagnol sur les galeries ; odeurs : peaux, sel, bouillon. Cuisine : caldo de légumes et de poisson, canard au riz ; musique : décimas chantées a cappella par les anciens ; fête : la veillée aux décimas avant la saison de piégeage ; marché : l'acheteur de peaux en bateau. | précisé |
| L2 | Golden Shell Bathhouse | AC20 | 5690, -2343 | 70 | Pavillon à coupole et galeries sur pieux, rangée de cabines rayées, jetée de 80 m, parasols, guinguette à glaces et terminus des charrettes. La mer la plus douce et le sable le plus fin à portée de la ville. | De 10 h à 19 h, baigneurs en costumes de laine, photographe à la boîte sur trépied, cris d'enfants, marchand de glaces ; le soir, phonographe et lampions ; la nuit, un veilleur. | précisé |
| L3 | Surfmen's Station | AC17 | 5633, -647 | 60 | Grande maison blanche à toit rouge avec tour de veille, hangar à deux portes et rails de lancement jusqu'à la mer, canot blanc sur chariot, mât à signaux, portique d'exercice. Posée devant des hauts-fonds où les navires s'échouent. | Exercice du canot certains matins à 9 h avec coups de sifflet ; guetteur jour et nuit ; le soir, un homme patrouille la plage avec sa lanterne. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Banana Wrack Beach | AF18 | 7201, -1447 | 22 | Caisses éventrées, dizaines de bananes noircies, un piano droit debout dans le sable, tonnelets cerclés. La pontée d'un caboteur jetée à la mer au dernier grain. | Crabes et mouettes à toute heure ; un ramasseur d'épaves charge sa charrette le matin ; une touche de piano sonne au vent. | précisé |
| 2 | Beach-Bogged Tourer | AD18 | 6388, -1018 | 12 | Automobile haute à capote de toile enfoncée jusqu'aux moyeux, planches glissées sous les roues, malle et panier posés à côté. La piste derrière la dune trompe les promeneurs de la ville. | En fin de matinée, un couple pousse et peste pendant qu'un paysan amène sa mule ; sinon les traces de la veille. | précisé |
| 3 | Big Red Bell | AD17 | 6351, -828 | 12 | Bouée de chenal de 3 m couchée, cloche de bronze verdie, chaîne serpentant vers l'eau, numéro peint. Rompue par la tempête. | La cloche tinte quand le ressac la soulève ; un pélican perché ; personne. | précisé |
| 4 | Blue Bladder Wrack | AD20 | 6113, -2183 | 18 | Ligne de la haute mer semée de dizaines de physalies bleu violet gonflées comme des ballons, filaments dans le sable, algues brunes. Le vent du sud-est les pousse ici après un grain. | Elles brillent au soleil du matin ; bécasseaux qui les évitent ; un père retient ses enfants. | précisé |
| 5 | Bottle Letter Bench | AE18 | 6586, -1025 | 10 | Banc de bois flotté entouré de bouteilles trouvées, plantées goulot en l'air avec leurs papiers, une caisse de crayons. Ceux qui passent en ajoutent une ou en lisent. | Un passant de temps en temps ; les goulots sifflent au vent ; hérons. | précisé |
| 6 | Buried Brick Floor | AD19 | 6298, -1921 | 22 | Creux de sable soufflé découvrant un dallage de briques, un seuil, une cheminée tronquée et des tessons de faïence bleue. Un hameau avalé par la dune après l'ouragan qui le vida. | Sable qui file en sifflant quand le vent force ; un collectionneur à chapeau fouille certains matins ; lapins au soir. | précisé |
| 7 | Cable Hut | AC17 | 5537, -890 | 12 | Petite casemate de briques à porte verte, gros câble goudronné sortant de terre du côté de la plage, borne à plaque interdisant de mouiller l'ancre. Le télégraphe passe sous la mer jusqu'aux ports d'en face. | Une fois le matin, un employé vient relever ses appareils ; bourdonnement léger ; sinon le ressac. | précisé |
| 8 | Cape Tide Pools | AC15 | 5614, 153 | 16 | Dalles de roche basse creusées de mares claires à anémones, petits crabes et coquillages, à la jonction des falaises et du sable. Là où la côte froide devient côte chaude. | À marée basse, des écoliers avec des bocaux ; hérons ; l'eau claque dans les fentes à marée haute. | précisé |
| 9 | Checkered Daymark | AF19 | 7342, -1690 | 10 | Pyramide de charpente de 12 m à panneau peint en damier noir et blanc, sans feu. Repère de jour pour les bateaux, à aligner avec le phare. | Des faucons pèlerins de passage sur la pointe ; claquement d'une planche au vent ; personne. | précisé |
| 10 | Driftwood Tipi | AD19 | 6151, -1978 | 12 | Abri en troncs pâles dressés en cône, lambeau de voile pour auvent, collier de coquillages, foyer noirci. Construit et agrandi par tous ceux qui passent. | L'après-midi, des enfants y jouent aux naufragés ; la nuit, parfois un feu et deux promeneurs ; au matin des ratons fouillent. | précisé |
| 11 | High Sea Oat Dune | AE19 | 6906, -1697 | 30 | La plus haute dune de la presqu'île, huit mètres, caillebotis et rampe de cordes, oyats couchés, vue sur le phare, la station et les îlots au large. | Au lever du soleil, un couple ou un peintre ; éperviers planant sur l'ascendance ; après-midi, sable brûlant et cerf-volant d'enfant. | précisé |
| 12 | Painter's Parasol | AC18 | 5998, -1063 | 10 | Chevalet, ombrelle blanche plantée, boîte de tubes, toile inachevée montrant le phare. La lumière du matin attire les artistes de la ville. | De 7 h à 11 h, une femme en blouse peint et plisse les yeux ; l'après-midi, seule la toile retournée contre le vent. | précisé |
| 13 | Professor's Turtle Tent | AD18 | 6264, -1103 | 15 | Tente de toile, table pliante avec balance et pied à coulisse, carnets, plaques numérotées, tamis. Un naturaliste d'université compte nids et coquillages pendant l'été. | Le jour, il mesure et note sous un casque de toile ; la nuit, lampe torche sur la plage. | précisé |
| 14 | Salt Horse Flats | AE19 | 6548, -1850 | 30 | Pâtis de spartine et de flaques derrière la dune, crins aux buissons, sentes croisées, un trou creusé au sabot pour trouver l'eau douce. Chevaux redevenus sauvages depuis un naufrage, dit-on. | Matin et soir, une petite harde broute puis galope dans l'écume ; à midi, ils restent dans l'eau pour fuir les mouches. | précisé |
| 15 | Sandblown Markers | AE18 | 6542, -1172 | 15 | Six stèles de bois et de pierre rongées dans un enclos de coquilles sous des genévriers tordus, noms de navires à demi effacés. Des équipages perdus sur la côte. | Le gardien du phare y passe le dimanche balayer le sable ; sinon le vent dans les branches. | précisé |
| 16 | Schooner Ribs | AE19 | 6938, -1959 | 20 | Quille de 20 m et membrures noires dressées en deux rangs dans le sable mouillé, chevilles de bronze, coquillages accrochés. Drossée par une tempête avant que le phare soit rallumé. | À marée basse, des enfants courent entre les côtes ; sternes ; à marée haute, l'eau bouillonne autour. | précisé |
| 17 | Shaded Lantern Nest | AF20 | 7130, -2010 | 14 | Enclos de quatre piquets et de filet autour d'un nid, chaise basse, lanterne voilée de rouge, ardoise avec une date. Un vieil homme protège les oeufs des ratons. | De 20 h à 5 h, il veille ; certaines nuits d'août, des dizaines de petites tortues dévalent vers la mer brillante ; le jour, la chaise vide. | précisé |
| 18 | Sparkle Cove | AC20 | 5959, -2170 | 25 | Petite anse calme fermée par deux pointes de sable, ponton bas et barque blanche. Le plancton s'y rassemble et fait luire l'eau. | Après 21 h, chaque vague et chaque coup de rame s'allume en bleu-vert, des mulets tracent des éclairs ; le jour, une anse banale à crabes. | précisé |
| 19 | Steamer Boiler | AC20 | 5838, -2266 | 18 | Énorme chaudière cylindrique rouillée et un bout de roue à demi dans la zone des rouleaux, l'eau jaillissant par ses trous. Tout ce qui reste d'un vapeur côtier échoué. | Jets d'écume et grondement creux à chaque vague ; cormorans dessus ; un pêcheur à la ligne l'après-midi. | précisé |
| 20 | Surf Rods | AG19 | 7617, -1914 | 14 | Trois longues cannes de bambou dans des tubes, seau, pliant et parasol de toile, épuisette. La fosse au bord attire les gros poissons. | De 5 h à 9 h et de 17 h à 20 h, un pêcheur en pantalon retroussé, grelot au bout des cannes ; à midi il a laissé sa place à un goéland. | précisé |
| 21 | Turtle Crawl Tracks | AE19 | 6638, -1998 | 18 | Double trace de nageoires large d'un mètre montant de la mer à une cuvette de sable brassé au pied des dunes, piquet marqueur planté par un gardien. Lieu de ponte préféré. | De 22 h à 4 h à la pleine lune, une tortue monte, creuse, pond et repart ; au matin, seules les traces. | précisé |
| 22 | Wind-Combed Oaks | AC17 | 5990, -960 | 30 | Bosquet de chênes verts rasés en biseau par les embruns, voûte basse où l'on marche courbé, sol de feuilles sèches et fraîcheur soudaine. Seul abri avant la dune. | Cardinaux et moqueurs ; des ouvriers y mangent à midi ; la nuit, ratons et chouette. | précisé |

## Blocs

<details><summary>38 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux | Eaux |
|---|---|---|---|---|---|
| AC13 | jouable | -2 à 296 | 29 % | fjords 100 % | mer 28 % |
| AD13 | décor | -2 à 222 | 2 % | campagne 7 %, fjords 93 % | mer 78 % |
| AE13 | jouable | -2 à 186 | 6 % | campagne 92 %, fjords 8 % | mer 71 % |
| AF13 | jouable | -8 à 192 | 14 % | campagne 100 % | mer 68 % |
| AC14 | jouable | -2 à 189 | 41 % | campagne 80 %, fjords 20 % | mer 24 % |
| AD14 | jouable | -2 à 195 | 13 % | campagne 91 %, fjords 9 % | mer 62 % |
| AE14 | jouable | -2 à 243 | 65 % | campagne 100 % | mer 1 % |
| AF14 | jouable | -9 à 232 | 39 % | campagne 100 % | mer 17 % |
| AG14 | jouable | -13 à 184 | 59 % | campagne 100 % | mer 33 % |
| AH14 | jouable | -24 à 163 | 14 % | campagne 100 % | mer 76 % |
| AC15 | jouable | -8 à 220 | 64 % | campagne 91 %, plage 9 % | mer 18 % |
| AD15 | jouable | -5 à 242 | 58 % | campagne 94 %, plage 6 % | mer 5 % |
| AE15 | jouable | -11 à 272 | 52 % | campagne 96 % | mer 17 % |
| AF15 | jouable | -14 à 217 | 38 % | campagne 100 % | mer 40 % |
| AG15 | jouable | -16 à 192 | 34 % | campagne 100 % | mer 48 % |
| AH15 | jouable | -21 à 165 | 24 % | campagne 99 % | mer 63 % |
| AC17 | jouable | -17 à 13 | 67 % | campagne 6 %, plage 94 % | mer 33 % |
| AD17 | jouable | -21 à 6 | 37 % | plage 100 % | mer 63 % |
| AE17 | jouable | -28 à 6 | 16 % | plage 100 % | mer 84 % |
| AC18 | jouable | 5 à 14 | 100 % | campagne 87 %, plage 13 % |  |
| AD18 | jouable | 4 à 14 | 100 % | campagne 77 %, plage 23 % |  |
| AE18 | jouable | -13 à 13 | 85 % | campagne 24 %, plage 76 % | mer 15 % |
| AF18 | jouable | -26 à 7 | 17 % | plage 100 % | mer 83 % |
| AC19 | jouable | 6 à 14 | 100 % | campagne 92 %, plage 8 % |  |
| AD19 | jouable | 3 à 14 | 100 % | campagne 71 %, plage 29 % |  |
| AE19 | jouable | -4 à 13 | 96 % | campagne 34 %, plage 66 % | mer 4 % |
| AF19 | jouable | -8 à 12 | 96 % | plage 95 % | mer 4 % |
| AG19 | jouable | -20 à 8 | 29 % | plage 100 % | mer 71 % |
| AC20 | jouable | -16 à 8 | 69 % | campagne 12 %, plage 88 % | mer 26 %, rivière 5 % |
| AD20 | jouable | -23 à 6 | 35 % | plage 100 % | mer 65 % |
| AF20 | jouable | -24 à 3 | 11 % | plage 100 % | mer 89 % |
| AH20 | jouable | -32 à 2 | 7 % | plage 100 % | mer 93 % |
| AF21 | jouable | -20 à 3 | 26 % | plage 100 % | mer 74 % |
| AG21 | jouable | -18 à 4 | 24 % | plage 100 % | mer 76 % |
| AE22 | jouable | -18 à 4 | 29 % | plage 100 % | mer 71 % |
| AD23 | jouable | -22 à 2 | 7 % | plage 100 % | mer 93 % |
| AC24 | jouable | -39 à -3 | 0 % |  | mer 33 %, fleuve 67 % |
| AD24 | jouable | -46 à -3 | 0 % |  | mer 78 %, fleuve 22 % |

</details>
