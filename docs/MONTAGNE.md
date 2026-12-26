# Zone montagneuse : les monts de la Brume

Carte `/Game/Montagne/L_Montagne` : région inventée d'allure appalachienne (crêtes successives, lac aux Corbeaux, torrent et chute du Voile, forêt d'automne, moulin, chapelle, cabanes). Aucune carte réelle ni lieu précis copié.

## Chaîne

```bash
python tools/montagne_assets.py           # une fois : modèles et matières Poly Haven (CC0) dans assets/montagne/
python tools/montagne_plan.py --carte     # relief, eaux, sentiers, forêt, décor, vie -> out/montagne/plan/ et unreal/VieuxCarre/Data/montagne/
"C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python-exit-code 1 -P tools/montagne_export.py
                                          # maillages FBX -> out/montagne/ue/ ; -- --lots sol,eau,arbres,couvert,rochers,batis pour n'en refaire qu'une partie
python tools/montagne_sons.py             # boucles synthétisées : chute, torrent, roue, feu, vent
UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/montagne.py -AllowCommandletRendering
                                          # VC_MONTAGNE=materiaux,maillages,sons,niveau ; maillages incrémentaux ; VC_FORCER_MAT=M_MSol,... pour refaire un maître
python tools/montagne_essai.py v1         # captures des points de vue numérotés et planche de contact -> out/montagne/essais/v1/
```

`Data/montagne/inst/` (positions de la forêt, ignoré de git) est refait par `montagne_plan.py` : après un clone, lancer le plan avant de jouer. La même graine donne la même région.

| Fichier | Contenu |
|---|---|
| `tools/montagne_plan.py` | relief (crêtes, érosion), sculptures (belvédère, chute, lac), cours d'eau, lieux, sentiers (A*), ponts, masques du sol, semis de la forêt et du couvert, falaises |
| `tools/montagne_vie.py` | bâtiments et mobilier posés, limites, lampes, sons, gens, promeneurs, bêtes, brumes, lieux, départ, retour ; écrit aussi `vues.json` |
| `tools/montagne_export.py`, `montagne_batis.py` | terrain en tuiles (2 m, 8 m, 32 m), eaux, arbres, couvert, rochers ; cabanes, moulin, chapelle, ouvrages |
| `unreal/scripts/montagne.py` | matériaux (`M_M*`), import, niveau (terrain, eaux, ciel, brume, étoiles) |
| `Plugins/VCMontagne` | pose tout le reste au lancement, heure du jour (T), brumes, embruns, roue, feu, vie, sons, titres, départ (ville) et retour |

## Aller et retour

- Dans le Vieux Carré, sur Decatur : la camionnette rouge brique, à l'ouest de celle de la route du fleuve. « E Partir pour les montagnes ».
- Menu « Se déplacer » : trois lieux « Monts de la Brume » (départ, lac, Rocher du Guetteur).
- Retour : « E » près de la camionnette du départ des sentiers.
- Essai automatique de l'aller-retour : `python tools/montagne_essai.py aller --aller`.
- Les trois lieux du menu (`VCMenuSousSysteme.cpp`) portent une altitude en dur : la revoir si le relief change, sinon Camille arrive sous terre.
- Le temps choisi au menu vaut aussi en montagne : avec « Brouillard », on n'y voit rien des crêtes.

Touches : T change d'heure (6 h 36, 9 h 18, 13 h, 16 h 30, 18 h 15, 19 h, 22 h) ; console `vc.montagne.heure H`, `vc.montagne.expo IL`.

## Réglages qui ont coûté cher à trouver

- Temps : le greffon VCMeteo écrit la brume à chaque image dès qu'un temps autre que « Dégagé » est choisi, et le choix du joueur est enregistré (`Saved/`). Les captures imposent donc le temps de chaque vue (dégagé par défaut), sans l'enregistrer. En jeu, VCMontagne s'initialise après VCMeteo pour que ses réglages l'emportent par temps dégagé.
- Unités de lumière : soleil à 10 lux, une surface blanche au soleil vaut environ 2,25. Une émission de 90 ou de 900 donne un aplat blanc.
- Brume de hauteur : très légère (0,0004 à 0,0026), sinon tout est voilé depuis les crêtes.
- Sous le couvert : l'exposition monte avec le nombre de troncs voisins et un peu de ciel passe (`LumenSkylightLeaking`).
- Eau du torrent (`M_MRiviere`, Single Layer Water) : l'entrée « opacité » vaut 1 si rien n'y est branché, et l'eau reste alors une surface opaque vert-gris quels que soient les coefficients. Elle suit l'écume.
- La vitesse d'un courant ne doit pas dépendre d'une couleur de sommet : avec le temps qui grandit, l'écume dessine les courbes de niveau de cette couleur.
- Rocher en triplanaire : la face tournée vers x se lit en (y, z), celle vers y en (x, z) ; inversées, elles donnent des rayures horizontales « en bois ».
- L'import FBX retourne v : dans les matières d'eau, la distance le long du courant est `1 - U.y`.
- `montagne_export.py` ne réécrit que les FBX dont la géométrie a changé (`out/montagne/ue/empreintes.json`).

## Points de vue

Jeu fixe dans `Data/montagne/vues.json` (écrit par `montagne_vie.py`), à ne pas renuméroter pour que les itérations se comparent : 01-03 belvédère (matin, aube, couchant), 04-06 lac, 07 cascade, 08 torrent, 09 moulin, 10 sentier, 11 sous-bois, 12 pré et chapelle, 13 cabane, 14-15 intérieur, 16 nuit, 17 pluie, 18 crête, 19 départ, 20 aérienne, 21 cabane au crépuscule, 22 intérieur de la chapelle, 23 ressauts du torrent, 24 bief du moulin.

## Performances

`MSYS_NO_PATHCONV=1 VC_VERROUS=E:/Cities/CityGame/out/verrous python unreal/scripts/perf.py <nom> --cvar "vc.meteo 0 immediat" --carte /Game/Montagne/L_Montagne --lieu nom:x:y:z:cap:champ:tangage` (voir `docs/UNREAL.md`, « Performances »). Objectif : 55 images/s au moins en 3440x1440, préréglage 1.

Mesuré le 26/12 (3440x1440, préréglage 1, temps dégagé, huit points) : 55 à 57 images/s, temps GPU 16,8 à 17,6 ms. La marge est mince : tout ajout de l'itération 1 doit être remesuré.

Après l'itération 1 (26/12, neuf points, torrent en plus, matière du sol allégée) : **53 à 55 images/s, GPU 17,6 à 18,4 ms : l'objectif de 55 n'est plus tenu** (environ 0,8 ms de plus qu'avant). La machine était partagée avec une autre session : d'une série à l'autre, le même contenu varie de plus de 1 ms. L'allègement du sol et des petites pierres n'a rien montré de mesurable ; la cause n'est pas isolée (suspects : arbres nus aux branches fines sous Nanite, à essayer en M3). Levier mesuré dans une même session : `r.Nanite.MaxPixelsPerEdge 1.35` gagne 0,5 à 0,8 ms sans différence visible de loin ; non imposé, c'est le réglage « Finesse de Nanite » du menu (1 px au préréglage 1).

## Itération 1 (M2, 26/12)

Torrent refait (méandres, ressauts, barres de blocs, galets au fond et sur la ligne d'eau, eau claire et ambrée, écume étirée), cascade en trois ressauts sur blocs mouillés, moulin et chapelle remodelés (moellons, bardage à clins, sacs, bief à auge ; chapelle ouverte et meublée, petit cimetière), roche projetée sur trois plans, sol moins uniforme, automne plus brun avec arbres nus, lointains plus bleus, lampes et balance des blancs moins orangées. Planche et avant/après : `out/montagne/essais/m2/`.

## Points faibles à reprendre (M3), du plus visible au moins visible

1. Sous-bois et sentiers : fougères, herbes et conifères trop verts et lisses ; feuilles mortes en découpes plates ; terre unie où racines et humus se voient peu.
2. Vues depuis les crêtes : midi laiteux, canopée mouchetée et uniforme, arbres nus peu lisibles au loin.
3. Torrent : écume en plaques striées sans relief ; bord de l'eau en segments droits (grille de 2 m) ; ni feuilles flottantes ni bois en travers.
4. Cascade : blocs au même maillage répété, pans lisses et pâles de part et d'autre, embruns peu visibles, lèvre plate.
5. Sentiers et abords du moulin presque blancs en plein soleil ; lèvre du belvédère encore lisse et rayée devant la clôture (vue rasante du sol, non résolu : la pente par la face réelle n'y a rien changé).
6. Lac : surface opaque (l'entrée « opacité » n'y est pas branchée), aucun fond visible près des rives.
7. Cabane : bardeaux et cheminée encore sombres dehors ; intérieur et crépuscule restent chauds.
8. Chapelle : intérieur propre mais nu et froid.

Non vérifié : le sens d'écoulement du torrent et de la cascade en mouvement (les captures sont fixes).
