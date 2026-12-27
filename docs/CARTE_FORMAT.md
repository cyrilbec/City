# Spécification de la grande carte : le format

Demandé le 26/12/2026 : « spécifier la carte complète, section par section, avec une description précise de chaque bloc [...] il faut que les transitions soient parfaites et invisibles pour le joueur. [...] puis on itère pour préciser et ajouter les spécifications de tous les points d'intérêts ». Plan d'ensemble : `docs/CARTE.md`.

État : **format proposé, à valider** ; un seul bloc décrit en exemple (V21, l'Esplanade).

## La règle qui rend les raccords invisibles

**Un bloc sert à décrire et à se repérer. Rien n'est fabriqué bloc par bloc.**

1. Relief, eau, sol, végétation, météo, sons et faune sont des nappes continues sur toute la carte, lues à la position du monde. Aucune ne recommence à la limite d'un bloc.
2. Un bloc ne peut donc pas fixer un sol, une densité de plantes, une météo ou une saison : ces valeurs viennent des profils de zone, fondus sur 500 à 800 m.
3. Ce qu'un bloc ajoute (accents, chemins, objets) est placé en coordonnées du monde, peut déborder chez le voisin, et commence toujours par un fondu d'au moins 30 m.
4. Les tirages au hasard dépendent de la position, pas du bloc : ni répétition ni couture.
5. Le chargement d'Unreal a ses propres cases, sans rapport avec ces blocs : préchargement et vues lointaines cachent les arrivées (à vérifier dans le lot C1).

## La règle des chemins

Demandé le 26/12 : des sentiers « un peu partout ».

1. Hors des rues des villes, on trouve un chemin à moins de **250 m** de tout point praticable ; **500 m** dans le sauvage (hautes montagnes, fjords, Monts de la Brume, gorges, Terres Rouges, bayou, delta, tourbières) et sur les terres qu'on n'atteint qu'en bac. Praticable : au sec, sous 900 m, pente de moins de 45 degrés.
2. Trois rangs : **chemin de terre** carrossable, **sentier**, **sente** à peine visible.
3. Des boucles plutôt que des culs-de-sac ; chaque lieu et chaque point d'intérêt est desservi ; deux zones voisines sont reliées par plusieurs trajets.
4. L'eau se franchit par un **pont de bois**, un **gué**, une **passerelle de planches** ou un **bac** ; la pirogue suit les chenaux.
5. Le tracé est calculé une fois pour toute la carte (`tools/carte_sentiers.py`), jamais bloc par bloc : il suit le terrain, fait des lacets dans le raide, est peint au sol et écarte la végétation. La matière et les ouvrages de chaque zone sont dans la couche `chemins` de son profil.
6. L'outil refuse une zone dont moins de 80 % du terrain praticable est à portée d'un chemin.

## La grille

- Blocs de **500 m** de côté : environ 6 minutes de marche, 1 à 2 découvertes, plus petit que la plupart des transitions.
- Nommés comme sur un plan : colonne A à AH (d'ouest en est), ligne 1 à 29 (du nord au sud). Plan : `out/carte/grille_blocs.png`.
- 577 blocs jouables et 118 de décor (muraille, rivages) ; la pleine mer n'est pas spécifiée.

## Trois niveaux, trois fichiers

| Niveau | Fichier | Contenu | Écrit par |
|---|---|---|---|
| Zone (17) | `monde/zones/NN_nom/ambiance.json` | saison, haut lieu, flore, faune, moment, couches détaillées, photos de référence | à la main |
| Bloc | `monde/commun/blocs/<ID>.json` | ce qui est propre à cet endroit | à la main, seulement pour les blocs précisés |
| Zone ajoutée | `monde/commun/zones_ajoutees.json` | contour et fondu (jamais une liste de blocs), saison, haut lieu | à la main |
| Point d'intérêt | `monde/zones/NN_nom/lieux.json`, clé `points` | un catalogue unique rangé par zone, chaque point avec sa position | à la main |
| Mesures | `out/carte/blocs_mesures.json` | altitude, eau, zones, saisons, tracés, raccords, constructions, voisins | recalculé depuis la carte |

Un bloc sans fichier a déjà sa fiche : les mesures et une phrase tirée d'elles. Les points d'intérêt ne sont pas recopiés dans les blocs : ils y apparaissent par leur position.

### Un fichier de bloc

| Clé | Contenu |
|---|---|
| `id`, `nom` | repère du bloc et nom d'usage |
| `etat` | `ébauche`, `précisé`, `validé` (par l'utilisateur), `construit` |
| `description` | ce que le joueur traverse, en quelques phrases |
| `vue`, `sons` | ce qu'on voit au loin, ce qu'on entend |
| `accents` | `nom`, `xy` (cercle) ou `ligne` (bande), `rayon`, `fondu` (30 m au moins), `ce_qui_change` |
| `chemins` | `nom`, `points` |
| `vues` | `depuis`, `vers`, `ce_qu_on_voit` : les points de vue à soigner et à capturer |
| `controle` | `date`, `captures`, `images_par_seconde` : preuve exigée pour l'état `construit` |

Toute autre clé est refusée. Positions en mètres, x vers l'est, y vers le nord.

### Un point d'intérêt

`id`, `nom`, `niveau` (`haut_lieu`, `lieu`, `decouverte`), `zone`, `xy`, `rayon`, `contenu` (ce qu'il y a), `vie` (ce qui s'y passe, sans histoire ni mission), `etat`.

Dans `lieux.json`, le fichier est celui de la zone qui contient `xy` ; `zone` s'y écrit `milieu`, et `ordre` garde le rang (ne pas le changer ;
une nouvelle entrée n'en a pas). Lecture : `tools/commun/donnees.py`.

## Barre de qualité

Demandé le 26/12 : « le générateur de bloc doit permettre la même qualité que les blocs déjà implémentés. Qualité supérieure à RDR2 au niveau visuel. »

Le format décrit ; la construction (lots C1 à C3 de `docs/CARTE.md`) fabrique. Elle ne doit rien simplifier par rapport aux zones faites à la main :

| Couche (profil de zone) | Exigence |
|---|---|
| `sol` | matières photographiées, plusieurs mêlées, relief de près, mouillure et flaques selon le temps |
| `arbres`, `arbustes`, `herbes` | plusieurs modèles et tailles par espèce, géométrie fine (Nanite), aucune copie alignée |
| `litiere_bois_mort`, `rochers` | feuilles, branches, pierres : le sol n'est jamais nu à hauteur d'œil |
| `eau` | reflets, profondeur, rives travaillées |
| `vent`, végétation | le feuillage bouge, pas les troncs ; la végétation s'écarte au passage |
| `meteo` | brume, pluie, neige, poussière selon le lieu, l'heure et le menu |
| `comportements_faune`, `sons` | animaux qui réagissent au joueur, sons placés dans l'espace |
| `chemins` | trois rangs, matière au sol photographiée, bords mangés par les plantes, ouvrages et repères ; années 1920 |

L'outil refuse :
- un bloc `validé` si le profil d'une de ses zones a une couche vide ;
- un bloc `construit` sans points de vue, sans captures ou sous 55 images/s.

Aucun outil ne juge la beauté : chaque bloc construit est comparé, à hauteur d'œil, aux zones existantes et aux photos, puis montré à l'utilisateur.

**Bloc témoin (proposé) :** construire V21 au niveau visé avant tout le reste, le juger, mesurer son coût, puis seulement étendre.

## L'outil

```bash
python tools/carte_blocs.py              # mesures, plan quadrillé, vérifications
python tools/carte_blocs.py --fiche V21  # la fiche lisible d'un bloc
```

Il sort en erreur si : une clé est inconnue, un accent n'a pas son fondu, un point d'intérêt tombe hors de la carte, de l'automne touche du printemps, ou une zone manque de chemins.

Les raccords (route, voie ferrée, sentier, rivière) sont calculés une fois sur le tracé entier : les deux blocs voisins portent le même point, au mètre près.

## Comment on itère

1. Valider ce format.
2. Préciser les 17 profils de zone (ils donnent leur allure à tout le reste).
3. Décrire les blocs d'une zone, en commençant par ses transitions, puis ses lieux.
4. Remplir le catalogue des points d'intérêt, zone par zone.
5. Relire avec l'utilisateur ; `etat` passe à `validé`, puis à `construit` après captures.
