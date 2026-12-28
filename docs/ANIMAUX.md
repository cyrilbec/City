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
| `tools/faune/sons.py`, `sons_ia.py` | catalogue des sons ; script de génération (local, hors session Unreal : il prend la carte graphique) |
| `tools/faune/gestes_faune.py` | gestes du personnage avec les bêtes, au format de `docs/GESTES.md` |
| `tools/faune/referentiel.py`, `valider.py` | référentiel et contrôles |
| `unreal/scripts/faune_import.py` | import dans `/Game/Faune` (avec `VC_FORCE=1`, les textures sont refaites aussi) ; prend le modèle téléchargé quand il est prêt, sinon la bête procédurale |
| `tools/faune/adapte_modele.py`, `data/faune/modeles_externes.json` | héron, poule et alligator habillés d'un modèle CC BY (voir « Modèles téléchargés ») |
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
  « vie.faune » de `monde/zones/10_bayou/village.json` (qui, où, volume ; puis `python tools/secteurs.py publier`) et le référentiel (`data/faune/`, sinon `Data/bayou/faune/`).
- Revenir en arrière : lancer avec `-VCFauneNon`, ou la commande `vc.faune 0`, ou retirer « faune » de la fiche.
  `vc.faune.volume`, `vc.faune.journal 1`, `vc.faune.ordre <bête> <envol|clip:nom|...>`.
- Réimporter (session Unreal) : `VC_FAUNE=poule` (ou rien pour les quatre, `aucune` pour les seuls sons), `VC_FORCE=1`, puis
  `UnrealEditor-Cmd.exe <projet> -run=pythonscript -script=<racine>/unreal/scripts/faune_import.py`.
- Sons : `tools/faune/sons_ia.py` hors session Unreal (environ 30 s par prise). Une prise muette est refaite avec une autre graine
  (3 essais) puis abandonnée ; les variantes se lisent à la suite (`_0`, `_1`...), sans trou. Au 27/12 : les 77 événements ont au moins
  une prise (les pas, coups de bec, caquets et aboiements en ont plusieurs) ; **personne ne les a écoutées**. Volume : `faune.json`.
- Images d'essai : `-VCFauneEssai=<dossier> [-VCFauneSeules=motif,motif]` (vues dans `Data/bayou/faune_vues.json`) ; les passes
  sont dans `out/faune/essai_jeu/passe_N/` (bêtes procédurales) et `photo_*/` (modèles téléchargés). Un motif sans `*` ne prend rien et
  le jeu reste ouvert.
- Animations en jeu : `-VCFauneVues=faune_vues_photo.json` (chaque clip principal de la poule, du héron et de l'alligator, de côté et de
  trois quarts, 8 images). La bête est essayée sur la terre ferme : les clips d'eau de l'alligator y sont sous le sol, les juger avec les
  vues `33` à `37` de `faune_vues.json`.
- Quelle bête est importée : `python unreal/scripts/faune_import.py --liste`. `VC_FAUNE_PROCEDURALE=1` force les bêtes procédurales ;
  c'est aussi le repli automatique sans `assets/` ou sans `out/faune/<bête>/photo/`.
- Gestes du joueur avec les bêtes (`data/faune/gestes.json`, 8 gestes, pas encore animés) : quand ils seront écrits, les exporter
  comme ceux des objets (`blender/objets_gestes_animer.py --fbx --avec-maillage`) et les jouer par le même chemin que
  `VCObjets.cpp` (personnage source caché, recopié sur le joueur), la bête tenant le rôle de l'objet.
- Objets du secteur et gestes du joueur : voir `docs/GESTES.md`, « Dans le bayou ».

## Défauts vus en jeu (27/12)

Corrigés le 27/12 : museau et gueule de l'alligator, collier du chien, ailes en bandes plates de la poule et du héron, robe barrée,
yeux des oiseaux et de l'alligator (globes à l'envers : un creux rouge à la place de l'oeil dans Unreal), oeil, bec et crête qui
sortaient de la tête des oiseaux quand elle tourne (peau restée sur le cou), textures qui restaient de
l'ancien import (plaques lisses sur la peau), matériaux à une seule face.

- Poule : de près le plumage reste plus lisse et plus uni qu'une vraie poule, les tectrices se lisent en petites écailles.
- Poules la nuit : elles dorment au sol au pied des piliers, pas perchées.
- Performances (27/12, `perf.py`, 3440x1440, préréglage Qualité, trois points de vue du village, avec puis sans bêtes ni objets) :
  temps GPU 23,0 / 25,8 / 18,4 ms avec, 23,0 / 25,8 / 19,0 ms sans (42, 38 et 52 images/s) : le coût des bêtes et des objets ne se
  voit pas (fil de jeu + 0,3 ms). Le décor lui-même donne 38 à 52 images/s. Sans le contenu neuf, la troisième vue a des images
  irrégulières (p95 87 à 89 ms, deux séries), non expliqué. Sorties : `out/vieux_carre/unreal/perf/bayou_essai_*/`.

## Défauts connus (vus sur les dernières planches Blender, bêtes procédurales)

- Aucune bête n'a été comparée à des photos de référence : le réalisme est jugé à l'œil sur les planches.
- Héron : de près (en jeu aussi), l'aile repliée montre encore des rangs de plumes en écailles ; patte repliée, on devine le bout du pied sur le dos.
- Poule : duvet du cou en petits éclats plats de près ; au repos sur le perchoir le cou rentré dessine une boucle ; à la toilette il fait un anneau.
- Chien : pendant la chute (« mort »), les pattes entrent d'environ 2 cm dans le sol le temps de la roulade.
- Vues de trois quarts des clips d'eau du chien : la surface se voit à peine, il paraît marcher ; juger sur les vues de côté.

## Modèles téléchargés (héron, poule, alligator)

`tools/faune/adapte_modele.py -- <bête> --passe N` habille le squelette et les clips de la bête procédurale avec un modèle
CC BY de `assets/models/faune/` (auteurs dans `assets/CREDITS.md`, liste dans `data/faune/modeles_externes.json`).
Sorties à part, dans `out/faune/<bête>/photo/` (`SK_*.glb`, LOD, textures, fiche) : la bête procédurale n'est pas touchée et
reste le repli sans `assets/`. Blender avec `--factory-startup --disable-autoexec` (fichiers tiers). Options utiles : `--anims a,b`,
`--sans-export`, `--sol`, `--planches modele,anims|gros`, `--gros clip:image,...`.
Comparaison Blender : `out/faune/essai_modeles/comparaison_avant_apres.png` ; en jeu, avec photos : `out/faune/essai_jeu/avant_apres_betes_photo.png`.

**En jeu dans `L_Bayou` depuis le 27/12** (les trois). Corrigé pendant les passes en jeu : écailles, mâchoire crème et peau de l'alligator ;
alligator qui flottait en l'air dans les clips d'eau (le relèvement au-dessus du sol s'y appliquait) ; poule : aile repliée reculée
(elle faisait des bras croisés sur le poitrail), ventre qui s'ouvrait en corbeille couchée ou morte, tête qui disparaissait dans le
poitrail à la toilette (jusqu'à 92 % de ses points, 23 % au plus maintenant) ; héron au bec qui bâillait et trop pâle ; bouts d'ailes
du héron sous le sol dans « mort » (24 cm, 1 cm maintenant). Les niveaux de détail 1 et 2 ont été regardés de près en les forçant
(`-dpcvars=r.SkeletalMeshForceLOD=1` puis `2`) : pas d'écart visible à ces vues.

Restes :
- Héron : au loin, au soleil rasant devant le marais sombre, il paraît presque blanc (l'ancien héron aussi : exposition de la scène) ;
  ailes ouvertes encore procédurales.
- Poule : silhouette trop ronde et trop droite à côté des photos, cou peu dégagé, facettes visibles (3 844 triangles) ; morte, le corps
  reste anguleux ; ailes en palettes courtes à la toilette et au bain de poussière ; bas du duvet dentelé ; robe barrée lisible de près
  seulement.
- Alligator : mort sur le dos, ventre très clair en plein soleil.

Performances (27/12, `perf.py`, mêmes trois vues et réglages que ci-dessus, `out/vieux_carre/unreal/perf/bayou_photo_avec/`) : temps GPU
23,0 / 25,8 / 18,6 ms (avant : 23,0 / 25,9 / 18,5) ; 42 / 38 / 52 images/s ; mémoire vidéo au plus 7 977 Mo (environ 100 Mo de plus).
Un autre programme occupait le processeur : seuls les temps GPU comptent.

## Juger une passe

Chaque passe : `modele.png` (vues et gros plans), puis pour **chaque** clip une suite de 8 images sous deux angles
(`anim_cote_*.png`, `anim_trois_quarts_*.png`). Les regarder toutes, noter les défauts dans la note de la passe suivante.
`valider.py` refuse une bête qui a moins de 4 passes.
