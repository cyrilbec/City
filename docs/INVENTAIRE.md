# Inventaire des assets et des scripts

Fait le 27/12/2026, avant la remise à plat (catalogue unique, une fiche par zone, un importeur commun). Rien n'a été déplacé ni supprimé.
Tableaux complets dans `docs/inventaire/`, refaits par `python tools/inventaire.py` (lecture seule, environ 35 s).

**Limite :** un « usage » est une citation du nom dans le code. Un nom composé à l'exécution échappe à la recherche : « non cité » veut dire « à vérifier »,
jamais « à supprimer ».

## En bref

1. **Il n'y a pas un catalogue mais au moins sept**, qui ne se parlent presque pas. Le catalogue de la carte a 240 entrées dont 239 provisoires, alors que 85 modèles
   sont déjà fabriqués dans `out/modeles/` : une seule entrée en profite.
2. **Garden District, route du fleuve et montagne ont déjà presque le même format de pose** (`copies`, `boites`, `lampes`, `lieux`…), lu par trois greffons
   écrits séparément. C'est le meilleur point de départ du format commun.
3. **429 scripts, 182 000 lignes.** 71 sont des essais ou des captures, dont 34 qu'aucun autre code ne cite. La recopie mot pour mot est faible ; la vraie
   répétition est dans les rôles : 16 scripts contiennent leur propre import de FBX, 34 fabriquent des matériaux, 100 définissent leur propre `log`.
4. **Les doublons pèsent peu** : 97 Mo dans `assets/`, 84 Mo dans Unreal, plus environ 500 Mo de fichiers communs MetaHuman présents trois fois.
5. **Les vrais risques sont ailleurs** : `assets/` et `Content/` n'existent que sur le disque E:.

## Scripts (`scripts.csv`)

| Zone ou domaine | Scripts | Lignes |
|---|---|---|
| Commun (Unreal, sons, commerces, outils) | 137 | 46 900 |
| Vieux Carré (`blender/`, `cityforge/`, `generate.py`) | 55 | 23 700 |
| Histoires (en sommeil) | 42 | 13 100 |
| Personnages | 33 | 11 300 |
| Faune | 32 | 14 800 |
| Modèles et monuments de référence | 29 | 19 700 |
| Grande carte | 25 | 14 200 |
| Bayou | 23 | 11 600 |
| Armes | 23 | 9 300 |
| Garden District | 17 | 7 200 |
| Montagne | 8 | 5 300 |
| Route du fleuve | 5 | 4 700 |

Le classement par zone et par genre vient du nom et des imports : quelques fichiers sont discutables.

**À ranger**
- 71 essais ou captures (`jeu_*`, `planche_*`, `*_essai`), 17 800 lignes, mêlés aux scripts de production. Certains servent de base à d'autres
  (`jeu_v3b.py` est lancé par deux autres) : les déplacer avec leurs appelants.
- Cinq scripts que rien ne cite, ni code ni documentation : `rendu_verif.py` (cathédrale), `emplacements_morts.py` (passe unique du 22/12),
  `jeu_graphisme.py`, `sonde_acteurs.py`, `verifie_materiaux.py`.
- Trois assemblages fragiles : `bayou_export.py`, `gd_lieux_base.py` et `commerces_blender.py` exécutent le texte d'un autre script coupé à un endroit
  précis. Une simple réécriture du script source peut les casser. Leurs parties partagées sont à mettre dans de vrais modules.

**À partager** (`fonctions_copiees.csv` ne montre que les copies exactes, 38)
- import FBX, réglages de matériaux, pose d'instances, journal et état incrémental côté Unreal ;
- `troue`, `feuillage`, `monde` entre `fleuve_export.py` et `gd_export.py` ;
- le chemin de Blender, écrit en dur dans 13 scripts, et celui d'Unreal dans 4.

**À corriger**
- `unreal/scripts/perf.py` prend par défaut ses verrous dans le dossier temporaire d'une ancienne session, et non dans `out/verrous` : sans `VC_VERROUS`, il ne voit
  pas les verrous des autres outils et peut démarrer pendant une session Unreal.
- `zones.json` donne au bayou le numéro 12 au lieu de 10.

## Les catalogues existants

| Fichier | Contenu | Clé |
|---|---|---|
| `data/carte/catalogue_modeles.json` | 240 modèles de la grande carte, 239 provisoires | nom logique |
| `data/modeles/fiches/` | 72 fiches de fabrication, dont 6 reliées au catalogue de la carte (les jouets) | identifiant de fiche |
| `data/modeles/hors_catalogue.json` | 45 objets de 1920 absents du catalogue | `hc_…` |
| `data/modeles/secteur_bayou.json`, `interactions.json`, `sons_objets.json` | 11 objets jouables ; gestes de 69 objets ; 39 sons | identifiant d'objet |
| `data/armes/referentiel.json` | 83 armes, 949 sons dans `sons.json` | identifiant d'arme |
| `data/faune/referentiel.json` | 4 bêtes en jeu ; 144 autres demandées dans `data/carte/modeles_manquants.json` | nom de bête |
| `assets/CREDITS.md` | sources et licences, en texte libre | aucune |

S'y ajoutent les tables écrites dans le code (`MODELS` de `photo.py`, voitures d'`autos.py`, passants de `people.py`) et les modules calculés de la ville
(`/Game/Ville/Modules`, 1 268 assets), qui ne figurent dans aucun catalogue.

## Formats de pose

| Zone | Fichier | Forme |
|---|---|---|
| Garden District, fleuve, montagne | `Data/<zone>/<zone>.json` | `copies` : nom, puis `[x, y, z, angle, échelle]` ; `boites`, `lampes`, `lieux`… |
| Bayou | `plan.json`, `semis/*.bin`, `grille.bin`, `objets.json`, `rituel.json`… | propre au bayou |
| Grande carte | `blocs/<ID>/poses.json` | nom, puis `[x, y, z, angle, ex, ey, ez]` et identifiants stables |
| Vieux Carré | `instances.bin`, `manifest.json`, `vie.json` | propre à la ville |

Le format de la grande carte contient celui des trois zones, avec en plus une échelle par axe et des identifiants stables : c'est le candidat naturel.
Côté greffons, 11 sur 19 manipulent eux-mêmes des instances.

## Assets sources (`assets/`, hors dépôt ; `ressources.csv`)

| Famille | Taille | Source | Se retélécharge |
|---|---|---|---|
| `generateur_sons`, `generateur_voix` | 25 Go | MOSS, Qwen (outils, hors du jeu) | à la main |
| `people` | 3,8 Go | Microsoft Rocketbox, MIT | `tools/assets.py` |
| `montagne`, `bayou`, `interieurs`, `models`, `textures`, `skies` | 3,0 Go | Poly Haven, CC0, sauf marbres Megascans, plumes, cheval et bêtes | scripts, sauf ces exceptions |
| `sons`, `voix` | 850 Mo | synthèse et IA locales, pas TinyWorlds | refaits par scripts, résultat non garanti identique |
| `voitures`, `animaux`, `dress` | 230 Mo | Sketchfab, CC BY 4.0 | **à la main, avec un compte** |
| `statue` | 9 Mo | Smithsonian, CC0 | `tools/assets.py` |

- **38 ressources sur 316 (520 Mo) ne sont citées par aucun code.** Les plus grosses : `island_tree_01`, `_02` et `_03` (223 Mo), `poule_ga` (60 Mo).
  Les quatre véhicules de 1920 en font partie : ils attendent la conversion d'époque (`docs/EPOQUE_1920.md`), à garder.
- `sons/armes/` n'est pas nommé dans `CREDITS.md`.
- 36 fichiers en double, surtout d'anciennes versions de sons gardées exprès (`sons/bayou/avant/`, `synthese_douce/`) et des textures livrées deux fois par Poly Haven.
- Les voitures modernes portent des marques réelles : déjà signalées « à revoir avant toute diffusion ».

## Contenu Unreal (`Content/`, hors dépôt ; `unreal_dossiers.csv`)

| Dossier | Taille | Remarque |
|---|---|---|
| `Passants` | 7,8 Go | dont `MH` 6,2 Go : textures sources reçues d'Epic, lues par la fabrication des têtes ; aucun greffon ne les cite |
| `Monde` | 2,6 Go | grande carte |
| `Ville` | 2,1 Go | dont commerces 750 Mo |
| `Bayou`, `Montagne`, `Fleuve` | 1,6 Go, 700 Mo, 260 Mo | les maillages et textures du Garden District sont rangés dans `Bayou` |
| `Remy`, `Leontine`, `MetaHumans`, `Camille` | 2,2 Go | dossier `Common` MetaHuman présent trois fois (environ 250 Mo chacun) |
| `Histoires` | 520 Mo | en sommeil, gardé (décision du 26/12) |
| `Tmp` | 27 Mo | essais de poses |

47 textures de même origine sont importées dans plusieurs zones (`Ville`, `Bayou`, `Montagne`) : 51 Mo seulement, mais autant de matériaux à régler séparément.

## Ce que cela change pour la remise à plat

1. **Catalogue :** partir de `catalogue_modeles.json`, y relier les 85 modèles déjà faits, puis y ajouter source et licence pour engendrer `CREDITS.md`.
2. **Format commun :** celui de la grande carte ; convertir d'abord Garden District, fleuve et montagne, déjà proches. Le bayou et la ville ensuite.
3. **Scripts :** sortir un module commun d'import Unreal avant de toucher aux zones ; ranger les essais à part.
4. **Sauvegarde :** copier hors de E: au moins `voitures`, `animaux`, `dress`, les marbres, les bêtes et `Passants/MH`, longs ou impossibles à retrouver à l'identique.

## Non vérifié

- Les liens entre assets à l'intérieur d'Unreal : l'éditeur n'a pas été lancé, un asset sans usage n'y est donc pas repérable ici.
- Les fichiers de `out/` lus sans qu'un script les écrive : une recherche sur les noms n'a rien trouvé d'autre que le relief du bayou, corrigé depuis ; seule une
  reconstruction dans un projet vide le prouverait.
