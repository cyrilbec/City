"""La route du fleuve sur la grande carte : ce que fleuve_plan.py lit de out/carte/ (voir docs/FLEUVE.md et docs/STRUCTURE.md, « Raccords »).

    calculer(dossier)      (Python ordinaire, scipy) : out/carte/monde.npz et monde.json -> dossier/calage.npz
    Calage(dossier)        (numpy seul : sert aussi dans Blender) : lecture de calage.npz

Tout est rendu dans le repère du plan du quartier (mètres, y vers le fleuve). La carte validée fait foi : la rive est celle de son
Mississippi, le sol part de ses hauteurs (la même courbe cubique que tools/socle_export.py) ; le quartier s'y adapte."""
import json
import math
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]
CARTE = RACINE / "out" / "carte"

PLACE = dict(x=-2200.0, y=-3883.0, cap=180.0)     # origine du plan et cap, sur la carte (si la fiche de zone n'en dit rien)
EMPRISE = (-1300.0, -520.0, 1300.0, 760.0)
PAS = 2.0
GX0, GX1, GY0, GY1 = -1700.0, 1700.0, -1100.0, 1100.0      # grille échantillonnée : l'emprise et sa marge

ECART_ROUTE = 102.0                               # de la route à la rive, comme dans le plan d'origine (digue à 40, puis 62)
COUDE = (760.0, 1190.0)                           # à l'est, la route quitte le fleuve pour contourner la lagune de la carte
Y_FIN = -192.0                                    # et arrive sur le carrefour de sentiers de la carte
X_FIN = 1150.0                                    # bout est de la route (l'ouest va jusqu'au bord de l'emprise)
# bretelle vers la route de la carte : le long du chemin de ferme, puis du chemin et des sentiers déjà tracés (plan du quartier)
BRETELLE = [(204.0, -120.0), (204.0, -250.0), (202.0, -340.0), (190.0, -415.0), (166.0, -472.0), (151.0, -510.0), (148.0, -545.0)]
BRETELLE_SUITE = [(148.0, -640.0), (148.0, -720.0), (148.0, -795.0)]      # hors de l'emprise : à tracer par la carte


def lisse(a, b, v):
    t = np.clip((v - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def place():
    """Origine et cap du plan sur la carte : la fiche de zone si elle en a une, sinon PLACE."""
    try:
        from commun import donnees
        p = donnees.places().get("fleuve")
    except ImportError:
        p = None
    if not p:
        return dict(PLACE)
    cfg = donnees.socle()["vieux_carre"]
    cx, cy, ang = json.loads((CARTE / "monde.json").read_text(encoding="utf-8"))["ville"]["cathedrale"]
    t = ang - cfg["cap_cathedrale_ville_rad"]
    du, dw = p["u"] - cfg["cathedrale_ville"][0], p["v"] - cfg["cathedrale_ville"][1]
    # au centimètre : la fiche est arrondie dans un autre repère, et un demi-millimètre suffit à faire basculer des points de rive
    return dict(x=round(cx + math.cos(t) * du - math.sin(t) * dw, 2), y=round(cy + math.sin(t) * du + math.cos(t) * dw, 2),
                cap=round(p["cap"] + math.degrees(t), 4))


def vers_carte(P, x, y):
    c, s = math.cos(math.radians(P["cap"])), math.sin(math.radians(P["cap"]))
    return P["x"] + c * np.asarray(x, float) - s * np.asarray(y, float), P["y"] + s * np.asarray(x, float) + c * np.asarray(y, float)


def vers_plan(P, cx, cy):
    c, s = math.cos(math.radians(P["cap"])), math.sin(math.radians(P["cap"]))
    dx, dy = np.asarray(cx, float) - P["x"], np.asarray(cy, float) - P["y"]
    return c * dx + s * dy, -s * dx + c * dy


def courbe(pts, pas=2.0):
    """Courbe de Catmull-Rom par les points, rééchantillonnée tous les `pas` mètres."""
    P = np.asarray(pts, float)
    P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    res = [P[1]]
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1], P[i], P[i + 1], P[i + 2]
        for t in np.linspace(0, 1, 40)[1:]:
            res.append(.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t ** 3))
    res = np.array(res)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(res, axis=0).T))]
    u = np.linspace(0, s[-1], int(round(s[-1] / pas)) + 1)
    return np.c_[np.interp(u, s, res[:, 0]), np.interp(u, s, res[:, 1])]


def calculer(dossier):
    """Échantillonne la carte autour du quartier et en tire la rive, la route, la digue et la bretelle."""
    from scipy import ndimage as ndi

    M = json.loads((CARTE / "monde.json").read_text(encoding="utf-8"))
    G = np.load(CARTE / "monde.npz")
    P = place()
    X0c, Y0c = M["boite"][:2]
    pas_c = M["pas"]
    xs = np.arange(GX0, GX1 + PAS, PAS)
    ys = np.arange(GY0, GY1 + PAS, PAS)
    X, Y = np.meshgrid(xs, ys)
    cx, cy = vers_carte(P, X, Y)
    i, j = ((cy - Y0c) / pas_c).ravel(), ((cx - X0c) / pas_c).ravel()

    def lit(champ, ordre):
        return ndi.map_coordinates(champ, [i, j], order=ordre, mode="nearest", prefilter=False).reshape(X.shape)

    # même terrain que tools/socle_export.py : courbe cubique, lit sous l'eau, berge au-dessus
    spline = ndi.spline_filter(G["h"].astype(np.float64), order=3, mode="nearest").astype(np.float32)
    mouille = ~np.isnan(G["eau"])
    d, (ni, nj) = ndi.distance_transform_edt(~mouille, return_indices=True)
    niveau = np.nan_to_num(G["eau"])[ni, nj].astype(np.float32)
    d_eau = (d * pas_c).astype(np.float32)
    C = lit(spline, 3)
    m = lit(mouille.astype(np.float32), 1)
    niv, de = lit(niveau, 1), lit(d_eau, 1)
    C = np.where(m > .5, np.minimum(C, niv - .25), C)
    C = np.where((m <= .5) & (de < 12), np.maximum(C, niv + .12), C)
    genre = G["genre"][np.clip(np.rint(i).astype(int), 0, mouille.shape[0] - 1), np.clip(np.rint(j).astype(int), 0, mouille.shape[1] - 1)].reshape(X.shape)

    # la rive : première eau du Mississippi (genre 2) en venant des terres, colonne par colonne ; l'autre rive : le premier sec au-delà
    fleuve = (m > .5) & (genre == 2)
    i0 = int((-250 - GY0) / PAS)
    r0 = i0 + np.argmax(fleuve[i0:], axis=0)
    a, b = m[r0 - 1, np.arange(len(xs))], m[r0, np.arange(len(xs))]
    rive_c = ys[r0 - 1] + PAS * np.clip((.5 - a) / np.maximum(b - a, 1e-6), 0, 1)          # au mètre près : le contour, pas la maille
    sud = np.zeros(len(xs))
    for k in range(len(xs)):
        sec = np.nonzero((m[r0[k] + 100:, k] <= .5))[0]
        sud[k] = ys[r0[k] + 100 + sec[0]] if len(sec) else GY1
    g1 = lambda v, s: ndi.gaussian_filter1d(v, s / PAS, mode="nearest")
    # la carte a des marches dans sa rive (le masque des chenaux du delta de carte_monde.py s'arrête net à x = -2900 : +60 m de large d'un
    # coup, vers x = 700 du plan) : là, le quartier suit la rive adoucie sur une centaine de mètres
    rive_l = g1(rive_c, 45.0)
    marche = (np.abs(rive_c - rive_l) > 7.0) & (np.abs(xs) < 1150) & (xs < 940)
    poids = np.clip(g1(ndi.maximum_filter1d(marche.astype(float), int(90 / PAS)), 25.0), 0, 1)
    rive_c = rive_c * (1 - poids) + rive_l * poids
    rive = g1(rive_c, 10.0)
    fil = g1(rive_c, 85.0) - ECART_ROUTE                                        # la route d'après la rive, adoucie
    s = lisse(*COUDE, xs)
    route = g1(fil * (1 - s) + Y_FIN * s, 14.0)
    brut = lambda px, py: ndi.map_coordinates(C, [(np.asarray(py) - GY0) / PAS, (np.asarray(px) - GX0) / PAS], order=1, mode="nearest")
    zr = g1(brut(xs, route), 30.0)                                              # profil en long de la route, et pied de la digue
    k_route = np.sqrt(1 + np.gradient(route, PAS) ** 2)
    zd = g1(brut(xs, route + 40.0 * k_route), 30.0)

    def profil(pts):
        q = courbe(pts, PAS)
        return q, g1(brut(q[:, 0], q[:, 1]), 25.0)

    depart = (204.0, float(np.interp(204.0, xs, route)))
    q, z = profil([depart] + BRETELLE + BRETELLE_SUITE)
    z += (np.interp(204.0, xs, zr) - z[0]) * lisse(60, 0, np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))])        # à niveau au départ

    # la maille de 6,4 m fait des berges en escalier : contour de l'eau et terrain des rives adoucis (8 m), pour le quartier seulement
    Ml = ndi.gaussian_filter(m.astype(np.float32), 8.0 / PAS)
    w = lisse(48.0, 24.0, de)
    Cl = C * (1 - w) + w * ndi.gaussian_filter(C.astype(np.float32), 7.0 / PAS)
    # aux marches : contour de l'eau et terrain refaits d'après la rive adoucie (terre en deçà, lit qui descend au-delà)
    ecart = Y - rive_l[None, :]
    wm = poids[None, :] * lisse(150.0, 100.0, np.abs(ecart))
    Ml = Ml * (1 - wm) + wm * np.clip(.5 + ecart / 14.0, 0, 1)
    berge = np.where(ecart < 0, np.maximum(Cl, .1 + .5 * np.clip(-ecart / 20.0, 0, 1)), np.minimum(Cl, -.4 - 3.2 * np.clip(ecart / 30.0, 0, 1)))
    Cl = Cl * (1 - wm) + wm * berge

    # le chemin de la carte qui longe la rive d'en face à l'intérieur de l'emprise : le quartier le reprend (la carte s'efface sous lui)
    nord = np.zeros((0, 2))
    for r in M.get("reseau", []):
        A = np.asarray([p[:2] for p in r["pts"]], float)
        x, y = vers_plan(P, A[:, 0], A[:, 1])
        ici = np.nonzero((x > EMPRISE[0]) & (x < EMPRISE[2]) & (y > 500) & (y < EMPRISE[3]))[0]
        if r.get("rang") == "chemin" and len(ici) > 4:
            a_, b_ = max(ici[0] - 1, 0), min(ici[-1] + 2, len(x))
            nord = np.c_[x[a_:b_], y[a_:b_]]
    Path(dossier).mkdir(parents=True, exist_ok=True)
    np.savez_compressed(Path(dossier) / "calage.npz", Cl=Cl.astype(np.float32), Ml=Ml.astype(np.float32), C=C.astype(np.float32), M=m.astype(np.float32), d_eau=de.astype(np.float32), xs=xs, rive=rive, rive_carte=rive_c,
                        rive_sud=g1(sud, 12.0), route=route, zr=zr, zd=zd, bretelle=np.c_[q, z], nord=nord, place=np.array([P["x"], P["y"], P["cap"]]))


class Calage:
    def __init__(s, dossier):
        f = Path(dossier) / "calage.npz"
        if not f.exists():
            raise SystemExit(f"{f} absent : lancer d'abord python tools/fleuve_plan.py --sortie {dossier}")
        z = np.load(f)
        for k in z.files:
            setattr(s, k, z[k])

    def _grille(s, A, X, Y):
        X, Y = np.broadcast_arrays(np.asarray(X, float), np.asarray(Y, float))
        u, v = np.clip((X - GX0) / PAS, 0, A.shape[1] - 1.001), np.clip((Y - GY0) / PAS, 0, A.shape[0] - 1.001)
        j, i = u.astype(int), v.astype(int)
        fu, fv = u - j, v - i
        return (A[i, j] * (1 - fu) + A[i, j + 1] * fu) * (1 - fv) + (A[i + 1, j] * (1 - fu) + A[i + 1, j + 1] * fu) * fv

    def sol(s, X, Y):
        """Terrain de la carte (mètres), eau comprise."""
        return s._grille(s.C, X, Y)

    def adouci(s, X, Y):
        """Terrain de la carte aux berges adoucies : la base du quartier."""
        return s._grille(s.Cl, X, Y)

    def mouille(s, X, Y):
        """Part d'eau (0 à 1), contour adouci."""
        return s._grille(s.Ml, X, Y)

    def pres_eau(s, X, Y):
        return s._grille(s.d_eau, X, Y)

    def ligne(s, nom, x):
        return np.interp(x, s.xs, getattr(s, nom))

    def biais(s, x):
        """Longueur d'un pas en y qui vaut un mètre en travers de la route."""
        return np.sqrt(1 + (s.ligne("route", np.asarray(x, float) + 2.0) - s.ligne("route", np.asarray(x, float) - 2.0)) ** 2 / 16.0)
