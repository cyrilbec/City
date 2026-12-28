"""Planche de contrôle d'une passe de `blender/armes_base.py` : une ligne par geste et par vue (python tools/armes_base_planche.py 1 [personnage])."""
import sys
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw

DOSSIER = Path(__file__).resolve().parent.parent / "out" / "pilote_carabine" / (sys.argv[2] if len(sys.argv) > 2 else "") / "passes" / f"p{sys.argv[1]}"
lignes = defaultdict(list)
for f in sorted((DOSSIER / "film").glob("*.png")):
    geste, vue, _ = f.stem.split("__")
    lignes[(geste, vue)].append(f)
for geste in sorted({g for g, _ in lignes}):
    rangs = [(k, v) for k, v in sorted(lignes.items()) if k[0] == geste]
    cote = 300
    planche = Image.new("RGB", (cote * len(rangs[0][1]), cote * len(rangs)), "black")
    dessin = ImageDraw.Draw(planche)
    for y, ((g, vue), images) in enumerate(rangs):
        for x, f in enumerate(images):
            planche.paste(Image.open(f).convert("RGB").resize((cote, cote)), (x * cote, y * cote))
        dessin.text((6, y * cote + 4), f"{g} {vue}", fill="yellow")
    planche.save(DOSSIER / f"planche_{geste}.png")
    print(DOSSIER / f"planche_{geste}.png")
