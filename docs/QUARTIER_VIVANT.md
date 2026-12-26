# Le quartier vivant : conception

> **En sommeil depuis le 26/12/2026** : le jeu est une balade libre, le moteur `VCHistoires` est retiré du projet. Dernier état : branche locale `archive/long-live-royal`.

Demandé le 25/12/2026 : un bac à sable où l'on ne s'ennuie pas et qui se renouvelle en jouant.
État : **proposition, rien n'est codé**. Les nombres (durées, seuils, montants) sont des points de départ à régler au banc d'essai.

## 1. L'idée

On loue une chambre rue de Chartres, sans argent ni amis. Les habitants ont des dettes, des secrets et des envies qui se heurtent, avec ou sans nous. On devient celui ou celle qu'on vient voir quand on a un problème.

**La promesse : ce qui arrive aujourd'hui vient de ce qui s'est passé hier.**

Cinq règles tranchent tous les cas douteux :

1. **Le quartier vit sans le joueur.** Ne rien faire est un choix, et il a des suites.
2. **Tout a une cause.** Aucun événement important ne tombe du hasard ; le joueur peut remonter à l'origine.
3. **Personne ne sait tout.** Chacun agit d'après ce qu'il a vu ou entendu, même si c'est faux.
4. **Toute suite se voit** : boutique fermée, chaise vide, regard changé.
5. **Les règles décident, les textes sont écrits d'avance.** Aucun modèle de langage en jeu (décision de l'utilisateur).

Le ton et les limites de `REGLES_HISTOIRES.md` restent valables : roman noir, aucun bon choix signalé, aucune arme montrée, aucun combat, aucun enfant mêlé à l'intrigue.

## 2. Ce que fait le joueur

**Une journée** compte quatre créneaux : matin, après-midi, soir, nuit. Environ 8 minutes chacun, soit une demi-heure par jour. Dormir ou s'asseoir passe au créneau suivant.

| Boucle | Durée | Contenu |
|---|---|---|
| Courte | 5 à 10 min | Remarquer quelque chose, s'en mêler, voir la réaction |
| Moyenne | 1 jour | Choisir où être : on ne peut pas être partout |
| Longue | 1 semaine | Une affaire se noue, éclate, laisse le quartier différent |

**Comment on apprend qu'il se passe quelque chose :** une dispute entendue, une porte close, une lettre sous la porte, un habitant qui vient nous trouver, une rumeur chez la pâtissière. Pas de points d'exclamation sur la carte. Le carnet (touche J) note seulement ce que le personnage sait, et de qui il le tient.

**Ses moyens d'agir**, presque tous déjà dans le jeu :

| Verbe | Existant réutilisé (`VCHistoires`) |
|---|---|
| Écouter, questionner, mentir, menacer | `parler`, choix à temps |
| Suivre quelqu'un | `filer` |
| Entrer sans permission | `infiltrer` |
| Fouiller, trouver une preuve | `examiner`, `chercher` |
| Livrer, rendre, voler | `prendre`, `porter`, `donner` |
| Rattraper, s'échapper | `poursuivre`, `fuir` |
| **Prêter, payer, vendre un secret** | à créer |
| **Promettre** (et tenir ou non) | à créer |

**Ce qu'il gagne** ouvre des possibilités, jamais des points de force : de l'argent, une clé, un service dû, un secret, plus tard un local ou un véhicule.

**Aucune jauge morale.** Chaque habitant garde envers le joueur trois valeurs cachées : confiance, crainte, dette de service. On les devine à son accueil.

## 3. Comment le quartier pense

### Ce qu'on enregistre

| Élément | Contenu |
|---|---|
| Habitant | argent, humeur, but du moment, lieu par créneau, trait dominant, état (présent, parti, caché, arrêté) |
| Lien | de A vers B : affection, confiance, crainte (de −3 à +3) ; pas forcément réciproque |
| Dette | qui, à qui, combien, échéance, gage |
| **Fait** | ce qui est vrai, qui le sait, qui le croit à tort, preuve éventuelle (un objet, dans un lieu) |
| Promesse | qui, à qui, quoi, avant quand |
| Lieu | propriétaire, exploitant, ouvert ou fermé, objets |
| Journal | chaque événement avec **sa cause** : c'est lui qui permet d'expliquer et de contrôler |

### À chaque créneau

1. Les échéances tombent : dettes, promesses, rendez-vous.
2. Chaque habitant voit ce qui se passe là où il est, et les faits circulent.
3. Chacun choisit une action parmi celles possibles, selon son but, son trait et ses liens. Une part de hasard, à graine fixe, départage les actions proches.
4. Les actions sont appliquées et inscrites au journal.
5. Le **metteur en scène** (section 5) choisit ce que le joueur pourra rencontrer.

### Les actions des habitants : 16 pour l'essai

- **Argent :** travailler, emprunter, rembourser, réclamer, vendre un bien, voler.
- **Secrets :** confier, répandre, faire chanter, chercher une preuve, détruire une preuve.
- **Liens :** aider, se disputer, se réconcilier.
- **Issue :** demander au joueur, disparaître.

Exemple de règle :

```json
{"action": "faire_chanter",
 "si": ["sait(moi, F)", "nuit_a(F, cible)", "argent(moi) < 200", "affection(moi, cible) <= 0"],
 "poids": {"trait:calculateur": 3, "crainte(moi, cible)": -2, "preuve(moi, F)": 2},
 "effets": ["dette(cible, moi, 300, +2 jours)", "crainte(cible, moi) +2", "affection(cible, moi) -3"],
 "situation": "dette"}
```

### Les rumeurs

Un fait passe entre gens qui se croisent et se font assez confiance. À chaque passage, il peut perdre un détail ou se tromper de personne. Le joueur peut donc lancer une rumeur fausse, l'arrêter, ou en être victime. Le principe existe déjà dans `dialogue/src/ragots.rs` (cercles, délai d'un à trois jours) ; il faut l'étendre aux faits entre habitants.

## 4. L'essai : une rue, dix habitants, sept jours

**Le lieu :** la rue de Chartres, à l'est de la cathédrale, entre x = 82 m et x = 219 m. Sur ces 137 mètres se trouvent tous les genres de commerces utiles et des logements, tous déjà ouvrables. Les numéros sont ceux de `Data/commerces.json`.

| Habitant | Lieu | Veut | Secret | Trait |
|---|---|---|---|---|
| **Séraphin Dugas**, 52 ans, patron du bar | 448 | Sauver son bar | A vendu deux fois la même part du bar | fier |
| **Noémie Dugas**, 47 ans, fleuriste, sa femme | 445 | Partir | Met de l'argent de côté depuis trois ans | patiente |
| **Maxence Verret**, 38 ans, disquaire | 444 | Se refaire aux cartes | Aime Noémie ; ils se voient la nuit | impulsif |
| **Ophélie Castille**, 29 ans, serveuse et chanteuse au bar | 448, loge au 447 | Chanter, ne plus fuir | Vit sous un faux nom pour échapper à son mari | méfiante |
| **Augustine Robichaux**, 68 ans, antiquaire, prête sur gages | 451 | Ne rien perdre, surtout la face | Vend des objets volés | calculatrice |
| **Joséphine Melançon**, 57 ans, pâtissière | 450 | Être indispensable | Son bail est un faux, fait par Augustine | bavarde |
| **Barnabé Guillory**, 61 ans, libraire | 470 | Qu'on le remarque | Écrit les lettres anonymes de la rue | rancunier |
| **Lazare Picou**, 44 ans, homme à tout faire | loge au 449 | Rembourser, redevenir honnête | A gardé un double de toutes les clés | loyal |
| **Rodrigue Savoie**, 49 ans, promoteur | loge au 469 | Acheter toute la rue | Paie quelqu'un pour effrayer les commerçants | calculateur |
| **Théodora Lacaze**, 55 ans, policière du quartier | patrouille | Finir sa carrière proprement | A touché de l'argent d'Augustine | droite |

Certains de ces noms de famille servent aussi aux passants tirés au sort (`dialogue/src/passant.rs`) : les en retirer au lot Q4.

**Tensions de départ :**

- Séraphin doit 4 000 $ à Augustine, dus au jour 5. Il l'ignore : elle a promis de céder la créance à Rodrigue.
- Lazare doit 600 $ à Augustine, qui le tient par là.
- Joséphine sait que Noémie sort la nuit, pas avec qui.
- Barnabé a vu Maxence et Noémie ensemble.
- Théodora cherche d'où viennent des bijoux volés ; ils sont dans l'arrière-boutique d'Augustine.

**D'une partie à l'autre**, la graine change deux secrets, les montants, l'homme de main de Rodrigue et plusieurs liens. Connaître une partie ne donne donc pas la solution de la suivante.

### Les trois types de situations

Une situation est une **trame à trous** remplie par l'état du quartier. Elle ne se déclenche que si ses conditions sont vraies.

| | Dette | Secret | Disparition |
|---|---|---|---|
| **Naît quand** | une échéance ne peut pas être payée | quelqu'un apprend un fait qui peut nuire | un habitant fuit, se cache ou est arrêté |
| **On l'apprend par** | une dispute, une demande d'aide | une lettre, une confidence | une boutique close, un proche inquiet |
| **On peut** | payer, négocier, voler le gage, prévenir, laisser faire | se taire, prévenir, vendre, trouver ou détruire la preuve | chercher, retrouver, ramener, couvrir la fuite, mentir |
| **Scènes de jeu** | infiltration, livraison, dialogue | filature, fouille, dialogue | enquête, filature, poursuite |
| **Peut provoquer** | vol, vente du commerce, disparition | chantage, rupture, vengeance | commerce vacant, soupçon, nouvelle dette |

Chaque type a au moins **six variantes de déroulement** et **quatre issues**, dont une si le joueur ne vient pas. La dernière ligne fait tourner l'ensemble : une situation en provoque une autre.

### Une semaine possible

Exemple écrit à la main pour fixer l'intention, pas une sortie du simulateur.

| Jour | Sans le joueur | Ce que le joueur peut changer |
|---|---|---|
| 1 | Augustine réclame ses 4 000 $. Séraphin renvoie Ophélie plus tôt pour économiser. | Entendre la dispute ; prêter de l'argent ou non |
| 2 | Barnabé glisse une lettre anonyme à Séraphin : « Demandez à votre femme où elle va. » | Voir Barnabé la déposer ; prendre la lettre |
| 3 | Séraphin charge Lazare de suivre Noémie. | Être engagé à sa place, et choisir quoi rapporter |
| 4 | Lazare découvre Maxence, n'ose rien dire, vend l'information à Augustine. | Arriver avant lui, ou acheter son silence |
| 5 | Échéance. Augustine cède la créance à Rodrigue. | Voler la reconnaissance de dette ; prévenir Séraphin |
| 6 | Noémie disparaît avec ses économies. On accuse Maxence. | La retrouver ; la ramener, l'aider ou mentir |
| 7 | Le bar ferme. Rodrigue met un panneau. Ophélie n'a plus de travail. | Ce qui reste dépend de tout ce qui précède |

Si l'on prend la lettre du jour 2, Séraphin ne soupçonne rien. Noémie peut rester, Barnabé cherche qui l'a vu, et l'on détient un secret que personne ne sait qu'on a.

## 5. Le metteur en scène : contre l'ennui

Il **ne crée aucun événement**. Il choisit, parmi ce que la simulation produit, ce que le joueur croise, et retarde ce qui tomberait mal.

- **Rythme :** après deux créneaux calmes, il rapproche du joueur une situation déjà mûre ; après un moment fort, il laisse un créneau de repos.
- **Charge :** trois affaires ouvertes au plus.
- **Variété :** jamais deux fois de suite le même type de scène ; une variante déjà vue attend au moins sept jours.
- **Goûts :** si le joueur ignore les filatures, il lui en propose moins, sans les supprimer.
- **Conséquences :** un choix important doit avoir un effet visible en deux jours au plus.
- **Filet :** le joueur ne se retrouve jamais sans rien à faire ; il reste toujours un petit travail pour gagner sa vie.

## 6. Comment il se renouvelle après la première semaine

1. **Les gens changent.** Un départ laisse un commerce vide ; un nouvel habitant arrive avec son passé, ses dettes et un secret.
2. **Les places changent.** La serveuse peut reprendre le bar, le prêteur se retrouver débiteur. Mêmes règles, autres rapports.
3. **Le joueur change.** Locataire, puis créancier, puis propriétaire : on vient lui demander, puis on commence à le craindre.
4. **Les saisons changent les règles** pendant quelques jours. Canicule : disputes. Mardi gras : masques et foule. Ouragan : fuites et pillage. Élection : promesses et pressions.
5. **Les histoires écrites servent de temps forts.** Elles deviennent accessibles selon l'état du quartier, et leurs fins y entrent par les souvenirs `fini.<id>.fin.<fin>`, déjà enregistrés.

**Limite à connaître :** les règles recombinent, elles n'inventent pas. Au bout d'un moment, le joueur reconnaît les trames. La durée de vie dépend donc du nombre de trames, d'actions et de secrets, qu'on doit pouvoir ajouter sans recompiler.

## 7. Ce que disent les gens

- **Répliques écrites à l'avance**, rangées par intention (réclamer, avouer, nier, supplier, remercier…), par humeur et par personnage. Pour l'essai : 10 habitants × 20 intentions × 3 variantes, soit **600 répliques**, plus une centaine sur les faits précis.
- **Texte seul d'abord.** Les voix ne sont générées qu'une fois l'essai jugé bon.
- Une voix enregistrée ne peut pas insérer un nom variable : les répliques qui nomment quelqu'un sont enregistrées pour chaque nom possible, les autres disent « lui », « cette femme », « votre ami ».
- **Pas de conversation libre** : on parle toujours par choix, avec le lecteur de dialogues des histoires (`VCRecit`).

## 8. Réalisation

| Partie | Où | Rôle |
|---|---|---|
| Moteur | `quartier/` (Rust, `quartier.dll`) | État, règles, rumeurs, metteur en scène, sauvegarde. Aucun lien avec Unreal |
| Données | `unreal/VieuxCarre/Data/quartier/` | `habitants.json`, `actions.json`, `situations.json`, `repliques.json` |
| Banc d'essai | `quartier/src/bin/banc.rs` | Joue des centaines de semaines, écrit un rapport |
| Version texte | `quartier/src/bin/jouer.rs` | Une semaine jouable au clavier, sans Unreal |
| Greffon | `Plugins/VCQuartier` | Horloge, placement des habitants, portes, traces visibles |
| Scènes | `VCHistoires` | Joue la situation choisie |

Le Rust reprend la méthode de `dialogue.dll` : **un seul moteur** pour le banc, la version texte et le jeu, donc pas de règles écrites deux fois.

**À régler dans Unreal :**

- **Heure :** le bayou, le Garden District et la route du fleuve ont une heure réglable ; dans le Vieux Carré, les histoires ne savent que basculer jour ou nuit. L'essai se contente de cette bascule (matin et après-midi de jour, soir et nuit de nuit). Une lumière continue viendra plus tard.
- **Horloge commune :** `VCQuartier` en est le maître et la transmet à ce qui sait déjà la recevoir : `ReglerMoment` (dialogues), `ReglerHeureFoule` (foule), `ReglerHeure` (sons).
- **Situations :** `VCHistoires` lit aujourd'hui des dossiers écrits. Il lui faudra accepter une histoire remplie en mémoire. C'est le point technique le plus incertain, à essayer en premier.
- **Habitants :** ils ne sont simulés dans l'espace que près du joueur ; ailleurs, le moteur connaît seulement leur lieu.
- **Sauvegarde :** `Saved/Quartier/`, à chaque créneau. `vc.quartier 0` coupe tout ; la balade libre reste intacte.

## 9. Vérifier que ce n'est pas ennuyeux

**Le banc** joue 500 graines avec trois joueurs simulés (absent, serviable, profiteur) et doit rester sous une minute.

| Mesure | Seuil de départ |
|---|---|
| Situations proposées par semaine | 5 à 10 |
| Part du type le plus fréquent | moins de 50 % |
| Événements communs entre deux semaines (médiane) | moins de 50 % |
| Situations causées par un événement précédent, dès le jour 3 | plus de 60 % |
| Même graine, joueurs différents : événements qui changent | plus de 40 % |
| Habitants encore là au jour 7 | au moins 6 sur 10, dans 90 % des semaines |
| Habitants mêlés à une affaire | chacun dans au moins 30 % des semaines |
| Blocages, contradictions, faits sans cause | 0 |

Ces mesures détectent la répétition et l'incohérence, **pas le plaisir**. Il faut donc aussi lire dix semaines tirées au hasard, puis jouer.

**La question qui décide :** au soir du jour 7, a-t-on envie de savoir ce qui se passe le jour 8 ?

## 10. Étapes

| Lot | Contenu | Fini quand |
|---|---|---|
| Q1 | Moteur, dix habitants, 16 actions, rumeurs | une semaine sans joueur se lit comme une histoire |
| Q2 | Trois situations, metteur en scène, banc | les seuils ci-dessus sont tenus |
| **Q3** | Version texte jouable, répliques des dix habitants | **l'utilisateur a joué deux semaines : on continue, on corrige ou on arrête** |
| Q4 | `VCQuartier` : horloge, habitants placés, portes, traces ; une situation « dette » entière | elle se joue dans la rue avec deux issues différentes |
| Q5 | Situations « secret » et « disparition », argent, promesses, carnet | la semaine entière se joue dans Unreal |
| **Q6** | Voix, réglages | **deux parties donnent deux semaines différentes, et l'on veut jouer le jour 8** |
| Ensuite | Nouvelles trames, arrivées et départs, saisons, autres rues, bayou et Garden District | |

Q1 à Q3 se font sans Unreal : ils n'attendent pas le verrou et coûtent peu si l'idée ne prend pas.

**Hors de l'essai :** saisons, achat d'un local, véhicules, autres rues, nouveaux habitants, lumière continue.

## 11. Risques

| Risque | Parade |
|---|---|
| On ne comprend pas ce qui arrive | Chaque événement garde sa cause ; carnet clair ; traces visibles |
| Tout s'effondre en trois jours | Mesure « encore là au jour 7 » ; actions de réconciliation et d'aide |
| Les scènes se ressemblent | Variantes et délai avant de revoir une trame ; lieux et horaires différents |
| Les répliques sonnent creux | Écrites par personnage, pas par rôle ; jugées en version texte avant les voix |
| Une infiltration tombe dans un lieu mal préparé | Rondes et cachettes préparées une fois par lieu, contrôlées par `verif_histoires.py` |
| Le chantier grossit | Une rue et dix habitants jusqu'à la fin de Q6 |

## 12. Choix proposés, à confirmer

1. **Le joueur :** Camille ou Rémy, nouveau dans la rue, sans passé écrit.
2. **La mort :** aucun habitant ne meurt pendant l'essai ; ils partent, se cachent ou sont arrêtés.
3. **L'échec :** pas de fin de partie. Sans argent, on dort au bar et l'on doit un service.
4. **La sauvegarde :** automatique et unique, pour que les choix comptent.
5. **La première semaine :** libre dès le début, sans tutoriel ; la dispute du jour 1 a lieu sous la fenêtre du joueur.
