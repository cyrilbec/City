"""Planches de captures.

    python tools/histoires/planche.py <dossier> <sortie.jpg> [motif] [colonnes] [largeur] [par_page]   toutes les captures d'un essai
"""
import glob, os, sys
from PIL import Image, ImageDraw, ImageFont


def numero(q):
    n = os.path.basename(q).split("_")[0]
    return int(n) if n.isdigit() else 0


def pages(images, sortie, c, w, par):
    """images : [(fichier, légende, motif ou "")] -> fichiers écrits (sortie.jpg, sortie_2.jpg…)."""
    h = w * 9 // 16
    F = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 15)
    nom, ext = os.path.splitext(str(sortie))
    for vieux in [str(sortie), *glob.glob(glob.escape(nom) + "_[0-9]*" + ext)]:
        if os.path.exists(vieux):
            os.remove(vieux)
    ecrits = []
    for page in range(0, len(images), par):
        ici = images[page:page + par]
        P = Image.new("RGB", (w * c, h * -(-len(ici) // c)), "black")
        for i, (q, t, motif) in enumerate(ici):
            try:
                im = Image.open(q).convert("RGB").resize((w, h), 1)
            except Exception:
                im, motif = Image.new("RGB", (w, h), (60, 0, 0)), motif or "image illisible"
            dr = ImageDraw.Draw(im)
            dr.rectangle((0, 0, dr.textlength(t, font=F) + 8, 19), fill="black")
            dr.text((4, 1), t, font=F, fill=(255, 220, 120))
            if motif:
                dr.rectangle((0, 0, w - 1, h - 1), outline=(255, 40, 40), width=4)
                dr.rectangle((0, h - 20, dr.textlength(motif, font=F) + 8, h), fill=(150, 0, 0))
                dr.text((4, h - 19), motif, font=F, fill="white")
            P.paste(im, (i % c * w, i // c * h))
        f = str(sortie) if page == 0 else f"{nom}_{page // par + 1}{ext}"
        P.save(f, quality=88)
        ecrits.append(f)
    return ecrits


def captures(dossier, motif="*.png"):
    return sorted(glob.glob(os.path.join(glob.escape(str(dossier)), motif)), key=lambda q: (numero(q), q))


def planche(dossier, sortie, motif="*.png", colonnes=3, largeur=640, par_page=0):
    f = captures(dossier, motif)
    if f:
        pages([(q, os.path.basename(q)[:-4], "") for q in f], sortie, colonnes, largeur, par_page or len(f))
    return len(f)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit("usage : planche.py <dossier> <sortie.jpg> [motif] [colonnes] [largeur] [par_page]")
    d, out = a[0], a[1]
    n = planche(d, out, a[2] if len(a) > 2 else "*.png", int(a[3]) if len(a) > 3 else 3,
                int(a[4]) if len(a) > 4 else 640, int(a[5]) if len(a) > 5 else 0)
    if not n:
        sys.exit("aucune image")
    print(n, "images")


if __name__ == "__main__":
    main()
