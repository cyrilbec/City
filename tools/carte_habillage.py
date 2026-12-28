"""Habillage des rendus : noms sans chevauchement, cartouche, rose des vents, échelle, légende.

    python tools/carte_habillage.py relief      -> out/carte/monde_relief.png
    python tools/carte_habillage.py carte       -> out/carte/monde_carte.png   (vignettes prises dans les vues z01 à z15)
    python tools/carte_habillage.py zones       -> out/carte/monde_zones.png   (les quinze paysages)
    python tools/carte_habillage.py z06 ...     -> out/carte/monde_vue_<nom>.png
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from carte_image import DOSSIER, developper  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
PALATINO = "C:/Windows/Fonts/"
CREME = (255, 244, 216)
OR = (255, 209, 120)
ENCRE = (20, 24, 32)


def police(t, style=""):
    return ImageFont.truetype(PALATINO + {"": "pala.ttf", "g": "palab.ttf", "i": "palai.ttf", "gi": "palabi.ttf"}[style], int(t))


# ------------------------------------------------------------------ fiches des zones (docs/CARTE_ZONES.md)
FICHES = {
    1: ("Hautes montagnes", "La grotte de glace bleue au bord du lac gelé", "pins tordus, lupins alpins, lichens orange",
        "mouflons, chèvres des neiges, marmottes, aigle royal", "grotte_glace"),
    2: ("Fjords", "La cascade qui tombe droit dans la mer", "épicéas sur les parois, mousses, grandes fougères",
        "orques, phoques, loutres, macareux, pygargues", "cascade_fjord"),
    3: ("Forêt des géants", "L'arbre creux que l'on traverse à pied", "séquoias, fougères hautes, trilles blancs",
        "wapitis, ours noirs, chouettes, écureuils volants", "arbre_creux"),
    4: ("Monts de la Brume", "La chute du Voile et le lac aux Corbeaux", "érables rouges, chênes, bouleaux dorés",
        "cerfs, dindons sauvages, castors, faucons", "chute_voile"),
    5: ("Gorges", "La cascade derrière laquelle on passe, les sources chaudes", "genévriers, capillaires, saules",
        "loutres, truites, faucons pèlerins, chauves-souris", "sources"),
    6: ("Terres rouges", "La grande arche de pierre", "yuccas en fleurs, figuiers de Barbarie, sauge",
        "mustangs, coyotes, lièvres, serpents à sonnette, vautours", "arche"),
    7: ("Grand lac", "L'île aux ruines, atteinte en barque", "saules pleureurs, bouleaux, nénuphars",
        "orignaux, huards, balbuzards, castors", "ile_ruines"),
    8: ("Pinèdes et tourbières", "Le tapis de plantes carnivores sous les pins", "grands pins, sphaignes rouges, sarracénies",
        "grues, lynx roux, grands pics, cerfs", "carnivores"),
    9: ("Prairies fleuries", "Le chêne aux papillons monarques", "lupins bleus, coréopsis, rudbeckies, grandes herbes",
        "bisons, chevaux libres, chiens de prairie, alouettes", "monarques"),
    10: ("Bayou", "La cathédrale de cyprès au-dessus de l'eau", "cyprès chauves, mousse espagnole, iris de Louisiane",
         "alligators, hérons, aigrettes, spatules roses, tortues", "cypres"),
    11: ("Delta", "L'île aux oiseaux, couverte de nids", "roseaux dorés, jacinthes d'eau, palmettos",
         "pélicans, ibis, dauphins, crabes bleus", "oiseaux"),
    12: ("Route du fleuve", "L'allée de chênes jusqu'à la maison de plantation", "chênes verts, canne à sucre, magnolias",
         "aigrettes, cardinaux, mules, faucons", "allee"),
    13: ("Garden District", "La voûte de chênes au-dessus du tramway", "magnolias, camélias, azalées, glycines",
         "colibris, geais bleus, écureuils, chats", "voute"),
    14: ("Vieux Carré", "La place devant la cathédrale, à la nuit tombante", "bougainvillées, fougères aux balcons, bananiers",
         "mules, chiens, pigeons, moineaux, chauves-souris", "cathedrale"),
    15: ("Plages", "Le grand phare et la ponte des tortues au clair de lune", "oyats, liserons des dunes, pins parasols",
         "tortues marines, dauphins, sternes, crabes", "phare"),
    16: ("Zone industrielle", "Le port et sa gare de triage au crépuscule", "herbes folles entre les voies, saules, ronces",
         "mouettes, pigeons, rats, chats errants, hérons", "gare_triage"),
    17: ("Faubourgs", "Les maisons de bois à vérandas, sous les pacaniers", "pacaniers, bananiers, potagers, chèvrefeuille",
         "chiens, chats, poules, chèvres, moqueurs", "faubourg"),
    18: ("Îles du large", "La salle de bal engloutie, au couchant", "oyats, chênes couchés, palmiers nains",
         "pélicans, sternes, phoques, tortues, dauphins", "ile_salle_bal"),
}
COULEURS = {1: (150, 170, 200), 2: (46, 104, 150), 3: (38, 100, 56), 4: (196, 92, 36), 5: (26, 150, 130), 6: (190, 78, 40),
            7: (44, 110, 178), 8: (112, 118, 66), 9: (150, 100, 190), 10: (70, 120, 88), 11: (176, 148, 50),
            12: (130, 156, 52), 13: (200, 90, 130), 14: (150, 62, 62), 15: (206, 168, 90),
            16: (96, 84, 80), 17: (188, 128, 60), 18: (40, 130, 160)}

NOMBRES = {15: "Quinze", 16: "Seize", 17: "Dix-sept"}


def presentes(meta=None, vues=False):
    """Zones que les rendus permettent d'habiller : haut lieu connu de la vue, ou vue rapprochée calculée."""
    return [n for n, f in FICHES.items()
            if (meta is None or f[4] in meta["lieux"]) and (not vues or (DOSSIER / "brut" / ("z%02d.exr" % n)).exists())]


# ------------------------------------------------------------------ placement sans chevauchement
class Placeur:
    def __init__(self, w, h, marge=20):
        self.w, self.h, self.marge = w, h, marge
        self.boites = []                                 # (x0, y0, x1, y1) : noms et repères
        self.noms = []
        self.fils = []                                   # segments de rappel

    def occupe(self, x0, y0, x1, y1):
        self.boites.append((x0, y0, x1, y1))

    def rond(self, x, y, r):
        self.occupe(x - r, y - r, x + r, y + r)

    @staticmethod
    def croise(a, b, jeu=4):
        return not (a[2] + jeu <= b[0] or b[2] + jeu <= a[0] or a[3] + jeu <= b[1] or b[3] + jeu <= a[1])

    @staticmethod
    def segment_touche(p, q, b):
        x0, y0, x1, y1 = b
        for t in np.linspace(0, 1, 40):
            x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
            if x0 < x < x1 and y0 < y < y1:
                return True
        return False

    def placer(self, ax, ay, lw, lh, ecarts=(14, 40, 80, 130, 200, 290, 400, 540), prefer=None, centre=False, propre=None):
        """Trouve une place près de l'ancre (ax, ay). Renvoie (x0, y0, fil) ; fil : segment de rappel ou None."""
        dirs = prefer or (0, 180, 270, 90, 320, 220, 40, 140, 345, 195, 15, 165, 295, 245, 65, 115)
        essais = []
        if centre:
            essais.append((0, ax - lw / 2, ay - lh / 2))
        for e in ecarts:
            for k, a in enumerate(dirs):
                ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
                x = ax + ca * e - lw / 2 + ca * lw / 2
                y = ay + sa * e - lh / 2 + sa * lh / 2
                essais.append((e + k * 2.5, x, y))
        essais.sort(key=lambda v: v[0])
        for cout, x, y in essais:
            b = (x, y, x + lw, y + lh)
            if x < self.marge or y < self.marge or x + lw > self.w - self.marge or y + lh > self.h - self.marge:
                continue
            if any(self.croise(b, o) for o in self.boites):
                continue
            if any(self.segment_touche(p, q, b) for p, q in self.fils):
                continue
            # rappel : du point vers le bord le plus proche de la boîte
            cx = min(max(ax, x), x + lw)
            cy = min(max(ay, y), y + lh)
            fil = None
            if math.hypot(cx - ax, cy - ay) > 34:
                fil = ((ax, ay), (cx, cy))
                if any(o is not propre and self.segment_touche(fil[0], fil[1], o) and not (o[0] <= ax <= o[2] and o[1] <= ay <= o[3])
                       for o in self.boites):
                    continue
            self.boites.append(b)
            self.noms.append(b)
            if fil:
                self.fils.append(fil)
            return x, y, fil
        print("  ! pas de place pour une étiquette en", ax, ay)
        return None

    def controle(self):
        """Nombre de noms qui en touchent un autre ou un repère."""
        n = 0
        for a in self.noms:
            n += sum(1 for b in self.boites if b is not a and self.croise(a, b, -1))
        return n


# ------------------------------------------------------------------ texte
def mesurer(lignes):
    """lignes : [(texte, police, couleur, espacement)] -> largeur, hauteur, positions."""
    w, y, pos = 0, 0, []
    for t, f, c, esp in lignes:
        lw = f.getlength(t) + esp * max(len(t) - 1, 0)
        h = int(f.size * 1.14)
        pos.append((y, lw))
        w = max(w, lw)
        y += h
    return w, y, pos


def ecrire_ligne(d, x, y, t, f, c, esp, contour, cc=ENCRE):
    if not esp:
        d.text((x, y), t, font=f, fill=c, stroke_width=contour, stroke_fill=cc + (235,))
        return
    xx = x
    for ch in t:                                         # le contour d'abord, pour ne pas mordre la lettre voisine
        d.text((xx, y), ch, font=f, fill=cc + (235,), stroke_width=contour, stroke_fill=cc + (235,))
        xx += f.getlength(ch) + esp
    xx = x
    for ch in t:
        d.text((xx, y), ch, font=f, fill=c)
        xx += f.getlength(ch) + esp


class Calque:
    """Calque des noms, avec une ombre douce sous les lettres."""

    def __init__(self, w, h):
        self.im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def bloc(self, x, y, lignes, align="centre", contour=4):
        w, h, pos = mesurer(lignes)
        for (t, f, c, esp), (dy, lw) in zip(lignes, pos):
            xx = x + {"centre": (w - lw) / 2, "gauche": 0, "droite": w - lw}[align]
            ecrire_ligne(self.d, xx, y + dy, t, f, c, esp, contour)

    def fil(self, fil, ep=3):
        if not fil:
            return
        (ax, ay), (bx, by) = fil
        self.d.line([(ax, ay), (bx, by)], fill=ENCRE + (200,), width=ep + 3)
        self.d.line([(ax, ay), (bx, by)], fill=CREME + (255,), width=ep)
        self.d.ellipse((ax - ep * 2, ay - ep * 2, ax + ep * 2, ay + ep * 2), fill=CREME, outline=ENCRE, width=2)

    def courbe(self, pts, texte, f, c, esp=0, debut=0.5, contour=3, placeur=None):
        """Texte le long d'une ligne (pixels), centré à la fraction « debut » de sa longueur."""
        p = np.array(pts, float)
        if p[-1, 0] < p[0, 0]:
            p = p[::-1]
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        larg = [f.getlength(ch) + esp for ch in texte]
        total = sum(larg)
        x = s[-1] * debut - total / 2
        for ch, lw in zip(texte, larg):
            m = x + lw / 2
            x += lw
            if ch == " " or m < 0 or m > s[-1]:
                continue
            pt = np.array([np.interp(m, s, p[:, 0]), np.interp(m, s, p[:, 1])])
            a = np.array([np.interp(m - f.size, s, p[:, 0]), np.interp(m - f.size, s, p[:, 1])])
            b = np.array([np.interp(m + f.size, s, p[:, 0]), np.interp(m + f.size, s, p[:, 1])])
            ang = math.atan2(b[1] - a[1], b[0] - a[0])
            t = int(f.size * 2.4)
            g = Image.new("RGBA", (t, t), (0, 0, 0, 0))
            gd = ImageDraw.Draw(g)
            gd.text((t / 2, t / 2), ch, font=f, fill=c, anchor="mm", stroke_width=contour, stroke_fill=ENCRE + (200,))
            g = g.rotate(-math.degrees(ang), resample=Image.BICUBIC, center=(t / 2, t / 2))
            self.im.alpha_composite(g, (int(pt[0] - t / 2), int(pt[1] - t / 2)))
            if placeur:
                placeur.rond(pt[0], pt[1], f.size * 0.45)

    def poser(self, fond, ombre=7):
        a = self.im.split()[3]
        o = a.filter(ImageFilter.GaussianBlur(ombre)).point(lambda v: min(255, int(v * 1.5)))
        noir = Image.new("RGBA", self.im.size, (8, 12, 20, 0))
        noir.putalpha(o.point(lambda v: int(v * 0.62)))
        base = fond.convert("RGBA")
        base.alpha_composite(noir)
        base.alpha_composite(self.im)
        return base.convert("RGB")


def pastille(d, x, y, r, texte, fond, t=None):
    d.ellipse((x - r - 3, y - r - 3, x + r + 3, y + r + 3), fill=ENCRE + (255,))
    d.ellipse((x - r, y - r, x + r, y + r), fill=fond + (255,), outline=CREME + (255,), width=max(2, int(r * 0.1)))
    d.text((x, y), texte, font=police(t or r * 1.15, "g"), fill=(255, 250, 236), anchor="mm",
           stroke_width=2, stroke_fill=ENCRE)


def etoile(d, x, y, r, fond=OR):
    pts = [(x + (r if k % 2 == 0 else r * 0.45) * math.sin(k * math.pi / 5),
            y - (r if k % 2 == 0 else r * 0.45) * math.cos(k * math.pi / 5)) for k in range(10)]
    d.polygon(pts, fill=fond + (255,), outline=ENCRE + (255,), width=max(2, int(r * 0.14)))


# ------------------------------------------------------------------ vue en relief
def relief():
    im, meta = developper("relief")
    W, H = im.size
    k = W / 5120
    cal = Calque(W, H)
    pl = Placeur(W, H, int(30 * k))
    # titre
    titre = [("LA GRANDE CARTE", police(150 * k, "g"), CREME, 16 * k),
             ("Du Mississippi aux neiges du Nord, sans un seul rechargement", police(62 * k, "i"), OR, 0)]
    tw, th, _ = mesurer(titre)
    cal.bloc(80 * k, 60 * k, titre, "gauche", int(5 * k) + 1)
    pl.occupe(40 * k, 30 * k, 80 * k + tw + 40 * k, 60 * k + th + 30 * k)
    anchors = {n: meta["lieux"][FICHES[n][4]]["px"] for n in presentes(meta)}
    for n, (x, y, _z) in anchors.items():
        pl.rond(x, y, 26 * k)
    # ordre : d'abord les endroits les plus serrés
    pref = {1: (180, 200, 160, 270, 340, 20), 2: (0, 345, 15, 320), 3: (180, 200, 160, 225), 4: (0, 340, 20, 310),
            5: (180, 165, 195, 225), 6: (180, 210, 150, 270), 7: (0, 20, 340, 90), 8: (0, 340, 20, 45),
            9: (180, 160, 200, 120), 10: (0, 20, 340, 90), 11: (270, 250, 210, 180), 12: (90, 110, 70, 135),
            13: (90, 75, 110, 60), 14: (55, 70, 40, 90, 20), 15: (0, 340, 20, 300), 16: (0, 320, 340, 290),
            17: (110, 90, 130, 70)}
    for n in (14, 17, 16, 13, 12, 5, 7, 4, 1, 9, 10, 8, 6, 3, 11, 15, 2):
        if n not in anchors:
            continue
        nom, haut = FICHES[n][0], FICHES[n][1]
        court = {5: "La cascade et les sources chaudes", 12: "L'allée de chênes centenaires", 14: "La cathédrale et sa place",
                 15: "Le grand phare", 1: "La grotte de glace bleue", 8: "Le tapis de plantes carnivores",
                 16: "Le port et la gare de triage", 17: "Les vérandas sous les pacaniers"}.get(n, haut)
        lignes = [("%d  %s" % (n, nom.upper()), police(62 * k, "g"), CREME, 3 * k), (court, police(48 * k, "i"), OR, 0)]
        w, h, _ = mesurer(lignes)
        ax, ay = anchors[n][0], anchors[n][1]
        r = pl.placer(ax, ay, w + 16 * k, h + 8 * k, ecarts=[e * k for e in (60, 110, 170, 250, 340, 450, 600, 800)],
                      prefer=pref.get(n))
        if r:
            x, y, fil = r
            cal.fil(fil, max(2, int(4 * k)))
            cal.bloc(x + 8 * k, y + 2 * k, lignes, "centre", int(4 * k) + 1)
    for n, (x, y, _z) in anchors.items():
        etoile(cal.d, x, y, 24 * k)
    # mers et muraille
    for texte, x, y in (("GOLFE  DU  CROISSANT", 0.56, 0.958), ("OCÉAN DU COUCHANT", 0.075, 0.60), ("MER DU LEVANT", 0.925, 0.46)):
        f = police(58 * k, "i")
        w = f.getlength(texte) + 6 * k * len(texte)
        r = pl.placer(x * W, y * H, w, 70 * k, ecarts=[e * k for e in (20, 60, 120, 200, 300)], centre=True)
        if r:
            ecrire_ligne(cal.d, r[0], r[1], texte, f, (196, 224, 248), 6 * k, int(3 * k) + 1)
    a = np.array(meta["arete"])[:, :2]
    haut = a[:, 1].min()
    r = pl.placer(W * 0.73, max(haut - 10 * k, 90 * k), 1500 * k, 80 * k, ecarts=[e * k for e in (20, 60, 120, 200, 300, 450)],
                  centre=True, prefer=(270, 0, 180, 315, 225))
    if r:
        ecrire_ligne(cal.d, r[0], r[1], "LA GRANDE MURAILLE, INFRANCHISSABLE", police(54 * k, "g"), (255, 232, 196), 5 * k, int(4 * k) + 1)
    print("relief : chevauchements d'étiquettes :", pl.controle())
    out = cal.poser(im, 8 * k)
    out.save(DOSSIER / "monde_relief.png")
    print(DOSSIER / "monde_relief.png", out.size)


# ------------------------------------------------------------------ carte vue de dessus
def rose(d, cx, cy, r):
    d.ellipse((cx - r * 1.06, cy - r * 1.06, cx + r * 1.06, cy + r * 1.06), fill=(14, 30, 52, 190), outline=OR + (255,), width=int(r * .03))
    d.ellipse((cx - r * .7, cy - r * .7, cx + r * .7, cy + r * .7), outline=OR + (255,), width=max(2, int(r * .012)))
    for k in range(32):
        a = k * math.pi / 16
        d.line([(cx + math.sin(a) * r * .95, cy - math.cos(a) * r * .95), (cx + math.sin(a) * r * 1.04, cy - math.cos(a) * r * 1.04)],
               fill=OR + (255,), width=max(2, int(r * .012)))
    for i, (long_, larg) in enumerate(((0.6, 0.1), (0.92, 0.17))):
        for k in range(4):
            a = k * math.pi / 2 + (math.pi / 4 if i == 0 else 0)
            pointe = (cx + math.sin(a) * r * long_, cy - math.cos(a) * r * long_)
            g = (cx + math.sin(a - math.pi / 4) * r * larg, cy - math.cos(a - math.pi / 4) * r * larg)
            dr = (cx + math.sin(a + math.pi / 4) * r * larg, cy - math.cos(a + math.pi / 4) * r * larg)
            d.polygon([(cx, cy), g, pointe], fill=CREME + (255,))
            d.polygon([(cx, cy), pointe, dr], fill=(196, 122, 66, 255))
    d.text((cx, cy - r * 1.28), "N", font=police(r * .42, "g"), fill=CREME, anchor="mm", stroke_width=4, stroke_fill=ENCRE)


def lissee(pts):
    return [(float(p[0]), float(p[1])) for p in pts]


def tirets(d, pts, plein, vide, fill, width):
    reste, on = plein, True
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        L = math.hypot(bx - ax, by - ay)
        t = 0.0
        while t < L:
            pas = min(reste, L - t)
            if on:
                d.line([(ax + (bx - ax) * t / L, ay + (by - ay) * t / L),
                        (ax + (bx - ax) * (t + pas) / L, ay + (by - ay) * (t + pas) / L)], fill=fill, width=width)
            t += pas
            reste -= pas
            if reste <= 0:
                on = not on
                reste = plein if on else vide


def carte():
    im, meta = developper("carte")
    W, H = im.size
    k = W / 4400
    monde = json.loads((DOSSIER / "monde.json").read_text(encoding="utf-8"))
    ppm = meta["px_par_m"]
    cx, cy = meta["camera"][0], meta["camera"][1]

    def P(x, y):
        return (W / 2 + (x * 1000 - cx) * ppm, H / 2 - (y * 1000 - cy) * ppm)

    cal = Calque(W, H)
    d = cal.d
    # voies
    for c in meta["routes"]:
        p = lissee(c)
        d.line(p, fill=(64, 42, 24, 190), width=int(11 * k), joint="curve")
        d.line(p, fill=(255, 232, 184, 255), width=int(6 * k), joint="curve")
    for c in meta.get("reseau", []):                       # réseau de chemins, discret sous les grands sentiers
        p = lissee(c["pts"])
        if c["rang"] == "chemin":
            d.line(p, fill=(236, 214, 170, 215), width=max(int(4 * k), 1), joint="curve")
        elif c["rang"] == "sentier":
            tirets(d, p, 13 * k, 9 * k, (240, 222, 184, 205), max(int(3 * k), 1))
        else:
            tirets(d, p, 4 * k, 9 * k, (240, 222, 184, 170), max(int(3 * k), 1))
    for c in meta["sentiers"]:
        tirets(d, lissee(c), 20 * k, 13 * k, (50, 30, 16, 220), int(9 * k))
        tirets(d, lissee(c), 20 * k, 13 * k, (255, 196, 130, 255), int(4 * k))
    for c in meta["rail"]:
        p = lissee(c)
        d.line(p, fill=(246, 240, 226, 230), width=int(12 * k), joint="curve")
        d.line(p, fill=(32, 26, 26, 255), width=int(7 * k), joint="curve")
        tirets(d, p, 16 * k, 16 * k, (246, 240, 226, 255), int(4 * k))
    # limite de navigation, dans l'eau
    lim = [(-7.9, 2.2), (-8.05, 0.0), (-8.1, -2.0), (-8.05, -4.0), (-7.9, -6.0), (-6.4, -6.55), (-3.6, -6.55),
           (-1.0, -6.45), (2.0, -6.45), (5.0, -6.6), (7.0, -6.55), (8.1, -6.0), (8.15, -4.0), (8.3, -2.0),
           (8.3, 0.5), (8.28, 2.8)]
    q = [P(*p) for p in lim]
    tirets(d, q, 34 * k, 26 * k, (255, 150, 130, 220), int(6 * k))

    pl = Placeur(W, H, int(24 * k))
    # réserve : cartouche, rose, échelle
    cart = [("LA GRANDE CARTE", police(132 * k, "g"), CREME, 14 * k),
            ("Du Mississippi aux neiges du Nord", police(62 * k, "i"), OR, 0)]
    tw, th, _ = mesurer(cart)
    bx0, by0 = 50 * k, 50 * k
    d.rounded_rectangle((bx0, by0, bx0 + tw + 90 * k, by0 + th + 70 * k), radius=18 * k, fill=(16, 30, 50, 215),
                        outline=OR + (255,), width=int(5 * k))
    d.rounded_rectangle((bx0 + 12 * k, by0 + 12 * k, bx0 + tw + 78 * k, by0 + th + 58 * k), radius=12 * k,
                        outline=OR + (200,), width=int(2 * k))
    cal.bloc(bx0 + 45 * k, by0 + 30 * k, cart, "centre", int(3 * k))
    pl.occupe(bx0, by0, bx0 + tw + 90 * k, by0 + th + 70 * k)
    rr = 170 * k
    rx, ry = W - 300 * k, H - 330 * k
    rose(d, rx, ry, rr)
    pl.occupe(rx - rr * 1.2, ry - rr * 1.6, rx + rr * 1.2, ry + rr * 1.2)
    ex, ey = 80 * k, H - 110 * k
    km1 = 1000 * ppm
    d.rounded_rectangle((ex - 44 * k, ey - 78 * k, ex + 4 * km1 + 90 * k, ey + 46 * k), radius=16 * k, fill=(16, 30, 50, 215),
                        outline=OR + (255,), width=int(3 * k))
    for i in range(4):
        d.rectangle((ex + i * km1, ey, ex + (i + 1) * km1, ey + 22 * k), fill=(CREME if i % 2 == 0 else (196, 122, 66)) + (255,),
                    outline=ENCRE + (255,), width=int(3 * k))
    for i in range(5):
        d.text((ex + i * km1, ey - 34 * k), "%d" % i if i < 4 else "4 km", font=police(46 * k, "g"), fill=CREME, anchor="mm",
               stroke_width=int(4 * k), stroke_fill=ENCRE)
    pl.occupe(ex - 44 * k, ey - 78 * k, ex + 4 * km1 + 90 * k, ey + 46 * k)

    # repères (réservés avant les noms)
    hauts = {n: meta["lieux"][FICHES[n][4]]["px"] for n in presentes(meta)}
    autres = {c: v for c, v in meta["lieux"].items() if not v["haut"] and c != "plantation" and c != "hameau_levee"}
    for x, y, _z in hauts.values():
        pl.rond(x, y, 30 * k)
    for v in autres.values():
        pl.rond(v["px"][0], v["px"][1], 14 * k)
    for t in meta["transitions"]:
        pl.rond(t["px"][0], t["px"][1], 34 * k)
    for s_ in meta["sommets"]:
        pl.rond(s_["px"][0], s_["px"][1], 18 * k)

    # grands noms courbes
    fl = lissee(meta["fleuve"])
    cal.courbe(fl, "LE  MISSISSIPPI", police(66 * k, "gi"), (255, 236, 204), 8 * k, 0.70, int(4 * k), pl)
    ar = [p[:2] for p in meta["arete"]]
    ar = np.array(ar, float)
    ar[:, 1] -= 120 * k
    for _ in range(3):
        ar[1:-1] = (ar[:-2] + ar[1:-1] * 2 + ar[2:]) / 4
    cal.courbe(lissee(ar), "LA  GRANDE  MURAILLE", police(78 * k, "g"), (255, 240, 214), 22 * k, 0.56, int(5 * k), pl)
    cal.courbe([P(-8.45, -2.0), P(-8.4, 0.5), P(-8.35, 2.6), P(-7.7, 4.6), P(-6.4, 6.2)],
               "OCÉAN DU COUCHANT", police(64 * k, "i"), (184, 218, 248), 12 * k, 0.45, int(3 * k), pl)
    cal.courbe([P(5.9, 6.5), P(7.3, 5.2), P(8.0, 4.0), P(8.1, 2.9), P(8.0, 2.4)], "MER DU LEVANT", police(64 * k, "i"),
               (184, 218, 248), 10 * k, 0.45, int(3 * k), pl)
    cal.courbe([P(-2.8, -5.95), P(0.0, -5.75), P(2.6, -6.15), P(5.0, -6.35)], "GOLFE  DU  CROISSANT", police(72 * k, "i"),
               (184, 218, 248), 14 * k, 0.5, int(3 * k), pl)

    # zones
    for z in meta["zones"]:
        n = z["num"]
        ax, ay = z["px"][0], z["px"][1]
        noms = {8: ["PINÈDES ET", "TOURBIÈRES"], 3: ["FORÊT", "DES GÉANTS"], 4: ["MONTS DE", "LA BRUME"],
                6: ["TERRES", "ROUGES"], 9: ["PRAIRIES", "FLEURIES"], 1: ["HAUTES", "MONTAGNES"],
                12: ["ROUTE DU", "FLEUVE"], 13: ["GARDEN", "DISTRICT"], 14: ["VIEUX", "CARRÉ"],
                16: ["ZONE", "INDUSTRIELLE"], 18: ["ÎLES", "DU LARGE"]}.get(n, [FICHES[n][0].upper()])
        t = 60 if n not in (13,) else 50
        lignes = [(s_, police(t * k, "g"), CREME, 5 * k) for s_ in noms]
        w, h, _ = mesurer(lignes)
        rp = 36 * k
        wt, ht = w + rp * 2 + 22 * k, max(h, rp * 2) + 8 * k
        r = pl.placer(ax, ay, wt, ht, ecarts=[e * k for e in (20, 60, 110, 170, 250, 350, 480, 650)], centre=True)
        if r:
            x, y, fil = r
            cal.fil(fil, int(3 * k))
            pastille(d, x + rp + 3 * k, y + ht / 2, rp, str(n), COULEURS[n])
            cal.bloc(x + rp * 2 + 18 * k, y + (ht - h) / 2 - 6 * k, lignes, "gauche", int(5 * k))
    # hauts lieux
    for n, (x, y, _z) in hauts.items():
        nom = {"grotte_glace": "Grotte de glace", "cascade_fjord": "Cascade sur la mer", "arbre_creux": "L'arbre creux",
               "chute_voile": "La chute du Voile", "sources": "Sources chaudes", "arche": "La grande arche",
               "ile_ruines": "L'île aux ruines", "carnivores": "Plantes carnivores", "monarques": "Chêne aux monarques",
               "cypres": "Cathédrale de cyprès", "oiseaux": "L'île aux oiseaux", "allee": "Allée de chênes",
               "voute": "Voûte du tramway", "cathedrale": "La cathédrale", "phare": "Le grand phare",
               "gare_triage": "Gare de triage", "faubourg": "Les vérandas"}[FICHES[n][4]]
        lignes = [(nom, police(48 * k, "gi"), OR, 0)]
        w, h, _ = mesurer(lignes)
        r = pl.placer(x, y, w + 8 * k, h, ecarts=[e * k for e in (32, 56, 90, 140, 200, 280, 380, 500)])
        if r:
            px_, py_, fil = r
            cal.fil(fil, int(3 * k))
            cal.bloc(px_ + 4 * k, py_ - 3 * k, lignes, "centre", int(4 * k))
    # sommets
    for s_ in meta["sommets"]:
        x, y = s_["px"][0], s_["px"][1]
        d.polygon([(x, y - 17 * k), (x + 17 * k, y + 12 * k), (x - 17 * k, y + 12 * k)], fill=(250, 250, 252, 255), outline=ENCRE + (255,),
                  width=int(3 * k))
        lignes = [(s_["nom"], police(40 * k, "i"), (232, 238, 250), 0)]
        w, h, _ = mesurer(lignes)
        r = pl.placer(x, y, w + 8 * k, h, ecarts=[e * k for e in (20, 44, 80, 130, 200, 280)])
        if r:
            cal.fil(r[2], int(2 * k))
            cal.bloc(r[0] + 4 * k, r[1] - 2 * k, lignes, "centre", int(4 * k))
    # lieux
    for v in autres.values():
        x, y = v["px"][0], v["px"][1]
        lignes = [(v["nom"], police(39 * k), (255, 252, 242), 0)]
        w, h, _ = mesurer(lignes)
        r = pl.placer(x, y, w + 6 * k, h, ecarts=[e * k for e in (16, 30, 56, 90, 140, 200, 280)])
        if r:
            cal.fil(r[2], int(2 * k))
            cal.bloc(r[0] + 3 * k, r[1] - 3 * k, lignes, "centre", int(4 * k))
        d.ellipse((x - 10 * k, y - 10 * k, x + 10 * k, y + 10 * k), fill=(255, 250, 236, 255), outline=ENCRE + (255,), width=int(4 * k))
    for n, (x, y, _z) in hauts.items():
        etoile(d, x, y, 28 * k)
    for t in meta["transitions"]:
        pastille(d, t["px"][0], t["px"][1], 30 * k, t["lettre"], (60, 70, 92))
    print("carte : chevauchements d'étiquettes :", pl.controle())
    plan = cal.poser(im, 7 * k)

    page = legende(plan, meta, monde, k)
    page.save(DOSSIER / "monde_carte.png")
    print(DOSSIER / "monde_carte.png", page.size)


# ------------------------------------------------------------------ légende sous la carte
_ZONES = {}


def zone_dev(n):
    """Vue rapprochée d'une zone, développée (une seule fois)."""
    if n not in _ZONES:
        _ZONES[n] = developper("z%02d" % n)
    return _ZONES[n]


def vignette(n, w, h, rayon):
    """Photo de la zone, recadrée au format demandé autour de son haut lieu, coins arrondis."""
    im, meta = zone_dev(n)
    W_, H_ = im.size
    x = meta["lieux"][FICHES[n][4]]["px"][0]
    ch = H_
    cw_ = int(round(ch * w / h))
    if cw_ > W_:
        cw_, ch = W_, int(round(W_ * h / w))
    x = x if 0 < x < W_ else W_ / 2
    x0 = int(min(max(x * 0.5 + W_ * 0.25 - cw_ / 2, 0), W_ - cw_))
    y0 = (H_ - ch) // 2
    v = im.crop((x0, y0, x0 + cw_, y0 + ch)).resize((w, h), Image.LANCZOS)
    m = Image.new("L", (w * 2, h * 2), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), radius=rayon * 2, fill=255)
    return v, m.resize((w, h), Image.LANCZOS)


def legende(plan, meta, monde, k):
    W, H = plan.size
    fond_c, papier, brun, rouge = (236, 224, 196), (228, 213, 180), (46, 34, 24), (140, 58, 36)
    colonnes, marge = 2, int(90 * k)
    cw = (W - marge * 2 - int(80 * k)) // colonnes
    haut_fiche = int(440 * k)
    numeros = presentes(vues=True)
    rangs = (len(numeros) + 1) // 2
    bas = int(170 * k) + rangs * haut_fiche + int(910 * k)
    page = Image.new("RGB", (W, H + bas), fond_c)
    # grain de papier
    rng = np.random.default_rng(3)
    g = rng.normal(0, 1, ((H + bas) // 4 + 1, W // 4 + 1)).astype(np.float32)
    g = np.asarray(Image.fromarray(g, "F").resize((W, H + bas), Image.BICUBIC))
    a = np.asarray(page, np.float32) + (g * 3.5)[..., None]
    page = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    page.paste(plan, (0, 0))
    d = ImageDraw.Draw(page)
    d.rectangle((0, 0, W - 1, H - 1), outline=brun, width=int(16 * k))
    d.rectangle((int(16 * k), int(16 * k), W - int(16 * k), H - int(16 * k)), outline=(214, 176, 110), width=int(6 * k))
    d.rectangle((0, H, W, H + int(12 * k)), fill=brun)
    mot = NOMBRES.get(len(numeros), str(len(numeros)))
    d.text((W / 2, H + 92 * k), "%s paysages, %s caractères" % (mot, mot.lower()), font=police(96 * k, "g"), fill=brun, anchor="mm")
    for i, n in enumerate(numeros):
        col, rang = i // rangs, i % rangs
        x = marge + col * (cw + int(80 * k))
        y = H + int(180 * k) + rang * haut_fiche
        nom, haut, flore, faune, cle = FICHES[n]
        cote, hv = int(600 * k), int(375 * k)
        v, m = vignette(n, cote, hv, int(22 * k))
        d.rounded_rectangle((x - 9 * k, y - 9 * k, x + cote + 9 * k, y + hv + 9 * k), radius=30 * k, fill=COULEURS[n])
        page.paste(v, (x, y), m)
        pastille(d, x + 40 * k, y + 40 * k, 40 * k, str(n), COULEURS[n])
        tx = x + cote + int(42 * k)
        larg = cw - cote - int(42 * k)
        d.text((tx, y - 6 * k), nom, font=police(82 * k, "g"), fill=brun)
        yy = y + int(96 * k)
        for txt, style, coul, t in ((haut, "i", rouge, 58), ("Flore : " + flore, "", (44, 82, 36), 55),
                                    ("Faune : " + faune, "", (112, 66, 26), 55)):
            f = police(t * k, style)
            mots, ligne = txt.split(), ""
            for mot in mots:
                if f.getlength((ligne + " " + mot).strip()) > larg and ligne:
                    d.text((tx, yy), ligne, font=f, fill=coul)
                    yy += int(t * 1.1 * k)
                    ligne = mot
                else:
                    ligne = (ligne + " " + mot).strip()
            d.text((tx, yy), ligne, font=f, fill=coul)
            yy += int(t * 1.13 * k)
    # symboles, transitions, chiffres
    y = H + int(180 * k) + rangs * haut_fiche + int(10 * k)
    d.line([(marge, y), (W - marge, y)], fill=brun, width=int(4 * k))
    y += int(40 * k)
    d.text((marge, y), "Signes", font=police(72 * k, "g"), fill=brun)
    d.text((marge + int(1560 * k), y), "Transitions", font=police(72 * k, "g"), fill=brun)
    f = police(52 * k)
    sy = y + int(130 * k)
    xs_, pas = marge + int(20 * k), int(84 * k)

    def symbole(i, dessin, texte):
        col, rang = i // 5, i % 5
        x = xs_ + col * int(740 * k)
        yy = sy + rang * pas
        dessin(x, yy)
        d.text((x + 130 * k, yy), texte, font=f, fill=brun, anchor="lm")

    def l_route(x, yy):
        d.line([(x, yy), (x + 100 * k, yy)], fill=(64, 42, 24), width=int(16 * k))
        d.line([(x, yy), (x + 100 * k, yy)], fill=(255, 232, 184), width=int(9 * k))

    def l_sentier(x, yy):
        tirets(d, [(x, yy), (x + 100 * k, yy)], 22 * k, 14 * k, (150, 80, 30), int(10 * k))

    def l_chemin(x, yy):
        d.line([(x, yy), (x + 100 * k, yy)], fill=(150, 116, 70), width=int(7 * k))

    def l_sente(x, yy):
        tirets(d, [(x, yy), (x + 100 * k, yy)], 6 * k, 12 * k, (150, 100, 60), int(7 * k))

    def l_rail(x, yy):
        d.line([(x, yy), (x + 100 * k, yy)], fill=(32, 26, 26), width=int(14 * k))
        tirets(d, [(x, yy), (x + 100 * k, yy)], 18 * k, 18 * k, (246, 240, 226), int(7 * k))

    def l_limite(x, yy):
        tirets(d, [(x, yy), (x + 100 * k, yy)], 26 * k, 14 * k, (216, 70, 50), int(10 * k))

    def l_etoile(x, yy):
        etoile(d, x + 50 * k, yy, 34 * k)

    def l_lieu(x, yy):
        d.ellipse((x + 36 * k, yy - 14 * k, x + 64 * k, yy + 14 * k), fill=(255, 250, 236), outline=brun, width=int(5 * k))

    def l_sommet(x, yy):
        d.polygon([(x + 50 * k, yy - 24 * k), (x + 74 * k, yy + 18 * k), (x + 26 * k, yy + 18 * k)], fill=(255, 255, 255), outline=brun,
                  width=int(4 * k))

    def l_trans(x, yy):
        pastille(d, x + 50 * k, yy, 32 * k, "A", (60, 70, 92))

    for i, (dessin, texte) in enumerate(((l_route, "route"), (l_chemin, "chemin de terre"), (l_sentier, "sentier"), (l_sente, "sente"),
                                         (l_rail, "voie ferrée"), (l_limite, "limite dans l'eau"),
                                         (l_etoile, "haut lieu"), (l_lieu, "lieu à découvrir"), (l_sommet, "sommet"), (l_trans, "transition"))):
        symbole(i, dessin, texte)
    tx = marge + int(1560 * k)
    textes = {"A": "Esplanade : la ville s'efface vers le bayou", "B": "Avenue St. Charles : commerces puis jardins",
              "C": "Village de la levée, puis les champs de canne", "D": "Roseaux, terre ferme, pinèdes et fermes",
              "E": "Des champs aux prairies et aux collines", "F": "Feuillus, sapins, alpages, éboulis, neige"}
    for i, (lettre, texte) in enumerate(textes.items()):
        yy = sy + i * int(84 * k)
        pastille(d, tx + 32 * k, yy, 32 * k, lettre, (60, 70, 92))
        d.text((tx + 90 * k, yy), texte, font=f, fill=brun, anchor="lm")
    s = monde["surfaces"]
    y = sy + int(6 * 84 * k) + int(20 * k)
    d.text((W / 2, y + 20 * k), "Environ %d km² à parcourir, la mesure de RDR2 (environ 75 km² d'après les joueurs)"
           % (round((s["parcourable"]) / 5) * 5), font=police(60 * k, "g"), fill=rouge, anchor="mm")
    d.text((W / 2, y + 104 * k), "Au nord, les hautes montagnes, puis la mer ; à l'ouest, à l'est et au sud, l'eau jusqu'à l'horizon.",
           font=police(52 * k, "i"), fill=brun, anchor="mm")
    d.text((W / 2, y + 176 * k), "Climats fondus sur 500 à 800 m : pluie sur la côte ouest, sécheresse à l'abri de la crête, "
           "neige en altitude, brume au bayou.", font=police(50 * k, "i"), fill=(44, 82, 36), anchor="mm")
    return page.crop((0, 0, W, min(page.size[1], int(y + 260 * k))))


_REL = None


def relief_dev():
    global _REL
    if _REL is None:
        _REL = developper("relief")
    return _REL


# ------------------------------------------------------------------ planche des quinze paysages
MOMENTS = {1: "l'aube : les sommets virent au rose", 2: "la nuit claire, sous l'aurore boréale",
           3: "le matin : rayons dans la brume", 4: "une fin d'après-midi d'automne", 5: "midi : le soleil touche l'eau émeraude",
           6: "le couchant : la roche s'embrase", 7: "l'aube : lac miroir et nappes de brume", 8: "le petit matin voilé",
           9: "le printemps, sous de grands nuages", 10: "le crépuscule aux lucioles",
           11: "le soir : grands vols sur les lagunes", 12: "la fin du jour sur la levée", 13: "le printemps, après la pluie",
           14: "l'heure bleue et les réverbères", 15: "le lever du soleil sur la mer",
           16: "le soir : lampes, vapeur et fumées sur le fleuve", 17: "la fin d'après-midi, les gens sur les vérandas"}


def planche():
    cw, ch = 1600, 1000
    numeros = presentes(vues=True)
    cols, jeu, tete = 3, 28, 330
    rangs = (len(numeros) + cols - 1) // cols
    bas_t = 190
    W = cols * cw + (cols + 1) * jeu
    H = tete + rangs * (ch + bas_t + jeu) + jeu
    page = Image.new("RGB", (W, H), (14, 22, 36))
    d = ImageDraw.Draw(page)
    mot = NOMBRES.get(len(numeros), str(len(numeros))).upper()
    d.text((W / 2, 130), "%s PAYSAGES, %s HEURES" % (mot, mot), font=police(128, "g"), fill=CREME, anchor="mm")
    d.text((W / 2, 250), "Chaque zone à son plus beau moment, avec sa flore et sa faune", font=police(64, "i"), fill=OR, anchor="mm")
    for i_, n in enumerate(numeros):
        x = jeu + (i_ % cols) * (cw + jeu)
        y = tete + (i_ // cols) * (ch + bas_t + jeu)
        im, _ = zone_dev(n)
        page.paste(im.resize((cw, ch), Image.LANCZOS), (x, y))
        d.rectangle((x, y + ch, x + cw, y + ch + bas_t), fill=(232, 220, 192))
        d.rectangle((x, y + ch, x + cw, y + ch + 12), fill=COULEURS[n])
        pastille(d, x + 90, y + ch + 98, 58, str(n), COULEURS[n])
        nom, haut = FICHES[n][0], FICHES[n][1]
        d.text((x + 180, y + ch + 30), nom, font=police(66, "g"), fill=(46, 34, 24))
        f = police(46, "i")
        for i, t in enumerate((haut, MOMENTS[n][0].upper() + MOMENTS[n][1:])):
            taille = 46
            while police(taille, "i").getlength(t) > cw - 210:
                taille -= 2
            d.text((x + 180, y + ch + 106 + i * 40 - 4), t, font=police(min(taille, 40), "i" if i == 0 else ""),
                   fill=(140, 58, 36) if i == 0 else (60, 60, 70))
    page.save(DOSSIER / "monde_zones.png")
    print(DOSSIER / "monde_zones.png", page.size)


# ------------------------------------------------------------------ vues rapprochées en grand
NOMS_VUES = {1: "glaciers", 2: "fjords", 3: "geants", 4: "brume", 5: "gorges", 6: "rouges", 7: "lac", 8: "tourbieres",
             9: "prairies", 10: "bayou", 11: "delta", 12: "plantation", 13: "garden", 14: "ville", 15: "phare",
             16: "industrie", 17: "faubourgs"}


def vue(n):
    im, meta = developper("z%02d" % n)
    W, H = im.size
    k = W / 3840
    cal = Calque(W, H)
    lignes = [(FICHES[n][0], police(100 * k, "g"), CREME, 6 * k),
              (FICHES[n][1] + " \u2014 " + MOMENTS[n], police(50 * k, "i"), OR, 0)]
    w, h, _ = mesurer(lignes)
    cal.bloc(70 * k, H - h - 56 * k, lignes, "gauche", int(3 * k) + 1)
    out = cal.poser(im, 14 * k)
    nom = DOSSIER / ("monde_vue_%s.png" % NOMS_VUES[n])
    out.save(nom)
    print(nom, out.size)


if __name__ == "__main__":
    for nom in sys.argv[1:] or ["relief", "carte"]:
        if nom == "relief":
            relief()
        elif nom == "carte":
            carte()
        elif nom == "zones":
            planche()
        else:
            vue(int(nom.lstrip("z")))
