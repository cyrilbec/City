"""Scènes d'essai de la voie (terrain de monde.npz à 2 m autour, raccordé comme le fera socle_export) pour tools/voie_rendu.py.

    python tools/voie_essais.py [--carte out/relief/p23] [--voie out/voie] [--scenes voie,tunnel5,...]

Écrit <voie>/essais/<scene>.npz. Les scènes sont choisies d'après les données (viaduc le plus haut, tunnel n° 5, etc.).
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
import carte_blocs  # noqa: E402
import socle_voie as sv  # noqa: E402

CHUTE = (-2460.0, 4060.0)


def yeux(v, l, s, d=0.0, haut=1.7, sur_voie=True):
    """Un marcheur à l'abscisse s, d m à gauche : sur la voie (ballast) ou sur le terrain."""
    pos = l.en(s)[0]
    x, y = l.decale(s, d)
    z = pos[2] + 0.3 if sur_voie else float(v.sol(x, y))
    return [float(x), float(y), float(z + haut)]


def point(v, l, s, d=0.0, dz=0.0):
    pos = l.en(s)[0]
    x, y = l.decale(s, d)
    return [float(x), float(y), float(pos[2] + dz)]


def au_sol(v, l, s, d, dz=1.7):
    x, y = l.decale(s, d)
    return [float(x), float(y), float(v.sol(x, y) + dz)]


def cam(nom, pos, cible, focale=28, lampe=0.0, expo=0.0):
    return {"nom": nom, "pos": pos, "cible": cible, "focale": focale, "lampe": lampe, "expo": expo}


def cote_bas(v, l, s, d):
    """Le côté (+1 / -1) où le terrain est le plus bas à d m de la voie."""
    return 1 if v.sol(*l.decale(s, d)) < v.sol(*l.decale(s, -d)) else -1


def scenes(v):
    res = {}
    l1 = next(l for l in v.lignes if l.montagne)
    typ = v.types(l1)
    # voie courante : au sol, à crémaillère, en courbe, loin des ouvrages
    cap = np.unwrap(np.arctan2(l1.t[:, 1], l1.t[:, 0]))
    courbe = np.abs(np.gradient(cap))
    from scipy import ndimage as ndi
    sur = ndi.minimum_filter1d(((typ == 0) & l1.crem).astype(float), 160) > 0.5
    pris = set()                                    # blocs avec ouvrage : au détail réduit, pas représentatifs
    for w in v.viaducs + v.tunnels:
        lw = v.ligne(w["ligne"])
        for q in lw.en(np.arange(w["s0"], w["s1"] + 1, 25.0))[0]:
            pris.add(tuple(carte_blocs.case(q[0], q[1])))
    sur &= np.array([tuple(carte_blocs.case(x, y)) not in pris for x, y in l1.p[:, :2]])
    note = ndi.uniform_filter1d(courbe, 80) * sur
    s = float(l1.s[int(np.argmax(note))])
    res["voie"] = dict(centre=l1.en(s)[0][:2].tolist(), fin=110, cams=[
        cam("oeil", yeux(v, l1, s - 14, 0.2), point(v, l1, s + 8, 0.0, 0.2), 30),
        cam("gros", yeux(v, l1, s - 1.6, 1.5, 0.9), point(v, l1, s + 0.8, 0.0, 0.3), 40),
        cam("cote", au_sol(v, l1, s - 9, cote_bas(v, l1, s, 8) * 7.5, 1.7), point(v, l1, s + 2, 0, 0.3), 32),
        cam("air", point(v, l1, s - 30, cote_bas(v, l1, s, 8) * 26, 24), point(v, l1, s + 6, 0, 0), 35),
    ])
    # tunnel 5 : les deux bouches et l'intérieur
    t = next((t for t in v.tunnels if t["num"] == 5), v.tunnels[0])
    l = v.ligne(t["ligne"])
    a, b = t["s0"], t["s1"]
    res["tunnel_a"] = dict(centre=l.en(a)[0][:2].tolist(), fin=100, cams=[
        cam("oeil", yeux(v, l, a - 17, 0.4), point(v, l, a, 0.0, 3.2), 26),
        cam("trois_quarts", au_sol(v, l, a - 24, cote_bas(v, l, a - 20, 14) * 14, 5.0), point(v, l, a + 1, 0, 3.5), 30),
        cam("gros", yeux(v, l, a - 7.5, -1.0), point(v, l, a, 0.9, 4.6), 32),
        cam("air", point(v, l, a - 36, 20, 30), point(v, l, a + 4, 0, 3), 35),
        cam("dessus", point(v, l, a - 8, 1, 34), point(v, l, a + 5, 0, 2), 35),
    ])
    res["tunnel_b"] = dict(centre=l.en(b)[0][:2].tolist(), fin=100, cams=[
        cam("oeil", yeux(v, l, b + 17, 0.4), point(v, l, b, 0.0, 3.2), 26),
        cam("trois_quarts", au_sol(v, l, b + 24, cote_bas(v, l, b + 20, 14) * 14, 5.0), point(v, l, b - 1, 0, 3.5), 30),
        cam("air", point(v, l, b + 36, -20, 30), point(v, l, b - 4, 0, 3), 35),
    ])
    res["tunnel_dedans"] = dict(centre=l.en(a + 14)[0][:2].tolist(), fin=80, cams=[
        cam("entree", yeux(v, l, a + 9, 0.5), point(v, l, a + 30, 0.0, 2.0), 22, 120.0, 0.5),
        cam("sortie", yeux(v, l, a + 26, -0.4), point(v, l, a, 0.0, 2.2), 24, 40.0, 0.3),
        cam("roche", yeux(v, l, (a + b) / 2, 0.6), point(v, l, (a + b) / 2 + 14, -0.4, 2.2), 22, 160.0, 0.6),
    ])
    # viaducs : le plus haut, le plus long en pierre, le plus long en bois
    def viaduc(nom, choix, cle):
        cand = [w for w in v.viaducs if choix(w)]
        if not cand:
            return
        w = max(cand, key=cle)
        l = v.ligne(w["ligne"])
        a, b = w["s0"], w["s1"]
        if w["piles"]:
            prof = min(w["piles"], key=lambda p: p["sol"][16])
            sm = prof["s"]
        else:
            sm = (a + b) / 2
        c = cote_bas(v, l, sm, 40)
        pm = l.en(sm)[0]
        h = float(pm[2] - v.sol(*pm[:2]))
        dist = max(h * 1.7, 34.0, (b - a) * 0.34)
        bx, by = l.decale(sm - (b - a) * 0.22, c * dist)
        pied = max(float(v.sol(bx, by)) + 1.7, float(pm[2] - h * 0.55))
        res[nom] = dict(centre=pm[:2].tolist(), fin=int(min(max((b - a) * 0.6, 80), 190)), cams=[
            cam("large", [float(bx), float(by), pied], point(v, l, sm + (b - a) * 0.06, 0, -h * 0.45), 30),
            cam("oeil_tablier", yeux(v, l, a - 6, 0.35), point(v, l, a + 30, -0.2, 0.3), 26),
            cam("dessous", au_sol(v, l, sm - 14, c * 9, 1.7), point(v, l, sm + 4, 0, -h * 0.35), 24),
            cam("gros", point(v, l, sm - 9, c * 9.5, 1.2), point(v, l, sm + 1, 0, -1.4), 36),
            cam("bout", au_sol(v, l, a - 4, c * 17, 2.5), point(v, l, a + 8, 0, -2.0), 30),
        ])
    viaduc("viaduc_haut", lambda w: w["genre"] == "metal", lambda w: w["haut"])
    for w in [w for w in v.viaducs if w["genre"] == "grand"][:1]:
        l = v.ligne(w["ligne"])
        a, b = w["s0"], w["s1"]
        sm = min(w["piles"], key=lambda p: p["sol"][16])["s"]
        c = cote_bas(v, l, sm, 60)
        pm = l.en(sm)[0]

        def vue(s, d, sous=None, dz=1.7):
            x, y = l.decale(s, d)
            return [float(x), float(y), float(v.sol(x, y) + dz if sous is None else l.en(s)[0][2] - sous)]
        res["grand"] = dict(centre=l.en((a + b) / 2)[0][:2].tolist(), fin=260, cams=[
            cam("large", vue(sm - 40, c * 190, 14), point(v, l, (a + b) / 2, 0, -28), 32),
            cam("fond", vue(sm - 62, c * 48), point(v, l, sm + 14, 0, -22), 24),
            cam("enfilade", vue(sm - 45, c * 7), point(v, l, sm + 60, 0, -20), 22),
            cam("oeil_tablier", yeux(v, l, a - 7, 0.35), point(v, l, a + 45, -0.2, 0.3), 26),
            cam("tablier", yeux(v, l, sm - 12, 1.35), point(v, l, sm + 14, -0.6, -2.5), 24),
            cam("gros", point(v, l, sm - 8, c * 11, -1.0), point(v, l, sm + 3, 0, -3.5), 32),
            cam("pied", vue(sm - 9, c * 17), vue(sm + 2, c * 4, None, 5.0), 26),
        ])
    viaduc("viaduc_pierre", lambda w: w["genre"] == "pierre", lambda w: w["s1"] - w["s0"] + w["haut"] * 4)
    viaduc("viaduc_bois", lambda w: w["genre"] == "bois", lambda w: w["s1"] - w["s0"] + w["haut"] * 3)
    viaduc("pont", lambda w: w["genre"] == "pont", lambda w: w["s1"] - w["s0"])
    # passage devant la chute
    s, _, _ = l1.projeter(CHUTE)
    s = float(s[0])
    res["chute"] = dict(centre=l1.en(s)[0][:2].tolist(), fin=130, cams=[
        cam("oeil", yeux(v, l1, s + 40, 0.3), point(v, l1, s + 6, 0, 1.0), 26),
        cam("air", point(v, l1, s + 20, -cote_bas(v, l1, s, 30) * -55, 32), point(v, l1, s - 6, 0, -4), 30),
        cam("vers_chute", point(v, l1, s + 70, -cote_bas(v, l1, s, 30) * -30, 14), point(v, l1, s - 20, 0, 0), 24),
    ])
    for g in v.gares:
        l = v.ligne(g["ligne"])
        s, c = g["s"], g["cote"]
        nom = "gare_" + g["nom"].split()[0].lower()
        res[nom] = dict(centre=g["xy"], fin=110, cams=[
            cam("oeil", yeux(v, l, s - 30, -0.3), point(v, l, s + 2, c * 5, 1.8), 30),
            cam("face", yeux(v, l, s - 5, -c * 9, 2.4, False), point(v, l, s + 1, c * 6, 2.0), 26),
            cam("air", point(v, l, s - 30, -c * 24, 22), point(v, l, s - 1, c * 7, 0), 30),
            cam("quai", point(v, l, s - 17, c * 2.6, 2.5), point(v, l, s + 4, c * 6, 1.6), 28),
            cam("annexes", point(v, l, s - 36, c * 26, 11), point(v, l, s - 16, c * 8, 0.5), 32),
        ])
        if g.get("genre") == "ville":                            # points dans le repère de tools/voie_gare_ville.py : x, y, z au-dessus du quai
            def q(x, y, z):
                return point(v, l, s + x * c, c * y, z + sv.RAIL_H + 0.35)
            res[nom]["cams"] = [cam(n, q(*a), q(*b), f, 0.0, e) for n, a, b, f, e in (
                ("quai", (-13.4, 2.7, 1.65), (6, 6.4, 2.2), 24, 1.5), ("face", (0, 50, 1.2), (0, 20, 4.9), 30, 0),
                ("trois_quarts", (-37, 45, 7), (-2, 17, 3.2), 32, 0), ("air", (-36, -26, 17), (1, 12, 2.5), 32, 0),
                ("marquise", (4.4, 2.6, 1.65), (-1.6, 4.3, 3.6), 30, 2.6), ("train", (56, -0.2, 2.4), (8, 5.5, 2.4), 34, 0),
                ("arcade", (-13.5, 22.0, 1.65), (4, 23.0, 2.2), 22, 1.8), ("fret", (47, 32, 5), (27, 14, 1.2), 32, 0),
                ("porte", (1.2, 5.2, 1.65), (-0.6, 20, 1.6), 26, 2.8), ("tableau", (3.6, 5.6, 1.6), (6.9, 9.5, 1.9), 26, 2.2),
                ("voie", (-3, -13, 1.6), (0, 10, 4.6), 24, 0), ("parvis", (-16, 32, 1.0), (4, 22, 2.8), 24, 0))]
    return res


def terrain(v, centre, demi, pas, trouer):
    n = int(2 * demi / pas) + 1
    x0 = math.floor((centre[0] - demi) / pas) * pas
    y0 = math.floor((centre[1] - demi) / pas) * pas
    X, Y = np.meshgrid(x0 + np.arange(n) * pas, y0 + np.arange(n) * pas)
    Z = v.modeler(X, Y, v.monde.naturel(X, Y))
    trou = v.trou(X, Y, Z) if trouer else np.zeros((n - 1, n - 1), bool)
    eau = np.where(v.monde.mouille(X, Y), v.monde.niveau(X, Y), np.nan)
    return {"x": np.array((x0, y0, pas)), "z": Z.astype(np.float32), "trou": trou, "eau": eau.astype(np.float32)}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--carte", default=str(RACINE / "out" / "relief" / "p23"))
    a.add_argument("--voie", default=str(RACINE / "out" / "voie"))
    a.add_argument("--scenes", default="")
    o = a.parse_args()
    v = sv.charger(o.carte)
    toutes = scenes(v)
    choix = [c for c in o.scenes.split(",") if c] or list(toutes)
    man = json.loads((Path(o.voie) / "manifeste.json").read_text(encoding="utf-8"))["blocs"]
    for nom in choix:
        sc = toutes[nom]
        demi = sc["fin"]
        fin = terrain(v, sc["centre"], demi, 2.0, True)
        loin = terrain(v, sc["centre"], 900, 12.0, False)
        cx, cy = sc["centre"]
        blocs = []
        for ident, b in man.items():
            ox, oy = b["origine"]
            if ox - (demi + 120) < cx < ox + 500 + (demi + 120) and oy - (demi + 120) < cy < oy + 500 + (demi + 120):
                blocs.append(ident)
        meta = {"nom": nom, "cams": sc["cams"], "blocs": sorted(blocs), "centre": sc["centre"], "demi": demi}
        tab = {}
        for cle, t in (("fin", fin), ("loin", loin)):
            for k, val in t.items():
                tab[cle + "_" + k] = val
        sv.ecrire_npz(Path(o.voie) / "essais" / (nom + ".npz"), meta, tab)
        print(nom, meta["blocs"], int(fin["trou"].sum()), "cases retirées")


if __name__ == "__main__":
    main()
