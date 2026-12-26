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

Touches : T change d'heure (6 h 36, 9 h 18, 13 h, 16 h 30, 18 h 15, 19 h, 22 h) ; console `vc.montagne.heure H`, `vc.montagne.expo IL`, `vc.montagne.lot <préfixe> <vis|rt|ombre|vent> <0|1>` (couper une famille de copies pour mesurer ce qu'elle coûte).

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
- Les UV des maillages Unreal sont en 16 bits par défaut : une distance de plusieurs centaines de mètres le long d'un torrent saute alors de 50 cm, et l'eau se raie de barres blanches. `montagne.py` demande des UV en 32 bits pour les `mt_eau*`.
- La carte pose elle-même quelques réglages de console tant qu'on y est (`ReglagesCarte` dans `VCMontagne.cpp`) : pas de carte d'ombre des nuages (leurs ombres sont peintes par la matière du sol), grille de brume volumétrique plus grosse, lancer de rayons limité à 70 m derrière la caméra. À elles trois : environ 4 ms par image.
- Retirer les arbres du lancer de rayons gagne 2 ms mais délave le sous-bois : refusé.
- Ne pas lancer `perf.py` sous `timeout` : le jeu, privé de sa sortie, peut rester bloqué en mémoire et garder ouverts les fichiers de la carte jusqu'au redémarrage de la machine.

## Points de vue

Jeu fixe dans `Data/montagne/vues.json` (écrit par `montagne_vie.py`), à ne pas renuméroter pour que les itérations se comparent : 01-03 belvédère (matin, aube, couchant), 04-06 lac, 07 cascade, 08 torrent, 09 moulin, 10 sentier, 11 sous-bois, 12 pré et chapelle, 13 cabane, 14-15 intérieur, 16 nuit, 17 pluie, 18 crête, 19 départ, 20 aérienne, 21 cabane au crépuscule, 22 intérieur de la chapelle, 23 ressauts du torrent, 24 bief du moulin.

## Performances

`MSYS_NO_PATHCONV=1 VC_VERROUS=E:/Cities/CityGame/out/verrous python unreal/scripts/perf.py <nom> --cvar "vc.meteo 0 immediat" --carte /Game/Montagne/L_Montagne --lieu nom:x:y:z:cap:champ:tangage` (voir `docs/UNREAL.md`, « Performances »). Objectif : 55 images/s au moins en 3440x1440, préréglage 1.

Après l'itération 2 (26/12, 3440x1440, préréglage 1, temps dégagé, neuf points dans une même série) : **59 à 74 images/s, objectif tenu**. Le même jour, d'autres séries ont donné 51 images/s sur les crêtes et dans la forêt : la machine est partagée et un même contenu varie beaucoup d'une série à l'autre. Comparer dans une même série : les trois réglages posés par la carte y gagnent 5 à 12 images/s (voir « Réglages qui ont coûté cher »). Mémoire vidéo : jusqu'à 15 Go sur 16 pendant ces mesures, un jeu resté bloqué en occupant près de la moitié.

Après l'itération 1 : 53 à 55 images/s.

Levier non imposé : `r.Nanite.MaxPixelsPerEdge 1.35` (réglage « Finesse de Nanite » du menu) gagne 0,5 à 0,8 ms sans différence visible de loin.

## Itération 1 (M2, 26/12)

Torrent refait (méandres, ressauts, barres de blocs, galets au fond et sur la ligne d'eau, eau claire et ambrée, écume étirée), cascade en trois ressauts sur blocs mouillés, moulin et chapelle remodelés (moellons, bardage à clins, sacs, bief à auge ; chapelle ouverte et meublée, petit cimetière), roche projetée sur trois plans, sol moins uniforme, automne plus brun avec arbres nus, lointains plus bleus, lampes et balance des blancs moins orangées. Planche et avant/après : `out/montagne/essais/m2/`.

## Itération 2 (M3, 26/12)

- Belvédère : lèvre de roche cassée à cheval sur le bord, bancs de pierre dessous, touffes, cailloux, feuilles ; plus de rocher qui perce la terrasse.
- Sous-bois : fougères, herbes et conifères aux couleurs d'automne, feuilles mortes en petits tas avec brindilles, champignons, branches, humus, terre et sentiers plus sombres.
- Cascade : quatre formes de rochers, parois de la gorge garnies, pourtour de la vasque semé, embruns permanents.
- Torrent : eau plus claire, écume en bouillons, maillages d'écume aux ressauts. Lac : l'eau laisse voir le fond près des rives.
- Lointains : ombres des nuages sur les versants, crêtes et vallons mieux séparés, canopée moins mouchetée.
- Bâtiments : bardeaux et cheminée de la cabane éclaircis, fumée aux cheminées ; chapelle lambrissée, lampes, cantiques, bouquets, corde de cloche. Feuilles qui tombent autour de la caméra.
- Correctif de plantage : le greffon VCFoule gardait des classes non suivies par le ramasse-miettes et pouvait planter sur la carte de montagne (`VCFouleSousSysteme.h`).
- Marche vérifiée en jeu : les deux ponts, l'entrée de la chapelle et de la cabane, la clôture du belvédère, le gué du torrent.

Planche : `out/montagne/essais/m3/planche.jpg` ; avant et après : `avant_apres.jpg` au même endroit (captures prises juste avant le retrait du rocher qui perçait la terrasse).

## À appliquer après redémarrage de la machine

Deux jeux d'essai sont restés bloqués en mémoire (processus impossibles à arrêter) : ils tiennent presque toute la mémoire vidéo et les fichiers de la carte, qu'Unreal ne peut plus enregistrer. Après redémarrage :

```bash
python tools/montagne_plan.py
"C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python-exit-code 1 -P tools/montagne_export.py -- --lots batis
VC_MONTAGNE=maillages UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/montagne.py -AllowCommandletRendering
```

Cela corrige les barres blanches du torrent (UV en 32 bits ; le réglage passe en commandlet, essayé sans rien enregistrer), et applique l'allée tissée et le verre des lampes de la chapelle. Aucune de ces trois corrections n'a été vue en jeu.

## Points faibles à reprendre (M4), du plus visible au moins visible

1. Torrent : barres blanches sur l'eau tant que l'import ci-dessus n'est pas fait ; ensuite juger l'écume, les bords en segments droits, l'absence de bois en travers.
2. Crêtes et vue aérienne : encore laiteux à midi, canopée en moquette, lointains délavés.
3. Lac : la nappe de brume fait une bande blanche plate sur la vue 04.
4. Cascade : pans latéraux pâles et plats, sol nu et uni au pied, embruns discrets.
5. Moulin : cour et sentiers presque blancs en plein soleil, bord du bassin en hexagone, eau de la roue en bandes droites.
6. Terrasse du belvédère : la texture du sol se répète en carreaux, visible d'en haut.
7. Feuillage : quelques conifères et plaques au sol encore verts.
8. Chapelle : lampes en silhouettes noires et allée qui fait marquage routier tant que l'import n'est pas fait.

Non vérifié : tout ce qui est en mouvement (sens du courant, feuilles qui tombent, fumée), l'aller-retour ville-montagne après cette itération (essai interrompu), le retour des réglages de rendu en quittant la carte.
