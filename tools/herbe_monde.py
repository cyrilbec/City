"""Données de l'herbe de la grande carte pour le greffon VCHerbe (docs/OUTILS_MONDE.md, « Herbe »).

  python tools/herbe_monde.py              tous les blocs jouables (une à deux minutes)
  python tools/herbe_monde.py P18,Q18      quelques blocs

Lit monde/commun/herbe.json, out/carte/monde.npz et out/carte/socle/blocs/*. Écrit unreal/VieuxCarre/Data/monde/herbe/ : herbe.json (tapis,
milieux, repère, place des blocs) et <bloc>.bin (zlib) : n x n points tous les 2 m, hauteur (cm au-dessus du plus bas, uint16), herbe, litière, culture, milieu (octets).
Pas d'herbe sur les routes, sous l'eau, sous les maisons, dans les zones faites à part (elles ont la leur) ni sur la roche raide.
"""
import json
import math
import sys
import zlib
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
SOCLE = RACINE / "out" / "carte" / "socle"
DATA = RACINE / "unreal" / "VieuxCarre" / "Data"
SORTIE = DATA / "monde" / "herbe"
VOIE = None                                       # la voie ferrée de la carte (tools/socle_voie.py), lue par main()
DEMI_ROUTE = {"route": 3.6, "rue": 3.6, "rail": 2.6, "chemin": 1.5, "sentier": 0.7, "sente": 0.5}


def lire(f, defaut=None):
    if defaut is not None and not Path(f).exists():
        return defaut
    return json.loads(Path(f).read_text(encoding="utf-8"))


def rectangles_des_zones(man):
    """Emprises des zones faites à part, en repère de la carte : (centre, axe, demi-largeur, demi-profondeur) ; plus celles des zones naturelles."""
    R = man["repere"]
    c, s = math.cos(R["theta"]), math.sin(R["theta"])
    L = []
    for q in lire(DATA / "zones.json")["zones"].values():
        if not q.get("actif"):
            continue
        x0, y0, x1, y1 = q["emprise"]
        cap = math.radians(q["cap"])
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        u, v = q["u"] + mx * math.cos(cap) - my * math.sin(cap), q["v"] + mx * math.sin(cap) + my * math.cos(cap)
        du, dv = u - R["c_ville"][0], v - R["c_ville"][1]
        L.append((R["c_carte"][0] + c * du - s * dv, R["c_carte"][1] + s * du + c * dv, cap + R["theta"], (x1 - x0) / 2, (y1 - y0) / 2))
    for f in (RACINE / "monde" / "zones").glob("*/nature/unreal.json"):
        pose = RACINE / "out" / "zones" / f.parent.parent.name[:2] / "ue" / "pose" / "pose.json"
        if lire(f).get("monde", {}).get("actif") and pose.exists():
            x0, y0, x1, y1 = lire(pose)["boite"]
            L.append(((x0 + x1) / 2, (y0 + y1) / 2, 0.0, (x1 - x0) / 2, (y1 - y0) / 2))
    return L


def loin_du_rectangle(X, Y, cx, cy, cap, a, b):
    """Distance (m) à un rectangle tourné ; 0 dedans."""
    dx, dy = X - cx, Y - cy
    u, v = dx * math.cos(cap) + dy * math.sin(cap), -dx * math.sin(cap) + dy * math.cos(cap)
    return np.hypot(np.maximum(np.abs(u) - a, 0), np.maximum(np.abs(v) - b, 0))


def loin_de_la_ligne(X, Y, pts, portee):
    D = np.full(X.shape, 1e9)
    x0, y0 = X[0, 0], Y[0, 0]
    pas, n = X[0, 1] - X[0, 0], X.shape[0]
    for p, q in zip(pts[:-1], pts[1:]):
        i0, i1 = (int(np.clip((f(p[0], q[0]) + d - x0) / pas + e, 0, n)) for f, d, e in ((min, -portee, 0), (max, portee, 2)))
        j0, j1 = (int(np.clip((f(p[1], q[1]) + d - y0) / pas + e, 0, n)) for f, d, e in ((min, -portee, 0), (max, portee, 2)))
        if i1 <= i0 or j1 <= j0:
            continue
        W = np.s_[j0:j1, i0:i1]
        ax, ay = q[0] - p[0], q[1] - p[1]
        t = np.clip(((X[W] - p[0]) * ax + (Y[W] - p[1]) * ay) / max(ax * ax + ay * ay, 1e-9), 0, 1)
        D[W] = np.minimum(D[W], np.hypot(X[W] - p[0] - t * ax, Y[W] - p[1] - t * ay))
    return D


def terrain(ident, fiche, M, Z, zones):
    """Un bloc du socle et ce qui y est libre pour des plantes. -> None ou dict(X, Y, z (cm), P (poids du sol), libre (0 à 1), milieu, pas, n, x0, y0)."""
    d = SOCLE / "blocs" / ident
    if not (d / "terrain.npz").exists():
        return None
    t = np.load(d / "terrain.npz")
    pas = float(t["pas"])
    z, P = t["z_cm"].astype(np.int64), t["poids"] / 255.0
    n = z.shape[0]
    x0, y0 = fiche["boite"][:2]
    X, Y = np.meshgrid(x0 + pas * np.arange(n), y0 + pas * np.arange(n))
    i = np.clip(np.round((X - M["boite"][0]) / M["pas"]).astype(int), 0, M["nx"] - 1)
    j = np.clip(np.round((Y - M["boite"][1]) / M["pas"]).astype(int), 0, M["ny"] - 1)
    milieu, eau = Z["milieu"][j, i], Z["eau"][j, i]
    gy, gx = np.gradient(z / 100.0, pas)
    raide = np.clip((1 - 1 / np.sqrt(1 + gx * gx + gy * gy) - 0.16) * 6, 0, 1)
    libre = 1 - raide
    libre *= ~(np.nan_to_num(eau, nan=-1e9) > z / 100.0 - 0.15)
    for q in zones:
        libre *= np.clip((loin_du_rectangle(X, Y, *q) - 2) / 6, 0, 1)
    for l in lire(d / "lignes.json", []):
        r = DEMI_ROUTE.get(l["genre"], 3.0)
        libre *= np.clip((loin_de_la_ligne(X, Y, l["pts"], r + 4) - r) / 1.5, 0, 1)
    for g in lire(d / "poses.json", {}).values():
        if g["mode"] != "dim":
            continue
        for x, y, _, cap, a, b, *_ in g["poses"]:
            if a * b > 6:
                libre *= np.clip(loin_du_rectangle(X, Y, x, y, cap, a / 2, b / 2) / 1.0 - 0.3, 0, 1)
    if VOIE is not None and (d / "voie.npz").exists():       # ni herbe ni fleurs dans le ballast, les gares et les bouches de tunnel
        libre *= VOIE.degage(X.ravel(), Y.ravel()).reshape(X.shape)
    return dict(X=X, Y=Y, z=z, P=P, libre=libre, milieu=milieu, pas=pas, n=n, x0=x0, y0=y0)


def bloc(ident, fiche, M, Z, zones):
    t = terrain(ident, fiche, M, Z, zones)
    if t is None or t["pas"] > 2.01:                # décor lointain : on n'y marche pas
        return None
    P, z, libre, milieu, n, pas, x0, y0 = (t[k] for k in ("P", "z", "libre", "milieu", "n", "pas", "x0", "y0"))
    # le sol peint déjà de l'herbe par plaques sur la terre nue ; la vase au sec en porte aussi
    herbe, litiere = np.clip(P[..., 0] + 0.55 * P[..., 2] + 0.55 * P[..., 5], 0, 1) * libre, np.clip(P[..., 1], 0, 1) * libre
    culture = np.clip(P[..., 7], 0, 1) * libre
    if max(herbe.max(), litiere.max(), culture.max()) < 0.05:
        return None
    bas = int(z.min())
    haut = np.clip(z - bas, 0, 65535).astype("<u2")
    octets = b"".join([haut.tobytes(), *((np.round(q * 255).astype(np.uint8)).tobytes() for q in (herbe, litiere, culture)), milieu.astype(np.uint8).tobytes()])
    (SORTIE / f"{ident}.bin").write_bytes(zlib.compress(octets, 6))
    return dict(x=x0, y=y0, bas=bas, n=n, pas=pas)


def main():
    global VOIE
    voulus = sys.argv[1].split(",") if len(sys.argv) > 1 else None
    man, M, Z = lire(SOCLE / "manifeste.json"), lire(RACINE / "out" / "carte" / "monde.json"), np.load(RACINE / "out" / "carte" / "monde.npz")
    Z = {k: Z[k] for k in ("milieu", "eau")}
    if M.get("trains"):
        import socle_voie
        VOIE = socle_voie.charger(RACINE / "out" / "carte")
    T = lire(RACINE / "monde" / "commun" / "herbe.json")
    inconnus = {t for l in T["milieux"].values() for t in l} - set(T["tapis"]) | set(T["milieux"]) - set(M["milieux"])
    if inconnus:
        sys.exit("herbe.json : noms inconnus " + ", ".join(sorted(inconnus)))
    SORTIE.mkdir(parents=True, exist_ok=True)
    zones, f = rectangles_des_zones(man), SORTIE / "herbe.json"
    blocs = lire(f)["blocs"] if voulus and f.exists() else {}
    for ident, fiche in man["blocs"].items():
        if voulus is None or ident in voulus:
            r = bloc(ident, fiche, M, Z, zones)
            if r:
                blocs[ident] = r
            else:
                blocs.pop(ident, None)
                (SORTIE / f"{ident}.bin").unlink(missing_ok=True)
    f.write_text(json.dumps(dict(repere=man["repere"], taille=man["taille_bloc_m"], pres_m=T["pres_m"], loin_m=T["loin_m"], ombre_m=T["ombre_m"], tapis=T["tapis"],
                                 milieux=[T["milieux"].get(m, []) for m in M["milieux"]], blocs=blocs), ensure_ascii=False), encoding="utf-8")
    print(len(blocs), "blocs,", round(sum(q.stat().st_size for q in SORTIE.glob("*.bin")) / 1e6), "Mo")


if __name__ == "__main__":
    main()
