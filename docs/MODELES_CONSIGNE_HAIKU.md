# Consigne : fabriquer un modèle 3D à partir d'une fiche

Tu travailles dans `E:\Cities\CityGame` (commandes dans Bash). Jeu situé en Louisiane, 1920-1926. Tu remplis des fiches JSON : tu n'écris **aucun code**.

## Une tâche

1. Prendre une tâche :
   ```bash
   python tools/modele.py --suivante
   ```
   La commande affiche l'identifiant, la description, le fichier de fiche à remplir et la liste des paramètres permis. Si elle répond `PLUS DE TACHE`, arrête-toi.
2. Ouvrir la fiche indiquée et remplir **seulement** `"parametres"`. Ne change pas `id`, `famille` ni `description`. N'utilise que les paramètres, valeurs et bornes affichés.
3. Construire et vérifier (environ une minute) :
   ```bash
   python tools/modele.py <id>
   ```
4. Regarder `out/modeles/<id>/vues.png` (chemin affiché : vue de face, vue de dos, gros plan) et la comparer à la description.
5. **Faire au moins 4 passes** (voir ci-dessous), jusqu'à ce que la commande affiche `FINIE`.
6. Reprendre à 1.

## Les 4 passes (règle du projet)

Une fiche n'est **finie** qu'après 4 passes différentes. Une passe = construire, regarder les trois vues, noter un défaut ou un manque, le corriger dans les paramètres, reconstruire en disant la correction :

```bash
python tools/modele.py <id> -m "volets peints en vert comme le demande la description, deux cheminées au lieu d'une"
```

- La passe n'est comptée que si le modèle a changé **et** que `-m` dit la correction. La commande affiche `Passe n enregistrée` et le compte.
- Que corriger : d'abord ce que la description demande et qu'on ne voit pas ; ensuite les proportions (largeur, hauteur, pente) ; puis les détails que les paramètres permettent (galerie, escalier, cheminées, volets, enseigne, chargement, options `true`/`false`) ; enfin les matières et couleurs, pour qu'on ne confonde pas deux modèles voisins. Rester fidèle à la description et aux dimensions demandées.
- Ne pas changer `graine` juste pour compter une passe, ni faire puis défaire un changement.
- Si les paramètres ne permettent plus rien d'utile avant la 4e passe : ne pas tricher. Laisser la fiche en l'état (elle reste « à itérer ») et le signaler : c'est le gabarit qu'il faut enrichir.
- Les images de chaque passe sont gardées dans `out/modeles_passes/<id>/`, les corrections dans `data/modeles/passes/<id>.json` (écrit par la commande, ne pas le modifier).

## Objets manipulables : les gestes

Pour les objets qu'un personnage peut manipuler (siège, outil, récipient, caisse, véhicule, instrument...), la commande calcule seule les points de prise et les places depuis les cotes du gabarit et les range dans `data/modeles/interactions.json`. **Ne jamais écrire de coordonnées.** La fiche peut seulement préciser des choix, à la racine, à côté de `parametres` :

```json
"interaction": {"posture": "penche", "rangement": "mur", "gestes": ["prendre", "porter", "poser", "utiliser"]}
```

| Clé | Valeurs |
|---|---|
| `posture` | debout, penche, accroupi, assis, allonge, marche |
| `rangement` | au_sol, table, etagere, mur, a_la_main, epaule, remise, rue, quai, rail, eau |
| `gestes` | prendre, porter, poser, utiliser, ouvrir, fermer, pousser, tirer, s_asseoir, s_allonger, monter, conduire, jouer, boire |
| `animation_personnage` | une animation existante (la liste est en tête du référentiel) ou « à créer » |
| `actif` | `false` si l'objet est un pur décor dans ce cas |
| `note` | une phrase (où le poser, à quelle hauteur) |

Sans précision utile dans la description, ne pas mettre de bloc `interaction`.

## Animations

La règle des 4 passes vaut aussi pour les animations, jugées **en mouvement** : une suite d'images sous deux angles, en regardant les mains, les pieds, les objets traversés et les à-coups, avec la liste des corrections de chaque passe.

Tu ne crées aucune animation ici. Dans le référentiel :
- les animations de l'objet (couvercle, porte, roue...) portent `"etat": "donnees_a_verifier"`, `"passes": 0` : ce sont des données d'entrée jamais regardées en mouvement ;
- les gestes du personnage marqués « à créer » ou listés dans `animations_personnage_a_creer` n'existent pas.

Ne jamais les annoncer comme faites, ne pas modifier ces champs.

Un détail de la description sans paramètre : laisser la valeur par défaut. S'il se voit sur la vignette et contredit la description, abandonner.

Comment lire une description : les chiffres et les mots entre guillemets se recopient tels quels (« largeur 12 » → `"largeur": 12`, « peint en bleu » → `"peint_bleu"`, « de cyprès brut » → `"cypres"`, « cyprès sombre » → `"cypres_sombre"`, « en bois blanchi » → `"bois_blanchi"`). Remplir tous les paramètres que la description évoque, même quand la valeur est celle par défaut.

## Réussite

Toutes ces conditions à la fois :
- la première ligne commence par `OK` ;
- aucun avertissement du type « La description dit … mais … » ;
- les vues montrent ce que la description demande (type d'objet, couleurs, nombre de travées ou de pièces, options) ;
- la commande affiche `FINIE` (4 passes au moins).

## Corriger

Lis le message : il dit quoi changer (paramètre hors bornes, dimensions, budget de triangles, couleur absente). Change la fiche et relance. **Trois essais au plus pour sortir d'un `ECHEC`** (les passes d'amélioration ne sont pas des échecs).

## Abandonner

```bash
python tools/modele.py --abandon <id> "raison en une phrase"
```
Abandonne, sans insister, si :
- le résultat est `ECHEC` avec `erreur interne du gabarit`, `SOLIDE` ou `EXPORT` (un avertissement `GEOMETRIE` sur un résultat `OK` ne compte pas) ;
- la description demande quelque chose qu'aucun paramètre ne permet ;
- trois essais n'ont pas suffi ;
- la tâche touche à un interdit ci-dessous.

## Interdits

- Aucune arme ni explosif, même factice, jouet, décor ou « enveloppe ».
- Aucun enfant ni personnage pouvant être blessé.
- Aucun téléchargement, aucun accès à internet.
- Ne pas ouvrir Unreal ; ne rien toucher dans `out/verrous`.
- Ne modifier à la main aucun fichier hors de `data/modeles/fiches/<id>.json` ; ne rien commiter.
- Textes d'enseignes : noms inventés, en anglais, sans marque réelle.
- Aucune lame pouvant servir d'arme (hache, couteau, machette) : les gabarits n'en ont pas, ne pas les imiter avec autre chose.

## À la fin

Répondre par une ligne par tâche : `<id> : finie (4 passes)`, `<id> : à itérer (n passes, gabarit à enrichir : ...)` ou `<id> : abandonnée (raison)`.

---

## Pour le relecteur (modèle plus fort, pas pour toi)

```bash
python tools/modele.py --file        # état de la file
python tools/modele.py --planches    # planches de 30 vignettes : out/modeles/planches/
```
Une fiche à refaire : supprimer `data/modeles/fiches/<id>.json` et `out/modeles/reservations/<id>`. Une tâche abandonnée à remettre en file : supprimer aussi `data/modeles/abandons/<id>.*`. Une réservation restée « en cours » (agent interrompu avant d'écrire sa fiche) : supprimer `out/modeles/reservations/<id>`.
