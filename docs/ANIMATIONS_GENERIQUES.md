# Animations génériques : un référentiel d'objets et de gestes pour tous les personnages

Essai (27/12/2026), familles **caisse** (deux mains), **anse** (seau, lanterne) et **siège** (chaise, banc).
Principe : un geste est fait **une fois par famille**, sur un corps de référence ; le jeu fait le reste à l'exécution pour n'importe quel corps.
Aucun clip par personnage, aucun export Blender pour ajouter un personnage.

## L'allumer, l'éteindre

Éteint par défaut : rien du jeu actuel n'en dépend.

| Commande | Effet |
|---|---|
| `-VCGenerique` ou `vc.generique 1` | pose les objets de `essai.json` au village et un passant qui s'en sert de lui-même |
| `vc.generique 0` | retire tout ce qu'il a posé |
| `-VCGeneriqueNon` | le sous-système n'est pas créé |
| `-VCGeneriqueEssai=<dossier> -VCGeneriquePerso=<p> [-VCGeneriquePlans=a,b]` | images et mesures ; `<p>` : `Camille`, `Remy` (avec `-dpcvars=vc.personnage=1`), `passant`, `passante`, `seul` |
| `-VCGeneriqueEpaisseur=0` | le corps est supposé sans épaisseur (pour comparer ; les mesures restent) |
| `-VCGeneriqueNatif=1` ou `2` | voie native d'Unreal, pour la comparaison (voir « Comparaison ») |
| `-VCGeneriqueNatifRtgJeu`, `-VCGeneriqueNatifActif=<passant>` | voie native : garder le reciblage du jeu pour Camille et Rémy ; employer pour ce passant l'actif d'un autre |
| `-VCGeneriqueVues=a,p` ; `-VCGeneriqueDecalage=2000` | vues à sortir ; décale la scène d'essai (m), pour la carte d'essai |

`<p>` peut être une liste (`passant,Camille,Remy`) : les personnages sont essayés l'un après l'autre dans le même lancement.

Images d'essai : vues `a` (de loin), `p` (profil, entre le bassin et l'objet), `f` (de face, même cadrage), `g` (la main). Mesures écrites à côté :
`mains.txt` (cm entre la main et sa prise), `penetration.txt` (profondeur du corps dans chaque objet, à chaque image calculée), `os.txt` (poignets,
`tools/poignets_jeu.py`).

Pour l'essai, ajouter `-VCObjetsNon` (les objets actuels du village ne sont pas posés).

## Itérer vite : la carte d'essai

`/Game/Essais/L_EssaiAnim` (créée par `unreal/scripts/generique_carte.py`) : un sol plat, une lumière, rien d'autre. Lancer avec
`-VCGeneriqueDecalage=2000` (les greffons posent le village près de l'origine sur toute autre carte que le bayou), `-benchmark -fps=30
-VCGeneriqueAttente=3`. Mesurer d'abord sans rendu (`-nullrhi`, une seule vue `-VCGeneriqueVues=a`), ne sortir les images que de ce qui passe.

| | village | carte d'essai |
|---|---|---|
| chargement de la carte | 7,8 s (moteur prêt en 27 s, puis 30 s d'attente) | 3,9 s (3 s d'attente) |
| 3 corps × 3 objets, mesures seules | impossible sans les images : environ 10 min | environ 40 s |
| 3 corps × 3 objets × 3 vues, images | environ 10 min | environ 3 min |

## Les trois couches

1. **La fiche de l'objet** (`data/anim_generique/objets.json`) : sa famille de prise, les points des mains et d'assise, son poids, ses actions, qui peut.
2. **La bibliothèque de gestes par famille** (`familles.json`) : pour chaque action, un clip fait sur le corps de référence et les instants utiles
   (contact, lever, poser, lâcher, assis). Un objet peut remplacer un geste de sa famille par le sien (`gestes`).
3. **Le jeu, à l'exécution** (`VCGenerique.cpp`, greffon VCInteractions) :
   - il place le personnage devant l'objet comme le corps de référence devant le sien, à sa taille ;
   - il reporte le geste sur ce corps (`UVCGesteAnim` ; Camille et Rémy passent par leur chaîne habituelle) ;
   - il colle les mains aux prises (`VCBras`) : coude en charnière, poignet borné par `data/anim/limites.json` (lu, jamais modifié), le coude
     pivote (40° au plus) et une poignée roule (50° au plus) pour soulager le poignet ;
   - il donne aux doigts la forme de la prise (`repos`, `poing`, `anse`, `plat`, `boule`, `pince`) ;
   - un corps trop court fléchit et se penche un peu plus ; un objet porté ne sort pas de la portée des bras ;
   - en marchant ou en courant, les bras qui tiennent gardent leur place par rapport au corps, le reste marche ;
   - il tient compte de l'épaisseur du corps (ci-dessous) ;
   - avant de marcher, il contourne les objets posés (graphe des coins de leurs emprises) ;
   - assis, les mains se posent sur les cuisses **de ce corps-là**.

Le corps de référence est le personnage des gestes du village (`SK_Female_Adult_01`, os `objet` pour la trajectoire de l'objet). Les clips utilisés
sont ceux de `blender/objets_gestes.py`, tels quels.

## Épaisseur du corps (`VCCorps`)

Un passant au ventre plus fort que le corps de référence prenait la caisse « dans » lui (jusqu'à 16 cm) et passait la jambe dans le seau (15 cm).
La correction ne contient aucun réglage par personnage :

- les points de la peau (et des vêtements à os qui suivent le corps) sont lus sur le maillage, puis posés sur la pose affichée ; ceux des bras et
  des mains, qui tiennent, ne comptent pas ;
- chaque objet a un **volume plein** tiré de son maillage : une boîte (un cylindre pour un objet rond) ; pour un siège, assise, dossier et pieds ;
- **à deux mains**, l'objet porté est poussé devant le corps, et relevé (12 cm au plus) si cela évite de le pousser loin ; **à une main**, il est
  écarté sur le côté, en comptant les jambes 35 cm devant et derrière (le balancement de la marche), 30 cm au plus ;
- si l'écart met la prise hors de portée, l'objet remonte (25 cm au plus) au lieu de laisser la main lâcher ;
- un corps plus avancé que celui du geste (ventre, hanches, cuisses, mesurés au repos) prend l'objet d'un peu plus loin ;
- assis, le corps est soulevé de ce qui entrerait dans l'assise, au-delà de 3 cm de chair qui s'écrase.

Les points sont lus sur les données d'éditeur du maillage : pour un jeu empaqueté, il faudra garder ce nuage (quelques milliers de points par
corps) dans un actif. Les vêtements simulés (robe de tissu Chaos) ne sont ni pris en compte ni mesurés.

## Format des fiches

Repère des points : celui du maillage Unreal, en **cm** (x devant, y à droite, z en haut).

### Objet (`objets.json`)

| Clé | Rôle |
|---|---|
| `famille` | `caisse`, `anse`, `siege` |
| `maillage`, `parties`, `echelle` | maillage ; maillages fixes posés avec lui (`{"maillage": …, "p": [x, y, z]}`, leur origine à leur pivot) ; taille |
| `origine` | (objet de référence d'une famille) place de l'os `objet` du geste dans le maillage |
| `prises` | `droite`, `gauche`, autres points : `p`, `forme`, `piece` (pièce mobile que la main suit) |
| `pieces` | pièce mobile : `maillage`, `pivot`, `axe`, `angle`, `temps` (début et fin pendant le geste, s) |
| `assise` | point où l'on s'assied ; le devant du siège est +x |
| `rond` | la prise peut s'aborder de deux côtés opposés (anse) |
| `poids_kg` | au-delà de 10 kg on marche plus lentement |
| `actions` | ce qu'on peut en faire |
| `qui` | `adulte`, `enfant` : qui a le droit (les armes : `["adulte"]`) |
| `gestes` | `{"action": "clip"}` : geste propre à cet objet |

### Famille (`familles.json`)

`mains` (celles qui tiennent), `objet_reference`, `allure` (`course` autorise à courir), et par action : `clip`, `contact` (les mains touchent),
`leve` (l'objet quitte sa place), `pose` (il se pose), `lache`, `assis`, `debout`, `boucle`, et pour une action à une main `main`, `point`, `piece`.

## Ajouter un objet

- **D'une famille existante** : une fiche dans `objets.json` (maillage, points, qui, actions). Rien d'autre.
- **Avec un geste à lui** : le faire sur le corps de référence, l'ajouter sous `gestes`.
- **D'une nouvelle famille** : un geste par action sur le corps de référence (`blender/objets_gestes.py`), une entrée dans `familles.json` avec ses
  instants, et l'objet de référence.
- Vérifier : une entrée dans `objets` et `plans` de `essai.json`, puis les images d'essai (au moins deux angles) et `mains.txt`.

## Ajouter un personnage

Rien à produire. Un passant : son maillage et ses clips de marche dans `essai.json` (`passants`). Le corps doit avoir les noms d'os du mannequin
(MetaHuman) ou Bip01 (Rocketbox).

## Brancher une arme (session « Armes »)

`data/anim_generique/format_armes.json` montre comment décrire la carabine à levier ; **il n'est pas chargé par le jeu**. Valeurs :
`data/armes/referentiel.json`, entrée `carabine_levier`.

| Exigence | Dans le format | Ce qu'il reste à écrire |
|---|---|---|
| deux mains, adultes seuls | `mains`, `qui: ["adulte"]` | rien : déjà appliqué |
| maillage à os (levier, culasse, chien, détente) | `squelettique`, `prises.*.os` | charger un maillage à os ; dans `Bras()`, prendre le repère de l'os au lieu de la racine (même calcul que `SurPiece`) |
| la main droite tourne avec le levier | `prises.droite.os = "levier"` | idem ; jouer le clip `rearmer` de l'arme sur l'événement |
| la gauche tient le fût, roule autour | `forme: "poing"`, `roulis_libre` | déjà : une forme `poing` ou `anse` roule de 50° autour de l'axe auriculaire-index, et le coude pivote de 40° |
| visée : œil sur la ligne hausse-guidon | `visee.arriere`, `avant`, `oeil`, `recul_oeil` | placer l'arme pour que la ligne passe par l'œil de **ce** corps vers la cible, crosse sur `epaule.appui`, pencher la tête (`UVCGesteAnim::G.RoulisTete`), puis les mains par `VCBras` |
| réarmement, tir : clips et sons | `evenements`, `clips_objet` | liste d'événements par action |
| chargement cartouche par cartouche | `sequence` : `entree`, `boucle`, `sortie` | enchaînement d'états : la boucle se répète tant que le magasin n'est pas plein |

Il n'y a pas non plus encore de gestes d'arme sur le corps de référence : les gestes actuels des armes (`blender/armes_gestes.py`) restent ceux du
jeu.

## Mesures (27/12, caisse, seau, chaise)

**Mains à la prise** : médiane 0 cm, 95 % sous 1 cm, au pire 2,5 cm (passant), 1,0 (Camille), 2,3 (Rémy).

**Corps dans l'objet** (tronc et jambes), au pire en cm sur toutes les images calculées, avant → après la prise en compte de l'épaisseur :

| | caisse | seau | chaise |
|---|---|---|---|
| passant | 16 → 4 | 13 → 4 | 4 → 4 |
| Camille | 16 → 2 | 8 → 1 | 3 → 3 |
| Rémy | 16 → 7 | 16 → 6 | 4 → 4 |

En portant et en marchant : au pire 2 cm. Les pointes qui restent : la jambe qui touche l'objet encore au sol pendant 0,4 s en s'accroupissant
(Rémy) ; sur la chaise, 3 à 4 cm de chair écrasée, voulus. Les **avant-bras** entrent encore jusqu'à 10 cm dans le volume de la caisse (ils la
serrent). La mesure se fait une fois l'objet placé pour l'image (prise avant, elle ajoutait jusqu'à 16 cm d'écart qui n'existait pas à l'écran).

Images : `out/anim_generique/essai.png` (au village), `out/anim_generique/avant_apres_traversees.png` (gros plans avant / après).

**Poignets** (`tools/poignets_jeu.py`) : pli au pire 70° (la borne), pronation au pire 80 à 87° (borne 90).

**Coût** (processeur, jeu lancé depuis l'éditeur, par personnage occupé à un geste et par image) : report 0,04 ms ; mains 0,26 ms (passant ; non
mesuré pour Camille et Rémy, dont les mains passent par leur graphe d'animation) ; épaisseur 0,2 ms (passant) à 0,45 ms (Camille), seulement quand
il tient ou s'assied. Graphique, au village en 2560×1440 (`perf.py`, un point de vue, 6 objets et un passant) : 16,2 ms sans, 16,4 ms avec, soit
dans le bruit de la mesure.

## Le jeu actuel n'a pas bougé

`VCBras` et `VCGesteAnim`, communs aux objets du village, ont été retouchés pour ce système (le calcul des bras est passé tel quel dans
`FVCBrasSolveur`). Vérifié le 27/12, système éteint : images d'essai des objets du village (`-VCObjetsEssai`, `out/anim_generique/regression`)
identiques à la référence des poignets ; sur 390 angles comparés à la dernière passe validée, 379 à moins de 1°, 10 à moins de 5°, 1 à 6°.

## Comparaison avec la voie native d'Unreal 5.9

`-VCGeneriqueNatif=1` : le report et l'IK des bras sont faits par l'IK Retargeter à l'exécution (IK allumée aux deux endroits, sur des **copies** des
actifs, `unreal/scripts/generique_natif.py` → `/Game/Essais/AnimGenerique`). `=2` : en plus, une IK Rig (IK corps entier) aux prises.
Images côte à côte : `out/anim_generique/comparaison.png`.

| Mains à la prise, médiane en cm | maison | natif `=1` | natif `=2` |
|---|---|---|---|
| passant : caisse, seau, chaise | 0 | 33, 16, 23 | 5, 5, 8 |
| Camille | 0 | 48, 24, 47 | 1, 1, 15 |
| Rémy | 0 | 47, 28, 58 | 1, 1, 15 |

- **Passants (Rocketbox)** : les gestes sont bons à l'œil, presque identiques à la voie maison. Il a fallu écrire les IK Rigs par script (la
  génération automatique ne reconnaît pas ce squelette), contourner deux défauts (les squelettes Rocketbox ont une échelle 100 à la racine que le
  retargeter d'Unreal ignore à l'exécution ; l'opération « Root Motion » ajoutée par défaut envoie le bassin à l'origine).
- **Camille et Rémy** : la marche et le portage sont bons, les **gestes sont cassés** (accroupi plié en deux la tête en bas, pas assis sur la
  chaise ; pli des poignets jusqu'à 170°). Cause non trouvée : le défaut reste avec le reciblage du jeu sans IK des bras, il est donc dans
  l'étape corps de référence → mannequin (`RTG_VC_mannequin`), dont le bassin descend pourtant à la bonne hauteur. Les mesures « natif » de ces
  deux-là ne valent donc pas pour les gestes.
- **Deux actifs suffisent-ils ?** Oui en principe, un par famille de squelettes : la passante avec l'actif du passant donne les mêmes résultats à
  1-2 cm près. Les trois Rocketbox essayés ont pourtant trois actifs `Skeleton` distincts, aux mêmes noms d'os.
- **Poignets** : Unreal ne les borne pas ; chez le passant ils restent dans les mêmes valeurs que la voie maison (pli 77°, pronation 79°).
- **Code évité** : le solveur des bras (`VCBras`, environ 200 lignes) et le report des passants (environ 150 lignes de `VCGesteAnim`), contre
  `VCNatif` (environ 100 lignes) et le script des actifs. Restent à écrire dans les deux cas : fiches, placement du corps, prises, forme des doigts,
  épaisseur, contournement, poser et lâcher.
- **Motion Warping** remplacerait le glissé qui met le personnage en place (il faudrait des montages avec des fenêtres de recalage) ;
  **Smart Objects** la réservation d'un objet par un passant (utile si toute la foule s'en sert) ; **Chooser** le choix du clip par famille (inutile
  à trois familles). Aucun ne traite les mains ni les traversées.

**Recommandation** : garder la voie maison pour ce système. Elle marche sur les trois corps, borne les poignets et n'a pas d'actif à tenir par
personnage. Revoir la voie native si l'on a beaucoup de squelettes différents (animaux, personnages achetés) : c'est là que le retargeter fait
gagner le plus. Incertain : la cause des gestes cassés sur Camille et Rémy (un réglage d'actif suffit peut-être), et la tenue des deux
contournements d'une version d'Unreal à l'autre.

## Ce qui ne marche pas encore

- Vêtements simulés (robe de Camille) : ils traversent le seau à l'accroupi, touchent la caisse et se trouent sur la chaise ; non mesuré.
- Avant-bras jusqu'à 10 cm dans la caisse ; jambes jusqu'à 7 cm dans l'objet encore au sol en s'accroupissant.
- Jeu empaqueté : `VCCorps` lit des données d'éditeur du maillage (nuage de points à enregistrer dans un actif).
- Non joué au clavier (essais automatiques seulement) ; coût graphique mesuré à un seul point de vue.
- Armes : format prévu, rien de chargé ni de fait.

## Choix techniques, et ce qui n'a pas été pris

- **IK Retargeter** : essayé pour la comparaison (ci-dessus), non retenu dans le jeu.
- **Control Rig** : non utilisé, `VCBras` est analytique et léger.
- **UAF** (expérimental) : écarté.
