# Outils de la grande carte

Une commande pour le socle :

```bash
python tools/socle.py --a-blanc        # ce qui changerait
python tools/socle.py                  # catalogue, export par blocs, contrôles, formes provisoires
python tools/socle.py --maillages      # + FBX de terrain et d'eau des blocs changés
python tools/socle.py --unreal         # + Unreal : /Game/Monde/L_Monde (prend les deux verrous)
python tools/socle.py --unreal --blocs U20,V21    # essai sur quelques blocs
```

Ajouter un hameau : une fiche au format des villages de `monde/zones/*/lieux.json` dans `monde/commun/fiches/`, puis `python tools/socle.py --unreal`. Seuls les blocs touchés sont refaits.

Les données sont dans `monde/` (zones et `commun/`), lues par `tools/commun/donnees.py`. Les modèles sont des fiches de `monde/catalogue/` (section `carte`), lues par `tools/commun/catalogue.py` et écrites par `tools/catalogue_modeles.py` ; les comptes (emplois, priorité, sources, zones) sont dans `monde/catalogue/comptes_carte.json`.

## Tous les éléments

État : **existe** (essayé hors Unreal), **posé** (dans Unreal), **à écrire**, **attend Unreal** (code de jeu), **attend des modèles**.

| Élément | Donnée source | Fabrique | Contrôle | État |
|---|---|---|---|---|
| Relief (2 m jouable, 10 m décor) | `out/carte/monde.npz` | `socle_export.py`, `socle_maillages.py` | raccords entre blocs (`socle_controle.py`) | posé ; matière par couleurs, sans texture |
| Poids du sol (9 couches) | milieux, pente, neige, chemins, parcelles | `socle_export.py` (UV0-3) | captures | posé ; textures à écrire (profils de zone) |
| Côtes et îles | `monde/commun/iles_large.json` | `carte_iles.py` (carte), socle | aperçus de la carte | existe ; blocs des îles exportés |
| Eau (mer, fleuve, lacs, rivières, bayous) | `monde.npz` | `socle_export.py` | captures | posé (surface unie) ; matériau d'eau et courant à écrire |
| Rochers et falaises | pente, rivage, `recettes.json` | `socle_vie.py` | flottants et enfouis | existe (formes provisoires) ; parois verticales à écrire |
| Végétation : grands arbres | `monde.npz` (`veg`) | `carte_monde.py`, socle | flottants, budgets | posé en formes provisoires ; vrais arbres à écrire |
| Végétation : sous-étage, fleurs, roseaux | `recettes.json` (par milieu) | `socle_vie.py` | budgets | posé en formes provisoires |
| Herbe rase | poids du sol | herbe d'Unreal ou PCG | images par seconde | à écrire (attend Unreal) |
| Végétation par saison | `ambiance.json` des zones | matériaux | captures | à écrire |
| Routes, chemins, sentiers | `monde.json` | `carte_sentiers.py`, socle (terrain aplani et peint) | chemins traversant un bâtiment | posé (peints) ; ornières et bords à écrire |
| Voie ferrée, viaducs, tunnels, gares | `monde.json` (`rail`, `trains`), `voie.json` | `socle_voie.py`, `voie_maillages.py` | `voie_controle.py` | vu dans Unreal sur 30 blocs d'essai ; pas encore dans `L_Monde` |
| Ponts, passerelles, bacs, pontons, quais | `monde.json` | `socle_export.py` (tronçons) | captures | posé en tabliers provisoires ; vrais ponts attendent des modèles |
| Bâtiments des villages et fermes | `lieux.json` des zones | `carte_villages.py`, socle (replats) | chemins bouchés, flottants | posé en formes provisoires ; attend des modèles |
| Intérieurs | à définir par type de bâtiment | à écrire (assembleur d'intérieurs) | à écrire | à écrire ; attend des modèles creux |
| Points d'intérêt | `lieux.json` des zones | `socle_export.py` (objets et petites constructions lus dans le texte) | flottants | posé ; les lieux naturels et les hauts lieux restent à composer à la main |
| Objets | catalogue | socle ; modèles par `tools/modele.py` | `modele.py` (contrôles), catalogue | formes provisoires ; la chaîne à fiches remplace au fur et à mesure |
| Véhicules et barques | points d'intérêt, villages | socle | cassables listés | posés en formes provisoires ; roulage et casse attendent Unreal |
| Animaux | `ambiance.json` des zones, `faune_campagne.json`, `faune.json` | `socle_vie.py` (places, groupes, horaires) | comptes | données prêtes ; modèles et comportements attendent Unreal |
| Habitants et passants | `lieux.json` des zones, réseau | `socle_vie.py` (foyers, métiers, lieux de travail) | enfants invulnérables | données prêtes ; apparition et routines attendent Unreal |
| Sons | `recettes.json` (fonds par milieu, sources) | `socle_vie.py` | à écrire | données prêtes ; fichiers sons à produire (`synthese_sons.py`), greffon à écrire |
| Météo | `recettes.json` (par saison) | manifeste | à écrire | données prêtes ; transitions attendent Unreal |
| Lumières (fenêtres, lanternes, feux, phares) | poses | `socle_vie.py` | captures de nuit | données prêtes ; pose dans Unreal à écrire |
| Casse et réparation | `destruction.json`, catalogue | à écrire (greffon) | `socle_controle.py` (règles) | données prêtes ; voir `docs/DESTRUCTION.md` |
| Collisions et limites | formes, eau profonde, bord du monde | socle | `controles_ue.json` | posé ; à parcourir en jeu |
| Modèles 3D | `monde/catalogue/`, `data/modeles/fiches/` | `tools/modele.py` (chaîne à fiches), 3D Builds | `modele.py` | existe (autre agent) ; repris par le catalogue dès qu'un modèle réussit |

## Fichiers produits (`out/carte/socle/`, ignorés par git)

`manifeste.json` (repère, limites, empreintes et comptes par bloc), `blocs/<ID>/` (`terrain.npz`, `eau.npz`, `poses.json`, `vegetation.json`, `vie.json`, `sons.json`, `lumieres.json`, `limites.json`, `lignes.json`), `fbx/`, `formes/`, `controles.json`, `dernier_changement.json`, `maillages.json`, `ue_etat.json`.

Repère d'Unreal : celui du Vieux Carré (rien à déplacer dans les `Data/*.json` de la ville) ; la grande carte est tournée et translatée autour d'elle (`manifeste.json` « repere »).

## Vieux Carré dans la grande carte

`L_Monde` contient en instance de niveau une **copie** `L_VieuxCarre_Monde`, sans les lointains de la ville (sol et fleuve à 14 km, faubourgs, arbres) qui recouvraient la grande carte. L'original n'est ni modifié ni réimporté ; la copie (environ 1 Go d'acteurs) est refaite quand la ville change.

## État dans Unreal (27/12/2026)

`L_Monde` est **construit** : 1120 blocs sur 1120, 1710 maillages sur 1710 (868 tuiles de sol, 842 d'eau), 1768 acteurs de vues lointaines (cases de 512 m, portée 2500 m). `Content/Monde` 2,6 Go, plus 1 Go d'acteurs. Essai :

```
"C:/Users/Cyril/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe" E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Monde/L_Monde -game -VCSansMenu -windowed -ResX=2560 -ResY=1080
python tools/socle_vues.py <nom>          # captures, images/s et mémoire vidéo par vue (19 vues, dont 4 gros plans)
```

Mesures du 27/12 (3440x1440, préréglage Qualité, `out/vieux_carre/unreal/perf/monde_final2/`) : campagne **61 à 83 images/s**, carte graphique 11 à 16 ms, mémoire vidéo 7,2 à 13 Go ; dans la ville posée sur la carte, Bourbon 40 (35 à une autre série), Jackson 40, berge 52 images/s et jusqu'à **15,5 Go sur 16**. La ville seule, mêmes points (`ville_seule_27_12`) : 42, 41, 47 images/s et autant de mémoire : ce n'est pas la grande carte qui remplit la mémoire.

- Durée d'import d'une tuile de sol à 2 m : environ 12 s sur machine peu chargée. Pour tout refaire, 4 projets jetables important en parallèle (`-nullrhi`) puis déplacement des `.uasset` : 1517 maillages en 27 min au lieu d'environ 3 h.
- Collision : maillage de repli par défaut de Nanite (écart au relief sur 225 points : médiane 0,2 cm, au plus 6 cm).
- Pièges du commandlet (réglés dans `unreal/scripts/socle.py`) : `spawn_actor_from_object` ne fait rien ; `destroy_actor` puis enregistrer ne supprime rien (on supprime les fichiers d'acteurs, niveau déchargé) ; un composant d'instances est recréé à chaque réglage de collision ; une instance de niveau « toujours chargée » charge toute la ville partout ; un tableau Unreal de structures rend des copies (il faut réécrire l'élément, sinon la matière grise du moteur reste) ; un acteur modifié sans `modify()` n'est pas enregistré.

### Passes sur les éléments 3D (règle des 4 itérations : aucun n'est fini)

| Élément | Passes vues en image (27/12) | Défauts restants |
|---|---|---|
| Matière du sol | 7 (`monde_p2`, `monde_passe1` à `5`, `monde_final2`) : matière appliquée partout, hachage sans motifs au loin, touffes, champs en rangs, bancs de roche, cailloux ronds | pas de textures ni d'herbe en volume ; fond mou de près |
| Matière de l'eau | 4 (`monde_p2`, `monde_passe2`, `3`, `6`) : couleur et vagues par genre d'eau, limon du fleuve, risées du vent | bord franc avec la rive, ni écume ni courant ni fond visible |
| Relief | 2 | grandes faces lisses, stries verticales sur les falaises du lac |
| Formes provisoires (maisons, arbres, ponts) | 1 | volumes unis, pins au bayou au lieu de cyprès, longue barre verte aux plages |

### Restent à faire

- **Berge du fleuve** : la copie de la ville retire les grandes plaques `U_sol` de plus de 5 km, dont la levée (y 335 à 384 m, jusqu'à 4,4 m) : sur la carte, la berge tombe sur le sable du socle devant un mur. Refaire la levée dans le terrain du socle, ou couper ces plaques à l'emprise.
- Vues lointaines de la ville posée (calque HLOD d'origine refusé dans la copie) : de haut, la ville est incomplète.
- Mémoire vidéo de la ville (déjà vrai sans la carte) : à réduire avant d'ajouter des habitants et des objets.
- Remplacer les formes provisoires ; textures et végétation au sol ; reconstruction partielle avec une fiche de hameau (essayée à blanc : 4 blocs sur 1120 changent).

## Plantes et bâtiments : des maillages des quartiers à la place des formes provisoires (28/12)

`monde/commun/maillages_unreal.json`, lu par `unreal/scripts/socle.py` : pour chaque modèle du catalogue, les maillages déjà importés par les quartiers qui le remplacent.
Ni nouveau maillage, ni téléchargement ; un modèle absent de la table garde sa forme provisoire, avec une photo de planches, de briques ou de tôle (`PROV_PHOTOS`).
- **`plantes`** (32 modèles : arbres, fleurs, roseaux, rochers) : variante, échelle, cap et teinte tirés d'après la position (même carte, mêmes arbres). On heurte le tronc (cylindre invisible), pas le feuillage.
- **`batiments`** (36 modèles) : shotguns, cottages et maisons du Garden District, cases, magasin, sucrerie et maison de planteur du fleuve, cabanes en rondins et chapelle des monts.
  La façade est tournée vers la rue la plus proche (`rue_proche`) ; au nord de `nord_y`, les cabanes sont en rondins. Un cube invisible arrête le marcheur : ces maisons ne s'ouvrent pas.
- La table entre dans la version de pose : la changer repose tous les blocs (environ 3 min 30), puis il faut **reconstruire les vues lointaines** (sinon les anciennes formes restent à l'horizon,
  et même de près) : `WorldPartitionHLODsBuilder` sur `/Game/Monde/L_Monde`, comme pour la ville (`docs/UNREAL.md`, « HLOD »).

Restent provisoires : voie ferrée, wagons, ponts et quais, véhicules, phare, grues, petits objets. 
- **`facades`** : neuf paires de teintes (mur, volets) tirées d'après la position ; elles remplacent sur le maillage les matières `clin_*` et `volet_*` du Garden District. Les formes, elles, restent peu nombreuses.

## Voie ferrée : rails, viaducs, tunnels, gares (28/12)

- `tools/socle_voie.py` lit la carte (`rail`, `trains`) et décide des tunnels, viaducs, portails, gares et piles, puis **retouche le terrain** : remblais, tranchées,
  replats, cases ôtées aux bouches. `socle_export.py` l'appelle : chaque bloc traversé reçoit `voie.npz` ; maisons, plantes et objets s'écartent de la voie et suivent
  ses remblais (`sol_pose`).
- `tools/voie_maillages.py` (Blender ; `voie_geom.py`, `voie_gares.py`) en fait `SM_voie_<bloc>`, `SM_gare_<nom>`, leurs collisions invisibles et la crémaillère (un module
  répété). Dessin réglable dans `monde/commun/voie.json`. Lancé par `tools/socle.py --maillages`.
- Matières dans Unreal : `unreal/scripts/voie_mat.py` (couleur des sommets, grain d'une photo d'`assets/` s'il y en a). Glace des lacs gelés : `unreal/scripts/glace.py`.
- Contrôle (environ une minute) : `python -X utf8 tools/voie_controle.py --carte <carte> --voie <dossier>` : pente, rayon, gabarit, piles ancrées, budgets.
- Pas d'aiguillages ; les voies de garage (`gare` de la carte) gardent leurs rubans provisoires.

## Essayer un morceau du socle sans toucher à la grande carte

```bash
python -X utf8 tools/socle_export.py --carte <carte> --sortie out/relief/socle32        # tous les blocs, 5 à 7 min
python -X utf8 tools/socle_essai.py --socle out/relief/socle32 --carte <carte> --blocs K6:P10 --mailles --unreal --vues v1
```

Les blocs vont dans `/Game/MondeEssai/L_Essai` (30 blocs : 5 min), avec leur soleil, sans la ville, les zones ni l'herbe (greffons réservés à `L_Monde`).
`--vues` prend les points de vue de la voie (viaducs, tunnels, gares). `--neuf` efface l'essai précédent, et lui seul.

## Herbe, fleurs et feuilles mortes (greffon `VCHerbe`, 28/12)

Rien n'est posé dans le niveau : le greffon sème autour de la caméra, par cases de 50 m, jusqu'à 150 m (maillage détaillé jusqu'à 38 m, ombres jusqu'à 18 m). Même place, même herbe.
- **Réglages** : `monde/commun/herbe.json` (tapis : maillages, densité, taille, plaques, teinte ; liste des tapis de chaque milieu de la carte). Après un changement, ou après un nouvel export du socle :
  `python tools/herbe_monde.py` (20 s, 720 blocs, 74 Mo dans `Data/monde/herbe`, hors dépôt). Aucun import ni reconstruction.
- **Pas d'herbe** sur les routes et sentiers, sous l'eau, sous les maisons, sur la roche raide, ni dans les zones faites à part (elles ont la leur).
- **Champs** (`sur: culture`, milieux de plaine) : canne haute, jeune canne et chaume, une culture par parcelle de 110 x 190 m, en rangs de 1,8 m qui suivent ceux peints par `M_SocleSol`
  (même angle et même écart dans `VCHerbe.cpp`, `herbe.json` et `socle.py` : changer les trois ensemble).
- Console : `vc.Herbe 0` l'ôte, `vc.HerbeDensite 0.5` l'éclaircit. Au-delà de 150 m au-dessus du sol, elle n'est pas posée.
- Compiler : `Build.bat VieuxCarreEditor ... -Module=VCHerbe` ; la première fois, copier `UnrealEditor.modules` d'un autre greffon en changeant le nom.
  **Piège** : un greffon dont les sources existent sans être compilé empêche tout lancement d'Unreal ; le compiler avant de lancer un calcul en arrière-plan.

## Arbres de fond des monts, neige et ombres du relief (28/12)

- **Arbres de fond** (`mt_loin_*`, 71 000 dans la grande carte) : dessinés pour être vus de loin depuis la carte à part, on passe à côté d'eux dans `L_Monde`. `python tools/monts_monde.py`
  (quelques secondes) les replante sur le socle, sans ceux des parois, des routes et des maisons (`out/secteurs/montagne/inst_monde`, hors dépôt) ; à moins de 250 m, `VCMontagne` montre les arbres détaillés aux mêmes places.
  Piège : `InstanceMinDrawDistance` n'agit que si une distance de fin est donnée aussi. On traverse ces arbres-là (pas de collision).
- **Neige et roche** (`M_SocleSol`) : la neige tient sur les replats et dans les couloirs, la roche d'altitude est plus sombre, les parois ont des ressauts de 11 et 34 m dans la normale.
- **Taches d'ombre anguleuses sur les pentes** : pages d'ombre du soleil calculées avant l'arrivée du terrain détaillé, puis gardées. `VCOmbresMonde` (greffon `VCHerbe`) les refait quand la caméra a bougé de 15 m,
  puis cinq fois après ; coût non mesurable. `vc.OmbresMonde 0` l'arrête.
- `tools/socle_vues.py --cvar "r.X 1"` : une espace, pas de signe égal ; avec `=`, le réglage est ignoré sans message.

Mesuré le 28/12 (3440x1440, images/s) : faubourg 66, prairies 64, monts 57, esplanade 61, delta 64, lac 66, neiges 69, plages 58, fleuve 52, abord du bayou 46, cascade 44.

## Essai de marche (`tools/marche_monde.py`, 28/12)

Le personnage est posé à un endroit, attend le chargement, puis marche vraiment droit devant lui (collisions, pentes, chutes) ; l'outil signale « sous le terrain », « en l'air », « n'avance pas » et range une image par point.
`python tools/marche_monde.py <nom>` : les départs du menu « Se déplacer » lus dans `VCMenuSousSysteme.cpp`, et un point par milieu sur un chemin (`--menu`, `--campagne`, `--seuls prairies,plage`, `--nuit`).
Une demi-minute par point ; résultat dans `out/vieux_carre/unreal/perf/<nom>/` (`marche.json`, `planche.jpg`). Le plan de `-VCPerf` accepte pour cela `"marche": 1` (`VCPerfSousSysteme`).
Il ne juge ni la voiture ni les bateaux, et un arrêt contre un mur est signalé aussi : regarder l'image.

## Rives et routes du terrain (28/12)

`tools/socle_export.py` : deux routes superposées à des hauteurs différentes sont ramenées l'une à l'autre (`_accorde()`, sur 14 m ; 3,3 km de tracé concernés, visible aux monts sous forme de marches en damier) ;
près de l'eau, la courbe qui affine le relief ne dépasse plus (ni bourrelet ni fossé le long des rives) et la berge descend en pente sur 9 m (`RIVE_M`) jusqu'au niveau de l'eau.

Refaire le terrain après un tel changement : `python tools/socle.py --maillages`, puis `python tools/socle_import.py` (4 projets jetables, `--a-blanc` d'abord, `--sauvegarde <dossier>`), puis `unreal/scripts/socle.py` étapes `niveau,controles`, puis les vues lointaines.
Compter 20 minutes pour les vues lointaines quand 628 terrains changent (Unreal recalcule leurs champs de distance), 7 sinon.

## Vues : options ajoutées à `tools/socle_vues.py` (28/12)

`--nuit` ; `--temps Pluie|Orage|Couvert|Brume|Brouillard` ; `--nature 03:clairiere,sentier` (vues d'une zone naturelle posée, noms dans `out/zones/<nn>/ue/pose/pose.json`) ; vues `champs` et `champs_haut`.
Le menu « Se déplacer » a quatre départs sur la grande carte : Prairies fleuries (la piste, les monarques), Forêt des géants (le sentier, la clairière des anciens).

## Nuit et météo dans la grande carte (28/12, greffon `VCMeteo`)

- Soleil et brume arrivent avec la ville, après le début de partie : `VCMeteo` les cherche chaque seconde jusqu'à les trouver (avant, aucun temps ne marchait dans `L_Monde`). Un temps choisi trop tôt est gardé puis appliqué.
- La nuit, une lune éclaire la campagne (`vc.lune`, 2,6 lux, avec une lueur sans ombre à 38 % ; 0 l'éteint). Elle s'efface entre 1100 et 600 m du centre de la ville, dont la nuit est réglée pour ses lampes. Vu en jeu en 3 passes (`nuit_1` à `nuit_3`) ; coût de 1 à 2 ms.

## Eaux, berges des lacs et lumière des ombres (28/12, défauts vus en jeu)

- **Eau** : `monde/commun/eaux.json` + `tools/socle_eaux.py` (lancé par `tools/socle.py`) écrivent `out/carte/socle/eau_couleur.png` et `eau_ondes.png` ; les matières `M_SocleEau*` les lisent à la position du monde : les genres d'eau se fondent, le delta est boueux. Les nappes n'ont plus de collision (le personnage marchait dessus) ; la mer lointaine la garde, à -1,5 m.
- **Berges des lacs** (`rive_lac` de `monde/commun/socle.json`, `_rive_lac()` de `socle_export.py`) : près des maisons et des sentiers, la paroi de la carte est retaillée en grève puis talus ; les passerelles de sentier la suivent. Appliqué avant les replats.
- **Replats** (`replat_adouci`) : le talus s'élargit avec la hauteur à rattraper, sans remblayer le bord de l'eau. **Pas suffisant dans le village en pente au nord-est du lac aux corbeaux** (50 m de dénivelé sur 90 m : terrasses à parois raides).
- **Ouvrages** (ponts, passerelles, quais) : on les heurte par leurs triangles (avant : aucune collision, on passait à travers les tabliers). Pontons des bacs bordés de murs invisibles.
- **Lumière** : fuite de ciel de Lumen 0,15 sur le volume d'exposition de campagne, 0 sur la ville (`FUITE_CIEL`, `VC_FUITE_CIEL`).
- **Jupe des tuiles** (`socle_maillages.py`) : à plat, sinon un trait droit à chaque limite de bloc. Les FBX déjà importés le gardent ; `socle.py` ne les réimporte que si les données changent (ou en ôtant leur ligne de `maillages` dans `ue_etat.json`).
- **Poids du sol** : Nanite n'a que 4 jeux d'UV (`NANITE_MAX_UVS`) et la tuile en écrivait 5 : cultures et pavés étaient perdus (rangs de labour sur les berges). Depuis le 28/12 les huit poids tiennent dans UV0 à UV3 (`socle_maillages.py`, `M_SocleSol`). **Maillages et matière vont ensemble : à l'import complet, refaire `M_SocleSol` (`VC_FORCER_MAT=M_SocleSol`) avec toutes les tuiles, jamais l'un sans l'autre.** Pas encore vu en jeu.
- **Falaises** (`unreal/scripts/parois.py`) : la matière du sol, plaquée d'en haut, s'étirait en rideau sur les parois. Au-delà de 40 à 50° environ, la roche est maintenant projetée de côté (photo `rock_face_03`, trois échelles) avec bancs, joints et coulures ; rouge, gris ou craie d'après la teinte de la carte. Vu en jeu dans la zone 06 (`M_NatSol`) ; `M_SocleSol` la recevra à l'import complet. Les normales du sol sont dans le repère du monde : elles ne dépendent plus des UV.
- **Modèles à l'envers** : `tools/nature/export_fbx.py` refuse un maillage fermé dont les faces regardent vers le dedans (invisible dans Blender, creux dans Unreal : le grès de l'arche l'était).
- **Après ces imports ciblés, les vues lointaines (HLOD) n'ont pas été reconstruites.**
