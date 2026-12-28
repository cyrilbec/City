"""Contrôles chiffrés de la voie, sur ce qui est réellement exporté (moins d'une minute).

    python tools/voie_controle.py [--carte out/relief/p23] [--voie out/voie] [--processus 4]

Pente et rayon, gabarit libre (terrain, ouvrages, gares), voie ni en l'air ni enterrée, appuis des viaducs, cases de terrain
retirées, budgets de triangles, déterminisme. Code 1 si un contrôle échoue. Relancer socle_voie.py avant si la carte a changé.
"""
import argparse
import hashlib
import sys
import tempfile
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
import socle_voie as sv  # noqa: E402
import voie_maillages as vm  # noqa: E402

GAB_D, GAB_BAS, GAB_HAUT = 1.30, 0.50, sv.RAIL_H + 3.9
V = None
DOSSIER = None


def _init(carte, voie):
    global V, DOSSIER
    V, DOSSIER = sv.charger(carte), Path(voie)
    vm.bornes_tunnels(DOSSIER)


def triangles(M):
    res = []
    for lots in M.lots.values():
        for P, _, _ in lots:
            for i in range(1, P.shape[1] - 1):
                res.append(P[:, [0, i, i + 1]])
    return np.concatenate(res) if res else np.zeros((0, 3, 3))


def echantillons(T, pas=0.45):
    """Points serrés sur les triangles."""
    cote = np.max(np.linalg.norm(T - np.roll(T, 1, axis=1), axis=2), axis=1)
    n = np.clip(np.ceil(cote / pas).astype(int), 1, 48)
    pts, qui = [], []
    for k in np.unique(n):
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1))
        g = (i + j) <= k
        a, b = i[g] / k, j[g] / k
        S = T[n == k]
        pts.append((S[:, None, 0] + a[None, :, None] * (S[:, None, 1] - S[:, None, 0]) + b[None, :, None] * (S[:, None, 2] - S[:, None, 0])).reshape(-1, 3))
    return np.concatenate(pts) if pts else np.zeros((0, 3))


def dans_gabarit(P):
    """Indices des points de P (coordonnées de la carte) dans le gabarit d'une des lignes, et l'abscisse/ligne touchées."""
    res = []
    for l in V.lignes:
        d2, _ = l.arbre.query(P[:, :2], distance_upper_bound=GAB_D + 0.8)
        k = np.flatnonzero(np.isfinite(d2))
        if not len(k):
            continue
        s, lat, _ = l.projeter(P[k, :2])
        pos = l.en(s)[0]
        h = P[k, 2] - pos[:, 2]
        loin = np.hypot(*(P[k, :2] - pos[:, :2]).T)
        sel = (np.abs(lat) < GAB_D - 0.02) & (loin < GAB_D) & (h > GAB_BAS) & (h < GAB_HAUT - 0.02)
        sel &= ~((np.abs(lat) < 0.16) & (h < 0.62))                              # la crémaillère
        for _, _, x, y, _, _ in V.journal["raccords"]:                            # jonction : les rails de l'autre voie, sans aiguillage
            sel &= ~((h < 0.62) & (np.hypot(P[k, 0] - x, P[k, 1] - y) < 20.0))
        res += [(int(k[i]), l.k, float(s[i]), float(lat[i]), float(h[i])) for i in np.flatnonzero(sel)]
    return res


def controle_bloc(ident):
    meta, tab = vm.lire_bloc(DOSSIER, ident)
    M, Mc, gares = vm.bloc_maillage(meta, tab)
    ox, oy = meta["origine"]
    dec = np.array((ox, oy, 0.0))
    budget = vm.BUDGET_BLOC if meta["portails"] or meta["piles"] or meta["culees"] or meta.get("arches") else vm.BUDGET_ORDINAIRE
    res = {"bloc": ident, "tri": M.triangles(), "budget": budget, "col": Mc.triangles(), "gares": {}, "gene": [], "appuis": []}
    for quoi, G in [("voie", M), ("collision", Mc)] + [("gare " + n, g[0]) for n, g in gares.items()]:
        if not G.triangles():
            continue
        if quoi.startswith("gare "):
            res["gares"][quoi[5:]] = G.triangles()
        T = triangles(G) + dec
        if quoi == "collision":                                  # le plancher de collision est sous le champignon ; les parois du gabarit comptent
            pass
        c = T.mean(1)
        garde = np.zeros(len(T), bool)
        rayon = np.max(np.linalg.norm(T - c[:, None], axis=2), axis=1)
        for l in V.lignes:
            d, i = l.arbre.query(c[:, :2])
            garde |= (d < rayon + GAB_D + 0.5) & (T[..., 2].max(1) > l.p[i, 2] + GAB_BAS - 1.5) & (T[..., 2].min(1) < l.p[i, 2] + GAB_HAUT + 1.5)
        P = echantillons(T[garde])
        vus = dans_gabarit(P)
        if vus:
            pire = max(vus, key=lambda v: GAB_D - abs(v[3]))
            res["gene"].append((quoi, len(vus), pire[1], pire[2], pire[3], pire[4]))
    # appuis : sous chaque pile, de la matière touche le terrain
    if meta["piles"]:
        P = np.concatenate([triangles(M).reshape(-1, 3)]) + dec
        for p in meta["piles"]:
            ch = vm.Chemin(tab[p["cle"]])
            q = ch.at(p["s"])[0][0] + dec
            pres = P[(np.hypot(*(P[:, :2] - q[:2]).T) < 16.0) & (P[:, 2] < q[2] - 1.0)]
            tdir = ch.at(p["s"])[1][0]
            pres = pres[np.abs((pres[:, :2] - q[:2]) @ tdir[:2]) < 2.2]
            ecart = float(np.min(pres[:, 2] - V.sol(pres[:, 0], pres[:, 1]))) if len(pres) else 999.0
            res["appuis"].append((ecart, p["viaduc"], float(p["s"])))
    h = hashlib.sha1()
    for k, lots in sorted(M.lots.items()):
        h.update(k.encode())
        for P, uv, C in lots:
            h.update(np.round(P, 5).tobytes())
            h.update(np.round(C, 5).tobytes())
    res["empreinte"] = h.hexdigest()
    return res


def rayons(l, k=8):
    P = l.p[:, :2]
    a, b, c = P[:-2 * k], P[k:-k], P[2 * k:]
    cr = np.abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0])
    return np.linalg.norm(b - a, axis=1) * np.linalg.norm(c - b, axis=1) * np.linalg.norm(c - a, axis=1) / np.maximum(2 * cr, 1e-9)


def terrain_et_trous(echecs, notes):
    """Voie ni en l'air ni enterrée hors ouvrage ; terrain hors du gabarit partout ; cases retirées cachées par les portails."""
    retirees = set()
    hors = []
    for t in V.tunnels:
        l = V.ligne(t["ligne"])
        for face, sens in ((t["s0"], 1), (t["s1"], -1)):
            p, tg = l.en(face)
            x0, y0 = 2 * int(p[0] // 2) - 20, 2 * int(p[1] // 2) - 20
            X, Y = np.meshgrid(x0 + np.arange(21) * 2.0, y0 + np.arange(21) * 2.0)
            Z = V.modeler(X, Y, V.monde.naturel(X, Y))
            for i, j in zip(*np.nonzero(V.trou(X, Y, Z))):
                retirees.add((int(x0 // 2 + j), int(y0 // 2 + i)))
                for dx, dy in ((0, 0), (2, 0), (0, 2), (2, 2)):
                    w = np.array((X[i, j] + dx, Y[i, j] + dy)) - p[:2]
                    u, d = sens * float(w @ tg), float(-w[0] * tg[1] + w[1] * tg[0])
                    if not (-0.3 <= u <= sv.L_MASSIF + 0.5 and abs(d) <= 7.0):
                        hors.append((t["num"], round(u, 1), round(d, 1)))
    notes.append("cases de terrain retirées : %d, dont coins hors de l'emprise des portails : %d" % (len(retirees), len(hors)))
    if hors:
        echecs.append("cases retirées qui débordent des portails (tunnel, u, d) : %s" % hors[:6])
    for l in V.lignes:
        typ = V.types(l)
        s = np.arange(0.5, l.L, 1.0)
        i = np.clip(np.searchsorted(l.s, s), 0, len(l.s) - 1)
        ty = typ[i]
        pos = l.en(s)[0]
        en_air, enterre, gene = [], [], []
        for d in (-1.8, -1.25, -0.65, 0.0, 0.65, 1.25, 1.8):
            q = l.decale(s, d)
            h = V.sol(q[:, 0], q[:, 1]) - pos[:, 2]
            case = list(zip(np.floor(q[:, 0] / 2).astype(int).tolist(), np.floor(q[:, 1] / 2).astype(int).tolist()))
            vide = np.array([c in retirees for c in case])
            gene.append((abs(d) < GAB_D) & (h > GAB_BAS) & (h < np.where(ty == sv.TUNNEL, 5.4, GAB_HAUT)) & ~vide)
            en_air.append((ty == sv.SOL) & (h < -0.45) & (abs(d) < 1.3))
            enterre.append((ty == sv.SOL) & (h > 0.32) & (abs(d) < 1.3) & ~vide)
        nom = "ligne %d" % l.k
        for lib, m in (("terrain dans le gabarit", gene), ("voie en l'air (terrain à plus de 45 cm sous la plate-forme)", en_air),
                       ("voie enterrée (terrain à plus de 32 cm au-dessus)", enterre)):
            m = np.any(m, axis=0)
            pl = sv.plages(m)
            notes.append("%s, %s : %d m" % (nom, lib, int(m.sum())))
            if pl:
                echecs.append("%s, %s : %d passages, ex. %s" % (nom, lib, len(pl), ["s %.0f-%.0f (xy %.0f, %.0f)" % (s[a], s[b], *pos[a, :2]) for a, b in pl[:4]]))
        mouille = (ty == sv.SOL) & V.monde.mouille(pos[:, 0], pos[:, 1])
        sous = mouille & (pos[:, 2] - V.monde.niveau(pos[:, 0], pos[:, 1]) < 0.3)
        if sous.any():
            echecs.append("%s : voie au sol dans l'eau sur %d m" % (nom, int(sous.sum())))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--carte", default=str(RACINE / "out" / "relief" / "p23"))
    a.add_argument("--voie", default=str(RACINE / "out" / "voie"))
    a.add_argument("--processus", type=int, default=4)
    o = a.parse_args()
    t0 = time.time()
    echecs, notes = [], []
    _init(o.carte, o.voie)
    for l in V.lignes:
        g, R = np.abs(l.pente), rayons(l)
        nom = "ligne %d (%s)" % (l.k, "montagne" if l.montagne else "plaine")
        i = int(np.argmin(R))
        notes.append("%s : %.0f m, pente max %.2f %%, rayon min %.1f m" % (nom, l.L, 100 * g.max(), R.min()))
        if g.max() > sv.PENTE_MAX + 0.003:
            echecs.append("%s : pente %.1f %% > %.0f %% (xy %.0f, %.0f)" % (nom, 100 * g.max(), 100 * sv.PENTE_MAX, *l.p[int(np.argmax(g)), :2]))
        if R.min() < sv.RAYON_MIN:
            echecs.append("%s : rayon %.1f m < %d m (xy %.0f, %.0f)" % (nom, R.min(), sv.RAYON_MIN, *l.p[i + 8, :2]))
    portee = []
    for v in V.viaducs:
        ap = np.sort(v["appuis"])
        portee.append((float(np.max(np.diff(ap))), v["genre"], v["s0"]))
    notes.append("viaducs : %d, plus longue portée entre appuis %.1f m" % (len(V.viaducs), max(portee)[0]))
    if max(portee)[0] > 25.0:
        echecs.append("travée sans appui de %.1f m (%s, s %.0f)" % max(portee))
    terrain_et_trous(echecs, notes)
    for k, quoi, x, y, dz, d in V.journal["raccords"]:
        notes.append("raccord de hauteur (donnée) : ligne %d, %s, xy (%.0f, %.0f), %+.2f m sur %.0f m ; aiguillage non construit, "
                     "rails de l'autre voie ignorés à moins de 20 m" % (k, quoi, x, y, dz, d))

    # déterminisme des données : un second export, octet pour octet
    with tempfile.TemporaryDirectory() as tmp:
        man = sv.exporter(V, tmp)
        diff = [i for i in man if not (Path(o.voie) / "blocs" / i / "voie.npz").exists()
                or (Path(o.voie) / "blocs" / i / "voie.npz").read_bytes() != (Path(tmp) / "blocs" / i / "voie.npz").read_bytes()]
    notes.append("déterminisme des voie.npz : %d blocs comparés, %d différents" % (len(man), len(diff)))
    if diff:
        echecs.append("voie.npz différents d'un second export (ou périmés) : %s" % diff[:8])

    with Pool(o.processus, _init, (o.carte, o.voie)) as pool:
        res = pool.map(controle_bloc, sorted(man), chunksize=1)
        temoins = sorted(res, key=lambda r: -r["tri"])[:2]
        bis = pool.map(controle_bloc, [r["bloc"] for r in temoins])
    if any(x["empreinte"] != y["empreinte"] for x, y in zip(temoins, bis)):
        echecs.append("maillages différents d'une construction à l'autre : %s" % [r["bloc"] for r in temoins])
    notes.append("déterminisme des maillages : %d blocs reconstruits, identiques : %s" % (len(bis), all(x["empreinte"] == y["empreinte"] for x, y in zip(temoins, bis))))
    ouv = [r for r in res if r["budget"] == vm.BUDGET_BLOC]
    plat = [r for r in res if r["budget"] != vm.BUDGET_BLOC]
    notes.append("triangles : %d blocs, maximum %d avec ouvrage (budget %d), %d en bloc ordinaire (budget %d), médiane %d, collision max %d"
                 % (len(res), max(r["tri"] for r in ouv), vm.BUDGET_BLOC, max(r["tri"] for r in plat), vm.BUDGET_ORDINAIRE,
                    int(np.median([r["tri"] for r in res])), max(r["col"] for r in res)))
    for r in res:
        if r["tri"] > r["budget"]:
            echecs.append("bloc %s : %d triangles > %d" % (r["bloc"], r["tri"], r["budget"]))
    gares = {n: t for r in res for n, t in r["gares"].items()}
    notes.append("gares : %d, %s" % (len(gares), ", ".join("%s %d" % g for g in sorted(gares.items()))))
    attendues = {g["nom"]: 80000 if g.get("genre") == "ville" else 40000 for g in V.gares}      # la gare de ville est unique : son propre plafond
    if set(gares) != set(attendues):
        echecs.append("gares : %d posées pour %d attendues, écart : %s" % (len(gares), len(attendues), sorted(set(gares) ^ set(attendues))))
    for n, t in sorted(gares.items()):
        if t > attendues.get(n, 40000):
            echecs.append("gare %s : %d triangles > %d" % (n, t, attendues.get(n, 40000)))
    gene = [(r["bloc"],) + g for r in res for g in r["gene"]]
    notes.append("gabarit (maillages visibles, collisions, gares) : %d objets gênants" % len(gene))
    for b, quoi, n, ligne, s, lat, h in gene[:25]:
        x, y = V.ligne(ligne).en(s)[0][:2]
        echecs.append("gabarit : bloc %s, %s (%d points), ligne %d s %.0f (xy %.0f, %.0f), d %+.2f m, %.2f m au-dessus de la plate-forme"
                      % (b, quoi, n, ligne, s, x, y, lat, h))
    ap = [x for r in res for x in r["appuis"]]
    notes.append("piles : %d, pied le plus haut au-dessus du terrain %+.2f m" % (len(ap), max(a[0] for a in ap)))
    for e, via, s in ap:
        if e > 0.3:
            echecs.append("pile sans pied : viaduc %d, s %.0f, %+.1f m" % (via, s, e))

    print("\n".join(notes))
    print("--- %d échec(s), %.0f s" % (len(echecs), time.time() - t0))
    for e in echecs:
        print("ECHEC", e)
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
