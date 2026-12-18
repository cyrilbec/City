"""Planche de comparaison : colonne gauche = rendu Cycles (out/<ville>/rendu_<vue>.png), colonne droite = capture Unreal (captures/ue_<vue>.png).

    python unreal/scripts/planche.py [dossier des captures] [vues séparées par des virgules] [étiquette des images Unreal]
Écrit planche.png dans le dossier des captures (largeur 1280 par image).
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

RACINE = Path(__file__).resolve().parents[2]
VILLE = RACINE / "out" / "vieux_carre"
caps = Path(sys.argv[1]) if len(sys.argv) > 1 else VILLE / "unreal" / "captures"
vues = (sys.argv[2] if len(sys.argv) > 2 else "rue,angle,square,aerien").split(",")
etiq = ("_" + sys.argv[3]) if len(sys.argv) > 3 else ""
L = 960
lignes = []
for v in vues:
    g, d = VILLE / f"rendu_{v}.png", caps / f"ue_{v}{etiq}.png"
    ims = []
    for f, nom in ((g, "Cycles"), (d, "Unreal")):
        if f.exists():
            im = Image.open(f).convert("RGB")
            im = im.resize((L, round(im.height * L / im.width)))
        else:
            im = Image.new("RGB", (L, L * 9 // 16), (40, 40, 40))
        ImageDraw.Draw(im).text((8, 6), f"{nom} : {v}", fill=(255, 255, 0))
        ims.append(im)
    h = max(i.height for i in ims)
    lignes.append((ims, h))
planche = Image.new("RGB", (2 * L, sum(h for _, h in lignes)))
y = 0
for ims, h in lignes:
    for k, im in enumerate(ims):
        planche.paste(im, (k * L, y))
    y += h
planche.save(caps / "planche.png")
print(caps / "planche.png")
