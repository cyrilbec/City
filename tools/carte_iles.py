"""Îles au large (data/carte/iles_large.json), appelé par carte_monde.py juste avant d'enregistrer.

La grande terre est calculée sur sa grille habituelle puis la grille est agrandie vers le large : les cases d'avant
gardent leurs valeurs, seules la mer et les îles changent. Chaque île a son relief, son sol, sa végétation, son bâti,
ses habitants (villages.json, clé « ile »), ses sentiers, son débarcadère et la route de la barque depuis la côte.
Graines propres : le reste de la carte ne bouge pas.
"""
import json
import math
import zlib
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

import carte_villages
from carte_bruit import fbm

DONNEES = Path(__file__).resolve().parent.parent / "data" / "carte"
ZONE = 18
# couleurs du sol
SABLE, DUNE, MARAIS, BOIS, ROCHE, TERRE, COQUILLE, LANDE = (
    (232, 214, 162), (164, 166, 100), (122, 142, 78), (92, 112, 60), (124, 118, 108), (150, 112, 74), (226, 218, 198), (138, 146, 92))
# végétation par genre : (espèce, pas du semis en m, densité, échelle, sol voulu)
PLANTES = {
    "barriere": [("roseau", 13, 0.5, (0.6, 1.1), "bas"), ("palmette", 24, 0.12, (0.6, 1.0), "milieu"),
                 ("chene_vert", 30, 0.14, (0.35, 0.55), "dedans"), ("sauge", 17, 0.2, (0.6, 1.0), "dune")],
    "dome": [("chene_vert", 25, 0.55, (0.55, 1.0), "haut"), ("magnolia", 34, 0.2, (0.7, 1.0), "haut"),
             ("cypres", 22, 0.35, (0.7, 1.1), "bas"), ("palmette", 24, 0.12, (0.7, 1.0), "milieu"),
             ("roseau", 14, 0.45, (0.7, 1.2), "rive")],
    "marais": [("saule", 22, 0.3, (0.6, 1.0), "milieu"), ("roseau", 12, 0.6, (0.8, 1.4), "bas"),
               ("cypres", 30, 0.12, (0.6, 0.9), "dedans"), ("arbre_mort", 55, 0.2, (0.6, 1.0), "bas")],
    "phare": [("rocher", 26, 0.2, (0.6, 1.6), "rive"), ("pin_vent", 34, 0.12, (0.5, 0.8), "dedans"),
              ("sauge", 18, 0.25, (0.6, 1.1), "dedans"), ("lupin", 14, 0.18, (0.7, 1.1), "haut")],
    "coquilles": [("chene_vert", 27, 0.42, (0.6, 1.15), "dedans"), ("palmette", 20, 0.22, (0.7, 1.1), "milieu"),
                  ("roseau", 13, 0.5, (0.7, 1.2), "rive")],
    "roches": [("rocher", 15, 0.4, (0.6, 2.0), "rive"), ("sauge", 16, 0.14, (0.4, 0.8), "haut")],
    "fort": [("sauge", 15, 0.3, (0.7, 1.2), "dedans"), ("cactus", 22, 0.2, (0.8, 1.3), "dedans"),
             ("palmette", 30, 0.15, (0.7, 1.0), "milieu"), ("roseau", 14, 0.3, (0.7, 1.0), "rive")],
    "banc": [("roseau", 20, 0.2, (0.5, 0.9), "dedans"), ("arbre_mort", 45, 0.2, (0.4, 0.7), "rive")],
}


def zone():
    """La zone « Îles du large » (profil, saison), lue par carte_monde.py et carte_blocs.py."""
    f = DONNEES / "iles_large.json"
    return json.loads(f.read_text(encoding="utf-8"))["zone"] if f.exists() else None


def graine(t):
    return zlib.crc32(t.encode("utf-8")) % 100000


class Iles:
    def __init__(s, c):
        """c : X0, Y0, PAS, h, eau, genre, col, ceau, neige, milieu, lim_tex inclus dans neige."""
        s.def_ = json.loads((DONNEES / "iles_large.json").read_text(encoding="utf-8"))
        cadre = s.def_["cadre"]
        P = s.PAS = c.PAS
        s.po, s.pe, s.ps, s.pn = (int(round(cadre[k] / P)) for k in ("ouest", "est", "sud", "nord"))
        larg = ((s.ps, s.pn), (s.po, s.pe))
        s.X0, s.Y0 = c.X0 - s.po * P, c.Y0 - s.ps * P
        s.h = np.pad(c.h, larg, mode="edge").astype(np.float32)
        s.eau = np.pad(c.eau, larg, constant_values=0.0).astype(np.float32)
        s.genre = np.pad(c.genre, larg, constant_values=1)
        s.col = np.pad(c.col, larg + ((0, 0),), mode="edge")
        s.ceau = np.pad(c.ceau, larg + ((0, 0),), mode="edge")
        s.neige = np.pad(c.neige, larg + ((0, 0),), mode="edge")
        s.milieu = np.pad(c.milieu, larg, constant_values=0)
        s.NY, s.NX = s.h.shape
        s.neuf = np.ones((s.NY, s.NX), bool)
        s.neuf[s.ps:s.NY - s.pn, s.po:s.NX - s.pe] = False
        hors = s.neuf & (s.genre == 1)                      # le large : fond profond
        s.h[hors] = np.minimum(s.h[hors], -30.0)
        s.terre_avant = np.isnan(s.eau)
        s.masques = {}
        s.rng = np.random.default_rng(1891)

    # ------------------------------------------------------------- outils
    def ij(s, p):
        return (min(max(int(round((p[1] - s.Y0) / s.PAS)), 0), s.NY - 1),
                min(max(int(round((p[0] - s.X0) / s.PAS)), 0), s.NX - 1))

    def xy(s, i, j):
        return np.array((s.X0 + j * s.PAS, s.Y0 + i * s.PAS))

    def fenetre(s, pts, marge):
        a = np.asarray(pts, float)
        i0, j0 = s.ij((a[:, 0].min() - marge, a[:, 1].min() - marge))
        i1, j1 = s.ij((a[:, 0].max() + marge, a[:, 1].max() + marge))
        return np.s_[i0:i1 + 1, j0:j1 + 1]

    def grille(s, f):
        x = s.X0 + np.arange(f[1].start, f[1].stop, dtype=np.float32) * s.PAS
        y = s.Y0 + np.arange(f[0].start, f[0].stop, dtype=np.float32) * s.PAS
        return np.meshgrid(x, y)

    def rivage(s, p, masque=None, rayon=2500):
        """La case sèche du bord la plus proche de p (dans « masque », sinon n'importe quelle grande terre)."""
        if masque is None:
            f = s.fenetre([p], rayon)
            sec = s.terre_avant[f]
            lab, _ = ndi.label(sec)
            t = np.bincount(lab.ravel())
            t[0] = 0
            sec = t[lab] > 400
        else:
            f, sec = masque
        bord = sec & ~ndi.binary_erosion(sec, iterations=1)
        ii, jj = np.nonzero(bord)
        if not len(ii):
            return np.array(p, float)
        x = s.X0 + (jj + f[1].start) * s.PAS
        y = s.Y0 + (ii + f[0].start) * s.PAS
        k = int(np.argmin(np.hypot(x - p[0], y - p[1])))
        return np.array((x[k], y[k]))

    # ------------------------------------------------------------- relief et sol
    def relief(s):
        for d in s.def_["iles"]:
            s._ile(d)
        s._mer()

    def _ile(s, d):
        g = graine(d["id"])
        pts = d.get("contour") or [[p[0] + dx * p[2], p[1] + dy * p[2]] for p in d["pics"] for dx, dy in ((-1, -1), (1, 1))]
        f = s.fenetre(pts, 420)
        X, Y = s.grille(f)
        tord = {"banc": 70.0, "roches": 210.0, "phare": 130.0, "barriere": 170.0, "fort": 120.0}.get(d["genre"], 260.0)
        WX = X + fbm(X, Y, 620, 3, 0.55, g % 50 + 1) * tord + fbm(X, Y, 170, 4, 0.6, g % 50 + 3) * tord * 0.45
        WY = Y + fbm(X, Y, 620, 3, 0.55, g % 50 + 7) * tord + fbm(X, Y, 170, 4, 0.6, g % 50 + 9) * tord * 0.45
        if d["genre"] == "roches":
            h = np.full(X.shape, -30.0, np.float32)
            m = np.zeros(X.shape, bool)
            for x, y, r, haut in d["pics"]:
                q = np.hypot(WX - x, WY - y) / r
                dedans = q < 1.0
                m |= dedans
                hh = haut * np.clip((1.0 - q) * 2.6, 0, 1) ** 0.6 * (0.75 + 0.35 * fbm(X, Y, 90, 4, 0.6, g % 40))
                h = np.where(dedans, np.maximum(h, 0.8 + hh), h)
        else:
            im = Image.new("1", (X.shape[1], X.shape[0]), 0)
            ImageDraw.Draw(im).polygon([((x - X[0, 0]) / s.PAS, (y - Y[0, 0]) / s.PAS) for x, y in d["contour"]], fill=1)
            m0 = np.array(im, dtype=bool)
            ii = np.clip(((WY - Y[0, 0]) / s.PAS).astype(int), 0, X.shape[0] - 1)
            jj = np.clip(((WX - X[0, 0]) / s.PAS).astype(int), 0, X.shape[1] - 1)
            m = m0[ii, jj]
            lab, n = ndi.label(m)
            if n > 1:                                       # pas de miettes
                t = np.bincount(lab.ravel())
                m = (t[lab] > 30) & m
            din = ndi.distance_transform_edt(m) * s.PAS
            b1, b2 = fbm(X, Y, 420, 4, 0.55, g % 30 + 3), fbm(X, Y, 130, 3, 0.55, g % 30 + 9)
            bord = np.clip(din / 45.0, 0, 1)
            h = (0.7 + bord * (0.9 + b1 * 0.7 + b2 * 0.35)).astype(np.float32)
            c = np.asarray(d["contour"], float)
            cy = c[:, 1].mean()
            if d["genre"] == "barriere":                    # la dune face au large (au sud), lagunes à l'abri
                dsud = ndi.distance_transform_edt(np.cumsum(m, axis=0) > 0) * 0 + _depuis_sud(m) * s.PAS
                dune = np.exp(-((dsud - 80) / 48.0) ** 2) * (3.8 + 2.6 * np.clip(b1 * 2, -0.5, 1))
                h += (dune * bord).astype(np.float32)
                lagune = (fbm(X, Y, 300, 4, 0.55, g % 20 + 5) > 0.24) & (dsud > 190) & (din > 45)
                lagune &= np.hypot(X - 160, Y + 8710) > 190
                for x_ in (-1950.0, 800.0):             # les deux brèches ouvertes par l'ouragan
                    lagune |= np.abs(X - x_ + fbm(X, Y, 130, 3, 0.6, g % 20 + 2) * 70) < 17
            elif d["genre"] == "dome":                      # la colline de sel au-dessus du marais
                q = np.hypot((WX - 5450) / 620.0, (WY + 7920) / 520.0)
                h += (58 * np.exp(-q ** 2.4) * (1 + 0.3 * b1 + 0.12 * b2) * bord).astype(np.float32)
                lagune = (fbm(X, Y, 230, 4, 0.55, g % 20 + 5) > 0.2) & (q > 1.15) & (din > 60)
            elif d["genre"] == "marais":
                lagune = (np.abs(fbm(WX, WY, 520, 3, 0.55, g % 20 + 5)) < 0.055) | (fbm(X, Y, 260, 4, 0.55, g % 20 + 11) > 0.3)
                lagune &= (din > 35) & (np.hypot(X + 9480, Y + 2250) > 90) & (np.hypot(X + 9200, Y + 2300) > 130)
            elif d["genre"] == "phare":
                h = (0.8 + np.clip(din / 34.0, 0, 1) * (15 + 7 * b1 + 3 * b2)).astype(np.float32)
                lagune = None
            elif d["genre"] == "coquilles":                 # les tertres : des croissants de coquilles
                for x, y, r, haut, cap, ouvert in ((-7300, -8520, 85, 7.0, 0.6, 2.1), (-6900, -8340, 55, 5.5, 3.9, 1.6),
                                                   (-6540, -8610, 110, 8.0, 2.4, 2.4), (-6930, -8740, 60, 3.5, 5.3, 1.8)):
                    rr = np.hypot(WX * 0.25 + X * 0.75 - x, WY * 0.25 + Y * 0.75 - y)
                    a_ = np.abs((np.arctan2(Y - y, X - x) - cap + np.pi) % (2 * np.pi) - np.pi)
                    arc = np.exp(-((rr - r) / (20 + 6 * b2 * 3)) ** 2) * np.clip((ouvert - a_) / 0.6, 0, 1)
                    h += (haut * arc * (1 + 0.35 * b2) * bord).astype(np.float32)
                lagune = (fbm(X, Y, 270, 4, 0.55, g % 20 + 5) > 0.28) & (din > 90) & (h < 2.6)
            else:
                lagune = None
                if d["genre"] == "banc":
                    h = (0.5 + bord * (0.6 + b2 * 0.5) + 0 * cy).astype(np.float32)
            h = np.where(m, h, -30.0).astype(np.float32)
        if d["genre"] == "roches":
            lagune = None
        dout = ndi.distance_transform_edt(~m) * s.PAS
        if d["genre"] not in ("banc", "roches"):            # des îlots autour
            ilot = (dout > 45) & (dout < 300) & (fbm(X, Y, 150, 3, 0.6, g % 40 + 4) > 0.36) & (s.genre[f] == 1)
            h = np.where(ilot, 0.7 + np.clip(fbm(X, Y, 60, 3, 0.6, g % 40 + 6), 0, 1), h).astype(np.float32)
            m = m | ilot
            if lagune is not None:
                lagune = lagune & ~ilot
            dout = ndi.distance_transform_edt(~m) * s.PAS
        fond = np.minimum(-0.6 - dout * 0.045, -0.6).astype(np.float32)
        mer = s.genre[f] == 1
        s.h[f] = np.where(m, h, np.where(mer, np.maximum(s.h[f], np.maximum(fond, -30.0)), s.h[f]))
        s.eau[f] = np.where(m, np.nan, s.eau[f])
        s.genre[f] = np.where(m, 0, s.genre[f])
        if lagune is not None:
            lagune = lagune & m
            s.h[f] = np.where(lagune, -1.2, s.h[f])
            s.eau[f] = np.where(lagune, 0.3, s.eau[f])
            s.genre[f] = np.where(lagune, 5, s.genre[f])
        sec = m & (True if lagune is None else ~lagune)
        s.milieu[f] = np.where(m, 0, s.milieu[f])           # le milieu « iles » est posé à la fin
        s.masques[d["id"]] = (f, sec, m)
        s._peindre(d, f, X, Y, sec, m, g)

    def _peindre(s, d, f, X, Y, sec, m, g):
        h = s.h[f]
        gy, gx = np.gradient(h, s.PAS)
        pente = np.hypot(gx, gy)
        din = ndi.distance_transform_edt(m) * s.PAS
        v1, v2 = fbm(X, Y, 190, 4, 0.55, g % 25 + 2), fbm(X, Y, 45, 3, 0.6, g % 25 + 8)
        base = {"barriere": DUNE, "dome": BOIS, "marais": MARAIS, "phare": LANDE, "coquilles": BOIS, "roches": ROCHE,
                "fort": LANDE, "banc": SABLE}[d["genre"]]
        col = np.zeros(X.shape + (3,), np.float32) + base

        def fondre(couleur, poids):
            nonlocal col
            col = col + (np.array(couleur, np.float32) - col) * np.clip(poids, 0, 1)[..., None]

        if d["genre"] in ("dome", "coquilles"):
            fondre(MARAIS, (2.6 - h) / 1.2)
        fondre(TERRE, (v1 - 0.1) * 3 * (d["genre"] == "dome"))
        fondre(SABLE, (v1 - 0.08) * 4 * (d["genre"] in ("barriere", "fort")))
        plage = (26 - din + v2 * 18) / 14.0
        if d["genre"] in ("phare", "roches"):
            fondre(ROCHE, np.maximum((pente - 0.35) * 2.5, plage))
        else:
            fondre(SABLE, plage * (d["genre"] != "marais"))
        if d["genre"] == "coquilles":
            fondre(COQUILLE, (h - 3.2) / 2.5 * np.clip(0.55 + v2 * 2.2, 0, 0.85))
            fondre(COQUILLE, (16 - din) / 14.0 * (v1 > -0.05))
        if d["genre"] == "barriere":                        # la crête des dunes
            fondre((238, 222, 172), (h - 3.4) / 1.8)
        if d["genre"] == "dome":                            # bois sombre sur les pentes, terre et sel au sommet
            fondre((66, 90, 44), (h - 6) / 9.0)
            fondre((168, 138, 92), (h - 34) / 12.0 + v2 * 0.8 - 0.1)
            fondre((206, 200, 186), (h - 57) / 5.0 + v2 * 2.2 - 0.6)
        om = np.clip(1.0 + v2 * 0.14 + v1 * 0.08, 0.8, 1.2)[..., None]
        s.col[f] = np.where(sec[..., None], np.clip(col * om, 0, 255).astype(np.uint8), s.col[f])
        s.neige[f][..., 0] = np.where(sec, 255, s.neige[f][..., 0])

    def _mer(s):
        """Couleur de la mer autour des îles et au large : turquoise près des côtes, bleu nuit au loin."""
        sec = np.isnan(s.eau)
        dt = ndi.distance_transform_edt(~sec) * s.PAS
        mer = s.genre == 1
        d_neuf = ndi.distance_transform_edt(~(sec & ~s.terre_avant)) * s.PAS
        d_vieux = ndi.distance_transform_edt(~s.terre_avant) * s.PAS
        X = s.X0 + np.arange(s.NX, dtype=np.float32) * s.PAS
        Y = s.Y0 + np.arange(s.NY, dtype=np.float32) * s.PAS
        X, Y = np.meshgrid(X, Y)
        bruit = fbm(X, Y, 1300, 4, 0.55, 259)
        d = np.clip(dt * (0.95 + 1.3 * bruit), 0, None)
        col = np.zeros(d.shape + (3,), np.float32) + (96, 190, 178)
        for couleur, a, b in (((34, 132, 156), 0, 110), ((18, 86, 128), 90, 380), ((10, 48, 88), 330, 1300), ((8, 32, 64), 1200, 2800)):
            t = np.clip((d - a) / (b - a), 0, 1)
            t = (t * t * (3 - 2 * t)).astype(np.float32)[..., None]
            col += (np.array(couleur, np.float32) - col) * t
        # cases à refaire : le large, les abords des îles et l'ancien fondu au bord de la grille
        bord = np.full(d.shape, 0.0, np.float32)
        i0, i1, j0, j1 = s.ps, s.NY - s.pn, s.po, s.NX - s.pe
        ii = np.arange(s.NY)[:, None]
        jj = np.arange(s.NX)[None, :]
        dedans = np.minimum(np.minimum(ii - i0, i1 - 1 - ii), np.minimum(jj - j0, j1 - 1 - jj)) * s.PAS
        bord = np.clip((1600 - dedans) / 500.0, 0, 1).astype(np.float32)
        proche = np.clip((d_vieux - d_neuf) / 250.0 + 0.5, 0, 1).astype(np.float32)
        w = (np.maximum(bord, proche) * mer)[..., None]
        fin = np.clip((1700 - dedans) / 1700.0, 0, 1).astype(np.float32) * (s.genre == 2)   # le fleuve se perd dans la mer
        w = np.maximum(w, fin[..., None])
        ceau = s.ceau.astype(np.float32)
        s.ceau = np.clip(ceau + (col - ceau) * w, 0, 255).astype(np.uint8)
        ecume = np.clip((14 - (dt + fbm(X, Y, 45, 3, 0.6, 258) * 16)) / 10.0, 0, 1) * mer * (d_neuf < 40)
        s.ceau = np.clip(s.ceau + (np.array((226, 240, 238), np.float32) - s.ceau) * (ecume * 0.85)[..., None], 0, 255).astype(np.uint8)

    # ------------------------------------------------------------- végétation, bâti, habitants
    def peupler(s, veg, bati, types, especes, routes, rail, rues):
        """Ajoute la végétation, le bâti et les habitants des îles ; renvoie (veg, bati, villages des îles)."""
        sec = np.isnan(s.eau)
        ajout = []
        for d in s.def_["iles"]:
            f, m, _ = s.masques[d["id"]]
            rng = np.random.default_rng(graine("plantes " + d["id"]))
            din = ndi.distance_transform_edt(m) * s.PAS
            i0, j0 = f[0].start, f[1].start
            for espece, pas_, dens, ech, ou in PLANTES[d["genre"]]:
                ny, nx = int(m.shape[0] * s.PAS / pas_), int(m.shape[1] * s.PAS / pas_)
                gx, gy = np.meshgrid(np.arange(nx), np.arange(ny))
                x = j0 * s.PAS + s.X0 + (gx.ravel() + rng.uniform(0.05, 0.95, nx * ny)) * pas_
                y = i0 * s.PAS + s.Y0 + (gy.ravel() + rng.uniform(0.05, 0.95, nx * ny)) * pas_
                a = np.clip(((y - s.Y0) / s.PAS - i0).round().astype(int), 0, m.shape[0] - 1)
                b = np.clip(((x - s.X0) / s.PAS - j0).round().astype(int), 0, m.shape[1] - 1)
                h, dd = s.h[f][a, b], din[a, b]
                cond = {"rive": (dd < 30), "bas": h < 2.0, "milieu": (h >= 1.2) & (h < 6), "dedans": dd > 45,
                        "haut": h > 4, "dune": (h > 2.6) & (h < 8)}[ou]
                amas = fbm(x.astype(np.float32), y.astype(np.float32), 170, 3, 0.55, graine(espece) % 30)
                ok = m[a, b] & cond & (rng.random(len(x)) < dens * np.clip(0.75 + amas * 2.5, 0, 1.6))
                n = int(ok.sum())
                ajout.append(np.column_stack([np.full(n, especes[espece]), x[ok], y[ok], h[ok],
                                              rng.uniform(ech[0], ech[1], n), rng.uniform(0, 6.283, n)]).astype(np.float32))
        neuf_veg = np.concatenate(ajout)
        ajout_bati = []
        for d in s.def_["iles"]:
            f, m, _ = s.masques[d["id"]]
            for genre, x, y, ang, lx, ly, ht, _ in d["bati"]:
                if genre != "coque" and not sec[s.ij((x, y))]:
                    x, y = s.rivage((x, y), (f, m))
                ajout_bati.append((types[genre], x, y, float(max(s.h[s.ij((x, y))], 0.3)), ang, lx, ly, ht))
        p = neuf_veg[:, 1:3]
        for _, x, y, _, _, lx, ly, _ in ajout_bati:
            neuf_veg = neuf_veg[np.hypot(p[:, 0] - x, p[:, 1] - y) > max(lx, ly) * 0.8 + 6]
            p = neuf_veg[:, 1:3]
        veg = np.concatenate([veg, neuf_veg]).astype(np.float32)
        bati = list(bati) + ajout_bati
        habitants = carte_villages.Villages(SimpleNamespace(X0=s.X0, Y0=s.Y0, PAS=s.PAS, h=s.h, eau=s.eau, routes=routes,
                                                            rail=rail, rues=rues, bati=bati), types, iles=True)
        s.col = np.clip(habitants.peindre(s.col.astype(np.float32)), 0, 255).astype(np.uint8)
        veg, bati = habitants.implanter(veg, bati, especes)
        return veg, bati, habitants

    # ------------------------------------------------------------- débarcadères, sentiers, barques
    def relier(s, pois, habitants):
        """Débarcadères, sentiers de chaque île et route de la barque depuis la grande terre."""
        quais, sentiers, ouvrages, barques, fiches = [], [], [], [], []
        cherche = s._barques()
        centres = {v["id"]: v["xy"] for v in habitants.lieux}
        for d in s.def_["iles"]:
            f, m, tout = s.masques[d["id"]]
            ici = s.rivage(d["debarcadere"], (f, m))
            cote = s.rivage(d["depart"])
            for p, vers in ((ici, cote), (cote, ici)):
                u = _vers_eau(s, p)
                quais.append([[round(float(v), 1) for v in p], [round(float(v), 1) for v in p + u * 34]])
            barques.append({"ile": d["id"], "pts": cherche(cote + _vers_eau(s, cote) * 40, ici + _vers_eau(s, ici) * 40)})
            sec = s.h[f][m]
            fiches.append({"id": d["id"], "nom": d["nom"], "genre": d["genre"], "caractere": d["caractere"],
                           "debarcadere": [round(float(v), 1) for v in ici], "depart": [round(float(v), 1) for v in cote],
                           "aire_km2": round(float(tout.sum()) * s.PAS ** 2 / 1e6, 2),
                           "altitude_max": round(float(sec.max())) if len(sec) else 0,
                           "centre": [round(float(v)) for v in np.array([s.xy(i + f[0].start, j + f[1].start)
                                                                         for i, j in [np.argwhere(tout).mean(axis=0)]])[0]]})
            # sentiers : du débarcadère à tout ce qu'il y a à voir
            buts = [tuple(b[1:3]) for b in d["bati"]]
            buts += [centres[k] for k in centres if m[tuple(np.clip(np.subtract(s.ij(centres[k]), (f[0].start, f[1].start)), 0,
                                                                  np.subtract(m.shape, 1)))]]
            for p in pois:
                i, j = s.ij(p["xy"])
                if f[0].start <= i < f[0].stop and f[1].start <= j < f[1].stop and tout[i - f[0].start, j - f[1].start]:
                    buts.append(p["xy"])
            for pts, eau_ in s._sentiers(f, m, tout, ici, buts):
                sentiers.append({"rang": "sentier", "zone": ZONE, "pts": pts})
                for a, n in eau_:
                    ouvrages.append({"type": "passerelle", "zone": ZONE, "longueur": n, "xy": a})
        # le sentier sur le sol
        im = Image.new("L", (s.NX, s.NY), 0)
        dr = ImageDraw.Draw(im)
        for t in sentiers:
            dr.line([((p[0] - s.X0) / s.PAS, (p[1] - s.Y0) / s.PAS) for p in t["pts"]], fill=200, width=1)
        w = (np.asarray(im).astype(np.float32) / 255.0 * np.isnan(s.eau))[..., None]
        s.col = np.clip(s.col + (np.array((180, 148, 108), np.float32) - s.col) * w, 0, 255).astype(np.uint8)
        return quais, sentiers, ouvrages, barques, fiches

    def degager(s, veg, sentiers):
        """Rien ne pousse sur les sentiers des îles."""
        pts = []
        for t in sentiers:
            p = np.asarray(t["pts"], float)[:, :2]
            for a, b in zip(p[:-1], p[1:]):
                pts.append(np.linspace(a, b, max(int(np.linalg.norm(b - a) / 2), 2)))
        if not pts:
            return veg
        d, _ = cKDTree(np.concatenate(pts)).query(veg[:, 1:3].astype(float), distance_upper_bound=4.0)
        return veg[~np.isfinite(d)]

    def milieux(s, noms):
        k = noms.index("iles")
        for f, _, tout in s.masques.values():
            s.milieu[f] = np.where(tout, k, s.milieu[f])

    def _sentiers(s, f, m, tout, depart, buts):
        k = 2                                               # pas de 12,8 m
        h = s.h[f][::k, ::k]
        sec = m[::k, ::k]
        passable = tout[::k, ::k]
        P = s.PAS * k
        ny, nx = h.shape
        base = np.arange(ny * nx).reshape(ny, nx)
        I, J, W = [], [], []
        for di, dj in ((0, 1), (1, 0), (1, 1), (1, -1)):
            a = base[max(0, -di):ny - max(0, di), max(0, -dj):nx - max(0, dj)]
            b = base[max(0, di):ny + min(0, di), max(0, dj):nx + min(0, dj)]
            a, b = a.ravel(), b.ravel()
            d = P * math.hypot(di, dj)
            ok = passable.ravel()[a] & passable.ravel()[b]
            pente = np.abs(h.ravel()[a] - h.ravel()[b]) / d
            cout = d * (1 + 6 * pente ** 2 + 5 * (~sec.ravel()[a] | ~sec.ravel()[b]))
            I += [a[ok], b[ok]]
            J += [b[ok], a[ok]]
            W += [cout[ok], cout[ok]]
        G = csr_matrix((np.concatenate(W), (np.concatenate(I), np.concatenate(J))), shape=(ny * nx, ny * nx))
        x0, y0 = s.X0 + f[1].start * s.PAS, s.Y0 + f[0].start * s.PAS
        ou = np.argwhere(passable)

        def noeud(p):
            d = np.hypot(x0 + ou[:, 1] * P - p[0], y0 + ou[:, 0] * P - p[1])
            i, j = ou[int(np.argmin(d))]
            return int(base[i, j])

        net = {noeud(depart)}
        traces = []
        reste = [noeud(b) for b in buts]
        while reste:
            dist, pred, _ = dijkstra(G, directed=False, indices=list(net), return_predecessors=True, min_only=True)
            atteints = [r for r in reste if np.isfinite(dist[r])]
            if not atteints:
                break
            but = min(atteints, key=lambda r: dist[r])
            reste.remove(but)
            chemin = [but]
            while chemin[-1] not in net and pred[chemin[-1]] >= 0:
                chemin.append(int(pred[chemin[-1]]))
            if len(chemin) < 2:
                continue
            net.update(chemin)
            chemin = chemin[::-1]
            pts, eaux, mouille = [], [], []
            for q in chemin:
                i, j = divmod(q, nx)
                p = [round(float(x0 + j * P), 1), round(float(y0 + i * P), 1), round(float(max(h[i, j], 0.4)), 1)]
                pts.append(p)
                if not sec[i, j]:
                    mouille.append(p[:2])
                elif mouille:
                    eaux.append((mouille[len(mouille) // 2], int(len(mouille) * P)))
                    mouille = []
            traces.append((pts, eaux))
        return traces

    def _barques(s):
        """Renvoie une fonction (a, b) -> tracé sur l'eau (grille de 64 m)."""
        k = 10
        eau = ~np.isnan(s.eau[::k, ::k])
        cote = ndi.distance_transform_edt(eau)
        ny, nx = eau.shape
        P = s.PAS * k
        base = np.arange(ny * nx).reshape(ny, nx)
        I, J, W = [], [], []
        for di, dj in ((0, 1), (1, 0), (1, 1), (1, -1)):
            a = base[max(0, -di):ny - max(0, di), max(0, -dj):nx - max(0, dj)].ravel()
            b = base[max(0, di):ny + min(0, di), max(0, dj):nx + min(0, dj)].ravel()
            ok = eau.ravel()[a] & eau.ravel()[b]
            cout = P * math.hypot(di, dj) * (1 + 2.0 * (cote.ravel()[a] < 2))
            I += [a[ok], b[ok]]
            J += [b[ok], a[ok]]
            W += [cout[ok], cout[ok]]
        G = csr_matrix((np.concatenate(W), (np.concatenate(I), np.concatenate(J))), shape=(ny * nx,) * 2)
        ou = np.argwhere(eau)

        def noeud(p):
            d = np.hypot(s.X0 + ou[:, 1] * P - p[0], s.Y0 + ou[:, 0] * P - p[1])
            i, j = ou[int(np.argmin(d))]
            return int(base[i, j])

        def trace(a, b):
            na, nb = noeud(a), noeud(b)
            _, pred = dijkstra(G, directed=False, indices=na, return_predecessors=True)
            q, chemin = nb, []
            while q >= 0 and q != na:
                i, j = divmod(q, nx)
                chemin.append((s.X0 + j * P, s.Y0 + i * P))
                q = int(pred[q])
            pts = np.array([a] + chemin[::-1][1:-1] + [b], float)
            for _ in range(6):                              # adoucir
                if len(pts) > 2:
                    pts[1:-1] = (pts[:-2] + 2 * pts[1:-1] + pts[2:]) / 4
            return np.round(pts, 1).tolist()

        return trace


def _depuis_sud(m):
    """Pour chaque case de l'île, le nombre de cases de terre jusqu'au rivage sud."""
    d = np.zeros(m.shape, np.float32)
    cours = np.zeros(m.shape[1], np.float32)
    for i in range(m.shape[0]):
        cours = np.where(m[i], cours + 1, 0)
        d[i] = cours
    return d


def _vers_eau(s, p):
    """Direction (unité) du rivage vers l'eau."""
    f = s.fenetre([p], 80)
    mouille = ~np.isnan(s.eau[f])
    ii, jj = np.nonzero(mouille)
    if not len(ii):
        return np.array((0.0, -1.0))
    u = np.array((s.X0 + (jj.mean() + f[1].start) * s.PAS - p[0], s.Y0 + (ii.mean() + f[0].start) * s.PAS - p[1]))
    return u / max(np.linalg.norm(u), 1e-6)
