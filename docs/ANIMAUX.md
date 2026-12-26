# Les bêtes du secteur d'essai (village sur pilotis du bayou)

Quatre bêtes, fabriquées entièrement par script : **chien catahoula, poule, grand héron, alligator**. La chaîne (`tools/faune/`) est prévue pour
en ajouter d'autres ; aucune autre n'est à produire sans demande. Avancement exact (passes faites, animations, triangles) : `data/faune/etat.json`.
Rien n'a encore été essayé dans Unreal.

## Fabriquer

```bash
B="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
# une bête, ou les quatre (« secteur ») ; un seul Blender à la fois
"$B" -b --factory-startup --python-exit-code 1 -P tools/faune/construire.py -- poule --passe 5 --note "ce que cette passe corrige"
# retoucher quelques clips seulement (planches des clips cités, pas d'export ni de fiche)
"$B" -b --factory-startup --python-exit-code 1 -P tools/faune/construire.py -- poule --anims marche,mort
# puis, sans Blender, dans cet ordre
python tools/faune/sons.py
python tools/faune/referentiel.py
python tools/faune/gestes_faune.py
python tools/faune/valider.py
```

Graines fixes : même code, mêmes bêtes. Le chien part du labrador du projet (`assets/`, « Labrador Dog » de kenchoo, CC BY 4.0 : la mention de
`assets/CREDITS.md` reste due) ; sans `assets/`, le chien ne se construit pas, les trois autres si. Rien n'a été téléchargé.

## Fichiers

| Fichier | Contenu |
|---|---|
| `tools/faune/commun.py`, `maillage.py`, `outils_blender.py`, `planches.py`, `construire.py` | la chaîne : squelettes, sculpture, plumes, textures, poids, clips, LOD, GLB, planches |
| `tools/faune/chien.py` | catahoula (peau, squelette et mouvements de base repris de `blender/animaux.py`) |
| `tools/faune/oiseau.py`, `anim_oiseau.py`, `fiches_oiseaux.py`, `basse_cour.py` | famille des oiseaux ; poule et héron |
| `tools/faune/alligator.py` | alligator (volumes et couleurs repris de `tools/bayou_anatomie.py`) |
| `tools/faune/comportements.py` | horaires, automate, environnement, personnages |
| `tools/faune/sons.py`, `sons_ia.py` | catalogue des sons ; script de génération (jamais lancé : carte graphique) |
| `tools/faune/gestes_faune.py` | gestes du personnage avec les bêtes, au format de `docs/GESTES.md` |
| `tools/faune/referentiel.py`, `valider.py` | référentiel et contrôles |
| `unreal/scripts/faune_import.py` | import dans `/Game/Faune` (**écrit, jamais exécuté**) |
| `data/faune/` | `referentiel.json`, `sons.json`, `gestes.json`, `etat.json` |
| `out/faune/<id>/` | `SK_<id>.glb` (+ `_LOD1`, `_LOD2`), `textures/`, `fiche.json`, `passes.json`, `passe<N>/` (planches) |

Les fiches de passereaux de `fiches_oiseaux.py` et `out/faune/cardinal/` sont des restes d'avant la réduction au secteur d'essai : non finis, à ne pas livrer.

## Conventions

- Blender : mètres, z en haut, la bête regarde +x, pieds en z = 0. Unreal attendu : (100x, -100y, 100z) cm — **à vérifier**.
- 30 images par seconde. Un clip par piste dans le GLB. Événements datés à l'image dans `fiche.json` et le référentiel.
- Clips sur place : le jeu déplace la capsule à la vitesse indiquée. Clips d'eau (`eau`) : origine à la surface.
- Sons : identifiant `faune_<bête>_<événement>`.

## Brancher dans le jeu (reste à faire)

1. `VC_FAUNE=poule` puis `unreal/scripts/faune_import.py` ; vérifier échelle, axes, textures, clips, niveaux de détail.
2. Un greffon (ou l'extension de `VCAnimaux`) qui lit `referentiel.json` : automate, horaires, réactions, capsule, événements -> sons et effets.
3. Placer le secteur autour du village (`tools/bayou_plan.py`), avec les perchoirs (rambardes, têtes de pilotis), les berges et les nids.
4. Générer les sons (`sons_ia.py`, hors session Unreal) et les trier.
5. Animer les gestes : `blender/gestes_animer.py` ne lit aujourd'hui que les armes.

## Défauts connus (vus sur les dernières planches)

- Aucune bête n'a été comparée à des photos de référence : le réalisme est jugé à l'œil sur les planches.
- Héron : les couvertures des ailes se lisent en bandes étagées de près ; patte repliée, on devine encore le bout du pied sur le dos.
- Poule : duvet du cou en petits éclats plats de près ; au repos sur le perchoir le cou rentré dessine une boucle ; à la toilette il fait un anneau.
- Chien : pendant la chute (« mort »), les pattes entrent d'environ 2 cm dans le sol le temps de la roulade.
- Vues de trois quarts des clips d'eau du chien : la surface se voit à peine, il paraît marcher ; juger sur les vues de côté.

## Juger une passe

Chaque passe : `modele.png` (vues et gros plans), puis pour **chaque** clip une suite de 8 images sous deux angles
(`anim_cote_*.png`, `anim_trois_quarts_*.png`). Les regarder toutes, noter les défauts dans la note de la passe suivante.
`valider.py` refuse une bête qui a moins de 4 passes.
