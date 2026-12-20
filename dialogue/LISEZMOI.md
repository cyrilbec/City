# Dialogues libres des personnages, hors ligne

Moteur en Rust, partagé par un prototype en console et par Unreal (`dialogue.dll`).
Aucun appel réseau : le texte vient d'un modèle de langage local, Mistral Nemo 12B (`modeles/Mistral-Nemo-Instruct-2407-Q4_K_M.gguf`, 7,48 Go, hors dépôt), calculé sur la carte graphique par llama.cpp déjà compilé pour Vulkan (`llama/b13512/`, hors dépôt, environ 8,3 Go de mémoire graphique). Sources dans `assets/CREDITS.md`.
Le modèle choisit les mots ; **le jeu garde les faits**.

## Principe

- `personnages/<id>.json` : la fiche d'un personnage écrit — `hippolyte`, `lucien` (le cocher et Praline), `wendell` (le trompettiste), `odile` (la libraire), `delery` (l'antiquaire), d'après `docs/HISTOIRE.md` (biographie, personnalité, façon de parler, exemples de répliques pour le ton et l'accent (sans rien de l'enquête), détails du quotidien sur lesquels improviser, ce qu'il ignore, ce qui change sa confiance).
- `src/passant.rs` : fiche d'un passant tirée au sort. Même graine (identifiant du passant), même personne. Le profil découle de son activité dans `vie.json` (`banc`, `chaise`, `regarder`, `porte`, `musicien`…) ou est imposé (`peintre`, `cocher`…). Les peintres de plus de 50 ans, et un quart des autres habitants âgés, se souviennent du « verrier français » (fait `verrier_francais`).
  Personnalité en couches, chacune tirée à part : caractère sur cinq axes (parole, chaleur, humour, curiosité, confiance ; chacun ajoute ce qui fait monter ou baisser sa confiance), deux moments de sa vie et sa famille, un souci du moment, deux opinions, un tic de langage, l'humeur. Chaque entrée est réservée à un public (habitants, touristes, étudiants) et à des âges : pas de Katrina pour un touriste, pas de veuf de 25 ans. Le texte est accordé au sexe (« Curieu[x|se] »).
  L'apparence du personnage de la foule s'impose (`Apparence` : sexe, âge, nom du personnage de `passants.json`, objets visibles) : `Police_Female_01` donne une policière, `Delivery_Male_01` un livreur, `Business_…` une tenue de bureau ; sans âge donné, l'âge apparent vient de `personnages/apparences.json` (estimé d'après les visages, aucun corps ne paraît plus de 70 ans). Les détails tirés au sort ne se voient pas (il fredonne, sort de la messe) ; ce qui se voit vient des objets (`lunettes`, `paille`, `sac_kraft`, `telephone`, `trompette`, `palette`…). Dans Unreal, `foule.py` pose ces informations en étiquettes sur chaque passant, avec `vc_graine`, identifiant stable tiré du corps et de sa place : replacer la foule ne lui fait rien oublier (voir `docs/UNREAL.md`, « Étiquettes pour le dialogue »).
- **Une vie à soi** : `journee` (créneaux horaires, `presse`, `jours` pour un jour de la semaine seulement : Hippolyte ouvre l'église à 6 h 30, boit son café à 16 h porte fermée, est de repos le mardi), `jours` (ce qui lui arrive tel jour de jeu, 1 = lundi : Hippolyte astique les chandeliers mercredi, le toit fuit jeudi), `envies` (ce qu'il veut en ce moment). Le moteur dit au modèle ce qu'il fait à cette heure, s'il est pressé (il abrège et prend congé), ce qui lui arrive aujourd'hui et depuis leur dernière rencontre ; la règle lui demande de poser des questions à son tour, de demander, de proposer. Chaque créneau nomme aussi un **lieu** (`lieu`, identifiant de `personnages/lieux.json` : `sacristie`, `grille_place`, `en_caleche`, `chez_soi`…) : le jeu sait ainsi qui placer et où (`vc_personnages_presents`, `src/lieux.rs`) ; `tools/lieux.py out/vieux_carre` calcule les coordonnées des ancres pour la ville (`out/vieux_carre/lieux.json`, repère de city.json et Unreal). Un test vérifie que les cinq personnages sont quelque part à toute heure des sept jours. Les passants les reçoivent tirés au sort à part (la suite des autres tirages ne bouge pas) : où va celui qui marche, 40 % des marcheurs pressés, le livreur toujours, une nouvelle un jour sur deux, une envie selon le métier.
- Les **faits** de l'enquête ont des conditions : des indices du joueur (ou des faits déjà révélés) et une confiance minimale. Une seule condition suffit ; un fait sans condition est toujours dicible. Le modèle ne reçoit **que les faits débloqués** ; pour les autres, seulement l'attitude à prendre (`quand_cache`).
- La réponse est imposée par une **grammaire** (GBNF de llama.cpp), recalculée à chaque réplique, dans cet ordre : comment le personnage prend la réplique de Camille (`touche_juste`, `aimable`, `ordinaire`, `insistant`, `blessant`), émotion, geste, texte, faits révélés (seuls les identifiants débloqués sont possibles), fin de conversation.
- **La confiance est calculée par le jeu**, pas par le modèle : +1, 0, 0, −1, −2 selon ce jugement, et au plus +2 par conversation (la flatterie ne suffit pas).
- **Répliques contrôlées** comme les souvenirs : une année (trois chiffres ou plus), un nom propre ou un mot de l'enquête (vitrail, verrier, registre, restauration…) absent de sa fiche, de ce qu'il peut dire et de la conversation fait refaire la réplique, puis ôter la phrase fautive (« … » s'il ne reste rien). Les noms propres des faits encore cachés (« Vasseur ») sont refusés partout, même en tête de phrase. Les noms du quartier et de la ville sont permis (`LIEUX_PERMIS`). Le personnage s'accorde à son sexe (« je suis fatigué »).
- La **mémoire** (`sauvegardes/<id>.json`, hors dépôt) sépare ce qui est sûr de ce qui est ressenti :
  - **constats** tenus par le moteur, vrais par construction : elle a dit son nom (avant, il ne le connaît pas : « Camille » dans sa réplique la fait refaire), elle a été blessante, a insisté après un refus, a su le toucher, chaque fois datés et comptés ;
  - **souvenirs** : à la fin de chaque conversation, deux phrases d'impression écrites par le modèle, **vérifiées** (un nom propre, un nombre ou un mot de l'enquête — cathédrale, vitrail, registre… — qui n'a pas été dit fait refaire le souvenir, puis ôter la phrase fautive), et au besoin une phrase de Camille gardée **mot pour mot** (contrôlée dans ses répliques) qu'il pourra lui ressortir ;
  - **portrait** : seules les 3 dernières rencontres restent en détail ; la plus vieille est fondue dans deux phrases (« ce que je sais d'elle »), vérifiées de même : la mémoire garde une taille fixe ;
  - les dates sont relatives au **jour de jeu** (`jour_de_jeu` de la situation) : « hier », « avant-hier », « il y a 3 jours (lundi) ».
- **Ragots** (`src/ragots.rs`, `sauvegardes/quartier.json`) : une conversation où Camille a été blessante, où elle a su plaire (+2), ou a posé au moins 4 questions fait un ragot, écrit par le moteur (« Hippolyte, le sacristain de la cathédrale, raconte qu'une Française… a été désagréable avec lui »). Il arrive le lendemain à ceux qui partagent un `cercle` avec celui qui le raconte (`cathedrale`, `place_jackson`, `voisinage`, `commerces`, `etudiants`, quartier d'origine), trois jours après chez un tiers des autres ; touristes exclus (pas de cercle). Il figure dans ses consignes (« Ce qu'on raconte dans le quartier ») et joue une fois sur sa confiance (−1 désagréable, +1 éloge). Chaque personnage ne répand chaque sorte de ragot qu'une fois. Fiche : `designation` (comment on parle de lui), `cercles`, `femme`.

Indices que Camille trouve elle-même : `copie_vitrail` (lundi 9 h 30), `motif_releve` (lundi 16 h), `registre_arrache` (mardi). Les autres conditions portent sur des **faits révélés par un autre personnage**, que le jeu inscrit au carnet et renvoie dans `indices` : la chaîne va de Hippolyte (`restauration_1996`, `nom_vasseur`) et Wendell (`photographe_galerie`, `photographe_rue_royale`) à Delery (`reconnait_motif`, `collectionneur`, `galerie_aveu`), Lucien (`verrier_conduit`, `trajet_vasseur`, `prenom_emile`, `papiers_odile`) et Odile (`papiers_rachetes`, `carnet_vasseur`). Le test `fiches_coherentes` vérifie que chaque indice existe et qu'aucun nom propre d'un fait caché n'apparaît dans ce que le modèle voit toujours (c'est ainsi qu'« Émile Vasseur » a été retiré de `ne_sait_pas` d'Hippolyte).

- **Devant une preuve** (fait débloqué par un indice), si la réplique de Camille touche à son sujet (un mot de son texte ou de ses indices) et qu'il se dérobe encore, la réplique est refaite avec l'aveu imposé.
- **Un secret révélé doit se lire** : un fait à conditions coché dans `revele` sans que la réplique le dise (un nombre du fait, ou deux de ses mots que Camille n'a pas dits) est redemandé en toutes lettres, à la première personne ; s'il manque encore, il n'est pas compté. Une réplique qui récite la fiche (huit mots de suite du fait, « Hippolyte lui ouvrait… ») est refaite avec ses mots.
- **Pressé** : à la deuxième réplique il part ; sans mot de congé, on en ajoute un (« Désolée, je dois filer. ») à la place d'une question finale.
- **La politesse ne blesse pas** : une réplique avec « pardon », « merci », « excusez »… et aucun mot dur n'est jamais jugée blessante.
- `VC_TRACE=1` : chaque génération brute sur la sortie d'erreur ; `essai --scenes 2,10` : ces scènes seulement.
- **Pressé** : une phrase à la première réplique ; à la deuxième, il prend congé et la conversation se termine (`fin`), sauf si Camille a touché juste. Un créneau peut porter une `attitude` (Hippolyte à l'heure du café : « C'est l'heure de mon café, icitte »).
- **Ce qu'il voit** : `Situation.camille` (« trempée par l'orage », « sa caisse à outils à la main ») ; les **aperçus** notés par le jeu (`vc_dialogue_apercevoir`, dans `quartier.json`, trois par personnage) : « Tu l'as aperçue sans lui parler (hier vers 11 h, place Jackson : elle photographiait la façade) », pendant trois jours ou jusqu'à leur prochaine conversation.
- **Connaissances** (`connaissances` : `qui`, `nom`, `avis`) : les personnages de l'histoire se connaissent et ont un avis les uns sur les autres ; les passants des cercles concernés en connaissent un ou deux de vue (rien de l'enquête). Section « Les gens que tu connais ».
- **Soucis qui évoluent** : le souci d'un passant avance en trois étapes, de deux jours en deux jours (la mère à l'hôpital va mieux, puis sort) ; les autres jours, une nouvelle une fois sur deux.

## Modèle local

`src/local.rs` ouvre `llama.dll` au démarrage (cherchée dans `VC_LLAMA`, sinon à côté du programme, sinon `llama/b13512/`) ; ses liaisons sont écrites d'après `llama/llama.h` de la même version : **changer de version de llama.cpp demande de relire ce fichier**.
Pour un autre modèle GGUF, il suffit de passer `--modele`. La variable `VC_LLAMA_JOURNAL` affiche les messages de llama.cpp.
Chaque réponse est tirée librement, puis le jeton seul est vérifié par la grammaire : environ 2 s par réponse (bien plus si la grammaire filtrait tout le vocabulaire). Qwen3.5-4B (3,4 Go) a été essayé puis supprimé le 19/12 : plus rapide, mais il juge mal Camille ; voir `docs/TODO.md` (D1). La première réponse après une mise à jour du pilote est plus lente (shaders Vulkan).

## Compiler

```bash
cd dialogue
cargo test
cargo build --release
```

## Essai joué d'avance

```bash
cargo run --release --bin essai     # 15 scènes : Hippolyte sans indice, avec la copie du vitrail, deux passants, deux habitants aux caractères opposés, mémoire et ragot sur deux jours, un livreur pressé, Hippolyte à l'heure du café, puis Wendell, Delery, Lucien et Odile à leur jour
```

Affiche chaque réponse, son attitude, les faits révélés, la confiance et le temps, puis le souvenir gardé. Les trois scènes de mémoire écrivent dans un dossier temporaire, effacé à la fin.

## Prototype en console

```bash
cargo run --release --bin console                       # Hippolyte, lundi 9 h 15, parvis
cargo run --release --bin console -- --fiche lucien --jour mercredi --jour-de-jeu 3 --heure "8 h 30" --indices restauration_1996
cargo run --release --bin console -- --heure "17 h" --lieu sacristie --indices copie_vitrail,motif_releve
cargo run --release --bin console -- --passant 1234 --activite banc --lieu "square Jackson"
cargo run --release --bin console -- --passant 77 --profil peintre --lieu "grille du square Jackson"
cargo run --release --bin console -- --passant 3 --apparence '{"personnage": "Police_Female_01", "age_min": 30}' --fiche-seule   # fiche seule, sans modèle
cargo run --release --bin console -- --gpu 0            # processeur seul
cargo run --release --bin console -- --neuf             # efface la mémoire du personnage
cargo run --release --bin console -- --jour mercredi --jour-de-jeu 3   # deux jours après la première rencontre
```

Pendant la conversation : `/indice X`, `/sans X`, `/jour J [N]` (nom et numéro du jour), `/heure H`, `/lieu L`, `/etat` (faits dicibles et cachés), `/fiche`, `/oubli`, `/fin`.

## Interface C pour Unreal

`target/release/dialogue.dll`, fonctions décrites dans `src/ffi.rs` :

| Fonction | Rôle |
|---|---|
| `vc_cerveau_charger(chemin_gguf, couches_gpu, &erreur)` / `vc_cerveau_liberer` | charge le modèle une fois pour toutes les conversations |
| `vc_dialogue_ouvrir(fiche_json, chemin_sauvegarde, &erreur)` | conversation avec un personnage écrit |
| `vc_dialogue_ouvrir_passant(graine, activite, profil, apparence, chemin_sauvegarde)` | conversation avec un passant tiré au sort ; `apparence` : JSON ou nul, `{"sexe": "F", "personnage": "Business_Female_01", "objets": ["lunettes", "sac_kraft"]}` (`age_min`, `age_max` facultatifs) |
| `vc_dialogue_fiche(conv)` | nom, âge, rôle… pour l'affichage |
| `vc_dialogue_dire(cerveau, conv, situation_json, replique)` | réplique de Camille → `{"ok": true, "tour": {...}}` |
| `vc_dialogue_memoire(conv)` | mémoire actuelle : `confiance`, `reveles`, `connait_son_nom`, `faits_surs`, `portrait`, `souvenirs` (`jour`, `libelle`, `impression`, `phrase`), `rencontres`, `ragots` |
| `vc_dialogue_fermer(cerveau, conv)` | souvenir résumé (et portrait mis à jour), ragots écrits dans `quartier.json` à côté de la sauvegarde, mémoire enregistrée, conversation libérée |
| `vc_dialogue_apercevoir(chemin_sauvegarde, personnage, situation_json, quoi)` | le personnage (`hippolyte`, `passant_<graine>`) a vu Camille sans lui parler ; instantané, sans modèle |
| `vc_personnages_presents(dossier_personnages, jour, heure)` | qui est où (« lundi » ou jour de jeu, « 16 h 10 ») : lieu du créneau de chaque fiche, `present`, `ancre`, `mobile`, ce qu'il fait, s'il est pressé ; instantané, sans modèle |
| `vc_chaine_liberer(chaine)` | libère toute chaîne renvoyée |

`situation_json` : `{"jour": "lundi", "jour_de_jeu": 1, "heure": "17 h", "lieu": "sacristie", "meteo": "...", "indices": [...], "autour": [...], "camille": [...]}`.
Toutes les sauvegardes d'une partie vont dans le même dossier (c'est là que courent les ragots). Sans `jour_de_jeu` (0), les souvenirs sont datés par le nom du jour et aucun ragot ne circule.
Les appels qui génèrent du texte prennent une à quelques secondes : les lancer hors du fil du jeu, un seul à la fois par cerveau.
