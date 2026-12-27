# Tester les animations vite et bien

Demandé par l'utilisateur le 27/12/2026. Règle : **du moins cher au plus cher**, et on ne passe à l'étape suivante que si la précédente passe.
**On n'itère pas dans un décor complet** (village, ville) : il coûte une minute par lancement et cache les défauts.

## L'ordre

1. **Les chiffres, sans rien afficher.** Contrôle des articulations, des traversées et du sol :
   `python tools/controle_animations.py <groupe>` (`docs/ANIMATIONS_GARDE_FOUS.md`). Essai à blanc d'une correction :
   `blender -b --factory-startup -P blender/naturel.py -- --rapport r.json fichiers.glb`.
2. **Le dessin du geste dans Blender**, sans interface : `--planche` (une image par geste), `--film 8` (suite d'images, deux angles).
   Ils rejouent le geste sans la correction : juger le résultat final sur le GLB exporté.
3. **Unreal dans une carte d'essai presque vide** (`/Game/Essais`) : un sol, une lumière, les objets et les
   personnages, rien d'autre. Plusieurs cas par lancement. Mesurer d'abord (mains sur les prises, angles, pénétration en cm), ne sortir les
   images que pour ce qui passe la mesure.
4. **Contrôle final, une seule fois**, dans le décor réel : pente du sol, lumière, voisinage ; les gestes existants ne sont pas dégradés ;
   coût avec `unreal/scripts/perf.py`.
5. **L'utilisateur juge en jeu.** Aucune mesure ne remplace ce regard.

## Ce qu'il faut regarder

- **De profil, pas seulement de face.** Le ventre dans la caisse et la jambe dans le seau (27/12) ne se voyaient pas de face.
- **Deux angles et un gros plan des mains**, à chaque passe.
- **En mouvement** : suite d'images à la vraie cadence. Des images prises de loin en loin montrent les poses, pas les à-coups ni les glissades.
- **Le geste entier** : approche, prise, levée, marche, pose, lâcher, et le retour au repos. Pas seulement la tenue.
- **Plusieurs corps** : Camille, Rémy et un passant. **Pas de tests sur des silhouettes extrêmes** (décision de l'utilisateur, 27/12/2026).
- **En jeu aussi, toujours.** Les poignets étaient bons dans les fichiers et tordus en jeu (retouche d'`ABP_Camille`, 27/12).

## Gagner du temps

- Grouper les changements avant de recompiler le C++ : c'est la compilation puis le lancement qui coûtent.
- Un seul réglage à la fois par mesure, sinon on ne sait pas lequel a agi.
- Garder les images et les mesures de chaque passe (règle des 4 passes, `CLAUDE.md`) : comparer avec la précédente avant de regarder le détail.
- Une seule session Unreal sur `unreal/VieuxCarre` : prendre les deux verrous de `out/verrous/`, les rendre à la fin.

Repère mesuré le 27/12, au village : moteur 27 s (dont 8 s de carte) puis 30 s d'attente fixe, première image vers 60 s à chaque lancement.
Sur la carte d'essai (mesures de l'agent, 27/12) : carte chargée en 3,9 s au lieu de 7,8 s ; surtout, 3 corps × 3 objets mesurés en 40 s
environ sans rendu (avant : environ 3 min par corps avec images au village) ; images des 3 corps en 3 min environ.

## Commandes d'images en jeu

| Sujet | Option (jeu lancé avec `-game`) | Détails |
|---|---|---|
| Objets du village | `-VCObjetsEssai=<dossier> [-VCObjetsSeules=motif]` | `docs/GESTES.md` |
| Bêtes | `-VCFauneEssai=<dossier> [-VCFauneSeules=motif]` | `docs/ANIMAUX.md` |
| Système générique (à l'essai) | `-VCGeneriqueEssai=<dossier> -VCGeneriquePerso=<p>` | `docs/ANIMATIONS_GENERIQUES.md` |
