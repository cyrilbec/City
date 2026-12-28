"""Ce que le rendu Blender lit sans scipy : sol fin (hauteurs et couleurs), terrain d'alentour, lointains, points de vue.
La couleur du sol sert aussi de référence à la matière de terrain du jeu (herbe, terre, boue, coulées vues de loin).
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from nature import semis
from nature.semis import bruit

RACINE = Path(__file__).resolve().parents[2]
FLEURS = {"lupin": (0.075, 0.085, 0.36), "coreopsis": (0.66, 0.42, 0.006), "rudbeckie": (0.55, 0.19, 0.006), "marguerite": (0.50, 0.48, 0.40)}


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def mel(a, b, w):
    w = np.asarray(w)[..., None]
    return a * (1 - w) + np.asarray(b) * w


def aires(ctx, X, Y, nom, g=3):
    w = np.zeros(X.shape)
    for a in ctx.aires.get(nom, []):
        w = np.maximum(w, semis.aire(X, Y, a, g))
    return w


def couleurs(r, X, Y, fleurs=1.0):
    """(albédo linéaire, part de terre nue) aux points. fleurs : 1 = coulées peintes (vues de loin), près de 0 = sol sous les fleurs."""
    t, ctx = r["t"], r["ctx"]
    n1, n2, n3 = bruit(X, Y, 23.0, 501, 3), bruit(X, Y, 5.0, 502, 3), bruit(X, Y, 1.3, 503, 2)
    col = mel(np.zeros(X.shape + (3,)) + (0.070, 0.102, 0.022), (0.145, 0.160, 0.040), np.clip(n1 * 1.3 + 0.4, 0, 1))
    col = mel(col, (0.23, 0.175, 0.070), np.clip(n2 * 1.7 - 0.1, 0, 1) * 0.75)           # herbe sèche de l'an passé
    col = mel(col, (0.16, 0.20, 0.045), aires(ctx, X, Y, "pature") * 0.8)
    if fleurs < 0.2:                        # de près, entre les brins : chaume, litière et ombre, pas du vert
        col = mel(col, (0.085, 0.066, 0.030), np.clip(0.55 + n2 * 0.6 + n3 * 0.4, 0.2, 0.85))
    terre = np.zeros(X.shape)
    nom, force = r["taches"].lire(X, Y)
    w = force * (1 - aires(ctx, X, Y, "sous_chene")) * (1 - aires(ctx, X, Y, "colonie")) * (1 - 0.85 * aires(ctx, X, Y, "pature"))
    for k, f in enumerate(r["taches"].noms):
        col = mel(col, FLEURS[f], np.where(nom == k, w, 0) * np.clip(0.34 + n3 * 0.9 + n2 * 0.55 + bruit(X, Y, 2.3, 505, 2) * 0.5, 0.03, 0.66) * fleurs)

    def nu(c, w):
        nonlocal col, terre
        col = mel(col, c, w)
        terre = terre * (1 - w) + w

    nu((0.11, 0.075, 0.032), aires(ctx, X, Y, "sous_chene") * np.clip(0.55 + n2 + n3 * 0.5, 0, 1) * 0.85)
    nu((0.30, 0.19, 0.085), aires(ctx, X, Y, "colonie") * np.clip(0.42 + n1 * 0.9 + n2 * 1.3 + n3 * 0.5, 0, 0.92))       # terre pelée par plaques
    nu((0.34, 0.22, 0.095), aires(ctx, X, Y, "souilles"))
    nu((0.115, 0.078, 0.038), aires(ctx, X, Y, "boue_mare") * np.clip(0.8 + n2, 0, 1))
    prof = r["eau"](X, Y)
    nu((0.055, 0.042, 0.022), np.clip((prof + 0.10) * 6, 0, 1))
    # chemins : terre claire au bord mangé par l'herbe ; la route plus large et plus marquée
    for genre, c in (("route", (0.34, 0.22, 0.095)), ("chemin", (0.34, 0.22, 0.095)), ("sentier", (0.33, 0.22, 0.10)), ("sente", (0.24, 0.19, 0.075))):
        if genre not in t.chemins:
            continue
        d = t.chemin(X, Y, genre) + n2 * 0.35 + n3 * 0.2
        if genre == "route":                  # accotements : terre et herbe rase mêlées, la piste nette au milieu
            nu(c, np.clip((0.0 - d) / 1.2, 0, 1) * np.clip(0.15 + n2 * 1.3 + n3, 0, 1) * 0.55)
            nu(c, np.clip((-2.3 - d) / 0.9, 0, 1) * 0.95)
        else:
            nu(c, np.clip((-0.02 - d - bruit(X, Y, 0.45, 504, 2) * 0.34) / 0.10, 0, 1) * (0.55 if genre == "sente" else 0.92))
    col *= (1 + n3 * 0.22)[..., None]
    return col, np.clip(terre, 0, 1)


def couleurs_libres(secteur, r, X, Y, p):
    """Le sol décrit par le secteur (clé « sol_rendu ») : fond à deux tons, plaques par bruit, aires nommées, chemins."""
    t, ctx = r["t"], r["ctx"]
    n1, n2, n3 = bruit(X, Y, 23.0, 501, 3), bruit(X, Y, 5.0, 502, 3), bruit(X, Y, 1.3, 503, 2)
    col = mel(np.zeros(X.shape + (3,)) + p["base"][0], p["base"][1], np.clip(n1 * 1.3 + 0.5, 0, 1))
    terre = np.zeros(X.shape)

    def pose(c, w, part):
        nonlocal col, terre
        col = mel(col, c, w)
        terre = terre * (1 - w) + w * part

    for k, q in enumerate(p.get("taches", [])):
        b = bruit(X, Y, q["echelle"], 520 + k, 3) + n3 * 0.35
        pose(q["couleur"], np.clip((b - q.get("seuil", 0.0)) * 2.5, 0, 1) * q.get("part", 1.0), q.get("terre", 0.0))
    for nom, q in p.get("aires", {}).items():
        pose(q["couleur"], aires(ctx, X, Y, nom) * np.clip(0.7 + n2 * 0.6 + n3 * 0.4, 0, 1) * q.get("part", 1.0), q.get("terre", 0.0))
    pose((0.045, 0.036, 0.022), np.clip((r["eau"](X, Y) + 0.10) * 6, 0, 1), 1.0)
    for genre, q in p.get("chemins", {}).items():
        if genre not in t.chemins:
            continue
        d = t.chemin(X, Y, genre) + n2 * 0.35 + n3 * 0.2
        pose(q["couleur"], np.clip((0.05 - d - bruit(X, Y, 0.45, 504, 2) * 0.34) / 0.22, 0, 1) * q.get("part", 0.92), q.get("terre", 1.0))
    col *= (1 + n3 * p.get("grain", 0.22))[..., None]
    return col, np.clip(terre, 0, 1)


def exporter(secteur, r, dossier):
    libre = secteur.get("sol_rendu")
    peindre = (lambda X, Y, f: couleurs_libres(secteur, r, X, Y, libre)) if libre else (lambda X, Y, f: couleurs(r, X, Y, f))
    d = dossier / "rendu"
    d.mkdir(parents=True, exist_ok=True)
    t = r["t"]
    x0, y0, x1, y1 = secteur["boite"]
    m = 130.0
    fx0, fy0, fx1, fy1 = x0 - m, y0 - m, x1 + m, y1 + m
    xs, ys = np.arange(fx0, fx1 + 0.5, 1.0), np.arange(fy0, fy1 + 0.5, 1.0)
    X, Y = np.meshgrid(xs, ys)
    z = t.z(X, Y)
    px = 0.4
    cx, cy = np.arange(fx0 + px / 2, fx1, px), np.arange(fy0 + px / 2, fy1, px)
    CX, CY = np.meshgrid(cx, cy)
    for fichier, f in (("sol.png", 0.07), ("sol_loin.png", 1.0)):          # de près le sol sous les fleurs, de loin les coulées
        col, terre = peindre(CX, CY, f)
        img = np.round(np.dstack([srgb(col), terre]) * 255).astype(np.uint8)[::-1]        # nord en haut
        Image.fromarray(img, "RGBA").save(d / fichier)
    # alentour : le terrain du socle à 8 m, jusqu'à 250 m ; lointains : la carte entière à 24 m
    ax, ay = np.arange(fx0 - 120, fx1 + 121, 8.0), np.arange(fy0 - 120, fy1 + 121, 8.0)
    AX, AY = np.meshgrid(ax, ay)
    az = t.z(AX, AY)
    ac, _ = peindre(AX, AY, 0.25)
    monde = json.loads((RACINE / "out/carte/monde.json").read_text(encoding="utf-8"))
    carte = np.load(RACINE / "out/carte/monde.npz")
    X0, Y0, P = *monde["boite"][:2], monde["pas"]
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    bx, by = np.arange(mx - 4200, mx + 4200, 24.0), np.arange(my - 3600, my + 5200, 24.0)
    BX, BY = np.meshgrid(bx, by)
    ij = [(BY - Y0) / P, (BX - X0) / P]
    bz = ndi.map_coordinates(carte["h"].astype(np.float64), ij, order=1, mode="nearest")
    bc = np.stack([ndi.map_coordinates(carte["sol"][..., k].astype(np.float32), ij, order=1, mode="nearest") for k in range(3)], -1) / 255.0
    bc = bc ** 2.2
    bc = mel(bc, bc.mean(axis=-1, keepdims=True), np.full(BX.shape, 0.18)) * 0.55        # couleurs de plan : ternies en paysage
    # parcellaire : prés verts, foins, friches brunes, d'une parcelle à l'autre
    u, v = BX * 0.94 + BY * 0.34 + bruit(BX, BY, 400.0, 613, 2) * 120, -BX * 0.34 + BY * 0.94 + bruit(BX, BY, 400.0, 614, 2) * 120
    case_ = semis.hache(np.floor(u / 210.0).astype(np.int64) + 500, np.floor(v / 150.0).astype(np.int64) + 500, semis.graine_de(secteur["graine"], "parcelles"), 1)
    bas = np.clip(1.0 - (np.hypot(*np.gradient(bz, 24.0)) - 0.12) * 5.0, 0, 1)
    for a_, b_, c_ in ((0.0, 0.28, (0.055, 0.095, 0.022)), (0.28, 0.46, (0.22, 0.17, 0.060)), (0.46, 0.60, (0.11, 0.075, 0.038)), (0.60, 0.72, (0.11, 0.15, 0.035))):
        bc = mel(bc, c_, ((case_ >= a_) & (case_ < b_)) * bas * 0.75)
    gy, gx = np.gradient(bz, 24.0)
    pente = np.hypot(gx, gy)
    bc = mel(bc, (0.11, 0.095, 0.08), np.clip((pente - 0.35) * 2.2, 0, 1))
    bc = mel(bc, (0.55, 0.58, 0.64), np.clip((bz - 980 + bruit(BX, BY, 180.0, 611, 3) * 260) / 220, 0, 1) * np.clip(1.6 - pente, 0, 1))
    bc *= (1 + bruit(BX, BY, 90.0, 612, 4) * 0.45)[..., None]
    violet = np.clip((bc[..., 2] - 0.55 * bc[..., 1]) / (bc[..., 1] + 1e-6) * 2.0, 0, 1)           # pas de prés violets vus de loin
    bc = mel(bc, bc * np.array((1.0, 1.05, 0.45)), violet)
    bois_ = np.clip((bruit(BX, BY, 160.0, 615, 4) - 0.02) * 4.0, 0, 1) * np.clip(1.0 - (bz - 860) / 160, 0, 1)    # bois et fourrés
    bc = mel(bc, (0.020, 0.036, 0.013), bois_ * (0.55 + 0.45 * np.clip(bruit(BX, BY, 30.0, 616, 2) * 2 + 0.5, 0, 1)))
    rav = np.clip((ndi.uniform_filter(bz, 7) - bz) / 9.0, -1, 1)                                 # creux sombres, crêtes claires
    bc *= (1 - 0.45 * rav + bruit(BX, BY, 45.0, 617, 3) * 0.35 * np.clip((pente - 0.15) * 4, 0, 1))[..., None]
    dist = np.maximum(np.maximum(ax[0] + 24 - BX, BX - ax[-1] + 24), np.maximum(ay[0] + 24 - BY, BY - ay[-1] + 24))
    bz = np.where(dist < 0, bz - 12.0, bz - 0.8)
    if libre and "lointains" in libre:                                    # versants boisés et roche des parois
        q = libre["lointains"]
        bc = mel(np.zeros(BX.shape + (3,)) + q["bois"][0], q["bois"][1], np.clip(bruit(BX, BY, 140.0, 615, 4) * 1.5 + 0.5, 0, 1))
        bc = mel(bc, q["roche"], np.clip((pente - q.get("pente_roche", 1.0)) * 2.5, 0, 1))
        bc *= (1 + bruit(BX, BY, 30.0, 616, 3) * 0.6)[..., None]
    eau = ndi.map_coordinates(np.nan_to_num(carte["eau"], nan=-999.0).astype(np.float64), ij, order=0, mode="nearest")
    bc[eau > -900] = (0.05, 0.09, 0.14)
    bz = np.where(eau > -900, np.maximum(bz, eau), bz)
    # bande d'herbe entre les ornières : des touffes rases, partie de la piste
    bande = []
    g = semis.graine_de(secteur["graine"], "bande")
    for n, p in enumerate(r["pistes"]):
        q = np.array(p["pts"])
        for i in range(len(q) - 1):
            for k in range(3):
                h = [float(semis.hache(n * 100000 + i, k, g, j)) for j in (1, 2, 3, 4)]
                if h[0] > 0.85:
                    continue
                a, b = q[i], q[i + 1]
                u = (b - a)[:2] / (np.linalg.norm((b - a)[:2]) + 1e-9)
                c = a[:2] + u * (k + h[1]) / 3 + np.array((-u[1], u[0])) * (h[2] - 0.5) * 0.55
                if fx0 < c[0] < fx1 and fy0 < c[1] < fy1:
                    bande.append([c[0], c[1], float(t.z(c[0], c[1])) + 0.088, h[3] * 6.283, 0.55 + 0.35 * h[3]])
    vues = {}
    for nom, v in secteur.get("vues", {}).items():
        de = [v["de"][0], v["de"][1], float(t.z(*v["de"])) + v.get("h", 1.7)]
        vers = [v["vers"][0], v["vers"][1], float(t.z(*v["vers"][:2])) + v["vers"][2]]
        vues[nom] = {"de": de, "vers": vers, "focale": v.get("focale", 32), "exposition": v.get("exposition", 0.0)}
        for cle in ("rebonds", "brume"):
            if cle in v:
                vues[nom][cle] = v[cle]
    np.savez_compressed(d / "sol.npz", z=z.astype(np.float32), fine=np.array([fx0, fy0, fx1, fy1]), az=(az - 0.05).astype(np.float32),
                        ac=ac.astype(np.float32), al=np.array([ax[0], ay[0], 8.0]), bz=bz.astype(np.float32), bc=bc.astype(np.float32),
                        bl=np.array([bx[0], by[0], 24.0]), bande=np.array(bande, np.float32))
    (d / "vues.json").write_text(json.dumps(vues, indent=1), encoding="utf-8")
