# 19. Rive sud

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Rive sud](cartes/19_rive_sud.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m.

## Fiche

| | |
|---|---|
| Rectangle | blocs K25 à AH28, soit 12 x 2 km ; x de -3500 à 8500, y de -6500 à -4500 (mètres de la carte) |
| Surface | 24,0 km², dont 5,2 de terre |
| Altitude | de 0 à 7 m |
| Milieux naturels (sur terre) | campagne 75 %, plage 25 % |
| Chemins | sentier 9,0 km, chemin de terre 7,6 km, rue de village 0,6 km |
| Habitat | 2 hameaux, 10 fermes |
| Points d'intérêt | 24 |
| Contenu dans Unreal | relief et formes provisoires |
| Migration | à faire |
| Fiche | `monde/zones/19_rive_sud/zone.json` |

## Voisines

| Zone | Limite commune |
|---|---|
| [Îles du large](18_iles_du_large.md) | 14,0 km |
| [Route du fleuve](12_route_du_fleuve.md) | 3,5 km |
| [Plages](15_plages.md) | 3,0 km |
| [Delta](11_delta.md) | 2,0 km |
| [Vieux Carré](14_vieux_carre.md) | 2,0 km |
| [Zone industrielle](16_zone_industrielle.md) | 2,0 km |
| [Garden District](13_garden_district.md) | 1,5 km |

## Ambiance

À écrire.

## Villages et fermes

| N° | Nom | Rang | Bloc | X, y | Maisons | Type | Activité |
|---|---|---|---|---|---|---|---|
| V1 | Artichoke Landing | hameau | V26 | 2440, -5080 | 10 | maraîchers italiens et passeurs sur la levée d'en face | maraîchage pour les marchés de la ville, passage du fleuve |
| V2 | Whiteshell Camp | hameau | Z25 | 4340, -4750 | 9 | camp d'ostréiculteurs croates | huîtres : parcs, écaillage, chargement |
| V3 | Bee Martin Farm | ferme | N25 | -1711, -4762 | 1 |  |  |
| V4 | Cushaw Patch Farm | ferme | AD26 | 6054, -5474 | 1 |  |  |
| V5 | Forked Oak Place | ferme | AE26 | 6752, -5426 | 1 |  |  |
| V6 | Leaning Pine Place | ferme | L25 | -2974, -4814 | 1 |  |  |
| V7 | Salt Lick Place | ferme | AC25 | 5598, -4906 | 1 |  |  |
| V8 | Sea Oats Place | ferme | T25 | 1321, -4571 | 1 |  |  |
| V9 | Seven Gums Farm | ferme | AF27 | 7259, -5923 | 1 |  |  |
| V10 | The Tillman Place | ferme | X25 | 3347, -4790 | 1 |  |  |
| V11 | The Two Sisters Place | ferme | R25 | 271, -4728 | 1 |  |  |
| V12 | Tideline Farm | ferme | P25 | -685, -4665 | 1 |  |  |

<details><summary>V1 Artichoke Landing</summary>

- **id** : z00_bourg_du_bac
- **emprise** : 160
- **maisons** : 10
- **forme** : rive
- **type** : maraîchers italiens et passeurs sur la levée d'en face
- **style** : un seul rang de maisons sur la levée, longues planches de légumes derrière, treilles et fours
- **matériaux** : planches peintes, brique pour les fours
- **couleurs** : #D98E4A, #5F7F4A, #B8413A
- **repère** : nom : la cloche et la lanterne du bac ; hauteur (m) : 9
- **activité** : maraîchage pour les marchés de la ville, passage du fleuve
- **publics** : débarcadère du bac, buvette à limonade, forge de marine, four à pain, chapelle
- **métiers** : maraîchers, passeurs, forgeron de marine
- **champs** : potager, potager, artichauts, bananiers
- **bêtes** : mules, poules, chèvres
- **communauté** : familles siciliennes et voisins noirs qui passent l'eau travailler
- **habitudes** : cuisine : pâtes à l'aubergine, pain au sésame, olives ; musique : mandoline, fanfare de procession ; fete : l'autel de la Saint-Joseph, chargé de pains ; marche : départ des charrettes de légumes à 4 h
- **odeurs** : basilic et ail, pain, fleuve
- **sons** : cloche du bac, charrettes, appels en italien
- **habitants** : Terres louées pour la plupart ; les domestiques et dockers noirs traversent à l'aube.
- **eau** : pluie en citerne
- **poi** : z00_bourg_du_bac

</details>

<details><summary>V2 Whiteshell Camp</summary>

- **id** : z15_camp_ecaillers
- **emprise** : 180
- **maisons** : 9
- **forme** : greve
- **type** : camp d'ostréiculteurs croates
- **style** : cabanes sur pieux de deux mètres en ligne sur la grève, table d'écaillage sous un toit, montagnes de coquilles blanches
- **matériaux** : pieux, planches, coquilles
- **couleurs** : #E9EEF0, #2D5F8B, #B33A32
- **repère** : nom : le tertre de coquilles et les mâts des lougres ; hauteur (m) : 9
- **activité** : huîtres : parcs, écaillage, chargement
- **publics** : table d'écaillage, chapelle, citerne
- **métiers** : ostréiculteurs, écailleurs, marins des lougres
- **champs** : potager
- **bêtes** : poules, cochon
- **communauté** : hommes et familles venus de Dalmatie
- **habitudes** : cuisine : huîtres grillées, poisson en sauce, vin fait à la maison ; musique : chœurs d'hommes à plusieurs voix ; fete : le méchoui de Pâques ; marche : le bateau collecteur, à chaque marée
- **odeurs** : huître, chaux de coquilles, sel
- **sons** : écailles qu'on jette, voiles, chœur le soir
- **habitants** : Travail à la part, isolement : on n'arrive qu'en bateau.
- **eau** : pluie en citerne
- **poi** : z15_camp_ecaillers

</details>

<details><summary>V3 Bee Martin Farm</summary>

- **id** : f00_08
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : puits
- **métiers** : fermiers
- **champs** : potager, coton, patates douces
- **bêtes** : vaches, dindes, mules
- **habitants** : Famille noire propriétaire de quelques arpents, payés sur vingt ans ; on y élève aussi les enfants des cousins.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V4 Cushaw Patch Farm</summary>

- **id** : f00_20
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : puits
- **métiers** : fermiers
- **champs** : maïs, pâturage, potager
- **bêtes** : vaches, porcs, mules
- **habitants** : Fermiers blancs aisés ; deux ouvriers agricoles noirs logés derrière la grange.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V5 Forked Oak Place</summary>

- **id** : f00_06
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : abreuvoir sur l'eau
- **métiers** : fermiers
- **champs** : maïs, coton, potager
- **bêtes** : dindes, porcs
- **habitants** : Famille noire de métayers. Métayer : la moitié de la récolte au propriétaire, les semences et le reste à crédit au magasin.
- **statut** : métayer
- **eau** : eau courante voisine

</details>

<details><summary>V6 Leaning Pine Place</summary>

- **id** : f15_03
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : cabane sur pilotis, toit goudronné, clôture de filets
- **matériaux** : bois flotté, toile goudronnée
- **couleurs** : #B7AD98, #3A3A3C
- **publics** : abreuvoir sur l'eau
- **métiers** : pêcheurs, maraîchers
- **champs** : potager, patates douces
- **bêtes** : porcs, poules, chèvres
- **habitants** : Famille immigrée de pêcheurs-jardiniers.
- **statut** : propriétaire
- **eau** : eau courante voisine

</details>

<details><summary>V7 Salt Lick Place</summary>

- **id** : f15_02
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : cabane sur pilotis, toit goudronné, clôture de filets
- **matériaux** : bois flotté, toile goudronnée
- **couleurs** : #B7AD98, #3A3A3C
- **publics** : abreuvoir sur l'eau
- **métiers** : pêcheurs, maraîchers
- **champs** : patates douces, potager
- **bêtes** : poules, porcs
- **habitants** : Famille noire installée sur la grève, qui vend poisson et légumes.
- **statut** : occupant sans titre
- **eau** : eau courante voisine

</details>

<details><summary>V8 Sea Oats Place</summary>

- **id** : f15_01
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : cabane sur pilotis, toit goudronné, clôture de filets
- **matériaux** : bois flotté, toile goudronnée
- **couleurs** : #B7AD98, #3A3A3C
- **publics** : abreuvoir sur l'eau
- **métiers** : pêcheurs, maraîchers
- **champs** : patates douces, potager
- **bêtes** : chèvres, porcs, poules
- **habitants** : Famille noire installée sur la grève, qui vend poisson et légumes.
- **statut** : occupant sans titre
- **eau** : eau courante voisine

</details>

<details><summary>V9 Seven Gums Farm</summary>

- **id** : f00_17
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : puits
- **métiers** : fermiers
- **champs** : maïs, patates douces, potager
- **bêtes** : vaches, porcs, dindes
- **habitants** : Famille noire de fermiers qui loue la terre et possède sa mule.
- **statut** : fermier
- **eau** : puits

</details>

<details><summary>V10 The Tillman Place</summary>

- **id** : f00_09
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : abreuvoir sur l'eau
- **métiers** : fermiers
- **champs** : patates douces, canne, potager
- **bêtes** : poules, porcs, mules
- **habitants** : Famille noire propriétaire de quelques arpents, payés sur vingt ans ; on y élève aussi les enfants des cousins.
- **statut** : propriétaire
- **eau** : eau courante voisine

</details>

<details><summary>V11 The Two Sisters Place</summary>

- **id** : f00_10
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : puits
- **métiers** : fermiers
- **champs** : patates douces, potager, pâturage
- **bêtes** : mules, dindes
- **habitants** : Famille noire propriétaire de quelques arpents, payés sur vingt ans ; on y élève aussi les enfants des cousins.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V12 Tideline Farm</summary>

- **id** : f15_04
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : cabane sur pilotis, toit goudronné, clôture de filets
- **matériaux** : bois flotté, toile goudronnée
- **couleurs** : #B7AD98, #3A3A3C
- **publics** : abreuvoir sur l'eau
- **métiers** : pêcheurs, maraîchers
- **champs** : potager, patates douces
- **bêtes** : poules, porcs, chèvres
- **habitants** : Famille immigrée de pêcheurs-jardiniers.
- **statut** : propriétaire
- **eau** : eau courante voisine

</details>

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | Artichoke Landing | V26 | 2440, -5080 | 160 | Au débarcadère d'en face : quelques maisons de bois, une buvette à limonade, une forge de marine et le banc des voyageurs, avec la ville et ses flèches de l'autre côté de l'eau. Le bac fait vivre l'endroit. Repère : la cloche et la lanterne du bac. Activité : maraîchage pour les marchés de la ville, passage du fleuve. Style : un seul rang de maisons sur la levée, longues planches de légumes derrière, treilles et fours. | Arrivées toutes les demi-heures de 6 h à 22 h : domestiques et dockers à l'aube, charrettes ensuite ; la nuit, lanterne et lumières de la ville sur le fleuve. Cuisine : pâtes à l'aubergine, pain au sésame, olives ; musique : mandoline, fanfare de procession ; fête : l'autel de la Saint-Joseph, chargé de pains ; marché : départ des charrettes de légumes à 4 h. | précisé |
| L2 | The Shrimp Floor | AA25 | 4865, -4685 | 60 | Une vaste estrade de planches sur pieux couverte de crevettes roses au soleil, cabanes de toile autour. Des familles venues d'Asie et d'ailleurs font ce métier sur la côte de Louisiane. | Au grand soleil, des hommes marchent en rond sur les crevettes pour les décortiquer, râteaux, chants ; odeur forte, mouettes en nuée ; bâché à la pluie. | précisé |
| L3 | Two Shores Quarantine | O25 | -1433, -4718 | 75 | Quai à potence, étuve de briques à haute cheminée pour désinfecter les hardes, long pavillon à vérandas moustiquaires, maison du médecin, drapeau jaune. Les navires s'y arrêtaient contre la fièvre avant de remonter vers la ville. | Le jour, un gardien et sa famille, poules dans la cour ; quand un navire accoste, linge dehors et fumée ; la nuit, une lampe au bout du quai. | précisé |
| L4 | Whiteshell Camp | Z25 | 4340, -4750 | 180 | Cabanes sur pilotis, longue table d'écaillage sous un toit, montagne de coquilles blanches, lougres à voile, chemin pavé de coquilles. Les bancs d'huîtres sont devant la porte. Repère : le tertre de coquilles et les mâts des lougres. Activité : huîtres : parcs, écaillage, chargement. Style : cabanes sur pieux de deux mètres en ligne sur la grève, table d'écaillage sous un toit, montagnes de coquilles blanches. | De 5 h à 14 h, cliquetis des couteaux à huîtres et chants ; mouettes sur le tas ; soir, fumée de friture et dominos. Cuisine : huîtres grillées, poisson en sauce, vin fait à la maison ; musique : chœurs d'hommes à plusieurs voix ; fête : le méchoui de Pâques ; marché : le bateau collecteur, à chaque marée. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Beach Cattle Trough | N25 | -1958, -4897 | 25 | Abreuvoir alimenté par une pompe à bras, clôture descendant jusque dans l'eau, bétail maigre couché sur le sable. L'île sert de pâture sans gardien, la mer pour barrière. | À midi, les bêtes debout dans les vagues contre les taons ; aigrettes à leurs pieds ; le soir, retour vers les herbes. | précisé |
| 2 | Buccaneer's Well | Z25 | 4007, -4788 | 12 | Margelle de coquillages cimentés, eau douce à deux mètres sous le sable, seau de bois, palmiers sabals. L'île garde une poche d'eau de pluie sur la mer ; les marins le savent depuis toujours. | Des pêcheurs viennent remplir leurs tonnelets à l'aube ; grenouilles dans le puits ; ratons la nuit. | précisé |
| 3 | Burnt-Out Chimney | P25 | -785, -4955 | 20 | Une haute cheminée de brique seule dans l'herbe, marches qui ne mènent à rien, un rosier retourné à la ronce. Une maison a brûlé ici. | Lézards sur la brique, moqueur au sommet, silence. | précisé |
| 4 | Careening Grid | M25 | -2290, -4974 | 18 | Charpente de poteaux et traverses dans l'eau basse, un lougre posé dessus, coque à demi grattée et repeinte, chaudron de brai. On profite de la marée pour caréner sans grue. | À marée basse, trois hommes grattent et calfatent, maillets sonores ; à marée haute le bateau reflotte. | précisé |
| 5 | Conch Shack | L25 | -2566, -4961 | 14 | Cabane de planches d'un solitaire entourée de murets de coquilles, conques alignées par taille, carillon de verres roulés, barque peinte en bleu. Il vend ses trouvailles aux passants rares. | Le matin, il arpente la laisse de mer avec un sac ; le soir il souffle dans une conque au coucher du soleil. | précisé |
| 6 | Crabbing Pier | Y25 | 3595, -4700 | 25 | Un long ponton branlant, ficelles à crabes nouées aux piquets, épuisette et seau. Toute la ville traverse le dimanche pour pêcher. | Familles le dimanche de 8 h à 17 h ; en semaine un gamin seul et des mouettes. | précisé |
| 7 | Lugger Ways | U25 | 1780, -4900 | 30 | Trois bateaux à huîtres couchés sur des rouleaux, coques à gratter, voiles brunes pliées. L'été on ne pêche guère l'huître : on calfate. | Coups de maillet le matin, pot de brai, chiens ; sieste à midi. | précisé |
| 8 | Marsh Tacky Pen | O25 | -1265, -4860 | 30 | Un enclos de perches, une douzaine de petits chevaux, selles sur la barrière. On mène le bétail dans les prairies mouillées à cheval. | Sifflets à l'aube, galop dans l'eau, forge à 16 h. | précisé |
| 9 | Old Light Stump | L25 | -2802, -4897 | 20 | Base de tour de briques de 8 m, éventrée, escalier en colimaçon interrompu, à présent les pieds dans l'eau. Un ancien feu de l'entrée du fleuve, que les crues et la mer ont rattrapé. | Nids de balbuzard au sommet ; vagues dans la salle basse ; le soir, un promeneur assis sur les blocs. | précisé |
| 10 | Oyster Shell Mountain | T25 | 1495, -4745 | 25 | Un amas blanc d'écailles d'huîtres haut comme une maison, brouette et pelle. On les concasse pour empierrer les routes. | Éblouissant à midi, mouettes, odeur iodée ; craquement sous les roues. | précisé |
| 11 | Reed Wreck | T25 | 1065, -4510 | 25 | Une coque grise posée loin de l'eau, mât brisé, liserons sur le pont. Un ouragan l'a portée là et personne n'a pu la remettre à flot. | Hérons sur le plat-bord, abeilles dans la cale, vent dans les roseaux. | précisé |
| 12 | River Lantern Post | X26 | 3190, -5135 | 15 | Un poteau blanc à lanterne et un panneau de bois au sommet de la berge, petit bidon de pétrole au pied. Les pilotes s'y repèrent ; un riverain l'entretient. | On monte l'allumer au crépuscule ; sirène d'un vapeur, chauves-souris autour du feu. | précisé |
| 13 | Seamen's Chapel | N25 | -1775, -4860 | 25 | Petite chapelle blanche sur piles, ancre devant la porte, maquettes de bateaux à l'intérieur. On y prie avant la saison et pendant les tempêtes. | Une cloche à midi, des femmes le soir ; bénédiction des bateaux aux beaux jours. | précisé |
| 14 | Shell Bed Garden | Q25 | -191, -4743 | 20 | Carrés de melons et de gombos ceints de palissades de feuilles de palmier contre le sel, épouvantail en ciré, citerne. La terre de coquilles donne des légumes précoces. | De 6 h à 10 h, un couple arrose au seau ; chèvre attachée ; lapins au crépuscule. | précisé |
| 15 | Squeaking Sand | N26 | -1862, -5159 | 25 | Large banc de sable fin et très blanc qui grince sous les pas, rides régulières, dollars de sable par centaines, eau peu profonde jusqu'à très loin. | Bécasseaux courant avec la vague ; un homme à râteau cherche des bagues perdues le matin ; raies visibles en eau claire à midi. | précisé |
| 16 | Steeple View Bench | V26 | 2065, -5085 | 15 | Un banc de planches en haut de la berge, d'où l'on voit la cathédrale, les cheminées et les bateaux. C'est le meilleur regard sur la ville. | Un couple au couchant, un vieux le matin ; sirènes, cloches assourdies par l'eau. | précisé |
| 17 | Storm Burying Ground | AC26 | 5590, -5165 | 25 | Des tombes de briques blanchies et des croix de bois sur la seule butte, certaines inclinées, entourées de coquilles. Les ouragans ont rempli ce champ. | Vent, mouettes ; on y vient blanchir les tombes à la belle saison, sans bruit. | précisé |
| 18 | Tarred Seines | R25 | 140, -4695 | 20 | De longs filets bruns sur des perches, une cuve à teindre et une cabane à un volet. On les trempe dans le tanin contre la pourriture. | Une famille ramende assise par terre à 7 h et à 17 h ; fumée de la cuve. | précisé |
| 19 | Trap Point | Q25 | -313, -4839 | 15 | Rangées de perches portant filets et verveux, bac à teinture d'écorce fumant, aiguilles de bois. On y teint et répare les filets à l'abri du courant. | Le matin, deux femmes trempent les filets dans le bain brun ; odeur de tanin ; l'après-midi, seuls les filets qui balancent. | précisé |
| 20 | Wildcat Derrick | X26 | 3285, -5015 | 30 | Une haute charpente de bois noircie, chaudière froide, flaque irisée et cabane d'outils. Des prospecteurs ont foré les marais de la côte et sont partis. | Claquement d'une tôle au vent, aigrettes dans la flaque d'à côté. | précisé |

## Blocs

<details><summary>49 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux | Eaux |
|---|---|---|---|---|---|
| K25 | jouable | -22 à 3 | 13 % | plage 99 % | mer 37 %, fleuve 50 % |
| L25 | jouable | -14 à 6 | 64 % | campagne 22 %, plage 78 % | mer 1 %, fleuve 35 % |
| M25 | jouable | -10 à 7 | 79 % | campagne 44 %, plage 56 % | mer 8 %, fleuve 13 % |
| N25 | jouable | -11 à 7 | 83 % | campagne 49 %, plage 51 % | mer 4 %, fleuve 13 % |
| O25 | jouable | -14 à 7 | 70 % | campagne 67 %, plage 33 % | fleuve 30 % |
| P25 | jouable | -14 à 7 | 78 % | campagne 71 %, plage 29 % | fleuve 22 % |
| Q25 | jouable | -9 à 6 | 81 % | campagne 70 %, plage 30 % | mer 19 % |
| R25 | jouable | -16 à 6 | 56 % | campagne 88 %, plage 12 % | mer 44 % |
| T25 | jouable | -18 à 3 | 48 % | campagne 43 %, plage 57 % | mer 46 %, fleuve 6 % |
| U25 | jouable | -17 à 4 | 29 % | campagne 91 %, plage 9 % | fleuve 71 % |
| V25 | jouable | -17 à -3 | 0 % |  | fleuve 100 % |
| W25 | jouable | -17 à 2 | 9 % | campagne 100 % | fleuve 91 % |
| X25 | jouable | -17 à 5 | 51 % | campagne 92 %, plage 8 % | fleuve 49 % |
| Y25 | jouable | -9 à 5 | 94 % | campagne 87 %, plage 13 % | mer 1 %, fleuve 5 % |
| Z25 | jouable | -11 à 5 | 71 % | campagne 35 %, plage 65 % | mer 29 % |
| AA25 | jouable | -8 à 5 | 88 % | campagne 25 %, plage 75 % | mer 8 %, fleuve 4 % |
| AB25 | jouable | -17 à 6 | 68 % | campagne 61 %, plage 39 % | fleuve 32 % |
| AC25 | jouable | -17 à 4 | 18 % | campagne 42 %, plage 58 % | fleuve 82 % |
| AD25 | jouable | -17 à -3 | 0 % |  | fleuve 100 % |
| AE25 | jouable | -49 à -3 | 0 % |  | mer 23 %, fleuve 77 % |
| AF25 | jouable | -61 à -3 | 0 % |  | mer 66 %, fleuve 34 % |
| L26 | jouable | -13 à 5 | 70 % | campagne 50 %, plage 50 % | mer 30 % |
| M26 | jouable | -17 à 5 | 26 % | campagne 8 %, plage 92 % | mer 74 % |
| N26 | jouable | -19 à 5 | 26 % | campagne 30 %, plage 70 % | mer 74 % |
| O26 | jouable | -18 à 6 | 46 % | campagne 100 % | mer 54 % |
| P26 | jouable | -24 à 5 | 23 % | campagne 100 % | mer 77 % |
| U26 | jouable | -13 à 5 | 74 % | campagne 100 % | mer 25 % |
| V26 | jouable | -6 à 6 | 91 % | campagne 100 % | mer 1 %, fleuve 7 % |
| W26 | jouable | -9 à 6 | 85 % | campagne 100 % | mer 13 %, fleuve 2 % |
| X26 | jouable | -22 à 3 | 26 % | campagne 100 % | mer 74 % |
| Y26 | jouable | -26 à 2 | 14 % | campagne 100 % | mer 86 % |
| AA26 | jouable | -29 à 4 | 11 % | campagne 100 % | mer 89 % |
| AB26 | jouable | -13 à 6 | 76 % | campagne 100 % | mer 24 % |
| AC26 | jouable | -5 à 6 | 99 % | campagne 100 % | fleuve 1 % |
| AD26 | jouable | -17 à 5 | 69 % | campagne 100 % | fleuve 31 % |
| AE26 | jouable | -17 à 4 | 23 % | campagne 100 % | fleuve 77 % |
| AF26 | jouable | -17 à -3 | 0 % |  | fleuve 100 % |
| AG26 | jouable | -56 à -3 | 0 % |  | mer 5 %, fleuve 95 % |
| AH26 | jouable | -69 à -3 | 0 % |  | mer 33 %, fleuve 67 % |
| U27 | jouable | -34 à 2 | 10 % | campagne 100 % | mer 90 % |
| V27 | jouable | -13 à 5 | 68 % | campagne 100 % | mer 32 % |
| W27 | jouable | -20 à 5 | 42 % | campagne 100 % | mer 58 % |
| AC27 | jouable | -28 à 1 | 8 % | campagne 100 % | mer 92 % |
| AD27 | jouable | -23 à 4 | 39 % | campagne 100 % | mer 61 % |
| AE27 | jouable | -5 à 5 | 93 % | campagne 100 % | mer 7 % |
| AF27 | jouable | -13 à 2 | 36 % | campagne 99 % | mer 36 %, fleuve 29 % |
| AG27 | jouable | -34 à -3 | 0 % |  | mer 37 %, fleuve 63 % |
| AH27 | jouable | -52 à -3 | 0 % |  | mer 8 %, fleuve 92 % |
| AE28 | jouable | -33 à 2 | 7 % | campagne 94 %, plage 6 % | mer 93 % |

</details>
