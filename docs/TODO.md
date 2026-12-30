# Chantiers en cours (tenu par l'agent principal)

États : `à faire`, `en cours`, `à vérifier` (rapport reçu, captures à regarder), `fait` (vérifié, commité).

- Une seule session Unreal à la fois : verrous `out/verrous/verrou_ue` (toute session) et `out/verrous/verrou` (session qui affiche).
- Agents l'un après l'autre, sauf demande de l'utilisateur. Commit : `git commit -m "..." -- <ses fichiers>`.
- Ancienne liste (retirée le 25/12/2026 à la demande de l'utilisateur) : `git show 0b1ff39:docs/TODO.md`.

## Histoire « Les Dernières Peaux » (relancée par l'auteur le 27/12)

Données dans `monde/histoire/` (voir son `LISEZMOI.md`), contrôle `python tools/histoire_controle.py`.

| Lot | État |
|---|---|
| Bible (`docs/histoire/dernieres_peaux/BIBLE.md`), formats, registres, 81 séquences du fil | fait |
| 51 quêtes secondaires en fiches courtes, dont onze refaites le 28/12 (la sœur de Jonas Rudd, les dix faibles) | à vérifier (relecture de l'auteur) |
| Budget : soixante heures visées, cinquante au moins ; rencontres et découvertes réduites | fait ; la section 13 de la bible garde les anciens nombres |
| Démo du début (P1 puis P2) en version grise, **avant** de détailler les autres séquences : consigne dans `docs/histoire/dernieres_peaux/PROMPT_P1_P2.md` | en cours (lancée le 29/12) |
| P1 « Debout » : écriture au niveau de P2, puis construction (lot L5a) | en cours |
| P2 « Les lignes », spécification, lots et plan de test : `docs/histoire/dernieres_peaux/P2_IMPLEMENTATION.md` | fait (document ; rien construit) |
| P2 version grise : L0 vérifications, L1 export, L2 interpréteur, L3 carte `/Game/Essais/L_P2`, L4 joueur et acteurs, L5 étapes 1 à 4, L6 interface et séquences, L7 confrontation, L8 sauvegarde et départ, L9 parcours automatique | à faire |
| P2 éléments finis, après accord sur la version grise : F1 personnages, F2 accessoires, F3 décors, F4 et F5 animations, F6 sons, F7 effets, F8 voix, F9 interface, F10 intégration dans `L_Monde` | à faire |
## Abel : personnage par éléments puis MetaHuman (29/12, demandé par l'utilisateur)

Méthode : skill `personnage-par-elements`. Essai complet fait le 29/12 (45 éléments, assemblage, calage MetaHuman), **jugé pas bon par
l'utilisateur** : résultats supprimés à sa demande (éléments, assemblage, essais TRELLIS, `/Game/Abel`). Restent les sources
(`E:\Cities\personnages\Abel\sources`), le code et le skill. Ne pas relancer sans demande ; savoir d'abord ce qui n'allait pas.

**Repris le 30/12 dans Blender, sans TRELLIS** (demande de l'utilisateur, puis cahier MetaHuman) : `blender/abel/`, `unreal/scripts/abel_import.py`.
Modèle texturé, 15 pièces à 8 LOD, FBX, GLB, import dans un projet d'essai séparé et calage MetaHuman local : faits. Détail et tests :
`E:\Cities\personnages\Abel\modele\COMPTE_RENDU.md`. Visage, cheveux et chapeau corrigés sur les planches (5 passes), carte de démo `L_Abel_Demo`.
**Reste** : dans Unreal, cheveux trop blancs, liseré sombre à la racine et rides trop marquées ; ressemblance à juger par l'utilisateur ; rig facial (service en ligne d'Epic, accord
à demander) puis A02 à A04 ; locomotion, prises, migration, performances ; ballot réduit et casquette ; projet cible `RacingGame` introuvable.

## Relief, train de montagne et grande arche (28/12, demandés par l'utilisateur)

| Lot | État |
|---|---|
| Relief de toute la carte (`docs/CARTE.md`, « Relief travaillé ») : montagnes où l'on marche, plateau, collines du sud, sites | 28 passes en images (`out/relief`, `corrections.txt`) ; **montrer avant / après et obtenir l'accord avant de refaire `out/carte` et l'import (environ 95 min)** |
| Voie, viaducs, tunnels, gares (`tools/socle_voie.py`, `tools/voie_maillages.py`, `tools/voie_gare_ville.py`) | circuit fermé de 37 km, sept gares ; gare de La Nouvelle-Orléans vue dans Unreal, train à quai (`out/relief/socle36/vues/v3.jpg`). **Reste** : parvis en terre nue et bout du quai qui surplombe le sol ; bord de la glace encore en escalier près de Frozen Lake Ice Works (la correction de `Socle.eaux` ne l'a pas réglé) ; marcher sur la glace en jeu (`out/relief/socle37` = dernier export, pas importé) |
| Train à vapeur (`tools/train/`, greffon `VCTrain`) | modèle (12 passes) et marche (13 passes) faits ; roule, s'arrête, on y monte dans Unreal ; **en cours** : tout animer (poste de conduite, feu, charbon, cargaisons), dernier modèle à réimporter. Mécanicien et chauffeur : lot à part |
| Reprise des trois lots en cours | `out/train/reprise_animations.md`, `out/train/reprise_circulation.md`, `out/zones/06/etude/reprise.md`. **`L_Monde`** : les maillages de l'arche ont changé mais pas leur pose, reposer avec `poser.py 06 --sans-socle` avant de montrer cette carte |
| Bourg minier de Lantern Meadow et 14 lieux : fiches écrites (`lieux.json`, `"relief": true`) | à construire avec le socle |
| Grande arche des Terres rouges (`monde/zones/06_terres_rouges/nature`) | 5 passes dans Unreal, posée dans L_Monde le 28/12, départ au menu, marche de 106 m sous l'arche sans blocage ; reste : genévrier un peu ajouré, falaises voisines encore lisses de forme jusqu'à l'import du nouveau relief |
| Défauts vus en jeu | corrigés et vus en jeu : eau du delta, marche sur l'eau, village sur pilotis, collision des ponts. **Restent** : village en pente au bord du lac (fosses, grand talus gris), rive en dents de scie, dessous de pont et pente des géants encore sombres, magasin enfoui de 5,7 m en Z10, chapelle qui arrête la marche à 9 m, fluidité à remesurer au calme, vues lointaines à reconstruire |

## Nuit du 27 au 28/12 (l'utilisateur dort : « avance au maximum pendant la nuit »)

Ordre, un lot contrôlé et commité avant le suivant ; au moins 4 passes ; rien d'irréversible.
Ajouté ensuite par l'utilisateur : « au pire si tu as terminé implémente des zones. Tu peux télécharger s'il le faut » (cette nuit : licences libres,
sources connues, empreintes contrôlées, `assets/CREDITS.md` à jour).

1. Garden District (M4a) : fait hors d'Unreal, à voir en jeu.
2. Route du fleuve (M5a), Monts de la Brume (M5b, **cascade et chapelle d'abord**, demandé par l'utilisateur), bords du bayou et du Vieux Carré (M6, M7).
3. Visite en direct dans le navigateur avec three.js (`tools/apercu/`), rendu le plus proche possible du jeu, corrections visibles sans recharger.
4. Import unique, incrémental, de tout ce qui est prêt ; sauvegarde de la grande carte juste avant. Les monts n'y entrent que si la cascade et la chapelle
   sont au moins aussi belles qu'avant ; sinon ils attendent l'avis de l'utilisateur.
5. Captures avant / après dans `L_Monde` et sur les cartes à part, défauts corrigés, `perf.py` quand la machine est calme.
6. Zones neuves, une à la fois : **Prairies fleuries (09)** d'abord (compacte, voisine de la route du fleuve et du bayou, chênes déjà faits), un secteur
   autour du chêne aux monarques, hors d'Unreal, par un générateur commun aux futures zones ; importée après les quartiers existants.
7. Au matin : ce qui est fait, ce qui est moins bien, images, commande pour essayer.

État le 28/12 à 3 h :
- **Points 1, 2, 3 et 4 : faits.** Garden District, route du fleuve, village du bayou et Monts de la Brume sont dans `L_Monde`, vus en jeu
  (`out/migration/import/avant_apres.jpg`, `cmp_monts_1.jpg`, `cmp_monts_2.jpg`, `cmp_monde_monts.jpg`). Visite dans le navigateur : `docs/APERCU.md`.
- Corrigé et revu en jeu : eau bleue du bayou, camionnettes enfoncées (fleuve et monts), sous-bois des monts trop noirs, brume de la cascade, écume du
  torrent, deux bleus sur le lac, boucles noires sur la roche. Départs du menu corrigés, **pas encore essayés en jeu**.
- Fluidité dans `L_Monde` (3440x1440) : 42 à 71 images/s ; les plus lentes : monts vus de haut (42), cascade et lac (44).
- Restent, vus dans `L_Monde` : arbres et maisons provisoires à facettes entre les quartiers (lisière du bayou, rive opposée du lac), bord trop net de
  la route du fleuve, paroi derrière la cabane, `SM_fv_sol_loin` inutilisé, deux mannequins gris sur la berge de la ville.
- **Prairies fleuries (09)** : modélisées (12 passes, `docs/NATURE_UNREAL.md`), vues sur la carte d'essai (5 passes) et **posées dans `L_Monde`** (44 à 51 images/s).

État le 28/12 à 6 h (`docs/OUTILS_MONDE.md`, dernières sections) :
- **Campagne de `L_Monde`** : plantes, rochers et bâtiments provisoires remplacés par les maillages des quartiers ; herbe, fleurs et feuilles mortes autour du promeneur (greffon `VCHerbe`) ;
  arbres de fond des monts replantés et détaillés de près ; neige, roche et ombres du relief corrigées ; vues lointaines (2693) refaites. Vu en jeu sur onze vues fixes, 44 à 69 images/s.
- **À faire** : voie ferrée, ponts, wagons et quais encore provisoires, bord net de la route du fleuve, peu de formes de maisons.
- **Forêt des géants (03)** : la clairière des anciens, 11 passes hors d'Unreal, puis posée.

État le 28/12 à 8 h (planches `out/vieux_carre/unreal/perf/{terrain_1,marche_2,nuit_3,pluie_2}/planche.jpg`) :
- **Fait et vu en jeu** : Forêt des géants dans `L_Monde` (39 à 51 images/s), champs de canne et labours, façades des faubourgs variées, routes superposées des monts,
  quatre départs de la grande carte dans le menu, essai de marche (34 points, aucune chute sous le terrain ; les arrêts sont des grilles, un garde-corps, une camionnette, des tombes, le tronc du chêne).
- **Nuit et pluie** : la météo ne marchait pas dans `L_Monde` et la campagne était noire la nuit ; corrigé et vu en jeu (`nuit_3`, `pluie_2`). Nuit en ville non revue depuis.
- **Visite dans le navigateur** : Prairies et Forêt des géants ajoutées, souris refaite (`docs/APERCU.md`). Capture de la souris à essayer dans un vrai navigateur.
- **Défauts vus** : au delta, on entre dans le fleuve et l'eau est un polygone gris à bord net ; au lac des monts, paroi grise trop nette et quais collés dessus, maisons sur des socles de terre à pic ;
  au village du bayou, marcher droit fait tomber à l'eau ; un point du bayou est sous un pont noir ; ombres de la Forêt des géants très noires et talus nus.
- **Non essayés** : voiture, bateaux. Migration des cinq quartiers : voir ci-dessous.

Migration des quartiers, 28/12 au matin (demandée par l'utilisateur : « enchaîne tous les quartiers » ; `docs/STRUCTURE.md`, « Du plan au jeu ») :
- **Fait** : fiches communes des quatre quartiers posés, base `VCMonde`, Garden District, route du fleuve, Monts de la Brume et bayou portés dessus ; un seul module d'import FBX ;
  objets du Vieux Carré au catalogue. Relevés de pose identiques avant et après, hors ce qui bouge ; vues comparées dans chaque carte et dans `L_Monde`, images par seconde à 3 près.
- **Non essayé en jeu après portage** : touches (F, T, H, R, C), sons à l'oreille, voyage vers les Monts depuis la ville, quartier retiré puis reposé en s'éloignant, troncs qui arrêtent le joueur.
- **Retiré exprès** : restes d'un ancien Garden District (maisons, arbres, 12 lampes, troncs invisibles) à plus d'un km du village du bayou.
- **Supprimés le 28/12 avec l'accord de l'utilisateur** : anciens fichiers des quartiers dans `Data/` (30 Mo ; dans l'historique git, sauf les lots des Monts, refaits par leur atelier) et `out/migration/m1` (12 Go).
  Garder `out/migration/m5_fleuve` et `m5_monts` : `tools/import_monde.py` y lit les lots ; à ranger ailleurs avant toute suppression.
- **Reste** : `Data/bayou/objets.json`, à convertir avec les gestes génériques (non jugés) ; prochain import complet (environ 95 min), qui rejoue matières et niveaux avec le module commun.

## Nuit du 26 au 27/12 (l’utilisateur dort : « enchaîne les travaux toute la nuit »)

Dans l’ordre, un lot commité avant le suivant ; au moins 4 passes partout ; aucun téléchargement, aucune arme (la session « armes » s’en charge), pas de production en masse.

1. Essai en jeu des 4 animaux au village du bayou, avec leurs sons (agent lancé).
2. Contrôler et commiter les 10 objets, puis les importer au village avec s’asseoir, porter, ouvrir.
3. Reprendre les points faibles vus en jeu (plumes du héron et de la poule d’abord), mesurer avec `perf.py` quand la machine est calme.
4. S’il reste du temps et qu’Unreal est libre : finir la construction de la grande carte (`python tools/socle.py --unreal`, environ 3 h), lointains compris.
5. Au matin : captures, mesures, défauts, commande pour essayer.

Points 1 et 2 : faits dans la nuit (bêtes et objets en jeu au village, joués par le mode d’essai, pas au clavier ; sons non écoutés, 18 événements sur 77 ; coût non visible à la mesure, 38 à 52 images/s aux trois vues, avec et sans). Point 3 en cours, défauts vus sur les captures :
- Gestes : la caisse portée cache le visage ; en portant ou versant le seau l’autre bras part en arrière ; lanterne et nasse aux bras forcés ; les mains entrent dans la jupe à l’assise.
- Bêtes : museau de l’alligator trop fin (gavial), gueule en deux planches sans dents ni chair ; ailes de la poule et du héron en bandes plates ; collier du chien en tuyau.
- Sons manquants à générer.

Point 3 : corrigé le 27/12 (planches `out/faune/essai_jeu/avant_apres_betes_27_12.png` et `out/modeles/essai_jeu/avant_apres_gestes_27_12.png` ;
restes dans `docs/ANIMAUX.md` et `docs/GESTES.md`) ; les 77 sons ont une prise, non écoutées. Non mesuré de nouveau avec `perf.py`.
Bêtes, suite (27/12) : héron, poule et alligator (modèles CC BY) en jeu au village, au moins 4 passes en jeu chacun, coût GPU inchangé
(`out/faune/essai_jeu/avant_apres_betes_photo.png`). **À vérifier** par l’utilisateur ; restes dans « Modèles téléchargés » de
`docs/ANIMAUX.md` (surtout la silhouette de la poule, trop ronde).

Point 3 mesuré le 27/12 avec `perf.py` : 42 / 38 / 52 images/s aux trois vues du village, comme avant les corrections.
Point 4 : fait (`docs/OUTILS_MONDE.md`, « État dans Unreal »).

Poignets des gestes des objets : corrigés en jeu le 27/12 (nœud `VCBras`, `vc.bras 0` pour l’ancien calcul ; 44 gestes réexportés, 0 refus).
**À vérifier** par l’utilisateur (`out/modeles/essai_jeu/avant_apres_poignets.png`) ; restes dans `docs/GESTES.md` (verser, allumer, pousser, rouler
encore à la borne ; doigts non fermés sur l’objet).

## Essai : animations génériques (lancé le 27/12, demandé par l’utilisateur)

Gestes rangés par famille de prise (fiche de l’objet : famille, points de prise, actions), faits une fois, adaptés à chaque personnage par le jeu ;
un geste propre à un objet peut remplacer celui de la famille. Essai : caisse, seau, chaise sur Camille, Rémy et un passant, puis la carabine à
levier (branchée par la session « Armes »). L’utilisateur juge en images avant toute migration. Doc : `docs/ANIMATIONS_GENERIQUES.md`.
**Essai terminé le 27/12**, éteint sans `vc.generique 1`. **À juger par l’utilisateur** : `out/anim_generique/essai.png` et, face à la voie native
d’Unreal, `out/anim_generique/comparaison.png`.
**Défauts corrigés le 27/12** (planche `out/anim_generique/avant_apres_defauts.png`) : robe et seau/chaise, avant-bras, caisse tenue plus près,
mains noires du passant d’essai ; cou tordu et haut du dos rond, corrigés **aussi dans le jeu actuel** (dos validé par l’utilisateur au village).
Restent : jambes de Rémy (6 cm, bref), mollet au bord de la chaise, col de Camille (petit jour à la nuque, `blender/robe2_haut.py`), jeu non
essayé au clavier, jeu empaqueté, armes (format seul). Carte d’essai rapide : `/Game/Essais/L_EssaiAnim`.
**Extension aux autres objets du village : arrêtée en cours de route par l’utilisateur le 27/12.** Travail partiel non vérifié, hors de `main`, gardé dans la branche
`wip/generique-objets-village`
(`VCInteractions` : `VCGenerique`, `VCInteractionSousSysteme`, `VCGeneriqueUsage.inl` ; `data/anim_generique/` ; ajout `bRemplace` dans
`VCObjets`). Ne pas le mettre dans `main` sans l’avoir compilé et jugé en images.

## 1. Route du fleuve

Carte `/Game/Fleuve/L_RouteFleuve`, greffon `VCFleuve`, voir `docs/FLEUVE.md`. Lieux et personnes inventés.

| Lot | Contenu | État |
|---|---|---|
| F1 | La carte : route, digue, Mississippi, champs de canne, allée de chênes, habitation, sucrerie, cases, cimetière, épicerie, ponton, vie et sons | fait (première version) ; à essayer par l'utilisateur |
| F2 | Départ depuis la berge du Vieux Carré (camionnette, touche E) et retour au même endroit | fait, vérifié par l'essai automatique |
| F3 | Détails, passe 1 : lumière du matin (surexposée), intérieurs de l'habitation (sombres, bleutés, nus) | fait |
| F4 | Détails, passe 2 : herbe et terre moins uniformes, champs vus de haut, rives et eau du Mississippi | fait, comparé aux photos : digue tondue et chemin de coquilles, limon gris-beige, damier de parcelles au loin |
| F5 | Détails, passe 3 : cases (avec gravité, voir `docs/FLEUVE.md`), cimetière, épicerie, objets et vie le long de la route | en partie : cases en cyprès gris, chaudières, intérieurs patinés, réclames de l'épicerie |
| F6 | Passe 4, demandée par l'utilisateur : allée de chênes (modèle propre, maison entière au bout), canne et terre nue vues de la route, intérieurs plus riches, bateau à aubes, brume et couchant, cimetière, ponton et campement | fait, comparé aux photos |
| F7 | Passe 5, demandée par l'utilisateur : canne en rangs sur terre labourée jusqu'à la route, intérieurs refaits (lustres à pampilles, cheminées de marbre, miroirs, rideaux drapés, sièges et tables modelés, portraits, parquet ciré, papiers arrachés), écorce en relief et barbes de mousse, couchant rouge orangé, brume blanche du matin, ponton garni, fossés (lentilles, joncs), saules fournis | fait, comparé aux photos et à la passe 4 (`out/fleuve/avant_apres.jpg`) ; à essayer par l'utilisateur. Reste : salon plus « neuf » que les photos d'abandon, escalier et rampe sommaires, peu de vie visible depuis la route, maison vue du fleuve, à-coups de 100 ms mesurés dans la salle à manger (processeur, GPU stable à 17 ms ; machine occupée par un autre programme, à remesurer au calme) |
| F8 | Deux défauts relevés par l'utilisateur : mousse espagnole lue comme des chiffons blancs, couchant qui teignait tout en orange | fait, vérifié en capture (`out/fleuve/essai35`). Reste : de tout près la mousse fait brins plats ; au couchant la mousse des cyprès de la digue reste claire ; à-coups de la salle à manger toujours pas remesurés (un autre programme occupait le processeur) ; allée non remesurée avec `perf.py` depuis la mousse (+0,6 ms de GPU en 1080p aux captures) ; au couchant, traînées floues autour des arbres de la rive (déjà là avant la correction, `03d_couchant`, `03_digue_soir`) |

Chaque passe : mêmes vues avant et après, comparées à des photos (celles de l'utilisateur, à déposer dans `references/route_fleuve/`, sont les bienvenues), puis montrées à l'utilisateur. D'autres passes s'il reste des écarts.

## 2. Agrandir le Garden District (après les passes de la route du fleuve)

| Lot | Contenu | État |
|---|---|---|
| G1 | Plan de l'agrandissement d'après `references/garden_district/` et `docs/GARDEN.md` : nouveaux îlots, rues, tramway ; taille : doubler la surface (annoncé à l'utilisateur le 26/12, sans objection) | fait le 26/12 : 400 x 146 m, deux rues transversales, tramway et voûte de chênes prolongés (`docs/GARDEN.md`) |
| G2 | Nouveaux manoirs inventés (pas de copie), chênes, grilles, jardins, intérieurs visitables | fait le 26/12 : douze manoirs, trois visitables (salon bleu nuit et bar, salle de bal, salon rose), jardin des Camélias. Reste : neuf maisons aux portes closes, ferronneries de galerie plus simples que sur les photos, pelouses nues au-delà des limites |
| G3 | Vie, sons, contrôle des collisions, fluidité mesurée dans Unreal | fait le 26/12 : temps GPU stable (`docs/GARDEN.md`, « Fluidité »). Reste : à-coups et temps processeur à remesurer au calme ; sons et parcours à essayer par l’utilisateur |

## 3. Zone montagneuse (demandée le 26/12, après le Garden District)

Nouvelle carte `/Game/Montagne/L_Montagne`, « magnifique », puis trois itérations de détails. La Louisiane étant plate, région inventée d'allure appalachienne (crêtes boisées, brumes dans les vallées, torrent, cascade, lac, cabanes), reliée au jeu par un départ comme celui de la route du fleuve. Téléchargements autorisés le 26/12 pour ces travaux s'ils améliorent le rendu (« tu peux télécharger si cela améliore le rendu ») : gratuits, licence libre, sans compte, notés dans `assets/CREDITS.md`.

| Lot | Contenu | État |
|---|---|---|
| M1 | Première version : relief, forêt, eau, chemins, cabanes, départ et retour, heures et temps | fait le 26/12 (`docs/MONTAGNE.md`) ; points faibles à reprendre en M2 |
| M2 | Itération 1 : comparaison aux photos et détails | fait le 26/12 (`docs/MONTAGNE.md`) : torrent, cascade, roche, moulin, chapelle, sol, couleurs. Fluidité passée à 53-55 images/s (objectif 55 non tenu), à reprendre avec les points faibles en M3 |
| M3 | Itération 2 : points faibles listés dans `docs/MONTAGNE.md` | fait le 26/12 : belvédère, sous-bois, cascade, détails, fluidité 59-74 images/s |
| M4 | Itération 3 : points faibles (M4) de `docs/MONTAGNE.md` | fait le 26/12 : imports en attente, torrent, cascade, lointains, sol, cabane, moulin mis au bord de la rivière (seuil, bief, roue) ; mouvement et aller-retour vérifiés ; ce qui reste faible est listé dans `docs/MONTAGNE.md` |
| M5 | Demandé le 26/12 : « après l'itération 3, ajoute des hautes montagnes et un lac bleu / gelé. Tout doit être magnifique. » Étage alpin : sommets enneigés que l'on atteint, lac bleu en partie gelé, dans la même région, à l'heure et au temps du menu | après M4 |

## 3 bis. La grande carte (demandée le 26/12, priorité après la montagne)

« Je veux une grande carte cohérente. Mets de l’eau autour de la carte pour éviter que le joueur puisse sortir » ; « lier les zones créées, se balader sans rechargement » ; « ajoute les zones de transition réalistes ». Plan, transitions et lots C1 à C5 : `docs/CARTE.md`. Carte validée : `out/carte/monde_carte.png`. Les hautes montagnes et le lac gelé (M5) sont construits dans cette grande carte (lot C4).

| Lot | Contenu | État |
|---|---|---|
| C0 | Schéma de la carte présenté à l’utilisateur | **fait** : version 5 validée le 26/12, saisons variées séparées, transitions progressives et crédibles |
| Papier | Zones du sud (16, 17) dans la géographie, fiches des 17 zones, réseau de chemins (`tools/carte_sentiers.py`, environ 235 km hors rues) | fait le 26/12 ; restent les images rendues avec Blender (`docs/CARTE.md`), après M4. En C1, remplacer le Vieux Carré schématique par l’emprise réelle (`out/vieux_carre/city.json`) : sa berge trop courte fait se croiser les rues sur les images |
| C1 à C6 | Voir « Implémentation » dans `docs/CARTE.md` | après M4, **avant la conversion 1920 de la ville** (ordre choisi le 26/12 : « La carte d'abord ») |
| Remise à plat | Un catalogue unique, une fiche par zone, un format de pose et un importeur communs, des ateliers par zone (demandé le 27/12) | **inventaire fait** (`docs/INVENTAIRE.md`) ; **structure prête** le 27/12 : 19 zones rectangulaires, formats, contrôle `python tools/structure.py` ; migration en lots M0 à M8 (`docs/STRUCTURE.md`). Le 27/12 au soir : fiches, catalogue, données et modules partagés migrés (M1a, M2, M3) ; Garden District, fleuve et monts en cours de calage sur la carte ; **un seul import à la fin, pour tout** (décision de l'utilisateur). **Constat du 27/12 : les maillages du bayou (sol, village, ponts) n'ont jamais été posés dans `L_Monde`**, `zones_posees()` de `unreal/scripts/socle.py` n'ayant pas tourné ; à vérifier en image après l'import. Défauts anciens à corriger : deux passants en mannequins gris sur la berge ; `bayou_export.py`, lot `village` vide s'il suit d'autres lots (le lancer seul) ; `commerces_blender.py`, environ 2 000 normales aberrantes sur 2,7 millions ; `CLAUDE.md` et `docs/GARDEN.md` à mettre à jour (`points_de_vue.py`, `gd_socle.py`) |
| C1 Outils | « Oui, lance-le » (26/12) : données du socle, catalogue de modèles, formes provisoires, contrôles (« Exigences du socle » de `docs/CARTE.md`) | `/Game/Monde/L_Monde` **construit** le 27/12 (1120 blocs, 1710 maillages, vues lointaines), mesuré et capturé en jeu ; **à vérifier**. Restent : levée du fleuve disparue dans la copie de la ville, lointains de la ville, mémoire vidéo de la ville (15,8 Go sur 16, avec ou sans la grande carte), formes provisoires (`docs/OUTILS_MONDE.md`) |
| Modèles 3D | Gabarits à fiches (`tools/modele.py`, `docs/MODELES_3DBUILDS.md`, consigne `docs/MODELES_CONSIGNE_HAIKU.md`), véhicules, charrettes et barques refaits avec usure (26/12) ; à faire : essai des 10 tâches par des agents Haiku, essai de `unreal/scripts/modeles.py`, familles manquantes du catalogue | en cours ; essai Haiku du 26/12 : 8/10 du premier coup, 10/10 après deux gabarits corrigés |
| **Secteur d’essai (priorité)** | (26/12) Avant toute production en masse : le village sur pilotis du bayou avec 10 objets (chaise, banc, table, seau, caisse, tonneau, lanterne, nasse, pirogue, porte) et 4 animaux (chien catahoula, poule, grand héron, alligator), animations, sons, interactions ; importé et jouable, puis jugé par l’utilisateur | 4 animaux faits le 26/12 (`docs/ANIMAUX.md`, sons décrits mais pas générés, gestes à animer) ; 10 objets en cours ; socle fini côté outils, Unreal libre ; reste l’import et l’essai en jeu |
| Animaux | (26/12) Les 144 modèles et 99 variantes (`monde/commun/modeles_manquants.json`), avec animations, sons et interactions | après le secteur d’essai |
| Outillage complet | **Priorité** (26/12) : un outil par type d’élément de la carte (`docs/OUTILS_MONDE.md`) | en cours |
| Îles au large | (26/12) Destinations accessibles à terme en barque : relief, villages, points d’intérêt, faune, débarcadères ; limites repoussées au-delà | en cours (papier) |
| Casse | Seulement certains objets (vitres, bouteilles, caisses, tonneaux, clôtures, petits meubles…), les véhicules, les animaux et les adultes (enfants invulnérables) ; réparation après quelques jours. Aucun redécoupage des zones (26/12) | à faire avec le socle |
| Points d’intérêt | 17 hauts lieux, 75 lieux, 501 découvertes, sans histoire, noms en anglais (`docs/POINTS_INTERET.md`, données `monde/zones/*/lieux.json`) | liste faite le 26/12 ; construction aux lots C3 à C5 |
| Îles du large | 8 îles (zone 18) avec 2 hameaux, 3 fermes, 35 points d'intérêt (`monde/commun/iles_large.json`, `tools/carte_iles.py`) | posées sur la carte le 26/12 ; à faire : traversée en barque dans le jeu, modèles (pilotis, phare, batterie, vapeur, tertres), rendus Blender de la carte ; la couche d'îles propre au socle est retirée |
| Villages et fermes | 6 bourgs, 16 hameaux, 88 fermes typés (`monde/zones/*/lieux.json`, `tools/carte_villages.py`, `docs/CARTE.md`) | posés sur la carte le 26/12 ; à faire : modèles propres à chaque style ; noms anglais à répercuter dans la montagne et les volumes 3D du Garden District |
| Faune | Animaux sauvages et domestiques des 17 zones et de la campagne (`docs/FAUNE.md`, profils de zone, `monde/commun/faune_campagne.json`, clé `animaux` de `monde/commun/modeles_manquants.json`) | liste faite le 26/12 ; à faire : squelettes et animations, modèles (accord avant téléchargement), remplacer le ragondin du bayou par le rat musqué (`tools/bayou_plan.py`) |

## 3 ter. Armes et chasse (demandé le 26/12, après le socle et la réunion des zones)

« Je prévois que le personnage principal puisse avoir des armes pour chasser ou tuer tout ce qui marche ou rampe. »

| Lot | Contenu |
|---|---|
| A1 Porter et viser | Roue d’équipement, couteau, carabine à levier, fusil à deux coups, revolver (années 1920), visée, recul, sons, munitions |
| A2 Chasse | Pistes et empreintes, vent et bruit, fuite ou attaque des animaux (ours, alligator, serpent…), blessure, dépouille, vente au comptoir |
| A3 Les gens | On peut blesser et tuer les adultes ; témoins qui fuient et préviennent, police de 1926, recherche, conséquences. **Les enfants ne sont jamais des cibles.** |
| A4 Monde | Armurerie, comptoirs de fourrures, cabanes et affûts dans les points d’intérêt |

Modèles faits le 26/12 (`docs/ARMES.md`, à la demande de l’utilisateur) : 24 armes animées et leurs variantes à graine, en accessoires de jeu (extérieur seul), avec référentiel et descriptions des sons. Gestes des personnages scriptés (`docs/GESTES.md`, 3 024 gestes pour 83 armes ; arc, arbalète, lance-pierre, flèche, fouet, chaîne, faux, rame, pelle et pioche refaits le 27/12, sans essai dans Unreal ; restent des refus du garde-fou sur la pose et le ramassage des autres armes) et essai d'import dans Unreal réussi sur un projet à part. Restent : os `objet` sur le squelette des passants et intégration au jeu, sons à générer et trier, autres armes. Bras : la règle anti-torsion `blender/poignets.py` (27/12, `docs/GESTES_BASE_UNREAL.md`) ne vaut que pour la carabine de Camille ; à porter aux autres scripts de gestes. **Garde-fous** (27/12) : `python tools/controle_animations.py` sur toute animation (`docs/ANIMATIONS_GARDE_FOUS.md`) ; dette connue à résorber ; correcteur `blender/naturel.py` branché dans `gestes_animer.py` (gestes à réexporter, puis `--ecrit-dette` avec l'accord de l'utilisateur) ; restent les limites des IK en jeu et les os d'IK des passants Rocketbox (`os_ik.py`).

## 3 quater. Chutes, blessures et mort en ragdoll (demandé le 27/12)

État relevé le 27/12 : seule Camille a des chutes (animées) ; le ragdoll (`VCPhysique`) est coupé par défaut ; aucune santé, aucun tir, aucune mort.
À faire, chaque étape jugée en images (4 passes) et mesurée avec `perf.py` (1, 4, 8 corps) :

- [ ] santé et dégâts, une seule entrée `Blesser()` ; seuls les acteurs marqués « adulte » ou « animal » sont touchables (**les enfants jamais**) ;
- [ ] Camille : corriger le buste qui se cambre (captures du 23/12, `vieux_carre/unreal/captures/physique`), activer chute et ragdoll, mort ;
- [ ] passants : ragdoll, objets lâchés, puis les autres zones ;
- [ ] chien et alligator, puis les autres bêtes (clips « touche » et « mort » déjà faits, jamais déclenchés) ;
- [ ] brancher chocs, véhicules, attaques d'animaux, armes.

Décisions attendues de l'utilisateur : Camille peut-elle mourir (reprise à un point sûr), sang ou non, durée des corps au sol.

## 4. Anciennes histoires (clos le 28/12)

« Les Dernières Peaux » est l'unique histoire du jeu. Zones et éléments graphiques gardés.

- [x] moteur d'histoires (`VCHistoires`) retiré le 26/12, avec l'entrée « Histoires » du menu, le carnet et l'étape « course » ; menu et cinq zones rouverts sans plantage.
- [x] textes, outils, dialogues écrits et personnages des anciennes histoires supprimés le 28/12.
- [x] dialogue libre (`dialogue/`) passé au cadre d'Abel (1926) ; nom de l'ancienne héroïne retiré du jeu, des scripts et des documents, Rémy joué par défaut (28/12). `dialogue.dll` à recompiler avec les greffons ; voix du joueur à produire.
- [ ] second lot, après accord : assets Unreal qui portent encore son nom (`/Game/Camille`, `MHC_Camille`, `PA_CamillePhysique`, composant « Camille » de `BP_Promeneur`, modèle de robe du catalogue). Rémy dépend de `/Game/Camille` (`ABP_Remy`, `RTG_Manny_Remy`, `IK_Remy`, `IK_Manny_Remy`) : les déplacer avant toute suppression.
