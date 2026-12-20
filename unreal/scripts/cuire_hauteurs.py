"""[Remplacé en V13 : materiaux_ue.py emploie désormais les vraies cartes disp.jpg, ce script n'est plus appelé] Cuit les cartes de hauteur (déplacement Nanite) des photos de assets/textures : il n'y en a pas (diff, rough, nor seulement), on les retrouve en intégrant la carte de normales.
Hors Unreal et hors Blender (numpy + Pillow) : intégration de Frankot-Chellappa (FFT) des pentes dh/dx = -nx/nz, dh/dy = -ny/nz ; les photos se raccordent, la périodicité de la FFT convient.
Normales Poly Haven (OpenGL, vert vers le haut de l'image). Hauteur ramenée à 0..1 (percentiles 0,5 et 99,5 % : une rayure isolée ne tasse pas la plage), 8 bits, 0,5 = niveau moyen.
    python unreal/scripts/cuire_hauteurs.py [dossier de sortie]      (défaut : out/vieux_carre/unreal/textures/hauteur : <nom>.png)
Importées par materiaux_ue.textures_de_ville (clé "H") ; lues par M_SurfaceRelief (paramètre TexH).
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

RACINE = Path(__file__).resolve().parents[2]
NOMS = ("red_brick_03", "stone_pavers", "herringbone_brick", "concrete_pavement", "concrete_floor_worn_001", "painted_plaster_wall", "rough_plaster_brick_04", "brick_wall_02", "large_grey_tiles")
sortie = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "out" / "vieux_carre" / "unreal" / "textures" / "hauteur"
sortie.mkdir(parents=True, exist_ok=True)


def hauteur(chemin):
    n = np.asarray(Image.open(chemin).convert("RGB"), dtype=np.float64) / 255.0 * 2.0 - 1.0
    nz = np.maximum(n[..., 2], 0.2)
    p = -n[..., 0] / nz                                  # dh/dx (x vers la droite)
    q = n[..., 1] / nz                                   # dh/dy (y vers le bas de l'image) : le vert pointe vers le haut
    h, w = p.shape
    kx = np.fft.fftfreq(w) * 2.0 * np.pi
    ky = np.fft.fftfreq(h) * 2.0 * np.pi
    KX, KY = np.meshgrid(kx, ky)
    k2 = KX ** 2 + KY ** 2
    k2[0, 0] = 1.0
    H = (-1j * KX * np.fft.fft2(p) - 1j * KY * np.fft.fft2(q)) / k2
    H[0, 0] = 0.0
    z = np.real(np.fft.ifft2(H))
    lo, hi = np.percentile(z, (0.5, 99.5))
    return np.clip((z - lo) / max(hi - lo, 1e-9), 0.0, 1.0)


for nom in NOMS:
    src = RACINE / "assets" / "textures" / nom / "nor.jpg"
    if not src.exists():
        print("absent :", nom)
        continue
    z = hauteur(src)
    Image.fromarray((z * 255.0 + 0.5).astype(np.uint8), "L").save(sortie / f"{nom}.png")
    print(nom, "moyenne", round(float(z.mean()), 3), "écart", round(float(z.std()), 3))
