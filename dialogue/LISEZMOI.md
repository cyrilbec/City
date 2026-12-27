# Dialogues libres des personnages, hors ligne

Moteur en Rust, partagé par un prototype en console et par Unreal (`dialogue.dll`).
Aucun appel réseau : le texte vient d'un modèle de langage local, **Gemma 4 E4B** (`modeles/gemma4/gemma-4-E4B-it-Q3_K_S.gguf`, 3,86 Go, hors dépôt), calculé **sur le processeur seul** par llama.cpp déjà compilé (`llama/b13512/`, hors dépôt) : **rien sur la carte graphique**, pour ne pas toucher aux images du jeu. Mistral Nemo 12B (`modeles/Mistral-Nemo-Instruct-2407-Q4_K_M.gguf`, 7,48 Go, sur la carte : `--modele … --gpu 999`) a été supprimé du disque le 27/12/2026 (à retélécharger pour le réutiliser). Sources dans `assets/CREDITS.md`.
Le modèle choisit les mots ; **le jeu garde les faits**.

## Principe

- `personnages/<id>.json` : la fiche d'un personnage écrit — `hippolyte`, `lucien` (le cocher et Praline), `wendell` (le trompettiste), `odile` (la libraire), `delery` (l'antiquaire), d'après un ancien récit abandonné (biographie, personnalité, façon de parler, exemples de répliques pour le ton et l'accent (sans rien de l'enquête), détails du quotidien sur lesquels improviser, ce qu'il ignore, ce qui change sa confiance).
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
- **Un mot dur blesse** (« vous ne servez à rien », « rien de mieux à faire », sauf « pas bête »…) même si le modèle l'a pris pour une remarque banale ; **des excuses** (« je voulais m'excuser », « désolée pour ») après une blessure d'un autre jour pas encore pardonnée « touchent juste ». Un fait récité tel quel est refait même s'il n'est pas coché (Gemma recopiait la commande du vitrail mot pour mot).
- `VC_TRACE=1` : chaque génération brute sur la sortie d'erreur ; `essai --scenes 2,10` : ces scènes seulement.
- **Pressé** : une phrase à la première réplique ; à la deuxième, il prend congé et la conversation se termine (`fin`), sauf si Camille a touché juste. Un créneau peut porter une `attitude` (Hippolyte à l'heure du café : « C'est l'heure de mon café, icitte »).
- **Ce qu'il voit** : `Situation.camille` (« trempée par l'orage », « sa caisse à outils à la main ») ; les **aperçus** notés par le jeu (`vc_dialogue_apercevoir`, dans `quartier.json`, trois par personnage) : « Tu l'as aperçue sans lui parler (hier vers 11 h, place Jackson : elle photographiait la façade) », pendant trois jours ou jusqu'à leur prochaine conversation.
- **Connaissances** (`connaissances` : `qui`, `nom`, `avis`) : les personnages de l'histoire se connaissent et ont un avis les uns sur les autres ; les passants des cercles concernés en connaissent un ou deux de vue (rien de l'enquête). Section « Les gens que tu connais ».
- **Soucis qui évoluent** : le souci d'un passant avance en trois étapes, de deux jours en deux jours (la mère à l'hôpital va mieux, puis sort) ; les autres jours, une nouvelle une fois sur deux.

## Modèle local

`src/local.rs` ouvre `llama.dll` au démarrage (cherchée dans `VC_LLAMA`, sinon à côté du programme, sinon `llama/b13512/`) ; ses liaisons sont écrites d'après `llama/llama.h` de la même version : **changer de version de llama.cpp demande de relire ce fichier** (les décalages des champs modifiés de `llama_context_params` et `llama_model_params` sont vérifiés sur les valeurs par défaut au chargement : une autre version est refusée plutôt que mal réglée).
Pour un autre modèle GGUF, il suffit de passer `--modele`. La variable `VC_LLAMA_JOURNAL` affiche les messages de llama.cpp.
Chaque réponse est tirée librement, puis le jeton seul est vérifié par la grammaire (bien plus lent si la grammaire filtrait tout le vocabulaire). Qwen3.5-4B (3,4 Go) a été essayé puis supprimé le 19/12 : plus rapide, mais il juge mal Camille ; voir `docs/TODO.md` (D1).

**Processeur seul, rien sur la carte** (`couches_gpu` = 0, le défaut depuis le 20/12) :
- seul le moteur processeur de ggml est chargé : le meilleur `ggml-cpu-*.dll` du dossier pour la machine (`ggml_backend_score`, `haswell` sur le Ryzen 7 5700X), par `ggml_backend_load`. `ggml-vulkan.dll` n'est **jamais ouvert** (avant, `ggml_backend_load_all` l'ouvrait même avec 0 couche : le pilote Vulkan était chargé et llama.cpp envoyait les gros lots de l'invite à la carte, 1,3 Go de mémoire graphique mesurés pour Gemma « --gpu 0 ») ;
- la liste des périphériques passée au modèle est vide (`devices`), et `offload_kqv`, `op_offload` sont faux : même si un autre moteur était déjà chargé dans le processus, rien ne part sur la carte ;
- fils de calcul : 4 par défaut (`VC_DIALOGUE_FILS`, `--fils`, ou `vc_cerveau_charger_avec`) ; ceux d'OpenMP (`libomp.dll`, reconnus à leur adresse de départ) passent en priorité « la plus basse » (`THREAD_PRIORITY_LOWEST`), ainsi que le fil appelant le temps du calcul (sa priorité lui est rendue ensuite) ; la priorité du processus (Unreal) n'est jamais touchée ;
- le modèle est lu par projection du fichier (mmap) : ses pages comptent dans l'ensemble de travail mais restent partageables ; mémoire privée du processus ≈ 1,4 Go (cache KV, calcul).

**Moins de calcul par réponse** :
- **début gardé** : la mémoire du modèle (cache KV) n'est plus vidée à chaque réponse ; le plus long début commun avec ce qui y est déjà est gardé (`llama_memory_seq_rm` sur la fin), seule la suite est lue. Une reprise (réplique refaite avec un rappel ajouté en fin de consignes), un souvenir (mêmes consignes, sans le contexte) ou la réponse suivante gardent ainsi l'essentiel ; changer de personnage relit tout. Toute l'attention glissante de Gemma est gardée (`swa_full`), sinon un début trop ancien ne serait plus réutilisable. La ligne de confiance (ce qui change le plus souvent) est passée en fin de contexte. `VC_SANS_PREFIXE=1` revient à l'ancien calcul, pour mesurer ;
- **préparer** (`Conversation::preparer`, `vc_dialogue_preparer`) : à l'ouverture de la conversation, la fiche, les consignes et ce qui s'est déjà dit sont calculés d'avance (20 à 50 s sur processeur pour une fiche entière), pendant que Camille s'approche et tape ; la première réponse ne lit plus que la réplique ;
- **textes imposés** : les clés du JSON imposées par la grammaire (`{"camille": `, `, "emotion": `…, 23 jetons par réponse) sont calculées en un lot au lieu d'être tirées une à une ; la fin de la grammaire (`}`) arrête la génération sans attendre le jeton de fin. L'espace qui finit chaque clé est laissée au modèle : découpée seule, elle faisait un jeton qu'il ne voit jamais et il écrivait n'importe quoi (« ?: »). `VC_SANS_IMPOSE=1` coupe cette accélération ;
- une tournure recopiée d'un exemple est ôtée de la réplique s'il reste une autre phrase ; sinon la réplique est refaite avec un rappel (la refaire sans les exemples changeait le début des consignes : tout était à relire) ;
- cache KV en f16 (476 Mo pour 8192 jetons) : en q8_0 (deux fois moins, avec l'attention « flash »), b13512 sur processeur donnait des réponses absurdes après le retrait d'une fin de séquence ; `VC_KV_Q8=1` le remet pour réessayer avec une autre version. Lots de 512 jetons (`n_batch`, `n_ubatch`).

`VC_MESURES=1` écrit pour chaque génération les jetons de l'invite, ceux repris, le temps de lecture, les jetons tirés et imposés, et pourquoi une réplique est refaite ; `essai` affiche le bilan.

**Mesures** (20/12, Ryzen 7 5700X, 32 Go, RTX 5060 Ti ; `essai`, Gemma 4 E4B Q3_K_S sur processeur ; un éditeur Unreal d'une autre session tournait en même temps, 40 à 95 % du processeur : les temps sont ceux d'une machine chargée) :

| Réglage | Chargement | Réponse : moyenne / pire | Premier mot lisible | Lecture de l'invite : moyenne / pire | Jetons produits / s | Mémoire vive (privée) | Mémoire graphique |
|---|---|---|---|---|---|---|---|
| 4 fils, sans début gardé ni textes imposés ni préparation (scène 1) | 1,0 s | 64,0 / 109,3 s | 46,0 s | 41,1 / 45,0 s (3 400 à 3 800 jetons relus à chaque fois) | 9,6 | 3,0 Go (1,4) | 0 |
| **4 fils (défaut), tout** (15 scènes, 40 réponses) | 1,0 s | **11,5 / 39,1 s** | **4,7 s** | 2,75 / 10,8 s (92 % de l'invite repris) ; préparation d'une fiche : 26 s | 8,8 | 2,7 Go (1,4) | **0** |
| 4 fils, tout (scènes 1, 5, 9 : 9 réponses) | 1,5 s | 9,9 / 19,0 s | 5,7 s | 3,0 / 12,7 s | 7,7 | 3,0 Go (1,4) | 0 |
| 6 fils, tout (mêmes scènes) | 2,0 s | 7,9 / 10,8 s | 3,4 s | 1,5 / 3,9 s | 8,8 | 2,6 Go (1,4) | 0 |
| 8 fils, tout (mêmes scènes) | 2,0 s | 7,9 / 17,1 s | 3,4 s | 1,2 / 3,8 s | 8,5 | 3,0 Go (1,4) | 0 |
| pour comparer : Nemo 12B, tout sur la carte, ancien moteur | 8,9 s | 8,7 s | — | — | — | — | ≈ 8,3 Go |
| pour comparer : Gemma, ancien moteur, « --gpu 0 » | 2,1 s | 25,5 s | — | — | — | — | **1,3 Go** (Vulkan chargé) |

Le chargement est celui d'un fichier déjà en cache disque (la première fois, lire 3,86 Go). La production (≈ 8 à 9 jetons/s) ne gagne presque rien au-delà de 4 fils (mémoire vive), la lecture de l'invite si ; 4 reste le défaut pour laisser le processeur au jeu. **Rien en mémoire graphique** : compteurs Windows « GPU Process Memory » du processus (mémoire dédiée et partagée) relevés toutes les 2 s pendant l'essai complet : 0 Mo sur 480 relevés ; ni `ggml-vulkan.dll`, ni `vulkan-1.dll`, ni `nvoglv64.dll` dans le processus ; absent de `nvidia-smi --query-compute-apps` (l'ancien moteur à « --gpu 0 » y figurait, avec 1,3 Go dédiés). **Sous une charge processeur totale** d'un autre programme (un essai d'une autre session a pris 13 cœurs pendant plusieurs minutes), les fils en priorité basse n'avancent presque plus et la réplique attend : c'est le prix de « le jeu d'abord ».

## Compiler

```bash
cd dialogue
cargo test
cargo build --release
```

## Essai joué d'avance

```bash
cargo run --release --bin essai     # 15 scènes : Hippolyte sans indice, avec la copie du vitrail, deux passants, deux habitants aux caractères opposés, mémoire et ragot sur deux jours, un livreur pressé, Hippolyte à l'heure du café, puis Wendell, Delery, Lucien et Odile à leur jour
cargo run --release --bin essai -- --fils 6 --scenes 1,5   # autres réglages ; --sans-preparer : sans calcul d'avance de la fiche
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
cargo run --release --bin console -- --fils 6           # Gemma sur processeur (défaut), 6 fils de calcul au lieu de 4
cargo run --release --bin console -- --modele modeles/Mistral-Nemo-Instruct-2407-Q4_K_M.gguf --gpu 999   # Nemo (à retélécharger d'abord), tout sur la carte
cargo run --release --bin console -- --neuf             # efface la mémoire du personnage
cargo run --release --bin console -- --jour mercredi --jour-de-jeu 3   # deux jours après la première rencontre
```

Pendant la conversation : `/indice X`, `/sans X`, `/jour J [N]` (nom et numéro du jour), `/heure H`, `/lieu L`, `/etat` (faits dicibles et cachés), `/fiche`, `/oubli`, `/fin`.

## Interface C pour Unreal

`target/release/dialogue.dll`, fonctions décrites dans `src/ffi.rs` :

| Fonction | Rôle |
|---|---|
| `vc_cerveau_charger(chemin_gguf, couches_gpu, &erreur)` / `vc_cerveau_liberer` | charge le modèle une fois pour toutes les conversations ; `couches_gpu` 0 (conseillé) : processeur seul, rien sur la carte |
| `vc_cerveau_charger_avec(chemin_gguf, couches_gpu, fils, &erreur)` | de même, avec le nombre de fils de calcul (0 : `VC_DIALOGUE_FILS`, sinon 4) |
| `vc_dialogue_preparer(cerveau, conv, situation_json)` | à l'ouverture de la conversation : calcule d'avance fiche, consignes et échanges (20 à 50 s sur processeur), sans rien changer à la mémoire → `{"ok": true, "jetons": n}` ; même fil de travail que `vc_dialogue_dire` |
| `vc_dialogue_partiel(cerveau)` | la réplique en train de s'écrire, à lire **depuis n'importe quel fil** pendant que `vc_dialogue_dire` calcule (voir plus bas) |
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
Les appels qui génèrent du texte prennent quelques secondes (voir les mesures) : les lancer hors du fil du jeu, un seul à la fois par cerveau.

**Texte au fil de l'écriture** : `vc_dialogue_partiel(cerveau)` ne touche pas au cerveau (l'état est partagé à part, sous verrou) et répond tout de suite :
`{"ok": true, "actif": true, "sorte": "replique", "generation": 1, "recommence": false, "texte": "Bonjour, chère. Vous", "complet": false, "jetons": 31, "version": 57}`.
- `texte` : ce qui peut déjà s'afficher de la réplique, extrait du champ `texte` du JSON en cours (échappements lus), coupé au dernier mot entier, et **déjà contrôlé** : seules les phrases d'avant la première qui apporterait un nom ou une date inventés, un nom d'un fait caché ou un mot que le personnage ne dit jamais, trois phrases au plus. Rien d'un secret n'apparaît donc avant d'être refusé ;
- `generation` : 1, puis 2, 3… quand le moteur refait la réplique (preuve, invention, fiche récitée…) ; `recommence` vaut alors vrai et `texte` repart de zéro : l'interface efface le début affiché (ou garde « … » jusqu'à ce que le nouveau texte rattrape) ;
- `complet` : le texte de cette génération est fini (le JSON se termine) ; `actif` : un calcul est en cours ; `sorte` : `replique`, `souvenir` ou `portrait` (seule la réplique s'affiche) ; `version` : change à chaque mise à jour, inutile de relire sinon (interroger 10 à 20 fois par seconde suffit) ;
- la réponse de `vc_dialogue_dire` reste **la seule qui compte** : elle peut encore être raccourcie (tournure recopiée ôtée, congé du pressé ajouté) ; à son arrivée, remplacer le texte partiel par `tour.texte`.
