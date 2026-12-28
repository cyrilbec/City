"""Sol d'un secteur naturel : exactement le terrain que le socle exporte pour le jeu (out/carte/socle/blocs/<ID>/terrain.npz,
grille de 2 m), ses chemins (lignes.json), ses eaux, plus les retouches de relief déclarées dans le secteur (butte, cuvette).
La carte n'est jamais modifiée : une retouche est une donnée du secteur, à 0 elle disparaît.
"""
import json
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

import carte_blocs
from commun import donnees

RACINE = Path(__file__).resolve().parents[2]
CARTE = RACINE / "out" / "carte"
BLOCS = CARTE / "socle" / "blocs"


def lisse(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def creux_butte(x, y, r):
    """Hauteur ajoutée par une retouche : profil doux, nul au bord ; « plat » : fond ou sommet plat jusqu'à cette part du rayon."""
    d = np.hypot(x - r["xy"][0], y - r["xy"][1]) / r["rayon"]
    p = r.get("plat", 0.0)
    return r["hauteur"] * lisse(1.0, p, d)


def resserre(p, pas):
    p = np.asarray(p, float)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1))])
    if len(p) < 2 or s[-1] <= 0:
        return p[:, :2]
    t = np.append(np.arange(0, s[-1], pas), s[-1])
    return np.column_stack([np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])])


class Terrain:
    PAS = 2.0

    def __init__(self, boite, retouches=(), marge=300.0):
        """boite : x0, y0, x1, y1 du secteur (coordonnées de la carte) ; la grille couvre la boîte et « marge » mètres."""
        self.boite = tuple(boite)
        self.retouches = list(retouches)
        x0, y0, x1, y1 = boite
        c0, l1 = carte_blocs.case(x0 - marge, y0 - marge)
        c1, l0 = carte_blocs.case(x1 + marge, y1 + marge)
        self.blocs = [(c, l) for l in range(l0, l1 + 1) for c in range(c0, c1 + 1)]
        X0, Y0 = carte_blocs.boite(c0, l1)[:2]
        X1, Y1 = carte_blocs.boite(c1, l0)[2:]
        nx, ny = int((X1 - X0) / self.PAS) + 1, int((Y1 - Y0) / self.PAS) + 1
        self.X0, self.Y0 = X0, Y0
        h = np.full((ny, nx), np.nan, np.float64)
        poids = np.zeros((ny, nx, 9), np.uint8)
        lignes = []
        for c, l in self.blocs:
            nom = carte_blocs.nom_bloc(c, l)
            d = BLOCS / nom
            if not (d / "terrain.npz").is_file():
                raise SystemExit("socle absent : %s (python tools/socle_export.py)" % d)
            t = np.load(d / "terrain.npz")
            if float(t["pas"]) != self.PAS:
                raise SystemExit("%s : terrain au pas de %s m, 2 m attendu" % (nom, float(t["pas"])))
            bx, by = carte_blocs.boite(c, l)[:2]
            i, j = int((by - Y0) / self.PAS), int((bx - X0) / self.PAS)
            z = t["z_cm"] / 100.0
            h[i:i + z.shape[0], j:j + z.shape[1]] = z
            poids[i:i + z.shape[0], j:j + z.shape[1]] = t["poids"]
            if (d / "lignes.json").is_file():
                lignes += json.loads((d / "lignes.json").read_text(encoding="utf-8"))
        self.nu = h.copy()                                             # terrain du socle, sans retouche
        X, Y = np.meshgrid(X0 + np.arange(nx) * self.PAS, Y0 + np.arange(ny) * self.PAS)
        for r in self.retouches:
            h += creux_butte(X, Y, r)
        self.h, self.poids = h, poids
        gy, gx = np.gradient(h, self.PAS)
        self.gx, self.gy = gx, gy
        self.pente_g = np.hypot(gx, gy)
        self.tpi = h - ndi.uniform_filter(h, 41)                       # creux (< 0) ou bosse (> 0) à 40 m
        # chemins et voies, par genre : un arbre de points tous les 50 cm
        demi = donnees.socle()["terrain"]["chemin_demi_largeur_m"]
        demi = dict(demi, route=donnees.socle()["terrain"]["route_demi_largeur_m"],
                    rail=donnees.socle()["terrain"]["rail_demi_largeur_m"], rue=2.6)
        self.demi = demi
        self.lignes = lignes
        par = {}
        for L in lignes:
            par.setdefault(L["genre"], []).append(resserre(L["pts"], 0.5))
        self.chemins = {g: cKDTree(np.concatenate(l)) for g, l in par.items()}

    # ------------------------------------------------------------- lectures
    def _lit(self, g, x, y):
        """Valeur aux points, sur les mêmes triangles que le maillage du jeu (quad coupé de (i, j) à (i+1, j+1))."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        j = np.clip((x - self.X0) / self.PAS, 0, g.shape[1] - 1.000001)
        i = np.clip((y - self.Y0) / self.PAS, 0, g.shape[0] - 1.000001)
        a, b = i.astype(int), j.astype(int)
        u, v = i - a, j - b
        h00, h01, h10, h11 = g[a, b], g[a, b + 1], g[a + 1, b], g[a + 1, b + 1]
        return np.where(v >= u, h00 + (h01 - h00) * v + (h11 - h01) * u, h00 + (h10 - h00) * u + (h11 - h10) * v)

    def z(self, x, y):
        return self._lit(self.h, x, y)

    def pente(self, x, y):
        return self._lit(self.pente_g, x, y)

    def normale(self, x, y):
        n = np.stack([-self._lit(self.gx, x, y), -self._lit(self.gy, x, y), np.ones(np.shape(x))], -1)
        return n / np.linalg.norm(n, axis=-1, keepdims=True)

    def creux(self, x, y):
        return self._lit(self.tpi, x, y)

    def chemin(self, x, y, genre=None):
        """Distance signée au bord du chemin le plus proche (< 0 : dessus). genre : un seul genre."""
        pts = np.column_stack([np.ravel(x), np.ravel(y)])
        m = np.full(len(pts), 999.0)
        for g, arbre in self.chemins.items():
            if genre and g != genre:
                continue
            d = arbre.query(pts, distance_upper_bound=40.0)[0]
            m = np.minimum(m, np.where(np.isfinite(d), d, 999.0) - self.demi.get(g, 0.5))
        return m.reshape(np.shape(x))
