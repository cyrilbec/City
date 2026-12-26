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

## La fabrique : la marche normale

Une fois `histoire.json` écrit (règles et personnages : `docs/REGLES_HISTOIRES.md` ; lieux et cadrages : `docs/LIEUX_HISTOIRES.md`) :

```bash
python tools/histoires/fabrique.py <id> --plan          # contrôle, cadrages douteux, voix à faire, essais prévus : quelques secondes
python tools/histoires/fabrique.py <id>                 # tout, sans surveillance (en arrière-plan) → out/fabrique/<id>/rapport.txt
python tools/histoires/fabrique.py <id> <id> <id>       # à la file
python tools/histoires/fabrique.py --tout --sauf <id>   # toutes les autres → out/fabrique/resume.txt
```

Pour chaque histoire, dans l'ordre : contrôle ; **modèles** (maillages `/Game/Histoires/Dur`, images et sons que le contrôle dit absents : construits et importés, eux seuls, `modeles.sh`, détail dans `modeles.txt`) ; voix ; essais ; planche résumé.
**Sans surveillance** : une histoire en échec n'arrête pas les autres. Un essai est arrêté au bout d'un délai (deux fois sa durée estimée, au moins 20 min ; `--delai s` ou `VC_DELAI`), un verrou est attendu 4 h au plus (`--attente-max`) ; seuls les processus lancés par la fabrique sont arrêtés, et son verrou est rendu.
`out/fabrique/resume.txt` : une ligne par histoire (fins atteintes/total, captures douteuses, durée de jeu estimée, rapport), réécrit après chacune.

1. Lire `resume.txt`, puis **le rapport**, pas les journaux ; n'ouvrir `out/essais/fab_<id>_<fin>/journal.txt` que pour une fin en échec.
2. Regarder `out/fabrique/<id>/resume.jpg` (et `resume_2.jpg`) : toute l'histoire sur deux pages au plus, les captures douteuses en tête, encadrées en rouge ; les planches d'un essai (`planche.jpg`) seulement pour creuser.
3. Juger les cadrages : `catalogue.py --valider` / `--rejeter <capture>`.
4. Corriger, relancer la même commande : les essais réussis d'un `histoire.json` inchangé ne sont pas refaits (`--refaire` après une compilation).

Options : `--sans-voix`, `--sans-essais` (rien dans Unreal), `--sans-modeles`, `--sans-attendre` (rien sur la carte graphique si le verrou Unreal est pris), `--complet`, `--fins a,b`, `--sobre`, `--chemins`, `--forcer`.
Après le premier essai, les suivants partent du dernier acte qui donne la même suite : bien plus court, et cela prouve aussi que les actes se suffisent.

## Outils existants

| Commande | À quoi il sert |
|---|---|
| `python tools/histoires/fabrique.py <id>… \| --tout [--sauf a,b]` | la chaîne entière, à la file : contrôle, modèles et voix manquants, un essai par fin, tri, planches, catalogue, rapports courts, `resume.txt` ; code 1 s'il reste un échec |
| `python tools/histoires/duree.py <id>… \| --tout [--detail]` | sans Unreal : durée de jeu estimée par fin (voix, cinématiques, trajets, choix et lectures), cible 25 à 40 min ; `--essai` : durée du déroulé scripté |
| `bash tools/histoires/modeles.sh construire\|images\|importer <noms…>` | modèles (`blender/dur/build.py`), images rendues (`images.py`) ou import `VC_DUR` des seuls noms donnés, sous verrou ; appelé par la fabrique |
| `python tools/histoires/chemins.py <id> [--sobre] [--complet]` | sans Unreal : pour chaque fin, les `-VCHistoireChoix` à donner, l'étape de départ possible, les fins inatteignables |
| `python tools/histoires/tri.py <dossier d'essai> <id>` | signale les captures noires, surexposées, unies, en double, figées, une tête coupée ou celui qui parle hors champ ; ne juge pas la beauté |
| `python tools/histoires/tri.py --plans <id>` | sans Unreal : plans dont la caméra rate celui qui parle ou lui coupe la tête (calculé, sans les murs ; parfois voulu) |
| `python tools/histoires/catalogue.py` | réécrit `docs/LIEUX_HISTOIRES.md` (lieux déjà employés, plans vus en jeu) |
| `python tools/histoires/catalogue.py --pres <x> <y> [niveau] [rayon_m]` | cadrages autour d'un point, à recopier : `de`, `regarde`, `champ`, places des acteurs, vu ou non |
| `python tools/histoires/catalogue.py --captures <dossier> <id>` puis `--valider` / `--rejeter <capture>` | note les plans « vus » d'après les captures, puis « validés » après les avoir regardés (`docs/lieux_vus.json`) |
| `python tools/verif_histoires.py [<id>] [--chemins]` | contrôle une histoire sans lancer Unreal (champs, maillages, images, voix ; trajets avec `--chemins`) |
| `assets/generateur_voix/venv/Scripts/python.exe tools/generer_voix.py --histoires <id> [--refaire] [--liste]` | génère les voix des répliques (GPU : sous `verrou`) ; efface les prises des textes disparus (sauf avec `--liste`) ; **interrompu, il reprend** où il en était (`voix/en_cours.json`) |
| `blender -b --factory-startup -P blender/dur/build.py -- [noms séparés par des espaces] [--sans-apercu]` | modèles des images dures → `out/dur/` |
| `unreal/scripts/dur.py` (commande en tête du fichier) | importe ces modèles sous `/Game/Histoires/Dur` (sous `verrou_ue`) ; supprime l'ancien maillage avant d'importer : un réimport par-dessus a réduit des maillages à quelques triangles, ou à 1/100 de leur taille, sans aucune erreur |
| `python tools/dur_images.py [noms…]`, `python tools/dur_sons.py [histoire/nom…]` | documents à plat et sons synthétisés des images dures (sans nom : tous) |
| `bash tools/histoires/essai.sh <nom> <id> [-VCHistoireChoix=0,9 -VCHistoireEtape=… -VCHistoireReprise=… -VCImagesDures=0]` | déroulé scripté dans Unreal (carte choisie d'après la fiche ; `verrou_ue`) → `out/essais/<nom>/journal.txt` et captures |
| `bash tools/histoires/vues_bayou.sh <nom> [fichier.json] [-VCDiagPerso]` | vues du bayou sans histoire (liste de `unreal/VieuxCarre/Data/bayou/`, par défaut `vues_assise.json` : Camille assise dans la barque, de près) → `out/essais/<nom>/` ; `-VCDiagPerso` écrit au journal chaque pièce du personnage (parent, os, hauteur) à chaque vue ; une vue accepte aussi `cote` / `avant` (caméra à côté et devant, en mètres) et `console` (commandes séparées par « ; », pour comparer des réglages en un seul lancement) ; `verrou_ue` |
| `python tools/histoires/planche.py <dossier> <sortie.jpg> [motif] [colonnes] [largeur] [par_page]` | toutes les captures d'un essai sur une image (ou des pages), à regarder en une fois |
| `python tools/histoires/planche.py --resume <id> [sortie.jpg]` | refait la planche résumé d'une histoire depuis `out/essais/fab_<id>_*` : sans les quasi-doublons, douteuses en tête, deux pages au plus |
| `bash tools/histoires/compiler.sh` | compile les greffons du jeu (`verrou_ue`) → `out/compilation.log`, n'affiche que les erreurs |
| `bash tools/histoires/voix.sh <id>…` | voix, histoire par histoire, sous `verrou` |
| `python tools/histoires/libre.py <x> <y> [z] [largeur] [profondeur]` | objets solides du Vieux Carré dans un rectangle : où poser un décor ou faire passer un trajet |
| `python tools/histoires/infiltration.py <id> <étape>` | étape « infiltrer » : rejoue les rondes hors d'Unreal et dit quand partir sans être vu (valeur d'« attendre » du premier point d'`essai`) |
| `tools/histoires/ecriture.py` | aides Python pour écrire `histoire.json` (`Histoire`, `L`, `N`, `Dit`, `A`, `personne`) |
| `python tools/histoires/verif_royal.py [dossier]` | sans Unreal : contrôle les contenus de « Long Live Royal » (`docs/royal`) : champs et rubriques de chaque lettre, rumeur, rencontre et casse, les quarante casses (ordre, présences, nombre de banques), les croisées de `DILEMMES.md` (situation, ce qui s'oppose, au moins deux options), les renvois entre fichiers, les langues (anglais devant chaque phrase citée et chaque couplet des fiches, lettres, rumeurs, rencontres et derniers coups ; répliques numérotées et longueur des sous-titres dans `scenes/`) ; code 1 s'il reste un défaut. Formats en tête du script (`FORMATS`) |

## Ce qui manque

- La **bibliothèque de scènes** (dîner, filature, infiltration, mort), réglable par ses données : la commencer avec la prochaine histoire, à partir d'une scène réussie en jeu.
- Le tri ne sait pas dire qu'un **objet manque** à l'image ni qu'un mur cache un visage : regarder les planches.
- La fabrique ne sait pas laisser expirer une étape à temps ni abîmer une voiture : elle signale ces fins « pas jouables par l'essai ».

La durée estimée est calée sur le déroulé des bêtes d'Arceneaux (19 min calculées, 18 mesurées en `--essai`) ; pour un joueur, elle suppose une première partie sans échec (25 min pour la même histoire). Les vitesses sont en tête de `duree.py`.

`chemins.py` reproduit les règles du moteur (conditions, choix offerts, issues, essai scripté) : tout changement de ces règles en C++ s'y reporte.

## Verrous

Une seule session Unreal (`verrou_ue`) et une seule tâche sur la carte graphique (`verrou`) à la fois. Rendre ceux qu'on a pris, jamais ceux des autres.
Les scripts de `tools/histoires/` les créent dans `out/verrous/` (ou `VC_VERROUS`) : toutes les sessions qui travaillent en même temps doivent utiliser le même dossier.
Un nouveau script à verrou passe par `prendre` / `rendre` de `commun.sh` : ils notent le verrou tenu (`VC_MARQUE`) pour que la fabrique le rende si elle doit l'arrêter.

## Essayer sans gaspiller

- `verif_histoires.py` avant tout essai : un essai dans Unreal dure des minutes.
- `-VCHistoireEtape=<étape>` pour rejouer seulement la partie corrigée (la fabrique le choisit seule).
- Dans le journal d'essai, « BARQUE REPOSÉE » : le déroulé n'a pas su suivre le trajet et a été replacé ; revoir le `chemin`.
- Sauter (`-VCHistoireEtape`) sur une étape en barque : depuis le 25/12 l'essai embarque le personnage (avant, il restait à pied et le déroulé tournait à vide jusqu'au délai, 1 h ; `VC_DELAI` pour le raccourcir). Une étape qui commence un acte doit porter son `moment` (sinon la reprise se joue à l'heure courante ; le contrôle le signale).
- Un essai court s'arrête tout seul avec `VC_DELAI=400 bash tools/histoires/essai.sh …` (secondes) : pas de `journal.txt` dans ce cas, lire `out/essais/<nom>.log`.
- Le déroulé lance le jeu sans menu : « retour au menu » n'est alors qu'écrit au journal. Pour le voir, `VC_MENU=1`, au bayou seulement (ailleurs le menu s'ouvre au lancement).
- Infiltration qui échoue en boucle : la ligne « repéré par » de `out/essais/<nom>.log` donne les positions ; puis `infiltration.py`.
