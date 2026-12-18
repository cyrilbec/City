# Chantiers en cours (tenu par l'agent principal)

Seul l'agent principal modifie ce fichier ; les agents rendent compte dans leur rapport.
États : `à faire`, `en cours`, `à vérifier` (rapport reçu, captures à regarder), `fait` (vérifié, commité), `bloqué`.

## Règles de partage entre agents
- Une seule session Unreal à la fois : verrous `verrou_ue` (toute session) et `verrou` (session qui affiche), dans `C:/Users/Cyril/AppData/Local/Temp/claude/s/126119070582/scratchpad/`.
- `generate.py --unreal` : seulement avec `verrou_ue` gardé pendant toute la commande, et après `--a-blanc`.
- Chaque agent a ses fichiers (colonne « Fichiers ») ; pour les fichiers partagés (`importer.py`, `docs/UNREAL.md`, `tools/etat_unreal.py`, `ciel.py`, `materiaux_ue.py`), faire des modifications courtes et relire le fichier juste avant.
- Commit : `git commit -m "..." -- <ses fichiers>`.
- **Les agents terminent un par un** (consigne du 18/12, 21 h 50) : ordre déplacement (1) → collisions (5) → passants (V5) → lumière (V2) ; les autres sont en pause, sans aucun script en attente de verrou, et sont relancés par message à leur tour. **Plus aucun nouveau chantier en parallèle** (consigne du 18/12) : les chantiers `à faire` partent un par un, chacun quand le précédent est terminé et que tous les agents lancés avant cette consigne ont fini.

## Demandés le 18/12

| # | Chantier | État | Fichiers principaux | Dépend de |
|---|---|---|---|---|
| 0 | Dépôt git, `.gitignore` des fichiers générés | fait (`1e09e19`) | `.gitignore` | |
| 1 | **Déplacement façon Red Dead Redemption 2** (priorité) : inertie, pas/trot/course/sprint, virages en arc, départs et arrêts, pieds sur les marches et les pentes, caméra à l'épaule, balancement de la marche | en cours | `BP_Promeneur`, étape `balade`/`graphisme`, nouveau `deplacement.py` | |
| 2 | Mule : texture de poil, pattes qui marchent | fait (`f13dcdb`, captures `mule_*.png` regardées) | `foule.py`, `blender/vehicles.py`, matériau de la mule | |
| 3 | Soleil à travers les vitraux, **et fenêtres des galeries (1er étage) à ajouter à l'intérieur** (photo de l'utilisateur : l'extérieur les a, `cathedral.py` 7,9–10,4 m ; la coque non) ; **vitraux figuratifs tirés des photos de l'utilisateur** (`references/cathedrale_st_louis/vitraux/`) | partiel (`314870e`) : 16 baies de galerie posées (verre pâle à losanges, d'après la photo du 1er étage) et vitraux des bas-côtés tirés des photos (beaux en jeu, `t4_d1_aisle.png`) ; **reste** : taches colorées du soleil (projecteurs blancs sans motif : MegaLights soupçonné, `VC_VIT_MEGA` à tester, plan B `RectLight` + `source_texture`), nef bien plus sombre et orangée que la photo de l'utilisateur (variante `expo=` prête, jamais lancée), baies de galerie jamais capturées avec le verre final, vue depuis la tribune et comparaison côte à côte à faire, nuit et extérieur non revérifiés ; dernière vérification prête dans `scratchpad/vit/chaine2.sh` (variables dans le rapport du 18/12) | `interieur.py`, `jeu_interieur.py`, `vitraux.py`, coque `build_coque.py` + `plan_modelisation.json` | |
| 4 | Eau de la fontaine du square Jackson | fait (`d7458a4`, captures `p3_v4`, `eau_v4`, `p10_v4` regardées) ; reste : eau un peu laiteuse, stries brunes sur le bronze sous les nappes, pas de Single Layer Water (nœud de sortie refusé depuis Python) ni de Niagara (gouttes en instances), caustiques trop fortes vues de dessus ; ses lignes d'`importer.py` ne sont pas commitées | nouveau `fontaine.py` | |
| 5 | Collisions avec les objets et les humains | en pause (code écrit, non commité : `collisions.py`, `jeu_collisions.py`, lignes dans `importer.py` et `tools/etat_unreal.py`) ; mesure avant faite (le promeneur traverse guéridon, taxi garé et figurant assis ; passants debout déjà bloquants ; 12 images/s rue Bourbon) ; reste : appliquer l'étape `collisions`, test `VC_ETIQ=apres` (via `lance_ue.sh` + son `chaine2.sh`), doc, `marquer collisions`, commit | nouveau `collisions.py`, `AVEC_COLLISION` d'`importer.py` | |
| 6 | Héros MetaHuman original à la place du mannequin (connexion Epic et téléchargements acceptés par l'utilisateur ; c'est lui qui se connecte) | à faire | `BP_Promeneur`, `/Game/MetaHumans` | 1 |
| 2b | Mule : silhouette, oreilles, harnais, sabots, saut de phase | fait (`bc7c3ac`, captures `mule4_*.png` regardées) ; reste : tête encore tubulaire (museau en trompe), harnais et bride en tiges droites, saut de phase au bouclage non testé en jeu, mules figées de la ville non relevées de 5 cm | `blender/vehicles.py`, `mule.py` | |
| 7 | Mesure de la fluidité, optimisation si nécessaire | à faire | réglages, `graphisme.py` | tout le reste |

## Améliorations visuelles (demandées le 18/12, « tout »)

| # | Chantier | État | Fichiers principaux | Dépend de |
|---|---|---|---|---|
| V1 | Fenêtres et vitrines avec un faux intérieur (pièce en perspective, rideaux, lumière la nuit) ; façades moins vertes, gravillon moins jaune | fait (`1fd69cc`, captures `vitres/avant_apres_*.png` regardées) ; reste : `CHAUD_FACADE` à pousser vers (0,94 ; 1 ; 1,3), lucarnes et vitrages de la cathédrale sans parallaxe, quelques fenêtres de nuit surexposées | `materiaux_ue.py`, `graphe_mat.py` | |
| V2 | Exposition selon le lieu (place, rue, nef) ; lampes de nuit dans tout le quartier ; ciel étoilé ; optique de `optique.py` (profondeur de champ légère, halos, grain fin) | en cours | `ciel.py`, `graphisme.py` (réglages), nouveau `optique_ue.py` | |
| V3 | Vent dans la végétation (réutiliser `MPC_Vent` et `HLSL_VENT` de `tissus.py`) ; reprendre aussi les restes de V6 ; relief réel (déplacement Nanite : pavés, briques, enduit) ; sol humide, flaques, caniveaux | à faire | `materiaux_ue.py`, `graphe_mat.py` | V1 |
| V4 | Intérieur de la cathédrale : bois, marbre, enduit cuits en textures ; cierges qui scintillent | à faire | `interieur.py` | 3 |
| V5 | Passants : peau et tissus ; musiciens, peintres, sacs de courses ; **contourner la fontaine** (retour de l'utilisateur : ils la traversent), la statue, les bancs, les massifs | en cours | `foule.py` | 2 |
| V6 | Tissus en mouvement (drapeaux, linge, stores) | fait (`e09b8f9`) ; reste : fanions trop gonflés (allure de coussin, à aplatir), store presque immobile, enseignes et lanternes à balancer, abri du vent derrière les bâtiments, contrôle après relance de `materiaux` | `tissus.py`, `jeu_tissus.py` | |
| V7 | Reconstruire les HLOD (anciens mannequins et pigeons figés visibles de loin) | à faire | `--hlod` | tout ce qui touche au niveau |
| V8 | Textures scannées Megascans | bloqué : téléchargement à faire accepter fichier par fichier | | |
| 2c | Mule d'après un vrai modèle : base possible `riggedHorse.blend` (OpenGameArt, CC0, Lyndon Daniels, 20,2 Mo, squelette sans animation, crinière/yeux/queue non pondérés ; cheval de trait à transformer en mule : oreilles, tête, pattes sèches, queue à touffe, robe) ; marche par squelette dans Unreal ; référence de forme `references/mule/mule.png` (âne, banque d'images en filigrane : forme et couleurs seulement, jamais en texture) ; repli sur la mule calculée sans `assets/` | à faire : téléchargé le 18/12 (`assets/models/cheval_ogarigged/`, taille vérifiée, aucun script dans le fichier, textures 2k couleur/AO/normale incluses, 3 696 faces, squelette de 19 os, échelle ~13 unités de long à ramener en mètres, matériaux Blender Internal à refaire) | `assets/`, `blender/vehicles.py`, `mule.py`, `foule.py` | |
| C1 | **Comparaison photo / rendu** : pour chaque lieu de `references/french_quarter/inventaire.md` (place Jackson 13/23/8, rue Bourbon 19/21, angle Royal–Saint-Pierre 10/24, allée des Pirates 25, aérien 22, nuit 1/17/16), caler une vue Unreal identique (position, focale, hauteur d'œil, soleil, météo), planche côte à côte, mesures `ecarts.py`, liste chiffrée de ce qui trahit la synthèse ; puis corriger lieu par lieu (un agent à la fois) | à faire (après les agents en cours ; une vue par agent, en commençant par la place Jackson) | nouveau `unreal/scripts/comparaison.py`, `cameras.json` (vues ajoutées) | V2 (exposition) |
| V9 | Voitures garées : deux voitures imbriquées (jaune et bleue, premier plan de `ue_b_enfilade_v4.png`, rue Bourbon), modèles très anguleux de près | à faire | `blender/vehicles.py`, placement dans `blender/street.py` | 2b (même fichier) |

## Journal
- 18/12 : dépôt créé ; étude MetaHuman : l'assemblage final exige une connexion Epic et le téléchargement du rig et des textures (accord donné).
- 18/12 : mule faite (poil procédural `M_Mule`, pattes animées par la distance parcourue) ; silhouette encore sommaire -> 2b.
- 18/12 : fenêtres faites (atlas de pièces cuit, reflets de Fresnel, nuit réussie, jour plus sombre et crédible) ; teintes à mi-chemin. Le commit `1fd69cc` a passé `materiaux_ue.py` en fins de ligne LF et emporté des lignes de la mule, de `docs/UNREAL.md` et de `tools/etat_unreal.py`.
- 18/12 vers 18 h 15 : redémarrage du PC, huit agents interrompus ; verrous périmés retirés, agents relancés là où ils en étaient. Le retour sur les captures v1 de la fontaine avait été envoyé par erreur à l'agent des collisions : redirigé.
- 18/12 : fontaine faite (eau translucide à rides concentriques, nappes fines, jet, gouttes). Les passants voisins apparaissent en gris uni dans ses captures (matériau des passants en cours ?) : à vérifier au rapport de l'agent des passants.
- 18/12 : silhouette de la mule faite (corps, pattes articulées, sabots posés, oreilles animées) ; tête et harnais encore sommaires.
- 18/12 : tissus au vent faits (drapeaux, fanions, stores, parasols, nappes, portants ; vent unique à rafales). Drapeaux crédibles ; fanions gonflés comme des coussins ; passants encore gris sur la place dans `tissu_parasol_*`.
- 18/12 vers 21 h 10 : agent des vitraux arrêté sur ses propres verrous restés en place (suppression refusée par le mode auto) ; les verrous `verrou_ue` (21:07) et `verrou` (21:10) bloquent les autres agents jusqu'à décision de l'utilisateur.
