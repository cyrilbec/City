"""Modèles de forêt (Blender), communs aux zones boisées : grands résineux à écorce cannelée (séquoias de 3 à 80 m),
tronc géant couché et creux, souches, grumes, fougères, oxalis, trilles, litière d'aiguilles, mousses, rochers moussus.
Rien de propre à une zone ici : les tailles et les teintes viennent des fiches du catalogue (monde/commun/nature_modeles.json).

Chargé par modeles.py (à sa dernière ligne), qui ajoute FABRIQUES à ses fabriques. Mêmes conventions : mètres, z vers le
haut, pivot au sol, axe x vers l'avant, couleur par sommet « Col » (multiplie la photo d'écorce), tirages à graine fixe.
"""
import math

import numpy as np

from modeles import M, caillasse, courbe, lin, pose, rngd, variante

TAU = 2 * math.pi


def ecart_angle(a, b):
    return (np.asarray(a) - b + math.pi) % TAU - math.pi


def bruit_ang(a, z, rng, n=4, fa=(2, 7), fz=(0.1, 0.9)):
    """Bruit lisse et périodique en angle : somme de quelques sinus, dans [-1, 1] environ."""
    r = 0.0
    for _ in range(n):
        r = r + np.sin(a * rng.integers(fa[0], fa[1]) + z * rng.uniform(*fz) + rng.uniform(0, TAU))
    return r / n * 1.6


def surface(x, V, C, mat, tuile=(1.0, 1.0), ferme=True, inverse=False, trou=None, tourne=False):
    """Grille (rangs, colonnes, 3) en quadrilatères ; ferme : la dernière colonne rejoint la première.
    UV en mètres / tuile, le long des rangs (v) et autour (u). trou : masque (rangs - 1, colonnes - 1) des faces ôtées."""
    nr, nc = V.shape[:2]
    lu = np.linalg.norm(np.diff(np.concatenate([V, V[:, :1]], 1) if ferme else V, axis=1), axis=2)
    perim = float(np.median(lu.sum(1)))
    lv = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(V.mean(axis=1), axis=0), axis=1))])
    tours = max(1, round(perim / tuile[0]))
    ncf = nc if ferme else nc - 1
    ordinaire = np.median(lu, axis=1) * 1.7                                # au-delà, une face « en travers » (dent, creux)
    base = x.n
    x.v.append(V.reshape(-1, 3))
    x.c.append(np.broadcast_to(C, V.shape).reshape(-1, 3).copy())
    for i in range(nr - 1):
        for j in range(ncf):
            if trou is not None and trou[i, j]:
                continue
            j1 = (j + 1) % nc
            q = [base + i * nc + j, base + i * nc + j1, base + (i + 1) * nc + j1, base + (i + 1) * nc + j]
            u0, u1 = tours * j / ncf, tours * (j + 1) / ncf
            v0, v1 = lv[i] / tuile[1], lv[i + 1] / tuile[1]
            uv = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
            if lu[i, j] > ordinaire[i] or lu[i + 1, j] > ordinaire[i + 1]:
                # paroi d'un creux, flanc d'une dent : la photo est projetée à plat, sinon elle s'écrase en rayures
                Q = np.array((V[i, j], V[i, j1], V[i + 1, j1], V[i + 1, j]))
                nf = np.cross(Q[2] - Q[0], Q[3] - Q[1])
                nf = nf / (np.linalg.norm(nf) + 1e-12)
                if abs(nf[2]) > 0.75:
                    uv = [(p_[0] / tuile[0], p_[1] / tuile[1]) for p_ in Q]
                else:
                    t_ = np.array((-nf[1], nf[0], 0.0)) / (math.hypot(nf[0], nf[1]) + 1e-12)
                    uv = [(float(p_ @ t_) / tuile[0], p_[2] / tuile[1]) for p_ in Q]
            if tourne:                             # le fil du bois suit le tour (cernes d'une cassure), pas le rayon
                uv = [(b_, a_) for a_, b_ in uv]
            if inverse:
                q, uv = q[::-1], uv[::-1]
            x.f.append(q)
            x.m.append(mat)
            x.uv.extend(uv)
    x.n += nr * nc


def uv_plat(x, mats=(0, 1), tuile=(1.2, 1.8)):
    """Échardes, lèvres, éclats ajoutés face par face : projetés à plat sur la photo. Sans UV, ils sortent en aplats gris."""
    V = np.concatenate(x.v)
    boucle = 0
    for f, m in zip(x.f, x.m):
        n = len(f)
        if m in mats and all(x.uv[boucle + k][0] == 0 and x.uv[boucle + k][1] == 0 for k in range(n)):
            Q = V[list(f)]
            nf = np.cross(Q[1] - Q[0], Q[-1] - Q[0])
            nf = nf / (np.linalg.norm(nf) + 1e-12)
            a = np.array((0.0, 0.0, 1.0)) if abs(nf[2]) < 0.75 else np.array((1.0, 0.0, 0.0))     # le fil : vertical, ou selon x
            t = np.cross(a, nf)
            t /= np.linalg.norm(t) + 1e-12
            for k in range(n):
                x.uv[boucle + k] = (float(Q[k] @ t) / tuile[0] + 0.137, float(Q[k] @ np.cross(nf, t)) / tuile[1] + 0.291)
        boucle += n


# ------------------------------------------------------------------ écorce de résineux géant
class Ecorce:
    """Sillons verticaux profonds et sinueux, crêtes fibreuses : (creux 0..1, teinte) à l'angle a et à la hauteur z."""

    def __init__(s, rng, rayon, pas=0.46, vrille=0.012):
        s.k = max(6, int(round(TAU * rayon / pas)))
        s.p = rng.uniform(0, TAU, 8)
        s.vrille = vrille
        s.ton = rng.uniform(-1, 1, 4 * s.k + 3)

    def lire(s, a, z):
        p = s.p
        u = s.k * (a + s.vrille * z) + 1.5 * np.sin(z * 0.23 + 3 * a + p[0]) + 0.8 * np.sin(z * 0.61 - 5 * a + p[1]) + 0.35 * np.sin(z * 2.3 + 11 * a + p[2])
        v = 2.0 * s.k * (a + s.vrille * z) + 1.9 * np.sin(z * 0.37 - 4 * a + p[3]) + 0.7 * np.sin(z * 1.3 + 7 * a + p[4])
        c1 = np.clip(1 - np.abs(np.sin(u * 0.5)) * 2.3, 0, 1)                       # les grands sillons
        c2 = np.clip(1 - np.abs(np.sin(v * 0.5)) * 3.0, 0, 1) * np.clip(0.55 + 0.6 * np.sin(z * 0.9 + 9 * a + p[5]), 0, 1)
        fib = np.sin(5.3 * s.k * (a + s.vrille * z) + 2.0 * np.sin(z * 0.8 + 13 * a)) * 0.5 + 0.5      # fibres fines
        creux = np.maximum(c1, c2 * 0.6)
        ton = s.ton[(np.floor(u / TAU).astype(int)) % len(s.ton)]                   # chaque crête a sa teinte
        return creux, fib, ton


ROUX = lin(0.98, 0.46, 0.27)          # crêtes : brun roux (multiplie la photo d'écorce)
SILLON = lin(0.20, 0.085, 0.052)
GRIS = lin(0.66, 0.50, 0.40)          # crêtes lavées par le temps
MOUSSE = lin(0.24, 0.50, 0.085)
NOIR = lin(0.055, 0.040, 0.036)       # bois charbonné


def mel(a, b, w):
    w = np.clip(np.asarray(w, float), 0, 1)[..., None]
    return a * (1 - w) + b * w


def teinte_ecorce(creux, fib, ton, roux=ROUX):
    c = mel(np.zeros(creux.shape + (3,)) + roux, GRIS, np.clip(ton - 0.25, 0, 1) * 0.9)
    c = c * (1.0 + 0.16 * ton + 0.20 * (fib - 0.5))[..., None]
    return np.clip(mel(c, SILLON, creux ** 0.8), 0, 1)


def fut(x, p, rng, H, D, loin, cx=(0.0, 0.0), z0=-2.2, detail=True):
    """Le tronc : empattement, contreforts, sillons, loupes, cicatrice de feu (creux charbonné à bourrelets), mousse au
    pied et au nord. Rend la fonction rayon moyen(z) et la courbe de l'axe."""
    r0 = D / 2
    pointe = p.get("pointe_morte", False)

    def rayon(z):
        t = np.clip(np.asarray(z, float) / (H * 1.04), 0, 1)
        r = r0 * (1 - 0.52 * t - 0.47 * t ** 3.2)
        return np.maximum(r * (1 + 0.40 * np.exp(-np.maximum(z, 0) / (0.55 + D * 0.16))), 0.03)

    penche = rng.normal(0, 0.006, 2)

    def axe(z):
        z = np.asarray(z, float)
        q = np.clip(z, 0, None)
        return np.stack([cx[0] + penche[0] * q + 0.04 * r0 * np.sin(q * 0.11), cx[1] + penche[1] * q + 0.04 * r0 * np.sin(q * 0.083 + 2), z], -1)

    cotes = int(np.clip(TAU * r0 / 0.085, 10, 208))
    if loin:
        cotes = int(np.clip(cotes // 7, 7, 28))
    grand = D > 1.4 and not loin
    zs = []
    z = z0
    while z < H:
        zs.append(z)
        if loin:
            z += 0.7 if z < 3 else 3.0 if z < 20 else 8.0
        elif grand:
            z += 0.16 if z < 7 else 0.32 if z < 16 else 0.8 if z < 30 else 2.4
        else:
            z += max(0.12, H / 60) if z < H * 0.3 else H / 22
    zs.append(H)
    zs = np.array(zs)
    a = np.linspace(0, TAU, cotes, endpoint=False)
    A, Z = np.meshgrid(a, zs)
    R = np.repeat(rayon(zs)[:, None], cotes, 1)
    # contreforts : des arêtes qui meurent à quelques mètres
    nc = p.get("contreforts", 7) if D > 1.2 else 4
    for k in range(nc):
        ac = k * TAU / nc + rng.uniform(-0.35, 0.35)
        larg, force = rng.uniform(0.13, 0.28), rng.uniform(0.22, 0.60)
        hc = r0 * rng.uniform(0.35, 1.0) + 0.2
        R = R * (1 + force * np.exp(-(ecart_angle(A + 0.04 * Z, ac) / larg) ** 2) * np.exp(-np.maximum(Z, -0.4) / hc))
    R = R * (1 + 0.035 * bruit_ang(A, Z, rng, 4, (2, 6), (0.05, 0.4)))
    eco = Ecorce(rng, r0)
    creux, fib, ton = eco.lire(A, Z)
    prof = min(0.14, 0.055 * D) * (0.0 if loin else 1.0)
    R = R - creux * prof * np.clip(1.25 - Z / (H * 0.9), 0.15, 1)
    R = R + 0.012 * min(D, 2) * (fib - 0.5) * (not loin)
    C = teinte_ecorce(creux, fib, ton)
    # l'écorce fraîche en plaques qui se détachent, plus rousse
    pl = np.clip(bruit_ang(A, Z, rng, 4, (5, 14), (0.3, 1.4)) * 1.8 - 0.55, 0, 1) * (1 - creux)
    C = mel(C, lin(1.0, 0.56, 0.30), pl * 0.6)
    R = R + pl * 0.03 * (D > 1.2)
    # loupes
    for k in range(p.get("loupes", 0)):
        al, zl = rng.uniform(0, TAU), rng.uniform(2.0, 14.0)
        b = np.exp(-((Z - zl) / rng.uniform(0.5, 1.1)) ** 2 - (ecart_angle(A, al) / rng.uniform(0.25, 0.45)) ** 2)
        R = R + b * r0 * rng.uniform(0.10, 0.22) * (1 + 0.3 * bruit_ang(A, Z, rng, 4, (9, 21), (3, 8)))
        C = mel(C, lin(0.42, 0.22, 0.14), b * 1.2 * np.clip(0.5 + bruit_ang(A, Z, rng, 4, (13, 31), (5, 11)), 0, 1))
    # cicatrice de feu : une ogive creusée et charbonnée, bordée de bourrelets d'écorce
    f = p.get("feu")
    if f:
        af, hf, larg = math.radians(f["az_deg"]), f["h"], f["largeur"]
        da = ecart_angle(A, af) + 0.05 * bruit_ang(A, Z * 3, rng, 3, (5, 12), (0.5, 2))
        q = np.clip(Z / hf, 0, 1)
        demi = larg * np.clip(1 - q ** 2.2, 0, 1) * (1 + 0.16 * np.sin(Z * 2.1) + 0.10 * np.sin(Z * 4.7 + 2))
        u = np.abs(da) / np.maximum(demi, 1e-4)
        dedans = np.clip((1.0 - u) * 4.0, 0, 1) * (Z < hf)
        fond = dedans * np.clip(1 - u ** 4, 0, 1) * np.clip(1 - q ** 5, 0, 1)
        R = R * (1 - f.get("creux", 0.5) * fond)
        esq = bruit_ang(A, Z, rng, 4, (17, 37), (0.8, 2.6))
        # charbon en peau de crocodile : des pavés bombés séparés par des fentes
        um_ = A * max(8, int(r0 * 16)) + 1.3 * bruit_ang(A, Z, rng, 3, (5, 9), (1.0, 3.0))
        vm_ = Z * 9.0 + 1.6 * bruit_ang(A, Z, rng, 3, (7, 13), (0.5, 2.0)) + np.floor(um_ / math.pi) * 1.9
        fente = np.clip(1 - np.minimum(np.abs(np.sin(um_)), np.abs(np.sin(vm_ * 0.5))) * 2.6, 0, 1)
        R = R + dedans * (0.035 * r0 * esq + 0.07 * (1 - fente)) * (not loin)
        C = mel(C, lin(0.090, 0.068, 0.058), dedans)
        C = mel(C, NOIR * 0.6, dedans * fente)
        C = mel(C, lin(0.34, 0.15, 0.08), dedans * np.clip(esq * 1.4 - 0.55, 0, 1) * 0.7)          # éclats de bois roux
        lev = np.exp(-((u - 1.12) / 0.16) ** 2) * (Z < hf * 1.02) * (demi > 0.02)
        R = R + lev * min(0.35, r0 * 0.11)
        C = mel(C, ROUX * 0.8, lev * 0.5)
        coul = np.exp(-(da / (larg * 0.55)) ** 2) * np.clip(1 - (Z - hf * 0.6) / (hf * 1.1), 0, 1) * (Z >= hf * 0.6)
        C = mel(C, NOIR * 1.6, coul * np.clip(0.8 + bruit_ang(A, Z, rng, 4, (7, 19), (0.3, 1.0)), 0, 1) * 0.85)
    # mousse : au pied, plus haut côté nord (+y) ; lichen gris par endroits
    nord = np.clip(np.cos(ecart_angle(A, math.pi / 2)), 0, 1)
    grain = bruit_ang(A, Z, rng, 7, (13, 41), (3.0, 11.0))
    mo = np.clip((0.7 + 3.2 * nord - Z) / 1.4, 0, 1) * np.clip(bruit_ang(A, Z, rng, 5, (3, 11), (0.6, 2.4)) * 1.8 - 0.15 + grain * 1.3, 0, 1)
    mo = mo * (1 - 0.45 * creux) * 0.85
    if f:
        mo = mo * (1 - dedans)
    C = mel(C, MOUSSE * (0.8 + 0.5 * fib[..., None]), mo)
    R = R + mo * 0.022
    C = mel(C, lin(0.75, 0.36, 0.22), np.clip(-Z * 2, 0, 1) * 0.5)
    if pointe:
        C = mel(C, lin(0.80, 0.72, 0.64), np.clip((Z - H * 0.86) / (H * 0.05), 0, 1))
    V = axe(Z) + np.stack([R * np.cos(A), R * np.sin(A), np.zeros_like(R)], -1)
    surface(x, V, C, 0, (1.7, 3.6))
    if D > 2 and not loin:                                        # racines affleurantes qui plongent
        for k in range(int(p.get("racines", 7))):
            an = rng.uniform(0, TAU)
            d = np.array((math.cos(an), math.sin(an), 0.0))
            t = np.array((-d[1], d[0], 0.0))
            L = rng.uniform(1.4, 3.6) * min(1.3, r0 / 2.5)
            r1 = float(rayon(0.0)) * 0.98
            P = [np.array((cx[0], cx[1], 0.0)) + d * (r1 + L * q - 0.5) + t * math.sin(q * 5 + an) * 0.22 * q + (0, 0, 0.75 * (1 - q) ** 2 - 0.42 * q - 0.02) for q in np.linspace(0, 1, 7)]
            rr = np.linspace(0.34, 0.07, 7) * min(1.2, r0 / 2.8)
            x.tube(P, rr, 9, ROUX * np.array((0.55, 0.6, 0.62)) * rng.uniform(0.7, 1.1), 0, 1.1)
    return rayon, axe, R, A, zs


def sequoia(nom, p, rng, loin=False, cx=(0.0, 0.0), x=None, poses=None):
    """Résineux géant ou jeune : fût (fut), chicots, charpentières tombantes au bout relevé, rameaux d'aiguilles, gourmands."""
    x = x or M()
    poses = [] if poses is None else poses
    H, D, E = p["h"], p["d"], p["envergure"]
    base = p.get("couronne", 0.4)
    rayon, axe, _, _, _ = fut(x, p, rng, H, D, loin, cx)
    grand = H > 25
    pointe = p.get("pointe_morte", False)
    haut_c = H * (0.86 if pointe else 1.0)
    gris = lin(0.46, 0.34, 0.27)
    ek = p.get("rameau", 1.18)
    # chicots et branches mortes sous la couronne
    for k in range(int(p.get("chicots", 14 if grand else 6))):
        z = H * rng.uniform(base * 0.35 if grand else 0.04, base * 1.05 + 0.02)
        an = rng.uniform(0, TAU)
        o = axe(z) + np.array((math.cos(an), math.sin(an), 0)) * float(rayon(z)) * 0.85
        L = rng.uniform(0.3, 1.8) * min(1.0, D / 3 + 0.25)
        P = courbe(o, (math.cos(an), math.sin(an), rng.uniform(-0.25, 0.2)), L, 3, rng, -0.05, 0.14)
        r = min(0.16, D * 0.035) * rng.uniform(0.6, 1.3)
        x.tube(P, [r * 1.5, r, r * 0.8, r * 0.5], 5 if not loin else 3, gris * rng.uniform(0.7, 1.15), 0, 1.2)
    if pointe:                                                     # chandelle morte : quelques moignons gris au sommet
        for k in range(9):
            z = H * rng.uniform(0.87, 0.99)
            an = rng.uniform(0, TAU)
            P = courbe(axe(z), (math.cos(an), math.sin(an), rng.uniform(0.1, 0.9)), rng.uniform(1.0, 3.5), 4, rng, 0.04, 0.2)
            x.tube(P, np.linspace(0.14, 0.03, 5), 4, lin(0.78, 0.70, 0.62), 0, 1.2)
    # la couronne
    zb = H * base
    nb = int(p.get("branches", max(16, (haut_c - zb) / 0.78)))
    par_m = p.get("touffes_par_m", 10.5 if grand else 11.0)
    for k in range(nb):
        q = (k + rng.uniform(0.1, 0.9)) / nb
        z = zb + (haut_c - zb - 0.5) * q
        an = k * 2.39996 + rng.uniform(-0.45, 0.45)
        forme = min(1.0, 0.55 + q * 2.0) * max(0.20, 1 - q ** 2.4)
        L = E * 0.5 * forme * rng.uniform(0.6, 1.25)
        if grand and rng.random() < 0.06:
            L *= 1.35                                              # une charpentière qui dépasse : silhouette irrégulière
        d = np.array((math.cos(an), math.sin(an), 0.0))
        o = axe(z) + d * float(rayon(z)) * 0.8
        tombe = -0.45 + q * 0.75
        P = courbe(o, d + (0, 0, tombe), L, 6, rng, 0.085, 0.10)
        rb = min(0.30, D * 0.055) * (1 - q * 0.75) * rng.uniform(0.7, 1.2) + 0.012
        if not loin or k % 2 == 0:
            x.tube(P, np.linspace(rb, rb * 0.22, 7), 7 if (rb > 0.11 and not loin) else 4 if not loin else 3, gris * rng.uniform(0.75, 1.1) * (1, 0.9, 0.85), 0, 1.4)
        dehors = float(np.clip(q * 0.9 + rng.uniform(-0.2, 0.35), 0, 1))
        n = max(3, int(L * par_m))
        for j in range(n):
            t = 0.14 + 0.9 * (j + rng.random()) / n
            i = min(int(t * 6), 5)
            f_ = t * 6 - i
            pt = P[i] + (P[i + 1] - P[i]) * f_
            e = P[i + 1] - P[i]
            e = e / (np.linalg.norm(e) + 1e-9)
            lat = np.cross(e, (0, 0, 1.0))
            lat /= np.linalg.norm(lat) + 1e-9
            cote = 1 if j % 2 else -1
            etale = min(L * 0.30, 1.6) * (1.05 - t) + 0.15
            pt = pt + lat * cote * etale * rng.uniform(0.3, 1.0) + e * rng.uniform(-0.2, 0.3) + (0, 0, -rng.uniform(0.0, 0.38) * etale + rng.normal(0, 0.10))
            poses.append(pose(pt, e + lat * cote * 0.7, rng, rng.uniform(0.85, 1.45) * ek, variante(dehors * min(1, t + 0.25), rng), 0.35))
    # flèche du sommet
    if not pointe:
        for j in range(int(14 if grand else 10)):
            q = j / (14 if grand else 10)
            z = H - (H - haut_c + min(3.5, H * 0.2)) * q * 0.9
            an = j * 2.39996
            r = q * min(E * 0.12, 1.3)
            poses.append(pose(axe(z) + (r * math.cos(an), r * math.sin(an), 0.1), (math.cos(an), math.sin(an), 0.4), rng, (0.45 + q * 0.6) * ek, 3, 0.2))
    # gourmands sur le fût : les touffes qui hérissent les vieux troncs
    for k in range(int(p.get("gourmands", 26 if grand else 0))):
        z = H * rng.uniform(base * 0.45, base * 1.3)
        an = rng.uniform(0, TAU)
        d = np.array((math.cos(an), math.sin(an), 0.0))
        o = axe(z) + d * (float(rayon(z)) + rng.uniform(0.15, 0.5))
        for j in range(rng.integers(1, 4)):
            poses.append(pose(o + rng.normal(0, 0.25, 3), d, rng, rng.uniform(0.45, 0.8) * ek, variante(0.3, rng), 0.5))
    if loin:
        garde = poses[::6] if grand else poses[::2]
        poses = [(o, r, e * (2.3 if grand else 1.45), v) for o, r, e, v in garde]
    return x, {"poses": poses, "espece": "sequoia"}


def cepee(nom, p, rng, loin=False):
    """Rejets en cercle autour d'une vieille souche mangée de mousse."""
    x = M()
    poses = []
    _anneau_souche(x, rng, p["r"] * 0.55, 0.9, loin)
    n = p["n"]
    for k in range(n):
        an = k * TAU / n + rng.uniform(-0.3, 0.3)
        r = p["r"] * rng.uniform(0.75, 1.1)
        h = p["h"] * rng.uniform(0.45, 1.1)
        q = dict(h=h, d=h * 0.028, envergure=h * 0.30, couronne=0.14, chicots=3, gourmands=0, rameau=0.75, touffes_par_m=9.0)
        sequoia(nom, q, rng, loin, (r * math.cos(an), r * math.sin(an)), x, poses)
    return x, {"poses": poses, "espece": "sequoia"}


# ------------------------------------------------------------------ souches, grumes, tronc creux
def _bois_casse(n, rng):
    """Teinte du bois mis à nu : roux pâle à brun, cernes."""
    base = lin(0.80, 0.42, 0.22)
    return base * rng.uniform(0.55, 1.15, (n, 1))


def _mousse_touffe(x, o, r, h, rng, mat=2, n=36):
    """Coussin de mousse : des brins très courts et serrés."""
    for _ in range(n):
        a, q = rng.uniform(0, TAU), r * math.sqrt(rng.random())
        p = o + np.array((q * math.cos(a), q * math.sin(a), h * (1 - (q / r) ** 2) * 0.6))
        d = np.array((math.cos(a) * q / r, math.sin(a) * q / r, 1.0))
        d /= np.linalg.norm(d)
        t = np.cross(d, (math.sin(a), -math.cos(a), 0.2))
        t = t / (np.linalg.norm(t) + 1e-9) * r * 0.16
        c = lin(0.055, 0.115, 0.012) * rng.uniform(0.7, 1.9)
        x.ajoute([p - t, p + t, p + d * h * rng.uniform(0.5, 1.1)], [(0, 1, 2)], c, mat)


def _polypore(x, o, dehors, r, rng, mat=3):
    """Champignon en console : demi-disque bombé à liseré clair."""
    d = np.asarray(dehors, float)
    d /= np.linalg.norm(d) + 1e-9
    t = np.cross((0, 0, 1.0), d)
    t /= np.linalg.norm(t) + 1e-9
    n = 7
    ext = [o + (t * math.cos(q) + d * math.sin(q) * 0.75) * r for q in np.linspace(0, math.pi, n)]
    mi = [o + (t * math.cos(q) + d * math.sin(q) * 0.75) * r * 0.55 + (0, 0, r * 0.30) for q in np.linspace(0, math.pi, n)]
    V = ext + mi + [o + (0, 0, r * 0.34), o + d * r * 0.3 - (0, 0, r * 0.14)]
    C = [lin(0.75, 0.62, 0.40)] * n + [lin(0.36, 0.16, 0.045)] * n + [lin(0.20, 0.08, 0.025), lin(0.62, 0.52, 0.34)]
    F = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)] + [(n + i, n + i + 1, 2 * n) for i in range(n - 1)] + [(i + 1, i, 2 * n + 1) for i in range(n - 1)]
    x.ajoute(V, F, np.array(C) * rng.uniform(0.8, 1.2), mat)


def _anneau_souche(x, rng, R, H, loin, entailles=0):
    """Souche creuse : paroi extérieure cannelée et contreforts, intérieur pourri, bord déchiqueté, mousse."""
    n = 16 if loin else int(np.clip(TAU * R / 0.09, 24, 160))
    m = 5 if loin else 18
    a = np.linspace(0, TAU, n, endpoint=False)
    dents = np.abs(rng.normal(0, 1, n))
    dents = (dents + np.roll(dents, 1) + np.roll(dents, -1)) / 3
    bord = H * (1 + 0.30 * bruit_ang(a, 0, rng, 5, (1, 7), (0, 0)) + (0.14 * dents * (not loin)))
    for k in range(int(rng.integers(1, 4))):                          # un ou deux pans restés debout
        ak = rng.uniform(0, TAU)
        bord = bord + H * rng.uniform(0.25, 0.7) * min(1.0, R / 1.8) * np.clip(1 - np.abs(ecart_angle(a, ak)) / rng.uniform(0.25, 0.8), 0, 1)
    q = np.linspace(0, 1, m)
    A = np.repeat(a[None, :], m, 0)
    Z = -0.7 + (bord[None, :] + 0.7) * q[:, None]
    ovale = 1 + 0.17 * bruit_ang(a, 0, rng, 3, (1, 4), (0, 0))        # pas un tronc de cône régulier
    RR = R * (1 + 0.45 * np.exp(-np.maximum(Z, 0) / (0.4 + R * 0.25))) * ovale[None, :]
    for k in range(7):
        RR = RR * (1 + rng.uniform(0.1, 0.3) * np.exp(-(ecart_angle(A, k * 0.9 + rng.uniform(-0.3, 0.3)) / 0.22) ** 2) * np.exp(-np.maximum(Z, 0) / (R * 0.5 + 0.2)))
    eco = Ecorce(rng, R, 0.34)
    creux, fib, ton = eco.lire(A, Z)
    RR = RR - creux * min(0.09, R * 0.08) * (not loin)
    C = teinte_ecorce(creux, fib, ton, lin(0.66, 0.34, 0.22))
    for k in range(entailles):                                      # encoches des planches d'abattage
        ae = rng.uniform(0, TAU)
        ze = H * rng.uniform(0.35, 0.6)
        e = (np.abs(ecart_angle(A, ae)) < 0.13 / max(R * 0.5, 0.5)) & (np.abs(Z - ze) < 0.13)
        RR = np.where(e, RR - 0.20, RR)
        C[e] = NOIR
    mo = np.clip(bruit_ang(A, Z, rng, 5, (3, 11), (0.8, 4)) * 1.6 + 0.35 - Z / (H + 1) + bruit_ang(A, Z, rng, 7, (13, 37), (4, 13)) * 1.3, 0, 1) * (1 - 0.4 * creux) * 0.85
    C = mel(C, MOUSSE * (0.75 + 0.5 * fib[..., None]), mo)
    P = lambda r_, z_: np.stack([r_ * np.cos(A), r_ * np.sin(A), z_], -1)
    surface(x, P(RR, Z), C, 0, (1.6, 2.6))
    Zi = 0.1 + (bord[None, :] - 0.1) * q[:, None]
    Ri = R * (0.70 + 0.08 * bruit_ang(A, Zi * 4, rng, 5, (4, 17), (0.5, 3))) * ovale[None, :]
    Ci = mel(np.zeros(A.shape + (3,)) + lin(0.30, 0.13, 0.07), NOIR, np.clip(bruit_ang(A, Zi, rng, 4, (3, 9), (0.5, 2)) * 2 + 0.2, 0, 1))
    Ci = Ci * (0.45 + 0.75 * q[:, None, None])
    surface(x, P(Ri, Zi), Ci, 1, (1.2, 1.8), inverse=True)
    haut = np.stack([P(RR, Z)[-1], P(Ri, Zi)[-1]])
    surface(x, haut, np.stack([_bois_casse(n, rng) * 0.8, _bois_casse(n, rng)]), 1, (1.0, 1.0), tourne=True)
    surface(x, np.stack([P(Ri * 0.02, np.full(A.shape, 0.15))[0], P(Ri, Zi)[0]]), lin(0.12, 0.07, 0.035), 1, (1.0, 1.0), inverse=True)
    if not loin:
        for k in range(int(5 + R * 2)):                               # racines
            an = rng.uniform(0, TAU)
            d = np.array((math.cos(an), math.sin(an), 0.0))
            tg = np.array((-d[1], d[0], 0.0))
            L = R * rng.uniform(0.6, 1.5)
            P = [d * (R * 0.95 + L * q_) + tg * math.sin(q_ * 4 + an) * 0.12 * R * q_ + (0, 0, R * 0.34 * (1 - q_) ** 2 - 0.2 * q_ - 0.03) for q_ in np.linspace(0, 1, 6)]
            x.tube(P, np.linspace(0.17, 0.035, 6) * min(1.4, R), 8, lin(0.40, 0.23, 0.13) * rng.uniform(0.7, 1.2), 0, 1.0)
        for k in range(int(R * 26)):                                  # mousse sur le bord, échardes
            j = rng.integers(n)
            o = haut[1, j] + (haut[0, j] - haut[1, j]) * rng.random()
            _mousse_touffe(x, o - (0, 0, 0.02), rng.uniform(0.07, 0.17), rng.uniform(0.03, 0.08), rng, 2, 22)
        for k in range(int(R * 14)):
            j = rng.integers(n)
            o = haut[0, j] * 0.6 + haut[1, j] * 0.4
            h = rng.uniform(0.12, 0.55) * min(1.0, R)
            t = np.array((-math.sin(a[j]), math.cos(a[j]), 0)) * rng.uniform(0.04, 0.1)
            x.ajoute([o - t - (0, 0, 0.1), o + t - (0, 0, 0.1), o + (rng.normal(0, 0.05), rng.normal(0, 0.05), h)], [(0, 1, 2)], lin(0.72, 0.36, 0.20) * rng.uniform(0.6, 1.2), 1)
        for k in range(int(p_polypores(R))):
            an = rng.uniform(0, TAU)
            d = np.array((math.cos(an), math.sin(an), 0))
            _polypore(x, d * R * 1.02 + (0, 0, rng.uniform(0.3, H * 0.7)), d, rng.uniform(0.08, 0.2), rng)
    return bord


def p_polypores(R):
    return 3 + R * 3


def souche(nom, p, rng, loin=False):
    x = M()
    _anneau_souche(x, rng, p["r"], p["h"], loin, 0 if loin else p.get("entailles", 0))
    if not loin:
        for k in range(int(p["r"] * 7)):                              # jeunes fougères dans la souche et au pied
            an = rng.uniform(0, TAU)
            r = p["r"] * rng.uniform(0.1, 0.55)
            o = np.array((r * math.cos(an), r * math.sin(an), p["h"] * rng.uniform(0.35, 0.7)))
            for j in range(5):
                fronde(x, o, rng.uniform(0, TAU), rng.uniform(0.3, 0.6), rng.uniform(0.5, 1.2), 0.9, rng, VERTS_F[rng.integers(3)], 2)
    uv_plat(x)
    return x


def grume(nom, p, rng, loin=False):
    """Vieux tronc tombé, plein, couvert de mousse : on l'enjambe ou on le contourne. Axe x, posé sur le sol."""
    x = M()
    L, R = p["L"], p["r"]
    n = 10 if loin else 36
    m = 8 if loin else int(L / 0.18) + 2
    a = np.linspace(0, TAU, n, endpoint=False)
    s = np.linspace(-L / 2, L / 2, m)
    A, S = np.meshgrid(a, s)
    taille = 1 - 0.30 * (S / L + 0.5)
    eco = Ecorce(rng, R, 0.30, 0.02)
    creux, fib, ton = eco.lire(A, S)
    RR = R * taille * (1 + 0.09 * bruit_ang(A, S, rng, 4, (2, 6), (0.3, 1.5))) - creux * R * 0.09 * (not loin)
    y = 0.18 * R * np.sin(S * 0.7)
    z = R * 0.62 * taille
    V = np.stack([S, y + RR * np.cos(A), z + RR * np.sin(A)], -1)
    for i, fin in ((0, -1), (m - 1, 1)):                              # bouts cassés, en dents
        V[i, :, 0] += fin * np.abs(rng.normal(0, R * 0.45, n))
    C = teinte_ecorce(creux, fib, ton, lin(0.60, 0.33, 0.22))
    dessus = np.clip((np.sin(A) - 0.05) * 1.6 + bruit_ang(A, S, rng, 5, (3, 13), (1.0, 5.0)) * 0.9, 0, 1)
    C = mel(C, MOUSSE * (0.7 + 0.6 * fib[..., None]), dessus * (1 - 0.3 * creux))
    surface(x, V, C, 0, (1.4, 2.4), inverse=False)
    for i, fin in ((0, -1), (m - 1, 1)):
        cen = V[i].mean(axis=0) - (fin * R * 0.25, 0, 0)
        mil = V[i] * 0.55 + cen * 0.45
        surface(x, np.stack([V[i], mil, np.broadcast_to(cen, V[i].shape)]), np.stack([_bois_casse(n, rng) * 0.6, _bois_casse(n, rng), _bois_casse(n, rng) * 0.4]), 1, (0.8, 0.8), inverse=fin < 0)
    if not loin:
        for k in range(int(L * 7)):
            s_ = rng.uniform(-L / 2, L / 2) * 0.95
            an = rng.normal(math.pi / 2, 0.55)
            t = 1 - 0.30 * (s_ / L + 0.5)
            o = np.array((s_, 0.18 * R * math.sin(s_ * 0.7) + R * t * 0.98 * math.cos(an), R * 0.62 * t + R * t * 0.98 * math.sin(an) - 0.03))
            _mousse_touffe(x, o, rng.uniform(0.08, 0.2), rng.uniform(0.03, 0.09), rng, 2, 20)
        for k in range(int(L / 2.5)):
            s_ = rng.uniform(-L / 2, L / 2) * 0.9
            an = rng.uniform(-0.3, 2.0) if rng.random() < 0.5 else rng.uniform(1.2, 3.4)
            d = np.array((0, math.cos(an), 0.0))
            _polypore(x, np.array((s_, R * 0.9 * math.cos(an), R * 0.62 + R * 0.9 * math.sin(an))), (0, 1 if math.cos(an) > 0 else -1, 0), rng.uniform(0.06, 0.16), rng)
        for k in range(int(L / 2)):
            s_ = rng.uniform(-L / 2, L / 2) * 0.9
            an = rng.uniform(0.2, 2.9)
            o = np.array((s_, R * 0.7 * math.cos(an), R * 0.62 + R * 0.7 * math.sin(an)))
            P = courbe(o, (rng.normal(0, 0.4), math.cos(an), math.sin(an) + 0.2), rng.uniform(0.25, 0.9), 3, rng, -0.02, 0.18)
            x.tube(P, [R * 0.13, R * 0.09, R * 0.06, R * 0.02], 5, lin(0.45, 0.32, 0.24), 0, 0.8)
    uv_plat(x)
    return x


def tronc_creux(nom, p, rng, loin=False):
    """Géant couché et évidé par le feu et la pourriture : on le traverse à pied. Axe x, passage au niveau du sol (la voûte
    intérieure descend sous la terre : le sol est celui du terrain), deux bouts éclatés, mousse, fougères et champignons."""
    x = M()
    L = p["L"]
    ro, zc = p["r"], p["zc"]
    wi, hi = p["passage"] / 2, p["hauteur"]
    nu = 28 if loin else 132
    ns = 14 if loin else int(L / 0.17) + 2
    u = np.linspace(0, 1, nu)
    s = np.linspace(-L / 2, L / 2, ns)
    U, S = np.meshgrid(u, s)
    # trous dans la paroi (puits de jour, brèches) : faces ôtées, sommets du pourtour ramenés sur un contour lisse
    trou = np.zeros((ns - 1, nu - 1), bool)
    U0, S0 = U.copy(), S.copy()
    pres_trou = []
    for t_ in p.get("trous", []):
        onde = 1 + 0.30 * np.sin((U0 - t_["u"]) * 40 + 2.2 * np.sin(S0 * 1.7)) + 0.22 * np.sin(S0 * 3.1 + t_["u"] * 30)
        champ = (((S0 - t_["s"]) / t_["long"]) ** 2 + ((U0 - t_["u"]) / t_["large"]) ** 2) / np.maximum(onde, 0.4)
        dedans = champ < 1
        coins = dedans[:-1, :-1].astype(int) + dedans[1:, :-1] + dedans[:-1, 1:] + dedans[1:, 1:]
        ici = coins >= 3
        trou |= ici
        bord = np.zeros((ns, nu), bool)
        for di in (0, 1):
            for dj in (0, 1):
                bord[di:ns - 1 + di, dj:nu - 1 + dj] |= ici
        interieur = bord & (champ < 1.9)
        k_ = 1 / np.sqrt(np.maximum(champ, 0.15))
        S = np.where(interieur, t_["s"] + (S0 - t_["s"]) * np.clip(k_, 0.6, 1.6), S)
        U = np.where(interieur, t_["u"] + (U0 - t_["u"]) * np.clip(k_, 0.6, 1.6), U)
        pres_trou.append((t_["s"], t_["u"], t_["long"] * 1.5, t_["large"] * 1.6))
    libre = lambda i, j: all(((s[i] - a) / c) ** 2 + ((u[j] - b) / d) ** 2 > 1 for a, b, c, d in pres_trou)
    th = -1.12 + (math.pi + 2.24) * U                                 # dehors : de sous la terre à sous la terre
    ph = -0.20 + (math.pi + 0.40) * U                                 # dedans : la voûte
    q = S / L + 0.5
    taille = 1.04 - 0.10 * q
    eco = Ecorce(rng, ro, 0.50, 0.010)
    creux, fib, ton = eco.lire(th, S)
    R = ro * taille * (1 + 0.035 * bruit_ang(th, S, rng, 4, (2, 6), (0.15, 0.8))) - creux * 0.15 * (not loin) + 0.02 * (fib - 0.5)
    # le pied du tronc s'évase en contreforts : ce n'est pas un tuyau
    pied = np.exp(-(S + L / 2) / 2.6)
    for k in range(7):
        ac = -0.6 + k * 0.72 + rng.uniform(-0.25, 0.25)
        R = R + pied * ro * rng.uniform(0.10, 0.34) * np.exp(-((th - ac) / rng.uniform(0.14, 0.26)) ** 2)
    R = R * (1 + 0.055 * bruit_ang(th * 0.7, S, rng, 4, (1, 4), (0.5, 1.4)))
    for k in range(p.get("loupes", 2)):
        tl, sl = rng.uniform(0, math.pi), rng.uniform(-L / 3, L / 3)
        R = R + ro * 0.12 * np.exp(-((S - sl) / 0.8) ** 2 - ((th - tl) / 0.35) ** 2)
    yc = p.get("courbe", 0.25) * np.sin(S / L * math.pi)
    Vo = np.stack([S.copy(), yc + R * np.cos(th), zc + R * np.sin(th)], -1)
    esq = bruit_ang(ph, S * 1.6, rng, 6, (7, 29), (0.4, 3.0))
    fil = np.sin(ph * 41 + 2.0 * np.sin(S * 0.9 + ph * 7)) * 0.5 + 0.5
    gros = 1 + 0.09 * esq * (not loin) + 0.05 * (fil - 0.5) * (not loin)
    Vi = np.stack([S.copy(), yc + wi * np.cos(ph) * gros, hi * np.sin(ph) * (1 + (gros - 1) * 0.8)], -1)
    Vi[..., 2] += 0.02
    evase = np.clip(1 - np.minimum(s + L / 2, L / 2 - s) / 2.6, 0, 1) ** 1.6       # la bouche s'ouvre aux deux bouts
    Vi[..., 1] = yc + (Vi[..., 1] - yc) * (1 + 0.22 * evase[:, None])
    Vi[..., 2] = np.where(Vi[..., 2] > 0, Vi[..., 2] * (1 + 0.07 * evase[:, None]), Vi[..., 2])
    # bouts éclatés : chaque angle casse à sa longueur, les échardes en sortent
    for bout, fin, fort in ((0, -1, p.get("casse", (1.5, 0.7))[0]), (ns - 1, 1, p.get("casse", (1.5, 0.7))[1])):
        dn = np.abs(rng.normal(0, 0.22, nu))
        dn = (dn + np.roll(dn, 1) + np.roll(dn, -1)) / 3
        dents = bruit_ang(u * TAU, 0, rng, 5, (1, 6), (0, 0)) * fort * 0.7 + dn * fort * 1.2 * (not loin)
        dents = dents + fort * 0.35 * np.clip(np.sin(th[0]), 0, 1) ** 2      # le dessus dépasse un peu
        w = np.clip(1 - np.abs(s - s[bout]) / 2.4, 0, 1) ** 2
        for V in (Vo, Vi):
            V[..., 0] += fin * w[:, None] * dents[None, :]
    # les pieds des parois descendent plus bas : posé en travers d'une petite pente, rien ne flotte
    for V in (Vo, Vi):
        V[..., 2] = np.where(V[..., 2] < 0, V[..., 2] * p.get("enterre", 2.0), V[..., 2])
    # couleurs
    C = teinte_ecorce(creux, fib, ton, lin(0.72, 0.37, 0.23))
    dessus = np.clip((np.sin(th) - 0.55) * 2.4 + bruit_ang(th, S, rng, 6, (3, 19), (0.4, 3.0)) * 1.0, 0, 1)
    C = mel(C, MOUSSE * (0.65 + 0.7 * fib[..., None]), dessus * (1 - 0.35 * creux))
    C = mel(C, NOIR * 1.3, np.clip(bruit_ang(th, S, rng, 4, (2, 7), (0.2, 0.9)) * 2.4 - 1.0, 0, 1) * (1 - dessus))
    Ci = mel(np.zeros(U.shape + (3,)) + lin(1.0, 0.76, 0.52), lin(0.66, 0.36, 0.20), np.clip(-esq * 1.6 + 0.2, 0, 1))
    Ci = mel(Ci, NOIR, np.clip(bruit_ang(ph, S, rng, 5, (2, 9), (0.3, 1.1)) * 2.4 - 0.85, 0, 1))     # charbon
    Ci = mel(Ci, lin(0.90, 0.50, 0.26), np.clip(esq * 2.0 - 1.0, 0, 1) * 0.7)
    Ci = Ci * (0.72 + 0.56 * fil[..., None])
    Ci = mel(Ci, lin(0.86, 0.70, 0.50), np.clip(bruit_ang(ph, S, rng, 5, (5, 13), (0.8, 2.2)) * 2.2 - 0.9, 0, 1) * 0.6)     # bois sec, clair
    Ci = mel(Ci, lin(0.16, 0.075, 0.04), np.clip(1.0 - Vi[..., 2] / 0.35, 0, 1))
    surface(x, Vo, C, 0, (1.7, 3.6), ferme=False, inverse=False, trou=trou)
    surface(x, Vi, Ci, 1, (1.2, 2.6), ferme=False, inverse=True, trou=trou)
    # tranches : anneau de bois cassé aux deux bouts, lèvres autour des trous
    for bout, fin in ((0, -1), (ns - 1, 1)):
        k = 5 if loin else 13
        anneau = np.stack([Vo[bout] + (Vi[bout] - Vo[bout]) * (i / (k - 1)) for i in range(k)])
        # la cassure n'est pas un disque scié : des feuillets arrachés, par paquets, à des profondeurs différentes
        jj, ii = np.meshgrid(np.arange(nu) / nu * TAU, np.arange(k) / (k - 1))
        relief = bruit_ang(jj, ii * 7, rng, 6, (5, 23), (0.6, 2.2)) * 0.38 + bruit_ang(jj, ii * 11, rng, 5, (19, 47), (0.8, 2.5)) * 0.17
        relief = relief * np.sin(math.pi * np.clip(ii, 0.04, 0.96)) ** 0.5 + np.sin(math.pi * ii) * 0.28
        anneau[1:-1, :, 0] += fin * relief[1:-1]
        teinte = mel(np.zeros(jj.shape + (3,)) + lin(0.66, 0.33, 0.18), lin(0.24, 0.13, 0.08), np.clip(-relief * 3 + 0.35, 0, 1))
        teinte = mel(teinte, lin(0.80, 0.60, 0.42), np.clip(bruit_ang(jj, ii * 3, rng, 4, (3, 11), (0.5, 2)) * 2 - 0.7, 0, 1))      # bois délavé
        teinte = mel(teinte, NOIR, np.clip(bruit_ang(jj, ii * 5, rng, 4, (2, 7), (0.5, 2)) * 2.4 - 0.9, 0, 1))
        teinte = teinte * (0.75 + 0.5 * (np.sin(ii * 23 + 3 * np.sin(jj * 7)) * 0.5 + 0.5))[..., None]
        haut_ = np.clip((np.sin(th[0]) - 0.6) * 3, 0, 1)
        teinte = mel(teinte, MOUSSE, haut_[None, :] * np.clip(1 - ii * 2.2, 0, 1))
        surface(x, anneau, np.clip(teinte, 0, 1), 1, (0.9, 0.9), ferme=False, inverse=fin < 0, tourne=True)
    if trou.any():
        secousse = {}                                            # une par sommet : deux lèvres voisines restent jointes

        def secoue(a_, q_):
            if (a_, q_) not in secousse:
                secousse[a_, q_] = rng.normal(0, 0.014, 3)
            return secousse[a_, q_]

        for i in range(ns - 1):
            for j in range(nu - 1):
                if not trou[i, j]:
                    continue
                for di, dj, a_, b_ in ((-1, 0, (i, j), (i, j + 1)), (1, 0, (i + 1, j + 1), (i + 1, j)), (0, -1, (i + 1, j), (i, j)), (0, 1, (i, j + 1), (i + 1, j + 1))):
                    ii, jj = i + di, j + dj
                    if 0 <= ii < ns - 1 and 0 <= jj < nu - 1 and trou[ii, jj]:
                        continue
                    k_ = 2 if loin else 6                              # l'épaisseur du bois, arrachée fibre à fibre
                    A_ = [Vo[a_] + (Vi[a_] - Vo[a_]) * q_ / k_ for q_ in range(k_ + 1)]
                    B_ = [Vo[b_] + (Vi[b_] - Vo[b_]) * q_ / k_ for q_ in range(k_ + 1)]
                    for q_ in range(1, k_):
                        A_[q_] = A_[q_] + secoue(a_, q_)
                        B_[q_] = B_[q_] + secoue(b_, q_)
                    for q_ in range(k_):
                        c_ = lin(0.30, 0.135, 0.07) * rng.uniform(0.6, 1.1) * (1 - 0.35 * q_ / k_)
                        x.ajoute([A_[q_], B_[q_], B_[q_ + 1], A_[q_ + 1]], [(0, 1, 2, 3)], c_, 1)
                    if not loin and rng.random() < 0.18:               # petite écharde qui dépasse du bord
                        o_ = A_[int(rng.integers(1, k_))]
                        e_ = B_[1] - A_[1]
                        d_ = np.array((s[min(max(i + di, 0), ns - 1)] - s[i], 0.0, 0.0))
                        d_ = d_ / (np.linalg.norm(d_) + 1e-9) if np.any(d_) else (Vo[a_] - Vo[b_]) / (np.linalg.norm(Vo[a_] - Vo[b_]) + 1e-9)
                        pointe = o_ + d_ * rng.uniform(0.08, 0.34) + rng.normal(0, 0.04, 3)
                        x.ajoute([o_ - e_ * 0.3, o_ + (0, 0, 0.04), o_ + e_ * 0.3, o_ - (0, 0, 0.04), pointe], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], lin(0.42, 0.19, 0.095) * rng.uniform(0.6, 1.2), 1)
    if loin:
        uv_plat(x)
        return x
    # échardes aux bouts
    for bout, fin in ((0, -1), (ns - 1, 1)):
        for k in range(30):
            j = rng.integers(2, nu - 2)
            f_ = rng.uniform(0.15, 0.85)
            o = Vo[bout, j] * f_ + Vi[bout, j] * (1 - f_)
            if o[2] < 0.3:
                continue
            h = rng.uniform(0.2, 0.95) ** 2 * 0.95
            t = (Vo[bout, j + 1] - Vo[bout, j]) * rng.uniform(0.35, 1.1)
            d = (Vi[bout, j] - Vo[bout, j]) * rng.uniform(0.03, 0.10)
            pointe = o + (fin * h, rng.normal(0, 0.08), rng.normal(0, 0.08))
            x.ajoute([o - t, o + d, o + t, o - d, pointe], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], lin(0.55, 0.27, 0.14) * rng.uniform(0.6, 1.15), 1)
    # mousse, fougères et champignons sur le dos et les flancs
    def dos(i, j):
        return Vo[i, j] + 0.0

    for k in range(int(L * 26)):
        i, j = rng.integers(3, ns - 3), int(rng.normal(0.5, 0.11) * nu)
        j = min(max(j, 2), nu - 3)
        if not libre(i, j):
            continue
        _mousse_touffe(x, dos(i, j) - (0, 0, 0.04), rng.uniform(0.09, 0.28), rng.uniform(0.04, 0.12), rng, 2, 22)
    for k in range(int(L * 0.9)):
        i, j = rng.integers(3, ns - 3), int(rng.normal(0.5, 0.09) * nu)
        j = min(max(j, 2), nu - 3)
        if not libre(i, j):
            continue
        o = dos(i, j) - (0, 0, 0.05)
        ton_ = VERTS_F[rng.integers(3)]
        for f_ in range(rng.integers(5, 10)):
            fronde(x, o, rng.uniform(0, TAU), rng.uniform(0.35, 0.95), rng.uniform(0.5, 1.2), rng.uniform(0.7, 1.1), rng, ton_, 2)
    for k in range(34):
        i = rng.integers(2, ns - 2)
        cote = rng.random() < 0.5
        j = rng.integers(int(nu * 0.16), int(nu * 0.34)) if cote else rng.integers(int(nu * 0.66), int(nu * 0.84))
        if not libre(i, j):
            continue
        _polypore(x, Vo[i, j], (0, 1 if cote else -1, 0), rng.uniform(0.09, 0.24), rng)
    for k in range(int(L * 0.6)):                                     # moignons de branches
        i, j = rng.integers(3, ns - 3), rng.integers(int(nu * 0.15), int(nu * 0.85))
        o = Vo[i, j]
        if not libre(i, j):
            continue
        n_ = o - (o[0], 0, zc)
        n_ /= np.linalg.norm(n_) + 1e-9
        P = courbe(o - n_ * 0.15, n_ + (rng.normal(0, 0.4), 0, 0), rng.uniform(0.35, 1.3), 3, rng, 0.0, 0.14)
        x.tube(P, [0.24, 0.15, 0.11, 0.06], 7, lin(0.50, 0.30, 0.21) * rng.uniform(0.8, 1.2), 0, 0.9)
    # les racines et les contreforts arrachés autour du pied (bout -x), hors du passage
    for k in range(int(p.get("racines", 16))):
        j = int(rng.integers(1, nu - 1))
        o = Vo[0, j].copy()
        n_ = o - (o[0], 0, zc)
        n_ /= np.linalg.norm(n_) + 1e-9
        if o[2] < -0.5 or (abs(o[1]) < wi + 0.5 and o[2] < hi + 0.4):
            continue
        d = n_ * rng.uniform(0.5, 1.0) + (-rng.uniform(0.1, 0.8), rng.normal(0, 0.2), rng.normal(0, 0.2))
        Lr = rng.uniform(0.7, 2.1)
        P = courbe(o - n_ * 0.3 + (0.35, 0, 0), d, Lr, 10, rng, -0.025, 0.24)
        r_ = rng.uniform(0.13, 0.33)
        rr_ = r_ * (1 - np.linspace(0, 1, 11) ** 0.8 * 0.95) * (1 + 0.16 * rng.normal(0, 1, 11))      # nœuds
        x.tube(P, np.abs(rr_) + 0.006, 13, lin(0.55, 0.32, 0.20) * rng.uniform(0.7, 1.25), 0, 0.9)
        for q_ in range(rng.integers(1, 4)):                          # radicelles
            i_ = int(rng.integers(3, 8))
            Q = courbe(P[i_], d + rng.normal(0, 0.8, 3), Lr * rng.uniform(0.2, 0.5), 4, rng, -0.03, 0.25)
            x.tube(Q, np.linspace(r_ * 0.3, 0.012, 5), 5, lin(0.45, 0.27, 0.17) * rng.uniform(0.7, 1.2), 0, 0.6)
    # au sol dans le passage : éclats de bois tombés le long des parois
    for k in range(int(L * 30)):
        s_ = rng.uniform(-L / 2 + 0.3, L / 2 - 0.3)
        cote = 1 if rng.random() < 0.5 else -1
        o = np.array((s_, cote * wi * rng.uniform(0.55, 0.98) + p.get("courbe", 0.25) * math.sin(s_ / L * math.pi), rng.uniform(0.0, 0.06)))
        an = rng.uniform(0, TAU)
        d = np.array((math.cos(an), math.sin(an), rng.normal(0, 0.2))) * rng.uniform(0.05, 0.25)
        t = np.array((-d[1], d[0], 0.02)) * 0.3
        x.ajoute([o - d, o + t, o + d, o - t], [(0, 1, 2, 3)], lin(0.60, 0.28, 0.14) * rng.uniform(0.35, 1.2), 1)
    uv_plat(x)
    return x


# ------------------------------------------------------------------ fougères et sous-bois
VERTS_F = [lin(0.050, 0.130, 0.022), lin(0.075, 0.175, 0.028), lin(0.040, 0.105, 0.024), lin(0.110, 0.215, 0.032)]
ROUILLE = lin(0.20, 0.085, 0.022)


def fronde(x, o, az, L, elev, chute, rng, ton, mat=0, larg=1.0, seg=9, loin=False):
    """Une fronde : un rachis qui s'arque et retombe, des pennes en deux rangs, plus courtes à la base et à la pointe."""
    d = np.array((math.cos(az), math.sin(az), 0.0))
    lat = np.array((-d[1], d[0], 0.0))
    q = np.linspace(0, 1, seg + 1)
    ce, se = math.cos(elev), math.sin(elev)
    P = o + d[None, :] * (L * (ce * q + 0.30 * q ** 2 * chute))[:, None]
    P = P + np.array((0, 0, 1.0))[None, :] * (L * (se * q - chute * 0.78 * q ** 2.1))[:, None]
    P = P + lat[None, :] * (L * rng.normal(0, 0.06) * q ** 2)[:, None]
    Lp = 0.115 * min(1.25, 0.35 + L * 0.6) * larg
    if loin:
        w = Lp * np.sin(math.pi * np.clip(q * 0.85 + 0.1, 0, 1))
        V, C = [], []
        for i in range(0, seg + 1, 2 if seg > 4 else 1):
            V += [P[i] - lat * w[i] - (0, 0, w[i] * 0.2), P[i] + (0, 0, 0.012), P[i] + lat * w[i] - (0, 0, w[i] * 0.2)]
            C += [ton * 1.05, ton * 0.8, ton * 1.05]
        F = []
        for k in range(len(V) // 3 - 1):
            b = 3 * k
            F += [(b, b + 1, b + 4, b + 3), (b + 1, b + 2, b + 5, b + 4)]
        x.ajoute(V, F, np.array(C), mat)
        return
    x.tube(P, np.linspace(0.0055, 0.0012, seg + 1) * min(1.3, 0.5 + L * 0.5), 3, ton * (1.3, 0.95, 0.7), mat)
    n = max(6, int(L / 0.036))
    V, F, C = [], [], []
    for k in range(n):
        t = 0.08 + 0.91 * k / (n - 1)
        i = min(int(t * seg), seg - 1)
        f_ = t * seg - i
        p = P[i] + (P[i + 1] - P[i]) * f_
        e = P[i + 1] - P[i]
        e = e / (np.linalg.norm(e) + 1e-9)
        l = Lp * (0.22 + 0.78 * math.sin(math.pi * min(1.0, t * 0.82 + 0.10))) * (1.0 if t < 0.86 else (1.02 - t) * 6)
        w = 0.0105 * min(1.2, 0.5 + L * 0.5) * larg
        for s_ in (1, -1):
            dp = lat * s_ * 0.94 + e * 0.36 + np.array((0, 0, -0.18 + rng.normal(0, 0.10)))
            dp /= np.linalg.norm(dp)
            m_ = p + dp * l * 0.45
            b = len(V)
            V += [p, m_ + e * w, p + dp * l + (0, 0, -l * 0.10), m_ - e * w]
            F.append((b, b + 1, b + 2, b + 3))
            c = ton * rng.uniform(0.85, 1.18)
            C += [c * 0.62, c, c * 1.22, c]
    x.ajoute(V, F, np.array(C), mat)


def fougere(nom, p, rng, loin=False):
    """Fougère-épée : une couronne de grandes frondes arquées, les jeunes dressées au centre, les vieilles rousses à terre."""
    x = M()
    H, n = p["h"], p["n"]
    ton0 = VERTS_F[p.get("ton", 0)]
    for k in range(n if not loin else max(8, n // 3)):
        az = k * 2.39996 + rng.uniform(-0.3, 0.3)
        q = k / n if not loin else (k * 3 + 1) / n
        jeune = q > 0.78
        L = H * (rng.uniform(0.62, 0.85) if jeune else rng.uniform(0.85, 1.28))
        elev = rng.uniform(1.25, 1.5) if jeune else rng.uniform(0.80, 1.30)
        chute = rng.uniform(0.2, 0.45) if jeune else rng.uniform(0.55, 0.92)
        o = np.array((0.07 * H * math.cos(az), 0.07 * H * math.sin(az), 0.02))
        ton = ton0 * (1.45 if jeune else 1.0) * rng.uniform(0.8, 1.2)
        fronde(x, o, az, L, elev, chute, rng, ton, 0, 1.0 if not loin else 1.25, 9, loin)
    for k in range(p.get("sec", 6) if not loin else 2):                  # frondes mortes au sol
        az = rng.uniform(0, TAU)
        fronde(x, np.array((0.0, 0.0, 0.06)), az, H * rng.uniform(0.7, 1.05), rng.uniform(0.08, 0.3), rng.uniform(0.2, 0.4), rng, ROUILLE * rng.uniform(0.6, 1.3), 1, 0.9, 9, loin)
    if not loin:
        for k in range(p.get("crosses", 3)):                             # crosses
            az = rng.uniform(0, TAU)
            h = H * rng.uniform(0.2, 0.4)
            d = np.array((math.cos(az), math.sin(az), 0))
            P = [d * 0.03, d * 0.05 + (0, 0, h * 0.7), d * 0.09 + (0, 0, h), d * 0.14 + (0, 0, h * 0.94), d * 0.13 + (0, 0, h * 0.84), d * 0.10 + (0, 0, h * 0.86)]
            x.tube(P, [0.008, 0.007, 0.006, 0.005, 0.005, 0.003], 4, lin(0.11, 0.13, 0.03))
    return x


def oxalis(nom, p, rng, loin=False):
    """Trèfle-oseille en nappe : des trèfles à trois folioles en cœur, serrés, à quelques centimètres du sol."""
    x = M()
    R, H, n = p["rayon"], p["h"], p["n"]
    verts = [lin(0.070, 0.185, 0.030), lin(0.105, 0.245, 0.038), lin(0.055, 0.145, 0.032), lin(0.135, 0.265, 0.045)]
    if loin:
        n = 24
    for k in range(n):
        a, r = rng.uniform(0, TAU), R * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), 0.0))
        h = H * rng.uniform(0.45, 1.1) * (1 - 0.35 * (r / R) ** 3)
        e = o + (rng.normal(0, 0.012), rng.normal(0, 0.012), h)
        c = verts[rng.integers(4)] * rng.uniform(0.85, 1.15)
        if not loin:
            x.ajoute([o - (0.0012, 0, 0.01), o + (0.0012, 0, -0.01), e], [(0, 1, 2)], c * 0.55, 0)
        L = rng.uniform(0.017, 0.031) * (2.6 if loin else 1.0)
        a0 = rng.uniform(0, TAU)
        for j in range(3):
            an = a0 + j * TAU / 3
            d = np.array((math.cos(an), math.sin(an), rng.uniform(-0.22, 0.10)))
            t = np.array((-d[1], d[0], 0.0))
            V = [e, e + d * L * 0.6 + t * L * 0.55 + (0, 0, L * 0.12), e + d * L + t * L * 0.28, e + d * L * 0.76, e + d * L - t * L * 0.28,
                 e + d * L * 0.6 - t * L * 0.55 + (0, 0, L * 0.12)]
            x.ajoute(V, [(0, 1, 2, 3), (0, 3, 4, 5)], np.array([c * 1.45, c, c, c * 0.8, c, c]), 0)
    return x


def trille(nom, p, rng, loin=False):
    """Trilles : tige nue, trois larges feuilles en collerette, une fleur à trois pétales blancs (rosis quand elle vieillit)."""
    x = M()
    R, H = p["rayon"], p["h"]
    for k in range(p["n"]):
        a, r = rng.uniform(0, TAU), R * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), -0.01))
        h = H * rng.uniform(0.6, 1.2)
        e = o + (rng.normal(0, 0.025), rng.normal(0, 0.025), h)
        vert = lin(0.050, 0.135, 0.028) * rng.uniform(0.8, 1.35)
        x.tube([o, (o + e) / 2, e], [0.0042, 0.0036, 0.003], 3, vert)
        a0 = rng.uniform(0, TAU)
        for j in range(3):
            an = a0 + j * TAU / 3
            x.feuille(e, np.array((math.cos(an), math.sin(an), rng.uniform(-0.05, 0.3))), np.array((0, 0, 1.0)), h * rng.uniform(0.34, 0.46), h * 0.15, vert * rng.uniform(0.9, 1.2), 0, 0.05)
        if rng.random() < 0.6:
            f = e + (0, 0, h * 0.14)
            x.tube([e, f], [0.0024, 0.002], 3, vert)
            blanc = lin(0.80, 0.78, 0.70) if rng.random() < 0.72 else lin(0.55, 0.20, 0.30)
            for j in range(3):
                an = a0 + 1.047 + j * TAU / 3
                x.feuille(f, np.array((math.cos(an), math.sin(an), 0.55)), np.array((0, 0, 1.0)), h * 0.19, h * 0.065, blanc * rng.uniform(0.9, 1.1), 1, 0.08)
            x.ajoute([f + (0.006, 0, 0.012), f + (-0.003, 0.005, 0.012), f + (-0.003, -0.005, 0.012)], [(0, 1, 2)], lin(0.8, 0.6, 0.05), 1)
    return x


def aiguillee(x, o, az, L, rng, c, mat=1, z=0.004):
    """Un bout de rameau mort à terre : un fil et deux rangs d'aiguilles."""
    d = np.array((math.cos(az), math.sin(az), 0.0))
    t = np.array((-d[1], d[0], 0.0))
    b = o + d * L * 0.5 + (0, 0, rng.uniform(0.002, 0.02))
    x.ajoute([o - t * 0.0022, o + t * 0.0022, b + t * 0.001, b - t * 0.001], [(0, 1, 2, 3)], c * 0.6, mat)
    n = max(4, int(L / 0.011))
    V, F = [], []
    for k in range(n):
        q = (k + 0.5) / n
        p = o + (b - o) * q
        for s_ in (1, -1):
            e = p + t * s_ * rng.uniform(0.010, 0.022) * (1 - 0.5 * q) + d * rng.uniform(0.008, 0.018) + (0, 0, rng.normal(0, 0.004))
            m = len(V)
            V += [p - d * 0.0022, p + d * 0.0022, e]
            F.append((m, m + 1, m + 2))
    x.ajoute(V, F, c, mat)


AIGUILLES = (lin(0.33, 0.115, 0.032), lin(0.24, 0.085, 0.028), lin(0.45, 0.19, 0.050), lin(0.14, 0.060, 0.026), lin(0.36, 0.17, 0.065))


def litiere(nom, p, rng, loin=False):
    """Humus d'aiguilles : rameaux roux tombés, écorces fibreuses, cônes, brindilles, quelques pousses et mousses."""
    x = M()
    R = p["rayon"]
    if loin:
        for k in range(14):
            a, r = rng.uniform(0, TAU), R * math.sqrt(rng.random())
            o = np.array((r * math.cos(a), r * math.sin(a), 0.012))
            d = rng.uniform(0, TAU)
            u = np.array((math.cos(d), math.sin(d), 0)) * 0.13
            v = np.array((-u[1], u[0], 0)) * 0.45
            x.ajoute([o - u, o + v, o + u, o - v], [(0, 1, 2), (0, 2, 3)], AIGUILLES[rng.integers(5)] * 0.9, 1)
        return x
    for k in range(p["rameaux"]):
        a, r = rng.uniform(0, TAU), R * 1.05 * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), rng.uniform(0.002, 0.03)))
        aiguillee(x, o, rng.uniform(0, TAU), rng.uniform(0.07, 0.17), rng, AIGUILLES[rng.integers(5)] * rng.uniform(0.7, 1.3))
    for k in range(p["ecorces"]):
        a, r = rng.uniform(0, TAU), R * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), rng.uniform(0.004, 0.025)))
        d = rng.uniform(0, TAU)
        L, w = rng.uniform(0.03, 0.16), rng.uniform(0.004, 0.022)
        u = np.array((math.cos(d), math.sin(d), rng.normal(0, 0.15))) * L / 2
        v = np.array((-u[1], u[0], rng.normal(0, 0.01)))
        v = v / (np.linalg.norm(v) + 1e-9) * w
        x.ajoute([o - u, o + v, o + u + (0, 0, 0.006), o - v], [(0, 1, 2), (0, 2, 3)], lin(0.34, 0.12, 0.055) * rng.uniform(0.45, 1.5), 1)
    for k in range(p["brindilles"]):
        a, r = rng.uniform(0, TAU), R * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), 0.008))
        P = courbe(o, (math.cos(a * 7), math.sin(a * 7), 0), rng.uniform(0.12, 0.42), 3, rng, 0.0, 0.25)
        P[:, 2] = np.clip(P[:, 2], 0.004, 0.045)
        x.tube(P, [0.006, 0.0048, 0.0035, 0.002], 3, lin(0.16, 0.085, 0.05) * rng.uniform(0.6, 1.5), 1)
    for k in range(p["cones"]):                                       # petits cônes de 2 à 3 cm
        a, r = rng.uniform(0, TAU), R * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), 0.012))
        d = rng.uniform(0, TAU)
        u = np.array((math.cos(d), math.sin(d), 0)) * rng.uniform(0.012, 0.020)
        v = np.array((-u[1], u[0], 0)) * 0.6
        h = np.array((0, 0, np.linalg.norm(v)))
        x.ajoute([o - u, o + v, o + h, o - v, o - h * 0.5, o + u], [(0, 1, 2), (0, 2, 3), (5, 2, 1), (5, 3, 2), (0, 4, 1), (0, 3, 4), (5, 1, 4), (5, 4, 3)],
                 lin(0.22, 0.10, 0.038) * rng.uniform(0.7, 1.4), 1)
    for k in range(p.get("pousses", 0)):                               # oseille et jeunes pousses éparses
        a, r = rng.uniform(0, TAU), R * math.sqrt(rng.random())
        o = np.array((r * math.cos(a), r * math.sin(a), 0.0))
        for j in range(5):
            e = o + (rng.normal(0, 0.035), rng.normal(0, 0.035), rng.uniform(0.02, 0.06))
            c = lin(0.070, 0.175, 0.030) * rng.uniform(0.8, 1.4)
            a0 = rng.uniform(0, TAU)
            for i in range(3):
                an = a0 + i * TAU / 3
                d = np.array((math.cos(an), math.sin(an), 0)) * 0.022
                t = np.array((-d[1], d[0], 0)) * 0.55
                x.ajoute([e, e + d * 0.7 + t, e + d, e + d * 0.7 - t], [(0, 1, 2, 3)], c, 0)
    for k in range(p.get("mousses", 0)):
        a, r = rng.uniform(0, TAU), R * 0.9 * math.sqrt(rng.random())
        _mousse_touffe(x, np.array((r * math.cos(a), r * math.sin(a), 0.0)), rng.uniform(0.05, 0.16), rng.uniform(0.015, 0.045), rng, 0, 40)
    return x


def mousse(nom, p, rng, loin=False):
    """Coussins de mousse sur le sol, les racines et les pierres."""
    x = M()
    R = p["rayon"]
    for k in range(p["n"]):
        a, r = rng.uniform(0, TAU), R * math.sqrt(rng.random())
        _mousse_touffe(x, np.array((r * math.cos(a), r * math.sin(a), -0.01)), rng.uniform(0.07, 0.19), rng.uniform(0.03, 0.09), rng, 0, 70)
    return x


def roc(nom, p, rng, loin=False):
    """Rocher anguleux gris-vert, coiffé de mousse."""
    x = M()
    R = p["r"]
    n, m = (9, 5) if loin else (44, 26)
    th = np.linspace(-1.2, 1.5708, m)
    ph = np.linspace(0, TAU, n, endpoint=False)
    PH, TH = np.meshgrid(ph, th)
    d = np.stack([np.cos(TH) * np.cos(PH), np.cos(TH) * np.sin(PH), np.sin(TH)], -1)
    k = rng.normal(0, 1, (6, 3))
    b = 1 + sum(np.sin(d @ k[i] * (2.2 + i * 1.3) + i) * (0.16 / (1 + i * 0.45)) for i in range(6))
    for i in range(7):                                                  # pans cassés
        nv = rng.normal(0, 1, 3)
        nv /= np.linalg.norm(nv)
        dist = rng.uniform(0.72, 0.95)
        pr = np.maximum((d * b[..., None]) @ nv - dist, 0)
        b = b - pr / np.maximum(d @ nv, 0.35)
    V = d * (R * b)[..., None] * np.array((1.25, 0.95, 0.72)) + (0, 0, R * 0.18)
    # pierre humide de sous-bois : gris-brun sombre, mousse sur le dessus et les épaules, terre et humus au pied
    C = np.zeros(TH.shape + (3,)) + lin(0.060, 0.056, 0.042)
    C = C * (1 + 0.55 * bruit_ang(PH, TH * 3, rng, 5, (3, 13), (1, 4)))[..., None]
    C = mel(C, lin(0.11, 0.11, 0.085) * np.ones(3), np.clip(bruit_ang(PH, TH * 6, rng, 6, (7, 23), (2, 7)) * 2.2 - 1.1, 0, 1))      # lichen
    mo = np.clip((d[..., 2] + 0.02) * 2.2 + bruit_ang(PH, TH * 4, rng, 5, (2, 11), (1, 4)) * 1.1, 0, 1)
    C = mel(C, lin(0.040, 0.085, 0.011) * np.ones(3), mo)
    pied = np.clip((R * 0.30 - V[..., 2]) / (R * 0.30), 0, 1)
    C = mel(C, lin(0.050, 0.026, 0.012) * np.ones(3), pied * np.clip(0.9 + bruit_ang(PH, TH * 5, rng, 4, (5, 17), (2, 6)), 0, 1))
    surface(x, V, np.clip(C, 0, 1), 0, (1.0, 1.0))
    if not loin:
        for i in range(int(R * R * 230)):
            a, t = rng.integers(n), rng.integers(int(m * 0.42), m - 1)
            if mo[t, a] < 0.45:
                continue
            _mousse_touffe(x, V[t, a] - (0, 0, 0.025), rng.uniform(0.06, 0.16), rng.uniform(0.025, 0.075), rng, 1, 24)
        for k in range(int(10 + R * 22)):                               # au pied : coussins, débris et aiguilles
            a = rng.integers(n)
            t = int(np.argmin(np.abs(V[:, a, 2] - R * 0.04)))
            o = V[t, a] * np.array((1.04, 1.04, 0)) + (rng.normal(0, 0.07), rng.normal(0, 0.07), -0.01)
            if rng.random() < 0.55:
                _mousse_touffe(x, o, rng.uniform(0.07, 0.19), rng.uniform(0.025, 0.07), rng, 1, 26)
            else:
                for j in range(5):
                    aiguillee(x, o + rng.normal(0, 0.06, 3) * (1, 1, 0.2), rng.uniform(0, TAU), rng.uniform(0.07, 0.15), rng, AIGUILLES[rng.integers(5)], 1, 0.02)
    return x


FABRIQUES = {"sequoia": (sequoia, ["ecorce", "feuille", "mat"]), "cepee": (cepee, ["ecorce", "ecorce", "feuille", "mat"]),
             "souche": (souche, ["ecorce_chene", "ecorce", "feuille", "petale"]), "grume": (grume, ["ecorce_chene", "ecorce", "feuille", "petale"]),
             "tronc_creux": (tronc_creux, ["ecorce_chene", "ecorce", "feuille", "petale"]), "fougere": (fougere, ["feuille", "mat"]),
             "oxalis": (oxalis, ["feuille"]), "trille": (trille, ["feuille", "petale"]), "litiere": (litiere, ["feuille", "mat"]),
             "mousse": (mousse, ["feuille"]), "roc": (roc, ["terre", "feuille"])}
AVEC_LOIN = {"sequoia", "cepee", "souche", "grume", "tronc_creux", "fougere", "oxalis", "litiere", "roc"}
