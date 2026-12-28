"""Forêts et relief fin : dernière touche du générateur de la grande carte (appelée par tools/carte_relief.py, réglages monde/commun/forets.json).

    python -X utf8 tools/carte_forets.py --carte out/relief/p32 --sortie out/relief/p33      (seule, sur une carte finie sans forêts : 1 min)
Ajoute des arbres à « veg » et la grille « fin » (voir tools/relief_fin.py). Le reste de la carte ne bouge pas. Graine fixe."""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

from carte_bruit import fbm
from commun import donnees
from relief_fin import lisse

RACINE = Path(__file__).resolve().parents[1]


def lignes(m):
    """Lignes de la carte par genre : rail, route, chemin, sentier."""
    L = {"rail": list(m["rail"]) + list(m["gare"]), "route": list(m["routes"]) + list(m["rues"]), "chemin": list(m["chemins"]) + list(m["rues_villages"]), "sentier": list(m["sentiers"])}
    for t in m["reseau"]:
        g = str(t.get("genre", t.get("rang", "chemin")))
        L["route" if g in ("route", "rue") else "sentier" if g in ("sentier", "sente") else "chemin"].append(t["pts"])
    trois = lambda q: q[:, :3] if q.shape[1] > 2 else np.column_stack([q, np.zeros(len(q))])          # noqa: E731
    return {g: [trois(np.asarray(l["pts"] if isinstance(l, dict) else l, float)) for l in v if len(l) > 1] for g, v in L.items()}


def points(ls, pas=3.0):
    r = []
    for l in ls:
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(l[:, :2], axis=0).T))])
        t = np.arange(0, s[-1] + pas, pas)
        r.append(np.column_stack([np.interp(t, s, l[:, k]) for k in range(l.shape[1])]))
    return np.vstack(r)


def affiner(monde, champs, tenus):
    """tenus : 0 dans les quartiers et les secteurs déjà semés, 1 ailleurs (Relief.tenus)."""
    D = json.loads((RACINE / "monde" / "commun" / "forets.json").read_text(encoding="utf-8"))
    P, (X0, Y0) = monde["pas"], monde["boite"][:2]
    h, eau, milieu, veg, bati = champs["h"], champs["eau"], champs["milieu"], np.asarray(champs["veg"], float), np.asarray(champs["bati"], float)
    NY, NX = h.shape
    sec = np.isnan(eau)
    pente = np.hypot(*np.gradient(np.where(sec, h, eau), P)).astype(np.float32)
    ij = lambda x, y: (np.clip(np.round((y - Y0) / P).astype(int), 0, NY - 1), np.clip(np.round((x - X0) / P).astype(int), 0, NX - 1))          # noqa: E731
    G, noms = {g: points(l) for g, l in lignes(monde).items()}, monde["milieux"]
    pois = np.array([p["xy"][:2] for p in donnees.points_interet() if p.get("xy")] + [l["xy"][:2] for l in monde["lieux"].values()], float)

    def loin(pts, rayon):                                       # distance (m) à des points, plafonnée, sur la grille
        q = np.ones(h.shape, bool)
        q[ij(pts[:, 0], pts[:, 1])] = False
        return np.minimum(ndi.distance_transform_edt(q) * P, rayon).astype(np.float32)

    # ---------------------------------------------------------------- relief fin : où il a le droit d'agir
    a = lisse(5, 22, loin(np.vstack([G["route"], G["chemin"]])[:, :2], 40)) * lisse(3, 14, loin(G["sentier"][:, :2], 40)) * lisse(14, 40, loin(G["rail"][:, :2], 60))
    a *= lisse(12, 34, loin(bati[:, 1:3], 50)) * lisse(8, 34, ndi.distance_transform_edt(sec) * P) * sec * tenus * lisse(8, 26, loin(pois, 40))
    calmes = np.isin(milieu, [noms.index(n) for n in ("bayou", "delta", "plage", "ville", "faubourgs", "industrie", "champs", "mouille") if n in noms])
    a *= ndi.gaussian_filter((~calmes).astype(np.float32), 4)
    for v in monde["villages"].values():                       # les parcelles gardent leur sol
        for _, q in v.get("parcelles", []):
            q = np.asarray(q, float)
            (i0, j0), (i1, j1) = ij(*q.min(0)), ij(*q.max(0))
            a[max(i0 - 2, 0):i1 + 3, max(j0 - 2, 0):j1 + 3] *= 0.15
    champs["fin"] = np.round(ndi.gaussian_filter(a, 0.8) * 255 * sec).astype(np.uint8)

    # ---------------------------------------------------------------- forêts
    R, E, rng = D["ecarts_m"], {n: k for k, n in enumerate(monde["especes"])}, np.random.default_rng(D["graine"])
    x, y = (X0 + np.arange(NX) * P).astype(np.float32), (Y0 + np.arange(NY) * P).astype(np.float32)
    X, Y = np.meshgrid(x, y)
    douce = ndi.gaussian_filter(np.where(sec, h, eau), 7)
    creux = np.clip(ndi.gaussian_laplace(np.where(sec, h, eau).astype(np.float32), 6) * 6, -1, 1)          # > 0 dans les ravins
    gy, gx = np.gradient(douce, P)
    ombre = np.clip(gy * 1.2, -1, 1)                            # versant nord (qui descend vers le nord : gy < 0)
    limite = ndi.gaussian_filter(champs["neige"][:, :, 0].astype(np.float32) / 255 * 4000, 2)          # altitude où la neige commence
    nei = lisse(limite - 40, limite + 90, h)
    neuves, comptes = [], {}
    arbre = {g: cKDTree(q[:, :2]) for g, q in G.items()}
    k_bati, k_lieu = cKDTree(bati[:, 1:3]), cKDTree(pois)
    grands = [E[n] for n in ("epicea", "pin_vent", "sequoia", "erable", "chene_dore", "bouleau", "chene", "pin_haut", "cypres", "chene_vert", "saule", "genevrier", "pin_parasol", "magnolia") if n in E]
    deja = veg[np.isin(veg[:, 0], grands)][:, 1:3]
    for n_m, (nom, F) in enumerate(D["milieux"].items()):
        ici = (milieu == noms.index(nom)) & sec & (h > 1.0)
        if not ici.any():
            continue
        ca = F.get("clairieres_m", D["clairieres_m"])
        n = fbm(X, Y, ca[0], 3, 0.55, 900 + n_m) * 0.62 + fbm(X, Y, ca[1], 3, 0.55, 930 + n_m) * 0.38 + creux * 0.10 - ombre * 0.05
        q = n[ici & (pente < 1.0)]
        seuil = float(np.quantile(q, 1 - F["part"])) if len(q) else 9.0
        larg = 0.05
        dens = lisse(seuil - larg, seuil + larg, n) * lisse(1.12, 0.78, pente) * ndi.gaussian_filter(ici.astype(np.float32), 5) * (1 - 0.75 * nei) * (tenus > 0)
        if "limite_m" in F:
            dens *= lisse(F["limite_m"][1], F["limite_m"][0], h + n * 160)
        p = F["pas_m"]
        nx, ny = int(NX * P / p), int(NY * P / p)
        u, w = np.meshgrid(np.arange(nx), np.arange(ny))
        decal = (w % 2) * 0.5                                   # quinconce, puis gigue : ni rangs ni paquets
        px = X0 + (u + decal + rng.uniform(-.42, .42, u.shape)).ravel() * p
        py = Y0 + (w + rng.uniform(-.42, .42, u.shape)).ravel() * p
        i, j = ij(px, py)
        d = dens[i, j]
        ok = rng.random(len(px)) < d * 0.93
        px, py, i, j, d = (q[ok] for q in (px, py, i, j, d))
        ok = sec[i, j]
        Q = np.column_stack([px, py])
        for g, r in (("rail", R["rail"]), ("route", R["route"]), ("chemin", R["chemin"]), ("sentier", R["sentier"])):
            ok &= arbre[g].query(Q, distance_upper_bound=r)[0] == np.inf
        ok &= k_bati.query(Q, distance_upper_bound=R["maison"])[0] == np.inf
        ok &= k_lieu.query(Q, distance_upper_bound=R["lieu"])[0] == np.inf
        if len(deja):
            ok &= cKDTree(deja).query(Q, distance_upper_bound=R["arbre"])[0] == np.inf
        V = D["vue_train"]                                      # côté aval de la voie : fenêtres sur le paysage
        dr, kr = arbre["rail"].query(Q, distance_upper_bound=V["portee_m"])
        k = np.flatnonzero(np.isfinite(dr))
        aval = h[i[k], j[k]] < G["rail"][kr[k], 2] - 1.0
        ok[k[aval & (rng.random(len(k)) > V["reste"])]] = False
        px, py, i, j, d = (q[ok] for q in (px, py, i, j, d))
        # essences par taches : à chacune son bruit, la plus forte l'emporte ; quelques arbres isolés d'une autre essence
        noms_e = list(F["essences"])
        poids = np.array([F["essences"][e] for e in noms_e], float)
        poids /= poids.sum()
        note = np.stack([fbm(px.astype(np.float32), py.astype(np.float32), 170, 2, 0.5, 960 + 13 * n_m + e) * 1.7 + rng.gumbel(0, 0.30, len(px)) + math.log(max(poids[e], 1e-6)) * 0.55 for e in range(len(noms_e))])
        qui = note.argmax(0)
        ech = (0.62 + 0.42 * d) * np.exp(rng.normal(0, 0.17, len(px))) * (1 - 0.35 * nei[i, j])          # jeunes en lisière, grands au cœur
        z = ndi.map_coordinates(h, [(py - Y0) / P, (px - X0) / P], order=1, mode="nearest")
        lot = np.column_stack([np.array([E[e] for e in noms_e])[qui], px, py, z, np.clip(ech, 0.4, 1.4), rng.uniform(0, 6.283, len(px))])
        neuves.append(lot)
        comptes[nom] = len(lot)
    T = np.vstack(neuves)
    garde = np.ones(len(T), bool)
    V = D["vues"]                                               # devant les points de vue
    for v in json.loads((RACINE / "monde" / "commun" / "relief.json").read_text(encoding="utf-8"))["vues"]:
        dx, dy = T[:, 1] - v["xy"][0], T[:, 2] - v["xy"][1]
        r = np.hypot(dx, dy)
        ang = np.abs((np.degrees(np.arctan2(dy, dx)) - v.get("cap", 0) + 180) % 360 - 180)
        garde &= ~((r < V["portee_m"]) & ((ang < V["demi_angle_deg"]) | (r < 14)) & (rng.random(len(T)) > V["reste"]))
    T = T[garde]
    champs["veg"] = np.vstack([veg, T]).astype(np.float32)
    monde["relief"]["forets"] = {**comptes, "total": len(T)}
    print("forêts : %d arbres ajoutés %s" % (len(T), comptes), flush=True)
    return monde, champs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--carte", required=True)
    ap.add_argument("--sortie", required=True)
    o = ap.parse_args()
    c, s = Path(o.carte), Path(o.sortie)
    if s.resolve() == (RACINE / "out" / "carte").resolve():
        raise SystemExit("la carte en place ne se refait que par tools/carte_monde.py")
    m = json.loads((c / "monde.json").read_text(encoding="utf-8"))
    if "forets" in m["relief"]:
        raise SystemExit("cette carte a déjà ses forêts")
    champs, r = dict(np.load(c / "monde.npz")), type("R", (), {})()
    import carte_relief
    r.c = type("C", (), dict(X0=m["boite"][0], Y0=m["boite"][1], PAS=m["pas"], milieu=champs["milieu"]))
    r.P, r.m, r.h, r.d = m["pas"], m, champs["h"].copy(), json.loads(carte_relief.FICHE.read_text(encoding="utf-8"))
    r.x, r.y = (r.c.X0 + np.arange(m["nx"]) * r.P).astype(np.float32), (r.c.Y0 + np.arange(m["ny"]) * r.P).astype(np.float32)
    r.sol_propre = lambda *a: None
    carte_relief.Relief.tenus(r)
    m, champs = affiner(m, champs, r.k)
    s.mkdir(parents=True, exist_ok=True)
    (s / "monde.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    np.savez(s / "monde.npz", **champs)


if __name__ == "__main__":
    main()
