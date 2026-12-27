# 16. Zone industrielle

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Zone industrielle](cartes/16_zone_industrielle.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m.

## Fiche

| | |
|---|---|
| Rectangle | blocs Y21 à AB24, soit 2 x 2 km ; x de 3500 à 5500, y de -4500 à -2500 (mètres de la carte) |
| Surface | 4,0 km², dont 2,6 de terre |
| Altitude | de 0 à 8 m |
| Milieux naturels (sur terre) | industrie 52 %, plage 21 %, faubourgs 20 %, campagne 7 % |
| Chemins | sentier 9,3 km, voie ferrée 1,5 km, chemin de terre 0,5 km |
| Habitat | aucun village |
| Points d'intérêt | 26 |
| Contenu dans Unreal | relief et formes provisoires |
| Migration | à faire |
| Fiche | `monde/zones/16_zone_industrielle/zone.json` |

## Voisines

| Zone | Limite commune | Fondu (m) | Ce qui change |
|---|---|---|---|
| [Bayou](10_bayou.md) | 2,0 km |  |  |
| [Rive sud](19_rive_sud.md) | 2,0 km |  |  |
| [Plages](15_plages.md) | 2,0 km |  |  |
| [Faubourgs](17_faubourgs.md) | 1,0 km | 250 | rues de maisons d'ouvriers au pied des usines |
| [Vieux Carré](14_vieux_carre.md) | 1,0 km | 400 | échoppes, entrepôts de plus en plus grands, rails dans la rue |

## Ambiance

- **Saison** : été
- **Plus beau moment** : le soir : lampes, vapeur et fumées sur le fleuve
- **Haut lieu** : Le port et sa gare de triage au crépuscule
- **Flore** : herbes folles entre les voies, saules des berges, ronces
- **Faune** : mouettes, pigeons, rats, chats errants, hérons sur les pontons, bihoreau, grand héron, mule de halage et de camionnage, chien de gardien, chauve-souris, souris grise, moineau domestique, hirondelles, martinet ramoneur, engoulevent d'Amérique, urubu noir, corneille d'Amérique, pélican brun, carouge à épaulettes et quiscale, moqueur polyglotte, opossum, raton laveur, crapauds, couleuvres (rayée, verte, roi), rainettes, barbue et poisson-chat, lépisosté alligator, esturgeon, chevrettes de rivière, écrevisses, blattes américaines, mouches, moustiques, araignées tisseuses, papillons de nuit, chevaux de trait, chien bâtard jaune, poules et coq
- **État de la fiche** : ébauche

### Sol

- **relief** : ornières de 5 à 15 cm, tas de charbon, de sable et de coquilles de 1 à 5 m
- **mouillure** : flaques noires irisées, boue dans les ornières, vapeur au sol près des purges
- **transitions** : vers la ville (400 m) : entrepôts puis échoppes, pavés puis brique ; vers l'est (500 m) : terrains vagues, friches puis prés ; vers le nord : maisons d'ouvriers

*matières*

| Matière | Part (%) | Couleur | Texture | Où |
|---|---|---|---|---|
| terre noire de charbon et de mâchefer | 30 | #4A423A | M:mâchefer et poussière de charbon | gare de triage, cours d'usine |
| ballast et traverses | 15 | #8A8076 | montagne:river_small_rocks (gris brun) ; traverses:wood_planks_grey | faisceau de voies |
| pavés gras et briques | 20 | #6E5A50 | ville:cobblestone_floor_08, large_red_bricks | rues d'entrepôts, quais de chargement |
| planchers de quai | 8 | #7A664E | ville:weathered_planks | appontements sur pieux |
| terre battue avec ornières | 15 | #8A6A48 | bayou:park_dirt | dessertes et chantiers |
| friche herbeuse | 12 | #80803E | montagne:aerial_grass_rock (sec) | terrains vagues, vers l'est |

### Arbres

| Espèce | Nom latin | Hauteur (m) | Tronc (cm) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| saule noir des berges | Salix nigra | 6 à 14 | 20 à 60 | 5 à 60 | #8A9A4A | carte:saule ; M:saule noir | rives entre les quais |
| faux lilas (margousier) | Melia azedarach | 5 à 10 | 20 à 50 | 2 à 15 | #5A7A34, #C8B45A | M:margousier à baies jaunes | terrains vagues et cours |
| peuplier et micocoulier spontanés | Populus deltoides, Celtis | 8 à 18 | 20 à 70 | 1 à 20 | #7A9240 | M:peuplier | friches de l'est |
| chêne isolé épargné | Quercus virginiana | 8 à 14 |  | 0,2 à 2 | #32582A | bayou:chene6 | près de la maison du chef de gare |

### Arbustes

| Espèce | Nom latin | Hauteur (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|
| ronces | Rubus trivialis | 0,3 à 1,5 | 200 à 1500 | #4A5A2E, #6A2A34 | M:roncier | remblais, clôtures, wagons abandonnés |
| baccharis et sureau | Baccharis, Sambucus canadensis | 1 à 3 | 50 à 400 | #6A8448, #F0ECD8 | montagne:mt_arbuste_a | fossés |
| ricin | Ricinus communis | 1 à 3 | 5 à 60 | #5A7030, #8A2A20 | M:ricin | décombres |

### Herbes et fleurs

| Espèce | Nom latin | Hauteur (m) | Touffes (m)2 | Couvert (%) | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| herbes folles entre les voies | Cynodon, Sorghum halepense | 0,05 à 1,2 | 4 | 30 | #8A8E46, #A89A58 | montagne:mt_herbe_seche, mt_touffe | voies de garage et talus ; rien sur les voies principales |
| ambroisie, amarante, verge d'or | Ambrosia, Amaranthus, Solidago | 0,3 à 1,8 | 1,5 | 25 | #6A8A3A, #C8A828 | M:adventices hautes | terrains vagues |
| roseaux des fossés | Typha | 1 à 2 | 3 | 30 | #7A8A40 | bayou:roseaux0-2 | fossés et anses |
| volubilis sur les grillages de bois | Ipomoea | 0,5 à 2,5 | 0,2 | 3 | #5A6AD0 | M:liseron grimpant | palissades |

### Litière et bois mort

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| traverses et rails de réemploi empilés | 2 à 10 | 3 à 15 | #5A4636 | procédural | bords de la gare |
| tonneaux de mélasse, sacs de sucre et de café, balles de coton | 0,6 à 1,5 | 20 à 150 | #C8BCA0 | ville:wine_barrel_01 ; M:balle de coton cerclée, sacs, régimes de bananes | quais et magasins |
| tas de charbon, de briques cassées, de ferraille | 1 à 6 | 2 à 10 | #2E2A28 | M:tas de charbon et ferraille | arrière des usines |
| charrettes, brouettes, diables de bois | 1 à 3 | 3 à 20 | #6A5238 | ville:calèche (dériver) ; M:charrette à mule | quais |
| bois flotté et pieux cassés | 1 à 8 | 10 à 60 | #6A5C4A | bayou:dead_tree_trunk | pied des appontements |
| copeaux, étraves, membrures | 0,1 à 8 | 50 à 300 | #B89464 | M:coque sur cale et madriers | chantier naval |

### Rochers

aucun : plaine alluviale ; enrochements de berge en blocs rapportés (montagne:mt_caillou_b, sur les seuls talus de quai)

### Eau

| Type | Couleur | Voit jusqu a (m) | Profondeur (m) | Mouvement | Rives |
|---|---|---|---|---|---|
| Mississippi le long des quais | brun #7A6A4E, traînées irisées et mousses | 0,1 | 8 à 30 | 1 à 1,5 m/s, remous entre les pieux, sillages de remorqueurs | quais sur pieux, pontons, hérons |
| fossés et bassin du chantier | #3E4232 trouble | 0,2 | 0,3 à 2 | immobile | planches, roseaux |

### Vent

- **direction** : sud-est ; la fumée est portée vers la ville et le nord-ouest
- **moyenne (m)s** : 1 à 4
- **rafales (m)s** : 8 à 14
- **selon l heure** : brise de fleuve le soir (haut lieu)
- **effets** : panaches des cheminées et locomotives couchés, poussière de charbon, linge gris des maisons voisines

### Météo

- **température (°C)** : aube : 24 à 27 ; après-midi : 32 à 36
- **temps (%)** : dégagé : 30 ; nuageux : 30 ; couvert : 15 ; pluie : 5 ; orage : 15 ; brume : 5
- **brume** : brume du fleuve mêlée de fumée à l'aube (visibilité 100 à 600 m)
- **pluie neige** : orages : ruissellement noir, vapeur sur les tôles
- **particules** : fumée, escarbilles près des locomotives, poussière de sucre et de charbon
- **lumière** : soir : lampes à ampoules nues, lanternes, vapeur et fumées dorées sur le fleuve

### Sons

| Son | Genre | Heures | Portée (m) | Cadence | Fichier |
|---|---|---|---|---|---|
| rumeur du port : treuils, chaînes, appels d'équipes | fond | 6-19 |  | boucle | M:fond de port 1926 |
| locomotive de manoeuvre : souffle, cloche, sifflet | localisé | 0-24 | 600 | manoeuvres toutes les 3 à 10 min | M:locomotive à vapeur |
| tampons et attelages de wagons | ponctuel | 0-24 | 400 | toutes les 1 à 4 min | M:chocs de wagons |
| raffinerie : turbines, vapeur, courroies | localisé | 0-24 | 300 | boucle | M:usine à vapeur |
| marteaux et scies du chantier naval | localisé | 7-18 | 350 | par salves | M:rivetage et charpente |
| grues à vapeur | localisé | 6-19 | 200 | cycle de 40 à 90 s | M:treuil à vapeur |
| sirène d'usine | ponctuel | 7, 12, 13, 17 | 2000 | quatre fois par jour | M:sirène d'usine |
| cornes de vapeurs et remorqueurs | ponctuel | 0-24 | 2000 | toutes les 3 à 10 min | synthese:corne_bateau |
| mouettes, pigeons | ponctuel | 6-19 | 100 | continu sur les quais | synthese:mouette, pigeons_roucoulement |
| mules, roues ferrées, camions anciens | ponctuel | 6-19 | 80 | fréquent | synthese:caleche_roues, mule_ebrouement ; M:camion 1920 |
| atténuation vers la ville | règle | 0-24 | 700 | le niveau des machines baisse avec la distance jusqu'à disparaître à 700 m ; grillons et grenouilles la nuit | réglage du moteur |

### Comportement des bêtes

| Espèce | Nom latin | Classe | Domestique | Effectif | Groupe | Heures | Saison | Habitat | Comportement | Reaction joueur | Sons | Chasse | Dangerosite | Modèle |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mouette | Leucophaeus atricilla | oiseau | non | 50 à 200 | bandes | 5-20 | été : présent | quais, poissons | planent, se disputent | distance (m) : 5 ; type : fuit ; action : envol court | rire strident | rien | nulle | animaux:mouette |
| pigeon | Columba livia | oiseau | non | 100 à 400 | bandes | 6-19 | été : présent | silos, gare, grain répandu | picorent | distance (m) : 2 ; type : fuit ; action : envol | roucoulements, claquements d'ailes | viande (pigeonneaux) | nulle | animaux:pigeon |
| rat | Rattus norvegicus | mammifère | non | quelques-uns en vue la nuit | seuls ou petits groupes | 19-5 | été : présent | entrepôts, quais | longent les murs | distance (m) : 6 ; type : fuit ; action : filent dans un trou | couinements, grattements | rien (prime de la campagne anti-peste) | faible | M:rat |
| chat errant | Felis catus | mammifère | oui | 20 à 50 | seuls | 0-24 | été : présent | magasins, wagons | guette les rats | distance (m) : 5 ; type : fuit ; action : s'esquive | miaulements, ronronnement | rien (animal de compagnie) | nulle | animaux:chat |
| bihoreau | Nycticorax nycticorax | oiseau | non | 3 à 10 | seuls | aube, soir, nuit | été : présent | pontons | immobile sur un pieu | distance (m) : 14 ; type : fuit ; action : s'envole en criant | couac sec dans la nuit | viande (gros-bec, braconné) | nulle | bayou:heron_guet |
| grand héron | Ardea herodias | oiseau | non | 2 à 5 | seul | 6-19 | été : présent | pontons | guette immobile, pique | distance (m) : 16 ; type : fuit ; action : s'envole au ras de l'eau | frahnk rauque | rien | nulle | bayou:heron_guet |
| mule de halage et de camionnage | Equus asinus x caballus | mammifère | oui | 20 à 40 | paires | 6-19 | été : présent | quais et rues | tirent, attendent sac au museau | distance (m) : 3 ; type : ignore ; action : s'ébroue | grelots, sabots, braiment | bête d'un habitant | faible | ville:mule |
| chien de gardien | Canis familiaris | mammifère | oui | 3 à 8 | - | 0-24 | été : présent | cours | dort, aboie | distance (m) : 10 ; type : approche ; action : vient à la barrière | aboiements | rien (animal de compagnie) | faible | animaux:labrador, shiba |
| chauve-souris | Tadarida brasiliensis | mammifère | non | nuées au soir | colonies | 19-5 | été : présent | toits des magasins, lampes | zigzags | type : ignore ; action : indifférentes | petits cris au gîte | rien | nulle | bayou:chauve_souris |
| rat noir | Rattus rattus | mammifère | non | nombreux | petits groupes | nuit | été : présent | silos et cales | court sur les fils et les poutres | distance (m) : 5 ; type : fuit ; action : grimpe aux poutres | couinements | rien | faible | M:rat |
| souris grise | Mus musculus | mammifère | non | nombreuses | famille | nuit | été : présent | magasins | trottine le long des plinthes | distance (m) : 2 ; type : fuit ; action : file sous les caisses | couinements | rien | nulle | M:petit rongeur |
| moineau domestique | Passer domesticus | oiseau | non | 100 à 400 | bandes | 6-19 | été : présent | grain répandu, gare | picorent le crottin, sautillent | distance (m) : 2 ; type : fuit ; action : volettent | pépiements | rien | nulle | M:moineau et tourterelle |
| hirondelles | Hirundo, Petrochelidon, Tachycineta | oiseau | non | 20 à 60 | vols de 10 à 100 | 6-19 | été : présent | sous les quais | rasent l'eau et l'herbe, nids de boue | distance (m) : 3 ; type : ignore ; action : passent à frôler | gazouillis | rien | nulle | bayou:hirondelle |
| martinet ramoneur | Chaetura pelagica | oiseau | non | 100 à 400 | centaines au soir | 6-20 | été : présent | cheminées d'usine froides | tourbillonnent puis plongent dans une cheminée | distance (m) : 0 ; type : ignore ; action : indifférents | crépitement aigu | rien | nulle | bayou:hirondelle |
| engoulevent d'Amérique | Chordeiles minor | oiseau | non | 5 à 20 | bandes au soir | 17-21 | été : présent | toits plats des magasins | chasse au-dessus des toits, barres blanches sous l'aile | distance (m) : 0 ; type : ignore ; action : indifférent | pîînt nasillard, vrombissement des plongeons | rien | nulle | bayou:hirondelle (grande) |
| urubu noir | Coragyps atratus | oiseau | non | 10 à 40 | bandes | 9-18 | été : présent | abattoirs, décharge | fouille les rebuts, sèche ses ailes | distance (m) : 12 ; type : fuit ; action : sautille puis vole | grognements, battements | rien | nulle | bayou:vautour (tête noire) |
| corneille d'Amérique | Corvus brachyrhynchos | oiseau | non | 10 à 30 | bandes de 5 à 50 | 6-19 | été : présent | friches | glane dans les champs, houspille les rapaces | distance (m) : 30 ; type : fuit ; action : envol bruyant | croâ répétés | rien (nuisible) | nulle | M:corbeau et corneille |
| pélican brun | Pelecanus occidentalis | oiseau | non | 3 à 10 | files de 5 à 30 | 6-19 | été : présent | fleuve | planent au ras des vagues, piqués | distance (m) : 15 ; type : fuit ; action : se lève lourdement | claquements de bec, plongeon | rien | nulle | bayou:pelican (brun) |
| carouge à épaulettes et quiscale | Agelaius phoeniceus, Quiscalus | oiseau | non | nuées | nuées | 6-19 | été : présent | friches | chantent sur les massettes, nuées au soir | distance (m) : 10 ; type : fuit ; action : nuée qui se lève et se repose | conk-la-rî, grincements | rien (ennemi du riz) | nulle | bayou:carouge |
| moqueur polyglotte | Mimus polyglottos | oiseau | non | quelques couples | couples | 0-24 au printemps | été : présent | friches | chante tout un répertoire, attaque les chats | distance (m) : 5 ; type : menace ; action : houspille près du nid | imitations en série | rien (protégé) | nulle | M:passereau |
| opossum | Didelphis virginiana | mammifère | non | 1 pour 2 ha | seul | nuit | été : présent | friches | trottine, grimpe, fait le mort | distance (m) : 5 ; type : fuit ; action : siffle, puis fait le mort si touché | sifflement | viande (plat du Sud), peau | nulle | bayou:opossum |
| raton laveur | Procyon lotor | mammifère | non | 1 pour 2 ha | seul ou mère et jeunes | soir et nuit | été : présent | quais la nuit | fouille l'eau et les déchets | distance (m) : 8 ; type : fuit ; action : grimpe ou file | chuintements, cris de dispute | viande, fourrure | faible | bayou:raton |
| crapauds | Anaxyrus | amphibien | non | communs | seuls, chœurs au printemps | soir et nuit | été : présent | sous les lampes | sous les lampes, gobent les insectes | distance (m) : 1 ; type : ignore ; action : se gonfle, urine si saisi | trille continu | rien | nulle | bayou:crapaud |
| couleuvres (rayée, verte, roi) | Thamnophis, Opheodrys, Lampropeltis | reptile | non | rare | seules | 8-18 | été : présent | friches | traversent les chemins | distance (m) : 3 ; type : fuit ; action : filent dans l'herbe | froissement | rien | nulle | bayou:couleuvre |
| rainettes | Hyla, Pseudacris | amphibien | non | chœurs | chœurs | soir et nuit | été : présent | fossés des friches | collées aux feuilles, chantent après la pluie | distance (m) : 2 ; type : ignore ; action : se taisent dans un rayon de 5 m | chœur strident | rien (appâts) | nulle | bayou:rainette |
| barbue et poisson-chat | Ictalurus, Ameiurus, Pylodictis | poisson | non | commune | seuls | nuit | été : présent | sous les appontements | au fond, parfois énorme dans le fleuve | distance (m) : 2 ; type : fuit ; action : se renvasent | clapot | pêche : chair | faible | bayou:poisson_chat |
| lépisosté alligator | Atractosteus spatula | poisson | non | commun | seul | 9-18 | été : présent | fleuve | flotte comme une bûche, vient gober l'air | distance (m) : 4 ; type : fuit ; action : coup de queue ; si provoque : blessé ou acculé : fait face et peut frapper | gobage | pêche : écailles, chair | moyenne | bayou:lepisoste |
| esturgeon | Acipenser | poisson | non | rare | seul | 0-24 | été : présent | fleuve | rare, saute hors de l'eau | distance (m) : 10 ; type : fuit ; action : disparaît | claque énorme à la retombée | pêche : chair, caviar | faible | M:esturgeon |
| chevrettes de rivière | Litopenaeus, Macrobrachium | autre | non | au filet | nuées | 0-24 | été : présent | sous les pontons | sautent devant l'étrave ; au filet | distance (m) : 2 ; type : fuit ; action : bondissent | grésillement | pêche : chair | nulle | bayou:ecrevisse (grise, petite) |
| écrevisses | Procambarus, Cambarus, Pacifastacus | autre | non | communes | colonies | soir et nuit | été : présent | fossés | cheminées de boue dans les fossés | distance (m) : 1 ; type : menace ; action : pinces levées puis recul | clapotis | pêche : chair (cuisses d'un repas louisianais) | nulle | bayou:ecrevisse |
| blattes américaines | Periplaneta americana | insecte | non | nombreuses | nombreuses | nuit | été : présent | entrepôts | sortent des égouts, parfois volent | distance (m) : 1 ; type : fuit ; action : filent sous les planches | froissement | rien | nulle | M:blatte |
| mouches | Musca, Lucilia | insecte | non | nuages | nuages | 6-20 | été : présent | quais à bananes | crottin, étals, poissons | distance (m) : 0 ; type : ignore ; action : s'envolent et reviennent | bourdonnement | rien | nulle | bayou:moustique (particules) |
| moustiques | Aedes, Anopheles, Culex | insecte | non | soir | nuages | soir et aube surtout | été : présent | eaux dormantes | tournent autour de la tête et des lampes | distance (m) : 0 ; type : attaque ; action : piquent ; la moustiquaire et la fumée les éloignent | zonzon aigu | rien | faible | bayou:moustique (particules) |
| araignées tisseuses | Trichonephila clavipes, Argiope, Araneus | autre | non | toiles | seules | 0-24 | été : présent | hangars | grosses araignées, dont celles venues dans les régimes de bananes | distance (m) : 0,5 ; type : fuit ; action : monte au bord de la toile | muettes | rien | faible | bayou:araignee |
| papillons de nuit | Saturniidae, Actias luna | insecte | non | aux lampes | autour des lampes | 20-5 | été : présent | quais | cognent les verres de lanterne | distance (m) : 0 ; type : ignore ; action : aucune | froissements | rien | nulle | bayou:lune |
| chevaux de trait | Equus caballus | mammifère | oui | 10 à 30 | seuls ou attelés | 6-21 | été : présent | camionnage | au pré, à la barre, au travail | distance (m) : 3 ; type : ignore ; action : tournent les oreilles, s'ébrouent | hennissements, sabots | bête d'un habitant (vol de cheval) | faible | models:cheval_ogarigged |
| chien bâtard jaune | Canis familiaris | mammifère | oui | 3 à 8 | libres | 0-24 | été : présent | friches | dort sous les galeries, suit les enfants | distance (m) : 4 ; type : approche ; action : aboie puis remue la queue | aboiements | rien (animal de compagnie) | faible | M:chien bâtard jaune |
| poules et coq | Gallus gallus | oiseau | oui | quelques cours | basse-cour | 6-19, rentrées la nuit | été : présent | maisons en bordure | grattent, picorent ; le coq chante à l'aube | distance (m) : 2 ; type : fuit ; action : trottent en caquetant | caquets, cocorico | bête d'un habitant (vol) | nulle | M:poule et coq |

### Chemins

- **chemin de terre** : matière : pavés de granit et mâchefer, ornières de charrettes ; couleur : #6E625C ; largeur (m) : 5 ; bords : rails, caniveaux d'eau noire
- **sentier** : matière : chemin de planches ou de cendres le long des voies ; couleur : #7A6C60 ; largeur (m) : 1,2 ; bords : herbes folles, traverses empilées
- **sente** : matière : raccourci entre les hangars ; couleur : #6A5E54 ; largeur (m) : 0,4 ; bords : adventices
- **ouvrages** : passages à niveau de planches, quais de bois et passerelles, bac du fleuve (M: bac à vapeur 1920)
- **reperes** : panneaux peints, lanternes d'aiguillage

### Habitants et passants

dockers, cheminots, ouvriers, charretiers et marchands de repas : une foule mélangée, habits de travail de 1926 (casquettes, bretelles, chapeaux), sans affiche ni règle de ségrégation, aucune arme ; 100 à 300 personnes de jour, quelques veilleurs à lanterne la nuit ; les tâches les plus dures et les moins payées (coton, charbon, soutes, terrassement) sont surtout tenues par des hommes noirs, journaliers pris à l'embauche du matin

### Bâti

| Objet | Taille (m) | Nombre | Details |
|---|---|---|---|
| magasin de brique à étages | 25 à 60 x 14 à 25, haut de 8 à 16 | 30 à 50 | arcs, volets de fer, monte-charge à potence, réclames peintes inventées |
| hangar de quai en bois et tôle | 40 à 90 x 16 à 24, haut de 7 | 12 à 15 | grandes portes coulissantes, plancher à hauteur de wagon |
| raffinerie de sucre | bloc de 60 x 30, haut de 30, plus annexes | 1 | 6 à 7 niveaux de fenêtres, 2 cheminées de brique de 35 à 45 m |
| château d'eau | cuve de 8 de diamètre à 22 de haut | 2 à 3 | cuve de bois cerclée sur pylône |
| cheminées d'usine | 25 à 45 | 5 à 8 | fumée portée vers la ville |
| gare de triage | 6 à 10 voies sur 700 à 900 m | 1 | locomotives à vapeur, wagons de bois couverts et plats, aiguilles à levier, lanternes, poste d'aiguillage |
| chantier naval | 2 cales de 40 m | 1 | coques en bois sur ber, grue, scierie |
| grue de quai | mât de 15 à 20 | 6 à 7 | treuil à vapeur, flèche, élingues |

## Haut lieu

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| H1 | Port and Switchyard | Z22 | 4029, -3492 | 60 | Six voies pleines de wagons de bois, lanternes d'aiguillage, locomotive de manœuvre, et derrière les hangars les mâts, grues et cheminées du port. Le fleuve et le rail s'échangent ici sucre, coton, café et bananes. | Manœuvres jour et nuit, chocs de tampons, serre-freins sur les toits des wagons, équipes de voie qui chantent en frappant ; au crépuscule, vapeur et fumées rouges. | précisé |

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | Hull Yard | AA23 | 4775, -3785 | 60 | Deux coques de bois sur cale, membrures à nu, scierie, pot à brai fumant. Le fleuve use les bateaux et il faut en refaire. | Maillets et scies de 7 h à 18 h, odeur de goudron et de sciure ; veilleur et chien la nuit. | précisé |
| L2 | Sugar Refinery | Z22 | 4005, -3370 | 60 | Un haut bloc de brique à sept rangs de fenêtres, deux cheminées, des sacs qui montent au treuil. Le sucre brut arrive par le fleuve et le rail ; aux chaudières et aux sacs, le travail le plus dur et le moins payé revient surtout à des hommes noirs et à des immigrants. | Turbines et vapeur jour et nuit, relève à 6 h, 14 h et 22 h, odeur de mélasse, pigeons sur les quais. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Banana Wharf | Y23 | 3760, -3655 | 30 | Un tapis à godets de toile sort les régimes verts de la cale vers des wagons glacés ; des régimes écartés s'entassent. La ville est un grand port de la banane, et des centaines de journaliers s'y louent à l'heure. | Arrivages à toute heure : chaînes, appels, contrôleur au carnet, porteurs en file ; rats et enfants après les fruits tombés. | précisé |
| 2 | Charcoal Mounds | AB21 | 5115, -2950 | 25 | Des dômes de terre qui fument, bûches en piles et hutte de planches. Une famille sans terre y cuit le charbon de bois des fourneaux de la ville, pour presque rien le sac. | Fumée bleue jour et nuit, homme noirci qui veille et dort le jour. | précisé |
| 3 | Coffee Shed | Y23 | 3575, -3745 | 25 | Portes de fer ouvertes sur des murailles de sacs de jute, monte-charge à potence, diable à deux roues. Des manutentionnaires, pour beaucoup noirs, portent sur l'épaule tout le café des tropiques. | De 7 h à 17 h : sacs de soixante kilos, odeur de café vert, chant qui donne la cadence ; chats le soir. | précisé |
| 4 | Corner Pump | Y21 | 3500, -2830 | 10 | Une pompe à bras de fonte sur une dalle, seau, auge et flaque où boivent les chiens. Ici la conduite s'arrête : les maisons les plus au nord n'ont ni eau à l'évier ni égout. | Files du matin et du soir, grincement du bras, conversations. | précisé |
| 5 | Dairyman's Stable | Y21 | 3650, -2760 | 25 | Une étable basse, bidons de fer alignés, charrette à clochette et tas de fumier. Des petites laiteries tiennent encore en lisière de ville. | Traite à 4 h et 16 h, tintement des bidons, mouches. | précisé |
| 6 | Daybreak Shape-Up | AA22 | 4880, -3100 | 20 | Devant une barrière de planches, un brasero, un tableau à la craie et des dizaines d'hommes en casquette qui attendent qu'un chef d'équipe les désigne. Sans carte ni contrat, on gagne sa journée ou l'on rentre les mains vides. | Foule de 5 h 30 à 6 h 30, noms criés, puis ceux qui restent s'assoient ou repartent ; désert l'après-midi. | précisé |
| 7 | Dip Net on Stilts | AB21 | 5319, -2958 | 15 | Cabane minuscule au bout d'une passerelle grêle, grand filet carré suspendu à un balancier au-dessus des flots. Pêche à la remontée, sans bateau. | À la marée montante, grincement du treuil et poissons frétillants ; un grand-père et une fillette ; la nuit, une lanterne au bout. | précisé |
| 8 | Frigate Bird Thicket | AB21 | 5434, -2785 | 20 | Palétuviers bas et arbres morts blancs au bord de l'eau, couverts de grands oiseaux noirs aux ailes en faux, sol taché. Dortoir des oiseaux du large. | Au soir, des dizaines de frégates tournoient très haut puis se posent ; les mâles gonflent une poche rouge ; le jour, quelques-unes. | précisé |
| 9 | Grain Elevator | AA22 | 4560, -3480 | 25 | Une haute tour de tôle et de bois avec sa goulotte vers le quai, poussière blonde partout. Le maïs descend le fleuve et repart en mer. | Grondement des courroies de 7 h à 19 h, nuées de pigeons et de moineaux. | précisé |
| 10 | Green Skiff Ramp | AB22 | 5319, -3406 | 16 | Rampe de planches, quatre barques à clins renversées, treuil à manivelle, pots de goudron. Mise à l'eau commune des gens du faubourg. | De 5 h à 7 h, départs à la rame, voix et lanternes ; l'après-midi, un vieux calfate en sifflant. | précisé |
| 11 | Hobo Fire | AA22 | 4640, -3360 | 20 | Trois hommes assis sur des caisses, une boîte de conserve sur le feu, linge sur un fil, à l'abri d'une pile de traverses. Ils attendent un train de marchandises ou une embauche. | Harmonica et conversations de 18 h à minuit ; de jour, cendres tièdes et un dormeur. | précisé |
| 12 | Red Brick Shore | AB23 | 5274, -3636 | 18 | Plage semée de milliers de briques roulées, morceaux de tuiles et de faïence, bouts de grille. Les décombres d'un incendie de la ville versés à la mer et rendus par le courant. | Des femmes glanent les briques entières le matin avec une brouette ; chevaliers à pattes jaunes. | précisé |
| 13 | Salt Kettles | AB21 | 5198, -2798 | 18 | Huit grandes cuves de fonte fendues sur des foyers de briques en ligne, canal de bois pour l'eau de mer, sable blanchi. On y bouillait la mer quand le sel manquait, au siècle dernier. | Personne ; lézards et pluie dans les cuves, des oiseaux viennent y boire. | précisé |
| 14 | Saturday Gumbo Pot | Z21 | 4100, -2800 | 15 | Dans une cour, un grand chaudron sur briques, table à tréteaux, crabes et gombos, chaises dépareillées. On reçoit la rue entière pour payer un loyer en retard. | Le samedi de 17 h à 1 h : accordéon, assiettes à quelques sous, rires ; dimanche, chiens sur les os. | précisé |
| 15 | Skimmer Spit | AB21 | 5492, -2638 | 25 | Flèche de sable nu semée d'oeufs tachetés dans de simples creux, perches et ficelle pour tenir les promeneurs au large. Colonie au ras de la mer. | De mai à août, des centaines d'oiseaux qui rasent l'eau bec ouvert au soir ; envol assourdissant si on franchit la ficelle. | précisé |
| 16 | Smudge-Pot Pasture | AA21 | 4755, -2860 | 20 | Un pré avec des seaux de braises et d'herbes mouillées qui fument entre les bêtes, barrière et tas de foin. On protège le bétail des nuées de moustiques. | Fumée au crépuscule, mules serrées dans le nuage, gamin qui attise. | précisé |
| 17 | Steam Dredge | AA23 | 4700, -3800 | 30 | Un chaland à bras et benne, monceaux de vase grise sur la berge. Le limon comble sans cesse les appontements. | Cliquetis de chaîne et plouf toutes les minutes de jour ; hérons sur la vase. | précisé |
| 18 | Stevedores' Pot | Y22 | 3890, -3485 | 15 | Une charrette-cuisine : marmite de haricots rouges, riz, pain, gobelets de fer à la chaînette, caisses pour s'asseoir. La cuisinière, une femme noire à son compte, fait crédit jusqu'au jour de paie. | Coup de feu de 11 h à 13 h, file d'hommes en casquette, odeur de saucisse. | précisé |
| 19 | Storm Flag Mast | AB21 | 5178, -2612 | 10 | Mât de signaux haubané avec pavillons de tempête et lanternes superposées, coffre au pied. Prévient les bateaux et les riverains avant l'ouragan. | Quand le ciel noircit, un homme hisse les pavillons qui claquent ; par beau temps, des enfants jouent au pied. | précisé |
| 20 | Switch Tower | Y23 | 3670, -3565 | 20 | Une guérite surélevée, de grands leviers de fer, lanternes rouges et vertes, poêle et cafetière. Elle commande l'entrée du triage. | Cloche et sifflet toutes les 3 à 10 min jour et nuit, l'aiguilleur à sa vitre. | précisé |
| 21 | The Iron Yard | AA21 | 4890, -2680 | 30 | Roues de fonte, chaudières crevées, rails tordus envahis de ronces, une cabane de ferrailleur. La ville pousse ses rebuts vers l'est. | Coups de masse le matin, chien qui aboie, rats au soir. | précisé |
| 22 | Tugboat Berth | Z23 | 4300, -3695 | 30 | Un petit vapeur noir et rouge à haute cheminée, défenses de cordage, linge du mécanicien. Il pousse les chalands de charbon venus du haut fleuve. | Coup de corne à 6 h, fumée, mousse dans le remous ; équipage qui joue aux cartes le soir. | précisé |
| 23 | Water Column | Z23 | 4480, -3555 | 20 | Un bec de fonte pivotant près d'une réserve à charbon, flaques et escarbilles. La locomotive de manœuvre y boit plusieurs fois par jour. | Souffle de vapeur, chauffeur sur le tender, jet d'eau ; la nuit, lueur du foyer. | précisé |

## Blocs

<details><summary>16 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux | Eaux |
|---|---|---|---|---|---|
| Y21 | jouable | 6 à 8 | 100 % | industrie 15 %, faubourgs 85 % |  |
| Z21 | jouable | 6 à 8 | 100 % | industrie 15 %, faubourgs 85 % |  |
| AA21 | jouable | 5 à 9 | 100 % | campagne 44 %, industrie 15 %, faubourgs 41 % |  |
| AB21 | jouable | -9 à 8 | 84 % | campagne 27 %, plage 72 % | mer 14 %, rivière 2 % |
| Y22 | jouable | 4 à 7 | 100 % | industrie 100 % |  |
| Z22 | jouable | 4 à 7 | 100 % | industrie 100 % |  |
| AA22 | jouable | 5 à 7 | 100 % | industrie 100 % |  |
| AB22 | jouable | -10 à 6 | 71 % | plage 80 %, industrie 20 % | mer 29 % |
| Y23 | jouable | -17 à 6 | 52 % | industrie 100 % | fleuve 48 % |
| Z23 | jouable | -17 à 5 | 41 % | industrie 100 % | fleuve 59 % |
| AA23 | jouable | -17 à 6 | 67 % | industrie 100 % | fleuve 33 % |
| AB23 | jouable | -18 à 6 | 51 % | plage 76 %, industrie 24 % | mer 41 %, fleuve 8 % |
| Y24 | jouable | -17 à 3 | 15 % | campagne 13 %, plage 87 % | fleuve 85 % |
| Z24 | jouable | -17 à 4 | 41 % | plage 99 % | fleuve 59 % |
| AA24 | jouable | -17 à 2 | 10 % | plage 100 % | fleuve 90 % |
| AB24 | jouable | -18 à -3 | 0 % |  | mer 1 %, fleuve 99 % |

</details>
