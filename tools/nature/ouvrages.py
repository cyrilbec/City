"""Ce que les règles de semis ne placent pas : arbres choisis et bosquets, clôtures (piquets et fils), mare, ville de
chiens de prairie, pistes à ornières. Tout est posé sur le sol du secteur.
"""
import numpy as np

from nature.semis import bruit, graine_de, hache
from nature.terrain import resserre


def arbres(secteur, t):
    """[(modèle, x, y, z, angle, échelle, rayon du tronc)] : les arbres nommés puis les bosquets."""
    res = []
    for a in secteur.get("arbres", []):
        res.append((a["modele"], a["xy"][0], a["xy"][1], a["echelle"], np.radians(a.get("cap_deg", 0.0)), a.get("tronc_m", 1.0) / 2))
    choisis = [(a.get("enfonce", 0.12), a.get("z_de")) for a in secteur.get("arbres", [])]
    for n, b in enumerate(secteur.get("bosquets", [])):
        g = graine_de(secteur["graine"], "bosquet", n)
        cum = np.cumsum([w for _, w in b["modeles"]], dtype=float)
        pris, k = [], 0
        while len(pris) < b["n"] and k < 400:
            h = [float(hache(n, k, g, q)) for q in range(1, 7)]
            k += 1
            r, a = b["rayon"] * np.sqrt(h[0]), h[1] * 2 * np.pi
            x, y = b["xy"][0] + r * np.cos(a), b["xy"][1] + r * np.sin(a)
            e = b["echelle"][0] + (b["echelle"][1] - b["echelle"][0]) * h[2]
            if any(np.hypot(x - p[0], y - p[1]) < b["ecart"] * (0.7 + 0.3 * e) for p in pris) or float(t.chemin(x, y)) < 2.5:
                continue
            pris.append((x, y))
            m = b["modeles"][int(np.searchsorted(cum / cum[-1], h[3], side="right"))][0]
            res.append((m, x, y, e, h[4] * 2 * np.pi, 0.45 * e))
    for n, c in enumerate(secteur.get("haies", [])):                      # alignements irréguliers d'arbustes et de jeunes arbres
        g = graine_de(secteur["graine"], "haie", n)
        cum = np.cumsum([w for _, w in c["modeles"]], dtype=float)
        P = resserre(c["pts"], c["pas"])
        for k, (x, y) in enumerate(P):
            h = [float(hache(n, k, g, q)) for q in range(1, 7)]
            if h[5] < c.get("trous", 0.2):
                continue
            x, y = x + (h[0] - 0.5) * c.get("ecart", 3.0), y + (h[1] - 0.5) * c.get("ecart", 3.0)
            if float(t.chemin(x, y)) < 2.5:
                continue
            m = c["modeles"][int(np.searchsorted(cum / cum[-1], h[3], side="right"))][0]
            e = c["echelle"][0] + (c["echelle"][1] - c["echelle"][0]) * h[2]
            res.append((m, x, y, e, h[4] * 2 * np.pi, 0.4 * e))
    # « z_de » : un objet long (tronc couché) se pose à la moyenne du sol en ces points, pas à celui de son centre
    z = []
    for k, (m, x, y, e, cap, r) in enumerate(res):
        enfonce, points = choisis[k] if k < len(choisis) else (0.12, None)
        sol = float(np.mean([t.z(*p) for p in points])) if points else float(t.z(x, y))
        z.append(sol - enfonce)
    return [(m, float(x), float(y), z_, float(cap), float(e), float(r)) for (m, x, y, e, cap, r), z_ in zip(res, z)]


def clotures(secteur, t):
    """Piquets (modèle, x, y, z, angle, échelle) et fils (lignes 3D) ; là où la clôture croise un chemin, une barrière : deux
    gros poteaux et pas de fil."""
    piquets, fils = [], []
    for n, c in enumerate(secteur.get("clotures", [])):
        g = graine_de(secteur["graine"], "cloture", n)
        P = resserre(c["pts"], 0.25)
        libre = t.chemin(P[:, 0], P[:, 1]) > 0.35
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        # piquets réguliers, puis les poteaux aux bords des passages
        rangs, suivant = [], 0.0
        for i in range(len(P)):
            bord = libre[i] and ((i and not libre[i - 1]) or (i + 1 < len(P) and not libre[i + 1]))
            if bord:
                if rangs and s[i] - s[rangs[-1][0]] < c["pas"] * 0.45 and rangs[-1][1] != "nat_poteau_barriere":
                    rangs.pop()
                rangs.append((i, "nat_poteau_barriere"))
                suivant = s[i] + c["pas"]
            elif libre[i] and s[i] >= suivant:
                rangs.append((i, "nat_piquet_a" if float(hache(n, i, g, 1)) < 0.6 else "nat_piquet_b"))
                suivant = s[i] + c["pas"] * (0.9 + 0.2 * float(hache(n, i, g, 2)))
        for k, (i, m) in enumerate(rangs):
            x, y = P[i]
            cap = float(hache(n, i, g, 3)) * 2 * np.pi
            e = 0.9 + 0.2 * float(hache(n, i, g, 4))
            piquets.append((m, float(x), float(y), float(t.z(x, y)) - 0.06, cap, e))
        for hz in c["fils"]:
            ligne = []
            for k, (i, m) in enumerate(rangs):
                if ligne and not libre[rangs[k - 1][0]:i + 1].all():
                    fils.append(ligne)
                    ligne = []
                x, y = P[i]
                ligne.append([float(x), float(y), float(t.z(x, y)) + hz])
            fils.append(ligne)
    return piquets, [f for f in fils if len(f) > 1]


def mares(secteur, t):
    """Niveau et contour de chaque mare : le bord est là où le sol repasse au-dessus de l'eau."""
    res = []
    for m in secteur.get("mares", []):
        x, y = m["xy"]
        niveau = float(t.z(x, y)) + m["profondeur"]
        a = np.linspace(0, 2 * np.pi, 72, endpoint=False)
        r = np.arange(0.5, m["rayon"] * 1.8, 0.25)
        px, py = x + np.outer(r, np.cos(a)), y + np.outer(r, np.sin(a))
        dehors = t.z(px, py) >= niveau
        premier = np.where(dehors.any(axis=0), r[dehors.argmax(axis=0)], r[-1])
        rayons = np.minimum(premier, m["rayon"] * (1 + 0.45 * bruit(x + 9 * np.cos(a), y + 9 * np.sin(a), 4.0, 77, 3)))
        contour = [[float(x + d * np.cos(q)), float(y + d * np.sin(q)), niveau] for d, q in zip(rayons, a)]
        res.append({"nom": m["nom"], "xy": m["xy"], "niveau": niveau, "contour": contour, "rayon_max": float(rayons.max())})
    return res


def profondeur(mares_, t, x, y):
    """Hauteur d'eau (> 0 : noyé) aux points ; négative hors des mares."""
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    p = np.full(x.shape, -1.0)
    for m in mares_:
        d = np.hypot(x - m["xy"][0], y - m["xy"][1])
        p = np.where(d < m["rayon_max"] + 0.6, np.maximum(p, m["niveau"] - t.z(x, y)), p)
    return p


def colonies(secteur, t):
    """Buttes des chiens de prairie, et le sommet de chacune (où les bêtes se tiennent)."""
    buttes, sommets = [], []
    hauts = {"nat_butte_chiens_a": 0.36, "nat_butte_chiens_b": 0.24}
    for n, c in enumerate(secteur.get("colonies", [])):
        g = graine_de(secteur["graine"], "colonie", n)
        cum = np.cumsum([w for _, w in c["modeles"]], dtype=float)
        pris, k = [], 0
        while len(pris) < c["buttes"] and k < 600:
            h = [float(hache(n, k, g, q)) for q in range(1, 7)]
            k += 1
            r, a = c["rayon"] * h[0] ** 0.6, h[1] * 2 * np.pi
            x, y = c["xy"][0] + r * np.cos(a), c["xy"][1] + r * np.sin(a)
            if any(np.hypot(x - p[0], y - p[1]) < 3.6 for p in pris) or float(t.chemin(x, y)) < 2.0:
                continue
            pris.append((x, y))
            m = c["modeles"][int(np.searchsorted(cum / cum[-1], h[2], side="right"))][0]
            e = 0.8 + 0.45 * h[3]
            z = float(t.z(x, y))
            buttes.append((m, float(x), float(y), z - 0.05, h[4] * 2 * np.pi, e))
            sommets.append([float(x), float(y), z - 0.05 + hauts[m] * e])
    return buttes, sommets


def pistes(secteur, t):
    """Lignes des pistes carrossables dans le secteur, posées sur le sol, un point par mètre."""
    cfg = secteur.get("pistes")
    if not cfg:
        return []
    x0, y0, x1, y1 = secteur["boite"]
    res = []
    for L in t.lignes:
        if L["genre"] not in cfg["genres"]:
            continue
        p = resserre(L["pts"], 1.0)
        dedans = (p[:, 0] > x0 - 90) & (p[:, 0] < x1 + 90) & (p[:, 1] > y0 - 90) & (p[:, 1] < y1 + 90)
        debut = None
        for i, d in enumerate(np.append(dedans, False)):
            if d and debut is None:
                debut = i
            elif not d and debut is not None:
                q = p[debut:i]
                debut = None
                if len(q) > 3:
                    res.append({"genre": L["genre"], "largeur": cfg["largeur"], "ornieres": cfg["ornieres"],
                                "pts": np.column_stack([q, t.z(q[:, 0], q[:, 1])]).round(3).tolist()})
    return res
