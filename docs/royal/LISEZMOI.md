# Long Live Royal : préparation de l'histoire

> **En sommeil depuis le 26/12/2026** : le jeu est une balade libre, le moteur `VCHistoires` est retiré du projet. Dernier état : branche locale `archive/long-live-royal`.

Travail préparé le 26/12/2026 d'après la bible d'histoire de l'utilisateur. **Rien n'est codé.** Ce dossier ne contient que du texte ; il ne touche ni au générateur ni au projet Unreal.

`BIBLE.md` est le canon : on ne le modifie pas. Tout le reste est une proposition, à valider.

## Fichiers

| Fichier | Contenu | Point de la bible (section 13) |
|---|---|---|
| `BIBLE.md` | le canon, recopié tel quel | |
| `FAITS.md` | faits historiques vérifiés, noms vérifiés, sources | « faits à vérifier » |
| `PERSONNAGES.md` | fiches des neuf personnages principaux ; gardienne, bande de Felicity, homme de main, famille du bayou, capitaine, chasseurs de primes | 1 et 2 |
| `MISSIONS.md` | prologue, quatre actes, épilogue : objectif, lieu, passager, force, finesse | 3 |
| `contenus/casses/` | les quatre derniers coups de l'acte 2, un par complice | 4 |
| `QUARANTE_CASSES.md` | les quarante casses : année, cible, version embellie, version vraie | 5 |
| `contenus/lettres/` | vingt lettres sur la tombe | 6 |
| `contenus/rumeurs/` | dix rumeurs et couplets | 6 |
| `contenus/rencontres/` | dix rencontres de route | 6 |
| `PREPARATIONS.md` | le tableau des préparations, mission par mission | 7 |
| `QUESTIONS.md` | contradictions du canon et questions ouvertes | 8 |
| `TON_ADULTE.md` | décision du 26/12/2026 : sexe, gore, violence, voie sale ; ce qui change dans la bible, ce qui reste hors du jeu | |
| `DILEMMES.md` | les huit croisées, choix sans bonne réponse (X1 à X8) | |
| `MEMOIRE.md` | ce que le jeu retient des actions passées, et ce que cela change aux dialogues, aux choix et aux réactions | |
| `scenes/` | scènes écrites en entier, dialogues compris. `3.3_le_cercueil.md` est la **scène étalon**, validée par l'utilisateur le 26/12/2026 : toute nouvelle scène suit sa présentation et son ton | |

**Par où commencer** : `QUESTIONS.md`. Onze points sont de vraies contradictions du canon ; les réponses choisies ici conditionnent tout le reste. Puis `TON_ADULTE.md`, qui change le ton de l'ensemble.

## Contrôle

```bash
python tools/histoires/verif_royal.py
```

Vérifie les champs et les rubriques de chaque contenu, la liste des quarante casses (ordre, présences, nombre de banques) et les renvois entre fichiers. Code 1 au premier défaut. À relancer après tout ajout.

## Format des contenus extensibles

Un fichier par contenu, lisible seul, dans `contenus/<genre>/`. Nom : code, puis titre en minuscules (`L21_titre.md`). En tête, une liste de champs « - nom : valeur » ; ensuite des rubriques « ## ». Champs et rubriques obligatoires : voir `FORMATS` en tête de `tools/histoires/verif_royal.py`, ou recopier un fichier existant.

| Genre | Code | Ce que la bible demande (section 12) |
|---|---|---|
| lettre | `L01` | demandeur, quartier, texte ; service, étapes, force, finesse ; effets ; couplet, suite |
| casse | `C1` | cible, région, butin ; repérage, trois approches, imprévu ; fuite, passager, conversation |
| vieille affaire | `n° 1` à `n° 40` | pour l'instant, une entrée de `QUARANTE_CASSES.md` ; celles qui se jouent en mission sont dites « jouables » |
| rumeur ou couplet | `R01` | texte, qui, où, condition de jauge |
| rencontre de route | `T01` | lieu, personnage, situation, deux issues, retour |

## Les deux jauges (échelles provisoires)

La bible ne donne pas de chiffres. Ceux-ci servent à écrire des contenus comparables.

- **Légende**, de −100 (l'homme, sombre) à +100 (le gentleman, claire). Départ à 0. Un contenu la déplace de 15 au plus. Un adversaire tué : −5. Un passant blessé : −20. Paliers des couplets : ±40 (R04, R05) et ±50 au final (R09, R10).
- **Rumeur « il est vivant »**, de 0 à 100. Départ à 0. Un contenu l'augmente de 20 au plus. Elle baisse d'un point par jour de jeu sans incident, de cinq quand on change de déguisement et de voiture. Paliers : 20 (on en parle), 40 (les frères Clouet sur les routes), 50 (Opal Gravier, les taxis), 80 (Vernon Calliope).
- **Force et finesse** : la force déplace les deux jauges dans le mauvais sens, la finesse éclaire la légende et touche peu la rumeur. Le panache (être brillant devant témoins) éclaire la légende et fait monter la rumeur : c'est le dilemme permanent.

## Mise en scène (décision de l'utilisateur, 26/12/2026)

Règle de tout le jeu, prise pour sa façon de raconter à RDR2 (la grammaire, jamais le contenu) :

- **Les scènes qui comptent sont des scènes de film** : bandes noires, caméra cadrée, découpage écrit. Le joueur regarde, et ne prend la main que par moments : un geste à faire (dévisser, tirer, soulever), un choix, une approche. L'image attend son geste, puis repart.
- **Le reste se joue** : trajets, repérages, casses, poursuites, bagarres, exploration. La caméra revient alors derrière le personnage.
- **On parle aussi en marchant ou en roulant**, joueur aux commandes : ce qui n'a pas besoin d'un cadrage se dit en chemin, pas dans une scène.
- **Le passage de l'un à l'autre se voit à peine** : la scène commence là où le joueur est arrivé, et lui rend la main là où elle finit.
- Entrée passe jusqu'au prochain geste. Un silence voulu (la main de Finch) ne se passe pas.
- On montre d'abord le visage de celui qui regarde, puis ce qu'il voit.
- **Les lèvres suivent la voix anglaise**, pour tous ceux qui parlent (demande de l'utilisateur, 26/12/2026), quelle que soit la langue des sous-titres : `bash tools/histoires/visages.sh <id>` après chaque nouvelle voix.
- Une scène n'est livrée qu'après la grille `GRILLE_FILM.md`.
- Pour faire une scène : suivre la marche de `CARNET_SCENE.md` et le compléter (durées, réglages trouvés, ratés) ; règles pour filmer : `DECOUPAGE.md`.

Dans le moteur : type d'étape `film` (`docs/HISTOIRES.md`). Modèle : `tools/histoires/royal_cercueil.py`.

## Règles suivies pour écrire

- **Ton adulte depuis le 26/12/2026** : `TON_ADULTE.md` prévaut sur la bible là où ils diffèrent. Les contenus écrits avant cette date suivent encore l'ancienne règle (Jack ne s'en prend jamais à quelqu'un sans défense ; dans chaque voie en force, l'adversaire est armé) et restent à reprendre.
- Chaque mission et chaque lettre a une voie sans mort : cela ne change pas. La voie sale s'ajoute, elle ne remplace rien.
- Le viol n'est ni jouable ni montré ; aucun enfant n'est victime ni témoin.
- Rien de surnaturel : la tombe « exauce » parce qu'un homme y lit le courrier.
- Fanfares, enterrement avec musique, sociétés d'entraide, Indiens de Mardi gras : montrés comme des cultures vivantes, d'après les faits de `FAITS.md`.
- Aucune cible ne porte de nom d'établissement réel ; les noms de personnes inventés sont listés et vérifiés dans `FAITS.md`.

## Ce qui reste à faire

1. Trancher les points de `QUESTIONS.md` (au moins 1, 3, 8, 9, 10, 11, 19, 20, 25, 31 et 33).
2. Écrire la fiche du dernier casse (question 15).
3. Écrire en vieilles affaires complètes (version racontée, par qui, où ; version jouable) les quatre griefs et le casse 21.
4. Dialogues : une seule scène est écrite (`scenes/3.3_le_cercueil.md`, validée comme modèle le 26/12/2026) ; ailleurs, les répliques des fiches sont des échantillons de voix.
5. Reprendre les contenus au ton adulte : liste en fin de `TON_ADULTE.md`.
7. Écrire en anglais tout ce que le joueur lit ou entend (voir « Langues ») : c'est fait pour la scène 3.3, pour tout `contenus/` et pour les répliques citées dans les fiches ; il reste les titres (missions, lettres, casses), les versions embellies des quarante casses, qui seront racontées à voix haute, et les mots cités de moins de trente caractères, traduits à la main sans contrôle.
6. Si `MEMOIRE.md` est retenu : la liste des faits, puis les champs « lit » et « écrit » dans chaque contenu.

## Langues

Décision de l'utilisateur, le 26/12/2026 : **voix en anglais, sous-titres en français et en anglais.**

- La bible demandait d'écrire en français. Cela reste vrai pour les fiches (personnages, missions, questions). **Tout ce que le joueur entend s'écrit d'abord en anglais** : c'est le texte d'origine, celui que l'acteur dit, et le sous-titre anglais.
- Le sous-titre français suit l'anglais : même sens, mêmes mots simples, rien d'ajouté. Deux lignes d'environ quarante caractères au plus ; une réplique plus longue se coupe en plusieurs sous-titres. Cette longueur est un usage courant, à régler dans le jeu.
- Ce qui est écrit dans le décor (plaques, lettres, journaux, enseignes) est en anglais à l'image, avec un sous-titre français.
- Les chansons et les couplets sont chantés en anglais : ils demandent un texte anglais qui rime, le français n'en est que la traduction.
- Deux présentations, contrôlées par `verif_royal.py` :
  - une scène (`scenes/3.3_le_cercueil.md`) : numéro, réplique anglaise, puis une ligne `FR` ;
  - une fiche de `contenus/` : l'anglais entre guillemets droits, puis le français entre crochets, ainsi : `"Where?" [FR : « Où ? »]`. Un couplet est en deux blocs, l'anglais, une ligne `FR`, puis le français.
- Les couplets anglais riment et se chantent ; ils ne traduisent pas le français mot à mot. Là où les deux diffèrent, l'anglais fait foi.
- Fait le 26/12/2026 : les vingt lettres et leurs couplets, les dix rumeurs et chansons, les dix rencontres, les quatre derniers coups, et les répliques citées dans `PERSONNAGES.md`, `MISSIONS.md`, `DILEMMES.md`, `MEMOIRE.md`, `PREPARATIONS.md`, `QUARANTE_CASSES.md` et `TON_ADULTE.md`. Une même phrase a le même anglais dans tous les fichiers : en changer une, c'est la changer partout. À faire : une relecture par quelqu'un dont l'anglais est la langue, si possible de Louisiane. Personne ne l'a encore relu.

## Exigence

L'utilisateur vise une histoire du niveau des meilleurs récits de jeu en monde ouvert (il cite *Red Dead Redemption 2*). On n'en emprunte rien : ni nom, ni personnage, ni scène, ni réplique (bible, section 1). Ce que ce niveau demande, et sur quoi relire chaque texte :

- **Des mots simples, une langue parlée** (demande du 26/12/2026). Tout ce que le joueur lit ou entend emploie des mots de tous les jours : « pommade », pas « camphre » ; « pressing », pas « teinturerie » ; « ciment », pas « mortier ». Les gens parlent comme dans la vie : phrases courtes, « je sais pas », « y a », pas de belle formule ni de mot d'auteur. Si une réplique sonne écrite, on la coupe ou on la dit plus bêtement. Seuls restent les mots du pays que le jeu explique en les montrant (krewe, *den*, doublon, flambeaux).
- **Les personnages ont raison.** Chacun, Gus compris, défend quelque chose de défendable. Personne n'est là pour être détesté.
- **Le temps long.** Les scènes calmes (un trajet, un café sur une marche, une chaise qu'on pose) portent l'attachement. On ne coupe pas pour aller plus vite à l'action.
- **Ce qui est dit n'est pas ce qui est en jeu.** Une réplique qui explique un sentiment est à réécrire.
- **Les voix se reconnaissent sans le nom.** Si deux personnages peuvent échanger leurs répliques, l'un des deux n'est pas écrit.
- **Les conséquences sont tardives et précises.** Un choix revient vingt heures plus tard, par un détail, et le joueur se souvient de l'avoir fait.
- **Un humour discret, de temps en temps** (demande du 26/12/2026). Par petites touches, jamais appuyé : une remarque dite sans sourire, qui vient du caractère ou de la situation. Personne ne rit de sa propre phrase, personne ne fait de numéro, pas de gag. Quelques touches par scène au plus, et aucune au moment le plus dur. Avec la tendresse, c'est ce qui permet au pire de faire mal : un jeu tout noir ne touche plus.
- **Le monde ne tourne pas autour du héros.** Les gens ont un métier, des morts, une semaine à finir.
