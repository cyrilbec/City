# Les bêtes du secteur d'essai (village sur pilotis du bayou)

Quatre bêtes, fabriquées entièrement par script : **chien catahoula, poule, grand héron, alligator**. La chaîne (`tools/faune/`) est prévue pour
en ajouter d'autres ; aucune autre n'est à produire sans demande. Avancement exact (passes faites, animations, triangles) : `data/faune/etat.json`.
Les quatre bêtes sont en jeu dans `L_Bayou` (premier essai les 26 et 27/12/2026), voir « Dans le jeu ».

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

- Blender : mètres, z en haut, la bête regarde +x, pieds en z = 0. Unreal : (100x, -100y, 100z) cm (vérifié en jeu : dimensions, axes, os, clips).
- 30 images par seconde. Un clip par piste dans le GLB. Événements datés à l'image dans `fiche.json` et le référentiel.
- Clips sur place : le jeu déplace la capsule à la vitesse indiquée. Clips d'eau (`eau`) : origine à la surface.
- Sons : identifiant `faune_<bête>_<événement>`.

## Dans le jeu

Essayer : `UnrealEditor.exe <projet>/unreal/VieuxCarre/VieuxCarre.uproject /Game/Bayou/L_Bayou -game` ; les bêtes sont au village
sur pilotis (poules dans la cour, deux chiens, héron dans l'eau peu profonde, alligator sur sa berge).

- Code : `VCFaune.cpp` (greffon `VCBayou`, niveau `L_Bayou` seulement : rien n'est posé dans le niveau). Il lit
  `unreal/VieuxCarre/Data/bayou/faune.json` (qui, où, volume) et le référentiel (`data/faune/`, sinon `Data/bayou/faune/`).
- Revenir en arrière : lancer avec `-VCFauneNon`, ou la commande `vc.faune 0`, ou retirer `Data/bayou/faune.json`.
  `vc.faune.volume`, `vc.faune.journal 1`, `vc.faune.ordre <bête> <envol|clip:nom|...>`.
- Réimporter (session Unreal) : `VC_FAUNE=poule` (ou rien pour les quatre, `aucune` pour les seuls sons), `VC_FORCE=1`, puis
  `UnrealEditor-Cmd.exe <projet> -run=pythonscript -script=<racine>/unreal/scripts/faune_import.py`.
- Sons : `tools/faune/sons_ia.py` hors session Unreal. Une partie des prises sort muette (retirées, sauvées nulle part) : les
  événements sans son sont silencieux (compte « absents » du journal). Restent à produire ou refaire : les pas de poule et ses
  picorements, le halètement et le second grognement du chien, le second pas du héron, le pas lourd de l'alligator.
- Images d'essai : `-VCFauneEssai=<dossier> [-VCFauneSeules=motif,motif]` (vues dans `Data/bayou/faune_vues.json`) ; les passes
  sont dans `out/faune/essai_jeu/passe_N/`.
- Gestes du joueur avec les bêtes (`data/faune/gestes.json`, 8 gestes, pas encore animés) : quand ils seront écrits, les exporter
  comme ceux des objets (`blender/objets_gestes_animer.py --fbx --avec-maillage`) et les jouer par le même chemin que
  `VCObjets.cpp` (personnage source caché, recopié sur Camille), la bête tenant le rôle de l'objet.
- Objets du secteur et gestes du joueur : voir `docs/GESTES.md`, « Dans le bayou ».

## Défauts vus en jeu (27/12)

- Alligator : museau et intérieur de la gueule à plat (les mâchoires ouvertes font deux planches).
- Chien : le collier se lit comme un gros tuyau lâche, de près.
- Poule barrée : allure de dindon ; ailes de la poule et du héron en bandes étagées.
- Poules la nuit : elles dorment au sol au pied des piliers, pas perchées.
- Performances (27/12, `perf.py`, 3440x1440, préréglage Qualité, trois points de vue du village, avec puis sans bêtes ni objets) :
  temps GPU 23,0 / 25,8 / 18,4 ms avec, 23,0 / 25,8 / 19,0 ms sans (42, 38 et 52 images/s) : le coût des bêtes et des objets ne se
  voit pas (fil de jeu + 0,3 ms). Le décor lui-même donne 38 à 52 images/s. Sans le contenu neuf, la troisième vue a des images
  irrégulières (p95 87 à 89 ms, deux séries), non expliqué. Sorties : `out/vieux_carre/unreal/perf/bayou_essai_*/`.

## Défauts connus (vus sur les dernières planches Blender)

- Aucune bête n'a été comparée à des photos de référence : le réalisme est jugé à l'œil sur les planches.
- Héron : les couvertures des ailes se lisent en bandes étagées de près ; patte repliée, on devine encore le bout du pied sur le dos.
- Poule : duvet du cou en petits éclats plats de près ; au repos sur le perchoir le cou rentré dessine une boucle ; à la toilette il fait un anneau.
- Chien : pendant la chute (« mort »), les pattes entrent d'environ 2 cm dans le sol le temps de la roulade.
- Vues de trois quarts des clips d'eau du chien : la surface se voit à peine, il paraît marcher ; juger sur les vues de côté.

## Juger une passe

Chaque passe : `modele.png` (vues et gros plans), puis pour **chaque** clip une suite de 8 images sous deux angles
(`anim_cote_*.png`, `anim_trois_quarts_*.png`). Les regarder toutes, noter les défauts dans la note de la passe suivante.
`valider.py` refuse une bête qui a moins de 4 passes.
