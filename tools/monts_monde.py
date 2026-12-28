"""Arbres de fond des Monts de la Brume, replantés sur le sol de la grande carte (docs/OUTILS_MONDE.md).

  python tools/monts_monde.py

out/secteurs/montagne/inst/mt_loin_*.bin est calé sur le relief de la carte à part ; hors de l'emprise de la zone, celui de la grande carte
diffère un peu (0,3 m en médiane, 8 m au plus) et porte des parois, des routes et des maisons.
Écrit out/secteurs/montagne/inst_monde/, que le greffon VCMontagne ne voit que dans L_Monde : hauteur du socle, rien sur l'eau, les routes, les
maisons ni la roche raide ; puis la fiche du secteur et sa copie pour le jeu (tools/secteurs.py). À refaire après tools/montagne_plan.py ou un nouvel export du socle.
"""
import math

import numpy as np

import herbe_monde as H
import secteurs
from commun import secteur


def main():
    man, M, Z = H.lire(H.SOCLE / "manifeste.json"), H.lire(H.RACINE / "out/carte/monde.json"), np.load(H.RACINE / "out/carte/monde.npz")
    Z = {k: Z[k] for k in ("milieu", "eau")}
    zones, R = H.rectangles_des_zones(man), man["repere"]
    q = H.lire(H.DATA / "zones.json")["zones"]["montagne"]
    cap, taille = math.radians(q["cap"]), man["taille_bloc_m"]
    ct, st = math.cos(R["theta"]), math.sin(R["theta"])
    par_place = {(int(b["boite"][0] // taille), int(b["boite"][1] // taille)): k for k, b in man["blocs"].items()}
    atelier = secteur.atelier("montagne")
    vus, sortie = {}, atelier / "inst_monde"
    sortie.mkdir(parents=True, exist_ok=True)
    for f in sorted((atelier / "inst").glob("mt_loin_*.bin")):
        A = np.fromfile(f, "<f4").reshape(-1, 7)
        x, y = A[:, 0].astype(float), A[:, 1].astype(float)
        x0, y0, x1, y1 = q["emprise"]
        dedans = (x >= x0) & (x <= x1) & (y >= y0) & (y <= y1)
        u, v = q["u"] + x * math.cos(cap) - y * math.sin(cap) - R["c_ville"][0], q["v"] + x * math.sin(cap) + y * math.cos(cap) - R["c_ville"][1]
        cx, cy = R["c_carte"][0] + ct * u - st * v, R["c_carte"][1] + st * u + ct * v
        garde, z = dedans.copy(), A[:, 2].astype(float)
        I, J = (cx // taille).astype(int), (cy // taille).astype(int)
        for place in set(zip(I[~dedans].tolist(), J[~dedans].tolist())):
            k = par_place.get(place)
            if k is None:
                continue
            if k not in vus:
                vus[k] = H.terrain(k, man["blocs"][k], M, Z, zones)
            t = vus[k]
            if t is None:
                continue
            m = np.flatnonzero(~dedans & (I == place[0]) & (J == place[1]))
            a, b = (cx[m] - t["x0"]) / t["pas"], (cy[m] - t["y0"]) / t["pas"]
            i, j = np.clip(a.astype(int), 0, t["n"] - 2), np.clip(b.astype(int), 0, t["n"] - 2)
            a, b, h = a - i, b - j, t["z"] / 100.0
            sol = (1 - a) * (1 - b) * h[j, i] + a * (1 - b) * h[j, i + 1] + (1 - a) * b * h[j + 1, i] + a * b * h[j + 1, i + 1]
            z[m] = sol - q["z"] - 0.5
            garde[m] = t["libre"][np.round(b + j).astype(int), np.round(a + i).astype(int)] > 0.35
        B = A[garde].copy()
        B[:, 2] = z[garde]
        B.tofile(sortie / f.name)
        d = np.abs(z - A[:, 2])[garde & ~dedans]
        print(f"{f.stem} : {len(B)} sur {len(A)} ; {int(dedans.sum())} dans la zone ; écart de hauteur corrigé : médiane {np.median(d):.1f} m, au plus {d.max():.0f} m")


if __name__ == "__main__":
    main()
    secteurs.ecrire("montagne")
