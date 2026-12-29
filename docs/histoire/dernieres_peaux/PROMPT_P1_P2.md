# Prompt : finir l'écriture de P1, puis construire P1 + P2 en version grise

Demandé par l'utilisateur le 29/12/2026 : une démo complète du début de l'histoire. À donner tel quel à une session neuve.

---

Tu construis la démo du début de « Les Dernières Peaux » : **P1 « Debout » (à écrire, puis à construire), puis P2 « Les lignes » (écrite, à construire)**.
Résultat attendu : une **version grise jouable d'une traite dans Unreal**, du réveil d'Abel au refuge jusqu'à la fin de P2, avec les vrais choix, les vraies
conséquences et la sauvegarde. Décors simples, mannequins colorés, sous-titres. Pas d'éléments finis (lots F) : ils attendent l'avis de l'utilisateur
sur la version grise. Réponds-lui en français.

## À lire d'abord

1. `CLAUDE.md`, puis `monde/histoire/LISEZMOI.md` (format, références entre accolades, demandes, contrôle).
2. `docs/histoire/dernieres_peaux/P2_IMPLEMENTATION.md` : spécification du moteur, lots L0 à L9, plan de test. C'est ton plan de construction.
3. Dans `docs/histoire/dernieres_peaux/BIBLE.md` : sections 2, 3, 4, 6 (Kittredge) et 7 (prologue).
4. Les fichiers de P2 (`monde/histoire/dernieres_peaux/recit/dp.p/dp.p.2/`), modèle du niveau de détail à atteindre pour P1.

## Étape A. Écrire P1

Écrire `recit/dp.p/dp.p.1/` (quête, étapes, moments) au niveau « complète », avec les mêmes sortes de fichiers que P2 et seulement ce dont P1 a besoin.

Ce que la bible et les registres fixent déjà, à ne pas changer :
- Lieu unique : le refuge. Personnages : Abel, Enoch Kittredge, le chien Major. Aucune violence possible : Kittredge n'est tuable qu'à partir de P2 (Q04).
- Six semaines de lit. Il compte ses doigts, paie sa soupe en bûches. Kittredge parle par constats (« Tu tiens debout. Bon. Fends-moi ça. »),
  c'est lui qui a descendu Abel en traîneau, il n'en parle pas et n'aime pas qu'on en parle.
- La lettre de Philomène (`lettre_philomene_1926`, texte déjà écrit au registre des objets) monte avec le ravitaillement. Abel en fait une invitation ;
  le joueur, lui, a lu ce qu'elle dit vraiment. Aucune réplique ne l'explique.
- Préparations à poser : P3 (l'air qu'il sifflote en fendant), P16 (la crue : la glace qui chante, les torrents sous la neige).
- Fin de P1 = exactement l'état de la règle `depart_p2` de `fiches/sys.sauvegarde.json` (place, heure, tenue, objets, variables). Cette règle cesse
  alors d'être provisoire : la lettre est dans la boîte à tabac, la carabine encore au clou, les raquettes sous le banc.
- Durée : viser le bas de la fourchette du registre (15 minutes). P1 apprend au joueur à regarder, marcher, prendre, faire un geste ; le jeu avant les paroles.
- Contraintes de P2 valables ici : ni marqueur, ni jauge, ni mur invisible ; seuls les échanges à deux sont filmés ; deux phrases au plus par réplique ;
  personne ne dit ce qu'il sent.

À compléter aussi : le plan du refuge pour P1 (`fiches/lieu.refuge.json`), la fiche `perso.enoch_kittredge`, ce qui manque à `da.p` et `son.p`, les objets et
les besoins de production de P1, les tests. Pour ce travail tu tiens les lots `prologue`, `lieux`, `personnages`, `objets`, `systemes` et `integrateur` : tu peux écrire les
registres, en respectant leur format. Une décision d'auteur que rien ne tranche se note dans `reg.questions` avec un choix provisoire, et tu continues.
Corriger au passage l'écart signalé dans `P2_IMPLEMENTATION.md` §7 : porte du refuge au sud (`lieu.refuge`) ou au nord-est (`depart_p2`).

Fait quand : `python tools/histoire_controle.py` passe ; une relecture complète (rythme, répliques, cohérence avec P2) a été faite et ses corrections
appliquées ; P1 commitée. Écris alors `docs/histoire/dernieres_peaux/P1_LECTURE.md`, une version lisible de P1 (déroulé, répliques, gestes, sans identifiants),
donne-la à l'utilisateur et **enchaîne sur l'étape B sans attendre** : ses remarques se corrigeront dans les données.

## Étape B. Construire P1 + P2

Suivre les lots L0 à L9 de `P2_IMPLEMENTATION.md`, dans l'ordre de leurs dépendances. Ce qui change avec P1 :
- **L0** : commencer par ce qui peut tout bloquer : marcher sur la glace, vitesse imposée au joueur, altitudes, test d'automatisation vide qui tourne.
- **L1, L2** : l'export et l'interpréteur couvrent les signaux, gestes, conditions et effets de P1 autant que de P2. Moteur général, données en entrée :
  aucune constante ni réplique recopiée dans le C++. Compléter la spécification (§2) si P1 demande un signal ou un geste neuf.
- **L3** : la carte d'essai `/Game/Essais/L_P2` contient aussi l'intérieur du refuge, l'appentis, le billot et le tas de bois.
- **Lot neuf L5a** : P1 jouable (lever, gestes, bois, soupe, lettre lue par le joueur, dialogue avec Kittredge, Major).
- **L8** : une partie neuve commence au début de P1 et passe à P2 sans coupure ni chargement ; un départ direct en P2 reste possible pour les essais.
- **L9** : le parcours automatique joue P1 puis P2, plus tous les cas de 5.3.

Fait quand : les tests du moteur passent ; le parcours automatique va du réveil à la fin de P2 pour chacune des quatre issues (laisse, moitié, repris, tués) ;
tu as regardé toi-même les captures de chaque étape ; l'utilisateur a une commande ou une entrée de menu pour jouer, et la liste franche de ce qui est provisoire,
non essayé ou raté. Personne n'a joué au clavier tant que l'utilisateur ne l'a pas fait : le dire.

## Cadre de travail

- **Dossier.** Travaille dans ton worktree. `Content/`, `out/` et `assets/` ne sont que dans la copie principale `E:\Cities\CityGame`, où d'autres sessions travaillent
  et qui a des modifications non commitées : ne pas y changer de branche, n'y rien écrire ni annuler, sauf les verrous.
- **Contenu Unreal.** Copier `E:\Cities\CityGame\unreal\VieuxCarre\Content` dans ton worktree avec `Copy-Item -Recurse` : E: est en ReFS, la copie partage les blocs et ne
  coûte presque pas de place (vérifié le 29/12). **Jamais de jonction ni de lien** vers ce dossier : supprimer le worktree effacerait l'original. Ce
  `Content` n'est pas dans git : tout ce que tu crées dans `/Game/Essais` doit pouvoir être refait par un script commité.
- **Verrous** : `E:\Cities\CityGame\out\verrous` (`VC_VERROUS`), `verrou_ue` pour toute session Unreal ou compilation, `verrou` en plus si la carte graphique sert.
  Ne pas voler celui d'une autre session.
- **Agents** : un seul à la fois, peu coûteux (Sonnet, ou Haiku avec relecture), pour des missions bornées. Leur transmettre les règles de `CLAUDE.md`.
- **Aucun téléchargement** sans l'accord de l'utilisateur. Aucun envoi à un service en ligne (MetaHuman compris).
- **Ne pas toucher** à `L_Monde`, à `out/carte` ni au chantier du relief ; aucun réimport complet ; l'intégration dans la grande carte est le lot F10, plus tard.
- **Joueur** : Rémy en attendant Abel. Ne pas relancer le chantier du personnage d'Abel.
- **Disque** : E: est presque plein. Vérifier la place avant chaque lot, écrire les captures en JPEG, supprimer tes sorties temporaires.
- **Commits** : un par lot fini et contrôlé, sur ta branche, poussée à chaque fois. Dire dans le message ce qui n'est pas vérifié en jeu. Ne pas pousser sur `main` :
  l'utilisateur décidera de la fusion après avoir joué.
- **Suivi** : tenir à jour la section « Histoire » de `docs/TODO.md` (une ligne par lot), pour qu'une session interrompue reprenne sans rien refaire.
- N'arrête-toi pour demander que si une décision change vraiment le jeu ou touche au travail d'une autre session. Sinon choisis, note-le, continue.
