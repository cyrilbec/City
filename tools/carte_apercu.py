"""Schéma de la grande carte (docs/CARTE.md) : relief ombré, milieux fondus, eaux, routes et lieux -> PNG.

python tools/carte_apercu.py [sortie.png]     # défaut : out/carte/plan_grande_carte_v4.png
Coordonnées en unités de KM kilomètres, x vers l'est, y vers le nord.
"""
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

RACINE = Path(__file__).resolve().parent.parent
SORTIE = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "out" / "carte" / "plan_grande_carte_v4.png"
PX = 180                                              # pixels par unité du dessin
KM = 0.9                                              # kilomètres par unité
X0, X1, Y0, Y1 = -0.9, 10.9, -1.0, 11.2
W, H = int((X1 - X0) * PX), int((Y1 - Y0) * PX)
BAS = 900
R = random.Random(11)
NP = np.random.default_rng(11)


def pix(x, y):
    return ((x - X0) * PX, (Y1 - y) * PX)


def bruit(echelle_km, octaves=4):
    """Bruit lisse 0..1 sur toute l'image."""
    total, somme, amp = np.zeros((H, W), np.float32), 0.0, 1.0
    for o in range(octaves):
        pas = max(2.0, echelle_km * PX / 2 ** o)
        g = NP.random((int(H / pas) + 3, int(W / pas) + 3)).astype(np.float32)
        img = Image.fromarray(g, "F").resize((int(g.shape[1] * pas), int(g.shape[0] * pas)), Image.BICUBIC)
        total += amp * np.asarray(img)[:H, :W]
        somme += amp
        amp *= 0.5
    return np.clip(total / somme, 0, 1)


yy, xx = np.mgrid[0:H, 0:W]
WX = np.clip(xx + ((bruit(0.9) - 0.5) * 0.75 * PX).astype(int), 0, W - 1)
WY = np.clip(yy + ((bruit(0.9) - 0.5) * 0.75 * PX).astype(int), 0, H - 1)


def masque(poly, flou=0.12, tordu=True):
    """Poids 0..1 d'une région, au bord irrégulier et fondu (les transitions)."""
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon([pix(*p) for p in poly], fill=255)
    if flou:
        m = m.filter(ImageFilter.GaussianBlur(flou * PX))
    a = np.asarray(m, np.float32) / 255
    return a[WY, WX] if tordu else a


def ellipse(cx, cy, rx, ry, n=28):
    return [(cx + rx * math.cos(2 * math.pi * k / n), cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)]


TERRE = [(0.45, 0.45), (1.6, 0.2), (3.4, 0.35), (5.2, 0.1), (6.8, 0.25), (8.4, 0.05), (9.5, 0.35), (9.9, 1.4),
         (9.55, 2.9), (9.9, 4.4), (9.5, 5.9), (9.75, 7.2), (9.3, 8.4), (9.9, 9.3), (9.8, 11.3), (0.3, 11.3),
         (0.15, 9.4), (0.6, 8.0), (0.2, 6.6), (0.5, 5.1), (0.1, 3.8), (0.6, 2.6), (0.05, 1.5)]
terre = masque(TERRE, 0.0) > 0.5
proche = np.asarray(Image.fromarray((terre * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.22 * PX)),
                    np.float32) / 255

grain, fin, plis = bruit(0.45), bruit(0.09, 3), bruit(0.8, 5)
crete = 1 - np.abs(plis * 2 - 1)                      # crêtes aiguës


def couleur(c):
    return np.array(c, np.float32)


col = np.zeros((H, W, 3), np.float32) + couleur((136, 158, 88))          # prés
haut = bruit(1.4) * 0.10                                                # relief (sans unité)


def peint(poly, c, flou=0.16, c2=None):
    global col
    w = masque(poly, flou)[..., None]
    teinte = couleur(c) if c2 is None else couleur(c) + (couleur(c2) - couleur(c))[None, None, :] * np.clip((grain - 0.35) * 3, 0, 1)[..., None]
    col = col * (1 - w) + teinte * w


def releve(poly, hauteur, flou=0.35, forme=None):
    global haut
    w = masque(poly, flou)
    haut = haut + w * hauteur * (crete ** 2 if forme is None else forme)


# --- milieux
DELTA = [(-0.2, 0.2), (2.0, 0.3), (2.1, 2.2), (1.4, 3.3), (-0.2, 3.0)]
ROUGE = [(-0.1, 3.6), (2.5, 3.5), (3.1, 5.0), (2.5, 6.3), (-0.1, 6.4)]
GEANTS = [(0.0, 6.6), (2.6, 6.5), (3.2, 8.0), (2.6, 9.4), (0.2, 9.6)]
ALPES = [(2.4, 8.3), (7.3, 8.2), (7.8, 9.9), (2.0, 10.0)]
MONTS = [(3.0, 6.3), (6.9, 6.2), (7.3, 7.5), (6.4, 8.3), (3.4, 8.3), (2.9, 7.3)]
FJORDS = [(7.3, 7.7), (10.2, 7.5), (10.2, 9.9), (7.6, 9.9)]
PINS = [(6.5, 4.2), (9.2, 4.1), (9.4, 6.6), (7.2, 7.1), (6.3, 6.0)]
BAYOU = [(5.9, 2.0), (7.4, 1.7), (9.1, 2.2), (8.9, 3.9), (7.3, 4.2), (6.0, 3.4)]
FLEURS = [(2.4, 2.1), (5.2, 2.0), (5.5, 3.6), (4.2, 4.3), (2.6, 3.8)]
CANNE = [(2.2, 0.35), (5.7, 0.35), (5.7, 1.7), (2.2, 1.6)]
NORD = [(-0.5, 10.0), (2.0, 9.75), (5.0, 9.95), (7.8, 9.7), (10.5, 9.9), (10.5, 11.6), (-0.5, 11.6)]

peint(DELTA, (108, 140, 100), 0.2, (164, 168, 96))
peint(ROUGE, (190, 122, 78), 0.3, (216, 164, 104))
peint(GEANTS, (40, 82, 54), 0.25, (62, 104, 62))
peint(MONTS, (170, 106, 52), 0.25, (122, 108, 56))
peint(PINS, (72, 108, 68), 0.25, (114, 132, 78))
peint(BAYOU, (60, 98, 70), 0.2, (90, 118, 70))
peint(FLEURS, (166, 188, 92), 0.22)
peint(CANNE, (180, 186, 100), 0.1)
peint(ALPES, (156, 164, 132), 0.3, (170, 172, 160))
peint(FJORDS, (104, 118, 110), 0.3, (148, 152, 150))
peint(NORD, (104, 104, 114), 0.18, (128, 126, 134))

releve(MONTS, 0.55)
releve(GEANTS, 0.22)
releve(PINS, 0.20)
releve(ALPES, 1.05)
releve(FJORDS, 0.85)
releve(NORD, 2.3, 0.22, 0.35 + 0.65 * crete ** 1.6)
# mesas : paliers
mesa = np.floor(bruit(0.55, 3) * 6) / 6
releve(ROUGE, 1.0, 0.25, np.clip(mesa - 0.35, 0, 1))

# --- côtes, sable et eaux
sable = terre & (proche < 0.72) & (yy > pix(0, 7.0)[1])
col[sable] = col[sable] * 0.15 + couleur((236, 216, 164)) * 0.85
haut[~terre] = 0

# relief ombré
lisse = np.asarray(Image.fromarray(haut.astype(np.float32), "F").resize((W // 4, H // 4), Image.BOX).resize((W, H), Image.BICUBIC))
gy, gx = np.gradient(lisse * PX * 0.22)
ombre = np.clip(1.0 + (gx * 0.55 + gy * 0.55) * 0.9, 0.55, 1.45)
col = col * ombre[..., None]
col += ((fin - 0.5) * 22)[..., None]

neige = np.clip((haut - 0.62 + (grain - 0.5) * 0.35) * 3.2, 0, 1)
paroi = masque(NORD, 0.18)
neige = (neige * (1 - paroi) + paroi * np.clip((crete - 0.62) * 3.5, 0, 1))[..., None]
col = col * (1 - neige) + (couleur((240, 244, 250)) * np.clip(ombre, 0.72, 1.12)[..., None]) * neige

prof = np.clip(proche * 2.2, 0, 1)[..., None]
eau = couleur((34, 72, 106)) + (couleur((82, 148, 170)) - couleur((34, 72, 106))) * prof + ((fin - 0.5) * 10)[..., None]
col = np.where(terre[..., None], col, eau)


def lac(poly, c=(62, 132, 184), flou=0.02):
    global col
    m = masque(poly, flou)
    rive = np.clip(np.minimum(m, 1 - m) * 4, 0, 1)[..., None]
    w = (m > 0.5)[..., None]
    col = np.where(w, couleur(c) + ((grain - 0.5) * 24)[..., None], col)
    col = col * (1 - rive * 0.5) + couleur((214, 206, 168)) * rive * 0.5


lac(ellipse(5.0, 4.95, 1.05, 0.72))                   # grand lac
lac(ellipse(5.55, 7.15, 0.45, 0.3))                   # lac aux Corbeaux
lac(ellipse(4.7, 9.05, 0.85, 0.42), (70, 146, 204))   # lac gelé
glace = (masque(ellipse(4.7, 9.05, 0.85, 0.42), 0.0) > 0.5) & (xx + (yy - pix(0, 9.05)[1]) * 1.6 < pix(4.75, 0)[0])
col[glace] = couleur((216, 238, 248))
lac(ellipse(5.3, 5.1, 0.26, 0.17), (120, 146, 82))    # île du grand lac
for c, rx, ry in (((1.0, 1.5), 0.28, 0.2), ((0.6, 2.3), 0.2, 0.26), ((1.5, 0.95), 0.24, 0.14), ((7.6, 2.9), 0.3, 0.14)):
    lac(ellipse(c[0], c[1], rx, ry), (70, 124, 150), 0.03)
for poly in ([(10.4, 8.9), (8.9, 8.75), (8.3, 9.25), (8.75, 8.95), (10.4, 9.25)],
             [(10.4, 7.85), (9.0, 7.95), (8.2, 8.45), (9.0, 8.15), (10.4, 8.25)]):
    lac(poly, (44, 96, 134), 0.015)                   # fjords
for x, y, r in ((10.35, 2.0, .17), (10.3, 4.9, .13), (10.45, 6.3, .09), (-0.35, 2.1, .16), (-0.3, 4.4, .1),
                (0.1, 0.0, .12), (10.3, 0.4, .1)):
    lac(ellipse(x, y, r, r * 0.8), (150, 164, 104), 0.02)

img = Image.fromarray(np.clip(col, 0, 255).astype(np.uint8), "RGB")
d = ImageDraw.Draw(img)


# --- détails dessinés
def pic(x, y, l, h):
    a, b, c, p = pix(x - l / 2, y), pix(x, y + h), pix(x + l / 2, y), pix(x + l * 0.08, y)
    d.polygon([a, b, c], fill=(134, 136, 146))
    d.polygon([b, c, p], fill=(86, 90, 104))
    d.polygon([b, pix(x - l * 0.2, y + h * 0.58), pix(x - l * 0.07, y + h * 0.66), pix(x + l * 0.02, y + h * 0.52),
               pix(x + l * 0.11, y + h * 0.65), pix(x + l * 0.19, y + h * 0.6)], fill=(246, 249, 252))


for y, pas, l, h, dx in ((10.55, 0.62, 1.0, 0.72, 0.3), (10.15, 0.55, 0.86, 0.52, 0.55), (9.86, 0.66, 0.66, 0.34, 0.25)):
    x = dx
    while x < 9.8:
        pic(x + R.uniform(-.1, .1), y + R.uniform(-.07, .07), l * R.uniform(.85, 1.15), h * R.uniform(.8, 1.2))
        x += pas


def dans(p, poly):
    x, y = p
    r = False
    for i, a in enumerate(poly):
        b = poly[i - 1]
        if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]:
            r = not r
    return r


def semis(poly, par_km2, dessin):
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    aire = abs(sum(poly[i - 1][0] * p[1] - p[0] * poly[i - 1][1] for i, p in enumerate(poly))) / 2
    fait, essais = 0, 0
    while fait < aire * par_km2 and essais < 40000:
        essais += 1
        p = (R.uniform(min(xs), max(xs)), R.uniform(min(ys), max(ys)))
        if not dans(p, poly):
            continue
        u, v = pix(*p)
        iu, iv = int(u), int(v)
        if not (0 <= iu < W and 0 <= iv < H) or not terre[iv, iu] or haut[iv, iu] > 0.6:
            continue
        r, g, b = img.getpixel((iu, iv))
        if b > r + 25 and b > g:                        # pas sur l'eau
            continue
        dessin(u, v)
        fait += 1


def rond(coul, r):
    def f(u, v):
        c = R.choice(coul)
        d.ellipse((u - r + 1, v - r + 2, u + r + 1, v + r + 2), fill=(30, 46, 30))
        d.ellipse((u - r, v - r, u + r, v + r), fill=c)
    return f


def sapin(h):
    def f(u, v):
        d.polygon([(u, v - h), (u - h * 0.5, v + h * 0.45), (u + h * 0.5, v + h * 0.45)], fill=R.choice([(38, 74, 54), (52, 90, 62)]))
    return f


semis(GEANTS, 75, rond([(34, 74, 44), (56, 100, 60), (76, 116, 64)], 8))
semis(MONTS, 110, rond([(196, 112, 42), (168, 72, 36), (206, 154, 54), (96, 110, 58)], 4))
semis(PINS, 85, sapin(11))
semis(BAYOU, 95, rond([(40, 74, 50), (58, 92, 60)], 4))
semis(ALPES, 18, sapin(9))
semis(FLEURS, 210, lambda u, v: d.ellipse((u - 2, v - 2, u + 2, v + 2), fill=R.choice([(238, 122, 162), (252, 216, 70), (152, 112, 208), (250, 250, 242)])))
semis([(1.7, 4.2), (4.0, 4.4), (3.6, 6.0), (2.2, 6.2)], 25, rond([(98, 126, 66)], 4))
semis(ROUGE, 14, rond([(126, 128, 70)], 3))
semis(DELTA, 45, rond([(178, 172, 96)], 2))
semis([(5.9, 4.2), (6.5, 4.2), (6.4, 6.0), (5.6, 6.1)], 40, rond([(92, 122, 62)], 4))

# champs
for k in range(52):
    x = 2.35 + (k % 13) * 0.255
    y = 0.6 + (k // 13) * 0.25
    u, v = pix(x, y)
    d.rectangle((u, v - 36, u + 38, v), fill=R.choice([(196, 196, 110), (164, 176, 86), (212, 190, 112), (148, 166, 84)]), outline=(120, 118, 70))
for x, y in ((6.0, 4.55), (6.2, 4.85), (2.7, 4.4), (3.0, 4.15), (3.4, 4.45)):
    u, v = pix(x, y)
    d.rectangle((u, v - 30, u + 42, v), fill=R.choice([(206, 188, 110), (172, 178, 92)]), outline=(120, 118, 70))


def courbe(pts, n=14):
    """Catmull-Rom."""
    p = [pts[0]] + pts + [pts[-1]]
    out = []
    for i in range(1, len(p) - 2):
        for k in range(n):
            t = k / n
            out.append(tuple(0.5 * (2 * p[i][j] + (p[i + 1][j] - p[i - 1][j]) * t
                                    + (2 * p[i - 1][j] - 5 * p[i][j] + 4 * p[i + 1][j] - p[i + 2][j]) * t * t
                                    + (3 * p[i][j] - p[i - 1][j] - 3 * p[i + 1][j] + p[i + 2][j]) * t ** 3) for j in (0, 1)))
    out.append(pts[-1])
    return [pix(*q) for q in out]


def trait(pts, coul, ep, bord=None):
    q = courbe(pts)
    if bord:
        d.line(q, fill=bord, width=ep + 5, joint="curve")
    d.line(q, fill=coul, width=ep, joint="curve")


# gorges : parois rouges autour de la rivière
GORGE = [(4.75, 6.55), (4.3, 6.25), (4.45, 5.95), (4.15, 5.7), (4.45, 5.45)]
trait(GORGE, (120, 72, 50), 58)
trait(GORGE, (180, 122, 84), 34)
# rivières : du lac gelé à la mer
EAU = (66, 140, 194)
trait([(4.85, 8.65), (5.2, 8.25), (5.0, 7.75), (5.5, 7.45), (5.55, 7.15)], EAU, 9)
trait([(5.55, 6.85), (5.1, 6.65)] + GORGE + [(4.75, 5.25)], EAU, 12)
trait([(5.55, 4.45), (5.5, 3.7), (6.1, 3.2), (6.7, 2.85), (7.6, 2.9), (8.5, 2.6), (9.2, 2.8), (10.2, 2.7)], EAU, 15)
trait([(4.0, 4.95), (3.2, 4.3), (2.5, 3.3), (1.8, 2.5), (1.0, 1.5), (0.1, 0.9)], EAU, 11)
trait([(2.2, 7.9), (2.0, 7.0), (2.9, 6.2), (3.9, 5.2), (4.2, 5.0)], EAU, 6)
trait([(1.0, 1.5), (0.6, 2.3), (-0.2, 2.7)], EAU, 7)
trait([(1.0, 1.5), (1.5, 0.95), (1.7, 0.0)], EAU, 7)

# routes, sentiers, voie ferrée
ROUTE, BORD = (240, 224, 180), (92, 72, 44)
for r in ([(9.0, 0.75), (8.0, 0.85), (6.6, 0.8), (5.6, 1.0), (4.0, 1.15), (2.4, 1.2), (1.9, 2.0)],
          [(8.35, 1.0), (8.3, 1.9), (7.7, 2.5), (7.2, 3.6), (7.0, 4.6), (6.6, 5.6), (6.2, 6.5), (5.3, 6.55), (4.4, 6.9)],
          [(2.4, 1.2), (2.9, 2.4), (3.5, 3.2), (3.9, 4.0), (3.5, 4.9), (3.1, 5.9), (3.4, 6.6), (4.4, 6.9)],
          [(3.5, 3.2), (4.7, 3.4), (6.0, 4.3), (7.0, 4.6), (8.4, 4.9), (9.3, 5.4)],
          [(3.5, 4.9), (2.4, 4.9), (1.3, 5.3)],
          [(6.6, 5.6), (8.2, 6.6), (8.6, 7.6)]):
    trait(r, ROUTE, 7, BORD)
for r in ([(4.4, 6.9), (4.0, 7.8), (4.3, 8.4), (3.9, 8.9)], [(3.4, 6.6), (2.2, 7.4), (1.5, 8.4)],
          [(4.0, 7.8), (6.0, 8.2), (7.0, 8.8), (8.3, 8.6)]):
    q = courbe(r, 40)
    for i in range(0, len(q) - 4, 8):
        d.line(q[i:i + 5], fill=(96, 56, 30), width=5)
VOIE = [(8.9, 0.95), (7.4, 1.45), (5.6, 2.2), (4.7, 3.0), (4.3, 3.95), (6.2, 4.05), (7.9, 4.45), (9.1, 3.5),
        (9.35, 1.8), (8.9, 0.95)]
q = courbe(VOIE, 60)
d.line(q, fill=(40, 34, 32), width=5, joint="curve")
for i in range(0, len(q) - 1, 5):
    (ax, ay), (bx, by) = q[i], q[i + 1]
    n = math.hypot(bx - ax, by - ay) or 1
    ex, ey = -(by - ay) / n * 7, (bx - ax) / n * 7
    d.line([(ax - ex, ay - ey), (ax + ex, ay + ey)], fill=(40, 34, 32), width=2)

# villes, à leur taille réelle
def quartier(x0, y0, x1, y1, fond, toits, pas):
    a, b = pix(x0, y1), pix(x1, y0)
    d.rectangle((a[0], a[1], b[0], b[1]), fill=fond, outline=(70, 40, 28), width=3)
    u = a[0] + 6
    while u < b[0] - pas:
        v = a[1] + 6
        while v < b[1] - pas:
            d.rectangle((u, v, u + pas * 0.62, v + pas * 0.62), fill=R.choice(toits))
            v += pas
        u += pas


quartier(8.0, 0.4, 9.42, 1.06, (206, 176, 146), [(166, 84, 62), (188, 108, 78), (128, 92, 80)], 17)
quartier(6.6, 0.5, 7.3, 0.98, (110, 150, 86), [(242, 238, 226), (220, 214, 196)], 24)
quartier(7.35, 0.56, 7.95, 0.94, (178, 160, 136), [(150, 96, 74), (126, 112, 100)], 18)
quartier(5.75, 0.55, 6.5, 0.9, (170, 164, 120), [(196, 182, 152), (150, 120, 96)], 26)
a, b = pix(8.55, 0.74), pix(8.75, 0.62)
d.rectangle((a[0], a[1], b[0], b[1]), fill=(236, 236, 232), outline=(60, 60, 70), width=2)

# limite dans l'eau (la terre du nord est la muraille)
lim = [(0.0, 10.4), (-0.3, 8.0), (-0.55, 6.0), (-0.65, 3.8), (-0.7, 1.5), (-0.3, -0.45), (2.5, -0.55), (5.5, -0.6),
       (8.5, -0.65), (10.4, -0.3), (10.7, 1.8), (10.7, 4.5), (10.65, 7.0), (10.6, 9.0), (10.1, 10.4)]
q = courbe(lim, 40)
for i in range(0, len(q) - 3, 6):
    d.line(q[i:i + 4], fill=(240, 96, 84), width=4)


# --- lieux et noms
def police(t, gras=True):
    return ImageFont.truetype("C:/Windows/Fonts/%s" % ("segoeuib.ttf" if gras else "segoeui.ttf"), t)


def texte(x, y, s, t=32, coul=(255, 255, 255), halo=(18, 24, 28)):
    d.multiline_text(pix(x, y), s, font=police(t), fill=coul, anchor="mm", align="center", stroke_width=4,
                     stroke_fill=halo, spacing=0)


def pastille(x, y, s, fond=(250, 196, 70), r=23, t=26):
    u, v = pix(x, y)
    d.ellipse((u - r, v - r, u + r, v + r), fill=fond, outline=(34, 24, 10), width=3)
    d.text((u, v), s, font=police(t), fill=(28, 20, 6), anchor="mm")


LIEUX = [(8.65, 8.55, "Codfish Steps"), (3.9, 8.9, "Graystone Refuge"), (1.5, 8.4, "Mossback Trappers' Camp"),
         (4.55, 6.95, "hameau des monts"), (1.3, 5.3, "Played-Out Mine"), (2.4, 4.9, "relais de diligence"),
         (5.3, 5.1, "Island of Ruins"), (3.55, 3.15, "Lazy Spur Ranch"), (4.7, 3.4, "Hatcher's Switch"),
         (9.3, 5.4, "Mullet Harbor"), (8.4, 6.65, "Yellow Row"), (9.55, 3.9, "The Great Light"), (7.6, 3.2, "Waltz Pilings"),
         (1.0, 1.85, "Shantyboat Bend"), (3.3, 1.5, "Bellefontaine Manor"), (6.15, 5.35, "Fort Desolation"),
         (7.55, 2.15, "Our Lady of the Bayou"), (3.0, 7.25, "Blue Ice Cave")]
for x, y, nom in LIEUX:
    u, v = pix(x, y)
    d.polygon([(u, v - 13), (u + 11, v), (u, v + 13), (u - 11, v)], fill=(255, 250, 235), outline=(34, 24, 10), width=3)
    d.text((u, v + 27), nom, font=police(22), fill=(255, 250, 235), anchor="mm", stroke_width=3, stroke_fill=(20, 22, 22))

def etoile(x, y, r=27):
    u, v = pix(x, y)
    pts = [(u + (r if k % 2 == 0 else r * 0.45) * math.sin(k * math.pi / 5), v - (r if k % 2 == 0 else r * 0.45) * math.cos(k * math.pi / 5))
           for k in range(10)]
    d.polygon(pts, fill=(255, 208, 60), outline=(60, 34, 4), width=3)


# le haut lieu de chaque zone (tools/carte_zones.py)
for x, y in ((4.0, 9.35), (9.45, 8.75), (1.05, 8.55), (6.15, 7.25), (3.85, 6.2), (0.85, 5.0), (5.55, 5.3), (8.45, 5.55),
             (2.85, 3.55), (7.05, 3.3), (0.55, 1.55), (3.75, 1.45), (6.95, 0.75), (8.65, 0.9), (9.2, 3.9)):
    etoile(x, y)

texte(5.0, 10.62, "MONTAGNES INFRANCHISSABLES", 54, (255, 228, 172))
for x, y, s, t in ((6.3, 9.3, "1  HAUTES MONTAGNES", 40), (4.7, 9.05, "lac gelé", 30), (8.75, 9.55, "2  FJORDS", 38),
                   (1.45, 7.75, "3  FORÊT\nDES GÉANTS", 36), (5.75, 7.75, "4  MONTS DE LA BRUME", 38),
                   (3.5, 5.85, "5  GORGES", 34), (1.15, 4.5, "6  TERRES\nROUGES", 38), (5.0, 4.6, "7  GRAND LAC", 36),
                   (8.15, 5.85, "8  PINÈDES ET\nTOURBIÈRES", 34), (4.15, 2.6, "9  PRAIRIES FLEURIES", 36),
                   (8.35, 3.55, "10  BAYOU", 38), (0.95, 0.7, "11  DELTA", 36), (4.1, 0.55, "12  ROUTE DU FLEUVE", 34),
                   (6.95, 0.3, "13  GARDEN DISTRICT", 27), (8.75, 1.32, "14  VIEUX CARRÉ", 32), (9.35, 2.25, "15  PLAGES", 30)):
    texte(x, y, s, t)
for x, y, s in ((8.55, 1.75, "A"), (7.65, 1.18, "B"), (6.1, 1.15, "C"), (7.15, 4.0, "D"), (2.75, 2.15, "E"), (4.3, 8.05, "F")):
    pastille(x, y, s)
texte(5.0, -0.35, "LE MISSISSIPPI ET LE GOLFE", 40, (214, 236, 250))
texte(-0.45, 7.2, "O\nC\nÉ\nA\nN", 36, (214, 236, 250))
texte(10.45, 7.2, "O\nC\nÉ\nA\nN", 36, (214, 236, 250))
texte(10.45, 10.6, "N\n▲", 40)
u, v = pix(8.4, -0.75)
d.line([(u, v), (u + 2 * PX / KM, v)], fill=(255, 255, 255), width=8)
d.text((u + PX / KM, v - 24), "2 km", font=police(28), fill=(255, 255, 255), anchor="mm")

# --- légende
km2 = terre.sum() / PX ** 2 * KM ** 2
ouvert = (terre & (masque(NORD, 0.0) < 0.5)).sum() / PX ** 2 * KM ** 2            # sans la muraille
toile = Image.new("RGB", (W, H + BAS), (22, 28, 34))
toile.paste(img, (0, 0))
d = ImageDraw.Draw(toile)


def ligne(x, y, s, t=32, gras=False, coul=(230, 234, 238)):
    d.text((x, H + y), s, font=police(t, gras), fill=coul)


ligne(50, 28, "Environ %d km² à parcourir, l'ordre de grandeur de RDR2 (environ 75 km² d'après les joueurs)" % round(ouvert), 40, True, (255, 228, 172))
ZONES = [("1  Hautes montagnes : neige, lac gelé, alpages", "9  Prairies fleuries : fleurs, chevaux, ranch"),
         ("2  Fjords : bras de mer entre les falaises", "10  Bayou : marais, cyprès, barque"),
         ("3  Forêt des géants : arbres très anciens", "11  Delta : lagunes, roseaux, pélicans"),
         ("4  Monts de la Brume : automne, chute", "12  Route du fleuve : canne, plantations"),
         ("5  Gorges : canyon, rapides, grottes", "13  Garden District : manoirs, tramway"),
         ("6  Terres rouges : mesas, canyons secs, mine", "14  Vieux Carré : la ville"),
         ("7  Grand lac : île et ruines", "15  Plages : dunes, phare, îlots"),
         ("8  Pinèdes et tourbières : brume, cerfs", "")]
for i, (a_, b_) in enumerate(ZONES):
    ligne(50, 110 + i * 50, a_)
    ligne(1130, 110 + i * 50, b_)
ligne(50, 540, "Transitions", 36, True, (250, 196, 70))
for i, (a_, b_) in enumerate((("A  Esplanade, de la ville au bayou", "D  Du bayou aux pinèdes"),
                              ("B  Avenue St. Charles", "E  Du fleuve aux prairies"),
                              ("C  Village de la levée", "F  Montée vers les neiges"))):
    ligne(50, 600 + i * 46, a_)
    ligne(1130, 600 + i * 46, b_)
ligne(50, 760, "Trait plein : routes.  Tirets : sentiers.  Noir : voie ferrée.  Losanges : lieux.  Étoiles : hauts lieux (voir les fiches).", 30)
ligne(50, 810, "Nord : muraille de montagnes.  Ouest, est et sud : océan, Mississippi et golfe (limite en rouge).", 30, True)

SORTIE.parent.mkdir(parents=True, exist_ok=True)
toile.save(SORTIE)
print(SORTIE, toile.size, "terre : %.0f km2, parcourable : %.0f km2" % (km2, ouvert))
