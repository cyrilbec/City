# Règles et personnages des histoires

La page à lire avant d'écrire ; format des données : `docs/HISTOIRES.md`, outils : `docs/OUTILS_HISTOIRES.md`.

## Ton et construction

- **Roman noir du Sud, pour adultes** : meurtre, chantage, adultère, drogue, dettes, trahisons ; personnages ambigus, un peu d'humour noir, fins qui laissent des traces.
- **Plusieurs choix, aucun n'est bon** : tous moralement condamnables, et **ne rien faire l'est aussi** (choix à temps : `temps` + `sinon`). Au moins trois fins.
- **25 à 40 minutes, 4 à 6 actes** : le genre change d'un acte à l'autre (enquête, infiltration, poursuite, dialogue, scène regardée), transitions filmées, au moins un retournement par acte.
- **Images difficiles à soutenir**, chacune avec sa version retenue (`sobre`, `"images": "dures"` / `"sobres"`).
- Résumé validé par l'utilisateur **avant** d'écrire les dialogues ; une histoire à la fois, qui ne répète ni un lieu ni un ressort déjà pris.

## Limites

- **Aucun enfant mêlé** à l'intrigue. **Ni violence sexuelle, ni nudité** (le sexe reste suggéré).
- **Aucune arme montrée ni modélisée** : la violence reste hors champ (`noir`, sons), on en voit les conséquences. Personne ne se bat : repéré, on est raccompagné.
- **Personnages inventés** : noms créoles ou cadiens ; aucune personne réelle, aucune famille de musiciens connue. Katrina avec respect ; rite vaudou digne.

## Voix jouées

- Qwen3-TTS **VoiceDesign** : la voix vient de `voix_en` (description en anglais) et la prise de `jeu_tts` (jeu détaillé en anglais), avec la **même `graine`** par personnage. `jeu` (français) sur chaque réplique.
- Hauteur médiane contrôlée par `tools/generer_voix.py` : **homme 70 à 145 Hz, femme 160 à 270 Hz**. Pour un homme, ne demander ni rire, ni sifflement, ni voix qui monte.
- Commande : `bash tools/histoires/voix.sh <id>` (ou la fabrique). `voix/prises.json` : `conforme` faux = prise à réécouter.
- Jamais la voix d'une personne réelle.

## Voix du narrateur

Graine 7 (84 à 87 Hz mesurés), `voix_en` : « A fifty year old storyteller, speaking French with a soft New Orleans accent. Low, calm, intimate male voice, close to the microphone, unhurried. »

Personnage appelé à revenir : noter ici sa graine et son `voix_en` complet, à reprendre à l'identique.

## Voix d'une nouvelle histoire

Graine libre et identifiant neuf (chercher d'abord dans `unreal/VieuxCarre/Data/histoires/*/histoire.json`). Voix validée à l'écoute et personnage appelé à revenir : la noter ci-dessus.
La série principale (« Ceux qui restent ») a ses propres voix dans `tools/generer_voix.py` (`PERSONNAGES`).
