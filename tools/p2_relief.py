#!/usr/bin/env python3
"""Carte grise de P1 et P2 (/Game/Essais/L_P2) : relief des lignes et du lac gelé, et liste des objets gris à poser.

    python tools/p2_relief.py            # relief, décor, puis maillages FBX par Blender (environ 1 min)

Lit, sans jamais y écrire, les blocs de la grande carte (out/carte/socle de la copie principale, ou VC_CARTE) et Data/histoire/partie.json.
Écrit out/p2/{tuiles/*/terrain.npz, fbx/*.fbx, decor.json}. Ensuite : unreal/scripts/p2.py (tools/histoire_essais/carte.sh fait tout).
Le relief n'est changé que dans les blocs O7 à R8, copiés : une banquette le long de la ligne de pièges, une cour plate, le bord de la glace.
"""
import json
import math
import os
import random
import subprocess
import sys
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "out/p2"
CARTE = Path(os.environ.get("VC_CARTE", "E:/Cities/CityGame/out/carte"))
BLENDER = "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"

GLACE = 840.0
SOL_COUR = 893.5
PENTE = 1.35                 # talus de part et d'autre du chemin : trop raide pour qu'on y marche
# altitudes de la banquette, choisies pour des pentes douces et le moins de remblai possible (le relief vrai est à moins de 10 m presque partout)
LIGNE = [(-937.8, 3624.0, 893.5), (-952, 3632, 892.6), (-1035, 3675, 866), (-1131, 3730, 849), (-1200, 3770, 854), (-1226, 3785, 860), (-1284, 3810, 857), (-1298, 3824, 856.2)]
RETOUR = [(-1298, 3824, 856.2), (-1284, 3812, 857), (-1240, 3800, 855), (-1128, 3795, 848), (-1045, 3735, 858), (-962, 3672, 870), (-870, 3672, 865), (-768, 3676, 861), (-690, 3690, 862),
          (-600, 3700, 861), (-540, 3700, 855), (-435, 3722, 849), (-330, 3760, 847)]
CREUX = [(-1226, 3785, 860), (-1282, 3771, 856), (-1284, 3810, 857)]
BOTTES = [(-1282, 3771, 856), (-1280, 3752, 857)]
DESCENTE = [(-330, 3760, 847), (-285, 3772.4, 840.05), (-275, 3775, 840.0)]
REPRISE = [(-330, 3760, 847), (-340, 3750, 848)]
RACCORD = [(-952, 3632, 892.6), (-962, 3672, 870)]                           # de la cour à la rive, par le ravin
# (ligne, demi-largeur) puis (centre, altitude, rayon)
CHEMINS = [(LIGNE, 1.7), (RETOUR, 1.9), (CREUX, 2.0), (BOTTES, 2.0), (DESCENTE, 5.0), (REPRISE, 2.5)]
PLATS = [((-941.0, 3621.5), SOL_COUR, 15.0), ((-1298, 3826), 856.2, 9.0), ((-1282, 3771), 856.0, 8.0), ((-600, 3698), 861.0, 17.0), ((-330, 3758), 847.0, 7.0), ((-1226, 3785), 860.0, 5.0),
         ((240, 4000), 846.0, 10.0)]
FIN = [(x, y) for x in range(-1500, 500, 250) for y in (3500, 3750)]         # tuiles à 1 m
GROS = {"O7": (-1500, 4000), "P7": (-1000, 4000), "Q7": (-500, 4000), "R7": (0, 4000)}


def segment(P, a, b):
    ab = (b[0] - a[0], b[1] - a[1])
    t = np.clip(((P[0] - a[0]) * ab[0] + (P[1] - a[1]) * ab[1]) / (ab[0] ** 2 + ab[1] ** 2), 0, 1)
    return np.hypot(P[0] - a[0] - t * ab[0], P[1] - a[1] - t * ab[1]), a[2] + t * (b[2] - a[2])


def dans(poly, X, Y):
    r = np.zeros(X.shape, bool)
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        c = (y1 > Y) != (y2 > Y)
        r ^= c & (X < (x2 - x1) * (Y - y1) / ((y2 - y1) or 1e-9) + x1)
    return r


class Relief:
    """Le relief des blocs, modifié ; lu au point par z(x, y)."""

    def __init__(self, partie):
        from scipy.ndimage import distance_transform_edt, zoom
        self.x0, self.y0 = -1500, 3500
        nx, ny = 2001, 1001
        z2 = np.zeros((501, 1001), np.float32)
        self.poids2 = np.zeros((501, 1001, 9), np.uint8)
        self.teinte2 = np.zeros((501, 1001, 3), np.uint8)
        for bloc, (bx, by) in {"O8": (-1500, 3500), "P8": (-1000, 3500), "Q8": (-500, 3500), "R8": (0, 3500), **GROS}.items():
            d = np.load(CARTE / "socle/blocs" / bloc / "terrain.npz")
            assert float(d["pas"]) == 2.0 and d["z_cm"].shape == (251, 251), bloc
            i, j = (by - self.y0) // 2, (bx - self.x0) // 2
            z2[i:i + 251, j:j + 251] = d["z_cm"] / 100.0
            self.poids2[i:i + 251, j:j + 251] = d["poids"][..., :9]
            self.teinte2[i:i + 251, j:j + 251] = d["teinte"]
        h = zoom(z2, (ny / 501, nx / 1001), order=1, grid_mode=False).astype(np.float64)
        self.X, self.Y = np.meshgrid(np.arange(nx) + self.x0, np.arange(ny) + self.y0)
        X, Y = self.X, self.Y
        # la glace : le contour du récit, plus la nappe gelée de la carte au nord
        carte = np.load(CARTE / "monde.npz")
        g = carte["genre"]
        gi = np.clip(((Y + 10228) / 6.3977 - 0.5).round().astype(int), 0, g.shape[0] - 1)
        gj = np.clip(((X + 11500) / 6.3982 - 0.5).round().astype(int), 0, g.shape[1] - 1)
        contour = [tuple(p) for p in partie["contours"]["lac"]]
        self.lac = dans(contour, X, Y) | ((g[gi, gj] == 6) & (Y > 3990))
        self.lac &= ~((X > 185) & (Y > 3930))                                       # la pointe de la cabane
        d = distance_transform_edt(~self.lac)
        rive = GLACE + np.minimum(12, 0.45 * d) - 0.6 * np.maximum(0, d - 45)
        dehors = np.clip(h, rive, GLACE + 1.0 + 1.5 * d)
        h = np.where(self.lac, np.minimum(h, GLACE - 1.2), dehors)
        # banquette et places : chaque point suit le chemin dont le talus est le plus proche
        mieux, alt = np.full(h.shape, 1e9), np.zeros(h.shape)
        for ligne, demi in CHEMINS:
            for a, b in zip(ligne, ligne[1:]):
                e, zz = segment((X, Y), a, b)
                e = np.maximum(0, e - demi)
                ou = e < mieux
                mieux[ou], alt[ou] = e[ou], zz[ou]
        for (cx, cy), zz, r in PLATS:
            e = np.maximum(0, np.hypot(X - cx, Y - cy) - r)
            ou = e < mieux
            mieux[ou], alt[ou] = e[ou], zz
        descente = segment((X, Y), (-330, 3760, 0), (-275, 3775, 0))[0] < 7
        fait = np.where(self.lac & ~descente, h, np.clip(h, alt - mieux * PENTE, alt + mieux * PENTE))
        self.h = fait
        self.chemin = mieux

    def z(self, x, y):
        i, j = y - self.y0, x - self.x0
        a, b = int(np.floor(i)), int(np.floor(j))
        fi, fj = i - a, j - b
        q = self.h
        return float((q[a, b] * (1 - fj) + q[a, b + 1] * fj) * (1 - fi) + (q[a + 1, b] * (1 - fj) + q[a + 1, b + 1] * fj) * fi)

    def sol(self, x, y):
        """Ce sur quoi on marche : le sol ou la glace."""
        z = self.z(x, y)
        return max(z, GLACE) if self.lac[int(round(y - self.y0)), int(round(x - self.x0))] else z

    def pente(self, x, y):
        return math.hypot(self.z(x + 1, y) - self.z(x - 1, y), self.z(x, y + 1) - self.z(x, y - 1)) / 2

    def tuile(self, nom, x, y, cote, pas):
        i, j, n = y - self.y0, x - self.x0, cote // pas + 1
        s = np.s_[i:i + cote + 1:pas, j:j + cote + 1:pas]
        z = self.h[s]
        ii, jj = np.minimum((self.Y[s] - self.y0) // 2, 500), np.minimum((self.X[s] - self.x0) // 2, 1000)
        poids, teinte = self.poids2[ii, jj].copy(), self.teinte2[ii, jj].copy()
        # sous la neige partout : c'est l'hiver du récit ; la roche perce sur les talus
        gy, gx = np.gradient(z, pas)
        raide = np.clip((np.hypot(gx, gy) - 0.95) / 0.45, 0, 1)
        neige = np.ones(z.shape, bool)
        P = np.zeros_like(poids, np.float32)
        P[..., 6] = 255 * (1 - raide)
        P[..., 3] = 255 * raide
        poids[neige] = P[neige].astype(np.uint8)
        teinte[neige] = (228, 232, 238)
        d = SORTIE / "tuiles" / nom
        d.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(d / "terrain.npz", z_cm=np.round(z * 100).astype(np.int32), poids=poids, teinte=teinte, pas=float(pas))
        assert z.shape == (n, n), (nom, z.shape)
        return {"nom": nom, "xy": [x, y]}


# ------------------------------------------------------------------ objets gris
BOIS, BOIS_CLAIR, SOMBRE, FER, PIERRE, NEIGE = (0.16, 0.095, 0.055), (0.36, 0.23, 0.12), (0.05, 0.035, 0.025), (0.08, 0.08, 0.09), (0.22, 0.22, 0.23), (0.75, 0.78, 0.83)
ROUGE, OS, TOILE, VERT, BRAISE, FUMEE = (0.25, 0.02, 0.015), (0.5, 0.45, 0.36), (0.33, 0.28, 0.2), (0.03, 0.06, 0.035), (1.0, 0.25, 0.03), (0.5, 0.52, 0.55)


class Decor:
    def __init__(self, r):
        self.r, self.l = r, []

    def pose(self, forme, x, y, dim, couleur, z=None, cap=0.0, haut=0.0, solide=True, tangage=0.0, roulis=0.0, nom=""):
        """dim : (le long du cap, en travers, hauteur). z : base de l'objet ; None : posé au sol. haut : décalage vertical."""
        zz = (self.r.sol(x, y) if z is None else z) + haut
        self.l.append(dict(forme=forme, xy=[round(x, 3), round(y, 3)], z=round(zz, 3), dim=[round(float(v), 3) for v in dim], couleur=couleur, cap=cap, solide=solide, tangage=tangage,
                           roulis=roulis, nom=nom))

    def poutre(self, a, b, gros, couleur, solide=False, forme="cylindre", nom=""):
        """Un rondin d'un point à l'autre, (x, y, z)."""
        d = [b[i] - a[i] for i in range(3)]
        L = math.sqrt(sum(v * v for v in d))
        self.l.append(dict(forme=forme, poutre=[list(map(float, a)), list(map(float, b))], xy=[a[0], a[1]], z=a[2], dim=[gros, gros, L], couleur=couleur, cap=0, solide=solide, tangage=0, roulis=0, nom=nom))


def refuge(D):
    z = SOL_COUR
    x0, y0, x1, y1 = -944.4, 3617.1, -935.6, 3622.9
    m = lambda *a, **k: D.pose("cube", *a, z=z, nom="refuge", **k)
    H = 2.45
    m((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0, y1 - y0, 0.12), BOIS)                                          # plancher
    m((x0 + x1) / 2, y0 + 0.2, (x1 - x0, 0.4, H), BOIS)
    m(x0 + 0.2, (y0 + y1) / 2, (0.4, y1 - y0, H), BOIS)
    m(x1 - 0.2, (y0 + y1) / 2, (0.4, y1 - y0, H), BOIS)
    # mur nord : fenêtre à x -941,6, porte à x -937,8
    for a, b in ((x0, -942.1), (-941.1, -938.35), (-937.25, x1)):
        m((a + b) / 2, y1 - 0.2, (b - a, 0.4, H), BOIS)
    m(-941.6, y1 - 0.2, (1.0, 0.4, 1.0), BOIS)
    m(-941.6, y1 - 0.2, (1.0, 0.4, 0.5), BOIS, haut=1.95)
    m(-937.8, y1 - 0.2, (1.1, 0.4, 0.35), BOIS, haut=2.1)
    m((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0 + 0.1, y1 - y0 + 0.1, 0.1), BOIS, haut=H)                       # plafond de planches
    for k in range(1, 9):                                                                                      # neuf planches : huit joints
        m((x0 + x1) / 2, y0 + 0.4 + 5.0 * k / 9, (x1 - x0 - 0.8, 0.025, 0.012), SOMBRE, haut=H - 0.012, solide=False)
    for s in (-1, 1):                                                                                          # toit de tôle, sous la neige
        D.pose("cube", (x0 + x1) / 2, (y0 + y1) / 2 + s * 1.75, (x1 - x0 + 1.0, 4.0, 0.12), (0.1, 0.09, 0.09), z=z + H + 0.75, roulis=s * 24, nom="refuge")
        D.pose("cube", (x0 + x1) / 2, (y0 + y1) / 2 + s * 1.75, (x1 - x0 + 0.9, 3.9, 0.16), NEIGE, z=z + H + 0.87, roulis=s * 24, nom="refuge")
    for x in (x0 + 0.1, x1 - 0.1):
        D.pose("cube", x, (y0 + y1) / 2, (0.15, 3.0, 0.9), BOIS, z=z + H, nom="refuge")
    m(-939.7, 3619.8, (0.18, 0.18, 4.6), FER, solide=False)                                                    # tuyau
    f = z + 0.12
    p = lambda forme, x, y, dim, c, haut=0.0, **k: D.pose(forme, x, y, dim, c, z=f, haut=haut, nom="meuble", solide=k.pop("solide", False), **k)
    p("cube", -942.9, 3618.1, (2.0, 0.95, 0.45), BOIS_CLAIR)                                                   # lit
    p("cube", -942.9, 3618.1, (1.95, 0.9, 0.14), (0.3, 0.05, 0.04), haut=0.45)
    p("cube", -943.7, 3618.1, (0.35, 0.7, 0.12), OS, haut=0.58)
    p("cube", -943.95, 3617.65, (0.08, 0.08, 1.2), BOIS)
    p("cube", -941.95, 3617.65, (0.08, 0.08, 1.2), BOIS)
    p("cylindre", -941.35, 3618.2, (0.4, 0.4, 0.45), BOIS_CLAIR)                                               # tabouret, habits
    p("cube", -941.35, 3618.2, (0.4, 0.35, 0.18), (0.12, 0.07, 0.06), haut=0.45)
    p("cylindre", -939.7, 3619.8, (0.62, 0.62, 0.8), FER, solide=True)                                         # poêle
    p("cube", -939.7, 3620.1, (0.3, 0.04, 0.16), BRAISE, haut=0.25)
    p("cylindre", -939.6, 3619.75, (0.3, 0.3, 0.22), (0.13, 0.13, 0.14), haut=0.8)                             # marmite
    p("cube", -941.6, 3621.1, (1.5, 0.7, 0.06), BOIS_CLAIR, haut=0.7, solide=True)                             # table, bancs
    for dx in (-0.65, 0.65):
        p("cube", -941.6 + dx, 3621.1, (0.08, 0.6, 0.7), BOIS)
    p("cube", -941.6, 3620.35, (1.4, 0.3, 0.42), BOIS_CLAIR)
    p("cylindre", -941.75, 3620.9, (0.2, 0.2, 0.08), OS, haut=0.76)                                            # bol
    p("cube", -938.8, 3618.9, (0.8, 0.5, 0.45), BOIS)                                                          # caisse à bois
    p("cube", -937.3, 3617.9, (1.2, 0.35, 0.42), BOIS_CLAIR)                                                   # banc aux raquettes
    p("cube", -936.1, 3622.0, (0.1, 0.3, 0.08), FER, haut=1.6)                                                 # clou


def cour(D):
    z = SOL_COUR
    p = lambda forme, x, y, dim, c, haut=0.0, **k: D.pose(forme, x, y, dim, c, z=z, haut=haut, nom="cour", solide=k.pop("solide", False), **k)
    p("cylindre", -946.0, 3624.0, (0.55, 0.55, 0.5), BOIS_CLAIR)                                               # billot
    for k in range(5):                                                                                          # tas de rondins
        p("cylindre", -944.6 + 0.0, 3623.35, (0.18, 0.18, 0.45), BOIS_CLAIR, haut=0.0) if k == 0 else p("cylindre", -944.9 + 0.2 * k, 3623.25, (0.19, 0.19, 0.45), BOIS_CLAIR)
    for k in range(9):                                                                                          # bois rangé contre le mur
        D.poutre((-945.4, 3618.6 + 0.24 * (k % 5), z + 0.12 + 0.22 * (k // 5)), (-944.6, 3618.6 + 0.24 * (k % 5), z + 0.12 + 0.22 * (k // 5)), 0.2, BOIS_CLAIR, nom="cour")
    for x, y in ((-948.2, 3618.9), (-948.2, 3622.2)):                                                          # appentis
        p("cube", x, y, (0.14, 0.14, 2.0), BOIS)
    p("cube", -946.3, 3620.6, (4.0, 3.6, 0.1), (0.1, 0.09, 0.09), haut=2.2, tangage=6)
    p("cube", -946.3, 3620.6, (3.9, 3.5, 0.14), NEIGE, haut=2.31, tangage=6)
    for dy in (-0.3, 0.3):                                                                                      # traîneau à bras, contre le mur
        p("cube", -945.3, 3621.6 + dy, (0.07, 0.05, 1.9), BOIS, tangage=-12)
    for h in (0.35, 0.8, 1.25, 1.7):
        p("cube", -945.25 - h * 0.03, 3621.6, (0.04, 0.65, 0.06), BOIS_CLAIR, haut=h)
    p("cube", -937.8, 3624.6, (1.6, 1.6, 0.03), (0.55, 0.58, 0.62), haut=0.0)                                   # neige foulée


def ligne(D, partie):
    alea = random.Random(26)
    for q in partie["pieges"]:
        x, y = q["xy"]
        if q["niche"] == "bloc":
            D.pose("mesh:SM_mt_roc_a", x + 1.1, y + 1.0, (1, 1, 1), PIERRE, nom="niche")
        elif q["niche"] == "sapin_penche":
            D.pose("mesh:SM_mt_jeune_sapin", x + 0.9, y + 0.9, (1, 1, 1), VERT, tangage=14, solide=False, nom="niche")
        for k in range(4):                                                                                      # la niche de branches
            a = math.radians(40 + 25 * k)
            D.poutre((x + 0.55 * math.cos(a), y + 0.55 * math.sin(a), D.r.sol(x, y)), (x + 0.15, y + 0.15, D.r.sol(x, y) + 0.6), 0.05, BOIS, nom="niche")
        ex, ey = x + (1.8 if x > -1230 else 1.6), y - 1.2                                                       # l'arbre entaillé
        D.pose("cylindre", ex, ey, (0.2, 0.2, 2.4), BOIS, solide=False, nom="entaille")
        D.pose("cube", ex, ey, (0.22, 0.12, 0.2), OS, haut=1.45, solide=False, nom="entaille")
    # pins couchés : une voûte basse, ouverte au sud
    cx, cy = -1298, 3826.4
    for k in range(9):
        a = math.radians(-20 + 220 * k / 8)
        px, py = cx + 4.6 * math.cos(a), cy + 4.6 * math.sin(a)
        z = D.r.sol(px, py)
        D.poutre((px, py, z - 0.2), (cx + 1.2 * math.cos(a) + 0.8, cy + 1.2 * math.sin(a), z + 2.5), 0.28, BOIS, nom="pins")
        D.pose("sphere", cx + 3.7 * math.cos(a), cy + 3.7 * math.sin(a), (3.0, 3.0, 1.1), VERT, haut=1.7, solide=False, nom="pins")
        D.pose("sphere", cx + 3.9 * math.cos(a), cy + 3.9 * math.sin(a), (2.6, 2.6, 0.7), NEIGE, haut=2.45, solide=False, nom="pins")
    D.pose("sphere", cx, cy + 1, (5.0, 4.0, 0.9), VERT, haut=2.5, solide=False, nom="pins")
    D.pose("sphere", cx, cy + 1, (4.6, 3.6, 0.7), NEIGE, haut=3.0, solide=False, nom="pins")
    for k in range(8):                                                                                          # feu
        a = k * math.pi / 4
        D.pose("sphere", -1296.4 + 0.32 * math.cos(a), 3825.2 + 0.32 * math.sin(a), (0.18, 0.18, 0.14), PIERRE, solide=False, nom="feu")
    D.pose("cone", -1296.4, 3825.2, (0.3, 0.3, 0.35), BRAISE, solide=False, nom="feu")
    D.pose("cylindre", -1296.0, 3824.9, (0.18, 0.18, 0.14), FER, solide=False, nom="feu")
    fumee(D, -1296.4, 3825.2, 24)
    D.pose("cube", -1295.6, 3824.6, (0.5, 0.12, 0.9), BOIS_CLAIR, tangage=-10, solide=False, nom="claie")       # claie de Toby, neuf peaux
    for k in range(3):
        D.pose("cube", -1295.6, 3824.5, (0.45, 0.14, 0.16), ROUGE if k == 1 else BOIS, haut=0.2 + 0.2 * k, solide=False, nom="claie")
    # le creux aux chiens
    D.pose("sphere", -1282, 3771, (0.55, 0.25, 0.16), (0.3, 0.12, 0.09), solide=False, nom="appat")
    D.pose("sphere", -1282, 3771, (0.3, 0.18, 0.18), (0.9, 0.9, 0.9), solide=False, nom="appat")
    for x, y, c in ((-1284, 3771, 40), (-1282, 3756, 100)):
        D.pose("sphere", x, y, (1.0, 0.34, 0.26), (0.13, 0.12, 0.12), cap=c, solide=False, nom="chien")
        k = math.radians(c)
        D.pose("sphere", x + 0.55 * math.cos(k), y + 0.55 * math.sin(k), (0.35, 0.2, 0.2), (0.13, 0.12, 0.12), cap=c, solide=False, nom="chien")
        for s in (0.3, -0.3):
            D.poutre((x + s * math.cos(k), y + s * math.sin(k), D.r.sol(x, y) + 0.1), (x + s * math.cos(k) - 0.55 * math.sin(k), y + s * math.sin(k) + 0.55 * math.cos(k), D.r.sol(x, y) + 0.06), 0.07,
                     (0.13, 0.12, 0.12), nom="chien")


def pas(D, L, ecart=0.7, couleur=(0.36, 0.4, 0.47), larg=0.14):
    """Des empreintes le long d'une ligne : ovales sombres posés sur la neige."""
    k = 0
    for a, b in zip(L, L[1:]):
        n = max(1, int(math.dist(a, b) / ecart))
        ux, uy = (b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b)
        for i in range(n):
            k += 1
            s = larg if k % 2 else -larg
            D.pose("sphere", a[0] + ux * i * ecart - uy * s, a[1] + uy * i * ecart + ux * s, (0.31, 0.13, 0.05), couleur, haut=-0.02, cap=math.degrees(math.atan2(uy, ux)), solide=False, nom="trace")


def fumee(D, x, y, h):
    z = D.r.sol(x, y)
    for k in range(9):
        t = k / 8
        D.pose("sphere", x + 3.5 * t * t, y + 1.2 * t, (0.5 + 2.6 * t, 0.5 + 2.4 * t, h / 6), FUMEE, z=z + 1.0 + h * t * 0.85, solide=False, nom="fumee")


def rive(D):
    # halte de la glacière : quai et remise
    D.pose("cube", -600, 3694.6, (30, 3, 0.9), BOIS, z=860.9, nom="halte")
    z = 860.9
    for x, y, dx, dy in ((-600, 3692.8, 14, 0.25), (-600, 3685.0, 14, 0.25), (-607, 3689, 0.25, 8), (-593, 3689, 0.25, 8)):
        D.pose("cube", x, y, (dx, dy, 4.0), (0.12, 0.075, 0.045), z=z, nom="halte")
    for s in (-1, 1):
        D.pose("cube", -600, 3688.9 + s * 2.2, (15, 4.9, 0.15), NEIGE, z=z + 4.35, roulis=s * 20, nom="halte")
    # une piste vieille à la sortie de la cour, les bottes du creux, trois traces et deux patins du piège 8 à la glace
    pas(D, [(-1031, 3673), (-1024, 3669)], 0.45, larg=0.05)
    pas(D, [(-1279, 3750), (-1281, 3768)], 0.75)
    L = [(-540, 3701.2), (-520, 3703.6), (-435, 3720.6), (-380, 3741), (-333, 3759), (-287, 3772), (-200, 3796)]
    for e in (-0.8, 0.0, 0.7):
        pas(D, [(x, y + e) for x, y in L], 0.78)
    for a, b in zip(L, L[1:]):
        n = int(math.dist(a, b) / 4)
        for i in range(n):
            p, q = [(a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n) for t in (i, i + 1)]
            for e in (-0.35, 0.35):
                D.poutre((p[0], p[1] - 1.5 + e, D.r.sol(p[0], p[1] - 1.5) + 0.005), (q[0], q[1] - 1.5 + e, D.r.sol(q[0], q[1] - 1.5) + 0.005), 0.05, (0.36, 0.4, 0.47), forme="cube", nom="trace")
    # la scie à glace : découpe d'eau noire et blocs dressés
    D.pose("cylindre", 78, 3871, (24, 24, 0.06), (0.004, 0.007, 0.012), z=GLACE - 0.02, solide=False, nom="scie")
    alea = random.Random(7)
    for k in range(26):
        a = alea.uniform(0, 2 * math.pi)
        d = alea.uniform(12.6, 16)
        if -0.9 < (a - math.pi) < 0.6:
            d += 6
        D.pose("cube", 78 + d * math.cos(a), 3871 + d * math.sin(a), (alea.uniform(0.8, 1.6), alea.uniform(0.5, 0.9), alea.uniform(0.6, 2.2)), (0.35, 0.5, 0.58), z=GLACE - 0.1,
               cap=alea.uniform(0, 360), tangage=alea.uniform(-9, 9), nom="scie")
    # la cabane de l'autre rive, et sa fumée
    zc = 846.0
    D.pose("cube", 240, 4000, (6, 5, 2.6), BOIS, z=zc, nom="cabane")
    for s in (-1, 1):
        D.pose("cube", 240, 4000 + s * 1.5, (6.8, 3.5, 0.14), NEIGE, z=zc + 2.95, roulis=s * 28, nom="cabane")
    fumee(D, 241.5, 4000, 30)


def forets(D):
    alea = random.Random(1926)
    essais = 0
    n = 0
    while n < 520 and essais < 40000:
        essais += 1
        x, y = alea.uniform(-1480, 480), alea.uniform(3520, 4000) if alea.random() < 0.85 else alea.uniform(4000, 4480)
        i, j = int(y - D.r.y0), int(x - D.r.x0)
        if D.r.lac[i, j] or D.r.chemin[i, j] < 3.5 or D.r.pente(x, y) > 0.75 or D.r.z(x, y) < 842:
            continue
        # clairsemés près de la ligne, serrés au-dessus ; rien entre l'avancée et la glace
        if D.r.chemin[i, j] < 14 and alea.random() < 0.6 or (-420 < x < -100 and 3735 < y < 3800):
            continue
        D.pose("mesh:SM_mt_" + alea.choice(("sapin_a", "sapin_b", "sapin_c", "pin", "jeune_sapin")), x, y, [alea.uniform(0.6, 0.95)] * 3, VERT, haut=-0.15, cap=alea.uniform(0, 360), nom="arbre")
        n += 1
    for _ in range(160):
        x, y = alea.uniform(-1420, 300), alea.uniform(3600, 3830)
        i, j = int(y - D.r.y0), int(x - D.r.x0)
        if D.r.lac[i, j] or not 2.5 < D.r.chemin[i, j] < 40 or D.r.pente(x, y) > 0.9:
            continue
        D.pose("mesh:SM_mt_roc_" + alea.choice("abc"), x, y, [alea.uniform(0.5, 1.3)] * 3, PIERRE, haut=-0.2, cap=alea.uniform(0, 360), nom="roc")


def principal():
    partie = json.loads((RACINE / "unreal/VieuxCarre/Data/histoire/partie.json").read_text(encoding="utf-8"))
    r = Relief(partie)
    for nom, L in (("ligne", LIGNE), ("retour", RETOUR), ("descente", DESCENTE)):
        pire = max(math.degrees(math.atan(abs(b[2] - a[2]) / math.dist(a[:2], b[:2]))) for a, b in zip(L, L[1:]))
        print("%-9s pente la plus forte %.1f°" % (nom, pire))
    for nom in ("place_hache", "piste_1", "bosse", "creux", "bottes", "lisiere", "place_toby", "halte", "piege_9", "avancee", "reprise", "traineau_depart", "blocs", "cabane"):
        x, y = partie["points"][nom]
        print("  %-16s %.2f" % (nom, r.sol(x, y)))
    tuiles = [r.tuile("fin_%d_%d" % (k, 0 if y == 3500 else 1), x, y, 250, 1) for k, (x, y) in enumerate(FIN)]
    tuiles += [r.tuile(nom, x, y, 500, 2) for nom, (x, y) in GROS.items()]
    # la glace, en cellules de 5 m, débordant d'une cellule sous la rive
    from scipy.ndimage import binary_dilation
    L = binary_dilation(r.lac[::5, ::5], iterations=2)
    np.savez_compressed(SORTIE / "glace.npz", cellules=L[:-1, :-1], pas=5.0, xy=(r.x0, r.y0), z=GLACE)
    D = Decor(r)
    refuge(D), cour(D), ligne(D, partie), rive(D), forets(D)
    # hauteurs de tous les points du récit, pour les essais
    (SORTIE / "decor.json").write_text(json.dumps({"repere": partie["repere"], "tuiles": tuiles, "glace": GLACE, "objets": D.l}, ensure_ascii=False), encoding="utf-8")
    print(len(tuiles), "tuiles,", len(D.l), "objets")
    subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P", __file__], check=True, stdout=subprocess.DEVNULL)
    print("fbx :", len(list((SORTIE / "fbx").glob("*.fbx"))))


def blender():
    sys.path[:0] = [str(RACINE / "tools")]
    import socle_maillages as M
    d = json.loads((SORTIE / "decor.json").read_text(encoding="utf-8"))
    for t in d["tuiles"]:
        M.vider()
        M.terrain(SORTIE / "tuiles" / t["nom"], 4.0, SORTIE / "fbx" / ("SM_p2_%s.fbx" % t["nom"]), "SM_p2_" + t["nom"])
    M.vider()
    g = np.load(SORTIE / "glace.npz")
    i, j = np.nonzero(g["cellules"])
    n = g["cellules"].shape[1] + 1
    F = np.column_stack([i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j])
    utiles, F = np.unique(F, return_inverse=True)
    pas_ = float(g["pas"])
    V = np.column_stack([(utiles % n) * pas_, (utiles // n) * pas_, np.zeros(len(utiles))])
    ob = M.objet("SM_p2_glace", V, F.reshape(-1, 4), [M.matiere("socle_eau_gele", (0.4, 0.5, 0.6))])
    ob.data.uv_layers.new(name="UV0").data.foreach_set("uv", np.asarray(V[F.ravel(), :2] / 10.0, np.float32).ravel())
    M.exporter([ob], SORTIE / "fbx/SM_p2_glace.fbx")


if __name__ == "__main__":
    if "bpy" in sys.modules or Path(sys.argv[0]).name.lower().startswith("blender"):
        blender()
    else:
        SORTIE.mkdir(parents=True, exist_ok=True)
        principal()
