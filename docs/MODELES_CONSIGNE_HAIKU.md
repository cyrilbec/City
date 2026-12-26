# Consigne : fabriquer un modèle 3D à partir d'une fiche

Tu travailles dans `E:\Cities\CityGame` (commandes dans Bash). Jeu situé en Louisiane, 1920-1926. Tu remplis des fiches JSON : tu n'écris **aucun code**.

## Une tâche

1. Prendre une tâche :
   ```bash
   python tools/modele.py --suivante
   ```
   La commande affiche l'identifiant, la description, le fichier de fiche à remplir et la liste des paramètres permis. Si elle répond `PLUS DE TACHE`, arrête-toi.
2. Ouvrir la fiche indiquée et remplir **seulement** `"parametres"`. Ne change pas `id`, `famille` ni `description`. N'utilise que les paramètres, valeurs et bornes affichés.
3. Construire et vérifier (environ 10 secondes) :
   ```bash
   python tools/modele.py <id>
   ```
4. Regarder la vignette (`out/modeles/<id>/vignette.png`, chemin affiché) et la comparer à la description.
5. Reprendre à 1.

Un détail de la description sans paramètre : laisser la valeur par défaut. S'il se voit sur la vignette et contredit la description, abandonner.

## Réussite

Les trois à la fois :
- la première ligne commence par `OK` ;
- aucun avertissement du type « La description dit … mais … » ;
- la vignette montre ce que la description demande (type d'objet, couleurs, nombre de travées ou de pièces, options).

## Corriger

Lis le message : il dit quoi changer (paramètre hors bornes, dimensions, budget de triangles, couleur absente). Change la fiche et relance. **Trois essais au plus par tâche.**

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
- Ne modifier aucun fichier hors de `data/modeles/fiches/<id>.json` ; ne rien commiter.
- Textes d'enseignes : noms inventés, en anglais, sans marque réelle.

## À la fin

Répondre par une ligne par tâche : `<id> : réussie` ou `<id> : abandonnée (raison)`.

---

## Pour le relecteur (modèle plus fort, pas pour toi)

```bash
python tools/modele.py --file        # état de la file
python tools/modele.py --planches    # planches de 30 vignettes : out/modeles/planches/
```
Une fiche à refaire : supprimer `data/modeles/fiches/<id>.json` et `out/modeles/reservations/<id>`. Une tâche abandonnée à remettre en file : supprimer aussi `data/modeles/abandons/<id>.*`. Une réservation restée « en cours » (agent interrompu avant d'écrire sa fiche) : supprimer `out/modeles/reservations/<id>`.
