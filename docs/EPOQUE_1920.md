# Passer aux années 1920 : inventaire et plan

Rien n'est encore changé dans le jeu. Fait le 26/12 en lisant le code, sans lancer Unreal ni Blender.

## En bref

- Année proposée : **1926** (à confirmer). Le tramway de Royal et Bourbon roule, la Ford T est partout, pas de pont sur le Mississippi avant 1935.
- **Tranché** : la ville est montrée **mélangée**, sans affiches ni règles de ségrégation.
- **Tranché** : la **réalité économique** des Noirs reste vraie (métiers, habits, logements, moyens), sans la ségrégation ; voir « Époque » dans `docs/CARTE.md`. À appliquer aux habits, aux rôles des passants, au bâti et aux dialogues.
- Histoire du jeu : « Les Dernières Peaux » (`monde/histoire/`). Armes et chasse : demandées le 26/12, voir « 3 ter » de `docs/TODO.md`.
- Anachronisme dans le bayou construit : le **ragondin** n'arrive en Louisiane que vers 1938. Le remplacer par le rat musqué.
- Aucun point ne demande un réimport complet des maillages (55 min).
- Les plus gros postes : habits, véhicules, berge et horizon, dialogues.
- Premier lot conseillé : **la rue de 1926** (véhicules et ménage du mobilier moderne).

## Comment lire

Effort : **petit**, **moyen**, **gros**.

Coût côté Unreal (commande unique incrémentale de `docs/UNREAL.md`) :

- **ville** : `ville.blend` reconstruite (environ 10 min), puis seuls les maillages et cellules touchés ; HLOD ensuite (4 à 6 min).
- **foule** : étape `foule`.
- **sons** : seuls les WAV changés.
- **zone** : export et script de la zone seulement.
- **commerces** : seuls les maillages de commerces changés.
- **C++** : compilation, éditeur fermé, sans réimport.
- **Rust** : `cargo build`, rien à importer.

## Avant tout : une clé `epoque` dans la fiche

- Ajouter `"epoque": 1926` à `presets/vieux_carre.json`, la recopier dans `city.json`.
- Les fichiers de `blender/` choisissent d'après elle. Les trois autres préréglages restent modernes.
- Tout véhicule nouveau a aussi sa version calculée dans `vehicles.py` (ville sans `assets/`).
- *petit · ville*

## 1. Ce qui est anachronique

### Vieux Carré : véhicules

- **Berlines, SUV, pick-up, Tesla, taxi jaune, Mustang 1965** : `blender/autos.py` (`MODELES`, `VARIANTES`), placées par `street.py` (`Life.street`).
  Remplacer par Ford T et camions, **sous les mêmes noms `car_*`** : stationnement, circulation, épicerie du fleuve et camionnettes de départ devraient suivre sans autre changement (à contrôler, les tailles changent). *gros · ville + foule*
- **Piège** : `SM_car_pickup` est chargée en dur par `VCFleuveDepart.cpp` et `VCMontagneDepart.cpp`. Ne pas retirer ce maillage sans le remplacer.
- **Fourgon calculé** (`car_van`) : `vehicles.py`, `car()`. Refaire en camion de livraison. *moyen · ville*
- **Voiture bâchée** (`car`, Poly Haven) : `photo.py`, `MODELS`. Retirer. *petit · ville*
- **Trafic** : `unreal/scripts/foule.py` (`VOITURES_MODELES`, `CHARGE_VOIE`). Moins d'autos, plus lentes, des attelages en plus. *moyen · foule*
- **Conduite** (vitesse, moteur, klaxon) : `VCCourse/VCVehicule.cpp`, `VCFleuve.cpp`. *moyen · C++ + sons*
- **Voitures des cours (parkings)** : `blender/cours.py`, `plan()`. Remplacer par remises, charrettes, linge, jardins. *moyen · ville*
- **Voitures des faubourgs lointains** : `alentours.py`, `surroundings()`. *petit · ville*

### Vieux Carré : sol et rue

- **Passages piétons zébrés** : `street.py`, `crossings()`. Retirer. *petit · ville*
- **Lignes de parking** : `cours.py`. Partent avec les parkings.
- **Panneaux STOP rouges** (jaunes jusqu'en 1954) : `signs.py`, `stop_sign()`. Retirer ou repeindre en jaune. *petit · ville*
- **« NO PARKING, TOW AWAY ZONE »** : `signs.py`, `parking_sign()` ; posé par `street.py`, `corner()`. Retirer. *petit · ville*
- **Station de vélos en libre-service** : `street.py`, `run()` ; `vehicles.py`, `bike_rack()`. Retirer. *petit · ville*
- **Vélos modernes** : `vehicles.py`, `bicycle()` ; `objets_vie.py`, `velo()`. Vélos noirs à une vitesse. *moyen · ville*
- **Sacs poubelle, bacs roulants** : `street.py`, `street()` ; `objets_vie.py`, `poubelle_roulante()`. Retirer, ou poubelles de tôle. *petit · ville*
- **Armoire électrique** (`utility_box`) : `street.py`, `street()`. Retirer. *petit · ville*
- **Déchets en plastique** (gobelets à paille, canettes, barquettes, carton à pizza) : `nature.py` (`cup`, `can`, `overflow`, `LITTER`). Garder papiers, journaux, mégots, bouteilles de verre. *petit · ville*
- **Parcmètres et boîtes aux lettres** : `nature.py`, `meter()`, `mailbox()`. Retirer le parcmètre, revoir la boîte. *petit · ville*
- **Boîtes à journaux à pièces** : `objets_vie.py`, `journaux()`. Étal ou crieur. *petit · ville*
- **Panneau « sol mouillé », marques de chantier à la bombe** : `habiter.py`, `rue()` ; `objets_vie.py`, `marque_sol()`. Retirer. *petit · ville*
- **Diable, caisses en plastique** : `street.py`, `storefronts()`. Caisses de bois, tonneaux, sacs. *petit · ville*
- **Colliers de carnaval** (`perles`, `colliers_rail`) : n'en garder que très peu, en verre. *petit · ville*

### Vieux Carré : façades

- **Climatiseurs** (fenêtres, toits, mur) : `quotidien.py` (`AC_SPECS`, `ac_unit`), `toits.py` (`ac`), `buildings.py` (`_clim`). Retirer ; volets, stores de toile. *petit · ville*
- **Paraboles** : `quotidien.py`, `dish()` ; `toits.py`, `dish()`. Retirer. *petit · ville*
- **Câbles télé et fibre** : `street.py`, `wires()` et `service()`. Garder les poteaux de bois et des fils nus sur isolateurs. *petit · ville*
- **Caméras, interphones, autocollants** : `habiter.py`, `facade()` ; `objets_vie.py`. Retirer, sonnette à tirette. *petit · ville*
- **Affiches modernes** (airboats, open mic…) : `objets_vie.py`, `AFFICHES`. Réécrire avec des noms inventés. *moyen · ville*
- **Plaques** (« restored 1974 ») : `objets_vie.py`, `PLAQUES`, `PLAQUETTES`. Réécrire. *petit · ville*
- **Vitrines lettrées** (« since 1938 », « vinyl », néon OPEN, cartes bancaires) : `ouvertures.py`, `LETTRES`, `vitre_lettree()`. *petit · ville*
- **Enseignes** (« Records VINYL », « SPIRITS ») : `signs.py`, `SHOPS`. *moyen · ville*
- **Drapeaux** : `modules.py`, `FLAGS` ; `buildings.py`. Retirer arc-en-ciel, Saints, Vatican (1929) ; drapeau américain à 48 étoiles. *petit · ville*
- **Vitrines de disques et guitares modernes** : `commerce.py`, `window_display`, `book_cart`. Phonographes et 78 tours. *moyen · ville*

### Vieux Carré : nuit, horizon, berge

- **Néons** (« DAIQUIRIS TO GO », « BAR 24 HOURS »…) : `night.py`, `NEONS`, `neon()` ; `buildings.py`. Retirer ; enseignes peintes et à ampoules. *moyen · ville*
- **Guirlandes façon LED** : `night.py`, `fairy()`. Ampoules rondes, plus rares. *petit · ville*
- **Projecteurs sur les monuments** : `night.py`, `floodlights()`. Retirer ou réduire fortement. *petit · ville + lampes*
- **Gratte-ciel modernes** : `night.py`, `skyline()` (clé `skyline` de la fiche). Ville basse et une seule tour (Hibernia, 1921, environ 108 m). *moyen · ville*
- **Berge actuelle** (promenade Moonwalk et gradins des années 1970, parc, palmiers) : `alentours.py`, `riverfront()`, `berge_life()`. Quais de bois, hangars, plusieurs voies, balles de coton, bateaux. *gros · ville*

### La Prohibition (1920-1933)

- L'alcool est interdit. Les saloons deviennent des débits de « soft drinks » ou des bars clandestins.
- À retirer des rues : toute publicité d'alcool.
- Proposition : sodas, limonade, café ; un ou deux bars clandestins discrets derrière une porte.

### Intérieurs et commerces

- **Néons jazz et vinyle, 33 tours** : `tools/commerces_blender.py`, `commerces_atlas.py`. Enseigne peinte, 78 tours. *moyen · commerces*
- **Caisse moderne** : remplacer `com_caisse` par `com_caisse_ancienne`, qui existe. *petit · commerces*
- **Frigos, vitrine réfrigérée** : `commerces_blender.py`. Glacières en bois à pain de glace. *moyen · commerces*
- **Bouteilles d'alcool d'arrière-bar** : sodas et sirops. *petit · commerces*
- **Meubles Poly Haven** (radiocassette, cuisinière électrique, fauteuil années 1950, lampe d'architecte) : `tools/commerces_meubles.py`. Phonographe, poêle à bois ou à gaz, fauteuil ancien, lampe à abat-jour. *moyen · commerces*
- Le ventilateur de plafond peut rester.

### Garden District

- **Tramway** : `tools/gd_tram.py`, `gd_export.py`. Déjà en bois. Le repeindre en vert olive foncé. *petit · zone*
- **Piscine de l'hôtel** : `tools/gd_lieux_hotel.py`, `piscine()`. Bassin de jardin ou fontaine (ou la garder, à décider). *moyen · zone*
- **Mobilier des intérieurs** : `gd_interieur.py`, `gd_salons.py`, à relire pièce par pièce. *moyen · zone*
- **Poteaux, réverbères, arrêts** : `gd_abords.py`. À revoir, probablement proches. *petit · zone*
- **Passants** : comme dans la ville.
- Aucune auto trouvée. Calèche, vélo, fanfare et bal conviennent.

### Route du fleuve

- **Tesla à l'épicerie et pick-up** : `tools/fleuve_plan.py`. Réglés par les mêmes noms `car_*`. *petit · zone*
- **Réclame « BIÈRE FRAÎCHE »** : `tools/fleuve_export.py`. « LIMONADE ». *petit · zone*
- **Pompe à essence rouillée et textes « à sec depuis longtemps », « vieux bitume »** : `fleuve_export.py` (`fv_pompe`), `fleuve_plan.py` (lieux). Pompe à bras en service, chemin de coquilles. *petit · zone*
- **Maison de l'habitation et quartier des cases** : textes toujours justes. En 1926, des métayers pourraient encore y vivre (à décider).
- Poteaux télégraphiques, bateau à aubes, sucrerie en ruine : conviennent.

### Bayou

- **Barque à moteur hors-bord** : `tools/bayou_lieux.py`, `barque()`. Moteur à volant apparent, ou perche et rames. *moyen · zone*
- **Son du moteur** (`bayou_moteur_0`) : un « pot-pot » à un cylindre. *petit · sons*
- **Photos au téléphone** dans les scènes : `VCScenesBayou.cpp`. Retirer l'animation. *petit · C++*
- Maisons, lampes tempête, accordéon, banjo : conviennent.

### Monts de la Brume

- **Camionnette du départ** : `tools/montagne_vie.py`, `VCMontagneDepart.cpp`. Réglée par `car_pickup`. *petit · zone*
- **Passants en tenue de sport** : `montagne_vie.py`. *petit · zone* (après le lot des habits)
- Cabanes, moulin, chapelle, tôle : conviennent.

### Personnages

- **Passants** (Rocketbox, habits actuels : sport, livreur, casque de chantier, tenue de soirée, sécurité) : liste `PEOPLE` de `tools/assets.py`, teintes dans `foule.py` (`couleurs_tenue`). Costumes, bretelles, casquettes ; robes à taille basse, chapeaux cloche. *gros · foule + import des personnages*
- **Lunettes de soleil, sacs à dos, casquettes de sport** : `blender/people.py`, `passants.py`. *petit · foule*
- **Téléphones** (marcheurs, selfies, écran) : `foule.py` (`PART_TEL` à 0), `tools/pose_vie.py`, `tools/objets_tenus.py`, `Data/scenes_vie.json`, `gestes_vie.py`. *moyen · foule*
- **Appareil photo, gobelet** : `objets_tenus.py`. Appareil à soufflet, bouteille de soda. *petit · foule*
- **Camille** : `unreal/scripts/heros.py` (pantalon, chaussures de marche), `blender/robe2_camille.py`, `robe.py` (robe portefeuille). Robe à taille basse, cloche, cheveux courts au choix. *gros · import du personnage*
- **Rémy** : `blender/remy_habits.py`, `unreal/scripts/remy.py`. Déjà proche ; ajouter bretelles et casquette. *petit à moyen · import du personnage*

### Sons

Fabriqués par `tools/synthese_sons.py` et `son_objets.py`, placés par `tools/sons.py` (catalogue, `VOLUMES`, `ACTEURS`).

- **Retirer** : climatiseurs et gouttes, sirène, moto, néon. *petit · sons*
- **Fonds de rue** : ils contiennent des passages de voitures et des climatiseurs (`fond_rues`, `fond_cours`, `fond_place`, `fond_ville`, `circulation`). Sabots, roues ferrées, rares autos anciennes. *moyen · sons*
- **Moteurs, klaxon, camion de livraison** : Ford T et klaxon « a-ou-ga ». *moyen · sons*
- **Musique funk des bars** (`musique_bar_funk`) : retirer ; revoir le blues en plus acoustique. *petit · sons*
- **Gardés** : tramway, cloche, corne de bateau, orgue à vapeur du vapeur, mules, calèches, fanfare.

### Textes : menu, carte, dialogues

- **Menu** : `VCMenu` (`SVCMenu.cpp`, `VCMenuSousSysteme.cpp`). Relire les descriptions, surtout « Rue Bourbon : les enseignes, la foule… ». *petit · C++*
- **Carte** : `tools/carte.py`, `Data/carte/ville.json`. « Bar » devient « Soft drinks », « Disquaire » devient « Phonographes ». *petit · export de la carte*
- **Passants qui parlent** : `dialogue/src/passant.rs` (Katrina, Covid, Saints, climatisation, locations touristiques, avion, téléphone). À réécrire en grande partie. *gros · Rust*
- **Lieux autorisés et consignes du modèle** : `dialogue/src/moteur.rs`. Ajouter « nous sommes en 1926 » et une liste de mots interdits. *moyen · Rust*
- **Fiches des personnages** : `dialogue/personnages/*.json` (nés en 1956, Katrina…). Redater. *moyen · Rust*
- **Répliques de rue écrites** : `tools/ecrit_recit.py`, `Data/recit/chapitre1.json` (prix compris). Une réplique changée demande une nouvelle voix. *moyen*

### Non inspecté en détail

Intérieur de la cathédrale, intérieur de la Napoleon House, pièces une par une. À relire sur rendus.

## À garder : déjà juste

Cathédrale, Pontalba, statue de Jackson, ferronneries et galeries, becs de gaz (`modules.gas_lamp`), poteaux de bois, mules et calèches, pavés et briques, usure, végétation, fanfare.

## 2. Ce qui manque pour sentir les années 1920

**Véhicules**

- Ford T (tourisme, roadster), camion Ford TT.
- Charrettes à mule : glace, lait, charbon, légumes.
- La Model A n'arrive qu'en 1928 : à éviter.

**Tramway dans le Vieux Carré**

- La ligne Desire (1920-1948) : Bourbon à l'aller, Royal au retour.
- Rails, fil aérien, cloche, arrêts. Reprendre `gd_tram` et `VCGarden`. *gros · ville + C++*

**Habits** : voir « Personnages ».

**Métiers de rue**

- Marchand de glace, laitier, charbonnier.
- Vendeuse de pralines, marchand de fruits, rémouleur.
- Crieur de journaux, cireur de chaussures.
- Dockers avec balles de coton, sacs de café, régimes de bananes.

**Musique**

- Jazz joué derrière les portes et dans la rue.
- Phonographes aux fenêtres, piano mécanique.
- Cris des marchands.

**Éclairage**

- Ampoules chaudes, rues plus sombres, halos espacés.
- Lampes à pétrole au bayou et à la montagne.

**Enseignes**

- Réclames peintes sur les murs de brique, marques inventées.
- Panneaux de bois suspendus, enseignes à ampoules pour les théâtres.

**Petite vie**

- Linge aux balcons, baquets, glacières, paniers, enfants qui jouent.

**Zone industrielle (neuve)**

- Quais et hangars, grues, gare de triage, locomotive à vapeur, wagons de bois.
- Entrepôts de brique, raffinerie de sucre, château d'eau, cheminées, chantier naval.

**Faubourgs (neufs)**

- Maisons « shotgun » en bois à vérandas, pacaniers.
- Épicerie de coin, petites églises, école, terrain de jeu, potagers, poulaillers.

Ces deux zones se construisent d'emblée en 1926.

## 3. Ressources, par ordre d'utilité

Seuls les quatre véhicules à moteur sont téléchargés (26/12, avec ton accord) ; le reste attend. Chaque téléchargement attend ton accord, puis va dans `assets/CREDITS.md`.

« Vu » veut dire lu sur la page ou dans la réponse du site. Les tailles Sketchfab sont celles du GLB données par son API. La qualité des modèles n'a pas été regardée.

### 1. Véhicules (Sketchfab)

Compte : gratuit, exigé par l'API de téléchargement (le bouton du site n'est pas vérifié). Licence vue : CC BY, auteur à citer.

- [Ford Model T](https://sketchfab.com/3d-models/8cb1c1243c394144837a15f4722a2867), Libau Media : 30 000 faces, 1,2 Mo.
- [Ford Model T v2](https://sketchfab.com/3d-models/028ff3c03a284216801eb05623c5b2a3), Libau Media : 43 000 faces, 2,6 Mo.
- [Ford Model T roadster](https://sketchfab.com/3d-models/905f055d1d994ad782a607dc39cbf83d), BeArt : 30 000 faces, 1,6 Mo.
- [Old Truck 1917](https://sketchfab.com/3d-models/17dc42689eb541bab425b967208f8514), zhe_kan : 119 000 faces, 18 Mo.

Ces quatre-là sont dans `assets/voitures` (`ford_t_torpedo/`, `ford_t_berline/`, `ford_t_roadster/`, `camion_1917/`), ouverts et regardés (planche `out/_vehicules_1920/planche.png`) : bons tous les quatre. Pas encore branchés dans le jeu. À faire à l'intégration : échelles très différentes d'un fichier à l'autre (à fixer par la longueur), retirer le texte « Ford Model T » et la caméra de la berline, aucune roue animée.
- [Old Dusty Horse Drawn Cart](https://sketchfab.com/3d-models/712bce265ac24c37b64e9fcdc9e4b793), Meemoe_ : 4 000 faces, 18 Mo.

### 2. Habits (MakeHuman)

Licence vue : CC0. Aucun compte mentionné.

- [suits01](https://static.makehumancommunity.org/assets/assetpacks/suits01.html) : 8 costumes, environ 40 Mo (coupe d'époque non vérifiée).
- [dress01](https://static.makehumancommunity.org/assets/assetpacks/dress01.html) : 13 robes dont une robe « flapper », 44 Mo.
- [hats01](https://static.makehumancommunity.org/assets/assetpacks/hats01.html) : chapeau cloche et casquette de vendeur de journaux, 6 Mo.

Limite : ces habits sont taillés pour le corps MakeHuman. Les ajuster aux corps Rocketbox et MetaHuman est le vrai travail.

### 3. Sons (Freesound)

Compte gratuit exigé (vu).

- [Model T qui démarre et part](https://freesound.org/people/craigsmith/sounds/675233/) : CC0, 2,3 Mo.
- [Rue avec trolley et cloche](https://freesound.org/people/craigsmith/sounds/437592/) : CC0, 4,5 Mo.
- [Tramway de Canal Street](https://freesound.org/people/betchkal/sounds/258323/) : CC BY 4.0, 45 Mo (prise actuelle, avec une moto).
- [Lot de klaxons anciens](https://freesound.org/people/craigsmith/packs/24909) : licences et tailles non vues.

Les deux premiers sont des bruitages de cinéma transférés, avec parfois du souffle.

### 4. Musique d'époque

- [Citizen DJ](https://citizen-dj.labs.loc.gov/public-domain-2022/) (Bibliothèque du Congrès) : enregistrements d'avant 1923, libres. Taille et compte non indiqués.
- [Données du National Jukebox](https://data.labs.loc.gov/jukebox/README.html) : 5 882 enregistrements de 1900 à 1922, domaine public aux États-Unis. Extrait de 100 titres : 709 Ko.
- Enregistrements de 1925 : libres aux États-Unis depuis 2026 (résultat de recherche seulement).
- Attention : les droits des compositeurs peuvent durer plus longtemps en Europe. À vérifier titre par titre.
- Conseil : ces prises anciennes vont bien pour les phonographes. Dans la rue, garder notre musique fabriquée.

### 5. Références (photos et plans)

Pages vues seulement dans les résultats de recherche, pas ouvertes.

- [Arnold Genthe, La Nouvelle-Orléans](https://www.loc.gov/pictures/collection/agc/scope.html) : photos des années 1920. Droits à lire fiche par fiche.
- [Detroit Publishing Co.](https://www.loc.gov/collections/detroit-publishing-company/about-this-collection/rights-and-access/) : surtout libre, plutôt d'avant les années 1920.
- [Plans d'assurance Sanborn](https://www.loc.gov/collections/sanborn-maps/) : bloc par bloc, utiles pour les deux zones neuves. Les éditions de 1923 à 1928 sont peu numérisées (résultat de recherche seulement).

### 6. Lettrages (au besoin)

- [Poiret One](https://fonts.google.com/specimen/Poiret+One) et [Limelight](https://fonts.google.com/specimen/Limelight) : licence libre OFL d'après la recherche, sans compte.

### À modéliser nous-mêmes

- **Tramway** : aucun modèle convenable trouvé, et `gd_tram` existe.
- **Locomotive et wagons** : rien d'américain d'époque trouvé.
- **Charrettes** : à partir de notre calèche et de notre mule.
- **Quais, hangars, industrie, maisons shotgun** : c'est le métier du générateur.
- **Enseignes, affiches, phonographes, caisses, bouteilles, glacières, lampadaires, appareil photo**.
- **Vapeurs** : on a déjà un bateau à aubes.
- **Habits simples** : retoucher les textures Rocketbox avant de coudre du neuf.

## 4. Ordre des lots

**Lot 1 : la rue de 1926** (conseillé en premier)

- Clé `epoque`.
- Ford T et camion sous les noms `car_*`.
- Ménage : climatiseurs, paraboles, câbles télé et fibre, zébrures, parkings, bacs, plastique, caméras, affiches.
- En jeu : la ville, les camionnettes de départ et l'épicerie du fleuve changent d'un coup.
- Pourquoi d'abord : c'est le plus visible, avec une seule reconstruction de la ville.
- Accord à donner : 2 ou 3 véhicules Sketchfab (quelques Mo, 18 Mo avec le camion).
- Sans accord : faire le ménage, et modéliser la Ford T nous-mêmes.

**Lot 2 : le son et le soir**

- Sons modernes retirés, sabots et Ford T.
- Néons, projecteurs, guirlandes, réclames d'alcool.

**Lot 3 : ce qu'on lit et entend dire**

- Menu, carte, dialogues. Presque rien à importer dans Unreal.

**Lot 4 : les gens**

- Camille et Rémy d'abord, puis les passants. Plus de téléphones.

**Lot 5 : le tramway et les métiers de rue**

**Lot 6 : l'horizon et la berge**

**Lot 7 : les intérieurs et les retouches de zones**

- Commerces, Garden, fleuve, bayou, monts.

**Lot 8 : zone industrielle et faubourgs**

- Peut avancer à part : tout y est neuf.

Après chaque lot : contrôler les quatre préréglages et les rendus.

## Points à décider

- L'année : 1926 ?
- Bars clandestins, ou seulement cafés et sodas ?
- La piscine de l'hôtel : la garder ?
- La voiture conduite : Ford T, lente, c'est d'accord ?

## Ce qui n'est pas vérifié

- Le pavage exact des rues en 1926 (on garde l'asphalte, sans marquage).
- Le type de réverbères, les plaques de rue en carreaux, les sens uniques.
- L'allure des quais devant la place Jackson en 1926.
- Les droits des pages `loc.gov` qui ont refusé la lecture automatique.
- La qualité visuelle des modèles et des habits proposés.
