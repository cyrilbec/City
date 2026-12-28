# La grande carte

Demandes du 26/12 : « il faut prévoir de lier les zones créées, le joueur doit pouvoir se balader sans rechargement » ; « on va laisser tomber les histoires pour le moment. Je veux une grande carte cohérente. mets de l'eau autour de la carte pour éviter que le joueur puisse sortir ».

État : **carte version 5 validée le 26/12** (« oui, je valide la carte avec des saisons variées séparées. Prévois des transitions progressives entre les zones. Il faut que ce soit crédible »). Rien de construit dans Unreal. Les sections avant « Version 5 » sont l'historique des propositions ; en cas d'écart, la version 5 fait foi.

Documentation complète des 19 zones, avec un plan par zone : [zones/README.md](zones/README.md).

## Disposition (nord en haut)

Une seule région d'environ 6 km (est-ouest) sur 7,5 km (nord-sud), fermée au nord par des montagnes infranchissables et par l'eau à l'ouest, à l'est et au sud. Schéma : `out/carte/plan_grande_carte.png`.

```
     ^^^^^^^^ MONTAGNES TRÈS HAUTES, INACCESSIBLES ^^^^^^^^
~~~        HAUTES MONTAGNES, lac gelé                  ~~~
~~~        MONTS DE LA BRUME (lac, chute)              ~~~
~~~        piémont : la route qui monte                ~~~
~~~   campagne          BAYOU et marais                ~~~
~~~                     Esplanade                      ~~~
~~~  ROUTE DU FLEUVE — GARDEN DISTRICT — VIEUX CARRÉ   ~~~
~~~~~~~~~~~~~~~~~~~~~~~~ le Mississippi ~~~~~~~~~~~~~~~~~~
```

## Transitions (demandées le 26/12 : « ajoute les zones de transition réalistes »)

Aucune zone ne commence d'un coup : la végétation, le bâti, le relief et les sons changent peu à peu sur la longueur de la transition.

| | Entre | Ce qu'on traverse |
|---|---|---|
| A | ville → bayou (Esplanade) | maisons créoles qui s'espacent, chênes du terre-plein, puis pelouses au bord du bayou |
| B | ville → Garden District (avenue St. Charles) | brique et commerces, puis maisons de plus en plus grandes avec jardins, chênes sur les voies |
| C | Garden District → route du fleuve | village de la levée : maisons « shotgun », entrepôts, puis premiers champs de canne |
| D | bayou → monts (piémont) | roseaux, terre ferme, pinèdes, fermes et pâturages qui montent |
| E | route du fleuve → monts (collines, à l'ouest) | champs, prairies, bois mêlés, entrée de vallée ; ferme la boucle |
| F | monts → hautes montagnes | feuillus, sapins, alpages, éboulis, neige |

Le centre de la région est une campagne de prés et de bois.

## Zones et liaisons

| Zone | Taille actuelle | Place | Liaison |
|---|---|---|---|
| Vieux Carré | 1 420 × 660 m | sud-est, sur le fleuve | centre du jeu |
| Garden District | 400 × 146 m | à l'ouest de la ville | tramway |
| Route du fleuve | environ 2,5 km | à l'ouest du Garden District, le long du fleuve | camionnette, mule, à pied |
| Bayou | 1 000 × 800 m | au nord de la ville | Esplanade, puis barque |
| Monts de la Brume | environ 2,5 × 1,5 km | au nord du bayou | route qui monte à travers le piémont |
| Hautes montagnes (à créer) | environ 1,5 × 1,5 km | extrême nord | sentier depuis les monts |

## Les bords

Demandé le 26/12 : « le haut de la carte est une zone montagneuse, des montagnes très hautes inaccessibles empêcheront le joueur de sortir de la carte et sur les côtés et le sud, il faut de l'eau ».

- **Nord** : de très hautes montagnes d'une rive à l'autre. Depuis le 28/12 on s'y promène (section « Relief travaillé ») ; leur versant nord tombe dans la mer, que l'on voit du Seaward Balcony. C'est la mer, et non un mur, qui ferme la carte.
- **Ouest, est, sud** : de l'eau jusqu'à l'horizon (le Mississippi au sud), rives lointaines dans la brume, sans détail ; au large, les îles (« Îles du large »), la limite passant au-delà.
- On entre dans l'eau jusqu'à la taille environ, pas plus loin. Les barques font demi-tour avec le courant.
- Une limite invisible double le tout par sécurité, au pied des parois comme dans l'eau.

## Ordre des travaux

| Lot | Contenu |
|---|---|
| C1 | Terre et eau de toute la région, côtes, limites ; le Vieux Carré posé à sa place ; mesures (mémoire vidéo, à-coups) |
| C2 | Bayou et Garden District posés dans la région, trajets réels, un seul ciel, une seule heure, un seul temps |
| C3 | Route du fleuve et monts de la Brume, route du piémont |
| C4 | Hautes montagnes et lac gelé, construits directement dans la grande carte |
| C5 | Menu, carte et boussole ; départs en camionnette remplacés par les trajets |

À décider en C1 : niveaux chargés en fond ou carte unique World Partition (essai et mesure).

## Variante « paysages » (proposée le 26/12, à valider)

Demande : « que proposes-tu comme carte pour un maximum de diversité et de beauté des paysages et de la nature ? ». Schéma : `out/carte/plan_grande_carte_v2.png`. Mêmes bords et mêmes transitions, plus :

- **Une rivière d'un bout à l'autre**, du lac gelé à la mer : elle relie les zones et guide la balade.
- **7 Gorges** (canyon, rapides, cascades, ponts suspendus, grottes), **8 Forêt des géants**, **9 Prairies fleuries**, **10 Plages** (côte est, dunes, phare, îlots), **11 Delta et lagunes** (ouest).
- Falaises sur les côtes nord-est et nord-ouest.
- Contrastes de saison par zone (neige en altitude, automne aux monts, fleurs dans les prairies) : choix de jeu.

## Grande échelle, à la taille de RDR2 (proposée le 26/12, à valider)

Demande : « améliore encore la carte, elle doit être grande comme celle de rdr2 ». Schéma : `out/carte/plan_grande_carte_v4.png` (étoiles : haut lieu de chaque zone, fiches dans `docs/CARTE_ZONES.md`), refait par `python tools/carte_apercu.py`. Environ 9,5 × 10 km, 73 km² à parcourir (RDR2 : environ 75 km² d'après les estimations des joueurs). Remplace les deux schémas précédents s'il est validé.

- Quinze zones : hautes montagnes et lac gelé, fjords, forêt des géants, monts de la Brume, gorges, terres rouges, grand lac, pinèdes et tourbières, prairies fleuries, bayou, delta, route du fleuve, Garden District, Vieux Carré, plages.
- Lieux à découvrir (village des fjords, refuge, camp de trappeurs, mine, ranch, bourg de la gare, fort, port, phare, etc.), routes, sentiers, voie ferrée en boucle, rivières du lac gelé à la mer.
- Ce que cette taille impose : relief et nature produits par des règles (comme `tools/montagne_plan.py`), le détail à la main concentré sur les lieux ; chargement par cases et vues lointaines (World Partition, HLOD) ; une monture ou les téléportations pour les longs trajets ; place disque à surveiller.
- Ordre : terrain, eaux et routes de toute la carte d'abord (vide mais parcourable, mesuré), puis les zones une par une, les existantes en premier.

## Version 5 (26/12, validée)

Demande : « affine encore, la carte n'a pas besoin d'être carrée, fais dans le magnifique ». Remplace le schéma v4 ; les anciennes images sont gardées.

- Images : `out/carte/monde_relief.png` (vue en relief depuis le sud), `monde_carte.png` (vue de dessus, légende), `monde_zones.png` (les quinze paysages, chacun à son heure), `monde_vue_geants.png`, `_fjords.png`, `_rouges.png`, `_bayou.png` (quatre grandes vues).
- Zones : `python tools/carte_territoires.py` dessine `out/carte/monde_territoires.png` (6 s, sans Blender ni Unreal) : l'étendue réelle des 18 zones, leur surface, et ce qui est détaillé ou encore provisoire dans `L_Monde`.
- Ce qui change : contour naturel (baies, caps, fjords, delta, archipel) ; vraie chaîne en arc qui plonge dans la mer aux deux bouts ; relief calculé avec érosion ; rivières qui suivent les creux du lac gelé à la mer ; routes et voie ferrée qui suivent le terrain, avec ponts. Environ 75 km² à pied (sol sec, sous 900 m, pente sous 45°).
- Ce sont des images de conception : arbres, maisons et hauts lieux y sont simplifiés, et grossis sur les vues d'ensemble.

Refaire, dans l'ordre (sorties dans `out/carte/`, rendus Cycles) :

```bash
python tools/carte_monde.py                    # géographie -> monde.npz, monde.json (environ 4 min)
B="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
"$B" -b --factory-startup --python-exit-code 1 -P tools/carte_rendu.py -- --vue relief --largeur 5120 --samples 96
"$B" -b --factory-startup --python-exit-code 1 -P tools/carte_rendu.py -- --vue carte --largeur 4400 --samples 96
for i in 01 02 03 04 05 06 07 08 09 10 11 12 13 14 15 16 17; do "$B" -b --factory-startup --python-exit-code 1 -P tools/carte_rendu.py -- --vue z$i --largeur 1600 --samples 48; done
python tools/carte_habillage.py relief carte zones
python tools/carte_habillage.py z02 z03 z06 z10    # grandes vues, après un rendu en --largeur 3840 --samples 128
```

Réglages des vues (cadrage, heure, ciel) : `tools/carte_vues.py`. Modèles : `tools/carte_flore.py`. Ciel, brume et noms : `tools/carte_image.py`, `tools/carte_habillage.py`.

### Transitions de climat (version 5)

Demande : « les transitions d'une zone à l'autre (climat etc.) sont-elles crédibles ? ». Règles retenues, visibles sur la carte :

- **Vent dominant d'ouest.** Une crête côtière (environ 400 m) arrête la pluie de l'océan : versant mouillé et boisé côté mer, terres rouges à l'abri derrière.
- **Ceinture sèche** d'environ 700 m autour des terres rouges (herbe jaune, sauge, genévriers, pins clairsemés) avant toute forêt humide ou prairie.
- **Mélange en mosaïque** d'environ 500 à 800 m entre deux zones voisines (sol, plantes, roche), sans ligne de coupure. Les champs s'éclaircissent parcelle par parcelle.
- **Étagement** jusqu'à la neige : feuillus (sous 300 m), sapins (300 à 650 m), alpages (650 à 850 m), éboulis (800 à 950 m), neige au-dessus (plus bas aux fjords et sur les versants nord).
- **Deux mers** : un cap rocheux sépare l'eau froide et sombre des fjords (orques, macareux) de l'eau chaude et claire des plages (tortues).
- **Saisons variées et séparées** (choix de l'utilisateur) : voir « Saisons » ci-dessous.

| Passage | Ce qu'on traverse | Comment le temps change |
|---|---|---|
| 1 Montagnes - 2 Fjords | éboulis, puis sapins accrochés aux parois | la neige redevient pluie fine et brouillard de mer |
| 1 Montagnes - 3 Géants | alpages, pins tordus, sapins, puis séquoias | neige, puis pluie ; brume qui reste sous les grands arbres |
| 1 Montagnes - 4 Monts de la Brume | éboulis, alpages, sapins, puis érables | neige, pluie froide, nappes de brume dans les vallées |
| 2 Fjords - 8 Pinèdes | forêt d'épicéas qui devient pinède, sol plus sec | la bruine cesse, l'air se réchauffe |
| 2 Fjords - 15 Plages | le cap rocheux et le port | on quitte l'eau froide et la brume pour le soleil et la brise |
| 3 Géants - 6 Terres rouges | séquoias, pins clairsemés, sauge, herbe jaune, roche rouge | l'humidité tombe, le vent devient sec et poussiéreux |
| 3 Géants - 5 Gorges | lisière, garrigue sèche, bord du canyon | temps sec, fraîcheur au fond |
| 4 Monts - 5 Gorges | la rivière s'encaisse, érables puis genévriers | moins de brume, soleil plus franc |
| 4 Monts - 7 Grand lac | collines boisées qui descendent à l'eau | brume du matin sur le lac |
| 4 Monts - 8 Pinèdes | érables et bouleaux, puis pins et tourbe rouge | pluie fine, sol gorgé d'eau |
| 5 Gorges - 6 Terres rouges | plateau sec à genévriers, mêmes bancs de roche | chaleur, poussière |
| 5 Gorges - 7 Grand lac | saules au bord de l'eau | l'air redevient doux |
| 6 Terres rouges - 9 Prairies | herbe jaune, sauge, puis herbe verte et fleurs | la poussière retombe, les nuages reviennent |
| 6 Terres rouges - océan | mesas, crête côtière, versant boisé, falaises | l'ouest est pluvieux, l'abri de la crête est sec |
| 7 Grand lac - 8 Pinèdes, 9 Prairies | rives boisées, puis landes ou herbages | temps doux, brume d'aube |
| 7 Grand lac, 8 Pinèdes - 10 Bayou | la terre s'abaisse, mares, premiers cyprès | chaleur moite, brume au ras de l'eau |
| 8 Pinèdes - 15 Plages | pins, pins parasols, dunes | le vent de mer chasse la brume |
| 9 Prairies - 12 Route du fleuve | haies, puis champs d'arpents | ciel plus lourd, orages d'été |
| 9 Prairies - 11 Delta | herbages qui deviennent roseaux dorés | air salé et humide |
| 10 Bayou - 14 Vieux Carré, 13 Garden District | Esplanade sous les chênes, faubourgs | la brume se lève, moiteur de la ville |
| 11 Delta - 12 Route du fleuve | roseaux, levée, premiers champs de canne | même air humide, orages venus du golfe |
| 12 Route du fleuve - 13 Garden District - 14 Vieux Carré | village de la levée, avenue St. Charles, commerces | même climat, seuls le décor et les bruits changent |

À faire dans Unreal pour que cela se sente : un seul ciel, dont la pluie, la brume, la poussière et la neige dépendent de la position et de l'altitude, avec un fondu sur ces mêmes largeurs.

### Saisons (validées le 26/12 : variées, séparées, progressives, crédibles)

Chaque zone garde la même allure toute l'année (pas de cycle de saisons), comme dans RDR2.

| Allure | Zones |
|---|---|
| Hiver | 1 Hautes montagnes |
| Froid de fin d'automne | 2 Fjords |
| Automne | 4 Monts de la Brume |
| Printemps | 9 Prairies fleuries, 13 Garden District |
| Été | 3 Forêt des géants, 5 Gorges, 6 Terres rouges, 7 Grand lac, 8 Pinèdes, 10 Bayou, 11 Delta, 12 Route du fleuve, 14 Vieux Carré, 15 Plages |

Règles pour que cela reste crédible :

1. **Le froid vient avec l'altitude et le nord** : été en bas, puis automne, puis neige. Jamais de neige au sol ni de feuillage d'automne en plaine au sud.
2. **Jamais d'automne contre le printemps** : au moins une zone d'été, une crête ou une forêt de conifères entre les deux.
3. **Changement arbre par arbre** : sur 500 à 800 m, la part d'arbres roussis, de fleurs ou de plaques de neige monte peu à peu. Aucune ligne, aucune limite droite.
4. **Le temps suit le sol** : pluie, brume, poussière, neige et lumière fondent sur les mêmes largeurs que la végétation.
5. **Au bayou**, les cyprès sont verts (été) : les teintes rousses des images de conception ne sont pas à reprendre.

À vérifier dès le lot C1, puis à chaque zone posée : parcourir chaque passage du tableau des transitions avec des captures tous les 200 m, et regarder les vues lointaines depuis les prairies et le Garden District (les pentes d'automne et de neige ne doivent s'y voir qu'adoucies par la brume).

### Implémentation (proposée le 26/12, remplace « Ordre des travaux »)

Principe : ce qui est étendu (relief, eau, végétation, routes) sort de règles et des fichiers de la carte (`out/carte/monde.npz`, `monde.json`) ; la main va aux lieux. Chaque lot se parcourt, se mesure et se juge sur captures avant le suivant.

| Lot | Contenu | Passe au suivant si |
|---|---|---|
| C1 Socle | Carte unique World Partition ; terrain (environ 2 m par point), eau, côtes, limites ; vues lointaines (HLOD) ; le Vieux Carré posé | fluidité, mémoire vidéo, à-coups et place disque tiennent |
| C2 Réunion | Bayou, Garden District, route du fleuve, monts posés à leur place ; trajets réels et montures ; un seul ciel, une heure, un temps | on va d'un bout à l'autre sans chargement |
| C3 Fabriques | Outils communs : végétation et sol par zone, transitions, météo selon le lieu, faune, nécessaires de points d'intérêt | une bande d'essai d'une zone à l'autre est crédible |
| C4 Zones | Les zones neuves une par une, hautes montagnes et lac gelé d'abord : relief retouché, flore, faune, sons, haut lieu | la zone est validée par l'utilisateur |
| C5 Peuplement | Lieux et découvertes (ci-dessous), zone par zone | |
| C6 Finitions | Carte, boussole, lieux découverts, sons, fluidité, essais longs | |

Risques à suivre : mémoire vidéo (16 Go), disque (89 Go libres sur E: le 26/12, dont `out/` prend 53 Go), qualité des grandes étendues (en dessous des lieux faits à la main), modèles d'animaux et de plantes à obtenir (accord avant tout téléchargement).

### Relief travaillé et train de montagne (demandés les 27 et 28/12)

Demandes : « que les montagnes en haut de la carte permettent au joueur de se balader avec des sites remarquables, et un plateau en haute montagne pour y mettre un village », « du relief à ma carte globalement », « la montée doit être progressive et réaliste », « fais passer le train dans la zone montagneuse », « le tracé doit être justifié économiquement ».

- **Dernière étape du générateur** : `tools/carte_relief.py` (réglages : `monde/commun/relief.json` ; érosion : `tools/carte_erosion.py`), appelée à la fin de `tools/carte_monde.py`. Rien ne bouge en plan (quartiers, routes, rives, maisons) : seules les hauteurs changent, et tout ce qui est posé suit.
- **Régler sans tout refaire** (deux minutes) : écrire une fois la base avec `python tools/carte_monde.py --sans-relief --sortie <base>`, puis `python tools/carte_relief.py --base <base> --sortie <essai>` ; images avec `tools/carte_vues.py` (points de vue : clé `vues`).
- **Ordre** : quartiers tenus, montagnes soulevées puis creusées par l'eau, vallées en U, massifs (une cime et ses épaules, `pics`), versant de la mer (`cote_haute` : grève, talus, flanc à éperons, à la place d'une muraille de 900 m), lacs, chute, glacier, collines, terrasses sous les lieux, train, sentiers, sols, neige, plantes, puis forêts et relief fin.
- **Ligne « Lantern Peak Railway »** : en montagne, le tracé est cherché par calcul entre cinq arrêts qui ont chacun une raison d'être (Fiddler's Mill, bourg de 36 maisons qui reçoit la fonte et le charbon de la forge par chariots ; glace ; minerai d'argent ; bois et fourrures ; bétail) ; pente, rayon, viaducs et tunnels en sortent. Voie à crémaillère dans les fortes pentes : `monde/commun/voie.json`.
- **Un seul circuit fermé de 37 km** (demandé le 28/12 : « faire descendre le train jusqu'à La Nouvelle-Orléans ») : la ville, le port, les pinèdes, la montagne, les Terres rouges, les prairies, la ville, toujours dans le même sens, sept arrêts. La voie de plaine finissait en pointe dans le Vieux Carré : elle le longe maintenant à l'est (`rail.ville`, points dans le repère de la ville), avec la gare au pied d'Esplanade ; aux deux jonctions, une courbe remplace l'angle (`circuit`). L'ancien tronçon de 3,3 km entre les jonctions reste une voie de garage : il part de la courbe des pinèdes et s'arrête juste avant le ranch, sans train ni aiguillage. Gares de la plaine : `rail.gares`. `rail[0]` = raccourci, dernier `rail` = circuit.
- **Forêts** (`tools/carte_forets.py`, réglages `monde/commun/forets.json`) : environ 190 000 arbres, par massifs et clairières, essences groupées, plus denses dans les creux, absentes des chemins, des maisons, de la voie, des quartiers et des points de vue ; côté aval de la voie, la forêt s'ouvre. Avant : 3 à 9 arbres par hectare en montagne.
- **Relief fin** (`tools/relief_fin.py`, champ `fin` de `monde.npz`) : bosses et bancs de roche plus petits que la grille de 6,4 m, ajoutés quand le socle fait ses tuiles ; nul sur les chemins, les maisons, la voie, les rives et les quartiers.
- **Où l'on marche** : partout où la pente reste sous 45 degrés, sans limite d'altitude (`tools/carte_blocs.py`) : plateau et cimes ont le terrain fin (2 m), comme la plaine. Le lac gelé porte le promeneur (maillages invisibles `SM_glace_*`) et n'a plus de mur invisible.
- **Eaux** : torrents clairs et bleu-vert au-dessus de 90 à 260 m, rivières chargées en plaine (`monde/commun/eaux.json`, `torrent`). La nappe s'étend sous la berge de proche en proche, tous les 2,5 m, sans franchir une crête.
- **Plaine et passages à niveau** : 4 % au plus en plaine (`rail.pente_plaine`), les ponts suivent ; là où une route ou un chemin coupe la voie, il rattrape sa hauteur en rampe douce.
- **Sol des Monts** : la carte reprend le vrai sol du quartier posé (`sol_propre`), sinon son bord se voyait en ligne droite.
- **Garde-fou** : le générateur s'arrête si une hauteur est invalide ou s'il reste du sol noir.
- **Lieux nés du relief** : clé `"relief": true` dans `lieux.json` ; la carte de base les ignore, sinon ses chemins et ses villages changeraient de place.
- **Ouverture au joueur** : `muraille_altitude_m` (`monde/commun/socle.json`) passe de 1150 à 1950 m ; au-delà de 45° environ, la pente seule arrête.

### Exigences du socle (C1), pour accélérer les ajouts

But : ajouter un hameau = remplir une fiche et lancer une commande, qui ne refait que les blocs touchés.

1. **Les données commandent.** Le niveau Unreal sort entièrement des fichiers (`monde.npz`, `monde/zones/*/lieux.json` et `ambiance.json`) ; rien n’est posé à la main sans y être inscrit.
2. **Blocs de 500 m** reconstruits un par un (World Partition, couches de données par zone).
3. **Catalogue de modèles :** chaque objet a un nom logique et, faute de modèle fini, une forme simple à la bonne taille. Remplacer un modèle le change partout.
4. **Couches continues** (sol, eau, climat, vent) lues à la position : les transitions ne dépendent d’aucun bloc.
5. **Terrain retouché par les fiches :** replats, chemins et clairières calculés à la construction.
6. **Systèmes communs** écrits une fois (ciel, heure, météo, saisons, sons, faune, passants, collisions) ; les zones ne donnent que des réglages.
7. **Budgets par bloc** (mémoire vidéo, instances, images par seconde) et **contrôles automatiques** (objets flottants ou noyés, traversables, captures de points fixes).
8. **Vieux Carré posé en instance de niveau**, sans réimport de ses maillages.
9. **Casse limitée** (26/12, remplace « tout est destructible ») : seuls certains objets se cassent (vitres, bouteilles, vaisselle, lanternes, caisses, tonneaux, pots, clôtures de planches, petits meubles), les **véhicules** (vitres, phares, pneus, roues, portières, carrosserie), et les animaux et adultes peuvent être blessés. Bâtiments, végétation et relief ne se cassent pas. Ce qui est cassé revient après quelques jours de jeu, hors de la vue du joueur. Les enfants sont invulnérables et ne peuvent jamais être visés.
10. **Modèles faits avec 3D Builds** (demandé le 26/12) pour le bâti, le mobilier, les véhicules et les outils : modèle → export → Blender (UV, matières, pivot, morceaux) → Unreal. Pas pour les animaux, les gens ni la végétation, ni pour les armes.

Preuve à la fin de C1 : un hameau d’essai ajouté par sa seule fiche, durée mesurée.

### Zones faites à part et posées dans la grande carte (C2)

Une zone garde son plan et son greffon ; sa place dans `L_Monde` est dans sa fiche `monde/zones/<NN>/zone.json` (`secteurs[].place`, clé `cle_unreal`).
`unreal/VieuxCarre/Data/zones.json`, lu par le jeu (`VCZones.h`), en est **engendré** (`python tools/structure.py zones-unreal`, au moment de l'import) :
ne pas le corriger à la main. Sur sa propre carte, rien ne change. **La carte se plie à la zone**, comme au Vieux Carré :

| Clé | Effet |
|---|---|
| `u`, `v`, `z`, `cap` | origine du plan de la zone, dans le repère de la ville (mètres, degrés en sens direct) |
| `emprise`, `fondu`, `creux` | rien de la carte n'est construit dedans ; son terrain rejoint le sol de la zone sur `fondu` mètres et passe `creux` mètres dessous |
| `sol`, `eau` | zone à relief propre (grille des hauteurs) : le terrain de la carte la suit, l'eau autour descend à son niveau |
| `maillages` | maillages cuits de la zone, posés par `unreal/scripts/socle.py` |
| `rayon` | distance à laquelle le greffon pose le contenu (retiré ou mis en sommeil au-delà) |
| `raccords` | points d'où partent les chemins vers le réseau |

Depuis le 27/12 (M4a), le terrain n'est mis au sol de la ville que sous la ville et sous les zones à grille (`sol`) ; sous une zone plate (l'avenue) il
reste à `z - creux`, au lieu de tomber à -0,6 m.

**Sol chargé après la pose** : dans `L_Monde`, les pièces du sol d'un quartier arrivent à l'approche, après que le greffon a posé voitures et marcheurs ;
un rayon lancé à la pose touche alors le terrain de la carte, `creux` mètres plus bas. `VCZones::SolCharge` dit si le vrai sol est là, et `Recaler`
(`VCFleuve`, `VCMontagne`) remet le tout dessus une fois par seconde. À reprendre dans tout nouveau greffon qui cherche le sol par un rayon.

**Import dans Unreal** : `python tools/import_monde.py --zones <zones> --a-blanc`, puis sans `--a-blanc` (sauvegarde, étapes reprises après un arrêt,
captures avant et après).

Après un changement de la fiche : `python tools/socle.py --a-blanc`, puis, au moment de l'import, `python tools/structure.py zones-unreal` et `python tools/socle.py --unreal`.
Le ciel, l'heure et la météo sont ceux de la ville ; une zone ne garde que ses lampes et ses scènes. Voyage rapide : le menu reste dans `L_Monde` pour les zones posées.

**Ne pas ajouter de route ni retoucher une rive dans `tools/carte_monde.py` pour un seul quartier** (essayé le 27/12) : tout y partage le même tirage au
hasard, une route de 279 m a redistribué 23 800 arbres et 238 maisons sur toute la carte. Passer par la place de la zone, lue par le socle. Pour
retoucher la carte elle-même, donner d'abord son propre tirage à chaque famille d'objets. Défaut connu, laissé : marche de 57 m dans les deux rives
du Mississippi à x = -2900 (correctif essayé et bon pour le relief, `out/migration/m5_fleuve/rive_carte_monde.diff`).

### Points d'intérêt

Demande du 26/12 : « à terme il faudra prévoir de nombreux points d'intérêt partout ». Des lieux à découvrir et des scènes de vie, sans histoire ni mission.

| Niveau | Nombre visé | Exemples | Fabrication |
|---|---|---|---|
| Hauts lieux | 17, un par zone | grotte de glace, grande arche, phare | à la main |
| Lieux | environ 60 | village, camp, ferme, ruine, ponton, point de vue | nécessaires réutilisables, puis retouche |
| Découvertes | 400 à 500, une tous les 300 à 400 m | barque échouée, feu éteint, arbre foudroyé, tanière, ruches, tombe, source cachée | règles et petits nécessaires variés |

- Un catalogue unique, rangé par zone (`monde/zones/*/lieux.json`, clé `points`) : la carte du jeu, la construction et les vérifications le lisent.
- La spécification bloc par bloc (500 m) et son format : `docs/CARTE_FORMAT.md`, outil `tools/carte_blocs.py`.
- Depuis presque partout, quelque chose attire l'œil ou l'oreille : silhouette, fumée, lumière, bruit.
- Jamais deux découvertes identiques à la suite.

### Bourgs, hameaux et fermes (demandés le 26/12 : « des villages typiques et très typés »)

Données : `monde/zones/*/lieux.json`, clé `villages` (6 bourgs, 16 hameaux, 88 fermes), posées par `tools/carte_villages.py`, appelé par `tools/carte_monde.py` (maisons, bâtiments publics, rues, champs, végétation ; `tools/carte_sentiers.py` les relie au réseau).

- Aucun bourg ni hameau n'en copie un autre : plan (`forme`), style, matériaux, couleurs, repère visible de loin, activité, odeurs, sons, communauté, cuisine, musique, fête, marché. Un générateur 3D construit chacun d'après ces clés.
- Les fermes ont le style de leur zone, leurs cultures, leurs bêtes et le statut de la famille (métayer, propriétaire, fermier, ouvrier logé, occupant sans titre).
- Noms en anglais de Louisiane vers 1920 (26/12), comme tous les points d'intérêt ; les zones gardent leur nom français.
- Aperçus : `python tools/carte_villages_apercu.py` (`out/carte/apercu_villages.png`, `apercu_fermes.png`, `planche_villages.png`, `village_<id>.png`).
- Le bâti de la grande carte reste un volume par genre : les matériaux et les silhouettes propres (adobe, rondins, galeries, roue de moulin, chevalement, plates-formes de séchage) sont à modéliser.

### Îles du large (demandées le 26/12 : « le personnage pourra y aller à terme »)

Zone 18. Données : `monde/commun/iles_large.json` (contour, débarcadère, point de départ, bâti, faune) ; relief, sol, végétation, sentiers, débarcadères et route de la barque : `tools/carte_iles.py`, appelé par `tools/carte_monde.py` une fois la grande terre finie (la grille est agrandie, rien ne bouge à terre). Profil : `monde/zones/18_iles_du_large/ambiance.json`. Villages et fermes : `lieux.json` des zones (clé `ile`).

| Île | Caractère | On y trouve |
|---|---|---|
| Last Waltz Island | île-barrière : dunes au large, lagunes à l'abri, deux brèches d'ouragan | Gull Stilts (pilotis), ruines du grand hôtel (The Drowned Ballroom), plage des tortues |
| Salt Hill Island | dôme de sel de 60 m au-dessus des marais | mine et cité de compagnie (Brine Hill Quarters), jardins de piments |
| Feather Island | marais de chenaux | colonie d'aigrettes et de spatules, cabane du gardien |
| Lantern Island | rocher à falaises | phare et maison du gardien |
| Shell Mound Island | tertres de coquilles en croissant, grands chênes | parcs à huîtres, bétail redevenu libre |
| Seal Stacks | aiguilles rocheuses au nord-ouest | phoques, macareux, cabane de chasseurs |
| Powder Key | îlot plat | batterie côtière abandonnée |
| Pelican Bar | banc de sable nu | vapeur à aubes échoué |

- On n'y va qu'en barque : débarcadère sur l'île et à la côte, tracé dans `monde.json` (`barques`).
- La grille va de x = -11500 à 11700 et de y = -10228 à 7400 ; la limite invisible passe à 600 m du bord (`limite_marge`), au-delà des îles. L'eau empêche toujours de sortir.
- Blocs de 500 m : les noms d'origine ne changent pas ; ZU à ZZ à l'ouest, AI à AO à l'est, lignes 30 à 36 au sud.
- Aperçu : `out/carte/apercu_iles.png` (`python tools/carte_villages_apercu.py`).

### Zones ajoutées au sud (demandées le 26/12 : « une zone industrielle et une zone périurbaine crédible »)

Contours et fondus : `monde/commun/zones_ajoutees.json`. Posées dans la géographie par `tools/carte_sud.py`, appelé par `tools/carte_monde.py` (sol, rues et chemins, voies de triage, quais, bâti, végétation ; graine à part). Les images rendues avec Blender (`monde_relief.png`, `monde_carte.png`, `monde_zones.png`) ne les montrent qu'après un nouveau rendu (commandes ci-dessus, avec z16 et z17).

- Faubourgs : brique serrée contre le Vieux Carré (le coin vide entre la ville et le contour est rempli), maisons de bois à vérandas, puis, au nord de y = -2950, une rue sur deux en chemin de terre, maraîchers et cabanes.
- Zone industrielle : appontements, grues, hangars, magasins de brique, six voies de triage avec wagons, raffinerie, cheminées, châteaux d'eau, chantier naval ; friches vers l'est.
- Détail par zone (densités, sons, faune) : `monde/zones/16_zone_industrielle/ambiance.json` et `monde/zones/17_faubourgs/ambiance.json`.

| | Zone | Place | Ce qu'on y trouve | Passage |
|---|---|---|---|---|
| 16 | Zone industrielle (environ 1,2 km²) | à l'est du Vieux Carré, le long du fleuve, sur la voie ferrée (blocs Y22 à AA23) | quais, grues, entrepôts de brique, gare de triage, raffinerie de sucre, château d'eau, cheminées, chantier naval | vers la ville : entrepôts puis échoppes ; vers l'est : terrains vagues, friches, puis prés |
| 17 | Faubourgs (environ 2,5 km²) | entre la ville, la zone industrielle et le bayou (blocs U21 à AA21, V22 à X23) | maisons « shotgun » en bois, vérandas, épiceries d'angle, petites églises, école, terrain de jeu, potagers, poulaillers | brique serrée, puis bois avec jardins, puis maraîchers et chemins de terre jusqu'au bayou |

Les quartiers des ouvriers touchent l'industrie ; les jardins s'agrandissent en montant vers le bayou. La fumée et le bruit des machines portent vers la ville et baissent avec la distance.

### Chemins (demandés le 26/12 : des sentiers un peu partout)

Tracés par `tools/carte_sentiers.py`, appelé par `tools/carte_monde.py` après la végétation : ils suivent le terrain, font des lacets dans le raide, sont peints sur le sol et écartent la végétation. Règle et contrôle : `docs/CARTE_FORMAT.md`. Matière et ouvrages de chaque zone : couche `chemins` des `monde/zones/*/ambiance.json`.

- Trois rangs : **chemin de terre** (entre les villages et les lieux habités), **sentier**, **sente** (vers les endroits sauvages et pour fermer les boucles).
- On les prend à pied ; les routes et les cinq grands sentiers d'avant restent. Chaque lieu et point d'intérêt a un chemin à moins de 100 m (la cathédrale par les rues), les zones voisines sont reliées, la pirogue suit quatre chenaux du bayou.
- L'eau : passerelles de planches au bayou et au delta, gués, ponts de bois, bacs (deux sur le Mississippi : au port et près de la plantation).
- Dans `monde.json` : `reseau` (rang, zone, points), `ouvrages` (pont, gué, passerelle, bac : position et longueur), `pirogues`.

<!-- longueurs -->
Longueurs du nouveau réseau (km) et part du terrain praticable à portée d'un chemin, routes et grands sentiers compris :

| Zone | Chemins de terre | Sentiers | Sentes | À portée |
|---|---|---|---|---|
| 1 Hautes montagnes | 0,0 | 2,7 | 1,4 | 90 % |
| 2 Fjords | 0,2 | 5,6 | 12,5 | 90 % |
| 3 Forêt des géants | 0,7 | 7,2 | 0,0 | 87 % |
| 4 Monts de la Brume | 0,4 | 6,3 | 0,0 | 95 % |
| 5 Gorges | 0,0 | 0,9 | 1,3 | 100 % |
| 6 Terres rouges | 3,1 | 24,7 | 7,7 | 89 % |
| 7 Grand lac | 0,5 | 3,2 | 1,5 | 92 % |
| 8 Pinèdes et tourbières | 3,1 | 9,4 | 2,9 | 92 % |
| 9 Prairies fleuries | 3,9 | 5,8 | 1,6 | 90 % |
| 10 Bayou | 0,8 | 1,7 | 4,7 | 94 % |
| 11 Delta | 0,0 | 6,4 | 1,5 | 87 % |
| 12 Route du fleuve | 0,0 | 3,8 | 0,1 | 89 % |
| 14 Vieux Carré | 0,0 | 0,0 | 0,0 | rues |
| 15 Plages | 0,0 | 3,3 | 1,5 | 87 % |
| 16 Zone industrielle | 0,0 | 2,2 | 0,9 | 94 % |
| 17 Faubourgs | 0,0 | 0,2 | 0,0 | rues |
| Campagne entre les zones | 1,8 | 30,3 | 5,3 | 88 % |
| **Total** | **14** | **114** | **43** | |

Avec les routes et les grands sentiers d'avant (63 km), environ **235 km** hors des rues. Ouvrages : 43 passerelle de planches, 19 pont de bois, 8 bac, 5 gué.
<!-- /longueurs -->

Au Garden District (13), au Vieux Carré (14) et dans les faubourgs (17), les rues tiennent lieu de chemins.
La demande visait 150 à 200 km : le réseau en compte 235, pour qu'environ 9 points sur 10 soient à la distance voulue ; `PART_VISEE`, en tête de l'outil, règle ce compromis.
Aperçus sans Blender : `out/carte/apercu_chemins.png` (et `apercu_zones_sud.png` pour le sud), dessinés depuis `monde.json`.

### Époque : années 1920 (choisie le 26/12)

Ce qui est construit montre la ville d'aujourd'hui (voitures de 2005 à 2023, climatiseurs, paraboles), avec une Mustang de 1965 : à convertir. Inventaire et plan : `docs/EPOQUE_1920.md`.

Tramways, mules et premières autos, vapeurs, jazz, industrie de brique et de fer, faubourgs en bois. Toute zone nouvelle se construit d'emblée dans cette époque. La ville est montrée mélangée : ni affiches ni règles de ségrégation (choix de l'utilisateur, 26/12).

**Réalité économique** (utilisateur, 26/12 : « prévois que la réalité économique des noirs reflète la vérité, sans la ségrégation »). Pas de séparation, mais la condition matérielle de 1920-1926 est montrée telle qu'elle était :

- La plupart des familles noires sont pauvres : métayers et coupeurs de canne endettés au magasin de la plantation, anciennes cases, dockers, rouleurs de coton, terrassiers des levées, lavandières, domestiques des belles maisons, rues de terre et fossés dans les quartiers les plus mal servis.
- Tout aussi vrai : maçons, plâtriers, ferronniers et charpentiers réputés, sociétés d'entraide et d'enterrement, églises, petits commerces, barbiers, assurances de quartier, fanfares, écoles.
- Ni caricature ni misère décorative. Il y a aussi des familles blanches et immigrées pauvres, et des familles noires aisées, dans des proportions honnêtes.
- Cela se traduit dans le bâti, les habits, les métiers des passants et leurs conversations.

