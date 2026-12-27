# 11. Delta

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Delta](cartes/11_delta.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m.

## Fiche

| | |
|---|---|
| Rectangle | blocs A21 à J28, soit 5 x 4 km ; x de -8500 à -3500, y de -6500 à -2500 (mètres de la carte) |
| Surface | 20,0 km², dont 5,1 de terre |
| Altitude | de 0 à 18 m |
| Milieux naturels (sur terre) | delta 74 %, campagne 20 %, plage 6 % |
| Chemins | sentier 12,2 km, chemin de terre 1,2 km |
| Habitat | 2 hameaux, 3 fermes |
| Points d'intérêt | 30 |
| Contenu dans Unreal | relief et formes provisoires |
| Migration | à faire |
| Fiche | `monde/zones/11_delta/zone.json` |

## Voisines

| Zone | Limite commune | Fondu (m) | Ce qui change |
|---|---|---|---|
| [Îles du large](18_iles_du_large.md) | 9,0 km |  |  |
| [Terres rouges](06_terres_rouges.md) | 5,0 km |  |  |
| [Route du fleuve](12_route_du_fleuve.md) | 2,0 km | 700 | roseaux, levée, premiers champs de canne ; même air humide |
| [Rive sud](19_rive_sud.md) | 2,0 km |  |  |

Transitions prévues avec des zones qui ne touchent pas ce rectangle : Prairies fleuries (700 m), roseaux dorés qui deviennent herbages.

## Ambiance

- **Saison** : été
- **Plus beau moment** : le soir : grands vols au-dessus des lagunes
- **Haut lieu** : L'île aux oiseaux, couverte de nids
- **Flore** : roseaux dorés, jacinthes d'eau, palmettos
- **Faune** : pélicans, ibis, dauphins dans les passes, crabes bleus, spatule rosée, grand dauphin, alligator, mulet, rat musqué, loutre de rivière, vison, raton laveur, porc marron (razorback), cerf de Virginie, grande aigrette et aigrette neigeuse, héron tricolore et aigrette bleue, bihoreau, grand héron, grue blanche (grue d'Amérique), râle et talève, foulque et gallinule, canard brun du golfe, sternes, mouette atricille, bec-en-ciseaux, frégate, balbuzard, carouge à épaulettes et quiscale, tortue à dos diamanté, couleuvres d'eau, lépisosté alligator, tambour rouge et truite de mer, barbue de mer et de rivière, crevettes, huîtres et moules, crabe violoniste, écrevisses, moustiques, mouches à chevreuil, libellules et demoiselles, araignées tisseuses, chiens, chats, poules et coq, vaches et veaux
- **État de la fiche** : ébauche

### Sol

- **relief** : moins de 1 m de relief ; chenaux de 2 à 60 m
- **mouillure** : tout est humide ; la marée (30 à 50 cm) noie les bords
- **transitions** : vers les prairies : les roseaux deviennent herbages ; vers la route du fleuve : levée puis premiers champs de canne

*matières*

| Matière | Part (%) | Couleur | Texture | Où |
|---|---|---|---|---|
| vase grise et limon | 40 | #7A6E56 | bayou:brown_mud_03 (gris) | bancs découverts à marée basse |
| marais à herbes dorées | 35 | #C4AC52 | M:tapis de spartine | platières |
| sable et débris de coquilles | 15 | #D8CCA4 | bayou:damp_sand ; M:coquilles | bords du golfe |
| levées de terre boisées | 10 | #6A7A40 | bayou:forest_leaves_03 | rives des bras |

### Arbres

| Espèce | Nom latin | Hauteur (m) | Tronc (cm) | Par hectare | Couleurs | Modèle | Où | A verifier |
|---|---|---|---|---|---|---|---|---|
| saule noir des levées | Salix nigra | 4 à 12 | 15 à 50 | 20 à 150 | #8EA24A | carte:saule ; M:saule noir | atterrissements neufs |  |
| palétuvier noir | Avicennia germinans | 1 à 4 |  | 0 à 400 | #6A8060 | M:palétuvier bas et pneumatophores | bords salés du sud | rare et gélif en Louisiane |
| chênes morts sur les cheniers | Quercus virginiana | 4 à 12 |  | 2 à 15 | #A89A86, #4A6A32 | bayou:chene9 (dépouillé) ; M:chêne torturé par le sel | rares buttes de coquilles |  |

### Arbustes

| Espèce | Nom latin | Hauteur (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|
| palmier nain | Sabal minor | 0,6 à 1,8 | 50 à 500 | #6A8A40 | bayou:palmetto0-2 | levées |
| baccharis | Baccharis halimifolia | 1 à 3 | 50 à 300 | #8A9A64 | M:baccharis | lisières salées |

### Herbes et fleurs

| Espèce | Nom latin | Hauteur (m) | Touffes (m)2 | Couvert (%) | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| roseau commun | Phragmites australis | 2 à 4 | 8 | 60 | #CEB254, #A89A6A | carte:roseau ; bayou:roseaux0-2 (dorés, 1,4 fois plus hauts) | bords des bras |
| spartine | Spartina alterniflora | 0,4 à 1,2 | 20 | 85 | #B6A850, #708040 | M:spartine | platières salées |
| jacinthe d'eau et sagittaire | Eichhornia, Sagittaria | 0,2 à 0,6 | 4 | 50 | #5A8A38, #B0A0E0 | bayou:jacinthes0-4 ; M:sagittaire | bras d'eau douce |

### Litière et bois mort

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| bois flotté | 0,5 à 8 | 20 à 120 | #B0A692 | bayou:dead_tree_trunk, dry_branches_medium_01 (teinte pâle) | bords du golfe et levées |
| laisses de coquilles et roseaux secs | 0,05 à 1 | 500 à 3000 | #D0C090 | M:laisse de roseaux et coquilles | ligne de marée |
| nids de brindilles et guano | 0,3 à 0,8 | 200 à 1500 | #D8D4C0 | carte:nids ; M:nid détaillé avec oeufs | île aux oiseaux |
| casiers à crabes et pieux | 0,5 à 3 |  | #6A5A48 | procédural (bois) | près des cabanes flottantes |

### Rochers

aucun : aucune roche : vase, sable et coquilles

### Eau

| Type | Couleur | Voit jusqu a (m) | Profondeur (m) | Mouvement | Rives |
|---|---|---|---|---|---|
| bras du delta | brun doré limoneux #7A7258 | 0,2 | 0,5 à 8 | 0,3 à 1 m/s vers le golfe, marée qui freine | roseaux, vase lisse, bulles |
| lagunes | #5A8C80 | 0,6 | 0,3 à 2 | clapot court | spartine, huîtrières |
| golfe au large | #46988C puis #0E3A5C | 3 | 5 à 40 | houle 0,3 à 1 m, panache de limon | plages de coquilles |

### Vent

- **direction** : sud-est (golfe)
- **moyenne (m)s** : 3 à 7
- **rafales (m)s** : 12 à 20
- **selon l heure** : faible à l'aube, brise soutenue dès 11 h
- **effets** : mer d'herbes dorées qui ondule, odeur de sel et de vase

### Météo

- **température (°C)** : aube : 25 à 27 ; après-midi : 31 à 34
- **temps (%)** : dégagé : 40 ; nuageux : 30 ; couvert : 5 ; pluie : 5 ; orage : 15 ; brume : 5
- **brume** : brume de rayonnement à l'aube sur les bras
- **pluie neige** : orages venus du golfe, trombes rares au loin
- **particules** : embruns, moucherons, plumes sur l'île aux oiseaux
- **lumière** : grands ciels, couchant orange sur les lagunes

### Sons

| Son | Genre | Heures | Portée (m) | Cadence | Fichier |
|---|---|---|---|---|---|
| roseaux au vent | fond | 0-24 |  | boucle | M:froissement des roseaux |
| colonie de pélicans et d'ibis | localisé | 5-20 | 400 | continu | M:colonie d'oiseaux d'eau |
| goélands et sternes | ponctuel | 6-19 | 200 | toutes les 5 à 20 s | synthese:mouette ; M:sternes |
| souffle de dauphin | ponctuel | 6-20 | 80 | toutes les 20 à 90 s en barque | M:souffle de dauphin |
| clapot contre les cabanes flottantes | localisé | 0-24 | 30 | boucle | bayou:bayou_clapotis_0 |
| cloche de bouée et sirène de vapeur au loin | ponctuel | 0-24 | 3000 | toutes les 5 à 15 min | synthese:corne_bateau ; M:cloche de bouée |
| accordéon du soir aux cabanes | localisé | 18-23 | 150 | airs de 3 min | magie:two-step (composé pour le jeu) |

### Comportement des bêtes

| Espèce | Nom latin | Classe | Domestique | Effectif | Groupe | Heures | Saison | Habitat | Comportement | Reaction joueur | Sons | Chasse | Dangerosite | Modèle | A verifier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pélican brun | Pelecanus occidentalis | oiseau | non | 300 à 800 sur l'île aux oiseaux | colonie ; vols en file de 5 à 20 | 6-19 | été : présent | île et bras | planent au ras de l'eau, plongent en piqué | distance (m) : 20 ; type : fuit ; action : se lèvent par vagues | claquements de bec, plongeon | rien | nulle | bayou:pelican (brun) |  |
| pélican blanc d'Amérique | Pelecanus erythrorhynchos | oiseau | non | quelques groupes restés l'été | groupes de 10 à 100 | 7-18 | été : surtout présent l'hiver ; quelques non-nicheurs l'été | passes | pêchent en ligne, rabattent le poisson | distance (m) : 25 ; type : fuit ; action : envol en spirale | battements, grognements | rien | nulle | bayou:pelican |  |
| ibis blanc | Eudocimus albus | oiseau | non | 200 à 600 | bandes | 6-19 | été : présent | platières | sondent la vase en marchant | distance (m) : 25 ; type : fuit ; action : envol groupé | grognements nasillards | viande (bec-croche des Cadiens) | nulle | bayou:ibis, spatule |  |
| spatule rosée | Platalea ajaja | oiseau | non | 5 à 20 | petits groupes | 6-19 | été : présent | platières | balaie l'eau de son bec | distance (m) : 25 ; type : fuit ; action : envol rose | grognements bas | rien (décimée par les plumassiers) | nulle | bayou:spatule | rarissime vers 1920 |
| grand dauphin | Tursiops truncatus | mammifère | non | 3 à 10 | groupe | 6-20 | été : présent | embouchures | font surface, accompagnent la barque | distance (m) : 15 ; type : approche ; action : suivent ou plongent | souffle, sifflements | rien | nulle | M:dauphin |  |
| crabe bleu | Callinectes sapidus | autre | non | 2 à 10 par m de rive en vue | seuls | 0-24 | été : présent | eau de moins de 50 cm | marchent de côté, pinces levées | distance (m) : 1,5 ; type : menace ; action : reculent sous l'eau | cliquetis | pêche : chair | faible | bayou:crabe |  |
| alligator | Alligator mississippiensis | reptile | non | 1 pour 10 ha (eau douce seulement) | seul | 9-17 | été : nids de végétation gardés par la femelle : elle souffle et charge à moins de 5 m | bras d'eau douce | au soleil | distance (m) : 10 ; type : fuit ; action : glisse à l'eau ; si provoque : blessé, acculé ou serré de trop près : attaque | mugissement au printemps, souffle | peau (tannerie), viande | forte | bayou:alligator |  |
| mulet | Mugil cephalus | poisson | non | bancs | bancs | 6-20 | été : présent | lagunes | sauts répétés | distance (m) : 6 ; type : fuit ; action : s'éloignent | claques sur l'eau | pêche : chair, œufs | nulle | bayou:poisson |  |
| rat musqué | Ondatra zibethicus | mammifère | non | 2 à 10 par ha de marais (le grand piégeage louisianais) | seuls | aube et soir | été : présent | herbiers | nagent | distance (m) : 12 ; type : fuit ; action : plongent | petits cris, plouf | fourrure (première du commerce louisianais), viande | nulle | M:rat musqué |  |
| loutre de rivière | Lontra canadensis | mammifère | non | 1 à 3 familles | famille de 2 à 5 | aube et soir | été : présent | bras profonds | glissades, plongeons, poisson mangé sur un rocher | distance (m) : 20 ; type : fuit ; action : têtes dressées, puis plongent | sifflements, gazouillis | fourrure de prix | faible | bayou:loutre |  |
| vison | Neogale vison | mammifère | non | 1 pour 20 ha | seul | aube, soir, nuit | été : présent | herbiers | longe la berge, plonge | distance (m) : 10 ; type : fuit ; action : se glisse à l'eau | cris aigus | fourrure de prix | nulle | bayou:vison |  |
| raton laveur | Procyon lotor | mammifère | non | 3 à 10 par km2 | seul ou mère et jeunes | soir et nuit | été : présent | cheniers et berges | fouille l'eau et les déchets | distance (m) : 8 ; type : fuit ; action : grimpe ou file | chuintements, cris de dispute | viande, fourrure | faible | bayou:raton |  |
| porc marron (razorback) | Sus scrofa | mammifère | non | rare | laie et jeunes, verrat seul | aube, soir, nuit | été : présent | cheniers | fouissent, se vautrent dans la boue | distance (m) : 25 ; type : fuit ; action : fuite bruyante ; la laie fait face ; si provoque : blessé ou acculé : fait face et peut frapper | grognements, cris | viande, peau, défenses | moyenne | bayou:sanglier |  |
| cerf de Virginie | Odocoileus virginianus | mammifère | non | rare | biches en groupe de 2 à 5, mâle seul | aube et soir | été : faons tachetés, bois en velours | cheniers boisés | broute, boit, se couche à midi | distance (m) : 25 ; type : fuit ; action : queue blanche levée, bonds | souffle d'alarme | viande, peau, bois | faible | bayou:cerf, biche |  |
| grande aigrette et aigrette neigeuse | Ardea alba, Egretta thula | oiseau | non | 100 à 300 | seules ou petits groupes | 6-19 | été : présent | platières | pêchent, volent en ligne au soir | distance (m) : 15 ; type : fuit ; action : envol ; la colonie part en alarme à 34 m | croassements | rien (protégée depuis 1918 ; plumes braconnées) | nulle | bayou:aigrette_guet, aigrette_peche, aigrette_vol |  |
| héron tricolore et aigrette bleue | Egretta tricolor, E. caerulea | oiseau | non | 50 à 150 | petits groupes | 6-19 | été : présent | lagunes | courent en pêchant | distance (m) : 15 ; type : fuit ; action : envol | couacs | rien | nulle | bayou:aigrette_guet (teintes) |  |
| bihoreau | Nycticorax nycticorax | oiseau | non | colonie de 30 à 100 | colonies | soir et nuit | été : présent | saules | immobile sur un pieu | distance (m) : 14 ; type : fuit ; action : s'envole en criant | couac sec dans la nuit | viande (gros-bec, braconné) | nulle | bayou:heron_vert (gris, grossi) |  |
| grand héron | Ardea herodias | oiseau | non | 20 à 40 | seul | 6-19 | été : présent | chenaux | guette immobile, pique | distance (m) : 16 ; type : fuit ; action : s'envole au ras de l'eau | frahnk rauque | rien | nulle | bayou:heron_guet |  |
| grue blanche (grue d'Amérique) | Grus americana | oiseau | non | 2 à 6 | 2 à 6 | 6-19 | été : présent | marais d'eau douce reculé | grands oiseaux blancs, danse rare | distance (m) : 80 ; type : fuit ; action : s'envole de loin | clairon puissant | rien (rarissime) | nulle | M:grue (blanche) | petite population sédentaire de la région de White Lake, confirmée en 1939 (13 oiseaux) |
| râle et talève | Rallus, Porphyrio martinica | oiseau | non | communs | seuls | aube et soir | été : présent | herbiers | marche sur les nénuphars | distance (m) : 6 ; type : fuit ; action : court dans les herbes | caquets | viande | nulle | bayou:gallinule |  |
| foulque et gallinule | Fulica americana, Gallinula | oiseau | non | 100 à 500 | bandes | 6-19 | été : présent | lagunes | hochent la tête en nageant | distance (m) : 12 ; type : fuit ; action : courent sur l'eau | klaxons brefs | viande (poule d'eau) | nulle | bayou:gallinule |  |
| canard brun du golfe | Anas fulvigula | oiseau | non | 100 à 200 | couples | 6-19 | été : présent | marais | barbote dans les marais | distance (m) : 20 ; type : fuit ; action : envol vertical | coin-coin | viande | nulle | bayou:colvert (brun) |  |
| sternes | Thalasseus, Sterna | oiseau | non | 200 à 600 | bandes de 10 à 200 | 6-19 | été : présent | île aux oiseaux | plongent tête la première | distance (m) : 12 ; type : fuit ; action : se lèvent et se reposent plus loin | kîrr aigres | rien (œufs braconnés) | nulle | M:sterne et bec-en-ciseaux |  |
| mouette atricille | Leucophaeus atricilla | oiseau | non | 200 à 500 | bandes | 5-20 | été : présent | île et barques | plane, se dispute le poisson | distance (m) : 5 ; type : fuit ; action : envol court | rire strident | rien | nulle | animaux:mouette |  |
| bec-en-ciseaux | Rynchops niger | oiseau | non | 50 à 200 | bandes de 10 à 60 | aube, soir, nuit | été : présent | bancs de vase | laboure l'eau avec le bec inférieur | distance (m) : 15 ; type : fuit ; action : vol groupé | aboiements nasillards | rien | nulle | M:sterne et bec-en-ciseaux |  |
| frégate | Fregata magnificens | oiseau | non | 3 à 15 | 3 à 15 | 8-18 | été : présent | au-dessus des passes | plane sans un battement, vole les poissons | distance (m) : 0 ; type : ignore ; action : indifférente | muette en vol | rien | nulle | M:frégate |  |
| balbuzard | Pandion haliaetus | oiseau | non | 3 à 6 | seul ou couple au nid | 7-19 | été : présent | pieux | vol sur place puis plongeon | distance (m) : 25 ; type : fuit ; action : s'envole en sifflant ; alarme au nid | sifflements | plumes | nulle | bayou:buse (balbuzard) |  |
| carouge à épaulettes et quiscale | Agelaius phoeniceus, Quiscalus | oiseau | non | nuées | nuées | 6-19 | été : présent | roseaux | chantent sur les massettes, nuées au soir | distance (m) : 10 ; type : fuit ; action : nuée qui se lève et se repose | conk-la-rî, grincements | rien (ennemi du riz) | nulle | bayou:carouge |  |
| tortue à dos diamanté | Malaclemys terrapin | reptile | non | 1 à 5 par ha de marais salé | petits groupes | 8-18 | été : présent | herbiers | marais salés, tête tachetée | distance (m) : 8 ; type : fuit ; action : plonge | plouf | viande de luxe (restaurants) | nulle | bayou:tortue (teintes) |  |
| couleuvres d'eau | Nerodia | reptile | non | 1 par ha | seules | 9-18 | été : présent | berges | nagent en S, au soleil sur les racines | distance (m) : 4 ; type : fuit ; action : plongent | clapotis | rien | faible | bayou:couleuvre |  |
| lépisosté alligator | Atractosteus spatula | poisson | non | commun | seul | 9-18 | été : présent | bras | flotte comme une bûche, vient gober l'air | distance (m) : 4 ; type : fuit ; action : coup de queue ; si provoque : blessé ou acculé : fait face et peut frapper | gobage | pêche : écailles, chair | moyenne | bayou:lepisoste |  |
| tambour rouge et truite de mer | Sciaenops ocellatus, Cynoscion nebulosus | poisson | non | bancs | bancs | aube et soir | été : présent | hauts-fonds | queues hors de l'eau sur les hauts-fonds | distance (m) : 8 ; type : fuit ; action : sillages | grognements de tambour | pêche : chair | nulle | bayou:poisson (cuivré) |  |
| barbue de mer et de rivière | Ictalurus, Ameiurus, Pylodictis | poisson | non | commune | seuls | nuit | été : présent | chenaux | au fond, parfois énorme dans le fleuve | distance (m) : 2 ; type : fuit ; action : se renvasent | clapot | pêche : chair | faible | bayou:poisson_chat |  |
| crevettes | Litopenaeus, Macrobrachium | autre | non | nuées | nuées | 0-24 | été : présent | lagunes | sautent devant l'étrave ; au filet | distance (m) : 2 ; type : fuit ; action : bondissent | grésillement | pêche : chair | nulle | bayou:ecrevisse (grise, petite) |  |
| huîtres et moules | Crassostrea virginica, Mytilus | autre | non | bancs | bancs | 0-24 | été : présent | passes | à découvert à marée basse | distance (m) : 0 ; type : ignore ; action : se ferment | petits claquements | récolte : chair, coquilles | nulle | M:bancs de coquillages |  |
| crabe violoniste | Uca, Leptuca | autre | non | 10 à 100 par m2 | centaines | 6-18 | été : présent | vasières | les mâles agitent leur grosse pince | distance (m) : 2 ; type : fuit ; action : la nappe rentre sous terre | froissement | rien (appât) | nulle | bayou:crabe (petit) |  |
| écrevisses | Procambarus, Cambarus, Pacifastacus | autre | non | communes | colonies | soir et nuit | été : présent | eau douce | cheminées de boue dans les fossés | distance (m) : 1 ; type : menace ; action : pinces levées puis recul | clapotis | pêche : chair (cuisses d'un repas louisianais) | nulle | bayou:ecrevisse |  |
| moustiques | Aedes, Anopheles, Culex | insecte | non | nuages | nuages | soir et aube surtout | été : présent | partout | tournent autour de la tête et des lampes | distance (m) : 0 ; type : attaque ; action : piquent ; la moustiquaire et la fumée les éloignent | zonzon aigu | rien | faible | bayou:moustique (particules) |  |
| mouches à chevreuil | Tabanus, Chrysops, Simulium | insecte | non | nombreux | quelques-uns | jour d'été | été : présent | roseaux | harcèlent hommes et bêtes | distance (m) : 0 ; type : attaque ; action : piquent | bourdonnement | rien | faible | bayou:moustique (particules, gros) |  |
| libellules et demoiselles | Anax, Libellula, Calopteryx | insecte | non | nombreuses | seules ou en tandem | 9-18 | été : présent | herbiers | vol saccadé, se posent sur la barque | distance (m) : 1 ; type : fuit ; action : s'écartent | cliquetis d'ailes | rien | nulle | bayou:libellule, demoiselle |  |
| araignées tisseuses | Trichonephila clavipes, Argiope, Araneus | autre | non | 1 par 100 m2 | seules | 0-24 | été : présent | roseaux | grandes toiles en travers des passages | distance (m) : 0,5 ; type : fuit ; action : monte au bord de la toile | muettes | rien | faible | bayou:araignee |  |
| chiens | Canis familiaris | mammifère | oui | 2 à 6 | seuls ou avec quelqu'un | 0-24 | été : présent | cabanes flottantes | trottent, dorment à l'ombre | distance (m) : 4 ; type : approche ; action : viennent flairer, aboient | aboiements | rien (animal de compagnie) | faible | animaux:shiba, labrador ; bayou:chien |  |
| chats | Felis catus | mammifère | oui | 3 à 8 | seuls | 0-24 | été : présent | cabanes flottantes | dorment, se toilettent, chassent les rats | distance (m) : 3 ; type : fuit ; action : s'éloignent ou se laissent caresser | miaulements, ronronnement | rien (animal de compagnie) | nulle | animaux:chat |  |
| poules et coq | Gallus gallus | oiseau | oui | 10 à 20 | basse-cour | 6-19, rentrées la nuit | été : présent | pontons et radeaux | grattent, picorent ; le coq chante à l'aube | distance (m) : 2 ; type : fuit ; action : trottent en caquetant | caquets, cocorico | bête d'un habitant (vol) | nulle | M:poule et coq |  |
| vaches et veaux | Bos taurus | mammifère | oui | 5 à 20 | troupeaux de 3 à 40 | 6-20 | été : présent | cheniers | bétail de marais, dans l'eau jusqu'au ventre | distance (m) : 4 ; type : ignore ; action : regardent passer | meuglements, sonnailles | bête d'un habitant (délit) | faible | M:vache |  |

### Chemins

- **chemin de terre** : matière : aucun au-delà du village : on circule en bateau ; couleur : - ; largeur (m) : 0 ; bords : -
- **sentier** : matière : sommet de digue de terre et de coquilles ; couleur : #B2A070 ; largeur (m) : 0,9 ; bords : roseau commun, saule noir
- **sente** : matière : trace sur la vase sèche entre les roseaux ; couleur : #A0906A ; largeur (m) : 0,3 ; bords : roseaux de 2 à 4 m
- **ouvrages** : digues basses (0,5 à 1,5 m), passerelles sur pilotis, bacs et barques entre les passes (M: barque de pêche)
- **reperes** : perches de balisage à fanion, casiers et filets qui sèchent

## Villages et fermes

| N° | Nom | Rang | Bloc | X, y | Maisons | Type | Activité |
|---|---|---|---|---|---|---|---|
| V1 | Pink Platforms | hameau | G24 | -5042, -4410 | 10 | village philippin et chinois de sécheurs de crevettes | crevettes bouillies, séchées au soleil puis foulées en dansant pour les décortiquer |
| V2 | Shantyboat Bend | hameau | G23 | -5022, -3797 | 8 | hameau flottant du delta | pêche nomade |
| V3 | Black Gumbo Farm | ferme | H21 | -4601, -2913 | 1 |  |  |
| V4 | Red Rooster Farm | ferme | J21 | -3872, -2755 | 1 |  |  |
| V5 | Salt Orange Grove | ferme | J25 | -3973, -4568 | 1 |  |  |

<details><summary>V1 Pink Platforms</summary>

- **id** : z11_sechoirs_crevettes
- **emprise** : 200
- **maisons** : 10
- **forme** : couronne
- **type** : village philippin et chinois de sécheurs de crevettes
- **style** : grandes plates-formes bombées sur pieux, cabanes en couronne tout autour, chaudières de saumure
- **matériaux** : pieux, planches rougies, bâches
- **couleurs** : #E0785A, #C9B79C, #3F6F6A
- **repère** : nom : la plate-forme rose et la fumée des chaudières ; hauteur (m) : 7
- **activité** : crevettes bouillies, séchées au soleil puis foulées en dansant pour les décortiquer
- **publics** : plates-formes de séchage, chaudières, cantine, citerne
- **métiers** : sécheurs, bouilleurs, patrons de chaland
- **champs** : potager en caisses
- **bêtes** : poules, canards
- **communauté** : familles et équipes venues des Philippines et de Chine
- **habitudes** : cuisine : riz, poisson au vinaigre, crevettes séchées ; musique : guitare et mandoline, chants du pays ; fete : le Nouvel An lunaire et la fête patronale ; marche : le chaland emporte les sacs vers la ville
- **odeurs** : crevette, saumure, fumée
- **sons** : pieds sur les planches, chaudières, plusieurs langues
- **habitants** : Payés à la part, logés par le propriétaire de la plate-forme.
- **eau** : pluie en citerne
- **poi** : z11_sechoirs_crevettes

</details>

<details><summary>V2 Shantyboat Bend</summary>

- **id** : cabanes
- **emprise** : 270
- **maisons** : 8
- **forme** : eau
- **type** : hameau flottant du delta
- **style** : cabanes sur chalands amarrés, passerelles de planches
- **matériaux** : planches, tôle, barils
- **couleurs** : #5E93A8, #C7784A, #D8CDB0
- **repère** : nom : la perche à fanion du premier chaland ; hauteur (m) : 8
- **activité** : pêche nomade
- **publics** : passerelles, poulailler flottant
- **métiers** : pêcheurs, trappeurs
- **champs** : potager flottant
- **bêtes** : poules, chiens
- **communauté** : familles sans terre qui suivent l'eau
- **habitudes** : cuisine : soupe de poisson ; musique : accordéon ; fete : pas de date : quand la pêche a été bonne ; marche : le bateau-épicerie
- **odeurs** : soupe, vase
- **sons** : clapot, chaînes d'amarre
- **habitants** : Ne paient pas de terre et possèdent peu.
- **eau** : pluie en citerne
- **poi** : cabanes

</details>

<details><summary>V3 Black Gumbo Farm</summary>

- **id** : f00_18
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : puits
- **métiers** : fermiers
- **champs** : patates douces, potager, pâturage
- **bêtes** : porcs, vaches, dindes
- **habitants** : Maraîchers italiens qui vendent au marché et en ville.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V4 Red Rooster Farm</summary>

- **id** : f00_03
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : abreuvoir sur l'eau
- **métiers** : fermiers
- **champs** : patates douces, pâturage, potager
- **bêtes** : dindes, mules
- **habitants** : Famille noire de métayers. Métayer : la moitié de la récolte au propriétaire, les semences et le reste à crédit au magasin.
- **statut** : métayer
- **eau** : eau courante voisine

</details>

<details><summary>V5 Salt Orange Grove</summary>

- **id** : f11_01
- **emprise** : 70
- **maisons** : 1
- **forme** : cour
- **style** : maison sur pilotis, levées plantées d'orangers
- **matériaux** : planches, pieux
- **couleurs** : #E3A857, #5F7F4A
- **publics** : abreuvoir sur l'eau
- **métiers** : maraîchers, trappeurs
- **champs** : potager, verger
- **bêtes** : canards, poules
- **habitants** : Famille immigrée qui cultive les levées et piège le rat musqué.
- **statut** : fermier
- **eau** : eau courante voisine

</details>

## Haut lieu

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| H1 | Bird Island | F26 | -5550, -5150 | 60 | Île basse couverte de milliers de nids dans les mangliers et les roseaux : pélicans, ibis, aigrettes et spatules serrés par quartiers, poussins gris, sol blanc de guano, tronc guetteur et passerelle d'observation. Sans ratons ni bateaux, la colonie s'entasse sur le seul sol sec. | De 5 h à 20 h, vacarme continu et va-et-vient ; au couchant, grands vols en file qui rentrent et couvrent le ciel ; la nuit, froissements et cris brefs. | précisé |

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | Bar Pilots' Lookout | I25 | -4460, -4903 | 55 | Maison sur pieux à galerie et tour carrée vitrée de 14 m, mât à pavillons, deux canots blancs sur bossoirs, cloche de brume. Les pilotes du fleuve guettent les navires à l'entrée des passes. | Jour et nuit, un veilleur à la longue-vue ; à l'arrivée d'un navire, cloche, pas sur les planches et canot qui file à la rame ; soir, partie de cartes sous la lampe. | précisé |
| L2 | Pink Platforms | G24 | -5042, -4410 | 200 | Grandes plates-formes de planches bombées sur pieux, couvertes de crevettes roses qui sèchent, bâches roulées, chaudières de saumure, cabanes à toit de tôle reliées par des passerelles. On sèche ici la pêche des lagunes, qui se gâterait avant d'atteindre la ville. Repère : la plate-forme rose et la fumée des chaudières. Activité : crevettes bouillies, séchées au soleil puis foulées en dansant pour les décortiquer. Style : grandes plates-formes bombées sur pieux, cabanes en couronne tout autour, chaudières de saumure. Sur un pieu, la petite niche des marins garde sa statuette, ses fleurs de papier et sa lampe à huile. | De 6 h à 17 h, des équipes venues de plusieurs pays ratissent et foulent les crevettes en cadence pour les décortiquer ; vapeur, sel, mouettes ; le soir, riz, musique et lampes au-dessus de l'eau. Cuisine : riz, poisson au vinaigre, crevettes séchées ; musique : guitare et mandoline, chants du pays ; fête : le Nouvel An lunaire et la fête patronale ; marché : le chaland emporte les sacs vers la ville. | précisé |
| L3 | Shantyboat Bend | G23 | -5022, -3797 | 270 | Hameau de cabanes sur chalands amarrés dans une lagune abritée : toits de tôle, galeries, pots de fleurs, poulailler flottant, passerelles de planches et pirogues. Les familles de pêcheurs se déplacent avec l'eau et le poisson sans payer de terre. Repère : la perche à fanion du premier chaland. Activité : pêche nomade. Style : cabanes sur chalands amarrés, passerelles de planches. | De 5 h à 8 h, départs à la perche ; à midi, lessive et enfants qui pêchent depuis la galerie ; de 18 h à 23 h, lampes, accordéon et odeur de soupe. Cuisine : soupe de poisson ; musique : accordéon ; fête : pas de date : quand la pêche a été bonne ; marché : le bateau-épicerie. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Adze Shed | H24 | -4841, -4269 | 15 | Auvent de palmes, tronc de cyprès à demi creusé, yole sur tréteaux montrant ses membrures, copeaux, pot d'étoupe. Sans route, chaque famille a besoin d'un bateau et un voisin sait le faire. | De 7 h à 16 h, coups d'herminette réguliers, un vieil homme et un apprenti ; odeur de cyprès et de goudron. | précisé |
| 2 | Ancients' Mound | H23 | -4764, -3616 | 25 | Tertre de coquilles blanches de 4 m couvert de palmettos et d'un grand chêne, tessons à fleur de sol, pancarte de bois demandant de ne rien prendre. Élevé sur des siècles par les premiers peuples du delta, dont des descendants vivent encore alentour. | Silence ; parfois une famille du pays vient s'y asseoir en fin de journée ; engoulevents au crépuscule. | précisé |
| 3 | Blue Bottle Cedar | H23 | -4537, -3598 | 10 | Cèdre mort aux branches coiffées de dizaines de bouteilles bleues et vertes devant une case sur plots, cour balayée, gombos en pots. Coutume de famille pour garder la maison. | Le vent fait siffler les goulots au soir ; une vieille dame écosse sur sa galerie de 16 h à 19 h. | précisé |
| 4 | Burnt Camp Cistern | H24 | -4735, -4065 | 10 | Grande citerne de cyprès cerclée de fer, intacte sur ses pieds au milieu de pieux calcinés. L'eau douce se garde ; la cabane, elle, a brûlé. | Héron perché au sommet le matin ; l'eau goutte d'une douve ; personne. | précisé |
| 5 | Conch Walkway | G24 | -5132, -4122 | 15 | Passerelle de planches sur pieux vers la lagune, poteau portant une grosse conque et un anneau de corde pour appeler, banc. C'est là qu'on hèle les cabanes flottantes. | On entend la conque à midi et au soir ; quelqu'un attend avec un sac de farine ; une pirogue vient à la perche. | précisé |
| 6 | Egret Warden's Post | F25 | -5586, -4826 | 18 | Petite cabane blanche sur pieux avec drapeau, longue-vue sur trépied, canot, pancarte interdisant de troubler les nids. Depuis l'interdiction du commerce des plumes, quelqu'un veille. | De l'aube au soir, un homme tient son carnet et crie si un canot approche trop ; des aigrettes blanches passent en file. | précisé |
| 7 | Float Line Dock | G24 | -5203, -4055 | 15 | Ponton de trois planches, pile de nasses de bois et de fil, baquets couverts de sacs mouillés, flotteurs peints en ligne sur la lagune. Le crabe bleu part vivant au marché. | De 6 h à 11 h, une femme et son fils relèvent les casiers, claquements de pinces ; rats laveurs la nuit. | précisé |
| 8 | Floating Lawn | I22 | -4146, -3386 | 25 | Bras entièrement couvert de jacinthes d'eau en fleurs mauves, une barque prise au milieu, sa perche plantée. La plante importée bouche les chenaux plus vite qu'on ne les ouvre. | Grenouilles et poules d'eau courent sur les feuilles ; parfois un homme jure en poussant sa barque ; fleurs éclatantes à midi. | précisé |
| 9 | Grocery Boat | F24 | -5862, -4065 | 18 | Chaland à cabine dont le flanc s'ouvre en comptoir, étagères de conserves, pétrole en bidons, cloche de cuivre. La tournée des camps sans route. | Vers 10 h, un coup de conque, des pirogues accostent, on paie en crevettes et en peaux ; puis le chaland repart. | précisé |
| 10 | Ibis Flats | F25 | -5798, -4756 | 35 | Vaste vasière à fleur d'eau semée de spartine, trous de sondage par milliers, plumes blanches et roses. Nourrissage des oiseaux de la colonie voisine. | Des centaines d'ibis et de spatules marchent en sondant, envol en nappe blanche au moindre bruit, surtout à l'aube. | précisé |
| 11 | Leaning Oak Ridge | G21 | -5010, -2855 | 30 | Étroite croupe de coquilles haute de 1,5 m portant des chênes tordus à mousse, tous penchés vers le nord, seul sol ferme à l'horizon. Une ancienne plage laissée en arrière par le delta qui avance. | Vaches à l'ombre à midi, passereaux épuisés au printemps, hibou la nuit ; on entend la mer au loin. | précisé |
| 12 | Lookout Ladder | G24 | -5497, -4052 | 14 | Mât de fortune à barreaux cloués surmonté d'une plate-forme dans un chêne mort, lambeau de drapeau. On y monte guetter les bancs de mulets et les grains venus du golfe. | Parfois un jeune guetteur siffle en désignant l'eau ; balbuzards ; vue sur toute la mer d'herbes dorées. | précisé |
| 13 | New Ground | F26 | -5753, -5108 | 20 | Langue de limon lisse gagnée sur l'eau, saules en rangs d'âges croissants comme un escalier vert, empreintes d'oiseaux et de loutres. Le fleuve bâtit du sol sous les yeux. | Bécasseaux en courses brèves ; rides de marée ; au soir, une loutre traverse. | précisé |
| 14 | Old Sleeper's Bank | I22 | -4294, -3431 | 18 | Glissoire de boue large, nid de végétaux en dôme à côté, roseaux écrasés. Eau douce et soleil : la place d'un grand alligator. | De 9 h à 17 h, l'animal immobile gueule ouverte ; la mère siffle près du nid ; le soir, seuls ses yeux. | précisé |
| 15 | Over-Water Dance Deck | H24 | -4754, -4314 | 18 | Plate-forme à balustrade entre deux cabanes, lampions, chaises dépareillées, tonneau et caisse à accordéon. Le seul grand plancher plat à des lieues : on y danse. | Le samedi de 19 h à minuit, accordéon et violon, des barques tout autour ; en semaine, des filets y sèchent. | précisé |
| 16 | Pelican Pilings | G25 | -5324, -4737 | 20 | Double rangée de pieux d'un quai disparu, chacun coiffé d'un pélican, planches restantes blanches de guano. Ce qui reste d'un comptoir emporté par un ouragan. | Toute la journée, pélicans qui se toilettent, plongent et reviennent ; envol en file si l'on marche sur les planches. | précisé |
| 17 | Porpoise Pass | F26 | -5625, -5454 | 30 | Pointe de vase et de coquilles face à un chenal profond où l'eau bouillonne à la rencontre des courants, tronc blanchi servant de siège. Les poissons s'y entassent. | De 6 h à 9 h et de 17 h à 20 h, trois à six dauphins soufflent, chassent et font sauter les mulets ; on les entend avant de les voir. | précisé |
| 18 | Range Lights | F26 | -5938, -5268 | 14 | Deux tourelles de charpente blanche à lanterne, l'une plus haute, échelle et réservoir à pétrole, passerelle de service. En les gardant l'une derrière l'autre, les bateaux tiennent le chenal. | Au crépuscule, un allumeur en yole monte remplir les lampes ; feux fixes toute la nuit ; cormorans le jour. | précisé |
| 19 | Rust-Sail Lugger | H24 | -4652, -4199 | 18 | Voilier de pêche à fond plat échoué sur la vase, grande voile ocre ferlée, filets sur la bôme, nom repeint à la poupe. Il attend la marée pour repartir. | De 5 h à 8 h, deux hommes boivent leur café sur le pont et raccommodent ; crabes autour de la coque ; à marée haute il flotte et grince. | précisé |
| 20 | Satsuma Ridge | I22 | -4402, -3316 | 30 | Verger d'orangers et de satsumas en rangs sur la terre haute du bord de l'eau, caisses à claire-voie, maison sur plots et brise-vent de roseaux. Le limon de la levée et la tiédeur du golfe permettent les agrumes. | Fruits encore verts l'été ; matin, un homme chaule les troncs ; abeilles, odeur de feuilles froissées ; chien sous la galerie. | précisé |
| 21 | Smokestack in the Reeds | G25 | -5049, -4794 | 22 | Remorqueur à vapeur enfoncé jusqu'au pont, haute cheminée noire penchée visible de loin, roue de gouvernail, coque percée. Laissé par la dernière grande marée de tempête. | Un balbuzard y a son nid ; l'eau clapote dans les cales ; personne. | précisé |
| 22 | Spitting Reef | F24 | -5785, -4282 | 22 | Récif d'huîtres découvert à marée basse, perches à chiffons marquant la concession, tas de coquilles et pinces à long manche dans une yole. L'eau douce et salée se mêlent juste comme il faut. | À marée basse, petits jets d'eau et cliquetis ; huîtriers au bec rouge ; un écailleur trie dans sa barque. | précisé |
| 23 | Storm-Carried House | H23 | -4729, -3905 | 20 | Maison de planches entière posée de travers au milieu des roseaux, toit intact, rideaux aux fenêtres, escalier qui ne mène plus à rien. La marée d'une tempête l'a soulevée de ses plots et déposée là. | Des hirondelles par la porte ouverte ; une poule d'eau niche sur le perron ; personne. | précisé |
| 24 | Stretcher Board Camp | H23 | -4707, -3797 | 18 | Cabane basse sur pilotis, centaines de planchettes à tendre les peaux empilées et propres, pirogue et longue perche, barrique d'eau de pluie. Les familles viennent l'hiver pour le rat musqué ; l'été, tout dort. | Personne ; des guêpes maçonnes, un lézard vert sur la porte ; parfois le trappeur en juillet répare son toit. | précisé |
| 25 | Sundown Grass Sea | I25 | -4466, -4506 | 25 | Fin de chemin sur une levée de coquilles avec banc de planches et vue sur les lagunes en enfilade, pirogues au loin, ciel immense. Le point le plus dégagé des passes. | Vers 19 h, longs vols d'oiseaux regagnant l'île, ciel orange dans l'eau, moustiques ; un pêcheur à la ligne. | précisé |
| 26 | The Crevasse | I22 | -4249, -3271 | 30 | Digue de terre ouverte sur 20 m, eau brune en éventail, arbres couchés, sacs de sable crevés et pelles abandonnées. La crue a gagné contre les hommes à cet endroit. | Courant qui chuinte ; hérons pêchant dans la brèche ; certains jours, quatre hommes comptent les pieux à planter. | précisé |

## Blocs

<details><summary>44 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux | Eaux |
|---|---|---|---|---|---|
| B21 | jouable | -19 à 1 | 7 % | plage 100 % | mer 93 % |
| D21 | jouable | -19 à 2 | 5 % | plage 100 % | mer 95 % |
| G21 | jouable | -16 à 10 | 71 % | campagne 39 %, delta 30 %, plage 31 % | mer 29 % |
| H21 | jouable | 6 à 17 | 100 % | campagne 86 %, delta 14 % |  |
| I21 | jouable | 4 à 18 | 100 % | campagne 100 % |  |
| J21 | jouable | 2 à 18 | 71 % | campagne 97 % | rivière 29 % |
| D22 | jouable | -18 à 2 | 14 % | delta 15 %, plage 85 % | mer 86 % |
| G22 | jouable | -12 à 8 | 72 % | delta 100 % | mer 28 % |
| H22 | jouable | 2 à 14 | 100 % | delta 100 % |  |
| I22 | jouable | -3 à 14 | 80 % | campagne 38 %, delta 62 % | mer 1 %, rivière 20 % |
| J22 | jouable | 1 à 17 | 92 % | campagne 86 %, delta 14 % | rivière 8 % |
| D23 | jouable | -23 à 2 | 20 % | delta 100 % | mer 80 % |
| E23 | jouable | -19 à 2 | 26 % | delta 100 % | mer 74 % |
| F23 | jouable | -13 à 2 | 42 % | delta 100 % | mer 58 % |
| G23 | jouable | -7 à 3 | 65 % | delta 100 % | mer 35 % |
| H23 | jouable | -7 à 5 | 83 % | delta 100 % | mer 16 %, rivière 1 % |
| I23 | jouable | -4 à 5 | 71 % | delta 100 % | mer 9 %, fleuve 1 %, rivière 19 % |
| J23 | jouable | -5 à 8 | 91 % | campagne 18 %, delta 76 %, plage 6 % | mer 8 %, fleuve 1 % |
| F24 | jouable | -9 à 2 | 61 % | delta 100 % | mer 39 % |
| G24 | jouable | -17 à 3 | 73 % | delta 100 % | mer 10 %, fleuve 16 % |
| H24 | jouable | -17 à 5 | 56 % | delta 100 % | fleuve 34 %, rivière 9 % |
| I24 | jouable | -17 à 3 | 18 % | delta 100 % | fleuve 80 %, rivière 1 % |
| J24 | jouable | -17 à 2 | 6 % | delta 100 % | fleuve 94 % |
| C25 | jouable | -19 à 2 | 17 % | delta 90 %, plage 10 % | mer 83 % |
| D25 | jouable | -12 à 2 | 26 % | delta 100 % | mer 74 % |
| E25 | jouable | -11 à 2 | 48 % | delta 100 % | mer 52 % |
| F25 | jouable | -6 à 2 | 49 % | delta 100 % | mer 51 % |
| G25 | jouable | -17 à 2 | 44 % | delta 100 % | mer 17 %, fleuve 39 % |
| H25 | jouable | -17 à 2 | 47 % | delta 100 % | mer 14 %, fleuve 39 % |
| I25 | jouable | -14 à 3 | 68 % | delta 100 % | mer 29 %, fleuve 3 % |
| J25 | jouable | -24 à 2 | 7 % | delta 100 % | mer 61 %, fleuve 32 % |
| C26 | jouable | -25 à 1 | 8 % | plage 100 % | mer 92 % |
| D26 | jouable | -13 à 2 | 33 % | delta 84 %, plage 16 % | mer 67 % |
| E26 | jouable | -9 à 2 | 43 % | delta 100 % | mer 57 % |
| F26 | jouable | -7 à 2 | 59 % | delta 100 % | mer 41 % |
| G26 | jouable | -9 à 2 | 46 % | delta 100 % | mer 54 % |
| H26 | jouable | -7 à 2 | 55 % | delta 100 % | mer 45 % |
| I26 | jouable | -25 à 2 | 17 % | delta 100 % | mer 83 % |
| E27 | jouable | -15 à 2 | 26 % | delta 30 %, plage 70 % | mer 74 % |
| F27 | jouable | -17 à 1 | 31 % | delta 96 % | mer 69 % |
| G27 | jouable | -23 à 1 | 8 % | delta 100 % | mer 92 % |
| H27 | jouable | -11 à 2 | 35 % | delta 75 %, plage 25 % | mer 65 % |
| E28 | jouable | -27 à 1 | 9 % | plage 100 % | mer 91 % |
| H28 | jouable | -22 à 2 | 16 % | plage 100 % | mer 84 % |

</details>
