"""Images peintes par le calcul pour l'interieur du Napoleon : portraits, gravures, photos, affiches (inventes), griffonnages.

numpy seulement (celui de Blender), graines fixes, aucun fichier lu ni ecrit, aucun texte, aucune oeuvre reelle :
  - portraits : visages flous generiques (ellipses ombrees, cols, noeuds papillon), fonds sombres de vieille peinture ;
  - gravures : paysages, navires, facades a traits de hachures sur papier jauni ;
  - photos : groupes noir et blanc, taches floues ;
  - affiches : aplats et formes sans lettres ;
  - griffonnages : traits de feutre aleatoires (boucles, coeurs, zigzags, etoiles) qui imitent l'ecriture sans former aucun mot.
Chaque fonction rend un tableau float32 (hauteur, largeur, 4), ligne 0 en haut.
"""
import math

import numpy as np


# ------------------------------------------------------------------------ outils
def _box(a, r):
    """Flou boite separable de rayon r sur les deux premiers axes."""
    if r < 1:
        return a
    out = a
    for ax in (0, 1):
        n = out.shape[ax]
        pad = [(0, 0)] * out.ndim
        pad[ax] = (r + 1, r)
        p = np.pad(out, pad, mode="edge")
        c = np.cumsum(p, axis=ax, dtype=np.float64)
        sl_hi = [slice(None)] * out.ndim
        sl_lo = [slice(None)] * out.ndim
        sl_hi[ax] = slice(2 * r + 1, 2 * r + 1 + n)
        sl_lo[ax] = slice(0, n)
        out = (c[tuple(sl_hi)] - c[tuple(sl_lo)]) / (2 * r + 1)
    return out.astype(np.float32)


def flou(a, rayon, passes=2):
    for _ in range(passes):
        a = _box(a, int(rayon))
    return a


def _bruit(rng, h, w, echelle):
    """Bruit de valeur lisse (0..1), echelle = taille de maille en pixels."""
    gh, gw = max(2, h // echelle + 2), max(2, w // echelle + 2)
    g = rng.random((gh, gw)).astype(np.float32)
    ys = np.linspace(0, gh - 1.001, h)
    xs = np.linspace(0, gw - 1.001, w)
    y0, x0 = ys.astype(int), xs.astype(int)
    fy, fx = (ys - y0)[:, None], (xs - x0)[None, :]
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    a = g[y0][:, x0] * (1 - fx) + g[y0][:, x0 + 1] * fx
    b = g[y0 + 1][:, x0] * (1 - fx) + g[y0 + 1][:, x0 + 1] * fx
    return (a * (1 - fy) + b * fy).astype(np.float32)


def _fbm(rng, h, w, base, oct=4):
    t = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(oct):
        t += amp * _bruit(rng, h, w, max(1, base // (2 ** o)))
        tot += amp
        amp *= 0.5
    return t / tot


def _ellipse(X, Y, cx, cy, rx, ry):
    return ((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2


def _rgba(rgb):
    return np.dstack([rgb[..., 0], rgb[..., 1], rgb[..., 2], np.ones(rgb.shape[:2], np.float32)]).astype(np.float32)


def _vieillir(rng, img, force=1.0):
    """Craquelures, taches, vignettage, jaunissement du vernis."""
    h, w = img.shape[:2]
    n = _fbm(rng, h, w, max(4, w // 5))
    img = img * (0.78 + 0.35 * n[..., None]) * np.array([1.0, 0.92, 0.72])[None, None, :] ** (0.35 * force)
    yy, xx = np.mgrid[0:h, 0:w]
    v = 1 - 0.45 * (((xx / w - 0.5) ** 2 + (yy / h - 0.5) ** 2) * 2)
    img = img * np.clip(v, 0.4, 1)[..., None]
    fin = rng.random((h, w)).astype(np.float32)
    img = img * (0.94 + 0.06 * fin[..., None])
    return img


# --------------------------------------------------------------------- portraits
PEAUX = [(0.82, 0.56, 0.40), (0.76, 0.50, 0.34), (0.66, 0.42, 0.28), (0.86, 0.62, 0.46), (0.50, 0.32, 0.22)]
FONDS = [(0.12, 0.10, 0.05), (0.07, 0.07, 0.06), (0.17, 0.12, 0.07), (0.06, 0.09, 0.10), (0.20, 0.17, 0.12), (0.22, 0.15, 0.09)]
HABITS = [(0.035, 0.032, 0.035), (0.045, 0.045, 0.07), (0.07, 0.04, 0.03), (0.04, 0.06, 0.05), (0.025, 0.025, 0.025)]
CHEVEUX = [(0.05, 0.04, 0.03), (0.22, 0.15, 0.08), (0.36, 0.34, 0.31), (0.12, 0.08, 0.05), (0.42, 0.40, 0.37)]


def portrait(seed, w=224, h=280):
    """Buste a l'huile : fond sombre brun, veston et col tres sombres, chemise claire etroite, tete ovale modelee par une
    lumiere venant de la gauche (orbites, nez, bouche, oreilles, cheveux a meches), teint chaud. Invente, aucun modele reel."""
    rng = np.random.default_rng(1000 + seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    X, Y = xx / w, yy / h
    fond = np.array(FONDS[rng.integers(len(FONDS))])
    img = fond[None, None, :] * (0.55 + 0.9 * (1 - Y)[..., None] * (0.5 + 0.8 * (1 - X[..., None]))) * (0.85 + 0.3 * _fbm(rng, h, w, 14)[..., None])
    peau = np.array(PEAUX[rng.integers(len(PEAUX))])
    habit = np.array(HABITS[rng.integers(len(HABITS))])
    cheveu = np.array(CHEVEUX[rng.integers(len(CHEVEUX))])
    femme = rng.random() < 0.28
    cx = 0.5 + rng.uniform(-0.04, 0.04)
    cy = 0.37 + rng.uniform(-0.02, 0.02)
    tourne = rng.uniform(-0.035, 0.035)           # trois quarts : decalage du nez et des traits
    # buste : epaules larges, tissu sombre a plis
    ep = (_ellipse(X, Y, cx, 1.2, 0.46, 0.56) < 1) & (Y > 0.58)
    plis = 0.8 + 0.35 * _fbm(rng, h, w, 9)[..., None] + 0.2 * np.sin((X * 14 + Y * 5)[..., None])
    lum_tissu = (0.7 + 0.8 * (1 - X)[..., None])
    img[ep] = (habit[None, None, :] * plis * lum_tissu)[ep]
    # chemise : triangle clair etroit, plastron ; col blanc
    cv = (np.abs(X - cx) < (Y - 0.56) * 0.17) & (Y > 0.56) & (Y < 0.98) & ep
    if femme:
        img[cv] = peau * 0.85 * (0.8 + 0.3 * Y[cv][:, None])
    else:
        img[cv] = np.array([0.62, 0.58, 0.48]) * (0.75 + 0.3 * (1 - np.abs(X[cv] - cx) * 5)[:, None])
        col = (np.abs(np.abs(X - cx) - 0.075 - (Y - 0.56) * 0.3) < 0.016) & (Y > 0.54) & (Y < 0.68)
        img[col] = np.array([0.68, 0.64, 0.54])
        if rng.random() < 0.8:
            nd = _ellipse(X, Y, cx, 0.64, 0.06, 0.02) < 1
            img[nd] = habit * 0.6
    # cou (ombre sous le menton)
    cou = (np.abs(X - cx) < 0.068) & (Y > cy + 0.14) & (Y < 0.6)
    ombre = np.clip(1.15 - (Y - cy - 0.14) * 0, 0, 1) * (0.55 + 0.35 * np.clip((Y - cy - 0.2) * 6, 0, 1))
    img[cou] = (peau[None, :] * ombre[cou][:, None])
    # cheveux derriere la tete
    if femme or rng.random() < 0.8:
        ch = _ellipse(X, Y, cx, cy - 0.025, 0.205, 0.255) < 1
        if femme:
            ch |= _ellipse(X, Y, cx, cy + 0.12, 0.235, 0.28) < 1
        meches = 0.75 + 0.45 * _fbm(rng, h, w, 40)[..., None] 
        img[ch] = (cheveu[None, None, :] * meches * (0.6 + 0.6 * (1 - X)[..., None]))[ch]
    # tete en oeuf : plus large au front qu'au menton
    dy = (Y - cy) / 0.205
    larg = 0.150 * (1 - 0.30 * np.clip(dy, -1, 1) ** 2 * (dy > 0) - 0.10 * (dy < 0) * dy ** 2)
    tete = ((X - cx - tourne * 0.4) / np.maximum(larg, 1e-3)) ** 2 + dy ** 2
    m = tete < 1
    rond = np.sqrt(np.clip(1 - tete, 0, 1))        # normale approchee : 0 au bord, 1 au centre
    lum = 0.30 + 0.55 * rond + 0.55 * (0.45 - X) * (0.4 + rond) - 0.1 * (dy > 0.55)
    chaud = peau * np.array([1.0, 0.95, 0.9])
    base = chaud[None, None, :] * np.clip(lum, 0.15, 1.15)[..., None]
    # joues plus rouges, front plus clair
    joues = np.zeros((h, w), np.float32)
    for s in (-1, 1):
        joues += np.exp(-((X - cx - s * 0.085) ** 2 / 0.0016 + (Y - cy - 0.05) ** 2 / 0.0030))
    base = base * (1 + 0.18 * joues[..., None] * np.array([0.6, -0.15, -0.3])[None, None, :] + 0.0)
    img[m] = base[m]
    # orbites : fortes ombres douces + sourcils
    for s in (-1, 1):
        ex = cx + s * 0.064 + tourne * 0.6
        orb = np.exp(-((X - ex) ** 2 / 0.0020 + (Y - cy + 0.012) ** 2 / 0.0007))
        img[m] = img[m] * (1 - 0.55 * orb[m][:, None])
        oeil = _ellipse(X, Y, ex, cy - 0.012, 0.024, 0.0095) < 1
        img[oeil & m] = np.array([0.80, 0.72, 0.62]) * 0.75
        iris = _ellipse(X, Y, ex + s * 0.0, cy - 0.012, 0.0105, 0.0095) < 1
        img[iris & m] = np.array([0.05, 0.035, 0.03])
        sour = _ellipse(X, Y, ex, cy - 0.045, 0.034, 0.0075) < 1
        img[sour & m] = cheveu * 0.7
    # nez : arete claire d'un cote, ombre de l'autre, narines
    nez = np.exp(-((X - cx - tourne + 0.008) ** 2 / 0.00006 + (Y - cy - 0.02) ** 2 / 0.0014))
    img[m] = img[m] * (1 + 0.16 * nez[m][:, None])
    ombre_nez = np.exp(-((X - cx - tourne - 0.032) ** 2 / 0.00022 + (Y - cy - 0.045) ** 2 / 0.0011))
    img[m] = img[m] * (1 - 0.42 * ombre_nez[m][:, None])
    narine = _ellipse(X, Y, cx + tourne, cy + 0.072, 0.03, 0.007) < 1
    img[narine & m] = img[narine & m] * 0.5
    # bouche : levre inferieure rosee, ligne sombre
    bouche = _ellipse(X, Y, cx + tourne * 0.6, cy + 0.115, 0.043, 0.012) < 1
    img[bouche & m] = img[bouche & m] * np.array([1.0, 0.62, 0.58]) * 0.8
    ligne = _ellipse(X, Y, cx + tourne * 0.6, cy + 0.108, 0.043, 0.0035) < 1
    img[ligne & m] = peau * 0.25
    menton = np.exp(-((X - cx) ** 2 / 0.003 + (Y - cy - 0.178) ** 2 / 0.0012))
    img[m] = img[m] * (1 - 0.18 * menton[m][:, None])
    if rng.random() < 0.4:                       # moustache ou favoris
        mou = _ellipse(X, Y, cx + tourne * 0.6, cy + 0.093, 0.062, 0.014) < 1
        img[mou & m] = cheveu * 0.85
    if (not femme) and rng.random() < 0.3:       # barbe
        ba = (tete > 0.5) & m & (Y > cy + 0.08)
        img[ba] = cheveu * 0.8
    if rng.random() < 0.7:                       # cheveux au front
        front = (_ellipse(X, Y, cx, cy - 0.115, 0.158, 0.075) < 1) & m
        img[front] = (cheveu[None, :] * (0.7 + 0.5 * rng.random((front.sum(), 1))))
    oreilles = [(_ellipse(X, Y, cx + s * 0.157, cy + 0.02, 0.014, 0.03) < 1) & ~m for s in (-1, 1)]
    for o in oreilles:
        img[o] = peau * 0.55
    img = flou(img.astype(np.float32), 1, 2)
    touche = _fbm(rng, h, w, 48)[..., None]                       # coups de pinceau : modulation douce du ton
    img = img * (0.88 + 0.24 * touche) * np.array([1.03, 0.99, 0.94])[None, None, :]
    img = _vieillir(rng, img, 0.7)
    if rng.random() < 0.3:        # passe-partout creme
        bd = int(0.09 * w)
        mask = np.ones((h, w), bool)
        mask[bd:-bd, bd:-bd] = False
        img[mask] = np.array([0.62, 0.55, 0.40]) * (0.8 + 0.2 * rng.random())
    return _rgba(np.clip(img, 0, 1))


# ---------------------------------------------------------------------- gravures
def gravure(seed, w=240, h=180):
    rng = np.random.default_rng(2000 + seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    X, Y = xx / w, yy / h
    papier = np.array([0.86, 0.78, 0.60]) * (0.85 + 0.2 * _fbm(rng, h, w, 24)[..., None])
    encre = np.array([0.22, 0.14, 0.08])
    t = np.zeros((h, w), np.float32)
    genre = seed % 3
    horizon = rng.uniform(0.45, 0.65)
    if genre == 0:       # paysage : collines hachurees, arbres
        for k in range(3):
            base = horizon + 0.08 * k
            ligne = base - 0.07 * np.sin(X * rng.uniform(2, 5) + rng.uniform(0, 6)) * (1 - 0.2 * k)
            zone = Y > ligne
            hach = (np.sin((X * 90 + Y * 40) * (1 + 0.3 * k)) > 0.2 - 0.3 * k)
            t[zone & hach] += 0.35
        for _ in range(7):
            ax, ay = rng.uniform(0.1, 0.9), horizon + rng.uniform(-0.05, 0.12)
            tr = (_ellipse(X, Y, ax, ay - 0.08, 0.04, 0.07) < 1) & (rng.random((h, w)) < 0.7)
            t[tr] += 0.6
            t[(np.abs(X - ax) < 0.004) & (Y > ay - 0.03) & (Y < ay + 0.02)] += 0.7
    elif genre == 1:     # navire sur l'eau
        t[(Y > horizon) & (np.sin(Y * 140 + X * 8) > 0.1)] += 0.25
        hx = rng.uniform(0.35, 0.6)
        coque = (np.abs(X - hx) < 0.2 - 2.2 * np.maximum(0, (Y - (horizon - 0.02)) * 0.4)) & (Y > horizon - 0.04) & (Y < horizon + 0.02)
        t[coque] += 0.9
        for mx in (hx - 0.1, hx, hx + 0.1):
            t[(np.abs(X - mx) < 0.003) & (Y > 0.15) & (Y < horizon - 0.04)] += 0.8
            voile = (np.abs(X - mx) < 0.045) & (Y > 0.2) & (Y < horizon - 0.1)
            t[voile & (rng.random((h, w)) < 0.35)] += 0.4
    else:                # facade a galerie
        for i in range(5):
            x0 = 0.1 + i * 0.16
            t[(X > x0) & (X < x0 + 0.13) & (Y > 0.25) & (Y < 0.85) & (np.sin(Y * 100) > 0.0)] += 0.3
            for j in range(3):
                t[(X > x0 + 0.02) & (X < x0 + 0.05) & (Y > 0.32 + j * 0.17) & (Y < 0.42 + j * 0.17)] += 0.7
        t[(Y > 0.22) & (Y < 0.25) & (X > 0.08) & (X < 0.92)] += 0.9
    t[(X < 0.02) | (X > 0.98) | (Y < 0.02) | (Y > 0.98)] += 0.0
    t = flou(np.clip(t, 0, 1), 1, 1)
    img = papier * (1 - t[..., None]) + encre[None, None, :] * t[..., None]
    img = _vieillir(rng, img.astype(np.float32), 0.6)
    return _rgba(np.clip(img, 0, 1))


def photo_nb(seed, w=200, h=150):
    rng = np.random.default_rng(3000 + seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    X, Y = xx / w, yy / h
    g = 0.55 + 0.25 * _fbm(rng, h, w, 40) + 0.2 * (0.5 - Y)
    for _ in range(rng.integers(6, 14)):       # silhouettes de groupe
        px, py = rng.uniform(0.1, 0.9), rng.uniform(0.45, 0.8)
        g[_ellipse(X, Y, px, py - 0.1, 0.035, 0.05) < 1] = rng.uniform(0.5, 0.7)
        g[(_ellipse(X, Y, px, py + 0.12, 0.06, 0.14) < 1)] = rng.uniform(0.08, 0.3)
    g = flou(g.astype(np.float32), 1, 2)
    g = _vieillir(rng, np.dstack([g, g, g]).astype(np.float32), 0.0)
    grise = g.mean(axis=2, keepdims=True) * np.array([1.0, 0.97, 0.9])[None, None, :]
    return _rgba(np.clip(grise, 0, 1))


def affiche(seed, w=180, h=250):
    """Affiches sans lettres : aplats, grandes formes, bandes ; plusieurs partis pris graphiques."""
    rng = np.random.default_rng(4000 + seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    X, Y = xx / w, yy / h
    paletes = [((0.10, 0.14, 0.26), (0.85, 0.72, 0.45)), ((0.50, 0.10, 0.08), (0.90, 0.82, 0.62)), ((0.08, 0.09, 0.10), (0.75, 0.30, 0.15)),
               ((0.72, 0.62, 0.42), (0.20, 0.12, 0.08)), ((0.12, 0.28, 0.25), (0.88, 0.80, 0.60)), ((0.20, 0.16, 0.30), (0.90, 0.60, 0.30))]
    fond, clair = (np.array(c) for c in paletes[seed % len(paletes)])
    img = fond[None, None, :] * (0.7 + 0.5 * (1 - Y)[..., None])
    style = (seed // len(paletes) + seed) % 3
    if style == 0:
        forme = _ellipse(X, Y, 0.5, 0.42, 0.3, 0.2) < 1
        img[forme] = clair * (0.6 + 0.5 * Y[forme][:, None])
        img[(_ellipse(X, Y, 0.5, 0.42, 0.12, 0.2) < 1) & ~(_ellipse(X, Y, 0.5, 0.42, 0.05, 0.2) < 1)] *= 0.5
    elif style == 1:
        for k in range(6):
            img[(Y > 0.1 + k * 0.13) & (Y < 0.16 + k * 0.13) & (np.abs(X - 0.5) < 0.38 - 0.03 * k)] = clair * (0.55 + 0.08 * k)
    else:
        tri = (Y > 0.15) & (Y < 0.7) & (np.abs(X - 0.5) < (Y - 0.15) * 0.6)
        img[tri] = clair * 0.9
        img[_ellipse(X, Y, 0.5, 0.5, 0.05, 0.05) < 1] = fond * 0.6
    img[(Y > 0.82) & (Y < 0.86) & (X > 0.12) & (X < 0.88)] = clair * 0.85
    img[(Y > 0.9) & (Y < 0.93) & (X > 0.3) & (X < 0.7)] = clair * 0.7
    img = flou(img.astype(np.float32), 1, 1)
    img = _vieillir(rng, img, 0.3)
    return _rgba(np.clip(img, 0, 1))


# ------------------------------------------------------------------ griffonnages
def _trait(img, pts, ep, lab=None, cid=0):
    """Trace une polyligne (pixels) avec un pinceau rond d'epaisseur ep ; lab memorise la couleur de feutre (indice)."""
    h, w = img.shape[:2]
    P = [np.asarray(p, np.float32) for p in pts]
    seg = []
    for p, q in zip(P[:-1], P[1:]):
        n = int(max(abs(q[0] - p[0]), abs(q[1] - p[1]))) + 1
        seg.append(np.linspace(p, q, n))
    if not seg:
        return
    xy = np.concatenate(seg).astype(int)
    for dx in range(-ep, ep + 1):
        for dy in range(-ep, ep + 1):
            if dx * dx + dy * dy <= ep * ep + 1:
                px, py = xy[:, 0] + dx, xy[:, 1] + dy
                ok = (px >= 0) & (px < w) & (py >= 0) & (py < h)
                img[py[ok], px[ok]] = 1.0
                if lab is not None:
                    lab[py[ok], px[ok]] = cid


def _lisser(pts, sub=5):
    """Catmull-Rom : rend les traits arrondis comme de l'ecriture cursive."""
    p = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = (np.array(q, np.float32) for q in p[i - 1:i + 3])
        for t in np.linspace(0, 1, sub, endpoint=False):
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(np.array(p[-2], np.float32))
    return out


def _coeur(cx, cy, s):
    t = np.linspace(0, 2 * math.pi, 28)
    x = 16 * np.sin(t) ** 3
    y = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
    return [(cx + s * a / 17, cy + s * b / 17) for a, b in zip(x, y)]


def griffonnages(seed, w=1024, h=1024, nb_mots=170, nb_couleurs=1, poids_couleurs=None):
    """Traits de feutre : 'mots' de boucles et de jambages, signatures a grands paraphes, coeurs, etoiles, spirales,
    soulignes, dates en chiffres illisibles. Rend (masque 0..1, indices de couleur). Aucun mot ne se lit."""
    rng = np.random.default_rng(5000 + seed)
    m = np.zeros((h, w), np.float32)
    lab = np.zeros((h, w), np.uint8)
    echelle = h / 1024.0
    for _ in range(nb_mots):
        x, y = rng.uniform(0.0, 0.95) * w, rng.uniform(0.0, 1.0) * h
        taille = rng.uniform(0.014, 0.05) * h
        ang = rng.uniform(-0.6, 0.6) + (math.pi / 2 if rng.random() < 0.15 else 0) + (math.pi if rng.random() < 0.1 else 0)
        ep = max(1, int(round(rng.choice([1, 1.5, 2, 2, 3]) * echelle)))
        cid = int(rng.choice(nb_couleurs, p=poids_couleurs)) if nb_couleurs > 1 else 0
        kind = rng.random()
        if kind < 0.55:            # un mot de n lettres
            n = int(rng.integers(3, 10))
            pen = rng.uniform(0.1, 0.4)
            x0, y0 = x, y
            for _l in range(n):
                nb = int(rng.integers(3, 7))
                loc = [(rng.uniform(0, 0.6) * taille, rng.uniform(-0.8, 0.8) * taille) for _ in range(nb)]
                pts = [(x + lx * math.cos(ang) - ly * math.sin(ang), y + lx * math.sin(ang) + ly * math.cos(ang)) for lx, ly in loc]
                _trait(m, _lisser(pts), ep, lab, cid)
                x += taille * 0.62 * math.cos(ang)
                y += taille * 0.62 * math.sin(ang) + rng.uniform(-pen, pen) * 2
            if rng.random() < 0.45:
                _trait(m, [(x0, y0 + taille * 0.95), (x, y + taille * 0.95 + rng.uniform(-4, 4))], ep, lab, cid)
        elif kind < 0.72:          # signature : grand paraphe fluide
            n = int(rng.integers(7, 14))
            pts = []
            for k in range(n):
                pts.append((x + k * taille * 0.7 * math.cos(ang) + rng.uniform(-0.2, 0.2) * taille * 2,
                            y + k * taille * 0.7 * math.sin(ang) + math.sin(k * 1.7 + rng.uniform(0, 3)) * taille * 1.4))
            _trait(m, _lisser(pts, 6), ep, lab, cid)
            _trait(m, [(pts[0][0], pts[0][1] + taille * 2), (pts[-1][0], pts[-1][1] + taille * 2.2)], ep, lab, cid)
        elif kind < 0.82:
            _trait(m, _coeur(x, y, taille * rng.uniform(1.0, 2.2)), ep, lab, cid)
            if rng.random() < 0.5:
                _trait(m, _coeur(x + taille * 0.3, y - taille * 0.2, taille * 0.8), ep, lab, cid)
        elif kind < 0.9:
            ar = taille * rng.uniform(0.8, 1.6)
            pts = [(x + ar * math.cos(a), y + ar * math.sin(a)) for a in np.arange(0, 2 * math.pi * 2.5, 2 * math.pi * 2 / 5)]
            _trait(m, pts, ep, lab, cid)
        elif kind < 0.95:          # spirale
            pts = [(x + (taille * (0.2 + 0.09 * k)) * math.cos(0.8 * k), y + (taille * (0.2 + 0.09 * k)) * math.sin(0.8 * k)) for k in range(22)]
            _trait(m, _lisser(pts), ep, lab, cid)
        else:                      # date : quelques chiffres illisibles separes par des barres
            for k in range(int(rng.integers(4, 8))):
                loc = [(rng.uniform(0, 0.4) * taille, rng.uniform(-0.8, 0.8) * taille) for _ in range(4)]
                pts = [(x + k * taille * 0.45 + lx, y + ly) for lx, ly in loc]
                _trait(m, _lisser(pts), ep, lab, cid)
    return flou(m, 1, 1), lab


ENCRES_CREME = [(0.05, 0.045, 0.045), (0.55, 0.06, 0.05), (0.07, 0.12, 0.45), (0.05, 0.30, 0.12)]
ENCRES_BOIS = [(0.80, 0.77, 0.68), (0.85, 0.80, 0.55), (0.70, 0.12, 0.08), (0.40, 0.55, 0.80)]


def _composer(base, m, lab, encres, opacite):
    pal = np.array(encres, np.float32)
    ink = pal[np.clip(lab, 0, len(pal) - 1)]
    a = (opacite * m)[..., None]
    return base * (1 - a) + ink * a


def griffonnages_creme(seed=1, w=2048, h=2048):
    """Feutre (noir surtout, un peu de rouge, bleu, vert) tres dense sur enduit creme jauni : rgba."""
    rng = np.random.default_rng(5500 + seed)
    m, lab = griffonnages(seed, w, h, 380, 4, [0.72, 0.12, 0.10, 0.06])
    base = np.array([0.90, 0.78, 0.52])[None, None, :] * (0.82 + 0.3 * _fbm(rng, h, w, 160)[..., None])
    return _rgba(np.clip(_composer(base, m, lab, ENCRES_CREME, 0.93), 0, 1))


def griffonnages_bois(seed=2, w=2048, h=2048):
    """Feutre blanc, argent, rouge, bleu sur bois sombre : rgba."""
    rng = np.random.default_rng(5600 + seed)
    m, lab = griffonnages(seed, w, h, 260, 4, [0.55, 0.2, 0.15, 0.10])
    bois = np.array([0.20, 0.09, 0.045])[None, None, :] * (0.7 + 0.7 * _fbm(rng, h, w, 80)[..., None])
    return _rgba(np.clip(_composer(bois, m, lab, ENCRES_BOIS, 0.85), 0, 1))
