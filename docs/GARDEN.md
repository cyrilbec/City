# Garden District praticable (M38)

Niveau à part, `/Game/Garden/L_GardenDistrict`, accessible depuis le menu (six lieux « Garden District ») avec le joueur ou Rémy. Maisons inventées ; les photos de `references/garden_district` ne servent qu'à juger.

## Chaîne

```bash
python tools/gd_textures.py                                                  # papiers peints, parquet, tableaux, pelouse (dessinés)
blender -b --factory-startup --python-exit-code 1 -P tools/gd_export.py     # maisons, intérieurs, tramway, rues, jardins, chênes taillés
blender -b --factory-startup --python-exit-code 1 -P tools/gd_lieux.py      # cimetière, café, maisons, hôtel
python unreal/scripts/garden.py                                              # monde/zones/13_garden_district/avenue.json
blender -b --factory-startup --python-exit-code 1 -P tools/gd_extension.py  # agrandissement : manoirs, jardin des Camélias (avant garden.py)
# puis, une seule session Unreal à la fois :
#   VC_BAYOU=materiaux,maillages VC_BAYOU_MAILLES=gd_... sur unreal/scripts/bayou.py (matières et maillages gd_*)
#   VC_GARDEN=niveau sur unreal/scripts/garden.py (seulement pour créer ou refaire le niveau)
```

Le décor, la vie et les collisions ne sont pas dans le niveau : le greffon `VCGarden` les pose au démarrage d'après la fiche `monde/zones/13_garden_district/avenue.json` (copiée dans `Data/secteurs/garden.json`). Refaire la pose ne demande donc ni reconstruction du niveau ni réimport.

| Fichier | Contenu |
|---|---|
| `tools/gd_export.py` | matières, maisons creuses, portes, export FBX |
| `tools/gd_interieur.py` | pièces, escalier, piano, cheminées, meubles d'`assets/interieurs` |
| `tools/gd_tram.py` | tramway (inventé) |
| `tools/gd_abords.py` | rues, voies, jardins, chênes, collisions, vie, lieux |
| `unreal/VieuxCarre/Plugins/VCGarden` | jour et nuit, lampes, tramway, portes, gens, bêtes, calèche, vélo, sons, titres |

## Agrandissement du 26/12 (lots G1 à G3)

La zone praticable passe de 200 x 146 m à 400 x 146 m (x de -200 à 200, y de -66 à 80 ; repère du plan, x vers l'est, y vers le nord). L'avenue, les deux voies et la voûte de chênes sont prolongées aux deux bouts.

| Secteur | Contenu |
|---|---|
| Deux rues transversales | « Rue des Lilas » (x 112 à 124), « Rue des Myrtes » (x -124 à -112) |
| Tramway | butoirs à x = +-192, huit arrêts (+-172, +-132, -70, -24, 22, 70), 7,5 m/s |
| Avenue, côté nord (portes ouvertes) | dentelle rose (x 137), maison au paon et son salon bleu nuit (162,5), brique à colonnes (187,3), villa au belvédère et salle de bal (-137), rotonde (-163), arcades (-187,3) |
| Avenue, côté sud | double perron (137), azur (162,5), jaune beurre (187,3), brique chaulée (-137), sauge (-163), corail (-187,3) |
| Rue des Tourterelles, est | les maisons de `gd_lieux` reprises (`PLACES`), x 58 à 200 |
| Nord-ouest | jardin public des Camélias (x -198 à -126) : long miroir d'eau, pavillon blanc, parterres, bancs |

| Fichier | Contenu |
|---|---|
| `tools/gd_manoirs.py` | les manoirs inventés (six silhouettes : dentelle de fonte, italien, colonnes colossales, rotonde, arcades, double perron), grilles et jardins |
| `tools/gd_salons.py` | salon bleu nuit à arches de brique, bar, salle de bal, salon rose, jardin des Camélias |
| `tools/gd_extension.py` | pose des douze lots, intérieurs, vie des nouveaux secteurs ; écrit `*_garden3.json` |

Après `gd_export.py` et `gd_lieux.py`, lancer `blender ... -P tools/gd_extension.py` puis `python unreal/scripts/garden.py`. Les rues transversales et la vitesse du tramway sont lues dans la fiche (`transversales`, `vitesse_tram`). Les chênes d'origine n'ont pas bougé (les nouveaux ont leur propre graine).

Intérieurs visitables : `gd_interieur` avec des papiers par thème (`THEMES` de `gd_extension.py`) et des pièces remplacées (`gd_salons.py`). La porte d'un intérieur regarde forcément vers -y (le greffon ne tourne pas les vantaux) : les maisons visitables sont toutes du côté nord.

Import sélectif (sans tout refaire) : `VC_BAYOU=materiaux,maillages` avec `VC_BAYOU_MAILLES=<maillages changés>` et `VC_BAYOU_MAT=<matières changées>`. Plan du quartier : `python tools/carte.py garden` (lit `ajouts_garden3.json`).

Vues d'essai ajoutées : `40_*` à `62_*` (manoirs, jardin public, vues hautes, nuit), `63_*` à `72_*` (intérieurs).

## Lumière et blancs

Exposition manuelle (`VCGarden.cpp`) ; les lampes des pièces (`n` = `int`) sont faibles quand la caméra est dehors de jour et montent quand elle entre. Aucun blanc peint au-dessus d'un albédo de 0,6 ; dans `tex()`, la teinte est divisée par ce que la matière applique à la photo (sans cela les crépis clairs brûlaient). Les façades (`SALI`) reçoivent le paramètre `Crasse`.

## Gabarit du tramway

Deux voies (y = -10,6 et -14,1). Les chênes sont en bordure du terre-plein et leurs maillages `gd_chene5t`, `gd_chene6t` sont relevés du côté des voies. `gd_export.py` compte les sommets de chêne à moins de 1,55 m de l'axe d'une voie et sous 6,2 m : la ligne `[gd] gabarit` doit afficher 0.

## Contrôle des placements et des collisions

`tools/gd_controle.py` relit les maillages posés d'après la fiche : appui des personnages fixes et des bêtes, corps et trajets à travers murs, meubles, grilles ou quelqu'un, pieds hors sol, meubles dans le bâti, parois sans collision. `--corrige` écrit `out/bayou/ue/gd_corrections.json` (places, trajets décalés, boîtes ajoutées) que `garden.py` applique. Après tout changement de géométrie ou de vie, repartir de zéro :

```bash
rm out/bayou/ue/gd_corrections.json ; python unreal/scripts/garden.py
blender -b --factory-startup --python-exit-code 1 -P tools/gd_controle.py -- --corrige
python unreal/scripts/garden.py
blender -b --factory-startup --python-exit-code 1 -P tools/gd_controle.py -- --apres     # vérification
```

Au 24/12 (avant, après) : positions de trajet en collision 552 -> 0 sur environ 11 600 ; pieds hors sol 203 -> 23 ; cases de 50 cm à paroi sans collision 135 -> 0 ; meubles dans le bâti 11 -> 3 (la literie sur les trois lits, voulue). Non contrôlés : les membres pendant les animations, les croisements entre personnages en mouvement.

Le vantail des portes s'ouvre à 89 degrés (à 102, lui et son bouton traversaient le promeneur au pied de l'escalier) et porte une boîte de collision, active seulement porte grande ouverte (`VCGarden.cpp`, `TickPortes`) ; `gd_controle.py` ne voit pas les vantaux.

Au 26/12, quartier agrandi (après corrections) : 1 position de trajet en collision sur 27 924, pieds hors sol 72, cases sans collision 0, meubles dans le bâti 6 (la literie des six lits). Le contrôle fusionne les sommets sur une grille et ignore l'herbe en touffes : sans cela il demandait plus de 50 Go.

Plantes grimpantes (glycines, bougainvillées) : `GRIMPANTES` dans `gd_extension.py`, maillages `gd_grimpe_*_vegetation`.

## Fluidité (26/12, avant et après l'agrandissement)

`perf.py <nom> --carte /Game/Garden/L_GardenDistrict --lieux gd_avenue,…` (3440x1440), temps GPU médian en ms. Avant / après : avenue 21,9 / 20,5 ; est 21,1 / 19,7 ; voie 18,9 / 17,9 ; vue haute 17,7 / 17,4 ; café 18,6 / 18,0 ; cimetière 14,4 / 14,6 ; jardin 17,6 / 17,4 ; salon 17,1 / 17,1 ; ancien bout est 14,3 / 15,6 ; ancien bout ouest 15,8 / 18,1 ; course 20,0 / 20,0. Nouveaux points : manoirs 18,9 ; dentelle rose 17,7 ; jardin des Camélias 17,1 ; salon bleu nuit 16,7. Mémoire vidéo au plus : 7,8 Go avant, 9,7 Go après. Les temps processeur de la série « après » ne valent rien (autres programmes actifs) : à-coups à remesurer au calme.

## Commandes

F : monter dans le tramway à l'arrêt, s'asseoir, se lever. T : changer d'heure. Les portes des maisons s'ouvrent à l'approche.

## Essais

`-VCGardenEssai=<dossier>` (vues de `Data/garden/vues.json`, `-VCGardenVues=nom,nom`) : images et `mesures.txt`, puis le jeu se ferme.

Autres essais : `-VCGardenRemy` (Rémy le temps de l'essai) ; sur la ville, `-VCMenuEssai=<dossier> -VCMenuGarden` choisit le Garden District au menu et s'y rend.

Une vue peut suivre ce qui bouge : `action` = `suitV<n>` (véhicule n : 0 calèche, 1 vélo) ou `suitC` (premier promeneur de chien), `p` = place de la caméra dans le repère suivi.

Les os des squelettes Rocketbox s'écrivent « Bip01 Pelvis », « Bip01-Pelvis » ou « Bip01_Pelvis » selon l'import : passer par `OsDe` (sinon le cycliste reste debout sur la selle et la laisse tombe aux pieds).

## Scènes animées (24/12)

`VCScenesGarden.cpp` ; outils : `VCReglages/.../VCMagie.h` ; objets : `tools/magie_mesh.py` et `unreal/scripts/magie.py` (voir docs/BAYOU.md). Aucune ne se joue sous la pluie. Essais : vues `80_*` à `86_*`.

| Scène | Heures | Détail |
|---|---|---|
| Second line | 14 h 30 à 18 h 18 | meneur, fanfare de sept sur `fanfare_*`, ombrelles et danseurs ; aller et retour sur la chaussée nord (y = -4,85, x de -48 à 48). Jambes : clip de marche ; buste : clip de jeu ou de danse (pose finale) |
| Bal sous les chênes | 18 h 18 à 23 h 30 | lampions tendus des grilles aux troncs, x de -9 à 9, orchestre à l'est, sept couples ; les promeneurs qui traverseraient sont cachés |

La calèche se retire pendant les deux.

Pelouses : `gd_export.py` relève des points sur `gd_pelouse` (`gazon_garden.json`), `garden.py` en fait des touffes (`gazon0..2`, sans ombre, visibles jusqu'à 32 m). Écureuils : le modèle sculpté du bayou (`SM_ecureuil`). Fenêtre du fond des halls : voile tiré. Cimetière : chaux, marbre et gravier moins clairs.
