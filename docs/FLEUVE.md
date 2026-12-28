# La route du fleuve

Carte à part, `/Game/Fleuve/L_RouteFleuve` : environ 2,5 km de route de campagne le long du Mississippi. Lieux et personnes inventés.

D'ouest en est : l'arrivée depuis la ville, l'épicerie Thibodeaux, le Mississippi derrière sa digue (bateau à aubes, rive opposée), les champs de canne, l'allée de chênes de l'habitation Bellerose (rez-de-chaussée visitable), le quartier des cases et sa stèle, la sucrerie abandonnée (halle visitable, cheminée), le ponton du passeur, le cimetière, la piste du bayou.

## Le quartier dans la grande carte (27/12, lot M5a)

`python tools/fleuve_plan.py` cale désormais le plan sur la carte (`tools/fleuve_carte.py` lit rive, digue, route et hauteurs dans `out/carte/`)
et l'écrit dans `out/fleuve/carte` ; `--ancien` redonne le plan à part d'avant, identique. Une bretelle de 536 m relie la nationale à la route.
Les copies vers `Data/fleuve/`, la fiche de la zone 12 et l'import se font ensemble, en une fois (`tools/import_monde.py`).
Moins bien qu'avant, à revoir en jeu : route en courbes, rive d'en face et lisière moins fournies, bout ouest nu, canal sans eau.

## Y aller

- **Depuis le quartier** : une camionnette vert d'eau est garée rue Decatur, côté berge, devant la place Jackson (repère « La camionnette du fleuve » sur la carte). À côté d'elle, **E** « Prendre la route du fleuve » : écran de chargement, arrivée à l'entrée ouest de la route.
- Menu : quatre lieux « Route du fleuve » (la digue, l'habitation, la sucrerie, le ponton).
- Retour : **E** au bout ouest (« Rentrer au Vieux Carré ») ramène à côté de la camionnette ; au bout est, la piste du bayou.

## Commandes

À pied comme ailleurs. **F** : prendre le volant d'une camionnette garée, descendre à l'arrêt. En voiture : Z Q S D, espace (frein à main), C (regarder derrière), H (klaxon), R (revenir sur la route). **T** : changer d'heure. Le temps qu'il fait se choisit au menu, comme en ville.

## Chaîne

```bash
python tools/fleuve_plan.py --sortie out/migration/m5_fleuve     # relief, champs, placements, vie : le lot, dont tools/import_monde.py fait la fiche
blender -b --factory-startup --python-exit-code 1 -P tools/fleuve_export.py          # maillages : out/fleuve/ue (--lots, --seul, --apercu nom image.png)
# puis, une seule session Unreal à la fois (verrou out/verrous/verrou_ue) :
UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/fleuve.py -AllowCommandletRendering
#   VC_FLEUVE=materiaux,maillages,niveau (défaut : tout)
```

Incrémental : seuls les FBX changés sont réimportés (`out/fleuve/ue/importes.json`) ; les matières maîtresses (sol, route, fleuve, canne, couchant) ne sont créées que si elles manquent (`VC_FORCER_MAT=1` pour les refaire, ou `VC_FORCER_MAT=M_FSol,M_FFleuve` pour certaines). Le premier import de tout le terrain est long (une heure sur une machine chargée). Rien n'est écrit hors de `/Game/Fleuve` : les matières et maillages du bayou, du Garden District et de la ville sont seulement lus.

Le niveau ne contient que le sol, la route, l'eau et le ciel. Tout le reste est posé au démarrage par le greffon `VCFleuve` d'après la fiche `monde/zones/12_route_du_fleuve/route.json` (copiée dans `Data/secteurs/fleuve.json`) : changer un placement demande seulement de relancer `fleuve_plan.py`, puis `python tools/secteurs.py ecrire fleuve`.

| Fichier | Contenu |
|---|---|
| `tools/fleuve_plan.py` | plan de la carte (graine fixe) |
| `tools/fleuve_export.py` | terrain, canne, saules, bâtiments, bateau, matières |
| `tools/fleuve_salon.py` | mobilier de l'habitation : sièges, tables, cheminées de marbre, rideaux, lustres à pampilles, miroirs, tapis peints (appelé par `lot_maison`) |
| `tools/fleuve_portraits.py` | portraits « à l'huile » rendus depuis les personnages de `assets/people` |
| `unreal/scripts/fleuve.py` | matières, import, niveau |
| `unreal/VieuxCarre/Plugins/VCFleuve` | pose du décor, heure et lumière, vie, sons, voitures, passages ; `VCFleuveDepart` pose la camionnette sur la carte de la ville à l'exécution (le niveau n'est pas modifié) |

## Ce que fabrique `fleuve_export.py` (au-delà des bâtiments)

- **Chênes verts** (lot `chenes`, `fv_chene0` à `2`) : fût court et massif, charpentières basses et sinueuses (celles de +x passent au-dessus de l'allée), petites feuilles, mousse espagnole (voir plus bas), fougères sur les branches. Ils remplacent les chênes du bayou sur toute la carte ; repli Nanite à 20 % (à 900 triangles les ombres tombaient en grands polygones). Lot aussi : `fv_allee_brique`.
- **Mousse espagnole** (`pend_mousse` et `_barbe`) : des grappes de barbes de 0,2 à 2,1 m, faites de deux ou trois fils qui serpentent et de centaines de brins courts, coudés trois fois, gris-vert et translucides (`f_fv_mousse_chene` : `lum`, `travers`, `specular` bas). La richesse varie d'une branche à l'autre. Des rubans longs et pâles se lisaient comme des chiffons : garder des brins courts (5 à 15 cm), étroits (1 cm au plus) et une couleur plus sombre que le ciel. La mousse ne consomme des tirages qu'après le bois et les feuilles : la modifier ne change pas la silhouette.
- **Canne** : deux touffes par module, rangs perpendiculaires à la route ; près d'elle, des billons de terre labourée (`fv_billon0` à `2`, en maillage : la grille du terrain, au mètre, ne peut pas les porter). `ENTREES` (`fleuve_plan.py`) : entrées de champ sans fossé, herbe ni barbelé, pour voir le pied des cannes.
- **Toiles** : paysages peints par le script, portraits par `tools/fleuve_portraits.py` (à lancer avant l'export : `blender -b --factory-startup -P tools/fleuve_portraits.py`), dans `out/fleuve/ue/toiles`. Unreal ne réimporte pas une image dont la texture existe déjà : changer d'image demande un nouveau nom de dossier.
- **Draps** (`fv_maison_draps`) : simulation de tissu de Blender sur des boîtes à la forme des meubles (une minute à l'export).
- **Brume du matin** : liste « effets.brumes » de la fiche (x, y, z, rayon), des `LocalFogVolume` allumés de 4 h à 9 h, blancs et froids.
- **Couchant** : de 17 h 36 à 19 h 12, soleil et ciel (`SkyAtmosphere`) rougis par le greffon. Comme cela teignait aussi la terre et les arbres en orange, un post-traitement, `M_FCouchant` (`maitre_couchant`, dosé par la même courbe, nul dedans et par temps couvert), laisse le ciel et l'eau (sous z = -40 cm) et rend au reste sa propre couleur, assombrie, d'autant plus qu'il est loin ; ce qui brille (lampes, fenêtres) reste. Réglages : `Ombre`, `Teinte`, `Reste` ; `VC_FORCER_MAT=M_FCouchant` pour le refaire.
- **Miroirs** : matière lisse et métallique ; à l'intérieur, les reflets Lumen sont éclairés au point touché, et les lampes d'appoint n'ont pas de reflet propre (sinon de grands disques blancs).
- **Écorce** : relief modelé (crêtes et gerçures) sur le fût et les charpentières, photo non désaturée.

À l'import, les dalles du sol, la route et l'eau sont réimportées en place (elles sont dans le niveau, couleurs de sommet gardées) ; les autres maillages changés sont supprimés puis refaits, sinon Unreal mêle les emplacements de matière.

Les photos de `references/route_fleuve/` (non suivies) ne servent que de modèles.

Compiler le greffon : cible `VieuxCarreEditor`, éditeur et jeu fermés.

## Essais

```bash
UnrealEditor.exe VieuxCarre.uproject /Game/Fleuve/L_RouteFleuve -game -RenderOffScreen -ResX=1920 -ResY=1080 -ForceRes -VCSansMenu -VCSansHistoires -VCFleuveEssai=<dossier>
```

Vues de `Data/fleuve/vues.json` (`-VCFleuveVues=nom,nom`) : images et `mesures.txt`, puis le jeu se ferme. `bateau` place le bateau à aubes (x du plan). `action` : vide (caméra libre), `marche` (à pied, droit devant) ou `conduit` (monte dans la voiture la plus proche). `-VCFleuveHeure=18` règle l'heure de départ. Console : `vc.fleuve.heure`, `vc.fleuve.expo`.

Aller-retour depuis la ville (avec le menu, donc sans `-VCSansMenu`) : `UnrealEditor.exe VieuxCarre.uproject /Game/Ville/L_VieuxCarre -game ... -VCDepartEssai=<dossier>` prend la camionnette, roule jusqu'à la route, rentre, et enregistre les captures.

Performances : `python unreal/scripts/perf.py <nom> --carte /Game/Fleuve/L_RouteFleuve --lieu nom:x:y:z:cap:champ:tangage` (cm d'Unreal ; y et cap opposés à ceux du plan).

Dans l'habitation : `--lieu=salon:320:22800:215:44:85:-7 --lieu=manger:-330:22820:225:122:85:-10`. Repères (26/12, RTX 5060 Ti, 3440x1440, GPU) : route 14,8 ms, allée 18,5, canne 16, maison 15, sucrerie 13,7, digue 14,6, épicerie de nuit 15,3, salon 18,5, salle à manger 17.
