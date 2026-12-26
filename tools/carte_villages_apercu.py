"""Aperçus à plat des villages, après carte_monde.py : python tools/carte_villages_apercu.py

Dans out/carte, nord en haut : apercu_villages.png (tout le monde : bourgs, hameaux, fermes), apercu_fermes.png (le nom
de chaque ferme), planche_villages.png (le plan de chaque bourg et hameau), apercu_iles.png (les îles du large) et gros plans
village_<id>.png.
Des arguments remplacent les gros plans : python tools/carte_villages_apercu.py b_pierrerousse z06_bourg_adobe
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "out" / "carte"
sys.path.insert(0, str(RACINE / "tools"))
from carte_villages import CULTURES, RAYURES  # noqa: E402

M = json.loads((SORTIE / "monde.json").read_text(encoding="utf-8"))
G = np.load(SORTIE / "monde.npz")
V = json.loads((RACINE / "data" / "carte" / "villages.json").read_text(encoding="utf-8"))
X0, Y0, PAS = M["boite"][0], M["boite"][1], M["pas"]
H, EAU, SOL, VEG, BATI = G["h"], G["eau"], G["sol"], G["veg"], G["bati"]
TYPES = {v: k for k, v in M["bati_types"].items()}
ZONES = {z["num"]: z["nom"] for z in M["zones"]}
ZONES[0] = "Campagne"


def police(taille, gras=False):
    for nom in (("georgiab.ttf" if gras else "georgia.ttf"), ("arialbd.ttf" if gras else "arial.ttf")):
        try:
            return ImageFont.truetype("C:/Windows/Fonts/" + nom, taille)
        except OSError:
            pass
    return ImageFont.load_default(taille)


def texte(d, xy, t, p, coul=(28, 20, 14), halo=(250, 244, 228), ancre="mm"):
    d.text(xy, t, font=p, fill=coul, anchor=ancre, stroke_width=3, stroke_fill=halo)


def nord(d, x, y, r):
    d.polygon([(x, y - r), (x + r * 0.62, y + r * 0.7), (x, y + r * 0.3), (x - r * 0.62, y + r * 0.7)], fill=(30, 22, 16), outline=(250, 244, 228))
    texte(d, (x, y + r * 1.5), "N", police(int(r * 1.2), True))


def relief():
    """Sol peint ombré, eau comprise ; ligne 0 au sud, comme la grille."""
    col = SOL[..., :3].astype(np.float32)
    if col.max() <= 1.5:
        col = col * 255
    gy, gx = np.gradient(H.astype(np.float32), PAS)
    om = np.clip(1.0 + (-gx * -0.6 + -gy * 0.6) * 0.55, 0.62, 1.28)[..., None]
    col = np.clip(col * om, 0, 255)
    col[~np.isnan(EAU)] = (112, 152, 164)
    return col.astype(np.uint8)


FOND = relief()


def fenetre(x, y, cote, taille):
    """Extrait carré de « cote » mètres autour de (x, y), nord en haut, et la projection monde -> image."""
    u = (np.arange(taille) + 0.5) / taille
    xs = x - cote / 2 + u * cote
    ys = y + cote / 2 - u * cote
    jj = (xs - X0) / PAS
    ii = (ys - Y0) / PAS
    I, J = np.meshgrid(ii, jj, indexing="ij")
    im = np.dstack([ndi.map_coordinates(FOND[..., k].astype(np.float32), [I, J], order=1, mode="nearest") for k in range(3)])
    e = taille / cote
    return Image.fromarray(im.astype(np.uint8)), lambda p: ((p[0] - (x - cote / 2)) * e, ((y + cote / 2) - p[1]) * e), e


def lignes(d, P, e, x, y, cote):
    def trace(pts, coul, larg):
        a = np.array([p[:2] for p in pts], float)
        if len(a) > 1 and (np.abs(a - (x, y)).max(axis=1) < cote).any():
            d.line([P(p) for p in a], fill=coul, width=max(1, int(larg * e)), joint="curve")

    for r in M["reseau"]:
        trace(r["pts"], (150, 116, 80), 2.2)
    for r in M.get("sentiers", []):
        trace(r, (150, 116, 80), 2.0)
    for r in M.get("rues_villages", []):
        trace(r, (214, 188, 148), 6.0)
    for r in M.get("chemins", []) + M.get("rues", []):
        trace(r, (196, 170, 132), 6.0)
    for r in M["routes"]:
        trace(r, (84, 66, 50), 9.0)
        trace(r, (222, 200, 164), 6.0)
    for r in M["rail"]:
        trace(r, (48, 40, 36), 3.0)


def rectangle(cx, cy, ang, lx, ly):
    u = np.array((math.cos(ang), math.sin(ang))) * lx / 2
    n = np.array((-math.sin(ang), math.cos(ang))) * ly / 2
    c = np.array((cx, cy))
    return [c - u - n, c + u - n, c + u + n, c - u + n]


def rgb(hexa):
    return tuple(int(hexa[i:i + 2], 16) for i in (1, 3, 5))


def gros_plan(v, taille=1400, cote=None, legende=True, noms=True):
    cote = cote or max(460.0, v["emprise"] * 2.6)
    x, y = v["xy"]
    im, P, e = fenetre(x, y, cote, taille)
    d = ImageDraw.Draw(im)
    detail = M["villages"]
    for plan in detail.values():
        for culture, coins in plan["parcelles"]:
            coul = CULTURES[culture]
            q = [np.array(c) for c in coins]
            if np.abs(q[0] - (x, y)).max() > cote:
                continue
            d.polygon([P(c) for c in q], fill=coul, outline=tuple(int(k * 0.6) for k in coul))
            if culture in RAYURES:
                for t in np.arange(0.12, 0.95, 0.14):
                    d.line([P(q[0] + (q[3] - q[0]) * t), P(q[1] + (q[2] - q[1]) * t)], fill=tuple(int(k * 0.78) for k in coul),
                           width=max(1, int(1.6 * e)))
    lignes(d, P, e, x, y, cote)
    # arbres et rochers
    pres = (np.abs(VEG[:, 1] - x) < cote / 2) & (np.abs(VEG[:, 2] - y) < cote / 2)
    for esp, a, b, _, ech, _ in VEG[pres]:
        nom = M["especes"][int(esp)]
        r = max(1.2, 4.2 * float(ech)) * e
        coul = (128, 124, 116) if nom == "rocher" else (112, 150, 80) if nom in ("roseau", "nenuphar", "fougere", "buisson") else (60, 98, 52)
        px, py = P((a, b))
        d.ellipse([px - r, py - r, px + r, py + r], fill=coul, outline=(38, 62, 36) if r > 3 else None)
    # bâti : les maisons du lieu aux couleurs du lieu, le reste en brun
    miennes = {(round(b[1], 1), round(b[2], 1)) for b in detail[v["id"]]["maisons"]} | \
              {(round(b[2], 1), round(b[3], 1)) for b in detail[v["id"]]["publics"]}
    couleurs = [rgb(c) for c in v["couleurs"]]
    k = 0
    for t, a, b, _, ang, lx, ly, _ in BATI[(np.abs(BATI[:, 1] - x) < cote / 2) & (np.abs(BATI[:, 2] - y) < cote / 2)]:
        genre = TYPES[int(t)]
        dedans = math.hypot(a - x, b - y) <= v["emprise"] * 1.5 or (round(float(a), 1), round(float(b), 1)) in miennes
        coul = couleurs[k % len(couleurs)] if dedans and genre in ("maison", "cabane", "shotgun", "pilotis", "flottante", "brique") \
            else (112, 84, 66)
        k += 1
        coins = [P(c) for c in rectangle(a, b, ang, lx, ly)]
        om = [(p[0] + 2.5 * e, p[1] + 2.5 * e) for p in coins]
        d.polygon(om, fill=(58, 46, 36))
        d.polygon(coins, fill=coul, outline=(30, 22, 16))
        if genre not in ("cheminee", "chateau_eau", "grue"):
            d.line([((coins[0][0] + coins[3][0]) / 2, (coins[0][1] + coins[3][1]) / 2),
                    ((coins[1][0] + coins[2][0]) / 2, (coins[1][1] + coins[2][1]) / 2)], fill=(40, 30, 22), width=1)
    pubs = detail[v["id"]]["publics"]
    if noms:
        p_ = police(max(14, taille // 60), True)
        for n, b in enumerate(pubs, 1):
            px, py = P((b[2], b[3]))
            r = taille // 90
            d.ellipse([px - r, py - r, px + r, py + r], fill=(250, 240, 214), outline=(30, 22, 16), width=2)
            d.text((px, py), str(n), font=police(r + 3, True), fill=(30, 22, 16), anchor="mm")
        texte(d, (taille / 2, taille * 0.033), "%s  (%s, %s)" % (v["nom"], v["rang"], ZONES[v["zone"]]), police(taille // 36, True))
        e100 = 100 * e
        d.line([(30, taille - 34), (30 + e100, taille - 34)], fill=(20, 16, 12), width=5)
        texte(d, (30 + e100 / 2, taille - 56), "100 m", p_)
        nord(d, taille - 40, 60, 24)
    if legende:
        larg = 560
        page = Image.new("RGB", (taille + larg, taille), (243, 235, 214))
        page.paste(im, (0, 0))
        d = ImageDraw.Draw(page)
        yy = 26
        def para(t, taille_=19, gras=False, espace=8):
            nonlocal yy
            p = police(taille_, gras)
            ligne = ""
            for mot in t.split():
                if d.textlength((ligne + " " + mot).strip(), font=p) > larg - 44:
                    d.text((taille + 22, yy), ligne, font=p, fill=(36, 26, 18))
                    yy += int(taille_ * 1.3)
                    ligne = mot
                else:
                    ligne = (ligne + " " + mot).strip()
            d.text((taille + 22, yy), ligne, font=p, fill=(36, 26, 18))
            yy += int(taille_ * 1.3) + espace
        para(v["nom"], 32, True)
        para(v["type"], 20, True)
        for titre, val in (("Plan et style", v["style"]), ("Matériaux", ", ".join(v["materiaux"])), ("Repère", v["repere"]["nom"]),
                           ("Activité", v["activite"]), ("Sons", ", ".join(v["sons"])), ("Odeurs", ", ".join(v["odeurs"])),
                           ("Cuisine", v["habitudes"]["cuisine"]), ("Musique", v["habitudes"]["musique"]), ("Fête", v["habitudes"]["fete"])):
            para(titre + " : " + val, 17, espace=5)
        yy += 6
        para("Bâtiments", 20, True, 4)
        for n, b in enumerate(pubs, 1):
            para("%d. %s" % (n, b[0]), 17, espace=0)
        yy += 10
        for k, c in enumerate(v["couleurs"]):
            d.rectangle([taille + 22 + k * 46, yy, taille + 60 + k * 46, yy + 30], fill=rgb(c), outline=(30, 22, 16))
        im = page
    return im


def carte(noms_fermes=False):
    larg = 3400 if noms_fermes else 2400
    nx, ny = FOND.shape[1], FOND.shape[0]
    haut = int(larg * ny / nx)
    im = Image.fromarray(FOND[::-1]).resize((larg, haut), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    e = larg / (nx * PAS)
    P = lambda p: ((p[0] - X0) * e, haut - (p[1] - Y0) * e)
    for r in M["reseau"]:
        d.line([P(p) for p in r["pts"]], fill=(128, 98, 70), width=1)
    for r in M["routes"]:
        d.line([P(p) for p in r], fill=(70, 52, 38), width=4)
        d.line([P(p) for p in r], fill=(232, 210, 172), width=2)
    for r in M["rail"]:
        d.line([P(p) for p in r], fill=(30, 26, 24), width=2)
    pz = police(26 if not noms_fermes else 30)
    for z in M["zones"]:
        texte(d, P(z["xy"]), z["nom"].upper(), pz, coul=(96, 80, 62), halo=(236, 228, 208))
    occupes = []

    def poser(pt, t, p, coul, ecart):
        """Nom à côté du point, à la première place libre."""
        w, h_ = d.textlength(t, font=p), p.size
        for dx, dy, a in ((0, -ecart - h_ / 2, "mm"), (0, ecart + h_ / 2, "mm"), (ecart, 0, "lm"), (-ecart, 0, "rm"),
                          (ecart, -ecart - h_ / 2, "lm"), (-ecart, ecart + h_ / 2, "rm"), (0, -ecart - h_ * 1.7, "mm"), (0, ecart + h_ * 1.7, "mm")):
            x, y = pt[0] + dx, pt[1] + dy
            x0 = x - w / 2 if a == "mm" else x if a == "lm" else x - w
            boite = (x0 - 3, y - h_ / 2 - 2, x0 + w + 3, y + h_ / 2 + 2)
            if boite[0] < 0 or boite[2] > larg:
                continue
            if not any(boite[0] < b[2] and boite[2] > b[0] and boite[1] < b[3] and boite[3] > b[1] for b in occupes):
                break
        else:
            x, y, a, boite = pt[0], pt[1] - ecart - h_ / 2, "mm", (0, 0, 0, 0)
        occupes.append(boite)
        texte(d, (x, y), t, p, coul=coul, ancre=a)

    for v in V:
        px, py = P(v["xy"])
        if v["rang"] == "bourg":
            d.rectangle([px - 13, py - 13, px + 13, py + 13], fill=(178, 42, 32), outline=(255, 246, 224), width=3)
            occupes.append((px - 13, py - 13, px + 13, py + 13))
        elif v["rang"] == "hameau":
            d.ellipse([px - 10, py - 10, px + 10, py + 10], fill=(232, 138, 30), outline=(40, 24, 12), width=3)
            occupes.append((px - 10, py - 10, px + 10, py + 10))
        else:
            d.polygon([(px - 6, py + 5), (px - 6, py - 2), (px, py - 8), (px + 6, py - 2), (px + 6, py + 5)], fill=(255, 250, 232),
                      outline=(40, 24, 12))
            occupes.append((px - 6, py - 8, px + 6, py + 5))
    for rang, taille, coul in (("bourg", 34, (130, 22, 16)), ("hameau", 27, (54, 30, 10)), ("ferme", 20, (40, 34, 26))):
        if rang == "ferme" and not noms_fermes:
            continue
        for v in V:
            if v["rang"] == rang:
                poser(P(v["xy"]), v["nom"], police(taille, rang != "ferme"), coul, 16 if rang != "ferme" else 9)
    bande = 170
    page = Image.new("RGB", (larg, haut + bande), (243, 235, 214))
    page.paste(im, (0, bande))
    d = ImageDraw.Draw(page)
    n = {r: sum(v["rang"] == r for v in V) for r in ("bourg", "hameau", "ferme")}
    d.text((40, 24), "Bourgs, hameaux et fermes", font=police(52, True), fill=(40, 26, 14))
    d.rectangle([42, 108, 68, 134], fill=(178, 42, 32))
    d.text((80, 105), "%d bourgs" % n["bourg"], font=police(30), fill=(40, 26, 14))
    d.ellipse([268, 110, 290, 132], fill=(232, 138, 30), outline=(40, 24, 12), width=3)
    d.text((302, 105), "%d hameaux" % n["hameau"], font=police(30), fill=(40, 26, 14))
    d.polygon([(530, 130), (530, 120), (540, 110), (550, 120), (550, 130)], fill=(255, 250, 232), outline=(40, 24, 12))
    d.text((564, 105), "%d fermes" % n["ferme"], font=police(30), fill=(40, 26, 14))
    d.text((760, 105), "Route : double trait ; voie ferrée : noir ; chemins : brun fin.", font=police(30), fill=(40, 26, 14))
    nord(d, larg - 70, 60, 36)
    km = 2000 * e
    d.line([(larg - 160 - km, 70), (larg - 160, 70)], fill=(20, 16, 12), width=8)
    d.text((larg - 160 - km / 2, 100), "2 km", font=police(28), fill=(40, 26, 14), anchor="mm")
    return page


def planche():
    lieux = [v for v in V if v["rang"] != "ferme"]
    lieux.sort(key=lambda v: (v["rang"] != "bourg", v["zone"]))
    cote, cols = 560, 5
    rangs = math.ceil(len(lieux) / cols)
    page = Image.new("RGB", (cols * cote, rangs * (cote + 66) + 80), (243, 235, 214))
    d = ImageDraw.Draw(page)
    d.text((24, 16), "%d bourgs et hameaux, %d plans (nord en haut)" % (len(lieux), len(lieux)), font=police(40, True), fill=(40, 26, 14))
    for k, v in enumerate(lieux):
        x, y = (k % cols) * cote, 80 + (k // cols) * (cote + 66)
        page.paste(gros_plan(v, taille=cote - 8, cote=max(360.0, v["emprise"] * 2.0), legende=False, noms=False), (x + 4, y + 62))
        d.text((x + cote / 2, y + 18), v["nom"], font=police(27, True), fill=(130, 22, 16) if v["rang"] == "bourg" else (40, 26, 14), anchor="mm")
        t = "%s · %s" % (ZONES[v["zone"]], v["repere"]["nom"])
        p = police(16)
        while d.textlength(t, font=p) > cote - 14:
            t = t[:-4] + "…"
        d.text((x + cote / 2, y + 46), t, font=p, fill=(70, 54, 40), anchor="mm")
    return page


def vue_ile(ile, taille):
    """Une île vue de dessus : sol, arbres, sentiers, bâtiments, champs et débarcadère."""
    x, y = ile["centre"]
    k = M["especes"]
    cx, cy = ((ile["boite"][0] + ile["boite"][2]) / 2, (ile["boite"][1] + ile["boite"][3]) / 2)
    cote = max(ile["boite"][2] - ile["boite"][0], ile["boite"][3] - ile["boite"][1]) * 1.12
    im, P, e = fenetre(cx, cy, cote, taille)
    d = ImageDraw.Draw(im)
    for plan in M["villages"].values():
        for culture, coins in plan["parcelles"]:
            if np.abs(np.array(coins[0]) - (cx, cy)).max() < cote / 2:
                d.polygon([P(c) for c in coins], fill=CULTURES[culture])
    pres = (np.abs(VEG[:, 1] - cx) < cote / 2) & (np.abs(VEG[:, 2] - cy) < cote / 2)
    for esp, a, b, _, ech, _ in VEG[pres]:
        nom = k[int(esp)]
        r = max(1.0, 3.6 * float(ech) * e)
        coul = (128, 124, 116) if nom == "rocher" else (126, 152, 78) if nom in ("roseau", "sauge", "lupin") \
            else (108, 140, 74) if nom in ("palmette", "cactus", "saule") else (56, 94, 48)
        px, py = P((a, b))
        d.ellipse([px - r, py - r, px + r, py + r], fill=coul)
    lignes(d, P, e, cx, cy, cote)
    for t_, a, b, _, ang, lx, ly, _ in BATI[(np.abs(BATI[:, 1] - cx) < cote / 2) & (np.abs(BATI[:, 2] - cy) < cote / 2)]:
        coins = [P(c) for c in rectangle(a, b, ang, max(lx, 3.4 / e), max(ly, 3.4 / e))]
        d.polygon(coins, fill=(170, 62, 44), outline=(30, 22, 16))
    px, py = P(ile["debarcadere"])
    d.ellipse([px - 9, py - 9, px + 9, py + 9], fill=(255, 246, 224), outline=(20, 30, 60), width=3)
    e200 = 200 * e
    d.line([(20, taille - 22), (20 + e200, taille - 22)], fill=(250, 244, 228), width=4)
    d.text((20 + e200 + 10, taille - 24), "200 m", font=police(18), fill=(250, 244, 228), anchor="lm")
    return im


def apercu_iles():
    """Toute la carte avec les îles nommées, puis une vue de chaque île."""
    iles = M["iles"]
    for i in iles:                                              # emprise de chaque île : ses terres
        x, y = i["centre"]
        ii, jj = int((y - Y0) / PAS), int((x - X0) / PAS)
        r = 340
        a, b = max(ii - r, 0), max(jj - r, 0)
        sec = np.isnan(EAU[a:ii + r, b:jj + r])
        # les terres de l'île : celles qui touchent son centre (les aiguilles rocheuses sont regroupées)
        lab, _ = ndi.label(ndi.binary_dilation(sec, iterations=25) if i["genre"] == "roches" else sec)
        li, co = np.nonzero(lab)
        k = int(np.argmin((li - (ii - a)) ** 2 + (co - (jj - b)) ** 2))
        m = (lab == lab[li[k], co[k]]) & sec
        lig, col = np.nonzero(m)
        i["boite"] = (X0 + (b + col.min()) * PAS - 60, Y0 + (a + lig.min()) * PAS - 60,
                      X0 + (b + col.max()) * PAS + 60, Y0 + (a + lig.max()) * PAS + 60)
    larg = 2800
    ny, nx = FOND.shape[:2]
    haut = int(larg * ny / nx)
    fond = G["ceau"].astype(np.float32)
    sec = np.isnan(EAU)
    fond[sec] = FOND[sec]
    im = Image.fromarray(fond.astype(np.uint8)[::-1]).resize((larg, haut), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    e = larg / (nx * PAS)
    P = lambda p: ((p[0] - X0) * e, haut - (p[1] - Y0) * e)
    for r in M["routes"]:
        d.line([P(p) for p in r], fill=(232, 210, 172), width=2)
    for b in M["barques"]:
        pts = np.array([P(p) for p in b["pts"]])
        for a_, b_ in zip(pts[:-1], pts[1:]):                  # la route de la barque, en pointillé
            n = max(int(np.linalg.norm(b_ - a_) / 16), 1)
            for k in range(n):
                d.line([tuple(a_ + (b_ - a_) * k / n), tuple(a_ + (b_ - a_) * (k + 0.55) / n)], fill=(255, 250, 232), width=3)
    for k, i in enumerate(iles, 1):
        px, py = P(i["centre"])
        bas = P((i["centre"][0], i["boite"][1]))[1]
        ty = bas + 30 if bas + 50 < haut else P((i["centre"][0], i["boite"][3]))[1] - 30
        nom_ = "%d. %s" % (k, i["nom"])
        if i["genre"] == "banc":                               # voisin d'une grande île : nom au-dessus
            ty = P((i["centre"][0], i["boite"][3]))[1] - 30
        demi = d.textlength(nom_, font=police(38, True)) / 2 + 12
        texte(d, (min(max(px, demi), larg - demi), ty), nom_, police(38, True), coul=(20, 24, 44))
    nord(d, larg - 80, 80, 40)
    d.line([(60, haut - 50), (60 + 2000 * e, haut - 50)], fill=(250, 244, 228), width=8)
    d.text((60 + 1000 * e, haut - 85), "2 km", font=police(30, True), fill=(250, 244, 228), anchor="mm")
    cote = larg // 4
    page = Image.new("RGB", (larg, 110 + haut + 2 * (cote + 96)), (243, 235, 214))
    d = ImageDraw.Draw(page)
    d.text((40, 24), "Les îles du large", font=police(56, True), fill=(40, 26, 14))
    d.text((640, 50), "en pointillé : la route de la barque ; rond clair : débarcadère (nord en haut)", font=police(30), fill=(40, 26, 14))
    page.paste(im, (0, 110))
    for k, i in enumerate(iles):
        x, y = (k % 4) * cote, 110 + haut + (k // 4) * (cote + 96)
        page.paste(vue_ile(i, cote - 8), (x + 4, y + 92))
        d.text((x + cote / 2, y + 24), "%d. %s" % (k + 1, i["nom"]), font=police(34, True), fill=(130, 22, 16), anchor="mm")
        t_ = "%.1f km2, %d m de haut" % (i["aire_km2"], i["altitude_max"])
        d.text((x + cote / 2, y + 64), t_.replace(".", ",", 1), font=police(22), fill=(70, 54, 40), anchor="mm")
    return page


if __name__ == "__main__":
    ids = sys.argv[1:] or ["b_clairebrume", "h_longs_jardins", "b_trois_chenes", "z11_sechoirs_crevettes"]
    carte().save(SORTIE / "apercu_villages.png")
    carte(True).save(SORTIE / "apercu_fermes.png")
    planche().save(SORTIE / "planche_villages.png")
    if M.get("iles"):
        apercu_iles().save(SORTIE / "apercu_iles.png")
    for v in V:
        if v["id"] in ids:
            gros_plan(v).save(SORTIE / ("village_%s.png" % v["id"]))
    print("aperçus dans", SORTIE)
