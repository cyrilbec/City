"""Réseau de chemins de toute la carte, années 1920 : chemins de terre, sentiers, sentes ; ponts, gués, passerelles, bacs.

Appelé par carte_monde.py après la végétation (rien d'autre ne bouge) ; `couverture` sert aussi à carte_blocs.py.
Règle : depuis presque tout point praticable, un chemin à moins de 250 m (500 m dans le sauvage).
"""
import math

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

from carte_bruit import fbm

RP = 5                                   # la grille de tracé : un point sur cinq (32 m)
PRES, LOIN = 250.0, 500.0
SAUVAGE = ("alpin", "fjords", "monts", "gorges", "rouges", "bayou", "delta", "mouille")
PART_VISEE = 0.87                        # part praticable d'une zone à portée
ILE_MIN = 0.3e6                          # en deçà (m2), une île n'est pas à desservir
RANGS = {"chemin": dict(large=2, fondu=0.95, ecart=4.5), "sentier": dict(large=1, fondu=0.85, ecart=2.5),
         "sente": dict(large=1, fondu=0.5, ecart=1.5)}
TEINTES = {"rouges": (214, 146, 96), "alpin": (164, 152, 138), "delta": (178, 160, 112), "bayou": (146, 118, 80),
           "monts": (150, 112, 78), "fjords": (128, 104, 80), "geants": (138, 96, 68), "gorges": (182, 142, 100),
           "prairies": (190, 160, 108), "plage": (214, 190, 142), "pins": (176, 140, 98)}
VILLAGES = ("hameau", "ranch", "gare", "port", "scierie", "plantation", "sucrerie", "village_fjords", "relais",
            "eglise_bayou", "trappeurs", "mine", "fort", "hameau_levee")
LIAISONS = ((1, 2), (1, 3), (1, 4), (2, 8), (2, 15), (3, 5), (3, 6), (4, 5), (4, 7), (4, 8), (5, 6), (5, 7), (6, 9),
            (7, 8), (7, 9), (7, 10), (8, 10), (8, 15), (9, 11), (9, 12), (10, 14), (11, 12), (12, 13), (14, 16), (17, 10))
CHENAUX = (("pilotis", "cypres"), ("cypres", "eglise_bayou"), ("pilotis", "pirogue_iris"), ("cabanes", "oiseaux"))


def urbain(shape, x0, y0, pas, milieu, noms, gd):
    """Là où les rues tiennent lieu de chemins : Vieux Carré, Garden District, faubourgs."""
    X, Y = np.meshgrid(x0 + np.arange(shape[1]) * pas, y0 + np.arange(shape[0]) * pas)
    g = np.asarray(gd, float)
    boite = (X > g[:, 0].min() - 400) & (X < g[:, 0].max() + 400) & (Y > g[:, 1].min() - 400) & (Y < g[:, 1].max() + 400)
    d = np.full(shape, np.inf)
    ligne = np.concatenate([np.linspace(a, b, 12) for a, b in zip(g[:-1], g[1:])])
    d[boite] = cKDTree(ligne).query(np.column_stack([X[boite], Y[boite]]))[0]
    return (milieu == noms.index("ville")) | (milieu == noms.index("faubourgs")) | (d < 320)


def praticable(h, eau, pas, urb):
    gy, gx = np.gradient(h, pas)
    return np.isnan(eau) & (h < 900) & (np.hypot(gx, gy) < 1.0) & ~urb


def terres(ok, eau, genre, pas):
    """Terres séparées par la mer ou le fleuve : (étiquettes des points praticables, tailles, principale)."""
    lab, _ = ndi.label(np.isnan(eau) | ~np.isin(genre, (1, 2)))
    lab = np.where(ok, lab, 0)
    tailles = np.bincount(lab.ravel())
    tailles[0] = 0
    tailles = np.where(tailles * pas ** 2 >= ILE_MIN, tailles, 0)
    return lab, tailles, int(np.argmax(tailles))


def limites(milieu, noms, lab, principale):
    """Distance à ne pas dépasser : large dans le sauvage et sur les terres qu'on n'atteint qu'en bac."""
    return np.where(np.isin(milieu, [noms.index(n) for n in SAUVAGE]) | (lab != principale), LOIN, PRES)


def raster(lignes, shape, x0, y0, pas):
    """Points de la grille (pas donné) traversés par des lignes."""
    m = np.zeros(shape, bool)
    for l in lignes:
        p = np.asarray(l, float)[:, :2]
        if len(p) < 2:
            continue
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        t = np.arange(0, s[-1] + 1, pas / 4)
        j = np.clip(np.round((np.interp(t, s, p[:, 0]) - x0) / pas).astype(int), 0, shape[1] - 1)
        i = np.clip(np.round((np.interp(t, s, p[:, 1]) - y0) / pas).astype(int), 0, shape[0] - 1)
        m[i, j] = True
    return m


def lignes_de(monde):
    return (monde["routes"] + monde["sentiers"] + monde.get("rues", []) + monde.get("chemins", []) + monde.get("rues_villages", [])
            + [c["pts"] for c in monde.get("reseau", [])])


def couverture(monde, grille, zone_de):
    """{zone: (part praticable à portée d'un chemin, surface praticable en km2)} ; 0 : la campagne entre les zones."""
    h, eau, milieu = grille["h"], grille["eau"], grille["milieu"]
    noms, pas = monde["milieux"], monde["pas"]
    x0, y0 = monde["boite"][:2]
    urb = urbain(h.shape, x0, y0, pas, milieu, noms, monde["ville"]["gd"])
    ok = praticable(h, eau, pas, urb)[::RP, ::RP]
    mil = milieu[::RP, ::RP]
    lab, tailles, principale = terres(ok, eau[::RP, ::RP], grille["genre"][::RP, ::RP], pas * RP)
    ok &= tailles[lab] > 0
    net = raster(lignes_de(monde), ok.shape, x0, y0, pas * RP)
    d = ndi.distance_transform_edt(~net) * pas * RP
    lim = limites(mil, noms, lab, principale)
    zones = np.array([zone_de.get(n, 0) for n in noms])[mil]
    res = {}
    for z in np.unique(zones[ok]):
        m = ok & (zones == z)
        res[int(z)] = (float((d[m] <= lim[m]).mean()), float(m.sum() * (pas * RP) ** 2 / 1e6))
    return res


class Reseau:
    def __init__(s, c):
        """c : X0, Y0, PAS, h, eau, genre, milieu, noms, gd, bati, lieux, pois, zones, habites, existant, adoucir, zone_de."""
        s.c = c
        s.R = c.PAS * RP
        s.h = c.h[::RP, ::RP]
        s.eau = c.eau[::RP, ::RP]
        s.mouille = ~np.isnan(s.eau)
        s.genre = c.genre[::RP, ::RP]
        s.mil = c.milieu[::RP, ::RP]
        s.ny, s.nx = s.h.shape
        s.n = s.ny * s.nx
        urb = urbain(c.h.shape, c.X0, c.Y0, c.PAS, c.milieu, c.noms, c.gd)
        s.urb = urb[::RP, ::RP]
        s.ok = praticable(c.h, c.eau, c.PAS, urb)[::RP, ::RP]
        gy, gx = np.gradient(c.h, c.PAS)
        s.pente = ndi.uniform_filter(np.hypot(gx, gy), RP)[::RP, ::RP]
        dur = np.zeros(s.h.shape, bool)
        for b in c.bati:
            i, j = s.ij(b[1], b[2])
            dur[i, j] = True
        s.net = raster(c.existant, s.h.shape, c.X0, c.Y0, s.R) | s.urb
        s.aretes = set()
        for l in c.existant:
            k = [s.noeud_brut(x, y) for x, y in np.asarray(l, float)[:, :2]]
            s.aretes.update((min(a, b), max(a, b)) for a, b in zip(k, k[1:]) if a != b)
        s.runs = []                                            # (rang, nœuds)
        s._graphes(dur)
        s.lab, s.tailles, s.principale = terres(s.ok, s.eau, s.genre, s.R)
        s.lim = limites(s.mil, c.noms, s.lab, s.principale)

    # ------------------------------------------------------------- grille
    def ij(s, x, y):
        return (min(max(int(round((y - s.c.Y0) / s.R)), 0), s.ny - 1), min(max(int(round((x - s.c.X0) / s.R)), 0), s.nx - 1))

    def noeud_brut(s, x, y):
        i, j = s.ij(x, y)
        return i * s.nx + j

    def xy(s, k):
        i, j = divmod(k, s.nx)
        return (s.c.X0 + j * s.R, s.c.Y0 + i * s.R)

    def noeud(s, x, y, parmi=None):
        """Nœud sec et praticable le plus proche de (x, y)."""
        m = s.ok if parmi is None else parmi
        ii, jj = np.nonzero(m)
        k = int(np.argmin((s.c.X0 + jj * s.R - x) ** 2 + (s.c.Y0 + ii * s.R - y) ** 2))
        return int(ii[k] * s.nx + jj[k])

    def _graphes(s, dur):
        base = np.arange(s.n).reshape(s.ny, s.nx)
        I, J, L = [], [], []
        for di, dj in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            a = base[max(0, -di):s.ny - max(0, di), max(0, -dj):s.nx - max(0, dj)]
            b = base[max(0, di):s.ny + min(0, di), max(0, dj):s.nx + min(0, dj)]
            I.append(a.ravel())
            J.append(b.ravel())
            L.append(np.full(a.size, s.R * math.hypot(di, dj), np.float32))
        I, J, L = np.concatenate(I), np.concatenate(J), np.concatenate(L)
        G = csr_matrix((np.arange(1, len(I) + 1, dtype=np.float64), (I, J)), shape=(s.n, s.n))
        ordre = G.data.astype(np.int64) - 1
        h, eau, g = s.h.ravel(), s.mouille.ravel(), s.genre.ravel()
        p = np.where(eau[I] | eau[J], 0.0, np.abs(h[J] - h[I]) / L)
        # coût de l'eau : un ruisseau ou un marais se franchit, le fleuve et la mer demandent un bac
        cout_eau = np.array([1.0, 250.0, 90.0, 90.0, 9.0, 12.0, 2.0, 9.0])[np.minimum(g, 7)]
        obstacle = (np.where(s.pente.ravel() > 0.9, 6.0, 1.0) * np.where(dur.ravel(), 4.0, 1.0)
                    * (1 + np.clip(h - 900, 0, None) / 60))
        X, Y = np.meshgrid(s.c.X0 + np.arange(s.nx) * s.R, s.c.Y0 + np.arange(s.ny) * s.R)
        obstacle *= np.exp(1.7 * fbm(X, Y, 230, 3, 0.6, 811)).ravel()
        s.base = {}
        for nom, pref in (("chemin", 0.12), ("sentier", 0.22)):
            cout = L * (1 + (p / pref) ** 2) * np.where(eau[J], cout_eau[J], 1.0) * obstacle[J]
            s.base[nom] = cout[ordre]
        s.base["sente"] = s.base["sentier"]
        eau_douce = eau & np.isin(g, (2, 3, 4, 5))
        cout = L * np.where(eau_douce[J], 1.0, np.where(eau[J], 6.0, 14.0))
        s.base["pirogue"] = cout[ordre]
        s.G = G

    def tracer(s, depart, rang, cibles, facteur_reseau=0.45, eviter=None):
        """Chemin le moins coûteux de « depart » au plus proche des nœuds « cibles » ; None s'il n'y en a pas."""
        f = np.ones(s.n)
        if rang != "pirogue":
            f[s.net.ravel()] = facteur_reseau
        if eviter is not None:
            f[eviter] *= 6.0
        s.G.data = s.base[rang] * f[s.G.indices]
        dist, pred = dijkstra(s.G, indices=depart, return_predecessors=True)
        d = np.where(cibles, dist, np.inf)
        fin = int(np.argmin(d))
        if not np.isfinite(d[fin]):
            return None
        route = [fin]
        while route[-1] != depart and pred[route[-1]] >= 0:
            route.append(int(pred[route[-1]]))
        return route[::-1]

    def ajouter(s, route, rang):
        """Ne garde que les tronçons neufs : un chemin déjà là se partage."""
        if route is None or len(route) < 2:
            return
        urb = s.urb.ravel()
        neuf = [(min(a, b), max(a, b)) not in s.aretes and not (urb[a] and urb[b]) for a, b in zip(route, route[1:])]
        pres = ndi.binary_dilation(s.net & ~s.urb, np.ones((3, 3), bool)).ravel()
        k = 0
        ajout = []
        while k < len(neuf):
            if not neuf[k]:
                k += 1
                continue
            a = k
            while k < len(neuf) and neuf[k]:
                k += 1
            troncon = route[a:k + 1]
            if len(troncon) > 4 and all(pres[n] for n in troncon[1:-1]):
                continue                                       # double d'un chemin voisin
            ajout.append(troncon)
        for t in ajout:
            s.runs.append((rang, t))
            s.aretes.update((min(a, b), max(a, b)) for a, b in zip(t, t[1:]))
            for n in t:
                s.net.ravel()[n] = True

    def rejoindre(s, depart, rang, boucle=True):
        """Relie un point au réseau, puis par un second trajet ailleurs : une boucle plutôt qu'un cul-de-sac."""
        premier = s.tracer(depart, rang, s.net.ravel())
        if premier is None:
            return
        cibles = s.net.ravel().copy()
        s.ajouter(premier, rang)
        if not boucle:
            return
        x, y = s.xy(premier[-1])
        jj, ii = np.meshgrid(np.arange(s.nx), np.arange(s.ny))
        loin = np.hypot(s.c.X0 + jj * s.R - x, s.c.Y0 + ii * s.R - y).ravel() > 550
        second = s.tracer(depart, rang, cibles & loin, eviter=np.array(premier[1:-1], int))
        if second is None:
            return
        longueur = len(second) * s.R
        xa, ya = s.xy(depart)
        if longueur < 3200 or longueur < 3 * math.hypot(x - xa, y - ya):
            s.ajouter(second, rang)

    # ------------------------------------------------------------- les quatre passes
    def construire(s):
        c = s.c
        s.mesures, vu = [], [0]

        def mesure(nom):
            km = sum(math.hypot(*np.subtract(s.xy(a_), s.xy(b_))) for _, t_ in s.runs[vu[0]:] for a_, b_ in zip(t_, t_[1:])) / 1000
            vu[0] = len(s.runs)
            s.mesures.append((nom, round(km, 1)))

        lieux = {k: v["xy"] for k, v in c.lieux.items()}
        for p in c.pois:
            lieux.setdefault(p["id"], p["xy"])
        # 0. les terres séparées (autre rive, îles) : un bac, et pour l'autre rive deux
        lab, tailles, principale = s.lab, s.tailles, s.principale
        for k in np.argsort(tailles)[::-1]:
            if k == principale or not tailles[k]:
                continue
            parmi = lab == k
            ii, jj = np.nonzero(parmi)
            face = lab.ravel() == principale
            if tailles[k] * s.R ** 2 > 3e6:                    # l'autre rive : un bac en ville, un à la plantation
                quais = []
                for x in (2500.0, -1500.0):
                    j_ = s.ij(x, 0)[1]
                    eaux = np.flatnonzero((s.genre[:, j_] == 2) & s.mouille[:, j_])
                    traversee = [i_ * s.nx + j_ for i_ in range(eaux.min() - 2, eaux.max() + 3)]
                    s.ajouter(traversee, "sentier")            # du sud (petits i) au nord
                    cibles = s.net.ravel() & face
                    cibles[traversee] = False
                    s.ajouter(s.tracer(traversee[-1], "sentier", cibles), "sentier")
                    quais.append(traversee[0])
                cible = np.zeros(s.n, bool)
                cible[quais[1]] = True
                s.ajouter(s.tracer(quais[0], "sentier", cible), "sentier")
                continue
            x, y = c.X0 + jj.mean() * s.R, c.Y0 + ii.mean() * s.R
            s.ajouter(s.tracer(s.noeud(x, y, parmi), "sentier", s.net.ravel() & face & ~s.urb.ravel()), "sentier")
        mesure("bacs")
        # 1. chemins carrossables entre les lieux habités
        habites = [k for k in VILLAGES if k in lieux]
        for k in habites:
            s.ajouter(s.tracer(s.noeud(*lieux[k]), "chemin", s.net.ravel()), "chemin")
        for k in habites:
            autre = min((a for a in habites if a != k), key=lambda a: math.dist(lieux[a], lieux[k]))
            cible = np.zeros(s.n, bool)
            cible[s.noeud(*lieux[autre])] = True
            s.ajouter(s.tracer(s.noeud(*lieux[k]), "chemin", cible, facteur_reseau=0.45), "chemin")
        mesure("villages")
        # 1 bis. bourgs, hameaux et fermes de villages.json : un chemin jusqu'au réseau, puis leurs rues en font partie
        for _, xy, _, rues in getattr(c, "habites", []):
            n = s.noeud(*xy)
            if (ndi.distance_transform_edt(~s.net) * s.R).ravel()[n] > 40:
                s.ajouter(s.tracer(n, "chemin", s.net.ravel()), "chemin")
            if rues:
                s.net |= raster(rues, s.net.shape, c.X0, c.Y0, s.R)
        mesure("habitations")
        # 2. d'une zone à l'autre, par un second trajet que celui des routes
        centres = {z["num"]: z["xy"] for z in c.zones}
        for a, b in LIAISONS:
            cible = np.zeros(s.n, bool)
            cible[s.noeud(*centres[b])] = True
            s.ajouter(s.tracer(s.noeud(*centres[a]), "sentier", cible, facteur_reseau=0.3), "sentier")
        mesure("liaisons")
        # 3. chaque haut lieu, lieu et point d'intérêt
        sauvage = [c.noms.index(n) for n in SAUVAGE]
        for k, (x, y) in lieux.items():
            n = s.noeud(x, y)
            d = ndi.distance_transform_edt(~s.net) * s.R
            if d.ravel()[n] > 40:
                s.rejoindre(n, "sente" if s.mil.ravel()[n] in sauvage else "sentier")
        mesure("lieux")
        # 4. combler : on va chercher le point le plus loin de tout chemin, jusqu'à ce que plus aucun ne le soit trop
        a_voir = s.ok & (tailles[lab] > 0)
        zones = np.array([c.zone_de.get(n_, 0) for n_ in c.noms])[s.mil]
        total = np.bincount(zones[a_voir], minlength=18)
        fenetre = {PRES: int(2 * PRES / s.R) | 1, LOIN: int(2 * LOIN / s.R) | 1}
        for tour in range(500):
            d = ndi.distance_transform_edt(~s.net) * s.R
            trop = a_voir & (d > s.lim)
            # les zones encore en dessous de la part visée
            reste = np.bincount(zones[trop], minlength=18)
            courtes = np.flatnonzero(reste > (1 - PART_VISEE) * total)
            trop &= np.isin(zones, courtes)
            if not trop.any():
                break
            # le point le plus loin de tout, pondéré par la surface encore à couvrir autour de lui
            f = trop.astype(np.float32)
            gain = np.where(s.lim > PRES, ndi.uniform_filter(f, fenetre[LOIN]), ndi.uniform_filter(f, fenetre[PRES]))
            n = int(np.argmax(np.where(trop, gain, -1)))
            avant = int(s.net.sum())
            s.rejoindre(n, "sente" if s.mil.ravel()[n] in sauvage else "sentier", boucle=False)
            if int(s.net.sum()) == avant or not s.net.ravel()[n]:
                i, j = divmod(n, s.nx)
                a_voir[max(0, i - 2):i + 3, max(0, j - 2):j + 3] = False
        s.tours = tour
        mesure("comblement")
        # 5. les culs-de-sac qui restent, quand un autre chemin passe près
        for n in s.culs_de_sac():
            x, y = s.xy(n)
            if min(math.hypot(x - a, y - b) for a, b in lieux.values()) < 80:
                continue
            propre = next(t for _, t in s.runs if n in (t[0], t[-1]))
            suite = propre[:14] if propre[0] == n else propre[-14:]
            moi = np.zeros(s.net.shape, bool)
            moi.ravel()[propre] = True
            moi = ndi.binary_dilation(moi, np.ones((3, 3), bool), 5).ravel()
            cibles = s.net.ravel() & ~moi
            eviter = np.flatnonzero(moi)
            r = s.tracer(n, "sente", cibles, eviter=eviter[np.hypot(*(np.array(np.divmod(eviter, s.nx)) - np.array(divmod(n, s.nx))[:, None])) > 1.5])
            if r is not None and len(r) * s.R < 700:
                s.ajouter(r, "sente")
        mesure("culs-de-sac")
        # 6. les chenaux à la pirogue
        s.pirogues = []
        for a, b in CHENAUX:
            cible = np.zeros(s.n, bool)
            eau = s.mouille & np.isin(s.genre, (2, 3, 4, 5))
            if a not in lieux or b not in lieux:
                continue
            cible[s.noeud(*lieux[b], parmi=eau)] = True
            r = s.tracer(s.noeud(*lieux[a], parmi=eau), "pirogue", cible)
            if r is not None:
                s.pirogues.append(c.adoucir([s.xy(k) for k in r]))

    def culs_de_sac(s):
        degre = {}
        for a, b in s.aretes:
            degre[a] = degre.get(a, 0) + 1
            degre[b] = degre.get(b, 0) + 1
        urb = s.urb.ravel()
        return [n for _, t in s.runs for n in (t[0], t[-1]) if degre.get(n) == 1 and not urb[n]]

    # ------------------------------------------------------------- tracés, ouvrages, sol, plantes
    def fin(s, p):
        i = np.clip(np.round((p[:, 1] - s.c.Y0) / s.c.PAS).astype(int), 0, s.c.h.shape[0] - 1)
        j = np.clip(np.round((p[:, 0] - s.c.X0) / s.c.PAS).astype(int), 0, s.c.h.shape[1] - 1)
        return i, j

    def lacets(s, p):
        """Zigzags là où le tracé monte raide."""
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        if L[-1] < 80:
            return p
        t = np.arange(0, L[-1], 8.0)
        t = np.append(t, L[-1])
        q = np.column_stack([np.interp(t, L, p[:, 0]), np.interp(t, L, p[:, 1])])
        z = s.c.h[s.fin(q)]
        raide = ndi.uniform_filter1d(np.abs(np.gradient(z, t)), 9)
        a = np.clip((raide - 0.2) / 0.15, 0, 1) * 14.0 * np.clip(np.minimum(t, L[-1] - t) / 40, 0, 1)
        if a.max() < 1:
            return p
        d = np.gradient(q, axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
        return q + np.column_stack([-d[:, 1], d[:, 0]]) * (a * np.sin(t * 2 * math.pi / 76))[:, None]

    def finir(s):
        """Renvoie (tracés [rang, points xyz, zone], ouvrages, ponts pour le rendu)."""
        c = s.c
        traces, ouvrages, ponts = [], [], []
        zone_mil = np.array([c.zone_de.get(n, 0) for n in c.noms])
        for rang, t in s.runs:
            p = s.lacets(np.asarray(c.adoucir([s.xy(k) for k in t], 2), float))
            L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
            if L[-1] < 1:
                continue
            u = np.append(np.arange(0, L[-1], 3.0), L[-1])
            q = np.column_stack([np.interp(u, L, p[:, 0]), np.interp(u, L, p[:, 1])])
            ij = s.fin(q)
            mouille = ~np.isnan(c.eau[ij])
            mil = c.milieu[ij]
            zs = np.where(mouille, np.nan_to_num(c.eau[ij]) + 1.0, c.h[ij])
            zone = int(np.bincount(zone_mil[mil]).argmax())
            traces.append(dict(rang=rang, zone=zone, long=float(L[-1]), q=q, z=zs, sec=~mouille,
                               milieu=c.noms[int(np.bincount(mil).argmax())]))
            lab, n = ndi.label(mouille)
            for k in range(1, n + 1):
                idx = np.flatnonzero(lab == k)
                larg = 3.0 * len(idx)
                if larg < 5:
                    continue
                g = int(np.bincount(c.genre[ij][idx]).argmax())
                m = idx[len(idx) // 2]
                zm = int(zone_mil[mil[m]])
                if larg > 140 or (g in (1, 2) and larg > 35):
                    genre = "bac"
                elif g == 6:
                    genre = "passage sur la glace"
                elif g == 5 or zm in (10, 11):
                    genre = "passerelle de planches"
                elif larg < 14:
                    genre = "gué"
                else:
                    genre = "pont de bois"
                ouvrages.append(dict(type=genre, zone=zm, longueur=int(round(larg)), xy=[round(float(v), 1) for v in q[m]],
                                     bouts=[[round(float(v), 1) for v in q[idx[0]]], [round(float(v), 1) for v in q[idx[-1]]]]))
                if genre in ("passerelle de planches", "pont de bois"):
                    a, b = max(idx[0] - 2, 0), min(idx[-1] + 2, len(q) - 1)
                    niv = float(np.nan_to_num(c.eau[ij][m]))
                    haut = niv + (0.8 if genre == "passerelle de planches" else 2.0)
                    ks = np.unique(np.append(np.arange(a, b, 4), b))
                    zp = np.full(len(ks), haut)
                    zp[0], zp[-1] = max(float(c.h[ij][a]), haut), max(float(c.h[ij][b]), haut)
                    pts = np.column_stack([q[ks], zp]).round(1).tolist()
                    ponts.append(dict(genre="sentier", pts=pts, eau=niv))
        s.traces = traces
        return ouvrages, ponts

    def peindre(s, col):
        """Peint les chemins sur le sol (au sec seulement)."""
        c = s.c
        H, W = col.shape[:2]
        for rang in ("sente", "sentier", "chemin"):
            par_teinte = {}
            for t in s.traces:
                if t["rang"] == rang:
                    par_teinte.setdefault(TEINTES.get(t["milieu"], (182, 152, 112)), []).append(t)
            for teinte, ts in par_teinte.items():
                im = Image.new("L", (W, H), 0)
                d = ImageDraw.Draw(im)
                for t in ts:
                    px = (t["q"] - (c.X0, c.Y0)) / c.PAS
                    d.line([tuple(v) for v in px], fill=255, width=RANGS[rang]["large"], joint="curve")
                m = (np.asarray(im) > 0) & np.isnan(c.eau)
                f = RANGS[rang]["fondu"]
                col[m] = np.clip(col[m] * (1 - f) + np.array(teinte) * f, 0, 255).astype(np.uint8)
        return col

    def degager(s, veg):
        """Retire ce qui pousse sur le tracé."""
        for rang, r in RANGS.items():
            pts = [t["q"][t["sec"]] for t in s.traces if t["rang"] == rang]
            if not pts:
                continue
            d = cKDTree(np.concatenate(pts)).query(veg[:, 1:3], distance_upper_bound=r["ecart"])[0]
            veg = veg[~np.isfinite(d)]
        return veg

    def exporter(s):
        res = []
        for t in s.traces:
            k = np.unique(np.append(np.arange(0, len(t["q"]), 5), len(t["q"]) - 1))
            pts = np.column_stack([t["q"][k], t["z"][k]]).round(1).tolist()
            res.append(dict(rang=t["rang"], zone=t["zone"], pts=pts))
        return res
