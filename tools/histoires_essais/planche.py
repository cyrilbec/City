# planche.py <dossier> <sortie> [motif] [colonnes] [largeur]
import sys, glob, os
from PIL import Image, ImageDraw, ImageFont
d, out = sys.argv[1], sys.argv[2]
motif = sys.argv[3] if len(sys.argv) > 3 else "*.png"
c = int(sys.argv[4]) if len(sys.argv) > 4 else 3
w = int(sys.argv[5]) if len(sys.argv) > 5 else 640
h = w * 9 // 16
f = sorted(glob.glob(os.path.join(d, motif)))
P = Image.new("RGB", (w * c, h * -(-len(f) // c)), "black")
F = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 15)
for i, q in enumerate(f):
    im = Image.open(q).convert("RGB").resize((w, h), 1)
    dr = ImageDraw.Draw(im); t = os.path.basename(q)[:-4]
    dr.rectangle((0, 0, dr.textlength(t, font=F) + 8, 19), fill="black"); dr.text((4, 1), t, font=F, fill=(255, 220, 120))
    P.paste(im, (i % c * w, i // c * h))
P.save(out, quality=88); print(len(f), "images")
