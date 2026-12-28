# Structure cible et migration

Demandé le 27/12/2026 : « définir des zones rectangulaires », « préparer la structure finale des zones et autres », « ensuite on va tout migrer ».
État (28/12) :
- **Dans le nouveau format** : données de la carte (M3, `data/carte/` n'existe plus), catalogue unique (M2 : 718 fiches dans `monde/catalogue/`, lues par `tools/commun/catalogue.py`), fiches des 19 zones, et les deux zones neuves (Prairies fleuries, Forêt des géants : `monde/zones/<nn>/nature/`, générateur et importeur communs).
- **Quartiers convertis (28/12)** : Garden District, route du fleuve, Monts de la Brume et bayou ont leur fiche (`monde/zones/<NN>/<secteur>.json`, format commun) et sont posés par la base commune `VCMonde` ; leurs greffons ne gardent que ce qui leur est propre. Chemin des données : « Du plan au jeu », plus bas. Le Vieux Carré garde son niveau : son catalogue et son import sont communs.
- **Catalogue des maillages** : quartiers par `tools/catalogue_quartiers.py` ; Vieux Carré par `tools/catalogue_ville.py` (mêmes options `--blanc`, `--verifier` ; une fiche par objet posable, séries de pièces et de poses dans `monde/catalogue/series_ville.json`).
- **À faire** : contenu détaillé des douze autres zones, `Data/bayou/objets.json` (avec les gestes génériques), suite de M8 (anciens fichiers des quartiers et copie `m1` supprimés le 28/12 avec son accord ; restent les lots `out/migration/m5_*`, lus par l'importeur).

```bash
python tools/structure.py                        # contrôle tout ; code 1 s'il y a une erreur
python tools/structure.py zones                  # tableau des zones
python tools/structure.py ou 902 -3100           # zone, bloc et voisines d'un point de la carte
python tools/carte_territoires.py rectangles     # out/carte/monde_rectangles.png
```

## Les zones

Une page et un plan par zone : [zones/README.md](zones/README.md), refaits par `python tools/zones_doc.py`.

- 19 zones, faites de **blocs entiers de 500 m** (`tools/carte_blocs.py`). Une zone est un rectangle ; seules les Îles du large en ont trois. Chaque bloc
  du monde a une zone et une seule : ni trou, ni chevauchement.
- **Le rectangle dit qui s'occupe de quoi, pas où change le paysage.** Sol, flore, sons et météo suivent toujours le milieu naturel (`monde.npz`) et ses
  fondus de 500 à 800 m : aucune limite droite n'est visible en jeu. La « campagne » est un milieu ; elle n'a plus besoin d'être une zone.
- **La position fait foi** : un village, un point d'intérêt ou un objet appartient à la zone qui contient son point d'origine. On n'écrit plus sa zone à la main.
- Routes, voie ferrée, rivières, relief et fleuve traversent les zones : ils sont **communs**, jamais à une zone.
- La Rive sud (19) est nouvelle : rien ne couvrait l'autre berge du Mississippi. Son ambiance reste à écrire.
- Un **secteur** est une partie détaillée d'une zone, avec sa propre origine (le village du bayou, l'avenue du Garden District). Les plans actuels gardent
  ainsi leurs coordonnées. Son emprise peut dépasser du rectangle de `debord_m` mètres au plus ; la voisine s'écarte (déjà fait par le socle).
- Travailler une zone : charger son rectangle et un bloc de marge autour.

## L'arborescence cible

```
monde/                      tout ce qui décrit le monde : des données, pas de code
  formats/                  schémas des trois fiches, table de correspondance des anciennes clés
  zones/<NN_nom>/
    zone.json               rectangle, secteurs, état (fait)
    ambiance.json           sol, flore, faune, sons, météo (fait)
    lieux.json              villages, fermes, points d'intérêt (fait)
    <secteur>.json          contenu posé, format commun           <- Data/<zone>/<zone>.json
  catalogue/<famille>/<id>.json      une fiche par asset : dimensions, matière, source, licence, fichiers, anciens noms
  commun/                   relief, routes, recettes, casse, faune (fait) ; lecture par tools/commun/donnees.py
ateliers/                   ce qui fabrique : ville (blender/, cityforge/), bayou, garden, fleuve, montagne, modeles, armes, faune, personnages, sons
tools/                      ce qui assemble et contrôle ; tools/commun/ (FBX, matières, journal, état incrémental), tools/essais/
unreal/scripts/             un importeur commun ; essais/ pour les jeu_*, planche_*, *_essai
Content/Catalogue/<famille>/     un asset, un seul exemplaire
Content/Monde/              L_Monde et ses blocs
Plugins/VCMonde             pose toutes les zones ; les greffons de zone ne gardent que ce qui leur est propre (tramway, rituel, roue à eau)
```

Les fichiers lourds restent hors du dépôt (`assets/`, `out/`, `Content/`) ; leurs fiches, elles, y sont.

## Les trois fiches

| Fiche | Format | Remarque |
|---|---|---|
| Zone | `monde/formats/zone.schema.json` | `origine` liste les scripts, données et greffons d'avant migration ; vidée à la fin |
| Contenu d'un secteur | `contenu.schema.json` | poses de la grande carte : `[x, y, z, angle, ex, ey, ez]` et identifiants stables ; `propre` pour l'unique |
| Asset | `asset.schema.json` | `alias` garde les anciens noms : rien n'est perdu ; une source externe doit avoir adresse, licence et mode de reprise |

`correspondance.json` donne, par quartier, la section d'arrivée de chacune des clés du résultat de son atelier ; une clé oubliée est
une erreur. Trois fiches d'exemple sont dans `monde/catalogue/` (fabriqué, calculé, externe).

#### Du plan au jeu

```
atelier du quartier -> out/secteurs/<cle>/plat.json (et binaires)
python tools/secteurs.py ecrire <cle>   -> monde/zones/<NN>/<secteur>.json (et <secteur>/*.bin) : la fiche, qui fait foi
                                        -> unreal/VieuxCarre/Data/secteurs/ : copie octet pour octet lue par le jeu (hors dépôt)
```

| Quartier | Atelier (données) |
|---|---|
| Garden District | `VC_GARDEN=donnees python unreal/scripts/garden.py` |
| Route du fleuve | `python tools/fleuve_plan.py --sortie out/migration/m5_fleuve`, puis `tools/import_monde.py` : plan et sol vont ensemble, c'est l'import qui range le lot et écrit la fiche |
| Monts de la Brume | `python tools/montagne_plan.py`, puis `python tools/monts_monde.py` |
| Bayou | `VC_BAYOU=donnees python unreal/scripts/bayou.py` (écrit aussi la fiche) |

- Après un clone : `python tools/secteurs.py publier` ; `python tools/structure.py` signale une copie en retard.
- `Data/catalogue.json` (nom -> chemin Unreal) est engendré par `python tools/structure.py secteurs-unreal`. Distances, ombres et collisions de chaque pose : `monde/commun/regles_pose.json`.
- Une pose porte « ou » : « monde » (grande carte seulement), « carte » (carte à part seulement) ou rien (les deux).
- Import des maillages : `unreal/scripts/import_maillage.py`, seul endroit des réglages FBX ; créer et finir un matériau : `graphe_mat.nouveau` et `graphe_mat.fini`.
- Contrôler qu'un portage ne change rien : `python tools/releve_monde.py prendre <nom>` puis `comparer <avant> <nom>` (places notées par rapport au quartier).

## La place d'un secteur posé dans `L_Monde` (M4a, 27/12)

**La fiche de zone fait foi** : `secteurs[].place` de `monde/zones/<NN>/zone.json` (origine `u`, `v`, `z`, `cap`, emprise, `fondu`, `creux`, maillages,
raccords…) avec `cle_unreal` (`bayou`, `garden`). Les outils Python la lisent par `donnees.places()`, le numéro de zone vient de la fiche.
`unreal/VieuxCarre/Data/zones.json`, lu en direct par le jeu et par `unreal/scripts/socle.py`, est **engendré** : ne plus le corriger à la main.

```bash
python tools/structure.py zones-unreal --sortie <fichier>   # essai : écrit ailleurs
python tools/structure.py zones-unreal                      # écrit Data/zones.json : seulement au moment de l'import
```

Tant que l'import n'a pas eu lieu, `python tools/structure.py` signale par une note (pas une erreur) les champs en retard.

## Raccords : les quartiers s'adaptent à la grande carte

Décidé par l'utilisateur le 27/12/2026, après la mesure des écarts : « adapte l'existant lors de la migration » (remplace la règle inverse, écrite plus tôt le même
jour). **La carte validée fait foi** : relief, lac, fleuve, routes, lieux et graines de `tools/carte_monde.py` ne changent pas.

- **Pas de surcouche** (« je veux des modifications propres ») : ni retouche de `monde.npz`, ni retouche dans Unreal. L'atelier de chaque quartier **lit la carte**
  (hauteurs, berges, routes) au lieu de calculer son propre paysage, puis régénère son contenu.
- **Gardés** : bâtiments, objets, végétation, personnages, sons, réglages. Ce sont leurs places et le sol qui sont recalculés.
- Hauteurs sur le pourtour : celles de la carte. Routes et eau : continues avec celles de la carte.
- Terrain et décor recalculés : au moins 4 passes jugées en images, comme tout élément 3D (`CLAUDE.md`).

Mesuré sur le plan le 27/12 (rien n'est encore modifié ; places à valider sur le plan, puis en captures) :

| Secteur | Adaptation du quartier | Mesures |
|---|---|---|
| Ville (14), village (10) | place inchangée ; bords à contrôler | |
| Avenue (13) | **place validée par l'utilisateur le 27/12** (l'avenue sur la route) : cap 0° sur la carte, origine du plan en (1220, -2888), soit u = -738,39, v = 1489,10, cap = -21,827°, z = 8,3 m dans le repère de la ville ; inscrite dans la fiche de zone, pas encore importée (M4a) | route à +0,35 m de l'axe de x = -150 à +272 ; au bout ouest elle arrive en biais (4 à 7°) : 1,6 m au sud de l'axe au bout du pavé (x = -215), 6,9 m à la limite de l'emprise (x = -268) ; terrain continu sous la route et sur le pourtour ; chemin du nord au bout ouest |
| Route du fleuve (12) | proposée : cap 180°, origine vers (-2200, -3883) ; `rive`, `digue`, `route` et `relief` de `fleuve_plan.py` lus sur la carte | berge à 35 m d'écart moyen, 63 m au plus ; sol de la carte 7 m plus haut (médiane) ; route de la carte 670 à 1160 m plus au nord : la route de la digue s'y relie par une bretelle |
| Lac aux Corbeaux (4) | proposée : cap 20°, sur le lac de la carte vers (1010, 2388) ; `base`, `LAC`, cours d'eau, chute, sentiers et lieux de `montagne_plan.py` refaits sur le relief de la carte | lac de la carte de 964 x 680 m contre 540 x 300 m ; relief à 43 m d'écart moyen ; chute à amener au haut lieu de la carte (499, 2937) |

Les points d'intérêt du Garden District décrivent le quartier : dans `lieux.json`, ils sont sur leurs vrais emplacements de `garden.json`,
transformés par la place de la fiche (marchande, porte de service et remise, pas construites, placées d'après leur description). La bretelle de la
route du fleuve est le seul ajout prévu à la carte, à faire dans son générateur.

Ce qui distingue la grande carte de la carte à part du quartier (`tools/gd_abords.py` et `tools/gd_bords.py`, rien n'y change sur cette dernière) :
- la dalle d'herbe de `gd_rue` s'arrête à l'emprise (x -268 à 272, y -140 à 125 : sud élargi de 4 m pour écarter le manoir provisoire du sud-ouest) ; le pourtour
  jusqu'à l'horizon est `gd_herbe_loin` (copies « `_loin` » : sautées dans `L_Monde`) ;
- **plus aucun mur invisible** : les huit « limites du quartier » sont dans `boites_hors_monde` (rangs dans `boites`) ; ce qui arrête le joueur se voit
  (grilles, haies, clôtures, butoirs, troncs) ;
- les bords du quartier sont dans `gd_monde_sols`, `gd_monde_ferronnerie`, `gd_monde_jardins_{n,s,o,e}` (posés par « maillages » de la fiche, sans
  collision propre ; `gd_monde_bouts` n'est plus produit) : chaussée pavés, gravier puis terre à la largeur de la route de la carte (4,5 m de demi-largeur),
  terre-plein arrondi, butoirs et aiguillage du tramway, perrons et piliers au bout des trottoirs, talus au pourtour, rues de côté prolongées en chemins de
  terre ou fermées par des grilles, anneau de promenades, potagers, bosquets de chênes et de cyprès, bancs et lanternes ;
- `garden.json` reçoit `copies_monde` (végétation des bords, modèles existants), `boites_monde` (collisions) et `degage` (capsules x0, y0, x1, y1, rayon :
  arbres du quartier ôtés de la route et des chemins neufs). `VCGarden` doit les lire : modification proposée dans `out/migration/m4/VCGarden_bords.patch`
  (pas appliquée, pas compilée). Sans elle : maillages posés mais sans végétation des bords ni collisions.

**À faire avant ou pendant l'import** : appliquer le correctif et compiler `VCGarden` ; `blender -b --factory-startup -P tools/gd_export.py` puis
`python unreal/scripts/garden.py` ; par `bayou.py`, les matières nouvelles (`VC_BAYOU=materiaux` : `gd_terre_chemin`, `gd_gravier`, `gd_orniere`,
`gd_terre_potager`, `gd_caillou`) puis les maillages `gd_rue`, `gd_herbe_loin`, `gd_monde_sols`, `gd_monde_ferronnerie`, `gd_monde_jardins_{n,s,o,e}` ; puis la
carte, `zones-unreal` et le socle. La terre des bouts a la teinte de la couche « terre » du sol de la carte, sans ses variations calculées : raccord à juger en
jeu. Rien n'a été essayé dans Unreal ; vues sous Blender dans `out/migration/m4/bords/` (passes 2 à 6).

## Migration, lot par lot

Règles : un lot à la fois, un commit par lot, une seule session sur le projet pendant ce temps. L'ancien n'est retiré qu'après comparaison. Aucun réimport complet des maillages.

| Lot | Contenu | Terminé quand |
|---|---|---|
| M0 Filet | copie de `assets/`, `Content/` et des éléments irremplaçables de `out/` hors de E: ; captures de référence des cinq secteurs ; gestes génériques (`wip/generique-objets-village`) finis ou mis de côté | la copie est relue ; les captures sont rangées ; `git status` est vide |
| M1 Socle commun | `tools/commun/` et l'importeur commun ; fin des scripts exécutés par morceaux (`bayou_export`, `gd_lieux_base`, `commerces_blender`) ; verrous de `perf.py` | mêmes fichiers produits qu'avant, comparés octet par octet |
| M2 Catalogue | les 240 modèles de la carte, les 72 fiches fabriquées, armes, bêtes, voitures, objets et textures, avec source et licence | `CREDITS.md` engendré dit au moins autant que l'actuel ; `socle.py` lit le nouveau catalogue, blocs inchangés |
| M3 Données des zones | ambiances, villages et points d'intérêt rangés par zone ; `data/carte/` vidé vers `monde/` | socle reconstruit à blanc : aucun bloc ne change |
| M4 Garden District (pilote) | `avenue.json`, importeur commun, `VCMonde` | mêmes comptes de copies, captures équivalentes, images par seconde pas moins bonnes |
| M5 Route du fleuve, Monts de la Brume | même format, puis place choisie dans leur rectangle, atelier calé sur le relief de la carte et pose dans `L_Monde` | accord de l'utilisateur sur les captures |
| M6 Bayou | semis, village, rituel | captures équivalentes, garde-fous d'animation bons |
| M7 Vieux Carré | reste une instance de niveau ; catalogue et importeur communs seulement | captures équivalentes |
| M8 Rangement | `ateliers/`, essais, `Content/Catalogue`, anciens greffons et doublons retirés, `CLAUDE.md` et docs à jour | `tools/structure.py` : 19 zones « faite » ; jeu empaqueté lancé |

Points à surveiller :
- Import dans Unreal : fait dans la nuit du 27 au 28/12, après avoir été retenu (« n'importe pas tout dans unreal encore »). M4 à M7 se préparent et se jugent hors d'Unreal : données,
  plans, maquettes Blender. L'import viendra une fois, sur accord de l'utilisateur, et seulement pour ce qui a changé.
- **Déplacer un asset dans Unreal** se fait dans l'éditeur, avec redirections, jamais dans l'explorateur : gardé pour M8.
- Le Garden District détaillé est posé à côté de la route qui figure l'avenue : c'est le quartier qui ira sur la route (« Raccords », M4).
- 79 points d'intérêt sur 628 changent de zone avec les rectangles, aucun haut lieu.
