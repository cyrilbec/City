"""Fiches des zones de la grande carte : planche illustrée (PNG) et docs/CARTE_ZONES.md.

python tools/carte_zones.py
Les vignettes sont des croquis d'ambiance (couleurs, silhouettes), pas des rendus du jeu.
"""
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

RACINE = Path(__file__).resolve().parent.parent
PNG = RACINE / "out" / "carte" / "fiches_zones.png"
DOC = RACINE / "docs" / "CARTE_ZONES.md"

# (nom, haut lieu, flore, faune, moment, vignette)
# vignette : (ciel haut, ciel bas, lointain, proche, sol ou eau, relief, végétation, eau ?)
ZONES = [
    ("Hautes montagnes", "La grotte de glace bleue au bord du lac gelé",
     "pins tordus par le vent, lupins alpins, lichens orange", "mouflons, chèvres des neiges, marmottes, aigle royal, renard",
     "l'aube : les sommets virent au rose", ((58, 96, 170), (248, 178, 170), (196, 176, 208), (232, 238, 250), (86, 168, 208), "pics", "sapin", True)),
    ("Fjords", "Une cascade qui tombe droit dans la mer",
     "épicéas accrochés aux parois, mousses, grandes fougères", "orques, phoques, loutres, macareux, pygargues",
     "la nuit claire, avec aurores boréales", ((8, 16, 44), (44, 120, 104), (34, 60, 84), (14, 30, 44), (20, 56, 76), "falaises", "sapin", True)),
    ("Forêt des géants", "L'arbre creux que l'on traverse à pied",
     "séquoias, fougères hautes comme un homme, trilles blancs", "wapitis, ours noirs, chouettes, écureuils volants",
     "le matin : rayons de lumière dans la brume", ((150, 186, 150), (228, 236, 190), (96, 132, 100), (32, 50, 34), (58, 82, 46), "doux", "geant", False)),
    ("Monts de la Brume", "La chute du Voile et le lac aux Corbeaux",
     "érables rouges, chênes, bouleaux dorés", "cerfs, dindons sauvages, castors et leurs barrages, faucons",
     "la fin d'après-midi d'automne", ((106, 152, 208), (248, 214, 160), (148, 120, 140), (150, 62, 32), (92, 66, 46), "cretes", "feuillu", True)),
    ("Gorges", "La cascade derrière laquelle on passe, puis les sources chaudes",
     "genévriers, capillaires des parois, saules", "loutres, truites, faucons pèlerins, chauves-souris",
     "midi : le soleil touche l'eau émeraude", ((96, 170, 226), (210, 232, 236), (190, 126, 92), (134, 76, 52), (38, 150, 130), "gorge", "genevrier", True)),
    ("Terres rouges", "La grande arche de pierre",
     "yuccas en fleurs, figuiers de Barbarie, sauge argentée", "mustangs, coyotes, lièvres, serpents à sonnette, vautours",
     "le couchant : la roche s'embrase", ((76, 54, 120), (255, 150, 70), (178, 82, 70), (116, 42, 32), (186, 100, 56), "mesas", "yucca", False)),
    ("Grand lac", "L'île aux ruines, atteinte en barque",
     "saules pleureurs, bouleaux, nénuphars", "orignaux, huards, balbuzards, castors",
     "l'aube : lac miroir et nappes de brume", ((132, 156, 196), (252, 208, 190), (132, 140, 172), (56, 74, 82), (150, 160, 190), "doux", "saule", True)),
    ("Pinèdes et tourbières", "Le tapis de plantes carnivores sous les pins",
     "grands pins, sphaignes rouges, sarracénies, linaigrettes", "grues, lynx roux, grands pics, cerfs",
     "le petit matin voilé", ((170, 182, 190), (222, 222, 206), (128, 146, 140), (38, 62, 52), (130, 92, 62), "doux", "pin", True)),
    ("Prairies fleuries", "Le chêne aux papillons monarques",
     "lupins bleus, coréopsis, rudbeckies, grandes herbes", "bisons, chevaux libres, chiens de prairie, alouettes",
     "le printemps, sous de grands nuages", ((70, 140, 224), (190, 226, 250), (122, 158, 156), (70, 116, 50), (128, 164, 66), "doux", "fleurs", False)),
    ("Bayou", "La cathédrale de cyprès, voûte au-dessus de l'eau",
     "cyprès chauves, mousse espagnole, iris de Louisiane", "alligators, hérons, aigrettes, spatules roses, tortues",
     "le crépuscule aux lucioles", ((46, 50, 92), (226, 150, 120), (80, 88, 96), (22, 40, 34), (52, 72, 62), "plat", "cypres", True)),
    ("Delta", "L'île aux oiseaux, couverte de nids",
     "roseaux dorés, jacinthes d'eau, palmettos", "pélicans, ibis, dauphins dans les passes, crabes bleus",
     "le soir : grands vols au-dessus des lagunes", ((88, 128, 184), (255, 196, 120), (150, 134, 130), (132, 112, 50), (112, 140, 160), "plat", "roseau", True)),
    ("Route du fleuve", "L'allée de chênes centenaires jusqu'à la maison",
     "chênes verts, canne à sucre, magnolias", "aigrettes, cardinaux, mules, faucons",
     "la fin du jour sur la levée", ((110, 140, 200), (250, 206, 140), (120, 132, 110), (44, 68, 36), (164, 156, 80), "plat", "chene", False)),
    ("Garden District", "La voûte de chênes au-dessus du tramway",
     "magnolias, camélias, azalées, glycines", "colibris, geais bleus, écureuils, chats",
     "le printemps, après la pluie", ((126, 170, 214), (232, 222, 222), (150, 150, 160), (40, 82, 46), (96, 100, 96), "maisons", "glycine", False)),
    ("Vieux Carré", "La place devant la cathédrale, à la nuit tombante",
     "bougainvillées, fougères aux balcons, bananiers des patios", "mules, chiens, pigeons, moineaux, chauves-souris",
     "l'heure bleue et les réverbères", ((24, 36, 84), (150, 110, 150), (64, 52, 76), (34, 26, 40), (58, 48, 62), "ville", "palmier", False)),
    ("Plages", "Le phare et la ponte des tortues au clair de lune",
     "oyats, dunes à liserons, pins parasols du bord de mer", "tortues marines, dauphins, sternes, crabes",
     "le lever du soleil sur la mer", ((92, 150, 210), (255, 204, 150), (120, 150, 180), (214, 188, 134), (40, 150, 160), "dunes", "oyat", True)),
]

VW, VH, S = 470, 300, 3


def police(t, gras=False):
    return ImageFont.truetype("C:/Windows/Fonts/%s" % ("segoeuib.ttf" if gras else "segoeui.ttf"), t)


def melange(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vignette(k, v):
    haut, bas, loin, pres, sol, relief, veg, eau = v
    R = random.Random(100 + k)
    w, h = VW * S, VH * S
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    hz = int(h * 0.62)                                     # horizon
    for y in range(h):
        d.line([(0, y), (w, y)], fill=melange(haut, bas, min(1, y / hz)))

    if k == 1:                                             # aurores et étoiles
        lueur = Image.new("RGB", (w, h))
        dl = ImageDraw.Draw(lueur)
        for j, c in enumerate(((60, 230, 150), (80, 170, 220), (150, 100, 220))):
            pts = [(x, h * (0.10 + 0.07 * j) + math.sin(x / w * 7 + j * 2) * h * 0.07) for x in range(0, w + 40, 40)]
            dl.line(pts, fill=c, width=int(h * 0.07))
        lueur = lueur.filter(ImageFilter.GaussianBlur(22 * S))
        img = Image.blend(img, Image.composite(lueur, img, lueur.convert("L").point(lambda p: min(255, p * 3))), 0.75)
        d = ImageDraw.Draw(img)
    if k in (1, 13):
        for _ in range(90):
            x, y = R.uniform(0, w), R.uniform(0, hz * 0.6)
            d.ellipse((x, y, x + 2 * S, y + 2 * S), fill=(240, 240, 255))
    if k not in (1, 13):                                   # nuages
        nu = Image.new("L", (w, h), 0)
        dn = ImageDraw.Draw(nu)
        for _ in range(9 if k == 8 else 5):
            x, y = R.uniform(0, w), R.uniform(h * 0.06, h * 0.3)
            for _ in range(6):
                rx = R.uniform(30, 75) * S
                xx, yy = x + R.uniform(-60, 60) * S, y + R.uniform(-8, 8) * S
                dn.ellipse((xx - rx, yy - rx * 0.35, xx + rx, yy + rx * 0.35), fill=150 if k == 8 else 80)
        nu = nu.filter(ImageFilter.GaussianBlur(5 * S))
        img.paste(Image.new("RGB", (w, h), melange(bas, (255, 255, 255), 0.7)), (0, 0), nu)
        d = ImageDraw.Draw(img)

    def crete(base, amp, pas, coul, aigu=False, neige=False):
        pts, x = [(0, hz)], -pas
        while x < w + pas:
            y = base - R.uniform(0.25, 1.0) * amp
            pts.append((x, y))
            if neige:
                d.polygon(pts[-1:] + [(x - pas * 0.5, y + amp * 0.45), (x + pas * 0.5, y + amp * 0.45)], fill=coul)
            x += pas * (1 if aigu else 0.6) * R.uniform(0.7, 1.3)
            if aigu:
                pts.append((x - pas * 0.5, base - R.uniform(0, 0.3) * amp))
        d.polygon(pts + [(w, hz), (w, hz)], fill=coul)
        return pts

    if relief == "pics":
        for base, amp, c in ((hz, h * 0.46, loin), (hz, h * 0.28, melange(loin, (90, 100, 140), 0.45))):
            pts = crete(base, amp, w * 0.19, c, aigu=True)
            for i in range(1, len(pts) - 1):
                x, y = pts[i]
                if y < base - amp * 0.45:
                    d.polygon([(x, y), (x - w * 0.035, y + amp * 0.22), (x - w * 0.008, y + amp * 0.17),
                               (x + w * 0.012, y + amp * 0.27), (x + w * 0.038, y + amp * 0.2)], fill=(255, 238, 236))
    elif relief == "falaises":
        for cote in (0, 1):
            for j, c in enumerate((loin, pres)):
                larg = w * (0.42 - 0.14 * j)
                top = h * (0.18 + 0.12 * j)
                pts = [(0, top), (larg * 0.55, top + h * 0.05), (larg * 0.8, top + h * 0.2), (larg, hz), (0, hz)]
                if cote:
                    pts = [(w - x, y + h * 0.04) for x, y in pts]
                d.polygon(pts, fill=c)
        d.line([(w * 0.24, h * 0.3), (w * 0.25, hz)], fill=(220, 236, 240), width=7 * S)
    elif relief == "gorge":
        for cote in (0, 1):
            for j, c in enumerate((loin, pres)):
                larg = w * (0.46 - 0.17 * j)
                pts = [(0, h * 0.04 * j), (larg * 0.7, h * (0.1 + 0.05 * j)), (larg * 0.62, h * 0.3), (larg, h * 0.42),
                       (larg * 0.9, hz), (0, hz)]
                if cote:
                    pts = [(w - x, y) for x, y in pts]
                d.polygon(pts, fill=c)
        d.line([(w * 0.55, h * 0.3), (w * 0.55, hz)], fill=(225, 245, 240), width=9 * S)
    elif relief == "mesas":
        for base, c, haut_m in ((hz, loin, 0.22), (hz, pres, 0.34)):
            x = R.uniform(0, w * 0.1)
            while x < w:
                lw, lh = R.uniform(0.1, 0.22) * w, R.uniform(0.4, 1) * haut_m * h
                d.polygon([(x - lw * 0.2, base), (x, base - lh), (x + lw, base - lh), (x + lw * 1.2, base)], fill=c)
                x += lw * R.uniform(1.4, 2.2)
        cx = w * 0.7
        d.ellipse((cx - w * 0.14, h * 0.24, cx + w * 0.14, hz + h * 0.2), fill=pres)
        d.ellipse((cx - w * 0.085, h * 0.34, cx + w * 0.085, hz + h * 0.14), fill=melange(haut, bas, 0.85))
        d.ellipse((w * 0.18, h * 0.42, w * 0.3, h * 0.42 + w * 0.12), fill=(255, 214, 120))
    elif relief in ("doux", "cretes", "plat", "dunes"):
        amp = {"doux": 0.2, "cretes": 0.34, "plat": 0.07, "dunes": 0.03}[relief]
        crete(hz, h * amp, w * 0.12, melange(loin, bas, 0.45))
        crete(hz, h * amp * 0.6, w * 0.09, loin)
        if relief == "dunes":
            d.ellipse((w * 0.6, hz - h * 0.09, w * 0.7, hz - h * 0.09 + w * 0.1), fill=(255, 226, 150))
    elif relief in ("ville", "maisons"):
        x = 0
        while x < w:
            lw, lh = R.uniform(0.07, 0.13) * w, R.uniform(0.14, 0.26) * h
            c = loin if relief == "ville" else R.choice([(232, 226, 214), (206, 186, 190), (182, 196, 188)])
            d.rectangle((x, hz - lh, x + lw, hz), fill=c)
            d.polygon([(x, hz - lh), (x + lw / 2, hz - lh - h * 0.05), (x + lw, hz - lh)], fill=melange(pres, loin, 0.3))
            for fy in range(2):
                for fx in range(3):
                    wx, wy = x + lw * (0.16 + 0.27 * fx), hz - lh + lh * (0.18 + 0.4 * fy)
                    allume = relief == "ville" and R.random() < 0.6
                    d.rectangle((wx, wy, wx + lw * 0.14, wy + lh * 0.2),
                                fill=(255, 206, 110) if allume else melange(c, (30, 30, 40), 0.5))
            x += lw + 2 * S
        if relief == "ville":                              # trois flèches
            for fx, fh in ((0.4, 0.42), (0.5, 0.52), (0.6, 0.42)):
                d.rectangle((w * fx - w * 0.028, hz - h * (fh - 0.14), w * fx + w * 0.028, hz), fill=(196, 188, 200))
                d.polygon([(w * fx - w * 0.032, hz - h * (fh - 0.14)), (w * fx, hz - h * fh),
                           (w * fx + w * 0.032, hz - h * (fh - 0.14))], fill=(86, 80, 110))

    if eau:
        refl = img.crop((0, 2 * hz - h, w, hz)).transpose(Image.FLIP_TOP_BOTTOM)
        refl = Image.blend(refl, Image.new("RGB", refl.size, sol), 0.45).filter(ImageFilter.GaussianBlur(1.5 * S))
        img.paste(refl, (0, hz))
        d = ImageDraw.Draw(img)
        for _ in range(70):
            x, y = R.uniform(0, w), R.uniform(hz + 4 * S, h)
            d.line([(x, y), (x + R.uniform(10, 40) * S, y)], fill=melange(sol, bas, 0.6), width=S)
    else:
        for y in range(hz, h):
            d.line([(0, y), (w, y)], fill=melange(melange(sol, bas, 0.35), melange(sol, (0, 0, 0), 0.3), (y - hz) / (h - hz)))

    def sapin(x, y, t, c):
        d.rectangle((x - t * 0.03, y - t * 0.15, x + t * 0.03, y), fill=melange(c, (0, 0, 0), 0.3))
        for j in range(4):
            top = y - t + j * t * 0.19
            d.polygon([(x, top), (x - t * (0.09 + 0.045 * j), top + t * 0.3), (x + t * (0.09 + 0.045 * j), top + t * 0.3)], fill=c)

    def boule(x, y, rx, ry, c, n=16):
        for _ in range(n):
            ox, oy = R.gauss(0, rx * 0.45), R.gauss(0, ry * 0.45)
            r = min(rx, ry) * R.uniform(0.35, 0.7)
            d.ellipse((x + ox - r, y + oy - r, x + ox + r, y + oy + r), fill=melange(c, (255, 230, 180), R.uniform(0, 0.18)))

    bords = lambda: R.choice([R.uniform(0, w * 0.3), R.uniform(w * 0.7, w)])
    pied = lambda: R.uniform(h * 0.82, h * 1.02)
    if veg == "sapin":
        for _ in range(16):
            sapin(bords(), R.uniform(hz, h * 0.9), R.uniform(0.1, 0.34) * h, melange(pres, (20, 60, 40), 0.6) if k == 0 else pres)
    elif veg == "pin":
        for _ in range(18):
            x, y, t = R.uniform(0, w), pied(), R.uniform(0.45, 0.85) * h
            d.line([(x, y), (x, y - t)], fill=(72, 52, 44), width=4 * S)
            boule(x, y - t * 0.92, t * 0.12, t * 0.1, pres, 10)
        for _ in range(90):
            x, y = R.uniform(0, w), R.uniform(h * 0.86, h)
            d.line([(x, y), (x, y - 12 * S)], fill=R.choice([(150, 160, 70), (170, 70, 60)]), width=3 * S)
            d.ellipse((x - 4 * S, y - 16 * S, x + 4 * S, y - 9 * S), fill=(190, 60, 56))
    elif veg == "geant":
        for x, t in ((0.04, 1.0), (0.17, 0.82), (0.83, 0.9), (0.97, 1.0), (0.68, 0.55)):
            d.polygon([(w * x - 26 * S * t, h), (w * x - 13 * S * t, 0), (w * x + 13 * S * t, 0), (w * x + 26 * S * t, h)],
                      fill=(92, 50, 36))
        rai = Image.new("L", (w, h), 0)
        dr = ImageDraw.Draw(rai)
        for j in range(4):
            x = w * (0.3 + 0.13 * j)
            dr.polygon([(x, 0), (x + w * 0.04, 0), (x - w * 0.12, h), (x - w * 0.22, h)], fill=70)
        img.paste(Image.new("RGB", (w, h), (255, 244, 196)), (0, 0), rai.filter(ImageFilter.GaussianBlur(7 * S)))
        d2 = ImageDraw.Draw(img)
        for _ in range(130):
            x, y = R.uniform(0, w), R.uniform(h * 0.82, h)
            for a in (-0.9, -0.45, 0, 0.45, 0.9):
                d2.line([(x, y), (x + math.sin(a) * 24 * S, y - math.cos(a) * 20 * S)], fill=(62, 112, 56), width=2 * S)
    elif veg == "feuillu":
        for _ in range(14):
            x, y, t = bords(), R.uniform(h * 0.7, h), R.uniform(0.25, 0.5) * h
            d.line([(x, y), (x, y - t * 0.6)], fill=(62, 42, 34), width=4 * S)
            boule(x, y - t * 0.75, t * 0.3, t * 0.3, R.choice([(176, 48, 30), (222, 112, 34), (230, 170, 48)]))
    elif veg == "genevrier":
        for _ in range(12):
            x = bords()
            boule(x, R.uniform(h * 0.55, h * 0.9), 26 * S, 17 * S, (58, 96, 60), 10)
    elif veg == "yucca":
        for _ in range(11):
            x, y, t = R.uniform(0, w), pied(), R.uniform(0.1, 0.22) * h
            for a in [i * 0.32 for i in range(-4, 5)]:
                d.line([(x, y), (x + math.sin(a) * t * 0.6, y - math.cos(a) * t * 0.6)], fill=(70, 80, 46), width=3 * S)
            d.line([(x, y), (x, y - t * 1.1)], fill=(86, 70, 40), width=2 * S)
            boule(x, y - t * 1.1, 7 * S, 13 * S, (250, 236, 196), 8)
    elif veg == "saule":
        for x0 in (0.06, 0.93):
            x = w * x0
            d.line([(x, h * 0.9), (x, h * 0.34)], fill=(52, 44, 40), width=8 * S)
            for _ in range(120):
                sx, sy = x + R.gauss(0, 34 * S), h * 0.32 + abs(R.gauss(0, 22 * S))
                d.line([(sx, sy), (sx + R.uniform(-8, 8) * S, sy + R.uniform(40, 120) * S)], fill=(96, 118, 74), width=S)
        brume = Image.new("L", (w, h), 0)
        ImageDraw.Draw(brume).rectangle((0, hz - 8 * S, w, hz + 20 * S), fill=170)
        img.paste(Image.new("RGB", (w, h), (246, 236, 236)), (0, 0), brume.filter(ImageFilter.GaussianBlur(12 * S)))
    elif veg == "cypres":
        for x0, t in ((0.05, 1.0), (0.14, 0.75), (0.26, 0.55), (0.74, 0.6), (0.86, 0.85), (0.96, 1.0)):
            x, y = w * x0, h * (0.7 + 0.25 * t)
            d.polygon([(x - 17 * S * t, y), (x - 4 * S, y - h * 0.3 * t), (x - 3 * S, y - h * 0.8 * t),
                       (x + 3 * S, y - h * 0.8 * t), (x + 4 * S, y - h * 0.3 * t), (x + 17 * S * t, y)], fill=pres)
            boule(x, y - h * 0.76 * t, 42 * S * t, 20 * S * t, (40, 66, 50), 12)
            for _ in range(int(34 * t)):
                mx, my = x + R.uniform(-46, 46) * S * t, y - h * 0.74 * t + R.uniform(-4, 12) * S
                d.line([(mx, my), (mx, my + R.uniform(10, 45) * S)], fill=(128, 142, 118), width=S)
        for _ in range(45):
            x, y = R.uniform(w * 0.15, w * 0.85), R.uniform(h * 0.45, h * 0.95)
            d.ellipse((x, y, x + 3 * S, y + 3 * S), fill=(250, 240, 130))
    elif veg == "roseau":
        for _ in range(700):
            x, y = bords() if R.random() < 0.7 else R.uniform(0, w), R.uniform(h * 0.86, h * 1.05)
            d.line([(x, y), (x + R.uniform(-12, 12) * S, y - R.uniform(22, 66) * S)],
                   fill=R.choice([pres, (188, 158, 76), (150, 130, 60)]), width=S)
    elif veg == "chene":
        for x0, t in ((0.08, 1.0), (0.24, 0.62), (0.36, 0.38), (0.64, 0.38), (0.76, 0.62), (0.92, 1.0)):
            x, y = w * x0, hz + h * 0.32 * t
            d.polygon([(x - 11 * S * t, y), (x - 5 * S * t, y - h * 0.34 * t), (x + 5 * S * t, y - h * 0.34 * t),
                       (x + 11 * S * t, y)], fill=(64, 48, 36))
            boule(x, y - h * 0.46 * t, 88 * S * t, 42 * S * t, pres, 34)
        d.polygon([(w * 0.47, hz), (w * 0.53, hz), (w * 0.66, h), (w * 0.34, h)], fill=(196, 168, 124))
        d.rectangle((w * 0.465, hz - h * 0.1, w * 0.535, hz), fill=(242, 238, 224))
    elif veg == "glycine":
        for x0 in (0.04, 0.96):
            d.line([(w * x0, h), (w * x0, h * 0.2)], fill=(58, 46, 38), width=14 * S)
        for x0 in (0.02, 0.2, 0.38, 0.62, 0.8, 0.98):
            boule(w * x0, h * 0.05, 66 * S, 30 * S, pres, 26)
        for _ in range(60):
            x, y = bords(), R.uniform(h * 0.12, h * 0.3)
            for j in range(9):
                r = (9 - j) * 0.7 * S
                d.ellipse((x - r, y + j * 6 * S - r, x + r, y + j * 6 * S + r), fill=R.choice([(166, 130, 200), (196, 164, 222)]))
        d.rectangle((w * 0.42, hz - h * 0.02, w * 0.58, hz + h * 0.14), fill=(64, 104, 72))
        d.rectangle((w * 0.42, hz + h * 0.06, w * 0.58, hz + h * 0.14), fill=(150, 52, 44))
        for j in range(4):
            d.rectangle((w * (0.433 + 0.037 * j), hz, w * (0.458 + 0.037 * j), hz + h * 0.05), fill=(250, 226, 160))
    elif veg == "palmier":
        for x0, t in ((0.08, 1.0), (0.93, 0.85)):
            x = w * x0
            d.line([(x, h), (x + 6 * S, h * (1 - 0.62 * t))], fill=(30, 22, 30), width=8 * S)
            for a in (-2.4, -1.7, -0.9, -0.2, 0.6, 1.4, 2.2):
                pts = [(x + 6 * S + math.sin(a) * j * 13 * S, h * (1 - 0.62 * t) - math.cos(a) * j * 10 * S + j * j * 1.6 * S)
                       for j in range(6)]
                d.line(pts, fill=(34, 46, 40), width=5 * S)
        for x0 in (0.26, 0.74):
            lueur = Image.new("L", (w, h), 0)
            ImageDraw.Draw(lueur).ellipse((w * x0 - 26 * S, hz - 50 * S, w * x0 + 26 * S, hz + 2 * S), fill=190)
            img.paste(Image.new("RGB", (w, h), (255, 200, 100)), (0, 0), lueur.filter(ImageFilter.GaussianBlur(10 * S)))
            d = ImageDraw.Draw(img)
            d.line([(w * x0, hz + 40 * S), (w * x0, hz - 24 * S)], fill=(20, 16, 24), width=3 * S)
    elif veg == "fleurs":
        x = w * 0.78
        d.line([(x, h * 0.74), (x, h * 0.48)], fill=(70, 50, 34), width=8 * S)
        boule(x, h * 0.4, 66 * S, 40 * S, (58, 104, 44), 34)
        for _ in range(70):
            px, py = x + R.gauss(0, 60 * S), h * 0.4 + R.gauss(0, 40 * S)
            d.polygon([(px, py), (px - 4 * S, py - 4 * S), (px - 2 * S, py + 2 * S)], fill=(238, 132, 30))
            d.polygon([(px, py), (px + 4 * S, py - 4 * S), (px + 2 * S, py + 2 * S)], fill=(238, 132, 30))
        for _ in range(1500):
            px, py = R.uniform(0, w), R.uniform(hz + 4 * S, h)
            r = (0.7 + 3.4 * (py - hz) / (h - hz)) * S
            d.ellipse((px - r, py - r, px + r, py + r), fill=R.choice([(76, 108, 224), (76, 108, 224), (252, 206, 46), (238, 96, 126), (250, 250, 244)]))
    elif veg == "oyat":
        d.polygon([(0, h * 0.8), (w * 0.3, h * 0.74), (w * 0.62, h * 0.93), (w * 0.8, h), (0, h)], fill=pres)
        for _ in range(260):
            x = R.uniform(0, w * 0.55)
            y = R.uniform(h * 0.8, h)
            d.line([(x, y), (x + R.uniform(-4, 22) * S, y - R.uniform(16, 40) * S)], fill=(170, 164, 84), width=S)
        d.polygon([(w * 0.855, hz), (w * 0.89, h * 0.3), (w * 0.915, h * 0.3), (w * 0.95, hz)], fill=(250, 248, 240))
        d.rectangle((w * 0.885, h * 0.24, w * 0.92, h * 0.3), fill=(196, 56, 48))
    return img.resize((VW, VH), Image.LANCZOS)


LC, HC, MARGE = 1060, VH + 40, 30
COLS, LIG = 2, math.ceil(len(ZONES) / 2)
toile = Image.new("RGB", (COLS * LC + MARGE * 3, LIG * (HC + 20) + 150), (20, 25, 31))
d = ImageDraw.Draw(toile)
d.text((MARGE, 24), "Quinze paysages, quinze caractères", font=police(54, True), fill=(255, 228, 172))
d.text((MARGE, 94), "Croquis d'ambiance (couleurs et formes), pas des images du jeu.", font=police(26), fill=(170, 182, 194))


def coupe(texte, f, large):
    lignes, cur = [], ""
    for mot in texte.split():
        essai = (cur + " " + mot).strip()
        if d.textlength(essai, font=f) > large and cur:
            lignes.append(cur)
            cur = mot
        else:
            cur = essai
    return lignes + [cur]


for k, (nom, lieu, flore, faune, moment, v) in enumerate(ZONES):
    x = MARGE + (k % COLS) * (LC + MARGE)
    y = 150 + (k // COLS) * (HC + 20)
    d.rounded_rectangle((x, y, x + LC, y + HC), 16, fill=(34, 41, 50))
    toile.paste(vignette(k, v), (x + 20, y + 20))
    tx, ty, large = x + VW + 40, y + 14, LC - VW - 56
    d.text((tx, ty), "%d  %s" % (k + 1, nom), font=police(34, True), fill=(255, 255, 255))
    ty += 50
    for titre, texte, coul in (("Haut lieu", lieu, (250, 204, 90)), ("Flore", flore, (150, 220, 130)),
                               ("Faune", faune, (240, 160, 120)), ("Moment", moment, (150, 196, 250))):
        fb, fn = police(22, True), police(22)
        lignes = coupe(("%s  " % titre) + texte, fn, large)
        for i, l in enumerate(lignes):
            if i == 0 and l.startswith(titre):
                d.text((tx, ty), titre, font=fb, fill=coul)
                d.text((tx + d.textlength(titre + "  ", font=fn), ty), l[len(titre):].strip(), font=fn, fill=(224, 230, 236))
            else:
                d.text((tx, ty), l, font=fn, fill=(224, 230, 236))
            ty += 27
        ty += 7

PNG.parent.mkdir(parents=True, exist_ok=True)
toile.save(PNG)

md = ["# Les zones de la grande carte", "",
      "Demande du 26/12 : « propose des zones magnifiques. Chaque zone doit être belle à sa manière avec une faune et une flore spécifique ».",
      "Carte : `docs/CARTE.md`. Planche : `out/carte/fiches_zones.png`. Refait par `python tools/carte_zones.py` (ne pas corriger à la main).",
      "Proposition, pas encore validée. Plusieurs espèces et paysages (séquoias, fjords, aurores, mouflons) ne sont pas de Louisiane : choix de jeu.",
      "", "| | Zone | Haut lieu | Flore | Faune | Moment |", "|---|---|---|---|---|---|"]
md += ["| %d | %s | %s | %s | %s | %s |" % (k + 1, z[0], z[1], z[2], z[3], z[4]) for k, z in enumerate(ZONES)]
DOC.write_text("\n".join(md) + "\n", encoding="utf-8")
print(PNG, toile.size)
