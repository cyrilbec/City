# Zone montagneuse : les monts de la Brume

Carte `/Game/Montagne/L_Montagne` : région inventée d'allure appalachienne (crêtes successives, lac aux Corbeaux, torrent et chute du Voile, forêt d'automne, moulin, chapelle, cabanes). Aucune carte réelle ni lieu précis copié.

## Le quartier dans la grande carte (28/12, lot M5b)

Le relief, les eaux et les sentiers suivent la grande carte (raccord de 5 cm au plus au bord) ; le lac est posé sur celui de la carte. Au-delà du quartier,
sol, eau et forêt viennent du socle ; sur la carte à part `L_Montagne`, l'étape `niveau` pose le relief des blocs voisins (`alentours()`).
- On arrive à pied par l'ouest ou par l'est ; pas de route carrossable jusqu'au quartier.
- Dans `L_Monde`, l'heure, le ciel et l'exposition sont ceux de la ville ; le greffon ne règle que la lumière qui passe entre les feuilles
  (`vc.montagne.fuite`), les nappes et les pièces.
- Vues du quartier dans la grande carte : `python tools/socle_vues.py <nom> --zone-vues montagne:07_cascade,12_pre_chapelle`.
- Moins bien qu'avant : torrent en marches au lieu du ruisseau en sous-bois, panorama de la crête fermé par les arbres, paroi derrière la cabane peu
  naturelle (plaques pâles et rochers noirs collés). Au loin, arbres et maisons provisoires du socle sur la rive opposée du lac.

## Chaîne

```bash
python tools/montagne_assets.py           # une fois : modèles et matières Poly Haven (CC0) dans assets/montagne/
python tools/montagne_plan.py --carte     # relief, eaux, sentiers, forêt, décor, vie -> out/montagne/plan/, out/secteurs/montagne/ et la fiche monde/zones/04_monts_de_la_brume/lac_aux_corbeaux.json
"C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python-exit-code 1 -P tools/montagne_export.py
                                          # maillages FBX -> out/montagne/ue/ ; -- --lots sol,eau,arbres,couvert,rochers,batis pour n'en refaire qu'une partie
python tools/montagne_sons.py             # boucles synthétisées : chute, torrent, roue, feu, vent
UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/montagne.py -AllowCommandletRendering
                                          # VC_MONTAGNE=materiaux,maillages,sons,niveau ; maillages incrémentaux ; VC_FORCER_MAT=M_MSol,... pour refaire un maître
python tools/montagne_essai.py v1         # captures des points de vue numérotés et planche de contact -> out/montagne/essais/v1/
```

Les binaires du secteur (`lac_aux_corbeaux/`, positions de la forêt, ignorés de git) sont refaits par `montagne_plan.py` : après un clone, lancer le plan avant de jouer. La même graine donne la même région.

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
- Les trois lieux du menu (`VCMenuSousSysteme.cpp`) portent une altitude en dur : la revoir si le relief change, sinon le joueur arrive sous terre.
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
- `montagne_export.py` ne réécrit que les FBX dont la géométrie a changé (`out/montagne/ue/empreintes.json`). Une matière dont le réglage change dans le code est reprise dans `matieres.json` au passage suivant (auparavant l'ancienne valeur restait), puis appliquée par l'étape `materiaux`.
- Bruit dans une matière, loin de l'origine : le hachage à virgule de `BRUIT` ne donne pas le même nombre à deux pixels voisins pour le même nœud (grandes coordonnées), et la pente du bruit saute le long de lignes régulières. Sur l'eau calme, c'étaient les « lignes ondulées » de la retenue. `M_MRiviere` utilise un hachage entier (`BRUIT_EXACT`).
- Les UV des maillages Unreal sont en 16 bits par défaut : une distance de plusieurs centaines de mètres le long d'un torrent saute alors de 50 cm, et l'eau se raie de barres blanches. `montagne.py` demande des UV en 32 bits pour les `mt_eau*`.
- La carte pose elle-même quelques réglages de console tant qu'on y est (`ReglagesCarte` dans `VCMontagne.cpp`) : pas de carte d'ombre des nuages (leurs ombres sont peintes par la matière du sol), grille de brume volumétrique plus grosse, lancer de rayons limité à 70 m derrière la caméra. À elles trois : environ 4 ms par image.
- Retirer les arbres du lancer de rayons gagne 2 ms mais délave le sous-bois : refusé.
- Ne pas lancer `perf.py` sous `timeout` : le jeu, privé de sa sortie, peut rester bloqué en mémoire et garder ouverts les fichiers de la carte jusqu'au redémarrage de la machine.

## Points de vue

Jeu fixe dans `Data/montagne/vues.json` (écrit par `montagne_vie.py`), à ne pas renuméroter pour que les itérations se comparent : 01-03 belvédère (matin, aube, couchant), 04-06 lac, 07 cascade, 08 torrent, 09 moulin, 10 sentier, 11 sous-bois, 12 pré et chapelle, 13 cabane, 14-15 intérieur, 16 nuit, 17 pluie, 18 crête, 19 départ, 20 aérienne, 21 cabane au crépuscule, 22 intérieur de la chapelle, 23 ressauts du torrent, 24 moulin depuis la retenue (seuil, prise d'eau, bief, roue), 25 moulin et rivière depuis l'aval, au ras de l'eau. 09, 24 et 25 montrent ensemble le moulin et la rivière.

## Performances

`MSYS_NO_PATHCONV=1 VC_VERROUS=E:/Cities/CityGame/out/verrous python unreal/scripts/perf.py <nom> --cvar "vc.meteo 0 immediat" --carte /Game/Montagne/L_Montagne --lieu nom:x:y:z:cap:champ:tangage` (voir `docs/UNREAL.md`, « Performances »). Objectif : 55 images/s au moins en 3440x1440, préréglage 1.

Après l'itération 3 (26/12, 3440x1440, préréglage 1, temps dégagé, onze points dans une même série, machine au repos) : **61 à 65 images/s, objectif tenu** (belvédère 63, lac 64, cascade 66, forêt 65, pré 65, cabane 63, crête 64, vue aérienne 61, torrent 63, moulin 65, départ 65 ; 99e centile 16 à 18 ms ; mémoire vidéo au plus 8,2 Go).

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

## Itération 3 (M4, 26/12)

- Imports restés en attente appliqués et vus en jeu : plus de barres blanches sur le torrent, allée tissée et verre dépoli des lampes de la chapelle.
- Torrent : blocs moussus émergés, troncs couchés en travers avec branches prises dedans, arbustes et fougères sur les berges. Le ruisseau de la vasque descend sur ses 70 derniers mètres au lieu de finir par un mur d'eau au bord du lac.
- Cascade : lèvres irrégulières et semées de blocs, sol du cirque garni, parois latérales moins pâles.
- Lac : dix petites écharpes de brume au lieu d'une nappe blanche plate.
- Lointains : crêtes adoucies, collines qui ferment le tour (plus de bande plate à l'horizon), perspective aérienne moins laiteuse à midi, canopée aux tailles inégales ; arbres abaissés au bout du sentier de crête.
- Sol : second échantillon tourné contre la répétition, sentiers et cours moins clairs, presque plus de reflet rasant sur la terre sèche (la cour du moulin était blanche) ; aires de terre battue et aire du départ semées.
- **Le moulin est au bord de la rivière** (il en était à 53 m, avec un bief qui commençait en l'air et un canal de fuite qui finissait en flaque). Le torrent file droit devant lui ; en amont, un seuil de pierres (`mt_barrage`) retient une retenue (eau à 54,3 m), la prise d'eau à vanne y alimente le bief (auge de planches sur piles de rondins), la roue prend l'eau de côté, trempe dans la vasque (51,5 m) et l'eau repart dans la rivière : elle ne remonte jamais. Plancher du moulin à 52,65 m, porte vers l'aval, sentiers, clairière, meunier, panneau et sons déplacés avec lui.
  Réglages : `BARRAGE` et `LIEUX["moulin"]` dans `montagne_plan.py` (lit, niveaux, largeurs, blocs écartés), `barrage()` et `moulin()` dans `montagne_batis.py` (`AXE` : hauteur de la roue), `barrage_eau()` et la coupure du ruban du torrent au seuil dans `montagne_export.py` (sans elle, le torrent tend une nappe pleine largeur du haut en bas). Devant le moulin l'eau est rendue plus profonde de couleur et un peu ridée (couleur de sommet B du ruban, lue par `M_MRiviere`) : sans cela, en plein soleil, on ne voyait que le lit et pas de rivière. Pas d'embruns au moulin : leurs disques faisaient des boules blanches ; l'écume est dans les maillages d'eau.
- Cabane : appui et linteau aux fenêtres (il y avait un jour sous et sur chacune), vitre sombre vue du dedans la nuit, lampe à pétrole sans verre opaque (bâton noir), fond d'âtre en pierres noircies.
- Feuilles qui tombent : elles s'effacent près de l'objectif.
- Essai du mouvement : une vue avec `"action": "bouge"` prend une seconde image `<nom>_b.png` un huitième de seconde après (liste de vues à part, `--plus="-VCMontagneVuesFichier=<chemin>"`).

Planche : `out/montagne/essais/m4/planche.jpg` ; avant et après : `avant_apres.jpg` au même endroit.

Vérifié : eau du torrent, cascade, roue et eau du moulin, herbes, feuilles et fumée bougent (différences entre deux images ; les cours d'eau sont ordonnés vers l'aval, sens dans lequel la matière fait défiler l'écume) ; aller-retour ville et montagne ; les quatre réglages de rendu posés par la carte sont rendus en la quittant (journal, « réglage rendu en quittant ») ; VCMontagne compile et la carte se lance sans le moteur d'histoires.

## Le moulin d'abord (M5, 26/12)

- Seuil (`barrage()` dans `montagne_batis.py`) : un talus de rochers scannés (Poly Haven, déjà dans `assets/`, réduits à 1 400 faces) de toutes tailles, mouillés, sombres et moussus, quatre échancrures (`ECHANCRURES`) et le reste de la crête au sec. Comme les autres ouvrages, il demande `assets/` pour être reconstruit.
- Eau du seuil (`mt_eau_barrage`, dans le même fichier) : posée sur les rochers par lancer de rayons, elle en suit les bosses, mousse aux ressauts et au pied, avec gouttes et filets perdus.
- Roue et bief : deux voiles dans les augets du côté amont, auge plus pleine avec filets en surface, fuites de l'auge, éclaboussures.
- Berges (`abords_seuil` dans `montagne_plan.py`) : galets à fleur d'eau, joncs, fougères, racines, feuilles mortes au sol et sur l'eau, rochers dans le courant ; dans la matière du sol, vase au ras de l'eau, feuilles noires et mousse sur les berges ; la berge nord descend en pente. Plus de cailloux isolés dans la clairière, plus de rocher perçant la retenue.
- Le moulin a ses propres bardeaux grisés (`mt_bardeau_moulin`) ; les toits des cabanes et de la chapelle ne changent pas.

Images par seconde après M5 (3440x1440, préréglage 1, mêmes onze points) : 58 à 65, moulin 62 à 65 sur trois séries, objectif tenu. Deux séries faites pendant qu'un autre programme travaillait donnaient 44 à 50 par à-coups, avec le même temps de carte graphique (15 ms) : à ne pas retenir.

Planche : `out/montagne/essais/m5/planche.jpg` ; avant et après : `avant_apres.jpg` au même endroit.

## Points faibles qui restent

1. Crêtes et vue aérienne : encore pâles et lisses au loin, canopée qui reste un tapis vue d'avion.
2. Torrent : écume en taches plates très blanches, pas de bouillons en volume ; bords de l'eau encore nets par endroits.
3. Cascade : voiles d'eau très blancs et lisses, rochers des pans en blocs qui se ressemblent, embruns discrets.
4. Moulin : les pierres du mur sont encore des blocs réguliers, claires en plein soleil, et le bâtiment est plus massif qu'un vrai moulin à clins ; l'eau de la roue est peu visible de face (cachée par les montants et les piles) ; les nappes du seuil gardent un bord droit sur la crête et des filets lisses de près ; joncs tous pareils ; la clairière reste nue et orangée.
5. Rive du lac : bord en segments droits de près (vue 17).
6. Sols nus des aires (départ, cabane, moulin) : encore unis et orangés.
7. Vitres des fenêtres la nuit vues du dehors et flammes de l'âtre : très simples.

Marche vérifiée en jeu autour du moulin : du sentier jusqu'à la porte, le seuil arrête (on ne passe pas sur la retenue), la rivière se traverse à gué en aval.

Non vérifié : le sens du courant à l'œil en jouant, le son, le meunier et les promeneurs en mouvement près du moulin, une marche complète après les blocs ajoutés au torrent et à la cascade.
