# Carnet de fabrication d'une scène filmée

Demandé par l'utilisateur le 26/12/2026 : noter tout ce qu'on apprend en faisant la scène du cercueil (3.3), pour que les suivantes aillent plus vite.
Deux parties : la **marche à suivre** (à recopier pour chaque scène) et le **carnet** du cercueil, tenu au fur et à mesure, ratés compris.
Ne pas répéter ici ce qui est ailleurs : filmer (`DECOUPAGE.md`), juger (`GRILLE_FILM.md`), fautes et contrôles (`docs/OUTILS_HISTOIRES.md`, « Leçons »), clés (`docs/HISTOIRES.md`).

## Marche à suivre

L'ordre compte : chaque étape évite de refaire la suivante. « Seul » : sans Unreal, donc sans attendre une autre session.

| | Étape | Avec quoi | Fini quand |
|---|---|---|---|
| 1 | Texte anglais et français, validé par l'utilisateur | `scenes/3.3_le_cercueil.md` comme modèle, `verif_royal.py` (seul) | il l'a dit |
| 2 | Découpage : une intention par plan, trois images fortes, la ligne, le resserrement | `DECOUPAGE.md` (seul) | chaque plan a sa raison |
| 3 | Mesures du décor en un seul fichier, lu par les modèles **et** par la scène | `blender/dur/royal_plan.py` (seul) | aucune cote écrite deux fois |
| 4 | Script de la scène : places, plans, gestes, mines | `royal_cercueil.py`, `film.py` (seul) | `verif_histoires.py` et `tri.py --plans` : 0 faute |
| 5 | Trois plans types montrés à l'utilisateur : un visage, un objet, un large | `essai.sh`, `-VCHistoireEtape=…` | il accepte la **forme** |
| 6 | Modèles, avec un aperçu à la distance et sous l'angle du plan | `modeles.sh construire`, puis `importer` | l'aperçu tient le gros plan |
| 7 | Voix anglaises, puis lèvres | `generer_voix.py`, `visages.sh` | `levres.py --controle` : rien à revoir |
| 8 | Têtes MetaHuman de ceux qu'on voit de près | `personnage_mh.sh` (`rig` : accord de l'utilisateur) | un gros plan qui tient |
| 9 | Partie complète, tri, toutes les planches regardées | `essai.sh` | le tri ne signale plus rien d'utile |
| 10 | Relecteur extérieur, plan par plan ; reprendre ce qui est sous 4 | `GRILLE_FILM.md` | tout à 4 ou plus |
| 11 | Autres choix et variantes | `-VCHistoireChoix`, `-VCHistoireSouvenirs` | chaque branche jouée une fois |
| 12 | Plans clés validés par l'utilisateur, puis documentation, commit et push | | il l'a dit |

**Pour aller plus vite**

- Les étapes 1 à 4 se font sans Unreal : les finir pendant qu'une autre session l'occupe.
- Tout ce qui demande Unreal se met en une seule file, en arrière-plan : importer, compiler, lèvres, jouer. Un échec doit arrêter la file.
- Écrire tout le C++ d'un lot **avant** de compiler ; une file déjà lancée compile ce qu'elle trouve sur le disque, même à moitié écrit.
- Refaire une étape de l'histoire, pas la scène : `-VCHistoireEtape=<étape>` et `VC_DELAI=400`.
- Chercher d'abord dans `docs/UNREAL.md` et `Plugins/` : le mouvement des visages et des mains existait déjà, il a failli être réécrit.

**Durées relevées** (26/12, cette machine, sans l'attente des verrous)

| Quoi | Durée |
|---|---|
| partie complète, une trentaine de plans | 8 à 10 min |
| reconstruire le corps du mort dans Blender | 1 min |
| mélanger un visage MetaHuman (`modele`) | 1 min |
| tête MetaHuman entière : rig par Epic, assemblage, cheveux | 5 min (rig seul : 1 min 25) |
| compiler le greffon | 5 min |
| lèvres de 75 répliques | 2 min 30 |
| partie complète, 19 étapes, 107 captures | 9 min |

L'attente d'Unreal, occupé par une autre session, a souvent coûté plus que le travail lui-même.

## Carnet : la scène du cercueil

« À vérifier » : écrit, mais pas encore vu en jeu.

### Mise en scène et caméra
- Première version en jeu libre, refaite en film : la forme n'avait pas été montrée avant (étape 5).
- Première version filmée : deux cadrages qui se répondaient sans fin. Quinze plans franchissaient la ligne sans que personne le voie ; le contrôle les trouve maintenant tout seul.
- La ligne est franchie une seule fois, exprès, sur « Amos Finch ». Dans le script, un drapeau (`BASCULE`) change le côté de tous les visages d'un coup.
- Celui qui parle se tourne vers l'autre (environ aux deux tiers) : le corps resté face au cercueil donnait vingt plans de profil.
- Vider le lieu des passants du quartier (`vider`) : un inconnu se tenait au fond de la moitié des contrechamps.
- Dire où il regarde (action `regarde` du joueur, `yeux()` dans le script) : sans cela, il fixe la caméra. Yeux, tête et buste suivent.
- Les gros plans ont un fond flou (`flou`, posé par `film.visage`) : tout net, on voit d'abord le mur.
- Un visage se vise par sa tête (`tete:<acteur>`), jamais par les pieds plus une hauteur.
- Mouvements, mise au point, caméra portée, image de film : **à vérifier**.

### Lumière
- Une lampe tenue brûle le visage de celle qui la porte : lueur faible à la main, vraie lumière à 45 cm.
- Le maillage d'une lampe cache sa propre flamme : `sans_ombre`.
- **Trop de lumière est la faute la plus chère** (royal5) : douze captures brûlées signalées, et presque tous les visages lavés sans l'être assez pour le tri. Lampe à la main 15 candelas, au sol 34, appoint 7, lunes 38 : la nuit ressemblait à un plateau de télévision. Divisé par trois partout. Partir de : main 5, sol 11, appoint 0,6 à 2,6, lunes 7 à 16.
- Une peau brûlée ment sur tout le reste : Léontine paraissait blanche, la chemise de Jack semblait avoir disparu. Régler la lumière **avant** de juger un visage.
- `expo` d'un plan agit maintenant comme la vitesse d'une vraie caméra (halos compris). L'ancien moyen, un gain de couleur, reste pour les conversations de rue.

### Visages et lèvres
- Les lèvres viennent de la voix anglaise, calculées ici par l'outil d'Epic livré avec le moteur. Elles suivent la voix : la changer, c'est relancer `visages.sh`.
- Héros et têtes greffées : toutes les courbes. Autres passants : seize canaux.
- Les expressions restent faibles (0,3 à 0,6) : ces gens cachent ce qu'ils ressentent.
- Tête MetaHuman posée sur le corps d'un passant : yeux sur yeux, l'ancienne tête cachée, clignements et petits mouvements des yeux. Un col haut cache le raccord. **À vérifier.**
- Cheveux gris : le réglage `WhiteAmount` de la matière des mèches ; pas les cils, et les sourcils à moitié. Une tête pèse environ 670 Mo sur le disque.
- Choisir le visage **avant** de l'envoyer au rig : rendre côte à côte les mélanges dans Blender, avec leur peau (dix secondes, `out/vieux_carre/mh/cache`). Fait après coup pour Léontine : premier mélange (Lani et Sook-ja) sans rapport avec une vieille gardienne créole ; repris avec Asha, Sook-ja et Grace.
- Les mesures de lèvres d'une réplique d'un ou deux mots ne veulent rien dire (retard de ±267 ms : le bord de la recherche). Regarder plutôt les longues.

- **Montrer le visage avant de le fabriquer** : la scène a été réglée sur un visage provisoire de 30 ans pour un héros de 50 ; cadre, lumière et lèvres seront à revoir. Ordre à suivre : portrait (`portraits.py`), accord de l'utilisateur, fabrication, puis réglage des plans.
- Ce qui vieillit bien : relief et creux d'une peau âgée sur une peau plus claire, gris aux tempes et non partout, poils courts en vrais brins. Ce qui embellit : arcade moins lourde, front moins haut, peau moins rouge.

### Mains
- **Une main absente se mesure** : le journal de l'essai écrit `[mains]` (distance des doigts au but, de l'épaule au but, poids, corps visible). Bras de Jack : 75 cm de l'épaule au bout des doigts. Au-delà, la main s'arrête en route, sans erreur. Deux essais perdus à soupçonner le dessin alors qu'il était trop loin.
- **Donner un outil** : une main vide devant une vis reste molle. Un tournevis posé dans la vis et la main sur son manche rond : pas besoin d'animer les doigts ni de faire tourner l'objet.
- **Corps qui disparaît de près** : la boîte qui sert au moteur à savoir s'il faut dessiner le corps était trop petite. Cadre serré : épaules nues ; bras tendu : pas de main. Agrandie trois fois pendant les films. Croire l'image, pas l'explication la plus simple : royal5 l'avait déjà montré, mis sur le compte de la lumière.
- Le bras atteint 60 cm environ depuis l'épaule. On place donc d'abord le héros, puis la caméra. Un pas de côté se fait pendant la coupe.
- Une capture se fait maintenant quand la main arrive (`mains`) : avant, le tri ne montrait que le début du plan, sans main.
- La caméra se met du côté opposé au bras, sinon il traverse l'image.
- Action `mains` : visser, prendre une brique, tirer, lever un couvercle. **À vérifier.**
- Pas fait : sa main qui retire le gant et lève le bras du mort, Léontine qui tient la lampe autrement que par une pose empruntée.

### Modèles
- Un objet filmé de l'intérieur se regarde aussi de l'intérieur : on voyait l'herbe à travers le cercueil.
- Ce qui se cache, se pose ou s'incline est un modèle à part, construit à sa place dans le repère du décor : la scène n'a qu'à le déplacer.
- Un import peut dire « réussi » sans rien importer ; `modeles.sh` contrôle le journal.
- **Un passant de la foule ne tient pas le gros plan** : grosses facettes, veste et chemise d'une seule pièce. Ne pas le repeindre : le lisser (`Mort._lisser`, soudé puis subdivisé), relever un moule du buste (`_Buste`), y poser de vraies pièces de tissu (`_vetir` : chemise, col, pans, revers, bouton) et abaisser l'ancien devant dessous (`_rentrer`).
- **Regarder chaque modèle sous les cadres mêmes de la scène avant d'importer** : `royal_corps.py -- monter`, puis `-- voir cravate gant_noir…` (une dizaine de secondes par plan). Le tableau `PLANS` recopie les caméras de l'histoire ; le tenir à jour avec elle.
- **Couleurs à la lampe** : un bleu de costume dont le bleu dépasse à peine le double du rouge (sRGB ,068 ,080 ,124) reste sombre, au-delà il devient vif ; un blanc se peint vers ,66 et non ,80, sinon les plis brûlent.
- **Ce qui recouvre dépend de ce qui est dessous** : linge, cravate et corps se reconstruisent et s'importent ensemble, sinon le visage perce le linge. Par sûreté, les traits cachés sont aussi reculés de quelques millimètres (`_effacer_visage`).
- **Un objet doit se lire en une seconde depuis sa caméra** : le long gant couché sous le bras ne disait rien ; plié autour de l'arme, les doigts dessus et la crosse dehors, au creux du bras, il se comprend.
- Un papier filmé à trente centimètres : texture de 1024 x 2048, capitales d'au moins 1,6 mm, imprimé et écriture à la main de deux encres ; le texte est celui de la scène, pas des lettres au hasard.

### Son
- Bruitages fabriqués ici, sans import : une fiche (`tools/histoires/sons_<id>.json`), trois essais par son, le plus net gardé (`sons_scene.py`). Vis, brique, bois qui glisse, tissu, gant, souffle.
- La fanfare joue faux par `ton` : chaque instrument décalé de 3 à 6 %.
- Personne ne les a encore écoutés : le tri mesure, il n'entend pas.

### Texte et jeu
- L'anglais s'écrit d'abord, le français suit. Personne dont c'est la langue ne l'a relu.
- Chaque réplique a une indication de jeu ; sans elle, la voix est plate.

### Essais

| Partie | Ce qu'elle a montré |
|---|---|
| royal1 | premier déroulé, en jeu libre |
| royal2 | le bon personnage et le décor importé |
| royal3 | reprise après le couvercle |
| royal4 | première version filmée, 87 captures, 21 signalées par le tri : visages coupés ou brûlés, cercueil noir |
| royal5 | nouveau découpage, lèvres, mains, tête de Léontine, 107 captures : surexposée, buste du mort déchiré, un passant au fond |
| royal6 | lumière divisée par trois, passants écartés, Jack de trois quarts : la nuit tient ; chemise et mains absentes de près. Arrêtée à 400 s (`VC_DELAI`) : la scène entière en demande 700 |
| royal7 | 127 captures, 5 signalées, de bout en bout en 9 min : corps, regards, flou et nuit tiennent. Cheveux de Léontine tombés dans la nuque (liaison enregistrée incomplète quand « importer » suit « assembler » dans la même séance : séance à part, `personnage_mh.sh` le fait) ; mains hors de portée ; bouche coupée quand Jack baisse la tête (la caméra vise maintenant le milieu du visage) ; plantes du mur trop vertes et facettées, évitées par une caméra plus basse |
