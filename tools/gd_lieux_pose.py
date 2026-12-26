"""Pose des lots du chantier M40 (emprises de out/bayou/ue/gd_plan.json, coordonnées locales au quartier) : écrit ajouts_garden2.json.
Python pur : `python tools/gd_lieux_pose.py` refait la pose seule."""
import json
import math
from pathlib import Path

# lot -> [(x, y, angle)] : le milieu de la façade du lot (y local 0) ; chaque maison sert aussi en face, retournée
PI = math.pi
PLACES = {
    "cimetiere": [(-23., 42., 0.)],
    "cafe": [(67., 0., 0.)],
    "hotel": [(-82., 0., 0.)],
    "villa_gothique": [(10., 42., 0.), (-88., -24.7, PI), (102., 42., 0.), (134., 42., 0.)],
    "villa_shotgun": [(23., 42., 0.), (-101., -24.7, PI), (-75., -24.7, PI), (-101., 42., 0.), (148., 42., 0.)],
    "villa_galerie": [(36., 42., 0.), (66., -24.7, PI), (-66., 42., 0.), (178., 42., 0.)],
    "villa_neoclassique": [(87., 0., 0.), (97., -24.7, PI), (-86., 42., 0.)],
    "villa_creole": [(103., 0., 0.), (81., -24.7, PI), (66., 42., 0.), (162., 42., 0.)],
    "villa_double": [(-64., -24.7, PI), (84., 42., 0.), (193., 42., 0.)],
}                                                  # les premiers de chaque liste portent la vie et les lieux ; la suite remplit l'agrandissement


def ecrit(sortie, lots):
    copies, lampes, boites, vie, lieux, emprises = {}, [], [], {}, [], {}
    for nom, q in lots.items():
        for k, (x, y, a) in enumerate(PLACES[nom]):
            c, s = math.cos(a), math.sin(a)
            P = lambda u, v: [round(x + c * u - s * v, 3), round(y + s * u + c * v, 3)]
            P3 = lambda p: [*P(p[0], p[1]), round(p[2], 3)]
            for m in q["modules"]:
                copies.setdefault(m, []).append([x, y, 0.0, a, 1.0])
            for m, L in q["copies"].items():
                copies.setdefault(m, []).extend([*P(u, v), z, b + a, e] for u, v, z, b, e in L)
            for u, v, z, w, n in q["lampes"]:
                lampes.append(dict(p=[*P(u, v), z], w=w, n=n))
            for cx, cy, cz, dx, dy, dz, lacet, tangage in q["boites"]:
                boites.append([*P(cx, cy), round(cz, 3), round(dx, 3), round(dy, 3), round(dz, 3), round(lacet + a, 4), round(tangage, 4)])
            if k == 0:                                    # la vie et les lieux ne sont comptés qu'une fois
                for sorte, L in q["vie"].items():
                    for v in L:
                        v = dict(v)
                        if "p" in v:
                            v["p"] = P3(v["p"])
                        if "cap_rad" in v:
                            v["cap_rad"] = round(v["cap_rad"] + a, 4)
                        if "pts" in v:
                            v["pts"] = [P(*p) for p in v["pts"]]
                        if "min" in v:
                            A, B = P(*v["min"]), P(*v["max"])
                            v["min"], v["max"] = [min(A[0], B[0]), min(A[1], B[1])], [max(A[0], B[0]), max(A[1], B[1])]
                        vie.setdefault(sorte, []).append(v)
                lieux += [dict(l, p=P(*l["p"]), cap_rad=l["cap_rad"] + a) for l in q["lieux"]]
    (sortie / "ajouts_garden2.json").write_text(json.dumps(dict(copies=copies, lampes=lampes, boites=boites, vie=vie, lieux=lieux)), encoding="utf-8")
    print("[gd2] pose :", sum(len(v) for v in copies.values()), "copies,", len(boites), "boîtes,", len(lampes), "lampes")


if __name__ == "__main__":
    s = Path(__file__).resolve().parent.parent / "out" / "bayou" / "ue"
    ecrit(s, json.loads((s / "gd_lieux_lots.json").read_text(encoding="utf-8"))["lots"])
