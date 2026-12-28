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
- `marche` n'a pas de déplacement de racine : la vitesse du personnage doit suivre celle du clip (le joueur : 1,4 m/s, voir plus bas).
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
- Personnages du jeu : les passants n'ont pas été essayés.

## Personnage joué

Les clips calés sur l'ancienne héroïne et leurs scripts (copie d'essai, mesures, vues) ont été supprimés le 28/12/2026 (voir l'historique git).
Les limites de poignet ci-dessous (`poignet_d`, `poignet_fut`, `poignet_charge`) restent disponibles pour un personnage à venir dans `PERSOS` (`blender/armes_base.py`).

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

## Os d'IK des personnages

`unreal/scripts/os_ik.py` ajoute `ik_hand_root/gun/l/r` et `ik_foot_root/l/r` à tout maillage qui a des mains et pas ces os (MetaHumans, passants).
De vrais os sans poids de peau : sommets, expressions, matériaux, physique et données MetaHuman inchangés (vérifié sur le joueur : 342 → 349 os).
À relancer après une reconstruction MetaHuman. `Content/` n'est pas versionné : les fichiers d'origine sont copiés dans `Saved/avant_os_ik/`.

Fait sur le projet du jeu le 27/12/2026 : 41 personnages trouvés, 38 sans les os, tous passés de 342 à 349 os sans autre écart
(les 3 mannequins les avaient déjà) ; bilan dans `Saved/os_ik.json`. Pas encore vérifié en jeu. **Manquaient les passants** : en jeu ils gardent le corps Rocketbox (os « Bip01-… »), que le script sautait sans le dire ; les corps
MetaHuman de `/Game/Passants/MH` n'en sont que les sources. Famille ajoutée le 27/12, **script pas encore relancé**.
