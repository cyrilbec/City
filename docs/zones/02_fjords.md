# 2. Fjords

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Fjords](cartes/02_fjords.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m.

## Fiche

| | |
|---|---|
| Rectangle | blocs Y1 à AH12, soit 5 x 6 km ; x de 3500 à 8500, y de 1500 à 7500 (mètres de la carte) |
| Surface | 30,0 km², dont 11,6 de terre |
| Altitude | de 0 à 1653 m |
| Milieux naturels (sur terre) | fjords 50 %, campagne 30 %, alpin 15 %, pins 5 % |
| Chemins | sentier 14,6 km, chemin de terre 7,9 km, route 1,5 km |
| Habitat | 1 hameau, 3 fermes |
| Points d'intérêt | 29 |
| Contenu dans Unreal | relief et formes provisoires |
| Migration | à faire |
| Fiche | `monde/zones/02_fjords/zone.json` |

## Voisines

| Zone | Limite commune | Fondu (m) | Ce qui change |
|---|---|---|---|
| [Îles du large](18_iles_du_large.md) | 6,0 km |  |  |
| [Hautes montagnes](01_hautes_montagnes.md) | 4,0 km | 600 | sapins puis éboulis ; la pluie fine devient neige |
| [Plages](15_plages.md) | 3,0 km | 600 | cap rocheux et port ; eau froide et brume, puis soleil et brise |
| [Monts de la Brume](04_monts_de_la_brume.md) | 2,0 km |  |  |
| [Pinèdes et tourbières](08_pinedes_et_tourbieres.md) | 2,0 km | 700 | la forêt d'épicéas devient pinède, sol plus sec ; la bruine cesse, l'air se réchauffe |

## Ambiance

- **Saison** : fin d'automne
- **Plus beau moment** : la nuit claire, avec aurores boréales
- **Haut lieu** : Une cascade qui tombe droit dans la mer
- **Flore** : épicéas accrochés aux parois, mousses, grandes fougères
- **Faune** : orques, phoques, loutres, macareux, pygargues, saumon, grand corbeau, otarie de Steller, marsouin, baleine à bosse, ours noir, cerf à queue noire, loup côtier, martre d'Amérique, vison, écureuil de Douglas, guillemot, cormoran, goéland à ailes grises, harles et canard arlequin, grand héron, bernaches du Canada, oies des neiges, martin-pêcheur d'Amérique, geai de Steller, roitelets et troglodytes des forêts, hareng du Pacifique, flétan et morue du Pacifique, truite fardée et arc-en-ciel, crabe dormeur, moules, étoiles de mer et anémones, limace banane, chiens, chats, rat surmulot, poules et coq, chèvres, vaches et veaux
- **État de la fiche** : ébauche

### Sol

- **relief** : ressauts rocheux de 1 à 5 m, mousse en coussins de 10 à 30 cm
- **mouillure** : toujours mouillé : brillance forte, ruissellements sur les parois, flaques entre les galets
- **transitions** : vers le sud (plages) : la roche s'éclaircit, la mousse cède à l'herbe sèche au passage du cap

*matières*

| Matière | Part (%) | Couleur | Texture | Où |
|---|---|---|---|---|
| roche sombre mouillée | 35 | #4E555C | montagne:cliff_side (assombrie, mouillée) | parois et estran |
| mousse épaisse | 25 | #47643A | montagne:mossy_rock | replats, sous-bois, versants nord |
| litière d'aiguilles | 20 | #5A4A34 | montagne:forrest_ground_01 | sous les épicéas |
| galets et varech | 12 | #6A6A62 | montagne:river_small_rocks ; M:varech et algues brunes | grèves des fonds de fjord |
| herbe rousse détrempée | 8 | #8A7A48 | montagne:aerial_grass_rock | bas des vallons, autour du village |

### Arbres

| Espèce | Nom latin | Hauteur (m) | Tronc (cm) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| épicéa de Sitka | Picea sitchensis | 12 à 40 | 30 à 120 | 400 à 800 | #24433A, #33543E | montagne:fir_tree_01 (mt_sapin_a/b) ; M:épicéa à lichens pendants | tout ce qui a moins de 55° de pente |
| pruche de l'Ouest | Tsuga heterophylla | 10 à 30 | 20 à 80 | 60 à 200 | #3A5A40 | M:pruche (cime penchée, rameaux plats) | sous-étage des vallons |
| aulne rouge sans feuilles | Alnus rubra | 6 à 15 | 10 à 35 | 20 à 120 | #8C877C, #6E3E28 | montagne:mt_feuillu_nu | bords de ruisseaux et grèves (fin d'automne) |
| épicéa accroché à la paroi | Picea sitchensis | 2 à 10 |  | 30 à 150 | #2A4A38 | montagne:mt_sapin_c, mt_jeune_sapin | vires et fissures, tronc courbé à la base |

### Arbustes

| Espèce | Nom latin | Hauteur (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|
| myrtillier rougi | Vaccinium ovalifolium | 0,3 à 1,2 | 500 à 2000 | #8E3B24, #A86A2C | M:myrtillier d'automne | clairières et lisières |
| ronce élégante nue | Rubus spectabilis | 0,8 à 2 | 100 à 600 | #7A4A30 | M:roncier sans feuilles | bords d'eau |

### Herbes et fleurs

| Espèce | Nom latin | Hauteur (m) | Touffes (m)2 | Couvert (%) | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| grande fougère épée | Polystichum munitum | 0,5 à 1,3 | 0,8 | 35 | #3C6A34, #8A6A36 | montagne:mt_fougere_a/b | sous-bois ombragé |
| mousse et sphaigne | Hylocomium, Sphagnum | 0,03 à 0,15 | 0 | 50 | #5C7A34, #8A5A38 | bayou:moss_01 ; M:coussins de mousse | partout au sol et au pied des troncs |
| lichen barbu | Usnea longissima | 0,3 à 1,5 | 0 | 0 | #AEB894 | M:lichen pendant (comme la mousse espagnole, plus clair) | branches basses |
| herbe des grèves jaunie | Leymus mollis | 0,4 à 1 | 3 | 40 | #A8955A | montagne:mt_herbe_seche | haut des grèves |

### Litière et bois mort

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| troncs échoués et blanchis | 3 à 15 | 10 à 40 | #9C968A | montagne:mt_tronc ; bayou:dead_tree_trunk | laisse de mer des grèves |
| troncs moussus à terre | 4 à 20 | 30 à 80 | #4A5A34 | montagne:mt_tronc (mousse forte) | sous-bois |
| aulnes : feuilles brunes en tapis | 0,03 à 0,1 | 8000 à 20000 | #6E4A28 | montagne:mt_feuilles_mortes | bords de ruisseaux |
| champignons | 0,03 à 0,15 | 50 à 300 | #C87838 | montagne:mt_champignon_a/b/c | souches et humus |

### Rochers

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| blocs noirs à algues | 0,5 à 4 | 100 à 400 | #3E4448 | montagne:mt_rocm_a/b/c (assombris) | estran |
| parois verticales striées | 30 à 300 | 1 à 2 | #555C62 | montagne:mt_paroi_a/b/c ; falaises procédurales | murs des fjords |
| galets ronds | 0,05 à 0,3 | 20000 à 60000 | #77746C | montagne:mt_galet | grèves |

### Eau

| Type | Couleur | Voit jusqu a (m) | Profondeur (m) | Mouvement | Rives |
|---|---|---|---|---|---|
| mer de fjord | #0E2E38, vert sombre près des bords | 2 | 5 à 120 | houle amortie 0,1 à 0,3 m, marée d'environ 3 m, taches de vent | varech qui ondule, ligne de marée noire sur la roche |
| cascades et ruisseaux | blanc et #2A5A62 | 1 | 0,1 à 0,8 | chutes de 20 à 200 m, embruns à la base | mousse détrempée, fougères |

### Vent

- **direction** : sud-ouest, canalisé par les bras
- **moyenne (m)s** : 3 à 7
- **rafales (m)s** : 10 à 18
- **selon l heure** : brise de mer l'après-midi, vent catabatique froid la nuit
- **effets** : embruns arrachés aux chutes, lichens qui balancent, rides sur l'eau

### Météo

- **température (°C)** : aube : 0 à 5 ; après-midi : 4 à 9
- **temps (%)** : dégagé : 15 ; nuageux : 20 ; couvert : 30 ; bruine : 20 ; pluie : 10 ; brouillard : 5
- **brume** : bancs au ras de l'eau le matin, nuages accrochés à mi-paroi ; visibilité 200 à 2000 m
- **pluie neige** : bruine fine ; neige mêlée l'hiver au-dessus de 500 m seulement
- **particules** : gouttes sous les arbres, embruns
- **lumière** : lumière froide et basse ; nuit claire : aurore boréale (haut lieu)

### Sons

| Son | Genre | Heures | Portée (m) | Cadence | Fichier |
|---|---|---|---|---|---|
| ressac et clapot sur la roche | localisé | 0-24 | 80 | boucle | M:clapot sur rocher |
| cascade | localisé | 0-24 | 250 | boucle | montagne:mt_chute |
| pluie sur les conifères | fond | selon la météo |  | boucle | synthese:pluie_legere |
| souffle d'orque | ponctuel | 0-24 | 500 | rafales de 3 à 5 quand le groupe passe | M:souffle d'orque |
| grognements de phoques | localisé | 6-20 | 150 | toutes les 15 à 60 s | M:phoques |
| macareux et goélands sur les falaises | localisé | 5-20 | 200 | continu près des colonies | synthese:mouette ; M:macareux |
| cri du pygargue | ponctuel | 8-17 | 300 | toutes les 2 à 6 min | M:pygargue |
| cloche de brume et bois des pontons | localisé | 0-24 (cloche : brouillard) | 150 | cloche toutes les 20 s ; grincements 5 à 30 s | M:cloche de brume, coques et cordages |

### Comportement des bêtes

| Espèce | Nom latin | Classe | Domestique | Effectif | Groupe | Heures | Saison | Habitat | Comportement | Reaction joueur | Sons | Chasse | Dangerosite | Modèle | Liberte de jeu | Espece locale | A verifier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| orque | Orcinus orca | mammifère | non | 1 groupe de 3 à 6 | famille | 0-24 | fin d'automne : présent | bras principaux | surface 3 à 5 souffles, sonde 2 à 5 min ; parcourt 6 km/h | distance (m) : 100 ; type : ignore ; action : barque : passe au large ou longe à 30 m sans agressivité | souffles, claquement de queue | rien | faible | carte:orque ; M:orque animée |  |  |  |
| phoque commun | Phoca vitulina | mammifère | non | 20 à 40 | reposoirs | 6-20 | fin d'automne : présent | rochers plats des bouts de fjord | couché au soleil, plonge à la marée | distance (m) : 30 ; type : fuit ; action : se jette à l'eau, têtes qui ressortent | grognements | peau, huile, prime des pêcheurs | nulle | M:phoque |  |  |  |
| loutre de mer | Enhydra lutris | mammifère | non | 10 à 20 | radeaux de 2 à 8 | 6-19 | fin d'automne : présent | champs d'algues | flotte sur le dos, se toilette | distance (m) : 20 ; type : fuit ; action : plonge, réapparaît plus loin | chocs de pierre sur coquille | interdit depuis 1911 (fourrure) | nulle | bayou:loutre | presque disparue en 1926 (1 000 à 2 000 animaux dans tout le Pacifique Nord vers 1911, chasse interdite) | loutre de rivière, qui pêche aussi en mer |  |
| macareux | Fratercula cirrhata | oiseau | non | 200 à 500 | colonie | 5-20 | fin d'automne : présent | falaises herbues du nord | va-et-vient mer-terrier, plongeons | distance (m) : 10 ; type : fuit ; action : s'envole | grognements sourds | œufs, viande | nulle | carte:macareux ; M:alque (macareux, guillemot) | les colonies sont vides à la fin de l'automne (oiseaux en mer) | guillemot, cormoran pélagique, au large et sur les écueils |  |
| pygargue à tête blanche | Haliaeetus leucocephalus | oiseau | non | 4 à 10 | seul | 8-17 | fin d'automne : présent | cimes mortes au bord de l'eau | perché, pique sur les poissons | distance (m) : 25 ; type : fuit ; action : s'envole lourdement | ricanement grêle | plumes | nulle | bayou:pygargue |  |  |  |
| saumon | Oncorhynchus keta | poisson | non | nuées dans les ruisseaux | bancs | 0-24 | fin d'automne : fin du frai, carcasses sur les grèves | embouchures | remontent et sautent (fin du frai en automne) | distance (m) : 3 ; type : fuit ; action : se dispersent | sauts, éclaboussures | pêche : chair, œufs | nulle | bayou:poisson (teintes à ajouter) |  |  |  |
| grand corbeau | Corvus corax | oiseau | non | 3 à 10 au village | petits groupes | 7-17 | fin d'automne : présent | village et grèves | fouille, appels graves | distance (m) : 10 ; type : fuit ; action : sautille puis vole | croassement grave | rien | nulle | M:corbeau et corneille |  |  |  |
| loutre de rivière | Lontra canadensis | mammifère | non | 2 à 5 familles | famille de 2 à 5 | aube et soir | fin d'automne : présent | grèves et embouchures | glissades, plongeons, poisson mangé sur un rocher | distance (m) : 20 ; type : fuit ; action : têtes dressées, puis plongent | sifflements, gazouillis | fourrure de prix | faible | bayou:loutre |  |  |  |
| otarie de Steller | Eumetopias jubatus | mammifère | non | 10 à 40 | 10 à 30 | 0-24 | fin d'automne : présent | écueils à l'entrée des fjords | se hisse sur les écueils, gueule | distance (m) : 40 ; type : menace ; action : rugit, puis se laisse tomber à l'eau ; si provoque : blessé ou acculé : fait face et peut frapper | rugissements | huile, peau, prime | moyenne | M:phoque (grossi) |  |  |  |
| marsouin | Phocoenoides dalli | mammifère | non | 2 à 8 | 2 à 8 | 6-20 | fin d'automne : présent | bras principaux | accompagne l'étrave | distance (m) : 10 ; type : approche ; action : joue devant la barque | souffle court | rien | nulle | M:dauphin |  |  |  |
| baleine à bosse | Megaptera novaeangliae | mammifère | non | 1 à 3 | seule ou mère et petit | 0-24 | fin d'automne : présent | large des caps | souffle au large, sort la queue, saute rarement | distance (m) : 200 ; type : ignore ; action : indifférente | souffle qui porte à 1 km | rien (baleiniers absents de la zone) | faible | M:baleine |  |  | très chassée à l'époque : rencontre rare |
| ours noir | Ursus americanus | mammifère | non | 0,3 à 1 par km2 | seul, ou mère et deux petits | 6-10 et 16-21 | fin d'automne : derniers saumons avant la tanière | embouchures à saumons | fouille, retourne le bois, grimpe | distance (m) : 50 ; type : menace ; action : se dresse, puis s'éloigne ; si provoque : blessé, acculé ou serré de trop près : attaque | souffle, claquements de mâchoire | viande, graisse, peau | forte | bayou:ours_noir |  |  |  |
| cerf à queue noire | Odocoileus hemionus columbianus | mammifère | non | 5 à 15 par km2 | 1 à 5 | aube et soir | fin d'automne : présent | forêt d'épicéas | broute en lisière | distance (m) : 30 ; type : fuit ; action : bonds | souffle | viande, peau, bois | faible | bayou:cerf (teintes) |  |  |  |
| loup côtier | Canis lupus | mammifère | non | 1 meute | meute de 4 à 6 | aube, soir, nuit | fin d'automne : présent | fond des vallées | file indienne sur la neige, hurle | distance (m) : 120 ; type : fuit ; action : s'arrête, regarde, s'efface ; si provoque : blessé ou acculé : fait face et peut frapper | hurlements en chœur | fourrure, prime de l'époque | moyenne | bayou:coyote (grossi, robe grise) |  |  |  |
| martre d'Amérique | Martes americana | mammifère | non | 0,5 par km2 | seule | aube, soir, nuit | fin d'automne : présent | épicéas | court dans les branches après les écureuils | distance (m) : 15 ; type : fuit ; action : grimpe et observe d'en haut | grognements | fourrure de prix | nulle | bayou:vison (grossi) |  |  |  |
| vison | Neogale vison | mammifère | non | 1 par 500 m de rive | seul | aube, soir, nuit | fin d'automne : présent | laisse de mer | longe la berge, plonge | distance (m) : 10 ; type : fuit ; action : se glisse à l'eau | cris aigus | fourrure de prix | nulle | bayou:vison |  |  |  |
| écureuil de Douglas | Tamiasciurus douglasii | mammifère | non | 1 à 2 par ha | seul | 6-19 | fin d'automne : présent | épicéas | décortique des cônes, proteste | distance (m) : 8 ; type : fuit ; action : grimpe côté opposé | long cri roulé | rien | nulle | bayou:ecureuil |  |  |  |
| guillemot | Uria aalge | oiseau | non | 100 à 400 | colonies | 5-20 | fin d'automne : présent | falaises | alignés sur les vires, plongent | distance (m) : 15 ; type : fuit ; action : envol en file | grondements de colonie | œufs, viande | nulle | M:alque (macareux, guillemot) |  |  |  |
| cormoran | Nannopterum auritum, Urile pelagicus | oiseau | non | 20 à 60 | petits groupes | 6-19 | fin d'automne : présent | écueils, pieux du village | sèche ses ailes ouvertes sur un pieu | distance (m) : 15 ; type : fuit ; action : court sur l'eau puis vole | grognements | rien | nulle | bayou:cormoran |  |  |  |
| goéland à ailes grises | Larus glaucescens | oiseau | non | 100 à 300 | bandes | 5-20 | fin d'automne : présent | village et barques | suit les barques, se dispute les rebuts | distance (m) : 6 ; type : fuit ; action : envol court | rires et miaulements | rien (œufs braconnés) | nulle | animaux:mouette (gris) |  |  |  |
| harles et canard arlequin | Mergus merganser, Histrionicus | oiseau | non | 20 à 50 | petits groupes | 6-19 | fin d'automne : présent | embouchures | plongent dans le courant | distance (m) : 20 ; type : fuit ; action : courent sur l'eau | grognements | viande | nulle | bayou:colvert (teintes) |  |  |  |
| grand héron | Ardea herodias | oiseau | non | 3 à 8 | seul | 6-19 | fin d'automne : présent | fonds de fjord | guette immobile, pique | distance (m) : 16 ; type : fuit ; action : s'envole au ras de l'eau | frahnk rauque | rien | nulle | bayou:heron_guet |  |  |  |
| bernaches du Canada | Branta canadensis | oiseau | non | vols de 30 à 150 | vols en V de 20 à 200 | 5-20 | fin d'automne : présent | vasières, en passage | migrent très haut, se posent au crépuscule | distance (m) : 40 ; type : fuit ; action : envol collectif | cacardements au loin | viande, duvet | nulle | M:oie |  |  |  |
| oies des neiges | Anser caerulescens | oiseau | non | vols hauts de plusieurs centaines | nuées de centaines | 6-19 | fin d'automne : présent | ciel, en passage | migration, tapis blanc sur les vasières | distance (m) : 50 ; type : fuit ; action : se lèvent comme une tempête | vacarme de cris aigus | viande, duvet | nulle | M:oie (blanche) |  |  |  |
| martin-pêcheur d'Amérique | Megaceryle alcyon | oiseau | non | 2 à 4 | seul | 6-19 | fin d'automne : présent | ruisseaux | vol sur place puis plongeon | distance (m) : 15 ; type : fuit ; action : file en crécelle | longue crécelle | rien | nulle | bayou:martin_pecheur |  |  |  |
| geai de Steller | Cyanocitta stelleri | oiseau | non | 2 à 5 par ha | couples | 6-19 | fin d'automne : présent | forêt et village | huppe sombre, imite les rapaces | distance (m) : 8 ; type : fuit ; action : sautille de branche en branche | shaack rauque | rien | nulle | bayou:geai (teintes) |  |  |  |
| roitelets et troglodytes des forêts | Regulus, Troglodytes pacificus | oiseau | non | 3 à 10 par ha | seuls ou couples | 6-19 | fin d'automne : présent | sous-bois | très petits, chant interminable | distance (m) : 5 ; type : fuit ; action : disparaît sous les fougères | cascade de notes | rien | nulle | M:passereau |  |  |  |
| hareng du Pacifique | Clupea pallasii | poisson | non | bancs | nuées | 0-24 | fin d'automne : présent | bras et ponton | boules argentées qui attirent oiseaux et phoques | distance (m) : 3 ; type : fuit ; action : la boule s'ouvre | frémissement | pêche : chair, huile | nulle | bayou:poisson (argenté, petit) |  |  |  |
| flétan et morue du Pacifique | Hippoglossus stenolepis, Gadus macrocephalus | poisson | non | quelques-uns | seuls ou bancs | 0-24 | fin d'automne : présent | fond des fjords | au fond des bras ; au séchoir du village | distance (m) : 0 ; type : ignore ; action : invisible sans ligne | aucun | pêche : chair, huile | nulle | M:poisson plat |  |  |  |
| truite fardée et arc-en-ciel | Oncorhynchus clarkii, O. mykiss | poisson | non | quelques-unes par vasque | bancs lâches | 6-20 | fin d'automne : présent | ruisseaux | face au courant, gobages | distance (m) : 4 ; type : fuit ; action : s'écartent | gobages | pêche : chair | nulle | bayou:poisson (truite) |  |  |  |
| crabe dormeur | Metacarcinus magister | autre | non | 1 à 3 par casier | seuls | 0-24 | fin d'automne : présent | sous le ponton | à marée basse, dans les casiers | distance (m) : 1 ; type : menace ; action : pinces levées | cliquetis | pêche : chair | faible | bayou:crabe (grand) |  |  |  |
| moules | Mytilus | autre | non | bancs | bancs | 0-24 | fin d'automne : présent | rochers de marée | à découvert à marée basse | distance (m) : 0 ; type : ignore ; action : se ferment | petits claquements | récolte : chair, coquilles | nulle | M:bancs de coquillages |  |  |  |
| étoiles de mer et anémones | Pisaster, Anthopleura | autre | non | tapis | tapis | 0-24 | fin d'automne : présent | flaques de marée | dans les flaques de marée | distance (m) : 0 ; type : ignore ; action : se rétractent | aucun | rien | nulle | M:étoile de mer |  |  |  |
| limace banane | Ariolimax columbianus | autre | non | 1 à 10 par ha | seule | temps humide | fin d'automne : présent | litière mouillée | rampe sur la litière | distance (m) : 0 ; type : ignore ; action : aucune | muette | rien | nulle | bayou:escargot (sans coquille) |  |  |  |
| chiens | Canis familiaris | mammifère | oui | 5 à 10 | seuls ou avec quelqu'un | 0-24 | fin d'automne : présent | village des fjords | trottent, dorment à l'ombre | distance (m) : 4 ; type : approche ; action : viennent flairer, aboient | aboiements | rien (animal de compagnie) | faible | animaux:shiba, labrador ; bayou:chien |  |  |  |
| chats | Felis catus | mammifère | oui | 8 à 15 | seuls | 0-24 | fin d'automne : présent | village et séchoirs | dorment, se toilettent, chassent les rats | distance (m) : 3 ; type : fuit ; action : s'éloignent ou se laissent caresser | miaulements, ronronnement | rien (animal de compagnie) | nulle | animaux:chat |  |  |  |
| rat surmulot | Rattus norvegicus | mammifère | non | quelques-uns | seuls ou petits groupes | 19-5 | fin d'automne : présent | séchoirs à poisson | longent les murs, fouillent les sacs | distance (m) : 6 ; type : fuit ; action : filent dans un trou | couinements, grattements | rien (prime de la campagne anti-peste) | faible | M:rat |  |  |  |
| poules et coq | Gallus gallus | oiseau | oui | 20 à 40 | basse-cour | 6-19, rentrées la nuit | fin d'automne : présent | arrière du village | grattent, picorent ; le coq chante à l'aube | distance (m) : 2 ; type : fuit ; action : trottent en caquetant | caquets, cocorico | bête d'un habitant (vol) | nulle | M:poule et coq |  |  |  |
| chèvres | Capra hircus | mammifère | oui | 5 à 10 | seules ou avec chevreau | 7-19 | fin d'automne : présent | pentes au-dessus du village | broutent, grimpent sur les caisses | distance (m) : 3 ; type : approche ; action : bêlent, s'approchent | bêlements | bête d'un habitant | nulle | M:chèvre |  |  |  |
| vaches et veaux | Bos taurus | mammifère | oui | 2 à 6 | troupeaux de 3 à 40 | 6-20 | fin d'automne : présent | petit pré du village | paissent, ruminent couchées | distance (m) : 4 ; type : ignore ; action : regardent passer | meuglements, sonnailles | bête d'un habitant (délit) | faible | M:vache |  |  |  |

### Chemins

- **chemin de terre** : matière : gravier et dalles, rare : entre le village et la route ; couleur : #8A7E70 ; largeur (m) : 3 ; bords : fossé, murets de pierre sèche
- **sentier** : matière : terre noire, racines apparentes, dalles glissantes ; couleur : #806850 ; largeur (m) : 0,9 ; bords : fougères, mousses jusqu'au bord
- **sente** : matière : sente de corniche entre les rochers ; couleur : #8C7860 ; largeur (m) : 0,35 ; bords : bruyères
- **ouvrages** : barque de passeur d'une rive à l'autre (M: barque à clins), passerelles de rondins sur les cascades, marches taillées
- **reperes** : cairns, anneaux de fer scellés aux débarcadères, séchoirs à poisson le long du village

## Villages et fermes

| N° | Nom | Rang | Bloc | X, y | Maisons | Type | Activité |
|---|---|---|---|---|---|---|---|
| V1 | Codfish Steps | hameau | Z10 | 4140, 2660 | 13 | village de pêcheurs à maisons peintes et séchoirs | pêche et séchage de la morue sur claies |
| V2 | Fog Hollow Place | ferme | AE12 | 6590, 1698 | 1 |  |  |
| V3 | Ledge Farm | ferme | AB12 | 5097, 1863 | 1 |  |  |
| V4 | Silver Fox Farm | ferme | AC7 | 5665, 4108 | 1 |  |  |

<details><summary>V1 Codfish Steps</summary>

- **id** : village_fjords
- **emprise** : 190
- **maisons** : 13
- **forme** : etages
- **type** : village de pêcheurs à maisons peintes et séchoirs
- **style** : maisons étagées sur de hauts pieds le long des courbes de niveau, long escalier de bois jusqu'aux pontons
- **matériaux** : planches peintes, toits raides de bardeaux, pieux
- **couleurs** : #A8362A, #F1EDE3, #2F3E4E
- **repère** : nom : le portique de la cloche de brume et le monte-charge à câble ; hauteur (m) : 15
- **activité** : pêche et séchage de la morue sur claies
- **publics** : chapelle, magasin général, séchoirs à poisson, cloche de brume
- **métiers** : pêcheurs, saleuses, charpentier de barques
- **champs** : pommes de terre, potager
- **bêtes** : chèvres, poules
- **communauté** : familles venues des côtes du Nord
- **habitudes** : cuisine : soupe de poisson, pommes de terre au hareng ; musique : harmonium de la chapelle, accordéon ; fete : le retour de la grande pêche ; marche : le bateau du mareyeur, le vendredi
- **odeurs** : poisson qui sèche, goudron, brume salée
- **sons** : cloche de brume, goélands, poulies
- **habitants** : Payées à la saison, les familles doivent leur sel et leurs lignes au magasin.
- **eau** : source
- **poi** : village_fjords

</details>

<details><summary>V2 Fog Hollow Place</summary>

- **id** : f02_02
- **emprise** : 70
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches à toit raide, murets de pierre sèche
- **matériaux** : planches, pierre sèche
- **couleurs** : #A8362A, #F1EDE3
- **publics** : puits
- **métiers** : fermiers, pêcheurs
- **champs** : potager, pommes de terre
- **bêtes** : moutons, chèvres, poules
- **habitants** : Famille de pêcheurs-paysans.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V3 Ledge Farm</summary>

- **id** : f02_01
- **emprise** : 70
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches à toit raide, murets de pierre sèche
- **matériaux** : planches, pierre sèche
- **couleurs** : #A8362A, #F1EDE3
- **publics** : puits
- **métiers** : fermiers, pêcheurs
- **champs** : potager, pommes de terre
- **bêtes** : chèvres, poules, moutons
- **habitants** : Famille de pêcheurs-paysans.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V4 Silver Fox Farm</summary>

- **id** : z02_ferme_renards
- **emprise** : 80
- **maisons** : 1
- **forme** : cour
- **style** : maison basse de bardeaux, cabanettes dans les fougères
- **matériaux** : bardeaux, perches
- **couleurs** : #7E8488, #4E5A4A
- **publics** : séchoir à poisson
- **métiers** : éleveurs de renards
- **champs** : potager
- **bêtes** : renards, poules
- **habitants** : Un couple d'éleveurs, endetté chez le fourreur.
- **statut** : propriétaire
- **eau** : puits
- **poi** : z02_ferme_renards

</details>

## Haut lieu

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| H1 | Sea Veil Falls | AE8 | 6521, 3902 | 60 | Chute de 120 m en deux voiles qui tombe d'une vallée suspendue droit dans la mer, paroi noire ruisselante, mousses et fougères sur les vires, anneau d'embruns à la base. La vallée, creusée moins profond que le fjord par l'ancienne glace, finit en plein vide. | Grondement entendu à 400 m ; goélands dans les embruns, phoques au pied à marée haute ; arc-en-ciel en fin de matinée par temps clair. Aurores certaines nuits dégagées. | précisé |

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | Codfish Steps | Z10 | 4140, 2660 | 190 | Une douzaine de maisons de planches peintes en rouge passé et en blanc, étagées sur la pente sur de hauts pieds, séchoirs à poisson, cloche de brume, et un long escalier de bois doublé d'un câble monte-charge qui descend aux pontons et hangars à barques. Seul versant abrité où la route arrive près de la mer. Repère : le portique de la cloche de brume et le monte-charge à câble. Activité : pêche et séchage de la morue sur claies. Style : maisons étagées sur de hauts pieds le long des courbes de niveau, long escalier de bois jusqu'aux pontons. | Départ des barques à 5 h, femmes aux séchoirs le matin, retour du poisson vers 16 h ; enfants sur les pontons, chiens, corbeaux et goélands ; lampes à pétrole et fumées le soir. Cuisine : soupe de poisson, pommes de terre au hareng ; musique : harmonium de la chapelle, accordéon ; fête : le retour de la grande pêche ; marché : le bateau du mareyeur, le vendredi. | précisé |
| L2 | Cormorant Point Light | AD7 | 6471, 4070 | 45 | Tourelle blanche en bois de 7 m avec lanterne à gaz d'acétylène, cabane aux bouteilles, cloche de brume sous un portique et escalier taillé jusqu'à une petite cale. Le cap commande l'entrée de deux bras. | La lumière bat la nuit toutes les 6 s ; un préposé vient en barque chaque semaine ; cloche par brouillard, cormorans ailes ouvertes le matin. | précisé |
| L3 | Graypass Smokehouse | AB8 | 5191, 3654 | 45 | Long hangar de planches sur pilotis au pied de la paroi, à côté du bac, quai à treuil, grandes cuves de saumure, empilements de barils neufs et pleins, odeur de poisson et de sel. On sale ici le hareng avant qu'un caboteur vienne le charger. | Huit à dix ouvrières et tonneliers de 6 h à 18 h à la saison : maillets sur les cercles, rires, goélands voleurs ; la nuit, une lanterne de gardien. | précisé |
| L4 | Silver Fox Farm | AC7 | 5665, 4108 | 45 | Maison basse de bardeaux, une vingtaine de cabanettes numérotées dans les fougères, auges, séchoir à poisson pour nourrir les bêtes, tour d'observation en perches. L'élevage pour la fourrure, très répandu sur les côtes froides dans les années 1920 ; la presqu'île sert d'enclos. | Un couple d'éleveurs ; repas des renards vers 17 h, glapissements au crépuscule, renards gris-bleu qui filent entre les souches. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Bench Bog | AB12 | 5166, 1951 | 15 | Replat détrempé de 30 m, sphaignes rouges et vertes, flaques noires, pins nains tordus ; la tache claire tranche dans les épicéas. Une cuvette de roche sans écoulement. | Grenouilles le soir, libellules tardives à midi, succion sous les pas. | précisé |
| 2 | Bobcat Crossing | AA12 | 4692, 1503 | 15 | Tronc couché servant de passerelle aux bêtes, griffades sur l'écorce, plumes éparses, empreintes rondes dans le sable mouillé. Une lisière où la lande touche le fourré. | Aube et crépuscule, un lynx traverse et vous regarde une seconde avant de disparaître ; en journée, seuls les geais alertent. | précisé |
| 3 | Boom Pen | AB12 | 5300, 1670 | 15 | Enclos flottant de troncs enchaînés qui retient des dizaines de billes serrées, anneaux de fer, petite cabane de flotteur. On attend le remorqueur dans l'eau calme. | Cormorans et phoques couchés sur les billes ; chocs sourds à la houle. | précisé |
| 4 | Capstan Slip | AB8 | 5358, 3596 | 15 | Chemin de rondins montant de l'eau, cabestan de bois à barres, barque à clins hissée et calée, avirons contre un arbre. Point d'échouage du passeur. | Grincement du cabestan matin et soir ; le reste du temps, clapot. | précisé |
| 5 | Coaster Wreck | AC12 | 5985, 1612 | 15 | Coque rouillée de 30 m couchée dans une anse, cheminée penchée, chaudière à nu à marée basse, varech sur les membrures. Jetée là par un coup de vent, dépouillée de tout ce qui se vendait. | Phoques et loutres autour ; la tôle résonne à la houle. | précisé |
| 6 | Crab Pot Float | Z10 | 4340, 2559 | 15 | Ponton flottant chargé d'une pile de casiers ronds de fer et de filet, bouées de bois peintes, tabouret et couteau à ramender. Le pêcheur répare à l'abri, sous le village. | Un homme ravaude l'après-midi en sifflant ; chats, goélands. | précisé |
| 7 | Eagle Snag | AD9 | 6177, 3398 | 15 | Grand arbre mort décapité, gris clair sur le vert sombre, portant un nid de branches de 2 m. Perchoir avec vue sur les bancs de poissons. | Un ou deux pygargues de 8 h à 17 h, cris grêles, piqué dans l'eau. | précisé |
| 8 | Fish Wheel | Z10 | 4231, 2994 | 15 | Roue de bois à deux paniers grillagés montée sur un radeau à l'embouchure du ru, caisse à côté. Elle cueille le saumon qui vient frayer. | Tourne jour et nuit en grinçant ; saumons qui sautent, un homme vide la caisse à 7 h et 18 h. | précisé |
| 9 | Float House | AC9 | 5831, 3378 | 15 | Maisonnette de planches sur un radeau de cinq troncs énormes, passerelle vers la rive, linge, jardinière de fer-blanc, tuyau fumant. On la remorque d'une anse à l'autre selon le travail. | Un bûcheron et sa famille ; lampe le soir, enfant qui pêche par la fenêtre. | précisé |
| 10 | Forgotten Steam Winch | AC9 | 5588, 3250 | 15 | Chaudière verticale rouillée et tambours à câble sur un traîneau de deux poutres, amarré à une souche, fougères dans le foyer. Trop lourd à redescendre quand le chantier a fermé. | Une loutre ou un vison passe ; gouttes sur la tôle. | précisé |
| 11 | Huckleberry Dummy Engine | Y12 | 3950, 1542 | 22 | Petite locomotive à chaudière verticale sur deux rails tordus, wagonnets à grumes, traverses pourries filant droit entre les souches. Le train de la coupe, laissé là quand le dernier lot fut sorti. | Personne ; une famille de merles-bleus niche dans la cheminée, des crotales se chauffent sur la tôle le matin. | précisé |
| 12 | Log Chute | AB9 | 5012, 3494 | 15 | Rigole de troncs polis qui dévale le versant sur 150 m vers le fjord, graisse noire, éclats d'écorce, crochets à levier laissés en haut. Le plus court chemin du bois vers le remorqueur. | Quand on travaille (8-16 h), un tronc dévale toutes les heures dans un fracas puis une gerbe. | précisé |
| 13 | Northern Lights Rock | AC7 | 5985, 4255 | 15 | Dalle plate dégagée vers le nord, rondins pour s'asseoir, foyer de pierres et caisse à bois sec. Le seul endroit d'où le ciel s'ouvre entre deux parois. | Les nuits claires, deux ou trois silhouettes autour du feu après 21 h ; aurores, hibou. | précisé |
| 14 | Otter Nook | AB9 | 5319, 3174 | 15 | Anse étroite au lit de varech brun flottant, rocher couvert de coquilles brisées, eau claire sur les galets. Les algues calment l'eau et cachent les oursins. | Un radeau de 2 à 8 loutres de mer de 6 h à 19 h, petits coups de pierre sur les coquilles. | précisé |
| 15 | Peeled Cedar | AC12 | 5767, 1823 | 15 | Grand thuya dont une bande d'écorce de 5 m a été levée en ogive, bois clair lissé par les années, bourrelets sur les bords, arbre toujours vivant. Des familles d'un peuple du littoral venaient y prendre la fibre sans le tuer ; on n'y touche pas. | Pic, gouttes dans les branches ; personne. | précisé |
| 16 | Puffin Slope | AD7 | 6426, 4236 | 15 | Pente d'herbe rousse percée de terriers au bord d'une falaise tachée de blanc. Un sol meuble que les prédateurs atteignent mal. | Va-et-vient continu de 5 h à 20 h, becs pleins de petits poissons, grondements sourds sous terre. | précisé |
| 17 | Sandhill Burrows | Y12 | 3649, 1644 | 20 | Butte de sable clair criblée de terriers en demi-lune précédés d'un éventail de déblais, traces de pattes larges. Le seul sol sec et meuble où creuser. | De 9 h à 17 h, des tortues broutent lentement et rentrent si on approche ; des serpents et des grenouilles partagent les terriers. | précisé |
| 18 | Seal Haul-Out | AD9 | 6407, 3481 | 15 | Dalle noire inclinée lustrée par les corps, à l'abri de la houle, laisse de varech autour. Les phoques y montent à mi-marée. | De 20 à 30 phoques de 6 h à 20 h, grognements ; tous à l'eau si l'on approche à 30 m. | précisé |
| 19 | Seven Boxes Corner | Z12 | 4116, 1810 | 8 | Poteau à traverse portant sept boîtes aux lettres dépareillées, banc, bidon à lait et papiers sous un caillou. Le facteur rural ne monte pas jusqu'aux fermes cachées. | Vers 11 h, un facteur en automobile haute sur roues ou à cheval ; des voisins attendent en causant ; ensuite, personne. | précisé |
| 20 | Shimmer Grotto | AD7 | 6247, 4095 | 15 | Arche sombre de 8 m au ras de l'eau, plafond moiré de reflets verts, anémones et étoiles de mer à marée basse. La mer a élargi une faille ; on la devine à la ligne blanche du ressac. | Échos du clapot, gouttes ; pigeons marins qui entrent et sortent. | précisé |
| 21 | Springboard Stumps | AA10 | 4602, 2924 | 15 | Dizaines de souches hautes de 2 m, encochées à mi-hauteur pour les planches des bûcherons, fougères et jeunes arbres sur le dessus. Une coupe à la main d'il y a quinze ans. | Geais bleu sombre, pics ; personne. | précisé |
| 22 | Spruce Smoke Shack | Z11 | 4060, 2439 | 15 | Cabane de planches de 3 x 3 m aux fentes noires de suie, fumée bleue par le faîte, bois d'aulne empilé, saumons rouges pendus visibles par la porte. Construit à l'écart des maisons à cause du feu. | Une vieille femme entretient le feu matin et soir ; odeur portée à 100 m, corbeaux à l'affût. | précisé |
| 23 | Stone of the Missing | Z11 | 4302, 2220 | 15 | Pierre dressée gravée d'une ancre et de dates, petite clôture blanche, bocal de fleurs sèches, face au large. Le village y pense à ses marins sans tombe. | Calme ; une femme y monte parfois vers 17 h, cloche lointaine. | précisé |
| 24 | Tide Ladder | Z11 | 4455, 2431 | 15 | Chiffres blancs peints sur la roche et règle de bois graduée de 4 m, anneaux scellés, ligne noire des hautes eaux. Les patrons de barque lisent le fond avant d'entrer. | Crabes dans les fissures ; l'eau monte et descend de 3 m. | précisé |

## Blocs

<details><summary>72 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux | Eaux |
|---|---|---|---|---|---|
| Y3 | décor | -17 à 1093 | 1 % | campagne 65 %, alpin 35 % | mer 57 % |
| Z3 | décor | -19 à 1105 | 0 % | campagne 61 %, alpin 39 % | mer 56 % |
| AA3 | décor | -36 à 739 | 0 % | campagne 99 % | mer 93 % |
| Y4 | décor | 741 à 1645 | 0 % | alpin 100 % |  |
| Z4 | décor | 786 à 1591 | 0 % | alpin 100 % |  |
| AA4 | décor | -10 à 1308 | 0 % | campagne 48 %, alpin 52 % | mer 13 % |
| AB4 | décor | -29 à 557 | 0 % | campagne 99 % | mer 85 % |
| AE4 | jouable | -20 à 101 | 9 % | campagne 100 % | mer 82 % |
| Y5 | décor | 449 à 1653 | 0 % | alpin 96 % |  |
| Z5 | jouable | 228 à 1469 | 28 % | campagne 71 %, alpin 29 % |  |
| AA5 | jouable | 206 à 1108 | 34 % | campagne 83 %, alpin 17 % |  |
| AB5 | décor | -7 à 1129 | 4 % | campagne 50 %, alpin 50 % | mer 4 % |
| AC5 | décor | -24 à 1048 | 1 % | campagne 81 %, alpin 19 % | mer 54 % |
| Y6 | jouable | 421 à 1315 | 12 % | campagne 30 %, alpin 70 % |  |
| Z6 | jouable | -2 à 571 | 41 % | campagne 100 % | mer 6 % |
| AA6 | jouable | -2 à 464 | 18 % | campagne 100 % | mer 42 % |
| AB6 | jouable | 75 à 1079 | 38 % | campagne 92 %, alpin 8 % |  |
| AC6 | décor | 409 à 1325 | 4 % | campagne 22 %, alpin 76 % |  |
| AD6 | décor | -13 à 1272 | 4 % | campagne 68 %, alpin 32 % | mer 30 % |
| AG6 | décor | -18 à 326 | 5 % | campagne 100 % | mer 68 % |
| Y7 | jouable | 430 à 863 | 53 % | campagne 83 %, alpin 17 % | rivière 4 % |
| Z7 | jouable | 135 à 803 | 41 % | campagne 94 % |  |
| AA7 | jouable | -2 à 444 | 20 % | campagne 47 %, fjords 53 % | mer 42 % |
| AB7 | jouable | -2 à 400 | 31 % | campagne 28 %, fjords 72 % | mer 38 % |
| AC7 | jouable | -2 à 968 | 41 % | fjords 93 % | mer 1 % |
| AD7 | jouable | -2 à 469 | 39 % | campagne 30 %, fjords 70 % | mer 13 % |
| AE7 | jouable | -21 à 434 | 16 % | campagne 54 %, fjords 46 % | mer 58 % |
| AF7 | décor | -23 à 244 | 0 % | campagne 100 % | mer 92 % |
| AG7 | décor | -26 à 327 | 2 % | campagne 100 % | mer 76 % |
| Y8 | jouable | 321 à 851 | 61 % | campagne 88 %, alpin 12 % | rivière 4 % |
| Z8 | jouable | 214 à 675 | 49 % | campagne 37 %, fjords 63 % | rivière 5 % |
| AA8 | jouable | -2 à 579 | 48 % | fjords 100 % |  |
| AB8 | jouable | -2 à 259 | 7 % | fjords 100 % | mer 68 % |
| AC8 | jouable | -2 à 236 | 6 % | fjords 100 % | mer 78 % |
| AD8 | décor | -2 à 208 | 2 % | fjords 100 % | mer 86 % |
| AE8 | jouable | -8 à 241 | 7 % | campagne 10 %, fjords 90 % | mer 71 % |
| AF8 | décor | -19 à 202 | 1 % | campagne 47 %, fjords 53 % | mer 93 % |
| Y9 | jouable | 170 à 850 | 39 % | campagne 53 %, alpin 15 %, fjords 33 % |  |
| Z9 | jouable | -19 à 419 | 55 % | fjords 100 % | mer 1 %, rivière 7 % |
| AA9 | jouable | -2 à 544 | 49 % | fjords 100 % |  |
| AB9 | jouable | -2 à 270 | 7 % | fjords 100 % | mer 64 % |
| AC9 | jouable | -2 à 422 | 32 % | fjords 100 % | mer 19 % |
| AD9 | jouable | -2 à 536 | 46 % | fjords 100 % | mer 1 % |
| AE9 | jouable | -2 à 428 | 34 % | fjords 100 % | mer 26 % |
| AF9 | jouable | -6 à 402 | 24 % | fjords 99 % | mer 38 % |
| AG9 | décor | -28 à 363 | 2 % | campagne 81 %, fjords 19 % | mer 82 % |
| Y10 | jouable | 117 à 703 | 46 % | campagne 39 %, fjords 60 % |  |
| Z10 | jouable | -74 à 311 | 12 % | fjords 100 % | mer 61 %, rivière 1 % |
| AA10 | jouable | -2 à 334 | 28 % | fjords 100 % | mer 28 % |
| AB10 | décor | -2 à 244 | 2 % | fjords 100 % | mer 80 % |
| AC10 | jouable | -2 à 310 | 24 % | fjords 100 % | mer 52 % |
| AD10 | jouable | -2 à 473 | 37 % | fjords 100 % | mer 7 % |
| AE10 | jouable | -2 à 463 | 50 % | fjords 100 % | mer 4 % |
| AF10 | jouable | -2 à 380 | 36 % | fjords 100 % | mer 32 % |
| AG10 | jouable | -19 à 362 | 14 % | campagne 91 %, fjords 9 % | mer 52 % |
| Y11 | jouable | 129 à 600 | 41 % | campagne 31 %, fjords 35 %, pins 34 % |  |
| Z11 | jouable | -2 à 375 | 47 % | fjords 93 %, pins 7 % | mer 3 % |
| AA11 | jouable | -2 à 351 | 17 % | fjords 100 % | mer 50 % |
| AB11 | jouable | -2 à 372 | 20 % | fjords 100 % | mer 52 % |
| AC11 | jouable | -2 à 382 | 15 % | fjords 100 % | mer 54 % |
| AD11 | décor | -2 à 184 | 1 % | fjords 100 % | mer 90 % |
| AE11 | décor | -2 à 173 | 1 % | fjords 100 % | mer 92 % |
| AF11 | décor | -5 à 201 | 2 % | campagne 10 %, fjords 90 % | mer 80 % |
| Y12 | jouable | 55 à 221 | 89 % | pins 100 % |  |
| Z12 | jouable | 69 à 309 | 56 % | fjords 13 %, pins 87 % |  |
| AA12 | jouable | -2 à 369 | 55 % | fjords 90 %, pins 10 % |  |
| AB12 | jouable | -2 à 368 | 37 % | fjords 100 % | mer 28 % |
| AC12 | jouable | -2 à 382 | 27 % | fjords 100 % | mer 36 % |
| AD12 | jouable | -2 à 302 | 42 % | fjords 100 % | mer 19 % |
| AE12 | jouable | -2 à 264 | 34 % | fjords 100 % | mer 25 % |
| AF12 | jouable | -15 à 242 | 8 % | campagne 35 %, fjords 65 % | mer 63 % |
| AG12 | jouable | -17 à 101 | 7 % | campagne 100 % | mer 86 % |

</details>
