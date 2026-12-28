# 10. Bayou

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Bayou](cartes/10_bayou.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m. Cadre doré : partie détaillée et posée.

## Fiche

| | |
|---|---|
| Rectangle | blocs R17 à AB20, soit 5,5 x 2 km ; x de 0 à 5500, y de -2500 à -500 (mètres de la carte) |
| Surface | 11,0 km², dont 7,6 de terre |
| Altitude | de 1 à 91 m |
| Milieux naturels (sur terre) | bayou 55 %, campagne 41 %, pins 1 %, lac 1 % |
| Chemins | sentier 12,7 km, route 5,3 km, chemin de terre 4,7 km, voie ferrée 4,3 km, rue de village 1,3 km |
| Habitat | 1 bourg, 2 hameaux, 9 fermes |
| Points d'intérêt | 51 |
| Contenu dans Unreal | une partie détaillée, le reste provisoire |
| Migration | en cours |
| Fiche | `monde/zones/10_bayou/zone.json` |

## Voisines

| Zone | Limite commune | Fondu (m) | Ce qui change |
|---|---|---|---|
| [Pinèdes et tourbières](08_pinedes_et_tourbieres.md) | 4,0 km | 700 | les mares se ferment, pins sur les buttes |
| [Prairies fleuries](09_prairies_fleuries.md) | 2,0 km |  |  |
| [Faubourgs](17_faubourgs.md) | 2,0 km | 300 | chemins de terre, potagers, poulaillers ; les cabanes deviennent maisons |
| [Zone industrielle](16_zone_industrielle.md) | 2,0 km |  |  |
| [Plages](15_plages.md) | 2,0 km |  |  |
| [Grand lac](07_grand_lac.md) | 1,5 km | 700 | la terre s'élève, saules et lac |
| [Garden District](13_garden_district.md) | 1,5 km |  |  |

Transitions prévues avec des zones qui ne touchent pas ce rectangle : Vieux Carré (500 m), Esplanade sous les chênes : la brume se lève, moiteur de la ville.

## Parties détaillées

### Village du bayou

- État : posé dans la grande carte
- Emprise : 1000 x 800 m, cap 0°, centre à (3150, -1950) sur la carte
- Carte d'essai : `/Game/Bayou/L_Bayou`
- Fabriqué par : `tools/bayou_plan.py`, `tools/bayou_relief.py`, `tools/bayou_blender.py`, `tools/bayou_export.py`, `tools/bayou_rituel_plan.py`, `tools/bayou_degage.py`, `tools/bayou_secteur.py`
- Données : `tools/bayou_branches.json`, `tools/bayou_emprises.npz`, `unreal/VieuxCarre/Data/bayou/grille.bin`, `unreal/VieuxCarre/Data/bayou/vues.json`, `unreal/VieuxCarre/Data/bayou/objets.json`
- Importé par : `unreal/scripts/bayou.py`, `unreal/scripts/bayou_rituel.py`
- Greffons : `VCBayou`
- Documentation : `docs/BAYOU.md`

## Ambiance

- **Saison** : été
- **Plus beau moment** : le crépuscule aux lucioles
- **Haut lieu** : La cathédrale de cyprès, voûte au-dessus de l'eau
- **Flore** : cyprès chauves, mousse espagnole, iris de Louisiane
- **Faune** : alligators, hérons, aigrettes, spatules roses, tortues, grand héron, grande aigrette et aigrette neigeuse, ibis blanc, spatule rosée, cerf de Virginie, porc marron (razorback), raton laveur, opossum, tatou à neuf bandes, écureuil gris, écureuil fauve, rat musqué, lapin des marais, loutre de rivière, vison, mouffette rayée, lynx roux, renard gris, ours noir de Louisiane, loup roux, puma, ouaouaron, rainettes, grenouilles vertes et léopard, crapauds, anole vert, couleuvres d'eau, mocassin d'eau, couleuvre roi et rayée, salamandre-tigre et amphiume, chouette rayée, anhinga, canard carolin, canard brun du golfe, balbuzard, pygargue à tête blanche, urubu à tête rouge, urubu noir, milan à queue fourchue, martin-pêcheur d'Amérique, parulines des marais, cardinal rouge, moqueur polyglotte, tourterelle triste, carouge à épaulettes et quiscale, râle et talève, grand pic, pic à bec ivoire, engoulevent de Caroline, colibri à gorge rubis, lépisosté alligator, choupique (poisson-castor), barbue et poisson-chat, perchaude et crapets, achigan (black-bass), spatulaire, écrevisses, chevrettes (crevettes d'eau douce), libellules et demoiselles, moustiques, lucioles, cigales, sauterelles, criquets et grillons, araignées tisseuses, abeilles et bourdons, fourmis, papillons de nuit, éphémères, chiens catahoula, chats, poules et coq, canards de ferme, cochons, vaches et veaux, mules
- **État de la fiche** : ébauche

### Sol

- **relief** : plat (0 à 2 m) ; genoux de cyprès de 20 à 120 cm, racines, buttes
- **mouillure** : toujours mouillé près de l'eau ; flaques après pluie
- **transitions** : zone déjà construite : docs/BAYOU.md fait foi ; au sud : Esplanade, chênes puis faubourgs ; au nord : terre ferme, pinèdes

*matières*

| Matière | Part (%) | Couleur | Texture | Où |
|---|---|---|---|---|
| vase brune et feuilles | 35 | #4A3C2A | bayou:brown_mud_leaves_01 | bords d'eau et forêt inondée |
| litière de forêt humide | 25 | #5A4A30 | bayou:forest_leaves_03, mud_forest | levées et îles |
| pelouse et terre de parc | 20 | #6A8A3A | bayou:grass_bermuda_01 ; park_dirt | berges habitées |
| boue nue | 10 | #54422E | bayou:brown_mud_03 | débarcadères |
| mousse sur bois et racines | 10 | #5C7438 | bayou:moss_wood | pieds des cyprès, souches |

### Arbres

| Espèce | Nom latin | Hauteur (m) | Tronc (cm) | Par hectare | Couleurs | Modèle | Où | Envergure (m) |
|---|---|---|---|---|---|---|---|---|
| cyprès chauve | Taxodium distichum | 12 à 32 | 40 à 180 | 150 à 350 | #687E46, #847A3E, #80684E | bayou:cypres1-5, cypres7, cypres8 | dans l'eau jusqu'à 1 m et sur les bords |  |
| tupélo aquatique | Nyssa aquatica | 10 à 22 | 30 à 90 | 50 à 200 | #4E6E34 | M:tupélo (pied renflé, houppier rond) | eau peu profonde, avec les cyprès |  |
| chêne de Virginie à mousse espagnole | Quercus virginiana | 10 à 18 | 80 à 200 | 5 à 40 | #325A28, #4A7030, #A4AC8C | bayou:chene5, chene6, chene9 | levées, îles, berges habitées | 18 à 30 |
| érable rouge des marais | Acer rubrum var. drummondii | 8 à 18 |  | 20 à 100 | #4E7A30 | bayou:fe14, fe15, fe16 | buttes |  |
| saule noir | Salix nigra | 5 à 15 | 20 à 60 | 10 à 80 | #8EA84A | carte:saule ; M:saule noir | bords ensoleillés |  |
| chicot de cyprès | arbre mort | 3 à 15 |  | 3 à 15 | #A89C8A | carte:arbre_mort ; bayou:dead_tree_trunk | lacs, perchoirs d'anhingas |  |

### Arbustes

| Espèce | Nom latin | Hauteur (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|
| palmier nain | Sabal minor | 0,8 à 2 | 400 à 2000 | #60883E | bayou:palmetto0-2 | terre ferme |
| céphalanthe et cirier | Cephalanthus, Morella | 1 à 3 | 200 à 900 | #4A6A30 | bayou:fe11, fe12, fe13 | lisières |

### Herbes et fleurs

| Espèce | Nom latin | Hauteur (m) | Touffes (m)2 | Couvert (%) | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| fougères | Osmunda, Woodwardia | 0,3 à 1,1 | 0,8 | 40 | #4A7E30 | bayou:fougere0-1 | sous-bois |
| roseaux, massettes, herbe à couteau | Phragmites, Typha, Zizaniopsis | 1 à 2,8 | 1,2 | 60 | #8A9A48, #6A3A20 | bayou:roseaux0-2 | bords d'eau par nappes |
| iris de Louisiane | Iris giganticaerulea | 0,5 à 1 | 1,5 | 15 | #705AD6 | bayou:iris0-2 | eau de 0 à 20 cm |
| jacinthe d'eau | Eichhornia crassipes | 0,1 à 0,3 | 6 | 70 | #5A8A38, #B0A0E0 | bayou:jacinthes0-4 | radeaux dans les eaux mortes |
| nénuphar et lotus jaune | Nymphaea odorata, Nelumbo lutea | 0 à 0,8 | 3 | 45 | #52883C, #F4D6E2, #E8D860 | bayou:nenuphar0-6 | eaux calmes |
| lentilles d'eau | Lemna | 0 à 0,01 | 0 | 60 | #8AAA30 | bayou:feuille_eau (matériau) | zones abritées |

### Litière et bois mort

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| genoux de cyprès | 0,2 à 1,2 | 300 à 900 | #806A50 | bayou:genou0-5 | autour des cyprès |
| troncs, souches et branches | 0,5 à 8 | 20 à 60 | #6A5A44 | bayou:dead_tree_trunk, tree_stump_01, dry_branches_medium_01, root_cluster_01 | eau peu profonde |
| feuilles et aiguilles de cyprès flottantes | 0,02 à 0,08 | 2000 à 10000 | #8A6A30 | bayou:feuille_eau | remous |

### Rochers

aucun : aucune roche dans un marais alluvial

### Eau

| Type | Couleur | Voit jusqu a (m) | Profondeur (m) | Mouvement | Rives |
|---|---|---|---|---|---|
| bayou, couleur thé | #286054 au large, brun clair au bord | 0,6 | 0,2 à 3 | presque immobile (moins de 0,1 m/s), sillage de la barque, bulles | genoux, lentilles, vase, pontons |
| lacs du bayou | noir miroir | 1 | 1 à 4 | rides légères, reflets parfaits à l'aube | cyprès les pieds dans l'eau |

### Vent

- **direction** : sud (air du golfe)
- **moyenne (m)s** : 0,3 à 2,5
- **rafales (m)s** : 5 à 10
- **selon l heure** : nul la nuit et à l'aube, faible brise l'après-midi
- **effets** : mousse espagnole qui balance, lentilles qui dérivent, roseaux qui frottent

### Météo

- **température (°C)** : aube : 23 à 26 ; après-midi : 31 à 35
- **temps (%)** : dégagé : 30 ; nuageux : 25 ; couvert : 10 ; pluie : 5 ; orage : 15 ; brume : 15
- **brume** : nappes au ras de l'eau de 4 h à 8 h (visibilité 30 à 200 m)
- **pluie neige** : orages violents et brefs de l'après-midi
- **particules** : moustiques, éphémères, lucioles de 20 h à 23 h
- **lumière** : crépuscule violet et lucioles (haut lieu)

### Sons

| Son | Genre | Heures | Portée (m) | Cadence | Fichier |
|---|---|---|---|---|---|
| insectes de jour et de nuit | fond | 0-24 |  | boucle | bayou:bayou_insectes_jour_0, bayou_insectes_nuit_0 |
| chœur de grenouilles et ouaouarons | fond | 19-6 |  | boucle | bayou:bayou_grenouilles_0, bayou_ouaouaron_0-1 |
| feuillage et aube | fond | 5-9 |  | boucle | bayou:bayou_aube_0, bayou_feuillage_0 |
| eau et clapotis | localisé | 0-24 | 30 | boucle | bayou:bayou_eau_0, bayou_clapotis_0 |
| héron, cardinal, moqueur, tourterelle | ponctuel | 5-20 | 100 | toutes les 6 à 30 s | bayou:bayou_heron_0, bayou_cardinal_*, bayou_moqueur_*, bayou_tourterelle_* |
| chouette rayée | ponctuel | 20-5 | 300 | toutes les 1 à 3 min | bayou:bayou_chouette_0-1 |
| plongeons de tortues et poissons | ponctuel | 0-24 | 30 | toutes les 5 à 40 s | bayou:bayou_plouf_0-2 |
| pas sur herbe et sur bois, rame | ponctuel | 0-24 | 10 | à chaque pas | bayou:bayou_pas_herbe_*, bayou_pas_bois_*, bayou_rame_* |

### Comportement des bêtes

| Espèce | Nom latin | Classe | Domestique | Effectif | Groupe | Heures | Saison | Habitat | Comportement | Reaction joueur | Sons | Chasse | Dangerosite | Modèle | A verifier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| alligator | Alligator mississippiensis | reptile | non | 1 pour 3 à 6 ha, 1 sur 5 visible | seul ; jeunes en groupe | nage 0-24, au soleil 9-16 | été : nids de végétation gardés par la femelle : elle souffle et charge à moins de 5 m | chenaux et berges boueuses | flotte yeux et narines hors de l'eau, se chauffe ; yeux rouges à la lanterne | distance (m) : 8 ; type : fuit ; action : glisse dans l'eau et disparaît ; si provoque : blessé, acculé ou serré de trop près : attaque | mugissement au printemps, souffle | peau (tannerie), viande | forte | bayou:alligator |  |
| grand héron | Ardea herodias | oiseau | non | 1 pour 4 ha | seul | 6-19 | été : présent | eau de moins de 40 cm | guette immobile, pique | distance (m) : 16 ; type : fuit ; action : s'envole au ras de l'eau | frahnk rauque | rien | nulle | bayou:heron_guet |  |
| grande aigrette et aigrette neigeuse | Ardea alba, Egretta thula | oiseau | non | 1 pour 3 ha plus une colonie de 80 | seules ou petits groupes | 6-19 | été : présent | cyprès de l'île aux hérons | pêchent, volent en ligne au soir | distance (m) : 15 ; type : fuit ; action : envol ; la colonie part en alarme à 34 m | croassements | rien (protégée depuis 1918 ; plumes braconnées) | nulle | bayou:aigrette_guet, aigrette_peche, aigrette_vol |  |
| ibis blanc | Eudocimus albus | oiseau | non | 20 à 60 | bandes | 6-19 | été : présent | platières | sondent la vase en marchant | distance (m) : 20 ; type : fuit ; action : envol groupé | grognements nasillards | viande (bec-croche des Cadiens) | nulle | bayou:ibis |  |
| spatule rosée | Platalea ajaja | oiseau | non | 2 à 8 | petits groupes | 6-19 | été : présent | colonie de hérons | balaie l'eau de son bec | distance (m) : 25 ; type : fuit ; action : envol rose | grognements bas | rien (décimée par les plumassiers) | nulle | bayou:spatule | rarissime en Louisiane vers 1920, après la chasse aux plumes |
| tortue | Trachemys scripta | reptile | non | 37 à 49 par ha d'eau, 5 % au soleil | en file | 9-17 | été : présent | troncs | se chauffe, flotte tête dehors | distance (m) : 8 ; type : fuit ; action : plonge | plouf | viande, carapace | nulle | bayou:tortue | 37 à 49 tortues par ha d'eau |
| tortue-alligator | Macrochelys temminckii | reptile | non | rare | seule | nuit | été : présent | fosses | au fond, leurre rouge dans la gueule | distance (m) : 3 ; type : menace ; action : gueule ouverte à terre ; si provoque : blessé ou acculé : fait face et peut frapper | claquement de mâchoires | viande (soupe), carapace | moyenne | bayou:tortue (grossie, rugueuse) |  |
| cerf de Virginie | Odocoileus virginianus | mammifère | non | 0 à 20 par km2 | biches en groupe de 2 à 5, mâle seul | aube et soir | été : faons tachetés, bois en velours | levées | broute, boit, se couche à midi | distance (m) : 25 ; type : fuit ; action : queue blanche levée, bonds | souffle d'alarme | viande, peau, bois | faible | bayou:cerf, biche |  |
| porc marron (razorback) | Sus scrofa | mammifère | non | 1 à 5 par km2 | laie et jeunes, verrat seul | aube, soir, nuit | été : présent | levées | fouissent, se vautrent dans la boue | distance (m) : 25 ; type : fuit ; action : fuite bruyante ; la laie fait face ; si provoque : blessé ou acculé : fait face et peut frapper | grognements, cris | viande, peau, défenses | moyenne | bayou:sanglier |  |
| raton laveur | Procyon lotor | mammifère | non | 1 pour 5 à 10 ha | seul ou mère et jeunes | soir et nuit | été : présent | berges et arbres | fouille l'eau et les déchets | distance (m) : 8 ; type : fuit ; action : grimpe ou file | chuintements, cris de dispute | viande, fourrure | faible | bayou:raton |  |
| opossum | Didelphis virginiana | mammifère | non | 1 pour 5 à 10 ha | seul | nuit | été : présent | bois | trottine, grimpe, fait le mort | distance (m) : 5 ; type : fuit ; action : siffle, puis fait le mort si touché | sifflement | viande (plat du Sud), peau | nulle | bayou:opossum |  |
| tatou à neuf bandes | Dasypus novemcinctus | mammifère | non | très rare | seul | soir et nuit | été : présent | levées sèches | gratte la terre, saute quand on le surprend | distance (m) : 6 ; type : fuit ; action : bondit puis file | grognotements | viande | nulle | bayou:tatou | commence juste à entrer en Louisiane dans les années 1920 |
| écureuil gris | Sciurus carolinensis | mammifère | non | 1 à 3 par ha | seul | 7-18 | été : présent | chênes | enterre des glands, court sur les branches et les fils | distance (m) : 8 ; type : fuit ; action : grimpe côté opposé | crécelle, protestations | viande, peau | nulle | bayou:ecureuil |  |
| écureuil fauve | Sciurus niger | mammifère | non | 1 par ha | seul | 7-18 | été : présent | levées | fouille au sol sous les pins et les chênes | distance (m) : 10 ; type : fuit ; action : grimpe | claquements de gorge | viande, peau | nulle | bayou:ecureuil (roux) |  |
| rat musqué | Ondatra zibethicus | mammifère | non | 1 pour 3 ha de marais | seul | aube et soir | été : présent | bords d'eau | nage en sillage, huttes d'herbes | distance (m) : 10 ; type : fuit ; action : plonge | petits cris, plouf | fourrure (première du commerce louisianais), viande | nulle | bayou:ragondin (réduit, queue aplatie) ; M:rat musqué | REMPLACE le ragondin du bayou actuel : introduit en Louisiane vers 1938, anachronique en 1926 |
| lapin des marais | Sylvilagus aquaticus | mammifère | non | 1 pour 3 ha | seul | aube et soir | été : présent | prairie flottante | broute, nage volontiers | distance (m) : 6 ; type : fuit ; action : file dans la canne ou à l'eau | tapements | viande, peau | nulle | bayou:lapin |  |
| loutre de rivière | Lontra canadensis | mammifère | non | 0 à 6 sur la zone | famille de 2 à 5 | aube et soir | été : présent | bras profonds | glissades, plongeons, poisson mangé sur un rocher | distance (m) : 20 ; type : fuit ; action : têtes dressées, puis plongent | sifflements, gazouillis | fourrure de prix | faible | bayou:loutre |  |
| vison | Neogale vison | mammifère | non | 1 pour 20 ha | seul | aube, soir, nuit | été : présent | berges | longe la berge, plonge | distance (m) : 10 ; type : fuit ; action : se glisse à l'eau | cris aigus | fourrure de prix | nulle | bayou:vison |  |
| mouffette rayée | Mephitis mephitis | mammifère | non | rare | seule | crépuscule et nuit | été : présent | berges habitées | marche sans hâte, queue en panache | distance (m) : 6 ; type : menace ; action : tape des pattes, lève la queue, asperge | tapements de pattes | fourrure (bas prix) | faible | bayou:mouffette |  |
| lynx roux | Lynx rufus | mammifère | non | 0 à 3 | seul | aube, soir, nuit | été : présent | levées profondes | traverse un chemin, guette | distance (m) : 30 ; type : fuit ; action : disparaît sans bruit | feulement, cri la nuit | fourrure | faible | bayou:lynx_roux |  |
| renard gris | Urocyon cinereoargenteus | mammifère | non | 0 à 4 | seul | crépuscule et nuit | été : présent | levées | grimpe aux arbres penchés | distance (m) : 25 ; type : fuit ; action : file sous les ronces | aboiement rauque | fourrure | nulle | bayou:renard |  |
| ours noir de Louisiane | Ursus americanus luteolus | mammifère | non | 0 à 2 | seul | aube et soir | été : présent | forêt profonde | fouille les bois inondés, pille les ruches | distance (m) : 40 ; type : fuit ; action : disparaît dans les palmettos ; si provoque : blessé ou acculé : fait face et peut frapper | souffle, bois cassé | viande, graisse, peau | moyenne | bayou:ours_noir |  |
| loup roux | Canis rufus | mammifère | non | 1 couple, entendu plus que vu | couple ou petite meute | nuit | été : présent | marais du nord | longe les levées, hurle au loin | distance (m) : 100 ; type : fuit ; action : disparaît dans les roseaux ; si provoque : blessé ou acculé : fait face et peut frapper | hurlement plus aigu que celui du loup gris | fourrure, prime | moyenne | bayou:coyote (robe rousse) | derniers loups roux de Louisiane ; le coyote n'arrive dans l'État qu'au début des années 1950 |
| puma | Puma concolor | mammifère | non | exceptionnel | seul | aube, soir, nuit | été : présent | forêt profonde | guette d'une corniche, traces et proies cachées | distance (m) : 60 ; type : fuit ; action : observe puis se retire ; si provoque : blessé, acculé ou serré de trop près : attaque | feulement, cri la nuit | peau, prime | forte | M:puma | presque disparu de Louisiane en 1926 |
| ouaouaron | Lithobates catesbeianus | amphibien | non | 20 à 50 par ha | seuls | soir et nuit | été : présent | nénuphars | gonfle la gorge, saute | distance (m) : 3 ; type : fuit ; action : plouf avec un cri | jug-o-rum grave | cuisses (vendues au marché) | nulle | bayou:ouaouaron |  |
| rainettes | Hyla, Pseudacris | amphibien | non | 50 à 200 par ha humide | chœurs | soir et nuit | été : présent | berges | collées aux feuilles, chantent après la pluie | distance (m) : 2 ; type : ignore ; action : se taisent dans un rayon de 5 m | chœur strident | rien (appâts) | nulle | bayou:rainette |  |
| grenouilles vertes et léopard | Lithobates clamitans, L. sphenocephalus | amphibien | non | chœurs | chœurs | soir et nuit | été : présent | herbiers | au bord de l'eau | distance (m) : 2 ; type : fuit ; action : plouf | claquements de banjo | cuisses | nulle | bayou:ouaouaron (petit) |  |
| crapauds | Anaxyrus | amphibien | non | quelques-uns | seuls, chœurs au printemps | soir et nuit | été : présent | maisons | sous les lampes, gobent les insectes | distance (m) : 1 ; type : ignore ; action : se gonfle, urine si saisi | trille continu | rien | nulle | bayou:crapaud |  |
| anole vert | Anolis carolinensis | reptile | non | 10 à 30 par maison et lisière | seuls | 8-18 | été : présent | palmettos, galeries | gonfle sa gorge rose sur les grilles | distance (m) : 2 ; type : fuit ; action : change de côté du poteau | muet | rien | nulle | bayou:anole |  |
| couleuvres d'eau | Nerodia | reptile | non | 1 à 2 par ha de berge | seules | 9-18 | été : présent | racines | nagent en S, au soleil sur les racines | distance (m) : 4 ; type : fuit ; action : plongent | clapotis | rien | faible | bayou:couleuvre |  |
| mocassin d'eau | Agkistrodon piscivorus | reptile | non | presque tous cachés | seul | 9-20 | été : présent | souches | lové sur une souche, nage haut | distance (m) : 4 ; type : menace ; action : gueule blanche ouverte ; si provoque : blessé, acculé ou serré de trop près : attaque | souffle | peau | forte | bayou:mocassin |  |
| couleuvre roi et rayée | Thamnophis, Opheodrys, Lampropeltis | reptile | non | rare | seules | 8-18 | été : présent | levées | traversent les chemins | distance (m) : 3 ; type : fuit ; action : filent dans l'herbe | froissement | rien | nulle | bayou:couleuvre |  |
| tortue serpentine | Chelydra serpentina | reptile | non | rare | seule | 0-24 | été : présent | vase | tapie dans la vase, traverse les chemins | distance (m) : 3 ; type : menace ; action : tend le cou et mord ; si provoque : blessé ou acculé : fait face et peut frapper | sifflement | viande (soupe) | moyenne | bayou:tortue (teintes) |  |
| salamandre-tigre et amphiume | Ambystoma tigrinum, Amphiuma | amphibien | non | quelques-unes | seules | nuit pluvieuse | été : présent | eaux mortes | sortent après les grosses pluies | distance (m) : 2 ; type : fuit ; action : s'enfouit | muettes | rien (appâts) | nulle | bayou:salamandre (grosse) |  |
| chouette rayée | Strix varia | oiseau | non | 1 couple pour 50 ha | seule ou couple | 20-5 | été : présent | cyprès | guette au-dessus de l'eau | distance (m) : 15 ; type : fuit ; action : vole à l'arbre suivant | huit hou rythmés | rien | nulle | bayou:chouette |  |
| anhinga | Anhinga anhinga | oiseau | non | 5 à 15 | seul | 6-19 | été : présent | chicots des lacs | nage le corps sous l'eau, sèche ses ailes | distance (m) : 15 ; type : fuit ; action : plonge du perchoir | claquements | rien | nulle | bayou:anhinga |  |
| canard carolin | Aix sponsa | oiseau | non | 20 à 40 | couples | 6-19 | été : présent | forêt inondée | nage entre les troncs, niche dans les creux | distance (m) : 15 ; type : fuit ; action : envol en criant | ouou-îk | viande, plumes | nulle | bayou:carolin |  |
| canard brun du golfe | Anas fulvigula | oiseau | non | 20 à 40 | couples | 6-19 | été : présent | prairie flottante | barbote dans les marais | distance (m) : 20 ; type : fuit ; action : envol vertical | coin-coin | viande | nulle | bayou:colvert (brun) |  |
| balbuzard | Pandion haliaetus | oiseau | non | 2 à 3 couples | seul ou couple au nid | 7-19 | été : présent | lacs | vol sur place puis plongeon | distance (m) : 25 ; type : fuit ; action : s'envole en sifflant ; alarme au nid | sifflements | plumes | nulle | bayou:buse (balbuzard) |  |
| pygargue à tête blanche | Haliaeetus leucocephalus | oiseau | non | 1 couple | seul ou couple | 8-17 | été : présent | grand cyprès mort | perché sur une cime morte, pique sur les poissons | distance (m) : 25 ; type : fuit ; action : s'envole lourdement | ricanement grêle | plumes | nulle | bayou:pygargue |  |
| urubu à tête rouge | Cathartes aura | oiseau | non | 3 à 8 | 3 à 10 en ronde | 10-18 | été : présent | ciel | cercles lents, ailes en V | distance (m) : 10 ; type : fuit ; action : s'envole de la charogne | souffle, grognements | rien | nulle | bayou:vautour |  |
| urubu noir | Coragyps atratus | oiseau | non | 5 à 15 | bandes | 9-18 | été : présent | charognes | fouille les rebuts, sèche ses ailes | distance (m) : 12 ; type : fuit ; action : sautille puis vole | grognements, battements | rien | nulle | bayou:vautour (tête noire) |  |
| milan à queue fourchue | Elanoides forficatus | oiseau | non | 2 à 6 | 2 à 6 | 9-18 | été : présent | clairières | voltige, boit en rasant l'eau | distance (m) : 20 ; type : ignore ; action : indifférent | kli-kli clair | plumes | nulle | M:milan à queue fourchue |  |
| martin-pêcheur d'Amérique | Megaceryle alcyon | oiseau | non | 3 à 8 | seul | 6-19 | été : présent | chenaux | vol sur place puis plongeon | distance (m) : 15 ; type : fuit ; action : file en crécelle | longue crécelle | rien | nulle | bayou:martin_pecheur |  |
| parulines des marais | Protonotaria citrea, Setophaga | oiseau | non | 80 à 190 couples sur la zone | couples | 6-18 | été : présent | forêt inondée | fouillent les branches au-dessus de l'eau | distance (m) : 6 ; type : fuit ; action : branche suivante | tsouit répétés | rien | nulle | bayou:paruline |  |
| cardinal rouge | Cardinalis cardinalis | oiseau | non | 10 à 30 par km2 de levée | couples | 5-20 | été : présent | lisières | sautille dans les haies | distance (m) : 6 ; type : fuit ; action : vole à l'arbre suivant | sifflets clairs | rien (protégé) | nulle | bayou:cardinal |  |
| moqueur polyglotte | Mimus polyglottos | oiseau | non | quelques couples | couples | 0-24 au printemps | été : présent | berges habitées | chante tout un répertoire, attaque les chats | distance (m) : 5 ; type : menace ; action : houspille près du nid | imitations en série | rien (protégé) | nulle | M:passereau |  |
| tourterelle triste | Zenaida macroura | oiseau | non | commune | couples et bandes | 6-19 | été : présent | clairières | picorent au sol, sifflement des ailes | distance (m) : 6 ; type : fuit ; action : envol sifflant | hou-ou plaintif | viande | nulle | M:moineau et tourterelle |  |
| carouge à épaulettes et quiscale | Agelaius phoeniceus, Quiscalus | oiseau | non | nuées | nuées | 6-19 | été : présent | massettes | chantent sur les massettes, nuées au soir | distance (m) : 10 ; type : fuit ; action : nuée qui se lève et se repose | conk-la-rî, grincements | rien (ennemi du riz) | nulle | bayou:carouge |  |
| râle et talève | Rallus, Porphyrio martinica | oiseau | non | quelques-uns | seuls | aube et soir | été : présent | nénuphars | marche sur les nénuphars | distance (m) : 6 ; type : fuit ; action : court dans les herbes | caquets | viande | nulle | bayou:gallinule |  |
| grand pic | Dryocopus pileatus | oiseau | non | 2 à 4 couples | seul ou couple | 6-18 | été : présent | chicots | frappe les chicots, vol onduleux | distance (m) : 20 ; type : fuit ; action : change de tronc | tambour puissant, ricanement | rien | nulle | bayou:pic |  |
| pic à bec ivoire | Campephilus principalis | oiseau | non | 1 couple sur toute la zone | couple | 7-11 | été : présent | vieux cyprès du nord | découverte rare : double coup sec | distance (m) : 30 ; type : fuit ; action : s'envole | double coup sec, cri de trompette d'enfant | rien (rarissime) | nulle | M:pic à bec d'ivoire | encore présent en Louisiane dans les années 1920 et 1930, très rare |
| engoulevent de Caroline | Antrostomus carolinensis | oiseau | non | quelques-uns | seul | crépuscule et nuit | été : présent | levées, la nuit | posé sur les pistes, yeux rouges à la lanterne | distance (m) : 5 ; type : fuit ; action : s'envole au dernier moment | son nom chanté en boucle | rien | nulle | M:engoulevent |  |
| colibri à gorge rubis | Archilochus colubris | oiseau | non | quelques-uns | seuls | 7-19 | été : aux fleurs des lianes | iris et lianes | vol sur place devant les fleurs | distance (m) : 3 ; type : fuit ; action : s'élance ailleurs | bourdonnement, tchip | rien | nulle | M:colibri |  |
| lépisosté alligator | Atractosteus spatula | poisson | non | 5 à 20 | seul | 9-18 | été : présent | chenaux | flotte comme une bûche, vient gober l'air | distance (m) : 4 ; type : fuit ; action : coup de queue ; si provoque : blessé ou acculé : fait face et peut frapper | gobage | pêche : écailles, chair | moyenne | bayou:lepisoste |  |
| choupique (poisson-castor) | Amia calva | poisson | non | commun | seul | 0-24 | été : présent | eaux mortes | dans les eaux mortes | distance (m) : 3 ; type : fuit ; action : file | remous | pêche : chair, œufs | nulle | bayou:poisson (brun) |  |
| barbue et poisson-chat | Ictalurus, Ameiurus, Pylodictis | poisson | non | commune | seuls | nuit | été : présent | fond | au fond, parfois énorme dans le fleuve | distance (m) : 2 ; type : fuit ; action : se renvasent | clapot | pêche : chair | faible | bayou:poisson_chat |  |
| perchaude et crapets | Perca, Lepomis, Pomoxis | poisson | non | bancs | bancs | 6-20 | été : présent | troncs | autour des pontons et des troncs | distance (m) : 2 ; type : fuit ; action : s'écartent | petits sauts | pêche : friture | nulle | bayou:crapet |  |
| achigan (black-bass) | Micropterus | poisson | non | commun | seuls | 6-20 | été : présent | souches | chasse sous les souches, saute | distance (m) : 3 ; type : fuit ; action : file | sauts | pêche : chair | nulle | bayou:crapet (allongé) |  |
| spatulaire | Polyodon spathula | poisson | non | très rare | seul | 0-24 | été : présent | lac | long museau en rame | distance (m) : 5 ; type : fuit ; action : sonde | remous | pêche : caviar | nulle | M:esturgeon (spatule) |  |
| écrevisses | Procambarus, Cambarus, Pacifastacus | autre | non | 1 à 10 par m2 | colonies | soir et nuit | été : présent | fossés et platières | cheminées de boue dans les fossés | distance (m) : 1 ; type : menace ; action : pinces levées puis recul | clapotis | pêche : chair (cuisses d'un repas louisianais) | nulle | bayou:ecrevisse |  |
| chevrettes (crevettes d'eau douce) | Litopenaeus, Macrobrachium | autre | non | nuées | nuées | 0-24 | été : présent | chenaux | sautent devant l'étrave ; au filet | distance (m) : 2 ; type : fuit ; action : bondissent | grésillement | pêche : chair | nulle | bayou:ecrevisse (grise, petite) |  |
| libellules et demoiselles | Anax, Libellula, Calopteryx | insecte | non | nombreuses | seules ou en tandem | 9-18 | été : présent | roseaux | vol saccadé, se posent sur la barque | distance (m) : 1 ; type : fuit ; action : s'écartent | cliquetis d'ailes | rien | nulle | bayou:libellule, demoiselle |  |
| moustiques | Aedes, Anopheles, Culex | insecte | non | nuages | nuages | soir et aube surtout | été : présent | partout | tournent autour de la tête et des lampes | distance (m) : 0 ; type : attaque ; action : piquent ; la moustiquaire et la fumée les éloignent | zonzon aigu | rien | faible | bayou:moustique (particules) |  |
| lucioles | Photinus, Photuris | insecte | non | centaines par ha | essaims | 20-23 | été : présent | berges au soir | clignotent au-dessus des fossés | distance (m) : 1 ; type : fuit ; action : s'écartent | muettes | rien | nulle | bayou:lucioles |  |
| cigales | Neotibicen, Magicicada | insecte | non | chœurs | chœurs | 10-19 | été : présent | cyprès | invisibles dans les arbres | distance (m) : 3 ; type : fuit ; action : se taisent puis s'envolent | crissement qui enfle | rien | nulle | bayou:cigale |  |
| sauterelles, criquets et grillons | Acrididae, Gryllidae | insecte | non | chœurs | innombrables | 0-24 | été : présent | levées | jaillissent devant les pas | distance (m) : 1 ; type : fuit ; action : sautent | stridulations | appât de pêche | nulle | bayou:criquet, sauterelle |  |
| araignées tisseuses | Trichonephila clavipes, Argiope, Araneus | autre | non | 1 toile par 50 m2 | seules | 0-24 | été : présent | entre les troncs | grandes toiles en travers des passages | distance (m) : 0,5 ; type : fuit ; action : monte au bord de la toile | muettes | rien | faible | bayou:araignee |  |
| abeilles et bourdons | Apis, Bombus | insecte | non | quelques essaims | essaims et ruches | 9-18 | été : présent | chicots creux | butinent, ruches des fermes | distance (m) : 1 ; type : ignore ; action : piquent si on renverse la ruche | bourdonnement | miel, cire | faible | bayou:abeille |  |
| fourmis | Camponotus, Atta, Pogonomyrmex | insecte | non | colonnes | colonnes | 6-19 | été : présent | troncs | longues files et fourmilières | distance (m) : 0 ; type : ignore ; action : mordent si on s'y tient | muettes | rien | faible | bayou:fourmi |  |
| papillons de nuit | Saturniidae, Actias luna | insecte | non | aux lanternes | autour des lampes | 20-5 | été : présent | débarcadères | cognent les verres de lanterne | distance (m) : 0 ; type : ignore ; action : aucune | froissements | rien | nulle | bayou:lune |  |
| éphémères | Hexagenia | insecte | non | éclosions | nuées d'éclosion | soir | été : présent | eau | neige d'insectes au-dessus de l'eau, les poissons gobent | distance (m) : 0 ; type : ignore ; action : aucune | friselis des gobages | appât de pêche | nulle | bayou:ephemere |  |
| chiens catahoula | Canis familiaris | mammifère | oui | 3 à 6 | seuls ou avec quelqu'un | 0-24 | été : présent | maisons sur pilotis | trottent, dorment à l'ombre | distance (m) : 4 ; type : approche ; action : viennent flairer, aboient | aboiements | rien (animal de compagnie) | faible | bayou:chien |  |
| chats | Felis catus | mammifère | oui | 3 à 8 | seuls | 0-24 | été : présent | maisons sur pilotis | dorment, se toilettent, chassent les rats | distance (m) : 3 ; type : fuit ; action : s'éloignent ou se laissent caresser | miaulements, ronronnement | rien (animal de compagnie) | nulle | animaux:chat |  |
| poules et coq | Gallus gallus | oiseau | oui | 20 à 40 | basse-cour | 6-19, rentrées la nuit | été : présent | cours sur les levées | grattent, picorent ; le coq chante à l'aube | distance (m) : 2 ; type : fuit ; action : trottent en caquetant | caquets, cocorico | bête d'un habitant (vol) | nulle | M:poule et coq |  |
| canards de ferme | Anas domesticus | oiseau | oui | 10 à 20 | 3 à 15 | 6-19 | été : présent | débarcadères | en file vers la mare | distance (m) : 3 ; type : fuit ; action : dandinent plus vite | coin-coin | bête d'un habitant | nulle | bayou:colvert (blanc) |  |
| cochons | Sus domesticus | mammifère | oui | 5 à 15 | 2 à 20 | 0-24 | été : présent | levées, en liberté | se vautrent ; en liberté au bois avec l'oreille marquée | distance (m) : 4 ; type : ignore ; action : grognent, se poussent | grognements, cris | bête d'un habitant (marque à l'oreille) | faible | M:cochon (dériver de bayou:sanglier) |  |
| vaches et veaux | Bos taurus | mammifère | oui | 0 à 5 | troupeaux de 3 à 40 | 6-20 | été : présent | levées hautes | paissent, ruminent couchées | distance (m) : 4 ; type : ignore ; action : regardent passer | meuglements, sonnailles | bête d'un habitant (délit) | faible | M:vache |  |
| mules | Equus asinus x caballus | mammifère | oui | 2 à 4 | seules ou par paires | 6-23 | été : présent | église du bayou et chemin de levée | tirent charrettes et charrues, attendent tête basse | distance (m) : 3 ; type : ignore ; action : s'ébrouent, tournent la tête | grelots, sabots, braiment | bête d'un habitant | faible | ville:mule |  |

### Chemins

- **chemin de terre** : matière : levée de terre et coquilles au sommet, 1 à 2 m au-dessus de l'eau ; couleur : #92764F ; largeur (m) : 2,8 ; bords : lentilles, palmettos, cyprès
- **sentier** : matière : levée étroite de terre noire ; passerelles de planches au-dessus de l'eau ; couleur : #92764F ; largeur (m) : 0,8 ; bords : iris, genoux de cyprès
- **sente** : matière : trace dans la litière des îlots, noyée par endroits ; couleur : #7E6A48 ; largeur (m) : 0,3 ; bords : palmettos
- **ouvrages** : passerelles de planches sur pieux (0,7 à 1,2 m de large, 0,8 m au-dessus de l'eau), chenaux en pirogue (tracés « pirogues » de monde.json), bacs à la perche sur les grands bayous (M: bac à la perche)
- **reperes** : rubans et bouteilles aux branches pour repérer les chenaux, lanternes aux débarcadères, pieux numérotés

## Villages et fermes

| N° | Nom | Rang | Bloc | X, y | Maisons | Type | Activité |
|---|---|---|---|---|---|---|---|
| V1 | Jubilee Oaks | bourg | R18 | 150, -1225 | 40 | bourg fondé par d'anciens esclaves affranchis | marché de campagne, maçonnerie et plâtre, école |
| V2 | Bayou Oldbank | hameau | Z18 | 4240, -1220 | 10 | village houma le long du bayou | pêche, piégeage, mousse espagnole, vannerie |
| V3 | Waltz Pilings | hameau | X18 | 3234, -1473 | 8 | village de pêcheurs sur pilotis (déjà construit) | pêche, ramassage de la mousse, piégeage |
| V4 | Bluewell Farm | ferme | T17 | 1267, -796 | 1 |  |  |
| V5 | Cracked Bell Farm | ferme | S20 | 743, -2266 | 1 |  |  |
| V6 | Dead Cypress Camp | ferme | W20 | 2507, -2321 | 1 |  |  |
| V7 | Dry Mound Place | ferme | Z20 | 4167, -2408 | 1 |  |  |
| V8 | Gray Mule Place | ferme | AB17 | 5262, -924 | 1 |  |  |
| V9 | Latanier Camp | ferme | V18 | 2092, -1430 | 1 |  |  |
| V10 | Pecan Rise Farm | ferme | AB20 | 5298, -2463 | 1 |  |  |
| V11 | Round Cistern Farm | ferme | AA19 | 4786, -1934 | 1 |  |  |
| V12 | The Dogtrot House | ferme | W17 | 2881, -538 | 1 |  |  |

<details><summary>V1 Jubilee Oaks</summary>

- **id** : b_trois_chenes
- **emprise** : 270
- **maisons** : 40
- **forme** : place
- **type** : bourg fondé par d'anciens esclaves affranchis
- **style** : grande place ronde sous trois chênes, église à deux tours basses, école et salle de la société d'entraide face à face, maisons à galerie sur piliers de brique
- **matériaux** : bois peint, brique faite sur place, bousillage (boue et mousse)
- **couleurs** : #F4EFE2, #3D6B4F, #3C5C99, #9E4B35
- **repère** : nom : les trois grands chênes de la place et les deux tours de l'église ; hauteur (m) : 17
- **activité** : marché de campagne, maçonnerie et plâtre, école
- **publics** : église, école, magasin général, forge, halle du marché, moulin à maïs, bureau de poste, salle de la société d'entraide, assurance d'enterrement, cimetière, puits
- **métiers** : maraîchers, fermiers, maçons, plâtriers, maréchal-ferrant, meunier, couturière, institutrice
- **champs** : maïs, coton, patates douces, potager, pâturage
- **bêtes** : mules, vaches, porcs, poules, dindes
- **communauté** : familles noires propriétaires depuis les années 1870, église, école et société d'entraide
- **habitudes** : cuisine : barbecue à la fosse, feuilles de chou au lard, tarte aux patates douces ; musique : chorales, fanfare de la société, piano de l'école ; fete : la fête de l'Émancipation, avec défilé et barbecue ; marche : samedi, autour des chênes
- **odeurs** : fumée de barbecue, chaux, terre labourée
- **sons** : cloche, chorale, enclume, cris d'écoliers
- **habitants** : Une fierté du pays et des moyens modestes : beaucoup de petites fermes hypothéquées, des métayers des grandes terres voisines qui viennent au marché, quelques artisans réputés jusqu'en ville.
- **eau** : puits
- **poi** : b_trois_chenes

</details>

<details><summary>V2 Bayou Oldbank</summary>

- **id** : h_vieille_rive
- **emprise** : 170
- **maisons** : 10
- **forme** : bayou
- **type** : village houma le long du bayou
- **style** : maisons de bois sur piliers en file sur le bourrelet de terre, quelques abris couverts de palmettes, pirogues creusées dans le cyprès
- **matériaux** : cyprès, palmettes, mousse séchée
- **couleurs** : #8C7A5B, #5F7A52, #B9A77C
- **repère** : nom : les grands chênes du bourrelet et le séchoir à mousse ; hauteur (m) : 12
- **activité** : pêche, piégeage, mousse espagnole, vannerie
- **publics** : chapelle, atelier de pirogues, puits
- **métiers** : pêcheurs, trappeurs, vannières, constructeurs de pirogues
- **champs** : maïs, potager
- **bêtes** : poules, porcs, chiens
- **communauté** : familles houmas, de langue française, chez elles depuis des générations
- **habitudes** : cuisine : poisson, crevettes séchées, semoule de maïs ; musique : accordéon et chant en français ; fete : le repas partagé à la Toussaint ; marche : on va vendre peaux et paniers en pirogue
- **odeurs** : cyprès taillé, mousse sèche, eau
- **sons** : herminette, oiseaux d'eau, rames
- **habitants** : Terres mal reconnues et menacées par les acheteurs ; à montrer comme des voisins au travail, sans costume ni décor de spectacle.
- **eau** : pluie en citerne
- **poi** : h_vieille_rive

</details>

<details><summary>V3 Waltz Pilings</summary>

- **id** : pilotis
- **emprise** : 220
- **maisons** : 8
- **forme** : eau
- **type** : village de pêcheurs sur pilotis (déjà construit)
- **style** : maisons à galeries sur pilotis, pontons, piste de danse de planches
- **matériaux** : cyprès gris, tôle, filets
- **couleurs** : #8D8A80, #6B7F5E, #C9A45C
- **repère** : nom : la piste de danse éclairée sur l'eau ; hauteur (m) : 6
- **activité** : pêche, ramassage de la mousse, piégeage
- **publics** : pontons, piste de danse
- **métiers** : pêcheurs, ramasseurs de mousse, trappeurs
- **champs** : potager en caisses
- **bêtes** : poules sur plateforme, chiens
- **communauté** : cadiens, créoles noirs et métis
- **habitudes** : cuisine : gombo de fruits de mer ; musique : violon et accordéon ; fete : le fais-do-do ; marche : l'épicier en barque
- **odeurs** : vase, café, poisson
- **sons** : grenouilles, accordéon, perches dans l'eau
- **habitants** : On vit de l'eau avec très peu.
- **eau** : pluie en citerne
- **poi** : pilotis

</details>

<details><summary>V4 Bluewell Farm</summary>

- **id** : f00_01
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : abreuvoir sur l'eau
- **métiers** : fermiers
- **champs** : coton, potager, maïs
- **bêtes** : vaches, mules
- **habitants** : Famille noire de métayers. Métayer : la moitié de la récolte au propriétaire, les semences et le reste à crédit au magasin.
- **statut** : métayer
- **eau** : eau courante voisine

</details>

<details><summary>V5 Cracked Bell Farm</summary>

- **id** : f00_07
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : puits
- **métiers** : fermiers
- **champs** : potager, pâturage, maïs
- **bêtes** : dindes, porcs
- **habitants** : Famille noire de métayers. Métayer : la moitié de la récolte au propriétaire, les semences et le reste à crédit au magasin.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V6 Dead Cypress Camp</summary>

- **id** : f10_03
- **emprise** : 70
- **maisons** : 1
- **forme** : cour
- **style** : cabane de bousillage et de planches sur une butte, galerie, pirogue
- **matériaux** : cyprès, bousillage, palmettes
- **couleurs** : #8D8A80, #6B7F5E
- **publics** : abreuvoir sur l'eau
- **métiers** : pêcheurs, trappeurs
- **champs** : maïs, potager
- **bêtes** : poules, chiens, porcs
- **habitants** : Famille cadienne de trappeurs.
- **statut** : occupant sans titre
- **eau** : eau courante voisine

</details>

<details><summary>V7 Dry Mound Place</summary>

- **id** : f10_02
- **emprise** : 70
- **maisons** : 1
- **forme** : cour
- **style** : cabane de bousillage et de planches sur une butte, galerie, pirogue
- **matériaux** : cyprès, bousillage, palmettes
- **couleurs** : #8D8A80, #6B7F5E
- **publics** : abreuvoir sur l'eau
- **métiers** : pêcheurs, trappeurs
- **champs** : maïs, potager
- **bêtes** : chiens, porcs
- **habitants** : Famille créole noire, pêche et mousse, presque pas d'argent.
- **statut** : occupant sans titre
- **eau** : eau courante voisine

</details>

<details><summary>V8 Gray Mule Place</summary>

- **id** : f00_04
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : puits
- **métiers** : fermiers
- **champs** : potager, maïs, coton
- **bêtes** : porcs, mules, dindes
- **habitants** : Famille noire de métayers. Métayer : la moitié de la récolte au propriétaire, les semences et le reste à crédit au magasin.
- **statut** : métayer
- **eau** : puits

</details>

<details><summary>V9 Latanier Camp</summary>

- **id** : f10_01
- **emprise** : 70
- **maisons** : 1
- **forme** : cour
- **style** : cabane de bousillage et de planches sur une butte, galerie, pirogue
- **matériaux** : cyprès, bousillage, palmettes
- **couleurs** : #8D8A80, #6B7F5E
- **publics** : abreuvoir sur l'eau
- **métiers** : pêcheurs, trappeurs
- **champs** : maïs, potager
- **bêtes** : chiens, porcs, poules
- **habitants** : Famille créole noire, pêche et mousse, presque pas d'argent.
- **statut** : occupant sans titre
- **eau** : eau courante voisine

</details>

<details><summary>V10 Pecan Rise Farm</summary>

- **id** : f00_05
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : abreuvoir sur l'eau
- **métiers** : fermiers
- **champs** : potager, canne, coton
- **bêtes** : porcs, mules
- **habitants** : Famille noire de métayers. Métayer : la moitié de la récolte au propriétaire, les semences et le reste à crédit au magasin.
- **statut** : métayer
- **eau** : eau courante voisine

</details>

<details><summary>V11 Round Cistern Farm</summary>

- **id** : f00_15
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : abreuvoir sur l'eau
- **métiers** : fermiers
- **champs** : patates douces, maïs, potager
- **bêtes** : mules, porcs, poules
- **habitants** : Petite famille cadienne propriétaire, peu d'argent, beaucoup de bras.
- **statut** : propriétaire
- **eau** : eau courante voisine

</details>

<details><summary>V12 The Dogtrot House</summary>

- **id** : z08_maison_galerie
- **emprise** : 80
- **maisons** : 1
- **forme** : cour
- **style** : deux corps de rondins sous un même toit, couloir ouvert
- **matériaux** : rondins, bardeaux
- **couleurs** : #7A5C40, #C4B08A
- **publics** : puits
- **métiers** : fermiers
- **champs** : maïs, patates douces
- **bêtes** : porcs, chiens, poules
- **habitants** : Une famille de petits fermiers qui gemme les pins l'hiver.
- **statut** : propriétaire
- **eau** : puits
- **poi** : z08_maison_galerie

</details>

## Haut lieu

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| H1 | Cypress Cathedral | W19 | 2665, -1614 | 60 | Deux rangs serrés de cyprès géants, pieds évasés et genoux, qui se referment en voûte au-dessus d'un chenal noir ; la mousse pend jusqu'aux chapeaux. Ces arbres ont échappé à la coupe parce que leur cœur est creux (la nef des cyprès, déjà construite dans le bayou). | Aigrettes à l'aube, rayons dans la brume vers 8 h, silence et clapotis à midi ; lucioles et chouette rayée après 20 h, une pirogue à lanterne qui passe. | précisé |

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | Bayou Oldbank | Z18 | 4240, -1220 | 170 | Hameau de 10 maisons : village houma le long du bayou. Repère : les grands chênes du bourrelet et le séchoir à mousse. Activité : pêche, piégeage, mousse espagnole, vannerie. Style : maisons de bois sur piliers en file sur le bourrelet de terre, quelques abris couverts de palmettes, pirogues creusées dans le cyprès. Bâtiments : chapelle, atelier de pirogues et puits. Terres mal reconnues et menacées par les acheteurs ; à montrer comme des voisins au travail, sans costume ni décor de spectacle. | Herminette, oiseaux d'eau, rames ; odeurs : cyprès taillé, mousse sèche, eau. Cuisine : poisson, crevettes séchées, semoule de maïs ; musique : accordéon et chant en français ; fête : le repas partagé à la Toussaint ; marché : on va vendre peaux et paniers en pirogue. | précisé |
| L2 | Drum Islet | W18 | 2930, -1315 | 35 | Un îlot entre de grands cyprès : poteau central, autel fleuri, vévé de farine au motif inventé, trois tambours. Déjà construit ; un culte y a lieu à l'écart, et il se montre avec respect. | De 19 h 30 à 5 h, officiante, tambourinaires et danseurs en blanc ; les tambours se taisent quand on approche. De jour, cendres froides et oiseaux. | précisé |
| L3 | Heron Island | X17 | 3120, -700 | 60 | Des cyprès presque nus couverts de nids, aigrettes blanches et spatules roses sur les branches. Déjà construite : la colonie niche là parce que l'eau tout autour écarte les ratons. | Vacarme de la colonie au lever et au coucher ; départ par bandes le matin, retour vers 18 h, sommeil la nuit. | précisé |
| L4 | Jubilee Oaks | R18 | 150, -1225 | 270 | Bourg de 40 maisons : bourg fondé par d'anciens esclaves affranchis. Repère : les trois grands chênes de la place et les deux tours de l'église. Activité : marché de campagne, maçonnerie et plâtre, école. Style : grande place ronde sous trois chênes, église à deux tours basses, école et salle de la société d'entraide face à face, maisons à galerie sur piliers de brique. Bâtiments : église, école, magasin général, forge, halle du marché, moulin à maïs, bureau de poste, salle de la société d'entraide, assurance d'enterrement, cimetière et puits. Une fierté du pays et des moyens modestes : beaucoup de petites fermes hypothéquées, des métayers des grandes terres voisines qui viennent au marché, quelques artisans réputés jusqu'en ville. | Cloche, chorale, enclume, cris d'écoliers ; odeurs : fumée de barbecue, chaux, terre labourée. Cuisine : barbecue à la fosse, feuilles de chou au lard, tarte aux patates douces ; musique : chorales, fanfare de la société, piano de l'école ; fête : la fête de l'Émancipation, avec défilé et barbecue ; marché : samedi, autour des chênes. | précisé |
| L5 | Our Lady of the Bayou | U19 | 1850, -1950 | 60 | Une chapelle de bois blanc à rosace sur la seule butte, entourée de caveaux chaulés et de croix de cyprès que l'eau gagne. Les gens du marais enterrent au-dessus du sol et viennent prier en barque (la chapelle oubliée et son cimetière, déjà construits). | Cloche le dimanche à 9 h et pirogues en file ; en semaine, une femme en sombre change les fleurs, tourterelles. Funérailles sur l'eau à l'aube, trompette lente. | précisé |
| L6 | Swallowed Sugar Works | X20 | 3130, -2140 | 40 | Murs de brique ouverts sur le ciel, cheminée prise par les figuiers, chaudières de fonte pleines d'eau de pluie. Déjà construite ; une petite habitation exploitée autrefois par des gens réduits en esclavage, rendue au marais. | Figues mûres picorées par les moqueurs en été, chauves-souris qui sortent à la brune ; aucun bruit d'homme. | précisé |
| L7 | Waltz Pilings | X18 | 3234, -1473 | 220 | Un village de maisons à galeries sur pilotis, pontons de planches, pirogues attachées, filets et lampes. Pêcheurs, ramasseurs de mousse et trappeurs vivent ici de l'eau, avec peu (le village sur pilotis, déjà construit). Repère : la piste de danse éclairée sur l'eau. Activité : pêche, ramassage de la mousse, piégeage. Style : maisons à galeries sur pilotis, pontons, piste de danse de planches. | Départ des barques à 5 h, linge et ramendage le jour, café à 16 h ; le soir, fais-do-do sur la piste de planches, violon et accordéon jusqu'à minuit, grenouilles. Cuisine : gombo de fruits de mer ; musique : violon et accordéon ; fête : le fais-do-do ; marché : l'épicier en barque. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Banjo Gallery | X20 | 3410, -2460 | 20 | Une maison de planches non peintes, galerie basse, chaises paillées, banjo et accordéon pendus au mur. On s'y retrouve le soir. | Musique de 19 h à 23 h, café sur le feu, moustiques chassés à la palme ; le matin, seuls les coqs. | précisé |
| 2 | Barnstormer's Meadow | R19 | 280, -1940 | 30 | Un biplan de toile au repos, manche à air sur une perche, bidons et une pancarte pour des baptêmes de l'air. Des aviateurs forains vont de pré en pré. | Moteur et passages bas certains après-midi, badauds ; mécanicien dormant sous l'aile à midi. | précisé |
| 3 | Basket Woman's Arbor | R20 | 495, -2445 | 20 | Un abri de palmes, paniers ronds et plats en tressage, gousses de sassafras à piler pour le filé. Un savoir autochtone ; les paniers et la poudre se vendent au marché. | Une femme et sa fille tressent le matin ; pilon sourd, odeur de sassafras. | précisé |
| 4 | Bayou Oak Lane | V19 | 2045, -1890 | 20 | De vieux chênes se rejoignent au-dessus du sentier, leurs branches lourdes de mousse et de fougères. Déjà construite : c'est l'entrée ombreuse entre le village et l'église. | Écureuils et geais le jour, chouette rayée après 20 h ; la mousse bouge au moindre souffle. | précisé |
| 5 | Belle Aurore Wreck | Z18 | 4030, -1460 | 30 | Un bateau à aubes couché dans la vase, roue à demi noyée, jeunes cyprès poussant à travers le pont. Déjà construit ; une crue l'a laissé là quand le chenal a changé de lit. | Anhingas qui sèchent leurs ailes sur la cheminée, grincements du bois au vent ; lucioles dans les cabines la nuit. | précisé |
| 6 | Blue Crab Cars | W20 | 2575, -2460 | 20 | Une rangée de casiers grillagés empilés sur un ponton, bouchons de liège et cordes, un baquet de crabes bleus. L'été est la saison. | Levée des casiers à 6 h ; claquements de pinces, mouettes venues du sud, odeur d'appât. | précisé |
| 7 | Blue Flag Channel | U18 | 1945, -1135 | 25 | Une coulée étroite bordée d'iris de Louisiane encore fleuris par places, pirogue peinte coincée au fond. L'ombre garde l'eau fraîche. | Abeilles le matin, couleuvre d'eau qui traverse, rainettes au soir. | précisé |
| 8 | Bousillage Oven | U20 | 1970, -2365 | 15 | Un four de terre et de mousse sur un socle de planches, abrité d'un petit toit, pelle à pain appuyée. Plusieurs maisons le partagent. | Allumé à 5 h le samedi, odeur de pain à 9 h ; femmes, paniers, chien qui espère. | précisé |
| 9 | Channel Bell | U18 | 1990, -1280 | 12 | Une cloche de bronze sous un chevalet, au bord d'un carrefour d'eau, avec une corde verdie. On la sonne les jours de brouillard pour ramener les pêcheurs. | Muette par beau temps ; à l'aube brumeuse, trois coups toutes les minutes et des voix qui répondent. | précisé |
| 10 | Cow Pasture Diamond | S20 | 645, -2380 | 40 | Un diamant tracé dans l'herbe, grillage de fortune, un banc et une planche à craie pour les points. Les équipes de quartier s'y affrontent le dimanche. | Cris et claquement de batte le dimanche après-midi ; en semaine, des gamins et un chien. | précisé |
| 11 | Crates Under the Knees | X20 | 3195, -2455 | 12 | Trois caisses de bois sans marque, calées entre des genoux de cyprès et couvertes de palmes. La côte et les bayous servent à faire entrer l'alcool. | Un raton les renifle à la nuit ; vers 2 h, parfois une lanterne et un bruit de rame. | précisé |
| 12 | Cypress Log Raft | X17 | 3115, -880 | 30 | De longues grumes de cyprès enchaînées dans le chenal, avec une cabane de toile posée dessus. Elles attendent la remorque vers la scierie. | Un gardien fait son café à 6 h et à 18 h ; choc sourd des troncs, hérons qui marchent dessus. | précisé |
| 13 | Fisherman's Shanty | V19 | 2175, -1505 | 20 | Une cabane sur pilotis, verveux et filets pendus, une lampe à pétrole à la fenêtre. Déjà construite ; le pêcheur vend son poisson au village. | Un homme raccommode ses filets à 6 h et à 17 h ; chat sur la galerie, lampe allumée toute la nuit. | précisé |
| 14 | Frogger's Lamp | V20 | 2135, -2470 | 15 | Une pirogue avec lampe de tête en laiton, sacs de toile mouillés et longue épuisette, amarrée à la levée. La chasse aux ouaouarons se fait de nuit. | De 21 h à 2 h, la lumière balaie les berges et le chœur se tait par à-coups ; de jour, les sacs sèchent. | précisé |
| 15 | Green Houseboat | Z17 | 4130, -885 | 25 | Une cabane peinte en vert posée sur un chaland, linge sur le toit, pots de fleurs, passerelle d'une planche. Des familles vivent sur l'eau et suivent la pêche. | Fumée du poêle à 6 h et 18 h, mère qui étend le linge, enfant qui pêche de la fenêtre. | précisé |
| 16 | High Water Cross | U18 | 1800, -1090 | 12 | Une croix de fer sur un tronc marqué de traits de crues, avec les années peintes. Elle rappelle les gens et les bêtes pris par l'eau. | Silence ; un passant y accroche parfois une branche de laurier, grive au soir. | précisé |
| 17 | Humpback Bridge | V20 | 2080, -2215 | 15 | Une arche de bois gris au-dessus du chenal, garde-corps poli par les mains. Déjà construit dans le bayou : les pirogues passent dessous sans que l'on se baisse, ou presque. | Des enfants pêchent à la ficelle l'après-midi ; tortues sur les pieux, clapotis sous les planches. | précisé |
| 18 | Hyacinth Barge | V20 | 2300, -2120 | 25 | Une barge à fond plat chargée de jacinthes d'eau arrachées à la fourche, le chenal dégagé derrière elle. La plante, arrivée dans les années 1880, bouche les bayous et il faut la tirer sans cesse. | Deux hommes au travail de 6 h à 11 h ; éclaboussures, sifflotements, aigrettes qui suivent pour les insectes. | précisé |
| 19 | Lightning Bug Glade | V18 | 2465, -1370 | 30 | Une trouée d'herbe entre les troncs, sèche et plate, où l'eau n'arrive pas. Déjà construite : à la nuit tombée, les lucioles s'allument par vagues. | Grillons et crapauds de 20 h à minuit ; de jour, un cerf de Virginie à l'aube. | précisé |
| 20 | Lost Walkway | X18 | 3145, -1045 | 30 | Des planches sur pieux filent entre les cyprès au ras de l'eau noire, avec des lames manquantes. Déjà construite ; elle servait aux bûcherons et ne mène plus qu'aux pêcheurs. | Araignées dans les rais de lumière le matin, plouf des ragots d'eau, grenouilles à la tombée du jour. | précisé |
| 21 | Moss Curing Yard | V18 | 2025, -1485 | 20 | Des fils tendus et des tas de mousse espagnole qui noircit au soleil, une barque pleine et une presse à balles en bois. Des familles pauvres, noires et créoles, la vendent au poids pour bourrer les matelas des autres. | Une famille au travail le matin : perches à crochet, fourches ; odeur de foin humide, rires d'enfants. | précisé |
| 22 | Muskrat Trapper's Camp | Z18 | 4054, -1328 | 25 | Une cabane de planches sur la butte, des formes à peaux vides empilées sous l'auvent, une pirogue tirée au sec. La fourrure de rat musqué se récolte l'hiver : en été, on répare. | Un homme goudronne sa pirogue vers 8 h ; fumée d'un pot contre les moustiques au soir, chien couché. | précisé |
| 23 | Notched Stumps | Z17 | 4020, -780 | 30 | D'énormes souches de cyprès coupées à hauteur d'épaule, avec les entailles où s'enfonçaient les planches des abatteurs, rayonnant autour d'une saignée d'eau droite. La forêt ancienne a été exploitée ici. | Pics et troglodytes, tortues dans la saignée ; au couchant, les souches se découpent en orange. | précisé |
| 24 | Old Granddaddy's Bank | Z18 | 4363, -1044 | 30 | Une coulée de vase lisse et un nid de feuilles en tas au bord de l'eau : un très gros alligator vit là. Les habitants ont planté un pieu peint en rouge pour prévenir. | Il se chauffe de 9 h à 16 h et glisse à l'eau à l'approche ; la nuit, deux points rouges à la lanterne. | précisé |
| 25 | Old Watchdog's Grave | W18 | 2630, -1440 | 8 | Une croix basse et une planche peinte d'un prénom de chien, une chaîne rouillée et une écuelle. Une famille l'a enterré sur la seule butte sèche. | Fleurs fraîches certains dimanches ; merles et silence. | précisé |
| 26 | Painter's Easel | U19 | 1845, -1780 | 12 | Un chevalet, un pliant, une toile à demi peinte des troncs dans la brume, boîte de couleurs ouverte. Les artistes de la ville viennent au marais pour sa lumière. | Une femme en chapeau de paille peint de 6 h à 9 h ; elle chasse les moustiques et ne parle guère. | précisé |
| 27 | Palmetto Smoke | Z18 | 4184, -1012 | 20 | Sous une bâche, un alambic de cuivre, des fûts et des sacs de sucre, à l'écart de tout chemin. La Prohibition a envoyé les distillateurs au fond du marais. | Feu couvert la nuit seulement, homme qui siffle deux notes en guise d'alerte puis s'efface ; de jour, mouches sur les fûts. | précisé |
| 28 | Perched Hay Barn | V20 | 2125, -2070 | 20 | Un fenil perché sur quatre hauts pilotis, échelle relevée, barque suspendue dessous. On met le maïs et les poules à l'abri des montées d'eau. | Poules qui montent au perchoir à 19 h, coq à 5 h, bruit de grain qu'on vanne. | précisé |
| 29 | Pirogue Mail Post | V18 | 2330, -1440 | 12 | Un pieu au milieu de l'eau portant une boîte de fer et un petit drapeau de bois. Le courrier arrive aux maisons isolées par barque. | Le facteur passe vers 10 h en sonnant une corne ; martin-pêcheur perché sur la boîte le reste du temps. | précisé |
| 30 | Pirogue Maker's Shed | V19 | 2130, -1765 | 20 | Un abri de palmes, un tronc de cyprès à moitié creusé, copeaux frais, herminettes et une pirogue neuve sur tréteaux. Le charpentier, un homme noir dont on reconnaît les coques à dix lieues, travaille sur commande. | Un vieil artisan et un apprenti de 7 h à 11 h puis de 16 h à 19 h ; coups d'herminette sourds, odeur de résine. | précisé |
| 31 | Poled Ferry | U19 | 1975, -1700 | 20 | Un radeau de madriers tiré à la main sur un câble, avec sa cloche pendue à un piquet. Le bayou est trop large ici pour un pont de planches. | Le passeur dort sur une chaise entre 12 et 14 h ; on sonne, il se lève. Grincement du câble, grenouilles. | précisé |
| 32 | Scholars' Landing | W20 | 2990, -2445 | 20 | Un ponton avec quatre petites pirogues attachées et un banc couvert, des ardoises oubliées. Les enfants du marais vont à l'école en barque. | Départ à 7 h, retour à 15 h 30 : cris, pagaies qui cognent ; le reste du jour, des tortues sur les barques. | précisé |
| 33 | Shell Hummock | X18 | 3047, -1286 | 30 | Un tertre de coquilles blanches coiffé de chênes, seul relief à la ronde. Des peuples autochtones l'ont élevé bien avant la ville ; on le traverse avec respect. | Vent dans les chênes, lézards, odeur sèche à midi ; un daim s'y réfugie quand l'eau monte. | précisé |
| 34 | Showman's Wagon | S20 | 810, -2445 | 20 | Un chariot peint à auvent, cage à perroquet, affiches d'un spectacle inventé, mule dételée. Les forains attendent la fête suivante. | Orgue de Barbarie essayé au soir, linge, feu de camp. | précisé |
| 35 | Storm-Split Cypress | W18 | 2950, -1465 | 20 | Un tronc énorme ouvert en deux, noirci, où l'on peut entrer debout ; des fougères neuves au pied. Les orages d'été frappent les plus hauts. | Chauves-souris dans la fente au crépuscule, pic à bec clair le matin. | précisé |
| 36 | Swamp Bottle Tree | V18 | 2095, -1055 | 15 | Un jeune arbre mort coiffé de bouteilles bleues et de chiffons noués, au départ d'un chenal. Il sert de repère ; certains y mettent aussi une protection. | Les bouteilles sifflent par vent du sud et jettent des éclats bleus au couchant. | précisé |
| 37 | The Dogtrot House | W17 | 2881, -538 | 25 | Ferme de rondins en deux corps sous un même toit, large passage ouvert au milieu, cour de sable balayé sans un brin d'herbe, puits à balancier, lits de fleurs dans des pneus et des bassines. Le couloir fait courant d'air l'été. | À l'aube, fumée de la cuisine ; à midi, sieste dans le passage, deux chiens ; le soir, violon et lampe à pétrole. | précisé |
| 38 | Trading Boat | V19 | 2495, -1695 | 25 | Un chaland couvert d'un auvent, sacs de riz, bidons de pétrole, rouleaux de corde et bocaux de bonbons. Il ravitaille les camps que la route n'atteint pas. | Passe le mardi et le vendredi matin avec une trompe ; femmes en pirogue qui marchandent, enfants aux bonbons. | précisé |
| 39 | Tupelo Honey Stand | AB19 | 5015, -1730 | 25 | Des caisses blanches alignées sur une estrade au-dessus de la vase, enfumoir posé. Le tupélo donne un miel clair qu'on vend au marché. | Bourdonnement continu de 7 h à 18 h, apiculteur voilé le matin. | précisé |
| 40 | Turtle Crawl | W20 | 2790, -2440 | 20 | Un enclos de piquets à demi immergé où tournent des tortues happantes, avec une trappe et une épuisette. On les vend aux restaurants de la ville pour la soupe. | Nourries vers 17 h de têtes de poisson ; remous, odeur forte, un garçon qui compte. | précisé |
| 41 | Virgin in the Cypress | V18 | 2215, -1165 | 12 | Une statuette dans le creux d'un tronc, lampe rouge et rubans, une planche pour poser des fleurs. Les gens d'eau la saluent en passant. | Un pêcheur se signe à l'aube ; la petite lampe reste visible la nuit, grenouilles autour. | précisé |
| 42 | White Ibis Rookery | Z17 | 4430, -900 | 40 | Des buissons de saules dans une mare peu profonde, blanchis de fientes et pleins d'ibis au bec courbe. L'eau basse les nourrit. | Grognements et battements d'ailes toute la journée, arrivée en lignes vers 18 h. | précisé |
| 43 | Yellow Lotus Lake | U19 | 1860, -1600 | 45 | Des centaines de lotus jaunes ouverts sur une eau claire, à l'écart du courant. Déjà construit ; on n'y vient qu'en pirogue. | Libellules et rainettes à midi, poissons qui sautent au soir ; des femmes cueillent les graines en été. | précisé |

## Blocs

<details><summary>44 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux | Eaux |
|---|---|---|---|---|---|
| R17 | jouable | 9 à 92 | 100 % | campagne 68 %, lac 32 % |  |
| S17 | jouable | 0 à 54 | 85 % | campagne 86 %, bayou 12 % | rivière 13 % |
| T17 | jouable | 0 à 46 | 77 % | campagne 69 %, bayou 31 % | rivière 17 %, bayou 6 % |
| U17 | jouable | 0 à 15 | 71 % | campagne 41 %, bayou 59 % | bayou 29 % |
| V17 | jouable | 0 à 19 | 56 % | campagne 9 %, bayou 88 % | bayou 44 % |
| W17 | jouable | 0 à 33 | 78 % | pins 25 %, bayou 75 % | bayou 22 % |
| X17 | jouable | 0 à 35 | 68 % | pins 25 %, bayou 72 % | bayou 31 % |
| Y17 | jouable | 0 à 34 | 68 % | campagne 42 %, pins 5 %, bayou 53 % | rivière 7 %, bayou 24 % |
| Z17 | jouable | 0 à 24 | 93 % | campagne 59 %, bayou 41 % | bayou 7 % |
| AA17 | jouable | 7 à 14 | 100 % | campagne 96 % |  |
| AB17 | jouable | 8 à 15 | 100 % | campagne 80 %, plage 20 % |  |
| R18 | jouable | 0 à 20 | 90 % | campagne 65 %, bayou 35 % | bayou 10 % |
| S18 | jouable | 0 à 9 | 57 % | campagne 6 %, bayou 94 % | bayou 43 % |
| T18 | jouable | 0 à 5 | 24 % | bayou 100 % | rivière 10 %, bayou 65 % |
| U18 | jouable | -2 à 2 | 38 % | bayou 100 % | rivière 20 %, bayou 42 % |
| V18 | jouable | 0 à 2 | 70 % | bayou 100 % | bayou 29 % |
| W18 | jouable | 0 à 2 | 60 % | bayou 100 % | bayou 40 % |
| X18 | jouable | -2 à 2 | 53 % | bayou 100 % | rivière 13 %, bayou 34 % |
| Y18 | jouable | -3 à 3 | 42 % | bayou 100 % | rivière 30 %, bayou 28 % |
| Z18 | jouable | -3 à 7 | 60 % | bayou 99 % | rivière 3 %, bayou 37 % |
| AA18 | jouable | 0 à 8 | 91 % | campagne 42 %, bayou 58 % | bayou 9 % |
| AB18 | jouable | 7 à 12 | 100 % | campagne 99 % |  |
| R19 | jouable | 0 à 20 | 96 % | campagne 78 %, bayou 22 % | bayou 4 % |
| S19 | jouable | 0 à 9 | 62 % | bayou 100 % | bayou 38 % |
| T19 | jouable | 0 à 4 | 55 % | bayou 100 % | bayou 45 % |
| U19 | jouable | -2 à 2 | 52 % | bayou 100 % | rivière 2 %, bayou 46 % |
| V19 | jouable | -2 à 2 | 52 % | bayou 100 % | rivière 22 %, bayou 27 % |
| W19 | jouable | -2 à 2 | 32 % | bayou 100 % | rivière 22 %, bayou 46 % |
| X19 | jouable | -2 à 2 | 51 % | bayou 100 % | rivière 14 %, bayou 35 % |
| Y19 | jouable | -2 à 2 | 62 % | bayou 100 % | rivière 2 %, bayou 36 % |
| Z19 | jouable | -3 à 4 | 45 % | bayou 100 % | rivière 35 %, bayou 21 % |
| AA19 | jouable | -3 à 8 | 72 % | campagne 31 %, bayou 69 % | rivière 10 %, bayou 19 % |
| AB19 | jouable | 7 à 12 | 100 % | campagne 99 % |  |
| R20 | jouable | 9 à 20 | 100 % | campagne 100 % |  |
| S20 | jouable | 0 à 10 | 100 % | campagne 73 %, bayou 27 % |  |
| T20 | jouable | 0 à 9 | 66 % | campagne 32 %, bayou 68 % | bayou 34 % |
| U20 | jouable | 0 à 8 | 60 % | campagne 11 %, bayou 89 % | bayou 40 % |
| V20 | jouable | 0 à 6 | 55 % | bayou 100 % | bayou 45 % |
| W20 | jouable | 0 à 6 | 62 % | bayou 97 % | bayou 38 % |
| X20 | jouable | 0 à 6 | 74 % | bayou 92 %, faubourgs 8 % | bayou 26 % |
| Y20 | jouable | 0 à 8 | 56 % | bayou 88 %, faubourgs 12 % | bayou 44 % |
| Z20 | jouable | -1 à 8 | 83 % | campagne 34 %, bayou 62 % | bayou 17 % |
| AA20 | jouable | -3 à 9 | 76 % | campagne 99 % | rivière 24 % |
| AB20 | jouable | -3 à 9 | 62 % | campagne 94 %, plage 6 % | rivière 38 % |

</details>
