# Découpage : comment on filme « Long Live Royal »

Pour toutes les scènes filmées. Demande de l'utilisateur (26/12/2026) : le niveau d'un grand film, avec de vrais mouvements de caméra **quand ils servent**. On prend des techniques, jamais un plan, une scène ou une image d'un film connu.

## Avant d'écrire un plan

Une ligne par scène, puis une par plan : **qui regarde, ce qu'il apprend, ce que le spectateur doit ressentir**. Un plan sans réponse est supprimé.
On cherche ensuite trois images qu'on n'oubliera pas. Le reste est simple pour qu'elles se voient.

## Les règles

1. **Une ligne entre deux personnes.** La caméra reste du même côté de la droite qui les relie, sinon ils ne se regardent plus. On ne la franchit qu'une fois, exprès, quand tout bascule ; pour changer de côté sans choc, passer par un plan de détail.
2. **Le visage avant la chose.** On voit celui qui regarde, puis ce qu'il voit.
3. **Couper sur celui qui écoute.** La réaction vaut souvent plus que la phrase (clé `pendant`).
4. **Le cadre se resserre avec l'enjeu.** Large au début, visages au milieu, détail au pire moment ; on rouvre à la fin. Ne pas donner le gros plan trop tôt : il ne sert qu'une fois.
5. **Un mouvement a une cause** : un geste, une découverte, une décision. Il commence après un temps d'arrêt (`depart`) et finit sur une image composée.
6. **Le plus dur se filme immobile.** Plus de mouvement, plus de musique, plus de coupe : on laisse durer.
7. **La lumière vient de quelque chose** : une lampe, la lune, un phare. Chaude sur les visages, froide derrière pour détacher les corps. Un visage peut rester à moitié dans l'ombre.
8. **Trois profondeurs** : quelque chose devant, le sujet, quelque chose derrière.
9. **Rimer.** Une image du début revient à la fin, changée.
10. **Le geste du joueur est un plan.** L'image attend, bouge à peine, et répond à chaque appui.
11. **Le son mène.** On entend souvent le plan suivant avant de le voir. Un silence se prépare en retirant les bruits un à un.
12. **Pas d'effet gratuit.** Deux ou trois mouvements forts par scène ; si on remarque la caméra avant le personnage, on l'enlève.

## Les outils (étape `film`, `docs/HISTOIRES.md`)

| Technique | Clés | Quand |
|---|---|---|
| avancée lente | `vers`, `duree` longue, `depart` | une idée fait son chemin |
| recul | `vers` plus loin | il reste seul |
| courbe, grue | `par` (point de passage) | arriver dans un lieu, le quitter |
| glisser le long d'un corps, d'un texte | `vers` et `regarde_fin` | découvrir en même temps que lui |
| perspective qui se creuse | avancer et ouvrir : `vers`, `champ_fin` | le sol se dérobe ; une fois par scène au plus |
| caméra portée | `epaule` 0,2 à 0,6 | effort, malaise ; 0 au plus dur |
| la netteté passe de l'un à l'autre | `flou`, `nettete`, `nettete_fin`, `bascule` | relier un visage et un objet |
| horizon penché | `roulis`, `roulis_fin` | doute, très peu (moins de 6 degrés) |
| vue de dessus | caméra au-dessus, presque à la verticale | un choix, un jugement, un corps |
| vue de l'intérieur | caméra dans la case, le coffre, le trou | ce qui s'ouvre et se referme |
| couper sur celui qui écoute | `pendant` | une phrase qui touche l'autre |
| image de film | `image` de l'histoire | grain, bords sombres, ombres froides, clairs chauds |

Aides toutes prêtes : `tools/histoires/film.py` (`visage`, `objet`, `courbe`, `portee`, `bascule`, `creuser`, `dessus`, `pendant`, `cote`).

## La scène du cercueil, comme exemple

- **Ce qu'elle raconte** : un homme vient reprendre un objet et découvre quelqu'un.
- **Les trois images** : les yeux de Jack dans le trou laissé par la première brique, vus de l'intérieur du tombeau ; la fente de lumière du couvercle, vue du cercueil ; le mort, le gant et Jack vus d'en haut au moment du choix.
- **La ligne** : caméra au-dessus du mort, d'un côté de Jack et de Léontine ; elle la franchit une seule fois, sur « Amos Finch » : à partir de là, ce n'est plus la même scène.
- **Le resserrement** : les plaisanteries en plans larges, la main en gros plan immobile, les trois questions de plus en plus serrées, puis on rouvre pour la prière.
- **La rime** : les briques qui s'ouvraient sur ses yeux se referment sur eux.
