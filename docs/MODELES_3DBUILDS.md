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
Voir `docs/MODELES_CONSIGNE_HAIKU.md`. Familles : maison, grange, cloture, caisse, tonneau, meuble, enseigne, puits, barque, charrette, vehicule, vitre (`python tools/modele.py --gabarits <famille>`).

`--preparer-file` ajoute à la file les entrées de `data/carte/catalogue_modeles.json` couvertes par une famille : **18 sur 240 au plus**. La végétation (32), les bâtiments particuliers (église, hangar, phare, usine…), les ouvrages (ponts, voies) et les 120 entrées « à classer » (surtout de la flore et des détails de nature) n'ont pas de gabarit.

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

## Véhicules : gabarit ou modèles téléchargés

Planches : `out/modeles_avant_apres/`. Face aux Ford T et camion de 1917 de `assets/voitures/` (CC BY, voir `assets/CREDITS.md`), sous le même éclairage :
- le gabarit est **au-dessus** pour la matière, l'usure, l'intérieur et le détail de près ;
- les téléchargés restent **au-dessus pour la silhouette** : roues plus fines, dessous plus ajouré, courbes d'ailes et de pavillon plus justes.

Conseil : pour les deux ou trois véhicules que le joueur approchera le plus, reprendre la **forme** des modèles téléchargés et leur appliquer les matières d'usure de l'atelier (pas encore essayé) ; garder le gabarit pour les variantes, les couleurs, le trafic et la casse (100 morceaux par véhicule, ce que les téléchargés n'ont pas).

Budget : un véhicule de près fait environ 86 000 triangles et 18 matières ; pour du trafic lointain, prévoir Nanite ou une version allégée.
