"""Images imprimées des intérieurs (M19) : dos de livres, pochettes, couvertures, étiquettes, cartes, journaux, tapis, papiers peints.
    python tools/commerces_atlas.py [out/vieux_carre]      (Python ordinaire avec Pillow, une dizaine de secondes)
Tout est dessiné ici, titres et noms inventés. Écrit out/<ville>/unreal/commerces/textures/*.png, lus par unreal/scripts/commerces.py.
Sans ces images, tools/commerces_blender.py garde les couleurs unies. Cases : voir CASES (repris par tools/commerces_meubles.py)."""
import functools
import math
import random
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
# imprimes.png, 2048 x 2048 : genre -> (x0, y0, largeur, hauteur, colonnes, nombre)
CASES = {"pochette": (0, 0, 256, 256, 8, 32), "couverture": (0, 1024, 128, 192, 16, 32), "etiquette": (0, 1408, 128, 128, 16, 16),
         "tarot": (0, 1536, 128, 192, 12, 12), "papier": (1536, 1536, 128, 192, 4, 4), "journal": (0, 1728, 256, 320, 8, 3), "affiche": (768, 1728, 256, 320, 5, 5)}
DOS = (2048, 1024, 64, 2)                                       # livres.png : 64 x 2 dos

RELIURES = ("#5a2a1a", "#1f332a", "#1a2744", "#6e211c", "#b9a578", "#33233a", "#7a5a2c", "#cfc4a6", "#22494a", "#8f4430", "#2a2a2c", "#a88a4a", "#3d4a2a", "#5a1830", "#8c8472", "#e2d9c2")
VIVES = ("#c8402f", "#e0b13a", "#2f5fa0", "#1d1d1f", "#e9e2d0", "#2b6a5a", "#8c5aa0", "#d9793a", "#5a3a26", "#98b0b8", "#d8a0a8", "#3a7a8a")
MOTS1 = "Bayou Levee Magnolia River Cypress Delta Royal Creole Lantern Moon Rain Cotton Oyster Heron Iron Sugar Orleans Marais Fleuve Jardin Nuit Maison Orage Brume Sel".split()
MOTS2 = "Nights Stories Waltz House Letters Road Blues Garden Song Tide Winter Letters Ghost Kitchen Almanac Chronicles Secrets Shadows Journey Map Hour Summer".split()
NOMS = "A. Delarue|J. Fontenot|M. Achille|C. Broussard|L. Vidrine|T. Marchand|E. Sorel|R. Landry|O. Picou|H. Guidry|S. Verret|P. Thibaut".split("|")


def rvb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def nuance(c, k):
    return tuple(max(0, min(255, int(x * k))) for x in (rvb(c) if isinstance(c, str) else c))


@functools.lru_cache(None)
def police(taille, sorte="serif"):
    from PIL import ImageFont
    noms = {"serif": ("georgia.ttf", "times.ttf", "DejaVuSerif.ttf"), "gras": ("georgiab.ttf", "timesbd.ttf", "DejaVuSerif-Bold.ttf"), "sans": ("arialbd.ttf", "DejaVuSans-Bold.ttf"),
            "noir": ("impact.ttf", "ariblk.ttf", "DejaVuSans-Bold.ttf"), "script": ("Gabriola.ttf", "segoesc.ttf", "georgiai.ttf", "DejaVuSerif.ttf")}[sorte]
    for n in noms:
        try:
            return ImageFont.truetype(n, taille)
        except OSError:
            pass
    return ImageFont.load_default()


def ecrit(d, xy, txt, taille, col, large, sorte="serif", ancre="mm"):
    """Texte réduit jusqu'à tenir dans `large` pixels."""
    while taille > 7 and d.textlength(txt, font=police(taille, sorte)) > large:
        taille -= 1
    d.text(xy, txt, fill=col, font=police(taille, sorte), anchor=ancre)


def usure(im, rng, force=.10):
    """Taches et bords fatigués : un bruit doux multiplié à l'image."""
    from PIL import Image, ImageChops, ImageFilter
    w, h = im.size
    n = Image.frombytes("L", (max(2, w // 8), max(2, h // 8)), bytes(rng.randrange(256) for _ in range(max(2, w // 8) * max(2, h // 8))))
    n = n.resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(2)).point(lambda v: int(255 * (1 - force) + v * force))
    return ImageChops.multiply(im, Image.merge("RGB", (n, n, n)))


def dos_de_livres(rng):
    from PIL import Image, ImageDraw
    W, H, nx, ny = DOS
    im = Image.new("RGB", (W, H))
    w, h = W // nx, H // ny
    for j in range(ny):
        serie = None
        for i in range(nx):
            c = Image.new("RGB", (h, w))                       # dessiné couché, puis tourné : le titre monte le long du dos
            d = ImageDraw.Draw(c)
            ancien = j == 0                                    # rang du haut : reliures anciennes ; du bas : livres courants
            if serie is None or rng.random() < .55:
                serie = (rng.choice(RELIURES if ancien else VIVES + RELIURES[8:]), rng.choice(("#c9a24a", "#e6d6a2", "#d8c9a0")), rng.randrange(4), f"{rng.choice(MOTS1)} {rng.choice(MOTS2)}", rng.choice(NOMS))
            fond, or_, g, titre, nom = serie
            fond = nuance(fond, rng.uniform(.8, 1.12))
            for y in range(w):                                 # dos arrondi : clair au milieu
                k = .62 + .38 * math.sin(math.pi * (y + .5) / w) ** .6
                d.line((0, y, h, y), fill=nuance(fond, k))
            clair = sum(fond) > 380
            enc = nuance("#2a1a10", 1) if clair else rvb(or_)
            if ancien:
                for x in (.06, .2, .52, .8, .93):              # nerfs et filets dorés
                    X = int(x * h)
                    d.rectangle((X, 0, X + 5, w), fill=nuance(fond, 1.25))
                    d.line((X - 3, 0, X - 3, w), fill=enc)
                    d.line((X + 8, 0, X + 8, w), fill=enc)
                d.rectangle((int(.55 * h), 1, int(.785 * h), w - 2), fill=nuance(rng.choice(("#6e1a1a", "#1c1712", "#23392c")), 1))
                ecrit(d, (int(.667 * h), w // 2), titre, 21, rvb(or_), int(.2 * h), "gras")
                ecrit(d, (int(.36 * h), w // 2), nom, 15, enc, int(.26 * h))
                for q in range(3):
                    X = int((.1 + .035 * q) * h)
                    d.ellipse((X, w // 2 - 4, X + 8, w // 2 + 4), outline=enc)
            else:
                if g == 0:
                    d.rectangle((0, 0, int(.12 * h), w), fill=nuance(rng.choice(VIVES), .9))
                elif g == 1:
                    d.rectangle((int(.82 * h), 0, h, w), fill=nuance(rng.choice(VIVES), .9))
                elif g == 2:
                    d.line((int(.7 * h), 0, int(.7 * h), w), fill=enc, width=3)
                enc = (28, 24, 20) if clair else (240, 234, 220)
                ecrit(d, (int(.5 * h), w // 2), titre, 24, enc, int(.42 * h), rng.choice(("sans", "gras", "noir")))
                ecrit(d, (int(.2 * h), w // 2), nom, 15, enc, int(.16 * h), "sans")
            im.paste(usure(c, rng, .22).rotate(90, expand=True), (i * w, j * h))
    return im


def pochette(rng, w=256):
    from PIL import Image, ImageDraw
    c, e, f = rng.sample(VIVES, 3)
    im = Image.new("RGB", (w, w), rvb(c))
    d = ImageDraw.Draw(im)
    g = rng.randrange(8)
    if g == 0:                                                 # soleil et lignes d'eau
        d.ellipse((60, 50, 196, 186), fill=rvb(e))
        for k in range(9):
            d.rectangle((0, 128 + 14 * k, w, 133 + 14 * k), fill=rvb(f))
    elif g == 1:                                               # colonnes
        for k in range(9):
            H = rng.randint(50, 180)
            d.rectangle((14 + 26 * k, 220 - H, 32 + 26 * k, 220), fill=rvb(e if k % 3 else f))
    elif g == 2:                                               # cercles concentriques
        for k in range(8):
            r = 118 - 14 * k
            d.ellipse((128 - r, 140 - r, 128 + r, 140 + r), fill=rvb((e, c, f)[k % 3]))
    elif g == 3:                                               # portrait en silhouette au chapeau
        d.rectangle((0, 0, w, w), fill=rvb(e))
        d.ellipse((84, 84, 172, 196), fill=rvb("#1d1712"))
        d.polygon(((40, 256), (90, 188), (166, 188), (216, 256)), fill=rvb("#1d1712"))
        d.ellipse((58, 92, 198, 116), fill=rvb(f))
        d.rectangle((90, 52, 166, 104), fill=rvb(f))
    elif g == 4:                                               # damier incliné
        for i in range(-2, 9):
            for j in range(-2, 9):
                if (i + j) % 2:
                    x, y = 32 * i + 8 * j, 32 * j - 8 * i + 30
                    d.polygon(((x, y), (x + 32, y - 8), (x + 40, y + 24), (x + 8, y + 32)), fill=rvb(e))
    elif g == 5:                                               # trompette stylisée
        d.polygon(((30, 128), (180, 118), (226, 70), (226, 190), (180, 142), (30, 134)), fill=rvb(e))
        d.rounded_rectangle((70, 124, 150, 176), 22, outline=rvb(e), width=9)
        for x in (90, 108, 126):
            d.rectangle((x, 96, x + 8, 150), fill=rvb(f))
    elif g == 6:                                               # rue la nuit
        for k in range(6):
            H = rng.randint(80, 170)
            d.rectangle((44 * k - 4, 256 - H, 44 * k + 38, 256), fill=nuance("#15161c", 1 + .2 * k))
            for q in range(6):
                if rng.random() < .5:
                    d.rectangle((44 * k + 6 + 12 * (q % 3), 268 - H + 22 * (q // 3), 44 * k + 12 + 12 * (q % 3), 280 - H + 22 * (q // 3)), fill=rvb("#e8c65a"))
        d.ellipse((170, 24, 214, 68), fill=rvb("#efe6cf"))
    else:                                                      # bandes diagonales
        for k in range(-8, 12, 2):
            d.polygon(((26 * k, 0), (26 * k + 26, 0), (26 * k + 256, 256), (26 * k + 230, 256)), fill=rvb(e if k % 4 else f))
    clair = sum(rvb(c)) > 380
    enc = (30, 24, 20) if clair else (242, 236, 222)
    if rng.random() < .8:
        d.rectangle((0, 8, w, 44), fill=rvb(c))
        ecrit(d, (128, 26), f"{rng.choice(MOTS1)} {rng.choice(MOTS2)}".upper() if g % 2 else f"The {rng.choice(MOTS1)} Quartet", 25, enc, 236, rng.choice(("noir", "gras", "sans")))
    d.ellipse((10, 10, 246, 246), outline=nuance(c, .93))       # usure en rond du disque
    return usure(im, rng, .16)


def couverture(rng, w=128, h=192):
    from PIL import Image, ImageDraw
    c, e = rng.sample(VIVES + RELIURES[:8], 2)
    im = Image.new("RGB", (w, h), rvb(c))
    d = ImageDraw.Draw(im)
    enc = (30, 24, 20) if sum(rvb(c)) > 380 else (240, 233, 214)
    g = rng.randrange(5)
    if g == 0:
        d.rectangle((8, 8, w - 9, h - 9), outline=enc)
        d.ellipse((34, 84, 94, 144), fill=rvb(e))
    elif g == 1:
        for k in range(7):
            d.arc((10 - 6 * k, 90 - 6 * k, 118 + 6 * k, 200 + 6 * k), 180, 360, fill=rvb(e), width=3)
    elif g == 2:
        d.polygon(((0, 192), (40, 104), (70, 150), (98, 90), (128, 140), (128, 192)), fill=rvb(e))
        d.ellipse((80, 66, 104, 90), fill=enc)
    elif g == 3:
        d.rectangle((0, 100, w, h), fill=rvb(e))
        for k in range(5):
            d.line((12 + 26 * k, 184, 12 + 26 * k, 112), fill=rvb(c), width=5)
            d.ellipse((2 + 26 * k, 96, 22 + 26 * k, 122), fill=rvb(c))
    else:
        d.rounded_rectangle((20, 74, 108, 150), 10, fill=rvb(e))
    ecrit(d, (64, 28), rng.choice(MOTS1), 26, enc, 112, "gras")
    ecrit(d, (64, 54), rng.choice(MOTS2), 22, enc, 112, "gras")
    ecrit(d, (64, 176), rng.choice(NOMS), 13, enc, 110)
    return usure(im, rng, .14)


def etiquette(rng, k, w=128):
    from PIL import Image, ImageDraw
    fond, enc = (("#efe6cf", "#2a1a10"), ("#1b1a18", "#d8b45a"), ("#f4f0e6", "#7a1f24"), ("#d8c58a", "#23331f"))[k % 4]
    im = Image.new("RGB", (w, w), rvb(fond))
    d = ImageDraw.Draw(im)
    d.rectangle((5, 5, w - 6, w - 6), outline=rvb(enc), width=2)
    ecrit(d, (64, 24), rng.choice(("Vieux", "Old", "Fine", "Grand", "Reserve")), 16, rvb(enc), 100, "script")
    ecrit(d, (64, 48), rng.choice(MOTS1), 27, rvb(enc), 108, "gras")
    if k % 3 == 0:
        d.ellipse((46, 64, 82, 96), outline=rvb(enc), width=2)
        d.polygon(((64, 68), (70, 84), (64, 92), (58, 84)), fill=rvb(enc))
    elif k % 3 == 1:
        for q in range(3):
            d.line((24, 70 + 9 * q, 104, 70 + 9 * q), fill=rvb(enc))
    else:
        d.polygon(((64, 62), (96, 94), (32, 94)), outline=rvb(enc))
    ecrit(d, (64, 110), rng.choice(("RHUM", "BOURBON", "RYE", "ABSINTHE", "BITTERS", "COGNAC", "GIN", "VERMOUTH")), 15, rvb(enc), 104, "sans")
    return usure(im, rng, .15)


def tarot(rng, k, w=128, h=192):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (w, h), rvb("#e9dcb8"))
    d = ImageDraw.Draw(im)
    c = ("#7a1f2b", "#1d4f86", "#c99a2e", "#1f5a3c", "#3d1c52", "#a8512a")[k % 6]
    if k == 11:                                                # dos de carte
        d.rectangle((0, 0, w, h), fill=rvb("#3d1c52"))
        for i in range(-12, 24):
            d.line((12 * i, 0, 12 * i + 192, 192), fill=rvb("#c9a24a"))
            d.line((12 * i, 192, 12 * i + 192, 0), fill=rvb("#c9a24a"))
        d.rectangle((3, 3, w - 4, h - 4), outline=rvb("#c9a24a"), width=4)
        return im
    d.rectangle((7, 7, w - 8, h - 30), fill=nuance(c, .9), outline=rvb("#2a1a10"), width=2)
    x, y = 64, 82
    if k % 4 == 0:                                             # soleil
        for a in range(16):
            t = 2 * math.pi * a / 16
            d.line((x, y, x + 50 * math.cos(t), y + 50 * math.sin(t)), fill=rvb("#e8c65a"), width=4)
        d.ellipse((x - 25, y - 25, x + 25, y + 25), fill=rvb("#e8c65a"))
    elif k % 4 == 1:                                           # lune
        d.ellipse((x - 36, y - 36, x + 36, y + 36), fill=rvb("#efe6cf"))
        d.ellipse((x - 16, y - 40, x + 52, y + 32), fill=nuance(c, .9))
        for q in range(6):
            d.ellipse((20 + 17 * q, 126 + 6 * (q % 2), 24 + 17 * q, 130 + 6 * (q % 2)), fill=rvb("#e8c65a"))
    elif k % 4 == 2:                                           # étoile
        P = [(x + (44 if q % 2 == 0 else 18) * math.sin(math.pi * q / 8), y - (44 if q % 2 == 0 else 18) * math.cos(math.pi * q / 8)) for q in range(16)]
        d.polygon(P, fill=rvb("#efe6cf"))
    else:                                                      # tour
        d.rectangle((x - 18, 50, x + 18, 150), fill=rvb("#c9b78c"))
        d.polygon(((x - 24, 50), (x, 22), (x + 24, 50)), fill=rvb("#7a1f2b"))
        for q in range(3):
            d.rectangle((x - 5, 62 + 26 * q, x + 5, 76 + 26 * q), fill=rvb("#2a1a10"))
    ecrit(d, (64, h - 16), ("LE SOLEIL", "LA LUNE", "L'ETOILE", "LA TOUR")[k % 4], 15, rvb("#2a1a10"), 110, "gras")
    return usure(im, rng, .15)


def lignes(d, rng, x0, x1, y0, y1, pas=5, col=(92, 86, 78)):
    y = y0
    while y < y1:
        d.line((x0, y, x1 - (rng.randint(0, int((x1 - x0) * .4)) if rng.random() < .2 else 0), y), fill=col)
        y += pas


def papier(rng, k, w=128, h=192):
    """0 lettre, 1 carte de menu, 2 partition, 3 carton d'expédition."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (w, h), rvb(("#f0e9d8", "#f4eedd", "#ece2c6", "#b58d5e")[k]))
    d = ImageDraw.Draw(im)
    if k == 0:
        for y in range(30, 160, 9):
            x = 14
            while x < 110:
                L = rng.randint(5, 18)
                d.line((x, y, min(112, x + L), y + rng.randint(-1, 1)), fill=(52, 58, 92), width=1)
                x += L + 4
    elif k == 1:
        ecrit(d, (64, 20), "Menu", 26, rvb("#7a1f24"), 100, "script")
        for q, t in enumerate(("Gumbo", "Po-boy", "Etouffee", "Jambalaya", "Beignets", "Pecan pie", "Cafe")):
            ecrit(d, (12, 48 + 19 * q), t, 13, (40, 30, 24), 80, ancre="lm")
            ecrit(d, (116, 48 + 19 * q), str(rng.randint(3, 19)), 13, (40, 30, 24), 30, ancre="rm")
    elif k == 2:
        for q in range(6):
            for r in range(5):
                d.line((10, 24 + 27 * q + 3 * r, 118, 24 + 27 * q + 3 * r), fill=(60, 50, 40))
            for r in range(9):
                x, y = 18 + 11 * r, 22 + 27 * q + rng.randint(0, 12)
                d.ellipse((x, y, x + 4, y + 3), fill=(24, 20, 16))
                d.line((x + 4, y + 1, x + 4, y - 9), fill=(24, 20, 16))
    else:
        d.rectangle((0, 84, w, 104), fill=nuance("#c9a678", 1.1))
        d.rectangle((66, 18, 116, 58), fill=rvb("#f4efe2"))
        lignes(d, rng, 70, 112, 26, 56, 6)
        ecrit(d, (32, 150), "FRAGILE", 15, rvb("#8c2f24"), 56, "noir")
    return usure(im, rng, .12)


def journal(rng, k, w=256, h=320):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (w, h), rvb("#e4ddca"))
    d = ImageDraw.Draw(im)
    ecrit(d, (128, 22), ("The Crescent Courier", "Quarter Gazette", "Levee Morning Post")[k], 30, (24, 22, 20), 236, "gras")
    d.line((8, 40, 248, 40), fill=(24, 22, 20), width=2)
    ecrit(d, (128, 60), ("RIVER RISES AGAIN", "MARDI GRAS KREWE NAMED", "BRASS BAND ON ROYAL ST")[k], 22, (24, 22, 20), 236, "noir")
    d.rectangle((10, 80, 150, 176), fill=(128, 122, 112))
    d.polygon(((10, 176), (50, 118), (86, 150), (116, 104), (150, 176)), fill=(70, 66, 60))
    lignes(d, rng, 160, 246, 82, 176)
    for c in range(3):
        lignes(d, rng, 10 + 80 * c, 82 + 80 * c, 186, 312)
    return usure(im, rng, .14)


def affiche(rng, k, w=256, h=320):
    from PIL import Image, ImageDraw
    c, e = (("#7a1f24", "#e8c65a"), ("#1d2b44", "#e9e2d0"), ("#e0b13a", "#5a1830"), ("#23392c", "#d9793a"), ("#efe6cf", "#8c2f24"))[k]
    im = Image.new("RGB", (w, h), rvb(c))
    d = ImageDraw.Draw(im)
    d.rectangle((9, 9, w - 10, h - 10), outline=rvb(e), width=4)
    ecrit(d, (128, 44), ("JAZZ", "BAL MASQUE", "CREOLE FAIR", "BLUES NIGHT", "OYSTERS")[k], 52, rvb(e), 224, "noir")
    ecrit(d, (128, 82), ("tous les soirs", "Mardi Gras", "French Market", "on the levee", "fresh every day")[k], 24, rvb(e), 220, "script")
    if k in (0, 3):                                            # contrebasse
        d.ellipse((92, 188, 164, 270), fill=rvb(e))
        d.ellipse((100, 150, 156, 206), fill=rvb(e))
        d.rectangle((123, 100, 133, 180), fill=rvb(e))
        for x in (124, 128, 132):
            d.line((x, 104, x, 256), fill=rvb(c))
    elif k == 1:                                               # loup
        d.ellipse((50, 140, 206, 230), fill=rvb(e))
        d.ellipse((74, 164, 116, 196), fill=rvb(c))
        d.ellipse((140, 164, 182, 196), fill=rvb(c))
        for q in range(9):
            d.line((128, 150, 40 + 22 * q, 100), fill=rvb("#c99a2e"), width=5)
    elif k == 4:                                               # plateau d'huîtres
        d.ellipse((38, 112, 218, 272), fill=nuance("#c9d2d6", 1), outline=rvb(e), width=5)
        for q in range(8):
            a = 2 * math.pi * q / 8
            x, y = 128 + 58 * math.cos(a), 192 + 50 * math.sin(a)
            d.ellipse((x - 21, y - 15, x + 21, y + 15), fill=rvb("#5a6a72"))
            d.ellipse((x - 16, y - 10, x + 16, y + 10), fill=rvb("#efe6d8"))
        d.ellipse((110, 174, 146, 210), fill=rvb("#e8c65a"), outline=rvb("#c99a2e"), width=4)
    else:
        for q in range(12):
            a = 2 * math.pi * q / 12
            d.ellipse((128 + 52 * math.cos(a) - 18, 190 + 52 * math.sin(a) - 18, 128 + 52 * math.cos(a) + 18, 190 + 52 * math.sin(a) + 18), fill=rvb(e))
        d.ellipse((92, 154, 164, 226), fill=rvb(c), outline=rvb(e), width=5)
    ecrit(d, (128, 294), "Rue Royale", 18, rvb(e), 200)
    return usure(im, rng, .16)


def tapis(rng, k, n=1024):
    """Tapis à médaillon et bordures, symétrique, noué : un quart dessiné, deux miroirs."""
    from PIL import Image, ImageDraw, ImageFilter, ImageOps
    fond, bord, clair, fonce = (("#7a231d", "#1f2b45", "#cdb58a", "#2a130f"), ("#274550", "#7d3a2a", "#d3c29c", "#14242b"))[k]
    q = n // 2
    im = Image.new("RGB", (q, q), rvb(fond))
    d = ImageDraw.Draw(im)

    def fleur(x, y, r, c1, c2, p=8):
        for a in range(p):
            t = 2 * math.pi * a / p
            X, Y = x + r * .62 * math.cos(t), y + r * .62 * math.sin(t)
            d.ellipse((X - r * .36, Y - r * .36, X + r * .36, Y + r * .36), fill=rvb(c1))
        d.ellipse((x - r * .34, y - r * .34, x + r * .34, y + r * .34), fill=rvb(c2))
    for i in range(9):                                         # champ : semis en quinconce, tiges
        for j in range(9):
            x, y = 118 + 46 * i + 23 * (j % 2), 118 + 46 * j
            d.arc((x - 24, y - 24, x + 24, y + 24), 20, 200, fill=nuance(fond, .62), width=3)
            fleur(x, y, 11, (clair, bord)[(i + j) % 2], fonce, 6)
    for r, c in ((250, fonce), (242, bord), (206, clair), (198, fond), (150, fonce), (143, bord), (96, clair), (88, fond)):      # médaillon festonné
        P = []
        for a in range(181):
            t = math.pi + math.pi / 2 * a / 180
            R = r * (1 + .07 * math.cos(16 * t))
            P.append((q + R * math.cos(t), q + R * math.sin(t)))
        d.polygon(P + [(q, q)], fill=rvb(c))
    for a in range(5):
        t = math.pi + math.pi / 2 * (a + .5) / 5
        fleur(q + 174 * math.cos(t), q + 174 * math.sin(t), 19, clair, fonce)
        fleur(q + 118 * math.cos(t), q + 118 * math.sin(t), 14, clair, fond)
    for a, b, c in ((0, 12, fonce), (12, 22, clair), (22, 78, bord), (78, 88, clair), (88, 94, fonce)):       # bordures
        for box in ((a, a, q, b), (a, a, b, q)):
            d.rectangle(box, fill=rvb(c))
    for i in range(8):
        t = 50 + 62 * i
        for x, y in ((t, 50), (50, t)):
            fleur(x, y, 19, fond, clair)
            if i:
                (d.line((t - 44, 50, t - 20, 50), fill=rvb(clair), width=4) if y == 50 else d.line((50, t - 44, 50, t - 20), fill=rvb(clair), width=4))
    T = Image.new("RGB", (n, n))
    T.paste(im, (0, 0)); T.paste(ImageOps.mirror(im), (q, 0))
    T.paste(ImageOps.flip(T.crop((0, 0, n, q))), (0, q))
    T = T.filter(ImageFilter.GaussianBlur(1.2))
    B = Image.new("L", (n, n))                                 # points noués et rangs, abrash (bandes de laine d'une autre cuve)
    px = B.load()
    bandes = [rng.uniform(.86, 1.04) for _ in range(24)]
    for y in range(n):
        f = y / n * 23
        k0 = bandes[int(f)] + (bandes[int(f) + 1] - bandes[int(f)]) * (f % 1)
        for x in range(n):
            px[x, y] = min(255, int(244 * k0 * (.80 + .20 * ((x // 2 + y // 3) % 2) * rng.random() + .08 * (y % 3 != 0))))
    from PIL import ImageChops
    return ImageChops.multiply(T, Image.merge("RGB", (B, B, B)))


def papier_peint(rng, k, n=512):
    """Motif répété, en gris clair (la couleur vient du mur) : 0 damas, 1 rayures et petits bouquets."""
    from PIL import Image, ImageDraw, ImageFilter
    s = 2
    N = n * s
    fond, motif = 214, 250
    im = Image.new("L", (N, N), fond)
    d = ImageDraw.Draw(im)

    def petale(x, y, a, L, w, v):
        P = []
        for t in range(25):
            u = t / 24
            P.append((L * u, w * math.sin(math.pi * u ** .8)))
        P += [(p, -q) for p, q in P[::-1]]
        ca, sa = math.cos(a), math.sin(a)
        for dx in (-N, 0, N):
            for dy in (-N, 0, N):
                d.polygon([(x + dx + p * ca - q * sa, y + dy + p * sa + q * ca) for p, q in P], fill=v)
    if k == 0:
        for cx, cy in ((N / 2, N / 2), (0, 0)):
            for sgn in (-1, 1):                                # palmette dressée, symétrique, et ses feuilles
                for a, L, w, y in ((90, 330, 60, 60), (62, 270, 44, 70), (36, 230, 38, 90), (8, 190, 34, 120), (-26, 190, 32, 150), (-58, 170, 30, 170)):
                    petale(cx, cy + y, math.radians(-90 + sgn * (90 - a)), L, w, motif)
                    petale(cx, cy + y, math.radians(-90 + sgn * (90 - a)), L * .62, w * .42, fond + 8)
                petale(cx, cy + 190, math.radians(90 + sgn * 42), 190, 30, motif)
                petale(cx + sgn * 150, cy + 200, math.radians(-60 if sgn > 0 else -120), 150, 22, motif)
            petale(cx, cy + 180, math.radians(90), 200, 36, motif)
    else:
        for i in range(4):
            x = N * i / 4
            d.rectangle((x, 0, x + N / 8, N), fill=fond + 20)
            for e in (0, N / 8 - 4):
                d.rectangle((x + e, 0, x + e + 4, N), fill=fond - 26)
            for j in range(4):
                X, Y = x + N * 3 / 16, N * (j + .5 * (i % 2) + .25) / 4
                for a in range(5):
                    petale(X, Y, 2 * math.pi * a / 5, 26, 10, motif)
                petale(X, Y + 8, math.radians(70), 50, 7, fond - 34)
                petale(X, Y + 8, math.radians(118), 40, 7, fond - 34)
    im = im.filter(ImageFilter.GaussianBlur(1.5)).resize((n, n), Image.LANCZOS)
    return Image.merge("RGB", (im, im, im))


def moyennes(out):
    """Couleur moyenne (linéaire) des photos, pour n'en garder que le veinage sous la teinte du meuble (unreal/scripts/interieur_mat.py)."""
    import json
    from PIL import Image
    res = {}
    L = [(d.name, d / "diff.jpg", d / "arm.jpg") for r in ("textures", "interieurs/textures") for d in sorted((RACINE / "assets" / r).glob("*"))] + [("@" + f.stem, f, f.with_suffix(".rien")) for f in out.glob("*.png")]
    lin = lambda v: v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    for nom, f, a in L:
        if f.exists():
            H = Image.open(f).convert("RGB").resize((64, 64), Image.BOX).tobytes()
            res[nom] = [round(sum(lin(x / 255) for x in H[c::3]) / 4096, 4) for c in range(3)]
        if a.exists():
            res[nom + "/rug"] = round(sum(Image.open(a).convert("RGB").resize((64, 64), Image.BOX).tobytes()[1::3]) / 4096 / 255, 4)
    (out / "moyennes.json").write_text(json.dumps(res), encoding="utf-8")


def main():
    from PIL import Image
    ville = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "out" / "vieux_carre"
    out = ville / "unreal" / "commerces" / "textures"
    out.mkdir(parents=True, exist_ok=True)
    dos_de_livres(random.Random(11)).save(out / "livres.png")
    im = Image.new("RGB", (2048, 2048), (200, 192, 176))
    F = {"pochette": lambda r, k: pochette(r), "couverture": lambda r, k: couverture(r), "etiquette": etiquette, "tarot": tarot, "papier": papier, "journal": journal, "affiche": affiche}
    for genre, (x0, y0, w, h, nx, n) in CASES.items():
        for k in range(n):
            im.paste(F[genre](random.Random(f"{genre}{k}"), k), (x0 + w * (k % nx), y0 + h * (k // nx)))
    im.save(out / "imprimes.png")
    T = Image.new("RGB", (2048, 1024))
    for k in (0, 1):
        T.paste(tapis(random.Random(40 + k), k), (1024 * k, 0))
        papier_peint(random.Random(50 + k), k).save(out / f"papier{k}.png")
    T.save(out / "tapis.png")
    m = RACINE / "assets" / "textures" / "megascans_ziarat_white_marble" / "Ziarat_White_Marble_tgzkdehv_8K_BaseColor.jpg"
    if m.exists():
        Image.open(m).convert("RGB").resize((2048, 2048), Image.LANCZOS).save(out / "marbre.png")
    moyennes(out)
    print("[atlas]", *(f"{f.name} {f.stat().st_size // 1024} Ko" for f in sorted(out.glob("*.png"))))


if __name__ == "__main__":
    main()
