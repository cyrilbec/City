# Intégration de l'intérieur dans la ville : ce qu'il reste à faire

Préparé le 17/12/2026, sans rien appliquer dans `blender/` : un autre agent travaille sur la ville. Ce document liste
les changements à faire dans `blender/interieur.py` au moment de l'intégration, avec les valeurs trouvées en lisant
`interieur.py`, `cathedral.py`, `build_city.py`, `details.py` et `materials.py`.

**Appliqué le 17/12/2026 au soir** (le reste du document est le plan de départ, gardé pour mémoire) :
- l'éclairage vient de `modele/eclairage.py` (`lampes(col, plan, M, facteur, prefixe)`), commun à `rendu_cycles.py`
  et à `interieur.py` ; les 16 lampes de 6000 W ont disparu ;
- le facteur est 2^(−0,25 − `interieur.EXPOSITION`), où `build_city.py` met dans `EXPOSITION` l'exposition des vues
  `entree`/`orgue` plus le ciel HDR s'il est chargé (−2,4 + 3,7 = 1,3, facteur ≈ 0,34 ; sans `assets/` : −2,4, facteur ≈ 4,4).
  Le K ≈ 4,4 du § 2 ne vaut donc que sans `assets/` ;
- `entree` et `orgue` prennent l'aspect « AgX - High Contrast » de la mise au point, les autres vues gardent « Medium High Contrast » ;
- vitraux : dans la ville, le verre transparent de la coque devient une émission (`interieur.vitraux_lumineux`) ;
  les fenêtres de `cathedral.py` restent telles quelles (verre « stained » opaque, qui cache l'écart de taille vu du dehors) ;
  les fenêtres de galerie de la ville sont aveugles de l'intérieur.

Repères : un point (x, y, z) du plan (`plan_modelisation.json`) est en (s = x, d = y + 0,5, z + 0,5) dans le repère de
la nef de `cathedral.py` (`interieur.SEUIL`). La ville place le plan avec `MI = MF @ Translation(0, 0,5, 0,5)`.

## 1. Déjà fait dans la coque (plan et `build_coque.py`)

| Objet | Avant | Après | Raison |
|---|---|---|---|
| Niche de sainte Thérèse (`niche_therese.position.y`) | y = 3,0 | y = 11,75 | elle était dans la tour d'angle droite (octogone plein, centre plan (12 ; 1,85), apothème 2,6 : face vers la nef à y ≈ 4,45) |
| Plaques Bienville et Jaricot | ± 1,9 m de la niche | ± 1,5 m (`HYPOTHESES["niche_plaques_ecart"]`) | elles tiennent entre les vitraux de y 8,875 et 14,625 |
| Rack de cierges gauche | (−9,3 ; 3,0) | (−9,3 ; 4,0) | premier y hors de l'octogone de la tour gauche à x = −9,3 |
| Rack de cierges droit | (11,3 ; 3,0) | (11,3 ; 11,75) | il reste sous la niche, comme sur Shrine_to_Our_Lady |
| Bancs du bas-côté droit | 40 rangées | aucun banc entre y 10,3 et 13,3 (`bancs.rangees.y_libre_bas_cote_droit`) | dégager la niche et le rack (l'espace devant la niche est libre sur la photo) ; 151 bancs au lieu de 154 |

Pourquoi pas plus près de l'entrée : la travée entre la tour et le premier vitrail (y 4,45 à 8,1) mesure 3,7 m,
alors que la niche et ses deux plaques demandent 4,3 m. Sur la photo, les plaques sont sur un mur perpendiculaire,
dans un renfoncement. Ce mur serait ici la face de la tour, qui n'existe pas dans la coque seule (les plaques
flotteraient dans les rendus de la coque).

Vérifié avec le script de compatibilité (lecture seule de `interieur.py`, sans construire la ville). Les deux racks
de cierges, la niche et la statue de sainte Thérèse sont maintenant entièrement dans l'enveloppe. Il reste 22 objets
à rogner, tous des murs, sols, plafonds et la voûte. Aucune copie liée ne sort de l'enveloppe, et tous les objets
sont des maillages sans rotation ni échelle.

## 2. Éclairage permanent (à mettre dans `interieur.py`, à la place des lignes 196 à 203 et de `PUISSANCE_LUSTRE`)

Aujourd'hui : 16 lampes ponctuelles de 6000 W, au centre des lustres.

À la place, reprendre l'éclairage validé de `references/cathedrale_st_louis/modele/rendu_cycles.py` (`LUMIERE` v2 et v3,
fonction `eclairer`). Toutes les positions sont dans le repère du plan, à passer par `MI @`. Les spots se visent
après la transformation, la nef étant tournée de `F.angle`.

| Lampe | Type | Position (plan) | Puissance (rendu de la coque) | Couleur | Réglages |
|---|---|---|---|---|---|
| 16 lustres | POINT | (x, y, z + 0,55 h) de `lustres.instances`, h = `lustres.dimensions.hauteur` | 450 W | (1,0 ; 0,68 ; 0,38) | rayon 0,7 |
| lustre de cristal | POINT | `lustre_cristal.position` + 0,4 h | 600 W | (1,0 ; 0,9 ; 0,75) | rayon 0,5 |
| plafonniers des bas-côtés | AREA rectangle 0,3 × 3,5 | sous `galeries_plancher` (z − 0,02), au milieu de chaque travée de `colonnes_y`, à x de chaque instance | 55 W chacun (2 × 8) | (1,0 ; 0,80 ; 0,55) | |
| projecteurs du retable | SPOT ×2 | (± 5,6 ; 47,0 ; 9,5), visant (retable.x ; retable.y − 1 ; 5,0) | 2800 W | (1,0 ; 0,80 ; 0,55) | 40°, fondu 0,6, rayon 0,25 |
| projecteur de la chaire | SPOT | (−3,0 ; 47,5 ; 9,0), visant chaire + (0, 0, 2,3) | 950 W | (1,0 ; 0,80 ; 0,55) | 34°, fondu 0,7, rayon 0,2 |

Pour ne pas dupliquer : la coque ne crée aucune lampe (que des maillages, vérifié). Ses matériaux émissifs
(`M_ampoule_flamme` 25, `M_flamme_cierge` 40) ne servent qu'à l'aspect des ampoules et des flammes, et le réglage
validé les comptait déjà avec les lampes ci-dessus. Il ne faut donc ajouter aucune lampe aux ampoules ni aux cierges.
Pour ne garder qu'une source, le plus simple est de mettre `LUMIERE` et `eclairer(sc, M=Matrix(), facteur=1)` dans un
petit module de `references/cathedrale_st_louis/modele/`, appelé par `rendu_cycles.py` et par `interieur.py`.

Exposition : la coque a été réglée avec l'exposition −0,25 et l'aspect « AgX - High Contrast ». Dans la ville,
`build_city.py` règle les vues `entree` et `orgue` à −2,4, avec l'aspect « AgX - Medium High Contrast » et une balance
des blancs à 7400 K. Pour un rendu égal, les puissances doivent être multipliées par K = 2^(2,4 − 0,25) ≈ 4,4
(lustre ≈ 2000 W, projecteurs ≈ 12 300 W). C'est un point de départ, à caler sur les brouillons `entree` et `orgue`.
Deux autres options :
- passer ces deux vues à −0,25 dans `build_city.py`, en gardant les puissances validées. La lumière du jour par la
  porte serait alors plus forte qu'aujourd'hui ;
- donner aux vues `INTERIEUR` l'aspect « High Contrast » dans `setup()` de `build_city.py`. Cela ne change que ces
  vues, et seulement si le contraste validé ne revient pas autrement.

## 3. Fenêtres et vitraux par rapport aux murs de la ville

| Baies | Coque (repère de la nef) | Ville (`cathedral.nave`) | Constat |
|---|---|---|---|
| Vitraux des bas-côtés | vitrail en x = ± 12,34 à 12,36 ; larges de 1,5 ; z 1,8 à 5,6 (cintre compris) ; y = 9,375 + 5,75 k ; à gauche, à partir de la 3e travée | baies de `arch_wall` (mur de 12,45 à 12,8) larges de 2,0 ; zb 1,5 ; zs 5,0 (haut du cintre 6,0) ; mêmes y ; à gauche, à partir de la 3e travée (chapelle) | Mêmes axes, mais pas les mêmes tailles (2,0 contre 1,5 ; 1,5 à 6,0 contre 1,8 à 5,6). Le verre « stained » de la ville (Voronoi sombre, opaque, à d + 0,3) est juste derrière le vitrail de la coque. Le vitrail de la coque (BSDF transparent) laisse donc voir un verre opaque et sombre : vu de l'intérieur, il paraîtra éteint. |
| Fenêtres des galeries | aucune : mur extérieur plein jusqu'à 12,6 (plan), plafond des galeries à 12,3 | baies de 1,7 à z 7,9 à 10,4 (cintre 11,25), à chaque travée, des deux côtés | Aveugles de l'intérieur (mur de la coque). De l'extérieur, verre opaque de la ville : rien d'anormal. |
| Fenêtres hautes (claire-voie) | x ± 6,68 à 6,72 ; z 14,8 à 17,2 ; 1,8 de large ; verre `M_vitre_claire` translucide | rien : derrière, c'est le comble sous le toit de la ville (toit à z ≈ 18,9 au droit de x = 7) | Sans jour derrière, elles paraîtront grises. |
| Vitraux bleus du sanctuaire | y 62,6 ; x −2,4 / 0 / 2,4 ; z 9,5 à 10,4 | chevet en y 62,7 à 63,1 : trois grandes baies (x −7,68 / 0 / 7,68 ; la centrale de 3,2 de large monte à 9,8), petits vitraux bleus à x ± 8 et z 14,5 à 16,5, rose à 17,8 | Les vitraux de la coque donnent sur le mur plein de la ville (le central touche le haut de la baie du milieu). Ceux de la ville sont cachés de l'intérieur par les murs du fond de la coque : visibles seulement de l'extérieur. |
| Mur d'entrée | `COQ_mur_fond_entree` retiré (`RETIRES`) | façade et son revers (`cathedral.entree`) | déjà traité |

Ce que je propose (à décider au moment de l'intégration) :
1. **Vitraux des bas-côtés et vitraux bleus**, sans toucher à la ville : dans `interieur.py`, après la construction,
   remplacer dans les matériaux `M_vitrail_*` et `M_vitrail_bleu_*` le BSDF transparent par une émission
   (couleur de l'image × force, à caler avec K), mélangée comme aujourd'hui avec le plomb opaque (alpha de l'image).
   On garde ainsi l'aspect validé, en verre rétroéclairé. De l'extérieur, on continue de voir le verre de la ville.
2. **Plus tard, si l'utilisateur veut voir les vitraux de l'extérieur** : changer `cathedral.nave` pour que les
   baies basses aient les cotes de la coque (largeur 1,5 ; zb 1,8 ; zs 4,85 dans le repère de la nef) et sans
   verre de ville derrière les vitraux de la coque. Le jour passerait alors à travers, sans émission.
3. **Fenêtres hautes** : en mode ville, changer `M_vitre_claire` en émission douce (ciel couvert), ou poser un
   panneau émissif juste derrière chaque fenêtre (x ± 7,05, dans l'enveloppe, sous le toit).
4. **Galeries** : rien à faire tant que la vue ne monte pas dans les galeries.

## 4. Points à vérifier après l'intégration

- Rognage : les 22 objets listés par le script de compatibilité, puis un contrôle à l'œil. Il doit couvrir les
  statues (aucune n'est rognée), les drapeaux, les lustres (copies liées, dans l'enveloppe), la chaire sur l'estrade,
  les galeries du sanctuaire, le tympan de la tribune (`accorder`) et le plafond de la tribune descendu.
- Vues de la ville à regarder : `entree` et `orgue` pour l'ambiance (chaude, contrastée, bas-côtés jaunes, comme 01
  et 03 de la coque) ; `facade`, `cathedrale` et `chevet` pour le dehors (fenêtres, rien qui dépasse du toit).
- `interieur.build` reconstruit la coque à chaque fois (`bc.construire()`). Depuis cette passe, les vitraux sont
  calculés à 720 px/m puis réduits (environ quelques secondes de plus), et les statues en metaballs prennent
  l'essentiel du temps de construction de la coque (de l'ordre d'une minute en tout). La construction réécrit aussi
  les PNG de `references/cathedrale_st_louis/modele/textures/`.
- Taille : `phase1_coque.glb` fait environ 76 Mo. Les vitraux n'y ont pas de texture (matériau transparent sans
  BSDF principal), à reprendre pour Unreal.
- Les quatre préréglages, y compris sans `assets/` et sans `references/` (`interieur.build` laisse alors la nef vide),
  et une autre ville (CLAUDE.md).
