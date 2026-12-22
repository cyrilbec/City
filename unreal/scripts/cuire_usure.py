"""Cuit les textures du lot graphique 2 (numpy et Pillow, hors Unreal) : python unreal/scripts/cuire_usure.py

  textures/usure/usure.png    1024 x 1024, RVBA, se répète sans couture ; chaque canal est réparti uniformément de 0 à 1 (un seuil de 0,9 couvre donc 10 % de la surface) :
                              R grandes taches, V taches fines, B coulures verticales, A très grandes plaques (reprises d'enduit). Remplace les bruits calculés à chaque pixel de M_Surface.
  textures/paquet/<nom>.png   une image par photo de assets/textures : R = creux (1 : dessus, 0 : fond du joint), V = rugosité, B = hauteur. Même mémoire que la rugosité seule.
Lues par materiaux_ue.py (`textures_de_ville`) ; absentes, le matériau se passe du creux et de la parallaxe.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "out" / "vieux_carre" / "unreal" / "textures"
NOMS = ("painted_plaster_wall", "brick_wall_02", "red_brick_03", "asphalt_02", "concrete_pavement", "stone_pavers", "large_grey_tiles", "herringbone_brick", "concrete_floor_worn_001",
        "grey_roof_tiles_02", "roof_slates_03", "white_planks_clean", "distressed_painted_planks", "weathered_planks", "floor_tiles_02", "rough_plaster_brick_04")


def bruit(n, pente, graine, etire=(1.0, 1.0), coupe=1.0):
    """Bruit périodique par synthèse spectrale (amplitude en f^-pente), ramené à une répartition uniforme."""
    r = np.random.default_rng(graine)
    fy, fx = np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n, indexing="ij")
    f = np.hypot(fx * etire[0], fy * etire[1])
    amp = np.where(f > 0, np.maximum(f, 1e-6) ** -pente, 0.0)
    amp[f < coupe] = 0.0
    x = np.fft.ifft2(np.fft.fft2(r.standard_normal((n, n))) * amp).real
    rang = np.empty(n * n, np.float32)
    rang[np.argsort(x, axis=None)] = np.linspace(0, 1, n * n, dtype=np.float32)
    return rang.reshape(n, n)


def usure():
    n = 1024
    c = [bruit(n, 1.9, 11, coupe=1.5), bruit(n, 1.35, 23, coupe=3), bruit(n, 1.5, 37, etire=(1.0, 11.0), coupe=6), bruit(n, 2.4, 53, coupe=2)]
    (SORTIE / "usure").mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.dstack(c) * 255 + 0.5).astype(np.uint8), "RGBA").save(SORTIE / "usure" / "usure.png")


def paquet(nom):
    d = RACINE / "assets" / "textures" / nom
    if not (d / "disp.jpg").exists() or not (d / "rough.jpg").exists():
        return print("absente :", nom)
    ru = Image.open(d / "rough.jpg").convert("L")
    h = Image.open(d / "disp.jpg").convert("L").resize(ru.size, Image.LANCZOS)
    a = np.asarray(h, np.float32)
    lo, hi = np.percentile(a, (1, 97))
    a = np.clip((a - lo) / max(hi - lo, 4), 0, 1)
    k = ru.width // 512
    creux = np.zeros_like(a)
    # deux rayons de voisinage : le joint et le grain. L'image est entourée d'elle-même pour rester sans couture
    m = 24 * k
    for rayon, poids in ((3 * k, 1.6), (9 * k, 1.9)):
        fl = np.asarray(Image.fromarray((np.pad(a, m, mode="wrap") * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(rayon)), np.float32)[m:-m, m:-m] / 255
        creux = np.maximum(creux, (fl - a) * poids)
    creux = 1 - np.clip(creux - 0.04, 0, 0.8)
    (SORTIE / "paquet").mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.dstack([(creux * 255).astype(np.uint8), np.asarray(ru), (a * 255).astype(np.uint8)]), "RGB").save(SORTIE / "paquet" / f"{nom}.png", compress_level=3)
    print(f"{nom:28} creux moyen {creux.mean():.2f}, 5 % {np.percentile(creux, 5):.2f}")


if __name__ == "__main__":
    usure()
    for n in sys.argv[1:] or NOMS:
        paquet(n)
