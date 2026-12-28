# 4. Monts de la Brume

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Monts de la Brume](cartes/04_monts_de_la_brume.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m. Cadre doré : partie détaillée et posée.

## Fiche

| | |
|---|---|
| Rectangle | blocs P9 à X12, soit 4,5 x 2 km ; x de -1000 à 3500, y de 1500 à 3500 (mètres de la carte) |
| Surface | 9,0 km², dont 8,3 de terre |
| Altitude | de 50 à 942 m |
| Milieux naturels (sur terre) | monts 69 %, campagne 13 %, alpin 9 %, pins 7 %, gorges 1 % |
| Chemins | sentier 17,1 km, chemin de terre 5,2 km, route 4,6 km, rue de village 1,0 km |
| Habitat | 1 bourg, 1 hameau, 9 fermes |
| Points d'intérêt | 45 |
| Contenu dans Unreal | une partie détaillée, le reste provisoire |
| Migration | faite |
| Fiche | `monde/zones/04_monts_de_la_brume/zone.json` |

## Voisines

| Zone | Limite commune | Fondu (m) | Ce qui change |
|---|---|---|---|
| [Hautes montagnes](01_hautes_montagnes.md) | 4,5 km | 700 | sapins, alpages, éboulis ; pluie froide puis neige |
| [Grand lac](07_grand_lac.md) | 2,5 km | 600 | collines boisées jusqu'à l'eau ; brume du matin |
| [Gorges](05_gorges.md) | 2,0 km | 500 | la rivière s'encaisse, érables puis genévriers ; soleil plus franc |
| [Pinèdes et tourbières](08_pinedes_et_tourbieres.md) | 2,0 km | 600 | érables et bouleaux puis pins et tourbe rouge ; sol gorgé d'eau |
| [Fjords](02_fjords.md) | 2,0 km |  |  |

## Parties détaillées

### Sentiers, cabane, chute et lac

- État : posé dans la grande carte
- Emprise : 1520 x 960 m, cap -21,8268°, centre à (599, 2720) sur la carte
- Carte d'essai : `/Game/Montagne/L_Montagne`
- Fabriqué par : `tools/montagne_plan.py`, `tools/montagne_batis.py`, `tools/montagne_export.py`, `tools/montagne_vie.py`
- Données : `unreal/VieuxCarre/Data/montagne/vues.json`
- Importé par : `unreal/scripts/montagne.py`
- Greffons : `VCMontagne`
- Documentation : `docs/MONTAGNE.md`

## Ambiance

- **Saison** : automne
- **Plus beau moment** : la fin d'après-midi d'automne
- **Haut lieu** : La chute du Voile et le lac aux Corbeaux
- **Flore** : érables rouges, chênes, bouleaux dorés
- **Faune** : cerfs, dindons sauvages, castors et leurs barrages, faucons, buse à queue rousse, vautour à tête rouge, héron, écureuil gris, truite, ours noir, sanglier échappé de chasse privée, lynx roux, renard gris, renard roux, raton laveur, mouffette rayée, opossum, tamia, marmotte d'Amérique, petit polatouche, lapin à queue blanche, gélinotte huppée, colin de Virginie, geai bleu, grand corbeau, corneille d'Amérique, grand-duc d'Amérique, chouette rayée, grand pic, mésanges, bernaches du Canada, canard colvert, ménopome, salamandres de montagne, crapauds, crotale des bois, serpent à tête cuivrée, couleuvres (rayée, verte, roi), achigan (black-bass), barbue et poisson-chat, écrevisses, monarque, sauterelles, criquets et grillons, guêpes et frelons, abeilles et bourdons, vaches et veaux, cochons, moutons, poules et coq, mules, chevaux de selle et de trait, chiens, chats
- **État de la fiche** : ébauche

### Sol

- **relief** : rochers affleurants, racines, marches naturelles de 10 à 40 cm
- **mouillure** : mouillé 0,3 à 0,6 : feuilles luisantes, flaques sur les sentiers après pluie
- **transitions** : zone déjà construite : docs/MONTAGNE.md fait foi pour le détail ; vers le bas, érables et bouleaux puis pins et tourbe

*matières*

| Matière | Part (%) | Couleur | Texture | Où |
|---|---|---|---|---|
| feuilles mortes rousses et brunes | 45 | #8A5228 | montagne:forest_leaves_02 | sous les feuillus |
| sol forestier à aiguilles | 15 | #5A4632 | montagne:forrest_ground_01 | sous les sapins |
| roche moussue | 15 | #6A705A | montagne:mossy_rock | crêtes, torrent, ressauts |
| pré d'automne | 15 | #9A8A48 | montagne:aerial_grass_rock | autour du lac et du hameau |
| sentier rocailleux | 5 | #8A7660 | montagne:rocky_trail_02 | chemins |
| galets secs | 5 | #9A9488 | montagne:dry_river_pebbles | lit du torrent |

### Arbres

| Espèce | Nom latin | Hauteur (m) | Tronc (cm) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| érable rouge | Acer rubrum | 8 à 18 | 15 à 60 | 100 à 250 | #A8301C, #D86A20, #C89A28 | montagne:mt_feuillu_a, mt_jeune_feuillu | mi-pente, bords du lac |
| chêne | Quercus rubra, Q. alba | 10 à 17 | 20 à 80 | 80 à 200 | #8A4A20, #B07828 | montagne:mt_feuillu_c, mt_feuillu_nu_b | versants sud |
| bouleau jaune et blanc | Betula alleghaniensis, B. papyrifera | 10 à 18 | 10 à 40 | 40 à 150 | #D8A828, #D8D2C4 | montagne:mt_feuillu_b, mt_feuillu_nu | creux frais |
| sapin et épicéa rouge | Abies fraseri, Picea rubens | 8 à 25 | 15 à 60 | 80 à 500 | #2C4A34 | montagne:mt_sapin_a/b/c, mt_jeune_sapin | au-dessus de 300 m, versants nord |
| pin | Pinus strobus | 8 à 22 | 20 à 70 | 20 à 80 | #3E5A40 | montagne:mt_pin, mt_jeune_pin | crêtes sèches |
| arbres nus et chandelles | - | 6 à 17 |  | 20 à 60 | #8A847A | montagne:mt_feuillu_nu, mt_chandelle, mt_loin_nu | crêtes et bord de tourbière |

### Arbustes

| Espèce | Nom latin | Hauteur (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|
| arbustes d'automne | Vaccinium, Hamamelis | 0,4 à 2 | 500 à 1500 | #8A2E1E, #B08A2A, #6A6A30 | montagne:mt_arbuste_a/b | lisières et sous-bois clair |
| kalmia et rhododendron | Kalmia latifolia | 1 à 3 | 50 à 300 | #2E4A2A | M:kalmia persistant | bords du torrent |

### Herbes et fleurs

| Espèce | Nom latin | Hauteur (m) | Touffes (m)2 | Couvert (%) | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| fougère sèche et verte | Dryopteris, Pteridium | 0,3 à 1 | 1,2 | 30 | #9A6A2A, #6A7A34 | montagne:mt_fougere_a/b, mt_litiere_fougere | sous-bois |
| herbe de pré jaunie | Schizachyrium, Danthonia | 0,2 à 0,6 | 8 | 55 | #B09050, #8A8A44 | montagne:mt_herbe_pre, mt_herbe_seche, mt_touffe | clairières |
| fleurs tardives (asters, verge d'or) | Symphyotrichum, Solidago | 0,3 à 0,9 | 0,6 | 8 | #7A5AB0, #D8A81E | montagne:mt_fleurs | prés et talus |
| jonc | Juncus | 0,4 à 1,2 | 2 | 30 | #6A7A34, #C0A05A | montagne:mt_jonc | rives du lac |

### Litière et bois mort

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| tas de feuilles et brindilles | 0,3 à 1 | 200 à 700 | #9A5A28 | montagne:mt_feuilles_mortes | creux et pied des rochers |
| troncs et souches moussus | 1 à 8 | 20 à 60 | #5A5A3A | montagne:mt_tronc, mt_souche, mt_racine | sous-bois |
| branches sèches | 0,5 à 2 | 100 à 300 | #8A7A64 | montagne:mt_branches | sous-bois |
| champignons | 0,02 à 0,2 | 30 à 200 | #A8481E | montagne:mt_champignon_a/b/c | humus et souches |
| feuilles flottantes | 0,05 à 0,1 | 500 à 3000 | #B06A20 | montagne:mt_feuilles_flottantes | remous et rives |

### Rochers

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| blocs moussus | 0,5 à 3 | 30 à 150 | #6A6E5E | montagne:mt_roc_*, mt_bloc | torrent et pentes |
| parois et bancs de roche | 3 à 30 | 2 à 10 | #76706A | montagne:mt_parm_a-d, mt_paroi_a-c | gorge de la chute, crêtes |
| cailloux et galets | 0,1 à 0,5 | 1000 à 6000 | #8E867A | montagne:mt_caillou_a/b/c, mt_galet | lit et sentiers |

### Eau

| Type | Couleur | Voit jusqu a (m) | Profondeur (m) | Mouvement | Rives |
|---|---|---|---|---|---|
| lac aux Corbeaux | #16303A, miroir sombre | 2 | 0,3 à 25 | calme, risées ; brume qui fume à l'aube | joncs, galets, ponton |
| torrent et chute du Voile | clair ambré #6A5232, écume blanche | 1,5 | 0,1 à 1,5 | 1 à 3 m/s, ressauts ; chute de plus de 100 m à embruns permanents | blocs mouillés, mousse |

### Vent

- **direction** : ouest à nord-ouest
- **moyenne (m)s** : 1,5 à 5
- **rafales (m)s** : 8 à 14
- **selon l heure** : calme à l'aube, se lève vers 10 h
- **effets** : pluie de feuilles rousses par rafales, cimes qui ondulent, fumées des cheminées couchées

### Météo

- **température (°C)** : aube : 2 à 8 ; après-midi : 11 à 17
- **temps (%)** : dégagé : 30 ; nuageux : 25 ; couvert : 20 ; bruine : 8 ; pluie : 7 ; brume : 10
- **brume** : nappes dans les vallées de 5 h à 10 h ; visibilité 100 à 800 m dans la nappe, crêtes dégagées au-dessus
- **pluie neige** : pluie froide ; givre rare au matin
- **particules** : feuilles en vol, buée le matin
- **lumière** : soleil bas doré, ombres bleues, lointains en crêtes bleutées

### Sons

| Son | Genre | Heures | Portée (m) | Cadence | Fichier |
|---|---|---|---|---|---|
| forêt d'automne : feuillage sec | fond | 0-24 |  | boucle selon le vent | synthese:fond_feuillage ; montagne:mt_vent |
| torrent | localisé | 0-24 | 80 | boucle | montagne:mt_torrent |
| chute | localisé | 0-24 | 400 | boucle | montagne:mt_chute |
| roue du moulin | localisé | 0-24 | 40 | boucle | montagne:mt_roue |
| feu et cheminées | localisé | 17-8 | 15 | boucle | montagne:mt_feu |
| corbeaux | ponctuel | 7-18 | 300 | toutes les 30 à 120 s | M:croassements |
| dindons qui glougloutent | ponctuel | 6-10 et 16-19 | 120 | toutes les 1 à 3 min | M:dindon |
| chouette rayée | ponctuel | 19-5 | 300 | toutes les 1 à 4 min | bayou:bayou_chouette_1 |
| pas dans les feuilles mortes | ponctuel | 0-24 | 12 | à chaque pas | pas_tinyworlds (feuilles) |

### Comportement des bêtes

| Espèce | Nom latin | Classe | Domestique | Effectif | Groupe | Heures | Saison | Habitat | Comportement | Reaction joueur | Sons | Chasse | Dangerosite | Modèle | A verifier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cerf de Virginie | Odocoileus virginianus | mammifère | non | 8 à 20 par km2 | biches en groupe de 2 à 5, mâle seul | aube et soir | automne : rut : les mâles brament peu mais se battent et frottent les arbres | clairières, lac | broutent, boivent | distance (m) : 22 ; type : fuit ; action : queue blanche levée, bonds et disparition sous bois | souffle d'alarme | viande, peau, bois | faible | bayou:cerf, biche (déjà dans la zone) | très raréfié dans les Appalaches en 1926 : densité de jeu plus forte que la réalité |
| dindon sauvage | Meleagris gallopavo | oiseau | non | 5 à 15 par km2 | bandes de 6 à 20 | 6-18, perchés la nuit | automne : en bandes sous les chênes | litière | grattent les feuilles en avançant | distance (m) : 15 ; type : fuit ; action : courent, puis vol court | glouglou, appels | viande, plumes | nulle | bayou:dindon | raréfié par la chasse dans les années 1920 |
| castor | Castor canadensis | mammifère | non | 1 famille par 500 m de rive calme | famille | soir, nuit, aube | automne : fait ses réserves de branches et rehausse le barrage | anse du lac | nage, tire des branches, claque la queue | distance (m) : 25 ; type : fuit ; action : claque l'eau et plonge | claquement de queue, grignotement | fourrure, viande | nulle | M:castor | très raréfié dans les Appalaches en 1926 |
| faucon pèlerin | Falco peregrinus | oiseau | non | 1 à 2 couples | seuls | 9-17 | automne : présent | crêtes rocheuses | planent, piquent | type : menace ; action : indifférents | cris saccadés | plumes | faible | bayou:buse (faucon, teintes) |  |
| buse à queue rousse | Buteo jamaicensis | oiseau | non | 2 à 4 en vue | seule | 9-17 | automne : présent | crêtes et clairières | plane, se perche en lisière | distance (m) : 20 ; type : fuit ; action : plane plus loin | cri descendant | plumes | nulle | bayou:buse |  |
| vautour à tête rouge | Cathartes aura | oiseau | non | 3 à 8 | en ronde | 10-17 | automne : présent | ascendances | cercles lents | type : fuit ; action : indifférents | souffle, grognements | rien | nulle | bayou:vautour |  |
| héron | Ardea herodias | oiseau | non | 1 à 3 | seul | 6-19 | automne : présent | rives du lac | guette immobile | distance (m) : 14 ; type : fuit ; action : s'envole au ras de l'eau | frahnk rauque | rien | nulle | bayou:heron_guet |  |
| écureuil gris | Sciurus carolinensis | mammifère | non | 3 à 8 par ha | seul | 7-18 | automne : présent | chênes | enterre des glands | distance (m) : 8 ; type : fuit ; action : grimpe | crécelle, protestations | viande, peau | nulle | bayou:ecureuil |  |
| truite | Salvelinus fontinalis | poisson | non | quelques-unes par vasque | bancs lâches | 6-20 | automne : présent | vasques | gobages, sauts | distance (m) : 4 ; type : fuit ; action : filent sous les blocs | gobages | pêche : chair | nulle | bayou:poisson (réduit) |  |
| ours noir | Ursus americanus | mammifère | non | 0,2 à 0,5 par km2 | seul, ou mère et deux petits | 6-10 et 16-21 | automne : s'engraisse de glands avant la tanière | chênes à glands | fouille, retourne le bois, grimpe | distance (m) : 50 ; type : menace ; action : se dresse, puis s'éloigne ; si provoque : blessé, acculé ou serré de trop près : attaque | souffle, claquements de mâchoire | viande, graisse, peau | forte | bayou:ours_noir |  |
| sanglier échappé de chasse privée | Sus scrofa | mammifère | non | une petite bande | seul ou petite bande | aube, soir, nuit | automne : présent | chênaie reculée | retourne la litière sous les chênes | distance (m) : 30 ; type : menace ; action : souffle puis fuit ; si provoque : blessé ou acculé : fait face et peut frapper | grognements | viande, peau, défenses | moyenne | bayou:sanglier | sangliers d'Europe échappés de Hooper Bald (Caroline du Nord, introduits en 1912) : locaux seulement dans un coin des Appalaches |
| lynx roux | Lynx rufus | mammifère | non | 0,2 à 0,4 par km2 | seul | aube, soir, nuit | automne : présent | corniches et taillis | traverse un chemin, guette | distance (m) : 30 ; type : fuit ; action : disparaît sans bruit | feulement, cri la nuit | fourrure | faible | bayou:lynx_roux |  |
| renard gris | Urocyon cinereoargenteus | mammifère | non | 0,5 par km2 | seul | crépuscule et nuit | automne : présent | bois | grimpe aux arbres penchés | distance (m) : 25 ; type : fuit ; action : file sous les ronces | aboiement rauque | fourrure | nulle | bayou:renard |  |
| renard roux | Vulpes vulpes | mammifère | non | 0,3 par km2 | seul | aube et soir | automne : présent | prés du hameau | trotte, saute le museau sur les campagnols | distance (m) : 30 ; type : fuit ; action : s'arrête, fixe, file | glapissement | fourrure | nulle | bayou:renard (robe rousse) |  |
| raton laveur | Procyon lotor | mammifère | non | 3 à 8 par km2 | seul ou mère et jeunes | soir et nuit | automne : présent | ruisseaux et poulaillers | fouille l'eau et les déchets | distance (m) : 8 ; type : fuit ; action : grimpe ou file | chuintements, cris de dispute | viande, fourrure | faible | bayou:raton |  |
| mouffette rayée | Mephitis mephitis | mammifère | non | 2 à 5 par km2 | seule | crépuscule et nuit | automne : présent | abords des fermes | marche sans hâte, queue en panache | distance (m) : 6 ; type : menace ; action : tape des pattes, lève la queue, asperge | tapements de pattes | fourrure (bas prix) | faible | bayou:mouffette |  |
| opossum | Didelphis virginiana | mammifère | non | 3 à 8 par km2 | seul | nuit | automne : présent | bois et granges | trottine, grimpe, fait le mort | distance (m) : 5 ; type : fuit ; action : siffle, puis fait le mort si touché | sifflement | viande (plat du Sud), peau | nulle | bayou:opossum |  |
| tamia | Tamias striatus, Neotamias | mammifère | non | 5 à 15 par ha | seul | 7-18 | automne : présent | murets et souches | joues pleines, queue dressée | distance (m) : 4 ; type : approche ; action : vient près des sacs, file au geste | tchip répété | rien | nulle | bayou:ecureuil (petit, rayé) |  |
| marmotte d'Amérique | Marmota monax | mammifère | non | 1 à 2 par ha de pré | seule | 7-19 | automne : grasse, proche d'hiberner | talus des prés | broute au bord du terrier, engraisse avant l'hiver | distance (m) : 20 ; type : fuit ; action : court au terrier | sifflet court | viande, peau | nulle | M:marmotte |  |
| petit polatouche | Glaucomys volans | mammifère | non | 2 à 6 par ha | seul | nuit | automne : présent | vieux chênes | plane de tronc en tronc sur 10 à 30 m | distance (m) : 8 ; type : fuit ; action : remonte derrière le tronc | petits cris | rien | nulle | M:écureuil volant |  |
| lapin à queue blanche | Sylvilagus floridanus | mammifère | non | 10 à 30 par km2 | seul | aube et soir | automne : présent | ronciers | broute en lisière | distance (m) : 8 ; type : fuit ; action : zigzags, touffe blanche | cri si pris | viande, peau | nulle | bayou:lapin |  |
| gélinotte huppée | Bonasa umbellus | oiseau | non | 3 à 8 par km2 | seule | 6-19 | automne : présent | sous-bois de laurier | tambourine des ailes sur un tronc | distance (m) : 10 ; type : fuit ; action : explose des feuilles | tambourinement sourd | viande, plumes | nulle | M:gallinacé sauvage |  |
| colin de Virginie | Colinus virginianus | oiseau | non | 1 compagnie par champ | compagnie de 8 à 20 | 6-19 | automne : présent | champs du hameau | court en file, se rassemble en appelant | distance (m) : 7 ; type : fuit ; action : envol en éventail | bob-white sifflé | viande | nulle | M:gallinacé sauvage |  |
| geai bleu | Cyanocitta cristata | oiseau | non | 2 à 5 par ha | couples | 5-20 | automne : présent | chênes | chante, houspille les chats | distance (m) : 6 ; type : fuit ; action : change de perchoir | djé djé criard | rien | nulle | bayou:geai |  |
| grand corbeau | Corvus corax | oiseau | non | 2 à 6 en vue | couples ou petits groupes | 7-18 | automne : présent | parois | acrobaties dans le vent, fouille | distance (m) : 15 ; type : fuit ; action : s'envole en croassant | croassement grave | rien | nulle | M:corbeau et corneille |  |
| corneille d'Amérique | Corvus brachyrhynchos | oiseau | non | 10 à 40 | bandes de 5 à 50 | 6-19 | automne : présent | champs | glane dans les champs, houspille les rapaces | distance (m) : 30 ; type : fuit ; action : envol bruyant | croâ répétés | rien (nuisible) | nulle | M:corbeau et corneille |  |
| grand-duc d'Amérique | Bubo virginianus | oiseau | non | quelques couples | seul | crépuscule et nuit | automne : présent | bois profonds | perché en silhouette à aigrettes | distance (m) : 20 ; type : fuit ; action : s'envole bas | hou grave | plumes | faible | bayou:chouette (aigrettes) |  |
| chouette rayée | Strix varia | oiseau | non | 0,5 couple par km2 | seule ou couple | 20-5 | automne : présent | fond de vallée | guette au-dessus de l'eau | distance (m) : 15 ; type : fuit ; action : vole à l'arbre suivant | huit hou rythmés | rien | nulle | bayou:chouette |  |
| grand pic | Dryocopus pileatus | oiseau | non | 1 à 2 en vue | seul ou couple | 6-18 | automne : présent | chicots | frappe les chicots, vol onduleux | distance (m) : 20 ; type : fuit ; action : change de tronc | tambour puissant, ricanement | rien | nulle | bayou:pic |  |
| mésanges | Poecile | oiseau | non | 5 à 20 par ha | bandes mêlées | 7-17 | automne : présent | partout | inspectent les branches | distance (m) : 3 ; type : ignore ; action : continuent à un pas | tsi-dî-dî | rien | nulle | M:passereau |  |
| bernaches du Canada | Branta canadensis | oiseau | non | vols de 20 à 80 | vols en V de 20 à 200 | 5-20 | automne : présent | lac, en migration | migrent très haut, se posent au crépuscule | distance (m) : 40 ; type : fuit ; action : envol collectif | cacardements au loin | viande, duvet | nulle | M:oie |  |
| canard colvert | Anas platyrhynchos | oiseau | non | 20 à 50 | bandes de 3 à 15 | 6-19 | automne : présent | anses du lac | barbotent, basculent | distance (m) : 15 ; type : fuit ; action : envol bruyant à 8 m | coin-coin | viande, plumes | nulle | bayou:colvert |  |
| ménopome | Cryptobranchus alleganiensis | amphibien | non | quelques-uns | seul | nuit | automne : présent | torrent | grande salamandre plate des torrents | distance (m) : 3 ; type : fuit ; action : sous la dalle | muet | rien (pris à la ligne) | nulle | bayou:salamandre (géante, plate) | découverte à la lanterne |
| salamandres de montagne | Plethodon, Desmognathus, Dicamptodon | amphibien | non | 50 à 300 par ha | seules | nuit et pluie | automne : présent | ruisseaux et litière (les Appalaches en sont la capitale) | sous les souches et les pierres du ruisseau | distance (m) : 1 ; type : fuit ; action : se glisse sous la pierre | muettes | rien | nulle | bayou:salamandre |  |
| crapauds | Anaxyrus | amphibien | non | quelques-uns | seuls, chœurs au printemps | soir et nuit | automne : présent | jardins | sous les lampes, gobent les insectes | distance (m) : 1 ; type : ignore ; action : se gonfle, urine si saisi | trille continu | rien | nulle | bayou:crapaud |  |
| crotale des bois | Crotalus horridus | reptile | non | rare | seul, tanière commune en automne | 9-17 | automne : rejoint la tanière d'hiver | éboulis au soleil | immobile contre un tronc | distance (m) : 4 ; type : menace ; action : sonne tard ; si provoque : blessé, acculé ou serré de trop près : attaque | crécelle | peau, sonnette | forte | M:serpent venimeux (dériver de bayou:serpent) |  |
| serpent à tête cuivrée | Agkistrodon contortrix | reptile | non | rare | seul | soir | automne : présent | feuilles mortes | invisible dans les feuilles mortes | distance (m) : 2 ; type : menace ; action : se fige, mord si on marche dessus ; si provoque : blessé ou acculé : fait face et peut frapper | queue qui vibre dans les feuilles | peau | moyenne | bayou:serpent (cuivré) |  |
| couleuvres (rayée, verte, roi) | Thamnophis, Opheodrys, Lampropeltis | reptile | non | 1 à 3 par ha | seules | 8-18 | automne : présent | murets | traversent les chemins | distance (m) : 3 ; type : fuit ; action : filent dans l'herbe | froissement | rien | nulle | bayou:couleuvre |  |
| achigan (black-bass) | Micropterus | poisson | non | quelques-uns | seuls | 6-20 | automne : présent | lac | chasse sous les souches, saute | distance (m) : 3 ; type : fuit ; action : file | sauts | pêche : chair | nulle | bayou:crapet (allongé) |  |
| barbue et poisson-chat | Ictalurus, Ameiurus, Pylodictis | poisson | non | quelques-unes | seuls | nuit | automne : présent | lac, la nuit | au fond, parfois énorme dans le fleuve | distance (m) : 2 ; type : fuit ; action : se renvasent | clapot | pêche : chair | faible | bayou:poisson_chat |  |
| écrevisses | Procambarus, Cambarus, Pacifastacus | autre | non | 1 à 5 par m de rive | colonies | soir et nuit | automne : présent | ruisseaux | cheminées de boue dans les fossés | distance (m) : 1 ; type : menace ; action : pinces levées puis recul | clapotis | pêche : chair (cuisses d'un repas louisianais) | nulle | bayou:ecrevisse |  |
| monarque | Danaus plexippus | insecte | non | passage de dizaines | essaims | 9-18 | automne : en migration vers le sud | prés et asters | se rassemblent sur les arbres | distance (m) : 3 ; type : fuit ; action : s'envolent en nuage | froissement de milliers d'ailes | rien | nulle | bayou:monarque |  |
| sauterelles, criquets et grillons | Acrididae, Gryllidae | insecte | non | chœurs | innombrables | 0-24 | automne : présent | prés, la nuit | jaillissent devant les pas | distance (m) : 1 ; type : fuit ; action : sautent | stridulations | appât de pêche | nulle | bayou:criquet, sauterelle |  |
| guêpes et frelons | Polistes, Vespula | insecte | non | quelques nids | nids | 9-18 | automne : présent | granges | nids de papier sous les toits | distance (m) : 1 ; type : menace ; action : attaquent si on touche le nid ; si provoque : blessé ou acculé : fait face et peut frapper | vrombissement | rien | moyenne | bayou:guepe |  |
| abeilles et bourdons | Apis, Bombus | insecte | non | 4 à 12 ruches | essaims et ruches | 9-18 | automne : présent | hameau et ferme au sirop | butinent, ruches des fermes | distance (m) : 1 ; type : ignore ; action : piquent si on renverse la ruche | bourdonnement | miel, cire | faible | bayou:abeille |  |
| vaches et veaux | Bos taurus | mammifère | oui | 5 à 15 | troupeaux de 3 à 40 | 6-20 | automne : présent | prés du hameau | paissent, ruminent couchées | distance (m) : 4 ; type : ignore ; action : regardent passer | meuglements, sonnailles | bête d'un habitant (délit) | faible | M:vache |  |
| cochons | Sus domesticus | mammifère | oui | 10 à 30 | 2 à 20 | 0-24 | automne : présent | en liberté dans la chênaie (glandée) | se vautrent ; en liberté au bois avec l'oreille marquée | distance (m) : 4 ; type : ignore ; action : grognent, se poussent | grognements, cris | bête d'un habitant (marque à l'oreille) | faible | M:cochon (dériver de bayou:sanglier) |  |
| moutons | Ovis aries | mammifère | oui | 20 à 40 | troupeau de 30 à 300 | 6-20 | automne : présent | pré d'altitude | paissent serrés, chien et berger | distance (m) : 8 ; type : fuit ; action : le troupeau s'écarte | bêlements, sonnailles | bête d'un habitant | nulle | M:mouton |  |
| poules et coq | Gallus gallus | oiseau | oui | 30 à 60 | basse-cour | 6-19, rentrées la nuit | automne : présent | cours | grattent, picorent ; le coq chante à l'aube | distance (m) : 2 ; type : fuit ; action : trottent en caquetant | caquets, cocorico | bête d'un habitant (vol) | nulle | M:poule et coq |  |
| mules | Equus asinus x caballus | mammifère | oui | 4 à 8 | seules ou par paires | 6-23 | automne : présent | hameau et moulin | tirent charrettes et charrues, attendent tête basse | distance (m) : 3 ; type : ignore ; action : s'ébrouent, tournent la tête | grelots, sabots, braiment | bête d'un habitant | faible | ville:mule |  |
| chevaux de selle et de trait | Equus caballus | mammifère | oui | 3 à 6 | seuls ou attelés | 6-21 | automne : présent | écuries | au pré, à la barre, au travail | distance (m) : 3 ; type : ignore ; action : tournent les oreilles, s'ébrouent | hennissements, sabots | bête d'un habitant (vol de cheval) | faible | models:cheval_ogarigged |  |
| chiens | Canis familiaris | mammifère | oui | 4 à 8 | seuls ou avec quelqu'un | 0-24 | automne : présent | chiens de chasse du hameau | courent l'écureuil et le raton, dorment sous les galeries | distance (m) : 4 ; type : approche ; action : viennent flairer, aboient | aboiements | rien (animal de compagnie) | faible | animaux:shiba, labrador ; bayou:chien |  |
| chats | Felis catus | mammifère | oui | 5 à 10 | seuls | 0-24 | automne : présent | moulin et granges | dorment, se toilettent, chassent les rats | distance (m) : 3 ; type : fuit ; action : s'éloignent ou se laissent caresser | miaulements, ronronnement | rien (animal de compagnie) | nulle | animaux:chat |  |

### Chemins

- **chemin de terre** : matière : terre battue et pierre, bande d'herbe au milieu ; couleur : #96704E ; largeur (m) : 3 ; bords : fossé, talus moussu, lierre
- **sentier** : matière : terre brune et racines ; dalles de schiste aux raidillons ; couleur : #96704E ; largeur (m) : 0,9 ; bords : fougères, myrtilles, mousse
- **sente** : matière : coulée dans la fougère ; couleur : #86684A ; largeur (m) : 0,35 ; bords : fougères jusqu'à la taille
- **ouvrages** : pont de bois à garde-corps (modèle des Monts déjà construit), gué de grosses pierres, lacets sur les pentes
- **reperes** : croix de chemin et bornes moussues, piles de bûches, poteau indicateur à planchettes

## Villages et fermes

| N° | Nom | Rang | Bloc | X, y | Maisons | Type | Activité |
|---|---|---|---|---|---|---|---|
| V1 | Fiddler's Mill | bourg | V12 | 2074, 1618 | 36 | bourg-moulin appalachien | mouture, pressage du sorgho et commerce des peaux |
| V2 | Lakehead Forge | hameau | T11 | 1375, 2074 | 9 | hameau de montagne au bout du lac | forge, halte des charrettes et des barques |
| V3 | Black Walnut Farm | ferme | R10 | 317, 2543 | 1 |  |  |
| V4 | Broadaxe Farm | ferme | U11 | 1700, 2439 | 1 |  |  |
| V5 | Cold Spring Farm | ferme | Q12 | -330, 1748 | 1 |  |  |
| V6 | Crabapple Place | ferme | P10 | -507, 2584 | 1 |  |  |
| V7 | Fern Hollow Place | ferme | V12 | 2499, 1922 | 1 |  |  |
| V8 | Lowmist Farm | ferme | S12 | 690, 1774 | 1 |  |  |
| V9 | Mossy Rock Place | ferme | T12 | 1123, 1678 | 1 |  |  |
| V10 | Rosin Farm | ferme | X12 | 3334, 1621 | 1 |  |  |
| V11 | The Syrup Place | ferme | U10 | 1978, 2662 | 1 |  |  |

<details><summary>V1 Fiddler's Mill</summary>

- **id** : b_clairebrume
- **emprise** : 260
- **maisons** : 36
- **forme** : lacet
- **type** : bourg-moulin appalachien
- **style** : rue unique qui serpente à flanc de coteau, maisons de rondins à deux corps et de planches brutes, galeries, cheminées de pierre
- **matériaux** : rondins équarris, bardeaux de chêne, pierre de rivière
- **couleurs** : #6B4A32, #8C2F22, #EDEAE0, #A9A49A
- **repère** : nom : le clocher blanc et la grande roue du moulin ; hauteur (m) : 19
- **activité** : mouture, pressage du sorgho et commerce des peaux
- **publics** : église, école, magasin général, comptoir de fourrures, armurier, forge, moulin à farine, halle du marché, relais, cimetière, puits
- **métiers** : bûcherons, meunier, forgeron, armurier, marchand de fourrures, muletiers, institutrice
- **champs** : maïs, sorgho, verger, pâturage, potager
- **bêtes** : mules, vaches, porcs en liberté, poules, chiens de chasse
- **communauté** : montagnards, avec quelques familles noires
- **habitudes** : cuisine : pain de maïs, haricots au lard, beurre de pomme ; musique : violon, banjo, chant à quatre voix le dimanche ; fete : la cuite du sirop, avec bal à la grange ; marche : premier samedi du mois, aux peaux et aux bêtes
- **odeurs** : feu de bois, sorgho qui cuit, cuir
- **sons** : roue du moulin, torrent, cloche, haches
- **habitants** : Petits propriétaires blancs pauvres pour beaucoup ; familles noires (charron, maçon, bûcherons) dans les cabanes du bas ; le magasin fait crédit jusqu'à la vente des peaux et du sirop.
- **eau** : torrent et puits
- **poi** : b_clairebrume

</details>

<details><summary>V2 Lakehead Forge</summary>

- **id** : hameau
- **emprise** : 150
- **maisons** : 9
- **forme** : rive
- **type** : hameau de montagne au bout du lac
- **style** : cabanes de rondins au bord de l'eau, forge ouverte, débarcadère
- **matériaux** : rondins, bardeaux, pierre
- **couleurs** : #5A4030, #7A8C5A, #B23A2A
- **repère** : nom : la haute cheminée de la forge et le mât du débarcadère ; hauteur (m) : 10
- **activité** : forge, halte des charrettes et des barques
- **publics** : magasin général, forge, débarcadère, cimetière, puits
- **métiers** : forgeron, bûcherons, fermiers, passeur du lac
- **champs** : maïs, verger, potager, pâturage
- **bêtes** : vaches, mules, poules
- **communauté** : petits propriétaires des monts
- **habitudes** : cuisine : truite à la poêle, pain de maïs ; musique : violon sur un porche ; fete : l'écossage du maïs en veillée ; marche : pas de marché : on vend au magasin
- **odeurs** : charbon de forge, fumée, eau froide
- **sons** : marteau, clapot, vaches
- **habitants** : Pauvres en argent mais pas sans terre.
- **eau** : lac
- **poi** : hameau

</details>

<details><summary>V3 Black Walnut Farm</summary>

- **id** : f04_02
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : cabane de rondins à cheminée de pierre, grange à claire-voie, fumoir
- **matériaux** : rondins, pierre, bardeaux
- **couleurs** : #6B4A32, #A9A49A
- **publics** : puits
- **métiers** : fermiers, chasseurs
- **champs** : verger, pâturage, potager
- **bêtes** : vaches, poules, porcs en liberté
- **habitants** : Petits propriétaires blancs, pauvres en argent.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V4 Broadaxe Farm</summary>

- **id** : f04_07
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : cabane de rondins à cheminée de pierre, grange à claire-voie, fumoir
- **matériaux** : rondins, pierre, bardeaux
- **couleurs** : #6B4A32, #A9A49A
- **publics** : puits
- **métiers** : fermiers, chasseurs
- **champs** : verger, pâturage, potager
- **bêtes** : vaches, poules
- **habitants** : Famille noire établie là depuis deux générations, sur une terre pentue achetée à crédit.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V5 Cold Spring Farm</summary>

- **id** : f04_01
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : cabane de rondins à cheminée de pierre, grange à claire-voie, fumoir
- **matériaux** : rondins, pierre, bardeaux
- **couleurs** : #6B4A32, #A9A49A
- **publics** : puits
- **métiers** : fermiers, chasseurs
- **champs** : sorgho, pâturage, potager
- **bêtes** : abeilles, porcs en liberté, mules
- **habitants** : Petits propriétaires blancs, pauvres en argent.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V6 Crabapple Place</summary>

- **id** : f04_04
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : cabane de rondins à cheminée de pierre, grange à claire-voie, fumoir
- **matériaux** : rondins, pierre, bardeaux
- **couleurs** : #6B4A32, #A9A49A
- **publics** : puits
- **métiers** : fermiers, chasseurs
- **champs** : verger, maïs, potager
- **bêtes** : porcs en liberté, vaches, abeilles
- **habitants** : Petits propriétaires blancs, pauvres en argent.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V7 Fern Hollow Place</summary>

- **id** : f04_08
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : cabane de rondins à cheminée de pierre, grange à claire-voie, fumoir
- **matériaux** : rondins, pierre, bardeaux
- **couleurs** : #6B4A32, #A9A49A
- **publics** : puits
- **métiers** : fermiers, chasseurs
- **champs** : maïs, verger, potager
- **bêtes** : abeilles, poules, porcs en liberté
- **habitants** : Jeune couple de métayers chez un voisin.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V8 Lowmist Farm</summary>

- **id** : f04_05
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : cabane de rondins à cheminée de pierre, grange à claire-voie, fumoir
- **matériaux** : rondins, pierre, bardeaux
- **couleurs** : #6B4A32, #A9A49A
- **publics** : puits
- **métiers** : fermiers, chasseurs
- **champs** : potager, pâturage, verger
- **bêtes** : mules, vaches, poules
- **habitants** : Petits propriétaires blancs, pauvres en argent.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V9 Mossy Rock Place</summary>

- **id** : f04_06
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : cabane de rondins à cheminée de pierre, grange à claire-voie, fumoir
- **matériaux** : rondins, pierre, bardeaux
- **couleurs** : #6B4A32, #A9A49A
- **publics** : puits
- **métiers** : fermiers, chasseurs
- **champs** : potager, pâturage, sorgho
- **bêtes** : poules, abeilles, porcs en liberté
- **habitants** : Famille noire établie là depuis deux générations, sur une terre pentue achetée à crédit.
- **statut** : propriétaire
- **eau** : puits

</details>

<details><summary>V10 Rosin Farm</summary>

- **id** : f08_01
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de planches brutes à couloir ouvert au milieu, toit de tôle, cour de sable balayé
- **matériaux** : planches brutes, tôle
- **couleurs** : #A88A62, #6E6660
- **publics** : abreuvoir sur l'eau
- **métiers** : fermiers, résiniers
- **champs** : maïs, patates douces, potager
- **bêtes** : poules, porcs en liberté, mules
- **habitants** : Famille noire : gemmage des pins et un champ en métayage.
- **statut** : métayer
- **eau** : eau courante voisine

</details>

<details><summary>V11 The Syrup Place</summary>

- **id** : z04_ferme_sorgho
- **emprise** : 90
- **maisons** : 1
- **forme** : cour
- **style** : maison à galerie et grange de rondins
- **matériaux** : rondins, bardeaux
- **couleurs** : #6B4A32, #B9A890
- **publics** : puits, pressoir à sorgho
- **métiers** : fermiers, cuiseurs de sirop
- **champs** : sorgho, maïs, pâturage
- **bêtes** : mules, vaches, poules
- **habitants** : Une famille de petits propriétaires et ses voisins.
- **statut** : propriétaire
- **eau** : puits
- **poi** : z04_ferme_sorgho

</details>

## Haut lieu

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| H1 | Bridal Veil Drop | R10 | 499, 2937 | 60 | Chute de plus de 100 m en trois ressauts sur des blocs sombres, rideau d'écume, vasque ambrée, érables rouges accrochés aux bords. Le torrent venu du lac gelé franchit là un banc de roche dure avant de rejoindre Crow Lake. | Embruns permanents, grondement à 400 m ; merles d'eau sur les pierres le jour, cerfs à la vasque à l'aube. Parfois un promeneur du hameau sur le pont. | précisé |

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | Fiddler's Mill | V12 | 2074, 1618 | 260 | Bourg de 36 maisons : bourg-moulin appalachien. Repère : le clocher blanc et la grande roue du moulin. Activité : mouture, pressage du sorgho et commerce des peaux. Style : rue unique qui serpente à flanc de coteau, maisons de rondins à deux corps et de planches brutes, galeries, cheminées de pierre. Bâtiments : église, école, magasin général, comptoir de fourrures, armurier, forge, moulin à farine, halle du marché, relais, cimetière et puits. Petits propriétaires blancs pauvres pour beaucoup ; familles noires (charron, maçon, bûcherons) dans les cabanes du bas ; le magasin fait crédit jusqu'à la vente des peaux et du sirop. | Roue du moulin, torrent, cloche, haches ; odeurs : feu de bois, sorgho qui cuit, cuir. Cuisine : pain de maïs, haricots au lard, beurre de pomme ; musique : violon, banjo, chant à quatre voix le dimanche ; fête : la cuite du sirop, avec bal à la grange ; marché : premier samedi du mois, aux peaux et aux bêtes. | précisé |
| L2 | Haze Gristmill | S10 | 570, 2751 | 45 | Moulin de moellons et de bardage gris à roue de bois de 4 m, barrage de pierres, bief à auge sur piles, sacs sur le seuil (modèles des monts déjà construits). Au bord du torrent, sous la chute et avant le lac : de la pente et de l'eau toute l'année. | Le meunier de 6 h à 18 h, mules chargées le matin ; roue, meules et chute d'eau, poules sur le grain répandu. | précisé |
| L3 | Iron Fire Tower | X12 | 3374, 1855 | 55 | Tour de charpente de fer de 25 m à escalier en zigzag et cabine vitrée, maisonnette, citerne et ligne téléphonique sur poteaux. Posée sur la butte la plus haute pour repérer les fumées dans des pinèdes sèches à perte de vue. | De 8 h à 19 h, un guetteur aux jumelles tourne dans la cabine et décroche son téléphone à manivelle ; sa femme étend du linge ; la nuit, une seule fenêtre éclairée. | précisé |
| L4 | Lakehead Forge | T11 | 1375, 2074 | 150 | Huit maisons de rondins et de planches non peintes à cheminées de pierre, porches, potagers clos, granges, forge et magasin général avec une pompe à essence à bras. Né au bout du lac, où la route, le sentier et l'eau se rejoignent. Repère : la haute cheminée de la forge et le mât du débarcadère. Activité : forge, halte des charrettes et des barques. Style : cabanes de rondins au bord de l'eau, forge ouverte, débarcadère. | Coqs à 6 h, marteau du forgeron le matin, lessive à midi, vaches ramenées vers 18 h ; le soir violon sur un porche, lampes à pétrole, fumées dans la brume. Cuisine : truite à la poêle, pain de maïs ; musique : violon sur un porche ; fête : l'écossage du maïs en veillée ; marché : pas de marché : on vend au magasin. | précisé |
| L5 | Meadow Chapel | R10 | 1, 2604 | 45 | Chapelle de planches blanchies à clocheton, perron, bancs visibles par la porte ouverte, petit cimetière clos de piquets (modèle déjà construit). Sur le replat au-dessus du lac, à égale distance des fermes dispersées. | Cloche et chants le dimanche vers 10 h ; en semaine une femme balaie, des dindons traversent le pré. | précisé |
| L6 | The Syrup Place | U10 | 1978, 2662 | 45 | Maison à galerie, grange de rondins, pressoir à sorgho actionné par une mule tournant en rond, longue bassine fumante sur un foyer de pierre, bocaux bruns. En automne on presse les cannes et on cuit le sirop. | De 7 h à la nuit : une famille et des voisins, grincement du pressoir, écume qu'on retire, enfants et guêpes. | précisé |
| L7 | Watcher's Ledge | S10 | 903, 2982 | 45 | Terrasse de roche en encorbellement avec garde-corps de rondins et banc : le lac, la chute et les crêtes bleues d'un seul regard (belvédère déjà construit à reprendre). Le sentier y souffle après la montée. | Faucons en contrebas à midi ; au couchant d'automne, parfois un couple avec un panier. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Beaver Cove | T10 | 1172, 2642 | 15 | Digue de branches et de boue de 20 m barrant un ruisseau près du lac, hutte en dôme, souches taillées en crayon. Une anse calme à bouleaux. | Au crépuscule, sillage, coup de queue claquant sur l'eau ; héron le jour. | précisé |
| 2 | Bee Gum Bench | U10 | 1748, 2521 | 15 | Onze sections de tronc creux dressées sur des pierres plates, coiffées de planches et d'un caillou, au bas d'un talus au soleil. La manière ancienne de garder les abeilles dans ces montagnes. | Bourdonnement de 10 h à 17 h ; un vieil homme au chapeau voilé à l'occasion. | précisé |
| 3 | Broken Freight Sled | Q9 | -178, 3442 | 15 | Grand traîneau de charge à un patin rompu, deux caisses de bois au pochoir à demi prises dans la glace, harnais raidi. Un ravitaillement laissé là en attendant le redoux. | Un renard tourne autour le soir ; un harnais à grelot tinte au vent. | précisé |
| 4 | Bubble Pond | R9 | 270, 3186 | 15 | Petite mare gelée de 15 m à la glace transparente, chapelets de bulles blanches empilées, herbes figées dessous. Un creux sans courant où les gaz du fond restent pris. | Glace qui chante au lever et au coucher du soleil ; personne. | précisé |
| 5 | Cedar Family Plot | V11 | 2234, 2162 | 15 | Six stèles de schiste penchées dans une clôture de fer, un grand genévrier sombre, bouquets d'asters ; l'arbre toujours vert se repère de loin parmi le roux. Les familles isolées enterraient près de chez elles. | Calme, vent dans les feuilles ; une visite rare. | précisé |
| 6 | Cloudtop Slab | X11 | 3022, 2489 | 15 | Grande dalle grise inclinée en bout de crête, pin couché par le vent, initiales gravées. Au matin la brume emplit les vallées en dessous. | Vautours en cercles vers midi ; silence complet à l'aube. | précisé |
| 7 | Cold Still | Q10 | -396, 2534 | 15 | Chaudron de cuivre bosselé sur un foyer de pierres, serpentin, cuves de bois, sacs de maïs moisis sous des branches, près d'un filet d'eau ; le cuivre luit entre les troncs. La Prohibition fait tourner ces ateliers cachés au fond des ravins. | Désert le jour ; une fumée mince certaines nuits, geais qui crient à l'approche. | précisé |
| 8 | Collier's Hearth | T12 | 1370, 1881 | 15 | Butte de terre fumante de 6 m, sacs de charbon de bois, hutte de branches ; la colonne de fumée se voit de la route. Le charbon sert à la forge du hameau. | Un homme veille jour et nuit à tour de rôle, referme les évents au râteau. | précisé |
| 9 | Company Initials Bridge | W12 | 2548, 1612 | 14 | Pont de deux grosses grumes équarries et de planches, garde-corps de perches, plaque de fonte d'une compagnie forestière disparue. Construit pour la coupe, il sert maintenant à tout le monde. | Quelques passants à pied avec leurs paniers le matin ; poissons visibles dessous à midi ; le soir, chauves-souris. | précisé |
| 10 | Daybreak Bench | P9 | -895, 3442 | 15 | Banc d'un demi-tronc équarri sur deux pierres, tourné vers les sommets, un cercle de pierres noircies à côté. D'ici le sommet du White Tooth rosit le premier. | À l'aube, parfois quelqu'un sous une couverture avec une cafetière. | précisé |
| 11 | Gone-Wild Orchard | R10 | 391, 2642 | 15 | Vieux pommiers moussus en lignes à peine lisibles, branches cassées sous les fruits, tapis de pommes rouges, pierre de seuil. La ferme a disparu, les arbres produisent encore. | Cerfs à l'aube et au soir, merles et guêpes le jour. | précisé |
| 12 | Gray Chestnut | P9 | -575, 3135 | 15 | Châtaignier mort de 2 m de diamètre, écorce tombée, bois d'argent au milieu des érables rouges, jeunes rejets à la base. La maladie venue du nord a gagné ces montagnes dans les années 1920. | Pics et vautours sur les branches nues ; craquements au vent. | précisé |
| 13 | Green Skiff in the Rushes | T10 | 1025, 2719 | 15 | Barque plate à fond vert écaillé, chaîne autour d'un piquet, nasse d'osier, eau de pluie et feuilles dedans. Laissée là entre deux pêches. | Héron posté à côté, grenouilles ; brume qui fume à l'aube. | précisé |
| 14 | Ham House | U11 | 1684, 2143 | 15 | Cabane de rondins sans fenêtre, fumée qui sourd sous les bardeaux, tas de bois de noyer, seuil noirci. Après les premières gelées on y pend le porc de l'année. | Odeur de fumée jour et nuit ; un chien jaune couché devant. | précisé |
| 15 | Ironstone Shelves | W12 | 2849, 1567 | 22 | Affleurement de grès brun-rouge en tables de 2 m, concrétions creuses comme des tuyaux, petite carrière avec un coin de fer resté dans la fente. Seule pierre de la région, prise pour les foyers et les plots des maisons. | Le matin, lézards bleus sur la roche chaude ; parfois un tailleur et sa masse qui résonne ; vue rasante sur les houppiers. | précisé |
| 16 | Lone Snow Gauge | W9 | 2926, 3359 | 15 | Cylindre de tôle de 3 m sur quatre jambes, coiffé d'une jupe évasée contre le vent, plaque à numéro, haubans. Il recueille tout l'hiver ce qui tombe sur ce versant sans habitant. | Visité deux fois l'an ; le vent y siffle, un corbeau s'y pose. | précisé |
| 17 | Lonesome Chimney | P11 | -806, 2060 | 15 | Haute cheminée de pierres des champs au milieu d'un carré d'orties, marches sans maison, poirier retourné à l'état sauvage, cercle de fer d'un tonneau. La cabane a brûlé, la pierre est restée. | Buse sur le faîte, mulots ; personne. | précisé |
| 18 | Mailbox Row | U12 | 1774, 1671 | 15 | Sept boîtes de tôle dépareillées clouées sur une longue planche au carrefour, noms peints, banc et bidon de lait à côté. La tournée postale rurale ne monte pas plus haut. | Le facteur en auto vers 11 h, puis des gens descendus à pied qui bavardent. | précisé |
| 19 | Millstone Quarry | Q10 | -447, 2937 | 15 | Meules de grès à demi détachées, rondes et blanches sur la roche sombre, l'une fendue, coins de fer abandonnés. La pierre dure de ce banc faisait les meules des moulins. | Personne ; écho des pas, corbeau. | précisé |
| 20 | Mossy Squeeze | Q10 | -191, 2745 | 15 | Amas de blocs de 4 à 6 m qui forment un couloir couvert de 15 m, mousse, fougères, racines en échelle. Éboulé de la barre rocheuse au-dessus. | Fraîcheur, gouttes, tamia qui file. | précisé |
| 21 | Old Lime Kiln | V11 | 2286, 2322 | 15 | Tour trapue de pierres de 4 m adossée au talus, gueule voûtée noircie, poussière blanche, fougères au sommet. Le calcaire affleure ici ; la chaux amende les champs. | Une couleuvre au chaud sur les pierres ; personne. | précisé |
| 22 | Old Splash Dam | Q12 | -466, 1990 | 15 | Restes d'un barrage de caissons de rondins emplis de pierres, vanne centrale béante, limon en terrasses derrière. On retenait l'eau puis on la lâchait d'un coup pour emporter les grumes. | Eau qui bouillonne dans la brèche ; martin-pêcheur. | précisé |
| 23 | One-Room School | U12 | 1831, 1855 | 15 | Salle unique de planches à poêle central, rangée de fenêtres d'un seul côté, tas de bûches, pompe à bras, balançoire de corde. Posée à mi-chemin des fermes. | Classe de 8 h à 15 h, récitations puis récréation bruyante ; vide et silencieuse ensuite. | précisé |
| 24 | Quartz Ribbon | X9 | 3297, 3391 | 15 | Bande blanche d'un mètre de large qui traverse en biais une paroi sombre, éclats au pied, traces de pic à hauteur d'homme. Une fente de la roche remplie par des eaux anciennes ; des curieux l'ont sondée. | Scintille le matin ; chutes de petites pierres l'après-midi. | précisé |
| 25 | Roadside Smithy | U12 | 1658, 1772 | 15 | Appentis ouvert à toit de tôle, soufflet de cuir, enclume sur un billot, fers et cercles de roue pendus aux poutres. Au bord de la route qui monte, là où les attelages déferrent. | Coups sur l'enclume de 7 h à 17 h, un mulet attaché, deux voisins qui causent. | précisé |
| 26 | Root Digger's Lean-To | V10 | 2324, 2713 | 15 | Abri d'écorces adossé à un rocher, claies couvertes de racines pâles, besace, pioche courte ; un filet de fumée le désigne. Le ginseng sauvage se vend bon prix. | Un homme seul aux aurores et au soir ; feu qui couve. | précisé |
| 27 | Saltpeter Cave | V10 | 2158, 2636 | 15 | Porche bas sous un banc de roche, cuves à lessiver en rondins, gouttières et cendres pétrifiées ; un éboulis pâle descend de l'entrée. On tirait le salpêtre de la terre de la grotte au siècle passé. | Air froid qui sort, chauves-souris au soir. | précisé |
| 28 | Snow Bridge | R9 | 122, 3282 | 15 | Arche de neige dure de 6 m par-dessus le torrent naissant, lèvres de glace en surplomb, eau sombre qui gronde dessous. Le vent accumule là plus vite que l'eau ne creuse. | Bruit sourd de l'eau ; traces de renard qui traversent. | précisé |
| 29 | Snow Poles | P9 | -562, 3474 | 15 | Six perches de 4 m peintes en bandes rouges et blanches tous les 30 cm, alignées dans une combe, chacune avec une plaque émaillée numérotée. La combe garde la neige régulière, on y lit son épaisseur à distance. | Une fois par jour vers 10 h, un homme en raquettes plante un tube pour peser la neige ; sinon lagopèdes entre les perches. | précisé |
| 30 | Springhouse | P11 | -556, 2316 | 15 | Petite bâtisse de pierre à toit de bardeaux sur une source, eau froide courant dans une auge où trempent des cruches de grès et des mottes de beurre. Le seul moyen de garder le lait frais. | Une fille y descend matin et soir avec des seaux ; grenouille dans l'auge. | précisé |
| 31 | Swallowed Tram Road | R10 | 231, 2553 | 15 | Traverses pourries et deux rails bruns sur un remblai étroit, pont de rondins effondré, un wagon à grumes renversé. Le petit train du bois a été abandonné avec la coupe. | Des dindons grattent entre les traverses le matin. | précisé |
| 32 | Swimming Rope | T10 | 1326, 2578 | 15 | Corde à nœud pendue à la branche d'un sycomore penché sur le lac, dalle lisse, eau profonde ambrée. Le trou d'eau des enfants. | Cris et plongeons les après-midi doux ; sinon feuilles qui tournent sur l'eau. | précisé |
| 33 | Swinging Bridge | Q11 | -306, 2041 | 15 | Passerelle de planches suspendue à deux câbles au-dessus de la gorge, 25 m au-dessus de l'eau ambrée, la moitié des planches manquantes ; les câbles se détachent sur la brume. Elle desservait l'autre versant au temps de la coupe du bois. | Grincement et balancement au vent ; martin-pêcheur en dessous. | précisé |
| 34 | Tanbark Ricks | U11 | 1626, 2406 | 15 | Meules d'écorce de chêne empilées en toits, troncs pelés blancs couchés à côté, chariot à ridelles. L'écorce part vers la tannerie de la vallée. | Deux hommes et une mule de 8 h à 15 h, coups de plane. | précisé |
| 35 | Tobacco Barn | V10 | 2369, 2898 | 15 | Haute grange de rondins aux joints ouverts, rangées de feuilles brunes pendues jusqu'au faîte, odeur forte. On sèche la récolte avant de la descendre. | Chauves-souris le soir ; un homme surveille les feuilles l'après-midi. | précisé |
| 36 | Turkey Roost Oak | U11 | 1889, 2214 | 15 | Vieux chêne étalé au-dessus d'un sol gratté à nu, plumes bronzées, fientes ; la tache de terre se voit sous le couvert. Le dortoir d'une bande. | Montée bruyante vers 18 h, glouglous à l'aube. | précisé |
| 37 | Wash Pot Branch | U12 | 1601, 1990 | 15 | Grand chaudron de fonte sur trois pierres, battoir sur une souche, cordes chargées de draps et de salopettes à côté d'un puits à treuil. On lave dehors, près de l'eau et du bois. | Deux femmes le lundi de 7 h à midi ; fumée, coups de battoir, bavardage. | précisé |

## Blocs

<details><summary>36 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux | Eaux |
|---|---|---|---|---|---|
| P9 | jouable | 651 à 942 | 68 % | campagne 6 %, alpin 73 %, monts 21 % |  |
| Q9 | jouable | 619 à 871 | 88 % | alpin 63 %, monts 36 % | rivière 1 % |
| R9 | jouable | 573 à 881 | 69 % | alpin 57 %, monts 43 % | rivière 10 % |
| S9 | jouable | 396 à 837 | 64 % | campagne 7 %, alpin 20 %, monts 73 % |  |
| T9 | jouable | 390 à 719 | 36 % | campagne 25 %, monts 72 % |  |
| U9 | jouable | 445 à 732 | 44 % | campagne 27 %, monts 71 % |  |
| V9 | jouable | 529 à 697 | 56 % | campagne 71 %, monts 29 % |  |
| W9 | jouable | 494 à 789 | 47 % | campagne 82 %, alpin 17 % |  |
| X9 | jouable | 513 à 833 | 39 % | campagne 42 %, alpin 58 % |  |
| P10 | jouable | 476 à 703 | 89 % | monts 100 % |  |
| Q10 | jouable | 438 à 649 | 87 % | monts 100 % |  |
| R10 | jouable | 347 à 693 | 86 % | monts 100 % | rivière 1 % |
| S10 | jouable | 267 à 646 | 49 % | monts 100 % | lac 36 %, rivière 7 % |
| T10 | jouable | 273 à 517 | 52 % | monts 100 % | lac 22 % |
| U10 | jouable | 364 à 562 | 67 % | monts 100 % |  |
| V10 | jouable | 393 à 621 | 56 % | monts 100 % |  |
| W10 | jouable | 314 à 655 | 43 % | campagne 31 %, monts 69 % |  |
| X10 | jouable | 492 à 795 | 46 % | campagne 74 %, alpin 24 % |  |
| P11 | jouable | 231 à 558 | 63 % | monts 98 % |  |
| Q11 | jouable | 211 à 563 | 53 % | monts 100 % | rivière 8 % |
| R11 | jouable | 239 à 517 | 84 % | monts 100 % | rivière 2 % |
| S11 | jouable | 260 à 385 | 29 % | monts 100 % | lac 64 %, rivière 5 % |
| T11 | jouable | 262 à 377 | 18 % | monts 100 % | lac 78 % |
| U11 | jouable | 235 à 475 | 83 % | monts 100 % | rivière 1 % |
| V11 | jouable | 202 à 472 | 61 % | monts 100 % |  |
| W11 | jouable | 146 à 532 | 33 % | monts 93 %, pins 7 % |  |
| X11 | jouable | 101 à 570 | 32 % | campagne 58 %, pins 37 % |  |
| P12 | jouable | 171 à 399 | 48 % | monts 40 %, gorges 54 %, lac 6 % | rivière 16 % |
| Q12 | jouable | 204 à 420 | 70 % | monts 95 %, lac 5 % | rivière 5 % |
| R12 | jouable | 154 à 378 | 91 % | monts 100 % | rivière 9 % |
| S12 | jouable | 173 à 384 | 97 % | monts 100 % |  |
| T12 | jouable | 169 à 387 | 74 % | monts 100 % |  |
| U12 | jouable | 164 à 378 | 76 % | monts 100 % |  |
| V12 | jouable | 142 à 259 | 88 % | monts 79 %, pins 21 % | rivière 5 % |
| W12 | jouable | 77 à 240 | 79 % | monts 24 %, pins 76 % | rivière 2 % |
| X12 | jouable | 50 à 160 | 92 % | pins 100 % | bayou 1 % |

</details>
