---
name: personnage-par-elements
description: Modéliser un personnage élément par élément avec TRELLIS.2 en local à partir d'un kit d'images (corps, tête, habits, objets), avec et sans texture, référentiel d'assemblage, personnage complet, puis passage en MetaHuman pour l'animer. À utiliser dès qu'on demande de modéliser, refaire, assembler ou animer un personnage depuis des images ou un dossier sous E:\Cities\personnages.
---

# Personnage élément par élément (TRELLIS.2 puis MetaHuman)

Répondre en français. Lire aussi `docs/TRELLIS.md` (lancement, limites). La règle des 4 passes de `CLAUDE.md` s'applique à chaque
élément et à l'assemblage. **Noter ici chaque erreur ou découverte** (journal en bas), demandé par l'utilisateur.

## Résultat attendu

Dans `E:\Cities\personnages\<Nom>`, à côté de `sources` (les fichiers de l'utilisateur, jamais modifiés) :

- `referentiel.json` : chaque élément (cote, axe, ancre, position, configuration principale / dessous / poche / variante,
  entrée utilisée, sorties) ;
- `elements\<nn_nom>\` : GLB sans texture, GLB avec texture, `vues.png`, `mesures.json`, `controle\` (une image par passe) ;
- `assemblage\` : `.blend`, GLB complet avec et sans texture, rendus comparés aux références.

Il faut un `sources` avec `Manifest_pieces.json`, `ELEMENTS/<nn_nom>/` (entrée détourée et quatre vues), `MATERIAUX_PBR/` et une
planche en pose A. Si le kit est à la racine du dossier, le déplacer dans `sources`. S'il manque, le préparer avec l'utilisateur.

## Chaîne

Scripts communs à tous ; ce qui est propre au personnage est dans `data/personnages/<nom>.json` (exemple complet : `abel.json`).

```bash
PY=E:/TRELLIS-Studio/app/TRELLIS-Studio-main/.venv/Scripts/python.exe
B="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
PYTHONUTF8=1 $PY -I tools/perso/referentiel.py <nom>                            # référentiel et entrées
python -u tools/trellis/file.py <dossier>/referentiel.json [--seuls 07_tete]     # en arrière-plan, reprenable
"$B" -b --factory-startup --python-exit-code 1 -P tools/perso/element.py -- <nom> [id,id] --passe 1 [--refaire]
"$B" -b --factory-startup --python-exit-code 1 -P tools/perso/assemble.py -- <nom> --passe 1
```

`file.py` ne refait une pièce que si son modèle manque ou si son entrée a changé (changer de `prefixe` dans la fiche pour
garder les anciens essais).

| Clé de la fiche | Contenu |
|---|---|
| `nom`, `nom_complet`, `dossier`, `prefixe` | identité ; `prefixe` nomme les dossiers d'essai TRELLIS |
| `resolution`, `triangles` | réglages TRELLIS (`pieces.<id>.resolution` pour une seule pièce) |
| `detourage_refait` | dossiers dont l'entrée fournie est abîmée (vide au départ) |
| `priorite` | ordre de génération, pièces visibles d'abord |
| `ancres`, `taille_*`, `carrure_manteau_m` | mesures lues sur la planche en pose A |
| `visage` | yeux, sourcils, bouche, menton sur la vue de face de la tête (u, v dans sa boîte) |
| `pieces.<id>` | centre, dimension, axe, pose, configuration ; `jours` (vrais trous) ; `blender` (modèle de `blender/armes.py`) |
| `tuiles`, `matieres`, `teinte` | matières PBR et masques qui disent quelle matière va sur quelle partie |
| `roles`, `lacet_deg`, `orientation_deg` | rôle d'une pièce d'un autre nom ; orientation retouchée ou imposée |

Les ajustements d'`assemble.py` supposent un homme debout en pose A avec manteau, bottes et portage ; un rôle absent est ignoré.

## Règles

Avant de lancer :
1. Lire tout `sources` (LISEZMOI, manifeste, fiches, références). Ses consignes priment.
2. Prendre les entrées fournies telles quelles. Les contrôler toutes sur fond magenta ; ne refaire que les trouées ou tronquées
   (détourage U2-Net local ; GrabCut troue les pièces blanches sur fond gris) et dire la liste avant de lancer.
3. Essayer une pièce avant la série (la tête), regarder le modèle brut sous quatre angles : trous, yeux.
4. Annoncer la durée d'après les mesures. Dire tout écart au « tout en TRELLIS » (armes à feu faites dans Blender, extérieur seul).
5. Une seule génération à la fois, Unreal et Blender fermés, place disque vérifiée (environ 25 Mo par pièce).

Pendant et après :
6. Montrer les rendus par lots sans attendre qu'on les demande ; dire en une phrase ce qu'on fait quand c'est long.
7. Regarder le dos de chaque pièce (TRELLIS l'invente).
8. Corriger le script ou la fiche, jamais le `.blend` à la main.
9. Dire ce qui n'est pas fait : sortie sans squelette, maillages lourds (environ 500 000 triangles) à alléger pour le jeu.

## Résolution

| Résolution | Durée (tête d'Abel) | Résultat |
|---|---|---|
| **512 (choix de l'utilisateur)** | 1 min 20 | aucun trou ; lisse, paupières fermées |
| 1024 | 4 min 18 | yeux ouverts, plus de détail, petits trous aux tempes |
| 1536 | 13 min | grands trous dans le crâne et la nuque : à éviter |

Série de 44 pièces en 512 : environ une heure (50 à 140 s par pièce).

## Animer : MetaHuman

Décidé par l'utilisateur (29/12) : un maillage TRELLIS ne s'anime pas tel quel (ni squelette ni topologie de visage). Corps animé par
Kimodo et IK sur le squelette MetaHuman ; yeux, cheveux et barbe de MetaHuman ; TRELLIS donne la forme du visage, les habits, les objets.

1. Tête aux **paupières ouvertes** (la détection des repères l'exige ; les globes sont une pièce à part).
2. `"$B" -b --factory-startup --python-exit-code 1 -P tools/perso/portrait_mh.py -- <tete.glb> <dossier de travail>` : FBX et portrait.
3. `unreal/scripts/tete_mh.py` (`VC_TETE_DOSSIER`, `VC_TETE_NOM` ; éditeur en `-RenderOffScreen`, verrou `verrou_ue`) : calage
   « tête seule » dans `/Game/<Nom>`, calcul local. Essayé le 29/12 sur
   Abel : ressemblant (nez, mâchoire, froncement, oreilles), rides fines lissées. Comparer avec `tools/perso/compare_mh.py`.
4. Rig et peau par le service en ligne d'Epic : **redemander l'accord** avant d'envoyer le visage.
5. Habits liés au corps MetaHuman : le point le plus risqué, à essayer tôt en mouvement (`docs/ANIMATIONS_GARDE_FOUS.md`).

## Journal des erreurs

| Date | Erreur ou découverte | Ce qu'on fait maintenant |
|---|---|---|
| 29/12 | Entrées refaites alors que la plupart étaient bonnes, sans le dire. | Règle 2. |
| 29/12 | Détourage GrabCut : pièces blanches criblées de trous. | Règle 2 (U2-Net). |
| 29/12 | Série lancée en 1536 sans essai ni durée annoncée. | Règles 3 et 4. |
| 29/12 | Tête : 1536 troué, 1024 petits trous, 512 paupières fermées. L'utilisateur a choisi tout en 512. | Comparer les yeux autant que les trous. |
| 29/12 | Vue de trois quarts : TRELLIS invente le dos (manteau : tube et fausses poches). | Règle 7 ; autre graine ou vue plus parlante. |
| 29/12 | Longs silences, aucun rendu avant qu'on le demande. | Règle 6. |
| 29/12 | La texture TRELLIS d'une vue grise est grise. | Couleur cuite depuis les tuiles PBR, TRELLIS pour le détail. |
| 29/12 | Pièces sorties couchées (mains, foulard). | `element.py` cherche bascule et quart de tour ; `orientation_deg` pour imposer (à revoir si l'image change). |
| 29/12 | Manifeste HD sans `vue_source` : `referentiel.py` s'arrêtait. | Champ facultatif. |
| 29/12 | Kit HD : 45 entrées propres, `detourage_refait` vide, kit déplacé dans `sources`. | Recontrôler à chaque nouveau kit. |
| 29/12 | MetaHuman « tête seule » : « Failed to find pipeline ». | `pipeline_name = "head_only"`. |
| 29/12 | Maillage TRELLIS brut : bouche cassée, tempes bosselées (parois intérieures). | Remaillage voxel à paroi unique, puis allègement (`portrait_mh.py`). |
| 29/12 | Calage sans repères du visage : tête informe. | Portrait yeux ouverts obligatoire ; pas de `commit_posed_state_as_a_pose` en tête seule. |
| 29/12 | Boîtes englobantes non rafraîchies à l'assemblage : moufle et étiquettes à 2 ou 3 m, pantalon trop court. | `view_layer.update()` dans `bb()`. |
| 29/12 | Silhouettes ambiguës : bottes à l'envers, pipe et foulard d'un quart de tour, claie retournée. | Regarder chaque planche ; `lacet_deg` ou `orientation_deg` dans la fiche. |
| 29/12 | Crayon à 85 cm (axe de cote faux dans la fiche). | Contrôler les dimensions de `mesures.json`. |
| 29/12 | Miroir lisse rendu avec une gravure inventée. | Clé `aplati` de la fiche. |
| 29/12 | Personnage complet jugé **pas bon** par l'utilisateur ; résultats supprimés. | Avant de recommencer, lui demander ce qui n'allait pas et le noter ici ; faire juger tôt une pièce et l'assemblage. |
| 29/12 | Vues en pied d’Abel en blanc mat, 1024 : 2 min par essai, trois-quarts meilleur que la face, mais visage mou et yeux vides. La tête découpée dans la même vue et générée seule (10 min) est très supérieure. | Générer la tête à part, même à partir d’une vue en pied. |
| 29/12 | Agrandir les images sources ne sert à rien : TRELLIS ramène toute entrée à 1024 px sur son plus grand côté. | Recadrer sur la partie voulue pour lui donner plus de pixels. |
| 29/12 | Tête montée sur le corps en blanc mat (`tools/trellis/abel_blanc.py`, 8 passes). Garder trop de matière ou enfoncer l’ancienne peau du cou donne des plaques déchirées ; des défauts invisibles à 55 cm se voient à 26 cm. | Supprimer la peau doublée, pas la cacher ; toujours un gros plan du raccord. |
| 29/12 | Col troué par le tri des faces après la coupe (8 passes). Une coupe booléenne par un volume plein autour du cou et de la tête referme tout (3 passes). Le bord du volume ne monte pas devant, sinon l’ancienne barbe reste. | Couper un corps TRELLIS par un volume plein, pas face par face (`creuse` dans `abel_blanc.py`). |
| 29/12 | Matières PBR sur le modèle 1024 (`tools/trellis/abel_textures.py`, 5 passes) : la projection en cube fait des dents de scie sur un motif à carreaux ; des bords de zone crénelés viennent de triangles trop gros. | Motif enroulé autour du torse et des membres ; recouper les triangles avant de découper les zones. |
| 30/12 | Abel refait dans Blender sans TRELLIS (`blender/abel/`) à partir d'une tête et d'un corps MetaHuman remodelés sur les planches. | Solution à préférer pour un humain habillé : squelette, topologie et LOD de tête déjà là. |
| 30/12 | Calage MetaHuman local d'une tête sculptée (`build.py -- --portrait`, puis `tete_mh.py`) : très fidèle, seules les rides fines partent. | Réutiliser `blender/abel/portrait.py` ; rides dans la carte de normales. |
| 30/12 | Poses jamais rendues avant la fin : aile de tissu sous le bras levé, cuisse à travers la jupe du manteau. | Rendre bras levés, accroupi et grand pas dès que la tenue a des poids. |
| 30/12 | Cartes de poils en mosaïque dans Unreal. | Normales copiées de la peau à l'export, et `TwoSidedSign` dans la matière. |
| 30/12 | Animation écrasée dans Unreal : os remis en cm sans rafraîchir la pose. | `update_tag()` avant l'export ; relire le FBX. |
| 30/12 | LODSync : tête comme pilote = LOD4 à 2,5 m ; et hors écran la vue n'est pas dessinée, le LOD reste à 0. | Piloter par la tenue ; photographier à chaque distance pour mesurer. |
| 30/12 | Profil faux alors que la face était bonne ; rides presque absentes. | Mesurer le contour du profil contre la planche, en millimètres ; lire les rides sur la tête nue blanche, sans barbe. |
| 30/12 | Animation réimportée par-dessus l'ancienne : elle perd son squelette, le personnage reste figé sans aucune erreur. | Supprimer le fichier de l'animation avant l'import, contrôler son squelette, regarder une pose animée après chaque import. |
| 30/12 | Rougeurs et ombres trop fortes : les ombres de la photo étaient restées dans la couleur de la peau. | Comparer couleur et clarté zone par zone avec la planche, avant de toucher à la forme. |
| 30/12 | Matière jamais enregistrée dans Unreal : invisible dans l'éditeur, visible en lançant la carte avec `-game`. | Toujours finir par un lancement `-game` et chercher `LoadErrors` dans le journal. |
