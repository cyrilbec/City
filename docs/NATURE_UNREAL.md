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

## Forêt des géants (03)

Premier secteur de la zone 03, « La clairière des anciens » : 350 x 300 m, boîte `[-3750, 2060, -3400, 2360]`, dans un fond de vallée plat que traverse le sentier de la carte.
Clairière au pied de séquoias de 64 à 80 m (troncs de 5 à 8 m, contreforts, écorce cannelée, cicatrices de feu), tronc couché creux de 20 m posé sur le sentier et
traversable, souches, grumes, fougères-épées, oxalis, rhododendrons, myrtilliers rouges, érables, jeunes séquoias et cépées, humus d'aiguilles. **Rien n'est encore importé
dans Unreal.** `monde/zones/03_foret_des_geants/nature/unreal.json` porte `monde.actif: false` : le socle ne change pas.

```bash
S=monde/zones/03_foret_des_geants/nature/anciens.json
python tools/nature_zone.py $S --verifie
blender -b --factory-startup --python-exit-code 1 -P tools/nature/rendu.py -- $S --passe 11 --vues clairiere,sentier,entree_tronc,dans_le_tronc,rayons --echantillons 48 --duree 400
# vues : clairiere, sentier, entree_tronc, dans_le_tronc, rayons, contre_plongee, pied_geant, ecorce, fougeres, haute
blender -b --factory-startup --python-exit-code 1 -P tools/nature/export_fbx.py -- $S --duree 500     # relancer tant qu'il annonce « restent : ... »
blender -b --factory-startup --python-exit-code 1 -P tools/nature/export_ouvrages.py -- $S
python tools/nature/pour_unreal.py $S
```

Export vérifié le 28/12/2026 (sans import) : 29 modèles, 385 Mo de FBX dans `out/zones/03/ue/fbx` ; `pour_unreal.py` pose 119 282 copies (115 868 du secteur, le reste en fond).

Images : `out/zones/03/passe_N/` (passes 1 et 2 : modèles seuls ; 3 à 11 : la scène ; `defauts.txt` dans chaque dossier), planche finale `out/zones/03/passe_11/planche.jpg`.

Les modèles de forêt sont dans `tools/nature/foret.py` (séquoia, cépée, tronc creux, souche, grume, fougère, oxalis, trille, litière, mousse, rocher moussu),
réutilisables par toute zone boisée : les tailles viennent du catalogue `monde/commun/nature_modeles.json` (`nat_sequoia_*`, `nat_tronc_creux_a`, `nat_souche_*`, ...).

Clés facultatives ajoutées aux outils communs (absentes, la zone 09 se génère à l'identique, vérifié fichier par fichier) :

| Clé | Effet |
|---|---|
| couche `obstacle`, `assise` | les copies d'une couche écartent les suivantes ; largeur au sol distincte du rayon qui écarte des chemins |
| secteur `obstacles` | emprises allongées (tronc couché) ; `sauf` : couches admises dedans |
| secteur `controle_au_centre` | pentes raides : « flottant » mesuré au pied |
| arbre `z_de`, `enfonce` | un objet long se pose à la moyenne du sol en ces points |
| secteur `sol_rendu` | couleurs du sol, chemins et lointains (sinon celles des prairies) |
| secteur `rendu` | photos du sol, azimut du ciel, soleil d'appoint, brume en volume, exposition ; par vue `brume`, `rebonds` |
| secteur `fond.grilles` | fond boisé par grilles au lieu des haies de parcelles |
| secteur `apercu`, `budget_vues` | plan vu de dessus et points de mesure |
| modèle `traversable`, `ombre_m`, `realise` | admis sur un chemin ; ombre portée hors champ ; exporté d'un seul maillage (Nanite) au lieu de bois et rameaux |

### Limites (à traiter avant ou pendant l'import)

- Collisions, silhouettes lointaines (`SOLIDES`, `ARBRES`) et photos du sol (`matieres.sol_photos` dans `unreal.json`) : réglées dans `nature.py` le 28/12.
- Lumière : les rayons dans la brume sont un volume Blender ; dans Unreal le brouillard volumétrique est coupé par `lumiere()`. À rétablir pour cette zone, sinon pas de rayons.
  Le soleil de la carte d'essai suit celui des images (azimut 300).
- Intérieur du tronc creux sombre (exposition +3 au rendu) ; à juger avec Lumen et l'exposition automatique.
- Poids : les géants font 1 à 1,6 million de triangles chacun et sont semés par dizaines ; aucune mesure faite dans Unreal (Nanite indispensable).
- Pas d'eau (le fond de vallée n'a pas de ruisseau à cet endroit), pas d'animaux ni de sons posés (seulement déclarés dans le secteur).
- Fond boisé (`donnees/fond.json`) limité à la boîte `zone_boite` ; au-delà, le socle de la carte.
