# Ajouter du réalisme

## Où intervenir

- **Objet de rue** : une fonction qui renvoie un `MeshBuf`, déclarée dans `modules_for` du fichier concerné (souvent via son dictionnaire `BUILD`), puis placée dans `street.py` avec `self.put(...)`, qui évite les chevauchements et garde 6,5 m libres devant les caméras.
- **Élément de façade** : `buildings.py` (`facade`, `ground_floor`, `entrance`, `gallery`, `roof`).
- **Matériau** : version calculée dans `materials.make_all`, version photo du même nom dans `photo.apply_materials`, qui la remplace. Un matériau qui n'utilise pas d'UV s'ajoute à `NO_UV` dans `meshbuf.py`.
- **Modèle Poly Haven** : nom dans `MODELS` de `tools/assets.py`, puis entrée dans `MODELS` de `photo.py` ; effacer `assets/modeles.blend` pour qu'il soit refait.
- **Passants** : personnages dans `PEOPLE` et mouvements dans `MOVES` (`tools/assets.py`) ; poses, accessoires, morphologie et teints dans `people.py` ; effacer `assets/passants.blend` pour le refaire (quelques minutes).
- **Vue** : `shots` dans `build_city.py`, et son nom dans `JOUR` ou `NUIT` de `generate.py`.
- **Monument** : fonction ajoutée à `BUILD` dans `landmarks.py`, type cité dans `landmarks` de la fiche.
- **Bâtiment repère sur un angle d'îlot** : `napoleon_house` (`blender/napoleon.py`, parcelle réservée par `cityforge/generator.py`, clés dans LISEZMOI). Vue : `--shots napoleon` ; façades de l'état patiné (photo fournie par l'utilisateur, hors dépôt), `etat: recent` en variante.

Les clés de la fiche et leurs valeurs par défaut sont commentées en tête de `cityforge/config.py`.

## Leçons apprises

- Rendu : AgX « Medium High Contrast », balance des blancs à 7400 K de jour seulement. L'exposition est réglée vue par vue dans `shots`.
- Flaques : trop nettes, elles font faux. Régler `pools` et la rugosité dans `photo.wet_ground`.
- Répétitions visibles (néon, passant, enseigne) : le code évite déjà les voisins identiques, garder ce principe.
- Déchets et feuilles : concentrés dans les caniveaux et autour des poubelles, pas répartis uniformément.
- Fenêtres la nuit : allumées selon `rnd`. Les monuments, hors copies, ont `rnd` = 0 et restent toujours allumés.
- La cathédrale et la statue sont calées sur des photos : toute retouche se compare aux vues `photo` et `statue`, cadrées comme elles.

- Salissures (`salissures.py`) : une tache à −20 % disparaît sur les murs photo ; dosage dans les constantes en tête du fichier et la liste de propreté de `Dirt.facade`. Le nœud « Is Shadow Ray » ne sert pas à cacher l'ombre des plaques (il renvoie 1 à la caméra dans la scène complète) : objet par îlot avec `visible_shadow = False`.
- Palettes (`cityforge/styles.json`) : changer la longueur d'une liste décale tout le tirage du plan, donc toute la ville.
- Tableaux des peintres : matériau `toile` (`toilev` en vitrine), sujet tiré de la couleur du maillage et de `rnd`.

## Limites actuelles

- 53 personnages Rocketbox : figés dans les rendus Cycles, animés dans l'aperçu (`--apercu-vie`) et à l'export (`tools/export_passants.py`). Tenues haut/bas teintées au hasard : couleurs parfois étranges sur les robes.
- Pas d'intérieurs à visiter, sauf la cathédrale (voir plus bas). Fenêtres et vitrines : pièce calculée derrière la vitre (« interior mapping », `materials.room` et `vitrage`) ; `pane()` écrit largeur, hauteur et hauteur au sol de la vitre dans `Col`.
- Les trois autres villes ont reçu moins de soin que le Vieux Carré.
- Voitures calculées : encore « jouet » de face. Pas de salissures ni de végétation sur la cathédrale. Café du Monde schématique, pas de train sur la voie de la berge.

## Intérieur de la cathédrale

Modélisé à part dans `references/cathedrale_st_louis/` : cotes dans `plan_modelisation.json` et `.md`, modèle dans `modele/`. Les photos de ce dossier ne servent que de référence : ne pas les intégrer.

Raccord à la ville : `blender/interieur.py`, appelé par `landmarks.cathedral_group` (Vieux Carré seulement). Il exécute `modele/build_coque.py` (rien n'est recopié), place la coque au seuil et la rogne par booléens à l'enveloppe de la ville (murs, pans et croupe, avant-corps sous son toit plat à 19,8 m, travées latérales à d = 0,85, tours d'angle, clocher). Collection `Interieur_cathedrale` ; trois lampes aux lustres du plan. Sans `references/`, la nef reste vide.
- Porte principale ouverte (`portal(..., ouvert=True)`), trois marches et seuil, revers de la façade côté nef (`cathedral.entree`).
- Le mur d'entrée du plan (hypothèse) est retiré ; le plafond de la tribune descend sous le toit plat de l'avant-corps et un tympan ferme l'arc de tête au-dessus (`interieur.accorder`).
- La croupe et le toit plat de l'avant-corps ne traversent plus la tribune : parties invisibles de l'extérieur, retirées.
- Restent visibles de l'intérieur : les murs de retour de l'avant-corps (x = ±6,7, de la façade à y = 6) entre la nef et les bas-côtés sous la tribune, les pans des tours d'angle au bout des bas-côtés.

**Décision de l'utilisateur : nef de 62 m, voûte à 22 m.** La ville s'y est adaptée (`nave` et ses constantes dans `blender/cathedral.py`) :
- Raccord : origine de l'intérieur à y = 0,5 et z = 0,5 dans le repère de la façade. Face extérieure du chevet à 63,1 m, murs à ±12,8 m.
- Toit : corniche à 13,2 m, faîtage à 25 m. Une croupe derrière la façade le cache depuis la vue `photo`, calée sur photographie. Ne pas monter davantage : à 26,6 m, il se voit.
- Place disponible sous le toit, en cotes intérieures : 18,2 m de haut à x = 7 m, 18,8 m à x = 6,4 m.
- Fenêtres latérales au milieu des travées : vitraux bas comme dans le JSON ; fenêtres des galeries (7,4 à 10,8 m intérieurs) inventées côté ville, à reprendre à l'intérieur.
- Les fenêtres hautes de l'intérieur (14,3 à 16,7 m) donnent sous le toit : à éclairer artificiellement.

La vue `chevet` de `build_city.py` sert à contrôler cette partie ; `entree` (de la porte vers la nef) et `orgue` (la tribune depuis la nef) montrent l'intérieur.

## Image finale (`optique.py`)

- La brume est une passe AOV « brume » écrite par les matériaux. Les passes Depth et Mist mêlent ciel et bâti sur les contours : liserés blancs et points clairs la nuit.
- Ne jamais ajouter de nœud AOV à un matériau lumineux dont `emission_sampling` est actif : Cycles plante sur la carte graphique.
- `CompositorNodeLensdist` divise la netteté par deux : ni distorsion ni aberration.
- Rendre les vues de jour et de nuit dans deux appels séparés : l'éclairage du soir est posé à la construction.
