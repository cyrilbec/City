# Histoires

De petites histoires indépendantes, à la manière de missions secondaires. **Ajouter une histoire = ajouter un dossier**, sans C++ ni recompilation.
Greffon : `unreal/VieuxCarre/Plugins/VCHistoires`. Données : `unreal/VieuxCarre/Data/histoires/<id>/`.

## Jouer

- Menu principal « Histoires », ou touche **J** (manette : croix vers le haut) : le carnet (à faire, en cours, finies). Entrée suit une histoire, Suppr l'abandonne, **R** (manette : X) reprend le dernier acte depuis son début, avec les choix qu'on avait alors (aussi après une mort).
- Réglages, « Images dures (histoires) » : activé par défaut ; désactivé, les mêmes scènes sont montrées en version retenue.
- Sur place, une invite « F » apparaît près du début d'une histoire ; un losange rouge la marque sur la carte (M).
- **F** (manette : bouton du bas ou X) agir ; **Entrée** passer une scène ; **C** ou **Ctrl** (manette : B) s'accroupir pendant une infiltration.
- Sauvegarde : `Saved/Histoires/`. La balade libre reste intacte tant qu'aucune histoire n'est suivie. `-VCSansHistoires` ou `vc.histoires 0` les coupent.

Ton, demandé le 24/12 (voir aussi « Histoires longues ») : **roman noir du Sud, pour adultes**. Meurtre, chantage, adultère, drogue, dettes, trahisons ; personnages ambigus, choix sans bonne réponse, fins qui laissent des traces ; un peu d'humour noir. Le sexe reste suggéré, aucune nudité ; les enfants restent hors de tout cela ; adultes inventés ; Katrina avec respect ; rite vaudou digne. Aucune arme montrée : la violence reste hors champ, on en voit les conséquences.

| Histoire | Lieu | Genres | Dossier |
|---|---|---|---|
| Le chien qui attend | Vieux Carré | roman noir, poursuite, filature | `chien_qui_attend` |
| La voix sur la bande | Garden District, soir du bal | infiltration | `voix_sur_la_bande` |
| La lumière de Zélie | bayou, la nuit | barque, frisson | `lumiere_de_zelie` |
| Les cartes de Philomène | Vieux Carré | comédie noire, filature, course au chat | `les_cartes` |
| Signez ici | Vieux Carré, le soir | filature, infiltration, fuite | `signez_ici` |
| Les bêtes de Monsieur Arceneaux | bayou, la nuit | barque, dilemme ; le personnage meurt | `betes_arceneaux` |
| Le ragoût de la veillée | Garden District | enquête, huis clos, horreur suggérée | `ragout` |
| Course de corbillards | Vieux Carré, la nuit | course, poursuite en voiture | `course_corbillards` |
| La bienfaitrice | Garden District, Noël | infiltration d'un bal masqué | `bienfaitrice` |

## Histoires longues (demandé le 24/12)

25 à 40 minutes, 4 à 6 actes, des genres qui changent d'un acte à l'autre (enquête, infiltration, poursuite, dialogue, scène passive), des transitions filmées, au moins un retournement par acte. **Plusieurs choix, aucun n'est bon, tous sont moralement condamnables, et ne rien faire l'est aussi** (choix à temps limité). Au moins trois fins.

```json
"actes": [{"debut": "ouverture", "titre": "La veillée"}, {"debut": "cave", "titre": "Ce qu'il y a dessous", "sous_titre": "Trois jours plus tard"}]
```

- Entrer dans l'étape `debut` : sauvegarde (étape, place, souvenirs), carton sur noir « Acte II · titre » pendant 3,8 s, l'étape attend. `n` (facultatif) donne le numéro, deux branches peuvent partager le même.
- La première étape d'un acte doit se suffire : `presents` (ou `base`), `moment`, joueur placé (`joueur`, `reprise` ou barque `placer`). Pas de `titre` sur son cinéma.
- **Choix à temps** : sur le nœud de dialogue qui a des `choix`, `"temps": 8, "sinon": "<nœud>"`. Une barre se vide ; sans réponse, on va à `sinon`.
- **Étape à temps** : `"limite": 30, "limite_nom": "Il monte l'escalier"` sur n'importe quelle étape ; à l'expiration, issue `temps` : `"suite": [{"issue": "temps", "vers": "…"}, {"vers": "…"}]`. Ne s'écoule pas pendant un dialogue.
- **Mémoire entre histoires** : à la fin d'une histoire, ses souvenirs `<id>.x` sont copiés en `fini.<id>.x`, avec `fini.<id>` et `fini.<id>.fin.<fin>` ; ils restent si on rejoue. Toujours prévoir le repli : `[{"si": ["fini.les_cartes.x"], "vers": "a"}, {"si": ["fini.les_cartes"], "vers": "b"}, {"vers": "jamais_jouee"}]`.
- **`si` / `sauf`** (listes de souvenirs : tous les `si`, aucun `sauf`) valent sur : entrées de `suite`, choix, répliques, actions, plans de cinéma, `presents`, objets d'`examiner`.
- `joueur.homme` / `joueur.femme` : souvenirs posés d'après le personnage choisi (Rémy ou Camille), utilisables dans `si` / `sauf`.
- **Images dures** : `"sobre": {…}` sur un plan remplace ses clés quand l'option est coupée ; `"images": "dures"` ou `"sobres"` réserve un plan, une action, une réplique, un présent ou un objet à l'un des deux réglages. Chaque plan dur doit avoir sa version retenue.

## Un dossier d'histoire

```
<id>/histoire.json    tout ce qui est écrit
<id>/images/*.png     ce qu'on examine (lettre, reçu, médaille)
<id>/voix/*.wav       voix des répliques (tools/generer_voix.py)
<id>/sons/*.wav       facultatif
```

Partir de `_gabarit/` (dossier en « _ » : ignoré en jeu), le copier sous un nouveau nom, puis vérifier :

```bash
python tools/verif_histoires.py <id> --chemins
```

Le vérificateur signale : clés inconnues ou manquantes, étapes inaccessibles, personnages absents d'une étape, dialogues incomplets, souvenirs testés mais jamais posés, images, sons et maillages absents, animations inconnues, obstacles sur les trajets (Vieux Carré).

### En-tête

`titre`, `resume`, `niveau` (`ville`, `bayou`, `garden`), `duree`, `genres`, `ordre` ; `debut` (première étape) ; `depart` `{a, cap}` ; `decouverte` `{a, rayon, invite, presents}` ; `masquer_rencontres` ; `noms` (nom affiché de chaque personnage qui parle) ; `compagnon` est accepté mais pas encore lu par le moteur ; `acteurs` ; `voix_off` (voix du narrateur) ; `etapes` ; `dialogues`.

### Lieux

`[x, y, z]` en centimètres Unreal (mètres du plan : x × 100, −y × 100) ; `"acteur"` ; `["acteur", devant, à droite, en haut]` (relatif à son orientation) ; `"joueur"`. `cap` : lacet en degrés (0 : vers +x, 90 : vers +y).

### Acteurs

- `personne` : `corps` (un corps de `Content/Passants/Personnages`), `sexe`, `nom`, puis sa voix : `voix` (en français, pour l'auteur), `voix_en` (description donnée à la synthèse), `graine`.
- `bete` : `espece` (labrador, shiba, chat, pigeon, mouette), `robe`.
- `decor` : `mesh`, ou `pieces` (cubes, cylindres, maillages, textes, lampes) posées autour d'un point. Déplacé par `va`, il glisse en ligne droite ; `balance` (cm) le fait flotter. `collision: true` (acteur ou pièce) : arrête le pas et le regard des gardes (les barques, elles, ne heurtent que rives et troncs).
- Lampe de décor : `{genre_piece: "lampe", p, candelas, rayon, couleur, ombres, cone, rot, vacille}` (`cone` : projecteur ; `vacille` 0..1 : flamme ou néon qui lâche).
- Un `poursuivre` ou `fuir` avec un décor (barque) marche sur l'eau : le poursuivant garde sa hauteur.

Noms de La Nouvelle-Orléans, inventés (créoles ou cadiens) ; aucune personne réelle, aucune famille de musiciens connue.

### Étapes

Chaque étape : `type`, `objectif` (affiché), `presents`, `suite` ; au besoin `base` (hérite des `presents` d'une autre étape ; `null` retire), `entree` (actions datées), `moment` (`jour`, `soir`, `nuit`, `aube` ou une heure), `meteo`, `retenir`, `echec` (étape de reprise), `reprise` `[x, y, z, cap]`.

`presents` : `{acteur: {a, cap, anim, regarde, main, os, decale, rot, cache, garder, descente, penche, bord}}` (`bord` `[x, y, z]` : passager de la barque, qu'il suit). Un acteur n'est déplacé que s'il est à plus de 3,5 m (`garder` : jamais).

| `type` | Obligatoire | Facultatif |
|---|---|---|
| `aller` | `ou` | `rayon`, `essai_chemin` |
| `parler` | `qui`, `dialogue` | `invite`, `distance`, `lumiere` (candelas, appoint de nuit), `expo` (diaphragmes, -0.7 pour les visages brûlés), `auto` (s'ouvre seul) |
| `examiner`, `chercher` | `objets` `[{a, invite, image, titre, texte, retenir}]` | `nombre` |
| `prendre` / `donner` | `objet` / `qui` | `invite`, `distance` |
| `porter` | `vers` | `rayon` |
| `attendre` | | `moment`, `invite` |
| `rencontre` | `rencontre` (id de `Data/rencontres.json`) | `ou` |
| `suivre` | `qui`, `chemin` | `vitesse`, `attendre`, `perdu`, `pauses`, `appel` |
| `filer` | `qui`, `chemin` | `trop_pres`, `trop_loin`, `portee`, `pauses` (`regard` : il se retourne) |
| `poursuivre` / `fuir` | `qui`, `chemin` / `qui`, `vers` | `vitesse`, `rattraper`, `perdu`, `au_moins` (cm courus avant de pouvoir rattraper) / `vitesse`, `rayon`, `avance` |
| `barque` (bayou) | | `ou` (sans lui : réussi à l'embarquement), `rayon`, `placer` `[x, y, z, cap]`, `fanal` (0..1), `discret` (cm : approche lente, sinon échec), `chemin` (essai) |
| `infiltrer` | `gardes`, `but` | voir plus bas |
| `cinema` | `plans` | voir plus bas |
| `course` (greffon VCCourse, ville) | `depart` `[x, y, z, cap]`, `route` | `pilote`, `vehicule`, `rayon`, `rival`, `passages`, `choc`, `pieton`, `devant`, `derriere`, `temps`, `degats_max`, `casse_texte`, `abime`, `corridor`, `attente` ; issues `gagne` / `perdu` |
| `scene` | `actions` | `duree` |
| `fin` | | `titre`, `texte`, `fin` (nom de l'issue), `menu` (retour au menu 10 s après : mort du personnage) |

`suite` : un nom d'étape, ou une liste `[{si, sauf, issue, moment, pluie, vers}]` lue dans l'ordre (finir par un cas sans condition). Les **souvenirs** (`retenir`, `si`, `sauf`) sont communs à toutes les histoires : un personnage peut se rappeler d'une autre. Les préfixer par l'id de l'histoire.

### Actions (dans `entree`, `actions`, plans, pauses)

`{t, qui, …}` : `dit` (sous-titre ; `duree`, `jeu`, `jeu_tts`, `voix`), `place`+`cap`, `va`+`vitesse` (avec `secoue`, en degrés, un décor se débat pendant le trajet), `anim` (avec `duree` : un geste ; sans : la nouvelle pose), `regarde`, `tourne`, `montre`, `descente`, `penche`, `main`+`os`, `joueur`+`cap` (téléporte), `bord`, `flot` (ne pas poser au sol : sur l'eau, dans une barque), `son`+`a`+`volume`+`portee` (`portee` 0 sans `a` : non spatial, radio), `retenir`, `porter`, `notifier`, `eau` `{a, force, duree, rayon, sang}` (gerbe, écume et remous ; `sang` : rouges), `chute` `{de, vers, cap, bascule, duree}` (le personnage joueur apparaît aux pieds `de`, bascule de `bascule` degrés et s'enfonce en `vers`).

### Dialogues

```json
"zeph": {"debut": "a", "noeuds": {
  "a": {"lignes": [{"qui": "zephyrin", "texte": "…", "emotion": "amuse", "geste": "sourit", "jeu": "indignation comique", "jeu_tts": "Mock indignation, amused…"}],
        "choix": [{"texte": "Elle attend qui ?", "vers": "qui", "si": [], "sauf": []}]},
  "qui": {"lignes": [...], "retenir": ["histoire.souvenir"]}}}
```

- `emotion` (visage et posture) : amuse, chaleureux, bougon, mefiant, trouble, emu, agace, triste, presse, neutre. `geste` : hoche_la_tete, secoue_la_tete, detourne_le_regard, croise_les_bras, montre_du_doigt, soupire, sourit, rit, signe_de_croix, hausse_les_epaules, se_retourne.
- `jeu` : indication de jeu en français ; `jeu_tts` : la même, détaillée en anglais, donnée à la synthèse. À noter sur chaque réplique.
- Accords selon le personnage choisi : `{féminin|masculin}` (« Vous êtes prêt{e|} »), `{nom}` (Camille ou Rémy).

## Écrire une scène de cinéma

Une ouverture qui pose le cadre, une transition au tournant, une fin selon le choix. 20 à 60 s.

```json
{"type": "cinema", "nom": "ouverture", "titre": "…", "sous_titre": "…", "joueur": [x, y, z], "cap": 90, "cacher_joueur": false,
 "moment": "soir", "presents": {…},
 "plans": [
   {"duree": 8, "de": [x, y, z], "vers": [x, y, z], "regarde": "pistache", "hauteur": 40, "champ": 45, "champ_fin": 36, "flou": 0, "fondu": false,
    "actions": [{"t": 1, "qui": "narrateur", "dit": "…", "duree": 4, "jeu": "…"}]}],
 "suite": "…"}
```

- `de` → `vers` : travelling ou grue (départ et arrivée adoucis) ; `regarde` → `regarde_fin` : panoramique ; `champ` → `champ_fin` : zoom (petit champ : gros plan) ; `flou` : ouverture (2 à 3 pour détacher un visage, 0 : tout net).
- Bandes noires, fondus, retour à la main du joueur, heure et météo sous le noir : automatiques. `fondu` sur un plan : passage par le noir.
- Une réplique attend la fin de la précédente, et un plan ne se coupe pas au milieu d'une phrase.
- `lumiere` sur un plan (candelas) : appoint chaud sur ce qu'on regarde, pour les visages de nuit.
- `expo` sur un plan ou une étape `parler` (diaphragmes) : assombrit (ou éclaircit) la caméra ; -0.5 à -0.8 près des lanternes du village, quand les blancs brûlent.
- `noir` sur un plan : écran noir, le son continue (coup, plongeon, hors-champ).
- **Entrée** passe la scène : les actions restantes sont appliquées dans leur état final.
- Placer la caméra relativement à un acteur (`["anatole", 150, -50, 165]`) évite de calculer des points ; vérifier les cadrages avec l'essai (une capture par plan).

## Écrire une infiltration

```json
{"type": "infiltrer", "but": [x, y, z], "rayon": 130,
 "gardes": [{"qui": "ulysse", "ronde": [[…], […]], "pauses": [{"i": 0, "duree": 4, "cap": 90, "anim": "idle_look_around_02", "dit": "…"}],
             "vitesse": 75, "champ": 100, "portee": 900, "ouie": 1.0, "doute": "Hein ?", "pris": "Par ici la sortie."}],
 "cachettes": [{"a": [x, y, z], "rayon": 100}],
 "diversions": [{"a": [x, y, z], "invite": "F  Sonner la cloche", "garde": "ulysse", "va": [[…]], "duree": 8, "dit": "…", "son": "…"}],
 "echec": "<cette étape>", "reprise": [x, y, z, cap], "echec_texte": "…", "essai": [{"a": [x, y, z], "guette": true}]}
```

- Vue : dans le champ, à portée, et sans mur ni meuble entre les yeux et la tête ou le buste. Accroupi : on est vu moins vite et plus bas derrière un meuble.
- Bruit : immobile ou accroupi au pas, rien ; marche 3,8 m ; course 9,5 m (moitié moins à travers un mur).
- Cachette : accroupi et immobile dans le rayon, on est invisible.
- La ronde va en ligne droite d'un point au suivant : tracer les points dans les passages, portes comprises.
- Personne ne se bat : repéré, on est raccompagné et on reprend à `reprise`.

## Voix

Synthèse Qwen3-TTS déjà installée, modèle **VoiceDesign** : chaque réplique est jouée d'après la description du personnage (`voix_en`) et son indication de jeu (`jeu_tts`), avec la même graine par personnage.

```bash
assets/generateur_voix/venv/Scripts/python.exe tools/generer_voix.py --histoires [<id> ...] [--refaire]
```

Ne génère que ce qui manque ou a changé (`voix/prises.json`), et produit les deux accords quand le texte diffère (`_h` : Rémy). Chaque prise est mesurée et refaite avec d'autres graines si elle est hors norme :

- hauteur médiane : homme 70 à 145 Hz, femme 160 à 270 Hz (la synthèse a déjà rendu une « voix de femme » pour un homme) ;
- durée plausible pour la longueur du texte ;
- timbre proche des autres répliques du personnage (empreinte vocale du modèle Base).

`voix/prises.json` garde ces mesures (`conforme` : faux si aucune graine n'a donné une prise dans la norme, à réécouter). Dans `voix_en` et `jeu_tts` des hommes, ne demander ni rire, ni sifflement, ni voix qui monte. Pas pendant une session Unreal (carte graphique).

## Essayer

Un déroulé scripté joue l'histoire de bout en bout, écrit `journal.txt` (étapes, temps d'image) et des captures :

```
UnrealEditor.exe <projet> <carte> -game -windowed -ResX=1600 -ResY=900 -VCSansMenu -unattended -nosplash
    -VCHistoireEssai=<dossier> -VCHistoire=<id> [-VCHistoireChoix=0,1] [-VCHistoireEtape=<étape>] [-VCHistoireReprise=<étape>] [-VCHistoireRate] [-VCImagesDures=0]
```

`-VCHistoireChoix` : rang des réponses dans l'ordre des menus (`9` : ne rien répondre) ; `-VCHistoireEtape` : commencer à une étape (un début d'acte, par exemple) ; `-VCHistoireReprise` : en arrivant à cette étape, reprendre une fois le dernier acte (comme « R » au carnet) ; `-VCHistoireRate` : manquer exprès la première action risquée. L'essai a sa propre sauvegarde (`Saved/Histoires_essai`).

## Ajouter un type d'objectif

Un fichier dans `Source/VCHistoires/Private/Objectifs/`, ou dans un autre greffon qui dépend de `VCHistoires` : une classe dérivée de `FVCObjectif` (`Entrer`, `Tick`, `Touche`, `Invite`, `Essai`…) inscrite par `VC_OBJECTIF("nom", Classe, "clés obligatoires", "facultatives")`. Le moteur et le vérificateur le découvrent seuls. Prévu : bagarre à mains nues.

## Idées à venir

| Titre | Lieu | Genre | En une ligne | Module à écrire |
|---|---|---|---|---|
| Chambre 9 | Vieux Carré | enquête | Un maître chanteur est mort dans la baignoire d'un vieil hôtel de Royal Street ; trois personnes vous paient en secret pour récupérer ses photos, et l'une l'a tué | aucun |
| Les bagues des morts | Vieux Carré | filature | Le croque-mort Hyacinthe Delacroix dépouille les défunts, et paie ainsi l'enterrement des oubliés | aucun |
| Tout le monde sait | bayou | enquête | Delphine Thibodeaux fait chercher son mari violent disparu ; le village sait où il est | aucun |
| Dernière course | Vieux Carré | course | Zéphyrin doit livrer une mallette avant le tramway de la berge, et ne veut pas savoir ce qu'elle contient | aucun (`course`) |
| Le ponton d'Alcide | bayou | bagarre | Ceux de La Place reviennent chercher leurs sacs ; à mains nues, sur les planches | combat |
| Second line pour un vivant | Vieux Carré | comédie noire | La fanfare défile pour un créancier qui n'est pas encore mort, et qui l'apprend | aucun |
| Le cortège qui n'arrive pas | bayou | poursuite en bateau | La barque de tête, celle du cercueil, a été détachée ; ce qu'il y a dedans n'est pas seulement le défunt | courant et dérive sur `barque` |
| Dernier arrêt | Garden District | drame | Un traminot fait son dernier service et s'arrête devant la maison où Odette n'allume plus | aucun |

## État des voix, lèvres et animations

- Sous-titres et choix : faits. Regards, gestes et postures d'émotion : ceux des passants, joués par le lecteur de dialogues.
- Voix : voir « Voix » ci-dessus.
- Lèvres : la mâchoire suit le volume de la prise (`VCLevres`) ; pas de visèmes (les bouches ne forment pas les voyelles).
- Pas d'animation de coup ni de noyade ; la chute (`chute`) fait basculer le corps d'un bloc, sans animation des membres. La violence reste mise en scène (`noir`, sons, conséquences).
- Une étape `fin` avec `menu: true` (mort du personnage) garde l'écran noir et le personnage caché jusqu'au retour au menu ; les autres histoires restent jouables.
