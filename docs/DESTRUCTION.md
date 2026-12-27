# Casse, réparation, êtres vivants

Décisions de l'utilisateur (26/12) : casse limitée à certains objets et aux véhicules ; animaux et adultes peuvent être blessés ; ce qui est cassé revient après quelques jours ; les enfants sont invulnérables.
Réglages : `monde/commun/destruction.json`. Drapeau `cassable` : fiche de l'objet dans `monde/catalogue/`. **Rien n'est encore codé dans le jeu** : seules les données sont prêtes.

## Ce qui se casse

| Objet | Matière | Comment |
|---|---|---|
| vitres, bouteilles, bocaux, lanternes et lampes | verre | Geometry Collection ou échange de maillage, éclats en particules |
| vaisselle, pots | céramique | Geometry Collection, tessons |
| caisses, tonneaux, clôtures de planches, petits meubles | bois | Geometry Collection (planches), échardes |
| voiture, camion, charrette, calèche, tramway, barque | par partie | voir ci-dessous |

Ne se cassent pas : bâtiments, murs, ponts, quais, végétation, relief (il ne se creuse pas), wagons, bac.

### Véhicules

Par parties nommées (liste par véhicule dans le catalogue, effets dans `destruction.json`) : vitres et phares (maillage brisé, lumière éteinte, éclats), pneus (à plat), roues (détachées), portières (pendantes ou arrachées), carrosserie (variante cabossée ou percée, décalques), moteur (panne). Barque : bordage (voie d'eau), bancs, gouvernail. Tramway : vitres, phares, portières et panne seulement, sans déraillement, tant que sa conduite reste simple.
Chaos casse des solides rigides, il ne plie pas la tôle : la bosse est une **variante de maillage** à modéliser, pas une déformation calculée.

## Réparation (après 3 jours de jeu, réglable)

- Un objet cassé revient quand 3 jours de jeu ont passé **et** que le joueur est à plus de 150 m **ou** ne regarde pas. Jamais à vue.
- Les débris s'effacent bien avant (90 s, ou au-delà de 60 m).
- La sauvegarde ne garde que : identifiant de l'objet, parties cassées, jour de la casse.
- Identifiant : `ids` dans `poses.json` de chaque bloc (modèle + position), stable tant que l'objet ne bouge pas de place dans les fiches.
- Techniquement : réparer = détruire l'acteur cassé et rendre visible l'instance d'origine.

## Êtres vivants

Seulement la place dans les données (`vie`, `blessure`, `reaction` à vide dans `vie.json` de chaque bloc) ; aucune mécanique.
Animaux et adultes : `vulnerable`, `ciblable`.

**Enfants : invulnérables.** Ni vie, ni blessure, ni cible. Aucun coup, tir, véhicule, chute d'objet, débris, chute, feu, eau ou animal ne peut les blesser. Chaque enfant porte `invulnerable: true`, `ciblable: false` ; `tools/socle_controle.py` arrête tout si un seul ne l'a pas.
Le code à venir devra le respecter par construction : pas de composant de dégâts sur la classe « enfant » ; la visée et l'aide à la visée les ignorent ; les débris ne les touchent pas (canal de collision) ; les véhicules s'arrêtent ou les contournent et ne leur transmettent aucun choc ; un test automatique le vérifie avant que la casse ou les armes soient activées.

## Ce que permet Chaos dans Unreal 5.9, et ses limites

Vérifié dans la documentation d'Epic et dans les fichiers du moteur installé (pas essayé dans le projet) :

- Une **Geometry Collection** se fabrique à partir de maillages statiques, à fracturer et grouper dans le mode Fracture ([guide](https://dev.epicgames.com/documentation/unreal-engine/geometry-collections-user-guide)). Les maillages sources doivent être fermés et ne pas s'interpénétrer. La casse vient des liens entre morceaux qui cèdent sous un choc ou un champ de forces ([aperçu](https://dev.epicgames.com/documentation/unreal-engine/destruction-overview)).
- **Nanite** est pris en charge sur les Geometry Collections ([doc Nanite](https://dev.epicgames.com/documentation/unreal-engine/nanite-virtualized-geometry-in-unreal-engine)), mais pas le translucide : les vitres brisées doivent passer sans Nanite.
- **Instances :** une copie dans un `InstancedStaticMeshComponent` ne se casse pas. Il faut, **au premier choc**, masquer l'instance et faire apparaître à sa place l'acteur cassable (chargé sans bloquer le jeu). C'est ce code (un greffon) qui reste à écrire.
- Avant la casse, un maillage « racine » peut remplacer les morceaux pour le rendu (*root proxy*, instancié avec `GeometryCollectionRootProxyRenderer`) ([optimisation](https://dev.epicgames.com/documentation/unreal-engine/chaos-destruction-optimization?application_version=5.6), page 5.6).
- Coût : limiter les morceaux simulés (*Remove on Break*, *Remove on Sleep*, `p.Chaos.Clustering.PerAdvanceBreaksAllowed`, `p.Clustering.ParticleReleaseThrottlingMaxCount`), fusionner les miettes, rendre les petits débris en particules Niagara. La documentation ne donne **pas** de budget chiffré : ceux de `destruction.json` sont des valeurs de départ à mesurer.
- Les greffons `Fracture` et `GeometryCollectionPlugin` sont marqués **bêta** en 5.9 et ne sont pas activés dans `VieuxCarre.uproject` ; `ChaosVehiclesPlugin` est **expérimental**.
- Je n'ai trouvé aucune fonction Python documentée qui fracture un maillage toute seule. L'atelier de modèles (`tools/kit3d/atelier.py`) produit déjà un FBX de morceaux : leur conversion en Geometry Collection est **à essayer** dans l'éditeur avant d'industrialiser.

## Budgets de départ (`destruction.json`)

4 objets qui se fracturent en même temps, 200 morceaux simulés, 2000 particules, 6 véhicules abîmés actifs ; au plus 400 cassables et 30 véhicules par bloc (aujourd'hui : au plus 20 et 14).
