"""Textures peintes calculees (numpy) pour l'interieur de la cathedrale : voute, fresques, vitraux, tableau BVM.

Aucune image telechargee : tout est dessine ici, a graine fixe (meme plan, meme image).
Chaque fonction rend un tableau numpy (hauteur, largeur, 4) en RGBA lineaire, ligne 0 = bas de l'image (convention
des images Blender, v = 0 en bas). Les dessins se font en metres dans le repere du plan, d'ou les correspondances
pixel -> (s, y) ou (x, z) calculees au debut de chaque fonction.
Module sans bpy : utilisable et testable hors de Blender.
"""
import math

import numpy as np

CREME = (0.84, 0.79, 0.64)
OR = (0.80, 0.60, 0.28)
GRIS_BLEU = (0.50, 0.58, 0.60)
BRUN_ROUGE = (0.45, 0.22, 0.13)


# ----------------------------------------------------------------------------- bruits
def bruit(h, w, cell, rng):
    """Bruit de valeur lisse (h, w), cellule en pixels."""
    gh, gw = int(h / cell) + 3, int(w / cell) + 3
    g = rng.random((gh, gw)).astype(np.float32)
    yy = np.arange(h, dtype=np.float32) / cell
    xx = np.arange(w, dtype=np.float32) / cell
    y0, x0 = yy.astype(np.int32), xx.astype(np.int32)
    fy, fx = yy - y0, xx - x0
    fy = (fy * fy * (3 - 2 * fy))[:, None]
    fx = (fx * fx * (3 - 2 * fx))[None, :]
    a, b = g[y0][:, x0], g[y0][:, x0 + 1]
    c, d = g[y0 + 1][:, x0], g[y0 + 1][:, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def fbm(h, w, cell, rng, octaves=4):
    t = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for k in range(octaves):
        t += amp * bruit(h, w, max(1.0, cell / 2 ** k), rng)
        tot += amp
        amp *= 0.5
    return t / tot


def palette(f, couleurs):
    """f (h, w) dans [0, 1] -> couleurs interpolees (h, w, 3)."""
    c = np.asarray(couleurs, np.float32)
    n = len(c) - 1
    t = np.clip(f, 0, 1) * n
    i0 = np.minimum(t.astype(np.int32), n - 1)
    fr = (t - i0)[..., None]
    return c[i0] * (1 - fr) + c[i0 + 1] * fr


def contraste(f, k=2.2):
    return np.clip((f - 0.5) * k + 0.5, 0, 1)


def peindre(img, masque, couleur):
    """couleur : triplet ou tableau (h, w, 3)."""
    if isinstance(couleur, np.ndarray) and couleur.ndim == 3:
        img[masque, :3] = couleur[masque]
    else:
        img[masque, :3] = couleur


def volutes(X, Y, pas, ep=0.07, tours=2.2):
    """Rinceaux en spirales : une volute par case de cote 'pas', sens alterne."""
    cx, cy = np.floor(X / pas), np.floor(Y / pas)
    lx, ly = X / pas - cx - 0.5, Y / pas - cy - 0.5
    sens = np.where(((cx + cy) % 2) == 0, 1.0, -1.0)
    r = np.sqrt(lx ** 2 + ly ** 2)
    f = r * 2 * tours - np.arctan2(ly, lx * sens) / (2 * math.pi)
    return (np.abs(f - np.round(f)) < ep * tours) & (r < 0.47) & (r > 0.04)


def medaillon(img, masque, d, tab):
    """Peinture d'un medaillon : plus claire au centre (d = 0) qu'au bord (d = 1)."""
    k = (0.55 + 0.65 * (1 - np.clip(d, 0, 1) ** 2))[..., None]
    peindre(img, masque, np.clip(tab * k, 0, 1))


def rinceaux(X, Y, n1, densite=1.0, epaisseur=0.12):
    """Lignes courbes d'ornement (rinceaux) : iso-lignes d'un champ ondule."""
    champ = np.sin(5.0 * densite * X + 2.0 * np.sin(1.7 * densite * Y) + 7.0 * n1) + np.sin(4.0 * densite * Y + 6.0 * n1)
    return np.abs(champ) < epaisseur


PEINTURE_SAINTE = [(0.10, 0.09, 0.09), (0.30, 0.20, 0.14), (0.55, 0.38, 0.26), (0.22, 0.30, 0.48),
                   (0.70, 0.55, 0.42), (0.86, 0.76, 0.56), (0.55, 0.16, 0.12)]
PEINTURE_CIEL = [(0.30, 0.36, 0.48), (0.55, 0.58, 0.62), (0.78, 0.74, 0.66), (0.92, 0.86, 0.70)]


def lettres(X, Y, x0, x1, yc, hauteur, pas, rng, remplissage=0.62):
    """Fausse inscription : pavés de lettres (masque) entre x0 et x1, centree sur yc."""
    n = max(1, int((x1 - x0) / pas))
    trous = rng.random(n + 1) < 0.14            # espaces entre les mots
    idx = np.clip(((X - x0) / pas).astype(np.int32), 0, n)
    fr = (X - x0) / pas - np.floor((X - x0) / pas)
    return (X > x0) & (X < x1) & (np.abs(Y - yc) < hauteur / 2) & (fr < remplissage) & ~trous[idx]


# ----------------------------------------------------------------------------- lettres (police 5 x 7) et figures peintes
_POLICE = {
    "A": [" ### ", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"],
    "B": ["#### ", "#   #", "#   #", "#### ", "#   #", "#   #", "#### "],
    "C": [" ####", "#    ", "#    ", "#    ", "#    ", "#    ", " ####"],
    "D": ["#### ", "#   #", "#   #", "#   #", "#   #", "#   #", "#### "],
    "E": ["#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#####"],
    "F": ["#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#    "],
    "G": [" ####", "#    ", "#    ", "#  ##", "#   #", "#   #", " ####"],
    "H": ["#   #", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"],
    "I": ["#####", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "#####"],
    "J": ["  ###", "   # ", "   # ", "   # ", "   # ", "#  # ", " ##  "],
    "K": ["#   #", "#  # ", "# #  ", "##   ", "# #  ", "#  # ", "#   #"],
    "L": ["#    ", "#    ", "#    ", "#    ", "#    ", "#    ", "#####"],
    "M": ["#   #", "## ##", "# # #", "# # #", "#   #", "#   #", "#   #"],
    "N": ["#   #", "##  #", "# # #", "#  ##", "#   #", "#   #", "#   #"],
    "O": [" ### ", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "],
    "P": ["#### ", "#   #", "#   #", "#### ", "#    ", "#    ", "#    "],
    "Q": [" ### ", "#   #", "#   #", "#   #", "# # #", "#  # ", " ## #"],
    "R": ["#### ", "#   #", "#   #", "#### ", "# #  ", "#  # ", "#   #"],
    "S": [" ####", "#    ", "#    ", " ### ", "    #", "    #", "#### "],
    "T": ["#####", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  "],
    "U": ["#   #", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "],
    "V": ["#   #", "#   #", "#   #", "#   #", "#   #", " # # ", "  #  "],
    "W": ["#   #", "#   #", "#   #", "# # #", "# # #", "## ##", "#   #"],
    "X": ["#   #", "#   #", " # # ", "  #  ", " # # ", "#   #", "#   #"],
    "Y": ["#   #", "#   #", " # # ", "  #  ", "  #  ", "  #  ", "  #  "],
    "Z": ["#####", "    #", "   # ", "  #  ", " #   ", "#    ", "#####"],
    "7": ["#####", "    #", "   # ", "  #  ", "  #  ", "  #  ", "  #  "],
    "+": ["     ", "  #  ", "  #  ", "#####", "  #  ", "  #  ", "     "],
    ".": ["     ", "     ", "     ", "     ", "     ", " ##  ", " ##  "],
    ",": ["     ", "     ", "     ", "     ", " ##  ", "  #  ", " #   "],
    " ": ["     "] * 7,
}
_CARS = sorted(_POLICE)
_GLYPHES = np.zeros((len(_CARS), 7, 6), bool)
for _i, _c in enumerate(_CARS):
    for _r, _ligne in enumerate(_POLICE[_c]):
        for _k, _ch in enumerate(_ligne):
            _GLYPHES[_i, _r, _k] = _ch == "#"


def _traits_glyphe(g):
    """Squelette d'un glyphe 5 x 7 : segments entre centres de cases voisines (diagonales seulement si les deux cases
    d'angle sont vides), en unites de case (colonne, ligne depuis le haut)."""
    segs = []
    on = lambda r, c: 0 <= r < 7 and 0 <= c < 6 and g[r, c]
    for r in range(7):
        for c in range(6):
            if not g[r, c]:
                continue
            seul = True
            for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
                if not on(r + dr, c + dc):
                    continue
                if dr and dc and (on(r + dr, c) or on(r, c + dc)):
                    continue
                segs.append((c + 0.5, r + 0.5, c + dc + 0.5, r + dr + 0.5))
                seul = False
            if seul and not any(on(r + a_, c + b_) for a_ in (-1, 0, 1) for b_ in (-1, 0, 1) if a_ or b_):
                segs.append((c + 0.5, r + 0.5, c + 0.5, r + 0.5))          # point isole
    return np.asarray(segs or [(-99.0, -99.0, -99.0, -99.0)], np.float32)


_TRAITS = {}


def texte_masque(U, V, chaine, uc, vc, hauteur, epaisseur=0.5):
    """Couverture (0 a 1, anticrenelee) d'une ligne de texte centree en (uc, vc), U vers la droite, V vers le haut.
    Capitales dessinees comme des traits arrondis le long du squelette des glyphes 5 x 7 (plus de marches de pixels) ;
    epaisseur : demi-largeur du trait en cases."""
    codes = np.asarray([_CARS.index(c) if c in _POLICE else _CARS.index(" ") for c in chaine.upper()], np.int32)
    pas = hauteur / 7.0
    av = 6 * pas
    u0 = uc - (len(codes) * av - pas) / 2
    du = U - u0
    i = np.floor(du / av).astype(np.int32)
    cu = (du - i * av) / pas                                    # colonne (0..6)
    cr = 7.0 - (V - (vc - hauteur / 2)) / pas                   # ligne depuis le haut (0..7)
    ok = (i >= 0) & (i < len(codes)) & (cr > -1) & (cr < 8) & (cu > -0.5) & (cu < 6.5)
    gu = np.gradient(U)
    taille_px = np.sqrt(gu[0] ** 2 + gu[1] ** 2) / pas if U.ndim == 2 else np.full(U.shape, 0.2, np.float32)
    cov = np.zeros(U.shape, np.float32)
    idx = np.nonzero(ok)
    if not len(idx[0]):
        return cov
    code_px = codes[i[idx]]
    px, py, tp = cu[idx], cr[idx], np.maximum(taille_px[idx], 0.05)
    res = np.zeros(px.shape, np.float32)
    for c_ in np.unique(code_px):
        if c_ not in _TRAITS:
            _TRAITS[c_] = _traits_glyphe(_GLYPHES[c_])
        sg = _TRAITS[c_]
        sel = code_px == c_
        x_, y_ = px[sel][:, None], py[sel][:, None]
        ax, ay, bx, by = sg[:, 0][None], sg[:, 1][None], sg[:, 2][None], sg[:, 3][None]
        dx, dy = bx - ax, by - ay
        l2 = np.maximum(dx * dx + dy * dy, 1e-6)
        t = np.clip(((x_ - ax) * dx + (y_ - ay) * dy) / l2, 0, 1)
        d = np.sqrt((x_ - ax - t * dx) ** 2 + (y_ - ay - t * dy) ** 2).min(axis=1)
        res[sel] = np.clip((epaisseur - d) / tp[sel] + 0.5, 0, 1)
    cov[idx] = res
    return cov


def peindre_doux(img, couverture, couleur):
    """Peint une couleur avec une couverture partielle (bords anticreneles)."""
    a = np.clip(couverture, 0, 1)[..., None]
    img[..., :3] = img[..., :3] * (1 - a) + np.asarray(couleur, np.float32) * a


def zone(U, V, u0, u1, v0, v1):
    """Tranches (lignes, colonnes) d'une grille separable (U croissant par colonne, V par ligne) couvrant la boite."""
    uu, vv = U[0, :], V[:, 0]
    c0, c1 = np.searchsorted(uu, min(u0, u1)), np.searchsorted(uu, max(u0, u1))
    r0, r1 = np.searchsorted(vv, min(v0, v1)), np.searchsorted(vv, max(v0, v1))
    return slice(max(0, r0 - 1), r1 + 1), slice(max(0, c0 - 1), c1 + 1)


def _ell(U, V, cu, cv, ru, rv):
    return ((U - cu) / ru) ** 2 + ((V - cv) / rv) ** 2


def _seg(U, V, p, q):
    px, py = p
    dx, dy = q[0] - px, q[1] - py
    t = np.clip(((U - px) * dx + (V - py) * dy) / max(1e-9, dx * dx + dy * dy), 0, 1)
    return np.sqrt((U - px - t * dx) ** 2 + (V - py - t * dy) ** 2)


def _ombre(img, m, coul, f):
    img[m, :3] = np.clip(np.asarray(coul, np.float32)[None, :] * f[m][:, None], 0, 1)


CONTOUR = (0.13, 0.09, 0.07)
PEAU = (0.82, 0.62, 0.48)
OR_CLAIR = (0.93, 0.76, 0.38)


def personnage(img, U, V, x, z, h, robe, manteau=None, peau=PEAU, cheveux=(0.28, 0.17, 0.09), cote=1, pose="bas",
               attributs=(), lum=-1.0):
    """Personnage peint (vu de face) : pieds en (x, z), hauteur h ; robe a plis ombres, manteau en echarpe, bras,
    mains, tete ombree avec yeux, chevelure ; attributs : aureole, couronne, mitre, barbe, voile, casque, croix,
    lance, banniere, ailes, harpe, trompette, livre, flamme, fleurs_de_lis. U vers la droite, V vers le haut."""
    e = 0.012 * h
    yt = z + 0.885 * h                      # centre de la tete
    t = (V - z) / (0.8 * h)
    w = h * (0.16 - 0.045 * np.clip(t, 0, 1))
    if "ailes" in attributs:
        for s in (-1, 1):
            f = _ell(U, V, x + s * 0.2 * h, z + 0.66 * h, 0.13 * h, 0.3 * h)
            peindre(img, f < 1.08, CONTOUR)
            _ombre(img, f < 1, (0.95, 0.93, 0.88), 0.8 + 0.2 * np.cos(np.clip(f, 0, 1) * 9.0 + (V - z) / h * 20))
    if "aureole" in attributs:
        f = _ell(U, V, x, yt + 0.01 * h, 0.105 * h, 0.105 * h)
        peindre(img, f < 1, OR_CLAIR)
        peindre(img, (f < 1) & (f > 0.85), (0.75, 0.55, 0.22))
    corps = (t >= 0) & (t <= 1) & (np.abs(U - x) < w)
    peindre(img, (V >= z - e) & (V <= z + 0.8 * h + e) & (np.abs(U - x) < w + e), CONTOUR)
    peindre(img, _ell(U, V, x, yt, 0.055 * h + e, 0.068 * h + e) < 1, CONTOUR)
    s = np.clip((U - x) / np.maximum(w, 1e-6), -1, 1)
    plis = 0.86 + 0.14 * np.sin((U - x) / (0.05 * h) * 2 * math.pi + 3.0 * t)
    f_corps = (0.70 + 0.32 * np.sqrt(np.clip(1 - s ** 2, 0, 1)) + 0.12 * s * lum) * plis
    _ombre(img, corps, robe, f_corps)
    if "fleurs_de_lis" in attributs:
        peindre(img, corps & (np.mod((U - x) / (0.07 * h), 1) < 0.3) & (np.mod((V - z) / (0.07 * h), 1) < 0.3), OR_CLAIR)
    if manteau is not None:
        lim = -0.6 + 0.95 * (1 - np.clip(t, 0, 1))
        m = corps & (cote * s > lim)
        _ombre(img, m, manteau, f_corps * 0.97)
        peindre(img, corps & (np.abs(cote * s - lim) < 0.05), CONTOUR)
    # bras et mains
    epaules = [(x - 0.12 * h, z + 0.76 * h), (x + 0.12 * h, z + 0.76 * h)]
    mains = {"bas": [(x - 0.13 * h, z + 0.47 * h), (x + 0.13 * h, z + 0.47 * h)],
             "prie": [(x - 0.015 * h, z + 0.6 * h), (x + 0.015 * h, z + 0.6 * h)],
             "leve": [(x - 0.12 * h, z + 0.5 * h), (x + 0.2 * h, z + 1.0 * h)],
             "tendu": [(x - 0.1 * h, z + 0.52 * h), (x + 0.3 * h, z + 0.66 * h)],
             "ouvert": [(x - 0.24 * h, z + 0.72 * h), (x + 0.24 * h, z + 0.72 * h)],
             "joue": [(x - 0.06 * h, z + 0.6 * h), (x + 0.1 * h, z + 0.62 * h)]}[pose]
    for ep, mn in zip(epaules, mains):
        coude = ((ep[0] + mn[0]) / 2 + (0.03 * h if mn[0] > x else -0.03 * h), (ep[1] + mn[1]) / 2 - 0.04 * h)
        d = np.minimum(_seg(U, V, ep, coude), _seg(U, V, coude, mn))
        peindre(img, d < 0.036 * h + e, CONTOUR)
        _ombre(img, d < 0.036 * h, manteau if manteau is not None else robe,
               0.75 + 0.3 * (1 - d / (0.036 * h)))
    for mn in mains:
        f = _ell(U, V, mn[0], mn[1], 0.022 * h, 0.027 * h)
        peindre(img, f < 1.3, CONTOUR)
        _ombre(img, f < 1, peau, 0.85 + 0.2 * (1 - f))
    # cou, tete, visage
    peindre(img, (np.abs(U - x) < 0.026 * h) & (V > z + 0.79 * h) & (V < yt - 0.04 * h), peau)
    ft = _ell(U, V, x, yt, 0.055 * h, 0.068 * h)
    _ombre(img, ft < 1, peau, 0.78 + 0.28 * (1 - ft) + 0.12 * lum * (U - x) / (0.055 * h))
    if "casque" in attributs:
        peindre(img, (_ell(U, V, x, yt + 0.01 * h, 0.065 * h, 0.08 * h) < 1) & (V > yt + 0.005 * h), (0.72, 0.72, 0.74))
    elif "voile" in attributs:
        fv = _ell(U, V, x, yt - 0.01 * h, 0.08 * h, 0.095 * h)
        peindre(img, (fv < 1) & ((V > yt + 0.03 * h) | (np.abs(U - x) > 0.045 * h)), manteau or (0.9, 0.9, 0.88))
    else:
        fc = _ell(U, V, x, yt + 0.012 * h, 0.062 * h, 0.072 * h)
        peindre(img, (fc < 1) & ((V > yt + 0.025 * h) | (np.abs(U - x) > 0.046 * h)), cheveux)
    if "barbe" in attributs:
        peindre(img, (_ell(U, V, x, yt - 0.045 * h, 0.045 * h, 0.04 * h) < 1) & (V < yt - 0.025 * h), cheveux)
    for s_ in (-1, 1):
        peindre(img, _ell(U, V, x + s_ * 0.021 * h, yt + 0.006 * h, 0.009 * h, 0.006 * h) < 1, (0.16, 0.10, 0.08))
    peindre(img, _ell(U, V, x, yt - 0.03 * h, 0.014 * h, 0.004 * h) < 1, (0.55, 0.25, 0.2))
    if "couronne" in attributs:
        cz = (V > yt + 0.05 * h) & (V < yt + 0.085 * h + 0.025 * h * (np.cos((U - x) / (0.02 * h) * math.pi) > 0.3))
        peindre(img, cz & (np.abs(U - x) < 0.058 * h), OR_CLAIR)
    if "mitre" in attributs:
        vm = (V - (yt + 0.04 * h)) / (0.16 * h)
        mm = (vm > 0) & (vm < 1) & (np.abs(U - x) < 0.06 * h * (1 - 0.6 * vm))
        peindre(img, mm, (0.93, 0.91, 0.84))
        peindre(img, mm & (np.abs(U - x) < 0.01 * h), OR_CLAIR)
    mg, md = mains
    if "croix" in attributs:
        peindre(img, _seg(U, V, (md[0], md[1] - 0.2 * h), (md[0], md[1] + 0.45 * h)) < 0.01 * h, OR_CLAIR)
        peindre(img, _seg(U, V, (md[0] - 0.08 * h, md[1] + 0.33 * h), (md[0] + 0.08 * h, md[1] + 0.33 * h)) < 0.01 * h, OR_CLAIR)
    if "lance" in attributs or "banniere" in attributs:
        p0, p1 = (md[0] + 0.02 * h, z), (md[0] + 0.06 * h, z + 1.35 * h)
        peindre(img, _seg(U, V, p0, p1) < 0.007 * h, (0.35, 0.25, 0.15))
        if "banniere" in attributs:
            bb = (U > p1[0] - 0.005 * h) & (U < p1[0] + 0.22 * h) & (V < p1[1] - 0.03 * h) & (V > p1[1] - 0.3 * h - 0.06 * h * np.sin((U - p1[0]) * 30 / h))
            peindre(img, bb, attributs[-1] if isinstance(attributs[-1], tuple) else (0.75, 0.1, 0.08))
    if "harpe" in attributs:
        hp = [(mg[0] - 0.02 * h, mg[1] - 0.25 * h), (mg[0] - 0.02 * h, mg[1] + 0.25 * h), (mg[0] + 0.2 * h, mg[1] + 0.05 * h)]
        d = np.minimum(np.minimum(_seg(U, V, hp[0], hp[1]), _seg(U, V, hp[1], hp[2])), _seg(U, V, hp[2], hp[0]))
        peindre(img, d < 0.012 * h, OR_CLAIR)
    if "trompette" in attributs:
        peindre(img, _seg(U, V, (x + 0.02 * h, yt - 0.03 * h), (x + 0.32 * h, yt + 0.12 * h)) < 0.012 * h, OR_CLAIR)
    if "livre" in attributs:
        peindre(img, (np.abs(U - mg[0]) < 0.05 * h) & (np.abs(V - mg[1]) < 0.035 * h), (0.55, 0.12, 0.10))
    if "flamme" in attributs:
        f = _ell(U, V, x, yt + 0.13 * h, 0.018 * h, 0.035 * h)
        peindre(img, f < 1, (1.0, 0.62, 0.18))


def buste(img, U, V, r, robe, manteau, peau=PEAU, cheveux=(0.3, 0.18, 0.1), fond=((0.45, 0.55, 0.62), (0.86, 0.78, 0.58)),
          attributs=("aureole",), cote=1):
    """Medaillon rond de rayon r centre en (0, 0) : saint en buste sur fond degrade, cadre gere par l'appelant."""
    d = np.sqrt(U ** 2 + V ** 2) / r
    m = d < 1
    tmp = img.copy()
    t = np.clip((V / r + 1) / 2, 0, 1)[..., None]
    tmp[..., :3] = np.asarray(fond[0], np.float32) * (1 - t) + np.asarray(fond[1], np.float32) * t
    h = 3.6 * r
    personnage(tmp, U, V, 0.0, 0.12 * r - 0.885 * h, h, robe, manteau, peau, cheveux, cote, "prie" if "livre" not in attributs else "bas", attributs)
    tmp[..., :3] *= (0.62 + 0.45 * (1 - d ** 2))[..., None]
    img[m] = tmp[m]
    return m


SAINTS = [((0.60, 0.14, 0.12), (0.16, 0.26, 0.55)), ((0.18, 0.36, 0.24), (0.70, 0.30, 0.25)),
          ((0.85, 0.82, 0.74), (0.55, 0.14, 0.12)), ((0.32, 0.22, 0.14), (0.75, 0.58, 0.25)),
          ((0.16, 0.24, 0.52), (0.88, 0.85, 0.78)), ((0.55, 0.30, 0.45), (0.25, 0.45, 0.35))]
ATTR_SAINTS = [("aureole", "barbe"), ("aureole", "livre"), ("aureole",), ("aureole", "barbe", "livre"),
               ("aureole", "voile"), ("aureole",)]


def pentecote(img, SC, Y, ym, rm, peint, rng):
    """Grand medaillon de la voute (Sanctuary_and_Galleries, Nov_2025_15) : gloire doree et colombe en haut, Pere
    dans les nuees, la Vierge et les apotres en dessous avec les langues de feu. Haut du tableau = vers le sanctuaire."""
    sl = zone(SC, Y, -1.7 * rm, 1.7 * rm, ym - 1.7 * rm, ym + 1.7 * rm)
    sous, U, V = img[sl], -SC[sl], Y[sl] - ym
    m = peint[sl]
    tmp = sous.copy()
    hv = 1.5 * rm
    tt = np.clip((V + hv) / (2 * hv), 0, 1)
    tmp[..., :3] = palette(tt, [(0.42, 0.40, 0.42), (0.78, 0.66, 0.46), (0.98, 0.86, 0.55), (1.0, 0.94, 0.72)])
    ray = (np.abs(np.sin(16 * np.arctan2(V - 0.86 * hv, U))) < 0.45) & (V > 0.15 * hv)
    tmp[ray, :3] = np.clip(tmp[ray, :3] * 1.12, 0, 1)
    nu = fbm(U.shape[0], U.shape[1], 14, rng, 3)
    nuees = (np.abs(V - 0.0 * hv) < 0.2 * hv * (0.6 + nu)) & (np.abs(U) < 1.0 * rm)
    _ombre(tmp, nuees, (0.92, 0.90, 0.86), 0.8 + 0.3 * nu)
    personnage(tmp, U, V, 0.0, -0.08 * hv, 0.62 * hv, (0.85, 0.82, 0.75), (0.60, 0.14, 0.12), pose="ouvert",
               attributs=("aureole", "barbe"), cheveux=(0.85, 0.83, 0.8))                  # le Pere
    colombe = (_ell(U, V, 0.0, 0.86 * hv, 0.09 * rm, 0.05 * rm) < 1) | (
        (np.abs(V - 0.88 * hv) < 0.03 * rm + 0.5 * np.abs(U) * 0.25) & (np.abs(U) < 0.28 * rm))
    peindre(tmp, colombe, (0.99, 0.98, 0.95))
    apotres = [(-0.95, (0.60, 0.14, 0.12)), (-0.62, (0.18, 0.36, 0.24)), (-0.3, (0.75, 0.58, 0.25)),
               (0.3, (0.32, 0.22, 0.14)), (0.62, (0.55, 0.30, 0.45)), (0.95, (0.16, 0.26, 0.55))]
    for k, (u0, c) in enumerate(apotres):
        personnage(tmp, U, V, u0 * rm, -1.0 * hv, 0.62 * hv, SAINTS[k % len(SAINTS)][0], c, cote=1 if u0 < 0 else -1,
                   pose=("prie", "ouvert", "leve")[k % 3], attributs=("barbe", "flamme"))
    personnage(tmp, U, V, 0.0, -1.02 * hv, 0.66 * hv, (0.85, 0.82, 0.78), (0.14, 0.24, 0.6), pose="prie",
               attributs=("voile", "aureole", "flamme"))                                     # la Vierge
    d = np.sqrt(np.clip(((U / (1.15 * rm)) ** 2 + (V / hv) ** 2), 0, 1))
    tmp[..., :3] *= (0.8 + 0.25 * (1 - d ** 2))[..., None]
    sous[m] = tmp[m]


# ----------------------------------------------------------------------------- voute
def voute(a, b, y0, y1, lunettes_y, hw, mt, colonnes_y, y_medaillon, r_medaillon, px_m=50, graine=11):
    """Voute en berceau peinte. Image : u = theta / pi (theta = 0 cote x > 0), v = (y - y0) / (y1 - y0).

    Decor d'apres les photos (NewOrleans200212_2111, Interior_2011, central_view, November_2025_-_15) :
    fond creme ; lunettes encadrees d'un filet gris-bleu ; bandeaux longitudinaux au niveau du haut des lunettes ;
    medaillons ronds de saints entre les lunettes ; champ central a cadres et medaillons, grand medaillon
    (Pentecote) ; arc SANCTUS et voute du sanctuaire a grands rinceaux brun-rouge."""
    rng = np.random.default_rng(graine)
    # longueur d'arc s(theta), depuis la cle
    th_f = np.linspace(0, math.pi, 4001)
    ds = np.sqrt((a * np.sin(th_f)) ** 2 + (b * np.cos(th_f)) ** 2)
    S = np.concatenate([[0], np.cumsum((ds[1:] + ds[:-1]) / 2 * (th_f[1] - th_f[0]))])
    S -= np.interp(math.pi / 2, th_f, S)
    W = int(S[-1] - S[0]) * px_m
    H = int((y1 - y0) * px_m)
    th = math.pi * (np.arange(W) + 0.5) / W
    sc = np.interp(th, th_f, S).astype(np.float32)           # < 0 cote droit
    hz = (b * np.sin(th)).astype(np.float32)
    yv = (y0 + (np.arange(H) + 0.5) / px_m).astype(np.float32)
    SC = np.broadcast_to(sc[None, :], (H, W))
    AS = np.abs(SC)
    HZ = np.broadcast_to(hz[None, :], (H, W))
    Y = np.broadcast_to(yv[:, None], (H, W))
    img = np.ones((H, W, 4), np.float32)
    n_fin = fbm(H, W, 18, rng, 3)
    n_orn = fbm(H, W, 90, rng, 2)
    tab = palette(contraste(fbm(H, W, 22, rng, 4), 2.4), PEINTURE_SAINTE)
    img[..., :3] = np.asarray(CREME, np.float32) * (0.95 + 0.09 * n_fin)[..., None]

    # lunettes et leur filet
    dedans = np.zeros((H, W), bool)
    filet = np.zeros((H, W), bool)
    for yc in lunettes_y:
        dy = Y - yc
        lim = mt * np.sqrt(np.clip(1 - (dy / hw) ** 2, 0, 1))
        d_k = (np.abs(dy) < hw) & (HZ < lim)
        e = 0.16
        lim2 = (mt + e) * np.sqrt(np.clip(1 - (dy / (hw + e)) ** 2, 0, 1))
        dedans |= d_k
        filet |= (np.abs(dy) < hw + e) & (HZ < lim2) & ~d_k
    peindre(img, dedans, (0.88, 0.84, 0.73))
    peindre(img, filet, GRIS_BLEU)

    # bandeaux longitudinaux au niveau du haut des lunettes
    s_l = float(np.interp(math.asin(min(1.0, (mt + 0.45) / b)), th_f, -S))   # distance a la cle (> 0)
    bande = (AS > s_l) & (AS < s_l + 0.45) & (Y > y0 + 0.4) & (Y < colonnes_y[-1] - 0.1)
    peindre(img, bande, (0.80, 0.74, 0.58))
    bord = bande & ((AS < s_l + 0.06) | (AS > s_l + 0.39))
    peindre(img, bord, GRIS_BLEU)
    mod = np.mod(Y, 0.5) - 0.25
    perle = bande & (np.abs(mod) / 0.22 + np.abs(AS - (s_l + 0.225)) / 0.11 < 1)
    peindre(img, perle, BRUN_ROUGE)

    # ecoincons : medaillons de saints entre les lunettes
    s_m = float(np.interp(math.asin(min(1.0, (mt - 1.25) / b)), th_f, -S))
    for yc in colonnes_y[1:-1]:
        d = np.sqrt((AS - s_m) ** 2 + (Y - yc) ** 2)
        tri = ~dedans & ~filet & (AS > s_l + 0.45) & (np.abs(Y - yc) < 2.9) & (d >= 0.74)
        peindre(img, tri & volutes(SC, Y - yc, 0.55, 0.05), (0.55, 0.38, 0.25))
        peindre(img, (d < 0.74) & (d >= 0.66), GRIS_BLEU)
        peindre(img, (d < 0.66) & (d >= 0.58), OR)
        for sg in (-1, 1):
            sl = zone(SC, Y, sg * s_m - 0.6, sg * s_m + 0.6, yc - 0.6, yc + 0.6)
            k_ = int(rng.integers(len(SAINTS)))
            buste(img[sl], (Y[sl] - yc) * sg, s_m - AS[sl], 0.58, *SAINTS[k_], attributs=ATTR_SAINTS[k_])

    # champ central
    champ = (AS < s_l - 0.1) & (Y > y0 + 0.6) & (Y < colonnes_y[-1] - 0.4)
    ym = y_medaillon
    for k, yb in enumerate(lunettes_y):
        if abs(yb - ym) < 5.5:
            continue
        r = np.maximum(AS / 3.4, np.abs(Y - yb) / 2.25)
        peindre(img, champ & (np.abs(r - 1) < 0.014), (0.62, 0.45, 0.25))
        coins = champ & (r < 1) & ((AS / 3.4 - 0.72) + (np.abs(Y - yb) / 2.25 - 0.62) > 0.42)
        peindre(img, coins, (0.80, 0.70, 0.50))
        orn = champ & (r < 0.94) & volutes(SC, Y - yb, 0.75, 0.045)
        peindre(img, orn, (0.55, 0.36, 0.22))
        if k % 2 == 0:
            for s0 in (-1.55, 1.55):
                d = np.sqrt((SC - s0) ** 2 + (Y - yb) ** 2)
                peindre(img, (d < 0.80) & (d >= 0.70), OR)
                sl = zone(SC, Y, s0 - 0.75, s0 + 0.75, yb - 0.75, yb + 0.75)
                k_ = int(rng.integers(len(SAINTS)))
                buste(img[sl], -(SC[sl] - s0), Y[sl] - yb, 0.70, *SAINTS[k_], attributs=ATTR_SAINTS[k_])
        else:
            e = (SC / 1.15) ** 2 + ((Y - yb) / 0.85) ** 2
            peindre(img, (e < 1.18) & (e >= 1.0), OR)
            sl = zone(SC, Y, -1.2, 1.2, yb - 0.9, yb + 0.9)
            el_ = e[sl] < 1.0
            sous = img[sl]
            tt = np.clip((Y[sl] - yb + 0.85) / 1.7, 0, 1)[..., None]
            sous[el_, :3] = (np.asarray((0.50, 0.60, 0.70)) * (1 - tt) + np.asarray((0.92, 0.84, 0.62)) * tt)[el_]
            buste(sous, -SC[sl], Y[sl] - yb, 0.8, (0.92, 0.90, 0.84), (0.75, 0.58, 0.25), attributs=("ailes", "aureole"))
    for yc in colonnes_y[1:-1]:
        if abs(yc - ym) < 3.0:
            continue
        lz = AS / 1.0 + np.abs(Y - yc) / 0.55
        peindre(img, champ & (np.abs(lz - 1) < 0.05), (0.62, 0.45, 0.25))
        peindre(img, champ & (lz < 0.95), (0.86, 0.80, 0.62))
    # grand medaillon central (Pentecote / Trinite), quadrilobe
    phi = np.arctan2(Y - ym, SC)
    rm = r_medaillon
    q = (SC / (1.15 * rm)) ** 2 + ((Y - ym) / (1.5 * rm)) ** 2 - 0.13 * np.cos(4 * phi)
    peindre(img, (q < 2.2) & (q >= 1.08) & volutes(SC, Y, 0.9, 0.06), (0.52, 0.30, 0.18))
    peindre(img, (q < 1.08) & (q >= 1.0), OR)
    peint = q < 1.0
    pentecote(img, SC, Y, ym, rm, peint, rng)

    # arc SANCTUS (y ~ 52) et voute du sanctuaire
    ys = colonnes_y[-1]
    arc = (Y > ys - 0.4) & (Y < ys + 0.4)
    peindre(img, arc, (0.88, 0.84, 0.72))
    peindre(img, arc & (np.abs(np.abs(Y - ys) - 0.36) < 0.03), OR)
    peindre_doux(img, arc * texte_masque(-SC, Y - ys, "SANCTUS + SANCTUS + SANCTUS + DOMINUS + DEUS + SABAOTH", 0.0, 0.0, 0.32),
            (0.42, 0.20, 0.12))
    sanct = (Y >= ys + 0.4) & (Y < y1 - 0.15) & ~dedans & ~filet
    orn = sanct & volutes(SC, Y, 1.6, 0.09, 1.6)
    peindre(img, orn, (0.40, 0.17, 0.11))
    peindre(img, sanct & volutes(SC + 0.8, Y + 0.8, 1.6, 0.03, 1.6), OR)
    yo = ys + 0.45 * (y1 - ys)
    e = (SC / 1.7) ** 2 + ((Y - yo) / 1.25) ** 2
    peindre(img, (e < 1.2) & (e >= 1.0), OR)
    sl = zone(SC, Y, -1.8, 1.8, yo - 1.3, yo + 1.3)
    sous, U_, V_ = img[sl], -SC[sl], Y[sl] - yo
    ov = e[sl] < 1.0
    tmp = sous.copy()
    tmp[..., :3] = palette(np.clip(1 - np.sqrt(U_ ** 2 + V_ ** 2) / 1.6, 0, 1), [(0.55, 0.40, 0.25), (0.85, 0.66, 0.36), (0.98, 0.88, 0.60)])
    peindre(tmp, (U_ ** 2 + (V_ - 0.15) ** 2) < 0.18 ** 2, (0.95, 0.93, 0.86))          # agneau / hostie
    for k_, u0 in enumerate((-1.15, -0.6, 0.6, 1.15)):
        personnage(tmp, U_, V_, u0, -1.1, 1.6, *SAINTS[k_ % len(SAINTS)], cote=1 if u0 < 0 else -1, pose="prie", attributs=("aureole",))
    sous[ov] = tmp[ov]
    return img


# ----------------------------------------------------------------------------- fresques
def _grille_xz(largeur, hauteur, px_m):
    W, H = int(largeur * px_m), int(hauteur * px_m)
    X = np.broadcast_to(((np.arange(W) + 0.5) / px_m - largeur / 2).astype(np.float32)[None, :], (H, W))
    Z = np.broadcast_to(((np.arange(H) + 0.5) / px_m).astype(np.float32)[:, None], (H, W))
    return W, H, X, Z


def _personnage(img, X, Z, x, z, h, robe, peau=(0.80, 0.62, 0.48), largeur=0.42):
    corps = ((X - x) / (largeur / 2)) ** 2 + ((Z - (z + 0.42 * h)) / (0.45 * h)) ** 2 < 1
    tete = (X - x) ** 2 + (Z - (z + 0.92 * h)) ** 2 < (0.075 * h) ** 2
    peindre(img, corps, robe)
    peindre(img, tete, peau)


def fresque(genre, a, b, largeur_peinte, hauteur_peinte, px_m=110, graine=5):
    """Panneau en demi-ellipse (demi-largeur a, montee b), origine au milieu de la base : u = (x + a) / 2a, v = z / b.
    X de l'image = droite du spectateur.

    genre 'croisade' (mur du sanctuaire, central_view, Nov_2025_14) : palais a colonnade sous un ciel, saint Louis
    couronne en manteau bleu fleurdelise sur une estrade, croix levee ; clercs et eveque a gauche, chevaliers en
    armure avec lances et bannieres a droite ; bandeau 'S. LOUIS, ROI DE FRANCE, ANNONCE LA 7E CROISADE'.
    genre 'anges' (au-dessus de l'orgue, St._Louis_Cathedral_Organ, Nov_2025_15) : fond creme a rinceaux bruns, roi
    David a la harpe (gauche), sainte Cecile (droite), anges musiciens, inscription en arc
    'TE DEUM LAUDAMUS + TE DOMINUM CONFITEMUR'."""
    rng = np.random.default_rng(graine)
    W, H, X, Z = _grille_xz(2 * a, b, px_m)
    img = np.ones((H, W, 4), np.float32)
    e = (X / a) ** 2 + (Z / b) ** 2
    n1 = fbm(H, W, 40, rng, 3)
    ap, bp = largeur_peinte / 2, hauteur_peinte
    ep = (X / ap) ** 2 + (Z / bp) ** 2

    def fig(x, z, h, *args, **kw):
        sl = zone(X, Z, x - 0.45 * h, x + 0.45 * h, z - 0.05 * h, z + 1.45 * h)
        personnage(img[sl], X[sl], Z[sl], x, z, h, *args, **kw)

    if genre == "croisade":
        img[..., :3] = np.asarray((0.70, 0.62, 0.46)) * (0.9 + 0.2 * n1)[..., None]
        peindre(img, volutes(X, Z, 0.5, 0.07) & (ep >= 1.04), (0.45, 0.18, 0.11))
        peint = ep < 1.0
        ciel = palette(np.clip((Z - 3.0) / (bp - 3.0) + 0.35 * (n1 - 0.5), 0, 1),
                       [(0.86, 0.80, 0.64), (0.62, 0.68, 0.74), (0.42, 0.52, 0.66)])
        peindre(img, peint, ciel)
        nuage = peint & (fbm(H, W, 25, rng, 3) > 0.6) & (Z > 4.5)
        peindre(img, nuage, (0.88, 0.86, 0.80))
        # palais : colonnade a arcades, entablement, porche central
        pierre = np.asarray((0.70, 0.63, 0.50), np.float32)
        z_c, z_e = 1.1, 4.6
        peindre(img, peint & (Z > z_c) & (Z < z_e + 0.5), pierre * 0.62)               # fond des arcades
        for xc in np.arange(-ap + 0.3, ap, 1.3):
            col = peint & (np.abs(X - xc) < 0.17) & (Z > z_c) & (Z < z_e)
            _ombre(img, col, pierre, 0.8 + 0.35 * (1 - np.abs(X - xc) / 0.17))
            arc = peint & (Z > z_e - 0.65) & (Z < z_e) & (_ell(X, Z, xc + 0.65, z_e - 0.65, 0.48, 0.55) > 1) & (np.abs(X - xc - 0.65) < 0.48)
            peindre(img, arc, pierre * 0.95)
        peindre(img, peint & (Z >= z_e) & (Z < z_e + 0.5), pierre * 1.05)
        peindre(img, peint & (np.abs(Z - z_e - 0.25) < 0.03), pierre * 0.6)
        porche = peint & (Z > z_c) & (((np.abs(X + 0.8) < 1.3) & (Z < 5.0)) | ((_ell(X, Z, -0.8, 5.0, 1.3, 1.3) < 1) & (Z >= 5.0)))
        baie = peint & (Z > z_c) & (((np.abs(X + 0.8) < 1.0) & (Z < 5.0)) | ((_ell(X, Z, -0.8, 5.0, 1.0, 1.0) < 1) & (Z >= 5.0)))
        peindre(img, porche & ~baie, pierre * 1.1)
        peindre(img, baie, (0.30, 0.26, 0.30))
        peindre(img, peint & (Z < z_c), (0.48, 0.40, 0.30))
        # estrade de saint Louis
        for k_, (w_, z_) in enumerate(((1.6, 0.8), (1.25, 1.0), (0.95, 1.2))):
            _ombre(img, peint & (np.abs(X + 0.8) < w_) & (Z < z_) & (Z > z_ - 0.22), (0.62, 0.50, 0.36), np.full(X.shape, 0.9 + 0.06 * k_, np.float32))
        # foule : rang du fond puis rang de devant
        clercs = [((0.25, 0.18, 0.12), None, ("barbe",)), ((0.90, 0.88, 0.82), (0.55, 0.12, 0.1), ("mitre", "croix")),
                  ((0.16, 0.24, 0.5), (0.85, 0.85, 0.8), ("voile",)), ((0.55, 0.12, 0.1), (0.9, 0.75, 0.3), ()),
                  ((0.32, 0.22, 0.14), None, ("barbe", "livre"))]
        chevaliers = [((0.72, 0.72, 0.75), (0.75, 0.10, 0.08), ("casque", "lance")),
                      ((0.70, 0.70, 0.74), (0.9, 0.9, 0.85), ("banniere", (0.15, 0.25, 0.6))),
                      ((0.72, 0.72, 0.75), (0.15, 0.3, 0.55), ("lance",)),
                      ((0.70, 0.70, 0.74), (0.75, 0.10, 0.08), ("banniere", (0.8, 0.12, 0.1)))]
        for rang, (z0, h0, n_) in enumerate(((1.15, 1.75, 13), (0.55, 2.3, 9))):
            xs = np.linspace(-ap + 0.9, ap - 0.9, n_) + rng.uniform(-0.2, 0.2, n_)
            for x0 in xs:
                if abs(x0 + 0.8) < 1.0:
                    continue
                if x0 < -0.8:
                    robe, mant, att = clercs[rng.integers(len(clercs))]
                    pose = ("prie", "bas", "ouvert")[rng.integers(3)]
                else:
                    robe, mant, att = chevaliers[rng.integers(len(chevaliers))]
                    pose = ("bas", "leve")[rng.integers(2)]
                hz = h0 * rng.uniform(0.92, 1.06)
                fig(x0, z0 + rng.uniform(-0.05, 0.05), hz, robe, mant, cote=-1 if x0 > 0 else 1, pose=pose,
                    attributs=att, cheveux=((0.25, 0.15, 0.08), (0.45, 0.32, 0.15), (0.55, 0.52, 0.48))[rng.integers(3)])
        fig(-0.8, 1.2, 2.7, (0.85, 0.84, 0.80), (0.14, 0.22, 0.62), cote=1, pose="leve",
            attributs=("couronne", "aureole", "croix", "fleurs_de_lis"))                 # saint Louis
        peindre(img, peint & (Z < 0.55) & (Z > 0.0), (0.22, 0.15, 0.09))
        peindre_doux(img, peint * texte_masque(X, Z, "S. LOUIS, ROI DE FRANCE, ANNONCE LA 7E CROISADE", 0.0, 0.29, 0.27),
                (0.88, 0.70, 0.36))
        img[peint, :3] *= (0.86 + 0.22 * fbm(H, W, 6, rng, 3))[peint][:, None]
        peindre(img, (ep >= 1.0) & (ep < 1.05), OR)
    else:
        img[..., :3] = np.asarray(CREME) * (0.93 + 0.1 * n1)[..., None]
        R = np.sqrt((X / ap) ** 2 + (Z / bp) ** 2)
        ang = np.arctan2(Z / bp, X / ap)
        bande = (R > 0.70) & (R < 0.82)
        interieur = R <= 0.70
        orn = volutes(X, Z, 1.1, 0.05) & ~bande & (ep < 1.0)
        peindre(img, orn, (0.52, 0.34, 0.18))
        peindre(img, orn & (fbm(H, W, 30, rng, 2) > 0.55), (0.30, 0.42, 0.40))
        peindre(img, bande, (0.90, 0.85, 0.70))
        peindre(img, (np.abs(R - 0.70) < 0.006) | (np.abs(R - 0.82) < 0.006), (0.62, 0.45, 0.22))
        R_eff = 0.76 * math.sqrt((ap ** 2 + bp ** 2) / 2)
        Ut = (math.pi / 2 - ang) * R_eff
        Vt = (R - 0.76) * R_eff
        peindre_doux(img, bande * texte_masque(Ut, Vt, "TE DEUM LAUDAMUS + TE DOMINUM CONFITEMUR", 0.0, 0.0, 0.42), (0.45, 0.24, 0.12))
        # personnages (le bas du centre est cache par le buffet d'orgue)
        fig(-3.5, 1.6, 2.6, (0.55, 0.12, 0.10), (0.16, 0.22, 0.52), cote=1, pose="joue",
            attributs=("couronne", "aureole", "barbe", "harpe"), cheveux=(0.5, 0.45, 0.4))   # roi David
        fig(3.5, 1.6, 2.6, (0.88, 0.85, 0.78), (0.6, 0.12, 0.1), cote=-1, pose="prie",
            attributs=("aureole", "couronne"))                                             # sainte Cecile
        for x0, z0, h0, coul, att in ((-1.9, 3.6, 1.9, (0.16, 0.26, 0.55), ("trompette",)),
                                      (0.0, 4.1, 1.8, (0.75, 0.58, 0.25), ("trompette",)),
                                      (1.9, 3.6, 1.9, (0.22, 0.45, 0.30), ("harpe",))):
            fig(x0, z0, h0, (0.92, 0.90, 0.84), coul, cote=1, pose="joue", attributs=("ailes",) + att)
        img[interieur & (ep < 1), :3] *= (0.92 + 0.12 * fbm(H, W, 8, rng, 2))[interieur & (ep < 1)][:, None]
        peindre(img, (ep >= 1.0) & (ep < 1.03), OR)
    peindre(img, (e >= 0.975), OR)
    return img


def tableau_vierge(largeur, hauteur, px_m=240, graine=21, ss=2):
    """Tableau de la chapelle BVM, 240 px/m sur-echantillonne x2 (contours sans escaliers en gros plan)."""
    return _reduire(_tableau_vierge_brut(largeur, hauteur, px_m * ss, graine), ss)


def _tableau_vierge_brut(largeur, hauteur, px_m, graine):
    """Tableau en arc de la chapelle BVM (MATER CHRISTI) : Vierge a l'Enfant sur des nuees, anges."""
    rng = np.random.default_rng(graine)
    W, H, X, Z = _grille_xz(largeur, hauteur, px_m)
    img = np.ones((H, W, 4), np.float32)
    n1 = fbm(H, W, 30 * px_m / 120.0, rng, 4)
    peindre(img, np.ones((H, W), bool), palette(contraste(n1, 1.6), PEINTURE_CIEL))
    nuees = (Z < 0.9 + 0.5 * n1)
    peindre(img, nuees, palette(n1, [(0.70, 0.72, 0.78), (0.95, 0.94, 0.92)]))
    cx, cz = 0.0, 1.0
    halo = (X - cx) ** 2 + (Z - (cz + 1.72)) ** 2 < 0.30 ** 2
    peindre(img, halo, (0.95, 0.80, 0.40))
    manteau = ((X - cx) / 0.62) ** 2 + ((Z - (cz + 0.75)) / 0.95) ** 2 < 1
    peindre(img, manteau, (0.12, 0.22, 0.58))
    robe = (np.abs(X - cx) < 0.22 - 0.1 * (Z - cz)) & (Z > cz) & (Z < cz + 1.4)
    peindre(img, robe, (0.88, 0.84, 0.80))
    peindre(img, (X - cx) ** 2 + (Z - (cz + 1.68)) ** 2 < 0.15 ** 2, (0.82, 0.64, 0.50))
    peindre(img, (X - cx - 0.18) ** 2 + (Z - (cz + 1.15)) ** 2 < 0.13 ** 2, (0.85, 0.66, 0.52))
    for x0, z0 in ((-0.85, 0.45), (0.85, 0.45), (-0.95, 2.0), (0.95, 2.0), (0.0, 0.25)):
        peindre(img, (X - x0) ** 2 + (Z - z0) ** 2 < 0.11 ** 2, (0.84, 0.66, 0.52))
    peindre(img, lettres(X, Z, -largeur / 2 + 0.3, largeur / 2 - 0.3, 0.12, 0.12, 0.12, rng), (0.30, 0.22, 0.14))
    return img


# ----------------------------------------------------------------------------- vitraux
def _reduire(img, ss):
    """Sur-echantillonnage : moyenne de blocs ss x ss (bords des plombs et des motifs adoucis, sans escaliers)."""
    if ss <= 1:
        return img
    H, W = (img.shape[0] // ss) * ss, (img.shape[1] // ss) * ss
    return img[:H, :W].reshape(H // ss, ss, W // ss, ss, img.shape[2]).mean(axis=(1, 3))


def vitrail(largeur, hauteur, graine, px_m=360, ss=2):
    """Vitrail en plein cintre, 360 px/m (les gros plans montraient des pixels a 110 px/m), sur-echantillonne x2."""
    return _reduire(_vitrail_brut(largeur, hauteur, graine, px_m * ss), ss)


def _vitrail_brut(largeur, hauteur, graine, px_m):
    """Vitrail en plein cintre : bordure, imposte en coquille, scene a trois personnages, soubassement.
    Alpha = 1 dans le verre, 0 dans les plombs et barlotières. Bruits a echelle constante en metres."""
    rng = np.random.default_rng(graine)
    W, H, X, Z = _grille_xz(largeur, hauteur, px_m)
    img = np.ones((H, W, 4), np.float32)
    e_ = px_m / 110.0
    n1 = fbm(H, W, 14 * e_, rng, 3)
    r = largeur / 2
    zc = hauteur - r
    fond = palette(n1, [(0.10, 0.20, 0.62), (0.20, 0.36, 0.85), (0.35, 0.55, 0.95)])
    peindre(img, np.ones((H, W), bool), fond)
    # scene
    sol = Z < 0.95
    peindre(img, sol, palette(n1, [(0.35, 0.22, 0.10), (0.30, 0.50, 0.18)]))
    archi = (Z > 2.2) & (Z < zc) & (np.abs(X) > 0.38) & (n1 > 0.45)
    peindre(img, archi, (0.80, 0.72, 0.52))
    couleurs = [(0.85, 0.12, 0.10), (0.18, 0.62, 0.28), (0.92, 0.88, 0.78), (0.70, 0.18, 0.55)]
    for x0, coul in ((-0.36, couleurs[(graine) % 4]), (0.36, couleurs[(graine + 1) % 4])):
        _personnage(img, X, Z, x0, 0.75, 1.55, coul, largeur=0.30)
    _personnage(img, X, Z, 0.0, 0.70, 1.85, (0.12, 0.25, 0.85), largeur=0.36)        # saint Louis, manteau bleu
    lis = (np.mod(X * 9, 1) < 0.3) & (np.mod(Z * 9, 1) < 0.3) & ((X / 0.18) ** 2 + ((Z - 1.5) / 0.8) ** 2 < 1)
    peindre(img, lis, (0.98, 0.82, 0.30))
    peindre(img, (X ** 2 + (Z - 2.45) ** 2 < 0.10 ** 2), (0.98, 0.80, 0.25))          # couronne
    # imposte en coquille (demi-cercle du haut)
    haut = Z > zc
    ang = np.arctan2(Z - zc, X)
    seg = (np.floor(ang / (math.pi / 11)).astype(np.int32) % 2) == 0
    peindre(img, haut & seg, (0.98, 0.78, 0.32))
    peindre(img, haut & ~seg, (0.90, 0.55, 0.18))
    peindre(img, haut & ((X ** 2 + (Z - zc) ** 2) < 0.16 ** 2), (0.85, 0.15, 0.10))
    # soubassement et bordure
    peindre(img, (Z < 0.45), palette(n1, [(0.85, 0.55, 0.15), (0.75, 0.12, 0.10)]))
    bordure = (np.abs(X) > r - 0.09) | (Z < 0.09) | ((Z > zc) & (np.sqrt(X ** 2 + (Z - zc) ** 2) > r - 0.09))
    damier = (np.floor(Z / 0.18) + np.floor(np.abs(X) / 0.18)) % 2 == 0
    peindre(img, bordure & damier, (0.95, 0.72, 0.25))
    peindre(img, bordure & ~damier, (0.80, 0.12, 0.10))
    # plombs : lignes irregulieres, barlotières horizontales, contour de l'imposte
    n2 = fbm(H, W, 30 * e_, rng, 2)
    plomb = (np.abs(np.mod(X / 0.16 + 0.8 * n2, 1) - 0.5) > 0.47) | (np.abs(np.mod(Z / 0.21 + 0.8 * n1, 1) - 0.5) > 0.47)
    plomb |= np.abs(np.mod(Z, 0.62) - 0.31) > 0.295
    plomb |= haut & ((np.abs(np.mod(ang / (math.pi / 11) + 0.5, 1) - 0.5) < 0.04) | (np.abs(Z - zc) < 0.015))
    plomb |= bordure & ((np.abs(np.abs(X) - (r - 0.09)) < 0.012) | (np.abs(Z - 0.09) < 0.012))
    img[plomb, :3] = 0.03
    img[..., 3] = np.where(plomb, 0.0, 1.0)
    return img


def vitrail_galerie(largeur, hauteur, graine, px_m=300, ss=2):
    """Fenetre de galerie (1er etage) : verre clair jaune pale, bordure bleue et or, losanges de plomb avec quelques verres rubis et bleu pale."""
    return _reduire(_vitrail_galerie_brut(largeur, hauteur, graine, px_m * ss), ss)


def _vitrail_galerie_brut(largeur, hauteur, graine, px_m):
    rng = np.random.default_rng(graine)
    W, H, X, Z = _grille_xz(largeur, hauteur, px_m)
    img = np.ones((H, W, 4), np.float32)
    e_ = px_m / 110.0
    n1 = fbm(H, W, 14 * e_, rng, 3)
    r = largeur / 2
    zc = hauteur - r
    peindre(img, np.ones((H, W), bool), palette(n1, [(0.93, 0.88, 0.62), (0.97, 0.93, 0.74), (0.99, 0.98, 0.88)]))
    u, v = (X + Z) / 0.26, (X - Z) / 0.26                                       # losanges
    cell = (np.floor(u).astype(np.int32) * 7 + np.floor(v).astype(np.int32) * 13) % 11
    peindre(img, cell == 0, (0.82, 0.12, 0.10))
    peindre(img, cell == 5, (0.50, 0.68, 0.95))
    peindre(img, cell == 8, (0.95, 0.70, 0.25))
    b = 0.15
    dist = np.where(Z > zc, r - np.sqrt(X ** 2 + (Z - zc) ** 2), np.minimum(r - np.abs(X), Z))
    bordure = dist < b
    damier = (np.floor(np.arctan2(Z - zc, X) / 0.28) + np.floor(Z / 0.2) * (Z <= zc)) % 2 == 0
    damier = np.where(Z > zc, damier, (np.floor(Z / 0.22) % 2) == 0)
    peindre(img, bordure & damier, (0.12, 0.25, 0.75))
    peindre(img, bordure & ~damier, (0.92, 0.66, 0.20))
    plomb = (np.abs(np.mod(u, 1) - 0.5) > 0.47) | (np.abs(np.mod(v, 1) - 0.5) > 0.47)
    plomb = np.where(bordure, (np.abs(dist - b) < 0.012) | (dist < 0.012) | (np.abs(np.mod(np.where(Z > zc, np.arctan2(Z - zc, X) / 0.28, Z / 0.22), 1) - 0.5) > 0.47), plomb)
    plomb |= np.abs(np.mod(Z, 0.85) - 0.425) > 0.41                              # barlotieres horizontales
    img[plomb, :3] = 0.03
    img[..., 3] = np.where(plomb, 0.0, 1.0)
    return img


def vitrail_bleu(largeur, hauteur, graine, px_m=400, ss=2):
    """Petit vitrail du sanctuaire (400 px/m, sur-echantillonne x2)."""
    return _reduire(_vitrail_bleu_brut(largeur, hauteur, graine, px_m * ss), ss)


def _vitrail_bleu_brut(largeur, hauteur, graine, px_m):
    """Petit vitrail du sanctuaire : losanges bleus, violets et turquoise."""
    rng = np.random.default_rng(graine)
    W, H, X, Z = _grille_xz(largeur, hauteur, px_m)
    img = np.ones((H, W, 4), np.float32)
    u, v = (X + Z) / 0.17, (X - Z) / 0.17
    cell = (np.floor(u).astype(np.int32) * 7 + np.floor(v).astype(np.int32) * 13) % 5
    cols = np.asarray([(0.10, 0.25, 0.85), (0.20, 0.45, 0.95), (0.35, 0.20, 0.75), (0.15, 0.65, 0.85), (0.80, 0.70, 0.30)], np.float32)
    img[..., :3] = cols[cell]
    plomb = (np.abs(np.mod(u, 1) - 0.5) > 0.45) | (np.abs(np.mod(v, 1) - 0.5) > 0.45)
    plomb |= (np.abs(X) > largeur / 2 - 0.04) | (Z < 0.04) | (Z > hauteur - 0.04)
    img[plomb, :3] = 0.03
    img[..., 3] = np.where(plomb, 0.0, 1.0)
    return img


def damier(n=8, px_carreau=224, blanc=(0.80, 0.79, 0.76), noir=(0.035, 0.035, 0.04), graine=3):
    """n x n carreaux de marbre (une repetition UV = n carreaux) : chaque carreau a son ton, ses veines (direction et
    densite tirees au hasard), ses eclats ; joints creux. Rend (couleur, rugosite, normale) :
    - couleur RGBA lineaire ;
    - rugosite en niveaux de gris (poli 0,08 a 0,2, joints 0,7, voiles d'usure) ;
    - carte de normales (espace tangent, OpenGL) tiree du relief des joints et d'un leger gondolage."""
    rng = np.random.default_rng(graine)
    m = px_carreau
    px = n * m
    j, i = np.mgrid[0:px, 0:px].astype(np.float32)
    ti, tj = (i // m).astype(np.int32), (j // m).astype(np.int32)
    clair = (ti + tj) % 2 == 0
    nb = n * n
    ton = rng.normal(0, 1, nb).astype(np.float32)
    ang = rng.uniform(0, math.pi, nb).astype(np.float32)
    dens = rng.uniform(2.0, 5.0, nb).astype(np.float32)
    k = tj * n + ti
    n1 = fbm(px, px, 70, rng, 5)
    n2 = fbm(px, px, 18, rng, 3)
    ca, sa = np.cos(ang)[k], np.sin(ang)[k]
    t = (i * ca + j * sa) / m
    champ = np.sin(2 * math.pi * 0.5 * dens[k] * t + 3.2 * n1 + 1.6 * n2)
    veine = np.exp(-(champ / 0.09) ** 2) * np.clip(1.6 * n2 - 0.3, 0, 1)        # veines fines, interrompues
    champ2 = np.sin(2 * math.pi * 1.7 * dens[k] * (i * sa - j * ca) / m + 5 * n2)
    veine = np.maximum(veine, 0.5 * np.exp(-(champ2 / 0.05) ** 2) * np.clip(2 * n1 - 1.1, 0, 1))   # fils secondaires
    voile = np.clip(0.5 + 0.5 * np.sin(0.6 * dens[k] * t + 4 * n1), 0, 1)
    img = np.ones((px, px, 4), np.float32)
    bl = np.asarray(blanc, np.float32) * (1 + 0.035 * ton[k])[..., None] * (0.95 + 0.08 * n2)[..., None]
    bl = bl * (1 - 0.06 * voile)[..., None]
    bl = bl * (1 - 0.28 * veine * (0.4 + 0.6 * n1))[..., None]
    bl[..., 2] *= (1 + 0.03 * veine)                             # veines gris-bleu
    nr = np.asarray(noir, np.float32) * (1 + 0.15 * ton[k])[..., None] * (0.8 + 0.5 * n2)[..., None]
    nr = nr + (0.10 * veine * (0.3 + 0.7 * n1))[..., None]       # veines claires du marbre noir
    img[..., :3] = np.where(clair[..., None], bl, nr)
    eclat = (fbm(px, px, 6, rng, 2) > 0.8) & (n1 > 0.55)
    img[eclat, :3] = np.where(clair[eclat][:, None], img[eclat, :3] * 0.9, img[eclat, :3] * 1.6 + 0.015)
    di = np.minimum(np.mod(i, m), m - 1 - np.mod(i, m))
    dj = np.minimum(np.mod(j, m), m - 1 - np.mod(j, m))
    dmin = np.minimum(di, dj)
    joint = dmin < 1.0
    img[joint, :3] = (0.30, 0.29, 0.27)
    usure = fbm(px, px, 140, rng, 3)
    rug = 0.09 + 0.07 * np.clip((usure - 0.45) * 3, 0, 1) + 0.04 * n2 + 0.03 * (~clair)
    rug = np.where(joint, 0.7, rug)
    rug_img = np.ones((px, px, 4), np.float32)
    rug_img[..., :3] = rug[..., None]
    h = -np.exp(-(dmin / 1.6) ** 2) * 1.0 + 0.15 * n1 + 0.03 * fbm(px, px, 3, rng, 1)
    gy, gx = np.gradient(h)
    f = 0.6
    nx, ny, nz = -f * gx, -f * gy, np.ones_like(gx)
    ln = np.sqrt(nx ** 2 + ny ** 2 + nz ** 2)
    nrm = np.ones((px, px, 4), np.float32)
    nrm[..., 0], nrm[..., 1], nrm[..., 2] = nx / ln * 0.5 + 0.5, ny / ln * 0.5 + 0.5, nz / ln * 0.5 + 0.5
    return img, rug_img, nrm


# ----------------------------------------------------------------------------- drapeaux de la nef
def _etoile(U, V, cu, cv, R, branches=5, creux=0.42, ang0=math.pi / 2):
    """Masque d'une etoile pleine (pointe vers le haut)."""
    a = np.arctan2(V - cv, U - cu) - ang0
    r = np.hypot(U - cu, V - cv)
    k = np.abs(np.mod(a, 2 * math.pi / branches) - math.pi / branches) / (math.pi / branches)   # 1 a la pointe, 0 au creux
    return r < R * (creux + (1 - creux) * k ** 2.2)


def _ecu(img, U, V, cu, cv, w, h, coul, bord=(0.85, 0.7, 0.3)):
    """Ecu (blason) a fond parti et chef, bord dore."""
    en = (np.abs(U - cu) < w / 2) & (V < cv + h / 2) & ((V > cv - h / 6) | (np.hypot((U - cu) / (w / 2), (V - (cv - h / 6)) / (h / 3)) < 1))
    ins = (np.abs(U - cu) < w / 2 - 0.03) & (V < cv + h / 2 - 0.03) & ((V > cv - h / 6) | (np.hypot((U - cu) / (w / 2 - 0.03), (V - (cv - h / 6)) / (h / 3 - 0.03)) < 1))
    img[en, :3] = bord
    img[ins & (U < cu), :3] = coul[0]
    img[ins & (U >= cu), :3] = coul[1]
    img[ins & (V > cv + h / 2 - 0.12), :3] = coul[2]


def drapeau(nom, U, V):
    """Un drapeau dans son sens habituel : U le long du battant (0 a la hampe, 1,6), V le long du guindant (0 en bas, 1)."""
    img = np.ones(U.shape + (4,), np.float32)
    BLEU, ROUGE, BLANC, JAUNE = (0.05, 0.12, 0.42), (0.62, 0.05, 0.07), (0.92, 0.91, 0.88), (0.95, 0.72, 0.10)
    JAUNE_PONT = (0.86, 0.68, 0.02)         # jaune d'or soutenu des drapeaux pontificaux et diocesains (central_view)
    if nom == "etats_unis":
        img[..., :3] = np.where((np.floor(V * 13) % 2 == 0)[..., None], ROUGE, BLANC)
        cant = (U < 0.64) & (V > 6 / 13)
        img[cant, :3] = BLEU
        for r_ in range(9):
            for c_ in range(11 if r_ % 2 == 0 else 10):
                cu, cv = (c_ + (0.5 if r_ % 2 == 0 else 1.0)) * 0.64 / 11.5, 6 / 13 + (r_ + 0.5) * (7 / 13) / 9
                if cu < 0.62:
                    img[cant & _etoile(U, V, cu, cv, 0.022), :3] = BLANC
    elif nom == "france":
        img[..., :3] = np.where((U < 1.6 / 3)[..., None], BLEU, np.where((U < 3.2 / 3)[..., None], BLANC, ROUGE))
    elif nom == "royaume_uni":
        img[..., :3] = (0.04, 0.10, 0.38)
        cu, cv = U / 1.6, V
        d1, d2 = np.abs(cv - cu), np.abs(cv - (1 - cu))
        img[(d1 < 0.1) | (d2 < 0.1), :3] = BLANC
        img[((d1 < 0.035) & ((cu < 0.5) == (cv > cu))) | ((d2 < 0.035) & ((cu < 0.5) == (cv < 1 - cu))), :3] = ROUGE
        img[(np.abs(U - 0.8) < 0.16) | (np.abs(V - 0.5) < 0.16), :3] = BLANC
        img[(np.abs(U - 0.8) < 0.09) | (np.abs(V - 0.5) < 0.09), :3] = ROUGE
    elif nom == "espagne":
        img[..., :3] = np.where((np.abs(V - 0.5) < 0.25)[..., None], JAUNE, ROUGE)
        _ecu(img, U, V, 0.5, 0.5, 0.22, 0.32, ((0.62, 0.05, 0.07), (0.92, 0.91, 0.88), (0.75, 0.6, 0.2)))
    elif nom == "bourgogne":
        img[..., :3] = BLANC
        cu = U / 1.6
        n = 0.012 * np.sin(np.floor((cu + V) * 9) * 2.1) + 0.012 * np.sin(np.floor((cu - V) * 9) * 1.3)
        img[(np.abs(V - cu) < 0.06 + n) | (np.abs(V - (1 - cu)) < 0.06 + n), :3] = (0.70, 0.08, 0.08)
    elif nom == "louisiane_1861":
        cyc = [BLEU, BLANC, ROUGE]
        k = np.floor(V * 13).astype(np.int32) % 3
        img[..., :3] = np.asarray(cyc, np.float32)[k]
        cant = (U < 0.6) & (V > 6 / 13)
        img[cant, :3] = ROUGE
        img[cant & _etoile(U, V, 0.3, 6 / 13 + 3.5 / 13, 0.2), :3] = JAUNE
    elif nom == "violet_etoile":
        img[..., :3] = (0.30, 0.12, 0.45)
        img[_etoile(U, V, 0.8, 0.5, 0.3), :3] = BLANC
    elif nom == "bordeaux_embleme":
        img[..., :3] = (0.36, 0.10, 0.20)
        e = np.hypot(U - 0.8, V - 0.5)
        img[e < 0.3, :3] = BLANC
        img[(e < 0.26) & (np.abs(U - 0.8) + np.abs(V - 0.52) > 0.16), :3] = (0.78, 0.55, 0.25)
        img[(e < 0.26) & (np.abs(U - 0.8) < 0.04), :3] = (0.36, 0.10, 0.20)
    elif nom == "pontifical":
        img[..., :3] = np.where((U < 0.8)[..., None], JAUNE_PONT, (0.80, 0.79, 0.76))
        for s, coul in ((-1, (0.95, 0.75, 0.25)), (1, (0.80, 0.80, 0.82))):         # cles en sautoir
            p, q = np.array([1.2 - 0.18 * s, 0.25]), np.array([1.2 + 0.18 * s, 0.72])
            img[_seg(U, V, p, q) < 0.03, :3] = coul
            img[np.hypot(U - q[0], V - q[1]) < 0.07, :3] = coul
        tiare = (np.abs(U - 1.2) < 0.09 * (1.4 - (V - 0.72) / 0.22)) & (V > 0.72) & (V < 0.95)
        img[tiare, :3] = (0.92, 0.92, 0.92)
        img[tiare & (np.mod((V - 0.72) * 14, 1) < 0.3), :3] = (0.9, 0.7, 0.2)
    elif nom == "diocese":
        img[..., :3] = JAUNE_PONT
        img[V > 0.88, :3] = (0.80, 0.79, 0.76)
        _ecu(img, U, V, 0.8, 0.47, 0.42, 0.55, ((0.10, 0.18, 0.55), (0.92, 0.91, 0.88), (0.62, 0.05, 0.07)))
    bord = (U < 0.012) | (U > 1.588) | (V < 0.012) | (V > 0.988)
    img[bord, :3] *= 0.8
    return img


DRAPEAUX = ["etats_unis", "france", "royaume_uni", "espagne", "bourgogne", "louisiane_1861", "violet_etoile",
            "bordeaux_embleme", "pontifical", "diocese"]


def atlas_drapeaux(px_m=320, colonnes=2):
    """Atlas des drapeaux : cellules de 1,6 x 1,0 m ; rend (image, {nom: (u0, v0, du, dv)}) en coordonnees UV."""
    w, h = int(1.6 * px_m), int(1.0 * px_m)
    lignes = (len(DRAPEAUX) + colonnes - 1) // colonnes
    img = np.ones((lignes * h, colonnes * w, 4), np.float32)
    U, V = np.meshgrid((np.arange(w) + 0.5) / px_m, (np.arange(h) + 0.5) / px_m)
    rng = np.random.default_rng(17)
    grain = 0.94 + 0.06 * fbm(h, w, 3, rng, 2)
    cases = {}
    for k, nom in enumerate(DRAPEAUX):
        c, l = k % colonnes, k // colonnes
        d = drapeau(nom, U, V)
        d[..., :3] *= grain[..., None]
        img[l * h:(l + 1) * h, c * w:(c + 1) * w] = d
        cases[nom] = (c / colonnes, l / lignes, 1 / colonnes, 1 / lignes)
    return img, cases
