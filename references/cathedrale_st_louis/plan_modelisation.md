# Plan de modelisation : interieur de la cathedrale Saint-Louis

Fichiers : `plan_modelisation.json` (donnees, repere en metres) et `plan_modelisation.svg` (plan au sol, 1 m = 12 px). Valeurs reprises de `dimensions.json` ; les valeurs ajoutees sont marquees estimé.

## Repere et colonnes

- Origine : seuil de la porte d'entree, sol (x=0, y=0, z=0). Y positif vers le sanctuaire, X positif a droite en regardant le sanctuaire.
- Longueur retenue : 62 m = 6 (tribune) + 8 x 5,75 (colonnade) + 8 (estrade) + 2 (retable).
- Largeur : nef 12,8 m (axe des colonnes a x = +/-6,4) + bas-cotes 5,8 m chacun = 24,4 m hors tout.

## Hypothèses et incertitudes

Choix faits (non sourcés, à valider) :
- **Espacement des colonnes** : 5,75 m, soit 8 travees dans la colonnade (y = 6 a 52 m). Pas de source.
- **Elevation (corrigee en v2, d'apres les photos de la nef)** : deux ordres superposes, et non un seul ordre de 8,5 m sous un mur plein.
  - colonnes basses toscanes 0 a 4,5 m (diametre 0,9 m), entablement bas 4,5 a 6,0 m ;
  - galerie ouverte sur la nef : plancher (dessus) a 6,0 m, parapet plein de 6,0 a 7,0 m (pas de balustres, pas de mur) ;
  - colonnes hautes ioniques posees sur le parapet, 7,0 a 12,3 m (diametre 0,7 m), entablement haut 12,3 a 13,5 m ; plafond plat des galeries a 12,3 m ;
  - voute : naissance 13,5 m, cle 22 m, demi-ellipse (a = 6,4 m, b = 8,5 m), percee d'une lunette par travee et par cote (ouverture 4,0 m, montee 5,0 m) ; fenetre haute rectangulaire de 1,8 x 2,4 m dans le tympan de chaque lunette, base 14,3 m.
  - Seules les cotes 6,0 m (galerie) et 13,5 m (naissance) viennent de v1 ; les hauteurs intermediaires sont mesurees en proportion sur les photos : estimees. Detail dans la section `elevation` du JSON.
- **Position des chapelles et du mobilier** : chapelle BVM dans le bas-cote gauche, pres de l'entree (y 6,5 a 12 m) ; niche Therese dans le bas-cote droit (y = 3 m) ; chaire au pilier droit, travee 8 ; font pres du sanctuaire, cote droit ; Jeanne d'Arc sur le pilier gauche, mi-hauteur ; deux anges sur les bas-cotes, travee 3 ; deux sieges episcopaux a droite du sanctuaire. Ces positions viennent des photos et ne sont pas confirmees.
- **Vitraux** : une fenetre par travee et par cote (8 a droite, 6 a gauche, les deux premieres travees gauches etant occupees par la chapelle BVM). Les scenes exactes par fenetre ne sont pas identifiees.
- **Retable** : largeur 10 m, non sourcee. **Orgue** : largeur 10 m et profondeur 2,5 m, non sourcees.
- **Bancs** : 36 rangees, pas de 1,0 m, deux bancs de 2,1 m par rangee, deux blocs de part et d'autre d'une allee de 2,4 m.
- **Correction (validee)** : chaire deplacee de x = 4,9 a 5,3 m, adossee au pilier (face a 5,95 m). Voute raccourcie : elle commence a y = 6 m, apres la tribune de l'orgue (centre y = 34 m, profondeur 56 m).
- **Plancher de tribune** a 6,0 m (dessus ; dalle de 5,6 a 6,0 m, au niveau des galeries) : pour que le sommet de l'orgue (16 m au-dessus, valeur sourcee) coincide avec la cle de voute a 22 m.

## Decision retenue : longueur 62 m et voute a 22 m

L'utilisateur a choisi de garder 62 m de longueur et 22 m de hauteur de voute. La ville (`nave(b, F, 54.)`, faitage 19,3 m) doit donc etre adaptee pour accueillir l'interieur. Ancienne analyse ci-dessous, conservee pour memoire.

## Ancien point a decider : longueur de la nef (raccord avec la ville)

La ville (`blender/cathedral.py`, `nave(b, F, 54.)`) a deja une nef de 54 m (facade a y = 0, chevet a y = 54 dans le repere de la facade) et des murs lateraux a x = +/-12,8 m. La demi-largeur est coherente avec le JSON (face exterieure des murs a 12,8 m). La longueur ne l'est pas : le JSON retient 62 m, soit 8 m de plus. Rien n'a ete change ; detail dans la section `raccord_ville` du JSON.

- **Option A : 54 m, pour coller a la ville.** On raccourcit l'interieur d'environ 8 m (par exemple 7 travees au lieu de 8, ou des travees de 5,0 m au lieu de 5,75 m, ou une estrade plus courte). La ville ne bouge pas.
- **Option B : 62 m, somme des travees du JSON.** On garde l'interieur et on allonge la nef de la ville (`nave(b, F, 62.)` ou plus), ce qui decale le chevet et le jardin Saint-Antoine.

Aucune des deux longueurs n'est sourcee (plage 55 a 70 m dans `dimensions.json`).

Meme question pour la hauteur, a traiter a l'integration : la ville a une corniche a 13,2 m et un faitage a 19,3 m, alors que la cle de voute interieure est a 22 m et le haut des lunettes a 18,5 m pres des murs hauts. La coque interieure depasserait du toit de la ville.

A valider avec le plan Pouilly (1847-1851, non numerise en libre acces) ou un releve sur place :
1. Longueur totale (62 m) et nombre de travees : aucune source en ligne. Une fois la longueur fixee, le nombre de travees et l'espacement des colonnes en decoulent.
2. Hauteur de voute (22 m) et etages hauts (galerie, fenetres hautes, naissance a 13,5 m) : aucune mesure. Le profil elliptique est une hypothese, et la voute peut etre en plein cintre ou segmentaire.
3. Largeur de nef 12,8 m : source non identifiee, non verifiee pour cette cathedrale. Largeur des bas-cotes (5,8 m) : meme statut. Les positions des chapelles, de la chaire et des statues latérales restent à confirmer sur photo ou plan.

Incoherence relevee : la hauteur d'orgue sourcee (16 m au-dessus du plancher de tribune) n'est compatible qu'avec une cle de voute d'au moins 22 m, a la limite de la plage estimee (18 a 24 m). A verifier. Sur la photo `Saint_Louis_Cathedral,_New_Orleans,_November_2025_-_15.jpg`, le buffet d'orgue ne monte qu'un peu au-dessus de la naissance de la voute (environ 7 m au-dessus de la tribune), et l'arc de tete parait en plein cintre (cle vers 20 m) : la valeur de 16 m est peut-etre fausse ou mal rapportee.
