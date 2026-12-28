"""Paysage de fond d'un secteur naturel : haies d'arbustes et de jeunes arbres le long d'un parcellaire irrégulier, et
bosquets, autour du secteur (les modèles des autres couches, vus dans leur version lointaine).

Ce qui tombe dans la zone (clé « zone_boite ») est une donnée à poser dans le jeu (donnees/fond.json) ; ce qui tombe
au-delà ne sert qu'aux images (rendu/fond_hors_zone.json), les zones voisines n'étant pas faites.
"""
import numpy as np

from .semis import graine_de, hache


def lointains(secteur, t, sec=None):
    """t : un Terrain qui couvre tout le rayon ; sec(x, y) : hors des eaux de la carte. {modèle: x, y, z, angle, échelle}."""
    f = secteur.get("fond")
    if not f:
        return {}
    g = graine_de(secteur["graine"], "fond")
    x0, y0, x1, y1 = secteur["boite"]
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    R, P = f["rayon_m"], f["parcelle_m"]
    pts = []                                                   # x, y, tirage du modèle, échelle, cap, est une haie
    n = int(R / P) + 1
    noeud = lambda i, j: np.array((mx + i * P + (float(hache(i + 500, j + 500, g, 1)) - 0.5) * P * 0.55,
                                   my + j * P + (float(hache(i + 500, j + 500, g, 2)) - 0.5) * P * 0.55))
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            for sens, (di, dj) in enumerate(((1, 0), (0, 1))):
                if float(hache(i + 500, j + 500, g, 3 + sens)) > f["haies"]:
                    continue
                a, b = noeud(i, j), noeud(i + di, j + dj)
                L = np.linalg.norm(b - a)
                u = (b - a) / L
                for k in range(int(L / f["pas_m"])):
                    h = [float(hache((i + 500) * 1000 + j + 500, k * 2 + sens, g, q)) for q in range(5, 11)]
                    if h[5] < f["trous"]:
                        continue
                    q = a + u * (k + h[0]) * f["pas_m"] + np.array((-u[1], u[0])) * (h[1] - 0.5) * 6.0
                    pts.append((q[0], q[1], h[2], h[3], h[4] * 6.2832, 1))
            if float(hache(i + 500, j + 500, g, 11)) < f["bosquets"]:
                c = noeud(i, j) + P * 0.5 + (np.array((float(hache(i + 500, j + 500, g, 12)), float(hache(i + 500, j + 500, g, 13)))) - 0.5) * P * 0.5
                nb, rb = 8 + int(float(hache(i + 500, j + 500, g, 14)) * 26), 14 + float(hache(i + 500, j + 500, g, 15)) * 34
                for k in range(nb):
                    h = [float(hache((i + 500) * 1000 + j + 500, k, g, q)) for q in range(16, 21)]
                    a_, r_ = h[0] * 6.2832, rb * np.sqrt(h[1])
                    pts.append((c[0] + r_ * np.cos(a_) * 1.5, c[1] + r_ * np.sin(a_), h[2], h[3], h[4] * 6.2832, 0))
    if not pts:
        return {}
    p = np.array(pts)
    x, y = p[:, 0], p[:, 1]
    garde = np.hypot(x - mx, y - my) < R
    d = f.get("retrait_m", 25.0)
    garde &= ~((x > x0 - d) & (x < x1 + d) & (y > y0 - d) & (y < y1 + d))       # le secteur a ses propres arbres
    p = p[garde]
    x, y = p[:, 0], p[:, 1]
    garde = (t.chemin(x, y) > 6.0) & (t.pente(x, y) < 0.5)
    if sec is not None:
        garde &= sec(x, y)
    p = p[garde]
    res = {}
    for haie, liste in ((1, f["modeles_haie"]), (0, f["modeles_bosquet"])):
        q = p[p[:, 5] == haie]
        cum = np.cumsum([w for _, w in liste], dtype=float)
        k = np.searchsorted(cum / cum[-1], q[:, 2], side="right")
        for i, (nom, _) in enumerate(liste):
            s = q[k == i]
            if not len(s):
                continue
            ech = f["echelle"][0] + (f["echelle"][1] - f["echelle"][0]) * s[:, 3]
            a = np.column_stack([s[:, 0], s[:, 1], t.z(s[:, 0], s[:, 1]) - 0.15, s[:, 4], ech])
            res.setdefault(nom, []).append(a)
    return {nom: np.round(np.concatenate(l), 2) for nom, l in res.items()}


def separer(secteur, fond):
    """(dans la zone, hors de la zone) : deux dictionnaires."""
    zx0, zy0, zx1, zy1 = secteur["zone_boite"]
    dans, hors = {}, {}
    for nom, a in fond.items():
        m = (a[:, 0] > zx0) & (a[:, 0] < zx1) & (a[:, 1] > zy0) & (a[:, 1] < zy1)
        dans[nom], hors[nom] = a[m], a[~m]
    return dans, hors
