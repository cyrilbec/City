# Gestes des personnages (manipuler une arme ou un objet)

Chaque geste est une donnée (trajet de l'objet, placement des mains, doigts, tronc, tête, moments clés), transformée par script en animation
d'un squelette. Aucune animation n'est faite à la main.

## Fabriquer

```powershell
python blender/armes_gestes.py
```

Écrit `data/armes/gestes.json` (données complètes) et le résumé `gestes` de chaque arme dans `data/armes/referentiel.json`. À relancer après
toute reconstruction du référentiel par `blender/armes.py`.

```powershell
& "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P blender/gestes_animer.py -- --armes revolver
```

Animations dans `out/armes/gestes/A_<arme>.glb` (un clip par geste). Options : `--gestes "viser*,tirer"`, `--personnage <nom ou .fbx>`,
`--squelette rocketbox|mannequin_unreal`, `--planche` (une image par geste), `--film 8` (suite d'images sous deux angles),
`--controle defauts.json`, `--sans-glb`, `--fbx` (aussi en FBX, voir « Dans le jeu »). Sans `--armes`, les 83 armes (3000 gestes) : environ une heure ; les 24 premières seules, 15 minutes et 70 Mo.

## Fichiers

| Fichier | Contenu |
|---|---|
| `blender/gestes.py` | vocabulaire : repères du corps, postures, formes de main, prises, squelettes, fonctions pour écrire un geste |
| `blender/gestes_animer.py` | cinématique inverse, export, images et mesures |
| `blender/armes_gestes.py` | catalogue des armes, déduit de la catégorie et des animations de chaque arme |
| `blender/armes_gestes_outils.py`, `armes_gestes_trait.py` | gestes propres aux outils, au fouet, à la chaîne ; aux armes de trait |
| `blender/souple.py` | lanière du fouet et maillons de la chaîne simulés d'après le mouvement de la main |
| `blender/roulis.py` | la main tourne autour du manche et le coude pivote, pour garder le poignet dans ses limites |

## Contenu d'un geste

| Champ | Sens |
|---|---|
| `id`, `nom`, `famille`, `posture` | identifiant, libellés fr/en, famille, posture de départ |
| `duree_s`, `boucle`, `haut_du_corps` | `haut_du_corps` : se superpose à la marche ou à la course |
| `objet` | poses de l'objet : repère du corps + décalage + (lacet, tangage, roulis), point de l'objet posé là, allure |
| `droite`, `gauche` | la main sur l'objet (point, prise, forme des doigts, animation de l'arme à suivre) ou libre près du corps |
| `buste`, `tete`, `postures` | inclinaisons dans le temps ; changement de posture (et transfert de poids) |
| `animation_objet` | animation de l'arme à jouer en même temps, avec son départ |
| `evenements` | instant, nom, son (identifiants de `fiche.sons`) |

Allures d'arrivée : `doux` (défaut), `sec` (frappe, recul), `rebond` (dépasse puis revient), `chute`, `lin`.

## Épauler

Une arme d'épaule en visée pose sa crosse sur l'ancre `creux` (catégorie `arme_d_epaule`, pose `vise`). `gestes_animer.py` (`EPAULE`,
`Scene.epauler`, `Rig.creux_peau`) calcule alors, sans rien à écrire dans le geste :

- le creux sur la peau du personnage (mesuré, donc différent d'un personnage à l'autre) ; un peu moins en avant à plat ventre ;
- l'épaule droite montée et avancée, le cou et la tête inclinés (18° au plus) jusqu'à la ligne de visée ;
- les coudes, le bras gauche plié (la main recule sur le fût ou sur la pompe) et la torsion de l'avant-bras répartie.

Quatre passes (26/12/2026), images et défauts de chacune dans `out/armes/passes_epaule/` (`p0` = avant). Crosse à 0 à 2 cm de la peau debout
(elle était au cou), 2 à 5 cm à plat ventre ; œil à 2 cm de la ligne de visée. Restent : coude droit un peu anguleux, et main gauche qui
n'atteint pas la pompe au réarmement couché ou accroupi.

Le lance-flammes, sans crosse, n'est pas épaulé : il se tient et vise à la hanche (`armes_gestes.SANS_EPAULE`). Son réservoir fait partie
du modèle et suit la lance dans les gestes : dans le jeu, attacher l'os `reservoir` au dos du personnage.

## Armes de la seconde série (59, ajoutées le 27/12)

Elles reprennent les gestes de leur famille. Neuf sont des armes d'épaule : le nouvel épaulé s'y applique (mesuré debout et couché).
Arc, arbalète, lance-pierre et flèche ont leurs gestes (voir « Armes de trait »), comme les outils et les armes souples (ci-dessous).

Le fusil à baguette (poudre noire) se recharge crosse au sol, canon dressé, à genoux quand on est couché (`armes_gestes.par_la_bouche`,
`BOUCHE_AU_SOL`). Un geste `arme_posee` ne laisse pas le moteur tirer l'arme vers l'épaule ; une clé de main peut porter `coude` (où va le
coude). Cinq passes, images dans `out/armes/passes_poudre/`.

## Outils et armes souples

| Arme | Gestes propres | Tenue |
|---|---|---|
| pelle | `creuser` (et rejeter) | deux mains sur le manche ; posée debout au repos, sur l'épaule en marchant |
| pioche | `piocher` (par-dessus la tête) | idem |
| faux (1,6 m) | `faucher`, coups en balayage, parades ; pas de coup de pointe | les deux poignées du manche ; plantée debout au repos |
| rame | `pagayer`, `pagayer_genou` | main droite sur la béquille, gauche basse |
| fouet | `claquer`, cinglages, `lover` | lové au repos et en marchant, déroulé au dégainé |
| chaîne | `tournoyer` (au-dessus de la tête), cinglages | le maillon tenu pivote dans le poing pendant le tournoiement |

Pelle, pioche, faux et rame se portent en travers du dos. Fouet et chaîne : la pièce souple est simulée (`souple.py`) et exportée à part,
un clip par geste, dans `out/armes/gestes/A_<arme>_arme.glb` (os `laniere_*` ou `maillon_*`), à jouer en même temps que le geste.

**Passes (27/12), jugées en images** : faux 17, pelle 9, chaîne et rame 8, pioche et fouet 6 ; images et corrections dans
`out/armes/passes_outils/`. Sur les 169 gestes exportés (correcteur `naturel.py` compris), le garde-fou `tools/controle_animations.py` ne
refuse rien ; trois restent en dette (pagayer debout et à genoux, creuser : l'outil passe sous le sol). 109 gardent une alerte (seuils de
relecture, plus stricts) : 26 avec un avant-bras vrillé (62 avant reprise), 42 avec un à-coup (40), 29 avec un membre qui claque (66). Les
coups sont rapides exprès.

Ces trois gestes portent `dans_le_sol` : `naturel.py` ne les touche pas (il sortait la pale de l'eau et décollait la main gauche de 40 cm).
Ailleurs il reprend beaucoup de gestes : à plat ventre, la main libre de la faux et de la pioche se place autrement que dans les images des
passes (jusqu'à 48 cm). Pas essayé dans Unreal ; doigts approximatifs.

`ramasser`, `poser`, `se_rendre`, `donner` et `lacher` ont aussi changé pour **toutes** les armes (tête penchée, talons levés, temps de
tendre). Sur huit autres armes essayées, le garde-fou refuse encore 11 clips (18 auparavant) : poignet gauche à 98° en se baissant,
avant-bras droit vrillé (pistolet), et la lance ou la hache qui s'enfoncent dans le sol quand on les pose.

## Armes de trait

Catalogue : `blender/armes_gestes_trait.py`.

| Arme | Gestes | Tenue |
|---|---|---|
| arc, lance-pierre | `encocher`, `bander`, `visee` (tenu tendu), `decocher`, `debander`, chacun debout, `_accroupi`, `_genou` | de profil (postures `arc*`), poignée à gauche, corde au menton (ancre `menton`, main `crochet`) ; au repos, portés à droite par la poignée |
| arbalète | `bander` (au pied, dans l'étrier), `encocher` (carreau), `viser`, `visee`, `decocher` et le reste des armes longues | épaulée comme un fusil |
| flèche | transport seulement | les gestes de tir sont ceux de l'arc |

La munition tenue n'est pas dans les clips : le geste porte `accessoire` (`modele`, `echelle`, `suit` : à partir de quel instant elle est
dans la main droite, sur la corde, ou plus là). En jeu, sur les événements :

- `fleche_saisie` : attacher la flèche à la main droite, talon à 11 cm du poignet dans le sens des doigts, 1,4 cm vers la paume (`gestes.TALON_EN_MAIN`) ;
- `fleche_encochee` : l'attacher à l'arc, talon sur l'os `encoche`, hampe posée sur `bouche` (le repose-flèche) ;
- `decoche` : la retirer et lancer le projectile.

Le carreau tenu en main est la flèche raccourcie (échelle 0,4) ; posé, c'est la pièce `carreau` de l'arbalète.

Élastiques et corde qui s'allonge : la piste du clip est de type `echelle` (facteur sur l'axe de l'os), pas `translation`.

**Passes (27/12), jugées en images sous deux angles au moins** : arc 11, arbalète 8, lance-pierre 10, flèche 4 ; images et liste des
corrections dans `out/armes/passes_trait/`. Sur les 137 gestes des quatre armes : aucun pied qui glisse ; restent une main à 6 cm de sa
prise quand on pose l'arbalète dans l'étrier, 5 cm sur `decocher_accroupi` (arc) et 4 cm de recouvrement avec la hanche quand on prend le
caillou. Ni ces gestes ni la munition en main ne sont essayés dans Unreal ; doigts approximatifs.

`ramasser`, `poser` et « se rendre » se courbent maintenant jusqu'au sol pour **toutes** les armes (posture `ramasse`) : sur les 9 armes
mesurées, la main arrive à 3 cm au plus de sa prise au lieu de 12.

## Pour un objet qui n'est pas une arme

Écrire un catalogue (par exemple `objets_gestes.py`) avec `gestes.geste`, `objet`, `sur`, `corps`. Le moteur attend de la fiche de l'objet :
`categorie` (libre), `os` (liste de `{nom, parent, pivot: {m}, mobile, piece}` ; au moins `main_droite` à la prise principale), `tenue`,
`tir_et_effets` (`{}` accepté), `maillage.boite_min/boite_max`, `animations` (`{}` si rien ne bouge) et `fichiers.glb`.
Repère : celui du GLB de l'objet, origine dans la main droite, mêmes axes que le personnage quand on le tient devant soi.
`gestes_animer.py` lit aujourd'hui `data/armes/` : lui donner les chemins d'un autre catalogue reste à faire.

## Dans le jeu

- Le squelette est celui des passants du jeu (`passants.clean_rig` : mètres, os racine `root`, noms `Bip01-…` dans Unreal), plus l'os `objet`,
  enfant de `root`. Sans cette préparation, le personnage Rocketbox fait 1,8 cm dans Unreal.
- Unreal : `--fbx` écrit `out/armes/gestes/unreal/SK_<personnage>.fbx` et un FBX par geste, avec les réglages d'import du jeu
  (`unreal/scripts/foule.py`), y compris la remise à l'échelle 100 de la piste `root`. Les GLB s'importent aussi.
- L'os `objet` porte la trajectoire de l'arme : y placer l'arme (position et orientation de l'os, échelle 1, aucun décalage), pas à la main
  droite, qui la quitte pour certaines manœuvres.
- Lancer au même instant l'animation de l'arme (`animation_arme` : nom et départ) et les sons des événements.
- Après `arme_lachee` ou `grenade_lachee`, c'est au jeu de faire voler l'objet ; `main_saisit_l_arme`, `arme_au_sol` : changer d'attache.
- Le squelette `SK_Passant_*` du jeu n'a pas l'os `objet` : l'y ajouter avant d'importer ces clips (à faire avec l'intégration).
- Variantes : mêmes gestes, points de prise relus sur la variante (`gestes_animer.py --armes revolver_g7`).

## Dans le bayou (objets du secteur d'essai, 27/12/2026)

- Code : `VCObjets.cpp` (greffon `VCBayou`, `L_Bayou` seulement). Placement : `unreal/VieuxCarre/Data/bayou/objets.json`.
  Touches : F (s'asseoir, ouvrir ou fermer la porte, prendre ou poser), R (seconde action : couvercle, allumer, verser, vider).
- Revenir en arrière : `-VCObjetsNon`, `vc.objets 0`, ou retirer `objets.json`.
- Importer : `unreal/scripts/modeles.py` (commandlet avec `-AllowCommandletRendering`), `VC_SECTEUR=1` pour le secteur seul,
  `VC_SEULEMENT=<motif>`, `VC_FORCE=1`. La première fois sans `VC_SECTEUR`, avec
  `VC_SEULEMENT="^(secteur_.*|kit_(mur_porte|mur_plein|plancher))$"` (la remise derrière la porte est en pièces du kit).
- Ne pas réimporter sur place un personnage ou un geste (le script efface puis recrée) : la pose de référence y perd son échelle
  et le personnage part à 80 m en jeu. Après un nouvel export du personnage : `VC_FORCE=1` sans `VC_SEULEMENT`.
- Images d'essai : `-VCObjetsEssai=<dossier> [-VCObjetsSeules=motif]` (vues dans `Data/bayou/objets_vues.json`, mesures dans
  `objets.txt`) ; passes dans `out/modeles/essai_jeu/passe_N/`.
- Les gestes sont calés sur `Female_Adult_01` (`objets_gestes.py`, `PERSONNAGE`). L'ancien corps féminin (MetaHuman) a les bras plus longs et les
  épaules plus basses. La collision d'un siège est coupée tant que le joueur le touche, sinon la pose des pieds la hisse dessus.
- **Bras du personnage joué (27/12)** : les poignets tordus venaient d'Unreal, pas des gestes ni de l'import (mesurés identiques aux fichiers).
  L'ancienne retouche d'ABP_Camille (deux TwoBoneIK, puis la rotation locale de la main) faisait pivoter l'avant-bras sans règle de vrille
  (basculer le tonneau : os de l'avant-bras à -30° contre +55° sur le geste), et en portant remettait la main à sa pose de repos.
  Le nœud **VCBras** (greffon `VCInteractions`, `VCBras.cpp` ; module d'éditeur `VCInteractionsEd`) le remplace : coude en charnière,
  main visée dans le repère du coude, poignet et pronation bornés aux « alerte » de `data/anim/limites.json` (lus, 70° et 90°), coude
  replacé (40° au plus) et poignée roulée autour de sa barre (50° au plus) quand il le faut. En portant d'une main, le bras garde la forme
  du geste et c'est l'objet qui suit la main. `vc.bras 0` : ancien calcul. `unreal/scripts/regard.py` pose le nœud dans le graphe
  (`VC_INTER=abp`, `VC_BRAS=non` pour l'ôter) ; sans consigne il ne fait rien (rambarde, banc et portes de la ville inchangés).
- Mesurer : les images d'essai écrivent `os.txt` ; `python tools/poignets_jeu.py <dossier>` (mêmes définitions que le garde-fou).
  Vues `vise_main` ("l", "r", "2") : la caméra suit les mains, `azimut` compté depuis le devant du joueur. Action `geste:<nom>` :
  lancer un geste non relié à une touche (`pousser_couche`, `rouler_sur_le_chant`).
- Défauts qui restent (27/12) : poignets à 68-70° (à la borne) sur `verser`, `allumer`, `pousser_couche`, `rouler_sur_le_chant`,
  `s_appuyer` et au début de `s_asseoir` sur une chaise ; doigts repris tels quels du geste (pas de fermeture sur la forme de l'objet),
  écartés sur les mains à plat ; en portant la caisse et en courant, le joueur se penche et trottine (locomotion du jeu) ; seau versé, main
  d'appui à peine posée ; nasse posée, le casier frôle la jambe droite ; assise, le genou perce un peu la jupe ; debout juste après
  s'être levée d'une chaise, celle-ci traverse le bas de la jupe ; la pirogue et la pagaie ne sont que du décor (leurs gestes ne sont
  jamais joués en jeu) ; petites normales retournées (caisse, nasse, pagaie, pirogue) non corrigées.

## Essai dans Unreal (26/12/2026)

Projet jetable `out/essai_unreal/ArmesEssai` (le jeu n'est pas touché) :

```powershell
& "C:/Users/Cyril/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" E:/Cities/CityGame/out/essai_unreal/ArmesEssai/ArmesEssai.uproject -run=pythonscript -script=E:/Cities/CityGame/tools/armes_unreal_essai.py -nullrhi -unattended
```

puis `tools/armes_unreal_vues.py` dans l'éditeur **avec fenêtre** (voir son en-tête) : sans « tick », un personnage posé n'est pas redessiné.

- 24 armes : dimensions, centre, bouche du canon, os et durées des animations conformes (écart d'un millimètre au plus).
- Personnage : 1,82 m, 82 os ; mains et os `objet` aux mêmes positions que dans Blender, en GLB comme en FBX.
- Vu en images : visée debout, à genoux, couché (avec le nouvel épaulé), verrou, rechargement du revolver, coup de couteau, mitrailleuse servie.
- Non essayé : le jeu lui-même (attache en direct, superposition à la marche, sons), le squelette des passants, les variantes.

## État (26/12/2026) : quatre passes jugées en mouvement

Images et corrections de chaque passe : `out/armes/passes_gestes/`. Mesures sur les 941 gestes à la 4e passe : aucun pied qui glisse ; aucune
arme n'entre de plus de 4 cm dans le buste (depuis l'épaulé, mesure refaite le 26/12) ; 69 gestes où une main reste à plus de 3 cm de sa prise, 14 cm au
pire (ramasser, enrayage, pompe couchée, bouche du mortier) ; à-coups de 31 cm par image au plus (les frappes).

**Limites** : environ 50 gestes vus en film, les autres seulement mesurés ; doigts approximatifs, non ajustés à chaque poignée ; les jambes ne
marchent pas (superposer une marche) ; essayé sur un seul personnage Rocketbox ; la correspondance `mannequin_unreal` n'est pas essayée.
