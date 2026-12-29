#!/usr/bin/env python3
"""Planche des captures d'essais : python tools/histoire_essais/planche.py <sortie.jpg> <dossier ou motif d'images> ... (3 par ligne)"""
import glob
import sys
from pathlib import Path

from PIL import Image, ImageDraw

L = [Path(f) for m in sys.argv[2:] for f in sorted(glob.glob(m + "/*.jpg" if Path(m).is_dir() else m))]
W, H = 853, 480
im = Image.new("RGB", (W * min(3, len(L)), (H + 22) * ((len(L) + 2) // 3)))
for k, f in enumerate(L):
    x, y = W * (k % 3), (H + 22) * (k // 3)
    im.paste(Image.open(f).resize((W, H)), (x, y + 22))
    ImageDraw.Draw(im).text((x + 6, y + 4), f"{f.parent.name}/{f.stem}", fill="white")
im.save(sys.argv[1], quality=85)
