# tools/histoires/planche.py <dossier> <sortie.jpg> [motif] [colonnes] [largeur] [par_page] : captures d'un essai sur une image (ou des pages sortie_2.jpg…).
import sys, glob, os
from PIL import Image, ImageDraw, ImageFont
if len(sys.argv) < 3:
    sys.exit("usage : planche.py <dossier> <sortie.jpg> [motif] [colonnes] [largeur] [par_page]")
d, out = sys.argv[1], sys.argv[2]
motif = sys.argv[3] if len(sys.argv) > 3 else "*.png"
c = int(sys.argv[4]) if len(sys.argv) > 4 else 3
w = int(sys.argv[5]) if len(sys.argv) > 5 else 640
h = w * 9 // 16
par = int(sys.argv[6]) if len(sys.argv) > 6 else 0                      # images par page (0 : une seule)
f = sorted(glob.glob(os.path.join(d, motif)), key=lambda q: (int(os.path.basename(q).split("_")[0]) if os.path.basename(q).split("_")[0].isdigit() else 0, q))
if not f:
    sys.exit("aucune image")
F = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 15)
par = par or len(f)
for page in range(0, len(f), par):
    ici = f[page:page + par]
    P = Image.new("RGB", (w * c, h * -(-len(ici) // c)), "black")
    for i, q in enumerate(ici):
        im = Image.open(q).convert("RGB").resize((w, h), 1)
        dr = ImageDraw.Draw(im)
        t = os.path.basename(q)[:-4]
        dr.rectangle((0, 0, dr.textlength(t, font=F) + 8, 19), fill="black")
        dr.text((4, 1), t, font=F, fill=(255, 220, 120))
        P.paste(im, (i % c * w, i // c * h))
    nom, ext = os.path.splitext(out)
    P.save(out if page == 0 else f"{nom}_{page // par + 1}{ext}", quality=88)
print(len(f), "images")
