"""Bourgs, hameaux et fermes de la grande carte (monde/zones/*/lieux.json), appelé par carte_monde.py.

Chaque lieu a un plan qui lui est propre (clé « forme ») : rue de gare, rangs le long d'une levée, port en
amphithéâtre, place, cercle, cour, rangs de compagnie, longues bandes, file le long d'un bayou... Les maisons déjà
posées par carte_monde.py dans l'emprise comptent dans le nombre visé ; on ajoute ce qui manque.

- `Villages(c, types)` : trace les plans (maisons, bâtiments publics, rues, champs) sans rien modifier ;
- `peindre(col)` : sol des champs, cours, places et rues ;
- `implanter(veg, bati, especes)` : ajoute le bâti, dégage et plante la végétation ;
- `habites` : lieux à relier par les chemins (carte_sentiers.py) ; `export()` : le détail pour monde.json.

Graine propre à chaque lieu : le reste de la carte ne bouge pas.
"""
import math
import zlib

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

from commun import donnees

DONNEES = None          # essai d'une fiche : dossier d'un villages.json et d'un points_interet.json (tools/socle_export.py)
MAISONS = ("maison", "cabane", "shotgun", "pilotis", "flottante", "tente")
TAILLES = {"maison": (13, 9, 7.0), "cabane": (11, 8, 5.2), "shotgun": (17, 7, 5.8), "pilotis": (12, 9, 6.5),
           "flottante": (12, 8, 5.0), "brique": (13, 10, 9.0)}
# début du nom d'un bâtiment public -> (modèle, longueur, largeur, hauteur) ; le reste n'a pas de toit à poser
PUBLICS = (
    ("église", ("eglise_bois", 24, 12, 17)), ("chapelle", ("eglise_bois", 15, 8, 11)), ("école", ("ecole", 21, 11, 9)),
    ("magasin général", ("commerce", 17, 12, 8)), ("magasin de", ("commerce", 17, 12, 8)), ("magasin", ("commerce", 14, 10, 7)),
    ("armurier", ("commerce", 9, 8, 6)), ("comptoir", ("commerce", 12, 9, 6)), ("banque", ("brique", 12, 10, 9)),
    ("bureau de poste", ("commerce", 9, 7, 5)), ("assurance", ("commerce", 8, 7, 5)), ("buvette", ("commerce", 9, 7, 5)),
    ("forge", ("grange", 11, 8, 5)), ("halle", ("hangar", 26, 14, 6)), ("moulin", ("grange", 13, 10, 12)),
    ("relais", ("grange", 19, 11, 7)), ("gare", ("entrepot", 28, 9, 7)), ("halte du train", ("entrepot", 12, 6, 5)),
    ("scierie", ("hangar", 46, 17, 9)), ("château d'eau", ("chateau_eau", 9, 9, 20)), ("chevalement", ("grue", 10, 10, 26)),
    ("bocard", ("hangar", 20, 15, 11)), ("glacière", ("entrepot", 19, 12, 9)), ("salle", ("hangar", 19, 11, 6)),
    ("cantine", ("hangar", 18, 9, 5)), ("abri de tonte", ("hangar", 22, 11, 5)), ("débarcadère", ("hangar", 12, 7, 4)),
    ("séchoirs à", ("hangar", 16, 7, 4)), ("table d'écaillage", ("hangar", 20, 7, 4)), ("saurisserie", ("hangar", 22, 9, 5)),
    ("fumoir", ("cabane", 7, 6, 4)), ("atelier", ("grange", 12, 8, 5)), ("four", ("cabane", 5, 5, 3)),
    ("chaudières", ("cheminee", 4, 4, 10)), ("grange à riz", ("grange", 16, 11, 9)),
)
CULTURES = {"canne": (118, 164, 52), "coton": (204, 200, 170), "maïs": (188, 172, 66), "riz": (86, 148, 122),
            "foin": (208, 184, 104), "pâturage": (152, 170, 86), "sorgho": (172, 108, 58), "verger": (104, 138, 68),
            "potager": (132, 100, 66), "patates douces": (146, 108, 72), "pommes de terre": (136, 116, 80),
            "choux": (100, 146, 106), "oignons": (178, 156, 96), "luzerne irriguée": (68, 140, 72), "piments": (164, 82, 50),
            "artichauts": (118, 142, 104), "bananiers": (78, 132, 60), "potager en caisses": (112, 124, 70),
            "potager flottant": (112, 124, 70), "parc": (178, 150, 110), "plateforme": (222, 136, 112),
            "coquilles": (236, 232, 218), "cimetière": (170, 178, 148)}
RAYURES = ("canne", "potager", "choux", "oignons", "maïs", "artichauts", "piments", "riz")


def graine(texte):
    return zlib.crc32(texte.encode("utf-8"))


def longueurs(p):
    return np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])


def resserre(c, pas=8.0):
    p = np.asarray(c, float)[:, :2]
    s = longueurs(p)
    t = np.append(np.arange(0, s[-1], pas), s[-1])
    return np.column_stack([np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])])


def vec(a):
    return np.array((math.cos(a), math.sin(a)))


class Villages:
    def __init__(s, c, types, iles=False):
        """c : X0, Y0, PAS, h, eau, routes, rail, rues, bati (accès à carte_monde).
        iles : seulement les lieux des îles (clé « ile »), posés par carte_iles.py ; sinon tous les autres."""
        s.c, s.T = c, types
        s.lieux = [v for v in donnees.villages(DONNEES) if bool(v.get("ile")) == iles
                   and not (DONNEES is None and v.get("relief"))]          # né du relief travaillé : posé par socle_export.py, une fois le sol sculpté
        ny, nx = c.h.shape
        s.sec_g = np.isnan(c.eau)
        hs = ndi.gaussian_filter(c.h, 3)
        dw = ndi.gaussian_filter((ndi.distance_transform_edt(s.sec_g) * c.PAS).astype(np.float32), 1.5)
        s.champs_ = {"alt": (hs,) + tuple(np.gradient(hs, c.PAS)), "eau": (dw,) + tuple(np.gradient(dw, c.PAS))}
        s.pente_g = np.hypot(s.champs_["alt"][1], s.champs_["alt"][2])
        s.routes = cKDTree(np.concatenate([resserre(l, 4) for l in c.routes]))
        s.rail = cKDTree(np.concatenate([resserre(l, 4) for l in c.rail]))
        s.faubourg = cKDTree(np.concatenate([resserre(l, 6) for l in c.rues])) if c.rues else None
        types_nom = {v: k for k, v in types.items()}
        s.anciens = np.array(c.bati, float)
        s.anciens_nom = [types_nom[int(k)] for k in s.anciens[:, 0]]
        s.arbre_b = cKDTree(s.anciens[:, 1:3])
        s.hauts = [np.array(p["xy"], float) for p in donnees.points_interet(DONNEES) if p["niveau"] == "haut_lieu" and not p.get("relief")]
        s.cases = {}
        s.parcelles, s.cours, s.rues, s.arbres = [], [], [], []
        s.plans, s.habites = {}, []
        ordre = {"bourg": 0, "hameau": 1, "ferme": 2}
        for v in sorted(s.lieux, key=lambda v: ordre[v["rang"]]):
            s._lieu(v)

    # ------------------------------------------------------------- terrain
    def ij(s, p):
        i = int(round((p[1] - s.c.Y0) / s.c.PAS))
        j = int(round((p[0] - s.c.X0) / s.c.PAS))
        return min(max(i, 0), s.sec_g.shape[0] - 1), min(max(j, 0), s.sec_g.shape[1] - 1)

    def sec(s, p):
        return bool(s.sec_g[s.ij(p)])

    def pente(s, p):
        return float(s.pente_g[s.ij(p)])

    def sol(s, p):
        return float(s.c.h[s.ij(p)])

    def champ(s, nom, p):
        f, gy, gx = s.champs_[nom]
        i, j = s.ij(p)
        return float(f[i, j]), np.array((gx[i, j], gy[i, j]), float)

    def vers_niveau(s, nom, p, v0):
        """Déplace p jusqu'à la courbe « champ = v0 » (altitude ou distance à l'eau)."""
        p = np.array(p, float)
        for _ in range(40):
            v, g = s.champ(nom, p)
            n2 = float(g @ g)
            if abs(v - v0) < 1.5 or n2 < 1e-6:
                break
            d = (v0 - v) * g / n2
            p += d * min(1.0, 8.0 / max(np.linalg.norm(d), 1e-6))
        return p

    def courbe(s, nom, centre, v0, longueur, raide=0.45):
        """Rue qui suit une courbe de niveau (altitude) ou le bord de l'eau, des deux côtés du centre."""
        depart = s.vers_niveau(nom, centre, v0)
        if not s.sec(depart):
            return None
        bouts = []
        for sens in (1, -1):
            p, t, pts = depart.copy(), None, []
            for _ in range(int(longueur / 2 / 8)):
                _, g = s.champ(nom, p)
                n = np.linalg.norm(g)
                if n > 1e-4:
                    u = np.array((-g[1], g[0])) / n * sens
                    if t is not None and u @ t < 0:
                        u = -u
                    t = u if t is None else t * 0.6 + u * 0.4
                    t /= max(np.linalg.norm(t), 1e-6)
                if t is None:
                    break
                q = p + t * 8
                v, g = s.champ(nom, q)
                n2 = float(g @ g)
                if n2 > 1e-4:
                    d = (v0 - v) * g / n2
                    q += d * min(1.0, 4.0 / max(np.linalg.norm(d), 1e-6))
                if not s.sec(q) or s.pente(q) > raide:
                    break
                pts.append(q)
                p = q
            bouts.append(pts)
        pts = bouts[1][::-1] + [depart] + bouts[0]
        return np.array(pts) if len(pts) > 3 else None

    def droite(s, centre, angle, longueur, raide=0.45):
        """Rue droite, coupée à l'eau ou à la paroi (on garde le morceau autour du centre)."""
        u = vec(angle)
        demi = []
        for sens in (1, -1):
            pts = []
            for d in np.arange(8, longueur / 2 + 1, 8):
                q = centre + u * d * sens
                if not s.sec(q) or s.pente(q) > raide:
                    break
                pts.append(q)
            demi.append(pts)
        pts = demi[1][::-1] + [np.array(centre, float)] + demi[0]
        return np.array(pts) if len(pts) > 3 else None

    def direction(s, p, arbre, rayon):
        """Angle de la route ou de la voie la plus proche (None si trop loin)."""
        d, i = arbre.query(p)
        if d > rayon:
            return None
        proches = arbre.data[arbre.query_ball_point(arbre.data[i], 45)]
        q = proches - proches.mean(axis=0)
        _, _, vt = np.linalg.svd(q, full_matrices=False)
        return math.atan2(vt[0][1], vt[0][0])

    def angle_terrain(s, p, rayon=200):
        a = s.direction(p, s.routes, rayon)
        if a is not None:
            return a
        _, g = s.champ("alt", p)
        if np.linalg.norm(g) > 0.03:
            return math.atan2(g[0], -g[1])
        _, g = s.champ("eau", p)
        return math.atan2(g[0], -g[1])

    # ------------------------------------------------------------- occupation
    def pres(s, p):
        i, j = int(p[0] // 60), int(p[1] // 60)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                yield from s.cases.get((i + di, j + dj), ())

    def reserver(s, p, r):
        s.cases.setdefault((int(p[0] // 60), int(p[1] // 60)), []).append((p[0], p[1], r))

    def libre(s, p, lx, ly, raide, route=9.0, voie=18.0, au_bord=False):
        r = max(lx, ly) * 0.5
        if not s.sec(p) or s.pente(p) > raide:
            return False
        if not au_bord and not all(s.sec((p[0] + dx, p[1] + dy)) for dx in (-r, r) for dy in (-r, r)):
            return False
        if s.routes.query(p)[0] < route + ly * 0.3 or s.rail.query(p)[0] < voie:
            return False
        if s.faubourg is not None and s.faubourg.query(p)[0] < 14:
            return False
        d, i = s.arbre_b.query(p)
        if d < r + max(s.anciens[i, 5], s.anciens[i, 6]) * 0.4:
            return False
        if any(np.hypot(p[0] - h[0], p[1] - h[1]) < 150 for h in s.hauts):
            return False
        return all(math.hypot(p[0] - a, p[1] - b) > r + q for a, b, q in s.pres(p))

    def poser(s, plan, genre, p, ang, lx, ly, ht, public=None):
        b = [s.T_inv(genre), float(p[0]), float(p[1]), s.sol(p), float(ang), float(lx), float(ly), float(ht)]
        s.reserver(p, max(lx, ly) * 0.52)
        if public is None:
            plan["maisons"].append(b)
        else:
            plan["publics"].append([public] + b)

    def T_inv(s, genre):
        return s.T[genre]

    # ------------------------------------------------------------- un lieu
    def _lieu(s, v):
        rng = np.random.default_rng(graine(v["id"]))
        c = np.array(v["xy"], float)
        plan = {"maisons": [], "publics": [], "rues": [], "parcelles": [], "deja": 0}
        s.plans[v["id"]] = plan
        forme, E = v["forme"], float(v["emprise"])
        deja = [k for k in s.arbre_b.query_ball_point(c, E) if s.anciens_nom[k] in MAISONS]
        plan["deja"] = len(deja)
        manque = max(v["maisons"] - len(deja), 0)
        raide = {"etages": 0.95, "amphitheatre": 0.6, "lacet": 0.42, "peigne": 0.4}.get(forme, 0.32)
        angle = s.angle_terrain(c)
        if forme == "eau":
            return
        rues, lots, angle = s._plan(v, c, forme, E, angle, raide, rng)
        if v["rang"] == "ferme":
            s._ferme(v, plan, c, angle, rng)
        else:
            # bâtiments publics d'abord, près du centre ; puis les maisons sur les lots, du centre vers le bord
            s._publics(v, plan, c, angle, rues, raide, rng)
            posees = s._maisons(v, plan, lots, manque, raide, rng)
            tour = 0
            while posees < manque and tour < 3:                      # pas assez de place : on élargit
                tour += 1
                _, plus, _ = s._plan(v, c, forme, E * (1 + 0.3 * tour), angle, raide + 0.05 * tour, rng, tour)
                posees += s._maisons(v, plan, plus, manque - posees, raide + 0.05 * tour, rng)
            plan["manque"] = manque - posees
            s._repere(v, plan, c, angle, rng)
        for rue in rues:
            plan["rues"].append(rue)
            s.rues.append(rue)
        s._champs(v, plan, c, angle, rng)
        s.habites.append((v["id"], v["xy"], v["rang"], rues))

    def _plan(s, v, c, forme, E, angle, raide, rng, tour=0):
        """Rues et lots d'un lieu selon sa forme. Un lot : (point, angle de façade)."""
        rues, lots = [], []

        def le_long(rue, pas_, recul=13.0, cotes=(1, -1), garder=True, jeu=0.0):
            if rue is None:
                return
            if garder:
                rues.append(rue)
            p = resserre(rue, 4)
            L = longueurs(p)
            for t in np.arange(pas_ * 0.4, L[-1], pas_):
                k = min(np.searchsorted(L, t), len(p) - 1)
                a, b = p[max(k - 2, 0)], p[min(k + 2, len(p) - 1)]
                u = b - a
                u = u / max(np.linalg.norm(u), 1e-6)
                n = np.array((-u[1], u[0]))
                for cote in cotes:
                    q = p[k] + n * cote * (recul + rng.uniform(-jeu, jeu)) + u * rng.uniform(-jeu, jeu)
                    lots.append((q, math.atan2(u[1], u[0]) + (0 if cote > 0 else math.pi) + rng.uniform(-jeu, jeu) * 0.02))

        serre = {"bourg": 19.0, "hameau": 22.0}.get(v["rang"], 30.0)
        if forme == "cour" and v["rang"] == "ferme":
            return rues, lots, angle
        if forme == "gare":
            a = s.direction(c, s.rail, 400)
            angle = angle if a is None else a
            n = vec(angle + math.pi / 2)
            pied = s.rail.data[s.rail.query(c)[1]]
            if (c - pied) @ n < 0:
                n = -n
            for k, recul in enumerate((38, 100, 162)[:2 + min(tour, 1)]):
                le_long(s.droite(pied + n * recul, angle, E * 1.5, raide), serre if k == 0 else serre + 4,
                        cotes=(1, -1) if k else (1 if vec(angle + math.pi / 2) @ n > 0 else -1,))
            for d in (-E * 0.35, E * 0.2):
                le_long(s.droite(pied + n * 105 + vec(angle) * d, angle + math.pi / 2, 130, raide), serre, garder=True)
        elif forme in ("rive", "anse", "bayou", "greve", "amphitheatre"):
            _, g = s.champ("eau", c)
            rangs = {"rive": (38, 86), "anse": (32, 70), "bayou": (30,), "greve": (20,), "amphitheatre": (34, 76, 122)}[forme]
            if v["id"] == "z00_bourg_du_bac":
                rangs = (36,)
            rangs = list(rangs) + [rangs[-1] + 46 * k for k in range(1, tour + 1)]
            ecart = {"anse": 30.0, "bayou": 29.0, "greve": 24.0}.get(forme, serre)
            for d in rangs:
                r = s.courbe("eau", c, d, E * (1.8 if forme in ("bayou", "greve", "anse") else 1.6), max(raide, 0.5))
                le_long(r, ecart, recul=11.0, jeu=4.0 if forme in ("anse", "bayou") else 1.0,
                        cotes=(1, -1) if forme in ("rive", "amphitheatre") else (1,))
        elif forme in ("lacet", "etages"):
            z0, g = s.champ("alt", c)
            niveaux = (0, 14, -14) if forme == "etages" else (0, 9)
            niveaux = list(niveaux) + [(18 + 12 * k) * (-1 if k % 2 else 1) for k in range(tour)]
            for dz in niveaux:
                r = s.courbe("alt", c, z0 + dz, E * (1.9 if dz == 0 else 1.1), raide)
                if r is not None and forme == "lacet":               # la rue serpente autour de la courbe
                    u = np.gradient(r, axis=0)
                    u /= np.maximum(np.linalg.norm(u, axis=1), 1e-6)[:, None]
                    r = r + np.column_stack([-u[:, 1], u[:, 0]]) * (13 * np.sin(longueurs(r) / 38.0))[:, None]
                    r = r[[s.sec(p) for p in r]]
                    r = r if len(r) > 3 else None
                le_long(r, serre, recul=12.0, jeu=2.0)
        elif forme == "place":
            n = 40
            for rayon in [52] + [95 + 40 * k for k in range(tour)]:
                anneau = np.array([c + vec(angle + 2 * math.pi * k / n) * rayon for k in range(n + 1)])
                le_long(anneau if all(s.sec(p) for p in anneau) else None, serre, recul=14.0, cotes=(-1,))
            for k in range(4):
                a = angle + k * math.pi / 2
                le_long(s.droite(c + vec(a) * (52 + E * 0.36), a, E * 0.72, raide), serre, recul=12.0)
        elif forme == "peigne":
            le_long(s.droite(c, angle, E * 1.5, raide), serre)
            _, g = s.champ("alt", c)
            n = vec(angle + math.pi / 2)
            if g @ n < 0:
                n = -n                                              # les rangées montent vers le puits
            for k in range(-3 - tour, 4 + tour):
                le_long(s.droite(c + vec(angle) * k * 52 + n * (68 + 6 * tour), angle + math.pi / 2, 96, raide), 17, recul=11.0)
        elif forme == "carrefour":
            for a in (angle, angle + math.pi / 2):
                le_long(s.droite(c, a, E * (1.7 + 0.2 * tour), raide), serre + 8, recul=15.0, jeu=4.0)
        elif forme == "rangees":
            n = vec(angle + math.pi / 2)
            for k in (-1, 1):
                r = s.droite(c + n * k * (20 + 44 * tour), angle, E * 1.2, raide)
                le_long(r, 19, recul=11.0, cotes=(1 if k > 0 else -1,))
        elif forme == "compagnie":
            n = vec(angle + math.pi / 2)
            for k in (0, 1, -1, 2, -2, 3, -3)[:3 + 2 * tour]:
                le_long(s.droite(c + n * k * 42, angle, E * 1.0, raide), 19, recul=11.0, cotes=(1,))
        elif forme == "longs_lots":
            _, g = s.champ("eau", c)
            angle = s.angle_terrain(c, 0)
            n = vec(angle + math.pi / 2)
            if g @ n < 0:
                n = -n
            le_long(s.droite(c, angle, E * 2.6 + 80 * tour, raide), 30, recul=14.0,
                    cotes=(1 if vec(angle + math.pi / 2) @ n > 0 else -1,))
        elif forme in ("cercle", "couronne", "bergerie", "cour"):
            if forme == "cercle":
                for k, rayon in enumerate([38 + 30 * k for k in range(1 + tour)] if tour else [42]):
                    n = int(2 * math.pi * rayon / 24)
                    for i in range(n):
                        a = 2 * math.pi * i / n + k * 0.3
                        lots.append((c + vec(a) * rayon, a - math.pi / 2))
                rues.append(np.array([c + vec(2 * math.pi * i / 32) * 27 for i in range(33)]))
            elif forme == "couronne":
                for k, rayon in enumerate((62, 88, 112)[:1 + tour]):
                    n = int(2 * math.pi * rayon / 30)
                    for i in range(n):
                        a = 2 * math.pi * i / n + k * 0.25
                        lots.append((c + vec(a) * rayon, a - math.pi / 2))
            else:
                demi = 36.0 if forme == "cour" else 44.0
                for k in range(1 + tour):
                    d = demi + 22 * k
                    for cote, a in enumerate((0, math.pi / 2, math.pi, 3 * math.pi / 2)):
                        if forme == "bergerie" and cote == 3 and not k:
                            continue                                  # le U s'ouvre d'un côté
                        for t in np.arange(-d + 9, d - 4, 19):
                            lots.append((c + vec(angle + a) * d + vec(angle + a + math.pi / 2) * t, angle + a - math.pi / 2))
            return rues, lots, angle
        lots.sort(key=lambda l: np.hypot(*(l[0] - c)))
        return rues, lots, angle

    def _maisons(s, v, plan, lots, combien, raide, rng):
        fait = 0
        bord = v["forme"] in ("rive", "anse", "bayou", "greve", "amphitheatre", "etages")
        for p, ang in lots:
            if fait >= combien:
                break
            genre = v["bati"][int(rng.integers(len(v["bati"])))]
            lx, ly, ht = TAILLES[genre]
            k = 1.0 if v["forme"] == "compagnie" else rng.uniform(0.85, 1.15)     # maisons de compagnie : identiques
            a = ang + math.pi / 2 if genre == "shotgun" else ang
            if not s.libre(p, lx * k, ly * k, raide, au_bord=bord):
                continue
            s.poser(plan, genre, p, a, lx * k, ly * k, ht)
            fait += 1
        return fait

    def _chercher(s, p0, lx, ly, raide, rayon=260, **kw):
        """L'emplacement libre le plus proche de p0."""
        for r in np.arange(0, rayon, 7.0):
            n = max(1, int(2 * math.pi * r / 12))
            for i in range(n):
                p = p0 + vec(2 * math.pi * i / n) * r
                if s.libre(p, lx, ly, raide, **kw):
                    return p
        return None

    def _publics(s, v, plan, c, angle, rues, raide, rng):
        k = 0
        for nom in v["publics"]:
            modele = next((m for debut, m in PUBLICS if nom.startswith(debut)), None)
            if modele is None:
                continue
            genre, lx, ly, ht = modele
            ang, p0, kw = angle, c + vec(angle + 0.9 + k * 2.4) * (22 + 9 * k), {}
            if genre == "eglise_bois" and nom.startswith("église"):
                ht = max(ht, v.get("repere", {}).get("hauteur_m", ht) if "clocher" in v.get("repere", {}).get("nom", "")
                         or "église" in v.get("repere", {}).get("nom", "") else ht)
            if nom.startswith(("gare", "halte du train")):
                pied = s.rail.data[s.rail.query(c)[1]]
                if np.linalg.norm(pied - c) > 260:
                    continue
                a = s.direction(pied, s.rail, 10)
                n = vec(a + math.pi / 2)
                if (c - pied) @ n < 0:
                    n = -n
                ang, p0, kw = a, pied + n * 15, {"voie": 9.0}
            elif nom.startswith("moulin à farine"):                 # la roue veut l'eau
                p0, kw = s.vers_niveau("eau", c, 12.0), {"au_bord": True}
            elif nom.startswith(("scierie", "bocard", "chevalement")):
                p0 = c + vec(angle + math.pi / 2) * (120 if nom.startswith("chevalement") else 95)
            elif nom.startswith(("débarcadère", "halle à la criée", "glacière", "séchoirs", "table", "saurisserie", "forge de marine")):
                p0, kw = s.vers_niveau("eau", c, 14.0), {"au_bord": True}
            p = s._chercher(p0, lx, ly, raide + 0.08, **kw)
            if p is None:
                p = s._chercher(c, lx, ly, raide + 0.25, rayon=420, au_bord=True, route=6.0)
            if p is None:
                continue
            s.poser(plan, genre, p, ang, lx, ly, ht, public=nom)
            k += 1
            if nom.startswith("scierie"):
                q = s._chercher(p + vec(angle) * 34, 6, 6, raide + 0.2, rayon=90, au_bord=True)
                if q is not None:
                    s.poser(plan, "cheminee", q, 0, 5, 5, 30, public="cheminée de la scierie")
        if "cimetière" in v["publics"]:
            for d in (130, 170, 210, 90):
                for i in range(8):
                    q = c + vec(angle + 2.2 + i * math.pi / 4) * d
                    if s.sec(q) and s.pente(q) < 0.25 and s.routes.query(q)[0] > 30 and s.rail.query(q)[0] > 30 \
                            and all(math.hypot(q[0] - a, q[1] - b) > 26 + r for a, b, r in s.pres(q)):
                        s._parcelle(plan, "cimetière", q, angle, 34, 24)
                        s.reserver(q, 22)
                        return

    def _repere(s, v, plan, c, angle, rng):
        """Ce qu'on voit de loin, quand un bâtiment public ne le donne pas déjà."""
        i = v["id"]
        if i == "b_trois_chenes":
            for k in range(3):
                p = c + vec(angle + 0.5 + k * 2.094) * 17
                s.arbres.append(("chene_vert", p[0], p[1], 2.1))
        elif i == "h_bardeaux":
            s.arbres.append(("arbre_mort", c[0], c[1], 1.3))
            p = s._chercher(c + vec(angle) * 64, 3, 3, 0.6, au_bord=True)
            if p is not None:
                s.poser(plan, "cheminee", p, 0, 2.2, 2.2, 35, public="mât d'abattage")
        elif i == "sucrerie":
            p = s._chercher(c + vec(angle) * 40, 7, 7, 0.4)
            if p is not None:
                s.poser(plan, "cheminee", p, 0, 6, 6, 28, public="cheminée de la sucrerie")
        elif i == "h_vieille_rive":
            for k in range(4):
                p = c + vec(angle) * (k * 26 - 39) + vec(angle + math.pi / 2) * 34
                if s.sec(p):
                    s.arbres.append(("chene_vert", p[0], p[1], 1.2))
        elif i == "z11_sechoirs_crevettes":
            for a in (-1, 1):
                if s.sec(c + vec(angle) * a * 24):
                    s._parcelle(plan, "plateforme", c + vec(angle) * a * 24, angle, 42, 56)
        elif i == "z15_camp_ecaillers":
            for k in range(5):
                p = s._chercher(c + vec(angle) * (k * 55 - 110), 14, 14, 0.4, au_bord=True)
                if p is not None:
                    s._parcelle(plan, "coquilles", p, angle + k, 20, 16)
                    s.reserver(p, 10)
        elif i == "h_bergers":
            s._parcelle(plan, "parc", c, angle, 56, 50)

    # ------------------------------------------------------------- champs et cours
    def _parcelle(s, plan, culture, centre, angle, long_, large):
        u, n = vec(angle) * long_ / 2, vec(angle + math.pi / 2) * large / 2
        coins = [centre - u - n, centre + u - n, centre + u + n, centre - u + n]
        plan["parcelles"].append([culture, [[round(float(q[0]), 1), round(float(q[1]), 1)] for q in coins]])

    def _cultivable(s, centre, angle, long_, large, raide, route=14.0):
        u, n = vec(angle) * long_ * 0.45, vec(angle + math.pi / 2) * large * 0.45
        pts = [centre, centre - u - n, centre + u - n, centre + u + n, centre - u + n]
        if not all(s.sec(p) and s.pente(p) < raide for p in pts):
            return False
        if s.routes.query(centre)[0] < route + large * 0.3 or s.rail.query(centre)[0] < route + large * 0.3:
            return False
        if s.faubourg is not None and s.faubourg.query(centre)[0] < 25:
            return False
        if s.arbre_b.query(centre)[0] < large * 0.5 + 6 or any(np.hypot(*(centre - h)) < 220 for h in s.hauts):
            return False
        return all(math.hypot(centre[0] - a, centre[1] - b) > r + large * 0.45 for a, b, r in s.pres(centre))

    def _ferme(s, v, plan, c, angle, rng):
        genre = v["bati"][int(rng.integers(len(v["bati"])))]
        lx, ly, ht = TAILLES[genre]
        for k in range(v["maisons"]):
            p = s._chercher(c + vec(angle) * k * 24, lx, ly, 0.45, rayon=90, route=6.0, au_bord=v["zone"] in (10, 11, 15, 2))
            if p is None and k == 0:
                p = c
            if p is None:
                continue
            s.poser(plan, genre, p, angle + rng.uniform(-0.2, 0.2), lx, ly, ht)
            if k == 0:
                c = p
        q = s._chercher(c + vec(angle + math.pi / 2 + rng.uniform(-0.6, 0.6)) * 26, 14, 10, 0.45, rayon=70, route=6.0, au_bord=True)
        if q is not None:
            s.poser(plan, "grange", q, angle + rng.uniform(-0.2, 0.2), rng.uniform(13, 19), rng.uniform(9, 12), rng.uniform(6, 8),
                    public="grange")
        plan["manque"] = 0
        s.cours.append((float(c[0]), float(c[1]), 24.0))

    def _champs(s, v, plan, c, angle, rng):
        if not v["champs"]:
            return
        raide = 0.3 if v["zone"] in (2, 3, 4) else 0.17
        points = [np.array((b[1], b[2])) for b in plan["maisons"]] + [np.array((b[2], b[3])) for b in plan["publics"]]
        points += [s.anciens[k, 1:3] for k in s.arbre_b.query_ball_point(c, v["emprise"]) if s.anciens_nom[k] in MAISONS]
        arbre = cKDTree(np.array(points)) if points else cKDTree(np.array([c]))
        cultures = [k for k in v["champs"] if k in CULTURES]
        if v["forme"] == "longs_lots":                                  # bandes étroites derrière chaque maison
            _, g = s.champ("eau", c)
            n = vec(angle + math.pi / 2)
            if g @ n < 0:
                n = -n
            for k, b in enumerate(sorted(plan["maisons"], key=lambda b: (b[1] - c[0]) * math.cos(angle) + (b[2] - c[1]) * math.sin(angle))):
                p = np.array((b[1], b[2]))
                for i in range(5):
                    q = p + n * (44 + i * 48)
                    if s._cultivable(q, angle, 24, 46, raide, route=8):
                        s._parcelle(plan, cultures[(k + (i > 2)) % len(cultures)], q, angle, 25, 47)
        elif v["rang"] == "ferme":
            faits, voulu = 0, {1: 2, 2: 3, 3: 4}[min(len(cultures), 3)] + int(rng.integers(0, 2))
            depart = rng.uniform(0, 6.28)
            for d in (58, 86, 112):
                for i in range(8):
                    if faits >= voulu:
                        break
                    q = c + vec(depart + i * math.pi / 4) * (d if v["emprise"] > 80 else d * 0.75)
                    long_, large = rng.uniform(46, 66), rng.uniform(32, 46)
                    if s._cultivable(q, angle, long_, large, raide + 0.05, route=8):
                        s._parcelle(plan, cultures[faits % len(cultures)], q, angle, long_, large)
                        s.reserver(q, min(long_, large) * 0.42)
                        faits += 1
        else:
            u, n = vec(angle), vec(angle + math.pi / 2)
            E = v["emprise"]
            larg, haut = (58, 40) if v["rang"] == "bourg" else (48, 34)
            rues = [resserre(r, 8) for r in plan["rues"]]
            arbre_r = cKDTree(np.concatenate(rues)) if rues else None
            for a in np.arange(-E - 130, E + 131, larg):
                for b in np.arange(-E - 130, E + 131, haut):
                    q = c + u * (a + (rng.integers(0, 2) * 8)) + n * b
                    d = arbre.query(q)[0]
                    if d < 27 or d > (140 if v["rang"] == "bourg" else 105) or rng.random() < 0.22:
                        continue
                    if arbre_r is not None and arbre_r.query(q)[0] < haut * 0.62:
                        continue
                    if not s._cultivable(q, angle, larg, haut, raide):
                        continue
                    culture = cultures[(int(a // (larg * 2)) * 3 + int(b // (haut * 2))) % len(cultures)]
                    s._parcelle(plan, culture, q, angle, larg - 3, haut - 3)
                    s.reserver(q, haut * 0.42)
        s.parcelles += [(v["id"], culture, np.array(coins)) for culture, coins in plan["parcelles"]]

    # ------------------------------------------------------------- sol
    def peindre(s, col):
        c = s.c
        H, W = col.shape[:2]
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        px = lambda p: ((p[0] - c.X0) / c.PAS, (p[1] - c.Y0) / c.PAS)
        zone = {v["id"]: v["zone"] for v in s.lieux}
        for x, y, r in s.cours:
            a, b = px((x - r, y - r)), px((x + r, y + r))
            d.ellipse([a[0], a[1], b[0], b[1]], fill=(188, 160, 120, 225))
        for k, (ident, culture, coins) in enumerate(s.parcelles):
            coul = CULTURES[culture]
            k_ = 0.92 + (graine("%s%d" % (ident, k)) % 17) / 100.0
            coul = tuple(int(min(255, v * k_)) for v in coul)
            d.polygon([px(q) for q in coins], fill=coul + (255,), outline=tuple(int(v * 0.62) for v in coul) + (255,))
            if culture in RAYURES:
                for t in (0.28, 0.55, 0.8):
                    d.line([px(coins[0] + (coins[3] - coins[0]) * t), px(coins[1] + (coins[2] - coins[1]) * t)],
                           fill=tuple(int(v * 0.78) for v in coul) + (255,))
            if culture in ("verger", "bananiers", "cimetière"):
                point = (238, 238, 230) if culture == "cimetière" else (52, 92, 40)
                for t in np.linspace(0.15, 0.85, 4):
                    for w in np.linspace(0.2, 0.8, 3):
                        a = coins[0] + (coins[1] - coins[0]) * t
                        b = coins[3] + (coins[2] - coins[3]) * t
                        d.point(px(a + (b - a) * w), fill=point + (255,))
        for ident, plan in s.plans.items():
            v = next(v for v in s.lieux if v["id"] == ident)
            if v["rang"] != "ferme" and plan["maisons"]:               # la terre battue autour des maisons
                for b in plan["maisons"] + [p[1:] for p in plan["publics"]]:
                    r = 9.0
                    a, q = px((b[1] - r, b[2] - r)), px((b[1] + r, b[2] + r))
                    d.ellipse([a[0], a[1], q[0], q[1]], fill=(186, 158, 118, 190))
            if v["forme"] in ("place", "cour", "cercle"):
                r = {"place": 46.0, "cour": 26.0, "cercle": 22.0}[v["forme"]]
                x, y = v["xy"]
                a, q = px((x - r, y - r)), px((x + r, y + r))
                d.ellipse([a[0], a[1], q[0], q[1]], fill=(200, 172, 130, 245))
            teinte = (208, 142, 96) if zone[ident] == 6 else (180, 150, 112)
            for rue in plan["rues"]:
                d.line([px(p) for p in rue], fill=teinte + (255,), width=1 if v["rang"] != "bourg" else 2, joint="curve")
        a = np.asarray(im).astype(np.float32)
        w = (a[..., 3:] / 255.0) * s.sec_g[..., None]
        return col + (a[..., :3] - col) * w

    # ------------------------------------------------------------- bâti et végétation
    def implanter(s, veg, bati, especes):
        rng = np.random.default_rng(graine("plantes des villages"))
        neuf = [tuple(b) for p in s.plans.values() for b in p["maisons"]]
        neuf += [tuple(b[1:]) for p in s.plans.values() for b in p["publics"]]
        p = veg[:, 1:3].astype(float)
        garde = np.ones(len(veg), bool)
        aquatiques = np.isin(veg[:, 0].astype(int), [especes[k] for k in ("nenuphar", "roseau")])
        # rien sur les maisons, les cours, les champs, les rues ; la forêt s'éclaircit autour des lieux habités
        garde &= cKDTree(np.array([(b[1], b[2]) for b in neuf])).query(p)[0] > 11
        for x, y, r in s.cours:
            garde &= np.hypot(p[:, 0] - x, p[:, 1] - y) > r
        for _, _, coins in s.parcelles:
            u, n = coins[1] - coins[0], coins[3] - coins[0]
            lu, ln = np.linalg.norm(u), np.linalg.norm(n)
            q = p - coins[0]
            a, b = q @ (u / lu), q @ (n / ln)
            garde &= ~((a > -2) & (a < lu + 2) & (b > -2) & (b < ln + 2))
        if s.rues:
            garde &= cKDTree(np.concatenate([resserre(r, 3) for r in s.rues])).query(p)[0] > 6
        for v in s.lieux:
            if v["rang"] != "ferme" and v["forme"] != "eau":
                d = np.hypot(p[:, 0] - v["xy"][0], p[:, 1] - v["xy"][1])
                garde &= (d > v["emprise"] * 0.8) | (rng.random(len(veg)) < 0.4)
        veg = veg[garde | aquatiques]

        ajout = []

        def planter(espece, x, y, ech):
            if s.sec((x, y)) and s.routes.query((x, y))[0] > 9 and s.rail.query((x, y))[0] > 12:
                ajout.append((especes[espece], x, y, s.sol((x, y)), ech, rng.uniform(0, 6.283)))

        for espece, x, y, ech in s.arbres:
            planter(espece, x, y, ech)
        ombre = {4: "erable", 8: "pin_haut", 3: "epicea", 2: "epicea", 10: "cypres", 11: "saule", 12: "chene_vert",
                 15: "palmette", 6: "genevrier", 7: "saule"}
        for v in s.lieux:
            plan = s.plans[v["id"]]
            for culture, coins in plan["parcelles"]:
                if culture not in ("verger", "bananiers"):
                    continue
                coins = np.array(coins)
                for t in np.linspace(0.12, 0.88, 4):
                    for w in np.linspace(0.18, 0.82, 3):
                        a = coins[0] + (coins[1] - coins[0]) * t
                        b = coins[3] + (coins[2] - coins[3]) * t
                        q = a + (b - a) * w
                        planter("bananier" if culture == "bananiers" else "chene", q[0], q[1], 0.5 if culture == "bananiers" else 0.24)
            maisons = plan["maisons"]
            pas_ = 1 if v["rang"] == "ferme" else 3
            for k, b in enumerate(maisons[::pas_]):
                for _ in range(3 if v["rang"] == "ferme" else 1):
                    a = rng.uniform(0, 6.283)
                    q = (b[1] + math.cos(a) * rng.uniform(13, 19), b[2] + math.sin(a) * rng.uniform(13, 19))
                    if all(math.hypot(q[0] - m[1], q[1] - m[2]) > 9 for m in maisons):
                        planter(ombre.get(v["zone"], "chene"), q[0], q[1], rng.uniform(0.4, 0.62))
        veg = np.concatenate([veg, np.array(ajout, np.float32)]).astype(np.float32)
        return veg, bati + neuf

    def export(s):
        r1 = lambda b: [int(b[0])] + [round(float(x), 2) for x in b[1:]]
        return {k: {"deja": p["deja"], "manque": p.get("manque", 0), "maisons": [r1(b) for b in p["maisons"]],
                    "publics": [[b[0]] + r1(b[1:]) for b in p["publics"]],
                    "rues": [np.round(r, 1).tolist() for r in p["rues"]], "parcelles": p["parcelles"]}
                for k, p in s.plans.items()}
