"""Chemins du dépôt et des logiciels, cherchés une seule fois. Surcharges par variable d'environnement :

    VC_RACINE    racine du dépôt (défaut : deux dossiers au-dessus de ce fichier)
    VC_BLENDER   blender.exe (ou BLENDER) ; défaut : la 5.3 du projet, sinon la plus récente dans C:/Program Files/Blender Foundation, puis le PATH
    VC_UNREAL    dossier du moteur, celui qui contient Engine/ ; défaut : UE_5.9 du dossier « Epic Games » de l'utilisateur

Un logiciel absent ne fait rien échouer à l'import : c'est au moment de le lancer que le chemin manque."""
import os
import shutil
from pathlib import Path

RACINE = Path(os.environ.get("VC_RACINE") or Path(__file__).resolve().parents[2])


def _blender():
    choix = os.environ.get("VC_BLENDER") or os.environ.get("BLENDER")
    if choix:
        return choix
    fondation = Path("C:/Program Files/Blender Foundation")
    voulu = fondation / "Blender 5.3" / "blender.exe"
    if voulu.exists():
        return voulu.as_posix()
    trouves = sorted(fondation.glob("*/blender.exe"))
    return trouves[-1].as_posix() if trouves else shutil.which("blender") or voulu.as_posix()


def _moteur():
    return Path(os.environ.get("VC_UNREAL") or Path.home() / "Epic Games" / "UE_5.9")


BLENDER = _blender()
UNREAL = _moteur()
EDITEUR = UNREAL / "Engine" / "Binaries" / "Win64" / "UnrealEditor.exe"
EDITEUR_CMD = EDITEUR.with_name("UnrealEditor-Cmd.exe")
