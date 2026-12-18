"""Atlas des pièces derrière les vitres (matériau M_Verre) : cuit par numpy, sans Blender ni Unreal ni carte graphique.
    python unreal/scripts/cuire_pieces.py            -> out/vieux_carre/unreal/textures/pieces/atlas.png (2048 x 2048, linéaire)
L'étape `materiaux` l'importe (T_pieces) et M_Verre le lit : la pièce reste calculée en perspective dans le matériau (murs, sol, plafond, fond, meuble),
l'atlas ne donne que ce qui s'y plaque. 4 x 4 cases de 512 px :
    lignes 0 et 1 : 8 murs (4 m de large, hauteur de la pièce étirée sur la case ; v = 0 en haut) ;
    ligne 2       : 4 sols (2 m x 2 m) : grandes lames, lames étroites, damier de marbre, carreaux de terre cuite ;
    ligne 3       : 4 plafonds (2 m x 2 m) : plâtre taché, caissons, tôle emboutie, plâtre avec fissures.
Canaux : R = éclairement/relief du motif (0,86 = plâtre neuf), G = masque d'accent (lambris, rayures, briques, bordure de carreaux : le matériau y met
une autre couleur), B = masque de boiseries et carreaux blancs (plinthe, corniche, moulure, carrelage : couleur blanc cassé).
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

N = 512
SORTIE = Path(__file__).resolve().parents[2] / "out" / "vieux_carre" / "unreal" / "textures" / "pieces"
RNG = np.random.default_rng(20241218)


def pnoise(cx, cy, seed, h=N, w=N):
    """Bruit de valeurs périodique (cx x cy cellules), interpolation lissée, sur h x w pixels."""
    r = np.random.default_rng(seed)
    g = r.random((cy, cx))
    y = np.arange(h) / h * cy
    x = np.arange(w) / w * cx
    y0, x0 = np.floor(y).astype(int), np.floor(x).astype(int)
    fy, fx = y - y0, x - x0
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    y0, y1, x0, x1 = y0 % cy, (y0 + 1) % cy, x0 % cx, (x0 + 1) % cx
    a = g[y0][:, x0] * (1 - fx) + g[y0][:, x1] * fx
    b = g[y1][:, x0] * (1 - fx) + g[y1][:, x1] * fx
    return a * (1 - fy)[:, None] + b * fy[:, None]


def fbm(seed, base=4, niv=5, ax=1.0, ay=1.0):
    t, a, s = 0.0, 1.0, 0.0
    for i in range(niv):
        t = t + a * pnoise(max(1, int(base * ax * 2 ** i)), max(1, int(base * ay * 2 ** i)), seed + i)
        s += a
        a *= 0.5
    return t / s


def grille():
    """X (m, 0..4, vers la droite), Y (m, 0..3,2, 0 en haut de la case : image), pour les murs."""
    px = (np.arange(N) + 0.5) / N
    X = np.tile(px[None, :] * 4.0, (N, 1))
    Y = np.tile(px[:, None] * 3.2, (1, N))
    return X, Y


def fr(a):
    return a - np.floor(a)


def bande(v, a, b, flou=0.004):
    """1 entre a et b (bords doux)."""
    return np.clip((v - a) / flou, 0, 1) * np.clip((b - v) / flou, 0, 1)


def mur(style, seed):
    X, Y = grille()
    z = 3.2 - Y                                            # hauteur au-dessus du sol (m)
    R = 0.86 + 0.07 * (fbm(seed, 3, 5) - 0.5) * 2.0 + 0.02 * (RNG.random((N, N)) - 0.5)
    G = np.zeros((N, N))
    B = np.zeros((N, N))
    # taches et coulures d'humidité : plus sombres en bas et en haut
    tache = np.clip((fbm(seed + 50, 2, 5, 1, 2) - 0.55) * 3.0, 0, 1)
    coul = np.clip((fbm(seed + 70, 14, 3, 1, 0.12) - 0.55) * 3.5, 0, 1) * np.clip((z - 1.0) / 2.2, 0, 1)
    R = R * (1 - 0.16 * tache) * (1 - 0.2 * coul)
    R = R * (1 - 0.18 * np.clip(1 - z / 0.9, 0, 1) * fbm(seed + 90, 6, 4))        # remontées d'humidité au pied
    plinthe = bande(z, 0.0, 0.16)
    if style == 1:                                         # lambris à panneaux jusqu'à 1 m, plâtre au-dessus
        G = bande(z, 0.0, 1.0)
        fx, fz = fr(X / 0.8), z
        pan = bande(fx, 0.12, 0.88, 0.004) * bande(fz, 0.24, 0.86, 0.004)
        cadre = bande(fx, 0.09, 0.91, 0.004) * bande(fz, 0.21, 0.89, 0.004) - pan
        R = R * (1 - 0.30 * cadre) * (1 + 0.1 * pan)
        R = R * (1 - 0.25 * bande(fz, 0.86, 0.89, 0.003))
        B = np.maximum(B, bande(z, 0.99, 1.08, 0.003))        # tablette
        B = np.maximum(B, bande(z, 0.0, 0.17))
    elif style == 2:                                       # papier peint rayé
        s = fr(X / 0.2)
        G = bande(s, 0.0, 0.5, 0.01) * bande(z, 0.17, 3.0, 0.004)
        R = R * (1 - 0.06 * bande(s, 0.5, 0.56, 0.01))
        # petit motif floral à la bande
        R = R * (1 - 0.08 * G * (fbm(seed + 3, 32, 2) > 0.62))
        B = np.maximum(B, bande(z, 0.0, 0.17))
    elif style == 3:                                       # papier peint à losanges (damassé)
        fx, fz = fr(X / 0.4) - 0.5, fr(z / 0.5) - 0.5
        losange = (np.abs(fx) * 1.25 + np.abs(fz)) < 0.3
        point = (np.abs(fx) ** 2 + np.abs(fz) ** 2) < 0.012
        fx2, fz2 = fr(X / 0.4 + 0.5) - 0.5, fr(z / 0.5 + 0.5) - 0.5
        pt2 = (fx2 ** 2 + fz2 ** 2) < 0.02
        G = np.maximum(losange * 0.8, np.maximum(point, pt2)) * bande(z, 0.17, 3.0, 0.004)
        R = R * (1 - 0.05 * losange)
        B = np.maximum(B, bande(z, 0.0, 0.17))
    elif style == 4:                                       # brique apparente jusqu'à 2,3 m
        ht, lg = 0.067, 0.215
        rang = np.floor(z / ht)
        decal = (rang % 2) * lg * 0.5
        bx = fr((X + decal) / lg)
        bz = fr(z / ht)
        mortier = (bx < 0.04) | (bz < 0.1)
        id_b = np.floor((X + decal) / lg) * 7.3 + rang * 3.1
        var = 0.62 + 0.38 * fr(np.sin(id_b * 12.9898) * 43758.5453)
        R = np.where(mortier, 0.5, R * var * 0.95)
        G = bande(z, 0.0, 2.3, 0.01)
        B = np.maximum(B, bande(z, 0.0, 0.17) * 0)
        R = np.where(z > 2.3, 0.86 + 0.06 * (fbm(seed, 3, 5) - 0.5) * 2, R)
        B = np.maximum(B, bande(z, 2.3, 2.4, 0.004))
    elif style == 5:                                       # carreaux blancs jusqu'à 1,5 m, bordure colorée
        ht, lg = 0.075, 0.15
        rang = np.floor(z / ht)
        bx = fr((X + (rang % 2) * lg * 0.5) / lg)
        bz = fr(z / ht)
        joint = (bx < 0.04) | (bz < 0.07)
        tiles = z < 1.5
        R = np.where(tiles, np.where(joint, 0.45, 0.95 - 0.03 * fr(np.sin((np.floor((X + (rang % 2) * lg * 0.5) / lg) * 5.7 + rang * 2.3) * 12.989) * 4375.5)), R)
        B = np.where(tiles & ~joint, 1.0, B)
        G = bande(z, 1.35, 1.43, 0.003)
        B = np.where(G > 0.5, 0, B)
        B = np.maximum(B, bande(z, 1.5, 1.56, 0.003))
    elif style == 6:                                       # plâtre écaillé : la brique et le lattis apparaissent
        patch = np.clip((fbm(seed + 11, 3, 5, 1, 1.3) - 0.52 + 0.25 * np.clip(1 - z / 1.6, 0, 1)) * 14.0, 0, 1)
        ht, lg = 0.067, 0.215
        rang = np.floor(z / ht)
        bx = fr((X + (rang % 2) * lg * 0.5) / lg)
        bz = fr(z / ht)
        id_b = np.floor((X + (rang % 2) * lg * 0.5) / lg) * 7.3 + rang * 3.1
        var = 0.6 + 0.4 * fr(np.sin(id_b * 12.9898) * 43758.5453)
        br = np.where((bx < 0.04) | (bz < 0.1), 0.5, var * 0.9)
        bord = np.clip(patch * (1 - patch) * 4.0, 0, 1)
        R = R * (1 - patch) + br * patch
        R = R * (1 - 0.3 * bord)
        G = (patch > 0.5).astype(float)
        B = np.maximum(B, bande(z, 0.0, 0.17) * (1 - G))
    elif style == 7:                                       # lambris de planches à baguette (rainures) jusqu'à 1,25 m
        s = fr(X / 0.075)
        rain = bande(s, 0.0, 0.1, 0.01)
        R = np.where(z < 1.25, R * (1 - 0.45 * rain) * (0.95 + 0.1 * pnoise(53, 3, seed + 5)), R)
        G = bande(z, 0.0, 1.25, 0.004)
        B = np.maximum(B, bande(z, 1.25, 1.33, 0.003))
        B = np.maximum(B, bande(z, 0.0, 0.17) * 0)
    else:                                                  # plâtre uni, plinthe, corniche
        B = np.maximum(B, bande(z, 0.0, 0.17))
    # corniche et filet sous le plafond
    haut = 3.2 - z
    B = np.maximum(B, bande(haut, 0.0, 0.14))
    R = np.where(haut < 0.14, 0.9 - 0.25 * bande(haut, 0.09, 0.14, 0.004) + 0.1 * bande(haut, 0.0, 0.03, 0.004), R)
    R = R * (1 - 0.35 * bande(haut, 0.14, 0.17, 0.006))
    # ombre portée de la plinthe
    R = R * (1 - 0.35 * bande(z, 0.17, 0.2, 0.01) * (style != 5))
    return np.clip(R, 0, 1), np.clip(G, 0, 1), np.clip(B, 0, 1)


def sol(style, seed):
    px = (np.arange(N) + 0.5) / N * 2.0
    X, Y = np.meshgrid(px, px)
    R = 0.85 + 0.1 * (fbm(seed, 4, 5) - 0.5) * 2
    G = np.zeros((N, N))
    B = np.zeros((N, N))
    if style == 0:                                         # grandes lames (18 cm)
        larg = 0.18
        rang = np.floor(Y / larg)
        decal = fr(np.sin(rang * 91.7) * 437.58) * 1.7
        lon = 1.1
        bx = fr((X + decal) / lon)
        idp = rang * 13.0 + np.floor((X + decal) / lon) * 3.7
        var = 0.7 + 0.3 * fr(np.sin(idp * 12.9898) * 43758.5453)
        grain = pnoise(6, 160, seed + 9) * 0.5 + 0.5 * pnoise(12, 320, seed + 10)
        R = var * (0.78 + 0.28 * grain)
        jeu = (fr(Y / larg) < 0.035) | (bx < 0.006) | (bx > 0.994)
        R = np.where(jeu, 0.22, R)
    elif style == 1:                                       # lames étroites (7 cm) usées
        larg = 0.07
        rang = np.floor(Y / larg)
        decal = fr(np.sin(rang * 41.3) * 937.7) * 1.9
        lon = 0.9
        bx = fr((X + decal) / lon)
        idp = rang * 7.0 + np.floor((X + decal) / lon) * 5.1
        var = 0.62 + 0.38 * fr(np.sin(idp * 12.9898) * 43758.5453)
        grain = pnoise(4, 300, seed + 9) * 0.6 + 0.4 * pnoise(9, 600, seed + 10)
        usure = pnoise(3, 3, seed + 15)
        R = var * (0.75 + 0.3 * grain) * (0.8 + 0.3 * usure)
        jeu = (fr(Y / larg) < 0.05) | (bx < 0.01) | (bx > 0.99)
        R = np.where(jeu, 0.18, R)
    elif style == 2:                                       # damier de marbre 50 cm
        cx, cy = np.floor(X / 0.5), np.floor(Y / 0.5)
        sombre = ((cx + cy) % 2) == 1
        veines = np.abs(np.sin((X * 5.0 + 3.0 * fbm(seed + 2, 3, 5) * 6.0) * 2.5)) ** 18
        R = np.where(sombre, 0.35 + 0.1 * fbm(seed + 3, 5, 4), 0.95 - 0.1 * veines - 0.05 * fbm(seed + 4, 4, 4))
        joint = (fr(X / 0.5) < 0.012) | (fr(Y / 0.5) < 0.012)
        R = np.where(joint, 0.25, R)
        G = sombre.astype(float)
    else:                                                  # carreaux de terre cuite 30 cm
        cx, cy = np.floor(X / 0.3), np.floor(Y / 0.3)
        idp = cx * 3.7 + cy * 11.3
        var = 0.7 + 0.3 * fr(np.sin(idp * 12.9898) * 43758.5453)
        R = var * (0.82 + 0.18 * fbm(seed + 5, 12, 4)) * 0.95
        joint = (fr(X / 0.3) < 0.03) | (fr(Y / 0.3) < 0.03)
        R = np.where(joint, 0.32, R)
    return np.clip(R, 0, 1), G, B


def plafond(style, seed):
    px = (np.arange(N) + 0.5) / N * 2.0
    X, Y = np.meshgrid(px, px)
    R = 0.88 + 0.06 * (fbm(seed, 3, 5) - 0.5) * 2.0
    G = np.zeros((N, N))
    B = np.zeros((N, N))
    tache = np.clip((fbm(seed + 20, 2, 5) - 0.55) * 3.0, 0, 1)
    R = R * (1 - 0.18 * tache)
    if style == 1:                                         # caissons de 90 cm
        fx, fy = fr(X / 1.0), fr(Y / 1.0)
        cais = bande(fx, 0.1, 0.9, 0.006) * bande(fy, 0.1, 0.9, 0.006)
        cadre = bande(fx, 0.06, 0.94, 0.006) * bande(fy, 0.06, 0.94, 0.006) - cais
        R = R * (1 - 0.25 * cadre) * (1 - 0.06 * cais)
        B = np.maximum(B, cadre)
    elif style == 2:                                       # tôle emboutie 15 cm
        fx, fy = fr(X / 0.15) - 0.5, fr(Y / 0.15) - 0.5
        d = np.sqrt(fx * fx + fy * fy)
        R = 0.75 + 0.2 * np.cos(np.clip(d / 0.5, 0, 1) * np.pi * 2) * (d < 0.3) - 0.2 * ((np.abs(fx) > 0.46) | (np.abs(fy) > 0.46))
        R = R * (0.9 + 0.1 * fbm(seed, 5, 4))
        G = np.zeros((N, N))
    elif style == 3:                                       # plâtre fissuré
        crack = np.abs(fbm(seed + 31, 4, 4) - 0.5) < 0.006
        R = R * np.where(crack, 0.5, 1.0)
    return np.clip(R, 0, 1), G, B


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    atlas = np.zeros((4 * N, 4 * N, 3), dtype=np.float32)
    for k in range(8):
        r, g, b = mur(k, 100 + k * 13)
        c, l = k % 4, k // 4
        atlas[l * N:(l + 1) * N, c * N:(c + 1) * N] = np.stack([r, g, b], -1)
    for k in range(4):
        r, g, b = sol(k, 200 + k * 17)
        atlas[2 * N:3 * N, k * N:(k + 1) * N] = np.stack([r, g, b], -1)
        r, g, b = plafond(k, 300 + k * 19)
        atlas[3 * N:4 * N, k * N:(k + 1) * N] = np.stack([r, g, b], -1)
    img = Image.fromarray((np.clip(atlas, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    img.save(SORTIE / "atlas.png")
    print("écrit", SORTIE / "atlas.png")
    # aperçu : R en gris, accents en couleur
    apercu = np.stack([atlas[..., 0] * (1 - atlas[..., 1] * 0.0), atlas[..., 0] * (1 - 0.5 * atlas[..., 1]) + 0.2 * atlas[..., 1], atlas[..., 0] * (1 - 0.5 * atlas[..., 1]) * (1 - 0.3 * atlas[..., 2]) + 0.4 * atlas[..., 2]], -1)
    Image.fromarray((np.clip(apercu, 0, 1) * 255).astype(np.uint8)).resize((1024, 1024), Image.LANCZOS).save(SORTIE / "apercu.png")


if __name__ == "__main__":
    main()
