# Long Live Royal : préparation de l'histoire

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

**Par où commencer** : `QUESTIONS.md`. Onze points sont de vraies contradictions du canon ; les réponses choisies ici conditionnent tout le reste.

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

## Règles suivies pour écrire

- Jack ne s'en prend jamais à quelqu'un sans défense : dans chaque voie en force, l'adversaire est armé. Aucune option ne récompense le contraire.
- Chaque mission et chaque lettre a une voie sans mort.
- Rien de surnaturel : la tombe « exauce » parce qu'un homme y lit le courrier.
- Fanfares, enterrement avec musique, sociétés d'entraide, Indiens de Mardi gras : montrés comme des cultures vivantes, d'après les faits de `FAITS.md`.
- Aucune cible ne porte de nom d'établissement réel ; les noms de personnes inventés sont listés et vérifiés dans `FAITS.md`.

## Ce qui reste à faire

1. Trancher les points de `QUESTIONS.md` (au moins 1, 3, 8, 9, 10, 11, 19, 20, 25, 31 et 33).
2. Écrire la fiche du dernier casse (question 15).
3. Écrire en vieilles affaires complètes (version racontée, par qui, où ; version jouable) les quatre griefs et le casse 21.
4. Dialogues : aucun n'est écrit ; les répliques des fiches sont des échantillons de voix.
