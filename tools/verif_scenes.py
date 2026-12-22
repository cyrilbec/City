"""Vérifie hors Unreal les scènes de rue (unreal/scripts/scenes.py) : places, chevauchements pendant toute la durée des scènes, distance aux objets, monde par rue et par heure ; cartes PNG.

    VC_SCENES_CACHE=<fichier.pkl> python tools/verif_trajets_obstacles.py      (une fois, une dizaine de minutes : le placement de la foule)
    python tools/verif_scenes.py <fichier.pkl> [--cartes <dossier>] [--json <sortie scenes_vie.json>]

Code 1 si une faute reste.
"""
import json
import math
import pickle
import sys
import time
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RACINE), str(RACINE / "unreal" / "scripts"), str(RACINE / "tools")]
COULEURS = {"galerie": (205, 40, 130), "public": (230, 120, 0), "billet": (150, 60, 0), "photo": (0, 120, 220), "selfie": (0, 170, 200), "montre": (60, 90, 220), "carte_tel": (90, 60, 200), "adosse": (120, 80, 40),
            "portier": (190, 0, 0), "visite": (0, 140, 60), "file": (120, 150, 0), "visiteur": (140, 0, 160), "seul": (110, 110, 110), "assis": (170, 170, 170)}


def contexte(cache):
    from verif_trajets_obstacles import Faux
    sys.modules["unreal"] = Faux()
    import foule
    import obstacles
    d = pickle.load(open(cache, "rb"))
    vus = {}
    for q in d["posees"]:                                      # noms uniques (caches d'avant la correction de foule.py : tout le public portait le même)
        vus[q["acteur"]] = vus.get(q["acteur"], 0) + 1
        if vus[q["acteur"]] > 1:
            q["acteur"] += f"_{vus[q['acteur']]}"
    ex = RACINE / "out" / "vieux_carre" / "unreal"
    vie = json.loads((ex.parent / "vie.json").read_text(encoding="utf-8"))
    inv = json.loads((ex.parent / "passants" / "passants.json").read_text(encoding="utf-8"))
    obs, net = obstacles.Obstacles(ex, ex.parent / "city.json"), foule.Pietons(vie)
    foule.reserve_musiciens(vie, obs, {(p["personnage"], p["variante"]): p for p in inv["personnages"]})

    def permis(x, y):
        pr = net.proche(x, y, 4.0)
        return bool(pr) and pr[2] <= max(net.largeur(pr[0]) / 2 - 0.15, 0.5)
    return dict(d, vie=vie, net=net, obs=obs, permis=permis, interdit=foule.interdit, export=ex, city=ex.parent / "city.json", graine=foule.GRAINE + 83, clips=inv["clips"])


def carte(sortie, zone, k, ctx, plan):
    from PIL import Image, ImageDraw
    x0, y0, x1, y1 = zone
    im = Image.new("RGB", (int((x1 - x0) * k), int((y1 - y0) * k)), (246, 244, 239))
    d = ImageDraw.Draw(im)
    P = lambda x, y: ((x - x0) * k, (y1 - y) * k)
    for ob in ctx["obs"].liste:
        b = ob.boite
        if b[0] > x1 or b[2] < x0 or b[1] > y1 or b[3] < y0:
            continue
        haut = ob.z0 > 1.9
        if ob.genre == "poly":
            d.polygon([P(*q) for q in ob.g], fill=(214, 204, 192))
        elif ob.genre == "disque":
            x, y, r = ob.g
            d.ellipse([*P(x - r, y + r), *P(x + r, y - r)], fill=(150, 145, 135))
        else:
            cx, cy, ux, uy, hx, hy = ob.g
            d.polygon([P(cx + a * ux * hx - c * uy * hy, cy + a * uy * hx + c * ux * hy) for a, c in ((1, 1), (1, -1), (-1, -1), (-1, 1))], fill=(190, 170, 160) if haut else (150, 145, 135))
    for _l, r, c in ctx["routes"]:
        if any(x0 < q[0] < x1 and y0 < q[1] < y1 for q in r):
            d.line([P(q[0], q[1]) for q in r] + [P(*r[0][:2])], fill=(196, 214, 232), width=1)

    def corps(x, y, cap, coul, r=.26):
        X, Y = P(x, y)
        R = r * k
        d.ellipse([X - R, Y - R, X + R, Y + R], fill=coul)
        a = math.radians(cap)
        d.line([(X, Y), (X + .5 * k * math.cos(a), Y - .5 * k * math.sin(a))], fill=(20, 20, 20), width=max(1, int(k / 9)))
    for p in ctx["posees"]:
        corps(p["x"], p["y"], p["cap"], (190, 200, 190))
    for s in plan["scenes"]:
        c = COULEURS.get(s["genre"], (0, 0, 0))
        for m in s["membres"]:
            for e in m["etapes"]:
                if e["type"] == "marche":
                    d.line([P(q[0], q[1]) for q in e["pts"]], fill=c, width=2)
            for e in m["etapes"]:
                if e["type"] != "marche":
                    corps(e["x"], e["y"], e["cap"], c)
    im.save(sortie)


def main():
    a = sys.argv[1:]
    ctx = contexte(a[0])
    import scenes
    t = time.time()
    plan = scenes.planifie(ctx)
    fautes = scenes.controle(ctx, plan)
    print("scènes en", round(time.time() - t, 1), "s :", json.dumps(plan["bilan"], ensure_ascii=False))
    print("par genre :", dict(Counter(s["genre"] for s in plan["scenes"])))
    M, pr = plan["monde"], plan["profils"]
    heures = (4, 8, 10, 12, 15, 18, 21, 23)
    par = {}
    for x, y, s, f in plan["heures"]:
        par.setdefault(M.rue(x, y) or "places", []).append((s, f))
    print(f"{'présents par heure':24s}", *[f"{h:>5d}h" for h in heures])
    for r, L in sorted(par.items(), key=lambda q: -len(q[1])):
        print(f"{r:24s}", *[f"{sum(pr[f][h] > s for s, f in L):6d}" for h in heures])
    print(f"{'total':24s}", *[f"{sum(pr[f][h] > s for L in par.values() for s, f in L):6d}" for h in heures])
    print("fautes :", len(fautes), Counter((q["scene"], q["partie"], q.get("objet")) for q in fautes).most_common(12))
    for q in fautes[:12]:
        print("  ", q)
    if "--json" in a:
        scenes.ecrit(plan, a[a.index("--json") + 1])
    if "--cartes" in a:
        d = Path(a[a.index("--cartes") + 1])
        d.mkdir(parents=True, exist_ok=True)
        carte(d / "carte_place.png", (-55, -338, 65, -202), 12, ctx, plan)
        carte(d / "carte_bourbon.png", (-165, -14, 5, 6), 11, ctx, plan)
        carte(d / "carte_royal.png", (-55, -122, 115, -102), 11, ctx, plan)
        carte(d / "carte_quartier.png", (-420, -345, 420, 20), 2.4, ctx, plan)
    sys.exit(1 if fautes else 0)


if __name__ == "__main__":
    main()
