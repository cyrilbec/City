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
PEAUX = [(0.88, 0.68, 0.55), (0.80, 0.60, 0.46), (0.70, 0.50, 0.38), (0.92, 0.76, 0.64), (0.52, 0.36, 0.27)]
FONDS = [(0.12, 0.10, 0.05), (0.07, 0.07, 0.06), (0.17, 0.12, 0.07), (0.06, 0.09, 0.10), (0.20, 0.17, 0.12), (0.22, 0.15, 0.09)]
HABITS = [(0.05, 0.05, 0.06), (0.10, 0.09, 0.14), (0.16, 0.10, 0.07), (0.12, 0.17, 0.14), (0.04, 0.04, 0.04)]
CHEVEUX = [(0.05, 0.04, 0.03), (0.28, 0.20, 0.10), (0.50, 0.48, 0.44), (0.14, 0.10, 0.07), (0.62, 0.60, 0.56)]


def portrait(seed, w=192, h=240):
    """Buste a l'huile : visage clair sur fond sombre, veston, col blanc, noeud papillon ou jabot ; invente."""
    rng = np.random.default_rng(1000 + seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    X, Y = xx / w, yy / h
    fond = np.array(FONDS[rng.integers(len(FONDS))])
    img = fond[None, None, :] * (0.6 + 0.9 * (1 - Y)[..., None] * (0.6 + 0.7 * X[..., None]))
    peau = np.array(PEAUX[rng.integers(len(PEAUX))])
    habit = np.array(HABITS[rng.integers(len(HABITS))])
    cheveu = np.array(CHEVEUX[rng.integers(len(CHEVEUX))])
    femme = rng.random() < 0.3
    cx = 0.5 + rng.uniform(-0.05, 0.05)
    cy = 0.36 + rng.uniform(-0.03, 0.03)
    ep = (_ellipse(X, Y, cx, 1.12, 0.5, 0.52) < 1) & (Y > 0.6)
    img[ep] = habit * (0.8 + 0.7 * (1 - X[ep])[:, None])
    # chemise : triangle clair sous le cou, revers du veston plus sombres
    cv = (np.abs(X - cx) < (Y - 0.56) * 0.22) & (Y > 0.56) & (Y < 1.0) & ep
    img[cv] = (np.array([0.80, 0.76, 0.66]) if not femme else peau * 0.95) * (0.8 + 0.3 * Y[cv][:, None])
    if not femme and rng.random() < 0.8:
        nd = _ellipse(X, Y, cx, 0.62, 0.07, 0.022) < 1
        img[nd] = habit * 0.5
    cou = (np.abs(X - cx) < 0.075) & (Y > cy + 0.12) & (Y < 0.6)
    img[cou] = peau * 0.75
    if femme or rng.random() < 0.7:
        ch = _ellipse(X, Y, cx, cy - 0.03, 0.2, 0.25) < 1
        if femme:
            ch |= _ellipse(X, Y, cx, cy + 0.12, 0.24, 0.27) < 1
        img[ch] = cheveu * (0.7 + 0.5 * Y[ch][:, None])
    tete = _ellipse(X, Y, cx, cy, 0.158, 0.2)
    m = tete < 1
    lum = 0.62 + 0.45 * (1 - np.clip(tete, 0, 1)) + 0.35 * (0.5 - X)
    img[m] = peau[None, :] * lum[m][:, None]
    front = _ellipse(X, Y, cx, cy - 0.12, 0.16, 0.085) < 1
    if rng.random() < 0.7:
        img[front & m] = cheveu * 0.9
    for s in (-1, 1):
        ye = _ellipse(X, Y, cx + s * 0.062, cy - 0.015, 0.026, 0.013) < 1
        img[ye] = img[ye] * 0.22
        sour = _ellipse(X, Y, cx + s * 0.062, cy - 0.045, 0.034, 0.008) < 1
        img[sour & m] = img[sour & m] * 0.55
    nez = _ellipse(X, Y, cx, cy + 0.04, 0.014, 0.034) < 1
    img[nez & m] = img[nez & m] * 0.8
    mo = _ellipse(X, Y, cx, cy + 0.105, 0.05, 0.008) < 1
    img[mo] = peau * 0.4
    if rng.random() < 0.45:
        mou = _ellipse(X, Y, cx, cy + 0.082, 0.075, 0.016) < 1
        img[mou & m] = cheveu * 0.9
    img = flou(img.astype(np.float32), 2, 2)
    img = _vieillir(rng, img, 0.8)
    if rng.random() < 0.35:       # passe-partout creme
        bd = int(0.1 * w)
        mask = np.ones((h, w), bool)
        mask[bd:-bd, bd:-bd] = False
        img[mask] = np.array([0.72, 0.66, 0.50]) * (0.8 + 0.2 * rng.random())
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
def _trait(img, pts, ep):
    """Trace une polyligne (pixels) avec un pinceau carre d'epaisseur ep (1 = un pixel)."""
    h, w = img.shape[:2]
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        xs = np.linspace(x0, x1, n).astype(int)
        ys = np.linspace(y0, y1, n).astype(int)
        for dx in range(-ep, ep + 1):
            for dy in range(-ep, ep + 1):
                if dx * dx + dy * dy <= ep * ep + 1:
                    px, py = xs + dx, ys + dy
                    ok = (px >= 0) & (px < w) & (py >= 0) & (py < h)
                    img[py[ok], px[ok]] = 1.0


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


def griffonnages(seed, w=1024, h=1024, nb_mots=170):
    """Masque (0..1) de traits de feutre : 'mots' de boucles et de jambages, coeurs, etoiles, soulignes. Illisible."""
    rng = np.random.default_rng(5000 + seed)
    m = np.zeros((h, w), np.float32)
    for _ in range(nb_mots):
        x, y = rng.uniform(0.02, 0.85) * w, rng.uniform(0.03, 0.97) * h
        taille = rng.uniform(0.025, 0.05) * h
        ang = rng.uniform(-0.5, 0.5) + (math.pi / 2 if rng.random() < 0.12 else 0)
        ep = int(rng.choice([1, 2, 2]))
        kind = rng.random()
        if kind < 0.72:            # un mot de n lettres
            n = int(rng.integers(3, 9))
            pen = rng.uniform(0.15, 0.45)
            for _l in range(n):
                nb = int(rng.integers(3, 7))
                loc = [(rng.uniform(0, 0.6) * taille, rng.uniform(-0.8, 0.8) * taille) for _ in range(nb)]
                pts = [(x + (lx + 0.0) * math.cos(ang) - ly * math.sin(ang), y + lx * math.sin(ang) + ly * math.cos(ang)) for lx, ly in loc]
                _trait(m, _lisser(pts), ep)
                x += taille * 0.65 * math.cos(ang)
                y += taille * 0.65 * math.sin(ang) + rng.uniform(-pen, pen) * 2
            if rng.random() < 0.4:   # souligne
                _trait(m, [(x - n * taille * 0.65 * math.cos(ang), y + taille * 0.9), (x, y + taille * 0.9 + rng.uniform(-3, 3))], ep)
        elif kind < 0.84:
            _trait(m, _coeur(x, y, taille * 1.2), ep)
        elif kind < 0.92:
            pts = [(x + taille * math.cos(a), y + taille * math.sin(a)) for a in np.arange(0, 2 * math.pi * 2.5, 2 * math.pi * 2 / 5)]
            _trait(m, pts, ep)
        else:
            cx, cy = x, y
            pts = [(cx + (taille * (0.4 + 0.1 * k)) * math.cos(0.8 * k), cy + (taille * (0.4 + 0.1 * k)) * math.sin(0.8 * k)) for k in range(18)]
            _trait(m, _lisser(pts), ep)
    return flou(m, 1, 1)


def griffonnages_creme(seed=1, w=1024, h=1024):
    """Encre noire sur enduit creme jauni : rgba."""
    rng = np.random.default_rng(5500 + seed)
    m = griffonnages(seed, w, h, 190)
    base = np.array([0.88, 0.78, 0.52])[None, None, :] * (0.85 + 0.3 * _fbm(rng, h, w, 80)[..., None])
    encre = np.array([0.06, 0.05, 0.05])
    img = base * (1 - 0.92 * m[..., None]) + encre * (0.92 * m[..., None])
    return _rgba(np.clip(img, 0, 1))


def griffonnages_bois(seed=2, w=1024, h=1024):
    """Feutre blanc et argent sur bois sombre : rgba."""
    rng = np.random.default_rng(5600 + seed)
    m = griffonnages(seed, w, h, 120)
    bois = np.array([0.20, 0.09, 0.045])[None, None, :] * (0.7 + 0.7 * _fbm(rng, h, w, 40)[..., None])
    encre = np.array([0.75, 0.70, 0.60])
    img = bois * (1 - 0.8 * m[..., None]) + encre * (0.8 * m[..., None])
    return _rgba(np.clip(img, 0, 1))
