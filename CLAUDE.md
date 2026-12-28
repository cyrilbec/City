# Instructions du projet

Générateur de villes 3D réglable par une fiche JSON ; premier cas : le Vieux Carré de La Nouvelle-Orléans et la cathédrale Saint-Louis.
But final : s'y promener dans **Unreal**, avec le rendu le plus réaliste possible. L'utilisateur juge en comparant aux photos qu'il envoie. Lui répondre en français.

- **Performances : seulement dans Unreal** (demandé le 22/12), avec `unreal/scripts/perf.py` ; voir « Performances » dans `docs/UNREAL.md`. Ne pas mesurer ni améliorer la fluidité de la vue Blender.
- Demander l'accord de l'utilisateur (fichiers, source, taille) avant tout nouveau téléchargement, et tenir `assets/CREDITS.md` à jour.
- Garder les quatre préréglages fonctionnels, y compris sans le dossier `assets/`.

Chantiers en cours et répartition entre agents : `docs/TODO.md` (le tenir à jour, s'en servir pour avancer).
**Le jeu est un monde ouvert avec une histoire, « Les Dernières Peaux »** (redemandée par l'utilisateur le 27/12/2026) : un vieux trappeur descend des montagnes vers La Nouvelle-Orléans avec son ballot de fourrures pour sa fille ; fil principal, quêtes secondaires et périodes de liberté.
Les données de `monde/histoire/` font foi (mode d'emploi `LISEZMOI.md`, contrôle `python tools/histoire_controle.py`, aucun nom ni année en clair) ; bible d'auteur dans `docs/histoire/dernieres_peaux/BIBLE.md`. Avant de détailler les autres séquences, construire dans Unreal la séquence P2 « Les lignes » jouable de bout en bout (`docs/TODO.md`).
*Feu et lieu* (`docs/histoire/BIBLE.md`) et Long Live Royal sont écartées. Le moteur d'histoires (`VCHistoires`) est retiré ; dernier état et scène du cercueil dans la branche locale `archive/long-live-royal`. Les zones et tous les éléments graphiques sont gardés, y compris ceux faits pour les histoires (`blender/dur/`, `/Game/Histoires`, `/Game/Leontine`). Les textes anciens (`docs/royal/`, dont la bible de l'utilisateur, à ne pas modifier ; `docs/HISTOIRES.md`, `docs/QUARTIER_VIVANT.md`) sont en sommeil. Les dialogues de rue servent encore (`tools/ecrit_recit.py`).

À lire selon la tâche : `LISEZMOI.md` (usage, clés de la fiche), `docs/REALISME.md` (ajouter des détails), `docs/UNREAL.md` (export vers Unreal : `blender/export_unreal.py`, projet `unreal/VieuxCarre`, `unreal/scripts/importer.py` et ses étapes ; matériaux, lumière jour/nuit, foule, oiseaux, intérieur de la cathédrale).
- **Unreal : ne refaire que ce qui a changé.** Passer par la commande unique incrémentale décrite en tête de `docs/UNREAL.md` (essayer d'abord l'option à blanc). Ne jamais forcer un réimport complet des maillages (environ 55 min) ni reconstruire tout le niveau sans raison écrite dans cette section. Une seule session Unreal à la fois sur le projet.

## Éléments 3D et animations : au moins 4 itérations

Demandé par l'utilisateur le 26/12/2026. Tout élément 3D que l'on crée ou modélise (objet, bâtiment, véhicule, végétation, animal, personnage, terrain…) passe par **au moins 4 itérations** avant d'être déclaré fini.
- Une itération : construire, produire les images (plusieurs angles et un gros plan ; dans Unreal aussi si l'élément y va), les regarder en les comparant aux références, noter les défauts, puis ajouter des détails et corriger.
- Chaque itération apporte un changement visible. Garder les images de chaque passe et la liste des corrections, et le dire dans le compte rendu (nombre de passes faites).
- Corriger le code, le gabarit ou la fiche, jamais le `.blend` à la main ; rester dans le budget de triangles.
- **Les animations aussi** (personnages, animaux, objets qui bougent, tissus, végétation) : au moins 4 passes. Les juger en mouvement (suite d'images ou vidéo, sous au moins deux angles) : pieds qui glissent, mains mal placées, objets ou vêtements traversés, à-coups, poids et rythme, raccords entre gestes.
- Qui délègue un travail 3D ou d'animation à un agent lui transmet cette règle.

## Animations : garde-fous obligatoires

Après tout export d'animation de personnage : `python tools/controle_animations.py <groupe>` (`docs/ANIMATIONS_GARDE_FOUS.md`).
Un geste n'est pas fini tant que la commande échoue ; corriger le geste, jamais les seuils ni la dette (`data/anim/`) sans l'accord de
l'utilisateur. Le script ne remplace pas le regard : voir le geste en mouvement avant de l'annoncer bon.

**Tester vite : `docs/TESTER_ANIMATIONS.md`** (chiffres, puis Blender, puis carte d'essai presque vide ; le décor réel une seule fois à la fin).

## Chaîne

`generate.py` → `cityforge/` (plan, Python pur ; `cityforge/vie.py` : cheminements et activités pour Unreal) → `out/<ville>/city.json` → `blender/build_city.py` (Blender 5.3 sans interface) → `.blend` et rendus Cycles.
Les `.blend` de `out/` sont régénérés : ne jamais les corriger à la main, modifier le code.

| Fichier de `blender/` | Contenu |
|---|---|
| `build_city.py` | assemblage, sol, points de vue (`shots`), réglages de rendu |
| `meshbuf.py` | `Frame`, `MeshBuf` (maillages), `Instances` (copies) |
| `materials.py`, `photo.py` | matériaux calculés ; versions à base de photos, objets Poly Haven, ciel |
| `buildings.py`, `modules.py`, `details.py` | bâtiments ; fenêtres, ferronneries, végétation ; ordres classiques |
| `landmarks.py`, `cathedral.py`, `square.py`, `statue.py` | monuments |
| `napoleon.py` | Napoleon House (angle Chartres / St. Louis, `landmarks.napoleon_house`) : façades, marquise, balcons, croupe, belvédère, cour ; appelé par `build_city.py` avec le `Builder` |
| `street.py` | placement de toute la vie de rue (`Life`) |
| `streetlife.py`, `commerce.py`, `nature.py`, `signs.py`, `vehicles.py`, `people.py` | objets placés par `street.py` et `buildings.py` |
| `night.py` | ciels du soir, projecteurs, néons, guirlandes, halos |
| `alentours.py` | faubourgs et autre rive (`props.outskirts`), décor lointain ; berge du fleuve (`riverfront`, `berge_life`) |
| `cours.py` | végétation, fontaines, piscines et parkings des cœurs d'îlots (remplace `courtyard_tree`) |
| `salissures.py` | coulures, humidité, rouille des façades et des murs nus : plaques sans ombre |
| `quotidien.py` | défauts d'aplomb, galeries affaissées, climatiseurs, câbles de façade, enseignes pendues (appelé par `buildings.py`) |
| `vegetal_mur.py` | fougères, figuier rampant, lierre, mousse des toits |
| `meteo.py` | option `--meteo` : couvert, pluie, brume |
| `vie.py`, `passants.py`, `apercu_vie.py` | `vie.json` complété depuis la scène ; passants animés et aperçu (`--apercu-vie`) ; voir `docs/UNREAL.md` |
| `usure.py`, `toits.py` | usure de la chaussée et des trottoirs ; équipements des toits plats |
| `optique.py` | brume, halos, vignettage, grain, flou : composition des rendus, n'existe pas dans la scène |
| `leger.py` | versions simplifiées pour la vue Blender seulement |

## Conventions

- Mètres, z vers le haut. `Frame(o, u)` : `p(s, d, z)` avec s le long de la façade, d vers l'intérieur. Les modules regardent vers −y, origine au sol ou au bas de la baie.
- Bords de rue dans `street.py`, `at(s, d)` : d = 0 à la bordure, d > 0 vers la façade, d < 0 sur la chaussée. Dessus du trottoir : `Z0` = 0,16.
- Tout objet répété passe par `inst.add(module, pos, rot, scale, tint, tint2)`, jamais par une copie de maillage.
- Couleurs : `Col` (par face, dans le maillage) ; `tint`, `tint2`, `rnd` (par copie). Dans un matériau, lire ces dernières avec `n.inst(nom)`, qui additionne les deux sources possibles.
- Tirages aléatoires toujours avec une graine fixe : même fiche, même ville.

## Vérifier

```bash
# plan seul : code 1 si un défaut est trouvé
python generate.py presets/vieux_carre.json --seed 3 --out <dossier temporaire>
# une vue, sans enregistrer le .blend
python generate.py presets/vieux_carre.json --vues rue
# la même en brouillon
"C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python-exit-code 1 -P blender/build_city.py -- out/vieux_carre --no-save --shots rue --samples 64 --scale 50
# tout reconstruire : une dizaine de minutes, à lancer en arrière-plan
python generate.py presets/vieux_carre.json --3d --nuit --vues all
```

Regarder les images produites avant d'annoncer un résultat. Après un changement du plan, essayer plusieurs graines sur les quatre fiches ; après un changement 3D, construire aussi une autre ville.
Pour tester sans `assets/`, ne pas déplacer le dossier : lancer `build_city.py` depuis un petit script qui remplace `photo.available` par `lambda: False` et `statue.SCAN` par un chemin absent.
