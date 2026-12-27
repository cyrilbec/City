# 17. Faubourgs

[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.

![Plan de la zone Faubourgs](cartes/17_faubourgs.jpg)

Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m.

## Fiche

| | |
|---|---|
| Rectangle | blocs U21 à X22, soit 2 x 1 km ; x de 1500 à 3500, y de -3500 à -2500 (mètres de la carte) |
| Surface | 2,0 km², dont 2,0 de terre |
| Altitude | de 4 à 9 m |
| Milieux naturels (sur terre) | faubourgs 89 %, campagne 6 %, industrie 3 %, bayou 1 % |
| Chemins | route 2,2 km, voie ferrée 1,7 km, sentier 0,6 km, chemin de terre 0,1 km |
| Habitat | 1 ferme |
| Points d'intérêt | 30 |
| Contenu dans Unreal | relief et formes provisoires |
| Migration | à faire |
| Fiche | `monde/zones/17_faubourgs/zone.json` |

## Voisines

| Zone | Limite commune | Fondu (m) | Ce qui change |
|---|---|---|---|
| [Bayou](10_bayou.md) | 2,0 km | 400 | maisons espacées, maraîchers, chemins de terre, cabanes, puis roseaux et premiers cyprès |
| [Vieux Carré](14_vieux_carre.md) | 2,0 km | 300 | maisons de brique mitoyennes puis maisons de bois détachées |
| [Garden District](13_garden_district.md) | 1,0 km |  |  |
| [Zone industrielle](16_zone_industrielle.md) | 1,0 km | 250 | les maisons d'ouvriers touchent les magasins ; fumée, suie sur les façades, bruit des machines |

## Ambiance

- **Saison** : été
- **Plus beau moment** : la fin d'après-midi, les gens sur les vérandas
- **Haut lieu** : Les rues de maisons en bois à vérandas, sous les pacaniers
- **Flore** : potagers, bananiers, pacaniers, lilas des Indes, chèvrefeuille
- **Faune** : chiens, chats, poules, chèvres, moqueurs, geai bleu, moineau domestique, tourterelle triste, mule de livraison, ouaouaron, rainettes, crapauds, lucioles, cochons, vaches et veaux, canards de ferme, oies, pintades, dindes de ferme, pigeons de colombier et lapins de clapier, chevaux de selle et de trait, abeilles et bourdons, cardinal rouge, hirondelle noire (maisons à martinets), martinet ramoneur, engoulevent d'Amérique, pigeon biset, chauve-souris du Brésil, rat surmulot, souris grise, opossum, raton laveur, anole vert, couleuvres (rayée, verte, roi), écrevisses, libellules et demoiselles, papillons de jour, moustiques, mouches, blattes américaines, cigales, sauterelles, criquets et grillons, oiseaux en cage (serin, perroquet)
- **État de la fiche** : ébauche

### Sol

- **relief** : fossés de 30 à 60 cm franchis par des planches, ornières, racines
- **mouillure** : flaques longues après orage, boue dans les rues de terre ; poussière par temps sec
- **transitions** : trois anneaux depuis la ville : brique serrée (0 à 200 m), maisons de bois avec jardins (200 à 700 m), maraîchers et chemins de terre jusqu'au bayou

*matières*

| Matière | Part (%) | Couleur | Texture | Où |
|---|---|---|---|---|
| rue de terre et de coquilles | 18 | #C8AE80 | M:coquilles broyées ; bayou:park_dirt | rues ; les plus proches de la ville pavées de brique |
| trottoirs de planches ou de brique | 8 | #9A7A5A | ville:weathered_planks, herringbone_brick | rues principales |
| herbe des cours et terrains vagues | 34 | #749A40 | bayou:grass_bermuda_01 | arrière des maisons |
| terre de potager | 18 | #6A4A30 | bayou:park_dirt (sillons) | jardins, surtout vers le nord |
| terre battue des cours | 17 | #A88A60 | bayou:park_dirt | devant les poulaillers, l'école |
| boue des fossés | 5 | #54422E | bayou:brown_mud_03 | fossés à ciel ouvert le long des rues |

### Arbres

| Espèce | Nom latin | Hauteur (m) | Tronc (cm) | Envergure (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|---|
| pacanier | Carya illinoinensis | 12 à 22 | 40 à 90 | 12 à 20 | 3 à 15 | #5A7E34, #7A9240 | M:pacanier (houppier haut et large, noix) | rues et cours (haut lieu) |
| chêne de Virginie | Quercus virginiana | 8 à 16 | 60 à 150 | 14 à 24 | 1 à 6 | #32582A | bayou:chene5, chene6 | places, église, école |
| lilas des Indes | Lagerstroemia indica | 3 à 6 |  |  | 5 à 25 | #5A8A3A, #E8609A, #F4F0F4 | M:lagerstroemia en fleurs d'été | devant les maisons |
| figuier, plaqueminier, néflier | Ficus carica, Diospyros, Eriobotrya | 2 à 6 |  |  | 5 à 30 | #5E8A38 | M:figuier | arrière-cours |
| margousier | Melia azedarach | 5 à 10 |  |  | 1 à 8 | #5A7A34 | M:margousier | bords de rues |

### Arbustes

| Espèce | Nom latin | Hauteur (m) | Par hectare | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|
| bananier | Musa x paradisiaca | 2 à 4 | 10 à 80 | #70A036 | ville:banana0-2 | contre les murs, arrière-cours |
| laurier-rose, althéa | Nerium, Hibiscus syriacus | 1 à 3 | 10 à 60 | #4A7A3A, #E86A8A, #C8B0E0 | M:althéa en fleurs | clôtures |
| sureau et mûrier sauvage | Sambucus, Morus | 1 à 4 | 5 à 40 | #4A7230 | montagne:mt_arbuste_a/b | terrains vagues |

### Herbes et fleurs

| Espèce | Nom latin | Hauteur (m) | Touffes (m)2 | Couvert (%) | Couleurs | Modèle | Où |
|---|---|---|---|---|---|---|---|
| potager : choux verts, gombos, tomates, haricots, piments, patates douces | Brassica, Abelmoschus, Solanum, Phaseolus, Capsicum, Ipomoea | 0,2 à 2 | 3 | 70 | #5A8A3C, #C8342A, #E8E0B0 | M:planches de légumes (6 sortes, rames de bambou) | un jardin de 40 à 200 m2 sur deux maisons, plus grands vers le bayou |
| chèvrefeuille sur les palissades | Lonicera japonica | 1 à 2,5 | 0,3 | 6 | #4A7A34, #F4EAC0 | M:chèvrefeuille | clôtures |
| herbe et pissenlits | Cynodon | 0,02 à 0,15 | 40 | 70 | #7AA040 | montagne:mt_touffe (réduite) | cours |
| fleurs en boîtes de conserve et cannas | Canna, Zinnia | 0,2 à 1,5 | 0,5 | 3 | #E84A2A, #F0B020 | M:cannas et pots de fer-blanc | vérandas et pas de porte |

### Litière et bois mort

| Objet | Taille (m) | Par hectare | Couleur | Modèle | Où |
|---|---|---|---|---|---|
| linge sur cordes | 2 à 8 | 20 à 60 | #E8E4DA | M:linge étendu (vent) | arrière-cours |
| palissades et clôtures à lattes | 1 à 1,5 |  | #B8B0A0 | procédural (bois peint ou gris) | toutes les parcelles |
| poulaillers, clapiers, citernes d'eau de pluie, baquets | 0,6 à 3 | 15 à 50 | #8A7A66 | M:poulailler, citerne de bois, baquet à lessive | arrière-cours |
| jouets : cerceau, toupie, carriole | 0,2 à 1 | 5 à 20 | #8A5A34 | M:jouets de 1920 | trottoirs, école |
| tas de bois, sacs, outils | 0,5 à 2 | 10 à 40 | #7A5A3A | procédural ; ville:wine_barrel_01 | cours |
| feuilles, écales de pacanes, journaux | 0,02 à 0,3 | 500 à 3000 | #8A7A40 | montagne:mt_feuilles_mortes (peu) | caniveaux |

### Rochers

aucun : plaine alluviale

### Eau

| Type | Couleur | Voit jusqu a (m) | Profondeur (m) | Mouvement | Rives |
|---|---|---|---|---|---|
| fossés de rue | #4E4A32 trouble | 0,15 | 0,05 à 0,4 | immobile, coule après l'orage | herbe, planches, grenouilles |
| mares au bout des chemins | #3E5238 | 0,3 | 0,3 à 1 | immobile | roseaux, canards |

### Vent

- **direction** : sud-est
- **moyenne (m)s** : 0,8 à 3
- **rafales (m)s** : 6 à 12
- **selon l heure** : lourd à midi, brise en fin d'après-midi
- **effets** : linge qui claque, pacaniers, odeur de cuisine et de fumée de charbon

### Météo

- **température (°C)** : aube : 24 à 27 ; après-midi : 32 à 36
- **temps (%)** : dégagé : 35 ; nuageux : 30 ; couvert : 10 ; pluie : 5 ; orage : 15 ; brume : 5
- **brume** : brume légère venue du bayou à l'aube, au nord
- **pluie neige** : orages de l'après-midi : toits de tôle qui résonnent, rues en boue
- **particules** : poussière des charrettes, lucioles de 20 h à 23 h, fumée des cuisines ; fumée d'usine au sud-est
- **lumière** : fin d'après-midi dorée sur les vérandas (haut lieu) ; lampes à pétrole et ampoules rares

### Sons

| Son | Genre | Heures | Portée (m) | Cadence | Fichier |
|---|---|---|---|---|---|
| voix sur les vérandas, rires | localisé | 7-23 | 30 | continu en fin de journée | synthese:conversation_balcon, rire, discussion_groupe |
| enfants qui jouent, cloche d'école | localisé | 8-18 | 150 | récréations et cloche à 8 h, 12 h, 15 h | M:enfants et cloche d'école |
| poules, coq | ponctuel | 5-19 (coq à l'aube) | 80 | toutes les 10 à 60 s | M:poules et coq |
| chèvres | ponctuel | 7-19 | 60 | toutes les 1 à 3 min | M:chèvre |
| chiens au loin | ponctuel | 0-24 | 300 | toutes les 1 à 5 min | synthese:chien_lointain |
| moqueur | ponctuel | 5-20 (parfois la nuit) | 100 | toutes les 10 à 30 s | synthese:moqueur |
| chants et orgue des petites églises | localisé | dimanche 9-13 et 18-20 ; répétition un soir | 150 | morceaux de 3 min | M:choeur et harmonium (air composé pour le jeu) |
| piano, banjo, phonographe, trompette qui s'exerce | localisé | 15-23 | 60 | airs de 2 à 4 min | synthese:solo_trompette, musique_piano_bar ; M:banjo et phonographe |
| marchands : glace, lait, charbon, légumes | ponctuel | 6-18 | 80 | toutes les 3 à 8 min | M:cris de marchands en 1926 ; synthese:caleche_roues |
| portes à moustiquaire, pompe à eau, vaisselle | ponctuel | 6-23 | 20 | toutes les 20 à 60 s | synthese:porte_bois, vaisselle_cuisine ; M:porte à moustiquaire, pompe |
| train et usine au loin | ponctuel | 0-24 | 700 | toutes les 5 à 15 min, plus fort au sud-est | M:sifflet et sirène lointains |
| grillons et grenouilles | fond | 20-5 |  | boucle, plus fort vers le bayou | synthese:fond_insectes_nuit ; bayou:bayou_grenouilles_0 |

### Comportement des bêtes

| Espèce | Nom latin | Classe | Domestique | Effectif | Groupe | Heures | Saison | Habitat | Comportement | Reaction joueur | Sons | Chasse | Dangerosite | Modèle |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| poule et coq | Gallus gallus | oiseau | oui | 4 à 12 par parcelle sur trois | basse-cour | 6-19 (rentrées la nuit) | été : présent | cours et rues de terre | grattent, picorent | distance (m) : 2 ; type : fuit ; action : trottent en caquetant | caquets, cocorico | bête d'un habitant (vol) | nulle | M:poule et coq animés |
| chèvre | Capra hircus | mammifère | oui | 1 à 3 pour 20 maisons | seules ou avec chevreau | 7-19 | été : présent | terrains vagues, piquet | broute, grimpe sur les caisses | distance (m) : 3 ; type : approche ; action : bêle, s'approche | bêlements | bête d'un habitant | nulle | M:chèvre |
| chien | Canis familiaris | mammifère | oui | 1 pour 4 maisons | libres | 0-24 | été : présent | vérandas, rues | dort, suit les enfants | distance (m) : 4 ; type : approche ; action : aboie puis remue la queue | aboiements | rien (animal de compagnie) | faible | animaux:shiba, labrador |
| chien bâtard jaune | Canis familiaris | mammifère | oui | 1 pour 10 maisons | libres | 0-24 | été : présent | rues de terre | dort sous les galeries, suit les enfants | distance (m) : 4 ; type : approche ; action : aboie puis remue la queue | aboiements | rien (animal de compagnie) | faible | M:chien bâtard jaune |
| chat | Felis catus | mammifère | oui | 1 pour 3 maisons | seuls | 0-24 | été : présent | rebords, sous les maisons | dort, guette | distance (m) : 3 ; type : fuit ; action : file sous la maison | miaulements, ronronnement | rien (animal de compagnie) | nulle | animaux:chat |
| moqueur polyglotte | Mimus polyglottos | oiseau | non | 3 à 6 par ha | couples | 5-20 | été : présent | clôtures et pacaniers | chantent, piquent les chats | distance (m) : 5 ; type : menace ; action : change de perchoir | imitations en série | rien (protégé) | nulle | M:passereau animé |
| geai bleu | Cyanocitta cristata | oiseau | non | 1 à 3 par ha | couples | 5-20 | été : présent | pacaniers | chante, houspille les chats | distance (m) : 6 ; type : fuit ; action : change de perchoir | djé djé criard | rien | nulle | bayou:geai |
| moineau domestique | Passer domesticus | oiseau | non | 10 à 40 par ha | bandes | 6-19 | été : présent | rues | picorent le crottin | distance (m) : 3 ; type : fuit ; action : envol | pépiements | rien | nulle | M:moineau et tourterelle |
| tourterelle triste | Zenaida macroura | oiseau | non | 5 à 20 par ha | couples et bandes | 6-19 | été : présent | rues et potagers | picorent au sol, sifflement des ailes | distance (m) : 6 ; type : fuit ; action : envol sifflant | hou-ou plaintif | viande | nulle | M:moineau et tourterelle |
| mule de livraison | Equus asinus x caballus | mammifère | oui | 5 à 15 en tournée | seules | 6-18 | été : présent | rues | tire la charrette, attend | distance (m) : 3 ; type : ignore ; action : s'ébroue | grelots, sabots, braiment | bête d'un habitant | faible | ville:mule |
| ouaouaron | Lithobates catesbeianus | amphibien | non | quelques-uns | seuls | soir et nuit | été : présent | fossés | gonfle la gorge, saute | distance (m) : 3 ; type : fuit ; action : plouf avec un cri | jug-o-rum grave | cuisses (vendues au marché) | nulle | bayou:ouaouaron |
| rainettes | Hyla | amphibien | non | communs près des fossés | - | 19-5 | été : présent | fossés et jardins | chantent, clignotent | distance (m) : 2 ; type : ignore ; action : se taisent | chœur strident | rien (appâts) | nulle | bayou:rainette |
| crapauds | Anaxyrus | amphibien | non | communs | seuls, chœurs au printemps | soir et nuit | été : présent | jardins | sous les lampes, gobent les insectes | distance (m) : 1 ; type : ignore ; action : se gonfle, urine si saisi | trille continu | rien | nulle | bayou:crapaud |
| lucioles | Photinus, Photuris | insecte | non | centaines | essaims | 20-23 | été : présent | fossés et jardins au soir | clignotent au-dessus des fossés | distance (m) : 1 ; type : fuit ; action : s'écartent | muettes | rien | nulle | bayou:lucioles |
| cochons | Sus domesticus | mammifère | oui | 1 parcelle sur dix | 2 à 20 | 0-24 | été : présent | arrière-cours, au bord nord | se vautrent ; en liberté au bois avec l'oreille marquée | distance (m) : 4 ; type : ignore ; action : grognent, se poussent | grognements, cris | bête d'un habitant (marque à l'oreille) | faible | M:cochon (dériver de bayou:sanglier) |
| vaches et veaux | Bos taurus | mammifère | oui | 1 pour 20 maisons | troupeaux de 3 à 40 | 6-20 | été : présent | terrains vagues | paissent, ruminent couchées | distance (m) : 4 ; type : ignore ; action : regardent passer | meuglements, sonnailles | bête d'un habitant (délit) | faible | M:vache |
| canards de ferme | Anas domesticus | oiseau | oui | 3 à 8 par cour sur cinq | 3 à 15 | 6-19 | été : présent | fossés | en file vers la mare | distance (m) : 3 ; type : fuit ; action : dandinent plus vite | coin-coin | bête d'un habitant | nulle | bayou:colvert (blanc) |
| oies | Anser domesticus | oiseau | oui | quelques cours | 3 à 10 | 6-19 | été : présent | cours | gardent la cour | distance (m) : 6 ; type : attaque ; action : chargent le cou tendu | cacardements, sifflement | bête d'un habitant | faible | M:oie |
| pintades | Numida meleagris | oiseau | oui | quelques cours | bandes | 6-19 | été : présent | cours | sentinelles bruyantes des cours | distance (m) : 8 ; type : fuit ; action : crient et courent | cris métalliques | bête d'un habitant | nulle | M:poule et coq (pintade) |
| dindes de ferme | Meleagris gallopavo domestique | oiseau | oui | quelques cours | troupes de 5 à 30 | 6-19 | été : présent | cours | avancent en glougloutant | distance (m) : 4 ; type : menace ; action : le mâle fait la roue | glouglou | bête d'un habitant | nulle | bayou:dindon (teintes) |
| pigeons de colombier et lapins de clapier | Columba livia, Oryctolagus | oiseau | oui | 1 cour sur dix | par dizaines | 6-19 | été : présent | colombiers et clapiers | élevés pour la table | distance (m) : 2 ; type : fuit ; action : volettent au grillage | roucoulements | bête d'un habitant | nulle | animaux:pigeon |
| chevaux de selle et de trait | Equus caballus | mammifère | oui | quelques-uns | seuls ou attelés | 6-21 | été : présent | écuries de livraison | au pré, à la barre, au travail | distance (m) : 3 ; type : ignore ; action : tournent les oreilles, s'ébrouent | hennissements, sabots | bête d'un habitant (vol de cheval) | faible | models:cheval_ogarigged |
| abeilles et bourdons | Apis, Bombus | insecte | non | quelques ruches | essaims et ruches | 9-18 | été : présent | jardins | butinent, ruches des fermes | distance (m) : 1 ; type : ignore ; action : piquent si on renverse la ruche | bourdonnement | miel, cire | faible | bayou:abeille |
| cardinal rouge | Cardinalis cardinalis | oiseau | non | 2 à 5 par ha | couples | 5-20 | été : présent | haies | sautille dans les haies | distance (m) : 6 ; type : fuit ; action : vole à l'arbre suivant | sifflets clairs | rien (protégé) | nulle | bayou:cardinal |
| hirondelle noire (maisons à martinets) | Progne subis | oiseau | non | colonies | colonie de 10 à 60 | 6-20 | été : présent | calebasses | vont et viennent aux nichoirs en calebasse | distance (m) : 8 ; type : ignore ; action : continuent | gargouillis sonores | rien | nulle | bayou:hirondelle (noire) |
| martinet ramoneur | Chaetura pelagica | oiseau | non | dizaines | centaines au soir | 6-20 | été : présent | cheminées | tourbillonnent puis plongent dans une cheminée | distance (m) : 0 ; type : ignore ; action : indifférents | crépitement aigu | rien | nulle | bayou:hirondelle |
| engoulevent d'Amérique | Chordeiles minor | oiseau | non | au soir | bandes au soir | 17-21 | été : présent | toits | chasse au-dessus des toits, barres blanches sous l'aile | distance (m) : 0 ; type : ignore ; action : indifférent | pîînt nasillard, vrombissement des plongeons | rien | nulle | bayou:hirondelle (grande) |
| pigeon biset | Columba livia | oiseau | non | 30 à 100 | bandes | 6-19 | été : présent | églises | picorent, tournent au-dessus des toits | distance (m) : 2 ; type : fuit ; action : envol en groupe | roucoulements, claquements d'ailes | viande (pigeonneaux) | nulle | animaux:pigeon |
| chauve-souris du Brésil | Tadarida brasiliensis | mammifère | non | dizaines | colonies sous les toits | 19-5 | été : présent | combles | zigzags autour des lampes | distance (m) : 0 ; type : ignore ; action : indifférentes | petits cris au gîte | rien | nulle | bayou:chauve_souris |
| rat surmulot | Rattus norvegicus | mammifère | non | cachés | seuls ou petits groupes | 19-5 | été : présent | poulaillers | longent les murs, fouillent les sacs | distance (m) : 6 ; type : fuit ; action : filent dans un trou | couinements, grattements | rien (prime de la campagne anti-peste) | faible | M:rat |
| souris grise | Mus musculus | mammifère | non | cachées | famille | nuit | été : présent | cuisines | trottine le long des plinthes | distance (m) : 2 ; type : fuit ; action : file sous les caisses | couinements | rien | nulle | M:petit rongeur |
| opossum | Didelphis virginiana | mammifère | non | 1 pour 10 maisons | seul | nuit | été : présent | sous les maisons | trottine, grimpe, fait le mort | distance (m) : 5 ; type : fuit ; action : siffle, puis fait le mort si touché | sifflement | viande (plat du Sud), peau | nulle | bayou:opossum |
| raton laveur | Procyon lotor | mammifère | non | 1 pour 20 maisons | seul ou mère et jeunes | soir et nuit | été : présent | cours la nuit | fouille l'eau et les déchets | distance (m) : 8 ; type : fuit ; action : grimpe ou file | chuintements, cris de dispute | viande, fourrure | faible | bayou:raton |
| anole vert | Anolis carolinensis | reptile | non | quelques-uns par jardin | seuls | 8-18 | été : présent | clôtures | gonfle sa gorge rose sur les grilles | distance (m) : 2 ; type : fuit ; action : change de côté du poteau | muet | rien | nulle | bayou:anole |
| couleuvres (rayée, verte, roi) | Thamnophis, Opheodrys, Lampropeltis | reptile | non | rare | seules | 8-18 | été : présent | potagers | traversent les chemins | distance (m) : 3 ; type : fuit ; action : filent dans l'herbe | froissement | rien | nulle | bayou:couleuvre |
| écrevisses | Procambarus, Cambarus, Pacifastacus | autre | non | cheminées nombreuses | colonies | soir et nuit | été : présent | fossés (pêche des enfants) | cheminées de boue dans les fossés | distance (m) : 1 ; type : menace ; action : pinces levées puis recul | clapotis | pêche : chair (cuisses d'un repas louisianais) | nulle | bayou:ecrevisse |
| libellules et demoiselles | Anax, Libellula, Calopteryx | insecte | non | communes | seules ou en tandem | 9-18 | été : présent | fossés | vol saccadé, se posent sur la barque | distance (m) : 1 ; type : fuit ; action : s'écartent | cliquetis d'ailes | rien | nulle | bayou:libellule, demoiselle |
| papillons de jour | Papilio, Colias, Vanessa | insecte | non | communs | seuls ou nuages aux flaques | 9-18 | été : présent | potagers | volettent sur les fleurs | distance (m) : 2 ; type : fuit ; action : s'écartent | muets | rien | nulle | bayou:papillon_tigre |
| moustiques | Aedes, Anopheles, Culex | insecte | non | soir | nuages | soir et aube surtout | été : présent | fossés | tournent autour de la tête et des lampes | distance (m) : 0 ; type : attaque ; action : piquent ; la moustiquaire et la fumée les éloignent | zonzon aigu | rien | faible | bayou:moustique (particules) |
| mouches | Musca, Lucilia | insecte | non | nuages | nuages | 6-20 | été : présent | étables | crottin, étals, poissons | distance (m) : 0 ; type : ignore ; action : s'envolent et reviennent | bourdonnement | rien | nulle | bayou:moustique (particules) |
| blattes américaines | Periplaneta americana | insecte | non | nombreuses | nombreuses | nuit | été : présent | cuisines | sortent des égouts, parfois volent | distance (m) : 1 ; type : fuit ; action : filent sous les planches | froissement | rien | nulle | M:blatte |
| cigales | Neotibicen, Magicicada | insecte | non | chœurs | chœurs | 10-19 | été : présent | pacaniers | invisibles dans les arbres | distance (m) : 3 ; type : fuit ; action : se taisent puis s'envolent | crissement qui enfle | rien | nulle | bayou:cigale |
| sauterelles, criquets et grillons | Acrididae, Gryllidae | insecte | non | chœurs | innombrables | 0-24 | été : présent | herbes | jaillissent devant les pas | distance (m) : 1 ; type : fuit ; action : sautent | stridulations | appât de pêche | nulle | bayou:criquet, sauterelle |
| oiseaux en cage (serin, perroquet) | Serinus, Amazona | oiseau | oui | 1 pour 5 maisons | seuls | 6-21 | été : présent | vérandas | aux fenêtres et aux galeries | distance (m) : 1 ; type : ignore ; action : chantent, le perroquet parle | trilles, cris | rien (animal de compagnie) | nulle | M:passereau (cage) |

### Chemins

- **chemin de terre** : matière : rue de terre et de coquilles, sans pavés au nord ; couleur : #A2845E ; largeur (m) : 4 ; bords : fossés ouverts, planches d'accès aux porches
- **sentier** : matière : sentier de planches ou de briques devant les maisons ; couleur : #A87862 ; largeur (m) : 1 ; bords : jardins, clôtures de piquets
- **sente** : matière : raccourci à travers les terrains vagues ; couleur : #8E7454 ; largeur (m) : 0,35 ; bords : herbes, bananiers
- **ouvrages** : planches en travers des fossés, petits ponts sur le canal
- **reperes** : pompes à eau au coin des rues, poteaux électriques

### Habitants et passants

familles mélangées de toutes origines sur les mêmes vérandas, enfants ensemble à l'école et au terrain de jeu, aucun signe de ségrégation, aucune arme ; habits de 1926 ; 400 à 800 personnes visibles dans la zone en fin d'après-midi ; la plupart des familles noires y sont pauvres (lavandières, dockers, domestiques, maçons et charpentiers), rues de terre et fossés dans les îlots les plus mal servis, mais aussi sociétés d'entraide, églises, petits commerces et fanfares

### Bâti

| Objet | Taille (m) | Nombre | Details |
|---|---|---|---|
| maison shotgun simple | 4 à 5 x 16 à 22, faîte à 6, sur piles de 0,6 à 0,9 | 800 à 1 000 | véranda à 2 ou 3 poteaux, volets, clins peints (blanc, ocre, vert d'eau, rose passé, bleu gris) ou bois gris |
| maison shotgun double et à étage arrière | 8 à 10 x 18 à 24 | 250 à 350 | deux portes, deux perrons |
| maison de brique à étage | 6 à 10 x 14 à 20, haut de 8 à 9 | 150 à 200 | côté Vieux Carré seulement : galerie de fer, portes cochères |
| épicerie d'angle avec logement | 8 x 14, haut de 8 | 1 pour 60 maisons (une vingtaine ; la carte n'en montre que 3) | pan coupé, auvent, réclames peintes inventées, sodas |
| petite église de bois | 9 x 18, clocher de 14 | 4 | fenêtres en ogive, perron, chêne devant |
| école | 30 x 14, deux niveaux, haut de 11 | 1 | brique ou bois, cloche, cour de terre, grandes fenêtres ; un seul bâtiment pour tous les enfants |
| terrain de jeu | 50 x 40 | 1 à 2 | balançoires à cordes, marelle, base de baseball de terre |
| hangars, remises, poulaillers | 2 à 6 | 1 pour 2 maisons | bois et tôle |

## Villages et fermes

| N° | Nom | Rang | Bloc | X, y | Maisons |
|---|---|---|---|---|---|
| V1 | The Three Gourds Place | ferme | U21 | 1656, -2517 | 1 |

<details><summary>V1 The Three Gourds Place</summary>

- **id** : f00_02
- **emprise** : 110
- **maisons** : 1
- **forme** : cour
- **style** : maison de bois à galerie sur piliers de brique, grange de planches
- **matériaux** : planches, brique, bardeaux
- **couleurs** : #E6DFCB, #7D5A42, #4F6F5A
- **publics** : abreuvoir sur l'eau
- **métiers** : fermiers
- **champs** : pâturage, maïs, potager
- **bêtes** : mules, dindes, porcs
- **habitants** : Famille noire de métayers. Métayer : la moitié de la récolte au propriétaire, les semences et le reste à crédit au magasin.
- **statut** : métayer
- **eau** : eau courante voisine

</details>

## Haut lieu

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| H1 | Pecan Shade Porches | W22 | 2750, -3050 | 60 | Une rue de maisons shotgun en bois peint, vérandas à trois poteaux, pacaniers au-dessus des toits, fossés et planches d'accès. Des familles de toutes origines, la plupart ouvrières et plusieurs très pauvres, y vivent porte à porte. | Vers 17 h les chaises sortent : voix, rires, enfants, marchand de glace, un piano par une fenêtre ; coqs à l'aube, chiens la nuit. | précisé |

## Lieux

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| L1 | Low Steeple Church | V22 | 2355, -3165 | 40 | Église blanche à clocher carré, perron large, chaises dehors, longues tables pliantes contre le mur. Payée sou par sou par ses fidèles, elle est à la fois paroisse, caisse de secours et salle de fête. | Chants et claquements de mains le dimanche et le mercredi soir ; vente de gâteaux le samedi. | précisé |
| L2 | Neighborhood School | W22 | 2765, -3080 | 60 | Grande école à hautes fenêtres, classes trop pleines, cour avec cloche et terrain de terre battue pour la balle. Tous les enfants du faubourg s'y retrouvent ; beaucoup la quittent tôt pour gagner quelques sous. | Cloche à 8 h, 12 h et 15 h ; en été, parties de balle de 16 h à la nuit, cris et poussière. | précisé |
| L3 | Streetcar Barn | W21 | 2860, -2940 | 60 | Un long hangar de brique ouvert, des voitures de bois vert alignées sur des fosses, pièces et perches. Le réseau de la ville dort et se répare ici. | Sorties à 4 h 30, rentrées après minuit ; coups de marteau, graisse, wattmen qui jouent aux dames. | précisé |

## Découvertes

| N° | Nom | Bloc | X, y | Rayon (m) | Contenu | Vie | État |
|---|---|---|---|---|---|---|---|
| 1 | Beadwork Porch | W22 | 2700, -3400 | 12 | Sur une grande table de galerie, un costume de plumes et de perles à demi cousu, bocaux de verroterie. Maçon le jour, l'homme y met toute l'année et une bonne part de sa paie pour le mardi gras : on regarde sans toucher. | Aiguille du soir de 19 h à minuit, tambourin et chant d'essai ; les voisins commentent. | précisé |
| 2 | Before-Day Bakery | V22 | 2005, -3290 | 15 | Une porte ouverte sur la gueule d'un four de brique, planches de pains longs, voiture de livraison. Le faubourg se nourrit de pain frais deux fois par jour. | Lumière et odeur de 2 h à 7 h, livreur à 6 h, fermé l'après-midi. | précisé |
| 3 | Benevolent Society Hall | V22 | 2230, -3300 | 20 | Maison à étage, enseigne peinte d'une poignée de mains, bannière brodée à la fenêtre. Dans cette société d'entraide noire, chacun verse quelques sous pour le médecin, les jours sans travail et un bel enterrement. | Réunion un soir par semaine en costume, cahier des cotisations ; le dimanche de sortie, écharpes et fanfare partent d'ici. | précisé |
| 4 | Big Oak Bench | V21 | 2125, -2800 | 15 | banc de planches usées autour d'un tronc, panier à linge oublié. | Un chien y dort ; le matin, un vieil homme y fume la pipe. | précisé |
| 5 | Burial Insurance Window | X22 | 3250, -3205 | 10 | Une petite façade de brique, vitre lettrée d'or, comptoir de bois et casiers à fiches. Une compagnie tenue par des Noirs y vend des polices à quelques sous la semaine, de quoi payer l'enterrement ; les maisons voisines lui doivent leur tranquillité. | Encaisseurs partant à 8 h avec sacoche et carnet, employées à la machine à écrire, retour vers 17 h. | précisé |
| 6 | Candle Shop | V21 | 2480, -2990 | 10 | Une ancienne échoppe aux rideaux tirés, cierges de couleur, images de saints et fleurs en bocaux : une église spirituelle tenue par une femme du quartier. | Offices le soir de 19 h à 22 h, tambourin et chants doux ; de jour, porte entrouverte et encens. | précisé |
| 7 | Charcoal Peddler's Shed | X22 | 3055, -3420 | 15 | Un hangar noirci, tas de charbon de bois et de fagots, balance et charrette. On cuisine et on repasse au charbon même en été. | Tournée à 7 h avec une voix traînante, poussière noire, mule patiente. | précisé |
| 8 | Cooperage Yard | X22 | 3420, -3405 | 20 | Douves en fagots, cercles de fer, barils neufs en pyramide et feu pour cintrer le bois. Un maître tonnelier noir y emploie deux compagnons ; la mélasse et la térébenthine voyagent dans ses fûts. | Coups de chasse sur les cercles de 7 h à 17 h, odeur de chêne chauffé. | précisé |
| 9 | Corner Grocery | U22 | 1935, -3415 | 15 | Une maison à pan coupé, auvent de bois, barils, bocaux de cornichons et glace râpée à la main. On y fait crédit sur un cahier. | De 6 h à 21 h, femmes au panier, enfants aux bonbons, vieux sur le banc. | précisé |
| 10 | Crape on the Door | V22 | 2120, -3200 | 10 | Un ruban noir et des fleurs à la porte d'une maison, chaises louées sur le trottoir, café et voisins. Le faubourg veille ses morts chez eux. | Toute la nuit, voix basses et cantiques ; au matin, le corbillard à chevaux et la fanfare lente. | précisé |
| 11 | Ditch Plank | U21 | 1800, -2900 | 10 | Au bout du faubourg, des fossés pleins après l'orage, des planches d'accès à chaque porche, pas un pavé. Les rues les plus basses et les moins bien drainées sont celles où vivent les familles les plus pauvres, noires en majorité. | Boue jusqu'aux chevilles après la pluie, bateaux de papier, grenouilles et moustiques au soir ; les voisins curent eux-mêmes à la pelle. | précisé |
| 12 | Evening Stoops | W22 | 2900, -3165 | 20 | Une rangée de maisons shotgun louées à la semaine, chaises sorties, éventails, bassines et lampes. Noirs, Italiens et Irlandais voisinent ; sans fraîcheur à l'intérieur, la vie passe sur le perron. | De 17 h à 22 h, voix d'une porte à l'autre, café, enfants qui jouent aux osselets ; volets clos à midi. | précisé |
| 13 | Faubourg Grade Crossing | W21 | 2760, -2760 | 15 | Barrière à bras, planches entre les rails, cabane du garde et mauvaises herbes. La voie coupe le faubourg en deux. | Cloche et sifflet quelques fois par heure, enfants qui comptent les wagons et posent des sous sur le rail. | précisé |
| 14 | Goat Lot | X21 | 3170, -2800 | 20 | Un terrain vague clos de tôles et de planches, trois chèvres au piquet sur des caisses, poules et abreuvoir. Le lait se trait à la porte des clients. | Traite à 6 h, bêlements, coq ; une fillette mène les bêtes le long des fossés. | précisé |
| 15 | Herb Patch | X21 | 3400, -2955 | 15 | Un jardinet serré : sassafras, mélisse, menthe, pots ébréchés et bouquets qui sèchent. Une voisine soigne les fièvres avant qu'on appelle le médecin. | Arrosage au soir, visiteurs discrets le matin, abeilles. | précisé |
| 16 | Ice and Soda Works | X22 | 3430, -3245 | 25 | Une ancienne brasserie à tourelle : l'enseigne a été repeinte, on y fait désormais de la glace et des sodas. La Prohibition l'a reconvertie. | Compresseurs jour et nuit, charrettes à glace à 5 h, buée aux portes. | précisé |
| 17 | Iris Pirogue | V21 | 2262, -2552 | 15 | pirogue retournée, à demi prise dans les iris, rame cassée. | Des tortues sur la coque, qui glissent à l'eau quand on approche. | précisé |
| 18 | Livery Mule Barn | X21 | 3000, -2700 | 20 | Stalles de planches, harnais pendus, maréchal au travail, roues démontées. Les charretiers louent leurs bêtes à la journée. | Départ à 5 h, retour à 18 h : hennissements, seaux, odeur de foin. | précisé |
| 19 | Marble Ring | W21 | 2600, -2790 | 12 | Un rond tracé dans la terre, billes, une caisse en guise de table et un cerceau contre le tronc. Les enfants de toutes les maisons s'y retrouvent. | Après l'école et tout l'été jusqu'à l'appel des mères vers 19 h. | précisé |
| 20 | Market Gardener's Rows | V21 | 2150, -2850 | 30 | Planches de gombos, d'aubergines et de piments, rigoles, charrette à demi chargée et puits à bras. Les jardins du nord nourrissent le marché. | Binage de 5 h à 10 h, départ en charrette à 3 h les jours de marché ; moqueurs sur les tuteurs. | précisé |
| 21 | Master Plasterer's Yard | X21 | 3310, -2600 | 15 | Des moulures et des rosaces de plâtre sèchent sur des planches, auges, échafaudages couchés, charrette à bras. Ses mains, celles d'un artisan noir réputé, ont fait les plafonds des belles maisons de l'avenue. | Gâchage à 6 h avec ses fils, départ sur les chantiers ; le soir, il dessine des profils à la lampe. | précisé |
| 22 | Open Window Barber | W22 | 2540, -3295 | 10 | Un fauteuil à pompe, miroir, poteau rayé et deux chaises sur la banquette. C'est la gazette du quartier. | De 8 h à 19 h, ciseaux, discussions sur la balle et les bateaux, rires. | précisé |
| 23 | Sheet Yard | V22 | 2350, -3420 | 15 | Des cordes en étoile couvertes de linge blanc, chaudron sur le feu, fers sur un fourneau dehors. Des femmes, noires pour la plupart, lavent et repassent à la pièce le linge des familles aisées. | De 5 h à la nuit, vapeur, chant à deux voix, ballots qui partent sur la tête et reviennent sales le lundi. | précisé |
| 24 | Tombstone Cutter's Yard | U22 | 1900, -3050 | 20 | Stèles lisses, anges inachevés, maillets sur une table à l'ombre. Les caveaux demandent un entretien constant. | Coups clairs de 7 h à 17 h, poussière blanche, silence quand une famille passe commande. | précisé |
| 25 | Traiteuse's Cabin | U21 | 1950, -2550 | 20 | Une petite maison à galerie, herbes en bouquets sous le toit, pots de simples et chaise pour les visiteurs. Les traiteurs cajuns soignent par la prière et les plantes, faute de médecin. | La vieille femme reçoit le matin ; des voisins attendent sur le banc, poules, odeur de citronnelle. | précisé |
| 26 | Wireless House | W22 | 2760, -3200 | 10 | Un fil tendu du toit à un mât, fenêtre ouverte sur un poste à lampes et son pavillon. Le premier du voisinage : on vient écouter. | Grésillements, puis musique et nouvelles de 19 h à 22 h devant une dizaine de voisins. | précisé |

## Blocs

<details><summary>8 blocs construits (les autres sont en pleine mer)</summary>

| Bloc | Genre | Altitude (m) | À pied | Milieux |
|---|---|---|---|---|
| U21 | jouable | 6 à 9 | 100 % | campagne 13 %, faubourgs 83 % |
| V21 | jouable | 0 à 9 | 100 % | bayou 6 %, faubourgs 94 % |
| W21 | jouable | 5 à 8 | 100 % | faubourgs 100 % |
| X21 | jouable | 5 à 7 | 100 % | faubourgs 98 % |
| U22 | jouable | 5 à 9 | 100 % | campagne 31 %, faubourgs 69 % |
| V22 | jouable | 7 à 9 | 100 % | faubourgs 97 % |
| W22 | jouable | 6 à 8 | 100 % | faubourgs 100 % |
| X22 | jouable | 6 à 7 | 100 % | industrie 24 %, faubourgs 76 % |

</details>
