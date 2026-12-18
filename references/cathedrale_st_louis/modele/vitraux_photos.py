"""Textures de vitraux tirées des photos fournies par l'utilisateur (references/cathedrale_st_louis/vitraux/, source non précisée).

    python modele/vitraux_photos.py            # écrit modele/textures/vitrail_p<k>[m]_lat.png (k = 1 à 5 ; m = miroir)

Pour chaque photo : on redresse le verre (homographie d'après les quatre coins du verre, relevés à la main sur la photo, voir PHOTOS : le haut est
un point de l'arc prolongé jusqu'au sommet), on recadre au verre seul (sans mur ni embrasure), on égalise l'exposition (le 98e centile de la luminance
passe à 0,93 ; saturation un peu relevée : le verre est rétroéclairé), et on écrit la taille des vitraux des bas-côtés (1,5 x 3,8 m). Alpha = 1 dans le plein cintre, 0 en dehors (les plombs et barlotières sont déjà sombres dans l'image).
Chaque image existe aussi en miroir (`m`) : les baies voisines ne montrent jamais deux fois la même vue.
Rien n'est téléchargé : seules les photos du dossier `vitraux/` servent. Reproductible (aucun tirage aléatoire).
"""
import math
import os
from pathlib import Path

import numpy as np
from PIL import Image

ICI = Path(__file__).resolve().parent
PHOTOS_DIR = ICI.parent / "vitraux"
SORTIE = ICI / "textures"

# (fichier, (haut-gauche, haut-droit, bas-droit, bas-gauche) en pixels de la photo, ce que montre la scène)
PHOTOS = [
    ("2.2-St.-Louis-Cathedral-019.jpg", ((132, 75), (537, 75), (672, 1000), (5, 1000)), "couronnement de saint Louis"),
    ("IMG_1165.webp", ((55, 30), (532, 30), (545, 815), (45, 815)), "scène devant un bouclier (verre sans cintre : la photo est un gros plan)"),
    ("IMG_7601.JPG", ((110, 25), (322, 25), (336, 548), (93, 548)), "saint Louis soignant un malade"),
    ("images (1).jpg", ((75, 5), (313, 5), (326, 498), (60, 498)), "consécration"),
    ("images.jpg", ((115, 38), (352, 38), (376, 598), (98, 598)), "cortège funèbre"),
]
TAILLES = {"lat": (1.5, 3.8)}      # largeur, hauteur du verre (m) : bas-côtés seulement (les galeries ont du verre pâle, `textures_peintes.vitrail_galerie`, comme sur la photo du premier étage)
PX_M = 260                                              # pixels par mètre de largeur


def homographie(src, dst):
    """Coefficients (a..h) de la transformation dst -> src pour Image.transform(PERSPECTIVE)."""
    A, b = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        b += [u, v]
    return np.linalg.solve(np.asarray(A, float), np.asarray(b, float)).tolist()


def redresse(im, coins, w, h):
    W, H = int(round(w * PX_M)), int(round(h * PX_M))
    c = homographie(coins, [(0, 0), (W, 0), (W, H), (0, H)])
    return im.transform((W, H), Image.PERSPECTIVE, c, Image.BICUBIC)


def egalise(a):
    """a : (H, W, 3) float [0, 1]. Exposition : 98e centile de luminance -> 0,93 ; saturation x 1,12."""
    lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    p98 = float(np.percentile(lum, 98))
    a = np.clip(a * (0.93 / max(p98, 0.2)), 0, 1)
    g = (a @ np.array([0.2126, 0.7152, 0.0722], np.float32))[..., None]
    return np.clip(g + (a - g) * 1.12, 0, 1)


def masque_cintre(W, H):
    """1 dans le plein cintre (rectangle surmonté d'un demi-cercle de rayon W/2), bords adoucis sur 1 pixel."""
    x = (np.arange(W)[None, :] + 0.5) - W / 2
    y = (np.arange(H)[:, None] + 0.5)
    r = W / 2
    d = np.where(y < r, r - np.hypot(x, r - y), r - np.abs(x))          # distance (px) au bord vers l'intérieur
    return np.clip(d + 0.5, 0, 1)


def main():
    SORTIE.mkdir(exist_ok=True)
    for k, (f, coins, _) in enumerate(PHOTOS, 1):
        im = Image.open(PHOTOS_DIR / f).convert("RGB")
        for t, (w, h) in TAILLES.items():
            r = redresse(im, coins, w, h)
            a = egalise(np.asarray(r, np.float32) / 255.0)
            al = masque_cintre(a.shape[1], a.shape[0])[..., None]
            rgba = np.concatenate([a, al], axis=2)
            for suffixe, img in (("", rgba), ("m", rgba[:, ::-1])):
                out = SORTIE / f"vitrail_p{k}{suffixe}_{t}.png"
                Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(out, optimize=True)
        print("photo", k, f)


if __name__ == "__main__":
    main()
