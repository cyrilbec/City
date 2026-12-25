# Outils pour créer les histoires

**À lire avant de préparer ou d'implémenter une histoire**, avec `docs/HISTOIRES.md` (format des données).

## La règle

1. **Se servir d'abord des outils ci-dessous.** Ne pas refaire à la main, ni avec un agent qui surveille, ce qu'un script fait.
2. **S'il manque un outil, l'agent qui en a besoin l'écrit** : dans `tools/histoires/` (jamais dans un dossier temporaire), réutilisable pour toutes les histoires (nom de l'histoire en argument, pas de chemin de session en dur).
3. **Puis il le documente ici** (une ligne dans le tableau : commande, à quoi il sert, ce qu'il prend et rend), pour que les agents suivants en profitent.
4. Un outil incomplet ou faux se corrige sur place, et la ligne est mise à jour. Pas de deuxième script à côté.
5. La qualité des histoires et des graphismes passe avant l'économie de tokens : le script fait le répétitif, le modèle écrit et juge les images.

## Après chaque histoire : rendre la suivante moins chère

Une histoire n'est finie qu'une fois ces cinq points faits.

1. **Tout ce qui a été fait deux fois à la main** devient un outil, ou une option d'un outil existant.
2. **Tout défaut trouvé en jeu** devient un contrôle dans `tools/verif_histoires.py`, pour ne plus jamais lancer Unreal pour le découvrir.
3. **Toute scène réussie** (dîner, filature, mort…) entre dans la bibliothèque de scènes, réglable par ses données.
4. **Tout lieu ou cadrage validé** entre dans le catalogue des lieux ; toute voix validée, dans la fiche des personnages.
5. **Une ligne dans `docs/JOURNAL_HISTOIRES.md`** : coût, essais, ce qui a coincé, ce qui a été ajouté.

Avant d'en commencer une, lire ce journal : si le même blocage y figure deux fois, le corriger d'abord. Si une histoire coûte plus que la précédente sans être plus riche, dire pourquoi dans le journal.

## Outils existants

| Commande | À quoi il sert |
|---|---|
| `python tools/verif_histoires.py [<id>] [--chemins]` | contrôle une histoire sans lancer Unreal (champs, maillages, images, voix ; trajets avec `--chemins`) |
| `assets/generateur_voix/venv/Scripts/python.exe tools/generer_voix.py --histoires <id> [--refaire] [--liste]` | génère les voix des répliques (GPU : sous `verrou`) |
| `blender -b --factory-startup -P blender/dur/build.py -- [noms] [--sans-apercu]` | modèles des images dures → `out/dur/` |
| `unreal/scripts/dur.py` (commande en tête du fichier) | importe ces modèles sous `/Game/Histoires/Dur` (sous `verrou_ue`) |
| `python tools/dur_images.py`, `python tools/dur_sons.py` | documents à plat et sons synthétisés des images dures |

## Scripts d'essai, à reprendre

`tools/histoires_essais/` est la copie des scripts de l'agent de la mécanique : `essai.sh <nom> <histoire> [options]` (déroulé scripté dans Unreal), `voix.sh <id>…`, `chaine3.sh` (essais à la file), `build.sh`.
Ils contiennent encore des chemins temporaires en dur et **ne sont pas utilisables tels quels** : en faire la « fabrique » de `tools/histoires/`.

## Ce qui manque

Liste et ordre dans `docs/TODO.md`, « Outils pour créer des histoires à moindre coût » : fabrique, catalogue des lieux, tri des captures, bibliothèque de scènes, fiche de règles et de personnages.

## Verrous

Une seule session Unreal (`verrou_ue`) et une seule tâche sur la carte graphique (`verrou`) à la fois. Rendre ceux qu'on a pris, jamais ceux des autres.
