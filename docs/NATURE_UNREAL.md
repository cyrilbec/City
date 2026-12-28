# Zones naturelles dans Unreal

Importeur commun à toutes les zones naturelles, en Python d'éditeur, sans C++. La zone est un paramètre (`VC_NATURE_ZONE`, `--zone`) : aucun code propre à une zone.
Fait pour la zone 09 « Prairies fleuries » : carte d'essai `/Game/Nature/L_Prairies`. Posée dans `L_Monde` le 28/12 (voir la dernière section).

## Chaîne

```bash
# 0. données et modèles (inchangés) : python tools/nature_zone.py <secteur.json> ; tools/nature/export_fbx.py (Blender) ; tools/nature/pour_rendu.py (sol et vues)
# 1. ouvrages (piste, fils, mare) et points du grand arbre
blender -b --factory-startup --python-exit-code 1 -P tools/nature/export_ouvrages.py -- monde/zones/09_prairies_fleuries/nature/monarques.json
# 2. copies, textures de sol et vues en coordonnées d'Unreal (quelques secondes)
python tools/nature/pour_unreal.py monde/zones/09_prairies_fleuries/nature/monarques.json
# 3. Unreal (sous out/verrous/verrou_ue) : VC_NATURE=materiaux,maillages,niveau (défaut : tout)
UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/nature.py -AllowCommandletRendering
# 4. images et mesures (lance perf.py, qui prend et rend les verrous)
python unreal/scripts/nature_vues.py passe_6                 # 1600x900, out/zones/09/unreal/passe_6/
python unreal/scripts/nature_vues.py mesure_3 --mesure       # 3440x1440, images/s et GPU
```

Incrémental : un FBX n'est réimporté que s'il a changé (`ue/importes.json`), une image de même (`ue/textures.json`) ; les maîtres ne sont refaits qu'avec `VC_FORCER_MAT`
(`1` ou leurs noms) ; `VC_NATURE_REGLER=1` rejoue les réglages des maillages sans réimporter. Premier import : environ 8 min (85 FBX) ; niveau : 30 s.

## Ce que fait l'importeur

| Élément | Réalisation |
|---|---|
| Matières | `M_NatPlante` (deux faces, lumière traversante, couleur variée par copie, normale relevée, vent par déplacement de sommets coupé à 60 m), `M_NatBois`, `M_NatTerre`, `M_NatPiste`, `M_NatFil` ; une instance par emplacement `UE_*` (table `INSTANCES`) |
| Sol | `M_NatSol` = copie de `/Game/Monde/Materiaux/M_SocleSol` + dans l'emprise : `sol.png` près, `sol_loin.png` (coulées) de 30 à 110 m, grain, gravillons et relief près des pieds. Instance `Z<nn>/MI_NatSol`, mise sur les blocs de terrain de l'emprise |
| Maillages | `/Game/Nature/Maillages/SM_<modèle>`, Nanite (surface gardée ; voxels pour les arbres `_loin`) ; collisions sur chênes, peupliers, piquets, cailloux, buttes |
| Copies | un acteur HISM par (bloc, modèle, rôle) ; copie proche coupée à `proche_m`, version `_loin` de là à `loin_m` (`0` : rien ; `null` : toujours) |
| Herbe et fleurs | ombre portée jusqu'à 25 m (12 m pour les tapis de moins de 25 cm, aucune pour les brins couchés et le gravier) ; hors du lancer de rayons et de Lumen |
| Ombres | `shadow_cache_invalidation_behavior = STATIC` partout : le vent ne fait plus recalculer les ombres à chaque image (elles restent immobiles) |
| Rameaux du grand chêne | hors de la scène du lancer de rayons |
| Fleurs lointaines | versions `_loin` grossies (x1,7) et doublées, sinon les coulées jaunes disparaissent dans l'herbe |
| Accotements | touffes ajoutées **pour le jeu seulement** sur les plaques de terre le long des routes (`pour_unreal.py`, lot `accotement`) |
| Monarques | grappes, plaques et volants immobiles, aux points calculés par `export_ouvrages.py` (mêmes tirages que `rendu.py`) |
| Ciel | `ciel.py` (soleil à 46°, sud-ouest), nuages, brume et exposition de la fiche |

Retouches propres à une zone, sans code : `monde/zones/<nn>_*/nature/unreal.json` (lumière, matières, modèles, accotement).

## Images par seconde (RTX, 3440x1440, préréglage 1 : DLSS qualité), 28/12

| Vue | avant réglage des ombres | après | GPU après (ms) |
|---|---|---|---|
| arrivée | 38 | 50 | 19,8 |
| sous le chêne | 36 | 48 | 20,6 |
| fleurs | 48 | 55 | 17,8 |
| loin | 40 | 50 | 19,7 |
| tronc | 34 | 46 | 21,1 |
| sentier | 38 | 49 | 20,0 |
| coréopsis | 42 | 51 | 19,2 |
| haute (vue aérienne) | 37 | 48 | 20,6 |
| piste | 44 | 54 | 18,0 |
| mare | 43 | 53 | 18,3 |

Coût mesuré avant réglage : ombres portées 6 à 7 ms (le premier poste). Carte d'essai seule, sans promeneuse visible, sans foule ni voitures : dans `L_Monde` ce sera moins.

## Limites connues (image de référence : `out/zones/<nn>/passe_12/`)

- Arbres plus clairs et moins contrastés ; nuages plus mous ; coulées jaunes de mi-distance plus pâles.
- Montagnes blanches et dures : ce sont le terrain et la matière de la grande carte, non retouchés.
- Un trait sombre suit un joint entre deux blocs de terrain (vu d'en haut) ; il vient des maillages de la grande carte.
- Grappes de monarques : aplats orange vus de loin ; ni vol ni battement d'ailes. Pas de chiens de prairie, de bisons ni d'oiseaux, pas de sons.
- De près : brins très fins, feuilles mortes en petits carrés (géométrie des modèles, la même que dans Blender).

## Pose dans `L_Monde` (faite le 28/12 pour la zone 09, 3 min)

```bash
python tools/nature/poser.py 09 --a-blanc     # ce qui sera fait
python tools/nature/poser.py 09               # sauvegarde, socle (6 blocs), puis plantes et ouvrages
MSYS_NO_PATHCONV=1 python unreal/scripts/nature_vues.py monde_1 --mesure --carte /Game/Monde/L_Monde     # images et mesures (Git Bash : garder la variable)
```

- La fiche `nature/unreal.json` porte `monde` : `actif`, et `remplace`, les modèles du socle que la zone remplace dans sa boîte. `socle.py` la lit (`zones_naturelles`) :
  il ne pose pas ces modèles et met `MI_NatSol` sur les blocs touchés. L'empreinte de ces blocs contient la fiche : une mise à jour du socle garde donc la zone.
- L'étape `monde` de `nature.py` retire les acteurs `nature_<nn>_*` puis les repose (tous les lots sauf `fond_essai`). Les versions lointaines des arbres restent toujours chargées.
- `M_NatSol` est une copie de `M_SocleSol` : après un changement de celle-ci, `VC_NATURE=materiaux VC_FORCER_MAT=M_NatSol`.
- Si le relief change sous le secteur, refaire `nature_zone.py` puis toute la chaîne (les copies ont leur hauteur en dur).

Mesures dans `L_Monde` (3440x1440, préréglage 1) : arrivée 46, sous le chêne 44, fleurs 50, mare 49, piste 51, vue haute 48, sentier 47 images/s ; mémoire vidéo 8,7 Go au plus.
Le trait sombre entre deux blocs se voit aussi dans `L_Monde`, de haut seulement.
