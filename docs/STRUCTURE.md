# Structure cible et migration

Demandé le 27/12/2026 : « définir des zones rectangulaires », « préparer la structure finale des zones et autres », « ensuite on va tout migrer ».
État : **structure prête, rien n'est migré**. Les anciens fichiers font foi jusqu'à la migration de chaque lot. Point de départ : `docs/INVENTAIRE.md`.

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
    ambiance.json           sol, flore, faune, sons, météo        <- data/carte/profils/
    lieux.json              villages, fermes, points d'intérêt    <- data/carte/villages.json, points_interet.json
    <secteur>.json          contenu posé, format commun           <- Data/<zone>/<zone>.json
  catalogue/<famille>/<id>.json      une fiche par asset : dimensions, matière, source, licence, fichiers, anciens noms
  commun/                   relief, routes, recettes, casse, météo <- le reste de data/carte/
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

`correspondance.json` donne la section d'arrivée de chacune des clés de `garden.json`, `fleuve.json`, `montagne.json` et `bayou/plan.json` ; une clé oubliée est
une erreur. Trois fiches d'exemple sont dans `monde/catalogue/` (fabriqué, calculé, externe).

## Raccords : la grande carte s'adapte aux quartiers

Décidé par l'utilisateur le 27/12/2026 : « adapte la grande carte autour des quartiers ». Un quartier construit n'est ni déformé ni retouché.

- **Ne bougent pas** : blocs de 500 m, rectangles, origine, maille du relief (6,4 m), contenu et relief propres du quartier.
- **S'adaptent autour** : hauteurs (fondu), berges et eau, tracé des routes et chemins, arbres, maisons et lieux provisoires qui tombent dedans.
- **Pas de surcouche** (« je veux des modifications propres », 27/12) : les quartiers sont une **entrée du générateur** `tools/carte_monde.py`, qui produit
  une seule carte. Aucune retouche après coup, ni sur `monde.npz`, ni dans Unreal.
- Chaque secteur déclare dans sa fiche ses **ancrages** : place, emprise, hauteurs du bord, berges, points où ses routes et ses eaux sortent. Le générateur les
  respecte à l'étape voulue : relief, puis lacs et rivières, routes (son calcul de chemin passe par les ancrages), bâti et végétation (rien dans l'emprise).
- Les réglages de raccord déjà présents dans `Data/zones.json` (`creux`, `fondu`, `raccords`) deviennent ces ancrages : un seul endroit pour les écrire.
- Avant d'ajouter un ancrage, prouver que le générateur actuel redonne la carte validée à l'identique. Ensuite, comparer avant et après : **rien ne doit changer
  loin des quartiers** (relief, eau, villages, lieux) ; tout écart hors de la bande de raccord est une erreur ou s'explique (une route déviée).
- Contrôle : écart de hauteur sur tout le pourtour, routes et eau continues, puis captures en jeu.

Écarts mesurés sur le plan le 27/12 (rien n'est encore modifié ; places proposées, à valider sur le plan et en captures) :

| Secteur | Place | Écart avec la carte | À adapter |
|---|---|---|---|
| Avenue (13) | posée, inchangée | l'avenue est à 80 à 297 m au sud de la route de la carte (médiane 239 m) ; sol du pourtour entre 5,0 et 5,8 m pour un quartier à 5,4 m | dévier la route sur l'avenue |
| Route du fleuve (12) | proposée : cap 180°, origine vers (-2200, -3883) | berge : 35 m d'écart moyen, 63 m au plus ; route de la carte 670 à 1160 m plus au nord ; sol de la carte plus haut de 7 m (médiane), 13 m au plus | berge, terrain, et une route le long de la digue ; dépasse de 143 m sur la Rive sud, dans le fleuve |
| Lac aux Corbeaux (4) | proposée : cap 20°, lac sur le lac de la carte vers (1010, 2388) | lac de la carte presque deux fois plus grand (964 x 680 m contre 540 x 300 m) ; relief : 43 m d'écart moyen, de -78 à +62 m pour 90 % des points | lac, pentes sur une large bande, et le haut lieu « Bridal Veil Drop », dont la chute construite tomberait vers (1180, 2680) au lieu de (499, 2937) |

## Migration, lot par lot

Règles : un lot à la fois, un commit par lot, une seule session sur le projet pendant ce temps. L'ancien n'est retiré qu'après comparaison. Aucun réimport complet des maillages.

| Lot | Contenu | Terminé quand |
|---|---|---|
| M0 Filet | copie de `assets/`, `Content/` et des éléments irremplaçables de `out/` hors de E: ; captures de référence des cinq secteurs ; gestes génériques (`wip/generique-objets-village`) finis ou mis de côté | la copie est relue ; les captures sont rangées ; `git status` est vide |
| M1 Socle commun | `tools/commun/` et l'importeur commun ; fin des scripts exécutés par morceaux (`bayou_export`, `gd_lieux_base`, `commerces_blender`) ; verrous de `perf.py` | mêmes fichiers produits qu'avant, comparés octet par octet |
| M2 Catalogue | les 240 modèles de la carte, les 72 fiches fabriquées, armes, bêtes, voitures, objets et textures, avec source et licence | `CREDITS.md` engendré dit au moins autant que l'actuel ; `socle.py` lit le nouveau catalogue, blocs inchangés |
| M3 Données des zones | ambiances, villages et points d'intérêt rangés par zone ; `data/carte/` vidé vers `monde/` | socle reconstruit à blanc : aucun bloc ne change |
| M4 Garden District (pilote) | `avenue.json`, importeur commun, `VCMonde` | mêmes comptes de copies, captures équivalentes, images par seconde pas moins bonnes |
| M5 Route du fleuve, Monts de la Brume | même format, puis place choisie dans leur rectangle, ancrages dans le générateur de la carte et pose dans `L_Monde` | accord de l'utilisateur sur les captures |
| M6 Bayou | semis, village, rituel | captures équivalentes, garde-fous d'animation bons |
| M7 Vieux Carré | reste une instance de niveau ; catalogue et importeur communs seulement | captures équivalentes |
| M8 Rangement | `ateliers/`, essais, `Content/Catalogue`, anciens greffons et doublons retirés, `CLAUDE.md` et docs à jour | `tools/structure.py` : 19 zones « faite » ; jeu empaqueté lancé |

Points à surveiller :
- **M4 et suivants demandent Unreal** ; M1 à M3 non.
- **Déplacer un asset dans Unreal** se fait dans l'éditeur, avec redirections, jamais dans l'explorateur : gardé pour M8.
- Le Garden District détaillé est posé à côté de la route qui figure l'avenue : c'est la route qui bougera (« Raccords », M4).
- 79 points d'intérêt sur 628 changent de zone avec les rectangles, aucun haut lieu.
