"""Plan de la route du fleuve (Python ordinaire, graine fixe) : relief, route, champs de canne, allée de chênes, lieux, vie.

    python tools/fleuve_plan.py --sortie <dossier>   # calé sur la grande carte (out/carte/) : fleuve.json, terrain.npz, calage.npz, grille.bin
    python tools/fleuve_plan.py --ancien             # le plan à part, comme avant : out/fleuve/plan et unreal/VieuxCarre/Data/fleuve

Repère : mètres, x vers l'est, y vers le fleuve, z vers le haut (Unreal : y retourné, voir VCFleuve). La route longe la digue.
Calé sur la carte (« Raccords », docs/STRUCTURE.md), le plan est posé cap 180° : la rive est celle de son Mississippi, le sol part
de ses hauteurs (altitudes de la carte, eau à 0), et ce qui est posé suit ; voir tools/fleuve_carte.py.
Sans --sortie, le plan calé va dans out/fleuve/carte : rien n'est écrit dans Data/ sans le demander.
Lieux et personnes inventés. Refaire les poses ne demande ni compilation ni import (voir docs/FLEUVE.md)."""
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

import fleuve_carte as FC

RACINE = Path(__file__).resolve().parents[1]
SORTIE = RACINE / "out" / "fleuve" / "plan"
DATA = RACINE / "unreal" / "VieuxCarre" / "Data" / "fleuve"

T0 = time.time()
X0, X1, Y0, Y1 = -1300.0, 1300.0, -520.0, 760.0
EAU = -0.45
HAUT_DIGUE = 5.5
FOND = (-430.0, -470.0)                            # l'arrière-marais commence, puis est au plus bas
CAL = None                                         # fleuve_carte.Calage ; None : le plan à part


# ------------------------------------------------------------------ lignes maîtresses
def route_a_part(x):
    return 34.0 + 7.0 * np.sin(x / 260.0) + 4.0 * np.sin(x / 97.0 + 1.3)


def route(x):
    return route_a_part(x) if CAL is None else CAL.ligne("route", x)


def digue(x):
    if CAL is None:
        return route(x) + 40.0
    return route(x) + 40.0 * CAL.biais(x)


def rive(x):
    if CAL is None:
        return digue(x) + 62.0 + 7.0 * np.sin(x / 140.0 + .4) + 3.0 * np.sin(x / 47.0)
    return CAL.ligne("rive", x)


def biais(x):
    """Écart en y qui vaut un mètre en travers de la route (1 dans le plan à part, dont la route est presque droite)."""
    return 1.0 if CAL is None else CAL.biais(x)


def bk(x):
    return 1.0 if CAL is None else float(CAL.biais(x))


# ------------------------------------------------------------------ composition : ce qui suit la route, ou un lieu entier
def depl(x, y):
    """Ordonnée calée d'un point du plan à part : chaque lieu se déplace d'un bloc, le reste suit la route."""
    if CAL is None:
        return y
    if abs(x) <= 215 and -445 < y < -150:
        x = 0.0                                                      # l'habitation, son parc et les cases
    elif 430 <= x <= 600 and -180 < y < -20:
        x = 520.0                                                    # la sucrerie
    return float(max(-505.0, y + float(route(x)) - float(route_a_part(x))))


def lisse(a, b, v):
    t = np.clip((v - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# emplacements (x, y, demi-largeur, demi-profondeur) aplanis : lieux bâtis
def sites():
    r = lambda x: float(route(x))
    return dict(
        magasin=(-930.0, r(-930) - 24.0, 26.0, 16.0),
        maison=(0.0, -228.0, 58.0, 42.0),
        cases=(128.0, -292.0, 62.0, 26.0),
        sucrerie=(520.0, -96.0, 40.0, 30.0),
        cimetiere=(935.0, r(935) - 48.0, 18.0, 16.0),
    )


S = sites()
HAUTS = {}                                          # hauteur de la terrasse de chaque lieu (plan calé)

# champs de canne : x0, x1, y_bas ; le haut suit la route
CHAMPS = [(-1195, -985, -205, "haute"), (-862, -560, -285, "haute"), (-545, -215, -300, "haute"), (-545, -215, -400, "jeune"),
          (212, 462, -215, "haute"), (232, 455, -330, "jeune"), (588, 905, -260, "haute"), (962, 1195, -215, "haute"), (-190, 195, -420, "haute"),
          (-1195, -900, -350, "chaume")]
CHAMPS_A_PART = list(CHAMPS)
# entrée de champ (x, demi-largeur) : ni clôture ni fossé côté canne, les rangs labourés viennent jusqu'au bord de la route
ENTREES = [(256.0, 8.0)]


# ------------------------------------------------------------------ plan calé : lisière, canal, bords des champs, chemins de desserte
def chemin_lisiere(x):
    """Le chemin qui longe l'arrière-marais et relie toutes les dessertes."""
    return -441.0 + 7.0 * np.sin(np.asarray(x, float) / 170.0 + 1.0) + 4.0 * np.sin(np.asarray(x, float) / 61.0)


def canal(x):
    return chemin_lisiere(x) - 11.0 - 2.5 * np.sin(np.asarray(x, float) / 47.0 + 2.0)


def bord_foret(x):
    """Où s'arrête la forêt de cyprès : entre 462 et 500 m au sud, jamais en ligne droite."""
    x = np.asarray(x, float)
    b = bruit(x, x * 0.0, 110.0, 31) * .95 + bruit(x, x * 0.0, 37.0, 33) * .55
    return np.minimum(canal(x) - 5.0, -482.0 + 30.0 * np.clip(b, -1, 1))


def densite(x):
    """Boisement de l'arrière-marais le long de x : 0 dans une trouée, 1 en forêt serrée (le sol ne s'y creuse que sous les arbres)."""
    return lisse(-.4, 0.0, bruit(np.asarray(x, float), np.asarray(x, float) * 0.0, 63.0, 37))


def bords_champ(i, X, Y):
    """Retraits irréguliers des bords ouest, est et sud du champ i (m)."""
    jl = 1.0 + 8.0 * np.clip(.5 + .8 * bruit(Y, Y * 0.0 + 7.0 * i, 37.0, 41), 0, 1) + 1.2 * bruit(Y, Y * 0.0, 7.0, 42)
    jr = 1.0 + 8.0 * np.clip(.5 + .8 * bruit(Y, Y * 0.0 + 7.0 * i, 31.0, 43), 0, 1) + 1.2 * bruit(Y, Y * 0.0, 6.0, 44)
    jb = 2.0 + 13.0 * np.clip(.5 + .8 * bruit(X, X * 0.0 + 7.0 * i, 53.0, 45), 0, 1) + 1.5 * bruit(X, X * 0.0, 9.0, 46)
    x0, x1, y_bas = CHAMPS[i][:3]                                        # les coins du fond s'arrondissent
    jb = jb + 16.0 * lisse(38.0, 0.0, np.minimum(X - x0, x1 - X)) ** 2
    plus = 9.0 * lisse(32.0, 0.0, Y - y_bas) ** 2
    jl, jr = jl + plus, jr + plus
    return jl, jr, jb


def dessertes():
    """Les chemins du plan calé : dessertes reliées entre elles, sorties vers les sentiers de la carte, descentes de la digue."""
    r = lambda x: float(route(x))
    Y = depl
    yc = lambda x: float(chemin_lisiere(x))
    d = lambda x: float(digue(x))
    L = [([(x, yc(x)) for x in np.arange(-1285.0, 1145.0, 33.0)] + [(1144.0, yc(1144.0))], 1.6)]
    for x, xp, yp in ((-548.0, -552.0, -300.0), (-872.0, -874.0, -285.0), (912.0, 912.0, -262.0), (-206.0, -206.0, -330.0)):
        L.append(([(x, r(x) - 3 * bk(x)), (xp, Y(xp, yp)), (xp + 3.0, yc(xp + 3.0))], 1.6))
    # sous chaque bloc de champs, d'une desserte à l'autre
    for a, b in ((-1262.0, -873.0), (-873.0, -551.0), (-551.0, -206.0), (204.0, 505.0), (560.0, 912.0), (912.0, 1147.0)):
        bas = [c[2] for c in CHAMPS if c[0] < b - 20 and c[1] > a + 20]
        if bas and min(bas) - 6.0 > yc((a + b) / 2) + 16.0:
            y = min(bas) - 3.0
            xs_ = np.linspace(a, b, 9)
            L.append(([(float(x), float(y + 3.0 * np.sin(x / 57.0) * min(1.0, min(x - a, b - x) / 30.0))) for x in xs_], 1.4))
    # les sentiers de la carte arrivent au bord sud du quartier : chacun rejoint la lisière (le plus à l'est est la bretelle)
    for x in (-1014.0, -804.0, -356.0):
        L.append(([(x, -523.0), (x + 6.0, -488.0), (x - 2.0, yc(x - 2.0))], 1.2))
    L += [([(912.0, Y(912, -262.0)), (850.0, -330.0), (790.0, -378.0), (760.0, yc(760.0)), (737.0, -490.0), (735.0, -523.0)], 1.7),     # la sucrerie de la carte
          ([(-640.0, -523.0), (-648.0, -475.0), (-655.0, yc(-655.0)), (-670.0, -340.0), (-684.0, r(-684) - 30), (-684.0, r(-684) - 3 * bk(-684))], 1.2),     # le sentier du bac
          ([(-684.0, r(-684) - 3 * bk(-684)), (-684.0, d(-684)), (-684.0, float(rive(-684)) - 2)], 1.8),                                  # l'embarcadère du bac
          ([(FC.X_FIN - 6, r(FC.X_FIN - 6)), (1157.0, -285.0), (1149.0, -370.0), (1144.0, yc(1144.0))], 2.2),                             # le bout est rejoint la lisière
          # descentes de la digue à ses deux bouts
          ([(1035.0, d(1035)), (1062.0, d(1062) - 13.0), (1098.0, r(1098) + 3 * bk(1098))], 1.3),
          ([(-1180.0, d(-1180)), (-1208.0, d(-1208) - 14.0), (-1240.0, r(-1240) + 3 * bk(-1240))], 1.3),
          ([(-1299.0, 29.0), (-1272.0, r(-1272) - 3 * bk(-1272))], 1.7),                               # le chemin de la carte qui arrive à l'ouest
          ([(-1004.0, -523.0), (-1012.0, -497.0)], 1.0)]
    if len(CAL.nord) > 1:                                                                             # et celui de la rive d'en face
        L.append(([(float(x), float(y)) for x, y in CAL.nord], 1.7))
    return L


def chemins():
    """Allées et chemins de terre : listes de points (x, y) et demi-largeur."""
    r = lambda x: float(route(x))
    Y = depl
    L = [([(0.0, r(0) - 3 * bk(0)), (0.0, Y(0, -205.0))], 2.4),                                     # allée des chênes
         ([(-930.0, r(-930) - 3 * bk(-930)), (-930.0, r(-930) - 14 * bk(-930))], 9.0),              # aire du magasin
         ([(x, Y(x, y)) for x, y in ((20.0, -205.0), (60.0, -262.0), (96.0, -276.0), (178.0, -276.0))], 1.8),  # vers les cases
         ([(505.0, r(505) - 3 * bk(505)), (503.0, Y(503, -40.0)), (516.0, Y(516, -74.0))], 2.6),    # sucrerie
         ([(935.0, r(935) - 3 * bk(935)), (935.0, r(935) - 59 * bk(935))], 1.5),                    # cimetière
         ([(-548.0, r(-548) - 3 * bk(-548)), (-552.0, Y(-552, -300.0))], 1.7),
         ([(912.0, r(912) - 3 * bk(912)), (912.0, Y(912, -262.0))], 1.6),
         ([(-872.0, r(-872) - 3 * bk(-872)), (-874.0, Y(-874, -285.0))], 1.6),
         ([(-206.0, r(-206) - 3 * bk(-206)), (-206.0, Y(-206, -420.0))], 1.5),
         ([(780.0, r(780) + 3 * bk(780)), (770.0, float(digue(770)) - 4), (780.0, float(digue(780)) + 22), (782.0, float(rive(782)) - 3)], 1.3),     # ponton
         ([(-60.0, r(-60) + 3 * bk(-60)), (-42.0, float(digue(-42)))], 1.0),                        # montée sur la digue face à l'allée
         ([(x, Y(x, y)) for x, y in ((-55.0, -232.0), (-90.0, -238.0), (-206.0, -240.0))], 1.4)]
    if CAL is None:
        L.insert(6, ([(222.0, r(222) - 3), (222.0, -330.0)], 1.7))
        return L
    # calé : les quatre chemins de ferme sont refaits avec les dessertes ; la bretelle remplace celui de x = 222
    return L[:5] + L[9:] + [(bretelle(), 3.2)] + dessertes()


def bretelle():
    """Les points de la bretelle dans l'emprise, de la route de la digue au bord."""
    B = CAL.bretelle
    fin = int(np.argmax(B[:, 1] < FC.EMPRISE[1] - 4)) or len(B)
    return [(float(x), float(y)) for x, y in B[:fin, :2]]


def passages_route():
    """Abscisses des deux passages (ville à l'ouest, piste du bayou à l'est)."""
    return -1178, 1178 if CAL is None else 1128


# ------------------------------------------------------------------ calage sur la grande carte
def adapter(dossier):
    """Cale le plan sur la carte d'après dossier/calage.npz (fleuve_carte.calculer)."""
    global CAL, EAU, FOND, S, CHAMPS
    CAL = FC.Calage(dossier)
    EAU = 0.0                                                       # le Mississippi de la carte
    FOND = (-462.0, -478.0)                                         # l'arrière-marais, resserré au bord du quartier
    cy = sites()
    S = {}
    for n, (x, y, hx, hy) in cy.items():
        y2 = y if n in ("magasin", "cimetiere") else depl(x, y)
        S[n] = (x, y2, hx, hy)
        gx, gy = np.meshgrid(np.linspace(x - hx, x + hx, 25), np.linspace(y2 - hy, y2 + hy, 25))
        HAUTS[n] = float(CAL.sol(gx, gy).mean())
    HAUTS["ponton"] = .55
    CHAMPS = [(x0, x1, max(-424.0, y + float(route((x0 + x1) / 2) - route_a_part((x0 + x1) / 2))), g) for x0, x1, y, g in CHAMPS_A_PART]


def dist_ligne(X, Y, pts, val, marge):
    """Distance à une ligne brisée et valeur portée par son point le plus proche ; loin : 1e9."""
    d, v = np.full(X.shape, 1e9), np.zeros(X.shape)
    lo, hi = pts.min(0) - marge, pts.max(0) + marge
    if X.max() < lo[0] or X.min() > hi[0] or Y.max() < lo[1] or Y.min() > hi[1]:
        return d, v
    for (ax, ay), (bx, by), za, zb in zip(pts[:-1], pts[1:], val[:-1], val[1:]):
        dx, dy = bx - ax, by - ay
        t = np.clip(((X - ax) * dx + (Y - ay) * dy) / (dx * dx + dy * dy + 1e-9), 0, 1)
        q = np.hypot(X - ax - t * dx, Y - ay - t * dy)
        plus = q < d
        d = np.where(plus, q, d)
        v = np.where(plus, za + (zb - za) * t, v)
    return d, v


def assise(X, Y):
    """Le niveau dont partent les détails : le terrain de la carte, terrassé pour les lieux, la route et la bretelle."""
    X, Y = np.asarray(X, float), np.asarray(Y, float)
    X, Y = np.broadcast_arrays(X, Y)
    B = CAL.adouci(X, Y)
    for n, (cx, cy, hx, hy) in S.items():
        f = lisse(hx + 26, hx, np.abs(X - cx)) * lisse(hy + 26, hy, np.abs(Y - cy))
        B = B * (1 - f) + f * HAUTS[n]
    # la terre du ponton reste basse, au ras de l'eau
    py = float(rive(782))
    f = lisse(14.0, 6.0, np.abs(X - 782)) * lisse(py - 26, py - 14, Y) * lisse(py + 8, py, Y)
    B = B * (1 - f) + f * np.minimum(B, HAUTS["ponton"])
    # plate-forme de la route : à niveau en travers
    d = np.abs(Y - route(X)) / biais(X)
    w = lisse(17.0, 10.0, d) * lisse(FC.X_FIN + 14, FC.X_FIN, X)
    B = B * (1 - w) + w * CAL.ligne("zr", X)
    q = CAL.bretelle
    d, z = dist_ligne(X, Y, q[:, :2], q[:, 2], 16.0)
    w = lisse(12.0, 5.0, d) * lisse(8.0, 14.0, np.abs(Y - route(X)) / biais(X))
    return B * (1 - w) + w * z


def niveau_fosse(x, y):
    """Niveau de l'eau des fossés et des mares : 45 cm sous le sol d'alentour (dans le plan à part, celui du fleuve)."""
    return EAU if CAL is None else float(assise(x, y)) - .45


def seg_dist(X, Y, pts, marge=8.0):
    """Distance à une ligne brisée ; au-delà de la marge autour de son emprise, 1e9 (inutile de calculer)."""
    d = np.full(X.shape, 1e9)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    if X.ndim == 0:
        if X < min(xs) - marge or X > max(xs) + marge or Y < min(ys) - marge or Y > max(ys) + marge:
            return d
    elif X.max() < min(xs) - marge or X.min() > max(xs) + marge or Y.max() < min(ys) - marge or Y.min() > max(ys) + marge:
        return d
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy + 1e-9
        t = np.clip(((X - ax) * dx + (Y - ay) * dy) / L2, 0, 1)
        d = np.minimum(d, np.hypot(X - ax - t * dx, Y - ay - t * dy))
    return d


def bruit(X, Y, pas, graine):
    """Bruit de valeur lissé, -1 à 1."""
    r = np.random.default_rng(graine)
    T = r.uniform(-1, 1, (256, 256))
    u, v = X / pas, Y / pas
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - i, v - j
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    a, b = T[i % 256, j % 256], T[(i + 1) % 256, j % 256]
    c, d = T[i % 256, (j + 1) % 256], T[(i + 1) % 256, (j + 1) % 256]
    return (a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv


def relief(X, Y):
    """Hauteur du sol et masques (champ labouré, terre battue, boue)."""
    X, Y = np.asarray(X, float), np.asarray(Y, float)
    yr, yd, ys = route(X), digue(X), rive(X)
    k = biais(X)
    ici = 1.0 if CAL is None else lisse(FC.X_FIN + 8, FC.X_FIN - 4, X)        # la route, ses fossés : jusqu'à son bout
    Z = .10 * bruit(X, Y, 23.0, 1) + .05 * bruit(X, Y, 6.0, 2)
    champ, terre, boue = np.zeros(X.shape), np.zeros(X.shape), np.zeros(X.shape)
    # champs : sillons nord-sud (billons de canne)
    for i, (x0, x1, y_bas, genre) in enumerate(CHAMPS):
        jl, jr, jb = (0.0, 0.0, 0.0) if CAL is None else bords_champ(i, X, Y)
        dedans = lisse(0, 3, X - x0 - jl) * lisse(0, 3, x1 - jr - X) * lisse(0, 3, Y - y_bas - jb) * lisse(0, 3, (yr - 13.0 * k) - Y)
        champ = np.maximum(champ, dedans)
    Z = Z * (1 - champ)                                              # les billons sont des maillages posés rang par rang (fv_billon)
    # arrière-marais au sud
    if CAL is None:
        fond = lisse(FOND[0], FOND[1], Y)
        Z = Z * (1 - fond) + fond * (-.75 + .35 * bruit(X, Y, 31.0, 5))
        boue = np.maximum(boue, lisse(FOND[0] + 15.0, FOND[0] - 15.0, Y))
    else:                                                            # creux et buttes sous la forêt : de la vase dans les creux seulement
        oree = bord_foret(X)
        fond = lisse(oree + 14.0, oree - 8.0, Y)
        d_ = densite(X)
        fond = fond * lisse(9.0, 20.0, seg_dist(X, Y, bretelle()))       # pas de mare au bord de la bretelle
        Z = Z * (1 - fond) + fond * (-.08 - .24 * d_ + (.2 + .26 * d_) * bruit(X, Y, 31.0, 5) + .14 * d_ * bruit(X, Y, 9.0, 21))
        boue = np.maximum(boue, .8 * fond * lisse(-.38, -.68, Z))       # la vase au fond des creux seulement : ailleurs, l'herbe
    # lieux aplanis
    for cx, cy, hx, hy in S.values():
        f = lisse(hx + 14, hx, np.abs(X - cx)) * lisse(hy + 14, hy, np.abs(Y - cy))
        Z = Z * (1 - f) + f * (.03 * bruit(X, Y, 5.0, 3))
        champ = champ * (1 - f)
    # la pelouse de l'allée est roulée : sans bosses sous le soleil rasant
    bas = depl(0.0, -196.0)
    pel = lisse(32.0, 24.0, np.abs(X)) * lisse(bas, bas + 12.0, Y) * lisse(10.0, 16.0, yr - Y)
    Z = Z * (1 - .8 * pel)
    champ = champ * (1 - pel)
    # route et fossés
    d = np.abs(Y - yr) / k
    plat = lisse(7.5, 5.2, d) * ici
    Z = Z * (1 - plat) + plat * (.14 - .012 * np.minimum(d, 4.0))
    terre = np.maximum(terre, lisse(5.6, 4.4, d) * lisse(3.2, 3.6, d) * ici)
    ond = .45 * bruit(X, Y, 5.5, 13) + .2 * bruit(X, Y, 1.9, 17)          # les berges des fossés ne sont pas tirées au cordeau
    fosse = np.maximum(lisse(2.0 + ond, .4, np.abs(Y - (yr - 9.0 * k) - ond * .6) / k), lisse(2.0 + ond, .4, np.abs(Y - (yr + 9.0 * k) + ond * .6) / k)) * ici
    champ *= 1 - lisse(12.6, 11.4, d) * ici
    bord = np.zeros(X.shape, bool)
    for x0, x1, y_bas, genre in CHAMPS:
        bord |= (X > x0) & (X < x1) & (Y > y_bas) & (Y < yr)
    terre = np.maximum(terre, lisse(10.0, 10.6, d) * lisse(13.8, 12.8, d) * bord * ici)   # fourrière de terre nue entre fossé et canne
    # chemins (ils enjambent les fossés)
    for pts, l in chemins():
        dc = seg_dist(X, Y, pts)
        f = lisse(l + 1.6, l, dc)
        terre = np.maximum(terre, lisse(l + .5, l - .4, dc))
        fosse = fosse * (1 - f)
        champ = champ * (1 - lisse(l + 3.0, l + 1.2, dc))
        sol_plat = np.where(Z > -.2, Z, .02)
        Z = Z * (1 - f * .9) + f * .9 * np.where(Z < 0, .02, sol_plat * .3)
    for xe, l in ENTREES:                                            # entrée de champ : fossé comblé, terre de labour à nu jusqu'à l'accotement
        f = lisse(l + 1.5, l, np.abs(X - xe)) * (Y < yr)
        fosse = fosse * (1 - f)
        lab = f * lisse(5.6, 6.6, d) * lisse(14.0, 12.6, d)
        champ = np.maximum(champ, lab)
        terre = terre * (1 - lab)
        Z = Z * (1 - f * lisse(5.2, 6.2, d) * lisse(14.0, 12.6, d))
    if CAL is not None:                                              # le canal de la lisière, comblé au droit des chemins
        eau_c = lisse(3.0, .9, np.abs(Y - canal(X) - .5 * bruit(X, Y, 6.0, 23))) * lisse(1150.0, 1130.0, X)
        for pts, l in chemins():
            eau_c = eau_c * (1 - lisse(l + 1.8, l + .2, seg_dist(X, Y, pts)))
        fosse = np.maximum(fosse, eau_c)
    Z = Z - .85 * fosse
    boue = np.maximum(boue, fosse * .9)
    if CAL is not None:
        B = assise(X, Y)
    # digue : crête de 5 m, talus à 1 pour 3
    dd = np.abs(Y - yd) / (1.0 if CAL is None else CAL.biais(X))
    p = np.clip((19.5 - dd) / 16.5, 0, 1)
    p = np.where(p > .93, .93 + (p - .93) * .45, p)                  # arête adoucie
    pied = 0.0
    if CAL is not None:                                              # elle s'abaisse aux deux bouts, sous la carte qui n'en a pas
        p = p * lisse(X0 + 4, X0 + 90, X) * lisse(1215.0, 1085.0, X)
        pied = CAL.ligne("zd", X) - B
    Z = np.where(p > 0, np.maximum(Z, pied + p * HAUT_DIGUE + .05 * bruit(X, Y, 4.0, 7)), Z)
    terre = np.maximum(terre, lisse(1.5, .7, dd) * .85 * (1.0 if CAL is None else lisse(.25, .6, p)))     # le chemin de crête finit avec la digue
    champ = np.where(p > 0, 0, champ)
    boue = np.where(p > .05, 0, boue)
    # batture, rive, lit du fleuve, rive d'en face
    bat = lisse(yd + 19.0, yd + 24.0, Y) if CAL is None else lisse(yd + 19.0 * k, yd + 24.0 * k, Y)
    Z = Z * (1 - bat) + bat * (.05 + .18 * bruit(X, Y, 9.0, 9))
    boue = np.maximum(boue, lisse(ys - 16.0, ys - 3.0, Y))
    if CAL is None:
        lit = lisse(ys - 6.0, ys + 5.0, Y)
        Z = Z * (1 - lit) + lit * -4.5
        autre = lisse(ys + 488.0, ys + 505.0, Y)
        Z = Z * (1 - autre) + autre * (.7 + .25 * bruit(X, Y, 25.0, 11))
        pa = np.clip((22.0 - np.abs(Y - (ys + 560.0))) / 17.0, 0, 1)
        Z = np.maximum(Z, pa * 5.0 - (1 - autre) * 9.0)
    if CAL is not None:                                             # la berge d'en face : de la vase au ras de l'eau seulement
        loin = lisse(ys + 100.0, ys + 140.0, Y)
        boue = boue * (1 - loin) + loin * lisse(.04, .35, CAL.mouille(X, Y))
        if len(CAL.nord) > 1:
            terre = np.maximum(terre, lisse(2.2, 1.3, seg_dist(X, Y, CAL.nord)) * (Y > ys + 60.0))
    terre = np.where(bat > .5, terre * (Y < ys - 4), terre)
    for pts, l in chemins():                                        # le chemin du ponton continue sur la batture
        dc = seg_dist(X, Y, pts)
        terre = np.maximum(terre, lisse(l + .5, l - .4, dc) * (Y < ys - 2))
    if CAL is not None:
        Z = caler(X, Y, B + Z)
    return Z, champ, terre, boue


def caler(X, Y, Z):
    """Le sol du quartier rejoint la carte : sous l'eau, c'est le sien ; au bord du quartier, hauteurs et pentes sont les siennes."""
    C, M = CAL.sol(X, Y), CAL.mouille(X, Y)
    a = lisse(.42, .62, M)
    Z = np.where((M < .45) & (Y > rive(X) - 60.0), np.maximum(Z, .04 + .14 * lisse(.45, .15, M)), Z)        # la berge ne trempe pas
    Z = Z * (1 - a) + a * np.minimum(CAL.adouci(X, Y), -.3)
    x0, y0, x1, y1 = FC.EMPRISE
    bord = np.minimum(np.minimum(X - x0, x1 - X), np.minimum(Y - y0, y1 - Y))
    f = lisse(0.0, 26.0, bord)
    return C + (Z - C) * f


def h(x, y):
    return float(relief(np.array([x]), np.array([y]))[0][0])


# ------------------------------------------------------------------ grille
def grille(sortie):
    xs, ys = np.arange(X0, X1 + 1, 1.0), np.arange(Y0, Y1 + 1, 1.0)
    GX, GY = np.meshgrid(xs, ys)
    Z, C, T, B = (np.zeros(GX.shape, np.float32) for _ in range(4))
    pas = 100
    for i in range(0, len(ys), pas):                                  # par bandes : moins de mémoire prise pendant que le reste du PC travaille
        for j in range(0, len(xs), 300):
            q = (slice(i, i + pas), slice(j, j + 300))
            Z[q], C[q], T[q], B[q] = relief(GX[q], GY[q])
        print(f"[fleuve] relief {min(i + pas, len(ys))}/{len(ys)} ({time.time() - T0:.0f} s)", flush=True)
    sortie.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(sortie / "terrain.npz", z=Z.astype(np.float32), champ=C.astype(np.float32), terre=T.astype(np.float32), boue=B.astype(np.float32), x0=X0, y0=Y0)
    if CAL is not None:                       # grille des hauteurs lue par tools/socle_export.py : cm tous les 2 m depuis le coin de l'emprise
        H = Z[::2, ::2]
        with open(sortie / "grille.bin", "wb") as f:
            np.array([H.shape[1], H.shape[0], 200], np.int32).tofile(f)
            np.round(H * 100).astype(np.int16).tofile(f)
    return Z, C, T, B


# ------------------------------------------------------------------ plan calé : la lisière de l'arrière-marais et les bordures des champs
def lisiere_et_champs(add, zz, libre, hors_sites):
    g = np.random.default_rng(5150)

    def arbre(n, px, py, e, dz=-.2):
        if Y0 < py and X0 < px < X1 and libre(px, py, 2.0) and abs(py - float(canal(px))) > 3.0:
            add(n, px, py, zz(px, py) + dz, None, e)

    for x in np.arange(X0, X1, 7.0):
        oree = float(bord_foret(x))
        dense = float(densite(x))                                                             # les trouées
        for _ in range(5):
            if g.random() < .03 + .85 * dense:
                px = x + g.uniform(-3.5, 3.5)
                py = g.uniform(Y0 + 6, oree)
                arbre(f"cypres{g.integers(1, 6)}", px, py, g.uniform(.5, 1.1) * (1.0 if py < oree - 7 else .7), -.25)
        for _ in range(3):
            if g.random() < .3 + .6 * dense:
                px, py = x + g.uniform(-4, 4), oree + g.uniform(-16, 5)
                arbre(f"fe1{g.integers(1, 7)}", px, py, g.uniform(.7, 1.7), -.12)
        if g.random() < .22:                                                                  # saules et roseaux le long du canal
            px = x + g.uniform(-3, 3)
            s_ = 1 if g.random() < .5 else -1
            py = float(canal(px)) + s_ * g.uniform(3.2, 5.0)
            if libre(px, py, 1.5) and s_ < 0:
                add(f"fv_saule{g.integers(2)}", px, py, zz(px, py) - .1, None, g.uniform(.55, .95))
        for _ in range(3):
            px = x + g.uniform(-3.5, 3.5)
            py = float(canal(px)) + g.uniform(1.3, 2.6) * (1 if g.random() < .5 else -1)
            if libre(px, py, .6):
                add(f"roseaux{g.integers(3)}" if g.random() < .75 else f"iris{g.integers(3)}", px, py, zz(px, py) - .05, None, g.uniform(.45, .85))
    # bosquets avancés, là où ni champ ni chemin
    faits, essais = 0, 0
    while faits < 26 and essais < 900:
        essais += 1
        cx, cy = g.uniform(X0 + 40, X1 - 40), g.uniform(-432.0, -372.0)
        pris = any(x0 - 6 < cx < x1 + 6 and cy > y_bas - 4 for x0, x1, y_bas, _ in CHAMPS)
        if pris or not libre(cx, cy, 7.0) or not hors_sites(cx, cy, 14.0):
            continue
        faits += 1
        for _ in range(int(g.integers(7, 16))):
            px, py = cx + g.normal(0, 8.0), cy + g.normal(0, 6.0)
            q = g.random()
            n = f"cypres{g.integers(1, 6)}" if q < .4 else f"fv_saule{g.integers(2)}" if q < .55 else f"fe1{g.integers(1, 7)}" if q < .85 else f"palmetto{g.integers(3)}"
            if not any(x0 < px < x1 and py > y_bas for x0, x1, y_bas, _ in CHAMPS):
                arbre(n, px, py, g.uniform(.45, .9) if n.startswith("cypres") else g.uniform(.7, 1.3), -.12)
    # la bretelle : barbelés et herbes sur les bas-côtés, bosquets à l'arrivée par le sud
    B = np.asarray(bretelle())
    s_ = np.r_[0, np.cumsum(np.hypot(*np.diff(B, axis=0).T))]
    for u in np.arange(16.0, s_[-1] - 1, 3.0):
        p_ = np.array([np.interp(u, s_, B[:, 0]), np.interp(u, s_, B[:, 1])])
        t = np.array([np.interp(u + 2, s_, B[:, 0]), np.interp(u + 2, s_, B[:, 1])]) - p_
        t /= max(np.linalg.norm(t), 1e-6)
        n_ = np.array([-t[1], t[0]])
        for cote in (-1.0, 1.0):
            q = p_ + cote * 6.6 * n_
            if q[1] > -425 and libre(q[0], q[1], 1.9) and hors_sites(q[0], q[1], 3) and abs(q[1] - float(route(q[0]))) > 14 and g.random() > .07:
                add("fv_barbele", q[0], q[1], zz(q[0], q[1]) - .06, math.atan2(t[1], t[0]), 1.0)
            for _ in range(3):
                r_ = p_ + cote * g.uniform(3.5, 5.8) * n_ + g.uniform(-1.5, 1.5) * t
                if g.random() < .55 and abs(r_[1] - float(route(r_[0]))) > 6:
                    add(f"fv_gazon{g.integers(3)}" if g.random() < .65 else "fv_herbe0", r_[0], r_[1], zz(r_[0], r_[1]) - .03, None, g.uniform(.45, .85))
            if p_[1] < -360:                                             # sous les arbres en arrivant
                for _ in range(2):
                    r_ = p_ + cote * g.uniform(8.0, 24.0) * n_ + g.uniform(-2, 2) * t
                    q_ = g.random()
                    nom = f"cypres{g.integers(1, 6)}" if q_ < .45 else f"fv_saule{g.integers(2)}" if q_ < .6 else f"fe1{g.integers(1, 7)}" if q_ < .88 else f"palmetto{g.integers(3)}"
                    if g.random() < .7:
                        arbre(nom, r_[0], r_[1], g.uniform(.55, 1.0) if nom.startswith("cypres") else g.uniform(.8, 1.5))
            elif int(u / 3) % 9 == 4 and g.random() < .5:                # quelques vieux arbres dans les prés
                r_ = p_ + cote * g.uniform(14.0, 20.0) * n_
                if libre(r_[0], r_[1], 7.0) and hors_sites(r_[0], r_[1], 10) and not any(a_ - 8 < r_[0] < b_ + 8 and r_[1] > c_ - 8 for a_, b_, c_, _ in CHAMPS):
                    add(("chene5", "chene6", "chene9")[int(g.integers(3))], r_[0], r_[1], zz(r_[0], r_[1]) - .2, None, g.uniform(.55, .8))
    # bordures enherbées des champs : des touffes dans le retrait et au-delà, en paquets
    for i, (x0, x1, y_bas, _) in enumerate(CHAMPS):
        cotes = [(x0, None, 0, 1.0), (x1, None, 1, -1.0), (None, y_bas, 2, 1.0)]
        for bx, by, k, sens in cotes:
            L = np.arange(x0, x1, .8) if bx is None else np.arange(y_bas, float(route(bx)) - 14.0, .8)
            for s_ in L:
                px, py = (s_, by) if bx is None else (bx, s_)
                j = float(bords_champ(i, np.array(px), np.array(py))[k])
                for _ in range(2):
                    d = g.uniform(-1.8, j)
                    qx, qy = (px + g.uniform(-.4, .4), by + sens * d) if bx is None else (bx + sens * d, py + g.uniform(-.4, .4))
                    if g.random() < .42 and libre(qx, qy, .4) and hors_sites(qx, qy, 1.0) and abs(qy - float(route(qx))) > 13.0 and X0 < qx < X1:
                        q = g.random()
                        add(f"fv_gazon{g.integers(3)}" if q < .5 else f"fv_herbe{g.integers(3)}" if q < .96 else "fv_fleurs0" if q < .99 else f"palmetto{g.integers(3)}",
                            qx, qy, zz(qx, qy) - .03, None, g.uniform(.55, 1.15))


# ------------------------------------------------------------------ poses
def poses(Z, C, T, B):
    g = np.random.default_rng(1928)
    copies, regles, boites, lampes, lieux, maisons = {}, {}, [], [], [], []

    def zz(x, y):
        i, j = min(max(y - Y0, 0), Z.shape[0] - 1.001), min(max(x - X0, 0), Z.shape[1] - 1.001)
        a, b = int(i), int(j)
        u, v = i - a, j - b
        return float((Z[a, b] * (1 - v) + Z[a, b + 1] * v) * (1 - u) + (Z[a + 1, b] * (1 - v) + Z[a + 1, b + 1] * v) * u)

    def val(M, x, y):
        return float(M[int(min(max(y - Y0, 0), M.shape[0] - 1)), int(min(max(x - X0, 0), M.shape[1] - 1))])

    def add(n, x, y, z=None, a=None, e=1.0):
        a = float(g.uniform(0, 6.283)) if a is None else a
        copies.setdefault(n, []).append([round(float(x), 2), round(float(y), 2), round(zz(x, y) if z is None else float(z), 3), round(float(a), 3), round(float(e), 3)])

    def regle(prefixe, **k):
        regles[prefixe] = k

    def boite(cx, cy, cz, hx, hy, hz, a=0.0, t=0.0):
        boites.append([round(float(v), 3) for v in (cx, cy, cz, hx, hy, hz, a, t)])

    def lampe(x, y, z, w, genre="nuit", t=2200, r=14.0):
        lampes.append(dict(p=[round(float(x), 2), round(float(y), 2), round(float(z), 2)], w=w, g=genre, t=t, r=r))

    CH = chemins()
    Y = depl
    cale = CAL is not None
    dw = EAU + .45                                                    # ce qui est à la hauteur du fleuve monte avec lui

    def pose_sol(x, y, rel):
        """Hauteur donnée par rapport au sol (le plan à part est plat à 0 : la valeur telle quelle)."""
        return rel if not cale else zz(x, y) + rel

    def libre(x, y, m=1.0):
        return all(float(seg_dist(np.array(x), np.array(y), pts)) > l + m for pts, l in CH)

    def hors_sites(x, y, m=0.0, sauf=()):
        return all(abs(x - cx) > hx + m or abs(y - cy) > hy + m for n, (cx, cy, hx, hy) in S.items() if n not in sauf)

    yr = lambda x: float(route(x))

    # ---- canne à sucre
    regle("fv_canne", cull=520, col=False, wpo=75, lumen=False)
    regle("fv_chaume", cull=90, col=False, ombre=False, lumen=False)
    regle("fv_billon", cull=230, col=False, lumen=False)
    for x0, x1, y_bas, genre in CHAMPS:
        xs = np.arange(x0 + 1.0, x1 - .5, 1.9)
        xs = np.round((xs - .0) / 1.9) * 1.9                          # sur la crête des billons (cos = 1)
        for x in xs:
            y = y_bas + 1.5
            entree = any(abs(x - xe) < l for xe, l in ENTREES)
            haut = yr(x) - (10.2 if entree else 12.6) * bk(x)
            if genre != "chaume" and hors_sites(x, haut - 3, 6) and libre(x, haut - 3, 1.6) and val(C, x, yr(x) - 15.0 * bk(x)) > .75:          # billons au bord de la route
                if entree:
                    for j in range(3):
                        add(f"fv_billon{int(g.integers(2))}", x, haut - 5.2 + 2.6 * j, pose_sol(x, haut - 5.2 + 2.6 * j, -.0), 0.0, 1.0)
                    add("fv_billon2", x, haut + 2.6, pose_sol(x, haut + 2.6, -.0), 0.0, 1.0)
                    yb = haut - 7.8
                else:
                    add("fv_billon2", x, yr(x) - 11.9 * bk(x), pose_sol(x, yr(x) - 11.9 * bk(x), -.02), 0.0, .9)
                    yb = haut - 2.0
                for j in range(2):
                    add(f"fv_billon{int(g.integers(2))}", x, yb - 2.6 * j, pose_sol(x, yb - 2.6 * j, -.0), 0.0, 1.0)
            while y < haut:
                if val(C, x, y) > .75 and hors_sites(x, y, 6) and libre(x, y, 1.6) and not (genre == "haute" and x0 == -190 and y > Y(0, -300)):
                    if genre == "chaume":
                        add("fv_chaume", x, y, zz(x, y) - .03, math.pi * g.integers(2), g.uniform(.85, 1.15))
                    elif g.random() > .018:
                        n = f"fv_canne{g.integers(3)}" if genre == "haute" else "fv_canne_jeune"
                        add(n, x + g.uniform(-.08, .08), y + g.uniform(-.2, .2), zz(x, y) - .12, math.pi * g.integers(2) + g.uniform(-.07, .07), g.uniform(.86, 1.12))
                y += 2.6

    # ---- allée de chênes (deux rangs qui se rejoignent au-dessus du chemin)
    regle("chene", cull=900, wpo=60)
    regle("fv_chene", cull=900, wpo=70, col=False)
    regle("fv_allee_brique", col=False, ombre=False)
    add("fv_allee_brique", 0.0, 0.0, 0.0, 0.0)
    k = 0
    y = yr(0) - 18.0
    while y > Y(0, -164.0):
        for s in (-1, 1):                                             # chênes verts : les charpentières de +x passent sur le chemin
            x = s * 13.5 + g.uniform(-.5, .5)
            add(f"fv_chene{(k // 2 + 2 * (s > 0)) % 3}", x, y + g.uniform(-.7, .7), zz(x, y) - .1, (0.0 if s < 0 else math.pi) + g.uniform(-.13, .13), g.uniform(.95, 1.08))
            boite(x, y, 1.2, 1.0, 1.0, 1.6)
            k += 1
        y -= 16.0

    def chene(x, y, e=1.0):
        add(f"fv_chene{int(g.integers(3))}", x, y, zz(x, y) - .1, g.uniform(0, 6.28), e * .82)
        boite(x, y, zz(x, y) + 1.6, .9 * e, .9 * e, 1.8)

    for x, y, e in ((-48, Y(-48, -196), 1.0), (52, Y(52, -214), .95), (-58, Y(-58, -262), 1.1), (44, Y(44, -268), .9), (-904, yr(-930) - 34, .9), (-962, yr(-930) - 22, .7),
                    (70, Y(70, -322), 1.0), (196 if CAL is None else 189, Y(196, -300), .85), (480, Y(480, -128), .9), (562, Y(562, -70), .75), (955, yr(935) - 52 * bk(935), 1.0), (912 if CAL is None else 902, yr(935) - 60 * bk(935), .7),
                    (-1150, Y(-1150, -40), .8), (1150 if CAL is None else 1128, Y(1150, -30), .85), (-330, Y(-330, -425), 1.0), (330, Y(330, -418), .9)):
        chene(x, y, e)

    # ---- la batture : cyprès, saules et taillis entre la digue et l'eau, avec des trouées sur le fleuve
    regle("cypres", cull=1400, wpo=50)
    regle("fe1", cull=350, col=False, wpo=40)
    regle("fv_saule", cull=800, col=False, wpo=60)
    trouees = [(-930, 30), (-30, 45), (380, 30), (780, 22), (1050, 25)]
    for x in np.arange(X0 + 10, X1 - 10, 4.2):
        yd, ys = float(digue(x)), float(rive(x))
        ouvert = any(abs(x - c) < l for c, l in trouees)
        for _ in range(2):
            px, py = x + g.uniform(-2, 2), g.uniform(yd + 22, ys + 1)
            if not libre(px, py, 2.5) or (780 - 30 < px < 780 + 8):
                continue
            q = g.random()
            if ouvert:
                if q < .10:
                    add(f"fe1{g.integers(4, 7)}", px, py, zz(px, py) - .1, None, g.uniform(.35, .6))
            elif q < .20:
                add(f"cypres{g.integers(1, 6)}", px, py, (zz(px, py) if cale else min(zz(px, py), EAU)) - .2, None, g.uniform(.45, .8))
            elif q < .34:
                add(f"fv_saule{g.integers(2)}", px, py, zz(px, py) - .1, None, g.uniform(.75, 1.2))
            elif q < .72:
                add(f"fe1{g.integers(1, 7)}", px, py, zz(px, py) - .1, None, g.uniform(.6, 1.1))
    # ---- arrière-marais et lisières : mur de cyprès à l'horizon
    mur, lisiere, sous_bois = (-512, -432), (-452, -428), (-436, -422)
    for x in np.arange(X0, X1, 7.0) if not cale else ():
        for _ in range(4):
            px, py = x + g.uniform(-3.5, 3.5), g.uniform(*mur)
            add(f"cypres{g.integers(1, 6)}", px, py, zz(px, py) - .25, None, g.uniform(.6, 1.05))
        if g.random() < .8:
            px, py = x + g.uniform(-3, 3), g.uniform(*lisiere)
            add(f"fe1{g.integers(1, 4)}", px, py, zz(px, py) - .1, None, g.uniform(.9, 1.6))
    g2 = np.random.default_rng(97)                                    # sous-bois devant ce mur : sinon on voit le vide sous les troncs
    for x in np.arange(X0, X1, 3.5) if not cale else ():
        px, py = x + g2.uniform(-1.6, 1.6), g2.uniform(*sous_bois)
        add(f"fe1{g2.integers(4, 7)}", px, py, zz(px, py) - .15, None, g2.uniform(.8, 1.7))
    if cale:
        lisiere_et_champs(add, zz, libre, hors_sites)
    loin = () if cale else ((-585, 9.0), (-690, 13.0), (-860, 19.0), (-1100, 27.0))
    for yl, pas_ in loin:                                             # et d'autres lisières au loin, sur le sol plat d'au-delà (la carte a les siennes)
        for x in np.arange(X0 - 250, X1 + 250, pas_):
            add(f"cypres{g2.integers(1, 6)}", x + g2.uniform(-pas_ / 2, pas_ / 2), yl + g2.uniform(-38, 38), -.8, None, g2.uniform(.6, 1.25))
    for xb in (-1232.0, 1232.0):                                      # les deux bouts de la carte
        for y in np.arange(-440, float(route(xb)) - 12, 9.0):
            add(f"cypres{g.integers(1, 6)}", xb + g.uniform(-14, 14), y + g.uniform(-4, 4), None, None, g.uniform(.55, .9))
            add(f"cypres{g.integers(1, 6)}", xb + math.copysign(30, xb) + g.uniform(-14, 14), y + g.uniform(-4, 4), None, None, g.uniform(.7, 1.0))
    # ---- la rive d'en face : sur le plan calé, celle de la carte, dans l'emprise seulement
    def en_face(n, px, py, z, a, e):
        if py <= Y1 - 2 and X0 < px < X1 and (not cale or libre(px, py, 2.0)):
            add(n, px, py, z if not cale else zz(px, py) - .1, a, e)

    for x in np.arange(X0 - 40, X1 + 40, 6.5):
        if cale:
            ys = float(CAL.ligne("rive_sud", x))
            for _ in range(2):
                px, py = x + g.uniform(-3, 3), ys + g.uniform(3, 30)
                en_face(f"cypres{g.integers(1, 6)}", px, py, .2, None, g.uniform(.5, .95))
            if g.random() < .5:
                px, py = x, ys + g.uniform(40, 105)
                en_face(f"cypres{g.integers(1, 6)}", px, py, .5, None, g.uniform(.8, 1.2))
            if g.random() < .13:
                en_face(("chene5", "chene6", "chene9")[int(g.integers(3))], x, ys + g.uniform(50, 74), .5, None, g.uniform(.8, 1.0))
            if g.random() < .035:
                en_face("fv_loin_maison", x, ys + 36, 5.0, math.pi + g.uniform(-.3, .3), g.uniform(.9, 1.2))
            continue
        ys = float(rive(x))
        for _ in range(2):
            px, py = x + g.uniform(-3, 3), ys + g.uniform(502, 535)
            add(f"cypres{g.integers(1, 6)}", px, py, .2, None, g.uniform(.5, .95))
        if g.random() < .5:
            px, py = x, ys + g.uniform(575, 640)
            add(f"cypres{g.integers(1, 6)}", px, py, .5, None, g.uniform(.8, 1.2))
        if g.random() < .13:
            add(("chene5", "chene6", "chene9")[int(g.integers(3))], x, ys + g.uniform(586, 610), .5, None, g.uniform(.8, 1.0))
        if g.random() < .035:
            add("fv_loin_maison", x, ys + 568, 5.0, math.pi + g.uniform(-.3, .3), g.uniform(.9, 1.2))
    regle("fv_loin", cull=2500, col=False, ombre=False)
    # rideaux d'arbres entre les champs
    for x0, x1, y_bas, genre in CHAMPS:
        if genre == "chaume":
            continue
        for x in np.arange(x0, x1, 8.0):
            if g.random() < .55 and hors_sites(x, y_bas - 6, 4) and libre(x, y_bas - 6, 3) and y_bas > -395:
                add(f"fe1{g.integers(1, 4)}", x + g.uniform(-3, 3), y_bas - 6 + g.uniform(-3, 3), None, None, g.uniform(.8, 1.5))
                if g.random() < .16:
                    add(f"cypres{g.integers(1, 6)}", x, y_bas - 11, None, None, g.uniform(.4, .7))

    # ---- herbes : bas-côtés, talus, abords (copies tirées une fois, visibles de près)
    regle("gazon", cull=42, col=False, ombre=False, lumen=False, wpo=30)
    regle("fv_herbe", cull=75, col=False, ombre=False, lumen=False, wpo=40)
    regle("fv_fleurs", cull=60, col=False, ombre=False, lumen=False, wpo=30)
    regle("fv_gazon", cull=70, col=False, ombre=False, lumen=False, wpo=30)
    regle("roseaux", cull=130, col=False, wpo=40)
    regle("iris", cull=90, col=False, wpo=30)
    regle("palmetto", cull=220, col=False, wpo=40)
    regle("fougere", cull=60, col=False, ombre=False)
    n_herbe = 0
    en_entree = lambda px, py: any(abs(px - xe) < l for xe, l in ENTREES) and 5.6 < yr(px) - py < 24.0
    for x in np.arange(X0 + 5, X1 - 5, .9):
        r, yd = yr(x), float(digue(x))
        k = bk(x)
        for y, p in ((r - 5.2 * k, .75), (r - 6.4 * k, .8), (r - 7.6 * k, .5), (r - 11.0 * k, .7), (r - 12.4 * k, .6), (r + 5.2 * k, .75), (r + 6.4 * k, .8), (r + 11.0 * k, .8), (r + 13.0 * k, .6), (r + 15.5 * k, .5),
                     (yd - 16 * k, .55), (yd - 12 * k, .45), (yd - 8 * k, .35), (yd - 4 * k, .28), (yd + 4 * k, .28), (yd + 8 * k, .35), (yd + 12 * k, .45), (yd + 16 * k, .55), (yd + 21 * k, .6)):
            if g.random() > p * .72:
                continue
            px, py = x + g.uniform(-.45, .45), y + g.uniform(-.6, .6)
            if not libre(px, py, .2) or val(T, px, py) > .2 or not hors_sites(px, py, -12, ("maison",)):
                continue
            if en_entree(px, py):
                continue
            q = g.random()
            if abs(y - yd) < 30 * k:                                    # la digue est tondue : gazon court, rien de sec
                add(f"fv_gazon{g.integers(3)}", px, py, zz(px, py) - .03, None, g.uniform(.4, .75))
            elif q < .72:
                add(f"fv_gazon{g.integers(3)}", px, py, zz(px, py) - .02, None, g.uniform(.5, .9))
            elif q < .95:
                add("fv_herbe0", px, py, zz(px, py) - .03, None, g.uniform(.4, .75))
            else:
                add("fv_fleurs0" if g.random() < .6 else "fv_fleurs1", px, py, zz(px, py) - .02, None, g.uniform(.7, 1.2))
            n_herbe += 1
        # fossés : roseaux et iris
        for y in (r - 9.0 * k, r + 9.0 * k):
            if g.random() < .09 and libre(x, y, 1.5) and not en_entree(x, y) and not (cale and x > FC.X_FIN):
                add(f"roseaux{g.integers(3)}" if g.random() < .7 else f"iris{g.integers(3)}", x, y + g.uniform(-.5, .5), zz(x, y) - .05, None, g.uniform(.45, .8))
        if g.random() < .16:                                            # bord de l'eau
            y = float(rive(x)) + g.uniform(-3, 1)
            if libre(x, y, 2):
                add(f"roseaux{g.integers(3)}", x, y, zz(x, y) - .1, None, g.uniform(.7, 1.3))
        if g.random() < .05:
            y = float(rive(x)) - g.uniform(8, 20)
            if libre(x, y, 1.5):
                add(f"palmetto{g.integers(3)}", x, y, None, None, g.uniform(.6, 1.2))
    # au bord de la route : une charrette, des caisses et des tonneaux oubliés
    for x, y in ((-1090, yr(-1090) + 7.4 * bk(-1090)), (-1087, yr(-1087) + 7.8 * bk(-1087)), (-240, yr(-240) + 7.6 * bk(-240)), (-236, yr(-236) + 7.4 * bk(-236))):
        add("fv_caisses", x, y, None, None, .9)
    add("fv_charrette", -1066.0, yr(-1066) + 7.6 * bk(-1066), None, .08, 1.0)
    add("fv_tonneau", -1070.0, yr(-1070) + 7.2 * bk(-1070), None, None, .9)
    # lentilles d'eau, nénuphars et joncs des fossés
    regle("fv_lentilles", cull=110, col=False, ombre=False, lumen=False)
    g4 = np.random.default_rng(311)
    for x in np.arange(X0 + 5, X1 - 5, 1.1):
        for s in (-1, 1):
            y = yr(x) + s * 9.0 * bk(x) + g4.uniform(-.9, .9)
            if not libre(x, y, 1.5) or en_entree(x, y) or zz(x, y) > niveau_fosse(x, y) - .08:
                continue
            q = g4.random()
            if q < .72:
                add(f"fv_lentilles{g4.integers(2)}", x, y, niveau_fosse(x, y) + .012, float(g4.uniform(0, 6.28)), float(g4.uniform(.7, 1.5)))
            for bord in (-1, 1):                                       # joncs et touffes qui mordent sur l'eau, des deux côtés
                if g4.random() < .30:
                    bx, by = x + g4.uniform(-.5, .5), yr(x) + s * 9.0 * bk(x) + bord * g4.uniform(.95, 1.75)
                    add(f"roseaux{g4.integers(3)}" if g4.random() < .4 else f"fv_herbe{g4.integers(3)}", bx, by, zz(bx, by) - .06, None, float(g4.uniform(.4, .85)))
    # herbes folles autour des lieux et le long de l'allée
    for nom, (cx, cy, hx, hy) in S.items():
        for _ in range(int(hx * hy * 4 * {"maison": .55, "magasin": .25, "cases": .3, "sucrerie": .55, "cimetiere": .4}[nom])):
            px, py = cx + g.uniform(-hx - 8, hx + 8), cy + g.uniform(-hy - 8, hy + 8)
            if not libre(px, py, .3) or val(T, px, py) > .2 or dans_bati(px, py):
                continue
            q = g.random()
            if nom == "maison":                                        # devant la maison : gazon court seulement
                add(f"fv_gazon{g.integers(3)}", px, py, zz(px, py) - .03, None, g.uniform(.35, .6))
                continue
            add(f"fv_gazon{g.integers(3)}" if q < .55 else f"fv_herbe{g.integers(3)}" if q < .93 else "fv_fleurs0", px, py, zz(px, py) - .02, None, g.uniform(.45, .9))
    for _ in range(5200):                                             # pelouse de l'allée : rase
        px, py = g.uniform(-24, 24), g.uniform(Y(0, -185), yr(0) - 13)
        if abs(px) > 2.6 and val(T, px, py) < .2:
            add(f"fv_gazon{g.integers(3)}", px, py, zz(px, py) - .04, None, g.uniform(.35, .55))
    for _ in range(90):
        px, py = g.uniform(-60, 60), g.uniform(Y(0, -300), Y(0, -190))
        if libre(px, py, 1) and not dans_bati(px, py) and abs(px) > 18:
            add(f"palmetto{g.integers(3)}", px, py, None, None, g.uniform(.6, 1.2))

    # ---- clôtures le long des champs et autour des lieux
    regle("fv_cloture", cull=260, col=True)
    regle("fv_barbele", cull=160, col=True, ombre=False)

    def cloture(x0, y0, x1, y1, genre="fv_cloture", manque=.07, suit=False):
        L = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(round(L / 3.0)))
        a = math.atan2(y1 - y0, x1 - x0)
        for i in range(n):
            px, py = x0 + (x1 - x0) * (i + .5) / n, y0 + (y1 - y0) * (i + .5) / n
            if libre(px, py, 1.9) and g.random() > manque:
                add(genre, px, py, zz(px, py) - .06 - (.08 * g.random()), a + g.uniform(-.03, .03), 1.0)

    for (x0, x1, y_bas, genre), (_, _, y_part, _) in zip(CHAMPS[:-1], CHAMPS_A_PART[:-1]):
        if y_part < -350:
            continue
        for x in np.arange(x0, x1 - 2.9, 3.0):
            y = yr(x + 1.5) - 11.6 * bk(x + 1.5)
            if libre(x + 1.5, y, 2.0) and not en_entree(x + 1.5, y) and hors_sites(x + 1.5, y, 3) and g.random() > .06:
                add("fv_barbele", x + 1.5, y, zz(x + 1.5, y) - .05, math.atan2(yr(x + 3) - yr(x), 3.0), 1.0)
    for x in np.arange(-190, 190, 3.0):                                 # devant la plantation : clôture de bois blanche, écaillée
        if abs(x + 1.5) > 5.5:
            add("fv_cloture", x + 1.5, yr(x + 1.5) - 11.4 * bk(x + 1.5), None, math.atan2(yr(x + 3) - yr(x), 3.0), 1.0)
    for x0, y0, x1, y1 in ((-56, -188, -6, -188), (6, -188, 56, -188), (-56, -188, -56, -268), (56, -188, 56, -268), (-56, -268, 56, -268)):
        cloture(x0, Y(0, y0), x1, Y(0, y1), manque=.18)
    cx, cy = S["cimetiere"][:2]
    for x0, y0, x1, y1 in ((cx - 15, cy + 12, cx - 2, cy + 12), (cx + 2, cy + 12, cx + 15, cy + 12), (cx - 15, cy - 13, cx + 15, cy - 13), (cx - 15, cy - 13, cx - 15, cy + 12), (cx + 15, cy - 13, cx + 15, cy + 12)):
        cloture(x0, y0, x1, y1, "fv_grille", .04)
    regle("fv_grille", cull=200, col=True)

    # ---- poteaux télégraphiques et leurs fils, au sud de la route
    regle("fv_poteau", cull=700, col=True)
    regle("fv_fil", cull=350, col=False, ombre=False)
    xs = np.arange(X0 + 40, FC.X_FIN - 5 if cale else X1 - 30, 42.0)
    for i, x in enumerate(xs):
        y = yr(x) - 6.9 * bk(x)
        add("fv_poteau", x, y, zz(x, y) - .1, g.uniform(-.04, .04), 1.0)
        if i + 1 < len(xs):
            x2 = xs[i + 1]
            y2 = yr(x2) - 6.9 * bk(x2)
            L = math.hypot(x2 - x, y2 - y)
            n = "fv_fil"
            if cale and (d := round((zz(x2, y2) - zz(x, y)) * 10)):             # un fil penché pour chaque dénivelé, au décimètre
                n = f"fv_fil_{'h' if d > 0 else 'd'}{abs(d)}"
            copies.setdefault(n, []).append([round(float(x), 2), round(float(y), 2), round(zz(x, y), 3), round(math.atan2(y2 - y, x2 - x), 4), 1.0, round(L / 42.0, 4)])

    # ---- boîtes aux lettres et panneaux
    regle("fv_boite", cull=130, col=True)
    for x in (-922, -6.5, 72, 498, 918, -553):
        y = yr(x) - 5.6 * bk(x)
        add(f"fv_boite{int(g.integers(3))}", x, y, None, math.pi + g.uniform(-.12, .12), 1.0)
    regle("fv_panneau", cull=400, col=True)
    xv, xb = passages_route()
    add("fv_panneau_ville", xv, yr(xv) - 6.0 * bk(xv), None, -math.pi / 2 + .12, 1.0)
    add("fv_panneau_bayou", xb, yr(xb) - 6.0 * bk(xb), None, math.pi / 2 - .12 + (math.atan2(yr(xb + 4) - yr(xb - 4), 8.0) if cale else 0.0), 1.0)
    add("fv_panneau_habitation", 9.5, yr(9) - 7.4 * bk(9), None, math.pi, 1.0)
    add("fv_panneau_sucrerie", 510, yr(510) - 6.4 * bk(510), None, math.pi - .2, 1.0)
    add("fv_borne", -640, yr(-640) - 5.6 * bk(-640), None, math.pi, 1.0)

    # ---- les bâtiments : façade (-y local) vers le fleuve -> lacet pi
    def pose_bati(nom, x, y, a=math.pi, z=None):
        add(nom, x, y, zz(x, y) if z is None else z, a, 1.0)

    mx, my = S["magasin"][:2]
    pose_bati("fv_magasin", mx, my - 2)
    add("fv_pompe", mx - 3.2, my + 9.5, None, math.pi, 1)
    add("fv_pompe", mx + 1.6, my + 9.5, None, math.pi - .06, 1)
    add("fv_banc", mx + 4.6, my + 5.0, zz(mx, my - 2) + .42, math.pi, 1)
    add("fv_tonneau", mx - 6.6, my + 3.6, None, None, 1)
    add("fv_tonneau", mx - 7.4, my + 2.9, None, None, .9)
    add("fv_caisses", mx + 7.6, my + 3.0, None, .4, 1)
    add("/Game/Ville/Modules/SM_car_compact", mx + 14.0, my - 3.0, zz(mx + 14, my - 3), 2.0, 1)
    maisons.append(dict(min=[mx - 6, my - 7, 0], max=[mx + 6, my + 1, 4.0]))
    lampe(mx - 2.0, my + 3.6, pose_sol(mx, my - 2, 3.2), 26.0, "nuit", 2300, 16)
    lampe(mx + 1.0, my - 3.5, pose_sol(mx, my - 2, 3.0), 8.0, "toujours", 2500, 8)
    if cale:
        maisons[-1]["max"][2] = round(zz(mx, my - 2) + 4.0, 3)
        maisons[-1]["min"][2] = round(zz(mx, my - 2), 3)

    hx, hy = 0.0, Y(0, -232.0)
    pose_bati("fv_maison", hx, hy)
    pose_bati("fv_maison_interieur", hx, hy)
    pose_bati("fv_maison_draps", hx, hy)
    pose_bati("fv_maison_tissus", hx, hy)
    add("fv_maison_vitres__verre", hx, hy, zz(hx, hy), math.pi, 1)
    pose_bati("fv_garconniere", -40.0, Y(-40, -218.0), math.pi - .5)
    pose_bati("fv_garconniere", 40.0, Y(40, -250.0), math.pi + .35)
    pose_bati("fv_pigeonnier", 36.0, Y(36, -205.0), math.pi - .2)
    pose_bati("fv_citerne", 24.0, Y(24, -252.0), 0.0)
    maisons.append(dict(min=[-9.6, hy - 6.4, round(pose_sol(hx, hy, .2), 3)], max=[9.6, hy + 6.4, round(pose_sol(hx, hy, 4.3), 3)]))

    # meubles d'époque déjà importés pour le Garden District (rez-de-chaussée) ; repère de la maison : u vers la droite de qui entre, v vers le fond
    def meuble(n, u, v, a=0.0, z=0.0, e=1.0, col=True):
        add(n, hx - u, hy - v, zz(hx, hy) + .52 + z, math.pi + a, e)

    regle("gd_m_", cull=70, col=False)
    # salon (à gauche), salle à manger (à droite), hall au milieu
    meuble("gd_m_Sofa_01", -6.6, 3.2, math.pi)
    meuble("gd_m_vintage_grandfather_clock_01", -3.2, 4.6, math.pi)
    meuble("gd_m_wooden_bookshelf_worn", 8.9, 2.8, math.pi / 2)
    meuble("gd_m_painted_wooden_cabinet", 4.6, 5.5, math.pi)
    meuble("gd_m_ClassicConsole_01", -1.75, 1.6, -math.pi / 2)
    meuble("gd_m_mantel_clock_01", -1.75, 1.6, -math.pi / 2, .86)
    meuble("gd_m_Rockingchair_01", 7.6, -3.8, -.6)
    for u, v in ((-8.75, 4.75), (8.7, -4.85), (8.7, 4.8)):
        meuble("gd_m_marble_bust_01", u, v, math.atan2(u, -v), 1.04, 1.1)
    meuble("gd_m_GothicCommode_01", -8.8, -4.0, -math.pi / 2)
    meuble("gd_m_round_wooden_table_01", -3.7, -4.4, 0.0, 0.0, .72)
    meuble("gd_m_potted_plant_04", -3.7, -4.4, 0.0, .73, 1.8)
    for u, v, w in ((-7.2, 1.5, 1.0), (-4.2, -2.5, .7), (6.2, .6, .9), (0.0, -3.0, .6), (0.0, 3.4, .6)):          # salon, salle à manger, hall
        lampe(hx - u, hy - v, zz(hx, hy) + 3.3, w, "jour", 5200, 9)
    add("lampe_tempete", hx - 6.4, hy - .9, zz(hx, hy) + .52 + .76, 0.3, 1.0)
    lampe(hx - 6.4, hy - .9, zz(hx, hy) + 1.15, 9.0, "nuit", 2100, 11)
    add("lampe_tempete", hx + 1.5, hy + 4.6, zz(hx, hy) + .52, 0.3, 1.0)
    lampe(hx + 1.3, hy + 4.4, zz(hx, hy) + .82, 4.0, "nuit", 2000, 8)
    regle("lampe_tempete", cull=200, col=False, ombre=False)

    # cases : cinq petites maisons en rang, et la stèle
    for i, x in enumerate((92.0, 111.0, 130.0, 149.0, 168.0)):
        pose_bati(f"fv_case{i % 2}", x, Y(x, -296.0) + g.uniform(-.8, .8), math.pi + g.uniform(-.05, .05))
    ys_ = Y(76, -279.0)
    pose_bati("fv_stele", 76.0, ys_, math.pi - .35)
    for x, y, e in ((101.5, -304.0, 1.1), (139.5, -306.0, 1.2), (178.0, -301.0, 1.05), (121.0, -311.0, .9), (86.0, -309.0, 1.0)):
        chene(x, Y(x, y), e)
    for x, y, a in ((97.0, Y(97, -283.5), .3), (101.0, Y(101, -282.0), 2.1), (105.2, Y(105, -283.2), 4.0)):          # chaudières à sucre, rappel du travail forcé
        add("fv_chaudron", x, y, zz(x, y) - .05, a, 1.0)
        boite(x, y, zz(x, y) + .3, 1.1, 1.1, .4)
    regle("fv_chaudron", cull=400)
    for x in (92.0, 111.0, 130.0, 149.0, 168.0):                      # herbes hautes au pied des piliers et autour
        yc = Y(x, -296.0)
        for _ in range(130):
            px, py = x + g2.uniform(-5.5, 5.5), yc + g2.uniform(-5.0, 7.0)
            if abs(px - x) < 3.0 and yc - 2.8 < py < yc + 4.6:
                continue
            q = g2.random()
            add(f"fv_herbe{g2.integers(3)}" if q < .7 else f"fv_gazon{g2.integers(3)}" if q < .94 else "fv_fleurs0", px, py, zz(px, py) - .03, None, g2.uniform(.6, 1.25))
    for dx, dy in ((-.45, .65), (.25, .7), (.55, .55)):
        add("fv_bougie", 76.0 + dx, ys_ + dy, zz(76, ys_), 0, g.uniform(.8, 1.2))
    lampe(76.0, ys_ + .8, zz(76, ys_) + .35, 1.6, "nuit", 1900, 5)
    regle("fv_bougie", cull=60, col=False, ombre=False)

    sx, sy = S["sucrerie"][:2]
    pose_bati("fv_sucrerie", sx, sy, 0.0)                              # porte vers le nord (+y local)
    pose_bati("fv_cheminee", sx + 24.0, sy - 8.0, 0.0)
    pose_bati("fv_moulin", sx - 9.5, sy + .5, 0.0, zz(sx, sy) + .02)
    pose_bati("fv_chaudieres", sx + 4.0, sy - 5.0, 0.0, zz(sx, sy) + .02)
    pose_bati("fv_cuves", sx + 9.0, sy + 4.4, 0.0, zz(sx, sy) + .02)
    for dx, dy, e in ((-13, 6.2, 1), (-12, 6.6, .9), (-13.4, 5.2, .95), (13.6, -6.4, 1), (2, 7.0, .85)):
        add("fv_tonneau", sx + dx, sy + dy, None, None, e)
    add("fv_charrette", sx - 19.0, sy + 16.0, None, .7, 1.0)
    add("fv_charrette", -96.0, Y(-96, -240.0), None, -2.1, 1.0)
    for dx, dy in ((-10.5, -12), (6, -13), (21, 2), (-19, -3), (28, -12), (16, 11)):
        add(f"fe1{g.integers(1, 4)}", sx + dx, sy + dy, None, None, g.uniform(.7, 1.3))
    for dx, dy, dz in ((-15.8, -3, 3.9), (15.8, 2, 4.8), (-6, -9.0, 4.4), (8, -9.0, 2.2)):
        add(f"fougere{g.integers(2)}", sx + dx, sy + dy, pose_sol(sx, sy, dz), None, g.uniform(.6, 1.0))
    add("lampe_tempete", sx - 1.5, sy + 1.2, zz(sx, sy) + .9, 0.0, 1.0)
    add("fv_caisses", sx - 1.5, sy + 1.2, zz(sx, sy) - .0, 0.3, 1.0)
    lampe(sx - 1.5, sy + 1.2, zz(sx, sy) + 1.25, 14.0, "nuit", 2000, 17)
    lampe(sx + 1.0, sy + 11.0, pose_sol(sx, sy, 3.0), 5.0, "nuit", 2100, 10)

    cx, cy = S["cimetiere"][:2]
    pose_bati("fv_caveaux", cx, cy, 0.0, zz(cx, cy) - .02)
    lampe(cx + 1.0, cy + 2.0, pose_sol(cx, cy, .5), 1.2, "nuit", 1900, 6)

    # campement de pêche et ponton
    py = float(rive(782))
    add("fv_ponton", 782.0, py - 6.0, EAU, math.pi / 2, 1.0)
    add("barque", 779.9, py + 5.2, EAU + .02, math.pi / 2 + .03, 1.0)                  # amarrée sous l'abri
    pose_bati("fv_cabanon", 801.0, float(rive(801)) - 1.2, math.pi - .15, EAU + .25)   # une seconde cabane, les pieds dans l'eau
    pose_bati("fv_cabanon", 766.0, py - 17.0, math.pi - .6, max(EAU, zz(766, py - 17.0)) if cale else None)
    add("barque", 786.5, py + 4.0, EAU + .02, math.pi / 2 + .2, 1.0)
    add("fv_tonneau", 771.0, py - 13.5, None, None, .85)
    lampe(768.5, py - 13.0, pose_sol(766, py - 17.0, 2.6), 11.0, "nuit", 2200, 13)
    add("lampe_tempete", 782.7, py + 3.6, .55 + dw, 0, 1.0)
    lampe(782.7, py + 3.6, .9 + dw, 5.0, "nuit", 2100, 10)

    # bois mort et débris sur la batture
    regle("dead_", cull=300, col=False)
    regle("tree_stump", cull=200, col=False)
    regle("dry_", cull=90, col=False, ombre=False)
    for _ in range(320):
        x = g.uniform(X0 + 20, X1 - 20)
        y = float(rive(x)) - g.uniform(0, 14) ** 1.0
        if libre(x, y, 2):
            n = ("dead_tree_trunk", "dead_tree_trunk_02", "dry_branches_medium_01", "tree_stump_01")[int(g.integers(4))]
            add(n, x, y, zz(x, y) - .12, None, g.uniform(.5, 1.1))

    # ---- limites : on ne marche pas dans le fleuve, ni hors de la carte (calé : la grande carte continue, seule l'eau arrête)
    pas_l = 10.0 if cale else 40.0
    for x in np.arange(X0, X1, pas_l):
        a, b = float(rive(x)) + 2.0, float(rive(x + pas_l)) + 2.0
        if x <= 782 < x + pas_l:                                       # le ponton s'avance
            for u, v in ((x, 780.0), (784.2, x + pas_l)):
                if v > u:
                    boite((u + v) / 2, (a + b) / 2, 2.0, (v - u) / 2 + .2, .4, 3.0)
            for s in (-1, 1):
                boite(782.0 + s * 1.3, a + 5.0, 1.5, .15, 5.5, 2.0)
            boite(782.0, a + 10.6, 1.5, 1.4, .15, 2.0)
        elif cale and x <= -684 < x + pas_l:                           # et le bac aborde
            for u, v in ((x, -686.5), (-681.5, x + pas_l)):
                if v > u:
                    boite((u + v) / 2, (a + b) / 2, 2.0, (v - u) / 2 + .2, .4, 3.0)
        else:
            boite(x + pas_l / 2, (a + b) / 2, 2.0, math.hypot(pas_l, b - a) / 2 + .3, .4, 3.0, math.atan2(b - a, pas_l))
    boite(782.0, py + 2.0, .30 + dw, 1.1, 6.5, .12)                     # tablier du ponton
    if not cale:
        boite(X0 + 62, 120, 6, 1.0, 640, 12)
        boite(X1 - 62, 120, 6, 1.0, 640, 12)
        boite(0, -428, 4, 1300, 1.0, 9)
    else:                                                              # la lagune de la carte, où elle est profonde
        xs_ = np.arange(1000.0, X1 + 1, 12.0)
        bords = []
        for x in xs_:
            ys_ = np.arange(-200.0, 76.0, 2.0)
            creux = np.nonzero(CAL.sol(np.full(ys_.shape, x), ys_) < -1.0)[0]
            bords.append(None if not len(creux) else float(ys_[creux[0]]) - 1.0)
        for x, a, b in zip(xs_, bords, bords[1:]):
            if a is not None and b is not None:
                boite(x + 6, (a + b) / 2, 1.0, math.hypot(12, b - a) / 2 + .3, .4, 3.0, math.atan2(b - a, 12.0))

    # ---- lieux nommés
    for nom, texte, x, y in (("La route du fleuve", "Douze milles de coquilles et de vieux bitume entre la digue et la canne.", -1120, yr(-1120)),
                             ("Épicerie Thibodeaux", "Les pompes sont à sec depuis longtemps. La lampe du porche, non.", mx, my + 10),
                             ("Habitation Bellerose", "Vingt-deux chênes mènent à une maison que plus personne ne repeint.", 0.0, yr(0) - 14),
                             ("La maison Bellerose", "Le rez-de-chaussée est resté comme on l'a quitté.", 0.0, Y(0, -214.0)),
                             ("Le quartier des cases", "Des femmes et des hommes réduits en esclavage ont vécu ici. On baisse la voix.", 76.0, Y(76, -276.0)),
                             ("Sucrerie Bellerose", "La cheminée tient encore. Le toit, plus tout à fait.", sx, sy + 14),
                             ("Le cimetière du bord de route", "Des caveaux blancs, hors d'atteinte de l'eau.", cx, cy + 10),
                             ("Le ponton du passeur", "Le fleuve passe, large et brun, sans se presser.", 782.0, py - 6),
                             ("Sur la digue", "D'un côté la canne, de l'autre le Mississippi.", -42.0, float(digue(-42)))):
        lieux.append(dict(nom=nom, texte=texte, p=[round(x, 1), round(float(y), 1)]))

    return copies, regles, boites, lampes, lieux, maisons


def dans_bati(x, y):
    Y = depl
    for cx, cy, hx, hy in ((-930, float(route(-930)) - 26, 7.5, 6.5), (0, Y(0, -232), 12, 9.5), (-40, Y(-40, -218), 5, 5), (40, Y(40, -250), 5, 5), (36, Y(36, -205), 3.5, 3.5),
                           (24, Y(24, -252), 3, 3), (130, Y(130, -296), 46, 4.5), (520, Y(520, -96), 16.5, 9.5), (544, Y(544, -104), 3, 3), (766, float(rive(782)) - 17, 4, 4)):
        if abs(x - cx) < hx and abs(y - cy) < hy:
            return True
    return False


# ------------------------------------------------------------------ vie, sons, voitures, passages
def vie(copies, Z):
    g = np.random.default_rng(7)

    def zz(x, y):
        return float(Z[int(round(y - Y0)), int(round(x - X0))])

    yr = lambda x: float(route(x))
    mx, my = S["magasin"][:2]
    py = float(rive(782))
    Y = depl
    cale = CAL is not None
    dw = EAU + .45
    sol = lambda x, y, rel: rel if not cale else zz(min(max(x, X0), X1), min(max(y, Y0), Y1)) + rel           # hauteur au-dessus du sol du lieu
    xv, xb = passages_route()
    gens = [dict(perso="Male_Adult_12", sexe="M", clip="sit_chair_idle_neutral_01", p=[mx - 3.4, my + 4.1, zz(mx, my) + .42], cap=math.pi / 2 + .25, chaise="gd_m_Rockingchair_01"),
            dict(perso="Male_Adult_07", sexe="M", clip="sit_chair_idle_neutral_01", p=[782.55, py + 4.8, -.12 + dw], cap=math.pi / 2, assis=True, quand="jour"),
            dict(perso="Gardener_Male_01", sexe="M", clip="idle_look_around_02", p=[466.0, yr(466) - 12.8 * bk(466), None], cap=2.2, quand="jour"),
            dict(perso="Female_Adult_08", sexe="F", clip="idle_neutral_01", p=[mx + 2.6, my + 3.0, zz(mx, my) + .42], cap=math.pi / 2 - .5, quand="jour")]
    for q in gens:
        if q["p"][2] is None:
            q["p"][2] = zz(q["p"][0], q["p"][1])
    yd = lambda x: float(digue(x))
    levee = [[float(x), yd(x) - .2 * bk(x)] for x in np.arange(-230, 231, 20)]
    marcheurs = [dict(perso="Female_Adult_11", sexe="F", clip="marche", v=1.0, chien="labrador", pts=levee, quand="jour")]
    chiens = [dict(espece="shiba", robe="roux", clip="assis", p=[mx + 6.0, my + 7.0, zz(mx + 6, my + 7)], cap=2.0),
              dict(espece="labrador", robe="noir", clip="debout", p=[-12.0, Y(-12, -196.0), zz(-12, Y(-12, -196))], cap=1.2)]
    mouettes = [dict(c=[float(x), float(rive(x)) + float(d), float(h_) + dw], r=float(r), v=float(v)) for x, d, h_, r, v in
                ((-940, 20, 9, 14, .35), (-880, 70, 13, 20, .26), (20, 40, 11, 18, .3), (90, 90, 16, 26, .22), (780, 14, 7, 10, .4), (820, 60, 12, 16, .3), (380, 50, 14, 22, .25))]
    vautours = [dict(c=[540.0, Y(540, -105.0), sol(540, Y(540, -105.0), 46.0)], r=30.0, v=.13, n=4), dict(c=[-420.0, Y(-420, -180.0), sol(-420, Y(-420, -180.0), 60.0)], r=44.0, v=.09, n=3),
                dict(c=[40.0, Y(40, -300.0), sol(40, Y(40, -300.0), 52.0)], r=26.0, v=.12, n=2)]
    vols = [dict(a=[-1400.0, 190.0, 9.0 + dw], b=[1400.0, 230.0, 14.0 + dw], v=9.0, n=14, t=0.0),
            dict(a=[1300.0, Y(1300, -80.0), sol(1300, Y(1300, -80.0), 24.0)], b=[-1300.0, Y(-1300, -330.0), sol(-1300, Y(-1300, -330.0), 18.0)], v=10.0, n=9, t=90.0)]
    betes = []

    def bete(m, x, y, cap=None, fuit=9.0, quand="", e=1.0, z=None, envol=False):
        betes.append(dict(m=m, p=[round(x, 2), round(y, 2), round(zz(x, y) if z is None else z, 3)], cap=float(g.uniform(0, 6.28)) if cap is None else cap, fuit=fuit, quand=quand, e=e, envol=envol))

    for x, s in ((-690, -9), (-320, 9), (-18, -9), (300, -9), (640, 9), (1030, -9)):
        bete("heron_guet", x, yr(x) + s * bk(x), fuit=14, quand="jour", envol=True, z=zz(x, yr(x) + s * bk(x)) + .02)
    for x in (-1060, -1052, -1041, -1070, -1032):
        bete("ibis", x, Y(x, -190) + float(g.uniform(-12, 12)), fuit=16, quand="jour", envol=True)
    for x, s in ((-1102, 9), (-1052, -9), (244, -9), (-120, 9), (430, -9)):
        bete("aigrette_guet", float(x), yr(x) + s * bk(x), fuit=12, quand="jour", envol=True, z=niveau_fosse(x, yr(x) + s * bk(x)) + .02)
    for x, s in ((-1118, 9), (-1074, 9), (268, -9), (-70, -9)):
        bete("tortue", float(x), yr(x) + s * bk(x), fuit=4, z=niveau_fosse(x, yr(x) + s * bk(x)) + .05)
    for x in (-700, 300, 860):
        bete("aigrette_guet", float(x), float(rive(x)) - 1.5, fuit=18, quand="jour", envol=True, z=max(EAU + .02, zz(x, float(rive(x)) - 1.5)) if cale else None)
    for x, y in ((-60, Y(-60, -276)), (66, Y(66, -250)), (-890, yr(-930) - 46), (466, Y(466, -120)), (905, Y(905, -40)), (-300, yr(-300) - 12 * bk(-300))):
        bete("lapin", float(x), float(y), fuit=7)
    for x, y in ((-188, -310), (-200, -322), (-196, -296), (580, -300), (210, -400)):
        bete("biche" if x % 3 else "cerf", float(x), float(Y(x, y)), fuit=30, quand="crepuscule")
    bete("raton", 126.0, Y(126, -281.0), fuit=6, quand="nuit")
    bete("chouette", 520.0, Y(520, -88.0), quand="nuit", z=sol(520, Y(520, -96), 8.6), fuit=0)
    bete("alligator", 741.0, float(rive(741)) - 1.0, cap=.3, fuit=0, z=EAU + .0)
    bete("tortue", 779.0, py - 1.5, cap=1.0, fuit=4, z=EAU + .06)
    bete("tortue", 787.5, py + 8.0, cap=2.4, fuit=4, z=EAU + .02)

    lucioles = [[-10, Y(-10, -90), 3.0, 26, 90], [0, Y(0, -200), 2.0, 40, 60], [-42, Y(-42, 70), 4.0, 40, 40], [130, Y(130, -285), 1.5, 45, 70], [520, Y(520, -70), 2.0, 35, 50],
                [-930, float(route(-930)) - 40, 1.5, 25, 30], [780, py - 20, 1.6, 30, 60], [935, float(route(935)) - 46 * bk(935), 1.2, 16, 30]]
    lucioles = [[x, y, sol(x, y, h_), r, n] for x, y, h_, r, n in lucioles]

    fosse = lambda x: (yr(x) - 9 * bk(x), .2 if not cale else niveau_fosse(x, yr(x) - 9 * bk(x)) + .65)
    sons = [dict(nom="bayou_eau_0", p=[float(x), float(rive(x)) - 2.0, .3 + dw], vol=.75, rayon=14, portee=55, quand="") for x in range(-1150, 1200, 110)]
    sons += [dict(nom="bayou_clapotis_0", p=[782, py + 6, .2 + dw], vol=.9, rayon=3, portee=20, quand=""),
             dict(nom="bayou_grenouilles_0", p=[-20, *fosse(-20)], vol=.8, rayon=10, portee=60, quand="nuit"),
             dict(nom="bayou_grenouilles_0", p=[505, *fosse(505)], vol=.7, rayon=10, portee=55, quand="nuit"),
             dict(nom="bayou_grenouilles_0", p=[800, py - 25, .2 if not cale else max(dw + .2, zz(800, py - 25) + .2)], vol=.8, rayon=12, portee=60, quand="nuit"),
             dict(nom="bayou_grenouilles_0", p=[-600, *fosse(-600)], vol=.6, rayon=10, portee=55, quand="nuit"),
             dict(nom="drapeau_vent_0", p=[mx + 3, my + 3, sol(mx, my - 2, 3)], vol=.25, rayon=2, portee=14, quand=""),
             dict(nom="carillon_vent_1", p=[-3.0, Y(-3, -222.0), sol(-3, Y(-3, -222.0), 3.4)], vol=.3, rayon=2, portee=18, quand=""),
             dict(nom="ventilateur_0", p=[mx - 1, my - 2, sol(mx, my - 2, 2.8)], vol=.25, rayon=1.5, portee=9, quand="jour")]

    voitures = [dict(mesh="/Game/Ville/Modules/SM_car_pickup", p=[-1112.0, yr(-1112) - 3.5 * bk(-1112)], cap=math.atan2(yr(-1108) - yr(-1116), 8.0), teinte=[.085, .16, .17]),
                dict(mesh="/Game/Ville/Modules/SM_car_pickup", p=[mx + 8.0, my + 12.0], cap=math.pi, teinte=[.22, .03, .02]),
                dict(mesh="/Game/Ville/Modules/SM_car_pickup", p=[7.5, yr(7.5) - 16.0 * bk(7.5)], cap=math.pi / 2, teinte=[.30, .26, .18])]
    trafic = dict(mesh="/Game/Ville/Modules/SM_car_pickup", v=12.0, teinte=[.55, .54, .50])
    passages = [dict(p=[float(xv), yr(xv) - 4.0 * bk(xv)], rayon=9.0, nom="Rentrer au Vieux Carré", carte="/Game/Ville/L_VieuxCarre", lieu=0),
                dict(p=[float(xb), yr(xb) - 4.0 * bk(xb)], rayon=9.0, nom="Prendre la piste du bayou", carte="/Game/Bayou/L_Bayou", lieu=6)]
    # le bateau passe au large de la rive la plus avancée
    vapeur = dict(y=212.0 if not cale else round(float(np.max(rive(np.arange(-1500.0, 1501.0, 10.0)))) + 55.0, 1), x0=-1500.0, x1=1500.0, v=2.6, depart=-520.0)
    xs = np.arange(X0 + 60, FC.X_FIN - 9 if cale else X1 - 59, 10.0)
    ligne = [[round(float(x), 1), round(yr(x), 2)] for x in xs]
    depart = dict(p=[-1124.0, yr(-1124) - 3.6 * bk(-1124), round(sol(-1124, yr(-1124) - 3.6 * bk(-1124), 1.2), 3)], cap=0.0 if not cale else math.atan2(yr(-1120) - yr(-1128), 8.0))
    # nappes de brume du matin, couchées sur le fleuve (et quelques-unes dans les fonds) : x, y, z, rayon
    brumes = [[float(x), round(float(rive(x)) + 18 + 55 * ((i * 7) % 5) / 4 + (85 if 690 < x < 880 else 0), 1), -.6 + dw, 46 + 9 * ((i * 3) % 4)] for i, x in enumerate(range(-1150, 1200, 85))]
    brumes += [[float(x), round(float(rive(x)) + 150, 1), -.6 + dw, 85] for x in range(-1100, 1200, 170)]
    bas = [[float(x), round(float(rive(x)) - 14, 1), -1.2, 30 + 6 * ((i * 3) % 3)] for i, x in enumerate(range(-1110, 1200, 120)) if not 690 < x < 880]          # sur la batture, au pied de la digue
    bas += [[float(x), round(yr(x) - 46 * bk(x) - 30 * (i % 2), 1), -2.5, 34] for i, x in enumerate((-1010, -760, -480, -250, 150, 420, 700, 960))]     # au ras des champs
    bas += [[x, float(Y(x, y)), z_, r_] for x, y, z_, r_ in ((-640.0, -250.0, -1.0, 45), (340.0, -300.0, -1.0, 50), (-90.0, -360.0, -1.0, 55), (860.0, -230.0, -1.0, 40))]
    brumes += [[x, y, sol(x, y, z_), r_] for x, y, z_, r_ in bas]
    return dict(gens=gens, marcheurs=marcheurs, chiens=chiens, mouettes=mouettes, vautours=vautours, vols=vols, betes=betes, lucioles=lucioles,
                sons=sons, voitures=voitures, trafic=trafic, passages=passages, vapeur=vapeur, brumes=brumes, route=ligne, depart=depart,
                rive=[[round(float(x), 1), round(float(rive(x)), 1)] for x in np.arange(X0, X1 + 1, 50.0)])


# familles qui ont leur place dans l'eau, et celles qui ont leur place sur la chaussée
DANS_L_EAU = ("barque", "fv_ponton", "fv_cabanon", "roseaux", "fv_lentilles", "lampe_tempete")
SUR_LA_ROUTE = ("fv_fil", "fv_allee_brique")


def nettoyer(copies):
    """Plan calé : ce que la carte met dans l'eau profonde, sur la route ou sur la bretelle s'en va. Rend les comptes retirés."""
    bre = np.asarray(bretelle())
    retires = {}
    for n, L in copies.items():
        if n.startswith(("fv_canne", "fv_chaume", "fv_billon")) and L:           # les rangs s'arrêtent aux bords irréguliers
            A = np.asarray([q[:2] for q in L], float)
            x, y = A[:, 0], A[:, 1]
            garde = np.ones(len(L), bool)
            for i, (x0, x1, y_bas, _) in enumerate(CHAMPS):
                jl, jr, jb = bords_champ(i, x, y)
                ici = (x >= x0) & (x <= x1) & (y >= y_bas - 1)
                garde &= ~ici | ((x > x0 + jl) & (x < x1 - jr) & (y > y_bas + jb))
            L = copies[n] = [q for q, k in zip(L, garde) if k]
        elif n in ("fv_cloture", "fv_barbele") and L:                               # les clôtures du bord de route finissent avec elle
            L = copies[n] = [q for q in L if q[0] <= FC.X_FIN + 1 or abs(q[1] - float(route(q[0]))) > 25]
        elif not n.startswith(("cypres", "roseaux", "iris", "fv_lentilles")) and L:
            A = np.asarray([q[:2] for q in L], float)
            L = copies[n] = [q for q, k in zip(L, (np.abs(A[:, 1] - canal(A[:, 0])) > 1.9) | (A[:, 0] > 1140)) if k]
        if not L:
            continue
        A = np.asarray([q[:3] for q in L], float)
        x, y = A[:, 0], A[:, 1]
        eau = (CAL.mouille(x, y) > .5) & (CAL.sol(x, y) < (-1.5 if n.startswith("cypres") else -.3))
        if n.startswith(DANS_L_EAU):
            eau[:] = False
        route_ = (np.abs(y - route(x)) / biais(x) < (3.9 if not n.startswith("chene") else 6.0)) & (x < FC.X_FIN + 4)
        d = np.full(x.shape, 1e9)
        for k in range(0, len(x), 4000):
            d[k:k + 4000] = dist_ligne(x[k:k + 4000], y[k:k + 4000], bre, np.zeros(len(bre)), 1e4)[0]
        route_ |= d < (3.4 if not n.startswith(("fv_chene", "chene", "cypres", "fe1")) else 6.0)
        if n.startswith(SUR_LA_ROUTE):
            route_[:] = False
        dehors = (x < X0) | (x > X1) | (y < Y0) | (y > Y1)
        ko = eau | route_ | dehors
        if ko.any():
            retires[n] = dict(eau=int(eau.sum()), route=int((route_ & ~eau).sum()), dehors=int((dehors & ~eau & ~route_).sum()), ou=[[round(float(a)), round(float(b))] for a, b in zip(x[ko][:4], y[ko][:4])])
            copies[n] = [q for q, k in zip(L, ko) if not k]
    return retires


def crete(x, y):
    """1 sur la crête de la digue calée, 0 ailleurs (export : alpha des couleurs du sol)."""
    return lisse(3.6, 2.6, np.abs(y - digue(x)) / biais(x))


def matieres_sol(Z):
    """Seuils de la matière du sol et de l'eau, tirés du plan (voir unreal/scripts/fleuve.py) : les chemins blanchissent à partir de crete_z,
    sous le point le plus bas de la crête (hors des bouts où la digue s'abaisse) ; eau à 0 ; le fleuve coule vers -x (l'est de la carte)."""
    x = np.arange(X0 + 90.0, 1086.0, 2.0)
    j = np.round(digue(x) - Y0).astype(int)
    bas = min(Z[q - 2:q + 3, int(a - X0)].max() for a, q in zip(x, j))
    return dict(crete_z=round(float(bas) - .85, 1), crete_fondu=.9, eau_z=EAU, courant=-1)


def voute(Z):
    """L'allée de chênes où l'œil s'ouvre (VCFleuve) : de la dernière paire à la route ; rien au-dessus de son sol le plus haut + 12 m."""
    y0, y1 = depl(0.0, -175.0), float(route(0.0)) - 8.0 * bk(0.0)
    sol = Z[int(round(y0 - Y0)):int(round(y1 - Y0)) + 1, int(-13 - X0):int(13 - X0) + 1].max()
    return dict(x=0.0, y0=round(y0, 1), y1=round(y1, 1), demi=13.0, bord=22.0, z=round(float(sol) + 12.0, 1))


def main(args=None):
    args = sys.argv[1:] if args is None else args
    ancien = "--ancien" in args
    dossier = Path(args[args.index("--sortie") + 1]).resolve() if "--sortie" in args else None
    sortie, data = (dossier or SORTIE, dossier or DATA) if ancien else (dossier or RACINE / "out" / "fleuve" / "carte",) * 2
    if not ancien:
        FC.calculer(sortie)
        adapter(sortie)
    Z, C, T, B = grille(sortie)
    copies, regles, boites, lampes, lieux, maisons = poses(Z, C, T, B)
    Q = dict(copies=copies, regles=regles, boites=boites, lampes=lampes, lieux=lieux, maisons=maisons, **vie(copies, Z))
    if not ancien:
        Q["matiere_sol"] = matieres_sol(Z)
        Q["voute"] = voute(Z)
        retires = nettoyer(copies)
        Q["copies"] = {n: L for n, L in copies.items() if L}
        json.dump(retires, open(sortie / "retires.json", "w", encoding="utf-8"), indent=0)
        print("[fleuve] retirés (eau, chaussée, hors emprise) :", {k: sum(v[k] for v in retires.values()) for k in ("eau", "route", "dehors")})
    data.mkdir(parents=True, exist_ok=True)
    json.dump(Q, open(data / "fleuve.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    total = {}
    for n, L in copies.items():
        k = n.rstrip("0123456789")
        total[k] = total.get(k, 0) + len(L)
    print("[fleuve] plan :", sum(map(len, copies.values())), "copies,", len(boites), "boîtes,", len(lampes), "lampes")
    print("[fleuve]", {k: v for k, v in sorted(total.items(), key=lambda q: -q[1])})


if __name__ == "__main__":
    main()
