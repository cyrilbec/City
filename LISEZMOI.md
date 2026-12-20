# Générateur de villes

Une fiche JSON (`presets/`) décrit la ville ; le générateur en tire un plan cohérent, puis Blender construit la 3D.

```powershell
python generate.py presets/vieux_carre.json --3d
python generate.py presets/vieux_carre.json --vues rue,nuit
python generate.py presets/vieux_carre.json --ouvrir
python generate.py presets/vieux_carre.json --3d --nuit
python generate.py presets/vieux_carre.json --ouvrir --nuit
```

Vues de jour du Vieux Carré : `cathedrale`, `photo`, `statue`, `facade`, `square`, `artistes`, `angle`, `rue`, `orleans`, `aerien` ; dans la cathédrale : `entree`, `orgue`.
Vues du soir : `nuit` (Bourbon Street, heure bleue), `nuit_cathedrale` (ciel violet, projecteurs), `nuit_place` (après la pluie),
`couchant`. `--vues all` les calcule toutes.

`--vie` écrit `vie.json` (cheminements, voies, activités, densités, pour Unreal) ; `--sons` écrit `sons.json` (fonds sonores par zone, sources placées, cloches, sols des pas : `docs/SONS.md`) ; `--apercu-vie` rend 3 instants de passants animés ; `--passants` exporte les personnages animés (FBX, environ 35 min).

`--meteo soleil|couvert|pluie|brume` (défaut `soleil`) change l'ambiance de jour : ciel gris et ombres douces, pluie (sol mouillé, flaques, rayures, parapluies), matin brumeux côté fleuve ; fichiers `rendu_<vue>_<météo>.png`. Sans effet sur les vues de nuit, sauf `pluie` (rayures).

`ville.blend` s'ouvre de jour, en vue matériaux. `ville_nuit.blend` s'ouvre de nuit, en vue rendue : les lampes éclairent
vraiment, mais l'image se précise quand on s'arrête.

Textures, objets, passants et statue se trouvent dans `assets/` (sources et licences : `assets/CREDITS.md`). `python tools/assets.py --fetch` les
télécharge. Sans ce dossier, la ville se construit avec des matériaux calculés, sans passants ni mobilier photographié.

Se promener dans Blender : menu **View > Navigation > Walk Navigation**, puis flèches du clavier et souris
(Maj pour courir, Tab pour activer la gravité, clic pour s'arrêter).

## Ce que règle la fiche

| Clé | Effet |
|---|---|
| `seed` | Variante : même graine, même ville |
| `layout` | `grid` (damier), `organic` (tissu ancien), `radial` (étoile) |
| `widths`, `sidewalk` | Largeur des rues et des trottoirs, en mètres |
| `grid` / `organic` / `radial` | Réglages de la trame : noms des rues, taille des îlots, irrégularité, nombre d'avenues |
| `water`, `parks` | Fleuve (côté, distance, largeur) et part d'îlots en parcs |
| `districts` | Quartiers : zone, largeur et profondeur des parcelles, mélange de styles, part de commerces |
| `styles` | Nouveaux types de bâtiments, ou variantes par `extends` (bibliothèque : `cityforge/styles.json`) |
| `landmarks` | Monuments placés par les rues qui bordent leur îlot. `napoleon_house` (Napoleon House) occupe l'angle d'un îlot bâti : `streets`, `facing` (rue de la façade courte), `corner` (rue de la façade longue, à gauche de la précédente vue de la rue), `width` (12,6), `depth` (30, cour comprise), `batie` (22), `etat` : `patine` (défaut) ou `recent` |
| `props` | Lampadaires et arbres d'alignement |
| `props.signs` | Panneaux et plaques de rue : `none` ou `us` |
| `props.crowd` | Affluence : 0 (rues vides) à 1 et plus |
| `props.skyline` | Gratte-ciel au loin : `none`, `north`, `south`, `east`, `west` |
| `props.outskirts` | Faubourgs autour de la ville, et autre rive s'il y a un fleuve : `none`, `houses` (maisons basses), `blocks` (immeubles) |

Une clé inconnue est refusée avec la liste des clés possibles.

## Organisation

- `cityforge/` : plan (rues, îlots, parcelles, bâtiments) et contrôle de cohérence. Aucune dépendance.
- `assets/` : ressources téléchargées ; `modeles.blend` et `passants_v2.blend` en sont des versions préparées, recréées si on les efface.
- `blender/` : matériaux, bâtiments, monuments et vie de rue : `people.py` (passants), `vehicles.py`, `commerce.py` (vitrines, étals,
  plantes), `nature.py` (oiseaux, déchets, petits équipements), `night.py` (ambiances du soir), `leger.py` (versions simplifiées pour la vue interactive).
- `out/<ville>/` : `city.json` (plan lisible par un autre moteur), `plan.svg`, `ville.blend`, rendus.
- `docs/` : guides pour poursuivre le travail, `REALISME.md` et `UNREAL.md`. Les conventions du code sont dans `CLAUDE.md`.
