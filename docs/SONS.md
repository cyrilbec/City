# Sons d'ambiance : inventaire et sources candidates

État au 22/12/2026 : les sons sont **fabriqués par synthèse** (aucun téléchargement) et joués par le greffon `VCSons` ; l'import dans Unreal et l'écoute en jeu restent à faire. La liste des sources candidates plus bas reste valable si l'on veut un jour remplacer un son par un enregistrement (avec accord).

## En place (synthèse)

### Chaîne

1. `python tools/synthese_sons.py` : 158 WAV (48 kHz 16 bits, environ 230 Mo, 4 min) dans `assets/sons/synthese/` et `index.json`. Graine fixe. Un mot en argument ne refait que les sons dont le nom le contient. Ne pas interrompre : un fichier à moitié écrit est signalé par le contrôle.
2. `python generate.py presets/vieux_carre.json --sons` (ou `python tools/sons.py out/vieux_carre`) : `sons.json`. Sans Blender, les points tirés de la scène (climatiseurs, pigeons, mules...) du `sons.json` précédent sont gardés.
3. `unreal/scripts/sons.py` : WAV en `/Game/Sons` (seuls les fichiers changés), copie de `sons.json` en `Data/`. Ne touche pas au niveau.
4. Greffon `VCSons` : tout naît au lancement du jeu.

Contrôle sans oreille : `python tools/synthese_sons.py --controle <dossier> --demo` (niveaux, crêtes, raccords des boucles, spectrogrammes PNG, mélange de 40 s). **L'écoute reste à faire.**

### Ce que joue `VCSons`

- Fonds en fondu selon le lieu et l'heure : place Jackson (jour, nuit), feuillage, cigales, grillons, rues, rue Bourbon le soir, berge, nef (le dehors y est filtré à 700 Hz).
- Sources de `sons.json`, les plus proches seulement : cloches (carillon aux quarts, coups d'heure, angélus), fontaine, climatiseurs et gouttes, néons, drapeaux, pigeons (envol quand Camille passe), mules, mouettes, cornes, *Natchez*, circulation, ventilateur du Napoléon.
- Sur les acteurs de la foule : sabots et roues des calèches, moteur et roulement des voitures, terrasses (verres et voix), groupes qui causent, musiciens (une piste par instrument, 123,4 à la noire comme leurs clips ; l'animation est recalée sur la musique), applaudissements.
- Pas de Camille d'après le matériau sous ses pieds ; réverbération de la nef, des rues étroites, de la place.

Atténuations : créées par le greffon d'après la `portee` de `sons.json` (aucun asset à régler). Volumes : `VOLUMES` de `tools/sons.py`.

Console : `vc.sons 0` (coupe tout), `vc.sons.volume` (0,8), `vc.sons.heure` (-1 : horloge propre, 11 h 58 le jour, 20 h 59 la nuit), `vc.sons.horloge` (60 : une heure par minute), `vc.sons.cloches`, `vc.sons.voix` (36), `vc.sons.pluie` (0 à 1), `vc.sons.pas`, `vc.sons.synchro`, `vc.sons.journal`, `vc.sons.bilan`.

### Laissés absents (aucun son plutôt qu'un son laid)

Chanteurs, voix ponctuelles (rires, appels), braiement, chien, porte en bois, grincements de l'échafaudage, orgue de la cathédrale, pluie sur galerie.

## Principe

- **Fonds sonores** : une boucle longue (2 à 4 min, stéréo) par zone, qui se fondent quand on marche ; jour et nuit séparés quand ils diffèrent vraiment.
- **Sources placées** : des sons courts, à leur place réelle (fontaine, climatiseurs, calèche, cloches), avec plusieurs variantes tirées au hasard pour ne pas entendre la même chose deux fois.
- **Le temps** : l'horloge du prototype et `--meteo` montent ou baissent des groupes de sons ; pas de son nouveau pour ça.
- **L'acoustique** : réverbération et étouffement réglés dans Unreal (volumes audio), sans fichier ; une réponse impulsionnelle de cathédrale pourra s'ajouter plus tard.
- Les emplacements viennent de la ville (`city.json`, `vie.json`) : un futur `sons.json`, placé par une étape `sons` de l'import incrémental.

## `sons.json`

`python generate.py presets/vieux_carre.json --sons` (ou `python tools/sons.py out/vieux_carre`, puis la même chose dans Blender pour les points de la scène) écrit `out/<ville>/sons.json`, sans rien changer à `vie.json`, à `ville.blend` ni à Unreal :
- `catalogue` : chaque son de ce document (genre, priorité, variantes voulues, boucle), avec les fichiers déjà présents dans `assets/sons/` et son état (`absent`, `partiel (3/8)`, `complet`) ;
- `fonds` : zones (cercle de la place, bandes des rues étroites, rectangle de la berge, polygone de la nef, `partout` pour les insectes des villes créoles), heures, fondu, profil horaire de `vie.json` ;
- `sources` : cloches (au clocher, programme des quarts, heures et angélus), fontaine (même centre que `fontaine.py`), fanfare de Wendell (devant la grille côté cathédrale, 20 h 45 – 23 h), musiciens de `vie.json`, *Natchez* et cornes sur le fleuve, circulation lointaine le long des grands axes, mules garées, pigeons regroupés par mailles de 20 m ;
- `groupes` : sources nombreuses jouées seulement près de Camille (`voix_max`) : climatiseurs (1 900 points), néons, drapeaux ;
- `attaches` : sons portés par un acteur (calèches en marche, passants, Hippolyte, carnet, portail, orgue) ;
- `sols` : matériau sous les pieds -> jeu de pas ; `acoustique` : réverbération de la nef, des rues étroites, de la place et de la berge.

Pas encore connus : les fontaines des cours (`blender/cours.py` ne garde pas leurs positions), l'échafaudage et la tribune de l'orgue (à placer d'après l'intérieur).

Priorité : **P1** = prototype du lundi (place, nef, nuit) ; **P2** = reste de la semaine ou finesse ; **P3** = plus tard.

## Inventaire

### Fonds sonores (boucles)

| Son | Où, quand | Prio | Contenu attendu |
|---|---|---|---|
| Place Jackson, jour | jardin et parvis, 9 h – 19 h | P1 | foule clairsemée, conversations, pigeons, musique lointaine, sabots par moments |
| Place Jackson, nuit | 20 h – 1 h | P1 | foule plus dense devant la grille, rires, insectes ; la fanfare est une source à part |
| Insectes de fin août | partout dehors, par-dessus les autres fonds | P1 | cigales l'après-midi (forte chaleur), criquets et sauterelles la nuit |
| Nef vide | intérieur de la cathédrale | P1 | silence habité : murmure lointain, pas résonnants, porte au loin |
| Ville étouffée | dans la nef, mêlée au fond précédent | P1 | le fond de la place, filtré (peut être tiré du fond de la place par Unreal, sans fichier) |
| Rues étroites | rues de Chartres, Royale, Saint-Pierre… | P2 | climatiseurs, voix aux balcons, voiture lointaine, vaisselle d'une cuisine |
| Berge du Mississippi | promenade du fleuve | P2 | eau, vent, cornes de bateaux, orgue à vapeur du *Natchez* |
| Cours intérieures | jeudi | P3 | fontaine, feuilles de bananiers, insectes, ville très lointaine |
| Rue Bourbon, nuit de fête | vendredi | P3 | foule dense, musiques de bars mêlées, cris |
| Tempête | samedi | P3 | vent fort, rafales, volets, pluie battante |

### Sources placées

| Son | Où, quand | Prio | Variantes |
|---|---|---|---|
| Cloches de la cathédrale | clocher ; quarts d'heure, heures, angélus 6 h, 12 h, 18 h | P1 | carillon fin (« thin peal » à chaque quart d'heure d'après les descriptions), coups d'heure |
| Fontaine de la place | fontaine du square (`fontaine.py`) | P1 | une boucle |
| Pigeons | sol de la place, toits (`oiseaux.py`) | P1 | roucoulements (5), envols (4) |
| Calèche et mule de Lucien | rue de Chartres, trajets | P1 | sabots sur bitume au pas (boucle), roues et harnais, ébrouement (3), braiement (2) |
| Fanfare de Wendell | devant la grille, 21 h | P1 | 2 ou 3 morceaux de cuivres ; **droits à part**, voir plus bas |
| Musiciens de jour | place, 11 h – 15 h | P2 | saxophone ou trompette seule, fanfare qui répète |
| Climatiseurs | façades (`quotidien.py`) | P2 | bourdonnement (3 timbres), goutte d'eau |
| Orgue à vapeur du *Natchez* | depuis le fleuve, vers 11 h et l'après-midi | P2 | un passage, entendu de loin |
| Cornes de bateau, remorqueur | fleuve | P2 | 3 |
| Circulation lointaine | bords du quartier | P2 | voitures, sirène lointaine (2), cloche du tramway de la berge |
| Voix ponctuelles | près des passants | P2 | rires, appels, enfants (10 en tout, sans paroles nettes) |
| Échafaudage | nef, bas-côté ouest | P2 | planches, montée d'échelle, outils posés |
| Trousseau d'Hippolyte, portes | portail, sacristie | P2 | clés (3), serrure, grande porte en bois, grincement |
| Chien lointain | cours | P3 | 3 |
| Orgue de la cathédrale | messe du dimanche | P3 | **droits à part** (musique jouée) |

### Camille

| Son | Prio | Variantes |
|---|---|---|
| Pas sur brique et pavés (trottoirs, place) | P1 | 8 à 10 par sol |
| Pas sur dalles de pierre (parvis) | P1 | 8 |
| Pas sur marbre ou carrelage (nef) | P1 | 8 |
| Pas sur gravillon (allées du jardin) | P1 | 8 |
| Pas sur bois (galeries, escaliers, échafaudage) | P1 | 8 |
| Pas mouillés, flaques | P2 | 8 |
| Carnet (page tournée, crayon) | P2 | 4 |

### Météo (`--meteo`, orage du jeudi)

| Son | Prio | Variantes |
|---|---|---|
| Pluie légère et forte (boucles) | P2 | 2 |
| Pluie sur galerie en bois, sur tôle, gouttières | P2 | 3 boucles placées |
| Tonnerre proche et lointain | P2 | 6 |
| Vent, rafales | P3 | 2 boucles, 4 rafales |

## Sources candidates

### Vérifiées (licence lue sur la page le 19/12/2026)

Freesound demande un compte pour télécharger : l'utilisateur les télécharge lui-même d'après cette liste, ou crée une clé d'accès.

| Fichier | Pour | Licence | Format, taille | Remarque |
|---|---|---|---|---|
| [Steamboat Natchez](https://freesound.org/people/betchkal/sounds/258322/) (betchkal) | berge, orgue à vapeur | CC BY 4.0 | 1 min, WAV 96 kHz stéréo, 22 Mo | **enregistré dans le Vieux Carré** (mars 2011), au bord du fleuve |
| [Canal Street](https://freesound.org/people/betchkal/sounds/258323/) (betchkal) | circulation lointaine, cloche du tramway | CC BY 4.0 | 2 min 04, WAV 96 kHz, 45 Mo | La Nouvelle-Orléans, à filtrer (trop près pour le quartier) |
| [Horse cart](https://freesound.org/s/71335/) (dobroide) | calèche qui passe | CC BY 4.0 | 20 s, WAV 44,1 kHz, 3,4 Mo | lieu inconnu, voix au fond |
| [Horse drawn carriage](https://freesound.org/people/kevp888/sounds/530735/) (kevp888) | calèche | CC BY 4.0 | 32 s, WAV 44,1 kHz, 5,5 Mo | grelots (Megève) : à enlever ou à éviter pour la mule |
| [Cathedral interior people](https://freesound.org/people/klankbeeld/sounds/827316/) (klankbeeld) | nef vide | CC BY 4.0 | 1 min, WAV 48 kHz, 22 Mo | conditions ajoutées par l'auteur (pas de banque de sons, pas de redistribution des fichiers bruts) : sans effet dans un jeu, mais à garder en tête |
| [Jazz trio in public garden](https://freesound.org/people/kevp888/sounds/712632/) (kevp888) | musique de jour, lointaine | CC BY 4.0 | 3 min 30, WAV 48 kHz, 58 Mo | tuba et clarinette à Nanterre : esprit proche, pas une fanfare de La Nouvelle-Orléans |
| [Different steps on wood, stone, leaves, gravel and mud](https://opengameart.org/content/different-steps-on-wood-stone-leaves-gravel-and-mud) (TinyWorlds) | pas de Camille | CC0 | taille à lire sur la page | **téléchargé** (77,7 Ko) : 8 sons seulement (bois 3, pierre 1, gravier 1, feuilles 2, boue 1), 0,24 à 0,70 s ; pas de marbre ; trop peu de variantes pour la marche, à compléter |
| [Lot Sonniss GDC 2026](https://bedroomproducersblog.com/2026/03/16/sonniss-gdc-2026-bundle/) | réserve générale | [licence Sonniss](https://sonniss.com/gdc-bundle-license/) : usage commercial sans mention d'auteur | 347 fichiers, 7,47 Go | contenu par catégorie inconnu ; interdit de redistribuer les sons seuls ou de s'en servir pour entraîner une IA |

Total si tout est pris : environ 180 Mo de Freesound et OpenGameArt, plus 7,5 Go pour Sonniss.

### Pistes à vérifier avant de proposer

- **Cigales** : enregistrements du Sud des États-Unis en été (route de marais, Caroline du Sud en août, soirée près d'Atlanta) : [163688](https://freesound.org/s/163688), [198237](https://freesound.org/s/198237), [268960](https://freesound.org/s/268960) ; aucun n'est situé en Louisiane, licence non lue.
- **Cloches** : aucun enregistrement de la cathédrale Saint-Louis trouvé ; cloches d'autres églises sur Freesound ([263807](https://freesound.org/s/263807), [321208](https://freesound.org/s/321208), [139103](https://freesound.org/people/Mxsmanic/sounds/139103)), licence non lue. Le timbre « mince » de Saint-Louis compte plus que le lieu.
- **Pas sur marbre** : rien en CC0 ; à chercher sur Freesound ou dans le lot Sonniss.
- **Pas en CC0 sur pierre, herbe et sable** : [Fantozzi's Footsteps](https://opengameart.org/content/fantozzis-footsteps-grasssand-stone) (CC0) ; [footsteps on different surfaces](https://opengameart.org/content/footsteps-on-different-surfaces) (CC BY 3.0).
- **Fonds de la place, des rues, de la nuit, pluie, tonnerre, pigeons, fontaine, climatiseurs** : nombreux sur Freesound, à choisir par écoute ; peut-être dans le lot Sonniss.

### Points délicats

- **La fanfare** : un enregistrement de musiciens réels a ses droits (morceau et interprétation). Il faut un enregistrement CC0 ou CC BY dont l'auteur est aussi l'interprète, ou de la musique écrite et jouée pour le jeu. Rien de satisfaisant trouvé pour l'instant : aucune fanfare de La Nouvelle-Orléans sous licence libre.
- **À écarter** : la sonothèque de la BBC (usage non commercial) ; les mélanges d'Ambient Mixer (ce sont des assemblages d'autres sons, licences à remonter une par une).
- **Mentions d'auteur** : tout fichier CC BY sera cité dans `assets/CREDITS.md` et dans les crédits du jeu.
