# Crédits des ressources

| Ressource | Auteur ou source | Licence |
|---|---|---|
| Textures, ciels, objets et plantes (`textures/`, `skies/`, `models/` ; le 20/12/2026, 20 textures de plus et les cartes de hauteur `disp.jpg` de toutes, 97 fichiers, 162 Mo, liste dans `tools/assets.py`) | [Poly Haven](https://polyhaven.com) | CC0 |
| Passants et animations (`people/` : 40 adultes, 15 personnages en tenue de métier, 65 mouvements ; liste dans `tools/assets.py`) | [Microsoft Rocketbox](https://github.com/microsoft/Microsoft-Rocketbox) | MIT, mention du copyright Microsoft à conserver |
| Cheval avec squelette (`models/cheval_ogarigged/riggedHorse.blend`, 20,2 Mo, téléchargé le 18/12/2026 ; base de la mule) : modèle de Lyndon Daniels, squelette ajouté par ChadM | [OpenGameArt, « Rigged Horse »](https://opengameart.org/content/rigged-horse) | CC0 |
| Statue d'Andrew Jackson (`statue/`) : numérisation NPG.85.8, d'après Clark Mills | [Smithsonian, National Portrait Gallery](https://3d.si.edu) | CC0 |

Les visages des passants viennent de personnages de synthèse Rocketbox, aux traits modifiés par le générateur.
Les enseignes, néons et marchandises sont inventés. Les photos consultées n'ont servi que de référence : aucune n'est intégrée, sauf les photos des vitraux de la cathédrale fournies par l'utilisateur (`references/cathedrale_st_louis/vitraux/`, source non précisée), redressées pour servir de textures aux vitraux. La planche d'ânes de `references/mule/` (banque d'images, en filigrane) ne sert qu'à la forme et aux couleurs. Les photos de la Napoleon House (`references/napoleon_house/`, Wikimedia Commons, 19/12/2026) servent de référence pour l'intérieur du Napoléon : National Park Service (domaine public), Carnaval.com Studios et Roller Coaster Philosophy (CC BY 2.0) ; détail dans `references/napoleon_house/inventaire.md`.

Outils téléchargés hors du dépôt : installateur du lanceur Epic Games (`E:\Cities\installateurs\epic\EpicGamesLauncherSetup.exe`, 217 Mo, version 0.139.0, signé Epic Games Inc., téléchargé le 18/12/2026 depuis epicgames.com) pour récupérer le « Game Animation Sample » d'Epic sur Fab (licence standard de Fab).

« Game Animation Sample » d'Epic Games (Fab, gratuit, licence standard de Fab ; 4,2 Go téléchargés, 7,0 Go installés le 19/12/2026 par le lanceur Epic, hors dépôt : `E:\Cities\GameAnimationSample\GameAnimationSample`). Source des animations de déplacement (motion matching) à reprendre pour le promeneur et Camille ; le MetaHuman d'exemple (Kellan) et les personnages Paragon ne sont pas repris comme héros.

Animations migrées du « Game Animation Sample » d'Epic Games dans le projet Unreal (`unreal/VieuxCarre/Content/Characters/UEFN_Mannequin`, 170 fichiers, 204 Mo, copiés le 19/12/2026, hors dépôt car `Content/` est ignoré) : marche, course, sprint et repos du mannequin UEFN, bases et schémas de motion matching « Relaxed », grille de retarget. Licence standard de Fab / Epic, contenu réservé à Unreal Engine ; ni Kellan ni les personnages Paragon ne sont repris.

« MetaHuman Creator Core Data » d'Epic Games (contenu facultatif du plugin MetaHumanCharacter : vêtements, cheveux, textures de corps, synthèse de textures, préréglages ; 5,8 Go, 1 816 fichiers, installé par l'utilisateur via le lanceur Epic le 19/12/2026 dans `C:\Users\Cyril\Epic Games\UE_5.9\Engine\Plugins\MetaHuman\MetaHumanCharacter\Content\Optional`, hors dépôt). Licence MetaHuman d'Epic Games, contenu réservé à Unreal Engine ; sert à créer l'héroïne Camille Arceneaux (`unreal/scripts/heros.py`).

« Dress » (robe portefeuille mi-longue, manches au coude, ceinture nouée) d'Andrew Lebedev (https://sketchfab.com/Andrew_Lebedev_CGI), Sketchfab, licence CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), source https://sketchfab.com/3d-models/dress-e91b8bff85094f7cb0aa564e4df01a39 ; fichier `assets/dress/dress.glb` (16,7 Mo) fourni par l'utilisateur le 20/12/2026. Robe de l'héroïne Camille (ajustée et simulée en tissu ; couleur et émission d'origine modifiées).
