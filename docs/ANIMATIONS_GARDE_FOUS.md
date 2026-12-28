# Animations : garde-fous

Toute animation de personnage, faite par script ou à la main, passe par ces contrôles avant d'être déclarée finie.

## En une commande

```powershell
python tools/controle_animations.py                       # tout ; code 1 au moindre défaut nouveau ou aggravé
python tools/controle_animations.py armes --revue out/revue_animations   # un groupe, avec les planches des clips refusés
```

Groupes : `armes`, `objets`, `passantes`, `passants`, `carabine` (un nouveau dossier d'animations s'ajoute à `GROUPES`).
Un fichier à part : `blender -b --factory-startup -P blender/controle_anim.py -- [--repos squelette.fbx] [--revue dossier] fichiers`.
Les FBX d'animation seule **exigent** `--repos` (sans maillage, Blender prend la première image pour repos et les mesures mentent).

## Ce qui est mesuré

Seuils dans `data/anim/limites.json` : « à regarder » et « refusé », réglés sur 220 mouvements captés (passants Rocketbox), que le refus
laisse presque tous passer.

| Famille | Mesures |
|---|---|
| Articulations | torsion de l'avant-bras (zéro pris dans le repère du coude), poignet plié, coude et genou (trop repliés, de travers ou à l'envers), cou et tête, buste, bras derrière le dos, bras levé sans l'épaule, cuisse en arrière, cheville |
| Mouvement | vitesse d'un membre, à-coup, pied posé qui glisse, corps totalement figé |
| Équilibre et sol | debout immobile avec le poids hors des pieds, partie du corps sous le sol |
| Traversées | main et avant-bras à travers buste, tête, cuisses ; membre à travers un membre ; coude, tibia, pied dans le buste ; **objet tenu** à travers le corps ou dans le sol |

Les corps sont approchés par des capsules et les tolérances des couples de membres viennent des mouvements captés : un contact normal passe,
un enfoncement franc est refusé. Un défaut de 1 à 2 cm ne se voit pas à cette mesure.

## La dette connue

`data/anim/dette.json` liste les défauts qui existaient à l'installation du garde-fou. Ils passent tant qu'ils ne s'aggravent pas ; un clip
nouveau, ou pire qu'avant, est refusé. **La dette doit seulement diminuer** : après une correction, `--ecrit-dette` sur le groupe ; on n'y
ajoute un défaut qu'avec l'accord de l'utilisateur.

## Où le refus est automatique

- `blender/armes_base.py --fbx` (carabine) : un clip refusé est mis de côté en `.fbx.refuse`.
- **Pas encore** : `gestes_animer.py`, `objets_gestes_animer.py`, `armes_gestes*.py`. Lancer la commande ci-dessus après tout export.
  Pour brancher : `import controle_anim` puis `controle_anim.controle(fichiers, repos=...)`, qui rend False en cas de refus.
- **Pas encore en jeu** : les IK de `VCGesteAnim` (le joueur) et `VCMetiers` (métiers) orientent la main sans aucune limite de poignet.

## Corriger : `blender/naturel.py`

Reprend une action image par image en gardant le geste : bassin relevé, objet long basculé hors du sol, pieds (glissade, cheville, orteils),
tête, mains trop brusques adoucies, puis les bras (tour du coude et roulis de la main choisis sur tout le clip, paumes remises sur leur
prise). Un geste que le contrôle accepte n'est pas touché ; second tour, plus ferme, seulement s'il refuse encore.

- Branché dans `gestes_animer.py` (donc aussi `objets_gestes_animer.py`) : GLB et FBX sortent corrigés. `--film` et `--planche` rejouent la
  scène d'origine, sans correction : juger le résultat sur le GLB exporté.
- Autre export : juste après la création de l'action, `naturel.naturalise(arm, act, nom, catalogue)` (rend les défauts restants).
- Essai sans rien écrire : `blender -b --factory-startup -P blender/naturel.py -- --rapport r.json fichiers.glb` (avant / après, et ce que les
  paumes s'écartent de l'objet).

Les prises : la paume est mesurée dans le repère de l'objet, avant et après (la distance à l'objet ne voit pas une main qui glisse le long
d'un manche). Au-delà de 10 cm, la correction est refaite sans basculer l'objet, puis abandonnée. Tenu d'une seule main, l'objet la suit.
Le contrôle, lui, ne mesure pas les prises.

Il corrige des mesures, pas un geste mal conçu : toujours regarder avant et après en mouvement. Deux défauts vus à l'image et pas à la
mesure lors de sa mise au point : une main retournée par un calcul d'angle, et la pose couchée aux bras traînant en arrière (dessin du geste,
à reprendre dans le générateur).

## Ce que le script ne juge pas

Poids, élégance, intention, rythme, regard, doigts sur l'objet. Il reste obligatoire de regarder le geste en mouvement, sous deux angles,
avec un gros plan des mains (planches de `--revue`, puis images avec le personnage et dans Unreal), et de faire les quatre passes de `CLAUDE.md`.

Pour les bras, construire avec `blender/poignets.py` (voir `docs/GESTES_BASE_UNREAL.md`) évite le refus plutôt que de le découvrir.
