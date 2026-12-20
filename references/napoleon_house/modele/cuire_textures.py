"""Textures de l'interieur du Napoleon pour Unreal : enduit ecaille, carreaux, planches, bois. Calculees (numpy, graines fixes, jamais une photo).

Les materiaux de Blender (mat_salles.py) sont des noeuds procedurals sur les coordonnees d'objet : Unreal n'en lit que la couleur moyenne.
Ce script cuit en images les quatre qui comptent (surface des murs, sol, plafond, solives et bois sombres), reperiodisees pour se repeter sans
couture ; blender/export_unreal.py donne aux faces sans UV une projection « boite » dont l'echelle (metres par repetition) est UV_NAP.

    python references/napoleon_house/modele/cuire_textures.py        -> modele/textures/*.png

enduit_C 2048 (2,4 m) ; carreaux_C / carreaux_R / carreaux_N 1024 (1,28 m : 4 x 4 motifs de 32 cm = 2 x 2 carreaux de 16 cm sur la diagonale) ;
planches_C 1024 (1 m : 5 planches de 20 cm) ; bois_C 512 (veine, a teinter) ; solive_C idem avec les noeuds du bois.
"""
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(ICI, "textures")


def png(chemin, a):
    """Ecrit un PNG 8 bits (a : tableau float 0..1, 2 ou 3 canaux) sans dependance : Blender n'est pas necessaire."""
    import struct
    import zlib
    a = np.clip(np.asarray(a, np.float32), 0, 1)
    if a.ndim == 2:
        a = a[..., None]
    h, w, c = a.shape
    typ = {1: 0, 3: 2, 4: 6}[c]
    brut = (a * 255 + 0.5).astype(np.uint8)
    lignes = b"".join(b"\x00" + brut[i].tobytes() for i in range(h))

    def bloc(t, d):
        x = struct.pack(">I", len(d)) + t + d
        return x + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(chemin, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, typ, 0, 0, 0)) + bloc(b"IDAT", zlib.compress(lignes, 6)) + bloc(b"IEND", b""))


def bruit(n, beta, rnd):
    """Bruit periodique n x n, spectre en 1/f^beta (0 : blanc, 2 : nuageux), normalise 0..1."""
    f = np.fft.fftfreq(n)
    r = np.sqrt(f[:, None] ** 2 + f[None, :] ** 2)
    r[0, 0] = 1.0
    spec = (rnd.normal(size=(n, n)) + 1j * rnd.normal(size=(n, n))) / r ** (beta / 2)
    spec[0, 0] = 0
    a = np.fft.ifft2(spec).real
    a -= a.min()
    return a / max(a.max(), 1e-9)


def seuil(a, lo, hi):
    return np.clip((a - lo) / (hi - lo), 0, 1)


def melange(t, a, b):
    return a * (1 - t[..., None]) + b * t[..., None]


def enduit(n=2048, graine=11):
    """Creme gris sale ; ecailles qui decouvrent un fond brun-orange et, plus rarement, de la brique ; haut plus sombre n'est pas cuit (position)."""
    r = np.random.default_rng(graine)
    grand, moyen, fin, micro = bruit(n, 2.6, r), bruit(n, 2.2, r), bruit(n, 1.8, r), bruit(n, 1.0, r)
    forme = 0.5 * grand + 0.35 * moyen + 0.25 * fin
    plaques = seuil(forme, 0.60, 0.625)                 # ecailles
    points = seuil(micro, 0.72, 0.77) * 0.8
    ecaille = np.maximum(plaques, points)
    var = bruit(n, 2.0, r)
    creme = melange(var, np.array((0.58, 0.54, 0.45)), np.array((0.76, 0.72, 0.62)))
    fond = melange(bruit(n, 2.4, r), np.array((0.27, 0.19, 0.13)), np.array((0.50, 0.38, 0.27)))
    # brique : rangs de 6,5 cm, joints de 2,5 mm, dans les plus grandes ecailles
    y, x = np.mgrid[0:n, 0:n] / n * 2.4
    rang = np.floor(y / 0.075)
    xb = (x + (rang % 2) * 0.11) % 0.22
    yb = y % 0.075
    joint = ((xb < 0.012) | (yb < 0.012)).astype(np.float32)
    ton = r.random((int(2.4 / 0.075) + 2, 24))[np.minimum(rang.astype(int), int(2.4 / 0.075) + 1), np.minimum((((x + (rang % 2) * 0.11) // 0.22) % 24).astype(int), 23)]
    brique = melange(ton, np.array((0.33, 0.12, 0.08)), np.array((0.48, 0.20, 0.13)))
    brique = melange(joint, brique, np.array((0.5, 0.47, 0.4)))
    zone_brique = plaques * seuil(bruit(n, 2.8, r), 0.62, 0.68)
    col = melange(ecaille, creme, fond)
    col = melange(zone_brique, col, brique)
    sal = seuil(bruit(n, 2.6, r), 0.35, 0.7) * 0.45                 # taches d'humidite et de nicotine
    col = melange(sal, col, col * np.array((0.55, 0.45, 0.32)))
    fine = 0.93 + 0.14 * bruit(n, 0.6, r)
    return np.clip(col * fine[..., None], 0, 1)


def carreaux(n=1024, graine=5):
    """Carreaux de 16 cm poses en diagonale, clairs et sombres, joints sombres, usure et saleté ; rend (couleur, rugosite, normale)."""
    r = np.random.default_rng(graine)
    y, x = np.mgrid[0:n, 0:n] / n * 1.28
    c = 0.16
    # repere tourne de 45 degres : un carreau est un carre de 16 cm
    u = (x + y) / np.sqrt(2)
    v = (y - x) / np.sqrt(2)
    iu, iv = np.floor(u / c), np.floor(v / c)
    fu, fv = (u / c) % 1.0, (v / c) % 1.0
    # le motif est periodique en x et y de 0,32 m : on tire un ton par cellule du motif periodique (indices de la cellule modulo 4 sur le damier de 32 cm)
    cellule = (np.floor((x + y) / 0.32 * 2).astype(int) % 8) * 8 + (np.floor((y - x) / 0.32 * 2).astype(int) % 8)
    tons = r.random(64)
    t = tons[cellule]
    clair = ((iu + iv) % 2 == 0)
    base = np.where(clair[..., None], np.array((0.52, 0.47, 0.38)), np.array((0.21, 0.16, 0.12)))
    base = base * (0.78 + 0.4 * t)[..., None]
    jl = np.minimum.reduce([fu, 1 - fu, fv, 1 - fv])
    joint = seuil(0.045 - jl, 0.0, 0.03)
    usure = seuil(bruit(n, 2.4, r), 0.5, 0.7)
    sale = seuil(bruit(n, 2.8, r), 0.35, 0.75)
    col = melange(joint, base, np.array((0.07, 0.055, 0.04)))
    col = melange(usure * 0.6, col, col * 0.62 + np.array((0.04, 0.035, 0.03)))
    col = melange(sale * 0.45, col, col * np.array((0.7, 0.62, 0.5)))
    rug = np.clip(0.55 + 0.35 * usure + 0.1 * joint, 0, 1)
    h = (1 - joint) * 0.5 + 0.02 * bruit(n, 1.2, r)
    gy, gx = np.gradient(h * 6)
    nv = np.stack([-gx * 8, gy * 8, np.ones_like(h)], axis=-1)           # V de l'image vers le bas : le vert est inverse comme les autres normales du projet
    nv /= np.linalg.norm(nv, axis=-1, keepdims=True)
    return np.clip(col, 0, 1), rug, np.clip(nv * 0.5 + 0.5, 0, 1)


def planches(n=1024, graine=9):
    """Planches de 20 cm (5 par metre, dans le sens de v), brun roux, veines, joints sombres, taches de peinture ancienne."""
    r = np.random.default_rng(graine)
    y, x = np.mgrid[0:n, 0:n] / n
    num = np.floor(x * 5).astype(int)
    ton = r.random(5)[num]
    fx = (x * 5) % 1.0
    veine = bruit(n, 2.2, r)
    veine2 = np.roll(bruit(n, 1.6, r), 0, 1)
    gr = 0.65 * veine + 0.35 * np.sin((fx * 40 + veine * 9)) * 0.5 + 0.35
    col = melange(np.clip(gr, 0, 1), np.array((0.075, 0.034, 0.016)), np.array((0.22, 0.105, 0.045)))
    col = col * (0.7 + 0.5 * ton)[..., None]
    peinture = seuil(bruit(n, 2.6, r), 0.62, 0.68) * 0.3
    col = melange(peinture, col, np.array((0.22, 0.17, 0.11)))
    joint = seuil(0.035 - np.minimum(fx, 1 - fx), 0, 0.03)
    col = melange(joint, col, np.array((0.02, 0.01, 0.006)))
    return np.clip(col, 0, 1)


def bois(n=512, graine=3, noeuds=False):
    """Veine de bois en niveaux de gris proches de 0,5 (la couleur vient du parametre Couleur du materiau : TintMode 1)."""
    r = np.random.default_rng(graine)
    y, x = np.mgrid[0:n, 0:n] / n
    veine = bruit(n, 2.4, r)
    fin = bruit(n, 1.2, r)
    g = 0.5 + 0.28 * np.sin((x * 28 + veine * 11)) * (0.5 + 0.5 * fin) + 0.3 * (veine - 0.5)
    if noeuds:
        for _ in range(4):
            cx, cy = r.random(2)
            d = np.hypot((x - cx + 0.5) % 1.0 - 0.5, ((y - cy + 0.5) % 1.0 - 0.5) * 2.0)
            g -= 0.35 * np.exp(-(d / 0.035) ** 2)
    g = np.clip(g, 0.05, 0.95)
    return np.stack([g, g * 0.98, g * 0.95], axis=-1)


def main():
    os.makedirs(SORTIE, exist_ok=True)
    png(os.path.join(SORTIE, "enduit_C.png"), enduit())
    c, rg, no = carreaux()
    png(os.path.join(SORTIE, "carreaux_C.png"), c)
    png(os.path.join(SORTIE, "carreaux_R.png"), np.stack([np.zeros_like(rg), rg, np.zeros_like(rg)], axis=-1))
    png(os.path.join(SORTIE, "carreaux_N.png"), no)
    png(os.path.join(SORTIE, "planches_C.png"), planches())
    png(os.path.join(SORTIE, "bois_C.png"), bois())
    png(os.path.join(SORTIE, "solive_C.png"), bois(512, 17, True))
    print("textures ecrites dans", SORTIE, sorted(os.listdir(SORTIE)))


if __name__ == "__main__":
    main()
