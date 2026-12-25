"""Étape « infiltrer » : à quels moments peut-on partir et traverser sans être vu ?

    python tools/histoires/infiltration.py <id> <étape> [--vitesse 105] [--marge 60]

Rejoue les rondes de la fiche sans Unreal et sans les murs (donc prudemment), depuis « reprise » (ou « joueur »),
en passant par les points de « essai » sans s'arrêter. Rend les attentes sûres, en secondes, à mettre dans le
premier point d'essai : {"a": <départ>, "attendre": N}. Aucune fenêtre : le niveau est à revoir, ou le trajet.
"""
import argparse
import json
import math
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
DT = 0.2


def ronde(etape, garde, duree=240.0):
    """Position et cap du garde à chaque pas de temps (mêmes pauses que VCObjInfiltrer)."""
    points = [p[:2] for p in garde["ronde"]]
    pos, suivant, attente, t = list(points[0]), 0, 0.0, 0.0
    cap = etape.get("presents", {}).get(garde["qui"], {}).get("cap", 0.0)
    pas = garde.get("vitesse", 80) * DT
    trace = []
    while t < duree:
        trace.append((pos[0], pos[1], cap))
        t += DT
        if attente > 0:
            attente -= DT
            continue
        v = suivant % len(points)
        dx, dy = points[v][0] - pos[0], points[v][1] - pos[1]
        d = math.hypot(dx, dy)
        if d <= pas + 1:
            pos, suivant = list(points[v]), (v + 1) % len(points)
            for p in garde.get("pauses", []):
                if p["i"] == v:
                    attente, cap = p.get("duree", 3.0), p.get("cap", cap)
                    break
        else:
            pos[0] += dx / d * pas
            pos[1] += dy / d * pas
            cap = math.degrees(math.atan2(dy, dx))
    return trace


def main():
    a = argparse.ArgumentParser()
    a.add_argument("histoire")
    a.add_argument("etape")
    a.add_argument("--vitesse", type=float, default=105.0, help="marche accroupie du joueur, cm/s")
    a.add_argument("--marge", type=float, default=60.0, help="ajoutée à la portée des gardes, cm")
    o = a.parse_args()
    fiche = RACINE / "unreal/VieuxCarre/Data/histoires" / o.histoire / "histoire.json"
    etape = json.loads(fiche.read_text(encoding="utf-8"))["etapes"][o.etape]
    depart = etape.get("reprise") or etape.get("joueur")
    if not depart or not etape.get("essai"):
        raise SystemExit("il faut « reprise » (ou « joueur ») et « essai » dans l'étape")
    depart = tuple(depart[:2])
    points = [tuple(e["a"][:2]) for e in etape["essai"] if "a" in e]
    if points and math.dist(points[0], depart) < 1:
        points = points[1:]
    pistes = [(g, ronde(etape, g)) for g in etape["gardes"]]

    def vu(p, k):
        for g, trace in pistes:
            x, y, cap = trace[min(k, len(trace) - 1)]
            d = math.dist(p, (x, y))
            angle = abs((math.degrees(math.atan2(p[1] - y, p[0] - x)) - cap + 180) % 360 - 180)
            if d <= g.get("portee", 900) + o.marge and (angle <= g.get("champ", 100) / 2 + 5 or (d < 150 and angle < 115)):
                return g["qui"]
        return None

    def traverser(k):
        ici = depart
        for la in points:
            n = int(math.dist(ici, la) / o.vitesse / DT) + 1
            for j in range(1, n + 1):
                if vu((ici[0] + (la[0] - ici[0]) * j / n, ici[1] + (la[1] - ici[1]) * j / n), k + j):
                    return False
            ici, k = la, k + n
        return True

    fenetres, limite = [], 0.0
    for k in range(int(120 / DT)):
        if vu(depart, k):
            break
        limite = (k + 1) * DT
        if traverser(k):
            t = round(k * DT, 1)
            if fenetres and t - fenetres[-1][1] <= DT + 0.01:
                fenetres[-1][1] = t
            else:
                fenetres.append([t, t])
    print(f"{o.histoire} / {o.etape} : départ {depart}, sûr sur place pendant {limite:.0f} s")
    if fenetres:
        print("partir entre : " + " ; ".join(f"{d} et {f} s" for d, f in fenetres))
    else:
        print("aucune traversée d'une traite : revoir le trajet d'essai, ou prévoir des arrêts en cachette")


if __name__ == "__main__":
    main()
