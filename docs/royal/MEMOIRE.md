# La mémoire du jeu

Question de l'utilisateur, le 26/12/2026 : « Peut-on adapter les dialogues, les choix possibles et les réactions des personnages en fonction des actions passées ? Quels critères pourrait-on utiliser ? »

Oui. Proposition, rien de codé : le jeu garde **des faits précis plutôt qu'un seul score**. Une jauge dit « Jack est sombre » ; un fait dit « Jack a tué Curtis, gardien, désarmé, devant Mags, le 14 janvier ». Seul le second permet à Mags de dire quelque chose de juste.

## 1. Trois couches

| Couche | Forme | Exemple | Sert à |
|---|---|---|---|
| **Jauges** | deux nombres (bible, section 11) | légende −35, rumeur 62 | le ton général : couplets, fanfares, foule, chasseurs |
| **Faits** | une phrase vraie ou fausse, ou un choix parmi quelques-uns, avec un nom | `C1 = resté`, `X5 = rendu`, `mort : Lyle, désarmé, vu par Moses` | les répliques et les options précises |
| **Confiance** | un petit nombre par personnage, de −3 à +3 | Léontine +2, Mags −1 | qui ouvre sa porte, qui vient, qui se tait |

Les jauges se calculent en partie depuis les faits : on peut toujours expliquer une jauge par la liste de ce qui l'a faite.

## 2. Les critères

| Critère | Ce qu'on retient | Qui le lit |
|---|---|---|
| **Jauge de légende** | valeur, et les trois faits qui l'ont le plus déplacée | fanfares, couplets, foule ; Felicity ; Moses ; l'épilogue |
| **Rumeur « il est vivant »** | valeur, et qui l'a nourrie | chasseurs de primes, Calliope, chauffeurs de taxi, journaux |
| **Voie de chaque mission** | force, finesse ou sale | le complice ou le passager de la mission ; Gus au retour ; Doc, qui note tout |
| **Morts et blessés** | prénom, âge, métier ; armé ou non ; de face ou non ; qui a vu ; où est le corps | les proches (lettres de deuil), les témoins, la presse, Urquhart |
| **Actes sales** | menace, coups, torture, meurtre de désarmé, trahison, profanation : sur qui, devant qui | la victime si elle vit ; quiconque a vu ou entendu ; Ruby, à qui tout finit par arriver |
| **La première fois** | à quel moment Jack a franchi sa limite, et sur qui | Jack lui-même (ses répliques) ; Léontine ; le choix final |
| **Derniers coups** | choix de l'imprévu dans C1 à C4 | chaque complice, jusqu'à l'épilogue |
| **Ce que Jack a dit à Gus** | pour chaque retour G1 à G4 : vague, ou détaillé | Gus (ses questions), Calliope (où il envoie ses hommes), le complice exposé |
| **Lettres** | accordée, refusée, laissée sur la pierre ; surtout les vengeances | le demandeur, son quartier, Léontine, les bougies et les ex-voto de la tombe |
| **Croisées** | l'option prise dans X1 à X8 | détaillé dans `DILEMMES.md` |
| **Qui sait** | qui a reconnu Jack, qui l'a vu armé, qui connaît son nom, à qui il a dit quoi (Finch, le père de Junior, le doublon) | tout le monde : c'est ce qui règle ce qu'on peut se dire |
| **Ordre des visites** | dans quel ordre les quatre complices ont été vus à l'acte 2 | le deuxième sait par la rumeur ce qui s'est passé chez le premier |
| **Dettes** | ce que Jack a promis, à qui, et s'il l'a tenu | celui à qui il l'a promis |
| **Présences** | qui est venu s'asseoir au cimetière, qui a cessé | le décor de la tombe ; la liste du dernier casse |
| **Tenue et voiture** | déguisement et véhicule du moment | ceux qui « ont connu Jack », quartier par quartier |

La confiance bouge par personnage, pour des raisons qui lui sont propres : Moses regarde si Jack reste ; Dell, ce qu'il sacrifie ; Doc, s'il suit le plan ; Pearl, s'il protège un nom ; Mags, s'il dit la vérité quand on la lui demande ; Toot, s'il est drôle et fidèle ; Junior, s'il le laisse conduire ; Léontine, s'il range ; Ruby, ce qu'il fait quand personne ne regarde. Gus n'a pas de confiance : il a un soupçon, qui monte quand Jack lui cache quelque chose.

## 3. Ce que la mémoire change

**Les répliques.** Chaque réplique importante a des variantes, la plus précise d'abord, et toujours une variante par défaut. Une variante regarde un à trois faits, pas plus.

**Les options offertes.** Des choix apparaissent ou disparaissent :
- la voie de finesse d'une mission se ferme si le personnage qui devait aider a été menacé ;
- dans X7, remettre Calliope à Hoyt Marais n'existe que si Marais a vu la preuve ;
- dans X2, la clinique n'existe que si Pearl a été retrouvée ;
- après la première fois, la menace est proposée par Jack lui-même dans les dialogues ordinaires ;
- à l'épilogue, Felicity ne peut pas « garder le code » si elle a vu son père tuer un homme à terre.

**Les réactions.** Qui vient au dernier casse, qui ouvre sa porte, qui écrit ; les lettres de deuil ; les bougies ou leur absence ; les chaises que Léontine pose ou reprend ; les couplets ; les titres du journal ; la musique du final ; les trois lettres de l'épilogue.

**Ce qui ne change jamais** : le canon. L'ordre des actes, les griefs, les indices, l'identité du traître, les deux fins. La mémoire règle le ton, les présences et les mots, pas l'intrigue.

## 4. La mémoire se voit dans le monde

Le joueur ne lit pas de tableau. Il lit quatre objets du jeu, qui existent déjà dans la préparation :

- **La tombe** : bougies et ex-voto pour les services rendus, lettres de deuil pour les morts, chaises pour ceux qui sont entrés dans le secret.
- **Les couplets** : la complainte de Royal gagne ou perd des strophes ; Toot en écrit sur ce qu'il a vu.
- **Le carnet de Doc** : il écoute la radio de la police et note tout, daté. Il peut relire à Jack ses trois derniers mois, sans adjectif.
- **Le dossier de Finch** : il s'arrête le 27 octobre 1984. Les pages blanches de la fin se remplissent : par Urquhart, par Nell Marengo, ou par personne, selon ce que Jack leur a dit.

## 5. Exemples de répliques qui changent

**Léontine, le matin, sur la marche du mausolée**
- par défaut : "Tenants usually pay up front." [FR : « Les locataires paient d'avance, d'habitude. »]
- si Jack est resté caché en X1 : elle pose le balai, pas le café. "There's three to close up, on the wall. I left you the mortar." [FR : « Il y en a trois à refermer, au mur. Je vous ai laissé le mortier. »]
- après un premier mort désarmé : "You brought somebody back last night. I can't see him, but you walk like a man carrying something." [FR : « Vous avez ramené quelqu'un, cette nuit. Je ne le vois pas, mais vous marchez comme un homme qui porte. »]

**Moses, quand Jack revient au bayou**
- aucun mort depuis le prologue : "You came with empty hands. That's new." [FR : « Tu es venu les mains vides. C'est nouveau. »]
- trois morts ou plus : "I counted three in the paper. I pray for them first. You come after." [FR : « J'en ai compté trois dans le journal. Je prie pour eux d'abord. Toi, tu passes après. »]
- Lyle tué (X2, D) : rien. Il ferme la porte de la chapelle.

**Felicity, en voiture, à l'acte 2**
- le vigile de F3 est vivant : "You see, Mr. Rampart: nobody got hurt." [FR : « Vous voyez, monsieur Rampart : personne n'a été blessé. »]
- le vigile de F3 est mort, et elle l'a lu : "The paper says a guard died, three streets from us, the same night. You didn't hear anything?" [FR : « Le journal dit qu'un gardien est mort, à trois rues de chez nous, la même nuit. Vous n'avez rien entendu, vous ? »]

**Gus, en servant le verre**
- Jack a tout raconté des complices : "See? We're getting somewhere." [FR : « Tu vois, on avance. »] Il ne pose qu'une question.
- Jack est resté vague deux fois de suite : "You don't tell me everything anymore, Jack. I'm not blaming you. I'm noting it." [FR : « Tu ne me dis plus tout, Jack. Je ne te le reproche pas. Je le note. »]

**Ruby, pendant l'aveu (3.2)**
- légende claire : "I buried you a gentleman. I thought I was lying." [FR : « Je t'ai enterré en gentleman. J'ai cru mentir. »]
- légende sombre : "Six brass bands for a man who never fired a shot. Since you died, how many is it now?" [FR : « Six fanfares pour un homme qui n'a jamais tiré. Depuis que tu es mort, tu en es à combien ? »]
- Jack a torturé quelqu'un, et elle l'a su : "They told me what you did to that boy, on the docks. Don't tell me it was for her." [FR : « On m'a dit ce que tu as fait à ce garçon, sur les quais. Ne me dis pas que c'était pour elle. »]

**Doc, à la cabane**
- plan suivi (C3) : il tourne sa bonne oreille. "Go on." [FR : « Dis. »]
- plan changé : il parle fort, sans tourner la tête, et lit son carnet : "January 9th, 11:40 p.m. Sugar wharf. Two men. You want the rest?" [FR : « 9 janvier, 23 h 40. Quai des sucres. Deux hommes. Tu veux la suite ? »]

**Un guichetier croisé sur la route** (rencontre)
- rumeur basse : il ne reconnaît personne et raconte « son » casse de 1963, embelli.
- rumeur haute et Jack a menacé quelqu'un devant témoin : il se tait au milieu de sa phrase, regarde les mains de Jack et descend de voiture au feu rouge.

**Jack lui-même**
- limite tenue : il plaisante quand il a peur, se tait quand il va tirer.
- après la pente : il ne plaisante plus avant. Il propose la menace le premier : "We could ask him another way." [FR : « On peut aussi lui demander autrement. »]

## 6. Pour que cela reste écrivable

- **Une liste unique de faits**, nommés, chacun écrit à un seul endroit du jeu. Pas de fait créé pour une seule réplique.
- **Chaque contenu déclare ce qu'il lit et ce qu'il écrit.** Une lettre, un casse ou une rencontre reste un fichier indépendant (bible, section 12) : il porte deux champs, « lit » et « écrit ».
- **Toujours une variante par défaut**, pour qu'un contenu neuf marche sans connaître tous les faits.
- **Peu de conditions par variante** (trois au plus), sinon personne ne les verra jamais.
- **Les conséquences fortes sont rares et tardives** ; les petites sont fréquentes et immédiates (un regard, un mot, une chaise).

Reste à faire, si la proposition est retenue : la liste des faits (un fichier), les champs « lit » et « écrit » dans les contenus existants, et leur contrôle par `tools/histoires/verif_royal.py`.
