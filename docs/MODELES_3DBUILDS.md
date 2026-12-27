# Modèles 3D du jeu : gabarits et 3D Builds

État au 26/12/2026. Deux chaînes, un même atelier Blender (`tools/kit3d/atelier.py` : matières, pièces fermées, UV en mètres, collisions UCX, FBX, manifeste, vignette, contrôles).

| | Gabarits (conseillé) | 3D Builds (essai) |
|---|---|---|
| Source dans le dépôt | `tools/kit3d/gabarits.py` + une fiche JSON par modèle | `tools/kit3d/partdown.py` → `data/modeles/partdown/` |
| Créer un modèle | remplir une fiche (agent Haiku) | écrire de la CAO Partdown (modèle fort) |
| Construire | 2 à 10 s par modèle | environ 2 min pour le kit de 30 pièces |
| Dépendances | Blender | Blender, Node, noyau 3D Builds (hors dépôt) |

## Tout refaire

```bash
python tools/modele.py --tout -j 3     # exemples, fiches, kit, planches : environ 2 min aujourd'hui
```
Options : `--sans-kit`, `--sans-assets`. Même source, même géométrie (au plus quelques faces changent de place dans la liste d'un lancement à l'autre).

**Ce qui ne se refait pas à partir d'un dépôt seul :**
- le noyau 3D Builds (environ 18 Mo, copié de l'artefact dans `~/.cache/cad-3dbuilds/artifact-type`, ou `CAD_3DBUILDS`). Sans lui, `kit_partdown.py` reprend l'export gardé (`data/modeles/partdown/kit_maison_export.json.gz`), valable seulement si `partdown.py` n'a pas changé ;
- l'aspect dépend des textures et du ciel de `assets/` (repli calculé sinon) et des polices Georgia et Arial de Windows (lettrages).

## Le prochain modèle

### Avec un gabarit existant
Voir `docs/MODELES_CONSIGNE_HAIKU.md`. `python tools/modele.py --gabarits <famille>` affiche les paramètres permis.

| Fichier de `tools/kit3d/` | Familles |
|---|---|
| `gabarits.py` | maison, grange, cloture, caisse, tonneau, meuble, enseigne, puits, barque, charrette, vehicule, vitre |
| `gab_batiments.py` | batiment (commerces, ateliers, entrepôts, halles, usines, écoles, gares, moulin...), shotgun, manoir, eglise |
| `gab_ouvrages.py` | tablier (ponts, passerelles, caillebotis), quai, voie, pylone (grue, chevalement, mât de charge), reservoir, cheminee, phare, ruine, tente |
| `gab_engins.py` | bateau (bac, vapeur à roue, maison flottante, coque en chantier, épave), wagon, tramway, caleche |
| `gab_objets.py` | recipient (cassable), tas, outil, poulailler, sechoir, tombe, foyer, indicateur |

Les gabarits couvrent **105 des 240 modèles de la carte** (`monde/catalogue/`, section `carte` ; `PAR_FAMILLE` dans `tools/modele.py`). Restent : la végétation et la flore (32 + l'essentiel des « à classer »), les animaux et leurs traces, les formations rocheuses (terrain), `limite` (repère invisible) et `jouets_de_1920` (écarté).

La file `data/modeles/file.json` porte une tâche par modèle à fabriquer (variantes comprises pour les bâtiments les plus posés), de la plus posée à la moins posée. `--preparer-file` n'ajoute que les entrées du catalogue couvertes qui n'ont encore aucune tâche.

Pièges des gabarits :
- le catalogue est contrôlé sur la plus grande dimension au sol et la hauteur (entre 0,65 et 1,45 fois) ; les bâtiments plus larges que profonds restent face à -y, les autres peuvent être tournés d'un quart de tour (façade vers +x) ;
- les engins (`avant_x`) sont bâtis l'avant vers -y et exportés l'avant vers +x ;
- `tablier`, `quai`, `voie` sont des tronçons le long de x, à rabouter ; le bas des roues des wagons et du tramway est à z = 0 (à poser sur le dessus du rail) ;
- la tôle (`tole`, `tole_ondulee`, `tole_rouillee`) est ondulée en géométrie et peinte par une matière calculée (zinc et rouille) : voir `_tole_onde` dans `atelier.py`.

### Ajouter une famille (modèle fort)
Dans `gabarits.py` : une fonction `construire(m, v)` avec les primitives de `atelier.Modele` (`boite`, `prisme`, `planche`, `tour`, `tube`, `loft`, `anneau`, `balayage`, `texte`, `rivet`, `cabosse`), puis une entrée `Gabarit(nom, aide, paramètres, budget, cassable, dimensions, construire, salissure="route" | "eau")`. Règles : mètres, z en haut, pivot au centre au sol, l'objet regarde vers -y ; une pièce = un solide fermé ; `with m.ensemble("nom")` regroupe les pièces d'un même morceau de casse ; hasard par `m.r` seulement.

### Avec 3D Builds
Modifier `tools/kit3d/partdown.py` (une pièce par fichier `.part.txt`, millimètres), lui donner une matière dans `blender_kit.py` (`MATIERE`, `MODULES`, `CASSABLES`), lancer `python tools/kit3d/kit_partdown.py`. L'export se fait en local avec la commande de 3D Builds (`cli.mjs … ++built`), sans navigateur.

## Contrôles

- Le vérificateur du projet : solides fermés, dimensions (fiche et catalogue), pivot, budget, matières contre description, morceaux cassables, collisions, vignette.
- Deux outils des skills installés (`.claude/skills/`, EL4CTEO/blender-skills, MIT), branchés s'ils sont présents :
  - `check_export` : relit le FBX dans une scène vide (taille, UV et matières) ; son échec est bloquant.
  - `qa_check` : faces superposées (avertissement au-delà de 150 paires) et solides retournés. Il a permis de corriger de vrais défauts : faces coplanaires, UV écrasés sur les tonneaux, clous et pièces décrochés. Sa liste de « pièces flottantes » donne des faux positifs sur les pièces longues : elle n'est pas montrée aux agents (`qa_essai` à la main si besoin).
- Les autres outils des skills n'ont pas servi : UV déjà en mètres (densité constante), matières d'usure écrites dans l'atelier, pas de niveaux de détail (Nanite).

## 3D Builds : avis franc

**Temps et coût observés pour le kit** (61 pièces CAO, 30 modules, 171 000 triangles) : environ 5 min pour écrire `partdown.py`, 3 min de mise au point, 4 min pour l'habillage Blender ; de l'ordre de 80 000 jetons produits par un modèle fort. Machine : 61 pièces construites en 12 s, export en 6 s, étage Blender en 1 min 30. Le coût en argent n'est pas connu.

**Bon pour :** les pièces dures aux cotes exactes (charpente, menuiserie, ferronnerie simple), le contrôle des interférences, une source texte relisible.

**Mauvais pour :** pas d'UV, pas de matières, pas de squelette ; les formes organiques (végétation, animaux, personnages, tissus, tôles embouties) ; les bardeaux et autres répétitions sortent en blocs d'un seul tenant. La notice du type d'artefact dit elle-même qu'il n'est pas fait pour les éléments de jeu : tout l'habillage reste à faire dans Blender.

**Accélère-t-il ? Non.** Les gabarits Python écrits pour Blender sont aussi rapides à écrire, n'ont pas d'étape de conversion ni de dépendance hors dépôt, et un agent Haiku peut s'en servir. 3D Builds est à garder pour une pièce mécanique isolée et précise (instrument, machine), pas pour le décor en série.

Artefact d'essai : « https://claude.ai/artifact/5V3RBXXZYid7VEWJBUoxir » (privé, vide : rien n'y est nécessaire).

## Unreal

`unreal/scripts/modeles.py` importe `out/modeles/` dans `/Game/Modeles` (matières `M_Modele` et `M_ModeleVerre`, instances par matière, morceaux séparés, niveau d'essai avec `VC_EXEMPLE=1`). **Écrit, jamais lancé** : à essayer quand Unreal sera libre.

L'aspect dans Unreal sera plus simple que sur les vignettes : l'écaillage, la rouille, la poussière et la boue sont des matières calculées de Blender, que le script n'approche que grossièrement (teinte, usure aux arêtes par l'alpha des couleurs de sommet, boue au pied). Pour les retrouver, il faudra cuire des textures par modèle ou écrire un matériau maître plus riche.

## Secteur d'essai jouable (village sur pilotis du bayou)

Dix objets finis, plus la pagaie : chaise, banc, table, seau, caisse, tonneau, lanterne, nasse, pirogue, porte de cabane. Matières cuites, parties mobiles, prises, gestes du personnage.

```bash
# textures cuites, FBX par partie, GLB articulé, images (tout, ou une liste : -- chaise,porte)
blender -b --factory-startup --python-exit-code 1 -P tools/kit3d/pret.py
python blender/objets_gestes.py             # gestes et entrées des objets dans data/modeles/interactions.json
blender -b --factory-startup --python-exit-code 1 -P blender/objets_gestes_animer.py -- --fbx --avec-maillage
# contrôle d'une passe de gestes : ajouter --film 8 --controle defauts.json, puis
python blender/objets_gestes_animer.py planches out/modeles/gestes <dossier des planches>
```

| Fichier | Contenu |
|---|---|
| `tools/kit3d/secteur.py` | repère de chaque objet, parties mobiles, pivots, prises, animations, sons |
| `tools/kit3d/pret.py` | cuisson BC/ORM/N, `SM_*.fbx` (pivot de la partie, collisions `UCX_`), GLB, `data/modeles/secteur_bayou.json` |
| `blender/objets_gestes.py` | gestes (format de `docs/GESTES.md`), écrit `gestes_secteur.json` |
| `blender/objets_gestes_animer.py` | `gestes_animer.py --catalogue objets` avec pénétration sur le maillage et décor |
| `data/modeles/passes/secteur.json` | corrections de chaque passe et nombre de passes |

Import : `unreal/scripts/modeles.py` avec `VC_SECTEUR=1` (`VC_SQUELETTE` pour un squelette déjà en place). **Jamais lancé.** Normales cuites en OpenGL (le script inverse le vert). L'os « objet » des gestes porte le GLB de l'objet sans décalage. Sons : noms seulement, aucun fichier.

## Véhicules : gabarit ou modèles téléchargés

Planches : `out/modeles_avant_apres/`. Face aux Ford T et camion de 1917 de `assets/voitures/` (CC BY, voir `assets/CREDITS.md`), sous le même éclairage :
- le gabarit est **au-dessus** pour la matière, l'usure, l'intérieur et le détail de près ;
- les téléchargés restent **au-dessus pour la silhouette** : roues plus fines, dessous plus ajouré, courbes d'ailes et de pavillon plus justes.

Conseil : pour les deux ou trois véhicules que le joueur approchera le plus, reprendre la **forme** des modèles téléchargés et leur appliquer les matières d'usure de l'atelier (pas encore essayé) ; garder le gabarit pour les variantes, les couleurs, le trafic et la casse (100 morceaux par véhicule, ce que les téléchargés n'ont pas).

Budget : un véhicule de près fait environ 86 000 triangles et 18 matières ; pour du trafic lointain, prévoir Nanite ou une version allégée.
