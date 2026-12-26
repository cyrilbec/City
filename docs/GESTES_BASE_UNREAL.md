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
- `marche` n'a pas de déplacement de racine : la vitesse du personnage doit suivre celle du clip d'Epic.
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
- Personnages du jeu : ils passent par un retargeter (autres proportions), les mains ne tomberont pas juste sans IK de main. À essayer avant
  d'étendre aux autres armes.
