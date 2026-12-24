# Garden District praticable (M38)

Niveau à part, `/Game/Garden/L_GardenDistrict`, accessible depuis le menu (quatre lieux « Garden District ») avec Camille ou Rémy. Maisons inventées ; les photos de `references/garden_district` ne servent qu'à juger.

## Chaîne

```bash
python tools/gd_textures.py                                                  # papiers peints, parquet, tableaux, pelouse (dessinés)
blender -b --factory-startup --python-exit-code 1 -P tools/gd_export.py     # maisons, intérieurs, tramway, rues, jardins, chênes taillés
blender -b --factory-startup --python-exit-code 1 -P tools/gd_lieux.py      # cimetière, café, maisons, hôtel
python unreal/scripts/garden.py                                              # Data/garden/garden.json
# puis, une seule session Unreal à la fois :
#   VC_BAYOU=materiaux,maillages VC_BAYOU_MAILLES=gd_... sur unreal/scripts/bayou.py (matières et maillages gd_*)
#   VC_GARDEN=niveau sur unreal/scripts/garden.py (seulement pour créer ou refaire le niveau)
```

Le décor, la vie et les collisions ne sont pas dans le niveau : le greffon `VCGarden` les pose au démarrage d'après `Data/garden/garden.json`. Refaire la pose ne demande donc ni reconstruction du niveau ni réimport.

| Fichier | Contenu |
|---|---|
| `tools/gd_export.py` | matières, maisons creuses, portes, export FBX |
| `tools/gd_interieur.py` | pièces, escalier, piano, cheminées, meubles d'`assets/interieurs` |
| `tools/gd_tram.py` | tramway (inventé) |
| `tools/gd_abords.py` | rues, voies, jardins, chênes, collisions, vie, lieux |
| `unreal/VieuxCarre/Plugins/VCGarden` | jour et nuit, lampes, tramway, portes, gens, bêtes, calèche, vélo, sons, titres |

## Lumière et blancs

Exposition manuelle (`VCGarden.cpp`) ; les lampes des pièces (`n` = `int`) sont faibles quand la caméra est dehors de jour et montent quand elle entre. Aucun blanc peint au-dessus d'un albédo de 0,6 ; dans `tex()`, la teinte est divisée par ce que la matière applique à la photo (sans cela les crépis clairs brûlaient). Les façades (`SALI`) reçoivent le paramètre `Crasse`.

## Gabarit du tramway

Deux voies (y = -10,6 et -14,1). Les chênes sont en bordure du terre-plein et leurs maillages `gd_chene5t`, `gd_chene6t` sont relevés du côté des voies. `gd_export.py` compte les sommets de chêne à moins de 1,55 m de l'axe d'une voie et sous 6,2 m : la ligne `[gd] gabarit` doit afficher 0.

## Contrôle des placements et des collisions

`tools/gd_controle.py` relit les maillages posés d'après `garden.json` : appui des personnages fixes et des bêtes, corps et trajets à travers murs, meubles, grilles ou quelqu'un, pieds hors sol, meubles dans le bâti, parois sans collision. `--corrige` écrit `out/bayou/ue/gd_corrections.json` (places, trajets décalés, boîtes ajoutées) que `garden.py` applique. Après tout changement de géométrie ou de vie, repartir de zéro :

```bash
rm out/bayou/ue/gd_corrections.json ; python unreal/scripts/garden.py
blender -b --factory-startup --python-exit-code 1 -P tools/gd_controle.py -- --corrige
python unreal/scripts/garden.py
blender -b --factory-startup --python-exit-code 1 -P tools/gd_controle.py -- --apres     # vérification
```

Au 24/12 (avant, après) : positions de trajet en collision 552 -> 0 sur environ 11 600 ; pieds hors sol 203 -> 23 ; cases de 50 cm à paroi sans collision 135 -> 0 ; meubles dans le bâti 11 -> 3 (la literie sur les trois lits, voulue). Non contrôlés : les membres pendant les animations, les croisements entre personnages en mouvement.

Le vantail des portes s'ouvre à 89 degrés (à 102, lui et son bouton traversaient le promeneur au pied de l'escalier) et porte une boîte de collision, active seulement porte grande ouverte (`VCGarden.cpp`, `TickPortes`) ; `gd_controle.py` ne voit pas les vantaux.

## Commandes

F : monter dans le tramway à l'arrêt, s'asseoir, se lever. T : changer d'heure. Les portes des maisons s'ouvrent à l'approche.

## Essais

`-VCGardenEssai=<dossier>` (vues de `Data/garden/vues.json`, `-VCGardenVues=nom,nom`) : images et `mesures.txt`, puis le jeu se ferme.

Autres essais : `-VCGardenRemy` (Rémy le temps de l'essai) ; sur la ville, `-VCMenuEssai=<dossier> -VCMenuGarden` choisit le Garden District au menu et s'y rend.

Une vue peut suivre ce qui bouge : `action` = `suitV<n>` (véhicule n : 0 calèche, 1 vélo) ou `suitC` (premier promeneur de chien), `p` = place de la caméra dans le repère suivi.

Les os des squelettes Rocketbox s'écrivent « Bip01 Pelvis », « Bip01-Pelvis » ou « Bip01_Pelvis » selon l'import : passer par `OsDe` (sinon le cycliste reste debout sur la selle et la laisse tombe aux pieds).
