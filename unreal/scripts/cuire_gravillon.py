"""Cuit la tuile de béton lavé ocre de Jackson Square (matériau « aggregate » de blender/photo.py) : 4,2 m de côté, raccordable, 2048 px.
Hors Unreal et hors Blender (numpy + Pillow) : Voronoi périodique (75 cellules par mètre, donc 315 par tuile), couleur par cellule de (.23,.12,.05) à (.56,.34,.165),
joint de dalle de 2 cm au bord de la tuile (couleur (.3,.27,.22)), relief : hauteur = -0,6 x distance au centre de cellule, creux au joint.
    python unreal/scripts/cuire_gravillon.py [dossier de sortie]      (défaut : out/vieux_carre/unreal/textures/aggregate : diff.png, rough.png, nor.png)
La tuile est posée sur le monde par M_Surface (paramètre WorldUV, Echelle = 1/4,2) : les joints tombent tous les 4,2 m comme dans Blender.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

N = 2048
COTE = 4.2
CELL = 315
sortie = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "out" / "vieux_carre" / "unreal" / "textures" / "aggregate"
sortie.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(7)
pts = rng.random((CELL, CELL, 2))                      # point dans chaque cellule
val = rng.random((CELL, CELL))                         # « couleur » aléatoire de la cellule (canal R du Voronoi de Blender)
xs = (np.arange(N) + 0.5) * CELL / N
X, Y = np.meshgrid(xs, xs)                             # [ligne = y, colonne = x] en cellules
cx, cy = np.floor(X).astype(int), np.floor(Y).astype(int)
best = np.full((N, N), 1e9)
bval = np.zeros((N, N))
for dy in (-1, 0, 1):
    for dx in (-1, 0, 1):
        gx, gy = cx + dx, cy + dy
        px = gx + pts[gy % CELL, gx % CELL, 0]
        py = gy + pts[gy % CELL, gx % CELL, 1]
        d = np.hypot(X - px, Y - py)
        m = d < best
        best = np.where(m, d, best)
        bval = np.where(m, val[gy % CELL, gx % CELL], bval)
c0, c1 = np.array([.22, .12, .07]), np.array([.54, .34, .22])      # bleu relevé, rouge baissé (écart avec Cycles : trop jaune, trop saturé)
col = c0 + (c1 - c0) * bval[..., None]
col *= (0.85 + 0.3 * np.random.default_rng(3).random((CELL, CELL))[cy % CELL, cx % CELL])[..., None]      # nuance par cellule (la variation à grande échelle est dans le matériau)
demi = int(round(0.01 / COTE * N))                      # 1 cm de chaque côté : joint de 2 cm
idx = np.arange(N)
bord = (idx < demi) | (idx >= N - demi)
joint = (bord[None, :] | bord[:, None]).astype(float)
col = col * (1 - joint[..., None]) + np.array([.3, .27, .22]) * joint[..., None]
h = -0.6 * best - joint
gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
nx, ny, nz = -gx * 4.0, -gy * 4.0, np.ones_like(h)         # normale « OpenGL » (V vers le haut) : l'axe V de l'image va vers le bas
ny = -ny
l = np.sqrt(nx * nx + ny * ny + nz * nz)
nor = np.stack([nx / l, ny / l, nz / l], -1) * 0.5 + 0.5
srgb = np.where(col <= 0.0031308, col * 12.92, 1.055 * np.power(np.clip(col, 0, None), 1 / 2.4) - 0.055)
Image.fromarray((np.clip(srgb, 0, 1) * 255 + 0.5).astype(np.uint8)).save(sortie / "diff.png")
Image.fromarray((nor * 255 + 0.5).astype(np.uint8)).save(sortie / "nor.png")
Image.fromarray(np.full((N, N, 3), (0, int(0.8 * 255), 0), np.uint8)).resize((64, 64)).save(sortie / "rough.png")    # canal G = rugosité 0,8
print(sortie)
