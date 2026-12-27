"""La grande carte avec l'étendue réelle de chaque zone et ce qui y est construit dans Unreal.

    python tools/carte_territoires.py              -> out/carte/monde_territoires.png   (quelques secondes, sans Blender ni Unreal)
    python tools/carte_territoires.py rectangles   -> out/carte/monde_rectangles.png    (zones de travail de monde/zones/)

Étendue : le milieu de chaque case de out/carte/monde.npz et la correspondance ZONE_DE de carte_blocs.py ; le Garden District, qui n'a
pas de milieu à lui, est le couloir de son avenue. Contours lissés : les vraies limites sont des fondus de 500 à 800 m.
Cadres « posé » : emprises de unreal/VieuxCarre/Data/zones.json et du Vieux Carré (data/carte/socle.json).
AILLEURS se tient à la main : zones détaillées qui ont encore leur propre carte Unreal.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
from carte_blocs import ZONE_DE  # noqa: E402
from carte_habillage import COULEURS, CREME, ENCRE, OR, police  # noqa: E402

SORTIE = RACINE / "out" / "carte"
AILLEURS = {12: "L_RouteFleuve", 4: "L_Montagne"}
COULOIR_GD = 330                     # mètres de part et d'autre de l'avenue St. Charles
LARGE = 3200                         # largeur de l'image
FENETRE = (-1000.0, -4900.0, 5000.0, -900.0)       # agrandissement : la ville et ses abords
# décalage du nom par rapport au centre donné par monde.json, en mètres
DECALE = {1: (1800, 500), 3: (0, 350), 5: (-100, 250), 11: (-600, 300), 10: (300, 250), 14: (-40, -660), 15: (500, -100)}

M = json.loads((SORTIE / "monde.json").read_text(encoding="utf-8"))
G = np.load(SORTIE / "monde.npz")
CFG = json.loads((RACINE / "data" / "carte" / "socle.json").read_text(encoding="utf-8"))["vieux_carre"]
POSEES = {k: v for k, v in json.loads((RACINE / "unreal/VieuxCarre/Data/zones.json").read_text(encoding="utf-8"))["zones"].items() if v.get("actif")}
NUM_POSEE = {"bayou": 10, "garden": 13}            # par nom : le « numero » de zones.json n'est pas celui des profils
NOMS = {z["num"]: z["nom"] for z in M["zones"]}
X0, Y0, X1, Y1 = M["boite"]
PAS = M["pas"]


def ville_vers_carte(u, w):
    """Repère de la ville (et d'Unreal) -> carte ; inverse de vers_ville dans socle_export.py."""
    cx, cy, ang = M["ville"]["cathedrale"]
    t = ang - CFG["cap_cathedrale_ville_rad"]
    du, dw = u - CFG["cathedrale_ville"][0], w - CFG["cathedrale_ville"][1]
    return cx + math.cos(t) * du - math.sin(t) * dw, cy + math.sin(t) * du + math.cos(t) * dw


def emprise(Z):
    x0, y0, x1, y1 = Z["emprise"]
    c, s = math.cos(math.radians(Z["cap"])), math.sin(math.radians(Z["cap"]))
    return [ville_vers_carte(Z["u"] + a * c - b * s, Z["v"] + a * s + b * c) for a, b in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def cadres():
    """{numéro de zone: coins sur la carte} de ce qui est détaillé et posé dans L_Monde."""
    res = {NUM_POSEE[k]: emprise(Z) for k, Z in POSEES.items()}
    x0, y0, x1, y1 = CFG["emprise_terre"]
    if CFG["actif"]:
        res[14] = [ville_vers_carte(*p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    return res


def territoires():
    """Numéro de zone de chaque case (0 : campagne ou mer), contours lissés."""
    mil, genre = G["milieu"], G["genre"]
    table = np.array([ZONE_DE.get(n, 0) for n in M["milieux"]], np.uint8)
    z = table[mil]
    ny, nx = z.shape
    d = Image.new("L", (nx, ny))                                     # couloir de l'avenue
    gd = [((x - X0) / PAS, (y - Y0) / PAS) for x, y in (p[:2] for p in M["ville"]["gd"])]
    ImageDraw.Draw(d).line(gd, fill=1, width=1)
    loin = ndi.distance_transform_edt(np.asarray(d) == 0) * PAS
    z[(loin < COULOIR_GD) & (genre != 2) & (z != 14) & np.isnan(G["eau"])] = 13
    z[(genre == 2) | ((genre == 1) & ~np.isin(z, (2, 11)))] = 0      # ni le fleuve ni la mer, sauf fjords et delta
    petit = z[::2, ::2]
    meilleur, score = np.zeros(petit.shape, np.uint8), np.full(petit.shape, -1.0, np.float32)
    for k in range(19):
        s = ndi.gaussian_filter((petit == k).astype(np.float32), 3 if k in (13, 14, 16, 17) else 7)
        f = s > score
        meilleur[f], score[f] = k, s[f]
    r = np.repeat(np.repeat(meilleur, 2, 0), 2, 1)[:ny, :nx]
    r[(genre == 2) | ((genre == 1) & ~np.isin(r, (2, 11)))] = 0
    return r


def fond():
    """Relief peint, ombré, avec la mer plus sombre au large."""
    sol, h = G["sol"].astype(np.float32), G["h"].astype(np.float32)
    gy, gx = np.gradient(h, PAS)
    om = np.clip(1 + (gx * 0.6 - gy * 0.6) * 0.6, 0.55, 1.3)[..., None]
    mouille = ~np.isnan(G["eau"])
    cote = ndi.distance_transform_edt(mouille[::2, ::2]) * 2 * PAS               # la mer fonce avec la distance à la côte
    prof = np.clip(np.repeat(np.repeat(cote, 2, 0), 2, 1)[:h.shape[0], :h.shape[1], None] / 900.0, 0, 1) ** 0.7
    eau = np.array((104, 160, 176), np.float32) * (1 - prof) + np.array((26, 62, 96), np.float32) * prof
    xs = X0 + np.arange(h.shape[1]) * PAS
    part = (G["genre"] == 2) * np.clip((8400 - xs) / 1800, 0, 1)[None, :]          # le fleuve se perd dans la mer à l'est
    eau = eau * (1 - part[..., None]) + np.array((150, 134, 106), np.float32) * part[..., None]
    return np.where(mouille[..., None], eau, np.clip(sol * om, 0, 255))


def colore(base, z):
    pal = np.zeros((32, 3), np.float32)
    for k, c in COULEURS.items():
        pal[k] = c
    a = np.where(z > 0, 0.44, 0.0)[..., None]
    im = base * (1 - a) + pal[z] * a
    gris = im.mean(2, keepdims=True)                                 # la campagne reste neutre
    im = np.where((z == 0)[..., None] & np.isnan(G["eau"])[..., None], gris * 0.55 + im * 0.45, im)
    return im


def liseres(z, larg):
    """Bord de chaque zone, du côté intérieur."""
    bord = np.zeros(z.shape, bool)
    for ax in (0, 1):
        dif = np.diff(z.astype(np.int16), axis=ax) != 0
        a, b = [slice(None)] * 2, [slice(None)] * 2
        a[ax], b[ax] = slice(1, None), slice(None, -1)
        bord[tuple(a)] |= dif
        bord[tuple(b)] |= dif
    return ndi.binary_dilation(bord, iterations=larg)


def extrait(im, z, boite, larg):
    """Morceau de la carte, nord en haut, et la projection mètres -> pixels."""
    x0, y0, x1, y1 = boite
    e = larg / (x1 - x0)
    haut = int(round((y1 - y0) * e))
    j = np.clip(((x0 + (np.arange(larg) + 0.5) / e) - X0) / PAS, 0, z.shape[1] - 1)
    i = np.clip(((y1 - (np.arange(haut) + 0.5) / e) - Y0) / PAS, 0, z.shape[0] - 1)
    I, J = np.meshgrid(i, j, indexing="ij")
    c = np.dstack([ndi.map_coordinates(im[..., k], [I, J], order=1) for k in range(3)])
    zz = z[np.rint(I).astype(int), np.rint(J).astype(int)]
    zz = ndi.median_filter(zz, 5) if larg / z.shape[1] * (X1 - X0) / (x1 - x0) > 1.5 else zz
    b = liseres(zz, 1)
    c[b] = c[b] * 0.25 + np.array((255, 250, 235)) * 0.75
    return Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)), (lambda p: ((p[0] - x0) * e, (y1 - p[1]) * e))


def traces(d, P, k):
    for r in M["rail"]:
        d.line([P(p) for p in r], fill=(40, 34, 34), width=max(1, int(2 * k)))
    for r in M["routes"]:
        d.line([P(p) for p in r], fill=(70, 52, 40), width=int(5 * k), joint="curve")
        d.line([P(p) for p in r], fill=(250, 232, 190), width=int(3 * k), joint="curve")


def cadre(d, P, coins, k):
    q = [P(c) for c in coins]
    for larg, coul in ((int(9 * k), ENCRE), (int(5 * k), OR)):
        d.line(q + q[:2], fill=coul, width=larg, joint="curve")


def pastille(d, x, y, n, r):
    d.ellipse((x - r, y - r, x + r, y + r), fill=COULEURS[n], outline=CREME, width=max(2, r // 9))
    d.text((x, y), str(n), font=police(r * 1.15, "g"), fill=(255, 255, 255), anchor="mm", stroke_width=2, stroke_fill=ENCRE)


def nom(d, x, y, n, t):
    """Pastille et nom, sur une ou deux lignes, centrés sur (x, y)."""
    mots, f = NOMS[n].upper().split(" "), police(t, "g")
    lignes = [" ".join(mots)]
    if len(lignes[0]) > 11 and len(mots) > 1:
        c = min(range(1, len(mots)), key=lambda i: abs(len(" ".join(mots[:i])) - len(" ".join(mots[i:]))))
        lignes = [" ".join(mots[:c]), " ".join(mots[c:])]
    r = int(t * 0.85)
    w = max(d.textlength(li, font=f) for li in lignes)
    x0 = x - (w + 2.4 * r) / 2
    pastille(d, x0 + r, y, n, r)
    for i, li in enumerate(lignes):
        d.text((x0 + 2.4 * r, y + (i - (len(lignes) - 1) / 2) * t * 1.08), li, font=f, fill=CREME, anchor="lm", stroke_width=max(3, int(t / 9)), stroke_fill=ENCRE)


def etat(n, poses):
    if n in poses:
        return 2, {14: "détaillé et posé (à sa place)", 10: "village détaillé et posé", 13: "avenue détaillée et posée"}[n]
    if n in AILLEURS:
        return 1, "une partie détaillée, sur sa propre carte"
    return 0, "relief et formes provisoires"


def marque(d, x, y, niveau, r):
    """Carré plein : posé ; à moitié : fait à part ; vide : provisoire."""
    b = (x - r, y - r, x + r, y + r)
    d.rectangle(b, fill=(238, 226, 198), outline=ENCRE, width=3)
    if niveau:
        d.rectangle((x - r, y - r if niveau == 2 else y, x + r, y + r), fill=OR if niveau == 2 else (214, 176, 110), outline=ENCRE, width=3)


def main():
    z, poses = territoires(), cadres()
    im = colore(fond(), z)
    km2 = {n: float((z == n).sum()) * PAS * PAS / 1e6 for n in NOMS}

    carte, P = extrait(im, z, (X0, Y0, X1, Y1), LARGE)
    d = ImageDraw.Draw(carte)
    traces(d, P, 1.0)
    for c in poses.values():
        cadre(d, P, c, 0.8)
    a, b = P((FENETRE[0], FENETRE[3])), P((FENETRE[2], FENETRE[1]))
    d.rectangle((*a, *b), outline=CREME, width=4)
    dans = {12, 13, 14, 16, 17}                                      # nommées en petit : lisibles sur l'agrandissement
    for n in NOMS:
        x, y = next(q["xy"] for q in M["zones"] if q["num"] == n)
        dx, dy = DECALE.get(n, (0, 0))
        px, py = P((x + dx, y + dy))
        if n in dans:
            pastille(d, px, py, n, 26)
        else:
            nom(d, px, py, n, 46)
    f = police(46, "i")
    for t, p in (("Mississippi", (-1300, -4330)), ("Océan du Couchant", (-9400, 3200)), ("Mer du Levant", (9500, 1500)), ("Golfe du Croissant", (1500, -6700))):
        d.text(P(p), t, font=f, fill=(214, 232, 240), anchor="mm", stroke_width=2, stroke_fill=(24, 50, 76))
    x, y = 70, carte.height - 80
    e = LARGE / (X1 - X0)
    for i in range(4):
        d.rectangle((x + i * 1000 * e, y, x + (i + 1) * 1000 * e, y + 16), fill=CREME if i % 2 else OR, outline=ENCRE, width=2)
    d.text((x, y - 34), "4 km", font=police(34, "g"), fill=CREME, anchor="lm", stroke_width=3, stroke_fill=ENCRE)
    d.text((LARGE - 90, 150), "N", font=police(60, "g"), fill=CREME, anchor="mm", stroke_width=4, stroke_fill=ENCRE)
    d.polygon([(LARGE - 90, 30), (LARGE - 62, 112), (LARGE - 90, 94), (LARGE - 118, 112)], fill=OR, outline=ENCRE)
    d.text((70, 90), "La grande carte et ses dix-huit zones", font=police(84, "g"), fill=CREME, anchor="lm", stroke_width=5, stroke_fill=ENCRE)

    larg2 = 1720
    zoom, Q = extrait(im, z, FENETRE, larg2)
    d2 = ImageDraw.Draw(zoom)
    traces(d2, Q, 1.6)
    for c in poses.values():
        cadre(d2, Q, c, 1.3)
    for n, p in {12: (-330, -3650), 13: (1130, -3480), 14: (2560, -3960), 16: (4130, -3500), 17: (2950, -2950), 10: (2500, -1500)}.items():
        nom(d2, *Q(p), n, 44)
    d2.rectangle((0, 0, zoom.width - 1, zoom.height - 1), outline=ENCRE, width=6)

    marge, pas = 60, 76
    haut2 = max(zoom.height + 330, 150 + pas * 18 + 60)
    page = Image.new("RGB", (LARGE, carte.height + haut2), (238, 226, 198))
    page.paste(carte, (0, 0))
    y0 = carte.height + 110
    d = ImageDraw.Draw(page)
    d.text((marge, y0 - 48), "La ville et ses abords, agrandis (6 km de large)", font=police(46, "g"), fill=ENCRE, anchor="lm")
    page.paste(zoom, (marge, y0))
    y = y0 + zoom.height + 60
    for niveau, t in ((2, "détaillé et posé dans la grande carte (cadres dorés)"), (1, "une partie détaillée, encore sur sa propre carte Unreal"),
                      (0, "terrain, eau et chemins posés ; arbres et maisons provisoires")):
        marque(d, marge + 20, y, niveau, 18)
        d.text((marge + 60, y), t, font=police(38), fill=ENCRE, anchor="lm")
        y += 56
    d.text((marge, y + 6), "Sans couleur : campagne entre les zones. Les limites sont en réalité des fondus de 500 à 800 m.", font=police(34, "i"), fill=(90, 70, 50), anchor="lm")
    x = marge + larg2 + 70
    d.text((x, y0 - 48), "Zones", font=police(46, "g"), fill=ENCRE, anchor="lm")
    d.text((LARGE - marge, y0 - 48), "km²", font=police(38, "i"), fill=(90, 70, 50), anchor="rm")
    for i, n in enumerate(sorted(NOMS)):
        y = y0 + 34 + i * pas
        niveau, t = etat(n, poses)
        pastille(d, x + 28, y, n, 28)
        marque(d, x + 88, y, niveau, 17)
        d.text((x + 124, y - 15), NOMS[n], font=police(38, "g"), fill=ENCRE, anchor="lm")
        d.text((x + 124, y + 20), t, font=police(28), fill=(100, 78, 56), anchor="lm")
        d.text((LARGE - marge, y), ("%.1f" % km2[n]).replace(".", ","), font=police(36), fill=ENCRE, anchor="rm")
    page.save(SORTIE / "monde_territoires.png")
    print(SORTIE / "monde_territoires.png", page.size, {NOMS[n]: round(v, 1) for n, v in km2.items()})


def rectangles():
    """Les zones de travail : rectangles de blocs entiers (monde/zones/, tools/structure.py) sur le terrain naturel."""
    import structure
    Z = structure.zones()
    coul = COULEURS
    coul.setdefault(19, (170, 96, 120))
    im = fond()
    carte, P = extrait(im, np.zeros(im.shape[:2], np.uint8), (X0, Y0, X1, Y1), LARGE)
    voile = Image.new("RGBA", carte.size, (0, 0, 0, 0))
    v = ImageDraw.Draw(voile)
    for z in Z:
        for x0, y0, x1, y1 in z["boites"]:
            v.rectangle((*P((x0, y1)), *P((x1, y0))), fill=(*coul[z["numero"]], 40 if z["numero"] == 18 else 92))
    carte = Image.alpha_composite(carte.convert("RGBA"), voile).convert("RGB")
    d = ImageDraw.Draw(carte)
    traces(d, P, 1.0)
    for z in Z:
        for x0, y0, x1, y1 in z["boites"]:
            a, b = P((x0, y1)), P((x1, y0))
            d.rectangle((*a, *b), outline=ENCRE, width=9)
            d.rectangle((a[0] + 2, a[1] + 2, b[0] - 2, b[1] - 2), outline=CREME, width=4)
    for z in Z:
        for s in z["secteurs"]:
            p = structure.place(s)
            if p:
                cadre(d, P, structure.coins(p), 0.7)
    noms = {z["numero"]: z["nom"] for z in Z}
    NOMS.update(noms)
    for z in Z:
        n = z["numero"]
        x0, y0, x1, y1 = z["boites"][-1]
        px, py = P(((x0 + x1) / 2, (y0 + y1) / 2))
        larg, haut = (x1 - x0) * LARGE / (X1 - X0), (y1 - y0) * LARGE / (X1 - X0)
        if larg < 300:                                               # petit rectangle : le numéro, au coin
            q = P((x0, y1))
            pastille(d, q[0] + 34, q[1] + 34, n, 25)
        else:
            nom(d, px, py, n, 46 if larg > 480 else 38)
    d.text((70, 90), "Les dix-neuf zones de travail", font=police(84, "g"), fill=CREME, anchor="lm", stroke_width=5, stroke_fill=ENCRE)
    pas, col = 74, 7
    page = Image.new("RGB", (LARGE, carte.height + 190 + pas * col + 90), (238, 226, 198))
    page.paste(carte, (0, 0))
    d = ImageDraw.Draw(page)
    y0 = carte.height + 70
    d.text((60, y0), "Des rectangles de blocs entiers de 500 m, sans trou ni chevauchement. Cadres dorés : ce qui est détaillé et posé.", font=police(42, "i"), fill=(90, 70, 50), anchor="lm")
    for i, z in enumerate(Z):
        x, y = 60 + (i // col) * 1050, y0 + 90 + (i % col) * pas
        b = z["boites"]
        pastille(d, x + 28, y, z["numero"], 27)
        d.text((x + 76, y - 14), z["nom"], font=police(38, "g"), fill=ENCRE, anchor="lm")
        t = "blocs %s à %s, %s x %s km" % (*z["blocs"][0], *(("%g" % (k / 1000)).replace(".", ",") for k in (b[0][2] - b[0][0], b[0][3] - b[0][1])))
        d.text((x + 76, y + 21), t if len(b) == 1 else "le large : trois bandes à l'ouest, à l'est et au sud", font=police(28), fill=(100, 78, 56), anchor="lm")
    page.save(SORTIE / "monde_rectangles.png")
    print(SORTIE / "monde_rectangles.png", page.size)


if __name__ == "__main__":
    rectangles() if sys.argv[1:] == ["rectangles"] else main()
