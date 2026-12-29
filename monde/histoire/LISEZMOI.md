# `monde/histoire/` : l'histoire en données

Document de production de l'histoire « Les Dernières Peaux ». La référence du fond reste la bible
(`docs/histoire/dernieres_peaux/BIBLE.md`) : ces fichiers la mettent en données, ils ne la changent pas.
**La bible n'est plus la source des noms, des dates ni des âges** : ils sont au registre des données globales et aux
registres des personnages et des lieux, et la bible peut porter un nom périmé.
Un trou ou une contradiction se note au registre des questions ; personne ne tranche à la place de l'auteur.

**État au 28/12/2026 : socle et échantillon.** Registres remplis au niveau de la fiche courte ; une séquence du fil
(P1 et P2), une quête secondaire, une mauvaise rencontre et dix fiches sont écrites au niveau « complète ». Le reste est à produire.

## Où va chaque chose

```
monde/histoire/
  formats/                    schémas (un par sorte) et sortes.json : ne se modifient que par l'intégrateur
  dernieres_peaux/
    registres/reg.<nom>.json  une chose définie une fois : données globales, personnages, lieux, objets, variables, savoirs, contraintes,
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

## Noms et données globales : on cite, on n'écrit pas

Un nom propre, une année, un âge, un titre n'est écrit en clair qu'à un endroit ; partout ailleurs, y compris dans les
résumés, les descriptions, les répliques et les indications de jeu, on le cite entre accolades. Changer la valeur à cet
endroit la change partout, sans relire les fichiers.

| Ce qui est cité | Où c'est écrit, une seule fois |
|---|---|
| titres, année, durée de l'absence, prénom, nom, surnoms et âge du héros | `registres/reg.globales.json` (`valeur`, ou `calcul` depuis d'autres) |
| prénom, nom de famille, surnoms, âge d'un personnage | son entrée de `reg.personnages` (`prenom`, `famille`, `surnoms`, `age`) |
| nom d'un lieu, forme abrégée | son entrée de `reg.lieux` (`nom`, `court`) |

| On écrit | On lit (aujourd'hui) |
|---|---|
| `{abel}` | Abel (prénom ; à défaut le nom) |
| `{abel.complet}`, `{abel.famille}`, `{abel.prenom}` | Abel Thibodeaux, Thibodeaux, Abel |
| `{abel.surnom}`, `{abel.surnom.2}` | Abe, Old Abe |
| `{abel.age}`, `{abel.naissance}` | 58, 1868 (l'année moins l'âge) |
| `{de abel}`, `{de toby_harlan}`, `{De abel}` | d'Abel, de Toby, D'Abel : l'élision suit le nom |
| `{que abel}`, `{à odile_thibodeaux}` | qu'Abel, à Odile |
| `{abel.famille:maj}` | THIBODEAUX (enseigne) |
| `{lieu:refuge}`, `{de lieu:z01_telepherique_minerai}`, `{lieu:trappeurs.court}` | Graystone Refuge, d'Ore Tramway, Mossback |
| `{g:annee}`, `{g:annee_montee}`, `{g:annee-15}` | 1926, 1906, 1911 |
| `{g:absence_ans:lettres} ans`, `{lowell_finch.age:lettres} ans` | vingt ans, vingt-deux ans |
| `{g:histoire.titre}` | Les Dernières Peaux |

- Une valeur faite d'une seule référence numérique est un nombre : `"age": "{abel.age}"`, `"annee": "{g:annee-20}"`.
- Les membres d'une famille citent le nom du premier (`"famille": "{toby_harlan.famille}"`) ; ceux du héros, `{g:heros.famille}`.
- **Les identifiants ne sont pas des noms** : `abel`, `perso.abel`, `peau_1906`, `cabane_abel` sont des clés. Ils ne
  s'affichent jamais et ne changent pas quand le nom ou l'année change.
- Seul le champ `sources` (renvois à la bible) garde des noms en clair. Sous `a_verifier` et `references_epoque`, les
  années restent en clair : ce sont des faits de l'époque réelle.

```bash
python tools/histoire_texte.py resolu dp.p.2.e3.m2        # lire un fichier, références remplacées
python tools/histoire_texte.py resolu tout --sortie DIR   # tout l'arbre résolu : c'est l'export vers le jeu
python tools/histoire_texte.py convertir --ecrire [id…]   # remplace dans ses fichiers les noms et années écrits en clair
python tools/histoire_texte.py noms                       # ce qu'il faut relire à la main après un changement
python tools/histoire_texte.py globales
```

Par programme : `histoire.charger()` rend `h.fiches` résolu et `h.brut` tel qu'écrit ; `HISTOIRE_RACINE=<dossier>` fait
lire une copie hors du dépôt (essai d'un renommage).

**Ce qui reste à un relecteur après un changement de nom.** La mécanique suit ; le sens, non. À relire :
les passages marqués `tient_au_nom` dans l'enveloppe (jeu de mots, sonorité, initiales, enseigne, article devant un
surnom, réplique qui tient au nom lui-même) et les entrées de `reg.globales` qui portent `relire` ; les accords si un
personnage ou un lieu change de genre ou de nombre, ou prend un article (« le », « la », « les » ne sont pas gérés :
seuls « de », « que » et « à » le sont) ; les surnoms et diminutifs, qui se refont à la main ; un nom commençant par
un h muet (traité comme aspiré : « de Henri ») ; les durées et les âges écrits en toutes lettres autrement que par
une référence. **Qui écrit un passage qui tient à un nom le marque** :
`"tient_au_nom": [{"ref": "abel.surnom", "passage": "<extrait exact>", "pourquoi": "…"}]`. La réplique au révérend,
quand le lot ch5 l'écrira, en est le cas type.

## Le ballot : prix en peaux, état de chaque année

**Un prix en peaux s'écrit dans la fiche, tout de suite.** L'effet cite un mouvement par son identifiant (`quoi`).
Le mouvement est au registre de l'économie, ou dans une demande « economie » ouverte du lot (même forme que le
registre : `{"sequence", "mouvements": [{"id", "quoi", "courantes", "annees"}]}`) ; le contrôle l'accepte alors comme
« en attente » (note) et vérifie que le nombre est celui du mouvement.

```json
{"id": "volante", "effets": [{"ecrit": "mb_passerelle", "valeur": "volante"},
                             {"ajoute": "ballot.courantes", "de": -1, "quoi": "corde"}]}
```

**Chaque année étiquetée a un état** : `au_ballot` (départ), puis `donnee`, `vendue`, `volee`, `brulee`, `perdue`,
ou `rendue` (revenue au ballot). Une condition le lit, un effet l'écrit, sur la peau désignée par son identifiant :

```json
{"id": "castor", "si": {"peau": "peau_1906", "est": "au_ballot"},
 "effets": [{"ajoute": "ballot.annees", "de": -1, "quoi": "castor_donne"},
            {"peau": "peau_1906", "devient": "donnee", "a": "fille_rudd", "mouvement": "castor_donne"}]}
```

- `"est"` prend un état ou une liste ; « au_ballot » est vrai aussi d'une peau rendue. L'effet peut dire `a` (à qui),
  `ou` (où) et `mouvement`. Le mouvement qui sort une année nomme ses `peaux` et leur `sort`.
- **Une année ne sort qu'une fois.** Si une autre quête peut l'avoir sortie avant (une quête hors du fil peut se
  jouer à tout moment), l'effet doit être gardé par la condition « est au_ballot » (sur l'effet, l'issue ou le nœud),
  et la fiche dit la variante. Côté registre, le mouvement d'un chemin qui nomme cette année dit `si_peau_sortie` :
  ce qui se passe si elle n'y est plus. Qui n'écrit pas le registre le demande par une demande « suite » vers la
  séquence : le défaut devient une note tant qu'elle est ouverte.
- **Le compte.** Les deux chemins de la bible (économe, dépensier) restent vérifiés tels quels : aucun mouvement de
  quête hors du fil n'y entre. Ces mouvements facultatifs forment une fourchette en plus, que montre
  `python tools/histoire_controle.py ballot` (par quête, puis le total, et les années qui peuvent sortir à deux
  endroits). Un coût facultatif ne s'impose jamais : la quête ne le propose que si le ballot le permet.

**Fiche courte d'une quête** : `etapes_prevues` (`[{"titre", "quoi"}]`, dans l'ordre, tant que les étapes n'ont pas
leurs fichiers) et `dilemme` (ce que le joueur choisit et ce que chaque côté coûte) ont leurs champs.
**Un personnage, un lieu ou un objet seulement demandé se cite déjà** par `{son_id}` ou `{lieu:son_id}` : le nom est
lu dans la demande ouverte. Le contrôle ne réclame la référence dans les textes qu'une fois l'entrée au registre.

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
3. **Les registres se lisent, ils ne s'écrivent pas.** Qui a besoin d'une donnée globale, d'un personnage, d'un lieu, d'un objet, d'une variable,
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
python tools/histoire_controle.py ballot   # chemins de référence, mouvements facultatifs, fourchette
python tools/histoire_controle.py questions
python tools/histoire_controle.py demandes
python tools/histoire_texte.py convertir   # doit répondre « 0 chaînes à convertir »
```

   Un commit ne touche que les fichiers de son lot (et `demandes/<lot>.json`).

## Ce qu'un programme lit (champs structurés)

La prose reste pour les gens ; à côté d'elle, ces champs, facultatifs ailleurs, remplis pour la séquence P2.
Les schémas sont dans `formats/` ; le contrôle vérifie leur forme, pas leur sens.

| Champ | Où | Contenu |
|---|---|---|
| `signal` | passages d'automate, déclencheurs de script, répliques, choix, variantes, issues, gestes, `pas` | `{"sorte", ...}` : `distance` (`qui`, `op`, `m`, vers `cible` ou `point`), `zone`, `arrivee` (`point`, `m`), `arme_levee`, `tir`, `coup` (`qui`, `cible`), `geste` (`geste`), `choix`, `replique`, `etat` (d'un automate), `mort`, `attente` (`s`), `issue` (issue en cours ou finale : `issues`), `partis` (les adversaires ont quitté la scène ou sont à terre), `drapeau`, `regard`, `fin_de` ; `un` / `tous` combinent (`de`) ; `inverse` nie |
| `pas` | contenu d'une étape | déroulé dans l'ordre : `id`, `quand` (signal), `fait`, `lance` (moment), `paroles`, `pose` (drapeau local à la scène, effacé à la reprise, jamais sauvegardé) |
| `niveau.pieges`, `niveau.points`, `niveau.contours` | étapes | mètres de la carte (x est, y nord) ; `pieges` : `n`, `xy`, `etat` (`pris`, `tendu`, `vide_ferme`), `prise`, `niche` |
| `entree` | geste d'un moment `jeu` | `action` et `mode` (`appui`, `maintien`, `maintien_relache`, `continu`), `portee_m` ; les touches et la manette sont dans `sys.mains`, `reglages.commandes` ; les armes dans `reglages.armes` |
| `appareil`, `repere`, `marques` | séquence filmée | par plan : `pos`, `vise` (x, y, z en mètres dans `repere`), `focale_mm`, `mouvement`, `pos_fin` / `vise_fin` ; `marques` : où se tient chacun |
| `delai_s`, `defaut` | réplique | priorité : une réplique à `signal` l'attend ; un choix fait l'emporte ; sans choix après `delai_s`, `defaut`, sinon `vers` ; sinon le geste décide |
| `fois`, `fois_max`, `apres`, `montre`, `joue`, `tait`, `agit` | signal, gestes, `pas`, états d'automate | ajoutés pour P1 ; sémantique dans `docs/histoire/dernieres_peaux/P2_IMPLEMENTATION.md`, 2.3 |

**Une seule source par effet.** Dans un moment `script`, ce qu'une issue écrit est dans l'étape (`issues[].effets`),
appliqué une fois à la sortie pour la plus haute issue atteinte (`reglages.ordre_issues`) ; une règle n'écrit que ce qui
arrive à l'instant (mort, savoir, objet). Pendant la scène, on lit le signal `issue`, pas la variable.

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
| B | le compte du ballot se rejoue le long des deux chemins de la bible et tombe sur les chiffres attendus ; un effet sur le ballot cite un mouvement du registre ou d'une demande ouverte, pour le même nombre ; une année étiquetée ne sort pas deux fois sans garde ni variante |
| E | aucun enfant dans un nœud marqué violent ; mots des limites du jeu (alarme lexicale) |
| C | séquence filmée : deux personnages au plus, plans numérotés, durées, toutes les répliques placées ; dialogue : toute réplique atteignable ; automates : états existants ; script : déclencheurs et variables déclarés, issues existantes |
| X | une contrainte citée porte jusqu'au nœud qui la cite |
| L | lots : un fichier, un auteur ; états, passes, relecteur ; `a_produire` et `tests` présents à partir du niveau exigé |
| A | une animation citée par une fiche complète a sa durée, sa boucle et son nombre de corps ; chaque état d'un automate cite une animation ; points chiffrés dans un lieu du fichier |
| N | toute référence existe ; aucun nom de personnage ou de lieu, aucune donnée globale, aucune année, ni la durée de l'absence en toutes lettres n'est écrit en clair là où il doit être cité ; un passage marqué `tient_au_nom` est toujours dans le fichier |
| G | années et âges s'accordent avec les données globales : aucune année en dur, une peau gardée par année d'absence, âge d'une fiche égal à celui du registre |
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
- Un nom qu'aucun registre ne connaît (personnage non déclaré, nom de zone de la carte, ville réelle) : il passe en clair.
  Un passage qui tient à un nom et que personne n'a marqué. Un âge ou une durée en toutes lettres, hors celle de l'absence.
