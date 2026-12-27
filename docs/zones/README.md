# Les zones de la grande carte

Dix-neuf zones rectangulaires, faites de blocs entiers de 500 m, sans trou ni chevauchement. Une page par zone : plan, limites, voisines, ambiance, villages, lieux et blocs.
Règles et structure : [STRUCTURE.md](../STRUCTURE.md). Carte et transitions : [CARTE.md](../CARTE.md). Tout est engendré par `python tools/zones_doc.py` : corriger les données, pas les pages.

![Les dix-neuf zones de travail](cartes/ensemble.jpg)

| N° | Zone | Blocs | Km² | Terre | Altitude (m) | Saison | Haut lieu | Villages | Points | Contenu |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | [Hautes montagnes](01_hautes_montagnes.md) | A1:X8 | 48,0 | 27,6 | 0 à 2937 | hiver | La grotte de glace bleue au bord du lac gelé | 1 | 20 | maquette |
| 2 | [Fjords](02_fjords.md) | Y1:AH12 | 30,0 | 11,6 | 0 à 1653 | fin d'automne | Une cascade qui tombe droit dans la mer | 4 | 29 | maquette |
| 3 | [Forêt des géants](03_foret_des_geants.md) | A9:L11 | 9,0 | 7,0 | 0 à 1058 | été | L'arbre creux que l'on traverse à pied | 2 | 28 | maquette |
| 4 | [Monts de la Brume](04_monts_de_la_brume.md) | P9:X12 | 9,0 | 8,3 | 50 à 942 | automne | La chute du Voile et le lac aux Corbeaux | 11 | 45 | partiel |
| 5 | [Gorges](05_gorges.md) | M9:O16 | 6,0 | 5,2 | 48 à 965 | été | La cascade derrière laquelle on passe, puis les sources chaudes | 3 | 20 | maquette |
| 6 | [Terres rouges](06_terres_rouges.md) | A12:L20 | 27,0 | 17,4 | 0 à 529 | été | La grande arche de pierre | 17 | 87 | maquette |
| 7 | [Grand lac](07_grand_lac.md) | P13:T16 | 5,0 | 2,5 | 16 à 365 | été | L'île aux ruines, atteinte en barque | 5 | 15 | maquette |
| 8 | [Pinèdes et tourbières](08_pinedes_et_tourbieres.md) | U13:AB16 | 8,0 | 7,8 | 1 à 272 | été | Le tapis de plantes carnivores sous les pins | 8 | 48 | maquette |
| 9 | [Prairies fleuries](09_prairies_fleuries.md) | M17:Q20 | 5,0 | 5,0 | 16 à 97 | printemps | Le chêne aux papillons monarques | 11 | 33 | maquette |
| 10 | [Bayou](10_bayou.md) | R17:AB20 | 11,0 | 7,6 | 1 à 91 | été | La cathédrale de cyprès, voûte au-dessus de l'eau | 12 | 51 | partiel |
| 11 | [Delta](11_delta.md) | A21:J28 | 20,0 | 5,1 | 0 à 18 | été | L'île aux oiseaux, couverte de nids | 5 | 30 | maquette |
| 12 | [Route du fleuve](12_route_du_fleuve.md) | K21:Q24 | 7,0 | 5,2 | 0 à 30 | été | L'allée de chênes centenaires jusqu'à la maison | 14 | 39 | partiel |
| 13 | [Garden District](13_garden_district.md) | R21:T24 | 3,0 | 2,0 | 0 à 17 | printemps | La voûte de chênes au-dessus du tramway | 1 | 17 | partiel |
| 14 | [Vieux Carré](14_vieux_carre.md) | U23:X24 | 2,0 | 1,4 | 1 à 8 | été | La place devant la cathédrale, à la nuit tombante | 0 | 25 | ville |
| 15 | [Plages](15_plages.md) | AC13:AH24 | 18,0 | 5,0 | 0 à 295 | été | Le phare et la ponte des tortues au clair de lune | 3 | 26 | maquette |
| 16 | [Zone industrielle](16_zone_industrielle.md) | Y21:AB24 | 4,0 | 2,6 | 0 à 8 | été | Le port et sa gare de triage au crépuscule | 0 | 26 | maquette |
| 17 | [Faubourgs](17_faubourgs.md) | U21:X22 | 2,0 | 2,0 | 4 à 9 | été | Les rues de maisons en bois à vérandas, sous les pacaniers | 1 | 30 | maquette |
| 18 | [Îles du large](18_iles_du_large.md) | ZU1:ZZ28 AI1:AO28 ZU29:AO36 | 185,0 | 9,6 | 0 à 62 | été | La salle de bal de Last Waltz Island au couchant | 5 | 35 | maquette |
| 19 | [Rive sud](19_rive_sud.md) | K25:AH28 | 24,0 | 5,2 | 0 à 7 |  |  | 12 | 24 | maquette |

Total : 115 villages et fermes, 628 points d'intérêt. « Terre » en km². Contenu : « maquette » veut dire relief et formes provisoires.

## Repère

- Mètres, x vers l'est, y vers le nord, z vers le haut ; origine dans le Grand lac.
- Blocs : une lettre de colonne (ZU à ZZ, puis A à AO, d'ouest en est) et un numéro de ligne (1 au nord, 36 au sud). A1 a son coin nord-ouest en (-8500, 7500).
- Trouver la zone d'un point : `python tools/structure.py ou 902 -3100`.
- Vers Unreal : le repère est celui du Vieux Carré ; passage dans `tools/structure.py` (`ville_vers_carte`), puis X = 100 u, Y = -100 v, en centimètres.

## Paysages naturels

Les rectangles disent qui s'occupe de quoi. En jeu, le paysage suit les milieux naturels, avec des fondus de 500 à 800 m :

![Étendue des milieux naturels](cartes/milieux.jpg)
