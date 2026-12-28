# Le bayou (chantier M21)

Demande du 23/12/2026 : un bayou accessible depuis la ville, « d'une qualité exceptionnelle visuellement et au niveau de la nature ».

## Décidé avec l'utilisateur (23/12)
- **Lieu** : les berges du bayou Saint-Jean, puis un marais sauvage de plus en plus dense.
- **Trajet** : à pied par Esplanade Avenue, puis en barque sur l'eau.
- **Ambiances** : toutes, selon l'heure.
- **Première version** : un carré de 60 m à la qualité maximale, à valider avant d'agrandir.

## Proposé (à valider)
**Parcours**, dans le même niveau (World Partition), sans écran de chargement :
1. Coin de N Rampart St et d'Esplanade Ave, extrémité du Carré. Esplanade continue sur environ 500 m (3 km en vrai) : terre-plein, chênes, maisons créoles.
2. Bayou Saint-Jean : pelouses, chênes à mousse espagnole, petit pont, jetée, barques.
3. Le chenal se resserre : les pelouses cèdent aux roseaux, puis aux cyprès. En barque.
4. Marais : cyprès chauves et tupélos dans l'eau, genoux de racines, palmettos, passerelle abandonnée.

Licence à noter : en vrai, le bayou Saint-Jean est urbain et le marais sauvage est hors de la ville ; les relier est un choix de jeu.

**Carré d'essai de 60 m** : au passage du 2 au 4 (berge, jetée, eau, premiers cyprès), pour éprouver toutes les difficultés d'un coup. Dans un niveau à part, donc sans risque pour la ville.

**Heures** : aujourd'hui le jeu n'a que deux états (jour, heure bleue ; `MPC_Ville.Nuit`) et un soleil fixe. Il faut une vraie horloge : aube, matin, midi, fin d'après-midi, crépuscule, nuit de lune. Elle est d'abord faite dans le carré d'essai ; l'étendre à la ville est un travail à part (vitraux et ombres réglés pour le soleil fixe).

| Heure | Lumière | Vie et sons |
|---|---|---|
| Aube | brume basse sur l'eau, rayons entre les troncs | hérons, aigrettes, chants d'oiseaux |
| Midi | soleil haut, taches de lumière, eau brune et claire | tortues sur les troncs, libellules, cigales |
| Fin de journée | lumière dorée, longs reflets | poissons qui sautent, vols d'aigrettes |
| Nuit | lune, halos de brume, lanterne de la barque | lucioles, grenouilles, chouette, yeux d'alligator |

**Technique**
- Cyprès chauves, tupélos, chênes, palmettos, mousse espagnole : modelés ici (Blender), car aucune source gratuite trouvée. Écorce : `metasequoia_bark` (même famille botanique). Feuillage Nanite, vent existant (`vent_vegetal.py`) à réutiliser.
- Eau : essayer le greffon Water (expérimental) contre un matériau maison ; le modèle Single Layer Water ne compilait pas dans M_Surface (UNREAL.md). Eau sombre chargée de tanins, lentilles d'eau qui s'écartent devant la barque, sillage.
- Répartition par PCG ou par `Instances` avec graine fixe.
- Budget : le temps par image de la ville, au plus. Mémoire vidéo : la ville est déjà à 15,9 Go sur 16 ; le bayou doit donc être assez loin pour que la ville se décharge.

## Téléchargé (accord du 23/12) : 366 Mo dans `assets/bayou/`
21 modèles et 10 matières Poly Haven (CC0), liste et vérification : `tools/bayou_assets.py`. Hors de l'empreinte de `ville.blend` (`HORS_VILLE_ASSETS`).
- Animaux : modelés ici, aucun téléchargement.

## Décidé ensuite (23/12)
- Animaux : **décor vivant** seulement, aucun danger.
- Temps : **les deux**, heure choisie dans le menu et temps qui passe seul (proposé : une heure réelle pour une journée).

## Maquette Blender (`tools/bayou_blender.py`)
Carré de 60 m composé et rendu par Cycles (processeur, pour laisser la carte à Unreal) : `-- --vue berge|marais|haut|cypres|sol --heure aube|midi|soir|nuit --ech 32 --taille 1120`, images dans `out/bayou/`. Une minute de composition, puis une à trois minutes par image.
- Modelés ici : cyprès chauves (5 : pied cannelé, branches étagées avec trouées, pennes plumeuses), chênes de Virginie (2), mousse espagnole (3 longueurs), genoux de cyprès, palmettos, roseaux et massettes, gazon, pirogue. Chaque arbre est une collection recopiée : c'est le découpage à reprendre dans Unreal (Nanite, copies instanciées).
- Poly Haven : jetée, souches, troncs morts, racines, buissons, écorces, sols. `grass_medium_02` est trop sèche pour la pelouse (gardée en touffes éparses) ; `root_cluster_01` fait 4 m : la réduire.
- Eau : brune et transparente au bord (attribut `fond`), noire au large, lentilles d'eau dans les zones abritées (attribut `abri`).

## Maisons, faune et sous-bois (demande du 23/12, d'après les photos de l'utilisateur)
La scène déborde du carré de 60 m : berge d'environ 130 m avec trois maisons. Rien de neuf n'a été téléchargé.
- `tools/bayou_maison.py` : trois maisons créoles décrites par la liste `MAISONS` (position, cotes, matières, escalier) : « planteur » (colonnes enduites), « blanche » (brique chaulée, bardeaux, volets verts), « piles » (piles de brique, lucarnes, escalier central). Galeries, volets, balustrades, ardoises posées une à une, jardins, débarcadère, barques, hérons, tortues, alligators.
- `tools/bayou_decor.py` : intérieurs vus par les portes et visitables à la caméra : lit à moustiquaire et courtepointe, foyer et marmite, bocaux, piments, masques et perles, accordéon, banjo, filets, appelants, crâne d'alligator. Meubles : Poly Haven, déjà dans `assets/interieurs`. Les tableaux sont nos propres images du bayou.
- `tools/bayou_nature.py` : `vegetation` (arbustes, petits arbres, lianes, nénuphars, lotus, iris, fougères, feuilles flottantes) et `faune` (mammifères, oiseaux, reptiles, grenouilles, crustacés, poissons, insectes). Chaque bête est un corps fondu, avec couleur par sommet (attribut `Teinte`), poils ou plumes. `degage(x, y)` garde ouverts le chenal, le devant des maisons et la trouée du soleil levant.
- Suite de la faune (`faune2`) : fourmilières et colonnes de fourmis, guêpes et leur nid, mantes, phasmes, sauterelles, chenilles, coccinelles, dynastes, gyrins, éphémères, papillons de nuit et papillon-lune autour des lampes, ampullaires et pontes roses, colibris, hirondelles, dindons, poissons, salamandres, renard, coyote, vison, mouffette, sanglier, chat et chien. Planches de contrôle : `--vue bestiaire1,bestiaire2,bestiaire3`.
- **Bêtes sculptées** (l'utilisateur a refusé le téléchargement de modèles) : `tools/bayou_anatomie.py` (mammifères, oiseaux, reptiles, batraciens) et `tools/bayou_menues.py` (tous les insectes, araignée et sa toile, mille-pattes, escargot, crustacés, poissons, chauve-souris) remplacent les premières formes de `bayou_nature.py`, qui les appelle à la fin du fichier. Principe : volumes fondus dans une grille de distances (`Sculpture`), peau (`Peau`), puis poils en mèches (`pelage`) ou plumes qui épousent la peau (`plumage`, `Peau.colle`). `tourne` : variantes d'attitude (brouter, guetter). `DENSITE` : part des poils gardée dans la scène (0,45).
- Contrôle d'une seule bête, 30 à 60 s : `blender -b --factory-startup -P tools/bayou_anatomie.py -- <espèce> <image.png> 12` (trois vues ; espèces : clés de `ESPECES` et de `menues` ; `araignee_seule` : l'araignée sans sa toile, pour la cadrer de près).
- Nuit : `lanternes` (lampes tempête sur potences, ponton, barques), lampes des galeries et des pièces, lune et étoiles, lucioles ; oiseaux, papillons et libellules de jour cachés (`eclaire`).
- Intérieurs (`habille`) : parquet, lambris, papier peint, corniches, chambranles, rideaux de velours, piano droit, flammes.
- `--carte` : rendu par la carte graphique, seulement sous le verrou et avec au moins 8 Go de mémoire libre (la scène en prend environ 6).
- Essais rapides : `-- --scene <fichier.blend>` assemble la scène une fois puis la relit ; effacer ce fichier après un changement de géométrie.
- Vues : `maison`, `blanche`, `piles`, `brume`, `faune`, `macro`, et les intérieurs `salon`, `chambre`, `cuisine`, `musique`, `salon2`, `couloir3` ; faune : `cerfs`, `ragondins`, `ratons`, `ponton`. Heure de plus : `matin`.
- Immobile pour l'instant : aucune bête n'a de squelette ni d'animation ; c'est à faire pour Unreal.

## Grand bayou et densité réaliste (demande du 23/12 ; prévu, rien n'est fait)
**Zone proposée** : 2 km x 1,2 km (240 ha), soit 600 fois le carré d'essai, plus un décor lointain sans détail sur environ 1 km. Chenal principal de 4 km en boucle, bras secondaires, un lac ouvert, trois ou quatre haltes à pied (maisons, passerelle, île de chênes). Une boucle en barque à 2 m/s : environ 35 min.

| Milieu | Part | Ce qu'on y voit |
|---|---|---|
| Berges habitées (bayou Saint-Jean) | 10 % | pelouses, chênes, maisons, jetées |
| Forêt inondée de cyprès et tupélos | 45 % | troncs, genoux, lentilles d'eau, mousse |
| Eau libre : chenal, lac | 25 % | nénuphars au bord, vols, reflets |
| Prairie flottante, roselière | 12 % | roseaux, iris, ibis |
| Levées et îles boisées | 8 % | chênes, palmettos, cerfs, sangliers |

**Terrain et plantes** : le plan (Python pur, graine fixe, comme `cityforge/`) donne le relief, l'eau et les milieux ; les plantes sont tirées par milieu et par case, en copies instanciées Nanite. Une quarantaine de modèles d'arbres et de plantes suffisent, tournés, mis à l'échelle et teintés. Cases World Partition de 128 m, chargées à 256 m, puis version lointaine. Les herbes et roseaux sont tirés à la volée autour du joueur, sans être enregistrés.

**Densité** : la maquette met plus de 80 espèces sur 130 m de berge. C'est une planche de contrôle, pas la nature. En vrai, on croise peu de grandes bêtes, souvent de loin, beaucoup d'oiseaux et énormément d'insectes et de sons.

| Espèce | Repère réel | Pour 240 ha |
|---|---|---|
| Alligator | 1 pour 3,2 ha (marais intermédiaire) à 5,7 ha (eau douce), côte de Louisiane [1] | 40 à 75, surtout jeunes, 1 sur 5 visible |
| Cerf de Virginie | de presque 0 à 22 par km², forêts de plaine de l'Arkansas [2] | 10 à 30, sur les levées |
| Petits oiseaux nicheurs | 120 à 875 couples par km², marais d'Okefenokee [3] | 600 à 4 000, surtout entendus |
| Paruline orangée | 14 à 32 couples pour 40 ha, forêt du Mississippi [4] | 80 à 190 couples |
| Tortues d'eau | 37 à 49 par ha d'eau (étangs, Arkansas et Kansas) [5] | jusqu'à 2 500, dont 5 % au soleil |
| Hérons, aigrettes, ibis | pas de chiffre trouvé : hypothèse 1 pour 2 ha, en groupes, plus une colonie | 120 et une colonie de 80 |
| Raton laveur, ragondin, opossum | pas de chiffre trouvé : hypothèse 1 pour 5 à 10 ha chacun | 25 à 50 de chaque |
| Loutre, vison, lynx, renard, coyote, ours | hypothèse : rares | 0 à 6 de chaque, rencontre exceptionnelle |
| Serpents | hypothèse 1 à 2 par ha de berge | 60 à 120, presque tous cachés |
| Grenouilles | hypothèse 50 à 200 par ha humide | par le son ; 5 à 10 visibles à la fois |
| Insectes | trop nombreux pour être comptés | nuages autour du joueur, selon l'heure et le milieu |

Sources : [1] seafwa.org, McNease p. 182 ; [2] research.fs.usda.gov/treesearch/6760 ; [3] sora.unm.edu, J. Field Ornithol. 62 p. 53 ; [4] research.fs.usda.gov/treesearch/6759 ; [5] pubs.usgs.gov/publication/70272796 et bioone 062.114.0305. Lus par extraits de recherche, pas en entier. Aucun ne porte sur un marais à cyprès de Louisiane : ce sont des ordres de grandeur.

**Réglage** : `densite` 1 = réaliste ; proposé 2 le long du parcours de la barque, pour ne pas faire dix minutes sans rien voir, et 1 ailleurs.

**Faire vivre des milliers de bêtes sans coût** :
1. Toute la population existe en données (position, espèce, état), avancée une fois par seconde : habitudes selon l'heure, territoire, groupe, fuite devant le joueur ou la barque.
2. Près du joueur seulement, chaque donnée reçoit un corps : moins de 40 m, squelette animé (30 au plus) ; de 40 à 150 m, animation cuite dans une texture (150 au plus) ; au-delà, vols et silhouettes en copies instanciées.
3. Insectes : particules Niagara à partir de nos maillages allégés ; les versions détaillées seulement à moins de 2 m.
4. Une bête n'apparaît ni ne disparaît jamais dans le champ de la caméra : elle entre par l'eau, le feuillage ou le vol.

**Budget** : au plus le temps par image de la ville ; 12 Go de mémoire vidéo, la ville étant déchargée ; fil du jeu : 2 ms pour toute la faune.

**Ordre** : 1. carré de 60 m dans Unreal, validé et mesuré ; 2. plan des 240 ha et contrôle (barque qui passe partout, rien qui flotte) ; 3. forêt et eau sur toute la zone, mesures ; 4. squelettes et animations par famille (échassiers, petits oiseaux, quadrupèdes, reptiles, grenouilles), puis population ; 5. barque et sons ; 6. Esplanade Avenue.

## Bayou jouable dans Unreal (23/12)

Niveau à part `/Game/Bayou/L_Bayou`, 1 000 × 800 m, ouvert depuis le menu (« Point de départ » ou « Aller ailleurs », entrées « Bayou : … »). Douze lieux, trois chenaux en boucle, un lac, des levées où l'on marche.

**Chaîne** (chaque étape se rejoue seule) :
```
python tools/bayou_plan.py                       # relief, semis, bêtes, lieux -> out/bayou/plan (12 s ; code 1 si un lieu est inaccessible)
                                                 # refait d'abord le relief du village (tools/bayou_relief.py, dans Blender) s'il manque ou date
blender -b --factory-startup -P tools/bayou_blender.py -- --scene <bayou.blend>     # la maquette assemblée, sans rendu (à refaire après un changement)
blender -b --factory-startup -P tools/bayou_export.py -- --maquette <bayou.blend> --lots arbres   # aussi plantes, betes, village, lieux, terrain ; --seul nom,nom
python tools/bayou_sons.py                       # sons de synthèse -> assets/sons/bayou
UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/bayou.py -AllowCommandletRendering     # VC_BAYOU=donnees,sons,materiaux,maillages,niveau ; VC_BAYOU_MAILLES=nom,nom
```
La maquette assemblée vient de `tools/bayou_blender.py`. Le niveau ne contient que le sol, l'eau, les maisons, les lieux et la lumière. Les plantes, les bêtes, les lampes, les nappes de brume et la barque sont posées au démarrage par le plugin **VCBayou** (sur la base commune `VCMonde`), d'après la fiche `monde/zones/10_bayou/village.json` et ses binaires `village/`, copiés dans `Data/secteurs/bayou` : changer le semis ne demande donc pas de refaire le niveau.

**Données** : l'étape `donnees` de `bayou.py` (4 s) range le plan, le semis et les ajouts dans `out/secteurs/bayou/`, puis `tools/bayou_secteur.py` et `tools/secteurs.py` écrivent la fiche. C'est là que se calculent les racines, les champignons et `obstacles.bin` (troncs, branches, plantes hautes, couvert des arbres). La faune du village (`vie.faune`) se corrige à la main dans la fiche : l'atelier la garde. Règles d'affichage : `monde/commun/regles_pose.json`.

**Commandes** : F monter dans la barque ou en descendre (à un ponton ou une rive) ; Z Q S D ou la manette pour conduire, Maj plus vite ; T avance l'heure ; N ou « Moment » dans le menu passe du jour à la nuit. Une heure de bayou dure 90 s (`vc.bayou.heure.vitesse`, 0 : arrêtée ; `vc.bayou.heure 18.2` : aller à cette heure). La météo du menu marche aussi ici.

**Techniques** : voxels de feuillage Nanite (`r.Nanite.Foliage`, réglage « Voxelize » des arbres), Lumen en lancer de rayons, MegaLights pour les lampes et leur brume, volumes de brouillard locaux, ombres virtuelles, eau noire à sillage calculé (`M_BEau`, `M_BEauSLW`).

**Essai automatique** : `UnrealEditor.exe VieuxCarre.uproject /Game/Bayou/L_Bayou -game -VCSansMenu -VCBayouEssai=<dossier> [-VCBayouVues=07_nef,21_barque]` joue les vues de `Data/bayou/vues.json` (images fixes, marche, conduite), écrit une image par vue et `mesures.txt`, puis quitte.

**Reste** : accord sur l'allure ; animations de la faune ; passage dans Unreal (niveau à part, eau, vent, sons, horloge, mesures), barque pilotable, puis Esplanade Avenue.

## Rituel : l'îlot des tambours (chantier M24)

Un îlot caché entre de grands cyprès au nord du bayou (plan : x 562, y 546 ; liste `lieux`, « L'îlot des tambours »), loin du village. On y va en barque par un bras qui part de la traverse, puis à gué. Rite fictif, traité avec respect : blanc et couleurs sobres, feu, poteau central, autel fleuri, vévé de farine au motif inventé, trois tambours. Ni personne réelle, ni sang, ni arme.

```
python tools/bayou_plan.py                       # appelle tools/bayou_rituel_plan.py après le semis : le reste du bayou ne bouge pas ; écrit plan/rituel.json
blender -b --factory-startup -P tools/bayou_rituel.py                    # décor -> out/bayou/ue/fbx/rite_*.fbx (--seul, --apercu image.png)
python tools/bayou_rituel_sons.py                # assets/sons/bayou/rite_tambours.wav, rite_feu.wav
blender -b --factory-startup -P tools/bayou_export.py -- --maquette <bayou.blend> --lots terrain --seul sol
python unreal/scripts/bayou_rituel.py            # données -> fiche du bayou (plan, semis, rituel)
UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/bayou.py ...          # VC_BAYOU=maillages VC_BAYOU_MAILLES=sol_4_5,sol_5_5
UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/bayou_rituel.py ...   # matériaux, MPC_Rite, maillages, sons, carte d'eau
```

Tout est posé au démarrage par `VCRituel.cpp` (plugin VCBayou, actif dans L_Bayou seulement), d'après « propre.rituel » de la fiche du bayou ; le niveau n'est pas modifié. `vc.rite 0` cache le rite (mesure du coût).
- **Horaire** : 19 h 30 à 5 h, avec fondu (feu, bougies, puis les participants un à un). De jour : cendres, bougies éteintes, craie à demi effacée, personne.
- **Participants** : passants MetaHuman reteints en blanc, jupes, foulards et ceintures fixés aux os ; 12 danseurs en ronde décalée, 3 tambourinaires, la mambo.
- **Approche** : à moins de 13 m, les tambours se taisent et les têtes se tournent vers Camille ; le rite reprend si elle s'éloigne (plus de 19 m) ou reste immobile une vingtaine de secondes.
- Vues de contrôle : `23_rite_*` à `33_rite_alerte` dans `Data/bayou/vues.json` ; captures dans `out/bayou/ue/essais/rite*`.
- **Coût mesuré** (1920 x 1080, RTX de la machine, `vc.rite 1` contre `vc.rite 0`) : 1,1 à 1,6 ms de carte graphique (9,5 à 10,5 ms au total) ; les plantes ajoutées autour de l'îlot ne sont pas comptées.
- **Matières** : sur Unreal, l'import FBX retourne l'axe V des UV (les matériaux du vent et des flammes en tiennent compte).

## L'envol des hérons (M30)

`VCEnvol.cpp` : environ 450 aigrettes au plus dans neuf cyprès presque nus de l'île aux hérons (`cypres7`, `cypres8`, branches fixes).
La nuit elles dorment ; à moins de 34 m (`vc.envol.distance`), une sentinelle part, puis l'alarme gagne toute la colonie. Elles tournent au-dessus du lac
et rentrent quand on s'éloigne ou qu'on ne bouge plus. Le matin elles partent par bandes, le soir elles reviennent. `vc.envol` force le départ.

Refaire : `blender -b --factory-startup -P tools/bayou_export.py -- --maquette <bayou.blend> --lots envol`, puis `VC_BAYOU=donnees python unreal/scripts/bayou.py`,
`python tools/bayou_sons.py envol`, puis les étapes `sons,materiaux,maillages` avec `VC_BAYOU_MAILLES=cypres7,cypres8,aigrette_envol,aigrette_dort,plume`.
Vues d'essai : `60_envol_large` à `63_barque_envol`.

## Les funérailles sur l'eau (M31)

`VCFunerailles.cpp` : à l'aube (5 h 20 à 8 h), cinq barques en file remontent les 200 m du chenal de l'est jusqu'au ponton de la chapelle oubliée, à 1,15 m/s :
en tête un trompettiste, puis le cercueil couvert de fleurs blanches (`SM_cercueil`), puis la famille assise ; chaque barque a son passeur à la perche et sa lanterne,
des pétales restent sur l'eau. La trompette joue un air composé ici (`bayou_lamento_0`, `python tools/bayou_sons.py lamento`), audible à une centaine de mètres.
On peut suivre le cortège en barque. `vc.funerailles 0` le retire. Le chemin, entre les troncs, est écrit dans `CHEMIN` : à revoir si le semis change.

Refaire : lot `lieux` de `bayou_export.py`, `VC_BAYOU=donnees`, puis `sons,maillages` avec `VC_BAYOU_MAILLES=cercueil,petales`. Vues d'essai : `72_funerailles` à
`74_funerailles_arrivee` (`elan` : avance de la barque de tête, en mètres).

## Passe de beauté (nuit du 23 au 24/12)

Sol en relief et litière de feuilles ovales, chênes à petites feuilles avec fougères sur les branches, écorce en relief et lichen discret, chapelle en clins avec rosace,
tombeaux à plaque d'ardoise, briques au pied et lierre, fumée des cheminées, rayons du soleil, toit rouillé, filets, envol des hérons vu en jeu (décollage, ronde, retour).
Vues ajoutées : `64_envol_retour`, `70_galerie_blanche`, `71_galerie_piles`.

## Sons doux (24/12)

Demande : « rendre les sons du bayou plus agréables et doux ». Tout est synthétisé par `tools/bayou_sons.py` (et `bayou_rituel_sons.py`) : peu d'énergie au-dessus de 4 kHz, attaques arrondies, réverbération de sous-bois cuite dans les fichiers, fonds calculés sur un cercle (sans raccord), niveaux réglés à la sonie (BS.1770).
Le bayou a ses propres fonds et cris (`bayou_insectes_jour/nuit_0`, `bayou_feuillage_0`, `bayou_cigale_0`, `bayou_moqueur_0`, `bayou_tourterelle_0`, `bayou_cardinal_0`) : ceux de la ville ne sont plus joués ici et ne changent pas.
`VCBayou.cpp` (`TickSons`) : volume des fonds selon l'heure, glissé ; cris différents à l'aube, en journée, au soir et la nuit, plus espacés, sans répétition immédiate, atténués et assourdis par la distance.
Anciens fichiers : `assets/sons/bayou/avant/` (non importés). Écoute comparée : `out/bayou/sons/bayou_ecoute_avant_apres.wav` (un bip : avant ; deux bips : après).

### Sons réalistes (générateur local, 24/12)

La synthèse ne suffisait pas (« quelque chose de réaliste et doux »). Fonds, cris, pas et rame viennent maintenant de MOSS-SoundEffect :
`assets/generateur_sons/venv/Scripts/python.exe tools/bayou_sons_ia.py` (prises dans `assets/sons/bayou/ia_prises/`, carte graphique, sous verrou), puis
`python tools/bayou_sons_tri.py` (prises gardées : `CHOIX`, sur mesures et spectrogrammes ; débruitage, filtres, boucles fondues ; `ia_retenus.json`).
Restent en synthèse : pic, cigale, envol, cloche, trompette, moteur, rite. `bayou_sons.py` ne réécrit pas les sons retenus (`--synthese` pour revenir à eux ; copie de la version précédente dans `synthese_douce/`).
Nouveaux : fonds `bayou_aube_0` et `bayou_eau_0`, pas sur herbe et sur bois, coups de rame (`TickPas` dans `VCBayou.cpp`). Écoute : `out/bayou/sons/bayou_ecoute_realiste.wav`.

## Collisions (24/12)

- `tools/bayou_degage.py` (appelé par `bayou_plan.py` et l'étape `donnees`) retire troncs et plantes pris dans les constructions et en sort les bêtes, d'après `tools/bayou_emprises.npz` (à refaire après un changement de construction : `verif_collisions_bayou.py -- --emprises`).
- Contrôle : `blender -b --factory-startup --python-exit-code 1 -P tools/verif_collisions_bayou.py` (code 1 s'il reste un cas).
- Troncs et arbres à terre : capsules du greffon (`UVCBayouSousSysteme::PoserPieds`). Meubles (`village_decor0..2`) : collision complexe, sauf les matières de `SANS_COLLISION` (`unreal/scripts/bayou.py`).
- Branches basses des chênes : disques de `tools/bayou_branches.json`, posés par `tools/bayou_secteur.py` (refaire avec `blender -b --factory-startup -P tools/bayou_branches.py` si les maillages `chene*` changent) ; seules celles entre genoux et front reçoivent une capsule. Les arbres ajoutés à la main (`ajouts`) n'en ont pas.

## Scènes animées (24/12)

`VCScenesBayou.cpp` (sous-système à part) ; outils communs : `VCReglages/.../VCMagie.h`. Rien ne tourne quand une scène est cachée ; aucune ne se joue sous la pluie.

| Scène | Heures | Où (plan) |
|---|---|---|
| Fais-do-do : piste de planches, guirlandes, quatre musiciens, six couples, badauds, two-step cadien | 18 h 24 à 0 h 30 | village, (468, 133) |
| Nuit des lanternes : 90 lanternes célestes (cycle de 75 s), 110 lotus flottants, dix personnes sur la rive | 19 h 36 à 0 h 30 | rive du village, x 450 à 486 |
| Pêcheurs : trois pirogues, quatre pêcheurs assis, cannes, lampes | 5 h 12 à 9 h | (447, 160), (474, 157), (489, 163) |

Aussi : dans la clairière, les lucioles clignotent par vagues ; les oiseaux en vol ont des vecteurs de vitesse par copie (plus de traits pâles) ; les lunettes de soleil cuites dans certaines variantes sont ôtées à la cérémonie, à l'enterrement et dans les scènes.

Objets : `tools/magie_mesh.py` (Blender) puis `unreal/scripts/magie.py` (matières `M_Lueur`, `M_Peint`, maillages et son dans `/Game/Magie`) ; son : `tools/magie_sons.py`. Essais : vues `80_*` à `86_*` de `Data/bayou/vues.json`.
