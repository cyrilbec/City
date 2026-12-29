# TRELLIS.2 en local : d'une image à un modèle 3D

Installé le 29/12/2026 sur ce PC (RTX 5060 Ti 16 Go, 32 Go de mémoire) dans `E:\TRELLIS-Studio`, hors du dépôt, avec l'accord de
l'utilisateur, qui a accepté lui-même la licence DINOv3. Application tierce : <https://github.com/yoslo59/TRELLIS-Studio> (MIT) ;
modèles : `microsoft/TRELLIS.2-4B`. **Rien à télécharger ni à installer pour s'en servir.**

Ce qui est ci-dessous a été essayé. Le reste (interface web, profils « High Quality GGUF », Hi3D, squelette, 1536) ne l'a pas été et
demande des composants non installés : ne pas les installer sans accord.

## Générer un modèle

On n'utilise pas l'interface : on appelle directement `worker.py`, un processus par objet.

1. Créer un dossier de travail, par exemple `E:\TRELLIS-Studio\essais\<nom>`.
2. Y mettre `input.png` : **un seul sujet**, entier, sur fond uni (le fond est détouré automatiquement si l'image n'a pas de
   transparence). Découper la vue voulue dans la planche ; une vue de trois quarts marche bien pour une tête.
3. Y mettre `settings.json` :

```json
{"name": "Abel tete", "resolution": 1024, "seed": 7, "height_m": 0.42,
 "triangles": 200000, "texture_size": 2048, "remove_bg": true, "preset": "detail"}
```

`height_m` est la hauteur de tout l'objet visible sur l'image (ici la tête et les épaules).

4. Lancer (Bash) :

```bash
cd /e/TRELLIS-Studio/app/TRELLIS-Studio-main
PYTHONUTF8=1 ./.venv/Scripts/python.exe -B worker.py E:/TRELLIS-Studio/essais/<nom> > E:/TRELLIS-Studio/essais/<nom>/log.txt 2>&1
```

Sortie : `model.glb` (texturé), `result.json` (triangles, durée), `status.json` (avancement ou erreur), `prepared.png` (image détourée).

5. Contrôler sous quatre angles :

```bash
"C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python-exit-code 1 -P tools/trellis/vues.py -- E:/TRELLIS-Studio/essais/<nom>/model.glb E:/TRELLIS-Studio/essais/<nom>/vues.png
```

## Durées et limites mesurées

| `resolution` | Durée | Qualité sur la tête d'Abel |
|---|---|---|
| 512 | environ 2 min | ressemblante ; cheveux en rubans épais avec de petits trous, peau sombre |
| 1024 | environ 12 min | mèches fines sans trous visibles, rides et taches de rousseur |

- En 1024, **lancer en arrière-plan** : la limite de 10 minutes d'une commande coupe la génération.
- Une seule génération à la fois, Unreal et Blender fermés (mémoire juste). Aucun manque de mémoire constaté.
- Toujours autour de 190 000 triangles : à alléger pour le jeu.
- Sortie d'un seul bloc, sans squelette ni animation. Pour des vêtements amovibles, générer chaque élément depuis sa propre image.
- Yeux flous et plissés sur la tête essayée.
- Les armes à feu ne se font pas ainsi : elles sont faites dans Blender (`docs/ARMES.md`).

## Utiliser le résultat dans Blender

- Importé par `bpy.ops.import_scene.gltf`, le modèle regarde vers −y, z vers le haut.
- Le dépliage est découpé en milliers d'îlots : **souder les sommets** (`bmesh.ops.remove_doubles`, 1e-5) avant tout allègement,
  sinon `DECIMATE` troue le maillage. Les UV restent justes (elles sont par coin).
- Supprimer l'attribut `custom_normal` avant d'alléger, sinon l'ombrage est facetté.
- Exemple complet (calage sur les yeux, coupe au cou, retrait de la chemise, poids, version sous chapeau) :
  `blender/trappeurs/t_tete.py`, appelé par `blender/trappeurs/build.py`. **Non fini** (29/12) : trois passes vues ; la quatrième
  (raccord du cou, rapproché dans le code) n'a pas été regardée, ni la version avec le chapeau. Il restait une tache de peau claire
  à l'avant du cou. Essais dans `out/trappeurs/trellis/` (non versionné) ; sans le fichier, la tête MetaHuman reste.

## Fichiers et pièges

- Licences : Studio et TRELLIS.2 sous MIT ; DINOv3 sous licence Meta (restrictions d'usage) ; détourage U2-Net non vérifié.
  Le profil UltraTex utilise FLUX.2 Klein, **non commercial** : ne pas l'activer.
- L'installateur exige 40 Gio libres et refuse de reprendre sinon (il reste environ 20 Gio sur E:).
  `E:\TRELLIS-Studio\finir.py` refait seulement les dernières étapes (téléchargements manquants et vérification).
- Après un redémarrage en cours d'installation, `dinov3.zip` avait la bonne taille mais était en partie vide (empreinte fausse) :
  le fichier abîmé est gardé sous `.downloads\dinov3.zip.abime` (environ 1 Gio, supprimable avec l'accord de l'utilisateur).

## 1536 et personnage entier (essayé le 29/12)

- 1536 fonctionne sans rien installer, textures en 2048 (il n'y a pas de 2048 en géométrie). Corps : 6 min, résolution tenue.
  Tête en buste : 18 min, ramenée d'elle-même à 1280 (limite de jetons).
- Personnage entier : vêtements et bottes bons, **visage inutilisable** (pas d'yeux). Générer la tête à part et la monter :
  `blender -b --factory-startup --python-exit-code 1 -P tools/trellis/abel.py -- <passe>` (recalage, coupe, foulard, teinte),
  sorties dans `out/trappeurs/trellis/abel_1536` (`abel.glb`, environ 313 000 triangles, sans squelette).
- `tools/trellis/gros_plans.py` : rendu doux, pour les modèles gris clair que `vues.py` sature.

Personnage entier élément par élément (entrées, référentiel, file, finition, assemblage) : skill `personnage-par-elements` (`.claude/skills/personnage-par-elements/SKILL.md`).
