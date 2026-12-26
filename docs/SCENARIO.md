# Long Live Royal : scénario du jeu

Début de scénario donné par l'utilisateur le 26/12/2026. **Proposition en cours : rien n'est codé, rien n'est au programme de `TODO.md`.**
Les sections 1 à 6 sont son texte. Les sections 7 et 8 sont des remarques de l'agent, à confirmer.

> **Premier jet.** Le même jour, l'utilisateur a donné une bible d'histoire plus complète : `docs/royal/BIBLE.md`. Elle fait foi là où les deux diffèrent (1984 et non 1974 ; Jack est un tireur au visage connu, pas un braqueur masqué et sans arme). La préparation qui en découle est dans `docs/royal/` ; la section 7 ci-dessous (ce que le jeu a déjà) reste utile.

> Jack Royal est mort. Vive Royal.

Le héros s'appelle Jack Royal, d'après Royal Street, la rue des antiquaires du Quartier français. Le nom se prononce pareil partout et donne le titre et la phrase d'accroche.
Autres noms possibles : Eli Rampart (la rue qui longe le vieux cimetière), Johnny Desire (Desire Street).

Époque proposée : **1974** (grosses américaines, pas de téléphone portable, fanfares et funk). Elle peut bouger sans toucher à l'histoire.

## 1. Jack Royal

- **Qui :** 50 ans, quarante banques dévalisées sans un coup de feu. C'était le pilote et le charmeur de la bande.
- **Son code :** pas d'arme, pas de blessé, et toujours un pourboire au guichetier.
- **Sa situation :** officiellement noyé après son dernier casse, enterré en grande pompe, sans argent ni nom.
- **Sa planque :** son propre mausolée.

## 2. Ce qui s'est vraiment passé

Le dernier casse, joué en prologue, visait le coffre d'une société secrète de carnaval où siègent les grandes familles. Jack y empoche pour rire un vieux doublon de parade. C'est la clé du coffre où dorment leurs secrets. Guet-apens à la sortie, voiture dans le fleuve. Trois semaines plus tard, on repêche un corps et on l'enterre sous son nom.

## 3. Les personnages

| Région | Personnage | Dans la bande | Aujourd'hui | Type de jeu |
|---|---|---|---|---|
| Garden District | Gus Sterling | le cerveau | banquier respecté | bals, infiltration mondaine |
| Quartier français | Ruby Valentine | la diversion | patronne de club | ruelles, toits, musique |
| Bayou | Moses Tibbs | le perceur de coffres | prêcheur sur une chapelle flottante | barques, marais |
| Fleuve | Dell Hayes | le passeur | pilote de bac | convois, quais |
| Montagne | Doc Winslow | les explosifs | ermite méfiant | routes de corniche |
| Plage | Pearl Monroe | la faussaire | tient un hôtel défraîchi | déguisements, faux papiers |

- **Felicity**, 22 ans : elle braque sous le masque de Jack Royal, sans son code. C'est sa fille, et celle de Ruby.
- **Amos Finch** : le policier qui l'a traqué vingt ans, et le seul à l'avoir vraiment compris.

## 4. Le déroulé

**Acte 1, Enterré** (Quartier français). Prologue, puis l'enterrement. Jack s'installe dans sa tombe et trouve les premières lettres. Gus le reconnaît, l'héberge, le finance et lui souffle l'idée : l'un des cinq autres l'a vendu.

**Acte 2, Les vieux amis** (carte ouverte, ordre libre). Pour chaque complice : le retrouver, encaisser sa réaction devant un mort, refaire un coup ensemble, obtenir un indice qui l'innocente. Pendant ce temps, le « faux Royal » fait la une. Jack se fait engager comme chauffeur par cette bande et écoute une gamine lui expliquer ce que Jack Royal aurait fait.

**Acte 3, Le sang.** Trois révélations :

1. Le faux Royal est Felicity, qui veut venger son père.
2. Ruby a fait passer le noyé pour Jack et vidé son magot pour payer le légiste et l'enterrement : sa tête était mise à prix, c'était le seul moyen de le sauver.
3. Le noyé est Finch, tué pour avoir compris qui avait commandé le casse. Jack dort à côté de lui depuis le début.

**Acte 4, Mardi gras** (Garden District, puis Quartier français). Aucun des cinq n'a trahi, donc c'est Gus. Il a commandé le casse pour le doublon, tendu le guet-apens, puis envoyé Jack chez chaque complice pour retrouver l'objet. Jack l'avait dans la poche. Dernier casse pendant le bal de la société secrète, avec les complices regagnés et Felicity. Choix final : un second enterrement, définitif, qui laisse la légende intacte, ou se démasquer devant toute la ville.

**Épilogue.** On joue Felicity. Les lettres sur la tombe lui sont maintenant adressées, et c'est elle qui décide si le code continue.

## 5. Les systèmes

- **La tombe aux lettres :** les habitants demandent un service au braqueur mort. Les services rendus font de lui un saint populaire, avec ex-voto et bougies.
- **La légende :** fanfares, bars et radio chantent Jack Royal, et les couplets changent selon tes actes. Ils décident du ton de la fin.
- **La rumeur « il est vivant » :** plus tu agis avec panache, plus la légende grandit, mais plus on soupçonne que tu vis. Trop de rumeur attire les chasseurs de primes.
- **Les casses :** repérage, plan, exécution, fuite au volant. Sans arme : ruse, déguisement, voiture.
- **Les vieilles affaires :** quand quelqu'un raconte un de tes quarante casses de travers, tu peux rejouer ce qui s'est vraiment passé.

## 6. Extension par des agents IA

Chaque élément tient dans un fichier indépendant, vérifiable par un test de bout en bout :

- **Une lettre :** demandeur, lieu, service, effet sur la légende, couplet gagné.
- **Un casse :** cible, repérage, trois approches, itinéraire de fuite.
- **Une vieille affaire :** la version racontée, la version vraie, le casse rejouable.
- **Une rumeur ou un couplet :** qui le dit, où, à quelle condition.

## 7. Ce que le jeu a déjà pour le porter (remarques de l'agent)

| Besoin du scénario | Existant | Manque |
|---|---|---|
| Quartier français, Royal Street, club de Ruby | Carte du Vieux Carré, commerces ouvrables | Un cimetière : le plan s'arrête à N Rampart St, et le vrai cimetière St. Louis n° 1 est juste derrière. Les toits ne sont pas praticables |
| Le mausolée et la tombe aux lettres | Cimetières du Garden District et de la route du fleuve | Le mausolée lui-même (intérieur, lettres, ex-voto, bougies qui s'accumulent) |
| Garden District, bals chez Gus | Carte `garden`, agrandissement prévu (G1 à G3, manoirs visitables) | Une salle de bal, la foule masquée |
| Bayou, chapelle flottante de Moses | Carte `bayou` : barques, « chapelle oubliée » et son ponton, cortège de barques | La chapelle sur l'eau |
| Fleuve, bac de Dell | Route du fleuve : « ponton du passeur », bateau à aubes, camionnette | Le bac, des quais |
| Montagne, Plage | rien | Deux cartes entières. Il n'y a pas de montagne en Louisiane (voir section 8) |
| Casses sans arme | `infiltrer` (repéré, on est raccompagné), `filer`, `chercher`, `prendre` ; règle « aucune arme montrée » déjà en vigueur | Déguisement ; choix d'une approche parmi trois |
| Fuite au volant | `course` (greffon `VCCourse`, ville seulement) | Poursuivants, autres cartes |
| Un fichier par élément, test de bout en bout | Un dossier par histoire, `verif_histoires.py`, essai scripté (`-VCHistoireEssai`), outils de `OUTILS_HISTOIRES.md` | Formats « lettre », « casse », « vieille affaire », « couplet » |
| Légende et rumeur | Souvenirs communs aux histoires (vrai ou faux), ragots de `dialogue.dll` | Deux jauges chiffrées ; couplets chantés selon l'état |
| Jack (50 ans), puis Felicity | Personnage au choix, Camille ou Rémy | Deux corps et deux voix de héros imposés |
| 1974 | Ville d'aujourd'hui : SUV, paraboles, climatiseurs, passants au téléphone, Katrina dans les règles | Voitures et passants d'époque, retrait des objets récents |

Le ton change aussi : `REGLES_HISTOIRES.md` demande un roman noir où tous les choix sont condamnables et des images dures. Ce scénario est un récit de gentleman cambrioleur, plus chaleureux. Les limites (aucune arme, aucun combat, aucun enfant) restent compatibles ; le reste de la page serait à réécrire.

## 8. Points à trancher (remarques de l'agent)

1. **Qui connaît le visage de Jack ?** Un mort célèbre ne peut pas se promener dans sa ville, ni se faire engager par sa fille. Proposition : il a toujours braqué masqué. Le public connaît le masque (celui que porte Felicity), et seuls la bande et Finch connaissent l'homme. « Se démasquer devant toute la ville » devient alors littéral.
2. **Gus se devine trop tôt.** C'est lui qui souffle le soupçon et le seul qu'on n'examine pas ; la fin le désigne par élimination. Proposition : le traiter comme les cinq autres dans l'acte 2 (il est déjà dans le tableau), avec un faux indice qui l'innocente, et semer une vraie piste que le joueur peut relever seul : après chaque visite, Gus ne demande jamais comment va le complice, seulement ce qu'il possède.
3. **Le doublon.** Pourquoi Gus, qui héberge Jack, ne le trouve-t-il pas ? Proposition : c'est la pièce que Jack fait sauter dans sa main depuis le prologue, sous les yeux du joueur. Gus croit qu'elle est restée chez un complice.
4. **Le guet-apens.** Jack est le pilote : où est la bande quand la voiture tombe dans le fleuve, et qu'a-t-il fait pendant trois semaines ?
5. **Ce que sait Ruby.** Si elle a maquillé le noyé pour sauver Jack, elle le sait vivant : sa « réaction devant un mort » est jouée. Sait-elle que le corps est celui de Finch ?
6. **La disparition de Finch** doit se voir pendant tout le jeu (avis de recherche, collègue qui reprend le dossier), sinon la troisième révélation tombe de nulle part.
7. **Acte 2 :** six fois « retrouver, réaction, coup, indice » risque de se répéter. Varier : un complice refuse, un autre ment, un autre est à faire évader.
8. **Baisser la rumeur.** Panache fait monter légende et rumeur ensemble : il faut un moyen de faire redescendre la seconde. Proposition : laisser attribuer un coup au faux Royal. On se cache, mais c'est la légende de Felicity qui grandit, pas la sienne.
9. **Montagne.** Remplacer par un lieu de Louisiane : les collines de Tunica au-dessus du fleuve (routes en corniche, dans le prolongement de la route du fleuve), ou une mine de sel d'Avery Island (les explosifs de Doc y ont un métier). La plage peut être Grand Isle ou la côte du Mississippi.
10. **Époque :** 1974 coûte cher en décor (voitures, passants, objets de façade). À décider avant d'ajouter des véhicules ou des habitants.
11. **Place par rapport au reste :** ce scénario remplace-t-il le quartier vivant (`QUARTIER_VIVANT.md`) et les histoires longues, ou s'y ajoute-t-il ? La tombe aux lettres peut reprendre les petites histoires telles quelles.
