"""Relief de la grande carte : vraies vallées et plateau en haute montagne, collines douces au sud, parois des mesas.

    python tools/carte_relief.py --base <dossier> --sortie <dossier>     applique monde/commun/relief.json à une carte sans relief

Dernière étape de tools/carte_monde.py, après les îles : la carte est finie en plan, seules les hauteurs changent.
Rien ne se déplace (quartiers, routes, rives, maisons, arbres) ; tout ce qui a une hauteur est reposé, les routes et le rail
gardent une pente douce (déblais et remblais), les quartiers posés et les secteurs semés gardent leur sol.
Ajouts : lacs et ruisseaux d'altitude, sentiers de haute montagne taillés dans la pente, sol, neige et plantes d'altitude.
Graines propres : la même carte à chaque fois.
"""
import argparse
import json
import math
import pickle
import time
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

import carte_erosion as ero
import carte_forets
from carte_bruit import cretes, fbm, lisse
from commun import donnees

RACINE = Path(__file__).resolve().parent.parent
FICHE = RACINE / "monde" / "commun" / "relief.json"
T0 = time.time()


def note(s):
    print("[relief %5.1f s] %s" % (time.time() - T0, s), flush=True)


def courbe(pts, pas=12.0):
    """Courbe lisse (Catmull-Rom) par des points à 2, 3 colonnes ou plus."""
    p = np.array([pts[0]] + list(pts) + [pts[-1]], float)
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        n = max(2, int(np.linalg.norm((c - b)[:2]) / pas))
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.vstack(out + [p[-2][None]])


def abscisse(p):
    return np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.asarray(p, float)[:, :2], axis=0), axis=1))])


def resserre(p, pas):
    s, p = abscisse(p), np.asarray(p, float)
    t = np.linspace(0, s[-1], max(2, int(s[-1] / pas) + 1))
    return np.column_stack([np.interp(t, s, p[:, k]) for k in range(p.shape[1])])


class Relief:
    def __init__(s, c, monde):
        """c : X0, Y0, PAS, h, eau, genre, col, ceau, neige, milieu, veg, bati ; monde : contenu de monde.json."""
        s.d = json.loads(FICHE.read_text(encoding="utf-8"))
        s.c, s.m, s.P = c, monde, c.PAS
        s.h0 = c.h.copy()
        s.h = c.h.astype(np.float32).copy()
        s.NY, s.NX = s.h.shape
        s.x = (c.X0 + np.arange(s.NX) * s.P).astype(np.float32)
        s.y = (c.Y0 + np.arange(s.NY) * s.P).astype(np.float32)
        s.sec = np.isnan(c.eau)
        s.rng = np.random.default_rng(1207)
        s.mesures = {}

    # ------------------------------------------------------------- outils
    def boite(s, x0, y0, x1, y1):
        """Tranche de la grille et coordonnées."""
        j = slice(max(0, int((x0 - s.c.X0) / s.P)), min(s.NX, int((x1 - s.c.X0) / s.P) + 2))
        i = slice(max(0, int((y0 - s.c.Y0) / s.P)), min(s.NY, int((y1 - s.c.Y0) / s.P) + 2))
        return (i, j), *np.meshgrid(s.x[j], s.y[i])

    def lit(s, x, y, champ=None):
        champ = s.h if champ is None else champ
        x, y = np.asarray(x, float), np.asarray(y, float)
        return ndi.map_coordinates(champ, [(y.ravel() - s.c.Y0) / s.P, (x.ravel() - s.c.X0) / s.P], order=1, mode="nearest").reshape(x.shape)

    def ij(s, x, y):
        return (np.clip(np.round((np.asarray(y) - s.c.Y0) / s.P).astype(int), 0, s.NY - 1),
                np.clip(np.round((np.asarray(x) - s.c.X0) / s.P).astype(int), 0, s.NX - 1))

    @staticmethod
    def pres_de(ligne, X, Y, rayon, pas=4.0):
        """Distance à une ligne et valeurs interpolées de ses autres colonnes au point le plus proche (inf au-delà)."""
        q = resserre(ligne, pas)
        d, k = cKDTree(q[:, :2]).query(np.column_stack([X.ravel(), Y.ravel()]), distance_upper_bound=rayon, workers=-1)
        k = np.minimum(k, len(q) - 1)
        return d.reshape(X.shape).astype(np.float32), [q[k, n].reshape(X.shape).astype(np.float32) for n in range(2, q.shape[1])]

    @staticmethod
    def ellipse(X, Y, centre, rayons, cap):
        a = math.radians(cap)
        u, v = X - centre[0], Y - centre[1]
        return np.hypot((u * math.cos(a) + v * math.sin(a)) / rayons[0], (-u * math.sin(a) + v * math.cos(a)) / rayons[1])

    # ------------------------------------------------------------- où l'on peut toucher au relief
    def tenus(s):
        """0 là où le sol d'origine reste (quartiers, secteurs semés), 1 ailleurs."""
        t = s.d["tenus"]
        X, Y = np.meshgrid(s.x, s.y)
        k = np.ones(X.shape, np.float32)
        cx, cy, ang = s.m["ville"]["cathedrale"]
        v = donnees.socle()["vieux_carre"]
        th = ang - v["cap_cathedrale_ville_rad"]
        cv = v["cathedrale_ville"]
        U = cv[0] + math.cos(th) * (X - cx) + math.sin(th) * (Y - cy)
        V = cv[1] - math.sin(th) * (X - cx) + math.cos(th) * (Y - cy)

        def rect(a, b, r, fondu):
            d = np.hypot(np.maximum(np.maximum(r[0] - a, a - r[2]), 0), np.maximum(np.maximum(r[1] - b, b - r[3]), 0))
            np.minimum(k, lisse(0.12 * fondu, fondu, d), out=k)

        rect(U, V, v["emprise_sol"], t["fondu_ville"])
        for Z in donnees.places().values():
            if Z["actif"]:
                c, sn = math.cos(math.radians(Z["cap"])), math.sin(math.radians(Z["cap"]))
                a, b = (U - Z["u"]) * c + (V - Z["v"]) * sn, -(U - Z["u"]) * sn + (V - Z["v"]) * c
                rect(a, b, Z["emprise"], t["fondu_quartier"] if Z["z"] < 100 else t["fondu_mont"])
                if Z["z"] >= 100 and Z.get("sol"):                             # un quartier de montagne : son vrai sol, que la carte ne connaissait qu'à ses bords
                    s.sol_propre(Z, a, b)
        for f in sorted((RACINE / "monde" / "zones").glob("*/nature/*.json")):
            b = json.loads(f.read_text(encoding="utf-8"))
            if isinstance(b, dict) and "boite" in b:
                rect(X, Y, b["boite"], t["fondu_secteur"])
        s.k = k
        s.X, s.Y = X, Y
        noms = s.m["milieux"]
        plats = np.isin(s.c.milieu, [noms.index(n) for n in ("ville", "faubourgs", "industrie", "bayou", "delta") if n in noms])
        s.k_plat = k * lisse(30, 420, (ndi.distance_transform_edt(~plats) * s.P).astype(np.float32))     # zones plates par nature

    def sol_propre(s, Z, a, b):
        """Recopie dans la carte le sol d'un quartier (grille en cm de son dossier Data) : plans, vues et versants voisins partent du vrai terrain."""
        o = (RACINE / "unreal" / "VieuxCarre" / Z["sol"]).read_bytes()
        nx, ny, pas = np.frombuffer(o, "<i4", 3)
        g = np.frombuffer(o, "<i2", int(nx) * int(ny), 12).reshape(int(ny), int(nx)) / 100.0 * Z.get("sol_echelle", 1) + Z["z"]
        x0, y0, x1, y1 = Z["emprise"]
        m = (a >= x0) & (a <= x1) & (b >= y0) & (b <= y1)
        h = ndi.map_coordinates(ndi.uniform_filter(g, max(1, int(round(s.P / (pas / 100.0))))), [(b[m] - y0) / (pas / 100.0), (a[m] - x0) / (pas / 100.0)], order=1, mode="nearest")
        s.h[m] = s.h0[m] = h.astype(np.float32)

    # ------------------------------------------------------------- haute montagne
    def montagne(s):
        """Le nord se soulève et l'eau le creuse ; les vallées de la fiche, les eaux et les abords sont ses points bas."""
        D = s.d["montagne"]
        f, X, Y = s.boite(*D["large"])
        h, sec = s.h[f].copy(), s.sec[f]
        x0, y0, x1, y1 = D["boite"]
        d_mer = (ndi.distance_transform_edt(s.c.genre[f] != 1) * s.P).astype(np.float32)
        d_eau = (ndi.distance_transform_edt(sec) * s.P).astype(np.float32)
        lisse_h = ndi.gaussian_filter(h, 22)
        haut = lisse(470, 760, lisse_h + 260 * lisse(3900, 4500, Y) * lisse(60, 500, d_mer)) * lisse(y0, y0 + 350, Y) * lisse(x0, x0 + 300, X) * lisse(x1, x1 - 500, X)
        BX = X + fbm(X, Y, 420, 4, 0.55, 700) * 60
        BY = Y + fbm(X, Y, 420, 4, 0.55, 701) * 60
        var = np.clip(0.5 + fbm(X, Y, 300, 3, 0.5, 703), 0, 1)
        # fonds de vallée : largeur changeante, un peu creusés au milieu
        fond, zf = np.zeros(X.shape, np.float32), np.zeros(X.shape, np.float32)
        pres = np.full(X.shape, np.inf, np.float32)
        for v in D["vallees"]:
            l = courbe(np.column_stack([np.array(v["pts"], float), v["fond"]]))
            d, (z, w) = s.pres_de(l, BX, BY, 420)
            w = w * (0.55 + 0.95 * var)
            r = d / np.maximum(w, 1)
            m = r < pres
            pres = np.where(m, r, pres)
            zf = np.where(m, z + np.minimum(d, w) * 0.05 + fbm(X, Y, 120, 3, 0.5, 707) * 2.5, zf)
            fond = np.maximum(fond, lisse(1.35, 0.95, r))
        s.plats = []
        for p in D["plateaux"]:
            e = s.ellipse(BX, BY, p["centre"], p["rayons"], p["cap"])
            z = p["z"] + (X - p["centre"][0]) * p["pente"][0] + (Y - p["centre"][1]) * p["pente"][1] + fbm(X, Y, 170, 3, 0.5, 704) * p["bosses"]
            w = lisse(1.10, 0.90, e)
            zf = zf + (z - zf) * np.where(fond > 0, w, w > 0)
            fond = np.maximum(fond, w)
            s.plats.append((p, w))
        fond = fond * sec
        # roche : tient plus raide près des sommets nommés et sur la côte nord
        dur = np.zeros(X.shape, np.float32)
        for p in D["sommets"]:
            dur = np.maximum(dur, p.get("force", 1.0) * lisse(p["rayon"] * 1.1, p["rayon"] * 0.25, np.hypot(BX - p["xy"][0], BY - p["xy"][1])))
        # versant de la mer : une muraille, que le joueur ne voit que du balcon ; côté terre, des pentes douces
        d_val = ndi.distance_transform_edt(fond < 0.5) * s.P
        cote = lisse(0.62, 0.44, d_mer / np.maximum(d_mer + d_val, 1)) * lisse(1500, 1150, d_mer) * lisse(4000, 4700, Y + np.maximum(-X - 4200, 0) * 0.8)
        talus = 0.50 + 0.30 * np.clip(0.5 + fbm(X, Y, 520, 4, 0.5, 708), 0, 1) + 0.34 * dur * haut + 1.25 * cote * haut
        # bancs durs : ressauts de falaise entre deux éboulis
        banc = lisse(0.55, 0.9, np.sin(h / 31.0 + fbm(X, Y, 700, 3, 0.5, 709) * 7) * 0.5 + 0.5)
        talus = talus * (0.90 + 0.28 * banc * haut)
        monte = 26 * haut * (0.8 + 0.6 * dur) + 1.2 * (1 - haut) * lisse(90, 260, lisse_h)
        K = (0.05 + 0.025 * haut) * (0.7 + 0.6 * var) * (1 - 0.85 * cote * haut)
        r_ = s.c.neige[f][:, :, 1].astype(np.float32) / 255.0
        libre = lisse(8, 26, d_eau) * (1 - np.clip(r_ * 2, 0, 1)) * s.k[f] * lisse(60, 170, lisse_h + 100 * haut) * sec
        libre *= lisse(D["large"][1], D["large"][1] + 400, Y)
        # les routes gardent leur sol : le relief monte à partir d'elles
        fixe = np.zeros(X.shape, bool)
        for l in s.m["routes"]:
            q = resserre(np.asarray(l, float)[:, :2], 5.0)
            q = q[(q[:, 0] > X[0, 0]) & (q[:, 0] < X[0, -1]) & (q[:, 1] > Y[0, 0]) & (q[:, 1] < Y[-1, 0])]
            fixe[((q[:, 1] - Y[0, 0]) / s.P).round().astype(int), ((q[:, 0] - X[0, 0]) / s.P).round().astype(int)] = True
        fixe_d = ndi.distance_transform_edt(~fixe) * s.P
        libre *= lisse(14, 34, fixe_d)
        libre = np.where(fond > 0.5, 0, libre * (1 - fond))
        depart = np.where(fond > 0.5, zf, np.where(haut > 0, np.minimum(h, 900 + (h - 900) * (1 - haut)), h))
        n = 2
        note("vallées")
        z = ero.soulever(depart[::n, ::n], s.P * n, libre[::n, ::n].astype(np.float32), monte[::n, ::n], K[::n, ::n], talus[::n, ::n], tours=46)
        note("soulèvement et érosion")
        z = ndi.zoom(z, (h.shape[0] / z.shape[0], h.shape[1] / z.shape[1]), order=1)
        # les arêtes calculées suivent la grille : on les ondule, sauf près de ce qui est tenu
        d_t = np.minimum(ndi.distance_transform_edt(libre > 0.02) * s.P, 160) / 160
        ox = (fbm(X, Y, 340, 3, 0.5, 712) * 95 + fbm(X, Y, 95, 3, 0.5, 713) * 26) * d_t
        oy = (fbm(X, Y, 340, 3, 0.5, 714) * 95 + fbm(X, Y, 95, 3, 0.5, 715) * 26) * d_t
        I_, J_ = np.meshgrid(np.arange(h.shape[0]), np.arange(h.shape[1]), indexing="ij")
        z = ndi.map_coordinates(z, [I_ + oy / s.P, J_ + ox / s.P], order=1, mode="nearest")
        z = ndi.gaussian_filter(z, 1.3)
        rude = lisse(0.35, 0.95, np.hypot(*np.gradient(ndi.gaussian_filter(z, 2), s.P))) * libre
        z += rude * ((cretes(BX, BY, 130, 4, 705, 1.3) - 0.45) * 11 + fbm(X, Y, 40, 3, 0.55, 706) * 2.4)
        # d'un fond de vallée ou d'une rive, le sol monte peu à peu (vallée en U), sans paroi ; plus raide près des sommets nommés
        ferme = (fond > 0.6) | (~sec & (d_mer > 0) & (lisse_h > 250))
        niveau = np.where(sec, depart, np.nan_to_num(s.c.eau[f]) + 1.0)
        # chaque niveau de source a sa propre distance : on garde le plafond le plus bas et le talon le plus haut, sans saut entre voisins
        ravin = cretes(BX, BY, 170, 4, 716, 1.3)
        raide = 0.64 + 0.30 * np.clip(0.5 + fbm(X, Y, 620, 2, 0.5, 717), 0, 1) + 0.55 * dur
        pied = 95.0 * (1 - 0.6 * dur)
        aval = 0.56 + 0.12 * fbm(X, Y, 620, 2, 0.5, 711)
        cap_, talon = np.full(z.shape, 1e5, np.float32), np.full(z.shape, -1e5, np.float32)
        digue = np.full(z.shape, -1e5, np.float32)
        # versant sous une rivière haute : pente changeante, éperons et ravins de plus en plus marqués en s'éloignant, jamais un éventail lisse
        eperon = 0.62 * cretes(BX, BY, 380, 3, 726, 1.2) + 0.38 * ravin
        versant = 0.62 + 0.26 * fbm(X, Y, 700, 3, 0.5, 727)
        crans = np.percentile(niveau[ferme], np.linspace(0, 100, 15))
        for bas_, haut_ in zip(crans, crans[1:]):
            src = ferme & (niveau >= bas_) & (niveau <= haut_)
            if not src.any():
                continue
            dd, (ii, jj) = ndi.distance_transform_edt(~src, return_indices=True)
            dd = (dd * s.P).astype(np.float32)
            bord = ndi.gaussian_filter(niveau[ii, jj].astype(np.float32), 7)
            cap_ = np.minimum(cap_, bord + raide * dd - (raide - 0.16) * pied * (1 - np.exp(-dd / pied)) + (ravin - 0.45) * np.minimum(dd, 180) * 0.16)
            if (src & ~sec).any():                                            # une rivière haute garde un versant sous sa rive, jamais une digue
                dd, (ii, jj) = ndi.distance_transform_edt(~(src & ~sec), return_indices=True)
                dd = (dd * s.P).astype(np.float32)
                digue = np.maximum(digue, ndi.gaussian_filter(niveau[ii, jj].astype(np.float32), 3) + 0.5 - np.maximum(dd - 10, 0) * versant
                                   - np.minimum(np.maximum(dd - 14, 0) * 0.42, 95) * np.clip(1.15 - eperon * 1.35, 0, 1))
            if not (src & sec).any():
                continue
            dd, (ii, jj) = ndi.distance_transform_edt(~(src & sec), return_indices=True)          # les fonds de vallée seuls : l'eau n'a pas de talon
            dd = (dd * s.P).astype(np.float32)
            bord = ndi.gaussian_filter(niveau[ii, jj].astype(np.float32), 7)
            talon = np.maximum(talon, bord - np.maximum(dd - 10, 0) * aval - np.maximum(dd - 420, 0) * 0.7 - np.minimum(dd * 0.14, 34) * np.clip(ravin * 1.4 - 0.2, 0, 1))
        tenu = (s.k[f] < 0.03) & sec                                          # un quartier posé en hauteur : un vrai versant sous lui, pas un mur
        if tenu.any():
            dd, (ii, jj) = ndi.distance_transform_edt(~tenu, return_indices=True)
            dd = (dd * s.P).astype(np.float32)
            bord = ndi.gaussian_filter(h[ii, jj].astype(np.float32), 5)
            sous = bord - np.maximum(dd - 6, 0) * versant - np.minimum(np.maximum(dd - 10, 0) * 0.42, 95) * np.clip(1.15 - eperon * 1.35, 0, 1)
            digue = np.maximum(digue, np.where(dd < 900, sous, -1e5))
        e_ = np.clip(0.5 + (z - cap_) / 50, 0, 1)                             # raccord arrondi, sans arête
        z = z + (cap_ - z) * e_ - 25 * e_ * (1 - e_) * 0.5
        # et vers l'aval, sous une vallée en balcon, un long versant raviné : jamais une vallée perchée sur un mur
        z = np.where(sec, np.maximum(z, talon - 500 * lisse(90, 20, d_eau)), z)
        z = np.where(sec, np.maximum(z, digue), z)
        neuf = np.where(fond > 0, z + (zf - z) * lisse(0.25, 0.75, fond), z)
        k = np.maximum(np.maximum(libre, fond * s.k[f]), lisse(2, 14, np.maximum(talon, digue) - h) * s.k[f] * (fixe_d > 14) * sec)
        s.h[f] = np.where(sec, h + (neuf - h) * lisse(0, 0.25, k), s.h[f])
        s.h[f] = ero.eboulis(s.h[f], np.maximum(talus * 1.15, 1.0).astype(np.float32), s.P, 6, (sec * lisse(0, 0.25, k)).astype(np.float32), 0.2)
        lab, _ = ndi.label(~sec & (d_mer > 0) & (lisse_h > 250))
        aire = np.bincount(lab.ravel())
        lac = (lab > 0) & (aire[lab] > 400) & (np.nan_to_num(s.c.eau[f]) > 200)
        if lac.any():
            dl, (ii, jj) = ndi.distance_transform_edt(~lac, return_indices=True)
            dl = dl * s.P
            niv = np.nan_to_num(s.c.eau[f])[ii, jj]
            greve = niv + 0.5 + dl * 0.07 + np.maximum(dl - 22, 0) * 0.5 + (fbm(X, Y, 70, 3, 0.5, 718) + 0.3) * np.minimum(dl, 30) * 0.12
            w = lisse(150, 70, dl) * sec * s.k[f]
            s.h[f] = s.h[f] + (np.minimum(s.h[f], greve) - s.h[f]) * w
        s.fond = np.zeros(s.h.shape, np.float32)
        s.fond[f] = fond
        s.haut = np.zeros(s.h.shape, np.float32)
        s.haut[f] = haut
        s.fait = np.zeros(s.h.shape, np.float32)
        s.fait[f] = lisse(0, 0.25, k)
        g_ = np.hypot(*np.gradient(s.h[f], s.P))[sec & (haut > 0.4) & (d_mer > 1300) & (Y < 5950)]
        s.mesures["pentes_montagne_%"] = {"moins de 30": round(100 * float((g_ < .3).mean())), "30 à 70": round(100 * float(((g_ >= .3) & (g_ < .7)).mean())),
                                          "70 à 120": round(100 * float(((g_ >= .7) & (g_ < 1.2)).mean())), "plus de 120": round(100 * float((g_ >= 1.2).mean()), 1),
                                          "plus de 170": round(100 * float((g_ >= 1.7).mean()), 1)}
        note("montagne")

    # ------------------------------------------------------------- sites remarquables
    def site(s, f, neuf, w, falaise=None):
        """Pose un site sculpté : w (0 à 1) dit où ; ni dans un quartier, ni sur une route, ni dans l'eau."""
        if s.fixe is None:
            m = np.ones(s.h.shape, bool)
            for l in s.m["routes"] + s.m["rail"]:
                i, j = s.ij(*resserre(np.asarray(l, float)[:, :2], 5.0).T)
                m[i, j] = False
            s.fixe = lisse(12, 60, ndi.distance_transform_edt(m) * s.P).astype(np.float32)
        w = w * s.k[f] * s.fixe[f] * s.sec[f]
        neuf = np.where(w > 0, neuf, s.h[f])
        if not np.isfinite(neuf).all():
            raise SystemExit("site : hauteur inconnue")
        s.h[f] = (s.h[f] + (neuf - s.h[f]) * w).astype(np.float32)
        s.fait[f] = np.maximum(s.fait[f], np.clip(w * 3, 0, 1))
        if falaise is not None:
            s.teintes.append((f, w, falaise))

    def cornes(s):
        """Pics et aiguilles : flancs concaves (doux au pied, raides en haut) et arêtes en étoile, comme le gel et les glaciers les taillent."""
        s.fixe, s.teintes = None, []
        D = s.d["montagne"]
        for n, p in enumerate(D["pics"]):
            R = p["rayon"]
            x, y = p["xy"]
            f, X, Y = s.boite(x - R * 1.7, y - R * 1.7, x + R * 1.7, y + R * 1.7)
            z0 = ndi.gaussian_filter(s.h[f], R / s.P * 0.28)
            d = np.hypot(X - x, Y - y)
            anneau = lisse(1.35, 1.0, d / R) * lisse(0.55, 0.9, d / R)
            zb = float((z0 * anneau).sum() / anneau.sum()) * 0.5 + 0.5 * z0                                     # le pied suit les alentours, pas la bosse
            H = p["z"] - zb
            # un massif, pas un cône : la cime, puis des épaules et des sommets secondaires échelonnés sur ses arêtes
            grand = R >= 420
            r_ = np.random.default_rng(4100 + n)
            cap = r_.uniform(0, math.pi)
            cimes = [(x, y, R, 1.0, n)]
            if grand:
                for k, (loin, haut) in enumerate(((0.46, 0.60), (0.58, 0.50), (0.74, 0.40), (0.64, 0.33))):
                    a_ = cap + (0, math.pi, 0.25, 1.65)[k] + r_.normal(0, 0.22)
                    cimes.append((x + math.cos(a_) * R * loin, y + math.sin(a_) * R * loin, R * r_.uniform(0.50, 0.66), haut * r_.uniform(0.93, 1.05), n + 31 * (k + 1)))
            c, q = None, None
            for x_, y_, R_, part, g_ in cimes:
                gx, gy = X + fbm(X, Y, R_ * 0.7, 4, 0.55, 800 + g_) * R_ * 0.16 - x_, Y + fbm(X, Y, R_ * 0.7, 4, 0.55, 840 + g_) * R_ * 0.16 - y_
                if grand:                                                      # allongé dans le sens du massif ; une face tombe, l'autre s'étale
                    u, v = gx * math.cos(cap) + gy * math.sin(cap), -gx * math.sin(cap) + gy * math.cos(cap)
                    gx, gy = u / 1.16, v * np.where(v > 0, 1.12, 0.88)
                th, d = np.arctan2(gy, gx), np.hypot(gx, gy)
                na, ph = p.get("aretes", 4), g_ * 1.7
                ar = 1 - np.abs(np.sin(na * th / 2 + ph + np.sin(th * 2 + g_) * 0.35 + d / R_ * 0.6))          # 1 sur l'arête, vive
                q_ = np.clip(d / (R_ * (0.78 + 0.72 * ar ** 1.3)), 0, 1)
                c_ = H * part * (1 - q_) ** p.get("creux", 2.0)
                if grand:                                                      # l'arête monte par ressauts : brèches et gendarmes
                    c_ = c_ + np.maximum(H, 0) * part * 0.05 * ar ** 3 * fbm(X, Y, R_ * 0.17, 3, 0.55, 860 + g_) * lisse(0.03, 0.15, q_) * lisse(0.9, 0.5, q_)
                k_ = 0.07 * np.maximum(H, 1.0)
                if c is None:
                    c, q = c_, q_
                else:                                                          # réunion adoucie : des cols, pas des plis
                    e = np.clip(0.5 + (c_ - c) / (2 * k_), 0, 1)
                    c, q = c + (c_ - c) * e + k_ * e * (1 - e) * lisse(0.02, 0.2, np.minimum(q, 1.0)), np.minimum(q, q_)
            c = zb + c
            c += (cretes(X, Y, R * 0.22, 5, 880 + n, 1.3) - 0.45) * 0.085 * np.maximum(H, 0) * lisse(1.0, 0.6, q) * lisse(0.02, 0.2, q)
            neuf = s.h[f] + (c - s.h[f]) * np.where(c > s.h[f], lisse(1.0, 0.75, q), lisse(0.95, 0.35, q))
            eau_ = ~s.sec[f] & (s.c.genre[f] != 1)
            if grand and eau_.any():                                           # au bord d'un lac : une grève, un éboulis, puis la face ; jamais un mur dans l'eau
                dl, (ii, jj) = ndi.distance_transform_edt(~eau_, return_indices=True)
                dl = np.maximum(ndi.gaussian_filter((dl * s.P).astype(np.float32), 2) + fbm(X, Y, 180, 3, 0.5, 745) * 30 * lisse(20, 120, dl * s.P), 0)
                lim = np.nan_to_num(s.c.eau[f])[ii, jj] + 1 + 0.12 * np.minimum(dl, 30) + 0.62 * np.clip(dl - 30, 0, 110) + 1.35 * np.maximum(dl - 140, 0)
                lim += (cretes(X, Y, 190, 4, 746, 1.2) - 0.45) * np.minimum(dl * 0.3, 70)
                neuf = np.where(dl < 700, np.minimum(neuf, np.maximum(lim, np.minimum(s.h[f], lim + 20))), neuf)
            libre = lisse(15, 130, ndi.distance_transform_edt(s.fond[f] < 0.4) * s.P)
            s.site(f, neuf, libre * lisse(1.0, 0.94, q))
        note("pics")
        for p in s.d["sites"]:
            x, y = p["xy"]
            R = p["rayon"]
            f, X, Y = s.boite(x - R * 1.3 - 80, y - R * 1.3 - 80, x + R * 1.3 + 80, y + R * 1.3 + 80)
            gx, gy = X + fbm(X, Y, 90, 4, 0.55, 900) * 22 - x, Y + fbm(X, Y, 90, 4, 0.55, 901) * 22 - y
            h = s.h[f]
            d_eau = (ndi.distance_transform_edt(s.sec[f]) * s.P).astype(np.float32)
            a = math.radians(p.get("cap", 0))
            u, v = gx * math.cos(a) + gy * math.sin(a), -gx * math.sin(a) + gy * math.cos(a)       # u : vers le vide
            if p["genre"] == "belvedere":
                # une croupe monte de l'arrière-pays et s'arrête net sur l'eau ; au bout, une dalle presque plate
                dalle = p["z"] + v * 0.02 + fbm(X, Y, 40, 3, 0.5, 902) * 1.2
                croupe = dalle - np.maximum(-u - p["dalle"], 0) * 0.10 - np.maximum(np.abs(v) - p["dalle"] * 0.55, 0) * (0.42 + 0.2 * fbm(X, Y, 130, 3, 0.5, 903))
                croupe -= np.maximum(np.abs(v) - 160, 0) * 0.35
                paroi = d_eau * 2.3 + fbm(X, Y, 60, 4, 0.55, 904) * 26
                paroi += np.sin(paroi / 24.0) * 7                                    # vires et ressauts
                paroi = np.where(np.abs(v) < R * 0.55, paroi, d_eau * 1.5)
                neuf = np.minimum(np.maximum(h, croupe), np.maximum(paroi, h))
                s.site(f, neuf, lisse(R, R * 0.7, np.hypot(gx, gy)), (138, 134, 128))
            elif p["genre"] == "falaise_blanche":
                # la rive est un escalier de cases : distance signée adoucie et ondulée, sinon la paroi se couvre de cannelures régulières
                eau_ = ~s.sec[f]
                d_eau = ndi.gaussian_filter((ndi.distance_transform_edt(~eau_) - ndi.distance_transform_edt(eau_)).astype(np.float32) * s.P, 2.6)
                d_eau = np.maximum(d_eau + (cretes(X, Y, 210, 3, 921, 1.2) - 0.45) * 26 + fbm(X, Y, 75, 3, 0.5, 922) * 9, 0)
                # un front de falaises en vagues, côté mer ; derrière, une prairie en pente douce vers le fleuve
                vf = v + fbm(X, Y, 420, 3, 0.5, 920) * p["vague"] * 0.9 + u * 0.35
                creux = np.abs(np.sin(vf / p["vague"] * 3.1416)) ** 0.8                              # vallons suspendus, irréguliers
                vague = 1 - (1 - creux) * (0.50 * lisse(-R * 0.4, R * 0.75, u) + 0.10) + 0.12 * fbm(X, Y, 200, 3, 0.5, 905)
                mer = lisse(-R * 0.55, R * 0.1, u)
                haut = p["z"] * vague * lisse(1.25, 0.6, np.abs(v) / (R * p.get("long", 1.0)))
                haut *= lisse(-R * 0.95, R * 0.2, u)
                b = p.get("plage", 14) + 9 * fbm(X, Y, 120, 3, 0.5, 906)
                neuf = np.maximum(h * (1 - mer * lisse(40, 12, d_eau)), haut * np.clip((d_eau - b) / 40, 0, 1) ** 0.85)                 # au moins six cases de large : plus raide, la grille la cannelle
                s.site(f, neuf, lisse(R * 1.35, R * 1.2, np.maximum(np.abs(u) * 0.95, np.abs(v) / p.get("long", 1.0))), (232, 226, 208))
            elif p["genre"] == "fente":
                l = courbe(p["pts"], 4.0)
                g = np.gradient(l[:, :2], axis=0)
                g /= np.linalg.norm(g, axis=1, keepdims=True)
                ab = abscisse(l)
                l[:, :2] += np.column_stack([-g[:, 1], g[:, 0]]) * (np.sin(ab / 21) * 11 + np.sin(ab / 9) * 4)[:, None]
                d, (zf,) = s.pres_de(l, X, Y, 40)
                larg = p["large"] / 2 * (1 + 0.5 * fbm(X, Y, 60, 3, 0.5, 907))
                neuf = np.minimum(h, zf + np.maximum(d - larg, 0) * 5.0)
                s.site(f, neuf, np.where(np.isfinite(d), lisse(38, 30, np.minimum(d, 99)), 0), (186, 104, 66))
        note("sites")

    def cirques(s):
        """Après les ruisseaux : falaise en amphithéâtre autour d'une chute, langue de glace d'un glacier."""
        D = s.d["montagne"]
        for p in D["cirques"]:
            x, y = p["xy"]
            R, E = p["rayon"], p["epaisseur"]
            f, X, Y = s.boite(x - R - E - 60, y - R - E - 60, x + R + E + 60, y + R + E + 60)
            gx, gy = X - x, Y - y
            d = np.hypot(gx, gy) + fbm(X, Y, 70, 4, 0.55, 910) * 26
            an = np.abs((np.arctan2(gy, gx) - math.radians(p["cap"]) + math.pi) % (2 * math.pi) - math.pi)
            w = lisse(math.radians(p["ouverture"]), math.radians(p["ouverture"] - 32), an)
            h = s.h[f]
            bord = lisse(R, R + 16, d) * lisse(R + E + 40, R + E * 0.5, d)
            neuf = h + (np.maximum(h, p["haut"] + fbm(X, Y, 45, 3, 0.5, 911) * 5) - h) * bord * w
            pied = p["bas"] + np.maximum(d - R * 0.45, 0) * 0.32 + fbm(X, Y, 30, 3, 0.5, 912) * 2
            neuf = np.where(d < R, neuf + (np.minimum(neuf, pied) - neuf) * w, neuf)
            s.site(f, neuf, np.ones(h.shape) * lisse(R + E + 45, R + E + 20, d))
        for p in D["glaciers"]:
            l = courbe(np.column_stack([np.array(p["pts"], float), p["large"]]), 6.0)
            ab = abscisse(l)
            l = np.column_stack([l, ab])
            f, X, Y = s.boite(l[:, 0].min() - 200, l[:, 1].min() - 200, l[:, 0].max() + 200, l[:, 1].max() + 200)
            d, (z, larg, a_) = s.pres_de(l, X, Y, 190)
            r = np.minimum(d, 1e4) / np.maximum(larg, 1)
            bombe = np.sqrt(np.clip(1 - r ** 2, 0, 1)) * p["epais"] * lisse(ab[-1] + 2, ab[-1] - 45, a_) ** 0.5
            onde = a_ / 27.0 + r ** 2 * 1.3 + fbm(X, Y, 90, 3, 0.5, 914) * 0.8                # crevasses arquées vers l'aval
            fente = np.clip(np.cos(onde * 6.283) * 3 - 2, 0, 1) * lisse(0.95, 0.6, r) * lisse(-0.1, 0.25, fbm(X, Y, 150, 3, 0.5, 915))
            dans = np.isfinite(d) & (r < 1)
            neuf = np.maximum(s.h[f], z + bombe - 1.5 + fbm(X, Y, 25, 3, 0.5, 916) * 0.7) - fente * 5.5
            s.site(f, neuf, dans.astype(np.float32))
            s.glaces.append((f, dans * lisse(1.0, 0.8, r), fente))
        note("falaise de la chute, glacier")

    def eaux_hautes(s):
        """Lacs d'altitude et ruisseaux (le relief d'abord, puis le niveau de l'eau)."""
        D = s.d["montagne"]
        c = s.c
        neuf = np.zeros(s.h.shape, bool)
        for r in D["ruisseaux"]:
            l = courbe(r["pts"], 6.0)
            l[:, 2] = np.minimum.accumulate(l[:, 2])
            g = np.gradient(l[:, :2], axis=0)
            g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-6)
            a = abscisse(l)
            l[:, :2] += np.column_stack([-g[:, 1], g[:, 0]]) * (np.sin(a / 47.0) * 9 + np.sin(a / 19.0) * 3)[:, None] * np.clip(np.minimum(a, a[-1] - a) / 120, 0, 1)[:, None]
            w = np.interp(a / a[-1], np.linspace(0, 1, len(r["largeur"])), r["largeur"])
            l = np.column_stack([l, w])
            f, X, Y = s.boite(l[:, 0].min() - 260, l[:, 1].min() - 260, l[:, 0].max() + 260, l[:, 1].max() + 260)
            d, (z, w) = s.pres_de(l, X, Y, 240)
            sec = np.isnan(c.eau[f])
            b = np.maximum(d - w, 0)
            h = s.h[f]
            plafond = z + 0.7 + b * 0.10 + np.clip(b - 14, 0, None) * 0.55
            fond_ = np.maximum(np.minimum(h, plafond), np.where(b < 26, z + 0.6 + b * 0.04, -1e9))
            h = np.where(sec & np.isfinite(d), h + (fond_ - h) * lisse(240, 150, d), h)
            lit = (b <= 1.6) & sec & np.isfinite(d)
            s.h[f] = np.where(lit, z - 0.7, h)
            c.eau[f] = np.where(lit, z, c.eau[f])
            c.genre[f] = np.where(lit, 4, c.genre[f])
            c.ceau[f] = np.where(lit[..., None], np.array((70, 134, 146), np.uint8), c.ceau[f])
            neuf[f] |= lit
            s.m["rivieres"].append({"nom": r["nom"], "pts": np.round(l[::8, :3], 1).tolist(), "w": np.round(l[::8, 3], 1).tolist()})
        for L in D["lacs"]:
            R = max(L["rayons"]) + 200
            f, X, Y = s.boite(L["centre"][0] - R, L["centre"][1] - R, L["centre"][0] + R, L["centre"][1] + R)
            e = s.ellipse(X + fbm(X, Y, 90, 3, 0.5, 710) * 26, Y + fbm(X, Y, 90, 3, 0.5, 711) * 26, L["centre"], L["rayons"], L["cap"])
            dans = e < 1
            dd = (ndi.distance_transform_edt(dans) * s.P).astype(np.float32)
            do = (ndi.distance_transform_edt(~dans) * s.P).astype(np.float32)
            h, niv = s.h[f], L["niveau"]
            berge = np.clip(h, niv + 0.8 + do * 0.03, niv + 1.2 + do * 0.35)
            h = h + (berge - h) * lisse(150, 60, do) * np.isnan(c.eau[f])
            s.h[f] = np.where(dans, niv - 0.4 - np.minimum(dd * 0.16, L["fond"]), h)
            c.eau[f] = np.where(dans, niv, c.eau[f])
            c.genre[f] = np.where(dans, 3, c.genre[f])
            c.ceau[f] = np.where(dans[..., None], np.where((dd < 14)[..., None], np.array((96, 170, 168), np.uint8), np.array((22, 86, 112), np.uint8)), c.ceau[f])
            neuf[f] |= dans
        s.eau_neuve = neuf
        s.sec = np.isnan(c.eau)
        note("lacs et ruisseaux d'altitude")

    # ------------------------------------------------------------- collines du sud et des îles
    def collines(s):
        C = s.d["collines"]
        X, Y = s.X, s.Y
        d_eau = (ndi.distance_transform_edt(s.sec) * s.P).astype(np.float32)
        BX = X + fbm(X, Y, 900, 4, 0.5, 720) * 190
        BY = Y + fbm(X, Y, 900, 4, 0.5, 721) * 190
        U = np.zeros(X.shape, np.float32)
        massifs = [(m["centre"], m["rayons"], m["cap"], m["ampl"], m["rive"]) for m in C["massifs"]]
        for i in s.m.get("iles", []):
            if i["genre"] in C["iles"]:
                r = math.sqrt(i["aire_km2"] * 1e6 / math.pi)
                massifs.append((i["centre"], (r * 1.05, r * 1.05), 0, C["iles"][i["genre"]], C["iles"]["rive"]))
        for centre, rayons, cap, ampl, rive in massifs:
            R = max(rayons) * 1.6 + 300
            f, x, y = s.boite(centre[0] - R, centre[1] - R, centre[0] + R, centre[1] + R)
            e = s.ellipse(BX[f], BY[f], centre, rayons, cap)
            U[f] = np.maximum(U[f], ampl * lisse(1.30, 0.72, e + 0.22 * fbm(x, y, 520, 3, 0.5, 725)) * lisse(rive[0], rive[1], d_eau[f]))
        U *= s.k_plat * (1 - s.haut) * s.sec
        # croupes larges, jamais deux pareilles ; l'eau creuse des vallons ramifiés jusqu'aux rives
        onde = np.clip(0.50 + 0.95 * fbm(BX, BY, 680, 3, 0.5, 722), 0.10, 1.35)
        n, tours = 3, 30
        libre = (lisse(0.6, 6.0, U) * s.sec)[::n, ::n].astype(np.float32)
        z0 = s.h[::n, ::n]
        monte = (U * onde)[::n, ::n] * 2.6 / tours
        z = ero.soulever(z0, s.P * n, libre, monte, 0.030, 0.42, tours=tours)
        z = ndi.gaussian_filter(np.maximum(z - z0, 0), 1.7)
        s.plus = ndi.zoom(z, (s.NY / z.shape[0], s.NX / z.shape[1]), order=1) * lisse(0.6, 6.0, U) * s.sec
        s.plus += fbm(X, Y, 95, 3, 0.5, 724) * 1.6 * lisse(6, 25, U) * s.sec
        s.U = U
        note("collines")

    def rouges(s):
        """Parois des mesas : gradins de grès, ressauts, éboulis au pied."""
        D = s.d["terres_rouges"]
        r = s.c.neige[:, :, 1].astype(np.float32) / 255.0
        ii, jj = np.where(r > 0.05)
        f, X, Y = s.boite(s.x[jj.min()] - 60, s.y[ii.min()] - 60, s.x[jj.max()] + 60, s.y[ii.max()] + 60)
        r = r[f] * s.k[f] * s.sec[f]
        h = s.h[f]
        BX, BY = X + fbm(X, Y, 120, 4, 0.55, 730) * 34, Y + fbm(X, Y, 120, 4, 0.55, 731) * 34
        h1 = ndi.map_coordinates(ndi.gaussian_filter(h, 1.2), [(BY - s.y[f[0]][0]) / s.P, (BX - s.x[f[1]][0]) / s.P], order=1, mode="nearest")
        g = np.hypot(*np.gradient(ndi.gaussian_filter(h1, 2.5), s.P))
        raide = lisse(0.35, 1.0, ndi.maximum_filter(g, 7))
        b = D["banc"]
        q = (h1 + fbm(X, Y, 300, 3, 0.5, 732) * 9) / b
        t = q - np.floor(q)
        marche = (np.floor(q) + np.where(t < D["part"], t / D["part"] * 0.34, 0.34 + (t - D["part"]) / (1 - D["part"]) * 0.66)) * b - (q * b - h1)
        neuf = h1 + (marche - h1) * raide * 0.85
        neuf = ero.eboulis(neuf.astype(np.float32), float(D["talus"]), s.P, 10)
        s.h[f] = np.where(s.sec[f], h + (neuf - h) * r * lisse(0.12, 0.4, ndi.maximum_filter(g, 11)), h)
        note("parois des terres rouges")

    def cote_haute(s):
        """Versant de la mer sous les hautes montagnes : une grève, un talus, puis un flanc à éperons et ravins, au lieu d'une muraille qui sort de l'eau."""
        C, D = s.d["cote_haute"], s.d["montagne"]
        f, X, Y = s.boite(*D["large"])
        h, sec = s.h[f], s.sec[f]
        d = ndi.gaussian_filter((ndi.distance_transform_edt(s.c.genre[f] != 1) * s.P).astype(np.float32), 2.0)      # la rive est un escalier de cases
        d = np.maximum(d + fbm(X, Y, 260, 4, 0.55, 740) * 42 * np.clip(d / 160, 0, 1), 0)
        pente = C["pente"] + 0.30 * fbm(X, Y, 620, 3, 0.5, 741)
        for p in D["pics"]:                                                   # une cime au bord de l'eau garde sa face
            pente = np.maximum(pente, pente + C["pic"] * lisse(p["rayon"] * 1.0, p["rayon"] * 0.2, np.hypot(X - p["xy"][0], Y - p["xy"][1])))
        for b in C["belvederes"]:
            pente = pente + (b["pente"] - pente) * lisse(b["rayon"], b["rayon"] * 0.45, np.hypot(X - b["xy"][0], Y - b["xy"][1]))
        ravin = cretes(X, Y, 300, 4, 742, 1.2) * 0.65 + cretes(X, Y, 110, 3, 743, 1.2) * 0.35
        lim = 3 + 0.16 * np.minimum(d, C["greve_m"]) + 0.55 * np.clip(d - C["greve_m"], 0, 70) + pente * np.maximum(d - C["greve_m"] - 70, 0)
        lim += (ravin - 0.42) * np.minimum(np.maximum(d - C["greve_m"], 0) * 0.55, 130)
        lim += np.sin(lim / 34.0 + fbm(X, Y, 500, 3, 0.5, 744) * 5) * 5 * lisse(60, 200, d)                        # bancs de roche
        w = lisse(C["portee_m"], C["portee_m"] * 0.7, d) * lisse(3600, 4200, Y + np.maximum(-X - 3600, 0) * 0.75) * sec * s.k[f]
        e = np.clip(0.5 + (h - lim) / 90, 0, 1)                               # raccord arrondi
        bas = h + (lim - h) * e - 22 * e * (1 - e)
        s.h[f] = np.where(h > lim - 45, h + (np.maximum(np.minimum(bas, h), 0.6) - h) * w, h).astype(np.float32)
        g = np.hypot(*np.gradient(s.h[f], s.P))[(w > 0.5) & (d < 700)]
        s.mesures["pentes_cote_nord_%"] = {"plus de 120": round(100 * float((g > 1.2).mean())), "plus de 200": round(100 * float((g > 2).mean())), "plus de 300": round(100 * float((g > 3).mean()), 1)}
        note("versant de la mer")

    def adoucir_dents(s):
        """Hors terres rouges et haute montagne : les pentes trop raides s'éboulent (fini les dents de scie)."""
        t = s.d["adouci"]["talus"]
        r = s.c.neige[:, :, 1].astype(np.float32) / 255.0
        d_eau = (ndi.distance_transform_edt(s.sec) * s.P).astype(np.float32)
        libre = s.k * (1 - np.clip(r * 1.6, 0, 1)) * lisse(6, 40, d_eau) * s.sec * (1 - s.fait)
        g = np.hypot(*np.gradient(s.h, s.P))
        zone = ndi.binary_dilation(g > t, iterations=12) * libre
        for lab in [np.s_[:, :]]:
            s.h[lab] = ero.eboulis(s.h[lab], t, s.P, 26, zone.astype(np.float32), 0.2)
        # parois : la grille y laisse un peigne de cannelures ; on le fond, puis on rend à la roche des vires, des dièdres et des éboulis
        g = ndi.gaussian_filter(np.hypot(*np.gradient(s.h, s.P)), 1.5)
        w = lisse(0.85, 1.35, g) * lisse(0.02, 0.1, s.k) * s.sec * lisse(3, 26, d_eau)
        for p in s.d["montagne"]["pics"]:                                     # les aiguilles gardent leurs arêtes vives
            if p["rayon"] < 420:
                w *= lisse(p["rayon"] * 0.75, p["rayon"] * 1.05, np.hypot(s.X - p["xy"][0], s.Y - p["xy"][1]))
        fondu = ndi.gaussian_filter(s.h, 2.4)
        # faces : grands dièdres et contreforts en montagne, simple rugosité ailleurs
        roche = (cretes(s.X, s.Y, 150, 3, 760, 1.2) - 0.45) * (9 + 22 * s.haut) + (cretes(s.X, s.Y, 62, 3, 763, 1.2) - 0.45) * 13 * s.haut + fbm(s.X, s.Y, 60, 3, 0.55, 761) * 5
        vires = np.sin(fondu / 13.0 + fbm(s.X, s.Y, 420, 3, 0.5, 762) * 6) * 2.6                              # bancs de roche, presque horizontaux
        s.h = (s.h + (fondu + roche + vires - s.h) * w).astype(np.float32)
        note("pentes adoucies")

    # ------------------------------------------------------------- ce qui est construit : routes, rail, villages
    def poser_collines(s):
        """Ajoute les collines ; larges et lisses sous les villages et le long des routes, du rail et des chemins de fer."""
        lignes = [np.asarray(l, float)[:, :2] for l in s.m["routes"]]
        rail = [np.asarray(l, float)[:, :2] for l in s.m["rail"] + s.m.get("gare", [])]
        plus = s.plus
        doux = ndi.gaussian_filter(plus, 14)
        tres = ndi.gaussian_filter(plus, 34)
        X, Y = s.X, s.Y
        pts = np.column_stack([X.ravel(), Y.ravel()])
        util = np.flatnonzero((s.U > 0.3).ravel())

        def poids(arbre, a, b):
            w = np.zeros(X.size, np.float32)
            d = arbre.query(pts[util], distance_upper_bound=a, workers=-1)[0]
            w[util] = np.where(np.isfinite(d), lisse(a, b, np.minimum(d, a)), 0)
            return w.reshape(X.shape)

        w = poids(cKDTree(np.vstack([resserre(l, 8) for l in lignes])), 130, 20)
        plus = plus + (doux - plus) * w
        w = poids(cKDTree(np.vstack([resserre(l, 8) for l in rail])), 260, 40)
        plus = plus + (tres * 0.7 - plus) * w
        w = poids(cKDTree(np.asarray(s.c.bati)[:, 1:3]), 90, 18)
        plus = plus + (tres - plus) * w
        s.h = (s.h + plus * s.sec).astype(np.float32)
        s.terrasser()
        note("collines posées")

    def profil_doux(s, z, a, pente, sigma):
        """Profil en long : lissé, pente plafonnée."""
        t = np.linspace(0, a[-1], max(2, int(a[-1] / 8)))
        q = np.interp(t, a, z)
        q = ndi.gaussian_filter1d(q, sigma / 8, mode="nearest")
        p = pente * (t[1] - t[0])
        for _ in range(3):
            haut, bas = q.copy(), q.copy()
            for k in range(1, len(q)):
                haut[k], bas[k] = min(haut[k], haut[k - 1] + p), max(bas[k], bas[k - 1] - p)
            for k in range(len(q) - 2, -1, -1):
                haut[k], bas[k] = min(haut[k], haut[k + 1] + p), max(bas[k], bas[k + 1] - p)
            q = (haut + bas) / 2
        return np.interp(a, t, q)

    @staticmethod
    def profil_tenu(z, a, pente, bouts, mini):
        """Profil en long sous contraintes : pente au plus « pente » (une valeur par point), hauteurs des deux bouts, hauteur au moins « mini »."""
        p = np.maximum(pente[1:], pente[:-1]) * np.diff(a)
        def enveloppe(q, signe):
            q = q * signe
            for k in range(1, len(q)):
                q[k] = min(q[k], q[k - 1] + p[k - 1])
            for k in range(len(q) - 2, -1, -1):
                q[k] = min(q[k], q[k + 1] + p[k])
            return q * signe
        for _ in range(3):
            z = (enveloppe(z.copy(), 1) + enveloppe(z.copy(), -1)) / 2
        z = enveloppe(np.maximum(z, mini), -1)                                # remonte le voisinage, sans dépasser la pente
        c = np.concatenate([[0], np.cumsum(p)])
        z = np.clip(z, bouts[0] - c, bouts[0] + c)
        return np.clip(z, bouts[1] - (c[-1] - c), bouts[1] + (c[-1] - c))

    @staticmethod
    def elargir(l, bouts, r0=75.0, r1=45.0, tours=500):
        """Là où une voie tourne plus court que r1, la courbe s'élargit peu à peu (points tous les 5 à 6 m)."""
        for _ in range(tours):
            u = np.gradient(l[:, :2], axis=0)
            c = np.abs(u[:, 0] * np.gradient(u[:, 1]) - u[:, 1] * np.gradient(u[:, 0])) / np.maximum(np.linalg.norm(u, axis=1), 1e-3) ** 3
            serre = ndi.gaussian_filter1d(lisse(1 / r0, 1 / r1, ndi.maximum_filter1d(ndi.gaussian_filter1d(c, 0.8), 9)).astype(float), 4) * bouts
            if serre.max() < 0.02:
                break
            l[:, :2] += (ndi.gaussian_filter1d(l[:, :2], 5, axis=0, mode="nearest") - l[:, :2]) * serre[:, None]
        return l

    def repere_ville(s):
        """(vers, depuis) : passages entre la carte et le repère du Vieux Carré (celui d'Unreal)."""
        cx, cy, ang = s.m["ville"]["cathedrale"]
        v = donnees.socle()["vieux_carre"]
        c, n = math.cos(ang - v["cap_cathedrale_ville_rad"]), math.sin(ang - v["cap_cathedrale_ville_rad"])
        u0, v0 = v["cathedrale_ville"]
        return (lambda q: np.column_stack([u0 + c * (q[:, 0] - cx) + n * (q[:, 1] - cy), v0 - n * (q[:, 0] - cx) + c * (q[:, 1] - cy)]),
                lambda q: np.column_stack([cx + c * (q[:, 0] - u0) - n * (q[:, 1] - v0), cy + n * (q[:, 0] - u0) + c * (q[:, 1] - v0)]))

    def entree_ville(s, l):
        """La boucle de plaine en ville : elle finissait en pointe dans le Vieux Carré ; elle le longe maintenant à l'est (relief.json, rail.ville),
        ligne droite le long de la gare puis grande courbe. Elle part de cette ligne droite et y revient."""
        V = s.d["rail"].get("ville")
        if not V:
            return l
        vers, depuis = s.repere_ville()
        par = np.asarray(V["par_uv"], float)                     # du départ (vers le nord), puis l'arrivée (par le fleuve)
        q = vers(l)
        i0 = int(np.argmin(np.hypot(*(q[:len(q) // 2] - par[V["depart"] - 1]).T)))
        i1 = len(q) // 2 + int(np.argmin(np.hypot(*(q[len(q) // 2:] - par[V["depart"]]).T)))
        fil = lambda sommets: s.arrondir(depuis(np.asarray(sommets, float)), V["rayon_m"])          # noqa: E731
        debut, bout = fil(par[:V["depart"]]), fil(par[V["depart"]:])
        plat = np.vstack([debut[:-1], l[i0 + 1:i1, :2], bout[1:]])
        plat = resserre(plat, 6.0)
        z = np.interp(np.linspace(0, 1, len(plat)), np.linspace(0, 1, len(l)), l[:, 2]) if l.shape[1] < 3 else l[cKDTree(l[:, :2]).query(plat)[1], 2]
        for R_ in V.get("rues", []):                             # une rue qui couperait la gare en biais : droit vers le quartier dès le passage à niveau
            for n, r in enumerate(s.m["rues"]):
                r = np.asarray(r, float)
                q, a = vers(r), np.array(R_["croise"], float)
                k = int(np.argmin(np.hypot(*(q - a).T)))
                t = resserre(q, 1.0)
                if np.hypot(*(t - a).T).min() > 8:
                    continue
                est = q[q[:, 0] > a[0] + 3]
                u = depuis(np.vstack([est[np.argsort(np.hypot(*(est - a).T))][::-1], a[None], np.array([R_["vers"]], float)]))
                s.m["rues"][n] = (np.column_stack([u, s.lit(u[:, 0], u[:, 1])]) if r.shape[1] > 2 else u).round(2).tolist()
        neuf = np.hypot(*(plat - l[cKDTree(l[:, :2]).query(plat)[1], :2]).T) > 4
        z = np.where(neuf, np.maximum(s.lit(plat[:, 0], plat[:, 1]), 3.0), z)
        return np.column_stack([plat, ndi.gaussian_filter1d(z, 6, mode="nearest")])

    @staticmethod
    def arrondir(p, r):
        """Ligne brisée dont chaque sommet devient un arc de rayon r (réduit s'il manque de place)."""
        sortie = [p[:1]]
        for a, b, c in zip(p, p[1:], p[2:]):
            u, v = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b)
            t = math.acos(np.clip(u @ v, -1, 1))
            if t > math.pi - 0.02:
                continue
            d = min(r / math.tan(t / 2), 0.48 * np.linalg.norm(a - b), 0.48 * np.linalg.norm(c - b))
            R_, k = d * math.tan(t / 2), (u + v) / np.linalg.norm(u + v)
            o = b + k * R_ / math.sin(t / 2)
            a0, a1 = (math.atan2(*(b + w * d - o)[::-1]) for w in (u, v))
            da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
            g = a0 + da * np.linspace(0, 1, max(3, int(abs(da) * R_ / 6)))
            sortie.append(np.column_stack([o[0] + R_ * np.cos(g), o[1] + R_ * np.sin(g)]))
        return np.vstack(sortie + [p[-1:]])

    def circuit(s, l, boucle):
        """Un seul circuit fermé : ville, plaine de l'est, montagne, Terres rouges, prairies, ville. Reste de la boucle : un raccourci de service.
        l : la ligne de montagne, de la boucle à la boucle. -> le circuit et le raccourci."""
        t = 130.0                                                # de part et d'autre d'une jonction : la courbe qui remplace l'angle
        inv = boucle[::-1]                                       # le train quitte la ville par le port
        ka, kb = (int(np.argmin(np.hypot(*(inv[:, :2] - p[:2]).T))) for p in (l[0], l[-1]))
        si, sl = abscisse(inv), abscisse(l)
        assert ka < kb, "circuit : la montagne doit s'ouvrir avant de se refermer"

        def jonction(a, u, b, v):                                # du point a (cap u) au point b (cap v) : deux tangentes, un arc entre elles
            m = np.linalg.solve(np.column_stack([u, -v]), b[:2] - a[:2])
            sommet = a[:2] + u * m[0]
            assert m[0] > 0 and m[1] < 0, "jonction impossible"
            q = resserre(s.arrondir(np.vstack([a[:2], sommet, b[:2]]), min(m[0], -m[1]) * 0.98 * abs(math.tan((math.pi - math.acos(np.clip(u @ v, -1, 1))) / 2))), 5.0)
            return np.column_stack([q, np.linspace(a[2], b[2], len(q))])

        def en(p, s_, x):
            return np.array([np.interp(x, s_, p[:, k]) for k in range(3)])

        def cap(p, s_, x):
            d = en(p, s_, x + 8)[:2] - en(p, s_, x - 8)[:2]
            return d / np.linalg.norm(d)

        a0, a1, b0, b1 = si[ka] - t, t, sl[-1] - t, si[kb] + t
        ja = jonction(en(inv, si, a0), cap(inv, si, a0), en(l, sl, a1), cap(l, sl, a1))
        jb = jonction(en(l, sl, b0), cap(l, sl, b0), en(inv, si, b1), cap(inv, si, b1))
        c = np.vstack([inv[si < a0 - 2], ja, l[(sl > a1 + 2) & (sl < b0 - 2)], jb, inv[si > b1 + 2]])
        c = resserre(c, 5.0)
        c[-1] = c[0]
        # l'ancien raccourci : il croisait le circuit avant de le rejoindre ; il s'arrête maintenant juste avant (voie de garage)
        court, arbre = resserre(inv[(si >= a0 - 10) & (si <= b1 + 10)], 5.0), cKDTree(c[:, :2])
        court = court[:next(i for i in np.flatnonzero(abscisse(court) > 400) if arbre.query(court[i, :2])[0] < 22)]
        d, k = arbre.query(court[:, :2])
        w = lisse(18, 6, d)
        court[:, 2] += ndi.gaussian_filter1d((c[k, 2] - court[:, 2]) * w, 3, mode="nearest")
        for j in (ja, jb):                                       # la courbe neuve, posée au sol
            f, X, Y = s.boite(j[:, 0].min() - 40, j[:, 1].min() - 40, j[:, 0].max() + 40, j[:, 1].max() + 40)
            d, (zz,) = s.pres_de(j, X, Y, 27, 2.0)
            m = np.where(np.isfinite(d), lisse(26, 5.0, np.minimum(d, 99)), 0) * s.sec[f]
            s.h[f] = (s.h[f] + (zz - s.h[f]) * m).astype(np.float32)
        return c, court

    def plaine(s):
        """La ligne de plaine : ses quelques coudes trop courts pour un train, arrondis sur place (jamais sur un pont)."""
        for n, l in enumerate(s.m["rail"]):
            p = resserre(s.entree_ville(np.asarray(l, float)) if n == 0 else np.asarray(l, float), 6.0)
            l = p
            ponts = [np.asarray(o["pts"], float)[:, :2] for o in s.m["ponts"] if o["genre"] == "rail"]
            w = np.ones(len(p))
            if ponts:
                w = lisse(20, 60, cKDTree(np.vstack([resserre(o, 4.0) for o in ponts])).query(p[:, :2])[0])
            w = w * np.clip(np.minimum(np.arange(len(p)), np.arange(len(p))[::-1]) / 14.0, 0, 1)
            q = s.elargir(p.copy(), w, 72.0, 53.0)
            s.mesures["plaine_deplacee_m"] = round(float(np.hypot(*(q - p)[:, :2].T).max()), 1)
            s.m["rail"][n] = np.round(q, 2).tolist()

    def profil_plaine(s, n, p, a, demi, talus, deb):
        """Une ligne à adhérence : 4 % au plus d'un bout à l'autre, boucle fermée, 2 m au moins au-dessus de l'eau ; ses ponts suivent. Un quartier posé garde sa voie."""
        R = s.d["rail"]
        i, j = s.ij(p[:, 0], p[:, 1])
        sec = s.sec[i, j]
        dm, (ii, jj) = ndi.distance_transform_edt(s.sec, return_indices=True)
        mini = np.where(dm[i, j] * s.P < 14, s.c.eau[ii[i, j], jj[i, j]] + 2.0, -1e4)
        libre = lisse(0.02, 0.35, s.lit(p[:, 0], p[:, 1], s.k))
        z = np.where(sec, s.lit(p[:, 0], p[:, 1], ndi.gaussian_filter(s.h, 1.0)), np.maximum(p[:, 2], mini))
        z = p[:, 2] + (z - p[:, 2]) * libre
        ferme = np.hypot(*(p[0, :2] - p[-1, :2])) < 30
        bouts = (float(z[0] + z[-1]) / 2,) * 2 if ferme else (p[0, 2], p[-1, 2])
        neuf = s.profil_doux(z, a, R["pente_plaine"], 70)
        pente = np.full(len(a), R["pente_plaine"])
        for G_ in R.get("gares", []) if n == 0 else []:                    # presque à plat le long des quais
            xy = s.repere_ville()[1](np.array([G_["uv"]], float))[0] if "uv" in G_ else np.array(G_["xy"], float)
            k = int(np.argmin(np.hypot(*(p[:, :2] - xy).T)))
            pente = np.minimum(pente, 0.004 + (R["pente_plaine"] - 0.004) * lisse(45, 95, np.abs(a - a[k])))
        neuf = s.profil_tenu(neuf, a, pente, bouts, mini)
        neuf = p[:, 2] + (neuf - p[:, 2]) * libre
        s.m["rail"][n] = np.column_stack([p[:, :2], neuf]).round(2).tolist()
        s.mesures["plaine_pente_max_%"] = round(100 * float(np.max(np.abs(np.diff(neuf)) / np.maximum(np.diff(a), 0.1))), 1)
        arbre = cKDTree(p[:, :2])
        for o in s.m["ponts"]:
            if o["genre"] == "rail":
                q = np.asarray(o["pts"], float)
                d, k = arbre.query(q[:, :2])
                if d.max() < 30:
                    q[:, 2] = neuf[k]
                    o["pts"], o["neuf"] = q.round(1).tolist(), True
                    o["piles"] = [[x, y, zb, round(float(neuf[arbre.query((x, y))[1]]) - 1, 1)] for x, y, zb, _ in o.get("piles", [])]
        f, X, Y = s.boite(p[:, 0].min() - 80, p[:, 1].min() - 80, p[:, 0].max() + 80, p[:, 1].max() + 80)
        d, (zz, ww) = s.pres_de(np.column_stack([p[:, :2], neuf, libre]), X, Y, demi + talus)
        m = np.where(np.isfinite(d), lisse(demi + talus, demi, np.minimum(d, 999)), 0) * s.sec[f] * ww
        deb.append(np.abs((zz - s.h[f]))[(d < demi) & s.sec[f] & (ww > 0.3)])
        s.h[f] = (s.h[f] + (zz - s.h[f]) * m).astype(np.float32)

    def terrasser(s):
        """Routes et rail : nouveau profil, déblai et remblai. Là où rien n'a changé, rien ne bouge."""
        deb = []
        for cle, demi, talus in (("rail", 8, 62), ("routes", 11, 48)):
            R = s.d["rail" if cle == "rail" else "routes"]
            for n, l in enumerate(s.m[cle]):
                p = np.asarray(l, float)
                a = abscisse(p)
                if cle == "rail":
                    s.profil_plaine(n, p, a, demi, talus, deb)
                    continue
                sec = s.lit(p[:, 0], p[:, 1], s.sec.astype(np.float32)) > 0.5
                ch = s.lit(p[:, 0], p[:, 1]) - s.lit(p[:, 0], p[:, 1], s.h0)
                touche = ndi.maximum_filter1d((np.abs(ch) > 0.25).astype(float), 15)
                if not touche.any():
                    continue
                z = np.where(sec, s.lit(p[:, 0], p[:, 1]), p[:, 2])
                w = ndi.gaussian_filter1d(touche, 4)
                pente = max(R["pente_max"], float(np.percentile(np.abs(np.gradient(p[:, 2], np.maximum(a, np.arange(len(a)) * 1e-3))), 97)))
                neuf = s.profil_doux(z, a, pente, R["lissage"])
                z = p[:, 2] + (neuf - p[:, 2]) * np.clip(w * 1.5, 0, 1)
                z = np.where(sec, z, np.maximum(z, p[:, 2]))
                s.m[cle][n] = np.column_stack([p[:, :2], z]).round(2).tolist()
                q = np.column_stack([p[:, :2], z, w])
                f, X, Y = s.boite(p[:, 0].min() - 80, p[:, 1].min() - 80, p[:, 0].max() + 80, p[:, 1].max() + 80)
                d, (zz, ww) = s.pres_de(q, X, Y, demi + talus)
                m = np.where(np.isfinite(d), lisse(demi + talus, demi, np.minimum(d, 999)), 0) * s.sec[f] * np.clip(ww * 2, 0, 1)
                deb.append(np.abs((zz - s.h[f]))[(d < demi) & s.sec[f] & (ww > 0.3)])
                s.h[f] = (s.h[f] + (zz - s.h[f]) * m).astype(np.float32)
        if deb:
            d = np.concatenate(deb)
            s.mesures["deblai_m"] = [round(float(np.percentile(d, q)), 1) for q in (50, 95, 100)]

    def terrasses(s):
        """Lieux et maisons : là où le nouveau relief leur a fait une pente trop forte, une terrasse naturelle, un peu inclinée, raccordée
        en talus ; un lieu perché (nid, corniche, greniers) garde sa falaise et ne reçoit qu'une petite vire."""
        T = s.d["terrasses"]
        def pente(z):
            return np.hypot(*np.gradient(ndi.gaussian_filter(z, 1), s.P))
        g = pente(s.h)
        aires = []
        for p in donnees.points_interet():
            i, j = s.ij(*p["xy"][:2])
            if s.sec[i, j] and g[i, j] > T["pente_max"]:
                aires.append((*p["xy"][:2], max(T["rayon_m"][p["niveau"]] * (0.7 if p["nom"] in T["perches"] else 1), 12), p["nom"] in T["perches"]))
        b = np.asarray(s.c.bati, float)[:, 1:3]
        i, j = s.ij(b[:, 0], b[:, 1])
        raides = b[s.sec[i, j] & (g[i, j] > T["pente_max"])]
        aires += [(x, y, T["rayon_m"]["maison"], False) for x, y in raides]
        arbre = cKDTree(np.vstack([resserre(np.asarray(l, float)[:, :2], 5.0) for l in s.m["routes"]]))
        for x, y, r, perche in aires:
            large = r + (18 if perche else 60)
            f, X, Y = s.boite(x - large - 8, y - large - 8, x + large + 8, y + large + 8)
            d = np.hypot(X - x, Y - y) * (1 + 0.35 * fbm(X, Y, 45, 2, 0.5, 740))
            lourd = np.exp(-(d / r) ** 2) * s.sec[f]
            A = np.column_stack([np.ones(X.size), X.ravel() - x, Y.ravel() - y]) * np.sqrt(lourd.ravel())[:, None]
            c0, ax, ay = np.linalg.lstsq(A, s.h[f].ravel() * np.sqrt(lourd.ravel()), rcond=None)[0]
            q = min(1.0, T["inclinaison"] / max(math.hypot(ax, ay), 1e-6))                   # on garde un peu du penchant du terrain
            plan = c0 + q * (ax * (X - x) + ay * (Y - y))
            ecart = s.h[f] - plan
            jeu = np.maximum(d - r, 0) * (1.6 if perche else 0.62)
            reste = np.clip(ecart, -jeu, jeu)                                                # plat, puis talus, puis le terrain
            dr = arbre.query(np.column_stack([X.ravel(), Y.ravel()]))[0].reshape(X.shape)
            w = s.k[f] * s.sec[f] * lisse(large + 6, large * 0.7, d) * lisse(8, 18, dr)
            s.h[f] = (s.h[f] + (plan + reste - s.h[f]) * w).astype(np.float32)
        s.mesures["terrasses"] = len(aires)
        note("terrasses : %d" % len(aires))

    # ------------------------------------------------------------- chemin de fer de montagne
    def train(s):
        """Ligne à crémaillère : plus beau et plus court chemin dans un espace à trois dimensions (place et hauteur du rail),
        pente plafonnée ; viaduc au-dessus des ravins, tranchée ailleurs, jamais dans un quartier posé."""
        D = s.d["montagne"].get("train")
        s.lignes_train = []
        if not D:
            return
        CAPS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
        n = 4
        P = s.P * n
        pas_z = P * D["pente_max"]
        bas, haut = -int(D["tunnel_max"] / pas_z), int(D["viaduc_max"] / pas_z)
        NL = haut - bas + 1
        hs = ndi.gaussian_filter(s.h, 1.2)
        g_ = np.hypot(*np.gradient(hs, s.P))
        d_eau = (ndi.distance_transform_edt(s.sec) * s.P).astype(np.float32)
        boucle = np.asarray(s.m["rail"][0], float)
        bati = cKDTree(np.asarray(s.c.bati)[:, 1:3])
        # la voie coupe un chemin ou une route, elle ne les longe pas de trop près
        chemins = cKDTree(np.vstack([resserre(np.asarray(q, float)[:, :2], 8.0) for q in s.m["routes"] + [c["pts"] for c in s.m["reseau"]] if len(q) > 1]))

        def sur_boucle(p):
            return boucle[int(np.argmin(np.hypot(boucle[:, 0] - p[0], boucle[:, 1] - p[1])))]

        pts = [np.array(p[:2], float) for p in D["par"]]
        vise = {i: float(p[2]) for i, p in enumerate(D["par"]) if len(p) > 2}                # altitude de passage voulue
        depart, fin = sur_boucle(pts[0]), sur_boucle(pts[-1])
        pts[0], pts[-1] = depart[:2], fin[:2]

        def axe(p, vers):                                                     # cap de la boucle en p, dans le sens de « vers »
            i = int(np.argmin(np.hypot(boucle[:, 0] - p[0], boucle[:, 1] - p[1])))
            u = boucle[(i + 3) % len(boucle), :2] - boucle[i - 3, :2]
            u = u if u @ vers > 0 else -u
            return int(round(math.atan2(u[1], u[0]) / (math.pi / 4))) % 8

        niveaux = {0: float(depart[2]), len(pts) - 1: float(fin[2])}
        chemin, zdep, cap = [], niveaux[0], axe(depart, pts[1] - pts[0])
        cap_fin = axe(fin, pts[-1] - pts[-2])
        for q in range(len(pts) - 1):
            a, b = pts[q], pts[q + 1]
            m = D["marge"]
            f, X, Y = s.boite(min(a[0], b[0]) - m, min(a[1], b[1]) - m, max(a[0], b[0]) + m, max(a[1], b[1]) + m)
            f = tuple(slice(u.start - u.start % n, u.stop) for u in f)                 # même grille d'un tronçon à l'autre
            X, Y = np.meshgrid(s.x[f[1]], s.y[f[0]])
            H, X, Y = hs[f][::n, ::n], X[::n, ::n], Y[::n, ::n]
            E = np.where(s.sec[f], -1e3, np.nan_to_num(s.c.eau[f]))[::n, ::n]
            G, T = g_[f][::n, ::n], s.k[f][::n, ::n]
            De = d_eau[f][::n, ::n]
            ny, nx = H.shape
            lib = (T > 0.12) & (bati.query(np.column_stack([X.ravel(), Y.ravel()]))[0].reshape(H.shape) > 24)
            Dc = 1.1 * lisse(34, 10, chemins.query(np.column_stack([X.ravel(), Y.ravel()]), workers=2)[0])
            z0 = np.round(H / pas_z).astype(np.int64)                 # palier du terrain
            gout = 1 + 0.9 * np.clip(0.5 + fbm(X, Y, 330, 3, 0.5, 730), 0, 1).ravel()                 # rompt les lignes droites
            I, J, W = [], [], []
            idx = np.arange(ny * nx).reshape(ny, nx)
            for d2, (dj, di) in enumerate(CAPS):
                A = idx[max(0, -di):ny - max(0, di), max(0, -dj):nx - max(0, dj)].ravel()
                B = idx[max(0, di):ny + min(0, di), max(0, dj):nx + min(0, dj)].ravel()
                ok = lib.ravel()[A] & lib.ravel()[B]
                A, B = A[ok], B[ok]
                L = P * math.hypot(di, dj)
                for dz in (-1, 0, 1):
                    for lv in range(NL):
                        lb = lv + z0.ravel()[A] + dz - z0.ravel()[B]
                        k = (lb >= 0) & (lb < NL)
                        if not k.any():
                            continue
                        Ak, Bk, lk = A[k], B[k], lb[k]
                        zr = (lk + bas + z0.ravel()[Bk]) * pas_z
                        ec = zr - H.ravel()[Bk]
                        tun = ec < -14
                        c = 1 + np.where(ec > 0, (ec / 13.0) ** 1.5, np.minimum((-np.minimum(ec, 0) / 5.0) ** 1.6, 8.0)) + 0.4 * (G.ravel()[Bk] * ~tun) ** 2 + 0.06 * abs(dz) \
                            + 5.0 * (De.ravel()[Bk] < 1) + 0.5 * lisse(60, 10, De.ravel()[Bk]) + Dc.ravel()[Bk]
                        c = np.where(zr < E.ravel()[Bk] + 3.5, 60.0, c * gout[Bk]) * L
                        for vire in (-1, 0, 1):
                            d1 = (d2 - vire) % 8
                            I.append(((Ak * NL + lv) * 8 + d1).astype(np.int32)), J.append(((Bk * NL + lk) * 8 + d2).astype(np.int32))
                            W.append((c + abs(vire) * 34.0).astype(np.float32))
            I, J, W = np.concatenate(I), np.concatenate(J), np.concatenate(W)
            M = csr_matrix((W, (I, J)), shape=(ny * nx * NL * 8,) * 2)
            del I, J, W

            libres = np.flatnonzero(lib.ravel())

            def case(p):                                              # la case permise la plus proche
                return int(libres[np.argmin(np.hypot(X.ravel()[libres] - p[0], Y.ravel()[libres] - p[1]))])

            ca, cb = case(a), case(b)
            la = int(np.clip(round(zdep / pas_z) - z0.ravel()[ca] - bas, 0, NL - 1))
            k0 = (ca * NL + la) * 8 + cap
            dist, pred = dijkstra(M, indices=k0, return_predecessors=True)
            cand = np.arange(NL)
            zc = lambda cc: np.abs((cand + bas + z0.ravel()[cc]) * pas_z - vise[q + 1]) * 60 if q + 1 in vise else np.abs(cand + bas) * 260
            hc = np.abs((cand + bas + z0.ravel()[cb]) * pas_z - niveaux[q + 1]) * 400 if q + 1 in niveaux else None
            # l'arrivée : la meilleure case autour du point donné, sauf aux deux bouts de la ligne
            loin = np.hypot(X.ravel()[libres] - b[0], Y.ravel()[libres] - b[1])
            k = None
            for cc in ([cb] if q + 1 in niveaux else libres[loin < 190]):
                cout = dist[cc * NL * 8:(cc + 1) * NL * 8] + np.repeat(zc(cc) if hc is None else hc, 8) + 0.8 * math.hypot(X.ravel()[cc] - b[0], Y.ravel()[cc] - b[1])
                if q + 1 in niveaux:
                    cout = cout + np.tile(np.minimum((np.arange(8) - cap_fin) % 8, (cap_fin - np.arange(8)) % 8) * 400.0, NL)
                m_ = int(np.argmin(cout))
                if k is None or cout[m_] < mieux:
                    k, mieux = int(cc) * NL * 8 + m_, cout[m_]
            arrivee = k // (NL * 8)
            if not np.isfinite(dist[k]):
                raise SystemExit("train : pas de passage entre %s et %s" % (a, b))
            tr = [k]
            while tr[-1] != k0:
                tr.append(int(pred[tr[-1]]))
            tr = np.array(tr[::-1])
            cap = int(tr[-1] % 8)
            c_, lv = tr // (NL * 8), tr // 8 % NL
            l = np.column_stack([X.ravel()[c_], Y.ravel()[c_], (lv + bas + z0.ravel()[c_]) * pas_z])
            zdep = float(l[-1, 2])
            pts[q + 1] = np.array([X.ravel()[arrivee], Y.ravel()[arrivee]])
            chemin.append(l if q == 0 else l[1:])
            note("train %d/%d : %.1f km" % (q + 1, len(pts) - 1, abscisse(l)[-1] / 1000))
        l = np.vstack(chemin)
        l[0], l[-1] = depart, fin
        l = resserre(l, 6.0)
        bouts = np.clip(np.minimum(np.arange(len(l)), np.arange(len(l))[::-1]) / 14.0, 0, 1)[:, None]
        for sig in (9, 8, 6):                                                 # courbes amples : une voie n'a pas d'angle
            l[:, :2] += (ndi.gaussian_filter1d(l[:, :2], sig, axis=0, mode="nearest") - l[:, :2]) * bouts
        l = s.elargir(l, bouts[:, 0], 92.0, 58.0)
        l = resserre(l, 5.0)
        a = abscisse(l)
        ts = s.lit(l[:, 0], l[:, 1], hs)
        e = l[:, 2] - ts
        e = np.where(np.abs(e) < 9, 0, np.where(e > 0, np.minimum((e - 9) * 2, e), np.maximum((e + 9) * 2, e)))   # petit écart : au sol
        z = s.profil_doux(ts + ndi.gaussian_filter1d(e, 4), a, D["pente_voie"], 45)
        # paliers aux gares ; et jamais au ras de l'eau
        pente = np.full(len(a), D["pente_voie"] * 0.985)
        gares = []
        for G_ in D["gares"]:
            k = int(np.argmin(np.hypot(l[:, 0] - G_["xy"][0], l[:, 1] - G_["xy"][1])))
            pente = np.minimum(pente, 0.004 + (D["pente_voie"] - 0.004) * lisse(D["palier_m"] / 2, D["palier_m"] / 2 + 60, np.abs(a - a[k])))
            gares.append((G_, k))
        haute = np.where(s.sec, np.nan, s.c.eau)
        dm, (ii, jj) = ndi.distance_transform_edt(s.sec, return_indices=True)
        i_, j_ = s.ij(l[:, 0], l[:, 1])
        mini = np.where(dm[i_, j_] * s.P < 16, haute[ii[i_, j_], jj[i_, j_]] + 2.0, -1e4)
        l[:, 2] = s.profil_tenu(z, a, pente, (depart[2], fin[2]), ndi.maximum_filter1d(mini, 5))
        ec = l[:, 2] - s.lit(l[:, 0], l[:, 1], hs)
        mouille = s.lit(l[:, 0], l[:, 1], s.sec.astype(np.float32)) < 0.6
        pont = ndi.binary_closing((ec > 8.0) | mouille, iterations=8)
        pont = ndi.binary_dilation(ndi.binary_opening(pont, iterations=2), iterations=2) | mouille
        tunnel = ndi.binary_opening(ndi.binary_closing(ec < -11.0, iterations=5), iterations=5) & ~pont
        tunnel |= ndi.binary_dilation((ec < -17.0) & ~pont, iterations=3) & (ec < -6) & ~pont                 # pas de tranchée-gouffre
        ouvrage = pont | tunnel
        # déblais, remblais : tout ce qui n'est ni viaduc ni tunnel
        f, X, Y = s.boite(l[:, 0].min() - 40, l[:, 1].min() - 40, l[:, 0].max() + 40, l[:, 1].max() + 40)
        q = np.column_stack([l, ouvrage.astype(float)])
        d, (zz, pp) = s.pres_de(q, X, Y, 27, 2.0)
        m = np.where(np.isfinite(d), lisse(26, 5.0, np.minimum(d, 99)), 0) * s.sec[f] * lisse(0.6, 0.1, pp)
        s.h[f] = (s.h[f] + (zz - s.h[f]) * m).astype(np.float32)
        lab, k = ndi.label(pont)
        for i in range(1, k + 1):
            u = np.flatnonzero(lab == i)
            v = l[max(u[0] - 1, 0):u[-1] + 2]
            sv = abscisse(v)
            piles = []
            for t in np.arange(0, sv[-1], 14.0)[1:]:
                x, y, z_ = (float(np.interp(t, sv, v[:, c])) for c in range(3))
                zb = float(s.lit(np.array([x]), np.array([y]))[0])
                if z_ - zb > 3:
                    piles.append([round(x, 1), round(y, 1), round(zb, 1), round(z_ - 1, 1)])
            s.m["ponts"].append({"genre": "rail", "viaduc": True, "pts": np.round(v, 1).tolist(), "piles": piles,
                                 "eau": 0.0, "neuf": True})
        lab, kt = ndi.label(tunnel)
        s.m["tunnels"] = [{"nom": "%s, tunnel %d" % (D["nom"], i), "pts": np.round(l[np.flatnonzero(lab == i)], 2).tolist()} for i in range(1, kt + 1)]
        tour, court = s.circuit(l, boucle)
        s.m["rail"] = [np.round(court, 2).tolist()] + s.m["rail"][1:] + [np.round(tour, 2).tolist()]
        lieux = [G_ for G_, _ in gares] + s.d["rail"].get("gares", [])                 # celles de la montagne, puis celles de la plaine et de la ville
        vers, depuis = s.repere_ville()
        rangs = []
        for G_ in lieux:
            xy = depuis(np.array([G_["uv"]], float))[0] if "uv" in G_ else np.array(G_["xy"], float)
            r = int(np.argmin(np.hypot(*(tour[:, :2] - xy).T)))
            rangs.append((r, dict({c: v for c, v in G_.items() if c != "uv"}, xy=np.round(xy, 1).tolist(), voie=np.round(tour[r], 2).tolist())))
        s.m["trains"] = [{"nom": D["nom"], "rail": len(s.m["rail"]) - 1, "boucle": True, "gares": [g for _, g in sorted(rangs, key=lambda r: r[0])]}]
        s.mesures["circuit_km"] = round(float(abscisse(tour)[-1]) / 1000, 1)
        s.lignes_train = [l]
        r = ndi.gaussian_filter1d(np.linalg.norm(np.gradient(np.gradient(l[:, :2], axis=0), axis=0), axis=1) / 25.0, 2)[6:-6]
        s.mesures["train"] = {"km": round(float(a[-1]) / 1000, 1), "pente_max_%": round(100 * float(np.max(np.abs(np.diff(l[:, 2]) / np.diff(a)))), 1),
                              "rayon_min_m": round(1 / float(r.max())), "viaducs": k, "viaducs_m": int(pont.sum() * 5), "viaduc_haut_m": round(float(ec.max()), 1),
                              "tunnels": [int(5 * (lab == i).sum()) for i in range(1, kt + 1)], "tranchee_m": round(float(-ec[~tunnel].min()), 1), "alt": [round(float(l[:, 2].min())), round(float(l[:, 2].max()))]}
        note("train : %s" % s.mesures["train"])

    # ------------------------------------------------------------- sentiers de haute montagne
    def sentiers(s):
        D = s.d["montagne"]
        n = 2
        P = s.P * n
        f, X, Y = s.boite(*D["boite"])
        h = s.h[f][::n, ::n]
        X, Y = X[::n, ::n], Y[::n, ::n]
        sec = s.sec[f][::n, ::n]
        ny, nx = h.shape
        g = np.hypot(*np.gradient(ndi.gaussian_filter(h, 0.7), P))
        base = np.arange(ny * nx).reshape(ny, nx)
        I, J, W = [], [], []
        for di, dj in [(a, b) for a in range(-2, 3) for b in range(-2, 3) if math.gcd(a, b) == 1]:
            a = base[max(0, -di):ny - max(0, di), max(0, -dj):nx - max(0, dj)].ravel()
            b = base[max(0, di):ny + min(0, di), max(0, dj):nx + min(0, dj)].ravel()
            L = P * math.hypot(di, dj)
            p = np.abs(h.ravel()[b] - h.ravel()[a]) / L
            c = L * (1 + (p / 0.17) ** 2.4 + (g.ravel()[b] / 0.95) ** 3) * np.where(sec.ravel()[b], 1.0, 25.0)
            I.append(a), J.append(b), W.append(c)
        G = csr_matrix((np.concatenate(W), (np.concatenate(I), np.concatenate(J))), shape=(ny * nx,) * 2)

        def noeud(q):
            return int(np.clip(round((q[1] - Y[0, 0]) / P), 0, ny - 1)) * nx + int(np.clip(round((q[0] - X[0, 0]) / P), 0, nx - 1))

        s.neufs = []
        for t in D["sentiers"]:
            k = []
            for a, b in zip(t["par"], t["par"][1:]):
                na, nb = noeud(a), noeud(b)
                _, pred = dijkstra(G, indices=na, return_predecessors=True)
                tr = [nb]
                while tr[-1] != na and pred[tr[-1]] >= 0:
                    tr.append(pred[tr[-1]])
                k += tr[::-1][1 if k else 0:]
            l = np.column_stack([X.ravel()[k], Y.ravel()[k]]).astype(float)
            for _ in range(2):
                l[1:-1] = (l[:-2] + 2 * l[1:-1] + l[2:]) / 4
            l = resserre(l, 6.0)
            s.neufs.append({"nom": t["nom"], "l": l})
        # la banquette : un replat de 3 m taillé dans la pente
        for t in s.neufs:
            l = t["l"]
            a = abscisse(l)
            z = s.profil_doux(s.lit(l[:, 0], l[:, 1]), a, 0.42, 14)
            t["l"] = l = np.column_stack([l[:, :2], z])
            f, X, Y = s.boite(l[:, 0].min() - 30, l[:, 1].min() - 30, l[:, 0].max() + 30, l[:, 1].max() + 30)
            d, (zz,) = s.pres_de(l, X, Y, 20, 2.0)
            m = np.where(np.isfinite(d), lisse(18, 5, np.minimum(d, 99)), 0) * s.sec[f]
            s.h[f] = (s.h[f] + (zz - s.h[f]) * m).astype(np.float32)
        P_ = [np.abs(np.diff(t["l"][:, 2])) / np.maximum(np.diff(abscisse(t["l"])), 0.1) for t in s.neufs]
        s.mesures["sentiers"] = {t["nom"]: [round(abscisse(t["l"])[-1]), round(100 * float(np.percentile(p, 90)))] for t, p in zip(s.neufs, P_)}
        for t in s.neufs:
            s.m["reseau"].append({"rang": "sentier", "zone": 1, "nom": t["nom"], "pts": t["l"].round(1).tolist()})
        note("sentiers de montagne")

    def passages(s, pente=0.12, portee=90.0):
        """Là où une route ou un chemin coupe une voie posée au sol, il la croise à niveau : sa bande de terrain monte ou descend en rampe douce."""
        rails = [resserre(np.asarray(l, float), 2.0) for l in s.m["rail"]]
        voie = np.vstack(rails)
        arbre = cKDTree(voie[:, :2])
        haut = [resserre(np.asarray(o["pts"], float)[:, :2], 3.0) for o in s.m["ponts"]] + [resserre(np.asarray(o["pts"], float)[:, :2], 3.0) for o in s.m["tunnels"]]
        haut = cKDTree(np.vstack(haut))
        s.croisements, ecarts = [], []
        for l in s.m["routes"] + [c["pts"] for c in s.m["reseau"]]:
            l = np.asarray(l, float)
            if len(l) < 2:
                continue
            p = resserre(l[:, :2], 2.0)
            a = abscisse(p)
            d, k = arbre.query(p)
            lab, n = ndi.label(d < 3.0)
            for i in range(1, n + 1):
                u = np.flatnonzero(lab == i)
                c = u[int(np.argmin(d[u]))]
                if haut.query(p[c])[0] < 9 or float(s.lit(*p[c], s.k)) < 0.05:
                    continue
                rail_z = voie[k[u], 2]                                       # le long du croisement, la voie elle-même peut monter
                e = rail_z - s.lit(p[u, 0], p[u, 1])                          # le chemin garde sa pente ; seul l'écart avec la voie se rattrape peu à peu
                m = np.abs(a - a[c]) <= portee
                z = s.lit(p[m, 0], p[m, 1])
                loin = np.maximum(np.maximum(a[u[0]] - a[m], a[m] - a[u[-1]]) - 3.0, 0)
                q = np.column_stack([p[m], z + np.interp(a[m], a[u], e) * lisse(np.clip(np.abs(e).max() * 1.5 / pente, 12, portee - 8), 0, loin)])
                ecarts.append(float(np.abs(q[:, 2] - z).max()))
                f, X, Y = s.boite(q[:, 0].min() - 20, q[:, 1].min() - 20, q[:, 0].max() + 20, q[:, 1].max() + 20)
                dp, (zz,) = s.pres_de(q, X, Y, 14, 2.0)
                dr = arbre.query(np.column_stack([X.ravel(), Y.ravel()]))[0].reshape(X.shape)
                w = np.where(np.isfinite(dp), lisse(13, 4, np.minimum(dp, 99)), 0) * lisse(3, 7, dr) * s.sec[f]
                s.h[f] = (s.h[f] + (zz - s.h[f]) * w).astype(np.float32)
                s.croisements.append(q)
        s.mesures["passages_a_niveau"] = [len(ecarts), round(max(ecarts, default=0.0), 1)]
        note("passages à niveau : %s" % s.mesures["passages_a_niveau"])

    def caler_passages(s):
        """Près d'un passage à niveau, la hauteur écrite des routes et chemins est celle du sol."""
        if not s.croisements:
            return
        arbre = cKDTree(np.vstack(s.croisements)[:, :2])
        for L, cle in ((s.m["routes"], None), (s.m["reseau"], "pts")):
            for i, l in enumerate(L):
                p = np.asarray(l[cle] if cle else l, float)
                if len(p) < 2:
                    continue
                m = arbre.query(p[:, :2])[0] < 5
                if m.any():
                    p[m, 2] = s.lit(p[m, 0], p[m, 1])
                    if cle:
                        l[cle] = p.round(2).tolist()
                    else:
                        L[i] = p.round(2).tolist()

    # ------------------------------------------------------------- sol, neige, plantes
    def sols(s):
        D = s.d["montagne"]["neige"]
        c = s.c
        f, X, Y = s.boite(*s.d["montagne"]["boite"])
        h, haut, sec = s.h[f], s.haut[f], s.sec[f]
        g = np.hypot(*np.gradient(ndi.gaussian_filter(h, 0.8), s.P))
        B = lambda e, gr, o=4: fbm(X, Y, e, o, 0.55, gr)
        est = lisse(D["de"], D["a"], X + B(700, 740) * 260)
        lim = D["ouest"] + (D["est"] - D["ouest"]) * est + B(260, 741) * 90
        s.lim = lim
        neige = lisse(-45, 60, h - lim) * lisse(1.5, 0.95, g)
        neige = np.maximum(neige, lisse(180, 420, h - lim) * lisse(2.4, 1.5, g) * 0.9)
        couloir = np.clip((ndi.gaussian_filter(h, 5) - h) / 7.0, 0, 1) * lisse(-60, 60, h - lim)                    # neige gardée dans les creux
        vire = lisse(0.55, 0.85, np.sin(h / 17.0 + B(260, 752) * 6) * 0.5 + 0.5) * lisse(0, 160, h - lim) * 0.75
        neige = np.maximum(neige, np.maximum(couloir, vire) * lisse(2.6, 1.5, g))
        col = c.col[f].astype(np.float32)

        def mel(base, coul, w):
            return base + (np.array(coul, np.float32) - base) * np.clip(w, 0, 1)[..., None]

        herbe = mel(mel(np.broadcast_to(np.array((112, 134, 66), np.float32), col.shape), (150, 150, 84), lisse(-0.15, 0.3, B(210, 742))),
                    (92, 118, 62), lisse(0.05, 0.35, B(90, 743)))
        herbe = mel(herbe, (128, 104, 156), lisse(0.24, 0.34, B(120, 744)) * 0.55)
        roc = mel(mel(np.broadcast_to(np.array((128, 122, 114), np.float32), col.shape), (158, 148, 134), lisse(-0.2, 0.3, B(330, 745))),
                  (100, 98, 100), lisse(0.1, 0.4, np.sin(h / 23.0 + B(400, 746) * 5) * 0.5 + B(60, 747) * 0.4))
        pierres = mel(np.broadcast_to(np.array((150, 142, 130), np.float32), col.shape), (122, 118, 112), lisse(-0.1, 0.3, B(40, 748)))
        a = lisse(560, 760, h + B(300, 749) * 90) * haut
        neuf = mel(herbe, pierres[0, 0], np.zeros_like(h))
        w = lisse(0.52, 0.78, g + B(60, 750) * 0.25)
        neuf = neuf + (pierres - neuf) * w[..., None]
        w = lisse(0.82, 1.1, g + B(80, 751) * 0.2)
        neuf = neuf + (roc - neuf) * w[..., None]
        neuf = mel(neuf, (240, 243, 248), neige)
        creux = np.clip((h - ndi.gaussian_filter(h, 10)) / 26.0, -1, 1)
        neuf *= (1 + 0.16 * creux)[..., None]
        col += (neuf - col) * (a * sec)[..., None]
        c.col[f] = np.clip(col, 0, 255).astype(np.uint8)
        # limite des neiges lue par le socle (canal 0, 4000 m au plus)
        L = c.neige[f][:, :, 0].astype(np.float32) / 255 * 4000
        c.neige[f[0], f[1], 0] = np.clip((L + (lim - L) * (a > 0.3)) / 4000 * 255, 0, 255).astype(np.uint8)
        alpin = s.m["milieux"].index("alpin")
        c.milieu[f] = np.where((a > 0.6) & sec, alpin, c.milieu[f])
        s.neige_m = np.zeros(s.h.shape, np.float32)
        s.neige_m[f] = neige * a
        s.alpage = np.zeros(s.h.shape, np.float32)
        s.alpage[f] = a
        # collines : la couleur suit la forme (croupes dorées, creux verts)
        R = np.clip((s.h - ndi.gaussian_filter(s.h, 18)) / 7.0, -1, 1) * lisse(3, 14, s.U)
        c.col[:] = np.clip(c.col * (1 + np.stack([0.13 * R, 0.07 * R, -0.03 * R], -1)), 0, 255).astype(np.uint8)
        for q, w, fente in s.glaces:                                          # glace vive : bleu pâle, bleu profond dans les crevasses
            w = np.clip(w * (0.55 + 0.6 * fbm(s.X[q], s.Y[q], 60, 3, 0.5, 917)), 0, 0.9)[..., None]
            fr = fente[..., None]
            glace = np.array((186, 214, 230)) * (1 - fr) + np.array((74, 138, 178)) * fr
            c.col[q] = np.clip(c.col[q] * (1 - np.maximum(w, fr)) + glace * np.maximum(w, fr), 0, 255).astype(np.uint8)
        for q, w, teinte in s.teintes:                                        # parois nues des sites
            g = np.hypot(*np.gradient(s.h[q], s.P))
            v_ = (np.clip(w * 2, 0, 1) * lisse(0.75, 1.3, g + fbm(s.X[q], s.Y[q], 40, 3, 0.5, 918) * 0.3))[..., None]
            strate = 1 + 0.10 * np.sin(s.h[q] / 3.1 + fbm(s.X[q], s.Y[q], 200, 3, 0.5, 919) * 5)[..., None]
            c.col[q] = np.clip(c.col[q] * (1 - v_) + np.array(teinte) * strate * v_, 0, 255).astype(np.uint8)
        # chemins neufs
        for t in s.neufs:
            q, X, Y = s.boite(t["l"][:, 0].min() - 20, t["l"][:, 1].min() - 20, t["l"][:, 0].max() + 20, t["l"][:, 1].max() + 20)
            d, _ = s.pres_de(t["l"][:, :2], X, Y, 9)
            c.col[q] = np.where((d < 5)[..., None], (c.col[q] * 0.35 + np.array((164, 148, 126)) * 0.65).astype(np.uint8), c.col[q])
        note("sols et neige")

    def plantes(s):
        c = s.c
        v = c.veg
        i, j = s.ij(v[:, 1], v[:, 2])
        g = np.hypot(*np.gradient(s.h, s.P)).astype(np.float32)
        E = {n: k for k, n in enumerate(s.m["especes"])}
        eau_ok = np.isin(v[:, 0], [E["nenuphar"], E["cypres"], E["roseau"], E["arbre_mort"]])
        garde = (s.sec[i, j] | eau_ok) & ~s.eau_neuve[i, j] & ~(s.alpage[i, j] > 0.5)
        v = v[garde]
        i, j = i[garde], j[garde]
        sec = s.sec[i, j]
        v[:, 3] = np.where(sec, s.lit(v[:, 1], v[:, 2]) + (v[:, 3] - s.lit(v[:, 1], v[:, 2], s.h0)) * 0.0, v[:, 3])
        chem = np.zeros(s.h.shape, bool)
        for t in s.neufs:
            a, b = s.ij(t["l"][:, 0], t["l"][:, 1])
            chem[a, b] = True
        chem = ndi.binary_dilation(chem, iterations=1)
        voie = np.zeros(s.h.shape, bool)
        for l in s.lignes_train:
            a, b = s.ij(l[:, 0], l[:, 1])
            voie[a, b] = True
        voie = ndi.binary_dilation(voie, iterations=2)
        v = v[~voie[s.ij(v[:, 1], v[:, 2])]]
        chem |= voie
        occ = np.zeros(s.h.shape, bool)
        for p, w in s.plats:                                                # le coeur du plateau reste ouvert pour le village
            x, y = s.X, s.Y
            occ |= s.ellipse(x, y, p["centre"], [p["rayons"][0] * 0.62, p["rayons"][1] * 0.6], p["cap"]) < 1
        f, X, Y = s.boite(*s.d["montagne"]["boite"])
        h, a, nei, pente = s.h[f], s.alpage[f], s.neige_m[f], g[f]
        libre = s.sec[f] & ~chem[f]
        alt = h + fbm(X, Y, 260, 4, 0.6, 760) * 110
        amas = lisse(-0.12, 0.16, fbm(X, Y, 230, 4, 0.6, 761))
        amas2 = lisse(0.0, 0.22, fbm(X, Y, 130, 4, 0.6, 762))
        ouest = lisse(-900, -1700, X)
        dore = lisse(420, 180, np.hypot((X + 2230) * 1.2, (Y - 4060) * 0.75))                 # combe des mélèzes, or en toute saison
        lots = [("epicea", 17, a * lisse(1190 , 900, alt) * (0.12 + 0.85 * amas) * lisse(1.05, 0.7, pente) * (1 - 0.35 * nei), (0.6, 1.15), True),
                ("bouleau", 21, a * ouest * lisse(1330, 1160, alt) * lisse(760, 960, alt) * np.maximum(amas2 * 0.6, 0.85 * dore) * lisse(0.8, 0.45, pente), (0.6, 0.95), True),
                ("pin_vent", 21, a * lisse(1420, 1240, alt) * lisse(860, 1040, alt) * amas2 * 0.55 * lisse(1.1, 0.8, pente), (0.5, 1.05), True),
                ("lupin_alpin", 11, a * (1 - nei) * lisse(0.55, 0.3, pente) * lisse(-0.02, 0.2, fbm(X, Y, 95, 3, 0.6, 763)) * 0.95, (0.8, 1.4), False),
                ("marguerite", 11, a * ouest * (1 - nei) * lisse(0.5, 0.25, pente) * lisse(0.1, 0.28, fbm(X, Y, 80, 3, 0.6, 764)) * 0.6, (0.7, 1.2), False),
                ("rocher", 19, a * (0.03 + 0.42 * lisse(0.4, 0.6, pente) * lisse(1.0, 0.75, pente)) , (0.5, 2.0), True)]
        neuves = []
        x0, y0, x1, y1 = s.d["montagne"]["boite"]
        for nom, pas, dens, ech, gros in lots:
            nx, ny = int((x1 - x0) / pas), int((y1 - y0) / pas)
            u, w = np.meshgrid(np.arange(nx), np.arange(ny))
            px = x0 + (u.ravel() + s.rng.uniform(0, 1, nx * ny)) * pas
            py = y0 + (w.ravel() + s.rng.uniform(0, 1, nx * ny)) * pas
            ii = np.clip(((py - y0) / s.P).astype(int), 0, h.shape[0] - 1)
            jj = np.clip(((px - x0) / s.P).astype(int), 0, h.shape[1] - 1)
            ok = (s.rng.random(nx * ny) < dens[ii, jj]) & libre[ii, jj]
            if gros:
                gi, gj = s.ij(px, py)
                ok &= ~occ[gi, gj]
            px, py = px[ok], py[ok]
            k = len(px)
            neuves.append(np.column_stack([np.full(k, E[nom]), px, py, s.lit(px, py), s.rng.uniform(*ech, k), s.rng.uniform(0, 6.283, k)]))
        s.mesures["plantes_neuves"] = {l[0]: len(n) for l, n in zip(lots, neuves)}
        c.veg = np.vstack([v] + neuves).astype(np.float32)
        note("plantes : %d" % len(c.veg))

    # ------------------------------------------------------------- tout reposer
    def degager_voie(s, b, libre=4.0):
        """Une maison dont un angle mord sur la voie ferrée s'en écarte, perpendiculairement (10 m au plus ; au-delà, c'est la ville, que le vrai quartier remplace)."""
        n = 0
        for r in s.m["rail"]:
            r = np.asarray(r, float)[:, :2]
            for k in range(len(b)):
                p, (ca, sa) = b[k, 1:3].astype(float), (math.cos(b[k, 4]), math.sin(b[k, 4]))
                d = r - p
                i = int(np.argmin(np.hypot(*d.T)))
                if not 1.0 < math.hypot(*d[i]) < 40:
                    continue
                t = r[min(i + 2, len(r) - 1)] - r[max(i - 2, 0)]
                no = np.array((-t[1], t[0])) / max(math.hypot(*t), 1e-6)
                ecart = float(-d[i] @ no)                                  # de quel côté de la voie, et à quelle distance
                no *= math.copysign(1, ecart)
                emprise = abs(no @ (ca, sa)) * b[k, 5] / 2 + abs(no @ (-sa, ca)) * b[k, 6] / 2
                manque = emprise + libre - abs(ecart)
                if 0 < manque < 10:
                    b[k, 1:3] = p + no * manque
                    b[k, 3] += float(s.lit(*b[k, 1:3].astype(float), s.h)) - float(s.lit(*p, s.h))
                    n += 1
        note("maisons écartées de la voie : %d" % n)
        return b

    def reposer(s):
        m, c = s.m, s.c
        dz = s.h - s.h0

        def dec(x, y):
            return np.asarray(s.lit(x, y, dz), float)

        b = np.array(c.bati, np.float32)
        i, j = s.ij(b[:, 1], b[:, 2])
        b[:, 3] += np.where(s.sec[i, j], dec(b[:, 1], b[:, 2]), 0)
        c.bati = s.degager_voie(b)
        for l in m["lieux"].values():
            i, j = s.ij(*l["xy"])
            l["z"] = round(l["z"] + float(dec(*l["xy"])) * bool(s.sec[i, j]), 1)
        for cle in ("zones", "transitions"):
            for l in m[cle]:
                l["z"] = round(l["z"] + float(dec(*l["xy"])), 1)
        for p in s.d["montagne"]["sommets"]:                              # les sommets nommés : à leur nouvelle place, au point le plus haut
            for l in m["sommets"]:
                if l["nom"] == p["nom"]:
                    f, X, Y = s.boite(p["xy"][0] - 260, p["xy"][1] - 260, p["xy"][0] + 260, p["xy"][1] + 260)
                    k = int(np.argmax(s.h[f]))
                    l["xy"], l["z"] = [round(float(X.ravel()[k]), 1), round(float(Y.ravel()[k]), 1)], round(float(s.h[f].ravel()[k]), 1)
        for t in m["reseau"]:
            if "nom" not in t:
                p = np.asarray(t["pts"], float)
                p[:, 2] += dec(p[:, 0], p[:, 1])
                t["pts"] = p.round(1).tolist()
        s.caler_passages()
        for cle in ("sentiers", "gare"):
            m[cle] = [np.column_stack([np.asarray(l, float)[:, :2], np.asarray(l, float)[:, 2] + dec(np.asarray(l, float)[:, 0], np.asarray(l, float)[:, 1])]).round(2).tolist() for l in m[cle]]
        for p in m["ponts"]:                                              # le tablier suit ses deux bouts
            if p.pop("neuf", False):
                continue
            q = np.asarray(p["pts"], float)
            a, e = dec(q[0, 0], q[0, 1]), dec(q[-1, 0], q[-1, 1])
            q[:, 2] += np.linspace(float(a), float(e), len(q))
            p["pts"] = q.round(1).tolist()
        for v in m["villages"].values():
            for b in v["maisons"]:
                b[3] = round(b[3] + float(dec(b[1], b[2])), 2)
            for b in v["publics"]:
                b[4] = round(b[4] + float(dec(b[2], b[3])), 2)
        g = np.hypot(*np.gradient(s.h, s.P))
        km2 = s.P ** 2 / 1e6
        nord = (s.Y > 3700) & (s.X < 4600) & (s.h > 560) & s.sec
        s.mesures["montagne_km2"] = {"a_pied_avant": round(float((nord & (np.hypot(*np.gradient(s.h0, s.P)) < 0.84)).sum() * km2), 2),
                                     "a_pied": round(float((nord & (g < 0.84)).sum() * km2), 2),
                                     "enneige_a_pied": round(float((nord & (g < 0.84) & (s.neige_m > 0.5)).sum() * km2), 2),
                                     "vert_a_pied": round(float((nord & (g < 0.84) & (s.neige_m < 0.2)).sum() * km2), 2)}
        m["surfaces"]["parcourable"] = float((s.sec & (s.h < 1900) & (g < 1.0)).sum() * km2)
        m["surfaces"]["altitude_max"] = float(s.h.max())
        m["relief"] = s.mesures
        c.h = s.h
        note(json.dumps(s.mesures, ensure_ascii=False))

    def appliquer(s, memo=None):
        """memo : fichier gardant le terrain avant le train, pour ne régler que la suite (essais)."""
        if memo and Path(memo).exists():
            garde = pickle.loads(Path(memo).read_bytes())
            s.c.__dict__.update(garde.pop("c"))
            s.__dict__.update(garde)
        else:
            s.plaine()
            s.tenus()
            s.montagne()
            s.rouges()
            s.glaces = []
            s.cornes()
            s.cote_haute()
            s.eaux_hautes()
            s.cirques()
            s.adoucir_dents()
            s.collines()
            s.poser_collines()
            s.terrasses()
            if memo:
                e = {k: v for k, v in s.__dict__.items() if k not in ("c", "d", "rng")}
                Path(memo).write_bytes(pickle.dumps(e | {"c": dict(s.c.__dict__)}, protocol=5))
        s.train()
        s.sentiers()
        s.passages()
        s.sols()
        s.plantes()
        s.reposer()
        return s


def modeler(monde, champs, memo=None):
    """monde (tel que dans monde.json) et champs (tels que dans monde.npz) d'une carte sans relief travaillé -> les mêmes, sculptés.
    Dernière étape de tools/carte_monde.py ; seule, sur une carte déjà écrite, pour régler le relief en une minute."""
    c = type("C", (), {})()
    c.X0, c.Y0 = monde["boite"][:2]
    c.PAS = monde["pas"]
    noms = dict(h="h", eau="eau", genre="genre", col="sol", ceau="ceau", neige="neige", milieu="milieu", veg="veg", bati="bati")
    for k, n in noms.items():
        setattr(c, k, np.array(champs[n]))
    R = Relief(c, monde).appliquer(memo)
    monde = R.m
    sec = np.isnan(c.eau)
    if np.isnan(c.h).any() or ((c.col.astype(int).sum(-1) < 60) & sec).sum() > 50:
        raise SystemExit("relief : hauteurs invalides ou sol noir (%d cases)" % ((c.col.astype(int).sum(-1) < 60) & sec).sum())
    reels = ("h", "eau", "veg", "bati")
    champs = {n: getattr(c, k).astype(np.float32) if n in reels else getattr(c, k) for k, n in noms.items()}
    return carte_forets.affiner(monde, champs, R.k)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--base", required=True)
    a.add_argument("--sortie", required=True)
    a.add_argument("--memo", help="terrain avant le train : écrit s'il manque, repris sinon (à effacer quand le terrain change)")
    o = a.parse_args()
    base, sortie = Path(o.base), Path(o.sortie)
    if sortie.resolve() == (RACINE / "out" / "carte").resolve():
        raise SystemExit("la carte en place ne se refait que par tools/carte_monde.py")
    monde = json.loads((base / "monde.json").read_text(encoding="utf-8"))
    z = np.load(base / "monde.npz")
    note("carte lue")
    monde, champs = modeler(monde, z, o.memo)
    sortie.mkdir(parents=True, exist_ok=True)
    (sortie / "monde.json").write_text(json.dumps(monde, ensure_ascii=False), encoding="utf-8")
    np.savez(sortie / "monde.npz", **champs)
    note("écrit : %s" % sortie)


if __name__ == "__main__":
    main()
