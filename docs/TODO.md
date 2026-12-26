# Chantiers en cours (tenu par l'agent principal)

États : `à faire`, `en cours`, `à vérifier` (rapport reçu, captures à regarder), `fait` (vérifié, commité).

- Une seule session Unreal à la fois : verrous `out/verrous/verrou_ue` (toute session) et `out/verrous/verrou` (session qui affiche).
- Agents l'un après l'autre, sauf demande de l'utilisateur. Commit : `git commit -m "..." -- <ses fichiers>`.
- Ancienne liste (retirée le 25/12/2026 à la demande de l'utilisateur) : `git show 0b1ff39:docs/TODO.md`.

## 1. Route du fleuve

Carte `/Game/Fleuve/L_RouteFleuve`, greffon `VCFleuve`, voir `docs/FLEUVE.md`. Lieux et personnes inventés.

| Lot | Contenu | État |
|---|---|---|
| F1 | La carte : route, digue, Mississippi, champs de canne, allée de chênes, habitation, sucrerie, cases, cimetière, épicerie, ponton, vie et sons | fait (première version) ; à essayer par l'utilisateur |
| F2 | Départ depuis la berge du Vieux Carré (camionnette, touche E) et retour au même endroit | fait, vérifié par l'essai automatique |
| F3 | Détails, passe 1 : lumière du matin (surexposée), intérieurs de l'habitation (sombres, bleutés, nus) | fait |
| F4 | Détails, passe 2 : herbe et terre moins uniformes, champs vus de haut, rives et eau du Mississippi | fait, comparé aux photos : digue tondue et chemin de coquilles, limon gris-beige, damier de parcelles au loin |
| F5 | Détails, passe 3 : cases (avec gravité, voir `docs/FLEUVE.md`), cimetière, épicerie, objets et vie le long de la route | en partie : cases en cyprès gris, chaudières, intérieurs patinés, réclames de l'épicerie |
| F6 | Passe 4, demandée par l'utilisateur : allée de chênes (modèle propre, maison entière au bout), canne et terre nue vues de la route, intérieurs plus riches, bateau à aubes, brume et couchant, cimetière, ponton et campement | fait, comparé aux photos |
| F7 | Passe 5, demandée par l'utilisateur : canne en rangs sur terre labourée jusqu'à la route, intérieurs refaits (lustres à pampilles, cheminées de marbre, miroirs, rideaux drapés, sièges et tables modelés, portraits, parquet ciré, papiers arrachés), écorce en relief et barbes de mousse, couchant rouge orangé, brume blanche du matin, ponton garni, fossés (lentilles, joncs), saules fournis | fait, comparé aux photos et à la passe 4 (`out/fleuve/avant_apres.jpg`) ; à essayer par l'utilisateur. Reste : salon plus « neuf » que les photos d'abandon, escalier et rampe sommaires, peu de vie visible depuis la route, maison vue du fleuve, à-coups de 100 ms mesurés dans la salle à manger (processeur, GPU stable à 17 ms ; machine occupée par un autre programme, à remesurer au calme) |
| F8 | Deux défauts relevés par l'utilisateur : mousse espagnole lue comme des chiffons blancs, couchant qui teignait tout en orange | fait, vérifié en capture (`out/fleuve/essai35`). Reste : de tout près la mousse fait brins plats ; au couchant la mousse des cyprès de la digue reste claire ; à-coups de la salle à manger toujours pas remesurés (un autre programme occupait le processeur) ; allée non remesurée avec `perf.py` depuis la mousse (+0,6 ms de GPU en 1080p aux captures) |

Chaque passe : mêmes vues avant et après, comparées à des photos (celles de l'utilisateur, à déposer dans `references/route_fleuve/`, sont les bienvenues), puis montrées à l'utilisateur. D'autres passes s'il reste des écarts.

## 2. Agrandir le Garden District (après les passes de la route du fleuve)

| Lot | Contenu | État |
|---|---|---|
| G1 | Plan de l'agrandissement d'après `references/garden_district/` et `docs/GARDEN.md` : nouveaux îlots, rues, tramway ; taille à fixer avec l'utilisateur (proposition : doubler) | à faire |
| G2 | Nouveaux manoirs inventés (pas de copie), chênes, grilles, jardins, intérieurs visitables | après G1 |
| G3 | Vie, sons, contrôle des collisions, fluidité mesurée dans Unreal | après G2 |
