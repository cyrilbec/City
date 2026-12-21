"""Quartier vivant (chantier M7, voir docs/UNREAL.md, « Quartier vivant (chantier M7) »).

Le comportement est en C++ (greffon VCFoule : VCVivant.cpp, VCRegard.cpp) ; ce script ne fait que préparer les animations qu'il joue.

    VC_M7=anims  UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/vivant.py -nullrhi -unattended -DisablePlugins=VCReglages

`anims` : importe dans /Game/Passants/Animations/<F|M> les clips Rocketbox de `passants.json` qui manquent encore (gestes de parole et
d'écoute `gestic_*`, signes de la main `wave_01`, `wave_02`...), avec la même conduite que foule.py (échelle de la piste root corrigée).
Rien du niveau n'est touché ; les clips déjà importés ne sont pas refaits. Écrit la liste des clips et leur durée dans
out/vieux_carre/unreal/captures/m7_vivant/m7_clips.json.
"""
import json
import os
import sys
from pathlib import Path

import unreal

PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
import foule  # noqa: E402  (ses étapes ne se lancent pas à l'import)

SOUS = [e for e in (os.environ.get("VC_M7") or "anims").split(",") if e]
SORTIE = RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "m7_vivant"
VOULUS = ("gestic_", "wave_", "discussion", "idle_")


def log(*a):
    unreal.log_warning("[vivant] " + " ".join(str(x) for x in a))


def etape_anims():
    inv = foule.lit_json(foule.PASS / "passants.json")
    avant = {s: sum(1 for n in inv["clips"][s] if unreal.EditorAssetLibrary.does_asset_exist(f"{foule.P}/Animations/{s}/A_{s}_{n}")) for s in "FM"}
    foule.importe_animations(inv)
    bilan = {"avant": avant, "clips": {}}
    for s in "FM":
        for n in sorted(inv["clips"][s]):
            if not n.startswith(VOULUS):
                continue
            chemin = f"{foule.P}/Animations/{s}/A_{s}_{n}"
            if not unreal.EditorAssetLibrary.does_asset_exist(chemin):
                bilan["clips"][f"{s}/{n}"] = None
                continue
            a = unreal.load_asset(chemin)
            bilan["clips"][f"{s}/{n}"] = round(a.get_play_length(), 2)
    bilan["apres"] = {s: sum(1 for n in inv["clips"][s] if unreal.EditorAssetLibrary.does_asset_exist(f"{foule.P}/Animations/{s}/A_{s}_{n}")) for s in "FM"}
    SORTIE.mkdir(parents=True, exist_ok=True)
    (SORTIE / "m7_clips.json").write_text(json.dumps(bilan, ensure_ascii=False, indent=1), encoding="utf-8")
    log("clips : avant", avant, "après", bilan["apres"])


if "anims" in SOUS:
    etape_anims()
log("terminé")
