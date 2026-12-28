# Poser les zones naturelles dans Unreal avec un seul greffon (à écrire : rien n'est fait dans `unreal/`)

Principe : un greffon commun `VCNature`, **en Python d'éditeur seulement, sans C++**. Une zone naturelle = un dossier de données ; aucun code par zone.

## Ce qu'il lit (`out/zones/<nn>/`)

`donnees/` est écrit par `python tools/nature_zone.py <secteur.json>`, `ue/` par `tools/nature/export_fbx.py` (Blender).

| Fichier ou clé | Contenu | Pose |
|---|---|---|
| `ue/fbx/*.fbx`, `ue/manifeste.json` | un FBX par modèle et un `_loin`, origine au pied, couleurs de sommet `Col`, emplacements de matières `UE_*`, distances d'affichage | import dans `/Game/Nature/` ; une instance de matériau par `UE_*` |
| `ue/<arbre>_rameaux.json` + `nat_rameau_*.fbx` | arbres trop lourds pour un seul maillage (le grand chêne) : bois seul, quatre rameaux et leurs poses relatives à l'arbre | un HISM par variante de rameau, enfant de l'acteur de l'arbre |
| `donnees/secteur.json` : `poses[]` | `asset`, `nombre`, `blocs` {bloc : [début, nombre]}, `affichage_m` [proche, loin], `poses` en clair ou `fichier` | un acteur par (bloc, modèle), un `HierarchicalInstancedStaticMeshComponent` |
| `donnees/copies/<asset>.bin` | float32 x, y, z (m), angle (rad), échelle ; triées par bloc | conversion vers Unreal comme le socle (cm, même sens des axes) |
| `donnees/fond.json` | haies, arbustes et bosquets du paysage autour du secteur, dans la zone 09 | mêmes HISM, avec la version `_loin` seule |
| `retouches_relief[]` | xy, rayon, plat, hauteur | **toutes à 0 aujourd'hui : la carte fait foi**, rien à changer au terrain |
| `traces.pistes`, `traces.clotures` | points drapés | piste : maillage le long d'une spline (profil à deux ornières, `tools/nature/rendu.py:piste`) ; fils : splines fines sans collision |
| `propre.mares` | contour et niveau (creux naturel de la carte) | plan d'eau avec le matériau d'eau du socle |
| `propre.sol_fleurs` | image 1 m/px, emprise | couleur des coulées dans le matériau de terrain, **fondue avec la distance seulement (0 à 45 m, pleine à 170 m)** : peinte de près, elle se voit comme de la peinture |
| `vie.animaux`, `sons` | emplacements, horaires | données seulement |

Modèles à `aligne_sur_la_pente` (manifeste) : plaques de sol et herbe foulée, couchées sur la normale du terrain (tracé vertical au moment de la pose), puis tournées de `angle`.

## Étapes (dans cet ordre, chacune refaite seulement si son empreinte change)

1. Import des FBX et des instances de matériaux (incrémental, par date de fichier).
2. Végétation du socle : effacer ses copies dans `boite` (coréopsis, lupins, marguerites, rudbeckies épars, sinon doublons).
3. Copies : un HISM par bloc et par modèle ; `affichage_m` = distance de retrait ; `loin` = 0 : rien au-delà de `proche` ; `loin` = null : toujours affiché. Nanite pour les bois des arbres ; herbes et fleurs en LOD sans ombre portée au-delà de 30 m.
4. Sol : image des coulées, terre des chemins et boue de mare en couches du matériau de terrain ; texture d'herbe et de litière au grain fin (le tapis d'herbe s'arrête à 115 m).
5. Vent : déplacement des sommets (WPO) dans les matériaux feuille, herbe et pétale, coupé au-delà de 60 m.

## À prévoir

- Papillons du chêne : les grappes et plaques sont des copies fixes (`nat_monarques_*`), à accrocher aux points des branches ; ceux qui volent demandent un Niagara.
- Chiens de prairie, bisons, oiseaux : emplacements fournis, modèles et comportements à faire (`data/faune` commun).
- Mesurer avec `unreal/scripts/perf.py` : environ 11 900 copies par hectare (monts : environ 8 400), mais le tapis d'herbe et les touffes sont des feuilles à deux faces, donc beaucoup de surdessin. Premiers leviers : distance du tapis, puis densité de l'herbe haute.
