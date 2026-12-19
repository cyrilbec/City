"""Relevé des trajets de passants sur la place Jackson : aucun point de spline ne doit entrer dans le bassin de la fontaine (margelle + 0,6 m), sur le socle de la statue
et son massif (rayon 9,6 m), ni sur un banc, un lampadaire ou un arbre de la place.

    python tools/verif_trajets_place.py [nombre de trajets] [graine]

Rejoue la construction des chemins de unreal/scripts/foule.py (Pietons.marche, route_aller_retour, adoucit) hors d'Unreal (module `unreal` remplacé par un bouchon)
sur vie.json, depuis des points tirés au hasard dans les allées et les sorties de la place ; écrit le relevé dans out/vieux_carre/unreal/captures/trajets_place.json."""
import json
import math
import random
import sys
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parent.parent
u = mock.MagicMock()
u.Paths.project_dir.return_value = str(RACINE / "unreal" / "VieuxCarre") + "/"
sys.modules["unreal"] = u
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
import foule  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
rng = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
vie = json.loads((RACINE / "out" / "vieux_carre" / "vie.json").read_text(encoding="utf-8"))
city = json.loads((RACINE / "out" / "vieux_carre" / "city.json").read_text(encoding="utf-8"))
L = next(l for l in city["landmarks"] if l["type"] == "jackson_square")
ox, oy = L["origin"]
c, s = math.cos(L["angle"]), math.sin(L["angle"])
cx, cy = ox - s * L["depth"] / 2, oy + c * L["depth"] / 2
P = lambda x, y: (cx + c * x - s * y, cy + s * x + c * y)
# obstacles (x, y, rayon d'emprise + marge) d'après blender/square.py
OBST = {"fontaine": [(*P(0, 31.5), 2.7 + 0.6)], "statue et massif": [(cx, cy, 9.6)], "banc": [], "lampadaire": [], "arbre": []}
for sx in (-1, 1):
    for sy in (-1, 1):
        for r in (12.6, 25.0):
            a = math.atan2(sy, sx) + (.42 if r < 13 else .3)
            OBST["banc"].append((*P(r * math.cos(a), r * math.sin(a)), 0.9, 0.35, math.atan2(sy, sx) + 0.0 + (.42 if r < 13 else .3) + math.pi / 2 + L["angle"]))
        for x, y in ((10.2, 10.2), (3.4, 22), (46.88 - 4.5 + 2.2 - 0.0, 22)):
            OBST["lampadaire"].append((*P(sx * x, sy * y), 0.2 + 0.2))
        for x, y, r in ((20, 33, .5), (34, 19, .5), (34.5, 35, .5), (8.6, 21.5, .6), (16, 22, .3), (23, 9, .3)):
            OBST["arbre"].append((*P(sx * x, sy * y), r + 0.25))
net = foule.Pietons(vie)
dedans = [k for k, e in enumerate(net.E) if e["type"] in ("allee", "grille")]
pires, viol, points = {}, {}, 0
chaleur = {}                                         # passages par case de 0,25 m (image de contrôle)
for _ in range(N):
    k = rng.choice(dedans)
    t = rng.random()
    cap = rng.uniform(-180, 180)
    pts = net.marche(rng, k, t, cap, rng.uniform(40, 110))
    w = rng.uniform(0.25, 0.5) * min(net.largeur(k), net.larg_min, 3.0)
    route = foule.route_aller_retour(pts, w)
    if not route:
        continue
    route = foule.adoucit(route)
    dense = []
    for a, b in zip(route, route[1:] + route[:1]):
        n = max(1, int(math.dist(a[:2], b[:2]) / 0.25))
        dense += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    for x, y in dense:
        points += 1
        cle = (int(x // 0.25), int(y // 0.25))
        chaleur[cle] = chaleur.get(cle, 0) + 1
        for nom, lst in OBST.items():
            for o in lst:
                ox_, oy_, r = o[:3]
                if len(o) == 6:                              # rectangle orienté (banc : demi-longueur, demi-profondeur, cap de sa longueur) ; marge d'un demi-pas (0,25 m)
                    d = (x - ox_, y - oy_)
                    lg = abs(d[0] * math.cos(o[5]) + d[1] * math.sin(o[5])) - r
                    pr = abs(-d[0] * math.sin(o[5]) + d[1] * math.cos(o[5])) - o[4]
                    m = math.hypot(max(lg, 0), max(pr, 0)) - 0.25 if max(lg, pr) > 0 else max(lg, pr) - 0.25
                else:
                    m = math.hypot(x - ox_, y - oy_) - r
                if m < pires.get(nom, (9e9,))[0]:
                    pires[nom] = (round(m, 2), (round(x, 1), round(y, 1)))
                if m < 0 and nom != "lampadaire":            # un lampadaire est un poteau mince : seul le demi-tour d'un passant (traversée de toute la largeur) peut le frôler
                    viol[nom] = viol.get(nom, 0) + 1
def image(chemin, demi=30.0):
    """Carte de la place : passages des trajets (clair = fréquenté), disques des obstacles ; centre de l'image = bassin de la fontaine."""
    from PIL import Image, ImageDraw
    fx, fy, fr = OBST["fontaine"][0]
    ech = 14                                         # pixels par mètre
    n = int(2 * demi * ech)
    im = Image.new("RGB", (n, n), (24, 28, 24))
    px = im.load()
    mx = max(1, max(v for k, v in chaleur.items() if abs((k[0] + .5) * .25 - fx) < demi and abs((k[1] + .5) * .25 - fy) < demi))
    for (i, j), v in chaleur.items():
        x, y = (i + .5) * .25 - fx, (j + .5) * .25 - fy
        if abs(x) < demi and abs(y) < demi:
            a, b = int((x + demi) * ech), int((demi - y) * ech)
            g = int(60 + 195 * min(1.0, (v / mx) ** 0.5))
            for da in range(3):
                for db in range(3):
                    if 0 <= a + da < n and 0 <= b + db < n:
                        px[a + da, b + db] = (g, g, int(g * .6))
    d = ImageDraw.Draw(im)
    for nom, lst in OBST.items():
        for o in lst:
            x, y = o[0] - fx, o[1] - fy
            if abs(x) > demi or abs(y) > demi:
                continue
            r = o[2] if len(o) < 6 else 0.5
            col = {"fontaine": (60, 160, 255), "statue et massif": (255, 90, 60)}.get(nom, (230, 230, 230))
            a, b = (x + demi) * ech, (demi - y) * ech
            d.ellipse([a - r * ech, b - r * ech, a + r * ech, b + r * ech], outline=col, width=2)
    d.text((8, 6), "Trajets des passants sur la place Jackson (clair = passages ; bleu = bassin + marge 0,6 m ; rouge = statue et massif)", fill=(255, 255, 255))
    im.save(chemin)

res = {"trajets": N, "points_relevés": points, "marge_la_plus_faible_m (négatif = dans l'obstacle)": pires, "points_dans_un_obstacle": viol}
print(json.dumps(res, ensure_ascii=False, indent=1))
sortie = RACINE / "out" / "vieux_carre" / "unreal" / "captures"
sortie.mkdir(parents=True, exist_ok=True)
(sortie / "trajets_place.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
image(sortie / "trajets_place.png")
sys.exit(1 if viol else 0)
