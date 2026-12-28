"""La voie du chemin de fer de montagne : données de la voie, tirées du tracé (monde.json + monde.npz), sans Blender.

    python tools/socle_voie.py [--carte out/relief/p23] [--sortie out/voie] [--blocs X1,Y2] [--diagnostic]

Sorties : <sortie>/blocs/<bloc>/voie.npz (même découpage de 500 m que carte_blocs), <sortie>/manifeste.json,
et avec --diagnostic <sortie>/trace_a_corriger.md. Les maillages sont faits ensuite par tools/voie_maillages.py (Blender).

Pour le terrain (branchement dans socle_export, voir <sortie>/branchement.md) :
    v = socle_voie.charger(carte)
    h = v.modeler(X, Y, h)          # replat sous la voie « au sol », tranchées et couverture des bouches de tunnel, replats des gares
    trou = v.trou(X, Y, h)          # cases (n-1, m-1) à retirer aux bouches de tunnel : le portail en maçonnerie les cache

Tout est calculé à partir de la position seule : deux blocs voisins ont le même bord, même entrée = mêmes octets.
"""
import hashlib
import io
import json
import math
import sys
import zipfile
from pathlib import Path

import numpy as np
try:                                    # le Python de Blender n'a pas scipy : il ne fait que lire les voie.npz
    from scipy import ndimage as ndi
    from scipy.spatial import cKDTree
except ImportError:
    ndi = cKDTree = None

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
try:                                    # idem : carte_blocs veut Pillow, absent de Blender
    import carte_blocs  # noqa: E402
except ImportError:
    carte_blocs = None
from carte_bruit import fbm, lisse  # noqa: E402
import relief_fin  # noqa: E402

FICHE = json.loads((RACINE / "monde" / "commun" / "voie.json").read_text(encoding="utf-8"))
SOCLE = json.loads((RACINE / "monde" / "commun" / "socle.json").read_text(encoding="utf-8"))
ECART = FICHE["ecartement_m"]
RAIL_H = FICHE["rail_dessus_m"]
GAB_L, GAB_H = FICHE["gabarit"]["largeur_m"], FICHE["gabarit"]["hauteur_m"]
TUN_L, TUN_H = FICHE["tunnel"]["largeur_m"], FICHE["tunnel"]["hauteur_m"]
PAS_TRAVERSE = FICHE["traverses_pas_m"]
PENTE_CREM = FICHE["cremaillere"]["pente_min"]
RAYON_MIN = FICHE["rayon_min_m"]
PENTE_MAX = FICHE.get("pente_max", 0.16)

SOL, VIADUC, TUNNEL = 0, 1, 2
NOMS = ("sol", "viaduc", "tunnel")
# bouches de tunnel : u = mètres depuis la face du portail, vers l'intérieur
U_MARCHE = 3.0          # le terrain passe de la tranchée à la colline à u = 3 : la marche est cachée dans le massif du portail
L_MASSIF = 6.2          # profondeur du massif en maçonnerie
COUVERT = 6.6           # terrain au-dessus d'un tunnel : au moins cela au-dessus de la plate-forme (voûte 5,4 + pierre)
TALUS = 2.0             # pente des parois de la tranchée devant un portail (rocher taillé)
ENTAILLE = 9.3          # hauteur maximale du terrain au-dessus de la plate-forme juste derrière une bouche
FOND = 3.2              # demi-largeur du vide devant la face
RETRAIT = 1.5           # la paroi de la tranchée commence ce retrait derrière le parement des murs en aile (maille de 2 m)
L_CULEE = 4.0
L_MODULE = 1.2
LONG_VILLE, PROF_VILLE = 72.0, 31.0          # gare de ville : longueur du quai, profondeur du replat (le Vieux Carré commence à 36 m de la voie)
PAS_TOUR = 10.0         # écart des deux palées d'une tour du grand viaduc          # module de crémaillère (instancié)


def case_de(x, y):
    c, lig = carte_blocs.case(x, y)
    return carte_blocs.nom_bloc(c, lig)


def graine(*v):
    return int.from_bytes(hashlib.sha1("|".join(map(str, v)).encode()).digest()[:4], "little")


# ------------------------------------------------------------------ le monde (lecture seule)
class Monde:
    def __init__(self, carte):
        carte = Path(carte)
        self.carte = carte
        self.m = json.loads((carte / "monde.json").read_text(encoding="utf-8"))
        z = np.load(carte / "monde.npz")
        self.h, self.eau = z["h"], z["eau"]
        self.fin = z["fin"].astype(np.float32) / 255 if "fin" in z.files else None
        self.bati = z["bati"].astype(np.float64)
        self.X0, self.Y0 = self.m["boite"][:2]
        self.PAS = self.m["pas"]
        mouille = ~np.isnan(self.eau)
        self._mouille = mouille.astype(np.float32)
        d, (ni, nj) = ndi.distance_transform_edt(~mouille, return_indices=True)
        self._niveau = np.nan_to_num(self.eau)[ni, nj].astype(np.float32)
        d_eau = (d * self.PAS).astype(np.float32)
        d_terre = (ndi.distance_transform_edt(mouille) * self.PAS).astype(np.float32)
        self._d_eau = d_eau
        self._rive = np.where(mouille, self.PAS / 2 - d_terre, d_eau - self.PAS / 2).astype(np.float32)
        self._spline = ndi.spline_filter(self.h.astype(np.float64), order=3, mode="nearest").astype(np.float32)
        gy, gx = np.gradient(self.h, self.PAS)
        self._pente = np.hypot(gx, gy).astype(np.float32)

    def _lit(self, champ, x, y, ordre=1):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        v = ndi.map_coordinates(champ, [np.ravel((y - self.Y0) / self.PAS), np.ravel((x - self.X0) / self.PAS)],
                                order=ordre, mode="nearest", prefilter=False)
        return v.reshape(x.shape)

    def mouille(self, x, y):
        return self._lit(self._mouille, x, y) > 0.5

    def niveau(self, x, y):
        return self._lit(self._niveau, x, y)

    def brut(self, x, y):
        """Comme Socle.brut (tools/socle_export.py) : relief de la carte lissé, berges en pente."""
        h, r = self._lit(self._spline, x, y, 3), np.abs(self._lit(self._rive, x, y))
        droit = np.clip((26.0 - r) / 10.0, 0, 1)
        h = h + (self._lit(self.h, x, y) - h) * droit
        if self.fin is not None:
            h = h + relief_fin.ajout(x, y, h, self._lit(self.fin, x, y), self._lit(self._pente, x, y))
        niv, k = self._lit(self._niveau, x, y), np.clip(r / 9.0, 0, 1)
        return niv + (h - niv) * np.where(r < 9.0, k * k * (3 - 2 * k), 1.0)

    def naturel(self, x, y):
        """Terrain tel que socle_export le fabrique avant les ouvrages : brut + détail fin, lit sous l'eau, berge au-dessus."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        h = self.brut(x, y).astype(np.float64)
        mouille = self.mouille(x, y)
        a = SOCLE["terrain"]["detail_amplitude_m"]
        bruit = fbm(x.astype(np.float32), y.astype(np.float32), 17.0, 3, 0.55, 901)
        h = h + (~mouille) * bruit * (a["plat"] + (a["pente"] - a["plat"]) * lisse(0.3, 1.1, self._lit(self._pente, x, y)))
        niv = self.niveau(x, y)
        h = np.where(mouille, np.minimum(h, niv - 0.25), h)
        return np.where(~mouille & (self._lit(self._d_eau, x, y) < 12), np.maximum(h, niv + 0.12), h)


# ------------------------------------------------------------------ les lignes
def _abscisse(p):
    return np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(p[:, 0]), np.diff(p[:, 1])))])


def lisser(points, pas=1.0, ecart=0.3):
    """Points resserrés tous les « pas » mètres, courbes lissées en plan sans s'écarter de plus de « ecart » du tracé."""
    p = np.asarray(points, float)
    garde = np.concatenate([[True], np.hypot(*np.diff(p[:, :2], axis=0).T) > 1e-3])
    p = p[garde]
    s = _abscisse(p)
    n = max(2, int(round(s[-1] / pas)) + 1)
    t = np.linspace(0, s[-1], n)
    q = np.column_stack([np.interp(t, s, p[:, k]) for k in range(3)])
    ferme = np.hypot(*(p[0, :2] - p[-1, :2])) < 0.5
    mode = "wrap" if ferme else "nearest"

    def filtre(v, sig):
        if ferme:
            w = ndi.gaussian_filter1d(v[:-1], sig, axis=0, mode=mode)
            return np.vstack([w, w[:1]])
        w = ndi.gaussian_filter1d(v, sig, axis=0, mode=mode)
        k = np.clip(np.minimum(np.arange(len(v)), np.arange(len(v))[::-1]) / 12.0, 0, 1)[:, None]        # bouts fixes
        return v + (w - v) * k

    ref = q[:, :2].copy()
    r = q[:, :2].copy()
    for sig in (5.0, 4.0, 3.0, 2.0, 1.5):
        r = filtre(r, sig)
        dr = r - ref
        nrm = np.maximum(np.hypot(*dr.T), 1e-9)
        r = ref + dr * np.minimum(1.0, (ecart * 0.92) / nrm)[:, None]
    q[:, :2] = r
    z = filtre(q[:, 2:3], 3.0)[:, 0]
    q[:, 2] += np.clip(z - q[:, 2], -0.05, 0.05)
    return q, ferme


class Ligne:
    def __init__(self, k, points, montagne):
        self.k, self.montagne = k, montagne
        self.p, self.ferme = lisser(points)
        self.s = _abscisse(self.p)
        self.L = float(self.s[-1])
        d = np.gradient(self.p[:, :2], axis=0)
        if self.ferme:
            d[0] = d[-1] = (self.p[1, :2] - self.p[-2, :2]) / 2
        d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
        self.t = d
        self.arbre = cKDTree(self.p[:, :2])
        self.pentes()

    def pentes(self):
        """Pente lissée et crémaillère, d'après les z courants."""
        montagne = self.montagne
        g = np.gradient(self.p[:, 2], self.s)
        self.pente = ndi.uniform_filter1d(g, 7, mode="nearest")
        cr = np.zeros(len(self.p), bool)
        if montagne:
            cr = np.abs(ndi.uniform_filter1d(g, 11, mode="nearest")) > PENTE_CREM
            cr = ndi.binary_closing(cr, iterations=14)
            cr = ndi.binary_opening(cr, iterations=7)
        self.crem = cr

    def en(self, s):
        """Position (x, y, z) et tangente en plan à l'abscisse s (nombres ou tableaux)."""
        s = np.mod(s, self.L) if self.ferme else np.clip(s, 0, self.L)
        pos = np.stack([np.interp(s, self.s, self.p[:, k]) for k in range(3)], -1)
        t = np.stack([np.interp(s, self.s, self.t[:, k]) for k in range(2)], -1)
        t = t / np.maximum(np.linalg.norm(t, axis=-1), 1e-9)[..., None]
        return pos, t

    def decale(self, s, d):
        """Point à d mètres à gauche de la voie."""
        pos, t = self.en(s)
        d = np.asarray(d, float)
        return np.stack([pos[..., 0] - t[..., 1] * d, pos[..., 1] + t[..., 0] * d], -1)

    def projeter(self, xy):
        """(abscisse, distance latérale signée, indice) du point de la ligne le plus proche."""
        xy = np.atleast_2d(np.asarray(xy, float))
        _, i = self.arbre.query(xy)
        dp = xy - self.p[i, :2]
        along = np.sum(dp * self.t[i], axis=1)
        lat = -dp[:, 0] * self.t[i, 1] + dp[:, 1] * self.t[i, 0]
        return self.s[i] + along, lat, i


def plages(masque):
    """[(premier, dernier)] des suites de vrais."""
    m = np.concatenate([[False], np.asarray(masque, bool), [False]])
    d = np.flatnonzero(m[1:] != m[:-1])
    return [(int(a), int(b - 1)) for a, b in zip(d[::2], d[1::2])]


# ------------------------------------------------------------------ la voie
class Voie:
    def __init__(self, carte):
        self.monde = Monde(carte)
        m = self.monde.m
        trains = {t["rail"]: t for t in m.get("trains", [])}
        self.lignes = [Ligne(k, l, k in trains) for k, l in enumerate(m["rail"]) if len(l) > 1]
        self.trains = trains
        self.journal = {"portails": [], "viaducs": [], "gares": [], "problemes": [], "paliers": [], "decales": [], "raccords": []}
        self._raccords()
        self._autres_voies()
        self._tunnels()
        self._viaducs()
        self._arbres_terrain(gares=False)
        self._gares()
        self._arbres_terrain(gares=True)
        self._portails()
        self._piles()
        self._bords()

    def _raccords(self):
        """Marches de hauteur là où deux voies se rejoignent : boucle mal fermée, bout d'embranchement sur une autre ligne."""
        for l in self.lignes:
            if l.ferme:
                delta = float(l.p[-1, 2] - l.p[0, 2])
                if abs(delta) > 0.03:
                    d = max(120.0, abs(delta) * 100)
                    l.p[:, 2] += delta / 2 * (np.clip(1 - l.s / d, 0, 1) - np.clip(1 - (l.L - l.s) / d, 0, 1))
                    self.journal["raccords"].append((l.k, "boucle mal fermée", float(l.p[0, 0]), float(l.p[0, 1]), delta, d))
                    l.pentes()
        for l in self.lignes:
            if l.ferme:
                continue
            for bout in (0, 1):
                idx = np.arange(len(l.p))[::-1] if bout else np.arange(len(l.p))
                autres = [o for o in self.lignes if o is not l and o.arbre.query(l.p[idx[0], :2])[0] < 6.0]
                if not autres:
                    continue
                o = autres[0]
                dist, j = o.arbre.query(l.p[idx, :2])
                n = int(np.argmax(dist > 5.0)) if np.any(dist > 5.0) else len(idx)
                ici, ensuite = idx[:n], idx[n:]
                if not len(ici) or not len(ensuite):
                    continue
                cible = o.p[j[:n], 2]
                ecart = cible - l.p[ici, 2]
                reste, d = float(ecart[-1]), max(60.0, abs(float(ecart[-1])) * 80)
                l.p[ici, 2] = cible
                l.p[ensuite, 2] += reste * np.clip(1 - np.abs(l.s[ensuite] - l.s[ici[-1]]) / d, 0, 1)
                self.journal["raccords"].append((l.k, "bout posé sur la ligne %d" % o.k, float(l.p[idx[0], 0]), float(l.p[idx[0], 1]),
                                                 float(ecart[np.argmax(np.abs(ecart))]), d))
                l.pentes()

    # ------------------------------------------------ voisinage : routes et chemins à ne pas occuper
    def _autres_voies(self):
        m = self.monde.m
        pts, demi = [], []
        for cle, d in (("routes", 4.5), ("rues", 2.6), ("chemins", 1.8), ("rues_villages", 2.6)):
            for l in m.get(cle, []):
                q = self._serre(np.asarray(l, float)[:, :2], 2.0)
                pts.append(q), demi.append(np.full(len(q), d))
        for c in m.get("reseau", []):
            q = self._serre(np.asarray(c["pts"], float)[:, :2], 2.0)
            pts.append(q), demi.append(np.full(len(q), {"chemin": 1.8, "sentier": 0.9}.get(c.get("rang"), 0.45)))
        self.routes = cKDTree(np.concatenate(pts)) if pts else None
        self.routes_demi = np.concatenate(demi) if pts else None

    @staticmethod
    def _serre(p, pas):
        s = _abscisse(p)
        if s[-1] <= 0:
            return p[:1]
        t = np.append(np.arange(0, s[-1], pas), s[-1])
        return np.column_stack([np.interp(t, s, p[:, k]) for k in (0, 1)])

    def sur_route(self, x, y, marge=0.0):
        if self.routes is None:
            return False
        for i in self.routes.query_ball_point((x, y), 6.0 + marge):
            if np.hypot(*(self.routes.data[i] - (x, y))) < self.routes_demi[i] + marge:
                return True
        return False

    # ------------------------------------------------ tunnels : la face des portails, là où le terrain couvre assez
    def _tunnels(self):
        self.tunnels = []
        noms = self.monde.m.get("tunnels", [])
        mont = [l for l in self.lignes if l.montagne]
        for num, t in enumerate(noms, 1):
            P = np.asarray(t["pts"], float)
            l = min(mont, key=lambda l: l.arbre.query(P[:, :2])[0].mean())
            s, _, _ = l.projeter(P[[0, -1], :2])
            a, b = sorted(float(v) for v in s)
            bouts = []
            for s_end, sens in ((a, 1), (b, -1)):
                u = np.arange(-20.0, 30.0, 0.25)
                sc = s_end + sens * u
                pos, _ = l.en(sc)
                couv = []
                for d in (-3.0, 0.0, 3.0):
                    q = l.decale(sc, d)
                    couv.append(self.monde.naturel(q[:, 0], q[:, 1]) - pos[:, 2])
                couv = np.array(couv)
                ok = (couv[1] >= 5.8) & (couv.min(axis=0) >= 4.2)
                k = int(np.argmax(ok)) if ok.any() else int(np.argmin(np.abs(u)))
                bouts.append(float(s_end + sens * u[k]))
            self.tunnels.append({"num": num, "nom": t.get("nom", "tunnel %d" % num), "ligne": l.k, "s0": bouts[0], "s1": bouts[1]})

    def ligne(self, k):
        return next(l for l in self.lignes if l.k == k)

    # ------------------------------------------------ viaducs et ponts
    def _viaducs(self):
        m = self.monde.m
        brutes = {l.k: [] for l in self.lignes}
        for p in m.get("ponts", []):
            if p.get("genre") != "rail":
                continue
            P = np.asarray(p["pts"], float)
            l = min(self.lignes, key=lambda l: l.arbre.query(P[:, :2])[0].mean())
            s, _, _ = l.projeter(P[:, :2])
            brutes[l.k].append((float(s.min()), float(s.max()), bool(p.get("viaduc"))))
        self.viaducs = []
        for l in self.lignes:
            pos = l.p
            sol = np.min([self.monde.naturel(*l.decale(l.s, d).T) for d in (-1.2, 0.0, 1.2)], axis=0)
            mouille = self.monde.mouille(pos[:, 0], pos[:, 1])
            haut = pos[:, 2] - sol
            vide = (haut >= 1.5) | (mouille & (haut >= -3.0))
            autour = np.zeros(len(pos), bool)
            for a, b, _ in brutes[l.k]:
                autour |= (l.s >= a - 18) & (l.s <= b + 18)
            masque = ndi.binary_closing(vide & autour, iterations=4)
            for i0, i1 in plages(masque):
                a, b = float(l.s[i0]), float(l.s[i1])
                if not any(a <= bb and b >= aa for aa, bb, _ in brutes[l.k]):
                    continue
                if b - a < 7 and haut[i0:i1 + 1].max() < 3.5:
                    continue
                if b - a < 2 * L_CULEE + 1:
                    mid = (a + b) / 2
                    a, b = mid - L_CULEE - 0.5, mid + L_CULEE + 0.5
                for t in self.tunnels:                       # un viaduc ne mord pas sur un tunnel
                    if t["ligne"] == l.k:
                        if a < t["s1"] <= b:
                            a = t["s1"] + 0.3
                        if a <= t["s0"] < b:
                            b = t["s0"] - 0.3
                h = float(haut[i0:i1 + 1].max())
                eau = bool(mouille[i0:i1 + 1].any())
                genre = "metal" if h > 27 else "bois" if h > 15 else "pierre"       # bas : maçonnerie
                if h > 38 and b - a > 300:
                    genre = "grand"                          # le grand viaduc d'acier sur tours, pièce maîtresse de la ligne
                if eau and h <= 11:
                    genre = "pont"
                noye = float(np.min((pos[:, 2] - self.monde.niveau(pos[:, 0], pos[:, 1]))[i0:i1 + 1][mouille[i0:i1 + 1]])) if eau else None
                self.viaducs.append({"ligne": l.k, "s0": round(a, 2), "s1": round(b, 2), "genre": genre, "haut": round(h, 1), "eau": eau, "sur_eau_m": noye})

    def types(self, l):
        """Type de chaque point resserré de la ligne : SOL, VIADUC ou TUNNEL."""
        t = np.zeros(len(l.p), np.int8)
        for v in self.viaducs:
            if v["ligne"] == l.k:
                t[(l.s >= v["s0"]) & (l.s <= v["s1"])] = VIADUC
        for v in self.tunnels:
            if v["ligne"] == l.k:
                t[(l.s >= v["s0"]) & (l.s <= v["s1"])] = TUNNEL
        return t

    def troncons(self):
        res = []
        for l in self.lignes:
            t = self.types(l)
            i = 0
            coupes = list(np.flatnonzero(np.diff(t)) + 1) + [len(t)]
            for j in coupes:
                res.append({"ligne": l.k, "type": NOMS[t[i]], "s0": float(l.s[i]), "s1": float(l.s[min(j, len(t) - 1)]),
                            "pts": l.p[i:min(j + 1, len(t))]})
                i = j
        return res

    def lignes_sol(self):
        """Les parties de la voie qui aplanissent le terrain : « sol » seulement."""
        return [tr["pts"] for tr in self.troncons() if tr["type"] == "sol" and len(tr["pts"]) > 1]

    # ------------------------------------------------ terrain
    def _arbres_terrain(self, gares):
        pts, z = [], []
        for l in self.lignes:
            sel = self.types(l) == SOL
            pts.append(l.p[sel, :2]), z.append(l.p[sel, 2])
        self.arbre_sol, self.z_sol = cKDTree(np.concatenate(pts)), np.concatenate(z)
        A = []                                    # x, y, tx, ty, z, u (depuis la face la plus proche, vers l'intérieur)
        for t in self.tunnels:
            l = self.ligne(t["ligne"])
            sel = (l.s >= t["s0"] - 16) & (l.s <= t["s1"] + 16)
            s = l.s[sel]
            a, b = s - t["s0"], t["s1"] - s
            sens = np.where(a <= b, 1.0, -1.0)                  # sens : vers l'intérieur
            A.append(np.column_stack([l.p[sel, :2], l.t[sel] * sens[:, None], l.p[sel, 2], np.minimum(a, b)]))
        V = [l.p[self.types(l) == VIADUC] for l in self.lignes]
        V = np.concatenate(V) if V else np.zeros((0, 3))
        self.arbre_via, self.z_via = (cKDTree(V[:, :2]), V[:, 2]) if len(V) else (None, None)
        self.pts_tun = np.concatenate(A) if A else np.zeros((0, 6))
        self.arbre_tun = cKDTree(self.pts_tun[:, :2]) if len(self.pts_tun) else None
        self.modele_gares = self.gares if gares else []

    def _local_tunnel(self, x, y, rayon=14.0):
        """(indices des points proches d'un tunnel, u, écart latéral, z de la plate-forme)."""
        pts = np.column_stack([np.ravel(x), np.ravel(y)])
        d, i = self.arbre_tun.query(pts, distance_upper_bound=rayon)
        k = np.flatnonzero(np.isfinite(d))
        P = self.pts_tun[i[k]]
        dp = pts[k] - P[:, :2]
        u = P[:, 5] + dp[:, 0] * P[:, 2] + dp[:, 1] * P[:, 3]
        lat = -dp[:, 0] * P[:, 3] + dp[:, 1] * P[:, 2]
        return k, u, lat, P[:, 4]

    def modeler(self, x, y, h):
        """Terrain retouché pour la voie. h : hauteurs telles que socle_export les a faites (rails non aplanis de préférence)."""
        x, y, h = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.asarray(h, float))
        forme = h.shape
        x, y, h0 = x.ravel(), y.ravel(), h.ravel()
        h = h0.copy()
        pts = np.column_stack([x, y])
        d, i = self.arbre_sol.query(pts, distance_upper_bound=7.0)
        k = np.flatnonzero(np.isfinite(d))
        if len(k):
            k = k[~self.monde.mouille(x[k], y[k])]
            w = lisse(7.0, 3.0, d[k])
            h[k] += (self.z_sol[i[k]] - h[k]) * w
        if self.arbre_via is not None:                       # versant qui entre dans un viaduc : déblai du côté amont, jamais de remblai
            dv, iv = self.arbre_via.query(pts, distance_upper_bound=16.0)
            k = np.flatnonzero(np.isfinite(dv) & (dv < self.arbre_sol.query(pts)[0]))       # pas sur la partie au sol voisine
            if len(k):
                h[k] = np.minimum(h[k], self.z_via[iv[k]] - 0.15 + np.maximum(dv[k] - 2.3, 0) * 1.2)
        for g in self.modele_gares:                          # replat de la gare, côté quai
            loin = np.hypot(x - g["xy"][0], y - g["xy"][1])
            k = np.flatnonzero(loin < g["long"] / 2 + 30)
            if not len(k):
                continue
            l = self.ligne(g["ligne"])
            s, lat, _ = l.projeter(pts[k])
            v = lat * g["cote"]
            au_sol = np.interp(s, l.s, (self.types(l) == SOL).astype(float)) > 0.99       # ni sous un viaduc, ni sur un tunnel
            du = np.maximum(np.abs(s - g["s"]) - (g["long"] / 2 + np.where(au_sol, 13.0, 1.0)), 0)
            dv = np.maximum(np.maximum(1.5 - v, v - g.get("prof", 17.0)), 0)
            w = lisse(7.0, 0.0, np.hypot(du, dv)) * (v > 0) * (~self.monde.mouille(x[k], y[k]))
            zg = l.en(s)[0][:, 2]
            h[k] += (zg - h[k]) * w
        if self.arbre_tun is not None:
            k, u, lat, z = self._local_tunnel(x, y)
            if len(k):
                al = np.abs(lat)
                devant = (u < U_MARCHE) & (u > -16.0)
                kk = k[devant]
                pied = 3.3 + 0.14 * np.clip(-u[devant], 0, 7.0) + RETRAIT
                fond = z[devant] + np.maximum(al[devant] - pied, 0) * TALUS
                h[kk] = np.minimum(h[kk], fond)
                dedans = (u >= U_MARCHE) & (al < 11.0)
                kk = k[dedans]
                toit = z[dedans] + COUVERT - np.maximum(al[dedans] - 4.5, 0) * 1.5
                # versant raide : la bouche est entaillée, sinon la marche dépasse le massif du portail ; le talus remonte derrière
                plafond = (z[dedans] + ENTAILLE + np.maximum(u[dedans] - 8.0, 0) * TALUS * 0.8 + np.maximum(al[dedans] - 9.0, 0) * TALUS)
                h[kk] = np.minimum(np.maximum(h0[kk], toit), np.maximum(plafond, toit))
        return h.reshape(forme)

    def trou(self, X, Y, Z):
        """Cases à retirer (n-1, m-1) : celles qui traverseraient le vide d'un tunnel à sa bouche. X, Y croissants (meshgrid)."""
        X, Y, Z = np.asarray(X, float), np.asarray(Y, float), np.asarray(Z, float)
        res = np.zeros((X.shape[0] - 1, X.shape[1] - 1), bool)
        if self.arbre_tun is None:
            return res
        pas = X[0, 1] - X[0, 0]
        t = np.linspace(0, 1, 9)
        a, b = np.meshgrid(t, t)
        a, b = a.ravel(), b.ravel()                          # a : colonne, b : ligne
        for tun in self.tunnels:
            l = self.ligne(tun["ligne"])
            for face in (tun["s0"], tun["s1"]):
                p = l.en(face)[0]
                j0, j1 = np.searchsorted(X[0], (p[0] - 14, p[0] + 14))
                i0, i1 = np.searchsorted(Y[:, 0], (p[1] - 14, p[1] + 14))
                j0, i0 = max(j0 - 1, 0), max(i0 - 1, 0)
                for i in range(i0, min(i1, res.shape[0])):
                    for j in range(j0, min(j1, res.shape[1])):
                        px, py = X[i, j] + a * pas, Y[i, j] + b * pas
                        k, u, lat, z = self._local_tunnel(px, py, 8.0)
                        sel = (np.abs(lat) <= TUN_L / 2 + 0.15) & (u > -0.2) & (u < 9.0)
                        if not sel.any():
                            continue
                        k, z = k[sel], z[sel]
                        z00, z01, z10, z11 = Z[i, j], Z[i, j + 1], Z[i + 1, j], Z[i + 1, j + 1]
                        aa, bb = a[k], b[k]
                        d1 = np.where(aa >= bb, z00 + (z01 - z00) * aa + (z11 - z01) * bb, z00 + (z10 - z00) * bb + (z11 - z10) * aa)
                        d2 = np.where(aa + bb <= 1, z00 + (z01 - z00) * aa + (z10 - z00) * bb,
                                      z11 + (z10 - z11) * (1 - aa) + (z01 - z11) * (1 - bb))
                        bas, haut = np.minimum(d1, d2), np.maximum(d1, d2)
                        if np.any((haut > z + 0.3) & (bas < z + TUN_H + 0.65)):
                            res[i, j] = True
        return res

    def degage(self, x, y):
        """Masque des points (plantes, rochers, objets) à garder : hors de la voie, des bouches de tunnel et des gares."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        pts = np.column_stack([x, y])
        garde = self.arbre_sol.query(pts)[0] > 4.0
        if self.arbre_via is not None:
            garde &= self.arbre_via.query(pts)[0] > 4.0
        for p in self.portails:
            garde &= np.hypot(x - p["xyz"][0], y - p["xyz"][1]) > 14.0
        for g in self.gares:
            k = np.flatnonzero(np.hypot(x - g["xy"][0], y - g["xy"][1]) < g["long"] / 2 + 25)
            if len(k):
                s, lat, _ = self.ligne(g["ligne"]).projeter(pts[k])
                v = lat * g["cote"]
                garde[k[(np.abs(s - g["s"]) < g["long"] / 2 + 8) & (v > -4) & (v < g.get("prof", 17.0) + 2)]] = False
        return garde

    def sol(self, x, y, trouer=False):
        """Hauteur du terrain tel qu'il sera maillé (grille de 2 m posée sur les mètres pairs, comme les blocs)."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        x1, y1 = x.ravel(), y.ravel()
        j, i = np.floor(x1 / 2).astype(np.int64), np.floor(y1 / 2).astype(np.int64)
        u, v = x1 / 2 - j, y1 / 2 - i
        coins = np.stack([np.stack([i + di, j + dj], 1) for di, dj in ((0, 0), (0, 1), (1, 0), (1, 1))])
        uni, inv = np.unique(coins.reshape(-1, 2), axis=0, return_inverse=True)
        cx, cy = uni[:, 1] * 2.0, uni[:, 0] * 2.0
        hz = self.modeler(cx, cy, self.monde.naturel(cx, cy))
        z00, z01, z10, z11 = hz[inv.ravel()].reshape(4, -1)
        r = (z00 * (1 - u) + z01 * u) * (1 - v) + (z10 * (1 - u) + z11 * u) * v
        return r.reshape(x.shape)

    # ------------------------------------------------ portails
    def _portails(self):
        self.portails = []
        for t in self.tunnels:
            l = self.ligne(t["ligne"])
            for bout, face, sens in (("a", t["s0"], 1), ("b", t["s1"], -1)):
                p, tg = l.en(face)
                z = float(p[2])
                U, D = np.arange(-11.0, 9.01, 1.0), np.arange(-14.0, 14.01, 0.5)
                grille = np.stack([self.sol(*l.decale(np.full(len(D), face + sens * u), D * sens).T) for u in U]) - z    # d > 0 : à gauche en entrant
                col = grille[list(U).index(5.0)]
                haut = float(np.clip(col[np.abs(D) <= 4].max() + 0.4, 7.7, 9.6))
                larg = []
                for c in (-1, 1):
                    w = 5.8
                    while w < 11.0:
                        k = int(np.argmin(np.abs(D - c * w)))
                        if (w - 3.3 - RETRAIT) * TALUS >= col[k] - 0.3:
                            break
                        w += 0.5
                    larg.append(round(w, 2))
                pf = {"tunnel": t["num"], "nom": t["nom"], "ligne": l.k, "s": float(face), "sens": sens, "bout": bout, "haut": round(haut, 2),
                      "droite": larg[0], "gauche": larg[1], "date": str(1891 + (t["num"] * 3) % 8), "xyz": p.tolist()}
                pf["grille"] = grille
                murs = []
                for c in (-1, 1):                             # murs en aile : suivent le talus de la tranchée
                    u = np.arange(0.0, 7.01, 0.5)
                    d = c * (3.25 + 0.14 * u)
                    q = l.decale(face - sens * u, (d + c * (RETRAIT + 1.8)) * sens)
                    qi = l.decale(face - sens * u, d * sens)
                    zz = l.en(face - sens * u)[0][:, 2]
                    ht = np.maximum(self.sol(q[:, 0], q[:, 1]), self.sol(qi[:, 0], qi[:, 1])) - zz + 0.6
                    env = np.linspace(min(haut - 1.2, 5.6), 1.4, len(u))
                    murs.append(np.clip(ht, np.minimum(env, 1.3 + (env - 1.3) * 0.5), env))
                pf["ailes"] = np.array(murs)
                self.portails.append(pf)

    # ------------------------------------------------ piles des viaducs
    def _piles(self):
        pas = {"metal": 11.0, "bois": 7.5, "pierre": 9.0, "pont": 10.0}
        D = np.arange(-12.0, 12.01, 0.75)
        for n, v in enumerate(self.viaducs):
            l = self.ligne(v["ligne"])
            a, b = v["s0"] + L_CULEE - 0.4, v["s1"] - L_CULEE + 0.4
            jumeaux = []                                     # (abscisse, numéro de tour ou -1)
            if v["genre"] == "grand":                        # tours de deux palées à 10 m, longues travées entre elles
                nt = max(1, int(math.ceil((b - a - 21.0) / 31.0)))
                travee = (b - a - nt * PAS_TOUR) / (nt + 1)
                for j in range(nt):
                    s0 = a + travee * (j + 1) + PAS_TOUR * j
                    jumeaux += [(float(s0), j), (float(s0 + PAS_TOUR), j)]
            else:
                travees = max(1, int(math.ceil((b - a) / pas[v["genre"]])))
                jumeaux = [(float(x), -1) for x in np.linspace(a, b, travees + 1)[1:-1]]
            piles = []
            for k, (s, tour) in enumerate(jumeaux):
                choix = 0.0
                for dec in (0.0, 1.5, -1.5, 2.8, -2.8, 4.0, -4.0):
                    if not self._gene(l, s + dec):
                        choix = dec
                        break
                else:
                    self.journal["problemes"].append(("pile_sur_voie", v["ligne"], float(s), l.en(s)[0][:2].tolist()))
                s2 = float(s + choix)
                p, _ = l.en(s2)
                q = l.decale(np.full(len(D), s2), D)
                qa, qb = l.decale(np.full(len(D), s2 - 1.0), D), l.decale(np.full(len(D), s2 + 1.0), D)
                sol = np.minimum(np.minimum(self.sol(q[:, 0], q[:, 1]), self.sol(qa[:, 0], qa[:, 1])), self.sol(qb[:, 0], qb[:, 1]))
                m = self.monde.mouille(q[:, 0], q[:, 1])
                eau = float(self.monde.niveau(*p[:2])) - float(p[2]) if m.any() else None
                piles.append({"s": s2, "sol": sol - p[2], "eau": eau, "k": k, "tour": tour})
            culees = []
            for s_ext, sens in ((v["s0"], 1), (v["s1"], -1)):
                u = np.arange(-1.0, L_CULEE + 0.01, 0.5)
                S = s_ext + sens * u
                sol = []
                for d in (-3.2, -1.6, 0.0, 1.6, 3.2):
                    q = l.decale(S, d * sens)
                    sol.append(self.sol(q[:, 0], q[:, 1]))
                culees.append({"s": float(s_ext), "sens": sens, "bas": float(np.min(sol) - l.en(s_ext)[0][2])})
            v["piles"], v["culees"], v["n"] = piles, culees, n
            v["appuis"] = [v["s0"] + L_CULEE] + [p["s"] for p in piles] + [v["s1"] - L_CULEE]

    def _gene(self, l, s):
        """Une pile à l'abscisse s tomberait-elle sur une route ou sur une autre partie de la voie ?"""
        p, _ = l.en(s)
        for d in (-3.0, 0.0, 3.0):
            x, y = l.decale(s, d)
            if self.sur_route(x, y, 0.6):
                return True
            for o in self.lignes:
                for i in o.arbre.query_ball_point((x, y), 2.6):
                    if (o is not l or abs(o.s[i] - s) > 25) and o.p[i, 2] < p[2] - 1.0:
                        return True
        return False

    # ------------------------------------------------ gares
    def _gares(self):
        self.gares = []
        b = self.monde.bati
        arbre_bati = cKDTree(b[:, 1:3]) if len(b) else None
        for k, train in sorted(self.trains.items()):
            l = self.ligne(k)
            t = self.types(l)
            for g in train["gares"]:
                ville = g.get("genre") == "ville"            # gare de ville : tools/voie_gare_ville.py, quai plus long et emprise plus profonde
                LONG = LONG_VILLE if ville else 36.0
                occupe = ndi.binary_dilation(t != SOL, iterations=int(LONG / 2 + 4))
                occupe |= ndi.binary_dilation(t == TUNNEL, iterations=int(LONG / 2 + 18))
                pente = ndi.maximum_filter1d(np.abs(l.pente), int(LONG))
                palier = g.get("voie")                       # point exact du palier : seul le côté reste à choisir
                c = np.array(palier[:2] if palier else g["xy"], float)
                dist = np.hypot(*(l.p[:, :2] - c).T)
                i0 = int(np.argmin(dist))
                cand = np.flatnonzero(~occupe & (np.abs(l.s - l.s[i0]) < 900) & (np.arange(len(l.p)) % 4 == 0))
                if not len(cand):
                    cand = np.flatnonzero(~occupe & (np.arange(len(l.p)) % 4 == 0))
                base = np.maximum(pente[cand] - 0.02, 0) * 2500 + dist[cand] * 0.08
                ordre = cand[np.argsort(base, kind="stable")][:220]
                sur_palier = False
                if palier:                                   # au plus près du point, sur la partie au sol du palier
                    pres = np.flatnonzero(~occupe & (np.abs(l.s - l.s[i0]) <= 42.0))
                    sur_palier = len(pres) > 0
                    if sur_palier:
                        ordre = pres[[int(np.argmin(np.abs(l.s[pres] - l.s[i0])))]]
                    else:
                        P = l.en(l.s[i0] + np.arange(-45.0, 45.1, 5.0))[0]
                        couv = self.monde.naturel(P[:, 0], P[:, 1]) - P[:, 2]
                        self.journal["paliers"].append((g["nom"], list(palier), float(couv.min()), float(couv.max())))
                meilleur = None
                for i in ordre:
                    s = l.s[i]
                    pos, _ = l.en(s)
                    ss = s + np.linspace(-LONG / 2, LONG / 2, 9)
                    zz = l.en(ss)[0][:, 2]
                    for cote in ((g["cote"],) if g.get("cote") else (1, -1)):
                        rugueux, mouille, gene = [], False, 0.0
                        for v in (3.0, 6.0, 10.0, 15.0):
                            q = l.decale(ss, v * cote)
                            h = self.monde.naturel(q[:, 0], q[:, 1])
                            rugueux.append(np.abs(h - zz) * (1.0 if v < 12 else 0.5))
                            mouille |= bool(self.monde.mouille(q[:, 0], q[:, 1]).any())
                            for x, y in q:
                                gene += 1.0 if self.sur_route(x, y, 0.8) else 0.0
                                for o in self.lignes:
                                    for j in o.arbre.query_ball_point((x, y), 3.0):
                                        if o is not l or abs(o.s[j] - s) > 60:
                                            gene += 20.0
                                            break
                        if mouille and not sur_palier:
                            continue
                        gene += 100.0 * mouille
                        if arbre_bati is not None:
                            q = l.decale(s, 9.0 * cote)
                            gene += 40.0 * len(arbre_bati.query_ball_point(q, 20.0))
                        note = max(pente[i] - 0.02, 0) * 2500 + dist[i] * 0.08 + float(np.mean(rugueux)) * 7 + gene
                        if meilleur is None or note < meilleur[0]:
                            meilleur = (note, int(i), cote)
                if meilleur is None:
                    self.journal["problemes"].append(("gare_sans_place", k, g["nom"], list(g["xy"])))
                    continue
                _, i, cote = meilleur
                pos, tg = l.en(l.s[i])
                if sur_palier and abs(l.s[i] - l.s[i0]) > 4:
                    self.journal["decales"].append((g["nom"], float(l.s[i] - l.s[i0])))
                typ = self.types(l)
                libre = lambda sens: next((u for u in np.arange(0.0, 46.0, 2.0) if typ[min(np.searchsorted(l.s, l.s[i] + sens * u), len(typ) - 1)] != SOL), 46.0)
                oriente = -1 if libre(-1) < 32 and libre(1) > libre(-1) else 1       # les annexes du côté où la voie reste au sol
                self.gares.append({"sens": oriente, "libre": [float(libre(-oriente)), float(libre(oriente))], "nom": g["nom"], "role": g.get("role", ""), "ligne": k, "s": float(l.s[i]), "cote": cote, "long": LONG,
                                   "xy": pos[:2].tolist(), "z": float(pos[2]), "pente": float(pente[i]), "ecart_m": float(dist[i]),
                                   "demande": list(g["xy"])})
                if ville:                                    # clés propres à elle : les données des autres gares ne changent pas
                    self.gares[-1].update(genre="ville", prof=PROF_VILLE, arrets=[a["nom"] for a in train["gares"]])

    def terrain_gare(self, g):
        l = self.ligne(g["ligne"])
        ville = g.get("genre") == "ville"
        U = np.arange(-46.0, 46.01, 2.0) if ville else np.arange(-30.0, 30.01, 2.0)
        V = np.arange(1.0, 35.01 if ville else 23.01, 1.0)
        S = g["s"] + g["sens"] * U
        sol = np.empty((len(U), len(V)))
        for j, v in enumerate(V):
            q = l.decale(S, v * g["cote"])
            sol[:, j] = self.sol(q[:, 0], q[:, 1])
        pos, t = l.en(S)
        return {"U": U, "V": V, "sol": sol - g["z"], "pos": pos, "t": t * g["sens"]}

    # ------------------------------------------------ le long de la ligne : télégraphe et bornes de pente
    def _bords(self):
        self.poteaux = []
        PAS = 45.0
        for l in self.lignes:
            if not l.montagne:
                continue
            typ = self.types(l)
            poses = []
            for k, s in enumerate(np.arange(PAS / 2, l.L, PAS)):
                i = int(np.searchsorted(l.s, s))
                if typ[max(i - 4, 0):i + 5].any():
                    poses.append(None)
                    continue
                zs = [float(self.sol(*l.decale(s, c * 4.0))) for c in (1, -1)]
                c = 1 if zs[0] >= zs[1] else -1                     # côté amont
                xy = l.decale(s, c * 3.7)
                pos, t = l.en(s)
                if self.sur_route(*xy, marge=0.8) or self.monde.mouille(*xy) or any(np.hypot(*(np.array(g["xy"]) - xy)) < 45 for g in self.gares) \
                        or any(o.arbre.query(xy)[0] < 2.6 for o in self.lignes):
                    poses.append(None)
                    continue
                z = float(self.sol(*xy))
                if z - pos[2] > 7 or pos[2] - z > 3:
                    poses.append(None)
                    continue
                poses.append({"xy": xy.tolist(), "p": [float(xy[0]), float(xy[1]), z], "k": k, "t": t.tolist(), "genre": "telegraphe", "texte": ""})
            for a, b in zip(poses, poses[1:] + [None]):
                if a is None:
                    continue
                a["suivant"] = None if b is None or np.hypot(b["p"][0] - a["p"][0], b["p"][1] - a["p"][1]) > 70 else b["p"]
                self.poteaux.append(a)
            for k, s in enumerate(np.arange(180.0, l.L, 420.0)):     # traverses de rechange et vieux rails au bord de la ligne
                i = int(np.searchsorted(l.s, s))
                if typ[max(i - 8, 0):i + 9].any():
                    continue
                for c in (1, -1):
                    xy = l.decale(s, c * 4.6)
                    pos, t = l.en(s)
                    z = float(self.sol(*xy))
                    if abs(z - pos[2]) < 0.9 and not self.sur_route(*xy, marge=1.5) and not self.monde.mouille(*xy) \
                            and all(np.hypot(*(np.array(g["xy"]) - xy)) > 50 for g in self.gares) and all(o.arbre.query(xy)[0] > 3.8 for o in self.lignes):
                        self.poteaux.append({"xy": xy.tolist(), "p": [float(xy[0]), float(xy[1]), z], "suivant": None, "k": k, "t": t.tolist(),
                                             "genre": "depot", "texte": ""})
                        break
            for i0, i1 in plages(l.crem):                            # borne de pente à chaque entrée de crémaillère
                if l.s[i1] - l.s[i0] < 40:
                    continue
                for s, sens in ((l.s[i0] - 2, 1), (l.s[i1] + 2, -1)):
                    i = int(np.clip(np.searchsorted(l.s, s), 0, len(l.s) - 1))
                    if typ[i]:
                        continue
                    xy = l.decale(s, -2.7)
                    if self.sur_route(*xy, marge=0.3):
                        continue
                    pos, t = l.en(s)
                    pm = float(np.mean(np.abs(l.pente[i0:i1 + 1])))
                    self.poteaux.append({"xy": xy.tolist(), "p": [float(xy[0]), float(xy[1]), float(self.sol(*xy))], "suivant": None, "k": int(i),
                                         "t": (t * sens).tolist(), "genre": "borne", "texte": "%d %%" % round(100 * pm)})

    # ------------------------------------------------ découpage par blocs
    def blocs(self, choix=None):
        """{bloc: (meta, tableaux)} ; coordonnées relatives au coin sud-ouest du bloc (z absolu)."""
        res = {}

        def bloc(ident, x, y):
            if ident not in res:
                c, lig = carte_blocs.case(x, y)
                boite = carte_blocs.boite(c, lig)
                res[ident] = ({"bloc": ident, "origine": [float(boite[0]), float(boite[1])], "sections": [], "portails": [],
                               "piles": [], "culees": [], "gares": []}, {})
            return res[ident]

        def chemin(meta, tab, cle, l, s0, s1, pas=1.0, sol=False):
            """Points de la ligne entre s0 et s1, avec abscisse, tangente, crémaillère."""
            i = np.flatnonzero((l.s > s0 + 0.05) & (l.s < s1 - 0.05))
            s = np.concatenate([[s0], l.s[i], [s1]])
            pos, t = l.en(s)
            ox, oy = meta["origine"]
            p = pos - (ox, oy, 0)
            tab[cle] = np.round(np.column_stack([p, t, s]), 4)
            return s

        for l in self.lignes:
            typ = self.types(l)
            noms = np.array([case_de(x, y) for x, y in l.p[:, :2]])
            coupe = np.flatnonzero((typ[1:] != typ[:-1]) | (noms[1:] != noms[:-1])) + 1
            debuts = np.concatenate([[0], coupe])
            fins = np.concatenate([coupe, [len(l.p) - 1]])
            for i0, i1 in zip(debuts, fins):
                if i1 <= i0:
                    continue
                meta, tab = bloc(noms[i0], *l.p[i0, :2])
                cle = "sec%03d" % len(meta["sections"])
                s0, s1 = float(l.s[i0]), float(l.s[i1])
                s = chemin(meta, tab, cle, l, s0, s1)
                pos, _ = l.en(s)
                cr = np.interp(s, l.s, l.crem.astype(float)) > 0.5
                tab[cle + "_crem"] = cr
                D = np.array([-2.4, -1.2, 0.0, 1.2, 2.4])                   # (voie_maillages.ballast lit ces cinq colonnes)
                if typ[i0] == SOL:
                    sol = np.stack([self.sol(*l.decale(s, d).T) - pos[:, 2] for d in D], 1)
                    tab[cle + "_sol"] = np.round(sol, 3).astype(np.float32)
                v = next((v for v in self.viaducs if v["ligne"] == l.k and v["s0"] - 0.6 <= (s0 + s1) / 2 <= v["s1"] + 0.6), None)
                meta["sections"].append({"cle": cle, "type": NOMS[typ[i0]], "ligne": l.k, "s0": round(s0, 3), "s1": round(s1, 3),
                                         "montagne": l.montagne,
                                         "viaduc": None if v is None or typ[i0] != VIADUC else
                                         {"n": v["n"], "genre": v["genre"], "s0": v["s0"], "s1": v["s1"], "haut": v["haut"]},
                                         "tunnel": next((t["num"] for t in self.tunnels if t["ligne"] == l.k and t["s0"] - 1 <= (s0 + s1) / 2 <= t["s1"] + 1), None)
                                         if typ[i0] == TUNNEL else None})

        for p in self.portails:
            l = self.ligne(p["ligne"])
            x, y = p["xyz"][:2]
            meta, tab = bloc(case_de(x, y), x, y)
            cle = "por%02d" % len(meta["portails"])
            a, b = sorted((p["s"] - p["sens"] * 8.0, p["s"] + p["sens"] * (L_MASSIF + 1.5)))
            chemin(meta, tab, cle, l, a, b)
            tab[cle + "_grille"], tab[cle + "_ailes"] = (np.round(p[k], 3).astype(np.float32) for k in ("grille", "ailes"))
            meta["portails"].append(dict({k: v for k, v in p.items() if k not in ("grille", "ailes", "xyz")}, cle=cle,
                                         xyz=[round(x - meta["origine"][0], 3), round(y - meta["origine"][1], 3), round(p["xyz"][2], 3)]))

        for v in self.viaducs:
            l = self.ligne(v["ligne"])
            for k, pile in enumerate(v["piles"]):
                p, _ = l.en(pile["s"])
                meta, tab = bloc(case_de(*p[:2]), *p[:2])
                cle = "pil%03d" % len(meta["piles"])
                avant = v["appuis"][k]                                   # appui précédent : contreventement le long du viaduc
                q = v["appuis"][k + 2]
                chemin(meta, tab, cle, l, avant, q)
                tab[cle + "_sol"] = np.round(pile["sol"], 3).astype(np.float32)
                prec = None
                if k:
                    prec = v["piles"][k - 1]
                    tab[cle + "_solp"] = np.round(prec["sol"], 3).astype(np.float32)
                meta["piles"].append({"cle": cle, "s": pile["s"], "genre": v["genre"], "tour": pile["tour"],
                                      "double": bool(prec and pile["tour"] >= 0 and prec["tour"] == pile["tour"]), "haut": v["haut"], "eau": pile["eau"], "viaduc": v["n"],
                                      "k": k, "n": len(v["piles"]), "prec": None if prec is None else prec["s"], "avant": avant, "apres": q})
            if v["genre"] == "pierre":                                   # arches entre les appuis
                for k, (a, b) in enumerate(zip(v["appuis"][:-1], v["appuis"][1:])):
                    p, _ = l.en((a + b) / 2)
                    meta, tab = bloc(case_de(*p[:2]), *p[:2])
                    cle = "arc%03d" % len(meta.setdefault("arches", []))
                    chemin(meta, tab, cle, l, a, b)
                    sols = [np.min(pile["sol"][9:24]) for pile in v["piles"][max(k - 1, 0):k + 1]] or [v["culees"][0]["bas"]]
                    meta["arches"].append({"cle": cle, "a": a, "b": b, "viaduc": v["n"], "bas": float(min(sols))})
            for c in v["culees"]:
                p, _ = l.en(c["s"] + c["sens"] * L_CULEE / 2)
                meta, tab = bloc(case_de(*p[:2]), *p[:2])
                cle = "cul%02d" % len(meta["culees"])
                a, b = sorted((c["s"], c["s"] + c["sens"] * L_CULEE))
                chemin(meta, tab, cle, l, a, b)
                meta["culees"].append({"cle": cle, "bas": c["bas"], "sens": c["sens"], "genre": v["genre"], "viaduc": v["n"]})

        for g in self.gares:
            x, y = g["xy"]
            meta, tab = bloc(case_de(x, y), x, y)
            cle = "gar%d" % len(meta["gares"])
            T = self.terrain_gare(g)
            ox, oy = meta["origine"]
            tab[cle + "_sol"] = np.round(T["sol"], 3).astype(np.float32)
            tab[cle + "_chemin"] = np.round(np.column_stack([T["pos"] - (ox, oy, 0), T["t"], g["s"] + T["U"]]), 4)
            meta["gares"].append(dict(g, cle=cle, cote=g["cote"] * g["sens"], U=[float(T["U"][0]), 2.0], V=[float(T["V"][0]), 1.0]))

        for q in self.poteaux:
            meta, tab = bloc(case_de(*q["xy"]), *q["xy"])
            ox, oy = meta["origine"]
            rel = lambda p: [round(p[0] - ox, 3), round(p[1] - oy, 3), round(p[2], 3)]
            meta.setdefault("poteaux", []).append({"p": rel(q["p"]), "suivant": None if q["suivant"] is None else rel(q["suivant"]), "k": q["k"],
                                                   "genre": q["genre"], "texte": q["texte"], "t": q["t"]})

        # crémaillère : modules instanciés, posés sur les travées du pas global (aucun doublon entre blocs)
        for l in self.lignes:
            if not l.crem.any():
                continue
            s = np.arange(L_MODULE / 2, l.L, L_MODULE)
            s = s[np.interp(s, l.s, l.crem.astype(float)) > 0.5]
            pa, _ = l.en(s - L_MODULE / 2)
            pb, _ = l.en(s + L_MODULE / 2)
            mid = (pa + pb) / 2
            d = pb - pa
            lacet = np.arctan2(d[:, 1], d[:, 0])
            tangage = np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1]))
            noms = np.array([case_de(x, y) for x, y in mid[:, :2]])
            for nom in sorted(set(noms)):
                sel = noms == nom
                meta, tab = bloc(nom, *mid[sel][0, :2])
                ox, oy = meta["origine"]
                a = np.column_stack([mid[sel] - (ox, oy, 0), lacet[sel], tangage[sel]])
                tab["crem"] = np.round(np.vstack([tab["crem"], a]) if "crem" in tab else a, 4)
        if choix:
            res = {k: v for k, v in res.items() if k in choix}
        return res


def charger(carte=RACINE / "out" / "relief" / "p23"):
    return Voie(carte)


def troncons(voie_ou_carte):
    v = voie_ou_carte if isinstance(voie_ou_carte, Voie) else Voie(voie_ou_carte)
    return v.troncons()


# ------------------------------------------------------------------ fichiers
def ecrire_npz(chemin, meta, tableaux):
    """npz aux octets reproductibles (dates fixes dans l'archive)."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tout = dict(tableaux)
    tout["meta"] = np.frombuffer(json.dumps(meta, ensure_ascii=False, sort_keys=True).encode("utf-8"), np.uint8)
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
        for nom in sorted(tout):
            b = io.BytesIO()
            np.lib.format.write_array(b, np.ascontiguousarray(tout[nom]), allow_pickle=False)
            info = zipfile.ZipInfo(nom + ".npy", date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, b.getvalue())
    octets = tampon.getvalue()
    chemin.write_bytes(octets)
    return hashlib.sha1(octets).hexdigest()[:20]


def lire_npz(chemin):
    z = np.load(chemin)
    meta = json.loads(bytes(z["meta"]).decode("utf-8"))
    return meta, {k: z[k] for k in z.files if k != "meta"}


def exporter(voie, sortie, choix=None):
    sortie = Path(sortie)
    man = {}
    for ident, (meta, tab) in sorted(voie.blocs(choix).items()):
        man[ident] = {"empreinte": ecrire_npz(sortie / "blocs" / ident / "voie.npz", meta, tab), "origine": meta["origine"],
                      "gares": [g["nom"] for g in meta["gares"]], "modules_cremaillere": int(len(tab.get("crem", [])))}
    f = sortie / "manifeste.json"
    if choix and f.exists():
        avant = json.loads(f.read_text(encoding="utf-8"))["blocs"]
        avant.update(man)
        man = avant
    f.write_text(json.dumps({"carte": str(voie.monde.carte), "blocs": man}, ensure_ascii=False, indent=1), encoding="utf-8")
    return man


def diagnostic(voie):
    """Ce que le tracé devrait corriger, en Markdown."""
    L = ["# Tracé à corriger (constats automatiques de tools/socle_voie.py --diagnostic)", "",
         "Carte lue : `%s`. Coordonnées de la carte, mètres." % voie.monde.carte, ""]
    for l in voie.lignes:
        nom = "ligne %d (%s)" % (l.k, "montagne" if l.montagne else "plaine")
        g = np.abs(l.pente)
        if not l.montagne:
            raides = plages(g > 0.06)
            if raides:
                L += ["## Pentes de la ligne de plaine (sans crémaillère : un train à adhérence ne monte guère au-delà de 4 à 6 %)", "",
                      "%d passages au-delà de 6 %%, %.0f m en tout ; les plus forts :" % (len(raides), float(np.sum(g > 0.06))), ""]
                for a, b in sorted(raides, key=lambda r: -g[r[0]:r[1] + 1].max())[:6]:
                    p = l.p[(a + b) // 2]
                    L.append("- s %.0f à %.0f m (xy %.0f, %.0f) : jusqu'à %.0f %%." % (l.s[a], l.s[b], p[0], p[1], 100 * g[a:b + 1].max()))
                L.append("")
        if l.montagne and g.max() > PENTE_MAX + 0.003:
            L.append("## Pentes au-delà de %d %% : %s" % (round(100 * PENTE_MAX), nom))
            L.append("")
            for a, b in plages(g > PENTE_MAX + 0.003):
                p = l.p[(a + b) // 2]
                L.append("- s %.0f à %.0f m (xy %.0f, %.0f) : jusqu'à %.1f %%. Voulu : %d %% au plus."
                         % (l.s[a], l.s[b], p[0], p[1], 100 * g[a:b + 1].max(), round(100 * PENTE_MAX)))
            L.append("")
        P = l.p[:, :2]
        k = 8
        a, b, c = P[:-2 * k], P[k:-k], P[2 * k:]
        cr = np.abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0])
        R = np.linalg.norm(b - a, axis=1) * np.linalg.norm(c - b, axis=1) * np.linalg.norm(c - a, axis=1) / np.maximum(2 * cr, 1e-9)
        if (R < RAYON_MIN).any():
            L.append("## Rayons sous %d m : %s" % (RAYON_MIN, nom))
            L.append("")
            for i0, i1 in plages(R < RAYON_MIN):
                i = i0 + int(np.argmin(R[i0:i1 + 1])) + k
                L.append("- s %.0f m (xy %.0f, %.0f) : rayon %.1f m." % (l.s[i], l.p[i, 0], l.p[i, 1], R[i - k]))
            L.append("")
    noyes = [v for v in voie.viaducs if v["sur_eau_m"] is not None and v["sur_eau_m"] < 1.0]
    if noyes:
        L += ["## Voie sous l'eau ou au ras de l'eau", ""]
        for v in noyes:
            l = voie.ligne(v["ligne"])
            p = l.en((v["s0"] + v["s1"]) / 2)[0]
            L.append("- ligne %d, s %.0f à %.0f m (xy %.0f, %.0f) : plate-forme à %+.1f m par rapport au plan d'eau. Voulu : +1,5 m au moins."
                     % (v["ligne"], v["s0"], v["s1"], p[0], p[1], v["sur_eau_m"]))
        L.append("")
    if voie.journal["paliers"]:
        L += ["## Palier de gare inutilisable (aucun endroit au sol à 42 m du point)", ""]
        for nom, p, a, b in voie.journal["paliers"]:
            L.append("- %s (xy %.0f, %.0f, z %.1f) : sur les 90 m du palier, le terrain va de %+.0f à %+.0f m par rapport à la voie (ravin puis "
                     "tunnel ou viaduc). Voulu : 90 m à l'air libre, terrain à moins de 2 m de la plate-forme d'un côté au moins." % (nom, p[0], p[1], p[2], a, b))
        L.append("")
    if voie.journal["raccords"]:
        L += ["## Marches de hauteur entre deux voies (raccordées provisoirement par le script, à corriger dans le tracé)", ""]
        L += ["- ligne %d, %s, xy (%.0f, %.0f) : écart de %+.2f m, rattrapé sur %.0f m." % r for r in voie.journal["raccords"]]
        L += ["- aucun aiguillage n'est construit à ces jonctions : les deux voies se recouvrent.", ""]
    if voie.journal["decales"]:
        L += ["## Paliers en partie sur un ouvrage (gare décalée, rien à faire sauf si l'on veut le quai au point exact)", ""]
        L += ["- %s : quai décalé de %+.0f m le long de la voie." % d for d in voie.journal["decales"]] + [""]
    L += ["## Gares", ""]
    for g in voie.gares:
        L.append("- %s : posée à %.0f m du point demandé %s, pente sous le quai %.1f %%%s" % (
            g["nom"], g["ecart_m"], g["demande"], 100 * g["pente"],
            ". Voulu : un palier de 60 m à 2 % au plus près du point demandé." if g["pente"] > 0.035 or g["ecart_m"] > 100 else "."))
    L += ["", "## Voie et chemins qui se croisent à des hauteurs différentes (plus de 0,6 m, voie au sol)", ""]
    vus = []
    for cle in ("routes", "reseau"):
        for r in voie.monde.m.get(cle, []):
            r = np.asarray(r["pts"] if cle == "reseau" else r, float)
            if r.ndim != 2 or r.shape[1] < 3:
                continue
            for l in voie.lignes:
                t = voie.types(l)
                d, i = l.arbre.query(r[:, :2])
                k = np.flatnonzero((d < 3) & (np.abs(r[:, 2] - l.p[i, 2]) > 0.6) & (t[i] == SOL))
                for q in k:
                    if not any(np.hypot(*(r[q, :2] - w)) < 40 for w in vus):
                        vus.append(r[q, :2])
                        L.append("- xy %.0f, %.0f (ligne %d, s %.0f) : chemin à %+.1f m de la plate-forme. Voulu : passage à niveau (même z) ou un pont."
                                 % (r[q, 0], r[q, 1], l.k, l.s[i[q]], r[q, 2] - l.p[i[q], 2]))
    if voie.journal["problemes"]:
        noms = {"pile_sur_voie": "pile de viaduc qu'aucun décalage n'écarte de l'autre voie ou d'un chemin"}
        L += ["", "## Autres", ""] + ["- ligne %d, s %.0f m (xy %.0f, %.0f) : %s." % (p[1], p[2], p[3][0], p[3][1], noms.get(p[0], p[0]))
                                       for p in voie.journal["problemes"]]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    import argparse
    import time
    a = argparse.ArgumentParser()
    a.add_argument("--carte", default=str(RACINE / "out" / "relief" / "p23"))
    a.add_argument("--sortie", default=str(RACINE / "out" / "voie"))
    a.add_argument("--blocs", default="")
    a.add_argument("--diagnostic", action="store_true")
    o = a.parse_args()
    t0 = time.time()
    v = charger(o.carte)
    print("voie lue (%.0f s) : %d tunnels, %d viaducs, %d gares" % (time.time() - t0, len(v.tunnels), len(v.viaducs), len(v.gares)))
    man = exporter(v, o.sortie, [b for b in o.blocs.split(",") if b])
    print("%d blocs écrits dans %s (%.0f s)" % (len(man), o.sortie, time.time() - t0))
    if o.diagnostic:
        f = Path(o.sortie) / "trace_a_corriger.md"
        f.write_text(diagnostic(v), encoding="utf-8")
        print("diagnostic :", f)
