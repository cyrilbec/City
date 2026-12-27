# 6. Terres rouges

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Terres rouges](cartes/06_terres_rouges.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m.

## Fiche

| | |
|---|---|
| Rectangle | blocs A12 à L20, soit 6 x 4,5 km ; x de -8500 à -2500, y de -2500 à 2000 (mètres de la carte) |
| Surface | 27,0 km², dont 17,4 de terre |
| Altitude | de 0 à 529 m |
| Milieux naturels (sur terre) | sec 77 %, campagne 8 %, prairies 6 %, mouille 6 %, plage 2 % |
| Chemins | sentier 35,2 km, chemin de terre 14,7 km, route 4,9 km, rue de village 0,4 km |
| Habitat | 1 hameau, 16 fermes |
| Points d'intérêt | 87 |
| Contenu dans Unreal | relief et formes provisoires |
| Migration | à faire |
| Fiche | `monde/zones/06_terres_rouges/zone.json` |

## Voisines

| Zone | Limite commune | Fondu (m) | Ce qui change |
|---|---|---|---|
| [Forêt des géants](03_foret_des_geants.md) | 6,0 km | 700 | pins clairsemés, sauge, herbe jaune avant toute forêt humide |
| [Delta](11_delta.md) | 5,0 km |  |  |
| [Îles du large](18_iles_du_large.md) | 4,5 km |  |  |
| [Gorges](05_gorges.md) | 2,5 km | 700 | plateau à genévriers, mêmes bancs de roche |
| [Prairies fleuries](09_prairies_fleuries.md) | 2,0 km | 800 | herbe jaune et sauge puis herbe verte et fleurs ; la poussière retombe |
| [Route du fleuve](12_route_du_fleuve.md) | 1,0 km |  |  |

## Ambiance

- **Saison** : été
- **Plus beau moment** : le couchant : la roche s'embrase
- **Haut lieu** : La grande arche de pierre
- **Flore** : yuccas en fleurs, figuiers de Barbarie, sauge argentée
- **Faune** : mustangs, coyotes, lièvres, serpents à sonnette, vautours, crotale, urubu à tête rouge, troglodyte des canyons et des cactus, géocoucou, tarentule, scorpion, antilocapre, cerf mulet, lapin du désert, renard nain, blaireau d'Amérique, puma, rat-kangourou, aigle royal, faucon des prairies, grand corbeau, geai des pinèdes, colin écaillé et de Gambel, chevêche des terriers, engoulevent de Nuttall, tortue du désert, monstre de Gila, lézards des rochers, lézard cornu, serpent-ratier et taureau, crapaud à couteaux, fourmis moissonneuses, sauterelles, criquets et grillons, cigales, mouches, chauve-souris brune et rousse, bœufs de ranch, moutons, chevaux de selle et de trait, mules, âne marron des mines, chiens de berger et de ferme, poules et coq, chèvres
- **État de la fiche** : ébauche

### Sol

- **relief** : rides de sable de 2 à 5 cm, dalles, ravines de 1 à 4 m, bancs rocheux tous les 13 à 17 m de hauteur
- **mouillure** : sec ; après un orage, ravines en eau 20 à 40 min puis boue qui craquelle
- **transitions** : ceinture sèche de 700 m tout autour : le sable laisse place à l'herbe jaune et à la sauge, puis à la forêt ou à la prairie

*matières*

| Matière | Part (%) | Couleur | Texture | Où |
|---|---|---|---|---|
| sable rouge-orangé | 40 | #CE763E | M:sable rouge ridé (ou bayou:damp_sand reteinté, sec) | fonds et pieds de mesas |
| grès en dalles | 30 | #B8603A | montagne:rock_face_03 (teinte rouge) | mesas, buttes, arche |
| terre caillouteuse ocre | 20 | #B05C34 | montagne:rocky_trail_02 (teinte rouge) | replats |
| croûte à cryptogames | 5 | #8A5A44 | M:croûte noire grumeleuse | replats jamais piétinés |
| lit de sable clair craquelé | 5 | #E8C48C | M:argile craquelée | ravines sèches |

### Arbres

| Espèce | Nom latin | Hauteur (m) | Tronc (cm) | Par hectare | Couleurs | Modèle | Où | A verifier |
|---|---|---|---|---|---|---|---|---|
| genévrier de l'Utah | Juniperus osteosperma | 1,5 à 5 | 20 à 60 | 10 à 60 | #4E5E3C, #8E7A60 | carte:genevrier ; M:genévrier torse | ravines et pieds de falaise |  |
| genévrier mort sculpté | Juniperus | 1 à 4 |  | 2 à 10 | #A89A84 | M:genévrier mort | replats venteux |  |
| arbre de Josué | Yucca brevifolia | 2 à 7 |  | 0 à 8 | #7A8450, #9A8464 | M:arbre de Josué | quelques bouquets près de l'arche | propre au désert Mojave, hors de l'aire des genévriers de l'Utah : choix de paysage |

### Arbustes

| Espèce | Nom latin | Hauteur (m) | Par hectare | Couleurs | Modèle | Où | A verifier |
|---|---|---|---|---|---|---|---|
| yucca en fleurs | Yucca baccata, Y. glauca | 0,6 à 2 | 20 à 150 | #84924E, #FAF0D0 | carte:yucca ; M:yucca détaillé à hampe | sable et talus |  |
| figuier de Barbarie | Opuntia | 0,3 à 1,2 | 20 à 200 | #6A8E50, #CE3862 | carte:cactus ; M:raquettes à aiguillons et fruits | pentes chaudes |  |
| armoise et éphédra | Artemisia, Ephedra | 0,3 à 1,2 | 300 à 1500 | #909C7C, #8AA058 | carte:sauge ; M:éphédra | replats |  |
| buisson roulant sec | Salsola | 0,4 à 0,9 | 1 à 10 | #B89A68 | M:virevoltant (pousse et roule) | contre les obstacles ; roule au vent fort | introduit vers 1870, présent en 1926 |

### Herbes et fleurs

| Espèce | Nom latin | Hauteur (m) | Touffes (m)2 | Couvert (%) | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| herbe à grama sèche | Bouteloua | 0,15 à 0,4 | 1,5 | 10 | #C8A660 | montagne:mt_herbe_seche (réduite) | touffes isolées |
| fleurs de désert | Sphaeralcea, Castilleja | 0,15 à 0,5 | 0,1 | 1 | #E87424, #C8281E | montagne:mt_fleurs (teintes) | bords de ravines |

### Litière et bois mort

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| branches de genévrier blanchies | 0,3 à 2 | 20 à 100 | #AC9E88 | montagne:mt_branches (teinte pâle) | sous les genévriers et au fond des ravines |
| os blanchis, crâne de bovin | 0,2 à 0,8 | 0,1 à 0,5 | #E0D8C4 | M:os et crâne | rare, près du relais |
| cailloux et gravillons rouges | 0,02 à 0,15 | 20000 à 60000 | #9E4A2E | montagne:mt_caillou_a/b (teinte) | partout |

### Rochers

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| blocs de grès | 0,5 à 5 | 20 à 80 | #B4562E | montagne:mt_roc_*, mt_bloc (teinte rouge) | pieds de mesas |
| mesas et buttes à strates | 40 à 220 | 0,1 à 0,5 | #BC562E | terrain + falaises procédurales à strates | horizon |
| grande arche | 40 à 90 |  | #C86A3A | carte:arche ; M:arche détaillée | haut lieu |
| colonnes et chapeaux | 3 à 25 | 0,5 à 3 | #AA4A2A | M:cheminées de grès | rebords |

### Eau

| Type | Couleur | Voit jusqu a (m) | Profondeur (m) | Mouvement | Rives |
|---|---|---|---|---|---|
| mare de roche après orage | #8A4A34 trouble | 0,3 | 0,05 à 0,5 | immobile, reflets du ciel | boue craquelée, traces d'animaux |
| abreuvoir du relais | #3A4A40 | 0,5 | 0,3 à 0,6 | immobile ; éolienne qui le remplit | planches, boue piétinée |

### Vent

- **direction** : ouest, sec (air descendant de la crête côtière)
- **moyenne (m)s** : 3 à 7
- **rafales (m)s** : 10 à 20
- **selon l heure** : calme à l'aube, fort de 12 h à 19 h
- **effets** : traînées de sable, tourbillons de poussière de 5 à 40 m, virevoltants, herbe qui siffle

### Météo

- **température (°C)** : aube : 14 à 19 ; après-midi : 32 à 40
- **temps (%)** : dégagé : 75 ; nuageux : 15 ; vent de poussiere : 5 ; orage : 5
- **brume** : aucune ; voile de poussière (visibilité 300 m à 2 km dans un coup de vent)
- **pluie neige** : orages secs, virga ; averse violente rare
- **particules** : poussière ocre, ondulations de chaleur à midi
- **lumière** : couchant : la roche s'embrase ; nuit très étoilée

### Sons

| Son | Genre | Heures | Portée (m) | Cadence | Fichier |
|---|---|---|---|---|---|
| vent sec sur la roche | fond | 0-24 |  | boucle | synthese:vent |
| crotale (crécelle) | ponctuel | 8-20 | 15 | à moins de 4 m du serpent | M:crotale |
| hurlements de coyotes | ponctuel | 19-6 | 1000 | toutes les 3 à 10 min | M:coyotes |
| hennissements et galop | ponctuel | 6-20 | 200 | à l'approche des mustangs | M:cheval ; synthese:caleche_pas (sabots) |
| cigales et criquets | fond | 10-19 |  | boucle | synthese:fond_insectes_jour |
| éolienne et enseigne qui grincent | localisé | 0-24 | 60 | boucle au relais | M:éolienne de ranch |
| pas sur le sable et la roche | ponctuel | 0-24 | 10 | à chaque pas | synthese:pas_gravillon |

### Comportement des bêtes

| Espèce | Nom latin | Classe | Domestique | Effectif | Groupe | Heures | Saison | Habitat | Comportement | Reaction joueur | Sons | Chasse | Dangerosite | Modèle | A verifier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mustang | Equus caballus | mammifère | non | 1 à 3 hardes de 5 à 12 | harde menée par une jument, étalon à l'écart | 5-9 et 17-21 à découvert | été : présent | plaines et abreuvoir | broutent, se roulent dans la poussière, galopent | distance (m) : 60 ; type : fuit ; action : étalon qui fait front, puis galop de la harde sur 200 m ; si provoque : blessé ou acculé : fait face et peut frapper | hennissements, sabots | rien (capture et dressage) | moyenne | carte:mustangs ; models:cheval_ogarigged (squelette existant) |  |
| coyote | Canis latrans | mammifère | non | 0,5 à 1 par km2 | seul ou couple | aube, soir, nuit | été : présent | ravines | trotte, mulote | distance (m) : 35 ; type : fuit ; action : s'arrête, regarde, s'éclipse | jappements et hurlements | fourrure | faible | bayou:coyote |  |
| lièvre à queue noire | Lepus californicus | mammifère | non | 10 à 40 par km2 | seul | soir et matin, à l'ombre à midi | été : présent | armoises | assis, oreilles dressées | distance (m) : 10 ; type : fuit ; action : bonds en zigzag | cri si pris | viande | nulle | bayou:lapin (lièvre : grandes pattes et oreilles) |  |
| crotale | Crotalus oreganus | reptile | non | 1 à 3 par ha rocheux | seul | 8-11 et 17-22 | été : présent | sous les dalles | se chauffe, lové | distance (m) : 4 ; type : menace ; action : sonne et se retire ; si provoque : blessé, acculé ou serré de trop près : attaque | crécelle | peau, sonnette, prime | forte | M:serpent venimeux (dériver de bayou:serpent) |  |
| urubu à tête rouge | Cathartes aura | oiseau | non | 3 à 10 | en ronde | 10-18 | été : présent | ciel | cercles | type : fuit ; action : indifférents | souffle, grognements | rien | nulle | bayou:vautour |  |
| troglodyte des canyons et des cactus | Catherpes mexicanus, Campylorhynchus | oiseau | non | quelques couples | seul ou couple | 5-11 | été : présent | cactus et mesas | court sur la paroi | distance (m) : 8 ; type : fuit ; action : passe de l'autre côté du rocher | cascade descendante de notes | rien | nulle | M:passereau |  |
| géocoucou | Geococcyx californianus | oiseau | non | 0,5 par ha | seul | 7-19 | été : présent | pistes | court, queue levée | distance (m) : 12 ; type : fuit ; action : détale | claquements de bec, roucoulement | rien | nulle | M:géocoucou |  |
| tarentule | Aphonopelma | autre | non | rares | seules | nuit (mâles au soir en fin d'été) | été : présent | sous les pierres | traverse lentement la piste | distance (m) : 1 ; type : ignore ; action : lève les pattes | muette | rien | faible | bayou:araignee (velue) |  |
| scorpion | Centruroides | autre | non | rares | seuls | nuit | été : présent | sous les pierres et dans les bottes | sous les pierres et les bottes | distance (m) : 1 ; type : menace ; action : queue levée ; si provoque : blessé ou acculé : fait face et peut frapper | grattement | rien | moyenne | M:scorpion |  |
| antilocapre | Antilocapra americana | mammifère | non | 1 à 3 troupeaux | troupeaux de 5 à 30 | 6-20 | été : présent | plaines | broute à découvert, très bonne vue | distance (m) : 150 ; type : fuit ; action : course à pleine vitesse, derrière blanc hérissé | sifflement nasal | viande, peau | nulle | M:antilocapre | au plus bas vers 1920 après la chasse : rester rare |
| cerf mulet | Odocoileus hemionus | mammifère | non | 2 à 5 par km2 | 1 à 6 | aube et soir | été : présent | canyons secondaires | grandes oreilles, bonds à quatre pattes | distance (m) : 40 ; type : fuit ; action : s'arrête pour regarder puis rebondit | souffle | viande, peau, bois | faible | bayou:cerf (grandes oreilles) |  |
| lapin du désert | Sylvilagus audubonii | mammifère | non | 20 à 50 par km2 | seul | aube et soir | été : présent | armoises | à l'ombre d'un buisson | distance (m) : 10 ; type : fuit ; action : bonds vers le terrier | tapements | viande | nulle | bayou:lapin (pâle) |  |
| renard nain | Vulpes macrotis | mammifère | non | 0,3 par km2 | couple | nuit | été : présent | plaines | devant le terrier, grandes oreilles | distance (m) : 20 ; type : fuit ; action : rentre au terrier | petits jappements | fourrure | nulle | bayou:renard (petit, pâle) |  |
| blaireau d'Amérique | Taxidea taxus | mammifère | non | 0,3 par km2 | seul | soir et nuit, parfois le jour | été : présent | bourgs de rongeurs | creuse, jette la terre derrière lui | distance (m) : 12 ; type : menace ; action : souffle, recule au terrier ; si provoque : blessé ou acculé : fait face et peut frapper | grondement, sifflement | fourrure (blaireaux à barbe) | moyenne | M:blaireau |  |
| puma | Puma concolor | mammifère | non | 1 pour 100 km2 | seul | aube, soir, nuit | été : présent | mesas | guette d'une corniche, traces et proies cachées | distance (m) : 60 ; type : fuit ; action : observe puis se retire ; si provoque : blessé, acculé ou serré de trop près : attaque | feulement, cri la nuit | peau, prime | forte | M:puma |  |
| rat-kangourou | Dipodomys ordii | mammifère | non | 10 à 30 par ha | seul | nuit | été : présent | sable, la nuit | sautille sur les pattes arrière | distance (m) : 3 ; type : fuit ; action : bonds et terrier | tambourinement | rien | nulle | M:petit rongeur |  |
| aigle royal | Aquila chrysaetos | oiseau | non | 1 couple pour 50 km2 | seul ou couple | 9-17 | été : présent | mesas | plane en grands cercles, pique sur les lièvres | distance (m) : 0 ; type : ignore ; action : indifférent | cri aigu rare | plumes | faible | M:rapace planeur |  |
| faucon des prairies | Falco mexicanus | oiseau | non | 2 à 5 en vue | seul | 8-18 | été : présent | falaises | rase le sol à toute vitesse | distance (m) : 40 ; type : fuit ; action : monte le long de la falaise | cris aigus | plumes | nulle | bayou:buse (faucon, teintes) |  |
| grand corbeau | Corvus corax | oiseau | non | 3 à 8 | couples ou petits groupes | 7-18 | été : présent | relais | acrobaties dans le vent, fouille | distance (m) : 15 ; type : fuit ; action : s'envole en croassant | croassement grave | rien | nulle | M:corbeau et corneille |  |
| geai des pinèdes | Gymnorhinus cyanocephalus | oiseau | non | vols de 30 | vols de 20 à 80 | 7-18 | été : présent | genévriers | passe en bande bavarde | distance (m) : 20 ; type : fuit ; action : envol en vague | cris nasillards | rien | nulle | bayou:geai (teintes) |  |
| colin écaillé et de Gambel | Callipepla squamata, C. gambelii | oiseau | non | 1 compagnie par km2 | compagnie de 10 à 30 | 6-19 | été : présent | armoises | court plus qu'il ne vole | distance (m) : 10 ; type : fuit ; action : file entre les armoises | appels nasillards | viande | nulle | M:gallinacé sauvage |  |
| chevêche des terriers | Athene cunicularia | oiseau | non | petites colonies | petites colonies | 0-24 | été : présent | terre nue | debout à l'entrée d'un terrier, fait des courbettes | distance (m) : 12 ; type : fuit ; action : courbettes, puis rentre ou vole bas | cri roucoulé, claquements | rien | nulle | bayou:chouette (petite, haute sur pattes) |  |
| engoulevent de Nuttall | Phalaenoptilus nuttallii | oiseau | non | quelques-uns | seul | nuit | été : présent | pistes la nuit | immobile sur la piste | distance (m) : 4 ; type : fuit ; action : volette | poor-will doux | rien | nulle | M:engoulevent |  |
| tortue du désert | Gopherus agassizii | reptile | non | rare | seule | 7-11 et 16-19 | été : présent | sable | marche lentement, boit après l'orage | distance (m) : 3 ; type : ignore ; action : rentre dans sa carapace | raclement | viande | nulle | M:tortue terrestre | aire réelle limitée au désert Mojave et au sud-ouest |
| monstre de Gila | Heloderma suspectum | reptile | non | très rare | seul | 8-11 au printemps | été : présent | rocaille | marche lentement, perles orange et noires | distance (m) : 3 ; type : menace ; action : souffle gueule ouverte ; si provoque : blessé ou acculé : fait face et peut frapper | souffle | peau | moyenne | M:gros lézard | aire réelle : Arizona et sud de l'Utah |
| lézards des rochers | Crotaphytus, Sceloporus | reptile | non | 20 à 60 par ha au soleil | seuls | 9-18 | été : présent | rochers | font des pompes sur les blocs | distance (m) : 3 ; type : fuit ; action : filent dans une fente | grattement | rien | nulle | M:lézard (dériver de bayou:anole) |  |
| lézard cornu | Phrynosoma | reptile | non | 2 à 10 par ha | seul | 9-18 | été : présent | sable | aplati, couleur du sol | distance (m) : 2 ; type : ignore ; action : se fige, se gonfle | muet | rien | nulle | M:lézard (cornu) |  |
| serpent-ratier et taureau | Pantherophis, Pituophis | reptile | non | rare | seul | 7-20 | été : présent | ruines et mine | grimpe aux granges, souffle fort | distance (m) : 3 ; type : menace ; action : souffle, vibre de la queue | souffle | peau | faible | bayou:couleuvre (grosse) |  |
| crapaud à couteaux | Scaphiopus, Spea | amphibien | non | centaines après l'orage | explosion après l'orage | nuit après la pluie | été : présent | mares éphémères | sortent par centaines des mares éphémères | distance (m) : 2 ; type : ignore ; action : s'enfouit à reculons | bêlements en chœur | rien | nulle | bayou:crapaud |  |
| fourmis moissonneuses | Pogonomyrmex | insecte | non | nids en disque nu | colonnes | 6-19 | été : présent | terre tassée | longues files et fourmilières | distance (m) : 0 ; type : ignore ; action : mordent si on s'y tient | muettes | rien | faible | bayou:fourmi |  |
| sauterelles, criquets et grillons | Acrididae, Gryllidae | insecte | non | innombrables | innombrables | 0-24 | été : présent | herbe sèche | jaillissent devant les pas | distance (m) : 1 ; type : fuit ; action : sautent | stridulations | appât de pêche | nulle | bayou:criquet, sauterelle |  |
| cigales | Neotibicen, Magicicada | insecte | non | chœurs | chœurs | 10-19 | été : présent | genévriers | invisibles dans les arbres | distance (m) : 3 ; type : fuit ; action : se taisent puis s'envolent | crissement qui enfle | rien | nulle | bayou:cigale |  |
| mouches | Musca, Lucilia | insecte | non | nuages | nuages | 6-20 | été : présent | relais et corral | crottin, étals, poissons | distance (m) : 0 ; type : ignore ; action : s'envolent et reviennent | bourdonnement | rien | nulle | bayou:moustique (particules) |  |
| chauve-souris brune et rousse | Eptesicus fuscus, Lasiurus borealis | mammifère | non | quelques-unes | seules ou petits groupes | crépuscule et nuit | été : présent | abreuvoirs | chassent au-dessus de l'eau et des clairières | distance (m) : 0 ; type : ignore ; action : indifférentes | clics à peine audibles | rien | nulle | bayou:chauve_souris |  |
| bœufs de ranch | Bos taurus | mammifère | oui | 50 à 150 | troupeaux de 30 à 200 | 6-20 | été : présent | pâtures du relais | paissent loin du ranch, marqués au fer | distance (m) : 15 ; type : menace ; action : le taureau fait face | meuglements | bête d'un habitant (vol de bétail) | moyenne | M:vache (longues cornes) |  |
| moutons | Ovis aries | mammifère | oui | 1 troupeau de 100 à 300 | troupeau de 30 à 300 | 6-20 | été : présent | plateau | paissent serrés, chien et berger | distance (m) : 8 ; type : fuit ; action : le troupeau s'écarte | bêlements, sonnailles | bête d'un habitant | nulle | M:mouton |  |
| chevaux de selle et de trait | Equus caballus | mammifère | oui | 6 à 12 | seuls ou attelés | 6-21 | été : présent | corral du relais | au pré, à la barre, au travail | distance (m) : 3 ; type : ignore ; action : tournent les oreilles, s'ébrouent | hennissements, sabots | bête d'un habitant (vol de cheval) | faible | models:cheval_ogarigged |  |
| mules | Equus asinus x caballus | mammifère | oui | 4 à 10 | seules ou par paires | 6-23 | été : présent | diligence et mine | tirent charrettes et charrues, attendent tête basse | distance (m) : 3 ; type : ignore ; action : s'ébrouent, tournent la tête | grelots, sabots, braiment | bête d'un habitant | faible | ville:mule |  |
| âne marron des mines | Equus asinus | mammifère | oui | 5 à 12 | petits groupes | 6-20 | été : présent | autour de la mine abandonnée | errent autour des mines, braient | distance (m) : 10 ; type : approche ; action : s'approchent pour quémander | braiment | rien | faible | M:âne (dériver de la mule) |  |
| chiens de berger et de ferme | Canis familiaris | mammifère | oui | 2 à 4 | 1 à 4 | 0-24 | été : présent | troupeau et relais | rassemblent le troupeau, gardent la cour | distance (m) : 10 ; type : menace ; action : gardent leur troupeau, grondent | aboiements | rien (animal de compagnie) | faible | bayou:chien |  |
| poules et coq | Gallus gallus | oiseau | oui | 10 à 20 | basse-cour | 6-19, rentrées la nuit | été : présent | relais | grattent, picorent ; le coq chante à l'aube | distance (m) : 2 ; type : fuit ; action : trottent en caquetant | caquets, cocorico | bête d'un habitant (vol) | nulle | M:poule et coq |  |
| chèvres | Capra hircus | mammifère | oui | 10 à 30 | seules ou avec chevreau | 7-19 | été : présent | avec les moutons | broutent, grimpent sur les caisses | distance (m) : 3 ; type : approche ; action : bêlent, s'approchent | bêlements | bête d'un habitant | nulle | M:chèvre |  |

### Chemins

- **chemin de terre** : matière : sable rouge tassé, deux ornières ; couleur : #D69260 ; largeur (m) : 3 ; bords : herbe sèche au milieu, pierres roulées
- **sentier** : matière : piste de chevaux dans le sable et la dalle ; couleur : #D69260 ; largeur (m) : 0,8 ; bords : armoise, cactus raquettes
- **sente** : matière : trace d'animaux vers l'eau ; couleur : #C88A5C ; largeur (m) : 0,3 ; bords : aucun
- **ouvrages** : gué de sable dans les lits à sec (crue possible après orage), clôtures à barrière coulissante, rampes dans les rochers
- **reperes** : cairns plats, crâne de bovin sur un piquet, abreuvoirs de planches et éolienne aux points d'eau

## Villages et fermes

| N° | Nom | Rang | Bloc | X, y | Maisons | Type | Activité |
|---|---|---|---|---|---|---|---|
| V1 | Acequia Plaza | hameau | L13 | -2607, 1025 | 10 | village d'adobe autour de sa cour et de son canal | irrigation, chapelets de piments, briques au soleil |
| V2 | Dry Wind Ranch | ferme | G13 | -5342, 1225 | 1 |  |  |
| V3 | Fig Tree Farm | ferme | C20 | -7213, -2289 | 1 |  |  |
| V4 | Grayhorn Ranch | ferme | H15 | -4671, 493 | 1 |  |  |
| V5 | Green Gate Place | ferme | D19 | -6682, -1508 | 1 |  |  |
| V6 | Haystack Farm | ferme | L19 | -2981, -1684 | 1 |  |  |
| V7 | Jessamine Place | ferme | G20 | -5495, -2045 | 1 |  |  |
| V8 | Juniper Fold | ferme | I18 | -4145, -1188 | 1 |  |  |
| V9 | Pepper Patch Farm | ferme | H16 | -4896, -450 | 1 |  |  |
| V10 | Red Pebble Sheep Camp | ferme | K17 | -3221, -758 | 1 |  |  |
| V11 | Sluice Gate Farm | ferme | H20 | -4644, -2143 | 1 |  |  |
| V12 | Split Saddle Ranch | ferme | J15 | -3744, 332 | 1 |  |  |
| V13 | Tallgrass Farm | ferme | K19 | -3461, -1879 | 1 |  |  |
| V14 | Tank Sheep Camp | ferme | F15 | -5788, 380 | 1 |  |  |
| V15 | Teal Slough Place | ferme | J20 | -3975, -2182 | 1 |  |  |
| V16 | The Leaning Crib Place | ferme | L20 | -2767, -2139 | 1 |  |  |
| V17 | The Lupine Place | ferme | K20 | -3296, -2447 | 1 |  |  |

<details><summary>V1 Acequia Plaza</summary>

- **id** : z06_bourg_adobe
- **emprise** : 200
- **maisons** : 10
- **forme** : cour
- **type** : village d'adobe autour de sa cour et de son canal
- **style** : maisons de briques crues à toits plats en anneau fermé, poutres saillantes, four en dôme
- **matériaux** : briques crues, enduit de terre, poutres de genévrier
- **couleurs** : #C68A5C, #E2C39B, #3E7C8C
- **repère** : nom : le mur à cloches de la chapelle ; hauteur (m) : 9
- **activité** : irrigation, chapelets de piments, briques au soleil
- **publics** : four banal, canal d'irrigation, chapelle, puits
- **métiers** : jardiniers, bergers, briquetiers
- **champs** : maïs, verger, piments, luzerne irriguée
- **bêtes** : ânes, chèvres, poules
- **communauté** : familles hispanophones et autochtones
- **habitudes** : cuisine : galettes de maïs, piments grillés ; musique : guitare et violon ; fete : le curage du canal au printemps, suivi d'un repas commun ; marche : pas de marché : troc au four
- **odeurs** : piment grillé, terre mouillée, pain
- **sons** : eau des vannes, ânes, cloche fêlée
- **habitants** : Pauvres, ils se partagent l'eau du canal.
- **eau** : canal
- **poi** : z06_bourg_adobe

</details>

<details><summary>V2 Dry Wind Ranch</summary>

- **id** : f06_06
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de briques crues à toit plat, corral de branches, citerne
- **matériaux** : briques crues, genévrier
- **couleurs** : #C68A5C, #8A5A3C
- **publics** : puits
- **métiers** : éleveurs
- **champs** : piments, maïs, luzerne irriguée
- **bêtes** : moutons, chevaux, chèvres
- **habitants** : Famille noire logée par le ranch voisin : le père est vacher, la mère cuisinière.
- **statut** : ouvrier logé
- **eau** : puits

</details>

<details><summary>V3 Fig Tree Farm</summary>

- **id** : f00_11
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : puits
- **métiers** : fermiers
- **champs** : coton, pâturage, potager
- **bêtes** : porcs, vaches
- **habitants** : Famille blanche pauvre de métayers, endettée au magasin elle aussi.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V4 Grayhorn Ranch</summary>

- **id** : f06_03
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de briques crues à toit plat, corral de branches, citerne
- **matériaux** : briques crues, genévrier
- **couleurs** : #C68A5C, #8A5A3C
- **publics** : puits
- **métiers** : éleveurs
- **champs** : piments, pâturage, maïs
- **bêtes** : bœufs, chèvres
- **habitants** : Famille hispanophone, troupeau modeste et eau comptée.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V5 Green Gate Place</summary>

- **id** : f00_12
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : puits
- **métiers** : fermiers
- **champs** : pâturage, patates douces, potager
- **bêtes** : porcs, dindes
- **habitants** : Famille blanche pauvre de métayers, endettée au magasin elle aussi.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V6 Haystack Farm</summary>

- **id** : f09_12
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches à galerie, grange à fenil, éolienne
- **matériaux** : planches, tôle
- **couleurs** : #EDE6D2, #8E3B2C, #8C8C86
- **publics** : puits
- **métiers** : fermiers
- **champs** : potager, pâturage, foin
- **bêtes** : vaches, chevaux, poules
- **habitants** : Famille blanche pauvre de métayers.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V7 Jessamine Place</summary>

- **id** : f00_16
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : puits
- **métiers** : fermiers
- **champs** : patates douces, canne, potager
- **bêtes** : poules, mules
- **habitants** : Famille noire de fermiers qui loue la terre et possède sa mule.
- **statut** : fermier
- **eau** : puits

</details>

<details><summary>V8 Juniper Fold</summary>

- **id** : f06_07
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de briques crues à toit plat, corral de branches, citerne
- **matériaux** : briques crues, genévrier
- **couleurs** : #C68A5C, #8A5A3C
- **publics** : puits
- **métiers** : éleveurs
- **champs** : piments, pâturage, maïs
- **bêtes** : chèvres, moutons, bœufs
- **habitants** : Famille noire logée par le ranch voisin : le père est vacher, la mère cuisinière.
- **statut** : ouvrier logé
- **eau** : puits

</details>

<details><summary>V9 Pepper Patch Farm</summary>

- **id** : f06_05
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de briques crues à toit plat, corral de branches, citerne
- **matériaux** : briques crues, genévrier
- **couleurs** : #C68A5C, #8A5A3C
- **publics** : puits
- **métiers** : éleveurs
- **champs** : maïs, luzerne irriguée, piments
- **bêtes** : chevaux, poules
- **habitants** : Famille anglophone d'éleveurs, hypothèque à la banque.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V10 Red Pebble Sheep Camp</summary>

- **id** : f06_02
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de briques crues à toit plat, corral de branches, citerne
- **matériaux** : briques crues, genévrier
- **couleurs** : #C68A5C, #8A5A3C
- **publics** : puits
- **métiers** : éleveurs
- **champs** : luzerne irriguée, maïs, pâturage
- **bêtes** : chevaux, bœufs, chèvres
- **habitants** : Famille hispanophone, troupeau modeste et eau comptée.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V11 Sluice Gate Farm</summary>

- **id** : f06_08
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de briques crues à toit plat, corral de branches, citerne
- **matériaux** : briques crues, genévrier
- **couleurs** : #C68A5C, #8A5A3C
- **publics** : puits
- **métiers** : éleveurs
- **champs** : maïs, pâturage, piments
- **bêtes** : moutons, poules
- **habitants** : Berger venu des montagnes d'Europe, seul avec ses chiens.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V12 Split Saddle Ranch</summary>

- **id** : f06_01
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de briques crues à toit plat, corral de branches, citerne
- **matériaux** : briques crues, genévrier
- **couleurs** : #C68A5C, #8A5A3C
- **publics** : puits
- **métiers** : éleveurs
- **champs** : maïs, piments, luzerne irriguée
- **bêtes** : bœufs, moutons, chevaux
- **habitants** : Famille hispanophone, troupeau modeste et eau comptée.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V13 Tallgrass Farm</summary>

- **id** : f09_01
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches à galerie, grange à fenil, éolienne
- **matériaux** : planches, tôle
- **couleurs** : #EDE6D2, #8E3B2C, #8C8C86
- **publics** : abreuvoir sur l'eau
- **métiers** : fermiers
- **champs** : potager, pâturage, maïs
- **bêtes** : canards, chevaux
- **habitants** : Famille cadienne propriétaire.
- **statut** : propriétaire
- **eau** : eau courante voisine

</details>

<details><summary>V14 Tank Sheep Camp</summary>

- **id** : f06_04
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de briques crues à toit plat, corral de branches, citerne
- **matériaux** : briques crues, genévrier
- **couleurs** : #C68A5C, #8A5A3C
- **publics** : puits
- **métiers** : éleveurs
- **champs** : maïs, luzerne irriguée, piments
- **bêtes** : poules, moutons, bœufs
- **habitants** : Famille anglophone d'éleveurs, hypothèque à la banque.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V15 Teal Slough Place</summary>

- **id** : f09_10
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches à galerie, grange à fenil, éolienne
- **matériaux** : planches, tôle
- **couleurs** : #EDE6D2, #8E3B2C, #8C8C86
- **publics** : puits
- **métiers** : fermiers
- **champs** : potager, riz, foin
- **bêtes** : vaches, canards, chevaux
- **habitants** : Famille noire de fermiers, loyer en sacs de riz.
- **statut** : fermier
- **eau** : puits

</details>

<details><summary>V16 The Leaning Crib Place</summary>

- **id** : f09_07
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches à galerie, grange à fenil, éolienne
- **matériaux** : planches, tôle
- **couleurs** : #EDE6D2, #8E3B2C, #8C8C86
- **publics** : puits
- **métiers** : fermiers
- **champs** : riz, potager, foin
- **bêtes** : mules, poules
- **habitants** : Famille noire de métayers. Métayer : la moitié de la récolte au propriétaire, les semences et le reste à crédit au magasin.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V17 The Lupine Place</summary>

- **id** : f09_04
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches à galerie, grange à fenil, éolienne
- **matériaux** : planches, tôle
- **couleurs** : #EDE6D2, #8E3B2C, #8C8C86
- **publics** : puits
- **métiers** : fermiers
- **champs** : riz, potager, pâturage
- **bêtes** : canards, mules, poules
- **habitants** : Famille cadienne propriétaire.
- **statut** : propriétaire
- **eau** : puits

</details>

## Haut lieu

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| H1 | The Great Arch | G15 | -5410, 50 | 60 | Arche de grès rouge de 45 m de portée et 30 m de haut, piliers en bancs ocre et rouille, éboulis de blocs à ses pieds. Le vent et le gel ont évidé une lame de roche jusqu'à n'en laisser que la voûte. | La roche s'embrase au couchant ; martinets sous la voûte le jour, un corbeau sur la clé. Vent qui siffle l'après-midi ; personne, sauf parfois un peintre et sa mule. | précisé |

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | Acequia Plaza | L13 | -2607, 1025 | 200 | Cinq maisons de briques crues à toits plats et poutres saillantes autour d'une cour, four en dôme, canal d'irrigation, carrés de maïs et pêchers. La rivière des Géants permet d'arroser au pied des terres sèches. Repère : le mur à cloches de la chapelle. Activité : irrigation, chapelets de piments, briques au soleil. Style : maisons de briques crues à toits plats en anneau fermé, poutres saillantes, four en dôme. | Une dizaine d'habitants : vannes ouvertes à 6 h, pain au four vers 10 h, sieste, guitare le soir ; ânes, poules, chiens. Cuisine : galettes de maïs, piments grillés ; musique : guitare et violon ; fête : le curage du canal au printemps, suivi d'un repas commun ; marché : pas de marché : troc au four. | précisé |
| L2 | Air Mail Arrow | J15 | -3954, 473 | 45 | Flèche de béton jaune de 20 m à plat sur le sol, pylône d'acier de 15 m portant un feu tournant, cabanon du groupe électrogène au toit numéroté. Jalon des premières lignes de poste par avion, visible de très loin. | Le feu tourne toute la nuit ; un gardien vient à cheval le matin faire le plein ; au jour, parfois le bourdonnement d'un biplan. | précisé |
| L3 | Big Bone Dig | H13 | -4594, 1260 | 45 | Gradins creusés dans une argile violette et grise, vertèbres et un fémur de 1,8 m dégagés, moulages de plâtre et de toile, caisses, tente et chariot. Les musées de l'Est envoient des équipes dans ces couches. | Trois savants et deux ouvriers de 6 h à 11 h puis de 16 h à 19 h ; pinceaux, petits marteaux, sieste sous la bâche. | précisé |
| L4 | Dry Hole Derrick | I15 | -4332, 300 | 45 | Tour de forage en madriers de 22 m, balancier de bois actionné par une machine à vapeur, bassin de boue grise, baraque et fûts. On cherche du pétrole dans le pli de grès ; pour l'instant on n'a trouvé que de l'eau salée. | Battement sourd du balancier audible à 500 m, quatre foreurs en équipes, chaudière rougeoyante la nuit. | précisé |
| L5 | Old Stage Stand | K14 | -3300, 720 | 60 | Ancien relais de diligence en adobe et pierre rouge à galerie de poteaux, corral, abreuvoir et éolienne, devenu bureau de poste et dépôt : pompe à essence à globe de verre, bidons d'eau, banc. Seul point d'eau sûr sur la piste entre la rivière et la mine. | Une tenancière et un garçon d'écurie : arrosage à 6 h, camion du courrier vers 11 h, sieste de 13 à 16 h, lampe et phonographe le soir ; poules, mules, grincement de l'éolienne. | précisé |
| L6 | Picture-Show Street | L16 | -2988, -250 | 45 | Sept façades peintes de saloon, banque et magasin sans rien derrière, tenues par des étais, un rail de prise de vues et des réflecteurs crevés. Une équipe de tournage est venue pour le paysage et a tout laissé. | Vent dans les châssis, portes battantes ; une famille de coyotes sous les planches. | précisé |
| L7 | Played-Out Mine | F15 | -5550, 450 | 60 | Chevalement de bois gris de 12 m, entrée de galerie boisée, wagonnets rouillés sur voie étroite, trémie, baraques sans toit et déblais ocre et verts. Un filon de cuivre dans le banc de grès, abandonné après la chute des cours de 1920. | Personne. Tôle qui bat l'après-midi, chauves-souris sortant du puits au crépuscule, lézards sur les rails, coyote qui traverse à l'aube. | précisé |
| L8 | Sheafwater Pumping Plant | K20 | -3410, -2151 | 60 | Bâtiment de briques à haute cheminée sur la berge, grosse machine à vapeur, tuyau de fonte d'un mètre, canal entre deux levées filant vers les rizières. L'eau de la rivière monte ici pour arroser la prairie plate. | De mars à l'été, jour et nuit, battement sourd et panache de fumée ; un mécanicien à burette, des aigrettes dans le canal ; à midi, des enfants pêchent à la sortie des vannes. | précisé |
| L9 | Shearing Camp | I19 | -4479, -1959 | 45 | Roulotte de berger bâchée à poêle, parcs de branches et de fil de fer, abri de tonte à plancher, grands sacs de laine pendus à un portique. La lisière herbeuse permet d'y garder mille bêtes. | Six tondeurs de 6 h à 17 h, bêlements, cliquetis des forces, chiens ; le soir, feu, café et chant. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Agate Logs | H19 | -4722, -1626 | 15 | Tronçons de bois changé en agate, rouges, violets et blancs, alignés comme une grume sciée, sur une pente d'argile grise qui tranche avec le rouge. Des arbres enfouis puis dégagés par les ravines. | Éclats au soleil bas ; scorpion sous un éclat la nuit. | précisé |
| 2 | Answering Rim | J13 | -3526, 1030 | 15 | Amphithéâtre de grès concave de 40 m, coulures noires, sable lisse au fond. La forme renvoie la voix trois fois. | Écho des pas et des cris d'oiseaux ; effraie la nuit. | précisé |
| 3 | Billboard Rock | L14 | -2745, 562 | 15 | Gros bloc au bord de la piste peint en lettres blanches écaillées : « EAU - ESSENCE - AU RELAIS », avec une flèche. La seule réclame qui tienne au vent. | Passage d'une auto de loin en loin, poussière longue. | précisé |
| 4 | Blowing Hole | G13 | -5426, 1260 | 15 | Trou rond d'un mètre au pied d'une falaise, herbes couchées devant par le souffle, sable en éventail clair. La roche respire selon la chaleur du jour. | Mugissement grave matin et soir. | précisé |
| 5 | Bottle Garden | F13 | -5593, 1465 | 15 | Cabane de bidons aplatis et de pierres, allées bordées de milliers de culots de bouteilles verts et bleus, carillons de couverts. Un vieil ouvrier de la mine vit à l'écart. | Tintements au vent, chèvre ; l'homme arrose à 7 h et au soir. | précisé |
| 6 | Burrow Owl Town | K16 | -3090, -398 | 15 | Une douzaine de buttes à trous avec de petites chouettes debout sur leurs longues pattes, plumes et pelotes. Terriers repris à d'autres bêtes sur un sol meuble. | Dressées au soir et au matin, cris et courbettes à l'approche. | précisé |
| 7 | Buzzard Tree | I14 | -4358, 946 | 15 | Peuplier mort et blanc couvert de coulures, plumes noires dessous. Dortoir près d'un courant d'air chaud. | Ailes étendues à l'aube, envol vers 10 h, retour vers 18 h. | précisé |
| 8 | Cliff Granaries | I12 | -4473, 1791 | 15 | Quatre petites constructions de pierre et de terre à ouverture carrée, nichées dans une alcôve haute, poutres apparentes. Réserves des anciens habitants ; hors d'atteinte, respectées telles quelles. | Hirondelles ; le vent seul. | précisé |
| 9 | Colt Draw | L18 | -2719, -1396 | 30 | Creux d'herbe tendre abrité du vent, crins sur les buissons, crottins en tas régulier de l'étalon. Les juments y mettent bas à l'écart. | Au printemps, matin et soir, des poulains jouent, l'étalon lève la tête et hennit ; ils s'éloignent au trot si l'on descend. | précisé |
| 10 | Coreopsis Wagon | J20 | -3564, -2081 | 12 | Chariot sans roues arrière dont la caisse pleine de terre est envahie de coréopsis jaunes, joug cassé, cerceaux de bâche nus. Essieu rompu il y a des années, jamais revenu le chercher. | Abeilles et papillons le jour ; un renard dort dessous à midi. | précisé |
| 11 | Cottonwood Ford | K19 | -3282, -1870 | 18 | Pente empierrée descendant à la rivière sous trois grands peupliers, coton des graines flottant, ornières qui entrent dans l'eau, bois mort en tas. Un ancien gué, devenu trop profond depuis une crue : on n'y vient plus que faire boire. | Feuilles qui bruissent sans cesse ; chevaux qui boivent ; loriots au sommet le matin. | précisé |
| 12 | Cow Lick Troughs | L18 | -2802, -1050 | 15 | Auges de bois et blocs de sel creusés, sol blanc et piétiné en étoile de sentes. Le gardien les place loin de l'eau pour étaler le bétail. | Vaches à longues cornes à toute heure, mouches. | précisé |
| 13 | Coyote Den | I17 | -4038, -609 | 15 | Deux trous sous une corniche claire, sol battu, plumes et os de lapin épars ; la corniche blanche se repère de loin. Abri frais à flanc de ravine. | Jeunes qui jouent au soir, chœur de hurlements à la nuit. | précisé |
| 14 | Crabbers' Boil | G20 | -5414, -2170 | 14 | Marmite sur foyer de briques, table couverte de journaux et de carapaces rouges, bancs, tonneau d'eau douce. Le repas du samedi se cuit sur la grève. | Le samedi soir, une douzaine de personnes, piment et rires, fumée visible de loin ; sinon les mouettes nettoient. | précisé |
| 15 | Dry Wash Crossing | L15 | -2930, 217 | 15 | Passage de sable entre deux berges de 3 m, perche graduée des crues, branches et débris accrochés haut. La piste traverse là où les bords sont bas. | Sec presque toujours ; après un orage, eau boueuse grondante pendant une demi-heure. | précisé |
| 16 | Dugout House | L17 | -2514, -846 | 15 | Logis creusé dans la berge d'une ravine, façade de pierres, porte et fenêtre, toit de terre où pousse l'herbe, tuyau coudé. La première maison d'un colon sans bois. | Fumée le matin, une femme, des poules sur le toit. | précisé |
| 17 | Flag Pines | G12 | -5081, 1913 | 15 | Rang de pins tous couchés vers l'est, branches d'un seul côté, sur un replat exposé au vent d'ouest. Le vent les a peignés. | Sifflement continu, corbeaux qui jouent dans le vent. | précisé |
| 18 | Foot of the Cloud Wall | E16 | -6367, -186 | 15 | Ressaut où le désert bute contre la crête boisée, dalle plate, cercle de pierres ; au-dessus, les nuages de l'ouest débordent la crête et s'évaporent avant de toucher le sable. La crête arrête la pluie de la mer. | Nuages qui roulent le matin, rapaces en vol immobile, vent tiède. | précisé |
| 19 | Four Brick Beehives | F13 | -5842, 1074 | 15 | Quatre fours coniques de 7 m en briques et pierres, alignés, portes noires, évents, sol charbonneux où rien ne pousse. Ils faisaient le charbon de bois de l'ancienne fonderie de la mine. | Écho sous les voûtes ; effraie qui sort au soir. | précisé |
| 20 | Garden Headgate | L14 | -2892, 646 | 15 | Canal de terre dérivé de la rivière, vanne de planches à vis, petite prise de pierres, saules. Il porte l'eau aux jardins du bourg. | Un homme ouvre la vanne à 6 h ; carpes, libellules. | précisé |
| 21 | Geologist's Tent | H15 | -4505, 332 | 15 | Petite tente de toile, table pliante, échantillons étiquetés sur une bâche, marteau, mule à l'ombre. Il relève les couches pour une compagnie qui cherche du pétrole. | Un homme au chapeau de paille, absent de 8 h à 17 h ; lanterne et pipe le soir. | précisé |
| 22 | Gopher Turtle Mound | K17 | -3500, -775 | 15 | Butte de sable durci percée d'entrées en demi-lune, traces en échelle, une ou deux carapaces bombées en marche. Le sol se creuse bien et reste frais. | Sorties de 7 h à 10 h et en fin de journée ; pas lents, herbes broutées. | précisé |
| 23 | Gray Bone Woods | F19 | -5510, -1927 | 15 | Vingt genévriers morts debout, vrillés et argentés, sur une terre rouge nue. Une longue sécheresse les a tués ensemble. | Troglodyte des rochers ; craquements au soir. | précisé |
| 24 | Green Burn Scar | J19 | -3865, -1934 | 35 | Grande tache brûlée bordée d'un sillon coupe-feu, repousses vert cru, tiges noires, fleurs précoces. Un feu de l'automne arrêté par une charrue. | Oiseaux qui picorent le matin ; cerfs au soir ; papillons sur les premières fleurs. | précisé |
| 25 | Green Insulator Line | K14 | -3423, 607 | 15 | File de poteaux gris penchés portant des isolateurs de verre vert, fil bourdonnant, un poteau calé par un tas de pierres. Le fil relie le relais à la vallée. | Le fil chante au vent ; faucon crécerelle en sentinelle. | précisé |
| 26 | Green and Yellow Dump | F14 | -5554, 671 | 15 | Cône de déblais aux coulures vert-de-gris et soufre, wagonnet au sommet du talus, ruisselet sec blanchi. Les rebuts du filon de cuivre. | Rien n'y pousse ni n'y vit, hors un lézard ; la tôle du wagonnet tinte. | précisé |
| 27 | Honey Streak | F14 | -5753, 857 | 15 | Longue traînée brune sous une fissure haute, cire, vieille échelle de perches appuyée. Un essaim installé à l'abri du soleil. | Bourdonnement de 8 h à 19 h ; oiseaux guetteurs. | précisé |
| 28 | Hoop Wagon | J16 | -3506, -58 | 15 | Caisse de chariot à une roue brisée, trois arceaux nus, jantes de fer éparses, moyeu pris dans un buisson de sauge. Laissé par des colons sur l'ancienne piste. | Lièvre couché dessous à midi. | précisé |
| 29 | Horseshoe Post | L16 | -2745, -353 | 15 | Poteau à la croisée de deux pistes hérissé de vieux fers à cheval, planchettes clouées indiquant les lieux, banc de pierre. On y laisse un fer pour la route. | Cavaliers au pas le matin ; grillons. | précisé |
| 30 | Ladder Butte | H14 | -4511, 844 | 15 | Butte isolée de 25 m qu'on gravit par deux échelles de troncs, plate-forme à murets au sommet où flotte un reste de toile. Poste de guet des bergers pour compter les bêtes. | Urubus à hauteur d'œil, vue sur toutes les mesas. | précisé |
| 31 | Lamp Niche | J17 | -3506, -942 | 15 | Petite niche de pierres maçonnées sur un rocher, croix de bois peinte en bleu, lampe à huile, rubans et cailloux déposés. Des bergers l'ont élevée pour demander la pluie. | La lampe brûle certains soirs ; une vieille femme le dimanche. | précisé |
| 32 | Little Window | G15 | -5298, 319 | 15 | Trou ovale de 5 m dans une lame de grès, par lequel on voit le ciel et la mesa d'après. Une arche à ses débuts. | Rayon qui la traverse au couchant ; martinets. | précisé |
| 33 | Long-Legged Tank | K14 | -3346, 991 | 15 | Cuve de bois cerclée de 4 m sur quatre pieds hauts, bec de cuir, flaque verte dessous où pousse la seule herbe. On y remplit les tonnes à eau des troupeaux. | Goutte à goutte, abeilles et pigeons ; un attelage à l'aube. | précisé |
| 34 | Mustang Waterhole | H18 | -4562, -1166 | 15 | Mare brune de 20 m dans un fond d'argile, boue criblée de sabots, saules bas, crottins en tas. Point d'eau des hardes après l'orage. | Une harde de 5 à 12 de 5 h à 9 h et au soir ; hennissements, l'étalon en guet. | précisé |
| 35 | Name Rock | K15 | -3500, 255 | 15 | Paroi lisse gravée de dizaines de noms, initiales et dates depuis soixante ans, à hauteur d'homme à cheval. Ombre et halte sur la vieille piste. | Silence ; un voyageur ajoute parfois le sien au couteau de poche. | précisé |
| 36 | Nest Needle | I12 | -4114, 1830 | 15 | Aiguille rouge de 30 m détachée de la falaise, nid de branches au sommet, coulures blanches. Hors d'atteinte de tout. | Aigle de 9 h à 17 h, piqués sur les lièvres. | précisé |
| 37 | Old Twisted Cedar | E15 | -6194, 89 | 15 | Genévrier au tronc vrillé de 1,5 m, moitié bois mort clair, baies bleues, racines enserrant une dalle au bord du vide. Des siècles de sécheresse. | Geais des pignons, cigales aux heures chaudes. | précisé |
| 38 | Ore Slide | G14 | -5292, 665 | 15 | Couloir de planches ferrées descendant d'une entaille jusqu'à une trémie sur poteaux au bord de la piste. Il évitait de porter le minerai à dos. | Tôle qui claque ; lézards, personne. | précisé |
| 39 | Pale Salt Ring | K19 | -3289, -1703 | 14 | Aire nue et pâle autour d'auges à sel creusées dans des troncs, herbe rasée, ossature d'un râtelier. Le vacher y dépose le sel pour garder les bêtes dans le coin. | Toute la journée, des vaches lèchent et se poussent, des pique-boeufs et des étourneaux sur leur dos ; la nuit, des cerfs. | précisé |
| 40 | Peddler's Cart | E14 | -6143, 671 | 15 | Charrette bâchée arrêtée, casseroles, lampes et rouleaux de fil de fer pendus aux arceaux, éventaire sur tréteaux, mule dételée ; la bâche blanche se voit de loin. Il fait la tournée des cabanes isolées. | Le colporteur et sa mule, de passage l'après-midi ; tintement de ferblanterie. | précisé |
| 41 | Prairie Dog Town | L19 | -2873, -1556 | 35 | Des dizaines de monticules à trou central sur une herbe tondue ras, une chouette sur l'un d'eux. Toute une ville creusée dans la terre profonde. | De 8 h à 18 h, sentinelles debout qui jappent puis plongent toutes à la fois ; la chouette hoche la tête ; la nuit, silence. | précisé |
| 42 | Quarter-Section Stone | I17 | -4473, -583 | 15 | Pierre taillée à encoches et chiffres, piquet à chiffon rouge, tas de cailloux de témoin. Les arpenteurs découpent le désert en carrés pour les concessions. | Sauterelles ; personne. | précisé |
| 43 | Quit Claim Field | I19 | -4006, -1658 | 15 | Sillons effacés, verger de dix arbres secs, clôture à demi ensevelie, charrue renversée et pompe à main grippée. Deux étés sans pluie ont eu raison du fermier. | Sauterelles stridentes l'après-midi ; personne. | précisé |
| 44 | Red Pear Slope | F17 | -5996, -673 | 15 | Coteau couvert de raquettes à fruits pourpres, paniers et pinces de bois laissés à côté d'un sentier. On cueille à la fin de l'été. | Deux femmes le matin avec un âne ; abeilles, oiseaux moqueurs. | précisé |
| 45 | Rice Checkerboard | K20 | -3423, -2465 | 35 | Parcelles de riz vert tendre séparées par des diguettes sinueuses qui suivent la pente, vannettes de planches, reflets du ciel entre les plants. La prairie argileuse garde l'eau comme une assiette. | Au printemps de 6 h à 17 h, un arroseur à pelle sur l'épaule, pieds nus ; aigrettes, ibis, grenouilles ; le soir, miroirs roses. | précisé |
| 46 | Ripple Dune | J16 | -3622, -244 | 15 | Dune isolée de 8 m aux rides régulières et à la crête vive, pistes croisées d'insectes et de lézards ; sa couleur vive se voit des mesas. Le sable des grès piégé dans un creux du vent. | Sable qui fume sur la crête l'après-midi ; lièvre au soir. | précisé |
| 47 | Rock Tank | H13 | -4831, 1350 | 15 | Bassin naturel de grès de 4 m gardant l'eau de pluie à l'ombre d'une dalle, marches polies, bords blanchis ; des sentes d'animaux y convergent. La seule eau à une heure à la ronde. | Lièvres et coyotes à l'aube, nuée d'oiseaux au soir, abeilles à midi. | précisé |
| 48 | Round Marking Pen | L19 | -2700, -1748 | 22 | Enclos circulaire de madriers, couloir de contention, feu de braises avec fers à marquer, selles posées à cheval sur la lisse. Au printemps, les veaux de l'année sont triés et marqués. | De 7 h à 15 h, poussière, appels des vachers à cheval, veaux qui beuglent ; le soir, café sur les braises et un harmonica. | précisé |
| 49 | Round Stone Fold | H18 | -4966, -1230 | 15 | Enclos circulaire de pierre rouge à hauteur de poitrine, abri voûté accolé, épines en couronne. Les bêtes y passent la nuit à l'abri des coyotes. | Troupeau et chien au soir, clochettes à l'aube. | précisé |
| 50 | Sand-Stuck Roadster | I16 | -4070, -282 | 15 | Automobile à capote déchirée enfoncée jusqu'aux essieux dans le sable rouge, planches glissées sous les roues en vain ; le pare-brise lance des éclats. Quelqu'un a voulu couper hors piste. | Lézards à l'ombre du marchepied ; la capote claque. | précisé |
| 51 | Shell Ledge | G20 | -5106, -2010 | 15 | Banc de calcaire clair hérissé de coquilles de pierre par milliers, blocs cassés à la masse. Le fond d'une mer ancienne, au milieu des herbes sèches. | Alouettes, grillons ; un enfant ramasse parfois des coquilles. | précisé |
| 52 | Sidestep Slot | H14 | -4786, 966 | 15 | Fissure ondulée de 1 à 2 m de large et 15 m de haut, parois lisses orange et mauves, sable fin, tronc coincé au-dessus des têtes. Les orages l'ont sciée. | Fraîcheur et écho ; chauves-souris au soir. | précisé |
| 53 | Smoke-Black Overhang | F16 | -5625, -289 | 15 | Profond auvent au plafond noirci, banquette de pierres, bois sec en réserve, boîtes de conserve alignées ; la tache de suie se voit sur la falaise claire. Halte de générations de passants. | Braises certains matins ; un chat sauvage à la nuit. | précisé |
| 54 | Snake Ledge | J14 | -3590, 518 | 15 | Chaos de dalles plates empilées, fentes sombres, mues pâles accrochées. La pierre garde la chaleur et cache les serpents. | Crécelle si l'on approche à 4 m, de 8 h à 11 h et au soir. | précisé |
| 55 | Split Pine | J12 | -3974, 1567 | 15 | Grand pin sec fendu en deux du faîte aux racines, longue cicatrice noire, éclats projetés à dix mètres. Seul debout sur sa croupe, il a pris la foudre d'un orage sec. | Pic et faucon perchés ; l'odeur de résine revient après la pluie. | précisé |
| 56 | Stone Wagon Ruts | H16 | -4818, -148 | 15 | Deux sillons parallèles creusés dans une dalle sur 40 m, traces de cercles de fer rouillé, cales de pierre dans la montée. Des années de chariots au même endroit. | Personne ; géocoucou qui file dans le sillon. | précisé |
| 57 | Sun Brick Yard | L13 | -2802, 1394 | 15 | Centaines de briques de terre et de paille alignées à sécher, fosse à pétrir, moules de bois. La terre de la berge sert à bâtir sur place. | Deux hommes pieds nus le matin, un âne ; odeur de terre mouillée. | précisé |
| 58 | Sweep Well | J17 | -3775, -532 | 15 | Puits maçonné à margelle, long balancier de bois à contrepoids de pierre, seau de cuir, auge fendue. Creusé à la main là où la nappe est proche. | Un voyageur y boit parfois ; guêpes autour de l'auge. | précisé |
| 59 | The Candelabra | F16 | -5567, -103 | 15 | Arbre de Josué de 7 m seul au milieu d'un replat, huit bras tordus, jupe de feuilles sèches. Repère naturel près de l'arche. | Loriot au nid le matin, chouette la nuit. | précisé |
| 60 | The Teetering Table | G16 | -5465, -430 | 15 | Bloc plat de 8 m posé en équilibre sur un col étroit de roche claire. Le vent chargé de sable a rongé la base plus vite que le haut. | Corbeau sur le plateau ; sifflement au vent. | précisé |
| 61 | The Three Penitents | I14 | -4146, 671 | 15 | Trois colonnes de grès à bandes rouges et crème, de 10 à 18 m, penchées l'une vers l'autre comme des femmes en châle. Restes d'une mesa presque disparue. | Ombres qui tournent ; chouette des rochers à la nuit. | précisé |
| 62 | Three Cottonwoods Seep | K12 | -3058, 1702 | 15 | Trois grands peupliers d'un vert vif au fond d'une ravine sèche, mousse, filet d'eau dans le sable ; on les voit de la mesa. Un suintement au contact de deux couches. | Feuilles qui cliquettent, ombre, oiseaux toute la journée. | précisé |
| 63 | Three Stone Watchers | G12 | -5433, 1516 | 15 | Trois piles de pierres plates de 2 à 2,5 m dressées au bord d'une mesa, visibles à des kilomètres. Les bergers les montent pour retrouver les pâtures et tuer le temps. | Vent, un urubu posé ; parfois un chien et son troupeau en contrebas. | précisé |
| 64 | Three-Toe Slab | I17 | -4338, -679 | 15 | Dalle gris-rose inclinée portant une piste d'empreintes à trois doigts de 40 cm, rides d'ancienne vase. Une berge très ancienne changée en pierre. | Après l'orage les creux gardent l'eau et brillent ; personne. | précisé |
| 65 | Thunder Chute | K12 | -3449, 1631 | 15 | Gouttière polie en S dans la roche, vasque sombre au pied, traînées noires et boue sèche. Une cascade qui ne coule qu'après la pluie. | Grenouilles cachées dans la boue ; rugissement bref après l'orage. | précisé |
| 66 | Traveler's Olla | H15 | -4850, 338 | 15 | Grosse jarre de terre enveloppée de toile mouillée sous un toit de branches, gobelet au bout d'une chaîne, ardoise à la craie. La coutume du désert : on remplit avant de repartir. | Un gamin monté sur un âne l'approvisionne à 7 h ; guêpes. | précisé |
| 67 | Tumbleweed Fence | J18 | -3577, -1300 | 15 | Barbelé de 100 m entièrement comblé de virevoltants entassés jusqu'à hauteur d'homme, un mur doré au couchant. Le vent d'ouest les rabat là. | Froissements secs ; cailles qui s'y cachent. | précisé |
| 68 | Twister Cellar | K19 | -3071, -1921 | 10 | Porte de planches inclinée dans un talus d'herbe, tuyau d'aération, lanterne pendue, marches de terre ; la ferme à côté n'a plus de toit. Refuge creusé après un coup de vent. | Personne ; porte qui bat par mauvais temps, crapauds sur les marches fraîches. | précisé |
| 69 | Under-Rock Cabin | F15 | -5849, 210 | 15 | Cabane d'une pièce bâtie sous un surplomb rouge, qui lui sert de toit, porte à lanière, caisse à farine suspendue, calendrier au mur. Gîte de ligne pour les gardiens de troupeaux. | Occupée une nuit sur trois ; lampe, cheval à l'attache, rats des bois. | précisé |
| 70 | Walled Peach Yard | L14 | -2777, 740 | 15 | Quinze pêchers lourds derrière un mur de terre coiffé de branches épineuses, claies de fruits qui sèchent au soleil. Arrosé par le canal. | Cueillette le matin, guêpes, un chien attaché à l'ombre. | précisé |
| 71 | West Shore Anchor | G20 | -5209, -2375 | 10 | Ancre de 3 m à jas de bois couchée sur la grève, chaîne aux maillons gros comme le poing, concrétions. Perdue par un grand voilier, remontée par la tempête. | Crabes dans l'ombre du métal ; le soir, coucher de soleil sur la mer et un promeneur. | précisé |
| 72 | White Pan | H16 | -4722, -474 | 15 | Cuvette de 60 m couverte de polygones de sel et d'argile craquelée, piquets à demi rongés. L'eau d'orage s'y évapore sans écoulement. | Mirage à midi ; géocoucou qui la traverse. | précisé |
| 73 | White Rock Landing Strip | E15 | -6361, 345 | 15 | Longue bande de terre aplanie de 150 m bordée de pierres peintes à la chaux, grand cercle au centre, manche à air rayée sur un mât. Terrain de secours des aviateurs de la poste. | Manche à air qui claque ; lièvres sur la piste, un biplan une fois de loin en loin. | précisé |
| 74 | Wing Corral | G14 | -5202, 953 | 15 | Enclos rond de troncs de genévrier entrelacés de 2,5 m, deux longues ailes de branches en entonnoir, barrière à glissière ; la ligne grise barre le fond rouge. On y pousse les chevaux libres pour les débourrer. | Vide la plupart du temps ; au printemps, cavaliers, poussière et cris. | précisé |
| 75 | Yellow Draw Windmill | I13 | -4006, 1350 | 15 | Éolienne à roue d'acier sur pylône de bois, réservoir rond de planches cerclées, abreuvoir et boue piétinée. Elle pompe la nappe pour le bétail qui pâture loin de la rivière. | La roue grince dès midi ; vaches à 7 h et 18 h, tourterelles. | précisé |
| 76 | Yellow Rock Diggings | I13 | -4434, 1209 | 15 | Petite fouille dans un banc de grès taché de jaune canari, sacs crevés, pioche, baraque de tôle. On en tirait le radium des cadrans lumineux, jusqu'à ce qu'un minerai étranger moins cher ferme le marché vers 1923. | Personne ; la porte de tôle bat, un lézard sur les sacs. | précisé |
| 77 | Yucca Candle Grove | E16 | -6175, -417 | 15 | Une trentaine de yuccas à hampes blanches de 2 m serrés sur une pente, lisibles de loin comme des cierges. Un sol profond et bien drainé. | Papillons de nuit au crépuscule, colibris le matin. | précisé |

## Blocs

<details><summary>86 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux | Eaux |
|---|---|---|---|---|---|
| B12 | jouable | -14 à 92 | 29 % | mouille 100 % | mer 67 % |
| D12 | décor | -17 à 103 | 5 % | mouille 100 % | mer 90 % |
| E12 | décor | -15 à 371 | 1 % | campagne 22 %, mouille 78 % | mer 77 % |
| F12 | jouable | -11 à 376 | 14 % | campagne 20 %, geants 11 %, sec 64 % | mer 39 % |
| G12 | jouable | 71 à 308 | 78 % | sec 97 % |  |
| H12 | jouable | 82 à 252 | 84 % | sec 100 % |  |
| I12 | jouable | 131 à 284 | 90 % | sec 100 % |  |
| J12 | jouable | 105 à 285 | 70 % | sec 100 % |  |
| K12 | jouable | 159 à 275 | 84 % | sec 100 % | rivière 1 % |
| L12 | jouable | 137 à 250 | 87 % | campagne 31 %, sec 69 % | rivière 9 % |
| D13 | jouable | -13 à 463 | 23 % | mouille 99 % | mer 25 % |
| E13 | jouable | 92 à 479 | 27 % | campagne 42 %, sec 32 %, mouille 26 % |  |
| F13 | jouable | 43 à 400 | 75 % | sec 100 % |  |
| G13 | jouable | 28 à 179 | 94 % | sec 100 % |  |
| H13 | jouable | 51 à 214 | 84 % | sec 100 % |  |
| I13 | jouable | 35 à 202 | 85 % | sec 100 % |  |
| J13 | jouable | 52 à 220 | 81 % | sec 100 % |  |
| K13 | jouable | 67 à 252 | 82 % | sec 100 % |  |
| L13 | jouable | 105 à 199 | 89 % | sec 100 % | rivière 10 % |
| B14 | jouable | -26 à 30 | 9 % | mouille 100 % | mer 91 % |
| D14 | jouable | -16 à 497 | 6 % | campagne 51 %, mouille 46 % | mer 37 % |
| E14 | jouable | 64 à 450 | 54 % | campagne 11 %, sec 89 % |  |
| F14 | jouable | 28 à 245 | 83 % | sec 100 % |  |
| G14 | jouable | 29 à 260 | 83 % | sec 100 % |  |
| H14 | jouable | 31 à 261 | 75 % | sec 100 % |  |
| I14 | jouable | 26 à 218 | 94 % | sec 100 % |  |
| J14 | jouable | 35 à 225 | 85 % | sec 100 % |  |
| K14 | jouable | 34 à 139 | 95 % | sec 100 % |  |
| L14 | jouable | 71 à 168 | 85 % | sec 100 % | rivière 11 % |
| C15 | jouable | -16 à 281 | 19 % | mouille 100 % | mer 50 % |
| D15 | jouable | 131 à 530 | 18 % | campagne 44 %, sec 14 %, mouille 42 % |  |
| E15 | jouable | 36 à 329 | 77 % | sec 100 % |  |
| F15 | jouable | 28 à 223 | 89 % | sec 100 % |  |
| G15 | jouable | 29 à 261 | 81 % | sec 100 % |  |
| H15 | jouable | 29 à 262 | 83 % | sec 100 % |  |
| I15 | jouable | 27 à 188 | 81 % | sec 100 % |  |
| J15 | jouable | 29 à 187 | 90 % | sec 100 % |  |
| K15 | jouable | 26 à 174 | 93 % | sec 100 % |  |
| L15 | jouable | 58 à 128 | 86 % | sec 100 % | rivière 12 % |
| C16 | jouable | -23 à 186 | 20 % | mouille 100 % | mer 68 % |
| D16 | jouable | 19 à 465 | 28 % | campagne 41 %, mouille 57 % |  |
| E16 | jouable | 38 à 338 | 68 % | campagne 6 %, sec 94 % |  |
| F16 | jouable | 27 à 254 | 85 % | sec 100 % |  |
| G16 | jouable | 25 à 208 | 76 % | sec 100 % |  |
| H16 | jouable | 29 à 74 | 97 % | sec 100 % |  |
| I16 | jouable | 30 à 149 | 95 % | sec 100 % |  |
| J16 | jouable | 25 à 186 | 91 % | sec 100 % |  |
| K16 | jouable | 25 à 170 | 91 % | sec 100 % |  |
| L16 | jouable | 41 à 125 | 83 % | sec 100 % | rivière 14 % |
| D17 | jouable | -22 à 336 | 11 % | campagne 24 %, mouille 76 % | mer 55 % |
| E17 | jouable | -8 à 259 | 64 % | campagne 27 %, sec 73 % | mer 7 % |
| F17 | jouable | -5 à 238 | 78 % | sec 100 % | mer 6 % |
| G17 | jouable | -13 à 211 | 45 % | sec 100 % | mer 41 % |
| H17 | jouable | -5 à 145 | 86 % | sec 100 % | mer 3 % |
| I17 | jouable | 33 à 181 | 91 % | sec 100 % |  |
| J17 | jouable | 31 à 185 | 92 % | sec 100 % |  |
| K17 | jouable | 26 à 68 | 97 % | sec 100 % |  |
| L17 | jouable | 26 à 64 | 85 % | sec 100 % | rivière 15 % |
| B18 | jouable | -27 à 10 | 13 % | mouille 100 % | mer 87 % |
| C18 | jouable | -26 à 20 | 6 % | plage 56 %, mouille 44 % | mer 93 % |
| D18 | jouable | -23 à 20 | 13 % | campagne 27 %, plage 73 % | mer 87 % |
| G18 | jouable | -15 à 44 | 51 % | sec 100 % | mer 48 % |
| H18 | jouable | 27 à 115 | 98 % | sec 100 % |  |
| I18 | jouable | 27 à 156 | 96 % | sec 100 % |  |
| J18 | jouable | 34 à 146 | 99 % | sec 100 % |  |
| K18 | jouable | 18 à 69 | 85 % | sec 100 % | rivière 15 % |
| L18 | jouable | 25 à 48 | 98 % | prairies 16 %, sec 84 % | rivière 2 % |
| C19 | jouable | -20 à 18 | 12 % | campagne 8 %, plage 92 % | mer 88 % |
| D19 | jouable | -15 à 31 | 52 % | campagne 55 %, plage 45 % | mer 48 % |
| E19 | jouable | -21 à 17 | 10 % | campagne 8 %, plage 92 % | mer 90 % |
| F19 | jouable | -22 à 20 | 29 % | campagne 6 %, plage 28 %, sec 66 % | mer 71 % |
| G19 | jouable | -3 à 39 | 100 % | sec 97 % |  |
| H19 | jouable | 15 à 37 | 100 % | sec 100 % |  |
| I19 | jouable | 17 à 34 | 100 % | campagne 15 %, sec 85 % |  |
| J19 | jouable | 17 à 42 | 100 % | prairies 33 %, sec 63 % |  |
| K19 | jouable | 11 à 45 | 82 % | prairies 59 %, sec 41 % | rivière 18 % |
| L19 | jouable | 26 à 42 | 100 % | prairies 91 %, sec 9 % |  |
| C20 | jouable | -12 à 5 | 62 % | campagne 19 %, plage 81 % | mer 38 % |
| E20 | jouable | -17 à 14 | 14 % | plage 100 % | mer 86 % |
| F20 | jouable | -25 à 4 | 10 % | campagne 5 %, plage 95 % | mer 90 % |
| G20 | jouable | -15 à 15 | 73 % | campagne 52 %, plage 42 %, sec 5 % | mer 27 % |
| H20 | jouable | 5 à 19 | 100 % | campagne 83 %, sec 17 % |  |
| I20 | jouable | 16 à 18 | 100 % | campagne 99 % |  |
| J20 | jouable | 5 à 18 | 86 % | campagne 31 %, prairies 69 % | rivière 14 % |
| K20 | jouable | 10 à 26 | 95 % | prairies 99 % | rivière 5 % |
| L20 | jouable | 17 à 38 | 100 % | prairies 100 % |  |

</details>
