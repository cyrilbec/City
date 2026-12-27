# Préparer la carte complète pour un monde de type RDR2

Écrit le 27/12/2026, d'après la documentation, `data/carte/` (devenu `monde/` le 27/12), les scripts Unreal et les captures `monde_final2`. L'éditeur n'a pas été lancé :
les mesures citées sont celles déjà notées dans le projet. Rien n'a été téléchargé ni construit.

## En bref

- **La surface est déjà là** : environ 75 km² à pied, 235 km de chemins, soit l'ordre de grandeur de la carte de RDR2 (estimations de joueurs).
- **Le contenu n'y est pas** : `L_Monde` est une maquette. 239 des 240 modèles du catalogue sont des formes provisoires (volumes unis, arbres en facettes),
  le sol n'a ni texture ni herbe.
- **Préparer au maximum**, c'est décider et éprouver maintenant, sur un petit morceau, tout ce qui coûterait cher à changer une fois la carte remplie :
  mémoire vidéo, déplacement rapide, heure et météo uniques, technique du sol, sauvegarde, vie à distance, budgets des modèles.
- **Le niveau de RDR2 dans son ensemble est hors de portée.** Un grand monde beau à parcourir, avec des lieux très soignés, ne l'est pas.

## État des lieux

| Domaine | Prêt | Manque |
|---|---|---|
| Terrain et découpage | 1 120 blocs de 500 m, sol à 2 m, construction incrémentale, limites, eau autour ; relief toujours chargé, visible de loin | matières photographiées, herbe, parois verticales ; grandes faces lisses ; la levée du fleuve a disparu dans la copie de la ville ; 124 chemins à travers un bâtiment |
| Chargement sans coupure | World Partition, vues lointaines (bâtiments et grands arbres jusqu'à 2,5 km), Vieux Carré en instance | **aucune mesure en mouvement sur `L_Monde`** ; bayou, fleuve, montagne encore sur leurs cartes (réunion en cours, Garden District d'abord) ; coût du sol toujours chargé (collisions, mémoire) non mesuré |
| Végétation | recettes par milieu, 229 000 pieds de sous-étage placés ; au bayou, cyprès, chênes, vent, feuillage Nanite | vrais arbres par espèce, herbe rase, lointains des arbres, végétation écartée au passage |
| Routes et eau | tracés, sentiers peints, 75 ouvrages placés (ponts, passerelles, bacs, gués) | ornières et bords, vrais ponts ; eau sans courant, écume, fond ni nage ; barques hors du bayou |
| Bâtiments et intérieurs | villages et fermes décrits un à un, gabarits couvrant 105 des 240 modèles ; intérieurs faits à la main (cathédrale, Napoleon House, commerces, manoirs, bayou) | les bâtiments de la grande carte sont des volumes ; **assembleur d'intérieurs à écrire** |
| Faune et foule | 806 fiches d'animaux, 62 000 places, environ 1 000 habitants avec foyer et métier ; foule native en ville ; 4 bêtes en jeu au village | 144 modèles d'animaux et leurs squelettes ; aucune vie dans `L_Monde` ; ni navigation en pleine nature, ni simulation à distance, ni routines |
| Sons | 158 sons de ville en synthèse, sons générés au bayou, recettes de fonds par milieu | fichiers des autres milieux, greffon pour la grande carte, voix des passants ; écoute en jeu à faire |
| Météo, heure, saisons | météo en ville, horloge au bayou, saison fixe par zone (décidé), règles de transition | **la ville n'a que jour et heure bleue, soleil fixe** ; plusieurs gestions de l'heure selon les zones ; ni neige ni météo selon le lieu et l'altitude |
| Jeu de base | marche, saut, objets, conduite, carte et boussole | **aucun cheval à monter** (un cheval CC0 avec squelette est déjà dans `assets/`, il a servi à la mule) ; sauvegarde du monde ; santé et chutes (ragdoll coupé) |
| Performances | `perf.py`, budgets par bloc dans `socle.json` | budget de mémoire vidéo par poste ; objectif unique d'images par seconde |
| Chaîne de production | tout sort des données, reconstruction par bloc, catalogue, contrôles, garde-fous d'animation | une seule session Unreal ; aucun essai de `L_Monde` empaqueté noté ; 18 profils de zone à l'état `ébauche`, sans photo de référence rattachée |

### Mesures qui commandent la suite

| Mesure (3440x1440, Qualité, 27/12) | Valeur |
|---|---|
| Campagne, avec des formes provisoires | 61 à 83 images/s, 7,2 à 13 Go de mémoire vidéo |
| Ville | 35 à 52 images/s, jusqu'à **15,5 Go sur 16** occupés sur la carte graphique (autant sans la grande carte). Mesure `nvidia-smi` : autres programmes compris. Le 23/12, le jeu seul prenait 9 à 12 Go rue Bourbon |
| Disque E: | 92 Go libres ; `out/` 77 Go, `assets/` 33 Go, `Content/` 21 Go |

Deux contradictions à lever : `docs/CARTE_FORMAT.md` refuse un bloc « construit » sous 55 images/s alors que la ville est à 35-52 ; et la condition
pour quitter le lot C1 (fluidité, mémoire, à-coups, disque) n'est pas remplie alors que la réunion des zones a commencé.

## Plan de préparation

### 1. Dès maintenant (sans attendre le secteur d'essai)

Dans cet ordre. « U » = occupe Unreal.

| # | Travail | U | C'est fait quand |
|---|---|---|---|
| 1 | Fixer l'objectif : résolution, images/s, mémoire vidéo maximale (décision ci-dessous) | | un seul chiffre partout, règle des 55 images/s alignée |
| 2 | **Bilan de mémoire vidéo de la ville, poste par poste**, puis réductions | U | ville sous 14 Go, images comparées avant et après |
| 3 | **Banc de traversée** : parcours automatiques à 1,4, 5 et 10 m/s à travers `L_Monde`, à-coups et mémoire notés | U | un tableau par trajet, rejouable après chaque changement |
| 4 | **Un seul ciel, une seule horloge, une seule météo**, lus par toutes les zones, ville comprise (vitraux, fenêtres et exposition sont réglés pour un soleil fixe) | U | même heure et même temps d'un bout à l'autre |
| 5 | **Cheval** : monter, pas, trot, galop, pentes. Il fixe la vitesse que le chargement doit tenir | U | aller-retour ville - monts sans coupure visible |
| 6 | Sauvegarde du monde : un format, des identifiants stables (ceux de `poses.json` existent) | U | position, heure, découvertes reprises après relance |
| 7 | Empaqueter `L_Monde` une fois (le 22/12, `Data/` manquait dans le paquet) | U | le jeu empaqueté a ses données |
| 8 | Nettoyer les données : chemins bouchés, flottants, levée, profils de zone complétés, photos de référence par zone | | contrôles sans alerte, 3 à 5 photos par zone |
| 9 | Contrat d'un modèle : triangles, textures, lointain, collision, sons ; **une dizaine de squelettes par famille d'animaux** partagés par les 144 | | écrit, vérifié par `modele.py` |
| 10 | Protéger le travail : copie de `assets/` hors de E: (hors dépôt : téléchargements, sons générés), place libérée dans `out/` | | copie faite et relue |

Le n° 2 passe avant tout ajout en ville. Les n° 3 à 7 se font avec les formes provisoires : c'est le bon moment.

### 2. Le secteur d'essai, puis ce qui en dépend

Le village du bayou est aujourd'hui essayé dans `L_Bayou`, à part : il juge les objets et les bêtes, pas la chaîne de la grande carte.
**Proposition : une fois les objets et bêtes jugés, le porter à sa place dans `L_Monde`** avec un bloc complet et sa transition, et y essayer
chaque système une fois : sol texturé et herbe, arbres réels, rive et eau, une maison où l'on entre, habitants avec une journée, sons, nuit et pluie,
cheval et barque, sauvegarde. Le bayou n'ayant ni pente ni neige, un second échantillon dans les monts.

Ne se décide qu'après ce jugement :

- la densité de végétation et le budget réel d'un bloc ;
- la technique du sol (le relief est en maillages Nanite, pas en « Landscape » : herbe et matières sont à notre charge ; essayer avant de texturer 1 120 blocs) ;
- animaux faits au code ou modèles libres téléchargés (au village, les modèles CC BY ont remplacé trois bêtes sur quatre) ;
- la forme de l'assembleur d'intérieurs ;
- la durée réelle de fabrication par élément, donc un calendrier sérieux.

### 3. Ensuite

1. **Fabriques** (lot C3) : sol, végétation, eau, bâtiments par style, intérieurs, familles d'animaux, sons, nécessaires de points d'intérêt. Une bande
   d'essai d'une zone à sa voisine doit être crédible.
2. **Zones une par une**, d'abord les existantes et les alentours de la ville (faubourgs, campagne, fleuve), puis la nature lointaine, les îles en dernier.
   Chaque zone sort avec : jugée par l'utilisateur, budgets tenus, parcours à cheval sans à-coup.
3. **Finitions** : carte, découvertes, sons, longs essais en jeu empaqueté.

## Risques

| Risque | Parade |
|---|---|
| Mémoire vidéo saturée dès qu'on ajoute habitants, textures ou arbres | n° 2, budgets contrôlés par bloc |
| À-coups à cheval | n° 3 et 5 avant les zones |
| 75 km² vides ou répétitifs | soigner les chemins, lieux et vues ; le reste par règles |
| Animation : 144 bêtes et les gens, au moins 4 passes chacun | familles de squelettes, gestes génériques, moins d'espèces d'abord |
| Une seule session Unreal : tout fait la queue | préparer hors Unreal, mesures et imports la nuit |
| Disque plein, pas de copie de ce qui est hors dépôt | n° 10 ; un disque de plus |
| Un système par zone (heure, sons, faune) qui ne se raccorde pas | systèmes communs avant les nouvelles zones |
| Fonctions jeunes du moteur (feuillage Nanite ; Fracture, véhicules Chaos en bêta ou expérimental ; greffon d'eau à essayer) | essai isolé avant d'en dépendre |
| Le jugement de l'utilisateur devient le goulot | lots courts, planches avant et après, priorités claires |

## Ordres de grandeur

| À produire | Quantité |
|---|---|
| Modèles du catalogue | 240 (1 réel), posés environ 122 000 fois |
| Animaux | 144 modèles et 99 variantes (4 bêtes en jeu au village) |
| Bourgs, hameaux, fermes | 115 |
| Points d'intérêt | 628 |
| Habitants | environ 1 000 |

Pour comparaison, RDR2 : environ 300 000 animations, 500 000 lignes de dialogue, 1 200 acteurs
([GamesRadar](https://www.gamesradar.com/red-dead-redemption-2-has-a-60-hour-story-500000-lines-of-dialogue),
[The Hollywood Reporter](https://www.hollywoodreporter.com/heat-vision/red-dead-redemption-2-cast-interview-how-new-western-was-made-1157998)),
des années de travail d'un très grand studio.

**Durées** (sessions d'agents ; extrapolation grossière des 25-27/12, où une zone a reçu sa première version en une journée ou moins, avec des défauts ;
à un facteur 2 près, sans le temps de jugement) :

- préparation de la partie 1 : 3 à 6 jours ;
- secteur d'essai au niveau visé dans `L_Monde` : 3 à 7 jours ;
- toute la carte, à un niveau convaincant mais bien moins dense que RDR2 : **2 à 4 mois de sessions presque continues**.

**Atteignable** : un monde continu de cette surface, des paysages variés, des villages distincts, une météo et une lumière belles, des lieux proches des
photos (Vieux Carré, intérieurs), des bêtes et des passants crédibles à distance.

**Hors de portée** : la richesse des animations et des comportements, un écosystème où tout réagit à tout, des centaines de personnages uniques avec voix,
un cheval du niveau de RDR2, la densité faite à la main partout. La demande du 26/12, « qualité supérieure à RDR2 au niveau visuel », peut se viser sur
des images fixes de lieux choisis, pas sur l'ensemble en mouvement.

## Décisions à prendre

1. **Où mettre le soin ?** Recommandé : 10 à 15 km² très soignés (ville, abords des chemins, villages, hauts lieux), le reste beau de loin.
2. **Objectif de fluidité ?** Recommandé : au moins 40 images/s calculées partout à 3440x1440 en Qualité (hors génération d'images), 14 Go de mémoire
   vidéo au plus, et la règle des 55 images/s corrigée.
3. **Le cheval avant les nouvelles zones ?** Recommandé : oui.
4. **Porter le village d'essai dans `L_Monde` avant de le juger « bon pour la carte » ?** Recommandé : oui.
5. **Téléchargements** (arbres, textures de sol, animaux, sons) : acceptez-vous que je vous les propose par lots (fichiers, source, licence, taille), au lieu
   d'un par un ? Rien sans votre accord.
6. **Disque** : ajouter un disque, ou vider une partie de `out/` ? Et où garder la copie de `assets/` ?

Sans décision mais utile : des photos de référence pour les zones qui n'en ont pas encore (nature lointaine, faubourgs, zone industrielle, îles).
