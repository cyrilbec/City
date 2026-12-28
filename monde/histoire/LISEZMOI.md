# `monde/histoire/` : l'histoire en données

Document de production de l'histoire « Les Dernières Peaux ». La référence du fond reste la bible
(`docs/histoire/dernieres_peaux/BIBLE.md`) : ces fichiers la mettent en données, ils ne la changent pas.
Un trou ou une contradiction se note au registre des questions ; personne ne tranche à la place de l'auteur.

**État au 28/12/2026 : socle et échantillon.** Registres remplis au niveau de la fiche courte ; une séquence du fil
(P2), une quête secondaire, une mauvaise rencontre et dix fiches sont écrites au niveau « complète ». Le reste est à produire.

## Où va chaque chose

```
monde/histoire/
  formats/                    schémas (un par sorte) et sortes.json : ne se modifient que par l'intégrateur
  dernieres_peaux/
    registres/reg.<nom>.json  une chose définie une fois : personnages, lieux, objets, variables, savoirs, contraintes,
                              économie, préparations, production, séquences, budget, questions, lots
    recit/                    l'arbre du récit, un dossier par chapitre ou par zone, un dossier par quête
      dp.json                 l'histoire
      dp.p/ dp.c1/ … dp.e/    chapitres du fil principal
      dp.z01/ … dp.z19/       ce qui se joue hors du fil, par zone de la carte
    fiches/                   perso.*, lieu.*, objet.*, da.*, son.*, sys.*, ihm.*
    demandes/<lot>.json       ce qu'un lot demande aux registres ou à un autre lot
```

Le nom d'un fichier est son identifiant suivi de `.json`. Un fichier, un identifiant, un auteur.

## Hiérarchie

| Niveau | Sortes | Identifiant | Exemple |
|---|---|---|---|
| histoire | histoire | `dp` | `dp` |
| chapitre | chapitre, zone_libre | `dp.<c>` | `dp.p`, `dp.c3`, `dp.z01` |
| quête | quete_principale, quete_secondaire, rencontre | `dp.<c>.<n>` | `dp.p.2`, `dp.z01.releve` |
| étape | etape | `….e<n>` | `dp.p.2.e5` |
| moment | jeu, script, sequence_filmee, dialogue, comportement | `….m<n>` | `dp.p.2.e5.m1` |
| fiche | personnage, lieu, objet, direction_artistique, son, systeme, interface | `perso.` `lieu.` `objet.` `da.` `son.` `sys.` `ihm.` | `perso.abel` |
| registre | registre_* | `reg.<nom>` | `reg.variables` |

Une étape est ce que le joueur a à faire d'un point de reprise au suivant. Un moment est une seule manière de jouer ou de
montrer : manette en main (`jeu`), règles du programme (`script`), automates des autres (`comportement`), paroles
(`dialogue`), plans (`sequence_filmee`). Seuls les échanges à deux sont filmés.

## L'enveloppe, la même pour tous les fichiers

`format, id, niveau, sorte, parent, enfants, titre, resume` ; `etat, passe, passe_suivante, relu_par, auteur` ;
`lieux, personnages, conditions, effets, contraintes, prepare, paie, production` ; au besoin `marques, enfants_ecartes,
duree, sources, a_verifier, questions, si_mort, a_produire, tests` ; puis `contenu`, dont la forme dépend de la sorte
(`formats/<sorte>.schema.json`).

- **Conditions** : `{"var","op","valeur"}`, `{"vivant":p}`, `{"mort":p}`, `{"fait":n}`, `{"pas_fait":n}`,
  `{"sait":{"qui","quoi"}}`, `{"tous":[…]}`, `{"un":[…]}`, `{"non":c}`.
- **Effets** : `{"ecrit":var,"valeur"}`, `{"ajoute":var,"de":n}`, `{"tue":p}`, `{"apprend":{"qui","quoi"}}`,
  `{"objet":id,"etat","chez"}`, chacun avec un `"si"` possible.
- **`etat`** : à écrire, fiche courte, détaillée, complète, relue, validée. `passe` compte les passes faites ;
  `passe_suivante` dit ce que la prochaine doit ajouter ; `relu_par` nomme un autre lot que l'auteur.
- **`a_produire`** : par métier, ce qu'il doit livrer pour ce fichier et à quoi on reconnaît que c'est fait, pour
  quelqu'un qui n'a que ce fichier. Métiers : écriture, conception de jeu, conception des niveaux, décors, personnages,
  tenues, accessoires, animation, mise en scène, son, musique, voix, interface, programmation, tests.
- **`tests`** : cas à jouer (`cas`, `etat_de_depart`, `attendu`, `issue` couverte, variables à relever).
- **`duree`** : minutes de jeu visées (min, max, part de trajet). Sur une quête : le total, étapes comprises.
- **`si_mort`** : pour chaque personnage qui peut être mort à ce point, un remplaçant, une variante, ou comment la scène tient sans lui.
- **`a_verifier`** : faits d'époque incertains. Rien n'y est tenu pour vrai.

## Ce qu'on ne recopie jamais

- **Ce que `monde/` décrit déjà** (lieux, matières, saison, bêtes, catalogue) : on cite l'identifiant. Une fiche de lieu ne
  contient que ce que l'histoire ajoute (`carte` = identifiant du lieu, puis décor ajouté et états selon l'avancée).
  Un point chiffré marqué `"source": "carte"` renvoie à la position du lieu ; s'il diffère de la carte, la carte a raison.
- **Ce qu'un registre définit** : un personnage, une variable, un savoir, une contrainte, un besoin de production se
  citent par identifiant. La fiche d'un personnage détaille ; l'entrée du registre reste la seule à dire s'il est
  mortel, enfant, et depuis quel nœud on peut le tuer.
- **La ligne d'une séquence** (`reg.sequences`) : titre, lieux, personnages, préparations, durée, variables écrites.
  Le fichier de la quête doit dire la même chose ; le contrôle compare.
- **Une réplique** : elle est écrite dans un dialogue ou un moment de jeu, une fois. Une séquence filmée cite ses identifiants.
- **Un prix** : au registre de l'économie.

## Travailler à plusieurs

1. **Un fichier, un auteur.** Chaque fichier porte son `auteur` : un lot de `reg.lots`. Un lot possède des préfixes
   d'identifiants ; le plus précis l'emporte. Personne n'écrit dans le fichier d'un autre lot.
2. **Découpage.** Le fil principal par chapitre (`prologue`, `ch1`…`ch6`, `epilogue` : `dp.<c>`, `da.<c>`, `son.<c>`).
   Le hors-fil par zone (`zone_01`…`zone_19` : `dp.zNN`). Les fiches par nature (`personnages`, `lieux`, `objets`,
   `systemes`, `direction`). Les registres, `dp.json` et `formats/` : `integrateur`, seul.
3. **Les registres se lisent, ils ne s'écrivent pas.** Qui a besoin d'un personnage, d'un lieu, d'un objet, d'une variable,
   d'un savoir, d'une contrainte, d'une préparation, d'un besoin de production, d'un prix, ou d'une suite dans le fichier
   d'un autre lot, l'écrit dans `demandes/<son lot>.json` (exemple : `demandes/zone_01.json`) avec l'entrée complète
   proposée et le motif. En attendant, il ne cite pas l'identifiant demandé dans ses fichiers, ou il laisse sa fiche à
   « détaillée » : le contrôle refuse tout identifiant inconnu.
4. **L'intégrateur** (un seul agent à la fois) lit les demandes, vérifie qu'elles ne doublent rien et ne contredisent
   pas la bible, écrit les registres, passe la demande à « intégrée » ou « refusée » avec la raison, et relance le
   contrôle. Les demandes « suite » vont au lot nommé, qui accepte ou refuse.
5. **Relecture.** Une fiche « complète » est relue par un autre lot (`relu_par`), puis validée par l'auteur du jeu.
   Un métier qui ne trouve pas ce qu'il lui faut dans un fichier le dit par une demande au registre « questions ».
6. **Avant tout commit**, sur l'arbre entier, les deux commandes doivent sortir sans défaut :

```bash
python tools/histoire_controle.py          # code 1 au moindre défaut ; les avis (budget, épreuves) n'arrêtent pas
python tools/structure.py                  # le reste de monde/
python tools/histoire_controle.py tableau  # avancement par sorte, par chapitre, par passe ; voix écrites
python tools/histoire_controle.py budget   # heures de jeu écrites et visées
python tools/histoire_controle.py questions
python tools/histoire_controle.py demandes
```

   Un commit ne touche que les fichiers de son lot (et `demandes/<lot>.json`).

## Ce que le contrôle garantit

Chaque défaut porte une lettre.

| Lettre | Ce qui est vérifié |
|---|---|
| F | chaque fichier respecte l'enveloppe et le schéma de sa sorte ; nom du fichier = identifiant |
| R | tout identifiant cité existe (personnage, lieu, objet, variable, savoir, contrainte, préparation, besoin de production, question, nœud) |
| H | parent et enfants se répondent ; lieux, personnages, préparations d'un enfant sont ceux du parent ; un lieu est dans `monde/` ou dans la liste « à créer » |
| O | une variable lue a pu être écrite avant, et ne prend que ses valeurs permises |
| M | un personnage qui peut être mort n'est cité qu'avec une condition « vivant » ou un `si_mort` ; personne ne meurt avant le nœud que dit le registre ; les protégés ne meurent pas |
| S | personne ne sait avant d'avoir appris ; la fiche d'un personnage dit ce que dit le registre des savoirs |
| P | chaque préparation a sa pose et son paiement, dans cet ordre, et les fichiers disent ce que dit le registre |
| H, O, R | le fichier d'une séquence dit ce que dit sa ligne du registre, et écrit les variables annoncées |
| B | le compte du ballot se rejoue le long des deux chemins de la bible et tombe sur les chiffres attendus |
| E | aucun enfant dans un nœud marqué violent ; mots des limites du jeu (alarme lexicale) |
| C | séquence filmée : deux personnages au plus, plans numérotés, durées, toutes les répliques placées ; dialogue : toute réplique atteignable ; automates : états existants ; script : déclencheurs et variables déclarés, issues existantes |
| X | une contrainte citée porte jusqu'au nœud qui la cite |
| L | lots : un fichier, un auteur ; états, passes, relecteur ; `a_produire` et `tests` présents à partir du niveau exigé |
| A | une animation citée par une fiche complète a sa durée, sa boucle et son nombre de corps ; chaque état d'un automate cite une animation ; points chiffrés dans un lieu du fichier |
| D, T | avis seulement : heures écrites sous le budget ; issue qu'aucune épreuve ne couvre |

## Ce qu'il ne peut pas juger

- Si une scène est bonne, si une réplique sonne juste, si quelqu'un y explique ce qu'il sent.
- Si le texte libre est fidèle à la bible : il compare des identifiants et des chiffres, pas des phrases.
- Si un critère d'acceptation est bien choisi, ou si une épreuve prouve ce qu'elle annonce.
- Les limites du jeu au-delà des marques et des mots : une violence qui n'est pas marquée `violence` ou `violence_possible`,
  ou la présence d'un enfant qui n'est pas dans `personnages`, lui échappe. L'alarme lexicale est un filet, pas une preuve.
- L'ordre réel du jeu hors du fil : une quête de zone peut se jouer à tout moment, son ordre n'est pas jugé.
  Dans le fil, l'ordre est celui des numéros de séquence ; « a pu être écrite avant » ne veut pas dire « l'a été sur ce chemin ».
- La mort d'un personnage hors de toute scène écrite (question Q15) : seule l'exigence d'une variante ou d'un remplaçant est vérifiée.
- Les durées : ce sont des visées, à mesurer en jeu.
- Les faits d'époque : ce qui est sous `a_verifier` reste à vérifier.
- Les positions marquées « proposé » : rien ne les compare au relief.
