# La route du fleuve

Carte à part, `/Game/Fleuve/L_RouteFleuve` : environ 2,5 km de route de campagne le long du Mississippi. Lieux et personnes inventés.

D'ouest en est : l'arrivée depuis la ville, l'épicerie Thibodeaux, le Mississippi derrière sa digue (bateau à aubes, rive opposée), les champs de canne, l'allée de chênes de l'habitation Bellerose (rez-de-chaussée visitable), le quartier des cases et sa stèle, la sucrerie abandonnée (halle visitable, cheminée), le ponton du passeur, le cimetière, la piste du bayou.

## Y aller

- **Depuis le quartier** : une camionnette vert d'eau est garée rue Decatur, côté berge, devant la place Jackson (repère « La camionnette du fleuve » sur la carte). À côté d'elle, **E** « Prendre la route du fleuve » : écran de chargement, arrivée à l'entrée ouest de la route.
- Menu : quatre lieux « Route du fleuve » (la digue, l'habitation, la sucrerie, le ponton).
- Retour : **E** au bout ouest (« Rentrer au Vieux Carré ») ramène à côté de la camionnette ; au bout est, la piste du bayou.

## Commandes

À pied comme ailleurs. **F** : prendre le volant d'une camionnette garée, descendre à l'arrêt. En voiture : Z Q S D, espace (frein à main), C (regarder derrière), H (klaxon), R (revenir sur la route). **T** : changer d'heure. Le temps qu'il fait se choisit au menu, comme en ville.

## Chaîne

```bash
python tools/fleuve_plan.py          # relief, champs, placements, vie : Data/fleuve/fleuve.json et out/fleuve/plan/terrain.npz
blender -b --factory-startup --python-exit-code 1 -P tools/fleuve_export.py          # maillages : out/fleuve/ue (--lots, --seul, --apercu nom image.png)
# puis, une seule session Unreal à la fois (verrou out/verrous/verrou_ue) :
UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/fleuve.py -AllowCommandletRendering
#   VC_FLEUVE=materiaux,maillages,niveau (défaut : tout)
```

Incrémental : seuls les FBX changés sont réimportés (`out/fleuve/ue/importes.json`) ; les quatre matières maîtresses ne sont créées que si elles manquent (`VC_FORCER_MAT=1` pour les refaire, ou `VC_FORCER_MAT=M_FSol,M_FFleuve` pour certaines). Le premier import de tout le terrain est long (une heure sur une machine chargée). Rien n'est écrit hors de `/Game/Fleuve` : les matières et maillages du bayou, du Garden District et de la ville sont seulement lus.

Le niveau ne contient que le sol, la route, l'eau et le ciel. Tout le reste est posé au démarrage par le greffon `VCFleuve` d'après `Data/fleuve/fleuve.json` : changer un placement demande seulement de relancer `fleuve_plan.py`.

| Fichier | Contenu |
|---|---|
| `tools/fleuve_plan.py` | plan de la carte (graine fixe) |
| `tools/fleuve_export.py` | terrain, canne, saules, bâtiments, bateau, matières |
| `unreal/scripts/fleuve.py` | matières, import, niveau |
| `unreal/VieuxCarre/Plugins/VCFleuve` | pose du décor, heure et lumière, vie, sons, voitures, passages ; `VCFleuveDepart` pose la camionnette sur la carte de la ville à l'exécution (le niveau n'est pas modifié) |

Dans `fleuve.json`, un nom de copie terminé par `~nu` (`chene9~nu`) pose le maillage sans sa mousse (matière `M_FRien`) : deux chênes de l'allée sur trois, pour que la voûte reste claire.

Les photos de `references/route_fleuve/` (non suivies) ne servent que de modèles.

Compiler le greffon : cible `VieuxCarreEditor`, éditeur et jeu fermés.

## Essais

```bash
UnrealEditor.exe VieuxCarre.uproject /Game/Fleuve/L_RouteFleuve -game -RenderOffScreen -ResX=1920 -ResY=1080 -ForceRes -VCSansMenu -VCSansHistoires -VCFleuveEssai=<dossier>
```

Vues de `Data/fleuve/vues.json` (`-VCFleuveVues=nom,nom`) : images et `mesures.txt`, puis le jeu se ferme. `action` : vide (caméra libre), `marche` (à pied, droit devant) ou `conduit` (monte dans la voiture la plus proche). `-VCFleuveHeure=18` règle l'heure de départ. Console : `vc.fleuve.heure`, `vc.fleuve.expo`.

Aller-retour depuis la ville (avec le menu, donc sans `-VCSansMenu`) : `UnrealEditor.exe VieuxCarre.uproject /Game/Ville/L_VieuxCarre -game ... -VCDepartEssai=<dossier>` prend la camionnette, roule jusqu'à la route, rentre, et enregistre les captures.

Performances : `python unreal/scripts/perf.py <nom> --carte /Game/Fleuve/L_RouteFleuve --lieu nom:x:y:z:cap:champ:tangage` (cm d'Unreal ; y et cap opposés à ceux du plan).
