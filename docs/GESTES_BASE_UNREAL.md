# Gestes d'arme à partir des animations d'Unreal (pilote : carabine à levier)

Autre voie que `docs/GESTES.md` : au lieu d'écrire tout le corps par script, on part des animations du mannequin d'Epic déjà dans le projet
(`Content/Characters/Mannequins/Anims`), qui donnent le poids et le mouvement du corps, et un script replace les mains, les doigts, la tête
et l'arme sur notre carabine. Les animations d'Epic ne sont utilisables que dans un jeu Unreal.

État : quatre clips (`visee`, `tirer`, `recharger`, `marche`), vérifiés dans Unreal **sur une copie isolée**. Ils ne sont **pas dans le jeu** et
n'ont pas été essayés sur ses personnages. Seule la carabine à levier est faite.

## Refaire

La copie isolée (une seule fois) : créer `out/pilote_carabine/Export/Export.uproject` avec
`{"FileVersion": 3, "EngineAssociation": "5.9", "Plugins": [{"Name": "PythonScriptPlugin", "Enabled": true}]}`
et copier `unreal/VieuxCarre/Content/Characters/Mannequins` (126 Mo) dans son `Content/Characters`.

```powershell
# 1. sortir le mannequin et les animations de base en FBX (sans fenêtre)
& "$HOME/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$PWD/out/pilote_carabine/Export/Export.uproject" -run=pythonscript "-script=$PWD/tools/armes_base_unreal.py" -nullrhi -unattended
# 2. recaler les mains, produire les images, les mesures et les FBX
& "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P blender/armes_base.py -- --passe 9 --controle --film 8 --video --fbx
python tools/armes_base_planche.py 9
# 3. importer et contrôler dans Unreal (puis, avec UnrealEditor.exe et "-ExecCmds=py <script>", les images dans le moteur)
& "$HOME/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$PWD/out/pilote_carabine/Export/Export.uproject" -run=pythonscript "-script=$PWD/tools/armes_base_essai.py" -nullrhi -unattended
python tools/armes_base_montage.py unreal
```

`--film` et `--video` écrivent dans des dossiers différents (`film/`, `video/`) sous `out/pilote_carabine/passes/pN/`.
`python tools/armes_base_montage.py compare N` fait les GIF « geste par script | base Unreal » ; il lui faut les images du geste actuel dans
`out/pilote_carabine/actuel` (`gestes_animer.py --armes carabine_levier --gestes "visee,tirer,rearmer_en_joue" --film 24 --sans-glb --out …`).

## Dans le jeu

- L'arme s'attache à l'os `ik_hand_gun` (et non à la main droite).
- Chaque FBX a un `.json` : animations de l'arme à lancer (image de départ), événements (coup, douille, cartouche).
- `marche` n'a pas de déplacement de racine : la vitesse du personnage doit suivre celle du clip (Camille : 1,4 m/s, voir plus bas).
- Export en centimètres, os `root` à l'échelle 1 : en mètres, Unreal garde l'échelle 100 à la racine et le personnage est géant.
- Les os gardent les longueurs du squelette (seul le bassin se déplace), comme le fait Unreal.

## Passes et corrections

1. Posture de visée d'Epic et mains replacées. Défauts : tête très penchée, crosse cachée, œil à 12 cm de la ligne de mire, poignée de
   pistolet, main du levier détachée, marche accroupie en joue.
2. Posture du tir d'Epic avec la respiration du repos, prise de crosse droite, main qui suit le levier, marche l'arme en travers. Défauts :
   coude droit levé, démarche de commando, rechargement précipité (13,5 cm par image), recul vers l'avant.
3. Direction du coude, cadence du rechargement, buste qui recule, corps de la marche sans arme, pouce gauche. Défauts : crosse à travers
   l'avant-bras en marche, tête inclinée de côté en joue.
4. Creux de l'épaule, inclinaison de la tête limitée, prise de marche déplacée. Défaut : main gauche à 5,4 cm de sa prise en marche.
5. Marche : carabine moins en biais, coude droit écarté, crosse sous l'avant-bras.
6. Marche : arme rapprochée ; premiers films complets et FBX.
7. Import dans Unreal : mains à 6 cm de la valeur calculée sur trois clips ; longueurs d'os rétablies, écart nul.
8. Images dans le moteur : mannequin géant (échelle 100) ; export en centimètres.

## Restes

- Marche : main gauche à 1,4 cm de sa prise ; tir : 2,8 cm et œil à 2,1 cm pendant le recul et le levier.
- Rechargement : la main droite fait jusqu'à 6,4 cm par image, encore vif.
- Marche : l'arme et les bras bougent très peu par rapport au buste, cela fait raide.
- Pas de rechargement cartouche à cartouche interruptible, pas de visée haut/bas, pas de transitions entre clips.
- Personnages du jeu : voir « Camille » ; les passants n'ont pas été essayés.

## Camille (le personnage du joueur)

Essai sur une copie isolée ; le jeu n'a pas changé (hors os d'IK, voir plus bas).

- Ses bras sont plus courts que ceux du mannequin : passée par le retargeter du jeu, la main gauche tombe à 20–30 cm de sa prise. « Weapon Goals »
  n'y change rien (le retargeter du jeu coupe l'IK des bras, et même allumée, avec un solveur par bras, les mains ne bougent pas : non élucidé).
  Il ne servirait qu'à retargeter des animations d'arme venues d'ailleurs.
- Nos clips sont donc calculés directement sur elle (`blender/armes_base.py --perso camille`) : épaule gauche qui s'avance, prise sur le fût
  plus près, cou avancé et tête droite, crosse calée sur sa peau dans la pose, doigts gauches refermés jusqu'au contact de l'arme.

```powershell
python tools/armes_camille_copie.py
& "$HOME/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$PWD/out/pilote_carabine/Export/Export.uproject" -run=pythonscript "-script=$PWD/tools/armes_camille_unreal.py" -nullrhi -unattended
& "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P blender/armes_base.py -- --perso camille --passe 52 --controle --film 8 --fbx
python tools/armes_base_planche.py 52 camille
```

Les animations retargetées se mesurent sur le maillage de Camille (`optional_skeletal_mesh`), pas sur le squelette MetaHuman générique, et les
bases de marche sans avance de racine.

Passes sur Camille (images dans `out/pilote_carabine/camille/passes/`) :

1. Calcul du mannequin appliqué tel quel : mains en place, pas de tête à l'image, main gauche qui glissait sur le fût.
2. Tête ajoutée, coude écarté. Défaut : marche disloquée (base retargetée avec l'avance de la racine).
3. Bases de marche sans avance : jambes correctes.
4. à 6. Crosse qui passait derrière l'épaule (l'arme reculait quand le bras gauche manquait) : l'épaule gauche s'avance, prise plus près.
7. à 9. Tête baissée vers le sol, crosse dans la poitrine, peau du cou décollée : cou avancé et regard droit, crosse calée dans la pose.
10. à 12. Doigts de la main gauche refermés au contact du fût. La main droite garde sa forme fixe : ses doigts sont dans la boucle du levier.

13. Export et import dans Unreal : mains à 5–10 cm de la valeur calculée. Unreal ré-étire les os des animations d'un squelette MetaHuman : chaque
    clip doit avoir le corps de Camille en `retarget_source_asset` (écart nul ensuite).
14. et 15. Arme qui entrait dans la hanche à la marche (6,5 cm) et dans les côtes au rechargement : arme un peu écartée (0 et 3 cm), coude droit rabattu.
16. Les os `ik_foot_l/r` suivent les pieds (ils restaient au repos).
17. à 23. Première fois habillée dans le moteur : épaules ménagées (la clavicule droite montait à 41°), crosse plus bas. Œil à 1,2 cm de la
    ligne de visée en visée et 2,4 au tir (5,7 avant) ; nouvelle mesure `joue_cm` (1 à 1,6 cm, la peau qui s'écrase).
24. à 39. Poignets : 80 à 100° entre avant-bras et main, la main faisait la griffe (nouvelle mesure `poignet_d_deg` / `_g_deg`). La main pivote autour
    de son point de contact jusqu'à la limite (`poignet_d`, `poignet_fut`, `poignet_charge`), doigts gauches en biais sur le fût, pince de la
    cartouche assouplie : 65° au plus. Les limites ne valent que pour Camille ; le mannequin donne les mêmes mesures qu'avant.

40. à 46. La marche refaite (`allure`, réglage `allure` de `PERSOS`) : la marche d'Epic faisait des pas d'un mètre à 160 par minute, buste fixe.
    Pieds replacés (pas de 74 cm, 120 par minute, 1,4 m/s comme la marche du jeu), jambes recalculées, pied en vol relevé, bassin remis à la
    hauteur des genoux ; épaules à l'opposé des hanches, regard droit, carabine qui suit le buste avec du retard. Glissement d'un pied posé : 0,1 cm
    par image en médiane, 4,2 au plus. Images 40 à 46 et film dans Unreal (sol qui défile).

La vitesse du clip est dans son `.json` (`vitesse_cm_s`) : le personnage doit avancer à cette vitesse, ou le rythme de lecture suivre la sienne.

Restes sur Camille : la pointe de la plaque de couche entre de 3 à 4 cm dans la poitrine (tir, visée, début du rechargement) et l'arme de 3 cm dans
la hanche à la marche ; un doigt gauche à 1 cm du fût sur certaines images. Jugé sur des images d'éditeur : jupe non simulée, pas en jeu.

47. à 52. Torsion des poignets (`blender/poignets.py`, voir ci-dessous) : jusqu'à 117° à gauche en visée et 180° à droite au rechargement,
    aujourd'hui 80° au plus (65° en visée et au tir, 72° au rechargement, 69° à la marche). La cartouche se pousse paume vers l'intérieur,
    l'arme roule un peu dans la main gauche au rechargement, coudes placés par nous à la marche.

### Les bras : la règle commune (`blender/poignets.py`)

À utiliser par **tout geste** d'un personnage aux noms d'os du mannequin : ne pas reprendre l'orientation des bras d'une animation de départ.

- Le coude est une charnière ; l'os `lowerarm` ne tourne pas sur lui-même, la main porte toute la pronation.
- Pronation ou supination depuis le neutre (pouce en haut) : au-delà de 65° le coude se replace (40° au plus autour de l'axe épaule-poignet),
  au-delà de 80° la main tourne autour de son point d'appui. `armes_base.py --fbx` **refuse d'exporter** un clip qui dépasse.
- Une prise impossible se voit à `prise_g_varie_cm` (la main glisse) ou à `saut_cm` : changer l'orientation demandée, pas la limite.
- En jeu, l'animation de post-traitement du MetaHuman répartit la torsion sur les os de vrille (20 % et 80 % de la rotation de la main sur
  `lowerarm_twist_02` et `_01` ; -80 % et -20 % de celle du bras sur `upperarm_twist_01` et `_02`) et remplace ce que le clip contient. Elle ne
  corrige pas une main demandée à 180° : c'est au geste de rester dans les limites. L'aperçu Blender pose les os de vrille aux mêmes parts.
- Pas encore porté aux autres scripts de gestes (`gestes_animer.py`, `armes_gestes*.py`, `objets_gestes_animer.py`).

53. et 54. Le zéro de la torsion était faux de 23° (mesuré par rapport au corps et non au coude : les « 80° » en valaient 99). Corrigé ; la
    main gauche se tourne sur le côté du fût (`roule_fut` 32), sans quoi elle glissait de 4 cm. Garde-fous sur tous les clips :
    `docs/ANIMATIONS_GARDE_FOUS.md`.

### Voir les gestes habillés dans le moteur

`unreal/scripts/camille_vues.py`, dans la copie d'essai (commandes et pièges de l'éditeur en tête du script) : import avec contrôle des os, puis
images des quatre gestes sous cinq angles (dont les mains de près), ou film (`VC_FILM=1`, `VC_VUES=mains,trois_quarts`). La copie doit avoir reçu `os_ik.py` comme le jeu. Pour importer un clip dans
le jeu : mettre le corps de Camille en `retarget_source_asset`.

## Os d'IK des personnages

`unreal/scripts/os_ik.py` ajoute `ik_hand_root/gun/l/r` et `ik_foot_root/l/r` à tout maillage qui a des mains et pas ces os (MetaHumans, passants).
De vrais os sans poids de peau : sommets, expressions, matériaux, physique et données MetaHuman inchangés (vérifié sur Camille : 342 → 349 os).
À relancer après une reconstruction MetaHuman. `Content/` n'est pas versionné : les fichiers d'origine sont copiés dans `Saved/avant_os_ik/`.

Fait sur le projet du jeu le 27/12/2026 : 41 personnages trouvés, 38 sans les os, tous passés de 342 à 349 os sans autre écart
(les 3 mannequins les avaient déjà) ; bilan dans `Saved/os_ik.json`. Pas encore vérifié en jeu. **Manquaient les passants** : en jeu ils gardent le corps Rocketbox (os « Bip01-… »), que le script sautait sans le dire ; les corps
MetaHuman de `/Game/Passants/MH` n'en sont que les sources. Famille ajoutée le 27/12, **script pas encore relancé**.
