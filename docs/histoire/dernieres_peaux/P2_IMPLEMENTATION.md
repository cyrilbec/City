# P2 « Les lignes » : spécification technique et découpage en lots

Pour les agents qui construisent `dp.p.2`. **Les données de `monde/histoire/dernieres_peaux/` font foi** : ce document ne les recopie
pas, il dit comment les lire et dans quel ordre construire. En cas d'écart, les données ont raison ; un trou se note
(`reg.questions`), personne n'invente. Aucun choix narratif n'est pris ici ; les choix **techniques** faits ici sont marqués [T] et peuvent être changés.

À lire avant tout lot : `CLAUDE.md`, `monde/histoire/LISEZMOI.md`, les fichiers cités par le lot.
Lecture résolue d'un fichier : `python tools/histoire_texte.py resolu <id>`.
Fichiers de P2 : `recit/dp.p/dp.p.2*/` (26 nœuds), `fiches/` (`perso.abel`, `perso.toby_harlan`, `perso.virgil_sligh`, `perso.orrin_sligh`,
`perso.dewey_sligh`, `lieu.refuge`, `lieu.lac_gele`, `lieu.z01_pins_couches`, `lieu.rail_glaciere`, `lieu.z01_scie_glace`, `lieu.cabane_abel`,
`objet.*`, `sys.mains`, `sys.piste_pieges`, `sys.sauvegarde`, `ihm.choix_parole`, `ihm.phrase`, `son.p`, `da.p`).

## Ce qui a été construit autrement (29/12/2026, version grise)

Ces choix [T] remplacent ceux des sections suivantes ; le mode d'emploi est dans `docs/UNREAL.md`, « Histoire ».
- **Données** : un seul fichier, `Data/histoire/partie.json`, écrit par `tools/histoire_export.py` (ignoré par git). Ce que le récit ne dit pas
  (couleurs grises, points, gestes, invites) est dans `data/histoire/construction.json`.
- **Moteur** : `FVCHMoteur` (C++ pur) ne voit le monde que par `IVCHMonde`. Deux mondes : le factice des tests, et `UVCHistoireJeu` dans Unreal. Le même pilote
  (`FVCHPilote`) joue les mêmes scénarios dans les deux, écrits par `tools/histoire_essais/scenarios.py`.
- **Déplacement des acteurs** : cinématique, calculé dans le cœur, posé au sol par un rayon. Pas de maillage de navigation.
- **Sauvegarde** : JSON, `Saved/Histoire/partie.json`, écrite au début de chaque étape. Tomber recharge la dernière.
- **Relief** : `tools/p2_relief.py` part des blocs de la grande carte et y taille une banquette. Altitudes retenues (m) : cour 893,5 ; pièges 1 à 10 :
  866, 849, 860, 856,2, 848, 870, 861, 855, 849, 847 ; creux 856 ; halte 861 ; avancée 847 ; glace 840. Le contour du récit et le lac de la grande carte ne
  coïncident pas : c'est à reprendre avec le relief de `L_Monde` (lot F10).
- **P1** a son lot (L5a) dans la même carte.

## 0. Ce que le code offre aujourd'hui (vérifié à la lecture)

- `unreal/VieuxCarre` n'a **pas de dossier `Source`** : tout le C++ est dans `Plugins/`. Un greffon neuf oblige à compiler la cible
  `VieuxCarreEditor`, éditeur fermé (`docs/UNREAL.md`). Unreal 5.9. `Content/` est hors dépôt (présent dans la copie principale seulement).
- Aucun `USaveGame`, aucun système de tir, de chute jouable, de PNJ scénarisé ni de sauvegarde dans les greffons actuels.
- Réutilisables :
  - `VCMonde` : `VCOutils` (`Json`, `Texte`, `Nombre`, `Ue`), `UVCQuartierSousSysteme` (`Sol`, `Clip`, `Jouer`, `Son`, `Sonner`, `ReglerHeure`, vues d'essai).
  - `VCInteractions` : `UVCGesteAnim::Jouer` (fondu, vitesse, départ), `VCBras` (IK des mains) ; touches liées en C++ par `BindKey`.
  - `VCDialogue` : `FVCLevres::Parler` (lèvres sur une prise wav), `VCScene` (caméra `ACineCameraActor`, regards). **`VCRecit` n'est pas
    réutilisé comme moteur** [T] : ses nœuds ont des conditions par étiquettes et un délai, pas de signal ni de priorité ; sa fenêtre est privée.
    Ne pas utiliser le dialogue libre par modèle de langage (`dialogue/`).
  - `VCPhysique` (`Tomber`, coupé par défaut), `VCSons` (pas), `VCMeteo` (`Regle`, `ChoisirNom`), `VCBayou` `UVCEnvolSousSysteme` (volées, base des corbeaux).
  - Armes : `docs/ARMES.md`, `out/armes/SK_arme_*.glb` (copie principale) ; gestes d'arme à partir d'Epic : `docs/GESTES_BASE_UNREAL.md` (pilote, pas en jeu).
  - Joueur : `BP_Promeneur`, corps joué par Rémy en attendant Abel (`VCPersonnage.cpp`, `vc.personnage 1`) ; allures 0,9 à 5,2 m/s posées par
    le Blueprint (`unreal/scripts/deplacement.py`) ; `bLent` pour la marche lente.
- Ancien moteur `VCHistoires` (`git show 0c80676~1:unreal/VieuxCarre/Plugins/VCHistoires/...`, lecture seule, **ne pas le reprendre**).
  Idées à garder : une façade entre logique et monde (`FVCJeu`), un registre de types de gestionnaires, un pilote d'essai scripté qui marche,
  capture et journalise, une reprise par étape. À ne pas reprendre : cible et boussole, passage d'objectif, format de données par objectif.

## 1. Export des données

- Lot L1 crée `tools/histoire_export.py`, qui appelle `histoire.charger("dernieres_peaux")` (même résolution que
  `python tools/histoire_texte.py resolu tout --sortie DIR`) et écrit dans `unreal/VieuxCarre/Data/histoire/` **la même arborescence**
  (`recit/`, `fiches/`, `registres/`), plus `manifeste.json` (empreinte des sources, liste des fichiers, repère carte -> Unreal).
- [T] Exportés : `dp.json`, `recit/dp.p/`, les fiches citées ci-dessus, `reg.variables`, `reg.personnages`, `reg.lieux`, `reg.objets`, `reg.savoirs`, `reg.production`.
  Pas les registres d'auteur (questions, lots, budget).
- Le dossier est engendré : l'ajouter à `.gitignore` comme `Data/secteurs/`. Il est déjà dans le paquet (`DirectoriesToAlwaysStageAsUFS=../Data`).
- L'export **échoue** (code 1) si : `histoire_controle.py` échoue ; `h.noms.defauts` non vide ou un `⟦` dans la sortie ; une sorte de signal,
  une clé de condition, une clé d'effet, une `entree.action` ou un `entree.mode` inconnus du moteur (liste en 2.3) ; un point, contour, état, réplique,
  choix, geste ou nœud visé qui n'existe pas ; une `anim` ou `production` absente de `reg.production`.
- Les identifiants ne s'affichent jamais ; seul le texte résolu (`texte`) va à l'écran.

## 2. Moteur : greffon `Plugins/VCHistoire`

Module `Runtime`, dépend de `VCMonde`, `VCInteractions`, `VCSons`, `VCMeteo`, `VCDialogue` (lèvres). Inactif tant qu'une partie n'est pas lancée.

### 2.1 Classes à créer (dans `Source/VCHistoire/`)

| Classe | Rôle |
|---|---|
| `FVCHArbre` | charge `Data/histoire/`, typé ; erreurs explicites au chargement |
| `FVCHSignal`, `FVCHCondition`, `FVCHEffet` | arbres analysés une fois, évalués sans JSON |
| `FVCHEtat` | variables, morts, savoirs, nœuds faits, objets (état, porteur), drapeaux locaux |
| `IVCHMonde` | façade : positions, zones, visée, événements, actions sur les acteurs ; une version factice pour les tests |
| `FVCHQuete` | étapes, `pas`, variantes, reprises, issues |
| `FVCHScript` | `declencheurs` / `regles` de `dp.p.2.e5.m1` |
| `FVCHAutomate` | un par acteur des `dp.p.2.e4.m2` et `dp.p.2.e5.m2` |
| `FVCHParole` | paroles, répliques, choix, délais |
| `FVCHSequence` | `dp.p.2.e3.m3`, `dp.p.2.e6.m2` : plans, `appareil`, `repere`, `marques` |
| `FVCHGestes` | gestes à `entree`, invite, maintien |
| `FVCHPieges`, `FVCHTraces` | ligne de pièges, traces à âges |
| `UVCHistoireSousSysteme` (`UTickableWorldSubsystem`) | implémente `IVCHMonde`, fait tourner l'ordre 2.5 |
| `AVCHActeur`, `AVCHTraineau`, `AVCHObjet` | PNJ, traîneau, objets à prendre |
| `FVCHJoueur` | commandes, vitesses, visée, tir, coup, prise, chute |
| `UVCHSauvegarde` (`USaveGame`) | partie unique |
| `SVCHEcran` | choix, phrase, invite, fondu, pause |
| `VCHTests.cpp`, `VCHEssai.cpp` | tests d'automatisation ; pilote scripté `-VCHistoireEssai=<scénario>` |

### 2.2 Conditions et effets (tous ceux que P2 utilise)

Conditions : `{var, op "="}`, `{var, op "dans"}` (valeur = liste), `vivant`, `mort`, `fait`, `pas_fait`, `sait {qui, quoi}`, `tous`, `un`, `non`.
Une variable jamais écrite vaut son défaut (`reg.variables`) ; les conditions se lisent à l'instant où elles sont évaluées (variante d'étape : à l'entrée de l'étape ;
`si` d'un plan ou d'une marque : au début de la séquence ; `si` d'une réplique ou d'un geste : à chaque image).

Effets (chacun avec `si` facultatif) : `ecrit` (pose la valeur) ; `ajoute` + `de` (additionne ; `quoi` pour le ballot, absent de P2 sauf `pays.morts_connues`) ;
`tue` (marque la mort, arrête l'automate, laisse le corps ; sans effet si déjà mort) ; `apprend {qui, quoi}` (ensemble, idempotent) ;
`objet` + `etat` + `chez` (`null` = posé dans le monde à l'endroit courant).

### 2.3 Signaux : liste complète et sémantique [T]

Deux natures. **Niveau** : vrai tant que le fait dure. **Événement** : vrai pendant la seule image où il se produit. Dans un `tous`, un événement
combiné à des niveaux est vrai à l'image de l'événement si les niveaux le sont alors. `inverse: true` nie (réservé aux niveaux).
Toute distance est horizontale (x, y de la carte). Un acteur mort, absent ou retiré rend faux tout signal de position qui le vise.

| Sorte | Champs | Nature | Sémantique exacte |
|---|---|---|---|
| `distance` | `qui`, `op` `<` ou `>`, `m`, `cible` ou `point` | niveau | distance entre les centres des deux capsules, ou jusqu'au point de `niveau.points` (de toute étape de P2 ; `traineau` suit le traîneau) |
| `arrivee` (signal) | `point`, `m` | niveau | Abel à `m` mètres au plus du point |
| `arrivee` (déclencheur d'étape) | `lieu`, `rayon_m` | niveau | point du lieu lu dans `monde/zones/01_hautes_montagnes/lieux.json` ; `lac_gele` n'y a pas de point : pour `dp.p.2.e5`, utiliser le signal `d_vue` (distance à Virgil < 250 m) |
| `zone` | `qui`, `zone` | niveau | position dans le polygone `niveau.contours` (`lac`) |
| `arme_levee` | `qui`, `cible`, `m` | niveau | arme épaulée (visée tenue), axe à moins de 5° du buste de la cible, cible à moins de `m`, rien d'opaque entre |
| `tir` | `qui`, `cible` facultative | événement | un coup part (un clic à vide n'en est pas un) ; avec `cible` : la balle l'a touché. « Sans toucher personne » = l'automate le voit parce que les passages sur `mort` passent avant (`regles_communes`) |
| `coup` | `qui`, `cible` | événement | le coup porte (portée du geste, devant soi) |
| `geste` | `qui`, `geste` | événement | `appui` : à l'acceptation de l'appui (la prise réussit toujours, effets à cet instant, animation ensuite) ; `maintien` : au bout de 1,2 s ; `maintien_relache` : au relâcher réussi ; `continu` : au début |
| `choix` | `choix` | événement | choix pris par le joueur, réalisé par son geste, ou pris par défaut |
| `replique` | `replique` | niveau verrouillé | vrai dès que la réplique a été dite en entier, jusqu'à la fin de la scène |
| `etat` | `qui`, `etat` | niveau | l'automate de `qui` est dans cet état (valeurs du début de l'image) |
| `mort` | `qui` | niveau verrouillé | `qui` est mort (la reprise d'une tentative le défait) |
| `attente` | `s` | niveau | passage d'automate : depuis l'entrée dans l'état courant ; `declencheurs` de `e5.m1` (`d_recul`) : depuis `d_vue`. Le temps s'arrête en pause |
| `issue` | `issues` | niveau | la plus haute issue atteinte (ordre `reglages.ordre_issues`) est dans la liste |
| `partis` | aucun | niveau | chaque frère vivant est dans l'état `parti` (`reglages.partis`) |
| `drapeau` | `drapeau` | niveau | drapeau local posé par `pas.pose` (`arme_a_l_entree`) ; jamais sauvegardé, effacé à la reprise |
| `regard` | `qui`, `point` | niveau | axe de la caméra à moins de 10° du point pendant 0,5 s |
| `fin_de` | `noeud` | niveau verrouillé | nœud marqué fait ; `dp.p.1` n'a pas de fichier : la sauvegarde de départ le marque fait |
| `un`, `tous` | `de` | selon les fils | ou, et |

**Ajouts de P1** (29/12), valables pour toute l'histoire :

| Champ | Où | Sémantique |
|---|---|---|
| `fois` | signal `geste` | niveau verrouillé : le geste a été réussi au moins ce nombre de fois dans la quête (sans `fois` : événement) |
| `debut_de_partie` | déclencheur d'étape | partie neuve |
| `fois_max`, `apres` | geste | ne se propose plus après n réussites ; ne se propose que si le geste `apres` a été réussi une fois de plus que lui, et réciproquement l'autre attend |
| `montre` | geste | affiche le `texte` de l'objet tant que la touche est tenue (`ihm.lettre`) |
| `joue`, `tait` | `pas` | commence ou reprend un son là où il s'était arrêté ; l'arrête |
| `agit` | état d'automate | `reste`, `va` (`point`, `vitesse_m_s`), `suit` (`cible`, `distance_m`) ; `regarde` ; `ouvre` (porte) |
| `pas` `fin` | étape | l'étape finit quand son pas `fin` est fait |
| `drapeau`, `replique`, `etat` en P1 | | valables jusqu'à la fin de la quête |

Actions et modes neufs : `frapper` en `maintien_relache`, `marcher` en `maintien`, `poser_*` en `appui`.

Les champs `sorte` des `declencheurs` de `e5.m1` (`entree_scene`, `distance`, `degat`...) sont des libellés : **seul `signal` est évalué**.

### 2.4 Points que les données ne structurent pas (à coder ainsi [T], sans rien ajouter au récit)

| Donnée | Manque | Traduction |
|---|---|---|
| `r_parle` | « Virgil debout et pas en fuite » en prose | seulement si l'état de Virgil est `tire`, `guette` ou `couvert` |
| `r_emporte` | « si le fusil est encore dans ses mains » en prose | `objet.fusil_sligh` chez `abel` |
| choix à `geste`, sans signal | déclencheur en prose | `c_descendre`, `c_descendre_2`, `c_descendre_3` : Abel entre dans `lac` ; `c_baisse_geste` : il n'épaule plus ; `c_rien` : le `defaut` après `delai_s` ; `c_avance` : Abel s'est rapproché de 1 m de Virgil après la réplique ; `c_gardez_rive` : l'issue `laisse` devient active pendant que `douze_rive` est ouverte |
| `defaut` | peut nommer un choix (`c_rien`) et non une réplique | suivre le `vers` de ce choix |
| `choix.signal` | drapeau | filtre d'affichage : le choix n'existe que si le signal est vrai (jamais plus de 3 lignes à l'écran) |
| `gestes[].signal`, `gestes[].si` (`e5.m4`) | | condition de disponibilité du geste (`jeter`, `prise`) |
| `paroles[].quand` | prose ; `pas.paroles` n'en couvre qu'une partie | table ci-dessous ; `une_fois` respecté |
| `repliques[].anim` de `e3.m2` (`t1`, `a3_piege`) | texte libre | `anim_toby_sursaut`, `anim_abel_essaie_piege` |
| `dp.p.2.e1.pas.equiper` | « Abel s'arrête à la porte » | blocage à la porte tant que carabine et raquettes ne sont pas prises |

| Parole | Événement |
|---|---|
| `pas_mon_noeud` | geste `regarder_noeud`, ou `pas.piege_1` s'il n'a pas regardé |
| `compte_une`, `compte_deux` | première puis deuxième bête relevée |
| `trace_croute`, `pays` | gestes `lire_piste`, `souffler` |
| `trace_vieille`, `pas_a_moi`, `louvetier` | gestes `lire_bottes`, `lire_creux`, `recouvrir` |
| `trace_fraiche`, puis `trois`, `les_sligh` | geste `lire_traces` |
| `dix_jours` | neuvième piège (`pas.neuvieme`) |
| `patin` | première fois que `son_patin_grince` est audible (`pas.patin`) |

### 2.5 Ordre d'évaluation à chaque image [T]

1. Entrées du joueur (gestes, visée, tir, coup, choix).
2. Monde : positions, zones, visées, ligne de vue ; photo des états d'automates.
3. Résolution des tirs et des coups : morts d'abord, puis mises à terre, chute d'Abel.
4. Chute d'Abel : si elle a eu lieu, fondu, reprise, rien d'autre n'est appliqué.
5. Script : `declencheurs` évalués, `regles` appliquées dans l'ordre du fichier ; effets immédiats ; issue = max(issue, `regle.issue`).
6. Automates, ordre fixe Virgil, Orrin, Dewey, Toby : au plus **un** passage par acteur et par image, le premier vrai dans l'ordre du fichier ;
   les `etat` lisent la photo de l'étape 2 (un changement se voit à l'image suivante). Mort : automate arrêté. Passage absent : rien.
7. Paroles et choix : répliques à `signal` d'abord ; un choix fait l'emporte sur `vers` ; délai, `defaut`, `vers`.
8. `pas` de l'étape : dans l'ordre, un `pas` ne se fait qu'une fois ; un `pas` non fait n'empêche pas un suivant dont le signal est vrai, sauf `equiper`.
9. Fin d'étape : à `partis` (e5), issue la plus haute, ses `effets` appliqués **une fois** ; nœud marqué fait ; sauvegarde.
10. Acteurs, son, interface.

Les morts restent définitives dès qu'elles arrivent, sauf chute d'Abel dans la même tentative. L'issue ne descend jamais. Dans `dp.p.2`
(niveau quête), `issues` et `variantes` (dont `toby_tue`) s'appliquent à tout moment après le début.

### 2.6 Étapes, variables, automates, dialogues

- Une étape démarre quand son `declencheur` est vrai ; son `reprise` (prose) devient un point et un état de reprise codés en `Data/histoire/reprises.json`,
  produit par L8 depuis les positions de `niveau` [T].
- `dp.p.2.e5` : la scène n'existe qu'après la rencontre sous les pins ou la mort de Toby (`garde_fous`) ; avant, pas de traîneau ni de frères.
- Variables : `reg.variables` ; écrites par P2 `p2_sligh`, `p2_peaux_reprises`, `camp.soir_de_violence`, `violence.premiere_faite`,
  `pays.morts_connues`, `pays.hautes_montagnes` ; `camp.siffle`, `pays.ferme`, `n1_lignes` sont chargées mais sans camp en P2.
- Automates de `e4.m2` : Toby accompagne ; réapparition à 20 m hors champ (`regles_communes`). Celui de `e5.m2` le remplace à `pas.vue`.
- Réglages : lire `reglages` de `e5.m1`, `e5.m2`, `sys.mains`, `sys.piste_pieges` ; **aucune constante recopiée dans le C++**.
- Séquences : caméra `ACineCameraActor` à `appareil` (`pos`, `vise` dans `repere`, `focale_mm`, `mouvement`, `pos_fin`, `vise_fin`) ; plans filtrés par `si`,
  durées `durees_par_issue` ; un plan qui porte un choix attend le choix (6 s) ; `reprise_main` rend la main ; aucune coupe entre `e3.m1` et le premier plan ;
  la séquence ne s'interrompt pas, mais la mort de Toby l'empêche (`pas.retourne`).

Actions de `entree.action` (toutes) : `marcher`, `prendre`, `poser`, `regarder`, `frapper`, `tirer`. Modes : `appui`, `maintien`, `maintien_relache`, `continu`. `marcher` et `continu` n'affichent pas d'invite : le geste se fait en se déplaçant [T].

### 2.7 Pièges et traces

- `niveau.pieges` de `dp.p.2.e1` (10 pièges : `n`, `xy`, `etat`, `prise`, `niche`) ; règles et réglages de `sys.piste_pieges` (chance 0,33, 300 m, camp : hors P2).
- Graine fixe par partie pour le tirage (« même partie, même résultat »). État des pièges et bêtes à la ceinture sauvegardés.
- Traces d'histoire posées à la main, jamais effacées ; trois aspects (bord effrité, croûté, sous croûte) ; les traces du joueur (`fx_traces_neige`) s'ajoutent.

### 2.8 Tir, coup, prise, chute

- Carabine et fusil : valeurs `sys.mains.reglages.armes`. Rayon depuis la caméra, dispersion selon immobile, en marchant, essoufflé ; une balle qui touche tue, aucun sang,
  aucun réticule hors visée, aucun compteur ; 6 coups, 14 en poche, recharge une à une ; vide : claquement.
- Coup (crosse, 1,8 m) : à terre ; second coup à terre : mort (`sys.mains.un_coup`).
- Prise : disponible à 2 m d'un homme qui tient en joue ou recharge ; réussit toujours, `duree_prise_s`, le juron passe pendant le geste.
- Chute d'Abel : seulement sous `d_abel_tombe` (balle de Virgil, coup de gaffe) : `anim_abel_tombe`, fondu au blanc 2 s, reprise.
- Riposte de Virgil : 1,5 s après le signal ; touche seulement si Abel n'a ni tiré ni bougé (« bougé » : plus de 0,5 m [T]), sinon impact dans la glace.
- Gaffe : élan de 2 s sans reprise, non interrompu par une arme levée ; à l'échéance, chute si Abel est à moins de 3 m.
- Toby ne tire qu'en `tire_manque` (trop haut). Aucun PNJ ne tue un PNJ.
- « Viser » et « frapper » ne répondent pas dans les cas `sys.mains.jamais` (aucun dans P2, mais le prévoir).
- Découpe d'eau : `rayon_decoupe_m`, Abel s'arrête au bord (mur invisible cylindrique) ; les frères la contournent (chemin posé à la main).

### 2.9 Déplacement

- Raquettes 2,0 m/s (course 3,0) ; neige sans raquettes 0,65 (1,0) ; glace 1,2, pas de course ; montée : 6 s sans courir (`souffler`).
- Traîneau 1,1 m/s par à-coups (moyenne 0,3 avec haltes) ; frères sans traîneau 2,0 m/s ; Toby à l'allure d'Abel, jamais plus vite.
- [T] La vitesse imposée se fait en ajoutant une variable à `BP_Promeneur` par `unreal/scripts/deplacement.py` (étape neuve), lue par `MajAllure` ;
  à confirmer au lot L0 (autre voie : écraser `MaxWalkSpeed` après le Blueprint). Hors histoire, rien ne change.

### 2.10 Sauvegarde

`sys.sauvegarde` : une ligne par partie dans `Saved/Histoire/` ; variables `sauvegardee`, morts, savoirs, nœuds faits, objets (état, porteur), place d'Abel,
pièges et ceinture. Quand : fin d'étape, point de reprise, camp (hors P2) ; jamais au milieu d'un moment violent ; `e5` : une fois, à la sortie.
Aucun pictogramme. Départ : règle `depart_p2` (heure, temps, place, tenue, objets), seul état de départ tant que P1 n'est pas écrite.
Heure et vent suivent l'étape (`heures_p2`) par `ReglerHeure` et `VCMeteo`.

### 2.11 Interface et commandes

- Commandes : `sys.mains.reglages.commandes` ; dans le secteur de P2 et partie lancée, elles passent avant E, R, F, T des quartiers. L0 relève tous les `BindKey`
  et `WasInputKeyJustPressed` et désactive ce qui gêne.
- Choix : `ihm.choix_parole` (en bas à gauche, silence « — », délai désactivable dans `VCReglages`). Phrase et invite : `ihm.phrase`
  (textes dont `Pas les mains vides.` ; `se_demander` T immobile, 4 s ; icône de touche une fois par geste neuf, jamais pour la prise d'arme).
  Pause : phrase et chapitre. Fondu de chute : `ihm_fondu_chute`.
- Interdits : marqueur, boussole, barre, jauge, compteur, journal d'objectifs, noms d'identifiants. Poser `vc.carte.boussole 0` et `vc.carte.noms 0` en partie.
- Sous-titres : hors de `ihm.*` [T] : option désactivée par défaut jusqu'à décision (voir 7) ; nécessaire à la version grise sans voix.

### 2.12 Son

`son.p` (ambiances par lieu, signaux avec portées, aucune musique) ; air sifflé `mus_air_siffle` (Q39). Sons par synthèse
(`tools/synthese_sons.py`, `tools/montagne_sons.py`), WAV 48 kHz, joués par `Sonner` ; pas par `VCSons` avec les surfaces neige, glace, aiguilles.

## 3. Décor

- Coordonnées : mètres de la carte (x est, y nord) -> Unreal par `out/carte/socle/manifeste.json` `repere` (retirer `c_carte`, tourner de `-theta`,
  ajouter `c_ville`, X = 100u, Y = -100v ; exemple : refuge (-940, 3620) -> (-32385, -833364) cm). Z = altitude de la carte x 100 **à vérifier en L0**
  (tracer le sol aux points connus : refuge 893,5 ; glace 840 ; cabane 846). Une seule fonction `VCH::Ue`, alimentée par le `manifeste.json` de l'export.
- Le lac gelé existe déjà dans la carte (`tools/carte_monde.py` `LACS["gele"]`, altitude 840 ; glace avec collision invisible ; matière `unreal/scripts/glace.py`). **Marcher sur la glace n'a pas été essayé en jeu** et son bord est encore en escalier près de la remise (`docs/TODO.md`, voie ferrée) : à vérifier en L0.
  Zone de P2 : x -1350 à 500, y 3600 à 4150, blocs O7 à S8, zone 1.
- **Carte d'essai `/Game/Essais/L_P2`** (version grise) : `tools/p2_relief.py` lit `out/carte/monde.npz` (lecture seule) et sort le relief du rectangle en tuiles
  (pas 1 m, 0,5 m le long de la ligne) avec la banquette ; `unreal/scripts/p2.py` (`VC_P2=essai`, sur le modèle de `montagne.py`) pose terrain, disque de glace,
  découpe, voûte 12 x 9 m, remise 14 x 8 x 5 m, refuge et cabane en boîtes, traîneau. Mêmes coordonnées que la grande carte.
- **Banquette (Q38, choix provisoire)** : sculptée pour le secteur P2 seulement, sur le contour `niveau.contours.lac`, sans toucher `monde.npz`.
  Falaise de 26 à 57° entre x -950 et -600 : altitudes et ravins dans `lieu.lac_gele`, pente du chemin au plus 20°.
- **Intégration dans `L_Monde`** (dernier lot, après accord) : décor fixe dans un secteur de la zone 1 (`monde/zones/01_hautes_montagnes/`, posé par `VCMonde`,
  `python tools/structure.py zones-unreal`) ; PNJ, pièges et objets créés à l'exécution par `VCHistoire`. Deux voies pour la banquette, à montrer à l'utilisateur
  avant d'agir : (a) remblai posé par-dessus, carte intacte, possible seulement si le bord intérieur affleure le terrain ; (b) secteur avec `creux` et `fondu`,
  qui refait les seuls blocs touchés (`tools/socle.py --unreal --blocs ...`). Le chantier de relief de la grande carte attend aussi son accord (`docs/TODO.md`) :
  ne pas intégrer pendant qu'il est en cours. Aucun réimport complet des maillages.

## 4. Lots

Une seule session Unreal à la fois (`out/verrous/verrou_ue`, `verrou`). « U » = le lot en a besoin. Qui délègue de la 3D ou de l'animation transmet la
règle des 4 itérations et les garde-fous.

### 4.1 Version grise jouable de bout en bout

| Lot | Entrées | Sorties et fichiers touchés | Dépend | Fait quand |
|---|---|---|---|---|
| L0 Vérifications (U) | §0, 2.9, 3 | relevé des touches, voie de vitesse, Z du sol, substitution d'animation de marche, un test d'automatisation vide qui tourne ; `docs/UNREAL.md` (section P2) | aucun | les trois altitudes connues sont retrouvées à 1 m près ; on marche sur la glace de `L_Monde` (ou le défaut est noté) ; chaque point incertain a sa réponse écrite |
| L1 Export | §1 | `tools/histoire_export.py`, `.gitignore` | aucun | export propre ; une faute injectée de chaque sorte fait échouer ; `histoire_controle.py` vert |
| L2 Cœur interpréteur (compile, U pour tests) | §2.2 à 2.6, export | greffon `VCHistoire` : arbre, signaux, état, quête, script, automates, paroles, `IVCHMonde` factice, `VCHTests.cpp` | L1 | les 16 cas de 5.2 et les scénarios sans rendu de 5.3 passent |
| L3 Carte grise (U) | §3, `niveau.*` | `tools/p2_relief.py`, `unreal/scripts/p2.py`, `/Game/Essais/L_P2` | L0 | on parcourt à pied refuge -> 10 pièges -> avancée -> glace -> traîneau -> découpe ; captures vues et gardées |
| L4 Joueur et acteurs (U) | §2.8, 2.9, `sys.mains` | `FVCHJoueur`, `AVCHActeur`, `AVCHTraineau` (mannequins colorés, couleurs `da.p`), tir, coup, prise, chute, vitesses | L2, L3 | cas `sys.mains` (prise, tomber, recharge) passent dans L_P2 |
| L5 Étapes 1 à 4 (U) | `e1` à `e4` | gestes, invites, pièges, traces, Toby (`e4.m2`), paroles, variantes d'entrée sous les pins | L4 | de la porte à l'avancée sans console ; `toby_tue` à tout moment ; cas `rate` des pièges |
| L6 Interface, paroles, séquences (U) | `e3.m2`, `e3.m3`, `e6`, `ihm.*` | `SVCHEcran`, `FVCHSequence`, sous-titres, choix | L4 | les 8 + 8 plans se jouent ; chaque choix atteignable ; `ecran_nu` vérifié sur captures |
| L7 Confrontation (U) | `e5` en entier | frères, traîneau, gaffe, riposte, `partis`, issues | L4, L6 | les 16 cas de `e5.m1` passent |
| L8 Sauvegarde, départ, menu (U) | §2.10 | `UVCHSauvegarde`, entrée « Histoire » dans `VCMenu`, reprises | L5, L7 | cas `camp` (quitter, relancer) et `tentative` ; départ conforme à `depart_p2` |
| L9 Parcours automatique (U) | §5.3 | `VCHEssai.cpp`, `tools/histoire_essais/p2/*.json`, journal et captures | L8 | tous les cas jouables de 5.3 passent d'une commande ; **l'utilisateur essaie la version grise** |

En parallèle : L0 et L1 ; L3 pendant L2 (une session à la fois) ; L5 et L6 en code, sessions en alternance.

### 4.2 Éléments finis (après accord sur la version grise ; 4 itérations au moins par élément 3D et par animation)

| Lot | Production (identifiants de `reg.production`) | Voie existante | Parallèle |
|---|---|---|---|
| F1 Personnages | `mod_abel`, `mod_toby`, `mod_freres_sligh`, `mod_chiens_morts`, `ten_abel_depart`, `ten_toby_hiver`, `ten_sligh` | MakeHuman (`blender/people.py`, `tetes_mh.py`, `visage_mh.py`), squelette commun, comme le disent les notes du registre | Blender libre ; d'abord, les animations en dépendent |
| F2 Accessoires | `acc_appat_carcasse`, `acc_bete_hermine`, `acc_bete_lievre`, `acc_bete_martre`, `acc_carabine`, `acc_carabine_toby`, `acc_fusil_sligh`, `acc_gaffe_glace`, `acc_noeud_toby`, `acc_paquets_peaux`, `acc_piege_martre`, `acc_raquettes`, `acc_traineau_sligh`, `acc_tuque_rouge` | armes de `out/armes/` reprises | oui |
| F3 Décors | `dec_relief_p2`, `dec_ligne_pieges`, `dec_camp_toby`, `dec_glace_lac` ; silhouettes des `lieu.*` | catalogue de `monde/`, `glace.py` | après L3 |
| F4 Animations d'Abel | `anim_abel_cartouche`, `anim_abel_charge_paquet`, `anim_abel_chausse_raquettes`, `anim_abel_coup_crosse`, `anim_abel_desarme`, `anim_abel_ecoute`, `anim_abel_enfonce_neige`, `anim_abel_epaule_tire`, `anim_abel_essaie_piege`, `anim_abel_lit_trace`, `anim_abel_marche_courbe`, `anim_abel_marche_glace`, `anim_abel_ote_raquettes`, `anim_abel_prend_carabine`, `anim_abel_raquettes`, `anim_abel_course_raquettes`, `anim_abel_recharge_carabine`, `anim_abel_recouvre_neige`, `anim_abel_releve_piege`, `anim_abel_remet_raquettes`, `anim_abel_retend_piege`, `anim_abel_souffle_court`, `anim_abel_tombe`, `anim_abel_vide_fusil` | `blender/gestes_animer.py`, `poignets.py`, `docs/GESTES_BASE_UNREAL.md` ; nouveau groupe dans `tools/controle_animations.py` | après F1 |
| F5 Animations des autres | `anim_toby_charge_claie`, `anim_toby_compte_peaux`, `anim_toby_epaule`, `anim_toby_fige`, `anim_toby_noue`, `anim_toby_pose_carabine`, `anim_toby_raquettes`, `anim_toby_releve_coup`, `anim_toby_remet_moufle`, `anim_toby_suit_glace`, `anim_toby_sursaut`, `anim_toby_tire_haut`, `anim_sligh_attend`, `anim_sligh_cede`, `anim_sligh_charge_gaffe`, `anim_sligh_contourne`, `anim_sligh_en_joue`, `anim_sligh_fuite_glace`, `anim_sligh_guette`, `anim_sligh_mains_levees`, `anim_sligh_marche_paquet`, `anim_sligh_recul`, `anim_sligh_traineau`, `anim_chute_glace`, `anim_mort_balle` | idem | après F1 ; F4 et F5 en parallèle |
| F6 Sons et air | `son_arme_manip`, `son_balle_neige`, `son_chute_corps`, `son_coup_crosse`, `son_coup_fusil`, `son_glace_chante`, `son_pas_glace`, `son_patin_grince`, `son_prise_fusil`, `son_raquettes_neige`, `son_ressort_piege`, `son_souffle_abel`, `son_vent_glace`, `son_vent_pins`, `son_torrent_neige`, `son_feu_bivouac`, `son_corbeaux`, `son_anemometre`, `mus_air_siffle` | synthèse par script ; écoute par l'utilisateur | oui, sans Unreal |
| F7 Effets | `fx_corbeaux`, `fx_coup_feu`, `fx_fumee_bivouac`, `fx_fumee_cabane`, `fx_neige_rasante`, `fx_traces_neige` | Niagara ; `UVCEnvolSousSysteme` pour les corbeaux | U |
| F8 Voix | `voix_abel`, `voix_toby`, `voix_sligh` | voir §6 ; consignes dans les notes du registre et les fiches `perso.*` | hors session Unreal |
| F9 Interface | `ihm_choix_parole`, `ihm_invite_geste`, `ihm_phrase`, `ihm_fondu_chute` | `SVCHEcran` | oui |
| F10 Intégration (U) | secteur dans `L_Monde`, `unreal/scripts/perf.py`, rejeu de L9 | §3 | en dernier |

Fichiers des lots F : `blender/` (scripts neufs `p2_*.py`), `monde/catalogue/` (une fiche par asset), `assets/CREDITS.md` si besoin.
« Fait quand » : le champ `fait_quand` de l'entrée de `reg.production`, les images des 4 passes gardées, et pour une animation
`python tools/controle_animations.py <groupe>` vert puis jugée en mouvement sous deux angles (`docs/TESTER_ANIMATIONS.md`).
Lots de code de `reg.production` : `code_commandes_p2` (L4), `code_mains` (L4, L7), `code_piste` (L5), `code_script_glace` (L2, L7), `code_sauvegarde` (L8),
`code_etats_lieux` (L8 : seuls les états de P2).

### 4.3 Gestes (chaque identifiant des moments `jeu`)

| Lot | Gestes |
|---|---|
| L5 | `prendre_carabine`, `chausser`, `relever`, `retendre`, `lire_piste`, `regarder_noeud`, `souffler`, `lire_creux`, `lire_bottes`, `recouvrir`, `approcher`, `regarder_claie`, `lire_piege_vide`, `lire_traces`, `retendre_quand_meme`, `ecouter` |
| L7 | `oter_raquettes`, `avancer`, `prise`, `frapper`, `rendre`, `jeter`, `tirer`, `remettre_raquettes`, `ramasser` |

## 5. Plan de test

### 5.1 Commandes

- Données : `python tools/histoire_controle.py`, `python tools/structure.py`, `python tools/histoire_export.py`.
- Cœur : `UnrealEditor-Cmd VieuxCarre.uproject -ExecCmds="Automation RunTests VCHistoire;Quit" -unattended -nullrhi` (sous le verrou).
- Jeu : `-VCHistoireEssai=tools/histoire_essais/p2/<cas>.json` sur `L_P2`, puis sur `L_Monde` au lot F10. Format [T] : `etat_de_depart` (les effets du
  cas), `actions` (`aller`, `regarder`, `viser`, `tirer`, `frapper`, `geste`, `choisir`, `attendre`), `attendu` (variables, morts, savoirs, objets, nœuds, captures).
  Le pilote accélère le temps pour les longues attentes, sans changer l'ordre 2.5.

### 5.2 Seize cas unitaires de l'interpréteur (monde factice)

| # | Cas | Attendu |
|---|---|---|
| 1 | `tous` avec un événement et un niveau faux | faux ; vrai si le niveau est vrai à l'image de l'événement |
| 2 | `inverse` sur `zone`, `mort`, `drapeau`, `arme_levee` | négation exacte |
| 3 | acteur mort visé par `distance` | faux dans les deux sens `<` et `>` |
| 4 | `attente` à l'entrée d'un état, puis changement d'état | remise à zéro |
| 5 | deux passages vrais le même instant | le premier du fichier, un seul par image |
| 6 | tir mortel : passages `mort` et `tir` | le passage sur la mort gagne |
| 7 | événement sans passage depuis l'état | rien ne change |
| 8 | `etat` d'un automate qui change dans la même image | les autres voient l'ancien état |
| 9 | issues `laisse` puis `tues`, puis `moitie` | `tues` reste ; effets appliqués une fois à `partis` |
| 10 | règle avec `si` faux | aucun effet, aucune issue |
| 11 | réplique à `signal`, avec `delai_s` | attend le signal ; choix, puis `defaut`, puis `vers` |
| 12 | `defaut` nommant un choix, et choix filtré par son `signal` | suit le `vers` du choix ; le choix filtré n'est pas offert |
| 13 | `replique` et `fin_de` | vrais après la fin, et restent vrais |
| 14 | `pas` avec `pose`, reprise | drapeau effacé, non sauvegardé |
| 15 | chute d'Abel après avoir tué Virgil | mort, savoirs et objets de la tentative défaits |
| 16 | sauvegarde, rechargement | variables, morts, savoirs, nœuds, objets, pièges identiques ; issue et drapeaux absents |

### 5.3 Cas écrits dans les données (attendus : les lire dans les fichiers)

| Fichier, cas | Comment le jouer |
|---|---|
| `dp.p.2` `depart_p2` | départ neuf, lire l'état |
| `dp.p.2` `laisse` ; `e5.m1` `rive_six_minutes` | à l'avancée, attendre |
| `dp.p.2` `moitie` ; `e5.m1` `prise_puis_moitie` | descendre, prise à 2 m, choisir, rendre |
| `dp.p.2` `repris` ; `e5.m1` `prise_puis_coup`, `deuxieme_coup` | prise, « Les douze. », frapper Orrin (une puis deux fois) |
| `dp.p.2` `tues_un`, `tues_trois` ; `e5.m1` `tir_rive_touche` | tirer de l'avancée |
| `dp.p.2` `tir_de_la_rive_manque` ; `e5.m1` `tir_rive_manque`, `manque_puis_fuite`, `riposte` | tirer ou épauler à côté, bouger ou non |
| `dp.p.2` `marchander_puis_tirer` ; `e5.m1` `moitie_puis_tir`, `sortie_tardive` | moitié, puis tir avant les `blocs` |
| `dp.p.2` `tomber` ; `e5.m1` `coup_virgil` | épauler et attendre ; frapper Virgil |
| `dp.p.2` `approche_traineau`, `droit_au_lac` ; `e5.m1` `approche_traineau`, `decoupe` | marches directes |
| `dp.p.2` `avec_toby`, `toby_tue`, `toby_accompagne`, `retour_sans_toby` | approche sous les pins, variantes |
| `dp.p.2` `s_eloigner`, `sans_carabine`, `ligne_relevee`, `ecran_nu` | au troisième piège partir ; porte ; parcours complet ; captures sans interface interdite |
| `e5.m1` `gardez`, `emporte_fusil`, `douze_sans_coup` | choix, s'éloigner de 60 m, reculer de 5 m |
| `sys.mains` `prise`, `tomber`, `recharge` | en L4 |
| `sys.piste_pieges` `rate`, `ages` | en L5 |
| `sys.sauvegarde` `tentative`, `camp` | en L8 |

Hors de P2, non jouables ici (camp ou séquences non écrites) : `sys.mains` `soir`, `premiere`, `enfant` (vérifier seulement les variables), `sys.piste_pieges`
`ceinture`, `pas_de_gachis`, `sys.sauvegarde` `etat_lieu`.

## 6. Téléchargements, voix

**Aucun téléchargement nécessaire.** Base de personnages, sons par synthèse, armes, animations d'Epic et police sont dans le projet ou fabriqués.
Tout besoin nouveau : demander avant (source, fichiers, taille) et tenir `assets/CREDITS.md`.

Voix, sans rien installer :
1. **Sous-titres seuls** pour la version grise (recommandé).
2. **Qwen3-TTS local**, déjà installé dans `assets/generateur_voix/` de la copie principale (`tools/generer_voix.py`, Apache 2.0) : un mode neuf lisant
   `Data/histoire/` remplace le mode `--histoires` (dossiers supprimés). Non essayé pour ces voix ; hors session Unreal (carte graphique).
3. Voix enregistrées par l'utilisateur ou des proches (WAV 48 kHz mono, deux prises, notes de `voix_abel`).
4. Voix Windows (SAPI) : brouillon de rythme seulement.

## 7. Risques et questions ouvertes

Risques : animations (49 clips à 4 passes, pour plusieurs corps : le poste le plus long) ; vitesse et marche imposées à `BP_Promeneur` ; relief et banquette
(chantier de la grande carte non validé) ; lisibilité des frères à 200 à 300 m (culling, `LoinGens`) ; neige et glace (traces, pieds qui glissent) ;
voix françaises synthétiques de qualité incertaine ; tests automatiques sensibles au temps réel ; durées d'animation manquantes dans le registre
(`anim_abel_raquettes`, `anim_abel_course_raquettes`).

Écart corrigé le 29/12 : la porte du refuge est dans le mur nord, ouverte sur le lac (Q42) ; `dp.p.1` est écrite. Reste à corriger : cinq besoins du registre visant P2 ne sont cités par aucun
fichier (`anim_abel_enfonce_neige`, `anim_abel_tombe`, `anim_toby_charge_claie`, `fx_coup_feu`, `fx_neige_rasante`) : ils sont pourtant placés en F4, F5, F7.

Questions d'auteur (`reg.questions`), **non tranchées** ; on construit avec leur choix provisoire, le code doit pouvoir en changer par les données :

| Question | Choix provisoire | Effet sur la construction |
|---|---|---|
| Q02 Toby tué avant N1 | `n1_lignes` reprend ; cabane vide et chaude | hors P2, écrire la variable seulement |
| Q04 carabine au clou | Kittredge tuable dès P2 | arme utilisable au refuge ; aucun comportement d'Enoch en P2 |
| Q05 douze peaux | celles de Toby, comptées à part, rien au ballot | `ballot.courantes` inchangé par les douze |
| Q06 carte | ligne, lac, tour ; lac « à créer » | la carte M ne doit rien montrer de l'histoire |
| Q35 frères | portent six peaux sur le dos, laissent le traîneau | automates `repart` |
| Q36 glace vide avant la rencontre | Abel ne part pas sans carabine ni raquettes, s'arrête au bord de l'eau | blocages à la porte et à la découpe |
| Q37 un coup sur n'importe lequel = repris | tir manqué : à couvert ; gaffe non arrêtée ; le cadet part après avoir crié ; fusil laissé ; « Les douze » sans coup n'écrit rien | déjà dans `e5` |
| Q38 banquette | sculptée pour le secteur P2 seulement | §3 |
| Q39 air sifflé | proposition | `mus_air_siffle` remplaçable |
| Q40 cabane | (240, 4000, 846) | point et silhouette |

À décider par l'utilisateur, sans bloquer les lots gris : voix (6), sous-titres en jeu (non prévus par `ihm.*`), voie de la banquette (§3),
corps d'Abel par MakeHuman (registre) ou MetaHuman comme Rémy (service en ligne d'Epic pour le visage : accord requis).
