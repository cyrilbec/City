# 13. Garden District

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Garden District](cartes/13_garden_district.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m. Cadre doré : partie détaillée et posée.

## Fiche

| | |
|---|---|
| Rectangle | blocs R21 à T24, soit 1,5 x 2 km ; x de 0 à 1500, y de -4500 à -2500 (mètres de la carte) |
| Surface | 3,0 km², dont 2,0 de terre |
| Altitude | de 0 à 17 m |
| Milieux naturels (sur terre) | campagne 78 %, plage 21 % |
| Chemins | sentier 1,7 km, route 1,6 km, chemin de terre 0,8 km, rue de village 0,7 km |
| Habitat | 1 ferme |
| Points d'intérêt | 17 |
| Contenu dans Unreal | une partie détaillée, le reste provisoire |
| Migration | faite |
| Fiche | `monde/zones/13_garden_district/zone.json` |

## Voisines

| Zone | Limite commune | Fondu (m) | Ce qui change |
|---|---|---|---|
| [Route du fleuve](12_route_du_fleuve.md) | 2,0 km | 500 | maisons plus modestes, village de la levée puis canne |
| [Bayou](10_bayou.md) | 1,5 km |  |  |
| [Rive sud](19_rive_sud.md) | 1,5 km |  |  |
| [Faubourgs](17_faubourgs.md) | 1,0 km |  |  |
| [Vieux Carré](14_vieux_carre.md) | 1,0 km | 500 | avenue St. Charles : commerces de brique, façades au ras du trottoir, moins de jardins ; printemps vers été sans feuillage roux |

## Parties détaillées

### Avenue, manoirs et tramway

- État : posé dans la grande carte
- Emprise : 540 x 265 m, cap -21,827°, centre à (1221, -2895) sur la carte
- Carte d'essai : `/Game/Garden/L_GardenDistrict`
- Fabriqué par : `tools/gd_export.py`, `tools/gd_manoirs.py`, `tools/gd_lieux.py`, `tools/gd_tram.py`
- Données : `unreal/VieuxCarre/Data/garden/vues.json`
- Importé par : `unreal/scripts/garden.py`
- Greffons : `VCGarden`
- Documentation : `docs/GARDEN.md`

## Ambiance

- **Saison** : printemps
- **Plus beau moment** : le printemps, après la pluie
- **Haut lieu** : La voûte de chênes au-dessus du tramway
- **Flore** : magnolias, camélias, azalées, glycines
- **Faune** : colibris, geais bleus, écureuils, chats, moqueur polyglotte, chien tenu ou en jardin, papillon, cardinal rouge, tourterelle triste, merle d'Amérique, hirondelle noire (maisons à martinets), martinet ramoneur, moineau domestique, pigeon biset, chauve-souris du Brésil, chauve-souris brune et rousse, opossum, raton laveur, rat noir, anole vert, couleuvre verte, crapauds, rainettes, lucioles, abeilles et bourdons, papillons de nuit, cigales, moustiques, blattes américaines, termites, escargots, oiseaux en cage (serin, perroquet), chevaux de voiture, mules
- **État de la fiche** : ébauche

### Sol

- **relief** : trottoirs déformés par les racines (bosses de 3 à 10 cm)
- **mouillure** : flaques dans les creux après pluie ; arrosage des jardins le matin
- **transitions** : vers la ville : brique et commerces, façades au ras du trottoir ; vers la route du fleuve : maisons shotgun, entrepôts, champs

*matières*

| Matière | Part (%) | Couleur | Texture | Où |
|---|---|---|---|---|
| trottoir de briques en chevrons | 20 | #9A5A44 | ville:herringbone_brick | avenues, soulevé par les racines |
| pelouse | 40 | #5A9A3E | ville:leafy_grass | jardins et terre-plein |
| chaussée pavée ou de coquilles | 18 | #8A7A70 | ville:cobblestone_floor_08 | rues ; aucun marquage |
| parterres de terre brune | 12 | #4A3628 | bayou:park_dirt | massifs |
| dalles et allées | 10 | #B0A490 | ville:stone_pavers | allées des maisons |

### Arbres

| Espèce | Nom latin | Hauteur (m) | Tronc (cm) | Envergure (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|---|
| chêne de Virginie en voûte | Quercus virginiana | 12 à 18 | 80 à 160 | 18 à 28 | 40 à 70 | #32582A, #4A7032 | bayou:chene5/6 ; gd:chênes taillés | deux rangs au-dessus des voies, voûte fermée |
| magnolia en fleurs | Magnolia grandiflora | 8 à 15 | 30 à 70 |  | 10 à 30 | #2E5A2A, #FAF2E8 | carte:magnolia ; gd:magnolia | jardins, un par maison |
| lilas des Indes | Lagerstroemia indica | 3 à 7 |  |  | 10 à 40 | #5A8A3A, #E85C98 | M:lagerstroemia (écorce lisse marbrée) | bords d'allées (fleurit l'été : en bourgeons au printemps) |
| palmier à chanvre et sabal | Trachycarpus, Sabal palmetto | 3 à 8 |  |  | 3 à 15 | #4A7A34 | ville:palmiers (blender/cours.py) | angles de jardins |

### Arbustes

| Espèce | Nom latin | Hauteur (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|
| camélia | Camellia japonica | 1 à 3 | 80 à 300 | #2E5A2C, #D83A6A, #FAF4F0 | gd:camelia | massifs |
| azalée en pleine floraison | Rhododendron indicum | 0,6 à 1,6 | 150 à 800 | #E64E8C, #FAF6F4, #C83C3C | carte:azalee ; gd:bananier_azalees | bordures de clôtures |
| buis et troène taillés | Buxus, Ligustrum | 0,4 à 1,2 | 100 à 500 | #4A6A30 | M:haie taillée | parterres |
| bananier | Musa x paradisiaca | 2 à 4 | 5 à 30 | #70A036 | ville:SM_banana0-2 | angles abrités |

### Herbes et fleurs

| Espèce | Nom latin | Hauteur (m) | Touffes (m)2 | Couvert (%) | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| glycine sur les grilles et galeries | Wisteria | 2 à 8 | 0,05 | 5 | #9A7AD0 | ville:vegetal_mur (lierre) ; M:glycine en grappes | clôtures et galeries |
| gazon | Cynodon | 0,02 à 0,08 | 80 | 95 | #64A044 | bayou:grass_bermuda_01 | pelouses |
| jasmin étoilé et chèvrefeuille | Trachelospermum, Lonicera | 0,5 à 3 | 0,2 | 5 | #F6F2E4, #E8C868 | M:grimpante à petites fleurs | grilles |
| iris, pensées, bulbes | Iris, Viola | 0,1 à 0,6 | 6 | 10 | #6A50C0, #F0C030 | bayou:iris0-2 ; M:pensées | parterres |

### Litière et bois mort

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| feuilles de chêne (chute de printemps) | 0,02 à 0,06 | 3000 à 12000 | #8A6A34 | montagne:mt_feuilles_mortes | caniveaux et trottoirs |
| pétales de magnolia et d'azalée | 0,02 à 0,1 | 500 à 3000 | #F4E4E8 | M:pétales au sol | sous les massifs |
| grilles de fer, bornes d'attelage, bancs | 0,6 à 1,4 | 20 à 80 | #28282A | gd:gd_abords (existant) | limites de parcelles |

### Rochers

aucun : ville : bordures de granit seulement

### Eau

| Type | Couleur | Voit jusqu a (m) | Profondeur (m) | Mouvement | Rives |
|---|---|---|---|---|---|
| fontaines, miroir d'eau du jardin des Camélias | #3A5A50 | 0,5 | 0,2 à 0,6 | jets, rides | margelle de pierre |

### Vent

- **direction** : sud
- **moyenne (m)s** : 1 à 3
- **rafales (m)s** : 6 à 10
- **selon l heure** : calme le matin, brise l'après-midi
- **effets** : voûte qui bruit, mousse qui balance, pétales en tourbillons

### Météo

- **température (°C)** : aube : 16 à 19 ; après-midi : 24 à 28
- **temps (%)** : dégagé : 35 ; nuageux : 30 ; couvert : 10 ; pluie : 15 ; orage : 5 ; brume : 5
- **brume** : légère brume d'après la pluie, rayons sous la voûte
- **pluie neige** : averses douces de printemps ; feuilles luisantes après (moment du haut lieu)
- **particules** : pollen jaune, pétales
- **lumière** : taches de soleil mouvantes sous les chênes

### Sons

| Son | Genre | Heures | Portée (m) | Cadence | Fichier |
|---|---|---|---|---|---|
| tramway : moteur, roues, cloche | localisé | 6-24 | 200 | un passage toutes les 4 à 8 min | synthese:tramway_passage, tramway_cloche |
| oiseaux des jardins : moqueur, geai, tourterelle | ponctuel | 5-20 | 80 | toutes les 5 à 20 s | synthese:moqueur, tourterelle ; M:geai bleu |
| calèche et mules | ponctuel | 7-22 | 100 | toutes les 2 à 5 min | synthese:caleche_pas, caleche_roues |
| piano et phonographe par les fenêtres | localisé | 10-23 | 30 | airs de 3 min | synthese:musique_piano_bar, solo ; M:phonographe 78 tours |
| fontaine | localisé | 0-24 | 20 | boucle | synthese:fontaine_cour |
| portails, volets, conversations de galerie | ponctuel | 7-23 | 25 | toutes les 20 à 60 s | synthese:porte_bois, volet_bois, conversation_balcon |
| grillons de printemps | fond | 20-5 |  | boucle | synthese:fond_insectes_nuit |

### Comportement des bêtes

| Espèce | Nom latin | Classe | Domestique | Effectif | Groupe | Heures | Saison | Habitat | Comportement | Reaction joueur | Sons | Chasse | Dangerosite | Modèle |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| colibri | Archilochus colubris | oiseau | non | 3 à 10 en vue par rue | seuls | 7-19 | printemps : présent | massifs et grimpantes | vol sur place devant les fleurs | distance (m) : 3 ; type : fuit ; action : s'élance ailleurs | bourdonnement, tchip | rien | nulle | bayou:colibri |
| geai bleu | Cyanocitta cristata | oiseau | non | 2 à 5 par ha | couples | 5-20 | printemps : présent | chênes et grilles | chantent, houspillent les chats | distance (m) : 5 ; type : fuit ; action : change de perchoir | djé djé criard | rien | nulle | M:passereau animé |
| moqueur polyglotte | Mimus polyglottos | oiseau | non | 2 à 4 par ha | couples | 0-24 au printemps | printemps : présent | grilles et magnolias | chante tout un répertoire, attaque les chats | distance (m) : 5 ; type : menace ; action : houspille près du nid | imitations en série | rien (protégé) | nulle | M:passereau |
| écureuil | Sciurus carolinensis | mammifère | non | 3 à 8 par ha | seuls | 7-19 | printemps : présent | chênes et fils | court le long des branches | distance (m) : 6 ; type : fuit ; action : grimpe côté opposé | crécelle, protestations | viande, peau | nulle | bayou:ecureuil |
| chat | Felis catus | mammifère | oui | 2 à 4 par pâté | seuls | 0-24 | printemps : présent | galeries | dort, se toilette | distance (m) : 3 ; type : fuit ; action : lève la tête, se laisse approcher | miaulements, ronronnement | rien (animal de compagnie) | nulle | animaux:chat |
| chien tenu ou en jardin | Canis familiaris | mammifère | oui | 1 à 2 par pâté | - | 7-21 | printemps : présent | jardins | dort, aboie | distance (m) : 6 ; type : approche ; action : vient à la grille | aboiements | rien (animal de compagnie) | faible | animaux:shiba, labrador |
| papillon | Papilio glaucus | insecte | non | 5 à 20 en vue | seuls | 9-18 | printemps : présent | massifs | volettent | distance (m) : 2 ; type : fuit ; action : s'écartent | muets | rien | nulle | bayou:papillon |
| cardinal rouge | Cardinalis cardinalis | oiseau | non | 2 à 4 par ha | couples | 5-20 | printemps : présent | haies | sautille dans les haies | distance (m) : 6 ; type : fuit ; action : vole à l'arbre suivant | sifflets clairs | rien (protégé) | nulle | bayou:cardinal |
| tourterelle triste | Zenaida macroura | oiseau | non | 2 à 6 par ha | couples et bandes | 6-19 | printemps : présent | pelouses | picorent au sol, sifflement des ailes | distance (m) : 6 ; type : fuit ; action : envol sifflant | hou-ou plaintif | viande | nulle | M:moineau et tourterelle |
| merle d'Amérique | Turdus migratorius | oiseau | non | rare | bandes l'hiver, couples l'été | 6-19 | printemps : derniers hivernants | pelouses | court sur la pelouse | distance (m) : 10 ; type : fuit ; action : vol bas | chant flûté | rien (protégé depuis 1918) | nulle | M:passereau |
| hirondelle noire (maisons à martinets) | Progne subis | oiseau | non | 10 à 30 | colonie de 10 à 60 | 6-20 | printemps : présent | nichoirs | vont et viennent aux nichoirs en calebasse | distance (m) : 8 ; type : ignore ; action : continuent | gargouillis sonores | rien | nulle | bayou:hirondelle (noire) |
| martinet ramoneur | Chaetura pelagica | oiseau | non | 50 à 200 | centaines au soir | 6-20 | printemps : présent | cheminées | tourbillonnent puis plongent dans une cheminée | distance (m) : 0 ; type : ignore ; action : indifférents | crépitement aigu | rien | nulle | bayou:hirondelle |
| moineau domestique | Passer domesticus | oiseau | non | 20 à 50 par rue | bandes | 6-19 | printemps : présent | crottin, caniveaux | picorent le crottin, sautillent | distance (m) : 2 ; type : fuit ; action : volettent | pépiements | rien | nulle | M:moineau et tourterelle |
| pigeon biset | Columba livia | oiseau | non | 20 à 60 | bandes | 6-19 | printemps : présent | clochers | picorent, tournent au-dessus des toits | distance (m) : 2 ; type : fuit ; action : envol en groupe | roucoulements, claquements d'ailes | viande (pigeonneaux) | nulle | animaux:pigeon |
| chauve-souris du Brésil | Tadarida brasiliensis | mammifère | non | dizaines au soir | colonies sous les toits | 19-5 | printemps : présent | combles | zigzags autour des lampes | distance (m) : 0 ; type : ignore ; action : indifférentes | petits cris au gîte | rien | nulle | bayou:chauve_souris |
| chauve-souris brune et rousse | Eptesicus fuscus, Lasiurus borealis | mammifère | non | quelques-unes | seules ou petits groupes | crépuscule et nuit | printemps : présent | réverbères | chassent au-dessus de l'eau et des clairières | distance (m) : 0 ; type : ignore ; action : indifférentes | clics à peine audibles | rien | nulle | bayou:chauve_souris |
| opossum | Didelphis virginiana | mammifère | non | 1 par pâté | seul | nuit | printemps : présent | jardins la nuit | trottine, grimpe, fait le mort | distance (m) : 5 ; type : fuit ; action : siffle, puis fait le mort si touché | sifflement | viande (plat du Sud), peau | nulle | bayou:opossum |
| raton laveur | Procyon lotor | mammifère | non | 1 pour 2 pâtés | seul ou mère et jeunes | soir et nuit | printemps : présent | cours | fouille l'eau et les déchets | distance (m) : 8 ; type : fuit ; action : grimpe ou file | chuintements, cris de dispute | viande, fourrure | faible | bayou:raton |
| rat noir | Rattus rattus | mammifère | non | cachés | petits groupes | nuit | printemps : présent | toitures | court sur les fils et les poutres | distance (m) : 5 ; type : fuit ; action : grimpe aux poutres | couinements | rien | faible | M:rat |
| anole vert | Anolis carolinensis | reptile | non | 2 à 5 par jardin | seuls | 8-18 | printemps : présent | grilles et bananiers | gonfle sa gorge rose sur les grilles | distance (m) : 2 ; type : fuit ; action : change de côté du poteau | muet | rien | nulle | bayou:anole |
| couleuvre verte | Thamnophis, Opheodrys, Lampropeltis | reptile | non | rare | seules | 8-18 | printemps : présent | massifs | traversent les chemins | distance (m) : 3 ; type : fuit ; action : filent dans l'herbe | froissement | rien | nulle | bayou:couleuvre |
| crapauds | Anaxyrus | amphibien | non | quelques-uns | seuls, chœurs au printemps | soir et nuit | printemps : présent | sous les lampes | sous les lampes, gobent les insectes | distance (m) : 1 ; type : ignore ; action : se gonfle, urine si saisi | trille continu | rien | nulle | bayou:crapaud |
| rainettes | Hyla, Pseudacris | amphibien | non | chœurs | chœurs | soir et nuit | printemps : chœurs au plus fort | bassins | collées aux feuilles, chantent après la pluie | distance (m) : 2 ; type : ignore ; action : se taisent dans un rayon de 5 m | chœur strident | rien (appâts) | nulle | bayou:rainette |
| lucioles | Photinus, Photuris | insecte | non | dizaines | essaims | 20-23 | printemps : présent | jardins le soir | clignotent au-dessus des fossés | distance (m) : 1 ; type : fuit ; action : s'écartent | muettes | rien | nulle | bayou:lucioles |
| abeilles et bourdons | Apis, Bombus | insecte | non | sur les massifs | essaims et ruches | 9-18 | printemps : présent | jardins | butinent, ruches des fermes | distance (m) : 1 ; type : ignore ; action : piquent si on renverse la ruche | bourdonnement | miel, cire | faible | bayou:abeille |
| papillons de nuit | Saturniidae, Actias luna | insecte | non | aux fenêtres éclairées | autour des lampes | 20-5 | printemps : présent | galeries | cognent les verres de lanterne | distance (m) : 0 ; type : ignore ; action : aucune | froissements | rien | nulle | bayou:lune |
| cigales | Neotibicen, Magicicada | insecte | non | premières | chœurs | 10-19 | printemps : les premières | chênes | invisibles dans les arbres | distance (m) : 3 ; type : fuit ; action : se taisent puis s'envolent | crissement qui enfle | rien | nulle | bayou:cigale |
| moustiques | Aedes, Anopheles, Culex | insecte | non | soir | nuages | soir et aube surtout | printemps : présent | jardins | tournent autour de la tête et des lampes | distance (m) : 0 ; type : attaque ; action : piquent ; la moustiquaire et la fumée les éloignent | zonzon aigu | rien | faible | bayou:moustique (particules) |
| blattes américaines | Periplaneta americana | insecte | non | nombreuses | nombreuses | nuit | printemps : présent | caniveaux chauds | sortent des égouts, parfois volent | distance (m) : 1 ; type : fuit ; action : filent sous les planches | froissement | rien | nulle | M:blatte |
| termites | Reticulitermes | insecte | non | essaim de printemps | essaims de printemps | soir | printemps : présent | réverbères | ailes partout autour des réverbères | distance (m) : 0 ; type : ignore ; action : aucune | crépitement dans le bois | rien | nulle | bayou:ephemere (particules) |
| escargots | Polygyra, Neohelix | autre | non | après la pluie | nombreux après la pluie | temps humide | printemps : présent | allées | sur les troncs et les murs | distance (m) : 0 ; type : ignore ; action : rentre | muets | rien | nulle | bayou:escargot |
| oiseaux en cage (serin, perroquet) | Serinus, Amazona | oiseau | oui | 1 pour 4 maisons | seuls | 6-21 | printemps : présent | galeries | aux fenêtres et aux galeries | distance (m) : 1 ; type : ignore ; action : chantent, le perroquet parle | trilles, cris | rien (animal de compagnie) | nulle | M:passereau (cage) |
| chevaux de voiture | Equus caballus | mammifère | oui | quelques attelages | seuls ou attelés | 6-21 | printemps : présent | rue et remises | au pré, à la barre, au travail | distance (m) : 3 ; type : ignore ; action : tournent les oreilles, s'ébrouent | hennissements, sabots | bête d'un habitant (vol de cheval) | faible | models:cheval_ogarigged |
| mules | Equus asinus x caballus | mammifère | oui | 2 à 6 | seules ou par paires | 6-23 | printemps : présent | livraisons (glace, lait) | tirent charrettes et charrues, attendent tête basse | distance (m) : 3 ; type : ignore ; action : s'ébrouent, tournent la tête | grelots, sabots, braiment | bête d'un habitant | faible | ville:mule |

### Chemins

- **chemin de terre** : matière : rue du quartier : pavés, briques ou coquilles broyées (tient lieu de chemin) ; couleur : #9A8A78 ; largeur (m) : 7 ; bords : banquettes de brique, caniveaux
- **sentier** : matière : allée de brique ou de dalles entre deux jardins ; couleur : #A86C56 ; largeur (m) : 1,2 ; bords : grilles, haies, fougères
- **sente** : matière : passage de service au fond des cours ; couleur : #8A7460 ; largeur (m) : 0,7 ; bords : bananiers
- **ouvrages** : planches d'égout aux carrefours, rails du tramway
- **reperes** : anneaux à chevaux, plaques de rue en carreaux

### Habitants et passants

habitants aisés de la bourgeoisie (quelques familles noires aisées parmi eux), et surtout le personnel qui fait tourner les maisons, en majorité noir : cuisinières, lavandières, jardiniers, chauffeurs, nourrices, qui arrivent en tramway à l'aube et repartent le soir ; livreurs et artisans réputés ; aucun signe de ségrégation, aucune arme ; habits de 1926

## Villages et fermes

| N° | Nom | Rang | Bloc | X, y | Maisons |
|---|---|---|---|---|---|
| V1 | Red Barn Farm | ferme | S24 | 718, -4221 | 1 |

<details><summary>V1 Red Barn Farm</summary>

- **id** : f00_19
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : puits
- **métiers** : fermiers
- **champs** : canne, maïs, potager
- **bêtes** : mules, porcs, dindes
- **habitants** : Maraîchers italiens qui vendent au marché et en ville.
- **statut** : propriétaire
- **eau** : puits

</details>

## Haut lieu

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| H1 | Streetcar Arbor | T21 | 1218, -2890 | 60 | Les chênes du terre-plein se rejoignent au-dessus des deux voies du tramway, devant les grilles et les galeries des manoirs. La voie est venue avec le quartier riche ; elle amène chaque matin ceux qui le font tenir (voûte et tramway déjà construits). | Tramway toutes les 4 à 8 min de 6 h à minuit, nourrices et domestiques le matin, calèches ; second line l'après-midi, bal sous les lampions de 18 h 30 à 23 h 30. | précisé |

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | St. Roseline Cemetery | T21 | 1197, -2848 | 40 | Allées de caveaux blancs et rangées de fours dans un mur de brique, grille de fonte, chênes. Déjà construit dans le Garden District : le sol gorgé d'eau oblige à enterrer en hauteur. | Un gardien de 7 h à 18 h, une famille qui fleurit un caveau ; lézards, oiseaux, pas sur les coquilles. Fermé la nuit. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Belle Cyprière Hotel | T21 | 1128, -2886 | 20 | Grande maison à galeries devenue hôtel, palmiers en caisse, malles sur le perron, bassin de jardin. Déjà construit ; les voyageurs descendent du train et prennent le tramway jusqu'ici. | Chasseur et malles le matin, piano au salon de 18 h à 23 h, grillons du bassin. | précisé |
| 2 | Belvedere Villa | T21 | 1083, -2885 | 15 | Villa claire à tour vitrée, salle de bal derrière de hautes fenêtres. Déjà construite ; du belvédère on guettait les bateaux. | Orchestre répétant le samedi soir, lumières jusqu'à minuit ; de jour, volets clos et geais. | précisé |
| 3 | Camellia Gardens | T21 | 1058, -2845 | 30 | Jardin public : long miroir d'eau, pavillon blanc, parterres et bancs. Déjà construit au nord-ouest du quartier. | Nourrices et enfants le matin, lecteurs à l'après-midi ; colibris, jet d'eau ; désert et parfumé la nuit. | précisé |
| 4 | Camp Meeting Tent | R21 | 380, -2760 | 35 | Une grande tente rapiécée, bancs de planches, sciure et lampes à pétrole. Des prédicateurs ambulants s'installent aux portes de la ville. | Harmonium et chants de 19 h à 23 h ; de jour, toile qui claque et enfants sous les bancs. | précisé |
| 5 | Chez Odalie | T21 | 1280, -2885 | 15 | Café à galerie, tables de marbre sur le trottoir, ardoise du jour et parfum de café à la chicorée. Déjà construit ; la halte des gens de l'avenue près de l'arrêt du tramway. | De 7 h à 19 h : clientes en chapeau cloche, tasses, cloche du tramway, chat sous les chaises. | précisé |
| 6 | City View Swing | S24 | 942, -4180 | 14 | Balançoire de planche à un grand chêne de la berge, troncs échoués en bancs, et de l'autre côté de l'eau, toute la ville avec ses clochers et ses cheminées. La grève la plus proche par le bac. | Au soir, des amoureux et des familles regardent les lumières s'allumer ; sirènes des vapeurs ; cloches au loin. | précisé |
| 7 | Electric Coupe Carriage House | T21 | 1070, -2860 | 12 | Au fond d'une allée, une haute auto vitrée branchée à un coffre de bois, vase à fleur à l'intérieur. Les dames du quartier la préfèrent aux autos à manivelle. | Le chauffeur l'astique à 9 h ; sortie silencieuse l'après-midi, seul le gravier crisse. | précisé |
| 8 | End of the Line | T21 | 1412, -2900 | 15 | Butoir au bout des rails, perche retournée, banc et guérite de bois. Déjà construit : le wattman change de bout ici. | Toutes les 4 à 8 min de 6 h à minuit : cloche, grincement, dossiers qu'on rabat ; à l'aube les gens de maison en descendent, à la nuit ils y attendent. | précisé |
| 9 | Flower Cart | T21 | 1260, -2890 | 10 | Une charrette à bras chargée de seaux de fleurs et de plants, arrêtée devant les grilles. Au printemps les jardins s'achètent à la porte. | Cri chanté de la marchande de 8 h à 12 h ; abeilles sur les seaux. | précisé |
| 10 | Levee Watchman's Shack | T24 | 1166, -4378 | 12 | Guérite de planches sur la berge, échelle de crue peinte, lanterne, pile de sacs et de pelles. On y surveille le fleuve qui menace la ville d'en face. | En crue, jour et nuit, un homme à ciré qui crie les niveaux ; en été bas, il pêche et somnole. | précisé |
| 11 | Longhorns on the Levee | S24 | 580, -4480 | 30 | Un petit troupeau aux longues cornes sur le talus, barrière à bascule et abreuvoir. L'herbe de la digue ne coûte rien. | Cloches et meuglements, vacher à mule au soir. | précisé |
| 12 | Peacock House | T21 | 1382, -2885 | 15 | Manoir à la grille ouvragée, un paon sur la pelouse, salon bleu nuit à arches de brique visible par la porte. Déjà construit sur l'avenue ; tout y brille grâce à une cuisinière, une bonne et un jardinier qui n'y dorment pas tous. | Cri du paon à l'aube et au soir, jardinier dès 6 h, plumeau aux fenêtres le matin, phonographe de 17 h à 22 h pendant que le dîner se sert. | précisé |
| 13 | Pink Lace House | T21 | 1357, -2885 | 15 | Façade rose aux galeries de fonte fine comme une dentelle, glycines et bougainvillées. Déjà construite ; la fonte dit la fortune d'un négociant. | Une dame et sa broderie sur la galerie de 16 h à 19 h ; bourdons dans les grappes. | précisé |
| 14 | Service Gate | T21 | 1370, -2860 | 8 | Au bout d'une allée de brique, un portillon, une marche usée, des seaux, un tablier blanc qui sèche et une bicyclette appuyée. Cuisinières, bonnes et blanchisseuses, presque toutes noires, entrent par ici dans les belles maisons. | Arrivées par le premier tramway à 6 h, départ après la vaisselle du soir avec un panier ; rires bas sur la marche à la pause de 14 h. | précisé |
| 15 | Watermelon Stand | S21 | 925, -2928 | 15 | Un étal sous un chêne au bord de la route, pastèques dans un baquet d'eau, banc et charrette. Les maraîchers vendent aux voyageurs. | De 9 h à 18 h, couteau qui claque, guêpes, chevaux à l'ombre. | précisé |

## Blocs

<details><summary>12 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux | Eaux |
|---|---|---|---|---|---|
| R21 | jouable | 6 à 18 | 100 % | campagne 100 % |  |
| S21 | jouable | 6 à 9 | 100 % | campagne 100 % |  |
| T21 | jouable | 6 à 9 | 100 % | campagne 96 % |  |
| R22 | jouable | 1 à 11 | 100 % | campagne 88 %, plage 12 % |  |
| S22 | jouable | 2 à 6 | 100 % | campagne 81 %, plage 19 % |  |
| T22 | jouable | 3 à 9 | 100 % | campagne 95 % |  |
| R23 | jouable | -17 à 3 | 11 % | plage 100 % | fleuve 89 % |
| S23 | jouable | -17 à 3 | 2 % | plage 100 % | fleuve 98 % |
| T23 | jouable | -17 à 5 | 33 % | campagne 30 %, plage 70 % | fleuve 67 % |
| R24 | jouable | -17 à 6 | 69 % | campagne 58 %, plage 42 % | fleuve 31 % |
| S24 | jouable | -15 à 5 | 79 % | campagne 39 %, plage 61 % | mer 2 %, fleuve 19 % |
| T24 | jouable | -17 à 4 | 21 % | plage 100 % | fleuve 79 % |

</details>
