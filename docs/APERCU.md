# La visite en direct

Une page à garder ouverte dans le navigateur : on se promène dans une zone et les corrections apparaissent toutes seules dès qu'un script
régénère les données. La caméra ne bouge pas (si le sol monte, elle monte avec lui). C'est un aperçu : **le rendu qui fait foi reste celui
d'Unreal**.

## Lancer

```bash
python tools/apercu/serveur.py                 # quartier neuf des Monts, http://127.0.0.1:8765/
python tools/apercu/serveur.py --zone fleuve --ouvrir
python tools/apercu/serveur.py --copie <dossier>   # essai sur une copie : <dossier>/plan et <dossier>/Data
```

Entrée `visite` dans `.claude/launch.json`. Rien à installer : Python (numpy, Pillow) et three.js 0.188.0 rangé dans `tools/apercu/lib/three/`.
Le serveur n'écoute que sur 127.0.0.1, refuse les autres origines et n'écrit que dans `out/apercu/`.

La première ouverture d'une zone convertit ses modèles (quelques minutes, les arbres d'abord ; la page se complète au fur et à mesure), puis
le cache sert.

## Se déplacer

| Touche | Action |
|---|---|
| clic / Échap | capturer / libérer la souris (mouvement brut, sans l'accélération de Windows) |
| glisser, bouton gauche ou droit enfoncé | regarder sans capturer la souris (seul moyen dans le volet de l'application Claude) |
| réglette « Souris », Page haut / Page bas, + / − du pavé | sensibilité, gardée d'une fois sur l'autre ; case « haut et bas inversés » |
| Z Q S D (ou W A S D), flèches | avancer, reculer, côtés |
| Maj, molette | courir ; vitesse |
| F ; Espace / C | voler ou marcher ; monter / descendre |
| L, 1 à 9 | lieux, vues et notes ; neuf premières vues |
| T | heure suivante |
| G | léger / beau |
| X | surligner ce que la dernière mise à jour a changé |
| V | comparer : actuel, avant la mise à jour, ancien quartier du jeu (Monts) |
| N | poser une note sur ce qu'on vise |
| H | aide |

## Notes

`N`, une phrase, Entrée. Chaque note est ajoutée à `out/apercu/notes.jsonl` (heure, zone, point visé en mètres dans le repère de la zone,
position et cap de la caméra, objet visé, texte). Un piquet orange la montre ; elle figure dans le panneau « Lieux ».

## Zones

| `--zone` | Sources (lues, jamais écrites) |
|---|---|
| `monts` | `out/migration/m5_monts/sortie/{plan,Data}` + `place.json` |
| `monts_jeu` | `out/montagne/plan`, `out/secteurs/montagne`, `unreal/VieuxCarre/Data/montagne/vues.json` |
| `fleuve` | `out/migration/m5_fleuve/{fleuve.json,terrain.npz,ue}`, modèles du bayou `out/bayou/ue` |
| `garden` | `out/secteurs/garden`, `unreal/VieuxCarre/Data/garden/vues.json`, `out/bayou/ue`, dernière passe de `out/migration/m4/bords/p*` |
| `prairies`, `geants` | `out/zones/09/ue` et `out/zones/03/ue` (poses et modèles calculés pour Unreal), sol de `out/carte/socle` |

Modèles : les FBX des ateliers sont lus directement (`fbx.py`, sans Blender). Une zone se met à jour quand un de ses fichiers de données
ou de ses FBX change, après 1,2 s de calme.

## Ce que l'aperçu ne montre pas

Personnages, animaux, véhicules en mouvement, sons, météo, pluie, intérieurs éclairés, brume volumétrique, matières exactes d'Unreal
(sol et rochers surtout). Les objets du Vieux Carré cités par les zones (`/Game/Ville/...` : voiture, bananiers, pots) manquent. Les vitres
sont opaques. Au loin, les arbres sont des images à plat tirées des modèles.

Zones naturelles (Prairies, Forêt des géants) : les arbres coupés en rameaux pour Unreal sont montrés entiers, l'herbe et les fleurs perdent
des brins avec la distance, le sol s'arrête à 260 m du secteur et les monarques sont posés mais immobiles.

## Fichiers

`tools/apercu/` : `serveur.py` (serveur, surveillance), `zones.py` (sources vers blocs binaires), `modeles.py` et `fbx.py` (modèles),
`web/` (page ; `souris.js` pour le regard, `marche.js` pour les pas). Cache dans `out/apercu/` (`blocs/`, `modeles_<zone>.json`), purgé seul : on garde l'état courant, le précédent et les modèles.
On peut effacer tout `out/apercu/` sauf `notes.jsonl`.
