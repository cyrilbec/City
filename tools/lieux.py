"""Coordonnées des lieux des personnages (`dialogue/personnages/lieux.json`) pour une ville : `out/<ville>/lieux.json`.

    python tools/lieux.py out/vieux_carre

Une ancre `monument` se lit dans le repère du monument de city.json (s le long de sa façade, d vers l'intérieur, comme
`Frame` de blender/meshbuf.py) ; une ancre `rue` donne le point de l'axe de la rue le plus proche du monument `pres_de`
(ou le milieu de la rue). Les lieux absents (`present` faux) n'ont pas de coordonnées. Unreal : X = 100 x, Y = -100 y.
Rien n'est écrit si un monument ou une rue manque : le défaut est affiché (code 1) ; une ville sans aucun de ces monuments
(autres fiches que le Vieux Carré) n'a simplement pas de lieux.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
Z_SOL = .32                        # dessus du parvis (0,16 + 0,16), comme tools/sons.py


def repere(lm):
    ox, oy = lm["origin"][:2]
    ux, uy = math.cos(lm["angle"]), math.sin(lm["angle"])
    return lambda s, d: (ox + ux * s - uy * d, oy + uy * s + ux * d)


def point_rue(city, rue, pres):
    segs = [(p, q) for cl in city["centerlines"] if cl["street"] == rue for p, q in zip(cl["pts"], cl["pts"][1:])]
    if not segs:
        return None
    if pres is None:
        p, q = segs[len(segs) // 2]
        return (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
    best = None
    for p, q in segs:
        vx, vy = q[0] - p[0], q[1] - p[1]
        t = max(0., min(1., ((pres[0] - p[0]) * vx + (pres[1] - p[1]) * vy) / (vx * vx + vy * vy or 1e-9)))
        x, y = p[0] + vx * t, p[1] + vy * t
        d = math.hypot(x - pres[0], y - pres[1])
        if best is None or d < best[0]:
            best = (d, x, y)
    return best[1], best[2]


def resoudre(city, lieux):
    lm = {l["type"]: l for l in city["landmarks"]}
    out, errs = {}, []
    for id_, l in lieux["lieux"].items():
        e = {"nom": l["nom"], "present": l["present"], "interieur": l.get("interieur", False)}
        a = l.get("ancre")
        if l["present"] and a:
            if "monument" in a:
                if a["monument"] not in lm:
                    errs.append(f"{id_} : monument absent de la ville : {a['monument']}")
                    continue
                x, y = repere(lm[a["monument"]])(a["s"], a["d"])
            else:
                pres = None
                if a.get("pres_de"):
                    if a["pres_de"] not in lm:
                        errs.append(f"{id_} : monument absent de la ville : {a['pres_de']}")
                        continue
                    pres = lm[a["pres_de"]]["origin"][:2]
                p = point_rue(city, a["rue"], pres)
                if p is None:
                    errs.append(f"{id_} : rue absente de la ville : {a['rue']}")
                    continue
                x, y = p
            e.update(x=round(x, 2), y=round(y, 2), z=Z_SOL, ue=[round(100 * x), round(-100 * y), round(100 * Z_SOL)])
            if "rayon" in a:
                e["rayon"] = a["rayon"]
        if l.get("mobile"):
            e["mobile"] = l["mobile"]
        out[id_] = e
    return out, errs


def main(d):
    city = json.loads((d / "city.json").read_text(encoding="utf-8"))
    lieux = json.loads((ROOT / "dialogue" / "personnages" / "lieux.json").read_text(encoding="utf-8"))
    out, errs = resoudre(city, lieux)
    if errs and not any("x" in e for e in out.values()):
        print("[lieux] aucun lieu des personnages dans cette ville (ni cathédrale Saint-Louis ni place Jackson) : rien à écrire")
        return 0
    for e in errs:
        print("[lieux]  -", e)
    if errs:
        print("[lieux] lieux.json non écrit :", len(errs), "défauts (ville sans cathédrale ni place Jackson ?)")
        return 1
    (d / "lieux.json").write_text(json.dumps({"format": "lieux_ville/1", "ville": city["name"], "lieux": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[lieux] {sum('x' in e for e in out.values())} lieux placés sur {len(out)} ; {d / 'lieux.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
