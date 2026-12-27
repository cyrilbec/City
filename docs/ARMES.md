# Armes (années 1920)

Accessoires de jeu modélisés dans Blender : **extérieur seul**, sans mécanisme interne ni marque. Pas avec 3D Builds (fabrication d'objets réels, pas d'armes, pas de GLB). Les enfants ne sont jamais des cibles.

## Fabriquer

```powershell
& "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P blender/armes.py -- --out out/armes --planche
```

Les 24 premiers modèles, leurs vignettes, les planches de contrôle et `data/armes/referentiel.json`.

```powershell
& "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P blender/armes_plus.py -- --out out/armes
```

Les 59 modèles de la seconde série (mêmes options qu'`armes.py`), ajoutés au même référentiel. Ensuite `python blender/armes_gestes.py` (section `gestes`, voir `docs/GESTES.md`).

## La seconde série

| Catégorie | Armes |
|---|---|
| Armes de poing (7) | revolver de l'Ouest, revolver court, gros revolver, pistolet de poche, pistolet long, lance-fusée, pistolet à percussion |
| Armes d'épaule (9) | carabine .22, fusil à poudre noire, fusil à un coup, mousqueton, fusil et carabine semi-automatiques, fusil antichar, fusil-mitrailleur, lance-flammes |
| Position (1) | canardière de pirogue |
| Armes blanches (11) | machette, couteaux de boucher, à dépecer, à lancer et à cran d'arrêt, couperet, pic à glace, canne-épée, sabre, serpe, tomahawk |
| Contondantes (13) | poing américain, assommoir, batte, canne, bouteille cassée, poêle, marteau, clé à molette, pied-de-biche, masse de tranchée, chaîne, fouet, pelle de tranchée |
| `arme_d_hast`, à deux mains (11) | hache, pioche, pelle, fourche, faux, masse, rame, gaffe, lance, harpon, foëne |
| `arme_de_trait` (4) | arc, flèche, arbalète, lance-pierre |
| Explosifs (3) | dynamite, paquet de dynamite, bouteille incendiaire |

Les gestes des personnages se déduisent de la catégorie. Arc, arbalète, lance-pierre, flèche, fouet, chaîne, faux, rame, pelle et pioche ont en plus les leurs (`docs/GESTES.md`). Reste à revoir : le lance-flammes.

```powershell
python tools/armes_generer.py --variantes 60
```

Les variantes à graine des deux séries (`--seules` pour un choix ; même arme et même graine : même objet), en reprenant là où il s'est arrêté ; `out/armes/referentiel_variantes.json`, `out/armes/catalogue.csv`, `data/armes/sons.json`. Une seule arme ou quelques graines : `blender/armes.py -- --seules revolver --graines 7,12-15`.

Fabriqué le 27/12 : 2330 variantes (1137 pour la première série avec `--variantes 60`, 1193 pour la seconde avec `--variantes 30`) et 870 sons décrits (903 avec la remise de cartouches de 9 fusils : son `cartouches` ajouté d'office, `REMPLISSAGE` dans `blender/armes_sons.py`, sans animation « recharger »). Après correction des gestes et des matières : 949. Une description corrigée se reporte sans Blender avec `python tools/armes_sons_maj.py` ; les sons des objets sont dans `tools/objets_sons.py` ; la liste à relire : `python tools/liste_sons.py` → `docs/SONS_A_GENERER.md`.
Pour densifier la seconde série : `--variantes 60` avec `--seules` (le générateur reprend là où il s'est arrêté).

Environ 2 Mo par arme (texture 2048 px pour les grandes, 1024 pour les petites).

## Itérations

Règle du projet : au moins 4 passes par élément. Les planches de chaque passe sont dans `out/armes/passes/pN/`, la liste des corrections dans `out/armes/passes/corrections.md`.
Les 24 premières armes ont reçu leur 4e passe après la fabrication de leurs 1137 variantes : ces variantes gardent les modèles de la 3e passe.
Pour les reprendre, supprimer `out/armes/fiches/<arme>_g*.json` puis relancer le générateur.

## Fichiers

| Fichier | Contenu |
|---|---|
| `blender/armes.py` | formes, squelettes, animations, export, référentiel, planches |
| `blender/armes_cuisson.py` | un atlas par arme : couleur, ORM, normale ; arêtes usées, crasse, rouille, peintures |
| `blender/armes_variantes.py` | ce que la graine fait varier : usure, finition, bois, plaquettes, proportions, canons sciés, accessoires |
| `blender/armes_fiches.py` | textes pour les joueurs, réglages de jeu proposés, tenue, moments des animations |
| `blender/armes_sons.py` | descriptions des sons |
| `tools/armes_generer.py`, `tools/armes_sons_ia.py` | série ; sons avec MOSS-SoundEffect |
| `blender/armes_plus.py`, `armes_plus_donnees.py` | seconde série : formes, squelettes, animations ; textes, sons, variantes |
| `tools/armes_passes.py` | planches de contrôle d'une passe : trois vues, deux gros plans, chaque animation en suite d'images sous deux angles (`--passe 2 --seules arc,fouet`, dans `out/armes/passes/pN/`) |

## Référentiel

`data/armes/referentiel.json` : pour chaque arme, noms et descriptions (fr, en), catégorie, réglages de jeu, fichiers, dimensions, tenue (mains, index, appui d'épaule, posture), ligne de visée, segment qui blesse, os (parents, pivots, pièces, courses), animations image par image avec événements et mains à suivre, sons. Les champs `unreal_cm` valent (100x, −100y, 100z).

`out/armes/referentiel_variantes.json` : entrées courtes. Une variante reprend le squelette, les animations et les événements de `variante_de`.

## Sons

Chaque son a un identifiant, une durée, un texte en anglais pour le modèle, un texte à éviter et une description en français ; `data/armes/sons.json` les réunit sans doublon.

```powershell
assets/generateur_sons/venv/Scripts/python.exe tools/armes_sons_ia.py "tir_*" --prises 3
```

Carte graphique : ni pendant une session Unreal, ni pendant la fabrication des armes. Sinon ajouter `--cpu` (processeur seul, bien plus lent). Les prises sont des candidats à trier à l'oreille.

## Dans Unreal

Essayé le 26/12 sur un projet à part (`tools/armes_unreal_essai.py`, détails dans `docs/GESTES.md`) : les 24 GLB s'importent par Interchange
avec les bonnes dimensions, les os, la bouche du canon et les animations.

- En jeu, placer l'arme sur l'os `objet` du personnage (voir `docs/GESTES.md`), qui porte aussi les gestes ; sans geste, l'attacher à la main
  droite par son origine et placer la main gauche sur l'os `main_gauche` par cinématique inverse.
- Reste à vérifier : les pistes de type `echelle` (élastiques du lance-pierre, mèches), qui étirent un os.
